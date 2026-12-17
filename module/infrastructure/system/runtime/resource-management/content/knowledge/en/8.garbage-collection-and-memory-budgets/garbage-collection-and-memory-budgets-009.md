# Limitations of System.gc and Forced Reclamation Approaches

When the heap climbs high, many developers try calling `System.gc()` hoping the JVM will immediately free memory. This rarely fixes the root cause. `System.gc()` only sends a hint requesting that the JVM consider running garbage collection; the JVM may ignore, delay, or process it according to collector policy. Even if a GC cycle runs, only objects that are no longer reachable can be reclaimed. Objects still retained by caches, static fields, threads, queues, or long-lived references will continue occupying the heap.

In runtime applications, three activities must be distinguished: reclaiming unused Java objects, releasing off-heap resources such as files/sockets/native memory, and returning committed memory regions to the operating system. These three have different lifecycles and mechanisms. Calling GC neither replaces explicit resource closing nor guarantees an immediate drop in process RSS.

## 1. What does garbage collection reclaim?

The garbage collector (GC) manages object lifecycles on the Java heap. The JVM identifies which objects remain reachable from GC roots and keeps them alive; unreachable objects can be reclaimed during an appropriate GC cycle.

GC roots typically include references from active thread stacks, static fields, certain internal JVM structures, JNI references, and other reference origins managed by the runtime. An object may no longer be needed by business code yet remain reachable through a root.

```text
GC Roots
   |
   +--> static cache --> Map --> Entry --> Value
   |
   +--> thread stack --> local variable --> RequestContext
   |
   +--> active thread --> ThreadLocalMap --> Context
   |
   +--> JNI global reference --> Native wrapper

Object with no path from any GC root
   --> eligible for garbage collection
```

### 1.1. Eligible for GC does not mean already reclaimed

When an object is no longer reachable, it becomes eligible for garbage collection. That is merely the condition allowing the collector to reclaim it, not a promise that it will be freed immediately.

GC runs according to JVM algorithms and policies. Some objects are only discovered in a later cycle; some survive multiple cycles via references; some require finalization or reference queue handling under dedicated mechanisms. Therefore, do not write application logic assuming an object is reclaimed right after a reference variable leaves scope.

### 1.2. GC does not close every resource

GC primarily manages heap objects. A Java object may wrap an operating system or native resource, yet the object becoming unreachable does not mean that resource is released immediately.

Examples:

- `InputStream.close()` closes the stream and frees the handle/file descriptor per the implementation's contract.
- `Connection.close()` typically returns the connection handle to the pool.
- `ExecutorService.shutdown()` stops accepting new tasks and lets the executor finish running tasks according to policy.
- Native buffers or direct memory must be managed per the API and lifecycle of the corresponding allocator/buffer.

Use `try-with-resources`, `close()`, `release()`, or appropriate lifecycle hooks. Do not wait for GC to close files, sockets, connections, executors, or off-heap locks.

## 2. What does `System.gc()` actually do?

`System.gc()` is a hint asking the JVM to run garbage collection. The API does not guarantee that GC will run, run immediately, reclaim a specific object, or return heap to the operating system.

```java
System.gc();
```

This call takes no list of objects to reclaim. The JVM still determines reachability itself, chooses the collector, and decides execution behavior based on configuration, heap state, runtime policy, and startup flags.

### 2.1. No guarantee of a specific Full GC

In some JVMs/collectors, an explicit GC request may trigger a major collection cycle or a concurrent cycle. In other configurations, the request may be disabled or handled differently. Behavior depends on implementation, collector, and JVM flags.

For example, HotSpot offers `-XX:+DisableExplicitGC` to ignore explicit GC requests. Some collectors/configurations have flags controlling how explicit requests are processed. Do not assume all JVMs handle `System.gc()` identically.

### 2.2. Can cause pauses and hurt throughput

An explicit GC can impose CPU cost and pause duration depending on the collector. With collectors having stop-the-world phases, in-flight requests can be paused. Even concurrent collectors need CPU to mark, sweep, or process references; that CPU competes with the application workload.

Calling `System.gc()` per request or after every small batch can introduce extra pauses, lower throughput, raise tail latency, and cause fluctuating processing times. Calling GC does not shrink an object graph if objects remain reachable.

### 2.3. Cannot target specific objects for reclamation

No standard Java API allows requesting GC to reclaim one exact object or group of objects. `System.gc()` only suggests an overall collection per JVM policy.

