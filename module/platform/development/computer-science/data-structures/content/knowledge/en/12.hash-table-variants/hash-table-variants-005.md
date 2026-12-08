# Robin Hood Hashing and Balancing Probe Distances

Suppose two keys collide in a hash table that stores elements directly inside an array. The first key has already traveled three slots past its ideal hash position, whereas the second key just arrived at the slot being inspected and has not traveled far. If one key must give up the spot, which one should take priority?

**Robin Hood hashing** chooses an intriguing rule: **the key being inserted with a larger probe distance takes priority for the slot**, while the resident key with a smaller distance must continue looking for a spot. Like "taking from the rich to give to the poor," the algorithm strives to **balance the search path lengths of keys**, rather than letting some keys get pushed very far away.

This lesson belongs to the **Hash Table Variants** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, emphasizing invariants, operations, and time/space complexity to pick suitable structures. Here we examine **linear probing combined with the Robin Hood rule**, distance computation, insert–lookup–delete operations, performance trade-offs, and conditions for preserving correctness.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **hash code**, **home bucket**, **probe sequence**, and **probe distance**.
2. Explain when Robin Hood hashing **swaps the inserted key with the resident key**, and why a hash collision alone is not enough to trigger a swap.
3. Trace insertions step by step in a table using **linear probing** and compute **DIB (Distance to Initial Bucket)**.
4. Write a search algorithm capable of **early stopping** when the search key's probe distance exceeds the resident key's distance, under appropriate invariants.
5. Perform **backward-shift deletion** without creating holes that break probe chains.
6. Analyze expected cost, worst case, load factor, key-movement cost, and memory/cache considerations.
7. Implement a simple Robin Hood table in Python and verify it with colliding test cases.

## 2. Review: Collisions and Linear Probing

A **hash table** maps a key `k` to an initial slot via a hash function. For analysis, assume the table has `m > 0` slots numbered `0` to `m - 1`, and a key's first preferred slot is:

\[
\boxed{h(k)=\operatorname{hash}(k)\bmod m.}
\]

If slot `h(k)` already holds another key, a **table-slot collision** occurs. In **open addressing**, keys are stored directly in the table's slots; the program probes an alternative sequence of slots instead of maintaining a separate node list per bucket.

With **linear probing**, the probe sequence is:

\[
\boxed{p(k,d)=(h(k)+d)\bmod m,\qquad d=0,1,\ldots,m-1.}
\]

Here `d` is the number of steps taken from the home slot. For example, with `m=7`, a key with `h(k)=5` tries slots:

```text
d =       0   1   2   3   4   5   6
index =   5   6   0   1   2   3   4
          └──── wraps modulo 7 ──────┘
```

With **standard linear probing**, upon encountering an occupied slot, the inserted element moves on to the next empty slot; **it never swaps with existing keys**. Robin Hood hashing keeps this linear probing order, yet adds a **position-swapping rule** to redistribute how far each key must travel.

**Important:** in the examples and code of this lesson, keys are integers, so `h(k)=k\bmod m` is used purely as a simple hash function for easy calculation. In real applications, hash quality, key distribution, and resistance to collision-inducing inputs must be evaluated separately.

## 3. What Is Probe Distance (DIB)?

Suppose key `k` has home bucket `h(k)`, yet is currently stored at slot `i` in a table using linear probing. **DIB (Distance to Initial Bucket)**, also called **probe distance** or **displacement**, is calculated as:

\[
\boxed{\operatorname{DIB}(k,i)=(i-h(k)+m)\bmod m.}
\]

With `0\le i,h(k)<m`, this modulo expression yields a value in `[0, m - 1]`. If the key sits right in its home slot, `DIB = 0`. If it had to move one slot further, `DIB = 1`; if probing wrapped around the end of the array, the formula remains accurate.

Example for `m=7`:

| Key | Home `h(k)` | Stored Slot `i` | DIB |
|---|---:|---:|---:|
| `A` | 2 | 2 | 0 |
| `B` | 2 | 4 | 2 |
| `C` | 5 | 0 | 2 |
| `D` | 6 | 1 | 2 |
| `E` | 3 | 3 | 0 |

For `C`, `(0-5+7)\bmod7=2`: the key tried slot `5`, then `6`, then landed at `0`. "Distance" here means **number of probe steps**, not byte offset or hash function calls.

### Probe Distance Differs from Slots Read

If a key is found at `DIB = d` by probing sequentially from home, the lookup may read **`d + 1` slots**, because it also checks the home slot (`d = 0`). When benchmarking, specify what is measured:

- **DIB / displacement**: steps away from home.
- **Probe count**: slots inspected during an operation.
- **Key comparisons**: can be fewer than probes if hash metadata filters candidates.
- **Moves / swaps**: occur during inserts and deletes, distinct from probe count.

In this lesson, `DIB` always means the **probe distance from home to the slot under consideration**.

## 4. Robin Hood Intuition: Whoever Traveled Farther Gets Priority

Suppose a new key `x` is searching for a slot in the table. At slot `i`, we have:

- `d_x = DIB(x, i)`: steps `x` had to travel to reach this slot.
- `y`: the key currently occupying slot `i`.
- `d_y = DIB(y, i)`: steps `y` has already traveled from its own home.

