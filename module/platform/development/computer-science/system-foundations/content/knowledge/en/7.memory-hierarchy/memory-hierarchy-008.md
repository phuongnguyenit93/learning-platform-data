# Cache Coherence Across Cores and the Role of Coherence Protocols

In a multicore processor, each core typically has private caches holding cache lines it has recently used. If two cores read the same variable, each core may hold a copy in its cache. However, when one core writes that variable, the remaining copies must be updated or invalidated; otherwise, another core could continue reading the stale value. The mechanism coordinating these copies is called **cache coherence**.

Protocols such as **MESI** and **MOESI** track the state of each cache line to ensure multiple cores do not simultaneously use conflicting writable copies. They coordinate read permissions, write permissions, data transfers between caches and memory, and reduce RAM accesses. Coherence protocols are a vital part of enabling multicore systems to achieve high performance while maintaining predictable memory behavior.

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, this lesson connects the memory hierarchy with multicore CPUs, buses/interconnects, caches, thread synchronization, and program performance. We will explore cache lines, coherence invariants, MESI/MOESI, snooping and directory schemes, coherence versus memory consistency, the role of atomics/fences, false sharing, and diagnosing cache contention in applications.

## 1. Why Do Multiple Cores Need Cache Coherence?

RAM has higher latency than on-chip caches. To reduce wait times, each core typically has near-core caches such as L1 and possibly private L2; cores may share L3/LLC. A line of data from RAM can be copied into multiple caches simultaneously.

Suppose variable `x` initially equals 10:

1. Core 0 reads `x` and brings the cache line containing `x` into its private cache.
2. Core 1 also reads `x` and holds a copy.
3. Core 0 writes `x = 20`.
4. If Core 1 keeps reading its old copy without a coordination mechanism, it could observe 10 even though Core 0 wrote 20.

A coherent system must guarantee that cores have a consistent view of operations on the same memory location. When a core wants to write, it must acquire ownership of the cache line and invalidate conflicting copies in other cores, or use an update protocol to update those copies.

Cache coherence does not mean every cache holds identical data at every instant. Caches can hold valid copies in different states; the protocol defines when a copy may be read, when data must be transferred, and when a copy must be invalidated.

## 2. The Unit of Coherence Is Typically the Cache Line

CPUs generally do not coordinate coherence per individual byte or per C/C++ variable. The common unit of transfer and tracking is the **cache line**, often 64 bytes on many modern processors, though not on every architecture.

For example, two independent variables residing in the same cache line:

~~~text
64-byte cache line (example on some CPUs)
+----------------------+----------------------+
| counter_A            | counter_B            |
+----------------------+----------------------+
       Core 0                  Core 1
~~~

If Core 0 frequently writes `counter_A` and Core 1 frequently writes `counter_B`, both cores can still contend for ownership of the same cache line. This is the basis of **false sharing**: threads do not access the same variable, yet generate coherence traffic because the data shares a cache line.

Cache line size, alignment, and cache partitioning depend on architecture. When optimizing, check hardware specifications rather than assuming every system uses 64 bytes.

## 3. Two Core Coherence Invariants

Coherence protocols are commonly described in terms of invariants. Exact phrasing varies across protocols, but two key ideas are:

### Single-writer, multiple-reader (SWMR)

For a given cache line at any point in time:

- Either multiple caches hold read-only copies (shared),
- Or a single cache holds exclusive permission to write (exclusive/modified).
- Two independent caches must never simultaneously hold write permission for the same line.

SWMR prevents two cores from writing to separate copies without a unifying mechanism.

### Data-value invariant

When a core reads a location, the value supplied must conform to the write order established by the coherence protocol for that location. Cores must observe writes to the same location in a consistent order, even though when a core sees changes to other locations may depend on the memory consistency model.

Simply put: coherence ensures copies of the same cache line do not spontaneously produce conflicting write histories.

## 4. Coherence Differs from Memory Consistency

These two concepts are often confused:

| Concept | Question Answered | Scope |
|---|---|---|
| Cache coherence | How do cores coordinate copies and write order for the same location/cache line? | Consistency of a single location or line |
| Memory consistency model | In what orders can a thread observe reads/writes across multiple locations? | Observed ordering across multiple memory operations |

