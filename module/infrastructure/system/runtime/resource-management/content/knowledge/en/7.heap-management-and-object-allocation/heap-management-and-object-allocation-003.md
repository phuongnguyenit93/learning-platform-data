# Short-lived object lifecycles and long-lived retained data

## 1. Why distinguish object lifecycles?

In Java applications, many objects exist only for the duration of handling a request or a computation step. Examples include intermediate objects when parsing JSON, DTOs used to map a data row, iterators, temporary strings, and small buffers. Other objects are retained much longer: application configuration, caches, metadata, sessions, connection managers, or data shared across multiple requests.

These two groups create heap pressure in different ways:

- **Short-lived objects:** created frequently, needed only briefly, and then become unreachable. They increase the allocation rate and can trigger frequent young-region collection cycles.
- **Long-lived objects:** retained across multiple collection cycles because they remain reachable and still needed. They form the application's live set, occupy baseline heap capacity, and may be moved/promoted to a region or generation for long-lived objects depending on the collector.
- **Unintentionally retained objects:** still reachable even though no longer needed by business logic. They grow the live set and can cause memory leaks even when no longer doing useful work.

Effective heap management does not mean trying to eliminate every `new`. It requires understanding which objects naturally have short lifecycles, which must be shared long-term, and which are being kept longer than expected. Within `RUNTIME_RESOURCE_MANAGEMENT`, the goal is to control allocation, live set, and reclaimability so the application maintains stable memory usage under real load.

## 2. Lifecycle of a Java object

A typical object goes through these general stages:

1. **Allocation:** the JVM reserves memory for the object on the heap or optimizes the object representation differently if the runtime can prove it safe.
2. **Initialization and use:** constructors and application logic establish state; references keep the object alive while it is still needed.
3. **Unreachability:** no strong reference path remains from GC roots to the object. The object becomes eligible for collection.
4. **Collection:** GC reclaims or reuses the memory according to the collector's algorithm. The exact timing is not precisely controlled by the application.

```mermaid
flowchart TD
    A[Allocate object] --> B[Initialize and use]
    B --> C{Still strongly referenced?}
    C -->|Yes| B
    C -->|No| D[Eligible for collection]
    D --> E[GC detects and collects per collector]
    E --> F[Memory region is reused]
```

Being eligible for collection does not mean the object has been reclaimed immediately. The JVM may not have run GC yet, the object may reside in a region not collected in the current cycle, or the collector may process in its own phases and policies. GC timing should never be used as a business milestone to end the lifecycle of off-heap resources.

### 2.1. GC roots and reachability

GC determines whether an object is alive based on reachability from root points (GC roots). Common sources include:

- References in stack frames of active threads.
- Static fields of currently loaded classes.
- References from JNI or certain internal JVM handles.
- References held by the runtime in special structures.

If an object is held by a static collection, listener, callback, `ThreadLocal`, or cache, it can stay reachable even after the request ends. When investigating a memory leak, the key question is not only "where was the object created?" but also "which reference path is keeping the object alive?".

### 2.2. Unreachable objects vs. no longer needed objects

These two concepts differ. An unreachable object can no longer be accessed by the application via valid reference paths. An object no longer needed by business logic can still be reachable due to an uncleaned collection or callback. The latter case is typically the source of retained memory.

For example, a map stores DTOs keyed by request ID. The request finishes, but the code forgets to remove the entry. The DTO remains reachable from the map, and GC must treat it as live. Increasing heap size or running GC more often cannot fix an existing reference path.

## 3. Short-lived objects and the generational hypothesis

Many applications exhibit the pattern where most created objects live only briefly. This is the basis of the **generational hypothesis**: newly created objects generally have a higher probability of dying young than objects that have already survived multiple collection cycles.

Generational collectors exploit this property by prioritizing collection of regions holding new objects. The traditional model typically describes:

- **Young generation:** where new objects are allocated; often consisting of Eden and Survivor spaces in some collectors.
- **Old generation:** where long-lived objects are retained after surviving a number of cycles or promotion conditions.

This model helps explain the behavior of generational collectors such as Parallel GC and generational G1 configurations in modern releases. However, not every collector represents the heap using the exact same Eden/Survivor/Old layout. G1 manages the heap using regions; ZGC and Shenandoah have different mechanisms and organizations. Read metrics according to the collector in use rather than assuming one physical layout for every JVM.

