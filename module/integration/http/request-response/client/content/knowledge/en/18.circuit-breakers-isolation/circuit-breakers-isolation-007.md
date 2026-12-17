# Distinguishing Input Errors, Business Errors, and Circuit-Breaker-Counted Errors

Within the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, a reliable HTTP client must construct URIs, methods, headers, and bodies accurately; authenticate, read responses, set reasonable timeouts/retries, manage connections, and detect abnormal network conditions. A **circuit breaker** adds another layer of protection: when a target system shows signs of ill health, the client can **temporarily reject new calls** instead of piling load onto a failing dependency.

However, a circuit breaker is only trustworthy if **errors are classified properly**. A customer entering an invalid order ID, a nonexistent order, a payment declined by business rules, and an upstream returning HTTP 503 are **different kinds of outcomes**. If all of them count as "upstream failure," the breaker can trip open even while the target service runs normally. Conversely, if all HTTP 4xx/5xx responses are turned into "success" or arbitrarily ignored, the breaker may fail to detect a real outage.

This lesson belongs to the **Circuit Breakers and Isolation** chapter and focuses on **which errors belong in circuit breaker measurements, which must be excluded from metrics, and which should be handled as business outcomes**. Primary examples use Java 17+, Spring Framework 6.1+ (`RestClient`/`WebClient`), Resilience4j 2.x, JUnit 5, and Spring Test. Depending on Spring, Reactor, or Resilience4j versions, verify actual dependency APIs; partner URLs below are illustrative only.

> **Principle:** A circuit breaker measures **dependency availability**, not "how many user operations failed for any reason." Only feed calls inside the health boundary the breaker actually protects; classify by **cause, HTTP contract, failure phase, and error ownership**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **input errors** (caller validation/contract), **expected business errors**, **downstream availability failures**, and **local infrastructure errors**.
2. Identify errors that should fail **before** invoking the HTTP client or circuit breaker.
3. Evaluate HTTP statuses 400, 401, 403, 404, 408, 409, 412, 422, 429, 500, 502, 503, and 504 in context.
4. Understand why **failed**, **successful**, **ignored**, and **not permitted** carry distinct meanings in circuit breaker statistics.
5. Use Resilience4j's `recordException`, `ignoreException`, and `recordResult` for their intended purposes.
6. Explain `CLOSED → OPEN → HALF_OPEN`, sliding windows, minimum calls, failure rate, and slow-call rate.
7. Wrap the exact HTTP exchange with the breaker without letting validation, fallbacks, or retries distort numbers.
8. Compare error policies across Spring `RestClient`, `WebClient`, JDK HttpClient, and Feign/OpenFeign.
9. Write tests proving 404 is ignored, 503 counts as failure, invalid input issues no HTTP request, and OPEN rejects new requests.
10. Combine breakers with retries, bulkheads, rate limiters, deadlines, and observability to protect each upstream without masking business outcomes.

## 2. Four Outcome Categories That Must Stay Separate

Suppose an application calls a partner's `GET /v1/orders/{id}` and `POST /v1/payments`.

| Category | Example | Nature | Usually appropriate circuit breaker policy |
| --- | --- | --- | --- |
| **Input / caller error** | Blank ID, malformed ID, negative quantity, invalid JSON built by app | Client made an invalid request | **Keep out of breaker**; validate before calling |
| **Expected business outcome** | Order not found (404), out of stock (409/422), rule-based payment decline | Downstream processed normally and rendered a decision | **Do not count as availability failure**; ignore or express via result |
| **Downstream health failure** | HTTP 502/503/504, connection refused, response timeout, overly slow server | Service availability degraded | **Record as failure or slow call** per policy |
| **Caller infra/config error** | Client pool full, bad SSL truststore, breaker already OPEN, bulkhead rejected | Does not necessarily reflect unhealthy upstream | **Classify separately**; normally avoid blaming downstream breaker |

An `IllegalArgumentException`, an `HttpClientErrorException.NotFound`, and a `ResourceAccessException` can all cause a Java method to throw, yet **they carry completely different operational meanings**.

### 2.1. A User's "Error" Does Not Mean a Dependency "Outage"

For instance, a user enters `id="??"`. The application should reject immediately during validation. Even if it still sends HTTP and gets 400, that is a bad client request—it **does not indicate an Orders API outage**.

Or suppose a valid ID corresponds to no order. The server returns 404 per contract. The system may be completely healthy: the correct answer to "does this order exist?" is "no."

Now suppose the server returns 503 or refuses TCP connections. Those are meaningful signals regarding Orders upstream availability, though specific causes still need classification.

### 2.2. Look Beyond the Word "Exception"

~~~mermaid
flowchart TD
    A["App requests HTTP call"] --> B{"Valid input?"}
    B -- "No" --> C["Reject locally: bypass breaker"]
    B -- "Yes" --> D["Enter upstream circuit breaker"]
    D --> E{"Breaker permits?"}
    E -- "OPEN: reject" --> F["CallNotPermitted: no HTTP request"]
    E -- "Permitted" --> G["HTTP exchange"]
    G --> H{"What outcome?"}
    H -- "Valid 200/201" --> I["Record success"]
    H -- "Expected 404/409/422" --> J["Business outcome / ignore"]
    H -- "5xx / I-O / downstream timeout" --> K["Record failure"]
    H -- "429 / 401 / TLS / other" --> L["Classify by contract and owner"]
~~~

**Classification must sit at the right boundary.** If input validation throws **inside the supplier** wrapped by the circuit breaker, default settings can count it as a downstream failure. Validate before entering the breaker.

## 3. "Recorded Failure," "Success," "Ignored," and "Not Permitted" Differ

A circuit breaker is not a simple counter of all exceptions. In Resilience4j:

- **Recorded failure:** call was permitted by the breaker, and its result or exception matched the failure-recording policy.
- **Recorded success:** call was permitted and recorded as successful per policy.
- **Ignored exception:** exception type declared **not to contribute to the breaker's failure/success sample**.
- **Not permitted:** breaker is OPEN or out of HALF_OPEN trial permits, **rejecting before running the supplier**. This is not a new upstream HTTP failure.

### 3.1. Distinguish Ignore from Success

Suppose in an observed window:

- 2 calls received HTTP 200 and counted as **success**.
- 2 calls received HTTP 503 and counted as **failure**.
- 3 calls received HTTP 404 ("order not found") and were **ignored**.

The failure rate across **counted calls** is:

\[
\text{failureRate} = \frac{2}{2+2}\times100\% = 50\%
\]

Not:

\[
\frac{2}{2+2+3}\times100\% \approx 28.6\%
\]

Three ignored 404s **do not enlarge the denominator**. If instead you intentionally count them as success, the denominator grows to 7 and failure rate drops. If you accidentally count 404 as failure, failure rate jumps to `5/7`, tripping the breaker unfairly.

**This directly affects whether the breaker opens.** Decide whether 404 should count as "a healthy completed service call" in availability sampling or be excluded entirely. Either choice can be defensible, provided it is deliberate and tested.

### 3.2. Ignored Exceptions Still Reach the Caller

`ignoreException` **does not turn** an exception into a success DTO and **does not prevent the caller from receiving the error**. It governs only **how the breaker computes metrics**. The business layer can still catch 404 to return `Optional.empty()` or a meaningful domain error.

If 404 is converted into `Mono.empty()` **before passing through the breaker**, the breaker sees normal completion and typically records success, **never seeing the 404 to ignore**. Where error mapping sits matters enormously.

### 3.3. Minimum Calls Must Be Reached Before Evaluating Rates

A breaker configured with:

- `slidingWindowSize = 20`.
- `minimumNumberOfCalls = 10`.
- `failureRateThreshold = 50%`.

will **not open on the very first 1/1 failure**. It needs sufficient recorded calls per configuration. Once at least 10 eligible calls are sampled, 5/10 failures reaches 50% and can trip the breaker OPEN.

Ignored calls do not count as success samples to "offset" failures. A system with high business 404 rates and few availability-measurable calls must weigh minimum calls, traffic patterns, and sliding window duration carefully.

## 4. HTTP Status Classification Matrix by Contract

A status code carries explanatory value yet **lacks enough context to dictate one policy across every endpoint**.

| Status | Typical meaning | Record as availability failure? | Watch out for |
| --- | --- | --- | --- |
| `200/201` | Successful HTTP exchange | Usually success | Body might carry business error or invalid schema |
| `202` | Request accepted, not yet complete | Usually success at HTTP tier | Do not declare business task finished |
| `204` | No response body | Usually success | Do not attempt mandatory body decoding |
| `301/302/307/308` | Redirect | Not an outage by itself | Inspect `Location`, credentials, method/body, and policy |
| `400` | Bad request | Usually **ignore** | If client systematically sends bad data, fix contract/validation |
| `401` | Unauthenticated | Usually **ignore** in availability breaker | Expired tokens/bad config still demand urgent alerts |
| `403` | Forbidden | Usually **ignore** | Policy or permission denial; do not retry infinitely |
| `404` | Resource missing | Per endpoint: ignore or success | 404 on a mandatory endpoint may signal routing failure |
| `408` | Request timeout from server/intermediary | May record | Know how far request got; never blindly retry POST |
| `409` | Conflict | Usually **ignore** | ETag/idempotency/concurrency/business conflict |
| `412` | Precondition failed | Usually **ignore** | `If-Match`/ETag; re-read current state |
| `422` | Unprocessable content | Usually **ignore** | Business validation/rules |
| `425` | Too Early | Dedicated policy | Early data replay risk; do not assume general outage |
| `429` | Rate limited | **Policy-dependent** | Could be client quota or signal of overload |
| `500` | Internal server error | Usually record | Unless contract proves deterministic fault unrelated to availability |
| `501` | Not implemented | Usually do not retry; classify per contract | Not a transient fault that heals by itself |
| `502` | Bad Gateway | Usually record | Gateway/upstream fault; side effects uncertain |
| `503` | Service Unavailable | Usually record | May include `Retry-After` |
| `504` | Gateway Timeout | Usually record | Backend may still be processing after gateway timed out |

