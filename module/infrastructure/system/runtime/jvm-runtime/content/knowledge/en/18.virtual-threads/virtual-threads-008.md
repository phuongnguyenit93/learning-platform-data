# Bounding Finite Resources Even When Thread Counts Can Grow

Virtual threads allow a Java application to represent a very large number of concurrent tasks with lower management overhead than platform threads. Yet "being able to create very many virtual threads" does not mean the system has infinite resources. CPU cores, carrier threads, heap, native memory, sockets, file descriptors, database connections, external service limits, and latency budgets are all finite.

An application can create hundreds of thousands of virtual threads while still having only a small number of database connections, a fixed number of CPU cores, and a per-second request quota from a partner service. If tasks are created faster than finite resources can process them, virtual threads will pile up waiting, holding request contexts and data on the heap, increasing memory pressure, tail latency, and the risk of cascading overload.

Therefore, when designing an application using virtual threads, separate two questions: **how many waiting tasks can be represented** and **how many tasks the system can process concurrently**. Virtual threads reduce the cost of waiting tasks; they do not magically create extra CPUs, database connections, sockets, or external service capacity.

This lesson belongs to the **Virtual Threads** chapter of the RUNTIME_JVM_RUNTIME module. The module explores JVM operation from execution, memory, and GC to threads and resource management; this lesson focuses on setting limits, controlling load, creating backpressure, and measuring bottlenecks in systems using virtual threads.

After this lesson, you will be able to:

- Explain why virtual thread counts can be large while system resources remain finite.
- Distinguish virtual thread count, carrier thread count, CPU core count, and the number of actually running tasks.
- Estimate sources of heap, native memory, socket, file descriptor, and connection pool consumption.
- Use semaphores/bulkheads to limit the number of operations occupying a resource.
- Design admission control and bounded queues to bound waiting work as well.
- Distinguish concurrency limits from rate limits and timeouts.
- Avoid holding permits or connections unnecessarily.
- Identify pinning, CPU oversubscription, `ThreadLocal` retention, and downstream overload.
- Use JFR, thread dumps, metrics, and OS counters for diagnostics.

## 1. Virtual threads reduce thread overhead, not resource limits

Platform threads typically map one-to-one with OS threads in common JVMs. Each platform thread needs a native thread stack and OS-managed resources. Creating tens of thousands of platform threads can place heavy pressure on native memory and the scheduler.

A virtual thread is a lightweight thread managed by the JVM. Many virtual threads can be multiplexed onto a group of platform threads called **carrier threads**. When a virtual thread executes a blocking operation where the JVM supports unmounting, it can yield its carrier so the carrier can run another virtual thread.

That changes the cost of managing waiting tasks, yet it does not change the physical capacity of the resources those tasks need to use.

```mermaid
flowchart TB
    subgraph Tasks[Virtual threads / request tasks]
        V1[Task A]
        V2[Task B]
        V3[Task C]
        V4[Task D]
        V5[Task E]
    end
    subgraph Carriers[Carrier platform threads]
        C1[Carrier 1]
        C2[Carrier 2]
    end
    CPU[Finite CPU cores]
    DB[Database pool: 20 connections]
    API[Remote API: finite quota]
    V1 --> C1
    V2 --> C2
    V3 -. waiting for DB permit .-> DB
    V4 -. waiting for API quota .-> API
    V5 -. waiting .-> DB
    C1 --> CPU
    C2 --> CPU
```

This diagram highlights that task count can far exceed carrier or connection counts. Waiting tasks still retain part of their state and data; downstream resources retain their own limits.

## 2. Four numbers that must not be conflated

When operating virtual threads, distinguish at least four quantities:

| Quantity | Meaning | What it does not tell you |
|---|---|---|
| Virtual thread count | Number of lightweight threads created or alive. | Does not tell you how many threads are running on CPUs. |
| Carrier thread count | Number of platform threads serving the virtual-thread scheduler. | Not the number of tasks that can wait or the number of database connections. |
| CPU cores/quota | Available parallel execution capacity. | Does not tell you socket, DB, or remote API limits. |
| Resource concurrency | Number of operations allowed to use a specific resource simultaneously. | Not synonymous with existing virtual thread count. |

For instance, a service might have 80,000 live virtual threads, 8 active carrier threads, 8 available CPU cores, and a database pool of only 24 connections. The number 80,000 does not mean the service can run 80,000 SQL queries concurrently.

A task can pass through these stages:

1. Admitted into the system and assigned a virtual thread.
2. Waiting for a permit or waiting in a queue.
3. Scheduled onto a carrier to run Java code.
4. Borrowing a connection or socket.
5. Blocking on I/O and unmounting from the carrier if the operation supports it.
6. Woken up, resuming execution, and releasing resources.
7. Terminating; the virtual thread and related state become eligible for reclamation.

