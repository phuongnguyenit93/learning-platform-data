# Virtual Thread Lifecycle and JDK Support Requirements

## What Problem Do Virtual Threads Solve?

Server applications often have many concurrent tasks waiting for databases, HTTP services, files, or sockets. With traditional platform threads, each Java thread is typically bound to an operating system-managed thread. Creating and holding too many platform threads increases native stacks, scheduler overhead, and pressure on the process/container.

A virtual thread is a user-mode thread scheduled by the JVM. Many virtual threads can take turns running on a small number of platform threads called **carrier threads**. When a virtual thread performs a JDK-supported blocking operation, the JVM can temporarily unmount the virtual thread from its carrier so the carrier can run another virtual thread. When the wait operation completes, the virtual thread is scheduled to run again.

This model makes it possible to write synchronous, readable code for I/O-bound workloads with a large number of tasks. However, virtual threads do not create extra CPUs, do not increase database capacity, and do not make native memory infinite. The application must still limit the number of admitted tasks, connections, buffers, file descriptors, CPU work, and memory retained by each task.

## 1. JDK Support Requirements

### 1.1. Version Milestones

| JDK | Virtual Threads Status | Significance |
|---|---|---|
| JDK 19 | First preview (JEP 425) | Requires enabling preview when compiling/running; API and behavior are still subject to change |
| JDK 20 | Second preview (JEP 436) | Continued experimentation prior to standardization |
| JDK 21 | Final / Standard (JEP 444) | Stable virtual thread API can be used without `--enable-preview` |
| JDK 21–23 | May pin when blocking inside some `synchronized` regions or during native/foreign calls | Need to identify pinning in the workload |
| JDK 24 and later | JEP 491 changes monitor implementation so virtual threads can unmount when blocking inside `synchronized` | Pinning caused by holding a monitor in `synchronized` is eliminated in this case; native/foreign calls still require attention |

For new applications, JDK 21 and later is the practical baseline for using virtual threads as a standardized feature. On JDK 19/20, this is a preview API and requires enabling the corresponding preview flags. On older JDKs, use traditional platform threads/executors.

Do not check only the JDK on the development machine. Verify the compiler target, container runtime, CI, production image, and libraries/frameworks as well. An application compiled with a newer JDK but run on an older runtime may fail to find the corresponding APIs or bytecode.

### 1.2. Core APIs Since JDK 21

Commonly used APIs:

- `Thread.ofVirtual()` creates a thread builder for a virtual thread.
- `Thread.startVirtualThread(Runnable)` creates and starts a virtual thread.
- `Executors.newVirtualThreadPerTaskExecutor()` creates an executor that uses one virtual thread per submitted task.
- `Thread.currentThread().isVirtual()` checks whether the current thread is a virtual thread.

Example of direct creation:

```java
Thread thread = Thread.ofVirtual()
        .name("invoice-worker")
        .start(() -> processInvoice(123L));

thread.join();
```

Or:

```java
Thread thread = Thread.startVirtualThread(
        () -> processInvoice(123L));
```

The examples above use the standard API from JDK 21. `--enable-preview` is not required to use virtual threads on JDK 21 and later.

### 1.3. Checking Runtime and Dependencies

Before migrating a workload, verify:

1. The actual runtime is JDK 21+ if using the standardized API.
2. The server framework supports virtual threads in the deployed version.
3. The JDBC driver, HTTP client, logging, tracing, and native libraries handle blocking/cancellation properly.
4. Whether the blocking APIs used can unmount virtual threads or may pin the carrier.
5. Monitoring and thread dump tools can display virtual threads at large scale.
6. `ThreadLocal`, MDC, security context, and tracing context have appropriate semantics when each task runs on its own virtual thread.

Do not assume every blocking library is virtual-thread-friendly. A library might call native methods, use internal locks, or block a carrier for a long time. Check the version documentation and measure in a production-like environment.

## 2. Virtual Threads, Platform Threads, and Carrier Threads

| Characteristic | Platform Thread | Virtual Thread |
|---|---|---|
| Scheduled by | Primarily OS scheduler via JVM | JVM scheduler on carrier platform threads |
| Relationship to OS thread | Typically bound to one OS thread while alive | Not permanently bound; can mount/unmount on carriers |
| Creation cost | Higher; has native stack and OS thread structures | Significantly lower; stack/continuation managed by JVM |
| Best suited for | CPU-bound, fixed worker pools, tasks needing thread affinity | Many I/O-bound tasks waiting on blocking operations |
| Count | Typically constrained to moderate numbers | Can be much larger, though still requires admission/resource limits |
| CPU throughput | Bounded by CPU and contention | Still bounded by CPU and contention |

