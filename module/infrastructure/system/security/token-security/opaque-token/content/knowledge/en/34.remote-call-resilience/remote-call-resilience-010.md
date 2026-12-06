# Testing Resilience

> **Chapter:** Remote call resilience  
> **Lesson:** Testing resilience  
> **Scope:** Spring Boot/Spring Security Resource Server using **opaque access token** and RFC 7662 introspection over HTTP; token validation, scope, audience, lifetime, revocation, caching, and fault tolerance when the Authorization Server (AS) is slow, overloaded, or unavailable.  
> **Goal:** Build a test suite proving that timeouts, total deadline, selective retry, circuit breaker, bulkhead, rate limiting, valid caching, failover, metrics, degradation, and fail-closed security work properly under real network conditions, while not accidentally accepting unverified tokens.

## 1. What is resilience in introspection?

**Resilience** is the ability of a system to continue behaving **according to its security and operational contract** when a dependency fails. With an opaque access token, a Resource Server (RS) typically must send the token received from an OAuth client to the **Authorization Server** via the introspection endpoint to know whether it is still active.

Example:

```http
GET /api/orders/A-101 HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-access-token-T>
```

The RS calls the AS:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-introspection-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token-T>
```

If the AS is slow, the RS should not hang indefinitely; if the AS does not respond, the RS **must not assume the token is valid**. A resilient system can reject requests in a controlled manner, report accurate metrics, prevent resources from being exhausted, and recover when the AS returns.

**Resilience does not mean “every request is still allowed through when the AS is down”.** For authentication, correctness and safety are more important than returning protected content using an unverified credential.

## 2. Why do opaque tokens create a remote dependency?

An opaque token is usually a reference/random string; the RS does not infer `sub`, `scope`, or `revoked` state by reading the token itself. If the introspection mechanism is used:

```mermaid
flowchart TD
    C[OAuth client] -->|Bearer T| RS[Orders Resource Server]
    RS --> FILTER[BearerTokenAuthenticationFilter]
    FILTER --> AM[AuthenticationManager]
    AM --> PROVIDER[OpaqueTokenAuthenticationProvider]
    PROVIDER --> I[OpaqueTokenIntrospector]
    I --> RES[Timeout / retry / circuit breaker / bulkhead]
    RES --> AS[Authorization Server /introspect]
    AS -->|active=true + claims| PROVIDER
    AS -->|active=false| INVALID[Không tạo authenticated principal]
    RES -->|AS unavailable| FAIL[Fail closed / lỗi hạ tầng]
    PROVIDER --> AUTHZ[Scope / audience / tenant / owner authorization]
```

Consequences:

- The latency of an API request can include introspection latency.
- QPS to the AS can be close to API QPS if there is no cache.
- When the AS is slow, thread/connection pools on the RS can be exhausted.
- When the AS is overloaded, blind retries can amplify the incident.
- When the cache holds `active:true`, revocation may be observed late.
- When one AS or network zone fails, calling another issuer can leak tokens/credentials.

This lesson focuses on **how to test** these characteristics, rather than only introducing resilience design patterns.

## 3. Defining success: safe, correct, and bounded

A resilience test must prove multiple invariants simultaneously:

| Group | Mandatory invariant |
| --- | --- |
| **Security** | Do not create a successful `Authentication` for a token that is unverified or confirmed inactive by the AS |
| **Correctness** | `active:false`, caller credential 401, 429, 5xx, and timeout are **distinct** states |
| **Bounded latency** | Requests have explicit timeouts/deadlines; no indefinite waiting |
| **Bounded resource** | Connections, queues, retry counts, and concurrent requests are bounded |
| **No amplification** | Retries and cache misses do not flood the AS with thousands of requests when it is weak |
| **Recovery** | When the AS recovers → breaker/rate limiter operates again according to policy |
| **Revocation** | Cache does not keep an active token beyond the approved stale window |
| **Isolation** | Tokens/metadata are not mixed across issuers, Resource Servers, or tenants |
| **Privacy** | Do not log raw bearer tokens, AS client secrets, or sensitive introspection responses |
| **Observability** | Metrics distinguish inactive tokens from AS/network outages |

A system with very low p99 that **fails open** when the AS loses connectivity does not meet requirements. A system that safely blocks every request but crashes the entire server due to thread exhaustion is also not resilient yet.

## 4. Read RFC 7662 properly before designing tests

RFC 7662 defines the `active` field as a **required Boolean** in an introspection response.

**Usable token:**

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "sub": "orders-user-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893492900
}
```

**Inactive token or caller is not allowed to know about the specific token:**

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

**Credential that the RS uses to authenticate at the AS is wrong:**

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
```

These outcomes are **not equivalent**:

- `200 active:true`: the token can be authenticated if additional RS contract conditions are met.
- `200 active:false`: the token is rejected; **do not retry just because it is inactive**.
- `401 from AS`: permission/credential error of the RS caller, **does not** prove the user token is revoked.
- `429/5xx/timeout`: the dependency is having issues; do not infer `active:true` or `active:false`.

RFC 7662 allows caching with a data freshness trade-off. Every retry/cache test must start from this distinction.

## 5. Classify errors before choosing resilience techniques

| Observed outcome | Group | Retry? | Circuit breaker? | Authentication |
| --- | --- | --- | --- | --- |
| `200 {"active":true}`, valid metadata | Success | No | Record success | May proceed to authorization |
| `200 {"active":false}` | Token invalid/inactive | **No** | Do not treat as AS failure | Do not authenticate |
| `200 {"active":"true"}` | Protocol/schema invalid | Usually do not retry blindly | Per contract error policy | Do not authenticate |
| `401` wrong RS caller credential | Configuration/security failure | Do not retry with the same credential | Alert/lock failing path | Do not authenticate |
| `403` caller lacks permission | Configuration/security failure | Do not retry blindly | Alert | Do not authenticate |
| `429` AS rate limit | Capacity/rate-limit failure | Conditional, if budget permits | Depends on policy | Do not authenticate without a result |
| `500/502/503/504` | Possible transient/server failure | Only within budget | May record failure | Do not authenticate without a result |
| Connect/read timeout | Network/AS unavailable | Conditional | May record failure | Do not authenticate without a result |
| TLS chain/hostname invalid | Trust failure | **Do not bypass TLS** | Record/alert | Do not authenticate |
| Wrong DNS host/unexpected redirect | Routing/security failure | Do not forward credentials arbitrarily | Record/alert | Do not authenticate |
| Circuit breaker OPEN | Local load protection | Do not call AS | Main breaker state | Fail closed or valid cache |
| Bulkhead full | Local capacity protection | Do not queue indefinitely | Do not automatically treat token as invalid | Fail closed or valid cache |

**A single Java exception is not enough for a retry decision.** The same `OAuth2IntrospectionException` can represent different root causes depending on the implementation. Classification must happen at the HTTP/client boundary or a well-founded adapter before attaching a retry policy.

## 6. State model to test: three main groups

```text
VALIDATED
  AS trả active=true
  + metadata/issuer/audience đáp ứng RS
  => tạo OAuth2AuthenticatedPrincipal.

REJECTED
  AS trả active=false
  hoặc metadata không đạt policy
  => không tạo principal.

UNVERIFIABLE
  AS không phản hồi, credential RS sai,
  429/5xx, TLS trust lỗi, malformed protocol
  => không tạo principal; báo dependency failure thích hợp.
```

In both `REJECTED` and `UNVERIFIABLE`, the protected endpoint must not return business data. However:

- `REJECTED` is typically presented to the client as `401 invalid_token` per Bearer handling.
- `UNVERIFIABLE` is not proof of an invalid token; the HTTP status returned may be `503`/`5xx` or another status depending on Spring Security and error mapping.
- Missing scope **after successful authentication** is typically `403 insufficient_scope`.

Therefore, **do not assert that every incident is HTTP 401**. You need to test **the rejection reason, absence of an authenticated principal, absence of data, and absence of side effects**.

## 7. Test pyramid for remote call resilience

```mermaid
flowchart BT
    UNIT[Unit: classifier, retry decision, cache TTL, fake clock]
    UNIT --> ADAPTER[Component: OpaqueTokenIntrospector decorator]
    ADAPTER --> HTTP[HTTP stub: WireMock / MockWebServer AS]
    HTTP --> APP[Integration: MockMvc + real Bearer filter]
    APP --> CHAOS[Staging chaos: proxy faults, AS outage, multi replica]
    CHAOS --> LOAD[Load/SLO: p95/p99, saturation, recovery]
