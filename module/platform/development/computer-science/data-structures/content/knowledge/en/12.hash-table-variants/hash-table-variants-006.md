# Hopscotch Hashing and the Neighborhood of a Slot

In the **Hash Table Variants** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we encountered an important problem: two distinct keys can be mapped by a hash function to the same position. In an *open addressing* hash table, colliding keys must be placed in other slots within the **same table**. When looking up a key, the algorithm must know which slots to inspect, in what order, and when it can conclude the key is absent.

**Hopscotch hashing** is an open-addressing variant centered on the following idea:

> Every key must be placed **within a bounded-size neighborhood** starting from the `home` slot determined by the hash function. If the nearest free slot is too far away, the algorithm tries **relocating some existing keys** within valid bounds to bring an empty slot closer to `home`.

By keeping keys near their home slots and maintaining a **neighborhood bitmap**, lookups only need to check a bounded number of slots determined by parameter `H`. In return, insertions may perform multiple relocations, or even fail to insert despite empty slots elsewhere, requiring a table rebuild.

This lesson presents the full representation, invariants, probing formulas, insert/lookup/delete algorithms, correctness proofs, Python examples, and time/space complexity analysis. These principles also help compare hash tables against arrays, linked lists, stacks, queues, trees, heaps, and graphs to pick the right structure for a workload.

## 1. Home Slot, Neighborhood, and Circular Distance

Suppose a table has `m` slots numbered `0` to `m - 1`. For key `k`, its **home bucket** is computed as:

\[
h(k)=\operatorname{hash}(k)\bmod m.
\]

Choose a parameter `H`, called the **neighborhood size**, satisfying:

\[
1\le H\le m.
\]

In the **circular table** model of this lesson, the neighborhood of home slot `h` consists of exactly `H` positions:

\[
N_H(h)=\{(h+d)\bmod m\mid 0\le d<H\}.
\]

Define the forward circular distance from `h` to slot `j` as:

\[
\operatorname{dist}(h,j)=(j-h)\bmod m,\qquad 0\le\operatorname{dist}(h,j)<m.
\]

An entry with key `k` is placed validly when:

\[
\operatorname{dist}(h(k),\operatorname{slot}(k))<H.
\]

This is the single most important **neighborhood invariant** of hopscotch hashing.

### 1.1. Example `m=12`, `H=4`

A key `A` with `h(A) = 2` is allowed to reside only in one of four slots:

```text
Index:    0  1  2  3  4  5  6  7  8  9  10 11
               ┌───────────┐
               ▼           ▼
          ... [2][3][4][5] ...
               0  1  2  3    ← offset from home=2

Region N₄(2) = {2, 3, 4, 5}.
A key with home=2 cannot be stored at slot 6 while keeping H=4.
```

Remember: **a home slot does not necessarily contain a key whose home equals that slot**. A slot that is empty or holds a key belonging to another home still has its own neighborhood metadata.

### 1.2. Neighborhoods Can Wrap Around the End of the Table

With `m = 12`, `H = 4`, and `home = 10`:

```text
Index:    0   1   2   3   4   ...   9  10  11
          ↑   ↑                           ↑   ↑
          d2  d3                          d0  d1

N₄(10) = {10, 11, 0, 1}.
```

Adding the offset and taking modulo `m` ensures the algorithm remains correct when neighborhoods **wrap around**. You cannot test membership using `slot >= home` across the table; you must use modular distance.

### 1.3. `H` Is Not the Number of Existing Elements

- `m` is the **actual number of slots** in the table.
- `n` is the **number of live keys**.
- `H` is the **maximum offset range a key is allowed to occupy from its home**.

A table with `m = 1,024` and `H = 32` can hold far more than 32 elements, because keys can have **different homes**. However, if more than 32 distinct keys share the **exact same home**, they cannot all fit inside a region of only 32 slots; inserting all of them is **impossible** under this rule, even while many other slots in the table sit empty.

## 2. Neighborhood Bitmap: Knowing Where to Look

Checking all `H` slots in a neighborhood sequentially is a simple lookup method. Hopscotch hashing usually stores an additional **bitmap (hop information)** per home slot to record **which offsets actually hold a key belonging to that home**.

For each home slot `h`, store an integer `hop[h]` of `H` bits with the meaning:

\[
\operatorname{bit}_d(hop[h])=1
\iff
\text{slot }(h+d)\bmod m\text{ holds a key with home }h.
\]

All other bits are 0. A physical slot holds a data entry and simultaneously carries its own bitmap, because it can also serve as the home for other keys.

### 2.1. Illustration with Two Keys Sharing a Home

Suppose `H = 4` and two keys `A`, `B` both have `home = 2`. They are stored at slots 2 and 3:

```text
Slot:     0  1  2  3  4  5  6  ...
Data:    [-][-][A][B][-][-][-] ...

home(A) = 2, dist(2,2) = 0
home(B) = 2, dist(2,3) = 1

hop[2] = 0011 (binary, least-significant bit on the right)
           ^^
           ||── bit 0 = 1: slot 2 holds a key with home 2
           |─── bit 1 = 1: slot 3 holds a key with home 2
```

If slot 4 holds key `C` with `home(C) = 4`, then `hop[4]` has bit 0 set to 1. **`hop[2]` does not mark slot 4** because `C`'s home is not 2, even though slot 4 lies inside home 2's neighborhood.

### 2.2. Bitmap Invariants