A **carrier thread** is the platform thread executing a virtual thread at a given moment. A virtual thread can run on one carrier, unmount, and later continue on another carrier. Therefore, you should not rely on the carrier's thread-local state to store a virtual thread's business state.

A virtual thread is not a new OS thread per task. The JVM manages continuation/stack chunks and mounts the virtual thread onto a carrier when it is runnable. This reduces overhead when many tasks are waiting on I/O, but the objects retained by each task still consume heap.

## 3. Virtual Thread Lifecycle

### 3.1. Basic Stages

A virtual thread typically goes through these stages:

1. **Create**: the builder creates the thread in an unstarted state.
2. **Start**: `start()` enters the thread into the execution schedule.
3. **Mount**: the JVM attaches the virtual thread onto a carrier to execute code.
4. **Unmount**: when encountering a supported blocking operation, the virtual thread can leave the carrier while waiting.
5. **Resume**: when the wait condition completes, the virtual thread is ready to be mounted again.
6. **Terminate**: `run()` finishes normally or exits due to an exception.

```mermaid
flowchart TD
    A[NEW: virtual thread is created] --> B[start]
    B --> C[Runnable: chosen by JVM scheduler]
    C --> D[Mount onto carrier platform thread]
    D --> E[Execute task]
    E --> F{Encounter supported blocking operation?}
    F -->|Yes| G[Unmount from carrier and wait]
    G --> H[Wait condition completes]
    H --> C
    F -->|No / continue computation| E
    E --> I[run completes or throws exception]
    I --> J[TERMINATED]
```

This is a conceptual model. `Thread.State` still exposes the familiar Java thread states, but unlike platform threads, you cannot infer solely from that state whether a virtual thread is occupying a carrier or has unmounted. When diagnosing issues, use virtual-thread-aware tools and mount/unmount/pinning events.

### 3.2. Creating and Running a Virtual Thread

```java
Thread thread = Thread.ofVirtual()
        .name("customer-lookup")
        .unstarted(() -> lookupCustomer("C-100"));

// The thread does not run until start is called.
thread.start();

// Wait for the thread to finish if the caller needs the result synchronously.
thread.join();
```

`unstarted()` creates the thread without submitting it to the scheduler. `start()` may only be called once per thread. Calling `start()` a second time throws `IllegalThreadStateException`.

### 3.3. Exceptions and Results

If created directly as a thread, exceptions are not thrown back to the creating thread. You can configure an `UncaughtExceptionHandler`, log the error, or pass the result through a synchronization mechanism. For tasks that need to capture results and errors, `ExecutorService.submit()` returns a `Future`; exceptions inside the task are observed via `Future.get()` wrapped in `ExecutionException`.

## 4. Using Virtual Threads in the One-Thread-Per-Task Model

