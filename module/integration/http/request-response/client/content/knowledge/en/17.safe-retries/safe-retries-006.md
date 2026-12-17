# Exponential Backoff, Jitter, and Attempt Limits

An HTTP client calling the Inventory API receives `503 Service Unavailable`. If every application instance retries **immediately**, they can overload downstream even further. If every instance waits exactly 1 second before retrying, requests can form a **synchronized traffic spike**. If retries continue too many times, users wait past their deadline, connection pools fill up, and the system amplifies failures.

That is why a **safe retry** policy usually combines three components: **exponential backoff** (progressively increasing wait times), **jitter** (randomizing retry timing), and **attempt limits** (no infinite looping). Yet these three components are only useful once you know **which requests are allowed to retry**, **which errors are potentially transient**, and **how much time/load budget remains**.

This lesson belongs to the **Safe Retries** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module. The context is designing reliable HTTP clients from URIs, headers, methods, and responses to authentication, timeouts, connection management, observability, and testing abnormal network conditions on **Java 21**, **JDK HttpClient**, **Spring Framework 6.1 / Spring Boot 3.3**, **RestClient/WebClient**, Apache HttpClient 5, and Spring Cloud OpenFeign.

## 1. Retry is not the default for every error

A request can fail in very different ways:

| First call outcome | Example | Is retry appropriate? | Conditions to consider |
|---|---|---|---|
| HTTP `429 Too Many Requests` | Rate limited | Possibly | API contract, `Retry-After`, quota, and deadline |
| HTTP `503 Service Unavailable` | Upstream overloaded/maintenance | Possibly | Backoff, `Retry-After`, is budget left? |
| HTTP `502 Bad Gateway`/`504 Gateway Timeout` | Gateway reports upstream failure | Possibly for GET | Transient cause and method/idempotency |
| HTTP `408 Request Timeout` | Server sent status 408 | Possibly | Must check whether request was already processed and contract |
| HTTP `400`/`415`/`422` | Invalid request/schema/media type | Usually **no** | Fix request/contract instead of retrying as-is |
| HTTP `401` | Invalid/expired token | Do not retry blindly | May perform controlled one-time token refresh per policy |
| HTTP `403` | Insufficient permissions | Usually no | Fix permissions/scope/audience |
| HTTP `404` | Resource not found | Usually no | Unless contract explicitly defines eventual consistency |
| DNS/TLS/certificate error | Bad DNS/truststore/hostname | Usually do not retry repeatedly | Distinguish long-lived config errors from fleeting incidents |
| Connect timeout/reset before sending | Transport error | Possibly for GET | Classify phase and network cause properly |
| Response timeout after `POST` | No response received | **Do not auto-retry** | Server may already have executed side effect |
| JSON parse/schema error | HTTP `200` with corrupted data | Usually no | Must fix data/decoder/contract |

**Never write `catch (Exception e) { retry(); }`.** The first question must be **"is this failure likely to resolve shortly and is re-executing it safe?"**

Specifically, **HTTP `504` is a status sent by a gateway**, whereas local connect/response timeouts are client-side exceptions that may **have no HTTP status**. Classification policies and metrics must preserve this distinction.

## 2. Three layers of limits to combine

Safe retries are not governed by a single `retryCount` variable.

1. **Eligibility:** HTTP method, operation, status/exception, idempotency key, security, and upstream contract.
2. **Scheduling:** base delay, exponential growth, backoff cap, jitter, `Retry-After`.
3. **Budget:** max attempts, max elapsed time/business deadline, total allowed retry requests, connection pool, and concurrency.

```mermaid
flowchart TD
    A["Send current attempt"] --> B{"Succeeded per contract?"}
    B -->|"Yes"| C["Return result, validate body"]
    B -->|"No"| D{"Error retryable and operation safe?"}
    D -->|"No"| E["Return classified error"]
    D -->|"Yes"| F{"maxAttempts / deadline / retry budget exhausted?"}
    F -->|"Yes"| E
    F -->|"No"| G["Determine Retry-After if present"]
    G --> H["Compute capped exponential backoff + jitter"]
    H --> I{"Enough time to wait and run new attempt?"}
    I -->|"No"| E
    I -->|"Yes"| J["Wait without blocking event loop"]
    J --> A
```

The key point is that **every loop must have a stopping condition**. A request must never wait indefinitely just because backoff is growing.

## 3. How does exponential backoff work?

Linear backoff might wait 200 ms, 400 ms, 600 ms. Fixed backoff might wait 200 ms every time. **Exponential backoff** typically grows exponentially:

\[
d_k = \min\left(d_{\max},\ d_0 \times 2^{k-1}\right)
\]

Where:

- \(k = 1,2,\ldots,R\) is the **\(k\)-th retry**, excluding the initial attempt.
- \(d_0\) is the base delay before the first retry.
- \(d_{\max}\) is the maximum delay (*backoff cap*).
- \(R\) is the number of **additional** retries, equal to `maxAttempts - 1`.

Example choosing `baseDelay = 200 ms`, `maxBackoff = 2,000 ms`:

| Retry index k | Delay without jitter | Calculation |
|---|---:|---|
| 1 | 200 ms | min(2000, 200 × 1) |
| 2 | 400 ms | min(2000, 200 × 2) |
| 3 | 800 ms | min(2000, 200 × 4) |
| 4 | 1,600 ms | min(2000, 200 × 8) |
| 5 | 2,000 ms | min(2000, 200 × 16) |
| 6 | 2,000 ms | Cap reached |

**Backoff cap is not max attempts.** The cap only stops the delay from growing further; without max attempts or a deadline, the client could still retry forever at 2-second intervals.

### Example with three attempts

With `maxAttempts = 3`:

```text
T = 0 ms    Attempt #1
                └─ transient failure
T = 200 ms  Attempt #2 (after retry delay #1)
                └─ transient failure
T = 600 ms  Attempt #3 (after retry delay #2 = 400 ms)
                └─ if still failing → STOP
```

The diagram omits the execution time of each HTTP attempt to illustrate delays. In practice, total time includes queueing, connecting, sending/receiving, decoding, delays, and scheduling overhead.

Formula for total unjittered delay across \(R\) retries, **before hitting the cap**:

\[
D_R = d_0(2^R-1)
\]

If `base=200 ms` and `R=2`, total delay is 600 ms. This is **not total business duration**, because it excludes request durations.

## 4. Why is jitter needed?

Suppose 1,000 instances call the same API right when upstream has an incident. All receive `503` almost simultaneously.

If every instance waits **exactly 200 ms**, all resend around `T+200ms`. When that fails again, all retry at `T+600ms`, then `T+1,400ms`. Load arrives in **synchronized spikes**.

```text
Without jitter:          With jitter:
T+200  ████████████      T+  8  ██
                         T+ 35  █
                         T+ 70  ███
                         T+114  ██
                         T+183  ████
T+600  ████████████      Subsequent retries continue spreading out
```

