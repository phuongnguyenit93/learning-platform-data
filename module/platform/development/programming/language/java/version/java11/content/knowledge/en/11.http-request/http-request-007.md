# Per-Request Timeouts with `HttpRequest` (Java 11+)

## 1. Why Does an HTTP Request Need Its Own Timeout?

In systems that call APIs, not every request can wait indefinitely. An endpoint querying information to display to a user usually needs a fast response; a task generating a report or transferring large data may be allowed to wait longer. A **per-request timeout** allows specifying an individual time limit for each `HttpRequest`, rather than applying a single duration to all HTTP calls.

Since **Java 11**, the `java.net.http` package provides:

~~~java
HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();
~~~

When the program sends the request via `HttpClient.send(...)` or `HttpClient.sendAsync(...)`, the configured timeout becomes part of the request execution contract. If it expires before a response is received per the contract, the synchronous call may throw `HttpTimeoutException` or the asynchronous future completes exceptionally with a timeout error.

**Distinguish three concepts:**

1. **Request timeout:** the time limit for *one specific request*, configured via `HttpRequest.Builder.timeout(Duration)`.
2. **Connection timeout:** the time limit for establishing a *new connection*, configured via `HttpClient.Builder.connectTimeout(Duration)`.
3. **End-to-end business deadline:** the total time allowed for a workflow involving multiple requests, retries, body processing, database writes, etc.; the program must design this separately if needed.

This lesson focuses on **`HttpRequest` timeouts** and explains connection timeouts only as needed to avoid confusing the two mechanisms. Both the API and these principles remain applicable in current Java.

## 2. The `HttpRequest.Builder.timeout(Duration)` API

Java 11+ signature:

~~~java
HttpRequest.Builder timeout(Duration duration)
~~~

Configuration example:

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.time.Duration;

HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://example.com/api/items"))
        .timeout(Duration.ofSeconds(3))
        .header("Accept", "application/json")
        .GET()
        .build();
~~~

This is an **illustrative snippet** and makes no network contact itself; the endpoint `example.com` only demonstrates how to construct the request. Actually sending it requires an `HttpClient` and a suitable service.

### Important Rules

- **Value must be positive:** `Duration.ZERO` and negative durations are invalid; `timeout(...)` throws `IllegalArgumentException`. Choose `Duration.ofMillis(150)` or `Duration.ofSeconds(5)` according to the design deadline.
- **Omitting `timeout(...)`:** equivalent to setting no request time limit at this API level (documented as an infinite duration). That **does not mean the request is guaranteed to run forever**; network errors, interrupts, resource closures, and external policies can still terminate it early.
- **Per-request setting:** two `HttpRequest`s using the same `HttpClient` can still have different timeouts.
- **`build()` creates an immutable request object:** mutating the builder afterward does not modify the already-created request; to use a different timeout, build a new request.
- **Does not send by itself:** `HttpRequest.Builder.timeout(...)` and `build()` do not open a connection. The timeout only takes effect when the request begins sending.
- **`request.timeout()` returns `Optional<Duration>`**, not `Duration` directly; if unconfigured, it is `Optional.empty()`.

Inspecting the configuration:

~~~java
Duration limit = Duration.ofMillis(750);
HttpRequest req = HttpRequest.newBuilder(
                URI.create("https://example.com/data"))
        .timeout(limit)
        .GET()
        .build();

System.out.println(req.timeout().orElseThrow().toMillis()); // 750
~~~

This is **illustrative code** requiring appropriate imports and performs no HTTP call. Do not confuse reading `request.timeout()` with querying how much time a request has left: the API only returns the *configured value*, not a running countdown timer.

### `Duration` Is a Time Unit, Not a Bare Millisecond Integer

~~~java
.timeout(Duration.ofSeconds(2))
.timeout(Duration.ofMillis(200))
.timeout(Duration.ofMinutes(1))
~~~

