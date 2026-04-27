"""
広報活動 集計・確認アプリ V2.0（MerginMaps連携版）
Streamlit + Supabase
役割：一覧表示・集計のみ（入力はMerginMaps→QGISが担当）
"""

import streamlit as st
from datetime import date, timedelta

st.set_page_config(
    page_title="広報活動 集計・確認",
    page_icon="📊",
    layout="centered",
    initial_sidebar_state="collapsed",
)

st.markdown("""
<style>
  html, body, [class*="css"] {
    font-family: 'Hiragino Sans', 'Noto Sans JP', sans-serif;
  }
  .block-container { padding: 1.5rem 1rem 3rem; max-width: 680px; }
  .stButton > button {
    width: 100%; height: 3rem;
    font-size: 1rem; font-weight: 700;
    border-radius: 12px; margin-top: 0.3rem;
  }
  .app-title {
    text-align: center; padding: 1rem 0 0.3rem;
    font-size: 1.4rem; font-weight: 800;
    color: #1a472a; letter-spacing: 0.04em;
  }
  .app-subtitle {
    text-align: center; font-size: 0.85rem;
    color: #666; margin-bottom: 1.4rem;
  }
  .login-box {
    background: #f4faf6; border: 1.5px solid #2d6a4f;
    border-radius: 16px; padding: 2rem 1.5rem 1.5rem;
    margin: 2rem auto; max-width: 360px;
  }
  .metric-card {
    background: var(--color-background-secondary);
    border: 1px solid var(--color-border-tertiary);
    border-radius: 12px; padding: 0.8rem 1rem;
    text-align: center; margin-bottom: 0.5rem;
  }
  .metric-val { font-size: 1.6rem; font-weight: 700; color: #1a472a; }
  .metric-label { font-size: 0.8rem; color: #666; margin-top: 2px; }
  div[data-testid="stTabs"] button { font-size: 0.95rem; font-weight: 600; }
</style>
""", unsafe_allow_html=True)


# ============================================================
# Supabase クライアント
# ============================================================
@st.cache_resource
def get_supabase():
    try:
        from supabase import create_client
        return create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])
    except Exception as e:
        st.error(f"DB接続エラー: {e}")
        return None


# ============================================================
# セッション状態
# ============================================================
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False

# ============================================================
# タイトル
# ============================================================
st.markdown('<div class="app-title">📊 広報活動 集計・確認</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="app-subtitle">MerginMapsで記録した配布活動データを確認・集計できます</div>',
    unsafe_allow_html=True
)

# ============================================================
# 合言葉認証
# ============================================================
PASSPHRASE = "nora"

if not st.session_state.authenticated:
    st.markdown('<div class="login-box">', unsafe_allow_html=True)
    st.markdown("#### 🔑 合言葉を入力してください")
    st.caption("このアプリを利用するには合言葉が必要です。")
    with st.form("login_form"):
        entered = st.text_input("合言葉", type="password",
                                placeholder="合言葉を入力", label_visibility="collapsed")
        login_btn = st.form_submit_button("確認する", type="primary")
    if login_btn:
        if entered == PASSPHRASE:
            st.session_state.authenticated = True
            st.rerun()
        else:
            st.error("合言葉が違います。もう一度お試しください。")
    st.markdown('</div>', unsafe_allow_html=True)
    st.stop()


# ============================================================
# 認証後：メインコンテンツ
# ============================================================
supabase = get_supabase()

if supabase is None:
    st.stop()

tab1, tab2, tab3 = st.tabs(["📌 定点配布", "🏘 戸別配布", "📈 サマリー"])


# ============================================================
# 共通：絞り込みフィルター
# ============================================================
def render_filters(key_prefix: str):
    col1, col2, col3 = st.columns([2, 2, 2])
    with col1:
        date_from = st.date_input(
            "開始日", value=None, key=f"{key_prefix}_from",
            help="この日以降のデータを表示"
        )
    with col2:
        date_to = st.date_input(
            "終了日", value=None, key=f"{key_prefix}_to",
            help="この日以前のデータを表示"
        )
    with col3:
        pic = st.text_input(
            "担当者名", placeholder="空白で全件", key=f"{key_prefix}_pic"
        )
    col4, col5 = st.columns([3, 1])
    with col4:
        oaza = st.text_input(
            "大字名で絞込み", placeholder="例: 上田", key=f"{key_prefix}_oaza"
        )
    with col5:
        btn = st.button("🔍 表示", key=f"{key_prefix}_btn", type="primary")
    return date_from, date_to, pic, oaza, btn


