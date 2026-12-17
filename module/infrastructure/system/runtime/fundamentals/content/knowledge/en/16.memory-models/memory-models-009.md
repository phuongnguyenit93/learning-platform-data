# False Sharing and the Impact of Data Layout on Cache Lines

In multithreaded programs, two threads can update two completely different variables and still degrade each other's performance. The root cause often lies in how CPUs manage caches: hardware typically tracks data coherence per **cache line**, not per individual variable. If two independent variables sit on the same cache line and are written alternately by different CPU cores, ownership of that cache line may bounce continuously between cores.

This phenomenon is called **false sharing**. The threads do not actually need to share the same variable, yet data layout causes them to contend over the same cache unit. Consequently, field layout, alignment, padding, and per-thread data partitioning can significantly impact throughput and latency.

This lesson belongs to the **Memory Models** chapter of the **RUNTIME_FUNDAMENTALS** module. Runtime in this scope means the runtime of **programs and software in general**, not tied to a single programming language. Examples assume multi-core CPUs with coherent caches; exact cache-line sizes, coherence protocols, and profiling tools depend on architecture and platform.

## 1. What Is a Cache Line?

A CPU normally does not read or write individual bytes straight from RAM for each instruction. It uses cache levels to keep copies of data regions likely to be reused.

A unit of data typically moved or tracked between caches and memory is called a **cache line**. When the CPU needs an address, hardware normally fetches the cache line containing that address into cache. Neighboring bytes are brought into the same line as well.

Illustrative example with a 64-byte cache line:

~~~text
One cache line:
+---------------------------------------------------------------+
| byte 0 ... byte 63                                            |
+---------------------------------------------------------------+

Small variables sitting at different offsets in the same line:
counter_A: offset 0..7
counter_B: offset 8..15
counter_C: offset 16..23
counter_D: offset 24..31
~~~

64 bytes is a common size on many modern CPUs, though not a universal rule across all architectures. Actual cache-line size and coherence unit must be verified on the target platform.

### 1.1. Cache Levels

A system can have multiple cache levels:

- **L1 cache:** usually small and very close to the CPU core; many designs provide private L1 caches per core.
- **L2 cache:** usually larger than L1; may be per-core or organized by cluster.
- **Last-level cache (LLC):** the final cache level before main memory; may be shared across multiple cores or core groups.

~~~mermaid
flowchart TB
    C0["Core 0"] --> L10["Core 0 L1 / L2"]
    C1["Core 1"] --> L11["Core 1 L1 / L2"]
    C2["Core 2"] --> L12["Core 2 L1 / L2"]
    L10 --> LLC["Last-level cache / shared interconnect cache"]
    L11 --> LLC
    L12 --> LLC
    LLC --> RAM["Main memory"]
~~~

The diagram illustrates just one organizational style. Some CPUs share certain cache levels while others keep private caches per core or per cluster; do not deduce exact topology solely from the labels L1/L2/L3.

### 1.2. Cache Lines and Locality

Caches exploit two common forms of locality:

- **Temporal locality:** recently accessed data is likely to be accessed again soon.
- **Spatial locality:** data near a recently accessed location is also likely to be used.

Cache lines group adjacent bytes to leverage spatial locality. This helps when scanning an array sequentially, yet also causes false sharing when threads write independent variables placed close together.

## 2. Cache Coherence and Cache-Line Ownership

On cache-coherent multi-core systems, multiple cores can hold copies of the same cache line. Hardware must enforce rules so cores do not use conflicting modified copies.

A common principle is that when a core wants to write to a cache line, it must acquire exclusive write ownership or execute an equivalent protocol step. Potentially conflicting copies in other cores are invalidated or updated per protocol.

Many CPUs use protocols in the MESI family or variants, with conceptual states such as:

| State | General Meaning |
| --- | --- |
| **Modified (M)** | The cache line has been modified in this cache; this copy must be handled per coherence protocol. |
| **Exclusive (E)** | This cache holds an exclusive copy, unmodified relative to required system state. |
| **Shared (S)** | Multiple caches may concurrently hold read-only copies per protocol. |
| **Invalid (I)** | The copy in this cache is no longer valid for direct use. |

