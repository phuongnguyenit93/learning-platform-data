# CompletableFuture<HttpResponse<T>> from HttpClient.sendAsync — Asynchronous HTTP in Java 11+

> **Topic:** Asynchronous HTTP. Since Java 11, `java.net.http.HttpClient` provides `sendAsync` to send an HTTP request and receive a `CompletableFuture<HttpResponse<T>>`. This API remains the standard supported mechanism on modern JDKs. The focus of this lesson is understanding the **Future containing the response**, how to handle status/body, compose tasks, handle errors, and manage resources **without blocking the calling thread immediately at send time**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Clearly distinguish between `send` (synchronous) and `sendAsync` (asynchronous) in the Java HTTP Client.
2. Explain the generic `CompletableFuture<HttpResponse<T>>` and how `BodyHandler<T>` determines the type `T`.
3. Send asynchronous GET/POST requests and retrieve `statusCode()`, `headers()`, and `body()` when the response is ready.
4. Use `thenApply`, `thenCompose`, `thenCombine`, and `allOf` to transform and coordinate multiple HTTP requests without calling `join()` prematurely.
5. Understand `exceptionally`, `handle`, `whenComplete`, and how I/O/timeout exceptions are propagated through a Future.
6. Distinguish between `join`, `get`, and `get(timeout, unit)`; understand why an "asynchronous" operation can still block at the step of waiting for the result.
7. Apply `HttpRequest.timeout`, `HttpClient.connectTimeout`, `CompletableFuture.orTimeout`, cancellation, and concurrency limits accurately.
8. Implement a complete Java 11+ program using a local HTTP server to verify results deterministically without depending on the Internet.

## 2. Return Structure: Why `CompletableFuture<HttpResponse<T>>`?

Abbreviated API signature:

~~~java
<T> CompletableFuture<HttpResponse<T>> sendAsync(
        HttpRequest request,
        HttpResponse.BodyHandler<T> responseBodyHandler
);
~~~

This is an **API signature for reading**, not a standalone runnable snippet. `T` is the response body type provided by `BodyHandler<T>`. `CompletableFuture<X>` describes **a result of type X that will become available later**, which may complete normally or exceptionally.

Layer breakdown:

~~~text
CompletableFuture<HttpResponse<T>>
|               |            |
|               |            +-- Body type determined by BodyHandler
|               +--------------- HTTP response: status, headers, URI, body...
+------------------------------- Future result, not necessarily ready yet
~~~

Examples:

~~~java
CompletableFuture<HttpResponse<String>> textFuture =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));

CompletableFuture<HttpResponse<byte[]>> bytesFuture =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofByteArray());

CompletableFuture<HttpResponse<Void>> ignoredFuture =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.discarding());
~~~

These **three illustrative snippets** assume `client` and `request` already exist and the classes are imported. Note that the requests above may be sent **three times** if all three lines are executed, rather than being three views on the same HTTP exchange.

| BodyHandler | Type `T` | When the Future completes normally |
| --- | --- | --- |
| `ofString(charset)` | `String` | `HttpResponse<String>` contains the decoded text body |
| `ofByteArray()` | `byte[]` | `HttpResponse<byte[]>` contains the body byte array |
| `discarding()` | `Void` | `HttpResponse<Void>`, body is usually `null`; metadata remains available |
| `ofFile(path)` | `Path` | `HttpResponse<Path>`, body is written to a file |
| `ofInputStream()` | `InputStream` | `HttpResponse<InputStream>`, caller must still read/close the stream |

**Important note:** with `BodyHandlers.ofInputStream()`, the Future can complete once headers/status are received, **before the entire body has been read**. `CompletableFuture` completion does not always mean "all bytes have been downloaded"; that depends on the handler. With `ofString` and `ofByteArray`, the body has been accumulated into the result when the Future completes.

## 3. Where Is `sendAsync` Actually Asynchronous?

Comparison:

~~~java
// Synchronous: the current thread waits for send to return a response or error.
HttpResponse<String> sync = client.send(
        request,
        HttpResponse.BodyHandlers.ofString());

// Asynchronous: immediately receives a Future representing the upcoming result.
CompletableFuture<HttpResponse<String>> future = client.sendAsync(
        request,
        HttpResponse.BodyHandlers.ofString());
~~~

This is an **illustrative snippet**, not a standalone program. `send` requires handling `IOException` and `InterruptedException` directly; network errors in `sendAsync` are normally translated into an exceptional completion state of the Future.

Timeline:

~~~text
Calling thread:   build request -- sendAsync -- do other work -- attach callback
                                      |                                 |
                                      v                                 |
HTTP Client:                      send / receive status / headers / body|
                                      |                                 |
                                      +---- complete CompletableFuture -+
                                                                        |
                                                                        v
                                                           thenApply / handle ...
~~~

Key points to understand:

- `sendAsync` **returns immediately with a `CompletableFuture`**, without actively waiting for the entire response in a synchronous call style.
- A `CompletableFuture` may be incomplete, completed normally, cancelled, or completed exceptionally. Because the network can respond very fast, **do not assume `future.isDone()` is always `false` right after `sendAsync`**.
- `sendAsync` prevents the caller from blocking when **initiating the request**. If you immediately call `future.join()` or `get()`, the caller will still wait at that step.
- `CompletableFuture` does not by default create "one dedicated thread per HTTP request". The Java HTTP Client performs I/O according to its implementation; callbacks such as `thenApply` or `thenApplyAsync` also have different execution rules.
- The returned Future can be transformed, combined, or chained to model dependent or independent HTTP tasks.

**Rule:** if you want to benefit from concurrency, **initiate independent requests first** and combine results **afterward**; do not `join` each request immediately after sending it.

