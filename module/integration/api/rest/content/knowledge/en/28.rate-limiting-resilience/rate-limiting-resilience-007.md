# Timeout budgets and deadline propagation across dependency chains

A REST API can respond slowly even when every downstream HTTP call has `timeout = 1 second`. For instance, `orders-api` calls `inventory-api`, `pricing-api`, and the database sequentially; each step stays “under one second,” yet the user waits nearly three seconds before getting an error. If each service also calls further services or retries, total latency and request backlogs grow exponentially. **Timeout budgets** solve this by attaching **one end-to-end time limit** to the entire unit of work and propagating the **remaining** time across dependencies.

This lesson belongs to the **Rate limiting and resilience** chapter of the `INTEGRATION_API_REST` module: designing REST APIs by resource, URI, HTTP method/status, and data contracts alongside timeouts, retries, caching, idempotency, authentication, authorization, and Java/Spring testing. The running example is an order-quote API flowing from gateway through `orders-api` to `inventory-api` and `pricing-api`. All timing values are illustrative learning assumptions, not universal timeout settings.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **end-to-end deadline**, **remaining timeout budget**, **per-hop timeout**, **connect timeout**, **read/response timeout**, **queue timeout**, and **cancellation**.
2. Compute remaining time after subtracting elapsed work, response reserves, and per-dependency caps; distinguish sequential vs. parallel call graphs.
3. Propagate deadlines across HTTP/gateways/service meshes cleanly across trust boundaries; understand trade-offs between absolute timestamps and relative durations.
4. Configure Java/Spring to check remaining budget before each downstream call, bound retries, classify `504`/`503`, and halt wasted work.
5. Design metrics, distributed tracing, fake-clock/mock-upstream tests, and exercises simulating timeout cascades.

## 2. The problem: per-hop timeouts do not protect end-to-end latency

Consider this path:

```mermaid
flowchart LR
    C[Client 1.2 s] --> G[API Gateway]
    G --> O[orders-api]
    O --> I[inventory-api]
    O --> P[pricing-api]
    O --> D[(Order DB)]
    I --> S[(Inventory DB)]
    P --> X[Pricing engine]
```

If the client gives up after 1.2 seconds while the gateway, `orders-api`, and both downstreams each have 2-second timeouts, work keeps running even though nobody is left waiting for the result. Under high concurrency, thread/connection pools fill, queues lengthen, retries spike, and even healthy requests slow down.

| Concept | Scope | Key takeaway |
|---|---|---|
| **End-to-end deadline** | Final cutoff timestamp for the whole request | Every hop is bound to the same overall time target |
| **Remaining budget** | Duration left from *now* until deadline | Shrinks across gateway, queues, auth, DB, HTTP, and retries |
| **Per-attempt timeout** | One connection/downstream attempt | Cannot exceed remaining budget; usually shorter to leave completion time |
| **Connect timeout** | Establishing TCP/TLS on one transport | Does not cover reading responses, parsing, DB, or queuing |
| **Response/read timeout** | Waiting for response or network bytes | Client-dependent semantics; may be inactivity timeout rather than total call duration |
| **Queue timeout** | Waiting for a slot in an executor/bulkhead/connection pool | Counts against the budget; clock does not start only when execution begins |
| **Cancellation** | Signaling work is no longer needed | Caller timeout **does not guarantee** callee or DB stops immediately |

**Common mistake:** “`inventory-api` timeout is 500 ms and `pricing-api` timeout is 500 ms, so total max is 500 ms.” In **sequential** calls, those two timeouts alone take nearly 1 second, before queuing, deserialization, and response writing. In **parallel** calls, branch latency approximates the slowest branch, yet scheduling overhead, merging, and concurrent resource usage still apply. Never add or take `max` mechanically without inspecting the execution graph.

Timeouts merely **bound how long one piece of work waits**; deadlines form the overarching contract. Circuit breakers stop hammering failing dependencies; bulkheads isolate concurrency; rate limits cap load; these complement timeout budgets rather than replacing them.

## 3. Computing the budget along the call path

Definitions:

```text
deadline = fixed cutoff timestamp assigned to the request
remaining_budget(t) = max(0, deadline - now(t))
usable_for_downstream = remaining_budget - response_reserve - scheduling_guard
attempt_timeout = min(usable_for_downstream, dependency_attempt_cap)
```

`response_reserve` leaves time for the current service to aggregate results, serialize, write the response, and flush over the network; `scheduling_guard` covers jitter, dispatch overhead, queuing, or clock error. If usable time is zero or too small, do not initiate a downstream call guaranteed to fail.

### 3.1. Example allocation for a 1,200 ms request

Suppose a synchronous request has a 1,200 ms SLO target at the gateway, excluding external network latency beyond gateway visibility.

| Milestone | Cumulative elapsed | Remaining budget | Decision |
|---|---:|---:|---|
| Gateway receives request | 0 ms | 1,200 ms | Assign end-to-end deadline |
| Gateway auth/routing | 100 ms | 1,100 ms | Forward deadline; do not grant a fresh 1,200 ms |
| `orders-api` auth/validation | 180 ms | 1,020 ms | Only 1,020 ms left |
| Reserve response + network | Hold 120 ms | 900 ms usable | Do not let downstream consume all 1,020 ms |
| `inventory-api` (sequential) | Actual 230 ms | 790 ms left at API | Next call reads **actual remaining time** |
| `pricing-api` (sequential) | Actual 300 ms | 490 ms left at API | Still keep ~120 ms to return response |
| Aggregate + send response | Actual 90 ms | 400 ms left | Respond before deadline |

These numbers represent **actual elapsed time**, not configured timeouts. In code, never allocate fixed sub-budgets assuming each step uses all of it: after each step, recompute `remaining()` from a single time origin. If inventory takes 500 ms instead of 230 ms, pricing receives less time; if insufficient time remains to finish meaningfully, stop early.

With parallel branches, inventory and pricing can run concurrently sharing the parent deadline and individual caps. Branch time approaches `max(T_inventory, T_pricing)` plus overhead, while consuming twice the connections/threads and amplifying load. When one branch fails, define explicit policy: require both, use valid cache/fallback, or cancel the sibling branch.

