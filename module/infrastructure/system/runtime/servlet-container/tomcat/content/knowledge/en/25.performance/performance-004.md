# Tuning Thread Count by Workload Characteristics

In Apache Tomcat, **the worker thread count is not a "bigger means faster" knob**. An application processing lightweight JSON and short database queries behaves completely differently from one compressing images, generating reports, or waiting on many external HTTP services. With the same `maxThreads=200` setting, a CPU-heavy workload can waste resources through thread contention for CPU, while a blocking I/O workload can leave many threads waiting and push p99 upward before CPU ever hits 100%.

To tune a thread pool properly, identify **CPU-bound, I/O-bound, and mixed workloads**, distinguish HTTP connections from worker threads, identify downstream pools such as JDBC and outbound HTTP, measure throughput/latency/saturation, and make verified changes in staging. With Servlet async or virtual threads, the thread-cost model changes, yet **CPU, database, connection, and downstream limits still remain**.

Lesson goals: understand Tomcat's components accurately, have estimation formulas for forming hypotheses, have safe configuration examples, and know when **not** to raise `maxThreads`.

## 1. What Does a Worker Thread Do?

In a typical synchronous Servlet request:

1. A client connects to the HTTP/HTTPS Connector, possibly through a reverse proxy.
2. The Connector reads/parses the HTTP request and dispatches the task to a worker.
3. The worker executes Filter → Servlet/Controller → Service/DAO.
4. The application performs CPU computation, calls JDBC or downstream HTTP, or waits on locks.
5. The worker writes the response and returns to the pool to handle another request.

~~~mermaid
flowchart TD
    A[Client / Load balancer] --> B[Tomcat Connector]
    B --> C[Worker thread / Executor]
    C --> D[Filter / Servlet / Service]
    D --> E{Task characteristics}
    E --> F[CPU: parse / encode / transform]
    E --> G[I/O: JDBC / HTTP / file]
    E --> H[Wait on lock / queue / resource]
    F --> I[HTTP response]
    G --> I
    H --> I
    I --> J[Worker ready for next request]
~~~

In a synchronous request, when code invokes blocking I/O such as `DataSource.getConnection()` or `HttpClient.send()`, **the worker is normally occupied while waiting**. With async APIs, work can be handed off to another executor; the HTTP thread is freed, yet the actual task still consumes resources.

A busy thread is not necessarily using CPU. A thread in `WAITING` state is not necessarily broken. Inspect **stacks, wait times, queues, CPU, and throughput**.

## 2. Distinguishing CPU-Bound, I/O-Bound, and Mixed Workloads

| Characteristic | CPU-bound | Blocking I/O-bound | Mixed workload |
|---|---|---|---|
| Time spent mostly on | CPU computation | Network/disk/database waits | Alternating computation and waits |
| Examples | Image compression, payload encryption, complex rendering | JDBC, HTTP APIs, remote files | Checkout: validation + SQL + payment |
| When increasing threads | Prone to CPU contention/context switching | Can raise concurrency until I/O saturates | Must measure each stage separately |
| Indicators | High CPU, profiler hot methods | Many stacks waiting on pools/I/O, low CPU | Per-stage latency varies |
| Next bottleneck | CPU cores, GC, algorithms | DB pool, network, downstream | Weakest resource in the pipeline |

**Classify by measured time breakdown, not by API name.** A database-reading endpoint can be CPU-heavy from deserializing huge payloads; a report-generating endpoint can spend most of its time waiting on object storage.

Measure distributions by endpoint and realistic load. Never classify an entire architecture from one request run on a developer laptop.

## 3. Concurrency Is Different from Throughput

- **Concurrency:** number of work units simultaneously present in the system.
- **Throughput:** number of requests completed per second.
- **Latency:** time from request arrival until completion.
- **Saturation:** a resource hits its limit, causing waiting/queueing/rejection.

By Little's Law, in a relatively stable state:

\[
L \approx \lambda W
\]

Where `L` is the average number of work items in the system, `lambda` is throughput, and `W` is the average time each item spends in the system.

Example: 100 requests/second with an average response time of 0.20 seconds:

~~~text
Average concurrency ~= 100 req/s x 0.20 s
                    ~= 20 concurrent requests
~~~

This is an **average estimate**, not a direct formula for `maxThreads=20`. It does not reflect bursts, queues, p99, async tasks, HTTP/2 streams, or headroom.

If latency rises to 1 second while throughput stays at 100 req/s, average concurrency can climb toward 100. Adding threads at that point may only let more requests **wait on the same bottleneck** without making tasks faster.

