"""CRM для бюро переводов.

Приложение на Streamlit с входом по логину/паролю и ролями
(админ / сотрудник). Работает в облаке (PostgreSQL + Streamlit Cloud)
или локально на Mac (SQLite, файл «Запуск.command»).
"""
import json
from datetime import date, timedelta

import pandas as pd
import plotly.express as px
import streamlit as st
import streamlit.components.v1 as components

import db

st.set_page_config(page_title="CRM бюро переводов", layout="wide")

NO_TR = db.NO_TRANSLATOR
STATUS_COLORS = {"Новый": "#8E8E93", "В работе": "#FF9F0A",
                 "На проверке": "#BF5AF2", "Выполнен": "#34C759"}
PALETTE = ["#007AFF", "#34C759", "#FF9F0A", "#BF5AF2", "#FF375F", "#8E8E93"]
MONTHS_RU = ["янв", "фев", "мар", "апр", "май", "июн",
             "июл", "авг", "сен", "окт", "ноя", "дек"]
ROLE_LABELS = db.ROLE_LABELS
ROLE_TO_EN = {v: k for k, v in ROLE_LABELS.items()}
NEW_CLIENT = "＋ Новый клиент…"

# ---------------------------------------------------------------- тема macOS

st.markdown("""<style>
:root { font-size: 17px; }
.stApp, .stApp p, .stApp li, .stApp label,
.stApp span:not([data-testid="stIconMaterial"]) {
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI",
                 Roboto, "Helvetica Neue", Arial, sans-serif;
}
/* иконки Streamlit — вернуть фирменный шрифт, иначе вместо стрелок видны слова */
[data-testid="stIconMaterial"] {
    font-family: "Material Symbols Rounded" !important;
    font-feature-settings: 'liga' !important;
    -webkit-font-feature-settings: 'liga' !important;
    text-transform: none !important;
    direction: ltr !important;
    font-weight: normal !important;
    font-style: normal !important;
    letter-spacing: normal !important;
    white-space: nowrap !important;
}
.block-container { padding: 2rem 1.8rem 2.4rem; max-width: 1520px; }
[data-testid="stVerticalBlock"] { gap: 0.55rem; }
h1 { font-size: 1.9rem !important; font-weight: 700 !important; letter-spacing: -0.02em; }
h2 { font-size: 1.32rem !important; font-weight: 650 !important; }
h3 { font-size: 1.06rem !important; font-weight: 600 !important; }

/* ---------------- скевоморфизм: панели, рамки, тени ---------------- */

/* фон приложения — светлый сатин */
.stApp {
    background:
        radial-gradient(1400px 480px at 50% -8%, rgba(255,255,255,0.85), rgba(255,255,255,0) 62%),
        linear-gradient(180deg, #EDECF2 0%, #DFDFE7 55%, #E9E9EF 100%);
    background-attachment: fixed;
}

/* верхняя шапка — полностью прозрачная, никакой полосы сверху */
[data-testid="stHeader"] {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
}

/* сайдбар: кнопки «свернуть»/«развернуть» — рабочие и заметные.
   ВАЖНО: их нельзя прятать — иначе свёрнутую панель не открыть */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #F7F7FB 0%, #E8E8EF 100%);
    border-right: 2px solid #C3C3CD;
    box-shadow: 3px 0 9px rgba(0,0,0,0.10);
}
[data-testid="stSidebar"] .block-container { padding-top: 0.9rem; }
[data-testid="stSidebar"] [data-testid="stRadio"] label {
    padding: 7px 11px; border-radius: 10px; font-size: 1.02rem; margin-bottom: 2px;
    border: 1px solid transparent;
}
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover {
    background: linear-gradient(180deg, #FFFFFF 0%, #EBEBF1 100%);
    border-color: #C3C3CD;
    box-shadow: 0 2px 3px rgba(0,0,0,0.10);
}
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {
    background: linear-gradient(180deg, #DCE6F6 0%, #C7D7EE 100%);
    border-color: #8FAAD6;
    font-weight: 600;
    box-shadow: 0 2px 5px rgba(0,0,0,0.14) inset;
}

/* кнопка «свернуть панель» (внутри сайдбара) и кнопка «развернуть панель»
   (появляется слева сверху, когда панель свёрнута) — объёмные, с окантовкой.
   В 1.68 кнопка сворачивания по умолчанию видна только при наведении мыши —
   делаем её постоянно видимой, чтобы панель нельзя было «потерять».
   ВАЖНО: у stExpandSidebarButton data-testid стоит на самой кнопке,
   поэтому стилизуем и элемент, и вложенную кнопку (для других версий) */
[data-testid="stSidebarCollapseButton"] { visibility: visible !important; }
[data-testid="stSidebarCollapseButton"] button,
[data-testid="stExpandSidebarButton"],
[data-testid="stSidebarCollapsedControl"],
[data-testid="stSidebarCollapsedControl"] button {
    background: linear-gradient(180deg, #FFFFFF 0%, #E9E9EF 100%) !important;
    border: 1px solid #A9A9B4 !important;
    border-radius: 9px !important;
    box-shadow: 0 1px 0 rgba(255,255,255,0.95) inset,
                0 2px 4px rgba(0,0,0,0.18) !important;
    color: #1D1D1F !important;
}
[data-testid="stSidebarCollapseButton"] button:hover,
[data-testid="stExpandSidebarButton"]:hover {
    filter: brightness(0.95);
}

/* кнопки: выпуклые, с полной окантовкой */
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {
    border-radius: 10px !important;
    border: 1px solid #A9A9B4 !important;
    font-weight: 500 !important; padding: 0.38rem 1.05rem !important;
    color: #1D1D1F !important;
    background: linear-gradient(180deg, #FFFFFF 0%, #E9E9EF 100%) !important;
    box-shadow: 0 1px 0 rgba(255,255,255,0.95) inset,
                0 3px 6px rgba(0,0,0,0.14), 0 1px 1px rgba(0,0,0,0.08) !important;
}
.stButton > button:hover, .stDownloadButton > button:hover,
.stFormSubmitButton > button:hover { filter: brightness(0.97); }
.stButton > button:active, .stDownloadButton > button:active,
.stFormSubmitButton > button:active {
    transform: translateY(1px);
    box-shadow: 0 2px 4px rgba(0,0,0,0.16) inset, 0 1px 0 rgba(255,255,255,0.4) !important;
}
/* главная (синяя) кнопка */
.stApp [data-testid="stBaseButton-primary"],
.stApp [data-testid="stBaseButton-primaryFormSubmit"] {
    background: linear-gradient(180deg, #4AA0FF 0%, #0A6FE0 100%) !important;
    border-color: #0857B8 !important; color: #FFFFFF !important;
    box-shadow: 0 1px 0 rgba(255,255,255,0.40) inset,
                0 3px 7px rgba(10,110,224,0.35) !important;
}
.stApp [data-testid="stBaseButton-primary"]:active,
.stApp [data-testid="stBaseButton-primaryFormSubmit"]:active {
    box-shadow: 0 2px 5px rgba(0,0,0,0.25) inset, 0 1px 0 rgba(255,255,255,0.2) !important;
}

/* метрики — выпуклые карточки */
[data-testid="stMetric"] {
    background: linear-gradient(180deg, #FFFFFF 0%, #F0F0F5 100%);
    border: 1px solid #C3C3CD; border-radius: 14px; padding: 14px 18px 12px;
    box-shadow: 0 1px 0 rgba(255,255,255,0.95) inset,
                0 -3px 6px rgba(0,0,0,0.05) inset,
                0 4px 9px rgba(0,0,0,0.12), 0 1px 2px rgba(0,0,0,0.10);
}
[data-testid="stMetricValue"] { font-size: 1.78rem; font-weight: 700; letter-spacing: -0.02em; }
[data-testid="stMetricLabel"] { font-size: 0.85rem; color: #6E6E73; }

/* графики — панели с рамкой */
[data-testid="stPlotlyChart"] {
    background: linear-gradient(180deg, #FFFFFF 0%, #F4F4F8 100%);
    border: 1px solid #C3C3CD; border-radius: 14px;
    padding: 10px 6px 6px;
    box-shadow: 0 3px 9px rgba(0,0,0,0.11), 0 1px 2px rgba(0,0,0,0.08);
}

/* таблицы — толстая рамка, как у настоящей панели */
[data-testid="stDataFrame"] {
    border: 2px solid #B7B7C2; border-radius: 12px; background: #FFFFFF;
    box-shadow: 0 4px 10px rgba(0,0,0,0.13), 0 1px 2px rgba(0,0,0,0.08);
}

/* экспандеры, формы, карточки-контейнеры — выпуклые */
[data-testid="stExpander"] {
    border-radius: 12px !important; border: 1px solid #C3C3CD !important;
    background: linear-gradient(180deg, #FFFFFF 0%, #F4F4F8 100%) !important;
    box-shadow: 0 3px 7px rgba(0,0,0,0.10);
}
[data-testid="stForm"] {
    border-radius: 12px; border: 1px solid #C3C3CD;
    background: linear-gradient(180deg, #FFFFFF 0%, #F4F4F8 100%);
    box-shadow: 0 3px 7px rgba(0,0,0,0.10);
}
[data-testid="stVerticalBlockBorderWrapper"] {
    border-radius: 12px !important; border: 1px solid #C3C3CD !important;
    box-shadow: 0 3px 7px rgba(0,0,0,0.10) !important;
}

/* поля ввода — вдавленные, с синей рамкой при фокусе */
[data-testid="stTextInput"] input, [data-testid="stNumberInput"] input,
[data-testid="stDateInput"] input {
    border-radius: 9px !important;
    border: 1px solid #ADADB8 !important;
    background: linear-gradient(180deg, #E7E7EE 0%, #FDFDFE 45%) !important;
    box-shadow: 0 2px 3px rgba(0,0,0,0.10) inset, 0 1px 0 rgba(255,255,255,0.8);
}
[data-testid="stTextInput"] input:focus, [data-testid="stNumberInput"] input:focus,
[data-testid="stDateInput"] input:focus {
    border-color: #0A6FE0 !important;
    box-shadow: 0 0 0 3px rgba(10,111,224,0.16), 0 2px 3px rgba(0,0,0,0.10) inset !important;
}

/* сообщения-подсказки */
[data-testid="stAlert"] {
    border-radius: 12px; border: 1px solid rgba(0,0,0,0.14);
    box-shadow: 0 2px 5px rgba(0,0,0,0.08);
}

/* зона загрузки файлов */
[data-testid="stFileUploaderDropzone"] {
    border: 1px solid #ADADB8 !important; border-radius: 12px !important;
    background: linear-gradient(180deg, #FFFFFF 0%, #EFEFF4 100%) !important;
    box-shadow: 0 2px 4px rgba(0,0,0,0.09) inset;
}

/* диалоги — крупные приподнятые окна */
[data-testid="stDialog"] > div {
    border: 1px solid #B7B7C2; border-radius: 16px;
    box-shadow: 0 22px 60px rgba(0,0,0,0.35);
}
[data-testid="stDialog"] [data-testid="stVerticalBlockBorderWrapper"] { border-radius: 16px !important; }

/* переключатель периода (если отрисуется как сегмент-контрол) */
[data-testid="stSegmentedControl"] {
    background: linear-gradient(180deg, #D9D9E1 0%, #EBEBF1 100%);
    border: 1px solid #ADADB8; border-radius: 11px; padding: 3px;
    box-shadow: 0 2px 3px rgba(0,0,0,0.10) inset;
}

/* скрыть служебное: Deploy, статус Running, меню разработчика.
   ВАЖНО: сам stToolbar НЕ прячем — внутри него живёт кнопка
   «развернуть сайдбар» (stExpandSidebarButton) */
[data-testid="stStatusWidget"],
[data-testid="stAppDeployButton"], [data-testid="stDecoration"],
[data-testid="stMainMenu"], [data-testid="stMainMenuButton"],
[data-testid="stHeaderLogoContainer"] {
    display: none !important;
}
footer { visibility: hidden; }
#MainMenu { visibility: hidden; }

/* канбан */
.badge {
    display: inline-block; padding: 2px 11px; border-radius: 999px;
    font-size: 0.8rem; font-weight: 600; color: #fff;
    border: 1px solid rgba(0,0,0,0.18);
    box-shadow: 0 1px 0 rgba(255,255,255,0.35) inset, 0 1px 3px rgba(0,0,0,0.25);
}
</style>""", unsafe_allow_html=True)

