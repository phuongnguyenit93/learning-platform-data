# Rate-Limiting Introspection

In OAuth 2.0, an **opaque access token** is typically a secret string containing no claims that a Resource Server (RS) can self-verify. To know whether the token is still valid, unexpired, and unrevoked, and carries the right scopes and audience, the RS usually calls the **Authorization Server (AS)** via **token introspection** per RFC 7662. Each client call to the API can therefore trigger **a second network call from the RS to the AS**. Left uncontrolled, a traffic spike, a bot sending random tokens, a retry storm, or a slow AS turns introspection into a **bottleneck and DoS target**.

**Rate-limiting introspection** means bounding the rate, burst, and number of concurrent introspection calls—on **both the RS and AS sides**—according to trusted identities and operational budgets. This is not merely returning HTTP `429`: the system also needs admission control, timeouts, bounded queues, backpressure, retry budgets, circuit breakers, fair quota allocation, controlled caching, and **fail-closed** behavior.

The lesson **"Rate-Limiting Introspection"** belongs to the **Remote call resilience** chapter of module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. The module explores opaque access tokens, compares them with JWTs, verifies validity via introspection, and covers safe design for scope, audience, expiration, revocation, caching, and resilience. This lesson dives into protecting the **introspection call path**, preserving token-authentication correctness while bounding load.

> **Non-negotiable principle:** When quotas are exhausted or the AS does not reply, the RS **has no fresh evidence that the token is active**. Never convert overload errors into `active:true`, never issue fake principals, never use expired positive caches, and never allow requests into sensitive APIs on your own. **HTTP 429 from the AS differs from `200 {"active":false}`**.

**Implementation scope:** Technology examples primarily use **Spring Boot 3.x / Spring Security 6.5+**, Java 17, Servlet Resource Server; Spring Security 7.x/WebFlux require consulting your project version's APIs and non-blocking characteristics. Quota, latency, and TTL figures in this lesson are **hypothetical numbers for learning calculations**, not mandatory parameters of OAuth 2.0 or Spring Security. The `example.test` domain and all sample credentials must never be used in production.

## 1. Introspection in OAuth 2.0 Architecture

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant G as API Gateway
    participant R as Orders Resource Server
    participant I as OpaqueTokenIntrospector
    participant A as Authorization Server
    participant T as Token / Grant Store
    C->>G: GET /api/orders/123 + Bearer AT1
    G->>G: Ingress rate limit / abuse controls
    G->>R: Forward authorized HTTP request
    R->>I: introspect(AT1)
    I->>I: Cache lookup, local budget, bulkhead
    I->>A: POST /introspect + RS client credential
    A->>A: Authenticate RS + caller quota
    A->>T: Check token, exp, revoked, grant, client
    T-->>A: Token metadata / state
    A-->>I: HTTP 200 active=true + metadata
    I-->>R: Verified principal
    R->>R: Check audience, scope, tenant, object
    R-->>C: Response nếu được phép
```

Introspection is a **verification protocol**, not a public API for attackers to freely query token status. The AS must authenticate/authorize the **RS caller** and limit what that caller may learn about a token; the RS sends bearer tokens only to a statically configured AS endpoint over verified TLS connections.

### 1.1. With 1,000 HTTP requests/s, how many calls does the AS receive?

Not necessarily 1,000/s. Load depends on:

```text
R = lượng request có Bearer token tới RS, requests/second
H = tỉ lệ cache hit của kết quả introspection hợp lệ (0..1)
M = số lượt introspection origin cho một request cache miss
A = số attempts trung bình trên mỗi origin call do retry

Lượng AS calls/s ≈ R × (1 - H) × M × A
```

`M` approaches 1 when **single-flight/coalescing** merges concurrent requests for the same token; it grows larger if multiple requests for the same token call the AS before results are cached. `A` exceeds 1 when retries occur. This is an **estimation model**, not a substitute for real metrics.

Example with 10,000 Bearer requests/s, 95% cache hit, no duplicate calls, zero retries:

```text
10,000 × (1 - 0.95) × 1 × 1 = 500 introspections/s
```

If 5% of requests miss the cache yet average 2 attempts due to timeouts:

```text
10,000 × 0.05 × 1 × 2 = 1,000 AS HTTP attempts/s
```

**Retries can double AS load right when the AS is weakest.** Therefore bound total attempts, not just initial logical requests.

## 2. How Rate Limits Differ from Concurrency Limits, Timeouts, and Circuit Breakers

| Mechanism | What does it limit? | Example | What it does not solve on its own |
|---|---|---|---|
| **Rate limiter** | Requests per unit of time | 300 introspections/s per RS instance | Hung HTTP calls when the AS is very slow |
| **Burst limiter** | Short sudden spikes | Token bucket capacity 120 | Sustained load exceeding AS capacity |
| **Concurrency limiter / bulkhead** | Introspections executing concurrently | 40 outbound calls in flight | Traffic accumulating after calls finish |
| **Bounded queue** | Calls waiting for a slot | Max 60 queued tasks | Token validity / authorization |
| **Timeout/deadline** | Wait time per HTTP hop and total request | Read timeout 150 ms per SLO | Retry storms if retries are unbounded |
| **Retry budget** | Extra repeat attempts | 0 or at most 1 retry when permitted | Prolonged overload if many sources keep retrying |
| **Circuit breaker** | Pauses calls to a failing dependency | Opens past measured failure threshold | Does not itself permit valid tokens |
| **Introspection cache** | Eliminates origin calls while metadata stays trustworthy | 3 s positive TTL | Instantaneous consistent revocation |
| **Single-flight** | Coalesces concurrent requests sharing a lookup key | 20 requests for AT1 → 1 AS call | Bot sending 20 distinct bogus tokens |
| **Ingress API rate limit** | Requests entering RS before auth | By IP/connection/workload | Dividing AS quota across multiple RSes |

**A single limiter is insufficient.** A token bucket caps calls/s, yet if the AS hangs 30 seconds, waiting calls can surge. Conversely, a semaphore caps concurrency, yet if the AS replies in 1 ms it can still let tens of thousands of calls/s through.

### 2.1. Overall deadline

```text
Client request total deadline:
  gateway filtering
  + acquiring limiter/bulkhead slot
  + outbound AS connection/TLS
  + HTTP read and response validation
  + API authorization and business processing
  <= server request budget
```

When insufficient time remains to retry and still return a valid result, **do not retry**; return an appropriate dependency error and protect remaining capacity.

## 3. Threat Model: Introspection Is a DoS Surface

### 3.1. Sources of overload

1. **Token spraying:** attacker sends thousands of `Bearer random` strings; each misses cache, forcing the RS to call the AS.
2. **Legitimate traffic spike:** sales/marketing events bring waves of valid clients hitting the API at once.
3. **Cache stampede:** 100 requests for the same token arrive right when its TTL expires and all call the AS.
4. **AS outage/slowdown:** calls hang, thread/socket pools fill, and clients retry together.
5. **Buggy client refresh:** clients automatically retry private APIs immediately upon 401/429.
6. **Multi-region convergence:** many RS replicas boot simultaneously with cold caches.
7. **Credential rotation incident:** AS rejects RS client credentials (401), yet the app retries every request.
8. **Cross-tenant starvation:** one tenant/RS client consumes the shared quota, starving others.
9. **Malicious introspection caller:** a compromised RS credential spams the endpoint directly.
10. **Oversized bearer credential:** clients send huge tokens to consume CPU/memory/HTTP bandwidth.

### 3.2. Assets to protect

| Asset | Risk if rate limits are wrong |
|---|---|
| **Authorization Server** | CPU/DB/Redis exhaustion, queue saturation |
| **Resource Server** | Thread/connection pool exhaustion, latency spikes, OOM |
| **Token store** | Read amplification, hot keys, replica lag |
| **Legitimate users** | Rejected because bots consumed their quota |
| **Security state** | Fail-open or using stale `active:true` letting revoked tokens pass |
| **Privacy** | Raw tokens appearing in rate-limit keys, logs, dashboards |
| **Incident response** | 429, 401, and 5xx lumped into a single `"invalid_token"` error |

**Protection both before introspection and at the introspection endpoint is required.** An AS limiter cannot fully protect an RS's thread pool against 100,000 incoming requests; an RS limiter cannot protect the AS against other RSes or a leaked credential.

## 4. Two Limit Tiers: RS Egress and AS Ingress

```mermaid
flowchart LR
    C[Clients & Bots] --> G[Gateway inbound limiter]
    G --> R[RS Bearer filter]
    R --> K{Validated introspection cache?}
    K -->|Hit, within TTL| V[Authorization policy]
    K -->|Miss| L{RS egress budget + bulkhead}
    L -->|No| F[Fail closed - dependency busy]
    L -->|Yes| A[AS introspection endpoint]
    A --> Q{Authenticated caller quota}
    Q -->|429| F
    Q -->|Allowed| T[Token / grant store]
    T --> S{active and policy data}
    S -->|true| V
    S -->|false| X[Invalid token, no principal]
