# Rehashing When Growing or Shrinking Capacity

A hash table stores key–value pairs in 8 buckets. Initially lookups are fast, yet as record counts climb, some buckets get crowded or probe chains lengthen. The familiar fix is **growing the table's capacity** and **redistributing all keys**. The reverse matters too: after deleting lots of data, keeping a huge table can waste memory; some implementations **shrink capacity** and rehash surviving entries.

That process is called **rehashing**. A common pitfall is thinking it **only allocates or frees slots**. A key's position depends on bucket count, bit masks, or probing rules, so when table structure changes, existing entries must be re-placed so later lookups remain accurate.

This lesson belongs to the **Hash Tables** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course. The course builds foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; emphasizing invariants, operations, and time/memory complexity to choose suitable structures. This lesson focuses on **when to grow or shrink capacity, the rehashing procedure, correctness, and the costs paid**.

After this lesson, you will be able to:

- Distinguish **entry count `n`**, **bucket/slot count `m`**, and **load factor `α=n/m`**.
- Explain why growing or shrinking `m` can change a key's starting position.
- Trace step-by-step rehashing for **separate chaining** and **open addressing**.
- Design grow/shrink conditions to manage latency, memory, and avoid continuous oscillation.
- Prove that rehashing must preserve key–value pairs and key uniqueness.
- Distinguish **single-rehash cost `O(n)` or `O(n+m')`** from **expected amortized insertion cost**.
- Recognize impacts on iterators, pointers/references, hash codes, deleted markers, and iteration order.

## 1. What does rehashing change?

In a hash table, a hash function `H(k)` computes a hash code from key `k`. A simple model for choosing a bucket is:

\[
\operatorname{bucket}(k,m)=H(k)\bmod m,
\]

with `m > 0`. Each bucket holds a chain/array of colliding entries (*separate chaining*) or serves as the starting point of a probe sequence (*open addressing*).

If `m` changes to `m'`, the locating formula becomes:

\[
\operatorname{bucket}_{\mathrm{new}}(k)=H(k)\bmod m'.
\]

Normally:

\[
H(k)\bmod m\ne H(k)\bmod m'.
\]

Therefore, **a key may have to switch buckets or slots, even though the key's value did not change**. The goal of rehashing is to produce a new layout where every key remains findable by the active lookup algorithm.

### 1.1. Does rehashing necessarily recompute `H(k)`?

The term "rehash" is commonly used for both **rebuilding the table** and **recomputing positions** of all entries. If a table stores the full hash code alongside each entry, it can reuse `H(k)` and recompute only the new bucket/probe index. If not cached, it may call the hash function again. Do not equate "every key must be **re-placed**" with "every hash code must be recomputed from scratch".

Operations to distinguish:

| Operation | What happens |
| --- | --- |
| **Insert new key** | Can insert directly if current load and structure allow |
| **Update value of existing key** | Usually does not raise entry count; normally no expansion needed just for value update |
| **Grow capacity** | Create more buckets/slots and re-place entries for the new structure |
| **Shrink capacity** | Create a smaller table if still capable of holding current entries |
| **Same-bucket-count rehash** | Can rebuild to purge tombstones, change layout, or maintain structure |
| **Delete key** | Reduces entry count; does not mean table must shrink immediately |

**Size differs from capacity.** For hash tables, "size" usually means the number of distinct keys present. "Capacity" sometimes means storage slot count and sometimes maximum elements before expansion; terminology varies by library. To stay unambiguous, this lesson uses `n` for entry count and `m` for bucket/slot count.

## 2. Load factor decides when to change capacity

Let:

- `n`: number of currently existing key–value pairs (or keys in a hash set).
- `m`: number of buckets in chaining, or slots in open addressing.
- `α=n/m`: **load factor**.

For example, `n=6`, `m=8` gives:

\[
\alpha=\frac{6}{8}=0.75.
\]

Load factor relates to performance, yet its interpretation depends on table kind:

- **Chaining:** a bucket can hold multiple entries, so `α` can exceed `1`. Under sufficiently uniform hashing, `α` approximates average bucket length.
- **Open addressing:** a live slot holds at most one entry, so `n≤m`. As the table nears capacity, probe chains lengthen; *tombstones* left by deletion can also slow searches even when `n` is low.

### 2.1. Growth threshold

Let the upper load threshold be `α_{\max}`, e.g., `0.75` in an illustrative design. Before adding a **new** key, check:

```text
if (n + 1) / m > max_load:
    grow_and_rehash()
insert_new_key()
```

Checking `n+1` is intentional: avoid letting the new insert push load factor past the threshold. If the key already exists and only its value is updated, `n` does not grow; an implementation can update without resizing.

The `0.75` threshold is not a mandatory rule for every table. Chaining can tolerate different thresholds, while linear probing may need more headroom depending on latency targets.

