# maxConnections, acceptCount, and Connection Queuing Points

When Apache Tomcat receives many concurrent connections, not every connection is processed immediately. Some may wait in the operating system's TCP queue, some have been accepted by Tomcat without an available request thread yet, and others are being processed by a Servlet or waiting on a database and downstream services. To tune a Connector properly, distinguish **maintained connections**, **concurrently processable requests**, and **the queue length for pending connections**.

Three parameters often mentioned together are:

- `maxConnections`: limits the number of connections the Connector manages at a given time.
- `maxThreads`: limits concurrent request-processing threads when the Connector uses an internal thread pool; if a separate Executor is attached, thread settings belong to that Executor.
- `acceptCount`: backlog length for incoming TCP connection requests waiting to be accepted when processing capacity is busy.

`acceptCount` does not let Tomcat process more requests. It only determines how long the system can absorb a short-lived burst of incoming connections before clients start hitting timeouts or refusals. If you enlarge the queue without changing downstream processing capacity, wait times can grow longer.

## 1. Which queuing points does a connection pass through?

For an HTTP request over TCP, the high-level path can be described as follows:

```mermaid
flowchart TD
    C[Client or reverse proxy] --> N[Network and TCP handshake]
    N --> K1[Kernel SYN queue]
    K1 --> K2[Kernel listen accept backlog]
    K2 --> A[Tomcat Acceptor]
    A --> MC{maxConnections slot available?}
    MC -->|Yes| P[Poller / Endpoint manages socket]
    MC -->|No| W[Wait for connection slot to free]
    W --> P
    P --> Q[Request dispatched]
    Q --> E[Executor or request thread pool]
    E --> S[Filter and Servlet processing]
    S --> D[Database, HTTP client, dependent services]
    D --> R[Response returned to client]
```

This is a conceptual diagram. Details of accept, poller, and dispatch depend on the Connector implementation—such as NIO, NIO2, or APR/native—and the Tomcat version. Even so, it shows that a request may wait at several distinct layers:

1. **TCP handshake:** client and server establish a connection. Incomplete handshakes may sit in the kernel's SYN queue.
2. **Listen backlog:** TCP connections that completed the handshake but whose socket the application has not yet called `accept()` on can wait in the kernel's accept queue.
3. **Connector connection limit:** Tomcat manages open sockets according to `maxConnections`. When the limit is reached, acceptance of new connections is throttled until a slot frees up.
4. **Request dispatch and worker:** the socket exists, but the request must be dispatched to a thread or Executor for processing.
5. **Application and dependency layer:** the Servlet may continue waiting on a database connection pool, HTTP client pool, message broker, or application lock.

These queues have different units and operate at different stages. You cannot add `acceptCount + maxConnections + maxThreads` to deduce how many requests are being served. A keep-alive socket may have no request running; an active request may be waiting on a database; an HTTP/2 connection may carry multiple concurrent streams.

## 2. Distinguishing the three key parameters

| Parameter | Unit / limited target | What does it control? | When the limit is reached |
|---|---|---|---|
| `maxConnections` | Network connections managed by the Connector | Number of concurrent sockets the endpoint allows to maintain/process | New connections must wait for a slot or wait in the backlog; when no space remains, clients may time out or be refused |
| `maxThreads` | Worker threads | Number of request tasks that can execute concurrently using that thread pool | Requests must wait to be dispatched or wait for a free worker; latency rises |
| `acceptCount` | Pending connection requests in the listen backlog | Ability to absorb connection bursts before the application accepts them | The kernel may refuse new connections or clients time out |

### 2.1. `maxConnections`: concurrent socket limit

`maxConnections` caps the number of connections the Connector can manage simultaneously. With NIO/NIO2, an open socket does not mean a thread is held continuously. Tomcat uses non-blocking I/O and a poller to monitor sockets; a worker thread is normally used when there is a request to process.

That means a Connector can maintain more connections than `maxThreads`, especially when many clients hold HTTP keep-alive connections open without sending requests at that moment. For example, 5,000 keep-alive sockets may be open while only 100 requests actually need worker threads at a given instant.

When `maxConnections` is reached, Tomcat throttles accepting new connections until a slot is released. New connections may wait in the OS backlog; if the backlog is also full, clients may receive `Connection refused`, a timeout, or a connection error depending on network state and OS.

Points to note:

