# Evaluating Load on Databases, Sockets, and Heap When Scaling Concurrency

Virtual threads allow Java to create one thread per blocking task without holding an OS platform thread throughout the wait. This enables servers to handle many concurrent requests using the thread-per-request model, especially when requests spend time waiting on HTTP, JDBC, sockets, or file I/O.

However, virtual threads do not make underlying resources infinite. An application can spawn huge numbers of virtual threads while still having only a few dozen database connections, a finite number of sockets/file descriptors, bandwidth limits, and a fixed heap budget. Raising concurrency can cause many virtual threads to wait simultaneously on connections, hold request payloads in heap, or open excessive connections to external services.

Consequently, concurrency must be evaluated per resource class. Cap total active requests; assign dedicated quotas to databases, each HTTP service, and memory-heavy tasks; enforce timeouts and backpressure; and then load test to confirm throughput, latency, heap, sockets, and connection pools stay within budget.

This lesson belongs to the **RUNTIME_RESOURCE_MANAGEMENT** module: learning to manage CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; control allocation/reclamation lifecycles, set timeouts, limit load, monitor JVM/container metrics, and resolve bottlenecks or leaks. The focus is evaluating database, socket, and heap impacts when scaling concurrent tasks with virtual threads.

## 1. Virtual Threads Change Thread Cost, Not Resource Limits

Virtual threads are JVM-scheduled threads running on a pool of platform threads called carrier threads. When a virtual thread executes a JVM-supported blocking operation, it can usually unmount from its carrier so the carrier handles another virtual thread. Once ready to resume, the virtual thread remounts to continue running.

| Characteristic | Platform Thread | Virtual Thread |
|---|---|---|
| OS thread mapping | Typically one-to-one | Many virtual threads share a small set of carrier threads |
| Stack | Native stack bound to OS thread | Stack managed as stack chunks on the heap |
| Creation/wait cost | Higher, bounded by OS thread limits | Lower for many blocking tasks |
| CPU-bound tasks | Run per core count and scheduler | Still contend for CPU and carriers |
| Blocking I/O | May hold OS thread while waiting | Many JDK blocking APIs can unmount virtual threads |
| External resources | Still requires sockets, connections, buffers | Still requires sockets, connections, buffers |

Virtual threads reduce the overhead of maintaining many I/O-waiting threads. They do not increase database connection counts, file descriptor limits, remote service throughput, or container heap capacity.

### 1.1. One Virtual Thread per Task

Since JDK 21, virtual threads are a finalized API. You can create an executor using the one-virtual-thread-per-task model:

~~~java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> handleRequest(request));
}
~~~

This executor is not a fixed-worker thread pool. Each task gets its own virtual thread; do not rely on it as an automatic concurrency limiter. If producers submit hundreds of thousands of tasks, the application can spawn hundreds of thousands of virtual threads and retain large task/request contexts on the heap.

Do not pool virtual threads to reuse them like platform thread pools. Create virtual threads per task while bounding admitted tasks and concurrent dependency calls via admission control, semaphores, rate limits, or appropriate quotas.

### 1.2. Virtual Threads Do Not Make CPU-Bound Work Run Faster

Virtual threads fit workloads with substantial I/O waits. For CPU-bound computations, large virtual thread counts do not add cores. Spawning excessive compute tasks concurrently still causes CPU contention and can degrade request latency.

Classify workloads:

- I/O-bound: dominated by socket/database waits; virtual threads can raise concurrency at lower thread overhead.
- CPU-bound: dominated by computation; bound concurrency near CPU budget and consider a dedicated CPU-bound executor.
- Mixed: separate I/O and compute stages, applying distinct limits to each stage.

## 2. Concurrency Is the Number of Coexisting Work Items

Concurrency is the number of requests/tasks currently being processed or waiting to finish at a given moment. It differs from throughput (requests completed per unit time) and OS thread count.

Little's Law for a stable system:

\[
L = \lambda \times W
\]

Where:

- \(L\): average number of work items inside the system (in-flight concurrency).
- \(\lambda\): average throughput, e.g., requests/second.
- \(W\): average time an item spends in the system.