A CPU can maintain coherence for every individual cache line while still allowing a core to observe operations on two different addresses in an order different from source code order. The memory models of the architecture and programming language define which orderings are permitted.

Therefore, MESI alone does not guarantee that a multithreaded program behaves as sequentially consistent. Programmers still need atomics, mutexes, and appropriate memory orderings.

## 5. Read Sharing and Write Sharing

Two access patterns have very different effects on coherence:

- **Read sharing:** multiple cores read the same cache line. Shared copies can coexist; after the initial fetch, many reads can be served from local caches.
- **Write sharing:** multiple cores write to the same cache line. Each transfer of write permission may require invalidating other cores' copies and transferring ownership.

Read sharing generally scales much better than write sharing. A read-only configuration variable can be used efficiently by many cores. A shared counter incremented continuously by many cores can cause cache-line ping-pong between cores.

## 6. Write-Invalidate and Write-Update

A coherence protocol must handle writes by one core to a line held by other cores.

### Write-invalidate

The writing core requests line ownership and sends invalidation messages to other copies. Those copies transition to the Invalid state. Afterward, the owning core can perform multiple writes to the line without sending invalidations for each subsequent write.

Advantages:

- Suits bursts of consecutive writes by a single core.
- Reduces the amount of update data that must be broadcast.
- Lets a core retain write permission until another core requests the line.

Disadvantages:

- Other cores reading the line again will miss and must fetch the new data.
- Alternating writers can cause continuous invalidations and ownership transfers.

### Write-update

When a core writes, the protocol broadcasts the new value to caches holding copies so they update in place. Other cores can keep reading without suffering invalidation misses.

The advantage is potentially fewer misses when multiple cores read after each update. The disadvantage is that every write can generate update traffic, even when other cores do not yet need the new value.

Real protocols typically favor write-invalidate for general-purpose multicore caches, because write-update can generate heavy traffic under frequent writes. Certain specialized systems or data structures may use other policies.

## 7. MESI: Four Cache Line States

**MESI** is a classic coherence protocol named after its four states:

| State | Full Name | Meaning |
|---|---|---|
| M | Modified | Cache line has been modified in this cache; memory copy may be stale; this cache holds write permission |
| E | Exclusive | Only this cache holds the line and it is clean, matching lower memory |
| S | Shared | Multiple caches may hold clean copies; line is unmodified relative to lower tier |
| I | Invalid | Copy in this cache is invalid and must not be used to satisfy loads |

These states describe the permissions and validity of a single line, not the state of the whole cache or an entire process.

### M: Modified

Only one cache copy holds write permission under the protocol. Data has changed relative to the lower tier; when another core needs the data or the line is evicted, the owner must supply or write back the data per the protocol.

### E: Exclusive

The line is clean and only this cache holds a valid copy. Because no other cache shares the line, the core can transition from E to M on a write without requesting invalidations from other cores.

### S: Shared

Multiple caches may hold clean copies. A core wishing to write must acquire exclusive ownership and invalidate other copies.

### I: Invalid

The cache has no valid copy of the line. A load or store must fetch the line from another cache level, memory, or the current owner.

## 8. Common MESI State Transitions

The table below outlines general behavior in a simple snooping protocol. Specific bus message names and transient states vary by microarchitecture.

| Current State | Event | Typical Action / State Transition |
|---|---|---|
| I | Local read miss, no other cache holds line | Fetch line and may enter E |
| I | Local read miss, another cache holds copy | Fetch line and enter S |
| I | Local write miss | Request write permission / read-for-ownership, invalidate other copies, enter M |
| S | Local read | Stay S |
| S | Local write | Send upgrade/invalidate request, wait for write permission, enter M |
| E | Local read | Stay E |
| E | Local write | Transition E to M, typically without invalidating other caches |
| M | Local read/write | Stay M |
| E | Another cache reads line | May transition E to S and share data |
| M | Another cache reads line | Owner supplies/writes data per protocol; may transition M to S |
| S/E/M | Another cache requests write permission | Copy is invalidated; transition to I |

Some protocols include transient states such as IS, IM, SM, or pending states to represent requests awaiting responses. The table omits transient states to focus on the four stable states.