- A value of `-1` generally indicates no limit enforced at the Connector level; do not interpret that as the OS having infinite resources.
- Default values depend on the Connector implementation and Tomcat version. Check the documentation for your exact running version.
- Keep-alive connections still consume sockets, file descriptors/handles, and memory even when not holding a worker thread while idle.
- A reverse proxy can multiplex or pool many client connections into a different number of backend connections; user count does not equal the socket count Tomcat sees.
- HTTP/2 multiplexes many streams over a single TCP connection. `maxConnections` counts transport-layer connections, not HTTP/2 streams or active requests.

### 2.2. `maxThreads`: concurrent request-processing capacity

`maxThreads` limits the number of worker threads in the Connector's internal thread pool. Each synchronous request needs a worker during processing. If all workers are busy, new requests must wait to be handled. With Servlet asynchronous processing, the application can call `startAsync()` and release the worker thread while waiting on I/O; the `AsyncContext` remains active and can be dispatched again to continue processing. Thus, the number of active async requests does not necessarily equal the number of busy worker threads either.

For example, an application has `maxThreads=200`, and each request holds a worker for 1 second waiting on the database. Under ideal conditions, that limit corresponds to roughly 200 concurrently processing requests; actual throughput also depends on CPU, I/O, locks, dependencies, and processing time.

Raising `maxThreads` can help utilize CPU when workloads frequently block on I/O, but setting it too high carries costs:

- Every thread consumes stack and native resources; a large thread count increases memory usage.
- Context switching increases when too many runnable threads exist.
- Databases and downstream services can become overwhelmed by too many concurrent requests.
- When dependencies slow down, many threads held waiting make recovery harder.

If a separate `<Executor>` is used, threads are governed by that Executor. In that case, `maxThreads` set on the Connector no longer controls the thread pool; adjust the Executor referenced by the `executor` attribute.

### 2.3. `acceptCount`: TCP connection backlog

`acceptCount` is the queue length for incoming connection requests when the Connector's processing capacity is busy. For a TCP endpoint, Tomcat passes this value to the OS listen/bind mechanism as the backlog. When the backlog is full, the OS may refuse new connections or clients must wait until they time out.

A backlog is useful during brief bursts: many clients open connections over a short period, and the server's accept capacity frees up quickly afterward. If incoming load exceeds serving capacity over a sustained period, the backlog will fill regardless of how large it is set.

The backlog is not an HTTP request queue inside the application. Nor is it the limit on total open sockets. Once a connection is accepted and becomes a socket managed by Tomcat, it falls under `maxConnections`; subsequent requests on that socket are dispatched to workers or an Executor.

On Linux, the effective backlog value may be capped by `net.core.somaxconn`. The SYN queue for incomplete handshakes is a separate mechanism, related to TCP parameters such as `net.ipv4.tcp_max_syn_backlog`. Do not change `somaxconn` or `tcp_max_syn_backlog` blindly just because `acceptCount` looks small.

## 3. HTTP Connector configuration examples

An illustrative NIO configuration:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxConnections="8000"
    maxThreads="300"
    acceptCount="200"
    connectionTimeout="10000"
    keepAliveTimeout="15000"
    maxKeepAliveRequests="100" />
```

Meaning:

- `maxConnections="8000"`: allows the Connector to manage up to roughly 8,000 concurrent connections per endpoint limits.
- `maxThreads="300"`: internal thread pool has at most 300 workers handling concurrent requests.
- `acceptCount="200"`: sets the incoming connection request backlog to 200; effective value also depends on OS limits.
- `connectionTimeout="10000"`: limits the initial wait time for the client to send the request line after the connection is accepted, in milliseconds.
- `keepAliveTimeout="15000"`: time to wait for the next request on a keep-alive connection.
- `maxKeepAliveRequests="100"`: limits the number of requests served on a keep-alive connection before closing it; verify exact value and behavior per version.

This is only an example to explain the parameters, not a universal optimal configuration. Real values must be based on measured load, Connector type, reverse proxy, OS limits, and database capacity. Do not raise all three parameters at once and assume the system has scaled.

### 3.1. Using a dedicated Executor

To share a thread pool across multiple Connectors, declare an Executor:

```xml
<Executor
    name="tomcatThreadPool"
    namePrefix="catalina-exec-"
    maxThreads="300"
    minSpareThreads="25" />

<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    executor="tomcatThreadPool"
    maxConnections="8000"
    acceptCount="200"
    connectionTimeout="10000" />
