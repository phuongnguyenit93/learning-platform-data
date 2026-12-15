# HttpClient Implements AutoCloseable in Java 21

Starting in Java 21, `java.net.http.HttpClient` implements `AutoCloseable` and can be managed with try-with-resources. When closing the client, the JDK initiates an orderly shutdown: already-submitted requests are allowed to complete, the client stops accepting new requests, and `close()` waits for background operations to finish.

This change helps applications manage the lifecycle of resources used by `HttpClient`, such as connection pools and request-processing operations. To use the API properly, it is important to understand when to close the client, what `close()` waits for, and why streaming response bodies must also be read or closed.

## 1. What Is New in HttpClient in Java 21

`HttpClient` was introduced to Java in JDK 11. However, lifecycle management with `AutoCloseable` is a change in Java 21. Starting in this release, the `HttpClient` class implements `AutoCloseable` and adds the `shutdown`, `shutdownNow`, `awaitTermination`, `isTerminated`, and `close` methods.

| API | Role |
|---|---|
| AutoCloseable | Allows using HttpClient in try-with-resources |
| close() | Initiates an orderly shutdown and waits for submitted operations to complete |
| shutdown() | Stops accepting new requests and allows submitted requests to continue to completion; does not wait |
| shutdownNow() | Attempts to initiate an immediate shutdown, possibly trying to interrupt running operations |
| awaitTermination(Duration) | Waits for the client to terminate within the specified duration |
| isTerminated() | Checks whether all operations have completed after shutdown |

These lifecycle management methods are available from Java 21 onward. Therefore, source code must be compiled with JDK 21 or later to call them. `close()` cannot be used on `HttpClient` in JDK 11 through JDK 20.

## 2. Why Close HttpClient?

An `HttpClient` can manage its own connection pool and reuse connections across multiple requests. A configured client is immutable and can send multiple requests. Creating a new client for each operation often loses the opportunity to reuse connections across calls.

When the application no longer needs the client, closing it helps reclaim the resources managed by the client earlier rather than only waiting for the garbage collector to reclaim the object. Closing the client also clearly marks the point at which the application stops sending requests through that client.

Therefore:

- Reuse a single HttpClient for multiple requests that share the same configuration and lifecycle scope.
- Close the client in the place that owns its lifecycle, such as when a short-lived task finishes or when the application shuts down.
- Do not create and close a separate client for each individual request if the goal is to reuse the connection pool.
- Do not continue sending requests through a client after shutdown has started.

## 3. Using try-with-resources to Close the Client

The following example creates a client, sends a synchronous request, and automatically closes the client upon exiting the block:

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class HttpClientLifecycle {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://example.com"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "text/html")
                .GET()
                .build();

        try (HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .build()) {

            HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString()
            );

            System.out.println("Status: " + response.statusCode());
            System.out.println(response.body());
        }
    }
}
~~~

In this example:

1. HttpRequest describes the URI, timeout, headers, and HTTP method.
2. HttpClient.Builder configures the connect timeout before building the client.
3. send() sends the request synchronously and returns when the response is received, with the body processed according to the chosen BodyHandler.
4. When the try block ends, Java calls client.close() automatically.

`BodyHandlers.ofString()` reads the body into a `String` before the response is returned. Therefore, the example does not leave an `InputStream` open after exiting the block.

`close()` does not declare any checked exceptions. However, `send()` can throw `IOException` or `InterruptedException`, so the calling method still needs to handle or declare those exceptions.

## 4. close() Performs an Orderly Shutdown

When `close()` is called, the client starts an orderly shutdown process:

- Requests already submitted via send() or sendAsync() are allowed to run to completion.
- The client does not accept new requests after shutdown begins.
- close() waits for the operations required for submitted requests to finish.
- Once all operations have completed, the client is in the terminated state.

Because `close()` waits for completion, this call can take time if a request is still waiting on the network or the response body has not been fully consumed. This is intentional behavior so that resources are released after the client's operations complete.

Do not call `close()` immediately after submitting an asynchronous request without understanding that `close()` will wait for that request. If you need to manage shutdown separately, you can use `shutdown()` and `awaitTermination()`.

## 5. Distinguishing shutdown, shutdownNow, awaitTermination, and close

