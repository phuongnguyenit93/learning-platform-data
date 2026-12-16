# Access Latency and Memory Bandwidth

## 1. Why Does Hardware Influence How Data Is Organized?

In **Data Oriented Programming (DOP)**, we describe data explicitly, group values commonly processed together, and design transformations so they are observable and testable. One major reason is that the CPU does not access all data at equal cost. Program speed depends heavily on where data lives, what pattern accesses it, and how quickly it can reach the CPU.

Two concepts to distinguish:

- **Memory latency:** the wait time for a single access to retrieve needed data. It matters most when the next step must wait on the previous step's result.
- **Memory bandwidth:** the amount of data that can be transferred per unit time. It matters most when a program reads/writes large blocks of data and has enough independent work to sustain the transfer stream.

A system with very high bandwidth can still run slowly when a program waits on individual dependent random reads. Conversely, a high-latency access does not necessarily reduce peak throughput if many independent requests are processed in parallel.

After this lesson, you will be able to:

1. Explain the memory hierarchy and the role of cache lines.
2. Distinguish latency, throughput, and bandwidth; recognize whether a program is access-bound or compute-bound.
3. Understand spatial locality, temporal locality, working sets, and memory-level parallelism.
4. Read sequential, random, pointer-chasing, and batch-processing access patterns.
5. Evaluate when AoS/SoA layouts, NUMA awareness, prefetching, or avoiding false sharing help.
6. Design controlled memory benchmarks and interpret results without confusing synthetic numbers with application performance.

## 2. The Memory Hierarchy

The CPU has storage tiers with different capacities, latencies, and costs. They are commonly illustrated in the following order:

~~~text
          CPU core
       +-------------+
       | Registers   |  Very small, very fast
       +-------------+
       | L1 cache    |
       +-------------+
       | L2 cache    |
       +-------------+
       | L3 / LLC    |  May be shared by multiple cores
       +-------------+
              |
              v
       Main memory (DRAM)
              |
              v
       SSD / persistent storage
~~~

Tiers closer to the CPU generally have smaller capacity yet can deliver data faster. Caches retain cache lines expected to be needed again; when an access misses at one tier, hardware may have to search a lower tier.

| Tier | Characteristics | Common Role |
|---|---|---|
| Register | Inside the core, very limited count | Operands actively used by CPU instructions |
| L1 cache | Very small and close to the core; often split instruction/data | Serves hot accesses at low latency |
| L2 cache | Larger than L1, typically private per core | Holds working sets larger than L1 |
| L3 / LLC | Larger, typically shared across a group of cores | Reduces trips to DRAM |
| DRAM | Much larger capacity than caches | Holds process and OS working sets |
| SSD / storage | Durable capacity, much higher latency than DRAM | Long-term storage, not where the CPU fetches ordinary operands |

This is a general model. Level counts, capacities, sharing topology, inclusive/exclusive policies, latencies, and interconnects differ across CPU architectures. Some processors have shared L3 caches; some systems have multiple sockets and multiple NUMA domains. Therefore, check the target machine's hardware specs rather than treating the diagram as a fixed configuration.

### Why Do Cache Lines Matter?

The CPU typically moves data between caches and lower tiers in **cache lines**—contiguous blocks of bytes—rather than fetching single variables in isolation. On many common x86-64 CPUs, a cache line is 64 bytes; actual size depends on architecture.

~~~text
Illustrative 64-byte cache line

+--------+--------+--------+--------+--------+--------+--------+--------+
| byte 0 | byte 8 | byte16 | byte24 | byte32 | byte40 | byte48 | byte56 |
+--------+--------+--------+--------+--------+--------+--------+--------+
  adjacent data may be brought into cache together
~~~

If a program reads one element and continues reading neighboring elements, subsequent values may already sit in cache. If it uses one small field per cache line and jumps to a distant address, many loaded bytes yield no benefit.

Cache lines also affect writes. Multiple cores can hold copies of a line; the coherence protocol must coordinate when one core writes. Logically independent variables sharing a cache line can cause **false sharing** if cores continually write to them.

## 3. Latency and Bandwidth Are Not the Same Quantity