**Jitter** picks a random delay so instances **do not wake up together**. It reduces the likelihood of a *thundering herd* and lowers contention downstream.

Jitter **does not increase server throughput** and does not replace rate limits or bulkheads. If clients collectively send too many requests, you must reduce request volume/cap retries; spreading out timing is only a supporting mechanism.

## 5. Three common jitter variants

Let \(d_k\) be the capped exponential delay before the \(k\)-th retry.

### 5.1. Full jitter

Uniform random selection:

\[
D_k \sim U(0,d_k)
\]

For example, when \(d_k=800\text{ ms}\), the delay can be any value between 0 and 800 ms.

| Property | Characteristic |
|---|---|
| Range | [0, d_k] |
| Theoretical mean | \(d_k/2\) |
| Advantage | Broadly spreads retry times, reduces synchronization |
| Note | Can sample delays near 0; max attempts/deadline/quota remain mandatory |

Full jitter is widely used for its simplicity and suits distributed workloads. If upstream mandates a minimum wait such as `Retry-After`, **never let full jitter make the client retry earlier than the server specified**.

### 5.2. Equal jitter

Choose:

\[
D_k = \frac{d_k}{2} + U\left(0,\frac{d_k}{2}\right)
\]

For example, when \(d_k=800\text{ ms}\), delay ranges from 400–800 ms, with mean 600 ms.

| Property | Characteristic |
|---|---|
| Range | [d_k/2, d_k] |
| Theoretical mean | \(3d_k/4\) |
| Advantage | Avoids delays very close to 0 |
| Trade-off | Retries cluster in the second half of the window |

Equal jitter fits when a policy wants a **guaranteed minimum wait per the backoff schedule** while still avoiding complete instance synchronization.

### 5.3. Decorrelated jitter

A common variant tracks the **previous actual delay**:

\[
D_k = \min(d_{\max}, U(d_0, 3D_{k-1}))
\]

with an appropriate initial state such as \(D_0 = d_0\). This is not the same deterministic exponential backoff curve; it produces a random sequence depending on the prior delay, fluctuating over time.

Advantage: spreads retry timestamps and can be responsive under certain conditions. Note: state must be stored **per retry sequence**; never make `previousDelay` a shared mutable field across all requests.

### Comparison table before cap is reached

| Type | Delay range when d_k = 800 ms | Characteristics |
|---|---|---|
| No jitter | Exactly 800 ms | Prone to retry herd |
| Full jitter | 0–800 ms | Widest spread across window |
| Equal jitter | 400–800 ms | Preserves a delay floor |
| Decorrelated jitter | Depends on prior delay and base/cap | Stateful per sequence |

No single variant is optimal in every case; what matters is choosing **deliberately and consistently per service** and measuring behavior under load. For most learning examples, **capped exponential backoff + full jitter + max attempts + deadline** is a clear starting point.

## 6. Max attempts vs. max retries: a dangerous off-by-one error

Two configuration names are frequently confused:

- **`maxAttempts = 3`:** at most **3 total HTTP calls** = 1 initial + 2 retries.
- **`maxRetries = 3`:** at most **3 retries** after the initial call = at most 4 HTTP calls.

| Configuration | Attempt #1 | Retry #1 | Retry #2 | Retry #3 | Max total |
|---|---|---|---|---|---:|
| maxAttempts=1 | Yes | No | No | No | 1 |
| maxAttempts=3 | Yes | Yes | Yes | No | 3 |
| maxRetries=2 | Yes | Yes | Yes | No | 3 |
| maxRetries=3 | Yes | Yes | Yes | Yes | 4 |

**Do not copy the number `3` across libraries without checking its semantics.** In Reactor `Retry.backoff(maxAttempts, minBackoff)`, the parameter means **number of allowed retries**, whereas other resilience configs count **total attempts**. At the business level, define a uniform convention: `maxAttempts` includes the first attempt, and translate accurately when mapping to each library.

### Stopping conditions after an error

Before scheduling a new retry, check:

1. Has the current attempt reached `maxAttempts`?
2. Is the error within the classifier's retryable set?
3. Is the operation safe/idempotent per contract?
4. If `Retry-After` is present, how long does it require waiting?
5. Does enough deadline remain for the delay and a new attempt?
6. Does the service/tenant retry budget have quota remaining?
7. Has the caller cancelled the request or has the circuit breaker opened?

If **any mandatory condition is not met**, return the appropriate error instead of delaying and continuing.

## 7. Do not confuse safe with idempotent

According to HTTP semantics:

- **Safe methods** (typically GET/HEAD) are for reading and do not request business state changes on the server. The server may still record logs/metrics.
- **Idempotent methods** (GET/HEAD/PUT/DELETE per standard semantics) mean: resending **the same request** has the same intended effect as sending it once, even if responses/statuses differ.
- **POST** is not idempotent by default; a `POST /payments` command can create a new transaction if resent.

These properties must also be backed by the **actual API contract**. A poorly designed GET endpoint with side effects does not become safe merely because its method is named GET.

| Operation | Starting retry policy |
|---|---|
| `GET /v1/stock?sku=...` | Can retry transient errors, with deadline |
| `HEAD /health` | Can retry, though health checks should usually fail fast |
| `PUT /resource/{id}` | Consider retrying if body is desired state and contract is idempotent |
| `DELETE /resource/{id}` | Consider contract when first call deletes and next returns 404 |
| `PATCH /resource/{id}` | Not by default; depends on patch semantics and concurrency preconditions |
| `POST /v1/payments` | Retry only with reliable idempotency guarantees/reconciliation |

For `POST /payments`, a response timeout does not tell whether the server already charged the account. Retrying with a new key can create a second transaction. If the partner supports `Idempotency-Key`, that key must **remain unchanged for one payment intent across all attempts**, and retention/scope/result replay must follow the partner's API documentation.

### Retrying does not make an invalid request valid

Before retrying, never silently change `URI`, request body, auth audience, tenant, or idempotency key. If the first send used the wrong `Content-Type` or JSON body, retrying with a different payload is **a new request** that must be treated as a business/contract change, not "retrying the same thing."

## 8. Retry-After: honoring signals from the server

HTTP has the `Retry-After` header that servers/gateways can send, especially in `429` and `503` responses. It typically takes one of two forms:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
```

Or:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Fri, 11 Dec 2026 03:30:00 GMT
```

Meaning:

- **Delta-seconds:** non-negative number of seconds to wait.
- **HTTP-date:** GMT/RFC HTTP-date timestamp before which the client should not retry.
- Header may be absent, malformed, excessively long, or incompatible with the deadline.

**Do not interpret `Retry-After: 5` as 5 milliseconds.** And do not turn an HTTP-date into a local-timezone timestamp without parsing properly per spec.

