"""CRM «Бюро переводов» — работа с базой данных.

Используется SQLAlchemy: в облаке — PostgreSQL (строка подключения берётся
из переменной окружения DATABASE_URL или из Secrets Streamlit), локально —
файл SQLite crm_data.db рядом с программой. Код один и тот же, движок
определяется автоматически.

Пароли пользователей хранятся только в виде хэша PBKDF2-HMAC-SHA256
со случайной солью — прочитать их нельзя.
"""
import hashlib
import hmac
import json
import os
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
from sqlalchemy import (Column, Float, ForeignKey, Integer, MetaData, String,
                        Table, UniqueConstraint, create_engine, delete, func,
                        insert, select, text, update)
from sqlalchemy.exc import IntegrityError

STATUSES = ["Новый", "В работе", "На проверке", "Выполнен"]
TOPICS = ["Общая", "Техническая", "Юридическая", "Медицинская", "Художественная"]
NO_TRANSLATOR = "—"
ROLES = ("admin", "staff")
ROLE_LABELS = {"admin": "Админ", "staff": "Сотрудник"}


# ---------------------------------------------------------------- движок

def _database_url():
    url = os.environ.get("DATABASE_URL", "").strip()
    if url:
        return url
    try:  # в облаке строка лежит в Secrets Streamlit
        import streamlit as st
        url = st.secrets.get("DATABASE_URL", "")
        if url:
            return url
    except Exception:
        pass
    return None


def _build_engine():
    url = _database_url()
    if not url:
        url = f"sqlite:///{Path(__file__).parent / 'crm_data.db'}"
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
    kwargs = {"pool_pre_ping": True, "pool_recycle": 280}
    if url.startswith("postgresql"):
        tmp = create_engine(url)
        host = tmp.url.host
        sock = (tmp.url.query.get("host") or "").startswith("/")
        if not sock and host and host not in ("localhost", "127.0.0.1"):
            kwargs["connect_args"] = {"sslmode": "require"}
        tmp.dispose()
    return url, create_engine(url, **kwargs)


DB_URL, engine = _build_engine()
IS_PG = engine.url.get_backend_name().startswith("postgresql")
DB_KIND = "PostgreSQL (облако)" if IS_PG else "SQLite (локально)"

if not IS_PG:  # SQLite по умолчанию не проверяет внешние ключи — включаем
    from sqlalchemy import event

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn, _record):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys = ON")
        cur.close()


# ---------------------------------------------------------------- таблицы

metadata = MetaData()

clients = Table("clients", metadata,
    Column("id", Integer, primary_key=True),
    Column("name", String, nullable=False),
    Column("contact", String, default=""),
    Column("phone", String, default=""),
    Column("email", String, default=""),
    Column("notes", String, default=""),
)

translators = Table("translators", metadata,
    Column("id", Integer, primary_key=True),
    Column("name", String, nullable=False),
    Column("langs", String, default=""),
    Column("notes", String, default=""),
)

rates = Table("rates", metadata,
    Column("id", Integer, primary_key=True),
    Column("lang_pair", String, nullable=False),
    Column("topic", String, nullable=False),
    Column("price_per_page", Float, nullable=False),
    UniqueConstraint("lang_pair", "topic", name="uq_rate"),
)

orders = Table("orders", metadata,
    Column("id", Integer, primary_key=True),
    Column("number", Integer, nullable=False),
    Column("client_id", Integer, ForeignKey("clients.id"), nullable=False),
    Column("translator_id", Integer, ForeignKey("translators.id")),
    Column("lang_pair", String, nullable=False),
    Column("topic", String, nullable=False),
    Column("pages", Float, nullable=False, default=1),
    Column("price", Float, nullable=False, default=0),
    Column("status", String, nullable=False, default="Новый"),
    Column("paid", Integer, nullable=False, default=1),
    Column("created_at", String, nullable=False, default=""),
    Column("due_date", String, default=""),
    Column("completed_at", String, default=""),
)