**How to apply:** configure policies **per downstream/service and endpoint class** rather than one company-wide status list ignoring context. Track separate metrics for all 4xx responses even when ignored by the breaker, because spikes in 401/400 signal severe deployment bugs.

### 4.1. Why 404 Has No Single Universal Answer

- `GET /orders/A-42` returning 404 when the order does not exist: **normal business absence**.
- `GET /healthz` returning 404 when the contract requires that endpoint: possible **deployment/routing regression** worth recording.
- Unsupported API version returning 404: **wrong client base URL/version**, not temporary server illness.
- If clients pass user-supplied paths directly, validate/restrict against SSRF and misrouting in security/validation layers.

Never build a predicate like `status != 404` that blindly counts everything else. Ground rules in endpoint semantics.

### 4.2. Why 429 Sparks Debate

`429 Too Many Requests` signals **rate-limit exhaustion**. If tenants have separate quotas while the service is healthy, recording 429 in a shared downstream breaker can open the circuit for **all tenants**, causing needless failures. Usually:

- Emit a dedicated `rate_limited` metric.
- Use per-tenant/service **RateLimiters**/quotas.
- Honor `Retry-After` and overall deadlines.
- Do not immediately retry 429.
- Do not equate caller quota exhaustion with upstream downtime.

However, if a partner uses 429 to signal **cluster-wide overload**, or the breaker specifically aims to shed load off downstream, you may choose to **record 429** per contract. Validate under production-like load and segment by dependency/traffic class.

### 4.3. 401/403 Can Be Major Outages Even When Excluded from Breakers

If OAuth token refresh breaks, **every** call may get 401. Opening an availability breaker does not refresh tokens. That is an **authentication/configuration** fault needing dedicated alerting and repair. Never retry endlessly with an expired credential; bound token refreshes and keep refresh errors separate from upstream unavailability.

### 4.4. 2xx Responses Can Still Carry Business Errors

Example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"status":"REJECTED","reason":"INSUFFICIENT_FUNDS"}
~~~

The HTTP exchange and service handled the request cleanly at protocol level, yet business rules **declined the payment**. Never record `INSUFFICIENT_FUNDS` as an upstream outage. Map it to `PaymentDeclined` or the corresponding domain state.

Conversely, if an API returns `200` with `{"error":"SERVICE_UNAVAILABLE"}` under a custom envelope contract, you **may** need `recordResult` or translation into an availability exception. HTTP status alone cannot govern envelope-style APIs.

## 5. Exception Classification Across HTTP Clients

| HTTP client / framework | Typical error types | Initial category | Further inspection needed |
| --- | --- | --- | --- |
| Spring RestClient | `HttpClientErrorException`, `RestClientResponseException` | HTTP status received | Inspect 4xx/5xx code and contract |
| Spring RestClient | `ResourceAccessException` | I/O/pool/transport | Root cause: connect, timeout, TLS, local exhaustion |
| Spring WebClient | `WebClientResponseException` | Error HTTP response per policy | `getStatusCode()`, bounded body |
| Spring WebClient | `WebClientRequestException` | Request/transport error | DNS/TCP/TLS, cancellation, timeout |
| JDK HttpClient | `HttpResponse.statusCode()` | Plain HTTP status value | Does not throw automatically for all 4xx/5xx |
| JDK HttpClient | `HttpConnectTimeoutException`, `HttpTimeoutException`, `IOException` | Network/call timing | Failure phase; did server receive POST? |
| Apache HC5 | `ConnectionRequestTimeoutException` or I/O errors per version | Pool acquisition/transport | Never mistake full local pool for upstream outage |
| OkHttp | `Response.code()` or `IOException` | Status value; I/O exception | `callTimeout`, connection/route, cancel |
| Feign | `FeignException` | HTTP status/decoder | `status()`, method/key |
| Feign | `RetryableException` | Feign retry marker | Not automatically a breaker failure reason |
| Resilience4j | `CallNotPermittedException` | Circuit breaker **already** OPEN | No new HTTP attempt |
| Resilience4j Bulkhead | `BulkheadFullException` | Out of local concurrency slots | Do not automatically blame upstream |
| Resilience4j RateLimiter | `RequestNotPermitted` | Rejected by rate limiter | No fresh upstream health probe |

**Exception classes can be wrapped** inside `CompletionException`, `ExecutionException`, or application exceptions. When writing classifiers, account for version-specific wrappers/causes and **never traverse causes infinitely**. Preserve HTTP status and operation context when translating into domain exceptions.

### 5.1. 5xx, Timeouts, and TLS Faults Are Not Identical

- **503/502/504** usually signal dependency unavailability and belong in failure recording.
- **Read timeouts** usually indicate a slow dependency/gateway, yet the request **may already have caused side effects**.
- **Connection refused** to a valid host typically reflects an unavailable upstream.
- **TLS certificate invalid / hostname mismatch** is usually a deterministic trust/config/security error requiring alerts and fixes rather than transient retry healing.
- **Pool acquire timeouts** may stem from undersized client pools, leaked response bodies, or high internal concurrency; tripping downstream breakers hides the real bug.
- **User cancellations** do not measure service quality when users abandon requests before upstream fails.

Good policies separate **operational failure metrics** by group, then decide explicitly which groups feed availability breakers.

## 6. How Does a Circuit Breaker Work?

A circuit breaker is neither a connection pool nor a retry loop. Core states:

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure/slow-call rate meets threshold with enough samples
    OPEN --> HALF_OPEN: Wait duration elapsed and transition triggered
    HALF_OPEN --> CLOSED: Probe calls show upstream healthy
    HALF_OPEN --> OPEN: Probe calls show upstream still failing
    OPEN --> OPEN: Rejects new calls
~~~

### 6.1. CLOSED

In `CLOSED`, calls pass through; the breaker **records outcomes** per sliding window and predicates. Once enough samples accumulate and failure or slow-call rates meet thresholds, it transitions to `OPEN`.

### 6.2. OPEN

In `OPEN`, new calls reject with `CallNotPermittedException`, **without sending an HTTP request**. This *fail-fast* mechanism sheds load and bounds caller latency.

An OPEN breaker **does not kill** previously admitted in-flight requests and **does not roll back POSTs**. Nor does it mean upstream closed its TCP port; it is strictly a client-side policy.

### 6.3. HALF_OPEN

Once the configured wait elapses and an appropriate transition occurs, the breaker admits a limited number of **probe calls**. If probe samples satisfy thresholds, it closes; if they keep failing, it reopens.

This uses `permittedNumberOfCallsInHalfOpenState`. Concurrent waves of arbitrary requests are blocked. Probes must carry timeouts/deadlines so an infinite streaming request never stalls HALF_OPEN indefinitely.

### 6.4. Circuit Breaker vs. Bulkhead

| Circuit breaker | Bulkhead |
| --- | --- |
| Tracks failure/slow-call rates to pause calling an unhealthy dependency | Bounds **concurrency/queues** so one dependency cannot starve shared resources |
| OPEN rejects based on health state | Exhausted permits reject based on capacity even when dependency is healthy |
| Does not directly cap active sockets/streams | Must pair with connection pool / HTTP/2 stream caps |
| Does not abort already admitted calls | Can hold permits until completion/error/cancel per implementation |
| Measures over sliding windows and time | Measures in-flight concurrency/queues |
| Does not replace retries/deadlines | Does not replace status classification |

A healthy dependency flooded with requests needs a bulkhead. A lightly loaded dependency returning 100% 503s needs a circuit breaker. Production systems typically combine both.

## 7. Sliding Windows, Slow Calls, and Measurement Policies

Resilience4j supports **COUNT_BASED** and **TIME_BASED** sliding windows. COUNT_BASED evaluates the last N measured calls; TIME_BASED aggregates outcomes over the last N seconds. Either requires `minimumNumberOfCalls` to prevent premature trips on tiny samples.

Example:

~~~java
import java.time.Duration;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;

CircuitBreakerConfig config = CircuitBreakerConfig.custom()
        .slidingWindowType(
                CircuitBreakerConfig.SlidingWindowType.COUNT_BASED)
        .slidingWindowSize(20)
        .minimumNumberOfCalls(10)
        .failureRateThreshold(50.0f)
        .slowCallRateThreshold(70.0f)
        .slowCallDurationThreshold(Duration.ofSeconds(2))
        .waitDurationInOpenState(Duration.ofSeconds(5))
        .permittedNumberOfCallsInHalfOpenState(3)
        .build();
