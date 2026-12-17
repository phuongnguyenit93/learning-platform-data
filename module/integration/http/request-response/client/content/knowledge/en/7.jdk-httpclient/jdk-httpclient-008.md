# Configuring Connect Timeout, Request Timeout, and Scope Boundaries

In a service integration system, an HTTP request can become slow for many reasons: slow DNS resolution, inability to open a TCP connection, a stale existing connection, slow server processing, delayed response delivery, or streaming data over an extended time. Simply declaring a "3-second timeout" without understanding **where that number starts applying and where it stops** can still cause the application to hold resources too long or retry unsafely.

This lesson belongs to the **JDK HttpClient** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module. We practice the standard `java.net.http` API on **Java 21**, specifically `HttpClient.Builder.connectTimeout(Duration)` and `HttpRequest.Builder.timeout(Duration)`, and determine their boundaries in an application needing accurate URIs, proper headers/auth, response handling, retries, connection management, observability, and network fault testing. The concepts also help when working with Spring `RestClient` or `WebClient`, though exact configuration names and scopes in those two libraries depend on the underlying transport.

## 1. Three Questions a Timeout Configuration Must Answer

Suppose `OrderService` calls `GET https://inventory.example.com/v1/stock?sku=ABC-123`. The system aims to return the order result within **1,500 ms**, during which data validation, persisting the order, and replying to the user also consume time. Separate three questions:

1. **How long to establish a new connection?** If the upstream refuses/stalls connections or the network path is blocked, when should the client stop waiting?
2. **How long for one request to receive a response per HTTP client mechanics?** An open connection does not guarantee the server will respond.
3. **How much time can the entire business operation spend?** There may be multiple requests, multiple attempts, backoff delays, JSON decoding, and database writes. That total is not automatically protected by a single request's timeout.

Three concepts do not replace each other:

| Concept | JDK HttpClient Configuration | Scope to Understand | Cannot Replace |
|---|---|---|---|
| **Connect timeout** | `HttpClient.newBuilder().connectTimeout(duration)` | Limits **establishing a new connection**, when a new connection is needed | Server processing time, response wait, stream reading, whole-business deadline |
| **Request timeout** | `HttpRequest.newBuilder(uri).timeout(duration)` | Limits waiting for a response for **this HTTP request** per JDK contract | Multi-request/retry deadline; work done after response handover |
| **Business deadline** | Managed by the application using a clock/deadline, cancellation, and remaining budget | Budget for the **entire business operation** | Not automatically inferred by the JDK from the timeouts above |

In Java 21, both `connectTimeout` and `timeout` accept `java.time.Duration`. They are **wait-bounding configurations**, not guarantees that "the server stopped processing" once the client-side clock expires.

## 2. The Actual Path of an HTTP Call

An HTTPS call can traverse these steps:

```mermaid
flowchart LR
    A["Build URI + headers"] --> B["DNS / proxy selection"]
    B --> C{"Reusable connection available?"}
    C -->|No| D["Open new connection"]
    C -->|Yes| E["Send HTTP request"]
    D --> F["Establish TLS / transport"]
    F --> E
    E --> G["Server receives and processes"]
    G --> H["Receive status + headers"]
    H --> I["Receive / process response body"]
    I --> J["Decode and validate"]
```

`connectTimeout` relates to the **open new connection** branch. If an HTTP/1.1 keep-alive or HTTP/2 connection is already ready for use, the request can travel straight over that connection. Meanwhile, the timeout attached to `HttpRequest` applies to the **dispatched request**, regardless of whether a new connection was created.

Libraries, operating systems, and proxies can handle several steps differently. For example, DNS, TLS, proxy tunneling, or internal resource waits do not have a single uniform "separate timeout" guaranteed by these two builder APIs. Never claim a connect timeout strictly caps **every stage prior to receiving a response**.

### When Connection Reuse Causes Connect Timeout Not to Trigger

1. The first call successfully establishes a connection to `inventory.example.com`.
2. The client keeps and reuses an eligible connection for the next call.
3. The second call sends its request over the existing connection; the server takes many seconds to respond.
4. **Connect timeout does not protect against the second call's delay** because no new connection establishment occurs to trigger that limit.
5. A per-request timeout is the right wait boundary for that call's response.

This is why an application setting only `connectTimeout(Duration.ofSeconds(1))` without per-request timeouts can still hang for a long time when downstream accepts connections but stops replying.

## 3. Minimal Configuration on Java 21

The Java 21 example below shows the exact two configuration points:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient httpClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(750))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://inventory.example.com/v1/stock?sku=ABC-123"))
        .timeout(Duration.ofSeconds(2))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response = httpClient.send(
        request,
        HttpResponse.BodyHandlers.ofString());