For all `h` and `d` in `[0, H)`:

1. If bit `d` of `hop[h]` equals 1, then slot `(h + d) mod m` **holds a valid entry** with `home(key) = h`.
2. If an entry with `home(key) = h` sits at slot `(h + d) mod m`, then bit `d` **must** equal 1.
3. Each physical slot holds **at most one** entry.
4. Each logical key appears **at most once** in the table, under the defined equality relation.

The set of 1-bits and the actual positions of keys with home `h` must **match exactly**. Missing a bit causes false-negative lookups. Leaving an extra bit reads a slot that no longer belongs to that home and can yield wrong results or violate invariants.

### 2.3. Why Do Bitmaps Speed Up Lookups?

To look up `key` with `home = h`, the algorithm:

1. Reads `hop[h]`.
2. Iterates **only over 1-bits** in the bitmap.
3. For each set bit `d`, inspects slot `(h + d) mod m` and compares keys.
4. If no equal key is found among the marked slots, reports not found.

Because the bitmap has only `H` valid bit positions, the number of slots checked **never exceeds `H`**, excluding hash computation and key comparison costs.

If `H` is a small constant, such as 32 or 64, and the bitmap fits in a single machine word, the number of slot accesses during a lookup is **bounded by a constant independent of `n`**. This is hopscotch hashing's standout benefit.

However, "inspects at most `H` slots" **does not mean** every lookup takes only one memory access: cache behavior, comparing long keys, synchronization, and hashing also cost time. If `H` scales with input size, state **O(H)** for slot inspections.

## 3. Lookup: Read the Bitmap, Do Not Stop at EMPTY

Pseudocode:

```text
find(key):
    h = hash(key) mod m
    bits = hop[h]

    for each bit d equal to 1 in bits:
        j = (h + d) mod m
        if table[j].key == key:
            return table[j].value

    return NOT_FOUND
```

In a standard **linear probing** open-addressing table, lookup starts at `home` and scans until hitting a never-used slot. Deleting a mid-chain entry typically requires a *tombstone* so searches do not terminate early.

In this lesson's hopscotch design, lookup **does not stop at the first EMPTY slot**. It is guided directly by the home's bitmap. Therefore, empty gaps sitting between entries are completely valid.

### 3.1. Example with an Empty Slot Inside the Neighborhood

```text
home = 5, H = 4
Index:         5    6    7    8
Data:         [A]  [-]  [B]  [-]
Offset:        0    1    2    3

hop[5] = 0101 (bit 0 and bit 2).
```

Looking up `B` reads the bitmap, then checks slot 5 and slot 7. Encountering empty slot 6 **does not allow concluding `B` is absent**; stopping early like linear probing would fail.

### 3.2. Distinguishing Equal Keys from Hash Collisions

If two distinct keys share the same home, the bitmap has multiple 1-bits. Lookup must still compare **actual keys**, never treating equal hashes or equal homes as equal keys.

A `put(k, v)` operation must first check whether `k` already exists. If so, update its value in its current slot without adding a duplicate entry or incrementing `size`.

## 4. Insertion: Place Near Home or Pull an Empty Slot Closer

Suppose we want to insert a new key `X` with `home = h`.

**Easy case:** an EMPTY slot exists inside `N_H(h)`. Pick one, write `X`, and set the corresponding bit in `hop[h]`. The neighborhood invariant is preserved.

**Hard case:** every slot in `N_H(h)` is occupied, yet an empty slot lies **farther ahead**. The algorithm can relocate some existing entries so that:

- Every moved entry stays **inside the neighborhood of its own home**.
- The newly freed empty slot moves **closer toward `X`'s home**.
- Bitmaps of all affected homes are updated accurately.

If no valid sequence of moves can bring the gap close enough, insertion must report failure or try **rehashing / growing / changing the key distribution strategy**.

### 4.1. Example Requiring No Relocation

```text
m = 12, H = 4, home(X) = 2

Index:   2   3   4   5
Data:   [A] [B] [-] [D]

Slot 4 is empty and dist(2,4) = 2 < H.
Place X in slot 4.
Set bit 2 in hop[2].
```

No key shifts are needed. Importantly, **you must not check only slot 2 and declare a collision failure**: the neighborhood rule permits `X` in slots 2, 3, 4, or 5.

### 4.2. Example Requiring One Key Relocation

Take `m = 12`, `H = 4`, and data:

| Slot | Stored Key | Key's Home | Offset in Home |
|---:|---|---:|---:|
| 2 | `A` | 2 | 0 |
| 3 | `B` | 2 | 1 |
| 4 | `C` | 4 | 0 |
| 5 | `D` | 5 | 0 |
| 6 | EMPTY | — | — |

We want to insert key `X` with `home(X) = 2`:

```text
Index:      2     3     4     5     6
Before:    [A]   [B]   [C]   [D]   [-]
            └───────────────┘
             valid region of X = {2,3,4,5}

First empty slot from home(X) is slot 6.
dist(2,6) = 4, invalid because H = 4.
```

To pull the empty slot closer to 2, inspect entry `C` at slot 4 whose home is 4. Move `C` from slot 4 to slot 6:

- `C`'s new distance from home 4 is `dist(4, 6) = 2`.
- Since `2 < H = 4`, `C` **remains within its own valid neighborhood**.
- Slot 4 becomes empty; that slot lies inside `X`'s neighborhood.

