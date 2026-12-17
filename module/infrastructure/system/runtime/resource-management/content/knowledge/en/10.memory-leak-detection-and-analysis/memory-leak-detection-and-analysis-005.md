# Analyzing Leaks from Unbounded Caches, Maps, and Queues

Caches, maps, and queues are commonly used to speed up processing or decouple components. They are also common places where objects stay alive longer than intended. A cache without eviction can accumulate data by user count or distinct keys. A static map can retain entire request contexts, listeners, or stale results. An unbounded queue can keep accepting tasks when consumers are already saturated, leaving payloads and object graphs on the heap for longer and longer periods.

These phenomena can cause `OutOfMemoryError`, frequent GC runs, rising latency, and container OOM-kills. Not every long-lived object is a leak: a cache may retain data intentionally, and a queue may be absorbing a brief spike. You must determine what is holding the objects, why they are still held, for how long, and whether any bounds protect memory.

## 1. Identifying Retention and Memory Leaks

In Java, GC only reclaims objects when they are no longer reachable from GC roots. If a cache, map, or queue still holds a reference to an object, that object is ineligible for collection even when business code no longer needs it.

```text
GC Root
   |
   v
Static Cache / Registry / Queue
   |
   +--> Entry / Task
           |
           +--> Key / Payload / RequestContext
                         |
                         +--> List / Map / byte[] / String / Domain objects
```

A collection might have only a few thousand entries while each entry retains a large object graph. Therefore, entry count alone does not fully represent retained heap capacity.

### 1.1. Distinguishing the Phenomena

| Phenomenon | Signs | Interpretation |
| --- | --- | --- |
| Memory leak | Objects are no longer needed yet remain reachable and retained heap grows over time | Improper lifecycle or cleanup |
| Intentional cache growth | Cache grows with accessed data but has an explicit budget/eviction | Verify size stays within budget |
| Temporary backlog | Queue grows during a spike then drains as consumers catch up | May be normal behavior if latency and memory stay within limits |
| Capacity shortage | Valid data requiring retention exceeds the current budget | Increase capacity with justification or reduce demand |
| Allocation churn | Many objects are created and quickly become unreachable | High GC/CPU cost even when retained heap stays stable |

Do not conclude a leak from a single heap snapshot or from RSS not dropping immediately. Compare the post-GC live set, retained size, growth rate over time, and behavior after load stops.

### 1.2. Three Questions During Investigation

1. **Which objects are being retained?** Determine class, count, shallow size, and retained size.
2. **What is retaining them?** Trace the dominator tree and reference paths back to GC roots.
3. **Why are they still retained?** Inspect cache policy, map ownership, queue backlog, listeners, `ThreadLocal`s, and lifecycle.

Without answering the second question, increasing heap size or calling `System.gc()` usually only postpones the symptom.

## 2. Leaks from Unbounded Caches

Caches store results to avoid repeated computation or data access. However, if every new key is inserted with no removal policy, cache size grows with input cardinality.

Simple example:

```java
public final class UserProfileCache {
    private static final Map<String, UserProfile> CACHE = new ConcurrentHashMap<>();

    public static UserProfile get(String userId) {
        return CACHE.computeIfAbsent(userId, UserService::loadProfile);
    }
}
```

`ConcurrentHashMap` protects concurrent operations, but it does not limit entry count. If the system has millions of `userId` values or keys can be formed from arbitrary input, the cache can keep growing until the heap comes under pressure. Thread-safe does not mean memory-safe.

### 2.1. Key Cardinality and User-Controlled Data

Caches are often designed assuming keys have a small value set. That assumption breaks when keys include:

- Large numbers of user IDs, tenant IDs, or session IDs.
- Full URLs including query strings or random parameters.
- User-entered search terms or filters.
- Nearly unique tokens, timestamps, or request IDs.
- Combinations of multiple fields yielding high-cardinality keys.

If each request generates a new key, cache hit rates can be very low while memory keeps climbing. Before caching, evaluate cardinality, reusability, and value size. Avoid putting sensitive data or secret tokens into cache keys unnecessarily.

### 2.2. Values Can Retain Large Object Graphs

