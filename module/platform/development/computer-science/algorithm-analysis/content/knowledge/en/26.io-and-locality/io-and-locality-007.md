# Cache-aware and cache-oblivious algorithms

## Cache-Aware and Cache-Oblivious Algorithms

A **cache-aware** algorithm uses information about the capacity and block size of a fast memory level to choose how to partition data, tile sizes, or the number of processing streams. A **cache-oblivious** algorithm is designed without needing to know those parameters in advance; it typically uses recursion and data decomposition to naturally produce working regions that fit multiple memory levels.

Both approaches share one goal: reducing how often data must move between memory levels. In the ideal-cache model, cache capacity is \(M\) elements, each cache line holds \(B\) elements, and cost is measured by the number of cache misses. A good algorithm needs to exploit spatial and temporal locality so that each loaded block can serve many operations.

For example, multiplying two matrices of size n has \(O(n^3)\) arithmetic operations. If executed with an unsuitable access order, the program may reload many cache lines. Partitioning the matrices into tiles that fit in cache reduces data transfers. A cache-aware algorithm chooses the tile size based on M; a cache-oblivious algorithm can recursively divide the matrices without using M or B in the code.

This lesson belongs to the **I/O and Locality** chapter of the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module. The module analyzes correctness, time, and space using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also examines lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. Cache optimization bridges algorithm analysis and how data actually moves across registers, cache, RAM, and external memory.

After this lesson, learners can:

- Distinguish cache-aware and cache-oblivious algorithms.
- Describe the ideal-cache model with capacity M and block size B.
- Explain cache misses and cache complexity.
- Analyze spatial and temporal locality.
- Choose tile sizes for cache-aware algorithms.
- Explain how recursion creates suitable working regions in cache-oblivious algorithms.
- Analyze matrix multiplication and matrix transposition via block partitioning.
- Understand cache miss bounds for basic matrix algorithms.
- Recognize the tall-cache assumption and the role of replacement policies.
- Compare the advantages, limitations, and implementation costs of both approaches.
- Evaluate performance across multiple cache levels through analysis and empirical measurement.

## 1. Why Care About Caches?

Processors are typically much faster than main memory. To bridge the speed gap, computers use multiple cache levels holding data blocks accessed recently or likely to be used again soon.

When a program requests an address:

- If the data is already in cache, it is a cache hit.
- If the data is absent, it is a cache miss; the system must load the cache line containing that address from a lower level.
- When the cache is full, a line may be evicted to make room for the new line.

An arithmetic operation may take only a few cycles, whereas accessing a lower memory level takes much longer. Therefore, access order and data organization have a major impact on runtime.

### 1.1. Array Traversal Example

Suppose array A has N consecutive elements in memory and each cache line holds B elements. Traversing in index order:

    for i = 0 .. N-1:
        process(A[i])

Upon loading a cache line, the program can process B consecutive elements before needing the next line. The number of cache misses due to reading data is approximately:

\[
Q(N)=\Theta(1+N/B)
\]

If the program accesses one element in each cache line in random order, every access can cause a miss. In that case, the number of misses can grow to \(\Theta(N)\), even though the number of element accesses remains N.

### 1.2. Spatial Locality

Spatial locality means that nearby addresses tend to be accessed within a short time of each other.

Cache lines exploit this property by loading an entire group of B elements when the program requests just one address. Scanning an array, traversing consecutive rows in a row-major matrix, and processing adjacent records usually exhibit good spatial locality.

### 1.3. Temporal Locality

Temporal locality is the likelihood of reusing recently accessed data. If a block is read and reused many times before being evicted, subsequent uses can be cache hits.

For example, in matrix multiplication, a tile of matrix A can be used for many multiplications with tiles of B. Keeping that tile in cache throughout a computation segment avoids reloading it.

### 1.4. Cache Misses Differ from CPU Operations

Two programs may perform the same \(O(n^3)\) multiplications and additions yet incur different numbers of cache misses. Full runtime analysis needs to consider at least:

- Number of CPU operations.
- Number of block transfers or cache misses.
- Cost of each memory level.
- Auxiliary memory and temporary data.
- Parallelism level and resource contention.

## 2. The Ideal-Cache Model

The ideal-cache model abstracts a single cache level and the lower memory beneath it.

We use two parameters:

- \(M\): cache capacity, measured in elements or machine words.
- \(B\): number of elements in a cache line.

Suppose the cache holds at most M elements. When a cache miss occurs, the system loads a line of B elements. One line transfer is counted as one cache miss in the model.

### 2.1. Cache Complexity

Notation:

\[
Q(N;M,B)
\]

is the number of cache misses of an algorithm on an input of size N when the cache has capacity M and line size B.

Crucially, \(Q\) is a function of both the algorithm and the memory parameters. A cache-oblivious algorithm does not use M and B in code, yet we still analyze Q in terms of those parameters to predict behavior on real caches.

### 2.2. Ideal Replacement Policy

The ideal-cache model usually assumes:

- The cache is fully associative: a data line can be placed into any cache slot.
- When replacement is needed, the ideal policy chooses the line whose eviction causes the fewest future misses.
- Data is transferred in blocks of B elements.
- The CPU operates directly only on data currently in cache.

The optimal replacement assumption makes the model convenient for analysis. Real caches may use LRU, pseudo-LRU, or other policies, with set-associative structures and mapping constraints. Therefore, a bound in the ideal-cache model must be understood in its proper model before applying it to specific hardware.

### 2.3. The Tall-Cache Condition

Many cache-oblivious results use the assumption:

\[
\boxed{M=\Omega(B^2)}
\]

This condition is called tall-cache. It states that the cache is large enough relative to the square of the cache line size.

One interpretation is:

\[
\sqrt M=\Omega(B)
\]

Thus, a tile of side length around \(\sqrt M\) is large enough to hold at least a significant number of lines along each dimension. The tall-cache assumption helps block-partitioning proofs for matrices and sorting achieve the desired I/O bounds.

Not every algorithm or every theorem requires tall-cache. When using a specific bound, one must state the accompanying conditions clearly.

### 2.4. Cache Complexity and Runtime

If an algorithm has W CPU operations and Q cache misses, a simple runtime model has the form:

\[
T\approx \alpha W+\beta Q
\]

where \(\alpha\) represents average computation cost and \(\beta\) represents block transfer cost. On real machines, \(\alpha\) and \(\beta\) are not strictly fixed constants: they depend on instruction type, cache level, parallelism, prefetching, and system factors.

The formula only helps separate two cost sources. It does not replace hardware measurement.

## 3. Cache-Aware and Cache-Oblivious Algorithms

### 3.1. Cache-Aware

A cache-aware algorithm knows or is configured according to parameters such as:

- Cache capacity M.
- Cache line size B.
- Number of cache levels.
- Usable buffer sizes.
- Data sizes and representation types.

It selects block sizes, tiles, or stream counts so that needed data is retained in the fast memory level.

Example: choose tile side t so that three \(t\times t\) matrix tiles can fit in cache simultaneously:

\[
3t^2\le M
\]

From this choose:

\[
t=\Theta(\sqrt M)
\]

with a safety factor to leave room for the stack, other data, and auxiliary structures.

### 3.2. Cache-Oblivious

A cache-oblivious algorithm does not need to know M or B in its code. It typically:

- Divides the problem into smaller subproblems.
- Processes recursively in an order with locality.
- Continues dividing down to a base case.
- Lets the cache naturally retain heavily used data regions.

Once subproblem size shrinks small enough to fit in cache, all data of the subproblem can be reused without reloading from a lower level.

A good cache-oblivious algorithm can adapt to many different cache sizes without recompiling with a specific tile size for each machine.

### 3.3. Direct Comparison

| Criterion | Cache-aware | Cache-oblivious |
|---|---|---|
| Knows M and B | Yes, or uses corresponding configuration | Not used directly in the algorithm |
| Choosing tile size | Computed from cache parameters | Arises naturally through recursion |
| Tuning for specific hardware | Can be tuned very tightly | Usually less configuration-dependent |
| Multiple cache levels | May require multiple tiling levels | Recursion can naturally generate multiple size scales |
| Implementation complexity | Can be simple with blocked loops | Recursion and processing order can be complex |
| Risk | Misconfigured when moving to another machine | Constant factors and recursion overhead can be high |

Cache-oblivious does not mean the algorithm ignores memory. It means the algorithm code does not need to know the parameters M and B. Performance analysis still depends on them.

### 3.4. Relationship to External-Memory Algorithms

