# Tracking Connections, Busy Threads, and Queues

## 1. Goal: identifying where Tomcat is bottlenecked

Apache Tomcat is a servlet container for Java web applications. An instance accepts TCP connections, parses HTTP requests, assigns worker threads to run Servlets/Filters, and connects to databases, caches, or remote APIs. When users experience timeouts, the bottleneck may sit at the **reverse proxy, kernel TCP backlog, Connector, Executor, or a downstream dependency**.

The **Monitoring** chapter focuses on three signal categories:

1. **Connections:** open sockets, idle keep-alives, new connections, limits, and accept errors.
2. **Busy threads:** worker threads actively executing tasks relative to the effective limit; reasons threads are not returning to the pool.
3. **Queues:** where requests or connections are waiting, how long they wait, and whether they time out before reaching a Servlet.

There is no single “Tomcat queue” metric representing the entire path. Increasing `maxThreads` will not fix a full TCP backlog, and increasing `acceptCount` will not make the database process faster.

Practical goals: define measurement boundaries, read MBeans/JMX and OS information, design dashboards with runbooks, test in staging, and choose optimizations matching the root cause.

## 2. HTTP request path diagram

~~~text
Browser / API client
        |
     TCP/TLS
        |
        v
Reverse proxy / load balancer
  - downstream connections
  - upstream connections
  - pending requests / retry
        |
        v
Kernel TCP listen socket
  - SYN handling
  - accept backlog
        |
        v
Tomcat Connector (NIO)
  - acceptor and poller
  - maxConnections
        |
        v
Executor / worker pool
  - busy threads
  - task queue (if available)
        |
        v
Servlet / Filter / Framework
  - application locks
  - JDBC pool wait
  - remote API latency
        |
        v
Response via proxy to client
~~~

| Waiting layer | Owning component | Common symptoms |
|---|---|---|
| Proxy/upstream | Reverse proxy or LB | Upstream wait, connect timeout, 502/503/504 |
| TCP backlog | OS/kernel | Recv-Q on LISTEN, ListenDrops/Overflows |
| Connection admission | Tomcat Connector | Open connections relative to maxConnections |
| Executor | Worker pool | Busy/max threads, pending tasks if available |
| Servlet/DB/API | Application/dependency | Traces, query wait, timeouts, BLOCKED threads |
| Client | Browser/SDK | End-to-end latency, retries, TCP connect time |

A request rejected by the proxy may **never appear** in Tomcat `requestCount`. Conversely, a request that reaches Tomcat without yet being processed by a worker may not appear in Servlet processing-time measurements. Always correlate data across multiple layers.

## 3. A TCP connection is not an HTTP request

HTTP/1.1 keep-alive allows multiple requests to share one socket:

~~~text
TCP connection #42
  GET /orders -> 200
  idle keep-alive
  GET /status -> 200
  idle keep-alive
~~~

The socket stays open when no Servlet logic is running. Under NIO, a worker thread is not necessarily held busy throughout the entire idle socket duration.

Distinguish:

- **Open/active connections:** sockets maintained by the Connector.
- **Keep-alive idle:** sockets waiting for the next request.
- **Busy worker threads:** threads actively executing tasks according to the Executor.
- **In-flight requests:** HTTP requests not yet finished; async requests may not occupy a worker continuously.
- **Throughput/RPS:** requests/second at the measurement point.
- **Latency:** delay from start timestamp to end timestamp at the same layer.

For example, 4,000 connections, 3,500 idle keep-alives, and 70 busy workers can be completely normal. These are illustrative numbers; do not compute exact idle counts by simple subtraction in systems with WebSockets, HTTP/2, and async Servlets.

## 4. Acceptor, poller, and worker in Tomcat NIO

With `org.apache.coyote.http11.Http11NioProtocol`, the conceptual flow is:

~~~text
TCP listen socket
       |
     acceptor
       |
  accepted socket
       |
    NIO poller
       |
 readable/writable event
       |
  dispatch to Executor
       |
    worker thread
       |
 HTTP / Servlet processing
       |
 socket idle or closed
~~~

- **Acceptor:** accepts TCP connections from the kernel when permitted.
- **Poller:** monitors read/write events without pinning one worker to each idle socket.
- **Executor/worker:** executes tasks requiring CPU or waiting on synchronous I/O.
- **Keep-alive:** the socket can return to the poller after a request completes.

This diagram is a learning model, not an exact description of every version, NIO2, TLS backend, WebSocket, or virtual thread Executor. When investigating, identify the Connector and Executor **actually running**.

## 5. Three key Connector parameters

| Attribute | Scope | Not to be confused with |
|---|---|---|
| `maxConnections` | Connections the Connector can accept/manage per implementation | Number of worker threads |
| `maxThreads` | Worker limit when the Connector uses its internal pool | Number of TCP sockets |
| `acceptCount` | Requested backlog for the TCP listening socket | Number of Java tasks waiting for a thread |
| `minSpareThreads` | Spare workers per pool policy | Request queue |
| `connectionTimeout` | I/O wait timeout per protocol handler logic | End-to-end SLA |
| `keepAliveTimeout` | Wait for next request on a keep-alive connection | Servlet execution time |