### 3.1. Common path of short-lived objects

In a generational collector, a new object can be allocated in the young region. If it becomes unreachable before that region is collected, its memory is reclaimed without needing to move to the region for long-lived objects. This suits temporary DTOs, parsing objects, and intermediate values.

Objects remaining reachable across multiple cycles may be kept in Survivor space or moved to the region/group for long-lived objects. Exact promotion rules depend on the collector, object age, region pressure, and JVM heuristics.

### 3.2. High allocation rate does not equal a leak

A request may create many temporary objects and release them quickly. A high allocation rate can make GC run frequently, but if the post-GC live set is stable and latency stays within SLOs, that can be normal behavior.

Conversely, a moderate allocation rate where objects are held for a long time can cause old/live set occupancy to climb steadily. During investigation, inspect both allocation speed and the amount of live objects remaining after collection.

## 4. Long-lived objects and the live set

The live set is the amount of memory used by objects that remain reachable at observation time, usually better estimated after an appropriate collection cycle. The live set forms the baseline heap that the application needs to maintain its current state.

Objects that commonly have long lifecycles include:

- Parsed configuration and metadata used throughout the application's lifetime.
- Caches holding data shared across multiple requests.
- Registries, routing tables, schemas, and domain descriptors.
- User sessions or state if the architecture stores them in-process.
- Shared pools, clients, schedulers, and coordination structures.
- Queues holding tasks waiting to be processed.

Long-lived objects are not automatically a problem. They can be essential data. Problems arise when sizes are unbounded, retention durations are unclear, or references are not removed when the business lifecycle ends.

### 4.1. Long-lived data needs a lifecycle policy

For every long-lived data structure, define:

1. **Owner:** which component creates and manages the data?
2. **Scope:** does the data live per request, session, tenant, component, or whole application?
3. **Bound:** what is the maximum entry count or byte limit?
4. **Expiry:** by what TTL, timestamp, or event does the data expire?
5. **Eviction:** when reaching the limit, which entries are removed?
6. **Invalidation:** when source data changes, how is the cache updated or cleared?
7. **Shutdown:** which data or listeners must be released when the component stops?

An unbounded cache can turn normal traffic into uncontrolled heap growth. A registry keeping references to a stopped plugin or classloader can prevent an entire group of classes and objects from being reclaimed.

## 5. Allocation rate, live set, and heap pressure

Three quantities help analyze the heap from three different angles:

| Quantity | Meaning | Warning signs |
|---|---|---|
| Allocation rate | Object bytes allocated per second | Sudden spikes, creating many temporary objects or data copies |
| Live set | Volume of objects still reachable | Steady increase across equivalent load cycles |
| Heap occupancy | Heap currently used/committed relative to limits | Approaching limit, frequent GC, or allocation failures |

For example, an application allocates 300 MB/s while the post-GC live set stabilizes at 700 MB. GC may have to collect the young region frequently to reuse space, but this alone is insufficient evidence of a leak. If the live set grows from 700 MB to 1.4 GB across load cycles with identical characteristics, look for additional objects being retained.

### 5.1. Heap occupancy before and after GC

Heap used immediately before GC can include many temporary objects about to be reclaimed. Heap used after GC estimates live object volume more clearly, though not every collector or point in time allows obtaining a cheap, safe "post-full-GC" number.

Do not call `System.gc()` periodically solely to measure the live set. Use GC logs, JFR, JMX, or heap dumps under suitable conditions to observe trends. Explicit Full GCs can cause long pauses and alter system state.

### 5.2. Promotion and long-lived region pressure

If objects live longer than expected, they may be promoted or retained in regions corresponding to long lifetimes. High promotion rates can appear when the application creates many objects that remain reachable past young-region collections.

Causes can include growing caches, accumulating queues, requests holding data too long, or a load burst causing more objects to live longer. Distinguish legitimate workload growth from retained objects that are no longer needed.

## 6. Designing efficient short-lived objects

Temporary objects are a natural part of object-oriented programming. Do not optimize by eliminating every allocation before measuring actual cost.

### 6.1. Keep reference scopes short

