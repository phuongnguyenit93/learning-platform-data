# Thread-Local Allocation and Multi-Thread Contention

## 1. Why Can Memory Allocation Become a Bottleneck?

A multi-threaded program may handle thousands of concurrent requests. Each request creates temporary objects, buffers, data structures, or intermediate messages. If every thread must call into the same allocator and contend for a single shared data structure, allocation time can rise even when the CPU still has capacity to do useful work.

One way to cut overhead is **thread-local allocation**: each thread has its own allocation region, cache, or resource group so most operations do not contend with other threads. When needed, local regions fetch additional memory from the shared allocator or return unused blocks.

This lesson belongs to the **Memory Allocation** chapter of **RUNTIME_FUNDAMENTALS** — understanding runtimes independent of programming language. Runtime in this lesson refers to the runtime of **programs and software in general**, not belonging to a single programming language. These mechanisms can appear in native allocators, virtual machines, garbage collectors, multi-threaded servers, image processors, and parallel processing systems.

**Key idea:** local allocation reduces contention on the common allocation path, yet does not automatically make all memory private to a single thread. One must distinguish thread stacks, allocator caches/arenas, object ownership, and how deallocation works when an object is created on one thread yet used or freed on another.

## 2. Thread, Stack, and Allocator Are Three Different Concepts

Before exploring thread-local allocation, distinguish:

| Concept | Role | Typical Lifetime |
| --- | --- | --- |
| **Thread** | Execution stream scheduled by the scheduler | From creation until termination |
| **Thread stack** | Stores call state, local variables, and temporary data bound to the thread | Usually allocated when the thread is created and reclaimed when the thread exits |
| **Heap** | Dynamic allocation region for data with flexible lifetimes | Managed by allocator, ownership, or garbage collector |
| **Thread-local allocator/cache** | Region or structure helping a thread allocate/reclaim faster | May live with the thread or be managed longer by the allocator |
| **Thread-local storage (TLS)** | Place storing per-thread variable values | Per-thread values; not synonymous with a private heap |

**A private stack does not mean a private heap.** Each thread normally has its own stack, yet threads within the same process can still allocate from a shared heap. The allocator can organize additional per-thread caches or arenas to reduce contention on the shared heap.

## 3. Allocation on Each Thread's Stack

When a thread calls a function, the runtime typically stores call state on that thread's stack. Local variables with suitable sizes and lifetimes can be placed in the stack frame. When the function finishes, the frame is reclaimed in call order.

```text
Thread A                         Thread B
┌───────────────────┐            ┌───────────────────┐
│ Stack A           │            │ Stack B           │
│ ┌───────────────┐ │            │ ┌───────────────┐ │
│ │ Frame A1      │ │            │ │ Frame B1      │ │
│ │ local x       │ │            │ │ local y       │ │
│ └───────────────┘ │            │ └───────────────┘ │
└───────────────────┘            └───────────────────┘
```

Because each thread's stack is private, local variables living in a stack frame normally do not require locking a shared allocator when created and destroyed with the frame's lifetime. However, if a thread passes the **address/reference of a stack variable** to another thread, the recipient must ensure the variable remains alive and accesses are synchronized.

### Advantages of Stack Allocation

- Allocation and reclamation are usually very fast: adjusting the stack pointer or equivalent operation.
- Lifetime is tied to the call, easy to reason about when references do not escape.
- No need to search for a free block in the heap for every local variable.
- Data usually has good locality, cache-friendly.

### Limitations

- Each thread's stack capacity is usually bounded.
- Data cannot safely persist after its containing frame ends.
- Deep recursion or large local variables can cause stack overflow.
- Stack does not suit all objects whose size/lifetime is undetermined at call time.

**Stack allocation is a form of thread-local allocation**, yet the broader topic also includes dynamic allocation caches, pools, and arenas dedicated to or preferred by individual threads.

## 4. Dynamic Allocation from a Shared Heap

In a simple model, multiple threads call a single shared allocator:

```text
Thread A ── allocate/free ──┐
                            │
Thread B ── allocate/free ──┼──> Shared allocator / heap
                            │
Thread C ── allocate/free ──┘
```

The allocator must protect shared metadata such as free lists, block lists, size bins, or region state. A simple implementation places a mutex/lock around these structures.

When a thread allocates, it may have to:

1. Acquire the allocator lock.
2. Find a suitable block in the shared data structure.
3. Update metadata and block state.
4. Release the lock and return the region to the caller.