## 9. Example: Two Cores Read, Then One Core Writes

Suppose line X is initially in memory and held by no cache:

1. Core 0 reads X. The line is loaded into Core 0's cache in state E if there are no other sharers.
2. Core 1 reads X. Core 0 observes the read request from Core 1; the line becomes shared and both caches can enter S.
3. Core 0 wants to write X. It requests exclusive ownership and sends an invalidation.
4. Core 1 transitions its copy of X to I.
5. Once Core 0 holds write permission, it transitions the line to M and performs the store.
6. If Core 1 reads X afterward, it must fetch the new data from Core 0 or an updated storage tier per the protocol.

~~~mermaid
sequenceDiagram
    participant C0 as Core 0 cache
    participant I as Coherence interconnect
    participant C1 as Core 1 cache
    C0->>I: Read X
    I-->>C0: Data X, state E
    C1->>I: Read X
    I->>C0: Snoop read X
    C0-->>I: Supply/indicate shared
    I-->>C1: Data X, state S
    Note over C0,C1: Both copies in Shared state
    C0->>I: Upgrade / invalidate X
    I->>C1: Invalidate X
    C1-->>I: Invalidate acknowledgement
    I-->>C0: Ownership granted
    Note over C0: Core 0 writes X in Modified state
~~~

Specific messages may be called BusRd, BusRdX, BusUpgr, RFO, or internal names. They represent read, write-ownership, and invalidation requests; not all CPUs expose the same signal names.

## 10. Read-for-Ownership and Exclusive Write Permission

When a core wants to write to a line absent from its cache or currently in the Shared state, it typically needs an equivalent of a **Read For Ownership (RFO)** or upgrade request.

RFO serves two goals:

1. Obtain the line contents to perform the write operation.
2. Ensure other copies no longer retain valid read permission under a write-invalidate protocol.

Once owning the line in the appropriate state, the core can perform multiple local stores without re-requesting permission for each store. When another core wants to read or write, coherence coordinates transferring data/ownership.

A store miss requiring an RFO can take much longer than a store to a line already in M. This is why write-sharing across multiple cores can reduce throughput even when the data is just a small variable.

## 11. MOESI: Adding the Owned State

**MOESI** extends MESI with the O (Owned) state. O allows one cache to hold a dirty copy responsible for supplying data to other caches while multiple caches hold shared copies of the same line.

In a typical scenario:

- Core 0 holds a modified line; memory may still contain stale data.
- Core 1 requests to read the line.
- Instead of forcing Core 0 to write data back to memory immediately, the protocol lets Core 0 transition from M to O and supply the data to Core 1.
- Core 1 receives an S copy.
- Core 0 retains owner responsibility for the dirty version until data is written back or ownership transfers per the protocol.

The benefit is transferring data directly between caches without an immediate write-back to memory. This reduces memory traffic and leverages cache-to-cache transfers.

### Distinguishing O from S

S generally denotes a clean copy matching memory under the protocol model. O denotes a shared copy where one cache holds responsibility for data newer than memory. Hence, O is a dirty owner state.

## 12. MOESIF and the Forward State

Some protocols add an F (Forward) state to designate one cache in a Shared group as the preferred responder for subsequent read requests.

F helps prevent multiple caches from responding simultaneously to a single data request. The cache in state F can be designated as the supplier of the line, while other S caches hold read-only copies.

MESIF is typically described with Modified, Exclusive, Shared, Invalid, and Forward states. MOESIF adds Owned. These are platform-specific design variants; state names do not guarantee every CPU uses the same policy or physical datapath.

## 13. Snooping Protocols: Caches Monitor Coherence Messages

In **snooping-based coherence**, caches monitor messages on a bus or interconnect. When one core issues a request, other caches check their own lines and respond if they hold a relevant copy.

Examples:

- BusRd: a core requests to read a line.
- BusRdX/RFO: a core requests a line with exclusive write permission.
- BusUpgr: a core holding a shared line requests an upgrade to write.
- Invalidate: notifies other caches to drop their copies.
- Writeback/Flush: owner supplies or writes back modified data per protocol rules.

### Advantages and Limitations

Advantages:

- Conceptually straightforward mechanism.
- Caches can react quickly to broadcast requests.
- Fits systems with suitable core counts and interconnect topologies.

