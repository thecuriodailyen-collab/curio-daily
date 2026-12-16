"""Collects public performance numbers for every published Short and saves them in stats.json.

Runs at the end of each daily job. Needs the YT_API_KEY secret (a plain YouTube Data API key);
Facebook/Instagram numbers use the existing page token and are skipped if Meta refuses them.
The weekly review reads stats.json to see which topics, hooks and formats work.
"""
import datetime, json, os
from pathlib import Path

import requests

ROOT = Path(__file__).parent
STATE = ROOT / "posted.json"
OUT = ROOT / "stats.json"


def youtube(ids, key):
    res = {}
    for i in range(0, len(ids), 50):
        r = requests.get("https://www.googleapis.com/youtube/v3/videos", timeout=30, params={
            "part": "statistics,contentDetails", "id": ",".join(ids[i:i + 50]), "key": key})
        r.raise_for_status()
        for it in r.json().get("items", []):
            s = it.get("statistics", {})
            res[it["id"]] = {"views": int(s.get("viewCount", 0)), "likes": int(s.get("likeCount", 0)),
                             "comments": int(s.get("commentCount", 0)),
                             "duration": it.get("contentDetails", {}).get("duration")}
    return res


def instagram(media_id, token, v):
    r = requests.get(f"https://graph.facebook.com/{v}/{media_id}/insights", timeout=30, params={
        "metric": "views,reach,likes,comments,shares,saved", "access_token": token})
    if not r.ok:
        return None
    return {m["name"]: (m.get("values") or [{}])[0].get("value") for m in r.json().get("data", [])}


def main():
    posted = json.loads(STATE.read_text()) if STATE.exists() else []
    cfg = json.loads((ROOT / "config.json").read_text())
    today = datetime.date.today().isoformat()
    data = json.loads(OUT.read_text()) if OUT.exists() else {"videos": {}}
    yt = {}
    key = os.environ.get("YT_API_KEY")
    if key:
        try:
            yt = youtube([p["youtube_id"] for p in posted if p.get("youtube_id")], key)
        except Exception as e:
            print(f"YouTube stats failed: {e}")
    else:
        print("YT_API_KEY not set: YouTube stats skipped")
    token = os.environ.get("FB_PAGE_TOKEN")
    for p in posted:
        vid = str(p["id"]) + "_" + p["date"]
        row = data["videos"].setdefault(vid, {"id": p["id"], "title": p["title"], "category": p["category"],
                                              "date": p["date"], "hook": p.get("hook"), "trend": p.get("trend"),
                                              "history": {}})
        snap = {}
        if p.get("youtube_id") in yt:
            snap["yt"] = yt[p["youtube_id"]]
        if token and p.get("instagram_id"):
            ig = instagram(p["instagram_id"], token, cfg.get("graph_api_version", "v24.0"))
            if ig:
                snap["ig"] = ig
        if snap:
            row["history"][today] = snap
    data["updated"] = today
    OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False))
    print(f"Stats saved for {len(posted)} videos")


if __name__ == "__main__":
    main()
