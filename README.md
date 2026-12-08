# RSSHub Python

> 🍰 Everything can be RSS

RSSHub Python is a lightweight, extensible RSS generator. It is a Python-based implementation of the [original RSSHub](https://github.com/DIYgod/RSSHub) philosophy: bringing RSS feeds to everything.

**Demo**: [https://pyrsshub.vercel.app](https://pyrsshub.vercel.app)

---

## ✨ Key Features

- **Versatile Source Support**: Generate RSS from CSV, TSV, TXT, PDF, EPUB, MOBI, and even raw HTML.
- **Intelligent Extraction**: Built-in readability engine to extract clean content from web pages and formatted documents.
- **Playwright Powered**: Seamlessly handles dynamic, JavaScript-heavy websites using modern browser automation.
- **Smart Caching**: Implements Stale-While-Revalidate (SWR) strategies to balance performance and freshness.
- **Hugging Face Integration**: Turn datasets on Hugging Face into fresh RSS feeds.
- **Anki Integration**: Sync your due cards as an RSS feed for mobile review.

---

## 🚀 Quick Start

Ensure you have [uv](https://github.com/astral-sh/uv) installed.

```bash
git clone https://github.com/alphardex/RSSHub-python
cd RSSHub-python
uv sync
uv run flask run
```

> **Note**: For full features (Playwright, PDF processing, etc.), use `pip install -r requirements-full.txt` instead of the default `requirements.txt`.

---

## 🛠 Advanced Features

### Dynamic Source Discovery (`/randomline`)
Extract random content blocks from various file formats.
- Supports: `CSV`, `TSV`, `TXT`, `MD`, `PDF`, `EPUB`, `MOBI`, and Web URLs.
- Features: Automatic paragraph joining for PDFs and readability extraction for web pages.
- Parameters:
  - `url`: Custom file URL (supports CSV/TXT/MD/PDF/EPUB/MOBI or web pages)
  - `title_col`: Column index for title (0-based, default: 0)
  - `delimiter`: Separator type (`tab`, `newline`, `double_newline`, `triple_newline`, etc.)
    For `MD`/HTML sources one physical line = one item by default; use `p` to keep whole paragraphs merged.
  - `min_length`: Minimum title length requirement
  - `include_context`: Include previous and next lines in description when set to `true`

### Proxy Readability (`/proxy/readability`)
A dedicated endpoint to extract clean text from any URL, stripping away ads and navigation.

### Google News Search (`/google/news/:keyword`)
Turn Google News search results into a clean, deduplicated RSS feed.
- Example: `/google/news/火了|财富密码|流量密码?site=36kr.com&when=7d`
- Parameters:
  - `q`: Keywords (also accepted as the path segment); separate multiple terms with `|` or `,`
  - `site`: Restrict to one or more domains, e.g. `36kr.com,ithome.com`
  - `intitle`: `1` (default) matches titles only; `0` matches the full text
  - `exclude`: Terms to exclude
  - `when`: Time range, e.g. `24h`, `7d`, `1m`
  - `hl` / `gl` / `ceid`: Language / region / edition (`ceid` is derived from `gl` + `hl` when omitted)
  - `dedup`: `title` (default) / `title+source` / `guid` / `link` / `none`
  - `similar`: Fuzzy title dedup threshold (0-1, e.g. `0.9`); disabled by default
  - `source`: Keep the trailing " - Publisher" in titles (`1`, default) or strip it (`0`)
  - `sort`: Sort by publish time descending (`1`, default)

> **Why dedup by title instead of `guid`?**
> A Google News `guid` is a *story cluster* ID: the same article re-crawled from the same
> publisher gets a **different** guid (in one real request, a single 36Kr article appeared
> 3 times with 3 distinct guids). And `<link>` is a unique
> `news.google.com/rss/articles/<CBMi...>` redirect URL, so deduping by link is a no-op.
> The default strategy normalizes titles (strips the " - Publisher" suffix, ignores
> punctuation, case and full/half-width differences) and keeps the newest copy.

### Jiucaishuo Broadcasts (`/jiucaishuo/feed`)
Subscribe to the public broadcast stream at [韭圈 · 投研工作台](https://jiucaishuo.com/feed).
- Examples: `/jiucaishuo/feed`, `/jiucaishuo/feed?agent_id=13`, `/jiucaishuo/feed?tab=recommend&limit=20`
- `agent_id`: Optional positive integer to select a broadcast channel (shown in the website's channel URL).
- `tab`: `all` (default) or `recommend`; personal subscriptions and private robots require login and are not supported.
- Includes text, images and indicator chips, sorted newest first with stable entry IDs and Shanghai timestamps.
- Fetches up to 100 public entries within the last 90 days; supports the universal filters below.
- Uses the public HTTP API, no browser or extra dependencies required. Responses are cached for 5 minutes per query.
- Invalid parameters return HTTP 400; upstream failures return HTTP 502 and are not cached.

### Xiaohu X Digest (`/xiaohu/x`)

Subscribe to the daily "𝕏 速递" digest at [xiaohu.ai/x](https://xiaohu.ai/x/): Chinese-translated X/Twitter posts, grouped by day.
- Examples: `/xiaohu/x`, `/xiaohu/x?date=2026-12-08`, `/xiaohu/x?account=sama&limit=20`, `/xiaohu/x?lang=en`
- `date`: `YYYY-MM-DD`, must be one of the days currently published by the site (see `/m/api/x/days`); defaults to the latest day.
- `lang`: `zh` (default), `en` or `ja` — the language of the site's own translations.
- `account`: X handle (e.g. `sama`), case-insensitive; `category`: the site's own tag (e.g. `模型发布`).
- Renders retweets/quotes as blockquotes, keeps images and video links, and appends like/retweet/view counts.
- Returns 100 entries by default (a full day is ~1100); raise with `limit` up to 1000. Responses are cached for 5 minutes per query.
- Invalid `lang`/`date` return HTTP 400, unknown dates or accounts return HTTP 404, upstream failures return HTTP 502 and are not cached.

### Universal Filtering
Filter any feed using URL parameters:
- `include_title` / `include_description`: Case-insensitive keyword matching (supports `|` for OR).
- `exclude_title` / `exclude_description`: Remove unwanted content.
- `limit`: Control the number of items returned.

---

## ☁️ Deployment

### Docker (Recommended)
```bash
docker run -d \
  --name pyrsshub \
  -p 5000:5000 \
  --restart unless-stopped \
  --shm-size=512mb \
  hillerliao/pyrsshub:latest
```

### Cloud Platforms
- **Vercel**: [![Deploy with Vercel](https://vercel.app/button)](https://vercel.com/new/clone?repository-url=https%3A%2F%2Fgithub.com%2Fhillerliao%2Frsshub-python)
  > **Note**: The project is pre-configured for Vercel Lite Mode via `vercel.json`. It uses `requirements-lite.txt` to avoid the 250MB size limit.
  > Advanced features like Playwright and PDF parsing are disabled in Lite Mode.

- **Zeabur**: Supports both Git integration and pre-built Docker images.

---

## 🤝 Contributing

We welcome new spiders!
1. **Spider**: Create a script in `/rsshub/spiders/your_spider/`.
2. **Route**: Add the endpoint definition in `/rsshub/blueprints/main.py`.
3. **Docs**: Document your new feed in `/rsshub/templates/main/feeds.html`.

---

## 💬 Community

- **Discord**: [Join our server](https://discord.gg/4BZBZuyx7p)
- **Contribution Guide**: Check our [crawler tutorial](https://juejin.cn/post/6953881777756700709) (Chinese).