db.init_db()


# ---------------------------------------------------------------- вход

def login_page():
    # окно входа строго по центру экрана
    st.markdown("""<style>
[data-testid="stMain"] > .stMainBlockContainer {
    display: flex; flex-direction: column; justify-content: center;
    min-height: calc(100vh - 4rem); max-width: 460px;
    margin: 0 auto; padding-top: 0;
}
[data-testid="stMain"] > .stMainBlockContainer > [data-testid="stVerticalBlock"] {
    justify-content: center;
}
[data-testid="stMain"] h1,
[data-testid="stMain"] [data-testid="stCaptionContainer"] {
    text-align: center;
}
[data-testid="stMain"] .stForm { text-align: left; }
</style>""", unsafe_allow_html=True)
    st.title("CRM бюро переводов")
    st.caption("Вход для сотрудников бюро")
    with st.form("login_form"):
        username = st.text_input("Логин")
        password = st.text_input("Пароль", type="password")
        if st.form_submit_button("Войти", type="primary", width="stretch"):
            user = db.check_login(username, password)
            if user:
                st.session_state["user"] = user
                st.rerun()
            else:
                st.error("Неверный логин или пароль.")


if "user" not in st.session_state:
    login_page()
    st.stop()

# Одноразовое «лечение»: в старой версии кнопка «развернуть панель» была
# случайно скрыта, поэтому у некоторых браузеров панель осталась свёрнутой.
# Один раз на браузер: если панель сейчас свёрнута — развернуть автоматически.
components.html("""
<script>
(function () {
  try {
    var w = window.parent;
    if (w.localStorage.getItem("crm_sidebar_fix") === "1") return;
    w.localStorage.setItem("crm_sidebar_fix", "1");
    var n = 0;
    var t = setInterval(function () {
      try {
        /* в новых версиях testid стоит на самой кнопке, в старых — на обёртке */
        var b = w.document.querySelector(
          '[data-testid="stExpandSidebarButton"]');
        if (b && b.tagName !== "BUTTON") b = b.querySelector("button") || b;
        if (!b) {
          var c = w.document.querySelector(
            '[data-testid="stSidebarCollapsedControl"]');
          b = c ? (c.querySelector("button") || c) : null;
        }
        if (b) { b.click(); clearInterval(t); }
      } catch (e) { clearInterval(t); }
      if (++n > 15) clearInterval(t);
    }, 300);
  } catch (e) {}
})();
</script>
""", height=0)