```

### 4.1. RS ingress limiter

Limit requests hitting the gateway/RS **before** triggering Bearer authentication calls whenever possible. Use only attributes trustworthy at this stage:

- Source network/IP can help curb bots, though many users behind NAT can be affected.
- Workload identity verified via mTLS/service mesh, if present.
- Route/path template and HTTP method.
- Connection/account/session identifier if already **authenticated earlier** by another mechanism.

**Never extract `sub`, `client_id`, or `tenant_id` directly from an unintrospected opaque token**, because the token carries no verified claims yet. Never trust client-supplied `X-User-Id` or `X-Tenant` headers as quota keys.

### 4.2. RS egress limiter

Bound **actual outbound introspection calls** to the AS, not merely inbound API requests. Cache hits consume no egress quota. When retries occur, **each retry must consume quota**, preventing retries from bypassing the limiter.

### 4.3. AS ingress limiter

At the AS, before querying the token store:

1. Verify TLS and RS caller authentication (Basic, mTLS, or matching profile).
2. Identify the trusted caller `introspection_client_id` / service identity.
3. Enforce caller quota + global protection + concurrency limits.
4. Perform token lookup only if admitted.
5. Return `429` when the caller exceeds policy, optionally with `Retry-After`.
6. Keep error responses brief and avoid disclosing token metadata.

**Quotas for an RS caller do not replace token authorization.** Even a caller well within quota must not arbitrarily introspect tokens of other tenants/audiences if AS policy forbids it.

## 5. Choosing Quota Keys: What Information Is Available Before Authentication?

| Location | Appropriate key | Untrustworthy key |
|---|---|---|
| Gateway pre-auth | Source IP/ASN, route, connection, verified mesh identity | `sub`/scope from raw token or self-asserted headers |
| RS pre-introspection | API instance, trusted upstream identity, configured issuer/AS, route | `client_id` or `aud` parsed from raw opaque AT |
| RS post-validated cache hit | Verified subject/client/tenant within cache bounds | Stale claims past TTL |
| AS post-caller-auth | Introspection client ID/cert identity, global budget, token-store partition | Single raw IP of a shared NAT as an absolute quota |
| AS post-token-verification | Verified token family/grant/tenant for stats if needed | Random token string giving each request its own bucket |

### 5.1. Avoid unbounded per-token rate-limit keys

If an attacker sends 1 million fake tokens and the system creates **one Redis key per raw token**, the attacker triggers memory exhaustion even when tokens are invalid.

Principles:

- **Enforce global/caller limits first** before allocating per-token state.
- Use per-token limiters/caches only with an **HMAC fingerprint** when justified, with key TTL, cardinality caps, and key management.
- Never put raw bearer tokens in Redis keys, metric labels, traces, or HTTP access logs.
- Never treat a token fingerprint as a trusted identity prior to verification.

### 5.2. Per-tenant/consumer fairness

If one AS serves Orders, Payments, and Inventory, a shared global quota of 1,000/s could be monopolized by Orders. You can allocate:

```text
AS safe global budget:     1,000 introspections/s
Orders reserved:             300/s
Payments reserved:           300/s
Inventory reserved:          200/s
Shared spare capacity:       200/s
```

**These are example numbers**. In production, policies can use weighted fair queueing, hierarchical token buckets, and borrowing unused spare capacity, while ensuring a faulty tenant/client cannot starve critical services.

## 6. HTTP Status: `200 active:false` Differs from `429 Too Many Requests`

### 6.1. Invalid token where introspection still succeeded

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active":false}
```

This is a valid RFC 7662 response for a token not confirmed active; the RS must not create an authenticated principal.

### 6.2. AS rejects the introspection call due to quota

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Retry-After: 2
Cache-Control: no-store

{"error":"rate_limited"}
```

**429 does not mean the token is invalid**. The AS did not complete token verification on this attempt; the RS must neither return `OAuth2AuthenticatedPrincipal` nor assume the token was revoked.

### 6.3. RS overloaded and unable to verify token

Example of an **application-designed API contract**, not a generic Spring Security default:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Retry-After: 1
Cache-Control: no-store

{"code":"AUTH_DEPENDENCY_BUSY","request_id":"req-123"}
```

HTTP `503` fits when the **backend introspection dependency is overloaded**; HTTP `429` at a **client-facing gateway** fits when the client itself exceeded its API request quota. Never forward a shared RS caller's AS quota state verbatim to every end client, as it misleads callers and leaks infrastructure details.

### 6.4. Error classification table

| AS result | Meaning | What RS must do |
|---|---|---|
| `200 {"active":true,...}` | Token active per AS | Verify `aud`, `scope`, `exp`, domain permissions |
| `200 {"active":false}` | Token not verified active | Reject authentication, typically 401 |
| `401` from AS | **RS caller** credential wrong/unauthorized | Fail closed; alert ops, never blame user's AT |
| `403` from AS | Caller lacks introspect permission | Fail closed; check policy |
| `429` from AS | Caller/token-store exceeded quota | No principal created; bounded retry or service error |
| `500/503` from AS | AS fault/infra overloaded | Fail closed, appropriate circuit breaker |
| TCP/TLS/timeout | No trustworthy verification | Fail closed |
| Malformed JSON schema | Untrustworthy response | Fail closed, never invent metadata |

**Never catch every exception and throw `BadOpaqueTokenException("invalid_token")`.** Doing so misreports 429/timeouts as expired user tokens, causing re-login storms and hiding AS faults.

## 7. Understanding `Retry-After` Correctly

HTTP `429` is defined in **RFC 6585**. The server **may** send `Retry-After` indicating how long the caller should wait. Per **RFC 9110**, its value is:

```http
Retry-After: 3
```

or an **HTTP-date**, for example:

```http
Retry-After: Fri, 01 Jan 2027 00:00:00 GMT
```

Do not parse `Retry-After` with `Integer.parseInt` alone and fail on HTTP-dates. In practice:

1. Parse **`delay-seconds` as a non-negative integer**, or parse a standard HTTP-date.
2. Cap max wait time per policy and remaining deadline.
3. Never use huge values to block request threads for minutes.
4. When the header is absent, use a bounded/measurable backoff or fail immediately if no budget remains.
5. For HTTP-dates, account for clock skew and never wait on timestamps in the past.
6. Prevent all RS replicas from retrying on the **exact same second**: add jitter and attempt quotas.

**`Retry-After` is only a coordination signal**, not proof that the token will be active afterward. Retried requests must re-verify, never reusing an unverified authenticated principal.

## 8. Token Bucket: Bounding Rates While Allowing Reasonable Bursts

A **Token bucket** has capacity `B` (burst) and refill rate `r` tokens/s. Each introspection attempt must consume 1 quota token:

```text
available = min(B, old_tokens + elapsed_seconds × r)

if available >= 1:
    available -= 1
    ALLOW outbound introspection
else:
    REJECT / WAIT ONLY IF remaining deadline permits
```

Example with bucket capacity = 100, refill = 40 tokens/s:

- After idle time, the RS can fire up to **100 rapid consecutive calls** unless blocked by concurrency/global limiters.
- Once the bucket drains, it refills at an average of **40 permits/s**.
- A 100-call burst does not mean the AS can handle 100 concurrent calls; a bulkhead is still needed.

### 8.1. Other algorithms

| Algorithm | Pros | Cons |
|---|---|---|
| **Fixed window counter** | Easy to implement in Redis | Can double-burst across window boundaries |
| **Sliding log** | Exact per-request timestamps | High memory/CPU storing every event |
| **Sliding window counter** | Balances cost and smoothness | Approximate; requires synchronized counters |
| **Token bucket** | Fits traffic with short bursts | Needs refill state and monotonic time |
| **Leaky bucket / paced queue** | Smooths outbound traffic | Adds latency; needs bounded queues and deadlines |
| **Concurrency semaphore** | Protects against hung calls | Does not directly cap calls/s |

No single algorithm removes the need for **circuit breakers, TTL caches, fair quotas, and multi-layer protection**.

## 9. Estimating AS Capacity Before Setting Quotas

### 9.1. Basic formula

Let:

```text
R_total  = tổng Bearer requests/s vào tất cả RS
H        = validated positive/negative cache hit ratio thực tế
C        = số token-miss coalesced calls trung bình mỗi request miss
A        = expected attempts per AS logical call (>= 1)
Q_AS     = introspection HTTP attempts/s

Q_AS ≈ R_total × (1 - H) × C × A
```

`C` is near 1 when there is no duplicate amplification; **never assume `C<1` for all traffic**, since bots can send unique tokens causing every request to miss. Measure **valid requests**, **distinct invalid tokens**, **cold-cache traffic**, and **retries** separately.

### 9.2. Little's Law for concurrency

In steady state:

```text
L ≈ λ × W

L = số introspection calls đang thực thi trung bình
λ = AS calls/second
W = thời gian một call, tính bằng giây
```

Example: 800/s × 0.050 s = **40 concurrent calls on average**. If the AS slows to 0.500 s, the same load demands **400 concurrent calls**. This is why semaphores/bulkheads and timeouts exist.

Do not rely on averages alone when setting limits; base them on **p95/p99 latency, connection pool capacity, and headroom**, measuring bursts and cross-AZ/region differences.

### 9.3. Avoid summing per-instance quotas past the global AS budget

If the AS can handle only 1,200/s and there are 12 RS instances, configuring 300/s per instance can produce:

```text
12 × 300 = 3,600 calls/s  (vượt AS budget 3 lần)
```

Allocate per-instance quotas according to autoscaling or use a controlled **distributed quota**:

```text
global AS budget = 1,200/s
12 instances × 80/s = 960/s
headroom 240/s cho burst/service khác
```

This is a sample calculation. Autoscaling changes instance counts, so a static per-pod quota can push total load past AS capacity. Monitor `global AS outbound attempts` and maintain an AS-side limiter as the final guardrail.

## 10. Spring Security: Bounding Outbound Calls Right at `OpaqueTokenIntrospector`

Spring Security uses the interface:

```java
public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

This is a simplified signature for explanation. A standard implementation like `SpringOpaqueTokenIntrospector` sends the token to the AS and returns `OAuth2AuthenticatedPrincipal` **when verified valid**. The safest customization to add rate limiting is a **decorator**: check admission before delegating.

**Never construct `DefaultOAuth2AuthenticatedPrincipal` when the limiter rejects.** Returning a principal tells the provider the token was verified and may become an `Authentication`; that would be a severe fail-open bug.

### 10.1. Java 17 example: token bucket + semaphore, no queue

This is a **complete sample class for local admission logic**. It limits calls/s and maximum concurrency, operating fail-closed. It **does not** itself configure HTTP timeouts, retries, caching, or 503 error mapping; those belong in integration layers.

```java
package com.example.orders.security;

