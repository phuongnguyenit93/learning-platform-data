# Testing Incomplete Requests, Network Errors, and Resource Leaks

## 1. Why Test Failure Scenarios?

When integrating `java.net.http.HttpClient` in Java 21, a successful request against a healthy server tests only part of the behavior. Applications must also handle scenarios such as slow server responses, unfinished request bodies, mid-stream response body cuts, refused connections, timeouts, canceled tasks, or unclosed streams.

These failures can cause requests to hang for long periods, hold sockets or network resources, prevent the client from shutting down on time, or steadily grow the count of pending tasks. Therefore, HTTP tests should cover success cases, protocol errors, transport failures, timeouts, cancellation, and cleanup.

In Java 21, `HttpClient` supports both synchronous `send()` and asynchronous `sendAsync()`. Tests should distinguish how errors are reported by these two APIs and not assume every network failure produces one fixed concrete exception class.

## 2. Distinguishing Types of Incomplete Requests

A request can be incomplete at several different stages:

1. **Request fails to connect**: DNS, TCP connect, proxy, or TLS handshake fails or stalls.
2. **Request body not yet finished sending**: `BodyPublisher` has not emitted all data or the input source has not ended.
3. **Server has not sent a response yet**: the request was sent, but the server is still processing or has not returned headers.
4. **Response body not yet finished reading**: response headers arrived, but the body stream still has data or has not ended.
5. **Async operation not yet complete**: `CompletableFuture` remains pending because one of the stages above has not finished.

Do not lump all of these together as a "hung request." Identify the waiting stage so you can select the appropriate timeout, observability tool, and cleanup path.

## 3. Distinguishing Client-Level and Request-Level Timeouts

`HttpClient.Builder.connectTimeout(Duration)` bounds the time to establish a connection when a new connection must be created. `HttpRequest.Builder.timeout(Duration)` sets the timeout for a specific request.

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();
```

The two timeouts protect different stages. Connect timeout is not an overall deadline for the entire business operation; request timeout also does not replace database timeouts, body processing timeouts, or subsequent steps after the response has been returned to the application.

If no request timeout is configured, the application has no per-request deadline enforced by `HttpRequest`. Choose deadlines based on SLAs and the service's actual processing time rather than relying on an assumed default timeout.

When a timeout occurs, `HttpTimeoutException` is a kind of `IOException`. With `send()`, the exception is thrown directly. With `sendAsync()`, the future completes exceptionally; when calling `get()` or `join()`, the error may be wrapped in `ExecutionException` or `CompletionException`.

```java
try {
    HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString());
} catch (HttpTimeoutException e) {
    // Request did not receive a response within the configured deadline.
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    // Or propagate InterruptedException to the caller.
} catch (IOException e) {
    // Connection, TLS, read/write, or other I/O error.
}
```

If catching `InterruptedException` without propagating it, restore the interrupt status with `Thread.currentThread().interrupt()` before returning or continuing.

## 4. Using a Local HTTP Server for Controlled Testing

Do not depend on a public website to test timeouts or network errors. Internet routing, DNS, proxies, and server load vary over time, making tests flaky. You can spin up a local HTTP server using `com.sun.net.httpserver.HttpServer` in the `jdk.httpserver` module.

A local server lets the test explicitly control:

- When requests are received.
- When response headers/body are sent.
- Whether to send a response or abruptly close the connection.
- Whether the body is complete or truncated mid-way.
- How many concurrent requests the server handles.

Example creating a server with an endpoint waiting on a latch before sending a response:

```java
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

