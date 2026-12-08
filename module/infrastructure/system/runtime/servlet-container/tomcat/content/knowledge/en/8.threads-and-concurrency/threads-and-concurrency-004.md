# Distinguishing Open Connections from In-Flight Requests

In Apache Tomcat, the number of open network connections, the number of incomplete HTTP requests, and the number of busy worker threads are three distinct quantities. A server can hold thousands of TCP connections in the `ESTABLISHED` state while only dozens of requests are running; conversely, a single HTTP/2 connection can carry many concurrent requests. Looking at socket counts and immediately inferring the number of requests or threads needed easily leads to flawed capacity planning and troubleshooting.

To operate properly, separate three questions: **how many sockets currently exist**, **how many HTTP exchanges are incomplete**, and **how many worker threads are actively executing work**. With Servlet asynchronous processing, you also need to distinguish requests that are still open from worker threads that have already been released while waiting on I/O.

## 1. Three Quantities to Distinguish

| Quantity | Meaning | Example |
|---|---|---|
| Open connection | A TCP socket that has been established and is being managed by the server | Client keeps an HTTP keep-alive connection open without sending the next request yet |
| In-flight request | An HTTP request that has been received and whose corresponding response is not yet complete | Servlet is querying the DB or the response is streaming data |
| Busy worker thread | A thread in Tomcat's pool that is actively executing or blocked during processing | `http-nio-8080-exec-37` running Servlet code and waiting on the DB |

The three quantities are related but not equal:

- A TCP connection can stay open for a long time with no request in progress.
- An HTTP/1.1 keep-alive connection typically processes requests sequentially; between two requests, the socket stays open with no in-flight request.
- An HTTP/2 connection can carry multiple streams, each corresponding to an HTTP exchange; one socket can therefore serve multiple concurrent requests.
- An asynchronous request can remain in-flight while the initial worker thread has already been returned to the pool.
- A WebSocket connection can stay open long after the HTTP Upgrade; WebSocket frames exchanged on that connection are not new HTTP requests.

When reading dashboards or logs, always check metric names and definitions. `connectionCount`, `currentThreadsBusy`, and `requestCount` measure different things; they are not interchangeable.

## 2. Lifecycle of a TCP Connection and HTTP Request

For HTTP/1.1 over TCP, a simplified flow can be visualized as follows:

```mermaid
sequenceDiagram
    participant C as Client
    participant K as TCP / Tomcat Connector
    participant P as Poller / Endpoint
    participant T as Tomcat worker
    participant A as Servlet application
    C->>K: TCP connect
    K-->>C: Connection established
    Note over K,P: Socket is kept open
    C->>P: Send HTTP request
    P->>T: Dispatch request
    T->>A: Filter and Servlet process
    A-->>T: Complete response
    T-->>C: Send HTTP response
    Note over C,P: Keep-alive: socket stays open, no in-flight request
    C->>P: Next request on the same socket
    P->>T: Dispatch new request
```

Main stages:

1. Client establishes a TCP connection to the Connector's address and port.
2. Tomcat accepts the socket and monitors incoming data via Endpoint, Acceptor, and Poller depending on implementation.
3. When a request arrives, the Connector parses HTTP and passes the request into Catalina's processing flow.
4. Tomcat dispatches the request to a worker thread or Executor; Filters and Servlets execute.
5. The application produces a response. When the response finishes, the HTTP exchange ends.
6. If keep-alive is maintained, the socket can remain open to receive the next request; otherwise, one side closes the connection.

With NIO/NIO2, an idle socket is normally monitored using non-blocking I/O, so there is no need to hold a dedicated worker thread just to wait for data on the socket. The socket still consumes a file descriptor/handle, memory, and TLS state if applicable, but it does not equate to a busy thread.

## 3. Why Is Connection Count Often Larger Than Running Requests?

### 3.1. HTTP Keep-Alive

HTTP/1.1 typically uses persistent connections. After receiving a response, the client can keep the socket open for reuse instead of performing a TCP handshake and TLS handshake for every request.

For example, a browser opens 6 connections to a host to load a page. At one point, all 6 sockets may be in the `ESTABLISHED` state, yet all of them are idle; the number of in-flight requests at that moment is 0. When the user loads another page, some sockets are reused to send requests.

Related parameters in Tomcat include:

- `maxConnections`: limits the number of connections managed by the Connector.
- `keepAliveTimeout`: time to wait for the next request on a persistent connection.
- `maxKeepAliveRequests`: limits the number of requests served on one connection before closing, depending on version and configuration.
- `connectionTimeout`: controls wait time for initial request data per Connector semantics.

If `keepAliveTimeout` is too long, many idle sockets can occupy most of `maxConnections`. If too short, clients and reverse proxies must create new connections frequently, increasing handshake cost and TLS CPU usage. Balance socket retention time against actual connection reuse rate.

### 3.2. Bursty Request Arrivals

A client may keep a connection open for several minutes while only sending requests when the user interacts. The server may hold many sockets from browsers, mobile apps, or reverse proxies, while incoming request volume varies over time.

Therefore, connection count is a metric of held network resources; it is not request rate, not concurrent request count, and not an exact user count. One user can open multiple connections; many users can pass through a single connection from a proxy to Tomcat.

### 3.3. Connections Waiting for Data

A socket may have been accepted while the client sends the request slowly or has not sent the next request yet. The Connector can keep the socket open and wait for data within timeout limits. This is still an open connection; a complete request may not have been dispatched to a Servlet yet.

Slow clients, unstable mobile networks, or proxies holding connections open long can increase socket counts. Inspect timeouts, connection states, and access logs to distinguish idle sockets from requests actually being processed.

## 4. HTTP/1.1 and HTTP/2 Have Different Connection/Request Relationships

### 4.1. HTTP/1.1: One Active Exchange per Connection Normally

With HTTP/1.1 persistent connections, a client typically sends one request, waits for the response, and then sends the next request on the same connection. HTTP/1.1 has pipelining, but it is rarely used in browsers and does not provide bidirectional multiplexing like HTTP/2; response ordering is also constrained.

Therefore, in typical HTTP/1.1 workloads, an active connection is usually associated with at most one request exchange at a time. However, an idle connection is still counted as an open connection even when no request is running.

### 4.2. HTTP/2: Multiple Streams on One Connection

HTTP/2 multiplexes many independent streams over the same TCP connection. Each stream carries a request/response exchange; many streams can simultaneously be open or transferring data.

```mermaid
flowchart TB
    C[Client] --> TCP[TCP connection 1]
    TCP --> S1[HTTP/2 stream 1: GET /catalog]
    TCP --> S2[HTTP/2 stream 3: GET /orders]
    TCP --> S3[HTTP/2 stream 5: POST /checkout]
    S1 --> R1[Response 1]
    S2 --> R2[Response 2]
    S3 --> R3[Response 3]
```

For example, a client opens only one TCP connection to Tomcat while having 20 HTTP/2 streams. In that case:

- TCP connection count: 1.
- Active HTTP/2 streams: can be up to 20.
- Requests actively processing on workers: depends on dispatch and application state; can be lower than 20 if some streams are waiting on data or processing asynchronously.

Concurrent stream limits are governed by HTTP/2 mechanisms, including SETTINGS `MAX_CONCURRENT_STREAMS` and server-side configuration. In Tomcat, the related attribute may be `maxConcurrentStreams` depending on the HTTP/2 implementation version. Check the documentation for your exact version rather than treating `maxConnections` as a limit on HTTP/2 requests.

### 4.3. Proxies Can Change the Connection/Request Ratio

If clients use HTTP/2 to a load balancer while the load balancer connects to Tomcat over HTTP/1.1, Tomcat does not see each client's connections. The proxy may multiplex many client requests onto a different backend connection pool. Conversely, a proxy may open many backend connections to distribute load.

Therefore, connection metrics at the browser, load balancer, and Tomcat can differ without any error. When analyzing, identify which hop you are measuring: client → proxy or proxy → Tomcat.

## 5. In-Flight Request Does Not Equal Busy Worker Thread

### 5.1. Synchronous Servlet Processing

In standard synchronous processing, Tomcat takes a worker thread to run Filters and Servlets. The worker thread is typically held until processing finishes and the response is completed or handed back to the container. If the request waits on a DB, HTTP client, or lock, the worker remains busy during that wait.

For example, if `maxThreads=200`, up to roughly 200 workers in the pool can be busy simultaneously. If all 200 requests are waiting on the database, other requests may have to wait for a free worker even while CPU remains low.