Experimental Connector example:

~~~xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           maxConnections="5000"
           maxThreads="200"
           minSpareThreads="25"
           acceptCount="200"
           connectionTimeout="20000"
           keepAliveTimeout="15000" />
~~~

**Do not treat this as a default production configuration.** Optimal values depend on replica count, CPU, memory, FD limits, JDBC pool, client protocol, and SLOs. Defaults and detailed semantics can also change across Tomcat branches or protocol implementations.

If a Connector references a named `<Executor>`, `maxThreads` directly on the Connector may no longer be the effective worker limit.

## 6. Reading maxConnections properly

`maxConnections` does not mean that many Java requests can run concurrently. Connections can be idle, WebSocket, multiplexed HTTP/2, or still handling TLS/HTTP.

When the connection limit is reached, Tomcat may stop accepting additional sockets immediately, leaving new connections waiting in the backlog or failing according to OS/Tomcat behavior. In some situations, requests on already-open keep-alive sockets can continue to be processed.

Associated costs:

- Each socket consumes a file descriptor, kernel buffers, and application state.
- TLS adds encryption state and buffers.
- WebSockets hold connections long-term even without holding a worker continuously.
- Proxies maintain upstream connection pools for reuse, so client socket counts may differ from Tomcat socket counts.

When connection count nears the limit while busy threads remain low, first inspect keep-alive timeouts, WebSocket session counts, HTTP/2, FD/memory, and upstream proxy connection counts; **do not rush to raise `maxThreads`**.

## 7. Busy workers, current workers, and maximum workers

Three distinct quantities:

~~~text
currentThreadsBusy = 180
currentThreadCount = 200
effectiveMaxThreads = 200
~~~

In this example, roughly 90% of worker capacity is in use if the numbers belong to the **same pool**. That alone is insufficient to conclude the cause.

Place alongside:

- RPS and p95/p99 latency.
- CPU usage/throttling and GC pauses.
- JDBC pool active/idle/waiters.
- Remote API timeouts.
- Thread states such as `RUNNABLE`, `WAITING`, `BLOCKED`.
- Executor queue depth if exposed by the implementation.

Busy workers may be waiting on the database rather than burning CPU. Raising workers from 200 to 400 when the DB pool only allows 20 connections can leave more requests stuck longer.

## 8. When using a named Executor

Tomcat supports declaring an `<Executor>` for Connectors to share:

~~~xml
<Service name="Catalina">
    <Executor name="appWorkers"
              namePrefix="catalina-exec-"
              maxThreads="200"
              minSpareThreads="25"
              maxQueueSize="500" />

    <Connector port="8080"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               executor="appWorkers"
               maxConnections="5000"
               acceptCount="200" />

    <!-- Engine and Host here -->
</Service>
~~~

This is an illustrative snippet for an Executor type supporting those attributes, **not a complete `server.xml`**.

Verify:

1. Does the Connector use an internal pool or the `appWorkers` Executor?
2. Is that Executor shared across HTTP and HTTPS Connectors?
3. Which MBean holds actual busy/current/max worker counts?
4. Is there a task queue, and is the queue bounded?
5. If the queue fills, how are requests rejected?

Parameters like `maxQueueSize` do not apply to every Executor. You cannot divide busy workers from one pool by `maxThreads` from another pool and treat it as accurate utilization.

## 9. Kernel accept backlog differs from Executor queue

~~~text
Incoming TCP connections
          |
    SYN/handshake
          |
  Kernel accept backlog  <-- acceptCount (requested)
          |
        accept()
          |
   Tomcat connection
          |
     Dispatch work
          |
    Executor task queue  <-- if used by implementation
          |
      Worker thread
~~~

- `acceptCount` relates to the requested listen backlog size, capped by OS policy such as `net.core.somaxconn` on Linux.
- The SYN backlog and accept queue are two distinct kernel mechanisms.
- The Executor task queue holds tasks waiting for a worker, not TCP handshakes.
- The proxy may have a separate upstream queue outside the JVM.

Do not label a chart “Tomcat queue = 200” simply because `acceptCount=200`. That value does not measure HTTP requests waiting inside Java.

## 10. Executor queue and impact on latency

When all workers are busy, certain Executors can hold waiting tasks:

~~~text
HTTP task ready
       |
   submit work
       |
 +-----+------+
 |            |
free worker  busy workers
 |            |
execute       v
           task queue
              |
         worker becomes free
              |
           execute
~~~

Consequences:

- Queue depth rises before HTTP 503s or timeouts spike noticeably.
- Queue wait time may not be included in latency measured inside Controllers.
- Backlogged tasks consume heap and hold references to requests.
- Clients/proxies may have already timed out before the task runs.
- Unbounded queues do not increase sustainable serving capacity.

