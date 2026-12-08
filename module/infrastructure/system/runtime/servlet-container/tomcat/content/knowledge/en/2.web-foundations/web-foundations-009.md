# Blocking I/O, Non-Blocking I/O, and Servlet Processing

When a web application runs on Apache Tomcat, an HTTP request may have to wait for data from the client, wait for the database, wait for an external service, or wait for the socket to become writable for the response. How the program waits for these operations directly affects thread consumption, the number of concurrent connections served, and resilience when clients respond slowly.

Blocking I/O and non-blocking I/O describe how a read or write operation interacts with the execution thread. Synchronous Servlets and asynchronous Servlets describe how the container manages the request-processing lifecycle. These are related yet distinct dimensions: Tomcat can use NIO at the Connector layer while Servlet code still reads the request or queries the database in a blocking manner.

## 1. What are blocking I/O and non-blocking I/O?

### Blocking I/O

With blocking I/O, a read or write call can block the current thread until the operation completes, data becomes available to read, buffer space is free to write, or an error/timeout occurs.

Java example:

```java
InputStream input = socket.getInputStream();
byte[] buffer = new byte[8192];

int count = input.read(buffer); // May block waiting for data
```

If the client sends data slowly, the thread calling `read()` may have to wait. When writing a response, `OutputStream.write()` can also block if the receiver reads slowly and the network buffer fills up.

The simple mental model is one request handled by one worker thread across the synchronous processing duration. This model is easy to program because control flow is linear: read data, process, write output. However, the thread remains tied up while waiting for I/O.

### Non-blocking I/O

With non-blocking I/O, read/write calls do not hold a thread waiting for data readiness. A read call returns immediately with whatever bytes are currently available, even zero bytes; a write call may write only part of the data. The program resumes when notified that the socket is readable or writable.

In Java NIO, a `SocketChannel` can be configured as non-blocking and registered with a `Selector`. One thread can monitor events across many channels instead of dedicating a separate thread to wait on each socket.

```java
SocketChannel channel = SocketChannel.open();
channel.configureBlocking(false);

Selector selector = Selector.open();
channel.register(selector, SelectionKey.OP_READ);

while (true) {
    selector.select(); // Wait for events on the registered channel set

    Iterator<SelectionKey> keys = selector.selectedKeys().iterator();
    while (keys.hasNext()) {
        SelectionKey key = keys.next();
        keys.remove();

        if (key.isReadable()) {
            // Read currently available data; may require multiple passes.
        }
    }
}
```

This snippet illustrates the `Selector` mechanism rather than complete production server code. A real application must also manage channel lifecycles, error handling, key cancellation, partial writes, and resource cleanup.

### Distinguishing blocking, non-blocking, and asynchronous I/O

Three concepts are often grouped closely together:

| I/O Style | Call behavior | How processing continues |
|---|---|---|
| Blocking | Thread may wait for the read/write operation | Same thread resumes after the call returns |
| Non-blocking | Returns immediately with available bytes or not-ready status | Check readiness via `Selector` or equivalent API |
| Asynchronous completion | Initiates operation and returns control; operation finishes later | Completion handler, callback, or `Future` is notified upon completion |

Non-blocking is typically tied to readiness: "the channel is ready to read/write." Asynchronous completion is typically tied to completion: "the read/write operation has finished." Both avoid holding a thread just to wait on a socket, though their API models and state management differ.

## 2. How does Tomcat use I/O at the Connector layer?

Tomcat splits receiving HTTP requests and invoking Servlets across components. Conceptually, the Connector manages network connections and parses the HTTP protocol; the Container routes requests to applications, Filters, and Servlets.

With an NIO Connector, Tomcat uses non-blocking mechanisms at the socket layer. The Acceptor accepts new connections; the Poller monitors events across sockets; when a request needs processing, Tomcat dispatches work to an executor or thread pool. Internal details vary across Tomcat versions and Connector types, but the goal is managing many network connections without dedicating a waiting thread per connection for its entire lifetime.

