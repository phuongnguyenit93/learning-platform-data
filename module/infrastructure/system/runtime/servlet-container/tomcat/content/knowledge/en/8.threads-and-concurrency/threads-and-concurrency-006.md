# Blocking I/O in Servlets on Top of a Non-Blocking Connector

Apache Tomcat can use the NIO Connector to monitor many network connections via Poller/Selector without holding a dedicated thread for every idle socket. However, the word "non-blocking" in the Connector's name does not mean the entire request/response cycle is non-blocking. With standard NIO/NIO2 HTTP Connectors, Tomcat reads HTTP request headers in a non-blocking manner and waits for the next keep-alive request in a non-blocking manner, whereas reading the request body and writing response headers/body are still blocking operations at the Connector. Once a request is handed to the application, `doGet()`, `doPost()`, or the service layer may also call blocking JDBC, HTTP client, or file APIs and hold the worker thread.

This is a key operational point in Tomcat: **a non-blocking Connector at the socket layer and a blocking Servlet at the application processing layer are two different properties**. NIO helps Tomcat manage connections efficiently; Async Servlets and non-blocking I/O APIs help applications reduce how long request threads are held while waiting on data. To choose the right mechanism, you need to know exactly which layer is holding the thread.

## 1. Blocking I/O and Non-Blocking I/O

### 1.1. What Is Blocking I/O?

With blocking I/O operations, the calling thread waits until the operation can proceed or complete according to the API contract. While waiting, the thread cannot process another request.

Example in a Servlet:

```java
protected void doPost(HttpServletRequest request,
                      HttpServletResponse response) throws IOException {
    try (InputStream input = request.getInputStream()) {
        byte[] buffer = new byte[8192];
        int length;

        while ((length = input.read(buffer)) != -1) {
            processChunk(buffer, length);
        }
    }
}
```

`InputStream.read()` may wait if the client has not sent enough subsequent data yet. If a client uploads slowly, the thread executing `doPost()` can be held for a long time. Similarly, `OutputStream.write()` can wait when a client reads data slowly and the write buffer has no room left.

Blocking I/O is not always bad. For short requests, fast operations, and steady load, blocking code is usually easier to read, easier to debug, and sufficiently efficient. Problems arise when many requests wait on slow I/O simultaneously, exhausting Tomcat's thread pool.

### 1.2. What Is Non-Blocking I/O?

With non-blocking I/O, reads or writes are performed only when data or writability is ready. If not ready, the thread does not sit waiting; the I/O management component notifies the application when readiness changes so processing can continue.

A simplified model:

```text
Blocking:
Request thread -> read() -> wait for data -> continue processing -> return response

Non-blocking:
Request thread -> register listener -> return thread to pool
                                         |
                                         v
                                    Data ready
                                         |
                                         v
                                 Callback invoked
                                         |
                                         v
                               Continue read/write
```

Non-blocking does not mean operations finish faster on their own. It changes how threads wait: instead of holding a thread while waiting, the application registers for events and continues when reading/writing is possible. CPU work or a blocking JDBC call still requires dedicated execution resources.

### 1.3. Distinguishing Three Commonly Confused Layers

| Layer | Mechanism | Example |
|---|---|---|
| Network Connector | NIO Selector/Poller monitors socket readability/writability | `Http11NioProtocol` |
| Servlet request processing | Synchronous or asynchronous Servlet processing | `doGet()`, `AsyncContext` |
| Application/downstream I/O | APIs used by services to access resources | JDBC, HTTP client, file I/O, message broker |

An application can use an NIO Connector while still blocking at the latter two layers. For example, Tomcat uses a selector to wait for incoming requests, then runs the servlet on a worker thread; the servlet calls JDBC `executeQuery()` and holds the worker thread until the database returns results.

## 2. How Does the NIO Connector Handle Connections?

### 2.1. From Socket to Servlet

For an HTTP/1.1 NIO Connector, the high-level flow can be described as follows:

```mermaid
flowchart TD
    A[Client TCP connection] --> B[Acceptor accepts socket]
    B --> C[Poller / Selector registers readiness]
    C --> D{Socket has event?}
    D -->|Not yet| C
    D -->|Readable / Writable| E[Socket processing]
    E --> F[Coyote HTTP processor]
    F --> G[Catalina Adapter and Container pipeline]
    G --> H[Filter chain and Servlet]
    H --> I[Application / service]
    I --> J[HTTP response]
    J --> C
```

At a high level:

1. **Acceptor** accepts a new TCP connection from the operating system.
2. **Poller/Selector** monitors socket status, such as having data to read or being able to write further.
3. When the socket has an appropriate event, Tomcat continues socket processing and hands protocol work to the corresponding handler.
4. **Coyote** parses HTTP and forwards the request through the Adapter.
5. **Catalina** routes the request through Engine, Host, Context, pipeline, filters, and servlet.
6. The application creates a response; the Connector sends data back to the client. With standard NIO/NIO2 Connectors, writing response headers/body can still block.

Exact thread names, step counts, and dispatch points depend on implementation, Tomcat version, and Executor configuration. The diagram highlights the key boundary: the Poller monitors socket readiness; Servlet code can run on separate worker threads.

### 2.2. "Non-Blocking Connector" Does Not Mean Body and Response Are Non-Blocking

Tomcat's official Connector comparison table clearly distinguishes the I/O stages of Java NIO and NIO2:

| Stage | Standard NIO/NIO2 Connector |
|---|---|
| Socket polling | Yes |
| Reading HTTP request headers | Non-blocking |
| Reading HTTP request body | Blocking |
| Writing HTTP response headers and body | Blocking |
| Waiting for next request on keep-alive connection | Non-blocking |
| TLS handshake | Non-blocking |

This is important to remember when reading docs or configuring `Http11NioProtocol`: the Connector uses polling to manage sockets and avoid holding threads for connections waiting for the next request, yet body/response stages can still occupy worker threads. Servlet 3.1+ Non-blocking I/O APIs add callback mechanisms for applications to read `ServletInputStream` and write `ServletOutputStream` when ready. That is a separate API layer and is not automatically enabled just because the Connector uses NIO.

### 2.3. The Poller Does Not Hold a Worker Thread for Every Idle Connection

When a keep-alive connection has no new request yet, the NIO Connector can keep the socket monitored by the Poller. The worker thread that handled the previous request can return to the pool to serve another request. This is why NIO can manage more concurrent connections than request threads.

Once a request arrives and is dispatched to the application, a worker thread still has to execute Servlet logic. If that logic blocks, the thread is held until the work returns or is timed out/interrupted by relevant mechanisms.

Therefore, you cannot infer that `maxConnections` and `maxThreads` should be equal. Tomcat can hold more connected sockets than worker threads, yet concurrently running requests are still capped by the thread pool and downstream resources.

### 2.4. NIO Does Not Turn All I/O Operations into Non-Blocking

The NIO Connector controls the HTTP socket between the client and Tomcat. It does not automatically convert the following APIs to non-blocking:

- `request.getInputStream().read()` when a Servlet reads the request body synchronously.
- `response.getOutputStream().write()` when writing the response synchronously.
- `DataSource.getConnection()` or `PreparedStatement.executeQuery()`.
- `Files.readAllBytes()`, `FileInputStream.read()`, or blocking file operations.
- Synchronous HTTP clients, synchronous LDAP clients, or message broker calls using blocking APIs.
- `Thread.sleep()`, lock contention, or waiting on `Future.get()`.

These operations still occupy the calling thread. Analyze call stacks and wait times to determine whether blocking occurs in the Connector, Servlet, or dependent services.

## 3. Why Are Servlets Still Blocking on an NIO Connector?

### 3.1. Synchronous Servlets Are the Default Model

In a synchronous Servlet, Tomcat invokes `service()` and then handler methods such as `doGet()` or `doPost()` on the request-processing thread. When the method returns, the container can complete the response and reuse the thread.

Example:

```java
@WebServlet("/orders")
public class OrdersServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {

        Order order = orderService.findById(
                request.getParameter("id"));

        response.setContentType("application/json");
        response.getWriter().write(toJson(order));
    }
}
```

If `orderService.findById()` calls JDBC synchronously, the request thread must wait for the database. If `response.getWriter().write()` has to wait for the client to read data, the request thread can also be held. The NIO Connector does not eliminate either of these wait points.

### 3.2. Common Sources of Blocking

| Wait Source | Example | Impact on Request Thread |
|---|---|---|
| Slow client upload | Synchronous request body read | Thread held while waiting for more bytes from client |
| Slow client download | Synchronous response write | Thread held when socket/buffer cannot accept more data |
| Database | Connection acquisition, query, commit | Thread waits on pool, network, or database execution |
| Downstream HTTP | Synchronous REST API call | Thread waits for connection, response, or timeout |
| File system | Large file read/write | Thread waits on storage device or filesystem |
| Locks and monitors | `synchronized`, `Lock.lock()` | Thread waits for another thread to release lock |
| Future wait | `future.get()` | Thread waits for result of other work |
| Sleep/retry | `Thread.sleep()` | Thread does no work yet stays occupied |