```text
Step 1: move C from slot 4 to slot 6
Index:      2     3     4     5     6
           [A]   [B]   [-]   [D]   [C]

hop[4]: clear bit 0, set bit 2

Step 2: place X into slot 4
Index:      2     3     4     5     6
           [A]   [B]   [X]   [D]   [C]

hop[2]: set bit 2
```

Thus **we do not need to shift an entire contiguous block** like inserting into the middle of a sorted array. We relocate one eligible entry and use the newly freed spot. Other entries, including `A`, `B`, and `D`, do not move.

Subtle detail: **entry `C` has a different home from `X`**. We are allowed to move `C` because its new slot is valid **for `C`'s home**, not because it is near `X`'s home.

## 5. Algorithm for Pulling an Empty Slot via Conditional Swaps

In a circular table for a new key with home `h`, first find the earliest empty slot going forward:

```text
free = h, h+1, h+2, ... (mod m)
```

Let `d = dist(h, free)`. If `d < H`, insert immediately.

If `d >= H`, we try moving an existing entry from a slot **preceding `free`** into `free`, provided that entry stays inside **its own home's** neighborhood.

### 5.1. Candidate Selection Rule

For each `back` in `H - 1, H - 2, ..., 1`:

1. Pick a candidate home slot:

   \[
   c=(free-back)\bmod m.
   \]

2. Inspect bitmap `hop[c]`. Find a bit `offset` equal to 1 satisfying:

   \[
   0\le offset<back.
   \]

3. The entry at `source = (c + offset) mod m` has home `c`. Moving it to `free` gives it a new distance `back` from home `c`.

4. Because `back < H`, the move **preserves the old entry's neighborhood**. Update:

   - `table[free] ← table[source]`.
   - `table[source] ← EMPTY`.
   - Clear bit `offset` and set bit `back` in `hop[c]`.
   - Treat `source` as the new empty slot.

The empty slot has moved backward toward home `h` by a strictly positive number of steps:

\[
\Delta=back-offset\ge1.
\]

Since `back ≤ H - 1 ≤ d` while the loop runs, candidates lie along the stretch between the target home and the empty slot. Hence, **the distance from `h` to the empty slot decreases**:

\[
d_{\mathrm{new}}=d_{\mathrm{old}}-(back-offset).
\]

Repeat until `d < H`, then place the new key in `free` and update `hop[h]`.

### 5.2. Pseudocode

```text
insert_new(key, value):
    h = home(key)
    free = find_empty_forward_from(h)
    if no_free:
        FAIL_OR_REHASH

    d = dist(h, free)

    while d >= H:
        moved = false

        for back from H-1 down to 1:
            c = (free - back) mod m

            find offset with bit 1 in hop[c] and offset < back
            if none:
                continue

            source = (c + offset) mod m

            table[free] = table[source]
            table[source] = EMPTY

            clear bit offset in hop[c]
            set bit back in hop[c]

            free = source
            d = d - (back - offset)
            moved = true
            break

        if not moved:
            FAIL_OR_REHASH

    table[free] = (key, value)
    set bit d in hop[h]
```

**Safety condition:** this lesson uses `H ≤ m` and scans at most `m` slots. Check whether the key already exists **before** searching for an insertion spot so you never break uniqueness invariants of the map/set.

### 5.3. Why Cannot the Algorithm Loop Forever?

On each successful relocation:

\[
d_{\mathrm{new}}<d_{\mathrm{old}}.
\]

`d` is a non-negative integer and starts strictly below `m`. Therefore, the loop can relocate entries only finitely many times before either:

- Bringing the empty slot into `d < H` and inserting successfully; or
- Failing to find any valid relocation candidate, in which case it stops and triggers the failure policy.

However, **finite termination does not guarantee success**. A table with plenty of empty slots may still lack a valid relocation sequence respecting `H`.

### 5.4. Not Every Configuration Has a Key That Can "Hop" Farther

Suppose `H = 3` and three distinct keys all have home 0, stored at slots `0, 1, 2`. A fourth key also has home 0:

```text
home=0, H=3

Slot:  0   1   2   3   4   5   ...
      [A] [B] [C] [-] [-] [-] ...

Four keys with the same home must fit inside N₃(0) = {0,1,2}.
Yet the region has only three slots.
```

No relocation can keep all four keys within that neighborhood because **there are not enough slots**. Even if the table has 100 slots, if all four keys always hash to the same home, merely increasing `m` might **not solve** the issue.

In this situation, examine the **hash function, hash mixing, seed, neighborhood size, or fallback schemes such as chaining**, rather than simply increasing bucket count.

## 6. Proof of Correctness for the Three Operations

### 6.1. Insertion Without Relocation

If empty slot `j` has `dist(home(key), j) < H`:

- Placing the key at `j` preserves the neighborhood invariant.
- Setting the home's bit at that exact offset makes lookup see the key.
- No other entries change.
- `size` increments only for a new key.

### 6.2. Insertion With Relocation

Suppose before a move, all existing entries satisfy the invariants. We move an entry with home `c` from offset `old` to offset `back` where `0 ≤ old < back < H`:

- The entry's new location is `(c + back) mod m`, still valid.
- Bitmap `hop[c]` flips from bit `old` to bit `back`, accurately reflecting the new slot.
- Other entries do not change.
- The source slot becomes EMPTY and remains usable as the next free slot.

Thus each relocation step **preserves invariants for all existing entries**. Once the empty slot is close enough to the new key's home, placing the new key and setting its bit completes the operation.