~~~

**Explanation:**

- `slidingWindowSize(20)`: window of up to 20 recorded outcomes (COUNT_BASED).
- `minimumNumberOfCalls(10)`: at least 10 eligible samples required before checking thresholds.
- `failureRateThreshold(50.0f)`: once enough samples exist, 50% failures can trigger OPEN.
- `slowCallDurationThreshold(2s)`: calls lasting at least this duration count as slow.
- `slowCallRateThreshold(70%)`: even with 200 responses, **too many overly slow calls** can trip OPEN.
- `waitDurationInOpenState(5s)`: delay before considering HALF_OPEN probes—not an HTTP response timeout.
- `permittedNumberOfCallsInHalfOpenState(3)`: probe budget to evaluate recovery.

**Decorator placement note:** if a circuit breaker wraps **an entire retry and backoff chain**, the "duration" measured by the breaker includes retry delays rather than a single HTTP attempt. Inside retry, it measures individual attempts and can open mid-retry. Decide deliberately what metrics actually protect.

### 7.1. Slow Calls Need Not Throw Exceptions

Suppose Orders returns 200 after 12 seconds instead of under a 1-second SLO. No Java exception occurs, yet threads block and latency-based availability degrades. `slowCallRateThreshold` catches this condition.

Conversely, a streaming/SSE request **designed to stay open for hours** must never share a breaker slow-call threshold with short JSON GETs. Separate by upstream or **traffic class**, paying close attention to when reactive streams terminate.

## 8. Boundary Design: Validate Outside, Measure HTTP Inside

A clean pattern for order lookup:

~~~mermaid
flowchart LR
    V["Validate ID and caller permissions"] --> B["CircuitBreaker: Orders availability"]
    B --> H["RestClient GET /orders/{id}"]
    H --> M["Classify HTTP exceptions inside breaker"]
    M --> D["Map 404 to not-found/Optional.empty outside breaker"]
~~~

Validating inside the breaker lets one caller sending 100 blank IDs trip the breaker OPEN, blocking **every legitimate caller**. Conversely, turning 404 into `Optional.empty()` **before the breaker sees it** records it as success instead of ignored—not necessarily wrong, provided that denominator is intentional.

### 8.1. Three Error Layers

**Local validation errors:** check IDs, quantities, URI allowlists, required fields, signatures/permissions. Run **before** transport and before the breaker.

**Domain response errors:** governed by downstream contracts, e.g., 404 order missing or 409 already paid. Either map to typed client exceptions marked ignored, or let HTTP exceptions reach the breaker and map domain errors **afterward**, preserving status codes.

**Availability/protocol errors:** 5xx, network timeouts, connection resets, or malformed bodies breaking mandatory contracts. Record failures per policy; emit separate metrics for protocol mismatches/serialization bugs to avoid hiding root causes.

### 8.2. Never Swallow Failures into Fallbacks Inside the Breaker

Misleading metrics if intending to measure 503s:

~~~java
// Anti-pattern: fallback returns a value before CB sees the error.
Supplier<OrderDto> fallbackInside = () -> {
    try {
        return callPartnerOrder();
    } catch (RuntimeException upstreamError) {
        return cachedOrder; // Breaker sees only success.
    }
};

Supplier<OrderDto> guarded =
        CircuitBreaker.decorateSupplier(breaker, fallbackInside);
~~~

Better:

~~~java
// CB observes the exception first; fallback applies outermost.
Supplier<OrderDto> raw = () -> callPartnerOrder();
Supplier<OrderDto> guarded =
        CircuitBreaker.decorateSupplier(breaker, raw);

OrderDto result;
try {
    result = guarded.get();
} catch (RuntimeException ex) {
    result = fallbackToCachedOrderIfPermitted(ex);
}
~~~

This is an illustrative **fragment** with business helper names, not a complete source file. Fallbacks **never** imply payment succeeded; fall back only on GET/cached reads when freshness and consistency contracts permit. Fallback errors must never mask security or contract bugs.

## 9. Resilience4j: Configuring `recordException` and `ignoreException`

`CircuitBreakerConfig` typically offers:

- `recordException(Predicate<Throwable>)`: which exceptions count as **failures**.
- `ignoreException(Predicate<Throwable>)`: which exceptions are **excluded from statistics**.
- `recordResult(Predicate<Object>)`: which normal return values (without throwing) count as **failures**.
- Class-list helpers `recordExceptions(...)`/`ignoreExceptions(...)` for class-based policies; verify against your actual API/version.

When both `ignoreException` and `recordException` apply, **ignored exceptions drop out of measurements**—they do not count as "success." However, an exception that is not ignored yet returns `false` from `recordException` can be recorded as **successful** under Resilience4j semantics—a frequent source of confusion.

**Tip:** with custom predicates, write an **explicit classifier** tested for every exception/status. Never rely on the default "every thrown exception fails," which counts valid outcomes like 404/409 as failures.

### 9.1. An Intentional Sample Policy

Policy for Orders GET in this lesson:

- Bad input/`OrderNotFound`/`BusinessConflict`: **IGNORE**.
- HTTP 4xx (except 408): **IGNORE** in availability breaker. `429` is tracked separately via rate-limit/quota metrics in this example.
- HTTP 408 and 5xx: **RECORD_FAILURE**.
- `ResourceAccessException` from real I/O: **RECORD_FAILURE**, excluding identifiable TLS trust/config errors.
- `CallNotPermittedException`/local rejections: **never** blame upstream.
- Unexpected exceptions **inside the narrow HTTP-only supplier**: conservatively record failure and fire a classification alert instead of silently treating as success; refine rules once evidence arrives.

Ignoring HTTP 429 is not universal dogma: a globally overloaded partner may require counting 429; choose based on contracts, quotas, and breaker goals.

### 9.2. Java Code: Classifying by Cause and Status

~~~java
import java.util.HashSet;
import java.util.Set;

import javax.net.ssl.SSLHandshakeException;

import io.github.resilience4j.circuitbreaker.CallNotPermittedException;

import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClientResponseException;

final class InvalidOrderInputException extends RuntimeException {
    InvalidOrderInputException(String message) {
        super(message);
    }
}

final class OrderNotFoundException extends RuntimeException {
    OrderNotFoundException(String message) {
        super(message);
    }
}

final class BusinessConflictException extends RuntimeException {
    BusinessConflictException(String message) {
        super(message);
    }
}

public final class OrdersFailurePolicy {
    private OrdersFailurePolicy() {}

    // Inspect bounded cause chain for target root causes.
    // Avoid infinite cause loops and avoid classifying by message strings.
    private static boolean causedBy(
            Throwable error, Class<? extends Throwable> type) {
        Set<Throwable> seen = new HashSet<>();
        Throwable current = error;

        for (int depth = 0;
             current != null && depth < 12 && seen.add(current);
             depth++, current = current.getCause()) {
            if (type.isInstance(current)) {
                return true;
            }
        }
        return false;
    }

    public static boolean ignoreForAvailability(Throwable error) {
        if (error instanceof InvalidOrderInputException
                || error instanceof OrderNotFoundException
                || error instanceof BusinessConflictException
                || error instanceof CallNotPermittedException) {
            return true;
        }

        // Certificate/trust config errors need dedicated alerts,
        // not necessarily signaling downstream overload.
        if (causedBy(error, SSLHandshakeException.class)) {
            return true;
        }

        if (error instanceof RestClientResponseException http) {
            int status = http.getStatusCode().value();

            // Lesson policy for Orders:
            // 429 belongs to separate rate-limit metrics, 408 records failure.
            return status >= 400 && status < 500 && status != 408;
        }
        return false;
    }

    public static boolean recordAvailabilityFailure(Throwable error) {
        if (ignoreForAvailability(error)) {
            return false; // Completely ignored in config below.
        }

        if (error instanceof RestClientResponseException http) {
            int status = http.getStatusCode().value();
            return status == 408 || status >= 500;
        }

        if (error instanceof ResourceAccessException) {
            return true; // Transport I/O; TLS trust already ignored.
        }

        // Use this fallback only around a narrow HTTP-only supplier:
        // unexpected faults record failure so class/stack can be investigated.
        return true;
    }
}
~~~

This policy uses a `HashSet` against cause cycles and bounds depth; it avoids matching `timeout` substrings in messages. In practice, `SSLHandshakeException` can reflect either a server dropping handshakes or bad certificates; **refine by environment**. Production apps should never blindly ignore all TLS handshake failures without alerting; this example prioritizes **availability** measurement while routing trust/config errors to another dashboard.

**Separate errors coming from an HTTP-only supplier from application bugs.** Putting pricing math, DB queries, and validation inside the same supplier makes a `return true` fallback misattribute internal bugs to downstream. Keep the protected supplier tightly scoped to request/response decode and move business checks outside.

### 9.3. Building the Breaker with This Classifier

~~~java
import java.time.Duration;

import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;

