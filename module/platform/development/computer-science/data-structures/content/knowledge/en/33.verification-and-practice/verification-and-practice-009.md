# Counting Comparisons, Allocations, and Memory Alongside Execution Time

When comparing two data structures, measuring execution time alone can lead to wrong conclusions. One run may be faster because data happened to fit in cache, because the allocator got lucky, or because the workload accidentally contained many easy cases. Conversely, a structure with fewer comparisons can still be slow if it allocates many nodes, moves many bytes, or triggers cache misses.

To understand the root cause, measure time alongside metrics that explain cost: **comparison count, allocation count, requested bytes, live memory usage, and peak memory usage**. In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, these measurements verify claims about complexity, invariants, and the suitability of arrays, linked lists, hash tables, trees, and heaps for real workloads.

## 1. Why Is a Single Timing Number Insufficient?

Time is the combined result of many components:

\[
T \approx
C_{\text{cmp}}t_{\text{cmp}}
+ C_{\text{hash}}t_{\text{hash}}
+ A t_{\text{alloc}}
+ \frac{D_{\text{moved}}}{\text{bandwidth}}
+ T_{\text{cache}} + T_{\text{other}}.
\]

Where:

- \(C_{\text{cmp}}\): number of key comparison calls.
- \(C_{\text{hash}}\): number of hash computations.
- \(A\): number of successful memory allocation requests.
- \(D_{\text{moved}}\): bytes copied or moved.
- Each \(t\) represents the corresponding average cost; they vary with data type and hardware.

This is a mental model, not an exact predictive formula. Components overlap due to out-of-order CPU execution, caches, prefetching, and compiler optimizations. The point is that identical Big-O complexity can still yield very different practical costs.

For example, searching in a sorted vector and a balanced search tree both grow in comparison count as \(O(\log N)\). Yet the vector accesses contiguous memory, whereas the tree follows pointers across scattered nodes. Similar comparison counts do not guarantee similar execution times.

## 2. Metrics to Record

### 2.1. Comparisons

Counting comparator calls shows how many key-ordering decisions an algorithm made. This metric is useful when comparing:

- Linear search versus binary search.
- Search trees versus sorted vectors.
- Heap construction or sorting approaches.
- Comparison counts across insert, delete, and rebalance operations.

Clearly define what counts as one comparison. For integers, a comparison is small and uniform. For strings, a lexicographical comparison may stop at the first differing byte or read nearly the entire string. Hence, you may also need to measure bytes or characters inspected.

For hash tables, do not count only ordering comparisons. Record separately:

- Hash function call count.
- Equality check count.
- Bucket or slot probe count if observable.

Hashing a long string costs far more work than hashing an integer. A single table lookup may probe multiple positions before finding a key or confirming its absence.

### 2.2. Allocations and Deallocations

Allocator call count shows how many separate memory regions a structure creates. It distinguishes node-per-element designs from designs packing data into a single large buffer.

Record at minimum:

- Successful allocation count.
- Total bytes requested for allocation.
- Deallocation count.
- Currently live allocated bytes at the measurement point.
- Peak live allocated bytes during a phase (peak live bytes).

Allocation count does not equal OS system-call count. An allocator may hold a large region and carve out many small blocks, or reuse freed blocks. Conversely, a single large allocation may require expanding the heap or mapping new pages from the OS.

### 2.3. Memory: Size, Capacity, and Footprint

No single number represents "memory of the structure." Distinguish:

| Metric | Meaning |
|---|---|
| Payload | Memory storing the logical values of elements |
| Size | Number of elements currently stored |
| Capacity | Pre-reserved capacity, which may exceed size |
| Allocated bytes | Total bytes the allocator granted to the container |
| Live bytes | Bytes still allocated at the time of measurement |
| Peak live bytes | Maximum live bytes during a phase |
| RSS | Resident physical memory of the entire process per the OS |

For example, a vector of 1 million 32-bit integers has a payload of roughly 4 MB. With a capacity of 1.5 million elements, its storage buffer is roughly 6 MB, excluding the vector object itself and other process data.

A linked-list node holding one 32-bit integer and two 64-bit pointers needs at least 20 bytes of field data. Alignment can pad node size to 24 bytes or more; the allocator adds metadata and fragmentation. Thus, a list can consume several times more memory than a vector holding the same values.

RSS includes much more than the measured structure: stack, libraries, code, allocator arenas, file-backed mapped pages, and other objects. The OS page cache is broader than a single process's RSS; do not assume all page-cache data is counted in RSS. RSS is useful for measuring process-wide impact, yet hard to attribute solely to one container without isolating the test.

