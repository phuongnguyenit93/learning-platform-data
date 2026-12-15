# Connection Timeouts, Request Timeouts, and Cancellation Handling

When making HTTP calls from Java, an operation can spend time in multiple phases: waiting to establish a connection, sending the request, waiting for response headers, and receiving the response body. `HttpClient` provides two timeout configurations with different scopes: `HttpClient.Builder.connectTimeout(...)` bounds the time to establish a new connection, while `HttpRequest.Builder.timeout(...)` bounds the execution time of a single request. For asynchronous requests, `CompletableFuture.cancel(true)` lets you request cancellation of an in-flight exchange.

In JDK 26, the request timeout in the built-in `HttpClient` implementation also covers the response body consumption phase until the `BodySubscriber` completes. Therefore, when upgrading or configuring an application, it is important to understand the exact scope of timeouts, how streaming bodies are handled, and the limits of request cancellation. The examples below use the current `java.net.http` API; no legacy APIs or preview features are needed.

## 1. Distinguishing Connection Timeout and Request Timeout

| Setting | Where Configured | Scope | Common Exception |
|---|---|---|---|
| Connect timeout | `HttpClient.Builder.connectTimeout(Duration)` | Time to establish a new connection; the built-in JDK implementation includes the TLS handshake | `HttpConnectTimeoutException` |
| Request timeout | `HttpRequest.Builder.timeout(Duration)` | From the start of request execution until the response is produced; the built-in JDK implementation keeps the timeout active until the response body subscriber completes | `HttpTimeoutException` |

Both timeouts can affect the same request. The request timeout spans a broader portion of execution; the connect timeout sets a specific limit on opening a new connection. During connection establishment, whichever limit expires first can determine the observed error. For example, if the request timeout is 5 seconds and the connect timeout is 2 seconds, a new connection can fail after roughly 2 seconds. If the request timeout is 1 second, the request may expire before the 2-second connect timeout is reached.

`connectTimeout` only applies when the client needs to create a new connection. If a suitable connection is already in the connection pool and gets reused, this timeout does not bound wait times on that connection. Consequently, connect timeout alone cannot protect the entire request from a slow-responding server.

`HttpRequest.timeout` belongs to each request. If unconfigured, the wait time is treated as infinite. Both methods accept a positive `Duration`; zero or negative values throw `IllegalArgumentException`.

## 2. Setting Timeouts on the Client and Request

The following example limits establishing a new connection to 3 seconds and total request execution time to 8 seconds:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;

public class HttpTimeoutExample {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create("https://example.com/api/status");

        try (HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build()) {

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(8))
                    .GET()
                    .build();

            try {
                HttpResponse<String> response = client.send(
                        request,
                        HttpResponse.BodyHandlers.ofString());

                System.out.println("HTTP " + response.statusCode());
                System.out.println(response.body());
            } catch (HttpConnectTimeoutException e) {
                System.err.println("Could not establish connection within the allowed time");
            } catch (HttpTimeoutException e) {
                System.err.println("Request exceeded execution timeout");
            }
        }
    }
}
```

`HttpConnectTimeoutException` is a subclass of `HttpTimeoutException`, so you must catch the specific connect timeout exception before the general timeout exception. Catching `HttpTimeoutException` first makes a subsequent `catch (HttpConnectTimeoutException)` block invalid because a subclass cannot be caught after its superclass.

A timeout is a time limit, not a guarantee that the server has or has not received the request. When a timeout occurs, the client has no valid response to return to the calling thread. For operations with side effects such as creating an order or charging a payment, a timeout does not prove the server-side action did not happen. The application needs idempotency keys, status queries, or reconciliation mechanisms before automatically retrying.

## 3. Request Timeout Scope in JDK 26

By the API contract, the request timeout measures from when execution starts until at least the `HttpResponse` is constructed. This span includes acquiring a connection to transmit the request and receiving response headers. The built-in `HttpClient` implementation in JDK 26 extends the timer until the response's `BodySubscriber` completes.

This matters for large bodies or servers that stream data slowly. For instance, if response headers arrive after 1 second but the body takes another 15 seconds to transfer, a request with a 5-second timeout can still expire while receiving the body under the built-in JDK implementation. Do not size timeouts solely around how fast the server returns headers.

`BodyHandlers.ofString()` and `BodyHandlers.ofByteArray()` generally complete the subscriber once the full body has been received. With a streaming handler such as `BodyHandlers.ofInputStream()`, receiving the `HttpResponse` does not mean the application has finished reading the body. The application must read the stream to the end, close it, or cancel it for the request to be considered complete and resources released. Do not assume application-side stream reading time is bounded in the exact same way as the subscriber's body reception; if you need a deadline for reading the stream, manage it separately and always close the stream when finished. Leaving a stream unclosed can keep the request open and stall client shutdown.

Example of proper stream management:

```java
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class StreamingResponseExample {
    public static void main(String[] args) throws Exception {
        try (HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build()) {

            HttpRequest request = HttpRequest.newBuilder()
                    .uri(URI.create("https://example.com/large-file"))
                    .timeout(Duration.ofSeconds(30))
                    .GET()
                    .build();

            HttpResponse<InputStream> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofInputStream());

            try (InputStream body = response.body()) {
                byte[] buffer = new byte[8192];
                long totalBytes = 0;
                int count;
                while ((count = body.read(buffer)) != -1) {
                    totalBytes += count;
                }
                System.out.println("Read " + totalBytes + " bytes");
            }
        }
    }
}
```

For a custom `BodySubscriber`, the subscriber must keep requesting data until receiving `onComplete` or `onError`, or cancel the subscription when data is no longer needed. If the application implements a subscriber without consuming or canceling data, the request and associated resources may remain alive.

A request timeout controls only a single HTTP execution. If the application performs multiple sequential requests, retries, or additional business processing after the response, the total duration of the workflow can exceed a single request's timeout. When an end-to-end business deadline is needed, manage the deadline at the application layer and pass the remaining time to each request.

## 4. Timeouts with sendAsync

`sendAsync()` returns `CompletableFuture<HttpResponse<T>>` immediately after initiating the asynchronous call. If a connection timeout occurs, the future completes exceptionally with `HttpConnectTimeoutException`. If a request timeout occurs, the future completes exceptionally with `HttpTimeoutException`.

When using `join()`, asynchronous errors are typically wrapped in `CompletionException`. Inspect `getCause()` to distinguish a connect timeout from a request timeout:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.concurrent.CompletionException;

public class AsyncTimeoutExample {
    public static void main(String[] args) {
        try (HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build()) {

            HttpRequest request = HttpRequest.newBuilder()
                    .uri(URI.create("https://example.com/api"))
                    .timeout(Duration.ofSeconds(6))
                    .GET()
                    .build();

            try {
                HttpResponse<String> response = client
                        .sendAsync(request, HttpResponse.BodyHandlers.ofString())
                        .join();

                System.out.println(response.statusCode());
            } catch (CompletionException e) {
                Throwable cause = e.getCause();
                if (cause instanceof HttpConnectTimeoutException) {
                    System.err.println("Timed out establishing connection");
                } else if (cause instanceof HttpTimeoutException) {
                    System.err.println("Timed out executing request");
                } else {
                    throw e;
                }
            }
        }
    }
}
```

