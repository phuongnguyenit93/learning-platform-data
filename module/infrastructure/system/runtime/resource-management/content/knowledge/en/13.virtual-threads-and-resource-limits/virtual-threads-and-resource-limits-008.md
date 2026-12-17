# ThreadLocal and Data Overhead Across Large Virtual Thread Counts

## 1. Why Does ThreadLocal Become an Issue with Virtual Threads?

Virtual threads enable Java applications to serve many concurrent tasks without allocating one platform thread per task waiting on I/O. However, the ability to create many virtual threads does not mean each task can retain unbounded resources.

A virtual thread is still a JVM `Thread` object. It maintains execution state, a stack managed under virtual-thread mechanics, and can hold references to Java objects. When application code or libraries store data in `ThreadLocal`, that data belongs to each individual thread rather than being shared across all virtual threads. Consequently, a pattern that seemed cheap with a few dozen platform threads can become very expensive on the heap when tens of thousands or hundreds of thousands of virtual threads exist concurrently.

This lesson focuses on the relationship between `ThreadLocal`, virtual thread lifecycles, and heap memory. The goal is not to abolish `ThreadLocal` everywhere, but to recognize when it fits, when data multiplies with thread counts, how to manage value lifecycles, and how to measure the impact in JVM/container environments.

> Core principle: virtual threads lower the waiting cost of threads, but they do not make per-thread data free.

## 2. Where Does ThreadLocal Store Data?

### 2.1. One ThreadLocal Key, Many Per-Thread Values

A `ThreadLocal` instance is typically declared once and accessed by many threads. However, each thread holds its own value for that key.

Example:

    private static final ThreadLocal<String> REQUEST_ID =
        new ThreadLocal<>();

    void handle(String requestId) {
        REQUEST_ID.set(requestId);
        try {
            process();
        } finally {
            REQUEST_ID.remove();
        }
    }

If two threads call `handle` with different request IDs, each thread reads the value it set itself. The value is not shared like an ordinary `static` variable.

Conceptually:

- The `ThreadLocal` object serves as the key to look up data.
- Each `Thread` maintains its own mapping table called `ThreadLocalMap`.
- That mapping table stores `ThreadLocal` key and value pairs for that thread.
- Multiple distinct `ThreadLocal` keys accessed on the same thread create multiple entries in that thread's map.

`ThreadLocalMap` is initialized lazily when a thread actually needs to store a `ThreadLocal` value; do not assume every virtual thread immediately carries a populated table upon creation. For instance, if a virtual thread never invokes `get`, `set`, or an operation initializing a local, it retains no value for that `ThreadLocal`.

### 2.2. ThreadLocal Binds to the Virtual Thread, Not the Carrier Thread

A virtual thread can be mounted by the JVM onto one platform thread (carrier), unmounted while waiting, and later mounted onto a different carrier. Application `ThreadLocal` data stays with that virtual thread. It does not turn into the carrier's `ThreadLocal`, nor is it shared with other virtual threads taking turns on the same carrier.

This matters when migrating an application from a traditional thread pool to a virtual thread model:

- In a platform thread pool, a worker thread is reused across many tasks. `ThreadLocal` values can linger after a task ends if code forgets to clear them.
- In a one-virtual-thread-per-task model, the virtual thread typically ends after the task. `ThreadLocal` values follow the virtual thread's lifecycle and become eligible for reclamation once the thread and related references are no longer held.
- A virtual thread can live long, such as while waiting for a connection or a long-lived event. During that wait, `ThreadLocal` values remain retained.

Never infer that a virtual thread shares locals with whichever carrier it happens to run on. From application code's perspective, `ThreadLocal` semantics always follow the current thread, including virtual threads.

## 3. How Memory Overhead Scales with Virtual Thread Count

### 3.1. Estimation Formula

When a `ThreadLocal` is used, the cost is not just the size of the stored value. Total retained memory can be modeled roughly as:

\[
M_{\text{local}} \approx N_{\text{active}} \times
(M_{\text{map}} + M_{\text{entry}} + M_{\text{value}})
\]

Where:

- \(N_{\text{active}}\) is the number of concurrent virtual threads using the `ThreadLocal` under review.
- \(M_{\text{map}}\) is the `ThreadLocalMap` table overhead for each thread that initialized locals.
- \(M_{\text{entry}}\) is the overhead of entries and references inside the map.
- \(M_{\text{value}}\) is the size of the object graph referenced by the `ThreadLocal` value.