### 2.4. Time and Throughput

Execution time remains an important metric, provided it is measured properly:

- Use a monotonic clock such as `std::chrono::steady_clock`.
- Measure build, query, update, and traversal separately; do not lump them together if you want to know which phase is costly.
- Record wall-clock time and, when needed, CPU time.
- Repeat multiple times, reporting the median and percentiles like p90 or p95; avoid drawing conclusions from a single run.
- Compute throughput, such as queries per second, if that is the application goal.

Mean latency can mask unusual spikes. For interactive services, p95 or p99 may matter more than the median.

## 3. What to Count for Each Structure

| Structure | Comparisons to Count | Allocations and Memory to Watch |
|---|---|---|
| Vector | Comparisons during search/sort | Capacity expansions, contiguous buffer bytes, bytes moved on insertion |
| Linked list | Comparisons when searching for a node | Typically one allocation per node; pointer bytes, padding, and allocator metadata |
| Hash table | Hash calls, equality checks, probe count | Bucket array, nodes or slots, rehashes, load factor, and slack space |
| Balanced tree | Comparator calls during search/insert/delete | Typically one node allocation per element; pointers and balance metadata |
| Heap | Comparisons during sift-up/sift-down | Backing array capacity, expansions, and bytes moved on reallocation |
| B+ tree | In-node comparisons and page reads/writes | Page/node count, fill factor, splits/merges, and page buffer |

Which metrics to count depends on the question. For in-memory structures, cache misses and bytes moved may dominate. If data lives on SSD, page reads/writes and sequential access ratio need measurement too.

## 4. Counting Comparisons with a Comparator

When an algorithm accepts a comparator, wrap the comparator to count invocations. The following example uses C++:

~~~cpp
#include <algorithm>
#include <cstddef>
#include <vector>

struct CountingLess {
    std::size_t* calls;

    bool operator()(int a, int b) const {
        ++(*calls);
        return a < b;
    }
};

int main() {
    std::vector<int> values{8, 2, 7, 1, 5, 3};
    std::size_t comparisons = 0;

    std::sort(values.begin(), values.end(),
              CountingLess{&comparisons});

    // comparisons holds the number of comparator calls in this sort.
}
~~~

The count reflects how many times the algorithm invoked the comparator in that run. It is not the machine-level comparison count at every layer: compilers may optimize expressions inside comparators, while a string comparison may inspect many characters.

When using a comparator with a search tree, attach the counter to the comparator passed to the tree. To measure the query phase separately, snapshot the counter after construction and take the difference before and after queries. Do not mix build comparisons with lookup comparisons if the goal is comparing query cost.

## 5. Counting Allocations with an Allocator

In C++, standard containers accept an allocator. A counting allocator can track allocation requests and bytes requested by a container. The example below illustrates a simple allocator for single-threaded benchmarks:

~~~cpp
#include <algorithm>
#include <cstddef>
#include <memory>

struct AllocationStats {
    std::size_t calls = 0;
    std::size_t dealloc_calls = 0;
    std::size_t bytes_requested = 0;
    std::size_t live_bytes = 0;
    std::size_t peak_live_bytes = 0;
};

template<class T>
class CountingAllocator {
public:
    using value_type = T;

    AllocationStats* stats = nullptr;

    CountingAllocator() noexcept = default;
    explicit CountingAllocator(AllocationStats& s) noexcept
        : stats(&s) {}

    template<class U>
    CountingAllocator(const CountingAllocator<U>& other) noexcept
        : stats(other.stats) {}

    T* allocate(std::size_t n) {
        T* p = std::allocator<T>{}.allocate(n);
        if (stats) {
            const std::size_t bytes = n * sizeof(T);
            ++stats->calls;
            stats->bytes_requested += bytes;
            stats->live_bytes += bytes;
            stats->peak_live_bytes =
                std::max(stats->peak_live_bytes, stats->live_bytes);
        }
        return p;
    }

    void deallocate(T* p, std::size_t n) noexcept {
        if (stats) {
            ++stats->dealloc_calls;
            stats->live_bytes -= n * sizeof(T);
        }
        std::allocator<T>{}.deallocate(p, n);
    }

    template<class U>
    bool operator==(const CountingAllocator<U>& other) const noexcept {
        return stats == other.stats;
    }

    template<class U>
    bool operator!=(const CountingAllocator<U>& other) const noexcept {
        return !(*this == other);
    }

    template<class>
    friend class CountingAllocator;
};
~~~

You can pass this allocator to a vector:

~~~cpp
#include <vector>