If using `get()` instead of `join()`, abnormal completion errors are wrapped in `ExecutionException`, and the calling thread must also handle `InterruptedException`. Do not catch every `CompletionException` and assume it is a timeout, because DNS failures, TLS errors, closed connections, and other I/O failures can also cause exceptional completion.

## 5. Proactively Canceling an Asynchronous Request

When a user clicks a stop button, a screen no longer needs data, or a higher-level task hits its deadline, the application can call `cancel(true)` on the future returned directly by `sendAsync()`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletableFuture;

public class CancelHttpRequestExample {
    public static void main(String[] args) {
        try (HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build()) {

            HttpRequest request = HttpRequest.newBuilder()
                    .uri(URI.create("https://example.com/slow-report"))
                    .timeout(Duration.ofSeconds(60))
                    .GET()
                    .build();

            CompletableFuture<HttpResponse<String>> exchange =
                    client.sendAsync(
                            request,
                            HttpResponse.BodyHandlers.ofString());

            // Call when the application decides it no longer needs the result.
            boolean cancellationAccepted = exchange.cancel(true);
            System.out.println("Cancellation accepted: " + cancellationAccepted);

            try {
                exchange.join();
            } catch (CancellationException e) {
                System.out.println("Future was canceled");
            }
        }
    }
}
```

This example cancels immediately to demonstrate the API; in real applications, `cancel(true)` is typically invoked from a stop-button callback, when another task finishes, or when a business deadline expires. The return value indicates whether the future transitioned to the canceled state. If the future has already completed, cancellation may return `false`.

The JDK's default `HttpClient` implementation returns a cancelable future. Calling `cancel(true)` on an incomplete future requests cancellation of the HTTP exchange to release resources early. This is a best-effort operation: the API does not guarantee the exact moment cancellation takes effect. The request may already have been sent to the server, and the server may already have started processing it on another thread. Client-side resources may also only be released afterward.

The JDK documentation describes several protocol-specific consequences:

- With HTTP/1.1, canceling a request may cause the underlying connection to be closed abruptly.
- With HTTP/2, canceling a request may cause the corresponding stream to be reset.
- Do not assume a specific transport-level cancellation behavior for HTTP/3 if the API does not guarantee it.

Client-side cancellation is not a server transaction rollback command. If the request already created data, sent an email, or executed a payment, stopping the client from waiting does not undo those effects. For operations with side effects, use idempotency keys or status lookup APIs to handle cases where the result was lost due to timeout or cancellation.

## 6. Canceling a Synchronous Request via Interrupt

`HttpClient.send()` blocks the calling thread until a response is received. If the thread is interrupted, the default implementation attempts to cancel the HTTP exchange and throws `InterruptedException`. Cancellation still has no exact timing guarantee; the request may have reached the server and the server may be processing it.

If the current layer cannot handle the interruption directly and needs to translate the error into another exception, restore the interrupt flag before leaving that layer:

```java
try {
    HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString());
    handle(response);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("HTTP operation was interrupted", e);
}
```

If the current method can declare `throws InterruptedException`, let the exception propagate to the caller and let that layer decide how to handle it. Do not swallow the interrupt and continue waiting as if no stop request occurred.

## 7. Distinguishing Future Cancellation, Timeout, and Client Shutdown

| Operation | Purpose | Scope |
|---|---|---|
| `HttpRequest.Builder.timeout(...)` | Limits execution time of a single request | One request |
| `CompletableFuture.cancel(true)` | Proactively requests cancellation of an in-flight exchange | The request attached to that future |
| Interrupting the thread calling `send()` | Signals the synchronous thread to stop waiting; default `HttpClient` attempts to cancel the exchange | That call's request |
| `HttpClient.close()` or `shutdown()` | Stops accepting new requests and allows already-submitted requests to finish | Entire client |
| `HttpClient.shutdownNow()` | Requests immediate shutdown and attempts to cancel incomplete requests | Entire client; may disrupt multiple requests |

Do not close or shut down a shared `HttpClient` merely to cancel one request. `close()` performs an orderly shutdown and waits for submitted operations to complete; `shutdownNow()` is client-wide and can disrupt other operations. For an individual asynchronous request, keep a reference to its future and cancel that future when the result is no longer needed.

`CompletableFuture.orTimeout(...)` must also be understood accurately: it completes the future exceptionally after a deadline, but by itself it does not replace an HTTP timeout and does not guarantee canceling the exchange at the network layer. Use `HttpRequest.timeout(...)` to bound an HTTP request; use `cancel(true)` when the application needs to proactively request exchange cancellation.

## 8. Choosing Timeout Values and Handling Retries

There is no single timeout value appropriate for every API. Base values on actual latency, SLA, body size, retry count, and server processing time. Some practical guidelines:

- Set a connect timeout shorter than the overall limit if the application needs to detect unreachable endpoints early.
- Request timeout must be long enough for acquiring a connection, server processing, transferring the response, and consuming the body according to the chosen `BodyHandler`.
- Establish an overall deadline for multi-step workflows; do not let each retry start a fresh full timeout and exceed the SLA.
- Retry only on recoverable errors and when the operation is idempotent or protected against duplicates. A timeout does not prove the server has not executed the request.
- Use bounded backoff with jitter when retrying to avoid creating traffic spikes against a struggling server.
- Log the timeout type, safe URI details, duration, retry count, actual protocol, and correlation/request ID; avoid logging tokens, cookies, or sensitive data.
- For streaming bodies, always close or cancel the stream when stopping reads; for custom publishers/subscribers, complete or cancel the subscription properly.

## 9. Verification Checklist in a Java 26 Application

1. Configure `connectTimeout` on `HttpClient` and `timeout` on each `HttpRequest`; test both new connections and connection pool reuse.
2. Test an unresponsive endpoint to observe `HttpConnectTimeoutException` and `HttpTimeoutException` according to the configured limits.
3. Test fast response headers with a slow-streaming body; verify timeout behavior with the `BodyHandler` in use.
4. When using `InputStream` or a custom `BodySubscriber`, verify that the code always reads to completion, closes, or cancels the body/subscription.
5. With `sendAsync`, test normal completion, exceptional completion, and cancellation; handle `CompletionException` and `CancellationException` separately.
6. Test interruption when using `send()` and preserve the interrupt flag if handled at the current layer.
7. Test canceling a request that has already started sending; verify the application does not assume the server rolled back the operation.
8. Measure end-to-end latency, timeouts, retries, and unclosed resources under network delay or fault conditions.

## 10. Key Points to Remember

- `connectTimeout` bounds establishing a new connection; when a connection is reused, this timeout has no effect.
- `HttpRequest.timeout` bounds the execution of a single request. In JDK 26's built-in `HttpClient` implementation, the timer continues until the response body subscriber completes.
- Omitting a request timeout means waiting indefinitely; non-positive durations are rejected.
- `sendAsync()` returns a future; `cancel(true)` requests best-effort exchange cancellation and does not guarantee the request has not reached the server or that the server has stopped processing.
- `send()` can be stopped by interruption; the default implementation attempts to cancel the exchange and throws `InterruptedException`.
- Streaming bodies must be consumed, closed, or canceled to release resources; a single request timeout does not create a deadline for an entire multi-step workflow.
- `close()` and `shutdownNow()` affect the entire client. Use future cancellation for a specific request.

## References

- [Java SE 26 API: `HttpClient.Builder.connectTimeout`](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.Builder.html)
- [Java SE 26 API: `HttpRequest.Builder.timeout`](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html)
- [Java SE 26 API: `HttpClient.send`, `sendAsync`, cancellation and shutdown](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 26 API: `HttpTimeoutException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpTimeoutException.html)
- [Java SE 26 API: `HttpConnectTimeoutException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpConnectTimeoutException.html)
- [Inside Java: HTTP Client Updates in Java 26](https://inside.java/2026/03/04/jdk-26-http-client/)
