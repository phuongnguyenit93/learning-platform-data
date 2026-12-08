# Socket Queues, Task Queues, and Resource Limits

## 1. Why Distinguish Different Types of Queues?

When Tomcat receives more connections and requests than its current processing capacity, work may have to wait at multiple layers. A new TCP connection can wait in the operating system's queue; a socket already accepted by Tomcat can wait for I/O events; a request processing task can wait for a worker thread; and the running request itself can continue waiting on a database or external service.

These queues hold different kinds of work and are subject to different limits. Simply increasing `acceptCount` when the thread pool is saturated may let the system hold more waiting connections without increasing processing capacity. Simply increasing `maxThreads` may cause the application to issue too many concurrent database queries and exhaust the connection pool. To tune effectively, you need to pinpoint which layer requests are waiting in.

In Tomcat, the key limits commonly encountered are:

| Component | Typical Limit | What does it control? |
|---|---|---|
| Operating system TCP queue | `acceptCount` along with kernel limits | Number of new connections that can wait to be accepted. |
| Connections managed by Tomcat | `maxConnections` | Maximum concurrent connections the Endpoint can manage. |
| Request processor | `maxThreads` or Executor | Number of tasks that can be processed concurrently by worker threads. |
| Task queue | Executor's `maxQueueSize` | Number of tasks that can wait for a worker to process them. |
| Operating system resources | File descriptors, memory, CPU, sockets | Physical and process/host-level limits. |
| Dependency resources | Database connection pool, HTTP client pool, app thread pool | Number of concurrent operations downstream services can accept. |

No single number represents "Tomcat capacity." Actual capacity is the result of these limits, request processing times, and the capacity of backend dependencies.

## 2. Path of Connections and Requests in Tomcat NIO

With an HTTP/1.1 Connector using NIO, Tomcat uses an acceptor to accept connections, a poller to monitor socket events, and worker threads to process request work. Overview diagram:

```text
Client
  |
  | TCP handshake
  v
Operating system TCP queue
  |  SYN backlog / completed accept queue
  |  (acceptCount is the requested backlog for socket listen)
  v
Tomcat Acceptor
  |
  | accept socket, check connection limit
  v
NIO Endpoint / Poller
  |  Monitor sockets and read/write events
  |  Idle connections do not need to hold a worker thread continuously
  v
Parse HTTP / create processing task
  |
  v
Executor task queue
  |  maxQueueSize
  v
Worker threads
  |  maxThreads
  v
Servlet / Filter / application
  |
  v
Database, HTTP client pool, message broker...
```

This is a conceptual diagram; internal details vary by Tomcat version, Connector type, and Executor configuration. NIO and NIO2 have different I/O mechanisms, yet you still must distinguish connection counts, I/O events, queued tasks, and application execution threads.

An accepted socket does not equal a running request. An HTTP keep-alive connection can sit idle waiting for the next request. With NIO, Tomcat can monitor many idle sockets using the poller without dedicating a worker thread to each socket for the entire wait. Even so, each socket still consumes a file descriptor, memory, and a slot against `maxConnections`.

When a request arrives on an open connection, Tomcat reads the data, parses the message, and submits the processing work to the execution mechanism. A worker thread executes filters, servlets, and application code; if the application makes synchronous database calls, the thread remains occupied while waiting on the database.

## 3. TCP Queues: SYN Backlog and Accept Backlog

Before Tomcat can handle a socket, TCP must establish the connection. On Linux, two server-side queues can be distinguished:

- **SYN backlog:** holds the state of connections currently in the middle of the TCP handshake, not yet completed. It is governed by kernel settings such as `tcp_max_syn_backlog` and SYN cookies.
- **Completed accept queue:** holds connections that have completed the TCP handshake but for which the server application has not yet called `accept()`. This is the queue affected by the socket listen backlog parameter.

Tomcat's `acceptCount` specifies the requested backlog length when creating the server socket. The effective value can be capped by the operating system, for instance by `net.core.somaxconn` on Linux. Therefore, setting `acceptCount="1000"` does not guarantee the kernel will actually hold 1,000 waiting connections; check OS limits and endpoint type.

`acceptCount` is not the number of queued HTTP requests. Nor is it the number of worker threads or maximum connections managed by Tomcat. When the accept queue is full, new connections may be refused, reset, or wait until timeout depending on the OS, client, and network conditions.

Example Connector configuration:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxConnections="8192"
    acceptCount="200"
    connectionTimeout="20000" />