static HttpServer startDelayedServer(
        ExecutorService serverExecutor,
        CountDownLatch requestArrived,
        CountDownLatch allowResponse) throws IOException {

    HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 0), 0);
    server.setExecutor(serverExecutor);
    server.createContext("/delayed", exchange -> {
        requestArrived.countDown();
        try {
            if (!allowResponse.await(5, TimeUnit.SECONDS)) {
                exchange.sendResponseHeaders(504, -1);
                return;
            }

            byte[] body = "ready".getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set("Content-Type", "text/plain; charset=utf-8");
            exchange.sendResponseHeaders(200, body.length);
            try (OutputStream output = exchange.getResponseBody()) {
                output.write(body);
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } finally {
            exchange.close();
        }
    });
    server.start();
    return server;
}
```

The server binds to port `0` so the operating system assigns an available ephemeral port. The test retrieves the actual port via `server.getAddress().getPort()`. Using `CountDownLatch` controls response timing without relying on `Thread.sleep()`.

When using `HttpServer`, the module needs access to `jdk.httpserver`; in a modular project, declare `requires jdk.httpserver;` in the test module or appropriate module.

## 5. Testing a Pending Request That Completes Normally

The first test verifies that `sendAsync()` remains incomplete while the server intentionally holds back the response, then completes once the test allows the server to send data.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

static void testPendingRequestCompletes() throws Exception {
    try (ExecutorService serverExecutor = Executors.newVirtualThreadPerTaskExecutor();
         HttpClient client = HttpClient.newHttpClient()) {

        CountDownLatch arrived = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        HttpServer server = startDelayedServer(serverExecutor, arrived, release);

        try {
            URI uri = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/delayed");
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(5))
                    .GET()
                    .build();

            CompletableFuture<HttpResponse<String>> future = client.sendAsync(
                    request, HttpResponse.BodyHandlers.ofString());

            if (!arrived.await(2, TimeUnit.SECONDS)) {
                throw new AssertionError("Server did not receive the request");
            }
            if (future.isDone()) {
                throw new AssertionError("Response completed before server was released");
            }

            release.countDown();
            HttpResponse<String> response = future.get(2, TimeUnit.SECONDS);

            if (response.statusCode() != 200 || !response.body().equals("ready")) {
                throw new AssertionError("Unexpected response: " + response);
            }
        } finally {
            release.countDown();
            server.stop(0);
        }
    }
}
```

The test verifies three things: the server received the request, the future is genuinely pending while the server has not replied, and the future completes with the expected response after the latch is released. This tests incomplete behavior without guessing timing via sleep.

## 6. Testing Request Timeouts

You can use the delayed endpoint above to verify `HttpRequest.timeout`:

```java
HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofMillis(300))
        .GET()
        .build();

CompletableFuture<HttpResponse<String>> future = client.sendAsync(
        request, HttpResponse.BodyHandlers.ofString());

try {
    future.get(2, TimeUnit.SECONDS);
    throw new AssertionError("Expected request timeout");
} catch (ExecutionException e) {
    if (!hasCause(e, HttpTimeoutException.class)) {
        throw new AssertionError("Unexpected failure", e);
    }
}
```

`hasCause` is a helper that walks the cause chain to avoid depending on how many wrapper layers enclose the error:

```java
static boolean hasCause(Throwable error, Class<? extends Throwable> type) {
    for (Throwable current = error; current != null; current = current.getCause()) {
        if (type.isInstance(current)) {
            return true;
        }
    }
    return false;
}
```

In a complete test, wait on the `requestArrived` latch to ensure the server received the request before evaluating the timeout. Always release the latch in `finally` and call `server.stop(0)` so handlers are not left blocked if an assertion fails.

Request timeouts do not replace server-side cleanup. After the client times out, the server may still be running the handler or writing a response; the test server must have its own bounded wait and clear cleanup path.

## 7. Testing Incomplete Request Bodies

A request with a streaming body can stall if the data source never emits EOF or the `BodyPublisher` never completes. You can test this with `BodyPublishers.ofInputStream` using a pipe whose write end stays open:

```java
static void testIncompleteRequestBody(HttpClient client, URI uri) throws Exception {
    PipedInputStream bodySource = new PipedInputStream();
    PipedOutputStream bodyWriter = new PipedOutputStream(bodySource);

    bodyWriter.write("partial-body".getBytes(StandardCharsets.UTF_8));
    bodyWriter.flush();
    // Keep bodyWriter open: InputStream has not emitted EOF yet.

    HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(1))
            .header("Content-Type", "application/octet-stream")
            .POST(HttpRequest.BodyPublishers.ofInputStream(() -> bodySource))
            .build();

    try {
        client.send(request, HttpResponse.BodyHandlers.ofString());
        throw new AssertionError("Expected request timeout");
    } catch (HttpTimeoutException expected) {
        // Request body did not finish within the allowed deadline.
    } finally {
        bodyWriter.close();
        bodySource.close();
    }
}
```

The server side needs a handler that reads the request body to EOF so the test accurately reflects an unfinished upload. In this example, the pipe is kept open so the publisher cannot read the body to completion. Timeouts and cleanup must be bounded; do not let a test keep pipes or handlers alive indefinitely.