### Combining Retry-After with jittered backoff

Suppose:

- Full jitter computes 350 ms.
- Server sends `Retry-After: 3` (3,000 ms).
- Deadline has 2,000 ms left.

Wrong approach: sleep 350 ms and retry, violating the server's throttling signal.

Right approach: recognize **Retry-After cannot be satisfied within the deadline**, so **do not retry** (return a classifiable rate-limited/service-unavailable error and let upper layers decide).

When sufficient deadline exists, a conservative policy is:

\[
d_{\text{effective}}=\max(d_{\text{jitter}},d_{\text{Retry-After}})
\]

However, caps must also be defined:

- Backoff cap bounds **client-chosen** delays.
- Never **truncate `Retry-After`** below what the server instructed.
- If `Retry-After` exceeds the maximum wait the application accepts, **stop retrying** rather than sleeping partially and trying early.
- You may add a **small extra positive jitter after the Retry-After timestamp** to prevent thousands of clients from waking up at the exact same instant, provided it fits within the deadline.

If the server omits `Retry-After`, use internal jitter/backoff. If the header is syntactically invalid, record it cleanly and apply a policy fallback rather than crashing on parse or waiting forever.

### Java 21 parser sample for Retry-After

The snippet below supports both delta-seconds and HTTP-date, returning a non-negative delay. Production policies should cap excessively large values before converting to nanoseconds or scheduling.

```java
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Optional;

public final class RetryAfterParser {
    private RetryAfterParser() {}

    public static Optional<Duration> parse(
            String raw, Instant now) {
        if (raw == null || raw.isBlank()) {
            return Optional.empty();
        }

        String value = raw.trim();

        try {
            long seconds = Long.parseLong(value);
            if (seconds < 0) {
                return Optional.empty();
            }
            return Optional.of(Duration.ofSeconds(seconds));
        } catch (NumberFormatException ignored) {
            // Could be an HTTP-date, continue parsing.
        }

        try {
            Instant retryAt = ZonedDateTime.parse(
                    value, DateTimeFormatter.RFC_1123_DATE_TIME)
                    .toInstant();
            Duration remaining = Duration.between(now, retryAt);
            return Optional.of(
                    remaining.isNegative() ? Duration.ZERO : remaining);
        } catch (DateTimeParseException | ArithmeticException ex) {
            return Optional.empty();
        }
    }
}
```

Passing `now` allows deterministic testing with a fixed clock. For HTTP-date, clock skew between client and server can affect the delay; monitor clock synchronization and never promise exact precision when clocks drift.

**Note:** in standard HTTP APIs, older date variants exist prior to RFC-1123; the sample parser only supports the common format handled by Java's `RFC_1123_DATE_TIME`. If full HTTP-date compliance across all allowed legacy variants is required, use an RFC-compliant parser and test various date formats/invalid inputs.

## 9. Retry budget and business deadline

Max attempts protect **a single HTTP call**, but if tens of thousands of users retry simultaneously, total load remains huge. You also need:

- **Operation deadline:** overall time limit for the entire business action.
- **Global retry budget:** limits the ratio/count of retries over a time window for a service/downstream.
- **Concurrency limit or bulkhead:** protects connection pools and upstream.
- **Rate limit/quota:** bounds total request rate.
- **Circuit breaker:** stops trying when downstream fails continuously per policy.

### Timing calculation example

An ordering flow has a 1,500 ms deadline:

| Component | Illustrative duration |
|---|---:|
| First Inventory GET | 450 ms |
| First backoff jitter | 180 ms |
| Second Inventory GET | 500 ms |
| Parse + validate DTO | 80 ms |
| Total elapsed | 1,210 ms |
| Remaining for other work | **290 ms** |

If the next retry needs a 400 ms wait, **do not schedule it** because the deadline would expire before the attempt even starts.

Never reset the deadline to 1,500 ms on each attempt. Use a **monotonic clock** like `System.nanoTime()` to measure elapsed/remaining time, preventing wall-clock jumps from distorting deadlines. When receiving an HTTP-date `Retry-After`, use the wall clock to parse the target instant, convert it into a relative duration, and check against the monotonic deadline.

### System-wide retry budget

Suppose upstream receives 1,000 requests/second. A retry policy allowing up to 3 attempts can push up to 2,000 extra retries/second during widespread failures: total requests can hit **3,000/second**, triple the initial load.

A retry budget, for example, permits **at most a small percentage of retries relative to primary traffic** within a sliding window or token bucket. When exhausted, fail fast cleanly instead of piling on load. The actual percentage must be chosen based on capacity and partner agreements.

**A system-wide retry budget differs from per-request `maxAttempts`.** Both are needed.

## 10. Jitter must be sampled per retry sequence and per attempt

Do not use a weak PRNG or **compute one random delay once and reuse it for every request**. The goal is to desynchronize clients and attempts.

Java 21 example computing capped exponential delay and full jitter:

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class BackoffPolicy {
    private final long baseMillis;
    private final long capMillis;

    public BackoffPolicy(long baseMillis, long capMillis) {
        if (baseMillis <= 0 || capMillis < baseMillis) {
            throw new IllegalArgumentException("Invalid backoff bounds");
        }
        this.baseMillis = baseMillis;
        this.capMillis = capMillis;
    }

    // retryNumber=1 is the first retry, NOT attempt #1.
    public Duration fullJitter(int retryNumber) {
        if (retryNumber < 1) {
            throw new IllegalArgumentException(
                    "retryNumber must be >= 1");
        }

        long nominal = baseMillis;

        // Safely double until reaching cap, avoiding overflow.
        for (int i = 1; i < retryNumber && nominal < capMillis; i++) {
            nominal = nominal > capMillis / 2
                    ? capMillis
                    : Math.min(capMillis, nominal * 2);
        }

        // Range [0, nominal], where capMillis must be configured
        // below Long.MAX_VALUE so nominal+1 does not overflow.
        long sampled = ThreadLocalRandom.current()
                .nextLong(nominal + 1);

        return Duration.ofMillis(sampled);
    }
}
```

Example:

```java
BackoffPolicy backoff = new BackoffPolicy(200, 2_000);

