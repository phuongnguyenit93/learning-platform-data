# Integrating HttpClient with a Clear Resource Lifecycle

`java.net.http.HttpClient` is Java's standard HTTP client, introduced in Java 11. In Java 21, `HttpClient` implements `AutoCloseable` and adds shutdown operations such as `close()`, `shutdown()`, and `awaitTermination(Duration)`. This allows applications to explicitly control when to stop accepting new requests and release client resources when a service terminates.

In this lab, you build a client wrapper shared across many requests, configure timeouts, handle synchronous and asynchronous responses, download streaming responses, and shut down resources in the proper order. The focus is on the lifecycle of `HttpClient` and response bodies: creating the client for the service's lifecycle, reusing the connection pool, closing received streams, and waiting for in-flight requests to complete before the application stops.

## Lab Objectives

After this lesson, you will be able to:

- Create and reuse a single `HttpClient` across multiple requests.
- Explain why you should not create a new client per request.
- Manage `HttpClient` with `try-with-resources` or service lifecycle hooks.
- Distinguish connect timeout from request timeout.
- Read status codes and response bodies synchronously or asynchronously.
- Close `InputStream`/`Stream` instances returned by streaming body handlers.
- Shut down the client in an orderly manner and await completion of operations.
- Distinguish `shutdown()`, `awaitTermination()`, `shutdownNow()`, and `close()`.
- Prevent unread response bodies from stalling shutdown.
- Write tests verifying success, HTTP errors, timeouts, and cleanup.

## 1. Understanding HttpClient Lifecycle in Java 21

An `HttpClient` is created via `HttpClient.newBuilder().build()` or `HttpClient.newHttpClient()`. Once built, the client is immutable and can send many requests. It typically manages its own connection pool for reusing connections; pools are generally not shared across separate `HttpClient` instances.

Therefore, creating a client for every API call forfeits connection reuse, increases managed resources, and complicates shutdown. In server applications, create the client for the service's lifecycle or per connection configuration group (e.g., sharing proxy, SSL context, and authentication policy), then reuse it across concurrent requests.

Java 21 adds the following lifecycle methods:

| API | Role |
|---|---|
| `shutdown()` | Stops accepting new requests; already-submitted requests are allowed to finish. Does not wait for completion. |
| `awaitTermination(Duration)` | Waits for submitted operations to complete after shutdown; returns `true` if terminated, `false` if the wait times out. |
| `isTerminated()` | Checks whether the client has completed all operations after shutdown. |
| `shutdownNow()` | Attempts to stop running operations immediately; does not guarantee all operations will terminate. |
| `close()` | Performs an orderly shutdown and waits for submitted operations to finish. |

These lifecycle methods were added in Java 21. Examples in this lab use current Java 21 APIs without relying on thread tricks to keep clients alive or waiting for garbage collection to reclaim resources.

These lifecycle descriptions apply to the JDK's built-in implementation created via `HttpClient.newHttpClient()` or `HttpClient.newBuilder()`. `HttpClient` is an abstract class; custom implementations may inherit default lifecycle methods that do not perform actual shutdown and must provide their own behavior if they manage resources.

### 1.1. Appropriate Lifecycle

```mermaid
flowchart TD
    A[Service startup] --> B[Create HttpClient once]
    B --> C[Receive and send many requests]
    C --> D{Application stopping?}
    D -- No --> C
    D -- Yes --> E[Stop accepting new requests]
    E --> F[Close, consume, or cancel streaming bodies]
    F --> G[Await in-flight requests to finish]
    G --> H[HttpClient.close]
    H --> I[Service exits]
```

In short-lived programs like command-line tools, `try-with-resources` can wrap the entire run. In long-lived web servers or workers, the client is usually a singleton dependency of the service; the container or application lifecycle hook is responsible for calling `close()` on shutdown. Never put `try (HttpClient ...)` inside every request-handling method.

## 2. Creating a Client and Sending Synchronous Requests

Start with a simple API returning JSON as a `String`. This example omits JSON libraries to stay focused on the HTTP lifecycle.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Objects;

public final class CatalogApi implements AutoCloseable {
    private final HttpClient httpClient;
    private final URI productsUri;