`BodyPublishers.ofInputStream` takes a `Supplier<InputStream>`. If the publisher needs to subscribe again, the supplier must provide a fresh stream capable of re-reading the same content; do not return an already-consumed or closed stream. For retryable bodies, clearly define data-source repeatability.

## 8. Testing Network Errors and Protocol Errors

Network errors are usually represented by `IOException` or its subclasses. Some cases you may encounter:

| Scenario | Possible Error Type |
|---|---|
| No server listening at address/port | `ConnectException` or OS-appropriate `IOException` |
| DNS fails to resolve | `UnknownHostException` or related I/O error |
| Connection closed before a valid response arrives | `IOException` |
| TLS handshake or certificate validation fails | `SSLHandshakeException` or other SSL/I/O error |
| Request exceeds deadline | `HttpTimeoutException` |
| Thread calling `send()` is interrupted | `InterruptedException` |
| Asynchronous future is canceled | `CancellationException` when observing the future |

Do not assert an overly specific subclass across all environments if the test does not control the exact error layer. For instance, connection failures may be wrapped differently depending on proxy, TLS, DNS, or platform. Inspect the cause chain and the error type at the contract level the application handles.

### 8.1. Distinguishing Network Errors from Error HTTP Statuses

HTTP statuses `400`, `404`, `429`, or `500` do not automatically cause `HttpClient.send()` to throw an exception. They are still valid HTTP responses at the transport layer; the application must check the status code and apply business policy.

```java
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

if (response.statusCode() >= 400) {
    // Record the HTTP error and handle according to status/headers/body.
}
```

Do not write a test expecting `send()` to throw `IOException` merely because the server returned `503`. Assert `response.statusCode() == 503` and inspect the body contents if that is part of the API contract.

### 8.2. Simulating an Abruptly Closed Connection

A test can open a loopback socket, accept a connection, and close it immediately without sending an HTTP response. The client must treat this as an I/O failure:

```java
static void testAbruptDisconnect() throws Exception {
    try (ExecutorService peer = Executors.newSingleThreadExecutor();
         ServerSocket listener = new ServerSocket(
                 0, 1, InetAddress.getByName("127.0.0.1"));
         HttpClient client = HttpClient.newHttpClient()) {

        peer.submit(() -> {
            try (Socket ignored = listener.accept()) {
                // Close the socket without sending an HTTP response.
            } catch (IOException ignored) {
                // Listener may be closed during cleanup.
            }
        });

        URI uri = URI.create("http://127.0.0.1:"
                + listener.getLocalPort() + "/cut-connection");
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(2))
                .GET()
                .build();

        try {
            client.send(request, HttpResponse.BodyHandlers.ofString());
            throw new AssertionError("Expected an I/O failure");
        } catch (IOException expected) {
            // No valid HTTP response received.
        }
    }
}
```

This is a loopback transport test with no Internet dependency. If you need to test TLS handshakes, use test certificates and a dedicated local HTTPS server; do not use public endpoints or expired certificates for stable tests.

### 8.3. Truncated Response Body

You can simulate a server declaring a `Content-Length` larger than the number of bytes actually sent. When the client uses a body handler that must read the full body, the response cannot complete normally:

```java
server.createContext("/truncated", exchange -> {
    byte[] partial = "short".getBytes(StandardCharsets.UTF_8);
    exchange.sendResponseHeaders(200, 100); // Declare 100 bytes
    try (OutputStream output = exchange.getResponseBody()) {
        output.write(partial);               // Send only 5 bytes then close
    }
});

try {
    client.send(requestToTruncatedPath,
            HttpResponse.BodyHandlers.ofByteArray());
    throw new AssertionError("Expected an incomplete-body I/O failure");
} catch (IOException expected) {
    // Response body ended before declared Content-Length.
}
```

This is a response-body error, distinct from an HTTP error status. The test should verify the client does not return a body treated as complete when the actual bytes received fail to satisfy response framing.

## 9. Testing `sendAsync`, Wrapped Errors, and Cancellation

`sendAsync()` returns `CompletableFuture<HttpResponse<T>>`. Errors occurring while sending the request or receiving the response cause the future to complete exceptionally. Calling `get()` yields `ExecutionException`; calling `join()` yields `CompletionException`.

```java
CompletableFuture<HttpResponse<String>> future = client.sendAsync(
        request, HttpResponse.BodyHandlers.ofString());

future.whenComplete((response, error) -> {
    if (error != null) {
        Throwable cause = error;
        while (cause.getCause() != null) {
            cause = cause.getCause();
        }
        logFailure(cause);
    } else {
        logStatus(response.statusCode());
    }
});
```