This is an explanatory model; real protocols may have additional states and details. The key takeaway for false sharing is that **coherence usually operates at cache-line granularity**. One core writing a single byte can invalidate the copy of the entire line in other cores, even when those cores only care about other variables on that line.

## 3. What Is False Sharing?

**False sharing** occurs when multiple threads access different variables that sit on the same cache line, and at least one thread performs writes causing coherence to coordinate line ownership.

Example:

~~~text
Cache line 0 (64 bytes, illustrative):
+----------------------+----------------------+
| counter_A (8 bytes)  | counter_B (8 bytes)  |
+----------------------+----------------------+

Core 0 continuously increments counter_A
Core 1 continuously increments counter_B
~~~

The two cores do not write the same variable. However, because both counters share the same cache line, writes force cache-line ownership to bounce between Core 0 and Core 1.

~~~mermaid
sequenceDiagram
    participant C0 as Core 0
    participant C1 as Core 1
    participant H as Coherence system
    C0->>H: Request write ownership for line containing counter_A
    H-->>C0: Grant write ownership; conflicting copy at C1 invalidated
    C1->>H: Request write ownership for same line for counter_B
    H-->>C1: Transfer ownership; copy at C0 invalidated
    C0->>H: Write counter_A, must re-acquire ownership
    H-->>C0: Cache line transfers back to C0
~~~

As a result, the cache line can continuously "ping-pong" between cores. CPUs must exchange coherence messages and wait for ownership, degrading performance even though the variables are independent at the program level.

### 3.1. Why Is It Called False Sharing?

The two threads do not intend to exchange data through a shared variable. They merely happen to access distinct addresses belonging to the same coherence unit. Sharing arises at the hardware level due to data layout, not from the data semantics intended by the application.

### 3.2. Common Conditions

False sharing typically requires:

1. Independent variables lie on the same cache line or relevant coherence unit.
2. At least one thread writes to part of the line.
3. Threads run on cores or caches requiring coherence coordination.
4. Access frequency is high enough that ownership-transfer overhead becomes significant.

If all threads only read the line, they can normally hold Shared copies concurrently without write-induced ping-ponging. If only one core accesses it, cross-core false sharing does not arise.

## 4. How False Sharing Differs from True Sharing

**True sharing** occurs when multiple threads actually access the same data location or shared variable. **False sharing** occurs when threads access different locations that share a cache line.

| Aspect | True Sharing | False Sharing |
| --- | --- | --- |
| Data addresses | Multiple threads use the same location/object | Each thread uses a different location |
| Sharing at application logic level | Yes | Not necessarily |
| Coherence contention | Can occur | Can occur due to sharing a cache line |
| Common solutions | Reduce shared updates, sharding, synchronization, or change algorithm | Separate data by cache line, alignment, padding, per-thread partitioning |
| Example | Multiple workers incrementing one global counter | Each worker increments its own counter, but counters sit adjacent on one line |

Both can coexist. For instance, a program may have a global counter suffering true sharing while per-worker counters suffer false sharing.

### 4.1. False Sharing Is Not Automatically a Data Race

If two threads access two different variables and each variable follows the environment's synchronization rules, false sharing is primarily a performance issue. Coherence still preserves consistency of cache lines per hardware protocol.

A data race is an execution-model memory-access defect: conflicting operations on the same location lacking required synchronization. False sharing does not involve two threads accessing the same location; therefore, you cannot conclude a data race exists merely because two variables share a cache line.

Conversely, eliminating false sharing does not guarantee a program is free of data races.

## 5. Example: Per-Worker Counters

Suppose a program has four workers. Each worker increments its own counter to track processed tasks:

~~~text
counter[0]  // updated only by Worker 0
counter[1]  // updated only by Worker 1
counter[2]  // updated only by Worker 2
counter[3]  // updated only by Worker 3
~~~

If the counters are 8-byte integers placed contiguously, they can all reside on one 64-byte cache line:

~~~text
One cache line:
+----------+----------+----------+----------+------------------+
| counter0 | counter1 | counter2 | counter3 | remainder        |
| 8 bytes  | 8 bytes  | 8 bytes  | 8 bytes  |                  |
+----------+----------+----------+----------+------------------+
     ^          ^          ^          ^
   Core 0     Core 1     Core 2     Core 3
~~~

Each worker updates its own variable, yet four workers contend over the same cache line. If counters are updated very frequently, coherence overhead can consume a substantial share of execution time.

An alternative layout dedicates a cache line per counter:

~~~text
Cache line 0: [counter0][padding............................]
Cache line 1: [counter1][padding............................]
Cache line 2: [counter2][padding............................]
Cache line 3: [counter3][padding............................]
~~~

When counters are genuinely aligned and placed on separate lines, Worker 0 can update `counter0` without invalidating lines holding `counter1`, `counter2`, or `counter3`.

This is a conceptual layout. Padding must be based on platform coherence line size and alignment; merely inserting an arbitrary number of bytes may fail to separate two variables onto distinct lines.

## 6. Alignment and Padding to Avoid False Sharing

### 6.1. Aligning to Cache Lines

To separate data, ensure the starting address of each unit is aligned to a cache-line boundary and the stride between units is large enough that they do not share a line.

Conceptual example with a 64-byte cache line:

~~~text
slot_stride = 64 bytes
slot[0] starts at an address divisible by 64
slot[1] starts at slot[0] + 64
slot[2] starts at slot[1] + 64
~~~

In implementations, cache-line size should not be hardcoded if software runs on multiple platforms. Use platform queries or a project-selected abstraction. Also verify the allocator actually returns memory with the requested alignment.

### 6.2. Padding Between Fields

Padding consists of bytes carrying no business data, inserted between fields or elements to alter their relative placement. The goal is placing data written independently by different cores onto separate cache lines.

Conceptual structure example:

~~~text
struct WorkerCounter:
    value: 8 bytes
    padding: enough bytes to occupy a separate cache line
~~~

If an array holds these structures, each element needs appropriate stride and alignment. Padding inside the struct without aligning the first element or ensuring proper stride may be insufficient.

### 6.3. Padding Is Not Free

Expanding each 8-byte counter into a 64-byte slot increases memory footprint considerably. Consequences can include:

- Increased cache capacity consumption.
- Fewer elements fitting in a single cache line during sequential reads.
- Increased TLB pressure if data spans more pages.
- Larger heap usage and higher initialization/copy costs.
- Reduced locality when fields normally accessed together are pushed apart.

Therefore, apply padding to hot data backed by evidence of false sharing, rather than padding every field in the program.

## 7. Data Layout by Thread Ownership

An effective way to prevent false sharing is designing data around **ownership**:

- Each worker has its own private region for updates.
- Workers write only to data they own during processing phases.
- Aggregation occurs in batches or at synchronization points.
- Data is shared only when genuinely necessary.

Example:

~~~text
Worker 0 -> local_stats_0
Worker 1 -> local_stats_1
Worker 2 -> local_stats_2
Worker 3 -> local_stats_3

At aggregation point:
global_stats = sum(local_stats_0 ... local_stats_3)
~~~

If each `local_stats` region is separated from other workers' regions by cache lines, frequent updates proceed independently. After a phase, the program aggregates results in a single read pass or reduction step.

### 7.1. Sharding

**Sharding** splits a shared state or structure into multiple smaller parts. Each worker updates its own shard or a shard selected by key; when an aggregate read is needed, the system merges results.

For example, instead of every worker incrementing one global counter, each worker increments a local counter. This reduces true sharing on the global counter and can eliminate false sharing if local counters are laid out properly.

Trade-offs:

- Reading the aggregate value may require summing multiple shards.
- Memory used for state increases.
- Rules are needed when workers exit or shards are handed off.
- If shards still share a cache line, false sharing can persist.

## 8. Array of Structures and Structure of Arrays

How data fields are organized determines which bytes sit next to each other and which threads access them.

### 8.1. Array of Structures (AoS)

AoS stores multiple records, each record containing all fields of one object:

~~~text
records = [
    { position, velocity, status },
    { position, velocity, status },
    { position, velocity, status },
    ...
]
~~~