Picture retrieving items from a conveyor belt:

- **Latency** is like the time from placing an order until the first item reaches your hand.
- **Bandwidth** is like the number of items arriving per second once the stream is flowing steadily.

The two quantities can vary independently. A link can have high initial latency yet move massive data every second. A small random access can spend a long time waiting even though it only needs a few bytes.

| Property | Common Units | Question |
|---|---|---|
| Latency | ns, cycles | How long does one dependent read take to return a result? |
| Bandwidth | GB/s, bytes/s | How much data can transfer each second? |
| Throughput | operations/s, records/s | How many operations or records finish each second? |
| Working set | bytes, MiB, GiB | How large is the dataset actively used? |

You cannot deduce single-access latency solely from a GB/s figure. Likewise, a latency benchmark of a dependent read chain tells you nothing about peak bandwidth for independent streams.

### 3.1. Simple Quantitative Example

Suppose a program processes 10 million records, reading 8 bytes and writing 4 bytes per record. The minimum logical data volume is:

\[
10{,}000{,}000 \times (8 + 4)
= 120{,}000{,}000 \text{ bytes}
\]

If the processing stream truly must transfer 120 MB from DRAM and measured effective bandwidth is 40 GB/s in decimal units, the ideal bandwidth-imposed limit is:

\[
\frac{0.12 \text{ GB}}{40 \text{ GB/s}} = 0.003 \text{ s}
\]

The 3 ms figure is purely an **illustrative lower bound**, excluding loop overhead, cache misses, synchronization, allocations, write-allocate, auxiliary data, OS activity, or whether data is already cached. If 120 MB is logical volume while caches reduce actual DRAM traffic, this division does not describe true DRAM traffic. If random reads force waiting on each step, runtime may be dominated by latency rather than bandwidth.

## 4. Locality: Why Caches Help

Hardware knows nothing about an object's business meaning. Caches exploit access patterns to retain data likely to be reused. Two fundamental kinds of locality:

- **Temporal locality:** recently accessed data is likely to be accessed again soon—for example, a frequently updated counter or a configuration read repeatedly.
- **Spatial locality:** data near a recently accessed address is likely to be accessed next—for example, scanning contiguous elements in an array.

~~~text
Temporal locality:
  read A -> compute -> read A again
  later reads may hit the copy of A still in cache

Spatial locality:
  read A -> read A+1 -> read A+2 -> read A+3
  adjacent values may share the same cache line
~~~

### 4.1. Sequential Traversal

~~~cpp
long long sumSequential(const std::vector<int>& values) {
    long long total = 0;
    for (std::size_t i = 0; i < values.size(); ++i) {
        total += values[i];
    }
    return total;
}
~~~

A `std::vector` stores elements contiguously. The CPU can capitalize on cache lines, hardware prefetchers, and concurrent independent reads. Ascending index traversal typically produces an easily predictable pattern.

### 4.2. Pointer-Based Traversal

~~~cpp
struct Node {
    int value;
    Node* next;
};

long long sumLinked(const Node* node) {
    long long total = 0;
    while (node != nullptr) {
        total += node->value;
        node = node->next;
    }
    return total;
}
~~~

Nodes may be scattered across the heap. The CPU must read the current node's `next` pointer before knowing the next node's address. This is **pointer chasing**: reads depend on each other, making it hard to keep many independent memory requests in flight concurrently. If a node is not cached, each step may wait on a lower-tier access.

This does not mean linked lists are always slow or should never be used. They fit when inserting/deleting via an existing node reference matches the access structure. Yet if the main workload scans the entire dataset, contiguous arrays are generally more cache-friendly and easier to vectorize.

## 5. Working Set and Cache Misses

The **working set** is the dataset actively used during a processing interval. Working-set size relative to cache capacity strongly impacts cache hit rates.

- If the working set fits inside L1, L2, or LLC with good reuse, many reads are served from cache.
- If the working set exceeds cache, data can be evicted before reuse.
- If the program continually touches distant regions, loaded cache lines see low utilization.
- If multiple threads contend on a shared cache, each thread's effective working-set share shrinks.

