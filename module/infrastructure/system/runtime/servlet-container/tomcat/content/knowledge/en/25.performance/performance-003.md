# Distinguishing CPU, I/O, Thread Pool, and Connection Pool Bottlenecks

A Java application running on Apache Tomcat can respond slowly even when CPU is idle, and can also show high CPU with very few HTTP connections. Looking at a single metric such as CPU usage, heap, or active requests easily leads operators to tune the wrong parameter: adding Servlet threads when the database is out of connections, enlarging the JDBC pool when SQL queries are slow, or increasing heap when a CPU-bound thread is saturating a core.

**Performance diagnosis** means identifying where requests spend time, which resource reaches its limit first, and whether that limit is a direct root cause or the downstream consequence of another bottleneck. This lesson belongs to the **Performance** chapter of module `RUNTIME_SERVLET_CONTAINER_TOMCAT`, set in the context of operating Tomcat as a servlet container for Java web applications: from Connectors and Servlet lifecycle, classloaders, WARs, sessions, and JNDI to TLS, logging, monitoring, and production troubleshooting.

The focus is distinguishing **CPU bottlenecks**, **I/O bottlenecks**, **Tomcat worker thread pool exhaustion**, and **connection pool exhaustion** (especially JDBC). These bottlenecks can appear concurrently and trigger cascading chains. The goal is not memorizing a "high CPU means add CPU" table, but establishing a **process for collecting evidence, validating hypotheses, and testing controlled changes**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Trace an HTTP request through the Tomcat Endpoint, Executor/worker, Servlet, JDBC pool, database, and response.
2. Distinguish **throughput**, **latency**, **concurrency**, **utilization**, **queueing**, and **saturation**.
3. Recognize signs of CPU-bound work, blocking I/O, Servlet thread exhaustion, and database connection pool exhaustion.
4. Understand that a Java thread in `RUNNABLE` state **is not necessarily executing on the CPU**, and low CPU does not mean the application is healthy.
5. Collect JMX metrics for Connector/Executor, database pool metrics, JVM CPU/GC, OS CPU, disk/network, and downstream latency.
6. Use thread dumps, JFR, CPU profiling, and connection/SQL metrics to prove where requests are waiting.
7. Distinguish `maxThreads`, `maxConnections`, `acceptCount`, `maxTotal`, `maxActive`, and timeouts at their proper layers.
8. Explain why enlarging pools improperly can worsen p99 latency or overload the database.
9. Design safe staging experiments, capture baselines, and validate results after tuning.
10. Build a production performance troubleshooting runbook without guessing from a single chart.

## 2. Four Bottleneck Types Are Not Four Independent Bugs

| Bottleneck type | Primary resource/limit | What are requests usually doing? | Indicative signals |
|---|---|---|---|
| **CPU** | CPU cores, CPU quota, scheduler | JSON parsing/serialization, encryption, compression, algorithms, GC | High CPU utilization/throttling, hot methods in profiles |
| **I/O** | Disk, network, database/remote response time | Waiting on socket read/write, filesystem, downstream calls | Rising downstream latency, I/O wait/queue, or TCP retransmissions |
| **Thread pool** | Tomcat Connector/Executor worker threads | Waiting for a worker assignment or workers busy for long durations | `currentThreadsBusy` near limit, rising queues/latency |
| **Connection pool** | JDBC/HTTP-client connections, database capacity | Waiting to borrow a DB/HTTP connection or no valid connection available | Pool active near max, rising waiters/borrow timeouts |

A common failure chain:

~~~mermaid
flowchart LR
    DB[Database query slows down] --> P[JDBC connections held longer]
    P --> Q[Pool fully borrowed]
    Q --> W[Servlet workers block on getConnection]
    W --> T[Tomcat worker pool saturated]
    T --> R[Request latency and 503/timeout increase]
~~~

In this diagram, **a full thread pool is a consequence**, not the initial cause. Raising `maxThreads` lets more requests block on the JDBC pool simultaneously; raising `maxTotal` can send even more queries into an already slow database. The right approach is identifying which stage lengthened first and what data confirms it.

### 2.1. Four Opening Questions

Before changing configuration:

1. **Are requests reaching Tomcat?** If not, inspect proxies, load balancers, TCP/TLS/Connectors, and connection limits.
2. **Are requests running or queueing?** Separate thread waits, connection waits, I/O waits, and CPU execution.
3. **Which limit hit the ceiling?** CPU quota, Tomcat workers, DB pool, HTTP client pool, database sessions, disk/network, or another queue?
4. **Where did the bottleneck begin?** Correlate timestamps of traffic rises, deploys, GC, slow DB queries, downstream outages, and related metrics.

## 3. Flow of a Request Through Tomcat

~~~mermaid
flowchart TD
    CL[Client] --> PX[Reverse proxy / load balancer]
    PX --> EP[Tomcat Connector Endpoint and socket]
    EP --> PP[HTTP parser / protocol processor]
    PP --> EX[Worker Executor]
    EX --> FL[Filters / Servlet / framework]
    FL --> CPU[Application CPU work]
    FL --> JP[JDBC connection pool]
    FL --> HP[Outgoing HTTP client connection pool]
    JP --> DB[(Database)]
    HP --> API[Remote API]
    CPU --> RESP[HTTP response]
    DB --> RESP
    API --> RESP
    RESP --> PX
~~~

This diagram is a functional model, not a rigid sequence for every Servlet. With synchronous Servlets, a worker is usually held while code waits on I/O. With Servlet async, non-blocking I/O, or reactive frameworks, a request can leave a worker and resume on another callback/thread; thus **never assume one request equals one worker from start to finish**.

### 3.1. Connections vs. Requests vs. Workers

In HTTP/1.1 keep-alive, one TCP connection can serve multiple requests **over time**. With HTTP/2, multiple streams can be active concurrently on one TCP/TLS connection. Tomcat NIO uses non-blocking socket I/O; that **does not automatically** make JDBC or synchronous Servlet code non-blocking.

| Entity | Example | Do not equate with |
|---|---|---|
| TCP connection | Connection between proxy and Tomcat | HTTP request count |
| HTTP/2 stream | Independent request/response over an h2 connection | TCP connection |
| Tomcat worker thread | Thread executing/dispatching request processing | Connection or session |
| Servlet request | One HTTP processing unit | Database transaction |
| JDBC connection | Physical/logical connection to DB | Client HTTP/TCP connection |
| DB query | One or more statements in a transaction | Entire request duration |

If `maxConnections` is high while `maxThreads` is small, Tomcat can keep many sockets open simultaneously while having finite workers to run synchronous application code. If `maxThreads` is large while the JDBC pool is small, workers may sit blocked waiting on the pool.

### 3.2. Time Is Spent Across Multiple Stages

Conceptual model:

~~~text
End-to-end latency
  = client/proxy/network and queueing
  + time before Tomcat dispatch (if any)
  + application work and waits
  + response transmission
~~~

Inside the application:

~~~text
Servlet time
  = CPU execution
  + blocking I/O waits
  + waiting for DB/HTTP connections
  + lock/queue/condition waits
  + scheduling/GC and other overhead
~~~

Do not directly add **per-component p99s** to estimate end-to-end p99: quantiles do not add linearly when components vary or correlate. To break down components, use per-request spans or sampled traces with synchronized clocks, then cross-check against aggregate metrics.

## 4. Defining Quantities Before Measuring

| Quantity | Meaning | How expressed |
|---|---|---|
| **Throughput** | Requests completed per unit time | requests/s or transactions/s |
| **Response time/latency** | Time from measurement point until response completes | ms, p50/p95/p99 |
| **Concurrency** | Tasks/requests active simultaneously | In-flight requests |
| **Utilization** | Fraction of time a resource is busy | CPU %, active/max pool |
| **Saturation** | Resource can take no more work without queueing or rejecting | Queue depth, waiting count, rejects, timeouts |
| **Error rate** | Ratio of failed requests per SLO definition | 5xx, connect errors, timeouts |
| **Service time** | Time a resource actually spends serving work | CPU ms per request, DB query execution |
| **Queue wait** | Time a request waits before being served | Pool acquire ms, executor queue delay |

Distinguish *rate* from *gauge*: `requestCount` is a cumulative counter; take deltas over time to derive requests/s. `currentThreadsBusy` is a current gauge; a fleeting snapshot does not prove sustained saturation.

### 4.1. Little's Law Helps Explain Bottlenecks

In a stable system with consistent measurement boundaries, the fundamental relation holds:

\[
L = \lambda W
\]

where:

- \(L\): average number of work items present inside the system under study.
- \(\lambda\): average throughput (requests/s).
- \(W\): average time one request spends inside the system (seconds).

Example: a service completes an average of `200 requests/s` with `0.25 s` mean response time, so average in-flight requests are approximately `50`. If latency climbs to `1 s` while throughput stays at `200 requests/s`, in-flight count can rise to `200`. That explains intuitively why requests waiting on a slow database can fill Tomcat's worker pool while CPU stays low.

**Conditions:** Little's Law assumes averages over the same boundary, a stable system, and no omitted rejected requests. It is an explanatory tool, not a replacement for real telemetry. During an active outage or unbounded queue growth, do not apply it as an instant sizing law.

### 4.2. Queueing and the p99 "Cliff"

When a resource nears full utilization, queue wait times can jump sharply. For example, if a pool has 20 DB connections and each transaction holds a connection longer due to a database lock, useful throughput will not increase with more requests; instead waiters climb, timeouts occur, and p99 latency spikes.

Track **throughput + latency + error rate + utilization + saturation** together. 80% CPU alone does not tell whether the system is bottlenecked; 80% CPU alongside CPU throttling, growing queues, and high p99 is a completely different picture.

## 5. Distinguishing CPU-Bound vs. I/O-Bound

**CPU-bound:** workloads limited primarily by how many CPU instructions can run in a given time. Raising concurrency causes tasks to compete for scarce CPU cores or CPU quota.

**I/O-bound:** workloads spending most of their time waiting for data from disk, network, or external services; a worker can wait a long time while consuming almost no CPU.

### 5.1. CPU-Bound Indicators

- High CPU utilization **relative to the cores/quota allotted to the process/container**.
- cgroup CPU throttling when the container has a quota cap.
- Rising thread CPU time, with CPU profiles showing hot methods matching the workload.
- Increasing request load drives up queues/latency while throughput hits a ceiling.
- Adding worker threads does not raise throughput proportionally; context-switch overhead may worsen.
- JFR shows many samples in serialization, compression, cryptography, regex, computation, or GC.

