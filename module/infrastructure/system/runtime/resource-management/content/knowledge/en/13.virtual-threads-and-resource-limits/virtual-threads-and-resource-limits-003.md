# Choosing Tasks Suited for High-I/O-Wait Models

## 1. What Types of Work Suit Virtual Threads?

Virtual threads in Java are designed to support large numbers of tasks with substantial wait times, especially blocking I/O tasks such as HTTP calls, database queries, file reads, or waiting on messages. Rather than holding an OS thread for each waiting task, the JVM can temporarily unmount a virtual thread from its carrier thread during supported blocking operations and reuse that carrier for another virtual thread.

This model allows writing synchronous, sequential, readable code while handling many concurrent waits. It is especially helpful for services handling many independent requests where each request makes a few I/O calls and spends most of its time waiting on the network or dependencies.

Virtual threads do not make a CPU-bound computation run faster. Nor do they increase the number of database connections, sockets, file descriptors, bandwidth, or CPU quota allocated to the application. Creating tens of thousands of virtual threads at once to call a database supporting only a few dozen connections still leaves the bottleneck at the database and connection pool.

Therefore, task selection should be based on actual CPU time required, wait time, concurrency level, and external resource limits. The goal is to use virtual threads to express I/O concurrency simply while maintaining admission control and resource budgets at the right boundaries.

## 2. Understanding the Virtual Thread and Carrier Thread Model

A virtual thread is a `Thread` object managed by the JVM. When running, it is mounted onto a platform thread, also known as a carrier thread. The carrier thread is the OS thread executing the virtual thread's Java code at that moment.

When a virtual thread enters a blocking operation for which the JVM supports unmounting, the virtual thread is paused and detached from its carrier. The carrier can then run another virtual thread. When the operation finishes, the scheduler schedules the virtual thread to resume on an available carrier.

```mermaid
flowchart TD
    A[Virtual thread A starts] --> B[Mount onto carrier C1]
    B --> C[Call blocking I/O API]
    C --> D[Unmount and wait for I/O]
    D --> E[Carrier C1 runs virtual thread B]
    E --> F[A's I/O completes]
    F --> G[A is rescheduled by scheduler]
    G --> H[Mount onto carrier C2 or C1]
    H --> I[Virtual thread A resumes]
```

Key points:

- A virtual thread does not own a dedicated OS thread for its entire lifecycle.
- Multiple virtual threads can share a pool of carrier threads.
- Supported blocking I/O can yield the carrier so other tasks can run.
- When a virtual thread executes CPU-bound work, it still needs a carrier and CPU like any other thread.
- Certain situations can pin a virtual thread to its carrier, preventing the carrier from running other virtual threads during that time.

Virtual threads are designed around a thread-per-task model: create one virtual thread per task instead of trying to reuse virtual threads in a fixed pool. While the creation cost of a virtual thread is much lower than that of a platform thread, it is not zero; each task still holds stack state, context, captured objects, and business resources.

## 3. Identifying I/O-Bound vs. CPU-Bound Work

### 3.1. I/O-Bound Tasks

A task is generally considered I/O-bound when most of its total completion time is spent waiting on an external resource, such as:

- Sending an HTTP request and waiting for a response from another service.
- Querying a database and awaiting results via JDBC.
- Reading/writing files or object storage, after verifying the API and platform behavior.
- Receiving data from sockets or message brokers.
- Waiting on a blocking library API supported by the runtime.

Socket/network I/O through supported JDK APIs is the classic case where virtual threads unmount while waiting. File I/O requires more caution: some filesystem operations can hold the carrier while waiting due to OS or implementation constraints; the runtime may compensate by temporarily expanding scheduler parallelism. Therefore, do not assume every file call yields the carrier like socket I/O. Benchmark the actual API, filesystem, and JDK, and limit concurrent file operations.

For instance, a request may need 5 ms of CPU to parse and process results while waiting 80 ms on the database. When there are many independent requests, virtual threads allow each request to keep sequential code flow during the wait without requiring a dedicated platform thread per request.

### 3.2. CPU-Bound Tasks

CPU-bound tasks spend most of their time executing computations on the CPU:

- In-memory data compression/decompression.
- Encryption, hashing, or image processing.
- Numerical computation, simulation, or large data analytics.
- Parsing or transforming a large payload when the operation is predominantly computational.
- Loops processing large collections without waiting on I/O.

Creating many virtual threads for CPU-bound tasks does not increase compute capacity. The CPU still has a finite number of cores. If runnable tasks far exceed core count, they contend for CPU, increase context switching, and can degrade latency.

For CPU-bound work, use an executor with a finite number of workers, usually starting near available CPUs and benchmarking to tune for the workload and CPU quota. Queues must also be bounded to cap backlog.

### 3.3. Mixed Tasks

Many requests combine I/O calls with CPU processing. You can use virtual threads for the blocking I/O orchestration flow, then offload heavy computation to a bounded CPU executor.

Do not mechanically hand off every method to another executor. Each handoff adds queueing, context propagation, cancellation, and error handling overhead. Separate them only when the CPU section can occupy carriers for too long or requires isolated bounds to protect CPU.

## 4. Task Selection Matrix

| Task Type | Virtual Threads | Organizational Approach to Consider | Notes |
|---|---|---|---|
| Blocking HTTP/JDBC with many independent requests | Well suited | One virtual thread per request/task | Bound downstream concurrency and connections |
| Blocking socket/network I/O | Well suited with supported JDK APIs | Virtual thread per request/operation | Close sockets; limit connections and file descriptors |
| Blocking file I/O | Depends on API, OS, and filesystem | Test virtual threads or isolate file I/O in a bounded pool | Some operations may hold carriers; measure scheduler compensation and throughput |
| Fan-out calling multiple I/O services | Well suited if budgeted | Virtual thread per branch, with deadline | Limit concurrent calls per dependency |
| Long CPU-bound computation | Provides no CPU benefit | Bounded platform-thread executor | Separate CPU budget and bounded queue |
| Mixed I/O + short CPU work | Potentially suited | Virtual thread orchestrates, handles CPU inline if short | Measure CPU time and continuous execution bursts |
| Mixed work with heavy CPU | Well suited for I/O portion | Offload heavy CPU section to a separate executor | Avoid keeping carriers busy for too long |
| Event loops or callbacks requiring thread affinity | Requires careful review | Keep event loop model if API depends on affinity | Do not run arbitrary blocking on event loops |
| Native calls or libraries with incompatible blocking | Requires testing | Isolate in a platform-thread pool if needed | May pin carriers or lack interrupt support |
| Best-effort droppable tasks | Potentially suited | Virtual threads with admission control | Define clear drop/retry semantics |

Do not choose virtual threads based solely on current thread count. Measure wait-time ratio, CPU time, concurrency, resource waits, and actual library characteristics.

## 5. The Thread-Per-Task Model

### 5.1. Creating Virtual Threads Directly

For an independent task, you can use `Thread.startVirtualThread()`:

```java
Thread.startVirtualThread(() -> {
    try {
        String response = httpClient.send(request, bodyHandler).body();
        process(response);
    } catch (IOException failure) {
        recordFailure(failure);
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        recordCancellation();
    }
});
```

This is a simple way to illustrate one virtual thread per task. In a real service, you must manage results, errors, deadlines, cancellation, and admitted task counts; do not create unbounded tasks simply because creating virtual threads is cheap.

### 5.2. Using ExecutorService for Task Lifecycle

Java 21 provides `Executors.newVirtualThreadPerTaskExecutor()` to create an executor that spawns a new virtual thread for each task:

```java
try (ExecutorService executor =
         Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> first = executor.submit(() -> fetchProfile(userId));
    Future<List<Order>> second = executor.submit(() -> fetchOrders(userId));

    String profile = first.get(500, TimeUnit.MILLISECONDS);
    List<Order> orders = second.get(500, TimeUnit.MILLISECONDS);
    render(profile, orders);
}
```

This example runs two independent I/O tasks. While one virtual thread waits on the network, the carrier can run another task. The `ExecutorService` in the example is closed via try-with-resources; `close()` initiates shutdown and waits for accepted tasks to finish per the `ExecutorService` contract.