A cache value can indirectly hold many objects: result lists, byte arrays, images, deserialized responses, entity graphs, or request contexts. An entry consumes more than just the root key and value objects.

```text
Cache Map
  |
  +--> Entry
         |
         +--> Key: tenant + query
         |
         +--> Value: SearchResult
                    |
                    +--> List<ResultItem>
                    |       +--> metadata
                    |       +--> payload byte[]
                    +--> debug/request context
```

A cache storing `SearchResult` may inadvertently retain request headers, authentication contexts, or large payloads if the value references those objects. When designing a cache, store only the data needed for reuse; avoid retaining full request object graphs.

### 2.3. TTL Does Not Replace Capacity Bounds

TTL (time to live) limits how long an entry is considered valid. However, TTL does not always mean entries are deleted the instant they expire. Some caches only purge expired entries on access, during maintenance runs, or on periodic cleanup cycles.

If new keys arrive faster than cleanup runs, many expired entries can temporarily remain in internal structures. Therefore, pair TTL with maximum size or maximum weight and an appropriate maintenance mechanism.

TTL must also match data semantics. Too long a TTL increases retention; too short a TTL lowers hit rates and increases load on upstream databases or services.

### 2.4. Bounding by Entry Count May Not Be Enough

A `maximumSize` limit controls entry count, yet individual values can vary widely in size. A cache of 10,000 tiny entries differs dramatically from 10,000 entries holding multi-megabyte payloads each.

When value sizes vary, consider bounding by weight or estimated bytes. A weight estimator should account for major parts of the object graph and be calibrated with heap profiling. It does not need byte-level precision, but must be conservative enough to prevent budget overruns.

### 2.5. Caching Error Data and Negative Caching

Some systems cache not-found results or transient errors to reduce origin load. If error caches lack short TTLs or separate policies, a transient failure can persist and prolong incorrect serving behavior.

Negative caches must distinguish result types, expiration, and retryability. Do not store exception objects with large stack traces or entire request contexts in the cache when a small error code suffices.

## 3. Designing Budgeted Caches

Safe caches need explicit bounds and metrics to verify those bounds fit. A common policy combines maximum size/weight, expiry, and eviction.

### 3.1. Common Policies

| Policy | Meaning | Considerations |
| --- | --- | --- |
| Maximum size | Limits entry count | Does not reflect value size variance |
| Maximum weight | Limits total estimated weight | Requires a reasonable weight estimator |
| TTL / expire-after-write | Entries expire after time since write | Frequently updated data may still expire |
| Expire-after-access | Entries expire after time without access | Hot keys can live very long; max size is still needed |
| LRU | Evicts least recently accessed entries | May be suboptimal for scan workloads |
| LFU | Prefers keeping frequently accessed entries | Consider metadata cost and shifting patterns |
| Refresh | Refreshes entries before or after expiry | Bound refresh concurrency and handle errors |

No single policy fits every cache. Choose based on access patterns, recomputation cost, freshness requirements, and memory budget.

### 3.2. Bounded Entry-Count Cache Example

For a small, simple cache, LRU can be illustrated with `LinkedHashMap`:

```java
final class BoundedLruCache<K, V> {
    private static final int MAX_ENTRIES = 1_000;

    private final Map<K, V> entries = Collections.synchronizedMap(
            new LinkedHashMap<>(128, 0.75f, true) {
                @Override
                protected boolean removeEldestEntry(Map.Entry<K, V> eldest) {
                    return size() > MAX_ENTRIES;
                }
            });

    V get(K key) {
        return entries.get(key);
    }

    void put(K key, V value) {
        entries.put(key, value);
    }
}
```

This example illustrates entry bounding and access order, not a full production cache. `Collections.synchronizedMap` synchronizes individual operations; when iterating over the map, callers must synchronize on the map per the wrapper's contract. This approach does not provide TTL, weight limits, statistics, or efficient concurrent value loading.

For production applications, consider proven caching libraries configured with maximum size/weight, expiry, eviction, and statistics. Regardless of library choice, understand how long values are retained and how the cache behaves when full.

### 3.3. Caching Values with Closeable Resources