CircuitBreakerConfig cfg = CircuitBreakerConfig.custom()
        .slidingWindowType(
                CircuitBreakerConfig.SlidingWindowType.COUNT_BASED)
        .slidingWindowSize(20)
        .minimumNumberOfCalls(10)
        .failureRateThreshold(50.0f)
        .slowCallRateThreshold(70.0f)
        .slowCallDurationThreshold(Duration.ofSeconds(2))
        .waitDurationInOpenState(Duration.ofSeconds(5))
        .permittedNumberOfCallsInHalfOpenState(3)
        .ignoreException(OrdersFailurePolicy::ignoreForAvailability)
        .recordException(OrdersFailurePolicy::recordAvailabilityFailure)
        .build();

CircuitBreaker ordersBreaker =
        CircuitBreaker.of("orders-availability", cfg);
~~~

Here `ignoreException` is set explicitly so 404/409/422 and input exceptions **never alter failure rates**. `recordException` counts only non-ignored failure errors. Unexpected errors inside the narrow HTTP-only scope conservatively record failures with alerts rather than silently inflating successes.

**Never name breakers after Order IDs or User IDs**: `"orders-availability"` is stable and low-cardinality. With multiple partners, create dedicated breakers by **logical dependency and operation class** so one partner or streaming endpoint cannot disrupt critical traffic elsewhere.

## 10. Full Example: Spring RestClient and Orders Circuit Breaker

Suppose `GET /v1/orders/{id}` has the contract:

- `200` + JSON: returns `OrderView`.
- `404`: order does not exist (expected business outcome).
- `400`: invalid request (client error).
- `503`/`504`: downstream unavailable.
- Timeout/DNS/TCP: classified I/O counted as availability failure excluding known config faults.

### 10.1. Integration Class

~~~java
import java.util.function.Supplier;

import io.github.resilience4j.circuitbreaker.CircuitBreaker;

import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

record OrderView(String id, String status) {}

public final class OrdersGateway {
    private final RestClient restClient;
    private final CircuitBreaker breaker;

    public OrdersGateway(
            RestClient restClient, CircuitBreaker breaker) {
        this.restClient = restClient;
        this.breaker = breaker;
    }

    public OrderView getById(String id) {
        // Validation runs BEFORE the breaker.
        if (id == null || !id.matches("[A-Za-z0-9_-]{1,40}")) {
            throw new InvalidOrderInputException(
                    "Invalid order ID");
        }

        Supplier<OrderView> httpOnly = () -> restClient.get()
                .uri("/v1/orders/{id}", id)
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .body(OrderView.class);

        // CB wraps only HTTP exchange + response decoding.
        return CircuitBreaker.decorateSupplier(
                breaker, httpOnly).get();
    }
}
~~~

This requires `InvalidOrderInputException` and `OrdersFailurePolicy` from above. Under Spring RestClient default status handling, HTTP 404/503 map to subtypes of `RestClientResponseException`; the policy inspects `getStatusCode()`. If custom `onStatus` or `defaultStatusHandler` is configured, verify the thrown exception types and preserve statuses/contracts.

**Why not catch 404 inside the supplier and return null?** Doing so makes the breaker record **success**, altering the statistical denominator. In this design, 404 throws and is **ignored**. An outer domain layer can translate 404 into `Optional.empty()` if desired:

~~~java
import java.util.Optional;
import org.springframework.web.client.HttpClientErrorException;

public Optional<OrderView> findOrder(
        OrdersGateway gateway, String id) {
    try {
        return Optional.ofNullable(gateway.getById(id));
    } catch (HttpClientErrorException.NotFound missing) {
        // Inner CB already treated 404 as ignored.
        return Optional.empty();
    }
}
~~~

This is a method fragment placed in an appropriate service class. **If the contract states 200 always carries a body**, check for null DTOs and raise a protocol error on empty bodies instead of silently treating them as missing orders; handle valid 204 responses in a dedicated branch.

### 10.2. Never Instantiate a Fresh Breaker per Request

Wrong:

~~~java
public OrderView get(String id) {
    CircuitBreaker fresh =
            CircuitBreaker.ofDefaults("orders-availability");
    // Every call gets a brand-new state/window -> failures never accumulate.
    return CircuitBreaker.decorateSupplier(
            fresh, () -> callPartner(id)).get();
}
~~~

Breakers must be **shared** per logical dependency within an application instance, typically via beans/registries. Never recreate them per request, which erases sliding-window history. Likewise, reuse `RestClient`, HTTP connection pools, and metrics registries rather than allocating a new TCP pool per invocation.

### 10.3. Configure per Target System

Maintain separate breakers for `orders` and `payments` when upstreams/traffic classes differ in SLAs and failure modes. `GET Orders` treats 404 as normal; `POST Payments` involves business declines, idempotency, and uncertain timeout states. **One application-wide predicate is usually too coarse.**

If two APIs share a gateway hostname with different risk profiles, name breakers by `logical dependency + traffic class` rather than IP. Isolate bulkheads/pools as well if long-running streams can starve other traffic.

## 11. Testing Policies with `MockRestServiceServer`

Written policies on paper are not enough. Tests must prove **invalid inputs send zero requests**, **404s do not affect breaker samples**, **503s record failures**, and **OPEN blocks new requests**.

Examples use JUnit 5, `spring-test`, `spring-web`, and compatible `resilience4j-circuitbreaker`.

### 11.1. Testing 400/404 Ignored and 503 Recorded

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.HttpServerErrorException;
import org.springframework.web.client.RestClient;

class OrdersBreakerClassificationTest {

    private static CircuitBreaker newBreaker() {
        CircuitBreakerConfig config =
                CircuitBreakerConfig.custom()
                        .slidingWindowSize(10)
                        .minimumNumberOfCalls(4)
                        .failureRateThreshold(50.0f)
                        .ignoreException(
                                OrdersFailurePolicy::ignoreForAvailability)
                        .recordException(
                                OrdersFailurePolicy::recordAvailabilityFailure)
                        .build();

        return CircuitBreaker.of("orders-test", config);
    }

    @Test
    void inputIsRejectedBeforeHttpAndBreaker() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://api.partner.example");
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        CircuitBreaker breaker = newBreaker();
        OrdersGateway gateway = new OrdersGateway(
                builder.build(), breaker);

        assertThrows(InvalidOrderInputException.class,
                () -> gateway.getById("!"));

        assertEquals(
                0, breaker.getMetrics().getNumberOfBufferedCalls());
        server.verify(); // No requests were registered.
    }

    @Test
    void ignores404ButRecords503() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://api.partner.example");
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        server.expect(requestTo(
                    "https://api.partner.example/v1/orders/A-42"))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withStatus(HttpStatus.NOT_FOUND));

        server.expect(requestTo(
                    "https://api.partner.example/v1/orders/A-42"))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withStatus(HttpStatus.SERVICE_UNAVAILABLE));

        CircuitBreaker breaker = newBreaker();
        OrdersGateway gateway = new OrdersGateway(
                builder.build(), breaker);

        assertThrows(HttpClientErrorException.NotFound.class,
                () -> gateway.getById("A-42"));

        // 404 is an ignored exception: not counted as a sample.
        assertEquals(
                0, breaker.getMetrics().getNumberOfBufferedCalls());

        assertThrows(HttpServerErrorException.ServiceUnavailable.class,
                () -> gateway.getById("A-42"));

        assertEquals(
                1, breaker.getMetrics().getNumberOfFailedCalls());
        assertEquals(
                1, breaker.getMetrics().getNumberOfBufferedCalls());

        server.verify(); // Exactly two HTTP requests matching expectations.
    }
}
~~~

**Explanation:** The HTTP client received real 404/503 statuses at the Spring Test tier, and the breaker wrapped the HTTP method cleanly. The test asserts both exception types and **breaker counters**. `MockRestServiceServer` verifies Spring request specs yet **does not** simulate real TCP/TLS/pooling: test network errors using a loopback HTTP server or test proxy.

`HttpClientErrorException.NotFound` and `HttpServerErrorException.ServiceUnavailable` match Spring's default mapping; custom `onStatus` handlers may throw different types. Register expectations before executing requests, and bind the mock server to the exact builder used to construct the client.

### 11.2. Testing CLOSED → OPEN: Zero HTTP Requests When OPEN

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.HttpServerErrorException;
import org.springframework.web.client.RestClient;

class OrdersBreakerOpenTest {

    @Test
    void opensAfterTwoFailuresOutOfFourMeasuredCalls() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://api.partner.example");
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        String endpoint =
                "https://api.partner.example/v1/orders/A-42";

        server.expect(requestTo(endpoint))
                .andRespond(withStatus(HttpStatus.SERVICE_UNAVAILABLE));
        server.expect(requestTo(endpoint))
                .andRespond(withStatus(HttpStatus.SERVICE_UNAVAILABLE));
        server.expect(requestTo(endpoint))
                .andRespond(withSuccess(
                        "{\"id\":\"A-42\",\"status\":\"PAID\"}",
                        MediaType.APPLICATION_JSON));
        server.expect(requestTo(endpoint))
                .andRespond(withSuccess(
                        "{\"id\":\"A-42\",\"status\":\"PAID\"}",
                        MediaType.APPLICATION_JSON));

