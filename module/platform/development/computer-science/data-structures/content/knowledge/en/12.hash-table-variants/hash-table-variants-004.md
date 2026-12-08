# Cuckoo Hashing and Key Displacement Chains on Insertion

## 1. Scenario: Fast Lookup, Yet Insertion May "Evict" Multiple Keys

In an ordinary hash table, two keys can collide at the same position. **Separate chaining** places multiple keys in a bucket; **linear probing** scans subsequent slots. **Cuckoo hashing** uses a different idea: **each key has a small number of predetermined valid positions**, and when a desired slot is occupied, the new key **evicts the resident key** to its alternate position.

The name evokes the cuckoo bird pushing other eggs out of a nest. In the algorithm, one insertion can trigger a **key displacement chain** (*kick-out chain*):

```text
Insert key K:

candidate slot of K holds A
    └─ K takes that slot, evicts A
          └─ A's alternate slot holds B
                └─ A takes the spot, evicts B
                      └─ B's alternate slot is empty
                            └─ place B, insertion succeeds
```

The notable property is that **lookup is highly predictable**: in the two-hash-function variant, finding key `k` requires checking **at most two candidate slots**. In return, **inserting a new key** may trigger multiple relocations, or even require rebuilding the table upon encountering an unresolvable cycle.

In the **Hash Table Variants** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, this lesson focuses on **placement invariants, find/insert/delete operations, time complexity, and memory cost** to understand when cuckoo hashing fits better than chaining, open addressing, or other structures such as arrays, linked lists, stacks, queues, trees, heaps, and graphs.

**After this lesson, you will be able to:**

1. State the invariant "every key must reside in one of its candidate slots" of cuckoo hashing.
2. Trace a displacement chain across two tables without losing evicted keys.
3. Explain why **lookup and deletion** inspect only a fixed number of slots, while **insertion** can take longer.
4. Distinguish **displacement cycles**, **infeasible placements**, kick limits, and **rehashing**.
5. Analyze load factor over **total slots**, expected/amortized cost, peak memory, and advanced variants.

## 2. Base Model: Two Tables, Two Hash Functions

Consider the common educational variant with:

- Two arrays `T1` and `T2`, each of `m` slots.
- Two hash functions `h1(k)` and `h2(k)`, returning indices in `0..m-1`.
- Each slot is empty or holds **at most one key–value entry**.
- `n` is the number of distinct live keys.

**The most important invariant:**

\[
\forall k\text{ stored},\qquad
k\text{ resides at }T_1[h_1(k)]
\quad\text{or}\quad
T_2[h_2(k)].
\]

If `k` is a map key, its associated value always **moves along with the key**. If it is a set, only the key needs storage.

```text
                         h1(k)
                    ┌────────────┐
                    ▼            │
                  T1[i]          │
                    ▲            │
Key k ──────────────┤            │
                    ▼            │
                  T2[j]          │
                    ▲            │
                    └────────────┘
                         h2(k)

k is stored in only one of its two candidate slots, not both.
```

The diagram depicts **two location choices**. We do not need a long list of entries per bucket or scanning across consecutive slots to find an existing key.

### 2.1. Can a Single Table with Two Positions Work?

There are cuckoo variants using **one table** with multiple hash functions, or **buckets** holding multiple slots. This lesson chooses **two separate tables** to clearly distinguish the first and second positions. Representations can differ in memory layout, load thresholds, and displacement rules; do not apply one variant's exact invariants blindly to another.

### 2.2. What Role Do the Two Hash Functions Play?

From a design standpoint, the two hash functions should provide **well-spread, weakly dependent** slot choices for the expected key distribution. If all keys share the same pair of slots, those two slots cannot hold more than two keys regardless of how empty the rest of the table is.

Example:

```text
h1(A) = h1(B) = h1(C) = 2
h2(A) = h2(B) = h2(C) = 4

Only two candidate slots exist:
T1[2] or T2[4]

Three keys A, B, C cannot coexist in these two slots.
```

Changing capacity or **changing the hash family/seed** can generate different candidate slots. Repeating the exact same two hash functions on a table of the same size will not resolve an infeasible configuration.

## 3. Lookup: At Most Two Candidate Slots

For key `k`:

```text
FIND(k):
    i = h1(k)
    if T1[i] holds key equal to k:
        return entry at T1[i]

    j = h2(k)
    if T2[j] holds key equal to k:
        return entry at T2[j]

    return NOT_FOUND
```

**Correctness** follows directly from the invariant: if `k` exists, it must be at `T1[h1(k)]` or `T2[h2(k)]`. When neither slot holds `k`, we conclude the key is absent.

