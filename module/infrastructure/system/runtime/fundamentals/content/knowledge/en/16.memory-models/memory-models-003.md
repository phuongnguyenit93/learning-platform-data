# CPU Caches and Consistency Across Data Copies

## 1. Why Can One Piece of Data Have Multiple Copies?

Modern CPUs can execute instructions vastly faster than RAM access times. To bridge this gap, systems use multiple layers of **cache**. One core may hold a copy of data in its private cache; other cores may also hold copies of the same memory region. RAM remains the primary backing store under the system memory model, while cached copies enable the CPU to read and write faster.

When multiple cores access the same address, the system must ensure they do not use conflicting copies in ways that break program correctness. The hardware mechanism coordinating cached copies is called **cache coherence**. However, cache coherence does not automatically solve all read/write ordering issues across threads; that also involves the **memory consistency model** and software synchronization mechanisms.

This lesson belongs to the **Memory Models** chapter of the **RUNTIME_FUNDAMENTALS** module, which explores the runtime of programs and software in general, independent of programming languages. The focus is on understanding why multiple data copies exist, how cache coherence maintains them, and why multithreaded programming still requires atomic operations, locks, or memory barriers.

| Term | Meaning |
|---|---|
| **CPU cache** | Small, fast memory storing copies of data/instructions close to a core |
| **Cache line** | Unit of data typically fetched, tracked, and kept coherent by caches |
| **Cache coherence** | Rules coordinating copies of the same memory location across caches |
| **Coherence protocol** | State/message protocol enabling caches to coordinate reads and writes |
| **Memory consistency / ordering** | Rules defining the order in which memory operations may be observed across cores |
| **Store buffer** | Buffer holding write operations before they are propagated/completed in subsequent memory layers |
| **Invalidation** | Marking a cache copy invalid so the next read must fetch fresh data |
| **False sharing** | Two cores modify logically distinct data located on the same cache line, causing unnecessary cache coordination |

**Cache coherence and memory consistency are related but distinct problems.** Coherence focuses on copies of the same location or cache line; consistency/ordering specifies the observation order across multiple operations on different locations.

## 2. From RAM to CPU Cache Layers

### 2.1. Why Are Caches Needed?

If every load instruction had to go all the way to RAM, the CPU would wait far too long relative to core execution speed. Caches keep data likely to be reused close to the CPU:

- **L1 cache:** usually small and very fast, typically split into instruction cache and data cache.
- **L2 cache:** usually larger than L1 with higher latency.
- **L3 / Last-Level Cache (LLC):** usually larger and may be shared across multiple cores, depending on CPU design.
- **RAM:** much larger capacity, but higher latency than cache.

~~~mermaid
flowchart TD
    C["CPU core"] --> L1["L1 cache"]
    L1 --> L2["L2 cache"]
    L2 --> L3["L3 / LLC"]
    L3 --> R["Main memory (RAM)"]
~~~

This diagram is a conceptual model. Some CPUs use different cache topologies where L2 or L3 is shared across core clusters, and actual access paths involve interconnects, memory controllers, NUMA nodes, and prefetchers.

### 2.2. The Cache Line Is the Key Coordination Unit

A CPU cache normally does not fetch only the individual requested byte. It loads a contiguous block called a **cache line**. A common size on many modern CPUs is 64 bytes, though actual size depends on architecture.

For example, if a program reads one byte at address `0x1008`, the cache can load the entire cache line containing that address. Neighboring bytes are also immediately available for fast access if the program uses them.

~~~text
A 64-byte cache line (illustrative):
+---------------------------------------------------------------+
| byte 0 | byte 1 | byte 2 | ... | byte 62 | byte 63            |
+---------------------------------------------------------------+
^
Cache line start address
~~~

Coherence is typically managed at cache-line granularity. Consequently, two separate variables residing on the same line can still affect each other when cores write to them.

### 2.3. Private and Shared Caches

A multi-core system may have private caches per core and a shared cache level:

~~~mermaid
flowchart TD
    subgraph C0["Core 0"]
        A0["L1 / L2 cache"]
    end
    subgraph C1["Core 1"]
        A1["L1 / L2 cache"]
    end
    subgraph C2["Core 2"]
        A2["L1 / L2 cache"]
    end
    A0 --> LLC["Shared LLC (if present)"]
    A1 --> LLC
    A2 --> LLC
    LLC --> RAM["Memory controller / RAM"]
~~~

If Core 0 and Core 1 both read a variable, both can keep copies in their private caches. If Core 0 writes that variable, the system must coordinate so Core 1 does not keep reading the stale copy as if it were still valid.