Whether queue depth is exposed via JMX depends on the Executor/version. If no metric exists, document “no data available” and rely on proxy latency, busy threads, tracing, or additional instrumentation; do not fill in 0.

## 11. Proxy queue: failures can occur before the Servlet

~~~text
Client -> Reverse proxy -> upstream queue -> Tomcat
~~~

An HTTP 502/503/504 can be generated by the proxy:

| HTTP status | Likely area to investigate |
|---|---|
| 502 | Backend reset/connection failure or invalid response |
| 503 | No backend available, proxy limit reached, or service unavailable |
| 504 | Upstream timeout |

You cannot blame every 503 on the Tomcat worker pool. Track edge RPS, pending requests, upstream connections, retries, and connect/response times alongside Tomcat `requestCount`. When edge RPS stays high while Tomcat `requestCount/s` drops, requests may be queued or dropped at the proxy/network.

**Metrics at every layer must be verified against the actual running implementation.**

## 12. HTTP keep-alive: many connections yet few workers

HTTP/1.1 keep-alive lets multiple HTTP requests reuse one TCP connection:

~~~text
Socket #1:
  GET /api/a -> 200
  idle keep-alive
  GET /api/b -> 200
  idle keep-alive
~~~

While idle, a socket does not continuously occupy a worker thread under the NIO model. Therefore:

- High open connections can be normal when many clients keep sockets open.
- Lowering `keepAliveTimeout` frees sockets faster, but increases TCP/TLS handshakes and connection churn.
- Raising keep-alive timeout reduces reconnects, but retains FDs/memory for inactive clients.
- Proxies can maintain upstream keep-alive pools on the proxy–Tomcat leg that differ significantly from client–proxy connection counts.

Monitor open connections, idle age/keep-alive if available, new connection rate, CPU/TLS overhead, and FDs. Do not change timeouts based solely on a single connection-count chart.

## 13. HTTP/2 changes the request-to-connection ratio

HTTP/2 multiplexes multiple streams over a single connection:

~~~text
One TCP/TLS connection
  |- stream 1: GET /a
  |- stream 3: POST /b
  |- stream 5: GET /c
  |- stream 7: GET /d
~~~

Connection counts can stay low while many requests execute concurrently, so:

- Low connection count **does not mean** the application is lightly loaded.
- Busy workers and request latency can still be high.
- Concurrent stream limits and flow control become additional constraints.
- The proxy may speak HTTP/2 to browsers and HTTP/1.1 to Tomcat; the backend does not see client HTTP/2 connection counts.

During a protocol/ALPN rollout, record the version and TLS termination architecture before comparing connection counts across periods. If HTTP/2 causes connection counts to fall while RPS rises, that may be the expected result of multiplexing.

## 14. WebSocket, SSE, and async Servlets

Long-lived or asynchronous connections make counting busy threads subtle:

| Workload | TCP connection stays open? | Worker held busy continuously? |
|---|---|---|
| Synchronous Servlet executing | Usually yes | Usually yes |
| Idle HTTP keep-alive | Yes | Not needed |
| Idle WebSocket | Yes | Not needed |
| SSE/long polling | Yes | Not necessarily |
| Waiting Servlet `AsyncContext` | Possibly | Not necessarily |
| Multiplexed HTTP/2 streams | One TCP connection | May spawn multiple tasks |

When connections rise while busy threads remain low, check WebSocket client count, connection duration, idle timeouts/heartbeats, async requests, and file descriptor limits. Do not jump to concluding there is a thread shortage.

In WebSocket systems, add metrics for active sessions, close codes, reconnects, and outbound buffers/backpressure. Aggregate socket counts alone do not describe real-time experience.

## 15. JMX MBeans for measuring Connectors and workers

Tomcat provides MBeans for monitoring request processing, thread pools, and other components. ObjectNames vary by Connector, Engine/Service, version, and Executor.

| MBean group | Example ObjectName | Useful data |
|---|---|---|
| ThreadPool | `Catalina:type=ThreadPool,name="http-nio-8080"` | `currentThreadsBusy`, `currentThreadCount`, and thread limits when present |
| GlobalRequestProcessor | `Catalina:type=GlobalRequestProcessor,name="http-nio-8080"` | `requestCount`, `errorCount`, `processingTime`, `bytesReceived`, `bytesSent` |
| Executor | `Catalina:type=Executor,name=appWorkers` (config-dependent) | Threads/active/queue if exposed by implementation |
| Manager | Session Manager MBean | Active sessions, created/expired depending on Manager |
| RequestProcessor | Individual request processors | Per-request details for investigation |

Do not assume every attribute exists on every Tomcat build. If a Connector uses HTTPS, AJP, NIO2, or a custom Executor, names and exposed metrics can differ.

Proper operational procedure: **list MBeans on the running instance**, confirm attributes, units, and scope (per Connector vs. shared pool), and only then build metric mappings and dashboards. Do not design a critical metric by guessing names from a blog post.

## 16. Interpreting busy/current/max threads

Example across three timestamps:

| Time | Busy | Current | Effective max | Interpretation |
|---|---:|---:|---:|---|
| 10:00 | 25 | 75 | 200 | Plenty of idle worker capacity |
| 10:05 | 120 | 170 | 200 | Load increasing |
| 10:10 | 195 | 200 | 200 | Likely sustained worker saturation |

A commonly used ratio:

~~~text
worker utilization ≈ busyThreads / effectiveMaxThreads
~~~

Both busy and max must come from the **same pool**. If `appWorkers` Executor serves both HTTP and HTTPS, the denominator must be that Executor's limit; do not use an overridden Connector `maxThreads`.

High busy threads alone do not prove CPU-bound work. Threads may be busy waiting on JDBC pools, database queries, HTTP client timeouts, locks, or GC pauses. Correlate CPU, p95/p99 latency, RPS, errors, and dependency waits.

With virtual thread Executors on supported versions, platform thread counts/busyness have different semantics from fixed pools; do not apply traditional formulas without checking the implementation.

## 17. GlobalRequestProcessor and throughput

Commonly useful figures:

- `requestCount`: total requests counted by the Tomcat Connector.
- `errorCount`: errors as defined by the processor; not necessarily identical to all HTTP 4xx/5xx at the proxy.
- `processingTime`: cumulative processing time in the MBean's unit/semantics.
- `bytesReceived` and `bytesSent`: bytes read/written within the processor's scope.
- `maxTime` or similar data: maximum processing time recorded.

If counters are sampled on the same Connector over the same interval:

~~~text
Tomcat RPS = delta(requestCount) / delta(seconds)

Tomcat error ratio =
  delta(errorCount) / delta(requestCount)
~~~

Resets on Tomcat restarts must be handled. Use `rate`, `increase`, or equivalent functions in your time-series system when counter resets occur. Never subtract raw cumulative numbers across a restart and produce negative RPS.

When Tomcat `requestCount/s` drops while client requests keep rising, requests may be queued or rejected at the proxy, TCP layer, or upstream of Tomcat's measurement point.

## 18. Average processing time vs. p95/p99

Once you have confirmed `processingTime` is exported in milliseconds:

~~~text
delta(processingTime) = 30,000 ms
delta(requestCount) = 100 requests

Average processing time ≈ 300 ms/request
~~~

This is only an example assuming both counters match and share the same scope. **Mean does not replace p95/p99**: a few very slow requests can be hidden by many fast ones.

To observe tail latency, use histograms/tracing or per-request duration data capable of computing quantiles. Remember to separate:

- Client end-to-end latency.
- Proxy upstream connect/wait/response time.
- Tomcat/Servlet processing time.
- Database/query/remote API latency.

A Servlet returning in 20 ms does not mean the client waited 20 ms if the request sat in a proxy queue for 2 seconds.

## 19. Little's Law and capacity planning

In a relatively stable system:

\[
L \approx \lambda W
\]

Here `L` is the average number of items in the system, `λ` is throughput/second, and `W` is the average time work spends inside the **exact same system boundary**.

For example, at 100 requests/second with an average time inside the measured scope of 0.2 seconds, average concurrency is approximately 20.

Do not take this result and default `maxThreads=20`. You must account for traffic bursts, p99, queue waits, worker blocking, CPU, and headroom. If `W` is measured from the client while `L` only measures busy Tomcat workers, the two quantities do not share a boundary and cannot be combined directly.

When throughput plateaus while latency/queues climb, the system may have reached its capacity limit. Increasing queue sizes will not create sustainable throughput.

## 20. Observing the TCP listen backlog with ss

On Linux, run read-only commands in the appropriate host/network namespace:

~~~bash
ss -ltnp
ss -ltnp '( sport = :8080 )'
~~~

For `LISTEN` sockets on Linux, `ss -ltn` typically displays:

- **Recv-Q**: number of connections waiting for the application to accept at the moment of inspection.
- **Send-Q**: effective listen backlog size.

Simulated example:

~~~text
State  Recv-Q Send-Q Local Address:Port
LISTEN     0    200 10.20.10.5:8080
LISTEN   180    200 10.20.10.6:8080
~~~

The second line shows the accept queue near its limit **at sample time**. It is not the Java Executor queue. If saturation happens briefly for a few milliseconds, a single manual sample can miss it.

Try inspecting Linux counters:

~~~bash
nstat -az | grep -E 'ListenOverflows|ListenDrops'
~~~

These counters can be totals since kernel boot; check **rate of increase** and correlate with client connect errors and proxy logs. If the backlog fills and drops rise, check the acceptor, `maxConnections`, kernel backlog, FDs, and GC/process stalls.

## 21. TCP states and file descriptors

Read-only commands:

~~~bash
ss -ant
ss -s
ss -ant state established '( sport = :8080 )'
~~~

| TCP state | High-level explanation |
|---|---|
| LISTEN | Server socket waiting for TCP connections |
| ESTABLISHED | TCP connection established |
| SYN-RECV | TCP handshake in progress |
| CLOSE-WAIT | Peer sent FIN; local side has not finished closing |
| FIN-WAIT-* | Closing in progress |
| TIME-WAIT | TCP holds state after close per protocol |