### 3.2. Budget for retries

A **250 ms per-attempt cap** on a dependency does not mean you can retry three times regardless of budget. For example:

```text
remaining = 360 ms
response_reserve = 80 ms
retry_backoff = 40 ms
attempt_1 = min(250 ms, 360 - 80) = 250 ms

If attempt_1 uses all 250 ms:
remaining ≈ 110 ms
usable = 110 - 80 = 30 ms

Not enough for 40 ms backoff plus a meaningful attempt -> stop retrying.
```

Also enforce a **retry budget** by attempt count and traffic ratio; if multiple layers each retry twice, downstream traffic multiplies sharply. Only retry retryable failures on operations safe under HTTP/idempotency semantics. Never blindly retry `POST` calls creating orders or charging payments without idempotency and handling “unknown whether upstream committed.”

## 4. Propagating deadlines over HTTP: explicit contracts and trust boundaries

Standard HTTP **has no universal end-to-end deadline header understood identically by every client and proxy**. You can define an internal contract, such as:

```http
GET /v1/quotes/SKU-42 HTTP/1.1
Host: orders.internal.example
X-Request-Deadline: 2026-11-18T13:00:01.200Z
Traceparent: 00-5fbba39385614b8ea06777af3c2a7f83-8ac0c47cb5adf77b-01
```

Here `X-Request-Deadline` is a **custom system-defined header** holding an ISO-8601 UTC timestamp. `traceparent` supports distributed tracing; trace context **does not carry deadlines or grant extra time**. gRPC provides `grpc-timeout` as a relative duration in its own format; do not treat REST HTTP `X-Request-Deadline` as a standard gRPC header.

Another option is `X-Request-Timeout-Ms: 420` (remaining milliseconds). Both carry trade-offs:

| Propagation style | Pros | Cons and mitigations |
|---|---|---|
| **Absolute deadline**: UTC timestamp | All hops aim for one wall-clock instant; transit and queue delays deduct automatically on read | Depends on synchronized clocks; needs NTP, skew bounds, safety margins, and expired-timestamp checks |
| **Relative remaining**: ms left | Works even with unsynchronized clocks; aligns with relative timeouts like gRPC | If each hop resets the timer on **receipt**, transit/queue time is lost; must deduct elapsed time and account for transit/queue per contract |
| **Both, taking the tighter bound** | Adds safety if one source drifts | More complex contract; still needs trust boundaries, clock checks, and telemetry |

A reliable propagation flow:

1. **Ingress gateway** receives the public request, assigns a deadline from server SLA (optionally honoring clamped client hints). It must **strip or overwrite** incoming Internet deadline headers so strangers cannot set multi-hour deadlines or zero budgets to disrupt services.
2. Gateway records the effective deadline capped by `serverMaxBudget`, attaches the standardized internal header, and forwards over mTLS/service identity and network policies so downstream services know the header source is trusted.
3. Each **receiving** hop converts it into a local monotonic timer, applies `min(incomingRemaining, localMaxBudget)`, and subtracts clock margin. If already expired, fail fast per contract.
4. Each **sending** hop must never grant a child deadline later than its own. Per-call caps can make child deadlines **earlier** than the parent deadline. With absolute timestamps, send the earlier of the global deadline and local call cap.
5. Queue waits, database transactions, RPCs, parsing/serialization, and retries all consult the same remaining budget. On cancellation, propagate cancellation signals where supported and log if downstream continues running.

**Clocks:** measure elapsed time **within one process** using `System.nanoTime()` (monotonic). `System.currentTimeMillis()`/`Instant.now()` convert timestamps between hosts but can jump on clock adjustments. When receiving an absolute deadline, use UTC wall clock **once** to compute remaining duration, then track locally with the monotonic clock. Never repeatedly use wall clock for internal elapsed checks. NTP/PTP, skew guards, drift metrics, and fail-safe policies are operational prerequisites for absolute deadlines.

### Do not confuse `Timeout` headers with `Prefer: respond-async`

Custom headers like `X-Request-Timeout-Ms` may not be understood by external clients/proxies; document them clearly in internal contracts. `Prefer: respond-async` or returning `202 Accepted` addresses **long-running work** via queuing; it does not automatically transfer HTTP deadlines to workers or replace quota/cancellation controls. Background jobs need a separate **job deadline** persisted across queues/restarts rather than reusing a 1.2-second HTTP response cutoff for multi-minute work.

## 5. HTTP responses: expiration does not always mean 408

Timeouts happen in multiple places. Choose status codes based on **the server's role and actual cause**, rather than returning one status for all timeouts.

| Situation | Usually appropriate HTTP status | Explanation |
|---|---|---|
| Server timed out waiting for **client to finish sending HTTP request** | `408 Request Timeout` | Do not use 408 for slow business processing |
| API acting as **gateway/proxy** timed out waiting on upstream | `504 Gateway Timeout` | Reflects gateway upstream timeout |
| API temporarily unable to serve due to overload, exhausted pool/circuit breaker | `503 Service Unavailable` | May include `Retry-After` when justified |
| Upstream returned an invalid response to gateway | `502 Bad Gateway` | Distinct from pure timeout |
| Client exceeded quota/rate limit | `429 Too Many Requests` | Include `Retry-After` when wait time is known |
| Client closed the connection | No reliable HTTP response can be sent | Log “client aborted”; `499` is a **non-standard** code used by some proxies |
| Internal processing deadline expired in a non-gateway REST service | Contract-dependent: often dependency failure `503` or dedicated mapper | Do not automatically emit `504` if not acting as a gateway; unify error contracts |
| Job accepted to run asynchronously | `202 Accepted` + job status resource | HTTP request ends early; job has its own budget |

Example: `orders-api` aggregates inventory/pricing and explicitly surfaces **upstream deadline exceeded** to the frontend; acting as a gateway to those dependencies under contract, it can return `504`:

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 2