During waiting stages, a virtual thread may not occupy a carrier, yet it can still hold a request body, context, stack chunks, object graph, timeout state, and other references.

## 3. Resources that remain finite

### 3.1. CPU and carrier threads

CPU-bound code requires CPU time. Virtual threads do not increase core counts and do not make single-threaded computations run more parallel. If too many virtual threads run CPU-bound loops at once, they still contend for carrier threads and CPU cores.

Carrier threads are managed by the virtual-thread scheduler. On HotSpot, the default scheduler is based on `ForkJoinPool` with parallelism adjusted to available processor capacity; values can be affected by JVM flags and container CPU limits. This is an implementation detail, not the application's overall resource limit.

### 3.2. Heap and stack chunks

A virtual thread does not need its own fixed native stack like a platform thread. Its stack is managed by the JVM as stack chunks on the heap that can grow and shrink as needed. Yet each virtual thread still has objects/state, stack frames, local values, and objects referenced by the task.

If 200,000 virtual threads each retain a 32 KB request payload, the payloads alone can consume significant heap, not counting object headers, maps, buffers, stack chunks, tracing contexts, and auxiliary objects. Do not multiply a platform thread's native stack size directly per virtual thread; nor should you assume virtual threads consume zero memory.

### 3.3. Native memory and OS resources

Java applications also use native memory outside the heap, such as:

- Native stacks of carrier/platform threads.
- Metaspace and Code Cache.
- Direct buffers and memory mappings.
- TLS/native library allocations.
- Socket structures, file descriptors, and kernel buffers.
- GC/JIT/runtime structures.

`-Xmx` limits only the maximum Java heap, not the entire process memory. An application with free heap left can still hit a container memory limit or fail to open new files/sockets.

### 3.4. Database connections

Connection pools are typically far smaller than concurrent request counts. Databases also have limits on sessions, transactions, worker processes, locks, I/O, and throughput. Creating many virtual threads waiting for connections does not make the database process faster.

### 3.5. Sockets, file descriptors, and remote quotas

Each outbound connection or open file can consume a file descriptor, kernel memory, and state on the remote peer. External services may limit concurrent requests, request rates, connection counts, or quotas per tenant/API key.

### 3.6. Latency budgets

A task waiting too long still holds resources. If total time spent waiting on connections, queues, retries, and remote responses exceeds the request deadline, retaining more virtual threads merely prolongs the overload. Timeouts and cancellation are part of resource management, not just error handling.

## 4. Why can "being able to create many" overload the system?

Suppose a service receives 10,000 requests/second while the database stably handles only 1,000 queries/second. If every request spawns a virtual thread and waits on the database, waiting threads can accumulate rapidly.

```mermaid
flowchart LR
    IN[Fast incoming requests] --> VT[Create virtual thread]
    VT --> SEM[Wait for permit / connection]
    SEM --> DB[Database with finite capacity]
    DB --> OUT[Completes slower than arrival rate]
    SEM -->|backlog grows| MEM[Heap holding request state grows]
    MEM --> GC[GC pressure and latency rise]
    GC --> FAIL[Timeouts, retries, cascading overload]
```

Consequences can unfold in sequence:

1. Request arrival rate exceeds completion rate.
2. Number of waiting tasks grows.
3. Each task holds payloads, contexts, and part of an object graph.
4. Heap occupancy and allocation rate rise.
5. GC works harder; tail latency increases.
6. Requests time out; client retries add even more load.
7. The database or remote service stays overloaded.

Virtual threads make representing many waiting tasks easier; therefore, admission control and backpressure become even more important. Never turn a small connection limit into hundreds of thousands of unbounded waiting tasks.

## 5. Concurrency limits: bounding operations in progress

A concurrency limit controls how many concurrent operations occupy a resource. A simple tool is `Semaphore`.

Example limiting at most 20 in-flight database queries:

```java
final class DatabaseGate {
    private final Semaphore permits = new Semaphore(20);

    <T> T execute(Callable<T> query) throws Exception {
        permits.acquire();
        try {
            return query.call();
        } finally {
            permits.release();
        }
    }
}
```

`acquire()` waits when no permits remain. `finally` guarantees the permit is returned whether the query succeeds or throws an exception. If the thread is interrupted while acquiring, the call has not obtained a permit and does not enter `try`; hence there is no permit to release.

In real applications, clarify which resource a permit represents. If the database connection pool already limits connection count, a semaphore can act as an extra bulkhead to cap load earlier, yet avoid two uncoordinated limit layers that obscure wait times.

### 5.1. Acquire permits as close to the bounded operation as possible

Do not hold a database permit while doing unrelated work such as calling a remote API, rendering templates, or waiting on user input. If a request has multiple phases, acquire the permit only right before using that resource and release it immediately afterward.

```java
Result handle(Request request) throws Exception {
    ValidatedRequest validated = validate(request);

    Data data;
    databaseGate.acquire();
    try {
        data = repository.load(validated.id());
    } finally {
        databaseGate.release();
    }

    return transform(data);
}
```

