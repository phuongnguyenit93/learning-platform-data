# Compute-Bound vs. Memory-Bound Workloads

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **compute-bound** workloads from **memory-bound** workloads (limited by moving or accessing data); recognize cases limited primarily by **access latency** rather than **bandwidth**.
- Explain the roles of the CPU, SIMD, cache levels, RAM, bandwidth, latency, and locality when processing data.
- Estimate **arithmetic intensity** and use the **Roofline** model as a tool for analyzing ideal performance ceilings.
- Recognize when switching from AoS to SoA, batch processing, reusing data, or cutting transferred bytes can yield benefits.
- Interpret profiler signals and design measurements to separate compute, bandwidth, latency, synchronization, or I/O issues.
- Connect the hardware model to **DATA_ORIENTED_PROGRAMMING**: explicit data contracts, controlled ownership, and choosing memory layouts suited to real access patterns.

## 1. Same CPU, Yet Two Programs Are Slow for Two Different Reasons

Suppose two computations run on the same machine:

1. **Computation A** repeatedly performs many operations on a small group of numbers that fit inside cache.
2. **Computation B** reads a huge dataset, adding or multiplying each element once before moving on to the next.

In A, the CPU spends most of its time executing arithmetic instructions. In B, the CPU executes each addition very quickly yet spends time waiting for data to arrive from memory tiers to execution units.

Those two situations lead to two different optimization questions:

- **If compute-bound:** cut unnecessary operations, leverage vectorization/SIMD, pick a better algorithm, or add compute resources.
- **If memory-bound:** cut transferred bytes, access sequentially, reuse already-read data, minimize pointer chasing, and avoid redundant copies.

**Key point:** speeding up arithmetic does not necessarily speed up a program if data cannot reach the CPU fast enough. Conversely, laying data out contiguously does not by itself help an algorithm dominated by heavy computation.

### 1.1. Three Bottleneck Forms to Recognize

| Bottleneck Type | Dominant Resource / Condition | Typical Symptoms | First Place to Check |
|---|---|---|---|
| **Compute-bound** | Instruction throughput or arithmetic units | High share of time executing compute, growing data size does not alter core profile | Algorithm, operation count, vectorization, instruction throughput |
| **Bandwidth-bound** | Data transfer rate across cache/RAM | Scanning large sets, few ops per byte, bandwidth nears measured ceiling | Byte volume, locality, contiguous layout, data reuse |
| **Latency-bound** | Wait time per dependent access | Heavy random lookups / pointer chasing; hard to overlap independent accesses | Index structures, pointer chasing, prefetch, memory-level parallelism |

In practice, bottlenecks also arise from **branching**, **synchronization**, **locks**, **allocations**, **storage devices**, or **networks**. Do not force every slow program into one of two labels (compute-bound vs. memory-bound); these are models to help narrow down root causes.

## 2. A Simplified Model of the Computer's Data Path

A CPU operation cannot run until its operands are ready. Data can reside in registers, caches, or RAM, and each path has different latency and throughput.

~~~text
                     CPU core
       ┌─────────────────────────────────┐
       │ Registers / execution units      │
       │ ALU, FPU, vector/SIMD            │
       └────────────────┬────────────────┘
                        │
                  Caches near CPU
                  L1 → L2 → L3*
                        │
                  Memory controller
                        │
                       RAM

* Cache structure, sharing, and level count depend on architecture.
~~~

This diagram shows conceptual relationships, not a mandatory hardware layout for every CPU. Some CPUs have separate data and instruction caches, caches shared across cores, or different memory topologies.

### 2.1. Two Commonly Confused Quantities: Latency and Bandwidth

- **Latency:** elapsed time from requesting data until it is ready for the needed use.
- **Bandwidth:** volume of data transferable per unit time, such as GB/s, when enough requests sustain the transfer.

Suppose a system can read sequentially at tens of GB/s. That **does not** mean a random read missing cache returns instantaneously. When many independent requests exist, hardware can hide part of the latency by executing requests concurrently.

A pointer-chasing access path may fail to generate enough independent requests:

~~~text
Node A → read address B → Node B → read address C → Node C ...

To know address C, you must finish reading B first.
~~~

This access path can be **latency-bound** even when total bytes read per second sit far below peak bandwidth.

### 2.2. Cache Lines and Locality

Caches typically exchange data in blocks called **cache lines**. Line size depends on hardware; **64 bytes** is common on many modern CPUs, though not a universal rule across all systems.

