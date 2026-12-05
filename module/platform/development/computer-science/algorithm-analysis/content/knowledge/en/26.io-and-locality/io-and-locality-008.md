# Contiguous, blocked, and recursive data layouts

In the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module, we analyze correctness, time, and space of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. The content also covers lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

This lesson belongs to the **I/O and Locality** chapter. An algorithm may perform few operations yet still run slowly if it continually accesses distant memory regions, wastes data already loaded into cache, or reads small fragments from external memory. Data layout determines which elements reside near each other, how many elements can be brought into cache at once, and whether traversal order utilizes loaded data.

We examine three layout styles:

- **Contiguous:** elements are stored next to each other in a linear order, such as an array.
- **Blocked or tiled:** data is partitioned into blocks sized to fit caches, memory pages, or I/O blocks.
- **Recursive layout:** data is arranged by repeatedly subdividing the problem into subregions, then recursively laying out each subregion to keep related parts close together across multiple size scales.

These three approaches are not mutually exclusive. A matrix can be partitioned into tiles with each tile stored contiguously; a tree can use contiguous nodes inside each block; a recursive layout can place subregions contiguously inside an array.

The goal is to understand the relationship between data representation, access patterns, and I/O cost. When analyzing, one must separate CPU operation counts from cache misses, block transfers, and auxiliary memory cost.

## 1. Memory Model and I/O Cost

### 1.1. Why Is the RAM Model Not Enough?

In the simple RAM model, accessing an array element by index is usually counted as O(1). This model is useful for analyzing operation counts, but does not fully capture the difference between:

- Reading two elements adjacent in the same cache line.
- Reading two elements located on different memory pages.
- Following a pointer to a node allocated at a scattered location.
- Sequentially reading a large file from SSD or disk.

Hardware moves data in units of blocks or cache lines. When an address is accessed, the system usually loads the entire region containing that address. If the algorithm continues using neighboring elements, subsequent reads can be served from cache. If the algorithm jumps to a distant region, the loaded data may go unused.

### 1.2. External-Memory I/O Model

A commonly used theoretical model has two parameters:

- M: internal memory capacity, measured in machine words or elements that can be held simultaneously.
- b: number of machine words in a block transferred between external memory and internal memory.

One block transfer costs one I/O. The CPU can perform operations on data already in internal memory; the model focuses on counting blocks that must be transferred.

If data has N elements stored contiguously and the algorithm reads sequentially, the number of blocks to read is approximately:

\[
\left\lceil\frac{N}{b}\right\rceil
\]

Therefore, the cost of scanning all data is:

\[
\boxed{\Theta\left(1+\frac{N}{b}\right)\text{ I/O}}
\]

The 1 term handles cases where N is smaller than b so the expression is non-zero. This is the bound for one sequential scan when data is already stored contiguously and requires no format conversion.

### 1.3. Random Access

If an algorithm reads N elements at N scattered locations, each access may require a different block. In a bad case, the number of I/Os can be Θ(N), even though element reads remain N and each read is considered O(1) in the RAM model.

If random accesses hit the same block or the block remains in cache, actual I/Os may be lower. Worst-case analysis must not assume that without constraints on the access pattern.

### 1.4. Cache Line, Memory Page, and I/O Block

Different memory hierarchy levels have different data transfer units:

| Level | Typical unit loaded | Key concerns |
|---|---|---|
| CPU cache | Cache line | Spatial locality, temporal locality |
| Virtual memory | Memory page | TLB misses, page faults |
| External memory | Block or I/O page | Read/write counts and transfer size |
| Network or distributed storage | Chunk or message | Transfer counts and payload size |

A layout that is good for CPU cache is not necessarily optimal for a file format or distributed access. One must identify which memory level limits the algorithm.

### 1.5. Spatial and Temporal Locality

- **Spatial locality:** after accessing an address, the algorithm soon accesses nearby addresses.
- **Temporal locality:** the algorithm soon reuses data that was recently accessed.

Contiguous arrays generally support spatial locality. A cache-fitting tile can support both types of locality if the algorithm reuses elements multiple times before moving to another tile.

Scattered pointer structures often hurt spatial locality. However, if a node or group of nodes is placed near each other, a blocked layout can reduce the number of blocks that must be loaded.

