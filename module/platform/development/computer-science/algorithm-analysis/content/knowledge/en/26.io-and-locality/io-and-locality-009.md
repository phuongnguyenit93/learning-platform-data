# Working set size and cache hit rates

Two programs can perform the same number of operations yet have very different runtimes because they access data in different ways. One program repeatedly reusing a small data region can keep most data in cache. Another program scanning a large region or jumping among many addresses may frequently stall waiting for memory. To understand this difference, one must distinguish total dataset size from the size of the data subset actively used during a phase, and examine whether that active set fits the cache capacity.

The cache hit ratio indicates the fraction of accesses served at a cache level. The miss ratio indicates the remaining fraction that must go down to a slower memory level. These two quantities are tied to access patterns, cache size, cache line size, mapping scheme, and replacement policy. Therefore, knowing only total data bytes is not enough to predict performance.

This lesson belongs to the **I/O and Locality** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and space using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; while combining lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

## Learning Objectives

After this lesson, you can:

- Distinguish total dataset size from the working set of an execution phase.
- Describe cache lines, cache levels, and effective capacity.
- Compute hit ratio, miss ratio, and average memory access time.
- Explain the roles of temporal and spatial locality.
- Use reuse distance to understand when an access can hit in cache.
- Analyze examples of array scanning, matrix traversal, and hash table access.
- Design benchmarks that vary working set size and measure hits/misses in a controlled way.

## 1. Data Size and Working Set

### 1.1. Total Data Size

Let D be the total data size of the problem, measured in bytes or elements. D can be the size of a file, array, data table, graph, or database. D indicates how much data exists, not how much data the program is using at a single point in time.

For example, an application may store a 20 GB table on SSD yet at one moment process only a group of records totaling a few MB. Conversely, an algorithm may continually make random accesses across scattered regions of the entire table. Two workloads have the same D but different working sets.

### 1.2. Working Set

The working set is the set of data blocks that a program actually references within an observation window or during a computation phase. Let W(t, Δ) be the set of distinct blocks accessed in the most recent Δ references before time t:

~~~text
W(t, Δ) = {block x | x được tham chiếu trong cửa sổ Δ gần nhất}
~~~

Working set size can be measured in blocks, bytes, or pages. If each block has B bytes and the working set contains k distinct blocks, the represented size is kB bytes. In practice, blocks can have different sizes at different levels: cache lines, virtual memory pages, or storage blocks.

Parameter Δ specifies the observation window. Small Δ emphasizes hot data in a short segment; large Δ can span multiple phases and make the working set appear larger. Therefore, when stating a program has an 8 MB working set, one must specify which phase or which window.

### 1.3. Working Set Varies by Phase

A program usually has multiple phases:

1. Reading and parsing input.
2. Building data structures.
3. Executing queries or the main loop.
4. Writing output.

Each phase may use a different dataset. For example, an index-building phase may access nearly all data, whereas a query phase uses only a set of frequent keys and tree nodes. Evaluating the entire program with a single working set size can obscure differences between phases.

### Example

A table has 100 million records, averaging 64 bytes per record, giving a raw data size of about 6.4 GB. If a query needs only a subset of 50,000 records, the raw data actively used corresponds to about 3.2 MB. The 3.2 MB figure does not include indexes, pointers, metadata, and auxiliary blocks, yet it describes the query's active region better than 6.4 GB.

## 2. Caches and Memory Hierarchy Levels

Computer memory is organized into multiple levels with different capacities and latencies. A conceptual model:

~~~text
Thanh ghi CPU
    ↓
Cache L1
    ↓
Cache L2
    ↓
Cache L3 / LLC
    ↓
RAM
    ↓
SSD / đĩa / lưu trữ từ xa
~~~

Levels closer to the CPU are usually faster and smaller. Caches hold data lines predicted to be needed again, so the CPU does not have to access RAM for every read. RAM in turn can be backed by the operating system page cache and storage tier.

### 2.1. Cache Line

Caches typically transfer and store data in lines (cache lines), not independent individual bytes. Let B be the size of one cache line. When an instruction reads a byte in a line not yet in cache, hardware usually loads the entire line containing that byte.

For example, if B = 64 bytes and an array of 8-byte integers is traversed sequentially, one line can hold 8 consecutive elements. Once the line is loaded, remaining elements in the line can be read without loading additional lines from a lower level.