### 2.2. Shrink threshold

Let the lower threshold be `α_{\min}`, e.g., `0.20`. After a successful deletion:

```text
if n / m < min_load and m > min_bucket_count:
    shrink_and_rehash()
```

Do not shrink if the smaller table lacks capacity or immediately exceeds the upper load threshold. In open addressing, also ensure enough empty slots remain for the probing rule.

Shrinking a table is a **policy choice**, not an obligation of `erase`. Some hash tables keep storage after deletions to avoid reallocating or to leave room for upcoming insertions.

### 2.3. Why use two different thresholds?

If a table always expands as soon as load exceeds `0.5` and shrinks as soon as load dips below `0.5`, a sequence of **add a key, delete a key, re-add** can force continuous table rebuilds.

To avoid *thrashing*, **hysteresis** is commonly used:

```text
Shrink threshold: alpha < 0.20
Stable band:      0.20 <= alpha <= 0.75
Growth threshold: alpha > 0.75
```

If the table doubles when load is high, post-growth load drops substantially; if it halves when very sparse, post-shrink load rises yet stays well clear of the expansion threshold. Small fluctuations in `n` therefore do not trigger back-to-back rehashes.

## 3. Hand-worked example: growing then shrinking bucket count

Choose a **separate chaining** table, non-negative integer keys, hash code `H(k)=k`, and bucket index `k mod m`. Suppose `m=5`, holding four keys `10,15,20,4`.

### 3.1. Before growing

| Key | Under `m=5` | Bucket |
| ---: | --- | ---: |
| 10 | `10 mod 5` | 0 |
| 15 | `15 mod 5` | 0 |
| 20 | `20 mod 5` | 0 |
| 4 | `4 mod 5` | 4 |

```text
m = 5, n = 4, alpha = 4/5 = 0.80

bucket 0: (10,A) -> (15,B) -> (20,C)
bucket 1: —
bucket 2: —
bucket 3: —
bucket 4: (4,D)
```

Under an expansion policy of `α>0.75`, load factor `0.80` has crossed the threshold. Suppose we grow to `m'=11` buckets.

### 3.2. After growing from 5 to 11

Each key must be redistributed according to `k mod 11`:

| Key | Old bucket with `m=5` | New bucket with `m'=11` |
| ---: | ---: | ---: |
| 10 | 0 | 10 |
| 15 | 0 | 4 |
| 20 | 0 | 9 |
| 4 | 4 | 4 |

```text
m = 11, n = 4, alpha = 4/11 ≈ 0.364

bucket  4: (15,B) -> (4,D)
bucket  9: (20,C)
bucket 10: (10,A)
remaining buckets: —
```

Notice keys `15` and `4` still collide, yet `10` and `20` separated. **Growing capacity improves distribution under suitable conditions, rather than eliminating all collisions by definition.**

If we merely changed variable `m` to 11 while leaving entries in their old buckets, `get(10)` would check bucket 10 instead of bucket 0 and return the wrong result. **That is why entries must be relocated under the new locating rule.**

### 3.3. After deleting many entries and shrinking back

Suppose we delete `15` and `4`; two entries `(10,A)` and `(20,C)` remain:

```text
m = 11, n = 2, alpha = 2/11 ≈ 0.182
bucket  9: (20,C)
bucket 10: (10,A)
```

With shrink threshold `α<0.20`, the table is sparse enough to consider shrinking to `m'=5`:

```text
m = 5, n = 2, alpha = 2/5 = 0.40
bucket 0: (10,A) -> (20,C)
bucket 1..4: —
```

This time both keys collide again in bucket 0, yet `n` and the values stayed unchanged during the **rehash step**. The preceding **deletion** step was what reduced `n` from 4 down to 2.

**Important:** growing from 5 to 11 and shrinking from 11 to 5 are purely illustrative policies. Standard libraries are under no obligation to pick those exact bucket counts.

## 4. Rehash algorithm for separate chaining

Suppose the table currently holds `old_buckets`. Each bucket holds a list/array of `(key,value)` pairs, and a function `bucket_index(key, m)` determines the proper index in a table with `m` buckets.

Pseudocode:

```text
REHASH_CHAINING(new_bucket_count):
    require new_bucket_count > 0
    new_buckets = array of new_bucket_count empty buckets

    for each old_bucket in old_buckets:
        for each (key, value) in old_bucket:
            j = bucket_index(key, new_bucket_count)
            add (key, value) to new_buckets[j]

    old_buckets = new_buckets
    // n does not change; do not increment n for relocated keys.
```

If the goal is growing/shrinking capacity, `new_bucket_count` is chosen by the load policy. If the goal is cleaning structure, the new bucket count can even equal the old bucket count.

### 4.1. Invariants to preserve

A valid rehash must preserve:

1. **Logical key set:** every key existing before rehash still exists after rehash.
2. **Associated values:** `get(k)` before and after rehash returns the same `value` for every present key.
3. **Key uniqueness:** no two records with keys considered equal are created.
4. **Size:** `n_{\mathrm{after}}=n_{\mathrm{before}}`, because rehash is neither a logical insertion nor deletion.
5. **Placement:** every entry sits in the bucket indexed correctly for `m'`.
6. **Retrievability:** `get(k)` and `contains(k)` on the new table work accurately.

**Common pitfall:** calling the ordinary `put` to feed each entry into the new table, where `put` increments `size` and might trigger another rehash. That can work if carefully written on a fresh empty table and swapped at the end, yet in direct implementations it is cleaner to use an internal "place entry" helper that neither alters element count nor checks load thresholds.

### 4.2. When must new nodes be allocated?

In chaining using **linked lists of nodes**, some implementations can relink existing nodes into the new buckets without copying value objects. Other implementations allocate a new bucket array and move/copy pairs into the new buckets.

Do not assume **every kind of rehash** moves object addresses like `std::vector`. The library's contract on iterators and references defines what stays valid; Section 10 illustrates this with `std::unordered_map`.

### 4.3. When the table is empty

Rehashing a table with `n=0` moves zero records, yet still may need to initialize a new array of `m'` buckets/slots. Thus, counting table-region initialization, the work is not necessarily `O(n)` when `m'` is very large; a more general bound is `O(n+m')` in slot-count allocation/initialization models.

## 5. Open addressing: why can't old slots simply be copied?

**Open addressing** stores each entry in a slot of the table array itself. On collision, the algorithm tries other slots along a **probe sequence**. With *linear probing*:

\[
p(k,t)=(H(k)+t)\bmod m,\quad t=0,1,\ldots
\]

Changing `m` alters **both the starting position and the probe sequence**. Hence you must take **every occupied entry** and reinsert it using the new table's probing rule.

For example, with `m=5` and keys `10,15,20`, linear probing places:

```text
index:  0     1     2     3     4
slot:  (10)  (15)  (20)   —     —
```

If growing to `m'=11`, the starting slots become `10,4,9`. Copying the old 5-slot array straight into the first 5 slots of the new table breaks lookups; key `10` would be searched starting at slot 10, not slot 0.

### 5.1. Rehashing purges tombstones

When deleting in open addressing, a slot may hold a **DELETED/TOMBSTONE** marker so search paths are not broken. After many deletions:

```text
EMPTY     : slot never used in current probe sequence
OCCUPIED  : holds a live key–value pair
DELETED   : once held an entry, now deleted yet probing must continue
```

During rehash, we **reinsert only OCCUPIED slots**. Tombstones do not represent active keys, so they **need not and must not be transferred** to the new table.

```text
OLD:
[EMPTY] [A] [DELETED] [B] [DELETED] [C] [...]

REHASH:
Initialize new slots to EMPTY
Reinsert A, B, C along probe paths for new m'
Do not copy tombstones
```

Thus rehashing can be useful **even without growing or shrinking slot counts**: it strips deletion markers and rebuilds clean probe paths.

### 5.2. Exact order of operations

1. Choose `m'` large enough to hold existing keys and satisfy the target load factor.
2. Create a new table with **all slots initialized to EMPTY**.
3. Scan old slots; skip EMPTY and DELETED.
4. For each OCCUPIED slot, use the hash function and **probe sequence for `m'`** to insert into the new table.
5. Once all entries are moved successfully, switch to the new table and reset the tombstone counter.

An open-addressing table **cannot** shrink below the count of existing keys; to preserve efficient probing, it must also reserve extra empty slots. If `n=m'`, many open-addressing designs have no EMPTY slot left to signal stopping on absent-key queries, even if all `n` records physically fit.

### 5.3. When removing and reloading, do not treat duplicates as new records

Every key in the old table was already guaranteed unique at the Map/Set level. Rehashing only needs to place each live key into the new table once; tombstones must not be treated as keys, nor may colliding probe paths spawn duplicate records.

If an implementation allowed keys to mutate hash/equality while stored, rehashing can expose existing invariant bugs. The right fix is stable keys and consistent comparisons, not treating rehashing as a cure-all for identity corruption.

## 6. Python example: auto-growing, auto-shrinking, and rehashing hash table

The code below builds a **Chaining Hash Map** for integer keys and string values. It is an **academic model**: buckets use Python lists, the locating rule is simple `key % m`, and it is not a hash function safe against adversarial keys.

Specific rules:

- Starts with 4 buckets and never shrinks below 4.
- When inserting a **new key** makes `(n+1)/m > 0.75`, double bucket count before inserting.
- After successful deletion, if `n/m < 0.20` and `m > 4`, halve bucket count and rehash.
- Updating the value of an existing key leaves `n` unchanged and needs no expansion.
- `_rehash` redistributes keys without changing `_size`.

