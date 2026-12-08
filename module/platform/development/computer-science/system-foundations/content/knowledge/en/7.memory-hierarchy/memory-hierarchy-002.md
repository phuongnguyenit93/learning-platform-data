# Temporal Locality, Spatial Locality, and the Working Set

A program can perform the exact same number of computations yet run faster or slower depending on how it accesses memory. The CPU executes arithmetic very quickly, while data can reside across multiple storage tiers with different latencies: registers, cache, RAM, and storage devices. If a program frequently reuses recently accessed data or reads nearby address regions, most requests have a chance of being served from a faster memory tier.

Two principles explaining this behavior are **temporal locality** and **spatial locality**. The set of data frequently accessed over a period of time is called the **working set**. These three concepts help explain why a sequential array traversal loop is typically efficient, why recently used data can remain in cache, and why a dataset exceeding cache capacity can degrade performance.

This lesson belongs to the **Memory Hierarchy** chapter in the Computer Science System Foundations track. Learners will relate program access patterns to cache lines, memory pages, the TLB, cache capacity, and operating system behavior to reason about performance.

## 1. Why Does Data Location Affect Speed?

The CPU typically does not fetch individual bytes from RAM for each instruction. Hardware organizes memory into multiple tiers. Data is searched for in the tier closest to the CPU first; if not found, the system continues searching in farther tiers.

A simple model:

~~~mermaid
flowchart TB
    CPU["CPU: registers"]
    L1["L1 Cache"]
    L2["L2 Cache"]
    L3["L3 Cache"]
    RAM["RAM"]
    SSD["SSD / Storage"]
    CPU --> L1 --> L2 --> L3 --> RAM --> SSD
~~~

Tiers closer to the CPU generally have lower latency, but smaller capacity and higher cost per byte. When needed data is already in cache, the CPU avoids an access to a slower memory tier. If data is repeatedly evicted from cache before being reused, the CPU must wait more.

**Locality** describes a program's memory access tendencies. It is not a specific cache mechanism; caches, TLBs, file system buffers, and many other mechanisms exploit locality to improve performance.

## 2. Temporal Locality

**Temporal locality** is the tendency for an address or region of data that was accessed recently to be accessed again in the near future.

Examples:

- A loop counter updated repeatedly inside a loop.
- An element of a data structure read multiple times during a computation.
- A function or code block inside a loop executed repeatedly.
- A small lookup table shared across many requests.

~~~c
long sum = 0;
for (int i = 0; i < n; ++i) {
    sum += values[i];
}
~~~

In this example, the variable `sum` is read and written on every iteration. Its value is often kept in a register when the compiler optimizes, yet the example still illustrates a piece of data being used repeatedly within a short span of time. If a memory region is accessed again while its copy is still in cache, the subsequent access can be faster.

Another example is matrix multiplication: each element of matrix A may be used in multiple multiplications with elements of matrix B. If loop ordering causes A's data to be reused many times before being evicted from cache, the program exploits temporal locality.

**Key point:** temporal locality describes the likelihood of reusing recent data or instructions. It does not guarantee that the next access will be a cache hit. If too much other data is accessed between two uses, the old cache line may already have been evicted.

## 3. Spatial Locality

**Spatial locality** is the tendency that when an address is accessed, addresses near it are also likely to be accessed in the near future.

Examples:

- Traversing consecutive elements of an array.
- Sequentially reading bytes in a buffer.
- Executing instructions located close together in machine code.
- Traversing consecutive fields within a data structure.

~~~c
for (int i = 0; i < n; ++i) {
    process(values[i]);
}
~~~

When `values` is a contiguous array in memory, element `values[i + 1]` typically sits right next to `values[i]`. Caches usually load data in **cache lines**, i.e., a block of contiguous bytes, rather than loading only the single requested byte. Thus, fetching a single line can bring multiple neighboring elements into cache for subsequent accesses to use.

Cache line size depends on the architecture; 64 bytes is a common value on many modern CPUs, though not a universal rule. If a line is 64 bytes long and each element is an 8-byte integer, one line can hold 8 consecutive elements, assuming the array is appropriately laid out with no special boundaries.

