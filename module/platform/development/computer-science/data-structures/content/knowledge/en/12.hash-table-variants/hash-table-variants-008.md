# Linear Hashing and Incremental Bucket Growth

Suppose a system stores millions of keys in a hash table. As data grows, some buckets begin holding too many entries. A familiar expansion strategy is **allocating a larger table and redistributing all keys in one pass**. However, if each expansion must process a huge amount of data, the latency of whichever insertion triggers that expansion can spike sharply.

**Linear hashing** is a **dynamic hashing** method that tackles this differently: **each step splits only one key group/bucket**, growing the bucket count incrementally. Key routing uses a **hash level** and a **split pointer** to track which buckets have already been split and which have not.

Important: *linear hashing* is **not** *linear probing*. Both names contain the word "linear" yet refer to completely different ideas. *Linear probing* is a slot-probing scheme on collision in open addressing; *linear hashing* is a mechanism for growing bucket counts and redistributing keys one bucket at a time.

This lesson belongs to the **Hash Table Variants** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations over arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, emphasizing invariants, operations, and time/space complexity for structure selection. Here, our goal is to understand **bucket-by-bucket growth**, verify lookup path correctness, and evaluate trade-offs among latency, memory, collisions, and split frequency.

After this lesson, you will be able to:

- Describe a linear hash table's state via **initial bucket count `M`**, **level `level`**, and **pointer `split`**.
- Compute a key's bucket when both split and unsplit buckets coexist.
- Explain the rule for splitting bucket `split`, allocating a new bucket, and completing a **split round**.
- Trace inserts, lookups, updates, and deletes without needing a global directory mapping every key.
- Write an educational Python implementation using *separate chaining* that grows one bucket at a time.
- Analyze expected cost, worst case, the role of overflow buckets, and differences from **extendible hashing**.
- Recognize edge cases, common bugs, and how to test invariants.

## 1. Why Grow the Number of Buckets Incrementally?

A hash table converts key `k` into hash code `H(k)`, then applies a rule to pick a bucket. In a simple model with `N` buckets:

\[
\operatorname{bucket}(k)=H(k)\bmod N.
\]

If `N` stays fixed while keys keep arriving, the **average number of entries per bucket** rises. With *separate chaining*, chains or sub-arrays inside buckets grow longer; with disk-page organization, queries may access extra overflow pages.

### 1.1. Bulk Expansion

An ordinary hash table often grows from `N` to roughly `2N` buckets, allocating a new array and migrating every entry under the new rule:

```text
Before: [bucket 0] [bucket 1] [bucket 2] [bucket 3]

Single full-table rehash:
After:  [0] [1] [2] [3] [4] [5] [6] [7]
         \________________________________/
               redistribute every entry
```

This works well in memory when an occasional expensive rehash is acceptable. Yet in systems needing bounded **per-operation latency**, we may prefer spreading expansion work across many updates.

### 1.2. How Linear Hashing Grows

Linear hashing proceeds as:

```text
2 buckets -> 3 buckets -> 4 buckets -> 5 buckets -> ...
                 each step adds 1 bucket
```

Whenever expansion triggers, the system:

1. Selects **one bucket indicated by the `split` pointer**, not necessarily whichever bucket just overflowed.
2. Allocates **one new bucket** at the end of the active bucket index range.
3. Redistributes **only the entries from the split bucket** between the old bucket and the new bucket.
4. Advances the `split` pointer; upon completing a full round, increments the hash level.

Thus we avoid migrating every key merely to add one bucket. However, **a single split does not guarantee eliminating overflow in every bucket**; the system must still accommodate colliding entries while waiting for their bucket's turn to split.

## 2. State Model: `M`, `level`, `split`

To state the mechanics precisely, consider this standard model:

- `M`: **base** number of buckets, a fixed positive integer (e.g., `M = 2` or `M = 4`).
- `level = ℓ`: number of **completed** split rounds.
- `B = M×2^level`: number of buckets at the start of the current split round.
- `split = p`: index of the **next bucket to split**, with `0 <= p < B`.
- `N = B + p`: total **active** buckets.

**Core structural invariant:**

\[
N=M\cdot 2^\ell+p,\qquad 0\le p<M\cdot 2^\ell.
\]

This is what sets it apart from merely taking `H(k) mod N`. Mid-round, buckets span **two addressing levels**:

- Buckets with index **less than `p`** have already been split to the next hash level.
- Buckets from `p` to `B - 1` remain addressed by the current hash level.
- Newly created buckets sit from `B` to `B + p - 1`.

### 2.1. Two Consecutive Hash Functions

Define two functions:

\[
h_\ell(k)=H(k)\bmod B,
\]

\[
h_{\ell+1}(k)=H(k)\bmod (2B).
\]

To find the bucket for key `k`:

1. Compute `j = h_level(k)`.
2. **If `j < p`:** `k`'s original bucket has already split, so recompute `j = h_next(k)`.
3. Otherwise, keep the initial `j`.

Pseudocode:

```text
LOCATE(k):
    B = M * 2^level
    j = H(k) mod B
    if j < split:
        j = H(k) mod (2 * B)
    return j
```

For any key with `h_level(k) = j`, taking the remainder at the next level can yield **only `j` or `j + B`**. Consequently, after splitting bucket `j`, its entries distribute strictly between:

```text
old bucket: j
new bucket: B + j
```

No other buckets need their entries recalculated.

### 2.2. Why Are Located Indices Always Valid?

If `j >= p`, `LOCATE` returns `j` with `j < B <= N`, so the bucket exists.

If `j < p`, the higher-level output is either `j` or `j + B`. Since `j <= p - 1`, the largest possible index is `B + p - 1 = N - 1`. Hence every result lies in `[0, N - 1]`.

This short proof is critical when implementing: if code ever yields a bucket `>= N` mid-round, either the location formula or the `level/split` update logic has a bug.

## 3. How Does One Split Round Unfold?

Suppose `M = 2`. Initially:

```text
level = 0
B     = 2
split = 0
N     = B + split = 2
existing buckets: [0] [1]
```

Current hash level is `H(k) mod 2`, and the next level is `H(k) mod 4`.

### 3.1. First Split: Bucket 0

Pointer `split = 0`, so we split **bucket 0**:

```text
Before: [bucket 0] [bucket 1]

Split bucket 0:
  - allocate new bucket at index B + split = 2
  - redistribute bucket 0's entries between bucket 0 and bucket 2
    using H(k) mod 4

After:  [bucket 0] [bucket 1] [bucket 2]
level = 0, split = 1, N = 3
```

Now `h_0(k)` yields 0 or 1:

- If it yields **0**, since `0 < split = 1`, we check `h_1(k)`; the target can be 0 or 2.
- If it yields **1**, since `1 >= 1`, bucket 1 is still used directly.

### 3.2. Second Split: Bucket 1

Next we split bucket `1` and allocate new bucket `B + 1 = 3`. After redistributing bucket 1's entries with `H(k) mod 4`:

```text
existing buckets: [0] [1] [2] [3]
split increments from 1 to 2
```

Since `split = B = 2`, the current round is **complete**. Advance state:

```text
level = 1
split = 0
B     = M * 2^1 = 4
N     = 4
```

From here on, all buckets `0..3` use `H(k) mod 4`. The next round will split buckets `0, 1, 2, 3` sequentially to grow from 4 to 8 buckets.

### 3.3. General Split Rule

At level `level` with `B = M × 2^level`:

1. Split bucket `p`, creating new bucket `B + p`.
2. Partition old entries between bucket `p` and `B + p` using `h_next(k)`.
3. Set `p = p + 1`.
4. If `p == B`, set `level = level + 1` and `p = 0`.

Each split increases **`N` by exactly 1**, even at round wrap-around when both `level` and `split` update.

## 4. Numerical Example: Growing 2 → 3 → 4 Buckets

Use **illustrative** parameters (not mandatory rules for all implementations):

- `M = 2` base buckets, `H(k) = k` for non-negative integer keys.
- Target bucket capacity `C = 2`.
- Whenever inserting a new key pushes `n / (C N) > 0.80`, **split one bucket** at `split`.
- Buckets may temporarily hold more than `C` entries (or use overflow pages), since splitting does not necessarily target whichever bucket overflowed.

Insert keys `0, 2, 4, 1, 3` in order.

### 4.1. Inserting the First Three Keys

Initially `N = 2`; all even keys satisfy `k mod 2 = 0`:

```text
bucket 0: [0, 2, 4]
bucket 1: []

n = 3
C * N = 2 * 2 = 4 target slots
load = n / (C * N) = 3 / 4 = 0.75
level = 0, split = 0
```

Bucket 0 now holds **3 entries**, exceeding target capacity `C = 2`, even though global load is `0.75` and still below `0.80`. This is a **local collision/overflow**, requiring chaining or overflow pages to store entries. A global load trigger does not by itself keep every bucket within one page.

### 4.2. Adding Key 1 Triggers Splitting Bucket 0

Key `1` enters bucket 1 via `h_0(1) = 1`. Now `n = 4` and temporary load is `4 / (2 × 2) = 1.00`, exceeding `0.80`, so split bucket `split = 0`.

Compute `k mod 4` for **old keys in bucket 0**:

| Key in Bucket 0 | `k mod 4` | After Split |
| ---: | ---: | --- |
| 0 | 0 | bucket 0 |
| 2 | 2 | bucket 2 (new) |
| 4 | 0 | bucket 0 |

Result:

```text
bucket 0: [0, 4]
bucket 1: [1]
bucket 2: [2]

level = 0
split = 1
N     = 3
n     = 4
load  = 4 / (2 * 3) ≈ 0.667
```

Now looking up `k = 2` must not stop at `2 mod 2 = 0`. Because `0 < split = 1`, use the next level: `2 mod 4 = 2`, searching **bucket 2**.