In long-lived server applications, the executor typically belongs to the service lifecycle and is closed in a shutdown hook/lifecycle callback. Do not create and close a new executor per request without clear reason.

### 5.3. Do Not Create Fixed Pools of Virtual Threads

Avoid using a fixed thread pool merely to keep a fixed number of virtual threads alive. That reverts to a thread-per-worker pooling pattern and loses the benefits of thread-per-task.

If you need to limit admitted tasks, bound admission or the resources tasks consume rather than pooling virtual threads. For instance, a semaphore can limit concurrent database queries; a rate limiter can cap external service call rates.

## 6. Limiting Concurrency Even Though Virtual Threads Are Cheap

`newVirtualThreadPerTaskExecutor()` does not place a finite limit on the number of submitted tasks. If producers submit faster than tasks complete, the application can still spawn vast numbers of waiting virtual threads, each retaining task data and context.

Concurrency limits must be placed at the request-ingestion or dependency boundary. The following example uses a semaphore to cap tasks admitted into a service:

```java
final class RequestService implements AutoCloseable {
    private final ExecutorService executor =
            Executors.newVirtualThreadPerTaskExecutor();
    private final Semaphore inFlight = new Semaphore(500);

    boolean submit(RequestData data) {
        if (!inFlight.tryAcquire()) {
            return false; // Caller can return 429/503 or apply backpressure.
        }

        try {
            executor.execute(() -> {
                try {
                    process(data);
                } finally {
                    inFlight.release();
                }
            });
            return true;
        } catch (RejectedExecutionException shuttingDown) {
            inFlight.release();
            throw shuttingDown;
        }
    }

    @Override
    public void close() {
        executor.close();
    }
}
```

`RequestData` should be immutable data, independent of short-lived web framework request objects. The example uses a semaphore to limit total admitted-but-unfinished tasks. When a permit cannot be acquired, the caller must respond or throttle upstream instead of holding requests indefinitely.

In production code, handle exceptions during task creation, shutdown, and cancellation paths before task execution begins so permits are always released exactly once. Do not release a permit in both a cancellation callback and `finally` without state protection, as that could push permit counts past the limit.

## 7. Limiting Per External Resource

### 7.1. Databases and Connection Pools

Virtual threads allow many requests to wait for a connection without holding a dedicated platform thread per request. However, the connection pool still has a finite number of connections. If a database can only handle 30 concurrent queries, creating 5,000 virtual threads does not transform the database into a system capable of processing 5,000 queries at once.

Configure:

- Maximum connections aligned with database capacity and total application instances.
- Connection acquisition timeout.
- Query timeout and request deadline.
- Active query limits per service or tenant if needed.
- Backpressure when pending borrowers grow.

Example using a semaphore to limit concurrent database operations:

```java
private final Semaphore databaseSlots = new Semaphore(30);

Order loadOrder(long orderId) throws InterruptedException, SQLException {
    if (!databaseSlots.tryAcquire(100, TimeUnit.MILLISECONDS)) {
        throw new ServiceOverloadedException("Database capacity is busy");
    }

    try (Connection connection = dataSource.getConnection()) {
        return queryOrder(connection, orderId);
    } finally {
        databaseSlots.release();
    }
}
```

The limit of 30 is only an example. If the same connection pool is shared across multiple service paths, separate semaphores must account for combined demand and avoid deadlocks across permits. Connections must still be closed via try-with-resources to return them to the pool.

### 7.2. HTTP Clients and Downstream Services

Virtual threads fit blocking HTTP calls when the client/JDK supports that blocking model. Nevertheless, each downstream request still consumes sockets, file descriptors, connection pool entries, buffers, and target service quotas.

Bound concurrent calls per dependency, configure connect/read/request timeouts, propagate deadlines throughout requests, and apply circuit breakers or load shedding when dependencies degrade. Retries need backoff, jitter, retry caps, and idempotency; immediate retries across thousands of virtual threads can amplify incidents.

### 7.3. Files, Sockets, and OS Descriptors

Virtual threads do not increase a process's file descriptor or socket limits. A virtual thread can wait on I/O without occupying a carrier during supported waits, yet open sockets/files still consume OS resources.