## 2. Contiguous Data Layout

A contiguous array stores elements in index order. If each element has size s bytes and the address of the first element is base, the address of element i has the form:

\[
addr(A[i])=base+i\cdot s
\]

Thus, adjacent elements have addresses separated by s bytes.

### 2.1. Sequential Scan

~~~text
SUM(A, n):
    total = 0
    for i = 0 to n - 1:
        total = total + A[i]
    return total
~~~

The loop reads each element exactly once. In the RAM model, time is Θ(n). If each block holds b elements, the I/O count is:

\[
\Theta\left(1+\frac{n}{b}\right)
\]

The algorithm uses every element in the block before moving to the next block. This is an efficient access pattern for contiguous arrays.

### 2.2. Strided Access

~~~text
SUM-STRIDED(A, n, stride):
    total = 0
    for i = 0 to n - 1:
        total = total + A[i * stride]
    return total
~~~

In RAM, the loop still performs n reads so CPU time can be Θ(n). However, when stride is large, each read may touch a different cache line or page.

If every read lands in a new block and blocks are not reused, I/O count can approach Θ(n) rather than Θ(n/b). Thus, the same number of element reads with different layouts and access orders can produce vastly different block transfer counts.

### 2.3. Benefits of Contiguous Arrays

- Element addresses are computed directly via addition and multiplication.
- Easy to read sequentially and utilize prefetching.
- Less metadata than pointer-based structures.
- Easy to allocate as one region and transfer data in blocks.
- Usually has good cache efficiency for linear traversal operations.

### 2.4. Limitations

- Inserting or deleting in the middle of an array may require shifting many elements.
- A large region may be difficult to allocate contiguously in some environments.
- If only a small part of each record is used, loading entire records can waste bandwidth.
- Multidimensional accesses may not match the default storage order.

Contiguous arrays are a strong choice for sequential scans, but are not the optimal layout for every access pattern.

## 3. Field Data Layout: AoS and SoA

For record-shaped data, we can store each record's fields adjacent to one another or store each field in a separate array.

### 3.1. Array of Structures (AoS)

AoS stores records contiguously, with each record containing multiple fields:

~~~text
records = [
    {x, y, weight},
    {x, y, weight},
    {x, y, weight},
    ...
]
~~~

If an algorithm usually uses all fields of the same record, AoS can have good locality. Reading one record can bring related fields into the same cache line.

However, if a loop needs only field x, the CPU may still have to load cache lines containing y and weight. With large records, unused data reduces the number of useful records per cache line.

### 3.2. Structure of Arrays (SoA)

SoA stores each field as a separate array:

~~~text
x = [x0, x1, x2, ...]
y = [y0, y1, y2, ...]
weight = [w0, w1, w2, ...]
~~~

If a loop processes only x, SoA allows reading array x contiguously without loading other fields. This is usually favorable for vectorization and per-field scans.

If the algorithm needs x, y, and weight of each record simultaneously, SoA must access multiple separate arrays. Depending on cache, the arrays may lie in different regions, yet each access stream remains sequential.

### 3.3. Neither AoS nor SoA Is Universally Best

| Access pattern | AoS is usually suitable when | SoA is usually suitable when |
|---|---|---|
| Using all fields of a record | Fields are needed together | Reading multiple arrays is acceptable |
| Scanning only one field | Can waste cache lines | Reads only the needed field array |
| Vectorizing by field | May require gather or shuffle | Field data is contiguous |
| Updating one record | Fields are close together | Updates multiple array regions |
| Transferring data by field | May need to split records | Can transfer each array separately |

A hybrid layout can be used: store a group of fields frequently used together as a small structure, and store those groups in a contiguous array. What matters is that the layout reflects the actual workload.

## 4. Row-Major and Column-Major Matrix Layouts

A two-dimensional matrix requires a linear ordering in memory. Two common schemes are row-major and column-major.

### 4.1. Row-Major

In row-major order, elements in the same row are contiguous. For a matrix with m rows and n columns:

\[
addr(A[i][j])=base+(i\cdot n+j)\cdot s
\]

where s is the size of each element.

Row-wise scan:

~~~text
for i = 0 to m - 1:
    for j = 0 to n - 1:
        process(A[i][j])
~~~