**Robin Hood Rule:**

\[
\boxed{\text{If }d_x>d_y,\ \text{place }x\text{ in slot }i\text{ and carry }y\text{ onward}.}
\]

If `d_x\le d_y`, keep `y` in place and advance `x` to the next slot.

```text
Key being inserted x: DIB = 3
Current slot holds y: DIB = 1

Before:
... [ y / DIB 1 ] ...
          ▲
          x arrives, DIB 3

After:
... [ x / DIB 3 ] ...
          y becomes the carried key
          and tries the next slot with incremented DIB
```

The "poor" key is the one **pushed farther from its home**; the "rich" key is the one **still close to home**. Swapping helps the new key avoid traveling farther, at the cost of increasing the resident key's probe distance.

When both distances are equal, e.g. `d_x = d_y = 2`, the simplest policy is **not to swap**, letting the carried key move on. Different tie-breaking policies can be designed, provided they are applied consistently whenever they affect algorithm behavior.

**Never swap merely because two keys share the same hash or home bucket.** What decides the swap is **comparing their current probe distances**, after confirming the keys are not already equal.

## 5. Step-by-Step Example with Capacity 7

To trace clearly, use a table of size `m = 7` and integer keys. Labels `A`, `B`, `C`, `D`, `E` in the example are **illustrative labels**, while actual keys are the integers below:

| Label | Integer Key | Home = key `% 7` |
|---|---:|---:|
| A | 9 | 2 |
| B | 10 | 3 |
| C | 16 | 2 |
| D | 23 | 2 |
| E | 11 | 4 |

Insert in order `A, B, C, D, E`, assuming the table does not resize yet.

### Step 1 — Insert A and B

`A` has home `2`, so it sits at slot `2` with `DIB = 0`. `B` has home `3`, so it sits at slot `3` with `DIB = 0`.

```text
index:     0     1       2       3      4     5     6
         ┌─────┬─────┬───────┬───────┬─────┬─────┬─────┐
slot:    │     │     │ A:0   │ B:0   │     │     │     │
         └─────┴─────┴───────┴───────┴─────┴─────┴─────┘
                         notation A:0 = A with DIB 0
```

### Step 2 — Insert C, Seeing the New Key Is "Poorer"

`C` has home `2`:

1. At slot `2`, `C` has `DIB = 0` and `A` has `DIB = 0`: no swap.
2. At slot `3`, `C` has `DIB = 1`, while `B` has `DIB = 0`.
3. Since `1 > 0`, `C` takes slot `3`; carry `B` to slot `4` and place `B` with `DIB = 1`.

```text
index:     0     1       2       3       4     5     6
slot:      ·     ·      A:0     C:1     B:1    ·     ·
```

Compared to standard linear probing, `C` received a closer slot; `B` yielded its original slot even though `B` arrived earlier.

### Step 3 — Insert D, Continuing to Balance

`D` also has home `2`:

1. Slot `2`: `DIB(D) = 0`, `DIB(A) = 0`, keep `A`.
2. Slot `3`: `DIB(D) = 1`, `DIB(C) = 1`, keep `C`.
3. Slot `4`: `DIB(D) = 2`, `DIB(B) = 1`, so **swap**.
4. Place `D` at slot `4` with `DIB = 2`; carry `B` to slot `5` with `DIB = 2`.

```text
index:     0     1       2       3       4       5     6
slot:      ·     ·      A:0     C:1     D:2     B:2    ·
```

### Step 4 — Insert E

`E` has home `4`:

- Slot `4`: `DIB(E) = 0`, meets `D` with `DIB = 2`, no swap.
- Slot `5`: `DIB(E) = 1`, meets `B` with `DIB = 2`, no swap.
- Slot `6` is empty: place `E` with `DIB = 2`.

Finished table:

| Slot Index | Key | Label | Home | DIB |
|---:|---:|---|---:|---:|
| 0 | — | — | — | — |
| 1 | — | — | — | — |
| 2 | 9 | A | 2 | 0 |
| 3 | 16 | C | 2 | 1 |
| 4 | 23 | D | 2 | 2 |
| 5 | 10 | B | 3 | 2 |
| 6 | 11 | E | 4 | 2 |

```text
index:       0      1       2       3       4       5       6
           ┌──────┬──────┬───────┬───────┬───────┬───────┬───────┐
table:     │  ·   │  ·   │  A:0  │  C:1  │  D:2  │  B:2  │  E:2  │
           └──────┴──────┴───────┴───────┴───────┴───────┴───────┘
```

The stored keys have DIB values `0, 1, 2, 2, 2`. All five keys remain present; no key was lost during swaps.

## 6. Comparison with Standard Linear Probing

With the same insertion order `A, B, C, D, E` and same homes, without swapping, standard linear probing gives:

| Label | Home | Slot in Standard Linear Probing | Standard DIB | Slot in Robin Hood | Robin Hood DIB |
|---|---:|---:|---:|---:|---:|
| A | 2 | 2 | 0 | 2 | 0 |
| B | 3 | 3 | 0 | 5 | 2 |
| C | 2 | 4 | 2 | 3 | 1 |
| D | 2 | 5 | 3 | 4 | 2 |
| E | 4 | 6 | 2 | 6 | 2 |