{
  "type": "https://api.example.com/problems/upstream-timeout",
  "title": "Unable to complete request in time",
  "status": 504,
  "detail": "A required dependency did not respond in time"
}
```

`Retry-After` is a policy hint; never slap “2 seconds” on every timeout, as it can trigger synchronized retries or unsafe retries on non-idempotent calls. Keep internal hostnames, tokens, secret-bearing URLs, and stack traces out of `detail`. HTTP client configs must separate connect timeout, response-read timeout, connection-pool wait timeout, and cancellation errors; telemetry must preserve the **phase** of failure.

For side-effecting `POST` requests, **timeout does not prove upstream did not commit**. Retries require `Idempotency-Key` and status-inquiry/reconciliation endpoints. A payment API should expose a transaction status resource to avoid double-charging when callers receive 504 after upstream committed.

## 6. Java 17+: representing a shared budget

This example applies to `orders-api` behind an ingress gateway. The gateway **strips Internet headers and injects a trusted `X-Request-Deadline`**; only internal services receiving it over protected links trust it. Without a trusted ingress, establish a safe internal default budget and ignore arbitrary client headers.

Illustrative settings: each `orders-api` instance caps `MAX_LOCAL_BUDGET = 900 ms`, allows `CLOCK_MARGIN = 20 ms` for clock skew when parsing timestamps, and holds a `reserve` before calling dependencies. Inside the process, elapsed time uses `System.nanoTime()`.

### 6.1. DeadlineBudget: parse once, query remaining time repeatedly

```java
package com.example.orders.timeout;

import java.time.Duration;
import java.time.Instant;
import java.time.format.DateTimeParseException;

public final class DeadlineBudget {
    private static final Duration MAX_LOCAL_BUDGET =
            Duration.ofMillis(900);
    private static final Duration CLOCK_MARGIN =
            Duration.ofMillis(20);
    private static final Duration MIN_CHILD_TIMEOUT =
            Duration.ofMillis(25);

    private final long startNanos;
    private final long budgetNanos;
    private final Instant effectiveAbsoluteDeadline;

    private DeadlineBudget(long startNanos, long budgetNanos,
                           Instant effectiveAbsoluteDeadline) {
        this.startNanos = startNanos;
        this.budgetNanos = budgetNanos;
        this.effectiveAbsoluteDeadline = effectiveAbsoluteDeadline;
    }

    // raw is trusted only if internal gateway overwrote external headers
    // and service-to-service transport is secured.
    public static DeadlineBudget fromTrustedHeader(String raw) {
        Instant receivedAt = Instant.now();
        Duration incomingRemaining;

        if (raw == null || raw.isBlank()) {
            // Internal backstop; never grant an infinite budget.
            incomingRemaining = MAX_LOCAL_BUDGET;
        } else {
            if (raw.length() > 64) {
                throw new InvalidDeadlineException();
            }
            try {
                Instant absolute = Instant.parse(raw);
                incomingRemaining = Duration.between(
                        receivedAt, absolute).minus(CLOCK_MARGIN);
            } catch (DateTimeParseException | ArithmeticException ex) {
                throw new InvalidDeadlineException();
            }
        }

        if (incomingRemaining.isZero()
                || incomingRemaining.isNegative()) {
            throw new DeadlineExceededException();
        }

        Duration bounded = incomingRemaining.compareTo(
                MAX_LOCAL_BUDGET) < 0
                ? incomingRemaining : MAX_LOCAL_BUDGET;
        return new DeadlineBudget(
                System.nanoTime(), bounded.toNanos(),
                receivedAt.plus(bounded));
    }

    public Duration remaining() {
        long elapsed = Math.max(0L, System.nanoTime() - startNanos);
        long left = Math.max(0L, budgetNanos - elapsed);
        return Duration.ofNanos(left);
    }

    public ChildCall forChild(Duration attemptCap,
                              Duration responseReserve) {
        if (attemptCap.isZero() || attemptCap.isNegative()
                || responseReserve.isNegative()) {
            throw new IllegalArgumentException("Invalid timeout policy");
        }

        Duration available = remaining().minus(responseReserve);
        if (available.compareTo(MIN_CHILD_TIMEOUT) < 0) {
            throw new DeadlineExceededException();
        }

        Duration allowed = available.compareTo(attemptCap) < 0
                ? available : attemptCap;
        if (allowed.compareTo(MIN_CHILD_TIMEOUT) < 0) {
            throw new DeadlineExceededException();
        }
        // Prevent child deadline from exceeding parent's effective deadline.
        Instant candidate = Instant.now().plus(allowed);
        Instant propagated = candidate.isBefore(effectiveAbsoluteDeadline)
                ? candidate : effectiveAbsoluteDeadline;
        return new ChildCall(allowed, propagated);
    }

    public record ChildCall(
            Duration timeout, Instant propagatedDeadline) {}

    public static final class InvalidDeadlineException
            extends RuntimeException {}

    public static final class DeadlineExceededException
            extends RuntimeException {}
}
```

Key invariants:

- `remaining()` is always non-negative and shrinks via the monotonic clock—never **resetting** after downstream calls.
- `forChild(...)` subtracts response reserve and applies per-dependency caps; if remaining budget is too small, it fails before opening a connection.
- The propagated timestamp derives from the **actual granted duration**, never later than the parent's cap. Child services can apply even smaller local caps.
- `CLOCK_MARGIN` is an illustrative skew buffer; measure real cluster clock drift and choose an appropriate margin. 20 ms is not automatically safe in all environments.
- Falling back to a default when the header is missing is only an **internal backstop**. If architecture mandates every gateway call carry a deadline, **reject** missing headers and alert on integration bugs instead of synthesizing a fresh budget.

This class demonstrates deadline policy; it omits header-source authentication, queuing, cancellation, and load limits. Wrap `Clock`/`LongSupplier` to inject clocks in tests instead of depending on real time.

### 6.2. Java HttpClient: propagating deadlines to two sequential HTTP dependencies

`HttpClient` reuses connections by default; share one instance instead of creating one per request. This example uses **fixed** server-configured hostnames and validates `sku` to avoid user-controlled URL paths and SSRF risks.

```java
package com.example.orders.integration;

import com.example.orders.timeout.DeadlineBudget;
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import org.springframework.stereotype.Service;