Limitations:

- Broadcast/snoop traffic can grow as core count increases.
- Every snooping cache may have to check requests even if it does not hold the line.
- Interconnects and snoop filters must be designed to avoid excessive traffic.

In modern CPUs, interconnects are usually more complex than a classic shared bus. Systems may use point-to-point fabrics, snoop filters, or multiple tiers to narrow snoop scope.

## 14. Directory-Based Coherence

In systems with many cores or multiple sockets, broadcasting every request to every cache may not scale well. **Directory-based coherence** uses a directory to track which caches hold a line and which cache holds ownership.

A directory may store:

- The line's coherence state.
- Current owner, if any.
- List or bit-vector of sharers.
- Information needed to send invalidations and collect acknowledgements.

When Core 0 wants to write a line shared by Core 1, Core 2, and Core 3:

1. Core 0 sends a request to the line's home node/directory.
2. The directory identifies the sharers.
3. The directory sends invalidations to Core 1, Core 2, and Core 3.
4. Those caches drop their copies and reply with acknowledgements.
5. Once conditions are met, the directory grants write permission to Core 0.

~~~mermaid
flowchart TD
    A["Core 0 requests write permission for line X"] --> B["Home node / directory checks X state"]
    B --> C["Find sharers: Core 1, 2, 3"]
    C --> D["Send invalidations to sharers"]
    D --> E["Caches transition X to Invalid"]
    E --> F["Receive acknowledgements"]
    F --> G["Grant write ownership to Core 0"]
~~~

### Advantages and Costs

A directory sends messages only to actual sharers rather than broadcasting to every cache. This can scale better at higher core counts.

In return, the directory must store metadata, handle concurrent requests, and can become a contention point or bottleneck. Routing through the home node also adds latency. Some systems distribute directories by physical address or combine snooping with directories.

## 15. Snooping vs. Directory: Comparison

| Criterion | Snooping | Directory |
|---|---|---|
| Tracking sharers | Caches observe broadcast requests | Directory stores sharer/owner metadata |
| Sending invalidations | Typically broadcast within snoop domain | Targeted delivery to sharers |
| Metadata overhead | Little or no central sharer list needed | Must store directory state |
| Scalability | Broadcasts can become costly at high core counts | Can scale better with suitable topology |
| Latency | Can be low in small systems | May add directory lookup and reply hop |
| Bottleneck | Interconnect/broadcast domain | Home node, directory, and metadata traffic |

Neither option is always faster. Design choice depends on core count, socket count, topology, workload, cache sizes, and implementation.

## 16. Cache-to-Cache Transfer and the Role of Memory

When a cache holds a line in a dirty state, memory may not yet hold the latest version. If another core requests the line, data can be transferred directly from the owning cache to the requesting cache across the interconnect.

This is often called **cache-to-cache transfer** or cache intervention. It avoids writing the line back to RAM and reading it back from RAM.

In protocols with an Owned state, the dirty owner can continue serving data to sharers. In other protocols, state transitions may require a write-back or ownership transfer depending on the case.

Thus, memory does not necessarily hold the newest copy of every cache line at every instant. The coherence protocol determines which cache holds the authoritative version and how other requests retrieve data.

## 17. Transient States and Concurrent Requests

Simple MESI tables show only stable states. Real hardware must handle many concurrent requests:

- One core is sending an RFO while another core also issues a read.
- Invalidations have been sent, yet acknowledgements have not arrived.
- A line is evicted while a request arrives.
- A dirty owner receives a request from another core while a write-back is in flight.
- Multiple requests arrive at the home node/directory simultaneously.

To manage these situations, protocols may use transient states, transaction IDs, queues, retries, or serialization at a coordination point. A cache line does not necessarily jump directly from I to M in one cycle; it can pass through states waiting for data or invalidation completion.

Transient state details differ across CPUs and are normally not directly controlled by programmers. However, they explain why a store miss or cache-line ping-pong incurs substantial latency.

## 18. Coherence and Atomic Operations

Atomic read-modify-write operations such as compare-and-swap, fetch-add, or exchange must execute atomically with respect to other cores. CPUs typically coordinate with coherence to acquire the required permission on the cache line and perform the operation without another core interleaving between the read and write parts.