Two distance sequences:

```text
Standard linear probing: 0, 0, 2, 3, 2
Robin Hood:              0, 2, 1, 2, 2
```

In this example, **both have a total DIB of 7**, giving the same average DIB `7 / 5 = 1.4`. However, the **maximum DIB** drops from `3` to `2`; the distances become more uniform.

This is the key intuition behind Robin Hood hashing: **prioritize reducing large disparities among probe chains**. It does not promise that **total probes or average time decrease on every dataset**. Insertions can incur extra swaps; benefits typically show up in **probe distance distribution, variance, and tail lengths**, depending on load and implementation.

### Why Balance Instead of Always Favoring Earlier Inserts?

In standard linear probing, a later key can be pushed very far solely because earlier keys claimed the front slots, even while those earlier keys sit very close to their own homes. Robin Hood lets the far-displaced key **reclaim a better slot** by moving a key that currently enjoys a distance advantage onward.

When many keys have large distances, successful lookups for them must read many slots. Reducing distance variance can help **curb unusually long searches**, though every swap adds work during insertion.

## 7. General Insertion Algorithm

In an open-addressing table, a carried key must always carry **its corresponding value**, not just the key alone. Swapping keys without swapping values corrupts the key–value mapping even if all keys remain present.

The pseudocode below describes **inserting a new key known not to exist yet**:

```text
insert_new(key, value):
    require table has at least one EMPTY slot
    candidate_key = key
    candidate_value = value
    i = home(candidate_key)

    repeat at most capacity times:
        if slot[i] is EMPTY:
            slot[i] = (candidate_key, candidate_value)
            size += 1
            return

        resident = slot[i]
        candidate_distance = dib(candidate_key, i)
        resident_distance = dib(resident.key, i)

        if candidate_distance > resident_distance:
            swap(candidate_key, slot[i].key)
            swap(candidate_value, slot[i].value)

        i = (i + 1) mod capacity

    report table full or invariant broken
```

**The precondition "new key does not already exist" is critical.** Attempting to run a swapping insertion loop with a key already present before locating the old copy can **swap keys before reaching the duplicate**, violating uniqueness. In a simple implementation, call `find` first to check for the key:

- Key found: update its **value** in place; `size` stays unchanged.
- Key not found: run `insert_new` to place the new pair.

Many optimized libraries combine duplicate checking and insertion in a single pass using extra metadata/state, but must prove invariants are preserved. Separating the two steps makes academic examples easier to verify.

### Invariants During Insertion

1. Occupied slots never turn empty during swaps.
2. On every swap, the **key–value pair** in the slot and the carried pair are exchanged completely.
3. The displaced resident continues probing from the **next slot**, never restarting from its home.
4. The carried key's distance is computed relative to **its own home**, not the initial key's home.
5. The table must have at least one empty slot or resize beforehand so the loop terminates.

## 8. Lookup and the Early-Stopping Condition

In standard linear probing, searching for a key `q` starts at `h(q)` and continues until:

- Finding the matching key, or
- Hitting a **truly empty** slot that never held an element breaking the probe chain (in a tombstone-free table).

Robin Hood hashing adds a very useful condition. Suppose we are looking up `q` at slot `i`:

- `d_q = DIB(q, i)`.
- `r` is the key sitting at slot `i` and `d_r = DIB(r, i)`.

If `q \ne r` and:

\[
\boxed{d_q>d_r,}
\]

we can **conclude `q` cannot appear farther along the same probe sequence** and stop searching.

### Intuitive Argument

If `q` had actually been inserted under the Robin Hood algorithm and sat **after** slot `i`, then when `q` passed through slot `i` with distance `d_q` strictly greater than resident `r`'s distance `d_r`, it would have **taken over** the resident's slot and pushed `r` onward. Seeing a resident with a smaller DIB still occupying this slot signals that **`q` cannot lie ahead** in a table preserving Robin Hood invariants.

In practice, subsequent swaps and backward shifts may occur; valid insert/delete logic must preserve this lookup condition. It **must not be blindly applied** to standard linear probing or tables with tombstones without redesigning lookup logic.

### Early-Stopping Example on Section 5's Table

Search for an absent key, `q = 17`, with `h(q) = 17 \bmod 7 = 3`:

| Slot | Resident Key | Resident DIB | `q`'s DIB at Slot | Decision |
|---:|---|---:|---:|---|
| 3 | C | 1 | 0 | Continue since `0 ≤ 1` |
| 4 | D | 2 | 1 | Continue since `1 ≤ 2` |
| 5 | B | 2 | 2 | Continue since `2 ≤ 2` |
| 6 | E | 2 | 3 | **Stop: `3 > 2`** |

There is no need to read slot `0`, which is empty. **Early stopping can reduce probes on unsuccessful lookups**, especially when clusters are balanced by Robin Hood.

### Lookup Pseudocode

```text
find(key):
    i = home(key)

    for distance from 0 to capacity - 1:
        if slot[i] is EMPTY:
            return NOT_FOUND

        resident = slot[i].key
        if resident == key:
            return FOUND_AT(i)

        if distance > dib(resident, i):
            return NOT_FOUND

        i = (i + 1) mod capacity

    return NOT_FOUND
```