Example with `m=5`:

```text
h1(k) = k mod 5
h2(k) = floor(k / 5) mod 5

T1[1] = 1
T2[2] = 11

Find 11:
    Check T1[h1(11)=1] = 1   → mismatch
    Check T2[h2(11)=2] = 11  → found
```

Here `h1` and `h2` are merely **simple functions for illustrating non-negative integer keys**; they are not recommended hash choices for production deployments.

### 3.1. Lookup Cost

Assuming hash evaluation and key comparison are `O(1)`:

- Found in `T1`: at most one slot.
- Found in `T2`: at most two slots.
- Not found: also at most two slots.

Thus **the number of accessed locations is bounded by a constant**, even when both slots are occupied. This is a strong advantage for systems with many **absent-key queries**.

Still, separate **slots inspected** from **key-processing time**: hashing a very long string or comparing complex keys can cost more than `O(1)`. If accessing external memory, two random memory reads still carry substantial real-world cost.

## 4. Key Deletion: No Tombstones Needed in the Two-Slot Model

To delete `k`, inspect both candidate positions; if found, clear that slot to empty and decrement `size`.

```text
DELETE(k):
    if T1[h1(k)] holds k:
        clear that slot
        size = size - 1
        return true

    if T2[h2(k)] holds k:
        clear that slot
        size = size - 1
        return true

    return false
```

**Why are tombstones unnecessary unlike linear probing?** In linear probing, deleting a middle slot in a probe chain and turning it into `EMPTY` can make later keys unreachable. In two-position cuckoo hashing, lookup **always jumps directly to each key's candidate slots** based on its own hashes; it does not walk past deleted keys' slots. Clearing a deleted slot therefore **never blocks the lookup path** of another key.

In this model, both lookup and deletion check `O(1)` slots. Ensure there are no duplicate keys and the target entry is genuinely removed. **Deletion does not force other keys to move**, unless an implementation deliberately runs a reorganization policy.

## 5. Insertion: How Does a Displacement Chain Start?

For a new key `k`, we can first try placing it at `T1[h1(k)]`:

1. If the slot is empty, write `k` and finish.
2. If the slot holds key `x`, write `k` there and **keep `x`** as the displaced key to relocate.
3. Move `x` to its alternate position `T2[h2(x)]`.
4. If that `T2` slot holds `y`, write `x` and evict `y` to `T1[h1(y)]`.
5. Repeat until an empty slot is reached **or** a stop condition triggers a table rebuild.

```text
insert(k):
    try T1[h1(k)]
        if occupied, evict x
    try T2[h2(x)]
        if occupied, evict y
    try T1[h1(y)]
        if occupied, evict z
    ...
```

A common bug is overwriting a slot without **preserving the evicted key** for continued placement. Overwriting without saving the old key immediately loses data.

### 5.1. Why Call It a "Kick-Out Chain"?

Each key placement can displace another key. Thus a single insertion **does not touch only the new key**, but alters the positions of several existing keys. This gives cuckoo hashing its signature profile:

- **Lookup:** fixed number of inspected slots.
- **Delete:** fixed number of inspected slots.
- **Insert:** number of relocations can vary widely by configuration.

Unlike dynamic array insertion that shifts a contiguous segment, modified slots can be **scattered** across both tables.

## 6. Example of Four Insertions Creating a Multi-Step Displacement Chain

Choose two tables `T1`, `T2`, each with `m=5` slots, and rules:

\[
h_1(k)=k\bmod5,\qquad
h_2(k)=\left\lfloor\frac{k}{5}\right\rfloor\bmod5.
\]

Insert **1, 11, 0, 5** in order. Illustrative policy: **new keys always try `T1` first**; an evicted key moves to the other table.

### Step 1 — Insert 1

`h1(1)=1`, `T1[1]` is empty, so write `1`.

```text
Index:     0    1    2    3    4
T1:       [·,   1,   ·,   ·,   ·]
T2:       [·,   ·,   ·,   ·,   ·]
```

### Step 2 — Insert 11

`h1(11)=1`. Slot `T1[1]` holds `1`:

1. Write `11` into `T1[1]`, evicting `1`.
2. Key `1` has `h2(1)=0`; `T2[0]` is empty, write `1`.

```text
Index:     0    1    2    3    4
T1:       [·,  11,   ·,   ·,   ·]
T2:       [1,   ·,   ·,   ·,   ·]
```

### Step 3 — Insert 0

`h1(0)=0`, `T1[0]` is empty. Write `0`:

```text
Index:     0    1    2    3    4
T1:       [0,  11,   ·,   ·,   ·]
T2:       [1,   ·,   ·,   ·,   ·]
```

### Step 4 — Insert 5 and Trace the Displacement Chain

Key `5` has `h1(5)=0`, yet `T1[0]` holds `0`. Steps:

| Turn | Key to Place | Slot Tried | Evicted Key | Intermediate Result |
| ---: | ---: | --- | ---: | --- |
| 1 | 5 | `T1[0]` | 0 | `T1[0]=5` |
| 2 | 0 | `T2[h2(0)=0]` | 1 | `T2[0]=0` |
| 3 | 1 | `T1[h1(1)=1]` | 11 | `T1[1]=1` |
| 4 | 11 | `T2[h2(11)=2]` | None | `T2[2]=11`, insertion succeeds |

```text
Final state:

Index:     0    1    2    3    4
T1:       [5,   1,   ·,   ·,   ·]
T2:       [0,   ·,  11,   ·,   ·]

Displacement path:
   5 → T1[0] → evicts 0
   0 → T2[0] → evicts 1
   1 → T1[1] → evicts 11
  11 → T2[2] → empty slot
```

After insertion, every key remains present exactly once. For example, `11` moved from `T1[h1(11)=1]` to `T2[h2(11)=2]` — both are valid.

**Observation:** `T2[h2(5)=1]` was actually empty; a strategy that checks both candidates of the new key upfront could place `5` into `T2[1]` without any displacement chain. The example deliberately **always starts at `T1`** to show how displacement chains arise; relocation counts depend on the insertion policy, not only the key set.

### 6.1. Counting Keys and Load Factor Correctly

Two tables total `2m=10` slots, holding `n=4` keys. The load factor over **total capacity** is:

\[
\alpha_{\text{total}}=\frac{n}{2m}=\frac{4}{10}=0.4.
\]

Do not confuse `4/5=0.8` with total utilization across both tables: that is `n/m` when `m` is the size **per table**, not total slots.

## 7. Insertion Pseudocode with a Kick Limit

If key evictions continue indefinitely, the algorithm may enter a cycle. Therefore, a practical design needs a `MAX_KICKS` limit or cycle detection, followed by **rehash/rebuild**.

```text
INSERT_NEW(k):
    require k does not already exist
    save state needed to recover if insertion fails

    carry = k
    side = 1

    repeat at most MAX_KICKS times:
        i = h1(carry) if side = 1, else h2(carry)

        if T[side][i] is empty:
            T[side][i] = carry
            size = size + 1
            return SUCCESS

        swap carry and T[side][i]
        side = the other table

    restore state or collect all live keys into temporary storage
    REHASH with new candidate positions, including the key to insert
```

**Explanation of `carry`:** it is always the key **currently without a home in either table**. When swapped with an occupied slot, the displaced resident becomes the new `carry`; the newly placed key is never lost.

**Crucial for atomicity:** upon hitting the kick limit, intermediate steps have already overwritten multiple slots. You must not simply throw an exception and discard `carry`, as that would lose an existing key. Two approaches:

1. **Rollback:** save necessary changes and restore the initial slots before reporting failure.
2. **Rebuild:** collect all live key–value pairs, including the evicted key and new key, and build a fresh table; publish the new table only upon success.

In an actual map, when inserting an **already existing** key, you must **check both candidate slots first** and update its value in place, without creating duplicates or incrementing `size`.

## 8. Educational Python Implementation: Two Tables with Rollback on Failure

The class below stores a **set of non-negative integers** without values, keeping focus on placement invariants and relocations. Both `h1/h2` are deliberately simple; the class **does not auto-rehash**, instead rolling back state and raising an error when the displacement chain exceeds the limit. Later sections explain completing this with rebuilds.