If a value is a file handle, socket, native buffer, or `AutoCloseable` object, eviction is not merely removing an entry from a map. The cache owner must define what closes the value on entry eviction, cache clear, and cache shutdown.

Do not close a value while a borrower is still using it. You may need leases/reference counting or design the cache to store only immutable, regenerable data. Avoid caching resources with complex lifecycles unless the benefit is substantial.

### 3.4. Avoid Caches Retaining Themselves or Unnecessary Owners

A value can reference back to the cache, a service, or a class loader. Even if a key is evicted, circular references or other registries can keep the object graph alive. Use a heap dump to trace GC roots and identify the actual retention paths rather than looking only at cache entry counts.

## 4. Leaks from Maps and Registries

A map is a storage structure, not a lifecycle policy. `HashMap`, `ConcurrentHashMap`, and `Collections.synchronizedMap` all retain keys and values until entries are removed/cleared or the map itself becomes unreachable. Switching to a thread-safe map does not solve retention on its own.

### 4.1. Static Maps and Singleton Registries

Static maps typically stay alive for the lifetime of the class loader or application:

```java
public final class RequestRegistry {
    private static final Map<String, RequestContext> ACTIVE = new ConcurrentHashMap<>();

    public static void register(String id, RequestContext context) {
        ACTIVE.put(id, context);
    }
}
```

Without an unregistration step on every completion path, the map retains `RequestContext` and its object graph. Success, error, timeout, and cancellation paths must all go through corresponding cleanup.

A safer pattern registers and removes within the same lifecycle:

```java
ACTIVE.put(id, context);
try {
    process(context);
} finally {
    ACTIVE.remove(id);
}
```

This pattern only applies to synchronous work. For asynchronous tasks, remove only when the task genuinely finishes or stops accessing the context; do not remove early while leaving the task using unmanaged data.

### 4.2. Nested Maps and Collections Inside Values

A map can hold ever-growing collections:

```java
Map<String, List<Event>> eventsByTenant = new ConcurrentHashMap<>();

void record(String tenantId, Event event) {
    eventsByTenant.computeIfAbsent(
            tenantId, ignored -> new ArrayList<>()).add(event);
}
```

Even if tenant count is stable, the event list inside each value can still grow unboundedly. Decide what data must be kept, the maximum count, retention period, and an archive/flush/remove mechanism.

If only aggregated figures are needed, store counters or aggregates instead of keeping all event objects. If history is needed, move data to durable storage with a retention policy rather than keeping everything in the heap.

### 4.3. High-Cardinality or Unnormalized Keys

Maps can bloat from keys differing only by case, whitespace, parameter order, or random values. Normalize keys according to business semantics before storing. Do not strip meaningful parts of keys just to reduce count; normalization must preserve correctness.

Keys coming from external input should be checked for size and format. Avoid using large raw payloads as keys because the map keeps those strings or byte arrays alive long-term.

### 4.4. Listener, Callback, and Subscription Registries

Listener registries hold references to listeners; listeners can in turn hold controllers, UI/sessions, services, or class loaders. If a subscriber ends without unregistering, the entire graph can stay retained.

Registration contracts should return a closeable handle:

```java
try (Subscription subscription = eventBus.subscribe(listener)) {
    runSession();
}
```

When the scope exits, the subscription removes the listener from the registry. If a subscription outlives a session, give it a dedicated owner and clear close point. Weak listeners may suit some cases, but they do not replace unregister contracts when the system must guarantee a listener stays alive while registered.

### 4.5. WeakHashMap Is Not an Automatic Fix

`WeakHashMap` uses weak references for keys so entries can be removed when keys are no longer strongly referenced elsewhere. However, values are still strongly referenced. If a value references back to its key, the key remains reachable via `map -> value -> key`, so the entry does not vanish as expected.

Weak keys can also be reclaimed at any time once no strong references remain; this is unsuitable when the application needs entries to persist until a specific business point. Use weak maps for metadata tied to an object's lifetime when semantics match, not to replace cache maximum size or TTL.

## 5. Leaks from Unbounded Queues

