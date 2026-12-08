# Choosing a Hash Table Variant by Load, Updates, Memory, and Latency

> **Chapter:** Hash Table Variants  
> **Module:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Two systems both use a **hash table** for key-based lookups, yet may need very different implementations. A service storing millions of small, mostly read-only entries focuses on **memory locality** and per-slot overhead. A cache continuously inserting and deleting keys must care about **tombstones**, reference stability, and re-allocations. A latency-sensitive component may prefer bounding inspected locations over achieving the lowest mean time.

Therefore, "expected `O(1)` lookup" is not enough to pick a hash table variant. Four questions must be answered: **How loaded is the table? How does the data change? How is memory used? And what latency spikes can the system tolerate?**

This lesson compares *separate chaining*, *open addressing* variants (linear probing, Robin Hood), *cuckoo hashing*, grouped buckets, and variants tailored to near-static key sets or external storage. The focus lies on **representation invariants, operational behavior, expected/amortized/worst-case time, and memory cost**, fitting `COMPUTER_SCIENCE_DATA_STRUCTURES` alongside arrays, linked lists, stacks, queues, trees, heaps, and graphs.

## 1. First, Define the Workload Rather Than Picking by Variant Name

A hash table implements a **set** or a **map**. A set answers "is this key present?", while a map stores one value per live key. Common operations are:

- `lookup(k)` or `contains(k)`: search for key `k`.
- `insert(k, v)`: add a new key; requires a duplicate-key policy.
- `update(k, v)`: replace the value of an existing key.
- `erase(k)`: remove an entry by key.
- `iterate()`: traverse currently live entries.

Logic requirements shared by all variants: **no duplicate keys**, consistent hash/equality rules across all operations, and inserts/deletes must never break lookup paths to other keys.

### 1.1. Parameters to Measure

Notation:

- `n`: number of **live** keys in the table.
- `m`: number of buckets or slots; exact meaning depends on variant.
- `α = n / m`: **load factor**.
- `q`: slots not truly empty, including deletion markers (*tombstones*) if used.
- `L`: length or processing cost of a key.
- `r`: read-to-write operation ratio.
- `p95/p99`: 95th/99th percentile latency **per operation**, not the mean.

Add application constraints: whether keys are small integers or long strings; whether max entry count is known upfront; how frequent deletions are; whether pointers/iterators to entries must remain valid; whether multiple threads access the table; and whether bounded worst-case latency or raw throughput matters more.

### 1.2. "High Load" Does Not Mean the Same Thing Across Variants

With **separate chaining**, a single bucket can hold **multiple entries**, so `α > 1` remains completely valid. With single-slot-per-entry **open addressing**, room must remain for new entries and probe paths; standard analyses require `α < 1`.

Examples:

| Representation | `n` | `m` | `α = n/m` | Meaning |
|---|---:|---:|---:|---|
| Chaining | 2,000 | 1,000 | 2.0 | Average two entries/bucket; not an overflow error |
| Open addressing | 700 | 1,000 | 0.7 | ~30% slots lack live keys, before counting tombstones |
| Open addressing | 950 | 1,000 | 0.95 | Very close to full; failed lookups may probe far |
| Open addressing after heavy deletes | 600 | 1,000 | 0.6 | May hold many tombstones; `α` hides full probe occupancy |

**Rule of thumb:** never apply one fixed `α` threshold blindly to all variants. Chaining, linear probing, Robin Hood, and cuckoo incur very different costs as load shifts.

## 2. Four Trade-off Dimensions to Consider Together

### 2.1. Load and Collision Patterns

The hash function selects candidate buckets/slots; the variant determines what happens on collision. With many keys in one bucket, chaining walks through the bucket. With open addressing, probe chains lengthen and **clustering** can emerge.

If a hash function performs poorly on real keys, no variant creates magic. Some schemes mitigate collision fallout better than others, yet correctness always demands handling distinct keys sharing the same initial slot.

### 2.2. Updates and Deletions

A **read-mostly** table behaves very differently from a **high-churn** table (*continuous inserts and deletes*). Deletion in chaining can unlink a node or remove from a bucket container. Deletion in open addressing may need **tombstones** or **cluster shifting** to avoid breaking probe paths.

Variants also differ in **entry address stability**. If external components hold pointers to entries, moving entries in an array or rehashing can break assumptions.

### 2.3. Memory

Account for all components:

- Memory of live key–value data.
- Empty buckets, reserve slots, and metadata.
- Pointers/nodes and allocator overhead (if applicable).
- Tombstones, temporary buffers during rehashes, or secondary tables.
- Heap objects **referenced** by keys/values outside the table.

Having `O(n)` space does not mean identical byte usage. For tiny entries, per-node pointer and allocation overhead can dominate; for huge entries, moving values in bulk during resizes can be costly.

### 2.4. Latency

Distinguish three metrics:

| Metric | Question It Answers |
|---|---|
| **Mean (average)** | Across many operations, what is the average cost? |
| **p95/p99 percentiles** | What latency bound holds for 95%/99% of operations in the measured sample? |
| **Worst case** | In a deterministic model, what is the maximum cost one operation can incur? |

**Expected**, **amortized**, and **worst-case** bounds are not interchangeable. A table with fast expected lookup can hit a long bucket; an occasional insert must rehash the whole table; measured `p99` also does not prove a theoretical bound for all inputs.

## 3. Separate Chaining: Easy Updates and Independent Node Management

**Separate chaining** assigns each key to a bucket. Each bucket holds a collection of entries, such as a linked list, small dynamic array, or other structure.

```text
bucket 0 → (K1,V1) → (K2,V2)
bucket 1 → ∅
bucket 2 → (K3,V3)
bucket 3 → (K4,V4) → (K5,V5)
```

When buckets are linked lists, lookup walks the chain and compares keys. With well-spread hashes, the expected number of entries in a bucket is `α = n / m`, giving expected operation costs around:

\[
T_{\mathrm{chain}}=O(1+\alpha)
\]

assuming `O(1)` hashing and key comparison. When resizing keeps `α = O(1)`, expected time is `O(1)`. Still, **one chain of length `n`** makes a lookup cost `O(n)`.

### 3.1. Strengths

- Can hold multiple entries per bucket; `n < m` is not required.
- **Deletion is straightforward**: locate node/entry and unlink from bucket; no linear open-addressing tombstones.
- When values live in separately allocated nodes, resizing the bucket array may **avoid moving the entry objects themselves**, depending on container contract.
- Suits large values or designs needing pointer/handle stability across bucket growths, if the implementation offers that guarantee.

### 3.2. Weaknesses

- Each node can incur pointer, metadata, and allocator overhead.
- Scattered heap nodes cause cache misses when walking chains.
- Failed lookups on long buckets compare many keys.
- Rehashes still cost time and can invalidate some iterators even if node addresses stay stable.

**Note:** not all chaining implementations use linked lists. If a bucket stores a small contiguous array, cache locality improves while mid-bucket deletion and bucket growth obey different rules. Also never assume pointer stability for every container labeled "chaining"; read its specific contract.

## 4. Open Addressing: Store Entries Directly in the Table for Cache Locality

In **open addressing**, each slot holds at most one entry, and keys sit along their **probe sequence**.

```text
Physical slot array:
index:  0   1   2   3   4   5   6   7
       [·] [·] [A] [B] [C] [·] [·] [·]

A, B, C may share initial hash slot 2,
yet occupy different slots after collisions.
```

Entries sit in **contiguous memory**, aiding cache locality and eliminating per-node allocations. In return, spare slots are needed, probe paths must survive deletions, and entries may relocate on rehashes.

### 4.1. Linear Probing

With initial position `h(k)`, slots are probed in order:

\[
h(k,i)=(h(k)+i)\bmod m,\quad i=0,1,2,\ldots
\]

Example with `m = 8`, three keys hashing to slot 2:

```text
Insert A: try 2 → slot 2
Insert B: try 2 (busy), 3 → slot 3
Insert C: try 2 (busy), 3 (busy), 4 → slot 4
```

**Pros:** simple algorithm; nearby probes leverage cache lines well. **Cons:** prone to long clusters (*primary clustering*). As load rises or keys bunch together, probe lengths grow noticeably.

### 4.2. Quadratic Probing and Double Hashing

Two alternatives alter the probe step sequence:

- **Quadratic probing:** offsets follow a quadratic polynomial in `i`.
- **Double hashing:** a second hash function selects the step stride.

Both can reduce some forms of linear-probing clustering, yet **do not automatically guarantee** visiting every slot for arbitrary `m` and coefficients. Implementations must pick compatible parameters or handle probe exhaustion, and use identical probe sequences for lookup, insertion, and deletion.

### 4.3. Tombstones and Effective Probe Occupancy

If deleting an entry simply resets its slot to "never used," lookups can stop prematurely and miss keys placed farther down due to collisions. Many variants therefore use three states:

```text
EMPTY      : slot has never held an entry in the current probe chain
OCCUPIED   : holds a live key
DELETED    : deleted entry; lookups must continue probing past it
```

Suppose `m = 1,000`, `n = 600` live items, and `d = 250` tombstones:

\[
\alpha_{\mathrm{live}}=\frac{600}{1000}=0.60,\qquad
\alpha_{\mathrm{effective}}=\frac{600+250}{1000}=0.85.
\]

Although live load is only 60%, an unsuccessful lookup may still step across both OCCUPIED **and DELETED** slots. This is why **live load** and **effective occupancy** must be tracked separately under delete-heavy workloads.

Some variants use **backward-shift deletion** (shifting subsequent entries back) to avoid tombstones, at the expense of moving multiple slots on delete and requiring careful probe-invariant proofs.

## 5. Robin Hood Hashing: Adjusting Probe Distances to Reduce Skew