A single request can hit multiple blocking sources in sequence. For example: 200 ms waiting for a connection, 800 ms querying the database, 600 ms calling another API, and 100 ms writing the response. The request thread may be held for roughly 1.7 seconds even though actual CPU work used only a tiny fraction of that time.

### 3.3. Slow Clients Can Exhaust the Thread Pool

Suppose many clients upload slowly. The NIO Poller still manages sockets efficiently, yet once Tomcat dispatches requests to a synchronous Servlet and the Servlet reads bodies using `InputStream.read()`, worker threads can be held waiting for data. As the number of such requests grows, the thread pool runs low on free threads to handle new requests.

A similar situation occurs when clients read responses slowly. If the application writes large responses via a blocking output stream, worker threads can wait for socket writability.

Mitigations include bounding request sizes, setting appropriate timeouts, bounding processing times, using proper streaming mechanisms, and switching to Servlet non-blocking I/O when genuinely needed.

## 4. Thread Pool and Concurrency Limits in Tomcat

### 4.1. `maxThreads` Is Not Maximum Connections

For a Connector using an internal Executor, `maxThreads` limits the Connector's concurrent request-processing threads. If the Connector uses a separately declared Executor, thread management belongs to that Executor and `maxThreads` on the Connector is no longer the primary limit source.

Parameters to distinguish:

| Attribute | Role |
|---|---|
| `maxThreads` | Processing thread limit when the Connector uses an internal Executor |
| `minSpareThreads` | Minimum spare threads the pool tries to maintain |
| `maxConnections` | Limit on connections the endpoint can manage concurrently per implementation |
| `acceptCount` | Queue length provided by the OS for new connections when `maxConnections` is reached |
| `connectionTimeout` | Connection wait timeout in stages defined by the Connector; does not replace DB or HTTP client timeouts |
| Executor `maxThreads` | Thread limit if the Connector is attached to a shared Executor |

Exact semantics and defaults may vary by version, protocol, and configuration. Consult the Configuration Reference for the exact Tomcat version you run.

### 4.2. NIO Connector Configuration Example

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    maxThreads="200"
    minSpareThreads="25"
    maxConnections="8192"
    acceptCount="100" />
```

The numbers above are illustrative only, not an optimal configuration for all applications. When tuning, review CPU count, downstream wait times, blocking request ratio, heap, connection pools, and actual load characteristics.

If using a shared Executor:

```xml
<Service name="Catalina">
    <Executor
        name="tomcatRequestPool"
        namePrefix="tomcat-exec-"
        maxThreads="200"
        minSpareThreads="25" />

    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="tomcatRequestPool"
        maxConnections="8192"
        acceptCount="100" />

    <Engine name="Catalina" defaultHost="localhost">
        <Host name="localhost" appBase="webapps" />
    </Engine>
</Service>
```

`Executor` is a child element of `Service` and must appear before Connectors referencing it. In this model, multiple Connectors can share an Executor. Account for total load from all Connectors and applications sharing that pool. A request waiting long on the database still occupies a thread in the Executor.

### 4.3. How Does Blocking I/O Exhaust the Thread Pool?

Suppose a pool has 200 worker threads. If 200 requests simultaneously wait on a downstream service, the pool has no free threads left to run other requests, even though machine CPU may still be low.

```mermaid
flowchart TD
    A[Request arrives via NIO Connector] --> B[Dispatch to worker pool]
    B --> C{Free worker available?}
    C -->|Yes| D[Run Servlet]
    C -->|No| E[Request must wait or is limited at connection/queue layer]
    D --> F[Call blocking JDBC / HTTP]
    F --> G[Worker thread is held]
    G --> H{Downstream returned result?}
    H -->|Not yet| G
    H -->|Yes| I[Complete response, return worker to pool]