Unbounded queues let producers keep adding tasks even when consumers cannot keep up. When the average arrival rate exceeds the completion rate, a backlog builds. Each queue item retains tasks, payloads, closures, contexts, and any objects they reference.

```text
Producer rate > Consumer rate
          |
          v
     Unbounded Queue
     [task][task][task][task][task] ---> Consumer
          |
          +--> payload, request context, byte[], String, result graph
          |
          +--> retained heap grows with backlog
```

A queue may not increase objects allocated per second, yet it extends the lifetime of tasks and payloads. Once the backlog grows large enough, the heap fills with unprocessed work.

### 5.1. Default Unbounded Queues

Some executor factory APIs use unbounded queues. For example, `Executors.newFixedThreadPool(n)` uses a fixed worker count with an unbounded queue. If tasks arrive faster than they complete, queued tasks can grow without bound.

`LinkedBlockingQueue` constructed with the default constructor has a very large maximum capacity (`Integer.MAX_VALUE`), so operationally it behaves as an unbounded queue. The queue can exhaust the heap long before hitting that theoretical capacity limit.

### 5.2. Tasks Retaining Large Payloads

A task can capture data through a lambda or anonymous class:

```java
byte[] payload = loadLargePayload();
executor.execute(() -> process(payload));
```

If the task sits in the queue for a long time, `payload` stays reachable through the closure. If each task captures a request context, parsed JSON, or result lists, total retained heap can climb rapidly.

Consider spilling large payloads to temporary/durable storage and passing only a small reference or identifier; however, off-heap storage also needs a budget, TTL, and cleanup. Do not move the problem from heap to disk while ignoring data lifecycle.

### 5.3. Backlogs Can Create Overload Feedback Loops

When queues grow long, old tasks miss their deadlines yet still execute. They may call downstream services, time out, and retry, adding even more load. The slower consumers get, the longer the queue grows; the more retries run, the less useful processing capacity remains.

Expired tasks should be dropped or canceled per appropriate semantics. Retries need bounded attempt counts, backoff, and jitter. Do not retry work whose deadline has passed or that no longer holds value for the caller.

## 6. Quantifying Queue Growth and Wait Time

Little's Law relates average work in the system, arrival rate, and time spent in the system:

\[
L = \lambda \times W
\]

Where:

- `L`: average number of work items in the system.
- `λ`: average arrival rate (tasks/second).
- `W`: average time a task spends in the system (seconds).

For example, if the system receives 200 tasks/second and each task takes an average of 0.5 seconds from arrival to completion, the average tasks in the system is around 100. If wait time climbs to 5 seconds while arrival rate stays the same, average tasks in the system can grow to around 1,000.

Little's Law describes a stable system under appropriate assumptions; when arrival rate persistently exceeds service rate, the queue has no steady state and the backlog grows continuously. This signals a need for backpressure or load shedding, not simply expanding queue capacity.

### 6.1. Estimating Queue Memory

An approximate model:

\[
M_{queue} \approx N_{queued} \times M_{retained/task}
\]

`M_retained/task` must include the task object, closure, payload, and any object graph retained exclusively through the task. If tasks share a common payload, do not double-count that shared object as if each task held an independent copy. Heap dumps help establish the actual retained graph.

Bounding a queue by element count may not suffice if payload sizes vary widely. For tasks with large payloads, bound by total bytes or use a semaphore/budget for retained data volume.

## 7. Bounded Queues and Backpressure

A bounded queue caps how many elements can wait. When full, producers must wait, reject, run the task on the calling thread, or apply another policy. This provides a control point to stop backlogs from growing indefinitely.