The lines above are **alternatives**, not a pattern of calling three times in a row. When called repeatedly, the builder keeps the last configuration. `Duration.ofMillis(200)` means 200 milliseconds; `Duration.ofSeconds(2)` means 2,000 milliseconds. Do not pass a string `"2s"`, a bare number `2000`, or a `TimeUnit` to a method expecting `Duration`.

**Do not pick an arbitrarily tiny number:** timers are affected by network latency, machine load, handshakes, and server processing time. Appropriate thresholds must be based on latency targets, endpoint characteristics, and real measurements.

## 3. How Does `HttpRequest.timeout` Differ from `HttpClient.connectTimeout`?

Configuring a client:

~~~java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();
~~~

Configuring an individual request:

~~~java
HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();
~~~

These two snippets are **illustrative code** (requiring imports and a concrete `uri`). The table below separates their responsibilities:

| Criterion | `HttpClient`'s `connectTimeout` | `HttpRequest`'s `timeout` |
| --- | --- | --- |
| Configuration level | Per client | Per request |
| Focuses on | **Establishing a new connection** to destination/proxy/TLS per contract and implementation | **Receiving the response for the request** within the allotted time |
| When reusing a connection | Typically **has no effect** since it is not a new connection | Still applies to the request sent over that connection |
| Upon expiration | `HttpConnectTimeoutException` | `HttpTimeoutException` (or subclass depending on failure stage) |
| When unconfigured | No dedicated limit on the connect step via this setting | No dedicated limit on the request via this setting |
| Is it a per-byte read timeout? | No | Do not assume so, especially for streaming bodies |

**Connecting is part of executing a request**, so both limits can interact. Do not mechanically add `2s connect + 5s request = 7s total time`; in current implementations, the request timeout may include the time needed to obtain a connection.

According to current Java documentation, the duration of `HttpRequest.timeout` is measured **from when the request starts executing**, at least until the `HttpResponse` object is constructed; time spent finding a connection to send and receiving response headers falls within this span. The current built-in JDK implementation applies the timeout until the body subscriber completes. However, when using streaming `BodyHandler`s, **do not treat this timeout as a guarantee that all subsequent stream reads are always bounded by that exact Duration**. Section 8 covers this limitation.

### Connection Timeout Exception Is a Kind of Request Timeout

`java.net.http.HttpConnectTimeoutException` **extends `HttpTimeoutException`**, so if you want to distinguish them in `catch`:

~~~java
try {
    // client.send(request, handler)
} catch (HttpConnectTimeoutException e) {
    // Timed out while establishing a new connection.
} catch (HttpTimeoutException e) {
    // HTTP request timed out at another stage.
}
~~~

This is a **conceptual pattern**; both exceptions must be imported, and the `try` block must contain an actual call that can throw them. Putting `catch(HttpTimeoutException)` first makes the subsequent `HttpConnectTimeoutException` branch unreachable.

## 4. Using Synchronous `send()` and Handling Timeouts

Common signature:

~~~java
HttpResponse<String> response =
        client.send(request,
                HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));
~~~

`send` blocks the calling thread while waiting for the response according to the chosen `BodyHandler`. With `BodyHandlers.ofString`, the body is accumulated into a string before returning per the handler contract.

An error-handling pattern:

~~~java
try {
    HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

    if (response.statusCode() >= 200 && response.statusCode() < 300) {
        // Handle response.body().
    } else {
        // Handle 4xx/5xx HTTP status per API contract.
    }
} catch (HttpConnectTimeoutException e) {
    // Connection establishment exceeded deadline.
} catch (HttpTimeoutException e) {
    // Request exceeded timeout.
} catch (IOException e) {
    // Other network/I/O error.
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    // Return/propagate error/cancel per business policy.
}
~~~

This is an **illustrative snippet**; `client`, `request`, and imports must be declared in real code. The `InterruptedException` branch restores the interrupt flag via `Thread.currentThread().interrupt()` when this layer does not rethrow the exception; never unconditionally swallow interrupts.

**HTTP 408 (Request Timeout) and 504 (Gateway Timeout) are not `HttpTimeoutException`.** If a server/proxy actually returns HTTP status 408/504, the program may receive an `HttpResponse` with `statusCode() == 408` or `504`. `HttpTimeoutException` is the situation where the **client** exceeds its configured deadline waiting for a response; there may be no response to read a status from.

