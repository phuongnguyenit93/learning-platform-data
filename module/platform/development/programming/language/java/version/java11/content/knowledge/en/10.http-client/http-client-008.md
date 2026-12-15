# Asynchronous HTTP Sending with HttpClient.sendAsync in Java 11

## Lesson Objectives

Applications calling REST APIs or multiple HTTP services may need to wait on the network while continuing to process other work. Starting in **Java 11**, the standard **`java.net.http`** module provides `HttpClient` with the `sendAsync(...)` method: sending a request and returning a `CompletableFuture` so the program can register subsequent steps instead of blocking the calling thread like `send(...)`.

This lesson focuses on **`sendAsync`** and practical operations when receiving responses, handling errors, and composing tasks. After this lesson, you will be able to:

1. Build and send **asynchronous GET/POST** requests using the current `HttpClient` API.
2. Understand the `CompletableFuture<HttpResponse<T>>` type, the role of `BodyHandler<T>`, and response data `statusCode()`, `headers()`, `body()`.
3. Use `thenApply`, `thenCompose`, `thenCombine` / `allOf`, `whenComplete`, and `exceptionally` for their intended purposes; distinguish non-blocking steps from steps that actually wait for results.
4. Handle **HTTP 4xx/5xx**, I/O errors, timeouts, cancellation, and executor lifecycles without conflating them into a single error type.
5. Test a real HTTP sequence on a **loopback server**, including Unicode content, POST, 404, parallel execution, dependent chains, and delayed responses, without depending on the Internet or external services.
6. Apply still-supported APIs, avoiding pre-Java 11 HTTP Client incubator code and not accidentally using methods newer than the Java 11 baseline.

## 1. From Synchronous `send` to Asynchronous `sendAsync`

### 1.1. Synchronous Processing Flow

With the official HTTP Client API:

~~~java
HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());
~~~

`send(...)` **blocks the calling thread** for the time needed to receive the response and its body per the `BodyHandler`. It returns `HttpResponse<String>` directly and can throw `IOException` or `InterruptedException`. The snippet above only illustrates usage after `client` and `request` have been created.

Using `send` is reasonable in sequential command-line tasks or code with an explicitly blocking design, but unsuitable if the calling thread must keep handling multiple requests or preserve responsiveness in a UI/event loop.

### 1.2. Asynchronous Processing Flow

Signature of `sendAsync`:

~~~java
public abstract <T> CompletableFuture<HttpResponse<T>> sendAsync(
        HttpRequest request,
        HttpResponse.BodyHandler<T> responseBodyHandler)
~~~

Example:

~~~java
CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

future.thenApply(HttpResponse::body)
      .thenAccept(System.out::println);
~~~

`sendAsync` returns **a future object immediately**, without waiting for the server to send content. When the request completes successfully, the future holds `HttpResponse<T>`; if an error occurs while sending/receiving, the future is **completed exceptionally**. `thenApply`/`thenAccept` register processing steps to execute once the future is ready.

**Note:** `sendAsync` is asynchronous, yet calling `future.join()` or `future.get()` on the current thread still **blocks that thread until the result arrives**. You should wait only at boundaries where it is genuinely needed, such as the end of a test or CLI program. In a server/UI, do not call `join` right after `sendAsync` and assume the whole pipeline remains non-blocking.

### 1.3. Key Components

| Component | Role |
| --- | --- |
| `HttpClient` | Client reused across many requests; configures redirects, preferred HTTP version, connect timeout, executor, etc. |
| `HttpRequest` | Request built via builder; holds URI, method, headers, request body, per-request timeout. |
| `HttpRequest.BodyPublishers` | Converts application data into an outgoing body, such as `ofString(text, UTF_8)` or `noBody()`. |
| `HttpResponse.BodyHandlers` | Specifies how to consume the response body, such as `ofString(UTF_8)`, `ofByteArray()`, `ofFile(...)`, `discarding()`. |
| `HttpResponse<T>` | Exposes `statusCode()`, `headers()`, `body()`, and the corresponding request. |
| `CompletableFuture<HttpResponse<T>>` | Represents the response arriving in the future or an asynchronous failure outcome. |
| `CompletionStage` | Operations to chain subsequent tasks, not necessarily executed on the calling thread. |

`HttpClient` is created with `HttpClient.newHttpClient()` or `HttpClient.newBuilder().build()`; once created it is configuration-immutable and can be **reused across many requests**. There is no need to create a new client for every URL; reuse helps leverage resources and connection reuse.

