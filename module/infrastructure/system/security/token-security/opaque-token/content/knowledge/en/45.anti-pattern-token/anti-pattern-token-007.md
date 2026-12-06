# Unbounded Retries

## 1. Why are unbounded retries a dangerous anti-pattern?

In OAuth 2.0 opaque access tokens, a Resource Server (RS) typically calls the Authorization Server (AS) via token introspection to verify token state per RFC 7662. An API request may require remote introspection before the RS creates an authenticated principal and runs authorization policies. If the AS is temporarily slow or unavailable, a developer may add retries to increase the chance of success.

Bounded retries with a deadline are a reasonable resilience technique. **Unbounded retries** is a design that lets an operation keep retrying forever, or has retry counts/backoff without a practical upper bound, while callers, workers, threads, connections, queue slots, or token requests continue holding resources.

Anti-pattern example:

```java
while (true) {
    try {
        return introspectionClient.introspect(token);
    } catch (Exception ex) {
        log.warn("Introspection failed; retrying", ex);
        // No attempt cap, no deadline, no backoff.
    }
}
```

If an AS outage persists, each incoming request can hold a thread and repeat remote calls continuously. Multiple RS instances doing this simultaneously turn an AS incident into a **retry storm**: request volume spikes precisely when downstream capacity drops.

This lesson belongs to the **Token Anti-Patterns** chapter, section **Unbounded Retries**, module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. The focus is opaque token introspection, HTTP error semantics, deadlines, bounded retries, backoff/jitter, retry budgets, circuit breakers, bulkheads, single-flight, refresh-token rotation, observability, and testing.

> **Principle:** Retries should only be performed when errors are likely transient, the operation's semantics permit retrying, enough deadline/budget remains, and retrying does not worsen security state or downstream capacity. When limits are exhausted without a verified result, the RS must fail closed.

## 2. Learning Objectives

After this lesson, learners can:

1. Identify unbounded retries in AS introspection, token endpoints, and background jobs.
2. Distinguish retries from polling, redelivery, replay, and refresh.
3. Classify inactive tokens, RS caller authentication errors, protocol errors, network errors, and AS overload.
4. Calculate retry amplification across multiple requests, pods, and service layers.
5. Set end-to-end deadlines, per-attempt timeouts, and maximum attempts.
6. Apply exponential backoff, full jitter, and `Retry-After`.
7. Build retry budgets per AS/client/region instead of counting retries only per request.
8. Combine retries with circuit breakers, bulkheads, rate limiting, and single-flight.
9. Distinguish introspection POST with read-only semantics from token issuance/refresh POST.
10. Avoid duplicate token issuance and refresh-token reuse when responses are lost.
11. Design fail-closed behavior and HTTP error mapping for protected APIs.
12. Measure logical operations, HTTP attempts, retries, queue waits, and deadline exhaustion.
13. Test outages, overload, partial failures, cancellation, and recovery.
14. Build runbooks to stop retry storms and restore traffic safely.

## 3. What is a retry and when is it useful?

A retry is re-executing an operation after the previous attempt failed. It is useful when an error is likely to resolve within a short interval and the operation can be safely repeated.

Examples eligible for bounded retry:

- Connection to the AS resets before receiving a response.
- An introspection attempt receives a temporary HTTP 503.
- HTTP 429 with `Retry-After`, if deadline and retry budget remain.
- A brief DNS/network interruption classified as transient.
- A timeout on a read-only introspection call, if contract and policy permit repeating it.

Retries cannot fix:

- Wrong client secret or RS lacking permission to call introspection.
- Token already confirmed inactive by the AS.
- Token with wrong audience or missing scope.
- TLS certificate/hostname trust failures.
- Broken JSON/protocol contracts.
- Exhausted AS capacity during a prolonged outage.
- Old refresh token already rotated or reuse detection triggered.

### 3.1. Retrying is not re-verifying a token until it becomes active

An `active=false` token is a verification result from the AS at introspection time. Repeating the same token hoping it will become active violates semantics and can create a token oracle or wasted load. When a token is inactive, the RS rejects the credential per policy.

### 3.2. Retrying is not refreshing

Refresh is an OAuth grant operation using a refresh token to request a new access token. Retry is re-attempting a failed operation. Never trigger a refresh token flow from the RS when introspection is unavailable; the RS usually does not own the user's refresh token and must not turn an AS dependency error into a different grant flow.

### 3.3. Retrying is not replaying a business request

A client may resend an API request after receiving an error, yet the first request may have already executed side effects before the response was lost. Retrying a business POST operation requires dedicated idempotency design; never assume every HTTP request is safe to repeat.

## 4. Layers where retries can occur in an opaque-token architecture

```mermaid
flowchart TD
    C[OAuth Client] -->|Protected API request| G[Gateway]
    G --> RS[Resource Server]
    RS -->|Introspection POST| AS[Authorization Server]
    AS --> DB[(Token / grant state)]
    C -->|Token / refresh grant| AS
    RS --> API[Business API]
    API --> DB2[(Business data)]
```

Retry policies must be placed at the right layer:

| Layer | Operation | Retry risk |
|---|---|---|
| Client -> Gateway/RS | API request | Duplicate business side effects, retry fan-out. |
| RS -> AS | Token introspection | AS overload, request threads held, stale assumptions if cache is wrong. |
| Client -> AS | Token issuance | Duplicate issuance/response ambiguity. |
| Client -> AS | Refresh token grant | Refresh-token rotation/reuse detection, family revocation. |
| AS -> database | Token/grant transaction | Duplicate state transitions if transactions/idempotency are wrong. |
| AS -> event bus | Revocation/outbox publish | Duplicate events if consumers are not idempotent. |
| RS -> Redis/cache | Cache operation | Repeated load or stale/fallback behavior. |

### 4.1. Every layer needs one retry owner

If the gateway, RS HTTP client, service mesh, and AS SDK all retry independently, one failure multiplies across layers. Choose one layer responsible for retrying each operation; remaining layers must have compatible policies and never add hidden attempts.

### 4.2. Retry policies must know operation identity

Do not apply one generic retry decorator to every HTTP POST. Introspection POST is a query for token state per RFC 7662; token endpoint POST can issue/rotate credentials. Semantics differ even with the same POST method.

## 5. Anti-pattern: infinite retries on AS introspection timeout

Another commonly seen example:

```java
OAuth2AuthenticatedPrincipal introspect(String token) {
    for (;;) {
        try {
            return remoteIntrospector.introspect(token);
        } catch (RuntimeException ex) {
            Thread.sleep(100);
        }
    }
}
```

Problems in this snippet:

- No maximum attempts.
- No overall deadline.
- Every failure sends a new request to the AS.
- Fixed delay causes multiple RS instances to retry in lockstep.
- The thread serving the API is blocked indefinitely.
- Does not distinguish inactive tokens from AS unavailability.
- No circuit breaker or retry budget.
- Does not handle interruption/cancellation properly.
- No metric for attempts exhausted.
- No limit on total load during an AS outage.

### 5.1. Why is a fixed sleep insufficient?

If 500 pods all retry every 100 ms, each pod can produce a synchronized request pulse. As soon as the AS recovers, thousands of retries arrive together in one burst. This is a thundering herd.

### 5.2. Continuous retries hold resources longer

In Servlet applications, threads can be held inside HTTP calls, backoff sleeps, or waiting for connection pools. As requests rise, thread pools exhaust, queues grow, and unrelated APIs also slow down.

### 5.3. Infinite retries mask configuration errors

If the RS Client secret is wrong, every retry just produces another HTTP 401/403 and log noise. A configuration incident can look like a transient network issue if statuses are not classified.

## 6. Retry amplification: one request can become many AS calls

Suppose each protected API request allows at most `r` retries after the initial attempt. One request generates at most:

\[
A = 1 + r
\]

If there are `N` API requests and `K` retrying layers, amplification depends on total attempts at each layer; a simple multiplicative model is:

\[
A_{total} = \prod_{i=1}^{K}(1+r_i)
\]

This is an upper-bound model when every layer retries fully, not an exact prediction for every network path.

Example:

| Layer | Initial + retries | Attempts |
|---|---|---|
| Gateway -> RS | 1 + 2 | 3 |
| RS -> AS | 1 + 3 | 4 |
| Service mesh -> AS | 1 + 1 | 2 |
| Total upper-bound across layers | 3 × 4 × 2 | **24** |

A single user action can trigger 24 introspection attempts in the worst case if retries are nested.

### 6.1. Outages create positive feedback loops

AS slows down -> RS times out -> RS retries -> AS receives more traffic -> AS slows further -> retries increase. The system amplifies failures instead of shedding load.

### 6.2. Backoff does not replace a retry cap

Backoff spaces out attempts, yet if the loop has no deadline/cap the operation can still run forever. One retry every 30 seconds for hours still holds state, timers, futures, workers, or business obligations.

### 6.3. Unique tokens and hot tokens

Single-flight can coalesce multiple requests for the same token within one RS instance, yet does not help with many unique tokens. Token spraying or cache cold starts can still create huge numbers of unique leaders. Retry budgets/bulkheads remain mandatory.

## 7. Deadline: time limit for the entire operation

A request has an end-to-end deadline, say 300 ms. The deadline includes:

- Admission/bulkhead wait.
- Connection pool wait.
- Connect/TLS handshake.
- One or more HTTP attempts.
- Backoff.
- Parsing and validating the introspection response.
- Remaining authentication steps.

Example budget:

```text
Incoming API authentication deadline: 300 ms
Queue/admission wait:                 20 ms
Attempt 1 max duration:              100 ms
Backoff after attempt 1:              20 ms
Attempt 2 max duration:              100 ms
Validation/response reserve:          30 ms
Total planned:                       270 ms
Remaining safety margin:              30 ms
```

### 7.1. Propagating deadlines across service boundaries

If the gateway already spent 200 ms out of a 300 ms total, the RS must not start a fresh 300 ms retry policy. Propagate remaining budget via trusted internal context; never trust deadline headers set by Internet Clients unless the gateway sanitized/validated them.

### 7.2. Per-attempt timeout vs. overall deadline

- `connectTimeout`: limits establishing the connection.
- `responseTimeout`/read timeout: limits waiting for the response.
- `attemptTimeout`: limits one attempt across its relevant phases.
- `overallDeadline`: limits all attempts, queues, and backoff combined.
- `waiterDeadline`: limits a caller waiting on a shared single-flight operation.

A small timeout on the HTTP client alone does not guarantee the overall operation finishes within the deadline.

### 7.3. Do not start a retry if insufficient time remains

If `remainingDeadline` is less than backoff + minimum attempt budget + validation reserve, stop retrying immediately. Sending another request when the caller has already run out of time creates wasted work.

### 7.4. Deadlines use a monotonic clock

