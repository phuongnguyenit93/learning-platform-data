# Thread Model from Connection Acceptance to Servlet Execution

When a browser sends a request to Apache Tomcat, the request goes through multiple stages: the operating system accepts the TCP connection, the Connector accepts the socket, the I/O mechanism monitors data, Tomcat parses HTTP, and an execution thread runs through Catalina's pipeline to invoke Filters and Servlets. After the application produces a response, Tomcat writes the data back to the socket.

To operate properly, it is necessary to distinguish **connection**, **request**, **processing task**, and **thread**. A connection can carry multiple requests; a request can generate multiple tasks; a thread is simply an execution resource used to run those tasks. Confusing these concepts often leads to improperly increasing `maxThreads`, misjudging the number of concurrent requests, or creating data contention bugs in Servlets.

## 1. Four Concepts to Distinguish

| Concept | Meaning | Example in Tomcat |
|---|---|---|
| Connection | Communication channel between client and server, usually a TCP socket | A browser keeps an HTTP keep-alive connection open to port 8080 |
| HTTP request | A message requesting the server to perform an operation | `GET /products` or `POST /orders` |
| Task | A unit of work that needs to be executed | Parsing a socket, invoking a Servlet, sending a background email |
| Thread | An execution thread that runs a task | A worker thread processing a request in the Tomcat Executor |

A TCP connection can outlive a single request. With HTTP/1.1 keep-alive, the client sends a request, receives a response, and keeps the socket open to send the next request. While the socket is waiting for data, a worker thread does not necessarily remain dedicated to it.

A request also does not necessarily correspond to a single fixed thread throughout its entire lifecycle. In synchronous processing, the request-serving thread typically runs through the application processing steps until the response is complete. In asynchronous processing, the initial thread can be returned to the pool before the business work completes.

## 2. Overall Picture: From Socket to Servlet

For an HTTP Connector using NIO, the processing flow can be modeled as follows:

```mermaid
sequenceDiagram
    participant Client
    participant OS as TCP / OS
    participant Acceptor
    participant Poller
    participant Executor as Worker Executor
    participant Coyote
    participant Catalina
    participant App as Filter / Servlet

    Client->>OS: Open TCP connection
    OS->>Acceptor: Connection arrives at listening port
    Acceptor->>Poller: Register socket/channel
    Poller->>Poller: Monitor read/write events
    Client->>OS: Send HTTP request
    Poller->>Executor: Dispatch socket processing task
    Executor->>Coyote: Read and parse HTTP
    Coyote->>Catalina: Pass request via Adapter
    Catalina->>App: Run pipeline, Filter, and Servlet
    App-->>Catalina: Produce response result
    Catalina-->>Coyote: Complete request processing
    Coyote-->>Executor: Write response to socket
    Executor-->>Client: Response is sent
    Note over Client,OS: Socket may remain open for the next request
```

The diagram shows the main roles, not a guarantee that every Tomcat version always creates exactly one task or one thread handoff at each arrow. Dispatch details depend on the Connector, protocol, socket state, Executor, and Tomcat version.

## 3. Acceptor: Accepting New Connections

The Acceptor is the component waiting for new connections on the server socket. When a client performs a TCP handshake and connects to the Connector's port, the Acceptor accepts the new socket and hands it off to the next processing mechanism.

Some key points to understand:

- The Acceptor operates at the network connection layer and does not execute Servlet business logic.
- A Connector can use one or more Acceptors depending on configuration and implementation.
- When the connection limit reaches its threshold, the ability to accept new connections may be throttled.
- The Acceptor is not a worker thread dedicated to processing business requests.

If the Acceptor cannot accept connections or the backlog is full, clients may encounter connection errors, timeouts, or rejections before requests ever reach a Servlet. In that case, increasing the number of Servlet processing threads will not necessarily solve the problem.

## 4. Poller and NIO's Socket Monitoring Mechanism

With the NIO Connector, Tomcat uses Java NIO to monitor read/write readiness across many sockets. The Poller manages channels registered with a Selector. When a socket has data available or is writable, the Poller detects the event and schedules the corresponding processing work.

