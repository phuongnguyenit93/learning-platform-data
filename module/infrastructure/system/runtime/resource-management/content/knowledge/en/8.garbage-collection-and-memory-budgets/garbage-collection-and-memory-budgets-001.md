# The Role of GC in Reclaiming Unreferenced Objects

## 1. What problem does the garbage collector solve?

In Java, objects are normally allocated on the heap. When an application no longer needs an object, the developer does not call `free()` for each individual object as in many manually memory-managed languages. The JVM uses a **garbage collector (GC)** to determine which objects can still be accessed and to reclaim the memory regions of objects that are no longer reachable.

GC helps reduce bugs involving premature memory deallocation, double freeing, or forgetting to release objects on the heap. However, the GC does not understand the business meaning of an object. It does not know that a session has expired, a cache entry has become stale, or a request has completed if references still exist. The GC's responsibility is to manage reachability within the object graph and reclaim heap memory when objects are no longer held by valid reference paths.

In `RUNTIME_RESOURCE_MANAGEMENT`, it is necessary to understand the role of GC alongside JVM/container memory budgets. GC can reuse already-allocated heap, but it does not make all process memory types disappear, nor does it replace closing files, sockets, connections, or releasing native resources via their corresponding APIs.

## 2. Reachability: the criterion for determining live objects

GC relies on **reachability**. An object is considered reachable if a valid chain of references can be followed from an origin point that the JVM currently considers live to that object.

These origin points are called **GC roots**. Common sources include:

- References in the stack frames of active threads.
- References in registers or internal structures that the JVM uses to track thread state.
- Static fields belonging to a class/classloader that is still kept alive.
- JNI local/global references and handles held by native code.
- Certain internal references of the JVM, classloaders, monitors, or runtime.

The exact list and representation of GC roots are JVM implementation details. When investigating a heap dump, tools may present them under groups such as thread, class, JNI global, or system class. What matters is identifying the reference path from a root to the object under investigation.

### 2.1. The reference graph

You can picture the heap as a graph: each object is a node, and each reference field is an edge. The GC starts from the roots and traverses the edges to mark accessible objects.

```mermaid
flowchart TD
    R[GC root: thread stack] --> A[RequestHandler]
    A --> B[RequestContext]
    B --> C[Payload]
    S[GC root: static field] --> D[ApplicationCache]
    D --> E[SharedConfig]
    X[Object with no path from root] -.-> Y[Temporary object]
```

In the diagram, `RequestHandler`, `RequestContext`, and `Payload` remain reachable via the thread stack. `ApplicationCache` and `SharedConfig` remain reachable via the static field. `Temporary object` has no path from a GC root, so it can become eligible for collection.

### 2.2. Circularly referenced objects can still be collected

Modern GCs do not merely count the number of references to an object. If two objects reference each other but have no path from any GC root, both can be collected.

```java
final class Node {
    Node next;
}

Node first = new Node();
Node second = new Node();
first.next = second;
second.next = first;

first = null;
second = null;
// The two Nodes still reference each other but are no longer reachable from a root.
```

Once the variables holding references from active scope are no longer used and no other reference paths remain, the `first`–`second` cycle cannot keep itself alive from GC. This is an important difference between tracing GC algorithms and pure reference counting mechanisms.

## 3. Strong references and levels of reachability

With regular Java references, an object is kept alive as long as there is a strong reference path from a GC root. Java also provides reference types in the `java.lang.ref` package with different semantics.

| Reference type | General meaning | Common uses and notes |
|---|---|---|
| Strong | Standard reference; object remains reachable when a strong reference path exists from a root | Ownership and normal object usage in the application |
| Soft | Object may be kept until the JVM needs memory; GC may clear soft references | Mechanism for holding recreatable data, but not a cache with reliable TTL/capacity |
| Weak | Does not keep an object alive against appropriate weakly reachable processing | Registries or maps with weak keys, auxiliary relationships that should not extend key lifetime |
| Phantom | `get()` does not provide the object; the reference may be enqueued after the object becomes phantom reachable and related reachability processing completes | Tracking state after an object is no longer accessible; used with `ReferenceQueue` and appropriate cleanup mechanisms |

Strong reference is the default. Only when no strong reference path remains from a root can an object enter weaker reachability levels and become eligible for GC processing according to the corresponding semantics.