Create variables in narrow scopes and do not place temporary objects into shared structures unnecessarily. Once a request or processing step completes, do not retain references to DTOs, payloads, or buffers in static fields, caches, or callbacks.

```java
public Response handle(Request request) {
    ParsedCommand command = parser.parse(request.body());
    DomainResult result = service.execute(command);
    return mapper.toResponse(result);
}
```

In this example, `ParsedCommand` and `DomainResult` can become unreachable once the method finishes if not held elsewhere. It is unnecessary to assign every variable to `null` at the end of a method; what matters is not creating extra reference paths that unintentionally extend lifetime.

### 6.2. Avoid unnecessary copying of large payloads

A large payload may be copied across multiple layers: input byte array, decoded string, parsed object, intermediate DTO, and output buffer. Multiple simultaneous copies raise allocation rate and peak heap.

Copying can be reduced by:

- Using streaming parsers when payloads are large and business logic does not need the entire object tree.
- Mapping only the fields actually needed.
- Avoiding converting back and forth between `byte[]`, `String`, and buffers unnecessarily.
- Processing in bounded chunks instead of loading all data into collections.
- Limiting payload size and concurrent in-flight requests.

Do not trade away code clarity or correctness to avoid a small copy that has not been proven to be a bottleneck.

### 6.3. Immutable objects and safe sharing

Immutable objects can be shared across multiple requests without per-read synchronization, provided initialization and reference publication are safe. Configuration, lookup tables, or immutable metadata generally fit a component's long lifecycle well.

Do not turn all data into singletons or statics solely to avoid allocation. If data depends on a request or tenant, holding it globally can cause data leaks and extend lifetimes unnecessarily. An object's scope must match its business scope.

## 7. Designing bounded long-lived data

### 7.1. Caches with capacity and eviction

Caches need bounds on entry count or byte capacity. When the limit is reached, apply an eviction policy such as LRU, LFU, or a frequency/cost-based policy depending on the workload.

TTL limits how long an entry is considered valid, but TTL alone does not always reclaim memory immediately. An implementation might delete expired entries only on access or when a maintenance task runs. Therefore, understand your cache library's semantics and track both entry count and estimated size.

### 7.2. Queues and backlogs

Queues hold unprocessed objects. If producers outpace consumers for extended periods, the queue holds more and more payloads and associated objects. Use bounded queues, backpressure, or early rejection to cap the heap occupied by pending work.

Queue limits should be based on average and maximum task sizes, acceptable wait times, consumption rate, and business deadlines. A queue of 10,000 items may be small if each task holds only a few bytes, but huge if each item retains multi-MiB payloads.

### 7.3. Sessions and per-tenant data

Sessions or per-tenant state need clear expiry and bounds. Upon logout, expiration, or tenant deletion, remove references from all related registries. Avoid storing full request contexts, security principals, or large payloads in sessions when only a few small fields are needed.

If using per-tenant caches, monitor size distribution by tenant so one tenant with large data does not consume all shared heap. Per-tenant quotas or fair eviction can be applied when product requirements demand resource isolation.

## 8. Why is object pooling not always good?

Object pooling reuses objects instead of allocating new ones for each operation. This can help for expensive, scarce resources or those requiring explicit lifecycle management, such as connection pools, thread pools, or large buffers reused in a controlled manner.

For small, cheap, short-lived Java objects, pooling can do harm:

- Objects stay reachable longer, increasing the live set and risking promotion.
- Pools require management structures, synchronization, state resetting, and eviction.
- Reused objects can retain references to old payloads if resets are incomplete.
- Shared pools can create contention and increase CPU cost.
- Oversized pools hold many idle objects on the heap.
- Code becomes more complex and prone to concurrency bugs.

Generational GC is typically optimized for short-lived object allocation. Thus, reducing `new` calls does not automatically reduce CPU or latency. Measure allocation rate, GC cost, and live set before introducing pooling.

### 8.1. When is reuse reasonable?

Reuse may be worth considering when:

- The resource has significant initialization or allocation cost confirmed by profiling.
- The resource is large and repeated allocation/reclamation causes clear pressure.
- An API or library models resources around acquire/release.
- Clear pool limits, ownership, reset, and concurrency rules exist.