When reading an element in a contiguous numeric array, a line usually brings in several neighboring elements as well. If the loop continues through adjacent elements, subsequent reads benefit from the same line.

~~~text
Contiguous float32 array, 64-byte line example:

| f0 f1 f2 ... f15 | f16 f17 ... f31 | ...
|     line 0       |     line 1      |
~~~

Under this assumption, one 64-byte line holds **16 float32 values** without padding. If a loop uses one value and skips the next 15, many bytes brought into cache produce no useful work.

**Spatial locality** is accessing nearby addresses; **temporal locality** is soon reusing recently accessed data. Exploiting both cuts traffic to slower memory tiers.

## 3. Compute-Bound: Computation Volume Is the Bottleneck

Code can be compute-bound when the processor's instruction/arithmetic throughput governs speed while data arrives fast enough to keep execution units fed.

Candidate examples:

- An iterative transformation running many passes over small cache-resident data.
- A properly blocked (tiled) matrix multiplication reusing elements many times.
- A compute kernel performing many operations per byte loaded.

However, **reading source code alone cannot confirm this**. The compiler may vectorize, eliminate work, transform formulas, or hit instruction-dependency stalls. An algorithm with heavy arithmetic yet irregular memory access can still spend substantial time waiting on memory.

### 3.1. Reducing Operations and Increasing Throughput

Common optimization directions:

1. **Algorithms:** cut required operations; improving complexity often outweighs micro-optimizations.
2. **Vectorization:** apply the same operation across multiple values with SIMD when layout and semantics allow.
3. **Parallelism:** split into sufficiently independent tasks with bounded coordination overhead.
4. **Shortening dependency chains:** avoid long sequential chains when an independent equivalent exists.
5. **Right-sized numeric precision:** change numeric types only when error contracts and accuracy allow.

**SIMD** raises effective compute throughput for suitable operations. Yet if memory bandwidth is already saturated, doubling arithmetic throughput may barely move elapsed time.

### 3.2. Compute Bottlenecks Can Involve Non-FLOP Instructions

Not every compute-heavy problem is floating-point arithmetic. Hashing, decoding, string processing, conditional branches, or integer division can be limited by throughput or latency of their respective instruction units.

Hence, a **FLOP/s** model fits best for workloads describable in floating-point operations. For other tasks, choose appropriate metrics such as elements/s, records/s, cycles/instruction, or bytes decoded/s, and inspect relevant performance counters.

## 4. Memory-Bound: Moving Data Is the Bottleneck

Code is commonly bandwidth-bound when it moves huge volumes of data while performing little work per byte. Example:

~~~cpp
#include <cstddef>
#include <span>
#include <stdexcept>

void scale_in_place(std::span<float> values, float factor) {
    for (std::size_t i = 0; i < values.size(); ++i) {
        values[i] *= factor;
    }
}
~~~

This scans a **float32** array sequentially, reading and writing every element. If the array vastly exceeds cache with no special reuse, data transfer can dominate runtime. When the array fits in cache, behavior changes.

Another example is **dot product**:

~~~cpp
float dot_product(std::span<const float> a,
                  std::span<const float> b) {
    if (a.size() != b.size()) {
        throw std::invalid_argument("Arrays have different sizes");
    }

    float result = 0.0f;
    for (std::size_t i = 0; i < a.size(); ++i) {
        result += a[i] * b[i];
    }
    return result;
}
~~~

Typically we count **one multiplication and one addition** per element pair, or roughly **2 FLOPs**. If two huge **float32** arrays must be read from RAM and overhead is ignored, each pair demands roughly **8 bytes of input data**. Ideal arithmetic intensity based on input traffic is:

\[
I \approx \frac{2\ \text{FLOP}}{8\ \text{bytes}}
  = 0.25\ \text{FLOP/byte}.
\]

This is an analytical estimate, not an actual measured byte count: caches, prefetching, write protocols, off-array accesses, and how the compiler restructures accumulation all have effects.

### 4.1. Why Does Adding More Cores Not Always Speed Things Up?

When many cores read large arrays from RAM concurrently, they share a bandwidth limit at the memory subsystem. If a handful of cores already saturate available bandwidth, adding threads may not scale proportionally and can even increase contention.

Conversely, a loop limited by latency of independent accesses can sometimes improve by issuing more concurrent requests until another limit is reached. Always distinguish **saturated bandwidth** from **CPUs stalled due to lack of memory-level parallelism**.

