# Testing Retries

**Chapter:** Testing opaque token  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

An **opaque access token** does not carry claims that the Resource Server (RS) can inherently read on its own to decide whether the token is active, which audience it belongs to, or whether it has been revoked. In a configuration using **OAuth 2.0 Token Introspection (RFC 7662)**, the RS sends the token to the Authorization Server (AS) and receives verification results over a network call. This network hop raises a critical question: **when the introspection request fails or stalls, may the RS retry, how many times, and how must this be tested so security is not compromised?**

Retries help when the AS is temporarily overloaded, a connection drops unexpectedly, a replica has just transitioned state, or the network experiences a brief glitch. However, **wrong retries** cause high authentication latency, request storms, connection pool exhaustion, false denials, token leakage to another issuer, and even **fail-open** if code defaults to accepting a token after attempts run out.

**Lesson focus:** designing and **testing** retries in **RS → AS introspection**; distinguishing retries from the refresh grant, API replay at the OAuth Client, JWT validation, caching, and circuit breakers; writing tests with **fake clock/fake transport**, **WireMock/fake AS**, concurrency/load, and chaos. Every scenario must verify not only the HTTP status code, but also **AS call count, total duration, called endpoint/credential, cache values, principal, and side effects**.

> **Safety principle:** Without a trustworthy, still-valid `active:true` result, **do not grant access**. `active:false` is a **valid business outcome of introspection**, not a network error to retry. Only transient errors permitted by policy merit retrying, always within **max attempts + total deadline + bounded backoff**. Never send a raw opaque token to an AS in a different trust domain on your own.

## 1. Which Retry Is Being Tested?

OAuth 2.0 involves several retry loops, but **the primary target of this lesson is introspection retry**:

| Location | What is retried? | Decision maker | Specific risks |
|---|---|---|---|
| **RS → AS introspection** | Retrying `POST /introspect` when connection fails or AS is temporarily unavailable. | RS/HTTP adapter. | Increased latency, AS overload, fail-open if no result, token leak on wrong endpoint. |
| **Client → RS API** | Retrying an HTTP call using the same or a new access token. | OAuth Client/BFF. | Replaying write/refund operations, double charge. |
| **Client → AS refresh grant** | Trying to obtain a new access token when the old token is inactive. | OAuth Client/BFF. | Refresh token rotation/reuse detection, `invalid_grant`, refresh storm. |
| **Gateway → RS** | Retrying upstream API on 5xx/timeout. | Gateway. | Multi-layer retry amplification, duplicate side effects. |
| **RS → cache** | Retrying lookup/update on the introspection cache. | RS cache adapter. | Cache outage shifts extra load onto AS, stale-positive reuse. |

**Do not equate them:** Retrying AS introspection **does not mean** refreshing an access token, and the RS **must not use a Client's refresh token**. When introspection returns `active:false`, an RS has a decision that the token is inactive in the queried context; calling again repeatedly will not make the credential valid.

### Related Knowledge Scope

- **Bearer token RFC 6750:** Client sends `Authorization: Bearer ...`; RS verifies the token and grants access only when valid.
- **Introspection RFC 7662:** AS returns boolean `active`; metadata may include `scope`, `aud`, `iss`, `exp`, `client_id`.
- **Expiration/revocation:** a token may become inactive between checks; caching and retries must account for freshness.
- **JWT vs opaque:** JWTs are often validated locally via signature/claims; AS retry is not an inherent part of every JWT request. Opaque tokens often require remote introspection.
- **Spring Security:** `OpaqueTokenIntrospector` sits inside the authentication pipeline, but **you should not assume the framework comes with a retry policy matching your application requirements**.

## 2. Flowchart for Testing Retries at the Resource Server

```mermaid
flowchart TD
    C["Client sends opaque Bearer token"] --> R["Resource Server"]
    R --> CA{"Fresh permitted introspection cache?"}
    CA -->|"valid HIT"| V["Check exp / aud / scope / tenant / proof"]
    CA -->|"MISS"| D["Start total deadline and attempt=1"]
    D --> AS["POST /introspect to trusted AS"]
    AS --> Q{"Result classification"}
    Q -->|"HTTP 200 active=true"| V
    Q -->|"HTTP 200 active=false"| I["Deny invalid token; no retry"]
    Q -->|"401/403 RS auth, bad request, malformed JSON"| P["Fail closed; no retry"]
    Q -->|"Transient timeout / 502 / 503 / 504 / 429 policy"| B{"Attempt budget + remaining deadline?"}
    B -->|"yes"| W["Bounded backoff / Retry-After / jitter"]
    W --> AS
    B -->|"no"| F["Fail closed; dependency failure"]
    V --> A{"Authorization + sender proof passes?"}
    A -->|"yes"| OK["Allow protected operation"]
    A -->|"no"| NO["Deny according to policy"]
```

### Tests Must Not Stop at the HTTP Response

For example, an API returning `401` might still **have sent the token to the wrong AS**, or tried 8 times instead of 2 and nearly crashed the AS. A proper test must assert:

1. **AS call count:** exact number of attempts in each scenario.
2. **AS destination:** exact allowlisted host, issuer, tenant, and introspection endpoint.
3. **Authentication result:** no `SecurityContext` success without `active:true`.
4. **Duration/deadline:** does not materially exceed the committed budget due to timeout/queue/backoff.
5. **Headers/credentials:** no logging raw tokens or RS client secrets; no changing introspection credentials between attempts.
6. **Cache state:** timeout/HTTP 5xx does not create a negative marker; stale positives never authorize access against TTL.
7. **Protected side effects:** database/events/payments do not execute if authentication fails.

## 3. Why Is `active:false` Not a Transient Failure?

A valid introspection response can be:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

**HTTP 200** means the introspection request was processed successfully by the AS; **`active:false`** means the AS does not recognize the token as active in the caller's context. RFC 7662 **does not require disclosing** whether the token expired, was revoked, is unknown, has not reached `nbf`, or the caller lacks permission to view it.

### A Minimal Test

```text
Given:
    AS stub returns HTTP 200 {"active":false}
    policy maxAttempts = 3

When:
    RS receives Bearer token A

Then:
    introspection endpoint invoked EXACTLY ONCE
    access denied (typically 401 invalid_token)
    no retry/backoff invoked
    no authenticated principal created
    no protected side effect
```

**Common mistake:** configuring a retry library to retry every `AuthenticationException`, including `BadOpaqueTokenException` from `active:false`. That generates 3 pointless remote calls, and attackers can even abuse fake tokens to amplify load on the AS.

### Do Not Infer False as Expired

An AS may return inactive because the RS lacks introspection visibility for that token. **Do not resend that credential to another tenant's AS looking for an active response.** Tests must catch **zero outbound calls to any other issuer**, not merely assert the RS ultimately returns 401.

## 4. Retry Classification Matrix for Introspection Outcomes

| AS/transport outcome | Evidence obtained | Retry? | Behavior on stop |
|---|---|---|---|
| HTTP 200 + `active:true` valid schema. | Active decision at AS. | **No**. | Check `aud`/`exp`/`scope`/tenant/object authorization, DPoP/mTLS if present. |
| HTTP 200 + `active:false` valid schema. | AS decided inactive. | **No**. | Reject credential; `401 invalid_token` is typically appropriate for Bearer APIs. |
| HTTP 200 + missing `active`. | Protocol error, unverified. | **No by default**. | Fail closed, alert AS contract. |
| HTTP 200 + `"active":"false"` string. | Wrong RFC 7662 type. | **No**. | Fail closed; do not parse truthiness. |
| HTTP 400 due to bad introspection parameters. | Wrong RS code/config protocol. | **No**. | Fail closed, fix request. |
| HTTP 401/403 from RS introspection credential. | AS rejected RS identity/permissions. | **No**. | Fail closed, alert on secret/permission/cert. |
| HTTP 404 from wrong endpoint path. | Configuration/route error. | **No**. | Fail closed, do not probe random paths. |
| HTTP 429 `Too Many Requests`. | AS signals throttling. | **Conditional** when AS contract, `Retry-After`, and deadline allow. | Fail closed or apply backpressure; no infinite retries. |
| HTTP 500. | Possible transient error or permanent code bug. | **Conditional**, only if AS policy permits and within budget. | Fail closed when retries are exhausted. |
| HTTP 502/503/504. | Proxy/AS temporarily unavailable or timed out. | **Conditional**, bounded, backoff/jitter. | Fail closed when no trustworthy result exists. |
| DNS failure. | Cannot resolve endpoint. | **Conditional** if environment treats it as transient; avoid DNS storms. | Fail closed. |
| TCP connect timeout/reset. | Broken/incomplete connection. | **Conditional**. | Fail closed, do not switch to another AS automatically. |
| TLS certificate validation failure. | Server identity could not be verified. | **No** automatic retry to another endpoint. | Fail closed + security alert. |
| TLS handshake timeout. | Handshake did not finish in budget. | Conditional if trusted endpoint, bounded. | Fail closed. |
| Read timeout/connection reset after sending POST. | Unknown how far AS processed it. | **Only if POST introspection contract is safe to repeat**, within budget. | Fail closed. |
| Pool acquisition timeout. | RS/HTTP client overload. | Usually **do not retry immediately**; needs bulkhead/backpressure. | Fail closed, tune capacity. |
| Local audience/issuer/scope policy denial after `active:true`. | Token not authorized for this RS/action. | **No**. | Deny authorization, do not retry introspection. |
| Cache unavailable. | No cache entry. | May bypass cache and introspect AS within budget; never fabricate token state. | Fail closed if AS cannot verify. |

**There is no universal rule “retry every 5xx three times”.** You need an AS–RS contract and operational measurements for latency, rate limits, availability, and failover consistency. The matrix above is a **test policy baseline**, not default Spring Security behavior.

## 5. Is Retrying `POST /introspect` as Safe as `GET`?

RFC 7662 defines an **HTTP POST** request to the introspection endpoint. Semantically, introspection is normally a token-state lookup; however, **POST is not treated as idempotent by default in standard HTTP**. An AS implementation may record audit logs, rate counters, anti-abuse state, or serve across systems with replica lag.

### Conditions to Check Before Allowing Retries

1. **AS contract** confirms processing the same `token + RS caller` multiple times creates no unwanted business effects.
2. **Never resend POST to a different issuer/trust domain** after a timeout.
3. **Keep the same token and RS credentials** across attempts for the same request; avoid deriving tenant/AS URLs from Client input.
4. **Never bypass RS authentication at the AS**; expired credentials/401 are not retryable errors.
5. **Enforce a total deadline**, covering per-attempt timeouts, queuing, sleep/backoff, TLS, DNS, and parsing.
6. **Rate-limiting/bulkheads** protect the AS against retry amplification.
7. Also test the case where the AS already processed the request but the **response was lost**, confirming retries cause no dangerous state changes.

**Retry semantics are a contract between RS and AS**, not a property automatically implied because `POST` at the application level “looks like a query”.

### A Failure Ambiguity Example

```mermaid
sequenceDiagram
    autonumber
    participant RS as Resource Server
    participant AS as Authorization Server
    RS->>AS: POST /introspect token=A (attempt 1)
    AS->>AS: Process request; audit/rate counter update
    Note over AS,RS: Response lost after processing
    RS--xAS: Read timeout
    RS->>RS: Check total deadline and retry policy
    RS->>AS: POST /introspect token=A (attempt 2)
    AS-->>RS: active=true
    RS->>RS: Apply audience/scope/expiry
```