## 4. Limits on the HTTP Connector

Example NIO Connector:

~~~xml
<Connector
    address="127.0.0.1"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="160"
    minSpareThreads="16"
    maxConnections="8192"
    acceptCount="100"
    connectionTimeout="20000" />
~~~

These values only illustrate structure, not production sizing. `address=127.0.0.1` suits a reverse proxy on the same host; when the proxy is on another host, use a private interface and proper firewall rules.

| Parameter | Primary limit | Not synonymous with |
|---|---|---|
| `maxThreads` | Worker threads for the Connector when not using a shared Executor | Client socket count or JDBC connection count |
| `minSpareThreads` | Minimum spare threads per implementation | Forced active requests |
| `maxConnections` | Concurrent connections at the Connector per implementation | Currently executing requests |
| `acceptCount` | Socket-related backlog under high load | Servlet queue or database queue |
| `connectionTimeout` | Connection read/wait timeout per protocol | Controller or SQL deadline |

With Tomcat NIO, an idle keep-alive socket does not hold a dedicated worker thread while waiting for the next request. HTTP/2 multiplexes multiple streams over one TCP connection. Therefore **do not set `maxThreads=maxConnections`**.

## 5. `maxThreads` Is Not Total JVM Thread Count

The JVM runs other thread groups as well:

- Tomcat acceptor, poller, and I/O processing.
- Other Connectors with their own pools.
- Shared Executor if configured.
- Schedulers, timers, WebSocket background tasks.
- JDBC pool housekeepers, HTTP client executors.
- Garbage collector, JIT compiler, and JVM service threads.
- Application `ExecutorService`, async Servlets, and logging/metrics/tracing.

With `maxThreads=200`, the JVM can easily have **more than 200 threads**. To reduce memory or context switching, inventory threads by name, stack, and executor owner instead of only editing the Connector.

Do not read `Thread.activeCount()` from an arbitrary ThreadGroup and call it the exact Tomcat worker count.

## 6. Shared Executor and Blast Radius

A `Service` can have multiple Connectors sharing an Executor:

~~~xml
<Service name="Catalina">
    <Executor
        name="sharedHttpPool"
        namePrefix="tomcat-http-"
        maxThreads="200"
        minSpareThreads="20" />

    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="sharedHttpPool" />

    <Connector
        port="8081"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="sharedHttpPool" />

    <!-- Engine and other components -->
</Service>
~~~

This is a `server.xml` snippet, not a complete configuration file. When a Connector references `executor`, Connector-local worker attributes such as `maxThreads` may no longer determine the effective limit: the Executor manages the worker pool.

**Benefit:** sharing worker capacity across multiple Connectors and bounding total resources.

**Risk:** a blocking workload consuming the shared Executor can starve another Connector/application of workers. Inspect the `executor` reference and metrics of the right Executor before tuning.

## 7. CPU-Bound: Adding Threads Can Backfire

Suppose every request compresses images or encrypts data with almost no I/O wait. If an instance is allotted 4 usable CPU cores via container quota, spawning 200 runnable platform threads does not turn the CPU into 200 cores.

When runnable threads exceed CPU capacity:

- The OS scheduler context-switches more frequently.
- Cache locality can degrade.
- p95/p99 rises while throughput fails to climb.
- Allocation and GC pressure can increase.
- Short endpoints compete for CPU against long tasks.
- Backlogs grow as clients retry.

For CPU-bound workloads, the number of **simultaneously running CPU-heavy jobs** generally needs to stay near what the CPU can serve. Even so, **do not rigidly apply `maxThreads = CPU cores`**: Tomcat workers also handle I/O and lighter requests.

Bounding CPU-heavy jobs through a dedicated bounded executor/bulkhead or queue can help more than altering the entire Connector thread pool.

## 8. Heuristic by Wait-to-Compute Ratio

A reference formula for blocking workloads:

\[
N_{\text{threads}} \approx N_{\text{CPU}} \left(1 + \frac{W}{C}\right)
\]

- `N_CPU`: actually available CPU cores.
- `W`: time a task spends waiting on I/O or resources.
- `C`: time a task spends consuming CPU.
- `N_threads`: initial estimate intended to keep CPU busy if tasks are sufficiently independent.

Example: 4 vCPUs, each request uses 20 ms CPU and 80 ms waiting:

~~~text
CPU cores          = 4
Wait time W        = 80 ms
Compute time C     = 20 ms
Wait / Compute     = 4
Initial heuristic  = 4 x (1 + 4) = 20 threads
~~~

