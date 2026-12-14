
import json
import html
import re
from pathlib import Path
from urllib.parse import quote
from datetime import datetime

ROOT = Path(__file__).resolve().parent
DOMAIN = "https://fazsuriashi.moe"
REPO_RAW = "https://raw.githubusercontent.com/faz1458/faz1458/HEAD/"

CATEGORY_NAMES = {
    "typing": "タイピング",
    "music": "音楽",
    "game": "ゲーム",
    "3dcg": "3DCG",
    "bunsyou": "文章",
    "mariokart": "マリオカート",
    "mahjong": "麻雀",
    "shogi": "将棋",
    "baseball": "野球",
    "misc": "その他",
    "links": "リンク"
}


def encoded_path(path):
    return "/".join(quote(part, safe="") for part in path.split("/"))


def raw_url(path):
    return REPO_RAW + encoded_path(path)


def article_url(folder, filename):
    stem = Path(filename).stem
    path = f"articles/{folder}/{stem}.html"
    return DOMAIN + "/" + encoded_path(path)


def read_article(folder, filename):
    path = ROOT / "雑記" / folder / filename

    if not path.is_file():
        raise FileNotFoundError(f"記事が見つかりません: {path}")

    return path.read_text(encoding="utf-8-sig")


def make_instrument_player(title):
    base = ROOT / "雑記" / "音源" / title
    list_file = base / "list.txt"

    if not list_file.is_file():
        return html.escape(f"（音源一覧なし：{title}）")

    files = [
        line.strip()
        for line in list_file.read_text(
            encoding="utf-8-sig"
        ).splitlines()
        if line.strip()
        and not line.strip().startswith("#")
        and line.strip().lower().endswith(".mp3")
    ]

    if not files:
        return "<p>音源が登録されていません。</p>"

    result = [
        '<div style="margin:12px 0;">',
        f"<h3>{html.escape(title)}</h3>"
    ]

    for filename in files:
        url = raw_url(
            f"雑記/音源/{title}/{filename}"
        )

        result.append(
            f'<p>{html.escape(Path(filename).stem)}</p>'
            f'<audio controls preload="none" '
            f'style="max-width:100%;">'
            f'<source src="{url}" type="audio/mpeg">'
            f'</audio>'
        )

    result.append("</div>")
    return "\n".join(result)


def format_body(text, article_urls, instrument_titles):
    # HTMLとして解釈されないように最初にエスケープ
    body = html.escape(text)

    # 他の記事へのリンク
    pattern = re.compile(
        r'\[\[article:([^/\]]+)/([^|\]]+)\|([^\]]+)\]\]'
    )

    def article_link(match):
        folder, filename, label = match.groups()
        key = (folder, filename)

        if key not in article_urls:
            return html.escape(label)

        return (
            f'<a href="{article_urls[key]}">'
            f'{html.escape(label)}</a>'
        )

    body = pattern.sub(article_link, body)

    # 太字
    body = re.sub(
        r'\*\*(.+?)\*\*',
        r'<strong>\1</strong>',
        body,
        flags=re.DOTALL
    )

    # 音源
    def audio_tag(match):
        filename = match.group(1).strip()

        if filename.lower().startswith("music/"):
            path = filename
        else:
            path = "雑記/音源/" + filename

        url = raw_url(path)
        ext = Path(filename).suffix.lower()
        mime = "audio/wav" if ext == ".wav" else "audio/mpeg"

        return (
            f'<audio controls preload="none" '
            f'style="max-width:100%;">'
            f'<source src="{url}" type="{mime}">'
            f'</audio>'
        )

    body = re.sub(
        r'\[\[audio:([^\]]+\.(?:mp3|wav))\]\]',
        audio_tag,
        body,
        flags=re.IGNORECASE
    )

    # 画像
    def image_tag(match):
        filename = match.group(1).strip()
        url = raw_url("雑記/画像/" + filename)

        return (
            f'<img src="{url}" '
            f'alt="{html.escape(filename, quote=True)}" '
            f'loading="lazy" '
            f'style="max-width:100%;height:auto;">'
        )

    body = re.sub(
        r'\[\[image:([^\]\r\n]+\.(?:jpg|jpeg|png|gif|webp))\]\]',
        image_tag,
        body,
        flags=re.IGNORECASE
    )

    # 楽器別音源
    def instrument_tag(match):
        title = match.group(1)

        if title not in instrument_titles:
            return match.group(0)

        return make_instrument_player(title)

    body = re.sub(
        r'\[\[([^\]]+)\]\]',
        instrument_tag,
        body
    )

    # URLをリンク・動画にする
    def url_tag(match):
        url = match.group(0)

        punctuation = ""
        while url and url[-1] in "。、．，）)】」』":
            punctuation = url[-1] + punctuation
            url = url[:-1]

        youtube = re.match(
            r'https?://(?:www\.)?youtube\.com/watch\?v=([a-zA-Z0-9_-]{11})',
            url
        )

        if youtube:
            return (
                '<div style="max-width:800px;margin:15px 0;">'
                f'<iframe src="https://www.youtube.com/embed/{youtube.group(1)}" '
                'style="width:100%;aspect-ratio:16/9;border:0;" '
                'allowfullscreen></iframe></div>' + punctuation
            )

        nico = re.match(
            r'https?://(?:www\.)?nicovideo\.jp/watch/([a-zA-Z0-9_-]+)',
            url
        )

        if nico:
            return (
                '<div style="max-width:800px;margin:15px 0;">'
                f'<iframe src="https://embed.nicovideo.jp/watch/{nico.group(1)}" '
                'style="width:100%;aspect-ratio:16/9;border:0;" '
                'allowfullscreen></iframe></div>' + punctuation
            )

        return (
            f'<a href="{url}" target="_blank" '
            f'rel="noopener noreferrer">{url}</a>{punctuation}'
        )

    body = re.sub(
        r'https?://[^\s<]+',
        url_tag,
        body
    )

    # 改行を維持
    return body


