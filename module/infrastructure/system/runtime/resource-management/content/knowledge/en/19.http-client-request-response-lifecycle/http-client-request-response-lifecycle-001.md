# Sharing HTTP Clients Across the Application Lifecycle

## Objectives

An HTTP client typically manages multiple underlying resources: TCP connections, TLS sessions, connection pools, buffers, selectors, worker threads, and configuration state. Creating a new client per request can cause the application to lose connection reuse, spawn too many pools and threads, increase TLS handshakes, and put pressure on file descriptors.

A stably configured HTTP client should be shared within the scope of the application lifecycle or within a group of connection configurations that share the same policy. Each request still has its own request object and response body; a shared client does not mean sharing request data or letting multiple components arbitrarily close the same connection.

After this lesson, learners will be able to:

- Explain why HTTP clients should be reused.
- Design application-scoped clients and manage their lifecycle at application startup/shutdown.
- Distinguish client-level configuration from request-level configuration.
- Understand connection reuse, HTTP keep-alive, and HTTP/2 multiplexing.
- Manage response bodies to release or reuse connections.
- Set connect timeouts, request timeouts, and overall deadlines.
- Handle asynchronous requests, cancellation, and executor ownership.
- Decide when multiple clients are needed due to differences in TLS, proxy, cookie, or security policies.
- Monitor active requests, errors, latency, and network resources.

The primary examples use `java.net.http.HttpClient` from Java 11 and above. Lifecycle APIs vary across JDK versions; this lesson explicitly notes what applies to JDK 21+. For Apache HttpClient, OkHttp, or other libraries, apply the same ownership principles while following the close and connection pool contracts of those libraries.

## 1. An HTTP Client Owns More Resources Than Just a Java Object

An HTTP client can manage:

- Connection pools and TCP connections that are open or waiting to be reused.
- TLS sessions, certificates, and authentication state.
- Send/receive data buffers.
- Selectors, event loops, or worker threads.
- DNS and proxy configuration.
- Cookie stores or shared stateful components.
- Asynchronous requests and response bodies currently being consumed.

These resources have creation and maintenance overhead. A long-lived client can reuse connections across multiple requests to the same origin, reducing TCP/TLS setups and reducing the number of open sockets.

### Application-Level Lifecycle

~~~text
Application startup
       |
       v
Build shared HTTP client
       |
       v
Request A ----+
Request B ----+----> Shared client / connection management
Request C ----+
       |
       v
Application shutdown
       |
       v
Stop new requests -> drain/cancel active work -> close client resources
~~~

A client is typically created once at application startup or when the integration component is initialized. It is reused across many requests and released according to the application lifecycle.

## 2. Why Not Create a Client per Request?

Anti-pattern to avoid:

~~~java
public HttpResponse<String> get(URI uri)
        throws IOException, InterruptedException {
    HttpClient client = HttpClient.newHttpClient();
    HttpRequest request = HttpRequest.newBuilder(uri).GET().build();
    return client.send(
        request,
        HttpResponse.BodyHandlers.ofString()
    );
}
~~~

Each method invocation creates a new client. Potential consequences include:

- Inability to leverage the existing connection pool from previous requests.
- Increased number of TCP connections and TLS handshakes.
- Creation of additional internal selectors, workers, or executors depending on the implementation.
- Increased file descriptors and native/kernel memory usage.
- Unnecessary load on DNS, proxies, and servers.
- Difficult shutdown control because many short-lived clients are scattered.

A better pattern is to create the client once and pass it into the components that need it:

~~~java
public final class PartnerApi {
    private final HttpClient client;

    public PartnerApi(HttpClient client) {
        this.client = client;
    }

    public HttpResponse<String> get(URI uri)
            throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(5))
            .GET()
            .build();

        return client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );
    }
}
~~~

The component receives the client via its constructor. Creating and managing the client belongs in the composition root or dependency injection container, where its lifecycle can be clearly controlled.

## 3. Shared HttpClient and Multi-Request Safety

`java.net.http.HttpClient` is immutable once built and is designed to be used across multiple requests, including from multiple threads. Configuration such as proxy, SSL context, redirect policy, authenticator, version, and connect timeout is set through the builder before calling `build()`.

`HttpRequest` is also an immutable object once built. Therefore, one `HttpClient` can be shared across multiple components while still creating a new `HttpRequest` for each operation.