**This formula is not a "standard production setting".** It assumes homogeneous workloads, independent waits, and remaining downstream capacity. It ignores p99, GC, CPU throttling, DB pools, request bursts, locks, and queues.

Treat the result as a **hypothesis to measure in staging**, never configure it mechanically. For instance, if the database has only 8 connections and every request holds a connection long, 200 workers only create more waiters.

## 9. CPU-Bound: How to Optimize Before Adding Workers

1. Confirm CPU saturation using process CPU, container CPU throttling, and host metrics.
2. Use JFR/profiler to locate CPU-hungry code: parsers, crypto, compression, JSON mapping, loops.
3. Measure throughput, p50/p95/p99, and error rate across concurrency levels.
4. Distinguish **busy** workers from **runnable** threads and CPU time.
5. Improve algorithms, caching, batching, or serialization before changing concurrency.
6. Isolate CPU-intensive tasks into a dedicated bounded pool if needed.
7. Test several `maxThreads` values in staging under a fixed CPU budget.
8. Pick the setting that meets SLOs with headroom rather than raw peak RPS.
9. Canary and re-verify under real traffic.

If a request consumes 4 seconds of CPU time, adding workers cannot make a 4-core machine process unlimited identical requests concurrently.

## 10. I/O-Bound: Workers Held While Waiting

Example blocking JDBC code:

~~~java
public String loadStatus(String id) throws SQLException {
    try (Connection connection = dataSource.getConnection();
         PreparedStatement query = connection.prepareStatement(
             "SELECT status FROM orders WHERE id = ?")) {

        query.setString(1, id);
        try (ResultSet rs = query.executeQuery()) {
            return rs.next() ? rs.getString(1) : null;
        }
    }
}
~~~

This example illustrates returning the JDBC connection; it omits auth, error mapping, and business transactions.

During blocking `getConnection()` or `executeQuery()`, the request worker can remain occupied. As load increases:

- Some requests hold connections and execute SQL.
- Other requests wait for connections.
- Many workers stay occupied despite using no CPU.
- Latency and timeouts climb before CPU reaches 100%.

Raising `maxThreads` can allow more requests to **start**, yet the database pool and SQL latency still govern throughput. Measure borrow wait, connection hold time, locks, and query duration.

## 11. The JDBC Pool Is a Separate Limit

Example Tomcat JNDI DataSource with DBCP2:

~~~xml
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/orders"
        username="orders_app"
        password="EXAMPLE_ONLY_USE_SECRET_MANAGER"
        maxTotal="30"
        maxWaitMillis="3000"
        maxIdle="10"
        minIdle="5" />
</Context>
~~~

Learning snippet, not a complete production config. Never commit real passwords to source control; supply a proper secret source and JDBC driver classpath. `javax.sql.DataSource` remains the JDBC namespace even though Tomcat 10.1 uses `jakarta.servlet`.

| Pool | Connection limit | Borrow wait |
|---|---|---|
| Tomcat DBCP2 | `maxTotal` | `maxWaitMillis` |
| Tomcat JDBC Pool | `maxActive` | `maxWait` |
| HikariCP | `maximumPoolSize` | `connectionTimeout` |

Never copy parameters from one pool to another. If a Spring Boot app creates its own HikariCP pool, a JNDI pool declared in Tomcat may not be the resource actually used.

### 200 Workers and 30 DB Connections

~~~text
Tomcat worker threads         200 max
JDBC pool                      30 max
Concurrent requests need DB   150
Connections in-use             30
Many remaining workers        WAITING for DB pool
CPU                           may remain low
Tail latency                  grows
~~~

Adding workers does not speed up SQL. Increasing the JDBC pool must consider **cluster-wide** DB CPU/locks/connection budgets and rolling surges.

## 12. Cluster-Wide DB Connection Budget

Given 4 Tomcat nodes, each with a maximum pool of 40 connections:

~~~text
Steady state:
  4 Tomcat nodes x 40 = 160 maximum DB connections

Rolling canary adds one node:
  5 Tomcat nodes x 40 = 200 maximum DB connections
~~~

If the DB allocates only 180 connections to the web tier, a rolling canary can exceed the budget even though steady state looks fine.

Account for:

- Maximum node count during autoscaling/rolling surges.
- Number of DataSources per application.
- Background jobs and other applications sharing the database.
- DB max sessions and CPU/I/O/lock capacity.
- Timeouts, retries, connection leaks, and long transactions.
- Headroom for maintenance/monitoring/migrations.

