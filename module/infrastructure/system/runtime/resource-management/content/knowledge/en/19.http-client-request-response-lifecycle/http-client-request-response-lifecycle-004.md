# Closing or Consuming Response Bodies According to Library Contracts

An HTTP response is more than just a status code and headers. The body can hold sockets, HTTP/1.1 connections, HTTP/2 streams, buffers, file handles, or memory regions managed by the client library. If an application reads headers and ignores the body without properly closing, consuming, or cancelling it, connections may not be reused, streams may retain resources longer than expected, and the pool may run short of connections for subsequent requests.

The cleanup mechanism depends on the library's contract and body handler type. One API may read the entire body into a byte array before returning the response; another returns an `InputStream` for the application to read and close; a reactive API requires subscribing, consuming, or cancelling the publisher. Within **RUNTIME_RESOURCE_MANAGEMENT**, understanding these contracts accurately is essential to manage sockets, connection pools, heap, direct buffers, and the request-response lifecycle.

## 1. A Response Consists of Metadata and a Body with Its Own Lifetime

An HTTP response typically contains:

- Status code: HTTP-level outcome such as 200, 404, or 503.
- Headers: metadata such as `Content-Type`, `Content-Length`, `Cache-Control`, and `Connection`.
- Body: content such as JSON, HTML, a file, a stream, or a binary payload.
- Transport resources: the socket, connection, or HTTP/2 stream used by the client to receive data.

Receiving the status and headers does not mean the body has been fully consumed. With streaming APIs, a client may return the response as soon as headers are ready while the body is still being transmitted.

An unhandled body can prevent the library from knowing when a connection can be reused. Some clients will drain the body, some will close/discard the connection, and some require the application to close the stream or cancel the subscription itself. Never assume a single universal behavior across all libraries.

## 2. Three Common Body Handling Approaches

| Approach | Example | Application Responsibility |
|---|---|---|
| Full buffering | `String` or byte array | Control size and memory; usually no open stream remains for the application to close separately |
| Streaming | `InputStream`, response body stream | Read to completion or close stream per contract |
| Reactive/publisher | `Publisher`, `Flux`, or chunk callbacks | Subscribe and consume, or cancel per protocol; release buffers if required by the API |

Some APIs also provide a discard mode to consume and drop data without retaining it all on the heap. This is a good choice when the application does not need the body yet still wants the client to finish the response cleanly according to protocol rules.

## 3. Reading the Body to Completion vs. Closing the Body

If the application needs the content, reading the body to EOF typically signals to the client that the response has been fully consumed. If the content is not needed, close the stream or use the appropriate discard/cancel API to release resources.

Do not read only part of the body and drop the reference:

~~~java
InputStream body = response.body();
byte[] prefix = body.readNBytes(128);
// Dropping the body without closing or continuing to consume.
~~~

If data remains in the body, the connection may not yet be eligible for reuse. With HTTP/1.1, an incompletely read response body can force the client to discard the connection instead of returning it to the pool. With HTTP/2, the client can cancel the stream while keeping the multiplexed connection open for other streams. Specifics depend on the library.

If the application only needs part of the body, choose an explicit policy: read within a limit and then close/cancel; or read and discard the remainder if size and deadline permit. Do not endlessly drain an untrusted response merely to try to keep a connection reusable.

## 4. Distinguishing Response Close from Client Close

Libraries follow different lifecycle models:

- The response or response body may be a closeable resource.
- A returned `InputStream` may be a resource that must be closed separately.
- The client is typically a reusable object shared across many requests with a longer lifecycle than any response.
- The connection pool may be owned by the client.
- A body handler may consume the body before the response is returned.

Do not close the client after every request if the library designs the client for reuse. Conversely, do not keep a response body open after finishing processing just because the client stays alive.

Separate lifecycles by layer: the application manages the client per service lifecycle, each request manages the response/body within the request scope, and the library manages the connection pool under the client's contract.

## 5. JDK HttpClient: The BodyHandler Determines the Body Representation

