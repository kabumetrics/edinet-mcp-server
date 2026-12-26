#!/usr/bin/env python3
"""
KabuMetrics Japan EDINET MCP Server (v1.5.1 — 25 Tools, RapidAPI Client)

Official Model Context Protocol (MCP) server for Claude Desktop, Cursor, Windsurf,
VS Code, and other MCP-compatible AI assistants covering 4,000+ Tokyo Stock Exchange
listed companies parsed from official Japan FSA EDINET filings.

Usage:
    EDINET_RAPIDAPI_KEY="your-key" uvx kabumetrics-edinet-mcp
"""

import json
import os
from typing import Annotated, Any, Dict, Literal, Optional

import httpx
from pydantic import Field

try:
    from mcp.server.fastmcp import FastMCP
except ImportError:
    from mcp.server.mcpserver import MCPServer as FastMCP

try:
    from mcp.types import ToolAnnotations

    READ_ONLY = ToolAnnotations(
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=True,
    )
except Exception:
    READ_ONLY = None

API_HOST = "kabumetrics-japan-stock-financials-filings.p.rapidapi.com"
BASE_URL = f"https://{API_HOST}"

mcp = FastMCP("kabumetrics-edinet")


def _tool():
    return mcp.tool(annotations=READ_ONLY) if READ_ONLY is not None else mcp.tool()


def _get_api_key() -> str:
    key = (
        os.environ.get("EDINET_RAPIDAPI_KEY")
        or os.environ.get("RAPIDAPI_KEY")
        or ""
    ).strip()
    if not key:
        raise RuntimeError(
            "Missing EDINET_RAPIDAPI_KEY environment variable. "
            "Subscribe at https://rapidapi.com/kabumetric-labs-kabumetric-labs-default/api/kabumetrics-japan-stock-financials-filings/pricing "
            "(Free $0/mo tier available) and set EDINET_RAPIDAPI_KEY in your MCP config."
        )
    return key


async def _call_api(path: str, params: Optional[Dict[str, Any]] = None) -> Any:
    headers = {
        "X-RapidAPI-Key": _get_api_key(),
        "X-RapidAPI-Host": API_HOST,
        "Accept": "application/json",
    }
    clean_params = {k: v for k, v in (params or {}).items() if v is not None}
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.get(f"{BASE_URL}{path}", headers=headers, params=clean_params)
        if resp.status_code >= 400:
            return {
                "error": True,
                "status_code": resp.status_code,
                "detail": resp.text[:1000],
            }
        try:
            data = resp.json()
        except ValueError as exc:
            return {
                "error": True,
                "status_code": resp.status_code,
                "detail": f"Invalid JSON response from API: {exc}",
            }
        if not isinstance(data, (dict, list)):
            return {
                "error": True,
                "status_code": resp.status_code,
                "detail": f"Unexpected API response type: {type(data).__name__}",
            }
        return data


def _truncate_text_fields(data: Dict[str, Any], max_chars: int) -> Dict[str, Any]:
    if max_chars <= 0 or not isinstance(data, dict):
        return data
    for key in ("content_markdown", "content_text", "full_text_markdown", "text"):
        val = data.get(key)
        if isinstance(val, str) and len(val) > max_chars:
            data[key] = val[:max_chars] + f"\n\n...[truncated at {max_chars} chars; pass higher max_chars if needed]"
            data["truncated"] = True
            data["total_chars"] = len(val)
    return data


@_tool()
async def list_industries() -> str:
    """List all 33 official Tokyo Stock Exchange (TSE) sector classifications with Japanese names, English translations, and listed company counts.

    Use this tool first when you need valid `industry` filter strings for screening financials, segments, ESG, or cross-shareholdings.
    Returns JSON containing an array of 33 industry objects (`name_jp`, `name_en`, `company_count`).
    """
    data = await _call_api("/api/v1/industries")
    return json.dumps(data, ensure_ascii=False)


@_tool()
async def search_companies(
    q: Annotated[
        Optional[str],
        Field(description="Company name in English or Japanese, 4-character TSE ticker (e.g. '7203', '285A'), or EDINET code (e.g. 'E02144')."),
    ] = None,
    industry: Annotated[
        Optional[str],
        Field(description="TSE 33-sector industry filter in English or Japanese (e.g. 'Electric Appliances', '電気機器'). Call list_industries for all valid values."),
    ] = None,
    is_listed: Annotated[
        Optional[bool],
        Field(description="If true (default), return only currently listed TSE companies. Set false to include delisted issuers."),
    ] = True,
    limit: Annotated[
        int,
        Field(ge=1, le=100, description="Maximum number of companies to return (1–100, default 20)."),
    ] = 20,
) -> str:
    """Search 4,000+ Japanese listed companies by English/Japanese name, ticker code, EDINET code, or TSE industry sector.

    Use this tool to resolve a company name (e.g. 'Toyota', 'Keyence', '任天堂') into its 4-character TSE ticker before calling ticker-specific tools.
    Returns JSON with `total` count and `companies` list (`ticker`, `name`, `name_jp`, `industry`, `market`, `edinet_code`).
    """
    data = await _call_api(
        "/api/v1/companies",
        {"q": q, "industry": industry, "is_listed": is_listed, "limit": min(max(limit, 1), 100)},
    )
    return json.dumps(data, ensure_ascii=False)


@_tool()
async def get_company_profile(
    ticker: Annotated[
        str,
        Field(description="4-character TSE stock ticker (e.g. '7203' for Toyota, '6758' for Sony, '285A' for Kioxia)."),
    ],
) -> str:
    """Get comprehensive corporate profile, TSE market segment, 33-sector industry, accounting standard, corporate number, AI business summary, and data coverage for a Japanese stock.

    Returns JSON containing company metadata (`name`, `name_jp`, `industry`, `tse_market_segment`, `accounting_standard`, `business_summary_en`, `edinet_code`).
    """
    data = await _call_api(f"/api/v1/companies/{ticker.strip().upper()}")
    return json.dumps(data, ensure_ascii=False)