users = Table("users", metadata,
    Column("id", Integer, primary_key=True),
    Column("username", String, nullable=False, unique=True),
    Column("password_hash", String, nullable=False),
    Column("display_name", String, default=""),
    Column("role", String, nullable=False, default="staff"),
    Column("created_at", String, default=""),
)

metadata.create_all(engine)

# старые локальные базы могут быть без колонки role у пользователей
if not IS_PG:
    with engine.begin() as c:
        cols = [r[1] for r in c.execute(text("PRAGMA table_info(users)"))]
        if "role" not in cols:
            c.execute(text("ALTER TABLE users ADD COLUMN role TEXT DEFAULT 'staff'"))


# ---------------------------------------------------------------- пароли

def _hash_password(password, salt=None):
    if salt is None:
        salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000)
    return f"{salt.hex()}${digest.hex()}"


def _verify_password(stored, password):
    try:
        salt_hex, _ = stored.split("$", 1)
        salt = bytes.fromhex(salt_hex)
    except (ValueError, AttributeError):
        return False
    return hmac.compare_digest(_hash_password(password, salt), stored)


# ---------------------------------------------------------------- запуск/сид

def init_db():
    with engine.begin() as c:
        if c.execute(select(func.count()).select_from(clients)).scalar() == 0:
            _seed(c)
        if c.execute(select(func.count()).select_from(users)).scalar() == 0:
            c.execute(insert(users).values(
                username="admin", password_hash=_hash_password("admin123"),
                display_name="Администратор", role="admin",
                created_at=date.today().isoformat()))


def _d(days_ago: int) -> str:
    return (date.today() - timedelta(days=days_ago)).isoformat()


def _seed(c):
    for row in [
        ("ООО «Глобал Трейд»", "Иван Петров", "+7 916 123-45-67", "ivan@gtrade.ru", "Постоянный клиент"),
        ("Адвокатское бюро «Лекс»", "Анна Смирнова", "+7 926 234-56-78", "info@lex-adv.ru", ""),
        ("Клиника «Медлайн»", "Сергей Кузнецов", "+7 903 345-67-89", "zakaz@medline.ru", "Присылают по 20-40 страниц"),
        ("Издательство «Вектор»", "Мария Орлова", "+7 925 456-78-90", "orlova@vector-books.ru", ""),
        ("ИП Ковалёв Д. А.", "Дмитрий Ковалёв", "+7 915 567-89-01", "d.kovalev@mail.ru", ""),
    ]:
        c.execute(insert(clients).values(
            name=row[0], contact=row[1], phone=row[2], email=row[3], notes=row[4]))

    for row in [
        ("Елена Кузьмина", "Английский", "Технические тексты"),
        ("Дмитрий Соколов", "Немецкий", "Юридические тексты"),
        ("Ольга Новак", "Французский", "Художественная литература"),
        ("Игорь Медведев", "Английский, Немецкий", ""),
        ("Пётр Васильев", "Английский", "Медицинские тексты"),
    ]:
        c.execute(insert(translators).values(name=row[0], langs=row[1], notes=row[2]))

    for row in [
        ("Английский → Русский", "Общая", 500),
        ("Английский → Русский", "Техническая", 620),
        ("Английский → Русский", "Юридическая", 780),
        ("Английский → Русский", "Медицинская", 860),
        ("Английский → Русский", "Художественная", 560),
        ("Русский → Английский", "Общая", 540),
        ("Русский → Английский", "Техническая", 650),
        ("Русский → Английский", "Юридическая", 820),
        ("Немецкий → Русский", "Техническая", 640),
        ("Немецкий → Русский", "Юридическая", 800),
        ("Немецкий → Русский", "Медицинская", 880),
        ("Русский → Немецкий", "Общая", 560),
        ("Французский → Русский", "Художественная", 580),
        ("Французский → Русский", "Общая", 520),
    ]:
        c.execute(insert(rates).values(lang_pair=row[0], topic=row[1], price_per_page=row[2]))

    # (клиент, переводчик, пара, тематика, страниц, статус, создан_дн_назад, срок_через_дн, выполнен_дн_назад)
    demo_orders = [
        (0, 0, "Английский → Русский", "Техническая", 24, "Выполнен", 58, -38, 38),
        (0, 3, "Английский → Русский", "Техническая", 30, "Выполнен", 70, -52, 49),
        (1, 1, "Немецкий → Русский", "Юридическая", 35, "Выполнен", 45, -25, 22),
        (0, 3, "Русский → Английский", "Общая", 8, "Выполнен", 30, -12, 10),
        (2, 4, "Английский → Русский", "Медицинская", 40, "На проверке", 20, -3, None),
        (3, 2, "Французский → Русский", "Художественная", 120, "В работе", 18, -14, None),
        (1, 1, "Немецкий → Русский", "Техническая", 12, "В работе", 9, -6, None),
        (4, 0, "Английский → Русский", "Юридическая", 16, "Новый", 5, -10, None),
        (2, None, "Английский → Русский", "Общая", 6, "Новый", 2, -7, None),
        (3, None, "Русский → Немецкий", "Общая", 10, "Новый", 1, -9, None),
    ]
    n = 101
    for cl, tr, pair, topic, pages, status, c_ago, d_in, done_ago in demo_orders:
        rate = c.execute(select(rates.c.price_per_page).where(
            rates.c.lang_pair == pair, rates.c.topic == topic)).scalar() or 500
        c.execute(insert(orders).values(
            number=n, client_id=cl + 1,
            translator_id=(tr + 1) if tr is not None else None,
            lang_pair=pair, topic=topic, pages=pages,
            price=round(float(rate) * pages, 2), status=status, paid=1,
            created_at=_d(c_ago), due_date=_d(-d_in),
            completed_at=_d(done_ago) if done_ago else ""))
        n += 1


