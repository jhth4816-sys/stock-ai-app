import re
import numpy as np
import pandas as pd
import streamlit as st
import yfinance as yf
import requests

# ===================== 네이버 뉴스 API 키 설정 ===================== #
# 네이버 개발자 센터에서 발급받은 값으로 아래 두 줄을 바꿔 넣으세요.
NAVER_CLIENT_ID = "vjXipRSKeRApGyJjKQHt"
NAVER_CLIENT_SECRET = "lpBmqXkm1m"


# ===================== 공통 유틸 / 스타일 ===================== #

def clean_html(text: str) -> str:
    """네이버 검색 결과에 들어가는 <b> 태그 등 제거"""
    text = re.sub(r"<\/?b>", "", text)
    text = re.sub(r"&quot;", "\"", text)
    text = re.sub(r"&apos;", "'", text)
    text = re.sub(r"&amp;", "&", text)
    return text


def inject_css():
    st.markdown(
        """
        <style>
        /* 전체 앱 배경 밝게 */
        .stApp {
            background: #f9fafb !important;       /* 밝은 회색 화이트 */
            color: #111827 !important;            /* 짙은 검정 텍스트 */
        }

        /* 전체 레이아웃을 꽉 채우는 느낌 */
        .block-container {
            max-width: 1400px !important;         /* 더 넓게 */
            padding-top: 1rem;
            padding-left: 2rem;
            padding-right: 2rem;
        }

        /* 헤더 스타일 — 깔끔한 상단 바 */
        .app-header {
            display: flex;
            align-items: center;
            gap: 1rem;
            padding: 1rem 0 1.4rem 0;
            border-bottom: 1px solid rgba(0,0,0,0.12);
        }

        /* 로고 박스 */
        .app-logo-text {
            width: 58px;
            height: 58px;
            border-radius: 14px;
            background: linear-gradient(135deg, #4f46e5, #3b82f6);
            display: flex;
            align-items: center;
            justify-content: center;
            font-weight: 800;
            font-size: 1.1rem;
            color: white;
            box-shadow: 0 8px 20px rgba(0,0,0,0.2);
        }

        /* 타이틀 영역 */
        .app-title-main {
            font-size: 1.8rem;
            font-weight: 800;
            color: #111827;
            margin-bottom: 0.1rem;
        }

        .app-title-sub {
            color: #6b7280;
            font-size: 1rem;
        }

        /* 정보 카드 (밝은 카드) */
        .info-card {
            background: white;
            border-radius: 1rem;
            padding: 1.4rem 1.6rem;
            border: 1px solid rgba(0,0,0,0.1);
            box-shadow: 0 8px 20px rgba(0,0,0,0.05);
            margin-bottom: 1.2rem;
        }

        .section-title {
            font-size: 1.2rem;
            font-weight: 700;
            margin-bottom: 0.8rem;
            color: #111827;
        }

        /* Metric 카드도 밝게 */
        .metric-card > div {
            background: white !important;
            border: 1px solid rgba(0,0,0,0.1) !important;
        }

        /* 탭 제목 글씨 강조 */
        .stTabs [data-baseweb="tab"] {
            font-size: 1rem;
            font-weight: 600;
            color: #111827;
        }

        /* 표(DataFrame) 밝은 스타일 */
        .dataframe {
            background: white !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )



# ===================== 네이버 뉴스 ===================== #

def get_naver_news(query: str, display: int = 6):
    """
    네이버 뉴스 검색 API를 이용해서 최근 뉴스 제목/요약/링크 가져오기.
    """
    if (
        not NAVER_CLIENT_ID
        or not NAVER_CLIENT_SECRET
        or "여기에_" in NAVER_CLIENT_ID
    ):
        return [], "⚠ 네이버 뉴스 API 키가 설정되지 않아 네이버 뉴스는 표시되지 않습니다."

    url = "https://openapi.naver.com/v1/search/news.json"
    headers = {
        "X-Naver-Client-Id": NAVER_CLIENT_ID,
        "X-Naver-Client-Secret": NAVER_CLIENT_SECRET,
    }
    params = {
        "query": query,
        "display": display,
        "sort": "date",
    }

    try:
        res = requests.get(url, headers=headers, params=params, timeout=5)
        if res.status_code != 200:
            return [], f"⚠ 네이버 뉴스 API 호출 실패 (HTTP {res.status_code})"

        data = res.json()
        items = data.get("items", [])
        news_list = []
        for it in items:
            title = clean_html(it.get("title", "")) or "제목 없음"
            desc = clean_html(it.get("description", ""))
            link = it.get("link", "")
            news_list.append(
                {
                    "title": title,
                    "summary": desc,
                    "link": link,
                    "source": "네이버",
                }
            )
        if not news_list:
            return [], "네이버 뉴스 검색 결과가 없습니다."
        return news_list, ""
    except Exception as e:
        return [], f"⚠ 네이버 뉴스 API 오류: {e}"


# ===================== yfinance 뉴스 ===================== #

def get_yf_news(ticker_obj, limit: int = 6):
    try:
        raw = ticker_obj.news or []
    except Exception:
        raw = []
    news_list = []
    for it in raw[:limit]:
        title = it.get("title") or "제목 없음"
        link = it.get("link", "")
        pub = it.get("publisher", "")
        news_list.append(
            {
                "title": title,
                "summary": "",
                "link": link,
                "source": f"야후({pub})" if pub else "야후",
            }
        )
    return news_list


# ===================== 뉴스 요약/분위기/리스크 ===================== #

def summarize_news_combined(news_all):
    if not news_all:
        text = (
            "관련 뉴스 데이터를 찾지 못했습니다. "
            "회사명을 조금 다르게 입력해 보거나, 다른 기간/종목을 시도해 보세요."
        )
        return text, 0, 0

    lines = []
    pos_kw = ["상승", "호실적", "호재", "good", "beat", "record", "growth", "surge", "improve"]
    neg_kw = ["하락", "적자", "부진", "악재", "down", "loss", "slump", "weak", "lawsuit"]
    pos = neg = 0

    for i, n in enumerate(news_all, start=1):
        title = n["title"]
        src = n["source"]
        link = n["link"]
        lines.append(f"{i}. {title} ({src})")
        if link:
            lines.append(f"   링크: {link}")

        lt = title.lower()
        if any(k in lt for k in pos_kw):
            pos += 1
        if any(k in lt for k in neg_kw):
            neg += 1

    text = "📌 최근 주요 뉴스 헤드라인 요약:\n\n" + "\n".join(lines)
    text += "\n\n🧠 뉴스 분위기(아주 단순 키워드 기준):\n"
    if pos > neg:
        text += f"- 긍정 키워드가 더 많이 나타납니다. (긍정 {pos} vs 부정 {neg})\n"
    elif neg > pos:
        text += f"- 부정 키워드가 더 많이 나타납니다. (부정 {neg} vs 긍정 {pos})\n"
    else:
        text += "- 긍정/부정 키워드가 비슷하거나 뚜렷이 치우치지 않습니다.\n"

    text += (
        "\n초보자 팁: 뉴스 한두 개에 너무 휘둘리기보다는, "
        "실적(매출과 이익)과 장기 차트 흐름을 먼저 보고, "
        "뉴스는 참고자료로 활용하는 것이 좋습니다."
    )
    return text, pos, neg


def build_risk_summary(news_pos, news_neg, perf):
    dd = perf.get("max_dd")
    parts = []

    if dd is not None:
        if dd < -0.5:
            parts.append("과거 데이터 기준 **최대 낙폭이 -50% 이하**로, 변동성이 매우 큰 편입니다.")
        elif dd < -0.3:
            parts.append("과거 데이터 기준 **최대 낙폭이 -30% 이하**로, 하락 시 충격이 꽤 컸던 구간이 있었습니다.")
        else:
            parts.append("과거 최대 낙폭은 -30% 이내로, 극단적인 폭락은 상대적으로 적었던 편입니다.")

    if news_neg > news_pos:
        parts.append("최근 뉴스 헤드라인에서 부정적인 키워드가 더 많이 등장하고 있어, 단기 심리/리스크 체크가 필요해 보입니다.")
    elif news_pos > news_neg:
        parts.append("최근 뉴스 헤드라인에서는 긍정적인 키워드가 상대적으로 많아, 시장 심리는 나쁘지 않은 편으로 보입니다.")
    else:
        parts.append("최근 뉴스에서는 긍/부정이 크게 한쪽으로 치우쳐 보이지 않습니다.")

    parts.append(
        "\n⚠ 위 내용은 과거 데이터와 단순 키워드 기준의 간단한 리스크 요약이며, "
        "실제 투자 리스크는 산업 구조 변화, 규제, 환율/금리, 회사별 이슈 등 다양한 요인에 의해 달라질 수 있습니다."
    )
    return "\n\n".join(parts)


# ===================== 티커/주가/기술적 분석 ===================== #

def get_ticker_obj(ticker: str):
    return yf.Ticker(ticker)


def get_info_safe(ticker_obj) -> dict:
    raw = {}
    if hasattr(ticker_obj, "get_info"):
        try:
            raw = ticker_obj.get_info() or {}
        except Exception:
            raw = {}
    if not raw and hasattr(ticker_obj, "info"):
        try:
            raw = ticker_obj.info or {}
        except Exception:
            raw = {}
    return raw


def load_price_history(ticker: str, period: str = "3y") -> pd.DataFrame:
    tk = yf.Ticker(ticker)
    df = tk.history(period=period)
    if df is None or df.empty:
        raise ValueError(
            "주가 데이터를 불러오지 못했습니다. 티커(symbol)를 다시 확인해 주세요.\n"
            "예) 미국: AAPL / 한국: 삼성전자 005930.KS"
        )
    cols = [c for c in ["Open", "High", "Low", "Close", "Volume"] if c in df.columns]
    df = df[cols].copy()
    df.index = pd.to_datetime(df.index)
    return df


def add_indicators(price_df: pd.DataFrame) -> pd.DataFrame:
    df = price_df.copy()
    close = df["Close"]
    if isinstance(close, pd.DataFrame):
        close = close.iloc[:, 0]
    close = close.astype(float)
    df["Close"] = close

    df["SMA_20"] = df["Close"].rolling(20).mean()
    df["SMA_60"] = df["Close"].rolling(60).mean()

    delta = df["Close"].diff()
    gain = np.where(delta > 0, delta, 0)
    loss = np.where(delta < 0, -delta, 0)
    period = 14
    avg_gain = pd.Series(gain).rolling(period).mean()
    avg_loss = pd.Series(loss).rolling(period).mean()
    rs = avg_gain / (avg_loss + 1e-9)
    df["RSI_14"] = 100 - (100 / (1 + rs))
    return df


def calc_perf_stats(price_df: pd.DataFrame) -> dict:
    df = price_df.copy()
    df["Return"] = df["Close"].pct_change()
    if df["Return"].dropna().empty:
        return {"total_return": None, "annual_vol": None, "max_dd": None}

    total_return = (1 + df["Return"].dropna()).prod() - 1
    annual_vol = df["Return"].dropna().std() * np.sqrt(252)

    cum = (1 + df["Return"].fillna(0)).cumprod()
    peak = cum.cummax()
    drawdown = (cum - peak) / peak
    max_dd = drawdown.min()

    return {
        "total_return": total_return,
        "annual_vol": annual_vol,
        "max_dd": max_dd,
    }


def comment_from_technicals(df: pd.DataFrame) -> str:
    cols = [c for c in ["Close", "SMA_20", "SMA_60", "RSI_14"] if c in df.columns]
    clean = df[cols].dropna()
    if clean.empty:
        return "기술적 지표를 계산할 수 있는 기간이 너무 짧거나 데이터가 부족합니다. 기간을 더 길게 설정해 보세요."

    latest = clean.iloc[-1]
    comments = []

    last_close = float(clean["Close"].iloc[-1])
    first_close = float(clean["Close"].iloc[0])
    total_ret = (last_close / first_close - 1) * 100
    high_price = float(clean["Close"].max())
    low_price = float(clean["Close"].min())
    from_high = (high_price - last_close) / high_price * 100
    from_low = (last_close - low_price) / low_price * 100

    # 전체 기간 수익률
    if total_ret > 0:
        comments.append(f"선택한 기간 동안 주가는 약 **{total_ret:.1f}% 상승**한 상태입니다.")
    else:
        comments.append(f"선택한 기간 동안 주가는 약 **{total_ret:.1f}% 하락**한 상태입니다.")

    # 고점/저점 대비 위치
    comments.append(
        f"현재 가격은 기간 중 고점 대비 약 **{from_high:.1f}% 아래**, "
        f"저점 대비 약 **{from_low:.1f}% 위**에 위치해 있습니다."
    )

    # 추세 (이동평균)
    if latest["SMA_20"] > latest["SMA_60"]:
        comments.append("20일선이 60일선 위에 있어 **중기적으로는 상승 추세 쪽에 가까운 모습**입니다.")
    elif latest["SMA_20"] < latest["SMA_60"]:
        comments.append("20일선이 60일선 아래에 있어 **중기적으로는 하락/조정 국면일 가능성**이 있습니다.")
    else:
        comments.append("20일선과 60일선이 비슷한 위치에 있어, 뚜렷한 추세보다는 **횡보 구간**에 가깝습니다.")

    # RSI
    rsi = latest["RSI_14"]
    if rsi >= 70:
        comments.append(f"RSI(14)가 {rsi:.1f}로, **단기 과열(과매수)** 구간에 가까워 보입니다. 단기 조정 가능성을 유의하세요.")
    elif rsi <= 30:
        comments.append(f"RSI(14)가 {rsi:.1f}로, **단기 과매도** 구간으로 볼 수 있습니다. 기술적 반등 여지가 생길 수 있습니다.")
    else:
        comments.append(f"RSI(14)가 {rsi:.1f}로, 과열/과매도 신호는 뚜렷하지 않습니다.")

    comments.append(
        "\n※ 위 내용은 단순 기술적 지표 기준의 참고용 코멘트이며, "
        "미래 수익을 보장하거나 매수·매도를 직접적으로 추천하는 것이 아닙니다."
    )
    return "\n\n".join(comments)


# ===================== 재무 분석 (요약표 + 한국어) ===================== #

def load_fundamentals(ticker_obj) -> dict:
    data = {}
    try:
        data["financials"] = ticker_obj.financials
    except Exception:
        data["financials"] = pd.DataFrame()

    try:
        data["balance_sheet"] = ticker_obj.balance_sheet
    except Exception:
        data["balance_sheet"] = pd.DataFrame()

    try:
        data["cashflow"] = ticker_obj.cashflow
    except Exception:
        data["cashflow"] = pd.DataFrame()

    return data


def build_financial_summary(fin: pd.DataFrame, info: dict) -> pd.DataFrame:
    rows = []

    if fin is not None and not fin.empty:
        col = fin.columns[0]

        def get_row(name):
            return fin.loc[name, col] if name in fin.index else None

        revenue = get_row("Total Revenue") or get_row("Revenue")
        op_income = get_row("Operating Income")
        net_income = get_row("Net Income")

        if revenue is not None:
            rows.append(["매출(최근 연도)", f"{revenue:,.0f}", "기업이 벌어들인 총 매출 규모"])
        if op_income is not None:
            rows.append(["영업이익(최근 연도)", f"{op_income:,.0f}", "본업에서 벌어들인 이익"])
        if net_income is not None:
            rows.append(["당기순이익(최근 연도)", f"{net_income:,.0f}", "세금 등 모두 반영한 최종 이익"])

        if revenue and op_income:
            op_margin = op_income / revenue
            rows.append(["영업이익률", f"{op_margin * 100:.2f}%", "매출 대비 영업이익 비율"])
        if revenue and net_income:
            net_margin = net_income / revenue
            rows.append(["순이익률", f"{net_margin * 100:.2f}%", "매출 대비 순이익 비율"])
    else:
        rows.append(["재무제표", "데이터 없음", "야후에서 재무 데이터를 가져오지 못했습니다."])

    pe = info.get("trailingPE")
    roe = info.get("returnOnEquity")
    pb = info.get("priceToBook")
    div_yield = info.get("dividendYield")

    if pe:
        rows.append(["PER", f"{pe:.2f}", "주가수익비율(낮을수록 상대적으로 저평가일 수 있음)"])
    if roe:
        rows.append(["ROE", f"{roe * 100:.2f}%", "자기자본이익률(높을수록 수익성 우수)"])
    if pb:
        rows.append(["PBR", f"{pb:.2f}", "주가순자산비율(1배 근처는 보통, 높을수록 프리미엄)"])
    if div_yield:
        rows.append(["배당수익률", f"{div_yield * 100:.2f}%", "배당 기준 연 수익률"])

    df = pd.DataFrame(rows, columns=["항목", "값", "설명"])
    return df


def financial_comment_text(summary_df: pd.DataFrame) -> str:
    if summary_df.empty:
        return "재무 요약 정보를 불러오지 못했습니다."

    lines = []
    roe_row = summary_df[summary_df["항목"] == "ROE"]
    per_row = summary_df[summary_df["항목"] == "PER"]
    margin_row = summary_df[summary_df["항목"] == "영업이익률"]

    if not roe_row.empty:
        roe_val = float(roe_row["값"].iloc[0].replace("%", ""))
        if roe_val > 15:
            lines.append("ROE가 15% 이상으로, **자기자본 수익성이 우수한 편**입니다.")
        elif roe_val < 5:
            lines.append("ROE가 5% 이하로, 수익성이 다소 낮은 편일 수 있습니다.")

    if not per_row.empty:
        per_val = float(per_row["값"].iloc[0])
        if per_val < 10:
            lines.append("PER가 10배 이하로, **이익 대비 주가 수준이 낮은 편(저평가 가능성)**일 수 있습니다.")
        elif per_val > 30:
            lines.append("PER가 30배 이상으로, **성장성 기대가 반영된 고평가 구간**일 수 있습니다.")

    if not margin_row.empty:
        m_val = float(margin_row["값"].iloc[0].replace("%", ""))
        if m_val > 20:
            lines.append("영업이익률이 20% 이상으로, **본업 경쟁력이 상당히 높은 편**입니다.")
        elif m_val < 5:
            lines.append("영업이익률이 5% 이하로, 경쟁이 치열하거나 수익성이 낮은 사업일 수 있습니다.")

    lines.append(
        "\n⚠️ 단일 재무 지표만으로는 기업의 모든 가치를 판단하기 어렵습니다. "
        "여러 해 추세와 동종업계 비교를 함께 보는 것이 좋습니다."
    )
    return "\n".join(lines)


# ===================== 섹터/테마 분석 ===================== #

def analyze_sector_theme(sector: str, industry: str) -> str:
    s = (sector or "").lower()
    i = (industry or "").lower()

    growth = ["technology", "software", "semiconductor", "internet", "ai", "communication"]
    green = ["renewable", "clean", "solar", "wind", "green"]
    health = ["health", "biotech", "pharmaceutical", "medical"]

    text = []

    if any(k in s or k in i for k in growth):
        text.append("이 회사는 **성장 섹터(IT/테크/AI 등)**에 속해 있어, 현재 시장 트렌드와 맞물려 관심을 받기 좋은 편입니다.")
    elif any(k in s or k in i for k in green):
        text.append("이 회사는 **친환경/에너지 전환 관련 섹터**에 속해 있어, 중장기 정책/테마와 연결될 수 있는 분야입니다.")
    elif any(k in s or k in i for k in health):
        text.append("이 회사는 **헬스케어/바이오 섹터**에 속해 있어, 인구 구조 변화와 의료 수요 증가 측면에서 장기 성장 테마를 가질 수 있습니다.")
    else:
        text.append("섹터/업종만 놓고 보면 '요즘 테마'에 딱 맞는 유형은 아닐 수 있으나, 개별 기업의 경쟁력과 밸류에이션을 중심으로 볼 필요가 있습니다.")

    text.append(
        "다만, 섹터가 좋다고 해서 모든 기업이 좋은 것은 아니며, "
        "실적(매출/이익), 재무구조, 경쟁 환경 등을 함께 검토하는 것이 중요합니다."
    )
    return "\n\n".join(text)


# ===================== 투자 적합도 (1~5단계) ===================== #

def assess_investment_suitability(info, perf, ind_df, fin_summary, news_pos, news_neg):
    score = 3.0  # 중립에서 시작

    mcap = info.get("marketCap")
    if mcap:
        if mcap > 1e11:
            score += 0.5
        elif mcap > 1e10:
            score += 0.3

    tr = perf.get("total_return")
    vol = perf.get("annual_vol")
    dd = perf.get("max_dd")

    if tr is not None:
        if tr > 0.5:
            score += 0.7
        elif tr > 0.1:
            score += 0.4
        elif tr < -0.3:
            score -= 0.7
        elif tr < -0.1:
            score -= 0.4

    if vol is not None:
        if vol > 0.6:
            score -= 0.5
        elif vol < 0.2:
            score += 0.2

    if dd is not None:
        if dd < -0.5:
            score -= 0.6
        elif dd > -0.2:
            score += 0.2

    cols = [c for c in ["SMA_20", "SMA_60", "RSI_14"] if c in ind_df.columns]
    clean = ind_df[cols].dropna()
    if not clean.empty:
        latest = clean.iloc[-1]
        if latest["SMA_20"] > latest["SMA_60"]:
            score += 0.3
        else:
            score -= 0.2
        rsi = latest["RSI_14"]
        if rsi > 70:
            score -= 0.3
        elif rsi < 30:
            score += 0.1

    if not fin_summary.empty:
        ni_row = fin_summary[fin_summary["항목"] == "당기순이익(최근 연도)"]
        if not ni_row.empty:
            try:
                ni_val = float(ni_row["값"].iloc[0].replace(",", ""))
                if ni_val > 0:
                    score += 0.4
                else:
                    score -= 0.6
            except Exception:
                pass

        roe_row = fin_summary[fin_summary["항목"] == "ROE"]
        if not roe_row.empty:
            try:
                roe_val = float(roe_row["값"].iloc[0].replace("%", ""))
                if roe_val > 15:
                    score += 0.4
                elif roe_val < 5:
                    score -= 0.3
            except Exception:
                pass

    if news_pos > news_neg:
        score += 0.2
    elif news_neg > news_pos:
        score -= 0.2

    score = max(1.0, min(5.0, score))

    if score >= 4.5:
        grade = "매우 적합 (5단계 중 상위)"
    elif score >= 3.8:
        grade = "비교적 적합"
    elif score >= 3.0:
        grade = "보통 (중립)"
    elif score >= 2.0:
        grade = "비교적 부적합"
    else:
        grade = "매우 부적합"

    detail = (
        "⚠️ 이 적합도 평가는 간단한 규칙 기반 **학습용 점수**입니다. "
        "실제 매수·매도 의사결정에 직접 사용하면 안 되며, "
        "반드시 추가적인 기업 분석과 본인의 판단이 필요합니다."
    )
    return {"score": score, "grade": grade, "detail": detail}


# ===================== 워치리스트 & 비교 ===================== #

def build_watchlist_table(tickers_str: str, period: str = "1y") -> pd.DataFrame:
    if not tickers_str:
        return pd.DataFrame()

    tickers = [t.strip() for t in tickers_str.split(",") if t.strip()]
    rows = []
    for t in tickers:
        try:
            tk = yf.Ticker(t)
            info = get_info_safe(tk)
            price = tk.history(period=period)
            if price is None or price.empty:
                continue
            last = float(price["Close"].iloc[-1])
            first = float(price["Close"].iloc[0])
            ret = (last / first - 1) * 100
            rows.append(
                {
                    "티커": t,
                    "이름": info.get("shortName", info.get("longName", "")),
                    "최근 종가": f"{last:,.2f}",
                    f"{period} 수익률(%)": f"{ret:.2f}",
                    "섹터": info.get("sector", ""),
                }
            )
        except Exception:
            continue

    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows)


def build_compare_table(t1: str, t2: str, p1: pd.DataFrame, p2: pd.DataFrame,
                        info1: dict, info2: dict, fin1: pd.DataFrame, fin2: pd.DataFrame):
    if (p1 is None or p1.empty) or (p2 is None or p2.empty):
        return pd.DataFrame()

    def perf(df):
        last = float(df["Close"].iloc[-1])
        first = float(df["Close"].iloc[0])
        ret = (last / first - 1) * 100
        return last, ret

    last1, ret1 = perf(p1)
    last2, ret2 = perf(p2)

    def get_from_summary(fin, key):
        if fin is None or fin.empty:
            return None
        row = fin[fin["항목"] == key]
        if row.empty:
            return None
        return row["값"].iloc[0]

    row = {
        "지표": ["최근 종가", "기간 수익률(%)", "시가총액", "ROE", "PER"],
        t1: [
            f"{last1:,.2f}",
            f"{ret1:.2f}",
            f"{info1.get('marketCap', 0):,}",
            get_from_summary(fin1, "ROE") or "-",
            get_from_summary(fin1, "PER") or "-",
        ],
        t2: [
            f"{last2:,.2f}",
            f"{ret2:.2f}",
            f"{info2.get('marketCap', 0):,}",
            get_from_summary(fin2, "ROE") or "-",
            get_from_summary(fin2, "PER") or "-",
        ],
    }
    return pd.DataFrame(row)


def build_compare_comment_text(t1: str, t2: str, compare_df: pd.DataFrame) -> str:
    """
    비교표를 보고 '이러한 이유로 이 종목이 더 좋아 보인다' 코멘트 생성
    """
    if compare_df is None or compare_df.empty:
        return "두 종목을 비교할 수 있는 데이터가 충분하지 않습니다."

    def parse_num(val):
        try:
            s = str(val).replace(",", "").replace("%", "")
            return float(s)
        except Exception:
            return None

    metrics = {
        "기간 수익률(%)": {"better": "high"},
        "시가총액": {"better": "high"},
        "ROE": {"better": "high"},
        "PER": {"better": "low"},
    }

    score = {t1: 0, t2: 0}
    reasons = {t1: [], t2: []}

    for metric, rule in metrics.items():
        row = compare_df[compare_df["지표"] == metric]
        if row.empty:
            continue
        v1 = parse_num(row[t1].iloc[0])
        v2 = parse_num(row[t2].iloc[0])
        if v1 is None or v2 is None:
            continue

        if rule["better"] == "high":
            if v1 > v2:
                score[t1] += 1
                reasons[t1].append(metric)
            elif v2 > v1:
                score[t2] += 1
                reasons[t2].append(metric)
        else:  # low is better
            if v1 < v2:
                score[t1] += 1
                reasons[t1].append(metric)
            elif v2 < v1:
                score[t2] += 1
                reasons[t2].append(metric)

    if score[t1] == 0 and score[t2] == 0:
        return "주요 지표 기준으로는 두 종목의 우열을 단순히 나누기 어렵습니다."

    if score[t1] > score[t2]:
        better, worse = t1, t2
    elif score[t2] > score[t1]:
        better, worse = t2, t1
    else:
        return (
            f"수익률, 시가총액, ROE, PER 등을 종합했을 때 두 종목이 서로 장단점이 섞여 있어 "
            f"한쪽이 확실히 더 좋다고 보기보다는 **취향/전략에 따라 선택**하는 그림에 가깝습니다."
        )

    metric_name_map = {
        "기간 수익률(%)": "최근 기간 수익률",
        "시가총액": "규모(시가총액)",
        "ROE": "수익성(ROE)",
        "PER": "밸류에이션(PER)",
    }

    reason_kor = [metric_name_map.get(m, m) for m in reasons[better]]
    reason_text = ", ".join(reason_kor)

    return (
        f"비교 지표(수익률, 시가총액, ROE, PER)를 단순 합산했을 때는 **{better}** 쪽이 "
        f"**{reason_text} 측면에서 상대적으로 우세**한 모습입니다.\n\n"
        f"다만, 이는 어디까지나 정적인 숫자 기준 단순 비교 결과일 뿐, "
        f"사업 내용, 향후 성장성, 리스크 요인 등을 모두 반영한 것은 아니므로 "
        f"최종 투자 판단은 반드시 추가 분석과 본인의 기준을 통해 결정해야 합니다."
    )


# ===================== 도움말 탭 ===================== #

def show_help_tab():
    st.subheader("❓ 전체 사용법 & 기본 개념 정리")

    st.markdown(
        """
        ### 1. 티커(symbol) 입력 방법
        - 미국 주식: `AAPL`, `TSLA`, `MSFT` 처럼 심볼만 입력  
        - 한국 주식: `종목코드 + .KS(코스피)`, `.KQ(코스닥)`  
          - 삼성전자 → `005930.KS`  
          - SK하이닉스 → `000660.KS`  

        ### 2. 각 탭의 의미
        - **📌 개요 & 적합도**: 회사 기본 정보 + 섹터/테마 + 투자 적합도(1~5점)  
        - **💰 재무 분석**: 한국어 재무 요약 표 + 해설 + PER/ROE 등 지표 설명  
        - **📈 차트/기술적**: 종가 + 이동평균선, RSI 차트 & 차트 해석법  
        - **📰 뉴스 & 리스크**: 네이버 + 야후 뉴스 헤드라인 요약, 분위기, 리스크 요약  
        - **📋 워치리스트 & 비교**: 여러 종목 한 번에 보기 + 두 종목 상세 비교  

        ### 3. 반드시 기억할 점
        - 이 도구는 어디까지나 **학습/연습용 보조 도구**입니다.  
        - 과거 데이터와 단순 지표만으로는 미래 수익을 보장할 수 없습니다.  
        - 실제 투자 전에는 본인이 추가 리서치와 고민을 충분히 한 뒤 판단해야 합니다.
        """
    )


# ===================== UI 빌더 ===================== #

def show_summary_header(ticker: str, info: dict, price_df: pd.DataFrame, perf: dict):
    last_close = float(price_df["Close"].iloc[-1])
    first_close = float(price_df["Close"].iloc[0])
    total_return = (last_close / first_close - 1) * 100

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("종목 코드", ticker)
    with col2:
        st.metric("최근 종가", f"{last_close:,.2f}", help="마지막 거래일의 종가입니다.")
    with col3:
        st.metric("기간 수익률", f"{total_return:.2f}%", help="선택한 기간 동안의 누적 수익률입니다.")
    with col4:
        mcap = info.get("marketCap")
        st.metric("시가총액(추정)", f"{mcap:,.0f}" if mcap else "정보 없음",
                  help="회사 전체 가치를 시장이 얼마나 평가하는지 보는 지표입니다.")

    st.caption(
        f"**{info.get('longName', info.get('shortName', '회사명 정보 없음'))}**  ·  "
        f"섹터: {info.get('sector', '정보 없음')} / 업종: {info.get('industry', '정보 없음')}"
    )

    if perf.get("annual_vol") is not None and perf.get("max_dd") is not None:
        st.caption(
            f"- 연간 변동성(단순 추정): 약 {perf['annual_vol'] * 100:.2f}%  "
            f"/ 최대 낙폭: {perf['max_dd'] * 100:.2f}%"
        )


def show_suitability_section(suitability: dict):
    st.subheader("📊 투자 적합도 요약 (1~5단계, 학습용)")

    score = suitability["score"]
    grade = suitability["grade"]

    col1, col2 = st.columns([1, 2])
    with col1:
        st.metric("적합도 점수 (1~5)", f"{score:.1f}")
        st.write(grade)
    with col2:
        df = pd.DataFrame({"적합도": [score]}, index=["점수"])
        st.bar_chart(df, use_container_width=True)

    st.caption(suitability["detail"])


def show_overview_tab(info: dict, user_level_kor: str, suitability: dict):
    st.subheader("📌 회사 개요")

    st.write(f"- 회사명: **{info.get('longName', info.get('shortName', '정보 없음'))}**")
    st.write(f"- 섹터(Sector): **{info.get('sector', '정보 없음')}**")
    st.write(f"- 업종(Industry): **{info.get('industry', '정보 없음')}**")

    st.markdown("---")
    st.subheader("🌐 섹터/테마 관점 코멘트")
    st.write(
        analyze_sector_theme(
            info.get("sector", ""),
            info.get("industry", "")
        )
    )

    st.markdown("---")
    show_suitability_section(suitability)

    if user_level_kor == "초보자":
        st.info("초보자 팁: '어떤 회사인가?'를 먼저 이해한 뒤, 재무제표와 차트를 함께 보는 것이 좋습니다.")


def show_financial_tab(fundamentals: dict, fin_summary: pd.DataFrame, fin_comment: str):
    st.subheader("💰 재무 요약 표 (한국어)")
    st.table(fin_summary)

    st.markdown("### 핵심 지표 한눈에 보기")
    col1, col2, col3, col4 = st.columns(4)

    def find_val(name):
        row = fin_summary[fin_summary["항목"] == name]
        return row["값"].iloc[0] if not row.empty else "-"

    with col1:
        st.metric("매출", find_val("매출(최근 연도)"), help="기업이 벌어들인 총 매출 규모입니다.")
    with col2:
        st.metric("당기순이익", find_val("당기순이익(최근 연도)"), help="세금과 이자 등을 모두 반영하고 남은 최종 이익입니다.")
    with col3:
        st.metric("ROE", find_val("ROE"), help="자기자본 대비 얼마나 이익을 잘 내는지 보여주는 수익성 지표입니다.")
    with col4:
        st.metric("PER", find_val("PER"), help="현재 주가가 이익의 몇 배에 거래되는지 나타냅니다.")

    st.markdown("### 재무 해석 코멘트")
    st.write(fin_comment)

    fin = fundamentals.get("financials", pd.DataFrame())
    bs = fundamentals.get("balance_sheet", pd.DataFrame())
    cf = fundamentals.get("cashflow", pd.DataFrame())

    with st.expander("원본 재무제표(영문)도 보고 싶다면 클릭"):
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("**손익계산서 (일부)**")
            if fin is not None and not fin.empty:
                st.dataframe(fin.head(12))
            else:
                st.write("손익계산서 데이터를 불러오지 못했습니다.")
        with col2:
            st.markdown("**재무상태표 (일부)**")
            if bs is not None and not bs.empty:
                st.dataframe(bs.head(12))
            else:
                st.write("재무상태표 데이터를 불러오지 못했습니다.")

        st.markdown("**현금흐름표 (일부)**")
        if cf is not None and not cf.empty:
            st.dataframe(cf.head(12))
        else:
            st.write("현금흔흐름표 데이터를 불러오지 못했습니다.")


def show_chart_tab(price_df: pd.DataFrame):
    st.subheader("📈 가격 + 이동평균선 차트")
    chart_df = price_df[["Close", "SMA_20", "SMA_60"]].dropna()
    st.line_chart(chart_df)

    st.subheader("📉 RSI(14)")
    st.line_chart(price_df[["RSI_14"]])

    st.markdown("### 이번 종목 차트 요약 분석")
    tech_text = comment_from_technicals(price_df)
    st.write(tech_text)

    st.markdown("### 차트 해석 기초 (도움말)")
    with st.expander("차트와 지표를 어떻게 해석하면 좋은지 궁금하다면 펼쳐보세요."):
        st.markdown(
            """
            - **종가 + 이동평균선**
              - 20일선이 60일선 위에 있으면 단기적으로 상승 추세 쪽으로 해석하는 경우가 많습니다.  
              - 20일선이 60일선 아래에 있으면 단기/중기 조정 또는 하락 추세일 가능성을 봅니다.  
            - **RSI(14)**  
              - 70 이상: 과열/과매수 구간 → 단기 조정 가능성 주의  
              - 30 이하: 과매도 구간 → 기술적 반등 가능성을 참고  
            - **고점/저점 대비 위치**
              - 현재가가 최근 고점에서 멀리 떨어져 있으면, 이전에 강한 상승 후 조정을 겪고 있을 수 있습니다.  
              - 현재가가 최근 저점에서 크게 올라온 상태라면, 단기 강한 반등 후 추가 상승/조정이 엇갈릴 수 있습니다.  
            - 지표는 어디까지나 **보조수단**이며,  
              실적·뉴스·펀더멘털과 함께 종합적으로 판단해야 합니다.
            """
        )


def show_news_tab(combined_news, news_summary_text: str, naver_msg: str, risk_text: str):
    st.subheader("📰 뉴스 & 리스크 요약")

    if naver_msg:
        st.caption(naver_msg)

    st.write(news_summary_text)

    st.markdown("---")
    st.subheader("⚠ 리스크 요약 (학습용)")
    st.write(risk_text)

    st.markdown("---")
    st.subheader("개별 뉴스 목록")

    if combined_news:
        for i, n in enumerate(combined_news, start=1):
            st.markdown(f"**{i}. {n['title']}** ({n['source']})")
            if n["summary"]:
                st.write(n["summary"])
            if n["link"]:
                st.markdown(f"[기사 링크 열기]({n['link']})")
            st.markdown("---")
    else:
        st.write("표시할 뉴스가 없습니다.")

    st.info(
        "뉴스와 요약, 분위기 분석은 어디까지나 참고용이며, "
        "실제 투자 판단은 반드시 본인의 추가 분석과 판단에 의해 이루어져야 합니다."
    )


def show_watchlist_compare_tab(watchlist_df: pd.DataFrame,
                               ticker: str,
                               second_ticker: str,
                               price_main: pd.DataFrame,
                               price_second: pd.DataFrame,
                               info_main: dict,
                               info_second: dict,
                               fin_summary_main: pd.DataFrame,
                               fin_summary_second: pd.DataFrame):
    st.subheader("📋 워치리스트 (여러 종목 한 번에 보기)")
    st.caption("예: 005930.KS,000660.KS,AAPL,TSLA 처럼 콤마로 여러 종목을 입력하면, 아래 표에 한 번에 정리됩니다.")

    if watchlist_df is not None and not watchlist_df.empty:
        st.dataframe(watchlist_df, use_container_width=True)
    else:
        st.write("워치리스트에 표시할 종목이 없습니다. 상단 설정에서 티커를 입력해 보세요.")

    st.markdown("---")
    st.subheader("⚖ 두 종목 비교")

    if second_ticker and price_second is not None and not price_second.empty:
        compare_df = build_compare_table(
            ticker, second_ticker,
            price_main, price_second,
            info_main, info_second,
            fin_summary_main, fin_summary_second
        )
        if not compare_df.empty:
            st.table(compare_df)
            st.markdown("### 비교 코멘트")
            st.write(build_compare_comment_text(ticker, second_ticker, compare_df))
        else:
            st.write("비교할 데이터를 불러오지 못했습니다.")
    else:
        st.write("상단 설정에서 비교할 종목 티커를 입력하면 여기서 나란히 비교할 수 있습니다.")

# ===================== 메인 ===================== #

def main():
    st.set_page_config(page_title="주식 AI 분석 도우미", layout="wide")
    inject_css()

    # 헤더 (로고 + 타이틀)
    with st.container():
        st.markdown('<div class="app-header">', unsafe_allow_html=True)
        col_logo, col_title = st.columns([0.12, 0.88])
        with col_logo:
            try:
                st.image("logo.png", width=58)
            except Exception:
                st.markdown('<div class="app-logo-text">SA</div>', unsafe_allow_html=True)
        with col_title:
            st.markdown(
                '<div class="app-title-main">Stock Analytics · AI</div>',
                unsafe_allow_html=True,
            )
            st.markdown(
                '<div class="app-title-sub">한국/미국 종목을 한 화면에서 보는 AI 스타일 주식 분석 서비스</div>',
                unsafe_allow_html=True,
            )
        st.markdown('</div>', unsafe_allow_html=True)

    # 설정 패널 (상단 배치)
    with st.container():
        st.markdown('<div class="info-card">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">⚙ 분석 설정</div>', unsafe_allow_html=True)

        with st.form("settings_form"):
            col1, col2, col3 = st.columns(3)
            with col1:
                ticker = st.text_input(
                    "주요 종목 티커(symbol)",
                    value="AAPL",
                    help="한국 종목은 종목코드 + .KS / .KQ 형식. 예: 005930.KS"
                )
                user_level_kor = st.radio(
                    "사용자 수준",
                    ["초보자", "전문가"],
                    index=0,
                    horizontal=True,
                )
            with col2:
                second_ticker = st.text_input(
                    "비교할 종목 티커 (선택)",
                    value="",
                    help="예: 005930.KS, TSLA 등. 비워두면 단일 종목만 분석."
                )
                period = st.selectbox(
                    "차트 기간",
                    options=["1y", "3y", "5y"],
                    index=1,
                    help="과거 몇 년치 주가를 기준으로 차트/성과를 볼지 선택합니다."
                )
            with col3:
                watchlist_input = st.text_input(
                    "워치리스트 종목들 (콤마로 구분)",
                    value="005930.KS,000660.KS,AAPL,TSLA",
                    help="예: 005930.KS,000660.KS,AAPL,TSLA"
                )
                st.caption("⚠ 이 도구는 공부/연습용이며, 매수·매도 추천 서비스가 아닙니다.")

            submitted = st.form_submit_button("🔍 이 설정으로 분석하기")

        st.markdown('</div>', unsafe_allow_html=True)

    if not submitted:
        st.info("위에서 종목과 기간을 설정한 뒤 **[🔍 이 설정으로 분석하기]** 버튼을 눌러 주세요.")
        show_help_tab()
        return

    # 데이터 로딩
    try:
        with st.spinner("데이터 불러오는 중..."):
            tk = get_ticker_obj(ticker)
            info = get_info_safe(tk)
            price = load_price_history(ticker, period=period)
            price = add_indicators(price)
            perf = calc_perf_stats(price)
            fundamentals = load_fundamentals(tk)
            fin_summary = build_financial_summary(fundamentals.get("financials", pd.DataFrame()), info)
            fin_comment = financial_comment_text(fin_summary)

            price_second = None
            info_second = {}
            fin_summary_second = pd.DataFrame()
            if second_ticker:
                tk2 = get_ticker_obj(second_ticker)
                info_second = get_info_safe(tk2)
                p2 = load_price_history(second_ticker, period=period)
                price_second = add_indicators(p2)
                fundamentals2 = load_fundamentals(tk2)
                fin_summary_second = build_financial_summary(
                    fundamentals2.get("financials", pd.DataFrame()), info_second
                )

        with st.spinner("뉴스 불러오는 중..."):
            company_name = info.get("longName", info.get("shortName", ticker))
            naver_news, naver_msg = get_naver_news(company_name)
            yf_news = get_yf_news(tk)
            combined_news = naver_news + yf_news
            news_summary_text, news_pos, news_neg = summarize_news_combined(combined_news)
            risk_text = build_risk_summary(news_pos, news_neg, perf)

        with st.spinner("워치리스트 데이터 불러오는 중..."):
            watchlist_df = build_watchlist_table(watchlist_input, period="1y")

        suitability = assess_investment_suitability(info, perf, price, fin_summary, news_pos, news_neg)

        st.success("✅ 데이터 불러오기 완료")
    except Exception as e:
        st.error(f"데이터 불러오는 중 에러 발생: {e}")
        return

    st.markdown("<br>", unsafe_allow_html=True)
    show_summary_header(ticker, info, price, perf)

    tab_overview, tab_fin, tab_chart, tab_news, tab_watch, tab_help = st.tabs(
        ["📌 개요 & 적합도", "💰 재무 분석", "📈 차트/기술적", "📰 뉴스 & 리스크", "📋 워치리스트 & 비교", "❓ 도움말"]
    )

    with tab_overview:
        show_overview_tab(info, user_level_kor, suitability)

    with tab_fin:
        show_financial_tab(fundamentals, fin_summary, fin_comment)

    with tab_chart:
        show_chart_tab(price)

    with tab_news:
        show_news_tab(combined_news, news_summary_text, naver_msg, risk_text)

    with tab_watch:
        show_watchlist_compare_tab(
            watchlist_df,
            ticker,
            second_ticker,
            price,
            price_second,
            info,
            info_second,
            fin_summary,
            fin_summary_second,
        )

    with tab_help:
        show_help_tab()


if __name__ == "__main__":
    main()