## 2. Building Requests and Sending `sendAsync` Properly

### 2.1. Client and GET Request

~~~java
// Illustrative snippet: place inside a method or class with imports.
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NORMAL)
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://example.com/api/status"))
        .timeout(Duration.ofSeconds(10))
        .header("Accept", "application/json")
        .GET()
        .build();

CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
~~~

Two **different** timeouts:

- `HttpClient.Builder.connectTimeout`: limits the time to **establish a new connection**; if a connection is reused, this timeout has no effect. When establishing a connection times out, `sendAsync` completes exceptionally with `HttpConnectTimeoutException`.
- `HttpRequest.Builder.timeout`: deadline applied to the **HTTP request** per the Javadoc contract; when no response is received within that time, `sendAsync` completes exceptionally with `HttpTimeoutException`.

Configure finite timeouts according to application requirements instead of assuming every server always responds. `followRedirects(NORMAL)` is an example policy; for systems needing strict control over redirects or credential forwarding, choose an appropriate policy and verify targets. In our local test program, we use `Redirect.NEVER` for clear results.

To send a request body with POST:

~~~java
HttpRequest post = HttpRequest.newBuilder()
        .uri(URI.create("https://example.com/api/messages"))
        .timeout(Duration.ofSeconds(10))
        .header("Content-Type", "text/plain; charset=UTF-8")
        .POST(HttpRequest.BodyPublishers.ofString(
                "Xin chào", StandardCharsets.UTF_8))
        .build();

CompletableFuture<HttpResponse<String>> sent =
        client.sendAsync(post,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
~~~

This is an illustrative snippet that **cannot run standalone** and only shows how to construct a POST, not advice to send data to a live URL in an exercise. For JSON APIs, change `Content-Type`/data accordingly and use a JSON library when needed; `BodyPublishers.ofString` by itself **does not serialize objects into JSON**.

### 2.2. `BodyHandler<T>` Determines Type `T`

~~~java
CompletableFuture<HttpResponse<String>> textFuture =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8));

CompletableFuture<HttpResponse<byte[]>> bytesFuture =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofByteArray());

CompletableFuture<HttpResponse<Void>> ignoredFuture =
        client.sendAsync(request, HttpResponse.BodyHandlers.discarding());
~~~

`BodyHandlers.ofString(StandardCharsets.UTF_8)` is the clear choice when an API returns UTF-8 text. The no-arg `ofString()` overload can determine the charset from the `Content-Type` header and fall back to UTF-8 per Javadoc; when the protocol has a fixed charset, passing it explicitly avoids confusion. `ofByteArray()` returns bytes, useful for binary data or custom decoding.

Handlers such as `ofFile(Path)` and `ofInputStream()` are also supported. **Be careful:** with `ofInputStream()`, the future may complete before all content has been consumed; the application is responsible for reading/closing the stream to release resources. Do not infer that every `sendAsync` completion means every data stream has been read completely.

## 3. Composing with CompletableFuture Instead of Blocking

### 3.1. `thenApply`: Transforming an Available Value

~~~java
CompletableFuture<String> bodyFuture =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8))
              .thenApply(response -> {
                  if (response.statusCode() != 200) {
                      throw new IllegalStateException(
                              "HTTP " + response.statusCode());
                  }
                  return response.body();
              });
~~~

`thenApply` transforms `HttpResponse<String>` into `String` and does **not** automatically issue a second HTTP request. If the lambda throws an exception, the dependent stage completes exceptionally.

### 3.2. `thenCompose`: One Request Depending on a Previous Request's Result

~~~java
CompletableFuture<HttpResponse<String>> secondFuture =
        client.sendAsync(firstRequest, HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8))
              .thenCompose(firstResponse -> {
                  // Build/send the second request only after the first response arrives.
                  return client.sendAsync(secondRequest,
                          HttpResponse.BodyHandlers.ofString(
                                  StandardCharsets.UTF_8));
              });
~~~

This snippet assumes `client`, `firstRequest`, and `secondRequest` are already created. `thenCompose` **flattens nested futures**: you receive `CompletableFuture<HttpResponse<String>>`, not `CompletableFuture<CompletableFuture<HttpResponse<String>>>`.

If you use `thenApply` with a lambda returning another future, the result becomes a **nested** future, awkward to work with and easy to misread for completion status. Use `thenCompose` for dependent HTTP chains; inspect the status and construct the next request using actual data from the prior response when business rules require it.

