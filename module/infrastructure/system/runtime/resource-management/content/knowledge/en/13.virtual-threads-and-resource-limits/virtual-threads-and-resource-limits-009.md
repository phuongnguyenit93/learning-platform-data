# Avoiding Migrating Per-Thread Object Pools to Very Large Thread Counts

In applications using platform thread pools, a familiar optimization pattern is holding an object in `ThreadLocal` so each worker reuses that object across many tasks. For instance, each worker keeps its own `StringBuilder`, buffer, or parser. Because worker counts are usually bounded, the number of retained objects stays fairly predictable.

Virtual threads change this assumption. Applications can create one virtual thread per task or per request; concurrent virtual thread counts can be orders of magnitude higher than platform thread counts. If every virtual thread holds a large object in `ThreadLocal`, the number of created and retained objects can scale with live virtual threads. A pooling pattern that saved allocations in a small pool can turn into a source of heap consumption and retention.

In the **RUNTIME_RESOURCE_MANAGEMENT** module, it is necessary to distinguish Java object costs from limits on scarce resources like database connections, sockets, and direct memory. Virtual threads make organizing many blocking tasks more convenient, yet they do not scale CPU, heap, file descriptors, or connection pools proportionally. This lesson explains how to evaluate and replace per-thread object pools when adopting virtual threads.

## 1. Why Was ThreadLocal Pooling Useful with Platform Threads?

In the traditional platform thread pool model, an executor typically maintains a steady set of workers. A worker handles one task and returns to the queue to pick up another. Because the worker is reused, an object attached to the worker can be reused across many executions.

For example, each worker has a `StringBuilder`:

~~~java
private static final ThreadLocal<StringBuilder> BUILDERS =
        ThreadLocal.withInitial(() -> new StringBuilder(256));

String render(String value) {
    StringBuilder builder = BUILDERS.get();
    builder.setLength(0);
    builder.append("value=").append(value);
    return builder.toString();
}
~~~

With a pool of 16 platform workers, the number of `StringBuilder` instances created by this pattern approximates the number of workers that accessed `ThreadLocal`, rather than the number of processed requests. When the builder has a moderate capacity and is reset properly, this approach can reduce repeated allocations.

This pattern relies on implicit assumptions:

- Worker count is bounded and relatively stable.
- Workers are long-lived and execute many tasks.
- Objects can be safely reused across sequential tasks on the same worker.
- State can be fully reset after each use.
- Retained object memory does not grow unboundedly.

These assumptions usually hold in carefully configured platform thread pools. They cease to hold in the same way when every task gets its own virtual thread.

## 2. Virtual Threads Change the Unit of Reuse

Virtual threads are JVM-managed threads scheduled onto a set of platform threads called carrier threads. A virtual thread can be suspended when a supported blocking operation yields its carrier, and later resume on a different carrier. Therefore, task-required state should never rely on the assumption that it always executes on the same carrier.

A common way to create virtual threads is an executor that spawns one virtual thread per task:

~~~java
try (ExecutorService executor =
        Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> handleRequest(request));
}
~~~

This executor is not a pool that reuses virtual threads. Each task executes on a fresh virtual thread; once the task completes, the virtual thread terminates. This is a crucial difference from fixed platform thread pools, where workers persist to handle successive tasks.

Virtual threads have lower overhead than platform threads across many blocking workloads, allowing applications to have vast numbers of live virtual threads simultaneously. Yet every virtual thread still carries state, stack, context, and potentially `ThreadLocal` values. If each thread allocates its own object, object counts can scale proportionally with active tasks.

## 3. Why Can ThreadLocal Object Pools Balloon?

Suppose an application runs 200 platform workers. Each worker holds a 256 KiB buffer in `ThreadLocal`. Total retained buffer memory is roughly:

~~~text
200 x 256 KiB = 50 MiB
~~~

That figure can be acceptable if buffers are continuously reused with bounded capacity.

If that exact pattern moves to virtual threads with 20,000 concurrent virtual threads, theoretical buffer memory could reach:

~~~text
20,000 x 256 KiB = 5,000 MiB
                 ~= 4.88 GiB
~~~

This illustrative calculation assumes every virtual thread accesses the `ThreadLocal` and every buffer reaches 256 KiB. It demonstrates how costs can scale with concurrency rather than platform worker count.