The loop is capped at `capacity` steps so it cannot loop forever if the table is full or state is corrupted. Checking **key equality before the early-stop check** keeps search semantics clear.

## 9. Why Can Directly Clearing a Deleted Slot Break Lookups?

Suppose in our example table `A, C, D, B, E`, we want to delete key `C` at slot `3`. If we simply set slot `3` to `EMPTY`, a lookup for `D` (home `2`) will:

1. Read slot `2` holding `A` — not a match.
2. Read slot `3` and see `EMPTY`.
3. Stop and report `D` is absent, **even though `D` is still in slot `4`**.

```text
Wrong if deleting C leaves an immediate gap:
index:       2       3       4       5       6
             A       ·       D       B       E
home(D)=2  ────────▶ hits EMPTY before reaching D
```

In open addressing, slots along a **probe path** are part of the lookup invariant. Thus deleting an entry cannot always just "mark the slot empty" without fixing neighboring entries.

Two common approaches:

- **Tombstones:** mark "deleted, yet probe chains continue past here"; lookup must not treat tombstones as truly empty. Requires dedicated rules for inserts, lookups, reuse, and occasional shrinking/rehashing.
- **Backward-shift deletion:** shift subsequent keys **one slot backward** when valid to fill the gap, restoring a hole-free cluster.

This lesson's example uses **backward-shift deletion**, because it pairs cleanly with early-stopping lookup in tombstone-free Robin Hood tables.

## 10. Deletion via Backward Shift: Step by Step

Delete `C` at slot `3` in the table:

```text
index:       0    1     2     3     4     5     6
             ·    ·    A:0   C:1   D:2   B:2   E:2
```

After deleting `C`, we have a **hole** at slot `3`. Inspect subsequent slots one by one:

1. Slot `4` holds `D` with `DIB = 2 > 0`. Shift `D` back to slot `3`; `DIB(D)` drops from `2` to `1`. Hole moves to slot `4`.
2. Slot `5` holds `B` with `DIB = 2 > 0`. Shift `B` to slot `4`; DIB drops to `1`. Hole is at slot `5`.
3. Slot `6` holds `E` with `DIB = 2 > 0`. Shift `E` to slot `5`; DIB drops to `1`. Hole is at slot `6`.
4. Slot `0` is empty. Set slot `6` to `EMPTY` and stop.

```text
Before:
index:     0   1    2     3     4     5     6
           ·   ·   A:0   C:1   D:2   B:2   E:2

After deleting C and backward shifting:
index:     0   1    2     3     4     5     6
           ·   ·   A:0   D:1   B:1   E:1    ·
```

Now `D` is still reached from home `2` via slot `3`; `B` from home `3` via slot `4`; `E` from home `4` via slot `5`. No empty gap remains along any of these keys' search paths.

### When Does Backward Shifting Stop?

When the next slot:

- Is **empty**, so there is no key to shift back; or
- Holds a key with **`DIB = 0`**, meaning it already sits at its own home. That key must not be pulled one slot backward, because doing so would place it **ahead of its home on the probe ring** and break lookups for that key.

Pseudocode:

```text
erase_at(index):
    hole = index

    loop:
        next = (hole + 1) mod capacity

        if slot[next] is EMPTY:
            slot[hole] = EMPTY
            break

        if dib(slot[next].key, next) == 0:
            slot[hole] = EMPTY
            break

        slot[hole] = slot[next]  // Move entire key-value pair.
        hole = next

    size -= 1
```

In a table where duplicate keys update in place, locate the exact slot to delete **before** calling `erase_at`. This algorithm assumes **no tombstones**, uses linear probing, and assumes existing keys obey Robin Hood invariants.

## 11. Python Implementation: Fixed-Capacity Robin Hood Map

The code below stores **integer keys** and **arbitrary values**. It uses fixed capacity to keep focus on swapping and backward shifting; when full, adding a new key raises `OverflowError` instead of auto-resizing.

To avoid confusing `None` values with empty slots, the table uses a private sentinel `_EMPTY`. Keys accept true `int` only (excluding `bool`, even though `bool` subclasses `int` in Python).