Virtual threads are designed to create one thread per task, not to build a fixed pool of virtual threads like traditional platform thread pools.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<Customer> customer = executor.submit(
            () -> loadCustomer("C-100"));
    Future<Account> account = executor.submit(
            () -> loadAccount("C-100"));

    Customer c = customer.get();
    Account a = account.get();
    buildResponse(c, a);
}
```

In JDK 21, `ExecutorService` can be used in a try-with-resources block. When the block ends, `close()` initiates shutdown and waits for submitted tasks to complete. If a task can run for a very long time, explicit timeouts/cancellation are needed instead of letting the request wait indefinitely.

`newVirtualThreadPerTaskExecutor()` is not a concurrency-bounded executor. It creates a virtual thread for every submitted task. If a producer submits faster than tasks complete, the number of live virtual threads and the objects they retain can grow very large.

## 5. Blocking, Unmounting, and Pinning

### 5.1. Blocking Operations That Can Yield the Carrier

With many supported JDK APIs, when a virtual thread waits on I/O, sleeps, or performs certain synchronization operations, the JVM can unmount the virtual thread so the carrier can execute another virtual thread. For example:

```java
String fetch(String url) throws Exception {
    // Example illustrating blocking I/O from a virtual-thread-supported JDK API.
    return java.net.http.HttpClient.newHttpClient()
            .send(
                    java.net.http.HttpRequest.newBuilder(
                            java.net.URI.create(url)).build(),
                    java.net.http.HttpResponse.BodyHandlers.ofString())
            .body();
}
```

While one task waits for a response, the carrier can be used by another virtual thread. As a result, many I/O-bound requests can exist concurrently without needing a dedicated platform thread per request.

Not every blocking operation in every library can unmount. Native methods, foreign function calls, or certain runtime interactions may keep the carrier pinned. Measure and verify actual libraries.

### 5.2. What Is Pinning?

Pinning occurs when a virtual thread cannot unmount from its carrier in a given situation. When a pinned virtual thread blocks, the carrier is held for the duration of the wait; many such occurrences can starve the scheduler of carriers and reduce throughput.

In JDK 21–23, major scenarios include:

- A virtual thread blocks while holding a `synchronized` monitor.
- A virtual thread executes a native method or foreign function call.

Simply entering `synchronized` does not cause pinning by itself. The issue in those JDKs arises when a virtual thread needs to block while holding the monitor. Short, non-blocking critical sections generally do not cause the same problem.

### 5.3. Changes Starting in JDK 24

JEP 491 in JDK 24 changes how the JVM manages monitors so that virtual threads can unmount even while holding a `synchronized` monitor. Consequently, pinning caused by blocking inside `synchronized` is eliminated in JDK 24 and later.

Native methods and foreign function calls can still pin virtual threads because the JVM cannot arbitrarily detach a virtual thread from its carrier while executing native code. On JDK 24+, you still need to inspect JNI/FFM sections, native libraries, and blocking operations that do not support unmounting.

### 5.4. How to Reduce Pinning

- On JDK 21–23, avoid performing blocking I/O or long waits inside `synchronized`.
- Keep critical sections short; do not call remote services while holding a monitor.
- If waiting inside a synchronized region is necessary, consider `ReentrantLock` and ensure proper lock lifecycle management.
- Inspect native/foreign calls and third-party libraries.
- Upgrade the JDK after verifying compatibility, benchmarks, and operational changes.
- Use JFR/pinning diagnostics to confirm that changes take effect.

Do not mechanically replace every `synchronized` with `ReentrantLock`. On JDK 24+, monitors no longer cause pinning in the scenario described above; only switch locks when there is a specific need for timeouts, interruptibility, fairness, or API requirements.

## 6. CPU-Bound vs. I/O-Bound: Choosing the Right Execution Model

### 6.1. Virtual Threads Fit High-Concurrency I/O-Bound Tasks

Examples of I/O-bound workloads:

- Calling multiple HTTP services and waiting for responses.
- Querying databases.
- Reading/writing files or sockets via supported APIs.
- Waiting on message brokers or remote services.

In these cases, threads typically spend most of their time waiting. Virtual threads allow expressing processing flows sequentially without holding a platform thread throughout supported wait periods.

### 6.2. Virtual Threads Do Not Make the CPU Faster

For CPU-bound tasks such as image compression, encryption, numerical computation, or heavy data processing, virtual threads do not add cores. The scheduler still has a finite number of carriers, and CPU-bound tasks can occupy carriers while running.

The virtual thread scheduler does not time-slice CPU-bound virtual threads in a way that guarantees fair sharing across all tasks. If a task does not block/yield, it can hold a carrier for a long time. Therefore:

- Use a bounded platform-thread pool or dedicated CPU worker mechanism for long CPU-bound tasks.
- Limit concurrent CPU tasks according to actual CPU quota/processors.
- Break up long computations if fairness and checkpoints are needed.
- Avoid creating millions of virtual threads just to execute CPU-bound work.

### 6.3. Mixed Workloads

A request may perform both database calls and CPU processing. You can use virtual threads to orchestrate I/O while offloading heavy CPU portions to a separately bounded executor. Propagate deadlines/cancellation across stages and do not hold connection leases while waiting for CPU if unnecessary.

## 7. Virtual Threads Do Not Eliminate Resource Limits

Virtual threads make creating many waiting threads cheaper, yet each task can still hold resources.

| Resource | Why Is It Still Limited? | Protection Mechanism |
|---|---|---|
| CPU | Number of cores and CPU quota do not increase | CPU executor/semaphore, chunking, admission control |
| Heap | Stack chunks, ThreadLocal, request context, and object graphs still occupy heap | Limit in-flight tasks, payloads, queues, and caches |
| Database connections | Pools have a finite number of connections | Connection pool, semaphore, acquisition timeout |
| HTTP connections/sockets | Remote services, FDs, and connection pools have limits | Connection limits, timeouts, bulkheads |
| Direct/native buffers | Buffers and native allocations consume off-heap memory | Bounded-capacity pools, leases, and cleanup |
| File descriptors | OS/container imposes FD limits | Bounded open files, proper close lifecycle |
| Pending tasks | Each waiting virtual thread still retains context and references | Bounded admission, rate limits, deadlines |
| Tenant quota | One tenant can submit too many tasks | Per-tenant concurrency/rate quotas |

### 7.1. Limiting Concurrency to the Database

The database is typically a finite resource. Even if an application can create tens of thousands of virtual threads, the database pool may only permit a few dozen active connections at once.

```java
import java.sql.Connection;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