### 3.1. Soft references are not a cache policy

`SoftReference` allows the JVM to keep an object until memory needs to be reclaimed, but the application has no explicit deadline or capacity for clearing. When and which objects are cleared depend on the JVM and memory pressure. If business logic requires a TTL, byte limit, eviction, hit/miss statistics, or per-tenant isolation, use a cache with explicit policies.

Do not use soft references as a way to avoid budgeting the heap. Under memory pressure, many entries can be cleared simultaneously and trigger a large wave of cache misses, increasing load on dependencies.

### 3.2. Weak references and key lifecycles

`WeakReference` does not keep its referent alive merely because the weak reference itself still exists. When the referent is no longer strongly or softly reachable and only weak reachability remains, the GC can clear the weak reference and enqueue it into a `ReferenceQueue` if registered.

`WeakHashMap` uses weak references for keys, but values are still strongly held by the map. If a value directly or indirectly references back to its key, the key can remain reachable via the `map -> value -> key` path; in that case, the entry does not disappear as expected. You must inspect the entire reference graph, not just the collection type.

### 3.3. Phantom references and cleanup

`PhantomReference` is not a way to retrieve an object for continued use. It serves to track a later reachability state and is typically paired with a `ReferenceQueue`. For native resources, APIs such as `Cleaner` or an `AutoCloseable` wrapper can provide a fallback cleanup mechanism, but the primary path should still be explicit closing.

## 4. How does GC reclaim objects?

Different collectors have different algorithms and heap layouts, but many tracing algorithms share high-level steps:

1. **Mark:** start from GC roots, traverse the graph, and mark reachable objects.
2. **Reclaim:** reclaim or reuse memory regions containing unmarked objects.
3. **Relocate/compact (if used by the collector):** move live objects to reduce fragmentation and create more contiguous free regions; update relevant references.

This is a conceptual model. An actual collector may be divided into multiple phases, run in parallel or concurrently with application threads, and use its own regions, remembered sets, barriers, and relocation mechanisms.

### 4.1. Mark-sweep

Mark-sweep marks live objects, then sweeps and reclaims the memory regions of dead objects. This approach can leave behind scattered gaps (fragmentation), making it difficult for a large allocation to find a suitable contiguous region even when total free capacity remains.

### 4.2. Copying or evacuation

Some collectors copy/move live objects from a source region to a destination region, then reuse the entire source region. This approach can reduce fragmentation and fits young regions where the object mortality rate is typically high. The cost depends on the amount of live objects that must be moved.

### 4.3. Mark-compact

Mark-compact marks live objects, then compacts them together to create larger contiguous free regions. Moving objects and updating references incur overhead; the collector must coordinate with application threads to ensure references remain valid.

### 4.4. Concurrent and parallel collection

- **Parallel GC work:** multiple GC workers run in parallel to finish a GC phase faster. Some phases may pause application threads.
- **Concurrent GC work:** some GC work runs concurrently with application threads, helping reduce pause times, though it requires additional coordination mechanisms and can consume CPU while the application is still running.

Concurrent does not mean zero pauses. Collectors may still require brief stop-the-world phases to establish or finalize consistent state. Goals and trade-offs vary across collectors.

## 5. Generational GC and the weak generational hypothesis

Many workloads create a large number of short-lived objects. The **generational hypothesis** states that newly allocated objects typically have a higher probability of dying young than objects that have survived multiple collection cycles.

Generational collectors exploit this characteristic by prioritizing collection of regions containing new objects. The traditional model describes:

- **Young generation:** the area for new objects, typically having Eden and Survivor spaces in traditional generational collectors.
- **Old generation:** the area holding longer-lived objects after they pass a certain number of cycles or promotion conditions.

If an object is no longer reachable when the young region is collected, its memory can be reused quickly without keeping the object through subsequent cycles. Surviving objects may be retained or promoted depending on the collector and heuristics.

Not all collectors share the same Young/Old layout. G1 manages the heap via regions and collection sets; ZGC and Shenandoah have different organizations, where generational modes also depend on the JDK version. Read logs and metrics according to the actual collector.

### 5.1. Allocation rate and live set

Two quantities that should not be confused:

- **Allocation rate:** the amount of object memory allocated per unit of time, e.g., MiB/s.
- **Live set:** the amount of memory of objects that remain reachable at the time of observation, typically estimated more clearly after an appropriate collection cycle.

A high allocation rate can coexist with a stable live set if objects die quickly and GC reclaims them efficiently. An increasing live set across equivalent load cycles suggests data is being retained longer, caches/queues are growing, or there are retained objects to investigate.

### 5.2. Promotion is not automatically a memory leak

Objects living long enough to be promoted can be completely legitimate: configuration, bounded caches, active sessions, or shared data. Increased promotion is merely a signal to investigate workload and object lifetimes. Combine heap histograms, retained size, and reference paths to conclude whether a leak exists.

## 6. GC roots, object retention, and memory leaks

GC does not collect an object merely because the application no longer intends to use it. If an object remains reachable, GC must treat it as live. Common sources of retention include:

- Static maps/lists holding entries that are never removed.
- Caches lacking appropriate capacity limits or expiry.
- Queues growing continuously because producers outpace consumers.
- Listeners/callbacks registered without unsubscribing.
- `ThreadLocal` holding contexts in long-lived worker threads.
- Futures, task registries, or completion handlers retaining results for too long.
- Plugin classloaders still referenced by threads, static fields, or context classloaders.

When heap grows, find the root path keeping objects alive rather than merely increasing heap size or forcing GC runs. Heap dumps and dominator trees help locate objects retaining large amounts of memory; paths to GC roots help identify what holds the reference.

### 6.1. Retention example via a static map

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

final class RequestRegistry {
    private static final Map<String, RequestContext> ACTIVE =
        new ConcurrentHashMap<>();

    static void start(String requestId, RequestContext context) {
        ACTIVE.put(requestId, context);
    }

