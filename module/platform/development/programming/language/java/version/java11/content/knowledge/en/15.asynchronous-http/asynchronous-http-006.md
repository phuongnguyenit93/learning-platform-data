# IOException and Exceptional Completion in Asynchronous HTTP (Java 11+)

## 1. Core Problem: HTTP Errors Differ from Future Completion Failures

Since **Java 11**, the `java.net.http` module provides the standard HTTP Client, supporting synchronous requests via `HttpClient.send(...)` and asynchronous requests via `HttpClient.sendAsync(...)`. When sending asynchronously, the result is not returned directly at the call site, but represented by a `CompletableFuture<HttpResponse<T>>`:

```java
CompletableFuture<HttpResponse<String>> future = client.sendAsync(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
```

This is an **illustrative code snippet** inside a method where `client`/`request` are declared, importing types from `java.net.http`, `StandardCharsets`, and `CompletableFuture`.

There are **two distinct situations**:

1. **The server actually returns an HTTP response:** whether the status is 200, 404, 429, or 503, if the response is valid and the body handler succeeds, the future usually **completes normally**. The application reads `response.statusCode()` to determine business success or failure.
2. **The HTTP exchange fails to complete properly:** connection drop, body truncated before declared length, DNS/TLS error, request timeout, or an error thrown inside a processing callback. The future can **complete abnormally (*exceptionally*)**. The caller then typically observes `CompletionException` or `ExecutionException` wrapping the real cause, rather than receiving a successful `HttpResponse`.

The first rule to remember:

**HTTP 500 is a status code returned by the server. `IOException` is an error class during I/O execution. The two concepts are not equivalent.**

Lesson objectives:

- Understand `IOException`, `HttpTimeoutException`, and exceptional failures in asynchronous HTTP.
- Distinguish 4xx/5xx responses from future failures.
- Use `join()`, `get()`, and unwrap `cause` properly.
- Choose `thenApply`, `exceptionally`, `handle`, and `whenComplete` by scenario.
- Manage timeouts, cancellation, retries, and streaming body lifecycles.
- Run a self-contained Java 11 program with a local server to test 200/503 responses, truncated bodies, timeouts, and exception wrapping.

The APIs presented remain applicable in modern Java; the full program compiles with `--release 11`.

## 2. The `sendAsync` Contract and `CompletableFuture` States

`HttpClient.sendAsync(request, handler)` returns:

```java
CompletableFuture<HttpResponse<T>>
```

`T` is determined by `HttpResponse.BodyHandler<T>`:

| BodyHandler | Response body type | When does it complete? |
| --- | --- | --- |
| `BodyHandlers.ofString(UTF_8)` | `String` | When the body has been processed into a string per contract. |
| `BodyHandlers.ofByteArray()` | `byte[]` | When the body has been accumulated into a byte array. |
| `BodyHandlers.ofFile(path)` | `Path` | When writing the body to the file finishes per handler. |
| `BodyHandlers.ofInputStream()` | `InputStream` | Can return a response once the stream is ready, **before the full body is read**. |
| `BodyHandlers.ofLines()` | `Stream<String>` | Can return a response once the line stream is ready, **before all lines are consumed**. |

`sendAsync` does not force the caller to wait for the network to finish; `CompletableFuture` can be chained with follow-up tasks. However, when a future completes **depends on the body handler and stage**: a future returning `HttpResponse<InputStream>` may complete normally while reading the stream afterward still hits a network error.

Diagram:

```text
HttpClient.sendAsync(...)
            |
            v
CompletableFuture<HttpResponse<T>>
            |
      +-----+------------------+
      |                        |
      v                        v
Normal completion      Exceptional completion
      |                        |
      v                        v
HttpResponse<T>            Throwable / cause
status 200/404/503          IOException, timeout,
headers, body ...           TLS, callback error, cancel
      |                        |
      v                        v
Check status separately    handle / exceptionally /
                            inspect cause on join/get
```

Inspection methods:

- `future.isDone()`: `true` if completed **in any way** — success, exception, or cancellation.
- `future.isCompletedExceptionally()`: `true` when completed abnormally, including cancellation.
- `future.isCancelled()`: `true` when successfully cancelled.
- `future.join()`: waits/retrieves the result, or throws an unchecked exception on failure.
- `future.get()`: waits/retrieves the result per `Future`, potentially throwing checked `InterruptedException`/`ExecutionException`.