## 5. Arithmetic Intensity

**Arithmetic intensity**, denoted **I**, is the quantity of floating-point operations per byte of data transferred across **the memory boundary under consideration**:

\[
I = \frac{\text{FLOPs}}
         {\text{bytes transferred across chosen boundary}}.
\]

Units are **FLOP/byte**.

If a piece of code performs 10 million FLOPs and transfers 40 million bytes between RAM and caches, then:

\[
I = 10/40 = 0.25\ \text{FLOP/byte}.
\]

**Important clarification:** the same algorithm can have different intensities when measured at **RAM**, **last-level cache**, or **L1**, because data can be reused repeatedly within caches. Source-level byte estimates do not always match hardware byte counters.

### 5.1. Low vs. High Intensity

| Task | Data Reuse Potential | Intensity Trend |
|---|---|---|
| Reading two huge arrays to add element-wise | Low; each value used once | Usually low |
| Copying a memory block | No useful FLOPs by definition | Near 0 FLOP/byte |
| Computing dot product of two huge arrays | Low; reads two numbers and accumulates | Usually low |
| Tiled matrix multiplication reusing cells in cache | Many operations per loaded element | Can be high |
| Dense math on small repeatedly used data | Can stay in caches/registers | Can be high at RAM boundary |

Adding pointless math does not "optimize arithmetic intensity." The objective is **increasing useful work per byte transferred**, such as through data reuse or eliminating unneeded loads.

## 6. The Roofline Model: Setting an Ideal Speed Ceiling

The **Roofline** model visualizes the relationship between peak compute capacity and peak memory bandwidth of a system. Basic model:

\[
P_{\mathrm{attainable}}
 \leq \min\left(P_{\mathrm{peak}},\ I \times B_{\mathrm{peak}}\right).
\]

Where:

- **P_attainable:** attainable compute throughput, typically in FLOP/s.
- **P_peak:** peak compute throughput ceiling for the operation type and precision considered.
- **B_peak:** bandwidth ceiling at the chosen memory boundary, in bytes/s.
- **I:** arithmetic intensity at that boundary, in FLOP/byte.

Shape of the model:

~~~text
Throughput (FLOP/s)
       ^
       |                   ┌──────────── Compute ceiling P_peak
       |                  /
       |                 /
       |                /
       |               /  Bandwidth ceiling I × B_peak
       |______________/____________________________> I (FLOP/byte)
                 ridge point I*
~~~

At low intensity, the throughput ceiling rises roughly linearly with **I** due to bandwidth limits. Once **P_peak** is reached, the ceiling flattens: raising intensity without raising compute capacity cannot push past that roof.

### 6.1. Numeric Example

Suppose a **hypothetical** machine has:

- Usable effective memory bandwidth for the model: **100 GB/s**.
- Peak compute throughput for the operation type: **1 TFLOP/s = 1000 GFLOP/s**.

Transition threshold (ridge point):

\[
I^* = \frac{P_{\mathrm{peak}}}{B_{\mathrm{peak}}}
    = \frac{1000\ \mathrm{GFLOP/s}}
           {100\ \mathrm{GB/s}}
    = 10\ \mathrm{FLOP/byte}.
\]

| Intensity I | Memory Ceiling I × B | Compute Ceiling | Roofline Ceiling |
|---:|---:|---:|---:|
| 0.25 FLOP/byte | 25 GFLOP/s | 1000 GFLOP/s | 25 GFLOP/s |
| 2 FLOP/byte | 200 GFLOP/s | 1000 GFLOP/s | 200 GFLOP/s |
| 10 FLOP/byte | 1000 GFLOP/s | 1000 GFLOP/s | 1000 GFLOP/s |
| 20 FLOP/byte | 2000 GFLOP/s | 1000 GFLOP/s | 1000 GFLOP/s |

These figures are **ideal model ceilings**, not guaranteed predictions that a program will achieve them. Real applications fall below due to extra instructions, data dependencies, latency, branches, irregular access, parallel overhead, thermals, or power limits.

### 6.2. Reading Roofline to Choose Optimization Direction

**Case 1: I is less than I***. The model indicates bandwidth may be the bottleneck. At I = 0.25 FLOP/byte, the ceiling is 25 GFLOP/s. A faster multiplier unit helps little if RAM byte volume stays constant and the memory bus is saturated.

**Case 2: I is greater than I***. Compute capacity is the prominent ceiling; exploiting vectorization, cutting operations, or raising execution throughput becomes a higher priority.