## 3. What Problem Does Cache Coherence Solve?

### 3.1. Two Cores Holding a Copy

Suppose variable `counter` holds 10 in RAM. Core 0 reads it into its private cache; Core 1 also reads the same address into its own cache:

~~~text
RAM:       counter = 10
Core 0:    cache copy counter = 10
Core 1:    cache copy counter = 10
~~~

Core 0 then writes `counter = 11`. If Core 1 keeps reading its copy 10 without coordination, it would observe an old value even though the system has accepted the new write.

Cache coherence uses protocols to coordinate ownership and state of cache lines. A common approach is that when a core wants to write, other copies are invalidated or must yield ownership per the protocol. The writing core acquires appropriate ownership; other cores must obtain a valid copy before reading again.

### 3.2. Coherence Does Not Necessarily Update All Caches Simultaneously

A common misconception is that when Core 0 writes, hardware immediately writes the new value into every cache and RAM. In practice, the protocol may **invalidate** copies in other cores. When another core reads again, it requests the new data from the cache holding ownership, a shared cache, or the appropriate memory tier.

What must be guaranteed is that cores do not continue using copies marked invalid as valid cached data. How data transfers and when writes reach RAM depend on the protocol, write-back/write-through policy, and architecture.

### 3.3. Coherence Typically Operates Per Cache Line

The protocol does not necessarily track individual language-level variables. If two variables `x` and `y` sit on the same cache line, writing `x` can invalidate the line copy in another core even if that core only uses `y`.

This causes hardware to coordinate more than program logic requires, a phenomenon tied to false sharing discussed later.

## 4. Coherence Protocols: The Cache-Line State Idea

A common implementation attaches a state to each cache line. The state indicates whether the line is clean or modified, shareable, or held exclusively for writing by one cache.

### 4.1. MESI: Modified, Exclusive, Shared, Invalid

**MESI** is a classic coherence protocol. Its four basic states are:

| State | General Meaning |
|---|---|
| **M – Modified** | The cache holds a modified copy; this copy may differ from lower memory tiers, and the cache is responsible for writing back the new data when needed |
| **E – Exclusive** | The cache holds a clean, exclusive copy; no other cache holds a shared copy per protocol state |
| **S – Shared** | Multiple caches may hold clean copies of the same line |
| **I – Invalid** | The copy in the cache is invalid and must not be used to satisfy accesses as current data |

This is a high-level explanation. Modern CPUs may use variants such as MESIF, MOESI, or proprietary protocols, along with transient states and transitions more complex than the four basic states.

### 4.2. Reading a Cache Line

If a core does not have the line in cache, it requests the line from the cache/memory hierarchy. If no core holds exclusive write permission, the line may enter the Shared or Exclusive state depending on whether copies exist elsewhere.

### 4.3. Writing a Cache Line

To write, a core needs appropriate permission. If the line is Shared, the core can send an upgrade request, invalidating copies in other cores. Once write permission is acquired, the core performs the store and the line can transition to Modified.

~~~mermaid
stateDiagram-v2
    [*] --> I
    I --> E: Read miss, no other copies
    I --> S: Read miss, other copies exist
    E --> M: Write
    E --> S: Another core reads
    S --> I: Another core takes write ownership
    S --> M: Upgrade permission, invalidate other copies
    M --> S: Downgrade / share per protocol
    M --> I: Copy evicted or ownership yielded
~~~

This diagram illustrates selected state transitions, not the complete transition table of every MESI protocol. Actual operations involve requests, responses, acknowledgments, and transient states.

### 4.4. Invalidation vs. Update

Two general coordination approaches:

- **Invalidate-based protocol:** when a core wants to write, other copies are marked invalid. When needing to read again, those cores fetch the new data.
- **Update-based protocol:** some protocols can broadcast the new value to sharing caches instead of only invalidating.

Invalidate-based designs suit many workloads because a core can write repeatedly in succession without sending new values to every reader after each store. However, subsequent readers must re-fetch the line if needed.

## 5. Snooping and Directory-Based Coherence

### 5.1. Snooping Protocol

In a **snooping** system, caches monitor transactions on a shared bus or interconnect. When one core broadcasts a read or write-ownership request, other caches observe the transaction and update their line states per the protocol.

The advantage is a relatively direct model when core counts and interconnect topology fit. The limitation is that broadcast/monitoring traffic can become expensive as the system scales.

### 5.2. Directory-Based Protocol