**`isDone() == true` does not mean "the request succeeded"**. Similarly, `statusCode() == 503` does not make `isCompletedExceptionally()` true.

## 3. Common Causes of `IOException` in Asynchronous HTTP

In synchronous HTTP, `client.send(request, handler)` can throw `IOException` directly. With `sendAsync`, I/O failures while sending/receiving are reported through **exceptional completion** of the future.

Common errors:

| Issue | Common exception | Note |
| --- | --- | --- |
| Server refuses connection | `java.net.ConnectException` or related I/O error. | The service may not be listening on that port. |
| Hostname resolution fails | `UnknownHostException` or I/O error on connect. | Exact exception subtype may depend on environment. |
| New connection setup times out | `HttpConnectTimeoutException`. | Subclass of `HttpTimeoutException`. |
| Request times out waiting for response | `HttpTimeoutException`. | Typically inside the completion failure cause. |
| TLS or certificate verification fails | `SSLException`, possibly `SSLHandshakeException`. | Never disable TLS verification just to silence errors. |
| Body truncated or read failure | `IOException` or subclass. | May fail late depending on body handler behavior. |
| Parser/logic in `thenApply` throws | Exception created by callback. | Do not assume it is a network error. |
| Future cancelled | `CancellationException` or related exception. | Do not infer the server never processed the request. |

**Do not write tests asserting exact error messages** like `"Connection reset"`, `"fixed content-length"`, or `"timeout"`. Exact strings and subtypes can vary across JDKs, platforms, and HTTP protocols.

### 3.1. Not Every Error Goes Through the Future

Some argument errors or request-construction failures can be rejected **immediately when building the request or calling `sendAsync`**, such as `IllegalArgumentException` per API contract. This differs from a network failure arriving after the request was accepted for sending.

Security errors enforced by environment access policies can also cause abnormal completion. Do not use a broad catch and assume every cause is `IOException`.

### 3.2. Errors Before and After Receiving a Response

With `BodyHandlers.ofString()` or `ofByteArray()`, the client must receive and decode the content to construct the body before succeeding. A truncated response can cause the `sendAsync` future to fail immediately while receiving the body.

With `BodyHandlers.ofInputStream()` and `ofLines()`, the future may already return a valid response while the body continues being read externally. Late errors can arise in:

- `InputStream.read(...)` (checked `IOException`).
- Terminal operations of `Stream<String>` (possibly `UncheckedIOException`).
- Business parsers processing lines/bytes.

Therefore, inspect the **response body lifecycle**, not only the initial future.

## 4. Why HTTP 503 Does Not Automatically Make the Future Exceptional

A server can send a complete response:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: text/plain; charset=utf-8

please retry later
```

If the client reads this response, `CompletableFuture<HttpResponse<String>>` can complete normally:

```java
HttpResponse<String> response = future.join();
System.out.println(response.statusCode());       // 503
System.out.println(future.isCompletedExceptionally()); // false
```

This is **illustrative code** when the future actually receives a 503 response. In that case, `future.exceptionally(...)` **does not run**. You must handle status explicitly:

```java
CompletableFuture<String> result =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString())
              .thenApply(response -> {
                  if (response.statusCode() >= 200
                          && response.statusCode() < 300) {
                      return response.body();
                  }
                  return "HTTP status: " + response.statusCode();
              });