C++ example:

~~~cpp
#include <atomic>

std::atomic<int> counter{0};

void increment() {
    counter.fetch_add(1, std::memory_order_relaxed);
}
~~~

An atomic guarantees that the increment is atomic under C++ semantics. Using `memory_order_relaxed` still requires atomicity and a modification order on the atomic object itself, while imposing no stronger ordering constraints on other memory operations.

If many cores repeatedly increment the same atomic counter, the cache line containing `counter` may have to transfer ownership across cores. The operation is synchronization-correct yet can still become a performance bottleneck.

## 19. A Memory Fence Is Not a Full Cache Flush

A memory fence/barrier constrains the observed ordering of memory operations under the architecture or language memory model. It does not mean writing every cache line back to RAM.

Distinguish:

- **Coherence operation:** manages permissions and copies of a cache line.
- **Memory ordering/fence:** constrains the order in which load/store operations may be observed.
- **Cache flush/persist operation:** special instructions that may write back or invalidate cache lines for purposes such as DMA or persistent memory, depending on the architecture.

Do not use a memory fence in place of a mutex/atomic when a program has a data race. Also do not assume `volatile` in C/C++ provides thread synchronization; `volatile` primarily affects how the compiler treats volatile accesses, not replacing atomics or locks.

## 20. False Sharing: Contention on the Same Cache Line Despite Different Variables

**False sharing** occurs when cores access independent variables that reside on the same cache line. Because the coherence protocol operates at line granularity, one core writing can invalidate the line used by another core, even though the two threads do not share the same logical variable.

Example:

~~~cpp
#include <atomic>
#include <thread>

struct CountersPacked {
    std::atomic<unsigned long long> a{0};
    std::atomic<unsigned long long> b{0};
};

// Illustrative example assuming a 64-byte cache line on a matching platform.
struct alignas(64) PaddedCounter {
    std::atomic<unsigned long long> value{0};
};

PaddedCounter separate[2];
~~~

In `CountersPacked`, `a` and `b` may share the same cache line. If two threads increment `a` and `b` continuously, the line can ping-pong between cores. `PaddedCounter` illustrates spacing counters by alignment; 64 bytes is only a common value and must be verified on the target platform.

### Ways to Reduce False Sharing

- Place independently written variables on separate cache lines using suitable alignment/padding.
- Use per-thread local counters and merge periodically.
- Partition data so each core mainly writes to its own region.
- Avoid placing hot flags and read-mostly data on the same line as a continuously written counter.
- Measure before and after optimization because padding increases memory footprint and can have other effects.

Padding is not always better. If fields are frequently read together and rarely written, placing them close together can better exploit spatial locality.

## 21. Cache-Line Ping-Pong and the Cost of Write Sharing

Suppose Core 0 and Core 1 alternate writing the same variable:

1. Core 0 owns the line in M.
2. Core 1 needs to write and sends an RFO/invalidation.
3. Core 0 loses ownership and the line moves to Core 1.
4. Core 0 writes again and must reclaim ownership from Core 1.
5. The cycle repeats.

Each ownership transfer can require interconnect messages, invalidation replies, and data transfers. If the two cores reside on different sockets, the cost can be even higher due to traversing the inter-socket link.

This is why a single small variable can bottleneck throughput in a multithreaded program. The cost comes not from the addition or assignment instruction, but from synchronizing cache-line ownership.

## 22. NUMA and Coherence Across Sockets

In NUMA (Non-Uniform Memory Access) systems, each socket has its own memory controller and local RAM region. A core accessing local RAM typically experiences different latency/bandwidth than accessing remote RAM.

Coherence must still coordinate cache copies across cores even when they sit on different sockets. Inter-socket coherence traffic can increase latency and consume link bandwidth.

Optimization principles:

- Place threads near the memory regions they frequently access.
- Partition data to reduce cross-socket writes.
- Avoid a single hot cache line contested for ownership by multiple sockets.
- Use first-touch placement and NUMA policies suited to the workload.
- Measure local/remote memory accesses and inter-socket traffic when optimizing.

NUMA placement and cache coherence are related yet distinct: NUMA concerns the access cost of memory regions, whereas coherence concerns consistency among cache copies.