### 3.3. `allOf` / `thenCombine`: Independent Requests

When two requests are **independent** of each other, you can start both and wait to aggregate:

~~~java
CompletableFuture<HttpResponse<String>> a =
        client.sendAsync(firstRequest,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
CompletableFuture<HttpResponse<String>> b =
        client.sendAsync(secondRequest,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

CompletableFuture<Void> both = CompletableFuture.allOf(a, b);
~~~

`allOf` completes when **all** input futures have completed; if one future fails, the combined future can also complete in a failed state. `allOf` has type `Void`, so to retrieve each request's data after aggregation, call `a.join()` and `b.join()` **after** `both` completes successfully. Do not mistake `allOf` for automatically building a list of responses.

`thenCombine` fits when you want to combine the results of two futures into one value:

~~~java
CompletableFuture<String> combined =
        a.thenCombine(b,
                (left, right) -> left.body() + " | " + right.body());
~~~

Both approaches allow requests to progress independently. There is no guarantee the server actually processes them in parallel in every situation, and do not rely on callback order or response timing for correctness.

### 3.4. `whenComplete`, `exceptionally`, and `handle`

| Method | Meaning | Notes |
| --- | --- | --- |
| `thenApply(value -> ...)` | Transforms the value on success. | If the lambda throws, the next stage fails. |
| `thenAccept(value -> ...)` | Consumes the value without returning a meaningful result. | Returns `CompletableFuture<Void>`. |
| `thenCompose(value -> future)` | Runs a dependent task and flattens the result. | Use for the next request. |
| `whenComplete((value, error) -> ...)` | Observes outcome/failure, typically for logging or metrics. | Does not turn an exception into success by default. |
| `exceptionally(error -> fallback)` | Recovers from failure with a fallback value. | Can hide serious errors if applied too broadly. |
| `handle((value, error) -> ...)` | Produces a new value for both success and failure branches. | Must explicitly check `error == null`. |
| `orTimeout(duration, unit)` | Completes the future with a timeout error if not finished on time. | Does not prove the remote server stopped processing the request. |

Variants without the `Async` suffix, like `thenApply`, may run on the thread that completed the prior stage or on the thread registering the handler if the result is already ready. **Do not assume callbacks always run on a fixed thread.** If you need a separate executor for CPU-heavy or blocking work, consider `thenApplyAsync(..., executor)` with an executor whose lifecycle is clearly managed.

## 4. Standalone Practice Program Using a Local HTTP Server

The example below tests **real HTTP requests** without depending on external networks. It uses `HttpServer` from the JDK's `jdk.httpserver` module solely to provide a test server on loopback `127.0.0.1`; the client portion uses Java 11's `java.net.http.HttpClient`. `jdk.httpserver` is a bundled JDK module, not a third-party HTTP Client library. Because the test program imports `com.sun.net.httpserver.HttpServer`, the compile and run commands declare this module explicitly.

**Cases verified:**

1. GET returns Unicode text and the `whenComplete` stage runs successfully.
2. UTF-8 POST body is received by the server and echoed accurately.
3. HTTP **404 is a normal response at the transport layer**, not automatically an exceptional future.
4. `thenCompose` sends a second request after the first.
5. `CompletableFuture.allOf` gathers two independently started requests.
6. The application layer maps a bad HTTP status to an exception and recovers with `exceptionally`.
7. The server holds a response via `CountDownLatch`: verifying `sendAsync` returned a future **before** the response was ready, then releasing the response to complete.

Create the file **SendAsyncDemo.java**:

~~~java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public class SendAsyncDemo {
    private static void check(boolean value, String message) {
        if (!value) throw new AssertionError(message);
    }

    private static void reply(HttpExchange exchange, int status, String text)
            throws IOException {
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders()
                .set("Content-Type", "text/plain; charset=UTF-8");
        exchange.sendResponseHeaders(status, bytes.length);
        try (OutputStream output = exchange.getResponseBody()) {
            output.write(bytes);
        }
    }

    private static HttpRequest get(URI base, String endpoint) {
        return HttpRequest.newBuilder(base.resolve(endpoint))
                .timeout(Duration.ofSeconds(6))
                .GET()
                .build();
    }

    public static void main(String[] args) throws Exception {
        String vietnamese = "Ti\u1EBFng Vi\u1EC7t "
                + new String(Character.toChars(0x1F642));
        CountDownLatch handlerStarted = new CountDownLatch(1);
        CountDownLatch allowResponse = new CountDownLatch(1);

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        ExecutorService serverThreads = Executors.newFixedThreadPool(4);
        server.setExecutor(serverThreads);

        server.createContext("/hello", ex -> reply(ex, 200, vietnamese));
        server.createContext("/next", ex -> reply(ex, 200, "next"));
        server.createContext("/missing", ex -> reply(ex, 404, "not found"));
        server.createContext("/echo", ex -> {
            String body = new String(ex.getRequestBody().readAllBytes(),
                    StandardCharsets.UTF_8);
            reply(ex, "POST".equals(ex.getRequestMethod()) ? 200 : 405,
                    "echo:" + body);
        });
        server.createContext("/hold", ex -> {
            handlerStarted.countDown();
            try {
                if (!allowResponse.await(5, TimeUnit.SECONDS)) {
                    reply(ex, 503, "too slow");
                    return;
                }
                reply(ex, 200, "released");
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                reply(ex, 503, "interrupted");
            }
        });

        server.start();
        try {
            URI base = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/");
            HttpClient client = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .connectTimeout(Duration.ofSeconds(3))
                    .build();

            AtomicBoolean callbackSawSuccess = new AtomicBoolean(false);
            CompletableFuture<String> greeting = client
                    .sendAsync(get(base, "/hello"),
                            HttpResponse.BodyHandlers.ofString(
                                    StandardCharsets.UTF_8))
                    .thenApply(response -> {
                        check(response.statusCode() == 200, "GET status");
                        return response.body();
                    })
                    .whenComplete((body, failure) -> {
                        if (failure == null && vietnamese.equals(body)) {
                            callbackSawSuccess.set(true);
                        }
                    });
            check(vietnamese.equals(greeting.join()), "GET UTF-8 body");
            check(callbackSawSuccess.get(), "whenComplete callback");
            System.out.println("PASS GET Unicode pipeline");

            HttpRequest post = HttpRequest.newBuilder(base.resolve("/echo"))
                    .timeout(Duration.ofSeconds(6))
                    .header("Content-Type", "text/plain; charset=UTF-8")
                    .POST(HttpRequest.BodyPublishers.ofString(
                            vietnamese, StandardCharsets.UTF_8))
                    .build();
            HttpResponse<String> posted = client.sendAsync(post,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8)).join();
            check(posted.statusCode() == 200, "POST status");
            check(("echo:" + vietnamese).equals(posted.body()),
                    "POST UTF-8 echo");
            System.out.println("PASS POST request body");

            HttpResponse<String> missing = client.sendAsync(
                    get(base, "/missing"),
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8)).join();
            check(missing.statusCode() == 404
                    && "not found".equals(missing.body()),
                    "HTTP 404 is a completed response");
            System.out.println("PASS HTTP 404 is response");

            CompletableFuture<String> chained = client.sendAsync(
                    get(base, "/hello"),
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8))
                    .thenCompose(response -> {
                        check(response.statusCode() == 200,
                                "first request status");
                        return client.sendAsync(get(base, "/next"),
                                HttpResponse.BodyHandlers.ofString(
                                        StandardCharsets.UTF_8));
                    })
                    .thenApply(HttpResponse::body);
            check("next".equals(chained.join()), "thenCompose chain");
            System.out.println("PASS thenCompose");

            CompletableFuture<HttpResponse<String>> first = client.sendAsync(
                    get(base, "/hello"),
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));
            CompletableFuture<HttpResponse<String>> second = client.sendAsync(
                    get(base, "/next"),
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));
            CompletableFuture.allOf(first, second).join();
            check(vietnamese.equals(first.join().body())
                    && "next".equals(second.join().body()),
                    "allOf results");
            System.out.println("PASS allOf parallel");

            String recovered = client.sendAsync(get(base, "/missing"),
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8))
                    .thenApply(response -> {
                        if (response.statusCode() >= 400) {
                            throw new IllegalStateException(
                                    "HTTP " + response.statusCode());
                        }
                        return response.body();
                    })
                    .exceptionally(failure -> "fallback")
                    .join();
            check("fallback".equals(recovered), "application error mapping");
            System.out.println("PASS status error recovery");

            CompletableFuture<HttpResponse<String>> held = client.sendAsync(
                    get(base, "/hold"),
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));
            try {
                check(handlerStarted.await(3, TimeUnit.SECONDS),
                        "server must enter deferred handler");
                check(!held.isDone(),
                        "sendAsync must return before body is available");
            } finally {
                allowResponse.countDown();
            }
            check("released".equals(held.orTimeout(5, TimeUnit.SECONDS)
                    .join().body()), "released response body");
            System.out.println("PASS asynchronous completion");
            System.out.println("ALL SENDASYNC TESTS PASSED");
        } finally {
            allowResponse.countDown();
            server.stop(0);
            serverThreads.shutdownNow();
        }
    }
}
~~~