## 4. Creating a Client, Request, and Sending an Asynchronous GET

Common API usage:

~~~java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .build();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.com/items/42"))
        .timeout(Duration.ofSeconds(10))
        .header("Accept", "application/json")
        .GET()
        .build();

CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));

CompletableFuture<String> bodyFuture = future.thenApply(response -> {
    if (response.statusCode() < 200
            || response.statusCode() >= 300) {
        throw new IllegalStateException(
                "Unexpected HTTP status: " + response.statusCode());
    }
    return response.body();
});
~~~

This is an **illustrative snippet inside a method** with `HttpClient`, `HttpRequest`, `HttpResponse`, `URI`, `Duration`, `StandardCharsets`, and `CompletableFuture` imported. `api.example.com` is a sample address, **not guaranteed to have a live endpoint**, and has no fixed stdout.

Why separate the two Futures?

- `future` represents the **HTTP response**, including status `404` or `500` if communication succeeded.
- `bodyFuture` transforms the response into the **body text** after validating the status **according to application rules**. If the status is unacceptable, `thenApply` throws an error causing `bodyFuture` to complete exceptionally.
- `thenApply` does not run before `future` completes normally, though it may execute on the thread that completes the Future or another thread participating in completion. Do not assume it runs on a UI thread, main thread, or any specific thread.
- `CompletableFuture<HttpResponse<String>>` is different from `CompletableFuture<String>`. Using `thenApply(HttpResponse::body)` correctly transforms the data type, but if you do not check the status, you might inadvertently treat a `404` body as a success.

### POST Also Returns the Same Future Shape

~~~java
String json = "{\"name\":\"An\"}";

HttpRequest post = HttpRequest.newBuilder(
        URI.create("https://api.example.com/items"))
        .timeout(Duration.ofSeconds(10))
        .header("Content-Type", "application/json; charset=UTF-8")
        .POST(HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8))
        .build();

CompletableFuture<HttpResponse<String>> created = client.sendAsync(
        post, HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8));
~~~

This is an **illustrative snippet**, not connecting to a real service. `BodyPublishers.ofString` only converts the string to bytes for sending; it **does not automatically set `Content-Type: application/json`**. If a network error or timeout occurs after the POST has begun, **do not conclude the server has not processed it**. Retries must follow the API's idempotency policy.

## 5. Complete Java 11+ Program: Combining Two Futures and Handling Errors

The example runs a local HTTP server on `127.0.0.1`; the server returns three responses:

- `GET /alpha` → status 200, body `alpha`.
- `GET /beta` → status 200, body `beta`.
- Any other path → status 404, body `missing`.

The client sends `/alpha` and `/beta` **asynchronously**, then uses `thenCombine` to combine the two results. A `/missing` request demonstrates converting a status into a business exception and recovering with `exceptionally`. It also illustrates different `T` types from two `BodyHandlers`.

Create the file **`AsyncSendDemo.java`**:

~~~java
import com.sun.net.httpserver.HttpServer;

import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public class AsyncSendDemo {
    static HttpRequest get(String base, String path) {
        return HttpRequest.newBuilder(URI.create(base + path))
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/", exchange -> {
            try {
                String path = exchange.getRequestURI().getPath();
                int code = ("/alpha".equals(path)
                        || "/beta".equals(path)) ? 200 : 404;

                String message = "/alpha".equals(path)
                        ? "alpha"
                        : "/beta".equals(path) ? "beta" : "missing";

                byte[] body = message.getBytes(StandardCharsets.UTF_8);
                exchange.getResponseHeaders().set(
                        "Content-Type", "text/plain; charset=UTF-8");
                exchange.sendResponseHeaders(code, body.length);

                try (OutputStream out = exchange.getResponseBody()) {
                    out.write(body);
                }
            } finally {
                exchange.close();
            }
        });

        server.start();

        try {
            String base = "http://127.0.0.1:"
                    + server.getAddress().getPort();

            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(3))
                    .version(HttpClient.Version.HTTP_1_1)
                    .build();

            // Start two independent requests before waiting for results.
            CompletableFuture<HttpResponse<String>> a =
                    client.sendAsync(
                            get(base, "/alpha"),
                            HttpResponse.BodyHandlers.ofString(
                                    StandardCharsets.UTF_8));

            CompletableFuture<HttpResponse<String>> b =
                    client.sendAsync(
                            get(base, "/beta"),
                            HttpResponse.BodyHandlers.ofString(
                                    StandardCharsets.UTF_8));

            // Combine responses after both a and b complete.
            CompletableFuture<String> combined =
                    a.thenCombine(b, (ra, rb) ->
                            ra.statusCode() + ":" + ra.body()
                            + "|" + rb.statusCode() + ":" + rb.body());

            System.out.println("combined=" + combined.join());

            // Status 404 still yields an HTTP response; the application classifies it.
            CompletableFuture<String> recovered =
                    client.sendAsync(
                            get(base, "/missing"),
                            HttpResponse.BodyHandlers.ofString(
                                    StandardCharsets.UTF_8))
                    .thenApply(response -> {
                        if (response.statusCode() != 200) {
                            throw new IllegalStateException(
                                    "HTTP " + response.statusCode());
                        }
                        return response.body();
                    })
                    .exceptionally(error -> "fallback-used");

            System.out.println("missing=" + recovered.join());

            // T here is byte[].
            CompletableFuture<HttpResponse<byte[]>> bytes =
                    client.sendAsync(
                            get(base, "/alpha"),
                            HttpResponse.BodyHandlers.ofByteArray());

            System.out.println(
                    "byteLength=" + bytes.join().body().length);

            // T here is Void, discarding the response body.
            CompletableFuture<HttpResponse<Void>> ignored =
                    client.sendAsync(
                            get(base, "/alpha"),
                            HttpResponse.BodyHandlers.discarding());

            System.out.println(
                    "discard.bodyIsNull="
                            + (ignored.join().body() == null));
        } finally {
            server.stop(0);
        }
    }
}
~~~

