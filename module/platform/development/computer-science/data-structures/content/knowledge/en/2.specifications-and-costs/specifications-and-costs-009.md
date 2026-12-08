# Initial Build Cost and Subsequent Update Costs

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we do not merely ask how long a single search, insertion, or deletion takes; we must also ask: **how much work does it take to construct the structure from initial data, and how much extra do we pay as data changes over its lifetime?** This is a core part of the **Specifications and Costs** chapter.

One structure may build very quickly yet be expensive to update; another requires upfront index construction or extra memory allocation in exchange for handling subsequent updates efficiently. Arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs each carry distinct trade-offs. Choosing well depends on operation specifications, invariants to maintain, time and memory complexity, and the real workload.

## 1. Lifecycle cost model

Suppose we start with `n₀` input elements, and after construction the system performs `u` updates and `q` queries. We separate the costs:

- **Initial build cost:** reading data, allocating storage, sorting, linking nodes, computing hashes, building trees, constructing heaps, or creating adjacency lists.
- **Update cost:** inserting, deleting, changing values or keys, updating graph edges, and performing any adjustments required to keep the structure valid.
- **Query cost:** indexed reads, key lookups, min/max peeks, traversals, edge checks, or ordered selection.
- **Rebuild cost:** recomputing part or all of the structure, such as reconstructing an index or re-sorting data after a batch of updates.
- **Memory cost:** data storage, spare capacity, pointers, index tables, temporary regions during rebuilds, and any retained old versions.

A general model for **execution time** is:

```text
T_total = T_build(n0)
        + Σ T_update(i, n_i)
        + Σ T_query(j, n_j)
        + Σ T_rebuild(k)
```

Here `n_i` is the structure's size at the `i`-th operation: update cost can grow as data grows. **Memory is not added directly to time**; evaluate steady-state footprint, peak memory, and allocation/deallocation overhead separately for each candidate.

When there are `u` updates of one kind and `q` queries of one kind, a rough planning approximation is:

```text
T_total ≈ B(n0) + u × U(n) + q × Q(n) + R
```

This expression is only an approximation when `n` changes little or when `U(n)` and `Q(n)` reflect average costs suitable for the real workload. When precise analysis is needed, account for each point in time, including updates that trigger resizing.

### 1.1. Do not confuse complexity categories

| Concept | Meaning | Example |
|---|---|---|
| **Worst case** | Upper time bound for a single operation at a given input size | A single `append` when a dynamic array must reallocate can take O(n). |
| **Average over input distribution** | Expectation under a probabilistic model of data or inputs | Hash table lookup is typically described as O(1) expected under suitable hashing and key distribution. |
| **Amortized** | Total cost of an operation sequence spread across operation count, without requiring random inputs | A sequence of `append` calls into a geometrically growing dynamic array is O(1) amortized per call. |
| **Bulk build cost** | Constructing a structure from all initially available data at once | `heapify` builds a binary heap from `n` elements in O(n). |

An O(1) **amortized** operation can still exhibit slow O(n) calls. An O(1) **expected** operation does not imply an O(1) worst-case bound. State assumptions precisely when comparing.

## 2. Building from scratch differs from inserting one by one

The same final state can be constructed in multiple ways with different complexities.

### 2.1. Dynamic array: how does knowing the count upfront help?

To store `n` elements in a dynamic array, we can append them one by one. If `capacity` grows by a factor strictly greater than 1, total time for `n` `append` calls from empty is typically **O(n)** amortized, even though occasional calls copy the buffer.

If `n` is known upfront, implementations supporting **reserve/preallocate** can allocate sufficient capacity ahead of time, reducing reallocations. However, reserving capacity does not initialize `n` logical elements, and not every language or API offers `reserve`.

For example, in Python, `list` manages its buffer automatically, whereas `[None] * n` immediately creates `n` elements holding `None`; it **changes the logical size itself**, rather than merely reserving capacity.

### 2.2. Binary heap: O(n) bulk build vs. O(n log n) incremental insertion

Suppose we have `n` priorities to organize into a **min-heap**.

