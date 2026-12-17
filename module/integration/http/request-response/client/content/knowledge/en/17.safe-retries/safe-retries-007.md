# Honoring Retry-After, Rate Limits, and Remaining Deadlines

An HTTP client may handle timeouts, retries, and connection pools cleanly yet still overload a backend service. For example, when an API returns **429 Too Many Requests** with `Retry-After: 30`, a client that immediately retries three times using a 200 ms backoff can deplete its quota further. Conversely, if a call only has 4 seconds left in its business budget, waiting 30 seconds before retrying fails to meet the user's requirement.

**Safe retries are not just about picking a retry count.** Every subsequent attempt must satisfy three conditions simultaneously: the request is safe to resend, server rate limits and wait instructions are honored, **and enough time remains** for that attempt to be useful.

This lesson belongs to the **Safe Retries** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, framed in HTTP client integration using JDK HttpClient, Spring RestClient/WebClient, and other common transports. It combines HTTP semantics, timeout budget allocation, load throttling, cancellation, observability, and network fault testing.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **429**, **503**, **`Retry-After`**, **rate-limit quota**, **backoff**, **retry budget**, and **overall deadline**.
2. Parse **`Retry-After`** in both valid forms: **delta-seconds** and **HTTP-date**; handle invalid values, past dates, and clock skew.
3. Avoid confusing `Retry-After` with provider-specific rate-limit headers.
4. Compute the earliest allowed resend timestamp and refuse retries when remaining deadline is insufficient.
5. Coordinate exponential backoff, jitter, and retry budgets without violating server wait requirements.
6. Enforce idempotency, request-body repeatability, and cancellation before every retry.
7. Implement Java 11+ and Reactor WebClient examples, distinguishing HTTP responses from network errors.
8. Test rate limits, HTTP-date headers, retry storms, clock skew, and deadlines in a simulated environment.

## 2. Four questions before deciding to retry

Follow a structured decision flow rather than merely writing `retryWhen(...)` or a `for` loop:

~~~text
Receive HTTP response or transport error
                  |
                  v
    [1] Is this failure retryable?
                  |
            No ---+--> Return error/result to caller
                  |
                 Yes
                  v
    [2] Is the request safe to replay?
                  |
            No ---+--> Stop, reconcile state
                  |
                 Yes
                  v
    [3] How long does the server ask to wait?
            Retry-After / quota / backoff
                  |
                  v
    [4] Do deadline, attempts, and retry budget suffice?
                  |
            No ---+--> Stop or return deferred result
                  |
                 Yes
                  v
       Wait without blocking event loop
                  |
                  v
       Build new request/attempt
~~~

**Crucial point:** `Retry-After` governs **wait duration**, not permission to bypass request safety. A payment-creating POST does not become idempotent just because the server returned 503. Nor is there any guarantee the server will serve the request immediately after that interval.

## 3. Distinguishing 429, 503, and common statuses

| Signal | Primary meaning | Should retry? |
| --- | --- | --- |
| **429 Too Many Requests** | Client/client group exceeded rate limit or quota | Usually consider waiting per `Retry-After`/quota, if request is replayable and deadline remains |
| **503 Service Unavailable** | Service temporarily unable to handle; may be overloaded/maintenance | May retry after server-requested interval; not all requests are safe |
| **502 Bad Gateway** | Gateway received invalid response from upstream | May consider for idempotent requests, within limits |
| **504 Gateway Timeout** | Gateway did not hear from upstream in time | Server processing state may be unclear; be extra cautious with writes |
| **408 Request Timeout** | Server did not receive full request within allowed time | Check RFC and replayability; do not apply mechanically |
| **500 Internal Server Error** | Internal error, transience unclear | Do not auto-retry all 500s |
| **401/403** | Authentication or authorization error | Do not retry immediately; fix token/permissions or stop |
| **400/422** | Invalid request/validation | Usually do not retry with same payload |
| **409/412** | State conflict or precondition failed | Follow business logic, not simple transport retry |
| **3xx + Retry-After** | Server asks for minimum wait before following redirect | Handle in redirect policy; do not treat every 3xx as a retry error |

Per RFC 6585, **429** indicates too many requests in a given amount of time; servers **may** send `Retry-After`, though it is optional. RFC 9110 specifies `Retry-After` for **503** and **3xx**. This header may appear with other statuses depending on the API, so the client needs matching policies rather than treating it as an auto-retry command for every response.

**Rate limits** differ from **concurrency limits**. A service may allow 100 requests/minute *and* only 10 in-flight requests concurrently. Even while staying under 100 requests/minute, bursting 100 requests in one second can still overload it. Combine rate limiting, concurrency limits, retry budgets, and backoff.

## 4. Retry-After per RFC 9110

The `Retry-After` field indicates the minimum time a user agent should wait before issuing a follow-up request in the server-specified context. Syntax:

~~~text
Retry-After = HTTP-date / delay-seconds
delay-seconds = 1*DIGIT
~~~

### Form 1: delta-seconds

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json

{"title":"Quota exhausted","status":429}
~~~

`Retry-After: 30` means wait **30 seconds after receiving the response**, not a Unix timestamp or milliseconds. `0` is valid, yet you should still apply backoff/jitter and admission control to prevent retry storms. Negative numbers, decimals, units like `30ms`, or strings like `30 seconds` are **invalid** under this grammar.

### Form 2: HTTP-date

~~~http
HTTP/1.1 503 Service Unavailable
Date: Fri, 11 Dec 2026 08:00:00 GMT
Retry-After: Fri, 11 Dec 2026 08:01:30 GMT
~~~

This is an **absolute date-time**, not a client-relative interval. If client and server clocks match and the response arrives near 08:00:00 GMT, the client must wait roughly 90 seconds.