AoS works well when a single thread processes almost all fields of each record. However, if different threads update different fields or adjacent records, hot fields may lie on the same cache line.

### 8.2. Structure of Arrays (SoA)

SoA stores each field type as a separate array:

~~~text
positions = [ ... ]
velocities = [ ... ]
statuses = [ ... ]
~~~

SoA can be helpful when a job processes the same field across many elements, or when threads are assigned per array. It facilitates sequential access and vectorization in certain workloads.

### 8.3. Neither Layout Is Universally Better

| Aspect | AoS | SoA |
| --- | --- | --- |
| Accessing multiple fields of one record | Usually convenient | May require accessing multiple arrays |
| Scanning one field across many records | May load unneeded fields too | Can yield better locality |
| Partitioning by record | Easy to split groups of records | Must split arrays at matching indices |
| False sharing risk | Can occur between adjacent records/fields | Can occur at chunk boundaries or between adjacent elements |
| Suitability | Depends on access pattern | Depends on access pattern |

Switching from AoS to SoA does not automatically eliminate false sharing. If two workers write adjacent elements of the same array, they can still share a cache line. Partition along cache-line boundaries or use sufficiently large chunks.

## 9. Partitioning Work Along Cache-Line Boundaries

When multiple workers process one array concurrently, index partitioning affects write boundaries:

~~~text
Worker 0: elements 0 .. 99
Worker 1: elements 100 .. 199
~~~

If elements 99 and 100 sit in the same cache line, the two workers write different elements yet still share the line at the chunk boundary.

One approach chooses chunk start/end indices so write boundaries align with cache lines when element size and layout permit:

~~~text
chunk_bytes = number_of_elements * element_size
chunk boundary is aligned to a cache-line boundary
~~~

This is especially useful for large arrays divided into contiguous regions for workers. For complex structs or element sizes that do not evenly divide cache lines, compute actual byte boundaries rather than merely splitting element counts evenly.

### 9.1. Avoiding Two Workers Updating the Boundary

Even when each worker owns a distinct index range, elements at the start/end of a range can still share a line with the next worker's elements. You can:

- Round chunk boundaries up/down to cache-line size.
- Insert boundary padding if data semantics allow.
- Use larger blocks so boundary cost is tiny relative to total work.
- Switch to local buffers and merge later.

## 10. Hot Data and Cold Data

**Hot data** is accessed frequently on critical execution paths; **cold data** is accessed rarely or only in specific scenarios.

If hot fields of multiple workers sit next to cold fields or metadata updated elsewhere, the layout can trigger unnecessary cache traffic. Some designs separate:

- Hot fields read/written frequently.
- Cold fields used only when needed.
- Per-thread mutable metadata.
- Read-only or rarely modified metadata.

Separating hot/cold can improve locality and reduce false sharing when fields are updated independently. However, splitting too aggressively can increase accesses to disparate regions, add indirection, or scatter data needed together.

## 11. Read-Mostly Data and False Sharing

Multiple threads only reading the same cache line can normally hold Shared copies without repeatedly transferring write ownership. Yet if one thread writes another field in the same line, copies of the line in reading cores can be invalidated.

Example:

~~~text
Cache line:
  immutable_config   // read-only by many threads
  update_counter     // frequently written by one thread
~~~

If both fields share a line, updating `update_counter` forces cores to reload the line holding `immutable_config` even though configuration contents never changed.

In such cases, separating rarely modified data from frequently written data keeps read-mostly copies stable.

## 12. Atomic Operations Do Not Solve False Sharing

A counter may require atomic operations so multiple threads update a value properly. However, atomics only guarantee synchronization semantics for operations on the variable per the memory model; they do not alter cache-line size or coherence granularity.

Example:

~~~text
atomic counter_A
atomic counter_B

Core 0 increments counter_A
Core 1 increments counter_B
~~~

If both atomic counters sit on the same cache line, read-modify-write operations still contend for line ownership. They are independent in address, yet coherence still operates per cache line.

Nor should you drop atomics merely to reduce false sharing when multiple threads genuinely update the same variable. Ensure correctness first; optimize layout and algorithms afterward.