# ---------------------------------------------------------------- helpers

def money(v):
    try:
        if pd.isna(v):
            return "—"
        v = float(v)
    except (TypeError, ValueError):
        return "—"
    return f"{v:,.0f}".replace(",", " ") + " ₽"


def fmt_date(s):
    try:
        if s is None or pd.isna(s):
            return "—"
    except (TypeError, ValueError):
        pass
    s = str(s).strip()
    if not s:
        return "—"
    try:
        return date.fromisoformat(s[:10]).strftime("%d.%m.%Y")
    except ValueError:
        return "—"


def _to_date(s):
    try:
        if s is None or pd.isna(s):
            return None
    except (TypeError, ValueError):
        pass
    s = str(s).strip()
    if not s:
        return None
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        return None


def _eq(a, b):
    """Сравнение значений редактируемой таблицы с учётом NaN."""
    try:
        if pd.isna(a) and pd.isna(b):
            return True
    except (TypeError, ValueError):
        pass
    try:
        return abs(float(a) - float(b)) < 1e-9
    except (TypeError, ValueError):
        return str(a) == str(b)


def move_order(order_id, next_status):
    db.update_order(
        order_id, status=next_status,
        completed_at=date.today().isoformat() if next_status == "Выполнен" else "")


def _ed_key(prefix):
    """Ключ таблицы, сбрасываемый после удаления строк (чтобы чистились галочки)."""
    v = st.session_state.get(prefix + "_v", 0)
    return f"{prefix}_{v}", v


def _bump_key(prefix):
    st.session_state[prefix + "_v"] = st.session_state.get(prefix + "_v", 0) + 1


@st.dialog("Подтверждение удаления")
def confirm_delete_dialog(labels, do_delete):
    st.warning("Удалить безвозвратно (" + str(len(labels)) + " шт.): "
               + ", ".join(labels) + "?")
    c1, c2 = st.columns(2)
    if c1.button("Удалить", type="primary", width="stretch"):
        deleted, failed = do_delete()
        if failed:
            st.error("Не удалось удалить (есть связанные заказы): "
                     + ", ".join(failed))
            if st.button("Готово", width="stretch"):
                st.rerun()
        else:
            st.rerun()
    if c2.button("Отмена", width="stretch"):
        st.rerun()


# ---------------------------------------------------------------- новый заказ