Looking up `k = 4` also starts at split bucket 0, yet `4 mod 4 = 0`, so it **stays in bucket 0**.

### 4.3. Adding Key 3 Completes the Round

Before splitting, `h_0(3) = 1`; since `1 >= split = 1`, key 3 lands in bucket 1. Temporary load `n / (CN) = 5 / (2 × 3) ≈ 0.833` again exceeds threshold, triggering **split of bucket 1**:

| Key in Bucket 1 | `k mod 4` | After Split |
| ---: | ---: | --- |
| 1 | 1 | bucket 1 |
| 3 | 3 | bucket 3 (new) |

Result:

```text
bucket 0: [0, 4]
bucket 1: [1]
bucket 2: [2]
bucket 3: [3]

level = 1
split = 0
N     = 4
n     = 5
load  = 5 / (2 * 4) = 0.625
```

**Summary State Table:**

| Event | `n` | Buckets `N` After Step | `level` | `split` | Split? |
| --- | ---: | ---: | ---: | ---: | --- |
| Start | 0 | 2 | 0 | 0 | No |
| Insert 0 | 1 | 2 | 0 | 0 | No |
| Insert 2 | 2 | 2 | 0 | 0 | No |
| Insert 4 | 3 | 2 | 0 | 0 | No |
| Insert 1 | 4 | 3 | 0 | 1 | Split bucket 0 |
| Insert 3 | 5 | 4 | 1 | 0 | Split bucket 1 |

Note: **the split pointer advances along buckets `0, 1, ...`**, not in key order and not necessarily targeting the fullest bucket.

## 5. Pseudocode for the Three Key Operations

The model here is **separate chaining**: each bucket can store multiple `(key, value)` entries. For accurate lookups, the program checks not just hashes, but **compares actual keys**.

### 5.1. Looking Up a Key

```text
FIND(key):
    j = LOCATE(key)
    for each entry in buckets[j]:
        if EQUAL(entry.key, key):
            return entry.value
    return NOT_FOUND
```

There is no need to blindly search both `j` and `j + B`: **`LOCATE` selects the exact single bucket** for the current state, provided the distribution invariant holds.

### 5.2. Insert or Update

```text
PUT(key, value):
    j = LOCATE(key)
    if key exists in buckets[j]:
        update its value
        return UPDATED

    insert (key, value) into buckets[j]
    n = n + 1

    if SHOULD_SPLIT(n, bucket_count, overflow_state):
        SPLIT_ONE_BUCKET()

    return INSERTED
```

`SHOULD_SPLIT` is a **policy**: it can be driven by global load, overflow page count, or a combination. It is not a single rigid part of the `LOCATE` formula.

Under a "at most one split per update" policy, load may still remain high right after one split. Correctness is unaffected, yet chain/overflow lengths and performance must be managed via an appropriate trigger policy.

### 5.3. Splitting Bucket `split`

```text
SPLIT_ONE_BUCKET():
    B = M * 2^level
    p = split
    new_bucket_id = B + p
    assert new_bucket_id == number_of_buckets

    create empty bucket with index new_bucket_id
    old_entries = remove_all_entries_from_bucket(p)

    for each (key, value) in old_entries:
        j = H(key) mod (2 * B)
        // Since entries previously belonged to bucket p,
        // j can only be p or p+B.
        insert entry into bucket(j)

    split = split + 1
    if split == B:
        level = level + 1
        split = 0
```

At this step:

- **Do not increment `n`** when redistributing entries; logical record count has not changed.
- **No need to scan the whole table** to find keys to move; inspect only entries in bucket `p`.
- If a bucket has an overflow chain, process **every entry belonging to that logical bucket**, not just the primary page.
- New state must satisfy `N = M × 2^level + p`, and all entries must remain reachable via `LOCATE`.

## 6. Why Can We Split One Bucket While Still Finding Every Key?

Location invariant to uphold:

> Every live key–value pair `(k, v)` must reside in the exact bucket `LOCATE(k)` under the current `(level, split)` state.

### 6.1. Before Splitting

Assume the invariant holds for all keys before splitting bucket `p` at `level`. Split buckets are `0..p - 1`; bucket `p` is unsplit.

### 6.2. During the Split of Bucket `p`

For every key `k` currently in bucket `p`:

\[
H(k)\bmod B=p.
\]

Because `2B` is a multiple of `B`:

\[
H(k)\bmod (2B)\in\{p,p+B\}.
\]

We move each key to the exact matching bucket among **`p` and `p + B`**. All other buckets stay unchanged.

After incrementing `split` from `p` to `p + 1`, keys whose original bucket was `p` now route through `h_next`. Thus the lookup path of every key in the split bucket matches where it was just placed.

### 6.3. At Round Wrap-Around

Once bucket `B - 1` finishes splitting, `split = B`. At this instant, **all `B` base buckets have been split**, so every key routes by `H(k) mod 2B`.

We can set `level = level + 1` and `split = 0` without moving any entries: the new base hash is already `H(k) mod 2B`. That is why resetting the pointer to 0 **never loses** the newly created buckets.