### 5.2. I/O-Bound Indicators

- Process CPU may be low/moderate despite high response times.
- Many requests waiting on JDBC socket reads, HTTP clients, filesystems, or network.
- Rising per-dependency p95/p99 latency, TCP retransmissions, or disk read/write latency.
- Thread dumps show repeated stacks in socket reads, JDBC drivers, HTTP clients, or I/O waits.
- DB query time climbs before Tomcat's thread pool fills up.
- Changes in downstream latency visibly swing end-to-end latency.

### 5.3. Comparison Table

| Observation | CPU bottleneck | I/O bottleneck |
|---|---|---|
| Process CPU | Typically high relative to quota | May be low |
| Request duration | Rises as CPU scheduling/GC saturates | Rises waiting on downstream/disk/network |
| Thread CPU time | Rises markedly on hot threads | Rises little compared to wall-clock request time |
| Thread dump | Many runnable tasks doing real CPU work | Socket/JDBC/lock waits, though JVM state needs interpretation |
| Profile | Hot CPU methods/call trees | Wall-time profiler/traces reveal waits |
| How to verify | JFR CPU events, OS per-thread CPU | Downstream timings, DB slow queries, network/disk metrics |
| Changes that may help | Optimize algorithms, CPU capacity, reduce work | Reduce I/O latency, batching, timeouts, proper caching |

**Important:** a Java thread marked `RUNNABLE` **may be blocked in native I/O** rather than consuming CPU continuously. Conversely, a `WAITING` thread may be waiting on a lock/condition held too long by a CPU-bound thread. Combine stacks + thread CPU deltas + OS metrics to infer root cause.

## 6. CPU Bottlenecks: Diagnosing by Process, Thread, and Call Stack

A high CPU graph is an initial signal, **not a conclusion**. Answer: which process has high CPU, across how many cores, is it hitting a container quota, which threads actually burn CPU, and which code or GC activity is doing it?

### 6.1. CPU Utilization on Linux and in Containers

Some Linux observation tools (use only when authorized on your host/container):

~~~bash
# Snapshot CPU and memory usage of a process
top -p <PID>

# Per-thread CPU statistics if procps top supports it
top -H -p <PID>

# Sample process CPU at intervals if sysstat is installed
pidstat -p <PID> -u 1

# Overview of CPU, run queue, context switches, blocked tasks
vmstat 1
~~~

`<PID>` is a placeholder for the real Tomcat PID; do not paste angle brackets into the shell. Commands depend on OS, permissions, and installed packages; on Windows or hardened containers they may not run directly.

A multi-threaded Java process can show over `100%` CPU in `top` because one logical CPU core commonly equals `100%`. Conversely, a container capped at **1 CPU** can suffer throttling at its quota even while the host has many idle cores.

### 6.2. CPU Quotas and Throttling

For Tomcat running in a container:

~~~text
Host: 16 logical CPUs
Tomcat container CPU quota: 1.5 CPUs
Java process uses 1.5 CPUs continuously
~~~

If you read **host-level CPU = 10%** and conclude the process has not hit a CPU limit, you miss cgroup throttling. Inspect container CPU usage relative to requests/limits/quotas, throttled periods/time, and CPU shares/weights on your platform.

CPU saturation in resource-constrained environments must be judged against **allotted CPU**, not total host CPU.

### 6.3. Is High CPU from the Application or GC?

CPU can be consumed by:

- Business logic with heavy loops, regex backtracking, or high-complexity algorithms.
- JSON/XML serialization/deserialization and object mapping.
- TLS, compression/gzip, hashing, encryption.
- Excessive logging, synchronous appenders, string formatting, and stacktraces.
- Garbage collection driven by allocation pressure, heap pressure, or GC tuning.
- Runtime/JIT compilation and background JVM activity.

Do not claim "high CPU is due to GC" merely because heap usage is high. Check **GC pause times, allocation rate, GC CPU, JFR events**, and correlate GC timestamps with process CPU.

### 6.4. Using Java Flight Recorder (JFR)

JFR records samples/events to analyze hot CPU methods, allocations, thread parks, monitor contention, and certain I/O events. For example, on a JDK with `jcmd`:

~~~bash
# List JFR commands supported by the running JVM
jcmd <PID> JFR.check

# In an authorized staging environment, start a time-bounded recording
jcmd <PID> JFR.start name=tomcat-perf settings=profile duration=60s filename=/tmp/tomcat-perf.jfr
~~~

These commands are illustrative guidance, not executed here. Check JDK/version, file write permissions, and overhead. Some events/settings carry significant cost; choose supported profiles, keep durations short, and store recording files with restricted permissions because recordings can expose class names, paths, and other sensitive details.

JFR **sampling** shows CPU distribution across stacks, not an automatic root cause. Correlate recording windows with load, GC, and request traces; under very low traffic, a background thread can dominate CPU samples despite being unrelated to the slow route.

### 6.5. Hot Threads and Hexadecimal `nid`

Thread dumps usually include `nid=0x...`, whereas Linux tools often display decimal thread IDs. Convert bases to match the *native thread ID* where JDK/OS expose it. Never rely solely on **thread names** (such as `http-nio-8080-exec-17`): names get reused, and a task can run across different threads.

Instead of a single snapshot, collect per-thread CPU over a short window alongside a couple of thread dumps or JFR samples. A thread running hot CPU code accumulates CPU time rapidly; a thread blocked in socket read shows long wall time with minimal CPU growth.

## 7. I/O Bottlenecks: Separating Disk, Network, and Downstreams

"Slow I/O" is not a specific enough diagnosis. It can mean:

- Large file uploads/downloads over the network.
- Disk I/O reading files, writing logs, or temporary files.
- JDBC waiting for the database to execute a query/return rows.
- An HTTP client waiting on a remote API.
- DNS resolution or TLS handshakes to downstreams.
- TCP retransmissions, small receive windows, or slow response-reading clients.
- Database locks: the app sees a slow socket read while the real root is DB transaction contention.

### 7.1. OS-Level Disk and Network

On Linux with appropriate privileges:

~~~bash
# Monitor disk throughput, IOPS, and latency if sysstat is present
iostat -xz 1

# Process I/O counters and disk traffic
pidstat -p <PID> -d 1

# Socket state / TCP statistics
ss -s
ss -tan
~~~

Inspect:

| Metric | Meaning | Notes |
|---|---|---|
| Disk read/write latency | Device or storage backend delay | High when volumes saturate or storage slows |
| Disk queue depth | Pending I/O operations | Interpret alongside IOPS/latency and storage type |
| IOPS / throughput | I/O intensity | High values alone do not prove a bottleneck |
| TCP retransmissions | Data needing retransmission | Suggests packet loss or congestion |
| Network RTT | Round-trip time to dependency | Critical with many sequential round trips |
| Downstream p95/p99 | HTTP/DB call duration | May include queueing on the remote server |
| Open sockets / `CLOSE_WAIT` | Connection states | Can uncover client leaks or improper closing |

CPU `iowait` is the time the CPU sits idle with pending block I/O per OS semantics; **it is not the percentage of time all Java threads wait on disk**. An I/O bottleneck can exist even when `iowait` is low—either because CPU is busy elsewhere or because remote DB/network waits do not register as local disk `iowait` on the Tomcat host.

### 7.2. Signs of Slow JDBC I/O

A request might spend `30 ms` acquiring a JDBC connection and `900 ms` waiting for the query result. Here, **this is not** connection pool exhaustion; the pool granted a connection quickly, yet the connection stayed held due to database execution/query/network latency.

Break it down:

~~~text
DB acquire wait:      30 ms
SQL execution + rows: 900 ms
Application mapping: 20 ms
Other work:          50 ms
Total approximately: 1000 ms
~~~

To know whether the query is slow from the SQL planner, locks, CPU/disk, or network, inspect **database metrics**, slow query logs, query plans, and DB lock-wait monitoring. A Tomcat thread dump may only show `SocketInputStream.read` or a JDBC driver frame; it cannot distinguish a query running CPU on the DB from one waiting on a DB lock or slow network.

### 7.3. Measuring Each Stage of Outbound HTTP

When a Servlet calls an external API, observe separately:

- Waiting for a connection in the HTTP client pool.
- DNS lookup.
- TCP connect and TLS handshake.
- Time waiting for the server to start responding.
- Downloading/streaming the response body.

Some HTTP clients expose per-phase metrics/timings. Seeing only that `client.execute()` took 2 seconds leaves you guessing among pool wait, DNS, connect, remote API delay, or slow client reads.

An HTTP client connection pool is **a separate connection pool** from the JDBC pool, with its own per-route and total limits. Waiting on the HTTP-client pool keeps Tomcat workers busy just like waiting on JDBC, yet raising DBCP `maxTotal` helps nothing.

### 7.4. Slow Clients and Response Writes

An app streaming or sending large responses can be slowed down by slow-reading clients or proxies; network send buffers or HTTP/2 flow control block response writes. CPU stays low, workers wait on I/O (or callback scheduling), and active connections climb.

Measure outbound bytes, response duration, client/network RTT, HTTP/2 stream flow-control waits, and proxy buffers. Do not raise `maxThreads` blindly when proxies/clients simply consume data slower than the app produces it.

### 7.5. Logs as an I/O Bottleneck

A synchronous file appender writing thousands of log lines per request can saturate disk I/O and drive up formatting/serialization CPU. Therefore log levels, appender queues, shipping/rotation, and disk throughput belong in performance diagnosis. Still, **never disable audit/security logging arbitrarily**; use sampling, structured logging, and properly sized non-blocking buffering without dropping compliance records.

## 8. Tomcat Worker Thread Pool Bottlenecks

Tomcat Connectors/Executors supply threads to handle requests. For synchronous Servlets, the time a request holds a thread typically covers both CPU and blocking waits. If most threads are busy, new requests wait, slow down, or get rejected per configured limits/queues/timeouts.

### 8.1. Configuration Concepts

| Attribute / component | Function | Do not confuse with |
|---|---|---|
| Connector `maxThreads` | Maximum request-processing threads when Connector uses its internal executor | TCP connection count |
| Connector `minSpareThreads` | Minimum spare threads per implementation | Request queue depth |
| Shared `Executor` | Thread pool shared across one or more Connectors | JDBC connection pool |
| Executor `maxThreads` | Thread cap when an external Executor governs execution | Connector `maxThreads` when Connector delegates |
| Connector `maxConnections` | Limit on connections accepted/managed per protocol/implementation | Active HTTP requests/streams |
| Connector `acceptCount` | Connection acceptance backlog at threshold, dependent on OS and Endpoint | Dedicated FIFO queue for Servlet work |
| `connectionTimeout` | Network/read/connection timeout per Connector/version semantics | End-to-end business request timeout |

