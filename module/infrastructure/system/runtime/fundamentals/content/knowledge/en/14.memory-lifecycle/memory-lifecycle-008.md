# Memory Leaks, Unintended Retention, and Cache Accumulation

## 1. Why Does Memory Continue Growing While a Program Keeps Running?

A service may start with low memory usage, handle requests normally for hours, and then steadily grow RAM consumption until terminated by the OS. A desktop application may open and close many documents without memory decreasing. A worker may finish processing jobs yet still retain thousands of used objects. These phenomena are commonly grouped together as "memory leaks," even though their root causes can differ significantly.

Three situations must be distinguished:

- **Memory leak:** memory regions or objects no longer needed are not reclaimed or cannot be reused by the allocator/runtime as expected.
- **Unintended retention:** objects remain reachable or are still considered in use because a reference, cache, listener, queue, or management structure was never removed.
- **Cache accumulation:** caches store data to speed up operations yet lack bounds, expiration policies, or appropriate eviction mechanisms, causing capacity to grow over time.

This lesson belongs to the **Memory Lifecycle** chapter of **RUNTIME_FUNDAMENTALS** — understanding runtimes independent of programming languages. Runtime here refers to the runtime of **programs and software in general**, not tied to any single programming language. These principles apply to native programs, GC runtimes, multithreaded services, desktop apps, background daemons, and distributed systems.

**Key point:** rising memory does not automatically prove a memory leak. Determine which data is still retained, who is retaining it, why it stays alive, and whether the growth aligns with load and cache policies.

## 2. Distinguishing Leaks, Retention, Cache Growth, and Working Set

| Phenomenon | What Is Happening | Diagnostic Question |
| --- | --- | --- |
| **Memory leak** | Unused memory is not freed or reclaimed properly | Which component failed to release the memory/resource? |
| **Unintended retention** | Objects stay referenced so the runtime considers them alive | Which reference holds the object and why? |
| **Cache growth** | Cache keeps adding entries without proper limits/eviction | Does the cache have capacity limits, TTL, and eviction policies? |
| **Legitimate working set growth** | Program holds more data because load, session count, or active dataset grew | Does growth scale with load and drop when load drops? |
| **Allocator retention** | Objects were freed yet the allocator keeps pages for reuse | Was freed memory returned to the OS or kept in arenas/caches? |
| **Fragmentation** | Free memory is split into regions hard to reuse for new requests | Is total free space sufficient while no matching block exists? |

These phenomena can coexist. For instance, an unbounded cache can cause unintended retention; an allocator after reclaiming objects may retain pages for reuse; RSS therefore does not fall immediately.

## 3. High-Level Memory Lifecycle

A memory region or object typically goes through these stages:

1. **Allocation:** runtime/allocator reserves storage or creates an object.
2. **Initialization:** data is set to a valid initial state.
3. **Use:** one or more components read, write, or pass references to the data.
4. **Last use:** the program no longer needs the data for current work.
5. **Deallocation/reclamation:** memory is returned to the allocator or the runtime reclaims the object.
6. **Reuse/return to OS:** the allocator may reuse memory for new requests or return some pages to the OS.

A common point of confusion is that **no longer needed in business logic** and **considered reclaimable by the runtime** do not necessarily occur together. If references remain, the object stays alive. If memory was freed, the allocator may still retain it on the heap for reuse rather than returning it to the OS immediately.

```mermaid
flowchart TD
    A["Allocate memory / create object"] --> B["Initialize and use"]
    B --> C["Work ends / no longer needed"]
    C --> D{"References or owner remain?"}
    D -->|"Yes"| E["Object remains retained"]
    E --> F["Locate and remove unneeded references"]
    F --> D
    D -->|"No"| G["Runtime/allocator can reclaim"]
    G --> H["Reuse or return pages to OS"]
```

This diagram illustrates the general idea. Under manual memory management, the program invokes release operations; under garbage collection, the runtime identifies unreachable objects; for system resources, corresponding close/reclaim operations are needed.

## 4. Memory Leaks in Manual Memory Management

