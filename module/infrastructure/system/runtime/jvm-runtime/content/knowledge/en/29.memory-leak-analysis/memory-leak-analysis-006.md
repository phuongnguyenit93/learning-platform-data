# Leaks from Caches, Collections, Listeners, and Static References

## Lesson Objectives

After this lesson, you will be able to:

- Explain why caches, collections, listener registries, and static fields can keep objects alive longer than their expected lifecycle.
- Distinguish memory leaks, allocation churn, legitimate cache growth, and backlogs caused by slow processing.
- Trace reference paths from GC roots to identify the component owning the object graph.
- Recognize unbounded caches, growing key cardinality, expired entries not yet removed, and values holding back-references to keys.
- Detect collections accumulating data due to missing remove, clear, eviction, or capacity bounds.
- Analyze listeners, callbacks, lambdas, and subscriptions retaining enclosing objects or request contexts.
- Understand how static fields, singletons, `ThreadLocal`, and class loaders can extend object lifetimes.
- Design explicit cleanup using `close`/unregister, bounded queues, eviction, and lifecycle ownership.
- Use heap dumps, Eclipse MAT, JFR, and runtime metrics to verify leaks.
- Validate fix effectiveness across equivalent workloads and multiple snapshots.

## 1. What Is a Memory Leak in Java?

In Java, the garbage collector reclaims objects that are no longer reachable under JVM reachability rules. Thus, a memory leak usually occurs when an application still holds strong references to objects that are no longer needed from a business standpoint.

An object may no longer be used by any request, yet remain inside a cache, collection, listener registry, static field, or task queue. GC sees a reference path from a GC root to the object and must keep it alive.

Example:

```text
GC Root
  |
  v
ApplicationContext
  |
  v
GlobalCache
  |
  v
Map
  |
  +----> Entry 1 ----> Payload
  +----> Entry 2 ----> Payload
  +----> Entry 3 ----> Payload
```

If entries are never removed, the object graph keeps growing. The problem lies in the cache's ownership/lifecycle policy, not GC forgetting to collect objects.

### 1.1. Leaks Differ from Allocation Churn

- **Memory leak/retention:** objects are no longer needed yet remain reachable; the live set or retained heap grows over time.
- **Allocation churn:** objects are created rapidly and collected rapidly; allocation rate is high while post-GC live set can stay stable.
- **Legitimate growth:** data grows with workload or cache warm-up and then stabilizes within design bounds.
- **Backlog growth:** queues accumulate tasks because producer rate exceeds consumer rate; this can be a capacity/throughput issue and can also lead to OOM.

A high pre-GC heap used does not by itself prove a leak. Inspect post-GC heap, the retained object graph, growth rate, and expected lifetime.

### 1.2. Questions to Answer

When suspecting a memory leak from caches, collections, listeners, or static references, ask:

1. Which objects are occupying heap?
2. Which component holds the reference?
3. Which reference path connects the object to a GC root?
4. Is the object still used by business logic?
5. Which lifecycle should have called remove, clear, unregister, or close?
6. Are there bounds on size/weight/TTL/queue capacity?
7. After cleanup, does retained heap shrink or stabilize under an equivalent workload?

## 2. How Can a Cache Become a Memory Leak?

Caches hold objects to speed up access. This is intentional behavior, but a cache must have an ownership policy and appropriate bounds.

### 2.1. Unbounded Caches

Simple example:

```java
public final class UserCache {
    private static final Map<String, UserProfile> CACHE =
            new ConcurrentHashMap<>();

    public static UserProfile getOrLoad(String userId) {
        return CACHE.computeIfAbsent(userId, UserRepository::load);
    }
}
```

Every new `userId` can create an entry. If `userId` has very high cardinality and is never removed, the cache retains every `UserProfile` until the class loader or process terminates.

Symptoms:

- Entry count grows continuously.
- Key cardinality grows with requests or tenants.
- The cache's retained heap grows after each workload cycle.
- There is no eviction, TTL, or explicit invalidation.
- Some entries belong to users/sessions that are no longer active.

`ConcurrentHashMap` ensures concurrency for map operations; it does not bound capacity or expire entries automatically.

### 2.2. TTL Does Not Mean Immediate Removal