For example, if a service completes an average of 500 requests/second and each request stays in the system an average of 0.4 seconds:

\[
L = 500 \times 0.4 = 200
\]

The system has roughly 200 concurrent requests in steady state. If latency rises to 2 seconds at the same 500 requests/second throughput, average in-flight requests can rise to around 1,000.

This explains why a slow dependency can rapidly inflate heap and virtual thread counts even when request rate stays flat. Requests linger longer, holding objects and resources longer.

Little's Law describes averages in stable systems; never use it to predict bursts, tail latency, or unstable overloaded systems precisely. Load test and measure p95/p99 to establish real limits.

## 3. Budgeting Concurrency by Layer

A single global limit is rarely sufficient. One request can simultaneously consume heap, database connections, outbound sockets, file descriptors, and CPU. Each layer has distinct capacity.

| Resource Layer | Question to Answer | Control Mechanism |
|---|---|---|
| Request/in-flight | How many requests are processed simultaneously? | Admission control, concurrency limits |
| Database | How many queries/transactions run concurrently? | Connection pools, semaphores, query timeouts |
| Outbound HTTP/sockets | How many requests/connections hit each dependency? | HTTP client pools, per-host limits, rate limits |
| Heap | How many objects/payloads does each request retain? | Payload limits, bounded queues, streaming |
| File descriptors | How many sockets/files can the process open? | OS limits, connection reuse, lifecycle closing |
| CPU | How much compute work runs concurrently? | CPU executors, admission control |
| Remote services | How many requests/second and concurrent calls can a dependency handle? | Quotas, circuit breakers, backpressure |

A simple capacity model:

\[
\text{Accepted concurrency}
\le
\min(
\text{request budget},
\text{database budget},
\text{socket budget},
\text{heap budget},
\text{remote-service budget}
)
\]

In practice, requests vary in which resources they touch. Thus, pair an overall request cap with per-dependency quotas rather than relying on one single number across the whole application.

## 4. The Database Connection Pool Is a Critical Limit

Virtual threads do not create extra database connections. If a connection pool caps at 30 connections, at most roughly 30 connections can be lent out at once. Thousands of virtual threads can wait on connections simultaneously while retaining request contexts, payloads, and stack chunks on the heap.

Consequences of raising concurrency without bounding database access:

- Virtual threads waiting on connections multiply.
- Connection acquisition waits rise.
- Requests retain heap longer.
- Internal pool queues and application-layer queues grow.
- The database can overload from excessive concurrent queries/transactions.
- Rising latency pushes in-flight requests even higher per Little's Law.

### 4.1. Do Not Treat Virtual Thread Count as Connection Count

Never allocate one database connection per virtual thread assuming the database can handle all of them. Connections are expensive and strictly bounded at the database server, network, and pool.

Common design practices:

- Use a shared connection pool with an explicit maximum size.
- Hold connections only for the necessary query/transaction duration.
- Close connections via try-with-resources to return them to the pool.
- Set connection acquisition timeouts and query/statement timeouts.
- Bound concurrent DB-executing requests with semaphores or quotas.
- Monitor active, idle, pending connections and acquisition wait times.

Example illustrating bounded DB operations:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.RejectedExecutionException;
import javax.sql.DataSource;

final class CustomerRepository {
    private final DataSource dataSource;
    private final Semaphore dbPermits = new Semaphore(24);

    CustomerRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    Customer findById(long id) throws Exception {
        if (!dbPermits.tryAcquire(100, TimeUnit.MILLISECONDS)) {
            throw new RejectedExecutionException("Database is overloaded");
        }

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(
                     "select id, name from customer where id = ?")) {
            statement.setLong(1, id);
            statement.setQueryTimeout(2);

            try (ResultSet result = statement.executeQuery()) {
                if (!result.next()) {
                    return null;
                }
                return new Customer(
                        result.getLong("id"),
                        result.getString("name"));
            }
        } finally {
            dbPermits.release();
        }
    }
}
~~~

This is an illustrative example; `Customer` is an application domain type. `dbPermits` should be less than or equal to the connection pool capacity allocated to this application. Every DB access path must honor the shared quota if bounding total access; separate semaphores per repository can fail to protect a shared pool.