```

**What happens in the example?**

- `750 ms` is the threshold for establishing a **new connection**, configured on `HttpClient`. A request reusing a connection may bypass it.
- `2 seconds` is the response-wait limit configured **on the request**.
- For a bodyless `GET`, include `Accept: application/json` if requesting JSON; do not set `Content-Type` for a nonexistent body.
- `followRedirects(NEVER)` prevents unintended target changes in the example. If redirects are needed, validate host, scheme, and auth headers; redirect policies can also affect request timing.
- `send(...)` is synchronous. It **does not automatically throw an exception merely because HTTP status is `404`, `429`, or `503`**: once a response arrives, code must check `statusCode()`.
- The client should be **reused** across requests. Creating a new `HttpClient` per call forfeits connection reuse, pools, and transport resources.

`HttpClient` and `HttpRequest` are built objects configured for their respective scopes. You can use the same `HttpClient` for multiple `HttpRequest`s with different timeouts:

```java
HttpRequest fast = HttpRequest.newBuilder(
                URI.create("https://inventory.example.com/health"))
        .timeout(Duration.ofMillis(300))
        .GET()
        .build();

HttpRequest slower = HttpRequest.newBuilder(
                URI.create("https://inventory.example.com/v1/reports/daily"))
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();
```

Although both requests share a client with the same connect timeout, they have **different request timeouts**. You do not need two clients just because one endpoint gets 300 ms while another gets 5 seconds. If they require different connection, proxy, TLS, or authentication policies, consider separate clients per design scope.

### Inspecting Actual Configuration

The API provides accessors returning `Optional<Duration>`:

```java
System.out.println(httpClient.connectTimeout());
// Optional[PT0.75S]

System.out.println(request.timeout());
// Optional[PT2S]
```

If `connectTimeout` is omitted, `httpClient.connectTimeout()` is `Optional.empty()`; if `request.timeout(...)` is omitted, `request.timeout()` is also empty. For request timeout, the JDK describes omitting a limit as an infinite duration per API policy: **never rely on an infinite default for critical integration calls**.

### Validity Rules for Duration

Both APIs require a **positive** duration. `Duration.ZERO` or a negative duration throws `IllegalArgumentException`; passing `null` is invalid. Configure meaningful values instead of attempting to represent "unlimited" with zero:

```java
Duration timeout = Duration.ofMillis(800);

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(timeout)
        .GET()
        .build();
```

`Duration` can express milliseconds to seconds; actual timer and OS precision may vary from the configured value. Do not use tiny timeouts expecting strict millisecond-exact enforcement.

## 4. Distinguishing Timeout Exceptions

The JDK defines two important exceptions:

- `java.net.http.HttpTimeoutException`: the request exceeded its corresponding timeout.
- `java.net.http.HttpConnectTimeoutException`: a specific timeout **while establishing a connection**, which is a **subclass** of `HttpTimeoutException`.

Because of this inheritance relationship, **catch `HttpConnectTimeoutException` before `HttpTimeoutException`** to separate the two:

```java
import java.io.IOException;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpTimeoutException;

try {
    HttpResponse<String> response =
            httpClient.send(request, HttpResponse.BodyHandlers.ofString());

    if (response.statusCode() == 200) {
        // Read + validate body per contract.
    } else {
        // This is an HTTP response with a status; not a timeout.
    }
} catch (HttpConnectTimeoutException ex) {
    // Failed to open a new connection within the deadline.
    throw new IllegalStateException("CONNECT_TIMEOUT", ex);
} catch (HttpTimeoutException ex) {
    // HTTP request did not receive a response within the wait time.
    throw new IllegalStateException("REQUEST_TIMEOUT", ex);
} catch (IOException ex) {
    // DNS, TLS, connection reset, and other I/O failures.
    throw new IllegalStateException("HTTP_TRANSPORT_ERROR", ex);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("INTERRUPTED", ex);
}
```

**Do not lump distinct failures into "timeout":**

| Result/Exception | Has HTTP Status? | Initial Classification |
|---|---|---|
| `504 Gateway Timeout` response | **Yes**, status `504` | HTTP error from gateway |
| `408 Request Timeout` response | **Yes**, status `408` | HTTP error from server |
| `HttpConnectTimeoutException` | Usually no successful response handed to caller | Connect timeout opening connection |
| `HttpTimeoutException` | No response received within timeout requirement | Request timeout |
| `UnknownHostException` or DNS error wrapped in `IOException` | No response status | Connection/DNS error |
| TLS certificate/handshake exception | No complete application HTTP response received | TLS/transport; fix trust configuration |
| `IOException` from truncated response | Headers may have been seen internally by transport | I/O error exchanging/reading body |
| Status `200` with invalid JSON schema | **Yes**, status `200` | Decode/contract error, not a timeout |

Preserve both **HTTP status when present** and **exception cause when absent**. Never assign HTTP `504` to an `HttpTimeoutException` because that is a status code the client **did not actually receive from downstream**.

### Timeout Does Not Mean "Server Did Not Process It"

Consider a payment call:

```mermaid
sequenceDiagram
    participant O as OrderService
    participant P as Payment API
    O->>P: POST /payments (Idempotency-Key: order-901)
    P->>P: Persist transaction
    P--xO: Response delayed or connection lost
    Note over O: HttpTimeoutException
    Note over P: Transaction may have completed
    O->>P: Query /payments/by-key/order-901
    P-->>O: Status per contract