Compile and run on JDK 11 or later with module `jdk.httpserver`:

~~~bash
javac --add-modules jdk.httpserver AsyncSendDemo.java
java --add-modules jdk.httpserver AsyncSendDemo
~~~

When using a newer JDK and wanting the compiler to check Java 11 API/syntax, you can try `javac --release 11 --add-modules jdk.httpserver AsyncSendDemo.java` **only if that `--release`/module combination is accepted by the compiler**; otherwise, use an actual JDK 11 or an appropriate module configuration for the version in use. You do not need to change the example code to newer Java features.

**Example stdout (tested on a JDK with a local server):**

~~~text
combined=200:alpha|200:beta
missing=fallback-used
byteLength=5
discard.bodyIsNull=true
~~~

### Exact Interpretation

1. `sendAsync` for `/alpha` and `/beta` is called **before the program calls `join`**. Both requests can progress concurrently, even though the exact OS/server scheduling order is not guaranteed.
2. `thenCombine` creates a Future of type `String`: when both responses complete normally, it concatenates `200:alpha|200:beta` in the `ra`/`rb` parameter order, **regardless of which request returns first**.
3. For `/missing`, `sendAsync` receives a **404** response normally. It is the `thenApply` lambda that checks `statusCode()` and throws `IllegalStateException`. The new stage fails; `exceptionally` turns the failure into the string `fallback-used`. This is an *application-defined fallback*, not the HTTP Client automatically turning 404 into an exception.
4. `BodyHandlers.ofByteArray()` returns the `alpha` body consisting of **5 ASCII bytes**, giving `byteLength=5`.
5. `BodyHandlers.discarding()` consumes and discards the body, so `HttpResponse<Void>.body()` is `null`. It does **not** mean GET transfers no bytes; the server can still send a body.
6. `server.stop(0)` in `finally` cleans up the test server. `com.sun.net.httpserver.HttpServer` belongs to module `jdk.httpserver` for testing only; the `HttpClient` part of the lesson belongs to module `java.net.http`.
7. Each Future is joined **after** the related tasks have been initiated. Using `join` in `main` is only so a CLI program prints results in order and exits; a server/UI application usually needs to keep the asynchronous pipeline rather than blocking on the request-receiving thread.

**Note:** `exceptionally(error -> "fallback-used")` in the demo is to produce a deterministic illustrative output. In production, do **not** blindly use a fallback for all exceptions: distinguish business status codes, TLS/DNS/timeout errors, and log appropriate diagnostics without leaking secrets.

## 6. Transforming and Coordinating Futures: Choosing the Right Operator

`CompletableFuture` is powerful because one asynchronous request can serve as input to many subsequent steps. These are the stable operators available in Java 11.

| Method | Meaning | Typical result type | When to use |
| --- | --- | --- | --- |
| `thenApply(fn)` | Transforms an existing **successful result** | `CompletableFuture<R>` | Response → status, body, DTO |
| `thenAccept(action)` | Processes the result, produces no new value | `CompletableFuture<Void>` | Emit lightweight metrics/events on success |
| `thenRun(action)` | Runs an action when the stage succeeds, taking no value | `CompletableFuture<Void>` | Trigger next step without needing the response |
| `thenCompose(fn)` | Function returns another Future; **flattens** two Futures | `CompletableFuture<R>` | Request B needs data from response A |
| `thenCombine(other, fn)` | Combines **two** independent stages once both finish | `CompletableFuture<R>` | Merge two responses |
| `CompletableFuture.allOf(...)` | Completes when **every** Future in the set completes | `CompletableFuture<Void>` | Wait for many requests and read individual results |
| `CompletableFuture.anyOf(...)` | Completes with the first Future to complete, normally or exceptionally | `CompletableFuture<Object>` | Race multiple results if meaningful by design |
| `exceptionally(fn)` | Recovers when the previous stage fails | `CompletableFuture<T>` | Controlled fallback value |
| `handle(fn)` | Receives **both result and error** and produces a new result | `CompletableFuture<R>` | Normalize into Success/Error representation |
| `whenComplete(action)` | Observes result/error but normally **does not alter** them | `CompletableFuture<T>` | Logging, metrics, cleanup |
| `thenApplyAsync(fn, executor)` | Executes transformation on an appropriate executor | `CompletableFuture<R>` | Significant parsing/computation that should be offloaded |

### 6.1. `thenApply`: Turning a Response into Business Data

~~~java
CompletableFuture<Integer> statusFuture =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.discarding())
        .thenApply(HttpResponse::statusCode);
~~~

Illustrative example. The type after `thenApply` is `CompletableFuture<Integer>` rather than `CompletableFuture<HttpResponse<Void>>`. If the HTTP Client receives 404, the integer result is still **404** because the lambda does not treat it as an exception.

To accept only 2xx:

~~~java
CompletableFuture<String> bodyFuture =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8))
        .thenApply(response -> {
            int status = response.statusCode();
            if (status < 200 || status >= 300) {
                throw new IllegalStateException(
                        "HTTP status=" + status);
            }
            return response.body();
        });
~~~

This is **application logic**, not automatic behavior of `sendAsync`.

### 6.2. `thenCompose`: Subsequent Request Depends on Previous Request

Suppose the first request fetches an ID, and the second request needs that ID. Outline of a method (requires defining `lookupRequest`, `detailsUriFor`, `client`, and validating returned data):

