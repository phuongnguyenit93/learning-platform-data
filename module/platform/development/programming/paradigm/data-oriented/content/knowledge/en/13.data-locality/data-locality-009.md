# Lookup Tables, Indirect Indexing, and Additional Access Costs

## 1. Problem: Algorithmically Fast Lookup Is Not Automatically Fast on the CPU

In **Data Oriented Programming (DOP)**, we place data, contracts, and processing operations at the center. From a memory-layout viewpoint, we also need to understand how those values are accessed through caches, the TLB, and main memory. A common design stores primary data contiguously for batch processing while maintaining a **lookup table** to locate specific elements by identifier.

For instance, a learning platform has one million learners. Progress analytics wants to scan `completedLessons` and `totalLessons` columns contiguously, while the API needs to query progress for a specific `learnerId`. If IDs are non-contiguous, the API cannot use an ID directly as a column array index. We need an **index mapping from logical ID to physical position**.

This solution brings advantages: primary data can be arranged favorably for sequential scans and SIMD, while the index supports fast lookups. Yet every step through an index adds an extra memory access, potentially requiring additional cache line loads or even waiting on DRAM. Thus:

> **Fewer algorithmic operations do not equate to less time waiting on memory.**

This lesson helps you:

1. Distinguish direct access, lookup tables, indirect indexing, and multi-level indirection.
2. Explain **dependent loads**, cache misses, TLB misses, and memory-level parallelism.
3. Choose among direct indexing, hash tables, sorted indices, sparse sets, and ID–position mappings.
4. Design search, index-ordered traversal, insertion/deletion, and compaction without breaking invariants.
5. Recognize trade-offs across ID stability, locality, auxiliary memory, SIMD friendliness, and index maintenance cost.
6. Build benchmarks that accurately compare random reads, sequential scans, updates, and batch processing.

In this lesson, "index" refers to a lookup data structure; it does not necessarily mean a database index. Similar techniques also appear in ECS, graphs, columnar stores, search engines, and analytics applications.

## 2. How Do Direct Access and Indirect Access Differ?

Suppose numeric values sit contiguously:

~~~text
values:       [17, 20, 11, 45, 29, 36]
position:       0   1   2   3   4   5
~~~

To read position 3, the CPU computes the address from base and element size:

\[
\text{address}(i) = \text{base} + i \times \text{sizeof(element)}
\]

When `i` is already known, this is **direct indexed access**.

If the caller knows only `learnerId = 9042`, while this learner's row sits at position 3, we need a mapping:

~~~text
logical ID: learnerId=9042
                |
                v
lookup / index: 9042 -> position=3
                |
                v
physical data: values[3] -> 45
~~~

The operation involves at least two conceptual steps:

1. **Look up metadata** to find the `position` corresponding to the ID.
2. **Use `position`** to access the value.

When `position` must be loaded from memory before the value's address is known, step 2 **depends** on step 1's result. If both regions miss in cache, the CPU may have to stall sequentially across tiers; not every read runs in parallel automatically.

### Commonly Confused Terms

| Term | Role | Example |
|---|---|---|
| **Logical ID** | Stable identity per business contract | `learnerId = 9042` |
| **Physical index / position** | Current slot inside an array/buffer | `position = 3` |
| **Lookup table** | Maps keys to values or positions | `Map<learnerId, position>` |
| **Indirect index** | Position array used to index another array | `values[positions[i]]` |
| **Pointer/reference** | Address/reference to an object or memory region | `node.next` |
| **Handle** | Indirect token representing identity/allocation, often holding index and generation | `{ slot: 5, generation: 12 }` |

A physical position can shift when data is sorted, filtered, deleted, compacted, or moved across chunks. **Never expose physical indices externally as durable IDs** unless the contract explicitly governs usage and index lifecycle.

## 3. Why Can One Extra Lookup Be Expensive?

On many CPUs, a cache line is 64 bytes, though the actual size depends on architecture. When the CPU needs a 4-byte integer not currently cached, hardware may have to load an entire line containing that number. Cost depends on which tier holds the data:

~~~text
ID
 |
 v
hash/index lookup -- [lookup table cache line]
 |
 v
position
 |
 v
values[position] -- [primary data cache line]
 |
 v
value
~~~

If both the index and primary data sit in cache, extra overhead may be small. If lookups are scattered and data exceeds LLC, line loads may travel to DRAM.

**What matters is not just the count of source-code accesses, but:**

- How many **distinct cache lines** must be loaded?
- Are those lines in L1/L2/LLC, or must they come from DRAM?
- Is the next load's address already known, or does it depend on the previous load's result?
- How many independent memory requests can be in flight simultaneously?
- Does the lookup pollute the working set, causing cache evictions or TLB misses?

### 3.1. Dependent Loads and Pointer Chasing

A pointer chain follows the pattern:

~~~text
load node0.next
        |
        v
load node1.next
        |
        v
load node2.next
~~~