No single state automatically proves Servlet workers are busy. High `TIME-WAIT` can result from connection churn; persistently rising `CLOSE-WAIT` suggests cleanup bugs but must be correlated with the process.

Track FD counts, service limits (`ulimit -n` on Linux depending on launch method), socket memory, and kernel buffers. If the FD limit is much lower than `maxConnections`, the process can hit `Too many open files` before reaching the Connector threshold.

Check both IPv4 and IPv6, because a wildcard IPv6 listener might be missed if you only filter IPv4 addresses.

## 22. Reverse proxy TLS termination creates two socket sets

~~~text
Browser -- HTTPS:443 --> Proxy -- HTTP:8080 --> Tomcat
~~~

Here:

- Browser–proxy has TLS connections owned by the edge.
- Proxy–Tomcat has separate upstream connection pooling and keep-alive.
- 2,000 client connections may use far fewer upstream sockets.
- Tomcat's `connectionCount` is neither the number of users nor browser tabs.

If the reverse proxy speaks HTTP/2 to browsers but HTTP/1.1 to the backend, Tomcat's Connector cannot explain backend socket counts using client-side HTTP/2 streams.

When analyzing request timeouts, place proxy upstream queue/connect times next to Tomcat worker/connection metrics. If the proxy blocks requests, Tomcat counters may not move at all.

## 23. OS/JVM and resource limits as the fourth layer

Beyond the Connector and Executor, track:

- CPU usage and CPU throttling when running under cgroups/containers.
- Heap usage, allocation rate, GC pauses.
- RSS/memory limits, OOM kills/restarts.
- File descriptors and socket buffers.
- Thread stack memory and native memory.
- Network packet drops or DNS issues.
- Outbound JDBC/HTTP client connection pools.

If 200 workers contend for CPU inside a Pod with a tiny CPU limit, increasing `maxThreads` to 400 may just increase context switching. Conversely, low CPU does not prove health if workers are blocked waiting on the database or locks.

OS metrics must be collected in the **exact host/Pod/network namespace**. Counting sockets from the host without scoping by Pod can merge multiple Tomcat instances and mislead analysis.

## 24. JMX/exporter: security and metric names

A JMX exporter can convert MBean attributes into time series. Metric names are not identical across systems by default: they depend on rules, the exporter, and versions.

Example **self-standardized** names, not guaranteed to exist out of the box:

~~~text
tomcat_connector_busy_threads{node="a",connector="http-nio-8080"} 185
tomcat_connector_max_threads{node="a",connector="http-nio-8080"} 200
tomcat_connector_open_connections{node="a",connector="http-nio-8080"} 3400
~~~

If these names are defined, illustrative PromQL:

~~~promql
tomcat_connector_busy_threads
/
clamp_min(tomcat_connector_max_threads, 1)
~~~

With a normalized request counter:

~~~promql
sum by (service, connector) (
  rate(tomcat_connector_requests_total[5m])
)
~~~

Do not use `rate` on the busy threads gauge. If metrics are missing, alert on scrape failure/missing series rather than turning missing data into 0.

JMX can expose administrative MBean operations, so **do not expose remote JMX publicly**. Prefer local exporters, protected network paths, TLS/auth if needed, and never give collectors Tomcat Manager credentials with deploy privileges.

## 25. Queue metrics must specify their source

A dashboard should not simply have a label `queue=12`. Specify clearly:

| Metric/concept | Source | How to read |
|---|---|---|
| Kernel listen queue | `ss` or OS exporter | Connections waiting to be accepted |
| Executor pending tasks | MBean/instrumentation if available | Java tasks waiting for a worker |
| Proxy upstream pending | Proxy/LB | Requests or connections waiting upstream |
| JDBC pool waiters | DataSource/JDBC exporter | Java threads waiting for a DB connection |
| Remote client pool pending | HTTP client metrics | Work waiting for an outbound connection |

A low queue number inside Tomcat does not mean there is no bottleneck, because work may be queuing at the proxy or database pool. Also, some queues are not exposed by default; when a metric is missing, document the measurement gap.

**Measuring the right queue is a prerequisite for tuning the right layer.**

## 26. Designing dashboards from user experience down to resources

A useful dashboard per Connector should include these rows:

| Group | Charts | Question |
|---|---|---|
| Traffic | Edge RPS, Tomcat RPS, bytes in/out | Are requests being held back before the backend? |
| Latency | End-to-end p50/p95/p99, upstream time, app duration | Which layer introduces the delay? |
| Threads | Busy/current/effective max | Is the worker pool saturated? |
| Connections | Open, maxConnections, new connection rate | Are there too many idle sockets or limits hit? |
| Queues | Proxy pending, OS Listen-Q, Executor pending if available | Where is workload queuing? |
| JVM | CPU, throttling, heap, GC, FD | Are other resource limits hit? |
| Dependencies | JDBC pool wait, DB query latency, remote API | Why are workers waiting? |
| Availability | Readiness, restarts, proxy 502/503/504 | Is there real service impact? |

