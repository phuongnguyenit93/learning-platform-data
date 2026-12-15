# `send()` with Virtual Threads and `sendAsync()` by Processing Needs

## Objectives

Java 21 provides `java.net.http.HttpClient` with two primary ways to send HTTP requests: `send()` performs a synchronous call, and `sendAsync()` returns a `CompletableFuture` for asynchronous processing. When combined with virtual threads, an application can retain easy-to-read sequential blocking style while serving many concurrent requests. With `sendAsync()`, an application can compose multiple HTTP calls without blocking the calling thread while waiting for responses.

Neither approach is universally better than the other. The choice depends on the application's processing model, how results are combined, streaming requirements, timeouts, and where the code executes. This lesson covers both approaches in Java 21, how to manage errors and cancellation, and when to choose each API.

## 1. Distinguishing `send()` and `sendAsync()`

Both methods accept an `HttpRequest` and a `BodyHandler` to determine how the response body is processed:

| API | Return Value | Calling Thread Behavior |
|---|---|---|
| `send(request, bodyHandler)` | `HttpResponse<T>` | Waits for the response; the call is blocking |
| `sendAsync(request, bodyHandler)` | `CompletableFuture<HttpResponse<T>>` | Returns a future to continue processing when the response completes |

`send()` fits when the code can wait for the result at the call site. When running `send()` on a virtual thread, the calling thread can wait on I/O in a blocking style without holding a dedicated platform thread for the entire wait on JVM-supported blocking paths.

`sendAsync()` fits when you want to compose multiple requests, build pipelines with `CompletableFuture`, or return control to an event loop/caller right after sending the request. `sendAsync()` itself does not require the application to use virtual threads.

## 2. Creating and Reusing `HttpClient`

`HttpClient` is an object that can be shared across many requests. Create the client once at the application or service scope, configure shared options, and reuse it rather than creating a new client for each request.

```java
import java.net.http.HttpClient;
import java.time.Duration;

class SharedHttpClient {
    static final HttpClient CLIENT = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NORMAL)
            .build();
}
```

In this example, `connectTimeout` bounds connection-establishment time. It does not replace the timeout for the entire request. Per-request timeouts are set on `HttpRequest` using `timeout(Duration)`.

You can additionally configure a proxy, authenticator, cookie handler, SSL context, preferred HTTP version, or executor for asynchronous tasks. Configure according to the service's requirements and reuse the client to leverage its connection management.

## 3. Sending Synchronous Requests with `send()`

`send()` returns an `HttpResponse<T>` once the response is ready. With `BodyHandlers.ofString()`, the response body is read into a `String`:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

class SynchronousHttpCall {
    static String fetch() throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://example.com/api/profile/101"))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = SharedHttpClient.CLIENT.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() < 200 || response.statusCode() >= 300) {
            throw new IOException("HTTP status: " + response.statusCode());
        }

        return response.body();
    }
}
```

`send()` can throw `IOException` on I/O errors and `InterruptedException` if the calling thread is interrupted while waiting. In a real application, decide how to handle status codes, response headers, bodies, and errors according to the API contract.

The call blocks the calling thread. If called from a platform thread in a request handler, that platform thread waits. If called from a virtual thread, the virtual thread waits for the result; this lets code maintain a sequential structure while benefiting from virtual threads' ability to handle many concurrent I/O tasks.

## 4. Running `send()` on Virtual Threads

When a request needs to call multiple independent endpoints and the codebase uses a blocking style, you can spawn a virtual thread for each call. `Executors.newVirtualThreadPerTaskExecutor()` is a convenient way to manage these tasks:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

class VirtualThreadHttpCalls {
    static List<String> fetchAll(List<URI> endpoints)
            throws InterruptedException, ExecutionException {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            List<Future<String>> tasks = endpoints.stream()
                    .map(uri -> executor.submit(() -> fetch(uri)))
                    .toList();

            try {
                List<String> results = new ArrayList<>();
                for (Future<String> task : tasks) {
                    results.add(task.get());
                }
                return List.copyOf(results);
            } catch (InterruptedException | ExecutionException e) {
                tasks.forEach(task -> task.cancel(true));
                throw e;
            }
        }
    }

    private static String fetch(URI uri) throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(4))
                .GET()
                .build();

        HttpResponse<String> response = SharedHttpClient.CLIENT.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new IOException("Unexpected status " + response.statusCode());
        }
        return response.body();
    }
}
```