### 7.1. Bounded Executor Example

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        8,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.AbortPolicy());
```

The example has 4 core workers, up to 8 workers, and a queue bounded at 200 tasks. When the queue is full and the executor has reached maximum pool size, `AbortPolicy` throws `RejectedExecutionException`. The caller must handle rejections via overload responses, bounded retries, or offloading to a durable queue with its own budget.

Do not copy these numbers as default configuration. Choose worker counts based on workload type and available CPU; choose queue capacity based on memory per task, acceptable wait time, and expected bursts.

### 7.2. Rejection Policies

| Policy | Behavior | Risk / Use Case |
| --- | --- | --- |
| `AbortPolicy` | Throws `RejectedExecutionException` | Caller must handle explicitly; good when signaling overload |
| `CallerRunsPolicy` | Calling thread executes the task | Creates natural backpressure but can stall request threads or event loops |
| `DiscardPolicy` | Drops the new task | Only suitable for droppable work with metrics/alerts |
| `DiscardOldestPolicy` | Drops the head of the queue then retries submitting the new task | May discard important work; requires clear semantics |

Do not pick a discard policy if tasks carry side effects or mandatory business obligations. For critical events, use a durable queue or appropriate acknowledgement mechanisms.

### 7.3. Backpressure at the API Layer

When queues approach capacity, a service can:

- Slow request acceptance rate.
- Reject early with an appropriate overload status code.
- Limit concurrency per tenant or work type.
- Pause producers or shrink batch sizes.
- Route tasks into a durable queue with quotas and retention policies.
- Shed optional work to protect high-priority operations.

Backpressure aligns arrival rate with consumption capacity. Increasing queue capacity only delays hitting full capacity if long-term arrival rate still exceeds processing rate.

## 8. Managing Task Lifecycle in Queues

Queues need more than element bounds; they also need management of task age and state.

### 8.1. Deadlines and Timeouts

Each task should have a deadline or maximum lifetime aligned with business goals. Consumers should verify a task is still valid before starting expensive work. Expired tasks can be dropped or marked timed-out per semantics.

Do not use timeouts to silently drop tasks requiring guaranteed execution. Record terminal status, release payloads/resources, and notify the caller appropriately.

### 8.2. Cancellation and Removing Tasks from Queues

Canceling a `Future` does not always remove the corresponding task from the queue immediately. With `ThreadPoolExecutor`, calling `remove()` or `purge()` may be needed where appropriate, though overhead and races with executing tasks must be evaluated.

If a task has already been dequeued and is running, cancellation must propagate to underlying I/O or child operations. Resources are only freed once no code continues using them.

### 8.3. Unbounded Retries

Retry queues can become their own source of retention. A failing task re-enqueued indefinitely can retain payloads, exceptions, and contexts long-term. Enforce maximum attempts, backoff, jitter, deadlines, and a dead-letter policy. If errors are permanent (e.g., invalid input), retrying only inflates the queue.

### 8.4. Draining Queues on Shutdown

When an application stops, decide whether pending tasks should be completed, persisted durably, or discarded. Do not leave queues retaining objects after executors and components stop with no responsible owner.

Shutdown should stop accepting new tasks, drain within an allowed deadline, cancel or offload remaining tasks per policy, and release associated payloads and resources.

## 9. Maps, Caches, and Queues Can Combine to Leak

A single request can pass through multiple retaining structures:

```text
Request
  |
  +--> Cache key/value
  |
  +--> Registry map (requestId -> context)
  |
  +--> Work queue (task captures context)
  |
  +--> Retry queue (failure captures payload/exception)