One request does not always hold one connection. Some requests use no DB, while others touch multiple pools; measure actual connection concurrency rather than relying solely on worker counts.

## 13. Downstream HTTP Calls and Blocking Latency

A mixed request:

~~~text
Validate request                       5 ms CPU
Call payment HTTP API                400 ms blocking
Write database                        20 ms
Prepare response                       5 ms CPU
~~~

If code uses a blocking HTTP client, the worker stays tied up throughout the wait. When the payment API slows down:

- Busy threads rise.
- The outbound HTTP connection pool can exhaust.
- New requests block before reaching the controller.
- Client retries multiply incoming traffic.
- p99 climbs while Tomcat CPU remains idle.

Before raising threads:

1. Set connect/read/request deadlines on outbound HTTP.
2. Bound maximum connections per upstream.
3. Apply circuit breakers/bulkheads where appropriate.
4. Bound retries with backoff/jitter and idempotency.
5. Avoid holding a JDBC connection across network calls whenever possible.
6. Consider async when freeing HTTP workers during waits is needed.

Raising `maxThreads` does not fix upstream rate limits or API outages.

## 14. Mixed Workloads and Bulkheads

A single application might serve:

- `GET /products`: from cache, 2 ms CPU.
- `POST /orders`: SQL and payment API, 100–800 ms.
- `POST /reports/export`: report generation, 10–30 seconds.
- `GET /health/live`: very brief response.

If long-running exports run synchronously without bounds, they can consume every HTTP worker and cause even health checks to time out.

Solutions:

- Offload exports to a **background job** with a bounded queue and return a job ID.
- Use a dedicated bounded executor for CPU-heavy tasks.
- Cap concurrency per endpoint/user/tenant.
- Apply timeouts and rate limits per workload class.
- Split service/worker tiers if strong isolation is required.
- Monitor queue length, job age, and failure rate.
- Check whether a shared Executor serves disparate workloads.

**Bulkhead** means preventing one task group from exhausting all resources of another. Increasing thread counts alone never creates a bulkhead.

## 15. When Queueing and Overload Begin

When requests arrive faster than they complete, queues grow:

- Throughput may stall while latency spikes.
- Clients time out and retry, creating a load feedback loop.
- More in-flight requests consume heap and thread stacks.
- When dependencies recover, the backlog creates a burst.
- Monitoring shows many busy workers without revealing what they wait on.

Distinguish between:

| Queue / waiting point | Example | Metrics |
|---|---|---|
| OS socket backlog | Connections waiting to be accepted | OS backlog, Connector |
| Worker availability | Requests waiting for a thread | Executor active/busy/queue |
| JDBC pool | `getConnection()` waiting | Pool active/idle/borrow wait |
| HTTP client pool | Waiting for outbound connection | HTTP client pool/timeouts |
| Application job queue | Unprocessed exports | Queue age/depth |
| Database locks | Transactions waiting on locks | DB wait events/slow queries |

`acceptCount` is not a general backlog for application logic; `maxConnections` is not concurrent SQL execution count.

## 16. Timeouts Differ by Layer

| Timeout | Where applied | Not equivalent to |
|---|---|---|
| Connector `connectionTimeout` | Reading/waiting for HTTP data per protocol | Controller execution deadline |
| Proxy upstream timeout | Proxy waiting for backend response | JDBC wait timeout |
| JDBC pool `maxWaitMillis` | Waiting to borrow a connection | SQL execution timeout |
| JDBC statement timeout | Driver/query | Overall request deadline |
| Outbound HTTP timeout | Connecting/reading external API | Worker queue time |
| Application deadline | Business operation per policy | Any single component timeout |
| Client timeout | Client gives up | Guarantee that backend cancelled work |

Mismatched example:

~~~text
Browser timeout          2 seconds
Proxy upstream timeout   5 seconds
JDBC maxWait            10 seconds
DB statement timeout    60 seconds
~~~

The client can give up while the worker has not even borrowed a connection. The server keeps processing, worsening saturation.

Allocate deadlines from user-facing targets and apply cancellation/retries/idempotency appropriately. Do not raise timeouts indefinitely just to suppress HTTP 504s.

## 17. Servlet Async Frees Workers, Not I/O Limits

Servlets support async processing, allowing a request to leave the initial HTTP worker while remaining work executes on another thread or async mechanism.

Illustrative example using `AsyncContext.start()` for container task scheduling:

~~~java
@WebServlet(value = "/async/demo", asyncSupported = true)
public class AsyncDemoServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) {
        AsyncContext context = request.startAsync();
        context.setTimeout(3000);

