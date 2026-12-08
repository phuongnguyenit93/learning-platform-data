# Comparing Structures by Decrease-Key, Meld, and Allocation Costs

A priority queue is commonly implemented with a binary heap because `push` and `extract-min` both take `O(log n)` time, while the smallest element always sits at the root. However, not every problem only inserts and extracts elements. A shortest-path algorithm may need to **lower the priority** of an element already inside the queue (*decrease-key*); a distributed processing system may need to **merge two queues** (*meld*); an embedded application may care about allocation count and data contiguity.

When these operations dominate, the heap choice can shift. Array-backed binary heaps offer strong cache locality and low allocation overhead. Indexed heaps support locating elements for `decrease-key`. Multiway heaps reduce height. Binomial heaps, Fibonacci heaps, and pairing heaps support `meld` in different ways, typically using more nodes and pointers.

This lesson belongs to the **Heaps and Priority Queues** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, emphasizing invariants, operations, and time/space complexity to select suitable structures. This lesson focuses on **comparing structures by decrease-key, meld, and allocation costs**, covering operation contracts, heap families, amortized complexity, locality, handle management, and workload-based selection.

After this lesson, you can:

- Distinguish `decrease-key`, `update-priority`, `extract-min`, and `meld`.
- Explain why efficient `decrease-key` requires handles or an ID-to-position map.
- Compare binary heaps, indexed binary heaps, d-ary heaps, binomial heaps, Fibonacci heaps, and pairing heaps.
- Distinguish worst-case bounds from amortized bounds.
- Evaluate trade-offs among comparison count, allocations, memory overhead, and cache locality.
- Explain how to use lazy duplicates when a heap library lacks `decrease-key`.
- Choose the right structure for Dijkstra's algorithm, job scheduling, merging event streams, and update-heavy workloads.

## 1. What Operations Does a Priority Queue Have?

A priority queue stores elements under a shared comparison rule. In a min-priority queue, the element with the smallest key is extracted first; in a max-priority queue, the element with the largest key is extracted first.

A common interface:

| Operation | Meaning |
| --- | --- |
| `insert(x)` / `push(x)` | Add a new element |
| `find-min()` / `peek()` | Inspect the smallest element without removing it |
| `extract-min()` / `pop()` | Retrieve and remove the smallest element |
| `decrease-key(h, k)` | Decrease the key of the element referenced by handle `h` |
| `meld(A, B)` | Merge two queues into one queue containing all elements |
| `delete(h)` | Remove the element referenced by handle |

`decrease-key` and `meld` are not always needed. If an application only calls `push`, `peek`, and `pop`, a simple binary heap is usually enough.

### 1.1. What Is Decrease-Key?

In a min-heap, a smaller key means higher priority. `decrease-key(h, new_key)` replaces an element's current key with a smaller key:

`new_key <= old_key`.

After decreasing the key, the element may need to move upward to restore the heap-order property. In a max-heap, the symmetric operation is *increase-key*.

Example:

```text
Initial min-heap:

              4
            /   \
           8     6
          / \
         12  10

Decrease key of element 12 down to 2:

              4
            /   \
           8     6
          / \
          2  10

Sift 2 up:

              2
            /   \
           4     6
          / \
         8  10
```

The new key does not necessarily rise straight to the root; it travels up until its parent's key is no greater than it or it reaches the root.

### 1.2. Why Must We Know the Element's Position?

With only an array-backed binary heap, we know how to sift up once given the element's index. Yet if we know only a job's ID to lower its priority, we must first find it in the array.

- Without an auxiliary index: finding the ID takes `O(n)`, then sift-up takes `O(log n)`.
- With an `ID -> array_index` map: locating the position takes average `O(1)`, then sift-up takes `O(log n)`.
- With a handle pointing to a node in a pointer-based heap: the node is accessed directly, though pointer links are still needed to repair the heap.

Therefore, the `O(log n)` bound typically cited for `decrease-key` implicitly assumes we **already have a handle or position** for the element.

### 1.3. What Is Meld?