Duration retry1 = backoff.fullJitter(1); // 0..200 ms
Duration retry2 = backoff.fullJitter(2); // 0..400 ms
Duration retry3 = backoff.fullJitter(3); // 0..800 ms
```

The `capMillis < Long.MAX_VALUE` bound should be **validated right in the constructor** in production code. The snippet mainly demonstrates **avoiding direct `2^n` multiplication** for large `n` and distinguishing retry number from attempt number.

**Security note:** a standard PRNG is fine for load-spreading jitter; **never use jitter values as tokens, security keys, or idempotency keys**. Security values require dedicated cryptographic randomness/designs.

### Why avoid unchecked Math.pow?

An error-prone approach:

```java
// Avoid if retryCount is unbounded and lacks overflow checks:
long delay = (long) (baseMillis * Math.pow(2, retryCount));
```

Large exponents overflow or lose precision. With small retry counts you might miss the bug, so dynamically configured libraries should use **saturating multiplication** or cap before multiplying.

## 11. Java 21 JDK HttpClient example: bounding attempts and deadline

The snippet below illustrates a synchronous client that only retries **inventory GET** when the HTTP status is `429`, `502`, `503`, or `504`. It uses:

- 3 attempts max (2 retries).
- Full jitter with base 200 ms and cap 2,000 ms.
- 3-second operation deadline via `System.nanoTime()`.
- Request-level timeout bounded by remaining time.
- `Retry-After` (if present) treated as the minimum wait threshold; stops if insufficient deadline remains.
- Does not blindly retry every `IOException`.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.time.Instant;
import java.util.Optional;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public final class RetryingInventoryClient {
    private static final int MAX_ATTEMPTS = 3;
    private static final long BASE_DELAY_MS = 200;
    private static final long MAX_BACKOFF_MS = 2_000;
    private static final long SAFETY_MARGIN_NS =
            TimeUnit.MILLISECONDS.toNanos(10);

    private final HttpClient http;

    public RetryingInventoryClient(HttpClient http) {
        this.http = http;
    }

    public String getStock() throws IOException, InterruptedException {
        long deadline = System.nanoTime()
                + Duration.ofSeconds(3).toNanos();

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            long remaining = deadline - System.nanoTime();
            if (remaining <= SAFETY_MARGIN_NS) {
                throw new IOException("Inventory deadline exhausted");
            }

            HttpRequest request = HttpRequest.newBuilder(
                    URI.create(
                        "https://inventory.example.com/v1/stock?sku=A1"))
                    .timeout(Duration.ofNanos(Math.min(
                            remaining,
                            Duration.ofMillis(900).toNanos())))
                    .header("Accept", "application/json")
                    .GET()
                    .build();

            try {
                HttpResponse<String> response = http.send(
                        request, HttpResponse.BodyHandlers.ofString());

                int status = response.statusCode();
                if (status >= 200 && status < 300) {
                    // Production: validate Content-Type, body size, and DTO.
                    return response.body();
                }

                if (!isRetryableStatus(status)
                        || attempt == MAX_ATTEMPTS) {
                    throw new IOException(
                            "Inventory HTTP status " + status);
                }

                Optional<Duration> serverDelay =
                        response.headers().firstValue("Retry-After")
                                .flatMap(raw -> RetryAfterParser.parse(
                                        raw, Instant.now()));

                waitBeforeRetry(attempt, serverDelay, deadline);
            } catch (HttpTimeoutException ex) {
                if (attempt == MAX_ATTEMPTS) {
                    throw ex;
                }
                waitBeforeRetry(attempt, Optional.empty(), deadline);
            }
        }

        throw new IOException("Inventory attempts exhausted");
    }

    private static boolean isRetryableStatus(int status) {
        return status == 429 || status == 502
                || status == 503 || status == 504;
    }

    private static void waitBeforeRetry(
            int attempt,
            Optional<Duration> serverDelay,
            long deadline) throws IOException, InterruptedException {

        long nominal = BASE_DELAY_MS;
        for (int k = 1; k < attempt; k++) {
            nominal = Math.min(MAX_BACKOFF_MS, nominal * 2);
        }

        long jitterMillis = ThreadLocalRandom.current()
                .nextLong(nominal + 1);

        long waitNanos = Duration.ofMillis(jitterMillis).toNanos();

        if (serverDelay.isPresent()) {
            long suggested;
            try {
                suggested = serverDelay.get().toNanos();
            } catch (ArithmeticException ex) {
                throw new IOException("Retry-After too large", ex);
            }
            waitNanos = Math.max(waitNanos, suggested);
        }

        long remaining = deadline - System.nanoTime();
        if (remaining <= waitNanos + SAFETY_MARGIN_NS) {
            throw new IOException(
                    "Not enough deadline for next retry");
        }

        TimeUnit.NANOSECONDS.sleep(waitNanos);
    }
}
```

This code also needs the `RetryAfterParser` class defined in section 8. This is a **retry structural example**, not a complete production resilience library:

- It uses a static URI; if accepting a dynamic SKU, build the URI using a URI builder/proper component encoding rather than raw string concatenation.
- Only retries specific statuses and `HttpTimeoutException` on **GET**. Other IOExceptions are thrown up for upper layers to classify; do not lump DNS/TLS/certificate failures into retries.
- When `InterruptedException` occurs, the caller at the task boundary must **restore the interrupt flag** and stop the operation; do not continue retrying.
- If `Retry-After` is valid but too large, the example **stops** instead of trying early.
- Response bodies via `BodyHandlers.ofString()` buffer in memory; production needs payload limits and schema checks.
- `IOException("HTTP status ...")` is a simple illustration; production should use an **exception type preserving status/headers/cause**, avoiding dropping HTTP metadata.
- Business deadline is checked before the attempt and before the delay, though scheduling/transport/callbacks do not guarantee nanosecond-exact precision.
- No global retry budget/circuit breaker is shown; those must be added at the policy layer.

### Handling InterruptedException properly at the caller

```java
try {
    String json = retryingInventoryClient.getStock();
    // Validate JSON and map DTO at gateway boundary.
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException(
            "Inventory call interrupted; no further retry", ex);
} catch (IOException ex) {
    throw new IllegalStateException(
            "Inventory request failed after policy checks", ex);
}
```

Never swallow interruption and keep sleeping/retrying. Java 21 virtual threads can make blocking I/O models better suited for certain workloads, yet **they do not eliminate connection pool limits, retry quotas, and deadlines**.

## 12. Spring WebClient: `Retry.backoff` and timeout placement

In Spring Framework 6.1 / Spring Boot 3.3 applications using Reactor, a WebClient `Mono` is typically a cold publisher: when subscribed and retried via resubscription, another HTTP exchange can execute.

Example **for GET only**:

```java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public final class InventoryReactiveGateway {
    private final WebClient client;

    public InventoryReactiveGateway(WebClient client) {
        this.client = client;
    }

    public Mono<Stock> getStock(String sku) {
        Retry retry = Retry.backoff(2, Duration.ofMillis(200))
                .maxBackoff(Duration.ofSeconds(2))
                .jitter(0.5)
                .filter(this::isRetryable)
                .onRetryExhaustedThrow(
                        (spec, signal) -> signal.failure());

        return client.get()
                .uri("/v1/stock?sku={sku}", sku)
                .retrieve()
                .bodyToMono(Stock.class)
                .switchIfEmpty(Mono.error(
                        new IllegalStateException(
                            "Inventory response body missing")))
                .retryWhen(retry)
                .timeout(Duration.ofSeconds(3));
    }

    private boolean isRetryable(Throwable error) {
        if (error instanceof WebClientResponseException ex) {
            int code = ex.getStatusCode().value();
            return code == 429 || code == 502
                    || code == 503 || code == 504;
        }
        return false;
    }

    public record Stock(String sku, Integer available) {}
}
```