This is an estimation model, not an exact JVM byte calculation. Actual size depends on the JDK, architecture, object headers, alignment, count of `ThreadLocal` instances used, and whether values share objects. If a value references a shared object, do not count that whole shared object graph as a private copy per thread; however, each thread still maintains an entry and can extend the lifetime of referenced objects.

The key point is that total tasks run over an entire day is not the direct variable in this formula. Peak heap usage generally depends on concurrent task count and how long each virtual thread retains data. A task waiting on I/O can still hold its full context, buffers, or object graphs inside `ThreadLocal`.

### 3.2. Example: A Small Buffer Becomes a Major Expense

Suppose an application stores a 256 KiB buffer in `ThreadLocal` per virtual thread:

    private static final ThreadLocal<byte[]> SCRATCH =
        ThreadLocal.withInitial(() -> new byte[256 * 1024]);

    void serve(Request request) {
        byte[] buffer = SCRATCH.get();
        decodeAndProcess(request, buffer);
    }

If 100,000 concurrent virtual threads have called `get`, buffer payloads alone consume roughly:

\[
100.000 \times 256\ \text{KiB} \approx 24,4\ \text{GiB}
\]

That number excludes `ThreadLocalMap`, entries, `Thread` objects, stacks, request objects, and the rest of the heap. A container with a lower memory limit faces rapid heap growth, heavy GC activity, or OS/container termination.

Even smaller values add up significantly. For example, 20,000 virtual threads each retaining 8 KiB of private data equals roughly 156.25 MiB of payload alone. Thus, evaluate `ThreadLocal` by multiplying value size by actual concurrency, rather than judging a single object's size in isolation.

### 3.3. Not Every ThreadLocal Creates Heavy Overhead

A `ThreadLocal` holding a short string request ID typically costs far less than one retaining buffers, attribute maps, parsers, caches, or large object graphs. Still, many small `ThreadLocal` values accessed on every virtual thread can produce many entries and references.

An accurate assessment must answer three questions:

1. How many concurrent virtual threads actually initialize this `ThreadLocal`?
2. How many objects does the value retain, and are those objects shared or private copies?
3. How long does the value live: only during a short processing step, across the entire request, or throughout I/O wait times?

Do not draw conclusions solely from how many `ThreadLocal` fields appear in source code. Determine whether they are accessed on live paths and when values get initialized.

## 4. Wasteful Usage Patterns

### 4.1. Using ThreadLocal as a Per-Thread Cache or Object Pool

A classic pattern in platform-thread-pool applications is keeping an expensive object in `ThreadLocal` so workers reuse it across many tasks. When moving to a one-thread-per-task virtual thread model, reuse disappears: each task creates a new virtual thread, initializes a fresh local, and exits. If every task creates its own cache, cache count scales up to concurrent task count.

Unsuitable example:

    private static final ThreadLocal<ExpensiveParser> PARSER =
        ThreadLocal.withInitial(ExpensiveParser::new);

    void process(Input input) {
        PARSER.get().parse(input);
    }

If the parser is large or retains internal buffers, cost scales with virtual threads. Moreover, a parser created on request A's virtual thread is not automatically reused by request B merely because both virtual threads take turns on the same carrier.

Alternatives:

- If the object is immutable and thread-safe, consider a single shared instance.
- If creating the object per operation has acceptable cost, allocate it within the operation's scope with a clear local variable lifetime.
- If pooling an expensive, bounded resource is genuinely needed, use a shared bounded pool with max size, borrow timeouts, and explicit return semantics.
- If only reusing a small buffer, measure allocation and GC before introducing per-thread caching.

Never replace `ThreadLocal` with an unbounded pool. Shared pools must also enforce element caps, wait timeouts, and overload policies.

### 4.2. Holding Large Request Data in ThreadLocal Too Long

A request context can retain many references: authentication info, metadata, payloads, trace spans, user records, or handler objects. If only a request ID is needed for logging yet the whole request context sits in `ThreadLocal`, retention scope exceeds necessity.

Example:

    private static final ThreadLocal<RequestContext> CURRENT =
        new ThreadLocal<>();

    void handle(RequestContext context) {
        CURRENT.set(context);
        callSeveralServices();
        // Without removal, context remains retained until end of thread lifetime.
    }

In long-lived virtual threads, retaining context after the work needing it finishes inflates the live set. Narrow what gets stored, narrow the binding duration, and remove locals at the appropriate exit point.

### 4.3. Confusing ThreadLocal with Resource Limits