Tomcat can use an internal Executor or a separate `<Executor>` referenced by the Connector. With a shared Executor, Connector-level thread settings may be ignored or behave differently from expectations. **Read the running topology**, not just a single `maxThreads` line in `server.xml`.

### 8.2. Example Connector with Internal Thread Pool

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="200"
    minSpareThreads="20"
    maxConnections="5000"
    acceptCount="100"
    connectionTimeout="20000" />
~~~

These values are **test examples**, not recommended production defaults. Several attributes have different semantics for HTTP/2, AJP, NIO2, or shared Executors. Verify against your exact Tomcat branch and Connector protocol. `acceptCount` is not a "maximum queued requests" limit for an independent business queue; it pertains to socket connection acceptance/backlog and OS limits.

### 8.3. Example Shared Executor

~~~xml
<Service name="Catalina">
    <Executor name="sharedWorkers"
              namePrefix="tomcat-shared-"
              maxThreads="240"
              minSpareThreads="24" />

    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="sharedWorkers"
        connectionTimeout="20000" />

    <!-- Engine and Hosts configured in the real Service. -->
</Service>
~~~

This snippet shows Executor and Connector placement, **not** a complete `Service`; do not create duplicate `Service` blocks when editing existing configs. If multiple Connectors reference `sharedWorkers`, they share the same thread capacity, so one busy Connector can starve another.

### 8.4. Signs of Thread Saturation

- `currentThreadsBusy` stays near `currentThreadCount` and effective `maxThreads`.
- Executor task queue/queued requests climb where metrics expose them.
- Proxies may report `502/503/504`, resets, or upstream timeouts depending on layer.
- Request p95/p99 latency spikes with no sign of CPU saturation.
- Thread dumps show many workers holding connections/locks or waiting on downstreams.

**`busy/max` near 100% alone does not prove the thread pool is the root cause.** Check what those threads are doing and since when; if 190 of 200 workers are all waiting on a size-20 JDBC pool, the culprit lies in the DB/pool.

### 8.5. HTTP/2 and Async Servlets

One HTTP/2 connection carries many streams; `maxConnections` does not cap active streams the way `maxThreads` caps workers. Tomcat's `Http2Protocol` has its own stream concurrency/execution settings per version; monitor streams and the worker pool together.

Servlet 3.1 non-blocking I/O or `AsyncContext` lets requests release workers while waiting, but only when application code and libraries are genuinely non-blocking. If async code calls a synchronous JDBC library on another bounded thread pool, blocking still occurs; you only moved where requests wait **without removing downstream latency/bottlenecks**.

## 9. Connection Pool Bottlenecks: DB and HTTP Client

In Tomcat, "connection pool" usually refers to a JNDI JDBC DataSource or a framework-managed pool, though outgoing HTTP, Redis, and messaging pools also exist. Each has **its own limits and metrics**.

### 9.1. DBCP 2 via JNDI

Example Resource inside Context:

~~~xml
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal.test:5432/orders"
        username="orders_app"
        password="LAB_ONLY_REPLACE_WITH_SECRET"
        maxTotal="24"
        minIdle="4"
        maxIdle="12"
        maxWaitMillis="3000"
        testOnBorrow="true"
        validationQuery="SELECT 1" />
</Context>
~~~

This is a **lab** configuration; never use sample passwords or commit real secrets to repositories. In production, secure Context descriptors, secrets, and JDBC TLS. `maxTotal` is the total connections the pool can manage concurrently (active plus idle), **not** HTTP request count.

### 9.2. Parameter Names Cannot Be Mixed Across Pools

| Pool | Connection limit | Borrow timeout |
|---|---|---|
| Tomcat DBCP 2 | `maxTotal` | `maxWaitMillis` |
| Tomcat JDBC Pool | `maxActive` | `maxWait` |
| HikariCP | `maximumPoolSize` | `connectionTimeout` (milliseconds) |

In Tomcat JDBC Pool, `maxWait` is connection borrow wait time; in HikariCP, `connectionTimeout` is not Connector `connectionTimeout`. Implementations differ in defaults, validation, eviction, and metrics. **Check the actual factory/implementation running** rather than applying one pool's attribute names to another.

### 9.3. Signs of Pool Exhaustion

- Active connections near `maxTotal` or `maxActive`.
- Idle connections near 0 while demand persists.
- Pending/waiting borrowers rise; `getConnection()` takes much longer.
- Borrow timeouts/`SQLException`s rise.
- Thread dumps show many workers parked/waiting inside the pool implementation.
- Tomcat CPU may remain low; the DB may be fast, slow, or at its own connection/session limit.

### 9.4. A Full Pool Does Not Automatically Mean the Pool Is Too Small

Three distinct cases:

| Scenario | Observation | Remediation |
|---|---|---|
| Pool too small relative to DB capacity and workload | High borrow wait, DB has headroom, short transactions | Consider verified pool increase |
| Connection leak | Active connections stay high after traffic stops | Fix `close()`, async/error cleanup paths |
| Slow queries / locks | Active connections held long, high DB wait/query time | Optimize SQL, indexes, locks, and transaction length |

Raising `maxTotal` in the second or third case can make matters worse. A full pool can also result from DB connection creation failures (auth, network) preventing the pool from refilling as threads ask for connections.

### 9.5. Connection Lifetime and Application Logic

Correct:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement ps =
         connection.prepareStatement("SELECT status FROM orders WHERE id = ?")) {
    ps.setLong(1, orderId);
    try (ResultSet rs = ps.executeQuery()) {
        // Process results; connection is returned after try block.
    }
}
~~~

Incorrect resource handling:

~~~java
Connection connection = dataSource.getConnection();
// If an exception occurs before close, the connection leaks.
performBusinessWork(connection);
// No finally / try-with-resources.
~~~

With pooling, `Connection.close()` usually **returns the logical connection to the pool**, not necessarily closing the physical TCP socket. Never store a `Connection` as a multi-threaded Servlet field, or hold a connection across unrelated external API/network waits unless transactionally required.

### 9.6. Borrow Wait vs. Query Time

A request may experience:

~~~text
HTTP request enters Servlet
  -> wait 1500 ms in dataSource.getConnection()
  -> execute SQL 20 ms
  -> map result 3 ms
  -> respond
~~~

That is a pool-acquire bottleneck. Conversely:

~~~text
getConnection() completes in 2 ms
  -> SQL execution blocks for 1500 ms
  -> respond
~~~

That is **downstream DB/SQL latency**, even if the side effect is connections staying checked out and subsequent requests queueing.

### 9.7. HTTP Client Connection Pool

An app calling outbound HTTP services can exhaust its HTTP client pool while the JDBC pool sits idle. Inspect leased/available/pending connections, per-route and total maxes, pending acquire time, and response read time for the **exact HTTP library** used (Apache HttpClient, Reactor Netty, OkHttp, JDK HttpClient, etc.).

Never use JDBC pool metrics to judge outbound HTTP health. Even `connectionTimeout` means different things across libraries: TCP connect timeout, pool acquire timeout, or response read timeout.

## 10. Minimum Metric Set to Distinguish Bottlenecks

When the system slows down, view **the exact same time window** across at least four metric groups. Comparing 1-minute Tomcat dashboards against 15-minute DB averages, or mismatched timezones, easily produces false causal stories.

| Layer | Core metrics | What to verify |
|---|---|---|
| Client/LB | RPS, status, p50/p95/p99 latency, upstream connect/read time, retries | Whether delay occurs before or after Tomcat |
| Tomcat Connector/Executor | Busy/current threads, effective max, connections, `requestCount`/`errorCount`/`processingTime` | Dispatch, worker, or socket bottlenecks |
| JVM/process | Process CPU, thread CPU, CPU throttling, GC pauses, allocation rate | CPU work, memory pressure, GC |
| JDBC pool | Active, idle, max, borrow wait, pending borrowers, borrow timeouts | Pool sizing, leaks, slow transactions |
| Database | Active sessions, queries/sec, SQL p95/p99, lock waits, CPU, disk latency | Whether DB is the primary source of slowness |
| Outgoing HTTP pool | Leased/idle/pending, acquire wait, remote latency | Waiting on remote pool vs. remote service |
| OS/storage/network | CPU run queue, disk latency, IOPS, network RTT/loss/retransmits | Underlying infrastructure issues |

**Always pair ratios with absolute counts**: `busyThreads=180` means near-saturation only if effective `maxThreads` is ~200; if max is 1,000, plenty of headroom remains. Likewise `activeConnections=20` indicates saturation only if pool max is ~20 and waiters exist.

### 10.1. Tomcat JMX

Tomcat exposes several MBeans via JMX. In a typical HTTP NIO configuration, you may see ObjectNames similar to:

~~~text
Catalina:type=ThreadPool,name="http-nio-8080"
Catalina:type=GlobalRequestProcessor,name="http-nio-8080"
~~~

Commonly relevant attributes:

| JMX MBean / attribute | How to read |
|---|---|
| ThreadPool `currentThreadCount` | Reported thread count in the pool |
| ThreadPool `currentThreadsBusy` | Busy worker count per implementation |
| ThreadPool `connectionCount` | Connector connection count when exposed |
| ThreadPool `maxThreads` | Thread cap value (watch out if an Executor is used) |
| GlobalRequestProcessor `requestCount` | Cumulative processed request counter |
| GlobalRequestProcessor `errorCount` | Error counter per Tomcat semantics |
| GlobalRequestProcessor `processingTime` | Cumulative request processing time per meter |
| GlobalRequestProcessor `maxTime` | Maximum observed processing time |

MBean names, attributes, calculations, and availability vary by Tomcat version, protocol, shared Executor, and configuration. Never assume `queueSize` or `connectionCount` exists everywhere. **List actual MBeans, check version docs**, and confirm what your exporter publishes.

### 10.2. Computing Requests/s from Counters

If `requestCount` increases from `120000` to `126000` over 60 seconds, throughput is roughly `100 requests/s`. Never plot `requestCount=126000` and label it "126000 requests/s".

In Prometheus/Micrometer, use rate/increase functions matching counter types. When Tomcat restarts and counters reset, exporters/query engines must handle resets or false spikes will appear.