reads consecutive elements. If each block holds b elements, I/O count is close to the block count of the entire matrix:

\[
\Theta\left(1+\frac{mn}{b}\right)
\]

### 4.2. Column-Major

In column-major order, elements in the same column are contiguous:

\[
addr(A[i][j])=base+(j\cdot m+i)\cdot s
\]

Column-wise scan has good locality:

~~~text
for j = 0 to n - 1:
    for i = 0 to m - 1:
        process(A[i][j])
~~~

If using column-major but scanning by row, accesses are separated by m elements. When m is large, each access may touch a different block.

### 4.3. Same Algorithm, Different Loop Order

With row-major:

- The outer loop usually runs over row i.
- The inner loop usually runs over column j.

Swapping the two loops can preserve the operation count while changing locality. This is a clear example showing that Θ(mn) RAM analysis does not capture cache miss or I/O counts.

### 4.4. Matrix Transposition

Transposition needs to read A[i][j] and write B[j][i]. If both A and B are row-major, one stream accesses by row while the other accesses by column.

A naive transposition algorithm can cause many cache misses when the matrix is large. Blocking partitions the matrix into tiles; within each tile, it reads a small region of A and writes the corresponding region of B. Tiles are chosen so that the needed data has a chance to stay in cache throughout transposition.

## 5. Blocked Data Layout (Blocking and Tiling)

Blocking divides data into small blocks, finishing one block completely before moving to another. The goal is to keep active data in cache or internal memory long enough to be reused.

### 5.1. Choosing Block Size

Suppose cache or internal memory can hold M elements, and each I/O block holds b elements. A matrix tile of t×t elements needs:

\[
t^2\leq M
\]

if only one tile needs to reside in the memory region under consideration. If operating simultaneously on two or three tiles, room must be reserved for all of them plus auxiliary data.

In matrices, a common condition is that the total size of active tiles must fit in cache. For example, matrix multiplication may need tiles from A, B, and C; thus t must be small enough for three tiles to coexist.

Block size must also suit bandwidth and cache line width. Tiles that are too small create loop and transition overhead; tiles that are too large cause evictions and loss of locality.

### 5.2. Scanning a Matrix by Tile

~~~text
for ii = 0 to m - 1 step t:
    for jj = 0 to n - 1 step t:
        for i = ii to min(ii + t, m) - 1:
            for j = jj to min(jj + t, n) - 1:
                process(A[i][j])
~~~

Outer loops select the tile; inner loops process elements inside the tile. If each tile is read and processed contiguously, the algorithm can exploit spatial locality and reduce returning to blocks already evicted from cache.

Boundary tiles must be handled when m or n is not divisible by t.

### 5.3. Tiled Transposition

~~~text
TRANSPOSE-BLOCKED(A, B, n, t):
    for ii = 0 to n - 1 step t:
        for jj = 0 to n - 1 step t:
            for i = ii to min(ii + t, n) - 1:
                for j = jj to min(jj + t, n) - 1:
                    B[j][i] = A[i][j]
~~~

Within a tile, the algorithm operates on a small region of A and the corresponding region of B. If the tile is small enough, both regions can stay in cache while processing the tile.

Blocking does not reduce the number of elements that must be read and written; it changes the order to reduce cache misses or I/Os.

### 5.4. Matrix Multiplication

Multiplication C = A×B has three basic loops:

~~~text
for i = 0 to n - 1:
    for j = 0 to n - 1:
        for k = 0 to n - 1:
            C[i][j] += A[i][k] * B[k][j]
~~~

In row-major, accessing A[i][k] is sequential in k, but B[k][j] jumps across rows. If matrices are larger than cache, the layout and loop order can trigger many block loads.

The tiled algorithm processes tiles of A, B, and C:

~~~text
for ii = 0 to n - 1 step t:
    for jj = 0 to n - 1 step t:
        for kk = 0 to n - 1 step t:
            multiply the corresponding tiles
~~~

One tile of C is updated across corresponding tiles of A and B. If the three active tiles fit in cache, data can be reused many times before replacement.

In the ideal I/O model, for square n×n matrices, internal memory of M words, and blocks of b words, classical blocked matrix multiplication can achieve the I/O bound:

\[
O\left(\frac{n^3}{b\sqrt M}+\frac{n^2}{b}\right)
\]

