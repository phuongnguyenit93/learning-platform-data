# Synchronous send and Asynchronous sendAsync with CompletableFuture

`java.net.http.HttpClient` provides two ways to send a request: synchronous `send()` and asynchronous `sendAsync()`. Both share `HttpRequest`, `HttpResponse`, and `BodyHandler`; the main difference is how the program waits for the result and chains subsequent processing steps.

The `HttpClient` API was standardized in Java 11 and remains the current HTTP client API in JDK 26. When writing new code, prefer `java.net.http.HttpClient` over legacy HTTP approaches. Reuse a single `HttpClient` across multiple requests because each client typically manages its own connection pool; repeatedly creating new clients reduces connection reuse.

## 1. Preparing HttpClient and HttpRequest

`HttpClient` is created with a builder. Once built, a client is immutable and can be used concurrently for multiple requests. Each request specifies its URI, method, headers, body publisher, and timeout if needed.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;

public class HttpClientSetup {
    public static void main(String[] args) {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NORMAL)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/products"))
                .timeout(Duration.ofSeconds(15))
                .header("Accept", "application/json")
                .GET()
                .build();
    }
}
```

In this example:

- `connectTimeout` limits the time allowed to establish a connection.
- `HttpRequest.Builder.timeout` limits the time spent waiting for the request's response.
- `followRedirects` defines the redirect handling policy.
- `Accept` advertises the media type the application wants to receive.

`HttpClient` can be shared across multiple services or requests. `HttpRequest` is immutable after building; it can be re-sent when business logic permits and its `BodyPublisher` supports re-subscribing.

## 2. Sending Synchronous Requests with `send()`

`send(request, bodyHandler)` blocks the calling thread until the request is sent and the response is processed according to the `BodyHandler`. The method returns `HttpResponse<T>` directly.

Example reading the response as a string:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class SyncHttpExample {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        HttpClient client = HttpClient.newHttpClient();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/products"))
                .timeout(Duration.ofSeconds(15))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("Status: " + response.statusCode());
        System.out.println("Version: " + response.version());
        System.out.println("Body: " + response.body());
    }
}
```

`send()` declares two main checked exceptions:

- `IOException`: an I/O error while sending or receiving the response, or the client has been shut down.
- `InterruptedException`: the waiting thread was interrupted.

When interrupted, the built-in `HttpClient` attempts to cancel the HTTP exchange, though it does not guarantee that the request was not already sent or that the server has not started processing it.

If the current layer needs to handle the interruption, preserve the interrupt status after catching the exception:

```java
try {
    return client.send(request, HttpResponse.BodyHandlers.ofString());
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("HTTP request was interrupted", e);
}
```

Use `send()` only when blocking for the result is appropriate for the current thread, such as in a synchronous background task or a command-line tool. Avoid calling `send()` on a UI thread or event loop that must continue processing other work.

## 3. Choosing the Right `BodyHandler`

Every call to `send()` or `sendAsync()` must pass an `HttpResponse.BodyHandler<T>`. The `BodyHandler` determines how the response body is consumed and also determines the type `T` of `HttpResponse<T>`.

| BodyHandler | Body Type | Appropriate Use Case |
| --- | --- | --- |
| `BodyHandlers.ofString()` | `String` | Moderate-sized JSON or text; the entire body is read before the response is returned |
| `BodyHandlers.ofByteArray()` | `byte[]` | Small binary content that needs to be processed directly in memory |
| `BodyHandlers.ofFile(path)` | `Path` | File downloads; when the response returns, the body has been written to the file |
| `BodyHandlers.ofInputStream()` | `InputStream` | Streaming reads; the response may return as soon as headers are received while the body is still arriving |
| `BodyHandlers.ofLines()` | `Stream<String>` | Line-by-line text processing; the stream must be closed |
| `BodyHandlers.discarding()` | `Void` | Only status/headers are needed and you want to discard the response body |