@st.dialog("Новый заказ", width="large")
def add_order_dialog():
    clients_df = db.df_clients_stats()
    tr_df = db.df_translators_stats()
    rates_df = db.df_rates()
    if rates_df.empty:
        st.warning("Сначала добавьте расценки (раздел «Расценки»).")
        return
    pairs = sorted(rates_df["lang_pair"].unique().tolist())
    c1, c2 = st.columns(2)
    client_choice = c1.selectbox("Клиент", [NEW_CLIENT] + clients_df["name"].tolist())
    pair = c2.selectbox("Языковая пара", pairs)
    new_name = ""
    if client_choice == NEW_CLIENT:
        new_name = c1.text_input("Имя нового клиента",
                                 placeholder="Например: ООО «Ромашка»")
    topics_for_pair = sorted(rates_df.loc[rates_df["lang_pair"] == pair, "topic"].tolist())
    topic = c2.selectbox("Тематика", topics_for_pair)
    pages = c1.number_input("Объём, страниц", min_value=0.5, max_value=10000.0,
                            value=5.0, step=0.5)
    translator = c2.selectbox("Исполнитель (необязательно)",
                              [NO_TR] + tr_df["name"].tolist())
    due = st.date_input("Срок сдачи", value=date.today() + timedelta(days=7))
    rate_row = rates_df.loc[(rates_df["lang_pair"] == pair) & (rates_df["topic"] == topic),
                            "price_per_page"]
    if rate_row.empty:
        st.error("Для этой пары и тематики нет расценки — добавьте её в разделе «Расценки».")
        return
    rate_val = float(rate_row.iloc[0])
    st.info(f"Расчёт стоимости: {pages:g} стр. × {money(rate_val)} = {money(rate_val * pages)}")
    if st.button("Создать заказ", type="primary", width="stretch"):
        if client_choice == NEW_CLIENT:
            if not new_name.strip():
                st.error("Введите имя нового клиента.")
                return
            client_id = db.add_client(new_name)
        else:
            client_id = int(clients_df.loc[clients_df["name"] == client_choice, "id"].iloc[0])
        tr_id = None
        if translator != NO_TR:
            tr_id = int(tr_df.loc[tr_df["name"] == translator, "id"].iloc[0])
        db.add_order(client_id, tr_id, pair, topic, pages, due.isoformat())
        st.rerun()


# ---------------------------------------------------------------- страницы

def render_dashboard():
    role = st.session_state["user"]["role"]
    m = db.dashboard_stats()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Заказов в работе", m["v_rabote"])
    c2.metric("Новых заказов", m["novyh"])
    if role == "admin":
        c3.metric("Доход (выполненные)", money(m["income"]))
        c4.metric("Средний чек", money(m["avg_check"]))
    else:
        c3.metric("На проверке", m["na_proverke"])
        c4.metric("Выполнено, шт.", m["done"])

    left, right = st.columns(2)
    with left:
        st.subheader("Активные заказы по тематикам")
        tdf = db.topics_active()
        if tdf.empty:
            st.info("Активных заказов нет.")
        else:
            fig = px.pie(tdf, names="topic", values="cnt", hole=0.45,
                         color_discrete_sequence=PALETTE)
            fig.update_layout(margin=dict(l=10, r=10, t=10, b=10), height=330)
            st.plotly_chart(fig, config={"displayModeBar": False})
    with right:
        st.subheader("Заказы по статусам")
        sdf = db.status_counts().set_index("status").reindex(db.STATUSES).fillna(0).reset_index()
        sdf["cnt"] = sdf["cnt"].astype(int)
        fig = px.bar(sdf, x="cnt", y="status", orientation="h", color="status",
                     color_discrete_map=STATUS_COLORS, text="cnt")
        fig.update_traces(textposition="outside", textfont_size=13,
                          cliponaxis=False, width=0.55)
        fig.update_layout(margin=dict(l=10, r=40, t=10, b=10), height=330,
                          showlegend=False,
                          yaxis=dict(categoryorder="array", categoryarray=db.STATUSES[::-1],
                                     title=None, tickfont=dict(size=13)),
                          xaxis=dict(visible=False, range=[0, sdf["cnt"].max() * 1.18]),
                          paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig, config={"displayModeBar": False})

    if role == "admin":
        st.subheader("Доход по месяцам (выполненные заказы)")
        periods = ["3 месяца", "6 месяцев", "12 месяцев", "Всё время"]
        if hasattr(st, "segmented_control"):
            period = st.segmented_control("Период", periods, default="6 месяцев",
                                          key="inc_period")
        else:
            period = st.radio("Период", periods, horizontal=True, key="inc_period")
        period = period or "6 месяцев"
        idf = db.income_by_month()
        if idf.empty:
            st.info("Пока нет выполненных заказов.")
        else:
            n = {"3 месяца": 3, "6 месяцев": 6, "12 месяцев": 12, "Всё время": None}[period]
            if n:
                idf = idf.tail(n)
            idf["label"] = [f"{MONTHS_RU[int(ym[5:7]) - 1]} {ym[:4]}" for ym in idf["ym"]]
            idf["txt"] = [f"{v:,.0f}".replace(",", " ") for v in idf["total"]]
            fig = px.bar(idf, x="label", y="total", color_discrete_sequence=["#007AFF"],
                         text="txt")
            fig.update_traces(textposition="outside", textfont_size=12,
                              cliponaxis=False,
                              hovertemplate="%{x}: %{y:,.0f} ₽<extra></extra>")
            fig.update_layout(margin=dict(l=10, r=10, t=18, b=10), height=330,
                              xaxis_title=None,
                              yaxis=dict(visible=False,
                                         range=[0, idf["total"].max() * 1.18]),
                              paper_bgcolor="rgba(0,0,0,0)",
                              plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig, config={"displayModeBar": False})


@st.fragment(run_every="300s")
def dashboard_fragment():
    render_dashboard()


def page_dashboard():
    st.header("Дашборд")
    tc, bc = st.columns([3, 1.4], vertical_alignment="center")
    with tc:
        auto = st.toggle("Автообновление (раз в 5 минут)", value=True, key="dash_auto",
                         help="Заказы, добавленные коллегами на другом компьютере, "
                              "появляются здесь сами. Если рядом никто не работает — "
                              "можно выключить.")
    with bc:
        if st.button("Обновить сейчас", width="stretch"):
            st.rerun()
    if auto:
        dashboard_fragment()
    else:
        render_dashboard()