under suitable size assumptions and blocked algorithms. The \(n^2/b\) term reflects reading/writing matrix data. This bound shows that increasing cache reuse reduces block transfers compared to low-locality access patterns.

### 5.5. What Costs Does Blocking Have?

- Tile size must be selected or tuned to the cache.
- Adds extra loops and boundary handling.
- Tiles too large can cause cache thrashing.
- Tiles too small increase overhead and hinder vectorization.
- If the workload changes or caches differ, a fixed size may no longer fit.

Blocking fits when the algorithm reuses data within a small region before moving on. It helps little if each element is read only once and there are no neighboring accesses to exploit.

## 6. Recursive Data Layout

A recursive layout arranges data according to repeatedly subdivided subregions. The idea is that elements frequently accessed together in a recursive call reside near each other in memory.

### 6.1. Recursing on Data Geometry

For a square matrix, it can be divided into four quadrants:

\[
A=
\begin{bmatrix}
A_{00}&A_{01}\\
A_{10}&A_{11}
\end{bmatrix}
\]

Each quadrant is then laid out recursively using the same rule. Storage order can be:

1. Top-left quadrant.
2. Top-right quadrant.
3. Bottom-left quadrant.
4. Bottom-right quadrant.

Each quadrant is again divided into four smaller parts until reaching a base size.

This layout differs from row-major. In row-major, an entire row is contiguous; in a recursive layout, a square region can be stored as a contiguous segment or nearby segments, depending on implementation rules.

### 6.2. Example Dividing a 4×4 Matrix

Divide the matrix into four 2×2 tiles, then list elements within each tile:

~~~text
A00: a00, a01, a10, a11
A01: a02, a03, a12, a13
A10: a20, a21, a30, a31
A11: a22, a23, a32, a33
~~~

A 2×2 subregion is stored contiguously. If a recursive algorithm processes that entire subregion, it can read a small contiguous slice instead of jumping across rows of the original matrix.

### 6.3. Recursive Layout for Trees

Binary trees are commonly represented by pointer-linked nodes. If nodes are allocated scattered, traversal can cause pointer chasing: each read of the next node depends on the address read from the current node.

A recursive layout can store subtrees contiguously in traversal order or in clusters. When the algorithm accesses a subtree, nodes of that subtree have a chance to lie in fewer blocks.

However, optimal storage order depends on the operation:
- Depth-first traversal may benefit when subtrees are stored together.
- Breadth-first traversal may benefit when same-level nodes lie close together.
- Searching down one branch may use only a small fraction of a loaded block.

There is no single storage order optimal for every type of tree query.

### 6.4. Cache-Oblivious Layout

A cache-oblivious algorithm is designed without directly using the cache's M and b values in code. It relies on divide-and-conquer and recursive locality to perform well across many block sizes and cache capacities.

This differs from traditional blocking:
- Cache-aware blocking chooses tiles based on cache size or benchmarks.
- Cache-oblivious uses recursive structure to produce working regions at multiple size scales, hoping one recursion level matches each cache tier.

Cache-oblivious does not mean ignoring cache. Analysis still uses M and b to prove I/O counts; only the algorithm does not need to know those parameters at runtime.

### 6.5. van Emde Boas Layout for Trees

A well-known example is laying out a search tree in van Emde Boas (vEB) style. The idea is to split the tree by height into subtree clusters, storing the root cluster and child clusters in a recursive order.

The goal is to reduce the number of blocks that must be loaded when following a search path. A path through the tree can touch fewer blocks compared to scattered node allocation or an unsuitable ordering.

One must distinguish the vEB layout from B-trees:
- A B-tree changes the tree structure so each node holds many keys and fits a block.
- The vEB layout can preserve the logical binary tree while changing node storage order.
- Both aim to reduce I/O, yet modify two different layers: data structure and memory layout.

## 7. Comparing Contiguous, Blocked, and Recursive Layouts

| Criterion | Contiguous | Blocked | Recursive |
|---|---|---|---|
| Principle | Linear-order storage | Divide data into tiles/blocks | Multi-level subregion partitioning |
| Strong locality | Sequential scan | Reuse within tile | Access by recursive region |
| Configuration parameters | Storage order, element size | Tile size, block size | Split rule and base size |
| Advantages | Simple, good prefetching | Controls working set | Can adapt to multiple cache levels |
| Limitations | Poor for some multidimensional accesses | Must select tile size | Complex indexing and implementation |
| Examples | Array, vector, sequential file | Tiled matrix, B-tree node | vEB tree, recursive matrix |