Spatial locality also helps the **instruction cache**: machine code is often executed across nearby instruction regions, particularly in sequential code and loops. Unpredictable branches or function calls jumping across many code regions can make the instruction access pattern less sequential.

## 4. Comparing the Two Types of Locality

| Characteristic | Temporal Locality | Spatial Locality |
|---|---|---|
| Core idea | Reuse recently accessed data | Access data at nearby addresses |
| Access pattern | Repeat the same variable or region | Move sequentially or with a small stride |
| Examples | Re-reading an element, accumulator variable, hot lookup table | Array traversal, buffer reads, sequential instruction execution |
| Mechanism exploited | Keep recently used data in cache | Load cache line containing neighboring bytes |
| When ineffective | Data is evicted before reuse | Address stride is too large or accesses are random |

Both forms of locality often appear together. A program can read a contiguous address region while also repeating that region multiple times. Conversely, a program may have good temporal locality but poor spatial locality if it repeatedly accesses scattered nodes in a linked data structure.

## 5. Cache Lines and Why Sequential Access Usually Helps

Caches transfer data in units called **cache lines**. When the CPU reads an address not present in the cache, hardware locates the line containing that address and loads it into the cache. If the program proceeds to read other bytes in the same line, they can be served directly from the cache.

Example assumptions:

- A 64-byte cache line.
- Each array element is 8 bytes.
- The array is aligned and stored contiguously.

One line can hold 8 elements:

~~~text
Increasing addresses  --->
+--------+--------+--------+--------+--------+--------+--------+--------+
| item 0 | item 1 | item 2 | item 3 | item 4 | item 5 | item 6 | item 7 |
+--------+--------+--------+--------+--------+--------+--------+--------+
       One 64-byte cache line (example)
~~~

If the program reads `item 0` through `item 7` in order, the first read may cause a cache miss, while subsequent reads can be cache hits. This is how spatial locality is exploited.

If the program only reads `item 0`, then jumps to `item 1024`, then `item 2048`, each access may touch a different line. Many bytes are fetched without being used, reducing the efficiency of each cache fill.

The cache line is also an important unit in **false sharing**: two threads updating two independent variables that reside on the same cache line can cause the line to repeatedly transfer ownership between cores. Logically, the two variables are not shared; at the cache coherence level, they still contend for the same line.

## 6. What Is the Working Set?

The **working set** is the set of data blocks that a process or workload needs to use during an observation interval. This concept is commonly expressed over a time window \(\Delta\): the working set at time \(t\) is the set of pages or blocks referenced during the interval from \(t-\Delta\) to \(t\).

It can be expressed notationally as:

\[
W(t,\Delta)=\{\text{pages referenced in }(t-\Delta,t]\}.
\]

The cardinality of this set is the working set size in units of pages:

\[
WS(t,\Delta)=|W(t,\Delta)|.
\]

In practice, the working set may be measured in pages, cache lines, data blocks, or objects depending on the purpose of analysis. When discussing operating system memory management, the working set is typically described in terms of process pages. When discussing program caches, one may focus on the set of cache lines or bytes reused during a phase.

### Reference Window Working Set Example

Suppose a process references pages in the sequence:

~~~text
P1, P2, P3, P1, P4, P2, P5, P1
~~~

If the observation window includes only the three most recent references at the current time, the working set is the set of pages appearing in those three references. A set deduplicates repeated items, so the number of distinct pages can be smaller than the number of references.

The working set changes across execution phases. When a program transitions from image processing to data analysis, the set of frequently used pages or cache lines can shift substantially.

## 7. Working Set and Cache Capacity

When a program's hot working set fits comfortably within the appropriate cache capacity, data has a chance of being retained for reuse. If the working set is much larger than the cache, lines can be continuously evicted before they are accessed again. This increases the miss rate and the number of fetches from lower tiers.