### 12.1. Memory Fences and Volatile Are Not Fixes Either

Memory fences control observation order of memory operations per memory model; `volatile` has environment-dependent meaning and generally does not resolve cache-line contention. These mechanisms do not move two variables onto separate cache lines.

To reduce false sharing, change layout, alignment, partitioning, or update frequency; you cannot just add fences or change qualifiers and expect coherence contention to vanish.

## 13. Common False-Sharing Scenarios

| Scenario | Why It Can Happen |
| --- | --- |
| Private counters in an array | Adjacent elements sit in the same cache line. |
| Statistics fields in worker structs | Each worker writes its own field, but structs are placed adjacent. |
| Queue head/tail indices | Two threads update distinct indices located on the same line. |
| Status flags and counters | One thread updates a flag while another increments an adjacent counter. |
| Array chunk boundaries | Two workers write two elements on opposite sides of a boundary within one line. |
| Allocator or runtime metadata | Multiple threads update independent fields in nearby metadata. |
| Read-mostly data next to a counter | Writing one field invalidates copies containing read-only fields. |

These are prime spots to inspect when profiling shows high coherence traffic or throughput failing to scale as workers are added. They do not prove false sharing by themselves; measure and verify addresses/layouts.

## 14. Distinguishing False Sharing from Other Slowdowns

Poor performance in multithreaded programs can stem from many causes:

- **True sharing:** multiple workers updating the same data.
- **False sharing:** workers updating different data within the same cache line.
- **Lock contention:** multiple workers waiting on the same lock.
- **Memory bandwidth saturation:** total read/write traffic exceeding memory bandwidth.
- **NUMA locality:** threads accessing memory regions attached to remote CPU nodes.
- **Load imbalance:** some workers having more work than others.
- **Synchronization overhead:** barriers, atomics, or inter-worker communication occurring too frequently.

False sharing typically manifests via coherence traffic or cache-to-cache transfers on lines bounced back and forth by writes. High cache misses alone are inconclusive because misses can also arise from large working sets or random access patterns.

## 15. Measuring and Confirming False Sharing

Before altering layout, verify whether false sharing is truly occurring.

### 15.1. Scaling Performance vs. Worker Count

An observable symptom:

- One worker achieves good throughput.
- Adding workers fails to improve or degrades throughput.
- CPU utilization is high while useful work rises little.
- The effect is sharper when workers update small data items frequently.

This is only a symptom, not proof. Lock contention, memory bandwidth, or scheduling can produce similar symptoms.

### 15.2. Profiling Cache Coherence

Depending on CPU and tooling, you can inspect:

- Cache-to-cache transfers.
- HITM or equivalent events linked to cache lines modified in another cache.
- Cache invalidation / ownership requests.
- Coherence traffic or line transfer counts.
- Memory addresses frequently experiencing contention.

Event names and interpretation depend on architecture. Some profilers have false-sharing detection modes correlating accessed addresses with threads and cache lines.

### 15.3. Checking Layout and Addresses

To confirm, determine:

1. Starting addresses of fields/elements.
2. Size of each field.
3. Alignment and stride of structs/arrays.
4. Cache-line size or coherence granularity.
5. Which worker reads/writes each address.

If two addresses written by different cores sit within the same cache line, that provides structural evidence supporting a false-sharing hypothesis. Continue measuring to quantify performance impact.

### 15.4. Controlled Benchmarking

A useful benchmark should compare:

- Original layout vs. padded/aligned layout.
- Same worker count, same data, and same workload.
- Multiple runs with proper warm-up.
- Both throughput and latency.
- Memory consumption and cache/TLB impact.

Do not change algorithm, worker count, layout, and synchronization simultaneously if your goal is isolating the effect of false sharing.

## 16. Ways to Reduce False Sharing

### 16.1. Separate Independently Written Variables

Move data frequently written by different threads onto separate cache lines using proper alignment and padding.

### 16.2. Use Thread-Local Data

Each worker accumulates results in a private region and aggregates in batches. This cuts updates to shared regions.

### 16.3. Shard State