The B size in this example is illustrative; when measuring on a real machine, read the platform specifications or measure behavior rather than assuming every system has the same line size.

### 2.2. Cache Capacity

Let C be the cache capacity of one level and B be the line size. The maximum number of lines in the cache is:

~~~text
L = C / B
~~~

If C = 256 KiB and B = 64 bytes, the cache has 4,096 lines. However, a program does not necessarily get to use all of C for its own data alone. The cache also holds instructions, stack, other threads' data, and other active regions. Mapping structure and conflicts can also cause some lines to be evicted early.

Thus, having a working set smaller than C is a favorable indicator, not a guarantee that every access will hit in cache. One must examine the actual working set at each level, usable lines, associativity, and reference patterns.

### 2.3. Set-Mapped Caches and Associativity

A cache may map a memory line to a single slot (direct-mapped), to a group of slots (set-associative), or to any slot (fully associative). In a set-associative cache, each set has a fixed number of ways. Two different addresses can map to the same set; if the number of active lines in a set exceeds the number of ways, they can evict each other even if the total working set is smaller than cache capacity.

This explains conflict misses: the overall working set appears to fit in cache, yet address layout causes lines to compete within the same set. Increasing cache capacity may not fully solve this if mapping conflicts remain.

## 3. Hit Ratio and Miss Ratio

For a cache level, let H be the number of accesses served directly from that level and M be the number of accesses that missed, with total N = H+M. When computed over the same reference stream:

~~~text
hit_ratio  h = H / N
miss_ratio m = M / N = 1 - h
~~~

For example, out of 1,000,000 accesses, if 950,000 hit L1 and 50,000 miss L1, then:

~~~text
h_L1 = 0,95 = 95%
m_L1 = 0,05 = 5%
~~~

A higher hit ratio is usually better because more accesses are served at the fast level. However, hit ratio does not tell the full runtime story: a workload with 99% hits yet 1% very costly misses can still be slower than a workload with a lower hit ratio but a small miss penalty.

### 3.1. Conditional Hit Ratios at Each Level

With multiple cache levels, one must distinguish:

- L1 hit ratio: fraction of all requests served by L1.
- Conditional L2 hit ratio: fraction of requests that missed L1 and are served by L2.
- Conditional L3 hit ratio: fraction of requests that missed L1 and L2 and are served by L3.

If L1 has a 95% hit ratio, and L2 has an 80% hit ratio among requests reaching L2, then the fraction of original requests served by L2 is 5% × 80% = 4%. One must not directly add 95% and 80% because the two ratios have different denominators.

### 3.2. Types of Cache Misses

A common classification includes:

1. **Compulsory miss:** the first access to a line; the line has never been loaded before.
2. **Capacity miss:** the needed working set exceeds the effective capacity of the cache, causing lines to be evicted before reuse.
3. **Conflict miss:** lines compete for the same set or mapping slot.

In multicore systems there are also coherence misses or invalidations due to cache coherence protocols. A line may be invalidated because another core wrote to a shared data region. Hardware performance counters may classify misses according to manufacturer-specific definitions, so event definitions must be read before interpretation.


## 4. Average Memory Access Time

Hit ratio tells how often accesses hit, while average memory access time combines both hit time and miss cost.

For a single cache level, let:

- T_hit: time to serve a hit.
- T_miss: additional cost upon a miss to fetch data from the lower level.
- h: hit ratio; m = 1-h is the miss ratio.

The simple model for Average Memory Access Time (AMAT) is:

~~~text
AMAT = T_hit + m * T_miss
~~~

If T_hit = 4 ns, miss ratio m = 0.05, and miss penalty T_miss = 60 ns, we have:

~~~text
AMAT = 4 + 0,05 * 60 = 7 ns
~~~

This is a simple sequential model. Modern CPUs can overlap multiple accesses, execute out-of-order, or use prefetching, so total observed program time does not always equal AMAT multiplied by access count. Still, AMAT helps clarify the impact of hit ratio and miss penalty.

### 4.1. Multiple Cache Levels

With L1, L2, and RAM, let:

- T1: L1 lookup time.
- T2: L2 lookup cost upon missing L1.
- Tm: cost to fetch data from RAM upon missing L2.
- m1: L1 miss rate across all requests.
- m2: L2 miss rate among requests that reached L2.

