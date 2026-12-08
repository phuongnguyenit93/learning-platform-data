# Handling Client Disconnects Mid-Request

During an HTTP request, a client can close the connection before Tomcat finishes processing or before receiving the full response. Users close browser tabs, navigate away, cancel downloads, lose connectivity, or hit mobile timeouts. Reverse proxies can also close upstream connections when a request times out or the downstream client disconnects.

This is routine in production web traffic. Applications must recognize I/O errors cleanly, halt unnecessary work when appropriate, release resources, and log enough context to diagnose issues. At the same time, understand that a client disconnecting does not automatically roll back database transactions or stop running Java work.

## 1. What Is a Client Disconnect?

### 1.1. Connections Can Close at Any Stage

A request can disconnect at different points:

1. Client is sending the request line or headers.
2. Client is uploading the request body.
3. Tomcat has accepted the request and the servlet is running business logic.
4. Server is sending response headers.
5. Server is streaming the response body.
6. Response finished sending and the client closes the connection.

Each stage surfaces differently. When a client disconnects mid-upload, the server fails to read the full body. When a client disconnects mid-download, the server's next write fails. If a servlet is busy running CPU logic or waiting on a database query without touching the socket, the application may not realize the client has gone.

### 1.2. Common Causes

| Cause | Examples | Observable effect on Tomcat |
|---|---|---|
| User explicitly cancels | Closing tab, clicking Stop, canceling download | Socket closed or reset |
| Client network changes | Wi-Fi drop, 4G switch, laptop sleep | Connection lost or timed out |
| Client timeout | HTTP client read/request timeout expires | Client closes socket |
| Client app terminated | Mobile app suspended/killed by OS | Peer stops reading or writing |
| Reverse proxy timeout | Nginx or load balancer upstream timeout expires | Proxy closes connection to Tomcat |
| Intermediary network drop | Firewall, NAT, or gateway drops idle connection | Connection reset or unresponsive |

Not every disconnect originates directly from an end user. From Tomcat's perspective, the direct peer may be a reverse proxy or load balancer rather than the end browser.

### 1.3. FIN, RST, and Socket Write Errors

At the TCP layer, a peer can close a connection gracefully or reset it abruptly. Depending on timing and socket state, the server may see an orderly close, a reset, or detect the failure only on the next I/O call.

Common Java log messages:

- `Broken pipe`: server writes to a socket whose peer is no longer reading.
- `Connection reset by peer`: socket was reset by the peer.
- `Connection aborted`: connection terminated during transfer.
- `ClientAbortException`: Tomcat signals an I/O failure caused by the remote peer aborting the request.

Exact error strings vary by OS, JVM, connector, and network layer. Never classify errors solely by matching message substrings like `"Broken pipe"` or `"Connection reset by peer"`.

## 2. How Does Tomcat Detect Client Disconnects?

### 2.1. No Universal Disconnect Callback in the Servlet API

The Jakarta Servlet API has no universal `request.isClientConnected()` method or general `onDisconnect` listener fired on every request when a client closes its socket.

Applications normally detect disconnects through I/O operations:

- Reading the request body and encountering an `IOException`.
- Writing or flushing the response body and encountering an `IOException`.
- Asynchronous processing receiving an error event via `AsyncListener`.
- Errors surfaced by an HTTP, streaming, or upload library.

Any connection check reflects only state at that instant and cannot guarantee the next write will succeed. Do not build business logic around hypothetical pre-write connection checks.

### 2.2. Tomcat's ClientAbortException

Tomcat provides:

~~~java
org.apache.catalina.connector.ClientAbortException
~~~

This class extends `IOException` and identifies errors caused by the remote client aborting a request.

Handling example:

~~~java
import org.apache.catalina.connector.ClientAbortException;

try {
    ServletOutputStream output = response.getOutputStream();
    output.write(buffer);
    output.flush();
} catch (IOException ex) {
    if (ex instanceof ClientAbortException) {
        // Remote peer aborted the request.
        return;
    }

    throw ex;
}
~~~

`ClientAbortException` is a Tomcat-specific API, not part of the Jakarta Servlet API. Weigh that container dependency before referencing it directly in application code.

In some call stacks, the exception may be wrapped inside another exception. If inspecting exception types, traverse the cause chain carefully. Avoid classifying solely by substring checks on `getMessage()`, since message text varies across operating systems and versions.

