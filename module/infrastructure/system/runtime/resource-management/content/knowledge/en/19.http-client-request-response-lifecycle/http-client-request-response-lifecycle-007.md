# Cancelling HTTP Requests and Tracking Active Resources

An HTTP request does not end merely because the caller stops waiting for the result. The request may be waiting for a connection, sending a body, already at the server, having received response headers while the body is still unread, or completed on the client while the server is still processing downstream work. Each stage can hold different resources: sockets, connection-pool slots, HTTP/2 streams, buffers, response bodies, files, executor tasks, and object graphs on the heap.

Cancelling a request due to a timeout or user cancellation is a best-effort request to stop work. It does not automatically roll back effects that already occurred on the server, nor does it prove all resources have been released. The application must track the exchange lifecycle, close response bodies, handle races between cancellation and response arrival, and return concurrency budgets only when the operation genuinely no longer uses the protected resources.

Within **RUNTIME_RESOURCE_MANAGEMENT**, this lesson focuses on cancelling HTTP requests and managing active resources: request futures, response bodies, connection reuse, executors, timeouts/deadlines, cancellation, retries, shutdown, and metrics in the JVM/container.

## Learning Objectives

After this lesson, learners will be able to:

- Describe the stages of the HTTP request-response lifecycle.
- Distinguish request timeout, connect timeout, caller wait timeout, and cancellation.
- Use `sendAsync()` and `CompletableFuture` to manage asynchronous requests.
- Understand that `cancel(true)` is an attempt to cancel the exchange and does not guarantee the server stopped processing.
- Close response bodies and manage `BodyHandler`s according to proper ownership.
- Detect cases where a future has completed while the response body remains open.
- Handle races between cancellation, response arrival, and body consumption.
- Manage active requests, executors, and connection pools.
- Design retries with deadlines, idempotency, and cleanup in the proper order.
- Stop accepting new requests and close resources during shutdown.
- Monitor in-flight exchanges, open bodies, timeouts, cancellations, and FDs.

## 1. Which Resources Does an HTTP Exchange Hold?

A request passes through multiple stages. Depending on HTTP version, TLS, connection reuse, and `BodyHandler`, some stages may run over an existing connection or on a multiplexed logical stream.

~~~mermaid
flowchart TD
    A["Admit request"] --> B["Acquire/reuse connection"]
    B --> C["Send headers and request body"]
    C --> D["Receive response headers"]
    D --> E["Consume response body"]
    E --> F["Close/complete body"]
    F --> G["Release exchange state"]
    G --> H["Connection reusable or closed"]
~~~

Resources that may exist at each stage:

| Stage | Typically Involved Resources |
|---|---|
| Admission and queue | Request object, deadline, callback, semaphore permit |
| DNS/connect/TLS | Socket, file descriptor, connect task, TLS buffers |
| Sending request | Connection or HTTP/2 stream, request body publisher, upload buffer |
| Waiting for response headers | In-flight exchange, connection/stream, timeout task |
| Reading response body | `InputStream` or `Publisher` subscription, byte buffers, file output |
| Callback/parse | Executor task, decoded object graph, application buffers |
| Cleanup | Response body close, stream reset/connection release, registry removal |

No single counter in `HttpClient` reflects all of these resources. The application must track exchanges and bodies at the appropriate boundaries.

### 1.1. A Completed Future Does Not Always Mean the Body Has Been Consumed

With `BodyHandlers.ofString()` or `ofByteArray()`, the body is accumulated before the response is returned to the caller; this can consume substantial heap.

With `BodyHandlers.ofInputStream()`, the response can return as soon as headers and the `InputStream` are ready, while the body is still being read. The `sendAsync()` future may complete while the stream stays open and the connection/stream remains in use.

With `BodyHandlers.ofPublisher()`, the caller receives a publisher to subscribe to and consume data with backpressure. The response object being ready does not mean the subscriber has received the entire body.

Therefore, track at least two distinct lifecycles:

- **Exchange lifecycle:** the request is sent and the response/error/cancellation outcome is determined.
- **Body lifecycle:** the response body is consumed, cancelled, or closed and associated resources are released.

## 2. Timeouts and Cancellation Are Distinct Concepts

### 2.1. Connect Timeout

`HttpClient.Builder.connectTimeout()` limits connection setup time when a new connection must be created. It is not the total request timeout and does not apply in the same way to a connection reused from the pool.

