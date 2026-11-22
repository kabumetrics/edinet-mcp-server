#!/usr/bin/env python3
"""
Kabumetrics Japan EDINET MCP Server (RapidAPI Client)

A lightweight, single-file Model Context Protocol (MCP) server for Claude Desktop,
Cursor, Windsurf, and other MCP-compatible AI assistants.

Usage (no manual pip install required if `uv` is installed):
    EDINET_RAPIDAPI_KEY="your-key" uv run --with mcp --with httpx edinet_mcp.py

Or with standard Python:
    pip install mcp httpx
    EDINET_RAPIDAPI_KEY="your-key" python edinet_mcp.py
"""

import json
import os
from typing import Any, Dict, Optional

import httpx
try:
    from mcp.server.fastmcp import FastMCP
except ImportError:
    from mcp.server.mcpserver import MCPServer as FastMCP

DEFAULT_HOST = "kabumetrics-japan-stock-financials-filings.p.rapidapi.com"
API_HOST = os.environ.get("EDINET_RAPIDAPI_HOST", DEFAULT_HOST).strip()
BASE_URL = f"https://{API_HOST}"

mcp = FastMCP("kabumetrics-edinet")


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
            "and set EDINET_RAPIDAPI_KEY in your MCP config."
        )
    return key


async def _call_api(path: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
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
        return resp.json()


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


@mcp.tool()
async def list_industries() -> str:
    """List all official TSE 33-sector industries with Japanese/English names and company counts."""
    data = await _call_api("/api/v1/industries")
    return json.dumps(data, ensure_ascii=False)


@mcp.tool()
async def search_companies(
    q: Optional[str] = None,
    industry: Optional[str] = None,
    is_listed: Optional[bool] = True,
    limit: int = 20,
) -> str:
    """Search Japanese companies by name (English/Japanese), ticker (e.g. '7203', '285A'), or TSE 33-sector industry."""
    data = await _call_api(
        "/api/v1/companies",
        {"q": q, "industry": industry, "is_listed": is_listed, "limit": min(max(limit, 1), 100)},
    )
    return json.dumps(data, ensure_ascii=False)


@mcp.tool()
async def get_company_profile(ticker: str) -> str:
    """Get detailed company profile, TSE market segment, industry, corporate number, and data availability for a Japanese stock ticker (e.g. '7203', '6758', '285A')."""
    data = await _call_api(f"/api/v1/companies/{ticker}")
    return json.dumps(data, ensure_ascii=False)


@mcp.tool()
async def screen_financials(
    tickers: Optional[str] = None,
    industry: Optional[str] = None,
    min_roe: Optional[float] = None,
    min_equity_ratio: Optional[float] = None,
    min_revenue: Optional[float] = None,
    min_net_income: Optional[float] = None,
    min_salary: Optional[float] = None,
    min_employees: Optional[int] = None,
    accounting_standard: Optional[str] = None,
    doc_type: Optional[str] = None,
    sort_by: str = "roe",
    order: str = "desc",
    limit: int = 20,
    offset: int = 0,
) -> str:
    """Cross-sectional financial screening and ranking across all Japanese listed companies (bulk tickers, industry, ROE, equity ratio, revenue, net income, accounting_standard)."""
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
            "accounting_standard": accounting_standard,
            "doc_type": doc_type,
            "sort_by": sort_by,
            "order": order,
            "limit": min(max(limit, 1), 100),
            "offset": max(offset, 0),
        },
    )
    return json.dumps(data, ensure_ascii=False)


@mcp.tool()
async def get_financials(ticker: str, doc_type: str = "120") -> str:
    """
    Get multi-year standardized financial statements and ratios (Revenue, Operating Income, Net Income, Assets, ROE, ROA, Cash Flows, Capex, R&D, EPS, DPS, DOE) for a Japanese company.
    doc_type: '120' for Annual Securities Reports (default), '140' for Quarterly, '160' for Semi-Annual, or 'all'.
    """
    data = await _call_api(f"/api/v1/financials/{ticker}", {"doc_type": doc_type})
    return json.dumps(data, ensure_ascii=False)


@mcp.tool()
async def get_esg_metrics(ticker: str) -> str:
    """Get official Human Capital & Diversity ESG disclosures for a Japanese company (average annual salary, average age, tenure, female director ratio, female management ratio, male childcare leave ratio, gender wage gap)."""
    data = await _call_api(f"/api/v1/esg/{ticker}")
    return json.dumps(data, ensure_ascii=False)