When levels are accessed sequentially, the formula is:

~~~text
AMAT = T1 + m1 * (T2 + m2 * Tm)
~~~

For example, T1 = 4 ns, T2 = 12 ns, Tm = 80 ns, m1 = 0.05, and m2 = 0.20. Then:

~~~text
AMAT = 4 + 0,05 * (12 + 0,20 * 80)
      = 4 + 0,05 * 28
      = 5,4 ns
~~~

The fraction of requests served in RAM is m1*m2 = 0.01, or 1% of total requests. The fraction served by L2 is m1*(1-m2) = 0.04, or 4%. These rates are global rates; m2 originally is a conditional hit/miss rate on requests that missed L1.

### 4.2. When Is a High Hit Ratio Still Not Enough?

A RAM miss can be much more expensive than an L2 hit. Therefore, one must check which level incurs the miss penalty. In addition, a program may have a high hit ratio yet do little useful work per loaded line; or be bandwidth-bound when scanning large data. Examine latency, bytes transferred, miss counts, and work completed together.

## 5. Locality of Access

Caches are effective when access patterns exhibit locality. The two primary forms are temporal locality and spatial locality.

### 5.1. Temporal Locality

Temporal locality occurs when a data location is re-accessed within a short period of time. Examples:

- A counter variable updated on every loop iteration.
- The front element of a queue checked repeatedly.
- The root node and upper nodes of a search tree queried frequently.
- A small lookup table used repeatedly across many steps.

If the line remains in cache at the next access, that access can hit. The distance between reuses and cache capacity determine whether the line is still retained.

### 5.2. Spatial Locality

Spatial locality occurs when accessing a location makes nearby locations likely to be accessed soon. For example, traversing consecutive elements in an array typically makes good use of a cache line because many elements lie side by side.

Because the cache loads the whole line, one miss can serve several subsequent accesses. If a program uses only one byte in a 64-byte line and jumps to a distant line, most of the loaded data can be wasted.

### 5.3. How Both Forms of Locality Support Each Other

A loop iterating many times over a small array has both temporal locality (reusing elements) and spatial locality (elements close together). A single scan over a large array can exploit only spatial locality; without returning to the data, temporal locality is low.

One should not equate "working set fits in cache" with "hit ratio is guaranteed high." If a program accesses each line only once, the first access is still a compulsory miss. Cache helps only if subsequent accesses can take advantage of loaded lines.

## 6. Working Set Versus Cache Capacity

Suppose the current working set consists of k lines and the cache has L usable lines. In a fully associative cache with LRU replacement, if the working set is stable and k <= L, after the lines are loaded, repeated accesses to that set can hit. If k > L, some lines must be evicted; miss levels depend on the reference order.

### 6.1. Ratio of Working Set to Cache

One can use the ratio:

~~~text
rho = working_set_size / effective_cache_capacity
~~~

- rho well below 1 with significant margin: good chance of keeping the working set in cache.
- rho near 1: auxiliary data, instructions, stack, and other activity can cause the hot set to no longer fit.
- rho greater than 1: cannot hold the entire working set simultaneously at that level; access pattern determines how high misses climb.

This is a directional indicator, not a direct formula for hit ratio. A sequential workload can achieve good throughput even when the working set exceeds cache because each line is used effectively before replacement. A workload cycling through L+1 lines in an L-line LRU cache can miss on nearly every access.

### 6.2. Example of Cycling Over L+1 Lines

Suppose a cache holds L lines and a program loops in order:

~~~text
line_0, line_1, ..., line_L,
line_0, line_1, ..., line_L, ...
~~~

Under fully associative LRU, before returning to `line_0`, the program has referenced L other distinct lines. `line_0` is evicted from cache. Similarly, every line is evicted before its next use. After the startup phase, every access in the loop can miss even though the working set exceeds the cache by only one line.

If the working set had only L lines and the access order had no competing data, after the initial loads all lines could stay resident and subsequent loop iterations would hit. A tiny difference in active set size can sharply change behavior.

### 6.3. Effective Capacity

Advertised cache capacity is not always the capacity fully available to a single working set:

- Part of the cache holds instructions, stack, and other data.
- Set-mapped caches can suffer conflict misses.
- Multiple cores or processes may share the last-level cache.
- Writes from other cores can cause invalidations or coherence traffic.
- Replacement policies and hardware prefetchers can change which lines remain resident.