```python
class CuckooIntSet:
    _EMPTY = object()

    def __init__(self, slots_per_table=5):
        if slots_per_table < 2:
            raise ValueError("Each table needs at least 2 slots")
        self.m = slots_per_table
        self.t1 = [self._EMPTY] * self.m
        self.t2 = [self._EMPTY] * self.m
        self.size = 0

    def _check_key(self, key):
        if type(key) is not int or key < 0:
            raise TypeError("Example supports non-negative int only")

    def h1(self, key):
        return key % self.m

    def h2(self, key):
        return (key // self.m) % self.m

    def contains(self, key):
        self._check_key(key)
        return (
            self.t1[self.h1(key)] == key
            or self.t2[self.h2(key)] == key
        )

    def add(self, key):
        self._check_key(key)
        if self.contains(key):
            return False

        # Keep snapshot so no key is lost if displacement fails.
        before_t1 = self.t1[:]
        before_t2 = self.t2[:]

        carry = key
        side = 0                       # Start at T1.
        max_kicks = 2 * self.m

        for _ in range(max_kicks):
            table = self.t1 if side == 0 else self.t2
            index = self.h1(carry) if side == 0 else self.h2(carry)

            if table[index] is self._EMPTY:
                table[index] = carry
                self.size += 1
                return True

            table[index], carry = carry, table[index]
            side = 1 - side            # Switch to the other table.

        # Restore state without dropping old keys or changing size.
        self.t1 = before_t1
        self.t2 = before_t2
        raise RuntimeError(
            "Could not place key with current hashes; rehash needed"
        )

    def discard(self, key):
        self._check_key(key)
        i = self.h1(key)
        if self.t1[i] == key:
            self.t1[i] = self._EMPTY
            self.size -= 1
            return True

        j = self.h2(key)
        if self.t2[j] == key:
            self.t2[j] = self._EMPTY
            self.size -= 1
            return True
        return False

    def snapshot(self):
        def visible(table):
            return [
                None if value is self._EMPTY else value
                for value in table
            ]
        return visible(self.t1), visible(self.t2)

    def check_invariants(self):
        keys = set()
        for i, key in enumerate(self.t1):
            if key is self._EMPTY:
                continue
            assert self.h1(key) == i
            assert key not in keys
            keys.add(key)

        for i, key in enumerate(self.t2):
            if key is self._EMPTY:
                continue
            assert self.h2(key) == i
            assert key not in keys
            keys.add(key)

        assert len(keys) == self.size


s = CuckooIntSet(5)
for key in (1, 11, 0, 5):
    assert s.add(key)
    s.check_invariants()

print(s.snapshot())
# ([5, 1, None, None, None], [0, None, 11, None, None])

print(s.contains(11))   # True
print(s.contains(99))   # False
print(s.add(11))        # False: do not add duplicate key
print(s.discard(0))     # True
print(s.discard(0))     # False: already absent
s.check_invariants()
```

In `snapshot()`, `None` is only used to **display empty slots**; the set does not accept `None` as a key. The internal marker `_EMPTY` is compared by **object identity `is`**, avoiding confusion with any valid key.

### 8.1. Intentionally Creating an Unplaceable Trio

With `m=5` and the example functions, the three keys `0`, `25`, `50` share only **two candidate slots** `T1[0]` and `T2[0]`:

```python
small = CuckooIntSet(5)
assert small.add(0)
assert small.add(25)

before = small.snapshot()
try:
    small.add(50)
except RuntimeError as error:
    print(type(error).__name__)  # RuntimeError

assert small.snapshot() == before
assert small.size == 2
assert small.contains(0)
assert small.contains(25)
assert not small.contains(50)
small.check_invariants()
```

This is an example of an **infeasible placement** under the two current hash functions, not because the overall table is full: there are 10 total slots and only two were occupied before trying the third key. **Low load does not guarantee every key set can be inserted.**

### 8.2. Limitations of the Demo Code

- `h1(k)=k%m` and `h2(k)=(k//m)%m` are **not independent enough** and do not resist inputs crafted to collide. Use only for hand tracing.
- Copying `before_t1` and `before_t2` costs extra `O(m)` space and time **per insertion**, so this **does not achieve the expected `O(1)` insertion cost** of an optimized cuckoo implementation. That choice is intentional to keep rollback clear.
- Limiting to `2m` kicks can stop a long chain **even when a valid placement exists**. When hitting the limit, a production version should try another strategy, rehash, or fail cleanly.
- Lacks table growth, shrinking on delete, concurrency, iterators, map value storage, and hash-flooding protection.
- If using object keys in a real map, ensure **consistent hash and equality** and relocate the entire `(key, value)` entry, not just the key.

## 9. Graph View: Keys Are Edges Connecting Two Slots

A deeper view of cuckoo hashing is as a **bipartite graph**:

- Each slot `T1[i]` is a vertex on the left.
- Each slot `T2[j]` is a vertex on the right.
- Each key `k` is an **edge connecting** `T1[h1(k)]` and `T2[h2(k)]`.
- Storing key `k` in a slot corresponds to **orienting/assigning that edge to one of its two endpoint vertices**, with each vertex holding at most one assigned edge.

```text
T1 side                         T2 side

   T1[0] ─── key 0 ─────────── T2[0]
      │                         │
      └────── key 5 ──────── T2[1]

   T1[1] ─── key 1 ─────────── T2[0]
      │
      └────── key 11 ─────── T2[2]
```