External-memory algorithms are usually explicitly designed around M and B, because they need to optimize block transfers between RAM and disk. This is the cache-aware approach at the storage tier.

Cache-oblivious algorithms extend block-level optimization to algorithms not given the parameters of each level. The same algorithm can be analyzed at L1, L2, L3 cache, or RAM by substituting the corresponding M and B.

## 4. Blocking in Matrix Multiplication

Multiplying two square matrices A and B of size n produces matrix C:

\[
C_{ij}=\sum_{k=0}^{n-1}A_{ik}B_{kj}
\]

The number of arithmetic operations is \(\Theta(n^3)\). However, how the three nested loops traverse the matrices strongly affects cache misses.

### 4.1. Row and Column Access

If matrices are stored in row-major order, consecutive elements in a row lie near each other in memory.

When traversing a row of A, access is sequential. However, in the term \(B_{kj}\), if j is fixed and k increases, we traverse a column of B. Consecutive elements along k are separated by one row, which can cause many cache misses.

An unsuitable loop order can load a cache line only to use one element and discard the rest.

### 4.2. The Tiling Idea

Divide A, B, and C into tiles of size \(t\times t\). Each tile is a sub-region contiguous along rows and columns.

Instead of computing each element of C by continually accessing large matrices, we process one tile of C using corresponding tiles of A and B. If the needed tiles reside in cache together, many operations can reuse data before eviction.

### 4.3. Choosing Cache-Aware Tile Size

One tile update step needs three regions:

- Tile A: \(t^2\) elements.
- Tile B: \(t^2\) elements.
- Tile C: \(t^2\) elements.

For all three regions to fit in cache, use the condition:

\[
3t^2\le M
\]

It follows that:

\[
t\le \sqrt{M/3}
\]

In practice, t is typically chosen as a multiple of B or a size aligned with cache lines, SIMD, and data layout, while leaving part of the cache for the stack and other data.

### 4.4. Pseudocode for Tiled Matrix Multiplication

    blocked-multiply(A, B, C, n, t):
        initialize C to 0

        for ii = 0; ii < n; ii += t:
            for jj = 0; jj < n; jj += t:
                keep tile C[ii:ii+t, jj:jj+t] in cache

                for kk = 0; kk < n; kk += t:
                    load tile A[ii:ii+t, kk:kk+t]
                    load tile B[kk:kk+t, jj:jj+t]
                    update tile C:
                        C_tile += A_tile * B_tile

                write tile C to lower memory

    Boundary tiles use smaller sizes if n is not divisible by t.

### 4.5. Cache Miss Analysis

Choose \(t=\Theta(\sqrt M)\). A tile has \(\Theta(t^2)\) elements and requires \(\Theta(t^2/B)\) cache lines to load.

For classical multiplication, total cache misses have the bound:

\[
\boxed{
Q(n;M,B)=
O\left(
\frac{n^3}{B\sqrt M}+\frac{n^2}{B}
\right)
}
\]

The \(n^2/B\) term reflects the cost of reading and writing input and output data at least according to matrix size. The \(n^3/(B\sqrt M)\) term reflects data having to be reloaded across many multiplication tiles.

This bound assumes dense matrices, fixed-size elements, and a cache large enough under standard assumptions, usually including tall-cache. It describes cache misses, not CPU operation counts; arithmetic work remains \(\Theta(n^3)\).

## 5. Matrix Transposition and Locality

Transposing matrix A into B satisfies:

\[
B_{ji}=A_{ij}
\]

Each element needs to be read and written only once. In operation count, the algorithm can be \(\Theta(n^2)\). Yet the write order can cause many cache misses.

### 5.1. Direct Transposition

With row-major matrices, the loop:

    for i = 0 .. n-1:
        for j = 0 .. n-1:
            B[j][i] = A[i][j]

reads A by row, quite sequentially. However, it writes B by column: as j increases, addresses B[j][i] are separated by one row. If n is large, each write can touch a different cache line.

### 5.2. Cache-Aware Tiled Transposition

Divide the matrix into \(t\times t\) tiles. For each input tile, read its elements in contiguous order and write them into the corresponding tile in B.

If the input tile and output tile reside in cache together, the internal transpose operation does not need to reload lines from lower memory.

Choose t so that two tiles fit in cache together:

\[
2t^2\le M
\]

so one can choose \(t=\Theta(\sqrt M)\), with an appropriate constant factor.

### 5.3. Cache Miss Bound

Each element is read and written once, so the lower bound is \(\Omega(n^2/B)\). Tiling achieves:

\[
\boxed{Q(n;M,B)=\Theta(1+n^2/B)}
\]

in the ideal-cache model under suitable conditions. This is the optimal bound for the amount of input and output data that must be transferred.

### 5.4. When Is Tiling Useful?

Tiling is especially useful when:

- Data is larger than cache.
- Access along one dimension is sequential while the other dimension has a large stride.
- A tile is used many times before moving to another tile.
- Tiles fit in cache and reduce access conflicts.
- The algorithm can finish processing a local data region completely.

## 6. Recursion in Cache-Oblivious Algorithms

Recursion can create shrinking working regions without choosing M and B.

General idea:

1. Divide a problem of size n into subproblems.
2. Order recursive calls to finish processing one data region completely before moving to another.
3. Continue dividing down to a base case.
4. Once a subproblem is small enough to fit in cache, operations within it can reuse data.

The critical point is the recursive processing order. Merely splitting a problem into small parts does not guarantee cache-oblivious efficiency; accesses must be organized so that data parts needed together are processed close in time.

### 6.1. Choosing the Base Case

An implementation may stop at a fixed size to reduce recursion overhead. This threshold should not be chosen by reading M or B if strict cache-obliviousness is to be preserved.

One can recurse down to a very small size or use a constant independent of cache configuration. In practice, libraries may use multiple tuned thresholds; when doing so, one must clearly describe which part of the implementation remains cache-oblivious and which part is hardware-tuned.

### 6.2. Analyzing by Cache Size Even Though the Algorithm Is Unaware of Cache

When analyzing, we still introduce M and B. Consider a subproblem size s at which the needed data fits in cache. We partition the recursion tree into:

- Nodes larger than the cache-fitting threshold.
- Subtrees whose working regions are small enough to be processed with minimal reloading.

Recursion generates regions at many size scales. Therefore, a single execution can exploit caches at multiple levels without knowing each level's size in advance.

## 7. Cache-Oblivious Matrix Transposition

Consider a square matrix A of size n and destination matrix B. The recursive algorithm divides the matrix into four quadrants:

\[
A=
\begin{bmatrix}
A_{11}&A_{12}\\
A_{21}&A_{22}
\end{bmatrix}
\]

We need to produce:

\[
B=
\begin{bmatrix}
A_{11}^{T}&A_{21}^{T}\\
A_{12}^{T}&A_{22}^{T}
\end{bmatrix}
\]

Therefore:

- Transpose \(A_{11}\) into \(B_{11}\).
- Transpose \(A_{12}\) into \(B_{21}\).
- Transpose \(A_{21}\) into \(B_{12}\).
- Transpose \(A_{22}\) into \(B_{22}\).

### 7.1. Pseudocode

    transpose-recursive(A, B, rowA, colA, rowB, colB, n):
        if n is small enough:
            directly transpose the subregion
            return

        divide regions A and B into four quadrants

        transpose-recursive(A11, B11)
        transpose-recursive(A12, B21)
        transpose-recursive(A21, B12)
        transpose-recursive(A22, B22)

Subregion dimensions halve roughly along each dimension. The algorithm does not need to read M or B to pick a tile size.

### 7.2. Cache Miss Analysis

When a subregion has side length around \(\sqrt M\), the source data and corresponding destination region can fit in cache together if the constant factor is chosen small enough.

Such a region holds \(\Theta(M)\) elements and requires \(\Theta(M/B)\) block transfers. The number of base-level regions is on the order of \(\Theta(n^2/M)\).

Multiplying the two quantities:

\[
\frac{n^2}{M}\cdot\frac MB
=\frac{n^2}{B}
\]

Thus, under the tall-cache assumption and the ideal-cache model, the recursive transposition algorithm has:

\[
\boxed{Q(n;M,B)=O(1+n^2/B)}
\]

This is the optimal bound for the amount of data that must be read and written.

### 7.3. Significance

The recursive algorithm does not know M, yet when a subregion becomes small enough, it naturally becomes a cache-fitting tile. When moved to another cache with a different M or B, the matching region size also shifts naturally inside the recursion tree.

