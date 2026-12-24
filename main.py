import os
import sys

sys.setrecursionlimit(10000)


def _dedupe_dominated(masks):
    # Largest first; a mask contained in an already kept mask is useless.
    masks = sorted(set(masks), reverse=True)
    kept = []
    for m in masks:
        if not m:
            continue
        for k in kept:
            if m | k == k:
                break
        else:
            kept.append(m)
    return kept


def _solve_one(universe, masks):
    full = (1 << universe) - 1
    masks = _dedupe_dominated(masks)
    union = 0
    for m in masks:
        union |= m
    if union != full:
        return -1

    # Element domination, repeated after restricting to the survivors:
    # element a is redundant when some other element b is covered only
    # by subsets that also cover a (cover(b) is a subset of cover(a)),
    # because covering b then covers a for free.  Among elements with
    # identical cover sets only the first is kept.
    alive = full
    while True:
        elems = []
        rest = alive
        while rest:
            bit = rest & -rest
            elems.append(bit.bit_length() - 1)
            rest ^= bit
        cover = []
        for e in elems:
            c = 0
            for i, m in enumerate(masks):
                if (m >> e) & 1:
                    c |= 1 << i
            cover.append(c)
        drop = 0
        for i, a in enumerate(elems):
            ca = cover[i]
            for j, b in enumerate(elems):
                if i == j:
                    continue
                cb = cover[j]
                if cb & ~ca == 0 and (cb != ca or b < a):
                    drop |= 1 << a
                    break
        if not drop:
            break
        alive &= ~drop
        masks = _dedupe_dominated([m & alive for m in masks])

    # Remap surviving elements rarest-first onto the low bits, so the
    # least significant uncovered bit is always a hardest element.
    elems = []
    rest = alive
    while rest:
        bit = rest & -rest
        elems.append(bit.bit_length() - 1)
        rest ^= bit
    freq = []
    for e in elems:
        f = 0
        for m in masks:
            if (m >> e) & 1:
                f += 1
        freq.append(f)
    order = sorted(range(len(elems)), key=lambda i: freq[i])
    remap = [0] * universe
    for new_bit, idx in enumerate(order):
        remap[elems[idx]] = 1 << new_bit
    n = len(elems)
    sets = []
    for m in masks:
        nm = 0
        rest = m & alive
        while rest:
            bit = rest & -rest
            nm |= remap[bit.bit_length() - 1]
            rest ^= bit
        if nm:
            sets.append(nm)
    sets = _dedupe_dominated(sets)
    if n == 0:
        return 1
    full = (1 << n) - 1

    sizes = sorted((m.bit_count() for m in sets), reverse=True)
    prefix = [0]
    for s in sizes:
        prefix.append(prefix[-1] + s)
    max_size = sizes[0]

    # Candidates per element, largest subsets first.
    cand = [[] for _ in range(n)]
    for m in sets:
        rest = m
        while rest:
            bit = rest & -rest
            cand[bit.bit_length() - 1].append(m)
            rest ^= bit
    for lst in cand:
        lst.sort(key=int.bit_count, reverse=True)

    # Conflict mask per element: everything sharing a subset with it.
    # A packing of pairwise non-conflicting elements needs one subset
    # per packed element, so its size is a lower bound.
    conflict = [0] * n
    for e in range(n):
        c = 0
        for m in cand[e]:
            c |= m
        conflict[e] = c

    def packing(uncovered, cap):
        count = 0
        u = uncovered
        while u:
            e = (u & -u).bit_length() - 1
            count += 1
            if count > cap:
                return count
            u &= ~conflict[e]
        return count

    # Greedy upper bound.
    def greedy(uncovered, first=0):
        used = 0
        if first:
            uncovered &= ~first
            used = 1
        while uncovered:
            best = 0
            best_gain = -1
            for m in sets:
                gain = (m & uncovered).bit_count()
                if gain > best_gain:
                    best_gain = gain
                    best = m
            uncovered &= ~best
            used += 1
        return used

    upper = greedy(full)
    lower = -(-n // max_size)
    pack = packing(full, n)
    if pack > lower:
        lower = pack
    if upper == lower:
        return upper

    failed = {}
    pref = prefix
    conf = {1 << i: conflict[i] for i in range(n)}
    cands = {1 << i: cand[i] for i in range(n)}
    failed_get = failed.get

    def search(uncovered, k, pc):
        if not uncovered:
            return True
        if k == 0 or pc > pref[k]:
            return False
        e = uncovered & -uncovered
        if k == 1:
            for m in cands[e]:
                if m & uncovered == uncovered:
                    return True
            return False
        seen = failed_get(uncovered, -1)
        if seen >= k:
            return False
        # Packing bound, early exit past k.
        count = 0
        u = uncovered
        while u:
            count += 1
            if count > k:
                if k > seen:
                    failed[uncovered] = k
                return False
            u &= ~conf[u & -u]
        for m in cands[e]:
            nxt = uncovered & ~m
            if search(nxt, k - 1, nxt.bit_count()):
                return True
        if k > failed_get(uncovered, -1):
            failed[uncovered] = k
        return False

    for k in range(lower, upper):
        if search(full, k, n):
            return k
    return upper


def solve(data):
    nums = list(map(int, data.split()))
    if not nums:
        return b""
    pos = 1
    out = []
    for _ in range(nums[0]):
        universe = nums[pos]
        count = nums[pos + 1]
        pos += 2
        masks = []
        for _ in range(count):
            k = nums[pos]
            pos += 1
            mask = 0
            for _ in range(k):
                mask |= 1 << nums[pos]
                pos += 1
            masks.append(mask)
        out.append(str(_solve_one(universe, masks)))
    return ("\n".join(out) + "\n").encode()


def main():
    names = []
    try:
        names = sorted(f for f in os.listdir("/input") if f.endswith(".in"))
    except OSError:
        names = []
    if names:
        name = names[0]
        with open(os.path.join("/input", name), "rb") as fh:
            data = fh.read()
        result = solve(data)
        os.makedirs("/output", exist_ok=True)
        path = os.path.join("/output", name[:-3] + ".out")
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
        try:
            os.fchmod(fd, 0o644)
            view = memoryview(result)
            while view:
                view = view[os.write(fd, view):]
        finally:
            os.close(fd)
    else:
        sys.stdout.buffer.write(solve(sys.stdin.buffer.read()))


if __name__ == "__main__":
    main()