~~~mermaid
flowchart TD
    W["Active working set"] --> FIT{"Fits in effective cache?"}
    FIT -->|"Fits reasonably well"| HIT["Hot data has a chance of staying resident"]
    FIT -->|"Exceeds significantly"| MISS["Frequent line eviction"]
    HIT --> FAST["Many accesses can be cache hits"]
    MISS --> SLOW["Increased cache misses and lower-tier accesses"]
~~~

Do not interpret this condition as a simplistic capacity comparison. Caches have multiple levels and are divided into sets and ways; different lines can conflict in the same set. Caches can also be shared across cores or threads depending on design. Therefore, a working set whose total size is smaller than the cache capacity can still exhibit a high miss rate due to conflicts or multiple workloads sharing the cache.

Conversely, a working set larger than the cache does not mean every access misses. A program can still exhibit good locality if each phase uses only a small portion of data, or if data is reused block by block.

### Blocking / Tiling

A common technique is breaking a large problem into smaller blocks so the actively processed portion fits in cache. For example, instead of processing an entire matrix in a way that forces data to be reloaded repeatedly, an algorithm can divide the matrix into tiles and complete many computations on one tile before moving to the next.

~~~mermaid
flowchart TB
    M["Large matrix"] --> T["Divide into small tiles"]
    T --> LOAD["Bring current tile into cache"]
    LOAD --> COMPUTE["Perform many computations on tile"]
    COMPUTE --> NEXT{"More tiles?"}
    NEXT -->|Yes| LOAD
    NEXT -->|No| DONE["Complete"]
~~~

Blocking can improve temporal locality because data within a tile is reused multiple times before eviction. It can also improve spatial locality when elements inside a tile are laid out and traversed appropriately.

## 8. Example: Two-Dimensional Array Traversal Order

In C, two-dimensional arrays are stored in *row-major* order: consecutive elements of a row lie adjacent in memory. Therefore, loop order affects locality.

Row-wise traversal:

~~~c
for (int i = 0; i < rows; ++i) {
    for (int j = 0; j < cols; ++j) {
        sum += matrix[i][j];
    }
}
~~~

Column-wise traversal:

~~~c
for (int j = 0; j < cols; ++j) {
    for (int i = 0; i < rows; ++i) {
        sum += matrix[i][j];
    }
}
~~~

In the row-wise version, the inner loop varies `j`, so consecutive elements of a row are accessed sequentially. The column-wise version varies `i`, and each access may jump by a distance equivalent to an entire row. For large matrices, column-wise traversal typically utilizes cache lines less effectively.

This example assumes the matrix is actually stored in row-major order, like a standard two-dimensional array in C. Other languages or libraries may use column-major layouts, views, strides, or non-contiguous data; verify the actual layout before drawing conclusions.

## 9. Example: Linked Lists vs. Arrays

An array stores elements contiguously, whereas a linked list typically stores each node at a location that may be far from the next node. When traversing an array, hardware can leverage cache lines to load multiple neighboring elements. When traversing a linked list, each node generally requires reading the `next` pointer before knowing the address of the following node.

| Characteristic | Contiguous Array | Linked List |
|---|---|---|
| Data layout | Elements are typically adjacent | Nodes may be scattered |
| Spatial locality | Usually good for sequential traversal | Can be poor due to pointer address jumps |
| Accessing the i-th element | Address can be computed directly | Usually requires traversing preceding nodes |
| Insertion/deletion | May require shifting elements | May only require updating links if position is known |
| Overhead | Minimal per-element metadata | Each node must store link pointer(s) |

~~~mermaid
flowchart LR
    subgraph ARRAY["Array: contiguous region"]
        A1["A[0]"] --> A2["A[1]"] --> A3["A[2]"] --> A4["A[3]"]
    end
    subgraph LIST["Linked list: scattered nodes"]
        N1["Node 1"] --> N2["Node 2"]
        N2 --> N3["Node 3"]
        N3 --> N4["Node 4"]
    end
~~~

Linked lists can still be appropriate when insertions/deletions or access patterns require flexible linking. However, for large sequential traversal workloads, arrays or contiguously laid-out data structures usually hold an advantage in cache locality. Final performance also depends on element size, allocator behavior, actual access patterns, and algorithmic cost.