Even if objects are instantiated lazily on first `ThreadLocal` access, every virtual thread performing that access can still retain a separate instance. If a task blocks waiting on the network for a long time, the virtual thread and its `ThreadLocal` value stay alive during the wait. Releasing the carrier to run another virtual thread does not make the waiting virtual thread's `ThreadLocal` value disappear.

Do not watch thread count alone. Calculate:

~~~text
retained memory from thread-local values
  ~= concurrent virtual threads using the value
     x average retained size per value
~~~

Actual footprint also includes object headers, `ThreadLocalMap`, references, buffer backing arrays, and indirectly retained objects. One `ThreadLocal` value can keep an entire large object graph alive.

## 4. ThreadLocal Is Not Forbidden with Virtual Threads

Do not conclude that `ThreadLocal` cannot be used with virtual threads. Virtual threads support `ThreadLocal`, and per-task data can be helpful when carrying context down a blocking call stack.

The issue lies in value type and thread count:

- A request ID or small context may fit well when lifetimes are clear.
- A small `StringBuilder` used only inside a short task may be negligible, though it should be measured.
- A large byte array, parser, codec, or high-capacity buffer can inflate heap sharply when every virtual thread keeps a copy.
- A connection, socket, or resource handle should never be stored in `ThreadLocal` as if virtual threads were fixed reusable workers.

`ThreadLocal` values track the thread lifecycle. When a virtual thread finishes and no references retain it, associated state becomes eligible for GC. Yet while the virtual thread remains alive or waiting, values stay retained. With tens of thousands of concurrent tasks, retention lasts long enough to cause memory pressure.

`ThreadLocal` fits small execution-scoped context; it does not automatically act as a bounded global pool.

## 5. Distinguishing Object Pools from Resource Pools

Two kinds of pools are often conflated despite having distinct purposes:

| Pool Type | Managed Objects | Why It Exists | How to Bound |
|---|---|---|---|
| Object pool | Recreated Java objects such as builders, parsers, DTOs | Aims to reduce creation/GC cost when measured as significant | Bound idle count, object size, and borrowers |
| Resource pool | Scarce or expensive-to-create resources like DB connections | Protects external system limits or native resources | Bound total resources, wait times, and timeouts |

For small, cheap objects, fresh allocation is usually the simplest choice. The JVM allocates short-lived objects efficiently, and GC is tuned for that lifecycle.

For database connections, establishing a connection can involve TCP handshakes, TLS, authentication, and database-side resources. Connection pools exist to limit total connections and reuse them. Virtual threads do not make databases accept more connections, so connection pools remain essential.

A helpful principle: **never keep an object alive solely because it came from a `ThreadLocal`; only pool resources when resource limits apply or measurements prove reuse brings real benefit.**

## 6. Start with Local Allocation

When removing a `ThreadLocal` object pool, try allocating the object within task scope first. Example:

~~~java
String render(String value) {
    StringBuilder builder = new StringBuilder(256);
    builder.append("value=").append(value);
    return builder.toString();
}
~~~

The object's lifetime matches a single call. Once the method returns and no references remain, GC can reclaim the object. For small objects, allocation paths are cheap and often optimized by the JIT.

Do not automatically pool objects merely because a profiler shows many allocations. Inspect bytes allocated per operation, allocation rate, GC CPU, pauses, and latency. A high volume of tiny, short-lived objects can be cheaper than a pool holding large objects throughout I/O wait periods.

If an object is genuinely expensive to initialize, benchmark the options:

- Create fresh per task.
- Create one instance scoped to an operation and reuse it within that operation.
- Use a bounded pool with explicit lease contracts.
- Use immutable caches or shared data structures if safely shareable.

## 7. Reuse Within Task Scope Rather Than Thread Scope

A safer alternative is creating an object once per task and reusing it across multiple steps of that task. When the task completes, nothing holds it inside a thread-local cache.

Example:

~~~java
Result process(Input input) {
    StringBuilder builder = new StringBuilder(512);
    Parser parser = new Parser();

    Header header = parser.readHeader(input);
    builder.append(header.name());

    Payload payload = parser.readPayload(input);
    builder.append(payload.summary());

    return new Result(builder.toString(), payload);
}
~~~

This is an illustrative example; `Parser` and data types are application-defined. Even if the parser holds mutable state, only one task uses that instance. No synchronization across virtual threads is needed, and no pool keeps the parser alive after the task ends.

If a task processes multiple records, it can reuse a builder or buffer inside its own loop. Retained objects then scale with active task count and task size; concurrency and payload sizes must still be controlled.