### 10.3. p99 Cannot Be Derived from the Mean

If 99% of requests respond quickly while 1% wait 5 seconds on a pool, the mean may still look "good" while users time out. Measure histograms or latency distributions and compute p95/p99 properly. Averaging per-node p99s does not give an accurate cluster p99.

With OpenTelemetry/Prometheus, watch histogram buckets, sampling, and label cardinality; route labels should be **templates**, not raw URLs containing IDs.

### 10.4. Simultaneous Pattern Table

| Pattern | CPU | Busy workers | JDBC active/max | JDBC wait | DB query latency | Strong hypothesis |
|---|---|---|---|---|---|---|
| A | High/quota full | High | Low | Low | Low | CPU bottleneck |
| B | Low | High | Full | High | Normal | JDBC pool bottleneck or leak |
| C | Low | High | Full | High | Very high | Slow DB/SQL cascading to pool/threads |
| D | Low | High | Low | Low | Low | Other I/O wait, locks, or HTTP client pool |
| E | Low | Low | Low | Low | Normal | Slowness in proxy/network/queue before Tomcat |

This table aids **hypothesis formation**, not automated classification. For instance, high CPU + full JDBC pool can co-occur when DB queries slow down and the app retries/serializes heavily; inspect timelines and traces.

## 11. Thread Dumps: Inspecting Wait State and Call Stack Together

Thread dumps capture JVM thread stacks and states at one instant. They are crucial for separating **workers burning CPU**, **waiting on the JDBC pool**, **waiting on socket reads**, or **blocked on locks**.

### 11.1. Capturing Thread Dumps

On supporting JDKs:

~~~bash
# Print all Java thread stacks from a running process
jcmd <PID> Thread.print

# Depending on JDK, jstack also captures thread snapshots
jstack <PID>
~~~

Capture only with authorization and approved procedures. Dumps can contain class names, SQL statements, paths, and internal data; store them in restricted locations. Never paste full production thread dumps into public tickets or unapproved external AI tools.

### 11.2. Capture Multiple Snapshots to Observe Motion

One snapshot shows only where a thread sat at that exact instant, not whether it stayed there 1 ms or 20 seconds. Where possible, capture several snapshots spaced appropriately and correlate with:

- Request/trace IDs if tooling attaches them.
- Per-thread CPU deltas.
- Pool active/wait queues and DB query metrics.
- JVM GC pauses and OS CPU throttling.

A thread stuck on the exact same `Future.get()`/`Object.wait()` across snapshots differs from one advancing across request frames. Conversely, an idle pool worker waiting on a queue is **normal**, not a bug.

### 11.3. Java `Thread.State` and Interpretation

| State | General meaning | Do not jump to concluding |
|---|---|---|
| `RUNNABLE` | Runnable at JVM level; executing or inside native code | Guaranteed to be burning CPU |
| `BLOCKED` | Waiting to enter a `synchronized` monitor | Every kind of I/O wait |
| `WAITING` | Waiting indefinitely on a JVM primitive/park | Always a deadlock |
| `TIMED_WAITING` | Waiting with a timeout such as sleep/park | Always inefficiency |
| `NEW` | Thread not yet started | Usually unrelated to saturation |
| `TERMINATED` | Thread has exited | Prior request succeeded |

For example, an **idle normal worker** commonly appears in `ThreadPoolExecutor.getTask()`, parked/waiting on its queue. Seeing all workers `WAITING` when the queue is empty and latency is normal means there is no saturation.

### 11.4. Illustrative Stack: Waiting on Connection Pool

~~~text
"http-nio-8080-exec-43" TIMED_WAITING
  at jdk.internal.misc.Unsafe.park(...)
  at java.util.concurrent.locks.LockSupport.parkNanos(...)
  at ...commons.pool2...borrowObject(...)
  at ...BasicDataSource.getConnection(...)
  at com.example.orders.OrderRepository.find(...)
  at com.example.orders.OrderServlet.doGet(...)
~~~

This is a **simplified illustrative stack**, not guaranteed exact frames across every DBCP/JDK version. It indicates the worker is waiting for the pool **to grant a connection**, not yet waiting on the database to run SQL.

### 11.5. Illustrative Stack: Reading from a JDBC Socket

~~~text
"http-nio-8080-exec-57" RUNNABLE
  at sun.nio.ch.SocketDispatcher.read0(Native Method)
  at ...SocketInputStream.read(...)
  at org.postgresql.core.PGStream.receiveChar(...)
  at org.postgresql.core.v3.QueryExecutorImpl.processResults(...)
  at com.example.orders.OrderRepository.search(...)
~~~

The JVM marks the thread `RUNNABLE` inside a native socket read, yet actual CPU time is low. Cross-check DB slow queries, lock waits, and network RTT before calling this a Java CPU bottleneck.

### 11.6. Illustrative Stack: Lock Contention

~~~text
"http-nio-8080-exec-61" BLOCKED (on object monitor)
  at com.example.orders.InMemoryLedger.update(...)
  - waiting to lock <0x...>
~~~

Many workers `BLOCKED` on one monitor can saturate the pool even at low process CPU. Find the lock-holding thread, examine the critical section, check for external calls inside the lock, and measure contention rather than raising the thread pool. A profiler or lock-contention event often reveals more than a single dump.

### 11.7. CPU-Hot Worker

~~~text
"http-nio-8080-exec-9" RUNNABLE
  at com.example.pricing.PriceCalculator.evaluate(...)
  at com.example.pricing.PriceCalculator.evaluate(...)
  at com.example.orders.OrderService.quote(...)
~~~

If this thread's CPU time rises rapidly and JFR confirms the same hot method dominates CPU samples, you have strong evidence of CPU-bound code (such as an expensive recursive algorithm). Appearing once in one dump is not enough by itself.

## 12. Distinguishing the Four Symptoms Over a Timeline

To find the **first cause**, compare the order of appearance:

~~~mermaid
sequenceDiagram
    participant DB as Database
    participant JP as JDBC pool
    participant TP as Tomcat worker pool
    participant LB as Load balancer
    Note over DB: Lock waits and query latency increase
    DB-->>JP: Physical connections held longer
    Note over JP: Active=max; borrow waiting grows
    JP-->>TP: getConnection blocked
    Note over TP: Busy workers approach max
    TP-->>LB: Request processing latency increases
    Note over LB: 504 and retry spikes
~~~

If DB query latency climbs **before** pool waits and worker saturation, DB/SQL is the primary suspect. Conversely, if Tomcat's CPU quota throttled first, causing requests to slow down and DB transaction durations to stretch, CPU may be the initial source.

### 12.1. Causal Order and Cascading Reactions

| Order | Observation | Hypothesis |
|---|---|---|
| (1) | CPU throttling increases | CPU quota reached |
| (2) | Worker occupancy increases | Each request takes longer |
| (3) | JDBC active rises | Transactions hold connections longer |
| (4) | Pool borrow wait rises | New requests queue up |
| (5) | Proxy timeouts rise | Impact hits users |

In this chain, a full JDBC pool **can be a consequence of CPU saturation**, not necessarily the root cause. In another incident, a slow DB query might be step (1). Aligned-resolution timelines and request traces are essential to tell them apart.

### 12.2. Why Measure Both CPU Time and Wall-Clock Time

Suppose a request takes `1200 ms` wall time:

~~~text
CPU executing business code:   30 ms
Wait for JDBC pool:           800 ms
SQL execution:               300 ms
Other waits/overhead:         70 ms
Total wall time:             1200 ms
~~~

Adding CPU cores helps little when 800 ms goes to pool waits. Conversely, a request spending 800 ms of CPU on a 1-core container with no downstream calls gets no help from adding JDBC connections.

With asynchronous/parallel work, total CPU time across multiple threads can exceed wall-clock request time; the sum above illustrates sequential execution, not a universal rule for all pipelines.

## 13. Tomcat `maxThreads`, `maxConnections`, `acceptCount`, and Backpressure

These parameters are frequently grouped together, yet **allocate/limit distinct resources**:

~~~mermaid
flowchart TD
    C[Incoming TCP connections] --> AC[OS accept backlog and Tomcat Endpoint]
    AC --> MC{maxConnections capacity}
    MC -->|accepted| H[HTTP parser / connection handling]
    MC -->|limit reached| Q[Connection acceptance waits/refusals]
    H --> TH{Worker available}
    TH -->|yes| APP[Servlet work]
    TH -->|no| TQ[Executor queue / dispatch delay]
    APP --> JP{JDBC connection available}
    JP -->|yes| DB[(Database)]
    JP -->|no| PW[Pool borrow wait]
~~~

This conceptual diagram omits native socket backlog internals, epoll/selectors, and version-specific internal queues.

### 13.1. `maxConnections`

`maxConnections` generally caps connections accepted and processed concurrently via the Connector, with implementation details varying across connectors. For HTTP/2, one connection carries multiple streams, so **connection count does not equal active request count**.

If connection count hits the ceiling while busy workers are low, inspect keep-alive, idle connections, WebSocket/long-lived sessions, slow clients, or proxy connections. Adding workers will not directly relieve scarce connection slots.

### 13.2. `acceptCount`

`acceptCount` relates to the backlog of incoming connection requests when Tomcat cannot accept more connections in its current state. Real behavior depends on OS listen backlogs, kernel limits, and the Connector Endpoint. It is **not** a deterministic FIFO HTTP request queue with per-request timeouts for all traffic.

When connection refusals or long SYN/accept queues appear, check TCP metrics, load-balancer connect timeouts, and backend listeners. Do not raise `acceptCount` whenever p99 rises.

### 13.3. `maxThreads`

`maxThreads` caps request-processing threads when the Connector uses its internal thread pool; with a shared Executor, inspect the effective limit on the Executor. Adding workers:

- Can raise concurrency **if requests mainly wait on I/O and downstreams have spare capacity**.
- Can lower throughput if CPU-bound due to extra context switching.
- Can worsen DB pool/DB lock contention by letting more transactions run or wait concurrently.
- Increases memory footprint via stacks and request state.

Therefore never adjust thread limits in isolation from CPU quotas, pool sizing, request latency, and downstream saturation.

### 13.4. Queueing and Load Shedding

An overly large queue hides problems by holding many requests until they time out. Good designs use **bounded queues, backpressure, concurrency limits, and timeout budgets** aligned with downstream capacity rather than accepting unlimited requests.