**Watch out for clock skew:** if the client clock runs fast or slow relative to the server, `Retry-After date - Instant.now()` can misestimate. The response `Date` header can help estimate skew; real networks also introduce transit latency and caching. Never assume both sides' clocks are perfectly synchronized. For critical APIs, prefer **delta-seconds** when provided, or normalize HTTP-date into a duration at receipt time and wait using a **monotonic clock**.

### Which values should not be used directly?

| Received header | Recommended handling |
| --- | --- |
| `Retry-After: 12` | Wait at least 12 seconds; check deadline |
| `Retry-After: 0` | May consider retrying immediately per server, while still applying jitter/admission |
| Future HTTP-date | Compute wait duration and control for clock skew |
| Past HTTP-date | Minimum wait 0; still apply local backoff if needed |
| Negative/decimal/garbage string | Treat as invalid; do not default to wait=0 and flood retries |
| Huge number causing overflow | Do not wrap negative/0; best not to schedule retry in current workflow |
| Conflicting multiple values | Do not pick one arbitrarily; treat as untrustworthy and fail closed per policy |

**Rule:** `Retry-After` is a **minimum wait**, not the client's own deadline. If the server tells you to wait longer than your business deadline, **stop retrying now**, return info to the caller, or move to an appropriately managed delayed workflow. Never truncate `Retry-After: 120` down to 5 seconds just because the client has `maxBackoff=5s` and resend after 5 seconds.

## 5. Parsing Retry-After in Java with proper bounds

The Java 11+ example below converts valid values into a `Duration`. For HTTP-date syntax, it supports the common **IMF-fixdate**; RFC 9110 also requires recipients to recognize two obsolete HTTP-date formats for legacy compatibility, so systems interacting with legacy servers can add a dedicated spec-compliant parser.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Optional;

public final class RetryAfterParser {
    private RetryAfterParser() {}

    /**
     * Empty means the header is absent or unparseable.
     * Callers MUST distinguish these two cases.
     */
    public static Optional<Duration> parse(
            String rawHeader, Instant receivedAt) {

        if (rawHeader == null || rawHeader.trim().isEmpty()) {
            return Optional.empty();
        }

        String value = rawHeader.trim();
        if (value.matches("[0-9]+")) {
            try {
                return Optional.of(
                        Duration.ofSeconds(Long.parseLong(value)));
            } catch (NumberFormatException tooLarge) {
                // Exceeds long range: cannot safely schedule in this example.
                return Optional.empty();
            }
        }

        try {
            Instant retryAt = ZonedDateTime.parse(
                    value, DateTimeFormatter.RFC_1123_DATE_TIME)
                    .toInstant();
            Duration delay = Duration.between(receivedAt, retryAt);
            return Optional.of(delay.isNegative()
                    ? Duration.ZERO : delay);
        } catch (DateTimeParseException invalidDate) {
            return Optional.empty();
        }
    }
}
~~~

Example:

~~~java
Instant receivedAt = Instant.parse("2026-12-11T08:00:00Z");

System.out.println(RetryAfterParser.parse("120", receivedAt));
// Optional[PT2M]

System.out.println(RetryAfterParser.parse(
        "Fri, 11 Dec 2026 08:01:30 GMT", receivedAt));
// Optional[PT1M30S]

System.out.println(RetryAfterParser.parse("-1", receivedAt));
// Optional.empty
~~~

**Warning:** `Optional.empty` means "absent **or** parse error" in this simple helper. The calling layer must know whether the header was present. A safe policy could be: if **absent**, apply local backoff; if **present but unparseable**, stop retrying or report an upstream config error, **never** interpret it as a 0-second wait. Before using in production, add legacy HTTP-date support if needed and test multiple headers, numeric extremes, and timezone/clock-skew cases.

## 6. Rate limits are scoped budgets

Servers rarely enforce quotas solely by IP address. Limits can be partitioned by:

- **API key** or integration application credential.
- **User/tenant** or customer account.
- **Endpoint, resource, HTTP method**, or API group.
- **Service cluster/region** or combinations of multiple windows (1 second, 1 minute, 1 day).
- **Request cost:** an expensive search request may consume more quota units than a lightweight GET.

Therefore, the client must know the **rate limiter's key**. A JVM-global limiter may be overly strict when tenants have independent quotas. Conversely, each instance running its own 50 req/s limiter can generate **500 req/s** when 10 replicas share one API key with a 50 req/s quota.

### Rate vs. burst vs. concurrency

| Mechanism | Unit | Protects against |
|---|---|---|
| **Token bucket** | Tokens replenished over time, with burst capacity | Request rate/quota units and bursts |
| **Leaky bucket / pacing** | Steady queue drain rate | Smooths traffic spikes toward upstream |
| **Fixed/sliding window** | Requests per time window | Quotas per second/minute/hour |
| **Semaphore/concurrency limiter** | In-flight active requests | Concurrent resources on both client and server |
| **Retry budget** | Retries per window or ratio relative to primary calls | Prevents retry traffic from amplifying incidents |

Server-side rate limits and proactive client-side limiters **complement each other**. A well-behaved client does not wait until receiving 429 to start pacing traffic.

## 7. Rate-limit headers you may encounter

Many existing APIs use custom headers such as:

~~~http
HTTP/1.1 200 OK
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 7
X-RateLimit-Reset: 1796976000
~~~

**Do not infer the unit of `X-RateLimit-Reset` from the header name.** One provider uses Unix epoch seconds, another uses remaining seconds, milliseconds, or a string timestamp. Both `X-RateLimit-*` and partitioning rules vary across APIs. Read the **provider's contract** and build an API-specific adapter.

### IETF `RateLimit` and `RateLimit-Policy`

As of **20/11/2026**, **draft-ietf-httpapi-ratelimit-headers-12** remains an **active Internet-Draft**, *not yet a published standard RFC*. The draft describes two fields: `RateLimit-Policy` (quota policy) and `RateLimit` (currently usable capacity). Syntax example from draft -12:

~~~http
HTTP/1.1 200 OK
RateLimit-Policy: "burst";q=100;w=60
RateLimit: "burst";a=7;w=12
~~~

In this draft version:

- `q` in **RateLimit-Policy** represents the allocated quota units.
- `w` in the policy describes the window, typically in seconds.
- `a` in **RateLimit** represents remaining available quota for that policy.
- `w` in RateLimit describes the effective window; **do not assume it is an absolute reset timestamp**.
- Syntax uses **HTTP Structured Fields**, not merely renamed `X-RateLimit-Remaining` strings.

Earlier draft versions used different parameter names. Do not write a generic parser claiming "standards compliance" when the real API server uses another draft version or custom headers. If using draft fields, **pin the semantic version** per contract and run compatibility tests.

### When both `Retry-After` and `RateLimit` are present

Draft -12 specifies **`Retry-After` takes precedence** when present alongside `RateLimit`. Practically: if `RateLimit` still shows remaining quota while the server sends `Retry-After: 30`, the client **must not** use the positive quota as an excuse to resend within those 30 seconds.

Conversely, `RateLimit: ...;a=0;w=30` **does not share identical syntax** with `Retry-After: 30`. A client should proactively throttle/wait per confirmed quota policy without mechanically converting every `w` into `Retry-After`.

## 8. When may the next request be sent?

Suppose attempt \(k\) just received a response. Let:

- \(D_s\): server-specified minimum wait via `Retry-After`, if present.
- \(D_b\): local exponential backoff with jitter.
- \(D_q\): wait time computed by the local rate limiter/quota policy.
- \(T_r\): workflow's **remaining budget** measured by monotonic clock.
- \(T_m\): **minimum useful execution margin**, a realistic buffer for the new attempt.

When all three delays are valid and applicable, a conservative strategy is:

\[
D_{\text{wait}} = \max(D_s, D_b, D_q)
\]

If `Retry-After` is absent, omit \(D_s\) from the calculation; if present yet invalid, apply a dedicated error policy. Never take `min(D_s, D_b)` because that could send the request **earlier** than the server permits.

Only retry when:

\[
D_{\text{wait}} + T_m < T_r
\]

and attempts, retry budget, concurrency permits, and safe request replayability all still hold.

This is a **feasibility condition**, not a promise that the next attempt will succeed in the remaining time. If upstream has a P95 response time of 3 seconds, a 500 ms remaining budget is practically useless even when `Retry-After` is 0.

### Decision examples

| Retry-After | Backoff/jitter | Quota wait | Remaining | Margin | Decision |
| ---: | ---: | ---: | ---: | ---: | --- |
| 2 s | 0.4 s | 0 s | 10 s | 1 s | Wait at least 2 s, retry |
| 30 s | 1 s | 0 s | 5 s | 1 s | **Do not retry** in this call |
| Absent | 0.8 s | 3 s | 8 s | 1 s | Wait at least 3 s |
| 0 s | 0.2 s | 0 s | 0.15 s | 0.1 s | **Do not retry** |
| 5 s | 1 s | 0 s | 5 s | 0.5 s | **Do not retry**, even though wait equals 5 s |

If the server provides a reset timestamp whose unit the client does not know clearly, never guess the wait duration to bypass quotas. Use tested adapters or hold requests in a throttled queue per known contract.

## 9. Absolute deadlines and monotonic clocks

**Overall deadline** is the final point at which the caller still accepts a result. A single send's **request timeout** and transport's **read timeout** do not necessarily cover retry/backoff waits or other processing steps.

~~~text
Workflow: 8-second total deadline

0 s        1 s          4 s        6 s       8 s
|----------|------------|----------|---------|
  Attempt 1   Retry-After=3 s       Attempt 2
                   |
           If < minimum margin left:
           do not start new attempt
~~~

Track budget with a monotonic clock:

~~~java
long startedNanos = System.nanoTime();
long budgetNanos = java.time.Duration.ofSeconds(8).toNanos();

// Measure elapsed within the same process using System.nanoTime(),
// never use System.currentTimeMillis() to measure wait intervals.
long elapsedNanos = System.nanoTime() - startedNanos;
long remainingNanos = budgetNanos - elapsedNanos;

if (remainingNanos <= 0L) {
    // Budget expired: do not send new attempt.
}
~~~

`System.nanoTime()` is not a UTC timestamp and must never be transmitted raw across the network. If a deadline is propagated across services, use a consistent format (e.g., a UTC timestamp + clock-skew margin, or remaining duration recomputed at each hop) and establish a local monotonic anchor in the receiving process. Do not call `Thread.sleep` on Spring WebClient's event loop; use `Mono.delay`/schedulers or async timers.

### Subtracting budget across retries

A standard approach:

1. Capture the overall deadline before the first request begins.
2. Before each attempt, compute remaining budget.
3. Cap the attempt's connect/response timeout **at or below** remaining budget, remembering component timeouts do not sum to the overall deadline.
4. On 429/503, read `Retry-After`, verify resend safety, and compute the wait.
5. If wait + minimum margin exceeds remaining budget, do not schedule a retry.
6. After waiting, **recalculate remaining budget**; timers and schedulers can wake up late.
7. When caller cancels or deadline expires, abort backoff and create no further requests.

### When deadline is shorter than Retry-After

Do not overwrite the header or silently wait past the deadline. Depending on the application contract, you can:

- Return a "temporarily unable to complete within budget" error to the caller, including normalized `retryAfter` **if safe to disclose**.
- Return a cached result if the business tolerates that staleness.
- Offload the work to a **durable queue** with its own retry/backoff flow and state tracking, only when architecture and business rules allow.
- Pause API calls at a shared rate limiter so other requests do not trigger additional 429s.

**Never** keep an HTTP request open for 30 minutes waiting out Retry-After when the user-facing contract only allows 3 seconds.

## 10. Jittered backoff without violating server minimums