```

This is thread starvation caused by I/O wait time. Increasing `maxThreads` can temporarily raise capacity, but if the database or external service is already overloaded, more threads can put additional pressure on the backend.

### 4.4. Estimating Waiting Requests

Little's Law provides a useful estimate:

\[
L = \lambda \times W
\]

Where:

- `L` is the average number of requests currently in the system.
- `λ` is the request arrival rate, e.g., requests/second.
- `W` is the average time a request spends in the system, in seconds.

For example, at 120 requests/second and an average processing time of 0.5 seconds:

\[
L = 120 \times 0.5 = 60
\]

On average, around 60 requests are processing or waiting at that time. If duration rises to 2 seconds due to slow downstream:

\[
L = 120 \times 2 = 240
\]

Concurrent requests rise to about 240. If every request holds a worker thread for most of that time, a 200-thread pool can saturate. This is an average estimate; load spikes, latency distributions, and queues must be measured separately.

## 5. Async Servlets: Releasing the Request Thread While Waiting

### 5.1. What Problem Does `AsyncContext` Solve?

The Servlet API has supported asynchronous processing since Servlet 3.0. An application calls `request.startAsync()` to switch the request to asynchronous mode. When the Servlet method returns without calling `complete()` or `dispatch()`, the container keeps the request/response in async state while allowing the initial request thread to return to the pool.

A common flow:

1. Tomcat dispatches the request to a worker thread.
2. The Servlet calls `startAsync()` and registers the work to be performed.
3. The Servlet returns; the initial request thread is released.
4. Work completes on another executor or callback.
5. The application writes the response and calls `async.complete()`, or calls `async.dispatch()` to return to container processing.

Async Servlets prevent Tomcat's request threads from waiting for the entire asynchronous processing duration. However, they do not automatically convert a blocking call into non-blocking. If a dedicated worker calls synchronous JDBC and waits 2 seconds, that worker is still held for 2 seconds; the benefit is that Tomcat's request thread pool is not occupied during that wait.

### 5.2. Requirements to Enable Async

The Servlet and all Filters in the processing chain must support async. With annotations:

```java
@WebServlet(urlPatterns = "/reports", asyncSupported = true)
public class ReportsServlet extends HttpServlet {
    // ...
}
```

For Filters, declare `asyncSupported = true` in `@WebFilter` or the corresponding `web.xml` configuration. If a Filter in the chain does not support async, `request.isAsyncSupported()` may return `false` and calling `startAsync()` will fail with `IllegalStateException`.

### 5.3. Offloading Blocking Work to a Bounded Executor

The following example illustrates a request generating a report via a blocking service. The Executor must have managed lifecycle and a bounded queue:

```java
@WebServlet(urlPatterns = "/reports", asyncSupported = true)
public class ReportsServlet extends HttpServlet {
    private final ExecutorService reportExecutor =
            new ThreadPoolExecutor(
                    8,
                    8,
                    0L,
                    TimeUnit.MILLISECONDS,
                    new ArrayBlockingQueue<>(100),
                    new ThreadPoolExecutor.AbortPolicy());

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {

        AsyncContext async = request.startAsync();
        async.setTimeout(30_000);

        try {
            reportExecutor.execute(() -> {
                try {
                    // May be blocking JDBC or HTTP client.
                    String report = reportService.generate();

                    HttpServletResponse asyncResponse =
                            (HttpServletResponse) async.getResponse();
                    asyncResponse.setContentType("text/plain; charset=UTF-8");
                    asyncResponse.getWriter().write(report);
                } catch (Exception ex) {
                    HttpServletResponse asyncResponse =
                            (HttpServletResponse) async.getResponse();
                    asyncResponse.setStatus(
                            HttpServletResponse.SC_INTERNAL_SERVER_ERROR);
                } finally {
                    async.complete();
                }
            });
        } catch (RejectedExecutionException ex) {
            response.setStatus(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            async.complete();
        }
    }

    @Override
    public void destroy() {
        reportExecutor.shutdown();
        try {
            if (!reportExecutor.awaitTermination(10, TimeUnit.SECONDS)) {
                reportExecutor.shutdownNow();
            }
        } catch (InterruptedException ex) {
            reportExecutor.shutdownNow();
            Thread.currentThread().interrupt();
        }
        super.destroy();
    }
}
```

This is a skeleton example illustrating separating the request thread from the worker performing I/O. In real applications, add an `AsyncListener` to handle timeouts/errors, cancel work appropriately, prevent the worker from writing the response after the request has timed out or completed, and shut down `reportExecutor` when the Context stops. Do not use an unbounded executor or create a new thread per request. `reportService` must also be injected/initialized per the actual framework.

### 5.4. Timeouts, Errors, and `AsyncContext` Lifecycle

`AsyncContext` can end in the following ways:

- `complete()`: finishes async processing and commits the response per container workflow.
- `dispatch()`: transfers the request back to the container to continue processing a resource/path.
- Timeout: container fires a timeout event; the application must handle it and finish or dispatch per design.
- Error: errors during async processing are reported via the corresponding callback/listener.

You can register an `AsyncListener` to observe:

- `onComplete`: async request completed.
- `onTimeout`: exceeded allowed duration.
- `onError`: an error occurred during async processing.
- `onStartAsync`: a new async cycle began after async dispatch/restart.

Do not access request/response after async has completed. Also do not allow a worker thread to continue writing the response after a timeout handler has completed the request. Design shared completion state or cancellation to avoid race conditions.

## 6. Servlet 3.1+ Non-Blocking I/O API

### 6.1. Difference from AsyncContext

`AsyncContext` allows a request to continue processing after the initial Servlet method returns. Servlet 3.1 adds non-blocking APIs for request/response bodies:

- `ServletInputStream.setReadListener(ReadListener)` to read when input data is ready.
- `ServletOutputStream.setWriteListener(WriteListener)` to write when output is ready.

These two APIs use callbacks instead of a thread calling `read()` or `write()` and waiting. Non-blocking I/O must be used during async processing or HTTP upgrade mode per the Servlet specification; in typical examples, call `startAsync()` before registering listeners.

Code examples in this article use the `jakarta.servlet` namespace (Tomcat 10+). For Tomcat 9, use the `javax.servlet` namespace; Servlet non-blocking I/O has existed since Servlet 3.1 and thus is available in Tomcat 9 / Servlet 4.0.

### 6.2. Reading the Request Body with `ReadListener`

States to understand:

- `isReady()`: whether reading can proceed without blocking.
- `isFinished()`: whether the entire request body has been read.
- `onDataAvailable()`: container notifies that data is available to read.
- `onAllDataRead()`: all data has been read.
- `onError(Throwable)`: an error occurred during reading.

Skeleton example:

```java
@WebServlet(urlPatterns = "/upload-stream", asyncSupported = true)
public class UploadStreamServlet extends HttpServlet {
    @Override
    protected void doPost(HttpServletRequest request,
                          HttpServletResponse response)
            throws IOException {

        AsyncContext async = request.startAsync();
        ServletInputStream input = request.getInputStream();

        input.setReadListener(new ReadListener() {
            private final byte[] buffer = new byte[8192];

            @Override
            public void onDataAvailable() throws IOException {
                while (input.isReady() && !input.isFinished()) {
                    int length = input.read(buffer);
                    if (length > 0) {
                        // Pass chunk to a fast, memory-bounded sink.
                        // Do not call blocking database/file APIs here.
                        consumeAvailableChunk(buffer, length);
                    }
                }
            }

            @Override
            public void onAllDataRead() throws IOException {
                HttpServletResponse asyncResponse =
                        (HttpServletResponse) async.getResponse();
                asyncResponse.setStatus(HttpServletResponse.SC_NO_CONTENT);
                async.complete();
            }

            @Override
            public void onError(Throwable error) {
                async.complete();
            }
        });
    }
}
```

`consumeAvailableChunk()` is an illustrative function, not a Servlet API. In a real implementation, ensure the sink processes quickly or hands chunks to a pipeline with backpressure and capacity bounds. If this function writes to a file via blocking `FileOutputStream` or calls synchronous JDBC, the callback blocks again and non-blocking benefits are lost.

Do not read further when `isReady()` returns `false`. Do not write a waiting loop like `while (!input.isReady())`; the container will invoke the callback when more data arrives. `setReadListener()` may only be called once per stream in the appropriate cycle, and do not mix `getReader()` with `getInputStream()` on the same request.

### 6.3. Writing the Response with `WriteListener`

For large responses or slow-reading clients, `WriteListener` allows the application to write in batches when the output stream is ready.

```java
@WebServlet(urlPatterns = "/download-stream", asyncSupported = true)
public class DownloadStreamServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {

        AsyncContext async = request.startAsync();
        response.setContentType("text/plain; charset=UTF-8");

        ServletOutputStream output = response.getOutputStream();
        byte[] data = createSmallDemoPayload();

        output.setWriteListener(new WriteListener() {
            private int offset;

            @Override
            public void onWritePossible() throws IOException {
                while (output.isReady() && offset < data.length) {
                    int length = Math.min(4096, data.length - offset);
                    output.write(data, offset, length);
                    offset += length;
                }

                if (offset == data.length) {
                    async.complete();
                }
            }

            @Override
            public void onError(Throwable error) {
                async.complete();
            }
        });
    }
}
```

`createSmallDemoPayload()` is an illustrative function. For large files, do not load the entire content into a byte array; use a data source readable in chunks, bound memory, and only fetch the next chunk when output is ready.

In `onWritePossible()`, write only while `output.isReady()` is `true`. When it returns `false`, stop writing and let the container invoke the callback again when the socket can accept more data. Do not use a busy loop to wait for writability and do not call `Thread.sleep()` inside the callback.

### 6.4. Non-Blocking I/O Does Not Make Databases or Files Non-Blocking

`ReadListener` and `WriteListener` only govern reading/writing of Servlet requests/responses. If the callback invokes:

- blocking JDBC,
- blocking file I/O,
- a blocking HTTP client,
- a queue API that waits indefinitely,

then the callback thread can still be held. To achieve end-to-end non-blocking behavior, downstream layers must also use appropriate async/non-blocking APIs or be offloaded to a bounded executor with backpressure.

## 7. Choosing Between Blocking, Async, and Non-Blocking I/O

### 7.1. When to Keep Synchronous Servlets?

Synchronous Servlets are a sensible choice when:

- Requests are short and I/O times are predictable.
- Concurrent request count is moderate.
- Frameworks/services use blocking APIs and there is no large streaming requirement.
- The development team wants linear, easy-to-follow code flow.

There is no need to convert every endpoint to async merely because Tomcat uses NIO. Async adds state, callbacks, timeouts, and potential race conditions; apply it only when there is a measurable benefit.

### 7.2. When to Use AsyncContext?

`AsyncContext` is useful when a request must wait on work with unpredictable or long completion times, such as:

- Calling an external API with an async client.
- Waiting for a callback from another system.
- Processing a background task whose result is returned later for the request.
- Long polling or requests kept open waiting for events.
- Offloading a blocking operation to a separate bounded executor to avoid holding Tomcat request threads.

If offloading blocking I/O, treat that thread pool as a distinct resource. Bounded queues, timeouts, cancellation, and rejection policies are mandatory in high-load systems.

### 7.3. When to Use Servlet Non-Blocking I/O?

Non-blocking I/O fits when the application needs:

- Streaming uploads/downloads with slow clients.
- Processing large request bodies chunk by chunk.
- Writing large responses without holding request threads while sockets are not writable.
- Integrating with a data processing pipeline that enforces backpressure.
- Building a gateway or proxy forwarding streaming data.

If the application merely reads a small JSON payload and runs a fast database query, synchronous APIs can be simpler. If streaming large payloads is needed, non-blocking I/O can reduce the number of threads held waiting on the network.

### 7.4. Comparison Table

| Criterion | Blocking Servlet | AsyncContext with Blocking Worker | Servlet Non-Blocking I/O |
|---|---|---|---|
| Initial request thread | Held until Servlet returns | Released after Servlet returns | Released after registering listener and returning |
| How data is waited on | Thread waits inside `read()`/`write()` | Dedicated worker may wait | Callback when stream is ready |
| Blocking JDBC | Holds request thread | Holds dedicated worker thread | Still blocks if called directly in callback |
| Complexity | Low | Moderate, requires async lifecycle management | Higher, requires state and backpressure management |
| Best suited for | Short requests, linear logic | Long waits or async APIs/offloading | Streaming and readiness-driven socket I/O |

## 8. Backpressure and Resource Protection

### 8.1. Why Are Unbounded Queues Dangerous?

When a downstream service slows down, waiting requests can grow quickly. If an application moves all work into an unbounded queue, Tomcat request threads may be freed, yet heap usage climbs because the queue retains tasks, payloads, and request contexts.

A bounded executor:

```java
ExecutorService ioExecutor = new ThreadPoolExecutor(
        16,
        16,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.AbortPolicy());