In multi-core or multi-socket systems, a **directory** may track which caches currently hold a line or current ownership. When a core wants to write, the directory sends invalidation requests only to the relevant caches instead of broadcasting system-wide.

~~~mermaid
flowchart TD
    C0["Core 0 cache"] --> D["Coherence directory"]
    C1["Core 1 cache"] --> D
    C2["Core 2 cache"] --> D
    C3["Core 3 cache"] --> D
    D --> M["Memory / shared fabric"]
    C0 -. "request write" .-> D
    D -. "invalidate sharers" .-> C1
    D -. "invalidate sharers" .-> C2
~~~

Directories reduce broadcast traffic in certain topologies, but require storing and managing metadata as well as inter-node communication overhead.

### 5.3. Coherence Traffic

When multiple cores repeatedly read/write the same cache line, the system can generate substantial transactions:

- Requests for write ownership.
- Invalidations sent to sharing caches.
- Acknowledgments confirming permissions were revoked.
- Data transfers between caches or nodes.
- Writebacks when a Modified line is evicted or transfers ownership.

A program can use very little RAM yet still run slowly due to coherence traffic and contention over cache-line ownership.

## 6. Write-Through and Write-Back Are Write Policies, Not Coherence Protocols

Two concepts often confused:

- **Write-through:** when writing to cache, data is forwarded to lower cache/memory tiers according to policy.
- **Write-back:** the cache keeps modified lines in a dirty/Modified state and writes data down to lower tiers only when necessary, such as on eviction or ownership transfer.

These are cache write policies. **Cache coherence** is the mechanism ensuring cached copies do not conflict under protocol rules. The two aspects cooperate, but they are not the same concept.

In many modern CPUs, data caches commonly use write-back, though details depend on cache level and architecture. Completing a store from a CPU instruction perspective does not necessarily mean data has immediately been written to RAM.

## 7. Store Buffers and When Writes Become Observable

### 7.1. Why Do CPUs Use Store Buffers?

When a core executes a store, it might not immediately obtain write ownership or complete all cache transactions. A **store buffer** lets the core record the store and continue partial work while the data propagates toward the cache/coherence subsystem.

Store buffers reduce core stall time, yet create a window where a write has executed locally along the core's path without necessarily being observable by other cores in the same order.

### 7.2. Store-to-Load Forwarding

If the same core writes an address and reads that address again before the store buffer drains, the CPU can forward the value from the store buffer to the load instead of waiting for data to traverse the cache tiers. This mechanism is called **store-to-load forwarding**.

It speeds up execution, while also showing that the order a core observes for itself does not necessarily match how other cores observe operations at the same instant.

### 7.3. Coherence Does Not Mean Every Store Is Published Immediately

Coherence ensures copies of a single location are coordinated in a consistent order. It does not necessarily require every store to become immediately visible to all cores the moment the store instruction issues. Store buffers, the cache hierarchy, and memory ordering together determine when an operation is published and in what order other operations may observe it.

## 8. How Does Cache Coherence Differ from Memory Consistency?

### 8.1. Coherence: Ordering for a Single Location

Cache coherence generally ensures cores have a consistent way to observe writes to the same cache line/memory location. For example, if two cores write the same variable in an order accepted by the protocol, subsequent reads cannot arbitrarily observe a value sequence that contradicts that coherence order.

### 8.2. Consistency / Ordering: Ordering Across Multiple Locations

A memory consistency model answers a broader question: if one thread writes `data` and then writes `ready`, and another thread reads `ready` and then reads `data`, is the second thread guaranteed to see the new data?

~~~text
Thread A:
    data = 42
    ready = 1

Thread B:
    if ready == 1:
        print(data)
~~~

If the operations are ordinary accesses without appropriate synchronization, the CPU/compiler/runtime may allow observed orders that differ from source intuition, depending on the memory model. Thread B might observe `ready == 1` without a contract guarantee that it observes `data == 42`.

Per-location cache coherence does not automatically create a **happens-before** relationship between `ready` and `data`. You need atomic operations with proper ordering, locks, or other synchronization primitives.

### 8.3. Example: Two Variables and Observation Order

~~~mermaid
sequenceDiagram
    participant A as Core / Thread A
    participant B as Core / Thread B
    A->>A: Store data = 42
    A->>A: Store ready = 1
    B->>B: Load ready
    B->>B: Load data
    Note over A,B: Synchronization is needed to guarantee publication and observation order
~~~

The diagram shows source-code order; it does not assert every memory model observes strictly that order without synchronization.