```

In this example, `maxThreads` and `minSpareThreads` belong to the Executor. The Connector uses the Executor via the name `tomcatThreadPool`. When multiple Connectors share an Executor, their combined request load competes for the same worker pool; account for aggregate workload rather than treating each Connector as having its own pool.

An Executor can have its own task queue. This queue is distinct from the TCP listen backlog `acceptCount`. If the Executor's queue is too large, requests can wait a very long time and consume memory without producing obvious connection errors. Monitor queue length, wait time, and task rejection policy for the active Executor configuration.

## 4. Keep-alive, timeouts, and open connection count

HTTP keep-alive allows reusing a single TCP connection for sequential requests in HTTP/1.1. This lowers TCP and TLS handshake overhead, but keeps sockets open longer.

Related parameters:

| Parameter | Role | Impact |
|---|---|---|
| `connectionTimeout` | Time to wait for initial request line after accepting connection | Too long can tie up slow connections; too short can affect clients on slow networks |
| `keepAliveTimeout` | Time to wait for the next request on a keep-alive connection | Too long increases idle sockets; too short increases reconnects and TLS handshakes |
| `maxKeepAliveRequests` | Maximum requests on a keep-alive connection | Limits connection lifetime by request count |
| `maxConnections` | Total connections managed by the Connector | Includes active connections and many idle keep-alive connections |

Setting `keepAliveTimeout` too large can allow many idle sockets to consume `maxConnections`. Setting it too small can force reverse proxies and clients to reopen connections frequently, increasing CPU for TLS and TCP handshakes. Coordinate timeouts across clients, load balancers/reverse proxies, and Tomcat; proxy timeouts typically need to be larger than or compatible with backend timeouts per the chosen strategy.

HTTP/2 features multiplexing: multiple streams can operate concurrently over one TCP connection. Therefore, socket count does not directly reflect concurrent requests. With HTTP/2, also evaluate concurrent stream limits, flow control, TLS load, and worker capacity; do not use `maxConnections` as a stream limit.

## 5. Queuing points outside Tomcat

Once the Connector accepts a connection and a request thread begins running, the request may still have to wait on other resources:

```mermaid
flowchart LR
    A[Tomcat worker thread] --> B{Database connection available?}
    B -->|Yes| C[Run SQL]
    B -->|No| D[Wait on DB pool]
    D --> B
    C --> E{HTTP client connection available?}
    E -->|Yes| F[Call another service]
    E -->|No| G[Wait on HTTP client pool]
    G --> E
    F --> H[Return response]