When modeling, one can use C_eff as the estimated effective capacity for the workload. Clearly state that C_eff is an assumption or measured value, rather than treating it as a universal fixed CPU specification.

## 7. Reuse Distance and Predicting Hits

The reuse distance of an access to line x is the number of distinct lines referenced since the previous access to x. It counts distinct lines, not total accesses.

In a fully associative LRU cache with L lines, a re-access to x hits if its reuse distance is strictly less than L. If at least L distinct lines were used after the previous access to x, x has already been evicted from cache before being reused.

### Example

Access sequence:

~~~text
A, B, C, A, D, A
~~~

- Second access to A: between the two A's there are only B and C, reuse distance = 2.
- Third access to A: since the most recent A, D was referenced; reuse distance = 1.

In a 3-line fully associative LRU cache, both re-accesses to A hit if no other references exist outside the sequence above. In a cache with only 2 lines, the second A has reuse distance 2 so it misses; the final A has reuse distance 1 so it hits if remaining state permits.

### 7.1. From Reuse Distance to Miss Ratio

If a workload's reuse distance distribution is collected, one can estimate the miss ratio of an L-line fully associative LRU cache as the fraction of accesses with reuse distance at least L, plus compulsory misses that have no prior access.

A graph of miss ratio versus cache capacity (miss-ratio curve) shows how increasing capacity from L to L+Δ reduces misses. It is useful when choosing cache sizes, partitioning data regions, or evaluating multiple workloads.

### 7.2. Limitations of the Model

The simplest reuse distance model matches fully associative caches with LRU. Set-associative caches require analyzing each set and way count separately; real replacement policies may not be exact LRU. Prefetching, coherence, write policies, and multiple cores also complicate behavior. Therefore, reuse distance is a useful analytical tool, not a complete replacement for measurements on real hardware.


## 8. Example Analysis of Access Patterns

### 8.1. Sequential Array Scan

Suppose an array has N elements, each 8 bytes, and cache line length is 64 bytes. One line holds 8 consecutive elements. With the loop:

~~~text
sum = 0
for i = 0 .. N-1:
    sum += A[i]
~~~

The program reads sequentially and usually uses nearly every byte of each line. If the array is larger than cache and scanned once, the number of misses is close to the number of lines read, roughly N/8 lines rather than N line loads. After each miss, remaining elements in the line are typically served from cache. Hit ratio counted per element read can be roughly 7/8 after counting the first access per line as a miss, depending on alignment and hardware behavior.

Even though the full-array working set exceeds cache, sequential scanning can still achieve high bandwidth thanks to spatial locality and prefetching. This shows that a working set exceeding C does not mean every access misses.

### 8.2. Strided Access

If the program reads only `A[0], A[8], A[16], ...` with 8-byte elements and 64-byte lines, each read can land on a different line. Without reusing other elements in the line, most loaded bytes go unused. Misses can approach the number of accesses.

Large strides reduce spatial locality effectiveness. However, stride alone does not determine misses: if the working set is small and repeatedly used, lines can still stay in cache. One must examine both access spacing and reuse frequency.

### 8.3. Row-Major and Column-Major Matrix Traversal

Suppose an N × N matrix is stored in row-major order, meaning elements in the same row are contiguous in memory. Two traversal orders:

~~~text
# Duyệt theo hàng
for i = 0 .. N-1:
    for j = 0 .. N-1:
        use(A[i][j])

# Duyệt theo cột
for j = 0 .. N-1:
    for i = 0 .. N-1:
        use(A[i][j])
~~~

In row-wise traversal, the inner loop reads consecutive elements and thus uses almost the entire cache line. In column-wise traversal, two consecutive reads are separated by N elements; when N is sufficiently large, each access may touch a different line. If the matrix exceeds effective cache capacity and lines of the previous column are not retained until the next column access, column-wise traversal can incur nearly one miss per element, whereas row-wise incurs nearly one miss per line.

If the matrix uses column-major layout, the conclusion reverses. What matters is that traversal order matches data layout.

### 8.4. Hash Tables and Pointer Structures

A hash table may have a number of elements that fits in cache, yet buckets or nodes are allocated discontinuously. Queries must follow pointers across non-adjacent memory regions, keeping spatial locality low. If hot keys repeat and active buckets fit in cache, temporal locality can improve the hit ratio.