Each step's address depends on the value just loaded. That is **pointer chasing**. When nodes sit in distant regions and miss cache, runtime can be dominated by **per-step latency**, even when total useful bytes are tiny.

Hash lookup tables can also involve dependent loads: reading bucket/metadata to locate keys/values before accessing target data. Yet not all hash tables behave alike: open addressing, probing strategies, and contiguous bucket layouts have different access patterns from linked chaining.

### 3.2. Bandwidth Does Not Replace Latency

A large array scan can issue many independent memory requests and exploit hardware prefetching. A random ID query must first locate the index before knowing the data address, leaving fewer opportunities to overlap reads.

Consequently, on the exact same machine with high DRAM bandwidth, sequential scans and pointer chasing can differ vastly in **useful throughput**. Never infer lookup latency from a single GB/s bandwidth figure.

## 4. Batching Accesses Helps Hide Indirection Cost

Suppose 1,000 IDs need lookup. Processing each ID as "read index, wait, then read data" can create sequential stalls hard to overlap. When IDs are independent, we can pipeline them:

~~~text
Batch IDs:      [idA, idB, idC, idD, ...]
                    |    |    |    |
Lookup phase:     posA posB posC posD     (multiple independent accesses)
                    |    |    |    |
Gather phase:    valA valB valC valD     (accesses via positions)
                    \    |    |    /
                     process results
~~~

Separating lookup and gather exposes multiple independent requests to the CPU, leveraging **memory-level parallelism (MLP)** and bringing needed values closer together in time. There is no guarantee every compiler/runtime realizes the gain; writing a temporary position array also costs memory and bandwidth.

When outputs must preserve the original ID order, the pipeline still tracks **the link between query slot and result**. If positions are sorted by address for more sequential reads, a permutation must restore output order.

## 5. Direct Lookup Tables for Dense Key Domains

When keys are non-negative integers in a small, nearly contiguous range, a **direct-address table** works: the table index is the key itself, and the stored value is the row position.

~~~typescript
// Example: learner IDs in [0, 5], though only 1, 3, 5 exist.
const rowOfId = new Int32Array(6);
rowOfId.fill(-1); // -1 = ID does not exist
rowOfId[1] = 0;
rowOfId[3] = 1;
rowOfId[5] = 2;

const completed = new Int32Array([7, 12, 4]);

function findCompleted(id: number): number | null {
  if (!Number.isSafeInteger(id) || id < 0 || id >= rowOfId.length) {
    return null;
  }
  const row = rowOfId[id];
  if (row === -1) return null;
  return completed[row];
}

console.log(findCompleted(3)); // 12
console.log(findCompleted(2)); // null
~~~

Here:

- `rowOfId[id]` is a direct indexed lookup.
- `completed[row]` is an indirect access into the data column.
- Sentinel `-1` distinguishes missing IDs from row position 0.
- Choosing `Int32Array` caps representable positions to the `int32` range.

**Benefit:** table lookup is typically `O(1)` with no hashing or key comparisons. When the table fits in cache, it can be very fast.

**Limitation:** when IDs are sparse or the ID range is huge, a direct table wastes vast amounts of memory.

### 5.1. Sparse Key Domains

Suppose there are only 100,000 learners, yet the largest ID is 1,000,000,000. An `Int32Array` direct-address table spanning the entire domain needs ~4 GB for the lookup table alone, excluding data, despite very few active IDs.

For sparse IDs, `Map<id, row>` or another hash/indexed structure is usually more memory-efficient because auxiliary memory scales with active key count, trading off metadata overhead, hashing/probing, and potentially different locality.

**Rule:** analyze both `element count (N)` and `key universe size (U)`. A direct table has `O(U)` footprint, while a hash table generally has `O(N)` footprint — though never substitute Big-O notation for measuring actual byte sizes.

## 6. Hash Tables, Binary Search, and Other Index Types

No single lookup structure wins across every scenario.

| Structure | Typical lookup | Full traversal | Considerations |
|---|---|---|---|
| Direct array by ID | `O(1)` when ID is within valid domain | May skip many empty slots | Huge footprint if ID universe is sparse |
| Hash map | Expected near `O(1)` on average | Bucket/key iteration depends on implementation | Hashing, load factor, collisions, allocations, locality |
| Sorted key array + binary search | `O(log N)` comparisons | Contiguous key data, suited to scans/ranges | Binary search steps can jump far; inserts/deletes can be costly |
| B-tree/B+tree | Multi-level tree lookup | Favorable for ranges and large storage | Node/bucket sizing, tree depth, update cost |
| Sorted index positions | `O(log N)` key search; then payload gather | Traverses in key order without moving original data | Adds one level of indirection for payload |
| Sparse set | `O(1)` membership on bounded integer IDs | Contiguous dense ID scan | Sparse array scales with ID range; deletion alters dense order |

Big-O counts steps in terms of data size, **without capturing cache misses, branch mispredictions, TLB misses, or allocations**. An `O(log N)` binary search on a compact key array can beat a hash map on some workloads, while a hash map wins on others.

