# Load Factor and Its Impact on Lookup, Insertion, and Deletion

## 1. Why is the same hash table sometimes fast and sometimes slow?

A **hash table** uses a hash function to determine the search region for a key. When data is spread evenly enough, **lookup**, **insertion**, and **deletion** usually take nearly constant expected time. Yet that does not mean merely having a `hash` function makes every operation always `O(1)`.

Suppose two hash tables both store 700 keys:

- The first table has **1,000 slots** across which to distribute keys.
- The second table has **800 slots**.

The second table has higher occupancy density. As keys land in the same spot or must probe across occupied slots, search and insertion work can rise. Choosing an overly wide table can improve speed while consuming lots of spare memory.

The metric describing this utilization is the **load factor**. It is the central parameter balancing **speed, memory, and table-expansion cost**.

In the **Hash Tables** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, this lesson ties to the goal of selecting data structures based on **invariants, operations, and time–memory complexity**. Hash tables serve `map`/`set`, yet applications like visited tables during graph traversal, frequency counters, caches, or secondary indices must understand their limits; do not confuse a hash table's convenience with the properties of arrays, linked lists, stacks, queues, trees, or heaps.

**After this lesson, you will be able to:**

1. Compute `α = n/m` and distinguish its meaning in **separate chaining** vs. **open addressing**.
2. Explain how load factor affects successful lookup, unsuccessful lookup, insertion, and deletion.
3. Recognize **tombstones** and distinguish live-element load from effective occupancy along probe chains.
4. Analyze expansion thresholds, **rehashing**, table shrinking, and *amortized* complexity.
5. Implement and test both hash table models, avoiding collisions, duplicate-key, mutable-key, and bad-deletion bugs.

## 2. Basic model: `n`, `m`, and `α`

Denote:

- `n`: number of **distinct keys currently existing** in the table.
- `m`: number of **buckets** or **slots**, depending on collision-resolution method.
- `α`: load factor:

\[
\boxed{\alpha=\frac{n}{m}}
\]

For example, a table holding `n=12` keys across `m=16` positions has `α=12/16=0.75`. Inserting a **new key** raises `n` to 13 and `α=13/16=0.8125`, unless insertion simultaneously triggers table expansion.

Conversely, merely **updating the value of an existing key** in a map leaves the distinct key count **unchanged**: both `n` and `α` remain the same.

### 2.1. Same formula, different meanings

| Collision-handling method | What is `m`? | Can load factor exceed 1? |
| --- | --- | --- |
| **Separate chaining** | Number of buckets; one bucket can hold multiple elements | **Yes.** `α>1` means more than one key per bucket on average |
| **Open addressing** | Number of slots in the table itself; each slot holds at most one live entry | In a valid table, `0≤α≤1`; usually kept `α<1` to retain empty slots |

Thus, `α=1.2` **is not an error** with chaining, whereas it cannot be a state of open addressing when each live key uses one slot and no overflow storage exists.

### 2.2. Load factor does not directly measure collision count

`α` is only the **ratio of keys to positions**, not a specification of how keys are distributed. Two tables with identical `n` and `m` can still differ sharply in performance:

```text
Chaining example: n = 8, m = 4, α = 2

Fairly uniform distribution:
bucket 0: A → B
bucket 1: C → D
bucket 2: E → F
bucket 3: G → H

Poor distribution:
bucket 0: A → B → C → D → E → F → G → H
bucket 1: (empty)
bucket 2: (empty)
bucket 3: (empty)
```

Both have `α=2`, yet the second table has an 8-element chain. **Low load factor cannot rescue a bad hash function** or adversarial input; conversely, choosing a good hash function cannot erase the effects when a table becomes too full.

## 3. Before analyzing: collisions and two ways to handle them

A **collision** occurs when distinct keys map to the same starting position. For example, with `m=7` and `h(k)=k\bmod 7`:

```text
h(10) = 3
h(17) = 3
h(24) = 3
```

Three distinct keys share starting bucket/slot `3`.

**Separate chaining** places multiple entries in the same bucket, usually via a list, small dynamic array, or auxiliary structure:

```text
bucket 3 ──► (10, A) ──► (17, B) ──► (24, C)
```

**Open addressing** places entries directly in the slot array; when the initial slot is busy, it probes other slots along a `probe` sequence:

```text
Choose linear probing with m = 7:
slot 0: ·
slot 1: ·
slot 2: ·
slot 3: (10, A)      <- h(10)=3
slot 4: (17, B)      <- h(17)=3, try slot 3 then 4
slot 5: (24, C)      <- h(24)=3, try 3, 4 then 5
slot 6: ·
```

**Decisive difference:** in chaining, a single bucket can grow longer. In open addressing, all slots of the table are a shared finite resource; as empty slots grow scarce, probe sequences lengthen.

## 4. Separate chaining: `α` and chain length

With chaining, each bucket holds a **sequence of entries**. If `n` keys are distributed fairly uniformly across `m` buckets, the **average** chain length is:

\[
\text{average chain length}=\frac{n}{m}=\alpha.
\]

Example `m=8`:

| Key count `n` | `α=n/m` | Intuition |
| ---: | ---: | --- |
| 2 | 0.25 | Many empty buckets |
| 8 | 1 | One key per bucket on average |
| 16 | 2 | Two keys per bucket on average |
| 40 | 5 | Five keys per bucket on average |

"On average" **does not** mean every bucket holds that exact number of entries.

### 4.1. Successful lookup

When looking up an existing key, the algorithm:

1. Computes the hash and corresponding bucket.
2. Scans entries in the bucket until finding a key equal to the target.
3. Returns the value or match result.

With near-uniform hash distribution, searching a list-backed bucket has expected cost `O(1+\alpha)`. In a model where entries appear at random positions in the chain, key comparisons for a successful query can approximate `1+\alpha/2`, depending on insertion-order and query-selection assumptions.

**Worst case:** all `n` keys land in one bucket; looking up the key at the end of the chain can take `O(n)`.

### 4.2. Unsuccessful lookup

If the key **is not in the table**, we still must inspect the entire corresponding bucket before concluding absence. Under a uniform-hashing assumption, the expected number of entries traversed in the bucket is around `α`; counting constant overhead to locate the bucket, expected time is `O(1+\alpha)`.

Unlike successful searches that can stop midway, an **unsuccessful search** normally must walk to the end of that chain. Increasing `α` can therefore make absent-key queries noticeably costlier.

### 4.3. Inserting a new key and updating an old key

If a map disallows duplicate keys:

- To insert a **new key**, it usually must inspect the bucket to check whether the key already exists; then add the new entry.
- If the **key already exists**, only update the existing entry's value without increasing `n`.

When an `insert` operation has "allow duplicate keys" semantics, that structure differs from a standard `map`; do not apply the same `n` formula if `n` is defined as distinct keys.

With list buckets and duplicate detection, map insertion has expected cost `O(1+\alpha)`; prepending a single node to a bucket head alone may be `O(1)` yet does not remove the key-checking cost. Inserting many keys may require **rehashing** to keep `α` within the desired range.

### 4.4. Key deletion

To delete a key, locate the right bucket, find the corresponding entry, and remove it. Given a **direct reference to the node and its predecessor**, unlinking can be `O(1)`; yet **deleting by key** still requires locating the entry in the bucket, taking `O(1+\alpha)` expected.

After a successful deletion, `n` decreases by one. Other buckets need no shifting; only the bucket containing the deleted entry is updated.

### 4.5. Invariants of chaining

1. Every present key is stored **exactly once** in the bucket determined by the hash and current `m`.
2. No two entries have keys considered **equal under the map's equality rule**.
3. `n` equals the sum of live entries across all buckets.
4. When resizing changes `m`, keys must be **redistributed** by their new bucket indices.
5. Hash and equality must be consistent: keys considered equal must have equal hashes.

## 5. Open addressing: why should `α` not approach 1?

With open addressing, each slot holds at most one live entry. For example:

```text
capacity = m = 8
n = 6 live entries

slot:   0   1   2   3   4   5   6   7
      [ A | B | · | C | D | E | · | F ]

α = 6/8 = 0.75
```

Only two empty slots remain. A search for an absent key may have to traverse many occupied slots before hitting a **truly empty slot** and concluding failure.

Common probing schemes:

- **Linear probing:** try `h(k), h(k)+1, h(k)+2,...` modulo `m`.
- **Quadratic probing:** use step offsets depending on the square of the probe step; requires design so probe sequences find suitable slots.
- **Double hashing:** use a second hash function as the step size; must ensure step size and table size visit enough positions.

Different probing strategies create different **clustering** behaviors. Higher load factors generally raise the likelihood of needing many probes, though exact probe counts still depend on the hash function and probe sequence.

### 5.1. Successful and unsuccessful lookups

With open addressing and the idealized **uniform hashing** model, when `0≤α<1`, classic average bounds for probe count (ignoring hash computation cost) are:

- **Unsuccessful lookup:** at most roughly `1/(1-\alpha)` expected probes.
- **Successful lookup:** for `α>0`, at most roughly `(1/\alpha)\ln(1/(1-\alpha))` expected probes, under suitable randomness and insertion-history assumptions.

These expressions are **not empirical guarantees for linear probing, quadratic probing, or arbitrary implementations**. They rest on an idealized probe-distribution model, usually analyzed without tombstones, and can differ significantly on real data.

| `α` | `1/(1-α)` — reference for miss | Observation |
| ---: | ---: | --- |
| 0.50 | 2 | Half the slots remain empty |
| 0.75 | 4 | Higher chance of probing more |
| 0.90 | 10 | Very few empty slots |
| 0.95 | 20 | Projected cost very sensitive to rising load |

The numbers 2, 4, 10, 20 merely **illustrate the formula under assumptions**, not measured probe counts of a specific table.

### 5.2. Linear probing and collision clusters

With linear probing, contiguous occupied slots form **clusters** (*primary clustering*). Long clusters absorb additional keys whose starting hash slots fall within them, making probes even costlier as `α` rises.

In a suitable randomized hashing model **without deletions**, classic approximate formulas for linear probing are:

\[
\begin{aligned}
E[\text{probes on hit}]
&\approx\frac{1}{2}\left(1+\frac{1}{1-\alpha}\right),\\[3pt]
E[\text{probes on miss}]
&\approx\frac{1}{2}\left(1+\frac{1}{(1-\alpha)^2}\right).
\end{aligned}
\]

At `α=0.9`, the second expression gives roughly `50.5` probes — far larger than the illustrative bound in the *uniform hashing* model above. Do not mix the two formula sets because their **distribution assumptions differ**. Together they show an important lesson: **when a table nears capacity, unsuccessful lookups can become very expensive**.

### 5.3. Impact on insertion

To insert key `k`, the table must find an existing slot holding `k` (to update) or identify a valid slot for the new key. Hence **inserting a new key** usually carries a cost close to an **unsuccessful lookup**, plus writing to the slot.

When `α` is high, probe counts rise; if no insertable slot exists, the operation must expand the table or report full, depending on the API. For dynamic tables, the standard strategy is triggering **resize/rehash before getting too full**.

### 5.4. Impact on deletion

Deletion by key still must **find the key**. Yet once found, we cannot always turn that slot into `EMPTY` immediately. In many open-addressing techniques, doing so breaks the probe chain for trailing keys.

Therefore we must examine the **tombstone** state separately.

## 6. Deletion with tombstones: a small `α` does not guarantee fast lookup

Consider linear probing with `m=7` and `h(k)=k\bmod 7`. Insert `10, 17, 24` in order:

```text
Index:   0    1    2    3    4    5    6
Slot:    ·    ·    ·   10   17   24    ·
                        ↑
              h(10)=h(17)=h(24)=3
```

To find `17`, the algorithm starts at slot 3. It sees `10` (mismatch), tries slot 4, sees `17`.

If `10` is deleted by marking slot 3 **completely empty**, searching for `17` can stop right at slot 3 and **wrongly conclude `17` is absent**.

### 6.1. Three states of a slot

A common design uses:

- `EMPTY`: slot **has never been used** in the current probe chain since the latest table build; search can end as not found upon seeing it.
- `OCCUPIED(key, value)`: slot holds a live entry.
- `DELETED` (*tombstone*): previously held an entry that was deleted; **must not be used to stop** key search.

After deleting `10`:

```text
Index:   0    1    2       3          4    5    6
Slot:    ·    ·    ·   TOMBSTONE      17   24    ·

Lookup 17:
    3 is TOMBSTONE → continue
    4 holds 17     → found
```

When inserting a new key, the algorithm can **reuse a tombstone**; yet if the map disallows duplicate keys, it usually must **probe onward to make sure the key does not already appear later**. Seeing a tombstone does not suffice to conclude a key is brand new.

### 6.2. Two quantities to track

Let:

- `n`: count of **live** entries.
- `d`: count of **tombstone** slots.
- `m`: total slot count.

We have:

\[
\alpha_{\text{live}}=\frac{n}{m},
\qquad
\beta_{\text{used}}=\frac{n+d}{m}.
\]

`α_live` is the load factor counting live keys; `β_used` describes the fraction of slots no longer `EMPTY`.

Example `m=16`, initially `n=11`, `d=0`:

```text
Before deletion:
n = 11, d = 0, m = 16
α_live = 11/16 = 0.6875
β_used = 11/16 = 0.6875

After deleting 7 keys, leaving 7 tombstones:
n = 4, d = 7, m = 16
α_live =  4/16 = 0.25
β_used = 11/16 = 0.6875
```

Even with only four live keys left, queries passing tombstones still must probe further. Using `n/m` alone to judge search cost **after heavy deletions** can therefore be overly optimistic.

**Invariant:** `n+d≤m`; tombstones must never be returned as live keys; searches may stop only upon reaching a valid probe-sequence stopping condition, not merely upon hitting a tombstone.

### 6.3. Alternative handling approaches

Not all open addressing keeps tombstones permanently:

- **Same-size rehash:** rebuild the table from live keys, dropping all tombstones; `d` returns to 0.
- **Backward-shift deletion** in some linear probing variants: shift subsequent entries backward by proper rules to preserve searchability; cannot be applied arbitrarily to every probe sequence.
- **Robin Hood hashing** or modern variants: carry their own probe/deletion/metadata rules; must follow the implementation's invariants.

Common principle: **deletion must preserve reachability of remaining live keys**. Correctness cannot be traded away to save a few assignments.

## 7. Rehash, capacity growth, and load thresholds

**Rehashing** is rebuilding how entries are placed in the table. It typically occurs when:

1. Load factor exceeds an **expansion threshold**.
2. The table holds too many tombstones, requiring **cleanup** even when live keys are few.
3. The table stays very sparse for a long time and wants to **shrink memory**.

### 7.1. Doubling example

Suppose an open-addressing table has `m=16`, `n=11`, and the model's load threshold is `0.70`:

\[
\alpha=\frac{11}{16}=0.6875.
\]

Inserting **one more new key** without resizing would give `n=12`, `α=0.75>0.70`. If the policy checks **post-insert load**, the table expands before or during the operation. With new capacity `m'=32`:

\[
\alpha'=\frac{12}{32}=0.375.
\]

