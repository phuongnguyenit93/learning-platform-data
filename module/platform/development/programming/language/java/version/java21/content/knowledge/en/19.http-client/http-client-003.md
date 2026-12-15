# `close` and Waiting for Submitted Requests to Complete

Starting in Java 21, `java.net.http.HttpClient` implements `AutoCloseable` and provides lifecycle management methods such as `shutdown()`, `shutdownNow()`, `awaitTermination(Duration)`, `isTerminated()`, and `close()`. This lets an application proactively terminate an HTTP client when it no longer needs to send requests, while deciding whether to wait for already-submitted requests to finish.

`close()` performs an **orderly shutdown**: the client stops accepting new requests, lets requests already submitted via `send` or `sendAsync` run to completion, and then waits for the client to terminate. This does not mean every response body is automatically consumed. If the application receives a streaming body without reading it to completion, closing the stream, or canceling the subscription, the request may still be considered incomplete and cause `close()` to wait for a long time.

## 1. Why Does HttpClient Need an Explicit Lifecycle?

An `HttpClient` is not merely an object for creating requests. It holds shared configuration and typically manages a connection pool to reuse connections across multiple requests. Different clients generally do not share connection pools. Therefore, creating a new client for every request forfeits connection reuse benefits and can increase connection-setup overhead.

Typically, an application should use one client for an appropriate work scope or service lifecycle, send many requests through that client, and close the client when that usage scope ends. With Java 21, `close()` makes explicit when resources managed by the client should be reclaimed early.

The lifecycle methods of `HttpClient` were added in Java 21. When compiling and running an application on Java 21 or later, `HttpClient` can be used in try-with-resources:

```java
import java.net.http.HttpClient;

try (HttpClient client = HttpClient.newHttpClient()) {
    // Send requests belonging to the client's usage scope.
}
```

Upon exiting the `try` block, Java invokes `client.close()`. Because this call may wait for requests submitted within the client's scope to complete, an application-wide shared client should not be placed inside a per-request try-with-resources block.

## 2. What Does `close()` Do?

According to the Java 21 API, `HttpClient.close()`:

1. Initiates an orderly shutdown.
2. Does not accept new requests submitted via `send` or `sendAsync`.
3. Allows previously submitted requests to run to completion, including required background operations such as waiting for responses to be delivered.
4. Waits for all associated operations to complete and for the client to transition to the terminated state.

If the client is already terminated, calling `close()` again has no further effect. `close()` takes no timeout parameter and returns no completion status; it waits until the client terminates according to its contract.

A key detail is that a request is considered complete based on response body processing, not merely when response headers arrive. With a body handler that returns a fully buffered value such as `String` or `byte[]`, processing usually completes before the future or `send()` returns a result. With streaming bodies, the application must also consume or cancel the data stream.

## 3. Distinguishing `shutdown`, `shutdownNow`, `awaitTermination`, and `close`

Java 21 provides methods with different waiting and intervention semantics:

| Method | Effect | Does it wait? |
|---|---|---|
| `shutdown()` | Stops accepting new requests; lets submitted requests run to completion | No |
| `awaitTermination(duration)` | Waits for an already-shut-down client to terminate within a maximum duration | Yes; returns `true` if terminated, `false` if timed out |
| `isTerminated()` | Checks whether the client has finished all operations after shutdown | No |
| `shutdownNow()` | Attempts to begin an immediate shutdown; the implementation may try to interrupt running operations | Does not guarantee operations will stop |
| `close()` | Orderly shutdown and waits for operations to complete | Yes; no timeout |

`isTerminated()` can return `true` only after `shutdown()` or `shutdownNow()` has been called. Before shutdown begins, `false` does not indicate an error with the client; the client is simply still active.

### `shutdown()`: Stop Accepting New Work, Do Not Wait for Existing Work

`shutdown()` is the choice when you want to mark the client as no longer accepting new requests while continuing to let submitted requests proceed. The method returns immediately after initiating shutdown; it does not wait for requests to finish.

