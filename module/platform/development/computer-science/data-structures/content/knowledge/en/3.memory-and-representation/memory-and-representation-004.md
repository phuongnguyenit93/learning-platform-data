# Data Locality and Cache Effects

In data structure analysis, two implementations can both take `O(n)` time yet still differ dramatically in real-world speed. The cause lies not only in the number of comparisons or assignments: **where data sits in memory** and **the order in which the program accesses it** also determine whether the CPU has to stall waiting for data.

This lesson belongs to the **Memory and Representation** section of the data structures module. Understanding locality and caches helps explain why arrays usually traverse quickly, linked lists can spend significant time following pointers, heaps are typically stored in arrays, and the same graph can fit multiple representations. This knowledge complements choosing arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs based on **invariants**, **operations**, **time complexity**, and **memory**.

After this lesson, you will be able to:

1. Distinguish **spatial locality** from **temporal locality**.
2. Describe cache lines, cache hits/misses, working sets, and why traversal order affects performance.
3. Explain how element layout affects arrays, linked lists, heaps, hash tables, trees, and graphs.
4. Distinguish Big-O cost from actual memory access cost.
5. Design fair benchmarks and recognize cases where local micro-optimizations are not worth sacrificing correctness or simplicity.

## 1. Why Doesn't the CPU Read All Data at the Same Speed?

The CPU executes operations on data fetched from registers and memory tiers. However, main memory (RAM) typically has a much higher **access latency** than registers and cache levels close to the CPU core. To reduce waiting time, hardware retains blocks of data that were recently used or are likely to be used soon.

A simplified model:

```mermaid
flowchart TD
    REG["CPU Registers"] --> L1["L1 Cache"]
    L1 --> L2["L2 Cache"]
    L2 --> L3["L3 Cache (if present)"]
    L3 --> RAM["RAM"]
    RAM --> DISK["Disk / Secondary Storage"]
```

The diagram only illustrates the idea of a **memory hierarchy**: the closer to the CPU, the faster the access tends to be, while capacity is typically smaller. Exact configurations vary by architecture: not every CPU has L3, caches can be shared across cores, and SSDs/disks do not act as an automatic CPU cache tier for every access. Registers, caches, and RAM are also not independent "warehouses" that ordinary programmers must manually shuttle every variable between.

A **cache hit** occurs when the requested data already resides in the relevant cache level. A **cache miss** occurs when the data is not in that level; the CPU must look in the next level or go to RAM. An L1 miss can still be served from L2/L3, so not every miss equates to a RAM read.

### Cache Line: A Crucial Unit of Data Transfer

Caches typically store and transfer data in **blocks**, called *cache lines*, rather than just the single byte requested by an instruction. On many common CPUs, a line is **64 bytes**, though this is a typical example rather than a rule for every processor.

If a 32-bit integer array occupies 4 bytes per element and starts at a favorably aligned address, a 64-byte cache line can hold **16 adjacent elements**:

```text
Contiguous 32-bit integer array in memory

Hypothetical 64 B cache line
┌────┬────┬────┬────┬────┬──────────┬────┐
│ a0 │ a1 │ a2 │ a3 │ a4 │   ...    │a15 │
└────┴────┴────┴────┴────┴──────────┴────┘
   4 B per element × 16 elements = 64 B
```

Reading `a[0]` can bring the entire line containing `a[0]` through `a[15]` into the cache. Subsequent reads of `a[1]` and `a[2]` have the opportunity to use data already fetched. Conversely, when each read jumps to a distant memory region, the program may pull in many bytes yet use very few bytes from each line.

The numbers in the example assume a 4-byte data type, contiguous elements, and a 64-byte line size. Actual type sizes, alignment, and cache organization depend on the language, compiler, and hardware.

## 2. Two Types of Data Locality

**Locality** is the tendency of a program to access previously used addresses again or to access nearby addresses within a short time span.

### Spatial Locality

If an address was just read, the program is likely to soon read addresses **near that address**.