## 10. Stride, Random Access, and Reuse Distance

**Stride** is the address distance between two consecutive accesses in an access pattern. If a program traverses an array with step 1, the stride equals the size of one element. If it reads only every 16th element, the stride is larger and can skip many bytes in each cache line.

| Access Pattern | Characteristics | Possible Locality Impact |
|---|---|---|
| Sequential | Addresses advance steadily one element at a time | Good spatial locality |
| Small stride | Jumps a fixed small number of elements | Can still use part of a cache line |
| Large stride | Skips across multiple lines | Many bytes loaded but unused |
| Random | Unpredictable, scattered addresses | Spatial locality is usually poor |
| Repeating a small set | Re-accesses nearby lines over time | Temporal locality can be good |

A related concept is **reuse distance**: the number of distinct data blocks accessed between two accesses to the same block. If the reuse distance is smaller than the effective capacity of the cache and there are no significant conflicts, the line has a chance of still being in the cache when reused. This is a reasoning model, not an absolute guarantee, because cache associativity, replacement policy, and other threads also affect the outcome.

## 11. Locality at the Page and TLB Level

Caches generally operate on cache lines, while virtual memory is organized in **pages**. When a program accesses a virtual address, the MMU needs to translate that address to a physical address. The **TLB** caches a number of recent translations to avoid walking the page table frequently.

Temporal and spatial locality also benefit the TLB:

- If a program continues accessing addresses within the same page, the page translation can be reused.
- If a program repeatedly accesses a small number of pages, the corresponding TLB entries have a chance of staying resident.
- If a program jumps randomly across very many pages, TLB misses can increase.

A program can have relatively good cache locality yet poor TLB locality, or vice versa. Cache lines and pages have different sizes and serve different layers. Therefore, when performance is poor, inspect both cache misses and TLB misses rather than treating them as a single metric.

## 12. Process Working Set and Thrashing

In operating system memory management, the working set is commonly used to describe the pages a process needs within a time window. If the system allocates enough page frames to a process to hold its active working set, the process can run with an acceptable number of page faults.

If the combined working sets of active processes exceed the amount of RAM available to allocate to them, the operating system must continuously page out and page in pages. When this happens too frequently, the system can fall into **thrashing**: most of its time is spent paging rather than performing useful work.

~~~mermaid
flowchart TD
    WS["Combined working set of processes"] --> CMP{"Exceeds available RAM?"}
    CMP -->|No| OK["Hot pages can remain in RAM"]
    CMP -->|Yes| PRESS["Memory pressure increases"]
    PRESS --> SWAP["Continuous page-in / page-out"]
    SWAP --> THRASH["Thrashing: performance drops sharply"]
~~~

Symptoms can include rising page faults, heavy swap activity, increased application latency, and CPU failing to achieve expected throughput. Mitigations can include reducing concurrent workloads, shrinking the working set, adding RAM, improving locality, or tuning allocation policies. Do not conclude thrashing from a page fault count alone; corroborate it with storage activity levels and work progress.

## 13. Prefetching and the Limits of Access Prediction

CPUs can use a **hardware prefetcher** to predict sequential or strided access patterns and load data before instructions need it. Software can also issue prefetch hints in some cases.

Prefetching is effective when the access pattern is regular enough and the predicted data is actually used. If predictions are wrong or fetched too early, data can occupy cache space and evict useful lines. For random or pointer-dependent accesses, hardware has a harder time predicting the next address.

Therefore, prefetching does not replace sensible data organization. Measure on real workloads because prefetch and cache behavior depend on CPU, compiler, dataset size, and concurrency levels.

## 14. How to Improve Locality When Writing Programs

Common techniques include:

1. **Traverse sequentially when appropriate:** access contiguous elements to exploit cache lines.
2. **Reuse data close together in time:** finish multiple computations on hot data before moving to another region.
3. **Choose suitable data structures:** consider arrays, vectors, flat structures, or array-based layouts rather than many scattered objects when the workload primarily traverses sequentially.
4. **Use blocking/tiling:** split large matrices or datasets into chunks with smaller working sets.
5. **Reduce pointer-chasing dependencies:** multi-level structures or linked lists can make it hard for the CPU to predict the next address.
6. **Watch for false sharing:** avoid having threads perform independent updates while continually writing to variables on the same cache line when measurements show coherence contention.
7. **Measure cache and TLB misses:** use profilers or hardware performance counters to test hypotheses rather than guessing from source code alone.

No single data structure is best for every case. Optimizing for locality can speed up one operation while making another costlier—for instance, insertion/deletion, updates, or synchronization. Choose according to the primary workload and system requirements.

## 15. Process for Analyzing a Memory Access Pattern

When a program is slow and a memory bottleneck is suspected, follow these steps:

1. **Identify hot data regions:** find arrays, tables, objects, or structures accessed frequently.
2. **Characterize the access pattern:** sequential, repeated, strided, random, or pointer-dependent.
3. **Estimate the working set:** compute how many bytes, cache lines, or pages are used during the phase of interest.
4. **Compare against memory tiers:** check whether the working set fits within effective cache/TLB/RAM or shows signs of exceeding it.
5. **Measure with a profiler:** inspect cache misses, TLB misses, memory bandwidth, page faults, and CPU time.
6. **Test controlled changes:** alter loop order, data layout, or apply blocking; keep inputs constant and re-measure.
7. **Verify side effects:** confirm output correctness, memory usage, latency, and workload throughput.

## 16. Example: Calculating Data Size and Working Set

Suppose a program processes an array of \(1{,}000{,}000\) elements, each 8 bytes:

\[
S = 1{,}000{,}000 \times 8 = 8{,}000{,}000\text{ bytes} \approx 7.63\text{ MiB}.
\]

If during one phase the program accesses only a 64 KiB region of the array, the data working set in that phase can be much smaller than the total array size. Conversely, if each repetition touches an element in a different region across the entire array, the active set of lines can be large and hard to keep in a small cache.

Assuming a 64-byte cache line, an array with 8-byte elements holds roughly 8 elements per line. If traversed sequentially, the number of lines read for the entire array is approximately:

\[
\frac{8{,}000{,}000}{64} = 125{,}000\text{ cache lines}.
\]

This is an estimate of distinct lines in one pass, assuming simple alignment and ignoring lines shared with other data. If traversed again immediately afterward, efficiency depends on whether the cache retains most of the working set and whether other workloads displace it.

## 17. Common Misconceptions

1. **Assuming spatial locality only means reading the very next byte.** It is the tendency to access nearby addresses; the step size can exceed one byte, and effectiveness depends on cache lines.
2. **Assuming temporal locality guarantees a cache hit.** Recently used data can still be evicted before reuse.
3. **Assuming the working set always equals the entire program size.** The working set is the data referenced within a time window, which can be only a small fraction of allocated memory.
4. **Equating the cache working set with the OS working set.** The unit of analysis may be cache lines or pages; goals and measurement windows also differ.
5. **Assuming a working set smaller than cache capacity produces zero misses.** Associativity, set conflicts, shared caches, and replacement policies can still cause misses.
6. **Assuming array traversal is always faster than any other structure.** Consider primary operations, data size, layout, and update costs.
7. **Assuming larger caches or enabling prefetching always solves the problem.** The bottleneck may lie in the TLB, random-access latency, bandwidth, synchronization, or storage devices.

## 18. Key Takeaways

Temporal locality is the tendency to reuse recently accessed data; spatial locality is the tendency to access nearby addresses. Cache lines help exploit spatial locality, while keeping hot data in cache helps exploit temporal locality. The working set describes the actively used dataset over a time window; when it fits in a fast memory tier, reuse is generally better.

When analyzing performance, examine the program's access pattern, working set size, whether data is reused, and whether accesses are close together. Data organization, traversal order, and blocking techniques can improve locality, but results should be measured on realistic workloads and cross-checked against cache, TLB, and paging behavior.