With a genuinely read-only AS, the security result may remain sound; **audit counters/rate budgets** may still increment twice. Tests must confirm this is accepted by the AS contract and does not trigger rate-limit blowups.

## 6. Distinguishing “Retry Count” from “Attempt Count”

A common mismatch causes off-by-one tests:

```text
maxAttempts = 3

attempt 1: initial call
attempt 2: retry #1
attempt 3: retry #2

Total = 3 AS calls, NOT 4.
```

If a library accepts `maxRetries=3`, total attempts may be **4**, depending on the API. Name and test explicitly:

| Setting | Intended meaning |
|---|---|
| `maxAttempts=1` | No retries, at most one AS call. |
| `maxAttempts=2` | One initial + at most one retry. |
| `maxAttempts=3` | One initial + at most two retries. |
| `maxRetries=2` | Must read the library contract to confirm total calls = 3. |

**Do not merely assert “a retry occurred”.** Tests should assert **exactly 2 or 3 calls** and **zero calls after a terminal outcome is received**.

## 7. Total Deadline Differs from Per-Call Timeout

A policy may specify:

```text
Total introspection budget:         800ms
Max attempts:                        3
Per-attempt HTTP timeout:          350ms
Backoff after 1st failure:         100ms
Backoff after 2nd failure:         200ms
```

**You cannot guarantee 800ms total** if code simply runs `3 × 350ms + 100ms + 200ms = 1,350ms` ignoring DNS/pool/TLS. Each attempt must be capped by **remaining deadline**:

```text
remaining = overall_deadline - monotonic_now

if remaining <= 0:
    stop

attempt_timeout = min(configured_per_attempt_timeout, remaining)

after retryable failure:
    delay = min(calculated_backoff_with_jitter, retry_after_policy)
    if delay + minimum_usable_attempt_budget > remaining:
        stop instead of sleeping beyond deadline
```

### Example Correct Timeline

```text
T+0ms:   attempt 1 starts, timeout <= 350ms
T+320ms: attempt 1 returns HTTP 503
T+320ms: backoff 100ms, remaining 480ms
T+420ms: attempt 2 starts, timeout <= 350ms
T+750ms: attempt 2 read timeout
T+750ms: remaining 50ms, next backoff >= 200ms
T+750ms: STOP, fail closed; do not enter attempt 3
```

**A deadline test must measure total duration**, not just the socket timeout. Account for connection pool waiting, Retry-After, and sleeps. With real I/O, OS scheduling and networking introduce variance; deterministic tests use a fake clock, while integration tests use tolerance bands and a watchdog.

### Budget from Gateway/Client

If the Gateway times out at 700ms while RS introspection has a total deadline of 1,500ms, the RS may continue wasted work after the Client has left. Design a budget chain:

```text
Gateway deadline (request):    1500ms
RS available auth budget:       600ms
AS introspection total budget:  450ms
RS business work reserve:       700ms
Response margin:                150ms
```

These numbers are a **fixture**; measure p95/p99, cross-region RTT, AS SLO, and business latency. Every layer needs appropriate cancellation/deadline propagation; never treat `ReadTimeout` by itself as an overall deadline.

## 8. Exponential Backoff with Jitter

Immediate retries across hundreds of RS instances can trigger a **thundering herd** on the AS:

```text
1000 RS requests hit AS 503 at same instant
    each instantly retries twice
    -> up to 3000 AS requests for 1000 incoming calls
```

An example backoff policy:

```text
baseDelay = 50ms
maxDelay  = 500ms

cap(attemptIndex) = min(maxDelay, baseDelay * 2^(attemptIndex-1))
actualDelay = Uniform(0, cap(attemptIndex))  // full jitter
```

**Do not hardcode identical delays** across all nodes during widespread AS overload. Random jitter de-synchronizes retry bursts.

### Example Delay Bounds, Not a Fixed Schedule

| Failure index | Exponential cap | Jitter range |
|---|---:|---:|
| After attempt 1 | 50ms | 0–50ms |
| After attempt 2 | 100ms | 0–100ms |
| After attempt 3 | 200ms | 0–200ms |
| After attempt 4 | 400ms | 0–400ms |
| After attempt 5+ | 500ms | 0–500ms |

**The formula is only an example**, not a standard constant from RFC 7662. Tests should inject a **deterministic random source** to check values stay in range without relying on real seeds/timing.

### Conditions More Important Than Jitter

Retries must have:

- Finite `maxAttempts`.
- Finite `overallDeadline`.
- Finite `perAttemptTimeout` capped by remaining budget.
- Proper `Retry-After` handling if the AS returns 429/503 per contract.
- Bounded total concurrency/queuing.
- Conditional circuit breaker, never turning breaker-open into “accept token”.

Jitter does **not** replace rate limiting or circuit breakers.

## 9. `Retry-After` and HTTP 429/503

The AS or reverse proxy may return:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
Content-Type: application/json

{"error":"rate_limited"}
```

`Retry-After` can be **delta-seconds** or an **HTTP-date** per HTTP Semantics. Tests must cover:

1. Valid seconds or date headers.
2. Non-negative; invalid parse falls back per policy, never sleeping forever.
3. Very large header exceeding total deadline ⇒ **no retry within the current request**.
4. Respect AS rate-limit policy; do not retry earlier than `Retry-After` if the contract requires waiting.
5. Clock skew affecting HTTP-date parsing, which must be bounded/measured.
6. On repeated 429s, circuit/bulkhead can reduce new in-flight calls.

### A Decisive Test

```text
Given:
    total deadline = 800ms
    AS 429 Retry-After: 2 seconds

Then:
    no second attempt before deadline
    no 2-second blocking sleep in request thread
    protected API fails closed with dependency/rate-limit semantics
    total duration stays within budget + allowed scheduling tolerance
```

**Do not arbitrarily forward a raw AS `429` to the Client** if it contains internal AS rate-limit details or credential context. The Resource Server needs a defined error mapping protecting internal details.

## 10. Circuit Breaker, Bulkhead, and Retry: Ordering Affects Tests

Retries can coexist with circuit breakers and bulkheads, but wrong composition multiplies load:

```text
Incoming request
  -> rate limit
  -> bounded introspection concurrency (bulkhead)
  -> circuit breaker policy
  -> retry with attempts/deadline/backoff
  -> trusted AS HTTP client
```

Depending on wrapping order, a circuit breaker may record **one logical invocation** or **each HTTP attempt** as an event; **tests must confirm metric semantics** and the actual library path.

### Four Failure Modes to Simulate

| Failure | What tests must confirm |
|---|---|
| AS down, circuit OPEN. | No new HTTP attempts while breaker is OPEN; **do not grant access** without a valid verified cache entry. |
| Bulkhead full. | New requests are rejected quickly or queued boundedly; **no retry loop** when no slot is available. |
| Transient AS 503, budget remaining. | At most `maxAttempts` and proper backoff; circuit metrics do not miscount. |
| AS 200 `active:false`. | Not counted as a **dependency failure** to erroneously trip the circuit; no retry. |

### Circuit Open Is Not a Token Decision

```text
Wrong:
    circuit open -> "assume previously active"
    -> allow request

Correct:
    circuit open -> no new trusted introspection result
    -> use only permitted unexpired positive cache if policy allows
    -> otherwise fail closed
```

An old positive cache entry whose TTL has expired does not become valid just because the circuit is open. Never use `stale-if-error` for authentication without an explicitly bounded **security-approved freshness contract**.

## 11. Single-Flight: Coalescing Multiple Requests with the Same Token

Suppose 200 requests send the same uncached opaque token simultaneously:

```text
Without coalescing:
    200 requests × 3 attempts = up to 600 AS calls

With per-key single-flight and correct sharing:
    1 in-flight logical introspection
    up to 3 HTTP attempts
    200 waiters receive categorized result
```

**A good retry policy can still cause DoS if cache misses are not coalesced.** With single-flight, the key must bind:

```text
HMAC(cache_key_secret, trusted_AS_id || RS_caller_id ||
     tenant/audience/policy_namespace || raw_token)
```

Do not use raw tokens as log/metric keys; do not share results between RS instances with **different introspection permissions**. An active token with general scopes does not mean object authorization is identical across every request.

### Concurrency Tests

- 100 requests, same token/context, arrive while the AS response is held at a test latch.
- Exactly **one logical in-flight operation** and AS calls ≤ `maxAttempts`.
- Waiters have their own deadlines; one waiter timing out does not force the leader to accept the token.
- Leader finishes `active:false`: all deny, no retrying the same false.
- Leader times out: no negative cache written, no principal created, in-flight entry released.
- Different tokens/tenants: not coalesced across wrong identities.
- On success, each request still checks its own **DPoP proof, tenant/owner, and object permissions**.

**Do not use one global lock for all tokens**: it queues all requests sequentially and causes noisy-neighbor issues across tenants.

## 12. Caching, Revocation, and Retries Must Be Tested Together

Retry tests often skip caching, yet in production the cache decides **whether the AS is called at all**.

### Various Scenarios

| Cache state | AS state | Expectation |
|---|---|---|
| Fresh positive cache, caching permitted. | AS not called. | Check exp/audience/scope/tenant and proof against freshness; no AS retry if unneeded. |
| Positive cache expired. | AS HTTP 503. | Conditional retry; if budget exhausted, fail closed, do not use expired cache. |
| Fresh negative marker from strict inactive AS. | AS not called. | Deny token per short TTL and cache contract; never turn into `active:true`. |
| Negative cache TTL expired. | AS returns `active:true`. | Introspect again, accept if policy passes; false markers must not persist forever. |
| Cache read timeout. | AS healthy. | May bypass cache and introspect AS within deadline; never assume token active. |
| Cache write failure after `active:false`. | AS concluded inactive. | Deny token; cache is only an optimization. |
| AS response `Cache-Control: no-store`. | Any active state. | Do not store response/derived markers against policy. |
| AS revoked token while positive cache remains. | Cache not yet invalidated. | Test revocation propagation and max stale window per SLA; retries must not extend TTL. |

### Double Mistake: Caching Timeouts as `active:false`

```text
Attempt 1: AS timeout
Attempt 2: AS timeout
Retry handler catches Exception
  -> writes negative cache(token) for 10 min
  -> throws invalid_token

AS recovers after 200ms
Client still gets 401 for 10 min
```

**Wrong:** there was no AS decision that the token is inactive. Infrastructure failures must not become negative cache entries. Tests must assert **negative cache insert count = 0** and **reason = dependency_error**, not expired/revoked.

## 13. Place Retries at an HTTP-Aware Layer, Not Catch-All Exceptions

In **Spring Security Servlet Resource Server**, the typical flow is:

```text
BearerTokenAuthenticationFilter
    -> OpaqueTokenAuthenticationProvider
        -> OpaqueTokenIntrospector
            -> HTTP introspection adapter (AS client)
                -> HTTPS POST /introspect