```

When a client-side timeout occurs, **you only know the client stopped waiting**. There is no basis to assert the server rolled back, never received the request, or created no side effects. For a payment `POST`, retain a `PENDING/UNKNOWN` state, reconcile using a transaction key, or rely on an upstream-guaranteed idempotency mechanism before retrying.

## 5. Scope Limits: What Connect Timeout Does Not Protect

`HttpClient.Builder.connectTimeout(...)` is specified for the case where **a new connection needs to be established**. If a connection cannot be established within that window, the call can fail with `HttpConnectTimeoutException`.

Do not overgeneralize it into an end-to-end timer covering every step:

| Phase / Scenario | Can You Rely on Connect Timeout? | Explanation |
|---|---|---|
| Opening a new connection and opening stalls | **Yes, per API contract** | Primary purpose of connect timeout |
| Existing compatible connection, HTTP/1.1 keep-alive or HTTP/2 | **No** | No new connection needed; server can still respond slowly |
| Server received headers and is processing | **No** | Requires request timeout and business deadline |
| Sending a large request body | **Insufficient** | Upload duration may stretch due to data transmission/thread blocking |
| Response body downloading many MB or continuous stream | **No** | Requires size, duration, and stream-reading lifecycle policies |
| DNS or proxy incurring separate wait times | **Not guaranteed to cover all phases** | Requires runtime verification, environment checks, and total deadline |
| TLS handshake/cert validation | **Do not assume full coverage** | TLS has validation errors and transport-specific timers |
| Waiting on application resources or pools | **No** | Not always a new TCP connection operation |

For example, configuring `connectTimeout = 500 ms` **does not guarantee** a call fails within 500 ms if DNS cannot resolve or the server delays responding on an open connection. When end-to-end targets matter, pair request timeouts, overall deadlines, and dedicated tests for critical phases.

### HTTP/2 Makes "Opening a New Connection" Even Less Frequent

In HTTP/2, multiple HTTP streams can share a single connection when transport capabilities and policies permit. An active connection does not mean every stream completes quickly. If a stream waits too long for server processing, increasing connect timeout does nothing. This situation requires wait bounds per request/stream and proper resource and concurrent-request limits.

The JDK can negotiate HTTP/1.1 or HTTP/2 depending on server support and transport conditions. Preferring HTTP/2 does not guarantee every connection uses HTTP/2.

## 6. Scope Limits: Request Timeout Is Not a System-Wide Deadline

`HttpRequest.Builder.timeout(Duration)` sets a timeout **for the HTTP request**, defined per contract as the time to receive the response. Yet a business flow may involve much work **outside** that single request:

```text
OrderService - total deadline 1,500 ms
    ├── Validate & DB read                  200 ms
    ├── Inventory request                   400 ms
    ├── Backoff before retry                100 ms
    ├── Second Inventory request            400 ms
    ├── Pricing request                     250 ms
    └── DB write/return                     150 ms
                                          --------
                                          1,500 ms
```

If every HTTP call sets `timeout = 2 seconds`, one slow call alone breaks the entire flow's deadline. With three retries, total duration adds up: *retries do not automatically share a request timeout*. Protecting the overall flow requires calculating **remaining time** before starting each call.

### 6.1. Response Body Streams Have Their Own Lifecycle

Note the difference between **buffered** responses and **streamed** bodies:

- `BodyHandlers.ofString()` and `BodyHandlers.ofByteArray()` collect the body to hand back to the caller as a string/byte array; watch response sizes and memory costs.
- `BodyHandlers.ofInputStream()` hands the caller an `InputStream` to read the body later. Application stream reading can continue **after `HttpResponse<InputStream>` has already been returned**.
- A timeout set on the request **should not be treated as a deadline guarantee for all stream reading and processing after the method returns the response**. The application must cap bytes, read duration, close streams, and handle cancellation as required.

Stream example:

```java
HttpRequest download = HttpRequest.newBuilder(
                URI.create("https://reports.example.com/v1/export"))
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();