Java 11 provides `java.net.http.HttpClient` and `HttpResponse.BodyHandlers`. The `BodyHandler` selected when sending the request determines how the body is received and represented.

Common handlers:

| BodyHandler | Body Type | Lifecycle Characteristics |
|---|---|---|
| `ofString()` | `String` | Reads and buffers the entire body before the response completes |
| `ofByteArray()` | `byte[]` | Reads the entire body into the heap |
| `ofFile(path)` | `Path` | Writes the body to a file; output file has its own lifecycle |
| `ofInputStream()` | `InputStream` | Returns a stream for the application to read and close |
| `ofLines()` | `Stream<String>` | Stream must be closed after processing |
| `discarding()` | `Void` | Consumes and discards the body |
| `ofPublisher()` | `Flow.Publisher<List<ByteBuffer>>` | Application manages subscription and consumption/cancellation |

Choose a handler based on body size, processing needs, and how long resources must be held. Fully buffered handlers are simple but can consume large amounts of heap; streaming avoids holding the entire body but shifts stream management responsibility to the application.

## 6. BodyHandlers.ofString() and ofByteArray()

When using `ofString()` or `ofByteArray()`, `HttpClient` receives and buffers the entire body before completing the response:

~~~java
HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());

int status = response.statusCode();
String body = response.body();

handle(status, body);
~~~

Byte array example:

~~~java
HttpResponse<byte[]> response =
        client.send(request, HttpResponse.BodyHandlers.ofByteArray());

byte[] body = response.body();
process(body);
~~~

With these two handlers, the application receives an already-materialized `String` or byte array; there is no open `InputStream` body for the caller to close separately. `HttpResponse` is not `Closeable` in this API.

However, "already consumed" does not mean "zero resource cost". The body remains on the heap until no longer referenced. With large payloads or many concurrent responses, heap usage can spike sharply. Avoid `ofString()`/`ofByteArray()` for files or responses without clear size bounds.

## 7. BodyHandlers.ofInputStream(): The Caller Is Responsible for Closing the Stream

`ofInputStream()` returns an `InputStream` so the application can read the body on demand. The response may become ready once headers are received while the body continues streaming. The stream must be closed when finished or when deciding to discard the body.

~~~java
HttpResponse<InputStream> response =
        client.send(
                request,
                HttpResponse.BodyHandlers.ofInputStream()
        );

int status = response.statusCode();

try (InputStream body = response.body()) {
    if (status >= 200 && status < 300) {
        processResponse(body);
    } else {
        readErrorBodyWithinLimit(body);
    }
}
~~~

`try-with-resources` guarantees the stream is closed whether processing succeeds or throws an exception. If the body is not needed, you must still close the stream or choose `discarding()` from the start.

Do not store an `InputStream` in a field or long-lived queue after the request scope has ended. If handing the stream off to an asynchronous task, transfer ownership and ensure that task closes the stream on every completion path.

## 8. Reading Bodies with Size Limits

Do not call `readAllBytes()` on untrusted responses without a size limit. `Content-Length` may be absent, inaccurate, or fail to reflect the size after application-level decompression.

A helper to bound the number of bytes read:

~~~java
static byte[] readLimited(InputStream input, int maxBytes)
        throws IOException {

    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes must be non-negative");
    }

    ByteArrayOutputStream output =
            new ByteArrayOutputStream(Math.min(maxBytes, 8192));
    byte[] buffer = new byte[8192];
    int total = 0;

    while (true) {
        int count = input.read(buffer);
        if (count < 0) {
            return output.toByteArray();
        }

        if (count > maxBytes - total) {
            throw new IOException("Response body exceeds configured limit");
        }

        output.write(buffer, 0, count);
        total += count;
    }
}
~~~

If the limit is exceeded, the exception exits the processing flow; `try-with-resources` in the caller closes the stream. The client may have to discard an HTTP/1.1 connection if the remaining body was not drained. This is an intentional trade-off: protecting the memory budget matters more than keeping a single connection reusable.