**The `0.70` threshold is only illustrative.** Chaining typically tolerates higher load factors than open addressing; some open-addressing variants are designed with different thresholds. No mandatory threshold applies to every hash table.

### 7.2. Why must each key be redistributed?

Merely copying slots verbatim into a longer buffer gives no guarantee new positions are right:

```text
m_old = 8,  h(13) = 13 mod 8  = 5
m_new = 16, h(13) = 13 mod 16 = 13
```

Key `13` must be placed into the bucket/probe chain corresponding to the **new size**. With chaining, we re-bucket; with open addressing, we reinsert live entries into new slots and **do not copy tombstones**.

A rehash procedure:

```text
REHASH(new_capacity):
    allocate sufficiently large new table
    for each live (key, value) entry in old table:
        find position via hash and collision rule on new table
        insert (key, value) into new table
    replace old table with new table
    update capacity and metadata
```

One rehash can cost `O(m+n)` if scanning `m` old slots and processing `n` live entries; with chaining there is also initializing `m'` new buckets. If `m` and `m'` stay proportional to `n` under load maintenance policies, cost is often summarized as `O(n)`.

### 7.3. Why can insertion still be `O(1)` *amortized*?

If capacity grows by a constant factor `g>1` upon reaching the threshold, the entries moved across resize rounds form roughly a geometric series. After `N` new insertions, total rehash work is typically `O(N)` in models where key hashing/handling is constant and load is controlled.

Therefore:

- **One specific insertion** triggering a rehash can take `O(n)`.
- **Total cost spread over many insertions** can yield `O(1)` *amortized* per insertion.
- **Lookup** does not benefit directly from resize amortization: query cost must be analyzed under the current load.

This argument also rests on assumptions that hash and probe distributions are good enough. If all keys collide pathologically, increasing capacity does not restore expected `O(1)` lookup cost.

### 7.4. Shrinking the table and avoiding oscillation

If a table holds very few keys after heavy deletion, shrinking can save RAM. Yet if it shrinks whenever `α<0.50` and grows right back whenever `α>0.50`, alternating insert/delete sequences around that threshold cause **repeated resizing**.

One design approach uses **hysteresis**: a shrink threshold considerably lower than the growth threshold—for example, growing above `0.70` and considering shrinking only below `0.20`, alongside a minimum capacity floor. Exact choices must match the workload and library in use.

### 7.5. Impact on peak memory

When rehashing allocates a new table, old and new tables coexist. **Peak** memory is considerably higher than post-rehash steady-state usage:

```text
Before:  [m old slots] + [n live entries]
During:  [m old slots] + [m' new slots] + data/metadata being moved
After:                   [m' new slots] + [n live entries]
```

With chaining, each entry may need separate allocation; with open addressing, most slot data/metadata sits inside the buffer. Thus measure **bytes per slot**, **live entry count**, **object overhead**, and **transient buffer overhead**.

## 8. Complexity summary: do not confuse expected with worst case

| Method | Lookup present | Lookup absent | Insert new key | Delete by key |
| --- | --- | --- | --- | --- |
| Chaining, uniform hash | `O(1+α)` expected | `O(1+α)` expected | `O(1+α)` expected with duplicate check, excluding resize | `O(1+α)` expected |
| Open addressing, load kept low, few tombstones | `O(1)` expected under good probe assumptions | `O(1)` expected under good probe assumptions | `O(1)` expected/amortized if geometric growth | `O(1)` expected to locate and mark/handle deletion |
| Chaining, bad collisions | `O(n)` | `O(n)` | `O(n)` if duplicate check needed | `O(n)` |
| Open addressing, bad probing | `O(m)` | `O(m)` | `O(m)` before resize or while seeking slot | `O(m)` to locate key |

**Reading the table correctly:**

- `O(1+α)` does not mean `O(1)` if `α` grows unboundedly with `n`.
- With chaining, keeping `α≤C` for a suitable constant keeps **expected** time per operation `O(1)`.
- With open addressing, keeping load well away from 1 **and** managing tombstones are critical; even then it still depends on hash/probe quality.
- `O(m)` indicates the table may probe up to all slots. Under policies keeping `m=\Theta(n)`, that is also `O(n)`.
- Algorithms using `map`/`set` usually count hashing as `O(1)` for fixed-size keys. Long string keys can incur extra hashing and comparison time.

### 8.1. Asymptotic space

- **Chaining:** typically `O(m+n)` for `m` buckets plus `n` entries/nodes. If each node carries pointers, headers, or allocator metadata, overhead can be substantial.
- **Open addressing:** `O(m)` for slot array and metadata; at low load, many empty slots consume spare memory.
- **Both:** factor in peak memory during rehash, key/value object overhead, and cached-hash storage if implementations save precomputed hashes.

Saving memory by raising `α` can slow queries. Lowering `α` for speed uses more memory and can raise table-scan cost. It is a **trade-off**, not a one-way optimization.

## 9. Python example 1: chained hash table without auto-resize

This example **intentionally keeps `m` fixed** to observe `α` across insertions and deletions. It is not an optimized class and does not cover all production scenarios; its goal is to illustrate buckets, duplicate keys, and chain lengths directly.