HttpResponse<java.io.InputStream> response = httpClient.send(
        download, HttpResponse.BodyHandlers.ofInputStream());

try (java.io.InputStream in = response.body()) {
    // Read through a processor with its own byte limit and deadline.
    // Do not treat the 3-second timeout above as an absolute bound
    // for the application's entire stream processing duration.
}
```

When downloading a huge file, do not simply raise `request.timeout` to several minutes while ignoring size limits, `Content-Length` checks (when present), read speed, out-of-memory risks, and task cancellation rights. For streams that might never end, enforce controlled cutoff/limits at the consumption layer.

### 6.2. No "Global Request Timeout" on HttpClient.Builder

`HttpClient.Builder` has `connectTimeout(...)`, yet offers no standard `requestTimeout(...)` method applying a uniform cap to every `HttpRequest`. In the Java 21 API, response-wait timeout is declared on **`HttpRequest.Builder.timeout(...)`**.

If every endpoint must have an organizational default timeout, build a **request-builder factory/helper** and route callers through it. You can centralize `HttpRequest.newBuilder(...)` and read values from configuration; audit manual request construction paths that could omit timeouts.

## 7. Complete Example: GET with Timeouts and Response Classification

The snippet below uses JDK HttpClient, URI parameter encoding per API form/query rules, an `Accept` header, per-request timeout, and separation of timeouts from HTTP statuses. The example returns raw JSON strings to focus on timeouts; production requires a JSON parser and schema validation.

```java
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class InventoryGateway {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(600))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public String getStockJson(String rawSku) {
        String sku = URLEncoder.encode(
                rawSku, StandardCharsets.UTF_8);
        URI uri = URI.create(
                "https://inventory.example.com/v1/stock?sku=" + sku);

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(2))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response;
        try {
            response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));
        } catch (HttpConnectTimeoutException ex) {
            throw new DownstreamTimeout("CONNECT", ex);
        } catch (HttpTimeoutException ex) {
            throw new DownstreamTimeout("REQUEST", ex);
        } catch (IOException ex) {
            throw new DownstreamUnavailable(ex);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new DownstreamUnavailable(ex);
        }

        return switch (response.statusCode()) {
            case 200 -> response.body();
            case 404 -> throw new IllegalArgumentException(
                    "SKU not found");
            case 429 -> throw new DownstreamBusy(
                    "Inventory API rate limited");
            default -> throw new DownstreamUnavailable(
                    new IllegalStateException(
                            "HTTP " + response.statusCode()));
        };
    }

    public static final class DownstreamTimeout
            extends RuntimeException {
        public DownstreamTimeout(String phase, Throwable cause) {
            super("Inventory " + phase + "_TIMEOUT", cause);
        }
    }

    public static final class DownstreamBusy
            extends RuntimeException {
        public DownstreamBusy(String message) {
            super(message);
        }
    }

    public static final class DownstreamUnavailable
            extends RuntimeException {
        public DownstreamUnavailable(Throwable cause) {
            super("Inventory unavailable", cause);
        }
    }
}
```

Key notes:

- `HttpConnectTimeoutException` and `HttpTimeoutException` are handled separately to observe timeout types.
- `404`/`429` are **received HTTP responses**, never classified as transport timeouts.
- `401`/`403` need dedicated auth/authorization policies; `503` and `Retry-After` need appropriate throttling/retry policies.
- `BodyHandlers.ofString(UTF_8)` does not verify the response is schema-valid JSON. If an API or proxy might return an HTML error page, check `Content-Type` and parse/validate before treating `200` as success.
- Timeouts do not replace checking tokens, TLS, target URIs, HTTP statuses, response sizes, and safe logging.
- Assuming the API supports safe/idempotent `GET`, bounded retries within the deadline can be considered. Never copy that same rule blindly to a payment-creating `POST`.

In real systems, preserve HTTP status, request ID, downstream operation, and root exception inside a consistent error model so callers can decide whether to retry or report business status.

## 8. Overall Deadline: Computing Remaining Time Before Each Request

One way to manage deadlines in a synchronous flow is using a **monotonic clock**, `System.nanoTime()`, to measure elapsed duration. Never use `System.currentTimeMillis()` to measure elapsed duration because the wall-clock system time can jump.

Illustrative helper allocating per-request timeouts from remaining budget:

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.time.Duration;

public final class RequestDeadlines {
    private final long deadlineNanos;

    public RequestDeadlines(Duration totalBudget) {
        if (totalBudget.isZero() || totalBudget.isNegative()
                || totalBudget.compareTo(Duration.ofMinutes(5)) > 0) {
            throw new IllegalArgumentException("Invalid budget");
        }
        this.deadlineNanos =
                System.nanoTime() + totalBudget.toNanos();
    }

    public Duration remaining() {
        long nanos = deadlineNanos - System.nanoTime();
        if (nanos <= 0) {
            throw new IllegalStateException("Business deadline exceeded");
        }
        return Duration.ofNanos(nanos);
    }

    public HttpRequest getWithTimeout(
            URI uri, Duration perAttemptMaximum) {
        Duration allowed = remaining();
        if (allowed.compareTo(perAttemptMaximum) > 0) {
            allowed = perAttemptMaximum;
        }

        return HttpRequest.newBuilder(uri)
                .timeout(allowed)
                .header("Accept", "application/json")
                .GET()
                .build();
    }
}
```