@_tool()
async def screen_financials(
    tickers: Annotated[
        Optional[str],
        Field(description="Optional comma-separated list of TSE tickers for bulk lookup (e.g. '7203,6758,9984')."),
    ] = None,
    industry: Annotated[
        Optional[str],
        Field(description="TSE 33-sector industry in English or Japanese (e.g. 'Information & Communication', '情報・通信業')."),
    ] = None,
    min_roe: Annotated[
        Optional[float],
        Field(description="Minimum Return on Equity (ROE) in percentage points (e.g. 15.0 for >=15%)."),
    ] = None,
    min_equity_ratio: Annotated[
        Optional[float],
        Field(description="Minimum shareholders' equity ratio in percentage points (e.g. 50.0 for >=50%)."),
    ] = None,
    min_revenue: Annotated[
        Optional[float],
        Field(description="Minimum annual revenue in JPY (e.g. 100000000000 for ¥100B)."),
    ] = None,
    min_net_income: Annotated[
        Optional[float],
        Field(description="Minimum annual net income in JPY (e.g. 10000000000 for ¥10B)."),
    ] = None,
    min_salary: Annotated[
        Optional[float],
        Field(description="Minimum average annual employee salary in JPY (e.g. 8000000 for ¥8M)."),
    ] = None,
    min_employees: Annotated[
        Optional[int],
        Field(description="Minimum consolidated employee headcount (e.g. 500)."),
    ] = None,
    min_cash_ratio: Annotated[
        Optional[float],
        Field(description="Minimum Cash-to-Total-Assets ratio in % (e.g. 50.0 for >=50% cash/assets)."),
    ] = None,
    min_net_cash_m: Annotated[
        Optional[float],
        Field(description="Minimum Net Cash (Cash minus Interest-Bearing Debt) in Million JPY (e.g. 10000 for ¥10B)."),
    ] = None,
    accounting_standard: Annotated[
        Optional[Literal["J-GAAP", "IFRS", "US-GAAP"]],
        Field(description="Filter by accounting standard: 'J-GAAP', 'IFRS', or 'US-GAAP'."),
    ] = None,
    doc_type: Annotated[
        Optional[Literal["120", "140", "160"]],
        Field(description="EDINET filing type: '120' (Annual Securities Report, default), '160' (Semi-Annual), or '140' (Quarterly)."),
    ] = None,
    sort_by: Annotated[
        Literal["roe", "revenue", "operating_income", "net_income", "free_cash_flow", "avg_annual_salary", "equity_ratio", "cash_ratio", "net_cash"],
        Field(description="Metric to rank results by (default 'roe'; supports 'cash_ratio' and 'net_cash')."),
    ] = "roe",
    order: Annotated[
        Literal["desc", "asc"],
        Field(description="Sort direction: 'desc' (highest first, default) or 'asc' (lowest first)."),
    ] = "desc",
    limit: Annotated[
        int,
        Field(ge=1, le=100, description="Number of companies per page (1–100, default 20)."),
    ] = 20,
    offset: Annotated[
        int,
        Field(ge=0, description="Pagination offset (default 0)."),
    ] = 0,
) -> str:
    """Screen and rank 4,000+ Japanese listed companies across standardized financial metrics (ROE, equity ratio, revenue, net income, salary, headcount).

    Use this tool to find top-performing or undervalued Japanese companies matching quantitative criteria across J-GAAP, IFRS, and US-GAAP.
    Returns JSON with `total_count` and paginated `results` containing each company's latest financial ratios and per-share figures.
    """
    data = await _call_api(
        "/api/v1/financials",
        {
            "tickers": tickers,
            "industry": industry,
            "min_roe": min_roe,
            "min_equity_ratio": min_equity_ratio,
            "min_revenue": min_revenue,
            "min_net_income": min_net_income,
            "min_salary": min_salary,
            "min_employees": min_employees,
            "min_cash_ratio": min_cash_ratio,
            "min_net_cash_m": min_net_cash_m,
            "accounting_standard": accounting_standard,
            "doc_type": doc_type,
            "sort_by": sort_by,
            "order": order,
            "limit": min(max(limit, 1), 100),
            "offset": max(offset, 0),
        },
    )
    return json.dumps(data, ensure_ascii=False)


@_tool()
async def get_financials(
    ticker: Annotated[
        str,
        Field(description="4-character TSE stock ticker (e.g. '7203' for Toyota, '4063' for Shin-Etsu Chemical)."),
    ],
    doc_type: Annotated[
        Literal["120", "140", "160", "all"],
        Field(description="EDINET filing type: '120' for Annual Reports (default, up to 10 years), '160' for Semi-Annual, '140' for Quarterly, or 'all'."),
    ] = "120",
) -> str:
    """Get up to 10 years of standardized financial statements and ratios for a Japanese listed company from official EDINET iXBRL filings.

    Returns JSON containing period-by-period Revenue, Operating Income, Net Income, Total Assets, Net Assets, Cash, Debt, Free Cash Flow, ROE, ROA, EPS, BPS, DPS, and DOE in JPY.
    """
    data = await _call_api(f"/api/v1/financials/{ticker.strip().upper()}", {"doc_type": doc_type})
    return json.dumps(data, ensure_ascii=False)


@_tool()
async def get_company_segments(
    ticker: Annotated[
        str,
        Field(description="4-character TSE stock ticker (e.g. '6758' for Sony, '7203' for Toyota, '6501' for Hitachi)."),
    ],
    latest_only: Annotated[
        bool,
        Field(description="If true, return only the latest annual report's segment breakdown. Default false (returns multi-year history)."),
    ] = False,
    years: Annotated[
        int,
        Field(ge=1, le=10, description="Number of historical annual filings to return (1–10, default 10)."),
    ] = 10,
) -> str:
    """Get up to 10 years of reportable business segment revenue, profit, operating margin, YoY growth, and revenue share (%) for a Japanese company.

    Parsed directly from EDINET iXBRL Segment Information notes across J-GAAP and IFRS. Also flags single-segment companies (`is_single_segment_latest: true`, e.g. Keyence).
    Returns JSON with `periods` array containing each segment's `segment_name`, `revenue_m` (Million JPY), `profit_m`, `profit_margin_pct`, `revenue_share_pct`, and YoY changes.
    """
    data = await _call_api(
        f"/api/v1/segments/{ticker.strip().upper()}",
        {"latest_only": latest_only, "years": min(max(years, 1), 10)},
    )
    return json.dumps(data, ensure_ascii=False)