`ofString()` uses the charset in the `Content-Type` header; if the header has no charset or the charset is unsupported, UTF-8 is used. For large bodies, do not default to buffering everything into a `String` or `byte[]`; consider `ofFile()` or a streaming handler.

File download example:

```java
Path destination = Path.of("downloads", "report.pdf");

HttpResponse<Path> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofFile(destination)
);

System.out.println("Saved to: " + response.body());
```

Streaming read example requiring resource cleanup:

```java
HttpResponse<InputStream> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofInputStream()
);

Path destination = Path.of("downloads", "report.pdf");
Files.createDirectories(destination.getParent());

try (InputStream body = response.body()) {
    Files.copy(body, destination, StandardCopyOption.REPLACE_EXISTING);
}
```

This snippet requires importing `InputStream`, `Files`, `Path`, and `StandardCopyOption` from `java.io`/`java.nio.file`.

With `ofInputStream()`, `ofLines()`, or `ofPublisher()`, the response may be returned before the body is fully consumed. The application must read the stream to the end or close/cancel it to release resources and allow the HTTP exchange to complete.

## 4. Sending Asynchronous Requests with `sendAsync()`

`sendAsync(request, bodyHandler)` returns a `CompletableFuture<HttpResponse<T>>`. It gives the program a future to attach follow-up stages and continue doing other work without waiting for the response at the call site.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public class AsyncHttpExample {
    public static void main(String[] args) {
        HttpClient client = HttpClient.newHttpClient();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/products"))
                .timeout(Duration.ofSeconds(15))
                .header("Accept", "application/json")
                .GET()
                .build();

        CompletableFuture<HttpResponse<String>> responseFuture =
                client.sendAsync(
                        request,
                        HttpResponse.BodyHandlers.ofString()
                );

        CompletableFuture<String> bodyFuture = responseFuture
                .thenApply(HttpResponse::body);

        CompletableFuture<Void> done = bodyFuture.thenAccept(System.out::println)
                .exceptionally(error -> {
                    System.err.println("Request failed: " + error);
                    return null;
                });

        // Waiting point at the end of a CLI program so the JVM does not exit before the callback runs.
        // In a server or lifecycle-managed app, return or compose stages instead of blocking.
        done.join();
        client.close(); // Close the client after requests have completed.
    }
}
```

`thenApply` transforms the result from `HttpResponse<String>` to `String`. `thenAccept` consumes the result to perform an action and produces a `Void` stage. `exceptionally` handles errors and returns a fallback value to complete the downstream stage. `done.join()` in this example is used only at the end of a CLI program to wait for the pipeline; avoid this kind of blocking inside callbacks or event loops.

Do not call `join()` or `get()` immediately after `sendAsync()` if the goal is to keep the current thread non-blocking. Doing so immediately waits for the future to finish and loses the benefit of asynchronous composition.

## 5. Composing Steps with CompletableFuture

`CompletableFuture` lets you express dependencies between steps without deeply nested callbacks. Commonly used methods:

| Method | Meaning | When to Use |
| --- | --- | --- |
| `thenApply` | Transforms result `T` into `U` | Parsing JSON, extracting body, mapping DTOs |
| `thenAccept` | Consumes result and runs an action, returning a `Void` stage | Logging, updating results, sending internal notifications |
| `thenRun` | Runs an action without needing the previous result | Cleaning up state or recording completion |
| `thenCompose` | Chains a new stage created from the previous stage's result | A second request depends on data from the first response |
| `thenCombine` | Combines results of two independent stages when both complete normally | Merging data from two APIs |
| `allOf` | Completes when all input futures complete | Waiting for a group of independent requests |
| `exceptionally` | Converts an error into a fallback result | Fallback when a request fails |
| `handle` | Handles both result and error | Normalizing outcomes into a common type |
| `whenComplete` | Observes result/error without intending to change the outcome | Logging, metrics, tracing |

### Sequential Chaining with `thenCompose`

Suppose the first endpoint returns a numeric product ID, and the second request needs that ID to fetch details:

```java
CompletableFuture<HttpResponse<String>> detailFuture =
        client.sendAsync(
                HttpRequest.newBuilder()
                        .uri(URI.create("https://api.example.com/featured-id"))
                        .GET()
                        .build(),
                HttpResponse.BodyHandlers.ofString()
        )
        .thenApply(response -> {
            if (response.statusCode() < 200 || response.statusCode() >= 300) {
                throw new IllegalStateException(
                        "Featured ID request failed: " + response.statusCode()
                );
            }
            return Integer.parseInt(response.body().trim());
        })
        .thenCompose(productId -> {
            HttpRequest detailRequest = HttpRequest.newBuilder()
                    .uri(URI.create(
                            "https://api.example.com/products/" + productId
                    ))
                    .GET()
                    .build();

            return client.sendAsync(
                    detailRequest,
                    HttpResponse.BodyHandlers.ofString()
            );
        });