### 2.3. Not Every IOException Is a Client Disconnect

An `IOException` can come from many sources:

- Client closed the connection.
- Reverse proxy closed the connection.
- Network or socket error.
- Unreadable source file.
- Full disk or filesystem error.
- Failure writing to storage.
- Error inside a wrapper stream or helper library.

Treat an error as a client abort only when supported by the exception type, stack trace, or connection context. For unclassified `IOException`s, preserve error details and follow your application's I/O error policy.

### 2.4. Errors May Surface Late

When a servlet calls `write()`, bytes may only enter buffers inside the Servlet container, TLS layer, or OS kernel. A write error might surface only on a subsequent write or flush to the socket.

Therefore:

- `write()` returning normally does not prove the client received all bytes.
- A small response may fit in buffers and finish before the server notices the client disconnected.
- Large or streaming responses surface disconnects more readily once network buffers fill.
- The server cannot know with certainty the exact last byte received by the client.

When business logic requires proof that a client processed a payload, use application-level acknowledgements such as a confirmation callback or request. Writing an HTTP response does not prove the client saved or acted on it.

## 3. Client Disconnects While Uploading a Request Body

### 3.1. Reading the Request Body Can Fail

When a servlet reads from `HttpServletRequest.getInputStream()`, the client may close the connection before finishing the upload.

File upload example:

~~~java
protected void doPost(
        HttpServletRequest request,
        HttpServletResponse response) throws IOException {

    Path temporaryFile = Files.createTempFile("upload-", ".part");
    boolean uploadCompleted = false;

    try {
        try (InputStream input = request.getInputStream();
             OutputStream output = Files.newOutputStream(temporaryFile)) {

            byte[] buffer = new byte[16 * 1024];
            int count;

            while ((count = input.read(buffer)) != -1) {
                output.write(buffer, 0, count);
            }
        }

        processCompletedUpload(temporaryFile);
        uploadCompleted = true;
        response.setStatus(HttpServletResponse.SC_CREATED);

    } finally {
        if (!uploadCompleted) {
            try {
                Files.deleteIfExists(temporaryFile);
            } catch (IOException cleanupError) {
                LOGGER.log(Level.WARNING,
                        "Unable to remove incomplete upload file", cleanupError);
            }
        }
    }
}
~~~

This example demonstrates closing streams before processing the completed file and removing the temporary file if any step fails. `LOGGER` and `processCompletedUpload()` belong to the application. In real systems, separate complete files from temp files, validate size and contents, and promote files to permanent storage only after upload finishes. If temp cleanup fails, log it so an orphan-file cleanup job can handle it later.

If interrupted mid-upload, the application may see premature EOF in some scenarios or `IOException`. Do not assume every disconnect produces the same exception.

### 3.2. Cleaning Up Incomplete Uploads

Large uploads often stream to temp files or object storage. When an upload aborts:

- Close open application streams and file handles.
- Delete incomplete temporary files.
- Abort multipart uploads in object storage if supported.
- Release any allocated quotas or reservations.
- Record the canceled upload state if required by business tracking.

Never delete files using raw client-supplied names. Use server-generated temp names and verify paths stay inside allowed directories.

When uploads go through `request.getParts()`, a multipart parser, or a framework, errors can arise while the parser reads the body or when the application accesses a `Part`. Handle parse errors, size-limit errors, and I/O errors while cleaning up temp resources per your library's API.

### 3.3. How Does Tomcat Handle Remaining Request Body Bytes?

Sometimes Tomcat decides to ignore a request body—for instance, when a request exceeds size limits or the application returns 413. If the client keeps sending body bytes, Tomcat can read and discard remaining data so the client can receive the error response and the connection remains in a valid protocol state.

Two related attributes:

| Attribute | Scope | Meaning |
|---|---|---|
| `maxSwallowSize` | HTTP Connector | Max request body bytes (excluding transfer-encoding overhead) Tomcat swallows when an upload is aborted yet data keeps arriving |
| `swallowAbortedUploads` | Context | Controls whether Tomcat keeps reading remaining body bytes in certain limit-triggered upload aborts |

In Tomcat 11 configuration:

- `maxSwallowSize` defaults to 2 MiB.
- Values below `0` disable the swallow byte limit.
- `swallowAbortedUploads` defaults to `true`.
- Setting `swallowAbortedUploads="false"` makes Tomcat stop reading further body bytes in those scenarios and close the connection instead.
- For 5xx error responses, unread request data is skipped and the connection closes after writing the error response.