### 8.4. Brief Comparison

| Question | Cache Coherence | Memory Consistency |
|---|---|---|
| Focus | Copies of the same location / cache line | Observation order of multiple memory operations |
| Scope | Usually per cache line / address | Relationships among loads/stores/atomics across multiple locations |
| Mechanism | MESI and equivalent coherence protocols | ISA rules, compiler/runtime memory model, atomics, and barriers |
| Guarantees | No stale cached copies used in violation of protocol | Specifies observable orders and synchronization relationships |
| Does not guarantee | Does not automatically make multithreaded programs correct | Does not protect data if the program contains races outside the contract |

## 9. Memory Ordering: Relaxed, Acquire, Release, and Sequential Consistency

Languages, runtimes, and ISAs may offer multiple ordering levels for atomic operations. The following names appear frequently in modern memory models:

### 9.1. Relaxed Ordering

A **relaxed atomic** guarantees that the operation on the atomic object itself is atomic per the contract, without imposing strong synchronization ordering on other memory operations. It fits counters or statistics where only atomic updates are needed and the variable is not used to publish related data.

### 9.2. Release and Acquire

A **release store** can publish operations preceding it; an **acquire load** reading the published value under a corresponding synchronization relationship can ensure operations after the load observe the published data.

Pseudocode example:

~~~text
Thread A:
    data = 42
    atomic_store_release(ready, 1)

Thread B:
    if atomic_load_acquire(ready) == 1:
        use(data)   // sees data published per the contract
~~~

This is conceptual pseudocode. The synchronization condition must actually be established—for example, the acquire reading the value published by the release store or through a valid release sequence. Exact syntax depends on the API/language.

### 9.3. Sequential Consistency

**Sequentially consistent (SC) atomic operations** provide a single global order for SC operations per the memory model's rules, while still respecting relevant dependencies and synchronization relationships. This model is easier to reason about, though it may restrict certain optimizations or add overhead on some architectures.

Do not use SC for every operation out of habit if the workload demands high performance; nor should you downgrade ordering to relaxed when correctness requires publishing data. Choose ordering based on the synchronization contract, not assumptions about caches.

## 10. What Does a Memory Barrier / Fence Do?

A **memory barrier (memory fence)** is a mechanism placing ordering constraints on memory operations. It can prevent certain loads/stores from crossing the fence boundary according to the memory model and architecture.

Fences are often described by direction:

- **Load barrier:** constrains load ordering.
- **Store barrier:** constrains store ordering.
- **Full fence:** constrains both loads and stores per platform rules.

Exact names and effects depend on the ISA/API. Some acquire/release atomics already imply the needed fence constraints; an explicit fence is not always required.

### 10.1. A Fence Is Not a "Clear All Caches" Instruction

Another misconception is thinking a memory fence forces the CPU to write all cache lines to RAM and flush caches. A fence's primary goal is **ordering and observability of memory operations**, not clearing caches. Cache coherence continues operating independently to coordinate copies.

Cache clean/flush/invalidate instructions serve different purposes and are typically needed for persistence, DMA, or non-coherent memory regions per platform; they should not replace atomics/locks in ordinary multithreaded code.

## 11. False Sharing: Different Variables Contending for the Same Cache Line

### 11.1. Example

Suppose each thread updates its own counter:

~~~text
struct Counters:
    counter_A
    counter_B
~~~

Logically, Thread A only writes `counter_A` and Thread B only writes `counter_B`. If both fields sit on the same cache line, every time one core acquires write permission for the line, the copy in the other core may be invalidated. The two threads continually bounce ownership of the line even though they never write the same variable.

This is **false sharing**.

### 11.2. Ways to Reduce False Sharing

- Place independently updated data on separate cache lines when contention is evidenced.
- Use cache-line padding or alignment on suitable targets.
- Accumulate data per thread/worker and merge later.
- Reduce update frequency to shared counters via batching or local counters.
- Measure cache misses/coherence traffic and throughput before and after changes.

Padding increases memory footprint and can worsen cache locality elsewhere. Cache-line size also depends on the platform; do not assume 64 bytes holds on every CPU.

### 11.3. False Sharing Is Not a Data Race

Two threads can write two independent variables with no data race under the memory model, yet still suffer hardware false-sharing overhead. Conversely, two threads writing the same variable without synchronization is a data race even if that variable sits on its own dedicated cache line isolated from other data.

## 12. NUMA and Cross-Node Data Access Costs