```

For example, Tomcat has 300 worker threads while the `DataSource` permits only 30 database connections. If 200 requests query the DB simultaneously, many requests will wait on the connection pool. Raising `maxThreads` to 600 may increase the number of requests waiting on the DB while database throughput remains unchanged.

Common external queuing points:

- **Database pool:** max connections, acquisition wait time, and query duration.
- **HTTP client pool:** per-upstream connection limits, connect timeout, and response timeout.
- **Message broker:** consumer limits, prefetch, and message processing rate.
- **Locks or synchronized sections:** requests contending on the same data structure.
- **CPU:** heavy processing, encryption, compression, or garbage collection keeping worker threads busy longer.
- **File and network I/O:** synchronous operations or slow external services.

Therefore, when `currentThreadsBusy` is high, check thread dumps and dependency wait times to determine whether workers are running on CPU or blocked. Looking at busy thread count alone is not enough to conclude `maxThreads` should be increased.

## 6. Estimating concurrency capacity

A useful formula from Little's Law is:

\[
L = \lambda \times W
\]

Where:

- \(L\): average number of requests in the system.
- \(\lambda\): request arrival rate, in requests/second.
- \(W\): average time a request spends in the system, in seconds.

For example, if the system receives 300 requests/second and average processing time is 0.2 seconds:

\[
L = 300 \times 0.2 = 60
\]

That means on average roughly 60 requests are being processed or waiting. This estimates request concurrency; open socket count may be much higher due to keep-alive, or lower than concurrent requests in the case of HTTP/2 multiplexing.

To choose limits:

1. Measure request rate, average latency, and p95/p99 under realistic load.
2. Measure concurrent requests, established sockets, and idle keep-alive connections.
3. Determine limits for database pools, HTTP client pools, CPU, RAM, and file descriptors.
4. Set `maxThreads` according to request and dependency capacity; set `maxConnections` according to concurrent sockets to sustain.
5. Set `acceptCount` to intentionally absorb brief bursts; do not use it to mask sustained overload.
6. Run load tests with production-like traffic patterns, monitoring latency, errors, and queues at every layer.

## 7. Observing queues and limits

### 7.1. Metrics inside Tomcat

Via JMX, Connector/ThreadPool and GlobalRequestProcessor MBeans can expose metrics such as:

| Metric | Meaning |
|---|---|
| `currentThreadCount` | Current worker thread count |
| `currentThreadsBusy` | Busy worker thread count |
| `maxThreads` | Worker thread limit of the pool |
| `connectionCount` | Connections currently tracked, if provided by the MBean/endpoint |
| `requestCount` | Total requests processed during the MBean's lifetime |
| `processingTime` | Total request processing time as measured by the MBean |
| `maxTime` | Maximum processing time recorded |
| `errorCount` | Number of requests recorded as errors |

ObjectName patterns and available attributes can vary by version, Connector, and Executor usage. Typical MBean names include `Catalina:type=ThreadPool,name="http-nio-8080"` and `Catalina:type=GlobalRequestProcessor,name="http-nio-8080"`; inspect the live MBeans on the instance rather than assuming names are identical everywhere.

Notable warning signs:

- `currentThreadsBusy` stays close to `maxThreads`: the request thread pool may be saturated.
- `connectionCount` approaches `maxConnections`: the Connector is running low on socket slots.
- Latency climbs while busy threads remain low: bottlenecks may be in accept/backlog, proxy, network, or requests not yet dispatched.
- High busy threads paired with high DB pool wait time: the bottleneck may be the database.
- Rising error rate alongside `Connection refused` or timeouts: check backlog, listener, connection limits, and upstream.

### 7.2. Observing backlog on Linux

The following command displays listening sockets:

```bash
ss -lntp
```

For sockets in `LISTEN` state, the `Recv-Q` column generally shows completed connections waiting for the application to accept; `Send-Q` shows the maximum configured/applied backlog for the listener. This is a kernel snapshot at sampling time, not HTTP requests queued in the Tomcat worker pool.

Check backlog limits:

```bash
sysctl net.core.somaxconn
sysctl net.ipv4.tcp_max_syn_backlog
```

These two values relate to different TCP queues. `somaxconn` can cap the backlog requested by the application; `tcp_max_syn_backlog` relates to the queue of incomplete handshakes. The OS, kernel, and network configuration can make the effective value differ from `acceptCount` in `server.xml`.

Check the service's file descriptor limit:

```bash
cat /proc/<PID>/limits | grep -i 'open files'
ls /proc/<PID>/fd | wc -l
```

Each socket typically consumes one file descriptor. If `maxConnections` is set high while `LimitNOFILE` or the process limit is too low, Tomcat may hit socket/file open errors before reaching the configured limit.

### 7.3. Observing on Windows

You can check listening sockets and PIDs with:

```powershell
Get-NetTCPConnection -State Listen |
    Select-Object LocalAddress, LocalPort, OwningProcess

Get-NetTCPConnection -State Established |
    Group-Object LocalPort |
    Select-Object Name, Count