In explicit allocate/free models, the program or owning component must free memory when no longer used. If an execution path skips that step, memory can lose accessibility while the allocator still considers it allocated.

Pseudocode example:

    function process_item(item):
        buffer = allocate_large_buffer()
        if item_is_invalid(item):
            return error
        use(buffer, item)
        free(buffer)
        return success

On the invalid-data branch, the function returns before calling `free`. Each time this branch triggers, a buffer leaks.

### Common Causes

- Error branches or early returns skip deallocation.
- An object is allocated, then the only pointer to it is overwritten/lost.
- Two components each assume the other is responsible for freeing.
- Exceptions or long jumps bypass manual cleanup.
- A data structure deletes an element without freeing separately allocated child resources.
- Reallocation fails and the program loses the old memory address.

### Prevention Measures

- Enforce a clear ownership rule: who creates, who receives transferred rights, who frees.
- Consolidate cleanup into a single exit path or use scope/RAII/`defer` mechanisms matching the environment.
- Wrap lifecycle management rather than scattering allocate/free calls.
- Test success, error, timeout, cancellation, and exception paths.
- Run leak detection tools in test environments.

## 5. Why Does Garbage Collection Not Eliminate All Memory Leaks?

In runtimes with a garbage collector (GC), objects are typically reclaimed when no longer reachable from **GC roots** per collector rules. GC reduces many forgotten manual free bugs, yet cannot know which objects are still useful for business logic.

If an object is no longer useful yet remains referenced by a global variable, cache, listener, queue, or long-lived object, it stays reachable. The collector must keep it because the program could still access it.

Example:

    global_registry = []

    function handle_request(request):
        response = build_response(request)
        global_registry.append(response)
        send(response)

If every request appends `response` to the registry and never removes it, all responses stay reachable from the global variable. GC cannot infer they have lost business value.

**GC reclaims unreachable objects; GC does not replace an application's data and lifecycle management policies.**

## 6. Reachability and GC Roots

**Reachability** describes whether an object can be reached from a set of starting points the runtime treats as alive.

GC roots can include:

- Global or static variables tracked by the runtime.
- Local variables and registers of active threads.
- Stack frames and runtime continuation state.
- Handles registered with the runtime to retain objects.
- Certain native memory regions or callbacks the runtime is notified hold references.

If object A is referenced from a root, A can keep B alive; B can keep C alive. The entire chain stays reachable even if the application uses only A.

```mermaid
flowchart TD
    ROOT["GC root: global registry"] --> A["Object A"]
    A --> B["Object B"]
    B --> C["Object C"]
    ROOT2["Another root"] --> D["Object D"]
    X["Object X"] -.-> Y["Object Y"]
```

In the diagram, A, B, C, and D are reachable from roots; X and Y have no path from roots so they can be reclaimed by GC if no hidden root exists. A cycle where X references Y and Y references X does not keep them alive by itself if the whole cluster is unreachable from any root.

### Reference Cycles Are Not Always Leaks

Two objects referencing each other can form a cycle. With reachability/tracing collectors, cycles with no path from roots can still be reclaimed. With some pure reference counting mechanisms, cycles can keep counts above 0 and require cycle collectors, weak references, or cycle-avoiding designs.

## 7. Unintended Retention: Objects Stay Alive Because References Persist

**Unintended retention** occurs when an object is still held by a technically valid reference that persists longer than actual need.

Common examples:

- Global registries keeping every processed request.
- Listeners registered yet never canceled when a screen or component closes.
- Callbacks holding closure captures to large objects.
- Queues holding completed or unprocessable jobs.
- Thread-locals retaining a prior request's context after a worker finishes.
- Caches holding keys with unbounded cardinality.
- Session tables failing to purge expired sessions.

Unlike lost-pointer leaks in manual management, retention can usually be traced along a concrete reference path. The primary question is **who is holding the object and why hasn't it been removed?**

## 8. Sources of Unintended Reference Retention