```

`thenCompose` receives `productId`, creates a new request, and returns the future for that request. The final result is `CompletableFuture<HttpResponse<String>>`, not `CompletableFuture<CompletableFuture<HttpResponse<String>>>`. Using `thenApply` with a function that returns a future would produce nested futures.

### Running Independent Requests in Parallel

When two APIs do not depend on each other's data, launch both first and then combine their results:

```java
CompletableFuture<HttpResponse<String>> productsFuture =
        client.sendAsync(productsRequest, HttpResponse.BodyHandlers.ofString());

CompletableFuture<HttpResponse<String>> categoriesFuture =
        client.sendAsync(categoriesRequest, HttpResponse.BodyHandlers.ofString());

CompletableFuture<List<String>> resultFuture =
        productsFuture.thenCombine(categoriesFuture, (products, categories) -> {
            if (products.statusCode() < 200 || products.statusCode() >= 300
                    || categories.statusCode() < 200 || categories.statusCode() >= 300) {
                throw new IllegalStateException("An API returned an error status");
            }
            return List.of(products.body(), categories.body());
        });

resultFuture.thenAccept(results -> {
    System.out.println("Products: " + results.get(0));
    System.out.println("Categories: " + results.get(1));
});
```

`thenCombine` is convenient when combining just two results. For multiple requests, `allOf` returns a `CompletableFuture<Void>` that completes once all futures have completed:

```java
CompletableFuture<Void> all = CompletableFuture.allOf(
        productsFuture,
        categoriesFuture
);

CompletableFuture<List<String>> allBodies = all.thenApply(ignored ->
        List.of(productsFuture.join().body(), categoriesFuture.join().body())
);
```

In this example, `join()` is called inside the stage after `allOf`, so both input futures have already completed before their results are retrieved. If either future completes exceptionally, `allOf` also completes exceptionally and the `thenApply` step does not run normally.

## 6. Handling HTTP Status Codes and Asynchronous Errors

Do not confuse HTTP errors with transport failures. A response with status `404`, `401`, or `500` is still a valid `HttpResponse`; the future usually completes normally. The application must inspect `statusCode()` itself to decide whether the response counts as a success.

```java
CompletableFuture<String> bodyFuture = client.sendAsync(
        request,
        HttpResponse.BodyHandlers.ofString()
).thenApply(response -> {
    if (response.statusCode() < 200 || response.statusCode() >= 300) {
        throw new IllegalStateException(
                "HTTP status: " + response.statusCode()
        );
    }
    return response.body();
}).exceptionally(error -> {
    Throwable cause = error.getCause() != null ? error.getCause() : error;
    System.err.println("Could not load response: " + cause.getMessage());
    return "";
});
```

Common exceptions:

- `IOException`: network failure, body read/write error, or client already shut down. When handled via `CompletableFuture`, the error typically appears as an exceptional completion.
- `HttpTimeoutException`: the request did not receive its response within the configured timeout.
- `HttpConnectTimeoutException`: failed to establish a connection within the connect timeout.
- `CancellationException`: the future was canceled.
- `CompletionException`: wrapper commonly seen when retrieving an exceptional result with `join()` or inside stage callbacks.

There are three common error-handling patterns:

```java
// Convert an error into a fallback value only
future.exceptionally(error -> fallbackValue);