### 7.1. Choosing by Access Pattern

- Scanning an entire array once: contiguous layout is usually sufficient.
- Scanning one field in large records: SoA can reduce unnecessary data reads.
- Computing on small matrix regions: blocking can keep tiles in cache.
- Recursively accessing subregions: recursive layout can keep working regions close across multiple scales.
- Searching on disk: block-based structures like B-trees usually suit better than ordinary pointer-based binary trees.

### 7.2. Combining Multiple Layout Styles

A structure can use:
- Contiguous arrays to store nodes inside a block.
- Blocks contiguous in recursive order.
- Tiles inside each subregion.
- A small index to quickly locate the needed block.

Analysis must accurately describe all layout layers. Merely saying "data is stored contiguously" is insufficient if only elements inside each block are contiguous while blocks themselves are scattered.

## 8. Computing I/O Cost for Layout Approaches

Suppose N elements, block holds b elements, internal memory holds M elements.

### 8.1. Scanning a Contiguous Array

One scan reads each block once:

\[
Q_{\mathrm{scan}}(N)=\Theta\left(1+\frac Nb\right)
\]

If output of the same size must be written, I/Os remain the same order, usually about two passes of data if read and written sequentially.

### 8.2. Scattered Access

If each element is accessed in a different block with no reuse, an upper bound can be:

\[
Q_{\mathrm{random}}(N)=O(N)
\]

When every access touches a new block, I/O count is Θ(N). If multiple elements share a block, I/O drops to the number of distinct blocks accessed.

### 8.3. Tiled Scanning

If data is an n×n matrix and tiles are t×t, the number of tiles is approximately:

\[
\left\lceil\frac nt\right\rceil^2
\]

Each tile has t² elements. If the algorithm reads each tile once and processes the entire tile, total data read remains n² elements; ideal I/O count is near:

\[
\Theta\left(\frac{n^2}{b}\right)
\]

Blocking has greater value when each tile is reused many times, as in matrix multiplication or stencil processing, because it reduces reloading data.

### 8.4. Working Set and Cache Capacity

The working set is the set of data the algorithm needs to use over a time interval. If the working set fits in cache, repeated accesses can be served without re-reading from slower memory.

If the working set is significantly larger than cache, data can be evicted before reuse. This causes cache thrashing or increases block transfers.

A design rule is to choose tiles so that the total size of active data regions does not exceed the cache portion available to them. One should not consider only one tile's size if the algorithm simultaneously holds multiple tiles and buffers.

### 8.5. I/O Bound and CPU Time Bound

Total real runtime can be modeled conceptually as:

\[
T\approx T_{\mathrm{CPU}}+Q\cdot t_{\mathrm{transfer}}
\]

where Q is the number of block transfers and t_transfer is the average cost of one transfer at the level under consideration. This is a simple model; modern systems can overlap computation and I/O, so the two components do not always add linearly.

Even so, the model helps identify the bottleneck: CPU-bound, memory-bandwidth-bound, or I/O-bound.

## 9. Practical Example: Matrix Traversal and Image Processing

Suppose a grayscale image has height h, width w, and each pixel takes one byte. Data is stored row-major.

### 9.1. Local Filter

A 3×3 filter computes an output pixel from its neighborhood. If traversing pixel by pixel along rows and reading neighboring rows, accessed data lies in nearby regions. Several rows can be reused across many consecutive pixels.

If each pixel were processed by re-reading nine pixels from memory without cache, logical reads would be around 9hw. Yet actual I/Os can be much lower because neighboring pixels lie in the same cache line and are reused.

### 9.2. Image Tiling

Divide the image into t×t tiles. To process a tile, a boundary halo region of width equal to the filter radius is needed. For a 3×3 filter, a t×t tile needs an input region of approximately (t+2)×(t+2).

If the tile and halo fit in cache, the algorithm processes pixels inside the tile before moving to the next tile. This increases data reuse and reduces repeated reads.

### 9.3. Boundary Tiles and Correctness