### 6.4. What Correctness Alone Does Not Guarantee

Correct routing **does not mean** every bucket is small, free of overflow, or always `O(1)` lookup. Under poor hash distribution, one bucket may hold many entries even after splitting; the algorithm still returns accurate values, yet compares many keys.

This distinguishes **structural invariants** from **performance goals**: correctness needs accurate formulas and links; performance also needs good hashing, reasonable load, and overflow management.

## 7. Python Implementation: Growing One Bucket at a Time

Let us implement a small `Map` using:

- Integer keys and string values.
- `M = 2` initial buckets and a **soft target** `C = 2` entries/bucket, not a hard limit.
- Each bucket is a Python `list` of `(key, value)` pairs; a bucket may hold more than `C` items to model chaining/overflow.
- When load `n / (C N) > 0.80` after inserting a **new key**, perform **one** split.
- No shrinking on delete, keeping focus on incremental growth.

```python
class LinearHashMap:
    def __init__(self, base: int = 2, bucket_capacity: int = 2) -> None:
        if base < 1 or bucket_capacity < 1:
            raise ValueError("base and bucket_capacity must be positive")
        self.base = base
        self.bucket_capacity = bucket_capacity
        self.level = 0
        self.split = 0
        self.buckets: list[list[tuple[int, str]]] = [
            [] for _ in range(base)
        ]
        self.size = 0

    @property
    def bucket_count(self) -> int:
        return len(self.buckets)

    @property
    def load_ratio(self) -> float:
        # Ratio of entries to total target capacity C * N.
        return self.size / (self.bucket_capacity * self.bucket_count)

    def _locate(self, key: int) -> int:
        b = self.base * (1 << self.level)
        j = key % b
        if j < self.split:
            j = key % (2 * b)
        return j

    def _split_one(self) -> None:
        """Add exactly one bucket and redistribute the split bucket."""
        b = self.base * (1 << self.level)
        p = self.split
        assert len(self.buckets) == b + p

        old_entries = self.buckets[p]
        self.buckets[p] = []
        self.buckets.append([])  # New bucket has index b+p.

        for key, value in old_entries:
            target = key % (2 * b)
            assert target in (p, p + b)
            self.buckets[target].append((key, value))

        self.split += 1
        if self.split == b:
            self.level += 1
            self.split = 0

        assert len(self.buckets) == (
            self.base * (1 << self.level) + self.split
        )

    def put(self, key: int, value: str) -> bool:
        """Return True if new key added, False if existing key updated."""
        j = self._locate(key)
        bucket = self.buckets[j]
        for i, (stored_key, _) in enumerate(bucket):
            if stored_key == key:
                bucket[i] = (key, value)
                return False

        bucket.append((key, value))
        self.size += 1
        if self.load_ratio > 0.80:
            self._split_one()
        return True

    def get(self, key: int) -> str:
        for stored_key, value in self.buckets[self._locate(key)]:
            if stored_key == key:
                return value
        raise KeyError(key)

    def erase(self, key: int) -> bool:
        j = self._locate(key)
        bucket = self.buckets[j]
        for i, (stored_key, _) in enumerate(bucket):
            if stored_key == key:
                bucket.pop(i)
                self.size -= 1
                return True
        return False


h = LinearHashMap(base=2, bucket_capacity=2)
assert (h.level, h.split, h.bucket_count) == (0, 0, 2)

for key in [0, 2, 4]:
    assert h.put(key, f"value-{key}")
assert (h.level, h.split, h.bucket_count) == (0, 0, 2)
assert [key for key, _ in h.buckets[0]] == [0, 2, 4]

h.put(1, "value-1")  # Load 4/4 > 0.80 -> split bucket 0.
assert (h.level, h.split, h.bucket_count) == (0, 1, 3)
assert h._locate(2) == 2
assert h.get(2) == "value-2"
assert h.get(4) == "value-4"

h.put(3, "value-3")  # Load 5/6 > 0.80 -> split bucket 1.
assert (h.level, h.split, h.bucket_count) == (1, 0, 4)
assert h._locate(3) == 3
assert h.size == 5

for key in [0, 1, 2, 3, 4]:
    assert h.get(key) == f"value-{key}"

assert h.put(2, "updated") is False
assert h.size == 5
assert h.get(2) == "updated"
assert h.erase(3) is True
assert h.erase(3) is False
assert h.size == 4
```

### 7.1. Why Use `key % b` in the Example?

To make the `h_level` and `h_next` formulas transparent. For non-negative `int` keys, `key % b` is easy to compute by hand; Python also returns non-negative remainders when `b > 0` for negative keys.

**This is not a hash resilient to skewed distributions.** If many keys share the same remainder across levels, they still pile into a single bucket. Production implementations need an appropriate hash function for the key type and dataset, alongside overflow management.

### 7.2. Why Does `erase` Not Shrink the Table?