**Robin Hood hashing** is an open-addressing strategy: during insertion, a key with a **larger distance from its home hash slot** can take the slot of a resident key with a smaller distance. The displaced key continues searching onward.

Define an entry's *probe distance* or *displacement* as the number of probe steps from its ideal slot to its current slot under the active probe rule.

Intuition:

```text
Key X has probed far, still searching for a slot
Key Y sits at current slot, barely probed at all

If distance(X) > distance(Y):
    swap roles: place X in current slot
    continue inserting Y in later slots
```

The name "Robin Hood" evokes taking a slot from the "rich" (short probe) to help the "poor" (long probe). The aim is **narrowing variance in lookup lengths**, not eliminating collisions.

### 5.1. Trade-offs Under Heavy Updates

- **Lookups:** benefit from tighter probe distance spread, and some designs use early-stopping checks based on probe distance.
- **Inserts:** may **swap/relocate multiple entries**, rather than merely finding one empty slot.
- **Deletes:** use tombstones or backward shifting; both require careful invariant maintenance.
- **References:** entries can relocate during inserts or deletes, giving no automatic address stability.

Robin Hood helps when even lookup latency matters and entries can be moved cheaply. Yet not every Robin Hood implementation outperforms every linear probing implementation at p99: results depend on hashing, load, key/value layout, deletion policy, and library tuning.

## 6. Cuckoo Hashing: Few Lookup Slots, Potentially Costly Inserts

Classical **cuckoo hashing** gives each key two candidate slots, usually defined by two hash functions. A key resides in **one of those two slots**.

```text
Key K:
    candidate 1 = h1(K)
    candidate 2 = h2(K)

Lookup:
    check slot h1(K)
    if not found, check slot h2(K)
```

In the basic variant with no stash and no concurrent-resize handling during lookup, lookups check **at most two candidate slots**; this makes **slot-access counts** highly predictable.

### 6.1. Why Is Insertion More Complex?

If both candidate slots of a new key are occupied, it must **evict an existing key** to claim a spot, then move the evicted key to its alternate slot. This can cascade:

```text
New K wants slot A (holding X)
→ move X to X's alternate slot
→ if that slot holds Y, move Y onward
→ ...
```

If a cycle forms or relocations exceed a limit, the table may **rehash with new hash functions**, grow capacity, or place overflow keys in a small **stash** depending on the variant.

**Trade-off:** lookups inspect few slots, while **inserts can incur long kick chains or rehashes**. Never confuse "two-probe lookup" with "every operation finishes within two steps."

### 6.2. When Does It Make Sense?

Cuckoo hashing fits **read-heavy, write-light** tables where bounding slot inspections per lookup matters. Still, evaluate:

- Target load factor and rehash probability.
- Space for tables or a stash.
- Insertion cost during displacement chains.
- Deletion and concurrency policies.
- Effect of relocating entries on existing pointers/handles.

Bucketized or multi-choice cuckoo variants behave differently from the two-slot baseline; never assume all properties from the simple two-slot diagram carry over unchanged.

## 7. Grouped Buckets and Metadata: Optimizing Reads on Small Entries

Modern open-addressing designs often store **compact metadata** (such as slot state or a short hash fingerprint) for groups of slots, scanning multiple metadata bytes at once before comparing full keys.

```text
A slot group:
control: [empty, fpA, fpB, deleted, fpC, ...]
values:  [  ·,   A,   B,      ·,    C, ...]
             │
             └── fp = shortened hash fingerprint
```

The idea exploits **contiguous memory** and often **vector/SIMD instructions** to inspect many metadata tags together, cutting down full key reads and comparisons.

### 7.1. Short Hash Fingerprints Do Not Replace Equality

Two distinct keys can yield identical short fingerprints. Lookup must still compare **actual keys** at matching candidate slots, never deciding equality solely from fingerprints. This correctness invariant matches every exact hash table.

### 7.2. Strengths and Risks

- Great for **small keys/values**, heavy lookups, and cache-friendly workloads.
- Adds metadata storage, spare capacity, and deletion complexity.
- On rehash, entries relocate; address/iterator stability depends on implementation.
- Names like "Swiss-style," "flat hash map," or "group probing" describe related design families rather than **one standardized API**; benchmark the specific library.

Do not assume SIMD metadata scanning always beats chaining in **every** case. If values are huge or address stability is required, moving values can outweigh metadata-scan speedups.

## 8. Near-Static Key Sets: Perfect and Minimal Perfect Hashing

When **the key set is known upfront and rarely changes**, heavy work can happen during structure construction.

**Perfect hashing** maps keys from a fixed set into slots with **zero collisions among those keys**. Randomized two-level designs achieve `O(1)` worst-case lookup and `O(n)` space under suitable build assumptions.

**Minimal perfect hashing** maps `n` known keys onto `n` distinct indices `0..n-1`. It is an index mapping for a **static set**, not a dynamic map supporting arbitrary inserts and deletes.

### 8.1. Watch Out for Out-of-Set Keys