**Case 3: measured performance lies far below both ceilings.** Investigate limits not captured by the basic Roofline: latency-bound chains, serial dependencies, unvectorized code, branches, locks, or non-contiguous data sources.

A refined Roofline chart can add sub-ceilings for incomplete vectorization, unused cores, and intermediate cache levels. Never rely on just two vendor peak specs to predict final performance.

### 6.3. Algorithmic Changes Can Shift Intensity

Consider large matrix multiplication: poor traversal order repeatedly reloads elements from lower caches, inflating memory traffic. A **tiling / blocking** algorithm reuses a subset of elements in cache before moving on:

~~~text
Without tiling: A and B may be reloaded many times.

With tiling:
  bring one block of A and B into fast memory,
  compute many results from that block,
  then move to the next block.
~~~

Cutting bytes transferred from RAM while performing the same useful arithmetic raises **I at the RAM boundary**. Such algorithmic and layout shifts typically matter far more than replacing one addition with a vector instruction.

## 7. Bandwidth-Bound vs. Latency-Bound

Two programs both "waiting on data" require different optimizations.

### 7.1. Sequential Scan of a Large Array

~~~cpp
double sum_values(std::span<const float> values) {
    double sum = 0.0;
    for (float value : values) {
        sum += value;
    }
    return sum;
}
~~~

This scan accesses consecutive elements. Hardware can anticipate direction and prefetch data in many cases. When the array is large and multiple memory requests stay in flight, the program can approach the bandwidth limit.

Yet **accumulating into a single dependent total** can create a different execution bottleneck depending on how the compiler arranges summation, precision rules, and multiple accumulators. Always measure before concluding.

### 7.2. Random Pointer Chasing

~~~cpp
#include <cstdint>
#include <span>

std::uint32_t follow_links(
    std::span<const std::uint32_t> next,
    std::uint32_t start,
    std::size_t steps
) {
    std::uint32_t index = start;
    for (std::size_t i = 0; i < steps; ++i) {
        // Contract: start and every next[index] remain in bounds.
        index = next[index];
    }
    return index;
}
~~~

The loop must obtain **next[index]** before knowing the next index. When data sits outside cache and links jump randomly, issuing multiple independent requests is hard. Even though total bytes transferred are modest, runtime can be dominated by waiting on individual RAM trips.

The snippet assumes all indices are valid; untrusted inputs must be validated to prevent out-of-bounds reads. This illustrates **address dependency**, not a hardened public API.

### 7.3. Handling Both Limit Types

| Trait | Bandwidth-Bound | Latency-Bound |
|---|---|---|
| Common access pattern | High contiguous volume or large streams | Pointers/keys pointing to unpredictable addresses |
| What is scarce | Bytes/s at the memory boundary | Ability to hide individual wait times |
| Changes that can help | Cut bytes, suitable compression, keep data in cache, filter early | More contiguous data, reduce indirection, create independent accesses |
| Adding threads | Can scale until bandwidth saturates | Can raise concurrent requests, though also raises contention |
| Diagnostic pitfall | Measuring low bandwidth because load isn't heavy enough | Assuming RAM isn't saturated so memory cannot be the problem |

A random-access structure like a hash map is often the right choice because it cuts operations from O(n) to expected O(1). **Locality is one cost to weigh, not a reason to discard indexes or better algorithms.**

## 8. AoS and SoA: Arranging Data Around Processing

**Array of Structures (AoS)** places each entity's fields together. **Structure of Arrays (SoA)** places each field into its own contiguous sequence.

### 8.1. AoS: Fields of the Same Entity Side by Side

~~~cpp
#include <cstdint>
#include <vector>

struct Particle {
    float x;
    float y;
    float vx;
    float vy;
    std::uint32_t id;
};

std::vector<Particle> particles;
~~~

Semantically:

~~~text
[x0 y0 vx0 vy0 id0] [x1 y1 vx1 vy1 id1] ...
~~~

When an algorithm reads **all fields of each Particle**, AoS can be advantageous. With **`std::vector<Particle>`**, records sit contiguously spaced by **`sizeof(Particle)`**, though record size in RAM may include padding; never assume it equals the exact sum of field sizes across every ABI.

If only **x** and **vx** are needed, extra bytes from each record (y, vy, id, padding) are pulled into cache without serving that loop.

### 8.2. SoA: Co-Used Fields in Contiguous Sequences

