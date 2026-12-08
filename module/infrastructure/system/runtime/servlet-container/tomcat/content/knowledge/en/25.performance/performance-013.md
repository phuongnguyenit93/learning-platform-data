# Avoiding Simultaneous Limit Increases That Shift Overload to Other Layers

When Apache Tomcat slows down, operators are often tempted to immediately raise `maxThreads`, `maxConnections`, `acceptCount`, JDBC pool size, or reverse-proxy workers. That "raise all limits just to be safe" approach rarely adds real serving capacity. It simply lets **more queued work** travel deeper into the application, database, and downstream dependencies—causing p95/p99 spikes, high heap/native memory, exhausted connection pools, DB locking, retry storms, or cluster-wide failures.

When operating Tomcat as a Java web servlet container, sound tuning answers: **which resource is the bottleneck, what is each current limit protecting, which layer will absorb extra load once limits open, and do measurements improve actual SLOs?**

> **Principle:** Never raise a limit just because a queue is visible. Identify where capacity is consumed, where work waits, and the cost of retaining additional requests. Test **one hypothesis-driven change** and measure end-to-end before proceeding.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish throughput, concurrency, queues, latency, saturation, and **goodput**.
- Explain why raising Tomcat `maxThreads` can push bottlenecks into the JDBC pool or database.
- Interpret `maxThreads`, `maxConnections`, `acceptCount`, `maxQueueSize`, `keepAliveTimeout`, and shared Executors accurately.
- Use Little's Law to estimate queued/in-flight work without mistaking it for capacity.
- Calculate multi-instance concurrency budgets: threads/connections, JDBC pools, DB `max_connections`, CPU, and downstreams.
- Design bounded queues, backpressure, admission control, rate limits, bulkheads, and finite timeouts.
- Recognize the consequences of retries, connection storms, HTTP/2 streams, Servlet async, and virtual threads.
- Measure p95/p99, queue waits, pool waits, request errors, CPU/GC, and DB locks instead of connection counts alone.
- Plan load tests, canaries, rollbacks, and incident handling when overload has shifted layers.
- Avoid weakening limits that serve as **security and memory safeguards**.

## 1. A System of Multiple Queues, Not One Thread Pool

Picture a request hitting an order API:

~~~text
Client
  |
  |  [1] request arrival / client concurrency
  v
Reverse proxy / Load balancer
  | [2] upstream pool, rate limit, retries, pending requests
  v
Tomcat TCP Connector (NIO/NIO2)
  | [3] maxConnections; OS listen backlog / acceptCount
  | [4] request processor / Executor maxThreads + task queue
  v
Filter -> Servlet -> Business service
  | [5] application semaphore, async executor, locks
  v
JNDI DataSource / JDBC pool
  | [6] maxTotal, wait queue, connection acquire timeout
  v
Database
  | [7] max connections, CPU, I/O, transactions, row locks
  v
External services / search / payment / cache
  | [8] per-host pool, concurrency, retries, timeouts
  v
Response returns through Tomcat and proxy
~~~

Each stage has its own service rate, concurrent work limit, queue capacity, and error behavior. When stage [4] admits 400 additional requests while stage [6] still provides only 20 JDBC connections, **waiting requests climb** without completing any extra DB queries. If the DB is already saturated, enlarging the pool adds active DB sessions, worsens lock contention, and slows it down even further.

The **bottleneck** is whichever resource bounds throughput/goodput at current load; it need not match where users see errors. A proxy 504 can originate from a database row lock rather than scarce proxy workers.

### 1.1. Separate These Concepts Clearly

| Concept | Meaning | Question to ask |
|---|---|---|
| **Throughput** | Requests/operations completed per second | Did it rise after tuning? |
| **Goodput** | Useful operations **succeeding on time**, excluding duplicate retries/timeouts | Did users get more valid results? |
| **Concurrency / in-flight** | Work items simultaneously inside the system | Which items are running vs. merely waiting? |
| **Latency** | Elapsed time from defined start to finish | Is p50/p95/p99 measured at client, proxy, or Tomcat? |
| **Queue depth / wait** | Item count and wait time before service | Waiting in Executor, pool, DB locks, or upstream? |
| **Saturation** | Utilization relative to useful capacity | Which CPU/thread/connection cap is being hit? |

High RPS while users get 504s, or retried POSTs creating duplicates, **is not good performance**. Goodput and SLOs matter far more than raw admitted request counts.

## 2. Running Example: Scaling Tomcat While the Database Falls Behind

Consider an illustrative production cluster:

| Component | Initial assumed value |
|---|---:|
| Tomcat instances | 4 |
| `maxThreads` per Tomcat (no shared Executor) | 200 |
| Configured max request worker threads total | 800 |
| JDBC `maxTotal` per instance | 20 |
| Potential DB connections from 4 pools | 80 |
| DB `max_connections` | 100 |
| Connections reserved for jobs, admin, other services | 30 |
| Safe remaining connection budget for cluster | ~70 |

Already the numbers show a **budget mismatch**: four pools can attempt 80 connections while the DB has ~70 slots left after other clients—even before accounting for multiple DataSources per WAR, background jobs, or rolling-deploy overlap.

A hasty reaction raises everything:

~~~text
Tomcat maxThreads    : 200 -> 500 / instance
Tomcat maxConnections: 8192 -> 16000 / instance
DBCP maxTotal        : 20 -> 60 / instance
DB max_connections   : 100 -> 300
Proxy retries        : 1 -> 3
~~~

Now total worker threads reach 2,000, total pool connections reach 240, more clients sit queued upstream, and every backend failure multiplies retries. Letting the DB accept 300 sessions **does not triple CPU, IOPS, log flushes, locks, or query execution speed**. Concurrent transactions stretch connection hold times and trigger a saturation spiral.

### 2.1. Illustrative Outcome After Bad "Tuning"

| Metric | Before | After raising all limits | Interpretation |
|---|---:|---:|---|
| Successful throughput | 250 req/s | 260 req/s | Minimal gain |
| Client p95 | 180 ms | 1,200 ms | Far worse UX |
| JDBC waiters | 8 | 180 | Backlog shifted to pool |
| DB query p95 | 80 ms | 650 ms | DB contention worsened |
| JVM RSS | 1.7 GiB | 2.8 GiB | Retaining more threads/requests/buffers |
| Proxy 504s | 0.3% | 6% | Goodput likely fell |

**All values are simulated to illustrate principles**, neither real benchmarks nor Tomcat defaults. The table does not claim 200/20 fits all apps; it proves you must measure **across layers simultaneously** to judge tuning.

## 3. Understanding HTTP Connector Limits Properly

Tomcat 10.1/11 uses NIO/NIO2 HTTP Connectors involving socket connections, OS connection backlogs, and request-processing tasks. Frequently conflated attributes:

| Attribute | What does it bound? | What you **cannot** infer |
|---|---|---|
| `maxThreads` | Request-processing platform workers in the **internal Executor** | Not TCP connections or DB connections |
| `maxConnections` | Concurrent connections accepted/handled by Connector per implementation | Not active Servlet-thread requests |
| `acceptCount` | OS-provided listen backlog once `maxConnections` is reached | Not a business queue or Java Executor queue |
| `maxQueueSize` | Runnable tasks waiting for an Executor worker (where supported) | Does not expand CPU, DB, or completion speed |
| `connectionTimeout` | Request data wait timeout on a connection per Connector rules | Not an end-to-end business deadline |
| `keepAliveTimeout` | Time holding idle connection waiting for next request | Does not prove active request processing |
| `maxKeepAliveRequests` | Requests allowed to reuse one connection before closure | Not server RPS or total requests |

Per Tomcat 11 HTTP Connector docs, ordinary synchronous requests require a thread while processing. Once threads saturate, Tomcat can still accept sockets up to `maxConnections`; subsequent connects sit in the OS queue governed by `acceptCount`. Once the OS backlog fills, connects are refused or time out. These are **distinct control layers**, not "raise `acceptCount` for more Servlet capacity".

### 3.1. Open Connections Are Not Running Requests

- HTTP/1.1 keep-alive holds sockets open between client requests.
- One HTTP/2 connection carries many active streams, so one socket is not one request.
- Servlet async frees request threads while waiting, though requests and buffers/state still consume resources.
- Idle connections consume memory/socket overhead without occupying an NIO worker thread.

Thus high `connectionCount` rarely justifies raising `maxThreads`; conversely, `currentThreadsBusy/maxThreads` near 100% warrants stack inspection to see whether threads burn CPU, wait on DB, or block on locks.

### 3.2. With a Shared Executor, Connector `maxThreads` Is Ignored

Tomcat lets you declare `<Executor>` inside `<Service>` **before `<Connector>`**:

~~~xml
<Service name="Catalina">
    <Executor name="appRequestPool"
              className="org.apache.catalina.core.StandardThreadExecutor"
              namePrefix="app-req-"
              maxThreads="160"
              minSpareThreads="20"
              maxQueueSize="200" />

    <Connector port="8080"
               address="127.0.0.1"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               executor="appRequestPool"
               maxConnections="2000"
               acceptCount="100"
               connectionTimeout="10000" />

    <!-- Existing Engine goes here; never declare a second Engine. -->
</Service>
~~~

This is an **illustrative fragment only**—merge it into your existing Service/Engine, bind proper private/loopback addresses, and test before production. `maxThreads=160` and `maxQueueSize=200` **are not default recommendations**; derive them from real load, DB caps, CPU, latency, and shedding rules.

When a Connector uses `executor="appRequestPool"`, `maxThreads` on the Connector **no longer controls threads**. Tomcat may report `maxThreads=-1` on the Connector via JMX to signal it is unused; inspect the Executor instead. If multiple Connectors share one Executor, they share one thread budget, so AJP/HTTPS bursts can starve the other path.

### 3.3. Bounded Queues Still Carry Trade-Offs

`StandardThreadExecutor.maxQueueSize` caps waiting runnable tasks; Tomcat 11 docs note its default is `Integer.MAX_VALUE`. Huge queues mask brief spikes yet hold requests until everything misses deadlines. Small queues trigger backpressure/rejection earlier, cutting memory and tail latency **provided** upstream layers handle errors and retries cleanly.

Never assume `maxQueueSize=200` automatically turns every overload into a tidy HTTP 503. Test rejection behavior across **your exact Tomcat version and HTTP protocol**; inspect exceptions, status codes, connection resets, and upstream retries before rolling out.

## 4. Little's Law: Retaining More Backlog Does Not Raise Capacity

In a stable system with aligned measurement boundaries, **Little's Law**:

\[
L = \lambda W
\]

Where:

- `L`: average work items inside the measured boundary (waiting **and** in-service).
- `λ`: average completed throughput/arrival rate under steady state.
- `W`: average time an item spends crossing that boundary.

Suppose steady throughput is **300 requests/second** and requests spend **0.2 seconds** on average inside the system:

\[
L = 300 \times 0.2 = 60\ \text{requests}.
\]

If throughput stays near 300 req/s while latency climbs to 1.2 seconds, average in-flight work rises near:

\[
L = 300 \times 1.2 = 360\ \text{requests}.
\]

The system holds six times as much work without completing **a single extra useful request per second**. Bloated queues show up as platform threads, futures, queue entries, sockets, request buffers, and session state.

**Critical caveat:** this is a steady-state average **for a stable system**, not a direct calculation when arrivals exceed capacity and queues grow unboundedly. During instability or heavy timeouts/retries/drops, re-examine arrival/completion types, measurement windows, and boundaries; never plug it in to demand "configure 360 threads".

### 4.1. Capacity Depends on Service Time at Real Resources

Suppose a DB pool has 20 connections, each transaction holding a connection for 50 ms on average. Considering **connection occupancy** alone in this simplified model, maximum theoretical transactions/second:

\[
\frac{20}{0.05\ \text{s}} \approx 400\ \text{transactions/s}.
\]

This is **not measured DB capacity**: DB CPU, lock waits, log flushes, query mix, and I/O can push real throughput lower. If slow queries hold connections for 200 ms on average, the same 20-connection pool caps around 100 transactions/s before overhead.

Raising Tomcat `maxThreads` from 200 to 500 does not shorten DB hold times. Worse, raising JDBC `maxTotal` can push the DB into lock contention, stretching service times and shrinking real capacity.

## 5. Distinguishing CPU-Bound, I/O-Bound, and Queue-Bound Bottlenecks

| Signal | Priority hypothesis | Why raising threads can backfire |
|---|---|---|
| CPU near ceiling, request threads `RUNNABLE` in computation | CPU-bound code/serialization/crypto | Extra threads add context switching, GC, and CPU contention |
| Many threads waiting in `DataSource.getConnection()` | JDBC pool saturated or connection leak | Extra Tomcat threads create more waiters |
| Very high DB CPU/I/O or lock waits | Query/transaction/DB capacity | Enlarging pool increases DB contention |
| Many threads waiting on remote HTTP clients | Slow downstream / overly long timeouts | Extra threads drive more concurrent outbound calls |
| Queues grow while CPU/DB remain underutilized | Serialized execution, global locks, external rate limits | Fix lock or admission bottleneck instead |
| RPS drops while TCP connections climb | Slow clients/keep-alive/long requests | Higher `maxConnections` holds more sockets/buffers |
| Proxy 504s while Tomcat logs late 200s | Backend finishes after proxy deadline | Cross-layer queue/timeout mismatch, not missing threads |
| Memory/RSS climbs sharply after tuning | Thread stacks, headers, buffers, or queued tasks | Higher limits expand resident/in-flight footprints |

Never diagnose from **one** metric. `RUNNABLE` in thread dumps does not prove continuous CPU execution; verify with OS per-thread CPU or JFR. Pool `active=maxTotal` can also happen briefly during healthy spikes; combine wait times and error rates.

## 6. Mistake #1: Raising `maxThreads` While Everything Waits on DB

Abbreviated thread dump example:

~~~text
"http-nio-8080-exec-52" WAITING/TIMED_WAITING
    at ...Object.wait(...)
    at ...BasicDataSource.getConnection(...)
    at ...CatalogRepository.findOrders(...)
    at ...CatalogServlet.doGet(...)
~~~