When multiple threads allocate/free concurrently, they may wait on one another. If lock hold times are long or operation frequency is high, the allocator becomes a *contention point*.

An allocator using a shared lock can still be **thread-safe** and functionally correct. The issue is performance scalability as thread count rises, not that multi-threaded operations are inherently broken.

## 5. Allocator Contention Across Multiple Threads

**Contention** occurs when multiple threads need the same synchronization resource and must wait to access it. For an allocator, that resource may be:

- A mutex guarding the shared heap or free list.
- A bin holding blocks of the same size.
- Metadata tracking allocated/free blocks.
- Structures managing large regions acquired from the OS.
- Counters or statistics structures updated by many threads.

### Contention Example

Suppose A, B, and C continuously allocate small blocks. If every request goes through the same lock:

```text
Time →

Thread A: [lock][allocate][unlock]----------------
Thread B: ------[wait][lock][allocate][unlock]---
Thread C: ------------[wait][lock][allocate][unlock]
```

Operations cannot run in parallel inside the locked critical section. As thread count increases, waiting time can account for a significant fraction of total allocation time.

### Common Symptoms

- CPU usage increases yet throughput does not scale proportionally when adding threads.
- Allocation/deallocation time grows with concurrency level.
- Multiple threads frequently wait on the same lock in a profiler.
- p95/p99 latency climbs under high load.
- Some threads show low CPU utilization because they are waiting on the allocator instead of doing useful work.

Not all allocation slowdowns come from locks. Page faults, fetching more pages from the OS, zero-fill, fragmentation, or memory pressure can also be causes.

## 6. Thread-Local Allocation: Allocating from Each Thread's Own Region

A common approach gives each thread a **local cache or allocation region**. For eligible requests, the thread takes a block from its own region without touching shared structures.

```text
                    Shared backing allocator
                      /        |        \
                     v         v         v
                 Thread A  Thread B  Thread C
                 local      local     local
                 cache      cache     cache
                   |          |         |
                 alloc      alloc     alloc
```

In this model:

- Thread A prefers allocating from cache/arena A.
- Thread B prefers allocating from cache/arena B.
- Thread C prefers allocating from cache/arena C.
- Only when the local cache runs out of blocks does the thread request a batch from the shared allocator.
- When too many idle blocks accumulate, the allocator can drain or return excess memory.

The common allocation path is split into independent regions, reducing how often threads wait on the same lock.

### "Local" Can Mean Several Things

Depending on the allocator, local may mean:

- A small cache of pre-allocated blocks.
- A dedicated arena with its own metadata.
- A bump pointer inside a contiguous region.
- A thread-local allocation buffer (TLAB) in an object-managing runtime.
- A pool per thread or per thread group.

Not every allocator uses a completely separate heap region for every thread. Some systems keep only local caches and draw blocks from shared arenas when needed.

## 7. Thread Caches and Local Free Lists

A **thread cache** typically keeps freed or pre-prepared blocks organized by size class. When the thread needs a similar block, it can take one directly from the cache.

Example:

```text
Thread A cache
  size class 16 B: [block][block][block]
  size class 32 B: [block][block]
  size class 64 B: [block]

Thread B cache
  size class 16 B: [block][block]
  size class 32 B: [block][block][block]
```

When Thread A requests 16 bytes, the allocator can take a block from A's 16 B list. When that list is empty, A pulls a new batch from an arena or central structure.

### Benefits

- Reduces locking of shared data structures.
- Cuts block-lookup and global metadata update overhead.
- Improves CPU cache locality for repetitive operations.
- Suits workloads creating and freeing many small objects.

### Trade-Offs

- Each thread may retain idle blocks in its cache, increasing resident memory.
- Many threads can create many small caches and cause internal fragmentation.
- Thread exit requires handling blocks still sitting in the cache.
- If Thread A allocates while Thread B frees, A's and B's caches may need coordination mechanisms.

Thread caches reduce contention, yet do not always reduce total memory usage.

## 8. Arenas and Allocation Pools

An **arena** is a memory region managed as a unit; an allocator can hand out blocks from the arena under dedicated policies. A **pool** typically manages blocks of relatively fixed size or type for fast reuse.

### Per-Thread Arenas

Each thread or group of threads has its own arena. Allocation requests are served from the matching arena, reducing accesses to shared metadata.