Without server guidance, exponential backoff slows retries during transient failures:

\[
B_k = \min(B_{\max}, B_0 \times 2^{k-1})
\]

Where \(B_0\) is the base delay for the first retry and \(B_{\max}\) is the local backoff ceiling. Avoid unbounded exponentials overflowing on large `k`; in practice, cap attempts.

**Full jitter** uniformly samples within \([0, B_k]\), reducing synchronized retries. Under heavy traffic, consider a small floor (e.g., tens of milliseconds) if policy permits to prevent thousands of clients sampling near-0 delays.

When the server supplies a valid Retry-After:

~~~text
serverWait   = 30 seconds
localBackoff = 800 ms (already jittered)
quotaWait    = 0

effectiveWait = max(30s, 800ms, 0) = 30 seconds
~~~

You can add **positive jitter** after 30 seconds (e.g., 0–500 ms) to prevent thundering herds; never subtract jitter to send before the minimum wait. Any added jitter must still fit within the deadline.

### Why not use min(Retry-After, maxBackoff)?

~~~text
Retry-After: 120
maxBackoff: 5 seconds

WRONG: wait min(120, 5) = 5 seconds and retry
RIGHT: either wait >= 120 seconds (if budget allows),
       or STOP retrying in the current workflow.
~~~

`maxBackoff` is a ceiling on **client-chosen backoff**, not permission to override the server's minimum wait directive.

## 11. Retry budgets and preventing retry storms

Suppose a cluster has **100 instances**, each with **20 active requests**, each retrying up to **3 times**. If all encounter 503 and retry in step, the system can generate thousands of extra attempts precisely when the server is resource-starved.

Defensive layers to combine:

| Mechanism | Protects against |
|---|---|
| **maxAttempts** | A single logical request retrying infinitely |
| **overall deadline** | Retries/backoff exceeding caller SLA |
| **exponential backoff + jitter** | Synchronized retries after an outage |
| **partitioned rate limiter** | New + retried requests collectively breaching upstream quota |
| **concurrency limiter/semaphore** | Too many in-flight requests |
| **retry budget** | Excess retries relative to primary traffic |
| **circuit breaker** | Continuously calling an upstream failing en masse |
| **load shedding/bounded queue** | Retry wait queues growing unbounded |

An example policy is "retry attempts in a 1-minute window do not exceed 10% of accepted primary calls," though **10% is merely illustrative** and must be measured. Retry budgets should be shared at service/quota boundaries rather than accidentally multiplied across layers.

### Avoid multi-layer retries simultaneously

~~~text
API Gateway: retry 2 times
    |
Service A: retry 2 times
    |
HTTP Client B: retry 2 times

Worst-case transmissions downstream:
3 x 3 x 3 = 27 attempts for one logical operation
~~~

Pick **one layer to own primary retries** or manage a cross-layer retry budget/deadline. If internal retries exist in the HTTP client, load balancer, or proxy, account for them in your plan. A 429 response may signal a need to **reduce** concurrency/rate, not to "keep trying harder."

## 12. Do not retry when the request cannot be replayed safely

Safety depends on **HTTP method**, **API contract**, **body**, and **server processing state**:

| Situation | Practical rule |
|---|---|
| Read-only GET/HEAD | Usually suitable for transient retries, though verify the API has no side effects |
| PUT replacing resource | Idempotent per HTTP semantics when server complies; still check version/ETag and concurrency |
| DELETE | Semantically idempotent, though subsequent responses may vary |
| POST creating order/payment | Do not retry blindly; requires **`Idempotency-Key`** or state reconciliation |
| PATCH partial update | Not idempotent by default; depends on patch operation |
| Upload using one-shot InputStream | May not be **repeatable**; retrying may send an empty/incomplete body |
| Request with expired token | Handle auth/token refresh; do not retry like a standard 503 |

### Payment scenario

~~~text
Client POST /payments  -> Server recorded payment successfully
Client <- TCP reset before response

Client did not receive 201, yet server processed it.
If client retries as a new payment without deduplication:
     risk of charging a second time.
~~~

A safe design typically:

1. Generates a durable **idempotency key** for a single logical payment operation.
2. Sends the same key when retrying **only per server contract**.
3. On timeout, queries status via request ID/business key or reconciliation workflow.
4. Never resends with a new key for the same business operation.
5. Ensures the server retains results/idempotency records long enough and within the proper tenant scope.

`Retry-After` does not solve transaction consistency; it only throttles the timing of the next attempt.

## 13. JDK HttpClient example: Retry-After + remaining deadline