This is a **simulated stack**—different JDBC pools emit different frames. When many worker stacks pile up borrowing connections, Tomcat is **waiting on the pool**, not executing useful parallel work. Adding worker threads:

1. Admits more requests into the Servlet.
2. New requests call `DataSource.getConnection()` and immediately wait.
3. Queued/waiting requests and timeouts climb.
4. Memory, scheduling overhead, and proxy load grow.
5. Users hit 504s or clients disconnect before receiving responses.

The real fix investigates **why connections aren't freed or queries don't finish**: slow queries, lock waits, overly long transactions, leaks, DB unavailability, pool sizing, or traffic bursts. Only then adjust coordinated limits across relevant layers.

### 6.1. Bounding Connection Hold Time

In Java Servlet/JDBC code:

~~~java
// Syntactically valid Java pseudocode; errors handled by caller.
try (java.sql.Connection connection = dataSource.getConnection();
     java.sql.PreparedStatement ps = connection.prepareStatement(
         "SELECT id, status FROM orders WHERE id = ?")) {
    ps.setLong(1, orderId);
    ps.setQueryTimeout(1); // Driver support varies; unit is seconds.
    try (java.sql.ResultSet rs = ps.executeQuery()) {
        // Extract needed fields and return connection to pool.
    }
}
~~~

`Connection.close()` on a pooled DataSource normally **returns the connection to the pool**, rather than shutting down the pool. Never hold a connection across slow downstream HTTP calls unless transactionally necessary. JDBC `setQueryTimeout` is not an absolute guarantee across all drivers; verify real cancellation, rollback, and cleanup behavior.

## 7. Mistake #2: Raising `maxConnections` and `acceptCount` to "Accept Everything"

`maxConnections` governs socket connections including idle keep-alives. `acceptCount` governs **the OS socket queue once `maxConnections` is reached**, not requests waiting in `Servlet.service()`.

Raising both indiscriminately:

- Increases socket/file descriptors and network buffers.
- Increases request/header buffers, TLS state, and processor caches.
- Holds clients connected longer while requests still block on ThreadPool/DB.
- Keeps proxies pumping load without early overload signals.
- Large OS queues delay failures until deadlines expire rather than completing work.

Backlogs do not always inflate latency—during brief spikes, an appropriately sized backlog absorbs jitter. Always test burst durations, deadlines, and real throughput; queues longer than time budgets just build "waiting rooms for expired requests".

### 7.1. Keep-Alive and Connection Cost

With client keep-alive, Connectors retain many sockets even while request threads are idle. Tuning `keepAliveTimeout`, proxy connection pools, and traffic policies balances cutting TCP/TLS handshakes against saving sockets/FDs/memory. Setting `keepAliveTimeout=-1` (infinite) or `maxConnections=-1` (unlimited on NIO/NIO2) carries major resource and DoS risks; never use them as default 502/504 fixes.

### 7.2. Never Blindly Open Memory-Protection Limits

Beyond `maxConnections`, settings like `maxHttpRequestHeaderSize`, `maxPartCount`, `maxPartHeaderSize`, and `maxSwallowSize` protect parsing and memory—they are not mere "performance caps". Tomcat 11 HTTP Connector docs warn that enlarged header buffers scale memory with concurrency, and multipart bounds carry significant memory footprints.

If `Request header is too large` or upload rejections appear, **never raise all limits to tens of MB**. Inspect bloated headers/cookies, HTTP contracts, proxy configs, and request shapes first. Pick the smallest necessary value, test worst-case concurrent upload memory, and keep security bounds intact.

## 8. Executor Queues: Absorbing Bursts or Burying Deadlines?

Queues **help** when traffic spikes briefly and subsides while long-term service rate exceeds arrival rate. Queues **hurt** when average arrivals exceed capacity for seconds or minutes.

Simulated example:

~~~text
Incoming rate:  500 req/s
Service rate:   300 req/s
Excess load:   +200 requests queued every second

After 5 seconds:  ~1,000 unserved requests
After 20 seconds: ~4,000 unserved requests
~~~

These numbers approximate a simple model ignoring timeouts/drops/retries and service-time variance. The core issue is not choosing 1,000 vs. 5,000: when arrival rate persistently exceeds service rate, **any finite queue fills**, while infinite queues accumulate fatal latency and memory.

### 8.1. Bounded Queues + Load Shedding

A sound backpressure design includes:

1. **In-flight** work bounded to downstream capacity.
2. Queues sized for real bursts without exceeding latency budgets.
3. Early rejection or throttling once full, returning clear responses where possible.
4. Client/proxy bounded retry policies honoring idempotency.
5. Metrics counting **rejected/queued/waited work** so overload stays visible.

Remember each Executor implementation behaves differently. `StandardThreadExecutor.maxQueueSize` does not implement per-user rate limits, prioritize critical traffic, or guarantee a specific HTTP status on task rejection; test actual behavior.

## 9. JDBC Pools: `maxTotal` Is Not Database Speed

Tomcat JNDI DataSources commonly use DBCP 2, with typical attributes:

| DBCP 2 attribute | Meaning | Common mistake |
|---|---|---|
| `maxTotal` | Max leased connections from one pool | Matching `maxThreads` without checking DB |
| `maxWaitMillis` | Borrow wait timeout when pool is empty | Setting `-1`/infinite so requests hang forever |
| `minIdle`/`maxIdle` | Retained idle connections | Holding excessive idle connections per node |
| `initialSize` | Connections opened at pool startup | Simultaneous node starts causing connection storms |
| `validationQuery`/`testOnBorrow` | Health check before lending connection | Heavy validation queries adding latency/DB load |
| `removeAbandonedOnBorrow` etc. | Suspected-leak reclamation | Over-aggressive timeouts killing valid slow queries |

These names apply to DBCP2-style factories; **HikariCP, Tomcat JDBC Pool, and custom factories use different names**. Never copy `maxTotal` and `maxWaitMillis` across different pools assuming they apply.

### 9.1. Example Pool with Finite Bounds

Inside a **lab app's `Context`** (never create a duplicate Context if one exists):

~~~xml
<Resource name="jdbc/Orders"
          auth="Container"
          type="javax.sql.DataSource"
          factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
          driverClassName="org.postgresql.Driver"
          url="jdbc:postgresql://db.internal.example:5432/orders"
          username="orders_app"
          password="REPLACE_WITH_MANAGED_SECRET"
          initialSize="0"
          maxTotal="15"
          minIdle="2"
          maxIdle="10"
          maxWaitMillis="500"
          validationQuery="SELECT 1"
          testOnBorrow="true" />
~~~

`maxTotal=15` and `maxWaitMillis=500` are **lab values for studying bounded waiting**, not production rules. Supply the JDBC driver on the container/factory classpath, inject secrets via managed sources, and enforce DB TLS/permissions.

Deploying 4 instances with pool 15 gives **60 potential connections**. Still count sibling pools, batch jobs, backups, admin sessions, failover/rolling surges, and real DB capacity rather than merely checking `60 < max_connections=100`.

### 9.2. Pool Wait vs. Query Time

Database time inside a request spans at least:

~~~text
Request in Servlet
  |
  +--> wait to borrow JDBC Connection (pool wait)
  |
  +--> send query and wait for DB (query/lock/network)
  |
  +--> process ResultSet, commit/rollback
  |
  +--> connection.close() -> return to pool