Include both **per-node** and **cluster aggregate** views. One saturated node can be masked by a cluster-wide average. Each metric needs reasonable-cardinality labels like `service`, `environment`, `node`, `connector`, and `deployment_version`.

Do not use session IDs, user IDs, URLs containing customer IDs, or request IDs as metric labels. They create massive numbers of time series and can leak data.

## 27. Reading charts alongside effective limits

A line showing “busy threads=180” means little without the max:

~~~text
Node A: busy 180, effective max 200 -> 90%
Node B: busy 180, effective max 400 -> 45%
~~~

The two nodes are operating differently despite identical busy counts. Therefore:

- Collect actual configuration or reliable metadata for pool limits.
- When using an Executor, take max from the Executor rather than guessing from the Connector.
- When a canary runs a new version or different limits, split by node/version.
- When the max metric is missing, display unknown instead of a hardcoded default.
- View thread count, busy count, and CPU together to distinguish active processing from a pool holding idle threads.

For connections, also compare against `maxConnections`, FD limits, and proxy pool limits. If HTTP/2 or WebSockets change the workload, connection counts are no longer directly comparable to an HTTP/1.1-only period.

## 28. Alerting based on symptoms and causes

An alerting strategy must prevent every spike from becoming an incident:

| Level | Example condition | Action |
|---|---|---|
| Watch | Busy/max > 75% sustained, latency still within SLO | Evaluate capacity |
| Warning | Busy/max > 90% for 5 minutes **and** p95 rises | Investigate queues/dependencies |
| Critical | Client timeouts, proxy errors rise, and backend falls behind | Trigger incident runbook |
| Resource | FDs near limit, kernel listen drops rising | Investigate sockets/OS |
| Loss of visibility | Exporter scrape failed or critical metric disappeared | Fix telemetry pipeline |

Thresholds like 75%, 90%, and 5 minutes are **examples**, not universal SLOs. Choose based on baseline, autoscaling capability, p99, and system recovery time.

Do not page heavily solely because connection utilization is high on a WebSocket service designed to hold thousands of idle sockets. Check connect errors, file descriptors, memory, active sessions, and request latency.

Group alerts by shared cause; if a database outage drives busy threads high across 20 Tomcat nodes, fire one shared incident instead of 20 redundant pages.

## 29. Worker saturation due to CPU vs. blocking I/O

Two states can both show 190/200 busy workers:

**CPU-bound workload**

~~~text
Busy threads : 190 / 200
CPU          : high
JDBC wait    : low
p99 latency  : high
~~~

May be caused by JSON encoding, compression, regex, heavy computation, GC, or inefficient algorithms. Increasing `maxThreads` when CPU is already saturated can worsen context switching and drop throughput.

**Blocking I/O workload**

~~~text
Busy threads : 190 / 200
CPU          : moderate/low
JDBC wait    : high
p99 latency  : high
~~~

May be caused by slow database queries, transaction locks, remote API timeouts, or inability to borrow a JDBC connection. Adding workers just pushes more work onto the dependency and lengthens queues.

Inspect thread states, JDBC pool metrics, query latency, lock contention, CPU, and heap/GC on the same timeline. Do not conclude from a single busy-threads snapshot.

## 30. Thread dumps and Java Flight Recorder

In an authorized administrative environment:

~~~bash
jcmd <PID> Thread.print
~~~

`<PID>` is a placeholder; do not run it literally. You can use JFR or `jstack` depending on JDK and permissions.

Indicators:

- Many `RUNNABLE` workers inside the same CPU-heavy method.
- Many `WAITING`/`TIMED_WAITING` workers borrowing JDBC connections.
- Many workers `BLOCKED` on an application lock/monitor.
- Many workers waiting on network reads from a remote service.
- Workers idle while clients get connect timeouts: inspect proxy, listen backlog, `maxConnections`, or network.
- Long GC pauses coinciding with request timeouts.

Thread names like `http-nio-8080-exec-*` are hints, not substitutes for reading stacks. With a named Executor, thread names may differ.

Thread dumps and JFR recordings can contain class names, endpoint addresses, queries, or sensitive data. Collect only in a controlled way, store in protected locations, avoid excessive dumps that cause overload, and never share raw diagnostic artifacts publicly.

## 31. CPU throttling, GC, and memory skew metrics

In Kubernetes/containers, also observe:

- CPU usage **and** throttling when CPU limits are set.
- JVM heap/GC pauses and allocation rate.
- Container RSS/memory limit, OOM kills, and restart counts.
- Native memory for thread stacks, TLS buffers, and socket resources.
- FD limits, socket buffers, and network drops.
- Node-specific issues such as DNS or disk I/O.

For example, a Pod limited to 1 CPU running a CPU-bound workload will not double CPU capacity by raising workers from 200 to 400. For a database-bound workload, raising CPU limits will not cure JDBC pool waits either.

