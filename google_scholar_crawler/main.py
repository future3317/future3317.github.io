import json
import os
import signal
from datetime import datetime

GOOGLE_SCHOLAR_ID = os.environ['GOOGLE_SCHOLAR_ID']
SERPAPI_KEY = os.environ.get('SERPAPI_KEY')


def _timeout_handler(signum, frame):
    raise TimeoutError("scholar request timed out")


signal.signal(signal.SIGALRM, _timeout_handler)
signal.alarm(420)  # fail fast if the upstream API hangs


def fetch_with_serpapi():
    import requests
    resp = requests.get(
        "https://serpapi.com/search.json",
        params={
            "engine": "google_scholar_author",
            "author_id": GOOGLE_SCHOLAR_ID,
            "api_key": SERPAPI_KEY,
            "hl": "en",
            "num": 100,
        },
        timeout=60,
    )
    resp.raise_for_status()
    data = resp.json()
    if "error" in data:
        raise RuntimeError(f"SerpAPI error: {data['error']}")
    publications = {}
    for art in data.get("articles", []):
        pub_id = art.get("citation_id") or f"{GOOGLE_SCHOLAR_ID}:{art.get('title', '')}"
        publications[pub_id] = {"num_citations": art.get("cited_by", {}).get("value", 0)}
    return {
        "name": data["author"]["name"],
        "citedby": data["cited_by"]["table"][0]["citations"]["all"],
        "publications": publications,
    }


def fetch_with_scholarly():
    from scholarly import scholarly
    author = scholarly.search_author_id(GOOGLE_SCHOLAR_ID)
    scholarly.fill(author, sections=['basics', 'indices', 'counts', 'publications'])
    return {
        "name": author['name'],
        "citedby": author['citedby'],
        "publications": {v['author_pub_id']: v for v in author['publications']},
    }


author = None
if SERPAPI_KEY:
    try:
        author = fetch_with_serpapi()
        print("Fetched via SerpAPI")
    except Exception as e:
        print(f"SerpAPI failed ({e}), falling back to scholarly")
if author is None:
    author = fetch_with_scholarly()
    print("Fetched via scholarly")

author['updated'] = str(datetime.now())
print(json.dumps(author, indent=2)[:2000])
os.makedirs('results', exist_ok=True)
with open('results/gs_data.json', 'w') as outfile:
    json.dump(author, outfile, ensure_ascii=False)

shieldio_data = {
    "schemaVersion": 1,
    "label": "citations",
    "message": f"{author['citedby']}",
}
with open('results/gs_data_shieldsio.json', 'w') as outfile:
    json.dump(shieldio_data, outfile, ensure_ascii=False)
