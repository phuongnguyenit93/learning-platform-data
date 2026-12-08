# Non-Blocking Servlet I/O and Read/Write Callbacks

A web application can process requests asynchronously yet still block when reading or writing data. For instance, a Servlet may call a slow service using `AsyncContext` and then use `ServletInputStream.read()` or `ServletOutputStream.write()` in a blocking manner; the executing thread may still have to wait for the client to send or receive data.

Servlet 3.1 introduced **non-blocking I/O** for requests and responses via **ReadListener** and **WriteListener**. The container invokes callbacks when a read or write operation can proceed without blocking the thread. The application checks `isReady()`, reads/writes the amount of data it can handle, and returns control to the container when waiting for further I/O.

Non-blocking I/O is useful for large uploads/downloads, streaming, proxies, and clients with unstable transfer speeds. However, it requires careful management of state, buffers, and backpressure. Switching to callbacks does not automatically make business logic faster; if a callback runs a slow database query or buffers data unboundedly in memory, the system can still bottleneck.

## 1. Distinguishing Asynchronous Processing from Non-Blocking I/O

These two capabilities address different parts of the request lifecycle:

| Mechanism | Available Since | Goal | Representative APIs |
|---|---|---|---|
| Asynchronous request processing | Servlet 3.0 | Allows a Servlet to yield the request-processing thread while waiting for other work to finish | `AsyncContext`, `startAsync()`, `dispatch()`, `complete()` |
| Non-blocking Servlet I/O | Servlet 3.1 | Read request body and write response body when I/O is ready, without blocking a thread on the socket | `ReadListener`, `WriteListener`, `isReady()`, `isFinished()` |

`AsyncContext` is not synonymous with non-blocking I/O. `AsyncContext` allows a request to continue existing after the initial service method returns. But if a thread inside an async task calls blocking read/write APIs, that thread is still held while waiting.

Conversely, non-blocking I/O uses callbacks to process data when the stream is ready. In practice, applications often combine both mechanisms: start an async request, register a `ReadListener` or `WriteListener`, and complete the request once reading/processing/writing has finished.

~~~mermaid
flowchart TD
    A[HTTP request enters Servlet] --> B{Need asynchronous work?}
    B -->|No| C[Blocking Servlet flow]
    B -->|Yes| D[startAsync]
    D --> E{Need non-blocking body I/O?}
    E -->|No| F[AsyncContext.start or dispatch]
    E -->|Yes| G[Register ReadListener / WriteListener]
    G --> H[Container invokes callback when ready]
    H --> I[Read or write while isReady]
    I --> J{More data?}
    J -->|Yes| H
    J -->|No| K[complete or dispatch]
~~~

Tomcat may use NIO at the Connector layer to monitor many sockets, yet that does not automatically convert all application `ServletInputStream`/`ServletOutputStream` calls to non-blocking. The application must use the proper Servlet 3.1 APIs.

## 2. Requirements to Use Non-Blocking I/O

Non-blocking Servlet I/O only works in contexts permitted by the Servlet specification, typically after the request has switched into asynchronous mode or inside an HTTP upgrade connection. For normal web applications, ensure:

1. The Servlet supports async.
2. All Filters in the request processing chain also allow async.
3. The request has called `startAsync()` before registering the listener.
4. The listener is registered on the appropriate stream and not registered repeatedly.
5. The application reads/writes only when the stream reports ready.
6. The request has not been completed or dispatched by another flow that invalidates the current operation.

Example declaring async support in `web.xml`:

~~~xml
<filter>
    <filter-name>traceFilter</filter-name>
    <filter-class>com.example.TraceFilter</filter-class>
    <async-supported>true</async-supported>