This snippet illustrates permit scoping. In real code, wrap acquire/release in a helper or abstraction to avoid forgetting releases and to handle interruption cleanly.

### 5.2. Fairness and throughput

`new Semaphore(permits, true)` requests fairer ordering closer to FIFO, yet can lower throughput in some workloads. An unfair semaphore may yield higher throughput while letting some waiters wait longer.

Choose fairness based on latency and starvation requirements. Measure p95/p99 wait times; do not look solely at average throughput.

### 5.3. Do not use a semaphore as a connection pool

A semaphore only grants permits; it does not create, validate, reset, or close connections. If connection lifecycle management is needed, use a proper connection pool. A semaphore can limit overall concurrency or guard quotas before acquiring connections, but it does not replace a pool.

## 6. Admission control: limiting before creating more work

A semaphore inside a task limits running operations, yet if the server has already spawned hundreds of thousands of virtual threads before they wait on the semaphore, waiting threads still consume memory. To bound backlogs as well, enforce admission control at request intake or before creating tasks.

Common approaches:

- Cap the number of requests actively accepted by the server.
- Cap concurrent connections or streams at ingress.
- Use a bounded queue with finite capacity.
- Reject early with HTTP 429/503 when overloaded.
- Apply load shedding by tenant, route, or task type.
- Use a semaphore before spawning tasks/virtual threads if the architecture allows waiting at the caller or rejecting immediately.

Example of an admission gate that rejects immediately once full:

```java
final class AdmissionGate {
    private final Semaphore slots = new Semaphore(500);

    boolean tryEnter() {
        return slots.tryAcquire();
    }

    void leave() {
        slots.release();
    }
}
```

At the HTTP handler layer, if `tryEnter()` returns `false`, the server can return 503/429 or enqueue the request into a bounded queue. If a slot is acquired, release it in `finally` when the request ends.

```java
void handleRequest(HttpExchange exchange) throws IOException {
    if (!admission.tryEnter()) {
        exchange.sendResponseHeaders(503, -1);
        return;
    }

    try {
        process(exchange);
    } finally {
        admission.leave();
    }
}
```

This is handler-style pseudocode; concrete server APIs may be asynchronous and need to tie release to completion/cancellation callbacks. The core point is acquiring slots at ingress before the system accumulates unbounded request state.

## 7. Bounded queues and backpressure

Backpressure slows down or rejects producers when consumers cannot keep up. A finite queue turns overload into a bounded, observable state.

```mermaid
flowchart LR
    P[Producer / incoming requests] --> Q[Bounded queue: capacity N]
    Q --> W1[Worker 1]
    Q --> W2[Worker 2]
    Q --> W3[Worker 3]
    Q -->|full| R[Block, reject, or shed load]
```

Options when the queue is full:

- **Block producer:** fits when upstream can wait and timeouts are managed.
- **Reject:** fail fast so clients shed load or retry with backoff.
- **Drop:** only when data can be discarded per policy, such as best-effort telemetry.
- **Caller-runs:** the producer executes the work itself to slow submission rate; consider thread affinity and request latency.

Never use an unbounded queue for work that can arrive faster than it completes. Unbounded queues merely delay when overload surfaces and typically grow memory until GC stalls or OOM occurs.

### 7.1. Bounded worker pools for CPU-bound work

Virtual threads are no reason to run unbounded CPU-bound computations simultaneously. Offload heavy calculations to an executor with bounded parallelism and a finite queue:

```java
int parallelism = Runtime.getRuntime().availableProcessors();

ThreadPoolExecutor cpuPool = new ThreadPoolExecutor(
        parallelism,
        parallelism,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.AbortPolicy());
```

This is a platform-thread pool with bounded workers and queue. When the queue fills, `RejectedExecutionException` signals that admission must handle it. Inside containers, `availableProcessors()` usually reflects CPU quota per JVM/container support, though you still must measure and account for background load.

### 7.2. Do not confuse queue capacity with concurrency

Queue capacity bounds waiting tasks. Worker count or a semaphore bounds running tasks or resource holders. A system typically needs both:

- At most 20 database queries executing concurrently.
- At most 200 requests waiting for database processing.
- Requests exceeding thresholds rejected or throttled at ingress.

Limiting concurrency alone while leaving backlogs unbounded still lets memory grow. Limiting queues alone without bounding worker resources still allows downstream overload.

## 8. Concurrency limits vs. rate limits

These two limits solve different problems:

| Limit type | Question | Example |
|---|---|---|
| Concurrency limit | How many operations are in flight simultaneously? | At most 20 DB queries running. |
| Rate limit | How many operations are started over a time window? | At most 500 requests/second to a partner API. |
| Queue limit | How many operations are allowed to wait? | At most 300 requests in the backlog. |
| Deadline/timeout | How long is an operation allowed to live or wait? | Request must finish within 2 seconds. |

