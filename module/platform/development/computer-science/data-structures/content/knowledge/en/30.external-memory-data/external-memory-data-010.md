# Cache-Aware and Cache-Oblivious Data Layouts

> **Chapter:** External-Memory Data
> **Module:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

An algorithm can perform few operations yet still run slowly if it constantly fetches data from RAM or storage devices. The CPU accesses data in cache much faster than RAM; RAM in turn is faster than SSDs or hard disks. Therefore, for large datasets, how elements are laid out in memory and the order in which they are accessed can matter as much as operation counts.

**Cache-aware layouts** pick block, node, or tile sizes based on hardware parameters such as cache capacity and cache line size. **Cache-oblivious designs** organize data and algorithms to exploit multiple memory levels without knowing those parameters in advance. Both approaches seek to reduce data transfers across memory tiers.

Module description: Build foundations in data structures through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Learn invariants, operations, and time and space complexity to choose the structure suited to each problem. This lesson focuses on placing those structures in memory to reduce cache misses and I/O.

## 1. Why Does Data Layout Affect Performance?

Computers have multiple memory tiers with different capacities, latencies, and transfer units:

```text
CPU registers
     |
L1 cache  -> small, very fast
     |
L2 cache  -> larger, slower
     |
L3 / shared cache
     |
Main memory (RAM)
     |
SSD / disk / remote storage
     -> large capacity, higher access cost
```

When the CPU needs an address not currently in cache, hardware typically loads an entire cache line containing that address. If the program continues using nearby elements, one load can serve multiple reads. If the program jumps randomly across distant memory regions, each access can trigger another cache miss.

For datasets exceeding RAM, storage systems typically read/write in blocks or pages. Reading one small record can cause an entire block to be transferred into memory. Algorithms should exploit that block before moving on to another block.

### 1.1. Two Types of Locality

**Temporal locality**: data just accessed is likely to be accessed again soon. For example, a loop updating the same matrix tile multiple times.

**Spatial locality**: data near a recently accessed address is likely to be used soon. For example, traversing an array sequentially.

Good data layouts support both kinds of locality:

- Place fields commonly used together close to each other.
- Place elements traversed sequentially in contiguous memory.
- Partition large datasets into cache-sized or page-sized blocks.
- Reuse a block before moving to another data region.

### 1.2. Cache Hits, Cache Misses, and Cache Lines

- **Cache hit:** needed data is already in the target cache.
- **Cache miss:** data must be fetched from a lower memory tier.
- **Cache line:** hardware unit commonly loaded or written back between cache levels.

Cache line size depends on architecture; 64 bytes is common on modern CPUs, though not a universal rule for all machines. If a line is 64 bytes and elements are 4-byte integers, one line holds 16 consecutive elements.

Reading one element can pull in neighboring elements. Sequential layouts exploit this; random accesses have a harder time benefiting.

## 2. The I/O Model and M, B Notation

To analyze large datasets, the I/O model (*external-memory model* or *block-transfer model*) separates in-RAM computation cost from block transfer cost.

- `N`: number of elements in the dataset.
- `M`: number of elements that fit in the fast memory level under consideration.
- `B`: number of elements transferred in one block between fast and slow memory.
- `N/B`: number of blocks needed to scan all data sequentially, ignoring remainder.

In this model, reading or writing one block counts as one I/O. An algorithm can perform many CPU computations while the block resides in RAM without incurring new I/O.

Note on units: M and B must use the same element units. If elements vary in size, M and B can be defined in bytes and converted to corresponding element counts.

### 2.1. Basic Costs

| Task | Typical block transfers |
|---|---:|
| Read one random element in stored data | Usually 1 block if block is not cached |
| Scan N contiguous elements | `O(1+N/B)` |
| Write N elements sequentially | `O(1+N/B)` |
| Optimal external-memory comparison sort | `O((N/B) log_(M/B)(N/B))` in standard parameter regimes |

A random access may retrieve only one element while pulling an entire block. Conversely, a sequential scan uses nearly every element in each block.

### 2.2. Tall-Cache Assumption

Many cache-oblivious results rely on the *tall-cache* assumption:

`M = Ω(B^2)`.

Intuitively, fast memory is large compared to the square of the block size. This assumption enables recursively split subproblems to exploit cache efficiently. When applying an I/O theorem, check its assumptions rather than assuming every result holds for any M/B ratio.