```python
class ResizingIntMap:
    """Illustrates chaining, bucket growth/shrink, and rehashing."""

    def __init__(self) -> None:
        self._min_buckets = 4
        self._buckets: list[list[tuple[int, str]]] = [
            [] for _ in range(self._min_buckets)
        ]
        self._size = 0

    def _bucket_index(self, key: int, count: int) -> int:
        return key % count  # Python returns result in [0, count).

    @property
    def size(self) -> int:
        return self._size

    @property
    def bucket_count(self) -> int:
        return len(self._buckets)

    def _rehash(self, new_count: int) -> None:
        """Create new buckets; transfer existing entries only, keep size."""
        if new_count < self._min_buckets:
            raise ValueError("new_count below minimum capacity")

        fresh: list[list[tuple[int, str]]] = [
            [] for _ in range(new_count)
        ]
        for old_bucket in self._buckets:
            for key, value in old_bucket:
                target = self._bucket_index(key, new_count)
                fresh[target].append((key, value))

        # Swap active array only after populating the new table.
        self._buckets = fresh
        # self._size stays unchanged!

    def put(self, key: int, value: str) -> bool:
        """True if new key added; False if existing value updated."""
        index = self._bucket_index(key, self.bucket_count)
        bucket = self._buckets[index]

        for i, (stored_key, _) in enumerate(bucket):
            if stored_key == key:
                bucket[i] = (key, value)
                return False

        # Absent: prepare load capacity for n + 1 entries.
        if (self._size + 1) * 4 > 3 * self.bucket_count:
            self._rehash(self.bucket_count * 2)

        new_index = self._bucket_index(key, self.bucket_count)
        self._buckets[new_index].append((key, value))
        self._size += 1
        return True

    def get(self, key: int) -> str:
        index = self._bucket_index(key, self.bucket_count)
        for stored_key, value in self._buckets[index]:
            if stored_key == key:
                return value
        raise KeyError(key)  # Distinguish missing key from any concrete value.

    def erase(self, key: int) -> bool:
        index = self._bucket_index(key, self.bucket_count)
        bucket = self._buckets[index]

        for i, (stored_key, _) in enumerate(bucket):
            if stored_key == key:
                bucket.pop(i)
                self._size -= 1

                while (
                    self.bucket_count > self._min_buckets
                    and self._size * 5 < self.bucket_count
                ):
                    smaller = max(
                        self._min_buckets, self.bucket_count // 2
                    )
                    self._rehash(smaller)
                return True
        return False


table = ResizingIntMap()
assert (table.size, table.bucket_count) == (0, 4)

table.put(2, "A")
table.put(7, "B")
table.put(12, "C")
assert (table.size, table.bucket_count) == (3, 4)

# Fourth key brings projected load to 4/4 = 1.0 > 0.75.
table.put(4, "D")
assert (table.size, table.bucket_count) == (4, 8)
assert table.get(2) == "A"
assert table.get(7) == "B"
assert table.get(12) == "C"
assert table.get(4) == "D"

# Updating an existing key changes neither size nor bucket count.
assert table.put(7, "B2") is False
assert (table.size, table.bucket_count) == (4, 8)
assert table.get(7) == "B2"

# Delete three entries; at n=1, m=8, alpha=0.125 < 0.20.
assert table.erase(2)
assert table.erase(12)
assert table.erase(4)
assert (table.size, table.bucket_count) == (1, 4)
assert table.get(7) == "B2"

# Deleting an absent key does not change size.
assert table.erase(99) is False
assert table.erase(7) is True
assert (table.size, table.bucket_count) == (0, 4)
```

### 6.1. Why does the code call `_rehash` instead of copying the bucket array?

Key `7` in a 4-bucket table belongs to bucket `7 mod 4 = 3`. When the table grows to 8 buckets, `7` belongs to bucket `7 mod 8 = 7`. Creating a larger array while leaving bucket 3 unchanged would cause `get(7)` to look in the wrong spot.

The code builds `fresh` completely from live entries and swaps `self._buckets` only after placement finishes. This keeps an incomplete table unexposed in ordinary single-threaded execution; it **does not make operations thread-safe** nor guarantee recovery from arbitrary Python exceptions.

### 6.2. Why not use `put` to move each entry?

`put` is a public operation that checks duplicate keys, increments `size`, and tests growth thresholds. Calling `put` on **the mutating table itself** inside `_rehash` easily double-counts or triggers recursive rehashes. Here `_rehash` inserts directly into `fresh` and leaves `_size` untouched.

### 6.3. Complexity of the example

With `n` entries and `m'` new buckets, `_rehash` creates `m'` empty lists and scans `n` entries, taking `O(n+m')` time under constant-time modulo/append assumptions. It uses `O(n+m')` extra space for `fresh` and the contained pairs before the old table is released.