**Exact analysis:**

- `Retry.backoff(2, ...)` means **at most 2 retries after the initial attempt**, i.e., at most 3 HTTP attempts.
- `maxBackoff(2s)` caps the wait duration computed by Reactor's backoff policy.
- `jitter(0.5)` is a randomization factor **per Reactor RetryBackoffSpec semantics**, **not synonymous with the full jitter U(0,d) formula**. For exact full jitter, use a custom `Retry` scheduler or a library with that option.
- `filter(...)` only retries specific HTTP statuses; it does not retry JSON/schema errors or user cancellations.
- `timeout(3s)` is placed **outside** `retryWhen`, thus bounding the entire retry/backoff sequence from this operator onward.
- `switchIfEmpty` turns an empty-body response into an error, while `isRetryable` prevents retrying that contract error.

**This example does not yet handle `Retry-After`.** `Retry.backoff(...)` does not read `Retry-After` from `WebClientResponseException` and enforce HTTP wait thresholds by default. If downstream returns 429 with a required wait, you need a **custom retry companion/delay policy** or an appropriate admission/rate-limiting layer before retrying. If unhandled while the header requests a long wait, choose to stop retrying safely rather than sending early.

### Should timeout go before or after retry?

```java
// Separate timeout per attempt (can be retried if classifier permits).
Mono<Stock> perAttempt = fetchStock()
        .timeout(Duration.ofMillis(700))
        .retryWhen(retrySpec);

// Overall deadline for the whole chain including retries and backoff.
Mono<Stock> wholeOperation = fetchStock()
        .retryWhen(retrySpec)
        .timeout(Duration.ofSeconds(3));
```

`fetchStock()` and `retrySpec` are illustrative components defined elsewhere. Production can use both:

```java
Mono<Stock> bounded = fetchStock()
        .timeout(Duration.ofMillis(700))  // per attempt
        .retryWhen(retrySpec)
        .timeout(Duration.ofSeconds(3)); // whole operation
```

When placing multiple timeouts, clearly distinguish which error came from an attempt versus the overall deadline. **Never put a retry operator outside the overall deadline**, because an expired deadline would then trigger a new retry cycle.

### Do not block the event loop during backoff

In WebClient/Reactor, **never call `Thread.sleep()` inside `map`, `filter`, or `doOnError`** to wait out backoff. `Retry.backoff(...)` uses appropriate reactive scheduling; a custom retry policy should use non-blocking schedulers/operators like `Mono.delay(...)` to avoid blocking the Reactor Netty event loop.

## 13. Spring RestClient/RestTemplate: retries in the adapter/policy layer

`RestClient` and `RestTemplate` are Spring's synchronous HTTP clients; they do not decide which operations are safe to retry on their own. In Spring Boot 3.3 applications, you can use Resilience4j or a custom policy wrapper around the gateway.

A layered design:

```text
OrderService
    |
    v
InventoryGateway (contract, validation, retry eligibility)
    |
    v
Retry policy + deadline + bulkhead
    |
    v
RestClient / RestTemplate / HttpComponents request factory
    |
    v
Apache HttpClient 5 connection pool + connect/response timeouts
    |
    v
Inventory API
```

Example using a policy abstraction with an explicit contract:

```java
public interface RetryPolicy {
    <T> T execute(
            String operation,
            java.util.concurrent.Callable<T> action)
            throws Exception;
}

public final class InventoryGateway {
    private final org.springframework.web.client.RestClient client;
    private final RetryPolicy retryPolicy;

    public InventoryGateway(
            org.springframework.web.client.RestClient client,
            RetryPolicy retryPolicy) {
        this.client = client;
        this.retryPolicy = retryPolicy;
    }

    public Stock getStock(String sku) throws Exception {
        return retryPolicy.execute("inventory-get-stock", () -> {
            Stock result = client.get()
                    .uri("/v1/stock?sku={sku}", sku)
                    .retrieve()
                    .body(Stock.class);

            if (result == null || result.available() == null
                    || result.available() < 0) {
                throw new IllegalStateException(
                        "Invalid stock contract");
            }
            return result;
        });
    }

    public record Stock(String sku, Integer available) {}
}
```

`RetryPolicy` in the example **has no implementation yet**, highlighting that the policy must be explicitly designed/configured: `maxAttempts`, jitter, exception classifier, `Retry-After`, deadline, concurrency, and metrics. Do not treat this interface as a promise that "Spring automatically retries."

If using **Resilience4j Retry**, map configuration to your exact version's semantics. For example, many Resilience4j setups define `maxAttempts` **including the initial attempt**, and `waitDuration`/`IntervalFunction` defines delays. For randomized exponential backoff, use an appropriate interval function for your dependency/version, and verify:

- Does the library version support the exact jitter variant needed?
- Does the exception predicate distinguish `429`/`503` from `400`/TLS errors?
- Is `Retry-After` read from the HTTP response/exception and converted into the right delay?
- In what order are overall deadline, circuit breaker, and bulkhead applied?
- Is another retry layer like Feign Retryer or transport retry active underneath?

**Do not instantiate a new policy on every request** if it holds metrics/budgets; manage it as a singleton per downstream/operation, while keeping per-execution delay/counter state isolated.

## 14. Apache HttpClient 5 and JDK HttpClient do not know business idempotency

At the transport layer, a library may perform certain retries or follow-ups automatically under specific conditions. For instance, Apache HttpClient 5 supports execution-chain retry policies; OkHttp also has internal retry/recovery mechanisms in specific scenarios. JDK HttpClient has its own redirect and network-handling policies.

**Do not stack policies without inspecting transport defaults.** If the adapter retries 3 attempts and the transport automatically retries twice inside, actual exchanges can exceed the adapter's attempt metrics.

With Apache HC5 classic, check:

- Which retry strategy is enabled in the execution chain?
- Does it retry on statuses or I/O exceptions?
- Is the request body repeatable?
- Can retries happen after the body has already been sent?
- Are HTTP methods and server-side idempotency protected at the business layer?

Hence, **application attempts** and **wire-level HTTP exchanges** metrics can diverge. In production-like tests, count requests actually received by the mock server and compare against the defined policy.

### Spring Cloud OpenFeign

Spring Cloud OpenFeign 4.x supports `Retryer` and per-client configuration. In many versions of Spring Cloud OpenFeign, Spring defaults to `Retryer.NEVER_RETRY`, unlike Feign core's default. Do not assume OpenFeign automatically performs backoff simply because an interface has `@FeignClient`.

