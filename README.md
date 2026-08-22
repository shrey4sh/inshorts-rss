# inshorts-rss

**RSS feeds for [Inshorts](https://inshorts.com)** — the 60-word news app — which doesn't offer any official RSS.

Self-host a tiny server that turns Inshorts' JSON API into clean RSS 2.0 feeds with images, correct dates and stable GUIDs.

```xml
<item>
  <title>Gold crosses ₹1.6 lakh per 10 grams in India</title>
  <link>https://shrts.in/9fkfbhp6gg</link>
  <description><p>Gold prices crossed ₹1.6 lakh...</p><img src="..." /></description>
  <pubDate>Sat, 22 Aug 2026 05:20:00 +0000</pubDate>
</item>
```

## Feeds

| Feed | URL |
|---|---|
| All News | `/all.xml` |
| Trending | `/trending.xml` |
| Top Stories | `/top.xml` |

> **Note:** Inshorts' web API only serves these three categories. The other categories (Sports, Tech, Business…) exist only in their mobile apps behind a private API — this is an Inshorts limitation, not a bug here.

## Quick start

```bash
pip install -r requirements.txt   # no dependencies, but keeps pip happy
python inshorts_rss.py --port 9124 --base-url https://your-domain.com
```

Subscribe in any RSS reader to `https://your-domain.com/all.xml`.

### Docker

```bash
docker build -t inshorts-rss .
docker run -d -p 9124:9124 -e BASE_URL=https://your-domain.com inshorts-rss
```

### Docker Compose

```yaml
services:
  inshorts-rss:
    build: .
    ports:
      - "9124:9124"
    environment:
      BASE_URL: https://your-domain.com
    restart: unless-stopped
```

## Configuration

| Env var | Flag | Default | Description |
|---|---|---|---|
| `PORT` | `--port` | `9124` | Listen port |
| `BASE_URL` | `--base-url` | `http://localhost:9124` | Public URL (used for feed self-links) |

- Responses are cached for **30 minutes** (`CACHE_TTL` in the source) — be nice to Inshorts' API.
- `/health` endpoint for uptime monitors.

## Why not just scrape the website?

The website's HTML ignores category parameters and always renders top stories. The JSON API
(`inshorts.com/api/en/news`) works but requires `include_card_data=true` or every item comes
back empty. This project handles those quirks and serves standards-compliant RSS on top.

## Disclaimer

This is an unofficial bridge and is not affiliated with Inshorts. Use responsibly —
the default 30-minute cache exists so you don't hammer their API. If you run a public
instance, consider increasing it.

## License

MIT