Because buckets are list-of-lists, `get/put/erase` outside rehashes depend on bucket length; when all keys share one bucket, operations can still be `O(n)`. Do not generalize average hash-table complexity "automatically" to `key % m` for arbitrary input distributions.

## 7. Cost analysis: one call expensive, many calls can be cheap

Suppose there are `n` old entries and the new table has `m'` buckets/slots. One rehash usually involves:

1. Allocating and initializing `m'` buckets/slots: cost typically proportional to `m'` in explicit initialization models.
2. Iterating over `n` existing entries.
3. Recomputing bucket/probe positions and placing each entry into the new table.

With chaining, placing each entry into its new bucket takes `O(1)` assuming constant-cost hashing, indexing, and append/prepend; hence:

\[
T_{\mathrm{rehash}}(n,m')=O(n+m').
\]

If `m'=Θ(n)`, this is often written briefly as `O(n)`. With open addressing, `O(n+m')` is usually an **expected bound** under suitable probe-distribution and load assumptions; bad collisions can make reinserting entries cost more.

### 7.1. Amortized analysis of geometric growth

Suppose a table roughly doubles capacity when sufficiently full, keeping bucket count proportional to entry count. Successive major expansions move roughly:

```text
Expansion round:     1    2    3    4 ...
Entries to move:     c   2c   4c   8c ...
```

If by the time `N` entries are stored the table has grown through doubled sizes, total entries ever moved follow a geometric sum:

\[
c+2c+4c+\cdots < 2N
\]

up to a constant factor. Total relocation work is `O(N)`; adding `N` insertions is also `O(N)`. Thus **table-growth** cost can be amortized to `O(1)` **per insertion**.

This statement requires:

- Capacity grows by a factor strictly greater than 1 rather than adding one bucket at a time.
- Appropriate load-control policy and hash distribution.
- Hashing/comparing and placing an entry has cost fitting the chosen model.
- No oscillation causing continuous rehashes from bad thresholds.

**Never conclude "rehash takes `O(1)`".** A single rehash can still relocate the entire table and spike latency on that specific update; only **amortized average cost over an operation sequence** can be constant.

### 7.2. Shrinking also needs an amortization policy

If growth triggers when load is too high and shrinking triggers when too low, with **hysteresis** between the two thresholds, many additions or deletions are normally required to travel from a post-rehash state to the opposite threshold. That spreads shrink cost across intervening operations.

Example:

```text
GROW if n/m > 0.75      (e.g., grow ~x2)
SHRINK if n/m < 0.20    (e.g., shrink ~/2)
```

After shrinking from `m=16` down to `m'=8` with `n=3`, load rises from `0.1875` to `0.375` — still far below `0.75`. Adding or deleting one element will not immediately force the table back to `m=16`.

Exact policies must check thresholds together with growth/shrink ratios to prevent *thrashing*. Moreover, many systems prioritize avoiding rehash latency spikes and therefore **do not shrink automatically**, or shrink only on explicit request/maintenance.

### 7.3. Total memory during rehashing

In rebuild-into-new-table designs, there is a phase where **both old and new tables exist simultaneously**. Peak memory can be noticeably higher than steady-state memory. That matters with large datasets or tight memory budgets.

Some implementations use node reuse, in-place reallocation, or **incremental rehashing** to spread work across multiple operations. However, those strategies have more complex invariants: during gradual migration, lookups must check whether a key sits in the old or new table. Do not assume every hash table supports incremental rehashing.

## 8. Rehashing and correctness invariants

View rehashing as changing **physical representation** without changing the Map's **logical state**:

\[
M_{\mathrm{after}}=M_{\mathrm{before}}.
\]

If the table is a Set instead of a Map, the key set must remain identical.

### 8.1. Correctness proof for chaining

Assume before rehash each key appears once with its right value and `index(k,m)` is consistent. The algorithm:

1. Creates a new empty table; zero duplicate keys exist.
2. Visits every live entry **exactly once**.
3. Inserts the entry into bucket `index(k,m')` without modifying key or value.
4. Once all old buckets are scanned, every live entry resides in the new table.

Because each entry moves once, the new table holds the exact old key set with exact old values. Because each entry sits in the bucket dictated by the active hash and `m'`, key lookups land in the right bucket, check equality, and find the value.

Foundational conditions: hash and equality must agree, keys must not mutate locating fields while stored, and scanning the old table must miss no entry.

### 8.2. Extra proof obligation in open addressing

Beyond preserving entries, one must prove the **new probing rule** finds every inserted key. That requires using the new table's actual insertion algorithm; copying slot coordinates is insufficient.

Tombstones do not count as logical elements. Carrying them to the new table serves no purpose and can perpetuate long probe paths.

### 8.3. Do not confuse relocation with ordering changes

