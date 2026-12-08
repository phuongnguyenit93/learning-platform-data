# Cache Hits, Cache Misses, and Causes of Cache Misses

When the CPU needs to read an instruction or data, it checks the cache before accessing a slower memory tier. If the required copy is present in the cache and valid, it is a **cache hit**. If not found, it is a **cache miss**; the system must fetch the data from a lower cache level or RAM, and may place a new cache line into the cache. Program speed depends on hit frequency, the cost of each miss, and the CPU's ability to hide latency while executing other work.

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, this lesson connects the memory hierarchy to CPU performance and program behavior. We will quantify hit rate, miss rate, and miss penalty; compute Average Memory Access Time (AMAT); distinguish compulsory, capacity, conflict, and coherence misses; and examine how locality, data layout, prefetching, and hardware measurements affect results.

## 1. What Are Cache Hits and Cache Misses?

Caches store copies of cache lines fetched from lower memory levels. When the CPU issues an access, the cache checks whether the line containing that address is present and valid.

- **Cache hit:** the required line is found in the cache being checked. The cache returns the data without fetching the line from a lower level.
- **Cache miss:** the line is absent from the cache being checked, or the current copy is invalid. The cache must handle the miss by requesting the data from a lower level.
- **Miss penalty:** the extra time required to handle a miss, including accessing the lower level, transferring the line, handling eviction/replacement, and related overhead.

A hit in L2 can still be a miss in L1. Therefore, when discussing cache hits/misses, specify whether you mean L1, L2, L3, or the overall cache subsystem.

```mermaid
flowchart TD
    A["CPU requests address"] --> B["Check L1"]
    B --> C{"L1 hit?"}
    C -->|"Yes"| D["Return data from L1"]
    C -->|"No"| E["Check L2"]
    E --> F{"L2 hit?"}
    F -->|"Yes"| G["Fetch line from L2 and update L1"]
    F -->|"No"| H["Check L3 or RAM"]
    H --> I["Fetch line from lower level"]
    I --> J["Update cache levels per policy"]
    G --> K["Supply data to CPU"]
    J --> K
```

This diagram shows a high-level flow. Real processors may look up some structures in parallel, handle multiple outstanding misses concurrently, or transfer data between levels according to specific policies. Not every CPU has an L3 cache, and caches may be organized as instruction caches, data caches, or unified caches.

### Simple Example

Suppose a program reads `array[0]` and then reads `array[1]`. If both elements lie within the same cache line, the first read may cause a miss and load the entire line; the second read can be a hit. When the program reads `array[0]` again later, if the line is still in cache, that read also hits.

The outcome depends on whether the line has been evicted or invalidated between accesses. A cache hit is not a fixed property of a variable; it depends on access history, cache state, other cores, and timing.

## 2. Hit Rate, Miss Rate, and Miss Count

Suppose a cache receives \(N\) accesses during a measurement interval, with \(H\) hits and \(M\) misses:

\[
N = H + M
\]

**Hit rate** is the fraction of accesses served from the cache:

\[
Hit\ Rate = \frac{H}{N}
\]

**Miss rate** is the fraction of accesses that fail to find the line in the cache under consideration:

\[
Miss\ Rate = \frac{M}{N} = 1 - Hit\ Rate
\]

For example, a program performs 1,000,000 data accesses to a cache. If there are 920,000 hits and 80,000 misses:

\[
Hit\ Rate = \frac{920{,}000}{1{,}000{,}000}=92\%
\]

\[
Miss\ Rate = \frac{80{,}000}{1{,}000{,}000}=8\%
\]

A high hit rate is usually a good sign, but not sufficient by itself to conclude a program is fast. One miss might cost a few cycles if served by L2, or tens to hundreds of cycles if it must wait on DRAM. Both miss penalty and absolute miss count matter.

### Local Miss Rate and Global Miss Rate

With multiple cache levels, distinguish between:

- **L2 local miss rate:** number of misses at L2 divided by the number of requests L2 receives. In a simple sequential model, L2 receives only requests that missed in L1.
- **L2 global miss rate:** number of initial CPU requests going to DRAM due to missing L2, divided by total initial CPU requests.