```

To retry correctly, distinguish:

1. **Valid AS results:** `active:true` or `active:false`, no retry.
2. **Introspection caller authentication errors:** AS HTTP 401/403, no retry.
3. **Protocol errors:** missing `active`/wrong type in body, no retry by default.
4. **Transient HTTP/transport:** retry only when AS/RS policy permits.
5. **Local policy denial:** mismatched audience, tenant, scope, `exp`, or DPoP/mTLS proof, no introspection retry.

### Anti-pattern

```java
// KHÔNG dùng: exception này có thể do token thực sự inactive
// hoặc một lớp kiểm audience/tenant tự ném.
try {
    return delegate.introspect(token);
}
catch (Exception any) {
    return delegate.introspect(token); // Retry every failure blindly.
}
```

That pattern **retries even `active:false`** and may retry TLS errors, invalid credentials, or policy denials. It also lacks timeouts/backoff and risks AS traffic amplification.

### Recommended Design

```text
Trusted HTTP transport:
  200 + JSON active:true  -> VerifiedActive(metadata)
  200 + JSON active:false -> VerifiedInactive
  transient error         -> RetryableDependencyFailure
  permanent/protocol      -> NonRetryableDependencyFailure

Retry policy:
  retries ONLY RetryableDependencyFailure
  bounded attempts + total deadline + allowed backoff

OpaqueTokenIntrospector:
  VerifiedActive -> principal -> authorization
  VerifiedInactive -> BadOpaqueTokenException
  dependency error -> fail closed, separate operational classification
```

**Why should retries not wrap the entire `OpaqueTokenIntrospector` chain?** A downstream decorator after the AS may reject an `active:true` token due to wrong `aud`/tenant/role and throw a security exception. An outer retry wrapper cannot tell that was a **local authorization denial**, easily re-sending tokens to the AS pointlessly or caching the wrong state.

## 14. Java Model Pattern: Classifying an Attempt Outcome

To test the **retry algorithm** independently of an HTTP framework, use an explicit-outcome transport interface as an example. The Java code below places types **nested inside one class** so it serves as a single `IntrospectionRetryEngine.java` source file.

```java
import java.time.Duration;
import java.util.Objects;
import java.util.function.LongSupplier;
import java.util.function.LongUnaryOperator;

public final class IntrospectionRetryEngine {

    // Chỉ là minh họa retry outcome; production cần verified
    // OAuth2AuthenticatedPrincipal + metadata, không chỉ enum.
    public enum VerifiedStatus {
        ACTIVE, INACTIVE
    }

    @FunctionalInterface
    public interface AttemptClient {
        VerifiedStatus call(String rawToken, Duration attemptTimeout);
    }

    @FunctionalInterface
    public interface Sleeper {
        void pause(Duration duration);
    }

    public static final class RetryableFailure extends RuntimeException {
        private final Duration retryAfter;

        public RetryableFailure(String category, Duration retryAfter) {
            super(category);
            this.retryAfter = retryAfter;
        }

        // Null means AS did not set Retry-After.
        public Duration retryAfter() {
            return retryAfter;
        }
    }

    public static final class NonRetryableFailure extends RuntimeException {
        public NonRetryableFailure(String category) {
            super(category);
        }
    }

    public static final class AttemptsExhausted extends RuntimeException {
        public AttemptsExhausted(String reason, Throwable cause) {
            super(reason, cause);
        }
    }

    private final AttemptClient client;
    private final Sleeper sleeper;
    private final LongSupplier monotonicNanoTime;
    private final LongUnaryOperator jitterNanos;
    private final int maxAttempts;
    private final long totalBudgetNanos;
    private final long perAttemptNanos;
    private final long minAttemptNanos;
    private final long baseDelayNanos;
    private final long maxDelayNanos;

    public IntrospectionRetryEngine(
            AttemptClient client,
            Sleeper sleeper,
            LongSupplier monotonicNanoTime,
            LongUnaryOperator jitterNanos,
            int maxAttempts,
            Duration totalBudget,
            Duration perAttemptTimeout,
            Duration minUsableAttempt,
            Duration baseDelay,
            Duration maxDelay) {

        this.client = Objects.requireNonNull(client);
        this.sleeper = Objects.requireNonNull(sleeper);
        this.monotonicNanoTime =
                Objects.requireNonNull(monotonicNanoTime);
        this.jitterNanos = Objects.requireNonNull(jitterNanos);
        this.maxAttempts = maxAttempts;
        this.totalBudgetNanos = positive(totalBudget, "totalBudget");
        this.perAttemptNanos =
                positive(perAttemptTimeout, "perAttemptTimeout");
        this.minAttemptNanos =
                positive(minUsableAttempt, "minUsableAttempt");
        this.baseDelayNanos = positive(baseDelay, "baseDelay");
        this.maxDelayNanos = positive(maxDelay, "maxDelay");

        if (maxAttempts < 1
                || maxDelayNanos < baseDelayNanos
                || minAttemptNanos > perAttemptNanos) {
            throw new IllegalArgumentException("Invalid retry policy");
        }
    }

    public VerifiedStatus inspect(String rawToken) {
        if (rawToken == null || rawToken.isBlank()) {
            throw new NonRetryableFailure("missing_token");
        }
        long started = monotonicNanoTime.getAsLong();
        RetryableFailure lastFailure = null;

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            long remaining = totalBudgetNanos
                    - elapsed(started, monotonicNanoTime.getAsLong());

            if (remaining < minAttemptNanos) {
                throw new AttemptsExhausted(
                    "overall_deadline_exhausted", lastFailure);
            }

            Duration timeout = Duration.ofNanos(
                    Math.min(perAttemptNanos, remaining));

            try {
                // Client MUST enforce this timeout and return typed outcome.
                return Objects.requireNonNull(
                        client.call(rawToken, timeout));
            }
            catch (NonRetryableFailure terminal) {
                throw terminal; // Never retry AS 401 or protocol errors.
            }
            catch (RetryableFailure transientError) {
                lastFailure = transientError;
                if (attempt == maxAttempts) {
                    throw new AttemptsExhausted(
                        "max_attempts_exhausted", transientError);
                }

                long cap = exponentialCap(attempt);
                long jittered = jitterNanos.applyAsLong(cap);
                if (jittered < 0 || jittered > cap) {
                    throw new IllegalStateException("Invalid jitter source");
                }

                long retryAfter = 0L;
                if (transientError.retryAfter() != null) {
                    Duration header = transientError.retryAfter();
                    if (header.isNegative()) {
                        throw new NonRetryableFailure(
                            "invalid_retry_after_contract");
                    }
                    retryAfter = header.toNanos();
                }

                // Retry-After represents a MINIMUM wait, not a maximum.
                long waitNanos = Math.max(jittered, retryAfter);
                remaining = totalBudgetNanos
                    - elapsed(started, monotonicNanoTime.getAsLong());

                if (remaining < minAttemptNanos
                        || waitNanos > remaining - minAttemptNanos) {
                    throw new AttemptsExhausted(
                        "insufficient_deadline_for_retry", transientError);
                }
                sleeper.pause(Duration.ofNanos(waitNanos));
            }
        }
        throw new AttemptsExhausted(
                "unreachable_exhaustion", lastFailure);
    }

    private long exponentialCap(int failedAttempt) {
        long cap = baseDelayNanos;
        for (int i = 1; i < failedAttempt; i++) {
            if (cap >= maxDelayNanos / 2) {
                return maxDelayNanos;
            }
            cap *= 2;
        }
        return Math.min(cap, maxDelayNanos);
    }

    private static long elapsed(long start, long now) {
        // nanoTime is monotonic for elapsed intervals; budgets are short.
        return Math.max(0L, now - start);
    }

    private static long positive(Duration duration, String name) {
        if (duration == null || duration.isZero()
                || duration.isNegative()) {
            throw new IllegalArgumentException(name + " must be positive");
        }
        return duration.toNanos();
    }
}
```

### Assumptions to Understand Before Use

- `VerifiedStatus.ACTIVE` in this **algorithm demo must not be used directly to grant access**. Production must return an **AS-verified principal/metadata** including scope, issuer, audience, expiration, and still perform per-request authorization.
- `AttemptClient` may only return `ACTIVE`/`INACTIVE` after receiving **HTTP 200 with a strict Boolean `active`** from a trusted AS. It must classify **HTTP status/transport/protocol** properly, never catching all exceptions into `INACTIVE`.
- `Sleeper` is injected so tests do not really sleep; on Servlet threads, blocking backoff can tie up threads. For high throughput, evaluate asynchronous/nonblocking clients, queues/bulkheads, and cancellation.
- `Duration.toNanos()` can overflow for huge configured values; production config should **validate practical upper bounds** (e.g., total budget in seconds, not days) before initialization.
- `System.nanoTime()` only measures elapsed time; never use it to derive `exp` epoch seconds. Timeouts must be **actually enforced** by the HTTP adapter, not merely passed as numbers.
- `retryAfter` after parsing HTTP-date/seconds headers must be capped by deadlines and policy; this is not a `Retry-After` parser yet.
- The example excludes circuit breakers, bulkheads, single-flight, tracing, and cluster-wide retry budgets: integrate and test those separately.

## 15. Configuring the Engine for Tests with a Fake Monotonic Clock

Deterministic tests do not need real `Thread.sleep`. Advance the fake clock when the transport “consumes time” and when the sleeper “waits”:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;

AtomicLong nanos = new AtomicLong();

IntrospectionRetryEngine.Sleeper fakeSleeper =
        duration -> nanos.addAndGet(duration.toNanos());

IntrospectionRetryEngine.AttemptClient fakeClient =
        (token, timeout) -> {
            nanos.addAndGet(Duration.ofMillis(30).toNanos());
            return IntrospectionRetryEngine.VerifiedStatus.INACTIVE;
        };

IntrospectionRetryEngine engine = new IntrospectionRetryEngine(
    fakeClient,
    fakeSleeper,
    nanos::get,
    cap -> cap,                      // deterministic max-cap jitter
    3,                               // maxAttempts
    Duration.ofMillis(800),          // totalBudget
    Duration.ofMillis(300),          // perAttemptTimeout
    Duration.ofMillis(30),           // minimum useful attempt
    Duration.ofMillis(100),          // baseDelay
    Duration.ofMillis(400));         // maxDelay
```

**`cap -> cap` is for tests only**, verifying exact delays: 100ms wait after the first failure, 200ms after the second. Production needs a strong random source and policy-appropriate jitter to prevent load synchronization.

### Why a Fake Clock Alone Is Not Enough

When testing with a **real HTTP client**, timeouts and cancellation still depend on the network/socket/OS scheduler. Therefore **two test groups** are needed:

1. **Pure unit tests** with fake clock/transport to check attempt counts and backoff/deadlines without flakiness.
2. **HTTP integration tests** with WireMock/MockWebServer checking actual wire requests, headers, status/JSON, timeouts, and Spring Security authentication/authorization.

Do not use a mocked unit test to claim you verified TLS, AS client credentials, or real network retries.

## 16. JUnit: `active:false` Must Stop Immediately