A minimal perfect hash still returns an index **inside `0..n-1`** for keys absent from the build set. If exact **membership queries** are required, you must verify the stored key or use a separate membership check.

Never treat "returned a valid index" as proof that a key exists in the set.

### 8.2. When to Choose It?

Mapping tables for **language keywords**, fixed dictionaries, or read-only ID catalogs are good candidates. Benefits include branch-lean/collision-free lookups on the built set; trade-offs are **build time**, hard updates, and checking out-of-set keys.

For workloads with continuous insertions and deletions, ordinary dynamic hash maps or trees are usually far easier.

## 9. Large or Disk-Backed Data: Dynamically Splittable Buckets

When data resides on **external storage pages**, cost is dominated not just by key comparisons, but by **page/I/O accesses**. Variants like **extendible hashing** use a directory pointing to buckets and **split individual buckets** as needed instead of moving the entire table at once.

High-level flow:

```text
Key's hash bits
        │
        ▼
Directory (uses prefix bits)
        │
        ▼
Bucket page holding entries

If bucket is full:
    split bucket, update directory references
    (occasionally double directory)
```

**Strengths:** localized page/bucket growth suited to disk-oriented access patterns. **Trade-offs:** directory space, page-split overhead, durability, synchronization, and crash recovery.

Do not confuse **extendible hashing** (directory/bucket structure for storage) with **consistent hashing** (distributing keys across nodes in distributed systems). They solve different problems.

For disk data requiring **range queries**, B/B+ trees often outperform hash tables by leveraging sorted key order across pages. The "right" structure depends on query shape.

## 10. Comparison Table Across the Four Goals

The summaries below serve as **design guidelines** and do not replace benchmarking with a specific library, key/value size, and real dataset.

| Variant | Suitable Load and Collisions | Insert / Delete | Memory and Locality | Latency Risks |
|---|---|---|---|---|
| **Node-based chaining** | Allows `α > 1`; long buckets slow lookups | Simple node deletion after search; insert allocates node | Node/pointer overhead; locality can be poor | Misses on long chains, allocator pauses, rehashes |
| **Linear probing** | Prefers headroom; clustering spikes at high load | Easy inserts; deletes need tombstones or backward shift | Contiguous slots, cache-friendly; needs spare slots | Long probes, tombstone buildup, resizes |
| **Robin Hood** | Curbs probe variance; still needs headroom | Inserts/deletes may relocate multiple entries | Fairly compact; entry addresses change readily | Relocation bursts, rehashes, long probes still possible |
| **Two-choice cuckoo** | Lookups check few slots; inserts depend on placement graph | Inserts can trigger kick chains / rehashes | One or two tables, headroom/stash per variant | **Inserts** can show large spikes |
| **Group probing / flat hash** | Fast when locality and metadata groups shine | Updates follow probing/tombstone rules | Group metadata + contiguous slots | Rehashes, probe clusters, large value moves |
| **Perfect / minimal perfect hashing** | Static keys, zero collisions on built set | Unsuited to arbitrary dynamic updates | Can be very compact post-build | Build cost, out-of-set verification |
| **Extendible hashing** | Buckets split flexibly by page | Inserts may split buckets/directory | Directory and pages; tuned for I/O over CPU cache | I/O and page-split bursts |

No single entry wins every column. Words like **may** or **can** appear intentionally because real behavior depends on bucket containers, deletion policies, hash functions, and hardware details.

## 11. Estimating Memory Instead of Only Reading `O(n)`

Suppose each entry stores a key and value occupying `s` bytes inline in a slot, ignoring alignment for an illustrative calculation.

### 11.1. Open Addressing

With `n` live entries and target load factor `α`, approximate slots needed:

\[
m\approx\left\lceil\frac{n}{\alpha}\right\rceil.
\]

Approximate slot-array memory:

\[
B_{\mathrm{slots}}\approx m\cdot s.
\]

Example: `n = 70,000`, `s = 24` bytes/entry, target `α = 0.7`:

```text
m ≈ 70,000 / 0.7 = 100,000 slots
B_slots ≈ 100,000 × 24 = 2,400,000 bytes

Slot space for live keys alone:
70,000 × 24 = 1,680,000 bytes

Spare slot overhead ≈ 720,000 bytes
```

This is an **illustrative model**, omitting alignment padding, control metadata, tombstones, allocator overhead, or power-of-two capacity rounding. Real containers may allocate an `m` different from 100,000.

### 11.2. Chaining

Rough model:

\[
B_{\mathrm{chain}}\approx m\cdot b+n\cdot(s+\ell+a),
\]

where `b` is per-bucket reference size, `\ell` is per-node link pointer, and `a` is average allocator/alignment overhead. All parameters are **implementation-dependent**.

For tiny values and huge counts, per-node overhead can be large. For huge values needing stable addresses, node overhead may be worthwhile to avoid repeatedly copying objects.

### 11.3. Peak Memory During Rehashing

When growing a table, **both old and new tables** may exist simultaneously unless incremental migration is used. Thus *peak memory* can substantially exceed steady-state usage.