This description of global miss rate assumes a system with only two cache levels before RAM. If L3 is present, an L2 miss can be served by L3; in that case, multiply further by L3's local miss rate to obtain the fraction of requests reaching RAM.

If L1 has a 5% miss rate and L2 has a 20% local miss rate, the global miss rate beyond L2 is:

\[
0.05 \times 0.20 = 0.01 = 1\%
\]

That means roughly 1% of total initial accesses must proceed past L2 to lower levels in this model. Confusing local miss rate with global miss rate leads to wrong traffic and access-time calculations.

## 3. Hit Time, Miss Penalty, and AMAT

Three key quantities when analyzing caches:

- **Hit time:** time needed to check the cache and return data on a hit.
- **Miss rate:** probability or fraction of accesses that miss at the cache level being examined.
- **Miss penalty:** extra time incurred on a miss, measured from miss detection until the required data is ready according to the measurement definition.

Average Memory Access Time (AMAT) for a simple single-level cache is estimated by:

\[
AMAT = Hit\ Time + Miss\ Rate \times Miss\ Penalty
\]

For example, suppose L1 has a 1-cycle hit time, a 5% miss rate, and each miss requires 40 extra cycles to fetch data from the lower level:

\[
AMAT = 1 + 0.05\times40 = 3\text{ cycles}
\]

On average, each access takes 3 cycles under this model. Hits still take 1 cycle; 5% of accesses pay the additional miss cost.

### AMAT with Multiple Cache Levels

With L1, L2, and main memory, using the local miss rate for each level:

\[
AMAT = T_{L1} + MR_{L1}\times(T_{L2} + MR_{L2}\times P_{Mem})
\]

Where:

- \(T_{L1}\): time to check L1 and return data on a hit.
- \(MR_{L1}\): L1 local miss rate over CPU requests.
- \(T_{L2}\): time to look up L2 for requests forwarded to L2.
- \(MR_{L2}\): L2 local miss rate over requests L2 receives.
- \(P_{Mem}\): time to access main memory when L2 also misses, according to the chosen model.

For example, suppose:

- L1 hit time = 1 cycle.
- L1 local miss rate = 5%.
- L2 hit time = 8 cycles.
- L2 local miss rate = 20%.
- Cost to fetch data from RAM after an L2 miss = 100 cycles.

Then:

\[
AMAT = 1 + 0.05\times(8 + 0.20\times100)
\]

\[
AMAT = 1 + 0.05\times28 = 2.4\text{ cycles}
\]

Even though L1 has a 5% miss rate, only about 1% of initial requests go to RAM. L2 absorbs most L1 misses and substantially lowers the average cost.

AMAT is a useful model for comparing designs or understanding miss-rate impact. It does not always equal actual CPU stall time: modern CPUs execute out of order, overlap multiple independent accesses, and continue doing work while a miss is pending. For real programs, also look at stall cycles, memory-level parallelism, and pipeline behavior.

## 4. How Is a Cache Miss Handled?

When an access misses, the cache controller or memory logic executes a general sequence of steps:

1. Detect that no valid way has a matching tag in the selected set.
2. Select a way for the new line. If an invalid/empty way exists in the set, it can be used; if full, evict an existing line.
3. If the evicted line is dirty, modified data must be written back to the lower level per the write-back policy.
4. Issue a request for the line containing the needed address from L2, L3, or RAM.
5. Receive the data, update the tag and valid state of the new line.
6. Supply the required byte or word to the waiting instruction.

If the miss occurs in L1 but hits in L2, data is usually transferred from L2 to L1. If all cache levels miss, the request must reach main memory. Transferring the line and updating metadata produces the miss penalty.

A miss does not necessarily stall the entire CPU. If independent instructions and other data are ready, the CPU can keep executing. However, when instructions depend on the pending data or too many misses occur concurrently, the pipeline may stall.

## 5. Four Basic Miss Causes: The 3C Model and Coherence

The three traditional categories are known as the **3Cs**: compulsory, capacity, and conflict misses. In multicore systems, coherence misses are an important additional category; not every source folds them into the classic 3C model.

### Compulsory Miss — First-Access Miss

A compulsory miss occurs the first time a block is accessed within the history or measurement scope under consideration. The cache does not yet hold that line, so it must load the data.

For example, a program reads a newly created large array for the first time. Cache lines that have never been accessed cause cold misses on first touch.