        context.start(() -> {
            try {
                response.setContentType(
                    "text/plain;charset=UTF-8");
                response.getWriter().write("DONE");
            } catch (IOException e) {
                getServletContext().log(
                    "Async response failed", e);
            } finally {
                context.complete();
            }
        });
    }
}
~~~

This snippet illustrates lifecycle only; production requires imports, timeout/error listeners, guarding races between timeout and `complete()`, cancellation, and proper resource management. Never spawn an unbounded thread pool per request.

When an async task calls blocking JDBC, **an executor thread handling that task still waits on the database**, even though the original HTTP Connector worker was freed. Monitor the task executor, DB pool, and outstanding async requests, not just `currentThreadsBusy`.

For tasks taking minutes or hours, a dedicated queue/job worker is usually more reliable than keeping an HTTP async response open.

## 18. Virtual Threads: Cheaper Waiting, Not Higher Database Capacity

Compatible Tomcat/JDK versions can use a virtual thread executor such as `org.apache.catalina.core.StandardVirtualThreadExecutor` with Java 21+ per specific Tomcat version support.

Conceptual example:

~~~xml
<Service name="Catalina">
    <Executor
        name="virtualExecutor"
        className="org.apache.catalina.core.StandardVirtualThreadExecutor" />

    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="virtualExecutor" />

    <!-- Engine -->
</Service>
~~~

This is a fragment; verify documentation for your exact Tomcat version, JDK, and implementation before deploying.

Virtual threads reduce the cost of tying a platform thread to compatible blocking I/O operations, but:

- CPU-bound work remains bounded by CPU cores.
- JDBC pools, SQL query capacity, and lock contention remain finite.
- Outbound HTTP connection pools and rate limits do not expand automatically.
- Thousands of virtual threads can wait on the same resource simultaneously, increasing memory/queueing/timeouts.
- Thread-locals, transaction scopes, logging contexts, and legacy libraries must be audited.
- Some blocking/native/synchronized operations can affect carrier threads depending on JDK/version.
- Admission control and downstream quotas must still be engineered.

Do not switch to virtual threads simply because CPU is low and HTTP is slow: first determine whether the bottleneck is scheduling, the database pool, or an upstream service.

## 19. Keep-Alive, HTTP/2, and WebSocket Differ from Worker Count

HTTP/1.1 keep-alive keeps connections open between requests, yet with NIO an idle socket does not hold a worker thread for its entire idle period.

HTTP/2 can multiplex multiple streams concurrently over one TCP/TLS connection. Therefore:

- `maxConnections` is not maximum concurrent requests.
- An idle connection does not mean a busy worker.
- Active streams and HTTP request processing must be measured separately.
- HTTP/2 stream limits have version-specific configuration/semantics.
- Heavy CPU or blocking JDBC can still saturate workers even at low TCP connection counts.

WebSockets after HTTP Upgrade can stay open long-term without continuously holding a worker thread; message handling and reads/writes still consume runtime resources. Do not size workers by counting open sockets.

## 20. Container CPU Quotas, Memory, and GC

A Kubernetes Pod on a 32-core host may have a quota of only 2 vCPUs. Sizing by host cores instead of **actual allotted capacity** sets concurrency far too high.

Monitor:

- Process CPU and container CPU throttling.
- GC pause durations, allocation rates, and heap usage.
- Thread counts, stack/native memory, and OS limits.
- CPU run queue in the context of the CPU quota.
- RSS, OOMKilled events, file descriptors.
- Requests waiting on CPU vs. waiting on JDBC or downstreams.

Adding platform threads generally increases stack and scheduling overhead; however, do not assume every thread immediately consumes its full configured stack size in resident memory. Actual usage depends on JVM/OS commit behavior.

If CPU throttling is high, adding workers can worsen p99. Fixes include optimizing CPU per request, increasing approved CPU budget, or scaling out rather than adjusting `maxThreads` further.

## 21. Cluster-Wide Load and Shared Resource Budgets

~~~text
                   Load balancer
                   /      |      \
               Tomcat A Tomcat B Tomcat C
                4 vCPU   4 vCPU   4 vCPU
                JDBC 25  JDBC 25  JDBC 25
                      \   |   /
                       Database
~~~

Each Tomcat instance has its own worker/DB pool limits, yet the database and downstream APIs are shared resources. Scaling nodes or workers can:

- Raise total request concurrency.
- Raise total maximum JDBC connections.
- Hit external API rate limits or overload them.
- Raise aggregate CPU with zero throughput gain if the database is the bottleneck.
- Suddenly saturate remaining nodes when one node is removed.

Capacity planning must cover steady state, autoscaling max, canary/rolling surges, and background workers. A per-node sizing that looks healthy does not mean the whole cluster can safely send thousands of requests to the database.

## 22. Baseline Before Changing Any Parameter

| Group | Metrics | Meaning |
|---|---|---|
| Business | Request throughput, success/error rate | Useful throughput |
| Latency | p50/p95/p99, timeout rate | Tail latency and SLOs |
| Tomcat | Busy/current threads, queues, requests | Worker saturation |
| JVM | CPU, GC, heap, thread count | CPU/GC bottleneck |
| JDBC | Active/idle, borrow wait, pool timeouts | Database pool starvation |
| DB | Query latency, locks, CPU/I/O | Downstream capacity |
| Proxy | 502/503/504, retries, upstream latency | Errors invisible inside Tomcat |
| Deployment | Node count, version, CPU limit | Apples-to-apples comparison |

Take baselines **before and after** changes under identical workload and resources. Never alter thread count, JDBC pool, SQL, and proxy timeouts simultaneously and lose sight of what caused the outcome.

Measure per instance and per endpoint; fast health checks can mask a CPU-heavy export or a checkout endpoint stuck on the DB.

## 23. JMX and Metrics for the Right Executor

Tomcat provides MBeans for ThreadPool/Executor, Connector, RequestProcessor, and other components. ObjectName/attribute names vary across Tomcat versions, protocols, and Executor configurations.

Useful metrics:

- Current threads busy, thread count, and effective max capacity.
- Queue depth/saturation if exposed by the Executor.
- Request count, processing time, error count.
- Number of active HTTP/2 streams or connection count as supported.
- In-flight async requests not yet completed.
- JDBC pool active/idle/waiters and outbound HTTP pools.
- JVM CPU, GC, heap, and thread states.

When a Connector uses a shared Executor, measure at the **effective Executor** instead of reading `maxThreads` on the Connector and assuming it applies.

Remote JMX is a sensitive administrative surface. Never expose it to the Internet just for dashboards; use trusted channels, least-privilege permissions, or secured exporters.

## 24. Thread Dumps, JFR, and Reading Evidence

In an authorized environment, a JVM diagnostic command:

~~~bash
jcmd <JAVA_PID> Thread.print
~~~

Replace `<JAVA_PID>` with the real PID and protect thread dumps because stacks can expose internal details. `jcmd` requires JDK tools and appropriate process permissions.

| Signal | Hypothesis | Verification |
|---|---|---|
| Many workers `RUNNABLE` in parsing/compression | CPU-bound | CPU profiler/JFR |
| Many workers `WAITING` at `getConnection()` | JDBC pool starvation | Pool active/waiters/DB queries |
| Many workers waiting on socket reads | External API latency | Upstream metrics and timeouts |
| Threads `BLOCKED` on the same monitor | Lock contention | Lock owner/critical section |
| Rising CPU throttling/GC pauses | Runtime lacks capacity | CPU quota, GC logs |
| Many threads yet low CPU | Blocking/queue/resource wait | Stack sampling, executor metrics |

A single thread dump is a point-in-time snapshot. Take several samples reasonably spaced and correlate with pool metrics and HTTP latency. `WAITING` can be normal; never diagnose from one stack alone.

Java Flight Recorder (JFR) helps identify CPU hotspots, allocations, blocking, and scheduling events as supported by the JDK. Avoid leaving high-detail recordings running continuously in production without assessing overhead and file security.

## 25. Repeatable Benchmarking Process

1. Confirm Tomcat/JDK versions, Connector protocol, and shared Executor.
2. Select a realistic workload: ratio of CPU-bound, I/O-bound, request sizes, and cache behavior.
3. Define SLOs: target throughput, p95/p99, error budget.
4. Warm up JVM, JIT, and connection pools before the main run.
5. Keep node count, DB capacity, proxies, and release version fixed.
6. Measure baseline across concurrency levels up to saturation onset.
7. Change only **one parameter** per round, e.g., `maxThreads`.
8. Run long enough to capture steady GC and pool behavior.
9. Compare RPS, p95/p99, errors, CPU, and pool waits.
10. Pick the config meeting targets with headroom, then run burst and soak tests.
11. Canary/rolling rollout, monitor real traffic, keep rollback ready.
12. Record measurements so future upgrades do not have to guess again.