    public CatalogApi(URI productsUri) {
        this.productsUri = Objects.requireNonNull(productsUri);
        this.httpClient = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NORMAL)
            .version(HttpClient.Version.HTTP_2)
            .build();
    }

    public String listProducts() throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder(productsUri)
            .timeout(Duration.ofSeconds(8))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = httpClient.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        if (response.statusCode() < 200 || response.statusCode() >= 300) {
            throw new IOException("Catalog API returned HTTP " + response.statusCode());
        }

        return response.body();
    }

    @Override
    public void close() {
        httpClient.close();
    }
}
```

Key points to note:

- `HttpClient` is created once in the constructor and reused across all calls to `listProducts()`.
- `connectTimeout` bounds establishing a new connection. If an existing connection is reused, this timeout does not apply to that request.
- `HttpRequest.timeout` sets a deadline for the request; if the response is not received within the timeout, the operation may fail with `HttpTimeoutException`.
- `BodyHandlers.ofString(UTF_8)` reads the body into a `String` before `send()` returns. With this body type, callers do not receive a stream they must close.
- HTTP 4xx/5xx status codes do not automatically make `send()` throw an exception. The application must inspect `statusCode()` per the API contract.
- `close()` closes the client when the owner of `CatalogApi` shuts down.

`HTTP_2` is the preferred protocol, not a guarantee that every connection will use HTTP/2. Negotiation, proxies, and servers may cause requests to use HTTP/1.1.

### 2.1. Usage in a Command-Line Application

```java
import java.net.URI;

public class Main {
    public static void main(String[] args) throws Exception {
        URI endpoint = URI.create("https://api.example.com/v1/products");

        try (CatalogApi catalog = new CatalogApi(endpoint)) {
            System.out.println(catalog.listProducts());
        }
    }
}
```

Upon exiting the block, `close()` is called. In a server application, create `CatalogApi` at startup and close it in a shutdown hook or framework lifecycle callback. Creating an instance per incoming server HTTP request repeatedly constructs clients/connection pools and defeats connection reuse.

## 3. Distinguishing Connect Timeout and Request Timeout

These two timeouts protect two distinct phases:

| Timeout | Where Configured | What It Bounds |
|---|---|---|
| Connect timeout | `HttpClient.Builder.connectTimeout(...)` | Time to establish a new connection to the server |
| Request timeout | `HttpRequest.Builder.timeout(...)` | Time to wait for the request's response per API contract |

Example:

```java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .build();

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://api.example.com/health"))
    .timeout(Duration.ofSeconds(5))
    .GET()
    .build();
```

Connect timeout applies only when a new connection must be established. Request timeout is the time limit to receive the response under `HttpRequest`'s contract. If no request timeout is configured, `HttpRequest` enforces no explicit time limit. For streaming handlers like `ofInputStream()`, the response may be returned to the caller as soon as the stream is ready; the time the caller spends reading the stream must be managed separately with deadlines, size limits, and appropriate close/cancel policies.

Do not set timeouts overly low just to fail fast. Base them on SLOs, dependency latencies, retry policies, and overall business deadlines. Retrying a timed-out request can amplify downstream load; cap retry attempts and use appropriate backoff.

## 4. Managing Streaming Response Bodies

`BodyHandlers.ofString()` fits small or medium responses because the entire body is buffered in memory. For large files or incremental processing, streaming handlers can be used—in which case the caller must manage body resources.

### 4.1. `BodyHandlers.ofInputStream()`

Example downloading a response to a file:

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;

static long download(
        HttpClient client,
        URI uri,
        Path destination
) throws IOException, InterruptedException {
    HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(30))
        .GET()
        .build();

    HttpResponse<InputStream> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofInputStream()
    );

    try (InputStream body = response.body()) {
        if (response.statusCode() < 200 || response.statusCode() >= 300) {
            throw new IOException("Download failed with HTTP " + response.statusCode());
        }

        try (OutputStream output = Files.newOutputStream(destination)) {
            return body.transferTo(output);
        }
    }
}
```