AllocationStats stats;
{
    std::vector<int, CountingAllocator<int>> values{
        CountingAllocator<int>{stats}
    };
    values.reserve(10000);
    for (int i = 0; i < 10000; ++i) {
        values.push_back(i);
    }

    // Read stats.calls, stats.bytes_requested,
    // stats.live_bytes, and stats.peak_live_bytes here.
}
// After values is destroyed, live_bytes returns to 0 if all
// allocations went through this allocator.
~~~

With a vector reserved to sufficient capacity, there is typically only one buffer allocation; omitting `reserve` lets the vector reallocate multiple times per the library's capacity growth strategy. Exact counts are not guaranteed across every implementation.

The counting allocator above tracks only requests routed through the passed allocator. It excludes the container handle object, internal allocator metadata, fragmentation, stack, or allocations from other components. For trees, the allocator can be rebound to internal node types; the converting constructor preserves the stats pointer.

This counter targets single-threaded benchmarks. If multiple threads share an allocator, counters require atomics or per-thread aggregation afterward; adding atomics on every allocation alters timing cost.

## 6. How to Measure Container Memory?

### 6.1. Vector

For a vector, record both `size()` and `capacity()`:

\[
\text{buffer bytes} \approx capacity \times sizeof(T).
\]

This estimates element storage, excluding allocator metadata. Two vectors with equal `size` but different `capacity` can have different footprints.

When growing capacity, a vector typically allocates a new region, moves or copies elements, and frees the old region. To evaluate this, record allocation count, total bytes requested, and total bytes moved. Calling `reserve` ahead of time reduces repeated allocations, though over-reserving inflates retained memory.

### 6.2. Linked Lists and Trees

For lists and trees, `sizeof(container)` barely reflects node storage. Use a counting allocator or estimate:

\[
\text{memory} \approx
N \times (\text{payload}+\text{links}+\text{metadata}+\text{padding}).
\]

This remains an estimate. Actual node size depends on library, architecture, key type, and alignment.

### 6.3. Hash Tables

Record `size`, `bucket_count`, and `load_factor`. The bucket array costs roughly in proportion to `bucket_count`; nodes or slots holding keys and values add their own overhead. During a rehash, the container may allocate a new bucket array and migrate elements.

Two hash tables with the same element count but different load factors can differ in memory and probe count. Lower load factors reduce collisions at the cost of more buckets.

### 6.4. Peak Memory

Peak memory can exceed post-build steady-state memory. For example, a growing vector may temporarily hold both the old and new buffers during transfer. Rehashing a hash table can likewise require old and new bucket arrays to coexist briefly.

If an application faces tight RAM limits, peak memory can matter more than steady-state footprint after completion.

## 7. Separating Benchmark Phases and Avoiding Distortions

A useful benchmark separates at least four phases:

| Phase | What to Measure |
|---|---|
| Build | Construction time, comparisons, allocations, requested bytes, and peak memory |
| Query | Query time, comparator/hash/equality calls, and result counts |
| Update | Insert/modify/delete time, allocations/deallocations, and bytes moved |
| Traverse | Traversal time, elements processed, and result checksum |

Recommended workflow:

1. Generate deterministic input data with a fixed seed. Record size, key distribution, duplicate rate, and hit/miss ratio.
2. Use the exact same dataset and operation order when comparing structures.
3. Run warm-up passes so libraries, code, and data can enter cache before measuring steady-state runs.
4. Measure each phase separately; reset counters before each phase and record deltas afterward.
5. Run multiple iterations in optimized builds; report median, p95, or dispersion, not just the fastest run.
6. Feed query results into a checksum or export an aggregate value outside the timed region so the compiler does not eliminate work.
7. Never log, format report strings, or read files inside the timed loop unless that is part of the target workload.
8. Document CPU, RAM, OS, compiler, optimization flags, library versions, and cache state.

**Never use an instrumented run to report production execution time.** Every counter increment executes instructions and can alter caches. Use one instrumented run to inspect operation counts, and a separate uninstrumented run to measure real time. When measuring memory with a custom allocator, note that the allocator can alter layout and performance.

For multi-threaded benchmarks, record thread count, data partitioning, contention level, throughput, and per-thread latency. Global atomic counters can become contention hotspots and skew results. Use per-thread counters and aggregate after threads finish.

## 8. Example: Comparing Search Workloads

Suppose we have \(N=1\,000\,000\) distinct integers and execute \(Q=10\,000\) key lookups. If queries hit and are uniformly distributed over an unsorted vector, linear search needs on average roughly:

\[
\frac{N+1}{2} \approx 500\,000
\]