A **cache hit** means finding the data at the queried cache level. A **cache miss** means not finding it there and searching lower levels. An L1 miss does not necessarily go to DRAM: the data may live in L2 or LLC.

| Commonly Cited Miss Type | Meaning |
|---|---|
| Compulsory / cold miss | First access to a cache line not yet loaded |
| Capacity miss | Working set exceeds the cache's retention capacity |
| Conflict miss | Addresses compete for the same cache set under cache mapping |
| Coherence miss / invalidation | Data invalidated or needing synchronization due to another core's write |

This is a common conceptual classification; CPU performance counters do not always map one-to-one onto these buckets. Consult processor and profiler documentation when interpreting hardware counters.

### Cache Capacity Is Not the Whole Story

Two algorithms with identical working-set sizes can still differ in performance because:

- One reuses data effectively while the other reads each item once.
- One reads sequentially while the other jumps to hard-to-predict addresses.
- One generates many independent requests while the other waits on each read result.
- One triggers coherence contention across cores while the other partitions data cleanly.

Therefore, inspecting array size or cache specs alone cannot predict runtime.

## 6. Memory-Level Parallelism: Hiding Latency with Independent Requests

Modern CPUs can keep multiple load operations in flight simultaneously. When a program supplies multiple independent addresses, hardware can issue several requests concurrently and utilize bandwidth while waiting for one request to finish. This capability is commonly called **memory-level parallelism (MLP)**.

~~~text
Multiple independent reads:
  load A ----\
  load B -----+---- wait concurrently ----> results
  load C -----+
  load D ----/

Pointer chasing:
  load A -> get address B -> load B
                       -> get address C -> load C
  each address depends on the prior result
~~~

Scanning a large array can achieve high bandwidth despite DRAM latency because the CPU and memory controller keep many requests in flight. A pointer-chasing chain may achieve far lower bandwidth because few requests are independent.

### 6.1. Latency Hiding Does Not Erase Latency

If a computation must wait for the exact value of the current read before determining the next address, you cannot completely hide latency by adding independent read streams. Changing the data structure or algorithm can sometimes reduce dependencies, though not every problem allows it.

For example, tree searches branch on keys and next nodes. Contiguous node layouts, cache-aware trees, or batched multi-key lookups can improve locality and MLP depending on the workload.

### 6.2. Prefetching

Prefetching brings data into cache before the program actually needs it. CPUs can automatically detect sequential patterns; some architectures and languages also permit manual prefetch hints.

Prefetching can help when future addresses are predictable and enough lead time remains to load them. It can be useless or harmful when:

- Predicted addresses are wrong, filling cache with unneeded data.
- Prefetching happens too early, causing data to be evicted before use.
- Prefetching happens too late, failing to hide latency.
- It consumes memory resources or adds unnecessary traffic.

Start with clear data layouts and access patterns; add manual prefetching only after profiling reveals a bottleneck and measurements prove improvement.

## 7. Memory Bandwidth and Throughput Limits

Bandwidth is computed as data transferred divided by elapsed time:

\[
\text{Bandwidth} =
\frac{\text{Bytes transferred}}{\text{Elapsed time}}
\]

For instance, if a system genuinely transfers 8 GB in 0.2 seconds, average bandwidth is 40 GB/s (decimal). When measuring, clarify whether you mean:

- **Theoretical bandwidth:** estimated from memory transfer rate, channel count, and hardware configuration.
- **Measured bandwidth:** throughput of a specific benchmark under specific runtime conditions.
- **Application effective bandwidth:** useful traffic achieved by the application, which may differ from actual DRAM traffic.

Do not take a vendor's peak specification and assume every program will achieve it. Real results depend on memory channels, DIMM count, actual speeds, CPU, core count, NUMA, access pattern, read/write ratio, caches, and competing processes.

### 7.1. Memory-Bound vs. Compute-Bound Problems

A **memory-bound** program is limited primarily by delivering data to the CPU—due to latency, bandwidth, or access patterns. A **compute-bound** program is limited primarily by arithmetic execution capacity.