At image boundaries, neighborhoods may extend out of range. A policy must be defined:
- Skip boundary pixels.
- Zero-pad.
- Replicate boundary pixels.
- Reflect image region.

Layout optimization must not alter algorithm semantics. Each tile must produce the exact corresponding output portion and handle halo regions consistently.

## 10. Hardware Factors Affecting Locality

### 10.1. Cache Lines and Prefetching

CPUs usually load fixed-size cache lines. Sequential access helps hardware predict the next address and prefetch data. Pointer-chasing access is harder to predict because the next address depends on the value of the current node.

### 10.2. TLB and Memory Pages

The TLB caches virtual-to-physical address translations for recently used pages. Scattered access across many pages can cause TLB misses even when cache lines from some pages still contain useful data.

A compact layout can reduce the number of pages touched, though page size, huge pages, and operating system behavior also affect results.

### 10.3. False Sharing

In multithreaded programs, two threads may update different variables residing on the same cache line. Cache coherence can ping-pong the line between cores; this phenomenon is called false sharing.

Padding or separating data regions per thread can reduce false sharing, but increases memory usage and can reduce data density.

### 10.4. Alignment

Aligning data to cache line or vector boundaries can reduce accesses crossing boundaries and support vectorization. However, excessive padding increases footprint and can cause fewer elements to fit in cache.

### 10.5. NUMA

On NUMA systems, memory access latency depends on the processing node and the node holding the physical page. A good layout needs to consider both in-cache locality and socket- or node-level locality. Allocating data near the consuming thread usually helps reduce remote memory accesses.

## 11. Process for Choosing and Evaluating a Layout

When designing a layout for an algorithm, one can follow these steps:

1. **Identify the workload:** which operations are most frequent and which fields or data regions are accessed?
2. **Identify sizes:** element count, record size, dimensions, and total footprint.
3. **Choose the memory model:** cache line, memory page, I/O block, or distributed memory.
4. **Describe the access pattern:** sequential, strided, random, tree-based, or region-based.
5. **Measure locality:** cache misses, TLB misses, block I/O, working set, and reuse level.
6. **Choose a base layout:** contiguous array, AoS, SoA, or pointer structure.
7. **Try blocking:** choose tiles so active regions coexist in cache.
8. **Try recursive layout:** when workload divides into subregions across multiple scales.
9. **Preserve correctness:** check tile boundaries, ordering, aliasing, and concurrent updates.
10. **Separate conversion cost:** if converting from a source layout to a target layout, include conversion time and memory.
11. **Use representative benchmarks:** use data and access patterns close to real workloads, not only easy sequential data.
12. **Report multiple metrics:** runtime, I/O, cache misses, bandwidth, memory, and tile sizes.

### 11.1. Layout Conversion Cost

Converting from row-major to a tiled or SoA layout may require reading and writing all data. With N elements stored contiguously, conversion usually has time bound Ω(N) and I/O count Θ(N/b) if read/written sequentially.

If run only once, conversion cost may outweigh the benefit. If the new layout is used for many passes, conversion cost can be amortized across runs.

Let C_convert be the conversion cost, C_old be the per-pass cost with the old layout, and C_new be the per-pass cost with the new layout. After r passes, changing layout is beneficial when:

\[
C_{\mathrm{convert}}+rC_{\mathrm{new}}<rC_{\mathrm{old}}
\]

If C_old > C_new, the break-even number of passes is:

\[
r>\frac{C_{\mathrm{convert}}}{C_{\mathrm{old}}-C_{\mathrm{new}}}
\]

This formula assumes stable workload and per-pass costs. It helps decide whether to preprocess data.

### 11.2. Fair Benchmarking

- Use the same input data and produce the same required result.
- Measure conversion time and processing time separately.
- Run multiple times and report medians or percentiles.
- Keep compiler, flags, runtime, and hardware identical.
- Warm up or flush caches appropriately for the measurement goal.
- Do not compare an in-cache run against a disk-read run without stating so clearly.
- Record cache, block, and tile sizes and data allocation details whenever possible.

## 12. Common Mistakes

**Counting only CPU operations.** Two algorithms with the same Θ(n) can have vastly different cache misses and I/Os.