~~~java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .build();
~~~

### 2.2. Request Timeout

`HttpRequest.Builder.timeout()` sets a time limit for the request under the `HttpClient` contract:

~~~java
HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(8))
        .GET()
        .build();
~~~

If the response does not arrive within the allowed time, the request may fail with `HttpTimeoutException`. This is an HTTP-client-layer timeout; it does not prove the server stopped work or rolled back.

With streaming handlers like `ofInputStream()`, the response can be handed to the caller when the body stream first becomes ready. The time the caller takes to read and process the stream therefore needs its own deadline; do not assume request timeout always limits total body consumption time.

### 2.3. Caller Wait Timeout

`Future.get(timeout, unit)` only bounds how long the caller waits for the result:

~~~java
HttpResponse<String> response =
        future.get(500, TimeUnit.MILLISECONDS);
~~~

If `get()` throws `TimeoutException`, the future may still be running. To request exchange cancellation, the caller must invoke cancellation explicitly, such as `future.cancel(true)`, and still manage the response body if a response arrived in a race.

`CompletableFuture.orTimeout()` and `completeOnTimeout()` change the completion state observed by the caller. Do not use them as proof that the socket, request exchange, or server-side work has stopped. If the actual request needs to be cancelled, call cancellation on the future bound to the exchange and handle the body lifecycle.

### 2.4. Overall Deadline

A request often goes through many steps: admission, queue wait, connect, upload, response wait, and body processing. Setting overly long independent timeouts at each step can push total duration beyond the SLO.

Use a monotonic deadline and pass the remaining time down to each step:

~~~java
long deadline = System.nanoTime()
        + TimeUnit.MILLISECONDS.toNanos(1200);

long remainingNanos = deadline - System.nanoTime();
if (remainingNanos <= 0) {
    throw new TimeoutException("Request deadline exceeded");
}

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofNanos(remainingNanos))
        .GET()
        .build();
~~~

This is a simple single-request example. In a real pipeline, recompute remaining time before every queue wait, retry, or downstream call. Never use `currentTimeMillis()` to measure durations because the wall clock can jump.

## 3. Cancelling Requests with Asynchronous HttpClient

`sendAsync()` returns a `CompletableFuture<HttpResponse<T>>`. The caller can retain the future to track the exchange and request cancellation when needed.

~~~java
CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString());

future.whenComplete((response, failure) -> {
    if (failure != null) {
        recordRequestFailure(failure);
        return;
    }
    processResponse(response);
});
~~~

### 3.1. cancel(true) Is Best-Effort

~~~java
boolean cancellationAccepted = future.cancel(true);
~~~

The return value indicates whether the future transitioned to the cancelled state; it is not confirmation that the server stopped processing. Depending on timing and protocol, `HttpClient` may abort the exchange, close an HTTP/1.1 connection that cannot be safely reused, or reset an HTTP/2 stream. Exact behavior depends on the implementation and exchange state.

Cases to distinguish:

- Request not yet sent: the client may drop pending work.
- Request currently sending body: the upload may stop mid-stream.
- Server already received the request: the server may keep processing despite client cancellation.
- Response headers already arrived: the body may already exist and require closing.
- Body currently being consumed: close the stream or cancel the subscription to stop receiving data.
- Exchange already completed: `cancel` may return `false` because the future already finished.

### 3.2. Server-Side Cancellation Is Not Guaranteed

An HTTP client has no general way to prove the server aborted business work. The server may have written to a database, published a message, or called dependencies before detecting client disconnect.

For operations with side effects:

- Design idempotency keys or request IDs to guard against duplicate processing.
- Provide business status/cancel APIs if server-side work must be stopped.
- Record operation state independently of HTTP connection state.
- Do not blindly retry merely because the client received a timeout or cancellation.

Cancelling an HTTP exchange and cancelling a business job are two separate contracts.

## 4. Managing Response Bodies by BodyHandler

The `BodyHandler` decides how the response body is received and represented. Choose a handler matching the body size and consumer lifecycle.

| BodyHandler | How Data Is Held | Management Considerations |
|---|---|---|
| `ofString()` | Accumulates all into a `String` | Heap grows with body size and decoding |
| `ofByteArray()` | Accumulates all into a `byte[]` | Can create copies/large heap spikes |
| `ofInputStream()` | Returns an `InputStream` for the caller to read | Caller must close the stream |
| `ofFile(path)` | Writes body to a file | Track completed files and delete failed files |
| `ofPublisher()` | Emits groups of `ByteBuffer`s | Subscriber must demand, consume, or cancel |
| `discarding()` | Ignores the body | Appropriate when payload is unneeded |

