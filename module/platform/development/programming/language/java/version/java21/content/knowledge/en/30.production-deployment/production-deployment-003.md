# Sizing Connection Pools and Resources When Enabling Virtual Threads

Virtual threads allow Java applications to serve many concurrent blocking tasks with lower thread overhead than platform threads. However, they do not increase database connection counts, HTTP service quotas, network bandwidth, file descriptors, or CPU capacity. In production deployments, finite resources must be sized according to each dependency's real capacity, and the amount of work entering the system must be controlled.

The core principle is **never use the size of a virtual-thread executor to limit external resources**. Use one virtual thread per task; limit database connections with a connection pool, limit requests to downstream services with a semaphore or rate limiter, and limit CPU-bound work with a bounded-concurrency executor.

## 1. Distinguishing Virtual Threads from Connection Pools

`Executors.newVirtualThreadPerTaskExecutor()` creates a new virtual thread for every submitted task. This executor is not a fixed-size pool and does not reuse virtual threads. The number of tasks accepted is not automatically capped by the number of carrier threads.

A connection pool manages a different resource: physical or logical connections to a database. Each connection held by a request can occupy a slot on the database server for the duration of the transaction or query requiring that connection. Maximum connection counts must respect the budget of the database and all applications connecting to it.

| Component | Manages | What should it limit (or not)? |
|---|---|---|
| Virtual-thread-per-task executor | Task lifecycle and virtual threads | Do not use to limit database connections or external service quotas |
| JDBC connection pool | Database connections | Limit the number of connections concurrently borrowed by the application |
| `Semaphore` | Number of tasks entering a work section | Limit concurrency to a dependency or shared resource |
| Rate limiter | Number of calls within a time window | Enforce per-second/per-minute service quotas |
| Bounded CPU executor | Running and queued CPU-bound work | Prevent overloading CPUs with too many heavy computations simultaneously |

Do not create a fixed pool of virtual threads merely to cap concurrency. Place limits directly on the resource that actually needs protection.

## 2. Budgeting Database Connections

An instance's pool size must fit within the database connection budget allocated across the entire system. Start by determining:

1. The maximum connection limit of the database or proxy.
2. Connections reserved for administration, migrations, monitoring, backups, and operational tasks.
3. Connections consumed by other applications.
4. The maximum number of instances the system can scale out to, not just the average instance count.
5. The number of connection pools per instance; a single application may maintain separate pools for multiple datasources.

A simple budget formula:

\[C_{app} = C_{db} - C_{reserve} - C_{other}\]

\[C_{instance} \leq \left\lfloor \frac{C_{app}}{N_{maxInstances}} \right\rfloor\]

Where `C_db` is the database connection limit, `C_reserve` is operational reserve, `C_other` is connections used by other applications, and `N_maxInstances` is the maximum number of instances that can run concurrently. This is a budget ceiling, not a recommendation to consume all of those connections.

For example, suppose a database allows 120 connections, 20 are reserved for admin and other tasks, leaving 100 for this service. If autoscaling can run up to 5 instances, the service's total maximum pool size should not exceed 20 connections per instance. If each instance has two datasources, split that budget of 20 across both pools.

When autoscaling increases instance count, total connections grow proportionally. Sizing a pool based on a single instance and then scaling out without computing the total can exhaust database connections even while each individual instance looks healthy.

## 3. Do Not Size Pools Based Only on CPU Count or Virtual Thread Count

A connection pool serves the database, so connection counts must reflect the database's ability to process queries and transactions. Influencing factors include:

- Throughput of database operations.
- Average time an operation holds a connection, including query execution time and time the application holds the connection inside a transaction.
- Degree of parallelism the database can handle without increasing lock contention, I/O wait, or queueing.
- Connections shared with other applications and jobs.
- Variance in query duration, long-running transactions, and peak workloads.

CPU core count is useful for sizing CPU-bound tasks, but it is not a direct formula for sizing JDBC pools. A database often achieves optimal throughput with far fewer connections than the number of waiting virtual threads.

## 4. Using Little's Law to Estimate Initial Concurrency

Little's Law describes the relationship between the average number of items in a system (`L`), throughput (`λ`), and average time spent in the system (`W`):

\[L = \lambda \times W\]