```python
class ChainingMap:
    def __init__(self, bucket_count=8):
        if bucket_count <= 0:
            raise ValueError("bucket_count must be positive")
        self._buckets = [[] for _ in range(bucket_count)]
        self._size = 0

    def __len__(self):
        return self._size

    @property
    def load_factor(self):
        return self._size / len(self._buckets)

    def _bucket(self, key):
        index = hash(key) % len(self._buckets)
        return self._buckets[index]

    def put(self, key, value):
        bucket = self._bucket(key)
        for i, (old_key, _) in enumerate(bucket):
            if old_key == key:
                bucket[i] = (key, value)  # Update, do not increment size.
                return
        bucket.append((key, value))
        self._size += 1

    def get(self, key):
        for old_key, value in self._bucket(key):
            if old_key == key:
                return value
        raise KeyError(key)

    def delete(self, key):
        bucket = self._bucket(key)
        for i, (old_key, value) in enumerate(bucket):
            if old_key == key:
                bucket.pop(i)
                self._size -= 1
                return value
        raise KeyError(key)

    def bucket_lengths(self):
        return [len(bucket) for bucket in self._buckets]


table = ChainingMap(bucket_count=7)
for key in (10, 17, 24):
    table.put(key, str(key))

print(len(table), table.load_factor)  # 3 0.428571...
print(table.bucket_lengths())        # [0, 0, 0, 3, 0, 0, 0]
print(table.get(17))                 # 17

table.put(17, "updated")
print(len(table), table.get(17))     # 3 updated

table.delete(10)
print(len(table), table.load_factor)  # 2 0.285714...
```

In the example with small integer keys, `hash(10) % 7`, `hash(17) % 7`, and `hash(24) % 7` all land in bucket `3`, producing a chain of length 3. When **updating key `17`**, live entry count does not increase. Upon deleting `10`, `α` drops immediately because `n` drops, and no tombstone is needed in this chaining design.

**Problem without resizing:** with `m` fixed and `n` growing continuously, `α=n/m` grows without bound. Bucket scanning time can grow larger and larger. Real dynamic hash tables normally have bucket-expansion policies.

## 10. Python example 2: linear probing with tombstones and rehash

The class below models a hash map using **open addressing + linear probing**. It distinguishes three states using two dedicated marker objects `_EMPTY` and `_DELETED`; `None` values can still be stored as real data.

To keep the example easy to follow, the table grows by a factor of 2 when needed and uses load threshold `0.70`. When there are many tombstones yet live keys remain low, the class can **rehash at the same capacity** to strip tombstones.

```python
class LinearProbingMap:
    _EMPTY = object()
    _DELETED = object()
    MAX_USED_LOAD = 0.70

    def __init__(self, capacity=8):
        if capacity < 2:
            raise ValueError("capacity must be at least 2")
        self._slots = [self._EMPTY] * capacity
        self._size = 0
        self._deleted = 0

    def __len__(self):
        return self._size

    @property
    def capacity(self):
        return len(self._slots)

    @property
    def live_load(self):
        return self._size / self.capacity

    @property
    def used_load(self):
        return (self._size + self._deleted) / self.capacity

    def _find_slot(self, key):
        """Return (index, found). Save first tombstone yet
        keep scanning to check for keys further down."""
        start = hash(key) % self.capacity
        first_deleted = None

        for step in range(self.capacity):
            index = (start + step) % self.capacity
            item = self._slots[index]

            if item is self._EMPTY:
                if first_deleted is not None:
                    return first_deleted, False
                return index, False

            if item is self._DELETED:
                if first_deleted is None:
                    first_deleted = index
                continue

            stored_key, _ = item
            if stored_key == key:
                return index, True

        # Can occur when every slot has been used.
        return first_deleted, False

    def _rehash(self, new_capacity):
        old_slots = self._slots
        self._slots = [self._EMPTY] * new_capacity
        self._size = 0
        self._deleted = 0

        for item in old_slots:
            if item is self._EMPTY or item is self._DELETED:
                continue
            key, value = item
            index, found = self._find_slot(key)
            assert index is not None and not found
            self._slots[index] = (key, value)
            self._size += 1

    def put(self, key, value):
        index, found = self._find_slot(key)
        if found:
            self._slots[index] = (key, value)
            return

        # Conservative threshold: assume inserting a new entry consumes
        # a never-before-used slot.
        projected_used = (
            self._size + self._deleted + 1
        ) / self.capacity

        if projected_used > self.MAX_USED_LOAD:
            if (self._size + 1) / self.capacity > self.MAX_USED_LOAD:
                self._rehash(self.capacity * 2)  # Grow size.
            else:
                self._rehash(self.capacity)      # Clear tombstones.
            index, found = self._find_slot(key)

        assert index is not None and not found
        if self._slots[index] is self._DELETED:
            self._deleted -= 1
        self._slots[index] = (key, value)
        self._size += 1

    def get(self, key):
        index, found = self._find_slot(key)
        if not found:
            raise KeyError(key)
        return self._slots[index][1]

    def delete(self, key):
        index, found = self._find_slot(key)
        if not found:
            raise KeyError(key)
        value = self._slots[index][1]
        self._slots[index] = self._DELETED
        self._size -= 1
        self._deleted += 1
        return value


table = LinearProbingMap(capacity=8)
for key in (3, 11, 19):
    table.put(key, str(key))

print(table.live_load, table.used_load)   # 0.375 0.375
print(table.get(11))                      # 11

table.delete(3)                           # Creates tombstone.
print(table.live_load, table.used_load)   # 0.25 0.375
print(table.get(11))                      # Still finds 11.

table.put(11, "updated")                  # Does not create duplicate key.
print(len(table), table.get(11))          # 2 updated
```