- Traversing an array from `a[0]` to `a[n-1]` typically has good spatial locality because elements sit adjacent in memory.
- Sequentially scanning contiguous records can also leverage already loaded lines and hardware prefetchers (*prefetchers*).
- Following nodes allocated in scattered locations can have poorer locality because each next node resides in a different line.

### Temporal Locality

If an address was just accessed, the program is likely to **access that very address again soon**.

- Repeatedly updating a counter or a "hot" element can exploit data still in registers or cache.
- Searching repeatedly on a structure small enough to fit in cache can be much faster than the first pass that had to load the data.
- An element reused after scanning an overly large dataset may have already been evicted from cache, so a hit is not guaranteed.

Both forms of locality can appear together. For example, looping multiple passes over a small array exploits **spatial** locality within each pass and **temporal** locality across passes. Conversely, a huge array scanned in a single pass can have good spatial locality but very little temporal data reuse.

| Access Pattern | Spatial Locality | Temporal Locality | Rationale |
| --- | --- | --- | --- |
| Sequential traversal of array elements | Usually good | Can be low if single-pass | Reads multiple elements from one cache line. |
| Repeated computation on a small group of elements | Usually good | Usually good | Recently loaded cache lines have a chance to be reused. |
| Reading random addresses across a very large set | Usually poor | Usually poor | Unlikely that needed data lies in a freshly loaded line or remains in cache. |
| Following pointers in a scattered linked list | Usually poor | Depends on repetition | Next node's address is only known after reading the current node. |

**Note:** "indexed access" does not equate to "sequential access." An array lets you fetch `a[i]` in `O(1)`, but if the `i` values are random positions, locality can be worse than scanning from start to finish.

## 3. Working Set, Access Stride, and Cache Misses

The **working set** is the amount of data actively accessed by a program during a processing phase. A stored dataset can be huge while an operation's working set is small, such as reading only a few frequently used records.

If the working set is accessed repeatedly and fits comfortably in cache, the program can reuse cache lines. If the working set exceeds the cache's effective capacity or multiple accesses contend for cache slots, lines are evicted before reuse. Nominal cache size alone **is not enough** to guarantee hits: *set associativity*, data from other threads, replacement policies, and alignment also play a role.

### Access Stride

*Stride* is the distance between two consecutively accessed addresses. For example, with a 4-byte integer array:

```text
Stride of 1 element:  a[0], a[1], a[2], a[3], ...
Stride of 16 elements: a[0], a[16], a[32], a[48], ...
```

In the 64-byte line example holding 16 elements, stride 1 can utilize up to 16 integers from the same line, whereas stride 16 may read only one integer per line. This lowers **utilization efficiency of transferred data**, even though hardware prefetching can still hide part of the latency for regular-stride accesses.

Total cache misses cannot be deduced from stride alone: data may still reside in cache, lines can be evicted, write accesses generate extra traffic, and different cache tiers behave differently. Nevertheless, stride is a strong signal when analyzing array or matrix traversals.

## 4. Example: Same Matrix, Different Traversal Order

In C, a two-dimensional array declared `int a[ROWS][COLS]` uses **row-major** representation: elements in the same row sit next to each other in memory. Therefore, traversing row by row is usually more favorable than traversing column by column.

```c
#include <stddef.h>
#include <stdint.h>

#define ROWS 1024
#define COLS 1024

/* Each int element of the matrix is placed contiguously by row. */
int a[ROWS][COLS];

int64_t sum_by_row(void) {
    int64_t total = 0;
    for (size_t r = 0; r < ROWS; ++r) {
        for (size_t c = 0; c < COLS; ++c) {
            total += a[r][c];
        }
    }
    return total;
}

int64_t sum_by_column(void) {
    int64_t total = 0;
    for (size_t c = 0; c < COLS; ++c) {
        for (size_t r = 0; r < ROWS; ++r) {
            total += a[r][c];
        }
    }
    return total;
}
```

Both functions read `ROWS × COLS` elements, sum them, and have complexity **`Θ(ROWS × COLS)`**. Yet the address order is very different:

```text
3 × 4 matrix stored in row-major order:

          c0   c1   c2   c3
Row r0:    0    1    2    3
Row r1:    4    5    6    7
Row r2:    8    9   10   11

Row-wise traversal:     0 → 1 → 2 → 3 → 4 → 5 → ...
Column-wise traversal:  0 → 4 → 8 → 1 → 5 → 9 → ...
```

For long rows, column-wise traversal creates address jumps of roughly `COLS × sizeof(int)` bytes, which can reduce the fraction of useful data per loaded line and cause extra misses. For small matrices fitting inside cache, the difference may be negligible; compilers may also optimize or transform the two loops. To benchmark the two functions, one must initialize the matrix, use the result to prevent dead-code elimination, keep compiler flags consistent, and run multiple iterations in the same environment.

**Do not apply the row-major rule mechanically to every language.** Fortran and many column-major arrays favor the column dimension; a 2D `list` in Python is typically a list of references to row lists, not a single contiguous 2D block of integers like the C declaration above. Always check the **actual representation** of the data.

## 5. Why Do Arrays Usually Differ from Linked Lists Despite Same Big-O?

Arrays typically store same-typed elements **contiguously by address**, whereas linked lists store nodes connected via references/pointers. Traversing either structure entirely takes `Θ(n)` node/element visits, yet memory stall counts can differ.

```text
Fixed-size element array:

  [10][20][30][40][50][60]  → adjacent by address

Scattered allocated linked list:

  [10|next] ──→ [20|next] ──→ [30|next] ──→ ...
   address A     address K     address C
```

Common advantages of arrays during sequential traversal:

- Multiple elements can reside in the same cache line; fetched bytes are usually used effectively.
- Hardware easily recognizes sequential access streams to prefetch upcoming data.
- Adjacent elements can be accessed independently; the CPU can overlap multiple memory requests.

Common disadvantages of scattered allocated linked lists:

- Each node consumes extra space for pointers and potentially alignment/allocator metadata.
- The current node's `next` pointer must be read before the next node's address is known, creating a **data dependency chain** that makes hiding latency difficult.
- A cache line may contain many bytes of a node not needed for the operation at hand.

This **does not make linked lists useless**. If references to the node and links to adjust are already held, local insertion/deletion can be `O(1)` without shifting `O(n)` elements like an array. When element counts are small, nodes are allocated nearby, or the workload mainly inserts/deletes at known positions, a linked list can still make sense. Link invariants `next`/`prev` must be maintained correctly regardless of cache benefits.

### An Exception to Remember: Reference Arrays

In many high-level languages, elements of an "array" or `list` are **references to objects**, not necessarily entire records sitting contiguously. For instance, Python's `list` stores references in a contiguous region, while the Python integer or user objects themselves can reside at scattered addresses. Thus one cannot claim a Python list has the same locality as a C `int` array. Typed numeric arrays, binary buffers, or columnar structures can exhibit different memory characteristics.

## 6. How Are Data Structures Affected?

| Structure | Common Representation | Impact on Locality and Cache | Considerations |
| --- | --- | --- | --- |
| **Dynamic array** | Contiguous element region, possibly with spare capacity | Sequential traversal is favorable; reallocation must copy | `O(1)` indexed access, `O(n)` middle insertion. |
| **Linked list** | Nodes with `next` pointer/reference, optionally `prev` | Pointer chasing and scattered nodes can cause many misses | Fast insertion/deletion at known position, search typically `O(n)`. |
| **Stack / queue** | Dynamic array, circular array (*ring buffer*), or linked nodes | Ring buffer keeps elements close, traverses sequentially around wrap | Preserves LIFO/FIFO; ring buffer must handle index wrap-around. |
| **Hash table** | Open addressing (inline entries) or separate chaining (buckets and nodes) | Linear probing in table can exploit spatial locality; linked nodes scatter easily | Load factor, collisions, deletions, and rehashing govern performance. |
| **Tree** | Nodes with pointers or ordered array layout | Node-to-node traversal can scatter; packing multiple keys per page/node helps cache use | Order/balance invariants and query patterns are primary factors. |
| **Binary heap** | Array stored in level order | Elements reside in one block; `parent` and `child` computed by index | Peek extreme `O(1)`, push/pop root `O(log n)`. |
| **Graph** | Adjacency list, compressed sparse row (CSR), adjacency matrix | Edge placement and traversal order affect locality | `V`, `E`, sparse vs. dense, and query pattern decide choice. |