`ThreadLocal` does not cap created tasks, connections, or buffers. If 50,000 virtual threads each grab a database connection or allocate buffers, `ThreadLocal` provides zero backpressure.

Bounded resources such as connection pools, sockets, file descriptors, and buffer pools require separate controls:

- Pools with maximum size and borrow wait timeouts.
- Semaphores or admission control capping concurrent tasks entering resource-using sections.
- Bounded queues or load-shedding policies.
- Deterministic resource release via `finally` or try-with-resources.
- Timeouts and deadlines propagated across processing steps.

Virtual threads make representing many waiting tasks cheaper, yet do not raise how many database connections a system can sustain.

## 5. Value Lifecycle: set, get, and remove

### 5.1. Clearing Values When Scope Ends

For reused threads—especially platform threads in executors—`ThreadLocal` values can persist after a task finishes. The safe pattern sets the value and removes it in `finally`:

    private static final ThreadLocal<RequestContext> CURRENT =
        new ThreadLocal<>();

    void handle(RequestContext context) {
        CURRENT.set(context);
        try {
            callBusinessLogic();
        } finally {
            CURRENT.remove();
        }
    }

`remove` deletes the entry for the current `ThreadLocal` from the current thread's local map. If `get` is later called on a `ThreadLocal` with `initialValue`, a value can be re-initialized.

For short-lived per-task virtual threads, once the thread terminates and no references to it remain, the local map and values referenced solely by that thread become eligible for GC. That does not mean lifecycle can be ignored:

- A virtual thread may outlive expectations due to I/O waits, retries, or event waits.
- A processing phase may end earlier than the virtual thread's full lifetime.
- Libraries or application code may run on both platform threads and virtual threads.
- Sensitive data should leave scope immediately once no longer needed.

Therefore, `finally`/`remove` remains good practice when a `ThreadLocal` is scoped to a request or operation. For a `ThreadLocal` spanning an entire short-lived virtual thread, evaluate actual lifetimes rather than adding `remove` mechanically everywhere.

### 5.2. ThreadLocalMap and Stale Entries

In standard Java implementations, `ThreadLocalMap` keys are held via weak references while values are held via strong references. If the `ThreadLocal` key object is garbage-collected while the thread stays alive, the entry can become stale: the key is gone yet the value remains retained until the map performs a suitable cleanup sweep.

This should not be misread as every `ThreadLocal` automatically leaking. However, dynamically creating `ThreadLocal` instances, dropping references to the keys, and leaving threads alive long can keep values alive longer than expected. Prevent this by:

- Preferring `ThreadLocal` instances with clear lifecycles, usually `static final` when a shared key is truly needed.
- Calling `remove` when usage scope finishes.
- Avoiding repeatedly creating new `ThreadLocal` instances per request.
- Never relying on weak-reference keys as a value lifecycle management mechanism.

`static final` gives the key a clear lifecycle without replacing value removal where needed. A `static ThreadLocal` can still retain large values on every live thread.

## 6. InheritableThreadLocal: Watch Data Propagation to Child Virtual Threads

Standard `ThreadLocal` does not automatically propagate values from parent threads to child threads. `InheritableThreadLocal` was designed to copy/pass a value when creating child threads.

Virtual threads support this mechanism. By default, virtual threads created via builders inherit `InheritableThreadLocal` values; inheritance can be disabled at thread creation if the application does not need it.

Example:

    private static final InheritableThreadLocal<RequestContext> CONTEXT =
        new InheritableThreadLocal<>();

    void parentTask(RequestContext context) {
        CONTEXT.set(context);
        Thread child = Thread.ofVirtual().start(() -> {
            use(CONTEXT.get());
        });
    }

By default, `InheritableThreadLocal.childValue` returns the exact reference from the parent thread. It is not a deep copy of the object. Therefore:

- If the value is a mutable object, parent and child see the same instance and race conditions can arise.
- If the application overrides `childValue` to clone a large context, each child thread allocates another copy, increasing heap.
- If many child virtual threads are spawned in one request, propagating a large object graph can extend data lifetimes or multiply copies.

If inheritance is unnecessary, create a thread factory that disables it:

    ThreadFactory factory = Thread.ofVirtual()
        .inheritInheritableThreadLocals(false)
        .factory();

    try (ExecutorService executor =
             Executors.newThreadPerTaskExecutor(factory)) {
        executor.submit(() -> processOneTask());
    }

Confirm the JDK version and how executors are configured in your application. Disabling inheritance can drop context that libraries expect; replace it with explicit parameters or an appropriate context mechanism rather than disabling it solely to save memory while breaking functionality.