```

This snippet must sit in a method with `client`/`request`. Depending on API contracts, statuses 202, 204, or 206 have specific meanings; this snippet only illustrates grouping.

Comparison:

| Scenario | Is there a successful response in the future? | Approach |
| --- | --- | --- |
| HTTP 200, valid body | Yes. | Inspect business payload. |
| HTTP 404, valid body | Yes. | Read `statusCode()` and handle not-found. |
| HTTP 503, valid body | Yes. | Classify as transient; consider conditional retry. |
| Truncated body with `ofString` | Usually no. | Inspect exceptional completion and cause. |
| Connect/request timeout | Usually no. | Classify `HttpTimeoutException` or subtype. |
| Parser error in callback | Root future may be normal while next stage is exceptional. | Report data/logic error separately; do not mislabel as network error. |

**Do not fabricate a status 500 for a network error** when the server never returned an HTTP 500.

## 5. `CompletionException` and `ExecutionException`: Reading the Real Cause

`CompletableFuture` has two important waiting mechanisms:

### 5.1. `join()`

`join()` declares no checked exceptions. If the stage fails, it typically throws **`CompletionException`** wrapping the cause. On cancellation, `CancellationException` may occur.

```java
try {
    HttpResponse<String> response = future.join();
    System.out.println(response.statusCode());
} catch (CompletionException ex) {
    Throwable cause = ex.getCause();
    System.err.println("Async failed: " + cause);
}
```

This is an illustrative snippet requiring `import java.util.concurrent.CompletionException`. Never log raw tokens, cookies, bodies, or stack traces to public interfaces.

### 5.2. `get()`

`get()` from the `Future` interface can throw:

- `ExecutionException` if the future completed abnormally.
- `InterruptedException` if the waiting thread was interrupted.
- `CancellationException` if the future was cancelled.

```java
try {
    HttpResponse<String> response = future.get();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw ex;
} catch (ExecutionException ex) {
    Throwable cause = ex.getCause();
    System.err.println("Async cause: " + cause);
}
```

This is an illustrative snippet inside a method declaring `throws InterruptedException` and importing `ExecutionException`.

**Key difference:** `join()` typically reports failures via a runtime exception, whereas `get()` uses checked `ExecutionException`/`InterruptedException`. Whichever the caller chooses, **the underlying I/O cause can be the same**.

### 5.3. Unwrapping Wrappers Properly

The following helper unwraps only the two common wrappers:

```java
static Throwable unwrap(Throwable throwable) {
    while ((throwable instanceof CompletionException
             || throwable instanceof ExecutionException)
            && throwable.getCause() != null) {
        throwable = throwable.getCause();
    }
    return throwable;
}
```

This is a **method inside a class**, requiring imports for `CompletionException` and `ExecutionException`.

Classify from most specific to most general:

```java
Throwable cause = unwrap(error);
if (cause instanceof HttpTimeoutException) {
    // Timeout during HTTP handling.
} else if (cause instanceof IOException) {
    // Other I/O error.
} else if (cause instanceof CancellationException) {
    // Task was cancelled.
} else {
    // Other error: callback, parser, or business logic...
}
```

In this snippet, `error` comes from a callback or catch block; import the corresponding types. `HttpTimeoutException` is a subclass of `IOException`, so **you must check timeout before `IOException`** to have a distinct branch.

Do not blindly strip every `cause` layer indiscriminately, as that can discard important business error context.

## 6. `thenApply`, `exceptionally`, `handle`, and `whenComplete`

### 6.1. `thenApply`: Normal Completion Only

`thenApply(response -> ...)` runs when the prior stage completes **normally**. HTTP 503 also enters this callback:

```java
CompletableFuture<String> summary = client.sendAsync(
        request, HttpResponse.BodyHandlers.ofString())
    .thenApply(response ->
            response.statusCode() == 503
                    ? "service-unavailable"
                    : response.body());
```

If logic inside `thenApply` throws `IllegalArgumentException` due to parsing/validation, the **subsequent stage** completes abnormally. That is not necessarily a network error.

### 6.2. `exceptionally`: Recovering with a Value of the Same Type

`exceptionally(fn)` runs when the prior stage completes abnormally, supplying a replacement result:

```java
CompletableFuture<String> summary = client.sendAsync(
        request, HttpResponse.BodyHandlers.ofString())
    .thenApply(response -> "status=" + response.statusCode())
    .exceptionally(error ->
            "transport-or-processing-error:" +
                    unwrap(error).getClass().getSimpleName());
```

`exceptionally` **does not run for HTTP 503** if `thenApply` already produced `"status=503"` normally. Moreover, using fallbacks like `""` or `null` can **mask failures**; recover only when business rules allow it.

### 6.3. `handle`: Handling Both Normal and Abnormal Outcomes

`handle((response, error) -> ...)` runs in both branches and **produces a new value**:

```java
CompletableFuture<String> outcome = client.sendAsync(
        request, HttpResponse.BodyHandlers.ofString())
    .handle((response, error) -> {
        if (error != null) {
            return "failed:" +
                    unwrap(error).getClass().getSimpleName();
        }
        return "HTTP " + response.statusCode();
    });