Usage:

```java
RequestDeadlines budget =
        new RequestDeadlines(Duration.ofMillis(1500));

HttpRequest first =
        budget.getWithTimeout(uri, Duration.ofMillis(800));

// If retry is permitted after an eligible failure:
// Check budget.remaining() after backoff.
// Build the second request with remaining time, not defaulting to 800 ms.
```

**Limitations of the example:** the helper allocates time caps **per request**. It does not yet include cancellation for a running business pipeline, does not limit stream-reading duration after a response returns, and does not account for pools, retries, or CPU costs outside calls. To enforce end-to-end, all callers must actively check the deadline at blocking points, before retries, and before expensive steps.

A concrete retry case:

```text
Whole-flow deadline:               1,500 ms
First GET attempt:                   800 ms (timed out)
Backoff:                             100 ms
Time spent:                          900 ms
Time remaining:                      600 ms
Second GET attempt:                  <= 600 ms, never another 800 ms
```

When remaining time is very short, the sensible choice may be **not to retry**. The business deadline matters more than exhausting configured attempt counts.

### Deadlines Do Not Guarantee Cancelling Server-Side Effects

Even if the client cancels an in-flight request when a deadline expires, upstream may have already received and processed it. For a `POST` with side effects, safe re-execution must rely on **idempotency keys, reconciliation, or transactional contracts**, not on client-side timer expiration.

## 9. Asynchronous Calls with sendAsync: Timeouts and CompletionException

The JDK provides `HttpClient.sendAsync(...)` returning `CompletableFuture<HttpResponse<T>>`. Request timeout is still placed on **`HttpRequest`** before sending:

```java
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

HttpRequest asyncRequest = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(2))
        .GET()
        .build();

CompletableFuture<HttpResponse<String>> future =
        httpClient.sendAsync(
                asyncRequest,
                HttpResponse.BodyHandlers.ofString());

future.whenComplete((response, failure) -> {
    if (failure != null) {
        // With CompletableFuture, exceptions are often wrapped
        // in CompletionException when observed via APIs like
        // join(). Inspect the cause before classifying.
        return;
    }
    // Response arrived: inspect status, Content-Type, body.
});
```

**Distinguishing two timeout sources in an async pipeline:**

| Mechanism | Primary Effect |
|---|---|
| `HttpRequest.timeout(duration)` | Limits waiting for response for the HTTP request per JDK; timeout surfaces as a failed future |
| `future.orTimeout(duration, unit)` | Sets a deadline for **CompletableFuture completion**; not an HTTP request builder option |
| `future.completeOnTimeout(value, duration, unit)` | Completes future with fallback value upon expiration; easily hides errors if fake value looks like success |
| Cancelling future/subscription | Requests task cancellation per implementation capability | Does not prove server did not receive or process request |

Example clarifying errors through `CompletionException`:

```java
import java.util.concurrent.CompletionException;
import java.util.concurrent.TimeoutException;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpTimeoutException;

future.whenComplete((response, throwable) -> {
    if (throwable == null) {
        return;
    }
    Throwable root = throwable;
    while (root instanceof CompletionException && root.getCause() != null) {
        root = root.getCause();
    }

    if (root instanceof HttpConnectTimeoutException) {
        // Connect timeout
    } else if (root instanceof HttpTimeoutException) {
        // Request timeout
    } else if (root instanceof TimeoutException) {
        // Likely future/pipeline-level timeout.
    } else {
        // Transport or other failure.
    }
});
```

When calling `join()`, a failure typically surfaces via `CompletionException`; when using `get()`, it can surface via `ExecutionException`. Always **unwrap the cause** in context, preserve traces, and avoid turning every failure into a timeout.

Adding `orTimeout(...)` can be helpful to bound a future, but never assume it automatically closes all connections or aborts server-side processing. When the application needs proactive cancellation, design task lifecycles, cancel the future when appropriate, and test actual transport impact. With Java 21, cancelling the `CompletableFuture` returned by `sendAsync` can make a best-effort attempt to cancel the exchange; this still **does not guarantee the server stops processing**.