# ============================================================
# 共通：クエリ実行 & テーブル表示
# ============================================================
def fetch_and_show(table: str, date_from, date_to, pic: str, oaza: str):
    import pandas as pd

    try:
        query = (
            supabase.table(table)
            .select("ActivityDate, MaterialType, Quantity, PIC, city_name, oaza_name, created_at")
            .order("ActivityDate", desc=True)
            .limit(500)
        )
        if date_from:
            query = query.gte("ActivityDate", date_from.isoformat())
        if date_to:
            query = query.lte("ActivityDate", date_to.isoformat())
        if pic.strip():
            query = query.ilike("PIC", f"%{pic.strip()}%")
        if oaza.strip():
            query = query.ilike("oaza_name", f"%{oaza.strip()}%")

        res = query.execute()

        if not res.data:
            st.info("該当するデータがありません。")
            return

        df = pd.DataFrame(res.data).rename(columns={
            "ActivityDate": "実施日",
            "MaterialType": "資料種別",
            "Quantity":     "配布数量",
            "PIC":          "担当者名",
            "city_name":    "市町村",
            "oaza_name":    "大字",
            "created_at":   "登録日時",
        })

        total_qty  = int(df["配布数量"].sum())
        total_rows = len(df)

        # サマリー指標
        c1, c2, c3 = st.columns(3)
        with c1:
            st.markdown(
                f'<div class="metric-card">'
                f'<div class="metric-val">{total_rows}</div>'
                f'<div class="metric-label">件数</div></div>',
                unsafe_allow_html=True
            )
        with c2:
            st.markdown(
                f'<div class="metric-card">'
                f'<div class="metric-val">{total_qty:,}</div>'
                f'<div class="metric-label">合計配布数（部）</div></div>',
                unsafe_allow_html=True
            )
        with c3:
            unique_oaza = df["大字"].nunique()
            st.markdown(
                f'<div class="metric-card">'
                f'<div class="metric-val">{unique_oaza}</div>'
                f'<div class="metric-label">大字数</div></div>',
                unsafe_allow_html=True
            )

        # 大字別集計（折りたたみ）
        with st.expander("大字別 集計を見る"):
            oaza_df = (
                df.groupby(["市町村", "大字"])["配布数量"]
                .sum()
                .reset_index()
                .sort_values("配布数量", ascending=False)
                .rename(columns={"配布数量": "合計配布数"})
            )
            st.dataframe(
                oaza_df, use_container_width=True, hide_index=True,
                column_config={
                    "合計配布数": st.column_config.NumberColumn(format="%d 部")
                }
            )

        # 明細テーブル
        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "配布数量": st.column_config.NumberColumn(format="%d 部"),
                "登録日時": st.column_config.DatetimeColumn(format="YYYY/MM/DD HH:mm"),
            }
        )

    except Exception as e:
        st.error(f"データ取得エラー: {e}")


# ============================================================
# タブ1: 定点配布 一覧
# ============================================================
with tab1:
    st.markdown("##### 定点配布の記録一覧")
    st.caption("MerginMapsで記録した定点配布（ポイントデータ）の確認")
    date_from, date_to, pic, oaza, btn = render_filters("p")
    if btn:
        fetch_and_show("pr_points", date_from, date_to, pic, oaza)


# ============================================================
# タブ2: 戸別配布 一覧
# ============================================================
with tab2:
    st.markdown("##### 戸別配布の記録一覧")
    st.caption("MerginMapsで記録した戸別配布（ポリゴンデータ）の確認")
    date_from, date_to, pic, oaza, btn = render_filters("a")
    if btn:
        fetch_and_show("pr_areas", date_from, date_to, pic, oaza)