For example, reusing a large I/O buffer inside a single worker can cut large allocations if the worker owns the buffer for its entire lifetime. Ensure buffers are not shared concurrently across tasks if the API does not support it.

### 8.2. Resetting objects before returning to the pool

If an object holds references to request data, clear those references when returning the object to the pool. Otherwise, the pool may keep an entire large object graph alive after the task completes.

```java
final class RequestBuffer {
    private byte[] payload;
    private Object parsedState;

    void reset() {
        payload = null;
        parsedState = null;
    }
}
```

This example only illustrates clearing references; in a real implementation, reset all state that could affect subsequent uses. Incomplete resets can cause stale data bugs or cross-request data leaks.

## 9. Common sources of unintended long object retention

Several structures commonly cause retained memory:

- **Static collections:** global maps or lists without bounds or entry removal.
- **Listeners and callbacks:** registering listeners without unregistering when the component shuts down.
- **ThreadLocal:** thread pools reuse workers; values in `ThreadLocal` can live as long as the thread if `remove()` is not called.
- **Queues and futures:** completed tasks remaining in queues, completion registries, or callback lists.
- **Unbounded caches:** new data added continuously without effective eviction.
- **Classloaders:** stopped plugins or child applications whose classes, static fields, threads, or thread context classloaders remain referenced.
- **Collections holding views:** a subList or view can keep a larger backing collection alive than the portion the caller actually needs.
- **Inner classes/callbacks:** inner objects holding implicit references to outer objects, keeping entire large graphs alive.

### 9.1. ThreadLocal in thread pools

Thread pools retain worker threads long-term. If each request puts a large object into `ThreadLocal` without removing it, the object can be held for the worker's entire lifetime.

```java
private static final ThreadLocal<RequestContext> CONTEXT =
    new ThreadLocal<>();

public void handle(Request request) {
    try {
        CONTEXT.set(buildContext(request));
        process(request);
    } finally {
        CONTEXT.remove();
    }
}
```

Place `remove()` in `finally` so exception paths also clean up values. This is especially important with thread pools because workers do not terminate after each request.

### 9.2. Listeners and component lifecycles

If a component registers a listener on a longer-lived event bus, the event bus holds a reference to the listener and may hold the entire component. When the component stops, unsubscribe the listener and cancel related schedulers/callbacks. Every registration operation should have a corresponding unregistration path.

## 10. Escape analysis and JIT allocation optimizations

The HotSpot JIT can perform escape analysis to determine whether an object escapes a method or thread scope. In some cases, the compiler can eliminate actual object allocation and replace fields with scalar values (scalar replacement), or eliminate certain associated synchronization costs.

Conceptual example:

```java
final class Point {
    final int x;
    final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }
}

int distanceSquared(int x, int y) {
    Point point = new Point(x, y);
    return point.x * point.x + point.y * point.y;
}
```

If the JIT proves `Point` does not escape the method and need not exist as an observable object, the compiler can optimize its representation. This optimization depends on runtime, compiler, profile, and code shape; it is not a Java language guarantee that every local object avoids heap allocation.

Do not write unreadable code just to dodge `new` expecting the JIT to optimize it. Benchmark on the target JVM and check allocations with a profiler or JFR. If an object escapes via return, field, collection, callback, or another thread, scalar replacement opportunities are usually limited.

## 11. Measuring allocation and retained memory

To tell whether short-lived or long-lived objects are causing pressure, combine multiple tools:

| Tool/metric | Information provided | When to use |
|---|---|---|
| JFR allocation events | Object types, allocation sites, and allocation volume over time | Finding hot allocation sites and allocation rate |
| GC logs | Young/mixed/full collections, pauses, occupancy, and promotion per collector | Observing GC cadence and heap trends |
| Heap histogram | Instance counts and total shallow size by class | Finding classes with high counts or large shallow volume |
| Heap dump | Object graph and references at a point in time | Investigating retained objects and memory leaks |
| Dominator tree | Objects retaining large downstream memory graphs | Finding root causes of retained heap |
| Path to GC roots | Reference chains keeping objects alive | Identifying collections, listeners, static fields, or threads holding objects |
| JMX/JVM metrics | Heap used/committed/max, pool usage, and GC count/time | Tracking operational trends |

### 11.1. Shallow size and retained size