## 10. Combining Timeouts with Connection Management, Retries, and Virtual Threads

### 10.1. Reusing HttpClient and Connections

`HttpClient` is designed to be reusable. Keeping one instance per configuration group enables connection reuse, caching, and sharing internal client resources.

In Java 21, `HttpClient` also provides closing/lifecycle APIs such as `close()` and `shutdown()`. Do not close the client after every request if the goal is connection reuse; close it at application lifecycle end or when no more requests remain, per resource management policy.

However, reuse also causes many requests to **skip connect timeout** because a connection already exists. This is expected behavior, not a JDK bug.

### 10.2. Retries Increase Total Duration

Suppose a request has an 800 ms timeout and up to two retries, with backoffs of 100 ms then 200 ms:

```text
Attempt 1: 800 ms
Backoff 1: 100 ms
Attempt 2: 800 ms
Backoff 2: 200 ms
Attempt 3: 800 ms
Illustrative worst-case total: 2,700 ms
```

That total excludes serialization, decoding, logging, business processing, and stages outside timeout coverage. If the whole-flow deadline is 1,500 ms, that retry configuration does not fit.

You must control:

- Retrying **only for allowed error types and methods**; a lookup `GET` may be safer than a payment-creating `POST`.
- Bounding total attempts, jittered backoff, and remaining time.
- Handling `Retry-After` on `429`/`503` per contract.
- Avoiding multiple layers (gateway, service, SDK) retrying simultaneously and multiplying request volume.
- Using concurrency limits, bulkheads/circuit breakers to protect connection pools, threads, and downstreams.

### 10.3. Virtual Threads Do Not Eliminate Timeouts

Java 21 supports virtual threads. Running `HttpClient.send(...)` from virtual threads lets synchronous applications serve more I/O-waiting tasks with lower thread overhead under suitable conditions. Nevertheless:

- An HTTP call can still wait too long if timeouts are missing.
- Servers still have request/connection limits, CPU, databases, and quotas.
- You still need **total concurrent request limits** even though client threads are cheaper.
- Virtual threads do not automatically create overall deadlines or provide idempotency on request timeouts.

Never treat adding more threads as a fix for a chronically slow upstream or a mis-scoped timeout configuration.

## 11. Timeouts and Spring RestClient/WebClient: Mapping Layers Accurately

Although this lesson focuses on JDK HttpClient, integration apps often use Spring Framework 6.1 or Spring Boot 3.3. Concepts of deadlines, new connections, and slow responses are shared, yet timeout APIs **do not map one-to-one**.

| Platform | Connect Timeout | Request/Response Timeout | Notes |
|---|---|---|---|
| **JDK 21 HttpClient** | `HttpClient.Builder.connectTimeout` | `HttpRequest.Builder.timeout` | Enforced by JDK; request timeout set per request |
| **Spring Framework 6.1 RestClient** | Determined by `ClientHttpRequestFactory` or underlying HTTP transport | Determined by request factory/transport and related mechanisms | `RestClient` is a synchronous facade without one uniform timeout definition across all factories |
| **Spring Framework 6.1 WebClient** | Determined by `ClientHttpConnector`/transport such as Reactor Netty | Reactor Netty response timeout, codec, Reactor pipeline timeouts per config | `Mono.timeout` bounds the pipeline where placed; not equivalent to TCP connect alone |

Example choosing JDK transport for `RestClient`:

```java
import java.time.Duration;
import java.net.http.HttpClient;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient jdk = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(750))
        .build();

JdkClientHttpRequestFactory factory =
        new JdkClientHttpRequestFactory(jdk);
factory.setReadTimeout(Duration.ofSeconds(2));

RestClient api = RestClient.builder()
        .requestFactory(factory)
        .baseUrl("https://inventory.example.com")
        .build();
```

Here `setReadTimeout(...)` is a method **on Spring's request factory**, mapped depending on the transport; do not blindly equate it with every semantic detail of `HttpRequest.Builder.timeout()`. When Spring Boot provides `RestClient.Builder`, prefer injecting Boot's configured builder and customizing its factory per system policy.

With `WebClient` using Reactor Netty, connect timeout can be configured via Netty channel options, response timeout via HTTP client settings, and pipeline deadlines via Reactor `timeout(...)`. Read documentation for the exact version/transport in use before applying one label to everything.

## 12. Testing Timeout Scopes with Specific Network Scenarios

A test where "the server immediately returns JSON" does not prove timeouts work. You need an HTTP test server or network-control tool capable of introducing delays, resets, TLS failures, and connection reuse.