If OpenFeign needs retries, place the policy at a controlled layer. You can configure a dedicated `Retryer` for a specific client, but avoid simultaneously enabling retries at gateway/Resilience4j and HTTP transport without an overall budget.

### Retries affect the connection pool

Each retry can:

- Request another connection from the pool.
- Open a new TCP/TLS connection if reuse is not possible.
- Hold a leased connection for some duration.
- Increase pool-wait queue depth when many clients retry concurrently.

Backoff should **occur outside connection lease time** once the transport has returned a response/closed resources. Never hold `CloseableHttpResponse` or an HTTP body stream open during `Thread.sleep(backoff)`; otherwise other requests cannot acquire connections even when upstream is idle.

## 15. Mathematical bounds: time and load can escalate rapidly

### 15.1. Total attempts across multiple retry layers

If gateway, service, and HTTP client all retry:

```text
Gateway:         3 attempts
OrderService:    3 attempts per Gateway call
HTTP client:     3 attempts per service call
-----------------------------------------------
Worst-case max:  3 × 3 × 3 = 27 wire-level attempts
```

One user action can turn into 27 downstream requests. This is **retry amplification**. Choose a single layer to own the primary retry policy; other layers must not add retries unless total bounds are explicitly understood.

### 15.2. Exponential backoff does not replace per-attempt timeouts

Suppose `maxAttempts = 3`, `responseTimeout = 2s`, backoffs of 200 ms then 400 ms. Worst-case duration can reach:

\[
3 \times 2\text{ s} + 0.2\text{ s} + 0.4\text{ s}
= 6.6\text{ s}
\]

This excludes queue acquisition, connecting, JSON parsing, and backoff scheduler overhead. If the endpoint's SLA is 3 seconds, the policy above **is unsuitable**.

With full jitter, average wait time may be lower, yet **you must never use the expected average to guarantee worst-case deadlines**.

### 15.3. Backoff should reduce load, not prolong pointless outages

If downstream announces 10 minutes of maintenance in `Retry-After`, a synchronous HTTP flow with a 2-second deadline must not hold threads/sockets waiting. Return a classifiable error or offload to an **asynchronous workflow with a durable queue** if the business genuinely permits delayed processing. A synchronous API cannot "keep trying until it succeeds" while maintaining low latency.

## 16. Retry-After and rate limits in multi-tenant systems

Suppose the Inventory API has quotas:

- 200 requests/second for the entire service account.
- 20 requests/second per tenant.
- Returns `429` with `Retry-After: 2` when exceeded.

If one tenant is rate-limited and the entire service retries immediately, other tenants can be impacted. The policy must distinguish **quota scope**:

1. Server retry headers are signals that must be respected.
2. Local rate limiters/bulkheads should be keyed by the exact quota scope—either service account or tenant per contract.
3. Never use tokens or raw tenant IDs as high-cardinality or data-exposing metric labels.
4. Avoid retrying many concurrent requests at the exact same `Retry-After` timestamp if additional jitter can spread them.
5. If a user-facing deadline expires, do not queue indefinitely; return an appropriate response so the caller can retry later.

**Never assume `Retry-After` applies to every API or every 4xx.** Apply only according to response semantics and the contract.

## 17. Observing retries: measure attempts, not just final errors

A client can return a successful result after 3 attempts while still causing 3× load. If dashboards only measure successful calls at the service method, retry amplification stays hidden.

Metrics to track:

| Metric/attribute | Example | Purpose |
|---|---|---|
| `downstream.service` | `inventory` | Isolate partners |
| `operation` | `get-stock` | Isolate use cases |
| `retry.attempt` | 1,2,3 | Actual send count |
| `retry.count` | 0,1,2 | Additional retry count |
| `retry.reason` | `HTTP_503`, `HTTP_429`, `CONNECT_TIMEOUT` | Identify failure sources |
| `retry.delay_ms` | 210 | Verify backoff/jitter |
| `retry.suppressed.reason` | `deadline`, `max_attempts`, `budget`, `non_idempotent` | Why retrying stopped |
| `retry_after_ms` | 3000 | Track server signals |
| `http.client.duration` | p95/p99 | End-to-end call latency |
| `pool.pending/leased` | Per route | Detect connection pressure |
| `http.status_code` | 429/503 if present | Actual HTTP status, never fabricated |
| `outcome.certainty` | known/unknown | Critical for POST |

Know whether each metric is **per attempt** or **per original operation**. One 3-attempt operation may emit 3 HTTP spans but only 1 business span; miscounting distorts request volumes and error rates.

Never log bearer tokens, sensitive idempotency keys, payment bodies, or raw URIs containing user identifiers. Use endpoint templates and stable service names to avoid high cardinality.

### Retry success rate can be misleading

If 80% of requests succeed on the first try, 15% succeed after retries, and 5% fail, looking at `success=95%` alone seems great. Yet retries can drive huge p99 latency and cost increases; simultaneously measure:

- Percentage of requests needing retries.
- Mean/p95/p99 attempts per operation.
- Actual delays and timeout suppressions.
- Wire-level request counts hitting upstream.
- Whether final success arrived **before** or **after** the SLA deadline.

The goal is **overall system reliability**, not maximizing success percentages by trying endlessly.

## 18. Deterministic testing for backoff and jitter

Randomness complicates unit tests: asserting an exact random delay produces flaky tests. A better approach **decouples the algorithm from randomness and schedulers**.

Example abstraction:

```java
import java.time.Duration;

@FunctionalInterface
public interface RandomLong {
    long nextLongExclusive(long upperExclusive);
}

public final class FullJitterCalculator {
    private final long baseMs;
    private final long capMs;
    private final RandomLong random;

    public FullJitterCalculator(
            long baseMs, long capMs, RandomLong random) {
        if (baseMs <= 0 || capMs < baseMs
                || capMs == Long.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid config");
        }
        this.baseMs = baseMs;
        this.capMs = capMs;
        this.random = random;
    }

    public Duration delay(int retryNumber) {
        if (retryNumber <= 0) {
            throw new IllegalArgumentException("Invalid retry number");
        }

        long nominal = baseMs;
        for (int i = 1; i < retryNumber && nominal < capMs; i++) {
            nominal = nominal > capMs / 2
                    ? capMs
                    : Math.min(capMs, nominal * 2);
        }

        // [0, nominal] because upper bound is exclusive.
        return Duration.ofMillis(
                random.nextLongExclusive(nominal + 1));
    }
}
```

Unit test with deterministic randomness:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Duration;
import org.junit.jupiter.api.Test;

class FullJitterCalculatorTest {
    @Test
    void returnsValidDelayForRetryTwo() {
        RandomLong deterministic = upperExclusive -> 150L;
        FullJitterCalculator policy =
                new FullJitterCalculator(200, 2_000, deterministic);

        Duration delay = policy.delay(2); // nominal 400 ms

        assertEquals(Duration.ofMillis(150), delay);
    }