```

| Test level | Strengths | Limitations |
| --- | --- | --- |
| Pure unit | Fast, stable, tests every branch | Does not test real HTTP/sockets |
| Wrapper + fake delegate | Tests retry/breaker/cache per contract | Does not prove HTTP statuses are classified properly |
| HTTP AS stub | Tests `POST`, Basic credentials, JSON, and delays | Does not simulate the entire production infrastructure |
| MockMvc + filter chain | Tests Bearer request through provider/introspector | May only mock the AS depending on configuration |
| Fault proxy + staging | Catches TCP reset, TLS, DNS, connection pool, multi-replica | Slow/complex, requires isolation |
| Load/soak | Proves capacity/SLO and recovery | Requires measurement data and proper workload |

**Spring Security Test `opaqueToken()` creates a pre-built Authentication** without calling HTTP introspection. It is useful for controller authorization but **is not a remote resilience test**. There must be tests that pass `Authorization: Bearer T` through the real introspector or HTTP stub.

## 8. Choose acceptance criteria before measuring

Example **hypothetical goals for an Orders API**, not a universal standard:

```text
Normal:
  API p99 latency budget: 400 ms.
  Introspection p95 <= 100 ms (observed baseline).
  Protected request success only with verified token.

Degraded:
  AS slow or unreachable.
  Per-request total introspection budget <= 300 ms.
  At most 2 attempts, if first failure is retryable.
  No unbounded queue.
  No successful authentication without trusted result.

Revocation:
  Maximum accepted stale-positive cache window <= 5 seconds.
  High-risk delete route may require fresh introspection.

Recovery:
  Once AS recovers, breaker/probes must permit recovery.
  Metrics must distinguish AS down vs inactive tokens.
```

The numbers need to be adjusted to real SLA/SLOs. Tests should not assert exact millisecond timings on unstable CI; use **virtual time for logic** and **latency thresholds with headroom** for integration load tests.

Do not check p99 on a few single requests: percentiles require meaningful sample sizes and workloads.

## 9. What layers do timeouts have?

You need to separate:

- **DNS resolution timeout**: the AS hostname cannot be resolved.
- **Connection timeout**: unable to establish a TCP connection.
- **TLS handshake timeout**: unable to complete the security handshake.
- **Connection pool acquire timeout**: unable to acquire an idle connection.
- **Response/read timeout**: socket connected, but the AS does not send a response fast enough.
- **Total deadline**: time limit for the entire introspection operation, including queue, retries, backoff, and overhead.

A test where “the AS sleeps for 10 seconds” may only test **read timeout**, not connection timeout or pool acquire timeout.

**Important:** Configuring `connect-timeout=200ms` does not by itself guarantee the entire operation completes within 200ms. If the client needs to retry, or DNS or TLS is slow, total latency can be much larger.

## 10. Total deadline: sum all costs

Example hypothetical policy:

```text
Attempt 1: connect <= 100ms, read <= 180ms
Backoff: <= 50ms
Attempt 2: connect <= 100ms, read <= 180ms
Other overhead: >= 0ms

Worst-case upper bound sơ bộ:
  100 + 180 + 50 + 100 + 180 = 610ms + overhead
```

If an API request only has a 500ms budget, the configuration above **does not meet it**.

An ideal total deadline:

```text
remaining = deadline - monotonicNow()

before each attempt:
  if remaining <= 0 -> fail closed
  connect_timeout = min(configConnect, remaining)
  read_timeout    = min(configRead, remaining)
  retry only if remaining covers wait + next attempt budget
```

This is **policy pseudocode**. A real implementation needs an HTTP client/time limiter with cancellation support and handling; a Java blocking socket call might not stop immediately when a thread is interrupted. **Do not claim that `TimeLimiter` alone guarantees cancelling I/O** if the transport does not support cancellation.

Test deadlines using a monotonic clock such as `System.nanoTime()` for elapsed measurements; do not use wall-clock `Instant.now()` to compare durations due to NTP/clock adjustments.

## 11. Test timeouts by layer, not just a single “network down” test

| Fault injected | Injection point | Key assertion |
| --- | --- | --- |
| DNS NXDOMAIN | Resolver/test network | Do not send credentials to another host; fail bounded |
| TCP connect refused | Fault proxy/closed port | Fail closed and no infinite retry loop |
| TCP SYN drop | Network proxy/firewall test | Connect timeout takes effect |
| TLS handshake stall | Test TLS proxy | Handshake/deadline bounded |
| Cert expired/wrong hostname | Test HTTPS AS | No trust-all fallback used |
| AS delays response headers | HTTP stub | Read timeout takes effect |
| AS sends headers then extremely slow body | HTTP stub | Read/total deadline still protects |
| Connection pool exhausted | Limited pool + concurrent calls | Acquire timeout/queue limit |
| HTTP 503 | AS stub | Selective retry, breaker metrics |
| HTTP 429 | AS stub | Rate/backoff policy, no thundering herd |
| Partial JSON then close | AS stub/proxy | Parser error fails closed |
| Redirect to an unexpected domain | AS stub | Do not forward token/RS secret |

A test suite that only returns an immediate `500` will miss most socket/pool/latency risks.

## 12. Retry: only for legitimately transient errors

**Retrying cannot make an inactive token become active** in any permitted way. A revoked or nonexistent token should be rejected; calling the AS again only increases load and can create misleading signals.

Example policy:

| Scenario | Retry |
| --- | --- |
| `active:false` | No |
| Wrong issuer/audience/scope | No |
| RS credential 401/403 | No, credential/policy must be fixed |
| TLS certificate verify failure | No |
| HTTP 400 malformed request | No |
| HTTP 429 | Only when `Retry-After`/budget fits and the AS contract permits |
| HTTP 503, connection reset, transient timeout | May retry a finite number of times |
| Prolonged anomalous HTTP 500 | May retry sparingly, circuit breaker needed |
| Unknown exception | Default to **no retry** until classified |
| Circuit breaker OPEN | Do not create a continuous retry loop against the breaker |
| Bulkhead full | Load shedding, do not turn into an unbounded queue |

HTTP `POST` introspection is a state query operation, but the AS may write audit logs, enforce rate limits, and query a database. Do not enable infinite retries just because it is “read-like”.

**Max attempts** in Resilience4j Retry includes **the initial call**, for example `maxAttempts=2` means at most two attempts in total, not two retries after the first attempt.

## 13. Retry amplification and thundering herd

Suppose:

```text
Orders API instances = 20
Each instance receives 1000 protected requests/second
No cache, each request introspects once:
  AS receives ~20,000 introspection calls/second

If 3 attempts per request during outage:
  AS may see up to ~60,000 calls/second
```

These numbers only illustrate multiplication, not measurements of a real system.

Load tests need to count **logical requests**, **actual AS attempts**, and **retry ratio**:

```text
retry_amplification =
  total_actual_introspection_attempts /
  total_logical_introspection_operations
```

Mitigations:

- Retry ≤ budget, only for transient errors.
- Exponential backoff + bounded jitter.
- Circuit breaker transitions to OPEN when the AS errors/degrades.
- Bulkhead limits active calls, with a bounded queue or queue=0.
- Valid caching and single-flight for the same key (if policy permits).
- Rate limit at the RS, instead of pushing the entire overload onto the AS.
- Capacity planning between the number of RS replicas and AS throughput.

**Do not use a synchronized global lock** around all tokens to prevent stampedes; it can turn a single slow token into a bottleneck for all users.

## 14. Circuit breaker: CLOSED, OPEN, HALF_OPEN states

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: failure/slow-call threshold
    OPEN --> HALF_OPEN: wait interval elapsed + probe permitted
    HALF_OPEN --> CLOSED: probes within success policy
    HALF_OPEN --> OPEN: failure threshold during probes
```

