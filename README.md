# Qiitaの記事

## Qiitaの投稿記事の取得

- [取得した記事](items.md)

## 取得方法

```sh
uv run --with requests src/downloads_all_items.py
```

## 未読通知のアドベントカレンダー記事を一括で開く(macOS + Brave)

Qiitaの通知(ベル)の未読のうち、アドベントカレンダーの記事を一括で開き、通知を既読にする。
Braveでログイン済みで、「表示 > 開発 / 管理 > Apple Events からの JavaScript を許可」がオンであること。

```sh
python3 src/open_unread.py            # 開いて既読にする
python3 src/open_unread.py --dry-run  # 一覧表示だけ
```