Because **growth** is the focus of the example. Deleting `k` decrements `size` while keeping `level`, `split`, and bucket count intact. That is a completely valid policy: the table may retain empty buckets after deletions while still locating all remaining keys accurately.

Supporting **shrinking** requires defining a **reverse merge** aligned with split order, rather than arbitrarily dropping empty buckets or mutating `level` directly. Section 10 outlines reverse-merge rules.

### 7.3. Costs and Limits of the Python Model

A single `_split_one` allocates one bucket list and iterates over **only the `k` entries in bucket `split`**, not all `n` entries. When a bucket holds many items, `k` can still be large. Additionally, `put` and `get` linearly scan the selected bucket's list; under extreme collisions, lookup remains `O(n)`.

In practice, linear hashing is commonly discussed with **disk-page buckets** and **overflow pages**; this list-of-lists version focuses purely on demonstrating the two-level location function and split pointer.

## 8. Load, Overflow Buckets, and Split Triggers

Notation:

- `n`: number of live key–value pairs.
- `N`: active buckets, with `N = M × 2^level + p`.
- `C`: target capacity of one bucket (e.g., entries fitting on one page).
- `α = n / N`: average entries per bucket.
- `ρ = n / (CN)`: ratio relative to **total target capacity**.

The last two quantities differ:

```text
N=3, C=2, n=4
alpha = n/N   = 4/3 ≈ 1.333 entries/bucket
rho   = n/CN  = 4/6 ≈ 0.667
```

One bucket can still overflow while `ρ` is low. For example, if all four keys land in bucket 0, that bucket holds four entries—more than `C = 2`—while other buckets stay empty.

### 8.1. Global Load Trigger Policy

Trigger a split at `p` whenever `ρ` exceeds a threshold. This is simple and maintains steady growth. However, **an overflowing bucket is not necessarily split immediately**.

Suppose `split = 0` while bucket 1 holds many keys. The next split still processes bucket 0; bucket 1 may need overflow pages while waiting. Only when `p` reaches 1 does bucket 1 split to the higher level.

### 8.2. Local Overflow Trigger Policy

Another system may trigger a split whenever an overflow page is created, yet still split **the bucket at `split`**, rather than jumping arbitrarily to whichever bucket overflowed. One can also combine load, overflow chain length, and latency limits.

Overflow strategies and split triggers are design choices; **two-level addressing semantics and sequential `split` pointer movement** form the shared core of this linear hashing model.

### 8.3. A Single Split May Not Resolve Collisions Right Away

If keys `0, 8, 16` share bucket 0 at `B = 2`, splitting bucket 0 via `mod 4` sends all three right back to bucket 0. New bucket `2` stays empty.

This does not indicate a bug; it shows **hash distribution quality** drives performance. For keys crafted to share remainders across multiple levels, overflow chains can persist across splits. Simply adding buckets does not guarantee uniform distribution.

## 9. Time and Space Complexity

Let `n` be entries in the table, `N` be active buckets, and `k_p` be entries in bucket `split` before splitting.

| Operation | Typical Cost in Model | Worst Case / Notes |
| --- | --- | --- |
| Compute bucket via `LOCATE` | `O(1)` word operations when hashing is constant | Long strings add key-hashing cost |
| Look up a key | Expected `O(1)` with controlled load/collisions | `O(n)` if one bucket holds too many entries |
| Insert/update without split | Expected `O(1)` under similar assumptions | May scan a long bucket |
| One split | `O(k_p)` to redistribute bucket `p`'s entries | If bucket length is `Θ(n)`, split takes `Θ(n)` |
| Delete a key (no merge) | Expected `O(1)` if buckets are short | `O(n)` worst case in a huge bucket |
| Full round of `B` splits | Total work moving entries encountered in each bucket | Depends on distribution and entry counts over time |
| Table memory | `O(N + n)` for bucket structures and entries | Plus overflow pages and metadata overhead as needed |

Never write "linear hashing guarantees every operation is `O(1)` worst-case." **A single split processes only one bucket**, yet that bucket can hold many entries. That is very different from claiming "a split always takes constant steps."

### 9.1. Why Can Expected Performance Be Good?

Under assumptions that:

1. The hash distributes keys fairly uniformly across active buckets.
2. Expected entries per bucket stay `O(1)` through load-driven growth.
3. Hashing and key comparisons have appropriate costs.

then `k_p` has a constant-bounded expectation, making the **expected cost of one split** small as well. If splits trigger infrequently enough or at most once per insert, updates can achieve **`O(1)` expected** cost in that model.

Do not conflate two distinct claims:

- **Expected time over key/hash distribution:** depends on statistical assumptions.
- **Amortized time over an operation sequence:** depends on growth policy and allocated total work.

Any claim combining both properties must state both sets of assumptions clearly. Adversarial keys or heavily skewed distributions can break typical expectations.

### 9.2. Disk Access Cost and Latency

Linear hashing is often used to explain dynamic hashing for external storage: a bucket corresponds to a disk page with optional overflow pages.

When looking up a key:

- Computing the bucket address is very cheap arithmetic.
- Reading the primary bucket page incurs disk I/O.
- If the entry sits in an overflow page, extra linked pages or auxiliary blocks must be read.

When splitting:

- Read all entries of logical bucket `p`, including any overflow chain.
- Write updated groups for bucket `p` and new bucket `B + p`.
- Update `level/split` metadata consistently.

I/O time can dominate, so the goal is not merely Big-O bounds on RAM operations, but **avoiding bulk index-wide redistribution** in a single pause.

### 9.3. Why Does Bucket Count Grow Linearly with Split Steps?

By invariant `N = M × 2^level + p` and each split increasing `N` by exactly 1, after `t` successful splits (with no reverse merges):

\[
N=M+t.
\]

The word "linear" in the name refers to **growing bucket counts sequentially and advancing the split pointer step by step**, not `O(n)` search time.

## 10. Can Bucket Count Shrink via Reverse Merging?

Some linear hashing variants implement **shrinking** as the exact inverse of splitting. This is an **optional design choice**; not every implementation shrinks automatically upon `erase`.

Under `N = B + p`:

- If `p > 0`, the most recently created bucket is `B + p - 1`; it can merge back into bucket `p - 1`, decrementing `p` by one.
- If `p == 0` and `level > 0`, we are at the start of a new round. To step backward one split, drop back to the previous round: decrement `level` by one, set `p = B_new - 1`, and merge the last bucket into bucket `p`.

Conceptual pseudocode:

```text
MERGE_ONE_BUCKET():
    require N > M                 // Never go below base bucket count.

    old_last = N - 1              // Most recently allocated bucket.

    if split == 0:
        level = level - 1
        B = M * 2^level
        split = B - 1
    else:
        split = split - 1

    // Now split is the "sibling" bucket receiving the entries.
    move every live entry of buckets[old_last] to buckets[split]
    remove bucket old_last
    assert N == M * 2^level + split
```

Example starting from `M = 2`, `level = 1`, `split = 0`, `N = 4`:

```text
Merge 1 step:  4 buckets (level=1, split=0)
           ->  3 buckets (level=0, split=1)
Merge next:    3 buckets (level=0, split=1)
           ->  2 buckets (level=0, split=0)
```

When merging, entries from the retired bucket must reside in the surviving bucket so **`LOCATE` under the new state** still finds them; all other entries remain untouched. Choose hysteresis between growth and shrink thresholds so repeated insert–delete cycles do not thrash table size.

**Never delete the last bucket simply because it looks empty** unless `level/split` and `LOCATE` have been updated to match. Location invariants must always hold before reclaiming memory.

## 11. Distinguishing Linear Hashing, Linear Probing, and Extendible Hashing

All three relate to hash tables, yet solve different problems.

| Feature | **Linear Hashing** | **Linear Probing** | **Extendible Hashing** |
| --- | --- | --- | --- |
| Core idea | **Grow buckets one at a time** via `level` and `split` | Resolve **collisions** by scanning consecutive slots | Dynamic hashing with **directory** and bit depths |
| Addressing mechanism | Two hash levels chosen via `split` | Start at hash, scan next slot if occupied | Use hash bits to index a directory |
| On expansion | Typically adds one bucket and splits next bucket in turn | Usually resizes slot array and rehashes many entries | Splits overflowing bucket; directory may double |
| Key metadata | `level`, `split`, bucket count | Slot states, probe sequence, tombstones on delete | Global depth, local depth, directory entries |
| Requires power-of-two directory? | No in basic model | No directory concept | Yes, directory size tied to global depth |
| Overflow buckets possible? | Yes, if a bucket awaits its split turn or hash skews | Uses probe chains/empty slots, not chaining in basic model | Optional by design, though splits target the overflowing bucket |

### 11.1. How Does Linear Hashing Differ from Linear Probing?

*Linear probing* may compute:

```text
slot(k, t) = (H(k) + t) mod capacity
```

It probes the next slot whenever a slot is occupied. There is **no split pointer** and no rule to "split bucket 0, then 1, then 2...". When expanding the whole slot array, linear probing implementations typically relocate many keys.

Conversely, *linear hashing* can use **chaining or overflow pages inside each bucket**; the word "linear" describes the steady bucket-by-bucket growth schedule and split order, **not a `+1` step in a probe sequence**.

### 11.2. Comparison with Extendible Hashing

In *extendible hashing*, when a bucket overflows, the structure splits **the specific bucket involved**, updates directory aliases, and occasionally doubles the directory when extra bits are needed.

In basic linear hashing, the split order is strictly **`p = 0, 1, 2, ...` per round**, not necessarily the overflowing bucket. In exchange, it needs no global directory like extendible hashing; target locations are computed directly from `level/split`.

Neither structure dominates every scenario. Evaluate disk vs. RAM access, key distribution, growth rate, load levels, directory overhead, overflow page counts, and per-operation latency requirements.

## 12. Applications and Design Decisions