### 6.1. Choose by Business Query Shape

- **Need only specific ID lookups:** hash map, or direct-address table when IDs are dense.
- **Need range queries over scores, timestamps, or names:** sorted index, B-tree, or ordered index.
- **Need to iterate many entities sharing a component:** sparse set/dense array or appropriate ECS storage.
- **Need both random queries and column scans:** ID-to-position index + contiguous data columns.
- **Need very frequent updates:** measure index maintenance cost, not only `get()` speed.

## 7. Indirect Indexing Keeps Primary Data Contiguous

Suppose a table stores courses in insertion order, while a report needs them sorted by learner count without altering physical data order:

~~~text
Physical rows:
  row 0: course A, learners 60
  row 1: course B, learners 20
  row 2: course C, learners 90

Sorted positions by learners ASC:
  [1, 0, 2]

Read through index:
  data[1], data[0], data[2]
  => B, A, C
~~~

We can store a **permutation vector** or sorted index to change traversal order without copying whole rows.

~~~typescript
const courseIds = ["A", "B", "C"] as const;
const learnerCounts = new Int32Array([60, 20, 90]);

const sortedRows = Array.from(
  { length: learnerCounts.length },
  (_, row) => row
).sort((a, b) =>
  learnerCounts[a] - learnerCounts[b] || a - b
);

console.log(sortedRows); // [1, 0, 2]

const sortedCourses = sortedRows.map(row => ({
  courseId: courseIds[row],
  learners: learnerCounts[row]
}));
~~~

`sortedRows` stores no duplicates of row data — only positions. That saves copying large payloads, though `data[sortedRows[i]]` may visit distant rows and reduce locality compared to scanning in physical order.

### 7.1. Selective Queries vs. Scan Queries

When only 10 matching rows are needed, finding 10 positions and gathering them can beat scanning a million rows. When computing over 95% of rows, scanning contiguous columns can beat dereferencing an index per row.

This is the basis of **index lookup vs. sequential scan** across data systems: query selectivity, payload width, cache state, batching, and query overhead all shape the winner.

## 8. Sorted Indices and Keyed Search

A sorted key array enables binary search. When primary data is not sorted by key, maintain a position array:

~~~typescript
type CourseRow = Readonly<{
  courseId: string;
  enrolled: number;
}>;

const rows: readonly CourseRow[] = [
  { courseId: "C", enrolled: 90 },
  { courseId: "A", enrolled: 60 },
  { courseId: "B", enrolled: 20 }
];

const byId = rows.map((_, i) => i)
  .sort((a, b) => rows[a].courseId.localeCompare(rows[b].courseId));

function findById(id: string): CourseRow | null {
  let lo = 0;
  let hi = byId.length;

  while (lo < hi) {
    const mid = lo + Math.floor((hi - lo) / 2);
    const at = rows[byId[mid]].courseId;
    if (at < id) lo = mid + 1;
    else hi = mid;
  }
  if (lo === byId.length) return null;
  const row = rows[byId[lo]];
  return row.courseId === id ? row : null;
}
~~~

This snippet intentionally uses `<` for lower-bound search. **Pitfall to avoid:** the comparator used in `sort()` and binary search **must be consistent**. Above, `localeCompare` and `<` do not always agree across Unicode strings or locales. For ASCII IDs with defined ordering, use **the exact same comparator** in both places; for example:

~~~typescript
const compareId = (a: string, b: string): number =>
  a < b ? -1 : a > b ? 1 : 0;

const indexById = rows.map((_, i) => i)
  .sort((a, b) => compareId(rows[a].courseId, rows[b].courseId));

function findCourse(id: string): CourseRow | null {
  let lo = 0;
  let hi = indexById.length;
  while (lo < hi) {
    const mid = lo + Math.floor((hi - lo) / 2);
    const key = rows[indexById[mid]].courseId;
    if (compareId(key, id) < 0) lo = mid + 1;
    else hi = mid;
  }
  if (lo >= indexById.length) return null;
  const candidate = rows[indexById[lo]];
  return compareId(candidate.courseId, id) === 0 ? candidate : null;
}
~~~

The first example used mismatched comparators to illustrate a **common design bug**; use the unified-comparator `findCourse` variant instead. In real systems, also clarify whether keys are unique. If multiple rows share a key, lower-bound finds the first match and does not automatically distinguish single vs. multi-row returns.

### Secondary Indices Do Not Auto-Sync on Mutation

If `rows[i].courseId` or `enrolled` changes, sorted indices become stale. They are **derived data** built from source data. When the source mutates, update or rebuild the index within the same transaction or snapshot.

## 9. Sparse Sets in ECS: Membership Checks and Dense Scans

In an **Entity Component System (ECS)**, the set of entities holding a component commonly requires two operations:

- Answering quickly: "Does this entity ID have the component?"
- Scanning entities with the component contiguously for batch processing.