## 23. Coherence with DMA and I/O Devices

Not all DMA devices automatically participate in the same coherence domain as the CPU. On **I/O-coherent** platforms, devices or interconnects can coordinate with CPU caches to maintain consistency. On non-coherent platforms, drivers may need to perform cache clean/invalidate operations or use appropriate DMA mapping APIs.

For example, the CPU writes a buffer in cache and a DMA device reads RAM. If dirty data has not been written out to where the device sees it, the device could read stale data. Conversely, if a DMA device writes to RAM while the CPU holds an old cache line, the CPU must invalidate or sync via the platform's API.

Drivers should not guess cache maintenance instructions manually. Use the OS and architecture DMA APIs, which handle mapping, alignment, ownership, and synchronization requirements.

## 24. Coherence Does Not Replace Program-Level Synchronization

Hardware can ensure a cache line does not have two conflicting writable copies, yet a program can still be wrong if threads access data without language-level synchronization.

For example, in C++:

~~~cpp
int shared_value = 0;

// Thread 1
shared_value = 1;

// Thread 2
int x = shared_value;
~~~

If both operations run concurrently without a `happens-before` relationship or proper atomics/locks, the program has a data race and undefined behavior in C++. Hardware coherence does not turn a data race into a valid program.

Use:

- Mutexes or read-write locks for protected state regions.
- Atomics for synchronization variables and operations requiring atomicity.
- Condition variables, semaphores, or suitable synchronization primitives for thread coordination.
- Language-defined memory orders/fences when building lock-free algorithms.

## 25. Measuring and Diagnosing Coherence Issues

A slow program is not necessarily suffering from cache coherence. The cause could be capacity misses, TLB misses, memory bandwidth, branch misprediction, lock contention, or scheduling. Use multiple forms of evidence.

### Warning Signs

- Throughput fails to scale even as threads are added.
- Performance drops sharply when threads run across multiple cores/sockets.
- An atomic counter or lock is accessed very frequently.
- Cache-to-cache transfers or HITM events spike.
- Two threads operate on independent variables that share a cache line.
- Latency rises when workers run across different sockets.

### Tools

- Linux `perf` can expose hardware performance counters; `perf c2c` on supported platforms helps locate cache lines with high sharing/coherence traffic.
- Intel VTune or equivalent tools can analyze memory accesses, false sharing, and contention.
- AMD uProf or vendor tools provide architecture-specific counters.
- Aggregate cache miss counters in `perf stat` are useful, yet insufficient by themselves to diagnose false sharing.

Event names, counter access, and precision depend on CPU, kernel, hypervisor, and tool versions. Check supported events on the target machine.

### Investigation Workflow

1. Measure a baseline with varying thread counts.
2. Identify thread/core/socket placement.
3. Inspect atomics, locks, and variables written by multiple threads.
4. Use profilers/counters to locate cache lines with anomalous traffic.
5. Inspect field alignment and offsets.
6. Test partitioning or padding in an experimental branch.
7. Re-measure throughput, latency, and memory footprint.
8. Run correctness and data-race tests to verify layout changes did not break synchronization.

## 26. Multithreaded Counter Design Example

A simple global counter:

~~~cpp
#include <atomic>
#include <cstdint>

std::atomic<std::uint64_t> total{0};

void record_event() {
    total.fetch_add(1, std::memory_order_relaxed);
}
~~~

This code is simple and correct for atomic counting, yet many threads updating the same line can cause contention. If the application only needs an approximate periodic total, per-worker counters merged as needed can be used. If an exact value is required at all times, a sharded design must explicitly define how reads sum and synchronize the counters.

Conceptual example:

~~~cpp
#include <cstdint>
#include <vector>

struct WorkerStats {
    std::uint64_t events = 0;
    // Platform cache-line alignment/padding can be added here.
};

std::vector<WorkerStats> stats;
~~~

Each worker updates its own element. This reduces write sharing if the elements actually reside on separate cache lines. If the vector packs elements tightly together, false sharing can still occur; use alignment/padding and measure on the target platform.