### 2.3. I/O Complexity Differs from CPU Complexity

An algorithm can perform `O(N log N)` comparisons yet require few block transfers if its accesses have strong locality. Conversely, an algorithm with few operations can be slow due to millions of random accesses.

When designing for external-memory data, analyze all of:

1. CPU operation counts.
2. Block transfers or cache misses.
3. Auxiliary memory and allocation counts.
4. Actual dataset size relative to caches, RAM, and pages.

## 3. Cache-Aware Layouts

Cache-aware layouts know or measure parameters of the target machine. Designs can pick tile, block, node, or fanout sizes from cache capacity and cache line size.

The advantage is tight hardware tuning. The drawback is that parameters optimal for one machine may not be optimal on another; when running at a different cache level, chosen sizes may no longer fit well.

### 3.1. Blocking and Tiling

Blocking divides data into small blocks. Tiling is commonly used for matrices and tensors, where a tile is a sub-region of nearby elements.

For example, an N x N matrix partitioned into b x b tiles:

```text
+---------+---------+---------+
| tile    | tile    | tile    |
| 0,0     | 0,1     | 0,2     |
+---------+---------+---------+
| tile    | tile    | tile    |
| 1,0     | 1,1     | 1,2     |
+---------+---------+---------+
| tile    | tile    | tile    |
| 2,0     | 2,1     | 2,2     |
+---------+---------+---------+
```

Instead of scanning across an entire dimension and returning to data already evicted from cache, the algorithm processes one tile or group of tiles to reuse data still in cache.

### 3.2. Choosing Tile Size

Suppose matrix multiplication works concurrently on one tile of A, one tile of B, and one tile of C. If each element occupies e bytes, the approximate working set is:

`3 b^2 e` bytes.

If target cache capacity is `C` bytes, b can be chosen so that:

`3 b^2 e ≤ α C`

where `α<1` is a safety factor accounting for stack, metadata, associativity, other data, and wasted cache lines.

This is a starting estimate. Optimal tile size also depends on cache associativity, TLB, compiler, vectorization, and loop order. Always benchmark on real workloads.

### 3.3. C Example: Blocked Matrix Multiplication

The code below uses row-major matrices stored contiguously by row. The `tile` parameter is chosen by the implementer for the target machine. Loops clamp at boundaries to handle sizes not divisible by `tile`.

```c
#include <stddef.h>

void matmul_blocked(
    size_t n,
    size_t tile,
    const double *A,
    const double *B,
    double *C
) {
    if (tile == 0) {
        return;
    }

    for (size_t ii = 0; ii < n; ii += tile) {
        size_t i_end = (ii + tile < n) ? ii + tile : n;

        for (size_t jj = 0; jj < n; jj += tile) {
            size_t j_end = (jj + tile < n) ? jj + tile : n;

            for (size_t kk = 0; kk < n; kk += tile) {
                size_t k_end = (kk + tile < n) ? kk + tile : n;

                for (size_t i = ii; i < i_end; ++i) {
                    for (size_t k = kk; k < k_end; ++k) {
                        double aik = A[i * n + k];

                        for (size_t j = jj; j < j_end; ++j) {
                            C[i * n + j] += aik * B[k * n + j];
                        }
                    }
                }
            }
        }
    }
}
```

To use this function, C must be zero-initialized beforehand for standard matrix multiplication. Under row-major order, the innermost loop runs over j, reading consecutive elements of rows of B and C. The value `aik` stays in a scalar variable while updating a slice of row C.

Blocking does not change the mathematical result of multiplication, yet changes memory access order. In an ideal model, if three tiles fit in cache, data is reused multiple times before eviction.

### 3.4. Node Layout for B-Trees and B+-Trees

For large datasets on SSD or disk, B-trees/B+-trees cut the number of levels accessed by packing many keys and pointers into one node.

A node is usually sized to fit one block or page. If a block holds roughly B keys/pointers in a simple model, the tree's fanout is Θ(B). Height shrinks to roughly:

`O(log_B N)`.

B+-trees typically store records or record pointers in leaves; leaves link in key order to support range scans. A point query takes roughly `O(log_B N)` node reads, and scanning k consecutive results takes roughly `O(k/B)` more blocks.

In practice, node size must account for headers, keys, child pointers, record pointers, alignment, and free space for inserts. Node capacity should not be computed simply by dividing page size by key size.