~~~

High pool waits alongside low query time and low DB CPU point to long-held connections, leaks, or connection creation issues. When query time and DB lock waits are also high, enlarging the pool usually worsens DB contention; optimize queries/indexes, shorten transactions, offload slow queries to batch queues, or cap concurrency instead.

## 10. Shared Pools and Fleet-Wide Totals

If two WARs in one Tomcat share a global JNDI DataSource via `ResourceLink`, they **share one pool and one failure domain** in that JVM—each WAR does not get its own separate `maxTotal`. Conversely, two local `Resource` declarations create two separate pools, multiplying total connections.

Example capacity budget to document:

~~~text
DB max_connections = 120              (assumed)
Reserve operational/admin = 15
Batch jobs + background services = 25
Tomcat candidate budget = 80

Four Tomcat nodes * 15 = 60 connections
Headroom for rolling/other pools = 20 connections
~~~

This breakdown is an **illustrative exercise**, not proof that "80 connections keeps the DB healthy". DB version, per-connection RAM, query cost, and lock contention may make even 80 connections too high. Autoscaled nodes can also open additional pools without manual config edits on existing nodes.

### 10.1. Scaling Out Replicas Also Scales Downstream Load

Scaling from 4 to 8 Tomcat nodes can:

- Double connection pools, idle connections, and startup connection bursts.
- Double total request concurrency hitting shared DBs/external APIs.
- Amplify retries and cache warm-up waves during rollouts.
- Grow shared session/temp storage demand if stateful.

Horizontal scaling helps when the bottleneck sits **inside Tomcat instances** (CPU, heap, local threads) and downstreams have headroom. When the shared DB is the bottleneck, adding pods just lines up more clients waiting on the DB.

## 11. Downstream Services: Connection Pools, Retries, and Circuit Breakers

Servlets frequently call payment, search, inventory, or identity services over HTTP/gRPC, each client library enforcing its own connection pool, concurrency limit, and timeouts. Raising Tomcat workers can:

- Raise outbound concurrent calls proportionally.
- Trigger downstream rate limits (`429`), queues, or thread exhaustion.
- Hold Servlet threads longer waiting on downstreams.
- Multiply retry load across apps/proxies/clients right when the downstream is weakest.

### 11.1. Retry Amplification

Suppose 1,000 original requests hit service A, and failed calls retry **twice**. In the worst case, downstream B sees nearly **3,000 attempts** instead of 1,000—before counting retries at other hops.

~~~text
Client (retry) -> Gateway (retry) -> Tomcat (retry) -> Downstream
                  ^                   ^
           Every hop can multiply attempts
~~~

Never let **every layer retry independently** without a shared budget. Assign retry ownership to one layer, restrict retries to eligible idempotent/keyed operations, add backoff + jitter, enforce finite timeouts, and track a retry budget. When downstreams rate-limit, raising `maxThreads` and retries spreads overload everywhere.

### 11.2. Circuit Breakers and Bulkheads

**Circuit breakers** fail fast when downstream errors/slowness cross configured thresholds, giving dependencies room to recover instead of hanging threads. **Bulkheads** isolate concurrent capacity per dependency or operation class so one slow endpoint never starves unrelated endpoints.

Place these carefully and monitor `open/half-open` states, rejection rates, latency, and success rates. Never enable a breaker without valid fallback/business semantics—payments cannot return "fake 200 OK" when downstreams fail.

## 12. HTTP/2 and Multiple Requests on One Connection

In HTTP/2, one TCP/TLS connection multiplexes multiple concurrent streams, further separating `maxConnections` from concurrently executing requests. Tomcat's HTTP/2 Upgrade Protocol exposes its own attributes:

| HTTP/2 attribute | Role | What to avoid |
|---|---|---|
| `maxConcurrentStreams` | Max active streams on **one connection** | Do not mistake for node-wide total concurrent requests |
| `maxConcurrentStreamExecution` | Concurrent stream execution threads per connection | Raising it can flood app/DB concurrency |
| `initialWindowSize` | Initial HTTP/2 flow-control window | Does not cure DB/query bottlenecks |
| `keepAliveTimeout` | Idle frame wait without active streams | Not Servlet processing duration |

Per Tomcat 11 docs, common defaults are `maxConcurrentStreams=100` and `maxConcurrentStreamExecution=20`. Those are **per-connection limits**, not node-wide caps of 20 or 100 requests. Opening stream limits increases Executor, heap, downstream, and flow-control pressure without changing TCP socket counts.

Conceptual config:

~~~xml
<!-- Nested inside a properly configured HTTP(S) Connector. -->
<UpgradeProtocol className="org.apache.coyote.http2.Http2Protocol"
                 maxConcurrentStreams="100"
                 maxConcurrentStreamExecution="20" />
~~~

Treat these numbers as starting points, not tuning goals; test on your exact Tomcat version with real HTTP/2 traffic and ALPN/TLS. If a proxy terminates HTTP/2 and speaks HTTP/1.1 to Tomcat, **Tomcat's HTTP/2 limits** are not the proxy-to-backend bottleneck.

## 13. Servlet Async and Virtual Threads Do Not Erase Downstream Bottlenecks

In synchronous Servlets on platform threads, handlers hold a worker thread throughout I/O waits. Two approaches reduce platform-thread hold costs:

- **Servlet asynchronous API:** decouples request lifecycle from holding a request thread across async phases; completing, timing out, and managing held resources remain app responsibilities.
- **Java virtual threads (JDK 21+)** with supporting Tomcat implementations: run many compatible blocking operations with far lighter thread cost than platform threads.

However:

1. Databases still execute only within their real query/connection capacity.
2. Downstream services still enforce rate limits, CPU, connection pools, and latency.
3. Request objects, sessions, buffers, and business state still consume memory.
4. Waiting operations can pile up massively without semaphores/bulkheads/deadlines.
5. Virtual threads can suffer pinning in certain constructs depending on JDK/library versions, shrinking gains.

### 13.1. Tomcat and Java Version Notes

Tomcat 11 supports `StandardVirtualThreadExecutor` and Connector `useVirtualThreads` on internal executors when running on a **JDK supporting virtual threads**. When using a separate Executor, Connector `useVirtualThreads` is ignored just like other internal-pool settings. `StandardVirtualThreadExecutor` spawns a virtual thread per task and **does not expose a `maxThreads` cap like `StandardThreadExecutor`**.

This is a **concurrency-model shift**, not free extra DB capacity. When adopting virtual threads, enforce **app/DB-level in-flight limits** and load/timeout tests. Never copy configs to JDK 17 expecting JDK 21+ virtual-thread behavior.

### 13.2. Async Timeouts Are Not Application Deadlines

`asyncTimeout` is the container's default async request timer—it does not abort hung JDBC queries or downstream calls. On timeout:

- Propagate cancellation/deadlines downstream where supported.
- Close/roll back transactions, return connections, and clean up resources.
- Prevent background work from continuing to hammer the DB after HTTP clients leave.
- Guard races between `complete()`, timeouts, and errors.

Raising `asyncTimeout` globally just to silence timeout errors retains huge state longer, **shifting load from request threads onto heap, futures, and downstreams**.