Also distinguish `ThreadLocal` from `InheritableThreadLocal`: only the latter exhibits inheritance when creating threads. Mounting a virtual thread onto a carrier is not a context inheritance event.

## 7. Choosing the Right Context Propagation Approach

Not all per-request data belongs in `ThreadLocal`. Pick a mechanism based on purpose and lifetime.

| Need | Usually Suitable Choice | Notes |
|---|---|---|
| Passing a few parameters across calls | Explicit parameters | Easy to test, clear data flow |
| Immutable context across nested call scopes | `ScopedValue` on supporting JDKs | Scoped binding, well suited for read-only context |
| Integrating legacy APIs requiring per-thread state | `ThreadLocal` | Bound data size and clear promptly |
| Finite resources | Shared bounded pool or `Semaphore` | Never create a private copy per virtual thread |
| Caching immutable data | Shared bounded cache | Must have eviction policies and size caps |

### 7.1. Explicit Parameters

When a function only needs a request ID, tenant ID, or deadline, passing them as parameters makes dependencies explicit:

    void handle(Request request, RequestContext context) {
        validate(request, context);
        service.execute(request, context);
    }

This avoids hidden state, simplifies unit testing, and avoids creating per-thread contexts just to pass data across a few calls. The trade-off is longer signatures; related fields can be grouped into a small immutable context record/object.

### 7.2. ScopedValue for Scoped Contexts

`ScopedValue` was standardized in JDK 25. In earlier JDKs, this feature was in preview and requires checking the exact version and compiler/runtime flags. `ScopedValue` fits when providing a read-only binding for an execution scope rather than an arbitrarily mutable per-thread variable.

Example on JDK 25:

    private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

    void handle(String requestId) {
        ScopedValue.where(REQUEST_ID, requestId).run(() -> {
            service.execute();
        });
    }

    void logCurrentRequest() {
        logger.info("requestId=" + REQUEST_ID.get());
    }

The binding applies within the `run` scope and is restored when that scope exits, even on exceptions. This clarifies context lifetime and eliminates manual `set/remove` boilerplate for one-way data passing. Bound values can still reference mutable objects; `ScopedValue` does not automatically make an object immutable or thread-safe.

`ScopedValue` is not a resource pool and does not replace every `ThreadLocal`. Consult the JDK version's documentation and your structured concurrency model to understand precisely how context propagates to subtasks.

### 7.3. Logging, Tracing, and Security Libraries

Some libraries use `ThreadLocal` to store MDC, trace contexts, or security contexts. When enabling virtual threads:

- Check whether your library version supports virtual threads and context propagation.
- Verify context propagates across executors, callbacks, or async tasks.
- Clear MDC/security contexts at request completion if required by the library.
- Avoid keeping entire request objects in locals just to log a few fields.
- Never assume the current thread's `ThreadLocal` automatically appears in tasks submitted to another executor.

Specifically, context propagation and resource pooling are separate concerns. Being able to pass a request ID does not justify keeping a private connection or buffer per virtual thread.

## 8. Better Design Examples

### 8.1. Use Immutable, Shared Objects Instead of Per-Thread Locals

Objects that are already thread-safe or immutable need no `ThreadLocal`:

    private static final DateTimeFormatter FORMATTER =
        DateTimeFormatter.ISO_OFFSET_DATE_TIME;

    String format(Instant instant) {
        return FORMATTER.format(instant.atOffset(ZoneOffset.UTC));
    }

`DateTimeFormatter` is immutable and thread-safe, so it can be shared. There is no need to allocate a separate formatter in every virtual thread just to avoid synchronization.

For legacy libraries using mutable objects like `SimpleDateFormat`, do not automatically conclude `ThreadLocal` is best. Prefer modern APIs, operation-scoped objects, or measured synchronization solutions.

### 8.2. Use Bounded Buffers Instead of Unbounded Per-Thread Caches

If a processor genuinely needs to reuse large buffers, consider a shared bounded pool. Illustrative example:

    final class BoundedBufferPool {
        private final BlockingQueue<byte[]> buffers;

        BoundedBufferPool(int count, int bufferSize) {
            this.buffers = new ArrayBlockingQueue<>(count);
            for (int i = 0; i < count; i++) {
                buffers.add(new byte[bufferSize]);
            }
        }

        byte[] borrow(long timeout, TimeUnit unit)
                throws InterruptedException {
            return buffers.poll(timeout, unit);
        }

        void release(byte[] buffer) {
            if (buffer != null) {
                buffers.offer(buffer);
            }
        }
    }