// Handle both normal result and error, producing a new value
future.handle((value, error) -> {
    if (error != null) {
        return fallbackValue;
    }
    return transform(value);
});

// Observe for logging/metrics; preserve the stage's result or error
future.whenComplete((value, error) -> {
    if (error != null) {
        logger.warn("HTTP operation failed", error);
    }
});
```

`exceptionally` and `handle` can recover the pipeline by returning a value. `whenComplete` is suited for side effects like logging; if its callback throws an exception, the returned stage can also complete exceptionally.

## 7. Timeouts, get/join, and Canceling Requests

### Request and Connection Timeouts

The two timeouts have different scopes:

- `HttpClient.Builder.connectTimeout(Duration)`: limits the time allowed to establish a connection.
- `HttpRequest.Builder.timeout(Duration)`: limits the time spent waiting for the request's response.

Example:

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/data"))
        .timeout(Duration.ofSeconds(10))
        .GET()
        .build();
```

Setting a timeout on the request is the direct way to bound the HTTP exchange duration. If no request timeout is set, there is no `HttpRequest`-imposed limit on waiting for the response.

### Retrieving Results with `get()` or `join()`

Both methods block the calling thread until the future completes:

| Method | Exception on Failure | Characteristics |
| --- | --- | --- |
| `get()` | `ExecutionException`, and may also throw `InterruptedException` | Suitable when checked exceptions need handling or waiting with a timeout via the `get(timeout, unit)` overload |
| `join()` | `CompletionException` | Declares no checked exceptions, convenient at synchronous boundaries or in tests |

Example:

```java
try {
    HttpResponse<String> response = responseFuture.get(
            12,
            TimeUnit.SECONDS
    );
    System.out.println(response.body());
} catch (ExecutionException e) {
    System.err.println("Request failed: " + e.getCause());
} catch (TimeoutException e) {
    System.err.println("Waiting for the future timed out");
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
}
```

`get(timeout, unit)` only limits how long the `get` call itself waits; it does not configure an HTTP request timeout. If the wait expires, `TimeoutException` is thrown to the caller while the future may still be running. Use request timeout if you want to bound the HTTP exchange.

Do not call `get()` or `join()` inside an asynchronous callback to wait on another future that may depend on the same executor; this can cause starvation or deadlock. Use `thenCompose`, `thenCombine`, or `allOf` to express dependencies.

### Canceling a Future

```java
CompletableFuture<HttpResponse<String>> pending = client.sendAsync(
        request,
        HttpResponse.BodyHandlers.ofString()
);

// When the business logic no longer needs the result
boolean cancellationRequested = pending.cancel(true);
```

With the JDK's built-in `HttpClient`, the returned future is cancelable, and `cancel(true)` attempts to cancel the HTTP exchange to release resources. However, there is no exact guarantee as to when cancellation takes effect. The request may already have been sent and the server may already have begun processing it before the client receives the cancel signal. Therefore, do not rely on cancellation as a guarantee that a server-side write operation has not occurred.

## 8. Executors and Callback Execution Threads

`sendAsync()` does not mean every request always spawns a new thread. The built-in `HttpClient` uses the client's executor or an internal executor to run asynchronous tasks. If no executor is configured, `client.executor()` may return `Optional.empty()` even though the implementation still has a non-public default executor.

Callbacks without the `Async` suffix, such as `thenApply` or `thenAccept`, may run on the thread that completed the current future or on the thread registering the callback if the future has already completed. Methods with the `Async` suffix allow offloading callbacks to asynchronous execution. For CPU-heavy processing or blocking work, specify a dedicated executor:

```java
ExecutorService cpuExecutor = Executors.newFixedThreadPool(4);

CompletableFuture<ParsedResult> parsedFuture = client.sendAsync(
        request,
        HttpResponse.BodyHandlers.ofString()
).thenApplyAsync(response -> parseResponse(response.body()), cpuExecutor);
```

`parseResponse` is an application data-processing function. Manage the lifecycle of `cpuExecutor` and shut it down only after the stages using it have completed. Avoid performing long blocking operations in callbacks without specifying an executor, as this can delay other work.

## 9. Managing the HttpClient Lifecycle

`HttpClient` is immutable and designed for reuse. Create the client at application or service scope and use it for multiple requests, rather than creating one client per API call.

Since JDK 21, `HttpClient` implements `AutoCloseable`. On JDK 26, you can close the client when the service stops:

```java
HttpClient client = HttpClient.newHttpClient();

// Send and process requests while the service is active.

client.close();
```

`close()` initiates an orderly shutdown: already-submitted requests are allowed to finish, the client rejects new requests, and the method waits for operations to terminate. If using try-with-resources, ensure asynchronous requests are awaited or their pipelines are designed to finish within the resource-management scope. With streaming bodies, always close or consume the stream; leaving a stream open may prevent the request from being considered complete and stall shutdown.

## 10. Choosing Between send and sendAsync

| Scenario | Recommended Choice | Reason |
| --- | --- | --- |
| Simple background task needing the response immediately for the next step | `send()` | Calling thread waits directly; code is straightforward and exception handling is clear |
| UI or server event loop that must continue accepting work | `sendAsync()` | Does not block the calling thread while waiting on the network |
| Calling multiple independent APIs | `sendAsync()` with `thenCombine` or `allOf` | Can initiate requests upfront and merge results upon completion |
| Second request depends on previous response | `sendAsync()` with `thenCompose` | Chains the pipeline without blocking for intermediate results |
| Downloading large files or streaming responses | Either works; choose the right `BodyHandler` | `ofFile` or a streaming handler avoids holding the entire body in memory |
| Tests or synchronous boundaries needing a result | `send()` or deliberately awaiting the future | Easy to locate wait points and handle errors |

Do not choose asynchronous execution merely because you assume it is always faster. If an application makes a single request and needs the result immediately, `send()` is usually clearer. `sendAsync()` shines when the calling thread must keep working, multiple requests can run independently, or processing steps can be composed into a pipeline.

## Key Takeaways

- `send()` blocks the calling thread and returns `HttpResponse<T>`; handle `IOException` and `InterruptedException`.
- `sendAsync()` returns `CompletableFuture<HttpResponse<T>>`; use `CompletionStage` methods to transform, compose, or handle errors.
- HTTP 4xx/5xx statuses are still normal responses; check `statusCode()` yourself.
- `BodyHandler` determines the body type and when the response is considered finished.
- Use `thenCompose` for sequentially dependent steps; `thenCombine` or `allOf` for independent requests.
- `get()` and `join()` both block; avoid calling them inside callbacks to wait on other work.
- Cancellation is best-effort; it does not guarantee the server has not received or processed the request.
- Reuse `HttpClient`, close streams when using streaming handlers, and close the client when the service shuts down.

## References

- [HttpClient, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html) — `send`, `sendAsync`, executor, cancellation, and client lifecycle.
- [HttpResponse.BodyHandlers, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — body handling strategies, streaming, and files.
- [HttpRequest, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpRequest.html) — timeouts and request configuration.
- [HttpResponse, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpResponse.html) — status, headers, body, and protocol version.
- [Package `java.net.http`, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/package-summary.html) — executor behavior and current HTTP client APIs.
- [CompletableFuture, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletableFuture.html) — composition, exceptions, cancellation, `get()`, and `join()`.
- [CompletionStage, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletionStage.html) — contract for stage-combining operations.