@_tool()
async def search_segments(
    q: Annotated[
        Optional[str],
        Field(description="Keyword to match inside reportable segment or >=10% major customer names in Japanese or English (auto bilingual expansion: e.g. '半導体', 'Semiconductor', 'データセンター', 'AI', 'Apple', 'Toyota')."),
    ] = None,
    segment_type: Annotated[
        Literal["business", "geographic", "product", "customer", "all"],
        Field(description="Segment dimension: 'business' (default), 'geographic', 'product', 'customer' (>=10% major customer reverse lookup), or 'all'."),
    ] = "business",
    industry: Annotated[
        Optional[str],
        Field(description="Optional TSE 33-sector industry filter in English or Japanese."),
    ] = None,
    min_revenue_m: Annotated[
        Optional[float],
        Field(description="Minimum segment revenue in Million JPY (e.g. 100000 for ¥100B)."),
    ] = None,
    min_profit_m: Annotated[
        Optional[float],
        Field(description="Minimum segment profit in Million JPY (e.g. 10000 for ¥10B)."),
    ] = None,
    min_margin_pct: Annotated[
        Optional[float],
        Field(description="Minimum segment operating/profit margin in % (e.g. 20.0 for >=20%)."),
    ] = None,
    min_revenue_yoy_pct: Annotated[
        Optional[float],
        Field(description="Minimum segment revenue YoY growth % (e.g. 15.0 for >=+15% YoY)."),
    ] = None,
    min_profit_yoy_pct: Annotated[
        Optional[float],
        Field(description="Minimum segment profit YoY growth % (e.g. 20.0 for >=+20% YoY)."),
    ] = None,
    latest_only: Annotated[
        bool,
        Field(description="If true (default), search only each company's latest annual report segments."),
    ] = True,
    is_listed_only: Annotated[
        bool,
        Field(description="If true (default), exclude delisted/TOB-completed companies. Set false for historical backtests."),
    ] = True,
    exclude_other: Annotated[
        bool,
        Field(description="If true (default), exclude catch-all 'その他' (Other) segments."),
    ] = True,
    sort_by: Annotated[
        Literal["revenue_m", "profit_m", "profit_margin_pct", "revenue_share_pct"],
        Field(description="Metric to sort results by: 'revenue_m' (default), 'profit_m', 'profit_margin_pct', or 'revenue_share_pct' (for customer)."),
    ] = "revenue_m",
    limit: Annotated[
        int,
        Field(ge=1, le=200, description="Maximum number of segment rows to return (1–200, default 30)."),
    ] = 30,
) -> str:
    """Screen and rank 387,000+ reportable business/geographic/product segments and >=10% major customers across 4,000+ Japanese listed companies (2017–2026).

    Supports bilingual EN<->JP expansion and YoY growth screening (`min_margin_pct=20`, `min_revenue_yoy_pct=15`, `min_profit_yoy_pct=20`).
    Returns JSON with `total` count and `results` array (`ticker`, `company_name`, `segment_name`, `revenue_m`, `profit_m`, `profit_margin_pct`, `revenue_yoy_pct`).
    """
    data = await _call_api(
        "/api/v1/segments",
        {
            "q": q,
            "segment_type": segment_type,
            "industry": industry,
            "min_revenue_m": min_revenue_m,
            "min_profit_m": min_profit_m,
            "min_margin_pct": min_margin_pct,
            "min_revenue_yoy_pct": min_revenue_yoy_pct,
            "min_profit_yoy_pct": min_profit_yoy_pct,
            "latest_only": latest_only,
            "is_listed_only": is_listed_only,
            "exclude_other": exclude_other,
            "sort_by": sort_by,
            "limit": min(max(limit, 1), 200),
        },
    )
    return json.dumps(data, ensure_ascii=False)


@_tool()
async def get_esg_metrics(
    ticker: Annotated[
        str,
        Field(description="4-character TSE stock ticker (e.g. '6861' for Keyence, '4911' for Shiseido)."),
    ],
) -> str:
    """Get statutory Human Capital & Diversity ESG disclosures for a Japanese listed company from Annual Securities Reports.

    Returns JSON with multi-year history of average annual salary (JPY), average age, tenure, consolidated/standalone headcount, female director ratio (%), female management ratio (%), male childcare leave uptake (%), and gender wage parity (%).
    """
    data = await _call_api(f"/api/v1/esg/{ticker.strip().upper()}")
    return json.dumps(data, ensure_ascii=False)


@_tool()
async def screen_esg(
    industry: Annotated[
        Optional[str],
        Field(description="Optional TSE 33-sector industry filter in English or Japanese."),
    ] = None,
    min_salary: Annotated[
        Optional[float],
        Field(description="Minimum average annual salary in JPY (e.g. 10000000 for ¥10M+)."),
    ] = None,
    min_female_ratio: Annotated[
        Optional[float],
        Field(description="Minimum female management ratio in % (e.g. 20.0 for >=20%)."),
    ] = None,
    min_employees: Annotated[
        Optional[int],
        Field(description="Minimum consolidated employee headcount (e.g. 300)."),
    ] = None,
    sort_by: Annotated[
        Literal[
            "avg_annual_salary",
            "female_management_ratio",
            "female_director_ratio",
            "male_childcare_leave_ratio",
            "gender_wage_gap_regular",
            "gender_wage_gap_all",
            "employees",
            "avg_age",
            "avg_length_of_service",
            "revenue_per_employee",
            "profit_per_employee",
        ],
        Field(description="Human Capital or labor-productivity metric to rank by (default 'avg_annual_salary')."),
    ] = "avg_annual_salary",
    order: Annotated[
        Literal["desc", "asc"],
        Field(description="Sort direction: 'desc' (highest first, default) or 'asc'."),
    ] = "desc",
    limit: Annotated[
        int,
        Field(ge=1, le=100, description="Number of companies to return (1–100, default 20)."),
    ] = 20,
) -> str:
    """Screen and rank 4,000+ Japanese listed companies by statutory Human Capital, Diversity ESG, and labor productivity metrics.

    Returns JSON with `total_count` and ranked `results` including salary, female director/management ratios, male childcare leave uptake, gender wage parity, and revenue/profit per employee.
    """
    data = await _call_api(
        "/api/v1/esg",
        {
            "industry": industry,
            "min_salary": min_salary,
            "min_female_ratio": min_female_ratio,
            "min_employees": min_employees,
            "sort_by": sort_by,
            "order": order,
            "limit": min(max(limit, 1), 100),
        },
    )
    return json.dumps(data, ensure_ascii=False)


