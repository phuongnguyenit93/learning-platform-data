# `HttpTimeoutException` and `HttpConnectTimeoutException` in Asynchronous HTTP (Java 11+)

## Objectives

When an application calls an API with `HttpClient.sendAsync(...)`, a request can take too long either because **a connection could not be established** or because **the request was sent but no response arrived within the deadline**. Java 11 provides two exceptions in `java.net.http` to distinguish these timeout scenarios:

- `HttpConnectTimeoutException`: exceeded the configured time for **establishing a new connection**.
- `HttpTimeoutException`: exceeded the wait time for **an HTTP request's response** per request configuration; it is also the **superclass** of the connect-timeout exception.

Both APIs continue to be supported in modern Java. They are especially important in **asynchronous** HTTP because failures normally flow through `CompletableFuture` rather than being thrown directly at the `sendAsync(...)` call statement.

After this lesson, you will be able to:

1. Configure timeouts properly at the **client level** and **request level** using `Duration`.
2. Distinguish the two exception types, understand their inheritance hierarchy, and check them in the right order.
3. Catch asynchronous errors using `handle(...)`/`whenComplete(...)`, as well as `join()`/`get()`.
4. Write a runnable Java 11 example producing a genuine response timeout with an internal HTTP server.
5. Avoid confusing **HTTP Client timeouts** with `java.util.concurrent.TimeoutException` when waiting on a future.
6. Design safe retries, cancellation, deadlines, and logging for production requests.

**Version:** code in this lesson compiles with `javac --release 11`; it depends on no external HTTP libraries and uses no preview or deprecated approaches.

## 1. Lifecycle Diagram of an HTTP Request

An HTTP call typically passes through multiple phases:

```text
Application builds HttpRequest
       |
       v
client.sendAsync(request, bodyHandler)
       |
       +-- Need to open a new connection?
       |       |
       |       +-- Yes: establish connection (TCP, TLS/proxy per path)
       |       |             |
       |       |             +-- exceeds connectTimeout
       |       |                      -> HttpConnectTimeoutException
       |       |
       |       +-- No: can reuse existing connection
       |                     (connectTimeout does not apply this round)
       v
Send HTTP request / wait for response
       |
       +-- response not received within request.timeout
       |             -> HttpTimeoutException
       |
       +-- response arrives on time
                     -> BodyHandler processes body
                     -> CompletableFuture completes with body type
```

This diagram is a **conceptual model**, not claiming that every DNS, proxy, and TLS step is timed identically across all implementations/JDKs. Timeouts can overlap, and the actual exception received depends on which expires first. Rely on the actual exception type observed, not guesses based purely on elapsed seconds.

In particular, an API with a **streaming** response body can complete returning `HttpResponse<InputStream>` once headers/stream are ready **before the caller finishes reading the body**. Therefore, do not assume `request.timeout(...)` replaces all forms of **read-idle timeout, business workflow deadlines, or body size limits**.

## 2. Two Timeouts Configured in Two Places

| Property | Connection timeout | Request/response timeout |
| --- | --- | --- |
| Configuration | `HttpClient.newBuilder().connectTimeout(duration)` | `HttpRequest.newBuilder(uri).timeout(duration)` |
| Scope | **Client**; only when establishing a new connection is required | Individual **request**; response wait limit per HTTP Client contract |
| Characteristic exception | `HttpConnectTimeoutException` | `HttpTimeoutException` |
| If client reuses a connection | No new connect operation to bound | Can still time out on a slow response |
| When unconfigured | No explicit connect timeout set via builder | Java 11 treats request response wait as unbounded |
| Automatically caps total bytes/sec? | No | No |