**Shallow size** is the direct memory size of an object, excluding all objects it references. **Retained size** is the amount of memory that could be freed if that object or group of objects were no longer held by other reference paths, according to the tool's graph analysis.

A `HashMap` has a relatively small shallow size yet can retain millions of entries and all their keys/values. When investigating leaks, retained size and the dominator tree are usually more informative than sorting classes solely by shallow size.

### 11.2. Tracking trends across load cycles

Compare post-GC heap or live-set estimates at points with equivalent workloads. If the baseline climbs across cycles and does not drop after requests complete, inspect reference paths keeping objects alive.

Do not conclude a leak from a single heap dump without knowing load state, cache warm-up, and active request count. A cache may legitimately grow up to capacity and then stabilize. Look for unbounded growth or growth disproportionate to workload.

### 11.3. Heap dumps in production

Heap dumps can consume substantial I/O, disk space, and processing time; in some environments, this operation impacts latency or increases resource pressure. Collect them following operational procedures, ensure adequate disk space, and treat dump files as data that may contain sensitive information. When possible, start with JFR, histograms, or lower-cost metrics to narrow down the issue.

## 12. Example: distinguishing high allocation from growing retained memory

Suppose an API parses JSON and creates many temporary DTOs. After each request, the DTOs are no longer referenced. JFR shows a high allocation rate, yet post-GC heap stabilizes around 600 MB. GC runs frequently in the young region, but pauses are low and latency meets SLOs.

This may be allocation churn. Parsing/copying can be optimized if profiling shows significant CPU or GC cost, but there is no evidence of a leak from allocation rate alone.

In another scenario, an API stores `RequestContext` in a static map by request ID without removing it upon completion. A heap histogram shows `RequestContext` and payload object counts growing with request volume. A heap dump reveals a reference path from the static map to old contexts. This is retained memory caused by an incorrect collection lifecycle.

| Observation | Allocation churn | Retained memory/leak |
|---|---|---|
| Allocation rate | May be high | May be high or normal |
| Post-GC heap | Usually stable | Tends to grow over time |
| Temporary objects | Many objects die early | Objects remain reachable unexpectedly |
| Primary evidence | Allocation profile/JFR | Dominator tree and paths to GC roots |
| Remediation direction | Reduce copies or allocations if gains are measurable | Fix ownership, remove references, bounded cache/queue, or lifecycle |

## 13. Example of designing a cache with a clear lifecycle

A product-code cache can be bounded by entry count and retention time. The example below uses a simple structure to illustrate the principle; real applications should usually use a battle-tested caching library for concurrency, eviction, and statistics.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.LinkedHashMap;

final class ProductCache {
    private record Entry(Product value, Instant expiresAt) {}

    private final int maxEntries;
    private final Duration ttl;
    private final LinkedHashMap<String, Entry> entries =
        new LinkedHashMap<>(16, 0.75f, true);

    ProductCache(int maxEntries, Duration ttl) {
        if (maxEntries <= 0) throw new IllegalArgumentException();
        if (ttl == null || ttl.isZero() || ttl.isNegative()) {
            throw new IllegalArgumentException("ttl must be positive");
        }
        this.maxEntries = maxEntries;
        this.ttl = ttl;
    }

    synchronized Product get(String key) {
        Entry entry = entries.get(key);
        if (entry == null) return null;
        if (Instant.now().isAfter(entry.expiresAt())) {
            entries.remove(key);
            return null;
        }
        return entry.value();
    }