When checking RAM limits, budget for peak resize memory and allocation time, not merely steady-state averages.

## 12. Average Latency vs. Tail Latency: Why Decisions Can Flip

A table can be blazingly fast on most operations yet occasionally stall when:

- Hitting a long chain/probe due to collisions.
- An insert triggers a full **rehash**.
- Heavy deletes force tombstone cleanup or slot shifting.
- Cuckoo insertion triggers a long kick chain.
- The allocator or memory manager hits uneven costs.
- Threads contend on shared locks or whole-table locks.

### 12.1. Illustrative Measurement Example (Not a Real Benchmark)

Suppose an illustrative run measures:

```text
99 lookups take 1 time unit each
1 lookup takes 100 time units

Mean = (99×1 + 1×100) / 100 = 1.99 units
```

A mean under 2 units **hides** an operation 100× slower. Under strict latency SLAs, inspect the full distribution and high percentiles, not just means.

Still, `p99` must be interpreted properly: on 100 samples, exact values depend on percentile definitions and interpolation rules. Reliable tail estimates require large sample sizes and clear statistical reporting.

### 12.2. Expectation Is Not a Real-Time Guarantee

- **Expected `O(1)`:** average cost under a probabilistic hash/key model.
- **Amortized `O(1)`:** total cost spread across an operation sequence, even though single operations can cost `O(n)`.
- **Balanced tree worst-case `O(log n)`:** deterministic mathematical bound when balance invariants and comparisons hold.

If a component **cannot tolerate rehash spikes**, consider pre-reserving capacity, pre-building tables before real-time phases, using structures with explicit worst-case bounds, or incremental rehashing. Those approaches trade extra memory and implementation complexity.

## 13. Python Example: Simulating Linear Probing, Tombstones, and Rehashing

The code below implements an **integer set** using open addressing with linear probing. It intentionally uses a simple bucket rule `key % capacity` to highlight collisions and probe paths. It is **not** a production hash set or defense against adversarial inputs.

Contract:

- Each distinct key holds at most one OCCUPIED slot.
- `add(k)` returns `True` if newly added, `False` if already present.
- `discard(k)` removes if present and returns a boolean.
- `contains(k)` must probe past tombstones, stopping only at `EMPTY`.
- Before adding a new key, if effective occupancy is high, the table **rehashes** to clear tombstones or grow capacity.

```python
from __future__ import annotations
from typing import Iterator

_EMPTY = object()
_DELETED = object()


class ToyLinearProbingSet:
    def __init__(self, capacity: int = 8) -> None:
        if capacity < 4:
            raise ValueError("capacity must be at least 4")
        self._slots: list[object] = [_EMPTY] * capacity
        self._size = 0
        self._deleted = 0

    def __len__(self) -> int:
        return self._size

    @property
    def capacity(self) -> int:
        return len(self._slots)

    @property
    def effective_occupancy(self) -> float:
        return (self._size + self._deleted) / self.capacity

    def _positions(self, key: int):
        start = key % self.capacity
        for step in range(self.capacity):
            yield (start + step) % self.capacity

    def _find(self, key: int) -> int | None:
        for pos in self._positions(key):
            slot = self._slots[pos]
            if slot is _EMPTY:
                return None
            if slot is not _DELETED and slot == key:
                return pos
        return None

    def contains(self, key: int) -> bool:
        return self._find(key) is not None

    def _place_without_resize(self, key: int) -> None:
        # Only called for keys not yet present; at least one
        # EMPTY or DELETED slot exists.
        first_deleted: int | None = None
        for pos in self._positions(key):
            slot = self._slots[pos]
            if slot is _DELETED and first_deleted is None:
                first_deleted = pos
            if slot is _EMPTY:
                target = pos if first_deleted is None else first_deleted
                if first_deleted is not None:
                    self._deleted -= 1
                self._slots[target] = key
                self._size += 1
                return

        # Fallback if no EMPTY slots remain yet tombstones exist.
        if first_deleted is not None:
            self._slots[first_deleted] = key
            self._deleted -= 1
            self._size += 1
            return
        raise RuntimeError("no available slot")

    def _rehash(self, new_capacity: int) -> None:
        old_keys = list(self)
        self._slots = [_EMPTY] * new_capacity
        self._size = 0
        self._deleted = 0
        for key in old_keys:
            self._place_without_resize(key)

    def add(self, key: int) -> bool:
        if type(key) is not int:
            raise TypeError("keys must be integers")
        if self.contains(key):
            return False

        # 70% threshold is illustrative only, not a universal constant.
        if 10 * (self._size + self._deleted + 1) >= 7 * self.capacity:
            if 10 * (self._size + 1) >= 7 * self.capacity:
                self._rehash(2 * self.capacity)  # too many live keys
            else:
                self._rehash(self.capacity)      # mostly tombstones

        self._place_without_resize(key)
        return True

    def discard(self, key: int) -> bool:
        pos = self._find(key)
        if pos is None:
            return False
        self._slots[pos] = _DELETED
        self._size -= 1
        self._deleted += 1
        return True

    def __iter__(self) -> Iterator[int]:
        for slot in self._slots:
            if slot is not _EMPTY and slot is not _DELETED:
                yield slot  # type: ignore[misc]


s = ToyLinearProbingSet(8)
for value in (2, 10, 18):
    assert s.add(value)

assert len(s) == 3
assert s.contains(18)
assert not s.add(10)

# In this toy map: 2, 10, 18 all share home bucket 2.
assert s.discard(10)
assert not s.contains(10)
assert s.contains(18)         # must probe through tombstone

assert s.add(26)              # can reuse deleted slot
assert sorted(s) == [2, 18, 26]
assert len(s) == 3

for value in range(30, 80):
    s.add(value)              # triggers resizes at thresholds
assert all(s.contains(v) for v in range(30, 80))
assert len(s) == 53
```