Nor should you assume that after `HttpTimeoutException`, the request "never reached the server": the server **may have received and processed** the request, yet the client failed to receive the result in time.

## 5. Using `sendAsync()` and `CompletableFuture`

`sendAsync(...)` returns:

~~~java
CompletableFuture<HttpResponse<String>> pending =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));
~~~

The timeout on `request` is **not ignored** when calling `sendAsync`. If it expires, the future may complete **exceptionally** with `HttpTimeoutException` as its cause. The call creating the future does not block until a response arrives; however, **`join()`, `get()`, or downstream blocking code may block**.

Observing the result:

~~~java
try {
    HttpResponse<String> response = pending.join();
    System.out.println(response.statusCode());
} catch (CompletionException e) {
    Throwable cause = e.getCause();
    if (cause instanceof HttpTimeoutException) {
        System.out.println("Request timed out");
    } else {
        throw e;
    }
}
~~~

This is **illustrative code**; `pending` was created from `sendAsync` and requires importing `CompletionException`/`HttpTimeoutException`. `join()` throws `CompletionException` wrapping the error when the future fails (cancellation may throw `CancellationException`). If using `get()`, errors are wrapped in `ExecutionException`, and `InterruptedException` may also occur.

When chaining:

~~~java
CompletableFuture<String> result = client
        .sendAsync(request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8))
        .thenApply(response -> {
            int status = response.statusCode();
            if (status < 200 || status >= 300) {
                throw new IllegalStateException("HTTP " + status);
            }
            return response.body();
        });
~~~

**Note:** Exceptions in `thenApply` are application-layer errors, distinct from transport and timeout errors. Do not turn every `CompletionException` into an `HttpTimeoutException`. In production code, observe failed futures using `whenComplete`, `handle`, or an equivalent flow and classify causes accurately.

### Can `CompletableFuture.orTimeout` Replace Request Timeout?

Not quite. `orTimeout(Duration)` is not a Java signature; `CompletableFuture.orTimeout(long, TimeUnit)` is used to **limit how long the future takes to complete**:

~~~java
pending.orTimeout(3, TimeUnit.SECONDS);
~~~

This is an illustrative pattern requiring `TimeUnit`. It can complete the future with `TimeoutException` if unfinished, but it is **not equivalent** to configuring the request execution deadline on `HttpRequest.Builder.timeout`. Do not assume a timeout on `get(timeout, unit)` or on the future cleanly cancels all HTTP work and rolls back effects on the server.

Distinguish:

- `request.timeout(Duration)` — the **HTTP request** deadline managed by the Java HTTP Client.
- `pending.orTimeout(...)` — the deadline for the **future to complete** per `CompletableFuture`.
- `pending.get(timeout, unit)` — how long the **calling thread waits** for the result, without guaranteeing the HTTP request is canceled.
- "Business timeout" — may also have to encompass retries, parsing, streaming, and post-HTTP steps.

## 6. Complete Java 11+ Example: Distinct Timeouts per Request

The program below runs an **internal** HTTP server on loopback, automatically picking an available port. It creates two endpoints:

- `/fast` replies immediately with body `OK`.
- `/slow` delays for about one second before sending a response.

The same `HttpClient` is used for a fast request with a 5-second timeout and a slow request with a 150-millisecond timeout. Synchronous and asynchronous results are tested separately. **No Internet, API key, or public server is needed.**