If the business logic needs to save large responses, stream directly to a file or bounded sink instead of buffering everything on the heap. When writing files, clean up temporary files if the body fails mid-transfer.

## 9. Don't Need the Body? Choose BodyHandlers.discarding()

If the application only cares about the status or headers, use `discarding()`:

~~~java
HttpResponse<Void> response =
        client.send(
                request,
                HttpResponse.BodyHandlers.discarding()
        );

int status = response.statusCode();
inspectHeaders(response.headers());
~~~

This handler consumes and discards the body instead of keeping it on the heap. It is appropriate for endpoints returning unneeded payloads, health-check responses, or cases where the application only needs metadata.

Do not download the body and throw it away just to check status. However, if the body is meaningful for error diagnostics, read a bounded amount and log safely, avoiding storing sensitive contents.

## 10. BodyHandlers.ofFile() and Output File Lifecycle

`ofFile(path)` writes the response body to a target file:

~~~java
Path target = destination.resolve("download.bin");

HttpResponse<Path> response =
        client.send(
                request,
                HttpResponse.BodyHandlers.ofFile(target)
        );

if (response.statusCode() >= 200 && response.statusCode() < 300) {
    useDownloadedFile(response.body());
} else {
    Files.deleteIfExists(target);
}
~~~

The example omits status handling and file-overwrite policies. The body is written to a file instead of being held completely in a byte array. However, the destination file becomes a separate resource that requires management.

If the download fails, times out, or returns an unacceptable status, a partial file may remain. For data requiring safe commit, write to a temporary file, verify the result, and atomically move it to the destination name when appropriate. Set quotas and cleanup for temporary files; do not assume the handler will delete every partial file according to your application's business policy.

## 11. BodyHandlers.ofLines(): Closing Stream<String>

`ofLines()` returns a `Stream<String>` reading the body line by line. This stream is `AutoCloseable` and must be closed:

~~~java
HttpResponse<Stream<String>> response =
        client.send(
                request,
                HttpResponse.BodyHandlers.ofLines()
        );

try (Stream<String> lines = response.body()) {
    lines.limit(10_000).forEach(this::processLine);
}
~~~

Do not just invoke a terminal operation and abandon the stream. Closing the stream is part of body cleanup. If it stops early due to `limit` or an exception, `try-with-resources` still closes the stream.

If processing each line can block for a long time, account for the connection hold duration. It may be necessary to transfer data to a bounded queue or intermediate file, ensuring that when handing off asynchronously the body stream is still read/closed under proper ownership.

## 12. BodyHandlers.ofPublisher(): Consuming or Cancelling the Subscription

`ofPublisher()` returns a `Flow.Publisher` of `ByteBuffer` chunks. This is a streaming/reactive model; the publisher emits data only when there is a subscriber and appropriate demand.

The application must:

- Subscribe properly.
- Request data according to backpressure.
- Consume emitted buffers or copy data that needs to be retained.
- Cancel the subscription when the body is no longer needed.
- Respect `ByteBuffer` lifetimes and avoid holding data too long if the publisher expects fast processing.

If a subscriber receives the body and neither requests more data nor cancels, the stream can stall and response resources remain held. Do not subscribe multiple times if the publisher/body contract disallows it.

With custom publishers, handle `onError` and `onComplete`, as well as cancellation on every early-exit path. Do not assume simply dropping the reference to the `Publisher` equates to cancelling the subscription.

## 13. sendAsync() Does Not Make the Body Disappear Automatically

`sendAsync()` returns a `CompletableFuture`, yet the body lifecycle still depends on the `BodyHandler`. With `ofString()`, the future usually completes after the body has been buffered. With `ofInputStream()`, the future can complete as soon as the `InputStream` body is ready, while reading the body continues afterward.

Asynchronous streaming example:

~~~java
CompletableFuture<HttpResponse<InputStream>> future =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofInputStream()
        );