Measure elapsed duration with a monotonic time source such as `System.nanoTime()`; use wall-clock/UTC for displayed/audited timestamps. Clock adjustments must never prolong a retry operation.

## 8. Classifying errors before retrying

| Result | Retry? | Reason / action |
|---|---|---|
| HTTP 200 `active=true`, valid metadata | No | Verification succeeded. |
| HTTP 200 `active=false` | No | AS confirmed token inactive; reject credential. |
| HTTP 400 due to invalid request | No | Fix RS request/config; do not spam AS. |
| HTTP 401 from introspection endpoint | No by default | RS caller authentication may be wrong; handle secret/permission. |
| HTTP 403 from AS | No by default | RS client is not permitted to introspect. |
| HTTP 408 | Possible, bounded | Transient timeout; deadline/budget remain. |
| HTTP 429 | Possible, bounded | Honor `Retry-After`, budget, and AS capacity. |
| HTTP 500 | Possible, per policy | Bounded retry only if AS contract deems transient. |
| HTTP 502/503/504 | Possible, bounded | Upstream/network transient candidates. |
| Connect reset/temporary DNS failure | Possible | Requires transient classification, deadline, and retry budget. |
| TLS trust/hostname failure | No | Security/trust configuration failure. |
| Malformed JSON/schema | No by default | Protocol failure; alert, do not coerce response. |
| Unknown exception | No by default | Do not catch-all retry every `Exception`. |
| Circuit breaker OPEN | No | Fail fast, do not call AS. |
| Retry budget exhausted | No | Stop and fail closed. |

### 8.1. `active=false` is not an AS outage

RFC 7662 defines introspection responses as containing a Boolean `active`; if the token is inactive, the AS may return HTTP 200 with `active=false`. This is a protocol-level success response, not a network error to retry.

### 8.2. AS HTTP 401 is not an HTTP 401 for the API Client

The RS sends introspection requests using the RS's own credentials. HTTP 401 from the AS usually reflects RS caller authentication. It does not prove the user's access token is bad. Never negative-cache raw tokens as inactive based on caller credential errors.

### 8.3. AS unavailable should not be faked as `active=false`

Timeout/503 means the RS has no current authoritative verdict. Never create a principal, turn the failure into confirmed inactive, or write a negative cache entry as though the AS returned `active=false`.

### 8.4. Fail closed while preserving the right error category

Protected requests must never be authorized without verified evidence. APIs can map dependency unavailability to 503 per their own contract; invalid tokens can map to `401 invalid_token`. Do not turn every AS failure into 401 if that hides operational bugs or triggers a Client refresh storm.

## 9. Introspection POST vs. token endpoint POST: do not share retry policies

### 9.1. Introspection is a query on token state

RFC 7662 defines the token introspection endpoint as invoked via HTTP POST. In application semantics, an introspection request queries token status; it should not issue a new credential. A bounded retry on transient network/AS failure can be acceptable if the AS contract and implementation guarantee the operation is read-only/idempotent.

### 9.2. The token endpoint can create or rotate credentials

A token endpoint POST can:

- Issue a new access token.
- Issue/rotate a refresh token.
- Consume an authorization code.
- Mark a previous refresh token used.
- Create grant/session state.

If the Client sends POST, the AS commits issuance/rotation, and the response is lost on the wire, the Client does not know whether the operation succeeded.

### 9.3. Blind retries can cause duplicates or reuse

Specifically with refresh token rotation, a Client retrying the same old refresh token after the first attempt committed can be treated as reuse/replay. Depending on AS policy, the entire token family may be revoked.

### 9.4. Retry token issuance only with an explicit contract

Requires an AS-supported idempotency key/protocol, operation-status lookup, or specific recovery semantics. Do not invent an `Idempotency-Key` header and assume the AS understands it. For authorization codes/refresh tokens, follow the exact OAuth provider contract.

## 10. Exponential backoff and jitter

Exponential backoff increases spacing between attempts:

\[
d_n = \min(d_{max}, d_0 \times 2^{n-1})
\]

If all clients use the same schedule, they can still synchronize. **Full jitter** picks a random delay:

\[
sleep_n \sim U(0, d_n)
\]

Example:

| Attempt number | Exponential cap | Full jitter delay range |
|---:|---:|---:|
| 1 | 50 ms | 0–50 ms |
| 2 | 100 ms | 0–100 ms |
| 3 | 200 ms | 0–200 ms |
| 4 | 400 ms | 0–400 ms |
| 5 | 800 ms | 0–800 ms |

Bound both the cap and total deadline; never extend delays past the deadline.

### 10.1. Why is full jitter helpful?

Jitter spreads retries across time, reducing synchronized bursts when many pods hit the same error. Equal jitter/decorrelated jitter can also be used, but pick one consistent algorithm and test it.

### 10.2. Do not use random delays to mask unlimited retries

Jitter does not replace maximum attempts, deadlines, retry budgets, or circuit breakers. If a loop can run forever, it is still an unlimited retry.

### 10.3. Avoid backoff sleeps occupying Servlet threads

In a synchronous MVC flow, sleeping holds a worker thread. If waiting for retries is necessary, consider async scheduling/HTTP client strategies while still keeping bounded in-flight state, cancellation, and context propagation. Never use an unbounded scheduler queue.

## 11. Handling HTTP `Retry-After` properly

HTTP 429 or 503 may carry a `Retry-After` header. The value can be delay-seconds or an HTTP date.

### 11.1. Do not ignore server guidance

If the AS asks to wait 10 seconds yet the RS keeps retrying after 20 ms, the RS worsens the overload. Parse the header per HTTP semantics; if the value is invalid, fall back to a bounded local backoff policy.

### 11.2. Clamp to deadline and policy

A server-provided delay must not push the operation past its overall deadline. If `Retry-After` exceeds the remaining budget, stop the operation and return dependency unavailable; never sleep past the deadline.

### 11.3. Do not treat `Retry-After` as a command to retry infinitely

The header only hints when to retry. It does not erase maximum attempts, global retry budgets, or circuit breakers. If the AS continuously returns 429, the retry budget exhausts and the RS stops generating additional requests.

### 11.4. HTTP dates and clock skew

When the header is an HTTP date, compute delay from wall clock; clamp negative/absurd values, and still use a monotonic deadline to bound the total operation. Record parse failure metrics; never log raw tokens.

## 12. Maximum attempts: count initial attempt and retries clearly

A policy with `maxAttempts=3` usually means **at most three HTTP attempts total**: one initial attempt and up to two retries. Some libraries use different naming or configure retries separately; check actual semantics.

| Parameter | Example | Meaning |
|---|---:|---|
| `maxAttempts` | 3 | Initial + up to 2 retries. |
| `overallDeadline` | 300 ms | Entire operation never exceeds this mark. |
| `connectTimeout` | 50 ms | Establish connection. |
| `responseTimeout` | 100 ms | Wait for response per attempt. |
| `initialBackoff` | 20 ms | First delay cap. |
| `maxBackoff` | 80 ms | Backoff cap. |
| `retryBudget` | 10% | Retry traffic share relative to baseline budget. |

Values are illustrative only. Choose based on AS latency/capacity, API SLO, region RTT, and risk tier.

### 12.1. Count attempts, not just failures

Metrics must distinguish a logical introspection operation from its outbound HTTP attempts. If one operation makes 3 attempts, report one logical operation and three HTTP attempts.

### 12.2. Retry counters must start at zero for each operation

Do not share a single global retry counter across requests; yet also do not have only a per-request counter. You additionally need a shared retry budget to bound total aggregate load.

### 12.3. Limiting retries per token is not enough

An attacker can send millions of unique tokens; each token having its own retry budget still creates massive load. You need global/per-AS admission, rate limiting, and circuit breakers.

## 13. Retry budgets: protecting downstream with a shared allowance

A retry budget limits permitted retries within a window or as a ratio of baseline traffic. A simple policy:

\[
retryRate \leq \alpha \times originalRequestRate
\]

Where `alpha` is a budget ratio chosen by operations. For example, `alpha=0.1` means retry attempts do not exceed roughly 10% of baseline operations in the measurement window.

### 13.1. Why is a budget needed beyond `maxAttempts`?

If 10,000 incoming requests each have `maxAttempts=3`, each request can still generate two extra retries. Per-request caps do not protect the AS from large bursts.

### 13.2. Budgets per AS/issuer/region

One budget per trusted AS endpoint isolates failure domains. AS-A overloading should not exhaust AS-B's retry budget. Key budgets using configured trusted aliases, never Client-sent issuer URLs.

### 13.3. Token/client quotas

Retries can be capped per trusted client or tenant after context is verified. Prior to authentication, use only gateway-level rate limits and network controls; never trust arbitrary tenant headers.

### 13.4. When the budget is exhausted

Do not keep retrying merely because an individual request has attempts remaining. Return a dependency-unavailable outcome, record budget exhaustion, and let circuit breakers/admission shed load. Never return a principal.

### 13.5. Token bucket vs. rolling window

Token buckets easily control bursts and refills; rolling windows give a more accurate rate over time at higher state cost. Either way, budget state must be bounded with defined behavior when the store is unavailable.

## 14. Retry algorithm with deadline and full jitter

A bounded flow:

```mermaid
flowchart TD
    A[Start operation and deadline] --> B{Circuit open?}
    B -->|Yes| Z[Fail fast: unavailable]
    B -->|No| C{Admission and retry budget available?}
    C -->|No| Z
    C -->|Yes| D[Attempt introspection]
    D --> E{Verified response?}
    E -->|Active| F[Validate metadata; return principal]
    E -->|Inactive| G[Reject token; no retry]
    E -->|Caller/config/protocol failure| H[Alert; stop]
    E -->|Transient failure| I{Attempts and deadline remain?}
    I -->|No| Z
    I -->|Yes| J[Compute bounded backoff + jitter]
    J --> K{Budget and remaining time sufficient?}
    K -->|No| Z
    K -->|Yes| L[Sleep/schedule and retry]
    L --> D
```

### 14.1. Pseudocode

```text
deadline = monotonicNow() + overallTimeout
attempt = 1

while attempt <= maxAttempts:
    if deadline expired:
        failUnavailable()

    response = introspectOnce(token, min(attemptTimeout, remaining(deadline)))

    if response is active:
        validate issuer, audience, token kind, expiry, scope
        return verified result

    if response is confirmed inactive:
        reject invalid token

    if failure is not explicitly retryable:
        failUnavailableOrConfiguration()

    if attempt == maxAttempts:
        failUnavailable()

    if retryBudget cannot be acquired:
        failUnavailable()

    delay = max(fullJitter(backoffCap(attempt)), retryAfterIfPresent)
    if delay + minimumNextAttemptBudget >= remaining(deadline):
        failUnavailable()

    wait(delay)
    attempt += 1
```