final class DatabaseService {
    private final javax.sql.DataSource dataSource;
    private final Semaphore dbPermits = new Semaphore(20);

    DatabaseService(javax.sql.DataSource dataSource) {
        this.dataSource = dataSource;
    }

    Result query(Query query) throws Exception {
        if (!dbPermits.tryAcquire(500, TimeUnit.MILLISECONDS)) {
            throw new IllegalStateException("Database capacity exhausted");
        }

        try {
            try (Connection connection = dataSource.getConnection()) {
                return executeQuery(connection, query);
            }
        } finally {
            dbPermits.release();
        }
    }
}
```

The semaphore limits the number of operations allowed to enter the database section simultaneously. Connections are still closed via try-with-resources and permits are released in `finally`, even if the query throws an exception.

If `DataSource` already has a pool limited to 20 connections, the semaphore may partially overlap in function. It remains useful for earlier admission or splitting quotas across multiple call paths, but an acquisition timeout must be set and capacity must align with the pool. Do not hold permits when the task is no longer performing a database operation.

### 7.2. Limiting the Number of Admitted Tasks

A semaphore placed inside a task only limits the tasks currently using a dependency; it does not limit the number of virtual threads already created and waiting for a permit. If too many virtual threads are created prior to acquiring, they still hold request objects and context.

Enforce admission limits at the request-ingestion layer before creating tasks:

- Bounded request queues or bounded durable queues.
- Per-tenant rate limits and quotas.
- Max in-flight requests/tasks.
- Limiting payload size before full deserialization.
- Deadlines to drop expired tasks.
- Rejection/backpressure when capacity is exceeded.

If using permits at the admission layer, ensure the permit is released exactly once when the task actually finishes or when enqueueing fails. For cancellation before task execution begins, provide a dedicated completion/cancellation path so permits do not leak; do not release early while the task is still using resources.

### 7.3. Limiting CPU-Bound Tasks

You can use a semaphore or a bounded CPU executor to allow only a number of heavy computations close to the CPU budget to run concurrently. Virtual threads can submit the CPU portion to a separate executor and wait for the result; avoid nested blocking chains that could exhaust the CPU pool.

Do not choose concurrency based on how many virtual threads can be created. Choose based on CPU quota, heap budget, downstream pools, and SLOs.

## 8. Memory and ThreadLocal in Virtual Threads

### 8.1. Virtual Threads Still Retain Object Graphs

Virtual threads have lower overhead than platform threads, but they are not free. A waiting virtual thread can retain:

- Request/response objects and payloads.
- Stack chunks/continuation state.
- `ThreadLocal` and `InheritableThreadLocal` values.
- Futures, callbacks, tracing/security contexts.
- Connection leases, buffers, or handles if not yet released by code.

A huge number of concurrently waiting virtual threads can still cause heap usage to spike. In particular, if each task captures a large payload in a lambda or retains the request context until a remote service responds, retained heap can exceed budget.

### 8.2. ThreadLocal and Context Propagation

Each virtual thread has its own `ThreadLocal`. Unlike reused platform workers, virtual threads typically terminate after one task, so ThreadLocal values have a lifetime close to the task. However, while the task waits on I/O, those values remain retained. `InheritableThreadLocal` can propagate/copy context from the creating thread to child virtual threads, increasing overhead if the context is large.

Practices:

- Do not store large payloads, connections, or long-lived native resources in ThreadLocal.
- Only propagate strictly necessary context.
- Consider disabling inheritance if tasks do not need parent context via `inheritInheritableThreadLocals(false)` on the builder.
- Use framework-supported context propagation mechanisms and verify semantics with virtual threads.
- On JDKs supporting stable Scoped Values, consider using them for immutable scoped context; check API version before using.

Example of disabling `InheritableThreadLocal` inheritance:

```java
Thread thread = Thread.ofVirtual()
        .inheritInheritableThreadLocals(false)
        .start(this::runTask);