@_tool()
async def screen_shareholders(
    q: Annotated[
        Optional[str],
        Field(description="Shareholder name in English or Japanese for reverse lookup (e.g. 'Hikari', '光通信', 'Nippon Life', 'Norges Bank', '財務大臣')."),
    ] = None,
    ticker: Annotated[
        Optional[str],
        Field(description="Optional 4-character TSE ticker to filter holdings of a specific issuer (e.g. '7203')."),
    ] = None,
    industry: Annotated[
        Optional[str],
        Field(description="Optional TSE 33-sector industry filter in English or Japanese."),
    ] = None,
    type: Annotated[
        Optional[str],
        Field(description="Optional shareholder category filter (e.g. 'trust_bank', 'foreign', 'corporation', 'individual', 'government')."),
    ] = None,
    rank: Annotated[
        Optional[int],
        Field(ge=1, le=10, description="Filter by exact Top-10 shareholder rank (e.g. 1 for largest single shareholder)."),
    ] = None,
    min_ratio: Annotated[
        Optional[float],
        Field(description="Minimum ownership percentage (e.g. 5.0 for >=5% stake)."),
    ] = None,
    latest_only: Annotated[
        bool,
        Field(description="If true (default), search only the latest filing per company."),
    ] = True,
    limit: Annotated[
        int,
        Field(ge=1, le=100, description="Maximum rows to return (1–100, default 20)."),
    ] = 20,
    offset: Annotated[
        int,
        Field(ge=0, description="Pagination offset (default 0)."),
    ] = 0,
) -> str:
    """Reverse-lookup and screen Top-10 Major Shareholders (大株主の状況) across all 4,000+ Japanese listed companies.

    Use this tool to find every Japanese stock where a notable investor (e.g. Hikari Tsushin, Nippon Life, Government of Japan, Norges Bank) appears in the statutory Top-10 roster—even below the 5% reporting threshold.
    Returns JSON with `total` count and `results` (`ticker`, `company_name`, `shareholder_name`, `rank`, `shareholding_ratio`, `period_end`).
    """
    data = await _call_api(
        "/api/v1/shareholders",
        {
            "q": q,
            "ticker": ticker,
            "industry": industry,
            "type": type,
            "rank": rank,
            "min_ratio": min_ratio,
            "latest_only": latest_only,
            "limit": min(max(limit, 1), 100),
            "offset": max(offset, 0),
        },
    )
    return json.dumps(data, ensure_ascii=False)


@_tool()
async def get_major_shareholders(
    ticker: Annotated[
        str,
        Field(description="4-character TSE stock ticker (e.g. '7203' for Toyota, '9432' for NTT)."),
    ],
) -> str:
    """Get the historical Top-10 Major Shareholders (大株主の状況) roster for a specific Japanese listed company from Annual and Semi-Annual EDINET filings.

    Returns JSON with period-by-period Top-10 shareholder names (Japanese & English), rank, share count, and ownership ratio (%).
    """
    data = await _call_api(f"/api/v1/shareholders/{ticker.strip().upper()}")
    return json.dumps(data, ensure_ascii=False)


@_tool()
async def get_large_shareholdings(
    ticker: Annotated[
        str,
        Field(description="4-character TSE stock ticker (e.g. '3205' for Daido Limited, '8058' for Mitsubishi Corp)."),
    ],
    is_activist: Annotated[
        Optional[bool],
        Field(description="If true, return only activist filings declaring 'important proposal acts' (重要提案行為). Default None (all filers)."),
    ] = None,
) -> str:
    """Get 5% Rule Large Shareholding Reports (大量保有報告書 / 変更報告書) history for a specific Japanese stock.

    Tracks near-real-time (>=5% initial and >=1% change) ownership disclosures filed within 5 business days by activist funds, foreign institutions, and strategic investors.
    Returns JSON with chronological filings (`submitted_at`, `filer_name`, `holding_ratio`, `prev_holding_ratio`, `is_activist`, `purpose`, `doc_id`).
    """
    data = await _call_api(
        f"/api/v1/ownership/{ticker.strip().upper()}",
        {"is_activist": is_activist},
    )
    return json.dumps(data, ensure_ascii=False)


@_tool()
async def get_recent_large_shareholdings(
    ticker: Annotated[
        Optional[str],
        Field(description="Optional 4-character TSE ticker to filter filings for one target stock (e.g. '4631')."),
    ] = None,
    filer: Annotated[
        Optional[str],
        Field(description="Optional investor/fund name in English or Japanese (e.g. 'Oasis', 'Effissimo', 'Berkshire', 'Strategic Capital', 'BlackRock', 'Norges')."),
    ] = None,
    is_activist: Annotated[
        Optional[bool],
        Field(description="If true, return only activist filings declaring 'important proposal acts' (重要提案行為)."),
    ] = None,
    new_only: Annotated[
        bool,
        Field(description="If true, return only initial >5% filings (exclude subsequent change reports)."),
    ] = False,
    is_listed_only: Annotated[
        bool,
        Field(description="If true (default), exclude delisted/TOB-completed targets. Set false for historical backtests."),
    ] = True,
    days: Annotated[
        Optional[int],
        Field(ge=1, le=3650, description="Optional lookback window in days (e.g. 7 for past week, 30 for past month)."),
    ] = None,
    since_date: Annotated[
        Optional[str],
        Field(description="Optional start date filter (YYYY-MM-DD)."),
    ] = None,
    until_date: Annotated[
        Optional[str],
        Field(description="Optional end date filter (YYYY-MM-DD)."),
    ] = None,
    limit: Annotated[
        int,
        Field(ge=1, le=100, description="Maximum number of filings to return (1–100, default 20)."),
    ] = 20,
) -> str:
    """Browse and filter 75,000+ Japan 5% Rule Large Shareholding Reports (大量保有報告書) across all TSE stocks.

    Use this tool to track fresh activist entries (`is_activist=True`, `new_only=True`, `days=7`) or reverse-lookup every Japanese stock held >=5% by a specific fund (`filer='Oasis'`).
    Returns JSON with `total` count and `results` (`submitted_at`, `ticker`, `company_name`, `filer_name`, `holding_ratio`, `change_ratio`, `purpose`).
    """
    data = await _call_api(
        "/api/v1/ownership",
        {
            "ticker": ticker,
            "filer": filer,
            "is_activist": is_activist,
            "new_only": new_only,
            "is_listed_only": is_listed_only,
            "days": days,
            "since_date": since_date,
            "until_date": until_date,
            "limit": min(max(limit, 1), 100),
        },
    )
    return json.dumps(data, ensure_ascii=False)