        CircuitBreakerConfig config = CircuitBreakerConfig.custom()
                .slidingWindowSize(4)
                .minimumNumberOfCalls(4)
                .failureRateThreshold(50.0f)
                .ignoreException(
                        OrdersFailurePolicy::ignoreForAvailability)
                .recordException(
                        OrdersFailurePolicy::recordAvailabilityFailure)
                .build();

        CircuitBreaker breaker = CircuitBreaker.of(
                "orders-open-test", config);
        OrdersGateway gateway = new OrdersGateway(
                builder.build(), breaker);

        assertThrows(HttpServerErrorException.ServiceUnavailable.class,
                () -> gateway.getById("A-42"));
        assertThrows(HttpServerErrorException.ServiceUnavailable.class,
                () -> gateway.getById("A-42"));

        assertEquals("PAID", gateway.getById("A-42").status());
        assertEquals("PAID", gateway.getById("A-42").status());

        assertEquals(CircuitBreaker.State.OPEN, breaker.getState());

        // No fifth response registered: sending HTTP would fail the test.
        assertThrows(CallNotPermittedException.class,
                () -> gateway.getById("A-42"));

        assertEquals(
                1, breaker.getMetrics().getNumberOfNotPermittedCalls());
        server.verify(); // Only four real requests hit the mock transport.
    }
}
~~~

After four samples with two failures (50%), the breaker opens. The fifth call throws `CallNotPermittedException` **locally at the client**, issuing no server request. `CallNotPermittedException` itself does not represent a failed upstream HTTP response.

**Never pick tiny thresholds like 4/50% in production just because tests pass easily.** Size production windows, SLOs, traffic distributions, wait durations, half-open probes, and dashboards appropriately.

## 12. WebClient: Status Mapping, Reactive Errors, and Operator Placement

Spring WebClient's `retrieve()` maps HTTP 4xx/5xx to `WebClientResponseException` by default. With `exchangeToMono`/`exchangeToFlux`, your callback **explicitly decides** which statuses become errors or values. Thus a breaker can observe two completely different outcomes simply by moving an operator.

### 12.1. WebClient + Reactor `CircuitBreakerOperator` Example

Using Resilience4j's reactive adapter requires the compatible **`resilience4j-reactor`** dependency at test/runtime.

~~~java
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.reactor.circuitbreaker.operator.CircuitBreakerOperator;

import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;

import reactor.core.publisher.Mono;

Mono<OrderView> order = webClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .retrieve()
        .bodyToMono(OrderView.class)
        // CB observes HTTP exceptions before business mapping.
        .transformDeferred(CircuitBreakerOperator.of(ordersBreaker))
        .onErrorResume(
                WebClientResponseException.NotFound.class,
                notFound -> Mono.empty());
~~~

Here `onErrorResume(NotFound → Mono.empty())` sits **outside** the breaker. When the predicate ignores HTTP 404, the breaker excludes 404 from samples while callers still get `Mono.empty()`. Moving `onErrorResume` **above** `transformDeferred` causes the breaker to observe `onComplete`, recording a success sample instead of ignored.

**Note:** `OrdersFailurePolicy` earlier classified **Spring RestClient** exceptions, not `WebClientResponseException`. For WebClient, write a **semantically identical predicate matching WebClient exception types**:

~~~java
import org.springframework.web.reactive.function.client.WebClientResponseException;
import org.springframework.web.reactive.function.client.WebClientRequestException;

static boolean ignoreWebError(Throwable error) {
    if (error instanceof WebClientResponseException response) {
        int code = response.getStatusCode().value();
        return code >= 400 && code < 500 && code != 408;
    }
    return error instanceof InvalidOrderInputException
            || error instanceof OrderNotFoundException;
}

static boolean recordWebError(Throwable error) {
    if (ignoreWebError(error)) {
        return false;
    }
    if (error instanceof WebClientResponseException response) {
        return response.getStatusCode().value() == 408
                || response.getStatusCode().is5xxServerError();
    }
    if (error instanceof WebClientRequestException) {
        return true;
    }
    // Conservative fallback only when source is tightly scoped to HTTP-only.
    return true;
}
~~~

These are **two illustrative static methods** to place inside a Java policy class, not valid top-level Java 17 methods. Build a dedicated `CircuitBreakerConfig` with matching `ignoreException(...)/recordException(...)` for `CircuitBreakerOperator`; never mistakenly reuse the RestClient classifier for WebClient.

### 12.2. `exchangeToMono` Differs from `retrieve`

~~~java
Mono<OrderView> custom = webClient.get()
        .uri("/v1/orders/A-42")
        .exchangeToMono(response -> {
            if (response.statusCode().value() == 404) {
                return response.releaseBody()
                        .then(Mono.<OrderView>empty());
            }

            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(OrderView.class);
            }

            return response.createException()
                    .flatMap(ex -> Mono.<OrderView>error(ex));
        });
~~~

Here 404 already turned into **empty success** before any outer breaker sees it. If 404 must be an **ignored exception** rather than success, emit it as a typed error past the measurement boundary and map to empty **after the breaker**. Never return a raw `ClientResponse` outside the callback to decode later, as body handling/release belongs within the callback lifecycle.

### 12.3. Cancellation and Timeouts

`Mono.timeout(...)` emits `TimeoutException` downstream and cancels upstream; **what the circuit breaker records** depends on operator placement:

~~~java
// Breaker inside timeout:
// outer timeout may cancel the source before breaker sees a terminal error.
Mono<OrderView> outerTimeout = source
        .transformDeferred(CircuitBreakerOperator.of(breaker))
        .timeout(java.time.Duration.ofSeconds(2));

// Timeout inside breaker:
// breaker can observe TimeoutException as an error.
Mono<OrderView> measuredTimeout = source
        .timeout(java.time.Duration.ofSeconds(2))
        .transformDeferred(CircuitBreakerOperator.of(breaker));
~~~

`source` is a `Mono<OrderView>` from WebClient and `breaker` is a configured circuit breaker. This snippet **illustrates operator ordering**, not a complete recipe for every timeout. Feeding timeouts into a breaker must tie to upstream availability; timeouts caused by **an overly short caller budget** or **a blocked local event loop** are client operational faults.

Cancelling reactive subscriptions or client timeouts **never rolls back** server-committed transactions, especially for POST/PATCH. Add idempotency/reconciliation whenever side effects exist.

## 13. Resilience4j `recordResult`: When APIs Return Statuses Without Throwing

Not every HTTP API throws exceptions on error statuses. JDK `HttpClient.send(...)` returns `HttpResponse<T>` with `statusCode()` even for 404/503. OkHttp returns `Response.code()`. An HTTP facade might return `PartnerReply(status, body)` for every status.

If a breaker inspects only thrown exceptions, it treats a `503` return value as **success** despite an unhealthy upstream. Use `recordResult`:

~~~java
record PartnerReply(int httpStatus, String body) {}

CircuitBreakerConfig cfg = CircuitBreakerConfig.custom()
        .slidingWindowSize(20)
        .minimumNumberOfCalls(10)
        .failureRateThreshold(50.0f)
        .recordResult(value ->
                value instanceof PartnerReply reply
                && (reply.httpStatus() == 408
                    || reply.httpStatus() >= 500))
        .build();
~~~

`recordResult` inspects normal return values of permitted calls; if the predicate returns true, the breaker records a failure per configuration. It **does not re-read response bodies**, does not throw an exception to callers, and does not retry. Returned 404/409/422 values not matching the predicate typically count as successes—different from **ignored exceptions**. To exclude such business results from sampling, design an explicit ignore signal/exception rather than assuming `recordResult(false)` means ignored.

### 13.1. JDK HttpClient Requires Inspecting Status as a Value

~~~java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

int code = response.statusCode();
if (code == 503) {
    // Normal HTTP response from JDK API perspective,
    // not automatically an exception.
}
~~~

This snippet assumes `client`/`request` are defined; do not run as a standalone program. Either **`recordResult` on a status-bearing DTO** or **map statuses to status-bearing exceptions** before the breaker. Avoid both recording 503 via `recordResult` and throwing it separately in the same scope, which muddies metrics.

### 13.2. Feign `ErrorDecoder` Can Change Exception Types

Feign `ErrorDecoder` converts HTTP responses into Java exceptions; `FeignException` retains status codes across common versions. A custom decoder might translate 404 into `OrderNotFoundException`. Classifiers must therefore recognize business exception types or inspect retained status metadata rather than checking only `FeignException`.

Spring Cloud OpenFeign commonly sets `Retryer.NEVER_RETRY` by default; **retryers** and **circuit breakers** are separate mechanisms. Breakers never re-send requests, while retries can drive one logical operation through a breaker multiple times.

## 14. CircuitBreaker, Retry, and Fallback Ordering Alters Metrics

Suppose a GET fails with 503 twice and succeeds on attempt three.

### 14.1. CircuitBreaker Inside Retry

~~~java
Supplier<OrderView> eachAttemptThroughBreaker =
        Retry.decorateSupplier(
                retry,
                CircuitBreaker.decorateSupplier(
                        breaker, rawHttpGet));