A **sparse set** uses two regions:

~~~text
dense:  [5, 12, 3]             # Holds only entities with the component
position:0  1  2

sparse[5]  = 0
sparse[12] = 1
sparse[3]  = 2

has(id) =
  sparse[id] is a valid position
  and dense[sparse[id]] == id
~~~

The dense array supports contiguous scans. The sparse array gives `O(1)` ID membership checks when IDs lie inside the allocated range, though memory grows if the ID range is huge relative to active entities.

### 9.1. Minimal Implementation

~~~typescript
class SparseSet {
  private readonly sparse: Int32Array;
  private readonly dense: number[] = [];

  constructor(capacity: number) {
    if (!Number.isSafeInteger(capacity) ||
        capacity <= 0 || capacity > 0x7FFFFFFF) {
      throw new RangeError("Invalid capacity");
    }
    this.sparse = new Int32Array(capacity);
    this.sparse.fill(-1);
  }

  private validId(id: number): boolean {
    return Number.isSafeInteger(id) &&
      id >= 0 && id < this.sparse.length;
  }

  has(id: number): boolean {
    if (!this.validId(id)) return false;
    const pos = this.sparse[id];
    return pos >= 0 &&
      pos < this.dense.length &&
      this.dense[pos] === id;
  }

  add(id: number): boolean {
    if (!this.validId(id)) {
      throw new RangeError("ID outside allocated capacity");
    }
    if (this.has(id)) return false;
    if (this.dense.length >= 0x7FFFFFFF) {
      throw new RangeError("Too many elements");
    }
    this.sparse[id] = this.dense.length;
    this.dense.push(id);
    return true;
  }

  remove(id: number): boolean {
    if (!this.has(id)) return false;
    const pos = this.sparse[id];
    const lastPos = this.dense.length - 1;
    const movedId = this.dense[lastPos];
    this.dense.pop();

    if (pos !== lastPos) {
      this.dense[pos] = movedId;
      this.sparse[movedId] = pos;
    }
    this.sparse[id] = -1;
    return true;
  }

  snapshotIds(): readonly number[] {
    return [...this.dense];
  }
}

const active = new SparseSet(100);
active.add(5);
active.add(12);
active.add(3);
active.remove(12);
console.log(active.snapshotIds()); // [5, 3]
~~~

`remove` uses **swap-with-last**. Deletion is fast because the last element moves into the vacated slot, yet it **alters dense order**. If order is a business invariant, a sparse set of this shape is unsuitable; use a different structure or contract.

### 9.2. Component Data Must Move Consistently

If `dense` stores IDs alongside parallel component columns `x[]`, `y[]`, `velocity[]`, swap-with-last must swap the **exact same position** across every related column. Updating `dense` without moving component values causes entities to read another entity's components.

~~~text
Before:
  dense IDs: [5, 12, 3]
  x values:  [A,  B, C]

Remove 12 via swap-with-last:
  dense IDs: [5, 3]
  x values:  [A, C]           # Must swap corresponding data too
~~~

Lesson: the structure speeds up ID checks at the cost of enforcing **positional alignment across multiple columns**. Entity deletion APIs must update all mappings inside one controlled mutation boundary.

## 10. Handles, Generations, and Stale-Reference Risks

A dense array `position` is generally **unstable**: deletions/swaps move other entities into vacated positions. If an API or background job saves a raw position and reuses it later, it can access the wrong entity's data.

A common entity-registry solution uses a **handle** combining slot and generation:

~~~typescript
type Handle = Readonly<{
  slot: number;
  generation: number;
}>;

type RegistrySnapshot = Readonly<{
  generations: Uint32Array;
  positions: Int32Array; // -1 means slot is inactive
}>;

function resolveHandle(
  registry: RegistrySnapshot,
  handle: Handle
): number | null {
  const { slot, generation } = handle;
  if (!Number.isSafeInteger(slot) ||
      slot < 0 || slot >= registry.positions.length ||
      registry.generations.length !== registry.positions.length) {
    return null;
  }
  if (!Number.isSafeInteger(generation) ||
      generation < 0 || generation > 0xFFFFFFFF) {
    return null;
  }
  if (registry.generations[slot] !== generation) return null;
  const position = registry.positions[slot];
  return position >= 0 ? position : null;
}
~~~

When freeing a slot, the system increments its generation before reusing the slot for a new entity. Stale handles carry an outdated generation and fail resolution. However:

- `positions` must still be updated whenever data compacts or swaps.
- Slot and generation updates require explicit synchronization with multiple writers.
- Finite generations can **wrap around**; with `Uint32`, enough slot reuses reintroduce ABA risk. Set allocation limits, reuse policies, or generation widths to match system lifetimes.
- `Readonly` around typed arrays offers only limited compile-time protection; it does not freeze backing buffers at runtime.
- Generation checks prevent stale references, **never replacing authorization** or ID validation on untrusted input.