The key point is that many connections can be monitored without holding a dedicated blocking thread for each waiting connection. This is one reason NIO is well suited for workloads with many concurrent connections, especially when most connections are waiting for clients to send data.

The Poller does not execute Servlets. It monitors I/O events and coordinates with the endpoint to pass the socket into the processing step. Worker threads execute the portion of work that needs to run on an execution thread.

NIO2 uses Java's Asynchronous I/O API and organizes callbacks/events differently. Regardless of whether NIO or NIO2 is used, a blocking Servlet application can still occupy a worker thread during processing. Choosing NIO2 does not automatically turn application code into non-blocking code.

## 5. Executor and Worker Threads

Once there is an event to process, Tomcat creates or dispatches a task to the execution thread group. If the Connector uses an internal thread pool, attributes such as `maxThreads` and `minSpareThreads` control the pool. If the Connector is attached to a shared Executor, check the pool configuration on that Executor.

A worker thread can process many requests at different times. After completing a job, the thread typically returns to the pool to be reused, rather than creating a new thread per request.

Example configuration of a Connector using an internal pool:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="200"
    minSpareThreads="10"
    maxConnections="10000"
    acceptCount="100" />
```

The values above are illustrative only. Do not copy them directly into production without load testing and checking CPU, RAM, database, downstream service, and file descriptor limits.

### Using a Shared Executor

You can declare an Executor inside a Service and attach the Connector to that Executor:

```xml
<Service name="Catalina">
    <Executor
        name="tomcatWorkerPool"
        namePrefix="tomcat-worker-"
        maxThreads="200"
        minSpareThreads="20" />

    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="tomcatWorkerPool"
        maxConnections="10000"
        acceptCount="100" />

    <Engine name="Catalina" defaultHost="localhost">
        <!-- Hosts and applications -->
    </Engine>
</Service>
```

A shared Executor can serve multiple Connectors in the same Service. When it does, the Connectors share the execution capacity of the pool. If one Connector receives many slow tasks, it can reduce the number of remaining workers available to another Connector.

You must manage the total load of all Connectors sharing the pool. Do not assume each Connector has its own `maxThreads` count when they share an Executor.

## 6. Coyote and Catalina: Parsing HTTP Then Routing Requests

Tomcat can be viewed through two main layers:

- **Coyote** handles the connection protocol, including HTTP parsing, request/response, and exchanging data with the Connector.
- **Catalina** is the servlet container, managing Engine, Host, Context, Wrapper, and the request processing pipeline.

After Coyote parses the HTTP request, `CoyoteAdapter` translates the information into Catalina's request/response model. Catalina runs Valves in the pipeline, selects the Host and Context, and then invokes the Filter chain and corresponding Servlet.

A request typically goes through these steps:

1. The Connector receives data and constructs the HTTP request structure.
2. Coyote parses the request line, headers, and body according to the protocol.
3. The Adapter passes the request into Catalina.
4. Engine/Mapper determines the Host and Context.
5. The pipelines of Engine, Host, and Context run the relevant Valves.
6. The application filter chain runs the mapped Filters.
7. The Wrapper selects the appropriate Servlet and invokes its handler method such as `service`, `doGet`, or `doPost`.
8. The application generates the response; the container writes the response back to the client.

These steps may involve additional dispatches when using async, forward, include, or error handling. Certain operations do not necessarily run on the same initial thread.

## 7. How Are Servlets Invoked Concurrently?

In standard Servlet deployments, the container manages one Servlet instance per declaration and may invoke that Servlet from multiple concurrent requests. Therefore, never assume each request has its own Servlet object.

Unsafe example:

```java
public class SearchServlet extends HttpServlet {
    private String currentKeyword;

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {
        currentKeyword = request.getParameter("q");
        response.getWriter().write(search(currentKeyword));
    }
}
```

Two concurrent requests can overwrite `currentKeyword`, causing one request to return the other request's result.

A safer approach is to keep request-specific data in local variables:

```java
public class SearchServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {
        String keyword = request.getParameter("q");
        String result = search(keyword);
        response.getWriter().write(result);
    }
}
```

Local variables reside in the stack frame of the method invocation and cannot be overwritten by another request. However, the object that the variable references may still be a shared object. If multiple requests concurrently modify a shared cache, collection, or singleton service, synchronization or thread-safe data design is still required.

Some principles:

- Avoid storing request/user data in mutable Servlet fields.
- Use local variables for data belonging only to a single invocation.
- Design singleton services and caches with thread safety.
- Use transactions and appropriate locking mechanisms when updating shared data.
- Do not hold locks while waiting on network or database I/O if avoidable.
- If using `ThreadLocal`, always clean up the data in `finally` to prevent state leakage when threads are reused.

## 8. Synchronous Processing: Worker Thread Waits Until Request Completes

In synchronous processing, the worker thread executes Servlet logic and is typically held for the entire duration of request processing. If the Servlet calls a database or external HTTP service in a blocking manner, that thread remains occupied while waiting for the result.

Example:

```java
protected void doGet(HttpServletRequest request,
                     HttpServletResponse response)
        throws IOException {
    Order order = orderService.loadOrder(
        request.getParameter("id")); // May block

    response.setContentType("application/json");
    response.getWriter().write(toJson(order));
}
```

If the database takes 2 seconds to return a result, the worker thread remains occupied throughout that wait. When many requests wait on the database simultaneously, the number of busy workers can grow rapidly even when CPU is not fully utilized.

This is why you must observe both the thread pool and the database pool as well as dependent service response times. Increasing threads only increases how many requests can wait concurrently; it does not automatically make the database process faster.

## 9. Asynchronous Processing with AsyncContext

The Servlet API supports async processing to release the initial request-serving thread while other work is waiting to complete. A Servlet can call `request.startAsync()`, return control to the container, and complete the response later via `AsyncContext`.

Conceptual example:

```java
@WebServlet(urlPatterns = "/reports", asyncSupported = true)
public class ReportServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) {
        AsyncContext async = request.startAsync();
        async.setTimeout(30000);