If the DB faces load from other systems or the workload generator fluctuates, document measurement limits rather than picking a non-reproducible "optimal value".

## 26. Staging Load Test Example with k6

Example for an **authorized test environment**, synthetic data, and a read-only endpoint. Run only when the tool is installed and infrastructure owners approve.

~~~javascript
import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
    stages: [
        { duration: "1m", target: 10 },
        { duration: "2m", target: 30 },
        { duration: "2m", target: 60 },
        { duration: "1m", target: 0 }
    ],
    thresholds: {
        http_req_failed: ["rate<0.01"],
        http_req_duration: ["p(95)<1000"]
    }
};

export default function () {
    const res = http.get(
        __ENV.TARGET_URL ||
        "https://staging.example.test/shop/products"
    );
    check(res, { "response status 200": r => r.status === 200 });
    sleep(0.2);
}
~~~

The 1,000 ms p95 threshold and 1% failure rate are examples only, not universal service SLOs.

This is a **closed-loop VU test**: request rate depends on latency and VU count. When responses slow down, VUs emit fewer requests, masking overload. To test arrival rates/bursts, use an **open-loop arrival rate** generator with safe guardrails.

Never pick a winner by RPS alone: compare p95/p99, error rate, CPU, busy threads, and DB borrow wait.

## 27. CPU-Bound Case Study: Heavy Report Generation

**Context:** An image/document generation API runs on 4 vCPUs without hitting the DB in its core processing path. Increasing concurrency barely increases throughput.

~~~text
CPU utilization           ~ 95-100%
Throughput                nearly flat
p95 latency               climbs sharply
Runnable threads          many
JDBC pool                 nearly idle
~~~

This evidence points to **CPU saturation**. Raising `maxThreads` only forces more tasks to compete for the same cores.

Remediation:

1. Profile CPU to find expensive algorithmic sections.
2. Reduce payload/output complexity per business requirements.
3. Use a bounded executor/job queue for long tasks.
4. Cap CPU-heavy jobs according to CPU budget.
5. Scale out if work is partitionable and budget allows.
6. Re-measure throughput/p95/p99 and impact on lightweight requests.

Even when heavy reports are a small fraction of traffic, monitoring their impact on ordinary endpoints sharing the worker pool is vital.

## 28. I/O-Bound Case Study: DB and Payment

**Context:** An order-creation API uses a 25-connection JDBC pool, while the payment API typically takes 300–600 ms.

~~~text
Tomcat maxThreads        200
Busy workers             180
Process CPU               25%
JDBC active               25/25
JDBC borrow wait         high
Payment API p95          650 ms
HTTP p99                 rising
~~~

Do not conclude that 75% spare CPU justifies raising `maxThreads` to 500. Break it down:

- How long do requests wait for a JDBC connection?
- Are connections held while calling the payment API?
- How long is SQL taking, and are there lock waits?
- Is the HTTP client pool exhausted?
- Are retries amplifying load?

Improvements include shortening transactions, releasing connections before outbound calls, using outbox/workflows where business rules permit, setting deadlines/bulkheads, and bounding concurrency.

Only add workers when **thread availability is proven to be the real bottleneck and downstreams can absorb additional load**.

## 29. Offloading Long Workloads from the Request Path

Suppose an application serves:

~~~text
GET  /api/products     < 100 ms normally
POST /api/orders       100-500 ms, JDBC + HTTP
POST /api/export       10-30 s, CPU + file I/O
~~~

A better design than holding HTTP requests open for long durations:

1. Enqueue export jobs into a durable, bounded queue.
2. Process with dedicated job workers, storing job status in durable storage.
3. Return `202 Accepted` with a job ID for polling.
4. Enforce per-user/tenant quotas and authorize result downloads.
5. Apply dedicated timeouts and concurrency budgets for orders.
6. Keep Tomcat request threads focused on intake and responses.
7. Monitor queue age and job completion/error SLIs.
8. If using WebSockets for progress updates, secure auth and message flows separately.

For small apps, Async Servlets may suffice. For long-running tasks requiring retries/recovery, job queues isolate load far more reliably than raising thread counts.

## 30. Production Rollout and Rollback

After staging benchmarks:

1. Document change ticket, old/new config, hypothesis, and SLOs.
2. Verify whether you are editing the Connector or shared Executor; do not edit the wrong element.
3. Check CPU/memory/DB resources and related limits.
4. Run configtest to catch syntax/configuration errors:

~~~bash
"$CATALINA_HOME/bin/catalina.sh" configtest
~~~