~~~cpp
struct ParticlesSoA {
    std::vector<float> x;
    std::vector<float> y;
    std::vector<float> vx;
    std::vector<float> vy;
    std::vector<std::uint32_t> id;
};

void update_x(ParticlesSoA& p, float dt) {
    // Invariant: all field vectors have identical size.
    for (std::size_t i = 0; i < p.x.size(); ++i) {
        p.x[i] += p.vx[i] * dt;
    }
}
~~~

Semantically:

~~~text
x:  [x0 x1 x2 ...]
y:  [y0 y1 y2 ...]
vx: [v0 v1 v2 ...]
vy: [...]
id: [...]
~~~

The **`update_x`** system loads only from **`x`** and **`vx`**, leaving other fields untouched. Homogeneous arrays and sequential access improve cache efficiency and invite vectorization.

**Warning:** this method assumes vectors match in length. Production code should enforce invariants at construction or expose an API inserting/removing elements across all columns simultaneously; otherwise indices drift and corrupt access.

### 8.3. Is AoS Always Slower Than SoA?

No. If a task needs all information for an entity at once, AoS avoids jumping across multiple separate arrays. When insertions and deletions are frequent, SoA requires synchronized updates across many columns and maintaining ID → slot mappings.

Performance also depends on:

- How many fields each operation uses?
- Does the dataset fit in cache?
- Are accesses sequential, grouped, or random by ID?
- Are many elements filtered out before computing?
- Does vectorization actually occur?
- Does most runtime genuinely live in this code path or elsewhere?

Choose **layout around hot-path operations**, rather than forcing one layout onto every workload.

### 8.4. Index Is Not Identity

In SoA, **`x[i]`** and **`vx[i]`** must belong to the same entity. If insertions, deletions, or compaction shift index **`i`**, stored raw indices become stale.

An **entity ID** or stable key decouples logical identity from physical slot; an index mapping ID to slot updates whenever data moves. This is a data contract concern, not merely a speed tweak.

## 9. Combining ECS, Batch Processing, and SIMD

In **Entity-Component-System (ECS)**, entities are represented by IDs; components hold data; systems select component sets to read and transform.

Example:

- **MovementSystem** uses Position and Velocity.
- **RenderSystem** uses Position and Renderable.
- **AISystem** uses state/behavior components of another entity subset.

Instead of each entity being a monolithic object holding all fields and methods, data is grouped by **co-used components**. Some ECS engines use archetypes/chunks to keep required component groups contiguous; others use sparse sets. Each incurs different update, lookup, and iteration costs.

### 9.1. What Does Batch Processing Cut?

Suppose there are two million entities, yet a system only updates positions:

~~~text
Phase 1: select entity groups having Position + Velocity.
Phase 2: scan Position/Velocity sequentially across chunks.
Phase 3: publish state once the phase completes.
~~~

When data is contiguous, batching can:

- Cut object-lookup and per-entity dispatch overhead.
- Improve cache-line and prefetcher utilization.
- Reduce stepping through unneeded conditional branches.
- Enable compilers/libraries to apply SIMD.

Conversely, if a system needs sparse component sets or chases random entity relationships, gathering data and resolving indices still carries cost.

### 9.2. Why Can SIMD Not Fix Every Memory Bottleneck?

SIMD raises element throughput via vector instructions, yet once a loop hits the memory-bandwidth ceiling, faster addition/multiplication does not make RAM deliver more bytes per second if bandwidth is unchanged.

For a numeric loop:

~~~cpp
for (std::size_t i = 0; i < x.size(); ++i) {
    x[i] = x[i] + vx[i] * dt;
}
~~~

the compiler can vectorize when conditions hold. To tell whether it helps, measure all three:

1. Compute throughput gain from SIMD.
2. Bytes read/written at cache and RAM.
3. Share of total program runtime spent in that loop.

A solid optimization order is **ensure data is used efficiently first**, then decide whether to raise compute throughput. Even that order is not rigid: let the profiler identify the active bottleneck.

## 10. Reducing Data Movement Through Reuse and Clear Contracts

In DATA_ORIENTED_PROGRAMMING, correctness and performance reinforce each other when data has **explicit ownership**.

### 10.1. Separating Read and Write Phases

A system can be granted write permission over an array during a processing phase:

~~~text
Build phase:
  construct data in a private buffer.

Compute phase:
  system updates the arrays it exclusively owns.

Publication boundary:
  validate state, hand off read access, or publish a new version.