For a connection pool, you can use the throughput of operations that actually hold a connection and the average connection-hold duration to estimate the average number of busy connections.

For example, if a service executes 100 database operations per second and each operation holds a connection for an average of 40 ms (0.04 seconds), the estimated average busy connections is:

\[L = 100 \times 0.04 = 4\]

Four connections is the average busy count under these assumptions, not a guaranteed optimal pool size. You still need data on peak traffic, p95/p99 hold times, long transactions, bursts, and database capacity. Measure empirically to find the point where target throughput is met while latency and DB resources remain within bounds.

If each request calls the database multiple times, `λ` in the calculation must be the rate of connection acquisitions, not the incoming HTTP request rate. If a request holds a connection across unrelated steps unnecessarily, hold time grows and the pool requires more slots.

## 5. Measuring Hold Time and Avoiding Holding Connections Too Long

A connection should only be borrowed for the time needed to access the database. Do not hold a connection while making HTTP calls, waiting on a message broker, sleeping, or performing long CPU computations.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import javax.sql.DataSource;

static Account loadAccount(DataSource dataSource, long accountId)
        throws Exception {
    String sql = "select id, name from account where id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, accountId);

        try (ResultSet result = statement.executeQuery()) {
            if (!result.next()) {
                return null;
            }
            return new Account(
                    result.getLong("id"),
                    result.getString("name"));
        }
    }
}
```

The `DataSource` in the example should be backed by a connection pool configured with limits and timeouts. `try-with-resources` closes the logical connection after the operation; with a pooled datasource, the connection is returned to the pool for reuse.

JDBC is a blocking API, and whether a virtual thread unmounts while the driver waits on I/O depends on how the driver and runtime implement the operation. Check your driver version and measure with JFR on the exact JDK; do not assume every driver behaves identically. On Java 21, blocking inside a `synchronized` block or native call can pin the virtual thread to its carrier.

Do not acquire a connection early and then perform unrelated work. If you need to call an external service and then write the result to the database, consider completing the external call first and opening a short transaction afterward to persist the data, provided business logic permits it.

## 6. Configuring the Connection Pool for the Workload

Connection pool libraries use different property names, but generally expose equivalent parameters:

| Parameter | Meaning | How to choose |
|---|---|---|
| Maximum pool size | Maximum connections the pool can hand out concurrently | Stay within the per-instance and database connection budget |
| Minimum idle | Idle connections the pool tries to maintain | Choose based on baseline load and connection-creation cost; no need to match maximum by default |
| Connection acquisition timeout | Maximum time to wait when borrowing a connection | Align with request deadlines and SLA |
| Idle timeout | Time an idle connection remains before it may be closed | Match pool and database characteristics |
| Maximum lifetime | Maximum lifespan of a connection in the pool | Coordinate with database or proxy timeouts/rotation |
| Validation/keepalive | Testing or keeping connections alive | Enable only as needed per pool/database guidance |

Do not copy a configuration set from another environment without accounting for instance count, database limits, and query profiles. Properties like `maximumPoolSize`, `connectionTimeout`, or `minimumIdle` belong to specific pool libraries, not standard Java APIs.

When the pool runs out of connections, virtual threads can wait to borrow one. Waiting can be fine for virtual threads, but without an acquisition timeout and an inbound request cap, the number of waiting virtual threads can pile up, consuming memory and spreading latency.

## 7. Using a Semaphore to Limit Concurrency to External Services

Not every dependency has a configurable connection pool. You can use a `Semaphore` to bound the number of concurrent calls hitting a service—for example, a partner API with a concurrency limit.

```java
import java.io.IOException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

final class PartnerClient {
    private final HttpClient client;
    private final Semaphore permits;

    PartnerClient(HttpClient client, int maxConcurrentCalls) {
        if (maxConcurrentCalls <= 0) {
            throw new IllegalArgumentException("maxConcurrentCalls must be positive");
        }
        this.client = client;
        this.permits = new Semaphore(maxConcurrentCalls);
    }