    synchronized void put(String key, Product value) {
        entries.put(key, new Entry(value, Instant.now().plus(ttl)));
        while (entries.size() > maxEntries) {
            String eldest = entries.keySet().iterator().next();
            entries.remove(eldest);
        }
    }
}
```

This example uses a `record` for `Entry`, so it requires Java 16 or later; `Product` is a domain type defined by the application. The example illustrates entry-count bounds and read-time TTL. It is not a complete production implementation: expired entries are only removed when that key is read again or evicted; there is no periodic cleanup; synchronized methods can create contention; and bounding entry count does not guarantee a byte bound if `Product` size varies widely. In real systems, consider maximum weight/size, expiry policies, invalidation, and cache metrics. Inject a `Clock` or ticker to test expiration deterministically and avoid coupling test logic to the system clock.

## 14. Heap budget and concurrency

The number of simultaneously live objects depends on concurrency. If each request holds an average of 1.5 MiB of temporary data and there are 200 concurrent requests, the per-request data alone can occupy about:

\[
200 \times 1.5\text{ MiB} = 300\text{ MiB}
\]

This figure excludes object headers, collection overhead, copies, thread stacks, caches, and baseline live set. Large payloads or slow waiting requests can drive peak usage significantly higher.

To budget heap:

1. Measure baseline live set after warm-up with caches in a representative state.
2. Measure average allocation and retained memory per request or task.
3. Estimate maximum concurrent requests and large payloads.
4. Account for collection, object graph, and data copy overhead.
5. Reserve headroom for bursts, GC evacuation/copying, and workload fluctuations.
6. Verify with load tests at target concurrency and observe p95/p99, GC, and heap occupancy.

Do not set `-Xmx` equal to the entire container memory limit. The process also needs metaspace, code cache, thread stacks, direct buffers, JNI/native memory, and other native regions. The heap budget must sit within the container's total memory budget with appropriate headroom.

## 15. Diagnostic workflow when heap grows steadily

1. **Identify workload:** compare identical endpoints, payloads, concurrency, and run durations.
2. **Read heap metrics:** heap used/committed/max, live-set estimate, allocation rate, and GC activity.
3. **Distinguish pre/post GC:** determine whether growth comes from temporary objects or live objects.
4. **Find prominent classes:** use JFR allocation or histograms to find rapidly growing object types.
5. **Find owners:** use heap dumps, dominator trees, and paths to GC roots to determine who retains the objects.
6. **Check lifecycles:** caches, queues, listeners, static collections, sessions, ThreadLocals, and callbacks.
7. **Fix retention points:** add eviction/expiry, remove/unregister, bounded queues, or end scopes promptly.
8. **Verify:** rerun an equivalent workload and confirm the live set returns to the expected level, not just a temporary drop in heap used.

If heap grows due to allocation churn, profile CPU and GC before optimizing. If heap grows due to retained memory, increasing heap only delays memory exhaustion without fixing the root cause.

## 16. Common mistakes

- **Trying to eliminate every object allocation:** can complicate code while generational GC handles short-lived objects efficiently.
- **Equating allocation rate with leaks:** high allocation can coexist with a stable live set.
- **Equating reachable objects with still-needed objects:** static maps, listeners, or ThreadLocals can hold objects too long.
- **Using unbounded caches:** entry counts grow over time and consume baseline heap.
- **Increasing queues to absorb load:** backlogs retain payloads and object graphs longer, growing heap.
- **Pooling every small object:** pooling can increase retained memory, contention, and reset cost.
- **Looking only at shallow size:** a small object can retain a large graph.
- **Using `System.gc()` to test for leaks:** Full GC does not replace reference analysis and can disturb the system.
- **Bulk-assigning local variables to `null`:** does not replace fixing collections or owners holding references.
- **Failing to clear ThreadLocal in worker pools:** values can persist across many requests.
- **Measuring only once:** cache warm-up and unrepresentative load can produce misleading conclusions.

## 17. Guiding principles

- View object lifecycles by business scope: request, task, session, tenant, component, or application.
- Use allocation rate to understand object creation speed and live set to understand retained object volume.
- Do not treat GC-eligible as already reclaimed; do not use GC as a business completion signal.
- Give long-lived data a clear owner, bound, expiry, eviction, and invalidation policy.
- Keep temporary object references within the necessary scope; avoid unnecessary copies of large payloads.
- Use object pooling only when profiling shows benefits and clear reset/ownership/concurrency rules exist.
- Clear ThreadLocals, listeners, and registry entries when the scope ends.
- Use JFR, GC logs, histograms, heap dumps, and paths to GC roots for their intended investigation goals.
- Calculate heap budgets alongside concurrency, payloads, live set, and container memory limits.
- Verify changes with representative workloads and trends across multiple load cycles.

Distinguishing short-lived objects, long-lived data, and unintentionally retained objects helps optimize the heap for the right root cause. When allocation rate, live set, and reference lifecycles are observed together, applications can leverage GC for temporary objects, keep needed data bounded, and avoid uncontrolled heap growth.