@Service
public final class QuoteService {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(100))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public record Quote(String availabilityJson, String priceJson) {}

    public Quote quote(String sku, DeadlineBudget budget) {
        if (sku == null || !sku.matches("[A-Za-z0-9_-]{1,48}")) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        String encoded = URLEncoder.encode(
                sku, StandardCharsets.UTF_8);

        String stock = fetch(
                URI.create("https://inventory.internal.example/v1/availability"
                        + "?sku=" + encoded),
                Duration.ofMillis(250), budget);

        // Reuse the same root budget: 300 ms is only the cap for call 2.
        String price = fetch(
                URI.create("https://pricing.internal.example/v1/prices"
                        + "?sku=" + encoded),
                Duration.ofMillis(300), budget);

        if (budget.remaining().compareTo(
                Duration.ofMillis(25)) < 0) {
            throw new DeadlineBudget.DeadlineExceededException();
        }
        // Production code should parse, validate JSON, and compute per schema.
        return new Quote(stock, price);
    }

    private String fetch(URI uri,
                         Duration attemptCap,
                         DeadlineBudget budget) {
        DeadlineBudget.ChildCall child = budget.forChild(
                attemptCap, Duration.ofMillis(100));

        HttpRequest request = HttpRequest.newBuilder(uri)
                .GET()
                .timeout(child.timeout())
                .header("Accept", "application/json")
                .header("X-Request-Deadline",
                        child.propagatedDeadline().toString())
                .build();

        try {
            HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());
            if (response.statusCode() != 200) {
                throw new UpstreamResponseException(
                        response.statusCode());
            }
            return response.body();
        } catch (HttpTimeoutException ex) {
            throw new UpstreamTimeoutException(ex);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new UpstreamTimeoutException(ex);
        } catch (IOException ex) {
            throw new UpstreamUnavailableException(ex);
        }
    }

    public static final class UpstreamTimeoutException
            extends RuntimeException {
        public UpstreamTimeoutException(Throwable cause) {
            super("Upstream timeout or interruption", cause);
        }
    }

    public static final class UpstreamUnavailableException
            extends RuntimeException {
        public UpstreamUnavailableException(Throwable cause) {
            super("Upstream I/O failure", cause);
        }
    }

    public static final class UpstreamResponseException
            extends RuntimeException {
        public final int status;
        public UpstreamResponseException(int status) {
            super("Unexpected upstream status");
            this.status = status;
        }
    }
}
```

Only the remaining budget goes to the second call. If inventory takes 240 ms, pricing does not get a fresh 900 ms “request budget”; `forChild` reads `remaining()`. `HttpRequest.timeout` bounds the Java HTTP request per contract, yet **does not bound post-response aggregation**, executor waits, local DB work, or arbitrary streaming. For production, add response size limits, JSON schema validation, pool/concurrency caps, metrics, and test exact timeout behavior on your **JDK/HTTP transport version**.

This synchronous example also does not cancel remote server work after local timeout; dependencies must inspect incoming deadlines and abort before expensive steps. It intentionally uses GET calls to avoid side-effect retry complexity. Never forward user Bearer tokens to external services unless OAuth token exchange and authorization contracts explicitly require it.

### 6.3. Spring Controller and error mapping

```java
package com.example.orders.api;

import com.example.orders.integration.QuoteService;
import com.example.orders.timeout.DeadlineBudget;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestController
class QuoteController {
    private final QuoteService quotes;

    QuoteController(QuoteService quotes) {
        this.quotes = quotes;
    }

    @GetMapping("/v1/quotes/{sku}")
    public QuoteService.Quote quote(
            @PathVariable String sku,
            @RequestHeader(value = "X-Request-Deadline",
                           required = false) String trustedDeadline) {
        // Safe only if ingress stripped/overwrote Internet headers.
        DeadlineBudget budget =
                DeadlineBudget.fromTrustedHeader(trustedDeadline);
        return quotes.quote(sku, budget);
    }
}

@RestControllerAdvice
class QuoteErrors {
    @ExceptionHandler(QuoteService.UpstreamTimeoutException.class)
    ResponseEntity<ProblemDetail> upstreamTimeout() {
        // 504: orders-api acts as gateway to a required dependency.
        return problem(HttpStatus.GATEWAY_TIMEOUT,
                "A required dependency timed out");
    }

    @ExceptionHandler(DeadlineBudget.DeadlineExceededException.class)
    ResponseEntity<ProblemDetail> exhausted() {
        // Insufficient local budget left to start/complete processing.
        return problem(HttpStatus.SERVICE_UNAVAILABLE,
                "Request deadline exceeded");
    }

    @ExceptionHandler(QuoteService.UpstreamUnavailableException.class)
    ResponseEntity<ProblemDetail> unavailable() {
        return problem(HttpStatus.SERVICE_UNAVAILABLE,
                "A dependency is temporarily unavailable");
    }

    @ExceptionHandler(DeadlineBudget.InvalidDeadlineException.class)
    ResponseEntity<ProblemDetail> invalidDeadline() {
        return problem(HttpStatus.BAD_REQUEST,
                "Invalid internal deadline header");
    }

    private ResponseEntity<ProblemDetail> problem(
            HttpStatus status, String detail) {
        ProblemDetail body =
                ProblemDetail.forStatusAndDetail(status, detail);
        body.setTitle(status.getReasonPhrase());
        return ResponseEntity.status(status)
                .header("Cache-Control", "no-store")
                .body(body);
    }
}
```

`QuoteService.UpstreamResponseException` and SKU `IllegalArgumentException` must also be mapped per error contract (e.g., `502` for unexpected upstream status; `400` for invalid SKU); they are omitted in `@RestControllerAdvice` to keep focus on timeouts. Enable Spring Security resource server and validate JWTs (signature, issuer, audience, expiry, scope); e.g.:

```java
http.authorizeHttpRequests(auth -> auth
        .requestMatchers(HttpMethod.GET, "/v1/quotes/**")
            .hasAuthority("SCOPE_quotes:read")
        .anyRequest().authenticated())
    .oauth2ResourceServer(oauth2 ->
        oauth2.jwt(Customizer.withDefaults()));