Adding generations also incurs overhead: extra metadata, an extra read/compare, and slot lifecycle management. In return, it eliminates a subtle class of ID-reuse bugs.

## 11. Multi-Level Indices: One Query Can Become Multiple Cache Misses

Production systems often layer lookups:

~~~text
learnerId
   |
   v
Hash map learnerId -> entity handle
   |
   v
Registry handle -> dense position
   |
   v
Chunk mapping dense position -> chunk/local index
   |
   v
Column offset -> byte range
   |
   v
Decode value
~~~

Each layer adds responsibility and potential memory accesses. Real impact depends on:

- Whether metadata already sits in cache.
- Whether locating the next layer depends on the prior layer's output.
- Whether the structure can batch **multiple independent queries** together.
- The size and access frequency of each table.
- Whether memory is fragmented, crosses NUMA nodes, or suffers TLB misses.

### 11.1. Cost Formula for Forming Hypotheses Only

For a chain of `k` *dependent* loads all missing upper cache levels, single-query wait time can be intuitively sketched as:

\[
T \approx
\sum_{j=1}^{k} L_j + T_{\text{compute}}
\]

where `L_j` is the unhidden latency of the `j`-th load. This is **not an exact physical law**: out-of-order execution, MLP, prefetching, cache hits, and shared lines can dramatically change measured times. Under batched independent queries, total throughput is not simply query count multiplied by that formula.

An index is **not automatically bad** just because it adds a dereference. If it avoids scanning a million rows, the extra lookup is usually well worth it. The real question is: "does the total cost of the entire workload go down?"

## 12. Gather, Scatter, and Access Ordering

**Gather** reads elements from a data region using a position list. **Scatter** writes results into selected positions:

~~~text
data:      [10, 20, 30, 40, 50]
positions: [4, 0, 3]

gather:    [50, 10, 40]

scatter (write back using same positions):
  data[4], data[0], data[3] are updated
~~~

~~~typescript
function gatherInt32(
  data: Int32Array,
  positions: readonly number[]
): Int32Array {
  const output = new Int32Array(positions.length);
  for (let i = 0; i < positions.length; i++) {
    const p = positions[i];
    if (!Number.isSafeInteger(p) || p < 0 || p >= data.length) {
      throw new RangeError("Position out of range");
    }
    output[i] = data[p];
  }
  return output;
}

const values = new Int32Array([10, 20, 30, 40, 50]);
console.log([...gatherInt32(values, [4, 0, 3])]); // [50, 10, 40]
~~~

### 12.1. Sorting Positions to Improve Locality

If batch processing permits temporary reordering, sorting positions ascending can cut address jumps:

~~~text
Query order:    [95, 3, 28, 4]
Sorted access:  [3, 4, 28, 95]
~~~

Outputs must still map back to their original queries. Store `(queryIndex, position)` pairs, sort by position, read more contiguously, and write results to `output[queryIndex]`.

**Do not sort every batch automatically.** Sorting costs `O(Q log Q)` and builds metadata; for small batches or already-local positions, gains may not cover overhead. Measure with real ID distributions.

### 12.2. Scatter and Duplicate Positions

If `positions = [2, 2]`, two writes hit the same slot. Sequentially, the outcome depends on order; in parallel, it creates a race or requires atomics.

Before scattering, define the contract:

- Reject duplicate positions?
- Use last-write-wins?
- Combine via a reduction?
- Use atomic adds or pre-aggregate by key before writing?

Never assume "distinct logical IDs" always map to distinct positions if aliasing or corrupt index tables are possible.

## 13. TLB, Page Size, and Indirect Access

CPUs use virtual addresses; the **Translation Lookaside Buffer (TLB)** caches recent virtual-to-physical address translations. When accesses jump across many distinct memory pages, the TLB can miss, forcing extra page-table walks.

~~~text
Many random lookups:

Page A: lookup index
Page Q: payload 1
Page M: payload 2
Page Z: payload 3

The TLB struggles to retain all translations when the working set
is large and accesses span many pages.
~~~

Hence, beyond cache lines, watch:

- How many **memory pages** does a lookup sequence touch?
- Does allocating many small objects scatter them across numerous pages?
- Can data be packed contiguously or in chunks to shrink the page working set?
- Where might huge pages help, and what operational/fragmentation costs do they introduce?

Huge pages do not guarantee speedups; they can worsen fragmentation or complicate operations. Consider them only when profiling clearly identifies TLB/page walks as a bottleneck.

## 14. Secondary Indices Must Stay Consistent with Primary Data

An `id -> position` lookup table is **derived data**. When primary data changes, the index can go stale:

~~~text
Before:
  IDs:      [A, B, C]
  x:        [7, 8, 9]
  index:    A->0, B->1, C->2

Remove B via swap-with-last:
  IDs:      [A, C]
  x:        [7, 9]

CORRECT index:
  A->0, C->1

WRONG index if update is forgotten:
  A->0, C->2   # out-of-bounds read