### 5.2. Servlet Asynchronous Processing

The Servlet API supports asynchronous processing via `request.startAsync()`. The application can start asynchronous processing, finish the initial dispatch turn, and return the worker thread to the pool while waiting for an I/O event or result from another service. When ready to continue, the application can write the response or call `AsyncContext.dispatch()` for the container to dispatch again.

During the wait phase:

- The TCP connection can remain open.
- The HTTP request is still incomplete; the response has not finished.
- The `AsyncContext` and application state still exist.
- The initial worker thread may already be free to serve another request.

Therefore, the number of in-flight requests can be greater than `currentThreadsBusy`. This is a key reason why you cannot equate busy thread count with active request count.

Simple asynchronous Servlet example:

```java
@WebServlet(value = "/reports", asyncSupported = true)
public class ReportServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) {
        AsyncContext async = request.startAsync();
        async.setTimeout(30_000);

        reportService.fetchAsync(result -> {
            try {
                HttpServletResponse asyncResponse =
                        (HttpServletResponse) async.getResponse();
                asyncResponse.setContentType("application/json");
                asyncResponse.setCharacterEncoding("UTF-8");
                asyncResponse.getWriter().write(toJson(result));
            } catch (IOException e) {
                // Log and handle errors according to application policy.
            } finally {
                async.complete();
            }
        });
    }
}
```

This example illustrates the API flow; `reportService.fetchAsync` must truly be asynchronous and use a bounded Executor. If the callback runs on an unbounded thread pool, freeing the Tomcat worker only shifts the bottleneck to another pool. Handle timeouts, client disconnects, exceptions, and ensure `complete()` is called exactly once.

### 5.3. Streaming, Server-Sent Events, and Long Polling

Streaming responses and Server-Sent Events (SSE) can keep an HTTP response open for a long time. If implemented synchronously and holding a worker for the entire stream duration, a large number of clients can exhaust `maxThreads`. Using Servlet async lets you keep the request/connection open without occupying a worker thread continuously.

Long polling shares a similar characteristic: the server holds the request until data arrives or a timeout occurs. If processed synchronously, each long poll can hold a worker; if async is used, the worker is released while waiting. Even so, each request/connection still consumes memory, callback state, timers, and other application resources.

### 5.4. WebSocket After HTTP Upgrade

WebSocket begins with an HTTP handshake, after which the connection is upgraded via a `101 Switching Protocols` response. After the upgrade, client and server exchange WebSocket frames over a bidirectional connection. The socket can remain open for hours, yet frames are not new HTTP requests and are not counted as independent HTTP requests.

WebSocket applications must manage session counts, buffers, heartbeats, timeouts, and per-connection resources. If a WebSocket holds state in memory, concurrent connection count can become a memory limit even when busy worker threads are very low.

## 6. Relationship Between Tomcat Limits

| Setting | What does it limit? | What does it NOT limit? |
|---|---|---|
| `maxConnections` | Connections managed by the Connector | Not HTTP/2 streams or in-flight requests |
| `maxThreads` | Worker threads in the Connector's internal pool | Not maximum sockets; also not necessarily equal to async requests |
| `<Executor maxThreads="...">` | Worker threads when the Connector uses a separate Executor | Not the TCP listen backlog |
| `acceptCount` | OS-level TCP connection listen backlog waiting for accept | Not an HTTP request queue in Servlets |
| HTTP/2 concurrent stream limit | Concurrent streams on one HTTP/2 connection | Not TCP connections |
| Database/HTTP client pool | Connections to dependencies | Not requests accepted by Tomcat |

An NIO Connector can hold more idle sockets than worker threads. When a request arrives, Tomcat dispatches it to a worker; if the worker pool is busy, the request may wait. If the Servlet switches to async, the worker can be released while the request remains in-flight. These limits protect different resources and must be configured for the respective load.

## 7. Numerical Example: 3,000 Connections but Only 80 Busy Workers

Suppose a Tomcat instance receives traffic through a reverse proxy. The dashboard shows:

| Metric | Observed Value |
|---|---:|
| Open backend TCP connections | 3,000 |
| Estimated idle/keep-alive connections | 2,700 |
| In-flight HTTP requests | 120 |
| Busy worker threads | 80 |
| `maxThreads` | 200 |