### 2.1. `HttpClient.Builder.connectTimeout`

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();
```

This is an **illustrative** snippet; import `java.net.http.HttpClient` and `java.time.Duration`.

Per the Javadoc, if **a new connection must be established** and cannot be completed within the configured `Duration`, `send(...)` throws `HttpConnectTimeoutException` or `sendAsync(...)` completes **exceptionally** with that exception type.

**Connect timeout is not a "timeout for every request".** If the same client has an eligible connection to reuse and does not need a new connection, this limit **does not apply** to that call. Therefore, with keep-alive/HTTP/2 systems, a per-request timeout is still necessary.

A new connection may be needed when calling a different origin, an old connection closed, the pool decides to open another connection, or proxy/network routing changes. There is no guarantee of "one request = one connection", nor can you force every call to trigger a connect timeout while reusing a single client.

### 2.2. `HttpRequest.Builder.timeout`

```java
HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();
```

This is an **illustrative** snippet with `URI uri` defined and `HttpRequest`, `Duration` imported. If the response does not arrive within the configured limit, `send(...)` can throw `HttpTimeoutException`, while `sendAsync(...)` completes exceptionally with `HttpTimeoutException`.

The timeout value is attached to the **built request**, not the whole client. One shared `HttpClient` can send quick requests with short timeouts and reporting requests with longer timeouts.

Both builders above require a **positive** `Duration`. Passing `Duration.ZERO` or a negative duration throws `IllegalArgumentException`. Do not treat `Duration.ZERO` as "wait forever"; if you truly want no timeout, **omit the call** rather than passing 0.

### 2.3. Configuring Both Together

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(6))
        .GET()
        .build();
```

This snippet illustrates configuration; it depends on `URI uri` and appropriate imports. Setting limits like this is useful when bounding both connection setup and response waiting. **The numbers 2 and 6 are only examples**, not default SLAs for every system.

If the two limits could expire close together, **there is no guarantee you will always receive the exception for "the shorter timeout" in a rigid order**. Connection and request phases can overlap; HTTP paths, proxies, and callback ordering also play a role. Classify based on the actual exception reported.

## 3. Inheritance Hierarchy: Catch Connect-Timeout First

Java 11 API signature:

```text
java.lang.Throwable
  -> java.lang.Exception
     -> java.io.IOException
        -> java.net.http.HttpTimeoutException
           -> java.net.http.HttpConnectTimeoutException
```

In other words:

- `HttpTimeoutException extends IOException`.
- `HttpConnectTimeoutException extends HttpTimeoutException`.
- Any `HttpConnectTimeoutException` is also an `HttpTimeoutException` when tested with `instanceof`.
- A general `HttpTimeoutException` is **not** necessarily a connect-timeout.

**For synchronous HTTP `send()`**, the correct `catch` order is:

```java
try {
    HttpResponse<Void> response = client.send(
            request, HttpResponse.BodyHandlers.discarding());
    System.out.println(response.statusCode());
} catch (HttpConnectTimeoutException ex) {
    System.err.println("Connect timeout");
} catch (HttpTimeoutException ex) {
    System.err.println("Request timeout");
} catch (IOException ex) {
    System.err.println("HTTP I/O error");
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    System.err.println("Interrupted");
}
```

This is an **illustrative snippet inside a method** with `client` and `request` already defined. It requires importing `java.io.IOException` and `java.net.http.*`. Placing `catch(HttpTimeoutException)` before `catch(HttpConnectTimeoutException)` makes the latter **unreachable**, causing a compile error. For synchronous calls, remember to restore the interrupt flag when catching `InterruptedException` if the method does not rethrow it.

The broader `IOException` branch can include network errors, DNS, TLS, connection refused, closed streams, etc. **Not every connection error is an `HttpConnectTimeoutException`.**

## 4. In `sendAsync`: Exceptions Travel Through `CompletableFuture`

Call:

```java
CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());
```

This is an illustrative snippet requiring `client`/`request` and relevant imports. `sendAsync(...)` returns a `CompletableFuture` so the application can proceed with other work instead of blocking the calling thread.

When a timeout occurs **asynchronously**:

- The future completes **exceptionally** with a cause from the `HttpTimeoutException` family.
- `future.join()` when retrieving the result can throw `CompletionException` (unchecked), with the HTTP exception in `getCause()` or deeper.
- `future.get()` uses the `Future` API and can throw `ExecutionException` (checked), also requiring unwrapping the cause.
- Callbacks of `handle((value, failure) -> ...)`, `whenComplete(...)`, or `exceptionally(...)` can receive a wrapped `Throwable`; handle wrappers rather than only checking `instanceof HttpTimeoutException` on the outermost wrapper.
- Validation errors at API call time (such as invalid request arguments) can still be thrown **synchronously**, so do not assume every mistake goes through the future.