Example of creating an application-level client:

~~~java
public final class HttpClients {
    private HttpClients() {}

    public static HttpClient createPartnerClient() {
        return HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NORMAL)
            .version(HttpClient.Version.HTTP_2)
            .build();
    }
}
~~~

In applications using dependency injection, register the client as a singleton bean/service tied to the container lifecycle. Avoid creating new clients inside controllers, handlers, or individual API call methods.

### Do Not Accidentally Share Request State

A shared client does not mean all state should be shared:

- Each request has its own URI, method, headers, body, and timeout.
- User tokens or per-tenant credentials must be attached to the appropriate request.
- A shared cookie store can share cookies across requests; enable it only when required by policy.
- Headers that vary per request should live on `HttpRequest`, not in shared mutable variables.
- Do not modify global configuration on a per-request basis.

If a client holds a `CookieHandler` or other mutable component, consider thread safety and data boundaries. Sharing a cookie jar across multiple users can mix sessions.

## 4. One Client or Multiple Clients?

By default, use one client for a group of requests that share the same connection policy. Create separate clients when there are genuine differences in configuration or security boundaries:

- Different TLS trust stores or mutual TLS identities.
- Different proxies or network routes.
- Different redirect policies.
- Cookie stores that require isolation.
- Different authenticators or credential lifecycles.
- Version/protocol or timeout policies that need to be separated.

Do not create a separate client solely because URLs or requests differ if they share the same policy. A new client typically brings its own connection management state and increases the total number of sockets/pools.

If multiple clients are needed, bound the count to known configurations—for example, one client per upstream or security domain. Avoid creating a new client per user, tenant, or request if the count can grow unbounded.

### Security Boundaries Matter More Than Reuse Optimization

Do not share cookie stores, client certificates, or authentication state across tenants if doing so could leak data. Separate clients along security boundaries while keeping a bounded registry with a manageable lifecycle.

## 5. Connection Reuse and Keep-Alive

HTTP/1.1 typically uses persistent connections so that multiple requests/responses travel sequentially over the same TCP connection when the protocol and client allow. Connection reuse reduces the cost of:

- TCP setup.
- TLS handshakes.
- DNS lookups and transport initialization.
- Allocating new sockets and file descriptors.

An HTTP client may keep idle connections in a pool for reuse. Idle timeout policies, pool limits, and eviction depend on the implementation.

Do not assume a request always gets a new socket or that a socket is kept forever. The server may close connections, the network may fail, idle connections may expire, and the client must re-establish them when needed.

## 6. HTTP/2 Multiplexing and Concurrency Limits

HTTP/2 can transmit multiple concurrent request/response streams over a single TCP connection. This reduces the need to open one socket per request, but it does not eliminate resource limits:

- Each stream still has its own state and buffers.
- Both server and client have limits on concurrent streams.
- Flow control can slow down requests or responses.
- The TCP connection can become a point of contention or suffer from transport-layer head-of-line blocking.
- A broken connection can affect multiple streams running on it.

Therefore, do not use the TCP connection count as the sole proxy for active requests. Monitor request concurrency, open response bodies, queues, and latency as well.

## 7. The Connection Pool Is a Bounded Resource

A pool may be managed internally by the HTTP client. For libraries that expose pool configuration, the following limits typically exist:

| Limit | Meaning |
| --- | --- |
| Max total connections | Maximum physical connections across the entire client |
| Max connections per route | Maximum connections to a single host/route |
| Idle timeout | Time an inactive connection remains before eviction |
| Connection lifetime | Maximum age of a connection |
| Pending acquire timeout | Time spent waiting to acquire a connection from the pool |
| Validation/eviction | How unusable connections are detected and removed |

`java.net.http.HttpClient` does not provide a universal public API to get or set every connection pool parameter. Do not rely on internal properties or implementation details as a stable contract without checking the JDK version.

With Apache HttpClient, OkHttp, or other libraries, pool configuration and lifecycles differ. Read the documentation for your exact version, set limits appropriate for the upstream, and monitor leased/idle/pending connections if the library exposes those metrics.

## 8. The Response Body Is a Resource That Must Be Consumed or Closed

A response is not just a status code and headers. The body can be:

- A `String` or byte array already fully read into the heap.
- An `InputStream` read incrementally from the network.
- A file written to disk.
- An asynchronous data publisher or stream.

