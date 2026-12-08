# Static vs. Dynamic, Dense vs. Sparse, Ordered vs. Unordered Data

There is no single best data structure for every problem. The right choice depends on **how data changes**, **the density of existing elements**, **the operations required**, and **whether order must be maintained**. Static data can be optimized for reads and queries; dynamic data must support frequent updates. Dense data generally suits contiguous arrays; sparse data needs to avoid allocating space for absent positions. Ordered data supports min/max, predecessor, and range queries; data that does not maintain order can optimize for membership or key access.

This lesson belongs to the **Selection and Design** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations in data structures across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while teaching invariants, operations, and time/memory complexity to select appropriate structures. This lesson provides a decision framework along three axes: static/dynamic, dense/sparse, and ordered/unordered. We will distinguish these axes from random access and probabilistically random data, compare common structures, and apply them to practical scenarios.

## 1. Start from the Workload, Not the Structure Name

Before choosing an array, linked list, hash table, or tree, describe the workload: how frequently the program reads, searches, inserts, deletes, updates, and traverses data.

A structure should be evaluated on at least five questions:

1. Does the data change after initialization?
2. How many positions contain elements compared to the entire possible domain?
3. Does key order need to be maintained?
4. Which operations are frequent and which occur only rarely?
5. What are the RAM, latency, throughput, and consistency constraints?

For example, a product list might be loaded once and queried thousands of times. A job queue, by contrast, continuously receives and pops elements. Both store records, yet the two workloads require different structures.

## 2. Static Data and Dynamic Data

**Static data** is data whose element set or contents change little during the query-serving phase. Indexes can be built or sorted up front to optimize reads.

**Dynamic data** is data that is frequently inserted, deleted, or updated. The structure must preserve correctness after each change and keep update costs within acceptable limits.

| Characteristic | Static | Dynamic |
| --- | --- | --- |
| Data changes | Rare or batched | Frequent |
| Initial build | Can invest effort to optimize queries | Must support continuous updates |
| Queries | Usually dominate the workload | Interleaved with updates |
| Examples | Configuration lookup table, daily catalog | Shopping cart, sessions, task queue |
| Commonly considered structures | Sorted array, static index, CSR/CSC | Dynamic array, hash map, balanced tree, linked structure |

“Static” does not necessarily mean data never changes. It can mean data is built in batches and then read-only for a period. A system can periodically generate a new static snapshot from a dynamic data source.

## 3. Static Structures: Optimized for Reads and Queries

When data does not change, we can pay costs during the build phase to reduce query cost:

- Sort keys once and use binary search.
- Create secondary indexes or lookup tables.
- Compress ordered data to save memory.
- Precompute results or prefix aggregates if the workload requires them.
- Use contiguous arrays to leverage cache locality.

For example, a set of country codes loaded at startup and unchanged throughout the day can be stored as a sorted array. Search is O(log n) and ordered traversal is simple.

Conversely, if an element must be inserted into the middle of the array, trailing elements may have to shift O(n). Thus static structures fit when rebuild or batch-update costs are acceptable.

## 4. Dynamic Structures: Optimized for Updates

Dynamic structures are designed to insert, delete, or update without rebuilding the entire dataset.

Several options:
- Dynamic array: append O(1) amortized; middle insert/delete O(n).
- Linked list: insert/delete O(1) once node or position is held; finding the node is still O(n).
- Hash table: lookup/insert/delete O(1) expected, does not preserve key order.
- Balanced BST: search/insert/delete O(log n), maintains order.
- Heap: insert and extract priority element O(log n), peek highest-priority element O(1).

Do not look only at the complexity of one operation. For instance, a linked list has O(1) insertion once the node is held, yet if every insertion must locate the position by key, total cost remains O(n).

## 5. Static/Dynamic Is a Workload Property, Not a Data Type Name

An array can be used for static or dynamic data. A fixed-size array can hold data updated in place; a dynamic array can grow capacity on append. Conversely, a balanced tree can be built once and only queried afterward, even though the structure itself supports dynamic updates.

Distinguish among:
- **Static workload:** dataset does not change or changes very rarely.
- **Dynamic workload:** dataset changes frequently.
- **Static array:** container with fixed size or no automatic expansion.
- **Dynamic array:** container capable of changing capacity.

Do not infer workload solely from the container name. Examine actual update frequency and rebuild cost.

## 6. Dense Data and Sparse Data

Suppose there is a domain of U possible positions, yet only N positions currently contain elements.

- **Dense:** N is close to U; most positions hold data.
- **Sparse:** N is much smaller than U; most positions are empty.

Density can be expressed as:

\[
density=\frac{N}{U}.
\]

If density is close to 1, a contiguous array usually makes sense. If density is very small and U is large, allocating all U slots can be wasteful; a hash map, sparse set, or list of index–value pairs may fit better.