### Unwrapping `CompletionException`

A simple helper:

```java
private static Throwable rootCause(Throwable error) {
    while (error instanceof CompletionException
            && error.getCause() != null) {
        error = error.getCause();
    }
    return error;
}
```

This is an illustrative method inside a Java class requiring `import java.util.concurrent.CompletionException`. If you also handle `future.get()`, unwrap `ExecutionException` as well or read `e.getCause()` in a separate catch. **Do not automatically strip every `cause` to the point of losing error context**; unwrap only well-defined future wrappers.

Because `HttpConnectTimeoutException` is a subclass of `HttpTimeoutException`, both callbacks and catch blocks should check connect timeout first:

```java
Throwable cause = rootCause(failure);
if (cause instanceof HttpConnectTimeoutException) {
    // New connection did not complete before connectTimeout.
} else if (cause instanceof HttpTimeoutException) {
    // Request/response timeout expired.
} else {
    // Other error; do not arbitrarily classify as timeout.
}
```

This is an illustrative snippet using an existing `failure`, requiring imports for the exception classes. Never print/write confidential data from URIs, headers, or bodies when logging errors.

## 5. Runnable Java 11 Program: Slow Response and Error Classification

To get **relatively repeatable results without relying on the Internet**, the program starts an HTTP server on `127.0.0.1` with a random port:

- `/fast` immediately returns body `OK` and HTTP 200.
- `/slow` intentionally sleeps about 1,000 ms before returning the body.
- The client uses `connectTimeout(2 seconds)` and sends a `/slow` request with `timeout(150 ms)`. Because loopback connections normally establish quickly, a **request timeout** occurs.
- The callback branch checks `HttpConnectTimeoutException` **before** `HttpTimeoutException`. It does not try to fake a connect-timeout by contacting an unreliable host.
- The last line verifies the type relationship between the two classes via `isAssignableFrom(...)`, rather than fabricating exceptions during connection.

**File `AsyncTimeoutDemo.java` — Java 11+**

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

public class AsyncTimeoutDemo {
    private static void respond(HttpExchange exchange, String text)
            throws IOException {
        byte[] data = text.getBytes(StandardCharsets.UTF_8);
        exchange.sendResponseHeaders(200, data.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(data);
        }
    }

    private static Throwable rootCause(Throwable error) {
        while (error instanceof CompletionException
                && error.getCause() != null) {
            error = error.getCause();
        }
        return error;
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/fast",
                exchange -> respond(exchange, "OK"));
        server.createContext("/slow", exchange -> {
            try {
                Thread.sleep(1_000);
                respond(exchange, "TOO LATE");
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            } catch (IOException ex) {
                // Client may have timed out and closed the exchange.
            } finally {
                exchange.close();
            }
        });
        server.start();

        try {
            String base = "http://127.0.0.1:"
                    + server.getAddress().getPort();
            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(2))
                    .build();

            HttpRequest fast = HttpRequest.newBuilder(
                    URI.create(base + "/fast"))
                    .timeout(Duration.ofSeconds(3))
                    .GET()
                    .build();
            CompletableFuture<HttpResponse<String>> okFuture =
                    client.sendAsync(fast,
                            HttpResponse.BodyHandlers.ofString(
                                    StandardCharsets.UTF_8));
            HttpResponse<String> ok = okFuture.join();
            System.out.println(
                    "fast=" + ok.statusCode() + " " + ok.body());