This is the single most important test to avoid turning invalid tokens into an AS flood:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class IntrospectionRetryEngineTest {

    private IntrospectionRetryEngine build(
            IntrospectionRetryEngine.AttemptClient client,
            AtomicLong time,
            int maxAttempts,
            Duration totalBudget) {

        return new IntrospectionRetryEngine(
            client,
            d -> time.addAndGet(d.toNanos()),
            time::get,
            cap -> cap,
            maxAttempts,
            totalBudget,
            Duration.ofMillis(300),
            Duration.ofMillis(20),
            Duration.ofMillis(100),
            Duration.ofMillis(400));
    }

    @Test
    void inactiveResponseIsTerminalAndNeverRetried() {
        AtomicInteger calls = new AtomicInteger();
        AtomicLong time = new AtomicLong();

        var engine = build((token, timeout) -> {
            calls.incrementAndGet();
            time.addAndGet(Duration.ofMillis(30).toNanos());
            return IntrospectionRetryEngine.VerifiedStatus.INACTIVE;
        }, time, 3, Duration.ofMillis(800));

        assertEquals(IntrospectionRetryEngine.VerifiedStatus.INACTIVE,
                engine.inspect("OPAQUE_TEST_TOKEN"));
        assertEquals(1, calls.get());
        assertEquals(Duration.ofMillis(30).toNanos(), time.get());
    }
}
```

**This test only checks the retry engine.** A separate `OpaqueTokenIntrospector`/Spring Security filter test must prove `INACTIVE` becomes an **invalid credential (401)** and never creates a principal. Asserting `calls=1` is mandatory.

## 17. JUnit: One 503 Error Followed by AS Recovery

Add the following method to the same `IntrospectionRetryEngineTest` class:

```java
@Test
void transientFailureThenActiveUsesExactlyTwoAttempts() {
    AtomicInteger calls = new AtomicInteger();
    AtomicLong time = new AtomicLong();

    var engine = build((token, timeout) -> {
        time.addAndGet(Duration.ofMillis(40).toNanos());
        if (calls.incrementAndGet() == 1) {
            throw new IntrospectionRetryEngine.RetryableFailure(
                    "as_http_503", null);
        }
        return IntrospectionRetryEngine.VerifiedStatus.ACTIVE;
    }, time, 3, Duration.ofMillis(800));

    assertEquals(IntrospectionRetryEngine.VerifiedStatus.ACTIVE,
            engine.inspect("OPAQUE_TEST_TOKEN"));
    assertEquals(2, calls.get());

    // 40ms attempt1 + 100ms retry backoff + 40ms attempt2
    assertEquals(Duration.ofMillis(180).toNanos(), time.get());
}
```

**Expectation:** exactly two AS attempts, with no attempt 3 once the AS returns `active:true`. This `ACTIVE` result is only a **retry engine fixture**; it does not replace audience/scope/expiration/tenant or sender-binding checks.

### Case: 503 Followed by Inactive

Change the second attempt to return `INACTIVE`:

```java
return IntrospectionRetryEngine.VerifiedStatus.INACTIVE;
```

Expect the engine to return `INACTIVE` and stop, **with no third retry**; the Spring adapter must reject the token. This test catches the bug “503 then active:false ⇒ keep retrying until active:true”.

## 18. JUnit: Three Attempts All Transient Failures

```java
@Test
void retryStopsAtExactMaxAttemptCount() {
    AtomicInteger calls = new AtomicInteger();
    AtomicLong time = new AtomicLong();

    var engine = build((token, timeout) -> {
        calls.incrementAndGet();
        time.addAndGet(Duration.ofMillis(20).toNanos());
        throw new IntrospectionRetryEngine.RetryableFailure(
                "as_http_503", null);
    }, time, 3, Duration.ofMillis(800));

    assertThrows(IntrospectionRetryEngine.AttemptsExhausted.class,
            () -> engine.inspect("OPAQUE_TEST_TOKEN"));

    assertEquals(3, calls.get());

    // 3 x 20ms attempts, 100ms + 200ms backoffs
    assertEquals(Duration.ofMillis(360).toNanos(), time.get());
}
```

Do not generate 4 calls by confusing `maxAttempts` with `maxRetries`. `AttemptsExhausted` here must be **mapped by the application layer to dependency failure/fail closed**, creating no principal and never labeling the token “expired”.

### A Test That Never Retries AS HTTP 401

```java
@Test
void rsClientAuthenticationFailureIsNotRetried() {
    AtomicInteger calls = new AtomicInteger();
    AtomicLong time = new AtomicLong();

    var engine = build((token, timeout) -> {
        calls.incrementAndGet();
        throw new IntrospectionRetryEngine.NonRetryableFailure(
                "as_rejected_rs_client");
    }, time, 3, Duration.ofMillis(800));

    assertThrows(IntrospectionRetryEngine.NonRetryableFailure.class,
            () -> engine.inspect("OPAQUE_TEST_TOKEN"));
    assertEquals(1, calls.get());
}
```

**Why not retry AS HTTP 401?** A wrong or expired RS→AS credential needs configuration/rotation, which cannot be fixed by sending the same secret three more times. Never reflect this error back to the Client as an “access token expired” message.

## 19. JUnit: Total Deadline Overrides Max Attempts

If attempt 1 takes 320ms, first backoff is 100ms, and attempt 2 takes 330ms, 750ms have elapsed. With an 800ms deadline, there is **no room** for the next 200ms backoff.

```java
@Test
void totalDeadlinePreventsThirdAttempt() {
    AtomicInteger calls = new AtomicInteger();
    AtomicLong time = new AtomicLong();

    var engine = build((token, timeout) -> {
        int nth = calls.incrementAndGet();
        time.addAndGet(Duration.ofMillis(
                nth == 1 ? 320 : 330).toNanos());
        throw new IntrospectionRetryEngine.RetryableFailure(
                "transient_timeout", null);
    }, time, 3, Duration.ofMillis(800));

    assertThrows(IntrospectionRetryEngine.AttemptsExhausted.class,
            () -> engine.inspect("OPAQUE_TEST_TOKEN"));
    assertEquals(2, calls.get());
    assertEquals(Duration.ofMillis(750).toNanos(), time.get());
}
```

**Very important note:** The fake transport here simulated a second attempt consuming **330ms**, even though the engine passed an `attemptTimeout` of at most 300ms. A proper production HTTP adapter must **enforce per-attempt timeout**; this fake deliberately simulates **a transport that fails its internal deadline** to verify the engine **does not proceed to attempt 3**. It **does not prove** the hard total deadline holds if the real transport blocks beyond its timeout. Additional timeout/cancellation integration tests are needed to catch adapter bugs.

### Testing a Transport That Honors `attemptTimeout`

```java
@Test
void attemptTimeoutIsCappedByRemainingBudget() {
    AtomicLong time = new AtomicLong();
    AtomicInteger calls = new AtomicInteger();

    var engine = build((token, timeout) -> {
        int nth = calls.incrementAndGet();
        assertTrue(timeout.toNanos() > 0);
        assertTrue(timeout.compareTo(Duration.ofMillis(300)) <= 0);

        if (nth == 1) {
            time.addAndGet(Duration.ofMillis(280).toNanos());
            throw new IntrospectionRetryEngine.RetryableFailure(
                    "as_http_503", null);
        }
        return IntrospectionRetryEngine.VerifiedStatus.INACTIVE;
    }, time, 3, Duration.ofMillis(500));

    assertEquals(IntrospectionRetryEngine.VerifiedStatus.INACTIVE,
            engine.inspect("OPAQUE_TEST_TOKEN"));
    assertEquals(2, calls.get());
}
```

Here attempt 1 takes 280ms + 100ms backoff, leaving 120ms before attempt 2; the test can be extended to **capture `timeout` as exactly 120ms**, not merely ≤300ms.

## 20. JUnit: `Retry-After` Longer Than Budget Must Stop

```java
@Test
void retryAfterBeyondDeadlineStopsWithoutSleeping() {
    AtomicInteger calls = new AtomicInteger();
    AtomicLong time = new AtomicLong();

    var engine = build((token, timeout) -> {
        calls.incrementAndGet();
        time.addAndGet(Duration.ofMillis(30).toNanos());
        throw new IntrospectionRetryEngine.RetryableFailure(
                "as_http_429", Duration.ofSeconds(2));
    }, time, 3, Duration.ofMillis(800));

    assertThrows(IntrospectionRetryEngine.AttemptsExhausted.class,
            () -> engine.inspect("OPAQUE_TEST_TOKEN"));
    assertEquals(1, calls.get());
    assertEquals(Duration.ofMillis(30).toNanos(), time.get());
}
```

**Do not** sleep two seconds inside a request with an 800ms deadline. In production, `Retry-After` from the AS must be parsed per **delta-seconds or HTTP-date**, validated, bounded by an upper cap, and only retried if enough time remains for a useful attempt.

### Testing Minimum Granularity of `Retry-After`

```text
AS: 429 Retry-After: 0.25 seconds   // ví dụ này KHÔNG phải delta-seconds chuẩn!

Correct HTTP Retry-After:
    "1" (integer seconds) OR RFC HTTP-date

Application contract can use other headers for milliseconds.
Do not silently parse fractional delta-seconds as standard Retry-After.
```

**This is an important schema test**: a parser library must not treat `0.25` as standard HTTP `Retry-After` delta-seconds and sleep 250ms; if the AS has a millisecond extension, define and parse a separate header.

## 21. Testing Retryable AS Responses with Mock HTTP, Not Just Fake Exceptions

`IntrospectionRetryEngine` unit tests verify flow control, but a real HTTP transport must also:

- Send **POST** with `Content-Type: application/x-www-form-urlencoded` and the `token` parameter.
- Authenticate to the right AS with the RS credential (`client_secret_basic`, mTLS, or `private_key_jwt` per contract).
- Distinguish **AS HTTP 200 bodies** from HTTP errors; strict JSON Boolean `active`.
- Respect `Cache-Control` when caching metadata; never synthesize markers from HTTP errors.
- Classify **AS HTTP 401/403** as permanent/config, never retrying with the same credential.
- Classify **AS HTTP 429/502/503/504** per policy as transient candidates, honoring `Retry-After` where appropriate.
- Enforce **per-attempt timeout**, max response size, redirect policy, TLS hostname/certificate validation, and total deadline.
- Never follow redirects to arbitrary hosts or send raw tokens/secrets to a secondary AS.

### Example: HTTP 503 Followed by 200 Active

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 0
Content-Type: application/json

{"error":"temporarily_unavailable"}
```

Retry when policy allows:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders:read",
  "aud": ["api://orders"],
  "exp": 2000000600
}
```

**`Retry-After: 0`** is valid delta-seconds; that **does not require the client to retry immediately** if local backoff/jitter or circuit policy dictates waiting longer. `Cache-Control: no-store` forbids caching the response/derived principal against policy.

### Do Not Rely Only on AS 200 to Authenticate Requests

```text
HTTP 200 + {"active":false} -> credential rejected
HTTP 200 + {"active":true}  -> validate aud, scope, exp, tenant, proof
HTTP 503                     -> dependency failure; maybe retry
```

**There must never be a branch `HTTP 503 ⇒ active:true`**, even when the system is under availability pressure.

## 22. WireMock: Sequenced Responses to Test HTTP Attempt Count

With WireMock 3.x and JUnit 5, an AS stub can **return 503 on the first attempt and 200 on the next**. This tests a **retry-wrapped HTTP adapter**, not default `SpringOpaqueTokenIntrospector` assuming it retries automatically.

### Reference Dependencies

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
    testImplementation("org.wiremock:wiremock:3.9.2") // example version; align your BOM
}
```

Versions only illustrate syntax. Real projects must choose versions verified for compatibility with their JDK/Spring Boot BOM, not assume the version above is the latest.

### Stub State Machine

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.stubbing.Scenario.STARTED;

// WireMockServer as = new WireMockServer(options().dynamicPort());
// as.start();  // Test fixture setup only.

as.stubFor(post(urlEqualTo("/introspect"))
    .inScenario("503-then-active")
    .whenScenarioStateIs(STARTED)
    .willReturn(aResponse()
        .withStatus(503)
        .withHeader("Content-Type", "application/json")
        .withBody("{\"error\":\"temporarily_unavailable\"}"))
    .willSetStateTo("recovered"));