| Retention Source | How Data Is Retained | Signs to Check |
| --- | --- | --- |
| **Global/static registry** | Long-lived root holds object list or map | Entry count grows over time |
| **Event listener/subscription** | Publisher holds listener; listener may hold entire subscriber component | Closed components still appear on heap |
| **Callback/closure** | Callback captures variables from outer scope | Closure holds larger objects than needed |
| **Queue/backlog** | Pending work retains payloads and contexts | Queue depth and message age climb |
| **Thread-local storage** | Worker threads retain data across tasks | Memory grows per thread count or after large requests |
| **Session/connection registry** | Entries not removed when sessions end | Session/connection counts grow continuously |
| **Timer/scheduler** | Uncanceled timers retain callbacks and linked objects | Callbacks persist after component closes |
| **Diagnostic history** | Log buffers, traces, or histories keep payload copies | Memory climbs when telemetry/debug is enabled |

### Listeners and Subscriptions

A component registers a listener with an event bus. If the subscription is not canceled when the component finishes, the event bus keeps holding the listener. The listener in turn keeps references to UI, request context, or large data.

Remediation:

- Unsubscribe inside `dispose`/`close` operations.
- Use subscription tokens with clear lifecycles.
- Use weak listeners if the model and semantics permit.
- Test repeatedly creating and destroying components to confirm listener counts return to baseline.

### Closures and Callbacks

Closures can retain variables in the scope where the callback was created. If a callback only needs a small ID yet captures a massive request context, the large object stays alive.

Remediation:

- Capture only the exact data needed.
- Cancel callbacks/timers when work ends.
- Avoid retaining entire object graphs when only a small value is needed.
- Check whether asynchronous callbacks remain registered after cancellation/timeout.

## 9. Caches: Intentional Retention That Requires Policies

Caches store copies or computed results to reduce slow source accesses. Caching improves latency and reduces downstream load, yet every entry consumes memory and can keep related objects alive.

A well-designed cache must answer:

1. **Capacity limit:** maximum entry count or bytes?
2. **Expiration:** do entries expire by TTL or by an event?
3. **Eviction policy:** when full, which entries are evicted?
4. **Cardinality:** can keys grow without bound per user, URL, request, or session?
5. **Entry size:** are there unusually large entries or whole retained object graphs?
6. **Consistency:** when source data changes, how is the cache updated or invalidated?
7. **Privacy:** is sensitive data cached too long or across user boundaries?

### Unbounded Cache

    cache[key] = result

If new keys appear continuously without eviction, entry count grows with total distinct keys ever seen rather than active working keys. A service can run out of memory even when each entry is small.

### Bounded Cache

    cache.set(key, result)
    while cache.size > MAX_ENTRIES:
        cache.evict_least_recently_used()

Pseudocode illustrating an entry-bounded cache. In real systems, bounding by bytes rather than entry count alone may be needed because entry sizes vary.

## 10. TTL, Eviction, and Invalidation

Three mechanisms commonly manage cache lifecycles:

- **TTL (time to live):** entries expire after a duration since creation or refresh.
- **Eviction:** removing entries to free space when the cache reaches capacity or per policy.
- **Invalidation:** marking entries invalid when source data or dependencies change.

| Policy | How It Works | Advantages | Risks |
| --- | --- | --- | --- |
| **LRU** | Removes least recently accessed entries | Retains data with temporal locality | A scan touching many keys can push out useful entries |
| **LFU** | Prefers keeping frequently used entries | Fits stable access frequency distributions | Can retain stale entries that were once popular |
| **FIFO** | Removes earliest added entries | Simple | Ignores actual usage frequency |
| **TTL** | Expires by elapsed time | Bounds data age | Many entries expiring together can spike cleanup work |
| **Size-based** | Keeps total capacity under byte threshold | Better byte control | Requires estimating entry sizes and tracking cost |

TTL and eviction do not fully replace each other. A cache with a long TTL that fails to purge expired entries from its structure may retain metadata and references. A cache with an entry limit but no invalidation may retain stale data. Choose a combination matching the data's semantics.

## 11. High Cardinality and Hard-to-Control Keys

**Cardinality** is the number of distinct values of a field/key. Caches keyed by a finite set like country codes have low cardinality. Caches keyed by full URLs, arbitrary queries, user-generated IDs, or search strings can have very high cardinality.

Examples:

- Currency caches may have only a few hundred keys.
- Caching per URL containing random query strings can generate millions of keys.
- Caching by session ID can grow with total sessions ever created if expired sessions are not purged.

Remediation:

- Normalize keys and strip parts that do not affect results.
- Avoid caching arbitrary inputs with low hit rates.
- Bound by both bytes and entry count.
- Use TTL/eviction and monitor key cardinality.
- Avoid using untrusted user input directly as unbounded cache keys.

## 12. Queues and Backlogs Also Retain Memory

A queue holds messages awaiting processing. Each message can hold payloads, metadata, retry state, and context references. If producer rate exceeds consumer rate over extended periods, queues grow and hold increasing memory.

Do not call every backlog a memory leak. It may be real load state; however, without queue bounds or backpressure, it can exhaust process memory.

### Measures

- Bound message count or total bytes in the queue.
- Apply backpressure to slow producers.
- Set timeouts, retry limits, and dead-letter policies.
- Avoid holding large payloads when an ID suffices to load data during processing.
- Monitor queue depth, oldest message age, and producer/consumer rates.
- On job cancellation, clear payloads and related references if no longer needed.

### Backpressure

Backpressure is a mechanism signaling upstream when a receiver cannot keep pace with a sender. Producers can wait, slow down, reject requests, or persist work to a bounded durable queue. The goal is keeping pending work within bounds the system can sustain.

## 13. Thread-Locals and Contexts Retained Too Long

Thread-local storage (TLS) is useful for per-worker context, such as request IDs, allocation arenas, or transaction state. However, thread pools reuse threads across many requests; if context is not cleared after each request, prior request data can survive for the worker's entire lifetime.

Example:

    thread_local current_request_context

    function handle(request):
        current_request_context = build_context(request)
        process(request)
        // missing step to clear/reset context

If `context` retains large payloads, sessions, or object graphs, each worker retains data after processing completes.

Remediation:

- Use scope/context managers that automatically reset when tasks end.
- Clear or reset TLS values across success, error, and cancellation paths.
- Avoid storing large data in TLS when only small metadata is needed.
- Inspect worker counts and data retained per worker after each request.

## 14. Object Pools and Caches Can Become Retention Sources

Object pools reuse objects to avoid creation costs. After an object is returned to the pool, it is no longer used by the current task yet stays held by the pool for reuse.

This is intentional when the pool is bounded. If unbounded, every traffic spike can cause the pool to retain huge numbers of objects even after load subsides.

### Common Risks

- Pool retains peak object counts ever needed during bursts.
- Objects returned to the pool still hold payloads or references to large resources.
- Pool fails to reset sensitive state before reuse.
- Per-thread pools collectively retain large total memory.
- Objects checked out of the pool are never returned.

### Pool Policies

- Set max size and byte limits if object sizes vary.
- Reset fields and unneeded references before returning objects to the pool.
- Trim the pool when load drops or under memory pressure.
- Monitor in-use counts, idle counts, and object age in pools.
- Ensure thread-safe acquire/release across threads.

Pools do not always improve performance. With modern allocators, allocating small objects can already be cheap; complex pools sometimes increase retention and contention.

## 15. Resource Leaks and Memory Leaks

A program may not leak heap memory yet still leak system resources. Examples: unclosed files, unreleased sockets, unfreed locks, or retained OS handles.

| Resource Type | Symptom | Consequence |
| --- | --- | --- |
| **File descriptor/handle** | Open handle count rises steadily | Unable to open new files/sockets |
| **Socket/connection** | Connection pool fails to return connections or sessions never time out | Connection exhaustion, port exhaustion, or rising server load |
| **Lock** | Lock not released on error | Deadlocks or threads waiting indefinitely |
| **Timer/subscription** | Timers/listeners keep firing after component closes | Callbacks and object graphs continue being retained |
| **GPU/device resource** | Buffers/textures/contexts not released | Device memory or driver resource exhaustion |
| **Native allocation** | Off-heap memory allocated without release | RSS grows while managed heap stays steady |

Resource leaks and memory leaks can interact yet must be measured separately. For example, a leaked file handle occupies minimal memory yet eventually stops the service from opening new files.

