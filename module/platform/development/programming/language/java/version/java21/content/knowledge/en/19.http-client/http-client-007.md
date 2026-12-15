# Timeouts, Interruption, and Canceling HTTP Requests

Java 21 `HttpClient` provides several mechanisms to bound wait times and stop HTTP work. It is important to distinguish connection-establishment timeout, per-request timeout, interruption of the thread calling `send()`, and cancellation of the `CompletableFuture` returned from `sendAsync()`.

These mechanisms operate at different layers. Timeouts limit how long the client waits; interruption signals a synchronous operation that the calling thread has been interrupted; cancellation asks the client to stop processing an asynchronous exchange. None of these mechanisms guarantees that the server has not received or executed the request.

## 1. Four Concepts to Distinguish

| Mechanism | Scope | Common API | Observable Outcome |
|---|---|---|---|
| Connect timeout | Establishing a new connection to the server | `HttpClient.Builder.connectTimeout(Duration)` | `HttpConnectTimeoutException` if connection does not succeed in time |
| Request timeout | Time to complete a single request | `HttpRequest.Builder.timeout(Duration)` | `HttpTimeoutException` if the request exceeds the deadline |
| Interruption | Thread executing a synchronous operation or waiting | `HttpClient.send(...)`, `Future.get()` | `InterruptedException` at an interruptible operation |
| Cancellation | An asynchronous HTTP task | `CompletableFuture.cancel(...)` from `sendAsync(...)` | Future enters the cancelled state; `get()` throws `CancellationException` |

A timeout is not the same as caller-initiated cancellation. Interrupting a thread waiting on a `CompletableFuture` also does not automatically mean the underlying HTTP request has been canceled.

## 2. Connect Timeout: Bounding Connection Establishment Time

`HttpClient.Builder.connectTimeout(Duration)` configures the maximum time the client waits to establish a new connection. If not configured, the client applies no separate connect timeout.

```java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .build();
```

Connect timeout applies only to creating a new connection. If the client can reuse an already-established connection, the connect timeout does not apply to that request.

When a connection cannot be established within the deadline, the operation may fail with `HttpConnectTimeoutException`. This class extends `HttpTimeoutException`, so it can be caught separately to distinguish connection failures from general request timeouts.

## 3. Request Timeout: Bounding Time for Each Request

`HttpRequest.Builder.timeout(Duration)` sets a deadline for a specific request. If the request does not finish within the deadline, the client reports `HttpTimeoutException`.

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.time.Duration;

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/orders/42"))
        .timeout(Duration.ofSeconds(8))
        .GET()
        .build();
```

Request timeout belongs to `HttpRequest`, so each request can set a deadline suited to its business operation. If `timeout(...)` is not called, the request has no per-request timeout and may wait indefinitely.

The duration must be a positive `Duration`; invalid values are rejected when building the request. Do not use very short timeouts merely to mask a slow service or misconfigured networking.

## 4. Combining Connect Timeout and Request Timeout

Connect timeout and request timeout address two distinct bounds. Both can be configured on the same client and request:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/products"))
        .timeout(Duration.ofSeconds(7))
        .GET()
        .build();
```

In this example, the client bounds new connection creation at 2 seconds; the request has a 7-second deadline for the overall request processing according to the `HttpRequest.timeout` contract. Connect timeout is not an extra window added on top of request timeout.

`HttpClient` can be reused for multiple requests. Connect timeout is a client configuration; request timeout is set individually per request. Choose values based on SLAs, network latency, response size, and acceptable processing time.

## 5. Handling Timeouts When Calling Synchronous `send()`

`HttpClient.send(request, bodyHandler)` executes the request synchronously. The calling thread waits until the response has been processed according to `BodyHandler`, or the operation fails.

```java
import java.io.IOException;
import java.net.http.HttpClient;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;

static HttpResponse<String> fetch(
        HttpClient client, HttpRequest request)
        throws IOException {
    try {
        return client.send(request, HttpResponse.BodyHandlers.ofString());
    } catch (HttpConnectTimeoutException e) {
        throw new IOException("Could not connect to the HTTP server in time", e);
    } catch (HttpTimeoutException e) {
        throw new IOException("HTTP request exceeded its timeout", e);
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw new IOException("HTTP request was interrupted", e);
    }
}
```