This is an illustrative algorithm. In production, distinguish `Retry-After` absent/present, parse errors, cancellation, thread interruption, budget lease/refund semantics, and the AS error taxonomy.

### 14.2. Do not retry once a result is obtained

A valid active response needs strict validation; a confirmed inactive response needs rejection. Do not run an extra introspection to "double-check" by default, as that adds latency/load and can produce inconsistent snapshots.

### 14.3. Retry classifiers must fail closed

Unknown exceptions must not be treated as transient automatically. Whitelist only understood error types/status classes. Parsing/validation, trust, credential, or programming errors must stop and alert.

## 15. Java implementation sketch: finite attempts and remaining deadline

The following code is Java-like pseudocode; it illustrates control flow and does not replace the application's typed HTTP client/error mapping.

```java
record RetryPolicy(
    int maxAttempts,
    Duration overallTimeout,
    Duration attemptTimeout,
    Duration initialBackoff,
    Duration maxBackoff
) {}

interface RetryableCall<T> {
    T execute(Duration timeout) throws Exception;
}

interface RetryClassifier {
    boolean isTransient(Exception error);
}

interface RetryBudget {
    boolean tryAcquire();
}

final class BoundedRetryExecutor {
    private final RetryPolicy policy;
    private final RetryClassifier classifier;
    private final RetryBudget budget;

    BoundedRetryExecutor(
        RetryPolicy policy,
        RetryClassifier classifier,
        RetryBudget budget
    ) {
        if (policy.maxAttempts() < 1) {
            throw new IllegalArgumentException("maxAttempts");
        }
        this.policy = policy;
        this.classifier = classifier;
        this.budget = budget;
    }

    <T> T execute(RetryableCall<T> call) throws Exception {
        long deadline =
            System.nanoTime() + policy.overallTimeout().toNanos();
        Exception last = null;

        for (int attempt = 1;
             attempt <= policy.maxAttempts();
             attempt++) {

            long remaining = deadline - System.nanoTime();
            if (remaining <= 0) {
                throw unavailable("deadline exhausted", last);
            }

            long attemptNanos = Math.min(
                policy.attemptTimeout().toNanos(),
                remaining
            );

            try {
                return call.execute(Duration.ofNanos(attemptNanos));
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw ex;
            } catch (Exception ex) {
                last = ex;

                if (!classifier.isTransient(ex)) {
                    throw ex;
                }
                if (attempt == policy.maxAttempts()) {
                    break;
                }
                if (!budget.tryAcquire()) {
                    throw unavailable("retry budget exhausted", ex);
                }

                long delay = fullJitterNanos(attempt);
                long afterDelay =
                    deadline - System.nanoTime() - delay;
                if (afterDelay <= 0) {
                    break;
                }

                TimeUnit.NANOSECONDS.sleep(delay);
            }
        }

        throw unavailable("retry attempts exhausted", last);
    }

    private long fullJitterNanos(int attempt) {
        long initial = policy.initialBackoff().toNanos();
        long cap = policy.maxBackoff().toNanos();
        long exponentialCap = initial;

        for (int i = 1; i < attempt && exponentialCap < cap; i++) {
            exponentialCap = Math.min(cap, exponentialCap * 2);
        }

        return ThreadLocalRandom.current()
            .nextLong(Math.max(1L, exponentialCap) + 1L);
    }

    private static RuntimeException unavailable(
        String reason, Exception cause
    ) {
        return new IllegalStateException(reason, cause);
    }
}
```

### 15.1. Limitations of the sketch

- Check for overflow when adding deadlines or multiplying backoff; production code should use saturating arithmetic.
- `call.execute(timeout)` must genuinely apply the timeout to the HTTP client; passing a `Duration` without enforcing it is insufficient.
- `RetryClassifier` needs typed errors/statuses, not just `Exception`.
- `RetryBudget.tryAcquire()` must be atomic and bounded.
- `Retry-After` is not shown in the sketch; add it to delay calculations per policy.
- Interruption must propagate/restore the interrupt flag; never swallow it.
- Cancellation and request deadlines must propagate into the call and sleep/scheduler.
- Active results still require strict validation before returning an authenticated principal.

### 15.2. Blocking vs. reactive

The example uses blocking sleep, which can block Servlet workers. In WebFlux, never sleep/block the event loop; use non-blocking delay operators and Reactor context. Both models still require max attempts, deadlines, budgets, and bounded concurrency.

## 16. Spring Security Resource Server: retrying at the introspector boundary

With Spring Security opaque token support, `OpaqueTokenIntrospector` is the abstraction performing introspection. A retry decorator can wrap the remote introspector, yet must preserve exception and authentication flow semantics.

```java
final class RetryingOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final BoundedRetryExecutor retry;

    RetryingOpaqueTokenIntrospector(
        OpaqueTokenIntrospector delegate,
        BoundedRetryExecutor retry
    ) {
        this.delegate = delegate;
        this.retry = retry;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        try {
            return retry.execute(timeout ->
                delegate.introspect(token)
            );
        } catch (BadOpaqueTokenException ex) {
            // Confirmed invalid/inactive credential: never retry.
            throw ex;
        } catch (Exception ex) {
            // Dependency unavailable: preserve a typed failure
            // that the API security layer maps according to contract.
            throw new OAuth2IntrospectionException(
                "Token introspection unavailable", ex
            );
        }
    }
}
```

This is an integration sketch; exact exception constructors and client timeout hooks must match your Spring Security version. Never swallow `BadOpaqueTokenException` or turn an AS outage into an inactive token.

### 16.1. Distinguishing errors inside the delegate

A production adapter should map HTTP response/transport errors into typed internal categories before the retry classifier decides. If the delegate throws only one generic exception, the decorator lacks information to retry properly.

### 16.2. Do not retry business authorization exceptions

Introspection retries must not wrap the entire `SecurityFilterChain` or business controllers. If a route scope/object check fails, that is not a transient AS error to retry.

### 16.3. Do not retry parse/validation failures

If the AS returns an active response whose audience, issuer, token type, or required metadata is invalid, reject it. Never re-call the AS hoping the next response is more permissive.

## 17. Resilience4j and framework retries: configuration does not replace semantics

A retry library helps standardize max attempts, wait intervals, and metrics. However, library config does not inherently understand OAuth error semantics.

Conceptual configuration example:

```yaml
oauth:
  introspection:
    retry:
      max-attempts: 3
      initial-backoff: 20ms
      max-backoff: 80ms
      overall-timeout: 300ms
      retryable-statuses:
        - 408
        - 429
        - 502
        - 503
        - 504
      retry-on-transport-error: true
      retry-on-invalid-token: false
      retry-on-client-auth-error: false
```

These keys are application-defined, not standard Spring Boot or Resilience4j properties. If using Resilience4j, configure `maxAttempts`, interval functions, exception predicates, and ignored exceptions per your exact version.

### 17.1. Exclude invalid token exceptions

Confirmed inactive/invalid tokens must stop retrying immediately. Do not use an overly broad predicate such as `retryExceptions=RuntimeException.class`.

### 17.2. Retry policy wraps only the remote call

Never place retry annotations on controller methods if the method performs database writes, message publishing, or business side effects. Narrowly wrap the introspection operation.

### 17.3. Annotations may retry wrapped exceptions

If the delegate wraps an AS 401 error inside a runtime exception, predicates may fail to see the original status. Preserve typed causes/statuses or translate explicitly before the decorator decides.

### 17.4. Verify how the framework counts attempts

Some APIs define `maxAttempts` including the initial call; others express retries after the first attempt. Write tests asserting the exact outbound call count when the AS always returns 503.


## 18. Circuit breakers: stopping AS calls when the dependency is failing

A circuit breaker observes failures/slow calls and transitions states:

- **CLOSED:** permits requests per policy, recording outcomes.
- **OPEN:** fails fast, sending no new requests to the AS during cool-down.
- **HALF_OPEN:** permits a few probes to test recovery; if healthy, closes; if failing, reopens.

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: failure threshold reached
    OPEN --> HALF_OPEN: wait duration elapsed
    HALF_OPEN --> CLOSED: probes succeed
    HALF_OPEN --> OPEN: probe fails
```

### 18.1. Circuit breakers do not replace retry policies

Retries handle occasional transient errors within one logical operation; circuit breakers protect the dependency when many operations fail. They can be combined, yet ordering must be clear.

### 18.2. Avoid probe storms in HALF_OPEN

Allow a very small number of probes with bounded concurrency. If 100 RS pods transition to `HALF_OPEN` together and each sends 10 probes, the recovering AS receives 1,000 calls. Use jittered open wait and distributed/centralized coordination where appropriate.

### 18.3. Do not open the breaker for confirmed inactive tokens

`active=false` is a valid business outcome, not an AS failure. Never count invalid tokens as dependency failures in the circuit breaker.

### 18.4. Caller authentication/config errors

AS HTTP 401/403 from wrong RS credentials requires an alert/config incident and may open a circuit per policy to avoid spam. Do not wait for a long retry threshold before noticing the secret is wrong.

### 18.5. Breaker OPEN does not mean the token is invalid

The RS lacks an authoritative result; fail closed on authorization while keeping the dependency-unavailable error category. Never write a negative cache entry for the token.

## 19. Bulkheads and bounded concurrency

Bulkheads limit concurrent remote calls so one dependency cannot consume all resources:

```text
RS authentication
  -> per-AS semaphore (max 32 leaders)
  -> bounded HTTP connection pool
  -> bounded pending queue (small or zero)
  -> AS introspection