~~~java
CompletableFuture<HttpResponse<String>> first =
        client.sendAsync(
                lookupRequest,
                HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));

CompletableFuture<HttpResponse<String>> details =
        first.thenCompose(response -> {
            if (response.statusCode() != 200) {
                return CompletableFuture.failedFuture(
                        new IllegalStateException("Lookup failed"));
            }

            String id = response.body();
            URI detailsUri = detailsUriFor(id);

            HttpRequest next = HttpRequest.newBuilder(detailsUri)
                    .GET()
                    .build();

            return client.sendAsync(
                    next,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));
        });
~~~

**Illustrative snippet, not a standalone program.** `CompletableFuture.failedFuture(...)` has existed since Java 9, so it works with Java 11.

Why is `thenCompose` needed?

- The lambda creates **another Future** (the second HTTP request).
- `thenCompose` flattens `CompletableFuture<CompletableFuture<HttpResponse<String>>>` into `CompletableFuture<HttpResponse<String>>`.
- The second request is **initiated only after** the first response is ready and passes the status check.
- Do not use `thenApply` and then `join` a Future inside the callback: that easily causes accidental thread blocking and breaks the asynchronous model.

### 6.3. `thenCombine`: Two Independent Requests

~~~java
CompletableFuture<String> names =
        firstResponse.thenCombine(secondResponse,
                (a, b) -> a.body() + ", " + b.body());
~~~

Assume `firstResponse` and `secondResponse` both have type `CompletableFuture<HttpResponse<String>>` and have already been sent. `thenCombine` waits for both to finish normally. If one fails, the combined pipeline normally completes exceptionally instead of invoking the combiner function.

If you want to collect **partial success**, handle errors/fallbacks on each branch **before** combining, rather than relying on `thenCombine` to decide that one branch is "good enough".

### 6.4. `allOf`: Multiple Requests, Result Data Remains in Each Future

~~~java
CompletableFuture<HttpResponse<String>> a =
        client.sendAsync(requestA,
                HttpResponse.BodyHandlers.ofString());
CompletableFuture<HttpResponse<String>> b =
        client.sendAsync(requestB,
                HttpResponse.BodyHandlers.ofString());

CompletableFuture<Void> done = CompletableFuture.allOf(a, b);

CompletableFuture<String> summary = done.thenApply(unused ->
        a.join().statusCode() + "/" + b.join().statusCode());
~~~

**Illustrative snippet** with `client`, `requestA`, and `requestB` already existing.

- `allOf` **does not produce a list of `HttpResponse`s**; it gives a `CompletableFuture<Void>` signaling completion of the set.
- When `done` completes normally, both `a` and `b` have completed normally; inside this callback, `join()` on the child Futures needs no extra waiting.
- If any child Future completes exceptionally, `allOf` completes abnormally; `summary`'s `thenApply` is not invoked as a success branch.
- Do not print or update the UI based on completion order if business logic requires the request order. Attach IDs or keep a mapping from URL/request to response.

### 6.5. async vs non-async continuation

`thenApply(fn)` may execute `fn` on the thread that completes the Future or another thread participating in completion. `thenApplyAsync(fn)` schedules the task on `CompletableFuture`'s default executor (typically `ForkJoinPool.commonPool()`), whereas the overload taking an `executor` lets you choose the pool.

~~~java
CompletableFuture<Result> parsed =
        responseFuture.thenApplyAsync(
                response -> parseAndValidate(response.body()),
                parsingExecutor);
~~~

**This is an illustrative snippet**; appropriate `Result`, `responseFuture`, and `parsingExecutor` must be present.

Use async continuations only with a reason; they also incur scheduling/thread overhead. Do **not** perform long blocking operations (disk, database, network, heavy parsing) indiscriminately inside callbacks without understanding the application's executor. If needed, use an `Executor` with bounded threads/queue and shut it down according to the application lifecycle.

## 7. Handling HTTP Status Differs from Handling Future Errors

An important distinction:

**HTTP 404 does not automatically fail a `CompletableFuture`.** If the client completes communication, the Future can **complete normally with an `HttpResponse` whose status is 404**. HTTP status errors are content that the application must classify.

~~~java
CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString());

future.thenAccept(response -> {
    int status = response.statusCode();
    if (status >= 200 && status < 300) {
        consumeSuccess(response.body());
    } else {
        consumeHttpError(status, response.body());
    }
});
~~~

**Illustrative snippet**; `consumeSuccess` and `consumeHttpError` are hypothetical methods. `thenAccept` runs only when the Future completes normally; it still receives **4xx/5xx responses** because those are not inherently I/O errors.

Conversely, a Future can **complete exceptionally** due to DNS, TCP, TLS, timeout, body decoding, I/O, or an exception thrown from a callback. Handle these using error-handling operators.

### 7.1. `exceptionally`: Providing a Fallback on Error

~~~java
CompletableFuture<String> readable =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8))
        .thenApply(response -> {
            if (response.statusCode() != 200) {
                throw new IllegalStateException("Bad status");
            }
            return response.body();
        })
        .exceptionally(error -> "unavailable");
~~~

If the request or `thenApply` fails, `exceptionally` returns the string `"unavailable"` and the new Future completes normally. However, **all error types** (including timeouts, authentication errors, and callback bugs) are also masked into that value. In real applications, fall back only when policy allows; classify the cause before choosing a fallback.

### 7.2. `handle`: Handling Both Success and Failure

~~~java
CompletableFuture<String> result =
        responseFuture.handle((response, error) -> {
            if (error != null) {
                return "network-error";
            }
            return "http-status=" + response.statusCode();
        });
~~~