- **Inserting one by one:** calling `heappush` repeatedly. Each push takes at most O(log n) to sift up into a valid position; total upper bound is **O(n log n)**.
- **Bulk construction:** running `heapify` bottom-up from the last non-leaf nodes toward the root. Total cost is **O(n)**.

The O(n) bound may look surprising since adjusting a single node can take O(log n). The reason is that most nodes sit near the leaves: they have tiny heights and need very few sift steps. Only a small fraction of nodes near the root can travel far.

```python
import heapq

priorities = [8, 3, 9, 1, 7, 4, 2]

heapq.heapify(priorities)   # O(n), mutates input list in place.
heapq.heappush(priorities, 5)  # O(log n).
smallest = heapq.heappop(priorities)  # O(log n).

print(smallest)  # 1
```

In a binary min-heap, the invariant to preserve is **parent key is no larger than children keys**. Once built, each insert or extract-min only adjusts a path of length O(log n), instead of rebuilding the entire heap.

Note: Python's `heapq` does not directly provide "locate and update an item's priority by ID." Without the item's position, locating it inside the heap can cost O(n). An *indexed priority queue* maintaining an ID → position map supports priority updates in O(log n), at the cost of extra memory and index maintenance.

### 2.3. Search trees and already-sorted data

For binary search trees:

- Inserting `n` keys into a **self-balancing tree** has an O(n log n) bound.
- Inserting into an **unbalanced** tree in an adversarial order, such as ascending order, can create a chain-like tree costing O(n²) overall.
- If **a sorted key sequence is already available** and the algorithm builds a balanced tree by choosing the middle element as root, the tree can be built in O(n). If the data is unsorted and sorting is required first, include that sorting cost.

Do not compare "O(n) tree build" against "O(log n) per-key insertion" while omitting input preconditions or construction algorithms.

### 2.4. Hash tables and graphs

Hash tables are typically constructed by inserting key–value pairs. With a suitable hash function and load management strategy, **building from `n` entries takes O(n) expected/amortized time**. Still, account for potential table expansions (*rehash*) and hash collisions. A single rehash must redistribute roughly O(n) entries.

For a graph with `V` vertices and `E` edges:

- Building **adjacency lists** from input usually takes O(V + E), provided vertex storage is created directly and each edge appends to a neighbor list in O(1) amortized time without per-edge duplicate checks.
- Initializing an **adjacency matrix** requires O(V²) time and memory to allocate/initialize cells, even when edges are scarce.
- Afterward, checking or updating an edge in an adjacency matrix is O(1) given both vertex indices; plain adjacency lists may scan O(deg(v)) to locate an edge of vertex `v`.

A costlier build step can pay off if it buys much faster repeated queries or updates later.

## 3. Build vs. update comparison table

The table below assumes common implementation models. `n` is element count; `V`, `E` are vertex and edge counts; `deg(v)` is the degree of vertex `v`. "Positional" operations assume the index or node pointer is already known, excluding search time unless stated.

| Structure | Initial build cost | Typical updates | Notes |
|---|---|---|---|
| **Fixed-size array** | Initialize `n` values: O(n). | Assign one element by index: O(1). | Cannot grow automatically. Needing higher capacity usually means allocating a new buffer and copying O(n). |
| **Dynamic array** | Append `n` elements from empty: O(n) amortized. | Append at end: O(1) amortized; middle insert/delete: O(n). | Buffer expansion can cost O(n); must track `size` and `capacity`. |
| **Singly linked list** | O(n) if appending with `tail` pointer; O(n²) if scanning from head every time. | Insert at head: O(1); delete after known node: O(1); locate node: O(n). | Modifying links is cheap once positioned, yet finding the position can dominate. |
| **Stack** | Pushing `n` elements: O(n) total with suitable implementation. | `push`/`pop`: O(1) with linked stack; usually O(1) amortized with dynamic array. | LIFO; bounded capacity can cause push failures when full. |
| **Queue/deque** | Enqueuing `n` elements: O(n) total with suitable implementation. | Enqueue back/dequeue front: O(1) with sufficiently sized ring buffer; usually O(1) amortized if resizable. | FIFO; front removal on a plain array by shifting elements can cost O(n). |
| **Hash table** | O(n) expected/amortized under suitable hash distribution. | Insert, delete, update value by key: O(1) expected; occasional O(n). | Rehashing and collisions; keys and hashing must stay consistent. |
| **Self-balancing search tree** | Inserting `n` keys sequentially: O(n log n). | Insert/delete/search by key: O(log n). | Key updates are typically handled as delete old key + insert new key; preserves order and balance. |
| **Binary heap** | `heapify`: O(n); incremental push: O(n log n) upper bound. | `push`/`pop`: O(log n). | Searching an arbitrary item can be O(n); fast priority updates need an auxiliary locator. |
| **Adjacency-list graph** | O(V + E) under assumptions stated above. | Add edge: O(1) amortized if just appending to list; remove edge: typically O(deg(v)) to find. | Duplicate checks, undirected updates, and neighbor-set choices alter costs. |
| **Adjacency-matrix graph** | O(V²). | Add/remove/check edge by index: O(1). | Adding a vertex to a contiguous matrix may require rebuilding an O(V²) matrix. |