Definitions:

- **CLOSED:** lets calls pass through and records outcomes.
- **OPEN:** rejects direct AS calls, protecting the dependency and RS resources.
- **HALF_OPEN:** tries a limited number of calls to test whether the AS has recovered.

A breaker **does not authenticate a token**. When OPEN, it must return an unverifiable error or use a verified cache entry that is **still valid under policy**, never a default principal.

Tests must verify both **opening** and **closing again**, not just “opening the breaker on errors”. If the breaker stays stuck OPEN forever, the system cannot self-recover even after the AS comes back up.

## 15. Classify breaker outcomes securely

A major trap: Resilience4j CircuitBreaker by default may count many exceptions as failures if unconfigured.

If a client repeatedly sends invalid tokens, the delegate may throw `BadOpaqueTokenException`. That is a **valid authentication outcome from the AS**, not an outage. If the breaker counts it as an infrastructure failure, an attacker can intentionally force the breaker OPEN — a form of denial-of-service.

Recommended policy:

- **Do not increase AS failure rate** for `active:false`/`BadOpaqueTokenException` representing rejected tokens.
- **Do not retry** this outcome.
- Count AS timeouts/5xx/connection failures as dependency failures that can open the breaker.
- AS 401 due to wrong RS credentials requires an immediate alert; may not retry, with circuit breaker behavior per runbook.
- Metadata wrong audience is a **policy rejection**, not proof that the AS is unavailable.
- Do not swallow the exception just because it is “ignored by the breaker”: the request must still **be rejected**.

If a Resilience4j config uses `ignoreExceptions(BadOpaqueTokenException.class)`, it only changes how the breaker **counts metrics**, without turning the exception into a successful Authentication.

Test at minimum:

```text
100 invalid tokens, AS reachable:
  100 authentication rejections
  0 successful protected responses
  breaker does NOT open solely because tokens invalid

100 AS timeouts:
  bounded attempts
  breaker may open per thresholds
  0 successful responses for unverified tokens
```

## 16. Test circuit breaker via controlled Clock/Scheduler

Avoid:

```java
Thread.sleep(10000);
```

in a unit test suite. You can use:

- Controllable clock/scheduler in custom-written components.
- Resilience4j test hooks/state transitions appropriate for the version.
- Mocked state machine for decorator unit integration.
- A few real integration tests to verify time-based transitions work.

Cases:

| State | Input | Expected |
| --- | --- | --- |
| CLOSED | AS returns active true | Correct principal, breaker does not open |
| CLOSED | AS returns inactive | Reject token, do not increment infra failures |
| CLOSED | AS times out repeatedly | OPEN when threshold/minimum calls are reached |
| OPEN | Request with new token | Do not call AS, fail closed or fresh cache per policy |
| OPEN | Cached token expired | Do not allow through |
| HALF_OPEN | AS recovers | Limited probes, may transition to CLOSED |
| HALF_OPEN | AS still failing | Return to OPEN |
| CLOSED after recovery | Revoked token | AS active false, do not reuse old principal |

**Do not assume the threshold triggers after exactly N exceptions** if the breaker has a different sliding-window minimum-number-of-calls/failure-rate config. Test according to the declared configuration.

## 17. How should retry and circuit breaker be ordered?

One possible chain:

```text
Request
  -> auth cache lookup
  -> optional bulkhead
  -> circuit breaker
  -> retry (transient only)
  -> HTTP introspection transport
  -> semantic validation (active, audience, issuer)
```

However, there are two design choices to understand:

- **Breaker wraps the entire logical retry operation:** one operation consisting of multiple attempts counts as one outcome at the breaker.
- **Breaker wraps each transport attempt:** the breaker sees every attempt, may open faster, and requires different metrics/tuning.

There is no single right order for every SLO, but **tests must lock down one model and measure actual attempts**. If both a service proxy and the app have retries, actual call counts can multiply together.

Do not wrap `BadOpaqueTokenException` inside `TransientException` and retry it. Validation after the HTTP response must distinguish semantic rejection from transient outage before deciding.

## 18. Resilience4j example: policy retries only classified errors

This is structural code, where `TransientIntrospectionFailure` is an **application-defined exception** created only when the HTTP adapter receives a retryable failure:

```java
import java.time.Duration;
import java.util.function.Supplier;

import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import io.github.resilience4j.retry.Retry;
import io.github.resilience4j.retry.RetryConfig;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

final class ResilientIntrospector implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector remote;
    private final Retry retry;
    private final CircuitBreaker breaker;

    ResilientIntrospector(OpaqueTokenIntrospector remote) {
        this.remote = remote;

        this.retry = Retry.of("oauth-introspection",
            RetryConfig.custom()
                .maxAttempts(2) // Bao gồm lần đầu.
                .waitDuration(Duration.ofMillis(75))
                .retryOnException(ex ->
                    ex instanceof TransientIntrospectionFailure)
                .build());

        this.breaker = CircuitBreaker.of("oauth-introspection",
            CircuitBreakerConfig.custom()
                .failureRateThreshold(50f)
                .minimumNumberOfCalls(10)
                .slidingWindowSize(20)
                .ignoreExceptions(BadOpaqueTokenException.class)
                .build());
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        Supplier<OAuth2AuthenticatedPrincipal> logicalCall =
            () -> retry.executeSupplier(() -> remote.introspect(token));

        return breaker.executeSupplier(logicalCall);
    }
}

// Class do ứng dụng định nghĩa, chỉ dùng cho lỗi remote tạm thời.
final class TransientIntrospectionFailure extends RuntimeException {
    TransientIntrospectionFailure(String reason, Throwable cause) {
        super(reason, cause);
    }
}
```

**Important note:** this is a mechanism example, **not a production configuration**. It does not configure connect/read timeouts, enforce a bulkhead limit, enforce a total deadline, implement metrics/log sanitization, or **automatically classify exceptions from the Spring HTTP client**. All of these must be provided/tested at other layers.

`CircuitBreakerConfig` may need a `recordException`/`ignoreException` predicate depending on the version and policy. Do not use the default “every exception is an AS failure” if invalid tokens could open the breaker. In the demo, some failures outside `BadOpaqueTokenException` are still counted by the breaker; production should define a more precise classifier.

## 19. Unit testing retry: mandatory counting of actual attempts

With a fake delegate having a counter:

```java
AtomicInteger calls = new AtomicInteger();

OpaqueTokenIntrospector remote = token -> {
    int n = calls.incrementAndGet();

    if (n == 1) {
        throw new TransientIntrospectionFailure(
            "Simulated transient timeout", null
        );
    }

    return testPrincipal("orders-user-42", "SCOPE_orders:read");
};

var resilient = new ResilientIntrospector(remote);

OAuth2AuthenticatedPrincipal principal =
    resilient.introspect("test-token");

assertEquals("orders-user-42", principal.getName());
assertEquals(2, calls.get());
```

`testPrincipal` is a hypothetical fixture helper; not a Spring API. Contrasting test:

```java
AtomicInteger calls = new AtomicInteger();
OpaqueTokenIntrospector remote = token -> {
    calls.incrementAndGet();
    throw new BadOpaqueTokenException("Inactive test token");
};

var resilient = new ResilientIntrospector(remote);

assertThrows(BadOpaqueTokenException.class,
    () -> resilient.introspect("revoked-token"));

assertEquals(1, calls.get()); // Không retry inactive token.
```

Besides checking call counts, you need to assert **no successful authorities/principal** after an error. Do not use production tokens in tests.

## 20. Why must the exception classifier be tested separately?

A `TransientIntrospectionFailure` class is only useful if the HTTP adapter classifies properly:

```text
HTTP 200 active=false
  -> BadOpaqueTokenException
  -> no retry, count auth rejection

AS 503 / connect timeout
  -> TransientIntrospectionFailure
  -> bounded retry, count AS failure

AS 401 invalid RS credential
  -> InfrastructureConfigurationFailure
  -> no retry with same credentials, alert

TLS certificate mismatch
  -> TrustConfigurationFailure
  -> no unsafe retry/SSL bypass

HTTP 200 malformed JSON
  -> ProtocolFailure
  -> fail closed, alert contract drift
```

These exception names other than `BadOpaqueTokenException` are **application-defined types in the design**, not built-in Spring Security classes.

If the `SpringOpaqueTokenIntrospector` or `RestClientOpaqueTokenIntrospector` delegate throws exceptions with different structures across versions, do not force every `OAuth2IntrospectionException` into “retryable 503”. You must have unit/HTTP contract tests for each status and root cause.

## 21. Bulkhead: protect thread pools and connection pools

A bulkhead limits how many introspection requests can run concurrently, preventing a slow AS from holding all RS threads.

Example limits:

```text
max concurrent introspection calls = 40
max waiting calls = 20
max wait for slot = 30ms
otherwise shed load / fail closed
```

These are **illustrative values**.

Tests need to generate more concurrent requests than capacity and then assert:

- In-flight calls ≤ configured limit.
- Queue does not grow without bound.
- Requests rejected by the bulkhead do not become authenticated principals.
- The system does not deadlock when slots are released.
- The bulkhead does not retain raw tokens in queue logs.
- Memory, threads, and connection pools return to normal after a fault.
- If traffic comes from multiple tenants, one tenant does not occupy the entire capacity for too long.

**Circuit breaker and bulkhead differ:** a breaker decides whether to call the dependency based on failure history; a bulkhead limits concurrency. A CLOSED breaker does not mean the AS has enough connections.

## 22. Rate limiting and load shedding for introspection hotspots

When the AS is already overloaded, the RS should reduce new calls rather than pushing all requests onto the dependency.

Test with 429:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
```

Questions that must be answered:

- Does the RS understand `Retry-After` if the contract uses it?
- If retrying after 2 seconds while the API request only has a 300ms deadline, does the RS **reject in a controlled manner** instead of holding the request?
- Is there jitter so thousands of RS replicas do not retry at the exact same moment?
- Can a single tenant generate a flood of invalid tokens to consume all introspection quota?
- Is the retry count multiplied by proxy/SDK/service mesh?
- When the limiter rejects, does security **fail closed**?

`429` does not make a token inactive; it is a quota/capacity signal. Do not turn it into `200 active:true` or apply a fallback for all tokens.

## 23. Cache: when is it resilience, when is it a risk?

RFC 7662 permits the RS to cache introspection responses to improve performance/reduce load, but token state can change when the AS revokes a token.

| Scenario | Use cached principal? |
| --- | --- |
| Cache miss, AS active true | After verification and policy checks |
| **Unexpired** cache hit, matching issuer/RS/tenant/policy | Possibly, if TTL/revoke SLO is approved |
| Expired cache hit (past TTL) | **No** |
| Token reached `exp` while cache TTL has not expired | **No**, TTL must be capped by `exp` |
| Cache hit from a different issuer | **No** |
| Orders cache hit reused for Billing | **No** |
| Cache contains old scopes after policy change | Invalidate/version it, do not use automatically |
| AS unavailable, cache miss | **Do not** create principal |
| AS unavailable, unexpired cache | Only use if **explicit policy permits** |
| AS unavailable, cache expired | **Fail closed** |
| Cache read error/corruption | Fail closed, do not assume `active:true` |

**Resilience must not mean “unbounded stale-while-revalidate”.** A revoked token can be exploited during the window while the cache remains active.

## 24. Cache fallback test with a fake clock

Use a controllable `Clock` instead of `Thread.sleep`:

```java
Clock fixed = Clock.fixed(
    Instant.parse("2030-01-01T10:00:00Z"),
    ZoneOffset.UTC
);
```

Test model:

```text
T0:  AS active=true, exp=T0+60s.
     RS cache ttl=5s.

T0+1s: AS outage.
         cache hit T còn hạn, policy cho phép -> có thể accept.

T0+5s: cache hết hạn.
         AS vẫn outage -> reject; no authenticated principal.

T0+6s: AS phục hồi, T revoked.
         introspection active=false -> reject.

T0+7s: Client dùng token mới T2.
         AS active=true, correct scope/aud -> accept if authorized.
```

Tests must count delegate calls and verify there is no automatic fallback using an expired `active:true`. Do not extract `expiresAt` from client-controlled token text; expiry metadata must be confirmed by the AS.

If the AS does not return `exp`, cache TTL still needs an explicit bound; do not default to “never expires”.

## 25. Revocation visibility SLO is part of resilience

An opaque access token can be revoked by the AS before `exp`:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders RS
    participant K as Introspection Cache
    participant AS as Authorization Server

    C->>RS: Bearer T
    RS->>AS: Introspect T
    AS-->>RS: active=true
    RS->>K: Cache T (TTL bounded)
    AS->>AS: Revoke T
    C->>RS: Bearer T after revoke
    RS->>K: Lookup
    K-->>RS: active=true if stale entry still valid
    Note over RS,AS: Visibility lag must fit revocation SLO
    RS->>AS: Re-introspect on expiry/invalidation
    AS-->>RS: active=false
    RS-->>C: Deny
```

Tests need to distinguish:

- **Revocation effect at the AS:** the AS stores `revoked` and returns `active:false`.
- **Revocation effect at the RS:** depends on cache/invalidation duration and replicas.
- **In-flight requests:** those that already passed authentication before revocation may continue per policy/transaction; not every request is cancelled instantaneously.

For high-risk endpoints (money transfers, deleting data), you may skip cached positive results or apply additional authorization confirmation steps. That difference must be reflected in policy and tests; do not use one long default TTL for all APIs.

## 26. Positive cache, negative cache, and tokens before `nbf`

Negative caching `active:false` can reduce load from junk tokens, but it also has traps:

- The AS may return false because the token has not reached `nbf`.
- AS replication may not yet see a newly issued token.
- An RS caller may not be allowed to view the token at the current time.
- After fixing configuration/scopes, visibility state may change.
- A negative cache entry for one issuer/tenant must not be reused for another caller.

Test:

```text
At T0: token is inactive/not visible.
At T0+1s: token becomes active under AS contract.
If negative cache TTL=60s:
  RS could deny legitimate token for 59s longer.
```

This may or may not be acceptable depending on the contract, but it must **be decided and measured**, not assumed that every `active:false` is permanent.

Do not use a negative-cached “wrong token” as evidence to grant access when the AS cannot be reached. Negative cache can only **deny**, not grant access.

## 27. Cache isolation and token privacy

A wrong key:

```text
cache[raw_token] = principal_for_orders_rs
```

Risks:

- Raw tokens exposed via key dumps, instrumentation, metrics, or logs.
- Billing RS reuses the principal/metadata of Orders.
- Tenant A/B share one key even though AS projections differ.
- Audience/scope policy changes without cached entries being invalidated.

Reference key:

```text
issuer_id | resource_server_id | trusted_tenant_id | policy_version
    | HMAC-SHA256(K_cache, raw_access_token)
```

The HMAC key must be kept secret with a rotation/retention policy. Do not use the hash/fingerprint as a high-cardinality metric label.

Tests must prove that another RS/tenant **does not hit** an entry from a previous context, even when the raw token string is identical. If the AS returns different per-RS privacy projections, cache isolation is a **security requirement**, not merely an architectural optimization.

## 28. Single-flight technique to prevent cache stampede

When hundreds of requests use the same T simultaneously, a cache miss can generate many calls to the AS.

**Single-flight** merges concurrent requests for the same cache key into a single in-progress introspection operation.

Model:

```text
100 concurrent requests for token T
   -> first request acquires per-key flight
   -> delegate.introspect(T) once
   -> other requests await same result within bounded deadline
   -> all see same active/invalid/unavailable outcome
```


Test:

- 100 requests with the same token → delegate calls reduced per policy.
- Two different tokens → do not share a global lock.
- Result `active:false` → all waiters receive failure, no fake principal.
- Result timeout → all waiters do not hang indefinitely; flight is cleaned up.
- One waiter cancelling its request does not break all other requests if design does not require it.
- Do not retain raw tokens in static maps/lifecycle for too long.
- Miss after revocation must go to AS/cached invalidation properly.
- Shared cache across multiple replicas can still stampede; in-JVM single-flight is not enough to solve it across the whole cluster.

**Do not use a system-wide mutex** just to reduce introspection traffic: it creates head-of-line blocking for all users.

## 29. HTTP stub AS: test the actual wire contract

Use **WireMock**, **MockWebServer**, or equivalent so the RS calls a fake AS in the test environment.

With Spring Security Servlet, use `SpringOpaqueTokenIntrospector` or `RestClientOpaqueTokenIntrospector` matching the BOM, and a local endpoint:

```http
POST /oauth/introspect HTTP/1.1
Host: 127.0.0.1:<test-port>
Authorization: Basic <test-only-rs-credential>
Content-Type: application/x-www-form-urlencoded

token=token-orders-read
```

Tests must verify:

- `POST` rather than moving the token into a query URL.
- `Content-Type` form-urlencoded.
- AS caller credentials used by the RS, not the user Bearer token.
- Token in body is properly encoded.
- Timeouts/HTTP errors actually flow through **the HTTP client used in production**.
- No logging of sensitive `Authorization`/body.
- When AS responds `active:false`, no Authentication is created.
- When AS returns 503, the retry policy is applied the exact number of times.

**HTTP loopback without TLS is acceptable for isolated tests**; staging/prod must test TLS/hostname/trust separately.

## 30. WireMock example testing `active:false` without retry

Pseudo-test using WireMock 3/JUnit 5 and project-appropriate APIs:

```java
@Test
void inactiveTokenIsNotRetried() {
    as.stubFor(post(urlEqualTo("/oauth/introspect"))
        .withRequestBody(containing("token=revoked-token"))
        .willReturn(okJson("{\"active\":false}")));

    assertThrows(BadOpaqueTokenException.class,
        () -> introspector.introspect("revoked-token"));

    as.verify(1,
        postRequestedFor(urlEqualTo("/oauth/introspect"))
            .withRequestBody(containing("token=revoked-token")));
}
```

The variables `as` and `introspector` are pre-configured test fixtures: `as` is a `WireMockServer` on a random local port, `introspector` is a production-like HTTP delegate + resilience wrapper.

Notes:

- Checking the specific exception type may need adjustment per Spring Security version/adapter.
- What matters is **no principal** and **only one attempt** for an inactive token.
- Placing `BadOpaqueTokenException` in the breaker ignore set does not mean the request is permitted.
- Do not use raw production tokens for testing.

If a test only uses `when(mock.introspect(...)).thenThrow(...)`, it does not prove the wire parser for `active:false` works. Both unit and HTTP contract tests are needed.

## 31. WireMock example with AS 503 then recovery

An AS stub can simulate:

```text
Attempt 1 -> HTTP 503
Attempt 2 -> HTTP 200 {"active":true,"scope":"orders:read",...}
```

Test assertions:

1. Retry happens only if the classifier considers 503 transient.
2. Total attempts do not exceed `maxAttempts`.
3. Backoff/deadline allows the second attempt.
4. Upon receiving `active:true`, still check issuer/audience/scope/tenant.
5. If AS continues returning 503, **no** principal after exhaustion.
6. Retry loop does not log T or credentials.
7. Circuit breaker counters match the chosen logical operation/attempt model.

Either WireMock Scenarios or a fake response sequence works. Tests must automatically reset scenario/count between test cases, without relying on JUnit execution order.

**Do not write an “eventually 200” test and ignore the attempt count.** An infinite-retry implementation can also pass when the AS returns 200 after several tries and still be dangerous during a production outage.

## 32. HTTP faults: delay, reset, truncation, and slow body

An immediate HTTP 503 is very different from a hanging socket. When testing the HTTP layer:

| Fault | How to simulate | What to measure |
| --- | --- | --- |
| Response header delay | HTTP stub delayed response | Read/total timeout |
| Fixed 503 | HTTP stub status | Retry classifier, breaker |
| Empty response | Stub reset/EOF | Parser/connection failure |
| Body truncation | Close after partial JSON | Fail closed |
| Malformed JSON | Return `{"active":` | Reject, no principal |
| Slow streaming body | Chunked delay | Total deadline |
| Connection refused | Port with no server | Connect failure |
| Half-open connection | Fault proxy | Cancellation/deadline |
| TLS mismatch | Test HTTPS endpoint wrong cert | Trust validation, no bypass |
| Redirect 302 | Stub redirect to different host | Do not forward token/secret |

In WireMock there are multiple ways to inject delays/faults; check the API of your test dependency version. **Do not claim a simple stub can accurately simulate TCP SYN drop, TLS handshake stall, or DNS split** — use an appropriate network fault proxy for those cases.

## 33. MockMvc testing the entire Bearer authentication pipeline

Unit testing `OpaqueTokenIntrospector` does not prove the Spring Security filter chain used the right bean.

With Spring MVC:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrdersResilienceIT {

    @Autowired
    MockMvc mvc;

    @Test
    void unavailableIntrospectionNeverOpensProtectedEndpoint()
            throws Exception {

        // Test AS stub trả 503/timeout.
        // Bean introspector thật phải trỏ vào AS stub.

        mvc.perform(get("/api/orders/A-101")
                .header("Authorization", "Bearer test-token"))
            .andExpect(result -> {
                int status = result.getResponse().getStatus();
                assertTrue(status >= 400);
            });

        // Bổ sung assert không có protected payload/DB side effect.
        // Verify AS stub ghi đúng attempts trong retry budget.
    }
}
```

**This example is only a skeleton**; real test AS server, controller, fixtures, and policy error handler are needed. Asserting `status >= 400` is insufficient if the app returns `404` due to a wrong route; add checks verifying the request went through the introspector and check protected data.

Do not use `.with(opaqueToken())` for remote outage tests: that helper creates a mock Authentication and **skips HTTP introspection**. There should be a separate test with a real Bearer header and mock/stub AS.

## 34. Mocking at the right boundary so tests aren't “false green”

| Test setup | What it tests | What it cannot test |
| --- | --- | --- |
| `opaqueToken()` Spring Security Test | HTTP/method authorization once Authentication exists | AS resilience, HTTP token validation |
| `@MockitoBean OpaqueTokenIntrospector` | Filter/provider calls the right bean, error propagation | Actual HTTP requests, parser, TLS |
| Decorator + fake delegate | Retry/breaker/cache policy | Real HTTP status-to-exception classifier |
| Real introspector + WireMock | HTTP form/auth, active/status errors | Real AS, distributed network/caches |
| Real AS staging + network proxy | TLS/registration/outage/revoke, load behavior | All production failures if environment is not equivalent |

With `@MockitoBean` in Spring Framework 6.2+ (or `@MockBean` in older Boot releases), you need `verify(introspector).introspect(T)` to confirm the mock was actually invoked. If a request returns 200 without invoking the mock, there may be another chain/bean or a `permitAll` endpoint.

Since Spring Security 7.1, the documentation also introduces `RestClientOpaqueTokenIntrospector`; other versions have `SpringOpaqueTokenIntrospector`. **Choose the HTTP delegate matching the actual Spring Security BOM**, rather than copying constructors/builders from another release.

## 35. Protecting HTTP 401 and 403 during degradation

Resilience tests should distinguish **authentication** from **authorization**.

| Scenario | Result |
| --- | --- |
| No Bearer token, endpoint requires auth | Usually 401 |
| AS returns `active:false` | Usually 401 invalid token |
| Active token with only `orders:read` calling POST needing `orders:write` | Usually 403 insufficient_scope |
| Active token, right scope, wrong owner/tenant | 403 or 404 per policy |
| AS 503/timeout | No protected data; status per mapping |
| Circuit OPEN, token unverified | No protected data; status per mapping |
| Unexpired cache hit per policy, right scope/tenant | May proceed to authorization |
| Cached principal active but request has wrong owner | Must be 403/404 even on cache hit |

A common mistake: fallback principal having `SCOPE_read` when the AS is down. That still grants unauthorized read access. **Do not create any scope when the token has not been verified**, even a read-only scope.

## 36. Capacity testing: QPS, concurrency, Little's Law

A useful steady-state relationship:

\[
L \approx \lambda W
\]

Where:

- \(L\): average number of concurrent introspection calls.
- \(\lambda\): calls per second.
- \(W\): duration per call in seconds.

Example:

```text
Introspection throughput: 1,000 calls/s
Mean latency: 0.1s
Estimated concurrent in-flight: ~100