`meld(A, B)` merges two priority queues into one queue containing all elements from both. Example:

```text
A = {2, 8, 11}
B = {1, 5, 9}

meld(A, B) -> {1, 2, 5, 8, 9, 11}
find-min() -> 1
```

The result is a **valid priority queue**; it does not mean the internal array must be sorted ascending. The API must specify whether `A` and `B` are consumed after merging, how existing handles remain valid, and whether both heaps share the same comparator.

Meld is useful when:

- Combining event schedules from two simulators.
- Merging jobs from two workers or data partitions.
- Merging candidate sets in graph algorithms.
- Combining local queues into a larger queue.

## 2. Binary Heap: Default Choice for Many Applications

A binary heap is typically stored in an array in level order. With a 0-based array:

- Parent of index `i>0`: `(i-1)//2`.
- Left child: `2*i+1`.
- Right child: `2*i+2`.

It maintains two invariants:

1. Complete binary tree shape.
2. In a min-heap, parent key is no greater than child keys.

### 2.1. Operation Costs

| Operation | Array-Backed Binary Heap |
| --- | --- |
| `find-min` | `O(1)` |
| `insert` | `O(log n)` with available capacity; amortized `O(log n)` with dynamic array |
| `extract-min` | `O(log n)` |
| `decrease-key` when index is known | `O(log n)` |
| `decrease-key` knowing only ID, no map | `O(n)` to locate + `O(log n)` to repair |
| `meld` | `O(n+m)` if concatenating arrays and re-heapifying |

When the array already has capacity, `insert` performs an append and sift-up. With dynamic arrays, append is amortized `O(1)`; a capacity growth step may copy `O(n)` elements.

### 2.2. Why Isn't Meld Cheap?

Two separate heap arrays cannot simply be concatenated and treated as a heap:

```text
A = [2, 8, 5]      B = [1, 7, 3]

Concatenate arrays:
[2, 8, 5, 1, 7, 3]

The resulting array need not satisfy parent–child relations.
```

A general approach creates an array holding all `n+m` elements and runs bottom-up heapify. Floyd's heapify algorithm runs in `O(n+m)` time, so melding this way is linear in total elements.

When merging two very small heaps, this cost is negligible. When repeatedly merging large heaps, a structure with cheap meld may fit better.

### 2.3. Memory Cost and Locality

Array-backed binary heaps have practical advantages:

- Elements sit contiguously or near-contiguously in memory.
- No need to store two child pointers and one parent pointer per node.
- Parent/child traversal uses index arithmetic.
- Few individual object allocations; strong cache utilization.
- Pre-allocated arrays can avoid resizing during latency-critical paths.

Disadvantages:

- Dynamic arrays occasionally reallocate and copy.
- Meld is not cheap.
- `decrease-key` by ID requires maintaining a position index and updating it on every swap.
- Index-based handles go stale if elements move without updating a map.

## 3. Indexed Binary Heap: Adding Decrease-Key via a Position Map

An **indexed binary heap** is a binary heap paired with a table mapping each element's identifier to its current array index. Example:

```text
items:
index  0          1          2          3
      (A, 2)     (B, 5)     (C, 4)     (D, 9)

position:
A -> 0
B -> 1
C -> 2
D -> 3
```

When swapping two elements, both entries in `position` must be updated. Forgetting to update the map causes future `decrease-key` calls to modify the wrong element.

### 3.1. How It Works

Assume each element has a unique ID:

1. `insert(id, key)`: append `(key,id)` and record `position[id]`.
2. `swap(i,j)`: swap both array elements, then update positions of both IDs.
3. `decrease-key(id,new_key)`: look up `i=position[id]`, lower key, then sift-up from `i`.
4. `extract-min()`: remove root, move last element to root, update map, then sift-down.

Pseudocode:

```text
DECREASE_KEY(id, new_key):
    i = position[id]
    assert new_key <= items[i].key
    items[i].key = new_key
    SIFT_UP(i)

SWAP(i, j):
    swap(items[i], items[j])
    position[items[i].id] = i
    position[items[j].id] = j
```