        reportService.loadAsync(result -> {
            try {
                HttpServletResponse asyncResponse =
                    (HttpServletResponse) async.getResponse();
                asyncResponse.setContentType("application/json");
                asyncResponse.getWriter().write(result.toJson());
            } catch (IOException ex) {
                // Log and handle errors according to application policy.
            } finally {
                async.complete();
            }
        });
    }
}
```

This example illustrates the async lifecycle; the callback must be executed by an appropriate executor, and the application must safely manage errors, timeouts, task cancellation, and response completion. In real applications, ensure the response is only written by one control flow at a time and `complete()` is not called multiple times.

Points to note:

- Filters in the chain must support async if the request needs to go through async processing.
- `AsyncContext` timeouts must be handled; do not leave requests hanging indefinitely.
- If using an application-owned Executor, bound the queue and threads, handle task rejections, and shut down the pool properly according to lifecycle.
- `AsyncContext` does not automatically turn a blocking API into a non-blocking one.
- If the callback waits on a blocking database or HTTP client, the executor thread running the callback is still occupied.
- When using async dispatch, the container can route the request back into the pipeline to continue processing.

## 10. Non-blocking I/O in Servlets

Servlet 3.1 added non-blocking I/O APIs for requests and responses via `ReadListener` and `WriteListener`. This mechanism is useful when handling large bodies or streaming without holding a blocking thread for the entire time spent waiting on the socket.

For responses, an application can register a `WriteListener` and write only when `ServletOutputStream.isReady()` returns true. When the buffer can accept more data, the container invokes the `onWritePossible()` callback.

Conceptual example:

```java
ServletOutputStream output = response.getOutputStream();

