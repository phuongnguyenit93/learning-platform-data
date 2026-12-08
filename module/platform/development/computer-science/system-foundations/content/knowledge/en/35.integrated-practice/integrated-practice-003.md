# Comparing Sequential vs. Random Memory Access and the Impact of Cache

Two programs can read the exact same amount of data yet take vastly different amounts of time. A program that traverses an array from start to finish typically takes advantage of cache lines and CPU prefetching. A program that accesses scattered elements may have to wait repeatedly to fetch data from slower memory tiers. This difference comes from the **memory access pattern** and how that pattern interacts with caches, the TLB, and RAM.

This lab compares **sequential access** against **random access**, observes the impact of dataset size, and uses performance counters to test hypotheses. Learners will run benchmarks on Linux, record measurements, and explain why throughput, latency, and cache misses vary with the access pattern.

This article belongs to the **Integrated Practice** chapter in the computer science system foundations track. The goal is to connect the memory hierarchy, temporal/spatial locality, cache lines, working sets, the TLB, and performance measurement methodology into a repeatable experiment.

## 1. Objectives and Preparation

After completing this lab, learners will be able to:

- Distinguish sequential memory access, random access, and strided access.
- Explain the roles of cache lines, cache hits, cache misses, and the hardware prefetcher.
- Predict the impact when the working set is smaller or larger than various cache levels.
- Measure access time and throughput using a monotonic clock.
- Use perf stat or an equivalent tool to observe cache misses and TLB misses.
- Recognize factors that skew benchmarks such as compiler optimizations, warm-up, paging, CPU frequency, NUMA, and contention from other processes.

**Recommended environment:** Linux on a physical machine or virtual machine with a C compiler (GCC or Clang). Commands such as perf, lscpu, taskset, and numactl may require separate installation or hardware counter permissions. On Windows, WSL2 can be used for compilation and basic observation; performance counter permissions and cache characteristics may differ from bare-metal Linux.

Only run benchmarks on machines you are authorized to use. The program allocates memory according to the requested size; start with small datasets if the machine has limited RAM. Do not use sizes so large that they trigger swapping or disrupt running services.

## 2. Reviewing the Memory Hierarchy and Caches

The CPU can access data from multiple tiers:

~~~mermaid
flowchart TB
    CPU["CPU and registers"]
    L1["L1 Cache"]
    L2["L2 Cache"]
    L3["L3 / LLC Cache"]
    RAM["RAM"]
    STORAGE["SSD / storage"]
    CPU --> L1 --> L2 --> L3 --> RAM
    RAM -.->|"Paging / file I/O via OS"| STORAGE
~~~

Registers and caches close to the CPU have low latency, but small capacity. RAM has larger capacity but typically higher latency than caches. SSDs and persistent storage have large capacity, yet are not a tier that the CPU reads directly like cache or RAM on every load instruction.

Caches store copies of data blocks from lower tiers. When the CPU needs an address:

- **Cache hit:** the needed data is present in the cache level being checked.
- **Cache miss:** the data is absent from that level; the system must look in the next tier or RAM.
- **Cache line:** the unit of cache data normally fetched, stored, and exchanged between cache levels.
- **LLC (Last-Level Cache):** the final cache level before accessing RAM in the common model; usually L3, though CPU designs may vary.

Many modern CPUs use 64-byte cache lines, though the exact size depends on architecture. Caches are also organized by sets and ways; total capacity does not always fully reflect the ability to retain any dataset because of set conflicts and shared caches.

## 3. How Do Sequential and Random Access Differ?

### Sequential access

Sequential access reads elements in ascending or descending address order. For example:

~~~c
for (size_t i = 0; i < n; ++i) {
    sum += data[i];
}
~~~

Adjacent elements typically lie within the same cache line or consecutive lines. When the CPU fetches one line, neighboring elements may already be ready for subsequent reads. The hardware prefetcher can also recognize sequential patterns and prefetch upcoming lines.

Sequential access generally exploits good **spatial locality** and can achieve high memory throughput. However, it can still be limited by RAM bandwidth if the dataset is very large or by cache misses if the working set does not fit in the cache level under examination.

### Random access

Random access selects addresses in an unpredictable order, for instance reading elements according to a permutation of array indices:

~~~c
for (size_t i = 0; i < n; ++i) {
    sum += data[index[i]];
}
~~~

If elements are scattered across many cache lines, each access may have to fetch a different line. The prefetcher has a harder time predicting the next address, and a single line fetch may use only a small fraction of the data brought into the cache.