```

Only disable inheritance when the task does not require security, tracing, or request context propagated from the parent. Do not drop required context merely to reduce allocations.

## 9. Cancellation, Interruption, and Timeouts

### 9.1. Interrupting Virtual Threads

Virtual threads support interruption via `Thread.interrupt()` just like other Java threads. Many JDK blocking operations are designed to respond to interrupts or cancellation; exact behavior depends on the API.

```java
Thread worker = Thread.ofVirtual().start(() -> {
    try {
        performBlockingWork();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        cleanup();
    }
});

// A lifecycle-owning component can request a stop.
worker.interrupt();
```

Do not swallow `InterruptedException`. If it cannot be propagated, restore the interrupt flag or terminate according to the task contract. Tasks should check cancellation at checkpoints, especially for CPU-bound computations.

### 9.2. Timeouts at Each Dependency

Virtual threads make blocking waits cheaper in terms of thread resources, yet waiting indefinitely still retains heap objects and can hold permits/connections. Set timeouts for:

- Database connection acquisition and queries.
- HTTP connect/request/response.
- Socket reads/writes.
- Lock/semaphore acquisition.
- Future/task completion.
- Overall request deadline.

Do not set only client timeouts while forgetting the overall deadline. A request with multiple sequential steps must share the same deadline so that individual dependencies do not each consume their full timeout and cause total time to breach the SLO.

### 9.3. Cancellation Does Not Mean the Task Has Stopped

Calling `Future.cancel(true)` requests interrupting the task. If the task is executing native code or a library that ignores interrupts, it may continue holding resources. Do not release connection permits, memory leases, or native handles merely because `cancel()` returned true; ensure the task has actually ended or resources have been safely closed.

## 10. Virtual Thread Executor Shutdown and Lifecycle

Executors using virtual threads still need a clear owner and lifecycle.

```java
try (var executor = java.util.concurrent.Executors
        .newVirtualThreadPerTaskExecutor()) {
    var future = executor.submit(() -> callRemoteService());
    handle(future.get());
} // close() shuts down and waits for submitted tasks to complete.
```

If a service shuts down while requests are still running:

1. Stop accepting new tasks at ingress.
2. Apply deadlines to active requests.
3. Call executor shutdown and wait within the operational grace period.
4. Request cancellation/interruption for tasks exceeding the deadline.
5. Close dependencies after tasks have ended or handled cancellation safely.
6. Verify tasks, connections, buffers, and leases are no longer retained.

Do not create a new executor per request and abandon old executors. With `newVirtualThreadPerTaskExecutor()`, the executor is typically created per component/service lifecycle, while each task gets its own virtual thread.

## 11. Observing and Diagnosing Virtual Threads

### 11.1. Metrics to Monitor

| Group | Metrics |
|---|---|
| Virtual threads | Number of virtual threads created, live, completed, and cancelled |
| Carriers | Carrier count, scheduler utilization, and carrier pinned duration |
| Tasks | Active/in-flight, queue wait, execution time, deadline exceeded |
| CPU | CPU usage, CPU time/task, throttling, runnable pressure |
| Memory | Heap live set, allocation rate, retained payload, ThreadLocal/context size |
| Dependencies | DB active/pending, HTTP connections, sockets, timeouts, and retries |
| Admission | Accepted/rejected, per-tenant quota, pending tasks, and oldest age |

Do not measure only total thread count. Virtual thread counts can far exceed platform/carrier threads; track both live task counts and the resources they hold.

### 11.2. JFR and Pinning Diagnostics

JFR can record events related to virtual threads, including pinning on supported JDKs. The `jdk.VirtualThreadPinned` event helps locate cases where a virtual thread is pinned for a long time. Events and event names depend on the JDK version; check the event list of the running runtime.

On JDK 21–23, you can use the diagnostic option:

```bash
-Djdk.tracePinnedThreads=full
```

This option prints stack traces on pinning according to the mechanism of those JDKs, but it carries overhead and should not be left enabled casually in long-running production. On JDK 24+, pinning due to blocking inside `synchronized` has been resolved by JEP 491; continue monitoring native/foreign calls and libraries that might hold carriers.

### 11.3. Thread Dumps

Traditional thread dumps focused on platform threads may not display tens of thousands of virtual threads readably. Modern JDKs provide virtual-thread-aware dump tools; `jcmd` syntax and format depend on the JDK version. Check `jcmd <pid> help Thread.dump_to_file` before using in a live environment.

When diagnosing, distinguish between:

- Virtual threads running CPU-bound work and occupying carriers.
- Virtual threads that have unmounted and are waiting on I/O.
- Virtual threads pinned inside native/foreign calls.
- Virtual threads waiting on semaphores/connection pools.
- Virtual threads whose deadlines have expired without being cancelled.

## 12. Common Pitfalls

| Pitfall | Consequence | Mitigation |
|---|---|---|
| Assuming virtual threads are infinite | Heap, FDs, connections, or native memory exhaust | Limit admission and per-dependency resources |
| Pooling virtual threads in a fixed pool like platform pools | Defeats the one-thread-per-task model | Use per-task executor; bound individual resources separately |
| Using virtual threads to increase CPU throughput | Carriers get occupied by long computations | Bounded CPU executor and chunking |
| Creating tasks before admission | Many waiting virtual threads retaining payloads | Enforce admission before creating tasks |
| Waiting indefinitely on database | Virtual threads and request contexts retain heap | Acquisition/query timeouts and semaphore/bulkhead |
| Using blocking native libraries unchecked | Carriers can be pinned | Check JDK/library, measure pinning, use appropriate async/native APIs |
| Assuming all `synchronized` blocks pin on all JDKs | Unnecessary optimizations or version mismatches | Distinguish JDK 21–23 from JDK 24+ |
| Ignoring ThreadLocal inheritance | Each task retains large context | Minimize context, disable inheritance where appropriate |
| Releasing permits immediately on cancel request | Task continues running and using resources | Release when task/resource truly ends |
| Not setting deadlines | Tasks wait forever, holding objects and leases | Overall deadline and per-dependency timeouts |
| Using virtual threads for every workload | CPU-bound/lock-heavy workloads may not suit them | Choose model based on I/O, CPU, and resources |

## 13. Pre-Migration Checklist for Virtual Threads

1. Is the production runtime JDK 21+? If using preview on an older JDK, are the flags configured properly?
2. Do the framework, drivers, HTTP clients, and native libraries support virtual thread workloads?
3. Is the workload predominantly I/O-bound or CPU-bound?
4. Are there native/foreign calls or blocking operations that could pin carriers?
5. If running JDK 21–23, have blocking operations inside `synchronized` been checked?
6. Are in-flight and pending task counts bounded?
7. Do databases, HTTP, sockets, file descriptors, and direct buffers have bounded quotas/pools?
8. Are timeouts and an overall deadline configured for every request?
9. Is cancellation/interruption handled cooperatively?
10. Do tasks retain large payloads, ThreadLocals, or contexts while waiting?
11. Is the executor created/closed according to component lifecycle?
12. Are metrics in place for virtual threads, carriers, pinning, dependency waits, heap, and rejections?
13. Has the system been load tested at realistic concurrency comparing throughput, p99, CPU, memory, and downstream saturation?

## Conclusion

Virtual threads are JVM-scheduled threads running on carrier platform threads, well suited for many I/O-bound workloads with significant wait times. The API has been standardized since JDK 21; JDK 19/20 were preview releases. JDK 24 changes monitors to eliminate pinning when a virtual thread blocks inside `synchronized`, though native/foreign calls still need evaluation.

The virtual thread lifecycle comprises creation, start, mount, unmount on supported blocking, resume, and termination. Use the one-virtual-thread-per-task model, manage executors by lifecycle, and handle interruption/timeouts explicitly. Most importantly, virtual threads do not replace resource limits: enforce admission before creating too many tasks, bound CPU, database, sockets, buffers, and pending work, and monitor heap, carriers, pinning, and dependency saturation before scaling concurrency.