~~~

On inserts, deletes, sorts, or compaction, clarify **what is the source of truth** and how the index updates:

1. Primary data is authoritative; indices can be rebuilt from it.
2. Mutations update both data and index together, or build a new snapshot and publish atomically.
3. With concurrent readers/writers, use locks, transactions, versioning, or atomic snapshot swaps.
4. If an index is a droppable cache, define clear invalidation/rebuild triggers.
5. When sharding indices across chunks, handle cross-chunk moves and global mapping updates.

### 14.1. Snapshot Indices and Copy-on-Write

A read-heavy system can construct `dataVersion=8` and `indexVersion=8` and publish them as **one snapshot**. Readers see a consistent version; writers prepare version 9 without mutating what readers inspect.

In trade-off, rebuilding indices costs time and memory. For write-heavy workloads, incremental maintenance or explicitly synchronized mutable structures may fit better.

### 14.2. Indices Do Not Fix Bad Input Data

If two rows share `learnerId` when uniqueness is required, overwriting entries in a `Map` merely **hides duplicate bugs**. Validators must reject uniqueness violations or apply explicit merge rules. In databases, unique constraints remain essential under concurrent writers.

## 15. Index Memory Cost: Calculate Before Optimizing

Suppose a column holds **10 million rows**. Using 32-bit positions:

\[
10{,}000{,}000 \times 4
=40{,}000{,}000\ \text{bytes}
\approx40\ \text{MB}
\]

Using 64-bit positions, the position array alone takes ~**80 MB**. Adding a second index and a 1-bit/row validity bitmap increases metadata substantially.

| Illustrative component | Size for 10 million rows |
|---|---:|
| 32-bit position array, 1 position/row | 40 MB |
| 64-bit position array, 1 position/row | 80 MB |
| 1-bit/row bitmap | 1.25 MB |
| Two independent 32-bit position arrays | 80 MB |
| Hash map ID → position | Depends on implementation, load factor, key type, buckets, allocator |

Figures are in **decimal units**, excluding object headers, alignment, or allocator slack. For string IDs, key string storage can dwarf the positions themselves; never estimate map footprint purely from `N × sizeof(position)`.

### 15.1. Shrinking Index Footprint and Depth

Options to consider:

- Use 32-bit positions instead of 64-bit when row counts and formats allow.
- Split datasets into chunks so **local** indices stay narrow, paired with one chunk-level mapping.
- Pack co-accessed lookup metadata tightly.
- Separate hot lookup metadata from rarely needed cold information.
- Evaluate perfect hashing, flat hash maps, or sorted vectors when data is relatively static and workloads match.

Every choice trades off: shrinking footprint may add arithmetic or another lookup step. Never assume "fewer bytes is always faster"; smaller footprints aid caches, yet decoding or converting indices carries CPU cost.

## 16. Indices for One-to-Many Relations: CSR and Offsets Instead of Pointers

Not every lookup returns a single position. A course can have many lessons, or a graph entity many neighbors. Storing each variable-length list as its own vector creates many objects and allocations.

A data-oriented alternative is **Compressed Sparse Row (CSR)** or an `offsets + adjacency` model:

~~~text
Courses:
  course 0 -> [A, B]
  course 1 -> []
  course 2 -> [C, D, E]

offsets:   [0, 2, 2, 5]
adjacency: [A, B, C, D, E]

course 2:
  adjacency[offsets[2] : offsets[3]]
  => [C, D, E]
~~~

This is still indirect access, yet a course's neighbors sit contiguously in one buffer. It fits batch neighbor scans or graph traversals with local adjacency patterns.

### 16.1. Pros and Cons

| Pros | Cons |
|---|---|
| Two offsets bound a row's neighbors | Inserting/deleting edges in the middle shifts suffixes and edits offsets |
| Neighbors sit contiguously for one row | Jumping to distant target node data still causes random gathers |
| Leaner metadata than separate vectors in some workloads | Node IDs and node payloads may need another mapping layer |
| Suited to scans, batching, and read-heavy paths | Frequent updates may require overlays or periodic rebuilds |

For graphs, **adjacency-list contiguity does not guarantee target-node payload contiguity**. Reading `neighborId` and then accessing `nodeData[neighborId]` can still suffer random access and TLB penalties.

## 17. SIMD, Vectorization, and the Limits of Gather

SIMD executes the same operation across multiple elements. When data is contiguous, CPUs issue vector loads from adjacent addresses. When an index produces scattered addresses, kernels may fall back to **vector gather** instructions or scalar loads.

~~~text
Contiguous:
  load x[0..7] -> vector -> compute

Indexed gather:
  positions = [9, 2, 800, 4, ...]
  load x[9], x[2], x[800], x[4], ...
  -> multiple addresses, varying locality
~~~

Some ISAs offer hardware vector gather/scatter, yet throughput and latency depend heavily on architecture and data locality. Having a gather instruction **does not mean** indirect accesses match contiguous vector loads.