If `tryAcquire` times out, the request rejects early instead of waiting indefinitely. If business requirements demand waiting, use short bounded wait times; remember waiting virtual threads still exist and retain request state/heap.

### 4.2. Do Not Hold Connections Unnecessarily

Never hold a connection while calling external HTTP services, waiting on user input, processing large files, or executing long CPU work unless required by the transaction. Long-held connections starve other requests of capacity.

Typical flow:

1. Acquire connection.
2. Execute needed queries/transactions.
3. Read required data or stream under bounds.
4. Commit/rollback and close resources.
5. Perform non-DB work after the connection is returned.

If a transaction must span multiple steps, evaluate transaction duration, lock contention, and concurrent connections. Raising virtual threads can let more transactions overlap and escalate database lock waits.

### 4.3. Monitoring the Database Pool and Database Server

Monitor at minimum:

- Maximum/total/active/idle connections.
- Pending borrowers or threads/tasks awaiting connections.
- Connection acquisition latency and timeout counts.
- Query duration, transaction duration, and query timeouts.
- Database CPU, active sessions, lock waits, deadlocks, and connection limits.
- Open connections per replica and summed across the entire cluster.

If each replica configures a 30-connection pool and 20 replicas run, total configured capacity can reach 600 connections. Calculate across the entire cluster against database server limits rather than inspecting single containers.

## 5. Sockets and Outbound HTTP Under Higher Concurrency

Each TCP connection consumes file descriptors, socket state, kernel memory, and send/receive buffers. Virtual threads wait on sockets more efficiently regarding carrier threads, yet sockets remain finite resources.

Creating a new HTTP client or socket per request causes:

- Rising file descriptor usage.
- Repeated TLS/TCP handshakes raising CPU/latency.
- Accumulating `TIME_WAIT` sockets from closing many short-lived connections.
- Rapid ephemeral port exhaustion.
- Kernel socket buffer and connection-tracking overhead.
- Remote services rejecting connections or rate-limiting.

### 5.1. Reusing HTTP Clients and Connections

Create shared HTTP clients tied to application configuration and lifecycle rather than creating one per request. Reuse keep-alive connections, connection pools, and TLS sessions as supported by the client.

With HTTP/2, multiple requests multiplex over one connection, yet concurrent streams, flow control, and remote service capacity remain bounded. Never treat an HTTP/2 socket as infinite serving capacity.

Configure proper bounds:

- Maximum total connections and per-host/route connections.
- Maximum concurrent requests or streams.
- Connect timeouts, response/read timeouts, and overall deadlines.
- Idle connection timeouts and eviction.
- Retry caps and backoff.
- Response body sizes and body consumption timeouts.

Always close/consume response bodies per client API so connections return to the pool. Unclosed bodies can hold connections indefinitely and exhaust pools even after headers arrive.

### 5.2. Separate Limits per Remote Service

An application may call multiple services with varying capacities. Sharing one semaphore across all outbound calls lets one slow service steal permits from fast services.

Assign per-dependency quotas:

- Payment API: concurrency limits matching provider quotas.
- Search API: separate bounds matching latency and rate limits.
- Object storage: bounds matching bandwidth and concurrent uploads.
- Internal services: bounds aligned with agreed capacity.

Beyond concurrency limits, apply rate limits when remote services enforce requests/second quotas. Concurrency limits cap active in-flight requests; rate limits cap submission pace. Both complement one another.

### 5.3. File Descriptors and OS Limits

On Linux, open sockets and files consume file descriptors. Inspect process limits via:

~~~bash
cat /proc/<pid>/limits
ls /proc/<pid>/fd | wc -l
~~~

Max open files typically reflects `RLIMIT_NOFILE`. Containers may inherit limits from the runtime/host. If FD counts approach the limit, opening new sockets/files can fail even while heap and virtual threads have headroom.

Never fix FD errors merely by raising `ulimit -n`. Audit FDs by type, connection reuse, response body cleanup, file stream closure, and socket leaks first.

## 6. Heap Growth with Active Request Counts