In multi-socket or multi-memory-node systems, **NUMA (Non-Uniform Memory Access)** means RAM access latency and bandwidth depend on which CPU node runs the code and which node holds the physical page.

A thread running on node A can access local memory faster than memory attached to node B. If data is allocated on node B while the thread repeatedly runs on node A, access cost can rise. Cache coherence across sockets also requires communication over interconnects.

Systems may use:

- First-touch placement: pages are placed on the node of the CPU that touches them first, depending on the OS.
- Thread/process affinity: keeping work near data nodes when appropriate.
- NUMA-aware allocation: choosing the allocation node.
- Data partitioning: splitting data so each worker primarily accesses local regions.

NUMA locality and cache coherence are related but distinct aspects. Coherence coordinates cached copies; NUMA determines memory placement and access cost across nodes.

## 13. CPU Cache Coherence with DMA and I/O Devices

Not every device accessing RAM automatically participates in the CPU's coherence protocol. Devices may read/write memory via **DMA (Direct Memory Access)**. On coherent-DMA systems, hardware coordinates caches with devices via platform mechanisms. On non-coherent DMA systems, drivers may have to clean or invalidate caches through OS APIs before and after DMA operations.

A general workflow for non-coherent DMA:

1. The CPU prepares the buffer and required data.
2. The driver performs appropriate cache synchronization before the device reads/writes.
3. The driver hands the address/descriptor to the device.
4. The DMA device accesses the buffer.
5. Once the device finishes, the driver performs necessary synchronization/invalidation before the CPU reads new data.

Exact order depends on DMA direction, architecture, OS, and driver API. **Do not arbitrarily invoke flush/invalidate instructions in ordinary applications**; use the platform-provided DMA synchronization APIs to avoid losing data or reading stale copies.

## 14. Coherence Does Not Replace Software Synchronization

### 14.1. Data Races Can Still Occur

Cache coherence ensures cached copies coordinate per the protocol, yet if two threads write the same ordinary variable without synchronization, the program still has a data race under the environment's memory model. Coherence does not turn `counter = counter + 1` into an atomic operation.

An increment typically consists of:

1. Load the current value.
2. Add 1.
3. Store the result.

Two cores can read the same value and write back identical results, losing an increment. An atomic fetch-add or suitable lock is needed.

### 14.2. Locks Both Protect Data and Establish Ordering

A mutex/lock does more than prevent two threads from entering a critical section simultaneously; unlock/lock under the synchronization contract also creates visibility/ordering relationships so a subsequent thread sees data published by a prior thread.

~~~text
Thread A:
    lock(m)
    shared_data = new_value
    unlock(m)

Thread B:
    lock(m)
    read(shared_data)
    unlock(m)
~~~

When two threads use the same mutex properly, lock/unlock forms a synchronization boundary. Hardware may use atomic instructions, fences, or cache-coherence transactions to implement it. Applications do not need to manually flush cache lines to make mutex-shared data visible.

### 14.3. Volatile Does Not Replace Atomics or Locks

Some languages/ABIs have a `volatile` keyword or attribute. It generally relates to forcing the compiler to perform observable accesses per environment rules, such as for memory-mapped I/O or variables modified outside compiler optimization flow. **Volatile does not inherently guarantee atomic operations, does not automatically create happens-before, and does not replace synchronization** in multithreaded programs.

The exact meaning of `volatile` varies across languages and environments. When inter-thread communication is required, use atomics/locks/fences per the platform memory model.

## 15. End-to-End Example: Publishing an Object to Another Thread

Suppose Thread A initializes an object and signals Thread B that the object is ready:

~~~text
Thread A:
    object.field1 = 10
    object.field2 = 20
    ready.store(1, release)

Thread B:
    if ready.load(acquire) == 1:
        use(object.field1, object.field2)
~~~

Points to guarantee:

- The object must be initialized before publication.
- `ready` must be atomic or an equivalent synchronization mechanism.
- Release/acquire must establish the synchronization relationship per the memory model.
- The object's lifetime must be preserved while Thread B uses it.
- If the object continues to be modified, additional synchronization rules are needed for subsequent writes/reads.

Cache coherence helps cores coordinate copies of the cache lines holding `ready` and the object fields. Memory ordering guarantees initialization writes are published and observed per the synchronization relationship. Ownership/lifetime ensures the object is not reclaimed while Thread B uses it. These are three distinct responsibilities, all equally necessary.

## 16. Measuring and Diagnosing Cache/Coherence Issues

A program can be slow despite high CPU utilization and few page faults. Causes can include cache misses, coherence traffic, false sharing, or remote NUMA accesses.