### Cutting Indirection Cost in Large Kernels

1. **Avoid repeat lookups once positions are known:** resolve mappings once per batch and reuse them while data is unchanged.
2. **Filter before gathering wide payloads:** when cheap metadata decides eligibility, avoid pulling wide data first.
3. **Sort/group nearby positions** when reorder overhead is outweighed by locality gains.
4. **Materialize into a processing layout** when the same position subset will be scanned repeatedly.
5. **Measure auto-vectorization and cache misses** instead of assuming the compiler vectorizes every loop cleanly.

Sometimes copying selected entries into a contiguous scratch buffer and running several operations there beats repeated gathers. Yet extra copying is real cost; for one-off passes or tiny sets, it can slow execution down.

## 18. Benchmarking Lookups and Indirection Properly

Benchmarking `Map.get()` in isolation fails to represent real workloads. Separate the questions:

| Experiment | Purpose |
|---|---|
| Contiguous array scan | Baseline for locality and bandwidth |
| Random ID lookup via direct table | Dense-index lookup cost |
| Random ID lookup via hash map | Hashing/bucket/probing cost |
| Binary search over sorted keys | Comparison count vs. cache locality trade-off |
| Random-position payload gather | Post-lookup payload fetch cost |
| Ascending-sorted position gather | Potential locality gain |
| 1-ID lookup vs. batch of 1,000 IDs | MLP utilization and overhead amortization |
| Delete/compact 1% of rows then query | Index maintenance cost and mapping correctness |
| Varying ID density and load factor | Direct table vs. hash map vs. sparse set trade-offs |

### 18.1. Designing Benchmark Datasets

Prepare at least two distributions:

- **Near-sequential:** IDs correlate with positions; small or cache-resident working set.
- **Random/sparse:** IDs uncorrelated with positions; working set exceeds LLC.

Also separate hit/miss ratios: 100% hits, 10% misses, 50% misses, and skewed hot-key access vs. uniform access across the set.

Never label a measurement "hash map cost" if it includes string decoding, database queries, output allocations, and key construction. Isolate build, lookup, gather, and update phases.

### 18.2. Avoiding Compiler/JIT Benchmark Traps

- **Consume outputs** to prevent dead-code elimination.
- Warm up JIT runtimes; run long enough across multiple trials.
- Hold data, ID distributions, and hit/miss ratios constant across variants.
- Report median/p95 latency for request paths and throughput for batch paths.
- Measure memory footprint, allocations, and cache/TLB misses where supported.
- Check CPU frequency scaling, affinity, NUMA placement, and background noise.
- Always verify lookup correctness before comparing speed.

No fixed speedup multiplier applies to every index type. A hash map can beat binary search on random lookups, lose to linear scans on tiny sets, and substantially inflate memory footprint.

## 19. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Equating business IDs with physical indices | Compaction/sorting makes IDs point to wrong rows | Use an `ID → position` map or handles |
| Looking only at Big-O, ignoring dereferences | Misjudging lookup latency | Measure cache/TLB/MLP and workload behavior |
| Direct table for a super-sparse ID range | Massive RAM waste | Consider hash map, sorted index, or chunking |
| Using `Set<object>` for ID uniqueness | Duplicate logical IDs slip through | Key by validated primitive IDs |
| Forgetting a sentinel for missing rows | Confusing position 0 with "not found" | Use `-1` or explicit validity tracking |
| Deleting via swap-with-last without updating indices | IDs read wrong data or go out of bounds | Update dense, sparse, and component columns together |
| Holding raw positions across versions | Stale references after reordering | Use stable handles/versions/generations |
| Using generations while ignoring wrap/ABA | Old handles can falsely validate again | Enforce bounds and slot lifecycle policies |
| Building a secondary index once and forgetting updates | Index breaks after key changes or compaction | Invalidate/rebuild or update atomically |
| Mixing comparators between sort and search | Binary search misses valid entries | Share one exact comparator |
| Ignoring duplicate positions during scatter | Lost updates/races or unpredictable outputs | Reject duplicates or use reduction/atomics per contract |
| Forcing SIMD on arbitrary random gathers | No gains, extra overhead | Batch, pre-filter, measure locality |
| Measuring lookup without build and update | Picking an index too costly to maintain | Benchmark the entire lifecycle |
| Sorting positions for tiny batches | Sort overhead exceeds cache savings | Compare unsorted vs. sorted empirically |
| Treating an index as an authorization boundary | Unauthorized data access risk | Enforce auth/tenant checks at API and read boundaries |

## 20. Workflow for Designing a Data-Oriented Lookup Path

**Step 1 — Define the logical key.** Are IDs stable? Global, per-tenant, or per-shard? Can IDs be recycled?

**Step 2 — Characterize the workload.** Random lookup rate, sequential scans, range queries, hit/miss ratios, batch reads, and update frequency.

**Step 3 — Pick the authoritative source.** Does primary data live in arrays, columns, a database, or snapshots? Is the index authoritative or derived?