### Compiling and Running

Use **JDK 11** or a newer JDK capable of compiling for Java 11 target. Inside the folder containing the source file:

~~~bash
javac --release 11 --add-modules jdk.httpserver -encoding UTF-8 SendAsyncDemo.java
java --add-modules jdk.httpserver -cp . SendAsyncDemo
~~~

Program output when running successfully:

~~~text
PASS GET Unicode pipeline
PASS POST request body
PASS HTTP 404 is response
PASS thenCompose
PASS allOf parallel
PASS status error recovery
PASS asynchronous completion
ALL SENDASYNC TESTS PASSED
~~~

The program uses an OS-assigned loopback port (port 0) to reduce conflicts with other apps; it calls no public Internet APIs. `CountDownLatch` ensures the `/hold` test does not rely on response-time guessing: the handler must signal it has started while still blocked from replying, at which point `held.isDone()` must be `false`; after releasing the latch, the future returns the `released` response. Timeout values are only to keep the test from hanging forever in case of an environment error.

`javac --release 11` confirms syntax and API stay within Java 11 scope. `jdk.httpserver` is an **auxiliary module providing the test server**, not a requirement to install extra libraries to **use `HttpClient.sendAsync`** in real applications. Calling `.join()` after each stage in this **test** program is for waiting and checking results sequentially to print deterministic stdout; the HTTP requests themselves are dispatched with `sendAsync`.