If a cache retains references to millions of objects, modify the cache: eviction, TTL, maximum size, or removing unneeded entries. Calling GC while the cache still holds references cannot reclaim those objects.

### 2.4. No guarantee that heap committed or RSS shrinks

After GC reclaims objects, the JVM may keep committed heap regions to reuse for subsequent allocations. Consequently:

- Heap used may drop after GC.
- Heap committed may stay unchanged.
- Process RSS may not drop proportionally.
- Native memory, thread stacks, direct buffers, or page cache may still remain in use.

Returning memory to the operating system depends on the collector, JVM, region layout, timing, and uncommit policies. Do not use an immediate RSS drop after `System.gc()` as the sole criterion for whether GC succeeded or failed.

## 3. Why does `System.gc()` usually fail to solve memory pressure?

Memory pressure stems from varied causes. If the pressure type is misidentified, calling GC may achieve nothing or worsen the situation.

| Symptom | Possible cause | Appropriate remediation |
| --- | --- | --- |
| High heap used across multiple GC cycles | Objects still reachable or genuinely large live set | Trace GC roots, caches, queues, ThreadLocals, and object graphs |
| High allocation rate, heap swinging rapidly | Heavy temporary objects from requests, boxing, Strings, or serialization | Reduce hot-path allocations, batch sensibly, measure bytes/request |
| Old generation growing steadily | Long-lived objects, unbounded caches, or unintended retention | Heap dump, dominator tree, eviction, and lifecycle cleanup |
| Container OOM despite heap not full | Native memory, direct buffers, thread stacks, or off-heap memory | Measure RSS, NMT, direct memory, and container memory |
| Growing file descriptors/sockets | Unclosed handles, connection churn, or leaks | Explicit closing, audit pools and descriptor counts |
| High committed heap after GC | JVM retains heap for reuse or has not uncommitted regions | Track used/committed/max and collector policies |
| High GC pauses | Heap pressure, large allocations, or ill-suited config/workload | Analyze GC logs/JFR and address root causes |

### 3.1. Objects remain reachable

An object cannot be reclaimed while a strong reference path exists from a GC root. Common retention sources include:

- Unbounded static collections or singleton caches.
- Listeners, callbacks, or registries left unregistered.
- `ThreadLocal` on a thread pool not cleared via `remove()` after requests.
- Queues holding tasks or payloads when consumers fall behind.
- Session/request contexts stored in long-lived fields.
- Collections holding views or references to unexpectedly large data.
- JNI global references or native integrations retaining wrapper objects.

In these cases, calling GC frees nothing. Sever the reference or adjust the owner/lifecycle.

### 3.2. Allocation churn

Applications can generate massive amounts of short-lived objects. GC reclaims them, yet still must bear allocation and collection overhead. When allocation rate outpaces collector capacity, pauses or CPU overhead climb.

Optimization must target allocation call sites: boxing in loops, String concatenation, collection copying, payload parsing, intermediate objects, or oversized request contexts. `System.gc()` does nothing to reduce the objects allocated on the next request.

### 3.3. Native memory and container limits

The Java heap is only one portion of process memory. Container memory can also include metaspace, code cache, direct buffers, thread stacks, JNI/native allocations, and other runtime areas. If a container hits its memory limit, the kernel can OOM-kill the process even before the heap hits `-Xmx`.

In that situation, explicit GC may not reclaim the region causing pressure. Monitor RSS, container working set, direct buffer pools, thread counts, and Native Memory Tracking where possible.

## 4. Reference mechanisms in Java

Java provides several reference types with differing semantics. They influence reachability and can be processed by the collector under memory pressure. They are not substitutes for explicit ownership management.

### 4.1. Strong reference

A strong reference is the standard reference type. While an object remains reachable via strong references from a GC root, GC does not reclaim it.

```java
List<byte[]> cache = new ArrayList<>();
cache.add(new byte[10_000_000]);
```

As long as `cache` stays reachable and entries are not removed, the byte array stays alive. Calling `System.gc()` will not make this array disappear.

### 4.2. WeakReference

`WeakReference` does not keep its referent alive merely because the weak reference exists. Once the object loses strong references and soft references strong enough to hold it, the collector can clear the weak reference and enqueue it into a `ReferenceQueue` if registered.

Weak references are useful for registries or metadata tied to an object's lifecycle. They are poorly suited for caches needing stable hit rates because entries can vanish after GC without predictable size or time policies.