5. Canary one node/small subset, verifying LB routing and session policy.
6. Monitor busy threads, error rate, p95/p99, CPU, GC, JDBC waits, and proxy timeouts.
7. Roll back if throughput fails to rise, tail latency degrades, DB saturates, or new errors spike.
8. Expand rollout only after a meaningful observation window.
9. Record measurements and the exact workload conditions under which the config proved valid.

Configtest does not prove optimal sizing. Never change `maxThreads`, JDBC `maxTotal`, DB limits, and proxy timeouts simultaneously when trying to isolate root cause.

## 31. Symptom-Based Troubleshooting

| Symptom | Possible cause | What to inspect |
|---|---|---|
| Raised `maxThreads` yet RPS unchanged | CPU/DB/upstream already saturated | CPU, JDBC wait, API latency |
| Busy threads 100%, low CPU | Blocking I/O or pool wait | Thread dump, DB/HTTP pools |
| High CPU, few busy threads | CPU-heavy work or quota throttling | CPU profiler, container quota |
| Thread count exceeds `maxThreads` | Multiple pools/JVM threads | Thread names and ownership |
| Editing Connector `maxThreads` has no effect | Connector uses shared Executor | `executor` reference, JMX |
| Many client connections, few busy workers | Keep-alive/NIO/HTTP2 | Connections vs. streams |
| Raising JDBC pool slows DB down | Lock/CPU/I/O contention | DB waits/query plans |
| p99 degrades as concurrency rises | Queueing and contention | Latency histograms, queue depth |
| Many 504s at proxy | Backend waiting too long on DB/APIs | Timeouts, retries, tracing |
| 503s rise while accepted latency looks good | Overly tight admission control or low capacity | Reject rate and SLOs |
| Virtual threads still slow | DB pool/CPU/downstream limits | Resource saturation |
| Exports cause liveness timeouts | CPU-heavy jobs/shared workers | Bulkheads, job queues |
| One node slower than peers | Config drift, quotas, warm-up, bad build | Per-node comparison |
| Rolling deploy causes DB exhaustion | Surge raises total JDBC connections | Global DB budget |

A single metric like `currentThreadsBusy=160` is not enough to decide a fix; you must know **what work workers are executing or what resource they wait on**.

## 32. Workload-Based Tuning Checklist

- [ ] Classified CPU-bound/I/O-bound/mixed based on profiling and request traces.
- [ ] Verified Connector protocol and whether a shared Executor is in use.
- [ ] Clear on differences among `maxThreads`, `maxConnections`, `acceptCount`, keep-alive, and HTTP/2 streams.
- [ ] Measured RPS, p50/p95/p99, error rate, CPU, GC, and busy threads before changes.
- [ ] CPU cores calculated from actual instance/container quota/capacity.
- [ ] Did not treat `maxThreads = CPU cores` or `maxThreads = JDBC maxTotal` as absolute rules.
- [ ] Have data comparing I/O wait time against CPU time.
- [ ] Measured JDBC borrow wait/hold time, HTTP client pools, and DB lock waits.
- [ ] Bounded CPU-heavy/long-running tasks via dedicated executors or job queues where needed.
- [ ] Configured sensible timeouts, retries, rate limits, and overload protection.
- [ ] Avoided holding JDBC connections while waiting on external APIs whenever possible.
- [ ] Evaluated async/virtual threads against implementation and downstreams rather than treating them as infinite resources.
- [ ] Calculated cluster-wide JDBC/CPU/upstream quotas including rolling surges.
- [ ] Dashboards include per-node, Executor, Connector, JDBC, database, and real-traffic metrics.
- [ ] Benchmarks include warm-up, repeatable workloads, single-variable changes, and p95/p99 tracking.
- [ ] Staging tested bursts, retry storms, and soak runs.
- [ ] Canary/rollback criteria defined for production changes.
- [ ] JMX and diagnostic endpoints are not exposed publicly just for monitoring.
- [ ] Sizing results saved alongside workload, resources, and tested release version.

**Conclusion:** Tuning Tomcat worker thread counts must follow **workload characteristics and the actual bottlenecked resource**, never a generic recommended number. For CPU-bound work, adding threads mostly adds CPU contention; for blocking I/O-bound work, extra threads mask wait time until they hit the JDBC pool or downstream limits. Shared Executors, async Servlets, and virtual threads alter work distribution without erasing resource limits. Measure throughput, p95/p99, CPU, busy threads, pool waits, and errors under identical workloads, make verified changes, and keep rollback ready for stable production performance.