@mcp.tool()
async def screen_esg(
    industry: Optional[str] = None,
    min_salary: Optional[float] = None,
    min_female_ratio: Optional[float] = None,
    min_employees: Optional[int] = None,
    sort_by: str = "avg_annual_salary",
    order: str = "desc",
    limit: int = 20,
) -> str:
    """Screen and rank listed Japanese companies by Human Capital & ESG metrics (avg_annual_salary, female_management_ratio, female_director_ratio, male_childcare_leave_ratio, gender_wage_gap_all, revenue_per_employee, profit_per_employee)."""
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


@mcp.tool()
async def screen_shareholders(
    q: Optional[str] = None,
    ticker: Optional[str] = None,
    industry: Optional[str] = None,
    type: Optional[str] = None,
    rank: Optional[int] = None,
    min_ratio: Optional[float] = None,
    latest_only: bool = True,
    limit: int = 20,
    offset: int = 0,
) -> str:
    """Reverse-lookup and cross-sectional search of Top 10 Major Shareholders (大株主の状況) across all listed Japanese companies."""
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


@mcp.tool()
async def get_major_shareholders(ticker: str) -> str:
    """Get Top 10 Major Shareholders (大株主の状況) history from official EDINET filings for a Japanese company."""
    data = await _call_api(f"/api/v1/shareholders/{ticker}")
    return json.dumps(data, ensure_ascii=False)


@mcp.tool()
async def get_large_shareholdings(ticker: str) -> str:
    """Get 5% Rule Large Shareholding Reports (大量保有報告書 / activist & institutional stake changes) for a Japanese company."""
    data = await _call_api(f"/api/v1/ownership/{ticker}")
    return json.dumps(data, ensure_ascii=False)


@mcp.tool()
async def get_recent_large_shareholdings(
    ticker: Optional[str] = None,
    filer: Optional[str] = None,
    limit: int = 20,
) -> str:
    """Browse recent 5% Rule Large Shareholding filings across Japan (filter optionally by target ticker or activist/institutional filer name)."""
    data = await _call_api(
        "/api/v1/ownership",
        {"ticker": ticker, "filer": filer, "limit": min(max(limit, 1), 100)},
    )
    return json.dumps(data, ensure_ascii=False)


@mcp.tool()
async def get_report_full_text(
    ticker: str,
    year: Optional[int] = None,
    doc_id: Optional[str] = None,
    max_chars: int = 25000,
) -> str:
    """Retrieve complete Chapter 2 (第二部【事業の状況】) Markdown full-text of an Annual Securities Report (有価証券報告書)."""
    data = await _call_api(f"/api/v1/reports/{ticker}/full-text", {"year": year, "doc_id": doc_id})
    data = _truncate_text_fields(data, max_chars)
    return json.dumps(data, ensure_ascii=False)


@mcp.tool()
async def get_report_section(
    ticker: str,
    section: str = "mda",
    year: Optional[int] = None,
    max_chars: int = 25000,
) -> str:
    """
    Retrieve a clean Markdown section from a company's Annual Securities Report (有価証券報告書).
    section: 'mda' (MD&A), 'risks' (Business Risks), 'strategy' (Management Strategy), 'sustainability' (ESG/Climate), 'remuneration' (Executive Compensation), 'governance', 'rd_activities', 'employees', 'officers'.
    year: Optional submission year (e.g. 2025, 2024).
    max_chars: Truncation limit to protect LLM context window (default 25000).
    """
    data = await _call_api(f"/api/v1/reports/{ticker}/{section}", {"year": year})
    data = _truncate_text_fields(data, max_chars)
    return json.dumps(data, ensure_ascii=False)


@mcp.tool()
async def search_reports(
    q: str,
    section: Optional[str] = None,
    industry: Optional[str] = None,
    year: Optional[int] = None,
    latest_only: bool = True,
    limit: int = 10,
) -> str:
    """
    Full-text bilingual keyword search across 10 years of Japanese Annual Securities Reports (e.g. 'semiconductor', 'supply chain', 'AI', '地政学', '為替').
    section: optional filter ('risks', 'strategy', 'sustainability', 'mda', 'rd_activities', 'governance', 'remuneration', 'employees', 'officers', 'all').
    """
    data = await _call_api(
        "/api/v1/reports/search",
        {
            "q": q,
            "section": section,
            "industry": industry,
            "year": year,
            "latest_only": latest_only,
            "limit": min(max(limit, 1), 50),
        },
    )
    return json.dumps(data, ensure_ascii=False)


def main() -> None:
    mcp.run()


if __name__ == '__main__':
    main()