Replace one centralized updated structure with multiple shards. Each worker or worker group has its own data region; merging happens when needed.

### 16.4. Partition Arrays by Cache Line

Choose chunk boundaries so two workers do not write to the same cache line at the seam. For small elements, round boundaries by byte count rather than element count.

### 16.5. Separate Read-Mostly and Frequently-Written Data

Place rarely changing data apart from frequently updated counters/flags so writes do not invalidate read-only copies.

### 16.6. Reduce Write Frequency

Accumulate updates in local variables or buffers, then write results in batches. This reduces cache-line write-ownership requests.

### 16.7. Consider Alternative Data Structures

AoS, SoA, queues, ring buffers, sharded maps, or per-worker state can produce better layouts. Choose based on real access patterns, not technique buzzwords.

## 17. Trade-Offs When Optimizing Data Layout

Reducing false sharing is not the sole goal. Layouts must balance multiple factors:

| Change | Potential Benefit | Cost / Risk |
| --- | --- | --- |
| Pad each counter | Reduces cache-line sharing across workers | Increases footprint and cache/TLB pressure |
| Align each worker slot | Clean line boundaries | Depends on cache-line size and allocator |
| Switch to SoA | Contiguous field scans, avoids loading unused data | Can complicate per-object operations |
| Local accumulation | Reduces shared updates | Requires aggregation and can leave global totals temporarily stale |
| Sharding | Reduces contention on central state | Increases memory and merge cost |
| Split hot/cold fields | Improves hot-path locality | Increases accessed regions and indirection |
| Split chunks by cache line | Reduces boundary contention | May produce uneven chunks or leftover padding |

An optimization is worthwhile only if it improves the real workload. Excessive padding can bloat the working set enough to cause more cache misses than the original false-sharing cost.

## 18. NUMA and False Sharing

On NUMA systems, memory is organized into multiple nodes attached to CPU groups. Accessing memory on a local node typically has different latency/bandwidth than accessing a remote node.

False sharing across cores on the same node already causes cache-line ownership transfers. If the cores belong to different nodes, transferring lines across inter-node links can cost even more.

Related measures:

- Pin workers to appropriate CPUs/nodes when the workload warrants it.
- Allocate data near the node workers use via first-touch policy or NUMA allocators.
- Separate independently updated cache lines.
- Avoid having a single shard updated from multiple nodes unnecessarily.

NUMA placement and false sharing are related but distinct problems. A region placed on a remote node can be slow even without false sharing; a cache line ping-ponging between two nodes can combine both costs.

## 19. End-to-End Example: Worker Pool Statistics Counters

A service has 8 workers and wants to count requests processed per worker. Initial layout:

~~~text
worker_counts[8]

Worker i:
    worker_counts[i] += 1

At reporting time:
    total = sum(worker_counts)
~~~

If elements sit contiguously, multiple workers may write different counters inside the same cache line. An alternative design uses aligned slots:

~~~text
WorkerStats:
    count
    padding_to_cache_line_boundary

worker_stats[8]

Worker i:
    worker_stats[i].count += 1
~~~

Alternatively, each worker keeps a local counter in private state and exports results at aggregation points. The second approach avoids updating shared counters on the hot path altogether.

Before choosing, measure:

- Throughput scaling from 1 to 2, 4, and 8 workers.
- Cache-to-cache transfers or coherence events.
- Memory footprint of `worker_stats`.
- Aggregation time for metrics.
- Request latency under realistic load.

If padding cuts coherence traffic with negligible footprint growth, it may fit well. If local accumulation is already fast enough and simpler, avoid complex padding.

## 20. False-Sharing Diagnosis Workflow

When a multithreaded program fails to scale as expected, inspect in order:

1. **Identify hot data:** which fields or elements are written frequently?
2. **Identify ownership:** which worker reads/writes each region?
3. **Measure before changing:** check throughput, latency, and coherence events.
4. **Inspect addresses:** do the variables share a cache line?
5. **Rule out true sharing:** are threads actually updating the same variable?
6. **Test separated layouts:** alignment, padding, local state, or sharding.
7. **Re-measure with the same workload:** compare both performance and memory.
8. **Check side effects:** cache footprint, TLB, NUMA, and aggregation cost.