| Scenario | Setup | What to Verify |
|---|---|---|
| New connection succeeds | Mock server accepts connection immediately | No spurious connect timeouts |
| Connection fails to establish in time | Fault-injection environment genuinely stalling connects | Classified as `HttpConnectTimeoutException` if timeout hits that phase |
| TCP refused | Port with no listener | Typically fast connect error; **not necessarily** `HttpConnectTimeoutException` |
| DNS fails to resolve | Failing test hostname in controlled environment | Classified as network/DNS; not assumed to be connect timeout |
| Invalid TLS certificate | HTTPS test server with untrusted cert | Does not disable TLS verification; preserves TLS error separately |
| Connected but server delays response | Server accepts request and delays status/headers beyond request timeout | Triggers `HttpTimeoutException`, not confused with connect timeout |
| Reused keep-alive connection | Multiple requests over same client/transport, later call delays response | Connect timeout does not save slow response; request timeout works |
| Server streams response body slowly | Server sends headers then slow body chunks | Verify behavior with exact body handler; do not extrapolate from one measurement |
| `BodyHandlers.ofInputStream()` | Response returns before application reads full stream | Separate limits for stream reading time/bytes and resource closing |
| Gateway returns `504` | Mock returns status `504` within request limit | Classified as **HTTP error**, not local timeout |
| Timeout after `POST` already processed | Server persists transaction then holds response | No retry creating duplicate transaction; uses idempotency/reconciliation |
| High concurrency | Downstream slows down, client has resource caps | Deadlines, connection reuse, and concurrency caps prevent system stall |
| Retry twice | First attempt times out, next replies fast | Total elapsed stays inside business deadline; attempt count recorded |
| Malformed JSON response | `200` with syntax-error body | Classified as decode/contract error, not timeout |

**Do not use an arbitrary "blackhole" IP to claim you tested connect timeout.** Depending on routing, firewalls, and OS settings, the request might immediately return "network unreachable" or stall via a separate mechanism; uncontrolled network tests are flaky. Use a connection-controlling proxy, fault injection, or integration tests producing deterministic connect stalls.

### Distinguishing Two Easily Confused Tests

**Testing request timeout:** Start an HTTP test server that accepts the TCP connection, reads the request, and deliberately **withholds headers** longer than the request timeout. This directly tests `HttpRequest.timeout(...)`.

**Testing connect timeout:** Requires simulating **an incomplete new-connection handshake**; merely writing `Thread.sleep(...)` inside an HTTP mock server handler does not test connect timeout because the TCP connection was already accepted. Verify the test actually stalls new connection establishment rather than slowing the handler.

### Sample Test Behavior for Timeout Using a Mock HTTP Server

Suppose a mock server exposes `/slow`, accepting requests but delaying responses longer than 200 ms. The client side in the test can look like:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import org.junit.jupiter.api.Test;

class HttpRequestTimeoutTest {
    // mockBaseUri is configured to point to a controlled HTTP test server.
    private final URI mockBaseUri =
            URI.create("http://127.0.0.1:18080");

    @Test
    void slowServerResponseTriggersRequestTimeout() {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(1))
                .build();

        HttpRequest request = HttpRequest.newBuilder(
                        mockBaseUri.resolve("/slow"))
                .timeout(Duration.ofMillis(200))
                .GET()
                .build();

