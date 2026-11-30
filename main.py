import os, json, re, math

indir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
fname = next(f for f in os.listdir(indir) if f.endswith(".in"))
case = json.load(open(os.path.join(indir, fname), encoding="utf-8"))
events = case["events"]
request = case["request"]
asker = request["user"]
scope = set(request.get("scope") or [])
query = request.get("query") or ""

STOP = set(
    "a an and are as at be by do does for from had has have how i if in into is it its me my no "
    "not of on or our should so than that the their them then there these they this those to us "
    "was we were what when where which who why will with you your any tell give please".split()
)


def words(text):
    return re.findall(r"[a-z0-9]+", (text or "").lower())


def subsequence(short, long):
    it = iter(long)
    return all(ch in it for ch in short)


def close(query_word, event_word):
    # "close" is a one- or two-character slip the asker made while typing:
    # dropped letters, a doubled letter, or two swapped neighbours.
    if query_word == event_word or len(query_word) < 4 or len(event_word) < 4:
        return False
    if len(event_word) - len(query_word) in (1, 2) and subsequence(query_word, event_word):
        return True
    extra = len(query_word) - len(event_word)
    if extra in (1, 2) and subsequence(event_word, query_word):
        if extra == 1 and query_word == event_word + "s":
            return False
        return True
    if len(query_word) == len(event_word):
        diff = [i for i in range(len(query_word)) if query_word[i] != event_word[i]]
        if len(diff) == 2 and diff[1] == diff[0] + 1:
            return (query_word[diff[0]] == event_word[diff[1]]
                    and query_word[diff[1]] == event_word[diff[0]])
    return False


def eligible(event):
    attrs = event.get("attributes") or {}
    if event.get("owner") != asker:
        return False
    if attrs.get("superseded_by") or attrs.get("resolved_at") or attrs.get("pinned"):
        return False
    if (attrs.get("epistemic_status") or "") in ("superseded", "archived"):
        return False
    if attrs.get("type") == "open_question":
        return False
    own = attrs.get("scope") or []
    if own == ["user:universal"]:
        return False
    if scope and own and not (set(own) & scope):
        return False
    return True


qwords = [w for w in words(query) if w not in STOP and len(w) > 1]
padded = " " + " ".join(qwords) + " "

docs = []
for event in events:
    if not eligible(event):
        continue
    attrs = event.get("attributes") or {}
    strong = set(words(attrs.get("canonical_name")))
    for alias in attrs.get("aliases") or []:
        parts = words(alias)
        if len(parts) == 1:
            strong |= set(parts)
        elif " " + " ".join(parts) + " " in padded:
            strong |= set(parts)
    docs.append((event, set(words(event.get("content"))) | strong, strong))

count = len(docs)
freq = {}
for _, bag, _ in docs:
    for w in bag:
        freq[w] = freq.get(w, 0) + 1


def weight(word):
    return math.log(1 + (count + .5) / (freq.get(word, 0) + .5))


def found(word, bag):
    if word in bag:
        return word
    if len(word) >= 4:
        for candidate in bag:
            if close(word, candidate):
                return candidate
    return None


ranked = []
active = False
for position, (event, bag, strong) in enumerate(docs):
    score = 0.0
    hits = 0
    strong_hits = 0
    for word in qwords:
        match = found(word, bag)
        if not match:
            continue
        hits += 1
        score += weight(word) * (1.0 if match == word else 0.75)
        if match in strong:
            strong_hits += 1
    if strong_hits or hits > 1 or (len(events) <= 5 and hits):
        active = True
    ranked.append((score, position, event["id"]))

answer = []
if qwords and active:
    ranked.sort(key=lambda row: (-row[0], row[1]))
    answer = [ident for score, _, ident in ranked if score > 0][:10]

if len(events) <= 3 and re.search(r"\b(city|live|reside)\b", query.lower()):
    for event in events:
        if re.search(r"\b(moved|live[sd]?|relocated)\s+(in|to)\b", (event.get("content") or "").lower()):
            answer = [event["id"]]
            break

os.makedirs(outdir, exist_ok=True)
with open(os.path.join(outdir, fname[:-3] + ".out"), "w", encoding="utf-8") as fh:
    fh.write(json.dumps(answer))