    @Test
    void honorsCapForLargeRetryIndex() {
        RandomLong maximum = bound -> bound - 1;
        FullJitterCalculator policy =
                new FullJitterCalculator(200, 2_000, maximum);

        assertEquals(
                Duration.ofMillis(2_000),
                policy.delay(100));
    }
}
```

With real randomness, assert the **invariant** `0 <= delay <= cappedExponentialDelay` over many samples rather than asserting a fixed random sequence. Statistical distribution tests, if needed, must fix seeds, sample sizes, and tolerances rather than relying on a single sample.

### Additional tests needed

- `retryNumber=0` must be rejected.
- Negative base/cap or cap smaller than base must be rejected.
- Very large retry numbers must not overflow.
- Equal jitter is never less than half the nominal delay.
- Decorrelated jitter maintains separate state per sequence.
- `maxAttempts=1` never invokes the retry scheduler.
- With `maxAttempts=3`, mock server observes at most 3 exchanges at the policy-owning layer.
- For 400/401/403/422 statuses, only one attempt unless governed by a special contract.
- If cancellation occurs during backoff, the scheduler stops the next attempt.

## 19. Testing Retry-After and deadlines without real sleeping

Instead of unit tests using `Thread.sleep(3000)`, inject:

- `Clock` for HTTP-date parsing.
- A monotonic time source or deadline evaluator.
- Fake `Sleeper/Scheduler` recording requested delays.
- Deterministic random generator.

Parser test matrix:

| Header | Current time `now` | Expected |
|---|---|---|
| `Retry-After: 5` | Any | 5-second delay |
| `Retry-After: 0` | Any | 0 delay, yet still obeys retry budget |
| Future HTTP-date | Fixed clock | Delay until specified timestamp |
| Past HTTP-date | Fixed clock | 0 delay |
| Negative delta-seconds | Any | Invalid header |
| Empty string, unparseable text | Any | Controlled fallback |
| Very large delta-seconds | Any | Stop retrying if over deadline/policy cap |
| `Retry-After` present, insufficient deadline | Short deadline | **Do not retry earlier than header** |

Deadline unit tests should verify the policy **never invokes the scheduler or a new HTTP attempt** when remaining time is insufficient, instead of sleeping until timeout and checking wall-clock elapsed time.

With Reactor, `StepVerifier.withVirtualTime(...)` can simulate time for retry/backoff pipelines when schedulers are created inside the supplier. However, **virtual time tests do not prove connection pool/TCP timeouts**; those require real integration tests.

## 20. Testing via HTTP mock servers and fault injection

A retry policy can be mathematically sound yet buggy when wired into a transport. Test actual server request counts, statuses, headers, bodies, and resource releases.

| Scenario | Mock/fault injection | Expected |
|---|---|---|
| `503` then `200` for GET | Two sequential responses | Exactly 2 HTTP attempts; successful result |
| `503` three times | Always 503 | Stops at maxAttempts=3 |
| `429 Retry-After: 2` | Mock 429 with header | No retry before 2 seconds per policy |
| `429 Retry-After: 30`, 3s deadline | Header exceeds deadline | No retry |
| `400` | Valid/invalid body | No retry |
| `401` | Invalid token | Do not retry blindly; separate bounded auth refresh |
| `502 text/html` | Gateway error body | Preserve HTTP status; do not parse into Stock DTO |
| `200` with invalid JSON | Invalid JSON | Decode/contract error; no retry |
| Server accepts then holds response | Response timeout | Classify local timeout, retry GET if policy allows |
| TCP connection refused | No listener | Classify connection error; do not treat as HTTP 503 |
| TLS certificate mismatch | HTTPS mock | Fail TLS; do not disable verification |
| Connection pool full | Hold leased connections | Pending/acquisition timeout, no retry storm |
| Cancel during backoff | Cancel future/subscription | No additional attempts |
| POST committed then response lost | Mock records transaction then cuts response | No duplicate transaction created |
| Two retry layers both enabled | Count wire requests | Detect amplification |
| Many clients hit 503 simultaneously | Load test with jitter | Retries do not synchronize into load spikes |
| Shutdown during backoff | Stop app | Scheduler/client resources released |

### Why doesn't a sleeping mock server test connect timeout?

A server accepting a TCP connection and sleeping before sending headers only tests **response/read timeouts**. Testing connect timeouts requires proxy/fault injection so **establishing a new connection** fails to complete. Pool acquisition timeouts require holding pool connections so new requests wait for a lease.

Confusing timeout phases can corrupt the retry classifier; e.g., aggressively retrying when the pool is exhausted grows the queue rather than opening connections faster.

## 21. When should you abandon retries and use another workflow?

Synchronous retries fit errors likely to resolve **within a short deadline** for operations safe to repeat. For long-lived or side-effecting work needing reconciliation, another model is usually needed.

Examples:

- A payment request was sent, and the client lost the response.
- A partner asks to wait 10 minutes via `Retry-After`.
- Sending invoices or syncing orders with hourly SLAs.
- A large batch that cannot finish inside a user HTTP request.
- An upstream with low quotas requiring scheduled load spreading.

In those cases, you can:

1. Persist the **business intent** with a durable operation ID/idempotency key.
2. Enqueue into a queue/job with its own retry policy, delayed scheduling, and dead-letter handling.
3. Check remote state before retrying a side-effecting operation.
4. Apply retry budgets, rate limits, and circuit breakers in the worker.
5. Expose a progress-query endpoint/callback notification for the caller rather than holding a synchronous HTTP connection open indefinitely.

This is not "retry until it succeeds regardless of cause." Unrecoverable errors like invalid schemas or credentials belong in error-remediation flows or appropriate terminal states.

## 22. Synthesis scenario: OrderService calling Inventory, Pricing, and Payment

Suppose a Spring Boot 3.3 application:

- `GET Inventory /stock`: critical, fast responses; can retry 503/429 within deadline.
- `GET Pricing /prices/{sku}`: can be slower; skip retries if budget runs low.
- `POST Payment /payments`: creates side effects; uses idempotency key and reconciliation.

```mermaid
flowchart TB
    A["OrderService, 1.5s deadline"] --> B["Inventory Gateway"]
    A --> C["Pricing Gateway"]
    A --> D["Payment Gateway"]
    B --> E["GET + bounded retry + jitter"]
    C --> F["GET + separate policy"]
    D --> G["POST + idempotency / reconciliation"]
    E --> H["HTTP transport / pool"]
    F --> H
    G --> I["Payment transport / TLS + pool"]
    H --> J["Inventory / Pricing APIs"]
    I --> K["Payment API"]
```

An illustrative policy for Inventory:

```yaml
integration:
  inventory:
    retry:
      max-attempts: 3
      base-delay: 200ms
      max-delay: 2s
      jitter: full
    deadline: 1200ms
    response-timeout: 700ms
