# HttpClient Lifecycle and Terminating In-Flight Requests

Java 26 provides `HttpClient` lifecycle management APIs so applications can stop accepting new requests, wait for submitted requests to complete, or request cancellation of in-flight operations. The methods `close()`, `shutdown()`, `shutdownNow()`, `awaitTermination(Duration)`, and `isTerminated()` were introduced in Java 21; they remain stable APIs usable on Java 26. Therefore, when writing Java 26 examples, cite the version milestone accurately and do not enable preview flags for these methods.

An `HttpClient` typically manages its own connection pool and reuses connections across multiple requests. Create the client according to the lifecycle of the application or component that owns it, reuse it for multiple requests, and close it when that component stops. Creating a new client for every request usually forfeits connection reuse.

## 1. HttpClient Lifecycle States

The client lifecycle can be viewed in three stages:

1. **Active:** the client accepts `send()` and `sendAsync()` calls.
2. **Shutting down:** the application has requested termination. The client rejects new requests, while already-submitted requests continue processing according to the shutdown policy.
3. **Terminated:** all operations necessary to complete previously submitted requests have finished.

State control methods:

| Method | Effect | Waits for Requests to Finish? |
|---|---|---|
| `shutdown()` | Initiates an orderly shutdown; rejects new requests and allows submitted requests to run to completion. | No |
| `awaitTermination(Duration)` | Waits up to the specified duration after shutdown has been initiated. | Yes |
| `isTerminated()` | Checks whether all operations have completed after shutdown. | No |
| `shutdownNow()` | Requests immediate termination and attempts to cancel in-flight operations. | Not guaranteed |
| `close()` | Initiates an orderly shutdown and waits for the client to terminate. | Yes, waits until termination |

Both `shutdown()` and `close()` prevent new requests, but differ in whether they wait. `shutdown()` returns immediately after initiating the stop process. `close()` waits for in-flight operations to finish. `shutdownNow()` is a best-effort emergency stop request, not a guarantee that every request will be aborted immediately.

## 2. Using try-with-resources to Close the Client at the Right Time

Since Java 21, `HttpClient` implements `AutoCloseable`, allowing management via try-with-resources. When exiting the `try` block, Java calls `close()` automatically.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

public class HttpClientLifecycle {
    public static void main(String[] args) {
        HttpRequest firstRequest = HttpRequest.newBuilder()
                .uri(URI.create("https://example.com/"))
                .GET()
                .build();

        HttpRequest secondRequest = HttpRequest.newBuilder()
                .uri(URI.create("https://openjdk.org/"))
                .GET()
                .build();

        try (HttpClient client = HttpClient.newHttpClient()) {
            CompletableFuture<HttpResponse<String>> first =
                    client.sendAsync(
                            firstRequest,
                            HttpResponse.BodyHandlers.ofString()
                    );

            CompletableFuture<HttpResponse<String>> second =
                    client.sendAsync(
                            secondRequest,
                            HttpResponse.BodyHandlers.ofString()
                    );

            CompletableFuture.allOf(first, second).join();

            System.out.println(first.join().statusCode());
            System.out.println(second.join().statusCode());
        }
    }
}
```

Two requests are sent asynchronously on the same client. `CompletableFuture.allOf(...).join()` waits for both futures to complete; afterward, the try block ends and the client is closed. With `BodyHandlers.ofString()`, the response body is read into a string before the future completes.

Even if an exception occurs inside the `try` block, try-with-resources still invokes `close()`. Closing the client waits for requests submitted before shutdown to complete. Therefore, if a request can hang for a long time or a body stream has not been consumed, exiting the try block can also wait for a long time.

`close()` does not take a timeout parameter. If the thread calling `close()` is interrupted while waiting, the JDK's default implementation may invoke `shutdownNow()`, then continue waiting for executing operations to finish and restore the interrupt status before returning. Consequently, do not treat `close()` as a time-bounded shutdown mechanism; use `shutdown()` combined with `awaitTermination(Duration)` when you need to control the wait deadline yourself.

Use this approach when a component has a clear client ownership scope, such as a batch job, a CLI process, or an application component with a well-defined start/stop lifecycle.

## 3. Orderly Shutdown and Bounded Waiting

When an application needs to control the wait time, it can call `shutdown()` followed by `awaitTermination(Duration)`. The `awaitTermination()` method returns:

- `true` if the client terminated within the wait duration.
- `false` if the wait timeout elapsed before the client terminated.

The following example gives the client up to 30 seconds to finish submitted requests. If time expires, the application attempts an emergency shutdown and waits an additional 5 seconds:

```java
import java.net.http.HttpClient;
import java.time.Duration;

