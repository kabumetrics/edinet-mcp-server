# KabuMetrics 日本株 EDINET MCP サーバー

[English README](./README.md) | [MCP導入ガイド](https://kabumetrics.com/reports/ja/mcp-guide) | [API Playground](https://kabumetrics.com/playground_ja) | [EDINET調査レポート](https://kabumetrics.com/reports/ja/)

**Claude Desktop / Cursor / Windsurf / Antigravity** などの MCP 対応 AI アシスタントから、**金融庁 EDINET の一次情報（東証上場4,000社超の10年財務・10年セグメント別業績・大株主・大量保有報告・政策保有株・株主総会賛成率・有報本文・人的資本データ）** を直接検索・分析できる公式 MCP サーバーです。

---

## 搭載ツール一覧（全25ツール）

- **企業・業種**：`list_industries` / `search_companies` / `get_company_profile`
- **10年財務・スクリーニング**：`get_financials` / `screen_financials`（売上・営業利益・純利益・ROE・自己資本比率・CF・R&D・DOE 等・訂正有報自動反映済み）
- **セグメント別業績・主要顧客（10年・38.7万行）**：`get_company_segments` / `search_segments`（事業・地域・製品セグメントと売上10%超の主要顧客サプライチェーン）
- **TOB（公開買付・5年）＆ 自社株買い月次実績**：`search_tender_offers` / `get_company_tender_offers` / `search_share_buybacks` / `get_company_share_buybacks`（MBO・完全子会社化・不成立案件・進行中の自社株買い残り枠22.8兆円超）
- **訂正有価証券報告書（10年・6,337件）**：`search_yuho_amendments`（財務諸表訂正・特別調査委員会・人的資本修正・監査報酬の訂正理由＆差分検索）
- **大株主（上位10名）＆逆引き**：`get_major_shareholders` / `screen_shareholders`（光通信・バークシャー系・日本生命などの保有銘柄を逆引き）
- **5%ルール（大量保有報告書・変更報告書）**：`get_large_shareholdings` / `get_recent_large_shareholdings`
- **政策保有株式（特定投資株式・8年分）**：`get_cross_shareholdings` / `search_cross_shareholdings`（対純資産比率・持ち合い有無・前年比売却・銘柄逆引き）
- **株主総会 議決権賛成率＆臨時報告書**：`search_agm_votes` / `search_extraordinary_reports`（賛成率ワースト・株主提案・社長交代・M&A 等）
- **人的資本・ESG**：`get_esg_metrics` / `screen_esg`（平均年収・女性役員比率・男性育休取得率・男女賃金差異）
- **有価証券報告書 本文・全文検索**：`get_report_section` / `get_report_full_text` / `search_reports`（事業等のリスク・経営戦略・MD&A・ガバナンス・役員報酬・研究開発活動）

---

## 事前準備：無料 API キーの取得（$0/月）

1. RapidAPI の無料プラン（**Basic $0/月・クレジットカード不要**）に登録します：  
   👉 **[RapidAPI で無料 X-RapidAPI-Key を取得](https://rapidapi.com/kabumetric-labs-kabumetric-labs-default/api/kabumetrics-japan-stock-financials-filings/pricing)**
2. 発行された `X-RapidAPI-Key` をコピーします。

---

## セットアップ方法

### 方法1：`uvx` で1行セットアップ（おすすめ）

Claude Desktop（`claude_desktop_config.json`）や Cursor（`~/.cursor/mcp.json`）に以下を追記します：

```json
{
  "mcpServers": {
    "kabumetrics-edinet": {
      "command": "uvx",
      "args": ["kabumetrics-edinet-mcp"],
      "env": {
        "EDINET_RAPIDAPI_KEY": "ここにRapidAPIキーを貼り付け"
      }
    }
  }
}
```

### 方法2：通常の Python（`pip`）でインストール

```bash
pip install kabumetrics-edinet-mcp
```

```json
{
  "mcpServers": {
    "kabumetrics-edinet": {
      "command": "kabumetrics-edinet-mcp",
      "env": {
        "EDINET_RAPIDAPI_KEY": "ここにRapidAPIキーを貼り付け"
      }
    }
  }
}
```

---

## AI への質問例

- 「トヨタ自動車（7203）の10年財務推移と、最新有報の『事業等のリスク』の要点をまとめて」
- 「光通信グループが大株主上位10名に入っている上場企業を比率が高い順に教えて」
- 「直近の大量保有報告書（5%ルール）でアクティビストが買い増している銘柄を調べて」
- 「情報・通信業で平均年収が高く、女性役員比率も高い企業トップ15を教えて」
- 「最新有報で『DOE』や『累進配当』について言及している企業を検索して」

---

## 免責事項

本サーバーは金融庁 EDINET の公開情報を自動解析した参考情報を提供するものであり、投資助言・勧誘を目的としたものではありません。投資判断の際は必ず公式の開示書類をご確認ください。