An intuitive model is **arithmetic intensity**:

\[
\text{Arithmetic intensity} =
\frac{\text{Operations}}{\text{Bytes transferred}}
\]

If each loaded byte supports only a couple of operations, the application may be bandwidth-bound. If data is reused extensively with many operations per byte, the application may become CPU-compute-bound.

The Roofline model expresses an approximate performance ceiling:

\[
\text{Performance} \leq
\min(\text{Peak compute},
\text{Memory bandwidth} \times \text{Arithmetic intensity})
\]

This is a guiding model, not a replacement for profiling. It works best for numeric/vector kernels; applications with branches, synchronization, random latency, cache misses, or I/O may not be adequately captured by a single arithmetic intensity point.

### 7.2. Array Processing Example

~~~cpp
void addArrays(
    const float* a,
    const float* b,
    float* output,
    std::size_t count
) {
    for (std::size_t i = 0; i < count; ++i) {
        output[i] = a[i] + b[i];
    }
}
~~~

For each element, the program reads two 4-byte values and writes one 4-byte value—at least 12 bytes of logical data per addition. Arithmetic intensity per addition is low. When arrays are large enough that traffic mainly comes from DRAM, speed can be limited by bandwidth rather than CPU addition rate.

However, if arrays are small enough to reside in cache, or outputs are immediately consumed further down a pipeline, real DRAM traffic can be lower. Always distinguish the algorithm's logical byte count from the bytes actually crossing each memory boundary.

## 8. Access Patterns and Data Organization

A data structure can be convenient conceptually yet generate many unneeded loads. DOP encourages asking which data is accessed together, how often, and by which operations.

### 8.1. Array of Structures (AoS)

AoS stores complete objects contiguously:

~~~cpp
struct Particle {
    float x, y, z;
    float vx, vy, vz;
};

std::vector<Particle> particles;

void updatePositions(std::vector<Particle>& particles, float dt) {
    for (Particle& p : particles) {
        p.x += p.vx * dt;
        p.y += p.vy * dt;
        p.z += p.vz * dt;
    }
}
~~~

Each particle places position and velocity adjacent to each other. AoS is convenient when most operations need every field of a particle. It also makes passing a single object to functions natural and keeps related fields grouped.

If a pass needs only `x` across millions of particles, the CPU still pulls in cache lines containing `y`, `z`, and velocities. Some loaded data goes unused in that loop.

### 8.2. Structure of Arrays (SoA)

SoA splits each field into its own array:

~~~cpp
struct Particles {
    std::vector<float> x, y, z;
    std::vector<float> vx, vy, vz;
};

void updatePositions(Particles& p, float dt) {
    const std::size_t count = p.x.size();
    for (std::size_t i = 0; i < count; ++i) {
        p.x[i] += p.vx[i] * dt;
        p.y[i] += p.vy[i] * dt;
        p.z[i] += p.vz[i] * dt;
    }
}
~~~

SoA can help when processing field by field across many elements: values of the same field sit contiguously, cutting unneeded field loads and facilitating vectorization/SIMD. It also pairs naturally with batch processing.

On the flip side, if operations regularly need all fields of one element, SoA must touch multiple separate array regions. Inserting/deleting elements and keeping all arrays synchronized in length also require careful control.

### 8.3. AoS or SoA?

| Workload Pattern | Structure That May Fit | Reason |
|---|---|---|
| Read and update all fields of each entity | AoS | Fields of one entity sit close together |
| Scan the same field across millions of entities | SoA | That field's data is contiguous |
| SIMD kernel processing homogeneous values | SoA or AoSoA | Easy contiguous vector loads |
| Entities with many independently changing component types | ECS / SoA by component | Iterate only entities carrying required components |
| API needing a complete object for one entity | AoS or a view built from SoA | External contracts need not mirror internal layout |

There is no rule that "SoA is always faster than AoS." Choose based on actual read/write patterns, measuring cache misses, bandwidth, operation counts, and conversion cost. **AoSoA (Array of Structures of Arrays)** can pack blocks matched to vector width or cache size, though its complexity is worthwhile only when benchmarks prove a net win.