A displacement chain corresponds to **flipping the chosen endpoint** of edges along a path until reaching an unoccupied vertex.

### 9.1. When Is Placement Impossible?

If a group of `r` keys collectively has access to only `s` **distinct** candidate positions and `r>s`, they certainly cannot all fit. For example, keys `0, 25, 50` have exactly two candidate slots, so `r=3>s=2`.

In the two-table graph model, each connected component can have its edges assigned to vertices only if its structure satisfies appropriate conditions; in particular, a component with **more edges than vertices** is guaranteed infeasible. In an undirected pseudograph with no constraints beyond "each edge picks one endpoint, each vertex holds at most one edge," having **at most one independent cycle** per connected component is sufficient for a valid placement.

**Distinguish two situations:**

- **An algorithm's displacement chain loops:** a particular placement policy may walk in circles without making progress.
- **No valid placement exists at all:** candidate slots are too tightly constrained.

A **single cycle in the graph does not necessarily make the table infeasible**: edges around a single cycle can be assigned one per vertex around the cycle. Do not conclude "seeing a cycle guarantees failure." An **augmenting path** search (such as BFS) or different eviction choice may succeed even when naive kicking loops.

## 10. Recovering from a Failed Displacement Chain: Rehash and Rebuild

When relocations exceed the threshold, a dynamic cuckoo implementation typically:

1. Collects **all existing entries** plus the newly failing entry. For a map, keep both `key` and `value`.
2. Chooses **two new hash functions** or a new seed; depending on policy, may grow the table size.
3. Allocates two fresh tables and inserts all entries under their new candidate pairs.
4. If it fails again, retries with another seed/capacity within a **designed retry limit**.
5. Publishes the new tables only after all entries are successfully placed, so failed operations never corrupt live state.

```mermaid
flowchart TD
    A[Insert new key] --> B{One candidate slot empty?}
    B -->|Yes| C[Place key and finish]
    B -->|No| D[Evict resident along displacement chain]
    D --> E{Found empty slot?}
    E -->|Yes| C
    E -->|No, limit exceeded| F[Rollback or collect all live entries]
    F --> G[Change hash seed and/or grow capacity]
    G --> H[Rebuild into new tables]
    H --> I{All entries placed?}
    I -->|Yes| J[Publish new tables]
    I -->|No| K[Try another seed/size or fail gracefully]
```

**Rehashing is not merely copying old positions verbatim.** When hash functions or `m` change, `h1(k)` and `h2(k)` can change. Every entry must have its **candidate positions recomputed** and be placed according to the new table's invariants.

### 10.1. Rebuild Cost

A single rebuild may have to:

- Initialize `2m'` new slots: `O(m')`.
- Iterate old entries and re-insert `n` entries: cost depends on relocation counts and success probability.
- Hold old and new tables simultaneously: creating a higher **peak memory** than steady state.

Under an appropriate random-hash model and sufficiently low load, average-case analysis can show rebuild cost amortized over sequences of insertions. However, **you cannot promise every rebuild succeeds on the first try**, nor apply that expected result to weak hash functions or adversarially chosen keys.

### 10.2. When to Change Seed vs. Grow the Table?

If keys share the same two slots due to poor hashing, **changing the seed or hash family** alters the collision structure. If the table is approaching the variant's load threshold, **increasing slot count** improves the probability that a valid placement exists.

In practice, both are often combined. Under tight memory budgets, try a new seed first; after repeated failures or high load, grow capacity or switch strategies. Always cap retries or report errors to avoid hanging the application.

## 11. Cuckoo Hashing Load Factor: Measured Over Total Slots

With **two tables of `m` slots each**, physical slot count is `2m`. Define clearly:

\[
\alpha=\frac{n}{2m}.
\]

This is the load factor over **total capacity**; some texts use `m` for **total slots** or write `n/m` where `m` is per-table slots. When comparing numbers, check the **denominator** first.

| `n` Keys | `m` Slots per Table | Total Slots | `α=n/(2m)` |
| ---: | ---: | ---: | ---: |
| 4 | 5 | 10 | 0.40 |
| 6 | 8 | 16 | 0.375 |
| 8 | 10 | 20 | 0.40 |
| 9 | 10 | 20 | 0.45 |

### 11.1. Why Can't It Fill Up to 100%?

Unlike linear probing which can use remaining empty slots elsewhere, cuckoo hashing gives each key only **two candidate slots**. A colliding component can become unplaceable **even while much of the table remains empty**. As load rises, the likelihood of forming overly constrained clusters also grows.