Characteristics:

- Can occur even when the cache is very large and conflict-free.
- Increases when a program traverses a new dataset for the first time.
- Prefetching can load lines ahead of demand accesses and reduce observed demand misses, though the data must still be brought into cache.
- Initialization-time data loading cost cannot be eliminated simply by increasing cache capacity.

### Capacity Miss — Insufficient Capacity Miss

A capacity miss occurs when the active working set needed during a reuse window exceeds the effective holding capacity of the cache. A line is evicted to make room for another; when the program needs the old line again, it must reload it.

For example, a program loops over a 4 MiB dataset, while the L2 cache holds only 1 MiB of data. If the access pattern requires keeping more lines concurrently than fit in capacity, lines can be evicted before reuse.

Ways to reduce:

- Shrink the working set or keep only needed data active in each phase.
- Partition the problem into tiles/blocks so data is reused while still in cache.
- Restructure algorithms to reuse data closer together in time.
- Increasing cache capacity can help, though it is usually not directly controlled by the programmer.

### Conflict Miss — Mapping Conflict Miss

A conflict miss occurs when multiple distinct blocks map to the same set or line and continually evict one another, even though total active data may be smaller than cache capacity.

For example, a direct-mapped cache has 64 lines. Blocks 5, 69, and 133 all map to line 5 because each block number modulo 64 equals 5. If a program alternates accesses across these blocks, loading one block can evict the previous one.

Ways to reduce:

- Higher associativity in cache design can reduce conflicts.
- Change data layout or add padding so frequently co-accessed regions do not continually map to the same set.
- Choose strides and tile sizes compatible with the cache geometry.
- Re-measure on target hardware since real indexing/hashing can be more complex than simple modulo arithmetic.

### Coherence Miss — Multicore Coherence Miss

In multicore systems, each core may hold a copy of a cache line. If one core writes to a shared line, the cache coherence protocol must ensure other copies do not continue serving stale data. Copies in other cores may be invalidated; a subsequent access by another core can miss and have to re-fetch the line.

For example, Core 0 and Core 1 both read a counter. Core 0 then writes the counter; Core 1's copy of the line may be invalidated. When Core 1 reads again, it must obtain the updated line or acquire ownership according to the coherence protocol.

Coherence misses differ from conflict misses: the direct cause is sharing and updating data across cores, not merely multiple blocks mapping to the same set.

## 6. Conflict Misses vs. False Sharing

False sharing is a source of coherence traffic and can cause misses/invalidations even when threads do not access the same logical variable. Two independent variables can reside in the same cache line; when one core writes its variable, the line in another core is invalidated.

Illustrative example:

```c
struct Counters {
    int worker_a;
    int worker_b;
};

// Worker A updates worker_a on core 0.
// Worker B updates worker_b on core 1.
```

If both fields reside in the same cache line, writes can cause the line to ping-pong ownership between the two cores. The program has no data race if each worker writes only its own variable, yet performance drops due to false sharing.

Ways to mitigate:

- Accumulate counters in per-worker local variables and combine them at the end.
- Align or pad structures so fields frequently written by different workers lie on separate cache lines.
- Reduce the frequency of updates to shared data.

Padding increases memory footprint and is not always needed. Measure before and after changing data layout.

## 7. Locality Governs Cache Hit Potential

Caches exploit two forms of locality:

- **Temporal locality:** recently used data is likely to be used again soon.
- **Spatial locality:** data near a recently accessed address is likely to be used next.

A loop reading an array sequentially generally has good spatial locality. An algorithm repeatedly reading a small dataset has good temporal locality. Conversely, random access over a large dataset can cause many misses because lines are loaded with few bytes used and low reuse potential.

### Row-Wise vs. Column-Wise Matrix Traversal

In C, two-dimensional arrays are stored in row-major order: elements of a row are contiguous in memory.

```c
// Usually better locality in C: row-wise traversal
for (size_t i = 0; i < rows; ++i) {
    for (size_t j = 0; j < cols; ++j) {
        sum += matrix[i][j];
    }
}

// Larger stride: column-wise traversal
for (size_t j = 0; j < cols; ++j) {
    for (size_t i = 0; i < rows; ++i) {
        sum += matrix[i][j];
    }
}
```