Assume `responseFuture` has type `CompletableFuture<HttpResponse<String>>`. When an error is present, `response` is usually `null`; never call `response.statusCode()` before checking `error`. If the `handle` callback throws a new error, the resulting stage may also fail.

### 7.3. `whenComplete`: Observing, Not Recovering

~~~java
CompletableFuture<HttpResponse<String>> observed =
        responseFuture.whenComplete((response, error) -> {
            if (error != null) {
                System.err.println("Request failed");
            }
        });
~~~

`whenComplete` normally preserves the result or error of the source stage; it is useful for logging/metrics/cleanup rather than **replacing** `exceptionally`/`handle` to supply fallbacks. If the `whenComplete` callback itself throws an exception, understand `CompletableFuture`'s error propagation rules.

**Do not just call `future.thenAccept(...)` and drop the reference when errors matter:** if the Future completes exceptionally, the success callback will not run and you may miss failures. At minimum, attach an error branch/handler or return the Future to the caller for observation.

## 8. `join`, `get`, and How Errors Are Wrapped

When a result must be obtained at an application boundary (CLI, test, framework adapter), you can wait:

~~~java
HttpResponse<String> response = future.join();
~~~

- `join()` **blocks if the Future is not yet complete** and returns the result on success.
- For a failed Future, it typically throws **`CompletionException`** (unchecked) containing the root cause in `getCause()`. Cancellation can manifest as `CancellationException`.
- `join()` does not require declaring `throws ExecutionException` or `InterruptedException`, but that does **not** mean waiting cannot be interrupted at the task-management level or cannot fail.

If you want to use the `Future.get()` API:

~~~java
try {
    HttpResponse<String> response = future.get();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    // Exit or propagate the error per caller contract.
} catch (java.util.concurrent.ExecutionException ex) {
    Throwable original = ex.getCause();
    // Classify original and handle.
}
~~~

**Illustrative snippet**; `future` is already declared. `get()` declares checked exceptions, and `get(timeout, unit)` can also throw `TimeoutException` when **waiting too long**.

Quick table:

| Wait API | Abnormal completion error | Interruption while waiting | Has wait timeout? |
| --- | --- | --- | --- |
| `join()` | `CompletionException` typically wrapping the cause; possibly `CancellationException` | Does not declare `InterruptedException` | No timeout on `join` |
| `get()` | `ExecutionException` wrapping the cause; possibly `CancellationException` | `InterruptedException` (checked) | No, unless using the overload |
| `get(long, TimeUnit)` | `ExecutionException` / `CancellationException` | `InterruptedException` | Yes; throws `TimeoutException` for the wait |

**Note:** `future.get(2, SECONDS)` throwing `TimeoutException` **does not prove the HTTP request was cancelled**. It only means the thread waited past that duration. Separate cancellation policy, request timeout, and cleanup are required if the task is still running.

### Inspecting the Root Cause When `CompletionException` Wraps `IOException`

Example helper used inside `exceptionally`:

~~~java
static Throwable unwrapCompletion(Throwable error) {
    Throwable current = error;
    while (current instanceof java.util.concurrent.CompletionException
            && current.getCause() != null) {
        current = current.getCause();
    }
    return current;
}
~~~

**Illustrative method**; `error` may originate from network errors, TLS, timeout, callbacks, or cancellation. Do not rely on exception message text for stable classification: use exception types, HTTP status codes (when a response exists), and business context.

Do not call `join()` back-to-back like this when intending to send in parallel:

~~~java
// Easily turns work sequential by accident:
HttpResponse<String> a = client.sendAsync(reqA, handler).join();
HttpResponse<String> b = client.sendAsync(reqB, handler).join();
~~~

A better approach: create both Futures first, then use `thenCombine` or `allOf`.

## 9. Timeouts: Three Different Mechanisms

Asynchronous HTTP still requires timeouts to avoid tasks lingering indefinitely. There are **three common layers**, which do not replace one another:

| Configuration | Placed on | Meaning |
| --- | --- | --- |
| `HttpClient.Builder.connectTimeout(duration)` | Client | Maximum time to establish a new connection. Reused connections may not be affected by this threshold |
| `HttpRequest.Builder.timeout(duration)` | Request | Time limit for receiving the request's response under the Java HTTP Client contract |
| `CompletableFuture.orTimeout(n, unit)` | Future | If the Future has not completed, completes the Future **exceptionally with `TimeoutException`** at the Future's deadline |

Example:

~~~java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .build();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(10))
        .GET()
        .build();

CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));

CompletableFuture<HttpResponse<String>> bounded =
        future.orTimeout(12, TimeUnit.SECONDS);
~~~

This is an **illustrative snippet**, requiring `uri` to be declared and `TimeUnit` imported.

Important:

- `orTimeout` has existed since **Java 9**, so it works in Java 11. It returns **the same Future** after registering the timeout rule; it does not create a new request.
- The `orTimeout` deadline completes the Future with `TimeoutException`; **it is not a guarantee that the HTTP exchange is cancelled immediately, that the server has not processed it, or that the socket is closed instantaneously**.
- `HttpRequest` timeout is part of HTTP Client policy; on streaming handlers, subsequent body reading and parser processing may also need independent deadlines/limits.
- Do not call `orTimeout` on a Future shared across multiple consumers unless you intend for that deadline to alter the state of the shared Future itself.
- `HttpClient.connectTimeout` is not a substitute for request timeout and does not protect all processing stages after the connection has been established.
- The two timeout APIs can surface different exception types: HTTP timeouts are typically `HttpTimeoutException` (a subclass of `IOException`), whereas `CompletableFuture.orTimeout` uses `TimeoutException`.

### Is `completeOnTimeout` Appropriate for Fallbacks?