### 6.3. Key Lookup

If a key exists at slot `j` with home `h`, the invariant ensures `d = dist(h, j) < H` and bit `d` of `hop[h]` equals 1. Lookup scans all 1-bits and is therefore guaranteed to inspect `j`; given consistent equality, it finds the key.

If no marked slot contains an equal key, the key cannot exist in a valid table because every key with home `h` is listed by bitmap `hop[h]`. Thus reporting absence is correct.

### 6.4. Key Deletion

Locate slot `j` of the key, compute `h = home(key)` and `d = dist(h, j)`, then:

1. Clear bit `d` in `hop[h]`.
2. Set slot `j` to EMPTY.
3. Decrement `size`.

All remaining entries keep their positions and bitmaps. Because lookup relies on the bitmap **rather than stopping at the first empty slot**, tombstones are unnecessary in this **basic design**.

If a hopscotch system supports concurrency, relocations and bitmap writes may need locks, versioning, or memory ordering. Never take those three sequential lines and assume deletion is atomic under multithreading.

## 7. Does Hopscotch Deletion Need Tombstones?

This point is easily confused with linear probing.

**Standard linear probing:** searches from `home` and stops at an EMPTY slot. Turning a mid-chain slot directly into EMPTY can cut off searches for keys farther down. Hence **tombstones** or valid cluster-repair deletion algorithms are needed.

**Hopscotch with neighborhood bitmaps:** lookup inspects only positions marked in the home's bitmap. Deleting a key clears its corresponding bit and frees the physical slot; an EMPTY slot in between does not block inspecting marked slots farther ahead.

Example:

```text
home = 2, H = 4

Before delete:
Slot:    2   3   4   5
        [A] [B] [X] [-]
hop[2] = 0111

Delete B:
Slot:    2   3   4   5
        [A] [-] [X] [-]
hop[2] = 0101

Finding X still checks bit 2, i.e., slot 4.
```

Thus, **tombstones are not a fundamental requirement of the presented algorithm**. Some practical variants add extra slot states for concurrency or relocation management; do not assume every hopscotch implementation has the exact three fields shown here.

## 8. Minimal Python Implementation: Fixed Table, Bitmaps, and Relocation

The code below builds a map using hopscotch hashing with explicit design choices:

- Fixed `m`-slot table with no automatic resizing.
- Neighborhood of `H` slots in increasing index order modulo `m`.
- `hop[h]` is an integer whose lowest `H` bits carry neighborhood state.
- Each slot stores either the **EMPTY sentinel** or a `(key, value)` pair.
- `put` checks for existing keys before inserting a new one.
- If insertion cannot satisfy invariant `H`, `put` raises `OverflowError`; existing keys **are never lost**, though some entries may have been validly relocated.
- Lookup and deletion use no tombstones.

This is an educational version, not a production hash table with capacity management, parallelism, and complex error handling.

### 8.1. Complete Code

```python
_EMPTY = object()


class HopscotchMap:
    def __init__(self, capacity=12, neighborhood=4):
        if capacity < 1 or not 1 <= neighborhood <= capacity:
            raise ValueError("Require 1 <= neighborhood <= capacity")

        self.m = capacity
        self.H = neighborhood
        self._slots = [_EMPTY] * capacity
        self._hop = [0] * capacity
        self._size = 0

    def _home(self, key):
        return hash(key) % self.m

    def _find_slot(self, key):
        """Return slot index holding key, or None if not found."""
        home = self._home(key)
        bits = self._hop[home]

        while bits:
            lowest = bits & -bits
            offset = lowest.bit_length() - 1
            index = (home + offset) % self.m

            entry = self._slots[index]
            assert entry is not _EMPTY
            if entry[0] == key:
                return index

            bits &= bits - 1  # Clear the lowest checked bit.

        return None

    def get(self, key):
        index = self._find_slot(key)
        if index is None:
            raise KeyError(key)
        return self._slots[index][1]

    def contains_key(self, key):
        return self._find_slot(key) is not None

    def put(self, key, value):
        # Update existing key: does not grow size or alter bitmaps.
        existing = self._find_slot(key)
        if existing is not None:
            old_key, _ = self._slots[existing]
            self._slots[existing] = (old_key, value)
            return

        home = self._home(key)

        # Step 1: scan forward from home for first empty slot, up to m slots.
        free = None
        distance = None
        for d in range(self.m):
            index = (home + d) % self.m
            if self._slots[index] is _EMPTY:
                free, distance = index, d
                break

        if free is None:
            raise OverflowError("Table is full")

        # Step 2: if too far, pull empty slot back into neighborhood.
        while distance >= self.H:
            moved = False

            for back in range(self.H - 1, 0, -1):
                candidate_home = (free - back) % self.m

                # Pick only keys with offset < back.
                candidates = (
                    self._hop[candidate_home]
                    & ((1 << back) - 1)
                )
                if candidates == 0:
                    continue

                lowest = candidates & -candidates
                old_offset = lowest.bit_length() - 1
                source = (candidate_home + old_offset) % self.m

                # Relocate one key into the free slot.
                self._slots[free] = self._slots[source]
                self._slots[source] = _EMPTY

                # Update bitmap of the MOVED KEY'S HOME.
                self._hop[candidate_home] &= ~(1 << old_offset)
                self._hop[candidate_home] |= 1 << back

                # Empty slot moves backward toward the new key's home.
                distance -= back - old_offset
                free = source
                moved = True
                break

            if not moved:
                # Earlier moves preserved all invariants.
                raise OverflowError(
                    "Could not bring empty slot into neighborhood; "
                    "rehash or policy change needed"
                )

        # Step 3: store the new key and mark its offset bit.
        self._slots[free] = (key, value)
        self._hop[home] |= 1 << distance
        self._size += 1

    def remove(self, key):
        index = self._find_slot(key)
        if index is None:
            raise KeyError(key)

        existing_key, value = self._slots[index]
        home = self._home(existing_key)
        offset = (index - home) % self.m

        self._hop[home] &= ~(1 << offset)
        self._slots[index] = _EMPTY
        self._size -= 1
        return value

    def items(self):
        for entry in self._slots:
            if entry is not _EMPTY:
                yield entry

    def __len__(self):
        return self._size
```