### 4.1. ofString() and ofByteArray()

~~~java
HttpResponse<byte[]> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofByteArray());

byte[] body = response.body();
process(body);
~~~

Simple for small, clearly bounded bodies. Do not use for large or untrusted payloads without size limits, because the entire body sits on the heap before processing.

If large JSON/XML must be parsed, consider a streaming parser or `ofInputStream()` for sequential processing.

### 4.2. ofInputStream() Must Be Closed

~~~java
HttpResponse<InputStream> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    parseStreaming(body);
}
~~~

Close the `InputStream` when done reading, when parsing fails, or when the caller no longer needs the body. Reading to EOF does not replace closing. With HTTP/2, closing the body stream can cancel the remainder of that stream while keeping the multiplexed connection alive for other requests; with HTTP/1.1, the client may need to close the connection if the body was not fully consumed and cannot be safely reused.

Do not hold body streams in fields or long-lived caches without clear ownership and cleanup.

### 4.3. ofFile() and Incomplete Output Files

~~~java
Path bodyFile = Files.createTempFile(tempDirectory, "http-body-", ".tmp");
HttpResponse<Path> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofFile(bodyFile));
~~~

The `BodyHandler` writes data to a file instead of materializing everything on the heap. The application still must define file ownership, handle body subscriber errors, and delete partial files if the response fails or the task is cancelled.

If the file serves as a final result, write to a temp path and verify/close completely before publishing via an appropriate move. Never let consumers read the file while the body is still being written.

### 4.4. ofPublisher() and Backpressure

With `BodyHandlers.ofPublisher()`, the caller gets a publisher of `ByteBuffer` groups. The subscriber must regulate demand via `Subscription.request(n)` and cancel the subscription when no longer wanting more data.

When the subscriber cancels:

- Stop requesting more body chunks.
- Release or drop already-received unused buffers.
- Do not retain `ByteBuffer`s in an unbounded queue.
- Track completion/errors to close out the exchange state.

If the subscriber processes slowly, request more only when capacity exists. Publisher-level backpressure does not automatically bound object graphs that the application has already copied out.

### 4.5. discarding()

If only status/headers are needed and payload is not, use `BodyHandlers.discarding()` to avoid retaining the body on the heap. However, the body still must be received or dropped per protocol before the exchange finishes and the connection can be appropriately reused.

## 5. Future Completes While Body Stays Open

This is a common leak source with `ofInputStream()`.

~~~java
CompletableFuture<HttpResponse<InputStream>> future =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofInputStream());

future.thenAccept(response -> {
    // Wrong if no owner closes response.body().
    parseLater(response.body());
});
~~~

The future can complete as soon as the `InputStream` is created. If the callback puts the stream in a queue without a consumer or cleanup, the response body can hold the connection/stream and buffers for a long time.

A clearer lifecycle:

~~~java
future.thenAccept(response -> {
    try (InputStream body = response.body()) {
        parseStreaming(body);
    } catch (IOException e) {
        recordBodyFailure(e);
    }
});
~~~

If handing the body off to another worker, transfer ownership to that worker and remove tracking only after the worker closes the stream. Do not remove the request from the active registry immediately upon future completion if the body remains active.

### 5.1. Separating Exchange and Body Counters

Metrics should distinguish:

- `http_exchanges_in_flight`: requests without a terminal exchange result yet.
- `http_response_bodies_open`: body streams/publishers/files actively being consumed or awaiting cleanup.
- `http_body_bytes_in_flight`: amount of buffers/bytes currently held by the application, if measurable.
- `http_callbacks_pending`: callbacks/workers processing responses.

A completed future can decrement the exchange counter while the body counter must remain until close/cancel.

## 6. Tracking Active Requests

A registry enables targeted shutdown and cancellation. Each request context should hold:

- Request ID/correlation ID.
- Exchange future.
- Deadline.
- Cancellation requested flag.
- Response body handle or subscription once available.
- Start timestamp and terminal state.

~~~java
final class ActiveExchange {
    final String id;
    final CompletableFuture<?> future;
    final long deadlineNanos;
    final AtomicBoolean cancelRequested = new AtomicBoolean();