```python
_EMPTY = object()


class RobinHoodMap:
    def __init__(self, capacity):
        if capacity <= 0:
            raise ValueError("capacity must be > 0")
        self.capacity = capacity
        self.keys = [_EMPTY] * capacity
        self.values = [None] * capacity
        self.size = 0

    def _require_key(self, key):
        if type(key) is not int:
            raise TypeError("This example accepts int keys only")

    def _home(self, key):
        return key % self.capacity

    def _dib(self, key, index):
        return (index - self._home(key)) % self.capacity

    def _find_index(self, key):
        self._require_key(key)
        index = self._home(key)

        for distance in range(self.capacity):
            resident = self.keys[index]
            if resident is _EMPTY:
                return None

            if resident == key:
                return index

            if distance > self._dib(resident, index):
                return None  # Robin Hood early-stopping lookup.

            index = (index + 1) % self.capacity

        return None

    def get(self, key, default=None):
        index = self._find_index(key)
        return default if index is None else self.values[index]

    def contains(self, key):
        return self._find_index(key) is not None

    def put(self, key, value):
        self._require_key(key)
        existing = self._find_index(key)
        if existing is not None:
            self.values[existing] = value  # Update, do not add entry.
            return

        if self.size == self.capacity:
            raise OverflowError("Table is full")

        carried_key, carried_value = key, value
        index = self._home(carried_key)

        for _ in range(self.capacity):
            resident = self.keys[index]

            if resident is _EMPTY:
                self.keys[index] = carried_key
                self.values[index] = carried_value
                self.size += 1
                return

            if self._dib(carried_key, index) > self._dib(resident, index):
                self.keys[index], carried_key = carried_key, resident
                self.values[index], carried_value = (
                    carried_value,
                    self.values[index],
                )

            index = (index + 1) % self.capacity

        raise RuntimeError("No empty slot found: invariant violated")

    def delete(self, key):
        index = self._find_index(key)
        if index is None:
            raise KeyError(key)

        removed_value = self.values[index]
        hole = index

        while True:
            nxt = (hole + 1) % self.capacity
            next_key = self.keys[nxt]

            if next_key is _EMPTY or self._dib(next_key, nxt) == 0:
                self.keys[hole] = _EMPTY
                self.values[hole] = None
                break

            self.keys[hole] = next_key
            self.values[hole] = self.values[nxt]
            hole = nxt

        self.size -= 1
        return removed_value

    def snapshot(self):
        """Inspect physical slots for educational tracing."""
        result = []
        for i, key in enumerate(self.keys):
            if key is _EMPTY:
                result.append((i, None, None))
            else:
                result.append((i, key, self._dib(key, i)))
        return result


table = RobinHoodMap(7)
for key, label in [(9, "A"), (10, "B"), (16, "C"),
                   (23, "D"), (11, "E")]:
    table.put(key, label)

print(table.snapshot())
# [(0,None,None), (1,None,None), (2,9,0), (3,16,1),
#  (4,23,2), (5,10,2), (6,11,2)]

print(table.get(10))       # B
print(table.contains(17))  # False: stops early at slot 6.

table.put(10, "B-new")      # Overwrite value of same key.
print(table.size)           # 5, unchanged.
print(table.get(10))        # B-new

print(table.delete(16))     # C
print(table.snapshot())
# [(0,None,None), (1,None,None), (2,9,0), (3,23,1),
#  (4,10,1), (5,11,1), (6,None,None)]
```

### What the Example Guarantees

- Keys are mapped via `key % capacity`, easy to compute per slot.
- `_find_index` checks duplicate keys via equality; `put` **never inserts duplicate copies of an existing key**.
- During swaps, both `key` and `value` are exchanged to keep the mapping intact.
- `delete` uses backward shift, with no tombstones.
- `get` accepts a `default` parameter; since values may be `None`, use `contains` to distinguish "present with value None" from "absent."
- Code runs in a single-threaded model and is not thread-safe under concurrent mutations.

**Limitations:** this is not a full hash table library. It lacks resizing, SIMD/hash-fingerprint optimizations, custom allocators, C++-style exception safety, or real-time guarantees. It restricts keys to `int` to avoid handling custom key hash/equality contracts in an introductory example.

## 12. Invariants to Check After Every Operation

Beyond the general map invariant "each key appears at most once," tombstone-free Robin Hood hashing must preserve:

1. **Every key has a valid home:** `0 \le h(k) < m`.
2. **Accurate DIB:** `DIB(k, i)` matches the key's current physical slot.
3. **Unbroken probe path:** from home to the slot holding a key, no `EMPTY` slot appears before that key.
4. **Valid early-stopping condition:** if search key `q` has not been seen by slot `i` and `DIB(q, i) > DIB(resident, i)`, then `q` cannot appear later along the same probe chain.
5. **Swaps keep key–value pairs together:** never move a key without its value.
6. **Deleted entries leave no duplicates:** backward shift updates sequentially until reaching an empty slot or a resident with `DIB = 0`.
7. **Consistent count:** `size` equals the number of slots holding real keys, `0 \le size \le m`.

Do not mistake the invariants for "the DIB array must always increase monotonically from left to right across the whole array." Since keys have **different homes**, DIB values can drop between clusters or across segments, and correctness rests on the **insert/find/delete rules**, not a naive global monotonicity rule across adjacent slots.

### Checking by Re-finding Every Key

During development, you can iterate through every occupied slot, confirm `find(key)` returns that exact index, and verify `size` matches the occupied count. This is an **`O(m)` or heavier check**, useful for debugging but not meant to run after every production operation when high throughput is required.

## 13. Load Factor Strongly Affects Probe Distance

Let `n` be the number of stored keys and `m` be the table capacity. **Load factor**:

\[
\boxed{\alpha=\frac{n}{m}},\qquad 0\le\alpha\le1.
\]

In open addressing, as `\alpha` approaches `1`, few empty slots remain. A new key must traverse many occupied slots, and unsuccessful searches must inspect many positions before concluding absence.

Robin Hood hashing **does not create more empty slots**. It only changes **which element stays in which slot** to narrow the variance in probe paths. Load factor still requires active management:

- When `\alpha` is low, collisions are sparse; differences between Robin Hood and plain linear probing are typically minor.
- As `\alpha` grows, distance balancing helps more, yet insertions also perform more swaps.
- When the table is full (`\alpha = 1`), no **new key** can be inserted without growing capacity or rejecting.

Real implementations usually pick a **load threshold** below `1` to grow the array. The exact threshold depends on design, memory, latency, and access patterns; do not treat one fixed ratio as mandatory for every Robin Hood table.

## 14. Complexity: Do Not Confuse Expected Case with Worst Case

Let `m` be slots and `n` be keys. With a well-distributed hash, load kept below an appropriate threshold, and `O(1)` key hashing/comparison, we typically expect:

| Operation | Typical Cost Under Favorable Conditions | Worst Case |
|---|---|---|
| Lookup existing key | Typically near `O(1)`, probe count depends on load | `O(m)` |
| Lookup absent key | Typically near `O(1)`; can stop early | `O(m)` |
| Insert new key with space available | Typically near `O(1)` probes/moves under suitable assumptions | `O(m)` |
| Update value of existing key | Must find key, then write value `O(1)` | `O(m)` to locate |
| Delete with backward shift | Find key then shift affected entries | `O(m)` |
| Rehash / grow capacity | Must re-place keys into new table | `O(n)` key placements under suitable assumptions |

Labels like **"typically near `O(1)`"** reflect **expected/typical behavior under assumptions**, not a guarantee that every operation runs in `O(1)`. A long collision cluster, poor hash, or adversarial input can push operations to `O(m)`. When `m = \Theta(n)`, that worst case is also `O(n)`.

### What Does Robin Hood Actually Optimize?

Robin Hood hashing aims to **reduce probe distance variance** and curb outliers pushed abnormally far compared to other keys. It does **not** automatically guarantee:

- Every `get` is faster than standard linear probing.
- Fewer bytes are allocated.
- Faster insertions, since insertions may perform multiple swaps.
- `O(1)` worst-case lookup even when nearly full.
- Never needing to rehash.

In Section 6's example, **average DIB was identical** while **maximum DIB dropped**. That is a concrete illustration of "balancing," not proof that every table gets the exact same average or the same improvement.

### Measuring Benchmarks Fairly

When benchmarking variants, measure separately:

1. Average probe count and high percentiles (`p95`/`p99`) for **successful lookups**.
2. Probe count for **unsuccessful lookups**.
3. Number of swaps/pair moves during **insert**.
4. Number of slots shifted backward during **delete**.
5. Actual load factor, resize counts, and peak memory.
6. Wall-clock time on real key/value types, cache effects, and key lengths.

Use the **same key set and operation sequence** when comparing so algorithmic differences are not confused with input differences.

## 15. Movement Cost and Reference Validity

Robin Hood hashing can **relocate entries already in the table** when inserting another key. Backward-shift deletion can also move multiple entries. This affects API design:

- **Raw slot indices or pointers to a physical entry** may no longer refer to the same key after inserts or deletes.
- **Iterators/references** have validity rules that differ by library; do not assume another hash map's contract applies.
- If values are large or expensive to move, swapping can do substantial work or throw exceptions.
- One design stores **stable handles/pointers to heap-allocated objects** inside the table and swaps only handles, trading off extra allocations and pointer indirection.

In the Python example, `keys` and `values` arrays hold references. Swapping within arrays does not deep-copy value objects; however, if external code cached a **physical slot index**, that index can stop referring to the prior key.

**Note on exception safety:** in languages where move/copy operations can throw, swap-chain insertions need a way to keep state consistent if interrupted mid-chain. This is why many production hash tables make layout, metadata, or value-type choices beyond short pseudocode.

## 16. Tombstones, Backward Shift, and Deletion Variants

A **tombstone** is a slot state distinct from `EMPTY`: it indicates an entry once sat there and was deleted, so lookups must continue past it. This is common in open addressing, yet for Robin Hood requires careful design:

| Criterion | Tombstones | Backward-Shift Deletion |
|---|---|---|
| Deleting an entry | Usually just marks the slot | May shift a chain of subsequent entries |
| In-place delete cost | Small, excluding later maintenance | Depends on number of elements shifted |
| Lookup | Must step over tombstones per policy | Can use tombstone-free early-stopping condition |
| Effective occupancy | Accumulated tombstones lengthen probes | Deleted slots return immediately to `EMPTY` |
| Implementation complexity | Must handle `EMPTY/DELETED/OCCUPIED`, reuse, and rehash | Must preserve probe order during backward shifts |

**You cannot directly reuse this lesson's early-stopping `find` and backward-shift `delete` in a table with tombstones** without re-verifying invariants. A Robin Hood variant using tombstones can be designed correctly, but requires its own metadata and DIB/stopping rules.

### Why Stop Backward Shifting Upon Hitting DIB = 0?

If key `y` sits in its own home slot `h(y)`, pulling it back one slot would cause lookups for `y` starting at `h(y)` to **hit an empty slot or another stop condition before wrapping back around to the shifted location**. Thus backward shifting is valid only for keys with `DIB > 0`: their new slot still lies **ahead of their home along the probe chain** with distance reduced by one.

## 17. Rehashing and Resizing

When a table must grow from `m` to `m'`, key homes can change:

\[
h_m(k)=\operatorname{hash}(k)\bmod m,\qquad
h_{m'}(k)=\operatorname{hash}(k)\bmod m'.
\]

Thus, **you cannot just allocate extra slots at the end and keep all old indices**. All pairs must be re-placed in the new table:

```text
resize(new_capacity):
    require new_capacity > size
    new_table = empty RobinHoodTable(new_capacity)

    for each occupied entry (key, value) in old_table:
        new_table.insert_new(key, value)

    replace old storage with new storage
```

Choosing `new_capacity > size` guarantees at least one empty slot after rebuilding. If growing geometrically (e.g., doubling) and maintaining an appropriate load threshold, resize costs can be amortized across insertions like a dynamic array. Still:

- A single rehash can cost `\Theta(n)` key-processing work.
- During the transition, **both old and new buffers** may coexist, increasing peak memory.
- Old physical references/indices to entries can be invalidated.
- If key hash/equality is unstable, rehashing is not a reliable "cure" for already broken invariants.

## 18. Comparing Robin Hood with Other Collision-Resolution Schemes

| Technique | Conflict Resolution | Strengths | Trade-offs to Note |
|---|---|---|---|
| **Separate chaining** | Multiple keys in same bucket stored in list/nodes/group | Deletion does not force open-addressing cluster shifts | Node/pointer overhead, cache locality varies by design |
| **Standard linear probing** | Place in first empty slot in linear order | Simple, contiguous array accesses | Can suffer primary clustering and skewed DIB |
| **Robin Hood hashing** | Linear probing, but larger-DIB key swaps in | Balances probe distances; enables suitable early stopping | Inserts/deletes move entries; physical iterators unstable |
| **Quadratic probing** | Non-linear probe step sequence | Can reduce some forms of clustering | Must ensure sequence reaches slots under load/config |
| **Double hashing** | Probe step driven by second hash function | Better probe spread with good design | Extra hash evaluation and full-cycle coverage care |
| **Cuckoo hashing** | Keys have candidate slots, evicting residents in chains | Bounded lookup positions in many variants | Inserts can cause long kick chains and cycle rehashes |

Robin Hood hashing is not a "completely different data structure" from a hash table. It is a **collision-resolution and slot-balancing policy within open addressing**, commonly paired with linear probing. Choosing a variant requires weighing **read vs. update ratio, load factor, probe lengths, entry move costs, and reference stability contracts**.

## 19. Common Mistakes and Misconceptions

| Misconception / Bug | Why Is It Wrong? | Fix |
|---|---|---|
| "Robin Hood always inserts at the next empty slot like plain linear probing" | Robin Hood can swap the carried key with a lower-DIB resident | Compare DIB at each slot |
| "New keys always take priority" | Only when `DIB(new) > DIB(resident)` | Keep resident when distances are not smaller |
| "Distance is `index - home`, no modulo needed" | Fails when probing wraps past the end of the array | Compute `(index - home + m) % m` |
| "Swapping keys is enough; leave values in place" | Corrupts the key–value mapping | Swap the entire pair |
| "Inserting an existing key via the swap loop needs no duplicate check" | May swap other keys before hitting the old copy | Find/update existing keys first or design a verified combined insert |
| "Table DIB always increases monotonically left to right" | Homes differ and clusters vary | Rely on insert/find/delete rules, not naive global guesses |
| "Matching hashes mean matching keys" | Collision does not imply equality | Compare keys per contract |
| "If no empty slot is found, keep probing forever" | The table may be full | Check `size/capacity` or cap probe steps |
| "Delete only needs to set the slot to EMPTY" | Can sever search paths for later keys | Use backward shift or properly designed tombstones |
| "With tombstones, the exact same early-stop code works unchanged" | Tombstones alter stopping semantics | Redesign invariants/`find` |
| "Robin Hood always achieves worst-case `O(1)`" | Collision clusters can grow up to `O(m)` | State performance assumptions accurately |
| "Lowering max DIB means lower latency everywhere" | Inserts/deletes add swaps, cache and key costs differ | Measure lookup, insert, delete, and tail latency separately |

## 20. Selection Process for an Application

Suppose we need a `product_id → product_info` lookup map with heavy reads and some updates:

**Step 1 — Define the key domain.** Are product IDs strings, integers, or composite keys? Is equality stable? Does the hash distribute well?

**Step 2 — Examine operation mix.** Is the workload dominated by `get` (reads), `put` (inserts/updates), or `delete`? If deletes are frequent, measure backward-shift costs or consider another deletion variant.

**Step 3 — Identify latency constraints.** Do individual operations need bounded latency, or is high throughput enough? Robin Hood inserts and resizes can move multiple entries, so worst-case bounds remain large.

**Step 4 — Assess memory and stability.** Do entries hold large inline values or just handles? Does any component hold raw pointers/iterators to physical slots inside the hash table?

**Step 5 — Choose load factor / resize threshold.** Leave enough headroom to avoid abnormally long probe chains without wasting excessive memory.

**Step 6 — Benchmark on the same workload.** Measure probes, swaps, backward shifts, resize counts, and peak memory against standard linear probing or a well-tuned library map.

**Step 7 — Verify correctness.** Test colliding keys, duplicate key updates, deletes at cluster start/middle/end, wrap-around, nearly full tables, `None` values, and random operation sequences against a reference map.

A completely valid decision can be **using the language's standard library hash map** if it already meets requirements. Implementing Robin Hood hashing yourself is worthwhile when learning the mechanics, controlling layout, performing specialized optimization, or verifying specific performance metrics; do not replace a production library purely by algorithm name.

## 21. Practice Exercises

**Exercise 1 — Computing DIB.** In a table of size `m = 11`, a key has home `9` and sits at index `1`. What is its DIB?

**Hint:** `(1 - 9 + 11) \bmod 11 = 3`; the probe sequence is `9 → 10 → 0 → 1`.

**Exercise 2 — Swap Rule.** New key `x` reaches slot `i` with `DIB(x, i) = 4`, resident `y` has `DIB(y, i) = 2`. Should they swap? What if both equal `2`?

**Hint:** Yes, because `4 > 2`. When both equal `2`, this lesson's simple policy **does not swap**.

**Exercise 3 — Inserting into a 7-Slot Table.** Using `m = 7`, insert keys `9, 10, 16` in order with `home = key % 7`. Which keys sit in slots `3` and `4`?

**Hint:** After inserting `16`, it has `DIB = 1` at slot `3` and pushes `10` to slot `4` with `DIB = 1`.

**Exercise 4 — Comparing Skew.** For Section 5's finished table, what are the maximum DIBs of Robin Hood and standard linear probing respectively?

**Hint:** Robin Hood: `2`. Standard linear probing on the same insertion sequence: `3`. Both have total DIB `7` in this example.

**Exercise 5 — Early Stopping.** Look up `q = 17` in Section 5's table. Why can we conclude it is absent right at slot `6`?

**Hint:** `h(17) = 3`; at slot `6`, `DIB(q) = 3` while resident `E` has `DIB = 2`. In a tombstone-free table preserving Robin Hood invariants, `3 > 2` allows stopping.

**Exercise 6 — Delete and Backward Shift.** Delete `C = 16` at slot `3` in Section 5's table. List the new keys/labels in slots `3, 4, 5, 6`.

**Hint:** Slot `3` has `D = 23`, slot `4` has `B = 10`, slot `5` has `E = 11`; slot `6` becomes `EMPTY`.

**Exercise 7 — When Does Backward Shift Stop?** Why can't we pull a key with `DIB = 0` back into an empty hole ahead of it?

**Hint:** It would land **before its home** along the probe direction, causing searches starting at its home to stop prematurely before reaching the new slot.

**Exercise 8 — Key/Value Bug.** A Robin Hood implementation swaps keys yet leaves values untouched in slots. Is the program still a valid map?

**Hint:** No. Each value must travel with its key; swapping without values makes lookups find the right key yet return another key's value.

**Exercise 9 — Choosing a Deletion Method.** For Robin Hood with early-stopping lookup as shown here, should we simply add tombstones and keep the exact same lookup function?

**Hint:** No. Tombstones alter stopping semantics; you must redesign metadata/lookup or use backward-shift deletion.

**Exercise 10 — Complexity.** Why can Robin Hood hashing give more balanced probe distances while a single `insert` can still take `O(n)` in the worst case?

**Hint:** An insertion can traverse a long collision cluster, swap many entries, and trigger a resize/rehash. Worst-case asymptotic order does not become `O(1)` merely from the DIB priority rule.

**Exercise 11 — Testing Wrap-Around.** A table of size `m = 5` has a key with home `4` stored at slot `1`. Compute its DIB. If deleting another key shifts it back from slot `1` to slot `0`, how does its DIB change?

**Hint:** Before: `(1 - 4 + 5) % 5 = 2`. After: `(0 - 4 + 5) % 5 = 1`, decreasing by one step.

**Exercise 12 — Choosing by Workload.** A system has heavy `get` traffic, rare `delete`, many small records, and cares about `p99` lookup latency. Which metrics should be checked before choosing Robin Hood?

**Hint:** Load factor, DIB/probe distribution, `get` tail latency, swap costs during `put`, resizes, and peak memory; benchmark against standard library maps on the same keys.

## 22. Conclusion

**Robin Hood hashing** is an **open addressing** collision-resolution strategy, usually built atop **linear probing**. Each key has a **home bucket**; its distance from home to its current slot is called **DIB**. When a newly arriving key has traveled farther than the current resident, it **takes the slot and sends the resident onward**. This rule helps **balance probe distances** across keys and curb very long lookup chains.

From that principle emerges a notable benefit: **lookups can stop early** once the searched key's DIB exceeds the encountered resident's DIB, provided the table has no tombstones and insert/delete invariants are upheld. In exchange, insertions may **swap multiple key–value pairs**, and deletions require an appropriate mechanism such as **backward-shift deletion** to avoid breaking probe paths.

Robin Hood hashing **does not eliminate collisions, does not make every operation worst-case `O(1)`, and does not remove the need to manage load factor and resizing**. When evaluating a hash table variant, examine **key–value correctness, probe counts, DIB variance, swap/delete overhead, memory, and reference validity** together. That turns the intuition of "fair probe distances" into a well-founded data structure choice.