TTL (time to live) describes how long an entry is considered valid. How a cache enforces expiry depends on the library and configuration.

Some caches only evict expired entries during access operations, maintenance passes, or periodic cleanup. Thus, entries that have expired by wall-clock time can continue occupying memory until cleanup runs.

Distinguish:

- **Logical expiration:** the entry is no longer returned as valid data.
- **Physical removal:** the entry and reference to the value are removed from the storage structure.
- **Reclamation:** GC collects the object when no other strong references remain.

An entry can be logically expired yet not physically removed. If the cache lacks proper maintenance or subsequent accesses, retained heap can stay high.

### 2.3. Expire-After-Access Can Keep Entries Alive Longer Than Expected

With an expire-after-access policy, every read refreshes the expiration timer. Rarely used entries expire, while frequently accessed entries can persist for a very long time.

This may be correct behavior if the entry is genuinely active. However, if the value holds session/request data that is no longer needed, repeated reads can mask a lifecycle bug.

Choose the policy based on business requirements:

- Expire-after-write if data must expire a fixed duration after being written.
- Expire-after-access if data remains useful while actively accessed.
- Maximum size/weight to guarantee memory bounds.
- Explicit invalidation when an entity or session terminates.

TTL alone does not replace maximum size when the rate of new key insertion is high.

### 2.4. Entry Count Bounds vs. Weight Bounds

Maximum entry count limits only the number of entries. If value sizes vary widely, a cache of 10,000 entries can still hold multiple GiB.

Weight-based eviction computes an estimated weight per entry, such as payload bytes or business cost. Weights must be computed consistently and updated properly when values change.

| Policy | What It Protects | Limitation |
|---|---|---|
| Maximum entry count | Number of entries | Does not reflect value sizes |
| Maximum weight | Total estimated weight | Weight function may be inaccurate |
| TTL/expire-after-write | Entry age | Continuous new keys can still create huge entry counts within the TTL window |
| Expire-after-access | Recently unused entries | Frequent reads extend lifetime |
| Explicit invalidation | Business lifecycle | Every termination branch must invoke invalidation |
| Admission policy | Avoids caching low-value data | Requires understanding workload and hit ratio |

A safe cache typically requires more than one policy, such as maximum weight combined with expiry and explicit invalidation.

### 2.5. Values Can Hold Large Object Graphs

An entry may have a short key while its value holds:

- Large response bodies or byte arrays.
- Entity graphs with many relationships.
- Request contexts or security principals.
- Session state.
- Class metadata, reflection objects, or callbacks.
- Objects with back-references to services/containers.

Inspect the retained size of values, not just entry counts. A single large entry can retain a graph far larger than the cache node's shallow size.

### 2.6. Cache Keys and Values Can Form Reference Cycles

Object graphs can contain reference cycles:

```text
Cache
  |
  v
Entry
  |       ^
  v       |
Value ----+
```

A cycle is not a leak by itself. If the entire cycle is no longer reachable from any GC root, GC can still reclaim it. A leak occurs when a root or long-lived owner still holds a path into the cycle.

## 3. Collections Accumulating Data Unexpectedly

Collections are common storage structures and also places where retention is easily overlooked.

### 3.1. Lists Used as Unbounded Histories

```java
public final class RequestHistory {
    private final List<RequestRecord> records = new ArrayList<>();

    public void record(RequestRecord record) {
        records.add(record);
    }
}
```

If records are only appended with no bound or retention policy, the list grows with request count. Each `RequestRecord` may hold payloads, headers, user contexts, or exception stacks.

Handling depends on requirements:

- Cap recent records with a ring buffer or bounded deque.
- Persist long-term history to out-of-process storage.
- Evict records by time or status.
- Store only essential fields rather than retaining the original request object.

Do not delete records currently used by consumers; determine concurrency and ownership first.

### 3.2. Maps Holding High-Cardinality Keys

Maps can grow continuously when keys are:

- Request IDs or trace IDs.
- User/session IDs that are not expired.
- URLs containing variable query/path segments.
- User-created tenant IDs.
- Cache keys containing timestamps or random suffixes.
- `Class` or `Method` objects created from different class loaders.

