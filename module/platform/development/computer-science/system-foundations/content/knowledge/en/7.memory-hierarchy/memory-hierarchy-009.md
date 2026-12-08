# False Sharing, Data Alignment, and Cache-Line Contention

Two threads can update two completely different variables and still slow each other down. This happens when those variables sit on the same **cache line**: the unit of data tracked by CPU caches and coherence protocols. When one core writes to a variable, the cache line containing it may have to transfer ownership between cores. Even though the other thread writes to a different variable on the same line, it must wait or receive an updated line. This phenomenon is called **false sharing**.

False sharing is often hard to spot because the program has no data race and each thread may operate on its own address. The cause lies in how hardware manages caches by line, not in two threads writing the same logical variable. Data alignment, padding, or changing data layout can reduce contention, yet also increases memory footprint and sometimes affects locality.

This lesson belongs to the **Memory Hierarchy** chapter of the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module. It connects cache lines, cache coherence, multicore memory, atomic operations, and data layout to explain why false sharing occurs, how to detect it, and how to fix it with verification.

After this lesson, you can:

- Explain cache lines and why coherence usually operates at cache-line granularity.
- Distinguish true sharing from false sharing.
- Describe cache-line ownership, invalidation, and cache-line ping-pong.
- Spot false sharing in arrays, structs, counters, and shared metadata.
- Explain the role of alignment, padding, and spacing between fields.
- Choose suitable data layouts such as per-thread counters, array of structures, and structure of arrays.
- Understand why atomics and memory ordering do not automatically eliminate false sharing.
- Measure and diagnose with appropriate benchmarks, profilers, and hardware tools.
- Evaluate trade-offs between speed, memory footprint, and locality after alignment.

## 1. What Is a Cache Line?

CPU caches store data in fixed-size blocks called **cache lines**. When an instruction reads a byte or word, hardware typically loads the entire line containing that address into the cache. Subsequent accesses to nearby data can use the loaded line.

### 1.1. Unit of Transfer and Coherence

The cache line is a key unit in two operations:

- **Cache fill/eviction:** data is brought into or evicted from the cache by line.
- **Cache coherence:** cores coordinate so they do not use inconsistent copies of data on writes.

Line size depends on CPU architecture. 64 bytes is a common value on many modern processors, though not a rule applying to every platform. Some architectures or cache levels may differ; when optimizing, inspect hardware documentation and system information.

### 1.2. Memory Layout Example

Suppose a cache line is 64 bytes long and two 8-byte variables sit adjacent to each other:

```text
One cache line (64 bytes)
+---------------------------------------------------------------+
| counter_A (8 B) | counter_B (8 B) | other data ...            |
+---------------------------------------------------------------+
        ^                  ^
        |                  |
      Core 0             Core 1
     writes A           writes B
```

The two variables have different addresses yet belong to the same line. If two cores repeatedly write to these two variables, write ownership of the line may bounce back and forth between cores.

### 1.3. A Cache Line Is Not a Language Variable Unit

Programming languages see variables, struct fields, array elements, and addresses. Coherence hardware generally tracks state at cache-line granularity. Thus, two independent variables in the program's data model can still compete for the same line.

This explains why false sharing can occur even when no two threads access the same variable.

## 2. Cache Coherence and Write Ownership

In multicore systems, each core can hold a copy of a line in its private cache. When a core wants to write, the coherence protocol must ensure other copies do not continue to be used as current data.

### 2.1. Cache Line States

Coherence protocols typically use conceptual states such as:

- **Modified:** the line has been modified in this cache and may not yet be written back to memory.
- **Exclusive:** only this cache holds the line, in a clean state.
- **Shared:** multiple caches may simultaneously hold clean copies.
- **Invalid:** the copy in this cache is no longer valid.

These are the states commonly described in the MESI protocol. Some CPUs use variants such as MOESI or proprietary protocols, so implementation details can differ.

### 2.2. When a Core Writes

If Core 0 wants to write to a line held by multiple cores in the Shared state, it needs exclusive write permission. The coherence subsystem can send invalidation messages to other caches. Their copies are marked Invalid; Core 0 can then write the line in the appropriate state.

If Core 1 subsequently needs to write to that line, it must acquire ownership back for itself. This ownership transfer can repeat continuously.

### 2.3. Cache-Line Ping-Pong