public class HttpClientShutdown {
    static void stopClient(HttpClient client) {
        client.shutdown();

        try {
            boolean terminated =
                    client.awaitTermination(Duration.ofSeconds(30));

            if (!terminated) {
                client.shutdownNow();

                boolean stopped =
                        client.awaitTermination(Duration.ofSeconds(5));

                if (!stopped) {
                    System.err.println(
                            "HttpClient still has unfinished operations"
                    );
                }
            }
        } catch (InterruptedException e) {
            client.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

In a real application, the stop method must be called by the component that owns the client. After `shutdown()` is called, new `send()` calls may fail with `IOException`; `sendAsync()` may return a future that completes exceptionally with `IOException` because the client has shut down.

If `awaitTermination()` returns `false`, that only indicates the client has not finished within the given period. Calling `shutdownNow()` is a best-effort cancellation request; even if the second wait still returns `false`, the application must not assume operations have stopped. Log the event, track remaining tasks, and handle it according to the system's shutdown policy.

## 4. shutdownNow Does Not Guarantee the Request Has Not Reached the Server

`shutdownNow()` asks the implementation to try terminating active operations. However, the API does not guarantee that requests will stop immediately, or that every in-flight operation will terminate. A request may already have been sent to the server before the cancellation request is processed; the server may still continue executing that request.

This is especially important for requests with side effects such as creating orders, writing data, or processing payments. Canceling a future or shutting down the client is not equivalent to rolling back a server-side transaction. If correctness under retries or timeouts is required, business APIs need idempotency mechanisms, unique request IDs, or status lookup operations.

There are two common cancellation levels:

**Canceling a single request:** on the future returned by `sendAsync()`, you can call `cancel(true)`:

```java
var future = client.sendAsync(
        request,
        HttpResponse.BodyHandlers.ofString()
);

// When the request is no longer needed:
boolean cancellationRequested = future.cancel(true);
System.out.println("Cancellation requested: " + cancellationRequested);
```

With the JDK's default implementation, the future is cancelable. `cancel(true)` attempts to cancel the HTTP exchange to release resources early. A return value of `true` indicates that the future accepted the canceled state; it does not prove the server has not received or processed the request.

**Stopping the entire client:** call `shutdownNow()` when the component owning the client needs to stop the client's operations. This affects every in-flight request on that client, so do not share a single client across multiple independent components and then trigger an emergency shutdown just because one individual request is slow.

If only one request is no longer needed, prefer canceling that request's future. If the entire component is stopping, use client-level shutdown.

## 5. Streaming Response Bodies Can Cause Shutdown to Hang

A request is not necessarily complete just because the application has received an `HttpResponse` object. How much of the response body has been read depends on the `BodyHandler` and body type the application selected.

With buffering handlers such as `BodyHandlers.ofString()` or `BodyHandlers.ofByteArray()`, the body is read into memory before the response completes. With streaming handlers such as `ofInputStream()` or publishers, the application must manage body consumption.

Example of downloading a streaming body:

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;

public class DownloadWithStreamingBody {
    public static void main(String[] args) throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://example.com/archive.bin"))
                .GET()
                .build();

        try (HttpClient client = HttpClient.newHttpClient()) {
            HttpResponse<InputStream> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofInputStream()
            );

            try (InputStream body = response.body();
                 OutputStream output =
                         Files.newOutputStream(Path.of("archive.bin"))) {
                body.transferTo(output);
            }
        }
    }
}
```

The `InputStream` try block guarantees the stream is closed even if writing the file throws an error. Read the stream to completion or close the stream when no further reading is needed so the request is released. Simply obtaining `HttpResponse<InputStream>` and neglecting `response.body()` can leave the request open and stall shutdown.

With a custom `BodySubscriber`, the subscriber must keep requesting data until receiving `onComplete()` or `onError()`, or cancel the subscription. A subscriber that stops requesting data without canceling the subscription can prevent the response from completing.

This is a common reason `close()` or `awaitTermination()` waits for a long time even though the application assumes the request already returned a response. When investigating, inspect each request's future, stream, publisher, and subscriber.

## 6. isTerminated and Checking Status

`isTerminated()` returns `true` once all operations have completed after a call to `shutdown()` or `shutdownNow()`. This method does not block and can be used to check status after a wait:

```java
client.shutdown();

try {
    if (client.awaitTermination(Duration.ofSeconds(10))) {
        System.out.println("Client has completely stopped");
    } else {
        System.out.println("Client did not stop within the timeout");
    }

    System.out.println("Terminated: " + client.isTerminated());
} catch (InterruptedException e) {
    client.shutdownNow();
    Thread.currentThread().interrupt();
}
```

`isTerminated()` is not a check for whether the client is still open before shutdown. By the API contract, it cannot return `true` unless `shutdown()` or `shutdownNow()` has been called beforehand. `HttpClient` does not provide an `isShutdown()` method like `ExecutorService`; manage the client's ownership state in the application component if you need to track when shutdown started.

## 7. Default Implementation and Custom HttpClient

Clients created with `HttpClient.newHttpClient()` or `HttpClient.newBuilder().build()` use the JDK's default implementation. This implementation overrides the lifecycle methods to provide real shutdown behavior.

However, `HttpClient` is an abstract class and the lifecycle methods have default implementations in the base class. A custom implementation might not override them: default `shutdown()` does nothing, default `shutdownNow()` merely calls `shutdown()`, default `awaitTermination()` may return `true`, and default `isTerminated()` returns `false`. Therefore, when using a third-party HTTP Client implementation, check that implementation's lifecycle contract.

Do not assume every `HttpClient` object has the exact same resource management behavior as the JDK's built-in implementation. If an application uses a client from a custom provider, verify its closing behavior, request cancellation policy, and response stream management.

## 8. Practices to Follow

- Create a small number of clients with clear lifecycles and reuse them across multiple requests; avoid creating a new client for every request.
- For short-lived tasks, use try-with-resources to invoke `close()` automatically.
- For long-running services, close the client when the owning component stops; do not close a shared client after every request.
- Use `shutdown()` when you want to stop accepting new requests while allowing older requests to finish.
- Use `awaitTermination(Duration)` to bound wait time and `isTerminated()` to inspect the outcome.
- Use `shutdownNow()` only when an emergency stop request is needed; handle the possibility that requests have already reached the server and are still being processed.
- Cancel the future when only a single request is no longer needed; do not shut down an entire shared client because of one individual request.
- Drain or close response streams; with custom subscribers, always request data until a terminal state or cancel the subscription.
- Do not rely on the garbage collector to manage when client resources are freed. Reclaiming resources after a client becomes unreachable still depends on all requests having completed.
- Do not use finalization or legacy APIs to close the client. Use `AutoCloseable.close()` and the official lifecycle APIs.

## References

1. [Oracle Java SE 26 API – HttpClient](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html)
2. [Oracle Java SE 26 API – HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html)
3. [Oracle Java SE 26 API – HttpResponse.BodySubscribers](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html)
4. [Oracle Java SE 26 API – CompletableFuture](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
5. [JEP 321 – HTTP Client (Standard)](https://openjdk.org/jeps/321)