    ActiveExchange(
            String id,
            CompletableFuture<?> future,
            long deadlineNanos) {
        this.id = id;
        this.future = future;
        this.deadlineNanos = deadlineNanos;
    }

    void cancel() {
        cancelRequested.set(true);
        future.cancel(true);
    }
}
~~~

This is a minimal skeleton for an exchange that does not represent response body ownership. With `InputStream` or `Publisher`, the context must also store the body handle/subscription and close/cancel it on cancellation or shutdown.

### 6.1. Removing from the Registry at the Right Time

For fully materialized bodies like `byte[]` or `String`, exchange tracking can be removed once the future completes and callbacks finish per contract.

For `InputStream`, `Publisher`, or async file-backed bodies, keep body tracking until:

- `InputStream` is closed.
- `Publisher` completes/errors or subscription cancels and buffers are released.
- File output completes or is cancelled/deleted.

Do not keep the request context past its terminal state if no task still uses it; the registry must not become a new heap leak source.

## 7. Race Between Cancellation and Response Arrival

Cancellation can happen concurrently with response completion:

1. Thread A times out and requests cancellation.
2. Thread B receives response headers and creates the `InputStream`.
3. Thread A checks the body registry before Thread B adds the stream.
4. Thread B adds the stream after A's cleanup already ran.

Without synchronization, the stream can remain unclosed and the body counter will not decrement.

### 7.1. Using a Request Context with Synchronized State

One approach manages the cancellation flag and body handle inside the same context:

~~~java
final class BodyLease {
    private final AtomicBoolean cancelled = new AtomicBoolean();
    private final AtomicReference<InputStream> body =
            new AtomicReference<>();

    void install(InputStream stream) {
        if (cancelled.get()) {
            closeQuietly(stream);
            return;
        }

        body.set(stream);
        if (cancelled.get() && body.compareAndSet(stream, null)) {
            closeQuietly(stream);
        }
    }

    InputStream currentBody() {
        return body.get();
    }

    void cancel() {
        cancelled.set(true);
        InputStream stream = body.getAndSet(null);
        closeQuietly(stream);
    }

    void bodyConsumed(InputStream stream) {
        // Caller invokes after closing stream with try-with-resources.
        body.compareAndSet(stream, null);
    }

    private static void closeQuietly(InputStream stream) {
        if (stream == null) {
            return;
        }
        try {
            stream.close();
        } catch (IOException ignored) {
            // Production code should record metric/log for cleanup failure.
        }
    }
}
~~~

This example illustrates the race-coordination idea; production code should use an idempotent close wrapper and record close failures. The consumer only reads the stream while the lease still owns it, closes the stream with `try-with-resources`, and calls `bodyConsumed()` to clear the reference. `cancel()` closes whichever stream is held.

### 7.2. Never Let Two Owners Manage the Body Simultaneously

If the body was handed off to a worker, the request context must know ownership moved. The caller must not close the body while the worker is still reading, unless performing coordinated cancellation. Use a lease or state machine so closing occurs only when the operation finishes or cancellation is accepted per policy.

## 8. Cancellation During Request Body Upload

Request bodies can also hold resources:

- `InputStream` or file sources.
- `FileChannel` and file descriptors.
- `ByteBuffer`/direct buffers.
- Producer tasks generating data.
- Compression/serialization state.

With `BodyPublishers.ofFile(path)`, the client reads data from the file via the publisher. The application must still decide who owns the file and when it can be deleted. Do not delete the source file while the publisher is still reading it.

With `BodyPublishers.ofInputStream(supplier)`, the supplier provides a stream for the request body. When writing a custom publisher or stateful supplier, define who closes the stream on completion, error, or subscription cancellation. Never create a single `InputStream` and reuse it across multiple subscribes/retries if the stream cannot be re-read.

### 8.1. Custom Request Body Publishers

A publisher must obey the Flow contract:

- Emit data according to demand.
- Do not emit more after cancellation.
- Close the source on complete/error/cancel per ownership contract.
- Do not hold an unbounded `ByteBuffer` queue.
- Do not call the subscriber arbitrarily from uncontrolled blocking threads.

If an upload is cancelled mid-transfer, the source file/socket must be closed or returned to the proper owner. Cancelling the future does not replace cleanup in application-implemented publishers.

## 9. Connection Pools and HTTP Protocols

`HttpClient` manages connection reuse internally. Applications typically do not grab individual pooled connections to close them directly; instead, they manage exchange and response body lifecycles properly so the client can reuse or discard connections as needed.