The threshold between “dense” and “sparse” is not fixed. It depends on the size of each value, index size, container overhead, cache, and required operations.

## 7. Dense Representation: Contiguous Arrays

A dense array stores every position in a contiguous memory block. Given index i, the element's address is computed directly from the base address and offset, making indexed access O(1).

Advantages:
- O(1) indexed access.
- Good locality for sequential traversal.
- Minimal per-element metadata.
- Fits vectors, dense matrices, and small tables with nearly full domains.

Disadvantages:
- Requires allocating across the entire domain size.
- If the domain is large while few elements are used, memory is wasted.
- Middle inserts/deletes require shifting elements.
- Expanding a dynamic array may require allocating a new region and copying.

For an m × n matrix, dense storage needs O(mn) cells even if most values are 0.

## 8. Sparse Representation: Storing Only Existing Elements

Sparse representation stores only the N actual elements along with metadata identifying their positions. Common forms include:

- Hash map: maps keys or coordinates to values.
- List of `(index, value)` pairs: compact when only traversal is needed.
- Sparse set: uses a dense array and sparse index for a bounded key domain.
- COO/CSR/CSC: stores sparse matrices by coordinates, rows, or columns.
- Adjacency list: stores edges actually present in a graph.

For example, consider an ID domain from 0 to one billion with only a few thousand active IDs. An array of one billion elements is unreasonable; a hash map or list of active IDs fits better.

Sparse representations typically reduce memory proportional to present elements, while adding index, pointer, or hash metadata overhead. If data becomes nearly dense, a sparse representation can cost more than an array.

## 9. Dense or Sparse in Graphs?

A graph has V vertices and E edges. Two basic representations:

**Adjacency matrix** uses a V × V matrix:
- Memory O(V²).
- Check edge (u,v) in O(1).
- Traverse neighbors of u in O(V).

**Adjacency list** stores each vertex's list of neighbors:
- Memory O(V+E) for undirected graphs (each edge typically appears twice across lists).
- Traverse neighbors of u in O(degree(u)).
- Checking an edge can take O(degree(u)) without a secondary index.

| Characteristic | Adjacency Matrix | Adjacency List |
| --- | --- | --- |
| Dense graph | Usually suitable | Can still be used |
| Sparse graph | Wastes O(V²) | Usually suitable |
| Edge check | O(1) | O(degree(u)) typical |
| Neighbor traversal | O(V) | O(degree(u)) |
| Memory | O(V²) | O(V+E) |

For directed graphs, each edge is stored in the source vertex's list; for undirected graphs, both directions must be stored when using a standard adjacency list.

## 10. Ordered and Unordered

**Ordered** data is stored or queried according to a defined ordering relation, typically ascending key order. **Unordered** data makes no guarantee about key traversal order.

The term “unordered” (referred to casually in Vietnamese as “ngẫu nhiên” in the lesson title) should be understood as data not maintained in key order. It is neither synonymous with random access nor does it mean keys follow a random probability distribution.

Ordered structures are useful when needing:
- Min/max.
- Predecessor/successor.
- Range queries.
- Ordered traversal.
- Top-k by key or timestamp.

Unordered structures are useful when:
- Membership or key lookup is primary.
- Ordered traversal is not needed.
- Optimizing expected lookup or append is desired.

## 11. Hash Table vs. Balanced BST: Unordered vs. Ordered

A hash table uses a hash function to map keys to buckets. It typically supports O(1) expected lookup, insert, and delete, without maintaining key order. Worst case can be O(n) under poor hash distribution or unfavorable collisions.

Balanced BSTs such as AVL or Red-Black Trees maintain order among keys:
- Search, insert, delete O(log n).
- Min/max O(log n), or O(1) if extremum pointers are maintained.
- Range query O(log n + r), where r is the number of results.

| Need | Hash Table | Balanced BST |
| --- | --- | --- |
| Lookup by key | O(1) expected | O(log n) |
| Insert/delete | O(1) expected | O(log n) |
| Ascending traversal | Not guaranteed | Yes |
| Predecessor/successor | Not natural | O(log n) |
| Range query | Requires scan or secondary index | O(log n + r) |
| Worst-case lookup | Can be O(n) | O(log n) if tree stays balanced |

If you only need to map IDs to records, a hash table usually fits. If you need to query all keys within a range, a balanced BST or sorted index is more appropriate.

## 12. Sorted Arrays: A Good Choice for Ordered Static Data

A sorted array keeps keys in ascending order. Binary search finds a key in O(log n), min/max sit at both ends in O(1), and a range query can locate both bounds and iterate over r results in O(log n + r).

The drawback is that middle insertions/deletions require shifting O(n) elements. Thus it fits when:
- Data is mostly read.
- Updates can be grouped into batches.
- Fast sequential scans or range scans are needed.
- Contiguous memory and cache locality are beneficial.