Create file **RequestTimeoutDemo.java**:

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
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class RequestTimeoutDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService workers = Executors.newFixedThreadPool(3);
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.setExecutor(workers);
        server.createContext("/fast", exchange -> respond(exchange, "OK"));
        server.createContext("/slow", exchange -> {
            try {
                Thread.sleep(1_000);
                respond(exchange, "SLOW");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                exchange.close();
            } catch (IOException e) {
                exchange.close(); // Client may have timed out and disconnected.
            }
        });
        server.start();

        try {
            URI base = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/");
            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(2))
                    .version(HttpClient.Version.HTTP_1_1)
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();

            HttpRequest fast = HttpRequest.newBuilder(base.resolve("fast"))
                    .timeout(Duration.ofSeconds(5))
                    .GET()
                    .build();
            System.out.println("fastTimeoutMs="
                    + fast.timeout().orElseThrow().toMillis());
            HttpResponse<String> response = client.send(
                    fast, HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));
            System.out.println("fastStatus=" + response.statusCode());
            System.out.println("fastBody=" + response.body());

            HttpRequest slow = HttpRequest.newBuilder(base.resolve("slow"))
                    .timeout(Duration.ofMillis(150))
                    .GET()
                    .build();
            System.out.println("slowTimeoutMs="
                    + slow.timeout().orElseThrow().toMillis());
            try {
                client.send(slow,
                        HttpResponse.BodyHandlers.ofString(
                                StandardCharsets.UTF_8));
                System.out.println("syncTimeout=false");
            } catch (HttpTimeoutException expected) {
                System.out.println("syncTimeout=true");
            }

            CompletableFuture<HttpResponse<String>> pending =
                    client.sendAsync(
                            slow, HttpResponse.BodyHandlers.ofString(
                                    StandardCharsets.UTF_8));
            try {
                pending.join();
                System.out.println("asyncTimeout=false");
            } catch (CompletionException e) {
                System.out.println("asyncTimeout="
                        + (e.getCause() instanceof HttpTimeoutException));
            }

            System.out.println("connectTimeoutMs="
                    + client.connectTimeout().orElseThrow().toMillis());
            HttpRequest withoutTimeout = HttpRequest.newBuilder(
                    base.resolve("fast")).GET().build();
            System.out.println("unsetTimeout="
                    + withoutTimeout.timeout().isEmpty());

            try {
                HttpRequest.newBuilder(base.resolve("fast"))
                        .timeout(Duration.ZERO);
                System.out.println("zeroRejected=false");
            } catch (IllegalArgumentException expected) {
                System.out.println("zeroRejected=true");
            }
        } finally {
            server.stop(0);
            workers.shutdownNow();
        }
    }

    private static void respond(HttpExchange exchange, String text)
            throws IOException {
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        try {
            exchange.getResponseHeaders().set(
                    "Content-Type", "text/plain; charset=UTF-8");
            exchange.sendResponseHeaders(200, bytes.length);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write(bytes);
            }
        } finally {
            exchange.close();
        }
    }
}
~~~

**Compile and run** using a JDK that includes the `jdk.httpserver` module (a full JDK normally has it; custom runtimes may not):

~~~bash
javac --release 11 --add-modules jdk.httpserver RequestTimeoutDemo.java
java --add-modules jdk.httpserver RequestTimeoutDemo
~~~

**Verified stdout** on a modern JDK with Java 11 compatibility compilation:

~~~text
fastTimeoutMs=5000
fastStatus=200
fastBody=OK
slowTimeoutMs=150
syncTimeout=true
asyncTimeout=true
connectTimeoutMs=2000
unsetTimeout=true
zeroRejected=true
~~~

### Why Is This Output Correct?

1. `fastTimeoutMs=5000`: `HttpRequest fast` has a 5-second deadline; `request.timeout()` reads back the configured value as `Optional<Duration>`.
2. `fastStatus=200` and `fastBody=OK`: the server replies immediately and the request completes within the allowed time.
3. `slowTimeoutMs=150`: the second request uses the same client, but its timeout is only 150 milliseconds. It **does not inherit** the 5 seconds from the first request.
4. `syncTimeout=true`: the server intentionally sleeps for roughly 1,000 milliseconds before replying, so `client.send(slow, ...)` exceeds 150 milliseconds and throws `HttpTimeoutException`.
5. `asyncTimeout=true`: `sendAsync` enforces the same timeout, though the error surfaces through the future and `CompletionException` at `join()`.
6. `connectTimeoutMs=2000`: the 2-second timeout belongs to the client configuration and only concerns establishing new connections. It does not change the slow request's 150-millisecond value.
7. `unsetTimeout=true`: an `HttpRequest` without a `timeout` call has `request.timeout().isEmpty() == true`.
8. `zeroRejected=true`: Java rejects `Duration.ZERO` when passed to `HttpRequest.Builder.timeout`.
9. `server.stop(0)` and `workers.shutdownNow()` terminate the test server; the thread pool is explicitly managed.