```text
Thread A ──> Arena A ──> blocks for A
Thread B ──> Arena B ──> blocks for B
Thread C ──> Arena C ──> blocks for C

           Shared page source
                 |
          provides more pages when needed
```

### Size-Based Pools

Pools can hold blocks of uniform size to avoid complex searching and reuse efficiently:

| Request | Pool That May Be Chosen |
| --- | --- |
| 12 bytes | 16-byte size class |
| 28 bytes | 32-byte size class |
| 55 bytes | 64-byte size class |
| 100 bytes | 128-byte size class |

These size classes are examples only. If a 28-byte request receives a 32-byte block, the difference may be **internal fragmentation**. Size-class design must balance search speed, class count, and waste.

### When Are Arenas/Pools Useful?

- Many objects of the same size or same lifetime.
- A batch of work reclaimable together.
- Desire to bound or track memory per component.
- Need to avoid global locks on hot allocation paths.

### When Is Caution Needed?

- Objects outlive the arena or thread that created them.
- Objects are shared across multiple threads.
- Arenas retain large memory regions after workload drops.
- Some blocks are freed yet the arena cannot return corresponding pages to the OS.

## 9. Bump Allocators and Thread-Local Allocation Buffers

A **bump allocator** allocates by advancing a pointer forward in a contiguous memory region. Allocation can be as simple as a bounds check plus incrementing an offset:

```text
Arena buffer
┌──────────────────────────────────────────┐
│ used │ used │ used │       free space    │
└──────────────────────────────────────────┘
                       ^
                       bump pointer

allocate(size):
    result = pointer
    pointer = pointer + aligned(size)
    return result
```

If only one thread operates on the buffer, the allocation path can be very fast because it needs no free-block search in a shared list. When the buffer runs out, the thread obtains a new region from a higher-level allocator.

### TLAB in Object-Managing Runtimes

Some runtimes with a garbage collector use a **thread-local allocation buffer (TLAB)** or equivalent mechanism. Each thread is pre-granted a small region in the heap. When creating objects, the thread bumps a pointer inside its TLAB; when the TLAB fills up, the runtime grants a new region.

Objects still belong to the runtime-managed heap, not an unrelated private heap. A TLAB is simply a way to distribute heap space per thread to cut synchronization on object creation paths.

### When TLAB / Bump Allocation Is Not Enough

- Objects larger than remaining space may take a slow path.
- Requesting a new TLAB or large region from the shared heap is needed.
- The runtime may have to synchronize with GC or update metadata.
- Objects may live long after their creating thread; a TLAB does not determine object lifetime.

## 10. Objects Created on One Thread Yet Freed on Another

This is a critical case for local allocators. Suppose:

1. Thread A allocates object X from cache/arena A.
2. A passes a reference to X to Thread B via a queue.
3. B finishes processing and calls free on X.

If the allocator assumed every block is always freed by the thread that allocated it, it might not know how to handle the operation from B.

### Common Strategies

| Strategy | How It Works | Trade-Offs |
| --- | --- | --- |
| **Remote free queue** | B sends the freed block to a queue belonging to A's arena/cache | Requires synchronization or a safe queue; block is not immediately reusable |
| **Central free list** | B places the block into a shared structure | Flexible reuse, yet increases contention |
| **Owner transfer** | Management rights for the block/arena transfer by protocol | Complex when multiple threads hold references |
| **Thread-independent allocator** | Metadata lets any thread free properly | May cost extra metadata and synchronization |
| **Deferred reclamation** | Records free request, reclaims when safe | Requires tracking when no users remain |

### Remote Free Queue

One model works as follows:

```text
Thread A allocates X from Arena A
       |
       v
X is passed to Thread B
       |
       v
Thread B frees X
       |
       v
Remote-free queue of Arena A
       |
       v
Thread A / allocator drains queue
       |
       v
X becomes reusable in Arena A
```

This model avoids letting B directly modify A's local metadata. However, it introduces reclamation delay: the block is logically freed yet not necessarily ready for the very next allocation immediately.

### Distinguish Free from Reclaim

A free API call marks a block as no longer used by the program. Yet the allocator can reuse it or return pages to the OS only once internal management conditions are met. In GC runtimes, when an object becomes unreachable and when memory is reclaimed can likewise differ.

## 11. Ownership and Lifetime of Allocated Regions

Local allocation works best when data regions have **clear ownership and lifetimes**. Several models:

- A thread creates, uses, and frees the object itself before finishing the task.
- A thread creates a data batch and transfers ownership of the entire batch to another processing thread.
- An arena belongs to a request/job and is reset when the work completes.
- A shared pool synchronizes acquire/return operations.
- The runtime manages objects via GC while system resources are closed explicitly.

### Per-Request / Per-Job Arenas

If a request creates many temporary objects with the same lifetime, all can be allocated from an arena tied to that request. When the request ends and no references escape, the arena is reset or reclaimed per policy.

```text
Request R1
  └─ Arena R1: objects A, B, C
       └─ request completes → reset/release arena

Request R2
  └─ Arena R2: objects D, E
       └─ request completes → reset/release arena
```

This reduces per-object freeing cost, yet is safe only if no other thread or component uses the data after the arena resets. If an object escapes the request lifetime, move it to a longer-lived region or copy retained data.

## 12. Thread-Local Storage Is Not a Thread-Local Heap

**Thread-local storage (TLS)** allows each thread to hold its own value for a variable or data key. For instance, each thread can store its own ID, counter, or context.

```text
Thread A: tls.request_id = "A-17"
Thread B: tls.request_id = "B-42"
Thread C: tls.request_id = "C-09"
```

TLS values are not shared automatically across threads. Yet that does not mean each thread has a separate heap. A TLS variable may hold a pointer to an object allocated from the shared heap; that object can still be shared if the program passes the reference elsewhere.

Distinguish:

| Mechanism | What Is Kept Private |
| --- | --- |
| **Thread stack** | Stack frames and call-bound data of the thread |
| **TLS** | Per-thread variable values |
| **Thread cache** | Allocator blocks/metadata preferred by the thread |
| **Thread arena** | Allocation region or group of regions bound to the thread |

A system can use all four mechanisms simultaneously.

## 13. False Sharing and Metadata Contention

Even when each thread has its own variables or counters, performance can still degrade due to **false sharing**. This occurs when data updated by different cores resides on the same cache line. Cache coherence must repeatedly transfer cache-line ownership across cores even though they are not writing the same logical variable.

For example, two separate counters placed adjacent to each other:

```text
Cache line
┌────────────────────────────────────────┐
│ counter_A │ counter_B │ other metadata │
└────────────────────────────────────────┘
      ^           ^
    Core A      Core B
```

If Core A continuously writes `counter_A` and Core B writes `counter_B`, the cache line bounces between cores. This is not lock contention, yet still incurs cache-synchronization overhead.

### Relevance to Allocators

- Metadata of local caches can inadvertently sit on the same cache line.
- Per-thread allocation counters placed side by side can trigger false sharing.
- A shared free-list structure can suffer both lock contention and cache-line bouncing.

Solutions may include padding/alignment, separating per-thread metadata, or changing data layouts. However, padding increases memory footprint; apply it only after profiling confirms false sharing is significant.

## 14. Fragmentation and Memory Retention in Local Allocators

Local allocation reduces contention, yet can make global memory reuse harder.

### Internal Fragmentation

Allocated blocks exceed requested size because the allocator rounds to size classes or alignment. For example, requesting 33 bytes returns a 48-byte block; the difference is unusable for that object.

### External Fragmentation

Total free memory may be large enough yet split into small pieces, failing to form a contiguous block of the requested size. Extent and manifestation depend on the allocator and region type.

### Caches/Arenas Retaining Idle Memory

Thread A may retain many blocks in its cache even after A's load drops. Meanwhile Thread B needs new blocks and must request more from the system because the allocator has not transferred A's idle blocks to B.

This is a trade-off of per-thread partitioning: less synchronization, yet potentially reduced flexible sharing across local regions.

### Balancing Policies

- Cap thread cache sizes and retained block counts.
- Flush idle batches back to the central arena at thresholds.
- Reclaim or merge arenas when a thread exits.
- Rebalance across arenas when skew occurs.
- Track both memory footprint and contention, not allocation time alone.

## 15. Thread Exit: How Are Caches and Arenas Handled?

When a thread exits, the allocator must decide how to handle blocks and metadata belonging to that thread's cache/arena:

1. **Flush cache:** return idle blocks to the central allocator or owning arena.
2. **Transfer management:** attach regions to the global allocator so other threads can use them.
3. **Keep arena for reuse:** if threads are frequently recreated or the allocator uses a worker pool, caches may remain attached to a long-lived worker unit.
4. **Reclaim pages:** return completely unused pages to the OS if possible.