Hash tables normally **do not offer sorted key order**; rehashing can alter bucket traversal and iterator order. For a Map promising insertion order under a language contract—such as Python `dict`—insertion order is preserved per the API contract even when internal layout changes. Do not infer that every hash table iterates in insertion order.

## 9. Updates, deletions, and the shrinking question

### 9.1. Inserting a new key vs. updating an old value

For a Map:

```text
put("A", 10): if A absent -> n increases by 1
put("A", 20): if A present -> n unchanged, A's value changes
```

Because `α=n/m` depends on **key count**, not values, updating an existing value needs no table growth for `α`. Still, an operation could trigger other internal library mechanisms; never assume every implementation detail from a toy example.

### 9.2. Deletion does not necessarily free capacity immediately

Deleting `90%` of keys shrinks `n` sharply, yet `m` may **stay unchanged**:

- To avoid expanding right back when data returns.
- Because shrinking/rehashing is expensive with unpredictable latency.
- Because the library contract does not promise automatic memory release after `erase`.

Hence a small `size` **does not prove** the hash table's memory footprint is small. When actual memory reduction is needed, consult API support and guarantees; even after reducing bucket counts, allocators may retain memory blocks internally.

### 9.3. Shrinking can increase collisions

After shrinking, the same keys spread across fewer buckets/slots. With chaining, average bucket length can rise; with open addressing, probe counts can rise. The aim of shrinking is **saving memory within acceptable performance bounds**, not making lookups faster at any cost.

If an application follows a cycle of "load huge batches then delete nearly everything", weigh keeping high capacity for the next batch against shrinking to save RAM in the idle interval.

## 10. C++: `reserve`, `rehash`, and `max_load_factor`

In C++, `std::unordered_map` and `std::unordered_set` provide APIs related to bucket counts and load:

- `size()`: current element count.
- `bucket_count()`: current bucket count.
- `load_factor()`: current load, conceptually `size()/bucket_count()`.
- `max_load_factor()`: maximum load threshold used by the container's rehash policy.
- `reserve(count)`: requests preparing enough buckets for **at least `count` elements** under the current max load factor; may trigger rehash.
- `rehash(count)`: requests organizing buckets with at least a count compatible with `count` and load constraints; may trigger rehash, does not guarantee exact equality with the argument.

### 10.1. Example

```cpp
#include <cassert>
#include <string>
#include <unordered_map>

int main() {
    std::unordered_map<int, std::string> stock;
    stock.max_load_factor(0.75f);

    stock.reserve(100);  // Prepare room for ~100 entries per load factor.
    stock.emplace(10, "A");
    stock.emplace(15, "B");
    stock.emplace(20, "C");

    const auto old_buckets = stock.bucket_count();
    stock.rehash(old_buckets * 2); // Request at least more buckets.

    assert(stock.size() == 3);
    assert(stock.at(10) == "A");
    assert(stock.at(15) == "B");
    assert(stock.at(20) == "C");

    stock.erase(15);
    assert(stock.size() == 2);

    // Request a lower bucket count; exact result not promised.
    stock.rehash(2);
    assert(stock.at(10) == "A");
    assert(stock.at(20) == "C");
}
```

**Important:** `rehash(2)` is a **request**, and the result must satisfy container constraints including max load; do not write `assert(stock.bucket_count()==2)`. Likewise, `erase` by itself does not guarantee reducing bucket count.

Changing `max_load_factor` is not a "move every entry right now" command in the sense of automatically calling rehash. To prepare capacity under the new threshold, call `reserve`/`rehash` per contract.

### 10.2. Iterators, references, and pointers after rehash

For `std::unordered_map`:

- Rehashing **invalidates iterators** into the container.
- References and pointers to **surviving elements** stay valid after rehash by container guarantee.
- Erasing an element invalidates handles to **that erased element**.
- Iteration order and bucket placement can change.

Conceptually valid example:

```cpp
#include <cassert>
#include <unordered_map>

int main() {
    std::unordered_map<int, int> m{{1, 100}, {2, 200}};

    int& value_ref = m.at(1);
    auto old_it = m.find(1);

    m.rehash(m.bucket_count() * 2);

    // old_it must not be used after rehash.
    assert(value_ref == 100); // Reference to surviving element stays valid.
    auto new_it = m.find(1);
    assert(new_it != m.end());
    assert(new_it->second == 100);
}
```

Do not apply this rule mechanically to `std::vector` or to a custom hash table that relocates objects differently. **Handle validity is a container contract**, not a universal consequence of the word "rehash".

## 11. Python `dict` and `set`: no universal reserve API

Python `dict` and `set` manage internal capacity automatically. When many keys are added, the structure can expand; when deleted, storage may not shrink immediately. Python does not expose public methods equivalent to `dict.reserve(n)` or `set.rehash(n)` to force an exact bucket count.