### 9.1. HTTP/1.1

HTTP/1.1 typically binds one active exchange to one connection at a time. If the response body is not fully consumed, the client may be unable to reuse that connection safely and may have to close it.

Reading/closing the body properly lets the connection return to the pool when protocol and exchange state permit.

### 9.2. HTTP/2

HTTP/2 multiplexes multiple logical streams over a single connection. Cancelling an exchange can reset the corresponding stream without closing the entire connection; other streams can continue.

Still, the cancelled request's stream body and buffers require cleanup. An open HTTP/2 connection does not mean all streams have been released.

### 9.3. Do Not Create an HttpClient per Request

`HttpClient` can reuse connections, TLS sessions, and internal resources. Repeatedly creating new clients cuts reuse opportunities and increases socket, handshake, executor, and native resource churn.

Typically, create a small number of clients per configuration/proxy/security boundary and reuse them throughout the service lifecycle.

## 10. Executor and Callback Lifecycle

`HttpClient` can use its default executor or an application-supplied executor. If supplying an executor, the application must manage its lifecycle.

~~~java
ExecutorService httpExecutor =
        new ThreadPoolExecutor(
                16,
                16,
                0L,
                TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(256),
                new ThreadPoolExecutor.AbortPolicy());

HttpClient client = HttpClient.newBuilder()
        .executor(httpExecutor)
        .build();
~~~

Do not create an executor per request. A dedicated executor can isolate callbacks/processing, but it must have a bounded queue and concurrency limit.

### 10.1. Do Not Block the Completion Thread

Avoid running large parses, blocking database calls, or waiting on another `Future` directly inside the completion callback:

~~~java
future.thenApplyAsync(
        response -> parseLargePayload(response.body()),
        boundedProcessingExecutor);
~~~

With `InputStream`, a callback handing the stream to a worker must transfer ownership and close the stream in the worker. Never let the callback return and forget the body.

### 10.2. Executor Saturation

If the executor queue is unbounded, response callbacks can accumulate many bodies and request contexts. Use bounded queues, rejection policies, and admission control. When a task is rejected, clean up the response body immediately if the callback already received ownership.

### 10.3. JDK 21+ and HttpClient Lifecycle

Starting in JDK 21, `HttpClient` implements `AutoCloseable` and provides lifecycle methods like `close()`, `shutdown()`, and `shutdownNow()`. You can call `close()` when the service stops to initiate client shutdown per the JDK contract.

On older JDKs, `HttpClient` lacks a corresponding public `close()` API. Do not assume an internal pool can be closed via a non-existent method; manage application-owned requests/bodies/executors and keep the client alive for the service scope.

If supplying a custom executor, the application remains responsible for shutting down the executor in the right order. Never shut down the executor before exchanges/callbacks relying on it have drained or cancelled.

## 11. Retries and Idempotency After Timeout/Cancel

A timeout or cancellation does not prove the server did not execute the request. Retries can produce duplicate side effects.

Before retrying:

- Check the HTTP method and business semantics.
- Use an idempotency key for create/update operations that might be resent.
- Verify whether the server supports deduplication or operation status checks.
- Close the old response body before sending the retry.
- Return the old concurrency permit once the exchange/body truly finishes.
- Recompute the overall deadline and limit the retry count.
- Use exponential backoff with jitter; do not retry immediately in a tight loop.

`GET`/`HEAD` are generally designed to be safer to retry, though server implementations can still have unexpected side effects. `POST` does not automatically become idempotent merely because the client sends the same payload twice.

### 11.1. Do Not Hold Permits Across Backoff

If a semaphore protects in-flight requests to a partner API, release the permit after the response body is closed or the exchange is confirmed finished. Do not hold the permit during backoff between attempts.

Each retry acquires a fresh permit and obeys deadlines, rate limits, and concurrency limits.

### 11.2. Caller Times Out While Request Keeps Running

If the caller merely stops waiting via `get(timeout)` without cancelling the future, the exchange can continue. Releasing the permit immediately upon caller timeout lets the application admit more requests than actual capacity.

Permits must tie to exchange/body ownership, not to how long the caller waits for the result.

## 12. Service Shutdown and Cleaning Up Active Requests

Shutdown should stop admission first, then drain or cancel active exchanges, close response bodies, and stop executors.

A typical sequence:

1. Mark the service as no longer accepting new requests.
2. Reject or bounded-queue new requests.
3. Wait for active exchanges to finish within a grace period.
4. Request cancellation of remaining exchanges once the deadline expires.
5. Close open `InputStream` response bodies and cancel open `Publisher` subscriptions.
6. Stop request body publishers and worker tasks per ownership contracts.
7. Remove from the active registry only after cleanup actually completes.
8. Shut down application-owned executors.
9. On JDK 21+, close `HttpClient` via its lifecycle API; on older JDKs, do not invoke non-existent close APIs.
10. Await termination with a timeout and record remaining resources.

Never close `HttpClient` or its executor after every request. They belong to the service lifecycle.

## 13. Observability: Measuring Both Exchanges and Resources

Track metrics across multiple layers to distinguish slow requests, unclosed bodies, saturated executors, and socket/connection leaks.

| Metric | Meaning |
|---|---|
| Active exchanges | Number of running HTTP exchanges |
| Pending requests | Requests waiting for admission/executor |
| Request duration | Time from submission to terminal exchange result |
| Connect duration | Time to establish a new connection |
| Time to response headers | Time until response headers arrive |
| Body consumption duration | Time reading body to EOF/close |
| Open response bodies | `InputStream`/`Publisher` bodies still active |
| Active uploads | Request body publishers currently sending |
| Cancellation requested/completed | Cancellation request counts and future states |
| Timeout count by phase | Timeouts at admission/connect/request/body |
| Retry count | Retries by dependency/method |
| Executor active/queue/rejected | Load and saturation of the executor |
| Open file descriptors | Process FD usage |
| Heap/direct memory | Memory retained by payloads and buffers |
| Body cleanup failures | Failures closing streams/deleting files/cancelling subscriptions |

### 13.1. Signs of Body Leaks

- Future completed yet `open_response_bodies` does not drop.
- Active exchanges are low yet socket/connection usage remains high.
- Response body duration rises and many consumers lack terminal events.
- Threads or workers sit reading bodies without deadlines.
- Heap/direct memory grows with the number of open response bodies.

### 13.2. Signs of Ineffective Cancellation

- Cancellation requested counts rise yet active exchanges do not drop.
- Workers keep parsing/uploading after caller timeouts.
- Request body publishers do not receive cancellations or fail to close sources.
- Server keeps executing operations after client disconnects.

Check both client state and server operation status. A cancelled client future is only partial evidence.

### 13.3. Do Not Assume Public HttpClient Pool Metrics

The `HttpClient` API does not provide a portable metric suite to read exact internal pool connection counts. Use application-level exchange/body metrics, OS file descriptors, JVM/JFR, and proxy/server metrics to infer state. Do not rely on reflection or internal implementation details as an operational contract.

## 14. Example: Async Request with Timeout and Body Closure

The following example uses a request timeout and `sendAsync()` with an `InputStream` body. The response body is closed in `try-with-resources` on the processing executor; errors/cancellations are recorded separately.

~~~java
HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();

CompletableFuture<HttpResponse<InputStream>> exchange =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofInputStream());

CompletableFuture<Void> processing = exchange.thenAcceptAsync(response -> {
    try (InputStream body = response.body()) {
        processStreaming(response.statusCode(), body);
    } catch (IOException e) {
        recordBodyFailure(e);
    }
}, boundedProcessingExecutor);

processing.whenComplete((ignored, failure) -> {
    if (failure != null) {
        recordProcessingFailure(failure);
    }
});
~~~

In production, store both the exchange future and processing future in the request context. If the caller cancels after the exchange future already returned a response, cancelling the exchange does not automatically close the `InputStream` being read by the worker; the cancellation path must signal the worker/close the body via an explicit ownership protocol.

### 14.1. Caller Wait Timeout

~~~java
try {
    processing.get(6, TimeUnit.SECONDS);
} catch (TimeoutException timeout) {
    exchange.cancel(true);
    requestContext.requestCancellation();
    throw timeout;
}
~~~

`get(timeout)` only bounds the caller's wait time. `exchange.cancel(true)` requests exchange cancellation; `requestContext.requestCancellation()` is where the application coordinates open bodies, workers, and the registry. If `processing` already owns the body, the context must close the body or safely signal the worker to stop.

Do not treat this snippet as a full implementation of cancellation races; it shows the coordination points. Production contexts must handle responses arriving concurrently with cancellation, ensure bodies close exactly once, and clear active tracking only after cleanup.