`HttpConnectTimeoutException` is caught before `HttpTimeoutException` because it is a subclass. `InterruptedException` indicates the calling thread was interrupted while waiting on the synchronous operation; if you do not propagate the exception to the caller and instead convert it to another error, restore the interrupt status with `Thread.currentThread().interrupt()`.

When `send()` is interrupted, sending the request is canceled on the client side according to the API contract. However, if the request was already sent to the server, the server may still have received or be processing it.

## 6. Using `sendAsync()` and Handling Asynchronous Errors

`HttpClient.sendAsync()` returns a `CompletableFuture<HttpResponse<T>>`. The caller can continue other work and handle the response or exception when the future completes.

```java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

CompletableFuture<HttpResponse<String>> responseFuture =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString());

responseFuture.whenComplete((response, error) -> {
    if (error != null) {
        System.err.println("HTTP exchange failed: " + error);
        return;
    }

    System.out.println("HTTP status: " + response.statusCode());
});
```

When the request has `timeout(...)`, the future completes exceptionally if the request exceeds its deadline. With `whenComplete`, the error may appear wrapped in a `CompletionException`; inspect the cause chain to identify `HttpTimeoutException` or `HttpConnectTimeoutException`.

Example of waiting for the result with `get()` and classifying errors:

```java
import java.net.http.HttpTimeoutException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;

try {
    HttpResponse<String> response = responseFuture.get();
    System.out.println(response.statusCode());
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Waiting for HTTP response was interrupted", e);
} catch (ExecutionException e) {
    Throwable cause = e.getCause();
    if (cause instanceof HttpTimeoutException timeout) {
        throw new IllegalStateException("HTTP request timed out", timeout);
    }
    throw new IllegalStateException("HTTP request failed", cause);
}
```

`Future.get()` can be interrupted while the calling thread is waiting. When that happens, `get()` throws `InterruptedException`; ceasing to wait does not automatically cancel `responseFuture` or the HTTP request. If you want to request cancellation of the exchange, explicitly call `cancel(...)` on the future.

## 7. Canceling Asynchronous Requests with `cancel()`

The future returned by `sendAsync()` can be canceled with `cancel(boolean mayInterruptIfRunning)`:

```java
CompletableFuture<HttpResponse<String>> responseFuture =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString());

// When the business operation no longer needs the response:
boolean accepted = responseFuture.cancel(true);
System.out.println("Cancellation accepted: " + accepted);
```

When cancellation is accepted, the future enters the cancelled state. Operations waiting for the result with `get()` will throw `CancellationException`; dependent stages may complete according to `CompletableFuture` rules.

For `HttpClient`, cancellation asks the client to cancel processing of the ongoing request, though cancellation may not be instantaneous. The request may already have been sent or the server may already have begun processing before the client receives the cancel request. The `mayInterruptIfRunning` parameter is not a guarantee that the server is interrupted or server-side work stops.

Do not use `cancel(true)` as a business rollback mechanism. If a request can produce side effects, the server must provide idempotency, status checking, or a dedicated business cancellation API.

## 8. Distinguishing Timeout, Interruption, and Cancellation

| Scenario | What Happens | What to Do |
|---|---|---|
| New connection cannot be established in time | `HttpConnectTimeoutException` | Check DNS, network, endpoint, and connect timeout |
| Request exceeds deadline | `HttpTimeoutException` | Evaluate SLA, server latency, and request timeout |
| Thread calling `send()` is interrupted | `InterruptedException`; synchronous operation is canceled on the client side | Propagate or restore interrupt status |
| Thread calling `responseFuture.get()` is interrupted | `get()` stops waiting and throws `InterruptedException` | Decide separately whether `responseFuture.cancel(...)` is needed |
| Caller invokes `responseFuture.cancel(...)` | Future transitions to cancelled if the request is accepted | Handle `CancellationException`; do not assume the server stopped |