```

These commands show connection counts per port and identify the process owning the listener. To inspect queues and backlog more deeply, use Windows TCP monitoring tools or appropriate network tracing tools; do not infer exact `acceptCount` solely from Established connection counts.

## 8. Common overload symptoms

| Symptom | Possible bottleneck | What to check |
|---|---|---|
| Clients receive `Connection refused` | No listener, full backlog, or firewall refusal | Check listening port, `acceptCount`, OS backlog, and firewall |
| Client connect timeout | Overloaded backlog/handshake, slow network or proxy | Measure connect time at client and proxy; inspect TCP queues |
| Tomcat has many connections but few busy threads | Many idle keep-alive sockets or connections awaiting requests | Check `keepAliveTimeout`, `maxConnections`, and proxy pooling |
| Busy threads constantly hit `maxThreads` | Saturated worker pool or slow dependencies | Check thread dumps, DB pool wait, HTTP client, and CPU |
| Raising `acceptCount` worsens latency | Requests wait longer in queue during sustained bursts | Measure queue wait and shed load / scale out instead of raising backlog |
| `Too many open files` errors on Linux | Low file descriptor limit | Check `/proc/PID/limits`, systemd `LimitNOFILE`, and socket count |
| More threads do not raise throughput | Saturated CPU, lock contention, or dependency limit | Check CPU, GC, thread dumps, and downstream pools |
| Backend Tomcat is healthy but proxy reports 502/504 | Proxy timeout, backend connection pool, or wrong health check | Compare proxy metrics and backend response times |

## 9. Safe tuning workflow

Changing connection limits should follow a repeatable measurement loop:

1. **Establish a baseline:** record request rate, p50/p95/p99 latency, error rate, busy threads, connection count, CPU, heap, DB pool, and socket state.
2. **Pinpoint the bottleneck:** distinguish worker exhaustion, connection slot exhaustion, full backlog, file descriptor limits, or slow dependencies.
3. **Select one parameter:** adjust `maxConnections`, `maxThreads`, `acceptCount`, or a timeout based on a concrete hypothesis; avoid changing everything at once.
4. **Verify OS limits:** backlog cap, open files, socket/port capacity, memory, and CPU.
5. **Controlled load test:** ramp load in steps while keeping workload and measurement duration steady; monitor client, proxy, Tomcat, and database together.
6. **Evaluate:** did throughput increase, did p95/p99 worsen, and how did error rate and queue wait change?
7. **Deploy with rollback readiness:** keep the previous config, update node-by-node or via rolling restart, and verify health after each change.

Do not set an enormous `acceptCount` just to hide errors from clients. If processing capacity is 500 requests/second while arrival load stays at 900 requests/second, the queue will fill until exhausted; a huge backlog only delays rejections and can cause clients to time out after waiting a long time.

When a single node consistently hits limits despite optimizing requests and dependencies, consider scaling out additional Tomcat instances behind a load balancer. Scaling out also requires checking total database connection pool usage and centralized limits; adding nodes can multiply database connections rapidly if each node maintains a large pool.

## 10. Worked example

A service receives about 400 requests/second. Average processing time is 250 ms, while p95 is 900 ms. Each request typically calls the database; each Tomcat instance's DB pool has at most 40 connections. Tomcat is configured with `maxThreads=200`, `maxConnections=8000`, `acceptCount=100`.

By Little's Law, the average number of requests inside the system is approximately:

\[
L = 400 \times 0.25 = 100
\]

The figure 100 is an estimated average concurrency, not a mandate to set `maxThreads=100`. Slow p95 requests can push concurrent requests higher during peak periods. Meanwhile, only 40 requests per instance can hold a DB connection simultaneously; remaining requests may wait on the pool.

If `currentThreadsBusy` stays at 180–200 and thread dumps show many threads waiting to acquire a DB connection, raising `maxThreads` from 200 to 400 could lengthen the DB wait queue. First investigate query time, pool wait, cluster-wide DB connections, and database capacity. If `connectionCount` is only around 1,000 and busy threads are low, raising `maxConnections` to 12,000 will not solve the problem.

If a brief burst over several seconds causes `ss -lnt` to show listener `Recv-Q` approaching `Send-Q`, adjusting backlog and OS limits may be appropriate after confirming the acceptor is falling behind. If queues grow continuously over long periods, reduce arrival rate, optimize processing, or scale out; increasing the backlog only postpones when connections get rejected.

## 11. Pre-change Connector checklist

- [ ] Identified the active Connector implementation (NIO, NIO2, or APR/native) and Tomcat version.
- [ ] Distinguished `maxConnections`, `maxThreads`, `acceptCount`, and the Executor queue.
- [ ] Measured active/idle sockets, request concurrency, and busy threads.
- [ ] Checked `keepAliveTimeout`, `connectionTimeout`, and reverse proxy connection pooling behavior.
- [ ] Checked OS backlog limits and file descriptor limits.
- [ ] Identified which DB pool, HTTP client pool, or dependency could become the bottleneck.
- [ ] Load-tested with a representative workload and monitored p95/p99, error rate, and throughput.
- [ ] Prepared the previous configuration, rolling restart plan, and rollback procedure.

## Conclusion

`maxConnections` caps the sockets managed by the Connector, `maxThreads` caps the request workers able to run concurrently, and `acceptCount` controls the backlog of TCP connections waiting to be accepted. Once a connection enters Tomcat, requests may still wait on the Executor, database pools, or downstream services. Effective tuning starts by identifying which layer requests are waiting at, measuring queues and latency, and adjusting the matching limit. Larger queues only absorb brief bursts; they do not substitute for real processing capacity.