as.stubFor(post(urlEqualTo("/introspect"))
    .inScenario("503-then-active")
    .whenScenarioStateIs("recovered")
    .willReturn(okJson("""
        {
          "active": true,
          "aud": ["api://orders"],
          "scope": "orders:read"
        }
        """)));
```

### Assert Outbound HTTP Calls

```java
// Arrange a REAL retry-enabled HTTP introspection adapter targeting as.baseUrl()
// and invoke the Resource Server protected route or that adapter.

as.verify(2, postRequestedFor(urlEqualTo("/introspect"))
    .withHeader("Content-Type",
        containing("application/x-www-form-urlencoded")));
```

**Important:** the snippet above is a **fixture + assertion fragment**. It **does not create a retry layer by itself**, and cannot prove retries work if you only run the default `SpringOpaqueTokenIntrospector`. You must inject a real retry-enabled adapter into Spring Security or call the adapter from tests, then assert **2 calls, final principal/401 semantics, deadline, target URI, and no secrets in logs**.

### Do Not Share Mutable Suite-Wide State

Reset WireMock scenario state before every test. Running parallel tests against a shared `WireMockServer`/scenario name causes flakiness; use test-scoped servers or isolated scenario IDs, verifying the exact request ID/test token (never production tokens).

## 23. Testing HTTP 503 Then Inactive: Do Not Retry Until Active

AS response sequence:

```text
Attempt #1: HTTP 503
Attempt #2: HTTP 200 {"active":false}

Expected:
    exactly 2 HTTP calls
    no attempt #3
    OAuth Resource Server rejects credential
    no valid Authentication / principal in SecurityContext
    HTTP response typically 401 Bearer invalid_token
    no protected Controller/Service side effect
```

**Goal:** A buggy engine might treat `active:false` as “token not found yet” and keep calling the AS until receiving `active:true`. This test ensures **once an AS decision arrives, stop immediately**, regardless of remaining `maxAttempts`.

### Testing HTTP 401 from the AS

```text
Attempt #1: AS HTTP 401 (RS introspection credential invalid)
Expected:
    exactly 1 introspection request
    no refresh of user token by RS
    no client principal
    operational classification: AS caller auth/config failure
    do not claim "user token expired"
```

### Testing a Response Missing `active`

```json
{"scope":"orders:read"}
```

Expectation: **protocol failure**, never defaulting to `active:true` or `active:false`, and no retry unless the AS contract permits retrying JSON/schema errors. This may indicate a rollout bug and requires an alert.

## 24. Testing HTTP Timeouts, Lost Responses, and Cancellation

### An Intentionally Slow Mock AS

WireMock/MockWebServer can delay responses after receiving POST:

```java
as.stubFor(post(urlEqualTo("/introspect"))
    .willReturn(okJson("{\"active\":true}")
        .withFixedDelay(1_500)));
```

With `perAttemptTimeout=300ms` and `overallDeadline=800ms`, expect **not waiting 1,500ms** for a response. Some HTTP libraries separate connect and read timeouts; a fixed AS delay exercises read timeout, yet does not prove **DNS/pool/TLS/body streaming** are bounded within the overall deadline.

### Required Failure Injections

| Injection | What the test verifies |
|---|---|
| AS delays response headers by 1,500ms. | Bounded read/response timeout, token not accepted. |
| AS sends headers then streams body byte-by-byte very slowly. | Total deadline/response-size guard, not just first-byte timeout. |
| TCP connection refused. | Connect failure classified as transient candidate, no secret leak. |
| TCP reset before sending request. | Conditional bounded retry, never switches AS endpoint. |
| TCP reset after AS processed POST. | Safe repeat per AS contract, no business side effects. |
| TLS untrusted certificate. | No retry to insecure host or disabling certificate verification. |
| DNS resolution failure. | Bounded timeout/cancellation and retry, no tight loop. |
| Pool acquire blocked. | Queue budget/bulkhead limit, does not exceed total deadline. |
| Gateway closes Client connection. | RS cancels or releases resources per policy; no unbounded background retries. |

### What to Measure on Real Tests

```text
max wall time = total introspection budget + small test tolerance
AS request count <= maxAttempts
active principal returned ONLY after trusted active:true
negative-cache inserts on timeout = 0
protected business side effects on timeout = 0
```

**`max wall time` must not be inferred from a fake clock** if a real socket or thread can block indefinitely. Use integration tests with watchdogs/timeouts and monitor threads/connection pools. Never inject chaos traffic exceeding production limits; run against test/staging with quotas.

## 25. Spring Security: Mapping Retry Outcomes to `OpaqueTokenIntrospector`

In Spring Security Resource Server, `OpaqueTokenIntrospector.introspect(rawToken)` must return an **AS-verified `OAuth2AuthenticatedPrincipal`** or reject an invalid token.

### Separating Transport and Authentication Adapter

A testable architecture:

```text
Spring OpaqueTokenAuthenticationProvider
        |
        v
ApplicationOpaqueTokenIntrospector
        |
        v
TrustedRetryingIntrospectionTransport
        |  * typed HTTP response mapping
        |  * bounded retry / total deadline
        |  * AS credentials / TLS
        |  * no-store/freshness metadata
        v
Authorization Server
```

The key is that the **transport returns trustworthy classifications**, avoiding forcing the introspector to guess exceptions:

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

// Các type dưới đây là user-defined, không phải Spring built-ins.
sealed interface VerifiedAsOutcome permits VerifiedActive, VerifiedInactive {}

record VerifiedActive(OAuth2AuthenticatedPrincipal principal)
        implements VerifiedAsOutcome {}
record VerifiedInactive() implements VerifiedAsOutcome {}

interface TrustedRetryingIntrospectionTransport {
    VerifiedAsOutcome verify(String rawToken);
}

public final class ApplicationOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {
    private final TrustedRetryingIntrospectionTransport transport;

    public ApplicationOpaqueTokenIntrospector(
            TrustedRetryingIntrospectionTransport transport) {
        this.transport = transport;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        VerifiedAsOutcome result = transport.verify(rawToken);

        if (result instanceof VerifiedActive accepted) {
            return accepted.principal();
        }
        if (result instanceof VerifiedInactive) {
            throw new BadOpaqueTokenException(
                "Token is inactive");
        }
        throw new IllegalStateException(
            "Unknown verified introspection outcome");
    }
}
```

**This is an architectural example.** The `public` top-level Java class `ApplicationOpaqueTokenIntrospector` needs its matching source file; non-public types can live in the same package/file if project rules permit. `TrustedRetryingIntrospectionTransport` must be implemented by the application using an HTTP client with **explicit status/schema classification and real deadlines**. `VerifiedActive` may only be constructed after **AS HTTP 200 + strict `active:true` and sufficient metadata to build a principal**, never from the illustrative `return true` of the retry engine in section 14.

### Handling Dependency Errors

`TrustedRetryingIntrospectionTransport.verify(...)` can throw an application exception carrying a **safe category** like `as_timeout`/`as_http_503`/`protocol_error`, without the raw token. Filter/security error handling must **fail closed** and, if the API contract desires, map **503 dependency unavailable** separately from `401 Bearer invalid_token`. Exact mappings must be tested against your Spring Security version rather than assuming every exception automatically becomes 503.

**Never catch a dependency exception and return a principal with `isAuthenticated=true`.** Neither convert every timeout into `BadOpaqueTokenException` and cache “token expired”.

## 26. Spring Boot and HTTP Client Configuration: Do Not Retry by Default

A simple app may configure:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${INTROSPECTION_URI}
          client-id: ${INTROSPECTION_RS_CLIENT_ID}
          client-secret: ${INTROSPECTION_RS_CLIENT_SECRET}

app:
  introspection:
    retry:
      enabled: false
      max-attempts: 2
      total-timeout: 800ms
      per-attempt-timeout: 300ms
      base-backoff: 50ms
      max-backoff: 200ms
```

**Distinction:** `spring.security.oauth2.resourceserver.opaquetoken.*` are Spring Boot properties for an opaque Resource Server. `app.introspection.retry.*` are **custom properties**; Spring Security **does not automatically enable retries** from those fields. Before you have an AS contract and tests, `enabled: false` is a safe, controllable default.

### Where to Configure the HTTP Client

When using `SpringOpaqueTokenIntrospector`, your version may let you provide a `RestOperations`/`RestClient` via its builder to configure:

- `connection/request/read timeout` matching real transport behavior;
- TLS hostname/cert verification and trusted proxy;
- connection pooling, pool acquire timeout, and max in-flight;
- max response size, non-follow redirects, or strict redirect allowlist;
- Retry policy **only on classified errors**.

**Merely setting timeouts in `RestTemplate` or `RestClient` does not mean you designed retries.** Conversely, attaching an automatic retry interceptor to a shared HTTP client can cause **every other POST** to retry unsafely as well.

### Never Use Redirects as Arbitrary Failover

If the AS returns `302 Location: https://new-host/...`, an HTTP client may follow redirects depending on settings. Since introspection carries **raw bearer tokens and RS credentials**, an **AS redirect contract and host trust policy** are required; by default, never follow redirects to another host. Integration tests should capture **Host/Authorization/token body** on a second mock server and assert **zero unexpected egress**.

## 27. Testing Interactions Between Retries and Spring Authentication

HTTP introspection executes **before the Controller**, in the authentication filter. Thus `@ControllerAdvice` will not necessarily catch these errors. Tests must confirm:

| Fake AS scenario | Introspection layer | Spring Security/API |
|---|---|---|
| `active:true`, valid aud/scope. | One call, verified principal. | Route may succeed after object authorization. |
| `active:false`. | One call, typed inactive. | 401 `invalid_token` typically fits Bearer. |
| HTTP 503 → `active:true`. | Two calls within deadline, principal built from latter response. | May succeed without skipping scope/aud. |
| HTTP 503 → `active:false`. | Two calls, stops immediately after false. | 401 invalid_token, no principal/side effect. |
| HTTP 503 repeating until maxAttempts exhausted. | Dependency error. | Fail closed, status per custom contract; no success. |
| AS HTTP 401 (wrong RS Basic auth). | One call, permanent error. | Fail closed, never claim user token expired. |
| HTTP 200 + `"active":"true"`. | Protocol error, one call. | No principal, no protected operation. |
| Timeout + stale positive cache. | No valid fresh result. | Fail closed, never “continue session” for availability. |

### No-Side-Effects Verification Scenario

```text
Arrange:
    Payment API method with a database counter or command spy
    Fake AS returns HTTP 503 for all attempts

Act:
    POST /payments/{id}/refund with Bearer A

Assert:
    response not successful (fail closed)
    no refund ledger entry
    no outbox event
    no payment gateway call
    AS attempts <= configured maximum
    elapsed <= total budget + tolerance
```

**An API returning 503 accurately yet running the refund before authentication still has a severe security bug.** Place authentication and domain authorization before all side effects.

## 28. Testing `Retry-After` with a Fake Clock and Real HTTP

Under RFC 9110, `Retry-After` has two forms:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 3
```

Or:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Wed, 21 Oct 2037 07:28:00 GMT
```

**An HTTP-date already in the past** relative to the test clock yields zero delay or is handled per policy; use a **fake Clock** so tests do not depend on the current date.