```java
ReferenceQueue<MyValue> queue = new ReferenceQueue<>();
WeakReference<MyValue> reference =
        new WeakReference<>(new MyValue(), queue);

MyValue value = reference.get();
if (value == null) {
    // Referent is no longer available.
}
```

In this example, without storing a strong reference to `MyValue`, the object can become eligible for GC right after creation. Whether `get()` returns the object or `null` depends on when the collector runs; never use weak references to drive mandatory business logic.

### 4.3. SoftReference

Soft references allow the JVM to retain a referent for a period while memory is ample and clear it when memory is needed. Exact clearing timing and policies depend on the JVM implementation; applications get no SLA on when a soft reference is cleared.

Previously, soft references were often used for caches. In modern systems, caches should enforce explicit maximum size/weight, TTL, and eviction policies. `SoftReference` does not provide predictable control over memory budgets, hit rates, or behavior under pressure.

If using soft references, the application must still handle `get()` returning `null` and recreate data appropriately. Never treat soft references as a guarantee that cached items stay until the heap nears full.

### 4.4. PhantomReference and ReferenceQueue

`PhantomReference` does not allow retrieving the referent via `get()`; `get()` always returns `null`. It can be used to detect when an object has reached the phantom reachable stage and coordinate off-heap cleanup in specialized designs.

Phantom references must be registered with a `ReferenceQueue` with a worker processing the queue. Processing can occur late; do not rely on it to close files/sockets promptly or satisfy timeouts. For native resources, prefer explicit lifecycle management APIs; phantom references belong only in specialized, verified designs.

### 4.5. Comparing reference types

| Reference type | Keeps object alive like a strong reference? | When can it be cleared? | Typical use |
| --- | --- | --- | --- |
| Strong | Yes | When no strong reachability path remains | Standard object usage |
| Soft | Conditionally, per JVM memory pressure policy | JVM decides when memory is needed | Recreable caches, though hard to control |
| Weak | Does not keep referent alive without strong/soft reachability | Collector processes weakly reachable objects | Object-bound registries or metadata |
| Phantom | Does not allow accessing referent | After object becomes phantom reachable and processed | Coordinating specialized cleanup via queues |

Reference processing order and clearing timing depend on the collector. Code must not assume GC processes all reference types at a fixed moment.

## 5. Finalization is not a way to force reclamation

Finalizers are a legacy mechanism letting a class define `finalize()` for the JVM to potentially invoke before reclaiming an object. This mechanism has non-deterministic execution timing, can slow down GC, and carries serious security, performance, and object-resurrection flaws.

Finalization has been deprecated for removal since JDK 18 toward full removal from the Java platform. Do not use `finalize()` to close files, sockets, connections, or native memory.

### 5.1. Why are finalizers unreliable?

- No guarantee when a finalizer will execute.
- Finalizers can run on a dedicated thread and build up a backlog.
- Exceptions thrown by finalizers are not propagated normally to callers.
- Objects can be resurrected by storing `this` into a static field or elsewhere.
- Finalization can increase latency and complicate reachability.
- The process may exit before finalizers run.

### 5.2. Using Cleaner as a last-resort safeguard

`java.lang.ref.Cleaner` provides a way to register a cleanup action when an object is found unreachable under Cleaner semantics. Cleanup actions run asynchronously on a Cleaner-managed thread at indeterminate times.

Cleaner can serve as a safety net for native resources, yet never replaces explicit `close()`. Cleanup actions must not hold a strong reference to the registered object, or they inadvertently prevent the object from becoming unreachable.

Cleanup actions should be brief, thread-safe, and throw no exceptions. If an action throws an exception, Cleaner ignores it; callers do not receive cleanup errors as they would from an ordinary `close()` call. Consequently, if native cleanup errors must be reported, the action must log/record them through proper diagnostics without blocking the Cleaner thread for long.

Skeleton example:

```java
final class NativeHandle implements AutoCloseable {
    private static final Cleaner CLEANER = Cleaner.create();

    private static final class State implements Runnable {
        private long address;

        State(long address) {
            this.address = address;
        }

        @Override
        public synchronized void run() {
            if (address != 0) {
                releaseNative(address);
                address = 0;
            }
        }
    }

    private final State state;
    private final Cleaner.Cleanable cleanable;

    NativeHandle(long address) {
        this.state = new State(address);
        this.cleanable = CLEANER.register(this, state);
    }

    @Override
    public void close() {
        cleanable.clean();
    }
}
```