~~~

If retries are allowed, **each attempt** enters the breaker. The breaker can record two failures and one success; if it opens mid-sequence, the next attempt throws `CallNotPermittedException`. Retry filters must **not retry** breaker rejections.

### 14.2. CircuitBreaker Outside Retry

~~~java
Supplier<OrderView> wholeSequenceThroughBreaker =
        CircuitBreaker.decorateSupplier(
                breaker,
                Retry.decorateSupplier(retry, rawHttpGet));
~~~

The breaker observes **the final outcome of the entire sequence**. If attempt three succeeds, the breaker records **one success**, unaware of the two inner 503s. Measured duration spans attempts and backoff, potentially raising slow-call rates.

| Position | Breaker observes | Advantage | Tradeoff |
| --- | --- | --- | --- |
| **CB inside Retry** | Each attempt wrapped by CB | Detects upstream failures per attempt | CB can open mid-sequence; must exclude `CallNotPermittedException` |
| **CB outside Retry** | Outcome of logical operation across Retry | Measures end-to-end logical success/failure | Masks intermediate 503s; duration includes backoff |
| **Fallback before CB** | Fallback value | Can hide outages completely | Unsuitable when CB must detect 503s |
| **Fallback after CB** | Raw failure observed | CB tracks accurate stats while callers get safe backups | Must clarify fallback is not upstream success |

Decide explicitly whether **the circuit breaker measures individual HTTP attempt health or whole-operation quality**, and configure consistently. For upstream availability, many systems place CB around **each actual attempt**, while architectures placing CB outside Retry add separate retry-level metrics.

### 14.3. Spring Retry, Resilience4j, and Feign Can Stack

If Spring Retry allows 3 attempts, Feign Retryer allows 2 attempts each, and transport auto-recovers once more, physical HTTP exchanges in the worst case **multiply**. A circuit breaker at the wrong layer **undercounts or overcounts** failure rates.

Enforce **one overall attempt/deadline budget**, audit every active retry layer, and measure server request counts. Never loop retries on `CallNotPermittedException`: an OPEN breaker says **stop sending**, not "try again immediately."

## 15. RateLimiter and Bulkhead: Avoid Counting Local Errors as Upstream Outages

Suppose 20 concurrent calls await Payments. If a **bulkhead** rejects the 21st call, upstream never got a new request—that is no proof Payments is down. Likewise, a **rate limiter** rejects calls exceeding client quota without touching sockets.

### 15.1. Sensible Organization

~~~mermaid
flowchart TD
    A["Caller validation / authentication"] --> B["Per-upstream RateLimiter"]
    B --> C["Per-upstream Bulkhead"]
    C --> D["Per-upstream CircuitBreaker"]
    D --> E["HTTP client/pool"]
    E --> F["Target server"]
    B -- "reject" --> G["Local rate limit: separate metric"]
    C -- "reject" --> H["Local bulkhead full: separate metric"]
    D -- "OPEN" --> I["CallNotPermitted: no HTTP sent"]
~~~

This is **one** workable structure, not a mandatory sequence for every application. When Retry sits inside RateLimiter or Bulkhead, evaluate whether each attempt acquires fresh permits and how long permits remain held during backoff.

**Key rule:** never let an Orders breaker open simply because a **Payments rate limiter/bulkhead or shared pool** saturated. Isolate by logical upstream and critical traffic class.

### 15.2. Is a Connection Pool Acquire Timeout an Upstream Error?

Not necessarily. Pools saturate because:

- `maxConnections` is too low for QPS.
- Response bodies/streams leaked unclosed.
- Callers launched unbounded parallel requests.
- Upstream genuinely slowed down, holding connections longer.
- Retry storms inflated pending queues.

If the root cause is a local pool leak, counting every `pool acquire timeout` as an upstream error trips the breaker and hides the bug. Track `active/leased/idle/pending`, pool waits, response latency, and timeout phases before finalizing count/ignore policies. While opening a breaker on pool saturation can shed load, label it **capacity protection** rather than diagnosing an upstream outage.

## 16. When Should HTTP 200 Count as a Failure?

Some partners return HTTP 200 for all responses, encoding status in a payload `resultCode`:

~~~json
{"resultCode":"OUT_OF_STOCK","message":"Out of stock"}
~~~

~~~json
{"resultCode":"REMOTE_DATABASE_UNAVAILABLE","message":"Backend error"}
~~~

Both are protocol-level 200s, yet:

- `OUT_OF_STOCK`: **business decision**; never count as availability failure.
- `REMOTE_DATABASE_UNAVAILABLE`: real **outage signal** requiring failure recording per contract.

A facade can normalize responses:

~~~java
record PartnerResult(String resultCode, String message) {}

CircuitBreakerConfig cfg = CircuitBreakerConfig.custom()
        .recordResult(value ->
                value instanceof PartnerResult result
                && "REMOTE_DATABASE_UNAVAILABLE"
                        .equals(result.resultCode()))
        .build();
~~~

In production, never match arbitrary message strings: use **contract-stable error codes**, versioned schemas, and alerts on unknown codes. Never treat every `resultCode != SUCCESS` as an upstream outage, or insufficient funds, out-of-stock, and bad inputs will trip the breaker.

### 16.1. Should Schema Decode Errors Be Counted?

If a server returns 200 with a JSON body violating mandatory schema, clients cannot serve users. Depending on breaker intent:

- Count as an **upstream protocol failure** to stop hammering broken responses.
- Classify as an **incompatibility/configuration bug** with dedicated alerts if opening the breaker will not aid recovery.
- Never silently convert decode errors into `Mono.empty()` or `null`, causing CB to record silent successes.

Define a clear **error taxonomy**: `UPSTREAM_UNAVAILABLE`, `UPSTREAM_PROTOCOL_ERROR`, `CALLER_INPUT_INVALID`, `BUSINESS_REJECTED`, `LOCAL_RESOURCE_EXHAUSTED`.

## 17. Observing Circuit Breaker Events and Metrics

A circuit breaker can expose:

- `CLOSED/OPEN/HALF_OPEN` state over time.
- Failure rate and slow-call rate.
- Buffered, failed, and successful call counts.
- Not-permitted call counts.
- `onError`, `onSuccess`, `onIgnoredError`, and `onStateTransition` events.
- Latencies of measured calls.

Event listener registration example:

~~~java
ordersBreaker.getEventPublisher()
        .onStateTransition(event ->
                System.out.println("CB state: " + event))
        .onIgnoredError(event ->
                System.out.println("CB ignored an error"))
        .onError(event ->
                System.out.println("CB recorded a failure"));
~~~

This example avoids printing exception messages/bodies to prevent leaking tokens or PII. Keep event listeners lightweight and non-blocking; never perform network calls inside metrics callbacks.

### 17.1. Dashboards Need Non-Breaker Error Groups Too

| Metric | Question answered | Meaning when rising |
| --- | --- | --- |
| `http.client.status.4xx` | Are client/business errors rising? | Input, contract, or quota issue |
| `http.client.status.5xx` | Is upstream throwing server errors? | Dependency investigation needed |
| `cb.failure.rate` | Failure rate in breaker samples | May trigger OPEN |
| `cb.slow.call.rate` | Are too many calls slow? | May OPEN despite 200 statuses |
| `cb.ignored.calls` | How many errors were excluded from samples? | Spots 404/401 spikes while breaker stays CLOSED |
| `cb.not.permitted` | How many calls were blocked by breaker? | Downstream load is being shed |
| `bulkhead.rejected` | Are concurrency permits exhausted? | Local capacity limit or slow upstream |
| `ratelimiter.rejected` | Are quotas exceeded? | Traffic policy limit |
| `pool.pending` | Are connection acquisitions queuing? | Pool saturation, body leaks, or slow downstream |
| `retry.attempts` | How many attempts hit upstream? | Retry amplification |
| `business.reject.count` | How many business declines occurred? | Business rules, not availability |
| `outcome.unknown` | Are POST results lost to timeouts? | Needs idempotency/reconciliation |

Metric names are **illustrative**, not guaranteed to exist verbatim in every library. With Micrometer/Resilience4j, meter names and tags vary by version and integration. Verify dashboards pull from the exact beans/registries in use.

**Keep label cardinality low:** `downstream=orders`, `operation=get-order`, `method=GET`, `status_class=5xx`, `exception_class=...`. Never tag with user IDs, order IDs, raw URLs, access tokens, or idempotency keys.

### 17.2. An OPEN Breaker Does Not Replace Incident Diagnostics

An OPEN breaker is a **protective effect**, not a root cause. Distinguish:

- 503s from upstream rolling restarts vs. database outages.
- 401s from expired credentials.
- 429s from tenant-specific quotas.
- Client pool exhaustion from unclosed response bodies.
- Bad TLS truststores after deployment.
- Slow-call spikes from sharing a breaker between streaming calls and fast GETs.

Reporting only "circuit breaker open" can tempt engineers into blindly increasing retries or pools, worsening the incident.

## 18. "Business Errors" vs. "Correct HTTP Error Responses"

A 4xx response is an HTTP error from a protocol/request perspective, yet **not automatically an availability failure**. Examples:

- `400` for invalid ID: client input bug.
- `404` for nonexistent order: expected search outcome per contract.
- `409` for state mismatch: optimistic concurrency working properly.
- `422` for rule violation: server enforcing domain invariants.
- `401` for expired token: authentication/refresh fault, not server downtime.

Some 4xx statuses reflect **application contract violations** and warrant high-severity alerts. "Ignored in CB" never means "unmonitored" or "unhandled."

### 18.1. Business-Driven Fallbacks Rather Than Catch-All Exception Handlers

Use fallbacks only when contracts permit:

| Scenario | Reasonable fallback? | Warning |
| --- | --- | --- |
| Catalog GET / stale-tolerant cache | Bounded cached result allowed | Flag `stale=true`/data age |
| Order missing GET 404 | Return empty per contract | Never fabricate a dummy order |
| Payment POST timeout | **Never fake success** | Outcome uncertain; reconcile |
| 401/403 | Never reuse stale credentials | Fix permissions/controlled token refresh |
| 429 | Defer/rate limit | Respect `Retry-After`, do not retry immediately |
| Circuit breaker OPEN on read-only health | Serve snapshot/appropriate 503 | Never hide that dependency is blocked |
| Decoder schema mismatch | Usually no | Never mask major integration drift with fallbacks |

A blanket `recover(Exception e)` turns every failure—including app bugs and security failures—into fabricated success data.

## 19. Real Network Testing: `MockWebServer`, Statuses, and Timeouts

`MockRestServiceServer` verifies Spring request specs and mappings; to test socket-level I/O, cancellation, and connections, use **`MockWebServer`** or a fault-capable local HTTP server. Examples below use MockWebServer 4.12.x (`okhttp3.mockwebserver`), Spring RestClient, and JUnit 5.

### 19.1. Testing a 503 Response over an HTTP Socket

~~~java
import static org.junit.jupiter.api.Assertions.*;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;

import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.HttpServerErrorException;

class OrdersBreakerHttpIntegrationTest {

    @Test
    void recordsReal503FromLoopbackServer() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();

        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(503)
                    .addHeader("Content-Type", "text/plain")
                    .setBody("temporarily unavailable"));

            var config =
                    io.github.resilience4j.circuitbreaker
                            .CircuitBreakerConfig.custom()
                            .slidingWindowSize(4)
                            .minimumNumberOfCalls(4)
                            .failureRateThreshold(50.0f)
                            .ignoreException(
                                    OrdersFailurePolicy::ignoreForAvailability)
                            .recordException(
                                    OrdersFailurePolicy::recordAvailabilityFailure)
                            .build();

            var breaker =
                    io.github.resilience4j.circuitbreaker
                            .CircuitBreaker.of("orders-http-test", config);

            RestClient client = RestClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            OrdersGateway gateway =
                    new OrdersGateway(client, breaker);

            assertThrows(
                    HttpServerErrorException.ServiceUnavailable.class,
                    () -> gateway.getById("A-42"));

            assertEquals(1, server.getRequestCount());
            assertEquals(
                    1, breaker.getMetrics().getNumberOfFailedCalls());
        } finally {
            server.shutdown();
        }
    }
}
~~~

This test confirms a 503 **from a real loopback socket** records one failure in the breaker. Do not assume 503 triggers retries; `OrdersGateway` here attaches no retry layer. If an underlying HTTP engine auto-retries, request counts can vary—pin transport policies explicitly in production and integration tests.

### 19.2. Testing Timeouts: Failure Counts and Failure Points

Use `MockResponse.setHeadersDelay(...)` or `setBodyDelay(...)` to simulate slow servers with proper HTTP engine timeouts, then check:

1. Which network/timeout exception class the client throws.
2. Whether the breaker records failure or ignores per predicate.
3. Whether the server received the request (`getRequestCount()`).
4. Whether bodies/connections clean up after failure.
5. Whether transport/service retries run outside the breaker.

**Never rely on tiny `Thread.sleep` windows and tight millisecond assertions.** Leave wide margins between delays and timeouts, synchronize via latches where helpful, and bound overall test timeouts to prevent flaky CI runs.

### 19.3. Testing 429 with Dedicated Quotas

Under the sample policy, HTTP 429 is ignored in availability metrics. Write a 429 test verifying:

- Callers still receive the status exception or rate-limit response.
- Breaker metrics **do not** increment failed or buffered calls from 429.
- Separate RateLimiter/quota metrics increment.
- No immediate retry fires if `Retry-After` is present.
- One tenant hitting 429 does not trip the shared downstream breaker OPEN.

If adopting another policy (where 429 signals server-wide overload), update predicates and **metric names/meanings** accordingly; never let a test pass accidentally because an inner mapper swallowed the status before the breaker.

## 20. Pitfalls in Slow-Call Measurement, Timeouts, and Cancellation

Resilience components observe different signals in reactive/callback APIs:

- **TimeLimiter** can time out for the caller while background tasks/network I/O continue if cancellation is ineffective.
- **CircuitBreaker outside TimeLimiter** can record timeout errors; inside TimeLimiter it may see only upstream cancellation or miss terminal errors per operator semantics.
- **CircuitBreaker outside Retry** measures duration across multiple attempts; inside Retry it measures individual attempts.
- **Response body streaming** can stay open long-term: GET-JSON slow-call thresholds break SSE streams.
- **HTTP/2 stream cancellation** never guarantees server-side transaction rollback.
- A committed POST with a lost response **must never be blindly retried**, even when the breaker records a network failure.

To measure **HTTP call availability**, pick a boundary observing clean completion/error signals without unexplainable drops from cancellation. Correlate server-side metrics by correlation ID to verify whether side effects executed.

## 21. Distinguishing Breaker Thresholds from Retry Policies

Circuit breakers **do not re-send** requests. Retries **do not track long-term error rates to pause traffic**. Both coordinate:

| Mechanism | Question | Example |
| --- | --- | --- |
| Retry | Is this error worth **one more attempt within budget**? | GET got 503 with 2 seconds deadline left |
| Circuit breaker | Should we **keep allowing new calls** to a failing upstream? | Last 10 calls had 60% 503s |
| Bulkhead | How many calls may run concurrently? | Orders max 12 in-flight |
| RateLimiter | How many attempts may start per second? | Payments max 50 req/s |
| Timeout/deadline | When must we stop waiting? | Whole operation max 3 seconds |
| Fallback | Is a business-valid replacement outcome available? | Cached read, never fake payment success |
| Reconciliation | After a POST timeout, how do we verify the truth? | Query status by idempotency key |

**Even a well-tuned circuit breaker never makes POSTs idempotent.** When upstream returns 503 or the client times out after uploading the body, the server may have already processed it; idempotency keys and transaction lookups are business-contract necessities.

For `POST /v1/payments`, clients can attach `Idempotency-Key: payment-order-A42-v1` **only when the server enforces real deduplication contracts**. If the response drops after sending, the breaker records an I/O fault while the caller persists business state `PENDING_VERIFICATION` or `OUTCOME_UNKNOWN`, querying transaction status by operation ID before considering retries. Never generate a fresh idempotency key per attempt of the same operation, and never assume the server rolled back merely because the breaker recorded a failure.

## 22. Practical Decision Table: Which Category Counts Toward the Breaker?

Suppose two upstreams exist: **Orders** (lookup) and **Payments** (transactions). Sample policy:

| Scenario | Orders GET availability breaker | Payments POST availability breaker | Explanation |
| --- | --- | --- | --- |
| Invalid input ID before HTTP | Bypass breaker | Bypass breaker | Caller validation |
| GET order 404 | Ignore | N/A | Normal business outcome |
| POST insufficient funds (200 + code) | N/A | Do not record failure | Payment business decline |
| HTTP 400/422 | Ignore + alert on contract spike | Ignore + alert on contract spike | Request/business rules |
| HTTP 409 conflict | Ignore per contract | Ignore per idempotency/concurrency contract | Not a default outage |
| HTTP 401/403 | Ignore + security alert | Ignore + security alert | Credentials/permissions |
| HTTP 429 | Ignore + rate-limit metrics | Ignore/rate-limit; evaluate separately | Quota vs. upstream overload |
| HTTP 500 | Record (unless special contract exception) | Record yet **do not retry blindly** | Availability vs. retry are separate decisions |
| HTTP 502/503/504 | Record | Record; business outcome may be unknown | Downstream/gateway |
| Connect refused | Record | Record; inspect request progress | Network/availability |
| Read timeout after POST body | N/A | Record call failure, outcome **UNKNOWN** | CB classification does not prove business failure |
| Invalid SSL truststore | Separate metric/alert, ignore per policy | Separate metric/alert | Config/security error |
| Local pool acquire timeout | Investigate and classify separately | Investigate and classify separately | Likely local saturation |
| Circuit breaker OPEN | Not permitted, no HTTP sent | Not permitted, no HTTP sent | Protection mechanism, not new server failure |
| Bulkhead rejected | Separate metric | Separate metric | Client concurrency |
| Downstream 200 with invalid schema | May record protocol failure | May record; never fake success | Contract mismatch needs alerts |