The server uses plain HTTP on **loopback** and an ephemeral port, sending no data over the Internet. In environments restricting socket creation or lacking the `jdk.httpserver` module, the example cannot run without adjusting the environment.

**Stability note:** Timeouts measure wall-clock time; a heavily overloaded machine or interfered network environment can cause even the fast request to fail. The example uses 5 seconds for the fast response and a 1-second delay against a 150ms timeout to create a clear margin. In automated production tests, beyond the expected behavior, control the environment and recognize that scheduler deadlines are not accurate to the exact millisecond.

## 7. What Stages Does the Timeout Cover Exactly?

Typical HTTP exchange flow:

~~~text
Call client.send/sendAsync
         |
         v
Obtain existing connection or create a new one
         |
         v
Send request headers / body
         |
         v
Receive HTTP response headers
         |
         v
Create HttpResponse, process response body via BodyHandler
         |
         v
Complete send/future operation (depending on BodyHandler)
~~~

Current Java documentation specifies the minimum requirement for a per-request timeout: **from when the request starts executing until at least when `HttpResponse` is constructed**, including obtaining a connection and receiving response headers. The current built-in JDK implementation measures until the **response body subscriber completes**, if present. That is an implementation description and **should not be generalized into a contract that "every JDK and every BodyHandler type automatically bounds all subsequent activity."**

### Bodies Fully Buffered in Memory

With:

~~~java
HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
~~~

`BodyHandlers.ofString` processes the body into a `String`. In typical usage, `send` finishes once the data has been received/processed for that body type, so the timeout helps bound waiting for the response within the HTTP client.

The downside of reading everything into a `String` or `byte[]` is **response size**: an endpoint returning a huge payload can consume large amounts of memory. A deadline does not replace a size limit.

### Streaming Bodies

With:

~~~java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    // Read data incrementally as needed.
}
~~~

This is **illustrative code**, requiring importing `InputStream` and handling `IOException`/`InterruptedException`. With `ofInputStream`, `HttpResponse` may become available early right after headers are received while the body is still being read via `InputStream`. **Do not treat the per-request timeout as a "read idle timeout" or a deadline covering all arbitrary subsequent `body.read()` calls.**

If you need to bound the duration of **reading the entire stream**, implement an independent policy for throughput/latency, a mechanism to cancel/close the stream, byte caps, and application-level deadline control. Any received stream body must be **read to EOF or closed properly** to release resources/connections per the contract.

### Are HTTP Response Statuses Related to Timeouts?

Status `200` does not prove the body has finished being read if you use a streaming handler. Nor do status `408` or `504` **prove the client itself timed out**; they are merely HTTP response statuses sent by a server/proxy.

Do not use status codes as a substitute for handling `HttpTimeoutException`. Always separate **protocol errors** (a response arrived with a status) from **transport/deadline errors** (there may be no response).

## 8. Choosing Timeouts Based on Business Requirements

There is no single number right for every request. A practical policy typically considers:

| Operation Type | Criteria for Choosing Timeout | Notes |
| --- | --- | --- |
| UI-facing lookup API | User latency SLO; tail latency | Consider short timeouts and clear fallbacks |
| Reading config at startup | Criticality of config and fallback when service is down | Never wait indefinitely and hang startup |
| State-changing POST | Idempotency, processing cost, server completion likelihood | Timeout **does not prove the operation failed** |
| Auxiliary call inside a batch | Overall batch deadline and priority | Time budgets of steps must add up at the business layer |
| Large-body download | Time to receive full payload, byte limit, and throughput | Requires streaming/file handler and hang-cancellation policy |
| Calls via proxy/redirects | Connection hops, DNS/TLS, and redirect policy | Monitor results against actual endpoints |