Each `send()` call runs in its corresponding task's virtual thread. The caller can write code as a sequence of synchronous operations and handle exceptions with `try/catch`. When a task waits on the network, the virtual thread can yield its carrier on supported blocking operations.

This example illustrates how to structure the calls. `Future.get()` can throw `InterruptedException` or `ExecutionException`; the caller needs to handle both cases according to the application's cancellation and error policies. For applications needing a shared deadline or needing to cancel remaining requests when one request fails, keep the `Future` instances, compute remaining time for each wait, and call `cancel(true)` on tasks no longer needed. Individual `HttpRequest` timeouts should still be configured separately.

## 5. Sending Asynchronous Requests with `sendAsync()`

`sendAsync()` returns a `CompletableFuture<HttpResponse<T>>` almost immediately after registering the request. The application can continue doing other work and attach callbacks to process the response when the future completes.

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

class AsynchronousHttpCall {
    static CompletableFuture<String> fetch() {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://example.com/api/profile/101"))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        return SharedHttpClient.CLIENT
                .sendAsync(request, HttpResponse.BodyHandlers.ofString())
                .thenApply(response -> {
                    if (response.statusCode() < 200 || response.statusCode() >= 300) {
                        throw new IllegalStateException(
                                "HTTP status: " + response.statusCode());
                    }
                    return response.body();
                });
    }
}
```

The `fetch()` method returns a future of the body. The caller can compose this future into another pipeline, or wait at an appropriate boundary with `join()`/`get()` if the business flow requires the result right there.

If you call `sendAsync()` and immediately call `join()` without doing any other work, the caller still has to wait. The clearest benefit of asynchrony appears when the application continues processing other work or combines multiple futures before waiting for the final result.

## 6. Combining Multiple HTTP Requests with `CompletableFuture`

When multiple endpoints are independent, you can send all of them with `sendAsync()` and combine the results using `CompletableFuture.allOf()`:

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.CompletableFuture;

class AsyncFanOutExample {
    static CompletableFuture<List<String>> fetchAll(List<URI> endpoints) {
        List<CompletableFuture<HttpResponse<String>>> responses = endpoints.stream()
                .map(AsyncFanOutExample::send)
                .toList();

        CompletableFuture<Void> allCompleted = CompletableFuture.allOf(
                responses.toArray(CompletableFuture[]::new));

        return allCompleted.thenApply(ignored -> responses.stream()
                .map(CompletableFuture::join)
                .map(HttpResponse::body)
                .toList());
    }

    private static CompletableFuture<HttpResponse<String>> send(URI uri) {
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(4))
                .GET()
                .build();

        return SharedHttpClient.CLIENT.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());
    }
}
```

`allOf()` completes when all input futures complete. If one future completes exceptionally, the combined future also completes exceptionally and the `thenApply()` step does not run. When all succeed, calling `join()` on each already-completed future retrieves the response without additional waiting.

`allOf()` only coordinates completion state; it does not automatically cancel remaining requests when one request fails. If business policy requires stopping the remaining work, keep the list of futures and actively request cancellation in the error-handling branch.

## 7. Handling Callbacks and Executors for Dependent Tasks

Methods without the `Async` suffix, such as `thenApply()` or `thenAccept()`, may run the action on the thread that completed the future or on the calling thread if the future is already complete. Therefore, callbacks should not perform long blocking work or heavy computation.

If you want to specify an executor for the next processing step, use methods with the `Async` suffix and pass an executor:

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executors;

class AsyncContinuationExample {
    static void process(URI uri) {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(5))
                    .GET()
                    .build();

            CompletableFuture<String> result = SharedHttpClient.CLIENT
                    .sendAsync(request, HttpResponse.BodyHandlers.ofString())
                    .thenApplyAsync(response -> parseBody(response.body()), executor);