Never rely solely on this table in real environments. Align against downstream API docs, proxy topology, timeout types, infra paths, and SLO definitions. This table is a **decision framework**, not a rigid universal taxonomy.

## 23. Common Mistakes

**"Every exception is a downstream error."** False. Validation, domain conflicts, open circuits, and pool exhaustion all throw exceptions.

**"4xx always counts as success in the breaker."** False. 404 on a mandatory endpoint can indicate broken routing/deployment; 429 can indicate overload. Contracts govern.

**"Ignored 404s lower the failure rate."** False. Ignored exceptions do not inflate the success denominator; success and ignored are distinct choices.

**"`ignoreException` swallows the exception."** False. Callers still receive the exception; only breaker metrics exclude it from rates.

**"Returning false from `recordException` means ignore."** Not necessarily. In Resilience4j, a non-ignored exception returning false from the record predicate can count as **success**. Use `ignoreException` to exclude it from sampling.

**"No need to validate inputs before CB."** Wrong. Repeated invalid inputs can trip a breaker protecting a healthy upstream.

**"RestClient throwing on 503 means it retried."** False. Status mapping is separate from retries.

**"`WebClient.exchangeToMono` automatically throws on all 5xx."** False. Your callback must handle statuses; returning `Mono.empty` makes the breaker record success.

**"HTTP 200 always means business success."** False. APIs often wrap business declines inside 200 envelope payloads.

**"Rate limiter rejections prove the server is unhealthy."** False. Requests may never have hit the network.

**"Circuit breaker OPEN is another 503 from the server."** False. OPEN rejects locally at the client with `CallNotPermittedException`.

**"Circuit breakers limit concurrency."** False. That is the job of Bulkheads/pools, even though OPEN rejects traffic.

**"Retry/CircuitBreaker ordering does not change metrics."** Wrong. One measures per attempt; the other measures logical operations including backoff.

**"Fallbacks are always safe."** False—especially turning payment timeouts into fake success.

**"Timeouts prove the server did not commit POST."** False. Client abandonment and server side effects have independent lifecycles.

**"Creating a breaker per user/Order ID isolates better."** Usually explodes breaker/metric counts, starves sample windows, and blows up cardinality.

**"Testing the config object is enough."** False. Test actual behavior, status mapping, call counts, and OPEN states.

**"Raising failure thresholds fixes all false trips."** False. Fix error classification first; raising thresholds risks hiding real outages.

## 24. Pre-Deployment Checklist

- [ ] Identified each breaker's **logical upstream** and operation class.
- [ ] Validated inputs/caller authorization **before** entering the circuit breaker.
- [ ] Documented taxonomy separating caller input, domain outcomes, upstream availability, and local infrastructure.
- [ ] Assigned **RECORD / IGNORE / SUCCESS / HANDLE_SEPARATELY** to every HTTP status and exception class.
- [ ] Defined 404, 409, and 422 semantics per endpoint contract.
- [ ] Defined 429 handling for quota vs. overload with separate rate-limiter metrics.
- [ ] Excluded 401/403 from blindly tripping availability breakers while alerting on credentials.
- [ ] Separated timeouts across pool acquire, TCP connect, read/response, and whole operation.
- [ ] Accounted for TLS trust/config errors, proxies, and cancellations.
- [ ] Used `ignoreException` to exclude non-sample exceptions rather than relying arbitrarily on `recordException(false)`.
- [ ] Configured `recordResult` or typed error mapping when HTTP clients return statuses as values.
- [ ] Explicit CB placement inside or outside Retry/TimeLimiter/Fallback with per-attempt accounting.
- [ ] Sized sliding windows, minimum calls, and failure/slow thresholds to actual traffic and SLOs.
- [ ] Configured wait durations, `HALF_OPEN` probe caps, and probe timeouts.
- [ ] Prevented unbounded immediate retries of `CallNotPermittedException` or `BulkheadFullException`.
- [ ] Enforced max attempts/deadlines, backoff/jitter, `Retry-After`, and idempotency.
- [ ] Bounded concurrency bulkheads, rate limits, and connection pools per upstream.
- [ ] Guaranteed HTTP response bodies/streams read/close/release cleanly on errors and cancellations.
- [ ] Scoped metrics by dependency and URI template—never user, order, or token.
- [ ] Tested invalid inputs send no HTTP requests and record zero breaker samples.
- [ ] Tested 404 ignored, 503 recorded, 200 success, and OPEN rejection.
- [ ] Tested 429/401, TLS errors, and pool saturation per policy.
- [ ] Tested real loopback HTTP sockets for timeouts and 503s.
- [ ] Tested lost POST responses transitioning to `OUTCOME_UNKNOWN`/reconciliation.
- [ ] Added dedicated alerts for 4xx/business-reject spikes even while breakers stay CLOSED.

## 25. Comprehensive Exercises

You are building a service integrating **Orders**, **Payments**, and **Documents**. Orders returns 404 for nonexistent IDs, Payments returns 409 for already-processed transactions, and Documents performs long streaming transfers.

1. List invalid input cases and reject them **before invoking** any breaker or HTTP client.
2. For Orders, configure a breaker ignoring 404/400/422 and recording 502/503/504 plus network timeouts. Write a test proving ignored calls do not enlarge the denominator.
3. Design a 429 policy when tenants hold separate quotas. Decide whether to count toward a system-wide breaker and justify.
4. With Spring RestClient, wrap the narrow HTTP supplier via `CircuitBreaker.decorateSupplier`; keep DB calls and local validation outside.
5. Using `MockRestServiceServer`, test 404 ignored and 503 recorded, asserting breaker metrics.
6. With 2 failures out of 4 recorded calls at a 50% threshold, verify OPEN state, `CallNotPermittedException` on subsequent calls, and zero HTTP requests sent.
7. With Spring WebClient, apply `CircuitBreakerOperator` and a `WebClientResponseException`-aware predicate; swap `onErrorResume(NotFound → empty)` positions and observe metric differences.
8. With `exchangeToMono`, parse statuses and release bodies properly; map 503 to error and 404 to empty, explaining metric consequences.
9. With a status-returning HTTP client (JDK/OkHttp), add `recordResult` failing on 503; inspect whether 404 currently counts as success or needs separate handling.
10. Place Retry both inside and outside CircuitBreaker; feed 503, 503, 200 and compare failure samples and slow-call timings.
11. Place a cached GET fallback **after** the breaker and verify the breaker still observes upstream failures.
12. Simulate pool acquire timeouts and SSL trust failures; explain why separate metrics beat blaming upstream indiscriminately.
13. Simulate a Payments POST losing its response after commit; breaker records failure while business status becomes `OUTCOME_UNKNOWN` for reconciliation.
14. Isolate Documents streaming's breaker/bulkhead so it never trips Orders GET's breaker.
15. Build a dashboard showing OPEN/HALF_OPEN state, failure/slow rates, ignored 4xx, not-permitted calls, retry attempts, pool pending, and business declines.

### Self-Check Questions

**Question 1.** Why should blank-ID input errors not count in an availability breaker?  
**Answer:** They originate from the caller/application rather than upstream health; block them before the HTTP call and breaker.

**Question 2.** Is HTTP 404 always an availability failure?  
**Answer:** No. For lookups it is an expected absence; on mandatory endpoints it may indicate routing/deployment failure. Follow the contract.

**Question 3.** Does `ignoreException` stop callers from receiving the exception?  
**Answer:** No. It only excludes the call from breaker statistics.

**Question 4.** Why does ignored differ from successful?  
**Answer:** Successful adds to the denominator and lowers the failure rate; ignored contributes neither failure nor success.

**Question 5.** If an API returns `PartnerReply(status=503)` normally, does an exception-only breaker record a failure?  
**Answer:** Not automatically. Use `recordResult` or throw a status-mapped exception before the breaker.

**Question 6.** Is a `CallNotPermittedException` during OPEN a new HTTP 503 from the server?  
**Answer:** No. The breaker rejected locally without sending a request.

**Question 7.** Does a RateLimiter rejection prove an upstream outage?  
**Answer:** No. It is a client-side quota/capacity policy applied before hitting the network.

**Question 8.** Does swapping CircuitBreaker and Retry order change metrics?  
**Answer:** Yes. CB inside Retry observes each attempt; CB outside usually observes final outcomes and backoff-inclusive duration.

**Question 9.** Why should 401/403 usually be excluded from availability breakers yet still trigger alerts?  
**Answer:** They typically reflect credential/permission issues rather than service outages; fix/refresh auth instead of tripping health circuits.

**Question 10.** Can a POST timing out after server commit count as a breaker failure and a business success simultaneously?  
**Answer:** Yes. The breaker observed an unhealthy HTTP call while the server completed the side effect. Callers need idempotency/reconciliation rather than assuming business FAILED.

> **Remember:** A circuit breaker must measure **errors within the dependency health boundary**, not every application exception. **Invalid inputs** belong blocked prior to invocation; **business outcomes** like not-found or conflicts should be expressed or ignored per contract; **5xx, connection faults, and excessive latency** represent true availability signals. Separate **ignored from successful**, control Retry/CB/Fallback ordering, and test both breaker metrics and real HTTP request counts so circuits trip accurately without hiding business truth.