**Cache-line ping-pong** describes the phenomenon where a line repeatedly transfers ownership or data between cores due to interleaved writes by those cores.

```mermaid
sequenceDiagram
    participant C0 as Core 0
    participant C1 as Core 1
    participant L as Cache line
    C0->>L: Acquire write ownership and update A
    L-->>C1: Old copy invalidated
    C1->>L: Request write ownership to update B
    L-->>C0: Copy on Core 0 invalidated
    C0->>L: Request write ownership again
    Note over C0,C1: Line ownership bounces back and forth
```

Costs can include coherence traffic, line transfers between caches, waiting for ownership, and lost opportunity to execute independent operations. If the line sits in another core's cache, acquiring ownership can cost many more cycles than writing to a line already in the right state in the local cache.

## 3. True Sharing vs. False Sharing

Both phenomena can generate coherence traffic, yet their causes differ.

### 3.1. True Sharing

**True sharing** occurs when multiple cores genuinely access or update the same logical variable or shared data region.

For example, multiple workers increment the same atomic counter:

```cpp
std::atomic<unsigned long long> total{0};

// Multiple threads update the exact same variable
total.fetch_add(1, std::memory_order_relaxed);
```

Operations must be coordinated because all threads update `total`. Aligning the variable onto its own cache line does not eliminate the logical contention: every core still needs to update the same location.

### 3.2. False Sharing

**False sharing** occurs when cores update different variables that sit on the same cache line. The program does not share a single logical variable, yet hardware must still coordinate ownership of the entire line.

```text
True sharing:
  Core 0 ----+
             +---- [ shared_counter ]
  Core 1 ----+

False sharing:
  Core 0 -------- [ counter_A ] --+
                                  +-- same cache line
  Core 1 -------- [ counter_B ] --+
```

### 3.3. Comparison

| Characteristic | True Sharing | False Sharing |
| --- | --- | --- |
| Logical address updated | Same variable/data region | Different variables |
| Same cache line | Usually yes | Yes, this is the core condition |
| Can padding eliminate contention? | No, if still updating the same variable | Usually reducible |
| Optimization direction | Reduce shared updates, partition, or aggregate results | Separate data by cache line and align |

### 3.4. Reads vs. Writes

Multiple cores merely reading the same clean line generally do not cause write ping-pong. False sharing is most noticeable when at least two cores frequently write to different parts of the same line, or one core writes while another core repeatedly reads that line.

Infrequent writes may be negligible. Impact depends on write frequency, core count, NUMA placement, coherence protocol, and measurement duration.

## 4. Where Does False Sharing Appear?

False sharing often hides in structures that look independent.

### 4.1. Arrays of Counters

Arrays of small counters are commonly allocated contiguously:

```cpp
#include <atomic>
#include <cstdint>

std::atomic<std::uint64_t> counters[8];

// Thread i updates counters[i]
```

If each element takes only 8 bytes and a line is 64 bytes long, up to 8 counters can share one line. Multiple threads updating different elements still cause coherence traffic on that line.

### 4.2. Fields Within a Struct

```cpp
struct WorkerStats {
    std::uint64_t requests;
    std::uint64_t errors;
};
```

If different threads write to `requests` and `errors` of adjacent instances, or if instances sit consecutively in an array, fields can share a line.

### 4.3. Metadata and Status Flags

Small flags such as worker state, sequence numbers, queue indices, or heartbeat counters can sit next to each other in memory. If multiple cores independently update these fields, false sharing can appear even when the main payload data is well partitioned.

### 4.4. Ring Buffers and Multi-Producer/Consumer Queues

In a ring buffer, `head` and `tail` may be updated by different thread groups. If they sit on the same line, producers and consumers can cause the line to ping-pong. Some implementations separate the indices or add padding between them.

Not every ring buffer suffers from false sharing; check the actual layout, producer/consumer counts, and update frequency.

## 5. Data Alignment and Padding

**Alignment** is the requirement or choice to place an object at an address that is a multiple of a byte boundary. Compilers automatically align fields according to the ABI and type requirements, but default alignment can be smaller than a cache line.

### 5.1. Default Alignment

Some types have natural alignment requirements; for instance, `std::uint64_t` is commonly 8-byte aligned on many ABIs. That does not guarantee it starts at a cache-line boundary.