# ---------------------------------------------------------------- расценки

def find_rate(lang_pair, topic):
    with engine.connect() as c:
        v = c.execute(select(rates.c.price_per_page).where(
            rates.c.lang_pair == lang_pair, rates.c.topic == topic)).scalar()
    return float(v) if v is not None else None


# ---------------------------------------------------------------- выборки

def df_clients_stats():
    df = pd.read_sql(select(
        clients.c.id, clients.c.name, clients.c.contact, clients.c.phone,
        clients.c.email, clients.c.notes).order_by(clients.c.name), engine)
    stats = pd.read_sql(text(
        "SELECT client_id, COUNT(*) AS orders_cnt FROM orders GROUP BY client_id"), engine)
    df = df.merge(stats, how="left", left_on="id", right_on="client_id").drop(columns=["client_id"])
    df["orders_cnt"] = df["orders_cnt"].fillna(0).astype(int)
    return df


def df_translators_stats():
    df = pd.read_sql(select(
        translators.c.id, translators.c.name, translators.c.langs,
        translators.c.notes).order_by(translators.c.name), engine)
    stats = pd.read_sql(text(
        "SELECT translator_id, COUNT(*) AS active_cnt FROM orders WHERE status IN "
        "('Новый','В работе','На проверке') GROUP BY translator_id"), engine)
    df = df.merge(stats, how="left", left_on="id", right_on="translator_id").drop(columns=["translator_id"])
    df["active_cnt"] = df["active_cnt"].fillna(0).astype(int)
    return df


def df_rates():
    return pd.read_sql(select(
        rates.c.id, rates.c.lang_pair, rates.c.topic, rates.c.price_per_page
    ).order_by(rates.c.lang_pair, rates.c.topic), engine)


def df_orders():
    return pd.read_sql(text(
        "SELECT o.id, o.number, c.name AS client, t.name AS translator, o.lang_pair, "
        "o.topic, o.pages, o.price, o.status, o.created_at, o.due_date, o.completed_at "
        "FROM orders o LEFT JOIN clients c ON c.id=o.client_id "
        "LEFT JOIN translators t ON t.id=o.translator_id ORDER BY o.number DESC"), engine)


# ---------------------------------------------------------------- правки

