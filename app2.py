import math
import streamlit as st

st.set_page_config(page_title="麻雀点数計算アプリ（自前ロジック版）", layout="wide")
st.title("🀄 麻雀点数計算（タップ入力・自前ロジック版）")

# 牌の定義（表示ラベル, カテゴリ, 数値, 34種インデックス0〜33）
TILES_DEF = (
    [(f"{i}萬", "man", str(i), i - 1) for i in range(1, 10)] +
    [(f"{i}筒", "pin", str(i), 9 + i - 1) for i in range(1, 10)] +
    [(f"{i}索", "sou", str(i), 18 + i - 1) for i in range(1, 10)] +
    [("東", "honors", "1", 27), ("南", "honors", "2", 28), ("西", "honors", "3", 29), ("北", "honors", "4", 30),
     ("白", "honors", "5", 31), ("發", "honors", "6", 32), ("中", "honors", "7", 33)]
)

WIND_IDX = {"東": 27, "南": 28, "西": 29, "北": 30}
YAOCHU = {0, 8, 9, 17, 18, 26, 27, 28, 29, 30, 31, 32, 33}
SANGEN = {31, 32, 33}

# ==========================================
# 点数計算エンジン（ベタ書き自前ロジック）
# ==========================================
def get_dora_tile(ind):
    if ind < 27:
        return (ind // 9) * 9 + (ind + 1) % 9
    elif ind < 31:
        return 27 + (ind - 27 + 1) % 4
    else:
        return 31 + (ind - 31 + 1) % 3

def decompose_hand(counts34):
    results = []

    def find_melds(c, current_melds):
        first = next((i for i, v in enumerate(c) if v > 0), -1)
        if first == -1:
            results.append(list(current_melds))
            return

        if c[first] >= 3:
            c[first] -= 3
            current_melds.append(("anko", first))
            find_melds(c, current_melds)
            current_melds.pop()
            c[first] += 3

        if first < 27 and (first % 9) <= 6:
            if c[first + 1] > 0 and c[first + 2] > 0:
                c[first] -= 1
                c[first + 1] -= 1
                c[first + 2] -= 1
                current_melds.append(("shuntsu", first))
                find_melds(c, current_melds)
                current_melds.pop()
                c[first] += 1
                c[first + 1] += 1
                c[first + 2] += 1

    all_patterns = []
    for i in range(34):
        if counts34[i] >= 2:
            counts34[i] -= 2
            results = []
            find_melds(counts34, [])
            for melds in results:
                all_patterns.append((i, melds))
            counts34[i] += 2
    return all_patterns

def calc_fu(head, hand_melds, open_melds, win_tile, is_tsumo, is_menzen, round_wind, player_wind, is_pinfu):
    if is_pinfu:
        return 20 if is_tsumo else 30

    fu = 20
    if is_menzen and not is_tsumo:
        fu += 10
    elif is_tsumo:
        fu += 2

    if head in SANGEN:
        fu += 2
    if head == round_wind:
        fu += 2
    if head == player_wind:
        fu += 2

    ron_koutsu_checked = False
    for m_type, idx in hand_melds:
        if m_type == "anko":
            is_ron_open = (not is_tsumo and idx == win_tile and not ron_koutsu_checked)
            if is_ron_open:
                ron_koutsu_checked = True
                base = 2
            else:
                base = 4
            fu += base * 2 if idx in YAOCHU else base

    for m_type, idx in open_melds:
        if m_type == "pon":
            fu += 4 if idx in YAOCHU else 2
        elif m_type == "minkan":
            fu += 16 if idx in YAOCHU else 8
        elif m_type == "ankan":
            fu += 32 if idx in YAOCHU else 16

    if head == win_tile:
        fu += 2
    else:
        for m_type, idx in hand_melds:
            if m_type == "shuntsu":
                if idx + 1 == win_tile:
                    fu += 2
                    break
                if (idx % 9 == 0 and idx + 2 == win_tile) or (idx % 9 == 6 and idx == win_tile):
                    fu += 2
                    break

    return math.ceil(fu / 10) * 10

def calc_score(han, fu, is_oya, is_tsumo):
    if han >= 13:
        base, rank = 8000, "役満"
    elif han >= 11:
        base, rank = 6000, "三倍満"
    elif han >= 8:
        base, rank = 4000, "倍満"
    elif han >= 6:
        base, rank = 3000, "跳満"
    elif han >= 5 or (han == 4 and fu >= 40) or (han == 3 and fu >= 70):
        base, rank = 2000, "満貫"
    else:
        base = fu * (2 ** (han + 2))
        rank = ""
        if base > 2000:
            base, rank = 2000, "満貫"

    round100 = lambda x: math.ceil(x / 100) * 100

    if is_oya:
        if is_tsumo:
            each = round100(base * 2)
            return f"{each}点オール（計 {each * 3}点）", each * 3, rank
        else:
            total = round100(base * 6)
            return f"{total}点", total, rank
    else:
        if is_tsumo:
            ko = round100(base)
            oya = round100(base * 2)
            return f"子 {ko}点 / 親 {oya}点（計 {ko * 2 + oya}点）", ko * 2 + oya, rank
        else:
            total = round100(base * 4)
            return f"{total}点", total, rank

def evaluate_hand(hand34, open_melds, win_tile, dora_indicators, config):
    is_menzen = all(m[0] == "ankan" for m in open_melds)
    is_oya = (config["player_wind"] == 27)
    is_tsumo = config["is_tsumo"]

    total34 = list(hand34)
    for m_type, idx in open_melds:
        if m_type == "chi":
            total34[idx] += 1
            total34[idx + 1] += 1
            total34[idx + 2] += 1
        elif m_type == "pon":
            total34[idx] += 3
        else:
            total34[idx] += 4

    dora_count = sum(total34[get_dora_tile(ind)] for ind in dora_indicators) + config.get("aka_dora", 0)

    base_yaku = []
    if config.get("is_daburu_riichi") and is_menzen:
        base_yaku.append(("ダブルリーチ", 2))
    elif config.get("is_riichi") and is_menzen:
        base_yaku.append(("リーチ", 1))
    if config.get("is_ippatsu") and is_menzen:
        base_yaku.append(("一発", 1))
    if is_tsumo and is_menzen:
        base_yaku.append(("門前清自摸和", 1))
    if config.get("is_rinshan") and is_tsumo:
        base_yaku.append(("嶺上開花", 1))
    if config.get("is_haitei"):
        base_yaku.append(("海底摸月" if is_tsumo else "河底撈魚", 1))

    # 1. 国士無双
    if len(open_melds) == 0 and all(total34[i] >= 1 for i in YAOCHU) and sum(total34) == 14:
        score_str, total_pt, rank = calc_score(13, 0, is_oya, is_tsumo)
        return {"yaku": ["国士無双"], "han": 13, "fu": 0, "score": score_str, "rank": rank}

    best_result = None

    # 2. 七対子
    if len(open_melds) == 0 and sum(1 for v in hand34 if v == 2) == 7:
        yaku = list(base_yaku) + [("七対子", 2)]
        if all(total34[i] == 0 for i in YAOCHU):
            yaku.append(("断么九", 1))
        suits_used = {i // 9 for i in range(27) if total34[i] > 0}
        has_honors = any(total34[i] > 0 for i in range(27, 34))
        if len(suits_used) == 1:
            yaku.append(("混一色", 3) if has_honors else ("清一色", 6))
        if dora_count > 0:
            yaku.append((f"ドラ {dora_count}", dora_count))
        han = sum(h for _, h in yaku)
        score_str, total_pt, rank = calc_score(han, 25, is_oya, is_tsumo)
        best_result = {"yaku": [n for n, _ in yaku], "han": han, "fu": 25, "score": score_str, "pt": total_pt, "rank": rank}

    # 3. 通常形（4面子1雀頭）
    for head, hand_melds in decompose_hand(list(hand34)):
        all_melds = hand_melds + open_melds
        if len(all_melds) != 4:
            continue

        yaku = list(base_yaku)
        is_pinfu = False

        if all(total34[i] == 0 for i in YAOCHU):
            yaku.append(("断么九", 1))

        for m_type, idx in all_melds:
            if m_type not in ("shuntsu", "chi"):
                if idx == 31:
                    yaku.append(("役牌:白", 1))
                if idx == 32:
                    yaku.append(("役牌:發", 1))
                if idx == 33:
                    yaku.append(("役牌:中", 1))
                if idx == config["round_wind"]:
                    yaku.append(("場風牌", 1))
                if idx == config["player_wind"]:
                    yaku.append(("自風牌", 1))

        if is_menzen and all(m[0] == "shuntsu" for m in all_melds):
            is_yakuhai_head = (head in SANGEN or head == config["round_wind"] or head == config["player_wind"])
            is_ryanmen = any(
                m[0] == "shuntsu" and (
                    (m[1] == win_tile and m[1] % 9 != 6) or
                    (m[1] + 2 == win_tile and m[1] % 9 != 0)
                ) for m in hand_melds
            )
            if not is_yakuhai_head and is_ryanmen:
                yaku.append(("平和", 1))
                is_pinfu = True

        if is_menzen:
            shuntsu_list = [m[1] for m in hand_melds if m[0] == "shuntsu"]
            if len(shuntsu_list) - len(set(shuntsu_list)) >= 1:
                yaku.append(("一盃口", 1))

        shuntsu_starts = [m[1] for m in all_melds if m[0] in ("shuntsu", "chi")]
        for num in range(7):
            if all((suit * 9 + num) in shuntsu_starts for suit in range(3)):
                yaku.append(("三色同順", 2 if is_menzen else 1))
                break

        for suit in range(3):
            if all((suit * 9 + start) in shuntsu_starts for start in (0, 3, 6)):
                yaku.append(("一気通貫", 2 if is_menzen else 1))
                break

        if all(m[0] not in ("shuntsu", "chi") for m in all_melds):
            yaku.append(("対々和", 2))

        anko_count = sum(1 for m in open_melds if m[0] == "ankan")
        ron_skip = False
        for m_type, idx in hand_melds:
            if m_type == "anko":
                if not is_tsumo and idx == win_tile and not ron_skip:
                    ron_skip = True
                else:
                    anko_count += 1
        if anko_count >= 3:
            yaku.append(("三暗刻", 2))

        if all(total34[i] == 0 for i in range(34) if i not in YAOCHU):
            yaku.append(("混老頭", 2))

        suits_used = {i // 9 for i in range(27) if total34[i] > 0}
        has_honors = any(total34[i] > 0 for i in range(27, 34))
        if len(suits_used) == 1:
            if has_honors:
                yaku.append(("混一色", 3 if is_menzen else 2))
            else:
                yaku.append(("清一色", 6 if is_menzen else 5))

        if not yaku:
            continue

        if dora_count > 0:
            yaku.append((f"ドラ {dora_count}", dora_count))

        han = sum(h for _, h in yaku)
        fu = calc_fu(head, hand_melds, open_melds, win_tile, is_tsumo, is_menzen,
                     config["round_wind"], config["player_wind"], is_pinfu)
        score_str, total_pt, rank = calc_score(han, fu, is_oya, is_tsumo)

        if best_result is None or total_pt > best_result["pt"]:
            best_result = {
                "yaku": [n for n, _ in yaku],
                "han": han,
                "fu": fu,
                "score": score_str,
                "pt": total_pt,
                "rank": rank
            }

    return best_result

# ==========================================
# Streamlit UI（セッション状態管理＆タップ入力）
# ==========================================
if "hand" not in st.session_state:
    st.session_state.hand = []
if "melds" not in st.session_state:
    st.session_state.melds = []
if "dora_indicators" not in st.session_state:
    st.session_state.dora_indicators = []

def count_tile(target_tile):
    c = sum(1 for t in st.session_state.hand if t == target_tile)
    for m in st.session_state.melds:
        c += sum(1 for t in m["tiles"] if t == target_tile)
    c += sum(1 for t in st.session_state.dora_indicators if t == target_tile)
    return c

def add_tile(tile, mode):
    if count_tile(tile) >= 4:
        st.warning(f"{tile[0]} はすでに4枚使われています。")
        return

    label, cat, val, idx = tile
    if mode == "手牌（門前）":
        max_hand = 14 - len(st.session_state.melds) * 3
        if len(st.session_state.hand) < max_hand:
            st.session_state.hand.append(tile)
        else:
            st.warning("手牌がいっぱいです。")
    elif mode == "ドラ表示牌":
        if len(st.session_state.dora_indicators) < 5:
            st.session_state.dora_indicators.append(tile)
    elif mode in ["ポン", "明槓", "暗槓"]:
        need = 3 if mode == "ポン" else 4
        if count_tile(tile) + need > 4:
            st.warning(f"{label} の残り枚数が足りません。")
            return
        if len(st.session_state.melds) < 4:
            st.session_state.melds.append({"type": mode, "tiles": [tile] * need})
    elif mode == "チー":
        if cat == "honors" or int(val) > 7:
            st.warning("字牌や8・9からはチーできません（最小の牌をタップしてください）。")
            return
        seq = [(f"{int(val)+i}{label[1]}", cat, str(int(val)+i), idx + i) for i in range(3)]
        if any(count_tile(t) + 1 > 4 for t in seq):
            st.warning("順子を作るための牌が足りません。")
            return
        if len(st.session_state.melds) < 4:
            st.session_state.melds.append({"type": "チー", "tiles": seq})

# --- 1. 入力モード選択 ---
col_mode, col_reset = st.columns([4, 1])
with col_mode:
    input_mode = st.radio(
        "タップ時の追加先：",
        ["手牌（門前）", "チー", "ポン", "明槓", "暗槓", "ドラ表示牌"],
        horizontal=True
    )
with col_reset:
    if st.button("すべてリセット", use_container_width=True):
        st.session_state.hand = []
        st.session_state.melds = []
        st.session_state.dora_indicators = []
        st.rerun()

# --- 2. 牌のタップボタン（9列×4段） ---
st.caption("※「チー」を選ぶときは、順子の一番小さい数字（例：234萬なら2萬）をタップしてください。")
for row_idx in range(4):
    cols = st.columns(9)
    row_tiles = TILES_DEF[row_idx * 9 : (row_idx + 1) * 9]
    for col_idx, tile in enumerate(row_tiles):
        if cols[col_idx].button(tile[0], key=f"btn_{row_idx}_{col_idx}", use_container_width=True):
            add_tile(tile, input_mode)
            st.rerun()

st.divider()

# --- 3. 現在の手牌・副露・ドラ表示 ---
st.subheader("現在の選択状況")
c1, c2, c3 = st.columns(3)

with c1:
    st.write("**手牌（最後の1枚が和了牌になります）**")
    st.write(" ".join([f"`{t[0]}`" for t in st.session_state.hand]) or "なし")
    if st.session_state.hand and st.button("手牌を1枚戻す"):
        st.session_state.hand.pop()
        st.rerun()

with c2:
    st.write("**副露（鳴き・カン）**")
    if st.session_state.melds:
        for m in st.session_state.melds:
            t_str = "".join([t[0] for t in m["tiles"]])
            st.write(f"- {m['type']}: `{t_str}`")
        if st.button("最後の副露を削除"):
            st.session_state.melds.pop()
            st.rerun()
    else:
        st.write("なし")

with c3:
    st.write("**ドラ表示牌**")
    st.write(" ".join([f"`{t[0]}`" for t in st.session_state.dora_indicators]) or "なし")
    if st.session_state.dora_indicators and st.button("ドラ表示牌を1枚戻す"):
        st.session_state.dora_indicators.pop()
        st.rerun()

st.divider()

# --- 4. 状況設定 ---
st.subheader("和了状況の設定")
opt1, opt2, opt3, opt4 = st.columns(4)
with opt1:
    is_tsumo = st.radio("和了方法", ["ロン", "ツモ"]) == "ツモ"
with opt2:
    round_wind = st.selectbox("場風", ["東", "南", "西", "北"], index=0)
    player_wind = st.selectbox("自風", ["東", "南", "西", "北"], index=0)
with opt3:
    is_riichi = st.checkbox("リーチ")
    is_ippatsu = st.checkbox("一発")
    is_daburu_riichi = st.checkbox("ダブルリーチ")
with opt4:
    is_rinshan = st.checkbox("嶺上開花")
    is_haitei = st.checkbox("海底摸月 / 河底撈魚")
    aka_dora_count = st.number_input("赤ドラ枚数", min_value=0, max_value=4, value=0)

# --- 5. 点数計算の実行 ---
if st.button("点数を計算する", type="primary", use_container_width=True):
    expected_hand_len = 14 - len(st.session_state.melds) * 3
    if len(st.session_state.hand) != expected_hand_len:
        st.error(f"手牌の枚数が正しくありません（現在 {len(st.session_state.hand)} 枚 / 必要 {expected_hand_len} 枚）。")
    else:
        hand34 = [0] * 34
        for t in st.session_state.hand:
            hand34[t[3]] += 1

        open_melds = []
        type_map = {"チー": "chi", "ポン": "pon", "明槓": "minkan", "暗槓": "ankan"}
        for m in st.session_state.melds:
            open_melds.append((type_map[m["type"]], m["tiles"][0][3]))

        win_tile = st.session_state.hand[-1][3]
        dora_inds = [t[3] for t in st.session_state.dora_indicators]

        config = {
            "is_tsumo": is_tsumo,
            "is_riichi": is_riichi,
            "is_ippatsu": is_ippatsu,
            "is_daburu_riichi": is_daburu_riichi,
            "is_rinshan": is_rinshan,
            "is_haitei": is_haitei,
            "round_wind": WIND_IDX[round_wind],
            "player_wind": WIND_IDX[player_wind],
            "aka_dora": aka_dora_count,
        }

        res = evaluate_hand(hand34, open_melds, win_tile, dora_inds, config)

        if res is None:
            st.error("和了形になっていないか、役がありません（チョンボ）。")
        else:
            rank_label = f"【{res['rank']}】" if res["rank"] else ""
            fu_label = f"{res['fu']}符 " if res["fu"] > 0 else ""
            st.success(f"### 結果：{res['han']}翻 {fu_label}{rank_label} → {res['score']}")
            st.write(f"**成立役**: {', '.join(res['yaku'])}")