def make_page(folder, filename, date, body, article_urls, instrument_titles):
    title = Path(filename).stem
    category = CATEGORY_NAMES.get(folder, folder)

    description = " ".join(body.split())[:160]
    if not description:
        description = title + " - fazのホームページ"

    url = article_url(folder, filename)

    formatted = format_body(
        body, article_urls, instrument_titles
    )

    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">

<title>{html.escape(title)} | fazのホームページ</title>
<meta name="description" content="{html.escape(description, quote=True)}">
<meta name="robots" content="index,follow">
<link rel="canonical" href="{url}">

<style>
body {{
    font-family: sans-serif;
    max-width: 800px;
    margin: 40px auto;
    padding: 0 20px;
    line-height: 1.8;
    color: #333;
    background: white;
}}
h1 {{
    border-bottom: 2px solid #ddd;
    padding-bottom: 10px;
}}
a {{ color: #0066cc; }}
img {{ display: block; }}
audio {{ width: 300px; max-width: 100%; }}
.article-body {{
    white-space: pre-wrap;
    overflow-wrap: break-word;
}}
</style>
</head>

<body>
<p><a href="/">fazのホームページ</a></p>

<h1>{html.escape(title)}</h1>

<p>({html.escape(date or "日付不明")}・{html.escape(category)})</p>

<hr>

<main class="article-body">
{formatted}
</main>

<hr>

<p><a href="/#{html.escape(folder)}">ジャンルのページに戻る</a></p>
<p><a href="/">トップページに戻る</a></p>

</body>
</html>
"""


def main():
    json_path = ROOT / "雑記" / "articles.json"
    articles = json.loads(
        json_path.read_text(encoding="utf-8-sig")
    )

    # 記事URLを先に全件作る
    article_urls = {}

    for folder, entries in articles.items():
        for article in entries:
            filename = article["file"]

            if Path(filename).name != filename:
                raise ValueError(
                    f"不正なファイル名: {filename}"
                )

            key = (folder, filename)

            if key in article_urls:
                raise ValueError(f"記事が重複しています: {key}")

            article_urls[key] = article_url(
                folder, filename
            )

    # 楽器別音源の一覧
    instrument_titles = set()
    instrument_list = ROOT / "雑記" / "音源" / "楽器別曲一覧.txt"

    if instrument_list.is_file():
        instrument_titles = {
            line.strip()
            for line in instrument_list.read_text(
                encoding="utf-8-sig"
            ).splitlines()
            if line.strip() and not line.strip().startswith("#")
        }

    output = ROOT / "articles"

    # 以前の記事ページを削除してから再生成
    if output.exists():
        import shutil
        shutil.rmtree(output)

    output.mkdir(parents=True)

    sitemap_urls = [DOMAIN + "/"]
    index_rows = []

    for folder, entries in articles.items():
        category_dir = output / folder
        category_dir.mkdir(parents=True, exist_ok=True)

        for article in entries:
            filename = article["file"]
            date = article.get("date", "")
            title = Path(filename).stem

            body = read_article(folder, filename)

            page = category_dir / (title + ".html")

            page.write_text(
                make_page(
                    folder,
                    filename,
                    date,
                    body,
                    article_urls,
                    instrument_titles
                ),
                encoding="utf-8"
            )

            url = article_urls[(folder, filename)]
            sitemap_urls.append(url)

            index_rows.append(
                f'<li>{html.escape(date)} '
                f'[{html.escape(CATEGORY_NAMES.get(folder, folder))}] '
                f'<a href="/articles/{encoded_path(folder)}/'
                f'{quote(title + ".html", safe="")}">'
                f'{html.escape(title)}</a></li>'
            )

    # 記事一覧ページ
    index_page = f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>雑記一覧 | fazのホームページ</title>
<meta name="robots" content="index,follow">
<link rel="canonical" href="{DOMAIN}/articles/">
</head>
<body style="font-family:sans-serif;max-width:800px;margin:40px auto;padding:0 20px;line-height:1.8;">
<h1>雑記一覧</h1>
<ul>
{chr(10).join(index_rows)}
</ul>
<p><a href="/">トップページに戻る</a></p>
</body>
</html>"""

    (output / "index.html").write_text(
        index_page, encoding="utf-8"
    )

    sitemap_urls.append(DOMAIN + "/articles/")

    # サイトマップ
    xml_entries = []

    for url in sitemap_urls:
        xml_entries.append(
            f"<url><loc>{html.escape(url)}</loc></url>"
        )

    sitemap = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(xml_entries)
        + "\n</urlset>"
    )

    (ROOT / "sitemap.xml").write_text(
        sitemap, encoding="utf-8"
    )

    print(
        f"完了：{len(article_urls)}件の記事ページを生成しました。"
    )


if __name__ == "__main__":
    main()