This is a structural example where `releaseNative` represents a safe native-memory release call. `State` is a standalone object holding no reference to `NativeHandle`, avoiding a retention cycle. Real implementations must handle thread safety, closed state, native call failures, and ensure release happens exactly once.

When a caller calls `close()`, `cleanable.clean()` runs cleanup immediately on the explicit call. If a caller forgets to close, Cleaner can run cleanup after the handle becomes eligible; no deadline is guaranteed. Therefore, still use `try-with-resources`.

## 6. Ways of "forcing GC" to avoid

Several approaches are often tried when heap climbs, yet offer no guarantees and introduce risks:

### 6.1. Calling `System.gc()` repeatedly

Calling GC in loops, on every request, or after every data insertion creates pauses and CPU overhead. If objects stay reachable, heap does not shrink. If allocations continue, GC must process the new objects all over again.

Consider explicit GC only in narrow, specific operational scenarios with metrics proving benefit and latency verified on the exact collector. Never use it as a memory-control mechanism on business paths.

### 6.2. Calling `System.runFinalization()`

This method asks the JVM to run pending finalizers, yet does not guarantee which objects will be finalized or when all finalizers complete. Finalization is deprecated for removal. Do not use this method to release resources.

### 6.3. Assigning variables to `null` to force collection

Setting `null` clears only one reference. An object is eligible for GC only if no other strong reference path remains. Local variables may already be considered dead after their last use by JVM liveness analysis, making manual `null` assignment unreliable for controlling GC.

```java
byte[] data = loadLargePayload();
process(data);
data = null; // Does not guarantee GC runs or heap drops immediately.
```

If an object is still held by a cache, field, closure, task, or thread, setting a local variable to `null` does not resolve retention. Focus on removing unneeded owners/references.

### 6.4. Creating artificial memory pressure to trigger GC

Allocating huge arrays or allocating continuously to "force" the JVM to run GC can trigger `OutOfMemoryError`, container OOM kills, or service outages on live workloads. This is not a safe reclamation technique.

Do not generate artificial allocations in production to trigger the collector. When testing GC behavior, use a strictly bounded test environment with controlled workloads.

### 6.5. Using `finalize()` or Cleaner instead of close

Reachability-driven cleanup mechanisms have indeterminate timing. They do not suit deadlines, transactions, connection pools, or resources that must be returned immediately upon task completion.

## 7. Proper measures to reduce heap usage

For GC to reclaim objects, first terminate usage lifecycles and drop unneeded references. Practical measures:

1. Expire cache entries when TTL ends or maximum size/weight is exceeded.
2. Clear request contexts, listeners, and registry entries after processing.
3. Call `ThreadLocal.remove()` in `finally` on shared worker threads.
4. Drain or bound queues; do not accumulate unbounded payloads when consumers lag.
5. Close streams, sockets, connection leases, and buffer leases via their proper owners.
6. Cut temporary objects and unnecessary allocations on hot paths.
7. Split large batches into short-lived chunks with clear bounds.
8. Shut down tasks and executors per lifecycle; do not hold threads or callbacks longer than necessary.

### 7.1. Bound caches instead of relying on SoftReference

Caches need explicit budgets and eviction policies. For example, define maximum entry count or maximum weight, TTL, and metrics for eviction/hit/miss. When limits are hit, the cache actively evicts entries per policy rather than waiting for the JVM to clear soft references.

If value sizes vary widely, counting entries is insufficient. Estimate approximate weights or byte sizes and bound total weight. Weight estimators need not be exact to the byte, yet must be consistent and calibrated via profiling.

### 7.2. Free request-scoped data

A request can allocate contexts, parsed payloads, result lists, and temporary buffers. Once the request finishes, references to this data must leave queues, callbacks, ThreadLocals, and long-lived fields.

```java
try {
    requestContext.set(context);
    handleRequest(context);
} finally {
    requestContext.remove();
}
```

This pattern is essential when using `ThreadLocal` on thread pools. Worker threads are reused across requests; without clearing context, objects can stay alive indefinitely and even leak data between requests.

### 7.3. Explicitly close off-heap resources

```java
try (InputStream input = Files.newInputStream(path);
     Connection connection = dataSource.getConnection()) {
    process(input, connection);
}
```

This example shows scoped cleanup for streams and connection handles. `Connection.close()` usually returns the connection to the pool per driver/pool contract; it does not necessarily close the physical connection. Closing the pool belongs to a higher-level owner lifecycle.