`InputStream` is closed on every branch, including unsuccessful status codes or file write errors. `transferTo()` reads until the end of the stream and returns the number of bytes transferred. For untrusted data, bound file/response size according to application requirements instead of allowing unbounded downloads by default.

If keeping the connection for reuse is unnecessary, closing the stream early still releases body resources. However, when a body is not fully read, the implementation may have to cancel the remainder or close the connection; reuse efficiency depends on protocol and implementation.

### 4.2. `BodyHandlers.ofLines()`

`ofLines()` returns a `Stream<String>`. This stream must be closed:

```java
HttpResponse<Stream<String>> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofLines()
);

try (Stream<String> lines = response.body()) {
    lines.limit(100).forEach(System.out::println);
}
```

Even when processing only the first 100 lines, close the stream. Stopping mid-stream without closing can leave the body and request open.

### 4.3. `BodyHandlers.ofPublisher()` and Custom Subscribers

Publisher/subscriber uses Reactive Streams Flow. A subscriber must demand data via `Subscription.request(n)` or cancel via `Subscription.cancel()`. A custom `BodySubscriber` that neither demands data through `onComplete`/`onError` nor cancels can stall body delivery.

Use publisher/subscriber only when the application genuinely needs backpressure or streaming processing. If you just need to read a small complete response, `ofString()` is simpler and carries fewer lifecycle risks.

### 4.4. Which Handlers Require the Caller to Close the Body?

| Body Handler | Result Type | Lifecycle Responsibility |
|---|---|---|
| `ofString()` | `String` | Body is read by the handler before the response completes |
| `ofByteArray()` | `byte[]` | Body is materialized in memory |
| `ofFile(path)` | `Path` | Handler writes the file and finishes writing before returning the response |
| `ofInputStream()` | `InputStream` | Caller must read to EOF or close the stream |
| `ofLines()` | `Stream<String>` | Caller must close the stream |
| `ofPublisher()` | `Flow.Publisher<List<ByteBuffer>>` | Subscriber must request data or cancel the subscription |
| Custom `BodySubscriber` | Application-defined | Must honor signals, backpressure, and cancellation contracts |

This is especially important during shutdown: a request may not be considered complete while a streaming body is still awaiting consumption.

## 5. Sending Asynchronous Requests

`sendAsync()` returns a `CompletableFuture<HttpResponse<T>>`. The future completes once the response body has been processed according to the selected `BodyHandler`. With `ofString()`, the caller can process the result once the body is materialized.

```java
CompletableFuture<HttpResponse<String>> future = client.sendAsync(
    request,
    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
);

future.thenApply(HttpResponse::body)
    .thenAccept(body -> logger.info("Received {} characters", body.length()))
    .exceptionally(failure -> {
        logger.error("HTTP request failed", failure);
        return null;
    });
```

Do not call `get()` or `join()` immediately after `sendAsync()` if your goal is asynchronous processing. Calling `join()` right away blocks the current thread and loses most benefits of asynchronous composition.

### 5.1. Awaiting Asynchronous Requests Before Closing the Client

A service can track the futures it creates and stop accepting new work prior to shutdown. Simple example:

```java
List<CompletableFuture<HttpResponse<String>>> pending = new ArrayList<>();

pending.add(client.sendAsync(requestA, HttpResponse.BodyHandlers.ofString()));
pending.add(client.sendAsync(requestB, HttpResponse.BodyHandlers.ofString()));

CompletableFuture.allOf(pending.toArray(CompletableFuture[]::new)).join();
```

In a real service, manage the collection of operations over the lifecycle and do not let the pending collection grow unboundedly. Remove futures upon completion or use an appropriate in-flight request tracking mechanism.

### 5.2. Cancelling a Future Does Not Guarantee the Server Has Not Processed the Request

```java
future.cancel(true);
```

With the JDK's default implementation, cancelling the future may attempt to cancel the HTTP exchange to release resources. However, there is no guarantee the request has not already been sent or that the server has not begun processing it. If the request reached the server, client-side cancellation does not automatically roll back business effects.

Therefore, combine cancellation with idempotency keys, timeouts, retry policies, and proper API design. Never treat `cancel(true)` as a guarantee that a remote transaction was aborted.

## 6. Closing HttpClient in the Proper Order