```

When quotes depend on tenant-specific pricing, authorize tenant/item access; timeout policies never replace authentication/authorization. If a controller receives public traffic **without a gateway normalizing deadlines**, use a default server-side budget and ignore client headers—or validate and clamp client hints explicitly. Never let callers forge “trusted” context through a header name.

### 6.4. Using WebClient/Reactor: pipeline timeout vs. responseTimeout

In reactive applications, `WebClient` can apply pipeline timeouts while Reactor Netty configures transport connect/response timeouts. Illustrative example:

```java
Mono<String> loadPrice(DeadlineBudget budget, WebClient pricingClient) {
    DeadlineBudget.ChildCall child =
            budget.forChild(Duration.ofMillis(300),
                            Duration.ofMillis(100));
    return pricingClient.get()
            .uri("/v1/prices?sku={sku}", "SKU-42")
            .header("X-Request-Deadline",
                    child.propagatedDeadline().toString())
            .retrieve()
            .bodyToMono(String.class)
            .timeout(child.timeout());
}
```

`Mono.timeout(...)` bounds the Reactor subscription/pipeline at that operator, whereas Reactor Netty's `HttpClient.responseTimeout(...)` bounds transport response/read waiting. If the handler hits a DB, waits on a connection pool, or decodes afterward, understand exactly what each operator covers. Reactive cancellation propagates down supporting operators/transports, yet remote services/DBs are **not guaranteed** to stop work immediately. Also, when using `retryWhen(...)`, place a timeout **around the entire chain including retries and backoff** alongside per-attempt caps; timing out only individual attempts lets total duration overrun the budget.

## 7. Other timeout layers must share the same budget

An end-to-end deadline can be burned before the HTTP client ever sends a request:

| Layer | Question to check | Mitigation |
|---|---|---|
| Ingress/gateway | Is a deadline attached on initial arrival? | Stamp at controlled ingress; never reset on forward |
| Thread pool/queue | How long do requests wait for a slot? | Deadline-aware queues, bounded queues/bulkheads; reject when expired |
| DNS/TCP/TLS | How long does connecting take? | Connect timeout < remaining; DNS/connection pool policies |
| HTTP response | How long waiting for upstream headers/body? | Per-attempt timeout and body size caps |
| JDBC/transaction | Can queries/locks outlive the deadline? | Query/transaction timeouts and query cancellation where supported |
| Cache/Redis | Can small timeouts bypass total budget? | Share deadline, cap retries, use controlled fallbacks |
| Serialization | Can huge JSON burn the response reserve? | Payload/page limits; keep response reserve, bound serialization |
| Logging/tracing | Does synchronous export stall handlers? | Bounded async export; never block critical requests on telemetry |

JDBC `Statement.setQueryTimeout(int seconds)` has second-level granularity and driver/DB-dependent cancellation; it is hard to enforce sub-100 ms budgets accurately. You may need finer driver/DB timeout APIs or transaction/statement timeout policies. A JDBC client timeout also does not guarantee the database transaction rolled back immediately. For side-effecting writes, understand commit states, idempotency, and reconciliation.

**Do not keep requests in queues once expired.** Background systems should record enqueue time and deadline, checking on dequeue, slot acquisition, and before each call; drop or expire overdue items to shed load. Long async jobs need their own business deadline, max queue wait, and idempotent/recovery support.

### 7.1. Retry + timeout + circuit breaker + bulkhead

Policy steps can execute in order:

1. Check budget before accepting work into a queue or calling a dependency.
2. Apply bulkheads/concurrency caps to prevent thousands of parallel calls; fail fast if no slot exists and budget is tight.
3. If the circuit breaker is open, skip calling the dependency; consider **domain-valid** fallbacks like TTL-bounded price caches—never stale data where disallowed.
4. For retries, restrict to retryable failures (e.g., connect timeouts before sending or agreed 5xx), bounding attempts and jittered backoff. Recompute remaining **before each attempt**, subtracting reserve and wait time.
5. If budget expires, stop and propagate cancellation signals where supported; record telemetry if downstream kept running past expiration.

```text
attempt = 0
while remaining() > response_reserve + minimum_attempt:
    if circuit_open or bulkhead_unavailable:
        fail_fast()
    per_attempt = min(dependency_cap, remaining() - response_reserve)
    try request(timeout=per_attempt, deadline=now + per_attempt)
    on success: return result
    on non_retryable_error: fail()
    attempt += 1
    if attempt >= max_attempts: fail()
    backoff = jittered_exponential_backoff(attempt)
    if remaining() <= response_reserve + backoff + minimum_attempt:
        fail_without_retry()
    wait(backoff)  # cancellable; recheck remaining after wait
```

This is policy pseudocode: with Resilience4j `TimeLimiter`, `Retry`, `Bulkhead`, or Reactor `timeout`/`retryWhen`, **decorator wrapping order** dictates whether timeouts bound a single attempt or the whole sequence. Test the actual configuration; future timeouts do not stop underlying tasks lacking cancellation support. Designate **one layer as retry owner** per call or enforce an end-to-end retry budget to avoid retry storms.

### 7.2. Hedging and speculative requests

Read services sometimes issue a second parallel request if the first runs slow (hedging). This can cut tail latency at the cost of sudden load spikes. Use it only for safe/idempotent reads with rate/concurrency budgets, cancel the slower call once one succeeds, and keep both bound to the parent deadline. Never hedge payments or sensitive mutations without reliable deduplication and idempotency protocols.

## 8. Cancellation and work continuing after timeout

**Caller timeout ≠ guaranteed downstream stop.** For example, `orders-api` cancels a future while `inventory-api` has already started a DB query, or `payment-api` already sent a charge; work may continue or commit. This is the critical gap between *caller-observed latency* and *downstream resources/side effects*.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as orders-api
    participant P as payment-api
    participant D as Payment DB
    C->>O: POST /v1/payments (idempotency key)
    O->>P: POST /internal/charge + deadline
    P->>D: BEGIN + write transaction
    Note over O: Budget exhausted; caller stops waiting
    O-->>C: 504 or connection closed
    D-->>P: COMMIT succeeds afterward
    Note over P: Caller timed out, yet side effect may have occurred
```