### 3.5. AoS and SoA

For many multi-field records, two common layouts are:

**Array of Structures (AoS):** each record holds all fields, with records stored contiguously.

```c
struct Particle {
    float x, y, z;
    float mass;
};

struct Particle particles[N];
```

**Structure of Arrays (SoA):** each field has its own array.

```c
float x[N];
float y[N];
float z[N];
float mass[N];
```

AoS is convenient when each operation needs almost all fields of a record. SoA is efficient when a loop processes only a few fields across very many records; values of the same field lie contiguously, aiding vectorization and cutting unnecessary cache traffic.

No layout fits all workloads best. Measure common read/write operations and choose the right layout.

## 4. Cache-Oblivious: Independent of Any Specific Cache Size

Cache-oblivious designs do not take M or B as algorithm parameters. Instead, algorithms use recursion or hierarchical layouts so data breaks down into smaller and smaller subproblems.

Once a subproblem fits in cache, subsequent operations on it are served from cache. The algorithm does not need to know the exact size at which that happens. The same organization can utilize L1, L2, L3, and external memory.

### 4.1. The Ideal-Cache Model

Cache-oblivious analysis typically uses the ideal-cache model:

- Cache has capacity M and line/block size B.
- Cache replaces lines using an optimal (ideal) replacement policy.
- The algorithm does not know M and B.
- Results are typically stated under the tall-cache assumption.

This is an analytical model, not a literal description of every CPU. Real caches have finite associativity, prefetching, coherence, TLBs, and varying replacement policies. Thus, cache-oblivious design provides model-based guarantees, not a promise of always being fastest on every machine.

### 4.2. Recursive Problem Decomposition

A cache-oblivious algorithm typically:

1. Splits the problem into subproblems following data structure geometry.
2. Solves each subproblem recursively.
3. Combines results.
4. Uses no cache-size-dependent stopping threshold in the main analysis.

As subproblem sizes shrink, working sets naturally fit into a cache level. Even smaller subproblems align with smaller cache levels.

### 4.3. How Do Cache-Aware and Cache-Oblivious Differ?

| Criterion | Cache-aware | Cache-oblivious |
|---|---|---|
| Knows M, B, or cache line | Yes, or measured/estimated | No |
| Tile/node size selection | Hardware parameters | Not tied to a specific cache |
| Target-machine tuning | Can tune tightly to hardware | One design adapts across levels |
| Portability | May require retuning | Less dependent on machine parameters |
| Analysis | Based on known parameters | Proven in terms of M, B despite not taking them as inputs |
| Implementation cost | Can be simple, though needs tuning | Often requires more complex recursion/layouts |

Cache-aware does not mean less general; it is a sensible choice when target hardware is known and benchmarkable. Cache-oblivious is useful when you want an algorithm adapting across multiple memory levels without supplying cache parameters.

## 5. Van Emde Boas Layout for Static Search Trees

A balanced binary search tree can be stored in heap order inside an array: root at index 0, two children at `2i+1` and `2i+2`. This is simple, yet root-to-leaf search paths can jump across large array regions, yielding poor locality for huge trees.

The van Emde Boas layout (*vEB layout*) arranges the tree recursively so segments of a search path tend to lie near each other in memory.

### 5.1. Height-Splitting Idea

For a complete binary tree of height h:

1. Split the tree into an upper part and lower subtrees at roughly height h/2.
2. Place the upper part contiguously in memory.
3. Place the lower subtrees sequentially, each also in vEB layout.
4. Apply recursively down to leaf nodes.

Thus, a search path is clustered at multiple scales. A sufficiently small cluster fits inside one block; deeper down, the next cluster also has a good chance of sitting in another block without knowing B during layout construction.

### 5.2. Visualization

```text
Logical tree:                vEB layout (illustrative):

             r                         [top]
          /     \                      [root + upper levels]
         a       b
       /  \    /  \                    [left lower subtree]
      c    d  e    f                   [right lower subtree]

Each sub-part is laid out recursively.
```

The diagram only illustrates the principle of grouping upper levels and lower subtrees; exact layouts depend on height conventions, tree sizes, and indexing schemes.

### 5.3. Search Cost

For a static balanced binary search tree with N nodes, the vEB layout supports searches in:

`O(log_B N)` block transfers