These observations are trends, not absolute laws. For example, **linear probing** in open addressing often has good locality when checking a few adjacent slots, but if the table becomes too full or keys distribute poorly, long probe chains form. In **separate chaining**, scattered allocated nodes can be costlier, though cost and behavior depend on bucket sizes, collision chain storage, and the hash function.

### Heaps: Logical Relationships and Physical Placement

In a binary heap stored in an array, with root index `0`:

```text
          a[0]
        /      \
     a[1]     a[2]
     /  \     /  \
   a[3] a[4] a[5] a[6]

parent(i) = (i - 1) // 2   (for i > 0)
left(i)   = 2*i + 1
right(i)  = 2*i + 2
```

There is no need to store two child pointers at each node; child positions are derived by index. This reduces reference overhead and favors data layout. However, during *sift up* or *sift down*, indices jump across tree levels so accesses are not strictly sequential. The heap must still preserve the **heap invariant**: in a min-heap, a parent's key is no greater than its children's keys.

### Search Trees: Why Do B-Trees / B+ Trees Exist?

A binary search tree links nodes; each search step generally reads one node before knowing which way to go next. For large key sets, this can become a scattered access chain. The **B-tree/B+ tree** family keeps multiple keys and children inside one node, reducing tree height and improving block-level accesses—especially useful when designed for disk pages or memory pages. Practical effectiveness still depends on node size, query patterns, balancing, and layout.

The goal is not to declare every B-tree faster than every binary tree, but to understand that **the number of nodes traversed and data blocks fetched** also matters alongside `O(log n)`.

## 7. Graph Representations and Locality

Consider a graph with `V` vertices and `E` edges:

An **adjacency list of lists** stores a neighbor list for each vertex. Memory is typically `O(V + E)`. If each neighbor list is contiguous, scanning a vertex's edges can leverage spatial locality; however, lists belonging to different vertices may be scattered.

An **adjacency matrix** stores `V × V` cells. Checking edge `(u, v)` can directly access one cell in `O(1)` (under the RAM model); however, scanning a vertex's neighbors requires reading `O(V)` cells, even if most have no edge. Matrices take `O(V²)` space, which is expensive for sparse graphs.

**CSR — Compressed Sparse Row** packs all vertices' edges into one contiguous array accompanied by an array of boundary indices:

```text
Directed graph:
0 → 1, 2
1 → 2
2 → 0
3 → (no outgoing edges)

offsets   = [0, 2, 3, 4, 4]
neighbors = [1, 2, 2, 0]

Neighbors of vertex v:
neighbors[offsets[v] : offsets[v + 1]]

Example:
v = 0 → neighbors[0:2] = [1, 2]
v = 2 → neighbors[3:4] = [0]
```

CSR typically requires `O(V + E)` index positions (excluding type size details and edge attributes), enabling neighbor scans **contiguously within an array**. The trade-off: adding or removing an arbitrary edge can require shifting or rebuilding data; the structure is better suited to mostly static graphs or batch processing. This is a concrete example of **the same graph relationships yielding different cache behaviors and update costs under different physical representations**.

## 8. Record Layout: Array of Structures vs. Structure of Arrays

Beyond choosing between arrays and linked lists, **how attributes are arranged in memory** also determines which bytes a program brings into cache.

Suppose an application stores thousands of points on a plane, each with `x`, `y`, and a classification label `type`.

**Array of Structures (AoS):** stores each record with its attributes adjacent.

```c
struct Point {
    float x;
    float y;
    int type;
};

struct Point points[1000];

/* Accessing x, y, type of the same point is usually convenient. */
```

**Structure of Arrays (SoA):** groups each attribute type into its own array.

```c
struct PointColumns {
    float x[1000];
    float y[1000];
    int type[1000];
};

struct PointColumns points;

/* A pass that only sums x can read x values contiguously. */
```