**Assuming every indexed access is O(1) in practice.** O(1) in the RAM model does not tell how many blocks must be loaded.

**Using row-major yet traversing by column.** Large strides can degrade locality.

**Choosing tiles based on only one array.** The algorithm may simultaneously need tiles of A, B, C, and buffers; total working set determines whether tiles fit in cache.

**Assuming blocking always improves performance.** If data is read once sequentially, tiling may only add overhead.

**Confusing cache-aware and cache-oblivious.** Traditional blocking uses tile sizes chosen for cache; cache-oblivious recursive layouts do not need to know M and b at runtime.

**Claiming recursive layouts are always better than row-major.** Row-wise access can favor row-major; recursive layouts suit workloads splitting regions and reusing across multiple scales.

**Ignoring conversion cost.** A new layout may be faster per pass yet require an O(N) conversion.

**Ignoring false sharing and NUMA.** Locality across threads and sockets can strongly affect performance.

**Forgetting boundary tiles and halos.** Memory optimization must not corrupt boundary results.

**Unrepresentative benchmarks.** A layout can look good on sequential scans yet perform poorly on random queries or updates.

**Reporting only total time.** Without cache misses, I/O, and bandwidth, it is hard to see why a layout improved performance.

## 13. Self-Check Exercises

**Exercise 1.** In the I/O model, internal memory holds M elements and a block holds b elements. How many I/Os does one sequential scan of N consecutive elements require?

**Exercise 2.** Why can strided array access have a higher I/O count than sequential scanning even when element read counts are equal?

**Exercise 3.** Distinguish AoS and SoA. Which workload does each suit?

**Exercise 4.** For a row-major matrix, which loop order provides good locality when scanning the entire matrix?

**Exercise 5.** Why can matrix transposition benefit from blocking?

**Exercise 6.** If an algorithm simultaneously needs three t×t tiles in a cache of capacity M elements, what simple condition should be considered when choosing t?

**Exercise 7.** Distinguish cache-aware blocking and cache-oblivious layout.

**Exercise 8.** A recursive layout for trees aims to reduce which cost?

**Exercise 9.** Why are the van Emde Boas layout and a B-tree not the same concept?

**Exercise 10.** When can layout conversion cost be recouped by subsequent processing passes?

**Exercise 11.** What is false sharing and one way to reduce it?

**Exercise 12.** Name four metrics that should be recorded when benchmarking a memory layout.

### Answer Hints

1. \(\Theta(1+N/b)\) I/Os when reading sequentially.
2. Because each access may touch a different block or page, reducing the number of useful elements per load.
3. AoS places fields of a record adjacent, suitable when using many fields together; SoA places each field in a separate array, suitable when scanning one field or vectorizing per field.
4. For row-major, outer loop over rows and inner loop over columns to read consecutive elements.
5. Tiles keep small regions of source and destination matrices close in cache, reducing large-stride accesses and reusing blocks.
6. Total capacity of three tiles, roughly \(3t^2\) elements plus buffers, must not exceed the portion of M available to them; auxiliary data sizes must be considered.
7. Cache-aware chooses tiles based on cache size; cache-oblivious uses recursive partitioning without needing M,b at runtime.
8. Reducing the number of blocks that must be loaded when accessing a subtree or following a search path.
9. vEB mainly changes the node storage order of a tree; B-trees change the node structure to hold many keys and reduce tree height.
10. When the number of passes using the new layout is large enough that total per-pass savings exceed the initial conversion cost.
11. Two threads updating different variables on the same cache line cause the line to ping-pong back and forth; padding or separating per-thread data regions can reduce this phenomenon.
12. Runtime, cache misses, TLB misses, I/O count, bandwidth, peak memory, or allocation counts.

## Conclusion

Data layout determines how an algorithm exploits caches, memory pages, and I/O blocks. Contiguous arrays support sequential scans; AoS and SoA suit different field-access patterns; blocking keeps small working regions in cache; recursive layouts can maintain locality across multiple scales and support region-splitting or tree-traversal algorithms.

There is no optimal layout for every workload. Identify the access pattern, working set size, and memory level to optimize; then choose the appropriate contiguous order, tiling, or recursive structure. When evaluating, separate CPU operation counts from cache misses and I/Os, include layout conversion cost, and use representative benchmarks to confirm gains on real systems.