```

Even if the registry removes `requestId`, tasks in queues or caches can still hold the context. Conversely, a task finishing while the map fails to remove its entry also retains data. Trace the full object graph and owners rather than fixing only the first collection you spot.

### 9.1. Retention Chain Example

An API receives a request, stores its context in a map, and enqueues a task. The task calls the DB; on error it gets added to a retry queue. When a retry succeeds, code removes the context from the map, yet an older retry entry still retains the task and payload. Data cannot be reclaimed by GC until that retry entry is processed or evicted.

Define explicit task states and ownership handoffs across queues, workers, retry stores, and registries. Each transition must have rules to remove from the previous structure and release data no longer needed.

### 9.2. Do Not Store Entire Requests in Caches

Caches should only store reusable results. Avoid caching service/request objects referencing full contexts, security principals, servlet requests, response buffers, or sessions. Convert to small, immutable DTOs with predictable sizes.

## 10. Detecting Leaks with Metrics

Metrics show which collections are growing and under what conditions. No single metric alone proves a leak.

| Component | Metrics to Track | Signs Requiring Investigation |
| --- | --- | --- |
| Cache | Entry count, estimated weight, hit/miss, eviction, load latency, expiry | Entries/weight climb continuously, no eviction occurs, or low hit rate |
| Map/registry | Size, insert/remove rate, entry age, entries by state | Completed entries are not removed |
| Queue | Depth, oldest task age, enqueue/dequeue rate, rejected count | Depth and oldest age climb continuously |
| Executor | Active threads, pool size, completed tasks, queue size, task duration | Workers saturated and completion rate lags submission rate |
| Heap | Used after GC, live set, allocation rate, GC CPU/pause | Live set rises across cycles or high churn |
| Latency | p50/p95/p99, timeouts, errors, rejections | Tail latency rises alongside backlog or pool wait |
| Container | RSS, working set, memory limit, OOM events | RSS rises even when heap used is stable |

Track both counts and ages. A queue depth of 500 may be normal if tasks drain rapidly; a queue depth of 100 with 10-minute-old tasks can be far more serious.

### 10.1. Trend-Based Alerts

Useful alerts can be based on:

- Cache weight staying near maximum over a sustained window.
- Map registries holding entries older than SLA.
- Queue oldest age exceeding deadline.
- Enqueue rate persistently exceeding completion rate.
- Post-GC heap live set climbing across multiple windows.
- RSS approaching memory limits without explanation from native/heap budgets.

Calibrate thresholds against normal load and SLOs. Avoid alerting solely because a queue is non-empty or a cache hits a high percentage in a single sample.

## 11. Heap Dump Analysis and Finding GC Roots

When metrics reveal abnormal retention, heap dumps help identify which objects remain alive and which collections retain them.

### 11.1. Histogram

Histograms report instance counts and shallow heap by class. Common classes to watch:

- `java.util.HashMap$Node` or corresponding collection nodes.
- `java.util.concurrent.ConcurrentHashMap$Node`.
- `java.util.ArrayList` and `java.lang.Object[]`.
- Tasks, Futures, Runnables, or lambda-generated classes.
- `byte[]`, `char[]`, `String`, and domain objects.

Histograms locate growing object types, though they do not fully reveal what holds them.

### 11.2. Dominator Tree and Retained Size

The Dominator Tree finds objects dominating the object graph. A static map can dominate millions of entries and payloads. Retained size estimates how much heap can be reclaimed if the dominator object is no longer held.

In Eclipse MAT, inspect:

1. Histogram to locate classes with high counts or shallow heap.
2. Dominator Tree to find collections retaining high heap.
3. Paths to GC Roots to identify static fields, threads, queues, or owners holding the collection.
4. Group by class/package to separate payloads from collection structures.
5. Compare two heap dumps across time to see which object graphs grew.

### 11.3. JFR to Find Object Allocation Sites

Heap dumps show objects alive at capture time. JFR allocation events help locate call sites creating objects and allocation rates. Combine both sources to answer both "which objects stay alive" and "which code creates them."

If queues hold tasks, JFR can show which endpoint creates tasks/payloads. If caches bloat from high key cardinality, trace key construction and cache load paths. If maps hold listeners, locate where registration happens and where unregistration belongs.

## 12. Repeatable Investigation Workflow

A practical workflow:

1. **Record baseline:** heap live set, cache size/weight, map sizes, queue depth, oldest task age, RSS, and throughput.
2. **Apply representative load:** keep arrival rate, payloads, key cardinality, and dependency latency steady.
3. **Observe trends:** which collections grow, do they scale with request count or time, and do they drop after load stops?
4. **Capture heap dumps:** take dumps during anomalous growth and after draining/stabilizing if possible.
5. **Find dominators:** identify caches/maps/queues or roots holding large retained heap.
6. **Trace owners:** find code adding entries/tasks and code responsible for removing/evicting/completing them.
7. **Reproduce error branches:** success, exception, timeout, cancellation, retry, and shutdown.
8. **Fix policies:** bound size/weight, TTL, queue capacity, deadlines, or cleanup.
9. **Re-measure:** compare live set, retained size, queue age, eviction, throughput, and p95/p99.
10. **Monitor soak test:** confirm counts and memory stabilize across multiple load cycles.

Do not capture heap dumps too frequently in production without assessing impact. Heap dumps can cause pauses, heavy I/O, require disk space, and contain sensitive data. Protect dump files like production data.

## 13. Investigation Example: Continuously Growing Cache

Suppose after each load burst, post-GC heap used fails to return to baseline. Dashboards show cache entry counts growing with request count while hit rate is low. A heap dump identifies a `ConcurrentHashMap` dominating numerous `String` keys and `Profile` values.

Verification steps:

1. Check whether keys contain request IDs or random parameters.
2. Check whether the cache has maximum size/weight and TTL.
3. Check whether values retain sessions or request contexts.
4. Measure unique key counts, hit/miss ratios, and estimated weight.
5. Verify whether caching is even beneficial for this access pattern.

Fixes may include normalizing keys, dropping unneeded variable fields, storing small DTOs, setting an appropriate maximum weight and TTL, or removing the cache if data is rarely reused. After fixing, run a soak test and verify entry counts/retained heap plateau.

## 14. Investigation Example: Queue Backlog

Suppose an executor has 8 workers, yet the queue grows from a few hundred to tens of thousands of tasks. A heap dump shows each task holding a JSON payload and request context. p99 latency climbs, and old tasks pass their deadlines yet still run.

Investigation:

1. Compare enqueue rate and completion rate.
2. Check whether workers are CPU-saturated, I/O-blocked, or waiting on locks.
3. Measure task duration and oldest task age.
4. Calculate average retained bytes per task.
5. Check whether downstream dependencies are connection-limited or latency-degraded.
6. Check whether retries generate tasks faster than consumers process them.

Fixes typically include bounded queues, admission control, deadlines, bounded retries, and shrinking captured payloads. If long-term backlog storage is needed, move to a durable queue with retention and quotas; do not hold every task in the heap.

## 15. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| `ConcurrentHashMap` cannot leak | It is thread-safe, yet retains entries indefinitely without removal/eviction |
| TTL guarantees entries vanish right on time | Cleanup can be lazy or periodic; understand semantics and add size/weight bounds |
| High cache hit rate is always good | A cache may retain too much data or oversized values |
| Stable map size means stable heap | Value graphs or nested collections inside maps can still grow |
| Large queues only make requests wait longer | Queues retain tasks, payloads, and object graphs in heap |
| Adding workers always clears queues | Downstream or CPU may already be saturated; extra workers can worsen contention |
| Calling `System.gc()` clears old caches | References inside caches/maps/queues keep objects reachable |
| `WeakHashMap` automatically fixes all cache leaks | Values can back-reference keys; weak semantics do not replace budgets |
| Low queue depth is always good | Also check oldest task age, throughput, and spike tolerance |

## 16. Practical Guidelines

- Every cache must have appropriate size or weight limits, expiry, and eviction policies.
- Evaluate cardinality and object graph size before caching keys/values.
- Do not cache requests/sessions/contexts or complex-lifecycle resources without clear ownership.
- Every map/registry must have remove/unregister calls invoked on success, failure, timeout, and cancellation paths.
- Bound collections inside maps; stable key counts do not guarantee values will not grow.
- Use bounded queues for in-heap tasks and size capacity by memory/task and deadlines.
- Monitor enqueue/dequeue rates, queue depth, oldest age, and rejected counts.
- Apply backpressure, deadlines, and retry limits; prevent unbounded backlogs and retries.
- Distinguish valid cache retention, temporary backlogs, allocation churn, and true leaks.
- Use heap dumps, MAT dominator trees/GC roots, and JFR allocations to find both retainers and creators.
- Re-measure with a soak test after fixing to confirm live set and collection sizes stabilize.

Caches, maps, and queues are only safe when data lifecycles are managed alongside storage structures. Caches need budgets and eviction; maps/registries need removal on every exit path; queues need capacity bounds, deadlines, and backpressure. By tracking counts, data age, retained heap, and insert/remove rates—and tracing GC roots to the retaining owner—you can distinguish leaks from intentional retention and fix the actual source of heap growth.