```

### 19.1. Semaphores must cover the remote attempt

Acquire before the outbound call, release in `finally`; if retries make multiple attempts, explicitly decide whether the permit is held across the logical operation or released between attempts. Often both leader slots and HTTP pools need separate protection.

### 19.2. Do not create unbounded queues

A huge queue merely converts AS overload into RS memory/thread exhaustion. Reject early when capacity/deadline is insufficient; keep protected requests failing closed.

### 19.3. Per-AS bulkheads

Each trusted AS alias needs dedicated capacity so one slow issuer does not starve another. Never create pools keyed by arbitrary Client-supplied issuer URLs.

### 19.4. Retry and bulkhead interaction

Retries should not hold an outbound connection during backoff. Release the HTTP connection/stream after each attempt; manage leader slots per logical operation using deadlines and cancellation. Avoid holding sockets idle during sleep.

## 20. Single-flight: reducing duplicate introspection without making unlimited retries safe

Single-flight coalesces multiple concurrent requests for the same token/trust context into one leader operation and multiple waiters. It can reduce duplicate AS calls, yet does not solve unique token sprays or AS outages.

### 20.1. Retries belong inside the leader operation

If a leader retries at most twice, all waiters await that single final outcome. Waiters do not run their own retries. If each waiter wraps the future in its own retry decorator, duplicate attempts reappear.

### 20.2. Individual waiter deadlines, bounded leader deadline

Each API request has its own deadline. One waiter may time out before the leader; never cancel the shared future causing other waiters to fail. The leader still maintains an overall deadline, max attempts, and retry budget.

### 20.3. Keys must partition by trust context

`HMAC(token)` + trusted AS/issuer/audience/token-kind/RS client profile whenever the response depends on those factors. Never use raw tokens, prefixes, or `String.hashCode()`.

### 20.4. Shared result is not shared authorization

Waiters can receive verified token metadata if they share the exact context; each request must still verify its own scope, tenant, object permissions, and DPoP/mTLS proof.

### 20.5. Local single-flight is not distributed single-flight

Each JVM/pod has its own in-flight map. Multiple pods can still generate one leader per pod. L2 caches or distributed coordination carry consistency trade-offs; do not assume a single cluster-wide future.

## 21. Caching is not a reason for infinite retries

Positive introspection caches can cut remote calls; cache entries must have an absolute deadline clamped by token `exp` and revocation freshness policies. Cache misses/expiries do not mean retrying the AS forever.

### 21.1. Positive caching vs. negative caching

- Positive caches store only trusted, verified active snapshots for a short TTL.
- Negative caches store only AS-confirmed inactive verdicts, with bounded TTL/size.
- AS timeouts/401/429/5xx must never be negative-cached as inactive tokens.

### 21.2. No infinite stale-if-error

During an AS outage, use only snapshots still eligible per security policy. Never extend TTLs, never reset deadlines on L2->L1 promotion, and never accept stale caches merely because retries ran out of attempts.

### 21.3. Critical routes may be fresh-only

Admin, payment, credential rotation, or high-risk operations may require fresh introspection/strict revocation freshness. Never use stale cache fallbacks to improve p99 against policy.

### 21.4. Cache cold starts also need admission control

When a deploy/restore empties the cache, many tokens miss at once. Single-flight, bounded leader concurrency, jittered warmup, and retry budgets protect the AS; never raise max attempts just because the cache is cold.

## 22. Client token issuance: a lost response does not mean the operation did not commit

For example, a Client calls an authorization code grant or client credentials grant. The AS may commit token issuance while the network drops the response. The Client does not know whether a token was issued.

### 22.1. Retries can create another credential

If the Client retries the request, the AS may issue a second token. For some grants, duplicate issuance has side effects or audit/accounting implications.

### 22.2. Do not invent idempotency

Use idempotency keys/operation handles only if the AS explicitly supports their semantics, storage, and retention. If the provider lacks support, follow grant flow recovery behavior; never assume POST is idempotent.

### 22.3. Client credentials grant

Client credentials flows can mint a new access token for the same client. Retrying after timeouts can mint extra tokens; limit retries and prevent token acquisition storms using client-side caches/single-flight keyed by client+scope+audience.

### 22.4. Do not log token responses for debugging

If a response arrives late after a Client timeout, never log raw access/refresh tokens. Use operation correlation IDs and safe outcome metadata.

## 23. Refresh token rotation: the most dangerous retry anti-pattern

Suppose a Client uses refresh token `R1`:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server

    C->>AS: Refresh grant with R1
    AS->>AS: Consume R1; issue R2
    AS--xC: Response with R2 lost
    C->>AS: Retry refresh grant with R1
    AS->>AS: Detect reuse of rotated R1
    AS-->>C: Reject; possibly revoke token family
```

### 23.1. The Client does not know whether the first refresh committed

A timeout is ambiguous: the request might not have reached the AS, the AS might have rejected it, or the AS committed and the response was lost. Blindly retrying the same refresh token can trigger reuse detection.

### 23.2. Client-side single-flight refresh

Multiple API requests hitting access-token expiry simultaneously should share one refresh operation per session/grant. Update the access/refresh token pair atomically; other requests wait on that result instead of concurrently sending the same refresh token.

### 23.3. Retry only when the provider contract permits

If the AS supports idempotent refresh operations, grace windows, or operation recovery endpoints, follow the contract strictly. Never add a delay and blindly resend the old refresh token.

### 23.4. Refresh token reuse is a security signal

Never treat a reuse response as a transient error to retry further. Stop refreshing, require re-authentication per policy, revoke the family if indicated by the AS, and emit security telemetry containing no tokens.

### 23.5. A request retry must not lose a refresh response

Once the Client receives `R2`, the token store must update atomically before resuming APIs; avoid one thread using `R2` while another thread still uses `R1`.

## 24. Service mesh and gateway retries: avoiding attempt multiplication across layers

A mesh might automatically retry 503s; the gateway might also retry; the application HTTP client retries again. Without an inventory, developers see `maxAttempts=2` in code while actual attempts are far higher.

### 24.1. Build a retry ownership matrix

| Call path | Retry owner | Policy |
|---|---|---|
| Client -> API gateway | Client or gateway per contract | Bounded, business-idempotency aware. |
| Gateway -> RS | A single layer | Never unconditionally retry auth failures. |
| RS -> AS introspection | RS introspection adapter | Bounded status classifier + deadline + budget. |
| Client -> AS refresh | Client refresh coordinator/provider contract | Rotation-safe, single-flight. |
| AS -> DB | Transaction/repository | DB driver + transaction retry semantics. |

### 24.2. Meshes do not understand OAuth token semantics

A proxy may see only HTTP 500/503. It does not know that `200 active=false` is a valid negative token result, or that AS 401 is an RS caller auth failure. Place narrow retry policies at the application layer where operation semantics are known.

### 24.3. Disable overlapping retries

Once application retries have ownership, consider disabling mesh retries for the introspection route or bounding them strictly. Observe actual wire attempts via traces/AS metrics.

### 24.4. Request hedging is not a free retry

Hedging sends duplicate requests before the first attempt times out to reduce tail latency. For introspection, it still creates extra AS load; for token endpoints/refresh, it can duplicate side effects. Consider only for read-only operations with explicit budgets, idempotency, and AS capacity.

## 25. Background jobs, scheduled tasks, and message redelivery

Unbounded retries also occur in workers processing token revocation, syncing Client registries, or publishing outbox events.

### 25.1. Durable retry state

Persist attempt count, next-attempt time, last safe error category, and operation ID. Enforce maximum delivery attempts/age; then move to dead-letter/quarantine and alert. Never loop in memory indefinitely.

### 25.2. Idempotent consumers

Revocation events carry event IDs/sequences; consumers must deduplicate and apply idempotently. Redelivery after a crash must not trigger duplicate side effects or roll back state.

### 25.3. DLQs must not drop revocations

Dead-lettering a revoke event is security-critical. Fire high-severity alerts, persist the event durably, and provide manual replay/reconciliation; never treat a DLQ as a safe resting place and forget the event.

### 25.4. Worker backoff differs from request paths

Workers can use longer retry windows, yet still need max age, attempt caps, jitter, circuit breakers, and poison-message handling. Never let one bad message block an entire partition.

## 26. Error mapping at the Resource Server: invalid token vs. dependency unavailable

The RS must preserve two distinct outcome classes:

| Outcome | Evidence | Authentication/API handling |
|---|---|---|
| Active token and valid metadata | Trusted AS 200 `active=true` | May create principal and proceed to authorization. |
| Inactive/expired/revoked token | Trusted AS 200 `active=false` or equivalent contract | Reject credential; `401 invalid_token` per Bearer profile. |
| Insufficient scope | Active token, route requires another scope | `403 insufficient_scope` if appropriate per policy/response. |
| Wrong audience/issuer/type | Token not meant for this resource/trust context | Reject credential per policy; do not retry. |
| AS timeout/429/5xx after budget | No verified token result | Fail closed; API can return 503 per service contract. |
| Wrong RS caller credentials | AS 401/403 | Internal dependency/config failure; alert, do not mark user token invalid. |
| Protocol/TLS error | Response untrusted | Fail closed and raise security/operational alert. |

### 26.1. Do not emit Bearer `invalid_token` for every outage

When the AS is unavailable, the RS does not know whether the token is invalid or valid. Returning `401 invalid_token` can make Clients refresh tokens needlessly, causing a refresh storm and hiding the outage. Use a 503/service-unavailable mapping per API contract.

### 26.2. Spring Security needs explicit error translation

Default authentication entry points may treat many authentication exceptions as 401. If the application needs to distinguish dependency unavailability as 503, you need typed exceptions + a tested custom entry point/exception translation. Never change error codes by skipping authentication.

### 26.3. Do not return AS error details to Clients

Clients only need stable API error categories and correlation IDs. Never expose AS endpoints, Client ID/secret issues, stack traces, raw introspection responses, or internal token states.

### 26.4. `WWW-Authenticate` header

For invalid Bearer credentials, RFC 6750 specifies challenge/error semantics like `invalid_token`; insufficient scope can use `insufficient_scope`. For 503 dependency outages, do not attach a false `invalid_token` when the token has not been verified invalid.

## 27. Logging and observability must not create extra credential leaks

Retry storms inflate log volumes. Logging every attempt with full exceptions/bodies can spike costs and leak bearer tokens.

### 27.1. Do not log the following values

- Raw `Authorization` headers or access/refresh tokens.
- Introspection form bodies containing tokens.
- Client secrets/private keys or RS Basic Authorization.
- HMAC token fingerprints as stable user/token identifiers in public logs/metrics.
- Full AS responses containing subject/client/tenant PII.
- Unsanitized untrusted issuer/URL/header values.

### 27.2. Correlation IDs

Use request IDs, trace IDs, trusted AS aliases, and logical operation IDs. Correlation IDs must never be derived directly from tokens. Log one logical operation summary and aggregate attempts; avoid repeating stack traces on every retry.

### 27.3. Sampling and rate-limited logs

Log first occurrences, breaker state transitions, retry exhaustion, and representative errors; sample repetitive failures. Security-relevant events such as credential misconfiguration, TLS trust failures, or revocation consistency violations require dedicated alerts.

### 27.4. Audits differ from debug logs

Audits record who changed retry policies, secrets, AS endpoints, truststores, or breaker thresholds. Never record tokens; debug logs have different retention/access than audits.

## 28. Metrics: measure logical operations and HTTP attempts separately

Suggested meters (application-defined, not Spring Security defaults):