~~~python
from bisect import bisect_left


class StaticSortedIndex:
    def __init__(self, pairs):
        # Each pair is (key, value); keys must be unique.
        ordered = sorted(pairs, key=lambda pair: pair[0])
        keys = [key for key, _ in ordered]
        if len(keys) != len(set(keys)):
            raise ValueError("Key must be unique")

        self.keys = tuple(keys)
        self.values = tuple(value for _, value in ordered)

    def get(self, key, default=None):
        index = bisect_left(self.keys, key)
        if index == len(self.keys) or self.keys[index] != key:
            return default
        return self.values[index]

    def range_items(self, low, high):
        start = bisect_left(self.keys, low)
        end = bisect_left(self.keys, high)
        return list(zip(self.keys[start:end], self.values[start:end]))


catalog = StaticSortedIndex([
    ("A12", "Keyboard"),
    ("B04", "Mouse"),
    ("C20", "Monitor"),
])
assert catalog.get("B04") == "Mouse"
assert catalog.get("Z99") is None
~~~

This example freezes data after construction. If frequent updates are required, a new index must be created or a structure supporting more efficient mutation should be used.

## 13. Dynamic Arrays and Linked Lists: Updating by Position

A dynamic array stores elements contiguously and reserves capacity larger than current size. Append is typically O(1) amortized; when capacity runs out, allocating and copying costs O(n). Indexed access is O(1), while middle inserts/deletes cost O(n).

A linked list stores individual nodes with next (and possibly prev) links:
- O(1) insert/delete if the node or link position is already held.
- O(n) to locate an element by index or key.
- Memory incurs pointer and allocation overhead.
- Locality is typically worse than arrays due to scattered nodes.

| Operation | Dynamic Array | Linked List |
| --- | --- | --- |
| Access index i | O(1) | O(n) |
| Append to end | O(1) amortized | O(1) if tail pointer is kept |
| Insert/delete at front | O(n) for standard array | O(1) |
| Insert/delete after known node | O(n) due to shifting | O(1) |
| Sequential traversal | Good cache locality | Follows pointers |
| Extra memory | Unused capacity | Pointer/node overhead |

Choose based on update position and access patterns, not merely whether “inserts/deletes exist.”

## 14. Heap: Priority-Ordered, Not Totally Sorted

A heap is the choice when needing to extract the highest-priority element, such as the task with the earliest deadline or the item with the smallest priority key.

With a binary min-heap:
- Peek min at root: O(1).
- Insert: O(log n).
- Extract-min: O(log n).
- Build heap from n elements: O(n).
- Search an arbitrary key: O(n) without a secondary index.

A heap maintains a parent–child relation, not a total order across all elements. Hence a heap cannot replace a balanced BST if range queries or predecessor/successor lookups are needed.

A heap suits dynamic priority queues; if you only need to repeatedly take minimums from static sorted data, a sorted array can be simpler.

## 15. Three-Axis Decision Table

| Workload | Density | Order Needed? | Structures to Consider |
| --- | --- | --- | --- |
| Static, read-heavy | Dense | No | Array or pre-built hash index |
| Static, read-heavy | Dense | Yes | Sorted array |
| Static, read-heavy | Sparse | Yes | Sorted list of entries, sparse index, CSR/CSC |
| Static, read-heavy | Sparse | No | Hash map or compact key-value array |
| Dynamic, tail updates | Dense | No | Dynamic array |
| Dynamic, insert/delete at known node | Any | No | Linked list or intrusive list |
| Dynamic, key lookup | Sparse | No | Hash table |
| Dynamic, range query | Any | Yes | Balanced BST or ordered index |
| Dynamic, repeated priority extraction | Any | By priority | Heap/priority queue |
| Large graph with few edges | Sparse | No | Adjacency list |
| Small graph with many edges | Dense | No | Adjacency matrix |

The table is only a starting point. Data size, key distribution, read/write ratios, caching, concurrency, and specific APIs can shift the choice.

## 16. Complexity Alone Is Not Enough: Locality, Allocation, and Overhead

Two structures with the same Big-O can have vastly different real-world performance.

Arrays typically have good locality because elements lie contiguously. The CPU cache can prefetch subsequent elements during sequential traversal. A linked list may have to follow pointers to scattered nodes, causing cache misses.

A hash table has O(1) expected lookup, yet one must factor in:
- Load factor and number of resizes.
- Hash computation.
- Collision handling.
- Bucket metadata and unused capacity.
- Cache misses when accessing buckets.

Trees have O(log n), but each step may involve pointer traversal and branching. A sorted array has O(log n) binary search, yet its locality and footprint can perform better on cache-sized datasets.

Measure latency, throughput, memory footprint, and update costs; Big-O is a tool for elimination and guidance, not a benchmark.