            HttpRequest slow = HttpRequest.newBuilder(
                    URI.create(base + "/slow"))
                    .timeout(Duration.ofMillis(150))
                    .GET()
                    .build();
            String outcome = client.sendAsync(slow,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8))
                    .handle((response, failure) -> {
                        if (failure == null) {
                            return "unexpected="
                                    + response.statusCode();
                        }
                        Throwable cause = rootCause(failure);
                        if (cause instanceof
                                HttpConnectTimeoutException) {
                            return "connect-timeout";
                        }
                        if (cause instanceof HttpTimeoutException) {
                            return "request-timeout";
                        }
                        throw new CompletionException(cause);
                    }).join();
            System.out.println("slow=" + outcome);
            System.out.println("connectSubtype="
                    + HttpTimeoutException.class.isAssignableFrom(
                            HttpConnectTimeoutException.class));
        } finally {
            server.stop(0);
        }
    }
}
```

### Compiling and Running

Save with the exact name `AsyncTimeoutDemo.java`; from the directory containing the file:

```bash
javac -encoding UTF-8 AsyncTimeoutDemo.java
java AsyncTimeoutDemo
```

If using a newer JDK and wanting to verify Java 11 API compatibility:

```bash
javac --release 11 -encoding UTF-8 AsyncTimeoutDemo.java
java AsyncTimeoutDemo
```

**Verified stdout:**

```text
fast=200 OK
slow=request-timeout
connectSubtype=true
```

The program was **successfully compiled with `--release 11`** and run on an installed JDK, producing those exact three lines. Output depends on the system being able to schedule server/client in time; abnormally overloaded environments can cause variations, so in critical automated tests use state synchronization and sufficiently wide timing margins.

### Detailed Explanation

1. `HttpServer` belongs to the JDK's `jdk.httpserver` module and is a lightweight server for **local** examples requiring no Internet or credentials. In custom modular environments, ensure this module is available.
2. `/fast` returns HTTP 200 and `OK`. `okFuture.join()` retrieves `HttpResponse<String>` once `BodyHandlers.ofString(UTF_8)` processes the body.
3. `/slow` sleeps 1,000 ms, longer than the 150 ms request timeout. With loopback connections establishing quickly, the client normally reports `HttpTimeoutException`.
4. Async differs from sync: `sendAsync` returns a Future, while failures arrive in `handle`'s `failure` parameter. The helper unwraps `CompletionException`, then checks the subclass before the superclass.
5. `handle` converts the failure into **an outcome string** so the program can print it. In production, you may choose to propagate the error, record metrics, or perform controlled retries; **never turn every error into "success" merely to make a pipeline look green**.
6. `connectSubtype=true` only confirms the **inheritance relationship**. The demo **does not** trigger an actual connect-timeout, because producing repeatable connect timeouts solely via a public IP address is not reliable.
7. When the client times out and cancels the exchange, the server is still sleeping and may hit an `IOException` trying to write the response. The demo catches server-side network errors to keep the test clean; in real systems, log/measure errors per operational policy.
8. `server.stop(0)` stops the server in `finally`. This small sample does not need `client.close()` because lifecycle APIs of that sort were only added in Java 21; in Java 11 you typically manage a shared client over the application's lifecycle.

**Do not interpret stdout `slow=request-timeout` as proof the server stopped processing.** A client-side timeout does not mean the server did not process the request or create side effects; this is critical for POST/PUT.

## 6. Why Not Try to Trigger `HttpConnectTimeoutException` Using a Random IP?

Many online examples use an "apparently unresponsive" IP and set `connectTimeout(100 ms)` to demonstrate. This approach **is unreliable for automated tests**:

- The OS or router may report "Network unreachable" immediately instead of hanging until connect timeout.
- A firewall may send a TCP reset, producing `ConnectException: Connection refused` or another I/O error.
- Proxies, VPNs, DNS, and network policies on the test machine can alter routing.
- An address that does not respond today may respond tomorrow, breaking the test.
- If a connection is reused, no new connection phase occurs, so `connectTimeout` does not apply that time.

If you need to test **real** connect-timeout scenarios, set up a controlled test network environment that drops/delays connections (your own container/network namespace/test proxy/firewall) and set an appropriate client timeout. In typical CI pipelines, prefer **testing classification logic via subclass relationships and mocked unit tests** rather than depending on an arbitrary Internet host.

**Connection refused is not equivalent to connection timeout.** For instance, a loopback port with no listening server normally throws `ConnectException` quickly rather than `HttpConnectTimeoutException`.

## 7. Handling Asynchronous Exceptions by Callback Style

### 7.1. `handle(...)`: Converting Result or Error into Another Value

```java
CompletableFuture<String> label = client.sendAsync(
        request, HttpResponse.BodyHandlers.ofString())
        .handle((response, error) -> {
            if (error == null) {
                return "HTTP " + response.statusCode();
            }
            Throwable cause = rootCause(error);
            if (cause instanceof HttpConnectTimeoutException) {
                return "CONNECT_TIMEOUT";
            }
            if (cause instanceof HttpTimeoutException) {
                return "REQUEST_TIMEOUT";
            }
            return "OTHER_FAILURE";
        });