Java 11 has `completeOnTimeout(value, duration, unit)`: it **completes the Future normally with a given value** if the timeout expires. However, do not fabricate a "fake" `HttpResponse` just to hide errors:

~~~java
CompletableFuture<String> bodyFuture =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString())
        .thenApply(HttpResponse::body)
        .completeOnTimeout(
                "cached-or-default", 5, TimeUnit.SECONDS);
~~~

**Illustrative snippet**: use a default only when business logic genuinely permits it. It does not mean the server finished, and does not guarantee stopping an in-progress HTTP request's send/receive. For money transfers, orders, or tasks with side effects, do not silently turn a timeout into a "success" result.

## 10. Cancellation: Knowing the Limits of `cancel`

`CompletableFuture` has `cancel(boolean mayInterruptIfRunning)`, but **Future cancellation does not equate to server rollback**.

~~~java
CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString());

boolean accepted = future.cancel(true);
~~~

**Illustrative snippet**; do not assume the value of `accepted` because it depends on the Future's state at cancellation time.

- `cancel(true)` attempts to transition the Future to the cancelled state if it has not yet completed; cancellation behavior depends on the implementation/client.
- In modern JDK HTTP Client implementations, cancelling the Future returned by `sendAsync` may **attempt to cancel the HTTP exchange** and release resources. However, **there is no guarantee that cancellation happens instantaneously**.
- The server may **have already received and begun processing the request** before the client cancels; in particular, never automatically retry state-mutating requests solely because of cancellation.
- `cancel(true)` is not a reliable way to "precisely interrupt the thread running the HTTP call" in the sense of a direct `Thread.interrupt`.
- Cancelling a derived Future (for example after `thenApply`) may not mean "cancel all upstream requests" as desired. Keep a clear reference to the root Future and manage lifecycle/cancellation by design.
- On newer JDKs, implementation cancellation details are documented more explicitly than in some Java 11 docs; to write applications running across multiple JDKs, **rely only on guarantees documented by the target API/implementation** and test in a real environment.

**Safe mental model:** timeout + best-effort cancel + resource cleanup + idempotency + monitoring; never treat cancel as a server-side undo transaction.

## 11. HTTP Status, Body, and Resource Lifecycle in the Pipeline

**Three distinct error classes** must be handled separately:

1. **Pre-send request errors:** malformed URI, invalid headers, unbuildable request. Some cases throw an exception **immediately when calling the builder or `sendAsync`** (e.g., invalid request), without waiting for the Future.
2. **Unsuccessful HTTP responses:** status `400`/`404`/`429`/`500` can still complete the Future **normally**, because the server sent an HTTP response. The application inspects status and error body/schema.
3. **Communication or processing errors:** DNS/TCP/TLS/timeout/body subscriber/callback; the Future can complete **exceptionally**, and dependent stages may not run their success branch.

Incorrect example:

~~~java
client.sendAsync(request,
        HttpResponse.BodyHandlers.ofString())
        .thenApply(HttpResponse::body)  // Might be an HTTP 404 error body!
        .thenAccept(this::saveRecord);
~~~

This is an **illustration of flawed logic**, not a standalone runnable program; `saveRecord` is a hypothetical application method. Fix it by checking status before processing:

~~~java
client.sendAsync(request,
        HttpResponse.BodyHandlers.ofString())
        .thenApply(response -> {
            if (response.statusCode() != 200) {
                throw new IllegalStateException(
                        "HTTP " + response.statusCode());
            }
            return response.body();
        })
        .thenAccept(this::saveRecord);
~~~

**Illustrative code**. In real production code, return the final Future to the caller or attach error handling; do not ignore failures on `thenAccept`.

### BodyHandler and Memory

- `ofString()` and `ofByteArray()` accumulate the body in memory. If an untrusted source sends a huge response, the Future can consume lots of heap **before completing**.
- `discarding()` drops the body, yet the client may still receive all data from the server: it saves memory from retaining the body, **not necessarily bandwidth**.
- `ofInputStream()` can complete the Future once status/headers arrive; you must **read/close the stream**. Never leave the stream dangling and assume the request is released.
- `ofFile(path)` is suitable for saving large bodies to disk, but requires checking disk space, status, format, cleanup, and byte limits.
- Checking `Content-Length` from headers can help reject early; this **does not replace** actual received-byte limits or parser limits.
- If a JSON/XML/ZIP parser can allocate many objects or decompress excessively, enforce caps after decompression/parsing as appropriate, not only on the initial compressed body.

### When Limiting Response Size

If you need the body from an untrusted server, **do not** use `ofByteArray` and then check `response.body().length` to protect yourself: by then the array is already allocated. Use streaming with a byte counter, enforce the cap while reading, and close the stream if exceeded:

~~~java
CompletableFuture<HttpResponse<java.io.InputStream>> future =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofInputStream());

CompletableFuture<Long> counted =
        future.thenApplyAsync(response -> {
            try (java.io.InputStream body = response.body()) {
                byte[] buffer = new byte[8192];
                long total = 0;
                long max = 1024L * 1024L; // Example 1 MiB, trusted cap.

                while (true) {
                    long remaining = max - total;
                    int wanted = (int) Math.min(
                            buffer.length, remaining > 0 ? remaining : 1L);
                    int n = body.read(buffer, 0, wanted);
                    if (n == -1) return total;
                    if (n == 0) throw new java.io.IOException(
                            "No stream progress");
                    if (n > remaining) throw new java.io.IOException(
                            "Body limit exceeded");
                    total += n;
                }
            } catch (java.io.IOException ex) {
                throw new java.io.UncheckedIOException(ex);
            }
        }, boundedIoExecutor);
~~~