```mermaid
flowchart TB
    CLIENT["Client"]
    OS["OS kernel<br/>TCP socket"]
    ACCEPTOR["Tomcat Acceptor<br/>Accept connections"]
    POLLER["NIO Poller / Selector<br/>Monitor I/O events"]
    EXECUTOR["Executor / Request threads"]
    HTTP["Coyote<br/>Parse HTTP"]
    CONTAINER["Catalina Container<br/>Engine → Host → Context → Wrapper"]
    FILTER["Filter chain"]
    SERVLET["Servlet"]
    CLIENT --> OS
    OS --> ACCEPTOR
    ACCEPTOR --> POLLER
    POLLER --> EXECUTOR
    EXECUTOR --> HTTP
    HTTP --> CONTAINER
    CONTAINER --> FILTER
    FILTER --> SERVLET
    SERVLET --> FILTER
    FILTER --> CONTAINER
    CONTAINER --> HTTP
    HTTP --> EXECUTOR
    EXECUTOR --> POLLER
    POLLER --> OS
    OS --> CLIENT
```

Tomcat provides common Connector choices such as NIO and NIO2. NIO is based on selector/readiness mechanisms; NIO2 is based on Java NIO2 asynchronous channel APIs. Example HTTP/1.1 Connector declaration:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="200"
    maxConnections="10000"
    acceptCount="100"
    connectionTimeout="20000" />
```

This is an illustrative configuration. Values must be checked against your Tomcat version, OS limits, and actual load. When a Connector uses a separately declared Executor, inspect the Executor's thread settings to understand worker limits; do not assume all thread attributes on the Connector still apply the same way as with its internal pool.

Crucial point: an NIO Connector does not automatically turn application code into non-blocking code. Once Tomcat dispatches the request to a Servlet, blocking calls inside the application can still hold the worker thread. For instance, `request.getInputStream().read()` or a synchronous JDBC query can block even though the socket at the Connector layer is managed via NIO.

## 3. Synchronous Servlet processing and the cost of blocking

In synchronous Servlet processing, Tomcat invokes methods such as `doGet()` or `doPost()` on a request-processing thread. That thread retains responsibility for the request while the Servlet runs Filters, invokes business services, reads data, waits on the database, and generates the response.

Example of reading a request body synchronously:

```java
protected void doPost(
        HttpServletRequest request,
        HttpServletResponse response) throws IOException {

    ServletInputStream input = request.getInputStream();
    byte[] buffer = new byte[8192];

    int count;
    while ((count = input.read(buffer)) != -1) {
        // Process the chunk just read.
    }

    response.setStatus(HttpServletResponse.SC_OK);
}
```

`read()` may wait for more data from the client. If the client sends the body slowly or holds the connection open, the request thread can be held far longer than the CPU time actually required to process the data. Writing a response to a slow client can cause similar waiting.

A synchronous request can spend most of its time waiting:

- Waiting for the client to send the full request body.
- Waiting for the database to return results.
- Waiting on HTTP calls to external services.
- Waiting to write the response because the client reads slowly.
- Waiting on locks or shared resources inside the application.

Consequently, busy thread counts do not reflect only CPU work. A thread pool can be exhausted while CPU utilization stays low because workers are waiting on databases, sockets, or locks.

The synchronous model still suits many applications: the code is easy to read, traditional JDBC libraries and APIs are blocking by design, and coordination overhead is low under moderate load. What matters is setting thread limits, timeouts, and dependency wait bounds carefully.

## 4. Asynchronous Servlets with AsyncContext

Asynchronous Servlets allow the container to finish initial processing on the request thread while the request remains active. The application can continue work on another thread, or wait for an event and then complete the response. This API was standardized in Servlet 3.0.

To use it, both the Servlet and any involved Filters must declare async support. Example:

```java
@WebServlet(urlPatterns = "/report", asyncSupported = true)
public class ReportServlet extends HttpServlet {

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        AsyncContext async = request.startAsync();
        async.setTimeout(30_000);