        assertThrows(HttpTimeoutException.class, () ->
                client.send(
                        request,
                        HttpResponse.BodyHandlers.ofString()));
    }
}
```

This snippet is an **illustrative test skeleton** that only passes when a mock HTTP server is already started and defines `/slow` to delay long enough. Do not run it without the server: it will throw connection refused, which is a different failure from what is being tested. In CI, manage the server inside the test lifecycle and pick delays well separated from the timeout threshold to avoid flaky tests.

## 13. Observability and Alerting on Timeouts

To pinpoint where a request is slowing down, metrics should separate:

| Attribute | Example | Meaning |
|---|---|---|
| `downstream.service` | `inventory` | Which dependency |
| `operation` | `get-stock` | Endpoint/call intent |
| `timeout.kind` | `connect`, `request`, `business-deadline` | Which phase/policy expired |
| `timeout.config_ms` | `750`, `2000` | Configured timeout value |
| `http.status_code` | `503` or absent | **Only** record status when an HTTP response actually arrived |
| `elapsed_ms` | Duration measured by monotonic clock | Compare against p95/p99 and deadline |
| `attempts` | `1`, `2` | Whether retries amplified load |
| `connection.reused` | When transport provides reliable telemetry | Explains why connect timeout did not fire |

Never attach `http.status_code=504` to `HttpTimeoutException`. Doing so corrupts downstream error statistics and misleads diagnostics into thinking a gateway replied.

Logs should record endpoints **by template** such as `/v1/stock?sku={sku}` instead of full URLs carrying customer data. Never log tokens, cookies, or sensitive payloads. If using OpenTelemetry/Micrometer, leverage integrated metrics and traces while verifying timeout classification is captured cleanly from the error mapper.

A useful diagnostic check is comparing **connect timeout** rates against **request timeout** rates:

- Connect timeouts rising: may indicate route/firewall/network issues, target rejecting new connections, or unreachable endpoints; inspect network and transport configuration.
- Request timeouts rising while connect timeouts stay low: may indicate connection reuse where upstream processes slowly, is overloaded, waits on another downstream, or response bodies arrive too slowly.
- Both low while business deadlines still breach: internal steps, backoffs, call fan-out, serialization/parsing CPU, or stream processing may be the bottleneck.

These signals are **investigative hypotheses**, not definitive root causes without traces and infrastructure metrics.

## 14. Practical Scenario: Inventory API and Payment API

An order service on Java 21 has two dependencies:

- `GET /stock?sku=...`: queries inventory counts, read-only per contract.
- `POST /payments`: creates a payment transaction, has side effects, and supports an idempotency key.

The user-facing budget is **1,500 ms**. The system must pick timeouts matching semantics:

### Inventory Query Task

A starting configuration might be:

```text
HttpClient.connectTimeout = 300 ms when opening a new connection
HttpRequest.timeout       = 500 ms for a single GET
Retry                      = max 1 retry on transient failures
Backoff                    = 80 ms with jitter
Deadline                   = check remaining time before next attempt
```

These are **illustrative values**, not universally optimal for every network. Measure p95/p99 latency, connection reuse ratio, timeout rate, and downstream capacity, then tune. If the first GET consumes 500 ms, a retry is valid only if remaining business steps still fit inside the budget.

### Payment Creation Task

A request might configure a 600 ms timeout for a single call, yet when a timeout happens:

1. Persist the idempotency key alongside the order ID.
2. Mark payment status as **unknown/pending**, never automatically flipping to `FAILED`.
3. Query by transaction/idempotency key or await callbacks per contract.
4. Retry only if the partner guarantees safe handling for the same transaction intent and deadline remains.
5. Record trace/request IDs without exposing sensitive data.

Never assume a short timeout makes `POST` "safe": timeout only stops client waiting; it never reverses side effects that already occurred.

### When to Change the Design Instead of Tweaking Numbers

If the Inventory API consistently runs slower than budget, raising request timeout can violate the application's SLA. Consider permitted caching, business-valid fallback paths, concurrency caps, bulkheads, asynchronous flows, or improving the target service. If the Payment API frequently leaves unknown outcomes, invest in idempotency/reconciliation and transaction state machines rather than retrying more aggressively.

## 15. Self-Check Questions

1. How do `HttpClient.Builder.connectTimeout(...)` and `HttpRequest.Builder.timeout(...)` differ in placement and scope?
2. Why might a request using a keep-alive connection never trigger connect timeout?
3. If the server accepts TCP immediately yet withholds the response for 10 seconds, which timeout applies directly?
4. If `HttpRequest.timeout(...)` is omitted, does the application automatically enforce business deadlines?
5. Why is `Duration.ZERO` not a valid way to specify "unlimited" on either builder?
6. How does the inheritance relationship between `HttpConnectTimeoutException` and `HttpTimeoutException` affect `catch` order?
7. Why is HTTP status `504` completely different from a client-side `HttpTimeoutException`?
8. With `BodyHandlers.ofInputStream()`, what work can still occur after `HttpResponse` is returned?
9. If a call has an 800 ms request timeout and three attempts, why is a 1,500 ms deadline easily exceeded?
10. When using `sendAsync`, does `orTimeout(...)` guarantee the server stops processing the request?
11. Why can you not reliably test connect timeout solely with a sleeping handler in an HTTP mock server?
12. What should be recorded for `http.status_code` when a connection fails before receiving a response?
13. When `POST /payments` times out, why must you reconcile rather than immediately marking the transaction failed?
14. In `RestClient` and `WebClient`, are timeouts configured on the facade or on the underlying transport/request factory?
15. Do virtual threads on Java 21 eliminate the need for timeouts, concurrency limits, and connection management?

**Key Takeaway:** `connectTimeout` on JDK `HttpClient` bounds **establishing a new connection**; `HttpRequest.timeout` bounds waiting for **one request's response** per the JDK API. Neither replaces the **whole-business deadline**, neither guarantees stream-processing duration after response handover, and neither proves the server skipped side effects when the client times out. A reliable HTTP client scopes timeouts properly, classifies exceptions accurately, governs retries/idempotency, reuses connections, and tests matching network scenarios.