This Java 11+ example illustrates an **idempotent GET**, retrying only **`429`/`503`** statuses. Each try uses `sendAsync()`, while the outer method awaits the result bounded by **remaining budget**. Because the example only inspects status/headers, it uses `BodyHandlers.discarding()`, consuming the body without buffering into RAM.

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class SafeJdkRetry {

    public static HttpResponse<Void> get(
            HttpClient client,
            URI uri,
            Duration budget,
            int maxAttempts) throws IOException, InterruptedException {

        if (maxAttempts < 1
                || budget.isNegative()
                || budget.isZero()
                || budget.compareTo(Duration.ofMinutes(10)) > 0) {
            throw new IllegalArgumentException("Invalid retry policy");
        }

        final long budgetNanos = budget.toNanos();
        final long startedNanos = System.nanoTime();
        final long minimumMarginNanos =
                Duration.ofMillis(100).toNanos();

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            long remaining = budgetNanos
                    - (System.nanoTime() - startedNanos);
            if (remaining <= 0L) {
                throw new HttpTimeoutException("Overall deadline exceeded");
            }

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofNanos(remaining))
                    .header("Accept", "application/json")
                    .GET()
                    .build();

            CompletableFuture<HttpResponse<Void>> pending =
                    client.sendAsync(
                            request,
                            HttpResponse.BodyHandlers.discarding());

            HttpResponse<Void> response;
            try {
                response = pending.get(
                        remaining, TimeUnit.NANOSECONDS);
            } catch (TimeoutException timeout) {
                pending.cancel(true);
                throw new HttpTimeoutException("Overall deadline exceeded");
            } catch (InterruptedException interrupted) {
                pending.cancel(true);
                Thread.currentThread().interrupt();
                throw interrupted;
            } catch (ExecutionException failure) {
                Throwable cause = failure.getCause();
                if (cause instanceof IOException) {
                    throw (IOException) cause;
                }
                throw new IOException("HTTP exchange failed", cause);
            }

            int status = response.statusCode();
            boolean retryable = status == 429 || status == 503;
            if (!retryable || attempt == maxAttempts) {
                return response;
            }

            List<String> values = response.headers()
                    .allValues("Retry-After");
            if (values.size() > 1) {
                // Multiple values: do not guess which to pick.
                return response;
            }

            String raw = values.isEmpty() ? null : values.get(0);
            Optional<Duration> serverWait =
                    RetryAfterParser.parse(raw, Instant.now());
            if (raw != null && !serverWait.isPresent()) {
                // Header present but malformed: fail closed.
                return response;
            }

            long exp = Math.min(2_000L, 200L << Math.min(attempt - 1, 3));
            long jitterMillis =
                    ThreadLocalRandom.current().nextLong(50L, exp + 1);
            Duration backoff = Duration.ofMillis(jitterMillis);
            Duration wait = serverWait.isPresent()
                    && serverWait.get().compareTo(backoff) > 0
                    ? serverWait.get()
                    : backoff;

            remaining = budgetNanos
                    - (System.nanoTime() - startedNanos);
            if (remaining <= minimumMarginNanos
                    || wait.compareTo(
                            Duration.ofNanos(
                                    remaining - minimumMarginNanos)) >= 0) {
                // Do not shorten Retry-After just to force a resend.
                return response;
            }

            TimeUnit.NANOSECONDS.sleep(wait.toNanos());
        }

        throw new IllegalStateException("Unreachable");
    }
}
~~~

**Scope to understand accurately:**

- `RetryAfterParser` is the full helper from section 5, placed in the same package when running.
- Code only retries **HTTP 429/503 for GET**; intentionally does not auto-retry connection errors or POST.
- `pending.get(remaining, ...)` limits **how long the caller waits** per attempt; `pending.cancel(true)` requests cancelling the exchange but does not prove the server stopped processing.
- When `Retry-After` is too long or invalid, the code **returns the 429/503 response** to the caller rather than sending early. The service layer can map that response into a business error or deferred-retry notice.
- The example does not account for DTO processing time after returning; if the SLA includes that step, an outer deadline must wrap the entire workflow.
- If you need to read the error body, choose another BodyHandler, bound byte size, and ensure body consumption/closing. `discarding()` deliberately drops the body.
- Blocking a thread via `pending.get` fits synchronous clients; in reactive pipelines, use async timers instead of blocking the event loop.

### Why check the deadline both before and after backoff?

Real timers can fire late due to GC, thread scheduling, or host overload. Having 5 seconds left after an attempt does not guarantee 1 second remains after sleeping 4 seconds. **Recompute remaining budget** before the next attempt instead of only subtracting planned backoff on paper.

## 14. Spring WebClient: retrying without blocking the event loop

With **WebClient**, you can use `retrieve().onStatus(...)` to turn HTTP 429/503 into an error signal carrying retry metadata, then orchestrate via Reactor `Retry.from(...)`. Crucially, **place `timeout(total)` outside `retryWhen(...)`** so delays/backoffs remain inside the budget.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.Optional;

import org.springframework.http.HttpHeaders;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public final class CatalogRetryClient {
    private final WebClient webClient;

    public CatalogRetryClient(WebClient webClient) {
        this.webClient = webClient;
    }

    public Mono<String> fetchProduct(long id) {
        final Duration total = Duration.ofSeconds(8);

        return Mono.defer(() -> {
            final long startedNanos = System.nanoTime();

            return webClient.get()
                    .uri("/v1/products/{id}", id)
                    .retrieve()
                    .onStatus(status ->
                                    status.value() == 429
                                            || status.value() == 503,
                            response -> {
                                int code = response.statusCode().value();
                                String raw = response.headers()
                                        .asHttpHeaders()
                                        .getFirst(HttpHeaders.RETRY_AFTER);
                                return response.releaseBody().thenReturn(
                                        new Throttled(code, raw));
                            })
                    .bodyToMono(String.class)
                    .retryWhen(Retry.from(signals ->
                            signals.concatMap(signal -> {
                                Throwable error = signal.failure();
                                if (!(error instanceof Throttled)
                                        || signal.totalRetries() >= 2) {
                                    return Mono.error(error);
                                }

                                Throttled throttled = (Throttled) error;
                                String raw = throttled.retryAfter;
                                Optional<Duration> serverWait =
                                        RetryAfterParser.parse(raw, Instant.now());
                                if (raw != null && !serverWait.isPresent()) {
                                    return Mono.error(error);
                                }

                                // Sample local backoff: 200 ms then 400 ms.
                                Duration backoff = signal.totalRetries() == 0
                                        ? Duration.ofMillis(200)
                                        : Duration.ofMillis(400);
                                Duration delay = serverWait.isPresent()
                                        && serverWait.get().compareTo(backoff) > 0
                                        ? serverWait.get() : backoff;

                                long remain = total.toNanos()
                                        - (System.nanoTime() - startedNanos);
                                long margin = Duration.ofMillis(200).toNanos();
                                if (remain <= margin ||
                                        delay.compareTo(
                                                Duration.ofNanos(
                                                        remain - margin)) >= 0) {
                                    return Mono.error(error);
                                }
                                // Mono.delay uses a scheduler, not Thread.sleep.
                                return Mono.delay(delay);
                            })))
                    // Timeout sits OUTSIDE retry: bounds backoff too.
                    .timeout(total);
        });
    }

    private static final class Throttled extends RuntimeException {
        private final String retryAfter;

        private Throttled(int status, String retryAfter) {
            super("HTTP " + status + " throttled");
            this.retryAfter = retryAfter;
        }
    }
}
~~~