A remote API might allow 100 concurrent requests yet only 50 requests/second. A semaphore of 100 is insufficient to comply with the rate quota; an appropriate rate limiter/token bucket/leaky bucket is needed.

Rate limits also do not bound tasks retaining memory if tasks become slow. Combine concurrency, queues, and deadlines to protect the full lifecycle.

## 9. Timeouts, cancellation, and deadline propagation

A virtual thread waiting too long on a resource still holds state. Timeouts cap wait durations; cancellation stops work that is no longer needed.

### 9.1. Timeout when acquiring a permit

```java
boolean acquired = permits.tryAcquire(200, TimeUnit.MILLISECONDS);
if (!acquired) {
    throw new ServiceUnavailableException("Database capacity is busy");
}

try {
    return repository.query();
} finally {
    permits.release();
}
```

This snippet must live inside a method that handles `InterruptedException` appropriately. If interrupted before obtaining a permit, do not release a permit. If a permit is acquired, `finally` must return it.

### 9.2. Overall deadlines instead of overly long per-step timeouts

A request may traverse a queue, DB, remote API, and serialization. If each stage has an independent long timeout, total duration can exceed the client deadline. Better to pass a remaining deadline and compute per-step timeouts from the remaining budget.

Mental model example:

```text
Request deadline: 2,000 ms
├── Admission wait: max 100 ms
├── DB acquisition + query: max 500 ms
├── Remote API: max 900 ms
└── Transform/response: remaining budget
```

This is an allocation example, not default numbers. Use your system's real deadline and subtract elapsed time before each call.

### 9.3. Cancellation and interruption

When a client disconnects or the deadline expires, work that has lost value can be canceled. Code must respond to interruption and clean up resources in `finally`/`try-with-resources`.

```java
try {
    callRemoteService();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
```

Do not swallow `InterruptedException` and keep running as if nothing happened. When APIs allow, propagate cancellation down to DB/HTTP clients to halt downstream work. Canceling a `Future` does not guarantee a native call or remote server stops immediately; understand your client library's semantics.

## 10. Per-resource limits: bulkheads

Applications often call multiple different downstreams. If all share a single global limit, one slow dependency can consume all capacity and starve other dependencies.

Bulkheads partition capacity by resource or request group:

```mermaid
flowchart TB
    IN[Incoming virtual-thread requests]
    IN --> A[Permit group: Database]
    IN --> B[Permit group: Payment API]
    IN --> C[Permit group: Search API]
    A --> DB[DB pool]
    B --> PAY[Payment service]
    C --> SEARCH[Search service]
```

Examples:

- Database: max concurrent queries aligned with the connection pool.
- Payment API: small concurrency, short timeouts, and quota-based rate limit.
- Search API: isolated capacity, able to degrade or return cached data when overloaded.
- CPU transforms: dedicated executor with worker count near CPU capacity.

Isolating bulkheads keeps one slow dependency from exhausting permits for others. Avoid nesting too many semaphore layers that could deadlock or hold one permit while waiting on another resource.

### 10.1. Ordering when acquiring multiple permits

If a task needs two resources, such as a DB permit and a remote API permit, acquiring them in inconsistent orders across code paths can cause deadlocks or hold resources too long.

Rules:

- Design to avoid holding multiple permits simultaneously when possible.
- If unavoidable, enforce a single consistent acquisition order.
- Use timeouts and cancellation.
- Release in `finally` in reverse order.
- Measure wait times per permit to detect bottlenecks.

## 11. ThreadLocal and data bound to virtual threads

Virtual threads are not reused like platform worker threads in a standard pool. That avoids certain context-leak bugs between requests on reused threads, yet it does not make `ThreadLocal` free.

If each virtual thread creates a `ThreadLocal` holding a large request context, that object stays alive at least as long as the thread retains the reference. With very many virtual threads, total memory can be substantial.

Considerations:

- Avoid placing connections, large buffers, or heavy object caches in per-virtual-thread `ThreadLocal`s.
- Do not use `ThreadLocal` to pool expensive resources in the style meant for platform-thread pools.
- Clean up temporary data with `remove()` when thread lifetime outlasts the business scope.
- Watch `InheritableThreadLocal`: values can be inherited when spawning virtual threads; copying or retaining references can raise memory usage.
- Use explicit context passing or `ScopedValue` where suitable for your project's JDK/API version.

`ScopedValue` is designed for data bound to a dynamic scope and has different semantics from `ThreadLocal`; availability and stability depend on the Java version in use. Do not blindly replace every `ThreadLocal` with `ScopedValue` without checking APIs and lifecycles.

## 12. Pinning and carrier threads

A virtual thread typically unmounts when blocking on JVM-supported operations. Yet there are cases where it retains its carrier while waiting, reducing the number of carriers available to run other virtual threads.

### 12.1. Pinning across JDK versions