### 3.2. Complexity and Costs

| Operation | Indexed Binary Heap |
| --- | --- |
| `find-min` | `O(1)` |
| `insert` | `O(log n)` |
| `extract-min` | `O(log n)` |
| `decrease-key` by ID | `O(log n)` |
| `meld` | `O(n+m)` if rebuilding heap and map |
| Auxiliary space | `O(n)` for map |

An indexed heap retains good locality for the element array, while adding map storage and map updates per swap. If IDs are small integers, a position array can be faster and tighter than a hash map. If IDs are sparse or arbitrary, a hash map is more flexible yet adds hashing and allocation overhead.

**When to choose?** When explicit `decrease-key` is needed, the pending element count is reasonably bounded, and the contiguous array benefits of a binary heap are desired.

## 4. D-ary Heap: Increasing Fan-Out to Reduce Height

A binary heap has two children per node. A d-ary heap generalizes this to at most `d` children per node. When `d=2`, we return to a binary heap.

With a 0-based array:

- Parent of index `i>0`: `(i-1)//d`.
- Children of node `i`: `d*i+1` through `d*i+d`, ignoring indices past the end of the array.

Example 4-ary heap:

```text
                    1
          /     /     \     \
         4     2       7     3
       / | \   ...

A node can have up to 4 children.
```

### 4.1. Why Can a D-ary Heap Help Decrease-Key?

Tree height with fan-out `d` is approximately:

`h = O(log_d n)`.

`decrease-key` travels upward along a single path, so:

`decrease-key = O(log_d n)`.

With larger `d`, height shrinks. An element crosses fewer levels to reach the root.

### 4.2. In Return, Extract-Min Does More Comparisons

When deleting the root, we usually move the last element to the root and sift down. At each level, we must find the highest-priority child among up to `d` children to know which to swap with.

Thus:

- `insert`: `O(log_d n)` for sift-up; same amortized bound with dynamic arrays.
- `decrease-key`: `O(log_d n)` when position is known.
- `extract-min`: `O(d log_d n)` worst-case.
- `find-min`: `O(1)`.
- `meld`: typically `O(n+m)` if rebuilding like a binary heap.

### 4.3. Choosing d by Workload

If a workload invokes `decrease-key` heavily compared to `extract-min`, raising `d` can cut upward levels. If `extract-min` dominates, scanning many children at each level can slow extractions down.

Examples:

| Workload | Experimentation Direction |
| --- | --- |
| Heavy decrease-key, rare extract-min | Try d-ary heap with `d` greater than 2 |
| Heavy extract-min, rare updates | Binary heap may win due to fewer child comparisons |
| Expensive elements and comparators | Count comparisons, not just levels |
| Cache is the main bottleneck | Array-backed d-ary retains good locality; tune `d` via benchmarks |

No single `d` is optimal for all programs. Measure operation ratios, comparator cost, element size, and cache behavior on real workloads.

## 5. Binomial Heap: Melding by Merging Trees

A binomial heap is a collection of binomial trees. Each tree's structure is defined recursively:

- Tree `B0` has one node.
- Tree `Bk` is built by linking two `B(k-1)` trees, making one tree's root a child of the other's root.
- Tree `Bk` has `2^k` nodes and root degree `k`.

A binomial heap has at most one tree of each degree. Trees are sorted by increasing degree in a root list. In a min-heap, each tree's root key is no greater than its children's keys.

### 5.1. Meld Mirrors Binary Addition

Merging two binomial heaps mirrors adding two binary numbers:

- Two trees of equal degree link into a tree of one degree higher.
- The root with the smaller key becomes the new root.
- Linked trees create a "carry" into the next degree.

Example linking two `B2` trees into one `B3` tree:

```text
       root A                 smaller root
       B2          +          B2
          \                    \
        link two equal-degree roots -> B3

The root with the smaller key becomes parent.
```

Because a heap has `O(log n)` distinct degrees, `meld` takes at most `O(log n)` list-processing steps.

### 5.2. Complexity