comparisons per query, or around 5 billion comparisons for 10,000 queries.

If the vector is sorted, binary search needs around 20 comparisons per query at this size, or roughly 200,000 comparisons for the batch. However, factor in the initial sorting cost of roughly \(O(N\log N)\) and the cost of mid-vector insertions/deletions.

A hash table performs lookups in near \(O(1)\) expected steps, though hash calls and equality checks must be tracked separately. A balanced tree performs \(O(\log N)\) comparisons per query while chasing pointers between nodes. A sorted vector may use fewer metadata bytes and enjoy better locality, yet updates can be expensive.

This example does not declare one universal winner. If data is built once and queried millions of times, sort cost amortizes over many queries. If data mutates constantly, a hash table or tree may fit better. If range queries and ordered iteration are needed, a sorted vector or tree outperforms a hash table.

## 9. Reading Measurements and Explaining Causes

Read metrics together:

| Observation | Possible Cause | What to Check |
|---|---|---|
| Few comparisons yet high runtime | Cache misses, pointer chasing, locks, or expensive allocations | Cache misses, layout, wait time |
| Many comparisons yet low runtime | Contiguous data, cheap comparisons, good vectorization | Bytes moved, cache locality |
| Very high allocation count | One node per element, small scattered allocations | Allocator, pools, arenas, array-backed designs |
| High total allocated bytes yet low live bytes | Repeated allocate/free cycles | Buffer reuse, `reserve`, object pooling |
| High peak memory | Reallocation or rehash holding two buffers simultaneously | Capacity, bucket growth, release timing |
| High timing variance | Cold cache, CPU scheduling, OS allocation, background load | Warm-up, repetition count, test environment |
| Fast queries yet slow build | Structure requires sorting or building multiple indices | Post-build usage ratio, bulk-build |

Do not optimize a counter blindly just because it looks large. If a comparator is cheap and data fits in cache, shaving a few comparisons may barely register. Conversely, eliminating a small per-element allocation can improve time, memory, and fragmentation simultaneously.

## 10. Limitations and Common Mistakes

- **Equating allocator calls with OS system calls.** Allocators can serve many requests from a pre-allocated arena.
- **Using `sizeof(container)` as total memory.** That figure usually covers only the container handle object, excluding dynamic buffers.
- **Recording only cumulative allocated bytes.** Cumulative bytes are not live memory usage; capture both live bytes and peak live bytes.
- **Counting comparators while ignoring hash/equality.** Hash tables are not adequately described by ordering comparison counts.
- **Comparing across mismatched workloads.** Duplicate keys, hit/miss ratios, and query distributions change operation counts.
- **Timing instrumented builds.** Counters perturb the workload and can slow execution.
- **Reporting only averages.** Tail latencies and reallocation/rehash spikes get hidden.
- **Ignoring build cost.** A fast-query structure may fail if it must be rebuilt frequently.
- **Measuring RSS and attributing it all to one container.** RSS covers the whole process, not only the tested object.
- **Putting hard time assertions in unit tests.** Timings vary by machine, load, and environment; keep unit tests for correctness and use separate benchmarks for performance tracking.

## 11. Checklist for a Benchmark Report

A reproducible report should state:

1. Structures and implementations compared.
2. Data size, key/value types, data distribution, and seed.
3. Build, query, update, traversal, and hit/miss ratios.
4. Comparator calls, hash calls, equality checks, and probe counts where measurable.
5. Allocation/deallocation counts, total allocated bytes, live bytes, and peak live bytes.
6. `size`, `capacity`, `bucket_count`, `load_factor`, or node/page counts appropriate to the structure.
7. Per-phase timings, iteration count, median, and percentiles.
8. Hardware, OS, compiler, optimization flags, and allocator.
9. What could not be measured, e.g., cache misses, bytes moved, or allocator metadata.
10. Conclusions tied to the specific workload rather than generalizing "structure A is always faster than B."

## 12. Takeaways

Timing shows whether a workload finishes fast or slow; counting comparisons, hashes, equality checks, and probes explains algorithmic work; counting allocations and memory bytes clarifies data-management overhead. Distinguish payload, capacity, live bytes, peak memory, and RSS because each answers a different question.

Separate build, query, update, and traversal; use deterministic data; repeat runs; measure time in uninstrumented builds and count operations in instrumented builds. Keep workloads identical across comparisons and state structural assumptions explicitly.

A strong benchmark report does not just name the faster structure. It explains how much work each structure performs, how much memory it allocates, how much it retains at peak, and why those costs suit or hinder the workload at hand.