If AS slows to 1s:
Estimated in-flight: ~1,000 (10x)
```

This is an approximate capacity calculation via Little's Law, **not an exact prediction** for bursty traffic, queue overflow, and retries.

Load tests need to measure:

- AS attempts/s and logical API requests/s.
- In-flight introspections.
- Connection pool active/idle/pending.
- Thread pool saturation and rejected tasks.
- Queue length and time in queue.
- Introspection latency p50/p95/p99.
- API latency and protected response error rate.
- Retry amplification.
- Cache hit/miss/stale window.
- Recovery time after dependency becomes healthy again.

**If AS latency increases 10x, the same throughput may require 10x concurrency**; bulkhead/limiters must prevent unbounded growth instead of waiting for the JVM to run out of threads.

## 37. Soak tests and leaks after faults

A 30-second test may fail to detect connection/heap/thread leaks. A longer soak test under legitimate workload can catch:

- HTTP client failing to close response body/socket after timeout.
- Bulkhead permits not released on exception.
- Circuit breaker transitions dropping requests or deadlocking.
- Cache retaining tokens/claims longer than TTL.
- Single-flight entries not cleared after timeout/cancel.
- Executor queues growing over time.
- High-cardinality Micrometer metrics by token/sub.
- Error logs containing raw HTTP form bodies on every fault.
- Retry schedulers holding futures after the request was cancelled.

**Do not use real tokens or user PII** in load/soak environments. When testing staging AS, use approved test credentials, tenants, and synthetic data to avoid incurring costs or affecting real users.

## 38. Chaos testing: not just calling a fake AS returning 500

Fault injection can be done via **Toxiproxy**, service mesh fault rules, network emulators, or staging AS test controls.

Scenarios:

1. Complete loss of RS → AS connectivity.
2. AS randomly times out 10–30% of requests.
3. AS p99 latency spikes 10x.
4. AS intermittently returns 429/503.
5. DNS changes address or resolver returns wrong entry.
6. TLS certificate rotation breaks chain/hostname.
7. One AS replica returns `active:false` while another returns stale state.
8. Cache tier unavailable while AS is healthy.
9. One tenant sends a high volume of invalid tokens.
10. RS rolling restart during an AS outage.
11. New RS deploy with different retry config from old version.
12. AS credential rotation across multiple RS replicas.

Each experiment needs a defined **fault start/end**, workload, expected security outcomes, SLOs, metrics, and recovery assertions. Chaos tests must not be run arbitrarily in production without approval, blast-radius controls, and rollback.

## 39. Fault injection and drawing the right conclusions from measurements

A test showing “AS outage yet API still returns 200” **is not necessarily wrong** if the token was previously introspected successfully and the cache is **still within the permitted TTL**. Conversely, “AS outage yet API returns 401” is not necessarily a passing test either if the implementation merely mislabels AS errors as invalid user tokens.

You must prove:

```text
Which token?
  newly presented or previously verified?

Was cache entry valid?
  expiry? policy version? issuer/RS/tenant?

Which AS error?
  active:false or network/credential failure?

Was authorization evaluated?
  scope, audience, owner/tenant?

What was returned?
  protected data? status? error category?

How many actual AS calls?
  retries/attempts/queued calls?
```

**A good resilience test explains why the outcome occurred, rather than just accepting any HTTP error status.**

## 40. Multi-region and failover between Authorization Servers

A system may have active-active AS instances or multiple replicas. However:

```text
auth-us.example.com
auth-eu.example.com
```

does not mean every replica can interchangeably verify every token with instantaneous state.

Before failing over, a contract is needed:

- Do both endpoints share the same **logical issuer/trust domain**?
- Do the RS caller credentials have permission on both?
- Within what timeframe are token state and revocation replicated?
- Do replicas return the same audience/scope/tenant projection?
- Are TLS trust and routing pre-configured rather than derived from user tokens?
- Does cache/AS failover prolong stale active entries?
- Does failover send raw tokens to an unapproved origin?

Test the scenario where **a revoked token exists only on replica A while replica B is not yet synchronized**. If failing over to B returns active, that is a **revocation consistency risk**, not merely a networking success.

**Do not “try whichever AS returns active first and accept it”** across unrelated issuers; that constitutes token leakage, token confusion, and can become a confused-deputy vulnerability.

## 41. Secret rotation for the Resource Server introspection client

The AS authenticates the RS using a client secret, private key, mTLS certificate, or another mechanism. Expired/rotated credentials can cause the AS to return 401.

Test:

- New credentials are deployed and authorized to introspect tokens.
- Old credentials are revoked per the defined transition window.
- RS replicas do not keep using old secrets beyond the rollout policy.
- AS 401 is not retried indefinitely with the same secret.
- No raw Basic headers, secrets, or private keys are logged.
- Config/secret refresh mechanisms are tested; restarts/rollouts occur properly when needed.
- Readiness/alerts detect caller auth failure without exposing AS credentials in health responses.
- When AS credentials are wrong, the RS does not accept bearer tokens to “reduce downtime”.

Distinguish the **RS client secret** from the OAuth client's **access token T**: the two credentials have separate lifecycles. If bearer T expires, the client can request a new token; if the RS secret is wrong, users refreshing their tokens **cannot fix** the error.

## 42. TLS and redirect tests directly affect token leakage

An introspection request sends **two secrets** to the AS: the raw user access token in the body and the RS credential in the authentication header.

Check:

- TLS certificate chain and hostname verification.
- Do not enable global `trustAllCertificates` just to make dev tests pass.
- Only isolated loopback tests may use HTTP as a scoped exception.
- Outbound HTTP client does not follow redirects to another origin with token/secret.
- Proxies/service meshes do not log `Authorization` or form bodies.
- Do not put the access token in the URL query string.
- DNS/egress allowlist points to the legitimate AS.
- When an alternate endpoint is down, do not switch to an attacker-controlled origin.
- When the connection pool retries, credentials are not retained in error payloads.

A faulty failover can be more dangerous than a pure outage if it **leaks credentials**. Therefore, resilience tests must include security/privacy assertions.

## 43. Observability: which metrics are worth measuring?

Example application-designed metric taxonomy:

```text
oauth_introspection_requests_total{outcome="active"}
oauth_introspection_requests_total{outcome="inactive"}
oauth_introspection_requests_total{outcome="as_auth_failure"}
oauth_introspection_requests_total{outcome="timeout"}
oauth_introspection_requests_total{outcome="http_5xx"}
oauth_introspection_attempts_total{reason="retry"}
oauth_introspection_breaker_state{state="open"}
oauth_introspection_bulkhead_inflight
oauth_introspection_bulkhead_rejected_total
oauth_introspection_cache_requests_total{result="hit"}
oauth_introspection_cache_requests_total{result="miss"}
oauth_introspection_duration_seconds_bucket
oauth_revocation_visibility_lag_seconds
```

This is an **example metric naming scheme**, not a claim that Spring emits all of them automatically.

Metrics worth alerting on:

- Significant changes in introspection success/latency.
- AS 401 caller credential spike after rotation.
- AS 429/503 spike.
- Prolonged Circuit breaker OPEN state.
- High bulkhead rejections.
- Increasing retry amplification.
- Unusual cache hits or TTL exceeding policy.
- Revocation stale window exceeding SLO.
- Rate of API requests permitted after an AS outage without valid cache **must equal 0**.

Do not attach raw tokens, `sub`, email, or AS client secrets as metric labels; high cardinality and privacy leakage can turn observability into a second incident.

## 44. Logging, tracing, and status mapping without data leakage

Logs should contain concise events:

```json
{
  "event": "oauth_introspection_failure",
  "service": "orders-api",
  "result_category": "dependency_timeout",
  "introspection_attempts": 2,
  "elapsed_ms": 288,
  "breaker_state": "closed",
  "request_correlation_id": "req-7a3c"
}
```

Should not contain:

```text
Authorization: Bearer <raw token>
Authorization: Basic <RS secret>
token=<form token>
principal.getAttributes() full map
introspection HTTP response with PII
```

Traces may record the latency of the AS client span, but **must not** attach raw tokens as span attributes or URL queries. If correlation between a request and introspection is needed, use a random correlation ID or a controlled HMAC fingerprint with appropriate retention and RBAC.

Public HTTP errors should provide just enough information for the client to handle, while error categories `timeout`/`as_auth_failure`/`inactive` should be clear in internal telemetry.

## 45. Authorization checks after the resilience layer returns a principal

Even when a custom cache/retry/breaker returns a valid `OAuth2AuthenticatedPrincipal`, authorization must still run:

```text
Opaque T -> active=true (remote or permitted fresh cache)
  -> issuer/audience validated
  -> scope: orders:read
  -> principal: alice tenant-A
  -> GET /api/orders/A-101
  -> owner/tenant ACL check
  -> business data access