In the row-wise loop, consecutive elements are likely to share a few cache lines. In the column-wise loop, the distance between consecutive elements is around `cols * sizeof(element)` bytes; if the stride is large, each read can touch a different line. Thus, the exact same number of additions can generate markedly different cache miss counts.

Results also depend on matrix size, line size, cache capacity, compiler, and allocation layout. For very small data fitting entirely in cache, differences may be minor. For larger data, locality usually has a major impact.

### Working Set and Reuse Distance

The **working set** is the set of data a program needs to access during a time window or processing phase. If that phase's working set fits in cache and has good locality, many accesses can hit.

Reuse distance can be understood as the number of distinct blocks accessed between two uses of a block. If intervening data exceeds the effective holding capacity of the cache or corresponding set, the old line may be evicted before reuse. This concept helps explain why a program with a large overall dataset can still run well if each phase operates on a small tile.

## 8. Write Misses and Write Policies

Cache misses can occur on reads or writes. On a store miss, the cache must decide whether to bring the line into the cache or write straight through to a lower level.

- **Write-allocate:** load the line containing the address into the cache and then perform the write. This suits workloads likely to read or write other bytes in the line soon.
- **No-write-allocate / write-around:** do not place the line into the cache on a store miss; the write goes down to a lower level per the design.

The policy for updating lower levels also matters:

- **Write-through:** writes to cache simultaneously forward the update to the lower level per the system mechanism.
- **Write-back:** writes to cache and marks the line dirty; writes down to the lower level upon eviction or when synchronization is needed by policy.

Write-allocate and write-back are often paired together, just as write-through and no-write-allocate often go together, though these are not mandatory rules. Details depend on architecture and cache level.

A store miss can be costlier than a load miss if it must acquire line ownership, invalidate copies in other cores, or write back a dirty victim line. Therefore, multicore performance analysis should inspect read misses, write misses, and coherence traffic.

## 9. Prefetching: Fetching Data Before the CPU Requests It

Prefetching predicts data that will be accessed and brings cache lines into the cache before demand instructions need them. Hardware prefetchers can detect sequential or strided access patterns; some architectures and compilers also support software prefetch hints.

Prefetching can reduce observed latency when predictions are accurate and data arrives early enough. However, prefetching is not free:

- **Accuracy:** fraction of prefetched data that is actually used later.
- **Timeliness:** data arrives before the demand access needs it; too early risks eviction before use, while too late fails to hide latency.
- **Coverage:** fraction of demand misses successfully eliminated by prefetching.
- **Pollution:** unneeded data occupies cache lines and evicts useful data.
- **Bandwidth:** prefetch requests consume cache and memory bandwidth, potentially competing with demand accesses.

Good prefetching can turn a demand miss into a hit or reduce CPU waiting. Misdirected prefetching can increase other misses and slow the program down. Do not add prefetching based purely on assumptions; validate with benchmarks and appropriate counters.

## 10. Cache Misses Are Not TLB Misses or Page Faults

These three phenomena involve memory access but occur at different structures:

| Event | What Is Not Found | Typical Handling |
|---|---|---|
| Cache miss | Cache line containing data/instructions | Fetch line from lower cache level or RAM |
| TLB miss | Virtual-to-physical address mapping in TLB | Page-table walk to find translation; may still succeed if page is in RAM |
| Page fault | Mapping or permission condition not immediately satisfied by current page-table entry | Trap into kernel; may load page from storage, allocate a new page, or signal an access error |

A TLB miss does not necessarily cause a page fault; a page-table walk may find a valid mapping. A cache miss also does not necessarily cause a page fault: data can already reside in RAM while absent from cache. A page fault is a virtual memory event usually requiring kernel handling; normal cache misses are handled automatically by hardware.

When measuring performance, verify whether a counter tracks cache misses, TLB misses, or page faults. Do not use one event type to draw conclusions about another.

## 11. Why a High Hit Rate Does Not Guarantee Low Runtime

Suppose two programs each perform one million accesses:

| Program | Hit Rate | Miss Rate | Assumed Miss Penalty | Assumed AMAT |
|---|---:|---:|---:|---:|
| A | 99% | 1% | 200 cycles | \(1 + 0.01\times200 = 3\) cycles |
| B | 95% | 5% | 20 cycles | \(1 + 0.05\times20 = 2\) cycles |