Track new keys per minute, current size, removal rate, and age distribution. High key cardinality is not automatically a bug if data has a clear lifecycle; the problem is unbounded or uncleaned data.

### 3.3. Unbounded Queues

Queues hold references to every pending task. A `Runnable` can capture requests, payloads, response callbacks, and service objects.

```java
ExecutorService executor = new ThreadPoolExecutor(
        8, 8,
        0L, TimeUnit.MILLISECONDS,
        new LinkedBlockingQueue<>()
);
```

`LinkedBlockingQueue` without a capacity argument in this constructor has a practically huge capacity. If producers continuously submit faster than consumers process, the queue can retain hundreds of thousands of tasks.

Consequences:

- Retained heap grows with the backlog.
- Old tasks execute too late with stale data.
- Latency increases due to queueing delay.
- OOM occurs before workers can catch up.
- Shutdown struggles to finish because the queue holds many tasks.

Use bounded queues, rejection/backpressure policies, timeouts, cancellation, or appropriate concurrency limits. Rejection policies must align with business semantics; do not silently drop mandatory tasks.

### 3.4. Collections Cleared Yet Objects Remain Alive

Calling `clear()` removes references from that collection, but objects can remain reachable through:

- Another collection.
- Static fields or singletons.
- `ThreadLocal`.
- Listener registries.
- In-flight tasks.
- Live local variables on stack frames.
- Caches or framework registries.

If retained heap does not drop after `clear()`, inspect all retaining paths rather than assuming `clear()` failed.

### 3.5. Sublists and Views Can Retain Backing Collections

A view such as `subList()` can hold a reference to the backing list. Retaining a small slice of a list long-term can keep the backing array or larger structure reachable, depending on implementation/runtime.

If you need to retain a slice independently, make an appropriate copy instead of holding a view after the backing collection's lifecycle has ended. Verify memory behavior for your actual implementation.

### 3.6. Map Keys and Values Referencing Each Other

A map holds strong references to keys and values. If a value points back to the key, using weak keys in another structure or dropping an external reference may be insufficient if another strong path remains.

When analyzing collections, inspect keys, values, entry nodes, wrappers, and the object graphs they capture.

## 4. Listeners, Callbacks, and Event Registries

Listeners often register with components that outlive the registering object. If unregistering is forgotten, the registry holds the listener and the listener can retain the subscriber's entire object graph.

### 4.1. Strong Listener Registries

```java
public final class EventBus {
    private final List<EventListener> listeners = new ArrayList<>();

    public void register(EventListener listener) {
        listeners.add(listener);
    }

    public void publish(Event event) {
        for (EventListener listener : listeners) {
            listener.onEvent(event);
        }
    }
}
```

If a subscriber ends its lifecycle without calling unregister, `EventBus` keeps holding the listener. The listener can retain the enclosing service, UI model, session, or request state.

A listener registry needs an unregister API and a clear ownership convention. Registration and unregistration should live within the same lifecycle.

### 4.2. Subscription Handles with AutoCloseable

One pattern that makes cleanup explicit is returning a handle:

```java
public final class EventBus {
    private final Set<EventListener> listeners =
            ConcurrentHashMap.newKeySet();

    public AutoCloseable subscribe(EventListener listener) {
        listeners.add(listener);
        return () -> listeners.remove(listener);
    }

    public void publish(Event event) {
        for (EventListener listener : listeners) {
            listener.onEvent(event);
        }
    }
}
```

The subscriber can manage the handle:

```java
try (AutoCloseable subscription = eventBus.subscribe(this::onEvent)) {
    runComponentLifecycle();
}
```

When the scope ends, `close()` unregisters the listener. In long-lived components, store the handle as a field and close it in `stop()`/`close()`.

This condensed example should handle exceptions per the real API; if `close()` can throw a checked exception, callers must handle it properly.

### 4.3. Lambdas Can Capture Enclosing Objects

A lambda does not capture every local variable, but used variables and `this` can be captured. Example:

```java
public final class ScreenController {
    private final LargeModel model;

    public void start(EventBus bus) {
        bus.register(event -> model.handle(event));
    }
}
```

The lambda references `model` and can capture the `ScreenController` instance. If `EventBus` lives for the entire process, the lambda can retain the controller along with its other fields.

