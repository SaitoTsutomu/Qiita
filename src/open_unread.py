"""Qiitaの未読通知のアドベントカレンダー記事を一括で開き、通知を既読にする(macOS + Brave専用)

使い方: python3 src/open_unread.py [--dry-run]

Qiitaの通知の未読は「最後に通知を見た時刻(notificationLastSeen)より新しい通知」で、
記事を開いても減らない。ベルを開いたときと同じ MarkNotificationsAsRead を呼ぶと0件になる。
公開APIには通知がないため、ログイン済みのBraveでQiitaのGraphQL(非公開)を呼ぶ。
前提: Braveの「表示 > 開発 / 管理 > Apple Events からの JavaScript を許可」がオン。
"""

import json
import subprocess
import sys
import time

NOTIFICATIONS_URL = "https://qiita.com/notifications"

# 新しいタブでQiitaを開き、JavaScriptを実行して結果を返し、タブを閉じる
APPLESCRIPT = """
on run argv
    tell application "Brave Browser"
        if (count of windows) = 0 then make new window
        set t to make new tab at end of tabs of front window with properties {URL:(item 1 of argv)}
        repeat while loading of t
            delay 0.2
        end repeat
        set r to execute t javascript (item 2 of argv)
        close t
        return r
    end tell
end run
"""

# ページ内で同期XHRでGraphQLを呼ぶ(execute javascript は Promise を待てないため)
GQL_JS = """
const gql = (query, variables) => {
  const x = new XMLHttpRequest();
  x.open("POST", "/graphql", false);
  x.setRequestHeader("content-type", "application/json");
  const token = document.querySelector("meta[name=csrf-token]");
  if (token) x.setRequestHeader("x-csrf-token", token.content);
  x.send(JSON.stringify({query, variables}));
  const res = JSON.parse(x.responseText);
  if (res.errors || !res.data || !res.data.viewer) throw new Error(x.status + " " + x.responseText.slice(0, 300));
  return res.data.viewer;
};
"""

FETCH_JS = (
    GQL_JS
    + """
(() => {
  try {
    const query = `query GetViewerNotifications($page: Int!, $per: Int!) {
      viewer { notificationLastSeen notifications(page: $page, per: $per) {
        items { createdAt title type url } pageData { isLastPage } } } }`;
    const unread = [];
    for (let page = 1; page <= 20; page++) {
      const v = gql(query, {page, per: 50});
      const items = v.notifications.items;
      const fresh = items.filter(n => n.createdAt > v.notificationLastSeen);
      unread.push(...fresh);
      if (fresh.length < items.length || v.notifications.pageData.isLastPage) break;
    }
    return JSON.stringify({unread});
  } catch (e) {
    return JSON.stringify({error: String(e)});
  }
})()
"""
)

MARK_JS = (
    GQL_JS
    + """
(() => {
  try {
    const query = `mutation MarkNotificationsAsRead($input: MarkNotificationsAsReadInput!) {
      markNotificationsAsRead(input: $input) { viewer { notificationLastSeen } } }`;
    return JSON.stringify(gql(query, {input: {}}));
  } catch (e) {
    return JSON.stringify({error: String(e)});
  }
})()
"""
)


def run_js(js):
    res = subprocess.run(
        ["osascript", "-", NOTIFICATIONS_URL, js], input=APPLESCRIPT, capture_output=True, text=True, check=False
    )
    if res.returncode != 0:
        sys.exit(f"osascript error: {res.stderr.strip()}")
    data = json.loads(res.stdout)
    if "error" in data:
        sys.exit(f"Qiita error (Braveでログインしているか確認): {data['error']}")
    return data


def main():
    dry_run = "--dry-run" in sys.argv[1:]
    unread = sorted(run_js(FETCH_JS)["unread"], key=lambda n: n["createdAt"])
    articles = [n for n in unread if n["type"] == "AdventCalendarItemNotification"]
    others = [n for n in unread if n["type"] != "AdventCalendarItemNotification"]
    urls = list(dict.fromkeys(n["url"] for n in articles))  # 同じ記事は1回だけ開く
    for n in articles:
        print(f"{n['title']}\n    {n['url']}")
    for n in others:
        print(f"[{n['type']}] {n['title']}")
    print(f"未読: {len(unread)}件 (アドベントカレンダー記事 {len(urls)}件、その他 {len(others)}件)")
    if dry_run or not unread:
        return
    # その他の通知(いいね・コメントなど)も既読になるので、通知一覧を開いて見落とさないようにする
    for url in urls + ([NOTIFICATIONS_URL] if others else []):
        subprocess.run(["open", url], check=True)
        time.sleep(0.2)  # タブの順番を保つため
    run_js(MARK_JS)
    print("既読にしました")


if __name__ == "__main__":
    main()