For **classical two-choice, two-table cuckoo hashing with sufficiently random hashes and no stash or multi-slot buckets**, the typical feasibility threshold lies **near 50% of total slots** in large-scale theoretical models. This number is **not a hard universal rule for all implementations**: real hash functions, kick limits, path-selection heuristics, and variants affect insertion success rates.

If higher space utilization is needed, consider **more hash choices**, **multi-slot buckets**, or a small **stash**, each altering invariants and complexity.

### 11.2. Low Load Can Still Fail

For example, three keys sharing two candidate slots in a ten-slot table have load `3/10=0.3`, yet still **have no valid placement** for all three. Thus `α` alone cannot guarantee success: hash pair distribution quality is also essential.

## 12. Complexity Analysis

Consider a table with `n` live keys, two tables of `m` slots each, assuming fixed-length key hashing and equality cost `O(1)`.

| Operation | Slots Accessed / Cost in Model | Notes |
| --- | --- | --- |
| `find(k)` | At most 2 slots, **`O(1)` worst-case in slot count** | Excludes long-key hash/equality cost |
| `contains(k)` | At most 2 slots, `O(1)` in slot count | Includes unsuccessful queries |
| `delete(k)` | At most 2 slots, `O(1)` in slot count | No shifting chain like linear probing |
| `update(k, v)` for existing key | At most 2 slots, `O(1)` in slot count | Does not change `n` |
| Insert when a candidate slot is empty | `O(1)` | Direct placement |
| Insert with `k` kicks | `O(k+1)` | Can cause scattered writes |
| Insert requiring rebuild | Can be `O(m+n)` or higher on one call | May require multiple seed/capacity attempts |
| Iterate all elements | Typically `O(m+n)` or `O(m)` scanning slots | No natural key ordering |

**An individual insertion has no `O(1)` worst-case guarantee.** Under suitable independent-hash assumptions, load below the safe threshold, and a proper rebuild policy, theoretical analyses of cuckoo hashing can show **expected or amortized `O(1)` insertion time**. Always state the exact guarantee and assumptions; implementations with capped kicks, full-table-copy rollbacks, or unbounded retries have different actual costs.

### 12.1. Memory

Two tables use `2m` slots plus metadata, so container storage is **`O(m)`**. If entries are separately allocated objects, add the memory for keys/values and pointers.

Because classical load factor often must stay below roughly 0.5 of **total slots**, the structure retains relatively many empty slots compared to live keys. This is the price paid for a fixed number of lookup probes. During rebuilds, old and new tables may coexist, increasing peak memory.

### 12.2. Comparison with Other Hash Tables

| Criterion | Separate Chaining | Linear Probing | Two-Table Cuckoo |
| --- | --- | --- | --- |
| Key placement | Bucket holds multiple entries | Probes along slot sequence | One of two candidate slots |
| Lookup | Depends on bucket length | Depends on probe count | At most two candidates |
| Insertion | Usually does not evict other buckets' entries | Finds empty slot along probe chain | May trigger chain of evictions |
| Deletion | Remove entry from bucket | Needs tombstones or backward shift | Clear slot holding key |
| Increasing load | Bucket chains grow longer | Probe clusters grow longer | More likely to hit unplaceable components |
| Downside | Node metadata / scattered pointers | Clustering, tombstones | Long kick chains, rebuilds, and spare empty slots |

No structure is "fastest" for every workload. If an application is constrained by **lookup** latency, cuckoo is worth considering; if it experiences heavy insertions at high load and needs simpler operations, another hash table variant may fit better.

## 13. Advanced Variants

### 13.1. More Than Two Hash Functions

Give each key `d≥3` candidate slots. This reduces the chance of hitting an unplaceable configuration at the same load, yet lookup must inspect **at most `d` slots**, and insertion has more branches to manage. When `d` is constant, slot lookups remain `O(1)`.

### 13.2. Bucketized Cuckoo Hashing

Instead of one slot per candidate position, each candidate position is a **bucket of `b` slots**. A key can sit in any slot inside one of its candidate buckets. This can raise container utilization, while lookup must scan entries inside the buckets: with `d` buckets and `b` slots per bucket, maximum inspected slots is around `d×b`, still constant if `d, b` are fixed.

### 13.3. Stash

A small **stash** holds keys that temporarily cannot fit in primary slots. Lookups must check the stash as well (or use a helper structure). A stash lowers rebuild frequency, yet adds memory and alters the strict two-slot lookup bound.

### 13.4. Search-Based Eviction Paths