under standard cache-oblivious model assumptions, notably tall cache `M=Ω(B^2)`. Storage space remains `O(N)`.

This result applies to static layouts and search queries. Dynamic updates require extra mechanisms to handle added/removed nodes; one cannot assume that simply inserting a node into a vEB array preserves guarantees.

### 5.4. When to Use the vEB Layout?

- Large, relatively static trees with infrequent updates.
- Search queries following root-to-leaf paths.
- Desire to exploit locality across multiple cache levels.
- Willingness to accept more complex child-position math and layout maintenance.

If a tree needs frequent inserts/deletes, a B-tree/B+-tree or a specialized dynamic cache-oblivious structure may be more suitable.

## 6. Cache-Oblivious Matrix Algorithms

Matrices clearly show how recursion can create locality without picking a cache-specific tile size.

### 6.1. Matrix Transposition

Transposing matrix A into B means:

`B[j,i]=A[i,j]`.

If scanning A by row and writing B by column, one of the two access streams takes large strides. For large matrices, this causes many cache misses.

A cache-oblivious approach splits the matrix into quadrants, transposes each part recursively, and places parts at their target positions in B. Recursion proceeds down to single elements or a small fixed base size independent of cache.

### 6.2. Recursive Transposition Pseudocode

```text
TRANSPOSE(A, B, ar, ac, br, bc, rows, cols):
    # A[ar:ar+rows, ac:ac+cols] maps to
    # B[br:br+cols, bc:bc+rows].
    if rows == 1 and cols == 1:
        B[br, bc] = A[ar, ac]
        return

    if rows >= cols and rows > 1:
        mid = rows // 2
        TRANSPOSE(A, B, ar, ac, br, bc, mid, cols)
        TRANSPOSE(A, B, ar + mid, ac, br, bc + mid,
                  rows - mid, cols)
    else if cols > 1:
        mid = cols // 2
        TRANSPOSE(A, B, ar, ac, br, bc, rows, mid)
        TRANSPOSE(A, B, ar, ac + mid, br + mid, bc,
                  rows, cols - mid)
```

Always splitting the larger dimension shrinks subproblems uniformly. The pseudocode assumes A and B are non-overlapping regions and the destination is sufficiently allocated. With row-major layout and the ideal-cache model, recursive transposition achieves block transfers linear in data size, roughly `O(1+N^2/B)` for an N x N square matrix under appropriate assumptions.

### 6.3. Recursive Matrix Multiplication

Square matrix multiplication can split A, B, and C into quadrants. Each large matrix multiply is expressed as submatrix multiplies and submatrix additions. Recursion continues down to a base size.

In the ideal-cache and tall-cache models, standard cache-oblivious matrix multiplication achieves block transfers:

`O(N^3/(B sqrt(M)) + N^2/B)`

for dense N x N matrices, ignoring constant factors and assuming standard arithmetic. The first term reflects compute bounded by tile reuse in cache; the second term is input/output read/write cost.

This result is an I/O bound for a well-designed recursive algorithm; not every recursive way of writing matrix multiplication achieves it automatically. Decomposition order, result accumulation, and base cases matter.

## 7. Cache Layouts for Other Data Structures

### 7.1. Arrays and Vectors

Contiguous arrays have strong spatial locality during sequential traversal. Dynamic vectors may over-allocate beyond current size to reduce reallocations, though resizing must copy elements to a new region.

If queries mostly scan, contiguous arrays generally beat linked lists because each cache line holds multiple consecutive elements. Linked lists can offer `O(1)` cost once you already have the node to insert/delete, yet finding nodes and following pointers typically produces random accesses.

### 7.2. Linked Lists and Pool Allocation

Traditional linked lists scatter node allocations across the heap. Advancing to the next node depends on the pointer just read, making hardware prefetching difficult and raising cache misses.

Locality can be improved by:

- Batch-allocating nodes from an arena or pool.
- Storing nodes in an array and using indices instead of pointers.
- Grouping nodes commonly accessed together.
- Using an unrolled linked list, where each node holds multiple consecutive elements.

These techniques preserve logical linkage while changing physical placement.

### 7.3. Hash Tables

Hash tables can offer expected `O(1)` lookup, yet real performance depends on how buckets and slots sit in cache.