To limit the damage:

- When callers disconnect or deadlines expire, emit a **cancellation signal** and stop starting new work. In Java, preserve `InterruptedException` (`Thread.currentThread().interrupt()`) or cancel reactive subscriptions; never swallow interruption and keep retrying.
- Every downstream must **self-check deadlines** on receipt, before queuing, before expensive work, and before retries. Reject early if already expired.
- Use real cancellation APIs in JDBC drivers, RPCs, schedulers, or HTTP clients where available; test whether resources actually release promptly. Never assume canceling a Java `CompletableFuture`, `Mono`, or TCP socket rolls back a DB transaction.
- For side-effecting operations, enforce **idempotency and status inquiry**. Commits can succeed even when responses fail; store transaction/job IDs for reconciliation.
- Where instant cancellation is unsupported, bound concurrency/bulkheads and max execution duration to prevent zombie tasks from exhausting all capacity.

### 8.1. Choosing synchronous vs. asynchronous

A UI-facing HTTP request needing sub-second responses differs from a 10-minute report export. When work cannot finish reliably within a synchronous budget, a job API is an appropriate pattern:

```http
POST /v1/report-jobs HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json
Idempotency-Key: 8b9a...

{"reportType":"SALES","period":"2026-11"}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/report-jobs/job_42
Content-Type: application/json

{"id":"job_42","status":"QUEUED"}
```

Here the initial `POST` still has a short HTTP deadline to confirm job persistence. The job itself gets a **business deadline** (e.g., 5 minutes from creation), quotas, TTLs, retry policies, and states `QUEUED/RUNNING/SUCCEEDED/FAILED/EXPIRED`. If a worker picks up the job after 30 seconds, deduct queue time; do not grant a fresh 5 minutes if the contract defines deadline from creation. `GET /v1/report-jobs/{id}` must enforce owner/tenant authorization and can support ETags and list pagination.

## 9. Observing timeout budgets and SLOs

To tune budgets properly, you must see where time goes. Measuring only “total 504 rate” is insufficient because timeouts occur in queues, DNS, TCP connect, TLS, pools, upstream reads, DB locks, JSON parsing, or retries.

Design metrics with bounded dimensions:

| Suggested metric | Meaning | Usage |
|---|---|---|
| `http_server_duration_seconds` (histogram) | End-to-end latency by route/method/status | Measure p50/p95/p99 vs. SLO; avoid ID-containing URL labels |
| `deadline_budget_remaining_ms` (histogram) | Remaining budget at ingress, post-auth, pre-dependency | Spot which service consumes most of the budget |
| `deadline_exhausted_total{stage}` | Exhausted count at queue/before_call/in_call/response | Pinpoint where optimization is needed |
| `dependency_attempt_duration_seconds{dependency,outcome}` | Per-attempt duration and error class | Separate connect/read/timeout/5xx errors |
| `dependency_retry_total{dependency,reason}` | Retry count and cause | Detect retry storms |
| `client_disconnect_total` and `cancellation_total{outcome}` | Caller aborted; whether work stopped | Quantify wasted work |
| `bulkhead_rejected_total`, `queue_wait_seconds` | Resource pressure | Separate internal saturation from slow upstreams |

Never attach raw JWTs, user IDs, SKUs, order IDs, full URIs, client-supplied deadlines, or raw millisecond values as **metric labels**, due to high cardinality and data leaks. Use normalized service/route names and bounded reason enums; keep request/trace IDs in access-controlled traces and logs for specific debugging.

Distributed tracing should emit spans for ingress, authentication, queues, each downstream attempt, DB calls, and serialization. Useful span attributes (as measurements rather than unbounded metric labels) include `deadline.remaining_ms` at span start, `timeout.attempt_ms`, `retry.attempt`, and `cancelled`. Set trace status from actual errors and preserve caller/callee correlation. **`Traceparent` links spans, yet enforcing deadlines still requires a dedicated deadline header/contract.**

### 9.1. Setting timeouts from real latency, not guesses

Operational workflow:

1. Define **end-to-end latency SLOs** per endpoint class (e.g., catalog GET vs. transaction POST), measuring p95/p99 under real load and peak traffic.
2. Break down gateway, auth, queue, DB, each dependency, and response times; watch tail latency and timeout rates. Never add individual services' p99s assuming that equals end-to-end p99, because distributions and cross-hop correlations vary.
3. Choose deadlines that satisfy UX without causing prolonged overload. Set per-attempt caps from each dependency's latency/error profile, reserving time for responses and useful retries.
4. Load test at target concurrency with a slow dependency to observe queuing/cascades. Tune p99, pools, and bulkheads together; timeouts merely “hide” the tail if background work is not halted.
5. Monitor post-release: expiration rate, early-aborted calls, retry amplification, p99, and active workers during upstream failures. Adjust one parameter at a time and re-measure.

Too-short timeouts trigger false failures while dependencies are healthy; too-long timeouts let useless work hold resources, trigger retry storms, and stretch tail latency. Good thresholds come from measurement, balancing user goals against failure costs.

### 9.2. Runbook when 504 spikes

1. Check onset time, affected routes, regions, recent deploys, and involved dependencies. Separate gateway 504s from service 503s and rate-limit 429s.
2. Inspect traces for requests arriving with low budget already at ingress; compare gateway-issued deadlines against downstream clamping.
3. Break down queue time, connection acquisition, DNS/TLS, HTTP response, and DB locks; locate the **first hop burning unusual budget**.
4. Inspect retry counts, total in-flight requests, thread/connection pool saturation, and bulkheads. Temporarily cut retries or isolate failing dependencies if amplification appears.
5. If a primary service must return degraded results, use only **business-approved** fallback/caches respecting tenant/authorization; never use stale data for payments, quotas, or sensitive state without a contract.
6. After recovery, add metrics/tests for the incident pattern, tune caps/reserves, and verify client aborts actually shed load.

## 10. Testing deadlines across dependency chains