Random access can exhibit poor **spatial locality**. If the dataset is small and accessed repeatedly, temporal locality can still be good: previously used lines may remain in the cache. Therefore, random access is not inherently always slow; results depend on working set size, access order, caches, and the TLB.

### Strided access

Stride is the distance between consecutive accessed addresses. Stepping through every element has a stride equal to the element size; accessing every 8th element has a larger stride. When the stride exceeds the cache line size, many fetched bytes may go unused.

| Access pattern | Example | Locality characteristics |
|---|---|---|
| Sequential | data[0], data[1], data[2]... | Spatial locality is typically good |
| Small stride | data[0], data[2], data[4]... | May use part of a cache line |
| Large stride | data[0], data[64], data[128]... | May touch a new line on every read |
| Random | data[index[i]] with shuffled index | Hard to predict; lines and pages may be scattered |
| Repeated small region | Re-scanning the same small array | Can exploit temporal locality |

~~~mermaid
flowchart LR
    subgraph SEQ["Sequential"]
        S1["Line 0"] --> S2["Line 1"] --> S3["Line 2"] --> S4["Line 3"]
    end
    subgraph RANDOM["Random"]
        R1["Line 7"] --> R2["Line 2"] --> R3["Line 19"] --> R4["Line 4"]
    end
~~~

The diagram illustrates the order in which lines are accessed, not the physical layout of the cache.

## 4. Working Set and Cache Sizes

The **working set** is the set of data used by a program during a phase. When the working set fits within the effective cache, data has a chance to be reused without refetching from RAM. When the working set exceeds cache capacity, lines may be evicted before their next use.

~~~mermaid
flowchart TD
    W["Active working set"] --> FIT{"Fits in effective cache?"}
    FIT -->|"Reasonably fits"| HIT["Many hot lines can be retained"]
    FIT -->|"Significantly exceeds"| MISS["Lines are evicted frequently"]
    HIT --> FAST["Increased cache hit opportunity"]
    MISS --> SLOW["Increased lower-level cache or RAM accesses"]
~~~

This is a reasoning model, not a hard boundary. Caches have multiple levels, are shared across cores, or are affected by other processes. A working set smaller than total cache capacity can still suffer many misses due to set conflicts, associativity, shared cache lines, or other data occupying space.

When running experiments, test multiple data sizes:

- Smaller than or close to L1.
- Larger than L1 but able to fit in L2.
- Larger than L2 but able to fit in LLC.
- Larger than LLC to force most data to be fetched from RAM in a single scan.

L1/L2/L3 capacities differ across CPUs. Do not assign fixed numbers for every machine; inspect the cache information on the lab machine.

## 5. Designing a Fair Experiment

To compare two access patterns, keep other factors as identical as possible:

1. Use the same data array and the same number of reads.
2. Generate the random order before starting measurement; do not include random number generation time in the access loop.
3. Measure with a monotonic clock, not a wall-clock calendar time that can be adjusted.
4. Perform warm-up to warm execution paths and caches before measuring; in the sample program, the pages of both arrays have already been touched during initialization.
5. Run multiple iterations and compare the median or distribution, not just a single result.
6. Use the same compiler flags and CPU configuration when comparing.
7. Document array size, iteration count, CPU, caches, and runtime environment.

A sequential benchmark may be vectorized by the compiler, whereas random access via an index array may be harder to vectorize. That is part of the real performance difference, though if you want to isolate memory latency, you can design an additional address-dependent pointer-chasing measurement. This lab first compares the two array access patterns at the application level.

## 6. C Benchmark Program for Sequential and Random Access

The program below allocates a data array and an index array. It builds a random permutation of indices **before measuring**, then times two loops reading the same number of elements:

- sequential: reads `data[0]` to `data[n-1]`.
- random: reads `data[index[0]]` to `data[index[n-1]]`.

A checksum is printed so loop results are observable and the compiler cannot eliminate all reads. Array allocation, index shuffling, and warm-up are excluded from the timed interval.

Create `memory_access.c`:

~~~c
#define _POSIX_C_SOURCE 200809L
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

static double monotonic_seconds(void) {
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC, &ts) != 0) {
        perror("clock_gettime");
        exit(EXIT_FAILURE);
    }
    return (double)ts.tv_sec + (double)ts.tv_nsec / 1e9;
}