**Selection rules:**

1. Determine the **end-to-end deadline** of the operation—for example, a user action must yield a result within a few seconds.
2. Allocate a time budget per HTTP call, covering connection setup, receiving the response, and subsequent content processing.
3. Set `request.timeout(...)` with a positive `Duration` small enough to fail fast when needed, yet large enough for normal and tail latency.
4. Set `client.connectTimeout(...)` separately for new connections; do not assume the two timeouts add together.
5. Bound the **retry count**, apply backoff/jitter where suitable, and ensure total elapsed time stays within the business deadline.
6. Record latency, timeout type, and endpoint safely in logs/metrics without printing credentials or sensitive data.

"Per-request" means tailored to *the purpose of the request*, not sprinkling arbitrary magic numbers throughout the code without justification.

## 9. Retrying After a Timeout: Mind Side Effects and Idempotency

A timeout only says **the client did not finish receiving the response within the deadline**. It cannot tell you for sure how far the server progressed. This is a substantial risk when sending a POST to create a transaction or mutate state.

Example:

~~~text
Client sends POST /orders
          |
          v
Server creates the order successfully
          |
          v
Response is delayed; request times out on the client
          |
          v
Client automatically resends POST /orders
          |
          v
Risk of creating a duplicate order
~~~

With GET (usually designed to be side-effect-free), retries may be easier to control, though system load and error policies still apply. For POST/PUT/PATCH, examine the endpoint contract and actual idempotency.

If the API supports an **idempotency key**, the caller can attach a stable key for the same operation so the server recognizes duplicate requests without applying side effects twice (this guarantee belongs to the server contract). You cannot "solve" duplication merely by raising the timeout, nor can you assume `HttpTimeoutException` permits unconditional retries.

**Do not choose an infinite timeout to avoid retries:** the system can hold threads/resources or stall excessively. Instead, use explicit deadlines, transaction states, bounded retries, and status-verification checks when needed.

## 10. Common Errors and Fixes

| Error / Misconception | Why It Is Wrong | Correct Approach |
| --- | --- | --- |
| Calling `.timeout(0)` or `Duration.ZERO` | API requires a positive `Duration` | Use `Duration.ofMillis(n)` with `n > 0` |
| Skipping request timeout thinking connect timeout is enough | `connectTimeout` does not limit waiting for a response on an existing connection | Also set `request.timeout` to bound the request |
| Interpreting timeout as "server processing time" | Also covers connecting, sending request, transmitting headers/body, and subscriber completion | Interpret per the HTTP client contract |
| Adding `connectTimeout` + `request.timeout` as total deadline | The two mechanisms can overlap | Design an explicit overall deadline separately |
| Catching `IOException` before `HttpTimeoutException` | `HttpTimeoutException` extends `IOException`, making the later branch unreachable | Catch more specific exception types first |
| Catching `HttpTimeoutException` before `HttpConnectTimeoutException` | Connect timeout exception extends timeout exception | Catch connect timeout first when distinguishing them |
| Treating HTTP 408/504 as Java exceptions | These are HTTP response statuses | Handle `response.statusCode()` and client exceptions separately |
| Ignoring errors on `sendAsync` | Timeouts complete the future exceptionally | Observe `CompletionException`/`ExecutionException` or error pipeline |
| Calling `pending.orTimeout(...)` assuming HTTP cancels cleanly | Future deadline is not equivalent to HTTP request deadline | Use `HttpRequest.timeout` and an explicit cancellation policy |
| Forgetting to drain/close stream body after `ofInputStream` | Can leak connections/resources | Read to completion or close the stream |
| Assuming a timeout proves POST did not execute | Server may have processed it before client expired | Check status or use an idempotency key |
| Creating a new client for every request | Loses connection reuse and shared configuration | Reuse `HttpClient` where appropriate |
| Leaving critical requests without a timeout | Risks hanging indefinitely | Define a policy for each request type |
| Setting a very low timeout without measurement | Healthy requests can fail due to scheduler/network jitter | Base on SLOs and real latency tests |
| Logging full URIs with tokens or secret headers | Leaks sensitive information | Log only status code, error type, sanitized endpoint, and duration |
| Confusing `request.timeout().isEmpty()` with an expired request | `Optional.empty()` only means unconfigured | Read `Optional<Duration>` properly |