</filter>
<filter-mapping>
    <filter-name>traceFilter</filter-name>
    <url-pattern>/*</url-pattern>
    <dispatcher>REQUEST</dispatcher>
</filter-mapping>

<servlet>
    <servlet-name>streamServlet</servlet-name>
    <servlet-class>com.example.StreamServlet</servlet-class>
    <async-supported>true</async-supported>
</servlet>
<servlet-mapping>
    <servlet-name>streamServlet</servlet-name>
    <url-pattern>/stream/*</url-pattern>
</servlet-mapping>
~~~

If using annotations:

~~~java
@WebServlet(urlPatterns = "/stream/*", asyncSupported = true)
public class StreamServlet extends HttpServlet {
    // ...
}

@WebFilter(urlPatterns = "/*", asyncSupported = true)
public class TraceFilter implements Filter {
    // ...
}
~~~

If any Filter in the chain does not support async, `request.isAsyncSupported()` may return `false` and calling `startAsync()` will fail with `IllegalStateException`. Inspect every Filter mapping, including Filters dynamically registered by frameworks or libraries.

## 3. ServletInputStream and ReadListener

### 3.1. Three Methods to Master

`ServletInputStream` provides:

- `isReady()`: indicates whether reading can proceed right now without blocking the thread.
- `isFinished()`: indicates whether the entire request body has finished being read.
- `setReadListener(ReadListener)`: registers a callback for the container to notify when data can be read.

`ReadListener` has three callbacks:

| Callback | Timing and Purpose |
|---|---|
| `onDataAvailable()` | Data is ready to be read without blocking |
| `onAllDataRead()` | The entire request body has been read |
| `onError(Throwable)` | An error occurred while reading or processing non-blocking input |

Inside `onDataAvailable()`, the application reads while `isReady()` is true and the stream is not yet `isFinished()`. Once `isReady()` turns false, the callback must yield control; the container will invoke it again when further data arrives.

Do not call `read()` in a blocking loop waiting for new data. Do not use `Thread.sleep()` to poll. Both approaches defeat the purpose of non-blocking I/O.

### 3.2. Example Reading Body via Callbacks

The following example illustrates a Servlet receiving a request body in small chunks. `consumeChunk` represents a streaming parser or bounded processor; it must not run blocking queries or retain the entire body on the heap.

~~~java
import jakarta.servlet.AsyncContext;
import jakarta.servlet.ReadListener;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletInputStream;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

@WebServlet(urlPatterns = "/stream/in", asyncSupported = true)
public class NonBlockingUploadServlet extends HttpServlet {

    @Override
    protected void doPost(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException, ServletException {

        if (!request.isAsyncSupported()) {
            response.sendError(HttpServletResponse.SC_INTERNAL_SERVER_ERROR,
                    "Async processing is not supported");
            return;
        }

        AsyncContext async = request.startAsync();
        async.setTimeout(30_000);

        ServletInputStream input = request.getInputStream();
        input.setReadListener(new ReadListener() {
            private final byte[] buffer = new byte[8192];
            private long totalBytes;
            private static final long MAX_BYTES = 10L * 1024 * 1024;

            @Override
            public void onDataAvailable() throws IOException {
                while (input.isReady() && !input.isFinished()) {
                    int count = input.read(buffer);
                    if (count < 0) {
                        break;
                    }
                    if (count == 0) {
                        break;
                    }

                    totalBytes += count;
                    if (totalBytes > MAX_BYTES) {
                        response.sendError(
                                HttpServletResponse.SC_REQUEST_ENTITY_TOO_LARGE,
                                "Request body too large");
                        async.complete();
                        return;
                    }

                    consumeChunk(buffer, count);
                }
            }

            @Override
            public void onAllDataRead() throws IOException {
                response.setStatus(HttpServletResponse.SC_NO_CONTENT);
                async.complete();
            }

            @Override
            public void onError(Throwable error) {
                getServletContext().log("Non-blocking request read failed", error);
                async.complete();
            }
        });
    }

    private void consumeChunk(byte[] buffer, int length) {
        // Pass data to a bounded streaming parser/consumer.
        // Do not retain references to buffer after the callback resumes reading.
    }
}
~~~

This is an illustrative skeleton; add error handling and state management appropriate for real applications. If `consumeChunk` needs to keep data, copy the required bytes into an application-owned buffer; the reused buffer in the callback will be overwritten on the next read. If chunk processing can block, design a bounded queue and producer-consumer coordination rather than pushing data into an unbounded queue.

When exceeding the body limit, e.g. returning 413 and completing, remaining unread body bytes may still be subject to the container's connection policy, including `maxSwallowSize`. Applications should coordinate limits at the reverse proxy to reject oversized requests earlier.

### 3.3. Safe Reading Rules

- Only call `read()` when `isReady()` returns true.
- Read using a finite-sized buffer.
- Exit the callback immediately when the stream is no longer ready.
- Process data in streaming fashion and bound total bytes.
- Do not retain a reused buffer after the callback continues reading.
- Complete the request on `onAllDataRead()` or once error handling is decided.
- Close parser resources, temporary files, or target streams on completion, error, or timeout.

`onAllDataRead()` is the signal from the container that the entire body has been read. Do not rely on a single `onDataAvailable()` callback to conclude the body is complete.

## 4. ServletOutputStream and WriteListener

### 4.1. isReady() and onWritePossible()

`ServletOutputStream` provides:

- `isReady()`: indicates whether writing can currently proceed without blocking the thread.
- `setWriteListener(WriteListener)`: registers a callback for the container to notify when further writing is possible.

`WriteListener` has two callbacks:

| Callback | Purpose |
|---|---|
| `onWritePossible()` | The output stream is ready to accept more data |
| `onError(Throwable)` | An error occurred during non-blocking output writing |

In `onWritePossible()`, write data while `output.isReady()` remains true. If the stream turns not-ready, stop writing and return control. The container will invoke the callback again when writing can resume.

Writing when `isReady()` is false may throw `IllegalStateException`. Do not use an infinite loop or sleep to wait for the socket to become writable.

### 4.2. Example Writing Response via Callbacks

~~~java
import jakarta.servlet.AsyncContext;
import jakarta.servlet.WriteListener;
import jakarta.servlet.ServletOutputStream;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.nio.charset.StandardCharsets;

@WebServlet(urlPatterns = "/stream/out", asyncSupported = true)
public class NonBlockingDownloadServlet extends HttpServlet {

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        byte[] payload = createPayload();
        response.setContentType("application/octet-stream");
        response.setContentLengthLong(payload.length);

        AsyncContext async = request.startAsync();
        async.setTimeout(30_000);

        ServletOutputStream output = response.getOutputStream();
        output.setWriteListener(new WriteListener() {
            private int offset;
            private boolean completed;

            @Override
            public void onWritePossible() throws IOException {
                while (output.isReady() && offset < payload.length) {
                    int count = Math.min(8192, payload.length - offset);
                    output.write(payload, offset, count);
                    offset += count;
                }

                if (offset == payload.length && !completed) {
                    completed = true;
                    async.complete();
                }
            }

            @Override
            public void onError(Throwable error) {
                getServletContext().log("Non-blocking response write failed", error);
                if (!completed) {
                    completed = true;
                    async.complete();
                }
            }
        });
    }

    private byte[] createPayload() {
        return "stream response".getBytes(StandardCharsets.UTF_8);
    }
}
~~~

The example uses a small in-memory payload to illustrate offsets and callbacks. For large files or incrementally generated data, do not create a byte array holding the entire content. Read chunk-by-chunk from the data source using a bounded buffer/queue; the write callback pulls the next chunk when output is ready.

In production applications, manage errors, timeouts, committed responses, and releasing data sources. The `completed` flag in the example illustrates avoiding double `complete()` calls on the normal path; if multiple threads interact with the state, synchronize or use atomic state.

### 4.3. Safe Writing Rules

- Write only when `isReady()` is true.
- Write a finite amount of data per callback.
- Stop immediately when output is no longer ready.
- Track offset so bytes are neither resent nor skipped.
- Call `async.complete()` only after the last data has been written or when the request ends on error.
- Do not write to the response after completion.
- Set headers and status before the response commits; do not attempt to modify headers after body bytes have been sent.

## 5. Backpressure and Buffer Management

Non-blocking I/O decouples producer speed from socket speed. A producer can generate data faster than the client reads it. If the application keeps generating chunks and pushing them into an unbounded queue, heap usage grows until GC thrashing or `OutOfMemoryError`.

~~~mermaid
flowchart LR
    P[Data producer] --> Q[Bounded queue]
    Q --> W[WriteListener]
    W --> S[Socket output]
    S --> C[Slow client]
    W -. output not ready .-> B[Pause or throttle producer]
    B -. capacity available .-> P
~~~

Backpressure is how the producer is throttled according to downstream consumption capacity:

1. Bound queue capacity by chunk count or byte count.
2. When the queue is full, pause the producer or slow data generation.
3. When `WriteListener` drains data and the queue has space, wake the producer.
4. Cancel the producer if the client disconnects, the request times out, or an error occurs.
5. Release buffers and data sources after completion.

A queue bounded only by element count may not bound memory if element sizes vary. For uploads/downloads, bound total retained bytes as well.

### 5.1. Buffer Pooling

Buffer pooling can reduce repeated allocations when streaming many chunks, but ownership must be managed clearly. Never reuse a buffer while the consumer is still reading data from it. Never pass a mutable buffer across multiple callbacks or threads without synchronization rules.

If using `ByteBuffer`, distinguish `position`, `limit`, and `capacity`. After the producer writes data, flip or prepare the proper view before the consumer reads. When reusing a buffer, `clear()`/`compact()` at the right time.

### 5.2. Slow Clients

A client may open a connection yet read the response very slowly. When that happens, the output stream often becomes not-ready; `WriteListener` will only be called again when further writing is possible. The application should not keep generating unlimited data while waiting on the client.

Set timeouts, bound streaming duration, cap concurrent streams, and apply per-user quotas. For file download services, consider object storage or a CDN to relieve pressure on Tomcat workers and heap.

## 6. Combining ReadListener and WriteListener in One Request

A gateway or streaming application may read from the request and write to the response. Two independent states must be managed:

- Whether input is ready to read.
- Whether output is ready to write.

Do not read the body rapidly into a huge queue before starting to write the response. If downstream is slow, the queue grows unboundedly. A safe design uses a small buffer and continues reading only when capacity exists to hold data; when output is ready, the write callback consumes data and signals the reader to proceed.

~~~mermaid
flowchart TD
    I[ReadListener: input ready] --> R[Read bounded chunk]
    R --> Q[Bounded byte queue]
    Q --> O[WriteListener: output ready]
    O --> W[Write available bytes]
    W --> C{Queue has capacity?}
    C -->|Yes| I
    C -->|No| P[Pause input consumption]
    W --> E{Input finished and queue empty?}
    E -->|Yes| F[Complete AsyncContext]
~~~

This is a conceptual coordination diagram. The Servlet API does not provide a universal operation to pause sockets across all implementations; applications must obey stream readiness rules and design bounded buffers. For complex proxies or streaming, reactive frameworks or dedicated gateways can provide safer backpressure abstractions.

## 7. AsyncContext and Request Lifecycle

### 7.1. startAsync()

`request.startAsync()` switches the request to asynchronous mode and returns `AsyncContext`. When the Servlet service method returns, the container does not immediately terminate the request; request and response stay alive until the application calls `complete()` or `dispatch()` per the async flow.

`startAsync()` is only valid if async is supported across the entire filter chain. You can check `request.isAsyncSupported()` before starting.

### 7.2. complete() and dispatch()

- `complete()` tells the container asynchronous processing is finished; the response is finalized and request resources are released per container lifecycle.
- `dispatch()` forwards request processing to a servlet path or context to continue inside the container. It is not equivalent to writing data directly to the socket.
- `start(Runnable)` asks the container to run an async task. The `Runnable` can still block if it calls blocking APIs.

Do not call `complete()` right after registering read/write listeners; doing so terminates the request before callbacks process data. Nor should you call `complete()` multiple times from independent callback branches without state management.

### 7.3. Timeouts and AsyncListener

`AsyncContext` has a timeout. If the application does not finish before the timeout, the container fires a timeout event to `AsyncListener`. The application can register a listener to clean up and decide whether to `complete()` or `dispatch()` based on response state.

Example:

~~~java
async.addListener(new AsyncListener() {
    @Override
    public void onComplete(AsyncEvent event) {
        releaseResources();
    }

    @Override
    public void onTimeout(AsyncEvent event) {
        cancelProducer();
        // If response has not committed, application may set an appropriate error.
        // Then complete or dispatch per application policy.
    }

    @Override
    public void onError(AsyncEvent event) {
        cancelProducer();
        releaseResources();
    }

    @Override
    public void onStartAsync(AsyncEvent event) {
        // Re-register listener if the request begins a new async cycle.
    }
});
~~~

This is an illustrative skeleton; implement `releaseResources()` idempotently because error, timeout, and complete may all enter cleanup paths. If using `dispatch()` to start a new async cycle, listeners must be re-registered per `AsyncListener` rules.

Do not set timeout to 0 or infinite merely to avoid timeout errors. Streaming requests need appropriate time limits and minimum throughput expectations; otherwise clients can hold connections and resources open very long.

## 8. Threading and Callbacks

The container invokes non-blocking callbacks when I/O conditions allow. Do not assume callbacks always run on the same thread, or that locks can be held for long durations. Design an explicit state machine and keep work inside callbacks minimal.

Principles:

- Do not run blocking database queries in `onDataAvailable()` or `onWritePossible()`.
- Do not call blocking HTTP clients in callbacks.
- Do not wait on `Future` with `get()` or `join()` inside I/O callbacks.
- Do not sleep or poll `isReady()`.
- Do not hold synchronized locks long when callbacks need to make progress.
- If offloading work to an Executor, manage the Executor's lifecycle and pass data through bounded, thread-safe structures.
- Have only one flow coordinating response writes at a time.

`AsyncContext.start(Runnable)` can be used to run async work on a container-managed thread, but it does not make blocking APIs non-blocking. If the task uses blocking JDBC, the executing thread is still held while waiting for the database.

## 9. Error Handling and Client Disconnects

During streaming, clients can close tabs, cancel uploads, or lose connectivity. When that happens, read/write operations can throw `IOException` or invoke `onError()`.

The application should:

1. Stop the associated producer or consumer.
2. Cancel downstream queries, streams, or tasks where possible.
3. Close files, cursors, connections, and application-owned buffers.
4. Avoid trying to write more response bytes if the socket has failed or the response has completed.
5. Log with request ID and cause, avoiding logging full bodies or tokens.
6. Ensure cleanup is safe to invoke multiple times without double-freeing the same resource.

If an error occurs after the response has committed, the application cannot change the status code or headers to send a new error response. It can only close the connection and record logs/metrics.

## 10. Example Model Selection by Use Case

| Use Case | Usually Suitable Model | Reason |
|---|---|---|
| Small JSON, fast processing | Standard blocking Servlet | Simple, avoids unnecessary callback overhead |
| Calling slow external services | `AsyncContext` or async framework | Can yield the request thread while waiting |
| Large uploads from slow clients | `ReadListener` and streaming parser | Read when data is ready, avoid holding threads on sockets |
| Large downloads for slow clients | `WriteListener` and bounded buffer | Write by readiness and throttle producer |
| Bidirectional streaming proxy | `ReadListener` + `WriteListener` + backpressure | Needs rate coordination on both sides |
| CPU-bound tasks | Bounded executor or worker pool | Isolate CPU processing from I/O callbacks |
| Blocking JDBC queries | Bounded JDBC pool and workers | Non-blocking Servlet I/O does not make JDBC async |

Do not use non-blocking APIs for every endpoint just because they are newer. For short requests and small bodies, regular Servlet code is easier to read and maintain. Non-blocking I/O shines when network wait times or streaming data volume dominate.

## 11. Observability and Testing

When deploying non-blocking I/O to production, monitor:

- Open async request count and their lifetimes.
- Read/write callback counts, I/O errors, and timeouts.
- Uploaded/downloaded byte counts and transfer rates.
- Queue sizes and total buffered bytes.
- Slow client count, reset connections, and output readiness wait times.
- Heap, GC, direct buffers, and temporary files.
- Busy threads, Executor queues, and blocking work.

Test these scenarios:

1. Empty bodies, small bodies, and bodies right at the limit.
2. Clients sending slowly chunk by chunk.
3. Clients disconnecting mid-upload.
4. Clients reading responses very slowly.
5. Body exceeding limits and full queues.
6. Timeouts occurring while waiting for data.
7. Parser errors or downstream errors.
8. Many concurrent streaming requests.

Testing only with fast clients on localhost cannot represent behavior over mobile networks or proxies with small buffers. Simulate latency and low bandwidth in test environments.

## 12. Common Pitfalls

| Symptom | Possible Cause | What to Check |
|---|---|---|
| `IllegalStateException` calling `setReadListener`/`setWriteListener` | Request not async, async unsupported, or listener registered at wrong time | Check `asyncSupported` across entire chain and `startAsync` order |
| `IllegalStateException` on read/write | Operating when stream not ready or already complete | Check `isReady` and async state |
| Callbacks not invoked as expected | Listener not registered properly, request ended, or stream has no data yet | Check callback logs, timeouts, and lifecycle |
| Upload hangs | Callback performs blocking read or fails to exit when `isReady=false` | Inspect `onDataAvailable` loop |
| Download consumes heap | Producer generates faster than client reads and queue is unbounded | Measure queued bytes, add backpressure |
| Response missing or duplicated bytes | Offset/buffer state updated improperly | Check offsets and buffer ownership |
| `complete()` called twice | Timeout, error, and success callbacks racing | Use atomic/idempotent completion state |
| Thread pool still exhausts despite `AsyncContext` | Async task still runs blocking JDBC/HTTP or callback runs too long | Thread dumps and profiling |
| Resources remain after undeploy | Producer, executor, or listener not cleaned up | Check `AsyncListener` and `contextDestroyed` |

## 13. Namespace and Version Compatibility

Non-blocking I/O has been part of Servlet since 3.1. Different Tomcat branches support different Servlet/Jakarta Servlet versions; check the compatibility matrix for your exact Tomcat branch and Java runtime.

Java namespaces changed across platform generations:

| Platform | API Package |
|---|---|
| Servlet 3.1 and 4.0 | `javax.servlet.*` |
| Jakarta Servlet 5.0 and later | `jakarta.servlet.*` |

Examples in this article use `jakarta.servlet.*`, fitting runtimes supporting Jakarta Servlet. If your application runs on Tomcat 9 or an older Servlet platform, switch imports and dependencies to `javax.servlet.*` accordingly; do not mix both namespaces in the same application.

Verify Tomcat, Java, and Servlet API versions for your application before copying sample code. Non-blocking APIs share the same concepts, but dependencies, annotations, and packages must match the runtime.

## 14. Key Points to Remember

Non-blocking Servlet I/O enables applications to process request and response bodies via readiness callbacks:

- **ReadListener:** read inside `onDataAvailable()` while `ServletInputStream.isReady()` is true; finish input in `onAllDataRead()` and handle errors in `onError()`.
- **WriteListener:** write inside `onWritePossible()` while `ServletOutputStream.isReady()` is true; stop immediately when output is no longer ready.
- **AsyncContext:** keep the request alive after the service method returns; call `complete()` when work finishes or `dispatch()` to return to container processing.
- **Backpressure:** bound buffers and throttle the producer to the socket's consumption rate.

Do not block inside callbacks, do not poll readiness, do not build unbounded queues, and do not let resources outlive the request lifecycle. Choose non-blocking I/O for streaming workloads or slow clients, while regular short requests can continue using simple blocking Servlets. Proper configuration, clear state management, and slow-client testing are what turn non-blocking I/O into real operational benefits.