### 12.1. Indexes Growing Over Time

A service storing records by transaction ID with continuous insertions may need a dynamic hash index. To avoid migrating every key on each capacity increase, linear hashing is a strong **bucket-management** option to evaluate.

Typical execution flow:

```text
Receive (key, value)
  -> locate bucket via level + split
  -> inspect and insert/update
  -> if policy triggers:
        split the single designated bucket
        update level + split
```

In production environments, add page allocation, metadata synchronization, logging/transactions as needed, and crash recovery. This lesson explains the **data structure algorithm**, not a full durable storage or transaction protocol.

### 12.2. When Not to Prioritize Linear Hashing

- If there are only a few hundred keys with no disk-page or rehash-latency constraints, standard library hash tables are simpler.
- If **sorted key iteration** or range queries are needed, balanced search trees or ordered indexes fit better.
- If keys form a small, dense, numbered domain, direct-access arrays or bitsets avoid hashing and bucket overhead altogether.
- If hash distribution is heavily skewed or keys are adversarial, sequential splitting alone will not keep overflow chains short; proper hashes and safeguards are needed.

### 12.3. Questions Before Implementing

1. How are **keys and equality** defined? Is hashing consistent with equality?
2. How many entries/pages fit per bucket? On overflow, what list or overflow-page format is used?
3. Are splits triggered by **global load**, **local overflow**, or a hybrid policy?
4. Is a single split's latency tolerable if the target bucket has grown very long?
5. Does data require persistence, multithreaded concurrency, or crash recovery?
6. Is table shrinking required, and under what reverse-merge policy?

## 13. Common Mistakes

| Mistake | Why Is It Wrong? | Prevention |
| --- | --- | --- |
| Using `H(k) mod N` for all keys mid-round | Split and unsplit buckets use two different levels in linear hashing | Compute `h_level`, use `h_next` only when initial bucket `< split` |
| Confusing `split` with whichever bucket overflowed | Linear hashing splits in round order | Split bucket `split` and advance pointer |
| Thinking split merely appends an empty bucket without moving entries | Keys belonging in the new bucket would stay misrouted | Redistribute all entries of the split bucket via `h_next` |
| Splitting every bucket in one step | Loses incremental growth benefit | One split creates exactly one new bucket |
| Incrementing `level` after every split | Breaks routing before the round finishes | Increment `level` only when `split == B`, then set `split = 0` |
| Forgetting to maintain `N = B + split` | Can access unallocated buckets or lose active ones | Assert the invariant after every split/merge |
| Incrementing `size` during redistribution | Double-counts logical keys, skewing load | Increment `size` only on **new** key insertions |
| Assuming a bucket can never exceed `C` items | Entries need space while awaiting their bucket's split turn | Use chaining/overflow pages or proper overflow control |
| Believing splitting always fixes collisions | Keys can collide at the next level too | Evaluate hash distribution and overflow handling |
| Confusing linear hashing with linear probing | Uses wrong formulas and growth mechanics | Distinguish split pointers from probe sequences |
| Calling every operation strictly `O(1)` | A bucket can grow long, making a split `O(k_p)` | State expected assumptions and worst cases |
| Dropping an arbitrary empty bucket to shrink | Breaks the two-level location formula | Reverse-merge strictly in reverse split order |
| Skipping equality checks inside a bucket | Colliding keys get treated as equal | Compare actual keys before returning values |
| Mutating keys in ways that change hash while stored | Lookups can route to the wrong bucket | Keep keys immutable, or delete/re-insert on change |
| Updating `level/split` metadata mid-migration | Concurrent queries observe broken state | Design proper locking, transactions, or crash recovery |

### 13.1. Invariant Verification Checklist

After each `put`, `erase`, or `split`, you can assert:

- `len(buckets) == M * 2**level + split`.
- `0 <= split < M * 2**level`.
- For every stored `(k, v)`, `LOCATE(k)` points to the bucket actually holding that pair.
- Every logical key appears only once; every `get(k)` returns the right value.
- `size` equals the exact sum of live pairs across all buckets.
- Each split increases bucket count by 1 without changing `size`.
- After a full split round, `level` increments by 1 and `split` resets to 0 with zero lost entries.

In programming exercises, compare `Map` behavior against a standard `dict` and include colliding key cases. In this knowledge lesson, code snippets serve as **examples for learning and analysis**, not a substitute for dedicated QA/testing stages.

## 14. Practice Exercises

**Exercise 1 — State Formula.** Given `M = 4`, `level = 1`, and `split = 3`, how many buckets currently exist? Which base buckets have already split in the current round? What index range do the newly added buckets occupy?

**Exercise 2 — Two-Level Addressing.** Suppose `M = 2`, `level = 0`, `split = 1`, `H(k) = k`. Compute `LOCATE(k)` for keys `0, 1, 2, 3, 4, 5`.

**Exercise 3 — Simulation.** With `M = 2`, `C = 2`, threshold `ρ > 0.80`, and inserted keys `0, 2, 4, 1, 3`, record `(level, split, N)` after each insertion. Which keys switch buckets during splits?