## 17. Workload Shifts and Structure Transitions

A system may start static and become dynamic, or sparse data may gradually grow dense. You do not necessarily have to keep a single format for the entire lifecycle.

For example:
- Load data into COO, then convert to CSR to run many A×x operations.
- Build a sorted array from a batch, then replace with a balanced tree when frequent updates are needed.
- Use a hash map for sparse data; if the domain is small and density rises high, consider switching to an array/bitset.
- Keep a heap for job scheduling, while using a secondary map to find tasks by ID.

Transitioning incurs build cost and requires a consistent cutover point. If the system continues serving queries during conversion, snapshots, copy-on-write, or a mechanism to publish the new version after building may be required.

## 18. Example: Choosing Structures for Three Problems

**Batch-Loaded Product Code Lookup Table**
- Data is loaded nightly and mostly read during the day.
- Needs lookup by code and ordered traversal.
- Sorted array fits if range scans matter; hash map fits if only exact lookups are needed.

**Changing Shopping Cart**
- Users continuously add/remove products.
- Needs quantity lookup by product ID.
- Hash map fits key-based lookup/update; if display order is needed, an ID list can also be kept or items sorted at render time.

**Relationship Graph with Millions of Vertices but Few Edges**
- Large vertex domain, small edge count per vertex.
- Adjacency list saves memory and traverses neighbors proportional to degree.
- Adjacency matrix fits only if the graph is sufficiently dense or O(1) edge checks are needed on a small domain.

Each problem can combine multiple structures simultaneously. A primary structure stores data while secondary structures serve as indexes for frequent operations.

## 19. Common Selection Mistakes

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Equating static workload with static array | Misses using trees/hashes for read-only data | Distinguish workload from container |
| Allocating an array for the entire domain on sparse data | Wastes memory | Compute N/U and metadata |
| Using a sparse structure for nearly dense data | High pointer/index overhead | Estimate memory crossover |
| Using a hash table when range queries are needed | Requires scanning or extra sorting | Choose an ordered index |
| Using a linked list just because inserts/deletes exist | Finding position is still O(n), poor locality | Check whether update position is known beforehand |
| Using a heap to find predecessors | Heap does not maintain total order | Use balanced BST or sorted index |
| Looking only at Big-O | Ignores cache, allocations, and resizes | Benchmark representative workloads |
| Ignoring conversion cost | Rebuilds cause latency or memory spikes | Plan batching/snapshots |
| Interpreting “unordered” as random access | Wrong selection criteria | Distinguish unordered, random distribution, and random access |

## 20. Design Process and Self-Check Questions

### Selection Process

1. **Describe the workload:** list lookup, scan, insert, delete, update, range, and priority operations.
2. **Assess dynamism:** does data change per operation, in batches, or stay mostly immutable?
3. **Measure density:** determine domain U, element count N, and ratio N/U.
4. **Identify ordering needs:** are min/max, predecessor, successor, range scan, or ordered iteration required?
5. **Choose candidates:** array, dynamic array, linked list, hash table, balanced tree, heap, sparse representation, or graph representation.
6. **Compare costs:** average/worst-case time, memory, initialization, resizing, and updates.
7. **Examine locality:** is data contiguous or pointer-heavy; does it fit in cache?
8. **Consider hybrids:** use a primary structure and secondary indexes if the workload has multiple query types.
9. **Measure on real data:** benchmark operation ratios, key distribution, and data size.
10. **Re-evaluate periodically:** shifting workloads can turn a once-suitable structure into a bottleneck.

### Self-Check Questions

1. How does static data differ from dynamic data in workload characteristics?
2. Why can a static workload benefit from a sorted array?
3. How does density N/U help decide between dense and sparse?
4. Why can a sparse representation cost more than a dense one when data is nearly full?
5. How do an adjacency matrix and an adjacency list differ in memory and operations?
6. What advantage does a hash table have over a balanced BST when only looking up by key?
7. Which queries does a balanced BST provide that a hash table does not natively support?
8. Why does a linked list have O(1) insertion yet O(n) key search?
9. What invariant does a heap maintain, and what query types does it not support well?
10. How does “unordered” differ from random access?
11. Why is Big-O alone insufficient to predict real-world latency?
12. When should multiple data structures be combined?
13. How should the conversion cost from COO to CSR be factored into a workload?
14. If the read/write ratio changes, when should redesigning the structure be considered?

**Takeaway:** Choose structures according to the workload. Static/dynamic describes change frequency; dense/sparse describes actual elements relative to the possible domain; ordered/unordered describes query and traversal capabilities by key. Contiguous arrays fit dense data and indexed access; sparse representations save space when elements are sparse; hash tables fit unordered lookups; balanced BSTs fit range queries; heaps fit priority-based retrieval. Always account for complexity, memory, locality, and update costs on realistic workloads.