Instead of always evicting along a single arbitrary chain, some implementations search for an **augmenting path** from candidate slots to an empty slot, such as via BFS over the dependency graph. This can shorten relocations or find valid placements missed by naive kicking, at the expense of path-search overhead and temporary metadata.

Each variant has **its own invariants**; do not assume "checks exactly two slots" still holds if you add buckets, a stash, or extra hash functions.

## 14. Applications and Selection Guidance

### 14.1. Workloads with Many Absent-Key Queries

Suppose a service checks whether an identifier belongs to an allowlist. With two-choice cuckoo hashing, even missing IDs require inspecting only two candidate slots. This helps when **bounding memory accesses** per lookup matters.

However, computing hashes can still be significant if keys are long strings; to confirm real latency, measure hashing, equality, cache behavior, and concurrency together.

### 14.2. Lookup Tables on Latency-Sensitive Paths

In packet classification, event filtering, or code lookup systems, predictable **lookup** bounds can outweigh occasional slower **inserts**. Consider:

- Ratio of hits vs. misses.
- Frequency of insertions and deletions.
- Maximum tolerable insert latency spike.
- Spare RAM budget and rebuild time.
- Behavior under adversarial hash inputs.

### 14.3. When to Consider Another Structure

- Need ordered key iteration or range queries: **balanced search tree**.
- Keys form a small, dense integer range: **direct-address array / bitset** can be simpler.
- Heavy insertions at very high load: **chaining** or another open-addressing variant can reduce rebuilds.
- Need to extract the highest-priority element: **heap/priority queue**, not a plain hash table.
- Need only LIFO/FIFO order: **stack/queue**, no hashing needed without keyed lookup.

## 15. Common Pitfalls When Implementing Cuckoo Hashing

| Bug | Consequence | Prevention Rule |
| --- | --- | --- |
| Checking only one hash on lookup | Misses keys stored in the other table | Always inspect all candidate slots |
| Overwriting old key without saving it | Data loss | Swap with `carry` variable |
| Kicking old key back to the table it just left | Potential infinite loop | Move to the proper **alternate position** |
| No cap on kick count | May fail to terminate | Set a kick limit / cycle check and fallback |
| Failed insert without rollback/rebuild | Table loses a key | Ensure restoration or full migration to new tables |
| Re-inserting an existing key | Creates duplicates, corrupts `size` | Look up both candidate slots before inserting |
| Deleting and leaving key in invalid state | Incorrect lookups | Clear the exact slot holding the key |
| Rehashing by copying arrays verbatim | Keys sit in wrong slots under new hashes | Recompute positions for all entries |
| Confusing `n/m` with `n/(2m)` | Misreading load factor | Define clearly whether `m` is per-table or total |
| Assuming any cycle means unsolvable | Unnecessary rebuilds | Distinguish looping eviction path from infeasible component |
| Choosing strongly dependent hashes | Keys contend for the same slot pairs | Pick independent hash families/seeds |
| Forgetting to move map value during eviction | Key–value pairs get mismatched | Move the **entire `(key, value)`** entry |
| Using mutable keys | Hash slots change after insertion | Keep hash and equality immutable |
| Unsynchronized concurrent access | Readers see mid-displacement state | Use concurrent design or synchronization |

### 15.1. Caution with Multiple Threads

During key eviction, slots change across multiple steps. If one thread looks up a key while another thread is inserting **without a synchronization protocol**, the reader may temporarily fail to find an existing key currently held in `carry`. **Two-slot lookup does not automatically imply thread safety.** Concurrent implementations need explicit consistency designs via locks, versioning, or equivalent mechanisms.

## 16. Testing and Proving Invariants

### 16.1. Post-Operation Invariants

For the two-table variant:

1. Every live key appears **exactly once**.
2. If `k` resides in `T1[i]`, then `i=h1(k)`.
3. If `k` resides in `T2[j]`, then `j=h2(k)`.
4. `size` equals the number of slots holding live entries.
5. `0≤size≤2m`.
6. Failed operations never drop old keys or leave memory in a half-inserted state.

### 16.2. Testing Against a Reference Set

```python
def test_basic_cuckoo():
    s = CuckooIntSet(5)
    reference = set()

    for key in (1, 11, 0, 5):
        assert s.add(key) == (key not in reference)
        reference.add(key)
        s.check_invariants()

    for key in (0, 1, 5, 11, 20):
        assert s.contains(key) == (key in reference)

    for key in (11, 0):
        assert s.discard(key) == (key in reference)
        reference.discard(key)
        s.check_invariants()

    assert s.size == len(reference)


test_basic_cuckoo()
```