For the built-in JDK `HttpClient` created via `newHttpClient()` or `newBuilder()`, Java 21 provides a clear lifecycle.

### 6.1. `close()` for Standard Shutdown

```java
try (HttpClient client = HttpClient.newHttpClient()) {
    HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString()
    );
    System.out.println(response.statusCode());
}
```

`close()` initiates an orderly shutdown: requests already submitted via `send()` or `sendAsync()` are allowed to complete, new requests are rejected, and the method waits for operations to finish. If the thread calling `close()` is interrupted while waiting, the client may attempt `shutdownNow()`, continue waiting for running operations, and preserve the interrupt status before returning.

In a server application, call `close()` after the application has stopped accepting new requests and allowed active handlers to complete. Closing the client too early while other components still submit requests causes new requests to be rejected.

### 6.2. `shutdown()` and `awaitTermination()` When a Wait Timeout Is Needed

If you want explicit control over wait duration, split it into two steps:

```java
client.shutdown();

try {
    boolean finished = client.awaitTermination(Duration.ofSeconds(10));
    if (!finished) {
        client.shutdownNow();
        boolean stopped = client.awaitTermination(Duration.ofSeconds(5));
        if (!stopped) {
            logger.warn("HttpClient operations are still terminating");
        }
    }
} catch (InterruptedException interrupted) {
    client.shutdownNow();
    Thread.currentThread().interrupt();
}
```

`shutdown()` does not wait for requests to finish. `awaitTermination()` is meaningful only after `shutdown` or `shutdownNow` has been called. If the wait times out, it returns `false`; that does not automatically stop remaining operations.

`shutdownNow()` is only a best-effort emergency stop. The API does not guarantee that all running operations will terminate or that all waiting threads will be notified. Use it as an escalation step after graceful shutdown, not as the default shutdown path.

In many applications, `close()` is the simplest choice. Use separate `shutdown`/`awaitTermination` when the application needs a time-bounded drain procedure and an explicit policy when that deadline expires.

### 6.3. Streaming Bodies Must Be Released Before Awaiting Shutdown

The JDK 21 API explicitly notes that failing to close, cancel, or read streams to completion can prevent requests from completing and stall an orderly shutdown. Before calling `close()`:

- Ensure every `InputStream` from `ofInputStream()` is closed.
- Ensure every `Stream<String>` from `ofLines()` is closed.
- Ensure publisher subscriptions have requested enough data or been cancelled.
- Ensure custom subscribers handle completion/error or cancellation properly.
- Stop creating new requests and handle pending futures according to service policy.

Do not store a streaming stream in a global field and forget its lifecycle. If you must return a stream to a caller, the API contract must specify who owns and closes the stream.

## 7. Who Owns the HttpClient and Executor?

A critical rule in multi-component applications is identifying resource ownership:

- The component that creates `HttpClient` is responsible for calling `close()` when the client is no longer needed.
- Components using a shared client must not close it after each request.
- If you pass an application-managed `Executor` to `HttpClient.Builder.executor(...)`, manage the executor's lifecycle through its owner. The builder API accepts an `Executor`; do not assume closing the client relieves the application of shutting down an `ExecutorService` it created.
- If an executor is shared across other components, shut it down only after all owners and consumers have finished.

Example when the application owns both the client and the executor:

```java
ExecutorService executor = Executors.newFixedThreadPool(4);
HttpClient client = HttpClient.newBuilder()
    .executor(executor)
    .build();

try {
    // Send and process application requests.
} finally {
    client.close();
    executor.shutdown();
    try {
        if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
            executor.shutdownNow();
        }
    } catch (InterruptedException interrupted) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
```

This example assumes the application owns the executor and no other component uses it. If the executor is shared, manage its lifecycle at the shared owner level rather than closing it inside an HTTP component.

You do not need to configure a custom executor just to use `sendAsync()`. `HttpClient` uses a default executor when none is explicitly provided to the builder. Supply a custom executor only when you have specific scheduling, isolation, or application-runtime integration needs.

## 8. Lab: Building CatalogApi with an Explicit Lifecycle

### 8.1. Requirements

Create a `CatalogApi` component with the following requirements:

1. Create only one `HttpClient` in the constructor.
2. Configure connect timeout and request timeout separately.
3. Provide a GET method returning `String` and checking the status code.
4. Provide a download method using `ofInputStream()` that always closes the stream.
5. Provide an asynchronous request method.
6. Implement `AutoCloseable` and close the client as part of the component's lifecycle.
7. Do not create or close the client per method call.

### 8.2. Suggested Structure

```text
src/
  main/java/example/http/
    CatalogApi.java
    Main.java
  test/java/example/http/
    CatalogApiTest.java
```

### 8.3. Starter Code for the Component

```java
public final class CatalogApi implements AutoCloseable {
    private final HttpClient client;
    private final URI baseUri;

    public CatalogApi(URI baseUri) {
        this.baseUri = Objects.requireNonNull(baseUri);
        this.client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NORMAL)
            .build();
    }

    public HttpResponse<String> get(
            String path,
            Duration timeout
    ) throws IOException, InterruptedException {
        URI uri = baseUri.resolve(path);
        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(timeout)
            .header("Accept", "application/json")
            .GET()
            .build();

        return client.send(request, HttpResponse.BodyHandlers.ofString());
    }

    public CompletableFuture<HttpResponse<String>> getAsync(
            String path,
            Duration timeout
    ) {
        URI uri = baseUri.resolve(path);
        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(timeout)
            .header("Accept", "application/json")
            .GET()
            .build();

        return client.sendAsync(request, HttpResponse.BodyHandlers.ofString());
    }

    @Override
    public void close() {
        client.close();
    }
}
```

The starter code intentionally returns `HttpResponse<String>` so the caller decides how to classify status codes. In production applications, you can replace this with a domain result or specific exception while maintaining clear status- and body-handling contracts.

`baseUri.resolve(path)` works well for application-controlled paths. If `path` includes user-supplied data, properly URI-encode each path segment and query parameter and validate the origin so requests cannot be redirected to unintended hosts.

### 8.4. Download with Cleanup Exercise

Add a `download(String path, Path destination)` method:

- Build an `HttpRequest` with a request timeout.
- Use `BodyHandlers.ofInputStream()`.
- Open the stream with try-with-resources.
- Check the status code inside the stream-managed block.
- Write the file and close both input and output streams.
- Clean up the destination file if the request fails partway through (e.g., delete a temporary file and move to the final path only upon completion).

Do not write directly to the final destination file if the application cannot tolerate partially downloaded files. A safer pattern is writing to a temporary file on the same filesystem, verifying completion, and then moving it to the final location.

### 8.5. Shutdown Exercise

Write a test or demo following this sequence:

1. Create `CatalogApi`.
2. Send two asynchronous requests.
3. Stop accepting new requests.
4. Await future completion or apply deadline-based cancellation.
5. Close any received streaming bodies.
6. Call `close()`.
7. Verify the application exits cleanly with no abandoned requests or bodies.

## 9. Testing with a Stub HTTP Server

You do not need external APIs to test lifecycle behavior. Use `com.sun.net.httpserver.HttpServer` in tests—or an equivalent local HTTP server—to create endpoints with deterministic behavior.

Create these endpoints:

| Endpoint | Behavior | Test Purpose |
|---|---|---|
| `/ok` | Returns 200 with a small body | Happy path |
| `/error` | Returns 503 with a body | Verify status/error handling |
| `/slow` | Delays the response | Verify request timeout |
| `/large` | Streams a large body in chunks | Verify streaming and cleanup |
| `/never-complete` | Keeps response open for a bounded period | Verify shutdown/drain and cancellation |

### 9.1. Success and HTTP Error Test

- Call `/ok` and verify status and body.
- Call `/error` and verify the component classifies HTTP 503 per contract.
- Verify HTTP 503 is not confused with a network `IOException`.

### 9.2. Timeout Test

- Configure a request timeout shorter than `/slow`'s delay.
- Verify the future or `send()` fails with the expected timeout exception.
- Verify a subsequent request can still use the client if the client has not been shut down.

### 9.3. Streaming Cleanup Test