```

When the queue is full, `RejectedExecutionException` lets the application respond predictably, such as with HTTP 503 or 429 depending on policy. Do not silently spawn more threads or drop tasks without recording them.

### 8.2. Backpressure in Streaming

With non-blocking output, when `isReady()` returns `false`, the application should pause producing/pushing more data until the next callback indicates the stream is ready. This coordinates producer speed with client consumption capacity.

A good pipeline should:

- Bound the number of chunks held in memory.
- Avoid reading upstream data faster than downstream write capacity over prolonged periods.
- Cancel or close upstream when the client disconnects.
- Have timeouts for each stage.
- Bound request and response sizes.
- Have appropriate retry logic without infinite loops.

If the producer consistently generates data faster than the consumer, backpressure or queue bounds are essential to avoid unbounded heap growth.

### 8.3. Per-Layer Timeouts

Do not use a single timeout for all kinds of waits. Distinguish:

| Layer | Timeouts to consider |
|---|---|
| Client → Connector | Connection timeout, upload/read timeout, and request limits |
| Async Servlet | Async timeout and `onTimeout` handling policy |
| Executor | Queue wait time, queue limit, and task deadline |
| JDBC | Connection acquisition timeout, query timeout, and transaction timeout |
| Downstream HTTP | Connect timeout, response timeout, and cancellation |
| Load balancer/proxy | Idle timeout, response timeout, and drain timeout |
| Shutdown | Request drain time and service/container grace period |

Timeouts must align with the overall deadline. If a proxy times out after 30 seconds while the application keeps running a query for 2 minutes, request threads or workers may stay occupied after the client has given up. When a request is canceled, propagate cancellation to downstream work if APIs support it.

## 9. Monitoring Blocking and Thread Starvation in Tomcat

### 9.1. Metrics to Monitor

With JMX, you can monitor ThreadPool and GlobalRequestProcessor MBeans. ObjectName values depend on the connector, such as `http-nio-8080`.

| Metric | Meaning | Warning signs |
|---|---|---|
| `currentThreadCount` | Threads currently in pool | Growing continuously or approaching limit |
| `currentThreadsBusy` | Threads currently busy | Frequently near `maxThreads` |
| `maxThreads` | Pool thread limit | Compare against actual load and latency |
| `requestCount` | Total processed requests | Used to compute throughput over an interval |
| `processingTime` | Cumulative request processing time per MBean | Track trends, combine with percentiles from APM |
| `maxTime` | Longest recorded request duration | May indicate outlier requests |
| `errorCount` | Error response count per counter | Correlate with HTTP 5xx and application logs |

MBean attributes and names may vary by version/connector. Do not look only at CPU; thread pool saturation due to blocking I/O can happen while CPU remains low.

### 9.2. Using Thread Dumps to Find Where Threads Block

When `currentThreadsBusy` climbs high, take multiple thread dumps spaced a few seconds apart to identify persistent thread states:

```bash
jcmd "$TOMCAT_PID" Thread.print
```

Common signs:

- Many `http-nio-8080-exec-*` threads simultaneously waiting in the JDBC driver or connection pool.
- Many threads waiting on socket reads in an HTTP client.
- Threads in `java.io`, `FileInputStream`, or filesystem calls.
- Threads `WAITING`/`BLOCKED` on an application lock.
- Threads waiting on `Future.get()` or `CountDownLatch.await()`.
- Threads inside `ServletInputStream.read()` or `ServletOutputStream.write()` due to slow clients.

A single thread dump is a point-in-time snapshot. Consecutive dumps help distinguish threads waiting legitimately, stuck threads, and deadlocks. Use APM/traces to tie stack traces to endpoints and downstream calls.

### 9.3. Combining Access Logs and APM

Access logs can record request path, status, processing time, and bytes sent/received. APM can break down time spent in Servlets, JDBC, HTTP clients, and service calls. When investigating, cross-check:

1. Which endpoints show increased latency?
2. Is the slow request ratio concentrated on a specific dependency?
3. Does `currentThreadsBusy` rise at the same time as latency?
4. Is CPU high or are most threads `WAITING`/`BLOCKED`?
5. Is the database connection pool exhausted?
6. Is the async executor queue growing?
7. Are there many slow upload/download clients or large responses?

Only increase `maxThreads` once you know the bottleneck is thread capacity and downstream services can handle added load. If the database is out of connections or an external API is rate-limited, adding threads only puts more requests into waiting.

## 10. Practice: Identifying Blocking in an Endpoint

Suppose `/orders` runs on Tomcat's NIO Connector. As load rises, users report slow requests while CPU is not high.

**Step 1 — Inspect the thread pool.** Use JMX to check `currentThreadsBusy`, `currentThreadCount`, and `maxThreads`. If busy threads stay close to the limit for a long period, determine whether the pool is saturated.

**Step 2 — Collect thread dumps.** Capture two or three dumps spaced a few seconds apart. Locate `http-nio-*-exec-*` threads and the call stacks where they wait.

**Step 3 — Classify the wait point.** If threads wait on `DataSource.getConnection()`, inspect the database pool. If waiting on `executeQuery()`, inspect queries and the database. If waiting on socket read in an HTTP client, inspect downstream and response timeouts. If waiting on `ServletInputStream.read()`, inspect client uploads.

**Step 4 — Measure per-layer timings.** Use APM/traces or logs with correlation IDs to separate connection acquisition, query, API calls, and response writing times. Never log credentials or sensitive payloads.

**Step 5 — Choose remediation.** Optimize queries or timeouts if the database is slow; use an async HTTP client if downstream supports it; use `AsyncContext` with a bounded executor if offloading blocking work is needed; use `ReadListener`/`WriteListener` for streaming requests/responses.

**Step 6 — Load test and verify backpressure.** Verify latency percentiles, thread usage, queue size, memory, and downstream connections. Simulate slow clients and slow dependencies to confirm the system does not build unbounded queues.

**Step 7 — Monitor after changes.** Roll out incrementally, compare before/after metrics, and confirm the thread pool retains headroom during peak hours.

## 11. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming NIO Connector makes Servlets non-blocking | Underestimating worker threads held | Analyze connector, Servlet, and downstream I/O separately |
| Calling synchronous JDBC in non-blocking callbacks | Callback thread still blocks | Use suitable async APIs or offload to a bounded executor |
| Creating a new thread per request | Higher context switching, heap usage, and resource exhaustion risk | Use a bounded executor and clear rejection policy |
| Using an unbounded queue | Heap grows when downstream slows down | Use a bounded queue, backpressure, and overload responses |
| Raising `maxThreads` without measuring downstream | Database/external API gets further overloaded | Check pools, timeouts, throughput, and latency before raising |
| Calling `Future.get()` on request thread | Thread still waits for result like blocking | Use callbacks/`AsyncContext`, or handle synchronously if work is short |
| Looping on `isReady()` | Busy loop burns CPU | Exit callback when not ready, wait for next callback |
| Ignoring async timeouts/errors | Hanging requests or workers keep running after client gives up | Use `AsyncListener`, cancellation, and deadlines |
| Writing response after `async.complete()` | Race condition and closed-response errors | Manage completion state with a single termination path |
| Not closing executor on Context stop | Surviving threads and classloader leaks after redeploy | Shut down executor in lifecycle callbacks |
| Using non-blocking APIs for every endpoint | Adds complexity with no clear gain | Choose based on load profile and real wait times |

## 12. Key Takeaways

- The NIO Connector uses readiness/selectors to manage sockets efficiently; it does not automatically make Servlet or service-layer code non-blocking.
- Synchronous Servlets run on request worker threads. Blocking on request bodies, responses, JDBC, HTTP clients, or file I/O still holds that thread.
- NIO can monitor many idle connections with the Poller; `maxConnections` is not synonymous with `maxThreads`.
- `AsyncContext` lets you return the request thread to the pool while the request continues in async mode. Separate blocking workers still need their own threads and limits.
- Servlet 3.1+ provides `ReadListener` and `WriteListener`; only read/write when `isReady()` allows and do not busy-wait.
- Non-blocking I/O on Servlet streams does not turn JDBC or file APIs into non-blocking calls.
- Use bounded executors, bounded queues, timeouts, cancellation, and backpressure to protect resources.
- Monitor `currentThreadsBusy`, latency, thread dumps, connection pools, and downstream timings; low CPU does not rule out thread starvation.
- Increase `maxThreads` only after measuring the bottleneck and confirming dependencies can handle extra load.

## Official References

- [Apache Tomcat 11 — HTTP Connector Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — Executor Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/executor.html)
- [Apache Tomcat 11 — Monitoring and Management](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Jakarta Servlet 6.1 Specification](https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1)
- [Tomcat 11 Servlet API — AsyncContext](https://tomcat.apache.org/tomcat-11.0-doc/servletapi/jakarta/servlet/AsyncContext.html)
- [Tomcat 11 Servlet API — ServletInputStream](https://tomcat.apache.org/tomcat-11.0-doc/servletapi/jakarta/servlet/ServletInputStream.html)
- [Tomcat 11 Servlet API — ServletOutputStream](https://tomcat.apache.org/tomcat-11.0-doc/servletapi/jakarta/servlet/ServletOutputStream.html)
- [Tomcat 11 Servlet API — ReadListener](https://tomcat.apache.org/tomcat-11.0-doc/servletapi/jakarta/servlet/ReadListener.html)
- [Tomcat 11 Servlet API — WriteListener](https://tomcat.apache.org/tomcat-11.0-doc/servletapi/jakarta/servlet/WriteListener.html)