### 13.1. Key Invariants

| Invariant | Why Needed? |
|---|---|
| `0 ≤ size ≤ capacity` | At most one live entry per slot |
| `0 ≤ deleted ≤ capacity - size` | Non-negative tombstone count disjoint from live entries |
| `size` equals count of slots holding real keys | Keeps `len` and load checks accurate |
| No `EMPTY` slot appears before a live key along its probe path | Prevents lookups from stopping early |
| After rehash, all live keys are re-placed under new capacity | No keys lost when capacity changes |
| Duplicate keys never allocate another OCCUPIED slot | Preserves set uniqueness |

**Cost:** with controlled load and good hash/probe spread, operations typically have low expected cost. One `_rehash` iterates and re-inserts all live keys, taking `O(n)` or more in a single call under unfavorable distributions. `__iter__` scans the entire slot array in `O(m)` rather than `O(n)`, because `EMPTY/DELETED` slots must be inspected too.

### 13.2. Example Limitations

- **Sequential demo code**, not thread-safe and not covering full production requirements.
- `key % capacity` is chosen for hand calculation, **not a robust hash for arbitrary inputs**.
- Keys are restricted to integers; type checks in `add` do not replace full API validation in general libraries.
- `_rehash` allocates a new array and temporary key list, pushing **peak memory** above steady state.
- When evaluating real libraries, test on realistic data distributions, latency bounds, and the library's own iterator/pointer invalidation rules.

## 14. C++ Example: Configuring Target Load Before Bulk Insertion

With `std::unordered_map` in C++, the API lets callers configure maximum load factor and pre-reserve corresponding bucket capacity. C++17 example:

```cpp
#include <cassert>
#include <string>
#include <unordered_map>

int main() {
    std::unordered_map<std::string, int> score;

    // This sets load policy, not an O(1) worst-case time guarantee.
    score.max_load_factor(0.70f);
    score.reserve(10000);

    score.try_emplace("A", 10);
    score.try_emplace("B", 20);
    score.insert_or_assign("A", 15);

    assert(score.size() == 2);
    assert(score.at("A") == 15);
    assert(score.load_factor() <= score.max_load_factor());

    score.erase("B");
    assert(score.find("B") == score.end());
}
```

**Implications:**

- `max_load_factor` tunes container load policy; it is not a direct speed guarantee.
- `reserve` cuts down rehashes when entry counts are known upfront, yet **does not eliminate collisions** or expensive operations.
- The `std::unordered_map` specification does not mandate open addressing; never infer pointer/iterator rules from the Python open-addressing example above.
- For `std::unordered_map`, rehashing can invalidate **iterators**, yet standard rules preserve **references/pointers to existing elements** across rehashes alone; erased elements are still invalidated.
- If you need flat/Robin Hood/cuckoo containers, pick a library providing that implementation and its guarantees; changing `max_load_factor` alone never turns `unordered_map` into another variant.

## 15. A Practical Selection Process

Document requirements as a **workload contract**, then decide step by step:

### Step 1 — Identify Key Type and Exactness

Are keys small, contiguous integers? If so, **direct arrays or bitsets** avoid hashing and collisions altogether. If keys are long strings or arbitrary IDs, check hash and equality costs. If ordered traversal is required, consider **balanced trees or sorted arrays** instead of forcing a hash table.

### Step 2 — Estimate `n` and Load Distribution

Estimate peak live keys, table size `m`, `α = n / m`, and spare slot overhead. For open addressing with deletions, also track `(n + d) / m`. If the table will hover near full, increase capacity or switch variants.

### Step 3 — Classify Dominant Operations

- **Read-dominated, small keys, rare deletes:** flat/group probing shines via locality.
- **Frequent inserts/deletes, handle stability required:** node-based chaining works well if the container guarantees address stability.
- **Strict slot-count cap per lookup:** cuckoo fits the read path, provided irregular insert costs are acceptable.
- **Nearly static key sets:** perfect/minimal perfect hashing pays off once build costs and out-of-set verification are accounted for.
- **Disk-resident data:** consider I/O models, bucket/extendible hashing, and whether range queries require B+ trees.