- Open addressing usually keeps slots in a contiguous array, giving good locality when probes stay nearby.
- Linked-list chaining can cause pointer chasing and cache misses.
- Large buckets or group probing can inspect multiple slots within a single cache line.
- Overly high load factors increase probe counts; overly low ones waste memory and cache footprint.

Cache-friendly hash tables typically prioritize inspecting multiple contiguous metadata/slots in a single cache line load.

### 7.4. Heaps

Array-backed binary heaps have better locality than separately allocated node trees. Parent and child indices compute directly; heapify and level-order traversal take advantage of contiguous arrays.

For heaps larger than cache, some d-ary heap variants reduce height by increasing children per node. In exchange, each sift-down must compare more children. Choosing d for workload and cache line size can improve performance, though no single d is optimal across all machines.

### 7.5. Graphs

Adjacency lists store neighbors per vertex. This saves memory for sparse graphs, yet lists can be scattered. CSR (*compressed sparse row*) stores:

- An `offset` array giving the start of each vertex's adjacency list.
- A contiguous `neighbor` array holding all adjacent vertices.

CSR generally provides good locality when scanning edges of many vertices sequentially. It suits read/traversal-heavy workloads; dynamic edge insertions are harder because rebuilds or auxiliary structures may be needed.

## 8. Practical Analysis and Measurement

A layout with good asymptotic I/O bounds can still run slowly on a specific machine due to cache conflicts, TLB misses, false sharing, or index-calculation overhead. Therefore, model analysis must pair with measurement.

### 8.1. Metrics to Measure

- Runtime on representative workloads.
- L1/L2/L3 cache misses or cache references if hardware tools support them.
- TLB misses and page faults.
- Memory bandwidth.
- Allocation counts and actual memory usage.
- Hit/miss rates across dataset sizes.

Compare using the same data, same compiler/runtime, and same machine conditions. Run multiple iterations, control warm-up, and report medians or distributions rather than single measurements.

### 8.2. Microbenchmarks Can Mislead

A small array fitting inside L1 can make an algorithm appear very fast. Once size grows beyond L2/L3, results can shift dramatically. Conversely, a benchmark looping repeatedly over the same data may measure warm cache rather than real workloads.

Test multiple sizes: smaller than L1, near L2, near L3, larger than last-level cache, and if relevant, larger than RAM. Data and access order must reflect how the real application behaves.

### 8.3. Do Not Over-Optimize for Cache at All Costs

Blocking and recursive layouts can increase branching, index math, code size, and maintenance complexity. If data is small or the workload is rare, these costs can outweigh cache gains.

Start with a clear layout, measure bottlenecks, and then adapt. Cache-aware tuning suits stable target hardware; cache-oblivious suits multi-level decomposition when implementation complexity is acceptable.

## 9. Design Selection Guide

| Workload | Layout direction to try | Rationale |
|---|---|---|
| Large array scans | Contiguous array, sequential | Utilizes every cache line |
| Matrix multiplication on fixed hardware | Cache-aware blocking/tiling | Tune tile to cache |
| Matrix multiplication across cache tiers | Cache-oblivious decomposition | Recursion creates working sets at many scales |
| Large static tree lookups | vEB layout | Clusters search-path segments |
| On-disk data indexes | Page-aligned B-tree/B+-tree nodes | Cuts block transfers |
| Record scans touching few fields | SoA | Avoids loading unused fields |
| Processing nearly whole records | AoS | Related fields sit together |
| Batch sparse graph traversal | CSR | Contiguous edge lists |
| Frequent hash set updates | Open addressing or bucket grouping | Cuts pointer chasing |

Practical workflow:

1. Identify hot data and hot operations.
2. Compare working set against cache, RAM, and storage.
3. Estimate block transfers or cache misses.
4. Pick a simple layout matching the workload.
5. Measure across multiple dataset sizes.
6. Add blocking, recursion, or specialized layouts only when measurements show benefit.

## 10. Common Misconceptions

