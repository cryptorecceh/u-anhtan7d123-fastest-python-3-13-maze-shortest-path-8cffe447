import os
from heapq import heappop, heappush

# Byte values in a maze: '#' is 35, '\n' is 10, and every open cell
# ('.', 'S', 'E') is above 35.  Keeping the newline at the end of each
# row inside the flat buffer turns it into a free wall: stepping left
# from column 0 or right from the last column lands on a newline and
# is refused, so no wrap-around check is ever needed.
ONES = bytes(49 if b > 35 else 48 for b in range(256))


def solve_cell(m, s, start, goal):
    """Bidirectional breadth-first search, one level at a time.

    dist holds signed depths: positive means reached from S (depth+1),
    negative means reached from E (-(depth+1)), zero means unreached.
    The smaller frontier expands next, which ends no-path mazes with a
    shut-in E almost immediately.  This is the solver for dense mazes
    (perfect mazes, serpentines, shut-in regions), whose frontiers
    stay narrow while their paths run to thousands of moves.
    """
    n = len(m)
    dist = [0] * n
    dist[start] = 1
    dist[goal] = -1
    front_a = [start]
    front_b = [goal]
    da = 0
    db = 0
    best = -1
    while front_a and front_b:
        if len(front_a) <= len(front_b):
            nxt = []
            append = nxt.append
            nd = da + 2
            for idx in front_a:
                for nb in (idx - 1, idx + 1, idx - s, idx + s):
                    if 0 <= nb < n:
                        d = dist[nb]
                        if d < 0:
                            cand = da - d
                            if best < 0 or cand < best:
                                best = cand
                        elif d == 0 and m[nb] > 35:
                            dist[nb] = nd
                            append(nb)
            front_a = nxt
            da += 1
        else:
            nxt = []
            append = nxt.append
            nd = -db - 2
            for idx in front_b:
                for nb in (idx - 1, idx + 1, idx - s, idx + s):
                    if 0 <= nb < n:
                        d = dist[nb]
                        if d > 0:
                            cand = db + d
                            if best < 0 or cand < best:
                                best = cand
                        elif d == 0 and m[nb] > 35:
                            dist[nb] = nd
                            append(nb)
            front_b = nxt
            db += 1
        if 0 <= best <= da + db + 1:
            return best
    return best


def solve_bits(m, s, start, goal):
    """Bidirectional search with whole frontiers as Python integers.

    Translating the maze to '0'/'1' bytes and reading the reversed
    bytes as a binary number puts cell i at bit i, so one shift in
    each of the four directions widens the entire frontier in C.
    Levels alternate between the two ends, so the first level that
    touches the other side's visited set gives the exact distance.
    Wide frontiers and short paths are where this wins.
    """
    open_bits = int(m.translate(ONES)[::-1], 2)
    front_a = 1 << start
    front_b = 1 << goal
    seen_a = front_a
    seen_b = front_b
    da = 0
    db = 0
    while front_a and front_b:
        front_a = (
            (front_a << 1) | (front_a >> 1) | (front_a << s) | (front_a >> s)
        ) & open_bits & ~seen_a
        da += 1
        if front_a & seen_b:
            return da + db
        seen_a |= front_a
        if not front_a:
            break
        front_b = (
            (front_b << 1) | (front_b >> 1) | (front_b << s) | (front_b >> s)
        ) & open_bits & ~seen_b
        db += 1
        if front_b & seen_a:
            return da + db
        seen_b |= front_b
    return -1


def solve_astar(m, s, start, goal, er, ec, cap):
    """A* with the Manhattan distance to E as the estimate.

    Open and lightly walled mazes have many shortest paths, and the
    estimate steers the search along one of them instead of flooding
    the whole diamond a plain search would visit.  Heap entries break
    ties toward the deeper cell, which keeps the search on a single
    corridor.  A cell may be reached again by a shorter route before
    it is settled, so distances relax instead of closing on sight.
    Returns None when the expansion cap is hit: a wall the estimate
    cannot see through (a full line of walls, say) makes A* flood,
    and the caller falls back to the bitset search.
    """
    n = len(m)
    dist = [-1] * n
    dist[start] = 0
    sr, sc = divmod(start, s)
    heap = [(abs(sr - er) + abs(sc - ec), 0, start)]
    expansions = 0
    while heap:
        _, neg_g, idx = heappop(heap)
        g = -neg_g
        if idx == goal:
            return g
        if g != dist[idx]:
            continue
        expansions += 1
        if expansions > cap:
            return None
        r, c = divmod(idx, s)
        g1 = g + 1
        for nb, nr, nc in (
            (idx - 1, r, c - 1),
            (idx + 1, r, c + 1),
            (idx - s, r - 1, c),
            (idx + s, r + 1, c),
        ):
            if 0 <= nb < n and m[nb] > 35:
                d = dist[nb]
                if d < 0 or g1 < d:
                    dist[nb] = g1
                    heappush(heap, (g1 + abs(nr - er) + abs(nc - ec), -g1, nb))
    return -1


def solve(m):
    if not m:
        return -1
    w = m.find(b"\n")
    if w < 0:
        w = len(m)
        s = w
    else:
        s = w + 1
    start = m.find(b"S")
    goal = m.find(b"E")
    sr, sc = divmod(start, s)
    er, ec = divmod(goal, s)
    manhattan = abs(sr - er) + abs(sc - ec)
    if manhattan == 1:
        return 1
    walls = m.count(b"#")
    if walls == 0:
        return manhattan
    # Measured on mazes built like the hidden kinds: at most about
    # 30% walls, A* beats both breadth-first searches; denser than
    # that its heap costs more than the steering saves, and the
    # per-cell bidirectional search takes over.  Small mazes stay
    # per-cell too, where heap and integer setup would dominate.
    if len(m) >= 8000 and walls * 10 <= len(m) * 3:
        answer = solve_astar(m, s, start, goal, er, ec, 30000 + 20 * manhattan)
        if answer is not None:
            return answer
        return solve_bits(m, s, start, goal)
    return solve_cell(m, s, start, goal)


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    for name in sorted(os.listdir(in_dir)):
        if not name.endswith(".in"):
            continue
        with open(os.path.join(in_dir, name), "rb") as fh:
            data = fh.read()
        answers = [str(solve(m.strip(b"\n"))) for m in data.split(b"\n\n")]
        with open(os.path.join(out_dir, name[:-3] + ".out"), "w") as fh:
            fh.write("\n".join(answers) + "\n")


if __name__ == "__main__":
    main()