## 14. Timeouts Need Budgets, Not Synchronized Increases to Infinity

Different timeouts protect different segments. An end-to-end **3-second** client deadline might allocate an illustrative budget:

~~~text
Client end-to-end deadline:              3.0 s
  Proxy + network + serialization:        0.3 s (budget)
  Application business processing:        2.2 s (budget)
    Max JDBC pool wait:                   0.15 s
    DB query/query-lock budget:           0.70 s
    Outbound HTTP call budget:            0.80 s
    Logic/other headroom:                 0.55 s
  Additional safety margin:               0.5 s
~~~

This is an **illustrative budget**, not an auto-applied config. Parallel steps change the math, and retries must fit backoff plus extra attempts inside the remaining window. Distinguish:

| Timeout | Where applied | Do not interpret as |
|---|---|---|
| Proxy upstream connect | Opening backend connection | Business request deadline |
| Proxy read/request | Waiting for data/responses from Tomcat | JDBC pool wait cap |
| Tomcat `connectionTimeout` | Specific HTTP connection/read phases | Total Servlet execution cap |
| DBCP `maxWaitMillis` | Waiting for a free pool connection | Query execution timeout |
| JDBC driver/socket/query timeout | DB communication / statement execution per driver | Guarantee of automatic transaction rollback everywhere |
| HTTP client connect/read/call timeout | Outbound request to dependency | Cap on concurrent outbound calls |
| Servlet `asyncTimeout` | Async request lifecycle | Cancelling all background computation |

Never set everything to 60 seconds just to hide timeout errors: you turn quick failures into thousands of long-hung requests exhausting resources. Conversely, timeouts shorter than realistic SLOs trigger premature retries that saturate the system. Set timeouts from latency distributions, downstream contracts, and failure tests.

### 14.1. Work Continuing Past Timeouts

Once clients or proxies give up, Tomcat/app code **may still execute** DB/outbound calls, creating "zombie work" consuming workers and connections for vanished callers. Where safe, pass deadlines/cancellation downstream and clean up. For side-effecting transactions/payments, never cancel and retry arbitrarily without idempotency semantics.

## 15. Backpressure, Load Shedding, and Admission Control

**Backpressure** tells upstream callers to slow down or wait when downstream capacity runs out. In HTTP services, not every hop supports continuous backpressure, making **admission control** and early rejection essential once budgets fill.

Available control layers:

| Layer | Mechanism | Effect | What to measure |
|---|---|---|---|
| API gateway/proxy | Per-tenant/client rate limits, bounded queues | Blocks bursts before backend | 429/503, queue times, retries |
| LB/backend pool | Health/readiness and concurrency caps | Stops routing to saturated nodes | Backend health, in-flight, drops |
| Tomcat Executor | `maxThreads`/`maxQueueSize` | Bounds active tasks and waiters | Busy threads, rejections, task wait |
| Servlet/application | Per-endpoint or per-dependency semaphores/bulkheads | Isolates slow paths, shields DB | Permit waits/rejects, endpoint goodput |
| JDBC pool | `maxTotal`/`maxWaitMillis` | Bounds DB connection occupancy | Active, idle, waiters, borrow timeouts |
| DB/service | Connection/query budgets, quotas, lock timeouts | Shields downstream resources | CPU, wait events, query latency |

**An intentional fast reject is often far healthier than a late timeout.** HTTP `429 Too Many Requests` fits per-client/tenant rate limits; `503 Service Unavailable` fits server overload or temporary unavailability. `Retry-After` guides callers only when grounded in real recovery policies, and never guarantees compliance. Never abuse 429/503 to mask functional bugs.

### 15.1. Application-Level Bulkhead (Conceptual Example)

A Java Servlet can use a `Semaphore` to cap concurrent expensive DB queries. Pseudocode illustrates the mechanism only, omitting response mapping, metrics, and production cancellation:

~~~java
private final java.util.concurrent.Semaphore expensiveQuerySlots =
        new java.util.concurrent.Semaphore(8, true);

void runExpensiveQuery() throws Exception {
    if (!expensiveQuerySlots.tryAcquire()) {
        throw new ServiceBusyException("Too many expensive queries");
    }
    try {
        // Execute query/operation within a finite deadline.
        // Never hold permit longer than necessary.
    } finally {
        expensiveQuerySlots.release();
    }
}
~~~

`ServiceBusyException` is an **undefined illustrative type**, emphasizing that rejections must map cleanly to valid HTTP responses or business handling. Only enter `finally { release(); }` when `tryAcquire()` succeeded. If allowing brief waits, use `tryAcquire(timeout, unit)` and **measure wait duration**—never wait indefinitely.

Across multi-node Tomcat clusters, a per-JVM semaphore is not a global limit. If a downstream enforces a global limit of 60 concurrent operations, divide budgets across nodes, use centralized rate limiters, or coordinate caps during autoscaling.

### 15.2. Load Shedding Helps Yet Is Not Free

Early rejection visibly raises raw error counts on dashboards while stabilizing the remaining service, controlling p99, and keeping the database alive. Evaluate **goodput, critical-flow success rates, and user-impacting errors** rather than chasing a rigid "0% 503" vanity metric. Document policies in runbooks and keep rollback paths if shedding drops high-priority calls.

## 16. Bulkheads and Fairness Between Critical Endpoints and Heavy Jobs

A classic conflict: `/checkout` has modest traffic with strict SLOs, while `/report/export` holds JDBC connections for many seconds. Sharing one Executor and one large pool causes:

- Export jobs to consume all threads/DB connections.
- Checkout requests to queue even while CPU stays idle.
- Raising `maxThreads` simply lets more checkouts wait on the DB.
- Raising `maxTotal` increases DB lock contention from export queries.

Better solutions **cap export concurrency separately**, offload to background job queues/batch workers, route read-heavy exports to DB read replicas where appropriate, enforce per-tenant/endpoint budgets, or isolate Contexts/instances when operationally justified.

| Traffic | SLO | Test / protection policy |
|---|---|---|
| `/health/ready` | Must reflect real readiness | Avoid unnecessary JDBC/session creation |
| `/checkout` | Fast response, low errors | Prioritize capacity, idempotency, explicit deadlines |
| `/catalog/search` | Tolerates partial degradation | Cache/fallback when search dependency slows |
| `/reports/export` | Long-running, async/job suitable | Separate bounded queue, quotas, progress tracking |

Never prioritize a critical endpoint by **removing all limits** on it: even critical traffic can take down the DB if left completely unbounded.

## 17. How Do Extra Threads and Queues Consume Memory and CPU?

When lifting limits, account for resources held by:

- **Platform threads:** stack reservations, scheduler metadata, `ThreadLocal` variables, parked tasks.
- **Connections:** socket descriptors, TLS state, read/write buffers, keep-alive caches.
- **Queued tasks:** request/response references, user/session data, buffers, pending futures.
- **JDBC connections:** DB memory and processes/threads, driver state.
- **Request bodies/uploads:** buffers, multipart metadata, temp files, disk I/O.
- **HTTP/2 streams/async:** many in-flight requests over fewer TCP sockets, each carrying state.