In JDK 21–23, blocking while holding an intrinsic monitor (`synchronized`) can pin a virtual thread to its carrier in certain scenarios. Native/foreign calls can also keep a virtual thread attached to its carrier.

JDK 24 improves monitor behavior via JEP 491, allowing virtual threads to unmount when blocked in many monitor-holding situations. However, native/foreign calls and special cases still require verification on your specific JDK. Do not apply JDK 21–23 pinning diagnostics verbatim to newer JDKs.

### 12.2. Why does pinning matter?

If many virtual threads pin carriers while blocking, the scheduler can run short of carriers to execute other virtual threads. Increasing virtual thread count will not fix the problem; locate code paths holding carriers and check whether critical sections can be shortened or native call patterns changed.

### 12.3. How to observe pinning

JFR on virtual-thread-capable JDKs can emit events such as `jdk.VirtualThreadPinned`. Event names, thresholds, and configurations depend on the runtime. Inspect:

```bash
jfr metadata recording.jfr
jfr summary recording.jfr
```

Then print the event if present:

```bash
jfr print --events jdk.VirtualThreadPinned recording.jfr
```

Absence of events in a recording does not prove pinning never occurred; the event might be disabled, unsupported, or below the recording threshold.

## 13. Scheduler tuning does not replace admission control

HotSpot provides system properties related to the virtual-thread scheduler, for example:

- `jdk.virtualThreadScheduler.parallelism`: target parallelism level of the scheduler.
- `jdk.virtualThreadScheduler.maxPoolSize`: maximum carrier pool limit per implementation.

Defaults and tunability depend on the JDK. Check runtime flags/properties and version-specific documentation before modifying them.

Increasing parallelism can help CPU-bound workloads utilize more available cores if previously capped low, yet it does not add CPU quotas, DB connections, or remote API quotas. Increasing max pool size is also not a universal fix for blocking; it can increase platform thread counts and native stacks.

Distinguish:

- **Scheduler tuning:** adjusting how many carriers can execute virtual threads.
- **Admission control:** limiting how many requests/tasks are accepted.
- **Resource concurrency limits:** limiting operations actively using a resource.
- **Rate limits:** limiting the rate at which operations start.
- **Backpressure:** throttling producers when consumers cannot keep up.

Place limits at the right layer before considering scheduler flags.

## 14. Choosing limits based on actual capacity

There is no single semaphore number valid for every application. Capacity should be derived from measurements and resource limits.

### 14.1. Database

If a connection pool has 30 connections, maximum query concurrency generally should not noticeably exceed the connection capacity allocated to that service. Nor must you necessarily use all 30 if other apps share the database or heavy queries cause lock/I/O pressure.

Measure:

- Active/idle connections.
- Waiters and connection acquisition times.
- Query latency and database CPU/I/O.
- Transaction durations, lock waits, and timeouts.
- Throughput and error rates.

### 14.2. Remote APIs

Use provider quotas and observed latency to set rate/concurrency limits. If the API enforces quotas per key or tenant, apply limits at that matching scope. Use retries with exponential backoff and jitter; never retry simultaneously right away upon receiving 429/503.

### 14.3. CPU work

Measure CPU utilization, runnable queues, throughput, and tail latency. Use an executor with bounded worker count and bounded queue for CPU-bound tasks. Virtual threads can preserve synchronous code structure for requests, yet heavy compute still requires bounded parallelism.

### 14.4. Memory

Measure heap occupancy, allocation rate, live set, GC pauses, direct buffer usage, native memory, and container RSS. Estimate a waiting task's memory by running a representative workload and comparing heap histograms/JFR allocations; do not just multiply assumed stack sizes.

## 15. Example design of a resource-bounded service

Suppose a service receives HTTP requests, each querying a database and then calling a remote API. The design needs:

- Limits on admitted requests.
- Limits on concurrent DB queries.
- Concurrency and rate limits on the remote API.
- Overall deadlines.
- Fast overload rejection.
- Guaranteed permit release on exceptions or cancellation.

Conceptual pattern:

```java
final class ResourceLimits {
    final Semaphore requests = new Semaphore(500);
    final Semaphore database = new Semaphore(20);
    final Semaphore remoteApi = new Semaphore(40);
}

final class RequestService {
    private final ResourceLimits limits;

    RequestService(ResourceLimits limits) {
        this.limits = limits;
    }

    Response handle(Request request) throws Exception {
        if (!limits.requests.tryAcquire()) {
            throw new OverloadedException("Too many in-flight requests");
        }

        try {
            Data data;
            if (!limits.database.tryAcquire(150, TimeUnit.MILLISECONDS)) {
                throw new OverloadedException("Database is busy");
            }
            try {
                data = loadFromDatabase(request);
            } finally {
                limits.database.release();
            }

            RemoteResult remote;
            if (!limits.remoteApi.tryAcquire(100, TimeUnit.MILLISECONDS)) {
                throw new OverloadedException("Remote API is busy");
            }
            try {
                remote = callRemote(data);
            } finally {
                limits.remoteApi.release();
            }

            return buildResponse(data, remote);
        } finally {
            limits.requests.release();
        }
    }
}
```