If an object allocated from an exited thread's arena is still referenced by another thread, the allocator must ensure that region has not been reclaimed. This is why **thread lifetime and object lifetime do not necessarily match**.

### Thread Pools Change Lifetime Characteristics

With a thread pool, one thread can process many consecutive requests. Local caches can be reused across requests, cutting allocation cost. Yet if caches are unbounded, a worker that once handled a huge request may retain idle memory for a long time.

Consequently, an allocator or runtime may need flush, trim, scavenging thresholds, or memory-pressure reclamation policies.

## 16. Comparing Multi-Threaded Allocation Strategies

| Strategy | Allocation Path | Strengths | Risks / Trade-Offs |
| --- | --- | --- | --- |
| **Single heap with global lock** | All threads share locked structure | Simple, easy to keep consistent | Contention grows under high concurrency |
| **Per-thread cache** | Takes block from local cache; refills in batches | Fast for small/repeated allocations | Retains memory locally, cross-thread free handling |
| **Per-thread/per-core arena** | Each thread/core prefers its own region | Cuts shared metadata accesses | Region imbalance, fragmentation, and remote frees |
| **Size-class pool** | Takes block from size-matched pool | Fast lookup path, block reuse | Internal fragmentation, multiple pools |
| **Bump / TLAB** | Advances pointer in local buffer | Very fast for sequential allocation | Fits specific lifetimes/paths; slow path on exhaustion |
| **Lock-free allocator structure** | Uses atomics/lock-free algorithms by design | Can reduce lock waiting | Hard to design, subject to retries/ABA and atomic contention |

No strategy is always best. Real allocators typically combine multiple layers: thread caches, size classes, arenas, and a shared page source.

## 17. Synthesis Diagram: Fast and Slow Allocation Paths

```mermaid
flowchart TD
    REQ["Thread requests allocation"] --> LOCAL{"Local cache/TLAB has suitable block?"}
    LOCAL -->|"Yes"| FAST["Allocate from local region"]
    LOCAL -->|"No"| ARENA{"Local arena has space?"}
    ARENA -->|"Yes"| REFILL["Take block/region from arena"]
    ARENA -->|"No"| GLOBAL["Request shared allocator / OS"]
    GLOBAL --> REFILL
    REFILL --> FAST
    FAST --> USE["Use object"]
    USE --> FREE{"Freed by owning thread?"}
    FREE -->|"Yes"| CACHE["Return to local cache/arena"]
    FREE -->|"No"| REMOTE["Remote-free queue or shared path"]
    REMOTE --> RECLAIM["Owner/allocator reclaims"]
    CACHE --> REUSE["Reuse or flush when needed"]
    RECLAIM --> REUSE
```

This is a composite model, not a mandatory algorithm. An allocator may omit arenas, use per-CPU caches, use thread-group metadata, or follow a different free path. The diagram highlights that the common operation can be fast, while refills, remote frees, and reclamation generally require more coordination.

## 18. Garbage Collectors and Thread-Local Allocation

In runtimes with a garbage collector, object allocation would still need synchronization if all threads updated a single shared heap pointer. Some runtimes grant each thread a **TLAB** or dedicated allocation region:

- Threads create objects by advancing the pointer inside their TLAB.
- When a TLAB runs out, the thread requests a new region from the heap.
- Objects are recorded per GC rules so the collector can find and manage them.
- When GC runs, the runtime may pause some threads, coordinate threads, or use concurrent/parallel strategies depending on the collector.

TLABs cut synchronization for normal object creation, yet do not eliminate GC work. Long-lived objects still occupy the heap; fast allocation with high short-lived object churn can increase collection frequency.

### Local Allocation Does Not Mean Local GC

An object created in Thread A's TLAB can be referenced by Thread B. The collector must account for all references and runtime safety rules, not only the creating thread's TLAB.

## 19. Measuring Performance and Detecting Contention

Do not conclude an allocator is slow merely because allocation counts are high. Measure allocation speed, wait times, reclamation costs, and retained memory together.