```

Do not use a cached principal to bypass owner/tenant checks. During an AS outage, business entitlements may have changed; if business permissions are checked against a database, appropriate data/consistency must continue to be enforced.

An API receiving an active token for Billing must not grant access to Orders just because of a cache hit. Audience isolation remains a mandatory condition.

**Authentication resilience is not an authorization shortcut.**

## 46. WebFlux and reactive timeouts/cancellation differ from Servlet

Spring Security has two stacks:

| Servlet/MVC | WebFlux/Reactive |
| --- | --- |
| `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `HttpSecurity` | `ServerHttpSecurity` |
| Blocking HTTP client | Reactive `WebClient`/connector |
| `MockMvc` | `WebTestClient` |
| Thread pool saturation | Event loop/non-blocking backpressure, connection pool saturation |

Reactive resilience needs testing for:

- `Mono.timeout(...)` per appropriate deadline.
- Cancellation cleanup and avoiding improper reuse of futures/connections.
- Bounded `retryWhen`/backoff/jitter for transient failures.
- Reactive circuit breaker adapter per version.
- `onErrorResume` not turning timeouts into active principals.
- Not blocking the event loop with a blocking introspector/HTTP client.
- Reactor security context not leaking across subscribers.

Example **anti-pattern**:

```java
onErrorResume(error -> Mono.just(
    authenticatedPrincipalForAnyToken()
))
```

Like Servlet fail-open, this is a security bypass. Use `Mono.error` or a still-valid cache entry per policy, without creating a principal.

## 47. Resilience test matrix for opaque-token introspection

| # | Fault/condition | Mandatory assertion |
| --- | --- | --- |
| 1 | AS `200 active:true` valid metadata | Correct principal, permissions still checked |
| 2 | AS `200 active:false` | Reject, no retry |
| 3 | AS `200 {"active":"true"}` | Reject malformed |
| 4 | AS `200 {}` | No principal created |
| 5 | AS 401 RS credential | Alert caller auth failure, no blind retry |
| 6 | AS 403 RS caller | Do not fail open |
| 7 | AS 429 with Retry-After longer than deadline | Do not hold request beyond budget |
| 8 | AS 429 short retry within budget | Finite attempt count |
| 9 | AS 500 | Do not fail open |
| 10 | AS 503 then 200 | Controlled retry, metadata meets conditions |
| 11 | Continuous AS 503 | Breaker/timeout bounded, deny |
| 12 | Connect refused | Bounded failure |
| 13 | TCP connect blackhole | Connect timeout |
| 14 | DNS NXDOMAIN | Bounded failure, no arbitrary routing to another AS |
| 15 | TLS cert expired | Reject trust, no trust-all |
| 16 | TLS hostname mismatch | Reject trust |
| 17 | TLS handshake stall | Bounded deadline |
| 18 | Slow response headers | Read timeout |
| 19 | Slow response body | Total deadline |
| 20 | Partial JSON/connection reset | No principal |
| 21 | HTTP redirect to other origin | Do not forward token/secret |
| 22 | Retry on `active:false` | **0** extra attempts |
| 23 | Retry on wrong audience | **0** extra attempts |
| 24 | Retry on transient timeout | ≤ max attempts |
| 25 | Retry amplification during outage | Within AS capacity budget |
| 26 | Circuit CLOSED, healthy AS | Normal |
| 27 | Circuit CLOSED, many timeouts | Opens per configured thresholds |
| 28 | Circuit OPEN, new unverified T | Fail closed, no remote call |
| 29 | Circuit OPEN, fresh cached T | Policy-approved cache only |
| 30 | Circuit OPEN, expired cache T | Reject |
| 31 | Circuit HALF_OPEN, AS healthy | Bounded probes, closes |
| 32 | Circuit HALF_OPEN, AS still broken | Re-opens |
| 33 | Many invalid tokens | Breaker does not open solely due to invalid tokens |
| 34 | Bulkhead concurrency > configured | Shed, no unbounded queue |
| 35 | Bulkhead calls finish/error | Permits released |
| 36 | Connection pool exhausted | Bounded acquire wait |
| 37 | 100 concurrent same-token cache miss | No unlimited stampede |
| 38 | 100 concurrent different tokens | No global lock bottleneck |
| 39 | Positive cache before expiry | May hit per policy |
| 40 | Positive cache after expiry | Reject/refetch |
| 41 | Cache hit after revoked but within TTL | Stale window within SLO |
| 42 | Cache after revocation notification | Invalidate |
| 43 | AS down and cache expired | Fail closed |
| 44 | Negative cached token becoming active | Per negative-cache policy |
| 45 | Cache cross issuer | No cross-use |
| 46 | Cache cross Resource Server | No cross-use |
| 47 | Cache cross tenant | No cross-use |
| 48 | Scope changed on AS | Proper policy/cache invalidation |
| 49 | Token `exp` earlier than cache TTL | TTL capped |
| 50 | Network fault during secret rotation | No credential disclosure, fail closed |
| 51 | Two AS replicas disagree on revoke | Visibility lag detected |
| 52 | Multi-region fallback | Only approved same trust domain |
| 53 | Multiple RS pods during AS outage | Bounded total AS attempts |
| 54 | Pod rolling restart during fault | No accept-all fallback |
| 55 | Wrong audience despite AS active | Reject |
| 56 | Missing required `sub`/tenant | Reject for user-only route |
| 57 | Token valid but scope missing | 403 when authorization requires scope |
| 58 | Scope valid but wrong owner | 403/404, no data leak |
| 59 | MockMvc only `opaqueToken()` | Do not label remote resilience as tested |
| 60 | MockMvc Bearer + AS stub | Filter/provider/introspector path used |
| 61 | Logs contain Authorization/raw token | Test fail/redaction |
| 62 | Metrics label contains token/sub | Test fail |
| 63 | Tracing spans store form body | Test fail |
| 64 | Soak test under intermittent 503 | No thread/socket/heap leaks |
| 65 | Reactive cancellation | No principal fallback/cancellation leak |
| 66 | AS recovers after sustained outage | Breaker recovers, legitimate requests work |
| 67 | AS 401 vs token inactive | Correct telemetry/error categories |
| 68 | Retry mesh + app both enabled | Combined attempts within global budget |

**Not every project needs to run all 68 tests on every commit.** A minimal CI suite should cover core security and resilience cases, while chaos/load/multi-region can run on a schedule or before release; all must have owners and PASS/FAIL criteria.

## 48. Production checklist: verify before release

### Failure classification and security