This illustrates limit scoping, not a complete HTTP framework. In production, add:

- Remaining deadline tracking rather than isolated per-permit timeouts only.
- Rate limiters for time-windowed quotas.
- Dedicated connection pool/client timeouts for DB and HTTP.
- Mapping overload errors to appropriate HTTP status codes.
- Cancellation when clients disconnect or deadlines expire.
- Metrics for per-permit wait times and rejected requests.
- Capacity tuning based on real load and shared resources.

### 15.1. Points to review in the example

The `requests` permit spans the entire request; `database` and `remoteApi` permits are held only during their respective stages. Thus, a request does not occupy a DB connection permit while calling the remote API. If DB and remote API calls must run in parallel, redesign the lifecycle and limits for each branch.

A semaphore does not replace timeouts inside drivers/clients. A query holding a permit can still hang inside the driver if the driver lacks a query timeout or cancellation. Configure timeouts on the actual client APIs.

## 16. Metrics to monitor

To verify limits are working properly, collect metrics layer by layer:

| Layer | Metrics to monitor |
|---|---|
| Ingress/admission | Requests accepted/rejected, in-flight requests, queue depth, queue wait time. |
| Virtual threads | Live/started/terminated virtual threads if exposed by runtime, waiting task count, task lifetime. |
| Carrier/scheduler | Carrier count, scheduler parallelism, CPU utilization, pinned events, runnable backlog. |
| Semaphore/bulkhead | Permits available, active operations, acquire wait time, timeout/rejection counts. |
| Database | Active/idle connections, acquisition wait, query latency, lock wait, timeouts. |
| Remote API | In-flight requests, request rate, 429/5xx, retry counts, latency. |
| Memory | Heap used/live set, allocation rate, GC pauses, direct buffers, native memory, RSS. |
| OS | Open file descriptors/handles, socket count, CPU quota/throttling, context switches. |
| Service | Throughput, error rate, p50/p95/p99 latency, deadline exceeded. |

In particular, track **permit wait time** separately from **resource service time**. If a query takes only 30 ms yet waits 800 ms for a permit, the bottleneck is admission/capacity or downstream saturation, not the query's Java execution speed.

## 17. Diagnostics with JFR, thread dumps, and OS tools

### 17.1. Java Flight Recorder

JFR can record virtual thread events, thread start/end, parking, monitor contention, socket/I/O, allocations, and CPU samples depending on JDK/profile. Event names and fields vary across versions; inspect metadata before filtering:

```bash
jfr metadata recording.jfr
jfr summary recording.jfr
```

Helpful events if supported by the runtime include:

- `jdk.VirtualThreadStart` and `jdk.VirtualThreadEnd` for lifecycle visibility.
- `jdk.VirtualThreadPinned` for investigating pinning.
- `jdk.ThreadPark` for parking durations.
- `jdk.JavaMonitorEnter` for monitor contention.
- `jdk.SocketRead` / `jdk.SocketWrite` for observing socket waits if recorded.
- Allocation events and execution samples for memory/CPU visibility.

Example starting a recording:

```bash
jcmd <pid> JFR.start name=virtual-resource-study settings=profile duration=90s filename=virtual-resource-study.jfr
```

Read the summary and events matching metadata:

```bash
jfr summary virtual-resource-study.jfr
jfr print --events jdk.VirtualThreadPinned,jdk.ThreadPark,jdk.JavaMonitorEnter virtual-resource-study.jfr
```

Absence of events in a file does not prove the phenomenon never happened; events may be disabled, unsupported, or below thresholds.

### 17.2. Thread dumps

```bash
jcmd <pid> Thread.print -l
```

Thread dumps help locate threads waiting on semaphores/locks, inside JDBC/HTTP calls, running CPU loops, or pinned in code segments. How virtual threads are shown depends on the JDK. Some runtimes provide JSON thread dumps covering virtual threads; inspect `jcmd <pid> help` and version-specific docs.

A thread dump is a snapshot. Capture multiple dumps spaced apart to see whether backlogs grow and the same stacks repeat.

### 17.3. Native memory and OS resources