## 5. Error Handling: HTTP Status Differs from Exceptions

### 5.1. HTTP 404/500 Does Not Automatically Fail the Future

`BodyHandlers.ofString(...)` receives the response body even when the status is 404 or 500; `sendAsync` itself can complete **normally at the transport level** with an `HttpResponse` having `statusCode() == 404`. That is not a business success result.

Explicit check pattern:

~~~java
CompletableFuture<String> result =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8))
              .thenApply(response -> {
                  int status = response.statusCode();
                  if (status < 200 || status >= 300) {
                      throw new IllegalStateException("HTTP " + status);
                  }
                  return response.body();
              });
~~~

`thenApply` turns non-2xx HTTP statuses into an **application exception**; subsequent stages complete exceptionally. Real code should pick meaningful exception types, retry policies, and appropriate storage of status/body details rather than using `IllegalStateException` for every business case.

### 5.2. Transport Errors and Unwrapping CompletableFuture

If an I/O, timeout, DNS, or connection error occurs, the future can complete exceptionally, usually with `IOException` or a specialized exception in its cause. Cases such as an invalid request may raise an exception **immediately when invoking the API** (e.g., `IllegalArgumentException` per `sendAsync` contract), distinct from runtime task failures.

- `future.join()` waits and throws `CompletionException` if the stage failed; inspect `getCause()` to understand the root cause.
- `future.get()` waits and uses `ExecutionException` on stage failure; it can throw `InterruptedException` if the waiting thread is interrupted.
- `whenComplete((response, error) -> ...)` records the outcome and typically **preserves the outcome**. If the callback itself throws an error, that too must be handled.
- `exceptionally(error -> fallback)` is **value-based recovery**. Do not use a broad fallback to turn every network error, parse error, or code bug into a seemingly valid response.
- `handle((value, error) -> ...)` is used when converting both branches into a consistently typed result.

If the system needs to return a `Result<Success, Failure>`-style object, model states and error codes explicitly instead of merely logging and swallowing exceptions.

### 5.3. Timeouts: Time Limits Do Not Imply Transaction Rollback

Three scopes must be kept separate:

| Mechanism | Where Set | What Is Guaranteed |
| --- | --- | --- |
| `connectTimeout(Duration)` | `HttpClient.Builder` | When **establishing a new connection** exceeds the limit, async send completes exceptionally (e.g., `HttpConnectTimeoutException`). |
| `timeout(Duration)` | `HttpRequest.Builder` | Deadline for the request per Java HTTP Client; when no response arrives in time, the future completes exceptionally with `HttpTimeoutException`. |
| `future.orTimeout(n, TimeUnit.SECONDS)` | `CompletableFuture` | Limits wait time for **that future** to complete; if not finished in time, completes exceptionally with `TimeoutException`. |

`orTimeout` has been supported since Java 9 and works in Java 11; it modifies the future on which it is called, not creating a new HTTP API. **Do not treat timeout/cancellation as a guarantee the request never reached the server or the server did not change state.** For state-mutating POSTs, retries must consider idempotency and idempotency keys (if supported by the API) to avoid creating duplicate records.

## 6. Executors, Threads, and Resource Management

### 6.1. `sendAsync` Does Not Create "One Dedicated Fixed Thread" per Request

`HttpClient` uses the runtime's executor and asynchronous I/O mechanisms. Do not rely on specific thread names or types in application logic. A stage without the `Async` suffix may run on the thread that completed the prior stage or on the calling thread if the future was already completed before the callback was registered.

If processing large JSON, encoding, writing files, or performing blocking operations in a callback, consider offloading from I/O threads:

~~~java
// Illustrative snippet: cpuPool must be created and shut down properly by the app.
CompletableFuture<String> processed =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8))
              .thenApplyAsync(response -> heavyTransform(response.body()),
                              cpuPool);
~~~

`heavyTransform` is an **illustrative** business function, not a JDK method. An application-managed `ExecutorService` must be shut down at an appropriate point. Do not create a new pool per callback or run long CPU tasks on an event loop.

### 6.2. Reusing the Client and Lifecycle Differences Across Java Versions

`HttpClient` is designed to be reused; you should usually retain one client at the service scope rather than creating and discarding one per request.

**Java 11 compatibility note:** `HttpClient.close()`/`shutdown()` are APIs added in JDK **21** and **do not exist in Java 11**. Therefore, examples targeting Java 11 **do not** place `HttpClient` in try-with-resources or call `client.close()`. On newer JDKs that have the new lifecycle APIs, projects can leverage them when upgrading their baseline; always verify the minimum Java version your product supports. On Java 11, manage the lifecycle of resources you explicitly create (custom executors, streaming bodies, output files) and await completion of necessary futures.

### 6.3. Cancellation Should Be Treated Only as a Best-Effort Stop

`CompletableFuture.cancel(...)` lets you mark a stage as cancelled, but you must not assume server-side actions were definitely aborted or data was left unprocessed. Underlying I/O cancellation behavior depends on version and implementation; ensure business rules remain sound if the server already received the POST, executed partially, or responded late.

For streaming HTTP bodies like `BodyHandlers.ofInputStream()`, consume or close the `InputStream` promptly. With `BodyHandlers.ofFile(...)`, manage paths and write permissions according to security requirements. Never log access tokens, personal payloads, or credentials just to debug futures.

## 7. Common Mistakes

| Mistake | Consequence | How to Fix |
| --- | --- | --- |
| Calling `sendAsync(...).join()` immediately on UI/event loop. | Blocks calling thread; loses async benefit. | Chain `thenApply/thenCompose`, wait only at suitable boundaries. |
| Assuming every HTTP 4xx/5xx is an exceptional future. | Misses business errors even when HTTP transport succeeded. | Check `statusCode()` and map to application errors. |
| Using `thenApply` to return another HTTP future. | Produces nested futures, hard to manage. | Use `thenCompose` to flatten dependent chains. |
| Sending independent requests sequentially by calling `join` each time. | Misses overlap opportunities. | Launch all futures first, then use `allOf`/`thenCombine`. |
| Not configuring timeouts or mixing up connect/request/future timeouts. | Waits too long or reports imprecise errors. | Set timeouts per layer and inspect cause. |
| Running heavy work in `thenApply` on an uncontrolled thread. | Blocks other asynchronous tasks. | Use `thenApplyAsync(..., executor)` for appropriate workloads. |
| Swallowing all exceptions with a blanket `exceptionally(... -> null)`. | Hides transport errors, parse errors, or application bugs. | Classify and record errors; only fall back when permitted. |
| Assuming `HttpResponse<String>` always contains UTF-8. | Can mis-decode text. | Pick the right charset per server/API contract. |
| Using `HttpClient.close` API while still compiling `--release 11`. | Fails to compile. | Use APIs in the Java 11 baseline; manage custom executors/streams separately. |
| Creating one `HttpClient` per request. | Loses connection reuse opportunities, wastes resources. | Reuse client at service scope. |
| Relying on callback ordering or fixed sleep times in tests. | Flaky tests, hard to reproduce. | Use latches/fixtures and assert explicit outcomes. |
| Retrying POST automatically after a timeout. | Can execute business logic twice. | Verify idempotency and endpoint contract before retrying. |