        applicationExecutor.execute(() -> {
            try {
                Report report = reportService.load();

                HttpServletResponse asyncResponse =
                    (HttpServletResponse) async.getResponse();

                asyncResponse.setContentType("text/plain;charset=UTF-8");
                asyncResponse.getWriter().write(report.toText());
            } catch (Exception error) {
                // Log and set an error response if the response can still be modified.
            } finally {
                async.complete();
            }
        });
    }
}
```

`applicationExecutor` and `reportService` are application-configured components. The example illustrates the lifecycle, not a complete production-ready class: you must design error handling, task cancellation, client disconnects, response state checks, and a bounded executor.

Key steps:

1. The Servlet calls `request.startAsync()` to enter asynchronous mode.
2. The application retains `AsyncContext` and registers the necessary work or callback.
3. The Servlet method returns; the container can return the request thread to the pool while the request awaits completion.
4. Once the result is ready, the application writes the response and calls `complete()`, or uses `dispatch()` to pass processing to another path.
5. The container finalizes the response and ends the asynchronous lifecycle.

`AsyncContext` also supports `addListener()` to track events such as completion, timeout, error, or starting a new async cycle. Set appropriate timeouts and ensure every execution branch has a clear completion or dispatch path.

### Async Servlets do not automatically make work non-blocking

If a Servlet offloads a blocking JDBC query to a separate worker thread, the initial request thread is freed, yet the worker thread still waits on the database. Async Servlets can protect Tomcat's request threads, but overall application resources are still consumed.

For example, if 1,000 requests wait on the database simultaneously, offloading all 1,000 tasks to an unbounded executor can spawn too many threads and overload the database. Executors must have bounded workers and queues; under overload, the application needs a policy to reject, return controlled errors, or throttle incoming requests.

## 5. Non-blocking I/O in the Servlet API

Servlet 3.1 added non-blocking I/O APIs for request and response bodies via `ServletInputStream` and `ServletOutputStream`. This API allows applications to read or write data when the container notifies them that the stream is ready.

To use non-blocking I/O, the request must be in asynchronous mode. The application calls `startAsync()` before registering listeners. `setReadListener()` and `setWriteListener()` register callbacks invoked by the container when reading or writing is possible.

### Reading request bodies with ReadListener

A typical processing flow:

```java
AsyncContext async = request.startAsync();
ServletInputStream input = request.getInputStream();

input.setReadListener(new ReadListener() {
    @Override
    public void onDataAvailable() throws IOException {
        byte[] buffer = new byte[8192];

        while (input.isReady() && !input.isFinished()) {
            int count = input.read(buffer);
            if (count < 0) {
                break;
            }

            // Pass the chunk just read to a parser/consumer.
            // The consumer must enforce memory bounds and proper handling.
        }
    }

    @Override
    public void onAllDataRead() throws IOException {
        // Finish processing the request body.
        async.complete();
    }

    @Override
    public void onError(Throwable error) {
        // Record error, release resources, and complete async.
        async.complete();
    }
});
```

API meanings:

- `isReady()` indicates whether a read can proceed right now without waiting for data.
- `isFinished()` indicates the entire request body has been read.
- `onDataAvailable()` is invoked when data can be read.
- `onAllDataRead()` is invoked once all request body data has been read.
- `onError()` reports an error during non-blocking processing.

Inside the callback, read only while `isReady()` returns `true`; keep reading until the stream is no longer ready or is finished. Never spin in an active loop waiting for data, as that turns the callback into a busy-wait loop that wastes CPU.

### Writing responses with WriteListener

When writing responses non-blockingly, the application must check writability before every write. The socket may only accept part of the data at a time.

```java
AsyncContext async = request.startAsync();
ServletOutputStream output = response.getOutputStream();