| Symptom | Possibilities to Check |
| --- | --- |
| Adding workers yields no throughput gain | False sharing, true sharing, lock contention, or memory bandwidth |
| High CPU usage with few completed tasks | Cache-line ping-pong, spin loops, or excessive synchronization |
| Multiple private counters still contend | Counters may sit on the same cache line |
| Padding sharply boosts performance | Old layout likely caused false sharing |
| Padding makes it slower | Increased footprint/cache/TLB pressure, or false sharing wasn't the bottleneck |
| Slow only when workers span multiple sockets | Inter-node coherence traffic or NUMA locality |
| Array fast with one worker, slow with many | Chunk boundaries or concurrent write layout needs inspection |

Do not conclude false sharing just because padding speeds up a run once. Repeat measurements and control variance from the scheduler, CPU frequency, cache warm-up, and background load.

## 21. Common Misconceptions

**"Two different variables cannot contend in cache."** No. They can sit on the same cache line and trigger coherence traffic on writes.

**"False sharing equals a data race."** No. Two threads can update independent variables properly while still causing performance false sharing.

**"Just adding padding fixes false sharing."** Not necessarily. Alignment and stride must match the coherence line; misplaced padding or missing alignment may fail to separate data.

**"A cache line is always 64 bytes."** No. 64 bytes is common, yet must be verified per architecture and platform.

**"Atomic operations eliminate false sharing."** No. Atomics ensure update semantics, yet independent atomics can still share a cache line.

**"Memory fences solve cache-line ping-pong."** No. Fences control memory ordering; they neither separate data nor eliminate line ownership requests.

**"SoA is always better than AoS."** No. Suitable layout depends on which fields are accessed together and how work is partitioned across workers.

**"More padding is always better."** No. Padding increases footprint, cache pressure, and TLB pressure; use it only when benefits are measured.

**"If cache misses are low, there cannot be false sharing."** No. Coherence traffic can be substantial without appearing simply as a high aggregate cache-miss rate.

## 22. Self-Check Questions

**Scenario 1.** Two workers increment two different counter variables. Why can they still degrade each other's performance?

If both variables sit on the same cache line, every write by one worker can invalidate the copy of the line in the other core. Cores contend for ownership of the same line despite distinct logical variables.

**Scenario 2.** Two threads only read the same cache line. Does false sharing necessarily occur?

Normally there is no write-induced ping-ponging if neither thread modifies the line. Read-only copies can coexist under the coherence protocol.

**Scenario 3.** Two atomic counters sit side by side in an array. Do atomics eliminate false sharing?

No. Atomics protect operations on each individual counter; coherence can still operate over the whole cache line containing both counters.

**Scenario 4.** Why can padding a counter to a full cache line make a program slower?

Footprint increases, reducing data density in caches and potentially increasing TLB or memory pressure. If false sharing is not the main bottleneck, padding overhead can outweigh gains.

**Scenario 5.** Two workers write two elements on opposite sides of a chunk boundary. Why must cache lines still be checked?

The two elements can be distinct yet sit in the same cache line if the chunk boundary splits a line. Align boundaries by byte/cache line or use local buffers.

**Scenario 6.** A profiler reports high coherence traffic. Can you immediately conclude it is false sharing?

No. True sharing, lock contention, or other synchronization operations also generate coherence traffic. Inspect accessed addresses and reading/writing threads to distinguish them.

## Summary

False sharing occurs when threads operate on independent data that happens to share a cache line. Because coherence typically tracks ownership at cache-line granularity, a write by one thread can invalidate copies of the line in other cores and force the cache line to bounce back and forth across cores.

Mitigating false sharing usually starts by identifying hot data and per-worker ownership, then measuring coherence traffic and inspecting addresses/layouts. Alignment, padding, sharding, local accumulation, appropriate SoA/AoS choices, and cache-line-aligned partitioning can all help, each carrying costs in memory, cache, TLB, and complexity. **Data layout should reflect how the program actually reads/writes and divides work**, rather than merely following the logical shape of data structures.