When testing cancellation:

```java
CompletableFuture<HttpResponse<String>> future = client.sendAsync(
        slowRequest, HttpResponse.BodyHandlers.ofString());

if (!requestArrived.await(2, TimeUnit.SECONDS)) {
    throw new AssertionError("Server did not receive request");
}

boolean cancelled = future.cancel(true);
if (!cancelled || !future.isCancelled()) {
    throw new AssertionError("Future was not cancelled");
}
```

`CompletableFuture.cancel(true)` completes the future in the cancelled state. With `HttpClient`, cancellation attempts to cancel the corresponding HTTP exchange, but the application must not treat this as a guarantee that all I/O or server-side handlers stopped immediately. The server may still be processing; the test must release latches and clean up the server in `finally`.

Similarly, `orTimeout(...)` completes the future exceptionally upon expiration, but should not be treated as proof that underlying network work was definitely released. Use request timeouts to bound the request and explicit cleanup/cancellation for the remaining work.

## 10. Streaming Response Bodies and Resource Leak Risks

`HttpResponse.BodyHandlers` governs how the body is received. Some handlers read the entire body before completing the response; others return a stream for the application to manage directly.

| Body handler | Body type | Caller responsibility |
|---|---|---|
| `ofString()` | `String` | Body is collected in memory; suited to reasonably sized bodies |
| `ofByteArray()` | `byte[]` | Body is collected in memory; consider size limits |
| `discarding()` | `Void` | Use when body content is not needed |
| `ofInputStream()` | `InputStream` | Read and close the stream, even when stopping early |
| `ofLines()` | `Stream<String>` | Close the stream using try-with-resources |
| `ofFile(path)` | `Path` | Verify target file and clean up partial files on test failure |
| `ofPublisher()` | `Flow.Publisher<List<ByteBuffer>>` | Subscribe, request data with backpressure, and cancel when no longer continuing |

With `ofInputStream()`, the response can be returned as soon as the stream is ready, while body data is still arriving and being read. `ofPublisher()` likewise hands over a publisher for the caller to subscribe to and consume data. Therefore, `send()` returning or the `sendAsync()` future completing does not necessarily mean the streaming body has been completely read. Request timeout must not be used as a read timeout for individual stream reads after the response is handed to the application; separate read deadlines, cancellation policies, and stream closing are needed.

Safe example with `InputStream`:

```java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    body.transferTo(destination);
}
```

If only part of the body needs to be read, still close the stream after stopping. Do not let a stream live longer than the necessary scope or store it in a field without clear ownership.

With `ofLines()`:

```java
HttpResponse<Stream<String>> response = client.send(
        request, HttpResponse.BodyHandlers.ofLines());

try (Stream<String> lines = response.body()) {
    lines.limit(100).forEach(this::processLine);
}
```

Closing the stream is important even when `limit`, an exception, or a business condition prevents reading the whole body.

## 11. `BodySubscriber` and Backpressure

When using `BodyHandlers.ofPublisher()` or a custom `BodySubscriber`, body consumption follows Reactive Streams/`Flow` backpressure. The subscriber must request data via `Subscription.request(n)`; without requesting more data, the publisher may stop emitting and the response body will not complete.

A custom subscriber must handle callbacks properly:

- `onSubscribe`: store the subscription and request an appropriate amount of data.
- `onNext`: process buffers and do not retain references longer than necessary.
- `onError`: record the error and complete cleanup handling.
- `onComplete`: mark the body as fully consumed.

If the application no longer needs data, call `Subscription.cancel()` and release resources held by the subscriber. Do not retain `ByteBuffer`s or large buffers in an unbounded queue; doing so can grow memory usage even at low request concurrency.

For custom subscribers, test normal bodies, `onError`, early subscriber cancellation, server disconnects, and subscribers that stop requesting further data. The goal is to ensure `getBody()` completes per contract and does not keep requests pending indefinitely.

## 12. Closing `HttpClient` and Managing Executors

In Java 21, `HttpClient` implements `AutoCloseable`. Long-lived clients should be closed when their owning component reaches the end of its lifecycle, not after every request.

The lifecycle APIs include:

- `shutdown()`: stops accepting new requests and allows submitted operations to finish.
- `awaitTermination(Duration)`: bounded wait to determine whether the client has terminated.
- `isTerminated()`: checks termination status.
- `shutdownNow()`: attempts to cancel existing operations and start immediate shutdown.
- `close()`: performs an orderly shutdown and waits for the client to terminate.

Example using a client in a short-lived test:

```java
try (HttpClient client = HttpClient.newHttpClient()) {
    HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());
    assert response.statusCode() == 200;
}
```

For an application-wide shared client, close it in a lifecycle hook after stopping new work and handling in-flight requests. If requests or body streams have not completed, orderly shutdown may have to wait. Therefore, configure request timeouts and clean up bodies properly.

If passing an application-created executor to `HttpClient.Builder.executor(...)`, the owner of that executor must manage its lifecycle. Do not assume closing the client closes any external executor supplied by the application.

## 13. Detecting Resource Leaks in Tests and Production

A single passing test does not prove the absence of leaks. Observe trends across multiple rounds of request dispatches and cleanup.

### 13.1. Resources to Inspect

- Unclosed response `InputStream` or `Stream<String>`.
- Custom `BodySubscriber` that has not completed or canceled its subscription.
- `HttpClient` instances created repeatedly without closing per lifecycle.
- Executors created without calling shutdown/close.
- Request futures still pending after a test finishes.
- Temporary or response files left behind after failed tests.
- Test servers not stopped or handlers still waiting on latches.

### 13.2. Metrics and Observability Tools

`HttpClient` provides no public API to read the number of pooled connections directly. Do not use reflection or internal JDK APIs to depend on internal pool structures.

You can combine:

- Server metrics: in-flight requests, open connections, unfinished responses, and serving latency.
- HTTP client or wrapper library metrics: active requests, timeouts, connection errors, and wait times.
- Operating system: open sockets/file descriptors and TCP states when deeper investigation is needed.
- `jcmd <pid> Thread.print`: inspect threads and stacks when the application shows signs of lingering tasks.
- JFR: monitor socket I/O, thread parking, virtual thread pinning, and related runtime events.

Never conclude a leak from a single snapshot. Capture metrics before and after a repeated test run, wait for cleanup to complete, and check whether sockets, threads, file descriptors, and pending requests return to a steady baseline.

## 14. Rules for Writing Reliable HTTP Tests

1. Use a loopback server or test-controlled mock server; avoid calling the live Internet in basic unit/integration tests.
2. Use port `0` for dynamic port binding, avoiding hardcoded port conflicts.
3. Use `CountDownLatch`, `CompletableFuture`, and timed waits for test synchronization; minimize `Thread.sleep()`.
4. Set timeouts on both requests and test wait operations so tests never hang indefinitely.
5. Always release latches, close streams, stop servers, and close executors in `finally` or try-with-resources.
6. Assert transport errors, timeouts, cancellation, and HTTP 4xx/5xx statuses separately.
7. Inspect the cause chain rather than depending on a fixed wrapper exception class.
8. Do not assert that multiple requests must reuse the exact same TCP socket; connection reuse is decided by the implementation and protocol conditions.
9. For large bodies, use streaming handlers and test closing/cancellation; avoid reading everything into memory unless that is the goal.
10. For retries, retry only under an explicit policy considering idempotency; never automatically repeat `POST` or side-effecting operations without business guarantees.

## 15. Official References

- [Java SE 21 API — `HttpClient`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): `send`, `sendAsync`, timeouts, cancellation, and lifecycle.
- [Java SE 21 API — `HttpRequest`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html): request timeout and body publishers.
- [Java SE 21 API — `HttpResponse.BodyHandlers`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): ways to receive response bodies.
- [Java SE 21 API — `HttpResponse.BodySubscribers`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html): built-in subscribers for body processing.
- [Java SE 21 API — `HttpResponse.BodySubscriber`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscriber.html): subscriber contract and body completion.
- [Java SE 21 API — `HttpServer`](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): spinning up a local HTTP server for testing.
- [Java SE 21 API — `ExecutorService`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html): managing executors and closing resources.

A reliable HTTP test must exercise both incomplete paths and post-error cleanup paths. Simulate slow servers or disconnects with a local server, set bounded timeouts, distinguish network exceptions from HTTP statuses, and close response bodies, clients, servers, and executors according to their lifecycles. With Java 21, the `HttpClient` and `BodyHandlers` APIs provide sufficient control points to test these scenarios without depending on internal JDK APIs.