| Operation | Binomial Heap |
| --- | --- |
| `find-min` | `O(log n)` if scanning root list; `O(1)` if caching min pointer |
| `insert` | `O(log n)` worst-case via meld with a single-node heap |
| `meld` | `O(log n)` worst-case |
| `extract-min` | `O(log n)` worst-case |
| `decrease-key` | `O(log n)` worst-case with node handle |

Some implementations cache a min pointer to make `find-min` `O(1)`; in return, operations modifying the root list must update that pointer.

### 5.3. Trade-Offs

Binomial heaps support meld far more efficiently than binary heap rebuilds. However, each node is typically an object with parent/child/sibling pointers; linking updates links and manages ownership. Non-contiguous memory can reduce cache locality and increase allocation overhead.

**When to choose?** When `meld` is an important operation, relatively straightforward logarithmic worst-case bounds are desired, and pointer-based nodes are acceptable.

## 6. Fibonacci Heap: Very Cheap Amortized Decrease-Key and Meld

A Fibonacci heap is a forest-based heap family with flexible structure. Trees are joined in a doubly linked root list; each node stores a parent pointer, child list, degree, and mark flag. Unlike binomial heaps, Fibonacci heaps defer much of their structural work until `extract-min`.

### 6.1. Core Ideas

- `insert`: create a singleton node and splice it into the root list.
- `meld`: concatenate two root lists and update the min pointer.
- `decrease-key`: lower the key; if parent order breaks, cut the node to the root list and perform cascading cuts if needed.
- `extract-min`: remove the minimum root, promote its children to the root list, then link trees of matching degree (*consolidation*).

Because `insert` and `meld` defer tree merging, both operations are very cheap amortized.

### 6.2. Standard Amortized Bounds

| Operation | Fibonacci Heap |
| --- | --- |
| `find-min` | `O(1)` worst-case if keeping min pointer |
| `insert` | `O(1)` amortized |
| `meld` | `O(1)` amortized |
| `decrease-key` | `O(1)` amortized |
| `extract-min` | `O(log n)` amortized |

**Amortized** does not mean every call takes constant time. A single call can be expensive; amortized analysis proves that total cost across a sequence of operations is bounded relative to the operation count.

During a single `decrease-key`, cascading cuts may cut many nodes; `extract-min` may merge many trees. Amortized bounds measure cost over the full sequence using a potential function tracking accumulated work.

### 6.3. Why Do Fibonacci Heaps Benefit Some Graph Algorithms?

If an algorithm calls `decrease-key` vastly more often than `extract-min`, the `O(1)` amortized bound for `decrease-key` can lower total asymptotic operations. Dijkstra's algorithm is the textbook example:

- With indexed binary heap: `O((V+E) log V)`.
- With Fibonacci heap: `O(E + V log V)` amortized.

`V` is vertex count, `E` is edge count. This improvement matters in theoretical analysis, especially on dense graphs.

### 6.4. Practical Costs

Fibonacci heaps are more complex than binary heaps:

- Many pointers and metadata fields per node.
- Frequent link/cut pointer manipulations.
- Per-node allocations or pool allocators.
- Generally worse locality than contiguous arrays.
- Harder to implement, test, and maintain.

Thus, strong amortized bounds do not automatically make Fibonacci heaps faster in real applications. Measure allocation overhead, cache misses, comparator cost, and the `decrease-key`/`extract-min` ratio.

## 7. Pairing Heap: Simpler Pointer-Based Structure

A pairing heap is a multiway tree heap typically needing only a parent pointer and a child list. `meld` joins two heaps by comparing their roots and making the larger root a child of the smaller root.

### 7.1. Operation Ideas

- `find-min`: read the root.
- `insert`: meld the current heap with a single node.
- `meld`: compare two roots and attach one as a child of the smaller root.
- `delete-min`: remove the root, then combine its subtrees in passes (*pairing passes*).
- `decrease-key`: cut the node from its parent if needed, then meld it back with the root.

### 7.2. Bounds and Caveats