Depending on deployment topology, use:

- Reverse proxy/ingress concurrency and rate limits.
- Bounded application executors and queue depths.
- Circuit breakers for failing downstreams.
- HTTP `429 Too Many Requests` or `503 Service Unavailable` where consistent with API contracts.
- Bounded timeouts and retry budgets.

Status codes alone do not identify error origin; both proxy and app can emit 503. Use correlation IDs and metrics to see which layer rejected a request.

## 14. Timeouts: One Word Across Many Different Layers

An application can have a dozen timeouts: TCP connect, TLS handshake, HTTP read, Servlet async, pool borrow, JDBC statement, transaction, DB idle session, and proxy response timeouts. **Changing a timeout at the wrong layer never speeds up requests**; it only shifts when errors surface.

| Timeout | Component | What it typically bounds |
|---|---|---|
| Proxy upstream connect timeout | Reverse proxy | Waiting to establish a connection to Tomcat |
| Proxy read/response timeout | Reverse proxy | Waiting for partial/full response per proxy semantics |
| Connector `connectionTimeout` | Tomcat Connector | Network read/connection timeout per protocol/version |
| Servlet async timeout | `AsyncContext`/web framework | Async processing wait window per contract |
| JDBC pool `maxWaitMillis` | Tomcat DBCP 2 | Waiting to borrow a connection from the pool |
| Tomcat JDBC Pool `maxWait` | Tomcat JDBC Pool | Waiting to borrow a connection |
| HikariCP `connectionTimeout` | HikariCP | Waiting to obtain a connection from Hikari pool |
| JDBC driver connect timeout | JDBC driver | Establishing physical DB connection |
| JDBC driver socket/read timeout | JDBC driver | Waiting on DB socket activity |
| JDBC `Statement.setQueryTimeout()` | Driver | Query/statement duration in seconds, driver-dependent |
| DB statement/lock timeout | Database | Aborting queries/lock waits per DB policy |
| App transaction timeout | Framework/transaction manager | Total transaction duration per contract |

A timeout is a **boundary**, not a tuning knob to improve service time. If a query takes 900 ms while the proxy waits only 100 ms, users time out even though the DB operates normally for that load; raising the proxy timeout may be functionally necessary, yet it neither speeds up the query nor expands concurrency budgets.

### 14.1. End-to-End Timeout Budgets

A request with a `1.5-second` p99 SLO may traverse:

~~~text
Proxy connect to Tomcat
 -> Tomcat worker acquire/dispatch
 -> JDBC pool acquire
 -> SQL query
 -> remote HTTP call
 -> serialize and send response
~~~

If every layer independently defaults to 5 seconds plus retries, a request can linger far past its latency target. Design an overall budget and per-stage caps; when remaining budget runs out, skip unnecessary work and avoid endless retries.

### 14.2. Cancellation and Timeouts Are Not Close

When a client disconnects or a proxy times out, Servlet code may still be executing SQL or an HTTP call. A proxy-layer timeout **does not guarantee** statements/transactions abort automatically. Configure downstream cancellation/timeouts, clean up in `finally`, and enforce idempotency to prevent duplicate writes on retry.

Depending on the driver/database, `Statement.setQueryTimeout()` may send a cancel request, use a socket timeout, or behave differently; never assume queries die to the exact millisecond on every engine.

### 14.3. Distinguishing Pool Acquisition Timeouts from Connect Timeouts

For example:

~~~text
Timeout waiting for idle object
~~~

usually points to **borrow wait** inside the pool. Whereas:

~~~text
Connection refused
Connection timed out
Too many connections
~~~

can point to physical DB connectivity, network issues, or DB session limits. Read nested exceptions/SQLStates and logs instead of applying a blanket "increase timeout" fix.

## 15. Garbage Collection and Memory Pressure: Secondary Bottlenecks

This lesson focuses on CPU, I/O, and pools, yet **GC or memory pressure** can degrade both CPU and request latency simultaneously.

### 15.1. GC Pauses and Throughput

During stop-the-world GC phases, application threads pause. A request waiting on the DB cannot resume even if the DB already replied. Frequent or long GC pauses inflate p99 and grow queues.

Monitor:

- GC pause duration and frequency.
- Allocation rate, old-gen occupancy, post-GC heap.
- Process CPU spent in GC/JIT/application code.
- Heap sizing relative to container memory limits.
- `OutOfMemoryError` or OS/cgroup OOM kills.

Do not raise `-Xmx` without checking whether the process suffers memory pressure; sizing heap too close to container memory limits without headroom risks OOM kills. Java processes also consume off-heap/direct buffers, thread stacks, metaspace, and native allocations.

### 15.2. GC Logging Configuration (Illustrative)

On JDKs supporting Unified Logging:

~~~text
-Xlog:gc*,safepoint:file=/var/log/tomcat/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Apply JVM options through approved startup mechanisms and ensure the directory is writable. Syntax/compatibility differs between JDK 8 and modern JDKs. Writing GC logs incurs disk/IO overhead; avoid enabling every `TRACE` tag when only pause metrics are needed.

### 15.3. Heap Dumps and Sensitive Data

Heap dumps can contain passwords, tokens, session data, HTTP request bodies, and business objects. Capture them only when authorized and store them under strict access control. In many performance cases, start with **GC metrics and JFR allocation profiling** before taking a heap dump.

## 16. Lock Contention and Thread Starvation Not Strictly CPU or I/O

A worker can wait on a monitor/lock, semaphore, `synchronized` block, or `CompletableFuture`. This is **synchronization contention**, neither purely CPU-bound nor purely network I/O-bound. Still, it drives `currentThreadsBusy` up and queues requests.

Bad example:

~~~java
public class OrderCache {
    private final Object lock = new Object();

    public String readAndRefresh() {
        synchronized (lock) {
            // Bad if this performs slow network/database calls under lock.
            return fetchFromRemoteService();
        }
    }

    private String fetchFromRemoteService() {
        throw new UnsupportedOperationException("Example only");
    }
}
~~~

This snippet illustrates an anti-pattern, **not** a runnable application. Holding a lock while waiting on a remote API can leave dozens of threads `BLOCKED` even while CPU and the JDBC pool remain idle.

### 16.1. Distinguishing Three Types of Waiting

| Waiting on what? | Typical stack/metric | Remediation focus |
|---|---|---|
| Pool capacity | `getConnection()`, `borrowObject()`, pending waiters | Leaks, max pool size, query duration |
| Remote I/O | Socket reads, HTTP client responses, SQL execution | Network, downstream health, timeouts |
| Lock/condition | `synchronized`, `ReentrantLock`, `Future.get()` | Critical sections, producer/consumer design, deadlocks |

JFR records helpful monitor-enter/thread-park events, while thread dumps show multiple threads waiting on the same object/lock. **Raising `maxThreads`** simply lets more threads pile up on the lock without speeding up the critical section.

### 16.2. Deadlock vs. Starvation

**Deadlock:** multiple threads or resources wait cyclically on one another and cannot progress without intervention. `jcmd Thread.print`/deadlock detection can identify several Java monitor/ownable-synchronizer cycles.

**Starvation:** tasks cannot obtain threads/resources for long periods because pools/budgets are monopolized or scheduling priorities skew, without necessarily forming a deadlock cycle. Submitting an async task onto the very same fixed-size Executor whose calling worker blocks waiting for that task's result can cause thread-starvation deadlock.

### 16.3. When All Workers Wait on One HTTP API

Never expand Tomcat's thread pool indefinitely when a remote API has a small concurrency limit. Cap outbound calls, apply bulkheads/semaphores, timeouts, circuit breakers, bounded queues, and proper async design. Where graceful degradation is valid, return a designed fallback rather than hanging until proxy timeout.

## 17. CPU, I/O, Thread, and Connection Pool Decision Tree

~~~mermaid
flowchart TD
    S[Latency or errors increase] --> Q{Is traffic reaching Tomcat?}
    Q -->|No| P[Inspect LB, TCP, TLS, Connector acceptance]
    Q -->|Yes| C{Process CPU saturates quota?}
    C -->|Yes| CP[Profile CPU, GC and throttling]
    C -->|No| T{Tomcat workers busy near effective max?}
    T -->|No| O[Inspect proxy waits, downstream async work, locks and network]
    T -->|Yes| J{JDBC or outbound pool borrow waits?}
    J -->|Yes| D{Slow query or connection held long?}
    D -->|Yes| DB[Investigate DB/remote latency and leaks]
    D -->|No| POOL[Validate pool size against downstream capacity]
    J -->|No| W[Thread dumps, locks, socket I/O and request traces]
~~~

This condensed tree guides data collection; **it does not replace checking for concurrent bottlenecks**. CPU can be high *and* the JDBC pool exhausted simultaneously—one starting first and the other following.

### 17.1. Hypothesis Validation Principle

A strong hypothesis has three elements:

1. **Measurable observation:** "90% of workers are waiting on pool borrow, and acquire p99 rose."
2. **Causal mechanism:** "20 JDBC connections are held by SQL locks, preventing workers from borrowing."
3. **Safe verification test:** "DB lock-wait metrics rose before pool waits; after fixing the lock in staging, acquire time dropped."

Avoid untestable claims like "Tomcat is slow because the VM is weak" or "the pool needs to be bigger" without supporting evidence.

### 17.2. Observation – Additional Evidence – What Not to Do

| Symptom | Additional data to collect | Do not do immediately |
|---|---|---|
| Container CPU at 100% | Throttling, thread CPU, JFR, GC | Raise `maxThreads` |
| Busy workers near max | Thread dumps, pool waits, downstream traces | Raise `maxThreads` before checking waits |
| JDBC active/max = 100% | Borrow waits, transactions, DB sessions, leaks | Raise `maxTotal` unconditionally |
| High DB query p99 | Slow queries, lock waits, indexes/query plans | Merely raise Tomcat timeouts |
| High socket read wait | Network RTT/loss, downstream server status | Blame CPU because state is `RUNNABLE` |
| 504s at proxy | Error origin, upstream timings, app work | Merely raise proxy timeout |
| Low RPS, high latency | Load profile, LB routing, saturation/queues | Conclude the service has no load |
| High GC pauses | Allocation rate, heap/GC events, memory limits | Raise heap without measuring |
| High connections, idle workers | Keep-alive, h2/WebSockets, idle sockets | Raise threads/DB pool |
| High 5xx under retries | Retry counts, idempotency, downstream errors | Increase retry attempts |