An 8-byte-aligned object can start at offset 8, 16, or 56 within a cache line. Two such objects can still share the same line.

### 5.2. Padding

**Padding** inserts unused bytes between fields or elements so they lie on separate cache lines.

```text
Before padding:
+---------------------------------------------------------------+
| counter_A | counter_B | counter_C | counter_D | ...            |
+---------------------------------------------------------------+

After padding (illustrating 64-byte lines):
+-------------------------------+-------------------------------+
| counter_A | padding           | counter_B | padding           |
+-------------------------------+-------------------------------+
```

Padding increases memory footprint, yet can reduce multiple cores contending for the same line.

### 5.3. `alignas` in C++

C++ allows specifying alignment with `alignas`. The example below separates each counter into an object aligned to the implementation-provided destructive interference size:

```cpp
#include <atomic>
#include <cstdint>
#include <new>

struct alignas(std::hardware_destructive_interference_size) PaddedCounter {
    std::atomic<std::uint64_t> value{0};
};

PaddedCounter counters[8];
```

`std::hardware_destructive_interference_size` is part of C++17 and declared in `<new>`. It is an implementation hint for the spacing likely to avoid destructive interference; its value and support depend on the compiler and standard library. Do not assume it is always 64 across all platforms.

If you need a fixed value like 64 bytes for a known target environment, document the hardware assumption and inspect the layout. `alignas(64)` is only accurate for confirmed targets; it is not a portable way to detect line size on every CPU.

### 5.4. Alignment of Array Elements

When an element type has large alignment, the compiler also adjusts the object size so consecutive elements in an array satisfy that alignment. Thus, an array of `PaddedCounter` can keep each element at the required spacing.

Still, verify `sizeof`, `alignof`, and layout with the actual compiler/ABI, especially when using custom allocators, shared memory, or binary data structures.

### 5.5. Padding Does Not Automatically Solve All Contention

If two threads still update the same atomic counter, padding around that counter does not remove true sharing. And if fields are aligned separately yet the struct is copied or serialized with a different layout, benefits may vanish along another execution path.

## 6. Organizing Data Per Thread

One way to reduce both true sharing and false sharing is to let each thread update its own private state and merge results at an appropriate point.

### 6.1. Per-Thread Counters

Instead of all threads incrementing one global counter, each thread writes a local counter:

```cpp
#include <array>

// Assume PaddedCounter is defined as in section 5.3.
constexpr std::size_t worker_count = 8;
std::array<PaddedCounter, worker_count> counters;

// Worker i updates only counters[i].value
// After workers finish, the coordinating thread sums the values.
```

This reduces shared updates inside the hot loop. If each counter is suitably padded, it also avoids workers writing to elements on the same cache line.

### 6.2. Batch Merging

If a total request count is needed, each worker can increment a local variable for a batch and add to the shared total less frequently. This reduces writes to the shared variable, though the total reflects updates with delay and requires synchronization on reads.

### 6.3. Thread-Local Storage

Thread-local storage creates a private copy of a variable for each thread. It suits statistics, scratch buffers, or state not needing immediate sharing.

Thread-local does not automatically guarantee every variable sits on its own cache line. TLS regions can be packed close together in the same segment or page; if threads update different TLS variables, false sharing still depends on actual physical layout.

### 6.4. Partitioning by Worker or NUMA Node

For large workloads, data can be partitioned by worker or NUMA node so each group accesses local data. Result aggregation can happen in a less latency-sensitive phase or via a reduction tree.

Partitioning lowers coherence traffic at the expense of aggregation cost, memory footprint, and management complexity.

## 7. Array of Structures vs. Structure of Arrays

Data layout affects both locality and the chance of threads touching the same cache line.

### 7.1. Array of Structures (AoS)

AoS stores multiple fields of one object together:

```cpp
struct Particle {
    float x, y, z;
    float vx, vy, vz;
};

Particle particles[count];
```

AoS works well when a worker processes most fields of each particle. However, if different threads update different fields of nearby particles, cache lines can be shared.

### 7.2. Structure of Arrays (SoA)

SoA stores each field in a separate array:

```cpp
struct Particles {
    std::vector<float> x, y, z;
    std::vector<float> vx, vy, vz;
};
```

SoA can improve vectorization and sequential access when a kernel needs only a subset of fields. However, SoA does not automatically eliminate false sharing: two threads can still write to neighboring elements of the same array on the same line.