Never multiply `-Xss * threadCount` and call it exact JVM RSS: reserved virtual stack differs from committed/resident pages, alongside heap, metaspace, direct memory, and native allocations. Still, adding threads is never resource-free.

### 17.1. Request-Header Buffer Cost Example

Tomcat HTTP Connector documentation notes that setting `maxHttpRequestHeaderSize` high causes Tomcat to retain larger request processors/buffers for reuse. For example, 1 MiB headers across 100 concurrent requests can reserve ~**100 MiB of heap** for headers alone. When raising `maxConnections`, `processorCache`, buffer sizes, and header limits simultaneously, measure worst-case memory—especially with HTTP/2 and multipart.

### 17.2. Container CPU Constraints

Containers enforce CPU quotas via cgroups. Setting `maxThreads=500` inside a 2-vCPU pod does not give the pod 500 cores. When CPU throttling hits, excess threads drive queueing, context switching, and GC overhead. Measure `CPU usage`, `CPU throttling`, run queues, GC pauses, and per-pod latency rather than sizing threads from client counts without knowing CPU budgets.

## 18. Dashboards Must Show Where Overload Shifts

Watching Tomcat `currentThreadsBusy` alone is never enough. Dashboards for key request paths should combine:

| Layer | Metrics / logs | Sign overload is shifting |
|---|---|---|
| Client/SLO | Request success, p95/p99, deadline exceeded | User latency climbs while RPS stays flat |
| Proxy/LB | Upstream queues, connect/read latency, 502/503/504, retries | Backend cannot absorb traffic |
| Tomcat Connector | `currentThreadsBusy`, `currentThreadCount`, `connectionCount`, request/error counts | Thread or connection saturation |
| Shared Executor | Active threads, queue depth, completed/rejected tasks (if exported) | Tasks queueing, rejections rising |
| Servlet/app | Time by method/endpoint, in-flight, async tasks, locks | Expensive operations hogging capacity |
| JDBC pool | Active/idle, waiters, borrow wait p95, borrow errors | Bottleneck shifted to pool |
| Database | CPU, active sessions, query p95, lock waits, IOPS, slow SQL | Bottleneck shifted to DB |
| Outbound clients | Active/idle connections, pending acquires, timeouts, 429/5xx | Bottleneck shifted to external dependency |
| JVM/OS | Heap/RSS, GC pauses, thread count, FDs, CPU throttling | Higher limits turned into memory/CPU pressure |

Exact MBean names vary across Connectors, Executors, pool factories, and versions. Tomcat commonly exposes `Catalina:type=ThreadPool,*` and `Catalina:type=GlobalRequestProcessor,*`; confirm against your exact instance. When using a shared Executor, monitor the Executor rather than assuming Connector `maxThreads=-1` means "no limit".

### 18.1. Align Counter and Duration Units

`requestCount`, `errorCount`, and many GC stats are **cumulative counters since JVM boot**. Compute rates/deltas within one process lifetime rather than stitching counters across restarts. `AccessLogValve` `%D` records milliseconds on Tomcat 9 vs. **microseconds** on Tomcat 10.1/11; prefer `%{ms}T` where supported or normalize units in log pipelines.

### 18.2. Always Watch Both Numerator and Denominator

Adding load shedding can raise raw 5xx while lowering **latency of admitted requests**. Conversely, measuring p95 only on HTTP 200 responses while dropping timeouts makes dashboards look artificially clean. Every chart must document its denominator, time window, version/instance labels, and success criteria.

## 19. How to Locate the Real Bottleneck in an Investigation

Sequence when latency spikes:

1. **Scope time window and blast radius:** routes, client cohorts, nodes, releases, proxies, Tomcat/JDK versions.
2. **Verify user-facing SLOs:** client/proxy p95/p99, errors, goodput, and retries—not just Tomcat internal duration.
3. **Read current saturation:** inbound/outbound rates, active threads, `connectionCount`, Executor queues, DB pool waiters, DB queries/locks.
4. **Capture volatile evidence:** thread dumps, JFR, and GC logs while degraded, before restarting per runbook.
5. **Trace causal chain:** if workers wait on DB, separate missing pool slots, slow queries, lock waits, and connection leaks.
6. **Form a falsifiable hypothesis:** e.g., "shortening DB connection hold time will cut pool borrow p95".
7. **Apply one bounded change:** query/index fix, app concurrency cap, pool size, or threads—never all at once.
8. **Canary + load test:** re-measure with identical traffic mix, p95/p99, timeouts, CPU, query waits, and retries.
9. **Stop/roll back** if the bottleneck shifts downstream or user SLOs worsen.
10. **Document findings:** baseline, config diff, evidence, test protocol, approver, and follow-ups.

### 19.1. Practical Symptom Triage Table

| Concurrent observations | Do this *first* | Do *not* immediately do this |
|---|---|---|
| High busy threads, high pool waits | Thread dumps, JDBC leak/query audit | Double `maxThreads` |
| High DB lock waits, low DB CPU | Find lock-holding transaction/query | Raise both pool and `max_connections` |
| Pod CPU 100%, DB idle | JFR/profile, cut work per request, check CPU quota | Triple threads |
| Sockets/FDs near cap, threads idle | Inspect keep-alive, slow clients, LB reuse | Set `maxConnections` unlimited |
| Proxy retries rising, service success dropping | Retry budgets/circuit breakers, classify 5xx | Increase retries and timeouts |
| Deep Executor queue, low CPU | Inspect blocking/locks/external I/O, queue waits | Merely raise `maxQueueSize` |
| Export endpoint slows checkout | Bulkheads, split workloads, query budgets | Share one huge pool across all routes |

## 20. Designing Load Tests to Verify Changes

Useful tests answer **did goodput under SLO rise, or did we merely buffer more queued requests?** Avoid tests measuring only raw max RPS with multi-second responses or cache-hit GETs alone.

### 20.1. Fixed Baseline Conditions

- Hold WAR/image digest, JDK/Tomcat, CPU/RAM limits, DB size, schema, and warm-up steady.
- Hold TLS termination, proxy routing, keep-alive/HTTP2 settings, auth, and cache policies steady.
- Use realistic traffic mixes: reads/writes, transactions, JSON sizes, uploads, sessions, long-running paths.
- Record DB/query timings and downstream limits; never equate tiny test DBs with production DB behavior.
- Ensure test client capacity stays unsaturated; overloaded generators skew results.

### 20.2. Closed-Loop vs. Constant Arrival Rate

In closed-loop tests, each virtual user waits for completion before sending the next request—so when the server slows, **arrival rate drops**, masking overload. Constant-arrival-rate tests enforce scheduled arrivals even during slowdowns, exposing queues and rejections clearly (while risking outages if pointed at unauthorized targets).

Suggested lab sequence:

| Phase | Target arrival rate (hypothetical) | What to observe |
|---|---:|---|
| Warm-up | 100 req/s | JIT/cache/pool readiness; excluded from steady state |
| Baseline | 200 req/s | p95/p99, RPS, all-layer metrics |
| Near saturation | 300 req/s | Do queue/pool waits begin rising? |
| Brief burst | 450 req/s for 15s | Do queues absorb and drain cleanly or linger? |
| Overload | 550 req/s for 30s | Early shedding? Goodput? Retry storms? |
| Recovery | 150 req/s | Do queues drain and metrics return to baseline? |