import java.util.Objects;
import java.util.concurrent.Semaphore;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class RateLimitedOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final Semaphore inFlight;
    private final TokenBucket bucket;

    public RateLimitedOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate,
            int maxConcurrentCalls,
            double callsPerSecond,
            int burstCapacity) {
        this.delegate = Objects.requireNonNull(delegate);
        if (maxConcurrentCalls <= 0) {
            throw new IllegalArgumentException("maxConcurrentCalls must be > 0");
        }
        this.inFlight = new Semaphore(maxConcurrentCalls);
        this.bucket = new TokenBucket(callsPerSecond, burstCapacity);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Không block request thread khi không có concurrency slot.
        if (!inFlight.tryAcquire()) {
            throw new OAuth2IntrospectionException(
                "INTROSPECTION_CONCURRENCY_LIMIT");
        }
        try {
            // Quota tính cho lần gọi ra AS, bao gồm attempts sau retry.
            if (!bucket.tryAcquire()) {
                throw new OAuth2IntrospectionException(
                    "INTROSPECTION_RATE_LIMIT");
            }

            // Chỉ delegate tin cậy mới được trả verified principal.
            return delegate.introspect(token);
        } finally {
            inFlight.release();
        }
    }

    private static final class TokenBucket {
        private final double ratePerSecond;
        private final double capacity;
        private double tokens;
        private long lastRefillNanos;

        private TokenBucket(double ratePerSecond, int burstCapacity) {
            if (!Double.isFinite(ratePerSecond) || ratePerSecond <= 0) {
                throw new IllegalArgumentException("Invalid refill rate");
            }
            if (burstCapacity <= 0) {
                throw new IllegalArgumentException("Invalid burst capacity");
            }
            this.ratePerSecond = ratePerSecond;
            this.capacity = burstCapacity;
            this.tokens = burstCapacity;
            this.lastRefillNanos = System.nanoTime();
        }

        private synchronized boolean tryAcquire() {
            long now = System.nanoTime();
            double seconds = Math.max(
                0.0, (now - lastRefillNanos) / 1_000_000_000.0);
            tokens = Math.min(
                capacity, tokens + seconds * ratePerSecond);
            lastRefillNanos = now;

            if (tokens < 1.0) {
                return false;
            }
            tokens -= 1.0;
            return true;
        }
    }
}
```

### 10.2. Reading the example's semantics accurately

- `Semaphore.tryAcquire()` does not queue or wait, preventing thread buildup when the AS is slow.
- `TokenBucket` uses **`System.nanoTime()` to measure elapsed time**, avoiding wall clock jumps from NTP.
- Both checking and decrementing tokens sit inside `synchronized` for atomicity **within a single JVM**.
- The limiter rejects with `OAuth2IntrospectionException`, **returns no principal**, and does not call the AS.
- `finally` releases the semaphore even if the AS times out or throws an exception.
- `burstCapacity` is the count of attempts that can fire rapidly, not a promise of concurrent calls.
- The token bucket **starts full**; many pods booting together can produce an aggregate cold-start burst.
- This is a **local limiter**: with 20 pods, each has its own bucket, so total outbound can reach 20x.

### 10.3. What to add before running in production?

1. Cap **token size** early at the Bearer parser/gateway so abnormally huge strings never reach the AS.
2. Use a **bounded outbound HTTP connection pool** and proper timeouts.
3. For multi-pod deployments, implement cluster-wide quotas or ensure per-pod quotas **account for autoscaling**.
4. Configure **separate metrics** for `RATE_LIMIT` vs. `CONCURRENCY_LIMIT`.
5. If adding retries, ensure every attempt still passes through the admission limiter.
6. Classify exceptions at the **security filter layer** so overload is not confused with invalid bearer; test actual HTTP statuses.
7. Allow rate/burst updates via controlled config with rollout/canary.
8. Avoid instantiating a new limiter **per request/token**: share the component across the RS process lifecycle.

**Do not claim the code above automatically returns HTTP 503.** `OAuth2IntrospectionException` may be handled differently by your active authentication provider/filter version; the API contract must be implemented and tested at the right layer.

## 11. Registering the Decorator in Spring Boot Resource Server

Example for **Spring Security 6.5+**:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: ${RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${RS_INTROSPECTION_CLIENT_SECRET}

app:
  introspection:
    local-rate-per-second: 80
    local-burst: 120
    max-in-flight: 32
```

Bean example:

```java
package com.example.orders.security;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class IntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret,
            @Value("${app.introspection.local-rate-per-second}")
            double callsPerSecond,
            @Value("${app.introspection.local-burst}")
            int burst,
            @Value("${app.introspection.max-in-flight}")
            int maxConcurrent) {

        OpaqueTokenIntrospector delegate =
            SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                .clientId(clientId)
                .clientSecret(clientSecret)
                .build();

        return new RateLimitedOpaqueTokenIntrospector(
            delegate, maxConcurrent, callsPerSecond, burst);
    }
}
```