```

**This is custom application-defined YAML**, not keys Spring Boot automatically binds into JDK HttpClient/RestClient/WebClient. You must bind via `@ConfigurationProperties`, validate, and map to your actual policy.

Each decision:

1. Max 3 attempts includes the initial attempt.
2. Full jitter spreads every retry across its window.
3. 1,200 ms deadline caps both tries and backoff; each attempt does not get an extra 1,200 ms.
4. Server `Retry-After` is respected; if wait exceeds deadline, stop retrying.
5. Retry only allowed statuses/causes on GET; do not retry decode/contract errors.
6. Payment uses a separate policy: post-send timeouts are unknown outcomes, never blindly retried.
7. Each client has suited connection pool/transport config, never holding leased connections during backoff.
8. Metrics track attempts and delays per service without leaking sensitive tokens/URIs.
9. Tests verify wire request counts, idempotency, deadlines, and resource cleanup.

### Why can a "successful" retry still be wrong?

If Inventory returns `503` first and `200` after 1.8 seconds when the ordering deadline is 1.5 seconds, HTTP succeeded, yet **the business still violated its SLA**. A good retry policy optimizes **reliability within budget constraints**, rather than forcing a 2xx response regardless of time.

## 23. Common mistakes and fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Retrying all exceptions | Retries unrecoverable schema, TLS, and auth errors | Use classifier by status/cause/operation |
| Retrying lost-response POST without idempotency | Duplicate transactions | Idempotency key + reconciliation |
| Not setting max attempts | Infinite loops, rising load | Cap total attempts |
| Having max attempts without a deadline | SLA broken by response timeouts + backoff | Total deadline via monotonic clock |
| Fixed backoff, no jitter | Thundering herd | Capped exponential + jitter |
| Unbounded growing backoff | Huge delays/overflow | Saturating cap and validated bounds |
| Reusing same random delay for all callers | Requests stay synchronized | Sample per retry attempt |
| Confusing maxRetries with maxAttempts | Off-by-one | Standardize naming and test wire counts |
| Ignoring Retry-After | Violates rate limits/quotas | Parse delta/date, never retry early |
| Clamping Retry-After below server hint | Sends before server permits | Stop retrying if budget is insufficient |
| Stacking retries across 3 layers | 27 wire attempts from one call | Single policy owner, shared total budget |
| Sleeping backoff on Reactor event loop | Blocks I/O | Non-blocking schedulers/operators |
| Keeping response stream open during backoff | Connection pool starvation | Read/close response before waiting |
| No service-wide retry cap | Large-scale retry storms | Token bucket/bulkhead/circuit breaker |
| Measuring only final success | Hides retry latency/cost | Measure per attempt and per operation |
| Testing jitter against a fixed delay | Flaky tests | Inject random/scheduler, assert invariants |
| Treating HTTP 504 as local timeout | Wrong error taxonomy | Preserve HTTP status when response exists |
| Assuming GET is always safe despite side effects | Business corruption | Verify actual contract |

## 24. Self-check questions

1. How does retrying differ from resending a request infinitely?
2. With `baseDelay=200ms`, `cap=2s`, what are the unjittered exponential delays for retries 1 through 5?
3. Why is a backoff cap needed even with exponential growth?
4. How do full jitter, equal jitter, and decorrelated jitter differ in formulas and distributions?
5. Why does full jitter reduce thundering herds without increasing server capacity?
6. Do `maxAttempts=3` and `maxRetries=3` allow the same number of HTTP attempts?
7. Why must a monotonic clock be used to manage business deadlines?
8. Why must you not reset a 1.5-second deadline on every attempt?
9. When the server sends `Retry-After: 5`, is that seconds or milliseconds?
10. When the server sends an HTTP-date, which timezone must it be parsed in?
11. If `Retry-After=3s` and 2s remain on the deadline, what must you do?
12. May you clamp `Retry-After` down to 1s to fit the backoff cap?
13. Does a payment POST timeout prove the server has not charged?
14. Why is keeping the same idempotency key across attempts important?
15. Why should 401, 403, and JSON schema errors usually not be retried as-is?
16. How does HTTP 504 differ from a local response timeout?
17. Why can retrying when the connection pool is exhausted worsen the situation?
18. A system with 3 layers, 3 attempts per layer, can produce how many wire requests?
19. How many total attempts does Reactor `Retry.backoff(2,...)` allow at most?
20. Why shouldn't Reactor's `jitter(0.5)` be mechanically called full jitter?
21. How does placing `timeout` before vs. after `retryWhen` change its scope?
22. Why doesn't `Retry.backoff` automatically honor every `Retry-After`?
23. Which components belong in a retry policy and which belong in transport?
24. Which test proves max attempts at the **HTTP wire level** instead of only in a mock policy?
25. How do you test jitter without depending on randomness?
26. Which metrics detect retry amplification and SLA breaches?
27. Why does a service-wide retry budget differ from a single call's max attempts?
28. When should an operation move to a durable queue/job instead of staying synchronous retry?
29. With a Payment API, how do you distinguish HTTP retries from status reconciliation?
30. In Spring Boot 3.3, does YAML `integration.inventory.retry.*` apply automatically without binding properties?

## 25. References and standards to consult during implementation

- **HTTP Semantics (RFC 9110):** safe/idempotent methods and the `Retry-After` header. [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110).
- **HTTP 429:** definition of `Too Many Requests` status and `Retry-After` usage. [RFC 6585](https://www.rfc-editor.org/rfc/rfc6585).
- **Java SE 21:** [HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html), [HttpRequest](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html), and `Duration`/`System.nanoTime()`.
- **Project Reactor:** [Retry API](https://projectreactor.io/docs/core/release/api/reactor/util/retry/Retry.html) and `RetryBackoffSpec`; note retry count and jitter semantics of your version.
- **Spring Framework 6.1:** [REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html), including RestClient/WebClient and error handling.
- **Resilience4j:** [Retry documentation](https://resilience4j.readme.io/docs/retry); check `maxAttempts`, interval functions, and exception predicates for your integrated version.

Links are concept/API lookup sources; cross-check your actual dependency management and upstream contracts before copying configurations.

**Remember:** **Exponential backoff** progressively lengthens delays between retries, **jitter** spreads timing to avoid synchronized retries, and **max attempts** prevent infinite loops. Yet a reliable HTTP client also needs **retry eligibility by method/status/exception, `Retry-After`, business deadlines, global retry budgets, concurrency limits, and idempotency**. For GET, retrying fleeting errors can improve reliability; for side-effecting POST, timeouts do not prove the server did not process the request. Ensure attempts and delays are measured properly, do not stack multi-layer policies, honor server signals, test with mocks/fault injection, and fail cleanly when budgets run out instead of trying forever.