```

The values above are illustrative only. An appropriate backlog depends on new connection rate, accept speed, kernel limits, and backend serving capacity. Increasing the backlog can help absorb a short burst of incoming connections, but if the server is persistently overloaded, it only makes clients wait longer before receiving an error.

## 4. `maxConnections`: Limit on Concurrent Sockets

`maxConnections` defines the maximum number of concurrent connections managed by the Tomcat Endpoint. This is a connection limit, not the number of concurrently executing requests. A client can open a keep-alive connection and leave the socket idle; that socket still occupies a connection slot even though no servlet thread is processing a request.

When the connection count reaches `maxConnections`, the Endpoint restricts accepting additional connections. New connections may have to wait in the TCP backlog; when the backlog is full, clients may encounter connection errors or timeouts. Exact handling depends on the Connector type and operating system.

For example, if `maxConnections` is 8,000 and 7,000 keep-alive sockets are idle, only around 1,000 slots remain for new connections before hitting the limit. That does not mean Tomcat is processing 7,000 requests. Busy worker threads might only number a few dozen.

When choosing `maxConnections`, factor in:

- Concurrent clients and connections opened per client.
- Ratio of idle keep-alive connections and `keepAliveTimeout` duration.
- Backend connections opened by reverse proxies to Tomcat.
- Process-wide and system-wide file descriptor limits.
- Native memory, socket buffers, and kernel resources per connection.
- Processing capacity of the thread pool and downstream dependencies.

Setting `maxConnections` too high can cause the process to hold more sockets and file descriptors than the host can support. Setting it too low can reject connections even while CPU and worker threads are idle. Observe actual connection counts rather than relying solely on client counts or requests per second.

## 5. `maxThreads`: Request Workers Processing Concurrently

`maxThreads` limits the number of worker threads used to process requests when the Connector uses its internal thread pool. Each thread can run filters, servlets, call external services, or wait on synchronous I/O. If all threads are busy, new work must wait in the queuing mechanism or cannot be accepted immediately.

Example of a Connector without a separate Executor reference:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="200"
    minSpareThreads="25"
    maxConnections="8192"
    acceptCount="200" />
```

`minSpareThreads` sets the minimum idle workers the thread pool tries to maintain per the Connector's mechanism. `maxThreads` is not synonymous with maximum connections; with NIO, many idle connections can be monitored without a dedicated processing thread per connection.

Increasing `maxThreads` can raise concurrency if CPU and dependencies still have spare capacity. However, if requests often wait on the database, adding threads can generate more concurrent queries, exhausting the connection pool faster and increasing database load. If CPU is already saturated, more threads can increase context switching and reduce throughput.

When the thread pool saturates, identify what threads are doing:

- If threads consume CPU, inspect algorithms, serialization, compression, JSON processing, or CPU-heavy loops.
- If threads wait on the database, inspect pool size, query latency, locks, and available connections.
- If threads wait on an HTTP client, inspect timeouts, external service pools, and dependency latency.
- If threads are held by locks, inspect thread dumps for deadlocks or contention.

Thread dumps at multiple timestamps help distinguish threads doing active work, waiting on I/O, or stuck. A single snapshot may not be enough to establish a trend.

## 6. Task Queue and Executor

Tomcat can use a shared Executor across multiple Connectors. When a Connector references an Executor via the `executor` attribute, request-processing tasks are dispatched to that thread pool. With `org.apache.catalina.core.StandardThreadExecutor`, key attributes include `maxThreads`, `minSpareThreads`, `maxQueueSize`, `maxIdleTime`, and `namePrefix`.

Example declaring an Executor in `Service` before the Connector that references it:

```xml
<Service name="Catalina">
    <Executor
        name="tomcatThreadPool"
        namePrefix="tomcat-exec-"
        maxThreads="200"
        minSpareThreads="25"
        maxQueueSize="300"
        maxIdleTime="60000" />

    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="tomcatThreadPool"
        maxConnections="8192"
        acceptCount="200" />
</Service>
```

In this example, `maxQueueSize="300"` caps the number of tasks that can wait in the Executor's queue. When configuring a Connector to use a separate Executor, `maxThreads` and `minSpareThreads` on the Connector do not control that thread pool; configure limits on the Executor itself.

The task queue absorbs short-term mismatches between task arrival rate and worker completion rate. If tasks persistently arrive faster than they are processed, the queue fills up. New tasks may then be rejected, requests fail, or connections close depending on where and when overload occurs.