`swallowAbortedUploads` applies when Tomcat auto-parses request bodies for parameters exceeding `maxPostSize`, multipart uploads exceed size limits, or a servlet sets status 413. Setting it to `false` frees the request-processing thread sooner, though the client may fail to read the response if it is still uploading the body.

Configuration example:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxSwallowSize="2097152" />
~~~

Context settings can go in the appropriate context descriptor:

~~~xml
<Context swallowAbortedUploads="true" />
~~~

Keep their true purpose clear: `swallowAbortedUploads` and `maxSwallowSize` control how Tomcat drains leftover request bodies once it has decided not to process the body. They do not detect whether a browser lost network connectivity, nor do they enable resuming an interrupted upload from the last byte sent.

Never set `maxSwallowSize="-1"` lightly on public endpoints. Letting untrusted or slow clients force Tomcat to swallow unbounded payloads ties up request threads and connection resources.

## 4. Client Disconnects While Server Sends the Response

### 4.1. Errors Usually Surface During write or flush

This is common on endpoints serving large files, videos, CSV exports, or streams.

Example:

~~~java
protected void doGet(
        HttpServletRequest request,
        HttpServletResponse response) throws IOException {

    Path file = locateReportFile();

    response.setContentType("application/octet-stream");
    response.setHeader(
            "Content-Disposition",
            "attachment; filename=\"report.bin\"");

    try (InputStream input = Files.newInputStream(file)) {
        ServletOutputStream output = response.getOutputStream();

        byte[] buffer = new byte[16 * 1024];
        int count;

        while ((count = input.read(buffer)) != -1) {
            output.write(buffer, 0, count);
        }

        output.flush();
    }
}
~~~

If the client disconnects during download, `output.write()` or `output.flush()` can throw `IOException`. The failure may surface immediately or after buffering fills.

Here the file's `InputStream` is opened by the application and closed via try-with-resources. `ServletOutputStream` comes from the response and belongs to the container's response lifecycle; avoid closing container response streams prematurely before container finalization.

### 4.2. Do Not Send an Error Response After the Socket Breaks

A common mistake is catching `IOException` and trying to send an error response:

~~~java
try {
    writeLargeResponse(response);
} catch (IOException ex) {
    response.sendError(HttpServletResponse.SC_INTERNAL_SERVER_ERROR);
}
~~~

This fails reliably because:

- The connection may already be closed.
- The response may already be committed.
- Headers or partial body bytes may already have been sent.
- `sendError()` itself can throw another `IOException`.
- The client has already disconnected and cannot receive a replacement response.

Once committed or once the socket is dead, you cannot meaningfully replace the response status for the client. Stop writing, clean up application resources, and log appropriately.

### 4.3. Separating Client Aborts from Data Source Failures

Suppose a servlet reads a file from disk and streams it to the client:

- An `IOException` from `Files.newInputStream()` indicates a file-read error.
- An `IOException` from the response output stream points to a client/proxy disconnect or socket failure.
- If both occur during processing/cleanup, preserve the primary exception and cleanup exception properly.

Do not lump all `IOException`s into one broad `try` block. Separating source reads from response writes makes logs clearly show which side failed.

## 5. Handling ClientAbortException Without Noisy Logs

### 5.1. Classifying Errors at the I/O Boundary

If the application depends directly on Tomcat, you can catch `ClientAbortException` explicitly:

~~~java
try {
    streamReport(response);
} catch (ClientAbortException ex) {
    LOGGER.log(Level.FINE,
            "Remote peer aborted report download");
    return;
} catch (IOException ex) {
    LOGGER.log(Level.SEVERE,
            "Unable to stream report response", ex);
    throw ex;
}
~~~

Because `ClientAbortException` extends `IOException`, catching the subclass before the general `IOException` separates routine remote aborts from unknown I/O failures.

If portability across Servlet containers is important, avoid coupling business code to Tomcat classes. A web/container-layer adapter can recognize container-specific disconnect exceptions and map them to an internal outcome such as `CLIENT_DISCONNECTED`.

### 5.2. Avoid Logging ERROR Stack Traces for Routine Aborts

Users closing tabs or canceling downloads are normal events. Emitting an `ERROR` stack trace for every abort floods production logs and buries real outages.

Suggested log levels:

| Scenario | Suggested log level |
|---|---|
| Confirmed `ClientAbortException` during download | `DEBUG` or `FINE` |
| Unclassified `IOException` | `WARN` or `ERROR` depending on impact |
| File/storage read error | `ERROR` |
| Temp file cleanup failure | `WARN` or `ERROR` |
| Unusual spike in client disconnects | Metrics, alerts, or aggregated summaries |

Never log tokens, cookies, file contents, sensitive request bodies, or credentials when diagnosing disconnects.

### 5.3. Contextual Logging

Useful context includes:

- HTTP method and route template.
- Request ID or trace ID.
- Operation name such as `report-download` or `upload-document`.
- Bytes read or written successfully when the failure occurred.
- Elapsed duration before failure.
- Exception class and root cause.
- Tomcat's direct peer and validated proxy metadata if configured.

The remote address observed by Tomcat may be a reverse proxy IP. Use forwarded headers for observability only when trusted proxies are explicitly configured; never trust raw client-supplied values.

## 6. Client Disconnects in Servlet Asynchronous Processing

### 6.1. AsyncListener Is Not a Dedicated Disconnect Listener

When a servlet calls `request.startAsync()`, it can register an `AsyncListener` for lifecycle callbacks:

- `onComplete()`: async operation completed.
- `onTimeout()`: async operation timed out.
- `onError()`: async operation encountered an error.
- `onStartAsync()`: a new async cycle started.

`AsyncListener` is the standard lifecycle observer. `onError` exposes a `Throwable` via `AsyncEvent.getThrowable()`, though it is not exclusively a client-disconnect signal—errors may arise from I/O or other causes.

Similarly, `onTimeout` does not prove the client disconnected; it only reports that the configured async timeout elapsed.

### 6.2. Example: Registering an AsyncListener

~~~java
AsyncContext async = request.startAsync();
async.setTimeout(30_000);

async.addListener(new AsyncListener() {
    @Override
    public void onComplete(AsyncEvent event) {
        releaseRequestRegistration();
    }

    @Override
    public void onTimeout(AsyncEvent event) {
        cancelApplicationTask();
    }

    @Override
    public void onError(AsyncEvent event) {
        Throwable error = event.getThrowable();

        if (error instanceof IOException) {
            LOGGER.log(Level.FINE,
                    "Async request failed during I/O", error);
        } else {
            LOGGER.log(Level.WARNING,
                    "Async request failed", error);
        }

        cancelApplicationTask();
    }

    @Override
    public void onStartAsync(AsyncEvent event) {
        event.getAsyncContext().addListener(this);
    }
});
~~~

This example is illustrative. `releaseRequestRegistration()` and `cancelApplicationTask()` are application-specific. Timeout/error callbacks should only signal cancellation; resources held by the background task must be released in the task's own `finally` block once it finishes. Never close resources inside a listener concurrently while the task may still be using them. Make cleanup idempotent since multiple termination paths may fire.

When a new async cycle starts, re-register listeners for the new cycle if you need ongoing callbacks, as shown in `onStartAsync()`.

### 6.3. Canceling Application Tasks When the Request Is No Longer Needed

To tie cancellation to a task `Future`, bind the `AsyncContext` listener to that `Future`:

Suppose `async` is an active `AsyncContext`. You can retain the task's `Future` and request cancellation on async timeout or error:

~~~java
Future<?> task = executor.submit(this::generateResponseData);

async.addListener(new AsyncListener() {
    @Override
    public void onTimeout(AsyncEvent event) {
        task.cancel(true);
    }

    @Override
    public void onError(AsyncEvent event) {
        task.cancel(true);
    }

    @Override
    public void onComplete(AsyncEvent event) {
        releaseRequestRegistration();
    }

    @Override
    public void onStartAsync(AsyncEvent event) {
        event.getAsyncContext().addListener(this);
    }
});
~~~

This connects the `AsyncContext` lifecycle to the task `Future`. If the container surfaces a client disconnect as an async error, `onError` requests cancellation. Timeout also triggers cancellation, though it does not prove client departure. `releaseRequestRegistration()` cleans up request-scoped registrations no longer used by the task, while task-owned resources remain managed in the task's `finally` block.

Not every client disconnect triggers `Future.cancel()` automatically; applications must wire observed error/timeout events into their own cancellation mechanisms.