On HotSpot, Native Memory Tracking (NMT) can help observe several native allocation categories if enabled at JVM startup:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
jcmd <pid> VM.native_memory summary
```

NMT has overhead and does not cover all native library allocations or every kernel resource. Pair it with OS tools to check file descriptors, socket counts, process memory, and CPU throttling.

### 17.4. Correlating metrics rather than looking solely at thread counts

If live virtual-thread count is high, check simultaneously:

- Queue/admission depth.
- Semaphore waiters and permit availability.
- DB connection acquisition waits.
- Remote API latency/rate limits.
- Heap live set and allocation rate.
- Carrier utilization and pinned events.
- Request deadline-exceeded and retry rates.

A high virtual thread count may simply reflect many normal I/O-waiting requests. Only by correlating with backlogs, memory, and latency can you identify overload.

## 18. Process for handling abnormal virtual thread growth

1. **Identify the entry point:** which requests, messages, scheduled tasks, or background producers are spawning virtual threads?
2. **Measure arrival vs. completion rates:** if arrival rate exceeds completion rate, backlogs will grow.
3. **Locate common wait states:** DB pools, semaphores, sockets, monitors, queues, or sleeps.
4. **Identify finite resources:** CPU, carriers, connections, file descriptors, remote quotas, or memory.
5. **Measure wait times separately:** queue waits, permit waits, connection acquisition, and remote latency.
6. **Set admission limits:** cap accepted requests/tasks before building large backlogs.
7. **Set resource concurrency limits:** protect DB, APIs, files, or CPU work with proper bulkheads.
8. **Set queue capacities and overload policies:** bounded blocking with timeouts, rejection, or load shedding.
9. **Enforce deadlines and cancellation:** halt expired work, return permits, and close resources.
10. **Check pinning/ThreadLocal:** locate held carriers and long-retained object graphs.
11. **Re-measure under the same workload:** compare throughput, p95/p99, memory, error rates, and downstream health.

Do not solve backlogs by infinitely raising carrier counts, `-Xmx`, or connection counts. First pinpoint which resource is the bottleneck and which capacities can genuinely be increased.

## 19. Lab exercise: bounding a downstream resource with virtual threads

The objective is demonstrating that virtual threads can create many waiting tasks while a semaphore caps concurrent operations and an admission gate caps accepted tasks.

### 19.1. Illustrative code

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class VirtualResourceLimitDemo {
    private static final Semaphore admission = new Semaphore(200);
    private static final Semaphore database = new Semaphore(20);
    private static final AtomicInteger activeQueries = new AtomicInteger();
    private static final AtomicInteger peakQueries = new AtomicInteger();

    static void handle(int requestId) throws InterruptedException {
        if (!database.tryAcquire(500, TimeUnit.MILLISECONDS)) {
            throw new IllegalStateException("Database is busy");
        }

        try {
            int active = activeQueries.incrementAndGet();
            peakQueries.accumulateAndGet(active, Math::max);
            try {
                // Simulate a query using a connection.
                Thread.sleep(100);
            } finally {
                activeQueries.decrementAndGet();
            }
        } finally {
            database.release();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
            for (int i = 0; i < 1_000; i++) {
                if (!admission.tryAcquire()) {
                    // Overloaded: reject or record shed request.
                    continue;
                }

                int requestId = i;
                try {
                    executor.submit(() -> {
                        try {
                            handle(requestId);
                        } catch (InterruptedException e) {
                            Thread.currentThread().interrupt();
                        } finally {
                            admission.release();
                        }
                    });
                } catch (RuntimeException e) {
                    admission.release();
                    throw e;
                }
            }
        }

        System.out.println("Peak concurrent queries: " + peakQueries.get());
    }
}
```

In this example, at most 200 tasks are admitted concurrently and at most 20 tasks occupy the simulated query region together. Requests exceeding the admission limit are skipped to illustrate load shedding; production systems should return clear statuses or record rejections explicitly. The executor closes once tasks finish.

### 19.2. What to observe

- `peakQueries` does not exceed 20.
- The admission gate allows no more than 200 tasks admitted simultaneously.
- If query duration increases, permit waits grow and timeouts may occur.
- If the admission gate is removed while keeping the database semaphore, virtual threads waiting for permits can grow with submitted requests.
- If both limits are removed, the application can accumulate huge backlogs and cause memory pressure.

### 19.3. Lab extensions

1. Increase request count and measure rejected tasks.
2. Replace `Thread.sleep()` with real DB queries in a small-quota test environment.
3. Record JFR to inspect virtual-thread lifecycles, parks, and allocations.
4. Measure p95/p99 permit wait time and query duration.
5. Vary the concurrency limit and queue/admission limit independently.
6. Add an overall deadline and cancel tasks when requests become invalid.
7. Compare CPU-bound workloads against I/O-bound workloads.

This lab teaches bounding mechanics; do not treat simulated sleep results as throughput benchmarks for databases or HTTP clients.