    static void finish(String requestId) {
        ACTIVE.remove(requestId);
    }
}
```

If `finish()` is not called on every exit path, the map retains `RequestContext` and the entire object graph it references. GC cannot reclaim these objects because the static map remains a path from a root.

One fix is placing the removal inside a `finally` lifecycle block, or using a registry with timeout/eviction if business state needs to be retained over time. Removal must align with request semantics; do not remove prematurely while asynchronous tasks still use the context.

### 6.2. Classloader lifecycle

Classes and static fields belong to a classloader. When an application/plugin needs to unload, the classloader must become unreachable and no longer held by threads, listeners, static registries, or context classloaders. GC can reclaim related class metadata when unloading conditions are met, but calling `System.gc()` does not guarantee immediate classloader unloading.

## 7. GC is not a mechanism for closing off-heap resources

A Java object can represent a resource outside the heap:

| Wrapper/object | Associated resource | What the application must do |
|---|---|---|
| `FileInputStream` | File descriptor | Call `close()` when finished reading |
| `Socket` | Socket and TCP state | Close the socket or return the handle per pool contract |
| JDBC `Connection` | Connection handle/connection pool | Call `close()` to return to the pool or close per driver behavior |
| `DirectByteBuffer` | Off-heap direct memory region | Bound and manage via API/runtime; do not rely on GC timing |
| JNI wrapper | Native allocation/handle | Call the corresponding release function via `close()` or managed scope |

GC reclaims wrapper objects when no longer reachable per corresponding semantics, but that timing is not a deadline for releasing file descriptors, sockets, connections, or native allocations. Use `AutoCloseable` and `try-with-resources` for resources with close APIs; for shared resources, clearly distinguish owners and borrowers.

`System.gc()` is only a request/hint for the JVM to consider running GC; the JVM may ignore or delay it. Calling it does not guarantee external resources are closed and may cause unnecessary pauses or CPU consumption. Finalization is also not a deterministic cleanup mechanism; for new code, use explicit cleanup and treat `Cleaner` solely as an appropriate fallback.

## 8. When does GC run?

GC can be triggered by multiple conditions, such as:

- The allocation region no longer has enough space for a new allocation.
- Heap occupancy exceeds a collector threshold or heuristic.
- The collector needs to complete a concurrent cycle before memory runs out.
- The runtime receives a GC request from an API or tool, if configuration permits handling that request.
- Other internal conditions depending on the collector and JVM version.

There is no simple rule that "every time an object becomes unreachable, GC runs." GC batches many objects in a cycle to reduce overall cost. Timing and frequency depend on allocation rate, live set, heap size, collector, CPU, memory pressure, and pause/throughput goals.

### 8.1. Reclaiming heap does not mean immediately returning memory to the OS

When GC reclaims objects, that heap region primarily becomes capacity the JVM can reuse for subsequent allocations. The JVM may continue holding committed heap to avoid re-requesting memory on future allocations. Some collectors and JVM versions can uncommit or return regions under certain conditions, but timing and degree depend on implementation, collector, heap policy, and load.

Therefore, a decrease in heap used after GC does not guarantee RSS or container working set drops by the same ratio. When evaluating memory footprint, monitor heap used/committed/max simultaneously with RSS/container memory. GC's primary goal is maintaining object allocation and reclamation within the heap; returning memory to the OS is a separate JVM/collector behavior.

### 8.2. Allocation failure and OutOfMemoryError

If the JVM cannot allocate an object despite performing appropriate collection attempts, the application may receive `OutOfMemoryError: Java heap space`. Other scenarios can also cause OOME, such as insufficient native memory for threads or direct buffers, or code creating too many objects/arrays.

OOME does not mean every case is a leak. Causes can include a heap budget that is too small, concurrency/payload exceeding assumptions, unbounded caches, queue backlogs, object retention, or allocation bursts. Inspect the OOME type, GC logs, heap dump, and container memory.

### 8.3. GC overhead and performance

When GC spends a large percentage of time collecting while reclaiming very little capacity, the application can slow down severely. HotSpot may throw `GC overhead limit exceeded` under certain conditions. This is a signal of heap pressure, not a single root-cause diagnosis.

If GC runs continuously while the live set is close to heap capacity, the heap may be insufficient for the workload or retained memory may exist. If the allocation rate is high while the live set is low, examine allocation churn and collector cost before deciding to increase the heap or change code.

## 9. Common collectors and trade-offs

There is no single best collector for every workload. Selection depends on latency goals, throughput, heap size, CPU budget, JDK version, and operational capabilities.

| Collector | General characteristics | When to consider |
|---|---|---|
| Serial GC | Single-threaded GC, simple, has application stop phases | Small applications, small heaps, or low-CPU environments |
| Parallel GC | Optimizes throughput using multiple GC workers; has stop-the-world pauses | Batch or workloads prioritizing total throughput |
| G1 GC | Region-based, balances throughput and pause goals; default on many modern HotSpot server configurations | Diverse server workloads, medium to large heaps |
| ZGC | Low-latency collector performing most work concurrently; can support large heaps | Pause-sensitive applications with an appropriate CPU budget |
| Shenandoah | Collects and relocates objects concurrently across multiple phases to target short pauses | Latency-sensitive workloads on supporting JVMs |

Names, generational features, production support status, and configuration flags depend on the JDK version/vendor. Before choosing, check documentation for the exact version and benchmark with a representative workload. A collector with shorter pauses may consume extra CPU or carry throughput trade-offs; a pause target is not a guarantee that every pause stays below an absolute threshold.

### 9.1. Stop-the-world and pause time

Stop-the-world (STW) is the interval during which application threads are paused so the JVM can execute a phase requiring consistent state. GC pauses can affect request latency, especially p99 when a pause overlaps processing time.

Concurrent collectors reduce part of the work done during STW by running concurrently with application threads. However, concurrent work uses CPU and can compete with the application. If CPU quota is tight, concurrent GC may stretch out or reduce application throughput.

### 9.2. Reading pauses alongside throughput and CPU

Do not optimize pause time alone. Observe:

- Total GC time and cycle count.
- Pause distribution and request p95/p99.
- Completed throughput and CPU usage.
- Allocation rate, live set, and heap occupancy.
- Concurrent GC duration and CPU contention.
- Promotion events, evacuation failures, or allocation stalls depending on the collector.

A configuration that lowers pauses while sharply increasing CPU may not fit a container with a small quota. A high-throughput configuration with long pauses may miss latency SLOs. Evaluate against service objectives.

## 10. Heap budgets in the JVM and containers

GC operates on the Java heap, but a container's memory limit applies to the total process/container memory as measured by the deployment environment. You cannot set `-Xmx` equal to the entire memory limit and assume the JVM will not exceed the limit.

Total process memory can include:

- Java heap: objects and arrays allocated on the heap.
- Metaspace: class and classloader metadata.
- Code cache: machine code compiled by JIT.
- Thread stacks: stacks of platform threads and related structures.
- Direct buffers and native allocations.
- JNI/native library memory, memory mappings, and runtime memory regions.
- Other JVM and operating system overheads.

### 10.1. Distinguishing heap used, committed, and max

- **Heap used:** the amount of heap currently in use at measurement time.
- **Heap committed:** the amount of heap the JVM has committed for potential use, which may exceed used.
- **Heap max:** the maximum heap limit the JVM is allowed to use per configuration/ergonomics.

Committed does not mean the entire region is always resident in RAM in the same way across all operating systems. RSS/working set and container memory metrics reflect the process/container perspective; read them alongside heap metrics to understand the whole picture.

### 10.2. Component-based budgeting

A simple budgeting model:

\[
M_{container} \geq M_{heap} + M_{metaspace} + M_{code} + M_{stacks} + M_{direct/native} + M_{overhead} + M_{headroom}
\]

Components fluctuate depending on the application and JVM. Headroom must account for bursts, thread growth, JIT, GC, native allocations, and measurement variance. Do not treat this formula as a fixed ratio for all systems; measure each component and verify under target load.

### 10.3. Budget example

Suppose a container has a 2 GiB memory limit. A preliminary budget might be:

| Component | Assumed budget |
|---|---:|
| Java heap max | 1,100 MiB |
| Metaspace and class metadata | 160 MiB |
| Code cache | 80 MiB |
| Thread stacks | 180 MiB |
| Direct/native allocation | 180 MiB |
| JVM/OS overhead and mappings | 100 MiB |
| Headroom for bursts and variance | 248 MiB |
| **Total** | **2,048 MiB** |

This is only an example to illustrate how to partition the budget. Actual values must be based on measurements, thread count, native libraries, load, and memory limit. `-Xmx1100m` does not guarantee the process uses only 1,100 MiB; off-heap portions must still be accounted for.

## 11. Monitoring GC and heap in operations

A useful dashboard should combine heap, GC, CPU, latency, and container memory:

| Group | Metric | Diagnostic question |
|---|---|---|
| Heap | Used, committed, max, occupancy | Is the heap approaching its limit or is the live set growing? |
| Allocation | Bytes allocated/sec, allocation by class/site | Which objects are creating allocation pressure? |
| GC | Count, duration, pause, cause, reclaimed bytes | Is GC running frequently or reclaiming little? |
| Live set | Post-GC heap or collector-specific estimate | Is the baseline rising across equivalent load cycles? |
| CPU | Process/container CPU, throttling | Are GC and the application contending for CPU? |
| Latency | p50/p95/p99, timeout, error | Are pauses or allocation stalls affecting requests? |
| Container | RSS/working set, memory limit, OOM event | Is total memory exceeding headroom even while heap has free space? |
| Native memory | Direct buffer, NMT, thread count, library metrics | Where is off-heap pressure originating? |

### 11.1. GC logs

On modern HotSpot JDKs, unified logging can enable GC logs with configuration such as:

```text
-Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags
```

Format and event details vary by version. GC logs help identify collection type, trigger cause, pause duration, occupancy, and certain region details. Do not look only at GC count; inspect reclaimed capacity and post-collection trends.

### 11.2. JFR and heap analysis

Java Flight Recorder can collect events on allocation, GC, threads, CPU, and certain runtime activities with overhead typically suitable for diagnostics when properly configured. A heap histogram shows instance counts and shallow size by class. A heap dump together with dominator tree/path to GC roots helps identify objects retaining memory.

Heap dumps can be large and contain sensitive data; proper collection, storage, and access procedures are required. In production, you can start with metrics/JFR/histograms before deciding whether a heap dump is necessary.

### 11.3. Do not conclude from a single metric

For example, high heap used does not necessarily mean a leak: the JVM may retain committed heap for reuse. High GC count is not necessarily a bug if pauses are low and throughput is stable. Low CPU does not prove GC is healthy if the application is blocked on I/O. Combine trends and measurement scopes before concluding.

## 12. Investigation example: heap nearly full while GC reclaims very little

An API begins timing out after running for several hours. Dashboards show heap used steadily climbing, GC running more frequently, yet after each cycle heap remains near the previous level. Throughput drops and p99 latency increases.

Investigation workflow:

1. Compare load, concurrency, and payload over equivalent time intervals.
2. Read GC logs to identify the collector, collection type, pauses, and reclaimed memory.
3. Compare post-collection live-set estimates across multiple cycles.
4. Use JFR or a heap histogram to find classes with rapidly growing counts/sizes.
5. If needed, capture a heap dump and use dominator tree/paths to GC roots to find the owner retaining objects.
6. Check caches, static maps, queues, sessions, listeners, `ThreadLocal`, and callbacks.
7. Fix the lifecycle or bound the data-retaining structure; re-run an equivalent workload to confirm the live set stabilizes.

If the live set is high but legitimate and scales with concurrency, you may need to adjust the heap budget or limit concurrency. If the live set grows due to entries that are no longer needed, increasing `-Xmx` only delays the next heap exhaustion. Distinguish the two situations using reference analysis.

## 13. Process for selecting and tuning GC

1. **Define goals:** throughput, p99 latency, pause duration, memory footprint, or cold-start.
2. **Establish a baseline:** record JDK, collector, JVM flags, heap max, container memory/CPU limits, and workload.
3. **Measure current state:** heap occupancy, allocation rate, live set, GC duration, CPU, and latency.
4. **Identify the bottleneck:** distinguish allocation churn, retained memory, insufficient heap, CPU throttling, or native memory pressure.
5. **Change one factor at a time:** change only the collector, heap size, or one related parameter group per experiment.
6. **Run a representative workload:** include warm-up, steady-state, burst, and cool-down phases.
7. **Compare across multiple runs:** use the same environment, same data, and same measurement method.
8. **Verify headroom:** ensure heap and native memory do not push the container to OOM.
9. **Roll out with observability:** monitor GC, latency, CPU, RSS, and errors after the change.

Do not copy an entire set of JVM flags from another system without understanding the goals and versions. Many flags are implementation-specific and can change semantics across JDK releases. Start from the JVM's default ergonomics, measure, and only then tune intentionally.

## 14. Common misconceptions

- **Objects no longer used are GC'd immediately:** GC does not run per object and has no reclamation deadline.
- **Circularly referenced objects cannot be collected:** tracing GCs can collect cycles that have no path from a root.
- **High heap used is always a leak:** it may be a legitimate live set, a warmed-up cache, or committed heap kept for reuse.
- **High allocation rate is always a leak:** short-lived objects can be collected rapidly while the live set remains stable.
- **Calling `System.gc()` guarantees reclamation:** it is not a guaranteed command and can slow the system down.
- **GC closes files/sockets/connections:** GC manages heap objects; off-heap resources require explicit cleanup.
- **Concurrent GC has zero pauses:** concurrent collectors can still have STW phases.
- **A low-pause collector is always better:** pause, throughput, CPU, and memory overhead must be balanced.
- **`-Xmx` is the container memory limit:** the process also has metaspace, stacks, code cache, direct, and native memory.
- **`SoftReference` is a self-managing cache:** it lacks capacity/TTL and predictable eviction aligned with business requirements.

## 15. Operational principles

- GC determines live objects based on reachability from GC roots, not business intent.
- Objects without a strong reference path from a root can become eligible for collection; actual reclamation timing depends on the collector and runtime pressure.
- Object cycles with no path from a root can still be collected.
- Distinguish allocation rate, live set, and heap occupancy to separate allocation churn from retained memory.
- Use bounded caches/queues/sessions and terminate references according to lifecycle.
- Choose a collector based on latency SLOs, throughput, CPU budget, heap size, and JDK version.
- Monitor GC alongside heap, CPU, latency, RSS, and native memory.
- Set the heap budget within the total container memory budget; preserve headroom for native memory and load fluctuations.
- Close files, sockets, connections, and native resources using explicit cleanup APIs.
- Use GC logs, JFR, histograms, and heap dumps according to the investigation goal; never conclude from a single metric.

The garbage collector helps the JVM reclaim memory of unreachable objects and reuse the heap for subsequent allocations. By understanding GC roots, reachability, collector trade-offs, and memory budgets, operators can distinguish temporary objects from long-retained data, diagnose heap pressure, and configure applications within JVM/container limits.