A timeout is a time limit configured by the request/client. Interruption is a signal targeted at a thread. Cancellation is a future state transition and a client-side request to stop the exchange. They may occur close together, but they do not substitute for one another.

## 9. Timeouts and Retries: Avoiding Duplicate Side-Effecting Requests

When a timeout occurs, the client may not know whether the server received the request. For example, the client sends a command to create an order, the server processes it successfully, but the response is delayed or lost. If the client times out and retries, it could create two orders.

Before retrying, consider:

- Whether the request is idempotent under both the HTTP contract and business semantics.
- Whether the server supports an idempotency key or request identifier to detect duplicate submissions.
- Whether the error is a connection timeout, response timeout, transient error, or non-retryable business error.
- Retry count, exponential backoff, jitter, and the total deadline of the entire operation.
- Whether the request body can be safely resent; a publisher or stream might not be reusable.

For write operations, design server-side idempotency before enabling automatic retries. Do not retry indefinitely and do not stack per-attempt timeouts in a way that exceeds the business deadline.

## 10. Designing Deadlines by Business Operation

An HTTP request often sits inside a larger multi-step operation: fetching a token, calling one or more endpoints, transforming data, and writing results. If each step has an overly long independent timeout, the total time can exceed the SLA of the outer request.

Establish an overall deadline at the business layer, then allocate the remaining time to each HTTP call. Each `HttpRequest` can be built with a corresponding timeout. Once the deadline has elapsed, stop sending further requests that no longer have value; if a request is running asynchronously, consider canceling its future and handling the possibility that the server already received the request.

Do not apply one single timeout to all endpoints. Fast internal APIs, external services, large uploads, and report downloads have different characteristics; timeouts should be grounded in operational metrics and product requirements.

## 11. Notes on Using Virtual Threads

`HttpClient.send()` is a synchronous API and can be called from virtual threads. When a thread must wait on a supported blocking operation, the JVM can unmount the virtual thread from its carrier; there is no need to switch to `sendAsync()` solely because the application uses virtual threads.

`sendAsync()` is useful when the application wants to compose multiple operations with `CompletableFuture`, build asynchronous pipelines, or avoid holding a calling thread waiting for a result. Choose synchronous or asynchronous based on application structure, error handling, and work-lifecycle management.

Do not use the number of virtual threads to limit request rate to external services. If concurrency limits or quotas are needed, use a semaphore, rate limiter, or appropriate throttling mechanism; timeouts and cancellation do not replace load limiting.

## 12. Implementation Principles

1. Use `connectTimeout` to bound establishing new connections.
2. Use `HttpRequest.timeout` to set a deadline per request.
3. Classify `HttpConnectTimeoutException` before `HttpTimeoutException` if different reporting is needed.
4. With `send()`, handle `InterruptedException` properly and never swallow interrupts.
5. With `sendAsync()`, distinguish future completion errors, waiting-thread interruption, and explicit cancellation.
6. Do not assume timeout or cancellation undoes side effects that have already occurred on the server.
7. Only retry when both the request and business rules permit; use idempotency keys for writes needing protection against duplicate submission.
8. Design timeouts around deadlines/SLAs and measure actual latency.

## 13. Compiling with Java 21

`HttpClient`, `HttpRequest`, `HttpResponse`, `HttpTimeoutException`, and `CompletableFuture` are finalized APIs in Java 21. The examples do not require enabling Preview features.

```bash
javac --release 21 -d out src/HttpTimeoutDemo.java
java -cp out HttpTimeoutDemo
```

Set the compiler release or toolchain to Java 21 to verify syntax and target APIs. The actual runtime is still determined by the `java` command or deployment configuration.

## 14. References

- [Java SE 21 API — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 21 API — HttpClient.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.Builder.html)
- [Java SE 21 API — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html)
- [Java SE 21 API — HttpTimeoutException](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpTimeoutException.html)
- [Java SE 21 API — HttpConnectTimeoutException](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpConnectTimeoutException.html)
- [Java SE 21 API — CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