## 9. NUMA: Memory Placement Across Sockets and Nodes

In multi-socket servers or NUMA systems, each CPU node has local DRAM and can access another node's memory over an inter-socket interconnect. Accessing remote memory typically incurs higher latency or lower bandwidth than local access, depending on the system.

~~~text
NUMA node 0                       NUMA node 1
+--------------------+            +--------------------+
| CPU cores          |            | CPU cores          |
| Local memory       |<---------->| Local memory       |
+--------------------+ interconnect +-----------------+

Core on node 0:
  read local memory  -> usually more favorable
  read node 1 memory -> remote NUMA access
~~~

### First-Touch and Affinity

Some operating systems use a **first-touch** policy: a memory page is typically allocated on the NUMA node of the CPU that first touches/writes it, depending on system configuration. If one thread initializes an entire array and worker threads on other nodes process it, most data may reside on one node and cause remote accesses.

Techniques commonly considered:

- Partitioning data so each thread mostly touches memory near its node.
- Initializing or first-touching data on the threads expected to use it.
- Setting CPU affinity when workloads need stable placement.
- Measuring local/remote accesses and per-node bandwidth before optimizing.

NUMA is not limited to multi-socket servers; some modern CPUs and memory subsystems exhibit topologies more complex than one uniform DRAM pool. Still, do not add NUMA-management code to a small application unless profiling proves remote memory is a bottleneck.

## 10. False Sharing and Cache-Line Contention

**False sharing** occurs when two threads update logically distinct variables residing on the same cache line. The coherence protocol must ping-pong line ownership between cores even though the threads do not truly share a variable.

~~~text
One cache line
+----------------------+----------------------+
| thread A's counter   | thread B's counter   |
+----------------------+----------------------+
          ^                       ^
       Core A                  Core B

Two different variables, yet sharing a cache line can cause
cache-line bouncing when both write continuously.
~~~

Approaches:

- Have each thread write into its own private region and merge results after the batch.
- Align or pad hot variables to avoid sharing a cache line, if measurements confirm false sharing.
- Reduce shared-state write frequency; use local accumulation.
- Use profilers/hardware counters to confirm rather than adding padding by guesswork.

For instance, `alignas(64)` is often shown on systems with 64-byte cache lines, though it is not portable across every architecture. C++ may provide `std::hardware_destructive_interference_size` on supporting implementations; verify compiler and standard-library support.

False sharing differs from **true sharing**: in true sharing, multiple threads genuinely need to read/write the same variable or logical state. Padding cannot resolve logical contention; you must change the synchronization protocol or ownership model.

## 11. Batch Processing for Locality and Bandwidth

Processing records one by one across multiple call layers, scattering reads each time, can create heavy overhead. **Batch processing** groups records, loads needed fields into contiguous regions, processes them, and writes results in bulk.

~~~text
Per-item processing:
  read -> validate -> compute -> write
  read -> validate -> compute -> write
  read -> validate -> compute -> write

Batch processing:
  read block
       |
       v
  validate block
       |
       v
  compute block
       |
       v
  write block
~~~

Potential benefits:

- Reduces per-element API/DB calls and dispatch overhead.
- Increases sequential read/write opportunities and cache reuse.
- Opens opportunities for vectorization and SIMD over homogeneous elements.
- Reduces lock/transaction overhead when the system supports safe batch operations.

Overly large batches also carry downsides: ballooning working sets, higher response latency, higher memory retention, and broader failure blast radius. Choose batch size based on caches, memory limits, SLAs, and retry/rollback capabilities.

### Batching Does Not Automatically Provide Atomicity

A batch of 1,000 records might be written across multiple chunks or transactions. If the third chunk fails, the first two may already be committed. The contract must specify:

- All-or-nothing (atomic batch), if supported and sized appropriately.
- Partial success allowed, returning per-record outcomes.
- Chunk-level retries using explicit IDs / idempotency keys.
- Checkpointing and resumption after worker failure.

Memory optimization must never erode error semantics or data correctness.

## 12. How to Measure Latency and Bandwidth