"Build" and "update" costs are not independent constants: initial construction determines which indices exist, what spare slots remain, whether the structure is balanced, and which invariants every future edit must preserve.

## 4. Local updates, cascading updates, and full rebuilds

Distinguish three very different kinds of modification.

### 4.1. Local updates

An operation alters only a bounded number of locations. Examples:

- `a[i] = x` on a mutable array: O(1) when the index is valid.
- Updating the value associated with an existing key in a hash table: O(1) expected, assuming the key itself stays unchanged and no secondary indices need updates.
- Inserting a new node at the head of a linked list: O(1).

The implicit assumption is that the operation **does not have to update secondary structures**. If a score-sorted list sits alongside the hash table, changing a score may be fast in the hash table yet force updating its sorted position.

### 4.2. Cascading updates

A small logical change can force many internal elements to move:

- Inserting one number into the middle of a sorted array shifts the tail: O(n).
- Replacing a heap's root with the last element and sifting down: O(log n), even though only one element was removed.
- Updating an AVL or red–black tree may require rotations and balance updates along a path: O(log n).
- Removing a vertex from a graph must clean up incident edges; total cost depends on representation and vertex degree.

**Costs follow invariants:** sorted arrays must maintain order, heaps must maintain parent–child rules, search trees must maintain ordering and balance, and hash tables must preserve key-lookup invariants.

### 4.3. Full rebuilds

Instead of updating a complex structure on every event, changes can be buffered and **rebuilt in batches**.

Suppose a system receives scores and maintains a sorted list. Inserting each arriving score into its right place in a sorted array across `k` insertions can cost up to **O(kn + k²)** due to element shifting as the array grows from `n`.

If ordered queries can tolerate batching, collecting `k` new scores and sorting all `n + k` items costs **O((n + k) log(n + k))**. When the old array is already sorted, pure insertions can do even better: sort the `k` new scores and **merge the two sorted sequences** in O(k log k + n + k) time and O(n + k) space for the new result.

Neither strategy always wins: rebuilding wastes work when only one record changed, whereas incremental updates become costly if a large batch causes repeated element shifting.

## 5. Python example: per-item updates vs. batch updates

The code illustrates three steps: building ordered data, inserting items individually, and sorting a batch then merging. Both paths produce the same ascending sequence; they differ in how work is organized.

```python
from bisect import insort
from heapq import merge

original = [8, 2, 5, 1, 9]
incoming = [7, 3, 6]

# Approach A: Build initially then update item by item.
ordered_a = sorted(original)       # O(n log n).
for value in incoming:
    insort(ordered_a, value)       # O(n) each due to shifting elements.

# Approach B: Buffer changes, sort batch, merge two sequences.
ordered_b = sorted(original)       # O(n log n).
ordered_batch = sorted(incoming)  # O(k log k).
ordered_b = list(merge(ordered_b, ordered_batch))  # O(n + k).

assert ordered_a == ordered_b
print(ordered_b)                   # [1, 2, 3, 5, 6, 7, 8, 9]
```