If an algorithm repeatedly sums `x` without using `y` or `type`, SoA can reduce unnecessary bytes pulled into cache and help compilers vectorize easily. If operations typically touch **all attributes of each point**, AoS may be more suitable. One must account for padding/alignment, record size, array lengths, conversion counts, and how other functions use the data.

**Decision example:** a graphics system processing millions of points across separate coordinate-only passes might consider SoA; an application managing a few hundred records that reads multiple fields together usually prefers a simpler, more maintainable representation. Measurement must rely on the operations actually dominating runtime.

## 9. When Cache Optimization Complicates the Problem

### Big-O Still Needs to Be Evaluated First

Locality does not replace asymptotic complexity. For instance, an `Θ(n)` array scan may outperform node-chasing on small-to-medium data even though both are `Θ(n)`. Yet a cache-optimized `Θ(n²)` algorithm will usually still grow slower than an `Θ(n log n)` algorithm once `n` is large enough. The crossover point cannot be deduced from Big-O alone: input size, constant factors, vectorizability, and hardware must be known.

Conversely, even when both are `O(1)` in the RAM model, reading `a[i]` already in cache can be cheaper than probing a hash table slot that causes multiple probes and cache misses. **`O(1)` means work does not grow with `n` in the stated model, not that every call takes equal time or a single CPU cycle.**

### Correctness and Invariants Must Be Preserved

Changing storage layout must not break domain rules:

- Switching a hash table from separate chaining to open addressing must preserve key lookup across collisions and deletions.
- Switching a graph adjacency list to CSR must preserve vertices, edges, and directions; when the graph changes, boundary indices must be updated properly.
- Moving a heap from linked nodes to an array must preserve parent–child ordering and the priority invariant.
- Replacing AoS with SoA must keep fields at the same index belonging to **the exact same entity** during insertion, deletion, sorting, or filtering.

An optimization that cuts cache misses at the cost of wrong results or unnecessary update fragility is not a good design.

### Other Effects to Distinguish

- **Prefetch:** the CPU can predict sequential accesses; not every cache hit comes from recently used data.
- **TLB (*Translation Lookaside Buffer*):** a cache mapping virtual addresses to physical addresses; traversing data spanning many pages can incur TLB miss overhead, separate from data caches.
- **Bandwidth and latency:** scanning a large data stream can be limited by bytes transferred per second; chasing sequential pointers can be limited by round-trip wait time per next address.
- **False sharing in multithreading:** two threads modifying different variables residing on the same cache line can bounce line ownership between cores. Separating/aligning data appropriately can reduce contention, though it may increase memory usage.

These factors explain why measurements on multi-core machines, large datasets, or concurrent workloads can differ greatly from element-count estimates alone.

## 10. Meaningful Performance Measurement

To evaluate locality effects, measure **the same operation producing the same output under identical input conditions**, varying one representation characteristic or access order per comparison.

A reliable process:

1. **State a clear hypothesis.** E.g.: "Row-wise traversal on a C row-major array is faster than column-wise traversal for large matrices."
2. **Record data size and representation.** Element count, bytes per element, working set size, matrix or hash table type, graph density.
3. **Verify identical outputs.** Initialize identical data, verify sums or outputs; prevent the compiler from optimizing away a loop whose result goes unused.
4. **Keep the measurement environment consistent.** Same compiler/optimization flags, CPU, thread configuration; run multiple trials to observe variance.
5. **Measure across multiple sizes.** Observe changes when the working set fits in cache versus when it exceeds cache; avoid concluding from a single size.
6. **Report both time and resources.** Median/distribution of time, memory usage, and—with proper tools—cache misses/TLB misses/bandwidth. A single "cache miss" number should state which cache level is being counted.
7. **Evaluate the whole workload.** Include data construction, insertions/deletions/updates, and representation conversion costs, not just a single read pass favoring the new design.

### Common Benchmarking Mistakes