~~~

You do not need to copy all of memory **after every element update** in pursuit of immutability. Controlled local mutation inside a bounded scope is fine, followed by exposing a **snapshot** or stable read buffer when readers require consistency.

With **double buffering**, one region is read while the other is written. When swapping phases, ensure no reader still uses the buffer about to be reused. Merely swapping two reference variables does not solve concurrency safety.

### 10.2. Reducing Copies and Intermediate Buffers

A pipeline can create multiple intermediate arrays:

~~~text
input -> filter -> array A
      -> transform -> array B
      -> normalize -> array C
~~~

If contracts permit, you can **fuse processing stages** or work in chunk-sized batch buffers to cut bytes read/written and allocations. Still, over-fusing stages can raise register pressure, break reuse, hinder vectorization, or make code harder to test.

A balanced design keeps **logical transformations** clean while letting the execution engine schedule them into memory-efficient physical phases.

### 10.3. Compression and Data Encoding

When bandwidth is the bottleneck, compact encodings reduce transferred bytes. For instance, narrow IDs can use smaller integer widths; columnar data can use dictionary encoding or block compression.

The trade-off is **extra decoding arithmetic**. Compression helps when saved byte transfers outweigh decoding cost, or when compressed data fits better in cache. If the algorithm is already compute-bound, decoding can slow it further. Measure both sides.

## 11. Multithreading, Cache Sharing, and False Sharing

Across multiple cores, data layout also impacts **cache coherence**. Two threads may update two separate variables that lie on the same cache line. Hardware must coordinate write ownership of that line across cores, generating needless overhead.

That is **false sharing**:

~~~text
Cache line (illustrative):
| counter_of_thread_0 | counter_of_thread_1 | ... |
           ^                   ^
           |                   |
     Thread 0 writes     Thread 1 writes

Two logically independent slots, yet sharing one coherence unit.
~~~

False sharing differs from a **data race**: each thread validly modifies its own slot yet still contends on the cache line. Mitigations include partitioning data per thread, merging results at the end of a phase, or placing hot write variables on separate lines when overhead is significant.

Still, padding every field against false sharing bloats memory footprint and hurts read locality. Apply it only when measurements confirm it is a real problem.

### 11.1. NUMA and Data Placement

On multi-socket servers or **NUMA (Non-Uniform Memory Access)** architectures, a core accesses RAM attached to its local node faster/easier than RAM on a remote node. Multi-threaded array scans can be affected by how pages are allocated and where threads execute.

When running large benchmarks, pay attention to:

- Core/thread counts and thread pinning if needed.
- Where memory is allocated and first-touched.
- Shared bandwidth at the core, socket, or system level.
- Whether the dataset exceeds caches or local node RAM capacity.

Do not label every NUMA issue as "a weak CPU"; it is part of the memory-access model.

## 12. Diagnosing Bottlenecks Through Measurement

### 12.1. Start from a Meaningful Workload

Before optimizing, establish:

1. How large is realistic production data?
2. How frequently is the function called, and how much work per call?
3. Where does total program time actually go?
4. Are you measuring **single-operation latency** or **whole-system throughput**?
5. Are there p95/p99 response deadlines or memory caps?

Do not optimize a loop taking 1% of total time when another stage accounts for the real delay.

### 12.2. Signals to Observe

| Observation | Investigation Clue | Do Not Jump to Conclusions |
|---|---|---|
| RAM bandwidth nears measured maximum | Streaming / bandwidth-bound | That all SIMD gains are useless across the entire program |
| High cache misses with dependent accesses, low bandwidth | Latency-bound, pointer chasing | That spare RAM bandwidth means memory isn't involved |
| Low vector/FP throughput, few cache misses | Instruction dependencies, branches, unvectorized, or tiny load | That adding more cores will automatically speed it up |
| Adding threads yields almost no gain | Saturated bandwidth, locks, NUMA, or load imbalance | That it is definitely memory-bound |
| High allocation bytes or GC time | Excessive copies / intermediate buffers | That GC is the sole cause |
| Throughput improves while p99 worsens | Contention, buffering, GC, or background delays | That the system is fully optimized |

In some environments, profilers, CPU performance counters (cache misses, memory bandwidth, cycles, instructions), and compiler vectorization reports are available. Available counters and accuracy depend on hardware, OS, and tooling.