@_tool()
async def get_report_full_text(
    ticker: Annotated[
        str,
        Field(description="4-character TSE stock ticker (e.g. '7203' for Toyota, '6758' for Sony)."),
    ],
    year: Annotated[
        Optional[int],
        Field(ge=2016, le=2030, description="Optional filing calendar year (e.g. 2026, 2025). Omit for the latest Annual Securities Report."),
    ] = None,
    doc_id: Annotated[
        Optional[str],
        Field(description="Optional exact EDINET document ID (e.g. 'S100Y8NY') to fetch a specific filing."),
    ] = None,
    max_chars: Annotated[
        int,
        Field(ge=1000, le=200000, description="Character truncation limit to protect LLM context windows (default 25000)."),
    ] = 25000,
) -> str:
    """Retrieve the complete Chapter 2 (第2【事業の状況】) Markdown text of a Japanese company's Annual Securities Report (有価証券報告書).

    Use get_report_section when you only need a single section (e.g. 'risks' or 'mda') to save tokens; use this tool for full qualitative deep-dives.
    Returns JSON with `doc_id`, `submitted_at`, `content_markdown`, `truncated` flag, and `total_chars`.
    """
    data = await _call_api(
        f"/api/v1/reports/{ticker.strip().upper()}/full-text",
        {"year": year, "doc_id": doc_id},
    )
    data = _truncate_text_fields(data, max_chars)
    return json.dumps(data, ensure_ascii=False)


@_tool()
async def get_report_section(
    ticker: Annotated[
        str,
        Field(description="4-character TSE stock ticker (e.g. '7203', '9984')."),
    ],
    section: Annotated[
        Literal[
            "mda",
            "risks",
            "strategy",
            "sustainability",
            "remuneration",
            "governance",
            "rd_activities",
            "employees",
            "officers",
        ],
        Field(description="Annual Report section to fetch: 'mda' (MD&A), 'risks' (Business Risks), 'strategy', 'sustainability', 'remuneration', 'governance', 'rd_activities', 'employees', or 'officers'."),
    ] = "mda",
    year: Annotated[
        Optional[int],
        Field(ge=2016, le=2030, description="Optional submission calendar year (e.g. 2026, 2025). Omit for latest."),
    ] = None,
    max_chars: Annotated[
        int,
        Field(ge=1000, le=200000, description="Character truncation limit to protect LLM context windows (default 25000)."),
    ] = 25000,
) -> str:
    """Retrieve a single clean Markdown section from a Japanese company's Annual Securities Report (有価証券報告書).

    Supports YoY comparison by calling once for the latest year and once with `year=2025`.
    Returns JSON with `doc_id`, `section`, `submitted_at`, `content_markdown`, and `truncated` flag.
    """
    data = await _call_api(f"/api/v1/reports/{ticker.strip().upper()}/{section}", {"year": year})
    data = _truncate_text_fields(data, max_chars)
    return json.dumps(data, ensure_ascii=False)


@_tool()
async def search_reports(
    q: Annotated[
        str,
        Field(min_length=2, description="Search keyword (>=2 chars) in English or Japanese (e.g. 'semiconductor', 'EV', 'AI', '生成AI', '関税', '累進配当', 'データセンター')."),
    ],
    section: Annotated[
        Optional[Literal["risks", "strategy", "sustainability", "mda", "rd_activities", "governance", "remuneration", "employees", "officers", "all"]],
        Field(description="Optional section filter (e.g. 'risks' for Business Risks, 'strategy' for Capital Policy)."),
    ] = None,
    industry: Annotated[
        Optional[str],
        Field(description="Optional TSE 33-sector industry filter in English or Japanese."),
    ] = None,
    year: Annotated[
        Optional[int],
        Field(ge=2016, le=2030, description="Optional submission calendar year (e.g. 2026, 2020). Overrides latest_only if set."),
    ] = None,
    since_date: Annotated[
        Optional[str],
        Field(description="Optional start date filter (YYYY-MM-DD). Overrides latest_only if set."),
    ] = None,
    until_date: Annotated[
        Optional[str],
        Field(description="Optional end date filter (YYYY-MM-DD). Overrides latest_only if set."),
    ] = None,
    latest_only: Annotated[
        bool,
        Field(description="If true (default), search each company's latest annual report. Set false to search all 10 years (286,000+ filings, 1.2B chars) via sub-second FTS5."),
    ] = True,
    exact: Annotated[
        bool,
        Field(description="If true, match only the exact query term without bilingual synonym expansion (default false; exact matches always rank first)."),
    ] = False,
    dedup_company: Annotated[
        bool,
        Field(description="If true (default), return at most 1 top matching section per company so results show distinct companies."),
    ] = True,
    is_listed_only: Annotated[
        bool,
        Field(description="If true (default), exclude delisted/TOB-completed companies. Set false for historical backtests."),
    ] = True,
    limit: Annotated[
        int,
        Field(ge=1, le=50, description="Maximum matching excerpts to return (1–50, default 10)."),
    ] = 10,
) -> str:
    """Sub-second full-text bilingual search across ALL 10 YEARS of Japanese Annual Securities Reports (286,000+ filings, ~1.2 billion characters via NFKC-normalized FTS5).

    Supports any proper noun, product name, or theme (e.g. 'ラピダス', 'NVIDIA', '累進配当', 'supply chain') with exact-match priority ranking and company deduplication.
    Returns JSON with matched companies, filing dates, EDINET `doc_id`s, and highlighted text excerpts.
    """
    data = await _call_api(
        "/api/v1/reports/search",
        {
            "q": q,
            "section": section,
            "industry": industry,
            "year": year,
            "since_date": since_date,
            "until_date": until_date,
            "latest_only": latest_only,
            "exact": exact,
            "dedup_company": dedup_company,
            "is_listed_only": is_listed_only,
            "limit": min(max(limit, 1), 50),
        },
    )
    return json.dumps(data, ensure_ascii=False)