This is an **illustrative snippet** requiring `boundedIoExecutor`, `client`, and `request` to be defined; not yet a standalone program. It uses a fixed buffer and probes 1 byte when reaching the cap to detect overflow without accumulating content. **Do not place blocking body-reading I/O onto the common pool unchecked**: use an executor with appropriate limits/concurrency. `java.io.UncheckedIOException` allows checked exceptions to pass through the callback lambda; the error-handling layer must unwrap and classify it.

## 12. Concurrency Limits, Executors, and Backpressure

Sending asynchronous HTTP helps manage many requests without one blocking thread per call, **but it does not mean the number of requests can be unbounded**.

For example, sending 10,000 simultaneous requests can put pressure on: connection pools, sockets, heap, buffers, response processing, executor threads, queues, TLS, and downstream services.

**Concurrency limits** can be enforced at the application layer:

- Use a `Semaphore` or bounded queue to limit the number of active requests.
- Do not create tens of thousands of Futures first and then try to limit with `allOf`; by then the requests have already been sent.
- Release the permit when the Future finishes using `whenComplete` or an equivalent cleanup mechanism, even on failure.
- Do not block with `semaphore.acquire()` on an event-loop/UI thread; consider an asynchronous queue or appropriate coordinator.
- Set request timeouts; use circuit breakers/rate limiting when calling external systems that can overload.
- Do not create a new `HttpClient` for every request when configuration and connection pools can be reused.

### `thenApplyAsync` Does Not Make Everything Safe on Its Own

`thenApplyAsync` only dispatches the continuation onto an executor. If the continuation itself calls `readAllBytes`, parses unbounded JSON, or writes huge files, it can still exhaust memory/IO. Bound inputs and concurrency per resource.

### Using a Dedicated Executor for Heavy Callbacks

~~~java
ExecutorService parsingExecutor =
        Executors.newFixedThreadPool(4);

try {
    CompletableFuture<Result> parsed =
            responseFuture.thenApplyAsync(
                    response -> parse(response.body()),
                    parsingExecutor);

    // Return 'parsed' to the coordinator layer or wait at an appropriate boundary.
} finally {
    parsingExecutor.shutdown();
}
~~~

**Illustrative snippet**, requiring imports for `Executors`/`ExecutorService` and definitions for `Result`, `parse`, and `responseFuture`; not a standalone program. In real applications, **do not shut down the executor before tasks using it complete**; the `finally` block only illustrates lifecycle ownership. The coordinator layer must ensure related Futures have completed or been cancelled properly before closing the executor.

## 13. Testing Asynchronous Pipelines

A good test for `sendAsync` does not merely assert that the Future is non-`null`. Verify meaningful behavior:

| Scenario | Expectation |
| --- | --- |
| Server returns 200 with small text | Future completes normally, `statusCode() == 200`, body matches |
| Server returns 404 | Future still completes normally if I/O succeeds, `statusCode() == 404` |
| `thenApply` checks status and receives 404 | Downstream stage completes exceptionally with application error |
| `exceptionally` attached after failing stage | Receives fallback according to rules |
| Two independent requests with `thenCombine` | Result combined in lambda parameter order, independent of which returned first |
| `thenCompose` of two dependent requests | Second request is sent only after the first response is valid |
| `allOf` across multiple requests | Completes when all child Futures finish; results must be read from child Futures |
| HTTP timeout | Future fails with appropriate cause; check cleanup policy |
| Separate Future timeout (`orTimeout`) | Future marked timed out; do not infer server cancelled |
| Large response | Byte cap enforced while streaming; no unbounded `ofByteArray` |
| `ofInputStream` handler | Stream closed on all success/failure branches |
| Mutating request (POST) cancelled | No unconditional retry; apply idempotency/test API contract |

### Testing Independently of the Internet

The example in section 5 uses a loopback server and dynamic port, keeping results independent of DNS/TLS or public APIs. Do not use `Thread.sleep(...)` to "wait until the request is probably done" before asserting: that produces flaky tests. Wait on the Future **at the test boundary** via `get(timeout, unit)`, or compose result stages, with a finite deadline.

Example in a test (assuming `future` exists):

~~~java
HttpResponse<String> result =
        future.get(3, TimeUnit.SECONDS);

if (result.statusCode() != 200) {
    throw new AssertionError("Unexpected HTTP status");
}
~~~

This is an **illustrative snippet**, requiring handling of `InterruptedException`, `ExecutionException`, and `TimeoutException` according to the test framework. `get(timeout)` bounds the **test waiting time**, without necessarily cancelling the HTTP exchange; clean up requests/server properly on timeout.

### Testing Exceptions by Real Cause

If `join` throws `CompletionException`, the test can verify `getCause()` has the expected type (such as `HttpTimeoutException` or `IOException` under controlled conditions). Do not assert exact JDK exception message strings or rely on console output ordering from callbacks. For custom business exceptions, tests should check exact types/HTTP codes and fallback paths.