### Step 4 — Specify Latency Requirements

Under `p99` SLOs or strict worst-case limits, measure **misses**, **inserts**, **erases**, **rehashes**, and behavior near resize thresholds. If spikes are unacceptable, plan to prevent or bound rehash pauses—potentially trading extra RAM or choosing a structure with tighter worst-case bounds.

### Step 5 — Check Iterators, Concurrency, and Security

- Who holds references to entries? Are entry relocations allowed?
- Are there concurrent readers/writers? A good hash alone **does not make a structure thread-safe**.
- Do keys come from untrusted sources? Check defenses against *hash flooding*.
- Must insertion order be preserved? **Ordered hash maps** maintain order via auxiliary links, which is a **different contract** with extra overhead.

### Step 6 — Benchmark on Real Datasets

Measure **mean, p95/p99**, probe steps/chain lengths, rehash counts, peak time, and real memory (including peak). Test structured keys, sparse/dense distributions, insert–delete churn cycles, and realistic entry sizes.

## 16. Four Structure-Selection Scenarios

### Scenario A — Small, Read-Heavy Cache

A config lookup service holds ~50,000 short keys, rarely deletes, and serves mostly lookups. Memory should be tight and contiguous.

**Direction:** flat/group probing or a hash map tuned for cache locality. Pre-reserve capacity, benchmark hits/misses and p99; compare against sorted arrays/trees if ordering is needed. Do not assume flat maps always win if values are huge or workloads differ.

### Scenario B — High-Churn Session Table

A service creates and destroys tens of thousands of sessions per minute. Open addressing with tombstones and no cleanup degrades miss performance even when live session count stays flat.

**Direction:** chaining or an open-addressing variant with verified tombstone cleanup/backward shift. Measure tombstone accumulation and latency after heavy churn cycles, not just on a fresh table.

### Scenario C — Mapping Table Requiring Stable Entry Handles

External components keep stable pointers to entries while other keys are constantly inserted or deleted.

**Direction:** favor containers providing appropriate **pointer/reference stability** (such as certain node-based containers); check rules for rehashing and deleting the referenced entry itself. Flat/Robin Hood open addressing that moves entries typically breaks callers caching raw addresses.

### Scenario D — Fixed Keyword Catalog

A parser looks up hundreds of keywords fixed at build time that almost never change.

**Direction:** sorted arrays, perfect hashing, or minimal perfect hashing paired with membership verification. Paying a one-time build cost beats maintaining a dynamic hash table. If keywords are frequently added at runtime, that advantage shrinks.

## 17. Common Mistakes

| Mistake | Accurate Understanding |
|---|---|
| "A 90% load factor is always good to save RAM." | Under some probing schemes, finding empty slots or misses becomes very costly near full capacity. |
| "Chaining never has collisions." | Chaining **resolves** collisions via multi-entry buckets; long chains still hurt speed. |
| "Chaining requires `α < 1`." | One bucket holds multiple items, so `α > 1` is valid. |
| "Open addressing only needs to watch `n / m`." | Tombstones can make effective probe occupancy much higher than live load suggests. |
| "Deleting an occupied slot by setting it to EMPTY always works." | Can sever probe paths to later keys; use tombstones or proper slot shifting. |
| "Robin Hood guarantees `O(1)` worst-case inserts." | Insertions can swap/shift many entries and resize; no such general bound exists. |
| "Cuckoo always inserts in two steps." | Two candidates bound basic lookups; inserts can trigger kick chains or rehashes. |
| "A short fingerprint proves two keys are equal." | Actual key equality must still be checked. |
| "Perfect hashing gives free dynamic inserts/deletes." | Its benefits target key sets known at build time. |
| "Minimal perfect hash returning a valid index means the key exists." | Out-of-set keys still map to indices; membership verification is required. |
| "Expected `O(1)` means p99 is always low." | Tail latency also reflects skew, rehashes, allocators, and runtime noise. |
| "Reserving capacity upfront makes every insert `O(1)`." | Avoiding resizes does not eliminate collisions or per-key costs. |
| "Every hash map keeps element addresses stable." | Depends on node-based vs. flat layout, moves, and container contract. |
| "A hash map is thread-safe if its hash function is good." | Concurrent access requires explicit synchronization and protocols. |
| "A hash table's memory equals only the size of live entries." | Also count buckets, empty slots, metadata, tombstones, node overhead, and rehash peaks. |

## 18. Practice Exercises and Hints

**Exercise 1 — Comparing Load.** A chaining table has `n = 3,000` entries and `m = 1,000` buckets. An open-addressing table has `n = 750` entries and `m = 1,000` slots. Compute `α` for each and state which states are valid.

*Hint:* Chaining `α = 3` is valid, and open addressing `α = 0.75` is valid. You cannot compare performance by `α` alone without knowing the variant.