| Operation | Pairing Heap |
| --- | --- |
| `find-min` | `O(1)` |
| `insert` | `O(1)` amortized |
| `meld` | `O(1)` amortized |
| `delete-min` | `O(log n)` amortized in standard analysis |
| `decrease-key` | Analysis depends on variant and model; do not assume the same `O(1)` amortized guarantee as Fibonacci heaps |

Pairing heaps are often attractive because their code is shorter than Fibonacci heaps and they tend to perform well empirically. However, theoretical bounds for `decrease-key` are subtle and variant-dependent. If performance guarantees require proven `decrease-key` bounds, verify the exact variant and theorem behind the library.

### 7.3. Trade-Offs

Pairing heaps offer natural melding and relatively simple pointer operations, yet still pay for node allocation, child-list management, and locality overhead. They are worth benchmarking when frequent melding is needed and Fibonacci heaps are overly complex.

## 8. Summary Comparison Table

The table below gives standard bounds for the structures discussed. `n` and `m` are element counts of two input heaps; bounds marked **amortized** are amortized bounds. `decrease-key` bounds assume a valid handle to the element; array-backed heaps require knowing the index or maintaining an index map.

| Structure | Find-min | Insert | Extract-min | Decrease-key | Meld |
| --- | --- | --- | --- | --- | --- |
| Binary heap | `O(1)` | `O(log n)` amortized | `O(log n)` | `O(log n)` with index | `O(n+m)` rebuild |
| Indexed binary heap | `O(1)` | `O(log n)` amortized | `O(log n)` | `O(log n)` by ID | `O(n+m)` rebuild |
| D-ary heap | `O(1)` | `O(log_d n)` amortized | `O(d log_d n)` | `O(log_d n)` with index | `O(n+m)` rebuild |
| Binomial heap | `O(log n)` or `O(1)` with min pointer | `O(log n)` worst-case | `O(log n)` | `O(log n)` | `O(log(n+m))` |
| Fibonacci heap | `O(1)` | `O(1)` amortized | `O(log n)` amortized | `O(1)` amortized | `O(1)` amortized |
| Pairing heap | `O(1)` | `O(1)` amortized | `O(log n)` amortized | Variant/analysis dependent | `O(1)` amortized |

Bounds in this table count structural operations, excluding custom comparator cost, memory allocation, locking, or out-of-core data access.

### 8.1. Memory and Locality Comparison Table

| Structure | Common Representation | Allocation | Cache Locality | Implementation Complexity |
| --- | --- | --- | --- | --- |
| Binary heap | Contiguous array | Few objects; may resize | Good | Low |
| Indexed binary heap | Array + position map | Array and map | Good in array; map varies | Medium |
| D-ary heap | Contiguous array | Few objects; may resize | Good | Low–medium |
| Binomial heap | Linked forest of trees | Typically one node per item | Lower than array | Medium–high |
| Fibonacci heap | Root list and multi-child trees | Many nodes/pointers/metadata | Usually low | High |
| Pairing heap | Pointer-based multiway tree | Typically one node per item | Usually low | Medium |

Never compare structures solely on a single Big-O column. In real systems, allocation overhead, metadata bytes, cache misses, and handle management can outweigh differences in comparison counts.

## 9. Allocation Costs and Ownership During Meld

Fast melding relies on **linking existing structures** rather than copying every element. In return, the system must manage memory ownership.

### 9.1. Contiguous Arrays

Binary heaps and d-ary heaps typically use dynamic arrays:

- A single buffer holds the elements.
- Appends are amortized `O(1)`.
- When capacity fills, a new buffer is allocated and elements are copied.
- General melding of two heaps needs an `(n+m)`-element buffer followed by heapify.

If peak element count is known ahead of time, reserving/pre-allocating avoids resizes during critical intervals. This helps latency-sensitive systems.

### 9.2. Individually Allocated Nodes

Binomial, Fibonacci, and pairing heaps typically use linked nodes:

- Each insertion may allocate a new node.
- Each node carries pointers and metadata.
- Meld can simply splice a few links, avoiding moving all elements.
- Nodes scattered across the heap can raise cache misses and garbage-collector pressure.