    String fetch(HttpRequest request)
            throws IOException, InterruptedException {
        if (!permits.tryAcquire(250, TimeUnit.MILLISECONDS)) {
            throw new java.util.concurrent.RejectedExecutionException(
                    "Partner concurrency limit reached");
        }

        try {
            return client.send(
                    request, HttpResponse.BodyHandlers.ofString()).body();
        } finally {
            permits.release();
        }
    }
}
```

A virtual thread can wait in `tryAcquire` without tying up a platform thread during the wait thanks to virtual-thread-friendly parking. The `finally` block ensures the permit is released whether the request succeeds or throws an exception.

The example uses a non-fair semaphore (`false` by default); if fairness is needed, initialize `new Semaphore(maxConcurrentCalls, true)`, though fairness can reduce throughput. Choose based on real requirements and measurement.

A semaphore limits concurrent calls within a single instance. If the service runs multiple replicas, total maximum concurrency is roughly `permitsPerInstance × instanceCount`. Cluster-wide shared quotas require a distributed rate limiter or coordinator at the appropriate layer; a local semaphore does not share state across instances.

## 8. Distinguishing Concurrency Limits from Rate Limits

A semaphore limits how many operations are in flight at the same instant. A rate limiter limits how many operations start within a time window. These two limits are not equivalent:

- A service may allow at most 20 concurrent requests but only 100 requests per second.
- Fast requests complete quickly; low concurrency can still generate a high request rate.
- Slow requests can drive concurrency high even at a low request rate.

If a dependency publishes both a per-second quota and a concurrency limit, enforce both. Do not substitute a semaphore for a rate limiter or vice versa.

## 9. Admission Control and Backpressure at Ingress

`newVirtualThreadPerTaskExecutor()` does not cap total submitted tasks. If traffic arrives faster than the system processes it, spawning a virtual thread for every request and letting them all block on a semaphore or connection pool increases in-flight tasks, memory usage, request timeouts, and latency.

Admission control decides whether to accept new work before the system exhausts resources. It can be implemented via:

- Limiting in-flight requests at the server or gateway.
- Bounded queues for work that must be queued.
- Semaphores at dependency boundaries or per job type.
- Rate limits per client, tenant, or API key.
- Early rejection with HTTP 429/503 or an appropriate business response under overload.

Backpressure slows down the intake layer when downstream processing reaches capacity. A system that sheds load in a controlled manner is far more stable than one that accepts unbounded work and lets every request time out.

## 10. The Virtual Thread-Per-Task Model in Production

Java 21 provides `Executors.newVirtualThreadPerTaskExecutor()` to run tasks on virtual threads. The executor manages task lifecycles; resource limits are placed separately on dependencies.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

static void serveBatch(Iterable<Request> requests) {
    try (ExecutorService executor =
            Executors.newVirtualThreadPerTaskExecutor()) {
        for (Request request : requests) {
            executor.submit(() -> handle(request));
        }
    }
}
```

This example demonstrates the thread-per-task model. In a real server, requests are typically dispatched by a framework; there is no need to create a new executor per request. Executors should be managed alongside the application or component lifecycle and closed on shutdown.

Do not pool virtual threads for reuse. If you need to cap tasks, apply admission control before submission or place a semaphore/bounded queue where the resource is consumed.

## 11. Sizing CPU-Bound Resources Separately

Virtual threads do not make CPU-bound computations run faster. If thousands of virtual threads simultaneously compress data, encrypt payloads, process images, or run heavy math, they still contend for a finite number of CPU cores.

You can offload CPU-bound work to a platform-thread executor with bounded concurrency. `Runtime.getRuntime().availableProcessors()` is a starting point to see how many processors the JVM detects; actual sizing must be benchmarked against CPU quota, GC, background tasks, and latency goals.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

int cpuParallelism = Runtime.getRuntime().availableProcessors();
ExecutorService cpuExecutor =
        Executors.newFixedThreadPool(cpuParallelism);