return future.thenCompose(response -> {
    InputStream body = response.body();
    try {
        return CompletableFuture.supplyAsync(() -> {
            try (body) {
                return processResponse(body);
            } catch (IOException failure) {
                throw new CompletionException(failure);
            }
        }, ioExecutor);
    } catch (RejectedExecutionException rejected) {
        try {
            body.close();
        } catch (IOException closeFailure) {
            rejected.addSuppressed(closeFailure);
        }
        return CompletableFuture.failedFuture(rejected);
    }
});
~~~

The example illustrates transferring ownership from the callback to the body-reading task; the task must close the stream. If the executor rejects the task when `supplyAsync` is called, the `catch` block closes the stream and returns a failed stage. The example uses `CompletableFuture.failedFuture()`, available since JDK 9; imports are omitted. If the request future is cancelled before the response is handed to the callback, understand the `HttpClient` cancellation contract and ensure bodies/resources are not abandoned at the caller layer.

Do not use `thenAccept` to enqueue a detached task and treat the initial stage as complete. Use `thenCompose` when the resulting stage must encompass reading the body.

## 14. Cancellation and Timeouts Must End the Body Lifecycle

Cancelling a future does not always prove the underlying transport or body stream has stopped immediately. Cancellation may request the client to abort the request, but how far it stops and when resources release depend on the library and request phase.

When a body stream has already been returned, the application must still close the stream when stopping reads. With a reactive publisher, cancel the subscription. With an already-completed buffered response, no open stream remains, though the byte array/`String` stays alive via references.

Timeouts also operate across multiple layers:

- Connect timeout: time to establish a connection.
- Request/response timeout: overall deadline or timeout defined by the client.
- Read timeout: time waiting for data in a single read, if supported by the API.
- Body processing timeout: time the application spends processing the content.

Set an overall deadline and propagate cancellation to the actual operation. Do not merely time out a future wrapper and leave the body-reading task running indefinitely in the background.

## 15. Error Status Codes Can Still Carry a Response Body

An HTTP 4xx or 5xx status does not imply the response has no body. Servers may send error JSON, HTML proxy pages, or diagnostic payloads.

When using `ofInputStream()`, you must still close the body when the status is unsuccessful:

~~~java
HttpResponse<InputStream> response =
        client.send(request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    if (response.statusCode() >= 200 && response.statusCode() < 300) {
        return decodeSuccess(body);
    }

    byte[] error = readLimited(body, 16 * 1024);
    throw toHttpException(response.statusCode(), error);
}
~~~

The example reads at most 16 KiB of the error body. If the body is larger, the helper throws an error and the stream is closed. Do not log the entire error body if it might contain tokens, personal data, or sensitive information.

If using `discarding()`, error bodies are also consumed, though the application has no content to construct detailed exceptions. Choose according to observability needs and security constraints.

## 16. HttpURLConnection: Closing the Input Stream or Error Stream

The legacy `HttpURLConnection` API retrieves bodies differently. For error responses, `getInputStream()` can throw an `IOException`; error content is typically retrieved from `getErrorStream()`.

~~~java
HttpURLConnection connection =
        (HttpURLConnection) url.openConnection();

try {
    connection.setConnectTimeout(2_000);
    connection.setReadTimeout(5_000);

    int status = connection.getResponseCode();
    InputStream stream = status >= 400
            ? connection.getErrorStream()
            : connection.getInputStream();

    if (stream != null) {
        try (InputStream body = stream) {
            if (status >= 200 && status < 300) {
                processResponse(body);
            } else {
                readErrorBodyWithinLimit(body);
            }
        }
    }
} finally {
    connection.disconnect();
}
~~~

The example omits imports and helpers. Always handle the returned stream, including the error stream. `disconnect()` does not replace closing the body stream. It signals to the implementation that the connection is no longer intended for normal reuse; persistent connection management details depend on the implementation.

With this API, set connect timeout and read timeout separately. Do not pass a timeout of 0 if its API meaning is infinite.

## 17. Apache HttpClient: Closing the Response or Using a Response Handler

With Apache HttpClient classic, the response is typically a `CloseableHttpResponse`. Use `try-with-resources` to close the response:

~~~java
try (CloseableHttpResponse response = client.execute(request)) {
    HttpEntity entity = response.getEntity();

    if (entity != null) {
        try (InputStream body = entity.getContent()) {
            processResponse(body);
        }
    }
}
~~~

API and class names can differ between Apache HttpClient 4.x and 5.x; verify the exact version in use. When using `execute` with a `ResponseHandler`, the library may manage entity consumption and connection release after the handler completes according to that version's contract.

Do not extract the `InputStream` from the entity and store it for use after the response has closed. If asynchronous processing is needed, transfer ownership and keep the response/entity alive until the consumer finishes.

## 18. OkHttp: Response Is Closeable and the Body Is One-Shot

In OkHttp, `Response` and `ResponseBody` have explicit lifecycles. `Response` must be closed, typically via `try-with-resources`:

~~~java
try (Response response = client.newCall(request).execute()) {
    if (!response.isSuccessful()) {
        throw new IOException("Unexpected status " + response.code());
    }

    ResponseBody body = response.body();
    if (body == null) {
        return;
    }

    String text = body.string();
    process(text);
}
~~~

`Response.close()` closes the body. Operations like `string()` and `bytes()` consume the body and may buffer the entire content; use them only when size is appropriate. With `byteStream()` or streaming sources, read and close `Response`/`ResponseBody` when done.

`ResponseBody` is one-shot: do not re-read the body as a fresh source after it has been consumed. If the content is needed multiple times, read it into a bounded representation or save it to a file.

## 19. Streaming Bodies and Backpressure

Streaming avoids buffering the whole response, but requires regulating producer and consumer rates. If the client reads faster than the application processes, data can accumulate in queues; if the application processes too slowly without reading, socket receive buffers and connections may be held open for a long time.

A streaming pipeline should have:

- Buffers or queues with finite capacity.
- Backpressure so the consumer controls how much data is emitted next.
- Timeouts for reading and processing.
- Cancellation when the consumer no longer needs the data.
- Body cleanup when the pipeline fails or shuts down.
- Limits on concurrent response streams.

Do not push chunks into an unbounded queue. A large response can make heap grow with download speed rather than staying within the expected buffer size.

## 20. Body Buffers and Reference-Counted Memory

Some HTTP stacks use direct buffers or reference-counted buffers, such as Netty `ByteBuf`. When working at higher API layers, decoders/frameworks typically manage buffers under their contracts. When handling raw buffers or custom handlers, the application may need to explicitly release or retain them.

Rules:

- Do not hold references to a buffer after the framework has released it.
- If passing a buffer to another task, use `retain`/copy per contract.
- Every `retain` must have a matching `release`.
- Do not release while another consumer is still using it.
- Do not push reference-counted buffers into long-lived queues without ownership management.

In Spring WebFlux, abstractions such as `DataBuffer` and framework operators follow their own release rules; custom code directly manipulating `DataBuffer` must follow `DataBufferUtils` guidelines and the connector contract. Do not mechanically apply `InputStream` close rules to every reactive buffer.

## 21. Retries Must Clean Up the Previous Attempt's Response

A common mistake is receiving an error response, deciding to retry immediately, and failing to consume or close the previous attempt's body. This can hold connections and gradually exhaust the pool as retries climb.

A retry loop must ensure each attempt has its own response scope:

~~~java
for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    HttpResponse<InputStream> response =
            client.send(
                    request,
                    HttpResponse.BodyHandlers.ofInputStream()
            );

    try (InputStream body = response.body()) {
        if (isSuccessful(response.statusCode())) {
            return decode(body);
        }

        byte[] error = readLimited(body, 8 * 1024);
        if (!shouldRetry(response.statusCode(), attempt)) {
            throw toHttpException(response.statusCode(), error);
        }
    }

    backoff(attempt);
}
~~~

The example omits helpers and `InterruptedException` handling. The stream of the current attempt is closed before the loop starts the next attempt. Backoff happens only after cleanup. Retries require an overall deadline, jitter, a maximum attempt count, and should only apply to operations with safe/idempotent semantics.