Measure per Pod/instance rather than only cluster-average CPU; one misconfigured node or one node under GC pressure can drive tail latency even when the cluster average looks good.

## 32. Signal-based diagnostic runbook

| Symptom | Possible cause | Next step |
|---|---|---|
| High busy, high CPU, flat RPS | CPU-bound code or throttling | CPU/JFR, GC, cgroup limits |
| High busy, low CPU, high JDBC wait | DB pool/query/lock | Pool active/waiters, DB latency |
| High connections, low busy | Keep-alive, WebSocket, async, HTTP/2 | Idle age, protocol distribution, FD |
| Listen-Q near full, drops rising | Kernel accept backlog/connection admission | `maxConnections`, acceptor, OS limits |
| Executor pending rising | Slow workers or insufficient capacity | Thread dumps, dependency waits |
| Proxy 504 rising, Tomcat RPS flat | Upstream queue/network/proxy timeout | Proxy logs/metrics and backend health |
| `CLOSE-WAIT` rising | Incomplete socket cleanup | App network code/lifecycle |
| FD count rising without dropping | Socket/file leak or long-held connections | FD breakdown, GC, keep-alive |
| One node failing, others fine | Config drift, GC, network, pool leak | Per-node dashboard and version |
| Whole cluster failing | Shared dependency or edge | DB/Redis/IAM/proxy/network |

Follow the order **client → proxy → TCP/Connector → Executor → Servlet → dependency**. Do not raise Tomcat limits when requests are not even reaching Tomcat.

## 33. Which parameter to raise, and under what conditions?

**If `maxConnections` is near full:** verify which sockets hold resources longest, whether there are many idle keep-alive/WS connections, whether FD/memory suffice, and how proxy reuse behaves. Only then increase `maxConnections` or adjust connection lifetimes.

**If busy workers are near max and CPU has headroom:** first find why workers are busy. If the bottleneck is genuine thread concurrency and downstream can handle the load, consider increasing effective `maxThreads` via canary.

**If Executor queue is growing:** prioritize reducing service time, curbing retry storms, enforcing sensible queue/admission bounds, and optimizing dependencies. Unbounded queues do not create throughput.

**If the accept backlog is full:** check OS listen queues, `ListenDrops`, `maxConnections`, acceptor stalls, burst traffic, and proxy connection pooling; increasing `acceptCount` only helps within kernel/Connector support and will not fix slow workers or a slow DB.

**If JDBC pool wait is high:** optimize queries/transactions, size the pool across the cluster, apply timeouts, and bound concurrency; do not jump straight to increasing `maxThreads`.

All changes must be measured before/after for throughput, p95/p99, errors, memory, and downstream load, with a rollback plan ready.

## 34. Readiness, autoscaling, and avoiding self-inflicted outages

An instance can still pass liveness while failing readiness if it cannot accept new requests under the application contract. However, do not make liveness depend directly on the database if a temporary outage would cause the orchestrator to restart every Tomcat instance.

When autoscaling:

1. CPU-based autoscaling can miss I/O-bound workloads.
2. RPS/latency/queue metrics can help if measured accurately.
3. Scaling Tomcat out increases total JDBC pool connections, potentially exceeding DB `max_connections`.
4. New replicas need bootstrap/health `READY` before receiving traffic.
5. Scale-in must drain HTTP requests and sessions/WebSockets per policy.
6. When a shared dependency is overloaded, adding replicas and retries can worsen the outage.

Do not use a brief `busyThreads > 90%` spike to automatically pull every node out of the load balancer. Separate sustained overload, brief GC pauses, and shared dependency outages while protecting cluster recovery capacity.

## 35. Lab exercise: load measurement on staging

**Goal:** understand why socket counts, busy workers, and queues do not scale identically. Only run on systems you are authorized to administer and within load limits.

### Preparation

1. Run NIO Tomcat with a test app having a lightweight endpoint and a bounded slow-I/O endpoint.
2. Record effective Connector, Executor, and `maxConnections`/`maxThreads`/`acceptCount`.
3. Collect JMX ThreadPool/GlobalRequestProcessor, proxy logs, OS listen queue, FD, CPU, and GC.
4. If using JDBC, monitor borrow wait and query latency.
5. Choose maximum staging load, duration per run, and a safe stop switch.

### Experiment A: lightweight endpoint

Step up concurrency gradually. Observe RPS, p95/p99, busy/max, CPU, connection count, and errors. Identify where throughput begins to plateau.

### Experiment B: slow dependency

In the lab, simulate a slow remote API or database with finite timeouts. Busy workers may climb even while CPU stays low; queues and p99 climb afterward. Never intentionally stress a production database.

### Experiment C: idle keep-alive/WebSocket

Hold an authorized number of idle sockets; compare connection counts with busy threads and FDs. Experiment with changing `keepAliveTimeout` in the lab to observe the trade-off between socket reuse and connection churn.

### Experiment D: proxy queue

Limit backend concurrency on a test proxy or simulate a low-capacity node. Compare client timeouts, proxy pending, Tomcat RPS, and kernel listen queue. Do not flood networks or scan ports outside authorized scope.