This test assumes `CuckooIntSet` is defined in the same program. You should also test key groups sharing the same hash pairs to verify **insert failures roll back cleanly** rather than dropping elements.

### 16.3. Edge Cases

- Empty set: lookup/delete absent keys.
- Single key: add, find, delete, re-add.
- Two keys sharing `h1` but differing in `h2`.
- Three keys contending for only two candidate slots.
- Displacement chain hitting the exact kick limit.
- Re-inserting an existing key: must not increment `size`.
- Key triggering a kick chain that succeeds: all prior keys remain present.
- Rehash with new seed/capacity: all entries found under new hashes.
- Map values `None`/`0`/empty string: must not be confused with empty-slot markers.
- For concurrent applications, test synchronization contracts and behavior during rebuilds.

## 17. Self-Check Exercises

**Exercise 1 — Two Slots.** With `m=7`, `h1(k)=k mod 7` and `h2(k)=⌊k/7⌋ mod 7`, compute the two candidate slots for keys `10, 17, 24, 31`. Can a key reside outside those two slots?

**Exercise 2 — Tracing a Displacement Chain.** Using `m=5`, `h1(k)=k mod 5` and `h2(k)=⌊k/5⌋ mod 5`, insert `1, 11, 0, 5` in order, always starting at `T1`. Record the table state after each insert and list the four steps on the final insert.

**Exercise 3 — Lookup and Deletion.** On the final table from Exercise 2, which slots are checked to find `11`? If `0` is deleted, which slot changes? Are tombstones needed?

**Exercise 4 — Infeasible Placement.** With `m=5`, which two candidate slots do keys `0, 25, 50` share? Why can a 10-slot table still not hold all three?

**Exercise 5 — Load Factor.** Two tables each have 1,024 slots and 850 total keys. Compute `α_total` over total slots. If another source uses `850/1024`, how does its denominator definition differ?

**Exercise 6 — Cycles vs. Unsolvable Cases.** Explain why revisiting a slot during eviction does not by itself prove no valid placement exists. Distinguish "looping eviction path" from a group of `r` keys having only `s<r` candidate slots.

**Exercise 7 — Complexity.** Why is lookup slot count `O(1)` in two-table cuckoo hashing, while an individual insertion can still be slow? State the assumptions needed to claim expected/amortized insertion time.

**Exercise 8 — Safe Rehash.** An insert has displaced three keys without finding an empty slot. List what data must be preserved before rebuilding the table and explain why copying only slots currently holding keys in both tables can lose a key.

**Exercise 9 — Cuckoo Map.** Extend `CuckooIntSet` into `CuckooIntMap` storing values too. Write specifications for `put` when a key already exists, `get` when a key is absent, and moving `(key, value)` pairs.

**Exercise 10 — Structure Selection.** Compare three workloads: (a) read-heavy, very few inserts, bounded lookup slot count needed; (b) heavy updates at high load; (c) range queries over keys. Name a suitable structure for each and why.

### Selected Answer Hints

- **Exercise 1:** `10→(T1[3],T2[1])`; `17→(T1[3],T2[2])`; `24→(T1[3],T2[3])`; `31→(T1[3],T2[4])`.
- **Exercise 2:** finally `T1=[5,1,·,·,·]`, `T2=[0,·,11,·,·]`; displaced keys in order are `0, 1, 11`.
- **Exercise 3:** finding `11` checks `T1[1]` then `T2[2]`; deleting `0` clears `T2[0]`, no tombstone needed.
- **Exercise 4:** all can only sit in `T1[0]` or `T2[0]`; three keys contend for two slots.
- **Exercise 5:** `α_total=850/(2×1024)≈0.415`; `850/1024≈0.830` uses `m` as slots **per table** rather than total slots.

## 18. Summary

**Cuckoo hashing** maintains the invariant that each key resides in **one of a small number of candidate slots**, such as `T1[h1(k)]` or `T2[h2(k)]`. Consequently, **lookup and deletion** inspect at most two slots in the two-table model, avoiding bucket traversal or linear-probing chains. **Insertion** can trigger back-and-forth displacement chains; hitting a loop or limit requires **rollback, trying another eviction path, or rehashing** without dropping existing keys. Placement can be impossible even with many empty slots remaining when keys contend for the same candidate locations. Expected insertion speed, safe load factor, memory cost, and rebuild thresholds depend on the **hash family, eviction policy, and specific cuckoo variant**. Choose cuckoo hashing when the benefit of **bounding lookup positions** justifies the complexity of insertion and table reconstruction.