```

This is an **illustrative** snippet inside a class having the `rootCause(Throwable)` helper from the full example and pre-existing `client`/`request`. `handle` executes on both success and failure branches, returning a new `String` future. This can be convenient for UI/status reporting, but collapsing every `Throwable` into `OTHER_FAILURE` and treating it as normal hides real failures.

### 7.2. `whenComplete(...)`: Observing Result/Error Without Altering State

```java
CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofString());

CompletableFuture<HttpResponse<String>> logged =
        future.whenComplete((response, error) -> {
            if (error != null) {
                Throwable cause = rootCause(error);
                System.err.println(
                        "HTTP failed: " + cause.getClass().getSimpleName());
            }
        });
```

This is an illustrative snippet using `rootCause` and existing variables. `whenComplete` is ideal for **recording metrics/logs** without changing the body type. Unless the callback itself throws a new error, a failed future generally continues in the failed state; therefore, to **recover** with a fallback per policy, use `handle` or `exceptionally`.

Never log full URI queries, bearer tokens, cookies, or response bodies when they may contain sensitive data.

### 7.3. `exceptionally(...)`: Same-Type Fallback

```java
CompletableFuture<HttpResponse<String>> recovered =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofString())
        .exceptionally(error -> {
            Throwable cause = rootCause(error);
            // Can decide retry/fallback based on cause.
            // Here rethrowing error instead of fabricating a fake response.
            throw new CompletionException(cause);
        });
```

This is an illustrative snippet and **does not perform retries itself**. `exceptionally` receives the error and can return a replacement value **of the same type** or rethrow; return a fake response only when the business contract genuinely permits it. On a write command timeout, "fallback = succeeded" can corrupt state.

### 7.4. `join()` and `get()` at Synchronous Boundaries

```java
try {
    HttpResponse<String> response = future.join();
} catch (CompletionException ex) {
    Throwable cause = rootCause(ex);
    // Classify HttpConnectTimeoutException before HttpTimeoutException.
}
```

This is an illustrative snippet with an existing `future`; `join()` still **blocks** the calling thread if the future is not complete. Inside UI/event loops, normally chain async callbacks instead of calling `join()` immediately.

`future.get()` throws `ExecutionException` on future failure, and can throw `InterruptedException`. With `get(timeout, TimeUnit)`, another kind of timeout comes into play, explained next.

## 8. Three Distinct Timeout Concepts: Do Not Mix Them Up

There are at least **three** kinds of timeouts related to `CompletableFuture` and HTTP:

| Scenario | API setting the limit | Typical exception |
| --- | --- | --- |
| New connection setup takes too long | `HttpClient.Builder.connectTimeout(Duration)` | `HttpConnectTimeoutException` (in `HttpTimeoutException` family) |
| HTTP response not received on time | `HttpRequest.Builder.timeout(Duration)` | `HttpTimeoutException` |
| Thread/caller waits too long on `Future` | `future.get(timeout, TimeUnit)` or `future.orTimeout(timeout, TimeUnit)` | `java.util.concurrent.TimeoutException` (different from HTTP exception family) |

### 8.1. `Future.get(timeout, unit)`

```java
try {
    HttpResponse<String> result =
            future.get(500, TimeUnit.MILLISECONDS);
} catch (TimeoutException ex) {
    // Caller itself ran out of patience waiting for the future.
    future.cancel(true); // Requests cancellation, no guarantee of instant stop.
}
```

This is an illustrative snippet with `future` already created, importing `TimeUnit`/`TimeoutException`, and **not showing** the `InterruptedException` and `ExecutionException` catches (which must be handled in full code).

If `get(500, ...)` expires, **the original future is not automatically cancelled**. It can keep running and sending data after the caller gave up waiting. Hence the sample calls `cancel(true)` per cancellation policy, though HTTP exchange cancellation is only **best effort**.

### 8.2. `CompletableFuture.orTimeout(...)`

```java
CompletableFuture<HttpResponse<String>> limited =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofString())
        .orTimeout(500, TimeUnit.MILLISECONDS);