def _update_row(tbl, rid, fields, allowed):
    sets = {k: v for k, v in fields.items() if k in allowed}
    if not sets:
        return True
    try:
        with engine.begin() as c:
            c.execute(update(tbl).where(tbl.c.id == rid).values(**sets))
        return True
    except IntegrityError:
        return False


def _delete_row(tbl, rid):
    with engine.begin() as c:
        c.execute(delete(tbl).where(tbl.c.id == rid))


def add_client(name, contact="", phone="", email="", notes=""):
    with engine.begin() as c:
        res = c.execute(insert(clients).values(
            name=name.strip(), contact=contact.strip(), phone=phone.strip(),
            email=email.strip(), notes=notes.strip()))
    return res.inserted_primary_key[0]


def update_client(cid, **f):
    return _update_row(clients, cid, f, {"name", "contact", "phone", "email", "notes"})


def delete_client(cid):
    try:
        _delete_row(clients, cid)
        return True
    except IntegrityError:
        return False


def add_translator(name, langs="", notes=""):
    with engine.begin() as c:
        res = c.execute(insert(translators).values(
            name=name.strip(), langs=langs.strip(), notes=notes.strip()))
    return res.inserted_primary_key[0]


def update_translator(tid, **f):
    return _update_row(translators, tid, f, {"name", "langs", "notes"})


def delete_translator(tid):
    try:
        _delete_row(translators, tid)
        return True
    except IntegrityError:
        return False


def add_rate(lang_pair, topic, price):
    try:
        with engine.begin() as c:
            c.execute(insert(rates).values(
                lang_pair=lang_pair.strip(), topic=topic, price_per_page=float(price)))
        return True
    except IntegrityError:
        return False


def update_rate(rid, **f):
    return _update_row(rates, rid, f, {"lang_pair", "topic", "price_per_page"})


def delete_rate(rid):
    _delete_row(rates, rid)


def add_order(client_id, translator_id, lang_pair, topic, pages, due_date):
    with engine.begin() as c:
        rate = c.execute(select(rates.c.price_per_page).where(
            rates.c.lang_pair == lang_pair, rates.c.topic == topic)).scalar()
        price = round(float(rate or 0) * float(pages), 2)
        n = c.execute(select(func.coalesce(func.max(orders.c.number), 100))).scalar() + 1
        res = c.execute(insert(orders).values(
            number=n, client_id=int(client_id), translator_id=translator_id,
            lang_pair=lang_pair, topic=topic, pages=float(pages), price=price,
            status="Новый", paid=1, created_at=date.today().isoformat(),
            due_date=due_date, completed_at=""))
    return res.inserted_primary_key[0]


def update_order(oid, **f):
    return _update_row(orders, oid, f, {
        "client_id", "translator_id", "lang_pair", "topic", "pages", "price",
        "status", "paid", "created_at", "due_date", "completed_at"})


def delete_order(oid):
    _delete_row(orders, oid)


# ---------------------------------------------------------------- статистика

def dashboard_stats():
    with engine.connect() as c:
        q = lambda sql: c.execute(text(sql)).scalar()
        income = q("SELECT COALESCE(SUM(price),0) FROM orders WHERE status='Выполнен'")
        done = q("SELECT COUNT(*) FROM orders WHERE status='Выполнен'")
        return {
            "v_rabote": q("SELECT COUNT(*) FROM orders WHERE status='В работе'"),
            "novyh": q("SELECT COUNT(*) FROM orders WHERE status='Новый'"),
            "na_proverke": q("SELECT COUNT(*) FROM orders WHERE status='На проверке'"),
            "done": done,
            "income": income,
            "avg_check": round(float(income) / done, 0) if done else 0.0,
            "active_translators": q(
                "SELECT COUNT(DISTINCT translator_id) FROM orders WHERE status IN "
                "('Новый','В работе','На проверке') AND translator_id IS NOT NULL"),
        }


def income_by_month():
    df = pd.read_sql(text(
        "SELECT substr(completed_at,1,7) AS ym, COALESCE(SUM(price),0) AS total "
        "FROM orders WHERE status='Выполнен' AND completed_at<>'' "
        "GROUP BY ym ORDER BY ym"), engine)
    return df