@_tool()
async def search_cross_shareholdings(
    held_ticker: Annotated[
        Optional[str],
        Field(description="4-character ticker of the HELD stock for reverse lookup (e.g. '7974' to find every listed company holding Nintendo)."),
    ] = None,
    q: Annotated[
        Optional[str],
        Field(description="Partial name of the held stock in Japanese or English (e.g. 'トヨタ', 'SiTime')."),
    ] = None,
    holder_ticker: Annotated[
        Optional[str],
        Field(description="Optional 4-character ticker of the HOLDING company (e.g. '8766' for Tokio Marine)."),
    ] = None,
    industry: Annotated[
        Optional[str],
        Field(description="Optional TSE 33-sector industry filter of the holding company."),
    ] = None,
    holding_type: Annotated[
        Optional[Literal["specified_investment", "deemed_holding"]],
        Field(description="Filter by 'specified_investment' (特定投資株式) or 'deemed_holding' (みなし保有株式)."),
    ] = None,
    mutual_only: Annotated[
        bool,
        Field(description="If true, return only confirmed mutual cross-holdings (株式の相互保有 = 有)."),
    ] = False,
    reduced_only: Annotated[
        bool,
        Field(description="If true, return only positions where share count decreased YoY (active unwinding/sell-downs)."),
    ] = False,
    min_book_value_m: Annotated[
        Optional[float],
        Field(description="Minimum B/S carrying value in Million JPY (e.g. 10000 for >=¥10B)."),
    ] = None,
    since_date: Annotated[
        Optional[str],
        Field(description="Optional start date filter (YYYY-MM-DD) for multi-year historical search."),
    ] = None,
    until_date: Annotated[
        Optional[str],
        Field(description="Optional end date filter (YYYY-MM-DD) for multi-year historical search."),
    ] = None,
    latest_only: Annotated[
        bool,
        Field(description="If true (default), return latest filing per company (ignored when since_date/until_date is set)."),
    ] = True,
    sort_by: Annotated[
        Literal["book_value", "shares_change", "submitted_at"],
        Field(description="Sort field: 'book_value' (default), 'shares_change', or 'submitted_at'."),
    ] = "book_value",
    order: Annotated[
        Literal["desc", "asc"],
        Field(description="Sort order: 'desc' (default) or 'asc'."),
    ] = "desc",
    limit: Annotated[
        int,
        Field(ge=1, le=100, description="Maximum positions to return (1–100, default 20)."),
    ] = 20,
) -> str:
    """Search and reverse-lookup 363,000+ strategic cross-shareholding positions (政策保有株式) across 8 years of EDINET Annual Reports (2019–2026).

    Use `held_ticker` to discover hidden sub-5% corporate holders of any stock, or `reduced_only=True` to screen major YoY unwindings.
    Returns JSON with `total` count and `results` (`holder_ticker`, `held_name`, `held_ticker`, `shares_current`, `shares_change`, `book_value_current_m`, `holding_purpose`).
    """
    data = await _call_api(
        "/api/v1/cross-shareholdings",
        {
            "held_ticker": held_ticker,
            "q": q,
            "holder_ticker": holder_ticker,
            "industry": industry,
            "holding_type": holding_type,
            "mutual_only": mutual_only,
            "reduced_only": reduced_only,
            "min_book_value_m": min_book_value_m,
            "since_date": since_date,
            "until_date": until_date,
            "latest_only": latest_only,
            "sort_by": sort_by,
            "order": order,
            "limit": min(max(limit, 1), 100),
        },
    )
    return json.dumps(data, ensure_ascii=False)


@_tool()
async def get_cross_shareholdings(
    ticker: Annotated[
        str,
        Field(description="4-character TSE stock ticker of the holding company (e.g. '8766' for Tokio Marine, '6875' for MegaChips)."),
    ],
    holding_type: Annotated[
        Optional[Literal["specified_investment", "deemed_holding"]],
        Field(description="Filter by 'specified_investment' (特定投資株式) or 'deemed_holding' (みなし保有株式)."),
    ] = None,
    mutual_only: Annotated[
        bool,
        Field(description="If true, return only mutual cross-holding positions."),
    ] = False,
    reduced_only: Annotated[
        bool,
        Field(description="If true, return only positions reduced YoY."),
    ] = False,
    limit: Annotated[
        int,
        Field(ge=1, le=200, description="Maximum positions to return (1–200, default 50)."),
    ] = 50,
) -> str:
    """Get a Japanese company's full strategic cross-shareholding portfolio (政策保有株式一覧), YoY share reductions, and total value as % of net assets (ISS 20% benchmark).

    Returns JSON with portfolio summary (`total_book_value_m`, `net_assets_ratio_pct`, `position_count`) and individual holdings (`held_name`, `held_ticker`, `shares_current`, `shares_prior`, `book_value_current_m`, `holding_purpose`).
    """
    data = await _call_api(
        f"/api/v1/cross-shareholdings/{ticker.strip().upper()}",
        {
            "holding_type": holding_type,
            "mutual_only": mutual_only,
            "reduced_only": reduced_only,
            "limit": min(max(limit, 1), 200),
        },
    )
    return json.dumps(data, ensure_ascii=False)


@_tool()
async def search_extraordinary_reports(
    ticker: Annotated[
        Optional[str],
        Field(description="Optional 4-character TSE stock ticker (e.g. '3205', '7203')."),
    ] = None,
    category: Annotated[
        Optional[
            Literal[
                "agm_resolution",
                "representative_change",
                "significant_event",
                "ma_subsidiary",
                "stock_options",
                "major_shareholder_change",
                "auditor_change",
                "overseas_offering",
            ]
        ],
        Field(description="Statutory event category: 'agm_resolution', 'representative_change' (CEO turnover), 'ma_subsidiary', 'major_shareholder_change', 'auditor_change', 'significant_event', 'stock_options', or 'overseas_offering'."),
    ] = None,
    q: Annotated[
        Optional[str],
        Field(description="Optional keyword search inside the Extraordinary Report summary/body (Japanese or English)."),
    ] = None,
    since_date: Annotated[
        Optional[str],
        Field(description="Filter filings submitted on or after this date in YYYY-MM-DD format (e.g. '2026-01-01')."),
    ] = None,
    include_body: Annotated[
        bool,
        Field(description="If true, include full filing body text (larger payload). Default false."),
    ] = False,
    limit: Annotated[
        int,
        Field(ge=1, le=100, description="Maximum filings to return (1–100, default 20)."),
    ] = 20,
) -> str:
    """Search 23,000+ EDINET Extraordinary Reports (臨時報告書 / docTypeCode=180) auto-classified by corporate event type.

    Ideal for tracking Representative Director (CEO) changes, M&A/subsidiary transfers, major shareholder shifts, and auditor changes.
    Returns JSON with `total` count and `results` (`doc_id`, `ticker`, `company_name`, `submitted_at`, `event_category`, `reason_summary`, `edinet_url`).
    """
    data = await _call_api(
        "/api/v1/extraordinary-reports",
        {
            "ticker": ticker,
            "category": category,
            "q": q,
            "since_date": since_date,
            "include_body": include_body,
            "limit": min(max(limit, 1), 100),
        },
    )
    return json.dumps(data, ensure_ascii=False)