Balanced search trees, linked lists, and pointer-based graphs typically have data-dependent access patterns: the next address is known only after reading the current node. The CPU cannot prefetch as accurately as during an array scan. A flat structure or placing nodes close together in traversal order can improve locality without changing the asymptotic operation count.

## 9. When the Working Set Grows Past Cache Thresholds

Suppose a workload loops repeatedly over a nearly fixed set of lines. When the working set is smaller than effective L1 capacity, after initial loading, most accesses can hit L1. When the hot set exceeds L1 but still fits L2, many accesses miss L1 yet hit L2. When it exceeds both L2 and L3, the fraction of accesses going down to RAM can rise sharply.

A plot of access time versus working set size sometimes exhibits plateaus or "steps" near cache capacity thresholds. However, observed thresholds do not necessarily equal advertised capacities due to associativity, line size, competing data, hardware prefetching, and memory allocation behavior.

### Qualitative Example

A loop iterates many times over a hot data region of size W:

- W smaller than effective C_L1: most repeated accesses can be served from L1.
- W larger than C_L1 but smaller than effective C_L2: L1 misses rise, L2 hits can be high.
- W larger than C_L2 but smaller than effective LLC: many requests drop to LLC.
- W larger than LLC: RAM accesses can rise; access pattern and reuse determine the penalty.

This is a directional model. If the workload has multiple phases, each phase must be measured because the working set can change continuously.

## 10. Improving Locality and Reducing Misses

### 10.1. Sequential Traversal and Organizing Data

Prefer accessing consecutive elements when the algorithm permits. Contiguous arrays usually utilize cache lines better than pointer-heavy linked structures. When data can be sorted by query key or query group, placing frequently co-accessed elements close together can reduce lines loaded.

However, sorting or reorganizing data has preprocessing cost. If running only one query, build cost can outweigh benefits. If the workload repeats many times, that cost can be amortized over queries.

### 10.2. Blocking or Tiling

Blocking divides a large problem into small tiles so that a tile's data region has a chance to fit in cache. For example, matrix multiplication can process subblocks instead of scanning entire rows/columns in an order causing many misses.

~~~text
for ii = 0 .. N-1 step T:
    for jj = 0 .. N-1 step T:
        for kk = 0 .. N-1 step T:
            multiply the T-by-T tiles
~~~

Tile size T must be chosen so that input, output, and auxiliary data of the tile fit in effective cache. If the tile is too large, it causes capacity misses again; if too small, loop overhead and metadata accesses grow. Total bytes of all simultaneous tiles must be counted, not just one submatrix.

### 10.3. Reducing Working Set Footprint

Techniques can include:

- Keeping only data fields needed for the current phase (structure of arrays or projection).
- Using appropriately sized data types to reduce bytes per element.
- Freeing or reusing buffers once a previous phase completes.
- Avoiding unnecessary large copies.
- Batching so active records fit in the appropriate cache level.

Shrinking element size packs more elements onto one line and shrinks the working set. However, one must ensure the new data type still provides sufficient range and precision.

### 10.4. Prefetching and Parallel Access

Prefetching brings data into cache before the CPU needs it. It can help with predictable sequential or strided access patterns. Prefetching does not fix all pointer-dependent or random accesses; loading too early can also evict useful data from cache and consume bandwidth.

Multiple threads can increase memory parallelism, yet also compete for cache, bandwidth, and TLB. If threads write to different variables on the same cache line, false sharing can cause line bouncing despite no logical variable sharing. Partitioning data per thread and avoiding shared-line writes can reduce this effect.


## 11. Working Sets in Virtual Memory and Storage Tiers

The working set concept applies not only to CPU caches. Operating systems also manage memory pages and the page cache to avoid re-reading data from storage devices.

### 11.1. Memory Pages and Page Faults

Virtual memory divides address space into pages. When a program accesses a page not yet in RAM or not yet appropriately mapped, the system can raise a page fault. Page faults come in different types: some require only setting up a mapping or allocating a page, while others must read data from a file or swap. Hence, not all page faults have the same cost.

If the active page set exceeds the RAM page frames available to the process, the system can continually evict pages and read them back in. Thrashing occurs when most time is spent moving pages rather than performing useful work.

### 11.2. Operating System Page Cache