In this simple example, Program B has a lower hit rate yet a lower AMAT because its miss penalty is smaller. This can happen when most of B's misses are served by a fast L2, whereas A's misses go all the way to RAM.

Conversely, a high hit rate can still produce substantial wait time if total access count is huge or miss penalty is large. Furthermore, CPUs can overlap independent misses, so miss counts do not translate directly one-for-one into stall cycles.

To evaluate performance, inspect together:

- Access counts and absolute miss counts.
- Hit/miss rates at each cache level.
- Miss penalties or access latency distributions.
- Stall cycles and IPC (instructions per cycle).
- Memory bandwidth, outstanding misses, and access overlap capability.
- Benchmark validity and background system load.

## 12. Measuring Cache Hits/Misses on Linux

First, view the CPU and cache configuration reported by the kernel:

```bash
lscpu
```

On Linux, sysfs provides detailed information per cache index:

```bash
ls /sys/devices/system/cpu/cpu0/cache/
cat /sys/devices/system/cpu/cpu0/cache/index0/level
cat /sys/devices/system/cpu/cpu0/cache/index0/type
cat /sys/devices/system/cpu/cpu0/cache/index0/size
cat /sys/devices/system/cpu/cpu0/cache/index0/coherency_line_size
cat /sys/devices/system/cpu/cpu0/cache/index0/ways_of_associativity
cat /sys/devices/system/cpu/cpu0/cache/index0/number_of_sets
```

Do not assume `index0` is always the L1 data cache; check `level` and `type` for each index. Line size and associativity help interpret access patterns, though they do not directly tell you a program's hit rate.

### Using perf

`perf stat` can measure generic hardware events:

```bash
perf stat -e cycles,instructions,cache-references,cache-misses ./program
```

Depending on CPU and kernel, generic events can map to different hardware counters. To list supported events:

```bash
perf list
```

Some CPUs expose dedicated events for L1 data cache, L1 instruction cache, LLC, TLB, or stalls. Consult the PMU documentation for the exact CPU model before interpreting results. Generic `cache-misses` does not necessarily equal total misses across all cache levels and does not always indicate exact DRAM access counts.

An approximate miss rate can be computed from compatible counters:

\[
Miss\ Rate \approx \frac{cache\text{-}misses}{cache\text{-}references}
\]

Use this ratio only when both events share a compatible counting scope and definition on the CPU being measured. If the events count different scopes, dividing them can be misleading.

### MPKI

Another metric is MPKI (Misses Per Kilo Instructions):

\[
MPKI = \frac{Cache\ Misses}{Instructions}\times1000
\]

MPKI normalizes miss counts by executed instructions. It is useful when comparing program versions with different instruction counts, though you must still specify which cache miss type and counter are used.

## 13. Hands-On: Comparing Sequential and Strided Access

We can build a small benchmark to observe locality effects. Below is a C program skeleton; build it with the same compiler and optimization flags, run multiple trials, and ensure the result is consumed so the compiler does not optimize away the computation.

```c
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv) {
    const size_t count = 1u << 24;
    uint64_t *data = aligned_alloc(64, count * sizeof(*data));
    if (data == NULL) return 1;

    for (size_t i = 0; i < count; ++i) data[i] = i;

    size_t stride = (argc > 1) ? (size_t)strtoull(argv[1], NULL, 10) : 1;
    if (stride == 0 || stride >= count || (stride & 1u) == 0) {
        fputs("stride must be an odd number smaller than count", stderr);
        fputc(10, stderr);
        free(data);
        return 2;
    }

    uint64_t sum = 0;
    for (size_t pass = 0; pass < 4; ++pass) {
        size_t index = 0;
        for (size_t n = 0; n < count; ++n) {
            sum += data[index];
            index = (index + stride) & (count - 1);
        }
    }

    printf("stride=%zu sum=%llu", stride, (unsigned long long)sum);
    fputc(10, stdout);
    free(data);
    return 0;
}
```

Build and run with different strides:

```bash
gcc -std=c11 -O2 -Wall -Wextra cache_walk.c -o cache_walk
./cache_walk 1
./cache_walk 1021
perf stat -e cycles,instructions,cache-references,cache-misses ./cache_walk 1
perf stat -e cycles,instructions,cache-references,cache-misses ./cache_walk 1021
```

The array is 64-byte aligned in the example, though actual line size should be checked on the host machine. `stride=1` accesses sequentially; `stride=1021` accesses with a large stride. Because `count` is a power of 2 and `stride` is odd, index addition masked with `count - 1` visits every element exactly once per pass. Both runs therefore read the same number of elements; the difference lies primarily in access order and line/prefetch utilization. A 128 MiB array usually exceeds the last-level cache of common CPUs, though actual configuration should be verified. Compare runtime, misses per instruction, and misses per element, and run multiple repetitions to reduce noise.

`perf stat` measures the entire process, including the array initialization loop. Since both runs share the same initialization step, the comparison remains useful, though counters do not reflect only the main traversal loop. If you need metrics isolated to the loop, use a benchmark harness or appropriate counter-control mechanism on your measurement system.

On some C11 environments, `aligned_alloc` requires the allocation size to be a multiple of the alignment. With the size in this example, the byte count is a multiple of 64. If a compiler or C library does not support this function, substitute a platform-appropriate aligned allocator.

## 14. Ways to Reduce Misses in Programs

Not every miss can be eliminated. The goal is to reduce costly misses without inflating costs elsewhere.

1. **Increase temporal locality:** reuse data before the line is evicted; avoid re-reading from main memory when it can remain in cache.
2. **Increase spatial locality:** access adjacent elements in an order matching how data is stored.
3. **Blocking/tiling:** partition large matrices or datasets into tiles that fit in cache to increase reuse within each phase.
4. **Shrink the working set:** remove unnecessary copies, use compact structures, and free regions no longer needed.
5. **Reduce conflicts:** adjust stride, padding, or struct layout when there is evidence of multiple blocks contending for the same set.
6. **Reduce false sharing:** separate frequently written data across workers or use thread-local buffers.
7. **Use verified prefetching:** prefetch only when access patterns are predictable and data arrives at the right time.
8. **Choose suitable algorithms:** sometimes switching to an algorithm with better locality yields greater gains than micro-optimizing individual instructions.

Cache optimization must preserve correctness. A change that lowers misses yet increases instruction count, memory footprint, or contention can make the program slower. Always measure on representative workloads and verify output.

## 15. Cache Miss Analysis Checklist

When a program is slow due to memory accesses, answer these questions:

- [ ] Which cache is being measured: L1 instruction, L1 data, L2, or LLC?
- [ ] Which access types are included in hit rate and miss rate calculations?
- [ ] Are L1 misses served by L2/L3 or forced to RAM?
- [ ] How large are the miss penalties and stall cycles?
- [ ] Does the processing phase's working set fit in cache?
- [ ] Does the access pattern exhibit good temporal and spatial locality?
- [ ] Are compulsory, capacity, conflict, or coherence misses significant?
- [ ] Is there false sharing or cache-line contention across cores?
- [ ] Is prefetching accurate, timely, and free of cache pollution?
- [ ] Are cache misses being confused with TLB misses or page faults?
- [ ] Do the PMU counters have the right scope and support on this CPU?
- [ ] Is the benchmark reproducible with identical workload and configuration?

## 16. Connection to the Memory Hierarchy and CPU Performance

A cache hit allows the CPU to retrieve data from a nearby, fast memory level. A cache miss requires fetching a line from a lower level, potentially increasing latency and stalls. Hit rate, miss rate, and miss penalty together determine AMAT in the basic model; multiple cache levels ensure an L1 miss still has a chance of being served quickly by L2 or L3.

Miss causes reflect distinct limits: compulsory misses occur on first touch; capacity misses arise when the working set exceeds effective capacity; conflict misses stem from blocks competing for the same mapping slot; coherence misses occur when cores update shared data. Locality, blocking, data layout, and prefetching can improve cache behavior, but must be evaluated using properly scoped counters and benchmarks.

When explaining performance, do not stop at "there are many cache misses." Identify **which level misses, where the miss is served from, which category causes it, and how much time the CPU actually stalls waiting**. Those four questions connect cache architecture to program behavior and real-system measurements.