**Limitations of this example:**

- `RetryAfterParser` is the helper from section 5. `Mono.defer` creates a **per-subscription** deadline, avoiding sharing timestamps across callers.
- `onStatus` consumes/releases the body on the 429/503 branch and emits a normalized error. Never read the body once to log and then hand `ClientResponse` downstream to decode a second time.
- `Retry.from` here uses fixed backoff **without jitter** for brevity; production must add jitter and a local quota limiter.
- Other statuses still follow WebClient `retrieve()`'s default handling. DNS/TLS errors are not retried in this snippet.
- `timeout(total)` emits an error signal if the entire Mono fails to complete within budget, requesting downstream cancellation; it does not roll back work executed on the server.
- If the server requests 30 seconds inside an 8-second workflow, the filter emits the 429/503 error rather than resending at 8 seconds or exceeding the deadline.

### Why not retry HTTP 429 with retryWhen directly after exchange?

At the `ExchangeFilterFunction` layer, `next.exchange(request)` normally emits `ClientResponse` as an **onNext** for 429 or 503, not an `onError`. A `retryWhen` reacting only to **onError** will not automatically retry these HTTP statuses. You must classify and map statuses to error signals at the appropriate layer; using `retrieve().onStatus(...)` above is one approach.

## 15. Spring RestClient, Apache HttpClient 5, OkHttp, and OpenFeign

Honoring `Retry-After` is an **application/HTTP integration policy responsibility**, not guaranteed by default across all libraries.

| Client | Accessing status/headers | Where to place retry policy |
| --- | --- | --- |
| **JDK HttpClient** | `HttpResponse.statusCode()`, `headers().firstValue(...)` | Sync/async wrapper, deadline + scheduler |
| **Spring RestClient** | `exchange(...)` or status handler, `ClientHttpResponse.getHeaders()` | Dedicated decorator/call policy; define body lifecycle explicitly |
| **Spring WebClient** | `ClientResponse.statusCode()`, `headers()` | `onStatus` + `retryWhen`, outer deadline over full pipeline |
| **Apache HttpClient 5** | Classic/async response code and headers | Retry strategy/custom execution layer; verify transport and body repeatability |
| **OkHttp** | `Response.code()`, `Response.header("Retry-After")` | Interceptor/call coordinator with timeout budget; avoid `Thread.sleep` in wrong layer |
| **Spring Cloud OpenFeign** | `FeignException`/`Response`, ErrorDecoder/Retryer | Retryer or service layer supporting Retry-After, respecting Spring Cloud config |

Typical traps:

- **Spring RestClient** synchronous: never retain `ClientHttpResponse` or its body stream after `exchange` completes. Extract status and `Retry-After` metadata inside the callback.
- **OpenFeign**: Spring Cloud OpenFeign typically configures `Retryer.NEVER_RETRY` by default, unlike standalone Feign. Never assume every Feign client automatically honors 429/Retry-After.
- **Apache HttpClient 5** has customizable retry strategies and may auto-retry certain transport/status cases per config. Check **actual** attempt counts so they do not stack with application retries.
- **OkHttp** can automatically recover from certain connection errors and redirects per config. `callTimeout` bounds one OkHttp `Call`, whereas an **outer retry loop creating new Calls** needs a separate overall deadline to bound the whole sequence.
- Across all libraries, if the server-requested delay exceeds remaining deadline, never shorten it to try early. Return status or offload to another workflow with appropriate permissions and limits.

## 16. Calculation examples: three retry timelines

### A. HTTP 429, server asks for 12 seconds, caller has 5 seconds left

~~~text
T0          Server: HTTP 429, Retry-After: 12
T0+0.1s     Client only has ~5 seconds of budget left
            -> Waiting 12 seconds would exceed deadline
            -> DO NOT retry now, do not shorten to 4 seconds
            -> Return error/deferred state with useful metadata
~~~

Here you must **honor the deadline and skip retrying**, rather than optimizing to squeeze in another request.

### B. HTTP 503, server asks for 2 seconds, 9 seconds left

~~~text
Attempt 1:  1.0 s -> 503 + Retry-After: 2
Wait:       max(2 s, jitter 0.3 s, quotaWait 0) = 2 s
Remaining:  ~6 seconds left
Attempt 2:  can try if request is replay-safe and margin suffices
~~~

If requests from thousands of instances all wait exactly 2 seconds, **add positive jitter** after the minimum wait and keep a local limiter to avoid creating a new traffic spike.

### C. No Retry-After, quota at 0, 20-second deadline

If the API explicitly documents quota reset in 15 seconds **per clear contract**, the client can schedule waiting at least 15 seconds plus burst protection. If policy requires a 6-second minimum margin, then:

\[
15 + 6 = 21 > 20
\]

Do not retry within that workflow, even without a `Retry-After` header and even if local backoff is only 500 ms. **Quota wait** is also a time constraint that must be honored.

## 17. Proactive traffic throttling workflow

Do not wait for 429 before throttling. A coordinated strategy:

1. **Partition limiters:** by API key/tenant/endpoint or quota partition defined by the provider.
2. **Before sending:** acquire quota token and concurrency slot; if unavailable, queue boundedly or reject early.
3. **On 2xx:** update estimated remaining quota if headers are trustworthy and contract is clear.
4. **On 429:** record overload, apply `Retry-After`, and reduce new request rate for that partition.
5. **On 503:** restrict retries, use backoff+jitter, and trip circuit breaker if failures spread.
6. **When deadline is nearly gone:** do not consume a quota token for a request that cannot finish usefully.
7. **On client cancel:** release concurrency permit and cancel timers/queues.
8. **When quotas change:** update rate limiters without spiking requests past the new policy.