Virtual threads do not allocate a fixed native stack per thread like platform threads, yet each virtual thread still has an object and heap-managed stack chunks. More importantly, it retains local variables and objects referenced by the task.

One request can hold:

- Request/response objects, DTOs, and authentication contexts.
- JSON payloads or byte arrays.
- Query parameters, materialized result sets, and entity graphs.
- Send/receive buffers, compression state, and TLS-related objects.
- Lambdas/callbacks, futures, tracing contexts, and `ThreadLocal` values.
- Intermediate pipeline results.

As concurrency rises, live object volume scales roughly with in-flight requests, depending on payload sizes and retention duration.

Budget estimate:

\[
\text{In-flight heap}
\approx
\text{Concurrent requests}
\times
\text{Average retained bytes per request}
\]

For example, if each active request retains an average of 300 KiB in objects/payloads and 2,000 requests run concurrently:

\[
2{,}000 \times 300\ \text{KiB}
\approx 586\ \text{MiB}
\]

This estimates only the working set for live requests, excluding caches, shared objects, frameworks, heap overhead, temporary allocations, and other JVM regions. Measure retained heap and heap profiles on real workloads.

### 6.1. Do Not Materialize Large Payloads for Every Request

If thousands of virtual threads simultaneously read a large file or response into byte arrays, heap can exhaust even while thread scheduling performs fine.

Mitigations:

- Cap request body and response body sizes.
- Stream payloads instead of buffering entire bodies into heap.
- Process in bounded-size chunks.
- Drop result sets/entity graphs as soon as no longer needed.
- Release buffers/response bodies immediately after processing.
- Assign separate concurrency limits for large uploads, downloads, exports, and batches.

### 6.2. ThreadLocal in Virtual Threads

Virtual threads support `ThreadLocal`, yet should not be treated like reusable pooled workers. Every virtual thread can keep its own copy of `ThreadLocal` values throughout its lifetime. Creating many virtual threads where each retains large objects drives up heap usage substantially.

Never store large caches, connections, buffer pools, or expensive objects in `ThreadLocal` on virtual threads. Prefer dependency injection, request-scoped objects, or suitable context propagation mechanisms. Where `ThreadLocal` is used, clear values at scope exit when needed and never use it to hold closeable resources.

### 6.3. Virtual Thread Stacks and -Xss

Virtual thread stacks are managed as dynamically sized stack chunks on the heap. Do not multiply virtual thread count by `-Xss` to budget native stacks as with platform threads. `-Xss` primarily configures platform/carrier thread stacks in HotSpot; it does not cap total virtual thread memory.

Virtual threads can still retain deep stack frames and object references while waiting. A long-blocked request keeps its entire stack-reachable object graph alive. Therefore, timeouts and in-flight caps remain essential.

## 7. Admission Control Before Creating Excessive Work

One virtual thread per task does not mean the application must accept every task. Admission control decides whether to admit new work based on current capacity.

Mechanisms:

- Cap total in-flight requests.
- Cap concurrency by route/tenant/dependency.
- Rate limit by client or API key.
- Use bounded queues for work allowed to wait.
- Reject early when capacity is exhausted.
- Apply backpressure so producers slow down.

Example capping total admitted requests:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;

final class RequestDispatcher implements AutoCloseable {
    private final Semaphore requestSlots = new Semaphore(500);
    private final ExecutorService executor =
            Executors.newVirtualThreadPerTaskExecutor();

    boolean submit(Request request) {
        if (!requestSlots.tryAcquire()) {
            return false;
        }

        try {
            executor.submit(() -> {
                try {
                    handle(request);
                } finally {
                    requestSlots.release();
                }
            });
            return true;
        } catch (RejectedExecutionException rejected) {
            requestSlots.release();
            throw rejected;
        }
    }

    @Override
    public void close() throws InterruptedException {
        executor.close();
    }
}
~~~

This example illustrates bounding total submitted-but-unfinished tasks. It uses `ExecutorService.close()`, available since JDK 19; virtual threads became final in JDK 21. In real applications, `Request` should enforce bounded body sizes before being captured long-term in closures; define how HTTP 429/503 is returned when `submit` returns false; and ensure server lifecycle stops accepting requests prior to closing the executor. Virtual thread executors do not maintain fixed worker pools, so the semaphore enforces the concurrency cap here.