`insort` finds the insertion index using O(log n) binary search, yet **shifting elements past that index still takes O(n)**. Hence never claim sorted-array insertion is O(log n) merely because it uses binary search.

In Approach B, the snippet computes `sorted(original)` in both branches to compare from the same input. In a real application where `ordered` already exists, pay the initial build cost **once**, then add only subsequent batch-update costs. Also note Approach B allocates memory for the new merged result, whereas Approach A updates in place (barring buffer expansions).

## 6. A decision problem: pay upfront or pay later?

Suppose two designs offer identical functionality and identical query costs. The numbers below are **hypothetical figures for illustration only**, not benchmark standards for any library.

| Time item | Option A: heavy build, fast updates | Option B: fast build, slower updates |
|---|---:|---:|
| Initial build | 2.0 seconds | 0.1 seconds |
| One update | 0.002 seconds | 0.010 seconds |
| Total after `u` updates | `2 + 0.002u` seconds | `0.1 + 0.010u` seconds |

Option A becomes cheaper when:

```text
2 + 0.002u < 0.1 + 0.010u
1.9 < 0.008u
u > 237.5
```

Since `u` is an integer, **starting at 238 updates**, Option A has lower total time under this model. With 20 updates, Option B wins because the upfront build hasn't paid for itself. With 10,000 updates, Option A wins decisively.

The same break-even calculation applies when weighing hash indices, balanced trees, precomputed caches, or update-friendly layouts. Add practical considerations:

1. Per-operation time can vary with `n`, key distribution, cache capacity, and resize frequency.
2. If query speeds differ, include each option's `q × Q` term in the formula.
3. If the structure is rebuilt multiple times, include every rebuild, not just the initial build.
4. If the system has response-time limits, inspect worst-case per-operation latency, not merely totals or averages.
5. If an option exceeds allowed RAM, breaking even on time does not make it viable.

### 6.1. Specify the operation before comparing

Suppose an application manages job-processing sessions. "Updating a task" could mean several distinct operations:

- Changing status by ID → hash tables usually fit key-based lookup.
- Changing priority and repeatedly extracting the lowest-priority task → requires a heap or priority queue supporting key updates.
- Changing deadlines and listing all tasks in a time window → balanced search trees or ordered indices can help.
- Adding a dependency between two tasks → a graph operation whose cost depends on edge storage.

Clarify **how the target data is located before modifying it**. Without an ID or position, finding the element can cost more than writing the new value.

## 7. Incremental updates, periodic rebuilds, or batching?

Three common strategies for continuously changing data:

| Strategy | Suitable when | Trade-offs |
|---|---|---|
| **Incremental update** | Queries must immediately see fresh data; each change can be handled locally. | May require maintaining multiple indices and invariants; updates are more complex. |
| **Batching** | Many changes arrive and can be processed on intervals; bulk operations leverage faster algorithms. | Query structure lags behind until the batch is applied. |
| **Periodic rebuild** | Incremental edits are hard or structural quality degrades after many updates. | Heavy time and peak memory during rebuild; requires consistency management across versions. |

Systems can combine strategies: writing incoming events to a staging buffer, updating a fast ID hash map, and periodically rebuilding an ordered index in batches. This demands clear semantics: before a rebuild, queries must either read both main storage and staging buffer, or accept bounded staleness per specification.

When rebuilding onto a copy and swapping references to the new version, account for **peak memory**: old and new versions coexist temporarily. If concurrent readers use the old version, also plan when old versions may safely be freed.

## 8. Using amortized analysis to avoid misestimation

### 8.1. Dynamic arrays and capacity expansions

Assume a dynamic array doubles `capacity` when full. Appending `n` elements sequentially triggers copies of roughly sizes:

```text
1, 2, 4, 8, 16, ..., up to less than n.
```

Total elements copied across those expansions are less than roughly `2n`. Plus `n` writes for the new elements, total build work from empty stays O(n), giving O(1) **amortized** cost per append.

This relies on **geometric capacity growth**. If each full array grows capacity by just one slot, total copy work across `n` appends can be:

```text
1 + 2 + 3 + ... + (n - 1) = n(n - 1) / 2 = Θ(n²)
```

Thus, you cannot claim O(1) amortized cost for an arbitrary "dynamic array" without knowing its growth strategy.

### 8.2. Hash tables and rehashing

Hash tables typically track **load factor**:

```text
load_factor = number_of_entries / number_of_buckets
```

When load exceeds an implementation's threshold, the table allocates more buckets and redistributes `n` entries, making that update cost O(n). With geometric capacity growth, rehashes occur infrequently enough that total work over many insertions stays O(n) expected/amortized under proper hashing assumptions.

If a key's hash changes while stored inside the table, lookup and deletion by key can stop working. That is a **key invariant**, not merely a performance issue. Likewise, hash tables must resolve collisions according to their policy: two keys sharing a hash must never be assumed equal.

## 9. Applying these ideas to common structures

### 9.1. Read-heavy, rarely modified data

A nearly static key set serves continuous lookups. Building a hash table in O(n) expected time and querying in O(1) expected time suits exact-key lookups. If range queries `[a, b]` or sorted traversal are needed, a balanced tree or sorted array can serve better, despite differing build costs.

**Decision questions:** are queries by ID, order, or range? Are reads frequent enough to repay index build time?

### 9.2. Continuously growing event streams

A system continually appends new events at the end. A dynamic array with `append` is straightforward, offers fast indexed access, and builds `n` events in O(n) amortized time. If only the latest `k` events matter, a **fixed-capacity ring buffer** updates in O(1) using O(k) memory without keeping full history.

**Decision questions:** must all events be retained or only a recent window? Are middle insertions ever required?

### 9.3. Priority queues

One million jobs exist upfront and the highest-priority job is repeatedly extracted. Bulk `heapify` in O(n) saves work over an O(n log n) upper bound of sequential pushes; afterward `pop` and `push` take O(log n). If priorities change frequently by ID, account for an ID-locator index or stale-entry invalidation; a bare heap cannot locate and adjust an arbitrary ID in O(log n).

**Decision questions:** are priorities fixed once or updated often? Do you need min-extraction, ID lookup, or both?

### 9.4. Graphs with frequent edge updates

For sparse networks where `E` is much smaller than `V²`, adjacency lists save memory at O(V + E). Adding edges can be cheap, though finding and removing edges in list-based adjacency lists requires scanning. For dense graphs or very frequent pair edge checks, an adjacency matrix offers O(1) checks and updates at the price of O(V²) memory and initialization.

**Decision questions:** does vertex count change, is the graph sparse or dense, and are common queries listing neighbors or checking specific edges?

### 9.5. Data with historical versions

A **persistent** immutable structure retains previous versions after updates. In a persistent balanced tree, an update creates O(log n) new nodes along a path and shares unchanged subtrees instead of copying all `n` elements. Keeping many versions still retains referenced nodes in memory.

**Decision questions:** do you need undo, snapshot comparison, or historical queries? How much extra memory is acceptable, and when are old versions reclaimed?

## 10. A verifiable selection workflow

When evaluating a data structure for a real problem, follow these steps in order:

1. **Specify input data:** determine `n₀`, upper limits, growth rate, key types, duplicate possibilities, initial order, and graph sparsity/density.
2. **List operations:** clarify where inserts/deletes occur, updates by ID vs. index, ordering constraints, and supported queries.
3. **Estimate frequencies:** query and update rates per time window, and incremental updates vs. bulk batches.
4. **Write invariants:** sorted arrays preserve order, heaps satisfy parent–child bounds, trees obey search/balance rules, hash tables keep keys and buckets consistent.
5. **Compute build cost:** use bulk algorithms where available; include sorting, allocation, and indexing steps.
6. **Compute update and query costs:** specify worst-case, expected, or amortized; add costs of locating elements and updating secondary indices.
7. **Evaluate memory:** distinguish steady-state memory from peaks during resize/rebuild; account for retained old versions.
8. **Benchmark on representative data:** measure build time, update latency percentiles, query latency, reallocation counts, and peak footprint—after data grows as well as initially.