```python
stock = {"A": 10, "B": 20, "C": 30}
stock["D"] = 40
stock.pop("B")

assert stock == {"A": 10, "C": 30, "D": 40}
assert len(stock) == 3
```

As internal layout changes, `get`/`in` still retrieve the right values. Yet you should not infer exact bucket counts, reclaimed RAM, or load thresholds from `len(stock)`.

**Do not confuse rehashing with calling `hash()` to test equality.** Python uses both hash and equality; matching hash codes do not suffice to equate keys. Some types (e.g., mutable `list`) are unhashable and cannot serve as `dict` keys by default.

### 11.1. Strings and hash seeds

Some key types like strings in Python can receive different `hash()` values across processes due to seed randomization. That is all the more reason to store **original keys** rather than hash codes when building persistent indices.

When persisting data across restarts or sending across machines, serialize keys and values in an appropriate format; an in-memory hash table can rebuild from that data. Never treat a process's bucket index or hash code as a permanent identifier.

## 12. Growing and shrinking: workload trade-offs

| Goal | Benefit of growing/shrinking | Costs and risks |
| --- | --- | --- |
| Fast lookup with many keys | **Growing** buckets usually reduces bucket/probe length if hashing is decent | Uses more RAM; a single rehash can be expensive |
| Pre-sizing for an upcoming batch | `reserve`/pre-expanding can avoid multiple mid-batch rehashes | Over-reserving inflates memory usage |
| Bulk deletion just finished | **Shrinking** buckets reclaims space and clears tombstones | Can raise collisions and force regrowing if data rebounds |
| Predictable update latency | Avoid frequent rehashes or spread work over operations | Higher design complexity; increased baseline overhead |
| Adversarial keys | Use collision-resistant hash/strategy | Rehashing changing only `m` may **fail to save** a poorly distributed hash |
| Sorted key iteration needed | Hash table does not provide it natively | Consider ordered tree or secondary index |

### 12.1. When to grow proactively

Knowing 200,000 entries will be loaded into a tiny table: if `reserve` exists or desired bucket count can be computed, one upfront allocation avoids repeated mid-load rehashes. Still, over-estimating to millions of entries can waste substantial memory.

### 12.2. When to defer shrinking

A cache follows a day–night cycle: nights delete 90% of records, mornings load a similar volume. Shrinking every night and growing every morning pays two rehashes for short-lived RAM savings. Keeping capacity or scaling by load history can fit better.

### 12.3. Difference from dynamic arrays

Dynamic arrays like `std::vector` grow capacity to keep elements **contiguous**; upon reallocation, pointers/iterators to elements can become invalid. Hash tables grow capacity to keep **bucket/probe density reasonable**; relocation also depends on **hash functions and collision handling**. Both share amortized analysis under geometric growth, yet **storage invariants and invalidation rules differ**.

## 13. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Changing only `m` without moving entries | `get` checks new buckets and misses old keys | Redistribute all live entries under `m'` |
| Copying open-addressing slots verbatim | Probe sequence changes; keys become unreachable | Reinsert along probe sequence of new table |
| Transferring tombstones during rehash | Keeps dead slots, lengthens probes needlessly | Move only OCCUPIED, drop DELETED |
| Calling `put` inside rehash without managing `size` | Double-counts or triggers nested rehashes | Use internal entry-placement helper or separate new table |
| Incrementing `size` when updating old value | Skews load factor and logic | Distinguish updating old key from adding new key |
| Shrinking to fewer slots than keys | Insufficient room, especially in open addressing | Check projected load and minimum slot floor |
| Growing and shrinking at the same threshold | Adding/removing one entry causes oscillation | Use two thresholds with hysteresis |
| Deleting one key and expecting instant RAM drop | Misunderstands container and allocator contracts | Use explicit API if available, or design/measure policy |
| Saying "rehash is `O(1)` because insert is `O(1)` amortized" | Confuses single-call cost with sequence average | A rehash can be `O(n+m')`; amortization applies only to sequences |
| Using old iterator after `std::unordered_map::rehash` | Iterator is invalidated | Re-acquire iterator by key |
| Assuming all pointers/references invalidate on hash-table rehash | Misjudges specific container contracts | Check container-specific guarantees |
| Mutating identity fields affecting hash/equality | Keys sit in wrong buckets even before rehash | Use immutable keys; change keys via delete/insert |
| Assuming rehash removes all collisions | Collisions can persist or arise from weak hashes | Inspect distribution and collision strategy |
| Ignoring peak memory during rebuild | May run out of RAM even when new table is smaller | Budget for simultaneous old/new tables |
| Rehashing across threads without synchronization | Exposes half-rebuilt state, corrupts table | Synchronize or use suitable concurrent containers/algorithms |

## 14. Practice exercises

**Exercise 1 — Computing buckets on growth.** With `H(k)=k`, four keys `10,15,20,4`, and `m=5`, compute buckets before and after growing to `m'=11`. Why does changing only bucket count without moving entries break lookups?