A **pool allocator** or arena can reduce per-node allocation cost and improve locality. However, pool lifetimes must align: when melding two heaps, both sides' allocators must be compatible or ownership transfer must be supported.

### 9.3. Meld Contracts Must Be Explicit

Before adopting a `meld` API, clarify:

1. Must both heaps use the exact same comparator or merely compatible orderings?
2. Is the source heap emptied after melding?
3. Do existing handles remain valid and point to the right elements after merging?
4. Can heaps backed by different allocators be melded?
5. Who owns and frees nodes after merging?
6. Is melding a heap with itself permitted?

Without clear rules on these points, melding can cause double-frees, dangling handles, or comparing elements under two conflicting rules.

## 10. Decrease-Key: Handles, Index Maps, or Lazy Duplicates?

Three strategies are common.

### 10.1. Handle or Index Map

Keep a stable reference to an element inside the heap. When its key changes:

- Locate position in `O(1)` (average for maps, or direct access via handle).
- Sift-up in `O(log n)` in a binary heap.
- Update the handle/map after every swap.

The advantage is retaining one record per element so queue size stays close to active element count.

### 10.2. Lazy Duplicates

When a library lacks `decrease-key`, do not modify old entries. Whenever a better key is found, push a new entry into the heap. On pop, skip stale entries that no longer match the best known state.

Pseudocode:

```text
best[v] = infinity for every vertex v
best[source] = 0
push((0, source))

while heap not empty:
    (distance, u) = pop()

    if distance > best[u]:
        continue  # stale entry

    for each edge (u, v, weight):
        candidate = distance + weight
        if candidate < best[v]:
            best[v] = candidate
            push((candidate, v))
```

Advantages:

- Works with binary heaps or libraries offering only `push`/`pop`.
- Needs no handles or index maps.
- Simple code, easy to verify.

Trade-offs:

- Can hold multiple entries for the same vertex.
- Heap can grow to `O(E)` entries in Dijkstra.
- Must filter stale entries before expanding a vertex.

### 10.3. Choosing Between Strategies in Dijkstra

For graphs with non-negative weights:

| Implementation | Common Analysis Time | Queue Space |
| --- | --- | --- |
| Indexed binary heap | `O((V+E) log V)` | `O(V)` |
| Binary heap + lazy duplicates | `O(V + E log(E+1))` | Up to `O(E)` |
| Fibonacci heap with decrease-key | `O(E + V log V)` amortized | `O(V)` active items |

In simple graphs, `E` can exceed `V`; thus `log E` and `log V` are of the same order in many cases, though entry counts and memory footprints still differ. Lazy duplicates are usually easier to implement; indexed heaps bound active entries better; Fibonacci heaps have strong asymptotic bounds yet are complex and can be slower in practice.

## 11. Choosing a Structure by Workload

No heap wins across every operation. Count your application's actual operation mix:

- `I`: number of inserts.
- `D`: number of decrease-keys.
- `X`: number of extract-mins.
- `M`: number of melds.

Then identify which operations dominate runtime and which constraints matter most: worst-case latency, throughput, memory, locality, or allocation cost.

### 11.1. Selection Matrix

| Dominant Requirement | Structure to Try First | Reason |
| --- | --- | --- |
| Only insert and extract-min | Binary heap | Simple, good locality, `O(log n)` bounds |
| Frequent decrease-key, want contiguous array | Indexed binary heap | ID lookup then sift-up in `O(log n)` |
| Far more decrease-key than extract-min | D-ary heap | Shallower tree, trading extra child scans on extract-min |
| Frequent meld, want logarithmic worst-case bounds | Binomial heap | Degree-based forest merge in `O(log n)` |
| Very frequent meld and decrease-key; prioritize amortized bounds | Fibonacci heap | `O(1)` amortized for meld and decrease-key |
| Want pointer heap with simple meld, prioritize empirical speed | Pairing heap | Cheap meld/insert, often strong real-world speed |
| Library lacks decrease-key | Binary heap + lazy duplicates | No handles needed; skip stale entries |
| Predictable latency, avoid hot-path allocations | Pre-allocated binary/d-ary heap | Contiguous array and controlled capacity |