## 8. Cache-Oblivious Matrix Multiplication

Matrix multiplication can be divided recursively into quadrants. For matrices of size n, divide A, B, and C into blocks of side n/2.

Each block of C is computed as the sum of two submatrix multiplications. For example:

\[
C_{11}=A_{11}B_{11}+A_{12}B_{21}
\]

Similarly for the remaining three blocks. In total there are eight submatrix multiplications of size n/2 and matrix additions.

### 8.1. Work Recurrence

The number of operations satisfies:

\[
W(n)=8W(n/2)+\Theta(n^2)
\]

By the Master Theorem:

\[
W(n)=\Theta(n^3)
\]

This remains the classical matrix multiplication algorithm in operation count, changing only the data access order.

### 8.2. Cache Miss Analysis

When the subblock size drops to around \(\sqrt M\), the three blocks needed for a sub-multiplication fit in cache. Each sub-multiplication at this level processes data of size M and incurs I/O cost around \(M/B\).

The number of subproblems at side length \(\sqrt M\) is on the order of:

\[
\left(\frac{n}{\sqrt M}\right)^3
\]

Therefore, the cache miss portion is on the order of:

\[
\left(\frac{n}{\sqrt M}\right)^3\frac MB
=
\frac{n^3}{B\sqrt M}
\]

Adding the cost of reading and writing the matrices:

\[
\boxed{
Q(n;M,B)=
O\left(
\frac{n^3}{B\sqrt M}+\frac{n^2}{B}
\right)
}
\]

This result is understood in the ideal-cache model under standard assumptions, including the tall-cache condition. The algorithm does not need to know M or B; those parameters appear only in the proof.

### 8.3. Comparison with Non-Blocked Matrix Multiplication

The same \(\Theta(n^3)\) operation count, yet the recursive algorithm can reduce data loads by completing subproblems whose working regions fit in cache. This is a clear example showing that cache complexity and work complexity are two distinct quantities.

## 9. Cache-Oblivious Sorting

Cache-oblivious sorting is another application of recursive decomposition. A simple algorithm like recursive mergesort splits data into two halves and merges them. It has better locality than many random-access sorts, yet its I/O bound is not necessarily optimal in M/B if only standard two-way merging is used.

**Funnel sort** is a cache-oblivious design using buffered recursive merging structures to merge multiple sequences without hardcoding M and B.

In the ideal-cache model and under standard assumptions, funnel sort achieves the bound:

\[
\boxed{
Q(N;M,B)=
O\left(
\frac NB\log_{M/B}\frac NB
\right)
}
\]

This bound matches the optimal order of external-memory comparison sorting.

One should not infer that every recursive mergesort achieves that bound. Multiway merging structure and buffer organization are essential parts of funnel sort's design.

## 10. Data Layout Also Matters

Cache-obliviousness is not solely about using recursion in the algorithm. How data is laid out in memory can determine which elements are loaded in the same cache line.

### 10.1. Row-Major and Column-Major

In row-major matrices, elements in the same row are contiguous. In column-major, elements in the same column are contiguous.

An algorithm traversing by row may perform well in row-major but poorly in column-major. Thus, when analyzing cache misses, data layout must be clearly specified.

### 10.2. van Emde Boas Layout

A balanced search tree can be stored in recursive van Emde Boas order: split the tree into an upper portion and subtrees, then store the parts recursively.

This layout helps subtree regions stay close together in memory across multiple block sizes. It is an example of a cache-oblivious layout for static tree structures.

### 10.3. Arrays, Pointers, and Linked Structures

A linked list may have to follow pointers to scattered nodes. Each step forward can cause a cache miss if the next node is not nearby.

Contiguous arrays usually have better spatial locality during sequential traversal. However, linked structures may suit workloads focused on updates or insertions/deletions. Update cost, node size, and access pattern must all be evaluated.

## 11. Multiple Cache Levels

Modern computers have multiple cache levels, each with different capacity and line size:

    Registers
       |
    L1 cache
       |
    L2 cache
       |
    L3 cache
       |
    RAM
       |
    SSD / disk

Each level can be modeled with a parameter pair \((M_i,B_i)\).

### 11.1. Multi-Level Cache-Aware Algorithms

A cache-aware algorithm can choose multiple tiling levels:

- Small tiles to fit L1.
- Larger tiles to fit L2.
- Larger blocks to utilize L3 or RAM.

Choosing sizes must account for input data, output data, buffers, and other running threads.

### 11.2. Multi-Level Cache-Oblivious Algorithms

A cache-oblivious algorithm can use the same recursive decomposition for all levels. When a subproblem is small enough for L1, it utilizes L1; when a larger region fits L2, it utilizes L2; and similarly for lower levels.

This is a major advantage: there is no need to write a separate version for each cache capacity.

### 11.3. Conditions for Guarantees

Cache-oblivious optimality results usually rely on ideal-cache and tall-cache assumptions at the analyzed level. Real hardware has set-associative caches, replacement policies, prefetchers, and cache sharing across cores. Therefore, theoretical bounds must be verified through measurement.

## 12. Comparing Implementation Trade-Offs

### 12.1. When to Use Cache-Aware

Cache-aware is suitable when:

- Target hardware is known and relatively stable.
- M, B, and cache configuration can be measured.
- One computational kernel dominates runtime.
- Tight control over tiles, vectorization, or buffers is needed.
- Per-platform tuning and testing are feasible.

### 12.2. When to Use Cache-Oblivious

Cache-oblivious is suitable when:

- Software must run across many different machines.
- Multiple memory hierarchy levels exist with varying sizes.
- Dependency on a fixed tile size is undesirable.
- The problem decomposes naturally via recursion.
- Recursion overhead is acceptable or can be reduced with implementation techniques.

### 12.3. Neither Choice Is Universally Better

Cache-aware can be faster through machine-specific tuning. Cache-oblivious can adapt better when moving to another machine. However, a cache-oblivious algorithm may have large constant factors, while a well-tuned cache-aware algorithm can achieve higher real-world performance.

One must measure on target workloads and hardware while keeping comparison conditions consistent.

## 13. Empirically Measuring Cache Behavior

Asymptotic analysis shows trends as data grows, but does not capture all hardware details. A good experiment should measure both time and memory behavior.

### 13.1. Quantities to Measure

- Wall-clock time.
- CPU time.
- Cache misses at L1, L2, and LLC if hardware counters support them.
- Cache lines or bytes read and written.
- Cache hit rate.
- Allocation counts and temporary memory volume.
- Input size and data layout.
- Thread count and cache contention level.

### 13.2. Benchmark Design

To compare cache-aware and cache-oblivious:

1. Use the same input data and compute the same result.
2. Verify output correctness.
3. Run on the same machine and same configuration.
4. Test multiple input sizes, both smaller and larger than each cache level.
5. Warm up data or control cache state using a consistent procedure.
6. Run multiple repetitions and report medians or percentiles.
7. Separately measure initialization, allocation, and copying costs if significant.
8. Report compiler, flags, architecture, and thread count.

### 13.3. Recognizing the Working Set

The working set is the set of data that a computation segment needs to access frequently. If the working set fits in cache, misses can drop sharply. If it exceeds cache capacity, data can be replaced before reuse.

Tiling attempts to make a loop's working set fit in cache. Cache-oblivious recursion attempts to create subproblems with shrinking working sets.

### 13.4. Caution with Cache Warm-Up

If the first run reads data from RAM or disk while subsequent runs hit cache, timings can differ significantly. One must decide whether the benchmark measures:

- Cold-cache: data not yet in cache.
- Warm-cache: data previously accessed.
- Steady-state: system running repeatedly in steady state.

Results from different states must not be mixed without explicit disclosure.

## 14. Limitations of the Ideal-Cache Model

The ideal model is helpful for proofs, but does not reflect every factor:

- Real caches may not be fully associative.
- Replacement policies are not strictly optimal.
- Cache lines may be loaded by hardware prefetching.
- Writes can cause write allocate or write-back traffic.
- Multiple cores may share a cache.
- TLB misses and page faults are separate costs.
- Data may be fragmented or unaligned.
- Compilers may reorder accesses or vectorize loops.
- Hardware may have NUMA with memory access costs varying by location.

Thus, an algorithm with a good cache miss bound still requires benchmarking. Conversely, a fast benchmark result on one machine does not by itself prove a good theoretical bound.

## 15. Parallel Cache-Oblivious Algorithms