            System.out.println(result.join());
        }
    }

    private static String parseBody(String body) {
        // Replace with actual body transformation or processing.
        return body.trim();
    }
}
```

The executor passed to `thenApplyAsync()` determines where the dependent processing step runs. The example uses a virtual-thread executor to illustrate a blocking or thread-per-task step. If the callback primarily performs CPU-bound computation, consider an executor with a bounded number of workers matched to CPU capacity instead of spawning unbounded compute tasks.

If an executor is configured on `HttpClient.Builder.executor(executor)`, that executor is used for the client's asynchronous and dependent tasks. Close the executor only after the exchanges and callbacks needing it have finished. Avoid creating a separate executor for every small callback unless necessary.

## 8. Connect Timeout and Request Timeout

There are two timeout scopes that commonly need configuration:

- `HttpClient.Builder.connectTimeout(Duration)`: bounds connection-establishment time.
- `HttpRequest.Builder.timeout(Duration)`: bounds the time for a specific request.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

class HttpTimeoutExample {
    private static final HttpClient CLIENT = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    static HttpResponse<String> fetch() throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://example.com/api/data"))
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

        return CLIENT.send(request, HttpResponse.BodyHandlers.ofString());
    }
}
```

If a request exceeds its configured timeout, `send()` can throw `HttpTimeoutException`; with `sendAsync()`, the future completes exceptionally with the corresponding error. The request's timeout should fit within the overall deadline budget of the business request.

Do not set a timeout only on `Future.get()` or `CompletableFuture.orTimeout()` and assume the HTTP exchange has definitely stopped. Configure the timeout directly on `HttpRequest` and handle cancellation according to your application's needs.

## 9. Cancellation and Its Limitations

With `send()` running in a virtual thread, the caller can be interrupted while waiting. `send()` declares `InterruptedException`; if catching the exception without rethrowing, restore the interrupt status with `Thread.currentThread().interrupt()`.

With `sendAsync()`, you can call `cancel(true)` on the returned future. `HttpClient` attempts to cancel the corresponding exchange, but cancellation is best-effort. If the request has already been sent to the server, the server may continue processing it even though the client stopped waiting for the response.

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

class CancelAsyncHttpCall {
    static void cancelWhenNoLongerNeeded() {
        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://example.com/api/long-running-operation"))
                .GET()
                .build();

        CompletableFuture<HttpResponse<String>> responseFuture =
                SharedHttpClient.CLIENT.sendAsync(
                        request, HttpResponse.BodyHandlers.ofString());

        // When the business request no longer needs the response:
        boolean cancellationRequested = responseFuture.cancel(true);
        System.out.println("Cancellation requested: " + cancellationRequested);
    }
}
```

The boolean return value indicates whether the future transitioned to the canceled state; do not interpret it as confirmation that the server stopped processing. For requests with side effects such as order creation or payments, design appropriate idempotency keys, business states, and reconciliation mechanisms. Client-side cancellation cannot replace server-side transactional guarantees.

## 10. Error Handling in `CompletableFuture`

Errors when building requests, network failures, timeouts, or response-processing errors can cause the future to complete exceptionally. Use `exceptionally()`, `handle()`, or `whenComplete()` depending on the goal:

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

class AsyncErrorHandlingExample {
    static CompletableFuture<String> fetch() {
        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://example.com/api/status"))
                .GET()
                .build();

        return SharedHttpClient.CLIENT
                .sendAsync(request, HttpResponse.BodyHandlers.ofString())
                .thenApply(response -> {
                    if (response.statusCode() != 200) {
                        throw new IllegalStateException(
                                "Unexpected status " + response.statusCode());
                    }
                    return response.body();
                })
                .exceptionally(error -> {
                    // Convert the error into a fallback result per application contract.
                    return "Unable to retrieve data: " + error.getMessage();
                });
    }
}
```

`exceptionally()` turns an error into an alternative result. Only use a fallback if business rules permit it; otherwise, let the future remain exceptional or translate it into a meaningful business exception. When you want to log an error while preserving the original result or failure, `whenComplete()` is usually more appropriate.

HTTP error statuses such as 404 or 500 do not automatically cause `send()` or `sendAsync()` to fail. They are still normal HTTP responses; the application must inspect `statusCode()` and decide how to handle them.

## 11. Choosing `BodyHandler` by Response Size and Usage