def page_orders():
    st.header("Заказы")
    st.caption("Таблицу можно править прямо здесь: статус, объём, срок и исполнитель "
               "сохраняются автоматически. Стоимость пересчитывается по расценкам. "
               "Для удаления отметьте строки галочкой «Удалить» и нажмите красную кнопку.")
    df = db.df_orders()
    clients_df = db.df_clients_stats()
    tr_df = db.df_translators_stats()
    pairs = sorted(db.df_rates()["lang_pair"].unique().tolist()) or ["—"]

    if st.button("Добавить заказ", type="primary"):
        add_order_dialog()

    if df.empty:
        st.info("Заказов пока нет. Нажмите «Добавить заказ».")
        return

    display = pd.DataFrame({
        "№": df["number"].astype(str),
        "Клиент": df["client"],
        "Языковая пара": df["lang_pair"],
        "Тематика": df["topic"],
        "Страниц": df["pages"].astype(float),
        "Стоимость": [money(p) for p in df["price"]],
        "Статус": df["status"],
        "Срок": [_to_date(s) for s in df["due_date"]],
        "Исполнитель": df["translator"].fillna(NO_TR),
        "Создан": [_to_date(s) for s in df["created_at"]],
        "Удалить": False,
    })
    display.index = pd.Index(df["id"].astype(int))
    disp = display
    client_to_id = {v: int(k) for k, v in zip(clients_df["id"], clients_df["name"])}
    tr_to_id = {v: int(k) for k, v in zip(tr_df["id"], tr_df["name"])}
    id_to_num = {int(r.id): int(r.number) for r in df.itertuples()}

    h = st.slider("Высота таблицы", 260, 1200, 640, step=20, key="orders_h",
                  help="Потяните ползунок, чтобы сделать таблицу выше или ниже")
    key, v = _ed_key("orders_ed")
    ed = st.data_editor(
        disp, hide_index=True, num_rows="fixed", width="stretch", height=int(h),
        key=key,
        column_order=["Удалить", "№", "Клиент", "Языковая пара", "Тематика", "Страниц",
                      "Стоимость", "Статус", "Срок", "Исполнитель", "Создан"],
        column_config={
            "№": st.column_config.TextColumn("№", disabled=True,
                help="Номер заказа"),
            "Клиент": st.column_config.SelectboxColumn("Клиент", options=clients_df["name"].tolist(), required=True),
            "Языковая пара": st.column_config.SelectboxColumn("Языковая пара", options=pairs, required=True),
            "Тематика": st.column_config.SelectboxColumn("Тематика", options=db.TOPICS, required=True),
            "Страниц": st.column_config.NumberColumn("Страниц", min_value=0.5, step=0.5),
            "Стоимость": st.column_config.TextColumn("Стоимость", disabled=True),
            "Статус": st.column_config.SelectboxColumn("Статус", options=db.STATUSES, required=True),
            "Срок": st.column_config.DateColumn("Срок", format="DD.MM.YYYY"),
            "Исполнитель": st.column_config.SelectboxColumn("Исполнитель", options=[NO_TR] + tr_df["name"].tolist()),
            "Создан": st.column_config.DateColumn("Создан", format="DD.MM.YYYY", disabled=True),
            "Удалить": st.column_config.CheckboxColumn("Удалить",
                help="Отметьте строки и нажмите «Удалить отмеченные»"),
        },
    )

    changed_any = False
    cmp_cols = ["Клиент", "Языковая пара", "Тематика", "Страниц", "Статус", "Срок", "Исполнитель"]
    for oid in ed.index:
        if oid not in disp.index:
            continue
        row_e, row_b = ed.loc[oid], disp.loc[oid]
        changed = [c for c in cmp_cols if not _eq(row_e[c], row_b[c])]
        if not changed:
            continue
        changed_any = True
        upd = {}
        if "Клиент" in changed:
            upd["client_id"] = client_to_id[row_e["Клиент"]]
        if "Исполнитель" in changed:
            upd["translator_id"] = tr_to_id.get(row_e["Исполнитель"])
        if "Страниц" in changed:
            upd["pages"] = float(row_e["Страниц"] or 0)
        if {"Языковая пара", "Тематика", "Страниц"} & set(changed):
            rate = db.find_rate(row_e["Языковая пара"], row_e["Тематика"])
            if rate is not None:
                upd["price"] = round(rate * float(row_e["Страниц"] or 0), 2)
        if "Статус" in changed:
            upd["status"] = row_e["Статус"]
            upd["completed_at"] = date.today().isoformat() if row_e["Статус"] == "Выполнен" else ""
        if "Срок" in changed:
            upd["due_date"] = "" if pd.isna(row_e["Срок"]) else str(row_e["Срок"])[:10]
        db.update_order(int(oid), **upd)
    if changed_any:
        st.rerun()

    sel_ids = [int(i) for i in ed.index if bool(ed.loc[i, "Удалить"])]
    if st.button(f"Удалить отмеченные ({len(sel_ids)})", type="primary",
                 disabled=not sel_ids, key="del_orders"):
        def _do():
            for oid in sel_ids:
                db.delete_order(oid)
            _bump_key("orders_ed")
            return len(sel_ids), []
        confirm_delete_dialog([f"№{id_to_num[i]}" for i in sel_ids], _do)


def page_kanban():
    st.header("Канбан-доска")
    st.caption("Стрелка → передвигает карточку в следующий столбец, ← возвращает назад. "
               "При наведении на кнопку подсказка, куда переедет заказ. Статус можно "
               "менять и в разделе «Заказы».")
    df = db.df_orders()
    cols = st.columns(len(db.STATUSES))
    for i, (col, status) in enumerate(zip(cols, db.STATUSES)):
        sub = df[df["status"] == status]
        with col:
            st.markdown(f'<span class="badge" style="background:{STATUS_COLORS[status]}">'
                        f"{status} · {len(sub)}</span>", unsafe_allow_html=True)
            st.write("")
            if sub.empty:
                st.caption("пусто")
            for r in sub.itertuples():
                with st.container(border=True):
                    st.markdown(f"**№{int(r.number)}** · {r.client}")
                    st.caption(f"{r.lang_pair} · {r.topic}")
                    st.caption(f"{money(r.price)} · срок {fmt_date(r.due_date)}")
                    b1, b2 = st.columns(2)
                    if i > 0:
                        b1.button("←", key=f"mvb_{int(r.id)}", on_click=move_order,
                                  args=(int(r.id), db.STATUSES[i - 1]), width="stretch",
                                  help=f"Вернуть в «{db.STATUSES[i - 1]}»")
                    if i < len(db.STATUSES) - 1:
                        b2.button("→", key=f"mvf_{int(r.id)}", on_click=move_order,
                                  args=(int(r.id), db.STATUSES[i + 1]), width="stretch",
                                  help=f"Передвинуть в «{db.STATUSES[i + 1]}»")