| Misconception | What to understand |
|---|---|
| Cache-aware and cache-oblivious are the same | One uses cache parameters; the other does not take them as inputs |
| Cache-oblivious means ignoring caches | Algorithms actively exploit caches through locality and decomposition |
| Accessing one element costs only one element | Hardware typically transfers an entire cache line or block |
| O(1) lookup means always fast | Hash lookups can incur cache misses and pointer chasing |
| Linked lists are always great for O(1) insert/delete | Finding nodes and traversing suffer poor locality |
| Larger tiles are always better | Overly large tiles spill out of cache; overly small ones raise overhead |
| vEB layout automatically supports efficient dynamic updates | Standard search bounds apply to static layouts; updates need separate design |
| B-trees are just BSTs with more children | Nodes are sized to blocks/pages to minimize I/O |
| Cache-oblivious is always faster than cache-aware | Depends on hardware, compiler, workload, and recursion overhead |
| Cache misses and disk I/O are identical | Cache lines and storage pages/blocks differ in size and cost |

## 11. Practice Exercises and Hints

**Exercise 1 — Locality.** Distinguish temporal locality from spatial locality with one example each.

*Hint:* Repeatedly reading the same tile is temporal; traversing consecutive elements in an array is spatial.

**Exercise 2 — Cache line.** How many 4-byte integers fit in a 64-byte cache line?

*Hint:* 64/4 = 16 elements.

**Exercise 3 — I/O model.** How many block transfers are needed to scan N elements with blocks holding B elements?

*Hint:* `O(1+N/B)`.

**Exercise 4 — Tall cache.** What is the purpose of the assumption M=Ω(B²)?

*Hint:* Ensures cache is large enough relative to block size for standard cache-oblivious analyses to hold.

**Exercise 5 — Blocking.** Matrix multiplication needs three b x b tiles, each element e bytes. Write the condition for the working set to fit in cache C.

*Hint:* `3b²e≤αC` with safety factor α less than 1.

**Exercise 6 — Row-major.** In a row-major matrix, which loop should be innermost when scanning a row?

*Hint:* Column index increments in the innermost loop.

**Exercise 7 — B+-tree.** Why are B+-tree nodes typically chosen near page size?

*Hint:** One node read fetches many keys/pointers in a single block, lowering height and I/O.

**Exercise 8 — Range scan.** Finding the starting position in a B+-tree costs roughly log_B N I/Os; roughly how many more blocks are needed to read k consecutive results?

*Hint:* Roughly O(k/B) blocks if leaves are linked in order.

**Exercise 9 — AoS/SoA.** A loop reads only the `x` field across millions of particles. Which layout avoids loading unneeded data?

*Hint:* SoA places all `x` values contiguously.

**Exercise 10 — vEB layout.** By what idea does vEB layout partition a tree?

*Hint:* Split upper part and lower subtrees at roughly half height, then lay out recursively.

**Exercise 11 — Cache-oblivious.** Why can a recursive algorithm adapt across multiple cache levels without knowing cache capacities?

*Hint:* Subproblems appear at many sizes; when a subproblem fits a cache level, its data is reused there.

**Exercise 12 — Linked list.** Why can a linked list be slower than an array on full traversal even though both are O(N)?

*Hint:* Scattered nodes and pointer chasing cause many cache misses; sequential array reads utilize cache lines.

**Exercise 13 — CSR.** What are the two primary arrays of CSR?

*Hint:* `offset` and `neighbor`; `offset` marks where each adjacency list starts, and `neighbor` stores edges contiguously.

**Exercise 14 — Benchmarking.** Why test datasets both smaller and larger than last-level cache?

*Hint:* Working set behavior shifts once cache capacity is exceeded; a warm-cache-only benchmark can mislead.

**Exercise 15 — Choosing an approach.** An application deploys on fixed hardware with known cache line and cache capacity and needs large matrix multiplication. Which approach should be tried first?

*Hint:* Cache-aware blocking/tiling, choosing tile sizes from the working set and benchmarking.

**Exercise 16 — Portability.** A library runs across many architectures and aims to exploit multiple cache levels without requiring users to configure tile sizes. Which approach is worth considering?

*Hint:* Cache-oblivious recursion/layouts, while still measuring overhead on target platforms.

---

**Key points to remember:** Data layout determines locality and block transfers across caches, RAM, and storage. The I/O model uses M for fast-memory capacity and B for elements per block; sequential scans cost O(N/B) I/Os. Cache-aware designs select tile or node sizes for hardware, such as blocked matrix multiplication and page-sized B+-trees. Cache-oblivious designs use recursion or hierarchical layouts to adapt across memory levels without taking M and B as parameters; the vEB layout is an example for static search trees. No single layout is optimal for every workload: consider hot operations, data size, locality, update costs, and benchmarks on real machines.