With `BodyHandlers.ofInputStream()`, the response may be returned as soon as the body stream is ready to read. The caller must close the `InputStream` after use, even when the status code indicates an error or parsing fails.

Example:

~~~java
HttpResponse<InputStream> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofInputStream()
);

try (InputStream body = response.body()) {
    if (response.statusCode() >= 400) {
        throw new IOException(
            "Upstream returned HTTP " + response.statusCode()
        );
    }

    return parseResponse(body);
}
~~~

In this example, the body is closed on every exit path. If the status is unsuccessful, the body must still be closed before throwing an exception.

`HttpResponse` is not `AutoCloseable`; the resource to manage here is the response body or the abstraction returned by the `BodyHandler`.

## 9. Choosing a BodyHandler Based on Size and Data Usage

| BodyHandler | Behavior | When Appropriate |
| --- | --- | --- |
| `ofString()` | Reads the entire body into a `String` | Small or medium JSON/text |
| `ofByteArray()` | Reads the entire body into a `byte[]` | Size-bounded binary payloads |
| `ofInputStream()` | Returns a stream for incremental reading by the caller | Large files or streaming processing |
| `ofFile(path)` | Writes the body to a file | Downloads or large payloads |
| `discarding()` | Consumes and discards the body | Response content is not needed |

`ofString()` and `ofByteArray()` are convenient, but the body is held on the heap. Do not use them for unbounded payloads or large files if the application lacks a clear memory budget.

With `ofInputStream()`, the caller must close the stream. With `ofFile()`, define who owns the destination file, handle partial files on request failure, and clean up temporary files according to the lifecycle. With `discarding()`, the client still consumes the body to complete the response without the caller storing the content.

## 10. Closing the Response Body Releases the Transport

When a body stream is not consumed or closed, the HTTP client may fail to release the stream/connection in a timely manner. The consequences depend on the protocol and implementation:

- An HTTP/1.1 connection may become ineligible for reuse if the response body has not been fully read.
- The client may have to discard the connection or close the transport to recover.
- HTTP/2 may need to terminate/reset the stream while the underlying connection continues serving other streams.
- The number of requests holding open response bodies can grow and exhaust concurrency or pool limits.

Do not rely on garbage collection to close response bodies. Close them explicitly using `try-with-resources` or a lifecycle handle.

If the application does not need the body, use `BodyHandlers.discarding()` instead of acquiring an `InputStream` and forgetting it. If only part of the body needs to be read, close the stream as soon as you decide to stop; whether the connection can be reused depends on the client and protocol.

## 11. Large Response Bodies: Streaming and Memory Limits

Example of buffered large-file reading:

~~~java
HttpResponse<InputStream> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofInputStream()
);

if (response.statusCode() >= 400) {
    try (InputStream errorBody = response.body()) {
        recordErrorBody(errorBody);
    }
    throw new IOException("Download failed with HTTP "
        + response.statusCode());
}