### 10.1. Reading the example accurately

- `_find_slot` records the first tombstone for **reuse on insert**, yet continues probing to find any **existing key**.
- `get` and `delete` do not stop at tombstones; thus keys beyond a deleted slot remain findable.
- After `delete`, `live_load` drops to `2/8=0.25`, while `used_load` stays `3/8=0.375`.
- On rehash, only **live** entries carry over to the new table; `_deleted` resets to 0.
- Markers `_EMPTY`, `_DELETED` are compared by **identity `is`**, not value equality `==`; a map value of `None` is not confused with an empty slot.

**Model limitations:** the class does not support automatic shrinking on delete, iterators, concurrency, memory caps, or hash-flooding defenses. In production environments, use built-in `dict`/`set` or tested libraries rather than writing your own map at this illustrative verification level.

### 10.2. Key invariants of the linear probing example

1. Each live key appears exactly once in a `(key, value)` slot.
2. `_size` equals live slot count; `_deleted` equals tombstone slot count.
3. `0≤_size+_deleted≤capacity`.
4. The probe sequence from `hash(key) % capacity` to the slot holding the key **passes no prior `EMPTY` slot** under the probing rule.
5. Updating an existing key changes only the value; `_size` and `_deleted` stay unchanged.
6. Deleting successfully decrements live count by one and increments tombstone count by one.

In the code above, `put` can trigger an **eager rehash** based on `used_load`. That is one specific policy to illustrate; other libraries may clean tombstones differently and at different times.

## 11. Factors beyond `α` that also affect performance

### 11.1. Quality of the hash function

If many distinct keys share hashes or concentrate on starting slots, keeping `α` small **does not guarantee** fast operations. A good hash function needs to spread keys fairly uniformly across buckets/slots and obey **equal keys must have equal hashes**.

With attacker-controllable input, deliberate collisions can consume heavy CPU. Systems must choose suitable hash functions, randomization, or collision handling with better worst-case bounds depending on language and security requirements.

### 11.2. Key size and mutability

Hashing a long string can take time proportional to string length, unless cached in a specific implementation. Equality comparison between two keys may also be non-constant.

Mutable keys are a serious bug source: if a key's hash/equality changes **after insertion**, the table may fail to find that entry at its old slot. In Python, lists and dicts cannot be used as standard hash map keys; for custom objects, ensure hash/equality stays consistent while serving as a key.

### 11.3. Locality and allocation overhead

Chaining where each entry is a node may touch scattered memory addresses when scanning a bucket. Open addressing keeps slots inside one buffer, often improving cache locality; in return it requires reserved empty slots and can suffer clustering.

**Slot size** matters too: slots holding inline key–value pairs, pointers to entries, cached hashes, or a byte of state metadata carry different costs. Two libraries cannot be compared on `α` alone without accounting for memory layout.

### 11.4. Query mix

Systems with many **unsuccessful lookups** (checking absent keys) can be more sensitive to load and tombstones than systems mostly accessing existing keys. Systems frequently updating **values of existing keys** do not grow `n`, yet still pay probing costs to locate entries.

If **sorted iteration** or minimum/maximum key queries are needed, standard hash tables do not guarantee key order; a balanced search tree can suit better, at `O(log n)` per key operation while supporting range queries.

## 12. Load calculation and threshold-decision scenario

Consider an open-addressing table with capacity `m=16` and illustrative usage threshold `0.70`.

| State | Live `n` | Tombstone `d` | `m` | `α_live` | `β_used` | Interpretation |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| After 8 new inserts | 8 | 0 | 16 | 0.50 | 0.50 | 8 unused slots remain |
| After 11 inserts | 11 | 0 | 16 | 0.6875 | 0.6875 | Near threshold |
| Projected 12th insert | 12 | 0 | 16 | 0.75 | 0.75 | Exceeds 0.70 without resize |
| After expanding to 32 and inserting | 12 | 0 | 32 | 0.375 | 0.375 | Many more empty slots |
| After deleting 7 keys, keeping tombstones | 5 | 7 | 32 | 0.15625 | 0.375 | Live load low yet probe trails remain |
| Same-size rehash at 32 slots to clean | 5 | 0 | 32 | 0.15625 | 0.15625 | Absent-key lookups can stop earlier |

The numbers are **a calculation scenario**, not logs from a Python library. When applying a concrete policy:

- Expansion thresholds must examine **live load** and/or **load including tombstones**, depending on the chosen open addressing.
- Same-size rehash helps when `d` is large while `n` remains low.
- Shrinking is worthwhile only if memory savings outweigh rehash cost and avoid repeated oscillation.
- Measure **hit lookup time**, **miss lookup time**, **new-key insert time**, and **deletion time** separately, since they respond differently to load.