```

If the `handle` callback returns normally, the new future completes normally even though the source future failed. Distinguish between the **original future** and the **handled future**.

### 6.4. `whenComplete`: Observing, Not Primarily Recovering

`whenComplete((response, error) -> ...)` is typically used for metrics, tracing, or cleanup:

```java
CompletableFuture<HttpResponse<String>> observed = client.sendAsync(
        request, HttpResponse.BodyHandlers.ofString())
    .whenComplete((response, error) -> {
        if (error != null) {
            System.err.println("failed:" +
                    unwrap(error).getClass().getSimpleName());
        } else {
            System.out.println("status:" + response.statusCode());
        }
    });
```

If the callback completes normally, `whenComplete` **preserves the original result/error** in the new stage. It differs from `handle`, which actively constructs a new result. If the observing callback itself throws an exception, the resulting stage can be affected.

| Method | When does the callback run? | Primary effect |
| --- | --- | --- |
| `thenApply` | When source is normal. | Transforms value into a new result. |
| `exceptionally` | When source is exceptional. | Supplies a fallback of the same type. |
| `handle` | Both success and failure. | Handles both branches and transforms the result. |
| `whenComplete` | Both success and failure. | Observes result/error, normally without changing them. |

The snippets above are **illustrative snippets** inside a method with `client`, `request`, and `unwrap`, not standalone Java files.

## 7. Complete Java 11+ Program Without Internet Access

The program creates a **loopback `127.0.0.1`** server with four endpoints:

- `/ok`: HTTP 200, body `OK`.
- `/error`: HTTP 503, complete body — normal future.
- `/broken`: declares `Content-Length` of 50 bytes, but sends only 5 bytes `"short"` and closes — simulates an I/O error while receiving the body.
- `/slow`: sleeps 500 ms before replying, while the request has a 100 ms timeout — simulates request timeout.

The fixture server is `com.sun.net.httpserver.HttpServer` from the JDK's `jdk.httpserver` module. **The real HTTP client in this lesson remains `java.net.http.HttpClient`**. The example runs on the classpath with no external libraries.

Save as **`AsyncHttpErrorsDemo.java`**:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;

public class AsyncHttpErrorsDemo {
    static void reply(HttpExchange exchange, int status, String text)
            throws IOException {
        try {
            byte[] data = text.getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders()
                    .set("Content-Type", "text/plain; charset=utf-8");
            exchange.sendResponseHeaders(status, data.length);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write(data);
            }
        } finally {
            exchange.close();
        }
    }

    static Throwable unwrap(Throwable throwable) {
        while ((throwable instanceof CompletionException
                 || throwable instanceof ExecutionException)
                && throwable.getCause() != null) {
            throwable = throwable.getCause();
        }
        return throwable;
    }

    static HttpRequest get(URI target, Duration timeout) {
        return HttpRequest.newBuilder(target)
                .timeout(timeout)
                .GET()
                .build();
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/ok",
                exchange -> reply(exchange, 200, "OK"));
        server.createContext("/error",
                exchange -> reply(exchange, 503, "please retry later"));
        server.createContext("/broken", exchange -> {
            try {
                exchange.getResponseHeaders()
                        .set("Content-Type", "text/plain; charset=utf-8");
                exchange.sendResponseHeaders(200, 50);
                try (OutputStream out = exchange.getResponseBody()) {
                    out.write("short".getBytes(StandardCharsets.UTF_8));
                }
            } catch (IOException ignored) {
                // Fixture: intentionally truncate body before declared length.
            } finally {
                exchange.close();
            }
        });
        server.createContext("/slow", exchange -> {
            try {
                Thread.sleep(500);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
            try {
                reply(exchange, 200, "too late");
            } catch (IOException ignored) {
                exchange.close();
            }
        });
        server.start();

        try {
            URI base = URI.create(
                    "http://127.0.0.1:" + server.getAddress().getPort());
            HttpClient client = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .connectTimeout(Duration.ofSeconds(2))
                    .build();

            HttpResponse<String> good = client.sendAsync(
                    get(base.resolve("/ok"), Duration.ofSeconds(3)),
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8)).join();
            System.out.println("ok=" + good.statusCode() + ":" + good.body());

            CompletableFuture<HttpResponse<String>> statusFuture =
                    client.sendAsync(
                            get(base.resolve("/error"), Duration.ofSeconds(3)),
                            HttpResponse.BodyHandlers.ofString(
                                    StandardCharsets.UTF_8));
            HttpResponse<String> statusResponse = statusFuture.join();
            System.out.println("status=" + statusResponse.statusCode());
            System.out.println("statusExceptional=" +
                    statusFuture.isCompletedExceptionally());

            CompletableFuture<HttpResponse<String>> failed =
                    client.sendAsync(
                            get(base.resolve("/broken"), Duration.ofSeconds(3)),
                            HttpResponse.BodyHandlers.ofString(
                                    StandardCharsets.UTF_8));
            String outcome = failed.handle((response, error) -> {
                if (error == null) {
                    return "unexpected-success";
                }
                return unwrap(error) instanceof IOException
                        ? "io-failure" : "other-failure";
            }).join();
            System.out.println("broken=" + outcome);
            System.out.println("brokenExceptional=" +
                    failed.isCompletedExceptionally());

            CompletableFuture<HttpResponse<String>> timeout =
                    client.sendAsync(
                            get(base.resolve("/slow"), Duration.ofMillis(100)),
                            HttpResponse.BodyHandlers.ofString(
                                    StandardCharsets.UTF_8));
            String timeoutOutcome = timeout.handle((response, error) -> {
                if (error == null) {
                    return "unexpected-success";
                }
                return unwrap(error) instanceof HttpTimeoutException
                        ? "request-timeout" : "other-failure";
            }).join();
            System.out.println("timeout=" + timeoutOutcome);

            try {
                failed.join();
                System.out.println("joinFailure=missed");
            } catch (CompletionException ex) {
                System.out.println("joinCauseIsIOException=" +
                        (unwrap(ex) instanceof IOException));
            }
            try {
                failed.get();
                System.out.println("getFailure=missed");
            } catch (ExecutionException ex) {
                System.out.println("getCauseIsIOException=" +
                        (unwrap(ex) instanceof IOException));
            }

            CompletableFuture<String> recovery = client.sendAsync(
                    get(base.resolve("/error"), Duration.ofSeconds(3)),
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8))
                    .thenApply(response -> response.statusCode() >= 500
                            ? "service-unavailable" : response.body())
                    .exceptionally(error -> "network-failure");
            System.out.println("handledStatus=" + recovery.join());
        } finally {
            server.stop(0);
        }
    }
}
```