### Resource Management Rules

- Close resources on every exit path.
- Use scope-based cleanup or auto-closing mechanisms where appropriate.
- Set timeouts for connections and transactions.
- Bound pools and verify resource returns.
- Log/alert when handle/connection counts cross thresholds.

## 16. Native Memory, Managed Heap, and RSS

A process can use multiple memory categories:

- **Managed heap:** objects managed by the runtime/GC.
- **Native heap:** memory allocated via native allocators or external libraries.
- **Stack:** thread stacks.
- **Memory-mapped regions:** mapped files, libraries, or shared memory.
- **GPU/device memory:** memory resources managed by devices/drivers.

Therefore, a stable managed heap does not prove total process memory is stable. Native libraries can grow allocations; rising thread counts increase stack footprints; mappings or device buffers increase total resource consumption.

### Metrics to Distinguish

| Metric | Meaning | Diagnostic Limitation |
| --- | --- | --- |
| **Managed heap used** | Runtime-managed object memory currently in use | Excludes native allocations or mappings |
| **Heap committed/reserved** | Heap portion requested or reserved by runtime | Can exceed live object volume |
| **RSS/working set** | Process pages currently resident in RAM as reported by tools | Can include shared pages, stacks, native memory, and mappings |
| **Private bytes/private dirty** | Process-private memory per platform definition | Does not necessarily equal useful live objects |
| **Virtual size** | Mapped or reserved virtual address space | Not actual physical RAM used |
| **Native allocation** | Memory allocated outside managed heap | May require separate profiler/allocator diagnostics |
| **GPU memory** | Device or driver-managed memory | May not appear in standard heap/RSS metrics |

An application may free many objects while RSS stays high because the allocator keeps pages for reuse. Conversely, managed heap stays flat while RSS climbs due to native allocations or thread stacks.

## 17. Fragmentation and Allocator Retention Are Not Necessarily Leaks

**Fragmentation** happens when free memory is not arranged to fit allocation requests. Distinguish:

- **Internal fragmentation:** allocated block is larger than needed data; excess space is wasted.
- **External fragmentation:** free regions are broken into small gaps unable to satisfy larger requests.

**Allocator retention** happens when the allocator keeps object-level freed pages for future reuse rather than returning them to the OS immediately.

For example, a workload creates many short-lived objects and frees them. The heap returns to having many free blocks, yet pages remain held by the allocator. RSS does not drop even though objects are no longer alive.

### How to Distinguish

- If live object counts and retained sizes climb steadily, investigate retention/leaks.
- If live objects drop yet allocator committed/RSS stays high, examine allocator retention or fragmentation.
- If RSS climbs while managed heap stays flat, inspect native memory, stacks, mappings, or device resources.
- If memory climbs alongside queue depth or active request count, inspect backlogs and concurrency limits.

## 18. Measuring and Observing Memory Trends

A single point-in-time snapshot rarely suffices to prove a leak. Observe over time and correlate memory metrics with application load.

### Metrics to Collect

| Category | Metrics |
| --- | --- |
| **Process** | RSS, private bytes, virtual size, thread count, handle count |
| **Runtime/heap** | Heap used, committed, live object count, GC frequency, pause times |
| **Allocator** | Total allocations, frees, active bytes, retained pages, fragmentation |
| **Cache** | Entry count, byte size, hit/miss, evictions, expirations, key cardinality |
| **Queue** | Queue depth, total bytes, message age, producer/consumer rates |
| **Resource pool** | Connection count, idle/in-use, timeouts, acquire/release failures |
| **Workload** | Request rate, concurrency, session count, payload size, job duration |

### Comparing After Load Subsides

A useful test:

1. Record baseline while the service is idle.
2. Apply steady load for a fixed interval.
3. Stop load and wait for in-flight work to finish.
4. Record heap used, RSS, cache size, queue depth, and resource counts.
5. Repeat the cycle several times.

If the post-idle baseline rises steadily each cycle, investigate retention, leaks, or unbounded caches. If usage rises under load and returns to a stable plateau, it is likely a valid working set or properly bounded cache.