## 15. Common Mistakes

- **Timing out only `Future.get()`:** caller stops waiting while the exchange keeps running.
- **Treating `cancel(true)` as server rollback:** the server may already have executed side effects.
- **Using `orTimeout()` as an HTTP abort:** future timeout alone does not prove resources stopped.
- **Failing to close `ofInputStream()` bodies:** connections/streams and buffers can remain held.
- **Removing from active registry when the future completes:** response body may still be open.
- **Using `ofByteArray()` for unbounded payloads:** heap can spike abruptly.
- **Skipping `Publisher` subscription cancellation:** body buffers and upstream work can continue.
- **Cancelling exchange while forgetting upload source:** file/`InputStream` publishers can still hold resources.
- **Retrying before closing the old response:** connections/bodies and permits remain held across retries.
- **Retrying `POST` after timeout without idempotency:** side effects can duplicate.
- **Holding semaphore permits during backoff:** shrinks concurrency budget when no exchange is running.
- **Creating `HttpClient`/executor per request:** increases connection, thread, and native resource churn.
- **Shutting down executors too early:** callbacks/body cleanup lose workers to finish.
- **Assuming older JDKs have `HttpClient.close()`:** lifecycle APIs differ across JDK versions.
- **Ignoring cancellation races:** bodies arriving after cleanup are abandoned.
- **Tracking only future counts:** misses open bodies, files, or active workers.

## 16. Process for Designing Cancellation and Resource Tracking

**1. Define deadlines.** Use an overall deadline and partition budgets across admission, connect, request, body, and processing.

**2. Choose BodyHandler.** Pick `String`/`byte[]` for small bounded bodies; `InputStream`/`Publisher`/file for large or streaming payloads.

**3. Define owners.** Document owners for the exchange future, response body, request body source, files, and executor tasks.

**4. Create request context.** Hold request ID, deadline, future, cancellation flag, and body handle/subscription.

**5. Treat cancellation as best-effort.** Cancel the future while simultaneously stopping bodies/uploads/workers per contract; do not infer the server stopped.

**6. Handle races.** Synchronize response arrival with cancellation; if a body arrives after cancellation, close it immediately.

**7. Close bodies.** Use `try-with-resources` or subscription cancellation; do not clear body tracking before cleanup.

**8. Control retries.** Close the old body, return permits after exchange ends, verify idempotency, and recompute deadlines.

**9. Shut down with deadlines.** Stop admission, drain/cancel, close bodies, stop executors, and close clients per JDK lifecycle.

**10. Observe.** Cross-check exchanges, bodies, uploads, executors, heap/direct memory, and OS file descriptors.

## 17. Operational Checklist

- [ ] Overall request deadline and stage-appropriate timeouts exist.
- [ ] Connect timeout, request timeout, and caller wait timeout are distinguished.
- [ ] Cancellation is treated as best-effort, not server rollback.
- [ ] Every response body has an owner and terminal cleanup.
- [ ] `InputStream` bodies are closed on success, error, and cancellation.
- [ ] `Publisher` subscriptions have explicit demand and cancellation.
- [ ] File bodies are deleted if writing fails or the task is cancelled.
- [ ] Active registries track bodies beyond the exchange future when needed.
- [ ] Cancellation races between response arrival and cleanup are handled.
- [ ] Request body sources are closed per ownership contract.
- [ ] Connection reuse and HTTP/1.1 vs. HTTP/2 cancellation are properly understood.
- [ ] Retries have idempotency, backoff, and an overall deadline.
- [ ] Permits are not held across backoff or after resources have finished.
- [ ] `HttpClient` is reused per service lifecycle.
- [ ] Dedicated executors have bounded queues and proper shutdown order.
- [ ] JDK version is accounted for when closing `HttpClient`.
- [ ] Active exchanges, open bodies, timeouts, cancellations, retries, FDs, and memory are monitored.
- [ ] Shutdown includes a grace period and a final deadline.

Cancelling an HTTP request is a request to stop the exchange, not proof that all work and resources have terminated. Tracking exchanges and response bodies separately, closing streams/subscriptions/files under clear ownership, handling cancellation races, and carrying deadlines across retries prevent connections, buffers, workers, and request contexts from lingering too long. Clients, executors, and connection pools must be managed per service lifecycle, while server-side side effects require separate idempotency or cancellation contracts.