After shutdown, new `send` calls may fail with an `IOException`; `sendAsync` calls may complete exceptionally with an `IOException`. Therefore, stop dispatching new requests before or at the same time as initiating shutdown.

### `awaitTermination(Duration)`: Bounded Waiting

`awaitTermination` is meaningful only after shutdown has been requested. The method waits until one of the following occurs:

- All operations necessary for submitted requests complete and the client terminates.
- The supplied `Duration` elapses.
- The waiting thread is interrupted.

A `true` result means the client has terminated; `false` means the wait timed out before the client finished. If `Duration` is zero or negative, the method checks the current status without waiting.

### `shutdownNow()`: Best-Effort Emergency Stop Request

`shutdownNow()` attempts to initiate an immediate shutdown. The implementation may try to interrupt running operations, but the API does not guarantee those operations will terminate or that waiting threads will be notified. Consequently, `shutdownNow()` should not be treated as a reliable way to cancel every request instantaneously.

Canceling an HTTP exchange can affect connections or streams differently depending on HTTP/1.1 vs. HTTP/2. If you need to cancel a specific request, you can call `CompletableFuture.cancel(true)` on the future returned by `sendAsync`; this too is a cancellation attempt and does not guarantee the request was not sent to the server or that the server has not started processing it.

## 4. `close()` and try-with-resources

For a bounded group of requests, try-with-resources is a simple way to ensure the client closes after the requests in that scope complete:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class HttpClientScope {
    public static void main(String[] args) throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://example.com/"))
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        try (HttpClient client = HttpClient.newHttpClient()) {
            HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

            System.out.println("Status: " + response.statusCode());
            System.out.println(response.body());
        }
        // close() is called upon exiting the try block.
    }
}
```

`BodyHandlers.ofString()` reads the response body into a string before `send()` returns the response. When exiting the `try` block, no body stream from this example remains waiting for the application to consume.

For a client shared across multiple services or components, place the client lifecycle in a shared management scope and call `close()` when the application or service stops. Do not close the client right after one request if other components still need to use it.

## 5. Requests Submitted via `sendAsync` Are Still Waited On

`sendAsync()` returns a `CompletableFuture<HttpResponse<T>>` immediately to track the request being processed asynchronously. If the request was submitted before calling `shutdown()` or `close()`, the client will attempt to let that request run to completion under orderly shutdown.

Example:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

try (HttpClient client = HttpClient.newHttpClient()) {
    HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://example.com/"))
            .timeout(Duration.ofSeconds(15))
            .GET()
            .build();

    CompletableFuture<HttpResponse<String>> future = client.sendAsync(
            request, HttpResponse.BodyHandlers.ofString());

    // Exiting the try block calls close(). Submitted requests are waited on to complete.
    HttpResponse<String> response = future.join();
    System.out.println(response.statusCode());
}
```

In this example, `join()` waits for the future to complete before exiting the `try` block. `close()` then performs an orderly shutdown and waits for the client's remaining operations. In a real application there may be many futures; track them so you know which requests were submitted and can handle results or errors appropriately.

If you do not want to wait on each future sequentially, you can combine multiple futures with `CompletableFuture.allOf(...)`, wait for the group of tasks to finish, and then close the client. Whichever approach you choose, it is important not to submit new requests after shutdown has started.

## 6. Streaming Response Bodies Can Make `close()` Wait Indefinitely

This is the most important point to watch out for when using `HttpClient.close()`. A response may be returned before the entire body has been read, depending on the `BodyHandler`.

Common streaming body handlers:

| Body handler | Body type | What the application needs to do |
|---|---|---|
| `BodyHandlers.ofInputStream()` | `InputStream` | Read to the end or close the stream |
| `BodyHandlers.ofLines()` | `Stream<String>` | Consume to the end or close the stream |
| `BodyHandlers.ofPublisher()` | `Flow.Publisher<List<ByteBuffer>>` | Subscribe and request data, or cancel the subscription |
| Custom `BodySubscriber` | Application-defined | Continue requesting data until `onComplete`/`onError`, or cancel the subscription |

If an `InputStream` is received but neither read nor closed, the request may remain open. Similarly, if a subscriber neither requests more data nor cancels, body delivery may stall. In that case, orderly shutdown may not complete and `close()` continues waiting.

