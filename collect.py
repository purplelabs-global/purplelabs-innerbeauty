"""매일 아침 5개국 이너뷰티 기사를 수집 → 썸네일 추출 → 한국어 번역/요약 → docs/data/*.json 저장"""
import os, json, datetime, re, requests, feedparser
from urllib.parse import quote
from bs4 import BeautifulSoup
from googlenewsdecoder import gnewsdecoder
import anthropic

KST = datetime.timezone(datetime.timedelta(hours=9))
TODAY = datetime.datetime.now(KST).strftime("%Y-%m-%d")
PER_COUNTRY = 12
UA = {"User-Agent": "Mozilla/5.0 (compatible; InnerBeautyRadar/1.0)"}

# 국가: (이름, 검색어, hl, gl, ceid)
FEEDS = {
    "KR": ("한국", "이너뷰티 OR 뷰티푸드 OR 먹는 화장품", "ko", "KR", "KR:ko"),
    "CN": ("중국", "内服美容 OR 口服美容 OR 胶原蛋白", "zh-CN", "CN", "CN:zh-Hans"),
    "TW": ("대만", "口服美容 OR 內在美 OR 膠原蛋白", "zh-TW", "TW", "TW:zh-Hant"),
    "JP": ("일본", "インナービューティー OR 美容サプリ", "ja", "JP", "JP:ja"),
    "US": ("미국", "inner beauty OR beauty supplements OR collagen supplement", "en-US", "US", "US:en"),
}

def og_meta(url):
    try:
        r = requests.get(url, headers=UA, timeout=10)
        s = BeautifulSoup(r.text, "html.parser")
        g = lambda p: (s.find("meta", property=p) or {}).get("content", "")
        return g("og:image"), g("og:description"), r.url
    except Exception:
        return "", "", url

def collect():
    items = []
    for code, (name, q, hl, gl, ceid) in FEEDS.items():
        url = f"https://news.google.com/rss/search?q={quote(q + ' when:1d')}&hl={hl}&gl={gl}&ceid={ceid}"
        for e in feedparser.parse(url).entries[:PER_COUNTRY]:
            link = e.link
            try:
                d = gnewsdecoder(e.link, interval=1)
                if d.get("status"): link = d["decoded_url"]
            except Exception:
                pass
            img, desc, final = og_meta(link)
            items.append({
                "id": f"{code}{len(items)}", "country": code, "country_name": name,
                "title_orig": re.sub(r"\s+-\s+[^-]+$", "", e.title),
                "source": getattr(e, "source", {}).get("title", ""),
                "url": final, "thumb": img, "desc": desc[:300],
                "published": getattr(e, "published", ""),
            })
    return items

def translate_and_summarize(items):
    client = anthropic.Anthropic()
    src = [{k: i[k] for k in ("id", "country_name", "title_orig", "source", "desc")} for i in items]
    prompt = f"""아래는 오늘({TODAY}) 한국·중국·대만·일본·미국에서 수집한 이너뷰티 관련 기사 목록이다.
JSON만 출력해라(설명·코드펜스 금지). 형식:
{{"items":[{{"id":"","title_ko":"자연스러운 한국어 제목","summary_ko":"한 문장 요약"}}],
"top3":["오늘 꼭 알아야 할 핵심 1","핵심 2","핵심 3"],
"overview":"오늘 5개국 동향 전체 요약 3~4문장"}}
- 모든 기사에 대해 items를 빠짐없이 작성, 제목은 반드시 한국어.
- top3는 각각 한 줄(60자 이내), 국가 간 비교나 시사점 중심.
- 이너뷰티와 무관한 기사는 summary_ko를 "[무관]"으로 표시.
기사: {json.dumps(src, ensure_ascii=False)}"""
    msg = client.messages.create(model="claude-haiku-5-5", max_tokens=8000,
                                 messages=[{"role": "user", "content": prompt}])
    return json.loads(re.sub(r"^```json|```$", "", msg.content[0].text.strip()).strip())

def main():
    items = collect()
    ai = translate_and_summarize(items)
    by_id = {x["id"]: x for x in ai["items"]}
    out = []
    for i in items:
        t = by_id.get(i["id"], {})
        if t.get("summary_ko") == "[무관]": continue
        i["title_ko"] = t.get("title_ko", i["title_orig"]); i["summary_ko"] = t.get("summary_ko", "")
        i.pop("desc"); out.append(i)
    data = {"date": TODAY, "top3": ai["top3"], "overview": ai["overview"], "items": out}
    os.makedirs("docs/data", exist_ok=True)
    for f in (f"docs/data/{TODAY}.json", "docs/data/latest.json"):
        json.dump(data, open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    dates = sorted({f[:-5] for f in os.listdir("docs/data") if re.match(r"\d{4}-", f)}, reverse=True)
    json.dump(dates, open("docs/data/dates.json", "w"))

if __name__ == "__main__":
    main()