## 18. Realistic Example: A Slow Database Makes Tomcat Look Thread-Bottlenecked

Suppose a service runs with:

~~~text
Tomcat worker maxThreads = 200
JDBC DBCP2 maxTotal      = 20
Normal DB query duration = 30 ms
Traffic target           = 150 req/s
~~~

When a missing index or lock-holding transaction stretches query duration to ~`1 second`, connections stay checked out longer and the JDBC pool hits `maxTotal=20`. Tomcat still has threads, yet incoming requests cannot acquire connections, so `currentThreadsBusy` gradually climbs toward 200.

Observed symptoms:

~~~text
Tomcat CPU           = 25% of quota
Tomcat busy workers  = 198 / 200
JDBC active          = 20 / 20
JDBC idle            = 0
JDBC borrow wait p99 = 3000 ms
DB lock wait         = high
Proxy 504            = increasing
~~~

**Provisional conclusion:** not Java CPU-bound. Worker saturation resulted from JDBC pool exhaustion, which resulted from SQL/DB locks. Confirm via DB queries/locks and request traces.

**Do not:** immediately raise Tomcat `maxThreads` to 600 and `maxTotal` to 120. Those edits let more concurrent transactions fight over locks/DB resources, triggering a cascade.

**Do:** fix the lock/query in the database, shorten transactions, enforce statement timeouts and bounded borrow waits, cap concurrency temporarily if needed, review retry budgets, and adjust pool sizes only after load-tested evidence.

## 19. Three Similar Symptoms Requiring Different Fixes

### 19.1. Case A: Heavy CPU Computation

Simulated state:

~~~text
Container CPU limit     = 2 CPUs
Container CPU usage     = approximately 2 CPUs
CPU throttling          = increasing
Tomcat busy workers     = 140/200
JDBC active/max         = 4/30
DB query p95            = stable
JFR top CPU method      = ReportSerializer.writeLargeJson
~~~

The issue is not the JDBC pool. Generating large reports consumes heavy CPU; hitting the CPU limit stretches wall time and builds backlogs. Remediation:

1. Profile serialization/allocations/GC and confirm per-report CPU cost.
2. Bound report size, apply pagination/streaming, and tune batching/buffers.
3. Cache precomputed results where data consistency allows.
4. Cap concurrency of heavy CPU-bound tasks.
5. Increase CPU quota/replicas after benchmarking; watch DB pressure after scaling out.

Adding many more workers only makes more OS threads contend for 2 CPUs without raising throughput.

### 19.2. Case B: Tomcat Workers Exhausted by Outbound HTTP

Simulated state:

~~~text
CPU process                  = 20%
Tomcat busy workers          = 195/200
JDBC active/max              = 3/30
Outgoing HTTP pool leased    = 50/50
Outgoing HTTP pool pending   = 145
Remote API p99               = 2.5 s
~~~

This indicates an **HTTP client connection pool** bottleneck or slow remote API. To identify which came first, measure HTTP pool acquire wait vs. response time after acquiring a connection. If remote API p99 spiked first, enlarging the HTTP pool can overload the remote API further.

Controls include bounded concurrency, request deadlines, timeouts, circuit breakers, cached/degraded responses, and upstream optimization. A Tomcat worker waiting on an HTTP client still ties up a thread in synchronous code even when CPU is idle.

### 19.3. Case C: Connection Slots Exhausted While Worker Threads Sit Idle

Simulated state:

~~~text
Tomcat connections          = near maxConnections
Tomcat busy worker threads  = 15/200
JDBC pool active            = 2/30
Many idle keep-alive or long-lived connections
New connections have high connect latency
~~~

This is not thread or DB pool exhaustion. Inspect keep-alive, WebSockets, HTTP/2 streams, reverse-proxy backend pooling, and connection lifecycles. Raising `maxThreads` neither raises `maxConnections` nor reduces idle sockets.

Before raising `maxConnections`, evaluate file descriptor limits, memory/socket buffers, CPU/network capacity, proxy/client timeouts, and slow-client protections. Never raise it just to "allow more connections" if the real bug is a connection leak.

### 19.4. Case D: A `synchronized` Block Bottlenecks the Entire App

~~~text
CPU process            = 35%
JDBC active            = 5/40
Tomcat busy workers    = 190/200
Thread dump            = many BLOCKED on one monitor
Owner thread           = waiting for remote API inside synchronized block
~~~

Raising either Tomcat or JDBC pools fixes nothing for lock contention. Shrink critical sections, keep slow I/O outside locks, evaluate immutable data/concurrent structures, and re-measure lock contention afterward.

## 20. Measuring Connection Acquire Time Separately from Usage Time

In Java applications, adding **per-phase timers** cleanly separates pool acquisition from SQL execution.

### 20.1. Example Repository Timing Two Phases

~~~java
package com.example.orders;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.concurrent.TimeUnit;
import javax.sql.DataSource;

public final class OrderRepository {
    private final DataSource dataSource;

    public OrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public long countOpenOrders() throws SQLException {
        long acquireStart = System.nanoTime();

        try (Connection connection = dataSource.getConnection()) {
            long acquireEnd = System.nanoTime();

            String sql = "SELECT COUNT(*) FROM orders WHERE status = ?";
            long sqlStart = System.nanoTime();

            try (PreparedStatement statement =
                         connection.prepareStatement(sql)) {
                statement.setString(1, "OPEN");
                statement.setQueryTimeout(2);

                try (ResultSet results = statement.executeQuery()) {
                    results.next();
                    long result = results.getLong(1);

                    long sqlEnd = System.nanoTime();
                    recordTiming("db.acquire.ms",
                            elapsedMs(acquireStart, acquireEnd));
                    recordTiming("db.query_and_fetch.ms",
                            elapsedMs(sqlStart, sqlEnd));
                    return result;
                }
            }
        }
    }

    private static long elapsedMs(long start, long end) {
        return TimeUnit.NANOSECONDS.toMillis(end - start);
    }

    private static void recordTiming(String name, long millis) {
        // Illustrative only: replace with MeterRegistry/metrics client.
        // Do not log every sample to stdout in production.
    }
}
~~~

The code clearly marks **before/after `getConnection()`** and before/after SQL + fetch. However, because metric recording runs only after `executeQuery()` succeeds, **failures and timeouts go unmeasured**. Production instrumentation must use `finally` or timer samples around each phase with safe outcome/error labels, ensuring telemetry neither throws exceptions nor extends transactions.

An improved version should:

- Track acquire successes, failures, and timeouts separately.
- Record durations even when `getConnection()` or SQL throws an exception.
- Never put SQL parameters or user IDs into metric labels.
- Use histograms/timers with SLO-aligned buckets.
- Close connections on every code path.

### 20.2. Why Not Use `System.currentTimeMillis()`?

For **elapsed durations**, `System.nanoTime()` is monotonic; wall-clock `currentTimeMillis()` can jump due to NTP or clock adjustments. Convert elapsed nanos to milliseconds when emitting metrics.

Never send raw `nanoTime()` across hosts in distributed traces, as each JVM's origin point is process-local and meaningless across machines.

### 20.3. Low-Cardinality Metric Design

~~~text
db_pool_acquire_duration_seconds{pool="orders-read"} histogram
db_query_duration_seconds{statement="orders.count_open"} histogram
http_server_request_duration_seconds{route="orders.list",method="GET"} histogram
tomcat_executor_busy_threads{connector="http-nio-8080"} gauge
~~~

These are **illustrative metric names**, not fixed metrics automatically exposed by Tomcat. Labels like `route`, `statement`, and `pool` should come from bounded app-defined sets. Never put raw URLs, parameterized SQL statements, emails, request IDs, or `JSESSIONID` in metric labels—they leak sensitive data and cause time-series cardinality explosions.

### 20.4. Using Tracing to Explain a Single Request

A trace can show:

~~~text
HTTP GET /orders/{id}      1200 ms
 ├── auth and routing        15 ms
 ├── DataSource acquire     850 ms
 ├── SQL SELECT             250 ms
 └── response serialize     85 ms
~~~

These durations are simulated; for sequential steps, they roughly sum to the end-to-end span. When spans overlap or run in parallel, **do not sum all span durations** as total latency. Tracing must also strip raw URLs, `Authorization` headers, SQL parameters, and credential-bearing exception messages.

## 21. Tuning Resources in a Sound Order

Treat tuning as **hypothesis testing**, not "turning knobs higher for speed".

### 21.1. When Confirmed CPU-Bound

Suggested order:

1. Check CPU quota/core utilization, GC, and JFR hot methods.
2. Eliminate unnecessary CPU work: algorithms, JSON payload size, compression/repeated parsing, logging.
3. Add caching or precomputation where consistency and privacy permit.
4. Cap concurrency of CPU-heavy jobs.
5. Add CPU capacity/replicas once code is reasonably optimized and downstreams have headroom.
6. Load-test to confirm higher throughput, lower p99/errors, and no new DB bottleneck.

### 21.2. When Confirmed I/O-Bound

1. Separate disk, DB, network, and downstream API phases.
2. Investigate specific endpoints/queries and upstream health.
3. Reduce round trips via batching/pagination, smaller payloads, and better query latency/locks.
4. Add proper timeouts and bounded concurrency.
5. Evaluate async/non-blocking for appropriate I/O tasks without treating it as extra downstream capacity.
6. Re-measure tail latency and in-flight connection/request counts.

### 21.3. When Confirmed Thread-Pool-Bottlenecked

1. Confirm whether the Connector uses a shared Executor; measure effective pool size.
2. Inspect busy workers, queueing, CPU quota, and thread dumps.
3. Fix whatever holds threads long: DB/HTTP waits, `synchronized` locks, blocking file writes, CPU hotspots.
4. Consider adjusting `maxThreads`/Executor queue/bulkheads when downstreams and CPU have headroom.
5. Avoid uncontrolled large thread counts; measure thread-stack memory, context switching, and throughput.
6. Compare error rates and p99 under identical workloads.

### 21.4. When Confirmed Connection-Pool-Bottlenecked

1. Measure active/idle/waiters/borrow timeouts on the **right pool**.
2. Separate leaks, slow SQL, remote connection creation failures, and undersized pools.
3. Fix resource cleanup and transaction durations before expanding the pool.
4. Check database/session limits, Tomcat node count, and all other connecting pools.
5. Set caps, pending queues, and borrow timeouts to fit DB capacity; apply backpressure instead of opening unlimited connections.
6. If expanding the pool, step up gradually while monitoring DB latency, lock waits, CPU, and p99 across nodes.