# ============================================================
# タブ3: サマリー（両テーブル合算）
# ============================================================
with tab3:
    st.markdown("##### 活動サマリー")
    st.caption("定点配布・戸別配布を合算した全体集計")

    period = st.selectbox(
        "集計期間",
        ["今月", "先月", "過去30日", "過去90日", "全期間"],
        key="period_sel"
    )

    if st.button("📈 集計する", type="primary", key="summary_btn"):
        import pandas as pd

        today = date.today()
        if period == "今月":
            d_from = today.replace(day=1)
            d_to   = today
        elif period == "先月":
            first_this = today.replace(day=1)
            d_to   = first_this - timedelta(days=1)
            d_from = d_to.replace(day=1)
        elif period == "過去30日":
            d_from = today - timedelta(days=30)
            d_to   = today
        elif period == "過去90日":
            d_from = today - timedelta(days=90)
            d_to   = today
        else:
            d_from = None
            d_to   = None

        try:
            dfs = []
            for tbl, label in [("pr_points", "定点"), ("pr_areas", "戸別")]:
                q = (supabase.table(tbl)
                     .select("ActivityDate, Quantity, city_name, oaza_name, MaterialType")
                     .order("ActivityDate", desc=True)
                     .limit(1000))
                if d_from:
                    q = q.gte("ActivityDate", d_from.isoformat())
                if d_to:
                    q = q.lte("ActivityDate", d_to.isoformat())
                r = q.execute()
                if r.data:
                    tmp = pd.DataFrame(r.data)
                    tmp["種別"] = label
                    dfs.append(tmp)

            if not dfs:
                st.info("該当期間のデータがありません。")
            else:
                df_all = pd.concat(dfs, ignore_index=True)
                df_all["Quantity"] = df_all["Quantity"].fillna(0).astype(int)

                # 全体指標
                c1, c2, c3, c4 = st.columns(4)
                total = int(df_all["Quantity"].sum())
                pt = int(df_all[df_all["種別"] == "定点"]["Quantity"].sum())
                ar = int(df_all[df_all["種別"] == "戸別"]["Quantity"].sum())
                ua = df_all["oaza_name"].nunique()
                for col, val, lbl in [
                    (c1, total, "総配布数（部）"),
                    (c2, pt,    "定点配布"),
                    (c3, ar,    "戸別配布"),
                    (c4, ua,    "活動大字数"),
                ]:
                    with col:
                        st.markdown(
                            f'<div class="metric-card">'
                            f'<div class="metric-val">{val:,}</div>'
                            f'<div class="metric-label">{lbl}</div></div>',
                            unsafe_allow_html=True
                        )

                st.divider()

                # 大字別合算ランキング
                st.markdown("**大字別 配布数ランキング**")
                rank_df = (
                    df_all.groupby(["city_name", "oaza_name"])["Quantity"]
                    .sum().reset_index()
                    .sort_values("Quantity", ascending=False)
                    .head(20)
                    .rename(columns={
                        "city_name": "市町村",
                        "oaza_name": "大字",
                        "Quantity":  "合計配布数",
                    })
                )
                st.dataframe(
                    rank_df, use_container_width=True, hide_index=True,
                    column_config={
                        "合計配布数": st.column_config.ProgressColumn(
                            format="%d 部",
                            min_value=0,
                            max_value=int(rank_df["合計配布数"].max()) if len(rank_df) > 0 else 1,
                        )
                    }
                )

                # 資料種別 内訳
                st.divider()
                st.markdown("**資料種別 内訳**")
                mat_df = (
                    df_all.groupby("MaterialType")["Quantity"]
                    .sum().reset_index()
                    .sort_values("Quantity", ascending=False)
                    .rename(columns={"MaterialType": "資料種別", "Quantity": "配布数"})
                )
                st.dataframe(
                    mat_df, use_container_width=True, hide_index=True,
                    column_config={
                        "配布数": st.column_config.NumberColumn(format="%d 部")
                    }
                )

        except Exception as e:
            st.error(f"集計エラー: {e}")


# ============================================================
# フッター
# ============================================================
st.divider()
col1, col2, col3 = st.columns([2, 1, 2])
with col2:
    if st.button("ログアウト"):
        st.session_state.authenticated = False
        st.rerun()