If a task is CPU-bound or blocked on non-interruptible I/O, `cancel(true)` may not stop it immediately. Tasks should honor interrupts, apply I/O timeouts, and clean up in `finally`.

## 7. Non-Blocking I/O and WriteListener

The Servlet API supports non-blocking output via `ServletOutputStream.setWriteListener()`, letting the container notify the application when the stream can accept writes without blocking a thread.

`WriteListener` has two callbacks:

- `onWritePossible()`: the stream is ready for additional writes.
- `onError(Throwable)`: asynchronous output failed.

Skeleton example:

~~~java
AsyncContext async = request.startAsync();
ServletOutputStream output = response.getOutputStream();

output.setWriteListener(new WriteListener() {
    @Override
    public void onWritePossible() throws IOException {
        while (output.isReady()) {
            byte[] chunk = nextChunk();
            if (chunk == null) {
                closeApplicationInput();
                async.complete();
                return;
            }
            output.write(chunk);
        }
    }

    @Override
    public void onError(Throwable error) {
        closeApplicationInput();
        LOGGER.log(Level.FINE,
                "Non-blocking response output failed", error);
        async.complete();
    }
});
~~~

This assumes the servlet has `asyncSupported=true`. `nextChunk()` returns `null` at EOF; `nextChunk()` and `closeApplicationInput()` represent application logic. `nextChunk()` must pull from non-blocking buffers or sources rather than performing blocking file/network/database reads inside the callback. Ensure read state is safe across multiple callbacks, `complete()` runs once, and cleanup is idempotent.

In non-blocking I/O, never call `write()` when `isReady()` returns `false`, and never perform long blocking work inside `onWritePossible()` or `onError()`, as callbacks execute on container I/O threads.

`onError()` may reflect a client disconnect or another write failure; inspect the `Throwable` and context before classifying.

## 8. Client Disconnects Do Not Automatically Roll Back Business Work

### 8.1. Database Writes May Still Commit

Suppose a client sends a `POST` to place an order. The server:

1. Receives the request.
2. Validates the payload.
3. Writes the order to the database.
4. Commits the transaction.
5. Begins sending the response.

If the client disconnects at step 5, the order has still been created. The browser failing to receive the response does not mean the transaction rolled back.

This is a frequent cause of duplicate submissions when users retry after seeing network errors.

### 8.2. Use Idempotency Keys for Operations with Side Effects

For order creation, payments, or resource creation, consider idempotency keys:

- Client sends a unique key per logical operation.
- Server persists the key alongside the operation's outcome.
- If the client retries with the same key, the server returns the stored result instead of creating a duplicate operation.
- Check and store the key inside the same transaction or a consistent store.

Never decide commit or rollback based on whether the client socket is still open. Transaction outcomes must follow business rules and durable state.

### 8.3. Distinguish Canceling a Response from Canceling Work

A client may stop waiting for a response while the server work remains important:

- An accepted order that must be fulfilled.
- A confirmation email that should still be sent.
- A job already published to a message broker.
- A payment already committed.

Conversely, a temporary report generated solely for an interactive download can safely be canceled when no receiver remains.

Define policy per operation type. Never abort durable business side effects solely because the HTTP response socket closed.

## 9. Reverse Proxies and Load Balancers

In production, requests traverse multiple connections:

~~~text
Browser / Mobile Client
        |
        | Client connection
        v
Reverse Proxy / Load Balancer
        |
        | Upstream connection
        v
Tomcat Connector
        |
        v
Servlet / Application
~~~

When a browser disconnects, a proxy may close the upstream connection right away, or continue draining/sending buffered bytes before Tomcat notices. Exact behavior depends on proxy configuration and streaming mode.

### 9.1. Timeouts Across Each Hop

Account for:

- Client timeout.
- Proxy client-side timeout.
- Proxy upstream read/send timeout.
- Load balancer idle timeout.
- Tomcat upload/read timeout.
- Servlet async timeout.
- Database or external service timeouts.

A proxy may time out and close the upstream socket while a servlet is still executing. Tomcat may discover the closed socket only when it later attempts to write the response.

### 9.2. Buffering Delays Detection

If a proxy buffers request bodies, Tomcat can keep receiving bytes from the proxy after the browser disconnected. If the proxy buffers responses, Tomcat can finish writing its response to the proxy without knowing the browser already left.

Consequently, a `ClientAbortException` logged by Tomcat describes an abort on Tomcat's direct peer connection; it does not prove the end browser closed its socket at that exact instant.