### 7.3. Choosing Layout Based on Work Partitioning

Ask:

- Are threads partitioned by object, by field, or by data block?
- Which addresses does each thread write to?
- Can write addresses from two threads fall on the same cache line?
- Can contiguous, suitably sized blocks be assigned to each thread?
- Does the data need to be read together after writes?

Partitioning into contiguous blocks with aligned boundaries generally avoids false sharing more easily than interleaved element-by-element assignment.

## 8. False Sharing and Atomic Operations

Atomics guarantee atomicity and memory ordering according to the chosen memory order for a single object. They do not change the cache's unit of coherence.

### 8.1. Relaxed Ordering Still Requires Coherence

```cpp
std::atomic<std::uint64_t> a{0};
std::atomic<std::uint64_t> b{0};

// Two threads update two different atomics
a.fetch_add(1, std::memory_order_relaxed);
b.fetch_add(1, std::memory_order_relaxed);
```

`memory_order_relaxed` does not enforce synchronization ordering across different operations, yet each atomic must still behave atomically. If `a` and `b` share a cache line, coherence can still bounce the line back and forth.

### 8.2. Changing Memory Order Does Not Fix False Sharing

Replacing `seq_cst` with `relaxed` may reduce ordering overhead on some architectures and workloads, but does not separate two variables onto different cache lines. If line ownership is the bottleneck, change data layout or partitioning.

### 8.3. Do Not Drop Atomics When Concurrent Access Exists

If multiple threads read/write the same non-atomic variable without proper synchronization, the program has a data race and undefined behavior in C++. Using plain variables to dodge atomic overhead is not a solution for false sharing.

## 9. C++ Example: Counters Suffering from False Sharing

The following example uses two separate atomic counters. Each thread writes only its own counter, so there is no data race between the two variables; however, the compiler may place them on the same cache line.

### 9.1. Version Prone to False Sharing

```cpp
#include <atomic>
#include <cstdint>
#include <thread>

struct Counters {
    std::atomic<std::uint64_t> left{0};
    std::atomic<std::uint64_t> right{0};
};

int main() {
    Counters counters;
    constexpr std::uint64_t iterations = 100000000;

    std::thread t1([&] {
        for (std::uint64_t i = 0; i < iterations; ++i)
            counters.left.fetch_add(1, std::memory_order_relaxed);
    });

    std::thread t2([&] {
        for (std::uint64_t i = 0; i < iterations; ++i)
            counters.right.fetch_add(1, std::memory_order_relaxed);
    });

    t1.join();
    t2.join();
}
```

The size and offsets of the two atomics depend on the ABI, compiler, and type alignment. If they share a line, the two threads can generate heavy coherence traffic. This example only illustrates the risk; verify layout and measure on the target machine before drawing conclusions.

### 9.2. Cache-Line-Separated Version

```cpp
#include <atomic>
#include <cstdint>
#include <new>
#include <thread>

struct alignas(std::hardware_destructive_interference_size) Counter {
    std::atomic<std::uint64_t> value{0};
};

int main() {
    Counter left;
    Counter right;
    constexpr std::uint64_t iterations = 100000000;

    std::thread t1([&] {
        for (std::uint64_t i = 0; i < iterations; ++i)
            left.value.fetch_add(1, std::memory_order_relaxed);
    });

    std::thread t2([&] {
        for (std::uint64_t i = 0; i < iterations; ++i)
            right.value.fetch_add(1, std::memory_order_relaxed);
    });

    t1.join();
    t2.join();
}
```

This version requests that each `Counter` be aligned to the implementation-provided destructive interference size. It can reduce false sharing if the two objects are actually placed on separate lines. When benchmarking, still verify object addresses and sizes.

### 9.3. Stronger Optimization: Local Counters

When counters are incremented frequently, each worker can maintain an unshared local counter and aggregate after joining. This eliminates both true sharing and false sharing inside the hot loop; the final merge cost is usually much smaller than synchronizing a global counter on every increment.

## 10. Measuring and Diagnosing False Sharing

Do not add padding merely because a struct has several small fields. First confirm that the workload actually suffers from coherence contention and pinpoint the responsible data.

### 10.1. Suggestive Symptoms