### 11.2. Example: Single-Process Job Schedule

A simple scheduler continuously adds jobs and pops the job with the earliest deadline. If queued jobs never change deadlines and sub-queues are not merged, a binary heap fits well:

- `insert`: `O(log n)`.
- `peek`: `O(1)`.
- `extract-min`: `O(log n)`.
- Array layout is easy to pre-allocate and cache-friendly.

If deadlines change often, add IDs and an index map to support updates. If deadline changes simply emit a new job version, lazy duplicates can be simpler.

### 11.3. Example: Merging Event Queues

Suppose each worker simulates one region of a system with its own event queue. A coordinator occasionally merges two queues for joint processing.

- If merges are rare, binary heap + linear rebuild can suffice.
- If merges are frequent, binomial/pairing/Fibonacci heaps are worth considering.
- If data resides in separate arenas, factor in ownership transfer or compatible allocators.

An `O(1)` meld on paper does not make the whole system merge `O(1)` if auxiliary data, ID maps, synchronization locks, or allocator regions must also be migrated.

## 12. Measure Performance Before Switching Structures

Before replacing a binary heap with a more complex structure, benchmark on the real workload.

Measure:

- Total time and throughput of the operation sequence.
- Latency percentiles (p50, p95, p99), not just averages.
- Number of comparator invocations.
- Node allocations and deallocations.
- Peak heap size and stale-entry count.
- Cache misses if profiling tools support it.
- Actual memory per element, including pointers and maps.

### 12.1. Creating Representative Workloads

Include at least these scenarios:

1. Many inserts followed by many extract-mins.
2. Interleaved inserts and extract-mins.
3. Many decrease-keys on random elements.
4. Decrease-keys concentrated on a small hot subset.
5. Melding similarly sized heaps.
6. Melding one large heap with many small heaps.
7. Duplicate keys or expensive comparators.

Do not benchmark solely on ascending inputs. Input order impacts sift-up distance, tree shape, and cache behavior.

### 12.2. Distinguish Throughput from Latency

A structure with amortized `O(1)` insert can occasionally perform an expensive tree consolidation or array resize. In batch processing, total throughput may be great. When individual requests have strict latency deadlines, a long pause can be unacceptable.

Amortized bounds are therefore valuable for total work analysis, yet cannot replace per-operation latency measurements.

## 13. Common Mistakes

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Choosing a heap from one Big-O cell | Ignores allocation, cache, and workload mix | Count operation ratios and benchmark |
| Calling decrease-key without handle/index | Must search `O(n)` or mutates wrong item | Use ID map, handle, or lazy duplicates |
| Forgetting to update index map after swap | Decrease-key targets wrong slot | Update map inside the swap helper |
| Melding two heap arrays by concatenation | Result can violate heap-order | Rebuild/heapify or use a meldable heap |
| Treating amortized `O(1)` as worst-case `O(1)` | Underestimates tail latency of costly steps | State bound type clearly and measure p99 |
| Assuming Fibonacci heaps always beat binary heaps | Overlooks pointers, allocations, and cache misses | Compare on actual workloads |
| Failing to ignore stale entries in lazy duplicates | Re-processes outdated state, repeating work | Check against best/current distance before expanding |
| Melding two heaps with differing comparators | Result priority order becomes inconsistent | Require compatible comparators |
| Melding without transferring ownership | Risk of double-free or leaked nodes | Define clearly whether source heap is consumed |
| Raising fan-out `d` without measuring extract-min | Every level scans more children | Measure both decrease-key and extract-min |
| Measuring only average time | Misses latency spikes | Measure p95/p99 and relevant worst cases |

## 14. Practice Exercises

**Exercise 1 — Decrease-key.** Why must an array-backed binary heap know an element's index before performing `decrease-key`? If only the ID is known without a map, what is the cost?

**Exercise 2 — Meld.** Why can't two binary heap arrays simply be concatenated and treated as a valid heap? What general method can merge them?