**Exercise 4 — Which Bucket Splits?** At `level = 1`, `M = 2`, `split = 1`, bucket 3 is very crowded while bucket 1 has few entries. If policy triggers one split, which bucket gets split? Why?

**Exercise 5 — Proving the Invariant.** Before splitting bucket `p`, a key `k` sitting there satisfies `H(k) mod B = p`. Prove `H(k) mod 2B` can take only two values: `p` or `p + B`.

**Exercise 6 — Fixing a Bug.** An implementation locates buckets using `H(k) % len(buckets)` for all keys. Show why this formula fails when `M = 2`, `level = 0`, `split = 1`, and `k = 4`.

**Exercise 7 — Cost.** A split processes a bucket with `k_p = 200` entries while the whole table holds 1,000,000 entries. Does the split's main cost depend on `k_p` or total `n`? What changes if all 1,000,000 entries sit inside the split bucket?

**Exercise 8 — Linear Hashing or Linear Probing?** Distinguish the two methods by goal, addressing formula, and growth mechanism. Which one uses a split pointer?

**Exercise 9 — Reverse Merge.** Given `M = 2`, `level = 1`, `split = 0`, `N = 4`, find the state after one reverse merge and identify which trailing bucket merges into which bucket.

**Exercise 10 — Structure Selection.** One disk-backed index grows incrementally and must avoid bulk full-table rehashes in a single operation. Another system needs to scan all keys in ascending order. For each system, explain why linear hashing fits or does not fit.

**Exercise 11 — Test Design.** List at least six test cases for `LOCATE`, `SPLIT_ONE_BUCKET`, and `PUT`, specifically covering round completion, duplicate keys, and overflowing buckets.

<details>
<summary>Answer Hints</summary>

1. `B = M × 2^level = 4 × 2 = 8`, `N = B + p = 8 + 3 = 11` buckets. Base buckets `0, 1, 2` have already split; new buckets are `8, 9, 10`.
2. `h_0(k) = k mod 2`. If 0, use `k mod 4`. Results are `[0, 1, 2, 1, 0, 1]` for `k = [0, 1, 2, 3, 4, 5]`.
3. States after each insert: `(0,0,2)`, `(0,0,2)`, `(0,0,2)`, `(0,1,3)`, `(1,0,4)`. Splitting bucket 0 moves key 2 to bucket 2; splitting bucket 1 moves key 3 to bucket 3.
4. Split bucket `split = 1`, not bucket 3. The pointer advances sequentially through the round; bucket 3 may need chaining/overflow pages while waiting or another overflow policy.
5. By Euclidean division, `H(k) = qB + p`. Taking remainder mod `2B`: if `q` is even, result is `p`; if `q` is odd, result is `B + p`.
6. `len(buckets) = 3` so `4 mod 3 = 1`, yet original bucket `4 mod 2 = 0` already split; it must use `4 mod 4 = 0`. Returning bucket 1 via `mod 3` is wrong.
7. Splitting inspects only entries in bucket `p`, so redistributing `200` entries costs `O(200)` in this model without scanning one million entries. If bucket `p` itself held one million entries, that split could cost `Θ(n)`.
8. Linear hashing grows buckets sequentially via `level/split` and routes using two hash levels; linear probing uses `(H(k) + t) mod capacity` to find open slots/keys in open addressing. Only linear hashing in this model uses a split pointer.
9. After one merge: `level = 0`, `split = 1`, `N = 3`. Trailing bucket `3` merges back into bucket `1`.
10. A growing disk index benefits from splitting one bucket at a time, avoiding huge bulk rehash pauses. Ascending key traversal is not directly supported by linear hashing; an ordered search tree or auxiliary index is better suited.
11. Examples: empty table; key routing to unsplit bucket; key routing to split bucket; inserting many keys into same bucket; inserting duplicate key to update value without increasing `size`; splitting an empty bucket; splitting a bucket with overflow pages; splitting the final bucket of a round to increment `level`/reset `split = 0`; looking up all keys after every split; deleting keys and checking remaining keys.

</details>

## 15. Summary

**Linear hashing grows the number of key groups incrementally by splitting one bucket at a time via the `split` pointer.** With `B = M × 2^level` and `N = B + p`, keys are routed via `H(k) mod B`; if the base bucket has already split (`j < p`), use `H(k) mod 2B`. Each split creates **one new bucket `B + p`**, redistributes **only bucket `p`**, and increments `p`. At round end, increment `level` and reset `split = 0`.

Its main strength is **avoiding full-table rehashing in a single growth pause**. In return, you must maintain the two-level hash invariant, manage overflow buckets, and remember that a split can still cost `O(k_p)` if the split bucket holds many items. It is a form of **dynamic hashing**, fundamentally distinct from *linear probing* and from *extendible hashing*'s directory structure. Choosing it depends on key distribution, load, latency bounds, memory, and whether data lives in RAM or on disk.