When reading the same file region multiple times, the page cache can retain file pages in RAM. Subsequent reads can be served from RAM without accessing SSD or disk. One can define a hit ratio for the page cache similarly to CPU caches, though access units, policies, and costs differ.

One must not add CPU cache hit ratio directly to page cache hit ratio: they count request types at different levels. A file read served from the page cache can still incur CPU cache misses when the program processes bytes in RAM.

### 11.3. Multi-Level Working Set Sizes

A workload can have multiple distinct working sets:

- Cache line working set: CPU lines referenced in an instruction window or short phase.
- Page working set: active virtual pages.
- File block working set: file blocks or page cache pages read repeatedly.

When analyzing, choose the right unit. A program may have a large cache-line working set yet a page working set that fits in RAM; conversely, a program scanning a large file may utilize cache lines well inside each buffer while still generating heavy storage I/O.

## 12. Comprehensive Example: Predicting Access Serving Levels

Suppose a workload executes 1,000,000 data read requests. Use an illustrative model:

- L1 hit time: 4 ns.
- L2 lookup cost on L1 miss: 12 ns.
- RAM penalty on L2 miss: 80 ns.
- L1 hit ratio: 95%.
- Conditional L2 hit ratio on L1 misses: 80%.

Number of requests at each level:

| Serving level | Share of total requests | Request count |
| --- | ---: | ---: |
| L1 | 95% | 950,000 |
| L2 | 5% × 80% = 4% | 40,000 |
| RAM | 5% × 20% = 1% | 10,000 |

AMAT under the sequential model:

~~~text
AMAT = 4 + 0,05 * (12 + 0,20 * 80)
      = 5,4 ns
~~~

If improving locality raises the L1 hit ratio from 95% to 98% while other parameters stay constant, the L1 miss ratio drops from 5% to 2%. Then:

~~~text
AMAT = 4 + 0,02 * (12 + 0,20 * 80)
      = 4,56 ns
~~~

The drop from 5.4 ns to 4.56 ns is 0.84 ns per request under the model. If the program has many independent overlapping memory requests, overall program speedup may be smaller or larger than this ratio depending on other bottlenecks. Full workload measurement is required to confirm.

## 13. Designing Benchmarks for Working Set and Hit Ratio

A useful benchmark needs to sweep working set size across cache thresholds while keeping the access pattern clear.

### 13.1. Stepping Sizes by Powers

Choose multiple data region sizes, such as doubling each time: 16 KiB, 32 KiB, 64 KiB, 128 KiB, 256 KiB, 512 KiB, and continuing past LLC or RAM. These values are examples; choose around the actual cache capacities of the measured machine.

For each size W, run at least these patterns:

- **Sequential:** read elements in ascending address order.
- **Strided:** read every s-th element to vary bytes between accesses.
- **Random:** access shuffled indices within the working set.
- **Hot loop:** run multiple passes over the same working set to measure after warm-up.
- **Single scan:** read each element only once to separate spatial locality from temporal locality.

### 13.2. Measuring Hits and Misses

If the platform provides hardware performance monitoring counters, one can collect accesses and misses at L1, L2, LLC, bytes read from RAM, or related events. Event names and counting semantics depend on the CPU, so definitions of the counters used must be checked.

When suitable counters are unavailable, one can measure time, bandwidth, and page fault counts; however, time alone does not directly reveal hit ratio. One should not infer an exact hit rate solely from a timing measurement.

### 13.3. Controlling Experiments

- Initialize data outside the timed region if isolating the access loop.
- Separately measure cold-cache and warm-cache if both states matter.
- Run warm-up, repeat many times, and report appropriate medians or percentiles.
- Keep thread count, CPU affinity, and NUMA policy fixed when comparing.
- Record element size, stride, data layout, and access order.
- Prevent the compiler from optimizing away work that produces no observable output.
- Monitor page faults, allocations, CPU frequency, and background activity.
- Separate data generation, format conversion, and output writing times from the studied portion.

### 13.4. Reading Result Curves

If time per element rises sharply when W crosses a threshold, the working set may have exceeded the effective capacity of a cache level. If miss ratio rises without a corresponding rise in time, accesses may be overlapped or the next level may still be fast enough. If sequential beats random at the same W, spatial locality, prefetching, and bandwidth may be creating the difference.