When registering callbacks:

- Identify which objects are captured.
- Avoid capturing requests/sessions if the callback outlives the request.
- Keep the subscription handle.
- Unregister during lifecycle teardown.
- Check whether the registry retains callbacks after the subscriber is disposed.

### 4.4. Weak Listeners Are Not a Default Solution

A weak listener registry can avoid holding subscribers with strong references, but has trade-offs:

- Listeners can be GC'd if the subscriber does not maintain a strong reference to the listener itself.
- Callbacks may vanish at unintended business times.
- Wrappers and stale-entry cleanup are required.
- Weak references do not replace explicit lifecycles.
- Values/wrappers can accidentally retain the subscriber via another strong path.

If using weak listeners, the subscriber still typically holds the listener object in a field and the registry must purge stale wrappers. Use them only when semantics allow listeners to disappear by reachability.

### 4.5. Repeated Listener Registration

A component might register the same listener multiple times on reconnect, retry, or repeated `start()` calls. If the API permits duplicate registration, the registry can accumulate duplicate entries and callbacks fire multiple times.

Check:

- Is `start()` idempotent?
- Are registrations deduplicated?
- Does `stop()` unregister the exact instance/wrapper?
- Do retries create a new subscription before closing the old one?

## 5. Static References and Singletons

Static fields have lifetimes tied to the class/class loader. A static collection or singleton can retain an object graph for as long as the class loader stays alive.

### 5.1. Static Collections

```java
public final class GlobalRegistry {
    private static final Map<String, Session> SESSIONS =
            new ConcurrentHashMap<>();

    private GlobalRegistry() {}

    public static void add(Session session) {
        SESSIONS.put(session.id(), session);
    }
}
```

Without removal when sessions close or expire, the static map can retain `Session` and the entire graph it references.

Static fields are not inherently wrong. They fit process-wide data with matching lifetimes. Problems arise when short-lived request/session/component data is placed in a long-lived owner without cleanup.

### 5.2. Singletons Can Extend Dependency Lifetimes

A singleton service holding a collection, callback, or context can retain an entire object graph. When MAT shows a path through `ApplicationContext -> Singleton -> field`, identify which field is the real owner and why it still holds objects.

Do not look only for direct static fields. A static reference can hold a singleton, the singleton holds a cache, the cache holds entries, and entries hold payloads.

### 5.3. Static Registries and ClassLoader Leaks

In application servers, plugin systems, or hot reload environments, each deployment can create a new class loader. If a long-lived registry in a parent class loader retains classes, instances, callbacks, or thread contexts from an old child loader, the old loader cannot be reclaimed.

Common retaining paths:

```text
System / Parent ClassLoader Root
  |
  v
Global Registry
  |
  v
Listener / Driver / Cache Entry
  |
  v
Class or Instance from Old Deployment
  |
  v
Old ClassLoader
```

Check:

- Does the registry deregister classes/instances on undeploy?
- Are JDBC drivers or logging handlers unregistered?
- Are shutdown hooks retained?
- Is the thread context class loader restored?
- Does a `ThreadLocal` hold objects from an old deployment?
- Do caches/reflection metadata hold `Class`, `Method`, or `ClassLoader`?

### 5.4. Class Metadata and Static Fields

Static fields of a class can retain instances; classes are retained by their class loader. Consequently, an object graph can persist via `ClassLoader -> Class -> static field -> object`.

When investigating, distinguish:

- A class loader alive because the deployment is still active.
- An old class loader that should have unloaded yet remains reachable.
- Class metadata footprint growing due to many legitimately loaded classes.
- Static application data growing due to registries missing cleanup.

## 6. ThreadLocal and Thread-Scoped References

`ThreadLocal` is not a static collection in the usual sense, yet frequently shows up in leaks because worker threads outlive requests.

Threads hold a `ThreadLocalMap`; entries hold values. If a pool thread is reused across requests and code omits `remove`, values can live until the next `set` or until the thread terminates, depending on keys/values and cleanup behavior.

Example:

```java
private static final ThreadLocal<RequestContext> CONTEXT =
        new ThreadLocal<>();

public void handle(Request request) {
    CONTEXT.set(new RequestContext(request));
    process(request);
    // Without cleanup, the worker thread may retain the context.
}
```

Safer approach:

```java
public void handle(Request request) {
    CONTEXT.set(new RequestContext(request));
    try {
        process(request);
    } finally {
        CONTEXT.remove();
    }
}
```

Cleanup must run on every path, including exceptions and cancellation. If nested scopes exist, restore the previous value rather than blindly calling `remove`.

## 7. WeakHashMap and Reference Types: Understanding Their Limits

### 7.1. WeakHashMap Only Makes Keys Weak

`WeakHashMap` holds keys by weak reference, while values remain strong references. If a value directly or indirectly references the key back, `map -> value -> key` can keep the key reachable, defeating the weak key.

Problem-prone example:

```java
Map<Key, Value> map = new WeakHashMap<>();
map.put(key, new Value(key));
```

Here `Value` holds `key`. Analyze the full value graph and back-references rather than seeing `WeakHashMap` and assuming entries will disappear on their own.

### 7.2. SoftReference Is Not a Bounded Cache

`SoftReference` can be cleared under memory pressure, but reclamation timing is neither a predictable TTL nor a predictable maximum size. Using soft references does not guarantee stable cache bounds or good hit behavior.

If you need a cache with clear capacity, expiry, metrics, and eviction, use an explicit cache policy.

### 7.3. WeakReference Does Not Replace Unregister

`WeakReference` only alters the referent's reachability according to reference semantics. It does not automatically clean up wrappers, queues, listener metadata, or external resources across every design.

If a listener must exist while a component is active, the owner should retain it strongly and unregister when the component terminates.

### 7.4. ReferenceQueue and Stale Wrappers

If building a custom weak-reference structure, `ReferenceQueue` helps detect enqueued referents so wrappers can be removed from registries. If you fail to drain the queue, the registry can still accumulate stale wrappers/entries even after referents are GC'd.

Building a custom weak cache is more complex than changing a field to `WeakReference`. Concurrency, queue cleanup, value-to-key cycles, and access semantics must all be handled.

## 8. Finding Retaining Paths with Heap Dumps and MAT

### 8.1. Capturing a Heap Dump

On HotSpot, you can use:

```bash
jcmd <pid> GC.heap_dump /secure-dumps/retention-investigation.hprof
```

Verify PID, disk space, permissions, and pause impact before dumping. Heap dumps can contain sensitive data; protect files and enforce retention policies.

### 8.2. Using the Histogram to Find Object Groups

In Eclipse MAT:

1. Open the heap dump.
2. Inspect the Overview.
3. Open the Histogram.
4. Sort by instance count or aggregate shallow heap.
5. Look for classes such as cache entries, sessions, listener wrappers, request contexts, byte arrays, or tasks.
6. Select suspicious class groups and inspect instances.

The Histogram shows existing object groups and total shallow heap; it does not identify the owner on its own.

### 8.3. Using the Dominator Tree

1. Open the Dominator Tree.
2. Sort by retained heap descending.
3. Look for caches, maps, queues, registries, threads, or application components.
4. Expand the dominator chain.
5. Identify the business field retaining the graph.
6. Compare retained size with shallow size and instance count.

A map with a large retained heap may just be a container; trace further to the service or registry owning the map.

### 8.4. Path to GC Roots

For a suspicious object:

1. Select the instance.
2. Inspect incoming references.
3. Choose Path to GC Roots or Merge Shortest Paths to GC Roots.
4. Inspect all meaningful paths.
5. Distinguish strong references from weak/soft/phantom references.
6. Record the root, field, component, and lifecycle to inspect.

Example:

```text
GC Root
  -> ApplicationContext
  -> NotificationService.listeners
  -> ListenerWrapper.listener
  -> ScreenController
  -> LargeViewModel
  -> byte[]
```

The owner to inspect is `NotificationService.listeners` and the registration/unregistration lifecycle, not the byte array at the end of the path.

### 8.5. Comparing Multiple Dumps

One dump is only a snapshot. Capture multiple dumps under equivalent workloads and compare:

- Class instance counts.
- Retained heap of caches/registries/queues.
- Entry counts and key cardinality.
- Thread counts and `ThreadLocal` values.
- Listener/subscription counts.
- Old class loaders remaining reachable.
- Post-GC heap.

If retained heap grows per cycle and fails to drop after entities/requests finish, the retention hypothesis strengthens. If a cache grows and then plateaus within capacity, that can be valid behavior.

## 9. Combining JFR and Metrics to Find When Growth Occurs

JFR helps pinpoint where objects are created and what activities occurred right before heap growth. Heap dumps help identify who is still retaining those objects.

Useful events/metrics depending on JDK and settings:

- `jdk.ObjectAllocationSample`: allocation hot paths.
- `jdk.ExecutionSample`: CPU call paths.
- `jdk.JavaMonitorEnter`: monitor contention.
- `jdk.ThreadPark`: thread park/wait activity.
- `jdk.SocketRead`/`jdk.SocketWrite`: I/O durations.
- GC events and heap summary: collections, pauses, and heap occupancy.
- Cache metrics: hit/miss, size, evictions, load counts.
- Queue metrics: depth, oldest task age, enqueue/dequeue rates.
- Listener metrics: registration count, active subscriptions.
- Thread metrics: live thread count, pool worker count.

Example: JFR shows `SessionContext` allocations rising; a subsequent heap dump shows instances sitting under static `SessionRegistry`. Investigate the remove/expiry lifecycle instead of only optimizing the constructor.

A cache with a high hit ratio can still leak if its size grows unbounded. Hit ratio metrics do not replace size, eviction, and retained heap metrics.

## 10. Designing Explicit Ownership and Cleanup

### 10.1. Tying Owners to Lifecycles

Every object stored in a cache, registry, or long-lived collection needs answers to:

- Who adds the object?
- Who is responsible for removing it?
- What event ends its lifetime?
- Is cleanup idempotent?
- Does cleanup run on exceptions, timeouts, cancellations, and shutdowns?
- Is there a capacity bound?

If ownership cannot be determined, references risk outliving their intended scope.

### 10.2. Scoped close/unregister

For listeners, subscriptions, and resource registrations, APIs returning `AutoCloseable` make cleanup ownership clear. For long-lived components, implement `close()` to unregister all callbacks, clear temporary collections, and stop tasks.

Example:

```java
public final class WorkerComponent implements AutoCloseable {
    private final List<AutoCloseable> subscriptions = new ArrayList<>();

    public void addSubscription(AutoCloseable subscription) {
        subscriptions.add(subscription);
    }

    @Override
    public void close() throws Exception {
        for (AutoCloseable subscription : subscriptions) {
            subscription.close();
        }
        subscriptions.clear();
    }
}
```

In production, handle errors while closing individual subscriptions so one failure does not prevent cleaning up the remaining subscriptions. Also ensure `close()` is safe when called multiple times.

### 10.3. Bound All Accumulating Structures

Consider bounds for:

- Cache entry count/weight.
- Queue capacity.
- Retry queues and dead-letter queues.
- Session registries.
- Listener/subscription counts.
- Request histories and diagnostic buffers.
- In-memory batches and aggregation windows.

When bounds are reached, decide explicitly: reject, apply backpressure, evict, persist, shed load, or downsample data. Never leave structures unbounded simply because an `OutOfMemoryError` has not happened yet.

### 10.4. Do Not Retain Large Objects When Only an Identifier Is Needed

If a task only needs a user ID or order ID, do not capture the entire request/session object unnecessarily. If auditing needs history, store minimal fields or write to an external store.

For instance, a lambda capturing a request can retain body, headers, and context. Switching to capture an immutable identifier can shrink the retained graph dramatically.

### 10.5. Separate Cache Data from Request Lifecycles

Caches typically outlive requests. Do not place request-scoped objects into a cache if they hold references to responses, security contexts, or mutable sessions.

Cache values should have small, clear shapes with no back-references to containers/requests. If a cache stores large object graphs, define a maximum weight and an invalidation policy.

## 11. Testing to Prevent Regressions

### 11.1. Cleanup Tests

Write tests verifying:

- Unregistering a listener reduces registry size.
- Closing a component removes subscriptions.
- Session expiration removes entries.
- Request completion cleans up `ThreadLocal`.
- Queues are bounded and rejection/backpressure work.
- Cache eviction occurs when limits are exceeded.

You can expose package-private metrics or test hooks to assert registry size. Avoid relying on `System.gc()` and `WeakReference.get() == null` as deterministic timing assertions, because GC is not guaranteed to run at an exact test instant.

### 11.2. Repeated Load Tests

Run multiple cycles of the same workload:

1. Start and warm up.
2. Record baseline metrics.
3. Send a batch of requests/sessions/tasks.
4. End the lifecycle.
5. Wait for queues to drain and natural collections to run.
6. Record cache size, queue depth, listener count, thread count, and post-GC heap.
7. Repeat for several cycles.
8. Verify bounded structures plateau and registries return to expected baselines.

If object counts climb steadily across cycles despite identical workloads, inspect retaining paths.

### 11.3. Abnormal Lifecycle Tests

Do not test only the happy path. Test:

- Client disconnects before callback.
- Request timeouts.
- Exceptions inside callbacks.
- Cancelled tasks.
- Retries and reconnects.
- Component close while events are being published.
- Application shutdown/redeploy.
- Slow downstream causing queue backlogs.

Leaks often hide in missed cleanup branches.

### 11.4. Post-Fix Evaluation

Compare before/after under equivalent workloads:

| Metric | Before Fix | What to Observe After Fix |
|---|---|---|
| Cache size/weight | Grows unbounded | Bounded or plateaus |
| Queue depth | Grows persistently | Drains or applies clear backpressure |
| Listener count | Grows across lifecycles | Returns to expected level |
| Retained heap | Grows across snapshots | Stabilizes after warm-up |
| Heap after GC | Upward trend | Plateaus or tracks active load |
| GC frequency/pauses | May rise with retention | Improves if retention was the cause |
| RSS | May grow from heap/native | Monitor separately from heap |

Do not look solely at instantaneous heap used. GC may retain committed heap for reuse, so RSS/committed do not necessarily drop immediately even when objects are reclaimed.

## 12. Investigation Example: Listener Retaining a View Model

A server application has a notification service that lives for the entire process. Each client session creates a `ScreenController` and registers a callback.

### Step 1: Observing Symptoms

After clients disconnect, active session counts drop yet post-GC heap keeps growing. Histograms show `ScreenController` and `LargeViewModel` counts remaining high.

### Step 2: Dominator Tree

MAT shows `NotificationService` dominating a large listener set. Each listener wrapper holds a lambda, the lambda holds a controller, and the controller holds a view model and buffers.

### Step 3: Path to GC Roots

```text
GC Root
  -> ApplicationContext
  -> NotificationService.listeners
  -> ListenerWrapper
  -> callback
  -> ScreenController
  -> LargeViewModel
```

The path proves the long-lived service still holds callbacks. Verify when callbacks are registered and who must unregister them.

### Step 4: Inspecting Lifecycle

The disconnect path only closes the socket; it never calls `subscription.close()`. Thus the listener stays in the service registry.

### Step 5: Fix and Verification

The subscription handle is stored in the session component and closed in `close()`/disconnect cleanup. Tests are added for timeout and exception branches. After many connect/disconnect cycles, listener count returns to baseline and the controller retained heap stops growing continuously.

Takeaway: the large object at the end of the path is not what needs fixing. The owner holding the reference is the listener registry; lifecycle unregistration fixes the root cause.

## 13. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| `ConcurrentHashMap` manages capacity automatically | It ensures concurrency, not size bounds or TTL |
| Entries past TTL are immediately GC'd | Logical expiry, physical removal, and reclamation are three separate stages |
| High cache hit ratio means the cache is safe | Inspect size, weight, eviction, and retained heap |
| Maximum entry count always bounds memory | Value sizes vary; consider maximum weight |
| Growing queues are definitely a memory leak | Can be a backlog from producer/consumer imbalance; still needs bounds |
| Calling `clear()` guarantees all values are reclaimed | Objects may still be referenced by another component |
| `WeakHashMap` makes both keys and values weak | Keys are weak, values are strong; values can retain keys |
| `SoftReference` is a cache with TTL | Collection timing is unpredictable and does not replace capacity policies |
| Weak listeners are always better than strong listeners | Listeners can vanish while still needed; lifecycle unregister is usually clearer |
| Lambdas do not capture outer objects | Lambdas can capture `this` and used variables |
| Static fields only hold small objects | Static owners can retain entire large object graphs |
| Static references always leak | Static lifetimes suit process-wide data with clear policies |
| High heap used proves a leak | Check after-GC trends, retained graphs, and expected lifetimes |
| If retained heap drops, RSS must drop immediately | Committed pages and native memory have their own lifecycles |