### Closing `InputStream` Properly

```java
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;

try (HttpClient client = HttpClient.newHttpClient()) {
    HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://example.com/archive.bin"))
            .GET()
            .build();

    HttpResponse<InputStream> response = client.send(
            request, HttpResponse.BodyHandlers.ofInputStream());

    try (InputStream body = response.body()) {
        Files.copy(body, Path.of("archive.bin"));
    }
}
```

The `InputStream` is closed before the client closes. If you do not need to save the content, you can read it to the end and discard the data; if you do not wish to continue receiving the body, close the stream to release resources.

### Closing `Stream<String>` from `ofLines()`

```java
HttpResponse<java.util.stream.Stream<String>> response = client.send(
        request, HttpResponse.BodyHandlers.ofLines());

try (var lines = response.body()) {
    lines.forEach(System.out::println);
}
```

Here, the `Stream` is tied to the response body and must be closed. Using try-with-resources ensures the stream closes even if processing a line throws an exception.

### With `ofPublisher()` or a Custom `BodySubscriber`

With a publisher, the subscriber must implement flow control properly: call `Subscription.request(n)` to receive further data and continue until `onComplete` or `onError` arrives. If you do not want to receive more data, call `Subscription.cancel()`. A custom `BodySubscriber` must likewise request data until completion or cancel the subscription; stopping halfway without doing either can cause shutdown to stall.

## 7. How Does `close()` Handle Interruption?

`HttpClient.close()` does not declare `throws InterruptedException`. Nevertheless, the internal wait can be interrupted.

Under the Java 21 contract, if the thread calling `close()` is interrupted while waiting, the implementation may attempt to stop operations by calling `shutdownNow()`. Afterward, `close()` continues waiting until executing operations complete. Before returning, the method restores the calling thread's interrupt status.

This means `close()` is not a bounded-timeout wait API. Even when the thread is interrupted, it may keep waiting for running operations to finish. If the application needs an explicit wait deadline, use `shutdown()` combined with `awaitTermination(Duration)` and decide the next step when the timeout elapses.

## 8. Timed Shutdown

A bounded client-stopping procedure can call `shutdown()` first, wait for a defined duration, and then try `shutdownNow()` if it has not completed:

```java
import java.net.http.HttpClient;
import java.time.Duration;

static void stopClient(HttpClient client) {
    client.shutdown();

    try {
        boolean terminated = client.awaitTermination(Duration.ofSeconds(10));

        if (!terminated) {
            client.shutdownNow();

            boolean stopped = client.awaitTermination(Duration.ofSeconds(5));
            if (!stopped) {
                System.err.println("HttpClient still has active operations");
            }
        }
    } catch (InterruptedException ex) {
        client.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
```

This example illustrates a bounded-wait strategy. `shutdownNow()` is only a stop attempt; if `awaitTermination` still returns `false`, the application must record that the client still has unfinished operations and handle it according to the system's shutdown policy. Calling `shutdownNow()` must not be treated as proof that every request was canceled.

If the thread executing `awaitTermination` is interrupted, the method throws `InterruptedException` and clears the interrupt status per Java rules. The example restores the status with `Thread.currentThread().interrupt()` after requesting an emergency shutdown.

## 9. Canceling One Request vs. Closing the Entire Client

`HttpClient.close()` manages the lifecycle of both the client and submitted requests. If you only want to cancel a single asynchronous request, you can cancel its corresponding future:

```java
CompletableFuture<HttpResponse<String>> future = client.sendAsync(
        request, HttpResponse.BodyHandlers.ofString());

// When this request is no longer needed:
future.cancel(true);
```

With the default JDK implementation, the future returned from `sendAsync` is cancelable. Calling `cancel(true)` on an incomplete future will attempt to cancel the HTTP exchange and release resources as soon as possible. However, there is no guarantee about the exact moment cancellation takes effect; the request may already have been sent and the server may already have begun processing it.