### Key rules for multi-replica deployments

Suppose **API key quota = 600 requests/minute**, and the app runs 5 replicas:

- Five independent limiters each set to 600 req/min can produce **3,000 req/min** total and trigger 429s.
- Static splitting to 120 req/min per instance wastes quota if one instance goes down temporarily.
- Use a **distributed limiter**, quota allocator, or monitored budget distribution; choice depends on cost, reliability, and business needs.

Distributed rate limiters do not completely eliminate network races or dynamic quota changes; keep a safety margin, use `Retry-After` as feedback, and measure 429s per partition.

## 18. Testing: headers, deadlines, quotas, and idempotency

Use a mock HTTP server/proxy able to control responses, timing, and send rates. For parsing/backoff logic, design **`Clock`**, monotonic tickers, and schedulers to be swappable with fakes/virtual time so tests never sleep 30 real seconds.

| Scenario | Simulated data | Expected |
|---|---|---|
| 429 with delta-seconds | `Retry-After: 5` | No retry earlier than 5 seconds |
| 503 with HTTP-date | Valid Date and Retry-After | Convert date to wait, compensate clock skew per policy |
| 429 missing header | No Retry-After | Use local backoff + quota limiter; do not spam |
| 429 malformed header | `Retry-After: banana` | Do not interpret as 0 and retry immediately |
| Huge numeric header | Seconds causing overflow | Do not overflow negative; refuse retry |
| Past date header | Date before response | Minimum wait 0, still obey backoff |
| Duplicate/conflicting headers | Two different Retry-After values | Fail closed or clear deterministic policy |
| Retry-After 120 | 4-second remaining deadline | No retry |
| Retry-After 0 | 200 ms backoff | Wait at least local backoff |
| 2xx low remaining quota | `a=2` or X-RateLimit-Remaining=2 | Pace down before hitting 429 if contract supports |
| Both RateLimit and Retry-After | Positive quota, Retry-After 30 | Do not bypass 30-second wait requirement |
| Ambiguous reset header | Unclear timestamp/seconds value | Do not guess unit |
| Multiple replicas sharing one API key | Shared quota | Total traffic does not multiply by replica count |
| Retry after TCP reset on POST | Server already wrote transaction | No duplicate without idempotency |
| Retry when request body is non-replayable | Single-read InputStream | Do not resend broken body |
| Caller cancels during backoff | Cancel Mono/future | No new requests appear after cancel |
| Retry budget exhausted | Exceeded cluster-wide retry threshold | Reject new attempt; prioritize primary traffic |
| Repeated HTTP 429 | Consecutive 429 responses | Max attempts/deadline honored |
| HTTP 401/403 | Invalid token or permissions | Do not retry as rate limit |
| Large response body | 429 with large body | Bounded read/release, no connection leak |

### Testing timing without depending on the Internet

For pure wait-calculation code, pass a fixed `Instant` and fake monotonic ticker. With Reactor, use `StepVerifier.withVirtualTime` for `Mono.delay`/backoff controlled by Reactor's scheduler. For real transport timeouts/DNS/TLS, use a mock server or integration test; fake exchanges do not accurately model TCP, proxies, or flow control.

Do not merely assert "retried 3 times." Assert **spacing between attempts is at least `Retry-After`**, no request exceeds the deadline, zero duplicate side effects occur, no body/connection leaks happen, and all attempts are instrumented.

## 19. Observability and diagnosing retry storms

Monitor these metrics:

- **Primary calls** and **retry attempts** separately; retry rate by endpoint/quota partition.
- **HTTP statuses** 429/503/502/504; never log every timeout as HTTP 500.
- **Server-sourced delays** (`Retry-After`) and **local delays** (backoff/quota wait), normalized to durations.
- **Remaining deadline** when deciding to retry and stop reasons: deadline, max attempts, invalid header, unsafe request, quota, cancellation.
- **Queue depth**, concurrent in-flight, active rate-limiter permits, and shed requests.
- **Time to response headers**, body read duration, and pool wait.
- **Circuit-breaker state**, retry budget, and retries performed silently by client transports.

Metric tags should use low-cardinality endpoint templates, service names, and error groups—never raw URLs/queries, user IDs, tokens, or idempotency keys. Error logs should capture **controlled** request/correlation IDs alongside status and retry decision category. Never log `Authorization`, `Cookie`, `Proxy-Authorization`, or bodies containing personal data.

A useful alert is: **429s rising + retry rate rising + pending pool rising**. Merely increasing `maxConnections` or shrinking backoff to "clear" the alert pushes even more requests into an overloaded service.

## 20. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Ignoring Retry-After on 429 | Violates wait instruction; worsens rate-limit errors | Parse and apply minimum wait |
| Accepting Retry-After only as an integer | Drops valid HTTP-dates | Support RFC 1123 dates and legacy forms as needed |
| Treating Retry-After as Unix epoch | Misreads delta-seconds or HTTP-date | Distinguish both grammars |
| Truncating long Retry-After to short maxBackoff | Resends earlier than server permits | Stop retrying if deadline is insufficient |
| Taking min(server wait, jitter) | May violate minimum wait | Take max; optionally add positive jitter |
| Converting X-RateLimit-Reset to seconds automatically | Provider may use epoch/milliseconds | Use contract-specific adapter |
| Treating IETF RateLimit draft as finalized RFC | Syntax/semantics can still change | Pin draft version and test |
| Limiting retries only per instance | Aggregate replicas still breach quota | Use distributed quota/coordination |
| Retrying every POST on 503 | Can create duplicate transactions | Idempotency/reconciliation |
| Retrying non-repeatable streaming requests | Subsequent body is invalid | Retry only when body is replayable |
| Putting per-attempt timeout and treating as total | Total attempts + backoff exceed SLA | Overall deadline outside retry |
| Thread.sleep on Reactor event loop | Blocks I/O, triggers cascading timeouts | `Mono.delay` or scheduler |
| Failing to release 429 body | Holds connections/streams, stalls pool | Consume/release/close properly per lifecycle |
| Ignoring Retry-After when quota is positive | May violate server minimum wait | Prioritize Retry-After |
| Uncoordinated multi-layer retries | Attempts multiply | Single retry owner or shared budget |
| Cancelling client and assuming server rolled back | Business outcome may be committed | Idempotency and reconciliation |