### Test Matrix

| Header | Remaining deadline | Result |
|---|---:|---|
| `Retry-After: 0` | 500ms | May retry per local backoff if budget allows. |
| `Retry-After: 1` | 2,000ms | May retry after ≥1s if AS contract permits and attempt budget remains. |
| `Retry-After: 2` | 800ms | **Do not retry** in the current request. |
| `Retry-After: -1` | 800ms | Invalid schema; parser fallback/error per policy, no negative sleep. |
| `Retry-After: 0.25` | 800ms | Not an integer `delay-seconds` in HTTP grammar; do not silently treat as 250ms. |
| Past HTTP-date | 800ms | Handle ≤0 delay per policy, avoiding unbounded instant retry loops. |
| Distant future HTTP-date | 800ms | Do not sleep past deadline. |
| Huge/overflowing header | 800ms | Bound parser, fail closed. |

### Right Values When AS Returns `429`

Remember `Retry-After` expresses the **minimum wait requested by the AS**. If local jitter is 100ms while the AS asks for 2s, do not take `min(100ms, 2s)` to retry sooner. When the total deadline is insufficient, **stop and return an infrastructure/throttling error**.

## 29. Isolation Tests with Multiple Resource Servers or Tenants

A backend may introspect across different AS/tenants:

```text
Orders RS (tenant A) -> AS A, RS credential orders-rs-A
Orders RS (tenant B) -> AS B, RS credential orders-rs-B
Payments RS          -> AS P, RS credential payments-rs
```

### Retry Invariants

1. **Each logical retry operation is bound to one fixed trusted AS/issuer.**
2. Never send the token to **AS B** simply because AS A returned 503/timeout/`active:false`.
3. Never swap **client secrets/certificates** to another RS/tenant's credential on attempt #2.
4. `Retry-After` from AS A does not halt all of RS B if they belong to separate rate-limit domains, unless explicitly governed by shared infrastructure policy.
5. Cache/single-flight keys include **AS ID, RS introspection identity, tenant/audience context, and policy version** whenever affecting outcomes.
6. Per-tenant bulkheads or quotas prevent tenant A retry spam from starving B of connections.

### AS Egress Test

```text
Given:
    AS A stub returns 503 then 503
    AS B stub returns active=true for SAME test token (trap)

When:
    Client calls /tenant-a/orders with token A

Then:
    only AS A receives introspection POSTs
    AS B receives ZERO requests
    protected API fails closed after bounded retry
```

This catches “retry with issuer discovery fallback”: **never hunt for an AS that returns `active:true` by broadcasting raw tokens**.

## 30. Retries and DPoP/mTLS Token Binding

Introspection retries may succeed for a **sender-constrained** token, yet the RS must still verify:

- **DPoP** (RFC 9449): signature, key binding `cnf.jkt`, `htm`, `htu`, `ath`, `iat`/`jti`, and nonce/replay policy.
- **mTLS-bound access token** (RFC 8705): verify certificate thumbprint `cnf["x5t#S256"]` and TLS client identity.
- **Audience/tenant/expiration**: active alone is insufficient.

### Crucial Scenario

```text
Attempt #1: AS 503
Attempt #2: AS active=true, cnf.jkt=K
Incoming API request: DPoP proof signed by key J != K

Expected:
    introspection retries stop after active result
    DPoP validation rejects request
    no protected operation
    do NOT repeat AS introspection to seek a token matching proof J
```

### Do Not Cache Proof Validation Together with Retries

An introspected `active:true` result can be cached per AS policy, but **a DPoP proof is per-HTTP-request evidence**. Never cache “proof valid on first request” and skip `jti`/`htu` verification on subsequent requests. Replay protection and idempotency have **separate keys/TTLs** from the introspection cache.

### RS→AS mTLS Differs from Client→RS

The RSA/client certificate used for the **RS to authenticate to AS introspection** does not prove the **Client possesses the certificate bound to the access token**. Test both connections separately; an RS→AS TLS error must never be turned into `active:false` claiming the Client token expired.

## 31. Three Stacked Retry Layers and Retry Amplification

A request may traverse:

```text
Client retries API up to 3 times
    -> Gateway retries upstream up to 2 times
        -> RS retries introspection up to 3 attempts

Worst naive upper bound:
    3 × 2 × 3 = 18 AS introspection attempts
    for one originally intended client operation
```

This is a **theoretical upper-bound example** if layers retry independently, every attempt hits the AS, and nothing is coalesced/cached. Reality also depends on HTTP outcomes, timeouts, and cancelled calls; tests must measure actuals.

### Designing a Full-Chain Retry Budget

- Client **never retries infinitely** on 401 `invalid_token`; if refreshing, obtain a new token per grant policy rather than repeating the old token endlessly.
- Gateway restricts retries on protected APIs, especially side-effecting **POST/PUT/PATCH**.
- RS limits introspection retries within the **remaining request deadline**, with bulkheads/rate limits.
- On AS 429/503, layers avoid synchronized bursts via backoff/jitter and propagated budgets.
- Default HTTP interceptors with automatic retries must be **audited**; actual AS calls may exceed the application retry layer's configuration.

### “Request Multiplication” Test

```text
Given:
    1 Client logical request
    Gateway configured max 2 upstream attempts
    RS introspection maxAttempts = 3
    AS always 503

Assert:
    expected total AS attempts according to the documented layering
    no unexpected auto-retry inside HTTP client or load balancer
    all attempts within user-visible deadline chain
    no protected business side effects
```

**Often the best solution is reducing retry layers**, or placing retries at a single layer with full knowledge of request semantics and budgets, rather than letting every layer retry maximally.

## 32. OAuth Client Retries and Refresh Tokens Are Not Introspection Retries

When the RS returns:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

The Client may try **refreshing the access token** if holding a valid refresh token and allowed by the grant. That is a **token endpoint call**, not an RS retrying `POST /introspect`.

### A Client Behavior Test

```text
Client sends A -> RS 401 invalid_token
Client refreshes once -> AS returns new access token B
Client retries safe GET with B -> success

Expected:
    GET first sent A
    one refresh grant with valid Client authentication
    GET retry sent B (not A)
    refresh token rotation persisted atomically
    no raw tokens in logs or browser URL
```

### When Not to Auto-Refresh

| API/AS response | What should the Client do? |
|---|---|
| `401 Bearer invalid_token`. | May refresh once per grant/session policy. |
| `403 Bearer insufficient_scope`. | Do not blindly retry/refresh to “re-issue the same permission”; requires different authorization. |
| AS introspection 503 mapped by RS to dependency error. | Do not assume credential expired; use appropriate backoff/UI retry. |
| Refresh endpoint `invalid_grant`. | Stop refresh loop, re-authorize per policy; never keep replaying the old refresh token. |
| Refresh endpoint 429. | Follow Retry-After/rate-limit/grant policy; do not overload AS. |
| POST payment ambiguous timeout/401. | Do not replay unconditionally; apply Idempotency-Key/business contract. |

### Refresh Token Rotation Race

If 50 API requests receive 401 concurrently and each triggers a refresh independently, the AS may treat reuse of a rotated token as replay. Tests must confirm **per-session single-flight refresh** and atomic storage updates, without one global lock across all users.

**Never send a refresh token in `Authorization: Bearer` to a Resource Server.** Refresh tokens have a different audience and lifecycle from access tokens.

## 33. Metrics: Measuring Retries Accurately Without Leaking Tokens

Suggested metrics (application-defined names, not Spring Security defaults):

| Metric | Meaning |
|---|---|
| `introspection_attempt_total` | Number of HTTP attempts, including retries. |
| `introspection_logical_call_total` | Number of logical introspection requests at the RS. |
| `introspection_retry_total` | Attempts occurring after the initial attempt. |
| `introspection_retry_exhausted_total` | Logical calls exhausting attempts/deadline. |
| `introspection_attempt_duration_seconds` | Latency per HTTP attempt. |
| `introspection_total_duration_seconds` | Latency of full logical introspection (backoff + attempts). |
| `introspection_retry_backoff_seconds` | Actual delay durations. |
| `introspection_outcome_total` | `active, inactive, as_http_401, as_http_429, as_http_503, timeout, protocol_error`. |
| `introspection_circuit_state` | Circuit state per AS trust domain/RS workload. |
| `introspection_bulkhead_rejected_total` | Calls blocked by concurrency quota. |
| `introspection_inflight` | Operations currently awaiting network I/O. |
| `introspection_cache_hit_total` | Cache hits split by positive/negative policy. |

### Distinguishing Attempts from Logical Calls

```text
1 logical introspection
   1st attempt: 503
   2nd attempt: 503
   3rd attempt: active=true

logical_call_total += 1
attempt_total += 3
retry_total += 2
logical_outcome = active
```

If you only measure HTTP success rate per attempt, an AS recovering on attempt 3 can look healthier than reality even while latency nears SLO limits. Measure **total latency and retry rate**, not just final success.

### Low-Cardinality Labels

```text
resource_server = {orders, payments, profile}
as_cluster = {auth-primary, auth-failover-same-issuer}
error_class = {timeout, 429, 503, protocol, caller_auth}
attempt_bucket = {1, 2, 3plus}
```

**Never use raw bearer tokens, refresh tokens, `sub`, usernames/emails, HMAC keys, or token digests as metric labels.** These cause PII leakage and cardinality explosions. Random request IDs may be stored in properly permissioned, retained, and redacted audit logs.

### Essential Alerts

- Sudden spike in `retry_total / logical_calls`.
- p95/p99 `introspection_total_duration` approaching or exceeding budget.
- Spikes in AS `429`/`503`/timeouts, frequent circuit breaker openings.
- Rising bulkhead rejections and pool acquire timeouts.
- Spike in 401 `invalid_token` following an AS outage: suspect mis-mapping timeouts to inactive tokens.
- Negative cache inserts rising alongside AS 5xx: suspect caching infrastructure errors improperly.
- AS outbound calls to non-allowlisted endpoints: risk of token egress/misrouting.

## 34. Chaos and Load Testing in Staging

Unit tests are necessary but cannot reproduce all production conditions. Prepare a test AS/throttling proxy with **dedicated bounds and isolated environments**, without production tokens/secrets.

### Safe Chaos Experiments

| Fault injection | What to observe |
|---|---|
| Sustained AS 503 for 60 seconds. | Bounded retries, circuit opens, RS never fails open, recovery once AS is healthy. |
| AS p99 latency increases from 80ms to 700ms. | Deadline behavior, pool saturation, backoff, API p99 latency. |
| AS returns 429 with large Retry-After. | No retrying past deadline or amplifying AS load. |
| 1% TCP resets after AS processed POST. | Retry semantics obey contract; no extra side effects beyond audit/rate counters. |
| Expired/untrusted AS mTLS certificate. | Fail closed and alert; **never disable TLS verification**. |
| One AS cluster replica lags on issuance/revocation. | Consistency/freshness, no overly long negative-caching, never accept revoked tokens past SLA. |
| Caffeine/Redis cache unavailable. | Controlled AS load increase, no fake principals or OOM. |
| 1,000 different fake tokens/sec. | Rate limits, bulkheads, cache cardinality, retry suppression for inactive tokens. |
| 1,000 concurrent requests with the same token. | Single-flight curbs duplicate AS calls, waiters time out properly. |
| Gateway upstream retry additionally enabled. | Total attempts across chain stay bounded, never multiplying indefinitely. |