try (InputStream input = response.body()) {
    Path temp = Files.createTempFile(tempDirectory, "download-", ".part");
    boolean published = false;
    try {
        try (OutputStream output = Files.newOutputStream(temp)) {
            input.transferTo(output);
        }

        // This method moves temp to destination after validation.
        publishDownloadedFile(temp, destination);
        published = true;
    } finally {
        if (!published) {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

The body is closed even if creating the temp file, writing the file, or publishing fails. The `OutputStream` is closed before publishing so the file no longer has an open write handle; the `publishDownloadedFile()` method in the example is responsible for moving the temporary file to the destination after validating the data. If the move fails, the `finally` block deletes the temporary file. For error status responses, the body is closed and handled according to the error policy rather than published.

Streaming eliminates the need to hold the entire payload on the heap, but shifts pressure onto connection hold duration, buffers, and temp file disk usage. Timeouts, size limits, disk budgets, and cancellation are needed for long downloads.

### Controlling Response Size

Do not trust only the `Content-Length` sent by the peer. With streaming, count the actual bytes read and stop if the limit is exceeded:

~~~java
long total = 0;
byte[] buffer = new byte[8192];
int count;

while ((count = input.read(buffer)) != -1) {
    total += count;
    if (total > maxResponseBytes) {
        throw new IOException("Response body exceeds limit");
    }
    output.write(buffer, 0, count);
}
~~~

Size limits prevent oversized responses from exhausting the heap or disk. When the limit is exceeded, close the body and delete temporary files according to ownership.

## 12. Connect Timeout, Request Timeout, and Overall Deadline

Different timeouts govern different stages:

| Timeout | Scope |
| --- | --- |
| Connect timeout | Time to establish a new connection |
| Request timeout | Time spent waiting for a response under the HTTP client contract |
| Pool acquire timeout | Time spent waiting to acquire a connection from the pool, if the library has this concept |
| Read/body timeout | Time spent waiting for body data or between reads, if supported by the client |
| Overall deadline | Total time for the entire business operation, including retries and body processing |

With the JDK `HttpClient`:

- `HttpClient.Builder.connectTimeout()` sets the timeout when establishing a connection.
- `HttpRequest.Builder.timeout()` sets the timeout for the request.
- `SocketTimeoutException` is not a general timeout API of `HttpClient` as it is when using `Socket` directly.
- With `BodyHandlers.ofInputStream()`, the response may complete at the headers level while the caller is still reading the body; a separate deadline or limiting mechanism is needed for the stream consumption phase.

Example:

~~~java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .build();

HttpRequest request = HttpRequest.newBuilder(uri)
    .timeout(Duration.ofSeconds(5))
    .GET()
    .build();
~~~

Do not set every stage's timeout equal to the entire overall deadline. If an operation has retries, each attempt must use the remaining time.

## 13. Computing the Overall Deadline with a Monotonic Clock

Suppose an HTTP operation has a maximum of 8 seconds for connect, request, retries, and body parsing. Use `System.nanoTime()` to compute the remaining time:

~~~java
long deadline = System.nanoTime()
    + TimeUnit.SECONDS.toNanos(8);

long remaining = deadline - System.nanoTime();
if (remaining <= 0) {
    throw new TimeoutException("Overall deadline exceeded");
}

HttpRequest request = HttpRequest.newBuilder(uri)
    .timeout(Duration.ofNanos(remaining))
    .GET()
    .build();
~~~

After each retry or before continuing to read the body, recompute `remaining`. Do not use `System.currentTimeMillis()` to measure elapsed time because the wall clock can shift due to time synchronization or system adjustments.

The JDK `HttpClient` request timeout does not replace all limits for streaming body processing after the response has been handed over to the caller. Set limits on body reads, total bytes, and processing time at the application layer.

## 14. Asynchronous Requests and Response Ownership

`sendAsync()` returns a `CompletableFuture<HttpResponse<T>>`. The client manages sending the request and receiving the response asynchronously; application code is responsible for processing the result and closing the body if the `BodyHandler` returns a closeable resource.

Example with a small body:

~~~java
CompletableFuture<HttpResponse<String>> future =
    client.sendAsync(
        request,
        HttpResponse.BodyHandlers.ofString()
    );

future.thenAccept(response -> {
    processResponse(response.statusCode(), response.body());
});
~~~

Because the body is an already-read `String`, the callback does not need to close the response body. However, if the callback performs heavy CPU work or blocks, it should not occupy the executor used for HTTP coordination for too long.

### Async with InputStream

~~~java
CompletableFuture<HttpResponse<InputStream>> future =
    client.sendAsync(
        request,
        HttpResponse.BodyHandlers.ofInputStream()
    );

future.thenAccept(response -> {
    try (InputStream body = response.body()) {
        processStream(body);
    } catch (IOException e) {
        recordBodyFailure(e);
    }
});
~~~

The callback closes the body after processing. If the response status is unsuccessful, the body still needs to be closed before ignoring it or propagating an error.

### Handoff to a Worker Executor

If the body requires long processing, ownership of the `InputStream` can be handed off to a worker. When submission is rejected, the callback remains the owner and must close the body:

~~~java
future.thenAccept(response -> {
    InputStream body = response.body();
    try {
        bodyExecutor.execute(() -> {
            try (InputStream ownedBody = body) {
                processStream(ownedBody);
            } catch (IOException e) {
                recordBodyFailure(e);
            }
        });
    } catch (RejectedExecutionException e) {
        try {
            body.close();
        } catch (IOException closeError) {
            e.addSuppressed(closeError);
        }
        recordRejectedBody(e);
    }
});
~~~

When `execute()` succeeds, the worker takes ownership and closes the stream. When the executor rejects it, the callback closes the stream because the worker will not run. If the callback lacks a rejection branch, every overload event can leave open response bodies behind.

## 15. Cancellation of Asynchronous Requests

You can call `cancel(true)` on the `CompletableFuture` returned by `sendAsync()`. This is a request to cancel the request/exchange under the `HttpClient` contract, but should not be treated as a guarantee that all physical resources are released instantaneously.

When cancelling:

- Do not continue processing the result as a successful request.
- If the response has already been delivered and the body is an `InputStream`, close the body.
- If the body has not yet been delivered, let `HttpClient` handle exchange cancellation according to its implementation.
- If the body was already handed off to a worker, the owner worker must close the body upon completion or upon receiving cancellation.
- Monitor cancellation latency and requests that remain active past the deadline.

Do not store only the `CompletableFuture` if the application also needs to manage the response stream after the future completes. Maintain a lifecycle handle representing the request along with its associated body and worker.

## 16. HTTP Client Executor and Application Executor

JDK `HttpClient` can use an internal executor or an executor specified via the builder. If providing a custom executor:

~~~java
ExecutorService httpExecutor = createHttpExecutor();

HttpClient client = HttpClient.newBuilder()
    .executor(httpExecutor)
    .connectTimeout(Duration.ofSeconds(2))
    .build();
~~~

A custom executor must have a clear owner and lifecycle. Do not shut down an executor shared by multiple clients or other components when only one client finishes.

Distinguish between:

- The executor serving internal/asynchronous tasks of the HTTP client.
- The executor handling application callbacks or body parsing.
- The executor running long business or CPU-bound work.

Do not run heavy CPU processing or long blocking operations directly on the executor coordinating HTTP. Use a separate worker executor with bounded concurrency and a bounded queue. If the queue is full, there must be a rejection/backpressure policy and response body cleanup.

Avoid executors with unbounded threads or queues. When downstream is slow, an unbounded queue can turn latency into growing heap usage, more open response bodies, and eventual resource exhaustion.

## 17. Lifecycle at Application Shutdown

When the application stops, the sequence should be clear:

1. Stop accepting new business requests.
2. Stop creating new HTTP requests from background schedulers or message consumers.
3. Allow in-flight requests to complete within a grace period.
4. Cancel requests exceeding the deadline according to policy.
5. Close response bodies and associated files/streams.
6. Close the HTTP client if the version and library support lifecycle closing.
7. Shut down application-owned executors after dependent tasks have finished.

### JDK 11 and JDK 17

`java.net.http.HttpClient` in JDK 11 and 17 does not provide public `close()` or `shutdown()` methods for applications to close the client directly. This is an important reason to use long-lived clients instead of creating many short-lived ones.

If a custom `ExecutorService` is provided, the application must still manage that executor according to its ownership. Only shut down the executor once no clients, requests, or callbacks still need it.

### JDK 21 and Above

Starting with JDK 21, `HttpClient` implements `AutoCloseable` and provides lifecycle methods such as `shutdown()`, `shutdownNow()`, `awaitTermination()`, and `close()`.

The client can be managed according to the application lifecycle:

~~~java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .build();

// During application shutdown, after stopping new incoming requests:
client.close();
~~~

In a server application, do not close the client after every request. Close it only at the lifecycle boundary of the component that owns the client. If a controlled grace period is needed, use `shutdown`/`awaitTermination` per the running JDK contract and apply a forced-stop policy afterward.

### Third-Party HTTP Libraries

Some clients like Apache `CloseableHttpClient` provide `close()` and a pool manager with its own lifecycle; `OkHttpClient` is designed to be shared, yet its `Dispatcher`, executor, and connection pool also have their own shutdown rules. Do not blindly apply JDK `HttpClient` behavior to other libraries.

## 18. Do Not Close a Shared Client from a Request Handler

Incorrect pattern:

~~~java
public Result call(URI uri) throws Exception {
    try (HttpClient client = createClient()) {
        // send request
    }
}
~~~

On JDK 11/17, this will not compile because `HttpClient` does not implement `AutoCloseable`. On JDK 21+, it is still wrong in terms of ownership if the client is designed to be shared: every request will shut down the client right after using it.

The correct pattern is for the request handler only to use an injected client; the lifecycle owner component is responsible for stopping the client.

## 19. Error Handling and Connection State

An HTTP request can fail at multiple stages:

- DNS lookup.
- TCP connect or TLS handshake.
- Waiting for response headers.
- Reading the response body.
- Parsing or validating data.
- Writing the body to a file.
- Retries or redirects.

Not every error means the client must be closed. An error on a single request usually only fails that request; the shared client can still serve other requests. However, the response body must be closed and request-specific resources must be cleaned up.

Error classification:

| Error Type | Typical Required Handling |
| --- | --- |
| Connect timeout | End the attempt, perform bounded retry if safe |
| Request timeout | Cancel the request and record deadline |
| HTTP 4xx | Handle per business logic; do not retry by default |
| HTTP 5xx | May retry with backoff if the operation is idempotent |
| Body read failure | Close body, mark response as incomplete |
| Parse failure | Close body and do not reuse partial data |
| Executor rejection | Do not leave response body abandoned |
| Cancellation | Clean up request/body/worker according to ownership |

Do not automatically retry every request. Retrying a `POST` or an operation with side effects can create duplicate transactions if the upstream already processed the request but the response was lost. Use an idempotency key or an appropriate business contract.

## 20. Retries and Connection Lifecycle

A retry creates a new request, but can use the same `HttpClient`:

~~~java
for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    HttpRequest request = buildRequest();
    try {
        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        if (isRetryable(response.statusCode())
                && attempt < maxAttempts) {
            waitBeforeRetry(attempt);
            continue;
        }
        return response;
    } catch (IOException e) {
        if (attempt == maxAttempts || !isRetryable(e)) {
            throw e;
        }
        waitBeforeRetry(attempt);
    }
}
throw new IllegalStateException("Retry loop ended unexpectedly");
~~~

This is an illustrative skeleton. Each attempt needs to recompute the remaining deadline, bound the retry count, use exponential backoff with jitter, and refrain from retrying when cancellation has been requested. Do not hold onto the response `InputStream` from a previous attempt when moving to the next one.

A shared client can reuse valid connections; if a previous connection was closed by the peer or failed, the implementation will handle it according to its own mechanism. Applications should not manually assume connection pool state after each error.

## 21. Connection Lifetime, Idle Connections, and Stale Connections

Long-idle connections may be closed by servers, proxies, NATs, or load balancers. When the client reuses them, requests may fail if the connection state is no longer valid.

Principles:

- Use timeouts and bounded retries instead of letting requests wait indefinitely.
- Let the HTTP client manage the pool according to its implementation.
- With libraries that expose idle eviction/lifetime configuration, align them with upstream and network infrastructure timeouts.
- Do not cache raw `Socket`s manually outside the HTTP client.
- Do not keep a response body open while the application waits on an unrelated task.

With JDK `HttpClient`, many pool details have no public API to inspect or tune. Use application-level metrics, JFR, logs, proxies, or platform telemetry to understand actual behavior.

## 22. Protecting the Application Against Slow and Oversized Responses

An upstream can return a very slow response or an unbounded body. This causes requests to hold connections and buffers for a long time, driving up concurrency.

Mitigations:

- Connect timeouts and request timeouts.
- Overall deadlines spanning retries and body processing.
- Limiting concurrent requests to each upstream.
- Limiting the actual body size.
- Streaming to disk for large payloads.
- Closing the body when cancelled or no longer needed.
- Bounded worker queues for parsing or writing files.
- Circuit breakers or load shedding when an upstream degrades.

Do not merely increase pool size when requests are slow. If the upstream is already saturated, opening more connections can worsen the situation.

## 23. Observing Shared HTTP Clients

Monitor at both the client/upstream and request levels:

| Metric | Meaning |
| --- | --- |
| Requests started/completed | Request rate and number of active requests |
| In-flight requests | Number of requests not yet completed |
| Request latency | Time from send to response per defined milestones |
| Connect latency | Time to establish a new connection, if measurable |
| Status/error rate | Rates of 2xx, 4xx, 5xx, and transport errors |
| Timeout/cancellation count | Requests exceeding deadline or cancelled |
| Response bytes | Size of received bodies |
| Body processing duration | Time spent consuming/parsing bodies |
| Open response streams | Number of body streams currently held open |
| Executor active/queue/rejection | Worker and callback pressure |
| Active clients | Number of clients/pools created per security/config domain |

Not every `HttpClient` implementation exposes pool metrics. When leased/idle connection counts are unavailable, you can still measure request concurrency, body lifecycle, process file descriptors, and transport metrics from the platform.

### Signs of Creating Too Many Clients

- Outbound socket count grows proportionally with request count.
- High TLS handshake rate even without a corresponding traffic increase.
- Many HTTP-related threads or selectors.
- Growing idle connection count with low reuse.
- File descriptors increase under load and do not drop after requests finish.

### Signs of Unclosed Response Bodies

- Requests have received headers, yet many streams remain held.
- In-flight or open body count increases continuously.
- Connection pool exhausts or requests wait for connections.
- File descriptors and sockets grow with large responses.
- Downloads or parsing fail without cleanup running.

## 24. Testing Lifecycle and Reuse

Tests should cover:

1. Multiple requests using the same client.
2. `InputStream` response bodies are always closed on success.
3. Response bodies are still closed when the status indicates an error.
4. Cleanup runs even when body reading or parsing throws an exception.
5. When the executor rejects a callback, the body is closed.
6. Cancellation leaves no abandoned workers or body streams.
7. Timeouts are enforced according to deadlines.
8. Shutdown stops accepting new requests and handles in-flight requests within the grace period.
9. Clients are isolated when TLS, cookie, or proxy policies differ.
10. Large responses are not materialized onto the heap beyond limits.

A mock HTTP server or loopback server can be used to control delays, statuses, body sizes, and connection closures. Do not check only status codes; verify that bodies are consumed/closed and that concurrent requests do not exceed budget.

## 25. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Creating an `HttpClient` per request | Loss of reuse, increased pools/threads/sockets | Share client across the application lifecycle |
| Closing the client after each request | Other requests are disrupted | Only the lifecycle owner closes the client |
| Not closing response `InputStream` | Holds streams/connections and resources | Use `try-with-resources` for the body |
| Using `ofByteArray` for large files | Heap spikes and OOM risk | Stream or use `ofFile` with limits |
| Ignoring the body of error responses | Fails to release the body | Close or discard the body on every status |
| Using one client for different trust domains | Leaks cookies/credentials or wrong TLS policy | Separate clients by security boundary |
| Creating a separate client per user | Unbounded number of clients/pools | Bounded client registry or request-scoped auth |
| Using request timeout as a body deadline | Body streaming can drag on | Bound body reads and set an overall deadline |
| Running heavy parsing on the HTTP executor | Slows down other requests | Separate, bounded worker executor |
| Async callback rejected and forgets to close body | Response stream leaks | Close body in the rejection branch |
| Cancelling a future and assuming the socket closes immediately | Resources may still be cleaning up | Track completion and close delivered bodies |
| Shutting down a shared custom executor | Other clients/components fail | Define dedicated executor ownership |

## 26. HTTP Client Sharing Checklist

- [ ] Client is created once per application lifecycle or per security/config domain.
- [ ] No new client is created per request.
- [ ] Client is injected into services rather than instantiated ad hoc.
- [ ] Client configuration is immutable after building.
- [ ] Separate requests and headers are created per call.
- [ ] Cookie/auth/TLS/proxy state is not shared across wrong boundaries.
- [ ] Number of clients and connection pools is bounded.
- [ ] `BodyHandler` matches the size and handling strategy of the response.
- [ ] Every response `InputStream` is closed on all exit paths.
- [ ] Unused bodies are consumed using the `discarding` handler.
- [ ] Request timeout and overall deadline are distinguished.
- [ ] Async cancellation cleans up response bodies and workers.
- [ ] Executors have clear ownership, bounded concurrency, and bounded queues.
- [ ] Shutdown happens only at the lifecycle owner.
- [ ] JDK 11/17 and JDK 21+ are handled using their respective lifecycle APIs.
- [ ] Metrics exist for in-flight requests, latency, errors, body streams, and executors.
- [ ] Tests cover reuse, timeouts, cancellation, body cleanup, and shutdown.

HTTP clients should be shared across the application lifecycle because they manage connection reuse, TLS, and expensive transport resources. Each request still keeps its own state; response bodies, especially `InputStream`, must be consumed or closed to release resources. Set stage-specific timeouts, manage executors and cancellation explicitly, separate clients along security boundaries when needed, and close clients at the lifecycle owner when the application shuts down. This organization reduces unnecessary sockets/pools and keeps network resource bounds predictable.