### Where to Start When Debugging a Request Timeout?

1. Print/observe `request.method()`, `request.uri()` (with sensitive query params redacted), `request.timeout()`, and `client.connectTimeout()`.
2. Distinguish `HttpConnectTimeoutException`, `HttpTimeoutException`, and other `IOException`s from HTTP 408/504 responses.
3. Measure **actual wall-clock elapsed time** from call start, alongside server/proxy logs if accessible.
4. Check connection reuse, proxies/redirects, TLS, server load, and response payload size.
5. Check whether the handler is `ofString`/`ofByteArray` or streaming `ofInputStream`; at which step is the body being processed?
6. If retries exist, check overall deadline, attempt count, and duplicate side-effect risks.
7. Write a test with a deliberately delayed server like `RequestTimeoutDemo` to reproduce the timeout without relying on the Internet.

## 11. Pre-Production Checklist

- [ ] `HttpRequest` is built via `HttpRequest.newBuilder(uri).timeout(Duration d).build()`, with `d` positive and justified by business needs.
- [ ] `HttpClient.connectTimeout` is configured separately (if needed) and not confused with per-request timeout.
- [ ] Code using `send()` catches `HttpTimeoutException`/`HttpConnectTimeoutException`/`IOException`/`InterruptedException` in the proper order and roles.
- [ ] Code using `sendAsync()` handles failed futures, `CompletionException`, and other errors.
- [ ] HTTP 408/504 are handled via `statusCode()`, never conflated with client-thrown exceptions.
- [ ] With `BodyHandlers.ofInputStream()` or streaming handlers, independent limits and body close/cancel mechanisms exist.
- [ ] Deadlines encompass steps **outside HTTP** such as parsing, data mapping, retries, or related transactions.
- [ ] Retries do not cause duplicate side effects on write operations; an idempotency strategy is in place if needed.
- [ ] Logging/metrics track error types and timeouts without leaking sensitive data.
- [ ] Tests cover fast requests, slow requests, sync timeouts, async timeouts, duration = 0, and unset timeouts.

**Key takeaway:** `HttpRequest.Builder.timeout(Duration)` limits waiting for a response on **one request**, `HttpClient.Builder.connectTimeout(Duration)` limits **establishing a new connection**, while overall business deadlines and streaming body reads must be designed appropriately. Client-side expiration **does not mean the server did not process the request**.

## Official Documentation Still Applicable

- [Oracle Java SE 11 — `HttpRequest.Builder`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): `timeout(Duration)` and `IllegalArgumentException` on non-positive durations.
- [Oracle Java SE 11 — `HttpRequest`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.html): `timeout()` returning `Optional<Duration>`, immutable request.
- [Oracle Java SE 11 — `HttpTimeoutException`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpTimeoutException.html): request timeout exception.
- [Oracle Java SE 11 — `HttpConnectTimeoutException`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpConnectTimeoutException.html): connection establishment timeout, a subtype of `HttpTimeoutException`.
- [Oracle Java SE 26 — `HttpRequest.Builder`](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): scope of request timeout and implementation notes on response/body subscribers.
- [Oracle Java SE 26 — `HttpClient.Builder`](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): `connectTimeout(Duration)` applies only to new connections.
- [Oracle Java SE 26 — `HttpClient`](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html): `send`/`sendAsync`, body handlers, and streaming resource management.
- [Oracle Java SE 26 — `HttpResponse.BodySubscribers`](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html): response streams may become available early after headers; must read to EOF or close.

The examples rely on standard APIs since Java 11 that remain current, without using old incubator APIs. Implementation details and body streaming are clearly distinguished from the `HttpRequest.timeout` contract, avoiding the false claim that one deadline covers all application operations.