An overly large queue does not make the system process faster. It holds more waiting requests, increasing response times and memory usage. Clients may time out before a task even starts running, while Tomcat still keeps the stale task in the queue. This creates wasted work and causes a backlog flush effect when the system recovers.

Set a bounded queue based on the maximum acceptable queuing delay. If average processing time is 100 ms with 200 busy workers, a 300-task queue can already introduce noticeable wait times when all workers are held long. Actual numbers should be based on latency distributions, not averages alone.

## 7. Distinguishing Four Commonly Confused Limits

| Parameter | Limits | What happens when the limit is reached? |
|---|---|---|
| `acceptCount` | OS-managed TCP connection backlog waiting for accept. | New connections may be refused or time out when the queue is full. |
| `maxConnections` | Connections managed simultaneously by the Tomcat Endpoint. | Tomcat stops/throttles accepting new connections; they may wait in the backlog. |
| `maxThreads` | Workers processing tasks concurrently. | New tasks must wait in the queue or be rejected when no capacity remains. |
| `maxQueueSize` | Tasks waiting in the Executor. | New tasks may be rejected when the queue is full and the pool has reached its thread limit. |

Suppose an instance has:

- `maxConnections=5000`
- `maxThreads=200`
- `maxQueueSize=300`
- `acceptCount=100`

These figures do not mean the system processes 5,000 requests concurrently. Tomcat can hold up to about 5,000 connections, run up to 200 workers concurrently, and hold a bounded number of waiting tasks in the Executor. New connections beyond the connection limit may wait in the TCP backlog. Actual handled requests also depend on HTTP/2 streams, async processing, request durations, and other settings.

With HTTP/2, one TCP connection can carry multiple concurrent streams. Therefore, `maxConnections` is not a direct limit on active HTTP/2 requests/streams. Check HTTP/2 stream limits and request execution mechanics in your running Tomcat version.

## 8. Backpressure and Overload Behavior

Backpressure is how a system slows down, limits, or rejects new work when a downstream layer can no longer accept more. Tomcat provides several limits that help manage pressure, but it does not automatically build a complete backpressure policy for the entire application.

As load increases, you may observe:

1. Accept queue grows because the new connection rate exceeds Tomcat's accept rate.
2. Connection count approaches `maxConnections`, causing new connections to wait or fail.
3. Busy worker threads approach `maxThreads`, task queue grows.
4. Queue fills up, tasks are rejected, or requests time out.
5. Database pool or HTTP client pool exhausts, worker threads are held longer, and the queue keeps growing.

A good policy limits both running work and waiting work. Under sustained overload, failing fast with an appropriate error is usually better than holding requests too long until they time out. At the application layer or API gateway, you can apply rate limits, bulkheads, circuit breakers, request deadlines, and per-endpoint concurrency limits.

Not every overload error returns `503`. If the TCP connection has not been accepted, the client may get connection refused/reset or a timeout. If the request has entered HTTP processing, the application or proxy may return `429` for per-client limits or `503` for temporary capacity exhaustion. Design client retries with backoff and jitter; immediate retries can amplify overload.

## 9. Preliminary Concurrency and Queue Calculations

Little's Law can be used to estimate average concurrent requests:

\[
L = \lambda \times W
\]

Where:

- `L` is the average number of requests currently in the system.
- `λ` is throughput (requests/second).
- `W` is average time a request spends in the system (seconds).

For example, a system processes 600 requests/second with an average response time of 0.2 seconds:

\[
L = 600 \times 0.2 = 120
\]

On average, around 120 requests are in the system. This is not a recommendation to set `maxThreads=120`: add headroom for bursts, latency variance, long requests, and heterogeneous work. Also check CPU and database capacity.

If processing time increases from 0.2 to 1 second while arrival rate remains 600 requests/second, average requests in the system rise to 600. If the worker pool only has 200 threads, queues or timeouts will grow rapidly. When a dependency is slow, adding threads does not necessarily help; what is needed may be reducing concurrency, optimizing queries, setting deadlines, or failing fast.

To size a queue, look at the maximum acceptable wait time. A 500-task queue may be too large if clients time out after 2 seconds and each task needs 100 ms of worker time under normal conditions. Use load tests and latency distributions to pick limits, then monitor p95/p99 queue wait in production.

## 10. Operating System Resource Limits

Tomcat can be configured with large connection and thread counts, yet the operating system still caps the resources a process may use.

**File descriptors**

Each TCP socket typically consumes one file descriptor. Beyond sockets, the process also needs descriptors for logs, config files, WARs, JARs, pipes, and other resources. On Linux, limits are commonly checked with:

```bash
ulimit -n
cat /proc/<PID>/limits
ls /proc/<PID>/fd | wc -l
```

Limits for a service running under systemd may differ from a terminal shell; check the actual PID and unit configuration. When hitting the limit, logs may show `Too many open files`, the Connector fails to accept connections, or the application cannot open files.

**Kernel sockets and backlogs**

On Linux, you can inspect several network limits:

```bash
sysctl net.core.somaxconn
sysctl net.ipv4.tcp_max_syn_backlog
```

`somaxconn` caps the accept backlog allowed by the kernel; `tcp_max_syn_backlog` relates to the incomplete handshake queue. These are separate concerns and cannot be solved simply by increasing `acceptCount`.

**Memory and CPU**

Each connection consumes kernel memory for socket buffers plus in-process memory. Each worker thread requires a stack and metadata; running requests also hold objects, buffers, and application data. Increasing `maxConnections`, `maxThreads`, and `maxQueueSize` simultaneously can significantly raise memory consumption.

CPU is also a shared limit. If CPU is already saturated, adding threads creates no extra processing capacity; it can increase context switching. Monitor CPU utilization, run queue, GC pauses, RSS, and heap to identify bottlenecks.

## 11. Resource Limits Behind Tomcat

A request typically passes through multiple pools: Tomcat worker threads, datasource pool, HTTP client pool, message producers, or application-owned executors. These pools must have mutually compatible limits.

For example, Tomcat has 200 worker threads while the datasource only permits 30 connections. If most requests need the database, many threads will wait to borrow a connection. Increasing workers to 400 may just increase the number of waiting threads without raising database throughput.

Some principles:

- Ensure total database connections across all Tomcat instances do not exceed the database budget.
- Use connection acquisition timeouts and query timeouts so threads do not wait indefinitely.
- Use separate HTTP client connection pools with per-dependency limits.
- Set request deadlines and propagate deadlines to downstream calls if libraries support it.
- Use bulkheads so a slow dependency does not consume workers across all features.
- Ensure queues across layers do not stack into a very long waiting chain.

If every layer has a large queue, a request might wait in Tomcat, then wait again in the datasource, then wait in the database. Total wait time can exceed the client timeout even while each individual queue looks less than full. Design for short queues, clear deadlines, and early responses.

## 12. Tuning Timeouts and Keep-Alive Alongside Connection Limits

`connectionTimeout` controls the wait time for initial request data per Connector configuration; `keepAliveTimeout` controls how long Tomcat waits for the next request on a persistent connection after the previous response. These two timeouts serve different roles.

If `keepAliveTimeout` is too long, many idle clients can hold connection slots and file descriptors longer than necessary. If too short, clients must open new connections frequently, increasing TCP/TLS handshakes and pressure on the accept path. Choose based on client request patterns and upstream proxy timeouts.

When using a reverse proxy, proxy timeouts and Tomcat timeouts must be compatible. If the proxy keeps backend connections open longer than Tomcat does, the proxy may attempt to reuse a socket Tomcat already closed. If the proxy timeout is much shorter, requests may be aborted while Tomcat continues processing. Align idle timeouts, request timeouts, and cancellation mechanisms on both sides.

## 13. Monitoring Queues and Signs of Overload

Do not look solely at CPU or total thread counts. Track the following metric groups:

| Group | Metrics to observe | Warning signs |
|---|---|---|
| Connections | Current connections, max connections, accept rate, closed connections | Approaching `maxConnections`, rising connection refused/reset |
| TCP backlog | Listen queue, OS overflow/drop counts | Queue frequently hitting limit, rising overflows |
| Thread pool | Current thread count, busy threads, max threads | Busy threads staying near limit |
| Executor queue | Queue size, remaining capacity, rejected tasks | Queue growing steadily or nearly full |
| Requests | Throughput, p50/p95/p99 latency, error rate | Latency rising while throughput drops or errors climb |
| JVM | Heap, GC pause, RSS, thread count | Long GCs, rising memory, abnormal thread counts |
| OS | File descriptors, CPU, run queue, memory pressure | Hitting limits, CPU saturated, or RAM shortage |
| Dependencies | DB pool active/idle/wait, query latency, HTTP client pool | Pool exhausted, wait rising, downstream timeouts |

Tomcat can expose Connector/ThreadPool information via JMX. Specific MBean names and attributes depend on Connector type, Executor, and version. On Linux, tools like `ss` show listen queues and socket states; kernel metrics or network monitoring tools help detect backlog overflows. Combine Tomcat, JVM, OS, and database metrics to pinpoint where requests are waiting.