def page_clients():
    st.header("Клиенты")
    df = db.df_clients_stats()
    disp = pd.DataFrame({
        "Название / имя": df["name"],
        "Контактное лицо": df["contact"],
        "Телефон": df["phone"],
        "E-mail": df["email"],
        "Заметки": df["notes"],
        "Заказов": df["orders_cnt"],
        "Удалить": False,
    })
    disp = disp.set_index(pd.Index(df["id"].astype(int)))
    id_to_name = {int(r.id): r.name for r in df.itertuples()}

    key, v = _ed_key("clients_ed")
    ed = st.data_editor(
        disp, hide_index=True, num_rows="fixed", width="stretch",
        key=key,
        column_order=["Удалить", "Название / имя", "Контактное лицо", "Телефон",
                      "E-mail", "Заметки", "Заказов"],
        column_config={
            "Название / имя": st.column_config.TextColumn("Название / имя", required=True),
            "Контактное лицо": st.column_config.TextColumn("Контактное лицо"),
            "Телефон": st.column_config.TextColumn("Телефон"),
            "E-mail": st.column_config.TextColumn("E-mail"),
            "Заметки": st.column_config.TextColumn("Заметки"),
            "Заказов": st.column_config.NumberColumn("Заказов", disabled=True),
            "Удалить": st.column_config.CheckboxColumn("Удалить",
                help="Отметьте строки и нажмите «Удалить отмеченные»"),
        },
    )
    fields = {"Название / имя": "name", "Контактное лицо": "contact", "Телефон": "phone",
              "E-mail": "email", "Заметки": "notes"}
    upd_any = False
    for oid in ed.index:
        if oid not in disp.index:
            continue
        row_e, row_b = ed.loc[oid], disp.loc[oid]
        upd = {}
        for col, field in fields.items():
            if not _eq(row_e[col], row_b[col]):
                upd[field] = "" if pd.isna(row_e[col]) else str(row_e[col])
        if upd:
            upd_any = True
            db.update_client(int(oid), **upd)
    if upd_any:
        st.rerun()

    sel_ids = [int(i) for i in ed.index if bool(ed.loc[i, "Удалить"])]
    if st.button(f"Удалить отмеченные ({len(sel_ids)})", type="primary",
                 disabled=not sel_ids, key="del_clients"):
        def _do():
            ok, failed = 0, []
            for cid in sel_ids:
                if db.delete_client(cid):
                    ok += 1
                else:
                    failed.append(id_to_name[cid])
            _bump_key("clients_ed")
            return ok, failed
        confirm_delete_dialog([id_to_name[i] for i in sel_ids], _do)

    with st.expander("Добавить клиента"):
        with st.form("add_client_form", clear_on_submit=True):
            n = st.text_input("Название или имя")
            contact = st.text_input("Контактное лицо")
            phone = st.text_input("Телефон")
            email = st.text_input("E-mail")
            notes = st.text_input("Заметки")
            if st.form_submit_button("Добавить", type="primary"):
                if n.strip():
                    db.add_client(n, contact, phone, email, notes)
                    st.rerun()
                else:
                    st.warning("Введите название или имя клиента.")


def page_translators():
    st.header("Переводчики")
    df = db.df_translators_stats()
    disp = pd.DataFrame({
        "Имя": df["name"],
        "Языки": df["langs"],
        "Заметки": df["notes"],
        "Загрузка": df["active_cnt"],
        "Удалить": False,
    })
    disp = disp.set_index(pd.Index(df["id"].astype(int)))
    id_to_name = {int(r.id): r.name for r in df.itertuples()}

    key, v = _ed_key("tr_ed")
    ed = st.data_editor(
        disp, hide_index=True, num_rows="fixed", width="stretch",
        key=key,
        column_order=["Удалить", "Имя", "Языки", "Заметки", "Загрузка"],
        column_config={
            "Имя": st.column_config.TextColumn("Имя", required=True),
            "Языки": st.column_config.TextColumn("Языки"),
            "Заметки": st.column_config.TextColumn("Заметки"),
            "Загрузка": st.column_config.ProgressColumn(
                "Загрузка", min_value=0, max_value=5, format="%d",
                help="Активных заказов (Новый / В работе / На проверке)"),
            "Удалить": st.column_config.CheckboxColumn("Удалить",
                help="Отметьте строки и нажмите «Удалить отмеченные»"),
        },
    )
    upd_any = False
    for oid in ed.index:
        if oid not in disp.index:
            continue
        row_e, row_b = ed.loc[oid], disp.loc[oid]
        upd = {}
        for col, field in [("Имя", "name"), ("Языки", "langs"), ("Заметки", "notes")]:
            if not _eq(row_e[col], row_b[col]):
                upd[field] = "" if pd.isna(row_e[col]) else str(row_e[col])
        if upd:
            upd_any = True
            db.update_translator(int(oid), **upd)
    if upd_any:
        st.rerun()

    sel_ids = [int(i) for i in ed.index if bool(ed.loc[i, "Удалить"])]
    if st.button(f"Удалить отмеченные ({len(sel_ids)})", type="primary",
                 disabled=not sel_ids, key="del_trs"):
        def _do():
            ok, failed = 0, []
            for tid in sel_ids:
                if db.delete_translator(tid):
                    ok += 1
                else:
                    failed.append(id_to_name[tid])
            _bump_key("tr_ed")
            return ok, failed
        confirm_delete_dialog([id_to_name[i] for i in sel_ids], _do)

    with st.expander("Добавить переводчика"):
        with st.form("add_tr_form", clear_on_submit=True):
            n = st.text_input("Имя")
            langs = st.text_input("Языки (например: Английский, Немецкий)")
            if st.form_submit_button("Добавить", type="primary"):
                if n.strip():
                    db.add_translator(n, langs)
                    st.rerun()
                else:
                    st.warning("Введите имя переводчика.")