static uint64_t next_random(uint64_t *state) {
    uint64_t x = *state;
    x ^= x >> 12;
    x ^= x << 25;
    x ^= x >> 27;
    *state = x;
    return x * UINT64_C(2685821657736338717);
}

static void shuffle(uint32_t *index, size_t n, uint64_t seed) {
    uint64_t state = seed ? seed : UINT64_C(1);
    for (size_t i = n; i > 1; --i) {
        size_t j = (size_t)(next_random(&state) % i);
        uint32_t tmp = index[i - 1];
        index[i - 1] = index[j];
        index[j] = tmp;
    }
}

static uint64_t scan_sequential(const uint64_t *data, size_t n) {
    uint64_t sum = 0;
    for (size_t i = 0; i < n; ++i)
        sum += data[i];
    return sum;
}

static uint64_t scan_random(const uint64_t *data,
                            const uint32_t *index,
                            size_t n) {
    uint64_t sum = 0;
    for (size_t i = 0; i < n; ++i)
        sum += data[index[i]];
    return sum;
}

static void report(const char *name, double elapsed,
                   size_t n, uint64_t checksum) {
    double ns_per_access = elapsed * 1e9 / (double)n;
    double data_gb_per_s =
        ((double)n * (double)sizeof(uint64_t)) / elapsed / 1e9;

    printf("%-10s time=%8.4f s  ns/access=%8.2f  "
           "data-only=%8.3f GB/s  checksum=%" PRIu64 "\n",
           name, elapsed, ns_per_access, data_gb_per_s, checksum);
}

int main(int argc, char **argv) {
    size_t n = (size_t)1 << 24; /* 16M elements: 128 MiB data */
    if (argc > 1) {
        char *end = NULL;
        unsigned long long parsed = strtoull(argv[1], &end, 10);
        if (!end || *end != '\0' || parsed < 1 ||
            parsed > UINT32_MAX) {
            fprintf(stderr, "Usage: %s [element_count <= %u]\n",
                    argv[0], UINT32_MAX);
            return EXIT_FAILURE;
        }
        n = (size_t)parsed;
    }

    if (n > SIZE_MAX / sizeof(uint64_t) ||
        n > SIZE_MAX / sizeof(uint32_t)) {
        fprintf(stderr, "Requested allocation is too large\n");
        return EXIT_FAILURE;
    }

    uint64_t *data = malloc(n * sizeof(*data));
    uint32_t *index = malloc(n * sizeof(*index));
    if (!data || !index) {
        perror("malloc");
        free(data);
        free(index);
        return EXIT_FAILURE;
    }

    for (size_t i = 0; i < n; ++i) {
        data[i] = (uint64_t)i + UINT64_C(1);
        index[i] = (uint32_t)i;
    }
    shuffle(index, n, UINT64_C(0x123456789abcdef));

    size_t data_bytes = n * sizeof(*data);
    size_t index_bytes = n * sizeof(*index);
    printf("elements=%zu  data=%.2f MiB  index=%.2f MiB\n",
           n, (double)data_bytes / (1024.0 * 1024.0),
           (double)index_bytes / (1024.0 * 1024.0));

    /* Warm-up: excluded from timed measurement. */
    volatile uint64_t warmup =
        scan_sequential(data, n) ^ scan_random(data, index, n);
    (void)warmup;

    for (int repeat = 0; repeat < 5; ++repeat) {
        double start, elapsed;
        uint64_t checksum;

        if ((repeat & 1) == 0) {
            start = monotonic_seconds();
            checksum = scan_sequential(data, n);
            elapsed = monotonic_seconds() - start;
            report("sequential", elapsed, n, checksum);

            start = monotonic_seconds();
            checksum = scan_random(data, index, n);
            elapsed = monotonic_seconds() - start;
            report("random", elapsed, n, checksum);
        } else {
            start = monotonic_seconds();
            checksum = scan_random(data, index, n);
            elapsed = monotonic_seconds() - start;
            report("random", elapsed, n, checksum);

            start = monotonic_seconds();
            checksum = scan_sequential(data, n);
            elapsed = monotonic_seconds() - start;
            report("sequential", elapsed, n, checksum);
        }
    }

    free(index);
    free(data);
    return EXIT_SUCCESS;
}
~~~

Compile:

~~~bash
gcc -O2 -std=c11 -Wall -Wextra memory_access.c -o memory_access
~~~

Run with the default size:

~~~bash
./memory_access
~~~

Or specify the element count:

~~~bash
./memory_access 1048576
~~~