When declaring an `OpaqueTokenIntrospector` bean, Spring Boot typically **backs off its default auto-configured bean** and uses the custom bean. Therefore `delegate` **must actually verify against the AS**, rather than fabricating principals from token strings. In a custom filter chain:

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/**").authenticated()
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()))
        .build();
}
```

This is a **minimal authentication config**; production requires audience/scope/object authorization. If you already have a custom `OpaqueTokenIntrospector` checking `aud` and `exp`, **chain decorators** in an explicit order instead of exporting multiple beans of the same type causing ambiguity:

```text
Bearer request
  -> validated cache (nếu policy cho phép)
  -> single-flight (nếu có)
  -> RS egress admission limiter + bulkhead
  -> trusted HTTP introspector
  -> verified audience/scope/expiration/tenant policy
  -> Authentication
```

**An ordering trap:** If the cache holds principals **whose audience was never checked** and is shared across Orders/Payments, the RS can accept tokens for the wrong resource. Verify resource policy before granting access and key caches by issuer/resource/policy version.

### 11.1. Spring Security version

`SpringOpaqueTokenIntrospector.withIntrospectionUri(...).clientId(...).clientSecret(...).build()` is the builder documented in Spring Security 6.5. On Spring Security 6.0–6.4, do not copy 6.5 APIs and mistake compile errors for YAML bugs; use your version's API. Boot 4/Security 7 may rename packages/starters; check your dependency BOM.

### 11.2. WebFlux requires a non-blocking solution

`OpaqueTokenIntrospector` is a synchronous API for Servlet. With **WebFlux**, use `ReactiveOpaqueTokenIntrospector` and non-blocking limiters/concurrency with compatible Reactor operators/transport clients. Never block the event loop with `Semaphore.tryAcquire` + `RestTemplate` or call `Thread.sleep` inside a reactive pipeline.

## 12. Distributed Redis Quotas Across Multiple RS Instances

If an RS scales to dozens of replicas, an in-JVM limiter **cannot enforce a cluster-wide quota**. Redis can store shared counters/token buckets, provided operations are **atomic** and there is a Redis outage strategy.

### 12.1. Fixed-window demo with Lua

This example is **a window-based rate-limiting primitive**, not a final solution for every traffic pattern. `KEYS[1]` is constructed by the caller using **issuer + authenticated RS identity + epoch window** after selecting a safe key namespace.

```lua
-- KEYS[1] = rate-limit key, ví dụ rl:introspection:orders-rs:20270101000001
-- ARGV[1] = max requests per window
-- ARGV[2] = key TTL in seconds
local limit = tonumber(ARGV[1])
local ttl = tonumber(ARGV[2])
if not limit or limit < 1 or not ttl or ttl < 1 then
    return redis.error_reply("invalid limiter configuration")
end
local count = redis.call("INCR", KEYS[1])
if count == 1 then
    redis.call("EXPIRE", KEYS[1], ttl)
end
if count <= limit then
    return {1, count}
else
    return {0, count}
end
```

**Pros:** `INCR` and `EXPIRE` execute in one atomic Lua script per key. **Limitations:** fixed windows allow double bursts at boundaries; keys must carry TTLs; epoch-window sources can suffer clock skew; the script does not bound hung HTTP calls; Redis cluster/sharding and caller key design must be reviewed.

**Never use raw ATs as `KEYS[1]`.** At the AS, limit by verified **introspection caller identity** and global budget; at the RS before introspection, use configured issuer/RS instance/service ID or trusted upstream identity.

### 12.2. Safe quota distribution

| Design | Pros | Risks |
|---|---|---|
| Local per-JVM token buckets | Fast, zero extra dependencies | Aggregate quota grows on autoscale, cold-start bursts |
| Redis global counter/token bucket | Cluster-wide cap | Extra RTT, Redis outages/hot keys, false sharing |
| AS-side per-client throttling | Final control sits at the AS | RS already spent threads/network before getting 429 |
| Hierarchical quotas (local + global) | Fast local RS defense plus final AS ceiling | Complexity syncing/tuning quotas |
| Service mesh/gateway quotas | Shared policy across APIs | Must never bypass OAuth caller/client auth and token policy |

**Never let a Redis limiter outage open limits to infinity.** A policy may choose:

- Fail-closed for very sensitive paths: without a trustworthy quota decision, do not call the AS.
- Fall back to a **very conservative local quota** with explicit caps, if risk policy permits and the AS has its own limiter.
- Never turn "Redis down → permit all", crashing the AS right during an outage.

### 12.3. Multi-tier quotas

```text
AS request is allowed only if:
  authenticatedRSClientBucket has permit
  AND globalASBucket has permit
  AND AS concurrency bulkhead has slot
```

When **all-or-nothing** multi-bucket admission is needed, implement atomic check-and-decrement or proper rollback. Checking bucket A then failing bucket B while still consuming A is a policy **you may choose**, provided you understand the trade-off—do not advertise it as perfect atomic quota admission.

## 13. Single-Flight: Preventing Cache Stampedes on the Same Token

Suppose 60 requests carrying AT1 hit 1 RS instance right when the positive cache expires. If every request calls the AS:

```text
60 inbound requests for AT1
    -> 60 introspection POSTs
```

A **single-flight/coalescing** mechanism can merge them:

```text
60 inbound requests for AT1
    -> 1 in-flight introspection
    -> 60 waiting requests share verified result, if still valid
```

Safety conditions:

1. Coalesce only requests with the **same trusted issuer, resource/policy context**, and token fingerprint.
2. Use an HMAC-based lookup key or protected cache key; never store raw tokens in telemetry.
3. The **leader** still passes through the limiter/bulkhead and AS.
4. Followers enforce a **deadline**; never wait indefinitely.
5. If the leader receives `429`/`500`/timeout, **never convert it into `active:true`** for followers.
6. Guarantee in-flight entries are cleaned up on success, failure, or cancellation.
7. Avoid retaining responses containing raw tokens/PII past the in-flight task's lifetime.
8. If the result carries a sender constraint, **every HTTP request must still check its proof/cert** despite sharing introspection metadata.

**Single-flight only helps for the same token.** An attacker sending 1,000 distinct random tokens still produces 1,000 distinct keys, so global/caller rate limits remain mandatory.

## 14. Retries: Why Few or Zero Retries by Default Is Safer

Introspection is a lookup operation, typically read-like, yet HTTP `POST` can generate audits/quotas and not every AS guarantees retries have zero side effects. Consider **conditional** retries for transport/transient errors:

| Result | Auto-retry? | Reason |
|---|---|---|
| `200 active:true` | No | Verdict obtained |
| `200 active:false` | **No** | AS judged the token inactive |
| `400` malformed request | **No** | Fix client config/request |
| `401/403` introspection caller | **No** | Wrong credentials/policy; retrying does not fix secrets |
| `429` | Possibly, very limited | Honor `Retry-After` and deadline/budget |
| `500/502/503/504` | Possibly if budget remains | Transient faults; prevent retry amplification |
| Connect/read timeout | Possibly if policy allows | Unknown whether AS processed request; cap attempts |
| Invalid TLS cert/hostname | **No** | Trust/security problem, not fixed by retrying |
| Invalid JSON schema | **No** | Contract drift; retries usually pointless |

### 14.1. Per-request and system-wide retry budgets

**Illustrative policy** example, not mandatory:

```text
per_request_max_attempts = 2   # 1 initial + 1 optional retry
retry_eligible_statuses  = {429, 502, 503, 504, connect_timeout}
retry_budget_global      = 5% of original successful admissions
retry_backoff            = capped exponential + full jitter
total_authn_deadline     = configured per API
```

Once the deadline or global retry budget runs out, **do not retry**. In particular, **`Retry-After: 30` with 200 ms of remaining deadline** does not mean keeping the request open for 30 seconds; return an error and let the client retry per policy.

### 14.2. Jitter prevents synchronized retries

Do not do this:

```text
All 200 RS instances get 429 at 10:00:00.
Each sleeps exactly 1 second.
All retry at 10:00:01.
AS receives another 200-call spike.
```

Use randomized backoff within the deadline, **preventing all instances from marching in lockstep**. For fast RPCs, failing after one controlled retry is usually better than parking all request threads waiting.

### 14.3. Retries still consume quota

In Section 10's limiter example, if retries are implemented **inside `delegate`** without routing back through the outer `RateLimitedOpaqueTokenIntrospector`, the quota counts 1 request while firing 2 HTTP attempts. Therefore:

```text
WRONG:
    limiter.acquire(1)
    delegate.with_internal_retries(max=3)

BETTER:
    for each actual outbound attempt:
        retryBudget.check()
        limiter.acquire(1)
        bulkhead.acquire(1)
        HTTP POST /introspect
```

Section 10's Java example intentionally **omits retries**, avoiding quota bypass. When adding retries, structure them so **every HTTP attempt is metered**.

## 15. Circuit Breakers: Protecting the AS Without Opening Access

A circuit breaker tracks **infrastructure errors** such as timeouts/5xx, never counting `200 active:false` as an AS fault. A model:

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Tỉ lệ transport errors vượt ngưỡng
    Open --> HalfOpen: Hết thời gian chờ đã định
    HalfOpen --> Closed: Probe thành công theo policy
    HalfOpen --> Open: Probe lỗi
```

| State | Outbound behavior | Authentication behavior |
|---|---|---|
| **Closed** | Permitted while rate/concurrency budget remains | Real introspection or unexpired cache |
| **Open** | Blocks new calls briefly | Fail closed when no verified cache exists |
| **Half-open** | Allows only a tiny number of probes | Never treat probe failures as inactive-token proof |

**Never open the circuit simply because many fake tokens return `active:false`.** That is traffic/rate abuse, not an AS outage. If the circuit breaker counts `BadOpaqueTokenException` as an error, attackers can force the circuit open to cause a denial of service.

### 15.1. Probes can cause side effects/PII

An AS introspection health probe needs authorized test/monitoring credentials and an appropriate endpoint check. Never pull real user ATs from production logs to "test if the AS is healthy". RS `/actuator/health` returning 200 **does not prove AS introspection is available**; build a separate controlled synthetic flow.

## 16. Positive Cache: Reducing Calls While Accepting a Revocation Window

RFC 7662 allows Resource Servers to cache introspection responses to reduce AS load, while emphasizing the **trade-off between performance and freshness of authentication data**. In RFC 7662 Section 4, if a response includes `exp`, **never cache past the announced expiration time**.

### 16.1. Maximum TTL formula

```text
positive_ttl_seconds =
    min(configured_positive_cache_ttl,
        max(0, token_exp_epoch_seconds - now_epoch_seconds))
```

Suppose cache policy = 5 seconds:

| Token remaining lifetime | Max cache TTL | Notes |
|---|---|---|
| 120 seconds | 5 seconds | Cached per policy |
| 3 seconds | 3 seconds | Never exceeds `exp` |
| 0 seconds | 0 seconds | Do not use positive cache |
| Missing `exp` | Per dedicated contract | Never assume token lives forever |

For sensitive-permission apps, you may require `exp`, disable caching, or use an ultra-short TTL. **Never treat the 5-second example as an OAuth standard.**

### 16.2. Overload does not permit "serving stale"

```text
t0    introspect AT1 -> active=true, exp t+120s
t1    cache positive trong 5s
t3    AS revoke AT1
t5    cache TTL hết
t5+   AS trả 429 hoặc timeout
```

**Never grant access using an expired cache entry just because the AS is overloaded.** You may only use a verified result **still within its valid TTL**, matching the organization's accepted revocation window. Without an unexpired verified result, the request must fail closed.

### 16.3. Cache by principal or by auth decision?

If the cache stores only `active=true` without `aud` and required scopes, the RS may build an `Authentication` and miss authorization. If the cache stores a validated `OAuth2AuthenticatedPrincipal`, bind **issuer, audience, client context, and policy version**. Both approaches must honor `exp`, revocation, client/grant/user state changes, and omit unnecessary raw ATs.

**Sender-constrained tokens:** caching `cnf` metadata does not replace verifying the DPoP proof or mTLS certificate on **every request**. A cached positive introspection result does not turn a PoP token into a plain bearer token.

### 16.4. Caching and limiters must form a unified design

```mermaid
flowchart TD
    R[Bearer request] --> P[Pre-auth abuse controls]
    P --> H{Valid cache hit within TTL?}
    H -->|Yes| A[Audience, scope, sender, domain checks]
    H -->|No| S{Single-flight leader?}
    S -->|Follower| W[Bounded wait for leader]
    S -->|Leader| L{Rate + concurrency permits?}
    L -->|No| D[Fail closed or conservative service error]
    L -->|Yes| I[Trusted AS introspection]
    I --> V{Verified active + metadata?}
    V -->|Yes| C[Cache only within expiry & policy]
    C --> A
    V -->|No / error| E[Reject or classify AS failure]
    W --> V
```

Followers do not bypass validation; they simply reuse **the same verified result from the leader** when context and policy truly match. Cap follower counts and wait durations to avoid memory exhaustion.

## 17. Negative Caching: Risks with Freshly Issued Tokens

The AS may return `{"active":false}` because the token does not exist, was revoked, expired, or a replica has not yet seen a newly minted token. **Negative caching** for too long can cause legitimate freshly issued ATs to keep getting rejected.

### 17.1. Why shouldn't `active:false` be cached like 429?

| Situation | Is this an inactive-token verdict? | Policy |
|---|---|---|
| `200 active:false` | Yes, within AS caller/context scope | May negative-cache very briefly if replication policy allows |
| HTTP `429` | **No** | Never store as a negative token verdict |
| HTTP `401` from AS | **No** | Caller credential/config error; never negative-cache token |
| HTTP `503`/timeout | **No** | Only know verification failed |
| JSON parse failure | **No** | Schema/transport error |

`429` **must never turn into an `invalid_token` cache entry**; otherwise, an AS overload spike would brand valid ATs as "revoked" until the negative cache expires.

### 17.2. Defending against token sprays without deep negative caches

Lacking a negative cache can let bots spam unique invalid tokens. Use:

1. Ingress quotas/global RS quotas.
2. Pre-auth length/format validation **without inferring token validity from format**.
3. Verified AS caller quotas.
4. Rate-limiting invalid-token attempts by trusted source identity.
5. Aggregate abuse detection instead of a Redis key for every random token.
6. Quotas/lockouts scoped carefully so legitimate users are not denied service.

## 18. What Must a Secure Cache Key Bind?

```text
cache namespace:
  trusted_AS_id
  resource_server_audience
  introspection_caller_context
  policy_version
  HMAC_k("introspection-cache:v1:" || raw_access_token)
```

This is a **design sketch**, not an actual raw token string. The HMAC key needs proper secret management and domain separation; **never use plain SHA-256 of raw tokens if tokens have low entropy or may be guessed**, and never put raw tokens into logs.

### 18.1. Why can the same token yield different responses?

RFC 7662 allows the AS to return different metadata depending on the protected resource/caller authorized to introspect. For example:

```text
Orders RS:
  AT1 -> active=true, aud=orders-api, scope=orders:read

Payments RS:
  AT1 -> active=false hoặc metadata bị giới hạn theo AS policy
```

**Never share a cached principal between Orders and Payments just because the access token string matches.** AS caller identity, trust boundary, and audience are part of the cache context.

### 18.2. Blocking cache cardinality attacks

If an attacker sends millions of fake strings and Redis creates a record for each, the cache becomes a new DoS point. Cache only per policy, bounding tenant/global memory and TTL; you may choose not to cache inactive tokens, or keep them in a fixed-size in-memory cache if policy allows.

## 19. Bounded Queues, Load Shedding, and Priority Access

### 19.1. Queues must never be unbounded

An unbounded introspection queue holds countless waiting requests, stretching latency, inflating memory, and causing **queue collapse**. If choosing to queue:

```text
max_in_flight = 32
max_waiting   = 64
queue_wait_budget = 20 ms

if no slot after 20 ms:
    reject / fail closed
```

Numbers are illustrative. Queue budget must fit within the total deadline. For synchronous HTTP requests, **fail-fast** may be safer than holding a long queue; on reactive stacks, use non-blocking queues/backpressure.

### 19.2. Priority policies

Under the same AS, authentication for payment confirmation may have a tighter SLO than analytics:

| Lane | Example | Policy |
|---|---|---|
| Critical | Payments, security permission changes | Dedicated quota, high priority yet still fail closed |
| Interactive | Orders API user actions | Steady quota and fair share |
| Background | Batch/reporting with tokens | Low quota, can defer/reschedule |
| Suspicious | Unique invalid tokens from abusive sources | Very tight pre-AS rate limit |

**Never prioritize by peeking at `scope` inside an unverified raw opaque token.** Use route/workload identity or already-proven attributes. A source could spoof route priority if routers/methods lack authorization; design lanes around trust.

### 19.3. Load shedding must never replace authentication

To free resources, you may reject a fraction of requests **before introspection**. However, rejection must return an error/busy response rather than granting automatic access. For public endpoints needing no credentials, design a separate filter chain that skips introspection, yet **never strip filters from private APIs**.

## 20. Rate Limiting at the Authorization Server

Rate limiting **only at the RS** is insufficient if the AS serves multiple RSes or an RS credential is compromised.

### 20.1. Recommended internal AS pipeline

```mermaid
sequenceDiagram
    autonumber
    participant R as Resource Server
    participant E as AS /introspect
    participant C as AS Caller Authentication
    participant L as AS Rate Limiter
    participant T as Token Store
    R->>E: POST token=AT1 + RS credential
    E->>C: Authenticate introspection caller
    C-->>E: caller=orders-rs
    E->>L: Global + per-caller admission
    alt Caller vượt quota
        L-->>E: DENY
        E-->>R: HTTP 429 + optional Retry-After
    else Còn quota
        L-->>E: ALLOW
        E->>T: Lookup AT1 / grant state
        T-->>E: Record + status
        E-->>R: HTTP 200 active=true/false
    end
```

**The logical order is authenticating the caller before applying that caller's quota.** If a pre-authentication rate-limit layer against brute force is needed **before caller authentication**, use independent network/global/IP limits, never relying on an unverified `client_id` body parameter.

### 20.2. Policies to keep separate

| AS policy | Target |
|---|---|
| Pre-auth connection/request limit | Any caller reaching the endpoint |
| Caller authentication failure limit | Credential brute force, source network |
| Per-authenticated-RS quota | `orders-rs`, `payments-rs`... |
| Global AS ingress quota | Total calls before DB/token store |
| Token store concurrency | DB/Redis resource exhaustion |
| Per-tenant fair share | When caller/tenant context is reliably verified |
| Max token/body size | Parser/memory abuse |

### 20.3. 429 must not disclose metadata

When exceeding quota, never return `sub`, `scope`, `aud`, or confirm whether the token exists. Use generic errors and avoid timing differences tied to token existence prior to caller authentication. An AS returning `429` on caller quota proves neither active nor inactive token state.

### 20.4. Never allow callers to self-elevate quotas

Never accept `X-RateLimit-Tier: premium` or `tenant_id` from untrusted requests to raise quotas. Tiers must come solely from the AS's registry/config, verified service identity, or contractual policy.

## 21. How Do Opaque Tokens and JWTs Differ Under Rate-Limit Pressure?

| Aspect | Opaque token via introspection | JWT local validation |
|---|---|---|
| Verification cost per cache miss | HTTP call to AS + token lookup | Local signature/JWK/claims validation |
| Can AS block revoked tokens before expiry? | Yes via fresh introspection, bounded by cache consistency | Requires denylist/epoch/short TTL or extra state mechanism |
| AS rate limit | Directly impacts authentication availability | Mainly affects JWKS refreshes or revocation/state checks |
| Scalability pressure | Shared AS/Redis/DB bottleneck | Local CPU/JWKS/claims checks; potentially lighter on AS |
| Token exposure | Bearer secret can be replayed | Bearer JWT can also be replayed |
| Privacy | Claims can remain on AS instead of client-visible token | JWT claims are usually readable unless encrypted |

**Never suggest "when the AS returns 429, just decode the opaque token like a JWT"**. That provides no verification and creates a validation bypass. If a system wants hybrid JWT/opaque, design AS/RS trust, audience, key rotation, revocation, and token profile selection explicitly **before operations**, never as a makeshift outage fallback.

## 22. Availability, Revocation, and Security Form a Multi-Objective Problem

Calling the AS less improves throughput, yet **state grows staler**. Introspecting more often catches revocations faster, yet the AS bottlenecks sooner.

### 22.1. Three goals to define independently

| Goal | Example question |
|---|---|
| **Authentication availability SLO** | What percentage of valid requests verify successfully during peak hours? |
| **Revocation-to-denial SLO** | After revoking AT1, how quickly do all RS nodes reject it? |
| **AS protection SLO** | Are 429s, queues, CPU/DB utilization, and timeouts within bounds? |

Never optimize one metric while ignoring the other two. For example, a 60-second positive cache slashes AS load dramatically yet **widens the window where revoked tokens remain usable** without invalidation.

### 22.2. Choosing strategies by sensitivity

| API | Illustrative strategy |
|---|---|
| Public catalog needing no auth | Send no Bearer, skip introspection |
| Orders read | Very short positive TTL per policy, if allowed |
| Payments/privileged actions | Minimal or zero caching to shrink revoke window; size capacity accordingly |
| Batch analytics | Dedicated/low quota; schedule or throttle at source |
| Sensitive account/security changes | Revalidate state near request; never serve stale |

**No single TTL or quota fits every API**. Everything must tie to your threat model, AS capacity, latency budget, and revocation requirements.

## 23. Real-World Example 1: Bot Sends 50,000 Random Opaque Tokens

**Context:** Orders API exposes `GET /api/orders` protected by `SCOPE_orders:read`. An attacker sends 50,000 requests/s, each carrying a distinct `Authorization: Bearer ...` string.

### 23.1. Unprotected system

```text
Client/bot      50,000 requests/s
RS cache        0% hit vì tất cả token đều khác nhau
RS -> AS        ~50,000 introspection calls/s
AS token store  bị ép tra cứu ~50,000 keys/s
Result          AS/RS tăng latency, legit requests timeout
```

Against unique random tokens, **single-flight has no effect** because no requests share a token. Negative caching does not help either when each token arrives only once.

### 23.2. Defense in depth

1. **Gateway** limits source/connection rates and rejects malformed/oversized headers.
2. **RS local/global egress limiter** caps total calls sent to the AS.
3. **Bulkhead** bounds HTTP requests waiting on the AS, preventing unbounded queues.
4. **AS** authenticates introspection callers and enforces per-client/global quotas before token-store lookups.
5. **Rate-limit telemetry** measures unique-token-miss ratio without storing raw ATs.
6. **Fairness** reserves capacity for legitimate workloads so one source cannot monopolize everything.
7. When quotas hit the ceiling, **reject** excess requests rather than accepting tokens automatically.

### 23.3. What not to do

Never create 50,000 Redis keys storing raw Bearer strings to "count per token"; never return a guest/`ROLE_USER` principal when the AS overloads; never add 3 retries per 429, turning 50,000 calls/s into 200,000 attempts/s.

## 24. Real-World Example 2: 100-Pod Rollout With All Cold Caches

**Context:** A simultaneous rollout restarts all Orders RS replicas, leaving each pod with an empty in-memory cache.

```text
Before deploy: cache hit = 98%, AS load 200/s
After deploy:  cache hit = 0% briefly
Incoming:      10,000 Bearer requests/s
AS load peak:  10,000/s before coalescing, throttling
```

**Problem:** A deployment shifting topology/replicas can trigger a *thundering herd* even without an attacker.

### 24.1. Solutions

- **Rolling deployments/staggered startups** instead of starting 100 pods simultaneously whenever possible.
- **Global AS budgets** independent of total pod count.
- **Single-flight** and optional distributed caching if policy permits; watch revoke SLOs.
- **Jitter** during warm-up and on retries.
- **Reserved capacity** for critical APIs, throttling background jobs.
- Load test realistically with cold caches and progressive rollouts.
- Dashboards tracking AS calls/s **per pod/version and cluster total**.

**Never prewarm caches by harvesting live user ATs from logs.** If prewarming exists, it must be an approved mechanism without leaking tokens; in most systems, let caches warm naturally under quotas.

## 25. Real-World Example 3: AS Returns 429 and `Retry-After: 10`

An RS receives HTTP:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
Content-Type: application/json

{"error":"rate_limited"}
```

The request has **150 ms** of remaining deadline. What can the RS do?

| Action | Assessment |
|---|---|
| Sleep 10 seconds inside the Servlet thread | **Incompatible** with a 150 ms deadline |
| Retry immediately ignoring `Retry-After` | Overloads the AS further |
| Return `200` because a previous request succeeded | **Forbidden** without an unexpired verified cache |
| Throw `BadOpaqueTokenException` telling user to re-login | Misclassifies error |
| Return dependency busy error per policy, e.g., 503 | Appropriate when lacking trustworthy verification |
| Let client retry with backoff/jitter | Possible if contract and API rate limits allow |

### 25.1. Separating client-facing 429 from backend-facing 429

```text
Case A: Client exceeded public API quota
  Gateway -> Client: 429, Retry-After

Case B: RS credential exceeded AS introspection quota
  AS -> RS: 429, Retry-After
  RS -> Client: service error under configured policy, often 503
```

The two quotas belong to **different subjects**. Never blame one end user because the entire RS shares one introspection client ID. Nor should you forward internal AS caller quota details/remaining limits out to the Internet by default.

### 25.2. Warning about `Retry-After` from the AS

If the AS emits `Retry-After: 10` yet an intermediate proxy rewrites it to a date, your parser must handle RFC 9110 cleanly. Never trust an unbounded or unvalidated `Retry-After` header to block threads for minutes. Use max-delay and request deadlines as guardrails.

## 26. Real-World Example 4: Rotating the RS Introspection Secret Triggers AS 401s

**Incident:** The AS rotated `orders-rs`'s `client-secret`, yet half of the RS pods have not loaded the new secret. Those old pods send stale HTTP Basic credentials, and the AS returns `401`.

**Common mistake:** A custom introspector catches every non-200 → `invalid_token`; frontends auto-refresh ATs/re-login. Traffic to the AS spikes right while configuration is broken.

### 26.1. Proper handling

1. **Never mass-retry** on caller auth `401`; this is not a transient rate limit.
2. Keep **fail closed**, never bypassing introspection.
3. Alert on `AS_CALLER_UNAUTHORIZED` and split metrics by RS deployment version.
4. Inspect secret versions/rolling rollouts in the secret manager **without printing secrets**.
5. Rotate with an overlap window/canary if AS policy supports it.
6. After fixing, verify AS `200 active:true/false` and normal API authorization.
7. Unless tokens were actually issued/revoked during an incident, do not wipe/re-initialize user state just because of an RS credential fault.

**Rate limits do not fix bad credentials.** Retries only mask the error and burn quota.

## 27. Real-World Example 5: AS Slows 10x and Circuit Breaker Opens

AS p95 latency jumps from 50 ms to 500 ms due to a Redis failover.

```text
Before:  600 introspections/s × 0.05 s = ~30 in flight
After:   600 introspections/s × 0.50 s = ~300 in flight
Bulkhead configured max = 50
```

Without concurrency caps, the RS can exhaust its thread pool. With bulkhead 50 and timeout budgets, excess requests fail admission when slots run out; the circuit breaker can open once infrastructure fault thresholds are crossed.

### 27.1. Desired response sequence

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Resource Server
    participant L as Limiter / Bulkhead
    participant A as Authorization Server
    C->>R: GET /api/orders + AT1
    R->>L: Acquire outbound permit
    alt Đã đầy
        L-->>R: REJECT_ADMISSION
        R-->>C: Service busy, no auth bypass
    else Còn slot
        L-->>R: ALLOW
        R->>A: POST /introspect (bounded deadline)
        A--xR: Timeout / transient failure
        R->>L: Release slot
        R-->>C: Fail closed, dependency error
    end
```

### 27.2. What to measure

- Does `in_flight_introspection` always stay ≤ max concurrent?
- Are `outbound_connect_timeout` and `read_timeout` distinguished?
- Is there a **retry storm** after `Open → HalfOpen` transitions?
- Are unexpired positive caches used strictly per policy and **never past `exp`**?
- Do revoked tokens ever sneak past stale caches after the incident?
- Was any request granted `Authentication` without the AS returning verified `active:true`? **Expected: zero.**

## 28. Real-World Example 6: Revoking AT1 While Quota Is Exhausted

```text
09:00:00  AS trả active=true cho AT1, RS cache verified result 3s
09:00:01  AS revoke AT1
09:00:02  RS có thể còn cached active=true (trong TTL và policy)
09:00:03  Cache hết hạn, RS muốn introspect lại
09:00:03  AS trả 429 / RS limiter từ chối
```

**Never do:** `"AS busy, keep using cached active=true for 60 more seconds"`. That turns a quota incident into a window to exploit revoked tokens.

**What policy may allow:** use the cache **strictly within the approved TTL**, never past `exp`, and if faster revoke-to-denial is required, add trustworthy invalidation/events/epochs. Once TTL expires without re-verification, **fail closed**. Measure revocation-to-denial SLO independently of the 429 rate.

## 29. Unit Testing the Limiter Before Wiring HTTP

Unit test the local limiter alone to ensure it **never calls the delegate when quota is exhausted** and never fabricates fake principals.

### 29.1. JUnit 5: bounded burst

```java
package com.example.orders.security;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class RateLimitedOpaqueTokenIntrospectorTest {

    @Test
    void noOriginCallWhenBurstBudgetExhausted() {
        AtomicInteger originCalls = new AtomicInteger();

        // UNIT-TEST stub: không dùng trong production.
        OpaqueTokenIntrospector fakeVerified = token -> {
            originCalls.incrementAndGet();
            return new DefaultOAuth2AuthenticatedPrincipal(
                "test-user",
                Map.of("sub", "test-user"),
                List.of());
        };

        var guarded = new RateLimitedOpaqueTokenIntrospector(
            fakeVerified,
            1,       // max concurrent
            0.001,   // refill rất thấp để test burst
            2);      // 2 calls có sẵn

        guarded.introspect("FAKE_TEST_1");
        guarded.introspect("FAKE_TEST_2");

        assertThrows(OAuth2IntrospectionException.class,
            () -> guarded.introspect("FAKE_TEST_3"));
        assertEquals(2, originCalls.get());
    }
}
```

**Note:** Because the test uses a fake verified principal, it only tests admission, not RFC 7662 compliance. The tiny refill rate virtually guarantees no refill before the third call; to **precisely test time-based refill** without flakiness, advanced production/test code should inject a monotonic ticker/fake clock into the token bucket.

### 29.2. Concurrency testing when the AS hangs

Test logic pattern:

```text
Given:
  maxConcurrentCalls = 2
  delegate blocks on CountDownLatch (test only)

When:
  start 2 introspection calls, both enter delegate
  start a 3rd introspection call

Assert:
  third call is rejected immediately
  delegate calls = 2
  no authenticated principal returned for third call

Release:
  release latch
  first two calls finish
  permits are released by finally
  a later call can acquire (if rate bucket still has permits)
```

Also test the delegate throwing exceptions to confirm **semaphore permits never leak**. Never write concurrency tests using arbitrary sleeps; use latches/barriers and tight timeouts to avoid flaky/hanging CI.

### 29.3. Limitations of unit tests

These unit tests **do not verify** AS credentials, HTTP timeouts, `Retry-After`, JSON responses, issuer/audience checks, or outward HTTP statuses. They only verify the Java admission component. Independent integration tests are needed.

## 30. HTTP Integration Tests: Verifying 429 Errors Without Failing Open

Use an **AS HTTP stub** such as WireMock/MockWebServer while keeping the real Spring Security Resource Server filter/provider/introspector intact. Point `application-test.yml` to the loopback/test-network endpoint with CI-only synthetic client credentials.

```mermaid
sequenceDiagram
    autonumber
    participant T as Test HTTP Client
    participant R as Spring Boot RS
    participant L as Outbound Admission
    participant I as Real HTTP Introspector
    participant A as Mock Authorization Server
    T->>R: Bearer FAKE_AT
    R->>L: Acquire permit
    L-->>R: ALLOW
    R->>I: introspect(FAKE_AT)
    I->>A: POST /introspect + RS test credential
    A-->>I: 429 + Retry-After: 2
    I-->>R: Introspection error, NOT valid principal
    R-->>T: Fail closed, service error per tested contract
```

### 30.1. Minimum cases to stub

| AS response / fault | Expectation |
|---|---|
| `200 {"active":true,...}` | Create principal when audience/scope/expiry pass |
| `200 {"active":false}` | Authentication denied, no retry |
| `429 Retry-After: 1` | No principal created, count 429, retry only within budget |
| `429 Retry-After: 120` | Do not hold request thread for 120s on a short deadline |
| `429 Retry-After: HTTP-date` | Parse HTTP-date properly or fail safely if parser lacks support |
| `429` without `Retry-After` | Bounded backoff/fail closed; no retry storm |
| `401` caller credential | Never treat as invalid user token |
| `403` introspection caller | Never retry blindly |
| `500/503` | Bounded retry/circuit breaker per policy, never fail-open |
| Connect timeout | Release bulkhead slot, no principal created |
| Read timeout | Release bulkhead slot, no unbounded duplicates |
| Malformed JSON | No verified principal created |
| TLS hostname mismatch | Never disable TLS verify to "fix" |

### 30.2. Separate origin attempts from request rate

If a test client sends 10 HTTP requests, assert the **actual HTTP introspection attempts received at the mock AS**, not merely how many times `OpaqueTokenIntrospector.introspect()` ran. With cache hits, retries, and single-flight, these numbers **differ**:

```text
client_http_requests = 10
introspector_calls = 7       # giả sử có cache hit
origin_http_attempts = 4      # giả sử single-flight gộp
origin_retry_attempts = 1     # retry tính trong 4 attempts
```

These numbers illustrate measurement. What matters is defining metrics and testing **what actually drives AS load**.

### 30.3. Testing actual outward HTTP statuses

A custom `OpaqueTokenIntrospector` throwing `OAuth2IntrospectionException` does not automatically guarantee Spring returns 503. Authentication providers/filters, security exception translation, and entry points may map it to another status depending on version/config. Therefore:

1. Send a real HTTP request through the Spring Security filter chain.
2. Stub AS returning `429`.
3. Assert **the controller does not run** and no authenticated `SecurityContext` exists for the request.
4. Assert outward status/`WWW-Authenticate`/`Retry-After` matching the application's contract.
5. Ensure `AuthenticationEntryPoint` or filter-level failure handling does not confuse caller credential 429 with `invalid_token`.
6. Assert responses/logs contain no raw Bearer ATs or RS Basic credentials.

**Never rely solely on `@RestControllerAdvice` to catch introspection errors.** They can occur inside the filter chain **before the controller**.

### 30.4. `opaqueToken()` tests do not prove remote rate limiting

`spring-security-test` provides the `opaqueToken()` request post-processor to mock an authenticated principal in MockMvc. That helps test authorization, yet **bypasses outbound introspection**. Thus `.with(opaqueToken())` cannot test 429s, retries, RateLimiter admission, or AS connection pools.

## 31. Load Testing: Measure Capacity, Not Just HTTP 200s

Build at least four workload profiles:

1. **Valid repeated token:** many requests sharing one token, testing cache/single-flight.
2. **Valid unique tokens:** many distinct valid ATs, testing real AS calls.
3. **Invalid unique tokens:** simulating token spray, testing ingress/global limiters.
4. **AS degraded:** p99 latency spikes, random 429/5xx/timeouts, testing bulkhead/retry budgets.

### 31.1. Illustrative load profile

| Phase | Traffic | Measurement goal |
|---|---|---|
| Baseline | 200 RPS, AS healthy | Normal latency, cache hits, retries |
| Burst | Spike to 2,000 RPS for 5 seconds | Token bucket burst, 429/503, queue bounds |
| Sustained | 1,000 RPS for 10 minutes | Steady quota, fairness, memory |
| Token spray | 2,000 RPS with random invalid ATs | Block AS amplification, no principals created |
| AS 429 | 30% of introspection attempts get 429 | Retry budget/`Retry-After`, fail closed |
| AS latency spike | p95 jumps 50 → 500 ms | Bulkhead, timeouts, circuit transitions |
| Cold cache | Cache flush/RS pod rollout | Thundering herd, aggregate quota |
| Revoke | Active AT revoked while cached with TTL | Real revocation-to-denial lag |
| AS recovery | AS moves from outage to healthy | Jitter and half-open probes avoid stampede |

**RPS/duration values are example test plans**; tune to capacity and staging isolation. Never generate synthetic load using raw production user tokens or hit a production AS outside approved procedures.

### 31.2. Minimum metrics

| Metric | Meaning |
|---|---|
| `inbound_bearer_requests_total` | Requests entering RS with Bearer |
| `introspection_logical_calls_total` | Logical introspections |
| `introspection_http_attempts_total` | **Actual HTTP attempts** to the AS |
| `introspection_cache_hit_ratio` | Verified cache hit ratio |
| `introspection_singleflight_coalesced_total` | Coalesced requests |
| `introspection_limiter_allowed_total` | Admitted requests |
| `introspection_limiter_rejected_total` | Quota-rejected requests |
| `introspection_inflight` | Outbound calls currently executing |
| `introspection_queue_depth` | Waiting calls if bounded queue used |
| `introspection_429_from_as_total` | AS quota rejections |
| `introspection_401_from_as_total` | RS caller credential/policy faults |
| `introspection_transport_errors_total` | Timeouts, TLS, network |
| `introspection_active_false_total` | Inactive tokens, **not an AS error** |
| `introspection_retry_attempts_total` | Attempts caused by retries |
| `introspection_latency_p95_p99` | AS call latency |
| `authentication_dependency_unavailable_total` | Failures unable to verify token due to dependency |
| `authentication_invalid_token_total` | Tokens confirmed inactive by AS |
| `authorization_scope_denied_total` | Verified tokens missing scope |
| `revocation_to_denial_seconds` | Actual revocation window |
| `limiter_storage_unavailable_total` | Redis/global quota backend faults |

**Labels should stick to a low-cardinality allowlist:** `resource_server`, `issuer_alias`, `route_template`, `reason_code`, `region`, and `deployment_version`. Never use raw bearer ATs, `sub`, emails, or token fingerprints as Prometheus labels.

### 31.3. Signs of dangerous configuration

```text
introspection_http_attempts_total / introspection_logical_calls_total > 1
    -> cần kiểm tra retries/amplification

AS_429 rises AND RS retries rises
    -> nguy cơ retry storm

RS pod count rises AND AS attempt count rises proportionally
    -> local quota không được ràng buộc global

cache hit rises AND revocation-to-denial worsens
    -> tradeoff an ninh đã bị đánh đổi
```

These expressions are **signals to investigate**, not universal alerting thresholds for every system.

## 32. Security and Resilience Testing Matrix

| Case | Condition | Expectation |
|---|---|---|
| Missing Bearer | Public route without credential | Do not call introspection |
| Private without Bearer | Route requires authentication | 401/challenge, do not call AS |
| Valid AT right scope/`aud` | AS `active:true` | Pass authentication then evaluate domain permissions |
| Invalid AT | AS `active:false` | Deny, never retry like AS outage |
| Wrong `aud` token | `active:true` with different `aud` | Reject even with spare quota |
| Missing scope token | `active:true` lacking permission | 403 per authorization |
| Revoked token | AS returns inactive | Never use stale cache past policy |
| Expired AT | `exp ≤ now` | Never positive-cache past `exp` |
| Unexpired cache entry | Verified principal with valid `aud`/`exp` | Use per policy, skip AS if allowed |
| Expired cache entry | AS returns 429 | Never serve stale |
| AS 429 | No valid cache entry | Fail closed, classify dependency busy |
| AS 429 without `Retry-After` | Bounded retry policy | Never retry forever |
| `Retry-After: 2` | Request has 100 ms left | Do not sleep 2 seconds in request |
| `Retry-After` HTTP-date | Valid header | Parse/cap per RFC 9110 or fail safely |
| `Retry-After` malformed | Unparseable string | Bounded fallback, never hang forever |
| AS HTTP 401 | Wrong RS client secret | Do not report user token invalid |
| AS HTTP 403 | Caller lacks permission | Never retry blindly |
| AS HTTP 5xx | Dependency fault | Fail closed, bounded retry if permitted |
| TLS failure | Invalid cert/hostname | Never disable cert validation |
| Timeout | AS unresponsive | Release concurrency permit |
| Bulkhead full | `maxInFlight` reached | Reject admission, skip delegate |
| Bucket empty | Rate limit reached | Reject admission, skip AS |
| Bucket refill | Advance fake monotonic clock | Permits refill at configured rate |
| Burst | 100 requests in brief window | Never exceed capacity/burst policy |
| Sustained | 1,000 RPS long run | Stable outbound rate per quota |
| Fixed-window boundary | Burst across window edge | Test double-burst risk |
| 20 concurrent requests same AT | Expired cache | Single-flight at most 1 AS leader if configured |
| 20 concurrent random tokens | Distinct cache keys | Global quota still blocks |
| Single-flight leader fails | AS 429 | Followers receive no fake principal |
| Redis quota service down | Cluster limiter unavailable | Conservative fallback or fail closed per policy |
| Hot Redis shared key | Many RS instances | Store load bounded, no hot-key DoS |
| Autoscale 5 → 50 pods | Per-pod local quota | Global AS budget not breached |
| Rollout cold cache | Temporary 0% cache hit | AS remains bounded |
| AS circuit breaker Open | Transport errors past threshold | No new calls, never fail-open |
| AS returns bulk `active:false` | Attacker token spray | Not counted as AS circuit failure |
| Half-open | Bounded probes permitted | Prevent thousands of concurrent retries |
| Retry 429 | Deadline and retry budget left | Every HTTP attempt consumes quota |
| Retry `200 active:false` | Inactive token | No retry |
| Retry credential 401 | Wrong secret | No retry |
| Multi-AS | AS A and AS B separate quotas | Never mix buckets/caches |
| Multi-tenant | One tenant spams | Never starves another tenant's reserved capacity |
| 1 MB token length | Oversized Bearer | Blocked before AS |
| Raw token in Redis key | Token fingerprint design | Avoid storing raw AT whenever possible |
| Raw token in APM/logs | HTTP client error | Mandatory redaction |
| Retry storm | 100 pods share `Retry-After` | Jitter and budget cap total attempts |
| DPoP proof mismatch | Sender-bound token | Never bypass proof due to cached introspection |
| mTLS cert mismatch | Active token, wrong cert | Deny access |
| Controller advice only | Error from security filter | Test filter-layer error handlers |
| Metrics cardinality | Unique token spray | Never use token/subject as label |
| Public AS metadata | 429/error body | Never reveal scope/`sub`/user existence |

### 32.1. Never lose denial branches while optimizing

Tests must verify:

```text
no_verified_active_result:
    authenticated_principal_returned = false
    protected_controller_invoked = false
    privileged_action_performed = false

AS_429:
    token_marked_as_revoked = false
    token_marked_as_active = false
    dependency_error_recorded = true

AS_active_false:
    invalid_token_recorded = true
    AS_outage_metric_incremented = false
```

This is an **illustrative test contract**, not a standard AS response JSON.

## 33. Runbook When Introspection Is Rate-Limited

### 33.1. Detection

Alerting payload:

```text
event_code: AS_INTROSPECTION_429_SURGE
resource_server: orders-api
issuer_alias: trusted-as
region: region-1
error_ratio: elevated
outbound_attempts_per_second: elevated
in_flight: near_limit
```

**Never attach raw ATs, refresh tokens, RS client secrets, emails, or subject IDs to alerts**. Use controlled `request_id`/`trace_id` and safe reason codes.

### 33.2. Root-cause diagnosis

1. **Separate sources:** Is the AS returning 429, or did the RS local bucket drain? Those are two different sources.
2. Compare `inbound_bearer_rps` and `outbound_as_attempts_rps`. If attempts climb faster than legitimate requests, inspect retries, cache misses, and token sprays.
3. Inspect RS introspection credential 401s, caller quota 429s, and AS 5xx/timeouts **separately**.
4. Check RS pod counts, recent rollouts, cache hit drops, and autoscaling events.
5. Check AS token store latency/Redis failures or dependency bottlenecks.
6. Check `Retry-After` presence/values and whether an HTTP proxy rewrote them.
7. Verify limiters/single-flight/circuit breakers are enabled across all filter chains.
8. Analyze buggy clients: attaching Bearer tokens to all public routes, infinite retries, random invalid tokens.
9. Check if one service or tenant is monopolizing shared quota and starving critical workloads.
10. If a security incident involves token leakage, **revoke tokens/grants within proper scope**; rate limiting is not token revocation.

### 33.3. Safe mitigation

- Enable/tighten **ingress rate limiting** on suspicious traffic without blocking legitimate users via overly broad NAT/IP rules without evidence.
- Reduce retries or switch to fail-fast at the RS during AS overloads.
- Use **staggered deployments** to soften cold-cache stampedes.
- Scale AS/Redis/DB capacity **when bottlenecks are measured and consistency models remain intact**.
- Increase quotas for critical callers **only after checking total AS budget**, never arbitrarily crashing the AS.
- Use validated positive caches **strictly within approved TTLs and revoke SLOs**; never enable `serve-stale`.
- Communicate degradation accurately instead of forcing users to re-login when tokens may still be valid.
- Keep a rollback quota/config version ready in case a rollout accidentally cuts capacity.

### 33.4. Post-incident

1. Measure false rejection rates for legitimate requests.
2. Measure `revocation-to-denial` across all RS instances after caches/AS recover.
3. Audit reason taxonomy: ensure 429s were not miscounted as bearer token 401s.
4. Run overload/cold-cache/staging tests for updated configs.
5. Tune token bucket rate/burst, concurrency, connection pools, and retry budgets **holistically**, not just one knob.
6. Produce a postmortem, capacity model, early warning indicators, and quota ownership.

## 34. Common Misconceptions

**"Rate-limiting introspection means the AS returns `active:false` when overloaded."** False. An overloaded AS cannot verify tokens; it returns 429/5xx as appropriate, never inventing an active state.

**"HTTP 429 proves the user's token was revoked."** False. 429 is rate limiting on the caller/request; the token may still be valid.

**"AS returning 401 means the bearer AT is invalid."** Not necessarily. At the introspection endpoint, 401 typically indicates **faulty RS caller credentials**.

**"When quota runs out and we can't call the AS, we can issue a temporary mock token."** No. Without a trustworthy verified result, fail closed.

**"`Retry-After` is always a number of seconds."** False. HTTP allows either an HTTP-date or delay-seconds.

**"When `Retry-After: 30` arrives, we must sleep 30 seconds on the HTTP thread."** No. Deadlines and resource budgets may require failing early.

**"Retrying 429s immediately helps requests succeed faster."** Usually worsens overload; bounded backoff/jitter is needed.

**"A single token bucket is enough."** No. Concurrency bulkheads/timeouts, AS-side quotas, and pre-auth protections are also needed.

**"A 100 calls/s per-pod limit equals 100 calls/s service-wide."** False. Across 50 pods, aggregate load can reach 5,000 calls/s.

**"Rate-limiting by raw token string is fairest."** No. Attackers can send random tokens to create unbounded keys; raw credentials risk leaking.

**"We can extract `sub` from an opaque token before introspecting as the quota identity."** No. Opaque tokens carry no trustworthy self-asserted claims.

**"Having a bearer token means all endpoints need introspection."** No. Public routes ignoring credentials can proceed per policy; avoid calling AS with empty tokens.

**"Long negative caching of `active:false` stops bots completely."** No. Unique token sprays never hit cache; replica lag can also lock out fresh ATs.

**"Expired positive caches can continue being used during AS 429s."** No. Stale verified state can ignore revocations.

**"Cache TTL can exceed `exp` because the AS handles revocation."** False. RFC 7662 specifies never caching a response past `exp` when present.

**"Single-flight solves every token spray."** No. It only coalesces calls sharing the same key/token/context.

**"Cache keys only need a hash of the raw bearer token."** Insufficient. Bind issuer/resource/caller/policy context and manage privacy/keys.

**"`200 active:false` is an AS failure, so the circuit breaker must open."** False. It is an inactive token verdict; the AS may be operating normally.

**"An open circuit breaker bypasses authentication."** No. Circuit breakers protect dependencies; they grant no permissions.

**"High AS quotas eliminate the need for RS limiters."** No. The RS still risks exhausting threads/network pools before the AS ever returns 429.

**"IP-based rate limiting alone suffices."** No. NAT/proxies/shared gateways group many legitimate users behind one IP; attackers distribute sources.

**"Adding `Retry-After` to AS 429 is a complete retry strategy."** No. Clients still need bounded attempts, deadlines, jitter, and quota accounting.

**"A retry doesn't affect quota because it's the same request."** False. Retries create new HTTP attempts and consume AS resources.

**"Quotas can be scaled simply by adding RS pods."** Dangerous. More pods can overload the AS faster.

**"50 ms average AS time suffices to set `in-flight=50`."** No. Target throughput, latency distribution, headroom, and Little's Law are needed.

**"An AS pre-caller-auth limiter can rely on the `client_id` body field."** No. Unverified identities can be spoofed.

**"HTTP 429 is always converted to 503 by every Spring Security version."** No. Test providers/filters/entry points and explicitly define the outward API error contract.

**"`@ControllerAdvice` catches every introspection exception."** Not guaranteed: authentication filters run before controllers.

**"`OpaqueTokenIntrospector` creates the `Authentication` itself."** False. The introspector returns a verified principal; the provider/converter creates the `Authentication`.

**"A custom introspector bean still gets wrapped with Boot's default validation automatically."** Not automatically. Custom beans can override defaults; delegate real verification.

**"JWT and opaque differ only in string syntax."** No. Trust sources, server state, revocation strategies, and availability trade-offs differ.

**"Rate limiting stops DPoP replays."** Does not replace proof verification and `jti` replay checks.

**"Rate limiting replaces token revocation."** No. Compromised tokens remain usable until expiration/revocation; run proper incident response.

**"Using IPs/tokens/emails as Prometheus labels makes debugging easier."** Privacy and high-cardinality risk; use allowlisted aggregates.

## 35. Design and Implementation Checklist

1. **Determine AS capacity** from load tests: RPS, p95/p99 latency, DB/Redis throughput, and concurrent call budget.
2. **Calculate total outbound AS attempts**, not just one pod's traffic.
3. **Separate Bearer requests, logical introspection calls, and actual HTTP attempts** in metrics.
4. **Apply pre-authentication ingress request rate limits** on abusive sources where sensible.
5. **Never trust client/user/tenant metadata from unintrospected opaque tokens** for quota decisions.
6. **Enforce RS egress rate limits per AS/issuer**, avoiding unbounded cache-miss floods.
7. **Enforce concurrency bulkheads**, bounding outbound connections and deadline-scoped timeouts.
8. **Avoid unbounded waiting queues**; use bounded queues or fail-fast.
9. **Enforce AS-side caller authentication before per-client quotas**, alongside pre-auth global protection.
10. **Enforce global AS budgets** and per-caller quotas so one RS cannot starve others.
11. **Allocate fair shares/priority lanes** from trusted identities and route policies.
12. **Factor in autoscaling/cold caches** when sizing per-pod rates and burst capacities.
13. **Choose suitable token buckets/sliding windows** and test boundary bursts.
14. **Implement atomic Redis quotas** with key TTLs/limits and a Redis outage policy.
15. **Never use raw Bearer tokens as quota/cache keys**; use HMAC fingerprints when truly needed.
16. **Prevent unbounded per-token key cardinality** from bot unique-token sprays.
17. **Coalesce via single-flight** for identical token+issuer+resource+policy contexts where useful.
18. **Never use single-flight to skip audience/tenant/sender validation**.
19. **Give positive caches finite TTLs**, never exceeding `exp` per RFC 7662.
20. **Define revocation-to-denial SLOs** and invalidation when policy requires.
21. **Never serve-stale caches past TTL** during AS 429/timeouts.
22. **Apply negative caching cautiously**, accounting for issuance replica lag.
23. **Distinguish `200 active:false` from HTTP 429/401/5xx** in code and alerts.
24. **Enforce system-wide and per-request retry budgets** against amplification.
25. **Retry only appropriate transient errors**, never `active:false` or AS caller 401s.
26. **Parse `Retry-After` for both delay-seconds and HTTP-dates**, capping waits by deadline.
27. **Apply exponential backoff + jitter** when retries are permitted.
28. **Route every outbound retry attempt through quotas/bulkheads**.
29. **Circuit breakers track dependency failures only**, never counting `active:false` as an AS outage.
30. **Fail closed** when no unexpired verified principal exists; never fabricate `Authentication`.
31. **Configure the `OpaqueTokenIntrospector` bean matching your Spring version**, delegating to a trusted AS.
32. **Protect TLS/client credentials** and disable logging of tokens/introspection bodies.
33. **Never let callers choose `introspection-uri`** from untrusted HTTP inputs (SSRF/trust confusion).
34. **Enforce scope/audience/tenant/object authorization post-introspection**, not merely `active:true`.
35. **For DPoP/mTLS-bound tokens**, check per-request proofs/certs even when metadata is cached.
36. **Design accurate outward 429/503/401/403 API responses** and test filter-layer outputs.
37. **Unit test local limiters with fake clocks/latches**, verifying permit release on exceptions.
38. **Test AS 429/`Retry-After` using an HTTP stub**, never substituting `opaqueToken()` mocks.
39. **Load test unique invalid tokens, cold-cache rollouts, AS latency spikes, and AS recovery**.
40. **Monitor metrics with low-cardinality labels**, keeping PII/token fingerprints out of labels.
41. **Maintain runbooks for AS outages and secret rotation**, avoiding forcing user logouts on backend credential faults.
42. **Check Boot/Spring Security BOMs** before copying builders/exception handlers.
43. **Measure authentication availability, AS protection, and revocation SLOs together**.
44. **Raise quotas only after measuring capacity**, never treating quota bumps as the sole reaction to 429s.
45. **Revisit configs as users, RS instance counts, regions, and token types grow**.

## 36. Conclusion

**Rate-limiting introspection** is part of **remote call resilience** and a crucial security control when Resource Servers use opaque access tokens. Every bearer request can trigger an HTTP call to the AS; left unprotected, token spraying, cold-cache rollouts, retry storms, or AS slowdowns can overload both RS and AS. Sound design combines **rate/burst limiting, concurrency caps, timeouts/deadlines, fair quotas, single-flight, bounded retries/circuit breakers, and AS-side admission**.

However, **availability goals must never compromise authentication correctness**: `429` is not `active:false`, and an introspection caller 401 is not an invalid user token; without unexpired verified metadata, the RS **fails closed**, creates no fake principals, and refuses cached `active:true` entries past TTL/`exp`. Positive caching lowers AS load yet demands accepting and measuring a **revocation window**. Spring Security provides the `OpaqueTokenIntrospector` extension point for decorating limiters, though custom implementations must **delegate to a trusted AS source** and test filter-layer error translation for your exact version.

**Production readiness** cannot be measured by HTTP 200 counts alone: tests across **AS 429s, token sprays, multi-pod autoscaling, open circuits, timeouts, Redis outages, and token revocations** must prove the system caps real calls, leaks no credentials, protects the AS from collapse, and **never lets an unauthenticated request past protected boundaries**.

## 37. References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html), especially Section 2 (Request/Response), Section 4 (Security Considerations: caching, token state), and Section 5 (Privacy Considerations).
- [RFC 6585 — Additional HTTP Status Codes, Section 4 (429 Too Many Requests)](https://www.rfc-editor.org/rfc/rfc6585.html#section-4): 429 and `Retry-After` are rate-limiting signals, not token verdicts.
- [RFC 9110 — HTTP Semantics, Section 10.2.3 (`Retry-After`)](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3): `delay-seconds` or `HTTP-date`.
- [Spring Security 6.5 — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/opaque-token.html): default introspector, custom beans, HTTP connection configuration.
- [Spring Security — `OpaqueTokenIntrospector` Javadoc](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): `introspect(String)` returning verified `OAuth2AuthenticatedPrincipal`.
- [Spring Security — `SpringOpaqueTokenIntrospector` Javadoc](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html): HTTP introspection and builder.
- [Spring Security — `OAuth2IntrospectionException` Javadoc](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/oauth2/server/resource/introspection/OAuth2IntrospectionException.html): exception for the introspection layer.
- [Spring Security — Reactive Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): using `ReactiveOpaqueTokenIntrospector` in WebFlux.
- RFC 6749 (OAuth 2.0 Authorization Framework); RFC 6750 (Bearer Token Usage); RFC 7009 (Token Revocation); RFC 8705 (mTLS Certificate-Bound Token); RFC 9449 (DPoP); RFC 9700 (OAuth 2.0 Security Best Current Practice).