For direct buffers or native allocations, use lifecycle APIs provided by the library. Do not rely on `System.gc()` or tap unsupported internal Cleaner APIs to force immediate release.

## 8. When might explicit GC be considered?

Explicit GC is not a routine optimization tool, yet rare operational scenarios may warrant evaluation.

For instance, a batch process just finished a phase generating massive temporary objects and is transitioning to a phase with a different memory footprint profile. A single explicit GC during the idle break might be tested if the collector supports it, the object graph has been released, and evidence shows committed heap can be uncommitted or memory pressure reduced.

Before using it, verify:

- Objects from the prior phase are genuinely unreachable.
- How the active collector/JVM handles explicit requests.
- Whether `DisableExplicitGC` or related flags are enabled.
- Whether pause duration, CPU overhead, and latency of the call are acceptable.
- How heap used, committed, RSS, and native memory respond.
- Whether the effect is consistently reproducible in the real deployment environment.

Without data proving clear benefit, letting the JVM manage GC itself is usually preferable. Process boundaries or isolating batch phases into separate workers can release an entire phase's heap deterministically.

## 9. Measuring before and after GC

To evaluate GC, observe multiple metrics together. A single heap-used figure is insufficient.

### 9.1. Heap used, committed, and max

- **Used:** heap capacity currently occupied by objects.
- **Committed:** heap capacity the JVM has committed for potential use.
- **Max:** maximum heap limit the JVM may use per config/runtime.

After GC, used may fall while committed stays flat. The JVM retains committed space to avoid requesting memory again on future allocations. `-Xmx` caps maximum heap; it does not mean the full amount is allocated upfront or returned to the OS right after GC.

### 9.2. GC metrics

Track:

- Count and duration of Young/Minor GC, Old/Major GC, or collector-equivalent phases.
- Total time the application is paused.
- Allocation rate and promotion rate.
- Heap occupancy before/after collection.
- Post-collection live set and trends over time.
- Reference processing counts and time if signs suggest overhead.
- Throughput, p95/p99 latency, timeouts, and error rates.

GC event names and classifications vary by collector and JDK. Read logs according to your active collector instead of forcing one generic terminology across all JVMs.

### 9.3. Native and container metrics

When investigating OOM, add:

- Process RSS and container working set memory.
- Direct buffer counts/capacities.
- Metaspace and code cache.
- Thread counts and estimated stack memory.
- Native Memory Tracking if enabled.
- File descriptor, socket, and connection pool usage.
- Container memory limit and OOM kill status.

If heap used is low while RSS is high, look for off-heap components or committed heap regions. Do not raise `-Xmx` when the container memory budget cannot cover native memory and thread stacks.

## 10. Diagnostic tools

### 10.1. GC logs

GC logs reveal when collections happen, how long they take, and how heap occupancy shifts. On modern JDKs, logging is configured via unified logging, for example:

```text
-Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags
```

This is an example configuration for modern HotSpot JDKs; syntax and tags vary by version/runtime. Collect logs over intervals with representative load and correlate them against request latency.

### 10.2. Java Flight Recorder

JFR records allocations, GC pauses, thread states, lock contention, and many runtime events. This data helps separate allocation churn from retained heap while locating object-creating call sites.

### 10.3. Heap dumps and dominator trees

Heap dumps capture which objects are alive at snapshot time. In Eclipse MAT, histograms and dominator trees highlight collections or objects holding large retained heap. Paths to GC Roots show why objects remain uncollectable.

Heap dumps usually do not fully explain temporary objects reclaimed before snapshot time. To find where objects are allocated, use allocation profiling such as JFR or a suitable profiler.

### 10.4. JMX and MemoryMXBean

JMX `MemoryMXBean` and `MemoryPoolMXBean` expose heap/non-heap usage and memory pool metrics. These metrics work well for dashboards and alerts, provided you understand each pool's scope and collector behavior. `Runtime.freeMemory()` is likewise not a measure of total memory still available to the container.

Example reading heap usage:

```java
MemoryUsage heap = ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();
long used = heap.getUsed();
long committed = heap.getCommitted();
long max = heap.getMax();
```

This is a point-in-time snapshot. To understand trends, sample over time and correlate with GC events, allocations, and traffic.

## 11. Handling `OutOfMemoryError` properly

`OutOfMemoryError` can occur when the JVM cannot allocate a required object after making appropriate reclamation attempts. The cause is not always a full heap.