```

This is an illustrative snippet. `orTimeout(...)` (available before Java 11) completes the future exceptionally with **`java.util.concurrent.TimeoutException`** if unfinished at expiration. It **does not** turn that error into `HttpTimeoutException`.

Moreover, completing the future due to an application-level timeout does not guarantee underlying HTTP tasks and I/O were cancelled/closed. If you need to actively cancel the HTTP exchange, design explicit cancellation and resource tracking. Calling `orTimeout` on the exact future returned by `sendAsync` mutates **that future**, rather than creating an independent watcher; avoid sharing the same future across multiple consumers with conflicting timeout policies.

### 8.3. Request Timeout Is Not an Automatic "Idle Timeout"

A streaming HTTP response can be handed to the caller **before all bytes are read**. If business requirements specify "every chunk must arrive within 3 seconds" or "a 10 GB download must finish in 30 minutes", design **idle timeouts, overall task deadlines, byte limits, backpressure, and cancellation** at the appropriate streaming layer. Do not assume `HttpRequest.timeout(...)` automatically enforces all of these SLAs across every `BodyHandler`.

## 9. Retrying After Timeout: Only When Truly Safe

A timeout **does not confirm the server did not process the request**. The request may have been sent—even committed on the server—while the response arrived late or was lost. Therefore:

- **GET** is normally safe/idempotent under HTTP semantics, though you must still verify quotas, target data, retry limits, and backoff.
- **PUT** is normally idempotent under HTTP semantics for the same resource/payload, though application workflows may add side effects; understand the API contract.
- **POST** must not be blindly resent unconditionally. For payments, order creation, business audit logs, or uploads, require an **idempotency key**, request ID, or state verification mechanism.
- If the body uses a `BodyPublisher` from a single-read stream source, retries might fail to resend the same payload; use a replayable source when policy allows.
- Retry only for properly classified errors, after **exponential backoff + jitter**, with a finite attempt count and **overall deadline**.
- Do not create a new client for every retry: a shared `HttpClient` manages connection resources better, provided configurations and security policies match.

**Do not retry every `IOException`:** authentication errors, bad inputs, TLS certificate failures, or invalid paths normally require different handling from transient network issues.

A safe retry flow:

```text
1. Evaluate whether the request is safe to replay.
2. Verify idempotency key / server-side operation ID.
3. Compute remaining time in the business deadline.
4. Identify specific error and recoverability.
5. Wait backoff with jitter (if permitted).
6. Resend with attempt limit and recalculated timeout.
7. Inspect final status, body, and server state.
```

Just because retrying `HttpConnectTimeoutException` is acceptable does not mean retrying `HttpTimeoutException` is equally safe: on a response timeout, the request **may already have reached the server**, carrying higher risk of duplicate side effects.

## 10. Cancellation and Resources After Timeout

When a future's result is no longer needed, you can call:

```java
future.cancel(true);
```

This is an illustrative snippet on the future returned by `sendAsync()`. Per Java HTTP Client documentation, cancelling the exchange is a **best-effort attempt**, not a server-side transaction revocation:

- The request may already have been sent, or the server may still be processing it.
- With HTTP/1.1, cancellation may abruptly close the underlying connection.
- With HTTP/2, cancellation may reset the stream or in some cases affect the connection.
- Response streams from `BodyHandlers.ofInputStream()` or related publishers still require proper lifecycle management/closing/cancellation; future timeouts do not prove all resources were released.

Avoid launching tens of thousands of async requests concurrently without concurrency limits. Short timeouts do not compensate for lacking queues/backpressure: most requests may already consume sockets, threads, and memory before timing out.

**Java 11 vs Java 21+:** `HttpClient` in Java 11 has no public `close()/shutdown()` API of the form added in Java 21. Do not copy `try (HttpClient client = ...)` using `AutoCloseable` from Java 21 code into a project that must compile with `--release 11`. This is a compatibility note, not saying Java 11 APIs are obsolete.

## 11. Logging and Metrics by True Root Cause

Useful information when evaluating timeouts in a system:

| Category | Metric/log to collect | Do not assume |
| --- | --- | --- |
| Connect timeout | Exception name, sanitized target, configured duration, new connection attempts | Every call underwent a new connection |
| Request timeout | Request limit, method, normalized endpoint, attempt count, latency | Server definitely did not receive/write the request |
| Other I/O error | `ConnectException`, DNS error, `SSLException`, EOF/reset... | All of them are timeouts and safe to retry |
| Async wrapper | Underlying cause class beneath `CompletionException`/`ExecutionException` | Outermost wrapper name describes the error |
| Resources | Concurrency, queue depth, open connections, body completion/cancellation | Timeouts automatically bound active socket count |
| Business outcome | Operation ID/idempotency key, final status when present, server-verified state | HTTP 200 or missing response always tells the full transaction state |

Never emit bearer tokens, cookies, passwords, or personal payloads into logs. Some URIs carry secrets in queries; mask them before logging. Metrics should separate `connect_timeout`, `response_timeout`, `future_wait_timeout`, and `other_io_error` to avoid misdiagnosis.

## 12. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Setting only `connectTimeout` and assuming every request has a timeout | Server may respond very slowly over an existing connection | Also set appropriate `HttpRequest.timeout` |
| Assuming connect timeout applies when reusing connections | No new connect phase to bound | Understand connection pooling; measure actual phases |
| Setting `Duration.ZERO` for "no wait" | `IllegalArgumentException` from builder | Use positive Duration; omit configuration if intentionally unbounded |
| Catching `HttpTimeoutException` before `HttpConnectTimeoutException` | Connect branch is unreachable in `catch` or misclassified by `instanceof` | Check subclass first |
| Catching `HttpTimeoutException` around `sendAsync(...)` call only | Async errors travel through the future, not the initiation call | Use `handle/whenComplete/exceptionally` or inspect cause in `join/get` |
| Checking `failure instanceof HttpTimeoutException` when `failure` is `CompletionException` | Fails to recognize underlying error type | Unwrap safely and classify cause |
| Treating `ConnectException: Connection refused` as timeout | Misdiagnoses network failure | Distinguish refused connection from connection timeout |
| Trying to reproduce connect timeout with random Internet IPs in CI | Flaky tests: sometimes DNS/route fails, sometimes connects | Unit-test classification; integration-test via controlled network harness |
| Confusing `future.get(timeout)` with `HttpRequest.timeout` | Catches wrong `TimeoutException` and fails to cancel HTTP exchange | Distinguish future-wait timeout from HTTP timeout |
| Thinking `orTimeout` guarantees closing sockets/stopping server work | Resources and side effects may continue | Manage cancellation/deadlines/response bodies independently |
| Retrying POST on `HttpTimeoutException` without idempotency | Risks duplicate transactions | Idempotency keys and state verification |
| Treating timeout as the cause of every I/O error | Misses TLS, DNS, auth, protocol, and server errors | Classify exceptions and statuses accurately |
| Creating a new client per request to "reset timeout" | Loses connection reuse, increases resource overhead | Keep a shared client with appropriate configuration |
| Not closing streaming response bodies after giving up waiting | May leak connections/response exchanges | Consume/close/cancel per handler contract |
| Setting overly short timeouts and blaming slow APIs | False failures from cold starts, TLS, network jitter | Size timeouts from real SLOs and measure percentiles |
| Swallowing `InterruptedException` in `send()` | Thread was interrupted but state is lost | Propagate or restore the interrupt flag |

## 13. Exercises and Review Questions

**Exercise 1 — Distinguishing configurations.** Given `connectTimeout = 2s` and `request.timeout = 8s`. If the client reuses an existing connection and the server responds after 20s, which timeout directly applies? **Answer:** the 8s request timeout; connect timeout is not applied when a request does not need to create a new connection.

**Exercise 2 — Inheritance relationship.** Given the check:

```java
Throwable cause = new HttpConnectTimeoutException("connect too slow");