One should not conclude cache capacity from a single inflection point alone. Cross-check with counters, repeat across multiple access patterns, and account for TLB, NUMA, prefetching, and other factors.

## 14. Common Mistakes

- **Using total data size instead of working set:** large D does not mean all data is used in the same phase.
- **Assuming working set smaller than cache suffices:** mapping conflicts, competing data, and replacement policies can still cause misses.
- **Assuming working set larger than cache means every access misses:** sequential scans still exploit cache lines and prefetchers well.
- **Adding conditional hit ratios directly:** L2's rate on L1 misses must be multiplied by L1's miss ratio to convert to a global rate.
- **Looking only at hit ratio:** miss penalty, bandwidth, and memory-level parallelism also affect runtime.
- **Equating CPU cache misses with page faults:** these two events belong to different hierarchy levels and have vastly different costs.
- **Omitting line size and units:** bytes, elements, lines, and pages cannot substitute for each other without conversion.
- **Benchmarking a single size:** misses the thresholds where the working set exceeds each cache level.
- **Failing to separate cold and warm:** the first run incurs compulsory misses, whereas later runs may reuse data.
- **Ignoring data structures:** identical operation counts with contiguous versus scattered layouts can produce different miss counts.
- **Treating timing numbers as hit ratios:** hardware counters or additional models are needed to estimate hit rates.

## 15. Self-Check Exercises

### Exercise 1: Computing Hit Ratio

A cache level receives 200,000 requests and incurs 12,000 misses. Compute the hit ratio and miss ratio.

**Answer hint:** miss ratio = 12,000/200,000 = 6%; hit ratio = 94%.

### Exercise 2: Working Set and Cache Line

A working set consists of 2,048 lines, each 64 bytes. Compute the working set size. If the cache is 128 KiB, does that set fit the cache by nominal capacity?

**Answer hint:** 2,048 × 64 = 131,072 bytes = 128 KiB. It matches nominal capacity exactly, leaving no room for code, stack, other data, and set conflicts; thus one cannot guarantee the entire hot set always stays in cache.

### Exercise 3: Two-Level AMAT

L1 hit time is 3 ns, L2 lookup cost is 10 ns, and RAM penalty is 70 ns. L1 miss ratio is 0.08; conditional L2 miss ratio is 0.25. Compute AMAT.

**Answer hint:** AMAT = 3 + 0.08 × (10 + 0.25 × 70) = 3 + 2.2 = 5.2 ns.

### Exercise 4: Reuse Distance

For the line sequence `A, B, C, A, D, A`, what is the reuse distance of the second and third accesses to A? In a 3-line fully associative LRU cache, do the re-accesses to A hit?

**Answer hint:** the second A has reuse distance 2 (B and C); the third A has reuse distance 1 (D). Both are less than 3, so they hit in a 3-line fully associative LRU cache, assuming only this sequence touches the cache.

### Exercise 5: Matrix Traversal

A matrix is stored in row-major order. Why does an inner loop running over columns usually cause more cache misses than an inner loop running over rows?

**Answer hint:** elements in the same row are contiguous so row traversal utilizes multiple elements per line. Column traversal jumps by a stride equal to one row size, potentially using only one element per line.

### Exercise 6: Benchmark Design

You want to find the working set threshold where L1 misses increase. Name three factors to vary or control.

**Answer hint:** vary W across levels below and above L1 capacity; compare sequential, strided, and random access; keep CPU/threads, warm-up, and cache state fixed and measure appropriate L1 hit/miss counters.

## Conclusion

Total data size D shows the scale of existing data, whereas working set W describes the blocks actually used within a phase or reference window. A small working set with good locality can stay in cache, though outcomes also depend on cache line size, effective capacity, associativity, replacement policy, and competing data.

Hit ratio h = H/N and miss ratio m = 1-h describe access proportions at one level. To understand runtime impact, miss ratio must be combined with hit time and miss penalty via the AMAT formula. Across multiple levels, lower-level hit ratios are conditional rates on requests that missed upper levels.

Temporal locality enables line reuse; spatial locality exploits neighboring bytes loaded in the same line. Reuse distance explains when a line remains in an LRU cache, while benchmarks sweeping working set sizes reveal real-world thresholds. When optimizing, examine access patterns, working set size, hit/miss rates, miss penalties, and data layout costs together to evaluate algorithm performance on specific workloads.