Compile and run with a JDK supporting Java 11 level:

```bash
javac -encoding UTF-8 --release 11 AsyncHttpErrorsDemo.java
java AsyncHttpErrorsDemo
```

**Actual output verified on JDK 24 when compiling with `--release 11`:**

```text
ok=200:OK
status=503
statusExceptional=false
broken=io-failure
brokenExceptional=true
timeout=request-timeout
joinCauseIsIOException=true
getCauseIsIOException=true
handledStatus=service-unavailable
```

### 7.1. Explaining Each Result

- `ok=200:OK`: `sendAsync` completes normally with response status 200 and body `OK`.
- `status=503`/`statusExceptional=false`: 503 is a **real HTTP response**, not making the future exceptional.
- `broken=io-failure`/`brokenExceptional=true`: the server declared 50 bytes but sent only 5. With `ofString`, ending prematurely causes an I/O error reflected in the future.
- `timeout=request-timeout`: request timeout is 100 ms while the server waits 500 ms; the cause is `HttpTimeoutException`.
- `joinCauseIsIOException=true`: `join` wraps the I/O error in `CompletionException` and can be unwrapped.
- `getCauseIsIOException=true`: `get` wraps the abnormal failure in `ExecutionException`.
- `handledStatus=service-unavailable`: `thenApply` checks 503 and returns a business result; `exceptionally` **does not run** because the upstream stage did not fail.

Specific network errors and messages can vary by JDK, OS, or HTTP version. This is output from a successful run in the test environment; in CI tests, assert **behavior categories/error groups**, avoiding coupling to JDK messages or overly tight timeout margins.

## 8. Timeouts: Distinguishing Three Layers