Close streams, channels, and sockets per lifecycle; set timeouts; monitor open descriptors, open sockets, pending connections, and `Too many open files` errors. Do not open a socket per task and leave it open indefinitely simply because virtual threads are cheap.

### 7.4. CPU and Native Resources

Long CPU processing sections still contend for the same CPU quota. Native libraries may use their own native threads, allocate native memory, or hold locks. Budget CPU, direct memory, thread stacks, and native resources just as you would with platform threads.

## 8. Backpressure and Admission Control

Virtual threads reduce the cost of representing waiting tasks; they do not replace load control. If every request is admitted, the system can shift the backlog from an executor queue into thousands of virtual threads waiting on semaphores, connections, or sockets.

Load control approaches:

- **Semaphore/bulkhead:** limits concurrent operations on a dependency or resource region.
- **Rate limiter:** limits the rate of incoming requests or downstream calls.
- **Deadlines and timeouts:** stops waiting when the result is no longer useful.
- **Bounded queue at ingress:** only use when buffering is justified; limit both task count and payload volume.
- **Load shedding:** rejects lower-priority requests early when overloaded.
- **Upstream backpressure:** reduce fetch/poll rate, pause consumers, or signal producers to slow down.
- **Circuit breaker:** stops sending load to a failing dependency.

A useful rule is to bound at the resource actually under contention. If the database is the bottleneck, bound database operations; if an external service has a 100 requests/second quota, use a rate limiter; if overall requests retain heavy memory, limit total in-flight requests.

Do not create a single semaphore for all kinds of work if dependencies have different capacities. Separate budgets per dependency so one slow service does not exhaust capacity for independent paths.

## 9. Pinning: When Virtual Threads Hold Carriers

A virtual thread can become pinned to its carrier in certain situations. When pinned, a blocking operation cannot unmount the virtual thread in the normal way, so the carrier remains held for the duration. If many virtual threads pin simultaneously, carrier availability for other work drops.

### 9.1. Synchronized and JDK Version Differences

In JDK 21 through JDK 23, a virtual thread can be pinned when blocking inside a `synchronized` method or block. JEP 491 was introduced in JDK 24 to eliminate pinning virtual threads solely because they hold a Java monitor inside synchronized methods/blocks.

Accordingly, when running JDK 21–23, inspect synchronized regions that might perform blocking I/O or long waits. On JDK 24 and later, monitor synchronization no longer inherently causes this kind of pinning, though lock contention can still make threads wait and affect latency.

### 9.2. Native and Foreign Functions

When a virtual thread calls a native method or foreign function that the runtime cannot unmount, it can continue holding the carrier while the native call runs/blocks. Native libraries, JNI, or drivers should be tested against the target JDK and realistic workloads.

If a native call can block for a long time, consider isolating it in a bounded platform-thread pool to avoid occupying virtual thread scheduler carriers. Such isolation also needs thread count limits and timeouts; do not spawn unbounded native threads.

### 9.3. Detecting Pinning

Java Flight Recorder provides the `jdk.VirtualThreadPinned` event to observe intervals where virtual threads are pinned. JFR/JDK Mission Control can inspect stack traces and event durations. Event names, default configurations, and recording behavior may vary by JDK; check the recording profile of the running runtime.

Do not immediately increase scheduler parallelism when seeing pinning. First identify which stack causes the pin, how long the carrier is held, and how many carriers are impacted. Fix the blocking section, upgrade to a suitable JDK, or isolate native calls if needed.

## 10. ThreadLocal and Thread-Attached Data

Virtual threads support `ThreadLocal`, though the thread-per-task model changes how it is used. Creating one virtual thread per request means ThreadLocal values generally live for the task's lifetime rather than being reused across many requests like pooled worker threads. Even so, tens of thousands of virtual threads holding large objects can still grow the heap substantially.

Considerations:

- Do not store large object graphs in ThreadLocal when only passing a few context values.
- Be cautious with `InheritableThreadLocal`: values can be copied to child virtual threads, increasing retention and potentially leaking sensitive data unintentionally.
- Clear ThreadLocal in `finally` if the task or thread may outlive the request.
- Do not use ThreadLocal to manage connections or application-wide pooled resources; ownership should reside in an abstraction with an explicit lifecycle.
- Pass context explicitly via parameters or framework-appropriate context mechanisms whenever possible.