| Method | Stops accepting new requests? | Waits for existing requests to complete? | Usage |
|---|---|---|---|
| shutdown() | Yes | No | Starts an orderly shutdown |
| awaitTermination(duration) | Does not initiate shutdown itself | Yes, up to duration | Waits after shutdown has been initiated |
| shutdownNow() | Yes | Does not wait; attempts to request immediate stop | Cases where an emergency stop attempt is needed |
| close() | Yes | Yes, waits until the client is terminated | Closes the client, typically via try-with-resources |

Example of controlling shutdown with a timeout:

~~~java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

client.shutdown();

if (!client.awaitTermination(Duration.ofSeconds(20))) {
    client.shutdownNow();

    if (!client.awaitTermination(Duration.ofSeconds(5))) {
        throw new TimeoutException("HttpClient has not terminated");
    }
}
~~~

This example assumes the client has already been created and `InterruptedException` is handled at the calling layer. `shutdown()` only starts the closing process and returns immediately; `awaitTermination()` is the method that waits. If the timeout expires, `shutdownNow()` attempts to initiate an immediate shutdown.

`shutdownNow()` does not guarantee that all running requests will stop immediately. The behavior of running operations when interrupted is not guaranteed; some operations may continue or fail to report completion in the way the application expects. Do not use this method in place of an orderly shutdown in normal processing flows.

`isTerminated()` returns `true` only when all operations have completed after `shutdown` or `shutdownNow`. Before one of the two shutdown methods is called, `isTerminated()` does not return `true`.

## 6. Submitting Asynchronous Requests Before Closing the Client

`sendAsync()` returns a `CompletableFuture` immediately after initiating request submission. The request still belongs to the lifecycle of the `HttpClient`. When closing the client, requests submitted before shutdown begins are allowed to complete:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public class AsyncHttpClientLifecycle {
    public static void main(String[] args) {
        try (HttpClient client = HttpClient.newHttpClient()) {
            HttpRequest request = HttpRequest.newBuilder()
                    .uri(URI.create("https://example.com"))
                    .timeout(Duration.ofSeconds(10))
                    .GET()
                    .build();

            CompletableFuture<HttpResponse<String>> future =
                    client.sendAsync(
                            request,
                            HttpResponse.BodyHandlers.ofString()
                    );

            future.thenApply(HttpResponse::statusCode)
                    .thenAccept(System.out::println)
                    .join();
        }
    }
}
~~~

In the example, `join()` waits for the `CompletableFuture` pipeline to complete before exiting the block. When `client.close()` is called, the request has already completed and the client can finish shutting down.

If you do not wait on the future, `close()` still waits for submitted requests to complete according to the client's contract. However, applications should usually retain and track the `CompletableFuture` to handle results, exceptions, or request cancellation according to business logic.

## 7. Closing Streaming Response Bodies

A request can be considered incomplete if the response body is still being consumed. This is especially important for `BodyHandler` implementations that return a stream or publisher.

With `BodyHandlers.ofInputStream()`, the response body is an `InputStream`. Read it to completion or close the stream:

~~~java
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;

try (HttpClient client = HttpClient.newHttpClient()) {
    HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://example.com/file"))
            .GET()
            .build();

    HttpResponse<InputStream> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofInputStream()
    );

    try (InputStream body = response.body()) {
        Files.copy(body, Path.of("download.bin"));
    }
}
~~~

The inner `try` block ensures the `InputStream` is closed even if the file-writing operation fails. Once the stream is consumed or closed, the request can complete and the client can complete its orderly shutdown.

Other cases also require body lifecycle management:

- BodyHandlers.ofLines() returns a Stream<String>; the stream must be closed after use.
- BodyHandlers.ofPublisher() returns a Publisher; the subscriber must request data or cancel the subscription.
- A custom BodySubscriber must request data until completion or cancel the subscription when no more data is needed.

If a stream or subscription is forgotten, `client.close()` may continue waiting because the request has not completed. This is a common cause of prolonged shutdowns.

## 8. Using a Shared Client in Long-Running Applications

Not every `HttpClient` should live inside a short try-with-resources block. For server applications or long-running services, a client is typically created at startup, used for many requests, and closed when the component that owns it stops.

Example describing a service that owns a client:

~~~java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.io.IOException;

final class RemoteService implements AutoCloseable {
    private final HttpClient client = HttpClient.newHttpClient();

    HttpResponse<String> call(HttpRequest request)
            throws IOException, InterruptedException {
        return client.send(
                request,
                HttpResponse.BodyHandlers.ofString()
        );
    }

    @Override
    public void close() {
        client.close();
    }
}
~~~

In a real application, the framework or application lifecycle manager can call `RemoteService`'s `close()` during shutdown. Other components can use this service instead of creating a new `HttpClient` for each request.

The ownership rule is crucial: the component that creates or manages the client is responsible for closing it. A component that merely borrows a shared client should not close it after each call, as doing so can break requests from other components.

## 9. close() When the Thread Is Interrupted

`close()` does not declare `InterruptedException`, but the internal wait operation can be interrupted. According to the Java 21 contract, if the thread is interrupted while `close()` is waiting:

1. close() may attempt to stop operations by calling shutdownNow().
2. close() continues waiting until currently executing operations complete.
3. Before returning, close() restores the thread's interrupt status.

Therefore, do not assume `close()` will return immediately when the thread is interrupted. If the application needs a shutdown process with a deadline or custom stopping policy, use `shutdown()`, `awaitTermination(Duration)`, and `shutdownNow()` in an appropriate sequence.

## 10. Implementation Notes

`HttpClient` is an abstract class. Ordinary instances created with `HttpClient.newHttpClient()` or `HttpClient.newBuilder().build()` use the built-in JDK implementation. This implementation overrides `close()`, `shutdown()`, `shutdownNow()`, `awaitTermination()`, and `isTerminated()` to manage resource lifecycles on a best-effort basis.

The default implementations in the base class may not perform a full shutdown: for example, the default `shutdown()` does nothing and the default `awaitTermination()` returns `true`. If you build a custom subclass of `HttpClient`, you must override the lifecycle methods to provide appropriate behavior. Most applications do not need to subclass `HttpClient`; use the builder and the default JDK implementation instead.

## 11. Common Mistakes

| Practice | Issue | Solution |
|---|---|---|
| Creating a new HttpClient per request | Difficult to reuse the connection pool across requests | Reuse the client within the same configuration and lifecycle scope |
| Closing the client immediately after submitting sendAsync() without understanding shutdown | close() waits for submitted requests; the call may block | Track the future and determine clearly when to close the client |
| Forgetting to close InputStream from ofInputStream() | The request may remain incomplete and prolong shutdown | Read completely or use try-with-resources for the stream |
| Calling shutdown() and assuming the client has terminated | shutdown() does not wait | Call awaitTermination() or close() |
| Using shutdownNow() as a guarantee to cancel every request | There is no guarantee that all running operations will stop | Design timeouts, cancellation, and result handling separately |
| Closing a shared client after every call | Other components may become unable to send subsequent requests | Let the client owner manage closing |

## 12. HttpClient Lifecycle Management Checklist

- [ ] Use JDK 21 or later when AutoCloseable and HttpClient shutdown APIs are needed.
- [ ] Clearly identify which component owns and is responsible for closing the client.
- [ ] Reuse a client for multiple requests with the same configuration and lifecycle.
- [ ] Use try-with-resources for short-scoped clients, or close the client during application shutdown.
- [ ] Understand that close() waits for submitted requests to complete and rejects new requests.
- [ ] If using shutdown(), wait with awaitTermination() when termination confirmation is needed.
- [ ] Only use shutdownNow() when non-guaranteed stopping behavior for running operations is acceptable.
- [ ] Read completely or close response streams; manage subscriptions for publishers and custom subscribers.
- [ ] Check asynchronous requests and CompletableFuture instances before closing the client.

Having `HttpClient` implement `AutoCloseable` in Java 21 makes resource management clearer. Using try-with-resources for short-lived clients, reusing clients in long-running services, and always completing response bodies are the three core principles for an orderly shutdown.

## References

- [Oracle Java SE 21 API — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Oracle JDK 21 Release Notes — HttpClient lifecycle methods](https://www.oracle.com/java/technologies/javase/21-relnote-issues.html)
- [Oracle Java SE 21 API — AutoCloseable](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/AutoCloseable.html)