// Submit heavy CPU computation to cpuExecutor.
Future<Result> result = cpuExecutor.submit(() -> calculate(input));
```

In production code, tie the executor to the service lifecycle and shut it down on exit. Because a default fixed thread pool uses an unbounded queue, add admission control or a bounded queue when CPU task volume can grow uncontrollably.

## 12. Estimating Memory with Many Virtual Threads

Virtual threads are cheaper than platform threads, but they are not free. Each task may still retain:

- Virtual thread stack chunks and execution state.
- Request objects, context, trace/span data, security principals, and business payloads.
- Buffers for reading/writing requests or responses.
- Objects referenced while waiting on I/O.
- Futures, callbacks, and queueing structures.

Memory must be budgeted based on in-flight task count and the data each task retains, not solely on carrier thread count. A request holding several megabytes of buffers while waiting on an external service can consume far more heap than the virtual thread state itself.

`-Xmx` only bounds the Java heap. The process also needs native memory for metaspace, code cache, direct buffers, native libraries, sockets, and platform-thread stacks. Leave headroom for off-heap memory when setting container memory limits.

Do not rely on a fixed rule of thumb like "each virtual thread costs X KB" for sizing every application. Footprint depends on stack depth, object graphs, `ThreadLocal`, context propagation, and how long tasks retain data. Measure heap, allocation rate, and live set under real load.

## 13. Sockets, File Descriptors, and External Connections

Every open socket generally consumes a file descriptor and resources on both client and server. Virtual threads make it easier to issue many concurrent requests, but the operating system and dependencies still impose limits:

- Maximum file descriptors of the process/container.
- Outbound sockets and ephemeral ports.
- Connection limits of HTTP servers, database proxies, or load balancers.
- Network bandwidth, TLS handshake CPU, and per-connection buffers.
- Per-tenant connection limits and quotas on external services.

HTTP clients typically reuse connections depending on configuration and implementation. Do not create a new `HttpClient` per request if connection reuse is desired; manage the client as part of the application lifecycle and configure appropriate timeouts.

## 14. Monitoring Pools and Dependencies

Metrics should be collected across pools, dependencies, and the application:

| Metric | Meaning | Signal to investigate |
|---|---|---|
| Active connections | Number of connections currently borrowed | Continuously hitting max may indicate pool or DB bottleneck |
| Idle connections | Number of ready connections | Constantly zero alongside pending borrowers signals capacity shortage |
| Pending borrowers | Number of requests waiting for a connection | Sustained growth shows pool acquisition queueing |
| Acquisition latency | Time spent borrowing a connection | Rising p95/p99 increases overall request latency |
| Acquisition timeouts | Failures to obtain a connection within the timeout | May indicate overload or DB/network incident |
| Query/transaction duration | Time spent holding a connection | Long transactions reduce the operations a pool can serve |
| DB CPU, I/O, and lock waits | Database processing capacity | When the DB is saturated, enlarging the pool can make things worse |
| Downstream in-flight, latency, errors, 429s | External service health | Tune semaphores/rate limits and retry policies |

At the JVM level, monitor heap, allocation rate, GC, CPU, container throttling, sockets/file descriptors, and JFR. In Java 21, `ThreadMXBean` only reflects platform threads; do not use it to count all virtual threads or infer active request counts.

JFR helps investigate pinning and thread activity. On Java 21, blocking inside `synchronized` or native/foreign calls can pin a virtual thread to its carrier. JEP 491 changes monitor pinning starting in JDK 24; when upgrading runtimes, re-evaluate with JFR on the exact target JDK.

## 15. Timeouts, Retries, and Transactions

Pool sizing must go hand in hand with timeouts and deadlines. If a request waits for a connection longer than the business deadline allows, the request may expire before the query even begins.

- Set the connection acquisition timeout shorter than or aligned with the overall request deadline.
- Set query timeouts and transaction timeouts suited to the operation, if supported by the driver/database.
- Never keep a transaction open while calling HTTP services or waiting for user input.
- Retry only transient errors and safely retryable operations; use idempotency keys for writes where appropriate.
- Use exponential backoff with jitter; unbounded retries can amplify a database outage.
- When a dependency is overloaded, circuit breakers and admission control can stop new requests from piling onto the pool.

A timeout waiting for the pool differs from a query timeout. One request may time out before acquiring a connection; another may acquire one and stall inside the query. Track these two phases separately to pinpoint the root cause.

## 16. Sizing Workflow from Staging to Production

1. **Inventory dependencies:** databases, HTTP services, brokers, filesystems, and the limits/quotas of each system.
2. **Calculate cluster-wide budget:** subtract reserves and other clients from the database limit; divide by maximum replica count to get the per-instance budget.
3. **Measure workload:** gather request rates, dependency calls per request, connection hold times, latencies, and peak traffic.
4. **Estimate concurrency:** use Little's Law as a starting point; validate with load tests rather than treating the calculation as the final pool size.
5. **Configure limits and timeouts:** set pool maximum, acquisition timeout, semaphores, rate limits, and admission control.
6. **Ramp load gradually:** measure throughput, p95/p99, pending borrowers, DB CPU, lock waits, heap, CPU, and errors.
7. **Find the saturation point:** if the DB is already saturated, growing the pool usually only increases queueing and contention; examine queries, indexes, transactions, or load distribution.
8. **Verify scale-out:** confirm that total pool maximums at maximum replica count remain within budget.
9. **Test failure modes:** simulate slow databases, dropped connections, downstream 429/5xx responses, and request timeouts; verify graceful load shedding.
10. **Monitor production:** alert on pool waits, timeouts, error rates, DB saturation, heap pressure, and container throttling.

## 17. Configurations Prone to Outages

- **Pool too large:** the database manages too many sessions, increasing memory usage, lock contention, and context switching.
- **Pool too small:** pending borrowers climb and requests wait for connections while the database still has spare capacity.
- **Sizing pool for a single replica:** autoscaling pushes total connections past the database limit.
- **No acquisition timeout:** virtual threads wait indefinitely, retaining contexts and causing cascading latency.
- **Spawning unlimited virtual threads for unbounded traffic:** waiting tasks and memory climb even though connections are capped by semaphores/pools.
- **Holding connections during external service calls:** connections sit idle while waiting on unrelated downstream services.
- **Using a local semaphore for a cluster-wide quota:** each replica has its own permits, so aggregate requests still exceed the global quota.
- **Running unbounded CPU-bound work on virtual threads:** CPU saturates and queues build without improving throughput.
- **Excessive retries when the pool is exhausted:** adds extra load onto an already overloaded dependency.

## 18. Configuration and Verification on Java 21

Java 21 provides virtual threads as a final feature. You can create a per-task executor as follows:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

try (ExecutorService executor =
        Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> handleRequest());
}
```