## 27. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Coherence means all caches are always identical | Caches can hold copies in different states; the protocol governs permissions and valid data |
| MESI guarantees sequential consistency | MESI handles coherence; the memory consistency model also governs ordering across multiple addresses |
| Cache lines are always 64 bytes | 64 bytes is common, but architecture-dependent |
| Two different variables cannot contend in cache | If on the same cache line, they can false-share |
| Atomics are always fast because they are lock-free | Atomics still require coherence and can contend for line ownership across cores |
| A memory fence flushes all caches to RAM | Fences constrain memory ordering; cache flush/persist is a separate operation |
| `volatile` replaces atomics | `volatile` does not provide thread synchronization in C/C++ |
| Directory is always faster than snooping | Each design has distinct metadata, broadcast, lookup, and topology costs |
| Memory always holds the newest version | A dirty cache line can hold a version newer than memory |
| Adding threads always increases throughput | Write sharing, false sharing, and interconnect contention can reduce performance |

## 28. MESI State Analysis Exercise

Suppose line X is initially absent from both Core 0's and Core 1's caches:

1. Core 0 reads X.
2. Core 1 reads X.
3. Core 0 writes X.
4. Core 1 reads X.
5. Core 1 writes X.

Predict the steady state of the line in both caches after each step, assuming a basic snooping MESI protocol and no third cache.

Hints:

- After step 1, Core 0 can be in E.
- After step 2, both can be in S.
- After step 3, Core 0 must acquire write permission; Core 1 transitions to I and Core 0 is in M.
- After step 4, Core 1 fetches the new data; the owner can supply the data and both caches transition to a shared state per the protocol.
- After step 5, Core 1 must acquire ownership and invalidate the remaining copy.

Exact response details and transient states vary by implementation; the goal is identifying when multiple readers exist and when only one writer is allowed.

## 29. False Sharing Exercise

A program has two threads:

- Thread A increments `counter_A` in a loop.
- Thread B increments `counter_B` in a loop.
- Both variables are consecutive fields in the same struct.

Answer:

1. Why can the two threads cause cache-line ping-pong even though they do not access the same variable?
2. What changes if each counter is placed on its own cache line?
3. What cost can padding increase?
4. How do you verify false sharing with a profiler rather than guessing?
5. If counters are replaced by thread-local variables merged at the end, how do total-read semantics change?

An optimization is only acceptable when it improves representative measurements while preserving synchronization requirements and application correctness.

## 30. Coherence Design and Optimization Checklist

- [ ] Have cache line size and topology of the target CPU been identified?
- [ ] Which data is shared read-only across cores, and which is written by multiple cores?
- [ ] Are any hot variables or atomic counters updated by multiple cores?
- [ ] Do independent fields accidentally share the same cache line?
- [ ] Can data be partitioned per thread, core, or socket?
- [ ] Can local updates be batched?
- [ ] Do atomics/mutexes and memory orders match program semantics?
- [ ] Is a memory fence being confused with a cache flush?
- [ ] Do DMA buffers use OS synchronization APIs?
- [ ] Have cache-to-cache traffic, HITM, or false sharing been measured with appropriate tools?
- [ ] Have NUMA placement and inter-socket traffic been checked?
- [ ] After padding/sharding, have throughput, latency, and memory footprint been re-measured?
- [ ] Have data-race tests and correctness tests been run?

## 31. Connection to the Memory Hierarchy and Multicore Programming

Cache coherence allows multiple cores to use private caches while still coordinating copies of the same cache line. MESI distinguishes modified, exclusive, shared, and invalid lines; MOESI adds a dirty owner state to share data without immediately writing back to memory; variants such as MESIF add a forwarder to coordinate cache responses. Snooping monitors requests broadcast across an interconnect domain, while directory protocols track sharers/owners to send targeted requests.

Coherence protects single-location consistency; memory consistency governs observed ordering across multiple operations. Atomics and locks rely on hardware guarantees to provide program-level synchronization, yet still pay the cost of cache-line ownership transfers. False sharing and NUMA can turn coherence traffic into a performance bottleneck.

When designing multicore applications, inspect shared data at **cache-line boundaries**, identify who reads and who writes, minimize unnecessary write sharing, use language-compliant synchronization, and measure on real hardware topology. That way, programs maintain correctness across cores while utilizing the cache hierarchy effectively.