### 9.3. Investigate Per Peer

When troubleshooting:

1. Identify the direct peer connecting to Tomcat.
2. Inspect proxy logs for the matching request ID and timestamp.
3. Compare timeouts across both legs.
4. Inspect proxy buffering, retry, and streaming policies.
5. Compare bytes received by the proxy against bytes written by Tomcat.

Do not assume every 499, 502, or 504 came from Tomcat. Proxies generate those statuses themselves; check logs across every tier.

## 10. Streaming, Large Downloads, and Long Polling

### 10.1. Check Errors Chunk by Chunk

For large responses, never load entire files onto the heap before writing. Stream in chunks to bound memory and detect write failures early during transfer.

A streaming loop should:

- Read a chunk from the source.
- Write the chunk to the response.
- Avoid buffering the entire payload on the heap.
- Close the source cleanly on completion or error.
- Stop reading from the source immediately once output fails.

When compressing or transforming streams, propagate errors across stream layers and close resources in proper order.

### 10.2. Long Polling and SSE

With long polling or Server-Sent Events (SSE), connections stay open for extended periods. When a client disconnects, errors may surface only on the next event write or flush.

Design for:

- Proper timeouts on client, proxy, and server.
- Heartbeats if your protocol requires keep-alive probes.
- Removing subscribers promptly when output writes fail.
- Caps on open connections and active subscribers.
- Unsubscribing when no listeners remain.

Heartbeats do not detect disconnects instantaneously; they simply trigger periodic I/O so dead connections are discovered sooner.

### 10.3. WebSockets

After an HTTP upgrade to WebSocket, manage the WebSocket session lifecycle via the WebSocket API. When a peer closes or a network error occurs, the endpoint receives dedicated close and error callbacks.

Do not apply normal HTTP `ClientAbortException` response logic to WebSocket lifecycles. Distinguish protocol-level WebSocket close frames, ping/pong timeouts, and TCP errors.

## 11. Resource Cleanup When Clients Disconnect

When a request cannot proceed, release all application-owned resources:

| Resource | Action |
|---|---|
| File `InputStream` | Close the stream |
| Temporary upload file | Delete if incomplete |
| External multipart upload | Abort upload or discard uncommitted parts |
| Database cursor/`ResultSet` | Close within transaction and JDBC resource scope |
| Transaction | Commit or roll back per business rules and transaction state |
| Executor task | Request cancellation if work is genuinely unneeded |
| Subscription/event listener | Unregister |
| Lock or semaphore | Release in `finally` |
| Metrics/tracing span | End span with appropriate error or cancelled status |

Never call `close()` on resources the application does not own. For connection pools, close the borrowed logical `Connection` to return it to the pool rather than shutting down the shared pool.

Make cleanup idempotent so it can run safely across success, error, timeout, or disconnect paths without failing on repeated invocations.

If a background task still uses a resource, wait for the task to finish or let the task itself close the resource inside `finally`. `Future.cancel(true)` only requests interruption and does not guarantee the task has stopped by the time the callback returns.

## 12. Testing Client Disconnects

### 12.1. Testing Aborted Downloads

Create a test endpoint returning a large file and throttle the download with `curl`:

~~~bash
curl --limit-rate 50k -o /dev/null \
  http://localhost:8080/reports/large-file
~~~

Press `Ctrl+C` mid-transfer and inspect Tomcat and application logs.

You may need a larger file or slower rate limit so the abort happens while the server is actively writing. Small responses that fit in buffers may complete before the server observes the disconnect.

### 12.2. Testing Aborted Uploads

Upload a large file with rate limiting:

~~~bash
curl --limit-rate 50k \
  -X POST \
  --data-binary @large-upload.bin \
  http://localhost:8080/upload
~~~

Interrupt `curl` mid-upload and verify:

- The Servlet catches the body read failure.
- Temporary files are deleted.
- Upload disk usage returns to normal.
- No transactions or reservations leak.
- What Tomcat logs for socket or parsing errors.

### 12.3. Testing Through a Reverse Proxy

Run identical tests across two paths:

1. Direct to Tomcat.
2. Through the reverse proxy or load balancer.

Compare detection timing, access log statuses, and upstream error logs. If issues appear only through the proxy, inspect proxy timeouts and buffering before changing servlet code.

### 12.4. Post-Test Checks