Usage:

    byte[] buffer = pool.borrow(200, TimeUnit.MILLISECONDS);
    if (buffer == null) {
        throw new ServiceOverloadedException();
    }

    try {
        decodeAndProcess(request, buffer);
    } finally {
        pool.release(buffer);
    }

This pool merely illustrates the concept. Real code must verify buffers return to the right pool, are never double-returned, are not used after release, and handle task cancellation safely. If a buffer holds no expensive reusable state, local allocation can be simpler and safer. Only pool when measurements prove a benefit.

### 8.3. Bound Tasks Entering Expensive Resource Regions

If each task needs a connection to an external system, bound concurrent tasks using that connection via a max-sized pool or `Semaphore`. Virtual threads can wait for a permit without occupying platform threads throughout the wait.

Example:

    private final Semaphore permits = new Semaphore(40);

    void callRemoteService() throws InterruptedException {
        if (!permits.tryAcquire(500, TimeUnit.MILLISECONDS)) {
            throw new ServiceOverloadedException();
        }
        try {
            useBoundedConnectionPool();
        } finally {
            permits.release();
        }
    }

The value 40 is an example only, not a default recommendation. Permit counts must reflect downstream limits, connection pool size, processing time, timeouts, and measured load. If a connection pool already enforces appropriate bounds, avoid adding a redundant semaphore without clear justification.

## 9. Measuring and Diagnosing ThreadLocal Overhead

### 9.1. Distinguishing Allocation Rate from Retained Heap

Two phenomena are frequently confused:

- High allocation rate: the application creates many objects per unit time. This can trigger frequent GC even if objects are reclaimed quickly.
- High retained heap: objects stay referenced and cannot be collected. `ThreadLocal` can contribute to keeping object graphs alive longer.

A per-virtual-thread `ThreadLocal` cache can both raise allocation rate when each thread initializes its value and raise retained heap for as long as those threads remain active. Measure both rather than looking solely at GC count.

### 9.2. Metrics to Monitor

| Group | Metric or Signal | Question to Answer |
|---|---|---|
| Concurrency | Active tasks/virtual threads, waiting tasks | How many concurrent threads retain contexts? |
| Heap | Heap used, post-GC live set, old-generation occupancy | Does memory drop after load subsides? |
| Allocation | Allocation rate, heavily allocated classes | Is `ThreadLocal` initializing many buffers/contexts? |
| GC | GC frequency, pause durations, promotion rate | Are long-lived objects pressuring old generation? |
| Resources | Borrowed connections, waiters, timeouts | Is the bottleneck heap or pool/downstream? |
| Container | RSS, memory limit, OOM kills | Is off-heap memory pushing the container past its limit? |

There is no single standard JVM metric reporting total bytes held by all application `ThreadLocal` maps. Combine concurrent task counts, heap profiles, heap dumps, and knowledge of the data classes stored.

### 9.3. Workflow When Heap Grows Under Load

1. Record concurrency level, request rate, and processing duration when heap starts rising.
2. Compare post-GC heap at idle, steady load, and after load finishes.
3. Use Java Flight Recorder or an equivalent profiler to inspect allocations by class and load phase.
4. To identify retained objects, capture a heap dump in an appropriate environment and examine the dominator tree and reference paths to objects.
5. Locate `ThreadLocalMap` entries and the object graphs they retain. Internal class names vary by JDK; do not rely on a single implementation detail.
6. Audit application and library code: which `ThreadLocal` keys get initialized, what values are stored, whether `remove` is called, and whether virtual threads live long.
7. Re-run load with a small change—such as removing a `ThreadLocal` cache, shrinking context payloads, or capping concurrency—and compare live set and latency.

Use JDK diagnostic commands depending on access and runtime environment:

    jcmd <pid> GC.class_histogram
    jcmd <pid> GC.heap_dump /path/to/heap.hprof

Class histograms show which classes have many instances or consume substantial estimated bytes, yet do not prove by themselves which objects are retained by `ThreadLocal`. Heap dumps and reference paths reveal object retention relationships. JFR excels at tracking allocations over time; heap dumps excel at inspecting live objects and why they stay alive.

If container RSS rises without corresponding heap growth, check direct buffers, native memory, metaspace, thread stacks, native libraries, and container limits. Do not attribute every RSS increase to `ThreadLocal`.

### 9.4. Designing Controlled Load Tests

A useful experiment compares at least three variants:

- Storing no per-thread data; passing context explicitly.
- Storing a small value in `ThreadLocal`.
- Storing a large object/buffer in `ThreadLocal` to test the worst-case boundary.

Hold request count, payloads, I/O wait times, and concurrency constant across runs. Measure:

- Heap live set and peak heap.
- Allocation rate and GC counts.
- Latency p50/p95/p99.
- Concurrent virtual threads.
- Buffers/contexts created and how long they stay retained.
- Timeout, rejection, and queue wait rates.

Do not rely solely on microbenchmarks for system-wide conclusions. Validate under production-like load accounting for container CPU, heap, and memory limits.

## 10. Pre-Production Design Checklist

- [ ] Identified which `ThreadLocal` keys are actually accessed along request paths.
- [ ] Estimated concurrent virtual threads that initialize locals, not just total threads created per day.
- [ ] Estimated object graph size per value, including buffers, collections, and indirect references.
- [ ] Avoided using `ThreadLocal` as a per-thread object pool when virtual threads are spawned per task without reuse.
- [ ] Preferred shared immutable/thread-safe objects where suitable.
- [ ] Used explicit parameters or `ScopedValue` for scoped context where supported by the JDK version.
- [ ] Audited `InheritableThreadLocal` and decided whether context inheritance to child virtual threads is wanted.
- [ ] Removed `ThreadLocal` at scope boundaries if threads may live long or be reused.
- [ ] Kept connection pools, buffer pools, queues, and semaphores bounded independently of virtual thread count.
- [ ] Configured timeouts, deadlines, and overload/rejection policies for bounded resources.
- [ ] Measured heap live set, allocations, GC, and RSS under representative concurrent load.
- [ ] Checked logging, tracing, security, and driver libraries for hidden `ThreadLocal` usage.

## 11. Illustrative Scenario

An API serves 30,000 concurrent requests. Each request runs on a virtual thread and performs two steps:

1. Calls an external HTTP service, potentially waiting several hundred milliseconds.
2. Processes the payload using a parser and buffer.

Initially, the development team stored a parser with a 64 KiB buffer in `ThreadLocal` per thread. While requests await HTTP responses, virtual threads continue holding parsers, buffers, and request contexts. If all 30,000 requests initialized the local, buffers alone consume:

\[
30.000 \times 64\ \text{KiB} \approx 1,83\ \text{GiB}
\]

That covers buffers alone, excluding parsers, contexts, request objects, maps, and other objects. Raising virtual thread counts raises heap even when CPU is barely busy, because many tasks waiting on I/O still retain data.

A redesign approach:

- Use a shared parser if thread-safe; otherwise, instantiate a parser within processing scope or use a measured bounded pool.
- Do not retain large buffers in `ThreadLocal` across HTTP wait periods. Allocate/borrow buffers strictly inside the processing step and return them immediately afterward.
- Keep request contexts minimal; use explicit parameters or `ScopedValue` for request IDs and immutable metadata.
- Cap concurrent requests entering downstream resource stages according to actual capacity.
- Set timeouts on HTTP calls and buffer/connection borrowing; when limits are exceeded, return controlled overload errors rather than accumulating tasks.
- Re-measure peak heap, post-GC live set, latency, and timeout rate under the identical load test.

The lesson is not that virtual threads leak memory. The issue is that high-concurrency models expose the cost of data multiplied per thread. When lifecycles and resource bounds are properly designed, virtual threads deliver strong scalability without uncontrolled heap costs.

## 12. Conclusion

`ThreadLocal` stores state per thread. With virtual threads, that state stays bound to each virtual thread rather than collapsing onto carrier threads. Because vast numbers of virtual threads can exist concurrently, a small value or cache that looked reasonable in a platform thread pool can turn into substantial heap consumption.

When using `ThreadLocal` in virtual-thread applications:

1. Calculate cost against concurrent virtual threads actually using the local.
2. Avoid holding large buffers, parsers, caches, or request contexts per virtual thread without measured justification.
3. Manage lifecycles with narrow scopes and call `remove` where needed.
4. Control `InheritableThreadLocal` so large contexts are not accidentally propagated or cloned.
5. Choose explicit parameters, `ScopedValue`, shared objects, or bounded pools matching the data type.
6. Verify with profiling, heap dumps, and load tests rather than guessing from thread counts.

Proper `ThreadLocal` management is part of runtime heap and resource lifecycle management. Creating many virtual threads only pays off when the data, connections, buffers, and resources they hold are also deliberately bounded and observed.