All of these numbers can be true simultaneously:

- 2,700 sockets are open with no running requests.
- 120 requests are incomplete, part of which may be async requests waiting on external services.
- 80 workers are executing or blocked in processing code.
- The remaining 40 in-flight requests may be in async wait, awaiting dispatch, or awaiting a worker depending on measurement method and snapshot timing.

If you look only at 3,000 connections and conclude you need 3,000 threads, the configuration will waste memory and increase context switching. If you look only at 80 busy workers and conclude the entire system is processing exactly 80 requests, you may overlook async requests or active HTTP/2 streams.

## 8. Estimating Concurrency with Little's Law

Little's Law describes the relationship between throughput, residence time in the system, and the average amount of work currently in the system:

\[
L = \lambda \times W
\]

Where:

- \(L\): average number of in-flight requests.
- \(\lambda\): steady arrival/completion rate, in requests/second.
- \(W\): average time a request exists from start to completion, in seconds.

For example, a system processes an average of 500 requests/second, and time from receiving the request until response completion is 0.2 seconds:

\[
L = 500 \times 0.2 = 100
\]

On average, there are about 100 in-flight requests. This number does not tell you open socket count because keep-alive sockets can exist without requests. Nor does it tell you busy worker count if the application uses async.

To estimate worker occupancy, use the time a worker is actually held. If at the same 500 requests/second each request holds a worker for an average of 0.06 seconds because most wait time is handled asynchronously:

\[
L_{worker} = 500 \times 0.06 = 30
\]

The average corresponds to roughly 30 busy workers. This is an estimate, not a direct configuration value; peak hours, latency distributions, bursts, and dependency limits must still be measured via load testing.

Do not substitute p95 latency for the mean time in Little's Law. p95 is useful for evaluating user experience and tail latency; Little's Law requires throughput and mean time over the same measurement scope.

## 9. Measurement: Which Metric Answers Which Question?

### 9.1. Open Connections

On Linux, you can inspect TCP connections by port:

```bash
ss -tan state established '( sport = :8080 )'
```

For a quick count:

```bash
ss -tan state established '( sport = :8080 )' | tail -n +2 | wc -l
```

These commands show established TCP sockets with local source port 8080 at sampling time. If Tomcat sits behind a proxy, these are connections between the proxy and Tomcat, not connections from every browser.

On Windows:

```powershell
Get-NetTCPConnection -State Established -LocalPort 8080 |
    Measure-Object | Select-Object -ExpandProperty Count
```

Distinguish states such as `ESTABLISHED`, `TIME_WAIT`, `CLOSE_WAIT`, `SYN_RECV`, and listeners. They reflect different TCP stages; do not add all states together as the number of connections being served by Tomcat.

### 9.2. Busy Worker Threads

Tomcat JMX can provide ThreadPool attributes such as:

| Attribute | Meaning |
|---|---|
| `currentThreadCount` | Number of threads currently in the pool |
| `currentThreadsBusy` | Number of threads currently busy |
| `maxThreads` | Pool thread limit |
| `connectionCount` | Number of connections managed by the endpoint, if provided by the version/implementation MBean |

The MBean name typically looks like `Catalina:type=ThreadPool,name="http-nio-8080"`, though you should inspect the actual MBeans on your running Tomcat. If `currentThreadsBusy` frequently hits `maxThreads`, inspect thread dumps to see whether workers are running CPU, waiting on the DB, waiting on HTTP clients, or blocked by locks.

### 9.3. Processed Requests and Currently Processing Requests

The `GlobalRequestProcessor` MBean usually provides cumulative counters such as `requestCount`, `errorCount`, `bytesReceived`, `bytesSent`, and `processingTime`. `requestCount` is the total number of requests processed over the MBean's lifetime; it is not the number of currently active requests.

To measure in-flight requests, instrumentation at the application layer or metrics/tracing middleware is usually needed:

- Increment a gauge when a request enters a Filter/interceptor.
- Decrement the gauge when the response completes or the request ends, including exception branches and async completion.
- For async Servlets, keep the measurement active until `AsyncListener.onComplete`, while handling timeouts and errors.
- For HTTP/2, measure HTTP exchanges/streams at the protocol layer or via application instrumentation, not by inferring from TCP socket count.
- For WebSockets, measure open sessions separately instead of adding them into active HTTP requests.