| Symptom | Possible Cause | Investigation Direction |
|---|---|---|
| Throughput drops as threads increase | False sharing, lock contention, coherence traffic | Profile cache/coherence events, lock waits, and scaling |
| One shared counter slows many workers | Multiple cores contending for write ownership of the same cache line | Use local counters or batching |
| Workload slows across multiple sockets | Remote NUMA memory or interconnect traffic | Check CPU affinity and memory placement |
| Latency increases when writing shared data | Cache-line ownership bouncing back and forth | Review write frequency and field layout |
| Unstable multithreaded results | Data race or missing memory ordering | Audit atomics/locks/fences and memory model |
| Slow despite seemingly high cache hit rate | Coherence/serialization or lock contention | Measure cache-to-cache transfers and stalled cycles if available |

### 16.1. Hardware and OS Tools

Depending on the platform, you can use:

- CPU performance counters to observe cache misses, stalled cycles, and certain coherence events.
- Profilers like `perf` on Linux when the CPU and kernel expose relevant events.
- NUMA and memory-locality analysis tools.
- Lock-contention and thread-scheduling profilers.
- CPU vendor performance monitoring tools.

Event names, counting capabilities, and meanings differ across CPU generations. Do not directly compare identically named events across different architectures without reading the corresponding documentation.

### 16.2. Measuring Before and After Optimization

1. Use a representative workload, keeping data and worker counts constant.
2. Record throughput, p95/p99 latency, and CPU utilization.
3. Collect cache miss/coherence/NUMA metrics if available.
4. Change one factor such as padding, data partitioning, or batching.
5. Re-run multiple times and compare both performance and memory footprint.

Never add padding or change memory ordering based purely on guesswork. Coherence optimizations require evidence from the workload and target architecture.

## 17. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "Every core reads directly from RAM on every load." | CPUs normally fetch data from caches when a valid copy exists. |
| "When one core writes, all caches update immediately." | Many protocols invalidate other copies; reading cores fetch valid data afterward. |
| "Cache coherence guarantees ordering across all variables." | Coherence focuses on a single location/cache line; ordering across multiple locations belongs to the memory consistency model. |
| "The TLB and data cache are the same." | The TLB caches address translations; data caches hold data. |
| "Write-back means no coherence." | Write policy and coherence protocol are separate aspects. |
| "A completed store means RAM already has the new value." | The store may still sit in a store buffer or cache without having been written back to RAM. |
| "A memory fence clears caches." | Fences primarily impose ordering constraints; cache clean/invalidate are different operations. |
| "Two different variables cannot cause cache contention." | If they share a cache line, they can cause false sharing. |
| "False sharing is a data race." | False sharing is a coherence cost; a data race is a concurrent access issue under the memory model. |
| "Atomics only need coherence." | Atomic operations also need ordering and synchronization rules under the memory model. |
| "Volatile makes a variable thread-safe." | Volatile does not inherently establish atomicity or happens-before. |
| "Every CPU implements exact four-state MESI." | MESI is a classic model; CPUs may use variants or proprietary protocols. |
| "DMA is always coherent with CPU caches." | Some systems require drivers to synchronize caches via platform APIs. |

## 18. Putting the Mechanisms Together

~~~mermaid
flowchart TD
    A["Thread on Core 0 reads/writes data"] --> B["Core 0 L1/L2 cache"]
    C["Thread on Core 1 reads/writes data"] --> D["Core 1 L1/L2 cache"]
    B <--> E["Coherence protocol / interconnect"]
    D <--> E
    E <--> F["Shared cache / memory hierarchy"]
    F <--> G["RAM"]
    H["Atomic / lock / memory fence"] --> I["Memory ordering contract"]
    I --> A
    I --> C
~~~

The layers address different parts of the problem:

- **Cache hierarchy** reduces data access latency.
- **Coherence protocol** coordinates cached copies of the same data region.
- **Memory consistency model** specifies observable operation orders.
- **Atomics/locks/fences** enable software to establish synchronization per contract.
- **Ownership/lifetime** ensures the data region still exists when threads access it.

Cache coherence is an essential hardware foundation for sharing data across cores, but it is not a complete synchronization mechanism for applications. When designing multithreaded software, determine **which data is shared, which cache lines are written by multiple cores, which operations require atomicity, which ordering relationships must hold, and how object lifetimes are protected**. Clearly separating these layers helps prevent data races, reduce false sharing, and understand the performance of software runtimes in general, independent of programming language.