### 8.1. Connect Timeout

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .build();
```

This configuration applies to **establishing a new connection**, not the full-body duration limit or a per-request deadline. An already open, reused connection may skip the connect phase altogether. `HttpConnectTimeoutException` is a subclass of `HttpTimeoutException`.

### 8.2. Request Timeout

```java
HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();
```

This is the **request** timeout per the HTTP Client contract. When a request times out waiting for a response, the future can complete abnormally with `HttpTimeoutException`. With streaming body handlers, the response future may complete earlier than reading the entire body, so add separate limit/cancellation policies for the stream-consumption phase when needed.

### 8.3. Timeout Waiting on a Future

```java
HttpResponse<String> response = future.get(2, TimeUnit.SECONDS);
```

`get(timeout, unit)` limits **how long the calling thread waits on the future**, potentially throwing `TimeoutException` if no result is ready. It **does not prove the HTTP request was cancelled**. The statement above is a snippet requiring declaring/handling checked exceptions from `get`.

`CompletableFuture.orTimeout(...)`, available since Java 9, can complete a future abnormally with `TimeoutException` after a deadline; `completeOnTimeout(...)` can supply a replacement value. These are `CompletableFuture` mechanisms, **not** proof that the server never received the request or that all network resources were freed.

| Deadline | Error/effect | What must not be inferred |
| --- | --- | --- |
| `connectTimeout` | Possibly `HttpConnectTimeoutException`. | Does not guarantee the request/body finishes within that duration. |
| `HttpRequest.timeout` | Possibly `HttpTimeoutException`. | Does not replace all bounds for long streams. |
| `future.get(timeout)` | `TimeoutException` for the waiting caller. | Does not automatically cancel network activity. |
| `future.orTimeout(...)` | Future can become exceptional with `TimeoutException`. | Not a server-side operation rollback. |

## 9. Cancellation and `InterruptedException`

### 9.1. Cancelling a Future

`CompletableFuture.cancel(true)` can transition an incomplete future to cancelled; `isCancelled()` and `isCompletedExceptionally()` can both return `true`. Reading the result via `join()/get()` can throw `CancellationException`.

For futures returned by `HttpClient.sendAsync`, cancellation may attempt to terminate the HTTP exchange, **but does not guarantee the request never reached the server**. A POST request creating an order or payment may already have been processed by the server before the client calls cancel. Do not automatically resend or treat cancel as rollback.

### 9.2. Thread Interrupted While Waiting on `get`

```java
try {
    HttpResponse<String> response = future.get();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    // Stop or propagate error to the coordinating layer.
}
```

This snippet also needs to handle `ExecutionException` in a real program. When catching `InterruptedException`, **restore the interrupt flag** instead of swallowing the error. `join()` does not declare checked `InterruptedException`; synchronous `HttpClient.send(...)` can throw `InterruptedException` directly.

## 10. Retries: Do Not Retry Every `IOException`

A timeout or closed socket **does not prove the server has not processed the request**. Retrying is only safe when combining operation type, body replayability, and server contract:

| Scenario | Guidance |
| --- | --- |
| GET reading a resource, transient network error | Can retry with max attempts and exponential backoff/jitter. |
| Status 429 | Respect `Retry-After`, rate limits, and quotas. |
| Status 503 | Can consider retrying per endpoint contract. |
| Status 400/401/403 | Do not retry verbatim without fixing input/permissions/authentication. |
| Invalid TLS certificate/hostname | Never disable TLS verification to bypass; fix trust configuration. |
| POST with side effects failing after send | Retry only when an idempotency/anti-duplicate mechanism is designed. |
| Caller intentionally cancelled | Usually respect cancellation; do not auto-retry. |

Do not assume every `BodyPublisher` can reread/replay a body after failure. Especially with `ofInputStream(supplier)`, the supplier must fulfill the contract of creating a fresh source if the request is resent.

Bound **attempt count, total duration, concurrency, and backoff** to prevent retry storms. If a connection drops after the server processed the request, retrying without idempotency can create duplicate data.

## 11. Late Errors When Receiving a Streaming Body

See example:

```java
CompletableFuture<HttpResponse<java.io.InputStream>> future =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofInputStream());
```

The future can complete normally once response headers and stream are ready, **before the entire body is read**. When consuming the body:

```java
CompletableFuture<Long> processed = client.sendAsync(
        request, HttpResponse.BodyHandlers.ofInputStream()
).thenApply(response -> {
    long total = 0;
    try (java.io.InputStream in = response.body()) {
        byte[] buffer = new byte[8192];
        int n;
        while ((n = in.read(buffer)) != -1) {
            total += n;
            if (total > 1_000_000) {
                throw new IOException("Response too large");
            }
        }
        return total;
    } catch (IOException e) {
        throw new java.io.UncheckedIOException(e);
    }
});
```

This is an **illustrative snippet** with `client`/`request` in scope. `thenApply` here may wait on network data while reading the stream. In applications with many requests, consider `thenApplyAsync(..., executor)` with bounded concurrency where appropriate.

**Key points:**
- Close the stream via `try-with-resources` whether reading succeeds, hits an I/O error, or exceeds limits.
- The `processed` stage can become exceptional due to `UncheckedIOException` thrown while consuming the body, even though the **initial response future** returned normally.
- `statusCode() == 200` does not prove all bytes/business objects were downloaded completely.
- The 1 MB limit in this snippet is only an example. For large/untrusted content, enforce size, duration, and source policies.
- If using `BodyHandlers.ofLines()`, you must close `Stream<String>` and may receive `UncheckedIOException` during terminal operations.

## 12. Safe Logging, Observability, and Error Classification

When recording a failed HTTP call, useful fields include method, sanitized hostname/endpoint, duration, attempt count, **failure phase**, exception category, and status/headers when an **actual response exists**.

Avoid:
- Arbitrarily assigning status `500` to an I/O error that had no HTTP response.
- Logging raw `Authorization` headers, bearer tokens, cookies, sensitive URL queries, or request/response bodies containing private data.
- Relying on exact system error message wording to make retry decisions or business classifications.
- Turning all errors into an empty body and reporting success.

In layered systems, represent outcomes as explicit branches: **success**, **HTTP error**, **transport error**, **timeout**, **cancelled**, and **processing error**. Convert errors to fallbacks only when permitted by the business contract.

## 13. Recommended Test Matrix

| Case | Input/scenario | Verification |
| --- | --- | --- |
| Success | Server returns 200 and valid body. | Normal future, correct data. |
| HTTP error | Server returns 404/503 and complete body. | Normal future; `statusCode()` reflects error. |
| Truncated body | Server declares longer body than bytes sent. | With `ofString`, future fails with I/O error; no valid body returned. |
| Request timeout | Server is slower than `request.timeout`. | Exceptional completion with `HttpTimeoutException`/matching group. |
| Connect timeout | Connection not established within limit. | Classify connect timeout; avoid flaky public network fixtures. |
| TLS failure | Untrusted certificate in internal test. | TLS failure; do not weaken security policy. |
| Callback error | Parser in `thenApply` throws controlled error. | Downstream stage exceptional; distinguished as application error. |
| Recovery | `exceptionally` returns permitted fallback. | Future recovers explicitly without hiding out-of-contract errors. |
| Cancellation | Caller cancels running future. | Cancelled state; do not assume server rollback. |
| Streaming body error | I/O failure reading `InputStream` after response. | Late error detected and stream closed. |
| Validation error | HTTP 200 but JSON/body violates schema. | Content/validation error, not reported as network failure. |

Do not write negative tests catching **every `Throwable`** and reporting PASS, because that can catch test `AssertionError`s too. In the complete example, truncated-body failures are verified with `instanceof IOException` after unwrapping, while status 503 is verified separately as a valid response.

## 14. Common Mistakes and Fixes

| Mistake | Why it is wrong | Correct approach |
| --- | --- | --- |
| Thinking `future.join()` returning a 503 response means the future failed. | 503 is an HTTP status, not automatically an exception. | Check `response.statusCode()`. |
| Handling only `exceptionally` for all 4xx/5xx errors. | That callback runs only on exceptional stages. | Classify statuses in the normal branch. |
| Catching `IOException` directly around `future.join()`. | `join()` throws runtime `CompletionException`. | Unwrap cause before classifying. |
| Thinking `join()` and `get()` throw the same exceptions. | `get()` throws `ExecutionException`/`InterruptedException`. | Pick the right API and handle its wrapper properly. |
| Checking `IOException` before `HttpTimeoutException`. | Broad branch swallows timeout subtype. | Check subtype first. |
| Thinking `isDone() == true` means request succeeded. | Completion can be due to exception/cancellation. | Inspect outcome and state appropriately. |
| Thinking `whenComplete` always recovers errors. | Primarily for observation; does not turn errors into results. | Use `handle`/`exceptionally` when needed. |
| Returning `""` fallback for every error. | Masks real failures. | Return meaningful error results or propagate failures. |
| Thinking `get(timeout)` expiration means the request was cancelled. | Only the caller stopped waiting. | Cancel/clean up separately when needed. |
| Thinking `cancel(true)` guarantees the server hasn't processed the request. | Not a transaction rollback. | Clear idempotency and cancellation policies. |
| Reporting `thenApply` parse errors as network errors. | Callback errors are not necessarily transport-related. | Separate parsing/validation layers. |
| Thinking an `ofInputStream` response means download is finished. | Stream still has unread bytes. | Read/close stream and handle late errors. |
| Infinitely retrying POST after socket reset. | Server may have already processed the action. | Conditional retries and deduplication. |
| Logging full headers and bodies. | Leaks sensitive data. | Log sanitized metadata. |

## 15. Self-Assessment Exercises

**Q1.** A server returns a complete HTTP 503. Must `future.isCompletedExceptionally()` be `true`?

**Answer:** No. The future can complete normally with an `HttpResponse` where `statusCode() == 503`.

**Q2.** Does an exceptional future mean the server returned HTTP 500?

**Answer:** No. No response may have been received due to DNS, TLS, timeout, socket failure, or an application callback failure.

**Q3.** Why do `join()` and `get()` surface failures differently?

**Answer:** `join()` typically throws runtime `CompletionException`, while `get()` throws checked `ExecutionException`. Inspect `cause` to find the root cause.

**Q4.** Why check `HttpTimeoutException` before `IOException`?

**Answer:** Timeout is a subclass of `IOException`. Checking the general type first prevents classifying timeouts separately.

**Q5.** Does `exceptionally` run after HTTP 404?

**Answer:** No, if the prior stage received the 404 response normally and no callback explicitly threw an error for that status.

**Q6.** How does `handle` differ from `whenComplete`?

**Answer:** `handle` transforms both branches into a new value; `whenComplete` primarily observes and normally preserves the original result/error.

**Q7.** Does `future.get(2, TimeUnit.SECONDS)` throwing `TimeoutException` prove the server never received the request?

**Answer:** No. That is a wait timeout on the caller; the network exchange may still be ongoing.

**Q8.** Is there a contradiction if `ofInputStream` returns a response yet reading the stream hits `IOException`?

**Answer:** No. The response future can finish before the body-consumption phase; close the stream and report the late read error.

**Q9.** Can every POST encountering `ConnectException` be retried?

**Answer:** Not by default; you must understand side effects, retry contracts, and the endpoint's idempotency mechanism.

**Q10.** When `get()` throws `InterruptedException`, what should you do with the interrupt flag?

**Answer:** Restore it with `Thread.currentThread().interrupt()`, then stop or escalate the event to the coordinating layer.

**Q11.** A parser in `thenApply` throws `IllegalArgumentException`. Is this definitely an HTTP transport error?

**Answer:** No. The downstream stage is exceptional due to a **data-processing error**, not necessarily network failure.

**Q12.** Why avoid asserting exact `IOException` message strings in tests?

**Answer:** Message text can vary across JDKs, protocols, and operating systems. Assert error categories and business outcomes instead.

## 16. Summary and Official Documentation

- `HttpClient.sendAsync` in Java 11 returns `CompletableFuture<HttpResponse<T>>`. HTTP codes 404/503 are **statuses inside the response**, not automatic exceptional completions.
- `IOException` and subclasses such as `HttpTimeoutException` can complete a future abnormally; also distinguish callback/parse errors and cancellation.
- `join()` typically wraps errors in `CompletionException`; `get()` uses `ExecutionException`. Unwrap the appropriate wrapper before classifying errors.
- `thenApply` is for normal completion; `exceptionally` for error recovery; `handle` for both; `whenComplete` for observation.
- Distinguish connection timeout, request timeout, and future-wait timeout. Never treat timeout/cancellation as proof of server rollback.
- Retries must respect idempotency, attempt caps, backoff, deadlines, and request-body replayability.
- For streaming bodies, the response future may complete before reading the whole body; always close streams and handle I/O errors in the consumption phase.
- These concepts and APIs **remain applicable in modern Java**, without relying on experimental or deprecated approaches.

References:
- [Oracle Java SE 11 — HttpClient.sendAsync](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html).
- [Oracle Java SE 11 — HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html).
- [Oracle Java SE 11 — HttpTimeoutException](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpTimeoutException.html).
- [Oracle Java SE 11 — HttpConnectTimeoutException](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpConnectTimeoutException.html).
- [Oracle Java SE 11 — CompletableFuture](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/CompletableFuture.html).
- [Oracle Java SE 11 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html).
- [Oracle Java SE 11 — CompletionException](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/CompletionException.html).
- [Oracle Java SE 11 — ExecutionException](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/ExecutionException.html).