## 14. Comprehensive Investigation Workflow

1. **Confirm signal:** are post-GC heap, RSS, OOM, cache size, queue depth, or registry counts growing?
2. **Capture baseline:** JDK, collector, workload, concurrency, memory limits, and runtime metrics.
3. **Capture heap dump:** exact PID, timing, and protected storage.
4. **Open MAT:** Histogram, Dominator Tree, incoming references, and Paths to GC Roots.
5. **Classify owner:** cache, collection, listener registry, static field, `ThreadLocal`, or class loader.
6. **Trace lifecycle:** do add/register/submit match remove/unregister/complete/cancel/close?
7. **Check bounds:** maximum size/weight, TTL, queue capacity, key cardinality, and eviction.
8. **Cross-reference JFR:** allocation hot paths, thread activity, lock waits, and timing of growth.
9. **Compare snapshots:** identical workloads and identical lifecycle stages.
10. **Fix ownership:** scoped cleanup, bounded storage, and explicit invalidation.
11. **Test edge cases:** timeout, exception, disconnect, retry, cancellation, and shutdown.
12. **Verify:** retained heap and registry metrics plateau across multiple cycles.
13. **Document conclusion:** root path, owning component, missing lifecycle step, evidence, and limitations.

## 15. Post-Lesson Self-Check

1. Why can an unbounded cache keep an object graph growing forever?
2. Distinguish logical expiration, physical removal, and GC reclamation.
3. Why does TTL not replace maximum size?
4. How does maximum entry count differ from maximum weight?
5. Which collection typically retains tasks and payloads when producers outpace consumers?
6. Why does `clear()` not guarantee objects are reclaimed?
7. How can a listener registry retain enclosing objects via lambda capture?
8. How does designing a subscription handle with `AutoCloseable` help cleanup?
9. When are weak listeners appropriate and what risks must be handled?
10. Why can a `WeakHashMap` value retain a weak key?
11. How can static fields and singletons cause class loader retention?
12. How can `ThreadLocal` on pooled threads retain request contexts across requests?
13. What two distinct questions do JFR allocation sampling and MAT Paths to GC Roots answer?
14. Which metrics should be compared across multiple load cycles to verify a leak?
15. Why should unit tests not rely on `System.gc()` to prove cleanup?
16. How do you distinguish legitimate cache growth from unbounded retention?

## References

- [Java Collections Framework](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/package-summary.html)
- [WeakHashMap API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/WeakHashMap.html)
- [Java Reference Objects](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ref/package-summary.html)
- [Eclipse Memory Analyzer (MAT)](https://eclipse.dev/mat/)
- [MAT Documentation](https://help.eclipse.org/latest/topic/org.eclipse.mat.ui.help/welcome.html)
- [Java jcmd tool documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html)
- [Java Flight Recorder documentation](https://docs.oracle.com/en/java/javase/25/jfapi/flight-recorder-configurations.html)

## Key Takeaways

Caches, collections, listener registries, and static fields can all keep object graphs alive longer than expected without clear owners and lifecycle cleanup. Caches require appropriate capacity/weight bounds, expiry, and invalidation; collections and queues need bounds/backpressure; listeners need unregistration or closed subscription handles; static registries and singletons must only retain data with matching lifetimes. `WeakHashMap` only weakens keys and values can retain keys back; soft/weak references do not replace cache policies. Use MAT to find dominators and Paths to GC Roots, JFR to find allocation hot paths, and cross-check cache/queue/listener metrics across multiple heap dumps. Verify using repeated workloads, clean up timeout/exception/disconnect/cancel paths, and confirm that retained heap plateaus.