Do not demand that RSS snap back to the exact initial number immediately. GC, allocators, page caches, and the OS may retain memory for reuse.

## 19. Heap Snapshots and Finding What Is Retained

In runtimes with a heap profiler, a **heap snapshot** records live objects at a point in time along with tool-observable reference relationships.

When comparing two or more snapshots:

- Identify object types growing in count or total size.
- Inspect **retained size**: memory that would become reclaimable if an object and objects held exclusively through it became unreachable.
- Find the **dominator**: an object through which every path from roots to a group of objects must pass.
- Trace reference paths from roots to find what retains the objects.
- Compare after closing screens, ending requests, or clearing caches to verify objects vanish.

### Shallow Size vs. Retained Size

- **Shallow size** is the direct size of one object, excluding other objects it references.
- **Retained size** estimates the memory that becomes reclaimable if that object no longer retains objects reachable exclusively through it.

A registry may have tiny shallow size yet enormous retained size if it holds a list of millions of objects. Sorting solely by individual object size misses the root causing retention.

### Example Retention Path

    GC root
      -> GlobalEventBus
          -> ListenerRegistry
              -> Listener
                  -> ClosedWindow
                      -> ImageCache
                          -> many image buffers

If the window closed yet the listener was not removed from the registry, the whole downstream object graph stays alive. The right fix is unsubscribing or removing the listener per lifecycle, not clearing a random field inside an image buffer.

## 20. Diagnosing Native Leaks vs. Managed Retention

### Managed Retention

Symptoms:

- Heap snapshots show live object counts increasing.
- Roots such as static registries, listeners, queues, or caches retain large object graphs.
- After stopping load, live object counts fail to drop as expected.

Approach: compare snapshots, locate dominators and reference paths, then fix lifecycle cleanup or retention policies.

### Native Memory Leaks

Symptoms:

- RSS/private bytes rise while managed heap stays relatively stable.
- Native allocator reports growing live allocation counts.
- External libraries or native buffers have mismatched lifecycles.

Approach: use native memory profilers, allocator statistics, leak detectors, or platform-appropriate tracing. Audit allocation/deallocation APIs and error paths in native libraries.

### Resource Leaks

Symptoms:

- Open file handles, sockets, connections, or GPU resources climb.
- Errors like "too many open files," connection pool exhaustion, or inability to create new resources.
- Heap does not necessarily rise proportionally.

Approach: track acquire/release, close on all exit paths, enforce timeouts, and verify ownership.

## 21. Cache Accumulation: Designing Bounds

A cache needs explicit bounds across one or more dimensions:

| Limit Type | Example | When Useful |
| --- | --- | --- |
| **Entry count** | Max 10,000 keys | Entries are relatively uniform in size |
| **Total bytes** | Max 256 MiB | Entry sizes vary |
| **Per tenant/user** | Limit 100 MiB per tenant | Prevents one tenant from monopolizing the cache |
| **TTL** | Entries expire after 15 minutes | Data has clear validity windows |
| **Idle timeout** | Evict entries unaccessed for an interval | Data shows temporal locality |
| **Admission policy** | Cache only keys likely to be reused | Avoids caching one-hit-wonder keys |

Beyond bounds, establish:

- Metrics for entry count, byte size, hit rate, and eviction rate.
- Full-cache policy: evict entries, reject caching, or fall back.
- Handling entries currently in use when eviction happens.
- Invalidation when source data changes.
- Testing with high key cardinality and abnormal payloads.

### High Hit Rate Does Not Prove a Cache Is Safe

A cache can achieve a great hit rate while still growing memory without bound. Hit rate measures the fraction of lookups finding an entry; it does not measure total capacity or entry age. Evaluate hit rate alongside byte size, entry count, and evictions.

## 22. Controlling Backlogs and Concurrency

A system can allocate many temporary objects simply because too many requests execute simultaneously. If each request holds 2 MiB and 500 run concurrently, per-request data alone requires roughly 1,000 MiB before overhead.

This is not necessarily a leak; it may be **concurrency exceeding capacity**.

Measures:

- Limit maximum concurrent requests/jobs.
- Use bounded queues and backpressure.
- Cap payload sizes.
- Set timeouts and cancel unneeded work.
- Stream large data rather than buffering everything in RAM.
- Avoid creating unnecessary duplicate payload copies.
- Choose appropriate batch sizes and free batches after processing.

When concurrency drops, per-request memory should drop accordingly. If not, inspect remaining references or caches retaining data after requests finish.

## 23. Prevention Through Lifecycle Design

Several principles reduce both leaks and retention:

1. **Clear ownership:** every resource has an owner responsible for closing/freeing.
2. **Clear scope:** temporary data is bound to a request, transaction, task, or component with a defined end point.
3. **Structured cleanup:** cover success, error, timeout, cancellation, and exception paths.
4. **Bound retaining structures:** caches, queues, registries, histories, and pools need caps/TTL/eviction.
5. **Avoid unnecessary long-lived references:** do not let callbacks or listeners hold object graphs after components end.
6. **Minimize captures:** callbacks should retain only needed fields, not entire large contexts.
7. **Manage thread-locals:** reset context after each task in thread pools.
8. **Track off-heap resources:** files, sockets, native buffers, GPUs, and connections.
9. **Design backpressure:** prevent producers from generating work infinitely faster than processing capacity.
10. **Repeated lifecycle testing:** create, use, close, and repeat components/requests many times to catch rising baselines.

## 24. Applied Scenario: Image Processing Service

A service receives images, generates thumbnails, and saves results. After several hours, RSS climbs from 500 MiB to 4 GiB even though current request rate is modest.

### Different Hypotheses

| Hypothesis | Evidence to Look For | Remediation |
| --- | --- | --- |
| Unbounded image cache | Cache entries/bytes rise with total images processed | Set byte cap, TTL, eviction, and normalize keys |
| Listener retaining request context | Heap snapshot shows path from event registry to images/requests | Unsubscribe after task, shrink closure captures |
| Queue backlog | Queue depth/message age climbing | Bounded queue, backpressure, scale consumers appropriately |
| Native image buffer leak | RSS grows while managed heap is flat; live native allocations climb | Audit buffer release and image library APIs |
| Thread-local retaining old images | Each worker keeps context/buffer post-request | Reset TLS and trim worker caches |
| Allocator retaining pages | Object counts drop while RSS stays high | Inspect allocator stats, fragmentation, and trim options |

### Investigation Steps

1. Correlate RSS and heap metrics with request rate, concurrency, queue depth, and cache size.
2. Pause load and wait for current tasks to finish.
3. Capture heap snapshots and compare image object/buffer counts.
4. If heap does not explain RSS, measure native allocations and memory mappings.
5. Inspect caches, listeners, thread-locals, and per-worker pools.
6. Run repeated load cycles to see if the baseline rises each iteration.
7. Fix the true retention or allocation source; rerun the same workload to confirm.

Do not simply increase memory limits before understanding the root cause. Raising limits delays failure yet does not fix leaks, unbounded caches, or uncontrolled backlogs.

## 25. Diagnostic Checklist

- [ ] Identify which metric is growing: heap used, committed, RSS, private bytes, native memory, or GPU memory.
- [ ] Record concurrency, request rate, session count, and queue depth at the same time.
- [ ] Compare memory after workload stops and tasks finish.
- [ ] Check cache entry count, byte size, TTL, eviction, and key cardinality.
- [ ] Check queues/backlogs and concurrency limits.
- [ ] Look for uncanceled global/static registries, listeners, subscriptions, timers, and callbacks.
- [ ] Check thread-local contexts and long-lived worker pools.
- [ ] Check whether object pools and arenas retain excessive idle memory.
- [ ] Compare heap snapshots; inspect retained size, dominators, and paths from GC roots.
- [ ] Measure native allocations if managed heap does not explain RSS.
- [ ] Monitor file handles, sockets, connections, and device resources.
- [ ] Check allocator retention and fragmentation before concluding a leak from RSS.
- [ ] Repeat the workload after fixing to verify a stable baseline.