**100% CPU utilization does not equal compute-bound.** A core can appear busy while spending many cycles stalled waiting for data. Conversely, network- or disk-bound tasks must be analyzed at the device/I/O layer rather than purely with a RAM Roofline.

### 12.3. Controlled Measurement Process

A sound practical workflow:

1. **Lock in correctness:** outputs across variants match under defined numeric rules.
2. **Choose sizes:** a small cache-resident set and a large cache-exceeding set; model realistic scales.
3. **Warm up and repeat:** let runtime/JIT optimizations and system state stabilize where relevant.
4. **Prevent dead-code elimination:** consume measured outputs so the compiler cannot elide work.
5. **Hold comparison conditions constant:** identical data, optimization flags, thread counts, hardware, and power settings.
6. **Measure both time and traffic:** add bytes/s, cache misses, allocations, and GC if collectible.
7. **Check multiple runs:** report spreads and variance instead of trusting one number.

In C++, use optimizing compilers and an appropriate benchmark harness; in Java, use JMH, profilers, and GC counters. Never wrap a microsecond loop once with a wall clock to draw conclusions; OS noise and compiler optimizations can overwhelm the signal.

### 12.4. A Small Reasoning Experiment

Take the same numeric array and compare:

- Scanning every element **sequentially**.
- Reading the same number of elements via **shuffled indices**, keeping access and validation identical.

If random access runs much slower on large data, inspect cache misses, prefetching, and access dependencies. On small cache-resident samples, the difference may shrink or flip.

To measure fairly, both tests must perform **the same useful work** or required access volume; never compare "scan 100% of array" against "scan 1% of array" and claim it proves locality.

## 13. Four Common Optimization Decisions

### 13.1. Algorithm or Layout First?

Prioritize **algorithmic complexity** when a major gap exists. For instance, using a hash index to avoid scanning millions of records can help far more than a minor cache optimization, even though hash lookups are random.

Once the algorithm is appropriate and profiling reveals a hot data path, examine layout, batching, and reducing indirection.

### 13.2. Trade More Arithmetic to Cut RAM Reads?

Sometimes worthwhile. Recomputing a cheap value can be faster than loading a stored value from RAM, especially when inputs already live in registers or cache. Conversely, recomputing an expensive value across many cores can flip the bottleneck to compute-bound.

Weigh **bytes saved from transfer** against **extra operations** and impacts on cache/latency. Never add pointless FLOPs merely to make arithmetic intensity look prettier.

### 13.3. Snapshot or In-Place Update?

Snapshots keep contracts easy to reason about and share stably, yet copying huge arrays at every step generates heavy memory traffic. An exclusively owned write buffer or double buffering can cut intermediate copies while preserving clear data publication boundaries.

When multiple reader threads exist, analyze old-version lifetimes, ownership handoff timing, and how to guarantee readers never see partially written records.

### 13.4. Optimize CPU or the I/O Path?

If a report is slow due to reading from disk or calling network APIs, converting AoS to SoA for a short calculation may have negligible impact. A complete model includes **I/O, decoding, data movement, computation, and output writing**.

Break down stages with measurements before deciding where to optimize.

## 14. Decision Checklist for Data-Oriented Programming

Before restructuring data for speed, answer:

1. **Is there evidence of a hot path?** Measure total time and call frequency first.
2. **How many useful operations run per byte?** Estimate intensity at the relevant boundary.
3. **Does data usually sit in cache or RAM?** Working-set size matters.
4. **Is access sequential, strided, or random?** Are there pointer-chasing dependencies?
5. **Is bandwidth saturated?** If not, it may be latency-bound or another bottleneck.
6. **Which fields does the system actually use?** Does AoS, SoA, or chunking fit?
7. **Can data be reused in batches?** Do blocking, tiling, or cache-aware batching help?
8. **Do updates leak state?** Are ownership, immutability, and publication boundaries clear?
9. **Do multiple cores contend?** Shared memory, NUMA, false sharing, locks, and allocations?
10. **Is the modified version correct and faster on real load?** Measure throughput, latency, and memory.

Good data contracts keep optimization safe: systems clearly understand field semantics, ordering, and write rights, while physical layouts remain free to adapt to access patterns.

## 15. Self-Check Exercises

### Exercise 1. Finding Limits via Operations and Bytes

A function takes two huge **float32** arrays and computes a dot product, using two floating-point ops per pair and reading eight bytes total. Ignore overhead and assume all data is read from RAM.

**Question:** What is the arithmetic intensity? With 80 GB/s bandwidth, what is the memory-imposed ceiling in GFLOP/s?