With the default \(2^{24}\) elements, the data array occupies 128 MiB and the index array occupies 64 MiB. Total allocated memory is roughly 192 MiB, excluding allocator and program overhead. If the machine lacks sufficient RAM, use a smaller size.

### Reading the output

- **time:** duration of a single scan.
- **ns/access:** average time per element read by dividing elapsed time by the number of accesses. This is not the latency of an individual load instruction because the CPU can overlap multiple memory accesses.
- **data-only GB/s:** effective throughput computed from the byte size of the data array; for random passes, this metric **excludes** reading the index array stream.
- **checksum:** sum of all read values. Both patterns yield the same checksum because they traverse the exact same set of indices.

The program alternates execution order to reduce bias from always timing one pattern before the other. Even so, benchmarks are still influenced by CPU temperature, turbo frequency, scheduler, shared caches, and other processes. Run multiple times and compare medians.

## 7. Experiment 1 — Varying the Working Set Size

Run the same program with different sizes. For example:

~~~bash
./memory_access 1024
./memory_access 8192
./memory_access 32768
./memory_access 262144
./memory_access 1048576
./memory_access 16777216
~~~

With 8-byte elements, the data sizes correspond to approximately 8 KiB, 64 KiB, 256 KiB, 2 MiB, 8 MiB, and 128 MiB. The index array consumes an additional half of the data array's size.

Record the median time or median ns/access for each pattern:

| Elements | Data size | Sequential ns/access | Random ns/access | Cache notes |
|---:|---:|---:|---:|---|
| 1,024 | 8 KiB | | | |
| 8,192 | 64 KiB | | | |
| 32,768 | 256 KiB | | | |
| 262,144 | 2 MiB | | | |
| 1,048,576 | 8 MiB | | | |
| 16,777,216 | 128 MiB | | | |

Do not assume beforehand that a given size strictly fits in L1, L2, or L3. Cache capacities vary by CPU; moreover, the index array also occupies cache and the total working set is larger than the data array alone. Inspect your machine's cache info before interpreting.

### Analysis questions

1. At small sizes, is the difference between sequential and random large? Why?
2. As size increases, at what point does ns/access start increasing noticeably?
3. Does the sequential pattern achieve higher throughput than the random pattern? Are measurements stable across iterations?
4. Why must the index array also be counted in the working set?
5. If the working set exceeds LLC, does data necessarily miss the cache on every single read?

## 8. Experiment 2 — Observing Cache Misses with perf

If Linux has perf available, run:

~~~bash
perf stat -e cycles,instructions,cache-references,cache-misses \
  ./memory_access 1048576
~~~

Then try with a larger dataset:

~~~bash
perf stat -e cycles,instructions,cache-references,cache-misses \
  ./memory_access 16777216
~~~

The `cache-references` and `cache-misses` events are generic counters whose mapping to hardware events depends on the CPU and kernel. Do not treat them as exact measurements dedicated specifically to L1, L2, or LLC. You can list supported events with:

~~~bash
perf list
~~~

Some systems restrict performance counter access via `perf_event_paranoid` or administrative policy. If you encounter permission errors, do not modify security settings on a shared machine; use a lab machine or request appropriate permissions from an administrator.

### Metrics to understand

- **cycles:** number of CPU cycles counted within the event scope.
- **instructions:** number of instructions retired or counted per the event definition.
- **cache-references/cache-misses:** number of references and misses per CPU-supported generic counters.
- **IPC:** instructions per cycle, typically calculated as instructions divided by cycles. Low IPC can have many causes, not only cache misses.

When comparing two patterns, ensure identical workload scope and element counts. If the program runs warm-up inside perf's measurement window, the counters will include warm-up, shuffling, and both patterns. Therefore, whole-process perf stat numbers provide an aggregate view; isolating individual loops requires a profiler or finer-grained instrumentation.

## 9. Experiment 3 — Observing the TLB and Memory Pages

Cache lines and pages are two different units:

- Caches typically fetch data in lines, such as 64 bytes on many CPUs.
- Virtual memory maps in pages, such as 4 KiB or larger sizes depending on configuration.
- The TLB caches translations from virtual addresses to physical addresses.

Random access over a very large data region can touch many distinct pages, increasing TLB misses. Then the cost comes not only from cache misses but potentially also from page table walks.

You can try TLB events if supported by the CPU:

~~~bash
perf list | grep -i tlb
~~~