Tomcat access logs normally write one line when a request completes, making them useful for analyzing request counts, statuses, and completed processing times. They do not automatically provide an accurate gauge of incomplete requests. Combine access logs, JMX, application metrics, and tracing.

## 10. Diagnosing Easily Confused Scenarios

| Symptom | Possible Interpretation | How to Check |
|---|---|---|
| High connection count, low busy threads | Many idle keep-alives, WebSockets, or clients holding sockets | Group TCP states, check keep-alive timeout and WebSocket sessions |
| High busy threads, moderate connection count | Many requests over HTTP/2, slow sync requests, or blocked workers | Inspect HTTP/2 streams, thread dumps, and dependency wait times |
| High request latency yet low busy threads | Async requests waiting, proxy queuing, or delay before dispatch | Check async metrics, proxy timing, and tracing by request ID |
| `maxConnections` hit yet CPU is low | Many idle sockets or long-lived connections | Check keep-alive, WebSockets, slow clients, and proxy connection pool |
| `maxThreads` hit, DB pool also exhausted | Workers held while waiting on DB | Inspect DB pool wait, query latency, thread dumps, and cluster-wide pools |
| Active requests exceed busy workers | Async requests, HTTP/2 streams, or queued requests | Inspect request instrumentation and async lifecycle |
| Low TCP connections yet high request rate | HTTP/2 multiplexing or proxy connection reuse | Check actual protocol on proxy → Tomcat hop and stream counts |
| High WebSocket count yet low active HTTP requests | Handshake completed; frames exchanging over sockets | Measure WebSocket sessions and message rates separately |

When diagnosing, compare metrics over the same time window and network hop. A socket snapshot at 10:00:00 cannot be directly compared to cumulative request counts since JVM startup or an hour's worth of access logs.

## 11. Capacity Planning and Tuning Process

1. **Define metrics:** verify whether the dashboard counts TCP connections, HTTP exchanges, HTTP/2 streams, WebSocket sessions, or worker threads.
2. **Identify the hop:** client → load balancer, load balancer → Tomcat, or Tomcat → dependency.
3. **Measure baseline:** active/idle connections, request rate, in-flight requests, busy workers, p50/p95/p99, error rate, CPU, heap, and downstream pools.
4. **Classify workload:** short requests, DB-waiting requests, streaming, long polling, async, or WebSocket.
5. **Choose limits at the right layer:** `maxConnections` for sockets; `maxThreads`/Executor for workers; HTTP/2 stream limits for multiplexing; dedicated pools for dependencies.
6. **Load test:** simulate keep-alive, HTTP/2, slow clients, and production-like processing times; do not just open empty TCP sockets.
7. **Evaluate:** does higher throughput come with acceptable p95/p99 and error rates; are sockets and threads within OS limits?
8. **Deploy with rollback readiness:** roll out node by node, drain traffic, verify health, and monitor after restart.

Do not habitually set `maxThreads` equal to `maxConnections`. An application with many idle keep-alives may need far more connection slots than workers; an HTTP/2 or async application may have many more requests/streams than busy workers. Limits must come from traffic patterns and real bottlenecks.

## 12. Checklist When Reading a Tomcat Dashboard

- [ ] Does the connection metric measure the exact TCP hop to Tomcat?
- [ ] Are idle keep-alive sockets separated from connections actively transferring data?
- [ ] Is HTTP/2 multiplexing or WebSocket in use?
- [ ] Do active requests include waiting async requests?
- [ ] Is `currentThreadsBusy` distinguished from in-flight request count?
- [ ] Is request count a cumulative counter or a current gauge?
- [ ] Are DB pools, HTTP client pools, and dependency wait times monitored?
- [ ] Were metrics collected at the same timestamp, same node, and same time window?

## Conclusion

Open connections measure sockets maintained by Tomcat; in-flight requests measure incomplete HTTP exchanges; busy workers measure threads executing or blocked on work. Keep-alive creates idle sockets, HTTP/2 allows multiple streams on a single socket, and Servlet async keeps requests alive after workers are released. When operating Tomcat, measure each quantity separately and identify the exact network hop before adjusting `maxConnections`, `maxThreads`, or stream limits. Doing so keeps capacity planning realistic and avoids scaling resources at the wrong layer.