## 8. Self-Assessment Questions

**Question 1.** What type does `sendAsync(...)` return when the handler is `BodyHandlers.ofString(UTF_8)`?

**Answer:** `CompletableFuture<HttpResponse<String>>`. Similarly, `ofByteArray()` produces a future of `HttpResponse<byte[]>`.

**Question 2.** An API returns HTTP 404, yet TCP/network works and the body is received completely. Must the future necessarily complete exceptionally?

**Answer:** No. An `HttpResponse` with `statusCode() == 404` can still be a normally completed result. The application must inspect the status to decide whether the business operation failed.

**Question 3.** Why does calling `sendAsync(...).join()` immediately afterward fail to avoid blocking?

**Answer:** `sendAsync` starts asynchronous I/O, yet `join` blocks the calling thread until the stage completes. To avoid making the calling thread wait, register callbacks/composition and wait for the result only when truly needed.

**Question 4.** Request B must only be sent after request A succeeds; choose `thenCompose` or `allOf`?

**Answer:** `thenCompose` when B **depends on** A. If A and B are independent, start them concurrently and use `allOf` or `thenCombine`.

**Question 5.** Does `BodyHandlers.ofInputStream()` have the same body-completion semantics as `ofString`?

**Answer:** No. The future may return the response with the stream before the caller has read all bytes. The application must read/close the stream to release resources.

**Question 6.** Does an HTTP timeout guarantee a POST was not executed on the server?

**Answer:** No. A timeout only indicates client-side completion/wait/response limits under the applied mechanism; the server may have already processed the request. Retries must consider idempotency.

**Question 7.** Why does the example use `--add-modules jdk.httpserver`, whereas a real HTTP Client application does not need that module?

**Answer:** The `jdk.httpserver` module only provides a local server for **testing**. `HttpClient.sendAsync` itself belongs to the standard `java.net.http` module.

**Question 8.** Is calling `client.close()` valid on Java 11?

**Answer:** No. That lifecycle management API was added after Java 11 (JDK 21). When compiling for target 11, use methods present in JDK 11.

## Completion Checklist

- [ ] Use `HttpClient`/`HttpRequest` from `java.net.http` (Java 11) and appropriate `BodyHandlers`.
- [ ] Distinguish blocking **`send`** from **`sendAsync` returning `CompletableFuture`**.
- [ ] Configure timeouts for new connections and requests per system requirements.
- [ ] Check `statusCode()`, never confusing HTTP 404/500 with transport errors.
- [ ] Use `thenApply` to transform, `thenCompose` for dependent chains, and `allOf`/`thenCombine` for independent requests.
- [ ] Have clear policies for `CompletionException`/`ExecutionException`, timeouts, cancellation, and retries.
- [ ] Do not assume callbacks run on a fixed thread; avoid long blocking inside callbacks.
- [ ] Reuse `HttpClient` and maintain compatibility with the Java 11 baseline API.
- [ ] Run **SendAsyncDemo.java** with `javac --release 11 --add-modules jdk.httpserver` and verify all seven PASS groups.
- [ ] Write additional tests for real endpoints using a mock server, checking status/body/headers/errors without depending on external Internet access.

## Official Documentation

1. [Java SE 11 — java.net.http.HttpClient: send and sendAsync](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html)
2. [Java SE 11 — HttpRequest and Builder: timeout, GET, POST](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.html)
3. [Java SE 11 — HttpResponse and BodyHandlers: ofString, ofByteArray, ofInputStream](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html)
4. [Java SE 11 — HttpClient.Builder: connectTimeout, executor, and followRedirects](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.Builder.html)
5. [Java SE 11 — CompletableFuture: thenApply, thenCompose, allOf, exceptionally](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
6. [Java SE 11 — HttpTimeoutException and HttpConnectTimeoutException](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpTimeoutException.html)
7. [JDK 26 — HttpClient (comparing current API and lifecycle differences vs. Java 11)](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html)