**Answer:** \(I = 2/8 = 0.25\) FLOP/byte; bandwidth ceiling \(0.25 \times 80 = 20\) GFLOP/s. This is an ideal assumed ceiling; actual performance may be lower.

### Exercise 2. Distinguishing Bandwidth and Latency

Program A scans 20 GB sequentially; Program B chases 10 million pointers to random locations. Both suffer many cache misses. Why can you not conclude both are RAM-bandwidth-bound?

**Hint:** A can issue multiple independent requests / prefetch to utilize bandwidth; B depends on prior read results to find each next address, so per-access latency can dominate.

### Exercise 3. Computing the Roofline Threshold

A hypothetical GPU has **12 TFLOP/s** peak throughput for the operation and **600 GB/s** memory bandwidth. Compute \(I^*\). Under the basic Roofline model, which ceiling binds a kernel with \(I = 5\) FLOP/byte?

**Answer:** \(I^* = 12000/600 = 20\) FLOP/byte. At \(I = 5\), the memory ceiling is \(5 \times 600 = 3000\) GFLOP/s, i.e., **3 TFLOP/s**, below the 12 TFLOP/s compute ceiling.

### Exercise 4. Improving Locality

A system updates only **x** and **vx** in records containing **x, y, vx, vy, id, name** across two million entities. Propose a layout and explain when AoS could still fit.

**Hint:** SoA or chunks holding only needed fields can reduce unused loads. When most operations require all fields of a single entity, AoS can remain convenient and beneficial.

### Exercise 5. Identifying Missing Measurements

After scaling threads from 4 to 16, array scan throughput grew only 5%. A teammate concludes "we are memory-bound." What else must you gather to confirm?

**Hint:** Measure actual bandwidth, cache misses, CPU utilization, lock contention, NUMA, scheduling, working-set size, and fraction of achievable machine bandwidth. Low scaling can also stem from other bottlenecks.

### Exercise 6. When Does SIMD Fail to Deliver Expected Speed?

A very simple loop vectorizes cleanly, yet scanning a large array block stays nearly unchanged in runtime. Give two hypotheses and how to verify them.

**Hint:** Memory bandwidth may already be saturated, or another part of the program dominates runtime. Measure bytes/s, loop time share, and FLOP/s before and after.

### Exercise 7. Updating and Publishing Data

An ECS system has two position buffers: system A writes to buffer B while system B reads buffer A for rendering. Describe the phase boundary so no thread reads a buffer being written.

**Hint:** Publish B only after writes complete; never reuse A before all readers of A finish or switch to another version; use proper synchronization and ownership tracking.

### Exercise 8. Compression vs. Extra Compute?

A scan reads 8 GB doing little work per byte. A new encoding cuts read volume to 3 GB while adding decoding work. Which parameters decide whether compression helps?

**Hint:** Measured memory bandwidth, decoding throughput, cache sizes, intermediate data volume, end-to-end time, and reuse fraction.

### Exercise 9. False Sharing

Two threads update separate counters yet suffer contention despite touching distinct variables. Explain why sharing a cache line slows execution, and why padding all counters is not always ideal.

**Hint:** Cache coherence operates at line granularity. Padding separates hot writes yet enlarges the working set; confirm with a profiler first.

### Exercise 10. Fast Compute Does Not Equal a Fast System

An API spends 80 ms querying a database, 15 ms decoding JSON, and 5 ms in numeric compute. If compute optimization doubles the speed of the 5 ms segment, how much does total time drop under a simple additive model?

**Answer:** From **100 ms** to **97.5 ms**, a **2.5%** reduction. This shows you must optimize where time is actually spent; real savings also depend on whether stages overlap.

## Summary

**Compute-bound** and **memory-bound** are two distinct causes of performance limits: one is constrained by arithmetic execution capacity, the other by delivering or moving data. Within memory issues, **insufficient bandwidth** and **latency from dependent accesses** must also be separated. The Roofline model, arithmetic intensity, locality, and hardware measurements give a framework for picking optimization directions, without replacing profiling on real loads.

In **DATA_ORIENTED_PROGRAMMING**, organize data so the operations that truly need it access it efficiently: choose AoS/SoA or chunks around hot paths, increase cache reuse, apply batching and SIMD where suitable, and keep data contracts and write rights clear. **Measure before changing structure; optimize the real bottleneck; re-verify correctness and performance after every change.**