## 14. Common Design Mistakes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Calling `sendAsync(...).join()` inside each loop iteration | Accidentally serializes requests | Create multiple Futures first, compose results afterward |
| Assigning Future to Response type | Type error | `sendAsync` returns `CompletableFuture<HttpResponse<T>>`, not `HttpResponse<T>` |
| Assuming status 404 fails the Future | Error body ignored | Check `statusCode()` in the pipeline |
| Using `thenApply` instead of `thenCompose` when callback returns a Future | Produces awkward nested Futures | Use `thenCompose` to flatten |
| Assuming `allOf` returns a list of responses | Misunderstands `Void` type | Read results from child Futures after `allOf` |
| Using `whenComplete` to return a fallback | Error still propagates | Use `exceptionally` or `handle` when changing the result |
| Using `exceptionally` to catch everything and return a fake value | Hides critical security/I/O errors | Classify causes and restrict fallbacks |
| Assuming callbacks always run on the calling thread | Race conditions or blocking I/O threads | Isolate data, choose an appropriate executor |
| Using `ofByteArray`/`ofString` for unbounded bodies | High RAM usage / `OutOfMemoryError` | Use streaming/file with realistic caps |
| Thinking `orTimeout` guarantees closing connections | Request may still be running | Combine HTTP timeout, cancellation, and cleanup |
| Thinking cancel rolls back a POST | Server may have already processed it | Idempotency, state verification |
| Thinking `get(timeout)` cancels the request | Only limits wait time | Cancel/clean up separately if needed |
| Calling `response.body()` with `discarding` expecting a String | Body is `Void`, usually `null` | Use the right handler/type |
| Ignoring the final Future of a pipeline | Callback errors go unobserved | Return the Future or attach a handler |
| Creating a new client per request | Misses connection reuse | Use a long-lived client with appropriate policy |
| Sending user-supplied URLs without policy checks | Server-side SSRF risk | Validate host/scheme/port/redirects and network boundaries |

## 15. Checklist for Writing Java 11+ Async HTTP

- [ ] Use stable `java.net.http.HttpClient`, configuring appropriate client/request timeouts.
- [ ] Have valid URI and HTTP method; validate URLs if input is untrusted.
- [ ] Choose `BodyHandler<T>` according to response type and memory budget.
- [ ] Declare Future types accurately as `CompletableFuture<HttpResponse<T>>`.
- [ ] Initiate independent requests before waiting or combining; avoid premature `join`.
- [ ] Check `statusCode()` before treating the body as success data.
- [ ] Observe/handle failed stages: `exceptionally`, `handle`, logging, or returning the Future to the caller.
- [ ] Use `thenApply` for sync transformations and `thenCompose` for functions returning a Future.
- [ ] Do not treat Future timeouts as guaranteed cancellation; handle I/O/cancel explicitly.
- [ ] Enforce caps on large bodies, concurrent requests, and resource lifecycles.
- [ ] For state-mutating POSTs, enforce safe idempotency/retry policies.
- [ ] Include tests for 2xx, 4xx, network errors, timeouts, composition, and streaming handlers.
- [ ] Ensure code adheres to the required Java 11 version; avoid accidentally using APIs added only in newer JDKs.

## 16. Self-Check Questions

**Q1.** Does `HttpClient.sendAsync` return `HttpResponse<String>` or `CompletableFuture<HttpResponse<String>>` when using `ofString`?

**Answer:** It returns **`CompletableFuture<HttpResponse<String>>`**. Only when the Future completes normally is the inner value the response.

**Q2.** If the server returns `404`, must the Future complete exceptionally?

**No.** `404` is an HTTP status; if sending/receiving succeeds, the Future completes normally with a response where `statusCode() == 404`. The application decides whether to treat that as a business error.

**Q3.** What is the difference between `thenApply` and `thenCompose`?

**Answer:** `thenApply` transforms a value into another value; if your callback creates a **new Future**, use `thenCompose` to chain and flatten the pipeline.

**Q4.** To send `A` and `B` independently and merge their contents, what should you do?

**Answer:** Create both Futures with `sendAsync` first, then use `thenCombine` or `allOf` on the results. Do not `join` A before sending B.

**Q5.** Does `future.orTimeout(5, SECONDS)` guarantee the server stops processing the request upon expiration?

**No.** It marks the Future as failed on timeout; it does not guarantee rollback or immediate stopping of HTTP tasks/side effects.

**Q6.** What type does `CompletableFuture.allOf(a, b)` return?

**Answer:** `CompletableFuture<Void>`. To retrieve the values of `a` and `b`, access the child Futures once completed.

**Q7.** Once `sendAsync(..., ofInputStream())` completes, can you forget about closing the stream?

**No.** The Future may complete while the body is still arriving; the caller is responsible for consuming or closing the `InputStream`.

**Q8.** Why does `get(2, SECONDS)` throwing `TimeoutException` not mean the request was cancelled?

**Because** that overload only sets a threshold on the calling thread's **wait time**; the HTTP exchange may still be running.

## Official References

- [Java SE 11 — `HttpClient`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): `sendAsync` contract, `CompletableFuture<HttpResponse<T>>` type, client configuration, and exceptions.
- [Java SE 11 — `HttpRequest.Builder`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): `uri`, `timeout`, `GET`, `POST`, and request headers.
- [Java SE 11 — `HttpResponse`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.html): `statusCode`, `headers`, `body`, and `BodyHandler<T>`.
- [Java SE 11 — `HttpResponse.BodyHandlers`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): `ofString`, `ofByteArray`, `discarding`, `ofInputStream`, `ofFile`.
- [Java SE 11 — `CompletableFuture`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/CompletableFuture.html): `thenApply`, `thenCompose`, `thenCombine`, `allOf`, `exceptionally`, `handle`, `orTimeout`, and `get`/`join`.
- [Java SE 26 — `HttpClient`](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html): `sendAsync` remains supported, adding/clarifying modern HTTP Client lifecycle and cancellation.
- [JDK 11 — `HttpServer`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): loopback server used in test programs.

**Key takeaway:** `sendAsync(request, handler)` creates a **Future containing an `HttpResponse`**, not an immediate response. Combine stages with `thenApply`/`thenCompose`/`thenCombine`, handle **HTTP status and Future errors separately**, and block only at boundaries where the result is needed. Timeouts and cancellation help manage tasks, but do not replace idempotency or resource limits. These principles remain valid from Java 11 through modern JDKs.