- Call `/large` using `ofInputStream()`.
- Read the stream completely or close it early inside try-with-resources.
- Call shutdown/close after the body has been released.
- Repeat the test multiple times to catch resource leaks or stalled shutdowns.

### 9.4. Shared-Client Multi-Request Test

- Send multiple requests to the same server using one `HttpClient`.
- Compare against creating a new client per request.
- Observe connection reuse via server logs or appropriate network tools.
- Do not draw conclusions from a single run's timing alone; warm-up and connection setup affect measurements.

## 10. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Creating `HttpClient` in every method | Fails to reuse connection pool; increases resources | Create for the service lifecycle and reuse |
| Closing the client after every request | Subsequent requests cannot use that client | Close only when the owner shuts down |
| Omitting request timeout | Requests can wait unexpectedly long | Configure timeout per SLO/deadline |
| Assuming `connectTimeout` covers the whole request | Leaves response wait unbounded | Configure `HttpRequest.timeout()` separately |
| Assuming HTTP 500 throws an exception automatically | Status error handling gets skipped | Inspect `statusCode()` |
| Using `ofInputStream()` without closing the stream | Requests stay incomplete, hold resources, and stall shutdown | Read to completion or close the stream |
| Using `ofLines()` without closing the Stream | Streaming body continues holding resources | Use try-with-resources |
| Calling `shutdown()` and assuming termination | Old requests may still be running | Use `awaitTermination()` or `close()` |
| Using `shutdownNow()` for normal closing | Operations stop abruptly with no termination guarantee | Prefer orderly shutdown |
| Closing the client before stopping incoming requests | New requests get rejected | Drain the service first, then close the client |
| Failing to manage a custom executor | Thread pools may outlive the service lifecycle | Manage the executor under its own owner |

## 11. Code Review Checklist

- `HttpClient` is created for the service lifecycle, not per request.
- Proxy, SSL context, redirects, and protocol version are configured intentionally.
- Connect timeout and request timeout are distinguished.
- Status codes are validated according to the API contract.
- Large response bodies are not buffered fully into memory unnecessarily.
- `InputStream`, `Stream`, and publisher subscriptions are closed/consumed/cancelled.
- Asynchronous futures are tracked and handle errors/cancellation.
- New requests stop being accepted before shutting down the client.
- Use `close()` for orderly shutdown, or `shutdown()` + `awaitTermination()` when a deadline is required.
- `shutdownNow()` is used only as controlled escalation.
- Application-created executors have explicit ownership and lifecycle.
- Tests include a local HTTP server covering success, errors, timeouts, streaming, and shutdown.
- Authorization headers, cookies, and sensitive data are never logged.

## 12. Design Principles

- Use one immutable `HttpClient` per connection configuration group and reuse it.
- Bind the client lifecycle to the service/application owner.
- Use `try-with-resources` for short-lived clients and `close()` in lifecycle hooks for long-running services.
- Use `close()` to wait for orderly shutdown; use `shutdownNow()` only for escalation.
- Close or consume every streaming response body before awaiting shutdown completion.
- Manage application-owned `ExecutorService` lifecycles independently of the client lifecycle.
- Configure timeouts, response size limits, retries, and cancellation according to business contracts.
- Test lifecycle behavior with a deterministic local server rather than external services.

A well-integrated `HttpClient` does more than send successful requests. It also has clear ownership, reuses connections, bounds wait times, releases response bodies, and shuts down in a testable sequence. The lifecycle APIs introduced in Java 21 let applications fulfill those responsibilities directly.

## References

- [Java SE 21 API — `HttpClient`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): `AutoCloseable`, connection pools, `send`/`sendAsync`, shutdown, and close.
- [Java SE 21 API — `HttpClient.Builder`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): connect timeout, executor, redirects, protocol version, and client configuration.
- [Java SE 21 API — `HttpRequest.Builder`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): request timeout, method, headers, and URI.
- [Java SE 21 API — `HttpResponse.BodyHandlers`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): body handlers for string, byte array, file, stream, lines, and publisher.
- [Java SE 21 API — `HttpResponse.BodySubscribers`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html): body subscribers and streaming response body handling.
- [Java SE 21 API — `ExecutorService`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html): lifecycle and shutdown of application-managed executors.