Timing unit tests are only reliable when **they avoid long `Thread.sleep()` calls and real schedulers**. Abstract wall-clock and monotonic clocks behind injectable interfaces and use fake clocks to test invariants deterministically. `DeadlineBudget` in Section 6 illustrates production logic; for strict tests, refactor `Instant.now()`/`System.nanoTime()` calls to constructor-injected `Clock` and `LongSupplier`. Run integration tests against mock HTTP servers to verify real timeouts and headers rather than testing math helpers alone.

### 10.1. Invariants to verify in unit tests

| Test | Setup | Must prove |
|---|---|---|
| Tight deadline | Trusted header leaves only 150 ms | Local remaining ≤ 150 ms minus margin |
| Distant deadline | Header 1 hour in the future | Local 900 ms cap enforced; no 1-hour timeout opened |
| Past deadline | Header before receipt time | Fails fast; no downstream HTTP call started |
| Malformed header | `not-a-date` or huge payload | No permissive parse; mapped to error, no outbound call |
| Local clock advances | Fake monotonic clock +100 ms | `remaining()` drops by ~100 ms |
| Child cap selection | Remaining 700 ms, reserve 100, cap 250 | Child attempt ≤ 250 ms |
| Insufficient budget | Remaining 70 ms, reserve 60 ms | Child rejected for lacking useful duration |
| Sequential calls | Dependency A spends 250 ms | Call B receives reduced remaining, not reset to 900 ms |
| Retry/backoff | Remaining < reserve + backoff + min attempt | Does not retry |
| Clock skew | Fake wall clocks differ by 50 ms across hosts | Margin or fail-safe applies; deadline never silently extended |

A small JUnit 5 test verifying caps without sleeping (though precise time tests should inject fake clocks):

```java
package com.example.orders.timeout;

import static org.junit.jupiter.api.Assertions.assertTrue;
import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class DeadlineBudgetTest {
    @Test
    void neverGrantsMoreThanLocalOrChildCap() {
        var budget = DeadlineBudget.fromTrustedHeader(
                Instant.now().plusSeconds(30).toString());

        assertTrue(budget.remaining().compareTo(
                Duration.ofMillis(900)) <= 0);

        var child = budget.forChild(
                Duration.ofMillis(180), Duration.ofMillis(100));
        assertTrue(child.timeout().compareTo(
                Duration.ofMillis(180)) <= 0);
    }
}
```

This test only proves upper bounds at invocation time, not transport or callee timing. Propagation tests need a mock server capturing received `X-Request-Deadline` headers and asserting **child deadlines are never later than parent deadlines**, even when B runs after A.

### 10.2. Integration tests with mock upstreams and gateway

| Scenario | Setup | What to verify |
|---|---|---|
| Fast inventory, slow pricing | Mock inventory 50 ms, pricing delays past cap | API ends within deadline/margin; times out right dependency |
| Two slow sequential dependencies | Inventory consumes most of budget | Pricing does not receive a fresh long budget |
| Client-spoofed header | Client sends far-future `X-Request-Deadline` via public gateway | Gateway overwrites; backend sees policy deadline only |
| Long gateway queue | Gateway holds request before forwarding | Backend sees reduced remaining; never resets on service entry |
| Upstream ignores deadline | Fake service sleeps past deadline | Caller times out, does not leak threads/connections; records metric |
| DNS/connect timeout | Slow connection setup, no response | Bounded by attempt cap; classified as connect failure |
| Trickle HTTP response | Upstream sends bytes very slowly | Total duration still bounded by real policy, not idle-read only |
| Retry storm | Simulate 5xx/timeouts with high concurrency | Attempts/backoff bounded; downstream load does not multiply infinitely |
| Open circuit breaker | Repeated dependency failures | Fails fast; remaining budget not burned pointlessly |
| Client disconnect | Caller aborts mid-flight | Cancellation/resource release and background-job state measured |
| Side-effecting POST | Upstream commits then drops response | Idempotency key prevents duplicate transaction on retry |
| Async job | POST returns 202, worker picks up late | Worker checks job deadline independently, marks expired |
| Auth/tenant rejected | Bad JWT, missing scope, wrong tenant | API returns 401/403 before expensive downstream calls |

With MockWebServer/WireMock, record request counts, real timestamps, and deadline headers per attempt. For full-chain gateway tests, trace real paths; isolated controller tests miss gateway header stripping or overwriting.

### 10.3. Testing Spring Security and error contracts

`MockMvc` verifies authentication/authorization precedes downstream calls:

```java
// Illustrative in a project with Spring Security Test enabled,
// /v1/quotes/{sku} controller, and mocked QuoteService.
mockMvc.perform(get("/v1/quotes/SKU-42")
        .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_profile"))))
    .andExpect(status().isForbidden());

mockMvc.perform(get("/v1/quotes/SKU-42"))
    .andExpect(status().isUnauthorized());
```

`spring-security-test`'s `jwt()` builds a mock `Authentication`; it **does not validate real JWT signatures** or prove deadline propagation. Test resource-server JWTs with real signed fixtures (signature/issuer/audience/expiry) and test deadlines with mock upstreams and gateways. `503`/`504` responses must emit `application/problem+json` per contract if Problem Details is used, never leaking internal addresses or tokens.

## 11. Practice exercises

### Exercise 1 — Allocating a REST chain budget

A client requests `GET /v1/quotes/SKU-42` with a 1,000 ms budget at the gateway. Gateway takes 90 ms, `orders-api` auth + validation takes 60 ms; the API holds 100 ms to return the response. Inventory and pricing run sequentially with individual caps of 320 ms and 350 ms. Inventory actually takes 280 ms.

Compute: (a) remaining budget at the start of `orders-api` after auth; (b) usable time for downstream before calling inventory; (c) remaining budget and max timeout for pricing after inventory; (d) when the API refuses to call pricing.

*Check hints:* after gateway + auth, `1000 - 90 - 60 = 850 ms` remain; usable after 100 ms reserve is `750 ms`; inventory is capped at 320 ms and spends 280 ms; 570 ms remain, 470 ms usable, so pricing's effective cap is `min(470, 350) = 350 ms` (before extra scheduling guard). Fail fast if remaining fails to cover reserve plus minimum attempt time.

### Exercise 2 — Deadlines across three services