| Mistake | Why Is It Misleading? | How to Address It |
| --- | --- | --- |
| Comparing single-run timings | JIT, warm-up, scheduling, thermals, and clock scaling add noise | Repeat trials, record conditions, use proper statistics. |
| Comparing a C `int` array to a Python object `list` and blaming cache for the entire gap | Interpreter, typing, and object allocation overheads also differ | Compare within the same environment with controlled representations and operations. |
| Measuring two algorithms returning different results | The workloads are not equivalent | Verify outputs and semantics before benchmarking. |
| Using datasets that always fit in cache to infer large-data behavior | Fails to observe behavior when cache cannot hold the working set | Measure across sizes, including larger than cache. |
| Measuring only passes after data is warmed up | Hides first-use cost and cold-data penalties | Clarify whether measuring *warm* or *cold* cache. |
| Relying solely on Big-O or solely on milliseconds | One ignores hardware; the other ignores scaling trends | Combine asymptotic analysis with empirical measurement. |

## 11. Applying This to Data Structure Selection

When designing a new feature, use this checklist:

| Question | How to Answer | Impact on Choice |
| --- | --- | --- |
| What is the logical data? | Identify entities, attributes, relationships, and invariants | Determines if arrays, trees, heaps, graphs, or combined structures are needed. |
| Scale and working set? | `n`, `V`, `E`, bytes/record, portion of data touched per operation | Estimates memory and likelihood of fitting in cache. |
| What access order? | Sequential, random, indexed, pointer-based, repeated on same region | Suggests contiguous arrays, indices, columnar layout, or node structures. |
| Which operations dominate? | Lookup, insert, delete, update, scan, min/max, neighbor traversal | Prioritizes actual operation cost and frequency. |
| Acceptable representation-change cost? | Frequent updates or mostly read-only? | CSR favors heavy reads, whereas flexible representations ease updates. |
| Is performance verified? | Check output, Big-O, memory, multi-size benchmarks | Avoids intuition-driven optimization lacking measurable gains. |

### Applied Scenario

A service handles `100,000` tasks with two requirements: (1) tens of thousands of task lookups by ID; (2) frequent full scans of all IDs and statuses for reporting. One can use a **hash table** for lookup and a **record array or columnar data arrays** for scanning. Two structures allow prioritizing two different access patterns, yet adding, removing, or changing task status requires **synchronizing data and indices**. Using two representations is only worthwhile when read benefits outweigh RAM, write, and maintenance complexity costs.

One should not say "a hash table is always faster than an array": scanning an array can leverage contiguous lines and achieve high bandwidth, whereas random hash table queries can suffer cache miss latency. The two structures serve **different operation contracts**: key lookup versus multi-element scanning.

### Self-Check Questions

**Question 1.** Two programs both traverse `n` integers, visiting each once. Program A scans a C array sequentially; B traverses scattered allocated linked nodes. Why can speeds differ despite both being `Θ(n)`?  
*Hint:* cache lines, spatial locality, prefetching, and pointer dependencies.

**Question 2.** One algorithm repeatedly reads a small memory region, while another reads addresses far apart. Which form of locality helps the first algorithm?  
*Hint:* consider whether recently read data is reused within a short period.

**Question 3.** For a C matrix `int a[1000][1000]`, which loop generally favors locality: `for (r) for (c) a[r][c]` or `for (c) for (r) a[r][c]`? Do the two loops differ in Big-O?  
*Hint:* row-major representation; both still visit one million elements.

**Question 4.** A sparse graph receives very heavy neighbor-scanning queries and rare edge updates. Why might CSR fit well? When is a dynamic adjacency list easier to use?  
*Hint:* contiguous edge data and edge insertion/deletion costs.

**Question 5.** An AoS design switches to SoA to speed up summing `x` coordinates. What must hold true if the system subsequently deletes the `i`-th element?  
*Hint:* the `x`, `y`, and `type` arrays must continue pairing attributes belonging to each entity accurately.

**Question 6.** A benchmark shows a `20%` speedup on read-only scans, while update speed drops sharply. Should the structure be switched immediately?  
*Hint:* weigh real read/write frequencies, extra memory, invariants, and synchronization costs.

---

**Takeaway:** **Complexity** describes how cost scales as data size grows; **locality** and **caches** explain part of the practical cost of each access. When choosing a data structure, establish operations, invariants, and representation first, then use memory analysis and empirical measurements to validate the choice.