- Throughput drops sharply as thread count grows even though each thread handles disjoint data.
- High CPU utilization without proportional work completion.
- Performance improves when lowering worker count or pinning workers onto specific cores.
- Elevated cache-to-cache transfers or HITM events at certain addresses.
- Padding or per-thread counters yield clear gains in controlled benchmarks.

These signs are only clues; lock contention, memory bandwidth, NUMA remote access, and atomic hotspots can produce similar symptoms.

### 10.2. Inspecting Layout

You can print field addresses, inspect `sizeof` and `alignof`, or use a layout inspection tool like `pahole` on binaries with debug info.

```cpp
#include <cstdio>
#include <cstddef>
#include <cstdint>

struct Sample {
    std::uint64_t first;
    std::uint64_t second;
};

int main() {
    std::printf("sizeof=%zu alignof=%zu\n",
                sizeof(Sample), alignof(Sample));
    std::printf("first=%zu second=%zu\n",
                offsetof(Sample, first), offsetof(Sample, second));
}
```

Offsets show field positions inside the struct; to know whether two variables share a cache line, you also need their actual runtime addresses and the CPU's line size.

### 10.3. Linux `perf c2c`

On Linux systems with supported hardware and kernel, `perf c2c` can help analyze cache-to-cache sharing and addresses with HITM traffic:

```bash
# Collect cache-to-cache samples while running the workload
perf c2c record -g -- ./workload

# View the report
perf c2c report --stdio
```

Collection capability and interpretation depend on CPU PMU, kernel, permissions, and `perf` configuration. HITM or cache-to-cache traffic alone does not prove false sharing; map the address back to data fields and confirm different threads write to distinct variables on the same line.

### 10.4. General Metrics

```bash
# Generic cache counters; availability depends on CPU
perf stat -e cache-references,cache-misses -- ./workload
```

Aggregate cache misses are not sufficient to diagnose false sharing. Combine with profiles, hot addresses, cache-to-cache events, thread count, and data layout.

## 11. Benchmarking Before and After Optimization

An alignment change is only worthwhile if it improves the real workload without unacceptable side effects.

### 11.1. Measurement Design

1. Create a steady multithreaded workload in which each thread writes its own data.
2. Measure the baseline with increasing thread counts.
3. Record throughput, latency, CPU time, and relevant coherence metrics.
4. Identify addresses or fields likely sharing a line.
5. Apply one change: padding, per-thread counters, or block partitioning.
6. Hold compiler flags, CPU affinity, input, warm-up time, and repetition counts constant.
7. Re-measure and compare both speed and memory footprint.

### 11.2. Illustrative Results

| Workers | Adjacent Counters | Padded Counters |
| ---: | ---: | ---: |
| 1 | 100 M updates/s | 98 M updates/s |
| 2 | 72 M updates/s | 185 M updates/s |
| 4 | 41 M updates/s | 350 M updates/s |
| 8 | 28 M updates/s | 610 M updates/s |

These figures are completely hypothetical to illustrate the trend. In real benchmarks, outcomes vary by CPU, SMT, NUMA, compiler, atomic implementation, and memory bandwidth. Do not treat this table as expected performance.

### 11.3. Checking Trade-Offs

Padding can:

- Increase array footprint and pressure on cache capacity.
- Increase memory bandwidth consumed during scans.
- Waste space if the workload has no concurrent writes.
- Hurt locality if fields are normally read together.

If object counts are huge, padding every element can cost tens or hundreds of MB. Consider padding only hot metadata or separating fields written by different threads.

## 12. Strategies to Reduce False Sharing

Pick a solution based on where coherence traffic originates:

| Strategy | When Appropriate | Trade-Offs |
| --- | --- | --- |
| Padding/alignment | Frequently written independent variables share a line | Larger footprint |
| Per-thread counters | Statistics or accumulators can be aggregated later | Global result updates with delay |
| Per-core/per-NUMA sharding | Multiple workers update partitioned state | Requires merging or syncing on read |
| Block partitioning | Each thread handles a contiguous region | More complex work distribution |
| SoA/AoS redesign | Fields have distinct access patterns | May degrade other access paths |
| Batch updates | Multiple updates can be coalesced | Higher update latency and buffer requirement |
| Read-mostly snapshot | Many readers, few writers | Needs appropriate publishing/versioning |

### 12.1. Keeping Written Data Separate