## 13. Choosing structures and resize policies by problem

| Situation | Choice direction | Reason |
| --- | --- | --- |
| Map/set with frequent key lookups, fairly well-spread data | Hash table, monitor load factor | Fast expected lookup/insert/delete |
| Heavy insert/delete churn, need to limit tombstones | Chaining or open addressing with clear cleanup | Preserves lookups and keeps probe sequences short |
| Tight memory, very many small elements | Consider open addressing and slot layout | Reduces node/allocator metadata; avoid needlessly tiny load thresholds |
| Possible adversarial keys | Choose attack-resistant hash/collision design | Low load factor alone does not stop deliberate collisions |
| Need sorted keys and range queries | Balanced search tree or sorted array | Hashing does not guarantee order |
| Key domain is small contiguous integers | Marker array or bitset | Direct access, avoids hash overhead when domain fits |
| Only need FIFO/LIFO management | Queue/stack | No hashing cost needed when not looking up by key |
| Need highest-priority element | Heap/priority queue | Hash tables do not automatically maintain priority order |

**Decision workflow:**

1. Estimate expected `n`, key characteristics, and growth/shrink frequency.
2. Pick chaining or open addressing and define the **meaning of `m`**.
3. Estimate hit/miss query mix along with maximum latency targets.
4. Set capacity-growth, tombstone-handling, and if needed shrinking policies.
5. Verify hash/equality and exposure to collision-heavy inputs.
6. Measure on representative data: probe counts, bucket lengths, peak RAM during rehash, and throughput.

## 14. Common reasoning and implementation mistakes

### Mistake 1 — Treating `α>1` as always invalid

`α>1` can be valid in **chaining**. In **open addressing** without overflow storage, live keys cannot exceed slot count.

### Mistake 2 — Treating `α` as the fraction of non-empty buckets

In chaining, `n/m` is the **average entries per bucket**, not the percentage of non-empty buckets. One bucket can hold multiple keys, so "occupied bucket count" and `n` differ.

### Mistake 3 — Assuming a good hash eliminates all collisions

When keys outnumber buckets, collisions are unavoidable by the pigeonhole principle. Good hashes **spread** collisions rather than eliminating them.

### Mistake 4 — Benchmarking only successful lookups

Absent-key queries may scan whole buckets or long probe paths. Measure **hits** and **misses** separately, especially after heavy deletions.

### Mistake 5 — Deleting slots with `EMPTY` in linear probing

This can stop lookups early and miss live entries further down. Use tombstones or a slot-shifting algorithm proved valid for your variant.

### Mistake 6 — Inserting immediately at the first tombstone without checking for duplicates

The key being updated may exist **beyond the tombstone** in the probe sequence. Inserting immediately can create two entries with the same key, breaking invariants.

### Mistake 7 — Changing capacity without rehashing

Changing `m` alters `hash(k) mod m`. Copying old positions without redistributing can make searches follow new probe sequences and miss keys.

### Mistake 8 — Using `n/m` alone to judge open addressing with many tombstones

`n` drops on deletion, yet tombstones still affect probe sequences. Track `(n+d)/m` or apply suitable cleanup policies.

### Mistake 9 — Confusing `O(1)` expected with `O(1)` worst case

Under heavy collisions or costly hash/equality, operations can become linear. During resize, **one insertion** may also relocate all entries. Distinguish **expected**, **amortized**, and **worst-case**.

### Mistake 10 — Shrinking immediately on every deletion

If resizing triggers too easily in both directions, insert/delete sequences near the threshold cause repeated reallocations. Use hysteresis, a minimum capacity floor, or separate tombstone cleanup.

### Mistake 11 — Counting value updates as new-key insertions

In a map, updating an existing `key` does not increment `n`. Miscounting skews `α`, resize thresholds, and statistics.

## 15. Testing invariants and measuring probe counts