Event names vary across architectures. If suitable events exist, run perf stat with the exact name shown by perf list. For example, `dTLB-load-misses` exists on some platforms, but is not guaranteed on every machine.

### Analysis questions

1. Why can random access on a large array increase TLB misses?
2. For the same byte count, if a data structure spans many scattered small pages, what can happen?
3. Does increasing page size always improve performance? Consider internal fragmentation, TLB reach, and workload characteristics.
4. Why are cache misses and TLB misses not the same kind of event?

## 10. Experiment 4 — Testing Stride

Instead of comparing only the two extremes of sequential and random, you can write an additional loop accessing with a fixed stride:

~~~c
uint64_t sum = 0;
for (size_t i = 0; i < n; i += stride) {
    sum += data[i];
}
~~~

Test strides of 1, 2, 4, 8, and 16 elements. Keep the array and scan count unchanged, but note that the number of accesses changes as stride changes. For a fair comparison, report both the number of accesses and the useful bytes read.

With 8-byte elements and 64-byte cache lines, a stride of 8 elements equals a 64-byte step. Each read may touch a new line. A stride of 16 can skip an extra line between consecutive accesses.

### Results recording table

| Stride (elements) | Byte distance | Access count | ns/access | Cache misses |
|---:|---:|---:|---:|---:|
| 1 | 8 | | | |
| 2 | 16 | | | |
| 4 | 32 | | | |
| 8 | 64 | | | |
| 16 | 128 | | | |

## 11. Advanced Experiment — Pointer Chasing

The random index-array benchmark still has a sequential read stream for the index array. The CPU can prefetch the index array, though the address of `data[index[i]]` depends on the index value just read. To investigate data-dependent access latency, an advanced technique is **pointer chasing**: each element holds the index of the next element, and the CPU must read the current element before knowing the address of the next one.

Conceptual pattern:

~~~c
uint32_t current = 0;
for (size_t i = 0; i < steps; ++i) {
    current = next[current];
}
~~~

If `next` forms a random permutation cycle, every load depends on the result of the previous load. The CPU struggles to issue multiple independent memory requests to hide latency, so the measurement reflects the latency of the dependency chain more clearly than array scan throughput.

This is a different experiment from the benchmark in section 6: it measures a pattern with data dependencies, different operation counts, and different memory-level parallelism. Do not directly compare pointer-chasing ns/access with sequential scan and conclude one single pattern is always faster in every application.

## 12. Reading Cache and CPU Info on the Lab Machine

Before interpreting results, record the hardware configuration:

~~~bash
lscpu
lscpu -C
~~~

`lscpu -C` displays cache information on supported util-linux versions. Additional attributes can be read from:

~~~bash
for d in /sys/devices/system/cpu/cpu0/cache/index*; do
  echo "$d"
  cat "$d/level" "$d/type" "$d/size" "$d/coherency_line_size"
done
~~~

The directories `index0`, `index1`, ... typically contain `level`, `type`, `size`, `coherency_line_size`, `number_of_sets`, and `ways_of_associativity`. On virtual machines, the presented cache information may be virtualized and does not necessarily reflect the full physical topology.

If the CPU has multiple sockets or NUMA nodes, memory placement also affects latency. Memory allocated on a node close to the CPU usually has lower latency than memory on a remote node. You can inspect topology with:

~~~bash
numactl --hardware
~~~

If the tool is unavailable or the machine has only a single node, skip the NUMA part. No system configuration changes are required to complete the basic lab.

## 13. Factors That Skew Benchmark Results

A memory benchmark does not measure cache alone. Consider:

- **Compiler optimization:** loops may be vectorized, unrolled, or transformed. Use `-O2` consistently and keep a checksum so results remain used.
- **Warm-up and page faults:** first touch of a page may involve physical page allocation and page table updates; warm-up reduces this effect but alters cache state.
- **CPU frequency and thermals:** turbo boost, throttling, and temperature change the number of cycles per second.
- **Scheduler:** other processes can run intermittently or pollute the cache.
- **NUMA placement:** RAM pages may be allocated on a node other than the CPU running the thread.
- **TLB:** large page working sets can increase address translation overhead.
- **Memory bandwidth:** multiple cores reading RAM simultaneously can contend for bandwidth.
- **Prefetcher:** can boost sequential and some regular strided patterns; struggles to help random patterns.
- **Cache sharing:** other workloads may occupy the LLC or cause conflicts.
- **Virtualization:** VMs may be affected by the hypervisor, vCPU scheduling, and virtual cache topology.