With HTTP/1.1, cancellation may cause the underlying connection to be closed abruptly. With HTTP/2, the stream may be reset. Therefore, cancellation does not replace idempotency, timeouts, or mechanisms for handling uncertain outcomes at the business layer.

## 10. Default Implementations and the JDK Built-In HttpClient

`HttpClient` is an abstract class. Clients created with `HttpClient.newHttpClient()` or `HttpClient.newBuilder().build()` use the JDK's default implementation. This implementation overrides `close`, `shutdown`, `shutdownNow`, `awaitTermination`, and `isTerminated` to provide best-effort behavior.

The lifecycle methods have default implementations in the abstract class with minimal behavior: `shutdown()` defaults to doing nothing, `shutdownNow()` defaults to calling `shutdown()`, `awaitTermination()` defaults to returning `true` after checking arguments, and `isTerminated()` defaults to returning `false`. If you build a custom subclass of `HttpClient`, you must override the lifecycle methods to provide proper behavior; do not assume the default implementations already manage resources for subclasses.

## 11. Choosing a Lifecycle Management Approach

| Scenario | Appropriate Approach |
|---|---|
| A finite group of requests, body fully buffered | `try (HttpClient client = ...)` |
| A shared client for the lifetime of the application | Keep the client in service/application scope; call `close()` at shutdown |
| Want to stop accepting new requests while waiting for old ones | `shutdown()` then `awaitTermination(...)` |
| Need a bounded wait | `shutdown()` + `awaitTermination(Duration)` |
| Need an emergency stop attempt | `shutdownNow()`, understanding it is best-effort |
| Only need to cancel one asynchronous request | `CompletableFuture.cancel(true)` on the request's future |
| Using a streaming response body | Read completely, close the stream, or cancel the subscription before waiting for the client to terminate |

## 12. Common Mistakes

- **Closing the client after each request when the client is shared:** subsequent requests cannot use a shut-down client, and connection pool reuse benefits are lost.
- **Thinking `shutdown()` waits for requests to complete:** this method only initiates an orderly shutdown and returns; use `awaitTermination` or `close` to wait.
- **Thinking `shutdownNow()` guarantees every request is canceled:** the API promises only best effort; operations may still continue.
- **Not closing `InputStream` from `ofInputStream()`:** the request may remain open and cause orderly shutdown to stall.
- **Not requesting or canceling a custom BodySubscriber:** the body is not consumed and the client cannot complete the corresponding operation.
- **Using `close()` when a strict deadline is needed:** `close()` has no timeout; use `shutdown()` and `awaitTermination(Duration)` if you need to bound the wait time.
- **Confusing cancellation with the server not having processed the request:** canceling a future does not guarantee the request did not reach the server or did not produce side effects.

## 13. Summary

In Java 21, `HttpClient` implements `AutoCloseable` and supports explicit lifecycle management. `close()` initiates an orderly shutdown, rejects new requests, waits for requests submitted via `send` or `sendAsync` to complete, and then waits for the client to terminate. `shutdown()` only starts that process; `awaitTermination(Duration)` enables bounded waiting; `shutdownNow()` attempts to stop operations without guaranteeing success.

For shutdown to complete, the application must manage response bodies properly. Bodies already read into a `String` typically leave no open stream, whereas `InputStream`, `Stream<String>`, publishers, and custom subscribers must be read to completion, closed, or canceled/requested according to the protocol. Choose a client scope suited to connection pooling, close the client when the service actually ends, and use bounded wait APIs when the system requires a shutdown deadline.

## References

- [Java SE 21 API — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — `close`, `shutdown`, `shutdownNow`, `awaitTermination`, `isTerminated`, request completion, and implementation notes on streaming bodies.
- [Java SE 21 API — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — buffered and streaming body handlers.
- [Java SE 21 API — HttpResponse.BodySubscribers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html) — subscribers, flow control, and body processing.
- [Java SE 21 API — CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html) — completion and cancellation of the future returned from `sendAsync`.
- [JEP 321: HTTP Client API](https://openjdk.org/jeps/321) — HTTP Client API standardized in Java 11; the `HttpClient` lifecycle management methods were added later in Java 21.