`BodyHandlers.ofString()` is convenient for JSON or small responses, but it reads the entire body into memory. For large responses or data that needs streaming processing, choose an appropriate handler such as `ofInputStream()` or a specialized body subscriber.

```java
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

class StreamingResponseExample {
    static void fetchStream() throws Exception {
        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://example.com/large-file"))
                .GET()
                .build();

        HttpResponse<InputStream> response = SharedHttpClient.CLIENT.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream body = response.body()) {
            // Read incrementally and write to an appropriate destination.
            body.transferTo(System.out);
        }
    }
}
```

When using `ofInputStream()`, the application is responsible for closing the stream to release resources. Check the status code before processing the body in the expected format and do not keep the stream open longer than necessary.

## 12. When to Choose Which Approach?

| Scenario | Suitable Choice | Reason |
|---|---|---|
| Code processes requests sequentially, waits on lots of I/O, and needs to stay readable | `send()` on virtual threads | Preserves simple blocking style with high concurrency for I/O workloads |
| Need to combine multiple independent HTTP calls and aggregate results | `sendAsync()` | Uses `allOf`, `thenCombine`, `thenCompose` to coordinate futures |
| Running on an event loop or a thread where blocking is disallowed | `sendAsync()` | Returns control to the caller instead of waiting for the response |
| Pipeline already uses `CompletableFuture` | `sendAsync()` | Integrates directly into the asynchronous processing chain |
| Need streaming or large bodies | Choose an appropriate `BodyHandler`; can be combined with either API | Deciding how to handle the body is just as important as how the request is sent |
| Need CPU-bound processing after the response | Offload the processing step to a suitable executor | Avoids stalling the thread completing the HTTP exchange |

Do not choose `sendAsync()` simply because the name sounds more modern. If the application already uses virtual threads and straightforward blocking code, `send()` can be the simpler option. Conversely, if asynchronous composition is needed or code runs in a non-blocking environment, `sendAsync()` fits better.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling `send()` on an event loop or non-blocking thread | Blocks processing of other events | Use `sendAsync()` or offload blocking calls to an appropriate worker |
| Calling `sendAsync()` and immediately calling `join()` on the same thread | Loses most of the benefit of asynchronous composition | Continue the pipeline or wait only at the boundary where the result is needed |
| Creating a new `HttpClient` for every request | Misses out on client reuse and connection management | Use a shared client at the service/app level |
| Assuming HTTP status 4xx/5xx automatically throws an exception | Misses business errors in the response | Inspect `statusCode()` |
| Setting a timeout only on `Future.get()` | The HTTP exchange may continue running | Configure timeout on `HttpRequest` and handle cancellation |
| Assuming `cancel(true)` guarantees stopping the server | The server may have already received and continued processing the request | Use idempotency and server-side business safeguards |
| Running long blocking callbacks with `thenApply()` | Can occupy the thread completing the future | Use `thenApplyAsync()` with an appropriate executor |
| Reading large responses with `ofString()` | Increases heap pressure | Choose a streaming `BodyHandler` and close the stream |

## 14. Production Readiness Checklist

1. Is `HttpClient` reused rather than created anew for every request?
2. Was `send()` on virtual threads or `sendAsync()` chosen based on the actual processing model?
3. Are appropriate connect timeouts and request timeouts configured?
4. Are status codes, headers, and bodies checked according to the API contract?
5. With `sendAsync()`, do callbacks avoid long blocking on the future-completing thread?
6. If a separate executor is needed for callbacks, is that executor's lifecycle properly managed?
7. Is cancellation understood to be best-effort, and do side effects have appropriate idempotency?
8. Are large response bodies handled via streaming with proper resource closing?
9. Does the HTTP call's deadline fit within the overall business request deadline?
10. Are concurrency limits and backpressure appropriate for downstream services?

## Conclusion

`HttpClient.send()` is a blocking API suited to sequential code running on virtual threads when you want readable I/O handling. `sendAsync()` returns a `CompletableFuture`, suited when composition, fan-out across multiple requests, or integration with non-blocking flows is required. Both require proper timeouts, status-code checks, error handling, and resource limits. Cancellation is only a best-effort request for the HTTP exchange; applications must still protect side effects and manage response body lifecycles. Choose the API based on your actual processing model rather than assuming asynchronous is always better than blocking on virtual threads.