### 10.1. Sample decision table

Suppose an application chooses between a **sorted array**, **hash table**, and **balanced search tree** to store keys:

| Criterion | Sorted array | Hash table | Balanced search tree |
|---|---|---|---|
| Build from `n` unsorted keys | Sort in O(n log n). | O(n) expected. | Insert one by one in O(n log n). |
| Lookup by key | O(log n). | O(1) expected. | O(log n). |
| Insert/delete key | O(n) due to shifting. | O(1) expected, occasional slow rehash. | O(log n). |
| Ascending traversal | O(n). | Usually requires sorting or secondary index. | O(n) via inorder traversal. |
| Best suited for | Few updates, binary/ordered queries, contiguous memory locality. | Frequent exact-key lookups and updates. | Frequent updates alongside ordering or range queries. |

This table covers **only one index by key**. If the application simultaneously needs min queries, ID lookup, and time-ordered scans, multiple structures may be combined—requiring maintenance of **all auxiliary structures** on every change.

## 11. Common pitfalls

- **Looking only at build cost:** an O(n) build is poor comfort if subsequent updates repeatedly cost O(n).
- **Looking only at a single update:** ignoring an O(n log n) initial cost, query cost, or O(n) rebuilds.
- **Equating expected with worst-case:** O(1) expected hash lookup does not guarantee every lookup is equally fast.
- **Equating binary search with fast insertion:** finding the slot takes O(log n) in a sorted array, yet shifting elements still costs O(n).
- **Forgetting element-location cost:** deleting a known linked-list node is O(1) under suitable conditions, yet finding the node can cost O(n).
- **Forgetting invariant maintenance cost:** changing a tree key or heap priority is not an arbitrary overwrite that skips rebalancing or sifting.
- **Forgetting peak memory:** rebuilds may require old, new, and staging structures simultaneously.
- **Optimizing for the wrong workload:** a dataset updated once a month differs completely from one updated thousands of times per second, even if storing the same record types.

## 12. Self-check

**Question 1.** `n` priorities are available upfront. Why prefer `heapify` over `n` calls to `heappush`?

**Answer:** For a binary heap, `heapify` takes O(n) time, whereas sequential pushes have an O(n log n) upper bound. Both build a valid heap, yet bulk construction has a better bound when all data is already present.

**Question 2.** In a sorted array, binary search finds the insertion slot in O(log n). Does insertion therefore cost O(log n)?

**Answer:** No. Trailing elements must shift, taking O(n) in the worst case. Total insertion cost remains O(n).

**Question 3.** Why can a single hash table insertion take O(n), even though insertion is commonly stated as O(1)?

**Answer:** The table may need to rehash all entries upon expansion or encounter unfavorable collisions. O(1) typically reflects expected/amortized cost under appropriate assumptions.

**Question 4.** A graph has many vertices, very few edges, and frequently adds new edges. Which representation should you consider first?

**Answer:** An adjacency list, since memory is typically O(V + E) and adding edges can be O(1) amortized when duplicate checks are unnecessary. Yet if checking edge existence between pairs is frequent, consider neighbor hash sets or an adjacency matrix.

**Question 5.** When can an option with a slower initial build still be better overall?

**Answer:** When cumulative savings across subsequent updates and queries exceed the extra build time, without violating memory or worst-case latency constraints.

**Question 6.** Can we claim a linked list is always built in O(n)?

**Answer:** Not if a naive algorithm appends at the end by walking from `head` to `tail` every time; total time can reach O(n²). Maintaining a `tail` pointer consistently makes each append O(1), yielding O(n) total.

## Key Takeaways

**A data structure's cost is its lifecycle cost.** Account separately for initial build, updates, queries, rebuilds, and memory. Bulk construction can outperform individual updates—such as O(n) `heapify` vs. the O(n log n) upper bound of sequential pushes. Conversely, maintaining a structure incrementally across edits is often far cheaper than rebuilding from scratch.

Start from the operations the application truly needs, state invariants to preserve, estimate read/write frequencies and size changes, and compare **total cost** under explicitly stated assumptions.