Virtual threads should not be pooled for reuse across tasks. When a task needs per-request data, tying data to the task's lifecycle helps prevent context leakage from previous requests to subsequent ones.

## 11. Cancellation, Interruption, and Deadlines

In high-I/O models, timeouts and cancellation are critical to resource management. A virtual thread can be interrupted, yet not every library or native call responds properly to interrupts.

Designs should include:

- Overall deadline for the request.
- Separate connect timeout, read timeout, and connection acquisition timeout.
- Timeout when waiting on semaphores or quotas.
- Cancellation when the caller disconnects or the request deadline expires.
- `finally`/try-with-resources to close sockets, connections, streams, and release permits.
- Idempotency if tasks may be retried after timeouts.

For instance, `Future.cancel(true)` requests interrupting the running thread. The task must check interruption or use blocking APIs with interruptible semantics. If a task is inside a native call unresponsive to interrupts, caller timeout does not mean resources have been freed.

Do not hold connections while performing long CPU work or calling other dependencies unnecessarily. Acquire resources just before use and return them immediately after the operation to minimize hold duration.

## 12. Observing and Operating Virtual-Thread Systems

Do not monitor only platform thread counts. For virtual-thread workloads, track both logical task counts and constrained resources.

| Group | Metrics to Monitor | Operational Question |
|---|---|---|
| Request/task | In-flight requests, running/waiting task count, task duration | How much work is retaining context? |
| Virtual threads | Virtual thread count, start/end rate, state, and pinning events | Are tasks hanging or pinning carriers? |
| Carrier/platform threads | Carrier count, CPU usage, runnable/blocked, scheduler activity | Are carriers occupied too long or is CPU saturated? |
| Database | Active/idle connections, pending borrowers, acquire latency | Are virtual threads waiting too long on the pool? |
| HTTP/downstream | Active connections, request rate, latency, timeouts, retries | Are dependencies overloaded? |
| OS resources | File descriptors, sockets, native memory, RSS | Are off-heap/OS resources nearing exhaustion? |
| Admission control | Semaphore permits, rejections, wait duration | Where is the system throttling load? |
| Runtime | Heap, allocation, GC pauses, CPU throttling | Does high concurrency cause memory/CPU pressure? |

JFR is useful for analyzing virtual thread starts/ends, pinning, and execution times. Thread dumps can contain vast numbers of virtual threads, so choose formats/tools and capture methods suited to your JDK version. Avoid taking snapshots too frequently in production if task counts are very large.

Metrics should have bounded cardinality. Do not use request IDs, user IDs, or dynamic task names as labels. Group by endpoint, dependency type, or operation type.

## 13. Example Separating I/O and CPU Workloads

A service needs to fetch a profile from two external services and then compute an aggregate score. The two independent I/O calls can run on virtual threads; the heavy CPU calculation goes into a bounded executor:

```java
final class AggregationService implements AutoCloseable {
    private final ExecutorService ioExecutor =
            Executors.newVirtualThreadPerTaskExecutor();

    private final ThreadPoolExecutor cpuExecutor =
            new ThreadPoolExecutor(
                    Runtime.getRuntime().availableProcessors(),
                    Runtime.getRuntime().availableProcessors(),
                    0L,
                    TimeUnit.MILLISECONDS,
                    new ArrayBlockingQueue<>(200),
                    new ThreadPoolExecutor.AbortPolicy());

    Result aggregate(long userId) throws Exception {
        Future<Profile> profile = ioExecutor.submit(
                () -> profileClient.fetch(userId));
        Future<List<Event>> events = ioExecutor.submit(
                () -> eventClient.fetch(userId));

        Profile p = profile.get(800, TimeUnit.MILLISECONDS);
        List<Event> e = events.get(800, TimeUnit.MILLISECONDS);

        Future<Result> calculation = cpuExecutor.submit(
                () -> calculateScore(p, e));
        return calculation.get(200, TimeUnit.MILLISECONDS);
    }

    @Override
    public void close() {
        ioExecutor.shutdown();
        cpuExecutor.shutdown();
        try {
            if (!ioExecutor.awaitTermination(5, TimeUnit.SECONDS)) {
                ioExecutor.shutdownNow();
            }
            if (!cpuExecutor.awaitTermination(5, TimeUnit.SECONDS)) {
                cpuExecutor.shutdownNow();
            }
        } catch (InterruptedException interrupted) {
            ioExecutor.shutdownNow();
            cpuExecutor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

This example illustrates workload boundaries; production implementations need timeout handling, cancelling sibling tasks when one branch fails, bounded shutdown, and closing dependencies per lifecycle. Two `Future.get(800 ms)` calls in the example can consume more than 800 ms combined; real systems should pass an overall deadline and compute remaining time for each wait. `availableProcessors()` is a starting point for the CPU pool, but check CPU quotas and benchmark in practice. The CPU queue is bounded so computations that cannot finish in time do not accumulate.

`shutdownNow()` only requests interrupting running tasks and returns unstarted tasks; it cannot forcefully halt uncooperative code. Tasks must respond to interruption, close resources in `finally`, and have timeouts for native/I/O operations. After the grace period, lifecycle handling should record unfinished executors rather than assuming all tasks have stopped.

You do not always need a separate CPU executor if the computation is very short and does not occupy carriers long. Measure CPU time, throughput, and tail latency before adding another scheduling layer.

## 14. Common Mistakes

- **Assuming virtual threads make the CPU faster:** they primarily reduce the cost of holding platform threads while waiting. CPU-bound work remains bounded by core count.
- **Creating unbounded virtual threads without admission control:** threads are cheap, yet payloads, contexts, and downstream resources remain finite.
- **Using virtual threads as a fixed pool:** breaks the thread-per-task model. Limit resources via semaphores, quotas, or rate limiters.
- **Ignoring connection pools:** thousands of virtual threads can wait concurrently on a few dozen connections while holding request contexts.
- **Running long CPU loops on virtual threads:** carriers are occupied by work that never yields the CPU. Use a bounded CPU executor when needed.
- **Blocking inside regions that can pin:** check JDK version, synchronized blocking on JDK 21–23, and native/foreign calls.
- **Assuming every blocking library unmounts:** drivers or native libraries can pin or lack cancellation support. Test the exact versions.
- **Omitting timeouts:** virtual threads can wait indefinitely and continue retaining objects/resources.
- **Holding connections while doing other work:** exhausts pools even after database queries finish. Return resources immediately after use.
- **Monitoring only platform threads:** misses logical task counts, virtual threads, pending borrowers, and resource waits.

## 15. Selection and Implementation Checklist

- Do tasks spend most of their time on blocking I/O or CPU computation?
- Are blocking APIs and libraries compatible with virtual threads on the target JDK?
- Are there native/foreign operations or blocking regions at risk of pinning carriers?
- Have you verified the JDK version and its corresponding synchronized/pinning behavior?
- Is the number of in-flight requests/tasks bounded?
- Do database connections, HTTP connections, sockets, and file descriptors have dedicated budgets?
- Are timeouts, deadlines, cancellation, and retry policies in place?
- Does CPU-bound work have a separate bounded executor and queue when necessary?
- Are ThreadLocal/InheritableThreadLocal storing large data or unnecessary context?
- Are resources closed/released along every exit path, including exceptions and cancellation?
- Are metrics collected for virtual threads, carriers, pinning, pending connections, and admission waits?
- Have peak load, slow dependencies, timeouts, and shutdown been tested under representative workloads?

## 16. Conclusion

Virtual threads fit models with many independent tasks that primarily wait on blocking I/O, as the JVM can temporarily unmount waiting tasks from carriers and use carriers for other work. They preserve readable synchronous code while supporting high concurrency. For CPU-bound work, virtual threads do not create extra CPU capacity; use bounded platform-thread executors when computations need control.

Low thread overhead does not make external resources infinite. Connection pools, databases, sockets, file descriptors, CPU, heap, and native memory still require budgets, timeouts, and backpressure. Use thread-per-task for I/O, admission control at ingress boundaries, per-dependency limits, JDK-aware pinning monitoring, and cancellation testing. This disciplined selection leverages virtual threads while keeping the runtime stable as waiting activity scales.