output.setWriteListener(new WriteListener() {
    @Override
    public void onWritePossible() throws IOException {
        while (output.isReady() && hasRemaining()) {
            byte[] chunk = nextChunk();
            output.write(chunk);
        }

        if (!hasRemaining()) {
            async.complete();
        }
    }

    @Override
    public void onError(Throwable error) {
        // Log, free buffers, and complete async.
        async.complete();
    }
});
```

`hasRemaining()` and `nextChunk()` represent application data-management logic. When `isReady()` returns `false`, the callback exits and the container invokes `onWritePossible()` again once writing can continue. Never hold a thread in a loop waiting for socket buffer space.

For large responses, generate and send bounded-size chunks incrementally. There is no need to hold the entire response on the heap if data can be produced or streamed from a source chunk by chunk.

## 6. Distinguishing three commonly confused mechanisms

These concepts solve different problems:

| Mechanism | Scope | Goal | Examples |
|---|---|---|---|
| NIO/NIO2 Connector | Tomcat network layer | Manage many socket connections efficiently | Poller, Selector, asynchronous channels |
| Servlet Async (`AsyncContext`) | Request lifecycle | Avoid holding a request thread while waiting on work | Waiting on an external service before completing the response |
| Servlet non-blocking I/O | Reading/writing request and response bodies | Process streams via readiness events | `ReadListener`, `WriteListener` |

You can use `AsyncContext` while still calling blocking APIs on a worker thread. You can use an NIO Connector while Servlets still execute synchronously. Or you can combine `AsyncContext` with `ReadListener`/`WriteListener` to stream large payloads without holding a request thread merely to wait on sockets.

Never use the word "async" to conclude the entire path is non-blocking. Identify precisely what is waiting: socket, Servlet body, database, HTTP client, lock, or CPU.

## 7. Lifecycle, thread safety, and error handling

Asynchronous processing stretches the request lifecycle across multiple callbacks and potentially across different threads. Applications must manage state and resources carefully.

### Conditions to verify

- The Servlet and all Filters in the chain must support async. If any component does not, `startAsync()` may fail.
- Start async before the response is committed and before synchronous request processing ends.
- Register listeners strictly per the API contract; do not re-register the same listener on a stream.
- Configure timeouts and handle timeouts explicitly.
- Track `onComplete`, `onTimeout`, `onError`, and `onStartAsync` using `AsyncListener` when resource cleanup is needed.
- Never access request/response objects after async has completed.
- Close streams, free buffers, cancel running tasks, and release resources when the client disconnects.
- Protect state shared between callbacks and worker threads with thread-safe designs.

`AsyncContext.complete()` ends asynchronous processing. `dispatch()` hands processing back to the container's dispatch mechanism. Choose one terminal path according to request state and design to prevent two callback branches from concurrently writing the response or completing the same request.

### Timeouts across different layers

A single request may be subject to multiple independent timeouts:

| Timeout | What it controls |
|---|---|
| Connector / socket timeout | Wait duration at the connection or network-read layer per configuration |
| AsyncContext timeout | How long the Servlet async lifecycle is allowed to stay open |
| Database query timeout | How long a database query may wait |
| HTTP client timeout | Wait duration when calling an external service |
| Reverse proxy timeout | How long the proxy waits for an upstream response |

If you set only an `AsyncContext` timeout without cancelling the running database query or HTTP call, background work can continue consuming resources after the client has already timed out. Propagate cancellation signals wherever possible and set timeouts on every dependency.

## 8. Backpressure and memory management

Non-blocking I/O does not mean data is always processed faster than it arrives. A client may send data faster than a parser can handle; a server may generate response data faster than a client can read. If the application accumulates data in unbounded queues, heap usage grows and can eventually trigger `OutOfMemoryError`.

Backpressure is how a system regulates producer speed to match consumer capacity.

Example when writing responses:

1. The application fetches the next chunk from the data source.
2. If `output.isReady()` is `true`, write the data that can be written.
3. If the stream is no longer ready, exit the callback and wait for the container to invoke it again.
4. Once all data is written, complete async and release buffers.

For request bodies, read only when the stream is ready and feed data into a bounded parser. Never buffer an unbounded body into a `byte[]`, `ByteArrayOutputStream`, or in-memory queue.

Key principles:

- Bound request body sizes and response buffers.
- Use executors with bounded worker counts and bounded queues.
- Define a full-queue policy: controlled rejection, returning an appropriate error status, or throttling input.
- Do not retain references to large buffers longer than needed.
- Cap concurrent async requests and dependent tasks.
- Monitor incoming data rates, processing rates, and queue depths.

## 9. Measuring and diagnosing performance

When comparing blocking and non-blocking models, measure both the network layer and the application layer. Measuring only maximum connections or CPU is insufficient to determine which architecture fits.

Metrics worth tracking:

| Group | Metrics |
|---|---|
| Connector | Current connections, connection limit, accept errors, socket states |
| Thread pool | Busy/idle threads, queue size, rejected tasks |
| Servlet | Request count, p50/p95/p99 latency, error rate, processing duration |
| Async | Active async requests, timeouts, errors, completion time |
| I/O | Bytes read/written, slow clients, socket wait time, callback counts |
| JVM | Heap, GC pauses, allocation rate, thread count, CPU |
| Dependency | Database pool, query latency, HTTP client pool, and timeouts |
| OS | CPU, RSS, file descriptors, sockets, network throughput, and I/O |

Isolation techniques:

- If connection count is high while worker thread usage is low, check the Connector and how many requests are actually being processed.
- If many worker threads are busy while CPU is low, take thread dumps to find threads waiting on databases, sockets, or locks.
- If the executor queue grows steadily, check task arrival rates, processing durations, and dependency limits.
- If responses are slow for low-bandwidth clients, inspect socket write times and how the application applies backpressure.
- If heap grows with non-blocking enabled, check whether buffers, queues, or callbacks retain data after requests complete.

Run load tests across varied scenarios: fast/slow client request bodies, fast/slow client response reads, fast/slow dependencies, and increasing concurrency. Compare the exact same workload, CPU/RAM limits, datasets, and timeouts. Track throughput, latency, error rate, and resource utilization together.

## 10. Choosing the right model for a Tomcat application

Blocking I/O and synchronous Servlet processing offer readability, easy debugging, and broad compatibility with traditional Java libraries. They are a sensible choice when processing times are short, load fits within the thread pool, and dependencies have clear timeouts.

Servlet Async fits when requests must wait a long time on external events or tasks and you want to release Tomcat's request threads. It requires bounded executors, timeout management, and task cancellation.

Servlet non-blocking I/O fits cases involving large streaming reads/writes, clients at varying speeds, or many connections held open while awaiting data. This model requires callback/state-machine code and careful handling of partial reads/writes and backpressure.

| Scenario | Typically suitable approach |
|---|---|
| Standard CRUD APIs with short processing times | Synchronous Servlet with blocking APIs and sensible timeouts |
| Requests waiting long on external tasks | `AsyncContext` paired with a bounded executor |
| Large upload/download streams | Servlet non-blocking I/O or API-appropriate streaming |
| Many slow clients holding connections | NIO Connector, timeouts, and connection limits; consider non-blocking Servlet I/O |
| CPU-heavy workloads | Bounded worker pool and load shedding; non-blocking sockets do not reduce CPU cost |
| Database is the bottleneck | Optimize queries, connection pool, and timeouts before adding threads |

Before changing configuration or rewriting Servlets to be asynchronous, identify the actual bottleneck via metrics and thread dumps. The NIO Connector lets Tomcat manage network connections efficiently; `AsyncContext` manages the request lifecycle; `ReadListener` and `WriteListener` handle body streams by readiness. Choosing the right mechanism at the right layer keeps thread, memory, and connection usage stable as load grows.