## 26. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Rising memory definitely means a memory leak." | Could be working set, cache, queue, concurrency, allocator retention, or fragmentation. |
| "With a garbage collector, leaks are impossible." | Reachable yet unneeded objects still stay retained. |
| "Once an object is unused, GC reclaims it immediately." | GC runs on schedules and reachability rules; reclamation is not necessarily instant. |
| "Reference cycles always cause leaks." | Tracing collectors can reclaim cycles no longer reachable from roots. |
| "A cache with a high hit rate is a good cache." | Capacity, cardinality, age, and eviction must also be controlled beyond hit rate. |
| "Deleting an entry makes RSS drop immediately." | Allocator/OS may hold pages for reuse; RSS does not directly reflect live objects. |
| "Stable heap means stable process memory." | Native allocations, stacks, mappings, and GPU memory can grow independently. |
| "Every object pool reduces memory." | Unbounded pools can retain massive object counts after peak load. |
| "Thread-local data disappears automatically after each request." | Thread pools reuse threads; TLS can retain context across requests unless reset. |
| "A growing queue is only a performance issue." | Unbounded backlogs retain payloads and can exhaust process memory. |
| "Increasing the memory limit fixes leaks." | It only buys time before hitting the limit if the retention source remains. |

## 27. Self-Check

**Question 1.** An object is no longer needed for business logic yet remains referenced from a global variable. Why hasn't the garbage collector reclaimed it?

**Question 2.** Two objects reference each other yet have no path from any GC root. With a tracing collector, do they necessarily leak?

**Question 3.** A cache has a 95% hit rate yet entry count keeps climbing steadily. Which metrics and policies should be checked?

**Question 4.** RSS increases while managed heap used stays steady. Which memory sources should be checked next?

**Question 5.** A worker thread handles a large request and then continues handling small requests. Why can thread-local context retain memory from the previous request?

**Question 6.** A queue carries large payloads and producers outpace consumers. Why can this cause memory exhaustion even though every message is eventually processed properly?

**Question 7.** After freeing objects, RSS remains high. Can you conclude the allocator is leaking?

**Question 8.** A pool retains a number of objects equal to peak concurrency. Which policies prevent holding excessive memory after burst load?

### Suggested Answers

1. Because the object remains **reachable** from a GC root; the collector cannot know the reference no longer holds business value.
2. **Not necessarily.** A tracing collector can reclaim the entire cyclic cluster if no path from roots remains.
3. Check entry count, total bytes, key cardinality, TTL, eviction rate, and enforce entry/byte bounds.
4. Native heap/allocations, thread stacks, memory mappings, shared/private pages, GPU/device memory, and allocator retention.
5. Thread pools reuse threads; if TLS is not reset, old contexts and their payloads/references stay alive for the worker's lifecycle.
6. Pending messages hold payloads and metadata; growing backlogs raise total retained memory even if every message is eventually processed.
7. **No.** The allocator may retain free pages for reuse; inspect live objects, allocator stats, private pages, and trim behavior.
8. Set max size/byte caps, flush or trim when load drops, reset objects before returning to pool, and monitor idle object counts.

## 28. Key Takeaways

When memory climbs, ask step by step:

1. **Which metric is rising?** Heap, RSS, native allocations, cache, queue, or resource count?
2. **Which data is being retained?** Live objects, idle blocks, pending payloads, or unclosed resources?
3. **Who is retaining it?** GC root, listener, callback, cache, thread-local, pool, or allocator?
4. **Why is it still kept?** Still needed for work, cache policy, missing cleanup, or ownership bug?
5. **When load drops, does the baseline return to stability?** If not, compare snapshots and metrics across multiple cycles.

Memory leaks, unintended retention, and cache accumulation can all drive memory up, yet require different diagnostic approaches. Leaks from missing releases need lifecycle path fixes; retention needs unneeded references removed; caches need bounds and eviction; backlogs need backpressure; allocator retention must be distinguished from live objects.

For **program and software runtimes in general**, understanding lifecycles and retention sources helps avoid misinterpreting a single RSS number, pinpoint root causes in reference graphs, design bounded caches, and sustain stable memory consumption under changing load.