When using `tryAcquire(timeout)`, virtual threads waiting for permits remain alive and retain contexts. Under heavy load, early rejection or explicit bounded queues usually yield more predictable heap usage.

## 8. Limiting per Dependency with Bulkheads

Bulkheads isolate capacity so a slow dependency cannot consume the entire application. Example:

| Resource | Illustrative Limit | Rationale |
|---|---:|---|
| Total in-flight requests | 500 | Keeps heap and overall work within budget |
| Concurrent DB queries | 24 | Matches connections allocated to the application |
| Payment API | 20 | Matches provider quota and service latency |
| Search API | 60 | Matches search cluster capacity and limits |
| Large exports | 4 | High per-task payload/heap cost |
| CPU-heavy reports | 6 | Matches CPU quota and benchmarks |

Numbers are illustrative only, not default configurations. Derive capacities from databases, remote services, CPU quotas, heap profiles, and load tests. When replica count changes, cluster-wide concurrency changes; recalculate per-replica quotas accordingly.

Never set every semaphore to the same number. Databases and external APIs have distinct capacities, latencies, and quotas. When one request invokes multiple dependencies, define acquisition and release order to avoid holding permits unnecessarily or creating wait cycles.

## 9. Timeouts, Deadlines, and Cancellation

Virtual threads make waiting more scalable without making waiting operations finish on their own. If a remote call lacks a timeout, the virtual thread can linger long and retain heap/resources.

Set timeouts across multiple layers:

- Overall request deadline.
- Database connection acquisition timeout.
- Query/statement timeout.
- HTTP connect timeout.
- HTTP response/read timeout.
- Connection pool acquire timeout.
- Semaphore acquire timeout.
- Shutdown and background task timeouts.

Propagate the overall deadline minus time already spent in earlier steps. Never configure long independent timeouts at each step whose sum exceeds the SLA.

On timeout or client disconnect:

1. Cancel the task if the work is no longer needed.
2. Ensure cancellation propagates to I/O APIs where supported.
3. Close response bodies, statements, result sets, and connections.
4. Release permits/semaphores in `finally`.
5. Never retry unboundedly; use backoff, retry caps, and deadlines.

Interrupts do not guarantee stopping every native call or uncooperative library. Check specific API contracts and enforce socket/database-layer timeouts.

## 10. Virtual Threads, Carrier Threads, and Pinning

Virtual threads are scheduled by the JVM onto carrier platform threads. When a virtual thread executes an unmount-capable blocking operation, the carrier is freed for another virtual thread. However, virtual threads can become pinned to carriers, reducing scheduler utilization.

JDK-specific considerations:

- On JDK 21–23, blocking inside some `synchronized` regions can pin virtual threads onto carriers.
- Starting in JDK 24, JEP 491 changes monitor implementation so virtual threads can unmount in most `synchronized` scenarios.
- Native methods and some native/foreign operations can still pin carriers; consult documentation and JFR for the running JDK.

Extended pinning keeps carriers occupied even while virtual threads wait. Do not mechanically convert all `synchronized` blocks to `ReentrantLock`; measure with JFR and change only when pinning demonstrably bottlenecks on your target JDK.

Scheduler properties like `jdk.virtualThreadScheduler.parallelism` and `jdk.virtualThreadScheduler.maxPoolSize` tune HotSpot's carrier scheduler. They are not database/socket quotas and do not replace admission control. Never raise scheduler parallelism to mask slow dependencies or exhausted DB pools.

## 11. Monitoring Virtual Threads and Resources

Traditional `ThreadMXBean` reports primarily platform thread metrics. Do not treat `getThreadCount()` as live virtual thread count.

Useful observability sources:

- Java Flight Recorder (JFR) with virtual thread start/end/pinned events when enabled in recordings.
- Virtual-thread-aware thread dumps on supporting JDKs.
- Application counters: in-flight requests, tasks started/completed/cancelled, semaphore permits, and queue depth.
- Connection pool metrics: active/idle/pending, acquire latency, and timeouts.
- HTTP client metrics: active connections, pending requests, stream counts, and response times.
- Heap/GC: heap used/committed, allocation rate, post-GC live set, and pauses.
- OS/container: RSS, file descriptors, socket counts, CPU throttling, and memory limits.

### 11.1. JFR and Thread Dumps

JFR helps pinpoint pinned virtual threads, execution durations, and thread events depending on JDK settings. Capture short recordings during load tests or incidents, then correlate timestamps with DB pool, HTTP client, and heap metrics.

Example starting a recording:

~~~bash
jcmd <pid> JFR.start name=virtual-thread-load settings=profile duration=2m filename=/tmp/virtual-thread-load.jfr
~~~

Event names and granularity depend on the JDK/JFR configuration. Verify the recording contains the expected events—especially pinning events—before drawing conclusions.

### 11.2. Dashboard Metrics

| Group | Metrics |
|---|---|
| Virtual tasks | In-flight, started, completed, rejected, cancelled |
| Admission | Permits available/used, rejected count, wait duration |
| Database | Active/idle/pending connections, acquire time, query latency, timeouts |
| HTTP/sockets | Active connections, pending requests, per-host concurrency, response latency |
| Heap/GC | Used/committed/max, post-GC live set, allocation rate, pauses |
| CPU | Process CPU, container CPU throttling, run queues |
| OS | Open FDs, socket states, ephemeral port pressure, RSS |
| Remote dependencies | Error rates, rate limits, latency, saturation signals |

Alert on trends and thresholds approaching capacity rather than virtual thread count alone. A system with 100,000 waiting virtual threads does not have 100,000 OS threads, yet it can still hold huge heap and overload dependencies.

## 12. Load Testing When Scaling Concurrency

Do not jump concurrency from hundreds to tens of thousands in one leap while watching only throughput. Step up load incrementally and measure all resource layers simultaneously.

Recommended workflow:

1. **Define the workload:** DB read/write mix, HTTP calls, payload sizes, CPU time, and wait times.
2. **Capture baseline:** platform/virtual tasks, heap, GC, DB pool, sockets, FDs, CPU, and latency at current load.
3. **Set initial bounds:** total in-flight, DB permits, per-host HTTP concurrency, and max payload.
4. **Step up concurrency:** e.g., 100, 200, 400, 800; hold each step long enough to stabilize.
5. **Measure throughput and tail latency:** requests/second, p50/p95/p99, timeouts, and rejections.
6. **Measure database:** active/pending connections, query durations, lock waits, CPU, and connection limits.
7. **Measure sockets:** active connections, pending requests, FD counts, connection reuse, and remote errors.
8. **Measure heap:** retained bytes/request, allocation rate, post-GC live set, GC pauses, and container RSS.
9. **Locate saturation point:** identify which resource hits its threshold first and where latency climbs sharply.
10. **Test mixed failure modes:** inject latency into one dependency or send bursts to confirm bulkheads and timeouts protect the rest.
11. **Check recovery after load:** confirm connections, FDs, tasks, and heap return to baseline; verify zero resource leaks.
12. **Choose production limits:** below the saturation point, leaving headroom for bursts and variance.

Stepping concurrency vs. stepping request arrival rate test different behaviors. Fixed-concurrency tests reveal capacity; open-loop arrival-rate tests reveal where queues begin growing and stability breaks down.

## 13. Example Budget Calculation for a Service

Suppose a single replica has:

- Heap budget reserved for in-flight requests: 600 MiB.
- Measured average retained memory per request: 300 KiB.
- Connection pool allocated to the application: 30 connections.
- Concurrent DB query limit: 24 to leave room for background/admin work.
- Outbound payment API limit: maximum 20 concurrent requests.

Heap ceiling estimate:

\[
\frac{600 \times 1024\ \text{KiB}}{300\ \text{KiB/request}}
\approx 2{,}048\ \text{requests}
\]

This is only a theoretical ceiling for measured request heap, before subtracting payload variance, caches, frameworks, temporary allocations, and headroom. Since the DB permits only 24 concurrent queries and the payment API permits 20 concurrent requests, total request concurrency must be tuned to workload ratios and hold durations per dependency.