If the response body is too large and the helper throws, `try-with-resources` still closes the stream; the retry decision must check whether that error type is retryable.

## 22. Response Bodies and Connection Reuse

With HTTP/1.1, a connection can typically be reused only once the previous response has been processed according to proper framing and the body has been read completely, or the client has handled discarding the body by closing/evicting the connection. If unread body data remains, the parser cannot safely start the next response on the same byte stream.

With HTTP/2, each response uses a multiplexed stream on the connection. Cancelling one stream can allow the connection to keep serving other streams, yet the client still needs to terminate the stream and release flow-control/resource state.

Clients may drain a bounded amount of remaining body, close the socket, or reset the stream depending on the protocol and implementation. Do not treat closing the body as a guarantee that the connection will definitely be reused; closing ensures the application ends its ownership per the API. Connection reuse is the client's decision based on transport state, headers, protocol, and errors.

## 23. Content-Length Is Not a Memory Limit

`Content-Length` describes the message body size in HTTP framing when present, but it may be absent and must not be the sole limit protecting memory. With compressed responses, the decompressed size processed by the application can be far larger than the bytes sent over the wire.

Enforce limits across layers:

- Maximum bytes received from transport if supported by the client.
- Maximum bytes after decompression or decoding.
- Maximum string/JSON object size aligned with the schema.
- Maximum file size for downloads.
- Maximum time a body is allowed to transfer.
- Maximum number of large responses processed concurrently.

If the client automatically decompresses, determine whether metrics and limits apply before or after decompression. Guard against decompression bombs and structured payloads that inflate object graphs even when byte counts are modest.

## 24. Do Not Log Bodies by Accidentally Consuming Them

A logging interceptor may read or buffer the body to log it. If the interceptor fails to reconstruct the body properly or violates the library's contract, application code may receive an empty body or resources may be held too long.

For large responses, logging entire bodies increases allocations, CPU usage, and data-exposure risk. Instead:

- Log only necessary metadata.
- Cap preview byte length.
- Redact tokens, cookies, personal data, and secrets.
- Do not log binary payloads.
- Ensure interceptors close/rebuild bodies per contract.
- Measure logging overhead under load.

A logging layer must never alter body semantics or significantly extend connection lifetime.

## 25. Setting Stage-Specific Timeouts

A request spans multiple stages: acquiring a connection from the pool, DNS, connect, TLS handshake, sending the request, receiving headers, reading the body, and processing the body. A single timeout may not reveal which stage is slow.

Monitor separately:

| Stage | Metrics/Timeouts to Track |
|---|---|
| Pool acquisition | pending count, acquire wait, acquisition timeout |
| DNS/connect | resolution duration, connect timeout |
| TLS | handshake duration/failure |
| Time to headers | time until response headers arrive |
| Body read | read duration, idle read timeout, bytes |
| Body processing | consumer duration, queue wait |
| End-to-end | total latency against request deadline |

Ensure the total time budget does not exceed the request deadline. If the body consumer is slow, connections can be held open long even if the server sent data quickly.

## 26. Observability for Response Lifecycle

An HTTP client dashboard should include:

| Metric | Meaning |
|---|---|
| `http_client_requests_total` | Total requests by outcome |
| `http_client_response_body_bytes` | Body bytes received/consumed |
| `http_client_body_read_seconds` | Body read duration |
| `http_client_body_abandoned_total` | Bodies abandoned/cancelled before EOF |
| `http_client_response_close_total` | Number of responses/bodies closed |
| `http_client_pool_active`/`idle`/`pending` | Connection pool state |
| `http_client_pool_acquire_wait_seconds` | Time waiting for a connection |
| `http_client_connection_reuse_total` | Connection reuse count |
| `http_client_timeout_total` | Timeouts by phase |
| `http_client_cancel_total` | Request/body cancellations |
| `http_client_decode_failure_total` | Body decode failures |