If two threads own separate data regions, align region boundaries to cache lines to avoid workers writing to opposite ends of the same line. This is particularly important at the start/end boundaries of array slices.

### 12.2. Batching Updates

If a shared counter is updated millions of times, each worker can increment a local counter and merge periodically. This converts many coherence transactions into far fewer aggregations.

### 12.3. Separating Hot Fields from Cold Fields

Continuously written fields should be separated from rarely changing or read-only metadata. This reduces cases where one writer invalidates a line used by many readers.

## 13. Common Misconceptions

| Common Misconception | Accurate Understanding |
| --- | --- |
| "False sharing means two threads write the same variable." | That is true sharing; false sharing is writing different variables on the same cache line. |
| "Different addresses cannot contend in cache." | Coherence usually operates by cache line, not per variable. |
| "Every cache line is 64 bytes." | 64 bytes is common, yet line size depends on architecture; verify the target platform. |
| "Atomics eliminate false sharing." | Atomics ensure atomicity; different atomics can still share a line. |
| "Using `memory_order_relaxed` stops ping-pong." | It relaxes ordering requirements, not cache-line ownership. |
| "Padding always makes programs faster." | Padding enlarges memory footprint and can worsen locality or cache capacity. |
| "High cache misses prove false sharing." | You need cache-to-cache/HITM evidence and address mapping to fields written by different threads. |
| "Thread-local variables always get their own cache line." | TLS placement depends on how the linker, runtime, and system lay out memory. |
| "False sharing is a data race." | False sharing can occur in programs completely free of data races. |
| "Separating variables in source code is enough." | Inspect layout, alignment, allocator behavior, and runtime addresses. |
| "SoA automatically prevents false sharing." | Adjacent elements in the same SoA array can still share a line. |
| "A single-threaded benchmark suffices to detect it." | False sharing requires concurrent cores/threads accessing affected regions. |

## 14. Self-Check Questions

**Question 1.** What is a cache line?

**Answer:** It is the block of data that a CPU cache loads, stores, and typically tracks coherence on as a single unit.

**Question 2.** When does false sharing occur?

**Answer:** When cores write to different variables on the same cache line, forcing coherence to coordinate ownership of the line.

**Question 3.** Distinguish true sharing from false sharing.

**Answer:** True sharing is multiple threads accessing the same logical variable; false sharing is threads accessing different variables on the same line.

**Question 4.** What is cache-line ping-pong?

**Answer:** When a cache line repeatedly transfers ownership or data between cores due to interleaved writes.

**Question 5.** Why is `alignas(64)` not an unconditionally portable solution?

**Answer:** Cache line / destructive interference size depends on architecture; 64 bytes is only a common assumption, not universal across platforms.

**Question 6.** What is `std::hardware_destructive_interference_size` for?

**Answer:** It is a C++17 implementation-provided hint for spacing likely to avoid destructive interference, declared in `<new>`.

**Question 7.** Why does `memory_order_relaxed` not automatically fix false sharing?

**Answer:** Because it relaxes ordering constraints, yet atomics still require coherence; if on the same cache line, write ownership still transfers between cores.

**Question 8.** How do per-thread counters reduce contention?

**Answer:** Each thread writes to its own private counter and merges results only afterward, reducing how often multiple cores update shared data.

**Question 9.** What can `perf c2c` help investigate?

**Answer:** It can pinpoint cache-to-cache traffic and addresses with HITM; map those addresses back to data fields to confirm false sharing.

**Question 10.** Why must you re-benchmark after adding padding?

**Answer:** Padding can reduce coherence contention while increasing footprint and affecting locality; only measuring on the target workload confirms net benefit.

## Key Takeaways

Cache coherence generally coordinates data by cache line. When two cores write to different variables on the same line, line ownership can bounce back and forth, creating false sharing. True sharing happens when multiple cores actually update the same variable; padding cannot eliminate that logical contention.

Alignment and padding can separate hot fields, yet should be guided by the platform's line/destructive interference size and verified against actual layout. Per-thread counters, sharding, block partitioning, and batch updates generally reduce shared writes. Atomics and memory ordering do not automatically remove false sharing. Use profiling and cache-to-cache evidence to pinpoint exact addresses, benchmark before/after under stable conditions, and weigh throughput alongside memory footprint and locality.