`--enable-preview` is not required. This executor does not cap task counts automatically; configure pools, semaphores, and admission control at resource boundaries according to your measured budget.

The JVM provides advanced properties to tune the virtual thread scheduler, such as `jdk.virtualThreadScheduler.parallelism` and `jdk.virtualThreadScheduler.maxPoolSize`. Consider them only when evidence shows the scheduler is the bottleneck and you understand the impact on carrier platform threads. They do not replace connection pools, semaphores, rate limiters, or CPU task limits.

When deploying on a JDK other than Java 21, review the corresponding runtime documentation and pinning behavior. Do not copy scheduler flags or pinning assumptions verbatim from Java 21 to every newer JDK.

## 19. Production Checklist

- [ ] Total maximum connection pool size is calculated from maximum replica count and database budget.
- [ ] Every datasource/pool has explicit limits and an acquisition timeout.
- [ ] Connections are held only for the necessary database access window.
- [ ] Dependencies have concurrency and rate limits matching their quotas.
- [ ] Admission control/backpressure is in place for incoming requests or tasks.
- [ ] CPU-bound work runs with bounded parallelism and controlled queues.
- [ ] Heap, direct memory, sockets, file descriptors, and container memory have headroom.
- [ ] Metrics exist for active/idle/pending connections, acquisition latency, timeouts, and query duration.
- [ ] Metrics exist for in-flight requests, latency percentiles, retries, cancellations, and rejections.
- [ ] Load tests confirm throughput, latency, and error rates at both normal and peak loads.
- [ ] Tested against slow databases/dependencies and at maximum replica scale-out.
- [ ] JFR and GC logging can be enabled to investigate pinning, CPU, allocations, and GC when needed.

## 20. References

- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444)
- [Java SE 21 API — Executors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html)
- [Java SE 21 API — Semaphore](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Semaphore.html)
- [Java SE 21 API — ExecutorService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Java SE 21 API — DataSource](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/javax/sql/DataSource.html)
- [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491)
- [HikariCP — Pool Sizing](https://github.com/brettwooldridge/HikariCP/wiki/About-Pool-Sizing)