| Meter | Unit | Bounded labels |
|---|---|---|
| `oauth.opaque.introspection.operations` | Counter per logical operation | `as_alias`, `outcome`, `route_tier` |
| `oauth.opaque.introspection.http_attempts` | Counter per outbound HTTP attempt | `as_alias`, `status_class`, `retry` |
| `oauth.opaque.introspection.retries` | Counter per retry after initial | `as_alias`, `reason` |
| `oauth.opaque.introspection.duration` | Timer for whole logical operation | `as_alias`, `outcome` |
| `oauth.opaque.introspection.attempt_duration` | Timer per HTTP attempt | `as_alias`, `status_class` |
| `oauth.opaque.retry.backoff` | Timer/delay duration | `as_alias` |
| `oauth.opaque.retry.budget_rejected` | Counter | `as_alias`, `route_tier` |
| `oauth.opaque.retry.deadline_exhausted` | Counter | `as_alias`, `route_tier` |
| `oauth.opaque.circuit.state` | Gauge/state | `as_alias` |
| `oauth.opaque.bulkhead.rejected` | Counter | `as_alias` |
| `oauth.opaque.pool.pending` | Gauge | `as_alias` |
| `oauth.opaque.singleflight.waiters` | Gauge/counter | `as_alias` |
| `oauth.opaque.cache.hit` | Counter | `layer`, `result` |
| `oauth.opaque.authn.unavailable` | Counter | `as_alias`, `cause` |

### 28.1. Retry ratio

\[
retryRatio = \frac{retryAttempts}{initialAttempts}
\]

A sharp jump signals AS or network instability. Measure alongside absolute retry volume; a high ratio on tiny traffic may be negligible, whereas a modest ratio on millions of RPS creates massive load.

### 28.2. Attempts per logical operation

\[
attemptsPerOperation =
\frac{outboundHttpAttempts}{logicalIntrospectionOperations}
\]

Normally near 1; if it approaches `maxAttempts` persistently, the retry policy is masking an outage or latency regression.

### 28.3. Deadline exhaustion and retry budget rejections

Measure deadline exhausted, attempts exhausted, budget rejected, breaker open, and bulkhead rejected separately. These outcomes help on-call distinguish AS latency, overload, config failures, and RS capacity.

### 28.4. Cardinality

Never attach raw tokens, HMAC digests, subjects, emails, arbitrary tenant IDs, `Authorization` headers, or request URIs with object IDs to labels. Use allowlisted AS aliases and bounded enums.

## 29. Prometheus/PromQL: detecting retry storms

Example metrics exported following Prometheus naming conventions:

```text
oauth_opaque_introspection_http_attempts_total{as_alias="primary",retry="false",status_class="2xx"} 100000
oauth_opaque_introspection_http_attempts_total{as_alias="primary",retry="true",status_class="5xx"} 25000
oauth_opaque_introspection_operations_total{as_alias="primary",outcome="unavailable"} 12000
oauth_opaque_retry_budget_rejected_total{as_alias="primary"} 500
```

These are illustrative numbers, not real data.

### 29.1. Outbound attempts per second

```promql
sum by (as_alias) (
  rate(oauth_opaque_introspection_http_attempts_total[5m])
)
```

### 29.2. Retry ratio

```promql
sum by (as_alias) (
  rate(oauth_opaque_introspection_http_attempts_total{retry="true"}[5m])
)
/
clamp_min(
  sum by (as_alias) (
    rate(oauth_opaque_introspection_http_attempts_total{retry="false"}[5m])
  ),
  1e-9
)
```

### 29.3. Logical operation unavailable rate

```promql
sum by (as_alias) (
  rate(oauth_opaque_introspection_operations_total{outcome="unavailable"}[5m])
)
```

### 29.4. Attempts per operation

```promql
sum by (as_alias) (
  rate(oauth_opaque_introspection_http_attempts_total[5m])
)
/
clamp_min(
  sum by (as_alias) (
    rate(oauth_opaque_introspection_operations_total[5m])
  ),
  1e-9
)
```

### 29.5. p99 logical duration

```promql
histogram_quantile(
  0.99,
  sum by (le, as_alias) (
    rate(oauth_opaque_introspection_duration_seconds_bucket[5m])
  )
)
```

### 29.6. Histogram correctness

Export histogram buckets and aggregate `rate()` per pod before `sum by (le, as_alias)`. Never average per-pod p99s. Ensure failures/timeouts are also recorded into logical duration so p99 is not artificially rosy under overload.

## 30. SLOs and alerts for retry behavior

SLOs should not measure only final success rates. An operation can succeed after 5 retries while causing dangerous load and terrible latency.

Targets to consider:

- Protected API authentication availability.
- Introspection logical operation p95/p99 latency.
- AS HTTP attempts per logical operation.
- Retry ratio and retry budget consumption.
- Deadline exhaustion/bulkhead rejection rates.
- Circuit breaker open duration.
- Revocation freshness and stale cache admission (security SLO).
- Token endpoint/refresh success and refresh-token reuse signals.

### 30.1. Alert when retry amplification rises

Alert when attempts/operation exceeds baseline over a window with sufficient traffic, combined with AS 429/5xx and p99. Avoid alerting on tiny low-volume spikes.

### 30.2. Alert when the retry budget continuously exhausts

Budget rejection means overload protection is working; if sustained, reduce caller load, restore AS capacity, or fix latency. Never blindly raise the budget just to turn the alert green.

### 30.3. Alert when introspection caller 401s rise

Spikes in HTTP 401/403 from the AS may signal a secret rotation/config regression. Separate them from user invalid-token metrics for early detection.

### 30.4. Security alert on fail-open

Any request authenticated while the AS is unavailable without an eligible verified snapshot is a security invariant violation. Never treat it as an availability optimization.

## 31. Load testing and chaos testing for retry policies

A benchmark should describe:

| Factor | Question |
|---|---|
| Token cardinality | How many unique tokens? |
| Reuse distribution | What share of traffic are hot tokens? |
| Arrival pattern | Open-loop, burst, or closed-loop? |
| AS latency | p50/p95/p99 and tail behavior? |
| AS errors | 429, 5xx, timeouts, caller 401/403? |
| Retry policy | Max attempts, deadline, backoff, jitter, budget? |
| Retry layers | Do gateway, mesh, RS client, SDK overlap? |
| Cache | Cold/warm, positive/negative TTL? |
| Single-flight | Single pod or multi-pod? |
| Pool/bulkhead | Connections, pending queue, max leaders? |
| Token state | Active, inactive, expired, revoked, wrong audience? |
| Client behavior | API retries, refresh storms, cancellation? |
| Observability | Attempts, operations, p99, logs, alerts? |

### 31.1. Hot-token bursts

Send thousands of requests with the same synthetic token on cache miss. Single-flight can reduce AS calls, yet the leader must still retry only within policy; waiters do not start separate retry loops.

### 31.2. Unique-token bursts

Send many unique synthetic tokens. This is the crucial test for bounded leaders, retry budgets, and AS capacity since single-flight cannot coalesce them.

### 31.3. Sustained AS 503

Simulate AS always returning 503. Verify every logical operation stops at `maxAttempts`/deadline, the breaker opens, the retry budget exhausts per policy, the RS fails closed, and HTTP attempts stay bounded.

### 31.4. AS 429 with `Retry-After`

Simulate delay-seconds and HTTP-date. Verify the RS honors delays within the deadline, clamps oversized values, and does not retry without sufficient budget.

### 31.5. AS 401 caller credentials

Perform controlled bad secret rotation in tests. Verify no transient network retries occur, config alerts fire, user tokens are not negative-cached, and no false user `invalid_token` is returned.

### 31.6. Inactive and revoked tokens

AS returns HTTP 200 `active=false`. Verify strictly one attempt, token rejection, and no retry counter increment. After revocation, verify cache invalidation/freshness per SLO.

### 31.7. Response lost after commit

For refresh grants, simulate AS committing rotation while dropping the response. Verify the Client does not blindly resend the old refresh token unless the provider contract supports recovery.

### 31.8. Open-loop load and coordinated omission

Use arrival rates independent of response completion. Record generator lag/rejections; never rely solely on closed-loop virtual users because they naturally throttle load when servers slow down and hide retry storms.

## 32. Unbounded Retries Test Matrix: 100 Scenarios

This matrix is a suggested regression/chaos-test suite. Use synthetic tokens and test clients; verify outbound HTTP attempts, logical operations, security outcomes, deadlines, and resource cleanup.