## 8. Beware Buffers Whose Capacity Grows on Large Data

A common object-pool bug is resetting content without shrinking capacity. For instance, `StringBuilder.setLength(0)` clears logical contents while its backing array retains expanded capacity after an unusually large request.

If the builder sits in `ThreadLocal`, one outlier request causes that worker to retain an oversized buffer long term. With virtual threads, if many large requests run concurrently, many oversized buffers can coexist.

When reusing buffers, enforce a retention threshold:

~~~java
private static final int MAX_RETAINED_CAPACITY = 32 * 1024;

static String render(String value) {
    StringBuilder builder = new StringBuilder(256);
    builder.append("value=").append(value);

    String result = builder.toString();

    if (builder.capacity() > MAX_RETAINED_CAPACITY) {
        // Do not return oversized builders to a reuse cache.
    }

    return result;
}
~~~

The snippet above only illustrates a capacity policy; since `builder` is a local variable, no cleanup or pool return is needed. In a real pool, objects exceeding the threshold should be discarded rather than retained. Base thresholds on payload distributions and memory budgets.

For byte arrays or `ByteBuffer`, watch backing storage size, direct memory, and release semantics. A tiny wrapper object can retain a massive underlying memory region.

## 9. When Does a Shared Object Pool Still Make Sense?

If profiling reveals high initialization costs, a shared bounded pool can be justified. However, the design must account for many virtual threads requesting resources simultaneously.

A shared pool must define:

- Maximum total retained objects.
- Maximum concurrent borrowers.
- Behavior when empty: timed wait, rejection, or bounded creation.
- Behavior when returning an object to a full pool.
- State reset and scrubbing of sensitive data.
- Handling exceptions, cancellation, and shutdown.
- Metrics for idle, borrowed, created, and discarded objects plus wait times.

Never use an unbounded queue to hold returned objects. A pool with bounded idle capacity can still allow unbounded borrowers if code creates new objects whenever the pool is empty. Design those two bounds separately.

Shared pools can also introduce contention. If each task uses an object for only a few microseconds yet contends on locks to acquire/release, coordination overhead can exceed fresh allocation cost. Benchmark at production-like concurrency.

## 10. Bound Resource Concurrency Instead of Virtual Thread Count

Virtual threads make blocking code easier to write, yet underlying resources remain finite. Suppose a database permits only 80 concurrent connections. If 10,000 virtual threads call the database concurrently, they can create massive waiter piles around the connection pool.

Connection pools must still cap connections. Additionally, control how many requests/tasks can enter database operations and configure connection wait timeouts. Never raise max pool size merely because virtual thread count increased.

A semaphore can bound concurrent operations against a resource:

~~~java
private final Semaphore databasePermits = new Semaphore(80);

Result loadData(Key key) throws InterruptedException {
    if (!databasePermits.tryAcquire(200, TimeUnit.MILLISECONDS)) {
        throw new ServiceOverloadedException(
                "Database concurrency limit reached");
    }

    try {
        return queryDatabase(key);
    } finally {
        databasePermits.release();
    }
}
~~~

This example uses 80 operations and a 200 ms wait for illustration. Real values must derive from connection pools, database capacity, request deadlines, and SLOs. In real applications using a `DataSource` connection pool, align the semaphore with connection limits so the two mechanisms do not diverge.

A semaphore placed inside a task only bounds tasks that acquire a permit; if thousands of virtual threads are spawned first and then wait for permits, they still consume memory. Under heavy load, enforce admission before creating virtual threads or use ingress controls with bounded queues/deadlines. A semaphore bounds concurrency, not automatically total waiting requests.

## 11. Admission Control Before Creating Virtual Threads

`Executors.newVirtualThreadPerTaskExecutor()` creates one virtual thread per submitted task and does not use a bounded queue like `ThreadPoolExecutor` with `ArrayBlockingQueue`. If producers are unbounded, the application can spawn too many virtual threads waiting on resources or dependencies.

A simple pattern acquires a permit at the ingestion layer before submitting the task:

~~~java
final class RequestDispatcher implements AutoCloseable {
    private final Semaphore admitted = new Semaphore(500);
    private final ExecutorService executor =
            Executors.newVirtualThreadPerTaskExecutor();

    boolean dispatch(Request request) {
        if (!admitted.tryAcquire()) {
            return false; // Caller returns appropriate overload status.
        }

        try {
            executor.execute(() -> {
                try {
                    handle(request);
                } finally {
                    admitted.release();
                }
            });
            return true;
        } catch (RejectedExecutionException rejected) {
            admitted.release();
            throw rejected;
        }
    }