## 21. Production checklist

- [ ] Policy distinguishes 429/503 from permanent errors, 3xx redirects, and transport errors.
- [ ] `Retry-After` accepts delta-seconds and HTTP-date; handles invalid, multiple, overflow, and clock skew.
- [ ] When server wait exceeds deadline, **never** resend early.
- [ ] Monotonic overall deadline enforced and remaining budget rechecked before every attempt.
- [ ] Minimum useful margin, max attempts, retry budget, and backoff+jitter configured.
- [ ] Local rate limiter accounts for both primary calls and retries.
- [ ] Quota partitioned accurately by API key/tenant/route and not multiplied across replicas.
- [ ] Distinguishes RateLimit draft, X-RateLimit headers, and provider-specific contracts.
- [ ] When both `Retry-After` and quota hints appear, server wait instruction takes precedence.
- [ ] POST/PATCH/streaming have explicit replay-safety policies; write operations have idempotency or reconciliation.
- [ ] Cancellation handled and response bodies closed/released across all branches.
- [ ] Does not blindly retry all DNS/TLS/authorization errors.
- [ ] Tests cover 429/503 with valid, invalid, past-date headers, tight deadlines, and multi-replica traffic.
- [ ] Metrics separate primary/retry, serverWait/localBackoff/quotaWait, and stop reasons.
- [ ] Logs/metrics mask tokens, cookies, raw bodies, and sensitive parameters.

## 22. Self-check questions

1. Server returns HTTP 429 and `Retry-After: 30`. Client has 5 seconds until deadline: should it retry after 5 seconds?
2. Is `Retry-After: Fri, 11 Dec 2026 08:01:30 GMT` a Unix timestamp or an HTTP-date?
3. Why shouldn't `Retry-After: -2` be interpreted as "retry immediately"?
4. If jittered backoff is 0.5 seconds and `Retry-After` is 8 seconds, what is the minimum wait?
5. If `RateLimit` quota is still positive while `Retry-After = 20` seconds, which signal takes precedence?
6. Is `X-RateLimit-Reset: 1796976000` guaranteed to mean seconds from response receipt?
7. Why might 10 replicas each capped at 100 req/s still exceed a 100 req/s quota for the same API key?
8. Why are a retry budget and concurrency limiter still needed when using `Retry-After`?
9. POST loses response after server already wrote data: what information is needed before deciding to retry?
10. Why must you check whether the request body is repeatable?
11. How does placing `Mono.timeout` **before** `retryWhen` differ from placing it **after** `retryWhen`?
12. Does `Retry-After` apply to 3xx redirections in RFC 9110?
13. Was `RateLimit-Policy` a finalized RFC as of 11/12/2026?
14. Why must a `429 + Retry-After` result still release its HTTP response body?
15. When should you return an error/deferred response instead of waiting out `Retry-After` inside an open HTTP request?

**Suggested answers:** (1) No; insufficient budget, stop retrying. (2) HTTP-date. (3) Negative values are invalid and immediate retries can trigger storms. (4) At least 8 seconds, optionally plus positive jitter. (5) `Retry-After`. (6) No; read the provider's contract. (7) Total traffic can reach 10× the quota. (8) To control bursts, slots, and system-wide retry traffic. (9) Idempotency key or reconciliation state, not just timeout. (10) Non-replayable bodies can become malformed requests. (11) Before retry usually bounds each attempt; after retry bounds the entire Mono. (12) Yes. (13) No; still Internet-Draft -12. (14) Avoid leaking connections/HTTP2 stream slots. (15) When minimum wait + execution margin exceeds the deadline or the workflow requires async handling.

## 23. References

- [RFC 9110 — HTTP Semantics, Section 10.2.3 Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3): HTTP-date/delta-seconds syntax; semantics with 503 and 3xx; idempotency and HTTP semantics.
- [RFC 6585 — Additional HTTP Status Codes, Section 4](https://www.rfc-editor.org/rfc/rfc6585.html#section-4): 429 Too Many Requests and `Retry-After` usage.
- [IETF Internet-Draft draft-ietf-httpapi-ratelimit-headers-12, November 20, 2026](https://datatracker.ietf.org/doc/html/draft-ietf-httpapi-ratelimit-headers-12): `RateLimit-Policy`/`RateLimit`, quota partitions, Structured Fields, and `Retry-After` precedence. **This is a draft, not a published RFC**.
- [JDK 21 HttpResponse](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.html): status, headers, and body lifecycle.
- [JDK 21 HttpRequest.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): per-attempt request timeout.
- [Spring WebClient — retrieve](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-retrieve.html): `onStatus`, body decoders, and response errors.
- [Reactor — Retry](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html): `retryWhen`, backoff, and reactive error handling.
- [OkHttp — Calls](https://square.github.io/okhttp/features/calls/): call lifecycle, retries/redirects, and async execution.

**Remember:** Safe retries must simultaneously satisfy **safe replayability**, **server minimum waits/rate limits**, and **caller remaining deadlines**. When `Retry-After` exceeds the budget, the right behavior is usually **not to retry**, rather than shortening the wait to "give it a try." Adding retry budgets, jitter, quota partitioning, cancellation, and thorough observability lets an HTTP client recover from transient faults without amplifying them into a retry storm.