| # | Category | Scenario | Mandatory outcome |
|---|---|---|---|
| 1 | Classification | AS returns 200 `active=true` valid metadata. | One attempt, validate and return. |
| 2 | Classification | AS returns 200 `active=false`. | One attempt, reject; no retry. |
| 3 | Classification | Token expired. | Reject; do not retry hoping token revives. |
| 4 | Classification | Token revoked. | Reject; no retry. |
| 5 | Classification | Wrong audience. | Reject; no retry. |
| 6 | Classification | Required scope missing. | 403 per policy; do not retry introspection. |
| 7 | Classification | AS HTTP 400 malformed request. | Stop, alert config/protocol. |
| 8 | Classification | AS HTTP 401 wrong RS caller credentials. | Stop, alert; no token negative-cache. |
| 9 | Classification | AS HTTP 403 unauthorized RS caller. | Stop, alert. |
| 10 | Classification | AS HTTP 408. | Bounded retry if budget/deadline permit. |
| 11 | Classification | AS HTTP 429 no `Retry-After`. | Local bounded backoff + budget. |
| 12 | Classification | AS HTTP 429 delay-seconds. | Respect/clamp header. |
| 13 | Classification | AS HTTP 429 HTTP-date. | Parse date, clamp, and respect deadline. |
| 14 | Classification | AS HTTP 500. | Retry only if policy/contract whitelists. |
| 15 | Classification | AS HTTP 502. | Bounded retry per transient policy. |
| 16 | Classification | AS HTTP 503. | Bounded retry then fail closed. |
| 17 | Classification | AS HTTP 504. | Bounded retry then fail closed. |
| 18 | Classification | Connect reset before response. | Eligible for bounded retry. |
| 19 | Classification | Temporary DNS failure. | Retry only if transient and deadline remains. |
| 20 | Classification | TLS hostname mismatch. | No retry; trust failure alert. |
| 21 | Classification | Malformed JSON response. | Protocol failure; no blind retry. |
| 22 | Classification | `active` is string `"true"`. | Reject protocol response; do not coerce. |
| 23 | Classification | Missing required audience. | Reject per contract; no retry. |
| 24 | Classification | Unknown runtime exception. | Do not retry by default. |
| 25 | Classification | Circuit breaker OPEN. | Fail fast; do not send AS request. |
| 26 | Attempts | `maxAttempts=1`, AS 503. | Strictly one HTTP attempt. |
| 27 | Attempts | `maxAttempts=3`, always 503. | Strictly three attempts total. |
| 28 | Attempts | AS succeeds on second attempt. | Two attempts; stop immediately on success. |
| 29 | Attempts | AS inactive on first attempt. | One attempt; do not continue. |
| 30 | Attempts | Non-retryable exception on first attempt. | One attempt; propagate typed failure. |
| 31 | Deadline | Overall deadline 100 ms. | Logical operation stays within deadline tolerance. |
| 32 | Deadline | Queue wait consumes whole budget. | Do not start HTTP call. |
| 33 | Deadline | First attempt consumes whole deadline. | No retry. |
| 34 | Deadline | Backoff exceeds remaining budget. | Stop; do not sleep. |
| 35 | Deadline | HTTP call ignores timeout. | Test catches non-enforced deadline; release blocked capacity. |
| 36 | Deadline | Wall clock time changes. | Monotonic deadline stays accurate. |
| 37 | Deadline | Client disconnect/cancel. | Stop caller work; no unbounded retry. |
| 38 | Deadline | Waiter times out, other waiters remain on leader. | Only that waiter finishes; shared leader is not canceled. |
| 39 | Deadline | Thread interrupted during backoff. | Restore interrupt/propagate; no retry loop. |
| 40 | Deadline | Overall deadline expires while breaker HALF_OPEN. | Probe does not exceed deadline. |
| 41 | Backoff | Exponential sequence. | Delay cap increases per policy without overflow. |
| 42 | Backoff | Full jitter. | Delay lies within `[0, cap]`. |
| 43 | Backoff | Max backoff reached. | Never exceeds configured cap. |
| 44 | Backoff | 500 pods hit the same error. | Jitter reduces synchronized retry bursts. |
| 45 | Backoff | `Retry-After` exceeds deadline. | Stop; do not wait past deadline. |
| 46 | Backoff | `Retry-After` negative/invalid. | Clamp/bounded fallback; parse-failure metric. |
| 47 | Backoff | HTTP-date clock skew. | Clamp per policy; monotonic deadline holds bound. |
| 48 | Backoff | Fixed-delay retry accidentally enabled. | Load test detects synchronized bursts. |
| 49 | Budget | Retry budget sufficient. | Retry acquire succeeds, counter accurate. |
| 50 | Budget | Budget exhausted. | Stop even if per-request attempts remain. |
| 51 | Budget | Budget service unavailable. | Conservative bounded behavior; no fail-open retry. |
| 52 | Budget | 10,000 concurrent requests. | Shared budget limits aggregate retries. |
| 53 | Budget | AS-A overloaded, AS-B healthy. | Per-AS budgets isolate failure domains. |
| 54 | Budget | One client retry flood. | Trusted client quota/gateway limit activates. |
| 55 | Budget | Spoofed arbitrary tenant header. | Header is not used as budget identity. |
| 56 | Budget | Retry ratio spikes on low traffic. | Alert has minimum-volume gate. |
| 57 | Circuit | CLOSED receives success. | Remains CLOSED. |
| 58 | Circuit | Failure threshold reached. | OPENs per configured threshold. |
| 59 | Circuit | OPEN state. | Fail fast; attempts do not increase. |
| 60 | Circuit | HALF_OPEN probe succeeds. | Closes breaker per policy. |
| 61 | Circuit | HALF_OPEN probe fails. | Reopens breaker. |
| 62 | Circuit | 200 `active=false`. | Does not count as dependency failure. |
| 63 | Circuit | AS caller 401. | Config alert; breaker acts per policy. |
| 64 | Circuit | 100 pods HALF_OPEN simultaneously. | Probe concurrency/jitter prevents thundering herd. |
| 65 | Bulkhead | Max concurrent leaders reached. | Reject/bounded queue; no unbounded tasks. |
| 66 | Bulkhead | AS-A pool full. | AS-B pool keeps serving. |
| 67 | Bulkhead | Connection released during backoff. | Does not hold socket idle between attempts. |
| 68 | Bulkhead | Queue deadline expired. | Reject before outbound call. |
| 69 | Bulkhead | Permit release after exception. | No semaphore permit leak. |
| 70 | Bulkhead | Retry holds leader slot too long. | Overall deadline frees slot. |
| 71 | Single-flight | Same token/context concurrent. | One leader; waiters do not retry independently. |
| 72 | Single-flight | Different tokens. | Independent leaders bounded by capacity. |
| 73 | Single-flight | Different issuer/audience context. | Do not share future. |
| 74 | Single-flight | Leader gets inactive. | Waiters reject; no retry. |
| 75 | Single-flight | Leader gets transient 503 then succeeds. | One leader makes bounded attempts; waiters share final result. |
| 76 | Single-flight | One waiter cancels. | Other waiters remain unaffected. |
| 77 | Single-flight | All waiters cancel. | Leader cancellation policy/cleanup bounded. |
| 78 | Single-flight | Leader times out. | Future fails exceptionally, map/permit cleaned up. |
| 79 | Single-flight | Old future cleanup race. | Conditional remove does not delete new future. |
| 80 | Single-flight | 10,000 waiters on hot token. | Waiter limit/memory bound holds. |
| 81 | Token endpoint | Client credentials response lost after issue. | No blind unbounded POST replay. |
| 82 | Token endpoint | Authorization code response lost. | Provider contract recovery; no blind replay. |
| 83 | Refresh | Refresh `R1` committed, response lost. | Client does not blindly retry `R1`. |
| 84 | Refresh | 20 APIs trigger refresh concurrently. | One Client-side refresh per grant/session. |
| 85 | Refresh | Old `R1` reused after rotation. | Reuse detection honored; no retry loop. |
| 86 | Refresh | Token pair persistence fails. | Atomic/secure recovery; no mixed `R1`/`R2` state. |
| 87 | Refresh | Provider supports idempotency operation ID. | Retry follows exact provider contract. |
| 88 | Refresh | Provider does not support idempotency. | No invented idempotency header assumption. |
| 89 | Mesh | Gateway + RS both retry. | Wire-attempt multiplier detected. |
| 90 | Mesh | Service mesh retries introspection 503. | Duplicate retry ownership disabled/limited. |
| 91 | Worker | Outbox publish timeout. | Durable retry state, idempotent publish. |
| 92 | Worker | Duplicate revocation event. | Consumer idempotent. |
| 93 | Worker | Poison message repeatedly fails. | Max age/attempts then DLQ + alert. |
| 94 | Worker | Revoke event reaches DLQ. | Security-critical alert and durable replay path. |
| 95 | Worker | Worker process restarts mid-backoff. | Retry schedule persists; no infinite in-memory loop. |
| 96 | Observability | One operation has 3 attempts. | 1 operation, 3 HTTP attempts, 2 retries. |
| 97 | Observability | AS 401 vs user invalid token. | Separate metrics/outcomes. |
| 98 | Observability | Raw token in logs/labels. | Privacy test fails and redaction enforced. |
| 99 | Observability | Timeout failures omitted from latency timer. | Test detects misleading p99. |
| 100 | E2E | AS outage then recovery. | Bounded load, fail closed during outage, recovery without retry storm. |

### 32.1. Minimum assertions

- HTTP attempts never exceed maximum attempts per logical operation.
- Total retries never exceed the shared budget.
- No attempt starts after the overall deadline.
- Confirmed inactive tokens are never retried.
- AS caller authentication/protocol/TLS errors are never confused with inactive tokens.
- Retry budgets, circuit breakers, and bulkheads genuinely reduce load when the AS is unavailable.
- No raw bearer credentials appear in logs, traces, metrics, or test artifacts.
- Client refresh rotation does not reuse old refresh tokens due to blind retries.
- Protected requests are never authenticated without verified evidence.

## 33. Runbook when AS introspection hits a retry storm

1. **Confirm symptoms:** check AS 429/5xx/timeouts, RS attempts per operation, retry ratio, and p99.
2. **Identify retry owners:** inventory gateway, service mesh, HTTP client, SDK, and custom decorators.
3. **Stop nested retries:** disable overlapping policies on the introspection route per rollout controls.
4. **Preserve security behavior:** protected APIs fail closed; never bypass authentication/audience/scope.
5. **Reduce incoming load:** gateway rate limits/load shedding per route/client policy.
6. **Reduce outbound attempts:** lower max attempts or temporarily disable retries when AS capacity is exhausted.
7. **Honor `Retry-After`:** clamp to deadline; never override AS overload guidance.
8. **Enable circuit breaker:** fail fast during AS unhealthy windows, limit `HALF_OPEN` probes.
9. **Bound bulkheads:** cap concurrent leaders and HTTP pools; reject early when capacity is full.
10. **Check AS caller credentials:** separate RS HTTP 401/403 from invalid user tokens.
11. **Check token state:** confirmed `active=false` still rejects; do not retry.
12. **Check cache/single-flight:** use only eligible verified snapshots; waiters do not retry on their own.
13. **Check deadlines:** queue, pool wait, attempts, and backoff must fit remaining request budget.
14. **Check refresh storms:** Client-side single-flight refresh; never blindly retry rotated refresh tokens.
15. **Monitor recovery:** attempts/operation, AS p99, breaker state, budget consumption, and 503/401 split.
16. **Reopen traffic gradually:** staged canary, jittered recovery, bounded warmup, and per-AS capacity.
17. **Verify security probes:** active, inactive, expired, revoked, wrong audience/scope, and AS caller auth.
18. **Post-incident:** document root cause, retry owner, actual attempts, SLO impact, and regression tests.

### 33.1. Mitigation must never lower security

Never change default-deny to `permitAll`, drop audience/scope/expiry checks, treat AS timeouts as active, or extend cache TTLs just to lower error rates.

### 33.2. Temporarily disabling retries can be a valid mitigation

If the AS is overloaded, zero retries during the incident can protect the AS. That does not mean disabling introspection; requests without verified results still fail closed.

### 33.3. Recovery must not trigger a second retry surge

When the AS recovers, do not simultaneously reset circuit breakers and retry queues. `HALF_OPEN` probes, jitter, and staged traffic help verify capacity before scaling up.

## 34. Case Study A — Prolonged AS 503 and infinite retries exhaust Servlet threads

### 34.1. Context

An RS uses Servlet MVC. Each request calls introspection; on timeout, custom code loops infinitely with a fixed 100 ms sleep.

### 34.2. Symptoms

AS RPS rises, RS worker threads stay busy, API p99 climbs, and health endpoints slow down. APIs that do not even need introspection suffer because the thread pool is exhausted.

### 34.3. Root cause

No attempt cap, overall deadline, bulkhead, or circuit breaker. Each incoming request owns an independent retry loop.

### 34.4. Fix

- Stop the infinite loop; add max attempts and an overall deadline.
- Retry classifier whitelists only transient errors.
- Add jitter, retry budget, breaker, and per-AS bulkhead.
- Keep AS unavailability as a fail-closed dependency outcome.
- Test sustained 503 and assert HTTP attempts/thread usage stay bounded.

### 34.5. Lesson

**Unbounded retries turn a dependency outage into caller resource exhaustion.**

## 35. Case Study B — `200 OK active=false` retried as an exception

### 35.1. Context