    @Override
    public void close() {
        executor.close();
    }
}
~~~

This example assumes `Request`, `handle`, and overload responses are defined by the application; the limit of 500 is illustrative only. It uses virtual thread APIs and `ExecutorService.close()` available since JDK 21. The executor is tied to the dispatcher's lifecycle. On older JDKs lacking `close()`, call `shutdown` and `awaitTermination` per application shutdown policy.

The critical point is acquiring the permit before creating the task and releasing it in `finally`. If the executor rejects `execute`, release the permit as well. When a request is rejected at admission, the caller should respond fast or apply deadline-bounded backpressure rather than spawning a new virtual thread solely to wait for admission.

In HTTP systems, admission control can sit at the server, gateway, or application layer. Sum concurrency across all replicas rather than looking at one process alone.

## 12. CPU-Bound Work Still Needs Bounded Parallelism

Virtual threads suit blocking tasks, yet do not add CPU cores. If each virtual thread runs a long CPU-bound calculation, thousands of virtual threads compete over available CPUs, increasing runnable queues, context switching, and latency.

Bound CPU-bound sections with a finite-parallelism executor or semaphore. Example:

~~~java
private final Semaphore cpuPermits =
        new Semaphore(Runtime.getRuntime().availableProcessors());

Result calculate(Input input) throws InterruptedException {
    cpuPermits.acquire();
    try {
        return expensiveCalculation(input);
    } finally {
        cpuPermits.release();
    }
}
~~~

The example uses the CPU count visible to the JVM as a starting point. Inside containers, verify the JVM detects CPU quotas accurately; benchmark to pick appropriate values and leave headroom for GC or background work.

If multiple CPU task types share semaphores, allocate budgets explicitly. Independent per-component limits can sum past the process's actual CPU budget.

## 13. Context and ThreadLocal in Virtual Threads

`ThreadLocal` can still store per-virtual-thread context, such as request IDs or tracing metadata. Because a virtual thread maps to one task, context does not bleed across tasks via worker reuse like in platform thread pools. However, values still occupy memory for as long as the virtual thread lives.

Watch out for:

- Store only small, immutable, or clearly scoped data.
- Never keep large request/response payloads in `ThreadLocal` unnecessarily.
- Never store connections, file handles, or large buffers as per-thread caches.
- Clear values when scope ends if threads can live long or code is shared with platform workers.
- Avoid copying large contexts via `InheritableThreadLocal`.
- Never use `ThreadLocal` assuming a virtual thread stays on the same carrier.

`InheritableThreadLocal` can propagate values from parent threads to child threads via inheritance rules. If the value is a mutable object, shared references can cause unintended interference; if large, many child threads can keep the same object graph alive longer than expected. Choose context propagation deliberately and verify framework behavior.

For scoped contexts needing no mutable state, consider `ScopedValue` on JDKs supporting that API. Whichever mechanism is used, never turn context propagation into storage for long-lived resources.

## 14. Do Not Use Virtual Threads as Reused Workers

A common migration mistake is trying to build a virtual thread pool to keep each thread long-lived and reused like a platform worker. The virtual thread model is built around creating one thread per task and terminating when the task ends.

Do not pool virtual threads to save thread creation overhead. Instead manage:

- Admitted task counts.
- Concurrent operations per dependency.
- CPU parallelism for CPU-bound segments.
- Queue sizes and wait durations.
- Heap, direct memory, and buffer budgets.
- Timeouts, cancellation, and shutdown.

If you need to pool a resource, pool that resource itself. If you need to bound work, use admission control, semaphores, or suitable executors. Never keep virtual threads alive artificially merely to retain an object in `ThreadLocal`.

## 15. Monitoring Signals of Per-Thread Pooling Pressure

After migrating to virtual threads, watch these signals:

| Signal | What to Inspect |
|---|---|
| Heap live set grows with concurrent virtual threads | `ThreadLocal` values or contexts retaining large objects |
| Allocation rate spikes with traffic | Each task creates its own buffers/parsers; evaluate size and lifetime |
| Heap steady while direct memory grows | `DirectByteBuffer` or native resources being retained |
| GC overhead rises with concurrent requests | Per-task object graphs too large or retained too long |
| Connection pool pending rises | Virtual threads waiting on finite resources |
| CPU runnables climb and latency degrades | Unbounded CPU-bound tasks |
| `ThreadLocalMap`/values occupy large heap dump share | Per-thread caches multiplied by virtual thread count |
| Pool waits or lock contention grow | Shared pool becoming a bottleneck |