Metric names are suggestions. Labels should have low cardinality such as client name, destination group, method, and status class. Do not use full URLs, request IDs, or user IDs as metric labels.

When a body is abandoned, record the reason in logs/traces: status did not need content, size limit exceeded, caller cancelled, timeout, or consumer failure. Correlate body lifecycle metrics with pool pending counts and connection reuse to detect unclosed responses.

## 27. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Receiving headers and ignoring a streaming body | Connections/streams and buffers can remain held | Consume, close, or cancel per contract |
| Calling `ofByteArray`/`ofString` on unbounded bodies | Heap growth and GC pressure | Use stream/file handlers and size limits |
| Reading `InputStream` without closing | Resource leaks and reduced reuse | `try-with-resources` |
| Handling only success bodies, ignoring error bodies | Connections fail to terminate cleanly | Close/discard error bodies |
| Retrying before cleaning up the prior attempt | Pool exhaustion and connection churn | Close/consume response before backoff |
| Timing out a future while the body-reading task still runs | Body and connection kept open in the background | Cancel actual operation and close stream safely |
| Pushing chunks onto an unbounded queue | Heap grows with backlog | Backpressure and bounded queues |
| Storing response bodies in fields/caches | Lifetime exceeds request scope | Copy needed data into a representation with clear ownership |
| Reading a body multiple times | One-shot body is already consumed or closed | Bounded buffer/copy if needed multiple times |
| Closing the HTTP client after each request | Loss of connection reuse and more handshakes | Manage client per service lifecycle |
| Watching only the heap | Misses socket/connection pool resources | Monitor pool, body, and network metrics |

## 28. Response Body Lifecycle Review Workflow

1. **Identify library and version:** JDK `HttpClient`, `HttpURLConnection`, Apache, OkHttp, or reactive client.
2. **Identify body type:** `String`/byte array, file, `InputStream`, publisher, or buffer.
3. **Read the contract:** Is response/body `Closeable`? Is body one-shot? Who is responsible for consuming/releasing?
4. **Choose termination method:** read to completion, discard, close, or cancel.
5. **Set limits:** body bytes, decoded size, processing time, and concurrent streams.
6. **Handle error responses:** still close/consume the body when the status is unsuccessful.
7. **Chain async lifecycles:** the final stage must encompass every task still using the body.
8. **Handle cancellation/retries:** clean up the attempt before retrying; do not mistake a wrapper timeout for a stopped operation.
9. **Monitor the connection pool:** active, idle, pending, acquire wait, and reuse.
10. **Test:** empty/large bodies, HTTP errors, slow body streams, consumer throws, cancellation, and retries.

## 29. Review Checklist

- [ ] Body handler and contract verified for the exact library/version.
- [ ] Buffered bodies bounded by size and memory budget.
- [ ] `InputStream` or `Stream` bodies closed with `try-with-resources`.
- [ ] Publishers consumed or cancelled; no abandoned active subscriptions.
- [ ] Error responses have a body cleanup path.
- [ ] Bodies are not read multiple times when the API is one-shot.
- [ ] File downloads clean up temporary/partial files.
- [ ] Retries begin only after the prior attempt has cleaned up.
- [ ] Cancellation/timeouts stop the actual body-reading operation.
- [ ] Async tasks holding bodies have clear ownership and completion stages.
- [ ] Reactive/reference-counted buffers obey retain/release contracts.
- [ ] Connection pools/clients are reused per proper lifecycle.
- [ ] Timeouts and size limits exist for untrusted bodies.
- [ ] Metrics cover body bytes/read time, abandoned bodies, and pool wait.
- [ ] Errors, timeouts, cancellation, retries, and shutdown have been tested.

A response body is a lifecycle-bound resource stream, not just data attached to a status code. Choose handling per your library's contract: bounded buffering, read-then-close, discard, or publisher cancellation. Ensure both success and error responses terminate the body cleanly, preserve ownership across asynchronous tasks, and monitor the connection pool alongside read times. Doing so prevents unintended socket/stream retention, eases heap pressure, and sustains connection reuse.