After aborting many concurrent requests, check:

- Remaining temp file counts.
- Active background tasks or threads.
- Borrowed database connections.
- Registered subscribers not cleaned up.
- Heap, direct memory, and file descriptors.
- Rates of `IOException`, `ClientAbortException`, and 499/502/504 responses.
- Cleanup duration and successful task cancellations.

Perform disconnect tests in observable test environments. Never run connection-disruption load tests against production without strict impact controls.

## 13. Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| `Broken pipe` while writing response | Client or proxy closed the connection | Check peer, request ID, and timing of `write`/`flush` |
| `ClientAbortException` during download | Remote peer aborted response | Clean up data sources and reduce log noise |
| `IOException` while reading upload | Client disconnected mid-body or network error | Delete temp files and inspect upload flow |
| Client misses 413 response | Tomcat stopped draining body or peer closed connection | Check `swallowAbortedUploads` and `maxSwallowSize` |
| High CPU after browser tab closes | Servlet running CPU loop or task ignores cancellation | Take thread dumps; review cancellation policy and task lifecycle |
| Database commits despite client disconnect | Transaction committed before response failure | Use idempotency keys and status query endpoints |
| Proxy logs 499 while Tomcat has no `ClientAbortException` | Proxy handled disconnect or buffered response | Correlate proxy and upstream logs |
| Temp files remain after failed upload | Cleanup missed an exception path | Use `finally` and orphan-cleanup jobs |
| SSE subscriber count keeps climbing | Subscriptions not removed on output error | Clean up in `onError` and lifecycle callbacks |
| Async tasks outlive timeout | Timeout not wired to `Future.cancel` or task ignores interrupts | Track `Future`, apply I/O timeouts, and check interrupts |

## 14. Production Implementation Checklist

Before deploying upload, download, or streaming endpoints to production, verify:

1. Does the application separate request-read errors from response-write errors?
2. Is Tomcat's `ClientAbortException` recognized where appropriate?
3. Are unclassified `IOException`s treated as real I/O failures?
4. Does code avoid calling `sendError` after response commit or socket failure?
5. Are incomplete uploaded files reliably cleaned up?
6. Do `maxSwallowSize` and `swallowAbortedUploads` match your upload policy?
7. Are body sizes and upload durations bounded?
8. Do `AsyncListener` or `WriteListener` clean up on errors and timeouts?
9. Do background tasks support cancellation and I/O timeouts?
10. Are business transactions decided independently of client socket state?
11. Are side-effecting operations protected with idempotency?
12. Are timeouts aligned across client, proxy, load balancer, and Tomcat?
13. Do logs distinguish client aborts from storage or server errors?
14. Are metrics tracking transferred bytes, abort counts, and cleanup failures?
15. Have aborted uploads and downloads been tested both directly and behind the reverse proxy?

## 15. Conclusion

Clients can disconnect at any phase of an HTTP request. Tomcat and applications normally detect disconnects during socket reads or writes rather than through a universal Servlet API disconnect callback. `ClientAbortException` is Tomcat's specific signal, while general `IOException`s still require root-cause analysis.

For uploads, clean up temp files and understand how Tomcat drains leftover bodies via `maxSwallowSize` and `swallowAbortedUploads`. For downloads and streams, stop writing on I/O failure, release data sources, and avoid writing error responses over broken connections. For async endpoints, pair `AsyncListener` or `WriteListener` with controlled cancellation and cleanup.

Most importantly, a client disconnecting never rolls back committed transactions or side effects automatically. Decide which operations may cancel and which must finish, and rely on idempotency or acknowledgements when clients need certainty.

## References

- [Apache Tomcat 11 – ClientAbortException](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/connector/ClientAbortException.html): Tomcat exception indicating the remote client aborted the request.
- [Apache Tomcat 11 – HTTP Connector Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html): `maxSwallowSize`, `connectionTimeout`, `connectionUploadTimeout`, and Connector settings.
- [Apache Tomcat 11 – Context Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html): `swallowAbortedUploads` and aborted-upload handling.
- [Jakarta Servlet API – AsyncListener](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/AsyncListener.html): `onComplete`, `onTimeout`, `onError`, and `onStartAsync` callbacks.
- [Jakarta Servlet API – WriteListener](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/WriteListener.html): callbacks for non-blocking response output.
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1.html): request/response processing, async processing, and non-blocking I/O.