| Metric | Meaning | Interpretation |
| --- | --- | --- |
| **Allocation rate** | Bytes or objects allocated per second | Actual allocation workload |
| **Allocation latency** | Time per allocation request | Identifies slow allocation paths |
| **Lock wait/hold time** | Time waiting on and holding allocator locks | Measures synchronization contention |
| **Remote free rate** | Share of blocks freed by another thread | Measures mismatch between allocating and freeing threads |
| **Cache hit/refill rate** | Frequency of local hits vs. refill requests | Evaluates local cache effectiveness |
| **Memory footprint / RSS** | Memory occupied by process in system | Detects caches/arenas holding excess memory |
| **Fragmentation** | Memory wasted due to rounding/disjoint layout | Evaluates cost of size classes and scattered regions |
| **GC pause / collection frequency** | Collection overhead in GC runtimes | Separates allocation throughput from collection cost |

### Testing Across Concurrency Levels

A useful benchmark runs the same workload with increasing thread counts, such as 1, 2, 4, 8, and 16. Track throughput and allocation latency. If throughput stalls or drops while lock wait climbs, the allocator may be the contention bottleneck. If lock wait is low yet RSS climbs sharply, the issue may be cache/arena retention or fragmentation.

### Beware of Microbenchmarks

A benchmark that merely allocates and frees tiny blocks in a tight loop may not represent real applications. Real workloads also include varied object sizes, mixed long/short lifetimes, cross-thread object handoffs, GC, I/O, and downstream load. Use both microbenchmarks to understand mechanisms and profiles of real workloads.

## 20. Applied Example: Server Handling Concurrent Requests

Suppose a server has 8 worker threads. Each request creates temporary objects to parse data, normalize fields, and construct a response.

### Model A — Shared Allocator

Every worker calls the same allocator. If the allocator uses a shared lock on a popular size class, workers may wait on each other while creating and freeing objects.

### Model B — Per-Thread Local Cache

Each worker keeps a cache of small blocks. Most requests allocate from the worker's cache; only when exhausted does it pull a batch from a shared arena.

### Model C — Per-Request Arena

Each request uses a dedicated arena for temporary objects. When the request finishes, the arena resets provided no data escapes the request lifetime.

| Criterion | Model A | Model B | Model C |
| --- | --- | --- | --- |
| Complexity | Low | Medium | Medium to high |
| Allocator contention | Can be high under heavy load | Reduced on fast path | Can be low if arena is local |
| Data reclamation | Per block via allocator | Managed by caches and allocator | Whole arena reclaimed per request |
| Data escaping request | Usually flexible | Usually flexible | Must move/copy to longer-lived region |
| Retained memory | Depends on shared allocator | Per-worker caches can retain blocks | Arena can hold region until reset |
| Suitable for | Simple workloads, moderate load | Many small repeated allocations | Many temporary objects sharing one lifetime |

Do not pick a model based solely on thread count. Consider object sizes and lifetimes, remote-free rates, sharing levels, and memory limits.

## 21. Design Bugs and Prevention

### Objects Escaping an Arena Prematurely

If a request finishes and its arena is reset while a callback or another thread still holds references to objects inside, data may be overwritten or accessed after lifetime expiration. Synchronize task completion, transfer ownership, or copy retained data.

### Unhandled Remote Frees

If an allocator allows only the owning thread to free a block without stating this clearly in its API, another thread can corrupt metadata. Use an allocator supporting cross-thread frees or enforce explicit ownership rules.

### Caches Retaining Too Much Memory

Long-lived thread pools can retain large caches after a traffic spike. Cap cache sizes, flush at thresholds, or trim when memory pressure rises.

### Overly Coarse Locks

A single mutex protecting the entire allocator forces unrelated operations to serialize. Partition by size class/arena or use local caches, but measure to avoid unnecessary complexity.

### Reusing Blocks While Consumers Remain

Returning a block to a pool while another thread still holds references is a severe lifetime bug. Use ownership, reference counting, epoch/hazard mechanisms, or a protocol guaranteeing no active users remain before reuse.

## 22. Design and Operations Checklist

- [ ] Distinguish whether data lives on stack, shared heap, TLS, thread cache, or arena.
- [ ] Identify which thread allocates and which threads may free an object.
- [ ] Document ownership and when an object's lifetime ends.
- [ ] Evaluate whether the allocator uses shared locks or partitioned regions/caches.
- [ ] Monitor cache hit/refill rates and remote-free rates.
- [ ] Cap cache/arena capacity to prevent excessive memory retention.
- [ ] Verify cache/arena cleanup when threads exit or workers are replaced.
- [ ] Ensure shared objects are properly synchronized when accessed by multiple threads.
- [ ] Check for false sharing if per-thread metadata still causes cache-line contention.
- [ ] Measure allocation latency, lock wait, throughput, RSS, and fragmentation on real workloads.
- [ ] For GC runtimes, track both allocation rate and collection overhead.
- [ ] Test scaling load and cross-thread object handoffs.