All figures are a **synthetic test skeleton**. Size thresholds to lab capacity and never stress-test production unapproved. Abort immediately if disk, memory, DB logs, replication lag, or latency breach safety bounds.

### 20.3. Mandatory Metrics to Compare Between A and B

1. Arrival rate, completion rate, **goodput**, success/error/timeout ratios.
2. Client p50/p95/p99 and proxy upstream latency.
3. Tomcat busy threads, `connectionCount`, queue waits/rejects, and HTTP/2 streams if enabled.
4. JDBC pool active, idle, waiters, acquisition p95, timeouts.
5. DB CPU/locks/query p95, active transactions, I/O/replication.
6. Outbound service waits/latency/retry attempts.
7. JVM CPU/GC/RSS/FDs and container throttling.
8. **Recovery time** after bursts, not just in-burst metrics.

If B raises throughput while p99, errors, and DB lock waits degrade, **B fails SLOs despite higher RPS**. Lock acceptance criteria upfront so results aren't rationalized afterward.

## 21. Example of a Controlled Change

Suppose metrics show:

- Proxy p95 900 ms, DB borrow p95 600 ms.
- Tomcat workers busy 180/200 while Tomcat CPU is 45%.
- JDBC pool active 20/20 during peak hours.
- DB lock waits spike whenever export jobs run.
- Normal queries take 70 ms; during peak exports, 550 ms.

**Hypothesis:** export reports hold DB connections/locks long, queueing ordinary requests behind them. Raising Tomcat `maxThreads` will not lower pool wait.

Controlled actions:

1. Capture stack traces/slow queries confirming where exports hold connections.
2. Cap export concurrency and move exports onto a bounded, quota-enforced background queue with timeouts.
3. Optimize queries/indexes, shorten transactions, or route reads to a replica if DB contracts permit.
4. Hold Tomcat/JDBC caps fixed temporarily; canary the change on one node or request subset.
5. Measure `pool_borrow_p95`, `checkout_p95`, DB lock waits, goodput, and rejected export calls.
6. Only once pools stop bottlenecking and CPU/threads genuinely limit capacity, revisit thread tuning.

When workloads cannot be fully split, a **separate pool** for heavy ops reduces blast radius—yet both pools still hit the same DB, so **DB capacity and priority** still require measurement and budgeting.

### 21.1. Why Not Fix Everything Together?

Raising `maxThreads`, `maxConnections`, JDBC pool, query timeouts, and retries together hides which change helped and makes targeted rollback impossible. Adjusting **one parameter/mechanism per round** preserves comparability. Where safety requires coordinated adjustments (like aligning timeout budgets with admission control), define them explicitly as **one single-hypothesis change package** rather than "opening everything".

## 22. Canary, Rollback, and Safety When Editing `server.xml`

Editing `Connector`, `Executor`, or factory attributes normally requires restarting the instance or redeploying the Context. Use tested rollout workflows—never edit every node and bounce the entire fleet simultaneously.

### 22.1. Suggested Rollout Workflow

1. Save original configs and verify your Tomcat version supports the attributes.
2. Pick one representative node; drain it from the LB safely regarding sessions/state.
3. Apply **only the targeted parameter**, avoiding "bonus tweaks".
4. Run `configtest`, start the node, confirm Executor/Connector/JMX values and readiness.
5. Route 5% traffic to the canary if supported; observe for an adequate window.
6. Ramp traffic gradually against error-budget, p95/p99, pool-wait, memory, and DB guardrails.
7. Roll back immediately if rejections/timeouts, DB lock waits, or SLOs regress.
8. Update runbooks/docs; stagger remaining node rollouts to prevent DB connection storms.

5% is illustrative only—an under-trafficked canary with unrepresentative routes yields false confidence.

### 22.2. Do Not Ignore Restart Impact

Restarting Tomcat drops in-RAM sessions, rebuilds connection pools, resets JMX counters, and triggers cache warm-up spikes on CPU and DB. Raising `initialSize` while bouncing 12 pods together floods the DB with new connections in seconds. Use readiness/startup delays, pool warm-up, LB draining, and staggered rollouts rather than mistaking startup transients for failed tuning.

## 23. Runbook When Cascading Overload Is Already Happening

During live incidents, prioritize **halting propagation, preserving evidence, and recovering**:

### 23.1. First Minutes Triage

1. Identify affected backends/services, LB routes, onset time, and latest releases.
2. Collect proxy status/latency/retries, Tomcat threads/queues, JDBC active/waits, DB CPU/locks, downstream timeouts, and OS memory.
3. Capture 1–2 thread dumps or a brief JFR snapshot if safe; avoid heap dumps or full GCs on overloaded nodes.
4. Check for retried/timed-out requests still executing; quantify retry amplification.
5. Identify recent changes: thread caps, replicas, pool sizes, timeouts, retry policies, DB migrations.

### 23.2. Targeted Pressure Relief

- On **retry storms**: throttle retries where controllable and surface clear errors to callers.
- On **heavy endpoints hogging pools**: apply per-endpoint rate limits/bulkheads or pause batch jobs per policy.
- On **one broken node**: drain that node while keeping healthy replicas serving—never bounce the whole fleet.
- On **DB lock contention**: locate the lock owner transaction and resolve at the DB per runbook rather than adding connections.
- On **memory/FD exhaustion**: trim in-flight/keep-alive caps safely and hunt leaks—never strip all limits.
- On **broad downstream outages**: shed early or degrade permitted features instead of letting every request hang to timeout.

Never disable authentication, expose admin ports, skip TLS verification, or lift parser safety caps in the name of "performance".

### 23.3. After Traffic Stabilizes

Verify backlogs drained, pool waits fell, DB active sessions normalized, and p95/p99 plus **goodput** returned to target. Document exact mitigation ("capped export concurrency" or "disabled gateway retries") rather than guessing unverified root causes. Open follow-ups for durable fixes, failure tests, and guardrails.

## 24. Anti-Patterns to Avoid

| Anti-pattern | Why dangerous | Alternative |
|---|---|---|
| Raising `maxThreads`/`maxConnections`/`acceptCount` together | Cannot tell what helped; bloats memory and queues | Measure, pick one hypothesis-backed cap |
| Setting JDBC `maxTotal` equal to Tomcat `maxThreads` | Excessive DB connections and lock contention | Budget DB connections across fleet/queries |
| Setting `maxWaitMillis=-1` on all pools | Requests hang forever | Size wait timeouts to deadline budgets |
| Raising all timeouts to 60–120s | Holds dead work longer | End-to-end deadlines and cancellation |
| Retrying at both proxy and application | Retry amplification during outages | Single retry budget with backoff/jitter |
| Using infinite queues to "drop nothing" | Explodes memory and tail latency | Bounded queues + load shedding |
| Enabling virtual threads and dropping all limits | Downstreams and heap remain bounded | Bulkheads/DB budgets, monitor in-flight |
| Adding Tomcat pods when DB is saturated | Triggers connection/cache-warm storms | Fix queries/pools/DB; scale only with headroom |
| Counting connections as active requests | Keepalive/HTTP2 breaks 1:1 math | Track streams, in-flight, busy threads |
| Watching p95 of successful requests only | Hides timeouts/drops/retries | End-to-end SLOs + errors + goodput |
| Letting exports share all checkout workers | Starves critical checkout traffic | Per-endpoint bulkheads/queues |
| Raising header/multipart limits indefinitely | Heap/memory/DoS exposure | Keep verified parser/security bounds |
| Rolling out all nodes simultaneously | Zero canary, causes DB connection storms | Staggered rollouts and rollbacks |