**Never run chaos tests that disrupt a production AS** without explicit authorization and approved load caps. Mock/staging tests verify security invariants without endangering real users.

### Fault Injection Reproducibility

Every test should record:

- AS stub state/scenario transitions;
- jitter random seed;
- fixed/fake clocks or real-time tolerances;
- HTTP client version and connector;
- maxAttempts, deadline, per-attempt budget;
- permitted AS host/issuer route;
- initial and final cache states;
- expected call count, final auth outcome, and side effects.

Do not demand “run it 100 times to be sure” in place of deterministic fake-clock unit tests; use deterministic tests for logic and chaos/load tests for system interactions.

## 35. Opaque-Token Introspection Retry Test Matrix

The matrix below is grouped into **protocol**, **transport/deadlines**, **caching/concurrency**, **authorization/trust boundaries**, and **operations/client**. Every test must make **AS call count** and **authentication outcome** primary assertions; secondary assertions typically include elapsed time, cache inserts, log redaction, and business side effects.

### Group A — Protocol and Outcome Classification

| ID | Scenario | Expected AS attempts | Safety conditions |
|---|---|---:|---|
| **T01** | Valid HTTP 200 `active:true`. | 1 | No retry, verified metadata present. |
| **T02** | HTTP 200 `active:false`. | 1 | No retry, no principal granted. |
| **T03** | HTTP 200 body missing `active`. | 1 | Protocol error, fail closed. |
| **T04** | HTTP 200 `"active":"false"` string. | 1 | Do not accept truthiness, no retry. |
| **T05** | HTTP 200 malformed/truncated JSON. | 1 default | No principal created; retry only if contract explicit. |
| **T06** | AS HTTP 400 from bad form. | 1 | Never retry code/config bugs. |
| **T07** | AS HTTP 401 from wrong RS credential. | 1 | Never tell Client access token expired. |
| **T08** | AS HTTP 403 from missing introspection permission. | 1 | Permission alert; fail closed. |
| **T09** | AS HTTP 404 from wrong URI. | 1 | Never probe arbitrary endpoints. |
| **T10** | AS HTTP 429 valid `Retry-After`, budget remaining. | ≤ maxAttempts | Proper backoff and never retry earlier than policy. |
| **T11** | Transient AS HTTP 500 allowed by retry policy. | ≤ maxAttempts | Bounded; do not retry all 500s blindly. |
| **T12** | AS HTTP 502/503/504. | ≤ maxAttempts | Backoff/jitter/deadline. |
| **T13** | HTTP 503 then HTTP 200 `active:true`. | 2 | Stop on active, check aud/scope. |
| **T14** | HTTP 503 then HTTP 200 `active:false`. | 2 | Stop on inactive, deny. |
| **T15** | Consecutive HTTP 503 with `maxAttempts=3`. | 3 | Exhausted dependency error, never accept. |
| **T16** | `active:true` but local audience validator denies. | 1 | Never retry policy denials. |
| **T17** | `active:true` but missing scope. | 1 | 403/policy denial, never retry AS. |
| **T18** | `active:true` but wrong tenant/issuer. | 1 | Fail closed, never call another AS. |

### Group B — Transport, Time Budgets, and HTTP Semantics

| ID | Scenario | Expected AS attempts | Safety conditions |
|---|---|---:|---|
| **T19** | TCP connect timeout. | ≤ maxAttempts | Per-attempt and total budget. |
| **T20** | Read timeout after AS receives POST. | ≤ maxAttempts | Retry only if AS contract permits repeats. |
| **T21** | Slow-streaming response body. | ≤ maxAttempts | Total deadline not breached by chunked stream. |
| **T22** | Transient DNS failure. | ≤ maxAttempts | No DNS busy loop, bounded. |
| **T23** | TLS certificate mismatch. | 1 | Never disable TLS verification or fall back to HTTP. |
| **T24** | Pool acquire timeout/bulkhead full. | Usually 0/1 | Never immediately retry without capacity. |
| **T25** | 50ms deadline left, next backoff 200ms. | Stop | Never sleep beyond deadline. |
| **T26** | Retry-After 2s, total budget 800ms. | 1 | Stop, never wait 2s. |
| **T27** | Non-standard Retry-After `0.25`. | Per parse policy | Never implicitly interpret as 250ms. |
| **T28** | Retry-After HTTP-date in the past. | ≤ maxAttempts | Delay ≤0 handled boundedly. |
| **T29** | Retry-After HTTP-date far in future. | 1 | Never sleep indefinitely. |
| **T30** | Overflowing/malformed Retry-After header. | Per parse policy | No integer overflow or token-leaking exceptions. |
| **T31** | `maxAttempts=1`. | 1 | No retry even on AS 503. |
| **T32** | `maxAttempts=3`/`maxRetries=2`. | 3 max | No off-by-one. |
| **T33** | Deterministic retry delay jitter in unit test. | Per fixture | Verify range and expected fake elapsed time. |
| **T34** | HTTP library auto-retries outside app retry. | Within budget | Catch hidden duplicate attempts. |
| **T35** | AS 302 redirect to unknown host. | 1 at allowlisted AS | Never send token/secret to redirect host. |
| **T36** | Caller cancels request mid-retry. | Bounded/cancelled | Release resources, no infinite background retries. |

### Group C — Cache, Concurrency, and Resilience

| ID | Scenario | Expected AS attempts | Safety conditions |
|---|---|---:|---|
| **T37** | Fresh valid positive cache hit. | 0 | Cache unexpired and scope/aud/proof still checked. |
| **T38** | Positive cache TTL expired, AS 503. | ≤ maxAttempts | Never use stale cache to allow. |
| **T39** | AS returns `no-store` and `active:true`. | 1 | Never cache derived metadata against policy. |
| **T40** | AS 503/timeout, retries exhausted. | ≤ maxAttempts | Negative-cache insert count = 0. |
| **T41** | AS `active:false` and short negative-caching allowed. | 1 | Strict false only; never infer expired. |
| **T42** | Negative cache expired, AS later `active:true`. | 1 revalidation | No stale false denials. |
| **T43** | Redis cache down while AS healthy. | Per cache bypass policy | Still verify at AS, never fabricate principal. |
| **T44** | 100 requests same token, single-flight enabled. | ≤ maxAttempts for one in-flight | Never 100 × retries; all waiters bounded. |
| **T45** | 100 different random tokens. | Bounded by rate/bulkhead | No cache exhaustion or retry amplification. |
| **T46** | Circuit breaker already OPEN. | 0 new through breaker | Never accept tokens without permitted fresh cache. |
| **T47** | AS returns `active:false` repeatedly. | 1 per miss | Never counted as dependency failure tripping circuit. |
| **T48** | Retry succeeded but wrong issuer/tenant. | Per policy, usually 1–2 | Never grant access; never call another issuer. |

### Group D — Trust Boundaries, Client, and Operations

| ID | Scenario | Expected AS attempts | Safety conditions |
|---|---|---:|---|
| **T49** | AS A 503, AS B stub `active:true` (trap). | Calls only to AS A | No token fishing/cross-issuer egress. |
| **T50** | Retry #2 accidentally swaps RS client secret. | 1 error/fixture | Test catches credential mix-up, no secret leak. |
| **T51** | Tenant A high load, tenant B healthy. | Per-tenant quota | Bulkhead isolation, B not unfairly blocked. |
| **T52** | DPoP-bound token active after retry, invalid proof. | ≤ maxAttempts | Proof failure still denies. |
| **T53** | mTLS-bound active after retry, invalid cert. | ≤ maxAttempts | Deny, no bearer downgrade. |
| **T54** | Gateway retry 2 × RS retry 3. | Bounded by chain policy | Test actual calls, no unbounded multiplication. |
| **T55** | Client receives 401 invalid_token. | Not an introspection retry | Conditional client refresh, never retry same token endlessly. |
| **T56** | Client receives 403 insufficient_scope. | No introspection retry | No blind refresh. |
| **T57** | Client refresh token rotation race. | Per session single-flight | Never 20 refresh grants with the same old refresh token. |
| **T58** | Payment POST retry after ambiguous timeout. | Per idempotency contract | No double side effects. |
| **T59** | Logs contain raw bearer/refresh token or RS secret. | Security test fails | Redaction, never log headers/form bodies. |
| **T60** | AS 503 recovered, circuit half-open. | Bounded probes | Safe recovery, no flood or fail-open. |
| **T61** | AS HTTP 401 mapped to API 401 `invalid_token`. | 1 | Test catches confusion of operational vs credential semantics. |
| **T62** | AS `active:false` retried and turns active after lag. | 1 per logical call | Never turn a false result into hunting for “success”. |
| **T63** | HMAC/single-flight cache key missing audience/RS. | Per isolation test | Catches cross-resource cache confusion. |
| **T64** | Retry timeout test yet business code still ran. | Per retry budget | Fail security test if any side effects occur. |

**Not all 64 tests need to run on every developer file save.** Split smoke/CI/contract/chaos suites by cost. However, critical security invariants must be in **default CI**, at minimum: **T02, T07, T13–T18, T23–T26, T31–T32, T38–T40, T44, T46, T49, T52–T55, T59, T61, and T64**.

## 36. Runbook When Introspection Retries Spike

### Symptoms

- p99 API latency rises while business SQL remains normal.
- `introspection_attempt_total / introspection_logical_call_total` spikes.
- AS 429/503, socket timeouts, or circuit OPEN appear.
- Clients start receiving many 401s because gateway/RS layers may mis-map dependency errors.
- Pods show growing thread counts, pending connection pool acquisitions, high TLS CPU, or Redis/cache load.

### Step 1: Identify the Root Outcome

```text
API request denied / timed out
    |
    +-- AS returned active:false?        -> terminal token decision
    +-- AS returned HTTP 401/403?        -> RS credential/permission issue
    +-- AS returned 429/503?             -> AS throttling/unavailable
    +-- TCP connect/read timeout?        -> transport/deadline issue
    +-- Circuit OPEN / bulkhead full?    -> capacity/protection
    +-- Cached active expired?           -> stale cache bug
    +-- Wrong issuer/tenant endpoint?    -> trust routing bug
```

**Do not rely solely on API HTTP 401 to conclude the AS returned `active:false`.** A custom handler might be masking timeouts as expired tokens, causing Client refresh/login loops.

### Step 2: Verify Actual Limits

- What is the app `maxAttempts`? Is the HTTP client adding extra automatic retries?
- Does `overallDeadline` truly cover backoff, connect, pool wait, and body reads?
- Is `Retry-After` being parsed as zero or truncated?
- Did the AS change per-introspection-caller rate limits?
- Does the circuit breaker mark `active:false` as success or as a dependency failure?
- Is there a cache stampede when positive cache TTLs expire simultaneously?
- Are 1,000 distinct guessed tokens bypassing single-flight?
- Are the Gateway/Client retrying concurrently with the RS?

### Step 3: Remediate Without Failing Open

1. **Reduce retry amplification:** disable duplicate retry layers, lower `maxAttempts` within budget, trim bursts, and add jitter.
2. **Bound concurrency and queues** per AS/RS, protecting AS capacity; apply `Retry-After`/rate limits per contract.
3. **Verify real transport timeouts** and cancel blocked calls past deadline.
4. If AS credentials are wrong: **fix/rotate the proper RS credential**, do not keep retrying the same secret.
5. During AS outages: use trusted same-issuer failover per contract or AS-permitted fresh positive cache; **never accept unverified tokens**.
6. If the negative cache was polluted by AS failures: invalidate scoped cache namespaces, disable wrong insertions, fix typed error classification.
7. If wrong-AS routing occurred: stop token egress, inspect incident/credential exposure, fix allowlists/registry.
8. If stale positive cache served revoked tokens: fix freshness/invalidation, never raise TTL for availability.