Common variants:

- `Java heap space`: insufficient heap to allocate an object.
- `GC overhead limit exceeded`: JVM spent an excessive fraction of time on GC while reclaiming too little under collector/JVM conditions.
- `Metaspace`: insufficient metaspace or hitting configured limit.
- `Direct buffer memory`: unable to allocate a direct buffer within runtime limits.
- `unable to create native thread`: OS or process limits prevent spawning another thread.
- Native allocation failure: native memory allocation failed.

Do not catch `OutOfMemoryError` and continue serving requests normally. After an OOM, application state may lack the resources needed to preserve invariants. Record appropriate diagnostics, preserve critical state if possible, and let orchestration/restart policies handle recovery per operational design.

### 11.1. Heap dump on OOM

You can configure the JVM to capture a heap dump on OOM, for example on HotSpot:

```text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/var/log/app/heapdump.hprof
```

The path must have adequate disk space and write permissions. Heap dumps can be huge, contain sensitive data, and spike I/O; maintain proper storage, protection, and retention policies. In containers, verify the target volume has enough space for the dump to complete.

### 11.2. Distinguishing leaks from capacity shortages

If the live set climbs steadily across cycles under identical load, retention/leakage may exist. If the live set stays flat while peak allocations exceed the heap budget during spikes, the issue may be capacity or concurrency. If heap stays stable while RSS climbs, investigate native memory, direct buffers, or threads.

Do not immediately raise the heap on OOM if the container limit cannot support it. Raising `-Xmx` can cause the process to be OOM-killed sooner because total memory exceeds the container ceiling.

## 12. Example: why `System.gc()` does not free a cache

```java
final class ReportCache {
    private static final Map<String, byte[]> CACHE = new HashMap<>();

    static void put(String key, byte[] report) {
        CACHE.put(key, report);
    }

    static void releaseAll() {
        CACHE.clear();
        System.gc();
    }
}
```

Before calling `CACHE.clear()`, the byte arrays remain reachable through the static map. GC cannot reclaim them. After clearing, the arrays are no longer held by the map; absent other references, they become eligible for GC. `System.gc()` still does not guarantee immediate reclamation or that committed heap/RSS will drop.

In real applications, `releaseAll()` should be replaced by a cache with maximum size, TTL, and eviction policies. Clearing an entire cache plus calling explicit GC should never sit on normal request paths.

## 13. Operational checklist

When heap or memory pressure increases, inspect in order:

- [ ] Determine whether heap used, heap committed, RSS, or container working set is climbing.
- [ ] Check whether live set rises continuously across multiple GC cycles.
- [ ] Check allocation rate, GC CPU, pauses, and p95/p99 latency.
- [ ] Trace live objects through GC roots, caches, queues, static fields, and ThreadLocals.
- [ ] Verify collections have size/weight limits and eviction.
- [ ] Verify streams, sockets, connection leases, and buffer leases are closed/returned.
- [ ] Check direct memory, metaspace, thread stacks, and native allocations.
- [ ] Verify container CPU/memory limits and OOM kill status.
- [ ] Test explicit GC only in controlled environments or data-backed operational scenarios.
- [ ] Compare before/after under identical workloads and collector/JDK versions.

## 14. Practical principles

- Treat `System.gc()` as a hint, not a mandatory reclamation command.
- Do not rely on explicit GC to control latency or free specific objects.
- Drop unneeded references and manage caches/queues using explicit budgets.
- Close files, sockets, connections, executors, and native resources explicitly via their owners.
- Use weak/soft/phantom references per their true semantics; never substitute them for cache policies or `close()`.
- Avoid finalizers; use `AutoCloseable` and `Cleaner` solely as last-resort safeguards where appropriate.
- Never manufacture artificial memory pressure to trigger GC.
- Track heap used/committed/max alongside RSS, direct memory, threads, and container limits.
- Use GC logs, JFR, heap dumps, MAT, and JMX to isolate causes before modifying configs.
- When hitting OOM, distinguish heap exhaustion from native/container memory pressure before raising heap.

GC is an automatic mechanism for reclaiming unreachable objects, not a resource-closing tool or an instant memory-release button. `System.gc()` neither guarantees execution nor reclaims specific objects; it can also inflate pauses and CPU overhead. Sustainable management means enforcing ownership, ending resource lifecycles on time, clearing unneeded references, bounding caches/queues, and using heap plus native memory metrics to isolate root causes.