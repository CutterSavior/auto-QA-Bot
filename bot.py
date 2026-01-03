# -*- coding: utf-8 -*-
import os, re, jieba, configparser
from telegram import Update
from telegram.ext import Application, MessageHandler, filters, ContextTypes

# ---------- 0. 讀檔 ----------
cfg  = configparser.ConfigParser()
cfg.read('phrases.ini', encoding='utf-8')
key2sentences = {}          # 主鍵 -> [句子, ...]
sent2key      = {}          # 句子 -> 主鍵
for sec in cfg.sections():
    for k, v in cfg[sec].items():
        key = sec.upper()          # RE01, WI03 ...
        key2sentences.setdefault(key, []).append(v)
        sent2key[v] = key

# 自訂詞典讓 jieba 認得「上分」「提領」
jieba.add_word('上分', freq=1e6)
jieba.add_word('提領', freq=1e6)
jieba.add_word('充值', freq=1e6)
jieba.add_word('出款', freq=1e6)

# ---------- 1. 口語正規化 ----------
INTENT_MAP = {
    'RE98': ['上分','充值','储值','我要充','帮我充','来充'],
    'WI98': ['提款','提领','出款','下分','我要提','帮我提'],
    'OT99': ['有人','客服','在吗','在嘛','嗨','hi','hello']
}
def get_intent(text:str):
    t = text.lower()
    for intent, kw_lst in INTENT_MAP.items():
        if any(k in t for k in kw_lst):
            return intent
    return None

# ---------- 2. 關鍵字覆蓋率 ----------
def kw_set(s):
    return set(jieba.lcut(s, cut_all=False))
query_cache = {}
def similarity(a:str, b:str):
    # Jaccard
    if a not in query_cache: query_cache[a] = kw_set(a)
    if b not in query_cache: query_cache[b] = kw_set(b)
    sa, sb = query_cache[a], query_cache[b]
    return len(sa & sb) / len(sa | sb + {' '} )   # 防止除 0

# ---------- 3. 主查詢 ----------
def search_reply(user_raw:str, top_k=5):
    intent = get_intent(user_raw)
    candidates = []
    if intent and intent in key2sentences:
        candidates = [(s, 1.0) for s in key2sentences[intent]]
    else:
        # 全文檢索
        for sent in sent2key:
            candidates.append( (sent, similarity(user_raw, sent)) )
    candidates = sorted(set(candidates), key=lambda x:x[1], reverse=True)
    # 過濾低分 & 回傳
    results = [f"{idx+1}️⃣ {sent}  （{score:.2f}）" for idx, (sent, score) in enumerate(candidates[:top_k]) if score > 0.45]
    return '\n'.join(results) if results else "未找到合適回覆，請換個關鍵字試試～"

# ---------- 4. TG  handler ----------
async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_text = update.message.text
    reply = search_reply(user_text)
    await update.message.reply_text(reply)

# ---------- 5. 啟動 ----------
app = Application.builder().token(os.getenv("TG_TOKEN")).build()
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle))
if __name__ == '__main__':
    app.run_polling()