Example diagnostic commands on Linux:

```bash
# Listening sockets and queues
ss -ltnp

# Total file descriptors for the Tomcat process
ls /proc/<PID>/fd | wc -l

# File descriptor limits for the process
cat /proc/<PID>/limits

# Threads of the Java process
ps -o nlwp= -p <PID>
```

Replace `<PID>` with the actual Tomcat PID. These commands capture a point-in-time snapshot; collect periodically to observe trends and correlate with incident timestamps.

## 14. Procedure for Handling an Overloaded Tomcat

When response times rise or clients time out, locate the waiting point step by step:

1. **Check connections:** Is current connection count approaching `maxConnections`? Are AJP/HTTP/HTTPS listening on the right interfaces? Are there many idle keep-alive connections?
2. **Check TCP backlog:** Is the listen queue growing or overflowing? Does `acceptCount` exceed kernel limits?
3. **Check workers:** Are busy threads near `maxThreads`? Capture multiple thread dumps seconds apart to see where threads are waiting.
4. **Check Executor:** Is the queue growing continuously, near `maxQueueSize`, or rejecting tasks? Does queue wait exceed request deadlines?
5. **Check dependencies:** Are datasource/HTTP client pools exhausted? Is database query or external service latency rising?
6. **Check JVM/OS:** Are CPU, GC, heap, RSS, file descriptors, and kernel backlogs hitting limits?
7. **Relieve pressure:** Rate limit, reduce concurrency, pause background tasks, shed heavy endpoints, or scale out if dependencies still have capacity.
8. **Tune with evidence:** Change one limit at a time, run load tests, and compare latency, throughput, error rate, and resources.

Do not raise `acceptCount`, `maxConnections`, `maxThreads`, and `maxQueueSize` simultaneously to "scale up" before identifying the bottleneck. Changing multiple parameters at once destroys the ability to tell what improved or worsened the system.

## 15. Bounded Configuration Example and How to Read It

The example below illustrates an HTTP/1.1 NIO Connector using a shared Executor, bounding both workers and queue:

```xml
<Service name="Catalina">
    <Executor
        name="boundedExecutor"
        namePrefix="http-worker-"
        maxThreads="160"
        minSpareThreads="20"
        maxQueueSize="240"
        maxIdleTime="60000" />

    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="boundedExecutor"
        maxConnections="6000"
        acceptCount="150"
        connectionTimeout="20000"
        keepAliveTimeout="15000" />
</Service>
```

Read this configuration as follows:

- The Endpoint manages up to 6,000 concurrent connections per configured limit.
- When additional connections arrive while the endpoint cannot accept, the requested backlog is 150; the kernel may enforce a lower ceiling.
- The Executor has a maximum of 160 worker threads and up to 240 waiting tasks per `maxQueueSize`.
- `minSpareThreads` maintains a baseline of idle workers to reduce thread creation delay as load rises.
- `keepAliveTimeout` bounds how long to wait for the next request on a persistent connection.

Numbers must be calibrated via representative load tests. If requests wait long on the database, 160 workers may still be too many for database capacity; if requests are short and CPU has headroom, the configuration may need different concurrency. Also check other Connectors sharing the Executor since they share worker and queue limits.

## 16. Operational Checklist

- Distinguish SYN backlog, completed accept queue, Tomcat connection count, and Executor task queue.
- Set `acceptCount` based on new connection rate and kernel limits; do not treat it as an HTTP request queue.
- Set `maxConnections` based on sockets, file descriptors, and allocatable memory.
- Set `maxThreads` based on CPU, processing time, and dependency capacity.
- If using an Executor, configure limits on the Executor; do not rely on Connector `maxThreads`.
- Bound `maxQueueSize` to acceptable wait time and request deadlines.
- Balance datasource pools, HTTP client pools, and application-owned executors.
- Set consistent connection, keep-alive, and downstream timeouts.
- Monitor connection count, backlog, busy threads, queue size, rejections, latency, and errors.
- Use thread dumps and metrics to find root causes before raising limits.
- Test steady load, bursts, slow dependencies, and full queue scenarios.
- Design rate limits, backpressure, and retries with backoff to avoid amplifying overload.

Tomcat processes connections and requests through multiple layers with independent limits. Understanding TCP queues, `maxConnections`, worker threads, and the Executor queue helps pinpoint where requests are waiting, choose appropriate limits, and keep the system responding predictably when load exceeds capacity.