### Step 4: Verify After Recovery

- `active:false` makes only one attempt.
- Single AS 503 followed by health → succeeds from valid active response within ≤deadline.
- Prolonged AS downtime → protected requests fail closed with zero side effects.
- Retry ratio/latency/pool saturation return within SLO thresholds.
- Zero tokens/secrets in logs, traces, or non-allowlisted AS redirect targets.
- Revoked/expired tokens are never reused through stale cache entries.

### Step 5: Postmortem

Document:

- When the incident started, affected AS/RS services, attempts/logical call;
- Which alerts fired early or suffered noise due to conflating inactive tokens and transient failures;
- Whether any unauthorized access occurred or only availability degradation;
- Whether any cross-AS egress, TLS downgrade, or raw token leak occurred;
- Which test cases in matrix T01–T64 remain unautomated;
- Whether AS rate-limit capacity, token cache policy, deadline chain, or retry ownership should change.

**Never print raw tokens “to trace more easily” in a postmortem.** Use request IDs and audit data with proper permissions and retention.

## 37. Anti-Patterns and Fixes

| Anti-pattern | Why it is dangerous | How to test and fix |
|---|---|---|
| Retrying every `Exception` from `OpaqueTokenIntrospector`. | Retries `active:false`, audience denials, and TLS errors. | Typed transport classification, tests T02/T07/T16. |
| Retrying HTTP 200 `active:false`. | AS load, token-guessing DoS, wrong semantics. | Exactly-one-call test. |
| Confusing `maxRetries` into `maxAttempts+1`. | More AS calls than budgeted. | Assert counts and off-by-one. |
| Per-attempt timeout with no total deadline. | Unbounded total latency. | Fake-clock + HTTP watchdog tests. |
| Sleeping for huge `Retry-After`. | Ties up request threads too long. | Test 800ms budget / 2s Retry-After. |
| Retrying AS HTTP 401 with old secret. | Credential/config errors do not self-heal. | Never retry permanent errors. |
| Working around TLS cert validation by disabling TLS. | MITM, raw token/secret leak. | Fail closed + security alert. |
| HTTP client following redirects to any host. | Token exfiltration to attackers. | Deny external redirects; egress tests. |
| Trying another AS after timeout/`active:false`. | Confused deputy, cross-tenant token disclosure. | Trusted AS routing + zero wrong-host calls. |
| Timeout → default `active:true`. | Fail-open authentication. | Outcome invariants. |
| Timeout → `active:false` with long negative cache. | False denials after AS recovers. | No negative cache on dependency errors. |
| Positive cache with infinite `expireAfterAccess`. | Stale tokens after `exp`/revocation. | Absolute freshness/exp bounds. |
| Single-flight key using only token, omitting AS/RS/audience. | Shares outcomes across wrong trust contexts. | Namespaced HMAC keys. |
| No `maximumSize`/queue limits. | Memory/connection pool DoS. | Bounded caches/bulkheads. |
| Circuit OPEN ⇒ skip authentication. | Fail open at peak AS outage. | Fresh verified cache only, else deny. |
| `active:false` counted as circuit dependency failure. | Bot token guessing trips the breaker. | Separate AS decisions from network failures. |
| Retrying shared Spring HTTP interceptor for all POSTs. | Retries non-idempotent business operations. | Scope retries specifically to introspection client/transport. |
| Treating fake-clock unit tests as TLS/network tests. | Misses socket blocking/redirects. | Supplement with WireMock/chaos tests. |
| WireMock 503→200 test without injecting retry adapter. | Misleading/failing test with no retry mechanism. | Instantiate real retrier/wiring, verify 2 calls. |
| Asserting only HTTP 401/503, skipping AS call count. | May leak tokens or multiply attempts despite right status. | Verify outbound URLs/headers/count. |
| Client retrying 401 endlessly with same token. | Request storm without new token. | Controlled refresh, single retry with new token. |
| Gateway blindly retrying payment POSTs. | Double charges. | Idempotency and end-to-end budgets. |
| Skipping per-request DPoP proof after cache hit. | Sender-constrained token replay. | Revalidate proof and replay store. |
| Logging `Authorization` or AS form `token=...`. | Credential leak. | Sanitized telemetry. |

## 38. Retry Testing Implementation Checklist

Before enabling retries for opaque-token introspection:

1. **Identify the right layer:** RS→AS introspection, not Client refresh or Gateway API retries.
2. **AS contract:** `POST /introspect` can be safely retried on designated transport/5xx errors; check rate-limit/audit side effects.
3. **Strict classification:** HTTP 200 `active:true/false` are terminal outcomes; AS HTTP 401/403/400/protocol errors are not retried by default.
4. **Clear retryable set:** timeout/connection reset/502/503/504/429 (and certain 500s when policy permits), never “catch all”.
5. **Finite total deadline** covering queuing, DNS, TLS, network, reads, backoff, and parsing; never just per-attempt timeouts.
6. **Explicit max attempts** tested against off-by-one bugs.
7. **Backoff with jitter** and `Retry-After` respected as minimum delay within deadline.
8. **Never follow AS redirects to foreign hosts**; preserve exact AS/issuer, RS credentials, and TLS trust.
9. **Circuit breakers/bulkheads/rate limits** bounded per AS/RS/tenant; never fail open when circuit is open.
10. **Single-flight** on cache keys containing issuer/RS/audience namespace; waiter deadlines and error cleanup.
11. **Positive cache** must be valid/permitted by AS, capped by `exp`/revocation SLA/no-store.
12. **Negative cache** only from trustworthy cache-permitted `active:false`, never from timeouts/5xx or local policy denials.
13. **Spring adapter** builds principals only from verified AS `active:true`, never from dummy retry-engine enums/booleans.
14. **Post-retry AuthZ** still verifies scope/audience/tenant/owner and sender proof.
15. **Deterministic unit tests:** fake clock, fixed jitter, 503→active, 503→inactive, max attempts, deadline, Retry-After, permanent errors.
16. **HTTP adapter tests:** WireMock/MockWebServer verifying POST form, AS Basic/mTLS authentication, response schema, status, timeouts, redirects, and AS call count.
17. **Security filter tests:** 401 authentication vs dependency errors, zero Controller/DB/event side effects on failure.
18. **Concurrency tests:** 100 requests same token/unique tokens, limiters/single-flight, isolated cache keys.
19. **End-to-end tests:** Client refresh/rotation, Gateway retries, POST idempotency, CORS/challenges, chain deadlines.
20. **Observability:** logical calls vs attempts, retry histograms, AS error categories, no raw token/secret labels.
21. **Chaos/staging tests:** AS outages, high latency, partial responses, DNS/TLS failures, token guessing with capacity caps.
22. **Kill switch:** able to disable retries while preserving verification/fail-closed without full system restarts if architecture supports it.

### Review Questions

**1. When the AS returns `active:false`, should we retry to see if the token might become active again?**  
Not within the same logical introspection call. `active:false` is a valid AS outcome requiring credential rejection. A future request may re-introspect when policy/cache permits, but never token-fish/retry false hunting for success.

**2. Why is `POST /introspect` not automatically retryable like GET?**  
HTTP POST is not idempotent by default; the AS may write audit logs/rate counters or run across replicas. A contract must confirm replaying the request for transient errors is safe.

**3. Does `maxAttempts=3` mean three retries?**  
No. It means one initial call and at most **two retries**, three AS calls total. Check your library API because `maxRetries=3` may total four attempts.

**4. If the AS returns HTTP 401 due to a wrong RS client secret, should we retry?**  
No. That is an RS→AS identity/permission error requiring credential/config fixes. It does not prove the Client's access token expired.

**5. If the AS returns 503 then 200 `active:false`, how many calls occur?**  
Two calls if 503 retries are enabled and deadline remains; **stop immediately at false**, reject the token, and make no third attempt.

**6. Why is a 300ms per-attempt timeout insufficient to guarantee 800ms total?**  
Multiple attempts + backoffs + pool/TLS/DNS/read can exceed 800ms. You need an **overall deadline**, capping each attempt by remaining time and stopping when budget runs out.

**7. What if the AS returns `Retry-After: 2` when 800ms remain in the deadline?**  
Do not retry within that request. `Retry-After` is a minimum wait; never sleep 2 seconds past the deadline.

**8. Can a token that becomes active after a retry call every API?**  
No. Audience, scope, expiration, tenant/owner, and appropriate sender binding must still be verified; `active:true` is only the initial authentication condition.

**9. Why do concurrent cache misses need single-flight?**  
100 requests with the same token could generate up to 300 AS calls if each retries three times. Single-flight deduplicates matching contexts, though each request must still enforce authorization.

**10. When the AS is down, can a circuit breaker return `active:true` from “last known good”?**  
No, if the cache has exceeded its freshness/expiration budget. Only use entries already verified and unexpired per AS policy; otherwise **fail closed**.

**11. Do fake-clock unit tests prove HTTP read timeouts work?**  
No. They only verify policy/logic. Real socket/HTTP adapter tests with delayed bodies, cancellation, and total deadlines are required.

**12. Why must tests assert the AS endpoint and request count rather than just HTTP 401/503?**  
Because the RS could return the expected status **after sending raw tokens to the wrong issuer** or hammering the AS too many times. Correctness includes **preventing credential leaks and load amplification**.

**13. Is AS introspection retry the same as OAuth Client token refresh?**  
No. The RS retries the same token-status check when the AS briefly errs; Client refresh is a grant requesting a new token, involving rotation/`invalid_grant` and different credentials/sessions.

**14. What must be verified for a DPoP token after an AS retry succeeds?**  
Beyond `active:true`, verify the proof signature, key binding, `ath`/`htm`/`htu`, freshness/nonce/`jti`, and replay protection for the **current request**.

**Core takeaway:** **Retries are a bounded fault-tolerance mechanism on the RS→AS path, not a new source of authentication authority.** When testing opaque tokens, prove that **AS `active:true/false` are terminal**, **transient errors only retry within max attempts/total deadline**, **`Retry-After`/jitter/circuit/bulkheads never cause request storms**, **AS credentials/TLS/issuer are never bypassed**, and **caches or timeouts never make an unverified token valid**. A trustworthy test suite combines **fake-clock unit tests, HTTP mock AS, Spring Security integration, concurrency, Gateway, and chaos tests** asserting **AS call count, elapsed time, principal, cache, token egress, and side effects**.

### References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111)
- [Spring Security — OAuth 2.0 Resource Server Opaque Tokens (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security API — OpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html)
- [Spring Security API — SpringOpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html)
- [Spring Security API — BearerTokenAuthenticationEntryPoint](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/BearerTokenAuthenticationEntryPoint.html)
- [Spring Security — MockMvc OAuth2 Test Support](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [WireMock — Stubbing and Scenarios](https://wiremock.org/docs/stateful-behaviour/)
- [WireMock — Simulating Faults](https://wiremock.org/docs/simulating-faults/)
- [Resilience4j — Retry](https://resilience4j.readme.io/docs/retry)
- [Resilience4j — CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker)