## 20. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| You can create many virtual threads, so you can handle infinite requests. | CPU, memory, connections, sockets, quotas, and latency remain finite. |
| Virtual threads consume no memory. | They avoid dedicated fixed native stacks, yet still have objects, stack chunks, locals, and request state. |
| A virtual thread always occupies one carrier. | It can unmount when blocking on supported operations and remount later. |
| Increasing carrier parallelism fixes DB bottlenecks. | Carriers do not add database connections or database capacity. |
| A semaphore inside tasks is enough to limit the whole system. | If unbounded tasks are spawned before acquiring, waiting virtual threads still retain memory; admission control is needed. |
| Semaphores replace connection pools. | Semaphores only grant permits; pools manage connection lifecycles. |
| A concurrency limit is also a rate limit. | Bounding concurrent operations differs from bounding operations per second. |
| Unbounded queues avoid rejecting requests. | They delay overload and can grow memory until OOM occurs. |
| Virtual threads make CPU-bound code faster. | CPU-bound throughput remains bounded by cores and carrier scheduling. |
| `ThreadLocal` is free because virtual threads are light. | Many `ThreadLocal` values can retain large object graphs on the heap. |
| Pinning is identical on every JDK. | Monitor pinning behavior changed starting in JDK 24; native/foreign calls still vary by version. |
| Seeing no `VirtualThreadPinned` event means zero pinning. | The event might be unsupported, disabled, or below the threshold. |
| Raising `-Xmx` always resolves overload. | Native memory, file descriptors, connection pools, or remote quotas may be the bottleneck. |
| Separate per-call timeouts always protect request deadlines. | Combined timeouts can exceed the deadline; propagate remaining deadlines across the pipeline. |

## 21. System design checklist for virtual threads

Before deploying or increasing concurrency, check:

1. Where are requests/tasks admitted, and is there an admission limit?
2. How long can peak arrival rate exceed completion rate?
3. How much heap/native memory does each task retain while waiting?
4. Do carrier counts and CPU quotas fit the CPU-bound portion?
5. Does the database connection pool have an explicit limit?
6. Do remote APIs have separate concurrency limits and rate limits?
7. Are sockets, file descriptors, direct buffers, and native resources bounded?
8. Do queues have finite capacities and overload policies?
9. Are semaphores/permits acquired at the right scope and released on every exit path?
10. Are timeouts, deadline propagation, and cancellation in place?
11. Are permits ever held unnecessarily while waiting on another resource?
12. Do large `ThreadLocal`s or context objects live too long?
13. Is pinning or native blocking holding carriers?
14. Do metrics separate queue wait, permit wait, and resource service time?
15. Are p95/p99, rejections, retries, GC, and downstream health measured under the same workload?

## 22. Self-check

**Scenario 1:** A service spawns 100,000 virtual threads, yet the database pool has 20 connections. How many queries can hold connections simultaneously?

**Hint:** You cannot infer this from virtual thread count; the connection pool limits concurrent connections—at most around 20 if all connections belong to this service and no lower limit exists.

**Scenario 2:** A semaphore of 20 is placed inside each task, yet the server creates unbounded virtual threads for every incoming request. Is the system fully protected?

**Hint:** Not yet. Only the operation is bounded; tasks waiting on the semaphore can still grow and hold memory. Admission control/backpressure is needed before building backlogs.

**Scenario 3:** A remote API allows up to 100 concurrent calls, yet its quota is only 30 calls/second. Which mechanisms are needed?

**Hint:** Use a concurrency limit and a separate rate limiter; a semaphore alone does not limit start rate over time.

**Scenario 4:** A CPU-bound workload slows down as virtual thread counts increase. Why?

**Hint:** Many runnable tasks still contend for carrier threads and CPU cores; virtual threads do not add compute capacity.

**Scenario 5:** Virtual thread count, heap usage, and p99 latency increase, yet carrier utilization is not high. What should you inspect?

**Hint:** Tasks may be waiting on DB, semaphores, sockets, or remote services; inspect queue depth, permit waits, connection acquisition, request state, and timeouts.

**Scenario 6:** A task hits its deadline yet continues holding a DB permit. What must be added?

**Hint:** Cancellation/deadline propagation down to the query client, plus guaranteed permit/connection release in `finally` or a resource scope.

**Scenario 7:** A `ThreadLocal` holds a 1 MB payload per virtual thread. What happens with tens of thousands of long-lived tasks?

**Hint:** Total retained object graphs can create substantial memory pressure even though individual virtual threads are lighter than platform threads.

**Scenario 8:** Does increasing `jdk.virtualThreadScheduler.parallelism` resolve remote API 429 responses?

**Hint:** No. 429 is a quota/rate issue; rate limits, backoff, and admission control per the API contract are required.

## Conclusion

Virtual threads make representing many concurrent tasks lighter, especially for I/O-waiting workloads. Yet they do not make CPUs, carriers, heap, native memory, connection pools, sockets, file descriptors, or external service quotas infinite. Proper design places limits at multiple layers: admission control to bound accepted work, bounded queues to bound backlogs, semaphores/bulkheads to bound operations using a resource, rate limiters to protect quotas, and deadlines/cancellation to avoid holding resources too long. Measure wait times, resource utilization, memory, pinning, and tail latency together; virtual thread count alone is never enough to assess system health.