output.setWriteListener(new WriteListener() {
    @Override
    public void onWritePossible() throws IOException {
        while (output.isReady() && hasMoreData()) {
            output.write(nextChunk());
        }
    }

    @Override
    public void onError(Throwable error) {
        // Log and terminate the data stream appropriately.
    }
});
```

The code above only describes the principle. A real implementation must manage stream state, data sources, resource closing, errors, and async lifecycle completion. Do not write when the stream is not ready; do not use callbacks as a place to perform prolonged blocking work.

Non-blocking I/O requires state- and callback-driven design. If an application only has a few simple endpoints, async/non-blocking can add complexity without clear benefits.

## 11. HTTP/2 and the Relationship Between Connection, Stream, and Request

HTTP/2 allows multiple streams to coexist over a single TCP connection. Each stream carries a separate request/response exchange. Frames from multiple streams can be interleaved on the same connection.

Therefore:

- A single HTTP/2 TCP connection can carry multiple active requests.
- You cannot infer the number of concurrent requests solely from the number of open sockets.
- Streams can be processed independently at the protocol layer, while still sharing resources such as connection, CPU, thread pool, and downstream services.
- HTTP/2's concurrent stream limit is different from the Connector's connection limit.

HTTP/2 does not mean a single thread handles all streams. Tomcat distributes work according to the Connector and Executor mechanisms of the version in use. Observe requests, streams, threads, and latency at the proper layer rather than just counting TCP connections.

## 12. Limits and Queues That Do Not Mean the Same Thing

Several attributes are easily confused:

| Attribute | What does it limit? | What does it NOT mean? |
|---|---|---|
| `maxConnections` | Maximum concurrent connections managed by the endpoint | Requests per second |
| `maxThreads` | Maximum worker threads in the Connector's internal pool | Maximum sockets |
| Executor `maxThreads` | Maximum threads in the shared pool | Each Connector having its own pool |
| `acceptCount` | Queue of incoming connections when the endpoint cannot accept more | Application business task queue |
| HTTP/2 max concurrent streams | Concurrent streams on a single connection per configured limit | Number of worker threads |
| Database pool max active | Maximum active database connections | Number of requests Tomcat can receive |

When the thread pool is completely busy, new tasks may wait or be rejected depending on the endpoint, Executor, queue, and configuration. When queues grow continuously, latency increases and the system can fall into cascading overload.

Distinguish the endpoint-level connection queue from the Executor's task queue and application-created queues. Each queue has different limits, timeouts, and rejection policies.

## 13. Sizing the Thread Pool by Workload

There is no single optimal `maxThreads` value for all applications. Sizing must be based on CPU time, I/O wait time, database pool, downstream concurrency, and server resource limits.

A rough way to estimate the average number of requests in the system is Little's Law: L = λ × W.



Where:

- `L`: average number of requests currently in the system.
- `λ`: average request completion rate (requests/second).
- `W`: average time from when a request enters the system until completion, in seconds.

For example, if a system processes 120 requests/second with an average time in the system of 0.25 seconds, the average number of requests in the system is approximately: L = 120 × 0.25 = 30.



This is only a steady-state average estimate. Peak load, tail latency, request mix, database wait times, and burst traffic can drive actual concurrency much higher.

When sizing:

- For CPU-bound workloads, too many workers can cause context switching and CPU contention.
- For blocking I/O workloads, worker count needs to account for wait time, but cannot grow infinitely.
- For database-bound workloads, the database pool limit and database capacity usually dictate useful concurrency.
- With multiple Tomcat instances, calculate total threads and total database connections across the entire cluster.
- Set timeouts and queue limits so the system can fail fast rather than holding requests waiting too long.

## 14. Monitoring the Thread Pool and Bottlenecks

When investigating slowness or timeouts, monitor these metrics:

| Metric | Meaning | Warning signs |
|---|---|---|
| Current thread count | Number of threads currently in the pool | Growing continuously or near max |
| Current threads busy | Number of threads currently busy | Close to max for prolonged periods |
| Max threads | Thread pool limit | Pool frequently hitting ceiling |
| Connection count | Number of open connections | High despite few requests, or long-lived sockets |
| Request count | Total requests processed | Increasing slowly while incoming traffic is high |
| Processing time | Cumulative/average processing time depending on metric | Increasing rapidly; needs breakdown by endpoint |
| Queue depth | Number of waiting tasks | Growing continuously |
| Rejected tasks | Tasks rejected | Signs of overload or queue/pool exhaustion |
| Database active/wait | Connections in use and wait time | Database pool saturated |

Tomcat can expose metrics via JMX, for example `ThreadPool` and `GlobalRequestProcessor` MBeans. Exact ObjectNames and attributes depend on the connector, version, and configuration. Verify via JConsole, VisualVM, or a metrics/JMX exporter rather than assuming all Tomcat versions share the same schema.

When busy threads are high, capture thread dumps to see what threads are doing. Common signs:

- Many threads simultaneously waiting for a JDBC connection.
- Many threads waiting on an HTTP client or socket read.
- Many threads blocked on the same monitor/lock.
- Many threads performing CPU-bound computation.
- Application background thread pool exhausting threads and queue growing.

A single thread dump at one point in time is just a snapshot. Capture multiple dumps spaced shortly apart to see if threads are making progress or stuck for long periods. When analyzing, correlate stack traces with request logs, database metrics, and downstream latency.

## 15. Common Concurrency Pitfalls in Servlet Applications

| Pitfall | Cause | Resolution |
|---|---|---|
| Requests reading each other's data | Mutable fields in Servlet or singleton | Use local variables, immutable objects, or synchronize shared data |
| Thread pool exhaustion | Long blocking requests, slow downstream, or thread leaks | Inspect stack traces, set timeouts, and optimize I/O |
| Database pool exhaustion | Requests holding connections long or pool too small | Shorten transactions, close connections properly, size pool |
| Deadlock | Threads acquiring locks in different orders | Shrink lock scope, enforce consistent lock ordering, analyze thread dumps |
| Unbounded queue growth | Tasks arriving faster than processing rate | Bound queues, apply backpressure and rejection policies |
| ThreadLocal leak | Not clearing data when threads are reused | Use try/finally and call remove |
| Async request never completes | Missing complete, unhandled timeout, or callback error | Manage lifecycle and AsyncListener |
| Concurrent response writes | Multiple callbacks writing to response | Designate a single response control flow and synchronize state |

Do not put `synchronized` around an entire Servlet method just to avoid race conditions. This can serialize every request on the same instance and severely degrade throughput. Identify which data is actually shared and apply synchronization with the proper scope.

## 16. Diagnostic Workflow from Request to Thread

When requests are slow or timing out, investigate in order:

1. **Connectivity:** Can clients connect to the right IP/port? Are there resets, timeouts, or TLS handshake errors?
2. **Connector:** Are connections hitting `maxConnections`? Are Acceptor/Poller functioning?
3. **Executor:** Are busy threads near max? Are task queues growing or tasks being rejected?
4. **HTTP parsing:** Do requests have overly large headers/bodies, slow clients, or long-held connections?
5. **Catalina pipeline:** Are Valves, Filters, or authentication slowing down the request?
6. **Servlet:** Which endpoints take time? Are there locks, CPU loops, or long synchronous processing?
7. **Dependencies:** Are the database, HTTP services, message broker, or filesystem slow?
8. **Response:** Is the response experiencing backpressure from slow-reading clients or large payloads?

Combine access logs with processing times, application tracing, JMX metrics, thread dumps, and dependency metrics to isolate the issue. A request can spend time across multiple layers; looking only at total latency does not tell you where the thread is being held.

## 17. Thread and Concurrency Operational Checklist

Before deploying an application to production, verify:

- [ ] Identified whether the Connector uses NIO or NIO2 and the corresponding Tomcat version.
- [ ] Identified whether the Connector uses an internal pool or a shared Executor.
- [ ] Sized thread pools according to workload and downstream limits.
- [ ] Configured connection, queue, and timeout limits.
- [ ] Servlets do not store request state in shared mutable fields.
- [ ] Singleton services, caches, and shared collections are thread-safe.
- [ ] Database connections are closed properly and transactions are kept short.
- [ ] `AsyncContext` has timeouts, error handling, and lifecycle completion.
- [ ] Application-owned Executors have bounded queues, rejection policies, and shutdown handling.
- [ ] Metrics exist for busy threads, connection count, queues, request latency, and database pools.
- [ ] A procedure exists to capture and analyze thread dumps when bottlenecks occur.
- [ ] Tested concurrent load, burst traffic, and soak tests in staging.

Tomcat accepts connections, monitors sockets, and dispatches tasks via Connector/Executor before requests enter Catalina's pipeline and Servlets. Understanding each layer accurately helps choose appropriate limits, write thread-safe Servlets under concurrent requests, and pinpoint bottlenecks when the system slows down.