def page_rates():
    st.header("Расценки")
    st.caption("Цена за одну переводческую страницу (1800 знаков с пробелами). "
               "Стоимость заказа считается автоматически: объём в страницах × расценка. "
               "Раздел виден только админу.")
    df = db.df_rates()
    disp = pd.DataFrame({
        "Языковая пара": df["lang_pair"],
        "Тематика": df["topic"],
        "Цена за страницу": df["price_per_page"].astype(float),
        "Удалить": False,
    })
    disp = disp.set_index(pd.Index(df["id"].astype(int)))
    id_to_label = {int(r.id): f"{r.lang_pair} · {r.topic}" for r in df.itertuples()}

    key, v = _ed_key("rates_ed")
    ed = st.data_editor(
        disp, hide_index=True, num_rows="fixed", width="stretch",
        key=key,
        column_order=["Удалить", "Языковая пара", "Тематика", "Цена за страницу"],
        column_config={
            "Языковая пара": st.column_config.TextColumn("Языковая пара", required=True),
            "Тематика": st.column_config.SelectboxColumn("Тематика", options=db.TOPICS, required=True),
            "Цена за страницу": st.column_config.NumberColumn("Цена за страницу", min_value=0.0, step=50.0),
            "Удалить": st.column_config.CheckboxColumn("Удалить",
                help="Отметьте строки и нажмите «Удалить отмеченные»"),
        },
    )
    upd_any = False
    for oid in ed.index:
        if oid not in disp.index:
            continue
        row_e, row_b = ed.loc[oid], disp.loc[oid]
        upd = {}
        if not _eq(row_e["Языковая пара"], row_b["Языковая пара"]):
            upd["lang_pair"] = str(row_e["Языковая пара"])
        if not _eq(row_e["Тематика"], row_b["Тематика"]):
            upd["topic"] = str(row_e["Тематика"])
        if not _eq(row_e["Цена за страницу"], row_b["Цена за страницу"]):
            upd["price_per_page"] = float(row_e["Цена за страницу"])
        if upd:
            ok = db.update_rate(int(oid), **upd)
            if not ok:
                st.error("Не удалось сохранить: расценка для такой пары и тематики уже существует.")
            else:
                upd_any = True
    if upd_any:
        st.rerun()

    sel_ids = [int(i) for i in ed.index if bool(ed.loc[i, "Удалить"])]
    if st.button(f"Удалить отмеченные ({len(sel_ids)})", type="primary",
                 disabled=not sel_ids, key="del_rates"):
        def _do():
            for rid in sel_ids:
                db.delete_rate(rid)
            _bump_key("rates_ed")
            return len(sel_ids), []
        confirm_delete_dialog([id_to_label[i] for i in sel_ids], _do)

    with st.expander("Добавить расценку"):
        with st.form("add_rate_form", clear_on_submit=True):
            pair = st.text_input("Языковая пара (например: Английский → Русский)")
            topic = st.selectbox("Тематика", db.TOPICS)
            price = st.number_input("Цена за страницу, ₽", min_value=0.0, value=500.0, step=50.0)
            if st.form_submit_button("Добавить", type="primary"):
                if pair.strip():
                    if db.add_rate(pair, topic, price):
                        st.rerun()
                    else:
                        st.error("Такая языковая пара с этой тематикой уже есть.")
                else:
                    st.warning("Введите языковую пару.")


def page_users():
    st.header("Пользователи")
    st.caption("Каждый сотрудник входит со своим логином и паролем. "
               "Админ видит всё, включая деньги и расценки; сотрудник — заказы, "
               "канбан, клиентов и переводчиков. Пароли хранятся только в виде хэша.")
    me = st.session_state["user"]
    df = db.get_users()
    disp = pd.DataFrame({
        "Логин": df["username"],
        "Имя": df["display_name"],
        "Роль": df["role"].map(ROLE_LABELS),
        "Создан": [_to_date(s) for s in df["created_at"]],
        "Удалить": False,
    })
    disp = disp.set_index(pd.Index(df["id"].astype(int)))
    id_to_label = {int(r.id): f"{r.display_name} ({r.username})" for r in df.itertuples()}

    key, v = _ed_key("users_ed")
    ed = st.data_editor(
        disp, hide_index=True, num_rows="fixed", width="stretch",
        key=key,
        column_order=["Удалить", "Логин", "Имя", "Роль", "Создан"],
        column_config={
            "Логин": st.column_config.TextColumn("Логин", required=True),
            "Имя": st.column_config.TextColumn("Имя (как показывать)"),
            "Роль": st.column_config.SelectboxColumn("Роль",
                options=list(ROLE_LABELS.values()), required=True),
            "Создан": st.column_config.DateColumn("Создан", format="DD.MM.YYYY", disabled=True),
            "Удалить": st.column_config.CheckboxColumn("Удалить"),
        },
    )
    upd_any = False
    for uid in ed.index:
        if uid not in disp.index:
            continue
        row_e, row_b = ed.loc[uid], disp.loc[uid]
        upd = {}
        if not _eq(row_e["Логин"], row_b["Логин"]):
            upd["username"] = str(row_e["Логин"]).strip()
        if not _eq(row_e["Имя"], row_b["Имя"]):
            upd["display_name"] = "" if pd.isna(row_e["Имя"]) else str(row_e["Имя"])
        if not _eq(row_e["Роль"], row_b["Роль"]):
            if int(uid) == me["id"]:
                st.warning("Свою роль менять нельзя — иначе разжалуете сами себя.")
            else:
                upd["role"] = ROLE_TO_EN[str(row_e["Роль"])]
        if upd:
            ok = db.update_user(int(uid), **upd)
            if not ok:
                st.error("Не удалось сохранить: такой логин уже существует.")
            else:
                upd_any = True
                if int(uid) == me["id"] and "display_name" in upd:
                    me["display_name"] = upd["display_name"] or me["username"]
    if upd_any:
        st.rerun()

    sel_ids = [int(i) for i in ed.index
               if bool(ed.loc[i, "Удалить"]) and int(i) != me["id"]]
    if me["id"] in [int(i) for i in ed.index if bool(ed.loc[i, "Удалить"])]:
        st.caption("Свою учётную запись удалить нельзя — галочка напротив вас игнорируется.")
    if st.button(f"Удалить отмеченные ({len(sel_ids)})", type="primary",
                 disabled=not sel_ids, key="del_users"):
        def _do():
            ok, failed = 0, []
            for uid in sel_ids:
                if db.delete_user(uid):
                    ok += 1
                else:
                    failed.append(id_to_label[uid])
            _bump_key("users_ed")
            return ok, failed
        confirm_delete_dialog([id_to_label[i] for i in sel_ids], _do)

    with st.expander("Добавить пользователя"):
        with st.form("add_user_form", clear_on_submit=True):
            un = st.text_input("Логин")
            dn = st.text_input("Имя (как показывать)")
            pw = st.text_input("Пароль", type="password")
            role = st.selectbox("Роль", list(ROLE_LABELS.values()))
            if st.form_submit_button("Добавить", type="primary"):
                if not un.strip() or not pw:
                    st.warning("Введите логин и пароль.")
                elif db.add_user(un, pw, dn, ROLE_TO_EN[role]):
                    st.rerun()
                else:
                    st.error("Такой логин уже есть.")

    with st.expander("Сменить пароль любому пользователю"):
        with st.form("chpw_form", clear_on_submit=True):
            df_u = db.get_users()
            labels = [f"{r.display_name} ({r.username})" for r in df_u.itertuples()]
            who = st.selectbox("Для кого", labels)
            pw1 = st.text_input("Новый пароль", type="password")
            if st.form_submit_button("Сменить", type="primary"):
                if not pw1:
                    st.warning("Введите новый пароль.")
                else:
                    uid = int(df_u.iloc[labels.index(who)]["id"])
                    db.update_password(uid, pw1)
                    st.success("Пароль изменён.")