### 21.5. Do Not Change Too Many Variables at Once

For example, changing all of these together:

~~~text
maxThreads 200 -> 600
DBCP maxTotal 20 -> 100
Proxy timeout 2s -> 20s
Replica count 3 -> 6
~~~

makes it impossible to know which knob improved or hurt performance. Make controlled edits with **baseline, hypothesis, predicted effect, metrics, and rollback** per step. During urgent incident mitigation, multiple emergency changes may be needed, but log them and analyze root cause afterward.

## 22. Designing Load Tests That Do Not Mislead You

A sound test requires a representative workload and explicit boundaries.

### 22.1. Decisions to Make Upfront

- Client/user counts and request mix (GET, POST, uploads, streaming).
- Response payload sizes and cache hit/miss ratios.
- HTTP/1.1 keep-alive vs. HTTP/2 multiplexing.
- Read/write ratios, database transaction mix, and test dataset.
- CPU/memory quotas, JVM/GC settings, and Tomcat replica count.
- Downstream DB/API capacity and configured timeouts.
- Adequate warm-up for JIT, classloading, pool initialization, and caches.
- Ensuring the load generator itself is not bottlenecked.

Never use an endpoint returning an in-memory `OK` string to predict the capacity of an API hitting databases and remote services; that skips every real bottleneck.

### 22.2. Staged Testing

~~~mermaid
flowchart TD
    B[Baseline under low load] --> W[Warm-up and stable traffic]
    W --> S[Gradually increase request rate]
    S --> O[Observe CPU, I/O, threads and pools]
    O --> K{SLO breached or saturation?}
    K -->|No| S
    K -->|Yes| F[Freeze load and capture diagnostics]
    F --> H[Form root-cause hypothesis]
    H --> C[Change one controlled parameter]
    C --> R[Repeat same representative test]
    R --> D[Compare before and after]
~~~

Define test abort thresholds for p99, error rate, CPU/DB headroom, and adjacent staging systems. Never run stress/load tests in production or shared infrastructure without authorization and capacity isolation.

### 22.3. Open-Loop vs. Closed-Loop Load

- **Closed-loop:** each simulated client typically waits for a response before sending the next request. When latency rises, request generation slows down, potentially **hiding** overload.
- **Open-loop:** the generator issues requests at a scheduled rate, making queueing easy to spot when the system falls behind, though safeguards are needed to avoid unintended flooding.

Record **achieved request rate**, arrival rate, completion rate, and errors. If the tool only manages 100 RPS against a 500 RPS target because the generator saturated, you cannot claim Tomcat "maxes out at 100 RPS".

### 22.4. Coordinated Omission and Tail Latency

Some benchmarking tools skip counting intervals when requests should have been sent while the client stalled, producing overly optimistic latency histograms. Choose load-testing tools/designs that account for this and measure from the client side **with proper arrival schedules**, not just server handler duration.

Tuning success must show up in **end-to-end** p95/p99, throughput, and error rates, not just a drop in an internal timer.

### 22.5. Keep Data and State Stable

Write-heavy tests accumulate rows in the database, altering index/lock/cache behavior across runs. Use consistent datasets, isolation, and cleanup strategies. For session-heavy workloads, watch for sticky-session skew so node comparisons stay valid.

## 23. Hands-On Diagnostics Across the Four Bottleneck Types

These exercises run in **authorized staging/lab Tomcat** with synthetic data and isolated resources. Never intentionally exhaust CPU, database connections, file descriptors, or networks in production. Enforce clear time limits, load caps, and abort thresholds.

### Exercise 1: CPU-Bound Servlet

Create a lab servlet running bounded arithmetic instead of database queries:

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/lab/cpu")
public class CpuLabServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        long result = 0;
        // Lab only with a fixed iteration bound.
        for (int i = 1; i <= 100_000; i++) {
            result += (i * 37L) % 97L;
        }

        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().println(result);
    }
}
~~~

Experiment:

1. Run at low traffic; record baseline p95 latency and process CPU.
2. Step up load **in small increments**, comparing CPU usage against CPU quota.
3. Observe whether throughput plateaus and when p99 rises.
4. Capture JFR CPU samples in the lab and locate `CpuLabServlet.doGet` or the corresponding hot method.
5. Lower iterations (controlled workload reduction) and re-measure.

This is a toy workload to demonstrate relationships, not an absolute JVM benchmark. JIT may optimize the loop and CPU profiles vary across builds/JDKs; adjust lab iterations if needed, **never using an infinite loop**.

**Question:** Once CPU hits its quota, does raising `maxThreads` improve throughput? Why can context switching increase?

### Exercise 2: Blocking I/O with Low CPU

In the lab, use a mock downstream with a bounded delay (e.g., 300 ms) and a synchronous Servlet calling it over an HTTP client. Never put `Thread.sleep` in production to simulate faults. Record:

~~~text
Tomcat CPU
Tomcat currentThreadsBusy
Outgoing HTTP acquire time
Outgoing HTTP response time
End-to-end p95/p99
~~~

As concurrent clients increase, watch busy workers climb even while CPU stays low. If the HTTP client pool has its own cap, measure connection borrow wait to separate an **HTTP-client pool bottleneck** from mock-server delay.

**Question:** Does Servlet async reduce worker occupancy if the outbound HTTP call still uses a blocking library on a separate Executor with a small cap?

### Exercise 3: Bounded JDBC Pool Exhaustion

On a lab database, set DBCP 2 `maxTotal=2` and `maxWaitMillis=1500` without heavy load. Open two lab transactions holding connections temporarily under a bounded test deadline, then attempt to borrow a third connection:

~~~text
Pool maxTotal       = 2
Pool active         = 2
Pool idle           = 0
Third borrow        = waits / times out if no connection returns
~~~

Observe `getConnection()` duration and the timeout message. Then close one connection via `finally`/try-with-resources and confirm the third borrow succeeds.

**Question:** Must CPU be high when `maxTotal` hits its ceiling? Which workers wait, and how do they appear in a thread dump?

### Exercise 4: Slow DB Query While the Pool Grants Connections Fast

In staging, use a small dataset and a SQL query or mock DB response with controlled delay appropriate for the test database. Measure separately:

~~~text
db.acquire.ms
db.query_and_fetch.ms
db.total.ms
~~~

Compare when the pool still has idle connections against when multiple slow queries exhaust the pool. Watch DB lock-wait/cancellation and cleanup behavior. Never run table locks or long sleeps against a shared database.

**Question:** When does query latency rise relative to pool borrow wait and `currentThreadsBusy`?

### Exercise 5: Safe Thread-Pool Saturation Model

In an isolated lab Tomcat, set a small internal Executor/Connector `maxThreads` with a bounded-delay workload, then send requests at moderately increasing concurrency. Observe:

| Metric | Under low load | At cap |
|---|---|---|
| `currentThreadsBusy` | Below limit | Near limit |
| Request latency | Stable | Rises due to queueing |
| CPU | Workload-dependent | Not necessarily high |
| DB pool active | Workload-dependent | May stay low |
| Error rate | Near 0 | Timeouts/rejections may appear |

Do not assume `currentThreadsBusy` captures all queueing when using an async or virtual-thread Executor design; identify the Executor topology under test.

**Question:** When worker saturation occurs, do thread dumps show workers burning CPU, waiting on sockets, or `BLOCKED` on locks?

### Exercise 6: High Connection Count with Low Worker Count

Use a keep-alive client in staging to open an approved number of HTTP connections, send minimal requests, and leave them idle. Measure connection count vs. busy worker threads.

**Expected:** TCP connection count can climb while busy workers remain low. With HTTP/2, compare one connection carrying many request streams to see the further distinction.

**Question:** Why is TCP connection count not the number of simultaneous Servlet requests?

### Exercise 7: JFR and Multiple Thread Snapshots

In the lab, start a short JFR recording, capture three thread dumps during a steady workload window, and measure process/thread CPU over the same interval. Classify:

- CPU samples inside computational code.
- Stacks waiting on the JDBC pool.
- Stacks reading from the network.
- Stacks `BLOCKED` on a monitor.
- Idle executor workers waiting on their task queue.

Never treat every `WAITING` thread as a bottleneck; idle workers waiting for work are healthy.

### Exercise 8: Cluster-Wide Capacity Calculation

Suppose:

~~~text
Number of Tomcat instances = 5
DBCP maxTotal per instance = 30
Other services DB budget   = 40
Admin/migration reserve    = 10
~~~

Maximum connections requested if all five pools fill is `5 × 30 = 150`. Including other services and the reserve yields an assumed budget of `200`.

Test changing `maxTotal` to 60: potential connections jump to `300` for Tomcat alone, excluding other services. If the database cannot sustain that concurrency, enlarging the pool can overload the DB even as Tomcat borrow timeouts vanish.

**Question:** When rolling/blue-green deployments temporarily add extra nodes during transition, how must the connection budget change?

### Exercise 9: Testing Timeout Budgets

Against a staging mock downstream, configure a bounded response delay. Set proxy timeout, Servlet async timeout (if used), HTTP client read timeout, JDBC query timeout, and pool acquire timeout to enforce one clear request deadline. Record which layer's timeout triggers.

**Question:** If the proxy times out first while SQL keeps running, how much longer can the system waste resources?

### Exercise 10: Cause-and-Effect Report

For each exercise, record:

~~~text
Hypothesis:
  "Application slow because JDBC pool borrow wait rises."

Evidence:
  "Pool active=max, waiters > 0, getConnection p99 high,
   SQL execution p99 stable, Tomcat CPU low."

Change:
  "Fixed connection leak and shortened transaction duration."

Validation:
  "Under same load, acquire p99 down, errors down,
   database CPU/locks stable, no new thread saturation."
~~~

An experiment is useful only when **before/after** states are known and major confounders are ruled out.

## 24. Production Runbook: Isolating Bottlenecks Without Causing Further Outages

### 24.1. First Minutes: Stabilize and Scope

1. Identify affected users/routes/tenants, service, and environment.
2. Record start time, breached SLOs, RPS, error rate, and p95/p99.
3. Check for recent deploys, traffic spikes, certificate/secret rotations, DB maintenance, or proxy edits.
4. Check nodes: is one node degraded or the entire cluster?
5. Check LB health, active backends, and retries; prevent the load balancer from concentrating traffic onto a few nodes.
6. Preserve baseline metrics/traces; avoid restarting the whole cluster before capturing evidence unless an urgent safety rule demands it.