@_tool()
async def search_agm_votes(
    ticker: Annotated[
        Optional[str],
        Field(description="Optional 4-character TSE stock ticker (e.g. '3205' for Daido Limited, '6875' for MegaChips)."),
    ] = None,
    q: Annotated[
        Optional[str],
        Field(description="Keyword search in proposal title or candidate name (e.g. '配当', '取締役', '自社株')."),
    ] = None,
    max_approval_ratio: Annotated[
        Optional[float],
        Field(description="Maximum approval percentage (e.g. 75.0 to screen low-support management proposals)."),
    ] = None,
    min_approval_ratio: Annotated[
        Optional[float],
        Field(description="Minimum approval percentage (e.g. 30.0 to screen high-support shareholder proposals)."),
    ] = None,
    result: Annotated[
        Optional[Literal["approved", "rejected"]],
        Field(description="Filter by vote outcome: 'approved' or 'rejected'."),
    ] = None,
    shareholder_proposals_only: Annotated[
        bool,
        Field(description="If true, return only shareholder-submitted proposals (株主提案)."),
    ] = False,
    is_listed_only: Annotated[
        bool,
        Field(description="If true (default), exclude delisted/TOB-completed companies. Set false for historical backtests."),
    ] = True,
    since_date: Annotated[
        Optional[str],
        Field(description="Filter AGM filings submitted on or after YYYY-MM-DD (e.g. '2025-01-01')."),
    ] = None,
    sort_by: Annotated[
        Literal["approval_ratio", "submitted_at"],
        Field(description="Sort field: 'approval_ratio' (default) or 'submitted_at'."),
    ] = "approval_ratio",
    order: Annotated[
        Literal["asc", "desc"],
        Field(description="Sort order: 'asc' (lowest approval first, default) or 'desc' (highest first)."),
    ] = "asc",
    limit: Annotated[
        int,
        Field(ge=1, le=100, description="Maximum proposal rows to return (1–100, default 20)."),
    ] = 20,
) -> str:
    """Screen 91,000+ structured AGM voting results (株主総会 議決権行使結果) across ~4,000 Japanese listed companies (2024–2026).

    Find controversial management director reappointments (`result='approved'`, `max_approval_ratio=75.0`) or contested shareholder proposals (`shareholder_proposals_only=True`, `order='desc'`).
    Returns JSON with `total` count, `proposal_summaries`, and `results` (`ticker`, `item_label`, `votes_for`, `votes_against`, `approval_ratio_pct`, `result`, `is_shareholder_proposal`).
    """
    data = await _call_api(
        "/api/v1/agm-votes",
        {
            "ticker": ticker,
            "q": q,
            "max_approval_ratio": max_approval_ratio,
            "min_approval_ratio": min_approval_ratio,
            "result": result,
            "shareholder_proposals_only": shareholder_proposals_only,
            "is_listed_only": is_listed_only,
            "since_date": since_date,
            "sort_by": sort_by,
            "order": order,
            "limit": min(max(limit, 1), 100),
        },
    )
    return json.dumps(data, ensure_ascii=False)


@_tool()
async def search_tender_offers(
    year: Annotated[
        Optional[int],
        Field(ge=2021, le=2030, description="Optional TOB filing calendar year (e.g. 2026, 2025)."),
    ] = None,
    since_date: Annotated[
        Optional[str],
        Field(description="Optional start date filter YYYY-MM-DD for TOB filing date."),
    ] = None,
    industry: Annotated[
        Optional[str],
        Field(description="Optional target company TSE 33-sector industry in English or Japanese."),
    ] = None,
    deal_type: Annotated[
        Optional[Literal["mbo", "full_subsidiary", "going_private", "partial_acquisition", "self_tob", "other"]],
        Field(description="Deal classification: 'mbo', 'full_subsidiary', 'going_private', 'partial_acquisition', 'self_tob', or 'other'."),
    ] = None,
    result_status: Annotated[
        Optional[Literal["succeeded", "failed", "ongoing", "unknown"]],
        Field(description="TOB outcome status: 'succeeded', 'failed', 'ongoing', or 'unknown'."),
    ] = None,
    target_opinion: Annotated[
        Optional[Literal["support_recommend", "support_neutral", "neutral", "oppose"]],
        Field(description="Target board opinion from 290 filing: 'support_recommend', 'support_neutral', 'neutral', or 'oppose'."),
    ] = None,
    exclude_self_tob: Annotated[
        bool,
        Field(description="If true, exclude self-tender offers (自己株式の公開買付け)."),
    ] = False,
    min_amendments: Annotated[
        Optional[int],
        Field(ge=0, description="Minimum number of 250 amendment filings (price hikes or period extensions)."),
    ] = None,
    q: Annotated[
        Optional[str],
        Field(description="Search keyword matching target name, acquirer name, or 4-character ticker."),
    ] = None,
    sort_by: Annotated[
        Literal["filed_date", "offer_price_jpy", "amendment_count", "post_ownership_pct"],
        Field(description="Sort field: 'filed_date' (default), 'offer_price_jpy', 'amendment_count', or 'post_ownership_pct'."),
    ] = "filed_date",
    order: Annotated[
        Literal["desc", "asc"],
        Field(description="Sort order: 'desc' (default) or 'asc'."),
    ] = "desc",
    limit: Annotated[
        int,
        Field(ge=1, le=100, description="Maximum TOB deals to return (1–100, default 20)."),
    ] = 20,
) -> str:
    """Screen 5 years (620+ deals) of Japanese Tender Offers (TOB) consolidated across EDINET 240 (Filing), 250 (Amendments), 270 (Outcome), and 290 (Target Opinion).

    Filter MBOs, parent-subsidiary buyouts, failed/contested TOBs (`result_status='failed'`), or extended deals (`min_amendments=1`).
    Returns JSON with `total_count`, `has_more`, and `results` (`target_ticker`, `target_name`, `acquirer_name`, `deal_type`, `offer_price_jpy`, `amendment_count`, `target_opinion`, `result_status`, `post_ownership_pct`, `edinet_url`).
    """
    data = await _call_api(
        "/api/v1/tender-offers",
        {
            "year": year,
            "since_date": since_date,
            "industry": industry,
            "deal_type": deal_type,
            "result_status": result_status,
            "target_opinion": target_opinion,
            "exclude_self_tob": exclude_self_tob,
            "min_amendments": min_amendments,
            "q": q,
            "sort_by": sort_by,
            "order": order,
            "limit": min(max(limit, 1), 100),
        },
    )
    return json.dumps(data, ensure_ascii=False)