@st.dialog("Восстановление данных")
def confirm_restore_dialog(data):
    st.warning("Текущие заказы, клиенты, переводчики и расценки будут заменены "
               "данными из копии. Учётные записи останутся. Продолжить?")
    c1, c2 = st.columns(2)
    if c1.button("Восстановить", type="primary", width="stretch"):
        total, err = db.import_json(data)
        if err:
            st.error(err)
            if st.button("Готово", width="stretch"):
                st.rerun()
        else:
            for p in ("orders_ed", "clients_ed", "tr_ed", "rates_ed", "users_ed"):
                _bump_key(p)
            st.rerun()
    if c2.button("Отмена", width="stretch"):
        st.rerun()


@st.dialog("Точно удалить всё?")
def confirm_clear_dialog():
    st.error("Вы уверены? Точно? Это действие НЕОБРАТИМО: будут стёрты все заказы, "
             "клиенты, переводчики и расценки. Восстановить их будет нельзя.")
    c1, c2 = st.columns(2)
    if c1.button("Да, удалить всё безвозвратно", type="primary", width="stretch"):
        db.clear_all_data()
        for p in ("orders_ed", "clients_ed", "tr_ed", "rates_ed"):
            _bump_key(p)
        st.rerun()
    if c2.button("Отмена", width="stretch"):
        st.rerun()


def page_backups():
    st.header("Резервные копии")
    st.caption("Копия содержит заказы, клиентов, переводчиков и расценки. "
               "Учётные записи (логины и пароли) в копию не входят — их нельзя "
               "случайно потерять или унести. Так же копия используется для переноса "
               "данных с компьютера в облако и обратно.")
    st.subheader("Скачать копию")
    st.download_button("Скачать копию данных (JSON)",
                       data=db.export_json(),
                       file_name=f"crm_backup_{date.today().isoformat()}.json",
                       mime="application/json")

    st.divider()
    st.subheader("Восстановить из копии")
    up = st.file_uploader("Файл копии (.json)", type=["json"])
    if up is not None:
        try:
            data = json.loads(up.getvalue().decode("utf-8"))
            assert isinstance(data, dict) and all(
                k in data and isinstance(data[k], list)
                for k in ("clients", "translators", "rates", "orders"))
        except Exception:
            st.error("Не удалось прочитать файл — это не копия этой CRM.")
            data = None
        if data is not None:
            st.info(f"В копии: клиентов {len(data['clients'])}, переводчиков "
                    f"{len(data['translators'])}, расценок {len(data['rates'])}, "
                    f"заказов {len(data['orders'])}.")
            if st.button("Восстановить (заменить текущие данные)", type="primary"):
                confirm_restore_dialog(data)

    st.divider()
    st.subheader("Начать с чистого листа")
    st.caption("Удаляет все демо-данные и рабочие записи одним нажатием. "
               "Учётные записи остаются. Доступно только администратору: "
               "перед удалением нужно ввести пароль.")
    pw = st.text_input("Пароль администратора", type="password", key="clear_pw")
    if st.button("Очистить все данные"):
        if not pw:
            st.warning("Сначала введите пароль администратора — без него удаление не начнётся.")
        elif db.check_login(st.session_state["user"]["username"], pw):
            confirm_clear_dialog()
        else:
            st.error("Неверный пароль. Данные не тронуты.")


# ---------------------------------------------------------------- навигация

PAGES = {
    "Дашборд": (page_dashboard, None),
    "Заказы": (page_orders, None),
    "Канбан": (page_kanban, None),
    "Клиенты": (page_clients, None),
    "Переводчики": (page_translators, None),
    "Расценки": (page_rates, "admin"),
    "Пользователи": (page_users, "admin"),
    "Резервные копии": (page_backups, "admin"),
}

role = st.session_state["user"]["role"]

with st.sidebar:
    st.title("CRM бюро переводов")
    visible = [name for name, (_fn, req) in PAGES.items()
               if req is None or req == role]
    page = st.radio("Раздел", visible, label_visibility="collapsed")
    st.divider()
    u = st.session_state["user"]
    st.caption(f"Вы вошли как **{u['display_name']}**")
    with st.expander("Сменить свой пароль"):
        with st.form("own_pw_form", clear_on_submit=True):
            pw = st.text_input("Новый пароль", type="password")
            if st.form_submit_button("Сменить", width="stretch"):
                if pw:
                    db.update_password(u["id"], pw)
                    st.success("Пароль изменён.")
                else:
                    st.warning("Введите новый пароль.")
    if st.button("Выйти"):
        del st.session_state["user"]
        st.rerun()

PAGES[page][0]()