### 24.2. Triage by Resource

| If you observe | Next priority |
|---|---|
| Full CPU quota / throttling | JFR/CPU profile, GC, hot code, traffic mix |
| Busy threads near max, low CPU | Thread dumps, JDBC/HTTP pool waits, locks |
| JDBC active = max | Borrow wait, DB query duration, connection leaks |
| Rising DB slow queries/locks | DB metrics/locks/indexes, slow transactions |
| Connections near max, idle workers | Keep-alive/idle/long-lived connections, proxies |
| Traffic not reaching Tomcat | LB/proxy/TCP/TLS/Connector acceptance |
| Sudden jump in GC pauses | GC logs, allocation/heap limits, JFR |
| Only one node slow | Thread dump/node config, noisy neighbor, GC, file/network |
| All nodes slow | Shared DB/dependency, load spike, common deployment |

### 24.3. Targeted Mitigation Actions

Subject to permissions and incident procedures:

- Shift traffic away from a degraded node or put it into draining/maintenance if healthy capacity remains.
- Rate-limit or load-shed to stop queue buildup and retry storms.
- Temporarily disable a CPU-heavy route/job via a pre-built feature flag.
- Trip circuit breakers or switch to degraded mode for a failing dependency.
- Roll back a recent deployment if evidence supports it and schema/state rollback is safe.
- Scale capacity if resources are genuinely exhausted and downstreams have headroom.

Never change `maxThreads`/`maxTotal` across all nodes at once before understanding root cause. Editing `server.xml` may require restarts that reduce capacity right when the system is under heavy load.

### 24.4. After Stabilization

1. Compare pre/post latency, errors, RPS, and saturation metrics.
2. Confirm root cause via timeline: did CPU/DB/I/O shift first or pools/threads?
3. Tune thresholds, dashboards, and alerts: busy workers, pool waits, DB locks, CPU throttling.
4. Add bounded timeouts, concurrency limits, connection cleanup, and SLO tests.
5. Document incident hypothesis, evidence, fix, and rollback criteria.
6. Add a staging regression load test to prevent similar misconfigurations.

## 25. Dangerous Misconceptions

**"Low CPU means Tomcat is idle."** False. Threads may be blocked waiting on JDBC pools, HTTP APIs, locks, or slow clients; low CPU is typical during I/O bottlenecks.

**"A `RUNNABLE` thread is burning CPU."** Not necessarily. The JVM can show `RUNNABLE` during native socket I/O; verify with per-thread CPU deltas/JFR.

**"Raising `maxThreads` always increases RPS."** No. CPU, JDBC pools, and downstreams may lack headroom; extra threads add context switching and queueing.

**"`maxConnections = maxThreads`."** False. HTTP keep-alive and HTTP/2 allow connections/streams independent of worker counts; size both limits separately.

**"`acceptCount` is the queue for Servlet requests."** False. It relates to socket connection acceptance/backlog per Connector/OS.

**"A full JDBC pool means raise `maxTotal`."** No. It may stem from slow SQL, locks, connection leaks, or DB connection creation failures.

**"Slow DB queries and slow pool borrows are the same metric."** No. `getConnection()` acquire wait happens in the pool before SQL runs; SQL execution happens afterward.

**"Connector `connectionTimeout` is a query timeout."** False. Similar name, completely different layer and purpose.

**"Using NIO means Servlets never hold threads while waiting on DB."** False. NIO socket handling does not turn JDBC drivers or synchronous frameworks into non-blocking I/O.

**"Adding virtual threads cures DB connection pool exhaustion."** No. Where a Tomcat/JDK version supports virtual threads, they reduce wait overhead for compatible blocking work, **but never increase DB connection counts or DB throughput**. Semaphores/pools and bounded concurrency are still required, along with auditing pinning and driver support by JDK/version.

**"Multiple HTTP/2 streams use only one worker."** False. Streams can be processed concurrently depending on worker/async models and HTTP/2 settings.

**"Many `WAITING` threads mean a deadlock."** False. Idle pool workers normally wait on their queue; deadlocks require evidence of cyclical lock ownership.

**"Process CPU is only 25%, so CPU is not bottlenecked."** Can be false if a single thread pegs one core, or if CPU quota vs. host metrics are read at the wrong scope.

**"Increasing timeouts optimizes performance."** No. It may hide timeout errors while extending request lifetimes, queues, and resource consumption; fix service time/saturation instead.

**"Increasing retries makes systems more resilient."** It can trigger retry storms and duplicate writes. Use retry budgets, idempotency, and deadlines.

**"Cluster p99 equals the average of each node's p99."** False. Quantiles must be computed from properly merged distributions/histograms.

**"Load tests returning 200 prove the system handles load."** Insufficient. You need a representative workload, tail latency, error budgets, saturation metrics, and DB/headroom checks.

## 26. Operations and Optimization Checklist

- [ ] Distinguished whether traffic stalls at the proxy or inside Tomcat; know exact hop to measure.
- [ ] Recorded baseline RPS, p50/p95/p99, error rate, and in-flight requests before tuning.
- [ ] Measured CPU against process/container quota rather than raw host CPU; tracking CPU throttling.
- [ ] Have GC pause/allocation metrics and alerts for abnormal memory pressure.
- [ ] Know whether the Connector uses an internal pool or shared Executor; read effective thread limit.
- [ ] Tracking `currentThreadsBusy`, thread count, connection count, and task queue where available.
- [ ] Never conflating TCP connections, HTTP/2 streams, workers, and JDBC connections.
- [ ] Verified actual JMX MBean/metric names for your Tomcat version instead of hardcoding guesses.
- [ ] Measuring JDBC active/idle/max, borrow wait, borrow timeouts, and connection creation errors.
- [ ] Measuring outgoing HTTP client pools separately rather than watching DBCP alone.
- [ ] Separated SQL query time, lock waits, DB connection creation, and JDBC pool acquisition.
- [ ] Approved thread dump/JFR workflow with sensitive-data protection on artifacts.
- [ ] Interpreting Java `Thread.State` alongside call stacks and per-thread CPU deltas.
- [ ] Not raising `maxThreads` before knowing what workers are waiting on.
- [ ] Not raising `maxTotal` before ruling out slow SQL, leaks, and DB capacity limits.
- [ ] Designed query/transaction/borrow/connect/proxy timeout budgets independently.
- [ ] Closing connections with try-with-resources on all success/error/timeout paths.
- [ ] Avoiding holding JDBC connections while waiting on remote HTTP services whenever possible.
- [ ] Enforced bounded concurrency, queues, retry budgets, and circuit breakers for dependencies.
- [ ] Evaluated impact of GC, synchronous logging I/O, CPU hotspots, and lock contention.
- [ ] Metric labels use route templates/statement IDs, never raw URLs or PII.
- [ ] Load tests reflect representative workloads, warm-up, host/container quotas, and data state.
- [ ] Load generator is not the bottleneck; measuring both arrival rate and achieved throughput.
- [ ] Have load-test abort thresholds and rollback plans for all production changes.
- [ ] Calculated DB connection budgets across all replicas/pools, including rollout overlaps.
- [ ] Have a timeline comparison table separating root causes from cascading bottlenecks.
- [ ] After tuning, compared **end-to-end SLOs**, error rates, and multi-layer saturation.

## 27. Key Takeaways

A **CPU bottleneck** happens when CPU execution or quota is the limit; measure real CPU consumption and hot methods/GC. An **I/O bottleneck** happens when requests wait on disk, databases, networks, or external services; CPU can remain low even with very high latency. A **thread pool bottleneck** occurs when Tomcat runs out of workers or dispatch capacity; it is often downstream of slow CPU, I/O, or locks. A **connection pool bottleneck** occurs when JDBC/outbound clients cannot supply connections fast enough; causes include undersized caps, leaks, slow transactions, or exhausted downstream capacity.

When metrics degrade together, ask **"what degraded first?"**: DB query latency, acquire wait, worker occupancy, CPU throttling, or proxy timeouts. Correlate same-window metrics, JMX, JFR/thread dumps, DB locks/slow queries, and tracing. Adjust `maxThreads`, `maxConnections`, `maxTotal`, timeouts, or CPU/replicas only from a testable hypothesis.

Effective tuning **shortens resource hold times and bounds concurrency to real capacity**, rather than lifting every limit. Re-check p95/p99, errors, database pressure, and throughput after every change to avoid pushing bottlenecks from Tomcat into the database or reverse proxy.

## References

- [Apache Tomcat – The HTTP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html): `maxThreads`, `maxConnections`, `acceptCount`, and Connector lifecycle.
- [Apache Tomcat – The Executor Component](https://tomcat.apache.org/tomcat-11.0-doc/config/executor.html): internal/shared Executors, workers, queues, and thread limits.
- [Apache Tomcat – JNDI DataSource HOW-TO](https://tomcat.apache.org/tomcat-11.0-doc/jndi-datasource-examples-howto.html): DataSources and JDBC connection pooling.
- [Apache Tomcat – JDBC Connection Pool](https://tomcat.apache.org/tomcat-11.0-doc/jdbc-pool.html): pool factories, `maxActive`, `maxWait`, validation, and metrics.
- [Apache Tomcat – HTTP/2 Upgrade Protocol](https://tomcat.apache.org/tomcat-11.0-doc/config/http2.html): stream concurrency and HTTP/2 connection behavior.
- [Apache Commons DBCP 2 – Configuration](https://commons.apache.org/proper/commons-dbcp/configuration.html): `maxTotal`, `maxWaitMillis`, abandoned connections, and validation.
- [Oracle Java – JDK Flight Recorder and JFR](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder.html): events/profiling and recording.
- [Oracle Java – jcmd tool](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): thread, JFR, and JVM diagnostic commands.
- [Java Thread.State API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.State.html): `RUNNABLE`, `BLOCKED`, `WAITING`, and `TIMED_WAITING`.
- [HikariCP configuration](https://github.com/brettwooldridge/HikariCP): `maximumPoolSize`, `connectionTimeout`, and pool metrics.
- [Google SRE Book – Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/): latency, traffic, errors, and saturation.

These command/config examples target modern Tomcat, JDK, and Linux tools; JMX attributes, thread configuration, HTTP/2, virtual threads, pool factories, and timeout semantics vary across **Tomcat 9/10.1/11, JDKs, Connectors, and frameworks**. Verify against your exact running version and never run load tests or collect sensitive data in production outside approved procedures.