@_tool()
async def get_company_tender_offers(
    ticker: Annotated[
        str,
        Field(description="4-character TSE stock ticker (e.g. '4714' for Riso Kyoiku Group, '3003' for Hulic)."),
    ],
) -> str:
    """Retrieve all Japanese Tender Offers (TOB) where a company was either the target (`as_target`) or the acquirer (`as_acquirer`).

    Returns JSON with `as_target` and `as_acquirer` deal arrays including offer prices, periods, board opinions, outcomes, post-TOB ownership %, and `edinet_url`.
    """
    data = await _call_api(f"/api/v1/tender-offers/{ticker.strip()}")
    return json.dumps(data, ensure_ascii=False)


@_tool()
async def search_share_buybacks(
    active_only: Annotated[
        bool,
        Field(description="If true, return only currently ongoing share buyback programs (period_end >= today & progress < 99.5%), deduplicated to latest report per program."),
    ] = False,
    industry: Annotated[
        Optional[str],
        Field(description="Optional TSE 33-sector industry filter in English or Japanese (e.g. 'Electric Appliances')."),
    ] = None,
    month: Annotated[
        Optional[str],
        Field(description="Optional report month filter in YYYY-MM format (e.g. '2026-10')."),
    ] = None,
    method: Annotated[
        Optional[Literal["market", "tostnet3", "tob", "off_market"]],
        Field(description="Acquisition method: 'market' (open market), 'tostnet3', 'tob' (self-TOB), or 'off_market'."),
    ] = None,
    min_remaining_bn: Annotated[
        Optional[float],
        Field(ge=0, description="Minimum remaining authorized buyback capacity in Billion JPY (e.g. 10.0 for >=¥10B)."),
    ] = None,
    sort_by: Annotated[
        Literal["remaining_amount", "monthly_amount", "auth_amount", "progress_pct", "treasury_ratio", "report_month"],
        Field(description="Sort field: 'remaining_amount' (default), 'monthly_amount', 'auth_amount', 'progress_pct', 'treasury_ratio', or 'report_month'."),
    ] = "remaining_amount",
    order: Annotated[
        Literal["desc", "asc"],
        Field(description="Sort order: 'desc' (default) or 'asc'."),
    ] = "desc",
    limit: Annotated[
        int,
        Field(ge=1, le=100, description="Maximum buyback records to return (1–100, default 20)."),
    ] = 20,
) -> str:
    """Screen monthly Share Buyback Status Reports (自己株券買付状況報告書 / EDINET doc_type=220) across 1,220+ TSE listed companies (¥22.8T+ executed).

    Use `active_only=True` to find currently ongoing buyback programs ranked by remaining capacity (`remaining_amount_bn`) and execution progress %.
    Returns JSON with `total_count`, `has_more`, and `results` (`ticker`, `company_name`, `auth_amount_jpy`, `monthly_amount_jpy`, `cumulative_amount_jpy`, `remaining_amount_bn`, `progress_amount_pct`, `treasury_ratio_pct`, `edinet_url`).
    """
    data = await _call_api(
        "/api/v1/buybacks",
        {
            "active_only": active_only,
            "industry": industry,
            "month": month,
            "method": method,
            "min_remaining_bn": min_remaining_bn,
            "sort_by": sort_by,
            "order": order,
            "limit": min(max(limit, 1), 100),
        },
    )
    return json.dumps(data, ensure_ascii=False)


@_tool()
async def get_company_share_buybacks(
    ticker: Annotated[
        str,
        Field(description="4-character TSE stock ticker (e.g. '7203' for Toyota, '6758' for Sony)."),
    ],
    limit: Annotated[
        int,
        Field(ge=1, le=100, description="Maximum monthly reports to return (1–100, default 24, newest first)."),
    ] = 24,
) -> str:
    """Retrieve a company's monthly Share Buyback execution history (EDINET doc_type=220), active buyback programs with remaining capacity, full-history executed total, and treasury share ratio."""
    data = await _call_api(
        f"/api/v1/buybacks/{ticker.strip()}",
        {"limit": min(max(limit, 1), 100)},
    )
    return json.dumps(data, ensure_ascii=False)


@_tool()
async def search_yuho_amendments(
    ticker: Annotated[
        Optional[str],
        Field(description="Optional 4-character TSE stock ticker (e.g. '4385' for Mercari, '4088' for Air Water, '4568' for Daiichi Sankyo)."),
    ] = None,
    category: Annotated[
        Optional[Literal["financials", "human_capital", "governance", "audit_fee", "shares", "risk", "other"]],
        Field(description="Optional amendment category filter: 'financials' (accounting restatements), 'human_capital', 'governance', 'audit_fee', 'shares', 'risk', or 'other'."),
    ] = None,
    q: Annotated[
        Optional[str],
        Field(description="Optional keyword search across official amendment reason, amended items, and diff text (e.g. '特別調査委員会', '不適切', '賃金')."),
    ] = None,
    since: Annotated[
        Optional[str],
        Field(description="Filter amendments submitted on or after YYYY-MM-DD (e.g. '2026-01-01')."),
    ] = None,
    until: Annotated[
        Optional[str],
        Field(description="Filter amendments submitted on or before YYYY-MM-DD."),
    ] = None,
    listed_only: Annotated[
        bool,
        Field(description="If true (default), filter to currently listed TSE companies."),
    ] = True,
    include_diff: Annotated[
        bool,
        Field(description="If true, include full amendment diff text and extracted revised XBRL metrics (larger payload). Default false."),
    ] = False,
    limit: Annotated[
        int,
        Field(ge=1, le=100, description="Maximum amendment records to return (1–100, default 20)."),
    ] = 20,
) -> str:
    """Search 10 years (6,337+ filings) of Japanese Annual Securities Report Amendments (訂正有価証券報告書 / EDINET doc_type=130).

    Track accounting restatements, special investigation committee disclosures, human capital metric corrections (gender wage gap, male childcare leave), and governance / audit-fee amendments.
    Note: Core financial & ESG numeric restatements are also automatically patched into `get_financials` and `get_esg_metrics`.
    Returns JSON with `total_matched`, `returned`, and `items` (`doc_id`, `edinet_url`, `ticker`, `company_name`, `submitted_at`, `target_period_end`, `revision_no`, `categories`, `amendment_reason`, `amended_items`).
    """
    data = await _call_api(
        "/api/v1/amendments",
        {
            "ticker": ticker,
            "category": category,
            "q": q,
            "since": since,
            "until": until,
            "listed_only": listed_only,
            "include_diff": include_diff,
            "limit": min(max(limit, 1), 100),
        },
    )
    return json.dumps(data, ensure_ascii=False)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