## 25. Hands-On Exercise: From Tomcat Queues to JDBC/DB

**Lab prerequisites:** two independent Tomcat instances, one test DB with synthetic data, optional reverse proxy, JMX/GC/access-log access, and an HTTP load generator **authorized for the lab**. Never run overload labs against production or shared real-data systems.

### Phase A — Baseline

1. Deploy an app with a fast `/catalog/items` endpoint and a DB-backed `/checkout/test` endpoint free of real side effects.
2. Record Tomcat/JDK versions, CPU/memory limits, `maxThreads`/Executor, `maxConnections`, and pool settings.
3. Run light traffic below capacity; record completed RPS, p50/p95/p99, error rates, pool borrow p95, DB query times, and active threads.
4. Configure `AccessLogValve` with `%{ms}T` on Tomcat 10.1/11 and safe correlation IDs to verify end-to-end measurements.

### Phase B — Raise `maxThreads` Alone in the Lab

1. Keep the JDBC pool small and introduce a **bounded, controlled** query delay (e.g., 150 ms).
2. Step Tomcat `maxThreads` upward on the test node **without touching the DB pool**.
3. Compare JDBC borrow p95, `currentThreadsBusy`, DB CPU/query times, completed requests, and errors.
4. Record the point where throughput stalls while in-flight/queues/waiters keep growing.

### Phase C — Intentional Backpressure

1. Revert `maxThreads` to baseline; add a bounded Executor queue or app bulkhead.
2. Drive near-capacity arrival rates followed by a time-bounded overload burst.
3. Observe whether rejections happen early vs. late timeouts, plus goodput, DB health, and post-spike recovery time.
4. If clients retry, verify retry budgets and idempotency; never retry write requests uncontrollably.

### Phase D — Enlarge Pool and Conclude

1. Only if the DB genuinely has headroom, step `maxTotal` up slightly while holding everything else constant.
2. Measure query latency/DB locks, fleet-wide connection counts, p95/p99, and goodput.
3. If DB latency worsens even as pool waits drop, document how **the bottleneck shifted**.
4. Restore lab configs, complete the comparison table, and explain which change actually improved SLOs.

### 25.1. Trainee Results Table

| Scenario | `maxThreads` | `maxTotal` | Completed RPS | Client p95 | Pool wait p95 | DB query p95 | Rejections/timeouts |
|---|---:|---:|---:|---:|---:|---:|---|
| Baseline | ... | ... | ... | ... | ... | ... | ... |
| Threads ↑ | ... | keep | ... | ... | ... | ... | ... |
| Queue bound | ... | keep | ... | ... | ... | ... | ... |
| Pool ↑ (with headroom) | keep | ... | ... | ... | ... | ... | ... |

Never pre-fill fake numbers: results depend on workload, environment, database, and generator behavior. The goal is **explaining causality**, not hunting a single magic `maxThreads`.

## 26. Production Checklist Before Raising Any Limit

- [ ] Stated exact symptom, SLO, time window, and affected nodes/releases.
- [ ] Verified whether the limit governs connections, threads, queues, DB pools, or HTTP/2 streams.
- [ ] Checked for a shared Executor rather than editing an ignored `Connector.maxThreads`.
- [ ] Measured throughput **and goodput**, client p95/p99, errors, and retries.
- [ ] Have queue wait/rejection, busy threads, pool active/wait, and DB query/lock metrics.
- [ ] Calculated fleet-wide pool totals including autoscaling and rolling-surge overlaps.
- [ ] Distinguished synchronous, async, virtual threads, keepalive, and HTTP/2 multiplexing.
- [ ] Configured deadline/timeout budgets and non-amplifying retry policies.
- [ ] Bounded all queues and connection pools rather than making them infinite.
- [ ] Preserved parser/header/upload caps required for security and memory safety.
- [ ] Isolated heavy operations from critical endpoints using admission control/bulkheads where needed.
- [ ] Tested bursts, sustained overload, slow DBs, node failovers, and recovery in the lab.
- [ ] Changed one hypothesis-backed mechanism per round (or explicitly scoped a coordinated safety package).
- [ ] Prepared canary, draining/restarts, and rollbacks avoiding connection storms.
- [ ] Did not inflate retries/timeouts to mask 502/503/504 root causes.
- [ ] Tracking CPU quotas, RSS, GC, file descriptors, and downstream capacity.
- [ ] Defined stop/rollback triggers if goodput, SLOs, or DB health degrade.
- [ ] Archived post-change evidence and assigned owners for follow-up query/architecture fixes.

## 27. Key Takeaways

- **Limits protect resources**—they are not mere obstacles to throughput. Raising them creates no extra serving capacity.
- `maxThreads`, `maxConnections`, `acceptCount`, and `maxQueueSize` control distinct queues/resources; never multiply them together blindly.
- When a Connector uses a shared Executor, Connector thread attributes no longer govern execution.
- JDBC `maxTotal` caps connection occupancy, not DB query speed; enlarging pools can worsen lock contention.
- Little's Law demonstrates that holding more waiting work can spike concurrency and latency without raising throughput.
- HTTP/2, Servlet async, and virtual threads alter thread/connection usage **without** removing DB, memory, or downstream limits.
- Bounded queues, load shedding, bulkheads, deadlines, and retry budgets protect **goodput** during overload.
- Measure all layers in the same time window: proxy, Tomcat, Executor, app, JDBC pool, DB, JVM/OS, and downstreams.
- Raise a limit only when headroom, a testable hypothesis, and canary/load-test results confirm users benefit.

## References

- [Apache Tomcat 11 — HTTP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 10.1 — HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html)
- [Apache Tomcat 11 — Executor (Thread Pool)](https://tomcat.apache.org/tomcat-11.0-doc/config/executor.html)
- [Apache Tomcat 11 — HTTP/2 Upgrade Protocol](https://tomcat.apache.org/tomcat-11.0-doc/config/http2.html)
- [Apache Tomcat 11 — JNDI Resources: DataSource Pool](https://tomcat.apache.org/tomcat-11.0-doc/jndi-resources-howto.html)
- [Apache Tomcat 11 — JNDI Datasource How-To](https://tomcat.apache.org/tomcat-11.0-doc/jndi-datasource-examples-howto.html)
- [Apache Tomcat 11 — Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Java SE — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html)
- [RFC 9110 — HTTP Semantics (429/503, retry behavior)](https://www.rfc-editor.org/rfc/rfc9110)

Good performance is not Tomcat holding the **highest number of simultaneous requests**, but the system completing **the most useful work on time** without shoving overload from Connectors into JDBC, the database, and downstream services. Setting proper limits, observing per-layer queues, and scaling **the true bottleneck** is the sustainable path forward.