A benchmark must answer a specific question. A large sequential benchmark measures array scan throughput; a pointer-chasing benchmark measures dependent-read latency. Neither result substitutes for the other.

### 12.1. Measuring Dependent Latency

To measure latency, build an access chain where the next address depends on the just-read data—such as a shuffled linked list. The goal is to prevent the CPU from issuing many independent reads and measure average time per hop.

Design considerations:

- Sweep dataset sizes to observe working sets inside L1, L2, LLC, and exceeding cache.
- Use an access order that defeats hardware prediction when simulating random access.
- Measure enough hops and repeat multiple times to reduce noise.
- Prevent the compiler from optimizing away results or transforming the loop.
- Separate single-read latency from data-structure construction cost.

Latency may be reported in nanoseconds per hop or cycles/load. State the measurement method and environment clearly.

### 12.2. Measuring Bandwidth

To measure bandwidth, use sequential read/write streams over a sufficiently large region—usually exceeding LLC if measuring DRAM. You can reference the STREAM benchmark methodology, selecting variants and settings suited to the system.

Basic calculation:

\[
\text{Bandwidth} =
\frac{\text{Bytes actually accounted for in the measurement}}
{\text{Elapsed time}}
\]

Clearly state how bytes are counted: reads, writes, or total traffic; logical data vs. DRAM traffic models. With a copy operation, there are both source reads and destination writes, while write-allocate and cache policies can make actual traffic differ from logical figures.

### 12.3. Factors to Control

| Factor | Why It Matters |
|---|---|
| Warm-up | JIT, page faults, cold caches, and initialization make early runs differ |
| Dataset size | Know whether data sits inside caches or in DRAM |
| CPU frequency / turbo | Frequency shifts with load and thermals |
| CPU affinity | Running on different cores/nodes changes results |
| NUMA placement | Local vs. remote memory have different latency and bandwidth |
| Thread count | Bandwidth typically scales up to a saturation point |
| Background load | Other processes contend for cores, caches, and memory controller |
| Compiler optimizations | Compilers may vectorize, eliminate, or transform loops |
| Repetition and statistics | Run multiple trials; inspect median/percentiles and variance |
| Correctness | Benchmarks must compute and verify outputs so work is not elided |

Do not wrap a timer once around a tiny loop. Run long enough, repeat, apply sound statistics, and record machine specs, compiler, flags, data, thread count, and thread pinning if used.

## 13. From Profiling to Optimization Decisions

A practical workflow:

**Step 1 — Define the goal.** Are we lowering per-request latency, raising records per second, or shrinking memory footprint?

**Step 2 — Locate hot regions.** Use a profiler to see whether the CPU is computing, waiting on memory, waiting on I/O, or synchronizing.

**Step 3 — Inspect access patterns.** Sequential or random? Pointer chasing? Loading unused fields? Working set spilling out of cache?

**Step 4 — Formulate a hypothesis.** E.g., switching AoS to SoA will reduce traffic because the kernel uses two fields; or batching will cut accesses and call overhead.

**Step 5 — Make a small change and remeasure.** Hold data and environment constant, verify exact correctness, and compare medians/percentiles.

**Step 6 — Check secondary costs.** Does the new layout raise update cost, conversion overhead, memory footprint, complexity, or latency on another path?

**Step 7 — Keep changes only when real gains exist.** Document workload, test machine, before/after metrics, and applicability limits.

### Evidence to Look For in a Profiler

- L1/L2/LLC cache miss rates.
- DRAM bandwidth relative to achievable system bandwidth.
- Cycles stalled on memory or backend.
- Load/store counts and memory request parallelism.
- Cache-line contention / coherence traffic.
- Local vs. remote NUMA access distribution.
- Time spent in allocations, GC, locks, and I/O.

Counter names and interpretations differ across Intel, AMD, ARM, and tools. Do not treat a single counter in isolation as absolute proof; cross-check multiple metrics and application-level profiles.

## 14. Common Misconceptions