Recording table:

| Phase | RPS | p95/p99 | Busy/max | Open conn | Queue/Listen-Q | Error |
|---|---|---|---|---|---|---|
| Baseline | Measure | Measure | Measure | Measure | Measure | Measure |
| Medium | Measure | Measure | Measure | Measure | Measure | Measure |
| High | Measure | Measure | Measure | Measure | Measure | Measure |
| Recovery | Measure | Measure | Measure | Measure | Measure | Measure |

Do not treat `/health` load-test numbers as the capacity of business SQL endpoints. Health endpoints are typically far lighter.

## 36. Timeline of a typical incident

~~~text
10:00  Edge RPS 1000, busy 70/200, p95 120 ms
10:05  Database query latency increases
10:06  JDBC borrow wait increases, busy 190/200
10:07  p95 increases to 1.5 seconds, proxy pending increases
10:08  Client timeouts and proxy 504s increase
10:10  Tomcat requestCount/s drops
10:12  Database recovers, backlog gradually drains
~~~

This simulated data shows that Tomcat RPS dropping at 10:10 **does not mean** clients stopped sending requests. Requests may be queuing or rejected ahead of the backend.

Increasing `maxThreads` from 200 to 400 could send even more requests contending on the slow database. Focus remediation on queries/DB/pools, limiting retries, and admission first, then evaluate worker capacity afterward.

During investigation, inspect the deployment timeline, proxy logs, Tomcat metrics, JVM/GC, database, and upstream APIs as a single time-aligned event sequence.

## 37. Misconceptions to avoid

**“10,000 connections require 10,000 workers.”** False with NIO/keep-alive/WebSocket/HTTP2.

**“acceptCount is the number of HTTP requests waiting in Java.”** False; it is the requested listen backlog in the kernel.

**“currentThreadCount equals currentThreadsBusy.”** False; a pool can retain many idle threads.

**“Connector maxThreads is always the effective limit.”** Not necessarily if a shared Executor or different thread model is used.

**“Low CPU means the server is healthy.”** False when threads are blocked on DB, APIs, or locks.

**“Tomcat RPS dropped so users stopped sending requests.”** Not necessarily; proxies/networks may be queuing requests.

**“Increasing queue size increases throughput.”** No; longer queues raise latency and memory usage, while throughput depends on service capacity.

**“Every Tomcat exposes JMX queueSize.”** False; metrics depend on Connector/Executor/version.

**“Just expose JMX publicly to monitor.”** No; JMX can grant administrative privileges and must be protected.

## 38. Production monitoring checklist

**Architecture and configuration**

- Know exact Tomcat/Java versions, Connector protocol, and Executor type in use.
- Confirm effective `maxThreads`, `maxConnections`, and `acceptCount`.
- Distinguish HTTP/1.1, HTTP/2, WebSocket, Servlet async, and keep-alive traffic.
- Know the TLS termination point and reverse proxy connection pooling.
- Calculate limits per instance and across the cluster, including during rolling updates.

**Collection**

- JMX ThreadPool/Executor: busy/current/max and queue if available.
- GlobalRequestProcessor: `requestCount`, `errorCount`, `processingTime`, bytes.
- Proxy: edge/upstream RPS, pending, connect/response latency, and 502/503/504.
- OS: listen backlog, ListenDrops/Overflows, TCP states, FD limits.
- JVM: CPU/throttling, heap, GC pauses, RSS, and process restarts.
- Dependencies: JDBC wait/active, SQL/remote API latency, DB locks.
- Verify metric names, units, gauge/counter types, and reset/missing semantics.

**Operations**

- Maintain per-node and cluster aggregate dashboards, plotting limits beside measured values.
- Alert on user impact, latency/errors, and sustained saturation.
- Do not turn missing metrics into 0.
- Maintain runbooks for accept backlog, Executor queue, thread blocking, and DB pool exhaustion.
- Collect JFR/thread dumps only with authorization and protect the data.
- Load test in staging within approved budgets.
- Canary and measure before/after changing Connector/Executor settings; prepare rollbacks.
- Never expose Tomcat Manager, JMX, or sensitive metrics endpoints publicly.

## 39. Conclusion

Effective Apache Tomcat monitoring requires clearly separating **open TCP connections**, **busy worker threads**, and **queues sitting at different layers**. `maxConnections`, `maxThreads`, and `acceptCount` are three distinct boundaries; misunderstanding them can cause a configuration tweak to merely shift a bottleneck to the next layer instead of improving the system.

A reliable dashboard pairs JMX ThreadPool/Executor and GlobalRequestProcessor metrics with proxy metrics, kernel backlogs, JVM CPU/GC, JDBC pools, and client-side latency. When an incident happens, ask “where are requests waiting?” before asking “which parameter should we raise?”. **The goal of monitoring is not just knowing Tomcat is near a limit, but explaining why and choosing changes that genuinely improve throughput, tail latency, and stability of Java applications in production.**