**Step 4 — Choose lookup structures.** Dense direct table, hash map, sorted index, sparse set, CSR, or hybrid based on key space and access patterns.

**Step 5 — Write down invariants.** Sentinels, index bounds, key uniqueness, generations, ordering, alignment between positions and components, and snapshot lifecycles.

**Step 6 — Design updates.** How do inserts, deletes, compaction, and sorts update indices? Transactions, copy-on-write, or versioned rebuilds?

**Step 7 — Optimize for batches.** Can cheap metadata pre-filter requests, cut indirection depth, sort positions, or materialize selected values?

**Step 8 — Measure and compare.** Benchmark build/lookup/gather/update on representative data; check latency, throughput, cache/TLB, footprint, and correctness.

## 21. Practice Exercises

### Exercise A — Calculating Indirection Cost

Given an `id -> position` table and a data array, assume each lookup reads one cache line for the index and one cache line for the data. Explain when both lines might already sit in cache, and why runtime cannot be deduced merely from summing 128 bytes.

**Pass criteria:** mention latency, dependent loads, cache hierarchy, MLP, and working set without turning 64 bytes into a mandatory universal constant.

### Exercise B — Dense vs. Sparse IDs

Design lookups for 100,000 IDs in `[0, 120,000]`, then for 100,000 IDs spread up to 1 billion. Estimate the footprint of an `Int32Array` direct table and propose an alternative for the sparse domain.

**Pass criteria:** distinguish `N` and `U`, compare footprint against hashing/metadata, and specify bounds and sentinels.

### Exercise C — Sparse Set Deletion

Start with `dense = [5, 12, 3]`, matching `sparse`, and three component values `[A, B, C]`. Delete ID 12 via swap-with-last and write the resulting `dense`, `sparse`, and component arrays. Trace `has(3)` and `has(12)` afterward.

**Pass criteria:** ID 3 moves to position 1, data `C` moves with ID 3, and ID 12's old index is invalidated.

### Exercise D — Gather and Order Restoration

Given `positions = [9, 2, 7, 1]` and a 10-element array, sort accesses ascending for locality while returning outputs in original query order. Measure sorting and scratch buffer overhead too.

**Pass criteria:** retain `(queryIndex, position)` pairs, restore exact output order, and avoid claiming "sorting is always faster."

### Exercise E — Index Snapshots and Concurrent Updates

Two workers read data version 7. Worker A compacts rows and publishes version 8; Worker B wants to write results using version 7 positions. Propose a policy preventing wrong writes, comparing version checks, stable handles, and copy-on-write snapshots.

**Pass criteria:** forbid writing via stale-snapshot positions without validation; identify synchronization points or publish protocols.

### Exercise F — Workload-Driven Index Choice

A system holds 5 million records: 90% of queries filter a time range returning 5% of rows, while 10% are direct ID lookups. Compare an `ID → position` hash map, time-sorted index, column scan, and hybrid approach. Outline a benchmark plan.

**Pass criteria:** select structures using selectivity, footprint, build/maintenance cost, and total latency rather than Big-O alone.

## 22. Self-Assessment Checklist

- [ ] Distinguish logical ID, physical index, lookup table, handle, and pointer.
- [ ] Understand why reading an index then reading data can be two dependent loads.
- [ ] Never use Big-O as a substitute for memory-wait latency.
- [ ] Account for cache lines, TLB, locality, and MLP opportunities.
- [ ] Distinguish dense vs. sparse ID spaces before choosing a direct-address table.
- [ ] Know when hash maps, sorted indices, or sparse sets fit.
- [ ] Enforce sentinels/validity and bounds checks before dereferencing.
- [ ] Update both mappings and component columns together on swap-with-last.
- [ ] Never treat positions as durable identity when data can compact.
- [ ] Ensure handle generations have reuse limits and ABA wrap handling.
- [ ] Rebuild or maintain secondary indices consistently with source data versions.
- [ ] Handle output order and duplicate positions during gather/scatter.
- [ ] Adopt batching and SIMD only when measurements confirm gains.
- [ ] Include build, lookup, gather, update, and footprint in benchmarks.
- [ ] Never mistake an ID lookup for an authorization/tenant boundary.

## Conclusion

**Lookup tables and indirect indexing** decouple **logical identity** from **physical position**: primary data can stay contiguous for batch scans while APIs still query quickly by ID or alternate orderings. In exchange, each mapping layer consumes memory, requires maintenance, and can introduce cache misses, TLB misses, or dependent load chains.

In data-oriented thinking, define keys, invariants, ownership, and index lifecycles before optimizing. Pick direct tables, hash maps, sorted indices, sparse sets, or CSR based on **key space and workload**; protect compaction, sorting, and deletion with consistent mapping updates; and adopt batching, locality reordering, and SIMD where evidence backs them. A good index is one that **lowers total real-workload cost**, not merely one with pretty Big-O notation on paper.