Never run a single iteration and assert that a small difference is an intrinsic CPU property. Repeat runs, record the environment, and compare medians; if results fluctuate heavily, investigate why before drawing conclusions.

## 14. Reading and Interpreting Results

Common observed patterns:

| Observation | Possible explanation | Further checks |
|---|---|---|
| Sequential is clearly faster on large arrays | Prefetching and cache lines exploit spatial locality; sequential RAM access achieves good throughput | Cache misses, memory bandwidth, vectorization |
| Random is close to sequential on small arrays | Working set may fit in cache; random overhead is not yet dominant | Cache size, index overhead, warm-up |
| Both get slower as size increases | Working set exceeds cache levels, increasing RAM accesses or TLB misses | LLC, TLB, page faults, NUMA |
| Random ns/access rises sharply | Unpredictable addresses; cache/TLB misses and memory latency dominate | Cache/TLB counters, page size |
| High sequential GB/s | Multiple accesses overlap and hardware exploits prefetching/bandwidth | CPU frequency, memory channels |

The interpretations above are hypotheses. A benchmark may be bottlenecked by computation, reading the index array, cache conflicts, or compiler behavior rather than RAM alone. Cross-check measurements and experimental design before concluding.

## 15. Summary Results Recording Sheet

Record the environment and results so others can reproduce them:

| Attribute | Value |
|---|---|
| CPU / architecture | |
| Cores and logical CPUs | |
| Cache line | |
| L1 / L2 / LLC | |
| RAM and NUMA | |
| Kernel / OS | |
| Compiler and version | |
| Compiler flags | -O2 -std=c11 -Wall -Wextra |
| Array size | |
| Iterations | 5 |
| Sequential median ns/access | |
| Random median ns/access | |
| Cache references / misses | |
| dTLB load misses (if available) | |

## 16. Review Questions

1. Why do CPUs typically fetch a cache line instead of only the exact single byte requested?
2. Why does sequential access generally achieve higher throughput than random access when the working set is large?
3. When the working set is smaller than cache, is random access still always slower than sequential? Explain.
4. Why does the random benchmark use an additional index array, and how does that affect result interpretation?
5. Distinguish memory latency from memory bandwidth using an example.
6. How do cache misses and TLB misses differ?
7. Why does warm-up reduce page fault impact yet also leave data hotter in the cache?
8. Which stride patterns can a hardware prefetcher assist, and why is it hard to assist random patterns?
9. If benchmark results vary widely across runs, which factors would you check first?
10. When designing data structures for a large workload, how would you balance locality against update costs?

## 17. Common Misconceptions

1. **Assuming random access is always slow:** if the working set is small and fits in cache, the difference can be small.
2. **Assuming a sequential scan is always a cache hit:** arrays larger than cache still generate misses, though hardware can prefetch and achieve good throughput.
3. **Equating a cache miss with a RAM access:** an L1 miss may be served by L2 or L3, not necessarily going to RAM.
4. **Equating latency with throughput:** latency is the time for one access or dependency chain; throughput is the amount of data processed per unit time.
5. **Ignoring the index array in the random benchmark:** the index read stream also consumes cache and bandwidth.
6. **Timing random number generation inside the loop:** that measures RNG overhead rather than the access pattern alone.
7. **Treating warm-up as a cold-cache measurement:** warm-up alters cache and page states; it does not produce a controlled cold-cache state.
8. **Using a single measurement:** scheduler, thermals, frequency, and other processes cause numbers to fluctuate.
9. **Assuming a working set fitting cache has zero misses:** associativity, conflicts, cache sharing, and prefetching still matter.
10. **Assuming VM results match bare metal:** the hypervisor and virtual resource topology can alter measurements.

## 18. Summary

Sequential access typically exploits spatial locality, cache lines, and the hardware prefetcher to achieve good throughput. Random access is harder to predict and can trigger many cache misses and TLB misses when the working set is large, yet it is not inherently slow if data still fits in cache. Working set size, cache hierarchy, stride, cache associativity, and NUMA all affect results.

A sound experiment must keep access counts and data consistent, build the random order before timing, use a monotonic clock, run multiple iterations, and record hardware configuration. Use perf to inspect cache/TLB counters when available, while always interpreting counters within the exact scope and capabilities of the CPU. **Performance conclusions must be grounded in access patterns, repeatable measurements, and hardware context—not merely the labels sequential or random.**