JFR, heap dumps, allocation profiling, and connection pool metrics help locate the source. In heap dumps, inspect instance counts per class, the dominator tree, and reference paths from `ThreadLocalMap` to values. Compare low load against high concurrency to determine whether object counts scale with virtual threads or business data volume.

Do not diagnose a memory leak merely from rising heap usage during a burst. Compare post-GC occupancy and live set after load drops, and check whether tasks and `ThreadLocal` values remain retained.

## 16. Benchmarking Before and After Removing Pools

Never remove or retain an object pool purely by rule of thumb. Measure with representative workloads:

1. Run a baseline with the current `ThreadLocal` pool.
2. Run an approach allocating objects locally per task.
3. If the object is genuinely expensive, run a shared bounded pool approach.
4. Keep payloads, concurrency, JDK, collector, and CPU/memory quotas identical.
5. Measure throughput, p50/p95/p99 latency, allocation rate, GC CPU/pauses, and live set.
6. Measure pool acquire waits, contention, idle/borrowed objects, and direct memory if applicable.
7. Run steady-state, spike, soak, and recovery tests.
8. Verify retained object counts after concurrency drops.

Use JMH and allocation profilers for microbenchmarks; for services, add end-to-end load tests. A variant with lower bytes/op is not automatically better if it raises lock waits or retains heap longer.

Also test workloads where many virtual threads sit parked waiting on I/O. That is when `ThreadLocal` values can remain retained long even though carrier threads have moved on to other work.

## 17. Migration Workflow from ThreadLocal Pools

A practical workflow:

1. **Inventory `ThreadLocal` usage:** find `ThreadLocal`, `InheritableThreadLocal`, and libraries caching per thread.
2. **Classify values:** small contexts, scratch objects, large buffers, parsers, connections, or native resources.
3. **Measure baseline:** virtual/platform thread counts, allocations, heap live set, direct memory, GC, and latency.
4. **Remove unnecessary caches:** try local allocation for small, short-lived objects.
5. **Move reuse to task scope:** reuse within one task instead of holding per thread.
6. **Keep justified resource pools:** bounded connections/direct resources still use pools or semaphores with clear capacity.
7. **Add admission control:** limit tasks prior to creating virtual threads if workloads can build large wait piles.
8. **Configure timeouts:** bound resource waits and cancel expired tasks.
9. **Re-measure:** compare allocations, live set, pool waits, CPU, and latency under identical workloads.
10. **Test cleanup:** verify exceptions, cancellation, and shutdown release permits/resources exactly once.

Do not change all `ThreadLocal` instances simultaneously if multiple components rely on them. Change one group at a time, observe metrics, and preserve rollback paths so you know which change impacted memory or latency.

## 18. Review Checklist

- [ ] Identified which `ThreadLocal` fields hold per-worker object pools.
- [ ] Calculated how many values can exist at peak concurrent virtual threads.
- [ ] Avoided assuming virtual threads are reused like platform workers.
- [ ] Avoided using `ThreadLocal` as per-thread caches for large buffers without measurement.
- [ ] Tried local allocation for small, short-lived objects before pooling.
- [ ] Discarded or capped oversized buffers when returning to pools.
- [ ] Bounded shared object pools explicitly for both idle items and borrowers.
- [ ] Kept resource pools for databases/sockets/direct resources bounded to actual capacity.
- [ ] Enforced admission control before creating excessive virtual threads.
- [ ] Guaranteed semaphores/permits release in `finally` and on executor rejections.
- [ ] Bounded CPU-bound work with separate parallelism limits.
- [ ] Kept `ThreadLocal` contexts small, properly scoped, and cleaned up.
- [ ] Monitored heap live set, allocations, GC, pool waits, and pending dependencies.
- [ ] Benchmarked steady-state, spike, soak, and recovery scenarios.

When migrating to virtual threads, shift reuse thinking from "each worker keeps an object" to "which objects does a task need, for how long, and which resources are genuinely scarce." Small objects can usually be allocated per task and reclaimed by GC; expensive or finite resources still need pools and concurrency limits. Keeping these two decisions distinct lets you leverage virtual threads without multiplying memory by thread count.