- [ ] AS `active:false` is rejected without retry.
- [ ] AS caller 401/403, 429/5xx, and timeouts are classified accurately.
- [ ] No code path creates a principal when the token is unverified.
- [ ] Wrong issuer/audience/tenant/scope is rejected per contract.
- [ ] RS 401/403 distinguishes authentication from authorization; AS errors are not mislabeled.
- [ ] RS credentials and raw tokens do not appear in logs/traces/query URLs.
- [ ] Sender-constrained tokens verify proof/cert if supported by the application.

### Latency and capacity

- [ ] Connect, read, TLS/pool-acquire, and total deadlines are bounded.
- [ ] Retries apply only to transient errors and include the initial attempt.
- [ ] Backoff/jitter and retry budget are verified by AS attempt count.
- [ ] Circuit breaker counts AS failures, not falsely opened by invalid tokens.
- [ ] Breaker HALF_OPEN recovers when the AS is healthy.
- [ ] Bulkhead/connection pool/queue have capacity limits.
- [ ] AS 429 does not cause a synchronized retry storm.
- [ ] Load tests measure p95/p99, saturation, retry amplification, and recovery.
- [ ] No resource leaks after timeout/cancellation.

### Cache, revocation, and integrity

- [ ] Fresh cache is used only within TTL/expiry/revoke SLO.
- [ ] Expired cache and AS outage always fail closed.
- [ ] Cache is partitioned by issuer/RS/tenant/policy version.
- [ ] Do not cache raw tokens or full attributes without policy.
- [ ] Negative cache does not block valid tokens outside contract.
- [ ] Revocation propagation and split-brain AS replicas are tested.
- [ ] Single-flight does not hold stale principals/global locks.
- [ ] Every endpoint still enforces scope and owner/tenant checks after authentication.

### Testing and operations

- [ ] Unit tests for classifier/retry/cache/breaker.
- [ ] HTTP stub tests for `active:false`/503/429/timeout/malformed.
- [ ] MockMvc raw Bearer header tests filter/provider.
- [ ] Do not confuse `opaqueToken()` with testing HTTP introspection.
- [ ] Staging chaos/AS outage load tests have blast-radius guards.
- [ ] Credential rotation/recovery runbooks are rehearsed.
- [ ] Metrics/alerts separate invalid tokens, dependency outages, and policy denials.
- [ ] Product, security, and SRE agree on degrade/cache policies for sensitive APIs.

## 49. Self-check questions

**1. Does resilience mean returning 200 when the AS is unavailable?**  
No. For authentication, data must be protected and fail closed if there is no trusted result.

**2. Should an AS HTTP 200 response with `active:false` be retried?**  
No. This is a valid introspection outcome for an unusable token.

**3. Does an AS 401 response due to wrong RS credentials mean the user token is revoked?**  
No. That is an RS–AS caller authentication failure.

**4. Which errors can be retried?**  
Only classified transient errors, such as certain timeouts/503s, within budget; do not retry inactive/wrong-audience tokens.

**5. What does Resilience4j's `maxAttempts=2` mean?**  
At most two attempts **including the initial call**.

**6. Why is connect timeout alone not enough?**  
DNS, TLS, pool queuing, read delays, retries, and backoff also consume time; a total deadline is required.

**7. What must an OPEN circuit breaker do for a new unverified token?**  
Do not call the AS when OPEN and do not create a principal; return an error or only use an unexpired cache entry per policy.

**8. Why shouldn't invalid tokens be counted as AS failures?**  
The AS is still functioning properly; counting them as infrastructure errors allows an attacker to open the breaker using junk tokens.

**9. How does a bulkhead differ from a circuit breaker?**  
A bulkhead limits concurrent calls; a breaker blocks calls based on dependency quality/history.

**10. On an AS timeout, can a stale cache still within TTL allow using the token?**  
Only if the cache entry was verified beforehand and policy, expiry, issuer, RS, tenant, and revoke SLA all allow it.

**11. When the cache TTL expires while the AS is down, can we “temporarily” use it a little longer?**  
No unless there is a specifically approved policy; by default it must fail closed.

**12. When an opaque token is revoked, does the RS notice immediately?**  
Not necessarily if the RS has a positive cache; revocation visibility lag must be measured.

**13. What error can a negative cache cause?**  
Blocking a token for too long after it becomes active (for example after `nbf` or once AS replication catches up).

**14. Does single-flight guarantee no stampede in multi-region setups?**  
No. Single-flight inside one JVM does not merge requests across instances/regions.

**15. Why test the HTTP POST body and Basic credentials?**  
To prove the introspector calls the AS contract properly and does not send secrets/tokens via URLs or another host.

**16. Does `opaqueToken()` in MockMvc test remote AS timeouts?**  
No. It injects an Authentication and bypasses introspection.

**17. Is it safe if AS replica B returns active while replica A has already revoked the token?**  
Not necessarily; that is a consistency risk that must be bounded by the revocation SLO and replication design.

**18. Why measure retry amplification?**  
To know how many AS calls one logical request generates and prevent a retry storm when the AS is weak.

**19. Should metrics attach raw tokens or `sub` as labels?**  
No. That risks exposing credentials/PII and causes high cardinality.

**20. What is the strongest proof of resilience in opaque introspection?**  
**Across all dependency failures, the system keeps latency/capacity bounded, recovers in a controlled manner, and never grants a successful Authentication for a token without valid evidence matching the right trust context.**

## 50. References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, AS caller authentication, errors, and caching tradeoffs.
- [Spring Security — Servlet Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection, authorities, custom introspector, HTTP client.
- [Spring Security — OpaqueTokenIntrospector Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): interface and success/error contract.
- [Spring Security — SpringOpaqueTokenIntrospector Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html): HTTP implementation in matching releases.
- [Spring Security — RestClientOpaqueTokenIntrospector Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/RestClientOpaqueTokenIntrospector.html): implementation using `RestClient`, available since Spring Security 7.1.
- [Spring Security — Testing OAuth 2.0 with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()` simulates a principal without calling the AS.
- [Spring Security — Reactive Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): `ReactiveOpaqueTokenIntrospector` and WebFlux.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): env/secret/config data and property precedence.
- [Resilience4j — CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker): CLOSED/OPEN/HALF_OPEN, failure-rate, ignored exceptions.
- [Resilience4j — Retry](https://resilience4j.readme.io/docs/retry): maxAttempts, backoff, retry predicates, and exception policies.
- [Resilience4j — Bulkhead](https://resilience4j.readme.io/docs/bulkhead): capacity isolation.
- [Resilience4j — TimeLimiter](https://resilience4j.readme.io/docs/timeout): time limiting and asynchronous boundaries.
- [WireMock — Faults and Delays](https://wiremock.org/docs/simulating-faults/): HTTP delays, resets, malformed responses in integration tests.
- [Toxiproxy — Network Fault Injection](https://github.com/Shopify/toxiproxy): testing network faults in integration/staging.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): HTTP Bearer transport, 401/403 challenges.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): lifecycle and revocation.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): audience, replay, and token protection.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449.html): sender binding when a token is not merely a bearer token.
- [RFC 8705 — OAuth mTLS](https://www.rfc-editor.org/rfc/rfc8705.html): mTLS certificate-bound access tokens.
- [OWASP API Security 2023](https://owasp.org/API-Security/editions/2023/en/0x00-header/): authentication/authorization and resource exhaustion risks.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): credential redaction and privacy.

> **Remember:** **Testing resilience of opaque token introspection must simultaneously prove security and fault tolerance.** The AS returning `active:false` is a **rejected token**, not an outage; AS 401 caller credential errors, timeouts, and 429/5xx are **dependency failures** that must be classified accurately. Bound connect/read/total deadlines, retry only transient errors, do not let junk tokens open the breaker, prevent bulkhead/queue overload, and only use unexpired cache entries matching the right issuer/RS/tenant according to the revocation SLO. Use unit/fake-clock tests, HTTP AS stubs, MockMvc Bearer headers, fault proxies, and chaos/load/soak tests; verify actual attempts, protected data, side effects, metrics, and recovery. **When a token cannot be proven valid in the right trust context, the Resource Server must never create an authorized principal — even when the Authorization Server is experiencing an outage.**