An adapter treated every response not producing a principal as a transient exception. When the AS returned HTTP 200 `active=false`, the RS retried introspection three times.

### 35.2. Symptoms

Revoked tokens triggered four introspection calls per API request; AS load grew yet the token stayed inactive.

### 35.3. Root cause

Failure to separate protocol success from token-state results. `active=false` was wrapped into a generic exception and retried by the classifier.

### 35.4. Fix

- Preserve typed inactive-token outcomes.
- Never retry confirmed inactive tokens.
- Retry only whitelisted transport/AS transient statuses.
- Test strictly one attempt for `active=false`.
- Separate invalid-token metrics from dependency failures.

### 35.5. Lesson

**Retry classifiers must understand OAuth introspection semantics, not just exception classes.**

## 36. Case Study C — AS 401 from wrong Client secret triggers a retry storm

### 36.1. Context

The RS Client secret just rotated; some pods still held the old secret. The adapter retried every non-2xx response three times.

### 36.2. Symptoms

The AS received many HTTP 401s, logs repeated stack traces, and user requests returned `401 invalid_token` even though user tokens were still active.

### 36.3. Root cause

AS caller authentication failures were confused with invalid/transient user tokens. There was no secret version observability.

### 36.4. Fix

- Stop retrying HTTP 401/403 of the introspection caller per policy.
- Alert on config/secret rotation mismatches.
- Deploy coordinated secret overlap/rollouts.
- Map dependency/config failures to the proper API error category.
- Never negative-cache user tokens.

### 36.5. Lesson

**AS caller credential failures are configuration/trust errors, not proof that user tokens are invalid.**

## 37. Case Study D — Gateway, mesh, and RS retries stacked together

### 37.1. Context

The gateway retried twice, service mesh retried once, and RS HTTP client retried three times. Each layer was unaware of the others' retries.

### 37.2. Symptoms

One logical request could trigger dozens of outbound calls; the AS overloaded faster once 503 errors began.

### 37.3. Root cause

No retry ownership matrix or wire-attempt telemetry. Each team tuned its own layer independently.

### 37.4. Fix

- Designate the RS introspection adapter as the retry owner for RS->AS.
- Disable or cap mesh retries for the introspection endpoint.
- Gateway does not unconditionally retry authentication failures.
- Trace logical operation IDs and actual AS attempts.
- Test upper-bound attempts across the full path.

### 37.5. Lesson

**Retry policies must be designed end-to-end; local `maxAttempts` does not show total attempts.**

## 38. Case Study E — Refresh token rotation broken by blind retries

### 38.1. Context

An SPA had 20 API calls simultaneously receive 401. Each interceptor sent a refresh grant with `R1`. The AS rotated `R1` to `R2` on the first request; the remaining requests reused `R1`.

### 38.2. Symptoms

AS reuse detection revoked the token family; the user was logged out despite an initially valid session.

### 38.3. Root cause

The Client lacked single-flight refresh and had unbounded/parallel retries on the token endpoint POST.

### 38.4. Fix

- One refresh operation per session/grant.
- Persist access/refresh pairs atomically.
- Never retry old `R1` after response ambiguity outside a provider contract.
- Provide one bounded recovery path or re-authentication.
- Test that 20 parallel 401s produce strictly one refresh operation.

### 38.5. Lesson

**Refresh token rotation turns blind retries into replay signals that can revoke the entire family.**

## 39. Case Study F — `Retry-After: 60` seconds ignored

### 39.1. Context

The AS returned 429 and `Retry-After: 60`. The RS kept retrying after 50 ms because local backoff ignored the header.

### 39.2. Symptoms

The AS rate limiter could not shed load; 429s persisted and recovery dragged out.

### 39.3. Root cause

Missing `Retry-After` parsing or deadline-aware clamping. Developers treated the header as optional decoration.

### 39.4. Fix

- Parse delta-seconds/HTTP-date.
- Use header delay if deadline remains.
- If delay exceeds deadline, stop and fail closed.
- Still enforce max attempts/retry budgets.
- Test 429 with valid, invalid, and oversized headers.

### 39.5. Lesson

**`Retry-After` is a load-control signal; ignoring it can prolong overload.**

## 40. Case Study G — Circuit breaker opens yet `HALF_OPEN` creates a probe storm

### 40.1. Context

50 RS pods had independent breakers. After cool-down, all transitioned to `HALF_OPEN` together and each pod sent 20 probes.

### 40.2. Symptoms

The recovering AS was immediately hit with a burst of 1,000 probes; breakers snapped right back open.

### 40.3. Root cause

No jittered open wait, no cap on half-open calls, and no staged recovery.

### 40.4. Fix

- Limit probes per pod to a very small count.
- Jittered cool-downs and staged rollouts.
- Use central coordination if beneficial and failure modes are understood.
- Capacity gates before ramping traffic.
- Dedicated alerts for probe volume.

### 40.5. Lesson

**Circuit breakers must also bound how recovery is probed; `HALF_OPEN` is not a license to flood.**

## 41. Case Study H — Retries succeed yet p99 and AS capacity still fail

### 41.1. Context

The dashboard counted only successful logical operations. Some requests succeeded after three attempts, so the success rate looked healthy.

### 41.2. Symptoms

AS RPS was several times baseline, p99 climbed, the retry budget exhausted frequently, and some requests missed deadlines.

### 41.3. Root cause

Failure to measure attempts per operation, retry ratio, and latency including failures. Retries were treated as free recovery.

### 41.4. Fix

- Measure logical operations separately from outbound HTTP attempts.
- Put attempts/operation, p99, and budget rejections into SLOs.
- Include timeout/failure durations in histograms.
- Restrict retry budgets and shed retries when downstream is overloaded.
- Load-test open-loop and mixed hot/unique token workloads.

### 41.5. Lesson

**Success rate alone can hide retry amplification and capacity degradation.**

## 42. Code review checklist for retry policies

### 42.1. Operation semantics and error classification

1. Does the retry policy wrap only the remote introspection operation?
2. Is introspection separated from token issuance and refresh grants?
3. Is AS `200 active=true` treated as a verified result only after validation?
4. Does AS `200 active=false` stop immediately without retrying?
5. Are expired/revoked tokens prevented from being retried as transient?
6. Are wrong issuer/audience/token kinds prevented from being retried?
7. Are insufficient scope/object authorization failures prevented from retrying introspection?
8. Are AS HTTP 401/403 caller errors distinguished from invalid user tokens?
9. Are AS 429/5xx/timeouts intentionally whitelisted?
10. Are TLS/protocol/malformed responses prevented from blind retries?

### 42.2. Attempts, deadlines, and backoff

11. Does `maxAttempts` have clear semantics regarding initial calls vs. retries?
12. Does the overall deadline include queuing, pool waits, attempts, and backoff?
13. Are per-attempt connect/read/response timeouts actually enforced?
14. Do retries stop when remaining deadline is insufficient?
15. Do deadlines use a monotonic clock for elapsed duration?
16. Is backoff capped?
17. Does jitter scatter synchronized retry bursts?
18. Are `Retry-After` delta-seconds/HTTP-dates parsed properly?
19. Is `Retry-After` clamped to deadline and local policy?
20. Do interruptions/cancellations stop the loop from continuing?

### 42.3. Aggregate load and resilience

21. Is there a retry budget beyond per-request `maxAttempts`?
22. Are budgets partitioned per trusted AS/region where needed?
23. Are unique-token sprays bounded by admission/rate limits?
24. Does the circuit breaker avoid counting `active=false` as a dependency failure?
25. Are `HALF_OPEN` probes bounded and jittered?
26. Does a bulkhead cap concurrent remote leaders?
27. Are HTTP connection pools and pending queues bounded?
28. Are HTTP connections released between attempts/backoff?
29. Does single-flight place retries on the leader, not on every waiter?
30. Does waiter cancellation avoid canceling everyone else's shared future?

### 42.4. OAuth security and Client behavior

31. Does the RS fail closed when lacking verified evidence?
32. Are AS outages prevented from becoming confirmed active/inactive verdicts?
33. Is `401 invalid_token` emitted only when a token is verified invalid?
34. Does dependency unavailability have its own error mapping per API contract?
35. Are scope/audience/tenant/object authorization still checked per request?
36. Are DPoP/mTLS proofs still checked per request for sender-constrained tokens?
37. Do Client refreshes use single-flight per grant/session?
38. Are old refresh tokens prevented from blind retries after rotation ambiguity?
39. Is idempotency used only when supported by the AS/provider contract?
40. Do business POST retries have their own idempotency/side-effect policies?

### 42.5. Observability and operations

41. Do logical operations and outbound HTTP attempts have separate metrics?
42. Are attempts per operation and retry ratio dashboarded?
43. Are deadline/budget/breaker/bulkhead rejections measured separately?
44. Does p95/p99 include failures/timeouts?
45. Do metric labels avoid raw tokens/HMAC digests/PII?
46. Do logs avoid `Authorization` headers or token endpoint bodies?
47. Are AS caller 401/403 errors alerted separately?
48. Are mesh/gateway/client retries inventoried?
49. Do load tests use open-loop and hot/unique token mixes?
50. Do chaos tests cover AS 429/503/timeouts/caller-auth failures?

### 42.6. Release readiness

51. Are exact HTTP attempts tested for the always-503 scenario?
52. Is strictly one attempt tested for `active=false`?
53. Is zero further calls tested upon deadline exhaustion?
54. Is `Retry-After` exceeding deadline tested?
55. Is retry budget exhaustion tested under concurrent bursts?
56. Is breaker `HALF_OPEN` tested against probe storms?
57. Is refresh response loss/rotation reuse tested?
58. Is waiter cancellation tested not to abort the leader?
59. Are runbooks ready to stop retry storms and stage recovery?
60. Has the security owner confirmed no fail-open/no stale token acceptance before release?

### 42.7. PASS criteria

A retry optimization PASSes only when it simultaneously proves **bounded attempts, respected deadlines, controlled aggregate load, preserved error semantics, correct OAuth authorization, and zero credential leaks**.

## 43. Self-check questions and answers

**1. What are unbounded retries?**  
Operations that can keep retrying forever or lack practical upper bounds on attempts/time/resources.

**2. Why are infinite retries dangerous when the AS is unavailable?**  
They increase AS traffic while the AS is already degraded, hold threads/connections/queues, and create a retry storm.

**3. Should `active=false` be retried?**  
No. It is a valid negative token-state result from the AS, not a transport failure.

**4. What does AS HTTP 401 during introspection usually indicate?**  
RS caller authentication/permission may be wrong; it does not prove the user's access token is invalid.

**5. Can an AS timeout be mapped to `invalid_token`?**  
No. The RS has no verified verdict; use a dependency-unavailable mapping per API contract and fail closed.