## 23. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Each thread has its own stack, so it also has its own heap." | A private stack does not mean a private heap; the heap may be shared. |
| "A thread-safe allocator cannot suffer contention." | Thread-safety guarantees correctness under concurrent access; threads can still wait on the same lock. |
| "Thread-local caches always reduce memory usage." | Local caches can retain idle blocks and increase RSS. |
| "An object created by thread A must be freed by A." | That depends on the allocator and ownership contract; many allocators support cross-thread frees. |
| "Allocating from a TLAB means only the creating thread may use the object." | A TLAB is a local allocation region; objects can be shared if the runtime and program allow it. |
| "COW or shared memory solves allocator contention." | Those solve different problems; allocator synchronization still must be designed. |
| "Lock-free is always faster than lock-based." | Atomic retries, cache contention, and complexity can make lock-free worse on specific workloads. |
| "Remote frees can be reused immediately in the freeing thread's cache." | Some allocators must return blocks to the owner or central structure before reuse. |
| "Adding more workers always increases throughput." | The allocator, RAM, cache coherence, or downstream services can become bottlenecks. |
| "Increasing stack size fixes all allocation problems." | Stack and heap/allocators are distinct mechanisms; identify which memory source is actually exhausted. |

## 24. Self-Check

**Question 1.** Each thread has its own stack. Does that prove each thread has its own heap?

**Question 2.** An allocator using a shared mutex remains correct when called by multiple threads concurrently. What performance problem can still arise?

**Question 3.** Why can thread caches cut contention yet raise RSS?

**Question 4.** Thread A allocates object X, passes X to B, and B frees X. What must the allocator support or specify?

**Question 5.** Why does a bump allocator fit TLABs or batch-lifetime allocation regions?

**Question 6.** A request uses its own arena. What condition must hold before resetting the arena?

**Question 7.** Two threads update two separate variables that happen to share one cache line. What phenomenon can degrade performance?

**Question 8.** A benchmark shows low lock wait yet RSS climbs after load drops. What should be inspected?

### Suggested Answers

1. **No.** A private stack is for call state; the heap may be a shared process resource or partitioned by the allocator into arenas/caches.
2. **Lock contention:** threads must wait for one another to enter the guarded region, preventing throughput from scaling with thread count.
3. Each thread may hold its own idle blocks instead of returning them immediately to a shared pool; multiple caches together raise retained memory.
4. The allocator must support **cross-thread frees** (e.g., remote-free queues or shared structures), or the API must designate the thread/owner responsible for freeing.
5. Bump allocators allocate by advancing a pointer; suitable when there are many sequential allocations and the whole region can be reclaimed in batch.
6. Ensure no thread, callback, or component still holds and accesses references to data inside the arena.
7. **False sharing**, because cache coherence must transfer cache-line ownership between cores.
8. Inspect thread caches, arena retention, flush/trim thresholds, idle blocks, and fragmentation.

## 25. Key Takeaways

When analyzing allocation performance in multi-threaded programs, ask:

1. **Where is data allocated?** Stack, shared heap, TLAB, thread cache, or arena?
2. **Who is contending?** Do threads share locks, free lists, metadata, or cache lines?
3. **Who owns the data?** Does the creating thread free it, or are there remote frees?
4. **When does the lifetime end?** Can it be reclaimed by frame, request, batch, thread, or only when GC runs?
5. **Where is the cost?** Lock wait, page faults, remote frees, fragmentation, cache retention, or GC?

Thread-local allocation reduces access to shared allocator structures via stacks, caches, pools, arenas, or TLABs. These techniques can boost throughput when many threads create and free data frequently, yet require managing ownership, cross-thread frees, idle memory, and synchronization. Sound evaluation must rely on real workloads and metrics, not merely on whether an allocator is labeled thread-safe.

For **the runtime of programs and software in general**, understanding the relationship among stacks, heaps, thread-local allocators, and shared allocators explains why multi-threaded programs can stall on allocation, why adding workers does not always raise throughput, and why allocator tuning must balance both time and memory footprint.