def topics_active():
    return pd.read_sql(text(
        "SELECT topic, COUNT(*) AS cnt FROM orders WHERE status IN "
        "('Новый','В работе','На проверке') GROUP BY topic ORDER BY cnt DESC"), engine)


def status_counts():
    return pd.read_sql(text(
        "SELECT status, COUNT(*) AS cnt FROM orders GROUP BY status"), engine)


# ---------------------------------------------------------------- пользователи

def check_login(username, password):
    with engine.connect() as c:
        row = c.execute(select(users.c.id, users.c.username, users.c.password_hash,
                               users.c.display_name, users.c.role).where(
            func.lower(users.c.username) == str(username).strip().lower())).mappings().first()
    if row is None or not _verify_password(row["password_hash"], str(password)):
        return None
    return {"id": int(row["id"]), "username": row["username"],
            "display_name": row["display_name"] or row["username"],
            "role": row["role"] or "staff"}


def get_users():
    return pd.read_sql(select(
        users.c.id, users.c.username, users.c.display_name, users.c.role,
        users.c.created_at).order_by(users.c.id), engine)


def add_user(username, password, display_name="", role="staff"):
    username = str(username).strip()
    if not username or not password or role not in ROLES:
        return False
    try:
        with engine.begin() as c:
            c.execute(insert(users).values(
                username=username, password_hash=_hash_password(str(password)),
                display_name=str(display_name).strip() or username, role=role,
                created_at=date.today().isoformat()))
        return True
    except IntegrityError:
        return False


def update_user(uid, **f):
    return _update_row(users, uid, f, {"username", "display_name", "role"})


def update_password(uid, new_password):
    if not new_password:
        return False
    return _update_row(users, uid,
                       {"password_hash": _hash_password(str(new_password))},
                       {"password_hash"})


def delete_user(uid):
    with engine.connect() as c:
        if c.execute(select(func.count()).select_from(users)).scalar() <= 1:
            return False
    try:
        _delete_row(users, uid)
        return True
    except IntegrityError:
        return False


# ---------------------------------------------------------------- резервные копии

EXPORT_TABLES = {
    "clients": clients, "translators": translators,
    "rates": rates, "orders": orders,
}


def export_json() -> str:
    data = {"_format": "crm-buro-perevodov-v1"}
    with engine.connect() as c:
        for key, tbl in EXPORT_TABLES.items():
            data[key] = [dict(r) for r in c.execute(select(tbl)).mappings().all()]
    return json.dumps(data, ensure_ascii=False, default=str)


def import_json(data: dict):
    """Заменяет все заказы/клиентов/переводчиков/расценки на данные из копии.

    Пользователи не трогаются. Возвращает (перенесено_записей, None)
    либо (None, текст ошибки).
    """
    try:
        with engine.begin() as c:
            # сначала заказы, потом справочники — иначе внешние ключи не дадут
            for tbl in reversed(list(EXPORT_TABLES.values())):
                c.execute(delete(tbl))
            total = 0
            for key, tbl in EXPORT_TABLES.items():
                cols = {col.name for col in tbl.columns}
                for row in data[key]:
                    vals = {k: v for k, v in row.items() if k in cols}
                    c.execute(insert(tbl).values(**vals))
                    total += 1
            if IS_PG:
                for tbl in EXPORT_TABLES.values():
                    c.execute(text(
                        "SELECT setval(pg_get_serial_sequence('{t}', 'id'), "
                        "COALESCE((SELECT MAX(id) FROM {t}), 1))".format(t=tbl.name)))
        return total, None
    except (KeyError, TypeError, IntegrityError, ValueError) as e:
        return None, f"Копия повреждена или не подходит: {e}"


def clear_all_data():
    """Удаляет все заказы, клиентов, переводчиков и расценки (пользователи остаются)."""
    with engine.begin() as c:
        for tbl in (orders, rates, translators, clients):
            c.execute(delete(tbl))


init_db()