When running in parallel, threads may share caches or use private caches. Therefore, cache misses depend not only on data partitioning but also on work scheduling.

A parallel design must consider:

- Work: total operations.
- Span: length of the longest dependency path.
- Cache misses: number of block transfers.
- False sharing: two threads modifying different variables residing on the same cache line.
- Load balance and synchronization overhead.

Cache-obliviousness does not automatically solve false sharing or cache contention. When partitioning data across threads, one should avoid having multiple threads write to different regions within the same cache line whenever possible.

## 16. Design and Evaluation Process

When choosing between cache-aware and cache-oblivious, one can follow this process:

1. **Identify the memory level to optimize.** CPU cache, RAM/disk, or both.
2. **Identify data units.** Elements in M and B must share the same unit.
3. **Describe the access pattern.** Sequential, row-wise, column-wise, random, or reused.
4. **Estimate the working set.** Identify data that must coexist in cache.
5. **Choose a strategy.** Use tiling based on M,B or parameter-free recursive partitioning.
6. **Write work and cache miss bounds separately.** Do not confuse operation counts with block transfers.
7. **Check assumptions.** State ideal-cache, tall-cache, and data layout.
8. **Handle boundary sizes.** Ensure final tiles and non-power-of-two sizes are handled properly.
9. **Benchmark across multiple sizes.** Measure both below and above cache capacities.
10. **Verify correctness.** Compare outputs against a standard calculation.
11. **Evaluate across platforms.** Especially when claiming algorithm portability.
12. **Report trade-offs.** Include runtime, cache misses, auxiliary memory, and implementation complexity.

## 17. Common Mistakes

1. **Equating cache-aware with cache-oblivious.** A cache-aware algorithm selects parameters from M,B; cache-oblivious does not use them in code.
2. **Claiming cache-oblivious needs no memory model.** Its analysis still uses M and B.
3. **Counting only CPU operations.** Cache misses or I/Os must also be analyzed.
4. **Choosing tiles too large.** Tiles and temporary data fail to fit in cache together, increasing evictions.
5. **Choosing tiles too small.** Loop overhead, indexing, and tile transitions increase.
6. **Ignoring matrix layout.** Row-major and column-major produce different access patterns.
7. **Thinking every recursive algorithm is cache-oblivious optimal.** Access order and subproblem structure determine cache complexity.
8. **Forgetting output data.** Transposition or matrix multiplication must account for writes.
9. **Treating ideal-cache bounds as real runtimes.** Benchmarking on real set-associative caches and replacement policies is required.
10. **Omitting tall-cache.** Some bounds require \(M=\Omega(B^2)\); the assumption must be stated.
11. **Confusing cache misses with page faults.** These are events at different hierarchy levels.
12. **Ignoring false sharing.** Multiple threads can contend over the same cache line even when writing distinct variables.
13. **Failing to control cache state during benchmarks.** Cold-cache and warm-cache can yield different results.
14. **Testing only one input size.** Multiple sizes are needed to observe when the working set exceeds cache.
15. **Assuming cache-oblivious is always faster.** Constant factors and recursion overhead can make it slower than a tuned cache-aware implementation.

## 18. Self-Check Exercises

### Exercise 1: Cache-Aware Definition

What makes an algorithm called cache-aware?

**Answer:**

The algorithm knows or is configured with memory parameters such as capacity M and block size B, and uses them to select tiles, blocks, or processing streams.

### Exercise 2: Cache-Oblivious Definition

Does a cache-oblivious algorithm use M and B in code to choose split sizes?

**Answer:**

No. It is designed without knowing M and B in advance, typically using recursion to produce working regions at multiple scales. Analysis still expresses cache misses in terms of M and B.

### Exercise 3: Cache Misses

If a cache line holds B elements and a program traverses N elements sequentially, what is the order of read misses?

**Answer:**

\[
\Theta(1+N/B)
\]

because each line supplies roughly B consecutive elements.

### Exercise 4: Tall-Cache

What is the commonly used tall-cache condition?

**Answer:**

\[
M=\Omega(B^2)
\]

This condition ensures block-partitioning proofs have enough capacity to hold the required data regions.

### Exercise 5: Tiling for Matrix Multiplication

If three \(t\times t\) tiles must be kept in cache together, what is the simple condition?

**Answer:**