The gateway issues an absolute deadline header. `orders-api` has 600 ms remaining; `inventory-api` keeps a 100 ms response reserve with a 250 ms attempt cap. Inventory calls `stock-db-proxy` with a 150 ms local cap. Design the headers sent at each hop so no hop adds another 600 ms, and explain how to prevent clock skew from extending the deadline.

*Check hints:* orders grants child up to 250 ms and sends the matching child deadline timestamp; inventory takes `min(receivedRemaining, localCap)` minus reserve; DB proxy takes what remains. Use local monotonic clocks; cross-host absolute headers need time sync, skew margins, and excess-skew fail-safe policies.

### Exercise 3 — Debugging retry amplification

Gateway retries 2 times, `orders-api` retries 2 times, and `pricing-api` retries 3 times on the same 503; no layer shares deadlines, and each attempt times out at 700 ms. Compute maximum executions at pricing per initial request if “retry 2 times” means **2 extra attempts beyond the initial one**. Propose a fix and one detection metric.

*Check hints:* max attempts = `(1 + 2) × (1 + 2) × (1 + 3) = 36`, excluding client retries. Designate one retry owner, share a global deadline, add retry budgets, backoff/jitter, and stop when remaining is too small; monitor attempt counts and dependency RPS.

### Exercise 4 — Timeout after commit

A client creates a payment via `POST /v1/payments` with an 800 ms timeout. Upstream sometimes commits at 790 ms while the response arrives too late; the client gets 504 and retries with the same payload. Design the HTTP/idempotency contract and status verification so the customer is never charged twice.

*Check hints:* bind idempotency keys to tenant/caller + request fingerprint, persisting key and result atomically with business execution; identical keys return stored result/status without creating a new charge. When uncertain, return or query a transaction status resource instead of creating anew; separate observed timeouts from commit state.

### Exercise 5 — Java/Spring implementation and tests

Starting from `DeadlineBudget` and `QuoteService` in Section 6, add a third dependency and write fake-clock unit tests. Write a MockWebServer integration test where call A takes 200 ms and call B times out, capturing `X-Request-Deadline` on each request. Verify upstream timeouts map to `504` and no further calls start when budget nears 0.

*Success criteria:* budget never grows across calls, child caps apply, queue time is deducted, response reserve is kept, timeout/error bodies are stable, and raw exceptions never leak to clients. Tests should count **actual HTTP requests sent** to verify no unintended retries occurred.

### Exercise 6 — SLOs, parallelism, and bulkheads

Independent inventory and pricing sources have p95s of 180 ms and 230 ms, occasionally spiking to 1 second. `orders-api` has a 700 ms deadline. Compare sequential vs. parallel execution, and propose per-attempt caps, response reserve, concurrency caps, and single-branch failure handling.

*Check hints:* parallelism reduces the critical path while raising concurrency/connection consumption. You cannot sum two p95s to claim overall p95; measure the real distribution. Degrade/fallback only per business policy; both branches share the same parent budget rather than each getting a separate 700 ms deadline.

## 12. Production readiness checklist

| Area | Mandatory question |
|---|---|
| API contract | Which endpoints are sync vs. `202` jobs? Are client timeouts/retries/idempotency documented in OpenAPI? |
| End-to-end | Is the deadline set at ingress, propagated to every dependency, and never reset at new hops? |
| Trust | Does the gateway strip/overwrite public deadline headers? Is internal transport protected by caller auth and mTLS/network policy? |
| Clocks | Are local intervals measured monotonically? Are time sync, skew margins, and skew-fault tests in place for absolute timestamps? |
| Resources | Are queues, thread/connection pools, DBs, HTTP transports, and body parsing all bounded by remaining budget? |
| Retries | Are max attempts, backoff/jitter, minimum budget, and retry ownership enforced? Are mutations blocked from retrying without idempotency? |
| Cancellation | Do client aborts/expired deadlines shed extra work? Are caller timeouts distinguished from upstream commits? |
| Resilience | Do circuit breakers, bulkheads, quotas/rate limits, and cache fallbacks follow consistent policies? |
| HTTP errors | Are 408, 429, 502, 503, 504, and 202 assigned by actual role without leaking internals? |
| Security | Are JWT issuer/audience/signature/scopes and tenant/resource permissions checked before expensive downstreams? |
| Tests | Do you have fake-clock unit tests, plus integration tests for header propagation, slow upstreams, retry storms, aborts, and idempotency? |
| Operations | Do you have p95/p99 SLOs, remaining-budget/queue/retry metrics, tracing, and a 504/503 runbook? |

## 13. References

- **RFC 9110 — HTTP Semantics:** meanings of `408 Request Timeout`, `429 Too Many Requests`, `502 Bad Gateway`, `503 Service Unavailable`, `504 Gateway Timeout`, `Retry-After`, and `202 Accepted`.
- **RFC 9457 — Problem Details for HTTP APIs:** structured `application/problem+json` error responses.
- **RFC 9111 — HTTP Caching:** caching, `Cache-Control`, and response freshness for stored-data fallbacks.
- **gRPC documentation — Deadlines / Timeouts:** deadline propagation and `grpc-timeout` for gRPC RPCs; does not apply automatically to REST HTTP.
- **Java 17+ API — `java.time.Duration`, `Instant`, `System.nanoTime`, `java.net.http.HttpClient`/`HttpRequest.timeout`:** local time tracking and HTTP request bounding.
- **Spring Framework / Spring WebFlux Reference:** `WebClient`, cancellation, and reactive request/response management.
- **Resilience4j documentation — Retry, TimeLimiter, CircuitBreaker, Bulkhead:** resilience patterns; decorator ordering changes total timeout scope.
- **OpenTelemetry Specifications — Tracing and Context Propagation:** connecting distributed spans and observing latency; trace context does not replace deadline contracts.

The core principle is **every request has one end-to-end deadline; each hop may use only the remaining time, subject to its own cap and reserve**. HTTP client, retry, DB, and gateway timeouts must all honor this limit. Combining deadline propagation, cancellation, idempotency, authorization, and per-phase observability cuts wasted work early and prevents cascading failures when dependencies slow down.