When building a hash table yourself, write tests against a **reference model** (such as Python's `dict`) to check logical results while measuring bucket/slot checks in your implementation.

### 15.1. Testing map logic

With the two illustrative classes above:

```python
def exercise_map(map_factory):
    table = map_factory()
    table.put("alpha", 1)
    table.put("beta", 2)
    table.put("alpha", 3)        # Update existing key.

    assert len(table) == 2
    assert table.get("alpha") == 3
    assert table.get("beta") == 2

    assert table.delete("alpha") == 3
    assert len(table) == 1

    try:
        table.get("alpha")
    except KeyError:
        pass
    else:
        raise AssertionError("Deleted key still found")

    table.put("alpha", None)     # Valid None value.
    assert table.get("alpha") is None
    assert len(table) == 2


exercise_map(lambda: ChainingMap(bucket_count=8))
exercise_map(lambda: LinearProbingMap(capacity=8))
```

The snippet above must be placed **after** the definitions of `ChainingMap` and `LinearProbingMap` in the same program. This is a basic behavior test, not a substitute for full randomized testing, performance testing, and allocation-failure scenarios.

### 15.2. Essential edge-case suite

1. Empty table: search/delete non-existent key.
2. Multiple distinct keys sharing a hash/bucket.
3. Updating an existing key: `size` does not increase.
4. Deleting keys at the **start, middle, end** of a probe chain.
5. Inserting a key into a table with tombstones, then looking up an existing key **beyond the tombstone**.
6. Triggering rehash when the table holds many keys; all old values remain retrievable.
7. Rehashing solely to clear tombstones without changing `n`.
8. Repeatedly deleting and reinserting the same key.
9. Values like `None`, `0`, or empty strings: never confused with slot markers.
10. Keys with matching hashes yet distinct equality; equal keys must have equal hashes.

### 15.3. Measuring the right metrics

Besides runtime, record:

- **Chaining:** average bucket length, maximum bucket length, key comparisons on hit/miss lookups.
- **Open addressing:** probes on hit/miss lookups, occupied-slot cluster lengths, `α_live`, and `β_used`.
- **Rehash:** reallocation count, entries moved, resize time, and peak memory.
- **Workload:** new keys, existing-key updates, deletions, percentage of unsuccessful queries.

These metrics help distinguish an **overfull table**, **accumulated tombstones**, **poorly distributed hash**, and **keys too expensive to hash/compare**.

## 16. Self-check exercises

**Exercise 1 — Computing load factor.** A chaining table has `m=10` buckets and `n=24` distinct keys. Compute `α`. Is this state valid? If 6 more new keys are added, what does `α` become?

**Exercise 2 — Same load, different distribution.** Two tables have `m=5`, `n=10`, yet one splits evenly at 2 entries/bucket while the other piles 8 entries into one bucket. Why can search times differ despite having the same `α=2`?

**Exercise 3 — Unsuccessful lookup in open addressing.** Suppose `α=0.75` and `α=0.90`. Compute `1/(1-\alpha)` in each case; explain why the results are meaningful only under the corresponding model assumptions.

**Exercise 4 — Deletion in linear probing.** With `m=7` and keys `10,17,24` all hashing to slot 3, describe positions after insertion. If `10` is deleted, why must slot 3 not become `EMPTY`? When looking up `24`, what states must be traversed?

**Exercise 5 — Live load and used load.** A table has `m=32`, `n=10` live entries, and `d=12` tombstones. Compute `α_live` and `β_used`. If rehashing at the same `m` to clear tombstones, how do those two quantities change?

**Exercise 6 — Inserting an existing key.** A map has `n=100`, `m=128`. Does calling `put("A", new_value)` when `"A"` already exists increase `n`? What happens if insertion fails to keep probing past a tombstone?

**Exercise 7 — Resizing.** With `m=16`, `n=11`, and threshold `0.70`, what decision must a new-key insertion make? If `m` increases to 32, what is `α` afterward? Why is rehashing required?

**Exercise 8 — Total cost analysis.** Explain why one insertion can take `O(n)` due to resizing yet a sequence of many insertions achieves **amortized** `O(1)` time, stating the necessary assumptions.

**Exercise 9 — Choosing structures.** Application A has heavy absent-key queries; Application B churns inserts/deletes continuously; Application C needs range queries `[a,b]` in sorted order. What metrics would you monitor, and how would you weigh hash tables vs. balanced trees?

**Exercise 10 — Designing a benchmark.** Propose a benchmark comparing two load thresholds, e.g. `0.55` and `0.80`, on the same key sets. Which query types and memory costs must be measured to avoid misleading conclusions?

### Short answer hints

- **Exercise 1:** `α=24/10=2.4`; valid in chaining. After adding 6 keys, `α=30/10=3`.
- **Exercise 3:** With `α=0.75` you get `4`; with `α=0.90` you get `10`. Those are reference formula values under uniform hashing assumptions, not direct measurements.
- **Exercise 4:** `10,17,24` land at slots `3,4,5` respectively. Deleting `10` requires a tombstone; looking up `24` passes the tombstone at 3, key `17` at 4, then reaches 5.
- **Exercise 5:** `α_live=10/32=0.3125`, `β_used=22/32=0.6875`. Clearing tombstones preserves `α_live` and drops `β_used` to `0.3125`.
- **Exercise 7:** Without resize, `12/16=0.75>0.70`; growing to 32 gives `12/32=0.375`. Positions under hashing and modulo change when capacity changes.

## 17. Key takeaway

**Load factor** `α=n/m` is the basic indicator of hash table utilization density. With **separate chaining**, `α` is the average number of keys per bucket and **can exceed 1**; key-based lookup/insert/delete take `O(1+\alpha)` expected time under well-distributed hashing. With **open addressing**, `α` must stay under 1 to maintain free slots; as `α` nears 1, especially in linear probing, probes for misses and insertions can spike. After deletion, **tombstones** separate live-key load `n/m` from used-slot load `(n+d)/m`. **Rehashing** grows, cleans tombstones, or shrinks the table, yet carries significant individual cost; geometric growth strategies can achieve **amortized `O(1)`** insertion cost under suitable conditions. Evaluate **hash distribution, query patterns, peak memory, and deletion invariants** alongside load factor to pick and operate hash tables properly.