\[
3t^2\le M
\]

so one can choose \(t=\Theta(\sqrt M)\) with an appropriate constant factor.

### Exercise 6: Work and Cache Misses

What is the asymptotic order of arithmetic operations in classical matrix multiplication?

**Answer:**

\[
\Theta(n^3)
\]

This operation count is distinct from the cache miss count.

### Exercise 7: Matrix Multiplication Cache Misses

State the typical cache miss bound of classical tiled or recursive matrix multiplication in the ideal-cache model.

**Answer:**

\[
O\left(\frac{n^3}{B\sqrt M}+\frac{n^2}{B}\right)
\]

under standard assumptions, including tall-cache.

### Exercise 8: Direct Transposition

For row-major matrices, why can a loop that reads A by row but writes B by column be inefficient?

**Answer:**

Writes to B are separated by a stride equal to one row length. Each write can touch a different cache line and fail to utilize multiple elements per line.

### Exercise 9: Tiled Transposition

If the source tile and destination tile must fit in cache together, what is the simple condition?

**Answer:**

\[
2t^2\le M
\]

since two \(t\times t\) tiles must be held, ignoring auxiliary space.

### Exercise 10: Transposition Bound

What cache miss bound can tiled transposition of an n×n matrix achieve?

**Answer:**

\[
\Theta(1+n^2/B)
\]

in the appropriate model and assumptions, since each element needs to be read and written once.

### Exercise 11: Cache-Oblivious Recursion

Why can recursive partitioning naturally adapt to multiple cache levels?

**Answer:**

The recursion tree creates subproblems at many sizes. Once a subregion is small enough to fit in a cache level, its operations can reuse data in that level without the algorithm knowing the cache size.

### Exercise 12: Not Every Mergesort Is I/O-Optimal

Why can one not conclude that every recursive mergesort achieves the optimal external sorting bound?

**Answer:**

Merging strategy and buffer organization determine block transfers. Funnel sort uses a special recursive multiway merging structure; ordinary two-way mergesort does not automatically achieve the same bound in M/B.

### Exercise 13: Multiple Cache Levels

Does a cache-oblivious algorithm need separate tiling code for L1, L2, and L3?

**Answer:**

No. A suitable recursive decomposition creates working regions at many scales; analysis substitutes the M and B of each level to evaluate performance.

### Exercise 14: False Sharing

Two threads writing to two different variables that lie in the same cache line can cause what issue?

**Answer:**

False sharing: cache coherence may continually transfer ownership of the cache line between cores, degrading performance even though the two threads do not write the same variable.

### Exercise 15: Empirical Measurement

Why is it necessary to measure both cache misses and runtime?

**Answer:**

Cache misses help explain data movement behavior; runtime additionally reflects CPU work, prefetching, cache policies, synchronization, and other hardware costs. Neither metric fully replaces the other.

### Exercise 16: Choosing an Approach

When software runs only on one fixed hardware platform and can be tuned to its cache, which approach may be suitable?

**Answer:**

Cache-aware may be suitable because tiles and buffers can be chosen according to actual M and B. However, benchmarking and correctness verification are still necessary.

## 19. Conclusion on Cache-Aware and Cache-Oblivious Algorithms

Cache-aware algorithms use information about cache capacity M and line size B to pick suitable tiles, blocks, or fan-in. Cache-oblivious algorithms do not use these parameters directly in code, typically relying on recursive decomposition to generate working regions at multiple scales. Both aim to reduce block transfers by exploiting spatial and temporal locality.

In matrix multiplication, blocking keeps three tiles in cache under \(3t^2\le M\), yielding the typical cache miss bound \(O(n^3/(B\sqrt M)+n^2/B)\). Tiled transposition achieves \(\Theta(1+n^2/B)\). Recursive cache-oblivious algorithms can achieve corresponding bounds in the ideal-cache model under conditions such as tall-cache. Funnel sort is an example of a cache-oblivious sorting design achieving the optimal I/O bound.

Theoretical models do not replace measurement. Real caches have replacement policies, prefetching, multiple cores, TLBs, and multiple memory tiers. When evaluating, report work, cache misses, runtime, auxiliary memory, and benchmark conditions separately. Choosing cache-aware versus cache-oblivious depends on deployment configuration, tuning feasibility, and the level of portability required across platforms.