System.out.println(cause instanceof HttpTimeoutException);
System.out.println(cause instanceof IOException);
```

This is an illustrative snippet requiring appropriate imports and does not simulate a real network failure. **Stdout:** `true` on both lines. Reason: `HttpConnectTimeoutException extends HttpTimeoutException extends IOException`.

**Exercise 3 — Future wrapper.** `sendAsync(...)` times out waiting for a response. Why might `future.join()` throw `CompletionException` instead of `HttpTimeoutException` directly? **Answer:** `join()` surfaces `CompletableFuture` failures via an unchecked wrapper; check the inner cause.

**Exercise 4 — Timeout types.** `future.get(300, TimeUnit.MILLISECONDS)` expires while waiting, and the request has no `HttpRequest.timeout`. What exception does `get` throw? **Answer:** `java.util.concurrent.TimeoutException`; `get` expiring does **not** automatically cancel the request.

**Exercise 5 — Changing limits.** In `AsyncTimeoutDemo`, change the `/slow` request timeout from 150ms to 3s. In a normal environment, the output is expected to become `slow=unexpected=200` since the server responds after 1s, though measured stdout can vary if the system is overloaded. Explain why this is not a connect-timeout.

**Exercise 6 — Catch ordering.** Swap the order of `catch(HttpConnectTimeoutException)` and `catch(HttpTimeoutException)` in the synchronous example. What compiler error occurs? **Answer:** the subclass catch branch is unreachable, because the superclass already catches all subtype exceptions.

**Exercise 7 — Business handling.** A POST request creating an invoice hits `HttpTimeoutException`. Should it be resent immediately? **No**, unless you know whether the server already created the invoice. Propose using an idempotency key and a status-lookup API.

**Exercise 8 — Self-testing.** Add tests for `/fast`, `/slow` with controlled delay, request-level timeouts, and unit tests for the `rootCause` helper. Do not rely on external network addresses to force `HttpConnectTimeoutException`; if an integration test for connect timeout is needed, use a deliberately simulated network environment.

### Pre-Production Checklist

1. Is `connectTimeout` configured for **new** connections and `request.timeout` for responses, both with positive `Duration`?
2. When classifying, is `HttpConnectTimeoutException` checked before `HttpTimeoutException`?
3. With `sendAsync`, are `CompletionException`/`ExecutionException` unwrapped and separated from Future `TimeoutException`?
4. Are retry limits, backoff+jitter, and **overall workflow deadline** enforced?
5. Do POST/PUT retries account for idempotency, body replayability, and server state?
6. Are concurrency limits, cancellation management, and streaming body closing in place?
7. Do metrics distinguish connect timeout, request timeout, wait timeout, and other I/O errors?
8. Is sensitive data protected when logging exceptions/URIs?
9. Do tests avoid relying on a public IP that "will definitely time out"?
10. Does the code use APIs matching the project's **minimum JDK** while remaining applicable in modern Java?

## Official Documentation

- [Oracle Java SE 11 — HttpClient.Builder.connectTimeout](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.Builder.html#connectTimeout(java.time.Duration)): configuring **new connection** timeout, connect-timeout exception, and connection reuse.
- [Oracle Java SE 11 — HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration)): request response wait limit, `HttpTimeoutException`, positive duration requirement.
- [Oracle Java SE 11 — HttpTimeoutException](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpTimeoutException.html): `HttpTimeoutException extends IOException`.
- [Oracle Java SE 11 — HttpConnectTimeoutException](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpConnectTimeoutException.html): `HttpConnectTimeoutException extends HttpTimeoutException`.
- [Oracle Java SE 25 — HttpClient](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.html): `sendAsync`, CompletionStage, HTTP resources, and cancellation.
- [Oracle Java SE 25 — HttpClient.Builder](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): connection APIs continued in modern JDKs.
- [Oracle Java SE 25 — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): request timeout in modern Java.
- [Oracle Java SE 11 — CompletableFuture](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/CompletableFuture.html): `join`, `handle`, `whenComplete`, `orTimeout`, and exceptional completion.
- [OpenJDK JEP 321 — HTTP Client (Standard)](https://openjdk.org/jeps/321): standard HTTP Client API since Java 11.

**Conclusion:** `HttpConnectTimeoutException` indicates the **new connection phase** did not finish within its limit, while `HttpTimeoutException` reflects exceeding the **request response wait limit**. In `sendAsync()`, both normally arrive **wrapped inside `CompletableFuture` failures**, so unwrap and check **subclass before superclass**. Only by combining properly layered timeouts with idempotency, bounded retries, cancellation, and streaming body management do you build a reliable asynchronous HTTP system.