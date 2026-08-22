#!/usr/bin/env python3
"""
inshorts-rss — RSS feeds for Inshorts, which doesn't offer any.

Inshorts' web API only exposes three working categories (all_news, trending,
top_stories). This server proxies them as clean RSS 2.0 feeds with images,
correct pubDates and stable GUIDs.
"""
import argparse
import json
import os
import sys
import threading
import time
import urllib.request
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

UA = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
API = "https://inshorts.com/api/en/news"
CACHE_TTL = 1800  # 30 minutes

FEEDS = {
    "all_news": ("all", "All News"),
    "trending": ("trending", "Trending"),
    "top_stories": ("top", "Top Stories"),
}

# in-memory cache: {category: {"ts": epoch, "items": [...]}}
_cache = {}
_lock = threading.Lock()


def fetch_category(category: str, limit: int = 30, timeout: int = 15) -> list[dict]:
    """Fetch one category from Inshorts' JSON API. Requires include_card_data=true,
    otherwise news_obj comes back empty."""
    url = f"{API}?category={category}&max_limit={limit}&include_card_data=true"
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read())
    if data.get("error"):
        raise RuntimeError(f"Inshorts API error: {data.get('message')}")
    items = []
    for n in (data.get("data") or {}).get("news_list", []):
        no = n.get("news_obj") or {}
        if not no.get("title"):
            continue
        items.append({
            "title": no["title"],
            "content": no.get("content", ""),
            "img": no.get("image_url") or "",
            "link": no.get("shortened_url") or no.get("source_url") or "https://inshorts.com",
            "hash": no.get("hash_id", ""),
            "created": no.get("created_at"),
        })
    return items


def get_items(category: str) -> list[dict]:
    """Cached fetch — refreshes if older than CACHE_TTL."""
    with _lock:
        entry = _cache.get(category)
        if entry and time.time() - entry["ts"] < CACHE_TTL:
            return entry["items"]
    items = fetch_category(category)
    with _lock:
        _cache[category] = {"ts": time.time(), "items": items}
    return items


def _pub_date(ms: int | None) -> str:
    if not ms:
        return ""
    return time.strftime("%a, %d %b %Y %H:%M:%S +0000", time.gmtime(ms / 1000))


def build_rss(items: list[dict], label: str, self_url: str) -> str:
    rows = []
    for it in items:
        desc = f"<p>{escape(it['content'])}</p>"
        if it["img"]:
            desc += f'<img src="{escape(it["img"])}" />'
        guid = escape(it["hash"] or it["link"])
        rows.append(
            f"""    <item>
      <title>{escape(it['title'])}</title>
      <link>{escape(it['link'])}</link>
      <guid isPermaLink="false">{guid}</guid>
      <description>{desc}</description>
      <pubDate>{_pub_date(it['created'])}</pubDate>
    </item>"""
        )
    built = time.strftime("%a, %d %b %Y %H:%M:%S +0000", time.gmtime())
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0">\n  <channel>\n'
        f"    <title>Inshorts — {escape(label)}</title>\n"
        f"    <link>https://inshorts.com</link>\n"
        f"    <description>60-word news summaries from Inshorts, served as RSS</description>\n"
        f"    <atom:link href=\"{escape(self_url)}\" rel=\"self\" type=\"application/rss+xml\" />\n"
        f"    <lastBuildDate>{built}</lastBuildDate>\n"
        f"{chr(10).join(rows)}\n  </channel>\n</rss>\n"
    )


def make_handler(base_url: str):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/health":
                return self._send(b'{"ok":true}', "application/json")

            if path in ("/", "/index.html"):
                links = "<br>".join(
                    f'<a href="/{slug}.xml">/{slug}.xml</a> — {label}'
                    for slug, label in FEEDS.values()
                )
                page = (
                    "<h2>inshorts-rss</h2>"
                    f"<p>Self-hosted RSS feeds for <a href='https://inshorts.com'>Inshorts</a>.</p>"
                    f"<p>{links}</p>"
                    f"<p style='color:#888'>Base URL: {escape(base_url)}</p>"
                )
                return self._send(page.encode(), "text/html; charset=utf-8")

            if path.endswith(".xml"):
                slug = path.strip("/").removesuffix(".xml")
                match = {slug: (cat, label) for cat, (slug, label) in FEEDS.items()}.get(slug)
                if match:
                    cat, label = match
                    try:
                        items = get_items(cat)
                        xml = build_rss(items, label, f"{base_url}/{slug}.xml")
                        return self._send(xml.encode(), "application/rss+xml; charset=utf-8")
                    except Exception as e:
                        return self._send(f"upstream error: {e}".encode(), "text/plain", 502)

            self._send(b"Not found", "text/plain", 404)

        def _send(self, body, ctype, code=200):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format, *args):  # noqa: A002 — stdlib signature
            pass

    return Handler


def warm_cache():
    for cat in FEEDS:
        try:
            get_items(cat)
            print(f"[cache] warmed {cat}")
        except Exception as e:
            print(f"[warn] failed to warm {cat}: {e}", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser(description="inshorts-rss: RSS feeds for Inshorts")
    ap.add_argument("--port", type=int, default=int(os.environ.get("PORT", 9124)))
    ap.add_argument("--base-url", default=os.environ.get("BASE_URL", "http://localhost:9124"),
                    help="public base URL (for self-links), e.g. https://inshorts.example.com")
    args = ap.parse_args()

    warm_cache()
    print(f"inshorts-rss listening on :{args.port} (base: {args.base_url})")
    ThreadingHTTPServer(("0.0.0.0", args.port), make_handler(args.base_url.rstrip("/"))).serve_forever()


if __name__ == "__main__":
    main()