**Exercise 3 — D-ary heap.** When increasing maximum children from 2 to `d`, how does height change? Why must `extract-min` compare more children?

**Exercise 4 — Binomial heap.** Why can `meld` execute in `O(log n)`? How does it relate to binary addition?

**Exercise 5 — Fibonacci heap.** State the amortized bounds for `insert`, `meld`, `decrease-key`, and `extract-min`. Why shouldn't amortized `O(1)` be read as every single call taking constant time?

**Exercise 6 — Pairing heap.** Why must we be cautious before claiming `decrease-key` in a pairing heap is `O(1)` amortized?

**Exercise 7 — Dijkstra.** When a library only provides push/pop, describe lazy duplicates. Why must an entry popped from the heap be skipped if it is outdated?

**Exercise 8 — Memory.** Compare cache locality and allocation costs between an array-backed binary heap and a pointer-linked Fibonacci heap.

**Exercise 9 — Choosing a structure.** A program runs heavy `decrease-key`, rare `extract-min`, needs no `meld`, and wants array storage. Which structures would you benchmark first, and why?

**Exercise 10 — Meld contract.** Name four questions to settle regarding comparators, ownership, handles, and allocators before melding two heaps.

<details>
<summary>Answer Hints</summary>

1. Sift-up must start at the current slot. Without a map/handle, scanning the array for the ID takes `O(n)`, followed by `O(log n)` sift-up.
2. Each heap enforces parent–child order only within its own array. Concatenation can place a small key as a child of a larger parent. Concatenate both arrays and run bottom-up heapify in `O(n+m)`.
3. Height shrinks from roughly `log2(n)` to `log_d(n)`. During sift-down, each level must find the best child among up to `d` children, costing `O(d log_d n)`.
4. A heap has at most one tree per degree; merging two trees of equal degree links them and creates a carry to the next degree, just like adding binary bits. There are `O(log n)` degrees.
5. `insert`, `meld`, `decrease-key` are `O(1)` amortized; `extract-min` is `O(log n)` amortized; `find-min` is `O(1)` if keeping a pointer. One call can execute many cuts or merges, yet total sequence cost is bounded by potential analysis.
6. `decrease-key` bounds depend on variant and analysis; pairing heaps should not automatically be assumed to carry the same `O(1)` amortized guarantee as Fibonacci heaps.
7. Each time a distance improves, push a new `(distance, vertex)` pair. On pop, if `distance` does not match the current best distance, the entry is stale and must be skipped.
8. Binary heaps use contiguous memory, minimal metadata, and strong locality. Fibonacci heaps use many pointers and individually allocated nodes, offering good amortized meld/decrease-key at the cost of metadata and likely cache misses.
9. Benchmark an indexed binary heap and d-ary heaps across several `d` values; they support decrease-key via a position map while keeping array storage. Compare under the actual decrease-key/extract-min ratio.
10. Are both heaps' comparators compatible; is the source heap consumed; do old handles stay valid; are allocators compatible and who frees nodes after melding.

</details>

## 15. Key Takeaways

**Choose a heap based on the operations your application genuinely needs.** An array-backed binary heap is a strong default for insert/extract-min thanks to simplicity, locality, and low allocation cost. An indexed binary heap adds a position map for `decrease-key` by ID; a d-ary heap lowers height when `decrease-key` is frequent while making `extract-min` scan more children.

Binomial heaps support `meld` in `O(log n)` worst-case. Fibonacci heaps offer `O(1)` amortized `insert`, `meld`, and `decrease-key` with `O(log n)` amortized `extract-min`, yet use many pointers and are harder to implement. Pairing heaps have cheap meld/insert and often deserve benchmarking, though `decrease-key` bounds vary by variant. When libraries lack `decrease-key`, lazy duplicates are a practical workaround at the cost of retaining stale entries in the queue.

Finally, Big-O does not tell the whole story of allocations, resizes, cache locality, ownership, and tail latency. Measure operation ratios, peak memory, and latency percentiles on representative workloads before replacing a structure that already works well.