### 8.2. Testing a Relocation Matching the Example

To construct predictable test data, define a key class with a controllable hash:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class TestKey:
    name: str
    given_hash: int

    def __hash__(self):
        return self.given_hash


def view_slots(table):
    return [
        "-" if entry is _EMPTY else entry[0].name
        for entry in table._slots
    ]


table = HopscotchMap(capacity=12, neighborhood=4)

A = TestKey("A", 2)
B = TestKey("B", 2)
C = TestKey("C", 4)
D = TestKey("D", 5)
X = TestKey("X", 2)

for key, value in [(A, 10), (B, 20), (C, 30), (D, 40)]:
    table.put(key, value)

assert view_slots(table)[2:7] == ["A", "B", "C", "D", "-"]

table.put(X, 50)
assert view_slots(table)[2:7] == ["A", "B", "X", "D", "C"]

# C moved from slot 4 to slot 6,
# yet is still found via hop[4] bit 2.
assert table.get(C) == 30
assert table.get(X) == 50
assert table._hop[2] & 0b0111 == 0b0111
assert table._hop[4] & 0b0100 == 0b0100

# Removing B requires no tombstone.
assert table.remove(B) == 20
assert not table.contains_key(B)
assert table.get(X) == 50
assert len(table) == 4

# Place a new key with home 2 into newly freed slot 3.
Y = TestKey("Y", 2)
table.put(Y, 60)
assert table.get(Y) == 60
assert len(table) == 5
```

For explanatory clarity, the test inspects `_hop` and `_slots` directly. In a production API, these internal fields are normally encapsulated against external mutation.

### 8.3. Testing a Wrap-Around Neighborhood

```python
wrapped = HopscotchMap(capacity=8, neighborhood=4)

K1 = TestKey("K1", 7)
K2 = TestKey("K2", 7)
K3 = TestKey("K3", 7)

wrapped.put(K1, 1)  # slot 7, offset 0.
wrapped.put(K2, 2)  # slot 0, offset 1.
wrapped.put(K3, 3)  # slot 1, offset 2.

assert view_slots(wrapped)[7] == "K1"
assert view_slots(wrapped)[0] == "K2"
assert view_slots(wrapped)[1] == "K3"
assert wrapped.get(K2) == 2

assert wrapped.remove(K2) == 2
assert not wrapped.contains_key(K2)
assert wrapped.get(K3) == 3
```

If `(home + offset) % m` were replaced by `home + offset` without modulo, the test would go out of bounds or misplace keys whenever home sits near the end of the table.

### 8.4. Testing a Structurally Unplaceable Case

```python
small_H = HopscotchMap(capacity=16, neighborhood=3)

for i in range(3):
    small_H.put(TestKey(f"K{i}", 0), i)

try:
    small_H.put(TestKey("K3", 0), 3)
    assert False, "Must report failure to insert fourth key"
except OverflowError:
    pass

assert len(small_H) == 3
assert sorted(value for _, value in small_H.items()) == [0, 1, 2]
```

The table has `16` slots yet `H = 3`, and every key has home 0. A fourth key with the same home cannot fit in three valid slots. This is a **structural limitation**, not simply a total-capacity error.

## 9. Rehashing and Resizing: Not Every Failure Is Solved by Increasing `m`

A practical implementation typically adopts a fallback policy when insertion cannot place a key inside its neighborhood:

1. **Try building a new table with more slots.**
2. **Recompute homes** for every key under the new capacity.
3. **Re-insert** all entries into the new table under invariant `H`.
4. Swap the new table in as the primary table only after construction succeeds.
5. If it still fails, consider increasing `H` within metadata limits, changing the seed/hash function, or using a fallback mechanism.

### 9.1. Why Can't Old Positions Be Copied Verbatim?

Because:

\[
h_{\text{old}}(k)=hash(k)\bmod m,
\qquad
h_{\text{new}}(k)=hash(k)\bmod m'.
\]

When `m` changes, home positions usually change. Old bitmaps record offsets relative to old homes and no longer match the new layout. Therefore, **rehashing must rebuild both slot placements and bitmaps**, not just copy slots and bit arrays.

### 9.2. Keys Sharing a Home and the Effect of Resizing

If keys have distinct hash codes that merely collide modulo `m`, changing `m` or mixing the hash can separate them effectively.

However, if all of them produce the **exact same raw hash code** and `H` is smaller than the number of keys, changing `m` alone still leaves them at the same home. There is no way to fit more than `H` such keys **inside the same `H`-slot region** under that home formula.

Under deliberate collision inputs, consider a stronger hash algorithm, key validation, hash-flooding defenses, or a fallback collision structure. **Full table** and **exhausted neighborhood** are two distinct failure causes.

### 9.3. Avoiding Table Corruption If Rehash Fails

A careful implementation follows:

```text
rebuild(old_table, new_capacity, new_policy):
    candidate = empty_hopscotch_table(new_capacity, new_policy)

    for each entry (key, value) in old_table:
        if candidate.insert(key, value) fails:
            discard candidate
            return FAILURE

    replace old_table with candidate
    return SUCCESS