If 40% of requests query the DB and hold connections an average of 100 ms, 500 requests/second create roughly:

\[
500 \times 0.4 \times 0.1 = 20
\]

average in-flight DB operations per Little's Law. If query latency climbs to 500 ms, that average rises toward 100; a 24-permit DB semaphore triggers backpressure or early rejection instead of pushing hundreds of connection waiters into the pool.

Sample numbers are not configuration recommendations. Use latency distributions, peak traffic, transaction durations, payloads, and total replica count to compute real budgets.

## 14. Common Mistakes

1. **Treating virtual threads as free resources:** they still retain objects, stack chunks, contexts, and resources.
2. **Using virtual threads instead of load limits:** task counts can grow unchecked.
3. **Allocating one connection per virtual thread:** databases and pools will overload.
4. **Letting thousands of tasks wait on DB pools:** heap stays retained even without matching OS thread growth.
5. **Creating HTTP clients/sockets per request:** inflates FDs, handshakes, and socket pressure.
6. **Failing to close response bodies:** prevents connections from returning to pools.
7. **Capping connections without capping requests:** requests still pile up in heap.
8. **Materializing large payloads:** rising in-flight requests drive heap spikes.
9. **Holding large caches in `ThreadLocal`:** every virtual thread can retain a context copy.
10. **Mistaking `-Xss` for virtual thread stack limits:** virtual threads use heap-allocated stack chunks.
11. **Raising scheduler parallelism to fix a slow DB:** more carriers do not increase database capacity.
12. **Omitting timeouts/cancellation:** virtual threads stay alive and hold resources.
13. **Enforcing only concurrency limits without rate limits:** requests/second quotas can still be breached.
14. **Sizing capacity per replica while forgetting cluster totals:** aggregate connections and outbound calls can exceed dependency limits.
15. **Checking only throughput:** tail latency, timeouts, and heap may degrade long before throughput drops.

## 15. Pre-Concurrency-Scaling Checklist

- Verified JDK and virtual thread support in all libraries used.
- Classified CPU-bound vs. I/O-bound workloads.
- Measured average and tail retained heap per request.
- Bounded total in-flight requests and payload sizes.
- Configured max DB connections, DB semaphores, and acquisition/query timeouts.
- Reused HTTP clients with per-host connection/request limits and response timeouts.
- Checked file descriptors, socket counts, and connection reuse.
- Configured rate limits, concurrency limits, rejections, and backpressure.
- Ensured response bodies, statements, result sets, connections, and buffers are closed.
- Audited `ThreadLocal` and object graphs retained by waiting virtual threads.
- Monitored JFR, pinning, heap/GC, DB pool, sockets, FDs, and CPU.
- Load tested incrementally and identified saturation points.
- Calculated quotas across total replicas and cluster-wide dependency capacity.
- Verified the system returns to steady state after load subsides.

## 16. Completion Criteria

A service using virtual threads can scale concurrency safely when:

- Virtual thread counts are governed by an admission policy suited to the workload.
- DB connection pools and concurrent queries do not exceed database capacity.
- Outbound sockets, HTTP connections, file descriptors, and remote requests are bounded.
- Heap budgets account for in-flight requests, payloads, stack chunks, and objects retained while waiting.
- Timeouts, deadlines, cancellation, and cleanup work across both success and failure paths.
- CPU-bound workloads have isolated quotas and are not confused with I/O scaling.
- JFR/thread dumps and application metrics adequately expose virtual threads and pinning.
- Load tests confirm p95/p99 latency, throughput, heap, GC, DB, sockets, and CPU meet targets.
- Capacity is recalculated whenever replica counts, pool sizes, or remote service quotas change.

Virtual threads let applications sustain many I/O-waiting tasks with lower platform thread overhead. Without appropriate bounds, that capability merely shifts bottlenecks onto other finite resources. When total requests, databases, sockets, and heap each have dedicated budgets—backed by timeouts, backpressure, and telemetry—applications can scale concurrency while preserving latency and runtime stability.