**Exercise 2 — Effective Occupancy.** Open addressing has 1,000 slots, 600 live entries, and 250 tombstones. Compute live load and effective occupancy. Why can misses take longer than `α_{\mathrm{live}}` alone predicts?

*Hint:* 0.60 and 0.85 respectively. Lookups must probe past tombstones instead of stopping as at EMPTY.

**Exercise 3 — Preserving Probe Paths.** In linear probing, `A`, `B`, `C` all hash to slot 2 and sit at slots 2, 3, 4. If deleting `B` sets slot 3 to EMPTY, what breaks?

*Hint:* Looking up `C` from slot 2 stops at slot 3 thinking no item probed farther. Use tombstones or valid backward shifting.

**Exercise 4 — Memory Illustration.** Given `n = 80,000` entries, 32 bytes per slot, and target `α = 0.8`, estimate slot count and slot storage ignoring metadata/allocator overhead.

*Hint:* `m ≈ 100,000`; slot storage roughly `3,200,000` bytes. This is not the exact allocation of every library.

**Exercise 5 — Robin Hood.** At a slot, a new key has probed 7 steps while the resident key probed only 1 step. Under Robin Hood, what happens and what is the expected benefit?

*Hint:* Swap the two keys and carry the displaced key onward. This reduces probe distance skew at the expense of more complex insertions.

**Exercise 6 — Cuckoo.** Why can basic cuckoo lookup inspect few slots while an insert can still cause high latency?

*Hint:* Lookup checks two candidate positions; when both are occupied, insert must evict resident keys along a chain or rehash.

**Exercise 7 — Perfect Hash.** A minimal perfect hash built on 1,000 keywords returns index 123 for an unseen string outside the set. Can we conclude that string was stored?

*Hint:* No. Minimal perfect hashing guarantees zero collisions only on the **known set**; unseen keys require separate verification.

**Exercise 8 — Churn.** Two tables both hold 5,000 live keys. The first was just built, while the second endured 100,000 inserts/deletes and holds many tombstones. Why can performance differ despite equal `n`?

*Hint:* DELETED slot counts, probe cluster structure, cache behavior, and cleanup/resize history differ; measure effective occupancy too.

**Exercise 9 — p99.** A library has low mean lookup yet suffers occasional very slow lookups from long probes. For a service with strict latency SLOs, what else should be measured and what trade-offs exist?

*Hint:* Measure p95/p99, hits/misses, probe lengths, and resize spikes; you might spend more RAM to lower load or pick a structure with tighter worst-case bounds.

**Exercise 10 — Iterators.** Why can an application holding a pointer to an entry in a flat hash map crash after a rehash, whereas a node-based container may give a different guarantee?

*Hint:* Flat maps relocate entries when replacing the slot array; node-based containers can leave heap nodes at stable addresses per contract. Never guess without reading container rules.

**Exercise 11 — Growth.** A map has `n = 100,000` entries and must allocate a new table and redistribute everything. What order is the cost of that single rehash? Why doesn't this contradict amortized `O(1)` insertion?

*Hint:* Rehashing takes at least `\Omega(n)` work and is typically modeled as `O(n)` under reasonable hashing. Amortization spreads occasional rehash costs across many insertions.

**Exercise 12 — Choosing by Updates.** A cache inserts/deletes keys constantly, retains pointers to entries, and wants to avoid moving large objects. Which variant family would you investigate first?

*Hint:* Chaining/node-based containers with matching reference-stability guarantees; weigh allocation costs, pointer overhead, and cache misses.

**Exercise 13 — Small Keys, Rare Deletes.** A map from small integer keys to 16-byte values is read-heavy and changes size rarely. Why can group probing / flat hashing compete strongly with chaining?

*Hint:* Contiguous slots, group metadata, and fewer node allocations; still benchmark in practice and account for headroom.

**Exercise 14 — Untrusted Keys.** A system receives arbitrary string keys from external clients and uses a fast hash table without extra defenses. When picking a variant, why must hash-flooding defenses and resource limits be included?

*Hint:* Crafted collisions create long probes/chains and burn CPU; normal workloads do not expose adversarial behavior.

**Exercise 15 — Choosing by Storage.** Large datasets live on disk under exact-key lookups and frequent insertions. Why is extendible hashing worth considering over a flat in-RAM hash array?

*Hint:* It splits buckets/pages on demand and optimizes I/O counts; weigh directory cost, splits, and recovery. If range queries are also needed, consider B+ trees as well.

---

**Key Points:** Choosing a hash table variant means **jointly balancing load, updates, memory, and latency**. **Chaining** simplifies node management and deletion; **open addressing / linear probing** leverages contiguous slots yet is sensitive to high load and tombstones; **Robin Hood** evens probe lengths via swaps; **cuckoo** bounds lookup positions at the cost of complex inserts; **group probing** leverages metadata and locality; **perfect hashing** suits static key sets. Compute `α` and effective occupancy, check move/allocation overhead, verify reference stability, and measure **p95/p99, peak memory, and rehashes** before deciding.