```

This leaves the old table intact until the new table finishes building. It temporarily uses extra memory for the candidate table during rehashing, yet prevents half-migrated states when changing capacity or hash policy.

In Section 8's Python code, a failing `put` may already have relocated some existing keys **within the same table**. Those relocations are valid under all invariants so old data remains lookup-safe, though production code may require **operation-level atomicity**, especially in the presence of exceptions or concurrent readers.

## 10. Complexity: Fast Lookup, Potentially Hard Insertion

Let:

- `m`: number of slots.
- `n`: number of stored entries.
- `H`: neighborhood size.
- `W`: bits per machine word; if `H ≤ W`, each home's bitmap fits in one machine word.

Assume hash evaluation, key comparison, slot reads/writes, and bitmap operations cost **constant time** when `H` is fixed and small enough for one machine word.

### 10.1. Lookup and Membership Check

Lookup:

1. Compute `home`.
2. Read `hop[home]`.
3. Inspect each slot matching a 1-bit, at most `H` slots.

Thus worst-case slot-inspection cost is:

\[
T_{\mathrm{find}}=O(H).
\]

If `H` is fixed, this is **O(1) in `n`** in the stated model, regardless of how large `n` grows. Lookup can still inspect up to `H` keys if all share the same home; long keys or costly comparisons can make wall-clock time higher.

Never claim "the entire system always has absolute O(1) lookup" if hashing long keys is non-constant or if the table is rehashing, synchronizing, or paging from disk.

### 10.2. Deletion

Deletion first looks up the key, then clears one bit and frees one slot:

\[
T_{\mathrm{remove}}=O(H)
\]

under the same small-bitmap assumption. No scanning or shifting of subsequent entries like sorted-array deletion is needed, nor are tombstones required in this model.

### 10.3. Insertion

Insertion has several cost sources:

- **Checking for an existing key:** up to O(H) slot checks.
- **Finding the initial empty slot:** may scan forward up to `m` slots.
- **Pulling the empty slot:** each move reduces the gap distance by at least 1; at most O(m) moves in the finite model.
- **Selecting a relocation candidate:** the demo code checks up to `H - 1` candidate homes and uses bitmaps to pick a valid offset.

With O(1) bitmap operations, a conservative upper bound for the demo algorithm is:

\[
T_{\mathrm{insert}}=O(mH)
\]

in the worst case, covering empty-slot scanning and candidate-selection attempts. If `H` is constant, this simplifies to **O(m)**. Without bitmaps—scanning every offset inside each candidate home—the worst-case bound grows higher in `H`.

**There is no guarantee every `put` is O(1).** Under favorable hash distribution and load, insertions usually see few collisions/relocations and small cost, yet quantitative expected/average bounds rely on specific assumptions about the hash function and allocation strategy.

### 10.4. Memory

- `m` slots for data entries: **O(m)**.
- `m` bitmaps, each tracking `H` offsets: **O(mH) bits of metadata** in an ideal bitmap model.
- If `H` is fixed and each bitmap fits in one machine word: metadata uses **O(m)** machine words.
- If `H` exceeds one word, each home may need `ceil(H/W)` words, increasing metadata manipulation and storage costs.
- During rehashing, **old and new tables** may coexist temporarily, raising peak memory.

Storing keys or values as heap objects external to the table also adds their own memory. In Python, `list` stores references and integer bitmaps are runtime-allocated objects with overhead; ideal bit counts do not equal the actual RAM bytes of the Python demo.

### 10.5. Big-O Overview

| Operation | Hopscotch with Small Fixed `H` | Notes |
|---|---|---|
| `get/contains` | O(H), hence O(1) in `n` for fixed `H` | Reads only slots marked in the home's bitmap. |
| `remove` | O(H), hence O(1) in `n` for fixed `H` | Clears bit and frees slot; no tombstones in basic model. |
| `put` when a nearby slot is free | O(H) to check duplicate and write | Finds free slot within H positions of home. |
| `put` in worst case | O(mH) with this lesson's candidate search | May fail due to neighborhood limit even if table is not full. |
| Rehash | Must build new table and re-insert `n` entries | Cost depends on insertion outcomes and new policy; not O(n) worst-case by default. |
| Table memory | O(m) slots + O(mH) metadata bits | For fixed H: O(m) words/slots. |

Memory locality improves because keys sharing a home lie near each other in **slot index**, yet this is a region of up to `H` **buckets**, which does not necessarily fit inside **a single cache line**. Bucket byte size, cache-line width, whether values are external objects, and query patterns all influence performance.

## 11. Comparison with Other Open-Addressing Variants

| Method | Where Can a Key Reside? | How Lookup Works | Notable Cost / Weakness |
|---|---|---|---|
| **Linear probing** | Along `home, home+1, ...` mod m. | Scans sequentially, typically stopping at valid EMPTY. | Can suffer **primary clustering**; deletion needs tombstones or cluster repair. |
| **Quadratic probing** | Along `home + c_1i + c_2i²` mod m. | Repeats the same formula with a probe cap. | Sequence may miss slots; requires compatible formula/capacity pairs. |
| **Double hashing** | Along `home + i·step` mod m. | Steps by second hash; needs `gcd(step, m) = 1` for full cycle. | Poor secondary step skips poorly; load and tombstones still affect probes. |
| **Robin Hood hashing** | Relocates entries to balance probe distances, favoring farther keys. | Follows variant rules and matching metadata. | Tracks distance/probe paths; lacks hopscotch's hard `H` neighborhood bound. |
| **Hopscotch hashing** | **Only within `H` slots from home**, per neighborhood rule. | Home bitmap marks offsets holding its keys. | Lookup bounded by H, yet insertion may relocate many keys and fail locally. |
| **Separate chaining** | Nodes/pairs reside in a bucket or auxiliary list at home. | Searches inside bucket without open-addressing neighborhood cap. | Node/bucket overhead, locality, and bucket length govern cost. |

Key difference from **Robin Hood hashing**: Robin Hood shifts positions to equalize probe distances via "farther-traveled entry gets priority," whereas hopscotch enforces **every key stays within a bounded neighborhood** and uses bitmaps to accelerate home lookups. Both can relocate keys on insertion, yet **their invariants, search mechanisms, and failure modes differ**.

## 12. Practical Performance and Concurrency Issues

Hopscotch hashing draws interest because small neighborhoods can improve cache access patterns and bound lookup positions. Still, a practical design must evaluate:

### 12.1. Load Factor

Let `α = n / m`. As `α` increases:

- Free slots near home become scarcer.
- Insertions may search farther for an empty slot.
- Relocation chains may grow longer.
- Probability of failing to pull an empty slot into the neighborhood rises.

Do not assume a single "universally safe" load number across all hash functions, `H` sizes, and input distributions. Measure insertion failure rates, relocation counts, and latencies under representative loads.

### 12.2. Size of `H`

Small `H`:

- Compact bitmap.
- Lookup checks fewer slots.
- Harder to fit multiple keys sharing a home; insertions may fail sooner.

Large `H`:

- More room for placement and relocation.
- Lookup may inspect more slots.
- Larger bitmap; exceeding one machine word increases metadata cost.

Thus `H` is a **design parameter**, not something where larger is always better.

### 12.3. Reference Aliasing and Key Mutation

If a table stores mutable key objects, modifying attributes affecting `hash` or `==` after insertion breaks alignment between homes and bitmaps. Require keys with immutable hash/equality while stored, or provide a key-update API that removes under the old key and re-inserts under the new key.

Similarly, moving a `(key, value)` pair between slots **changes its physical index**, so any external index pointing directly to slots must be updated or avoid relying on slot addresses. The value object itself can remain the same object if only references move.

### 12.4. Concurrent Reads and Writes

The Python demo suits only sequential execution. In multithreaded systems:

- One thread may read `hop[h]` while another moves an entry and flips bits.
- Observing an updated bitmap before the slot data finishes writing can yield corrupted reads.
- Concurrent deletes and inserts can race over empty slots or home bitmaps.
- Appropriate locking, version counters, atomic operations, and language memory ordering are required.

**Never assume "bitmaps make it automatically thread-safe."** A concurrent hopscotch design requires its own correctness proof (such as linearizability of operations) and memory-safety verification. Those mechanisms lie outside this lesson's sequential implementation.

### 12.5. Hash Tables Are Not Always the Best Structure

- Need ordered keys and range queries: **balanced search trees** or **sorted arrays** are usually better.
- Need append-at-end and indexed access: **dynamic arrays** fit better than hash maps.
- Need LIFO or FIFO behavior: **stacks/queues** provide clearer contracts, even if backed by arrays or linked lists.
- Need to extract minimum/maximum priority elements: **heaps** fit better because hash tables do not maintain min/max order naturally.
- In **graphs**, hash sets/maps are great for visited sets or mapping ID → vertex, while adjacency lists, adjacency matrices, and queues/stacks still keep their own roles.

## 13. Common Mistakes When Implementing Hopscotch Hashing

1. **Confusing neighborhood size with total slots.** `H` is the valid slot window **per home**, not total table capacity.
2. **Marking merely "slot is occupied" without checking home ownership.** Bitmap `hop[h]` must mark only entries **hashing to `h`**, not every occupied slot in the window.
3. **Forgetting modulo when wrapping past the end of the table.** `home = 10`, `H = 4`, `m = 12` gives neighborhood `10, 11, 0, 1`.
4. **Inserting a new key directly into an empty slot farther than `H`.** That breaks the invariant and hides the key from `find`.
5. **Relocating an existing entry outside its own neighborhood.** Always verify distance relative to **the moved entry's own home**.
6. **Updating a slot while forgetting to update its bitmap.** Data and bits must match; one wrong bit makes lookups miss keys.
7. **Relocating entries using the new key's home by mistake.** Every entry has its own home; never assume all keys in a region share one home.
8. **Forgetting to check for duplicate keys before inserting.** Maps/sets would gain duplicates, corrupting `size` and `get`.
9. **Keeping linear probing's "stop on EMPTY" rule.** With hopscotch bitmaps, an empty slot can sit between two set offset bits.
10. **Using tombstones needlessly, or deleting without clearing the bit.** In this model, deletion clears both the slot **and** the home's bit.
11. **Treating every insertion failure as a full table.** A neighborhood can run out of valid placements even with many EMPTY slots elsewhere.
12. **Thinking resize always fixes hash collisions.** Keys with the exact same raw hash still share a home after changing `m`.
13. **Omitting step bounds when searching for empty slots or relocating.** Circular tables can loop if `m` and distances are unchecked.
14. **Confusing O(1) lookup with O(1) for every operation.** Lookup is bounded by `H`, while insertion can scan and move many slots.
15. **Assuming `H` buckets always fit in one cache line.** Neighborhood size counts **buckets**, not cache-line bytes.
16. **Ignoring concurrency, exceptions, and reference lifetimes.** Sequential updates across a bitmap and physical slot are not automatically atomic.

## 14. Self-Check

**Question 1.** A table has `m = 12`, `H = 4`, and a key has home 10. Which slots lie in its neighborhood?

**Answer:** `10, 11, 0, 1`. Compute `(10 + d) mod 12` for `d = 0, 1, 2, 3`.

**Question 2.** Key `A` has home 2 and resides at slot 4. Which bit in `hop[2]` should be set?

**Answer:** The bit for offset `dist(2, 4) = 2`. Set `1 << 2` (binary `0100` in a four-bit window).

**Question 3.** Slot 4 lies inside home 2's neighborhood yet holds a key whose home is 4. Should `hop[2]` have bit 2 set?

**Answer:** No. Bitmap `hop[2]` marks only slots holding **keys with home 2**. Slot 4 is marked in `hop[4]` at the appropriate offset for its actual key.

**Question 4.** A table with `H = 4` holds `A`, `B` with home 2 at slots 2, 3; `C` with home 4 at slot 4; `D` with home 5 at slot 5; slot 6 is empty. How can `X` with home 2 be inserted?

**Answer:** Move `C` from slot 4 to 6 since `dist(4, 6) = 2 < 4`, update `hop[4]` from bit 0 to bit 2, then place `X` at slot 4 and set bit 2 in `hop[2]`.

**Question 5.** Why can a relocation step in the algorithm never push the empty slot farther from the new key's home?

**Answer:** A candidate at offset `old < back` moves into the empty slot at offset `back` from its own home. The hole moves to the source slot, advancing backward toward the new key's home by `back - old ≥ 1` steps. The distance decreases by a positive integer each step.

**Question 6.** Are tombstones needed after deleting a key in bitmap-based hopscotch hashing?

**Answer:** Not in the basic design: clear the home's bit for the deleted slot and set the slot to EMPTY. Lookup checks offsets marked in the bitmap and does not stop prematurely at empty gaps.

**Question 7.** Why can a 100-slot table with `H = 3` still fail to store four distinct keys sharing the same home under this lesson's invariant?

**Answer:** Four keys require four distinct slots, whereas that home's neighborhood contains only three valid positions. Space runs out inside that neighborhood regardless of empty slots elsewhere.

**Question 8.** When looking up an absent key, at most how many slots are inspected via the bitmap?

**Answer:** At most `H` physical slots, and specifically only offsets with a 1-bit in `hop[home]`. When `H` is a small constant and hash/equality are O(1), slot-inspection cost is O(1) in table size.

**Question 9.** If insertion must scan far for an empty slot and move many keys, can we claim `put` is O(1) worst-case?

**Answer:** No. It may scan O(m) slots and perform multiple relocations with candidate searches; the demo's worst-case bound is O(mH) assuming constant-time bitmap ops.

**Question 10.** When resizing from `m = 12` to `m = 24`, can we preserve old entry indices and old bitmaps unchanged?

**Answer:** No. `hash(key) mod m` can change, so keys must be re-inserted into the new table, rebuilding both slot placements and home bitmaps.

**Question 11.** Can hopscotch skip equality checks if two keys share the same home?

**Answer:** No. Two distinct keys can share a hash/home; the algorithm must compare actual keys to distinguish updating an existing key from inserting a new one.

**Question 12.** Why can a structure whose lookups are capped at `H` slots still struggle at high load?

**Answer:** High load makes empty slots near home scarce and valid relocations harder to find. Insertions can slow down or fail locally; bounded lookup length does not eliminate update cost.

**Question 13.** Why cannot hopscotch hashing replace a balanced search tree for range queries?

**Answer:** Hopscotch organizes keys by hash rather than maintaining key order. Balanced trees locate order bounds and traverse a range in O(log n + k) when returning `k` results.

## Summary

- **Hopscotch hashing** keeps each key within a **circular neighborhood of `H` consecutive slots** from `home = hash(key) % m`.
- **`hop[home]` is a bitmap of offsets holding keys with that exact home**. Lookup inspects only marked slots, at most `H` positions; for small fixed `H`, slot accesses are O(1) in `n`.
- When no empty slot lies near home, the algorithm **relocates existing entries while keeping them inside their own neighborhoods**, pulling an empty slot closer to the new key's home. When impossible, handle failure via rehashing or a fallback policy.
- **Deletion generally needs no tombstones in the basic bitmap model:** remove the entry and clear its corresponding bit, because lookups do not halt at intermediate EMPTY slots.
- **Insertion is not guaranteed O(1) worst-case**, even with fast lookups. Evaluate hash collisions, load, `H` size, relocation overhead, bitmap memory, and concurrency requirements before choosing this variant.