| Misconception | Reality |
|---|---|
| High CPU GHz means all data accesses are fast | Waiting on cache misses or DRAM can dominate runtime |
| High bandwidth means low latency | They are two distinct quantities |
| Every cache miss goes to DRAM | L1 misses can be served by L2 or LLC |
| Reading 4 bytes loads only 4 bytes | Hardware typically transfers in cache lines |
| Sequential and random access of the same byte count take equal time | Locality, prefetching, and MLP create large differences |
| SoA is always faster than AoS | Depends on fields accessed together and update patterns |
| Adding threads always increases bandwidth | Memory controllers and DRAM can saturate |
| Adding prefetch always lowers latency | Wrong or early prefetches can waste cache and bandwidth |
| Padding every struct improves performance | Padding enlarges footprint and can hurt locality |
| NUMA matters only to kernel programmers | Multi-threaded apps on NUMA machines can hit remote access penalties |
| Small-array benchmarks reflect DRAM bandwidth | Data can fit completely inside caches |
| Every app should hit theoretical peak bandwidth | Access patterns, compute, sync, and actual traffic limit results |

## 15. Practical Exercises

### Exercise A — Distinguish Latency and Bandwidth

One benchmark scans 1 GiB of a contiguous array quickly; another chases random pointers across 1 GiB of nodes. Explain why the two measurements can show dramatically different throughputs despite identical data sizes. State how results should be reported for each benchmark.

**Pass criterion:** distinguish sequential throughput from per-dependent-read latency, without substituting one metric for the other.

### Exercise B — Working Set and Cache

Write a program scanning an integer array across increasing sizes from small to large. Measure time per element and note inflection points as sizes cross cache levels. Explain why empirical knees do not always align cleanly with nominal cache sizes.

**Pass criterion:** includes warm-up, repeated runs, output validation, and recorded environment details.

### Exercise C — AoS and SoA

Generate particle data with position and velocity. Write two versions updating only position: one using AoS, one using SoA. Measure at the same element count and compare elapsed time, useful bytes read, vectorization potential, and conversion cost.

**Pass criterion:** avoid gut-feel conclusions; specify which workloads benefit from each layout.

### Exercise D — False Sharing

Spawn two threads incrementing two independent counters. Place both variables adjacent, then test an aligned/padded variant. Measure multiple times and verify final counts. Explain cache-line bouncing and why alignment size must reflect the target platform.

**Pass criterion:** distinguish false sharing from two threads concurrently writing the same variable.

### Exercise E — Batching and Bandwidth

An API processes 100,000 records. Compare per-record reads/writes against various batch sizes. Measure throughput, p95 latency, peak memory, and behavior when a batch encounters an error.

**Pass criterion:** explain how large batches can boost throughput while raising latency or footprint; define partial-success vs. atomic-batch policies.

## 16. Self-Assessment Checklist

- [ ] Can distinguish latency, bandwidth, throughput, and working set.
- [ ] Understand data movement in cache lines and the role of the cache hierarchy.
- [ ] Can identify temporal locality, spatial locality, and pointer chasing.
- [ ] Distinguish misses across cache tiers and do not assume every miss goes to DRAM.
- [ ] Understand memory-level parallelism and limits of dependent access chains.
- [ ] Know when AoS, SoA, or AoSoA may be appropriate.
- [ ] Recognize false sharing, true sharing, and remote NUMA accesses.
- [ ] Evaluate batching across throughput, latency, memory footprint, and error semantics.
- [ ] Benchmarks separate latency from bandwidth, include warm-up, repetitions, and output verification.
- [ ] Every optimization decision is backed by profiling or representative measurements.

## Conclusion

**Latency** measures how long you wait for data; **bandwidth** measures how much data can transfer per unit time. CPUs lower access costs through cache hierarchies, exploiting locality, prefetching, and overlapping independent memory requests. Yet dependent random accesses, oversized working sets, NUMA placement, and false sharing can severely degrade performance despite high theoretical bandwidth specs.

Data-oriented thinking organizes data around access patterns: use contiguous structures when scanning, consider SoA for field-oriented processing, batch for locality, and control ownership to avoid contention. Measure latency and bandwidth separately, profile representative workloads, and only then choose optimizations—aiming to improve real performance while keeping data contracts and system behavior clear.
