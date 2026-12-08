# Choosing Connection and Queue Limits Based on Real Capacity

When Apache Tomcat faces high traffic, a common reaction is to raise `maxThreads`, `maxConnections`, or `acceptCount` until rejected requests disappear. This approach is dangerous: each parameter bounds **a different resource or queue**, and a larger queue can simply make requests wait longer before timing out if the real bottleneck is CPU, the database, or an external service.

In production Java web systems, **real capacity** is the amount of work the **entire chain** (load balancer → Tomcat Connector/Executor → Servlet → JDBC pool → database/downstream) can process within acceptable latency, error rates, and resource usage. A Connector holding 10,000 sockets does not mean the JVM is processing 10,000 requests concurrently. A pool of 400 threads does not mean the database executes 400 transactions effectively.

This lesson explains how to **measure first, budget resources, pick limits, load-test, and verify** on Tomcat; distinguish OS TCP backlogs from Executor task queues and JDBC connection wait queues; and handle overload cleanly rather than accumulating unbounded latency. Examples illustrate methodology only and are **not default optimal values for every application**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish open sockets, in-flight requests, worker threads, and queued requests.
2. Explain the roles of `maxConnections`, `acceptCount`, `maxThreads`, and `Executor.maxQueueSize`.
3. Understand why HTTP keep-alive, HTTP/2, WebSocket, and Servlet async break the intuition of "one connection = one request = one thread".
4. Use the traffic–processing-time–concurrency relationship (Little's Law) to estimate initial load levels.
5. Size capacity against CPU, JDBC pools, databases, memory, deadlines, and tail latency.
6. Identify where to place admission limits and bounded queues to protect downstreams.
7. Read JMX, log, and proxy metrics to identify which layer is bottlenecked.
8. Design controlled load tests covering ramp, steady state, burst, soak, and failure injection.
9. Plan rollouts, autoscaling, canaries, and rollbacks for Tomcat configurations.
10. Avoid anti-patterns: raising all limits blindly, infinite retries, or copying "standard" numbers without measurement.

## 2. The Queue Chain of an HTTP Request

A request may pass through several "gates" before running Servlet logic.

```mermaid
flowchart LR
    C[Client] --> L[CDN / Load Balancer]
    L --> B[OS TCP listen backlog]
    B --> K[Tomcat Connector: open connections]
    K --> Q[Executor task queue]
    Q --> W[Worker thread / Servlet]
    W --> J[JDBC pool wait queue]
    J --> D[(Database)]
    W --> S[Downstream API]
```

Each layer has its own limit and waiting behavior:

| Layer | Resource / queue | Control example |
|---|---|---|
| Client/proxy | In-flight requests, retries, and timeouts | Proxy/LB concurrency, rate limits, upstream timeouts |
| Kernel TCP | Connections waiting to be accepted or finish handshake/processing | Listen backlog; `acceptCount` is passed by Tomcat to the OS |
| Connector | Connections kept/accepted by Tomcat | Connector `maxConnections` |
| Executor/worker | Concurrent Java execution tasks | `maxThreads`; shared `Executor` |
| Executor queue | Tasks waiting for a free worker | `maxQueueSize` if supported by Executor |
| JDBC pool | Requests waiting for a database connection | `maxTotal`/`maxActive`/`maximumPoolSize` and borrow timeout |
| Database | Transactions/SQL, locks, I/O | DB connection quota, CPU, statement/transaction timeouts |

**Do not sum the capacities across layers to estimate "total processing capacity".** Queues cannot increase throughput once downstream serving resources hit their limit.

## 3. Four Quantities to Measure Separately

| Quantity | Question answered | Unit |
|---|---|---|
| **Open connections** | How many network connections is Tomcat currently holding? | Connections |
| **In-flight requests** | How many requests are being processed / not yet completed? | Requests |
| **Busy worker threads** | How many workers are actively executing tasks? | Threads |
| **Queued tasks** | How many tasks have been accepted without an available worker yet? | Tasks |

These four numbers stay close only in simple blocking HTTP/1.1 models. With HTTP/1.1 keep-alive, an idle socket occupies a connection slot without occupying a worker. With async/nonblocking Servlets, a request can stay alive without holding a worker the whole time. With HTTP/2, many streams/requests share **one connection**. With WebSockets, one connection stays open for hours while message processing varies over time.

Therefore, **never treat `maxConnections` as max concurrent requests** or `maxThreads` as max users.

## 4. `maxConnections`: Connector Connection Limit

In many Tomcat HTTP Connectors, `maxConnections` caps how many connections the Connector accepts and manages concurrently per implementation semantics. For example:

```xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           maxConnections="2000" />
```

When the Connector reaches its applied connection limit, Tomcat can pause accepting additional connections at the application layer; incoming connections may wait in the OS backlog within limits or be refused/timed out depending on conditions.

**Key points:**

- `maxConnections=2000` does not mean 2,000 requests are using workers.
- Idle keep-alive connections still consume connection slots.
- WebSocket and HTTP/2 connections behave differently from HTTP/1.1; measure for your actual protocol and Connector version.
- Counting and defaults vary by version/protocol/implementation, including NIO/NIO2 and other Connectors.
- If proxies open backend connections across multiple nodes, distinguish **proxy–Tomcat** TCP connections from external client connections.

The right value depends on **measured active/idle connections, memory budget, protocol mix, and request-processing capacity**, not registered user count.

## 5. `acceptCount`: TCP Backlog Is Not a Servlet Queue

`acceptCount` relates to the backlog length Tomcat requests from the OS for the server socket:

```xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           acceptCount="100" />
```

Operationally, the backlog holds **TCP connections waiting to be accepted by the application** within OS mechanics. When Tomcat stops accepting or falls behind, incoming connections wait, time out, or get refused depending on kernel/proxy and load.

**Do not confuse `acceptCount` with:**

- HTTP requests waiting for a Servlet to run.
- `Executor.maxQueueSize` — the Java task queue.
- `maxConnections` — connections managed by Tomcat.
- Incomplete TCP handshakes (SYN backlog, a separate kernel queue).
- Request queues at CDN/Nginx/Ingress.

Actual backlog size can be capped by OS settings such as `net.core.somaxconn` on Linux, and enforcement depends on the platform. Setting `acceptCount=5000` neither guarantees the kernel holds 5,000 pending connections nor guarantees every connection reaches the application.

An overly large backlog sometimes just forces TCP connections to wait longer before client/proxy timeouts hit. Measure **accept latency, connect errors, retries, and tail latency** rather than watching only connection-refused counts.

## 6. `maxThreads`: Worker Execution Capacity

For an HTTP/1.1 Connector using Tomcat's internal thread pool, `maxThreads` is a key cap on workers executing those tasks:

```xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           maxThreads="140"
           minSpareThreads="20" />
```

Yet a busy worker thread might be:

- Executing CPU-bound Java code.
- Waiting for a connection from the JDBC pool.
- Waiting on SQL or database locks.
- Calling a slow downstream API.
- Reading/writing blocking I/O.
- Running Filters, Servlets, Listeners, or framework middleware.

Raising `maxThreads` helps only when workers are genuinely scarce **and downstreams still have capacity**. If the database is slow, 400 workers can create 400 DB-waiting tasks, raising heap and context-switching without raising throughput.

`minSpareThreads` governs spare workers kept per pool mechanics; it is neither a request quota nor a guarantee that "that many threads are always free".

## 7. Shared Executor Can Replace the Connector Thread Pool

Tomcat lets you define an `Executor` under `Service` and share it across Connectors. When a Connector references an Executor, worker settings like `maxThreads` on the Connector may **no longer control the effective limit**.

Example:

```xml
<Service name="Catalina">
    <Executor name="sharedWorkers"
              namePrefix="tomcat-worker-"
              maxThreads="140"
              minSpareThreads="20"
              maxQueueSize="100" />

    <Connector port="8080"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               executor="sharedWorkers"
               maxConnections="2000"
               acceptCount="100" />
</Service>
```

This is an **illustrative partial config**; in a real `server.xml`, `Service` also holds `Engine`/`Host` and other Connectors. Never replace an entire `Service` with a snippet.

Meanings:

- `Executor.maxThreads`: worker cap per the chosen Executor implementation.
- `Executor.maxQueueSize`: task queue cap if supported by that Executor.
- `Connector.maxConnections`: Connector-scoped connection limit.
- `Connector.acceptCount`: TCP-layer backlog.
- If two Connectors share `sharedWorkers`, they compete for workers/queue in the **same Executor** rather than each getting 140 workers.

**Do not set `maxThreads` on a Connector and assume it applies** when `executor="..."` is set. Verify effective configuration, JMX Executor metrics, and load-test behavior.

## 8. Executor Task Queue vs. TCP Backlog

A task may have been accepted by Tomcat without an idle worker yet available. A `StandardThreadExecutor` can maintain a work queue per its pool mechanics. Properties like `maxQueueSize` (where supported) bound the number of **queued tasks**.

Example:

```xml
<Executor name="boundedWorkers"
          namePrefix="bounded-"
          maxThreads="140"
          minSpareThreads="20"
          maxQueueSize="100" />
```

Notes:

- Not every Executor implementation shares the same properties/semantics; `StandardVirtualThreadExecutor` and custom Executors use different concurrency models.
- When the queue fills, rejection behavior, socket closure, or HTTP status responses must be verified for your version/Connector — never assume Tomcat always returns a clean `503`.
- An "unbounded" task queue can make a system **look healthy for a few seconds** while memory and wait times grow catastrophically under sustained bursts.
- A smaller bounded queue surfaces overload earlier, but must be coordinated with timeouts, proxy retries, rate limits, and app response policies.

**Queue limits must derive from a delay budget**, not from picking a big number "just to be safe".

## 9. Do Not Confuse with the JDBC Pool Borrow Queue

The database layer usually has its own queue:

```mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat worker
    participant J as JDBC pool
    participant DB as Database
    C->>T: HTTP request
    T->>J: dataSource.getConnection()
    Note over J: Pool max reached, worker waits
    J-->>T: Connection after delay
    T->>DB: Execute SQL
    DB-->>T: Result
    T-->>C: HTTP response
```

When the JDBC pool is exhausted, workers still look **busy** simply because they wait in `getConnection()`. Tomcat `currentThreadsBusy` climbs, even though concurrent SQL execution stays capped by `maxTotal`/`maxActive`/`maximumPoolSize`.

Example: 140 Tomcat workers, 12 JDBC connections, 50 concurrent DB-needing requests. Most queue **at the JDBC pool**; raising workers to 280 will not let the database run 24 queries concurrently. Instead, waiting requests pile up, stretching response times and triggering client retries.

Set **borrow timeout** to match request deadlines; inspect database CPU/locks and connection usage before raising either thread or JDBC pools.

## 10. HTTP Keep-Alive: Many Sockets, Few Active Requests

HTTP/1.1 typically keeps TCP connections open after responses for reuse. Browsers/proxies may hold many keep-alive connections while sending requests only intermittently.

Example:

```text
Open TCP connections to Tomcat: 1,200
Concurrent requests active:        70
Busy worker threads:               65
```

This alone does not indicate overload. An NIO Connector can manage 1,200 idle/mostly-idle connections without needing 1,200 waiting workers.

Related timeouts/parameters to distinguish:

| Parameter | Role |
|---|---|
| `connectionTimeout` | Time waiting for connection/request in states handled by the Connector |
| `keepAliveTimeout` | Time waiting for the next request on a keep-alive connection per Connector |
| `maxKeepAliveRequests` | Maximum requests on a keep-alive connection before closing per policy |
| `maxConnections` | Connector connection limit |
| Proxy upstream keep-alive | Count/age of connections the proxy keeps open to Tomcat per proxy config |

Too short a keep-alive increases TCP/TLS overhead and connection churn; too long holds idle sockets, increasing socket/FD/memory pressure. Tune using **measured reuse rates, open connections, backend setup cost, and proxy-to-Tomcat timeouts**, rather than copying a second count from another environment.

## 11. HTTP/2 Changes the Connection-to-Request Relationship

With HTTP/2, one TCP/TLS connection can carry **many concurrent request streams**. A server with 500 HTTP/2 connections can experience very different in-flight request volume than 500 HTTP/1.1 connections.

Metrics to measure:

- Physical connection count.
- Concurrent HTTP/2 streams.
- Stream/request concurrency limits per endpoint.
- Request rate and per-stream processing duration.
- Shared Executor and CPU/JDBC saturation.
- Whether the proxy terminates H2 and speaks HTTP/1.1 to Tomcat.

When the public edge uses HTTP/2 while backend Tomcat uses HTTP/1.1, Tomcat `maxConnections` reflects **backend connections**, not client H2 connections. Do not compute server-side H1 connection budgets directly from client-side H2 connection counts.

HTTP/2 settings such as concurrent streams add another limit layer. Verify them for your actual version and protocol rather than assuming NIO Connectors behave identically under H1 and H2.

## 12. WebSockets and Servlet Async Hold Connections Open Longer

WebSockets typically hold connections open long-term. A realtime application node can maintain thousands of WebSocket connections while executing only dozens of message handlers at a time.

Servlet async can likewise keep requests incomplete while freeing workers between processing steps. Therefore:

- Open connections do not equal busy workers.
- Busy workers do not equal incomplete requests/streams/sessions.
- WebSocket connection limits must account for file descriptors, buffers, TLS, and heartbeats.
- WebSocket message rates/buffers/backpressure need dedicated quotas.
- Async request timeouts and application task executors must also be bounded.

When mixing WebSockets and HTTP APIs on the same Connector/node, long-lived connections can eat into connection headroom or memory budgets depending on implementation. Track WebSocket sessions and connection types separately; never inflate `maxConnections` blindly upon seeing many idle sockets while ignoring heap/direct memory.

## 13. CPU Cores, Quotas, and Context Switching

Optimal thread count must fit the workload:

**CPU-bound:** workers beyond usable CPU cores create no extra CPU. Context switching, garbage collection, and contention can reduce throughput.

**I/O-bound:** more workers can help if most time goes to network/DB waits, provided dependencies handle the concurrency and memory suffices.

In containers/Kubernetes, `availableProcessors()` and actual CPU limits/quotas affect behavior. Measure:

- CPU utilization and cgroup/container throttling.
- GC CPU, runnable threads, and context switches.
- Request CPU time versus wall-clock time.
- JDBC/downstream wait time.
- Performance as concurrency steps upward.

**Example:** a pod given 2 vCPUs configured with 500 workers still has only 2 vCPUs of compute. If each request takes 20 ms of CPU, theoretical CPU capacity before overhead is ~100 req/s on 2 CPUs, regardless of thread count. If requests mainly wait on the DB, the math changes; measure the DB as well.

## 14. Memory and File Descriptors Are Hard Limits

Every connection and queued task consumes resources:

- OS file descriptors and kernel socket buffers.
- JVM heap objects representing connections/requests/sessions.
- NIO/TLS direct/native buffers.
- Thread stacks when using many platform threads.
- Queued tasks retaining references to requests, headers, bodies, security context, and trace context.
- Servlet async/WebSocket state and outbound queues.
- Classloader/resources of running WARs/Contexts.

A queue of 10,000 tasks retaining an average of 40 KiB each can hold roughly **390 MiB** before counting other memory. This is only an illustrative model; measure actual cost via heap profiler/JFR/load tests.

An overly large max queue can cause memory pressure, long GC pauses, and even `OutOfMemoryError`. Budget **memory per connection + per queued task + active request state**, plus native memory and GC headroom.

## 15. Real Capacity Is Not a Single RPS Number

**Capacity** depends on load shape and success criteria:

| Load trait | Why it matters |
|---|---|
| Cache-hit GET vs. DB-writing POST | Different CPU/DB and transaction costs |
| 1 KiB JSON vs. 20 MiB upload | Different I/O, memory, and timeouts |
| HTTP keep-alive vs. new connections | Different TCP/TLS overhead and open sockets |
| H1 vs. H2 vs. WebSocket | Different multiplexing and connection lifetimes |
| 50% traffic hitting slow endpoint | Raises tail latency and worker residency |
| Healthy DB vs. DB lock | Different worker/connection hold times |
| Warm JVM vs. fresh start | JIT, class loading, pool warm-up |
| Single pod vs. 20 pods behind LB | Shared DB capacity and connection storms |

Therefore capacity statements require conditions: **for example, "600 req/s for traffic mix X, p95 under 250 ms, errors under 0.5% over 30 minutes, with sufficient DB/CPU headroom"**. Peaking for 10 seconds does not prove production capacity.

## 16. Little's Law: Estimating Initial Concurrency

For a system in relatively steady state, the basic relation holds:

\[
L = \lambda \times W
\]

Where:

- \(L\): average work items **inside the system**.
- \(\lambda\): completed throughput (requests/second).
- \(W\): average time a request spends inside the chosen system boundary (seconds).

Example: 600 requests/s with 150 ms average processing time:

\[
L \approx 600 \times 0{,}150 = 90
\]

That means roughly **90 concurrent requests** on average inside the measured boundary. **Do not jump to `maxThreads=90`:** if `W` is end-to-end latency including proxy queues or async waits, worker hold time differs.

A better estimate for worker concurrency uses **worker occupancy time** (time actually holding a worker per implementation) times throughput. For sync/blocking workloads, worker occupancy tracks wall time closely; for async/H2/WebSockets, it does not.

## 17. Start with the Mean, Decide with p95/p99

Little's Law provides a sanity check on averages, yet a pool can hit burst/tail issues while averages still look fine.

Example:

```text
Average: 600 req/s × 0.150 s = 90 in-flight
During burst: 900 req/s, service time may rise to 0.300 s
=> 270 in-flight by rough estimation in that state.
```

Do not treat this multiplication as full queueing simulation: under overload, completed throughput can **diverge from offered load** and wait times grow nonlinearly. Load-test to find the **knee point** — where raising concurrency stops raising throughput while p95/p99, errors, and queues climb.

Key observations:

- Arrival rate differs from completed throughput when queueing/dropping/retrying occurs.
- A steady median can hide a terrible p99.
- Sustained bursts can exhaust thread/DB pools.
- Client/proxy retries can add offered load after timeouts.
- Slow downstreams raise worker occupancy even at constant incoming RPS.

## 18. A Measured Sizing Example

Suppose a staging Tomcat node runs a measured traffic mix:

| Measured metric | Illustrative value |
|---|---:|
| Target peak offered load | 600 requests/s |
| Mean time from worker pickup to completion | 120 ms |
| Observed p95 request latency | 280 ms |
| Container CPU at peak | 65% |
| Concurrent DB operations | 8–12 |
| JDBC pool max per node | 16 |
| Backend open TCP connections (including idle) | 1,100 |
| Memory/FD headroom | Sufficient for moderate increase, verify |

Estimated average busy workers:

\[
600 \times 0{,}120 \approx 72
\]

You can **start testing** a candidate configuration like:

```text
Connector maxConnections = 2000
Connector acceptCount    = 100
Executor maxThreads      = 140
Executor maxQueueSize    = 100
JDBC pool maximum        = 16
```

**These numbers are load-test hypotheses, not a "production Tomcat formula".** If the DB only sustains 12 concurrent operations, raising workers to 280 will not raise throughput. If 1,100 open sockets was a brief snapshot and real peak is 4,000, `maxConnections=2000` can cap connections prematurely. If requests hold workers longer during downstream errors, a queue of 100 may be too small or still too large for SLAs.

Then vary **one limit group at a time**, re-measuring throughput/p99/errors/queues/CPU/DB to settle on real settings.

## 19. Sizing Queue Depth from a Wait Budget

Queues only help absorb **short bursts**. If the backend cannot keep up with incoming load over sustained intervals, queues fill up and requests time out/drop.

A rough estimate for a **task queue** under steady conditions:

```text
Queue wait budget = 150 ms
Observed completed throughput under normal serving = 600 tasks/s

Nominal queued tasks ≈ 600 × 0.150 = 90
```

This applies Little's Law to the queue **provided throughput and wait time align in steady state**. It is **not a formula for `acceptCount`**, because TCP backlogs hold connections rather than Servlet tasks, nor does it model Executor bursts/fairness/scheduling.

Next, burst-test around the candidate depth and measure **queue wait p95/p99**, rejected tasks, request timeouts, and heap. Adjust to SLOs: if the request deadline is 500 ms and the DB already takes 400 ms, letting tasks wait 150 ms in the Executor guarantees missed deadlines.

## 20. Why Overly Deep Queues Worsen Failures

Suppose Tomcat sustainably serves 500 requests/s while 800 requests/s arrive for 20 seconds:

```text
Arrival rate  = 800 rps
Service rate  = 500 rps
Excess load   = 300 rps

Without load shedding:
Backlog grows by ~ 300 × 20 = 6000 tasks in 20 seconds.
```

If queues are deep enough to retain 6,000 requests, users still time out while the system retains thousands of objects/connections and keeps processing requests **no client is still waiting for**. That is **queueing collapse**.

A bounded queue with an explicit overload policy works better:

- Reject early at the edge once concurrency budgets are exceeded.
- Return appropriate HTTP status codes such as `503 Service Unavailable` or `429 Too Many Requests` **from the layer able to enforce decisions**.
- Provide `Retry-After` when a sensible retry window can be given.
- Client retries use exponential backoff, jitter, and attempt caps.
- Never retry non-idempotent writes without an idempotency key.
- Enforce end-to-end deadlines, cancelling useless work where safe.

Tomcat or the kernel may **not** emit HTTP 503 in every queue-full state; connections may be refused/reset/timed out before an HTTP response can be written. Put overload policies in proxies/gateways and the app instead of expecting `acceptCount` to act as a rate limiter.

## 21. Sizing `acceptCount` by Connection Behavior, Not RPS

The TCP listen backlog matters when new connections arrive faster than they are accepted, especially during connection-creation bursts or when the Connector hits its connection cap.

What to measure:

1. New TCP connections/s to the backend.
2. Connection setup latency at the proxy.
3. TCP connect timeout/refused/reset counters.
4. OS listen queue occupancy and listen overflows/drops where exposed.
5. Connector connection count and keep-alive reuse rate.
6. Proxy upstream pool reuse, retries, health checks, and connection churn.
7. Actual kernel backlog caps (such as `somaxconn` on Linux).
8. Tomcat behavior with many idle connections while workers are unblocked.

Never see "2,000 peak RPS" and set `acceptCount=2000` just because the numbers match visually. One HTTP/1.1 keep-alive connection can serve many requests; a burst of 1,000 new connections may carry few requests.

If connect timeouts climb while the worker pool still has spare threads, look at OS/network/acceptor constraints rather than assuming `maxThreads` is too small.

## 22. Proxies/LBs Also Have Their Own Queues and Retries

In a typical deployment:

```mermaid
flowchart LR
    U[Users] --> L[Load Balancer / Nginx]
    L -->|Backend connection pool| T1[Tomcat node 1]
    L --> T2[Tomcat node 2]
    T1 --> DB[(Shared DB)]
    T2 --> DB
```

Proxy settings directly affect the connection counts Tomcat observes:

- Proxies can hold many upstream keep-alive sockets even when clients close connections.
- Load balancers may pick a new node per request or pin via cookies/stickiness.
- Retrying a request to another node can **amplify load** during an incident.
- Proxy timeouts may expire before Tomcat's internal deadlines; tasks keep running after clients leave.
- Some proxies/gateways cap concurrent upstream requests or request rates—an ideal place for early load shedding.
- Client-facing HTTP/2 may convert to HTTP/1.1 on the backend, changing the connection/request ratio.

Do not merely raise Tomcat `maxConnections` if the proxy holds excessive idle backend sockets due to keep-alive settings. Nor should you shift all traffic onto a cold warming node while the shared DB is overloaded.

## 23. Illustrative HTTP/1.1 Connector Configuration

Example Tomcat HTTP NIO Connector behind a trusted reverse proxy:

```xml
<Connector address="127.0.0.1"
           port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           maxConnections="2000"
           acceptCount="100"
           maxThreads="140"
           minSpareThreads="20"
           connectionTimeout="10000"
           keepAliveTimeout="15000"
           maxKeepAliveRequests="100" />
```

**This is a staging test sample**, not a fixed recommendation. `address=127.0.0.1` is valid only when the proxy and Tomcat share the **same host/network namespace**. Across hosts, bind an authorized private interface and restrict access with firewalls/NetworkPolicies.

What this sample **does not** guarantee:

- It does not guarantee 140 req/s or 140 concurrent HTTP requests.
- It does not guarantee an exact kernel backlog of 100.
- It does not bound queued tasks on a custom/shared Executor.
- It does not bound the JDBC connection pool or database.
- It does not guarantee every request finishes within `connectionTimeout`.
- It does not handle overload policies at the proxy/client.

If the Connector uses `executor="..."`, `maxThreads` on the Connector may no longer control effective Executor capacity; configure the Executor instead.

## 24. Shared Executor Configuration and Runtime Verification

Example `StandardThreadExecutor` with a bounded queue:

```xml
<Service name="Catalina">
    <Executor name="workerPool"
              namePrefix="catalina-worker-"
              maxThreads="140"
              minSpareThreads="20"
              maxQueueSize="100" />

    <Connector address="127.0.0.1"
               port="8080"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               executor="workerPool"
               maxConnections="2000"
               acceptCount="100"
               connectionTimeout="10000"
               keepAliveTimeout="15000" />

    <!-- Engine/Host and other Service elements must exist in real config. -->
</Service>
```

Steps to perform:

1. Verify Tomcat version and the actual Executor implementation created.
2. Confirm Connector `executor` matches `Executor.name`.
3. Verify `maxQueueSize` is supported and enforced as expected.
4. Inspect ThreadPool and Executor MBeans; identify which MBean reflects busy/queue counts accurately.
5. Run near-threshold tests to observe queue-full behavior.
6. Check HTTP statuses and connect errors; never assume queue-full always returns 503.
7. Verify that Connectors sharing an Executor compete for resources and affect each other.

Adding a bounded queue does not automatically add per-route/per-tenant fairness; one slow endpoint can fill workers and queue slots needed by other endpoints. Add isolation or bulkheads when SLAs require it.

## 25. Timeout Policy Must Be Coordinated Across Layers

A request can expire at multiple points:

| Timeout | Scope | Question |
|---|---|---|
| Client deadline | User/API consumer | How long will the client still wait for a response? |
| LB/proxy connect timeout | Connecting to Tomcat backend | How long to open a socket? |
| Proxy read timeout | Waiting for upstream response | When is a request considered too slow? |
| Tomcat connection/keep-alive timeout | Connector connection states | When is a socket closed? |
| Executor queue wait | Waiting for a free worker | Is the task still meaningful before running? |
| JDBC borrow timeout | Waiting for a DB connection | Maximum DB lease wait? |
| SQL/socket/transaction timeout | Working with the database | Query or transaction running too long? |
| Servlet async timeout | Async request lifecycle | How are async operations completed/cancelled? |

Setting arbitrary per-layer timeouts can create states where the client times out at 2 seconds, Tomcat waits for a DB connection until second 15, and SQL runs afterward—wasting workers/connections and prolonging overload.

Design from an **end-to-end deadline**, allocating budget across queues, DB, downstreams, and response writes. On client disconnect, cancel work only if cancellation is safe for transactions/side effects; never assume a client disconnect automatically aborts running SQL.

## 26. Measure Database Capacity Before Raising Tomcat Threads

Especially for JDBC-backed apps, measure:

- Pool max, active, idle, waiting/pending.
- Connection acquisition p50/p95/p99.
- Transaction duration.
- SQL execution p95/p99 and lock waits.
- DB CPU, I/O throughput, memory, max connections.
- Database timeout/error rates.
- Count of Tomcat nodes and WAR versions creating pools concurrently.

For instance, 3 Tomcat nodes each with a max JDBC pool of 16 can open up to 48 physical DB connections for that group alone, excluding batch jobs or parallel WAR deployments.

If the DB sustainably handles ~300 transactions/s while Tomcat/proxy admit 900 requests/s, raising workers from 150 to 500 creates zero extra database throughput. You need caching, query/index fixes, shorter connection holds, DB scaling, or **admission control**.

## 27. CPU Quotas, Direct Memory, and GC When Increasing Concurrent Connections

Raising `maxConnections` can increase sockets, kernel buffers, and retained Connection/Processor objects. Raising `maxThreads` can increase thread stacks/native memory and context switching. Larger queues retain more request objects.

Signals to correlate:

| Resource | Overload signal |
|---|---|
| CPU | High utilization, cgroup throttling, long run queue |
| Heap | Rising live set, high GC overhead, OOM |
| Native/direct memory | Direct buffer/native allocation pressure, off-heap OOM |
| Threads | High thread count, stack memory, and context switching |
| File descriptors | Too many open files, accept/socket errors |
| Network | Packet drops, retransmits, saturation |
| Database | Connection waits, lock waits, rising query latency |
| Proxy | Upstream connect/read timeouts, 502/503/504 |

Never raise heap merely to "fix" large queues. If queues hold already-expired requests, more memory only lets useless work accumulate.

## 28. JMX, Proxy, and OS: Measure Each Layer Properly

Commonly used MBeans:

- `Catalina:type=ThreadPool,*`: `currentThreadsBusy`, `currentThreadCount`, `maxThreads` depending on Connector.
- `Catalina:type=Executor,*`: shared Executor state and attributes exposed by the implementation.
- `Catalina:type=GlobalRequestProcessor,*`: `requestCount`, `errorCount`, `processingTime`, `bytesReceived`, `bytesSent`.
- `java.lang:type=Threading`: JVM thread count.
- `java.lang:type=Memory`, `GarbageCollector,name=*`: heap/GC.
- JDBC DataSource MBeans per implementation.

Supplement with:

- Proxy: requests/s, upstream connect time, upstream response time, 5xx, retries, active backend sockets.
- OS: process open FDs, TCP listen backlog, connection states, CPU throttling.
- Application: per-route p95/p99 latency, in-flight requests, concurrency limits, rejected/deadline-exceeded requests.
- DB: active connections, locks, SQL latency, pool waits.

`GlobalRequestProcessor.requestCount` is a cumulative counter; compute deltas/rates rather than reading it directly as requests/s. `processingTime` generally supports averages over intervals, not p95/p99; use histograms/timers at the app/proxy.

## 29. Load Test Design: Increasing Load Under Control

Before editing configs, establish a baseline on **production-like staging** using synthetic data and clear limits:

1. **Warm-up:** warm JVM JIT, class loading, connection pools, caches, and DB.
2. **Ramp:** step offered load from low to near target across stages.
3. **Steady state:** hold each stage long enough to observe GC, queues, and DB latency.
4. **Burst:** test a short spike above forecast demand per approved policy.
5. **Soak:** sustain load long enough to uncover leaks, socket churn, and queue growth.
6. **Failure scenario:** induce controlled DB slowness or a failing downstream in the lab.
7. **Recovery:** drop load and verify queues/processing recover with no stale tasks holding resources.
8. **Repeatability:** record tool version, traffic mix, dataset, node count, and configs.

Define stop thresholds: error rate above limit, p99 past deadline, excessive GC pauses, CPU/DB limits hit, or continuously growing queues. **Never stress-test production without explicit authorization and planning**, as these tests can disrupt real users.

## 30. Example of a Controlled Load Scenario

Assume k6 is used in a lab (installed separately; not executed automatically here):

```javascript
import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  stages: [
    { duration: "1m", target: 20 },
    { duration: "3m", target: 50 },
    { duration: "1m", target: 0 }
  ],
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<500"]
  }
};

export default function () {
  const response = http.get("https://staging.example.internal/health");
  check(response, { "health status 200": (r) => r.status === 200 });
  sleep(1);
}
```

This is a **lightweight health-endpoint test** only illustrating ramps and thresholds; virtual user count does not map directly to RPS when response times change. Real capacity tests need a traffic mix simulating read/write APIs, cache misses, JDBC, payload sizes, think times, and safe authentication state.

Never take `/health` benchmark results as proof of capacity for order-processing or financial reporting endpoints.

## 31. Closed-Loop vs. Open-Loop Load Tests Differ

In closed-loop tests, each virtual user typically waits for a response before sending the next request. When the server slows down, the tool **automatically lowers the offered request rate**, making an overloaded system look "healthier" than it is.

In open-loop/arrival-rate tests, requests arrive on schedule mostly independent of response time, exposing queue growth and tail latency/timeouts whenever arrival rate exceeds service capacity.

Measure simultaneously:

- **Offered requests/s** from the load generator.
- **Completed requests/s** processed by the system.
- Error/rejected/timeout rates.
- End-to-end p50/p95/p99 latency.
- In-flight requests and queue depth.
- CPU/GC/DB contention and proxy retries.

If 800 rps are offered while only 500 rps complete, the difference is queueing, dropped, or timing out. You cannot call 800 rps Tomcat's **sustainable throughput**.

## 32. Finding the System's Knee Point

```mermaid
flowchart TD
    A[Step up load by stages] --> B[Measure completed throughput and p95/p99]
    B --> C{Throughput still rising, SLOs met?}
    C -->|Yes| D[Proceed to next load stage]
    C -->|No| E[Near capacity / knee point]
    E --> F[Analyze CPU, DB, Executor queue, accept backlog]
    F --> G[Pick limits, re-test, maintain headroom]
```

Signs you have passed the knee point:

- Completed RPS stops rising despite rising arrival rate.
- p95/p99 climbs rapidly and queue waits lengthen.
- Worker busy/max nears ceiling or JDBC waiters grow.
- Proxies start reporting upstream timeouts/502/503/504.
- CPU throttling, GC overhead, or DB lock contention increases.
- Client retries push incoming load **above the original business operation rate**.

Operate below the knee point with headroom for bursts, failovers, and deployments. Determine headroom from SLOs and load variance—there is no universal 20% or 30% rule for all systems.

## 33. Overload: Reject Early Instead of Queueing Indefinitely

A healthy system does not have to process **every request the moment it arrives**. At limits, responding early can keep latency stable for the majority of served users.

Measures:

1. Edge rate limiting by principal/API key/trusted IP; avoid locking out many users behind shared NAT.
2. Bounded in-flight requests at gateway/application.
3. Bounded Executor queues per implementation support.
4. Bulkheads separating slow endpoints, background jobs, and critical requests.
5. Deadline/cancellation propagation downstream where safely supported.
6. Return `429` or `503` at the layer equipped to handle overload, with small payloads and clear retry rules.
7. Exponential backoff + jitter on clients; never retry infinitely.
8. Caching, graceful degradation, or async processing via durable queues where business rules allow.

Never treat `acceptCount` as an "HTTP request rate limiter": when the TCP backlog fills, clients may hit connect timeouts/resets instead of application-generated HTTP statuses.

## 34. Retry Storms and Timeout Effects

Suppose a service has 500 req/s capacity yet receives 650 req/s, causing some requests to time out. If each client immediately retries 3 times, new offered load jumps far beyond 650 req/s. Large queues push timeouts **later**, after requests have held resources across multiple layers, before clients retry fresh work.

Preventing retry storms:

- Bound total attempts across the call chain.
- Retry only suitable endpoints, using idempotency keys for writes.
- Apply randomized backoff and retry budgets.
- Honor `Retry-After` when supplied by a trusted source.
- Use circuit breakers when downstreams fail repeatedly.
- Prevent multiple proxies/services from independently retrying the same request at every hop.
- Track **original requests and retry attempts** separately.

Throttling batch job concurrency can be far more effective than raising Tomcat `maxThreads`. When the DB slows down, capping concurrent transactions is a protective mechanism.

## 35. Load Balancing, Rolling Updates, and Total Cluster Capacity

Suppose a 4-node cluster sustainably serves 450 requests/s per node for a measured traffic mix:

```text
Nominal cluster capacity ≈ 4 × 450 = 1800 requests/s.
```

Yet this **is not guaranteed**, because:

- All nodes may share one DB capable of only 1,000 transactions/s.
- One node may be drained out of the load balancer during deploys.
- Sticky sessions can skew load distribution.
- Post-restart JVM warm-up temporarily lowers a new node's capacity.
- Long-lived H2/WebSocket connections do not migrate automatically to other nodes.
- Sidecars/proxies/networks also have limits.

To stay safe when **losing one node**, measure the capacity of the remaining 3 nodes against the shared DB. Never size per-node `maxConnections` and `maxThreads` to total cluster peak without checking failover/scale-in loads.

Rolling deployments can temporarily increase DB pool connections while two WAR versions run concurrently; DB capacity must account for that overlap.

## 36. Autoscaling Does Not Replace Admission Control

Autoscaling adds Tomcat pods/nodes to expand capacity when the bottleneck **scales horizontally**. However:

1. Scale-out lags: container startup, JIT warm-up, readiness, connection-pool warm-up.
2. If the DB is the bottleneck, adding pods increases total JDBC connections and crashes the DB faster.
3. K8s CPU throttling or CPU-averaged HPAs can miss JDBC wait saturation entirely.
4. WebSocket/long-lived requests skew connection distribution.
5. Proxy connection reuse can keep sending traffic to draining nodes.
6. Scale-in must drain and finish in-flight/async requests safely.

Combine **bounded queues + concurrency limits + safe autoscaling + load shedding** rather than assuming autoscaling will always react in time for bursts.

## 37. Common Symptoms and Bottleneck Differentiation

| Symptom | Hypothesis to check | Data to inspect |
|---|---|---|
| New connections time out/refused | Slow Connector accept, backlog/kernel/network | Listen queue, accept drops, `maxConnections`, proxy connect time |
| Open connections near max, busy low | Many keep-alive/WS/async connections | Idle ratio, H1/H2/WS mix, FDs/memory |
| Busy workers near max, very high CPU | CPU-bound or GC contention | CPU throttling, JVM/thread profiling |
| Busy workers near max, low CPU | DB/downstream wait or blocking I/O | Thread dumps, JDBC waits, external API latency |
| Executor queue growing | Producer > worker service rate | Queue size, task wait, completed throughput |
| DB pool active=max and waiters rising | Slow SQL/locks/leaks | DB locks, borrow latency, transaction duration |
| p99 rising while throughput flat | Past knee point | Arrivals vs. completions, queues, CPU/DB |
| Proxy 502/504, few Tomcat errors | Pre-processing failure or upstream timeout | Proxy logs, connection/accept state |
| Memory rises during bursts | Queued tasks/connection buffers/body retention | Heap/native profile, queue length |
| GC rises after raising `maxThreads` | More live objects/queued tasks or allocations | Post-GC heap, allocation rate, queues |
| LB retries spike on node failure | Retry amplification, missing admission control | Retry counters, per-node offered/completed |
| One node overloaded, peers idle | Sticky sessions/WS/connection reuse | Per-node load, session/connection distribution |

**Never infer root cause from one metric.** Correlate timestamps, traffic mix, and every layer involved in handling requests.

## 38. Step-by-Step Tuning Workflow

1. **Inventory:** record Tomcat/JDK versions, Connector, Executor, proxy protocol, DB pool, and node count.
2. **Baseline:** measure traffic mix, request/connection rates, open sockets, busy workers, p95/p99, errors, CPU/GC, DB.
3. **Set SLOs/deadlines:** e.g., p95 under 250 ms and p99 under 800 ms for relevant endpoints; define error budget.
4. **Determine true capacity:** step-load test to find the knee point; measure steady state and bursts.
5. **Estimate initial concurrency:** use throughput × worker occupancy time, not open connections.
6. **Pick worker limit:** based on CPU, blocking ratio, DB capacity, and context-switching overhead.
7. **Pick queue budget:** based on acceptable queue delay and bounded-behavior testing; avoid infinite queues.
8. **Pick connection limit:** based on socket usage, keep-alive/H2/WS mix, FDs, and memory headroom.
9. **Pick accept backlog:** based on new connection bursts, OS listen queue, and proxy connect behavior.
10. **Align timeouts:** synchronize client/proxy/Connector/JDBC/downstream deadlines.
11. **Canary:** change one parameter/related group on a single node; monitor latency/rejects/GC.
12. **Rollout:** update IaC/config management, deploy node by node, compare against baseline.
13. **Rollback:** revert limits and verify queues/connections/CPU recover.
14. **Re-learn from production:** update capacity models when traffic mix, Java version, DB, or protocols change.

Changes to `server.xml`/Executor/Connector typically require a corresponding restart; redeploying a WAR **does not by default** reload all container-level limits.

## 39. Lab Exercise 1: Sizing from Low Load to the Knee Point

Use a staging Tomcat and a dedicated test database, bounding concurrency so real services are unaffected.

1. Build a synchronous endpoint doing minor CPU work and one permitted DB query.
2. Deploy Tomcat with an NIO Connector; record `maxThreads`, `maxConnections`, `acceptCount`, and JDBC pool max.
3. Collect request rates/latencies, JMX ThreadPool/Executor, TCP connections, and DB pool active/waiters.
4. Warm up, then step up load across stages with enough observation time per stage.
5. At each stage record offered/completed RPS, p95/p99, errors, CPU, heap/GC, busy threads, DB.
6. Locate the stage where completed throughput stalls while p99 climbs — that signals the knee point.
7. Drop load and verify recovery and complete queue drainage.
8. Only if DB/CPU still have headroom and busy workers are the true bottleneck, increase `maxThreads` slightly.
9. Repeat to see whether throughput rises **while still meeting SLOs**.
10. Document results: config, environment, traffic mix, sustainable max, and stop conditions.

Do not draw conclusions from stages lasting only a few seconds: JIT/GC, DB caches, and connection-pool warm-up skew short runs.

## 40. Lab Exercise 2: Distinguishing Accept Backlog from Executor Queue

Set up a lab with a proxy and Tomcat, never touching public production.

1. Set a moderate `maxConnections` appropriate to lab hardware and ensure the load generator targets staging only.
2. Generate a workload with many **new connections** to observe TCP connect latency, OS listen queue, and proxy upstream connect errors.
3. Record `acceptCount` and the OS listen backlog limit; inspect behavior when limits are hit.
4. Generate another workload holding **a few TCP connections** while issuing many requests/tasks to observe Executor busy/queue metrics.
5. Set a finite `maxQueueSize` on a supporting Executor and verify rejection/timeout behavior.
6. Compare both scenarios: connection establishment failures vs. task-queue waits.
7. Retry with HTTP keep-alive from the proxy, noting changes in new connections/s and open connections.
8. Drop load and confirm connections/tasks/queues clear and Tomcat remains healthy.
9. Correlate proxy 502/503/504 with Tomcat logs; identify whether errors happened **before or after** the Connector accepted requests.
10. Save findings as a regression test for your config and Tomcat version.

Ensure clear stop thresholds and testing authorization; never flood TCP or saturate shared networks outside approved scope.

## 41. Lab Exercise 3: Slow Database and Overload Policy

1. On the staging DB, run a controlled transaction holding a lock for a very short bounded period.
2. Send staging requests using SQL dependent on that lock at low load.
3. Measure Tomcat busy threads, JDBC active/waiters, and p95/p99.
4. Confirm CPU can remain **low** even as request latency spikes.
5. Enable a reasonable borrow timeout and bounded concurrency at the app/gateway.
6. Observe requests failing/timing out early rather than holding workers indefinitely.
7. Shorten the lock or fix the query, then verify throughput/latency recovery.
8. Test retries with backoff/jitter on idempotent requests in the lab, verifying no retry storm occurs.
9. Return the database to clean state, roll back test configs, and clean up.
10. Write a runbook explaining why raising `maxThreads` is not the default remediation.

Never artificially slow down or lock a database serving real users for lab exercises.

## 42. Production Checklist

- [ ] Know Tomcat/JDK versions, NIO/NIO2 Connector, Executor, and H1/H2/WS protocols.
- [ ] Understand `maxConnections` limits connections, not concurrent HTTP requests.
- [ ] Understand `acceptCount` relates to TCP listen backlog, not the Servlet Executor queue.
- [ ] Know whether `maxThreads` is governed by the Connector or a shared Executor.
- [ ] If using `maxQueueSize`, verified implementation support and queue-full behavior.
- [ ] Do not assume every overload returns HTTP 503; check connect resets/timeouts.
- [ ] Measured keep-alive reuse, idle connections, and backend open sockets.
- [ ] Measured CPU quota/throttling, heap/native memory, direct buffers, threads, and FDs.
- [ ] Have offered/completed RPS, p50/p95/p99, and error rates by traffic mix.
- [ ] Applied Little's Law within proper scope; did not convert connections directly to workers.
- [ ] Worker/concurrency limits match JDBC pool and DB/downstream serving capacity.
- [ ] Queue size matches latency budget with overload/rejection policies.
- [ ] Proxy/LB has appropriate rate/concurrency limits, timeouts, and retry budgets.
- [ ] Protected against retry storms; no unbounded retries on writes.
- [ ] Client/proxy/Connector/JDBC/transaction timeouts treated as an end-to-end chain.
- [ ] Tomcat JMX, Executor, OS listen queue, proxy, and DB metrics correlated together.
- [ ] Capacity tests cover warm-up, ramp, steady, burst, soak, and recovery.
- [ ] Located knee point against SLOs with headroom for failover/rolling deploys.
- [ ] Have canary rollout, rollback runbook, and post-restart config verification.
- [ ] Configs consistent across nodes via IaC/config management.
- [ ] Never copy `maxThreads`/`maxConnections` from another environment without testing.

## 43. Self-Check Questions

1. Why does `maxConnections=5000` not mean Tomcat handles 5,000 concurrent HTTP requests?
2. Which queue does `acceptCount` influence? How does it differ from `Executor.maxQueueSize`?
3. When a Connector uses a shared Executor, where is `maxThreads` enforced?
4. Why does HTTP keep-alive make open socket counts higher than busy worker counts?
5. How does HTTP/2 multiplexing change how `maxConnections` is interpreted?
6. How do WebSockets and Servlet async impact connection lifetimes and worker residency?
7. Why can having more workers worsen SQL/DB lock contention?
8. What does Little's Law state? When can `throughput × worker occupancy time` be applied?
9. Why shouldn't average latency be the sole capacity criterion?
10. Does setting `acceptCount=2000` guarantee 2,000 queued HTTP requests? Why or why not?
11. How can overly deep queues trigger queueing collapse and client retry storms?
12. When CPU is low yet `currentThreadsBusy/max` is high, what causes should be checked?
13. Which metrics distinguish TCP backlog saturation from Executor task-queue saturation?
14. How must a 4-node cluster with a shared DB budget capacity and failover?
15. Why does autoscaling Tomcat not help when the database is the bottleneck?
16. When should `429` or `503` be returned, and why can't you rely on Tomcat always returning them under every overload?
17. Is load-testing only `/health` enough to pick `maxThreads` for a transactional API?
18. How do offered throughput and completed throughput differ in a queueing system?
19. Design an experiment isolating the effects of `maxThreads`, `maxConnections`, and `maxQueueSize`.
20. After editing `server.xml`, what checks confirm the new configuration took effect?

## 44. Conclusion

**Choosing connection and queue limits based on real capacity** means measuring load and tuning the entire processing chain, not cranking a few Tomcat knobs to huge values. `maxConnections` caps connections, `acceptCount` relates to the **TCP listen backlog**, `maxThreads` or the **Executor** caps workers, and `maxQueueSize` (where supported) caps **waiting tasks**. These are distinct from JDBC pool queues and proxy queues. HTTP keep-alive, HTTP/2, WebSockets, and Servlet async eliminate any one-to-one mapping between connections, requests, and threads.

A sustainable approach uses throughput and processing duration to estimate concurrency, finds the **knee point** under realistic load, preserves headroom for CPU/GC/databases, bounds queues to deadlines, enforces **admission control/backpressure** before memory and latency break SLOs, and rolls out via canary with full metrics. A healthy Tomcat does not have to accept **every** connection in every burst; it must serve its **accepted workload** with controlled latency and reliability while recovering quickly after production overloads.