**Exercise 2 — Shrinking after deletions.** Continuing Exercise 1, delete keys `15` and `4`. What is the load factor with `m=11`? Under shrink threshold `0.20`, should shrinking to 5 buckets be considered? Where do the two remaining keys land?

**Exercise 3 — Chaining and open addressing.** Explain similarities and differences between rehashing a chained table and a linear-probing table. Specifically, how should `DELETED` slots be handled?

**Exercise 4 — Map invariants.** List at least four invariants/postconditions that must hold immediately after rehashing. Why does `size` stay unchanged even though many records switch buckets?

**Exercise 5 — Bidirectional thresholds.** A table has `m=16`, `n=3`, growth threshold `0.75`, and shrink threshold `0.20`. If shrunk to `8` buckets, what is the load before/after? Why does hysteresis prevent continuous rehashing?

**Exercise 6 — Amortized cost.** Suppose a table grows capacity by roughly a factor of 2 upon hitting its threshold. Why can `N` insertions have total entry-move cost `O(N)` even though one expansion moves `Θ(n)` entries?

**Exercise 7 — C++ iterators.** After `std::unordered_map::rehash`, what happens to saved iterators? What about a reference to the value of a surviving entry? What happens if that entry itself is erased?

**Exercise 8 — Cache policy.** A system holds ~100,000 entries by day, drops to 5,000 at night, and reloads 100,000 in the morning. Compare shrinking immediately every night vs. keeping capacity for the next load.

**Exercise 9 — Finding pseudocode bugs.** A `rehash` function allocates a new table and for each old key calls `self.put(key,value)` while `self.size` still equals `n`. Name at least two potential bugs and how to fix them.

**Exercise 10 — Test cases.** Propose a test suite verifying correct grow/shrink across colliding keys, updating old keys, deleting absent keys, deleting everything, and multiple grow–shrink cycles.

<details>
<summary>Answer hints</summary>

1. With 5 buckets: `10→0`, `15→0`, `20→0`, `4→4`. With 11 buckets: `10→10`, `15→4`, `20→9`, `4→4`. Queries under mod 11 check the wrong buckets if data remains in the 5-bucket layout.
2. `n=2`, `m=11`, load `2/11≈0.182<0.20`. Can shrink to 5 buckets since new load is `2/5=0.4`; keys `10` and `20` both enter bucket `0`.
3. Both build a new table and re-place existing entries under `m'`. Chaining places into new buckets; linear probing walks new probe paths. Tombstones are only deletion markers and do not carry over.
4. Key set preserved; values mapped to keys preserved; distinct key count unchanged; each key sits where new hash/probe locates it; `get` returns right values. `size` counts logical keys, not buckets or slots.
5. Before shrink: `3/16=0.1875`. After shrink: `3/8=0.375`. New load lies between the two thresholds so adding/removing a few entries does not immediately flip grow/shrink.
6. Doubling expansions move entry counts in a geometric series `c+2c+4c+...=O(N)`. Spread over `N` insertions, expansion cost is `O(1)` amortized per operation under suitable hash and load assumptions.
7. Old iterators invalidate after rehash. References/pointers to surviving entries remain valid per `std::unordered_map`. Erasing that entry invalidates handles to it.
8. Shrinking saves RAM at night yet pays rehash work and regrowing in the morning; keeping capacity costs idle RAM yet avoids two rebuilds. Choose by RAM caps, cycle duration, rehash cost, and latency targets.
9. May double-count `size` or trigger nested rehashes from load checks; could also insert into the old table if the table pointer hasn't swapped. Fix by building a separate table, placing live entries directly by new bucket/probe, and preserving `size`.
10. Examples: empty table; insert up to threshold; insert one more to cross threshold; keys sharing a bucket before yet splitting/moving after; update existing key; delete absent key; delete down to low threshold; delete more to shrink; delete all; re-insert to grow; check all `get` and `size` before/after rehashes. For open addressing, add tombstones and long probe sequences.

</details>

## 15. Key takeaways

**Rehashing when growing or shrinking capacity rebuilds storage positions, rather than changing the logical set of key–value pairs.** When `m` changes, a key's bucket or probe path can change; hence **all live entries** must be relocated while keeping `size`, keys, and values intact. With open addressing, rehash is also the opportunity to drop tombstones.

**Growing capacity** usually curbs collisions or probe lengths as data grows; **shrinking capacity** saves memory when sparse yet can raise collisions. Both require suitable thresholds and policies to avoid oscillating continuously. A single rehash can cost `O(n+m')` or more depending on model, while insertions can achieve `O(1)` **expected amortized** cost over sequences under suitable hash, load, and growth assumptions. When using library containers, check contracts for `reserve`, `rehash`, iterators, references, and automatic shrinking instead of guessing from method names.