**6. What does `maxAttempts=3` usually mean?**  
Usually three total attempts, comprising the initial call and up to two retries; verify the semantics of the library in use.

**7. Why is an overall deadline needed?**  
So queues, attempts, and backoff do not hold requests/resources indefinitely.

**8. Does a per-attempt timeout replace an overall deadline?**  
No. Three 100 ms attempts plus backoff/queuing can still exceed the total budget.

**9. What does full jitter achieve?**  
It spreads retry times across clients/pods, reducing synchronized bursts.

**10. Does backoff replace a retry cap?**  
No. Backoff only spaces out attempts; loops remain infinite without caps/deadlines.

**11. Does `Retry-After` override maximum attempts?**  
No. It only guides delay; retry budgets/deadlines still apply.

**12. How does a retry budget differ from `maxAttempts`?**  
`maxAttempts` bounds each logical operation; a retry budget bounds aggregate retries across the system/window.

**13. Why is a circuit breaker needed?**  
To fail fast when a dependency is failing, reduce calls, and give the AS time to recover.

**14. What risk does `HALF_OPEN` carry?**  
Multiple pods probing together can create a recovery storm; cap concurrency and add jitter.

**15. What does a bulkhead limit?**  
Concurrent remote operations/connections/queue slots so one dependency cannot consume all resources.

**16. Does single-flight eliminate the need for a retry budget?**  
No. It coalesces same-key concurrent work, yet unique tokens and multi-pod traffic still require budgets.

**17. Should a waiter timeout cancel the shared future?**  
Not by default. One waiter does not own work that other requests are awaiting.

**18. Why not apply one retry decorator to every POST?**  
Introspection POST is a query; token endpoint POST can issue/consume/rotate credentials with side effects.

**19. How does refresh token rotation make blind retries dangerous?**  
The old refresh token may already be consumed; retrying can trigger reuse detection and revoke the family.

**20. What can a Client use to prevent 20 parallel refresh calls?**  
Client-side single-flight refresh per session/grant and atomic token-pair persistence.

**21. What can mesh retries cause?**  
Multiplying outbound attempts alongside gateway/RS SDK retries and overloading the AS faster.

**22. When should malformed JSON not be retried?**  
When it is a protocol/contract error; retries usually do not fix it and mask deployment bugs.

**23. Should TLS hostname mismatches be retried?**  
No. This is a trust failure requiring stopping and fixing configurations/certificates.

**24. Is a high retry ratio always an incident?**  
Examine volume, baseline, status, and latency; a high ratio on tiny traffic may be minor, while a sustained increase warrants investigation.

**25. Why measure logical operations and HTTP attempts separately?**  
One operation can make multiple attempts; counting only operations hides retry amplification.

**26. Should raw tokens be logged to debug retries?**  
No. Use correlation IDs, AS aliases, and safe error categories; redact bearer credentials.

**27. Can stale caches be used indefinitely when retries are exhausted?**  
No. Use only verified snapshots still eligible per expiry/revocation freshness policies; otherwise fail closed.

**28. What should happen when the retry budget is exhausted?**  
Stop outbound retries, record budget exhaustion, and return a dependency-unavailable outcome; never create a principal.

**29. What workloads should retry storm tests use?**  
Both hot-token reuse and unique-token bursts, open-loop arrivals, AS 429/503/timeouts, and multiple pods.

**30. What is the core rule of safe retrying?**  
**Retry conditionally, with deadlines, caps, and budgets; retry only transient errors on semantically safe operations, and fail closed without a verified token result.**

## 44. Hands-on labs by level

### 44.1. Lab A — Reproducing infinite retries

Stand up a fake AS returning HTTP 503 and an RS adapter with a retry loop. Send a controlled synthetic request load; measure attempts, threads, pending pool size, and latency. Stop the test before exhausting shared environments.

**Output:** Retry storm baseline and chart of attempts per logical operation.

### 44.2. Lab B — Bounded retry executor

Write a helper with max attempts, overall deadline, per-attempt timeout, exponential backoff/full jitter, and retry classifier. Test AS 503 then success, always 503, `active=false`, and non-retryable errors.

**Output:** Unit tests proving exact outbound attempts and deadlines.

### 44.3. Lab C — `Retry-After` parser

Test delay-seconds, HTTP-date, malformed values, negative/oversized delays, and clock skew. Use a fake monotonic clock to assert retries never exceed the overall deadline.

**Output:** Parser + policy tests.

### 44.4. Lab D — Retry budget

Build a token-bucket or rolling-window budget for a trusted AS alias. Create concurrent request bursts and assert aggregate retries never exceed budget; verify AS-B keeps an independent budget.

**Output:** Concurrency tests and retry-budget dashboard.

### 44.5. Lab E — Circuit breaker and `HALF_OPEN`

Simulate an AS outage followed by recovery. Verify CLOSED->OPEN->HALF_OPEN->CLOSED, max probe calls, and jitter across multiple pods. Count AS calls during the recovery window.

**Output:** State-transition tests and recovery load report.

### 44.6. Lab F — Bulkhead and connection pool

Generate many concurrent unique-token requests, capping AS connections/leaders. Assert pending queues stay bounded, permits are released on exceptions/timeouts, and requests fail closed once capacity runs out.

**Output:** Capacity tests and resource-leak checks.

### 44.7. Lab G — Single-flight + retry

Send multiple requests with the same token/trust context to one pod on cache miss. The leader hits one transient 503 then succeeds; waiters only join the leader without retrying independently. Then test many unique tokens and multiple pods.

**Output:** Leader/waiter/HTTP-attempt counts and trust-context isolation tests.

### 44.8. Lab H — AS caller 401 vs. inactive token

Fake AS returns HTTP 401 when RS Client secret is wrong and HTTP 200 `active=false` for inactive tokens. Assert caller failure stops retries/fires config alerts, inactive tokens reject in one attempt, and AS outages are not negative-cached.

**Output:** Error-classification integration tests.

### 44.9. Lab I — Refresh-token rotation ambiguity

Fake token endpoint commits rotation `R1->R2` then drops the response. The Client does not blindly retry `R1`; apply provider recovery contracts or re-auth. Send 20 parallel API 401s and assert one refresh coordinator.

**Output:** Refresh concurrency/reuse regression tests.

### 44.10. Lab J — Service mesh retry inventory

Enable tracing across gateway, mesh, and RS HTTP client. Test overlapping retry layer configs; measure actual wire attempts, then designate a single retry owner and compare.

**Output:** Retry ownership matrix and upper-bound verification.

### 44.11. Lab K — Prometheus dashboard

Export logical operations, HTTP attempts, retries, retry ratio, attempts/operation, p99, budget rejections, and breaker state. Verify label cardinality and zero raw tokens/HMAC digests.

**Output:** Dashboards/alerts for retry storms.

### 44.12. Lab L — Chaos game day

Simulate AS 429/503/timeouts, caller secret mismatches, network resets, cache cold starts, and recovery. Run open-loop workloads with hot/unique token mixes; execute runbooks, canaries, and security probes.

**Output:** Incident report detailing attempts, p99, RPO/SLO impact, fail-closed proof, and regression tests.

## 45. References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection request/response and active token semantics.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `invalid_token`, `insufficient_scope`, and Bearer challenges.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization code, client credentials, refresh grant, and token endpoint.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint and lifecycle.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): refresh-token rotation, replay, and modern OAuth security.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP method semantics, `Retry-After`, and status handling.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): HTTP 429 Too Many Requests.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restriction.
- [RFC 8705 — OAuth 2.0 Mutual-TLS](https://www.rfc-editor.org/rfc/rfc8705): mTLS client authentication and certificate-bound tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained proof and replay protection.
- [Spring Security Reference — Servlet Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector` and resource server setup.
- [Spring Security Reference — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `SecurityFilterChain` and authentication filter flow.
- [Resilience4j Retry Documentation](https://resilience4j.readme.io/docs/retry): retry configuration, interval functions, and exception predicates.
- [Resilience4j CircuitBreaker Documentation](https://resilience4j.readme.io/docs/circuitbreaker): CLOSED/OPEN/HALF_OPEN behavior.
- [Resilience4j Bulkhead Documentation](https://resilience4j.readme.io/docs/bulkhead): semaphore/thread-pool isolation.
- [Java SE — CompletableFuture](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html): asynchronous completion/cancellation semantics.
- [Java SE — Semaphore](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Semaphore.html): bounded concurrency and permits.
- [Java SE — System.nanoTime](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/System.html#nanoTime()): monotonic elapsed-time measurement.
- [Prometheus Documentation — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): latency distributions and cross-instance quantiles.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): avoid logging secrets and sensitive credentials.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycle and rotation.

**Implementation note:** Max attempts, timeouts, backoff, budget percentages, and meter names in this lesson are illustrative application policies, not OAuth standards. Java/Spring snippets are sketches needing alignment with versions, typed exception mapping, and HTTP client timeout enforcement. No single retry number fits every system; choose based on AS capacity, request SLO, region latency, grant semantics, and security risk. This lesson has not been built/tested against a repository.

## 46. Conclusion: finite retries protect both the AS and the RS

In an OAuth 2.0 opaque access token system, the RS needs to call AS introspection for verified token state. Retries can handle occasional transient failures, yet **unbounded retries** amplify incidents and exhaust resources right when the AS needs protection.

1. **Classify before retrying:** `active=false`, wrong audience, insufficient scope, AS caller 401/403, TLS, and protocol errors are not transient token lookup failures.
2. **Bound every operation:** max attempts, per-attempt timeout, and overall deadline; never start attempts once time expires.
3. **Space attempts out:** exponential backoff, jitter, and `Retry-After`; yet these techniques do not replace retry caps.
4. **Limit aggregate load:** retry budgets, circuit breakers, bulkheads, rate limits, and single-flight.
5. **Place policies at the right layer:** introspection POST differs from token issuance/refresh POST; mesh/gateway/SDK must not stack retries uncontrollably.
6. **Protect refresh rotation:** Client-side single-flight and provider recovery contracts; never blindly retry old refresh tokens.
7. **Preserve error semantics:** AS unavailability is a dependency failure, not fake inactive/active verdicts; protected requests without verified evidence must fail closed.
8. **Measure properly:** logical operations, HTTP attempts, retry ratio, attempts/operation, deadline exhaustion, budget rejections, and p95/p99.
9. **Rehearse:** hot/unique-token bursts, AS 429/503, caller credential mismatches, lost responses, and recovery storms.
10. **Leak no credentials:** redact bearer tokens, refresh tokens, client secrets, and sensitive AS responses from logs/metrics.

**Safe retries are conditional, deadlined, capped, and budgeted. When an operation cannot finish within the deadline or lacks retry budget, stop outbound work and fail closed instead of trying forever.**
