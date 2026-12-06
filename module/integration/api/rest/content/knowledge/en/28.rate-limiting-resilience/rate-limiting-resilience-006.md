# Distinguishing client rate-limit exhaustion from server unavailability

## 1. Scenario: both mean “try again later,” but for different reasons

Suppose the Shop API serves a web app, integration partners, and a billing system. The API enforces **100 calls per minute per client** to prevent one consumer from monopolizing resources. At the same time, the Orders API caps concurrent requests and occasionally pauses for maintenance.

Two situations:

- Partner A has spent all 100 requests in its one-minute window. Other partners continue calling the API normally. That is **client quota/rate-limit exhaustion**: typical response is **429 Too Many Requests**.
- The database connection pool is saturated or the API is under maintenance; even Partner B with unused quota cannot be served. That is **temporary service unavailability**: typical response is **503 Service Unavailable**.

Both can suggest **`Retry-After`**, yet clients and operators need to understand **why the request was rejected**, who is affected, how long to wait, how to retry, and who owns remediation. Turning every error into 429 tells users “you called too much” during an outage. Turning every 429 into 503 encourages clients to keep retrying, adding load and hiding contract overuse by a consumer.

**Learning objectives:** Distinguish 429/503 and adjacent codes; design HTTP responses, `Retry-After`, Problem Details, and quota policies; implement illustrative Java/Spring token buckets and load shedding; handle client retries/backoff/idempotency; and instrument, alert, and test REST APIs under load.

## 2. Choose HTTP status from the root cause, not just the error message

| Code | When to use | Typical scope | What should the client do? |
|---|---|---|---|
| **429 Too Many Requests** | Specific caller/quota key exceeded allowed calls in a period or published budget | Per account, API key, tenant, IP, route, or quota policy | Slow down, honor `Retry-After` if present, queue/throttle by quota key |
| **503 Service Unavailable** | Service cannot temporarily accept/process work due to overload, maintenance, or unavailable dependency | Multiple callers, nodes, regions, or whole service | Retry with backoff/jitter and deadline if operation is safe; failover/degrade as appropriate |
| **502 Bad Gateway** | Gateway/proxy received an **invalid response** from upstream | Gateway → upstream path | Inspect upstream/proxy error; controlled retry if safe |
| **504 Gateway Timeout** | Gateway/proxy did not receive a **timely response** from upstream | Gateway → upstream path | Respect timeout budget, retry only if safe; beware upstream may have processed it |
| **500 Internal Server Error** | Unexpected internal failure that cannot be mapped to a clearer state | Single request or subsystem | Do not assume retries fix it; log and investigate |
| **408 Request Timeout** | Server did not receive the full request from the client in time | Request/connection | May resend per method semantics if safe |
| **401/403** | Unauthenticated or lacking access permission | Identity/permissions | Acquire valid token or adjust permissions; retrying unchanged will fail |
| **400/422** | Invalid input per contract/semantics | Request data | Fix the request; never retry infinitely |

**Identification rule:** If a request is blocked because **the consumer exceeded usage policy** while the service can still serve other valid consumers, use 429. If the service currently **cannot serve valid requests even for callers within quota**, use 503. HTTP does not require every overload mechanism to emit a status (servers can drop connections); when returning an HTTP response, choosing the status that matches the cause helps clients react properly.

### 2.1. Distinguishing “quota” from “overload”

**Quota** is a usage allocation policy: 50 requests/10 seconds per API key, 1,000 requests/hour per tenant, 5 report-generation calls/hour per user. One client hitting a limit does not mean the server is out of CPU or the database is dead. Quotas can stem from product tiers, fairness, or abuse prevention.

**Overload** is insufficient capacity to serve safely right now: exhausted thread pools, saturated DB pools/queues, failing downstreams, memory pressure, or active maintenance. Load shedding rejects excess requests so the service stays healthy for the rest.

A **per-user concurrent job limit** is a quota if only that user exceeded it—typically 429. A **cluster-wide worker pool** filling up and blocking valid jobs—typically 503. Both look like a “full semaphore,” yet policy and scope dictate the HTTP status.

### 2.2. Commonly confused scenarios

| Situation | Appropriate code | Reason |
|---|---|---|
| One API key makes 120 calls under a 100 calls/min limit | 429 | Consumer exhausted quota |
| Customer has quota left, but shared queue is full so server sheds load | 503 | Global capacity exhausted |
| API is in scheduled 5-minute maintenance | 503 + `Retry-After` if estimate is reliable | Temporarily unavailable |
| API gateway gets no upstream response before deadline | 504 | Timeout at gateway |
| Gateway receives malformed/invalid response from upstream | 502 | Bad gateway |
| Expired token fails endpoint call | 401 | Auth credential failure, not rate limit |
| Missing scope causes report call rejection | 403 | Insufficient permission, not quota exhaustion |
| Client immediately retries 100 times after a 503 and then trips quota | 503 first, possibly 429 later | Two states can chain; monitor separately |

If the system is simultaneously overloaded and a client is over quota, **define the explicit policy order** (e.g., quota checked at gateway, overload checked at service) and which error takes precedence. Never let layers arbitrarily swap 429 for 503 or vice versa; preserve origin telemetry for debugging.

## 3. HTTP contract for 429 Too Many Requests

RFC 6585 defines 429 to indicate a user has sent too many requests in a given amount of time. The server **may** send `Retry-After` suggesting when to make a new request and **should** explain the condition. The RFC does not prescribe how quotas are counted or users identified; that belongs to each API's contract.

Example when limit is exhausted:

~~~http
GET /api/orders?page=1 HTTP/1.1
Host: api.example.test
Authorization: Bearer example-access-token
Accept: application/json

HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 15

{
  "type": "https://api.example.test/problems/rate-limit-exceeded",
  "title": "Too Many Requests",
  "status": 429,
  "detail": "API rate limit temporarily exhausted.",
  "code": "CLIENT_RATE_LIMITED",
  "requestId": "req-8f3a"
}
~~~

Key points:

- `429` is a **4xx** status describing caller usage constraints; it does not mean the client sent malformed syntax.
- `Retry-After: 15` advises **waiting at least 15 seconds from receipt** before the next attempt. This header is optional, may be omitted, or may carry an HTTP date.
- Per RFC 6585, `429` **must not be cached by HTTP caches**. `Cache-Control: no-store` makes the intent explicit and guards against misconfigured custom caches; still verify edge policies.
- Return a stable application error code (`CLIENT_RATE_LIMITED`) so clients do not parse localized `detail` text.
- Never include access tokens, API keys, raw IPs, other clients' identities, or sensitive anti-abuse thresholds in the body.
- When multiple quotas apply, the server should identify which limit blocked the request and provide useful guidance; do not force clients to guess a reset interval from an unrelated quota.

### 3.1. What does missing `Retry-After` mean?

A 429 without `Retry-After` is still valid—for example, when the service cannot estimate recovery time or usage policy directs clients to documentation. Clients should use backoff+jitter and cap total retries instead of retrying immediately. Long-term quotas (e.g., monthly plan caps) cannot be solved by brief retries; contracts should distinguish `quota_exhausted` (upgrade plan/wait for cycle reset) from `burst_limit_exceeded` (clears quickly).

### 3.2. Quota metadata does not replace `Retry-After`

Some APIs expose fields like `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`, or `RateLimit` fields per provider contracts. **Never guess field names, reset units, quota scopes, or standardization** from a single HTTP example. In implementation, adopt a documented contract specifying limit keys, windows, request cost, precision, and overlapping-limit rules.

An illustrative custom design only:

~~~http
HTTP/1.1 200 OK
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 17
X-RateLimit-Reset: 30
Cache-Control: private
~~~

Here the API author **must** define what `Reset: 30` means—delta seconds vs. epoch, and for which policy. Do not require every client to understand these fields unless specified in the contract. When choosing one mechanism, `Retry-After` is more broadly interoperable for temporary rejections.

## 4. HTTP contract for 503 Service Unavailable

RFC 9110 describes 503 when a server is temporarily unable to handle a request due to **overload or scheduled maintenance**. The server **may** return `Retry-After` to indicate how long the service is expected to remain unavailable.

Example during maintenance with an estimated window:

~~~http
GET /api/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer example-access-token

HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 120

{
  "type": "https://api.example.test/problems/service-unavailable",
  "title": "Service Unavailable",
  "status": 503,
  "detail": "Service is temporarily unavailable.",
  "code": "SERVICE_TEMPORARILY_UNAVAILABLE",
  "requestId": "req-f74b"
}
~~~

If an overloaded node cannot reliably predict recovery time, **do not invent a `Retry-After`**; clients still apply exponential backoff with jitter and their own deadlines:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/service-busy",
  "title": "Service Unavailable",
  "status": 503,
  "detail": "System is busy. Please try again later.",
  "code": "SERVICE_OVERLOADED"
}
~~~

Fail fast when the server knows it lacks capacity rather than letting requests hang indefinitely in a queue. In distributed systems, 503 can originate at the load balancer, API gateway, or application; request IDs and telemetry should identify which layer rejected. If a **gateway times out waiting on upstream**, 504 is clearer than 503. If a **gateway receives an invalid upstream response**, 502 is more accurate.

503 is not a “default 500,” and supporting 503 does not guarantee an overloaded server will always have enough resources left to emit one: in severe outages, connections reset or time out. Clients must handle transport failures as well as HTTP statuses.

### 4.1. When not to use 503?

Do not use 503 for invalid request payloads, failed logins, or policy-blocked user quotas. Never turn `404` into `503` hoping clients retry. If a downstream fails authentication, diagnose where the credential failed before mapping errors; never map every exception to 503, as doing so hides programming bugs and fuels unnecessary retries.

### 4.2. Per-feature availability considerations

If a dependency breaks heavy reporting while `GET /api/catalog` still works, return 503 **only** on the report route while keeping catalog at 200. Only mark the entire service unready if that instance can no longer satisfy core functions required by its deployment contract. If fallback methods return degraded data, document it clearly in the API contract; never return 200 with wrong/incomplete data while clients assume full results.

## 5. `Retry-After`: syntax and interpretation

`Retry-After` accepts **two formats** per RFC 9110:

~~~http
Retry-After: 30
~~~

Non-negative integer: **seconds** to delay after receiving the response. Never interpret `30` as a timestamp or milliseconds.

~~~http
Retry-After: Wed, 18 Nov 2026 14:00:00 GMT
~~~

**HTTP-date**, compared against current time; watch for client/server clock skew. The response `Date` header can help detect skew per policy. Past dates yield a wait of 0, yet still require anti-storm controls.

| Situation | Interpretation |
|---|---|
| 429 + `Retry-After: 10` | Caller hit limit; wait at least 10 seconds and reduce send rate |
| 503 + `Retry-After: 60` | Service expects ~60s unavailability; avoid early calls |
| 503 without Retry-After | Backoff+jitter with a bounded retry budget |
| 429 with Retry-After exceeding client total timeout | Do **not** retry earlier to “beat the deadline”; surface error to caller/scheduler |
| Invalid header | Ignore malformed value, apply safe backoff policy, and record telemetry |
| Many concurrent requests receive 429/503 | Coordinate key-based throttling/queuing and jitter so they do not all wake up simultaneously |

`Retry-After` is a **protocol hint, not a guarantee the next request will succeed**. With multi-dimensional quotas (IP and API key, tenant and endpoint) or ongoing overload, state may still block at retry time. Both 429 and 503 may omit this header. On overload 503s, servers may supply dynamic estimates instead of fixed schedules; clients must always bound total time and retry attempts.

## 6. Architectural roles of token buckets and load shedding

### 6.1. Rate limiter: fair quota distribution

A **token bucket** typically has:

- `capacity = B`: max accumulated tokens, enabling short bursts.
- `refillRate = r` tokens/second: replenishment rate.
- Each request consumes `cost` tokens (often 1; expensive APIs may charge more).
- Requests pass if enough tokens exist; otherwise return 429 or queue per policy. When returning 429, estimate wait until sufficient tokens replenish.

After elapsed time `Δt`:

`tokens = min(B, tokens + r * Δt)`

After accepting a request:

`tokens = tokens - cost`

Example: `B=5`, `r=1 token/second`; a client sends 6 simultaneous requests when full. The first five get tokens; the sixth gets 429. After ~1 second, at least one token refills. If using a **fixed window** of 100/minute, reset timing behaves differently; do not describe every limiter as a token bucket.

Multiple quota layers can coexist:

- **Per consumer** (API key, user, client app): ensures fairness and curbs fast callers.
- **Per tenant/plan tier**: enforces usage contracts.
- **Per route/cost**: report generation consumes more resources than health checks.
- **Per IP** for unauthenticated traffic: primary abuse defense, though unfair to NAT/proxies. Only trust IP headers from properly configured proxies; never accept arbitrary client-sent `X-Forwarded-For`.
- **Per-consumer concurrency**: prevents one caller from holding too many long connections or jobs.

Limit keys must be unambiguous, e.g., `{tenant}:{clientId}:{routeClass}`, where tenant and clientId are **server-verified**. Never trust a `tenantId` in the URL as authorization. Avoid placing thousands of users behind a single shared IP limit without balancing policies.

### 6.2. Load shedding: protecting shared resources

Load shedding rejects requests **before consuming further expensive resources** once operational thresholds trip: in-flight count, queue length, DB pool, CPU, latency, or downstream error rate. The goal is preventing total service collapse and protecting tail latency. For temporary node/service capacity shortage, return 503 when possible.

Related mechanisms with distinct purposes:

| Mechanism | Role | Note |
|---|---|---|
| Token bucket/fixed window | Caps rate/quota per consumer | When one key violates, 429 |
| Global concurrency limit/bulkhead | Prevents excess concurrent tasks from exhausting pools | If shared pool saturation triggers service-wide rejection, typically 503 |
| Bounded queue | Avoids unbounded pending requests | Shed quickly when full and emit telemetry |
| Timeout/deadline | Caps dependency wait duration | Prevents infinite resource retention |
| Circuit breaker | Halts calls to failing downstream; probes recovery | If feature cannot be served, 503 or contractual fallback |
| Retry with backoff/jitter | Overcomes transient glitches without load spikes | Use on safe requests with a budget |
| Valid caching | Cuts query load and speeds responses | Honor permissions, freshness, and invalidation |
| Readiness/load balancer | Removes unready nodes from traffic | Never use readiness as per-user quota |

Avoid creating a feedback loop: service overload emits 503 → every client retries immediately → load climbs → overload worsens. Guide clients to back off and shed/apply backpressure early.

### 6.3. Decision flow in the request pipeline

~~~mermaid
flowchart TD
    A[Receive REST request] --> B{Valid authentication?}
    B -->|No| C[401 Unauthorized]
    B -->|Yes| D{Authorized for operation?}
    D -->|No| E[403 Forbidden]
    D -->|Yes| F{Consumer out of quota?}
    F -->|Yes| G[429 Too Many Requests]
    F -->|No| H{Service has capacity?}
    H -->|No| I[503 Service Unavailable]
    H -->|Yes| J[Execute business logic]
    J --> K{Outcome}
    K -->|Success| L[2xx]
    K -->|Gateway timeout| M[504 if gateway]
    K -->|Unexpected failure| N[Appropriate 5xx]
~~~

This is a conceptual order; not every gateway must authenticate before traffic limiting. DDoS/IP layers can run before auth, while user/tenant quotas require a trusted principal. Proxy-generated 503s can even fire before requests hit the app. Document which layer emits each status so clients, logs, and dashboards stay aligned.

## 7. Java/Spring: illustrating per-client 429 rate limiting

Example uses Spring Boot 3.x, Java 17+, Spring Security 6.x. Core dependencies: `spring-boot-starter-web`, `spring-boot-starter-security`, `spring-boot-starter-oauth2-resource-server`, `spring-boot-starter-test`, `spring-security-test`. This is a **single-JVM in-memory demo** illustrating HTTP decision points, not a production multi-instance limiter.

### 7.1. Small token bucket, explicit decision

~~~java
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Service;

record QuotaDecision(boolean allowed, long retryAfterSeconds) {}

@Service
class InMemoryClientQuota {
    private static final double CAPACITY = 5.0;
    private static final double REFILL_PER_SECOND = 1.0;

    private static final class Bucket {
        double tokens = CAPACITY;
        long lastNanos = System.nanoTime();
    }

    private final ConcurrentHashMap<String, Bucket> buckets =
        new ConcurrentHashMap<>();

    QuotaDecision take(String verifiedClientKey) {
        Bucket bucket = buckets.computeIfAbsent(
            verifiedClientKey, key -> new Bucket());

        synchronized (bucket) {
            long now = System.nanoTime();
            double elapsedSeconds =
                Math.max(0L, now - bucket.lastNanos) / 1_000_000_000.0;

            bucket.tokens = Math.min(
                CAPACITY,
                bucket.tokens + elapsedSeconds * REFILL_PER_SECOND);
            bucket.lastNanos = now;

            if (bucket.tokens >= 1.0) {
                bucket.tokens -= 1.0;
                return new QuotaDecision(true, 0);
            }

            double missing = 1.0 - bucket.tokens;
            long waitSeconds = Math.max(
                1L, (long) Math.ceil(missing / REFILL_PER_SECOND));
            return new QuotaDecision(false, waitSeconds);
        }
    }
}
~~~

`synchronized(bucket)` keeps token checking/deduction **atomic within one JVM**. `System.nanoTime()` measures elapsed intervals monotonically, immune to wall-clock adjustments. With capacity 5 and 1 token/second refill, a client bursts 5 then sees 429 until refilled. `retryAfterSeconds` is an estimate for the current bucket, not a reservation for the next call.

**Limitations to address before production:**

- The map never evicts keys, allowing unbounded memory growth if attackers forge many identities/IPs; add TTL/eviction, key caps, or offload to a quota store.
- Multiple instances create **one bucket per instance**, multiplying quotas; use an API gateway or shared store (e.g., Redis with atomic Lua scripts) for cluster-wide consistency.
- Restarts reset buckets; contractual plan quotas need durable distributed storage.
- Key by verified client/user/tenant/route; watch pre- vs. post-auth ordering and store-disconnection fallback policies.
- Returning 429 must prevent calling expensive services **after rejection**; enforce idempotency and avoid writes when blocked.

### 7.2. Controller enforcing quota after authentication

Example Resource Server API validating tokens, issuer/audience, and `orders.read` scope. The controller reads `Jwt` from Spring Security rather than trusting a body-supplied `clientId`:

~~~java
import java.util.List;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

record OrderView(String id) {}

interface OrderReader {
    List<OrderView> forAuthenticatedSubject(String issuer, String subject);
}

@RestController
class OrderController {
    private final InMemoryClientQuota quota;
    private final OrderReader orders;

    OrderController(InMemoryClientQuota quota, OrderReader orders) {
        this.quota = quota;
        this.orders = orders;
    }

    @GetMapping("/api/orders")
    List<OrderView> myOrders(@AuthenticationPrincipal Jwt jwt) {
        // jwt must have had signature, iss, aud, exp checked by JwtDecoder.
        String verifiedKey =
            jwt.getIssuer() + "|" + jwt.getSubject();

        QuotaDecision decision = quota.take(verifiedKey);
        if (!decision.allowed()) {
            throw new ClientQuotaExceeded(decision.retryAfterSeconds());
        }

        // Real services must also check tenant, owner, and data permissions.
        return orders.forAuthenticatedSubject(
            jwt.getIssuer().toString(), jwt.getSubject());
    }
}
~~~

`issuer + subject` is only an **illustrative quota key**. If one `sub` spans multiple OAuth apps, include the verified client/application identity; for tenant quotas, resolve tenant and membership server-side. Never let clients evade limits by changing `X-Client-Id`. For public endpoints, IP quotas require trusted proxy configuration; never blindly read `X-Forwarded-For` from the Internet.

Illustrative security rules:

~~~java
@Bean
SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
    return http
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(s ->
            s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth ->
            oauth.jwt(Customizer.withDefaults()))
        .build();
}
~~~

Include the required Spring Security imports; real Resource Server configurations must validate both issuer **and API audience**, rather than accepting every JWT from the issuer. Disabling CSRF here suits stateless Bearer-header APIs only; cookie-based web sessions need dedicated CSRF protection. Blocking with 429 never replaces authentication, object authorization, or tenant checks.

### 7.3. Exception handler returning Problem Details and Retry-After

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

final class ClientQuotaExceeded extends RuntimeException {
    private final long waitSeconds;

    ClientQuotaExceeded(long waitSeconds) {
        this.waitSeconds = Math.max(1L, waitSeconds);
    }

    long waitSeconds() {
        return waitSeconds;
    }
}

final class ServiceBusyException extends RuntimeException {}

@RestControllerAdvice
class ApiErrorHandler {
    @ExceptionHandler(ClientQuotaExceeded.class)
    ResponseEntity<ProblemDetail> onQuota(ClientQuotaExceeded error) {
        ProblemDetail body = ProblemDetail.forStatusAndDetail(
            HttpStatus.TOO_MANY_REQUESTS,
            "API rate limit temporarily exhausted.");
        body.setTitle("Too Many Requests");
        body.setProperty("code", "CLIENT_RATE_LIMITED");

        return ResponseEntity.status(HttpStatus.TOO_MANY_REQUESTS)
            .header(HttpHeaders.RETRY_AFTER,
                Long.toString(error.waitSeconds()))
            .cacheControl(CacheControl.noStore())
            .body(body);
    }

    @ExceptionHandler(ServiceBusyException.class)
    ResponseEntity<ProblemDetail> onOverload(ServiceBusyException error) {
        ProblemDetail body = ProblemDetail.forStatusAndDetail(
            HttpStatus.SERVICE_UNAVAILABLE,
            "Service is busy, please try again later.");
        body.setTitle("Service Unavailable");
        body.setProperty("code", "SERVICE_OVERLOADED");

        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
            // Cannot accurately estimate recovery time:
            // do not invent a fake Retry-After.
            .cacheControl(CacheControl.noStore())
            .body(body);
    }
}
~~~

`ProblemDetail` generates `application/problem+json` via Spring Framework support; `code` fields are API-specific extensions. This handler catches **two dedicated exceptions**, avoiding `@ExceptionHandler(Exception.class)` mapping everything to 503. Application handlers cover app-level errors; gateway-generated 503s may need matching body/header configuration at the gateway.

### 7.4. Shared load shedding returning 503

Per-instance **concurrency limit for heavy tasks**:

~~~java
import java.util.concurrent.Semaphore;
import java.util.function.Supplier;
import org.springframework.stereotype.Component;

@Component
class HeavyWorkBulkhead {
    // Maximum 20 concurrent heavy tasks per instance.
    private final Semaphore slots = new Semaphore(20, true);

    <T> T execute(Supplier<T> operation) {
        if (!slots.tryAcquire()) {
            // Node's shared capacity is full, unlike per-client quota.
            throw new ServiceBusyException();
        }

        try {
            return operation.get();
        } finally {
            slots.release();
        }
    }
}
~~~

In an endpoint:

~~~java
@GetMapping("/api/reports/{reportId}")
ReportView report(@PathVariable UUID reportId) {
    return bulkhead.execute(() -> reportService.generate(reportId));
}
~~~

This controller method belongs in a `@RestController` with injected `bulkhead` and `reportService`; `ReportView` and `generate` are application domain contracts. **Semaphore** rejects excess requests before invoking heavy logic and always releases in `finally`. It does not establish cluster-wide slots. A **per-client** concurrency limit under published policy might return 429; here the node's shared slots are exhausted, so it returns 503.

For asynchronous long-running jobs, prefer returning **202 Accepted** once the job is **durably queued** with a tracking URL, or 503 if it cannot be accepted; never return 202 simply hoping work runs later when nothing has been persisted. Enforce quota and idempotency right at enqueue time for long jobs.

## 8. Java client: understanding Retry-After, backoff, and deadlines

### 8.1. Conditions to check before retrying

Never retry solely because you saw 429 or 503. Clients should verify:

1. **Is the operation safe to resend?** `GET`/`HEAD` are safe per HTTP contract; `PUT`/`DELETE` have idempotent semantics yet still warrant verifying system behavior. `POST`/`PATCH` risk duplicate side effects and should only retry when the API supports idempotency keys or verified deduplication.
2. **Is retry budget left?** Cap retry counts, total timeout, wait durations, and extra requests. Never retry infinitely.
3. **Is `Retry-After` present?** Parse seconds or HTTP-date; if longer than remaining time, stop and report/schedule later instead of calling early.
4. **Can transient errors be separated from errors requiring request fixes?** 401/403/400 are rarely fixed by backoff. 429 slows down per principal/key quota; 503 needs backoff with jitter and optional failover.
5. **Are multiple requests running concurrently?** One client should coordinate rate limits internally; multiple clients retrying 503 need jitter to prevent thundering herds.

Java 17 `HttpClient` can read headers; the helper below parses both `Retry-After` forms:

~~~java
import java.net.http.HttpResponse;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Optional;

class RetryAdvice {
    static Optional<Duration> retryAfter(
        HttpResponse<?> response, Instant receivedAt
    ) {
        Optional<String> raw = response.headers()
            .firstValue("Retry-After");

        if (raw.isEmpty()) {
            return Optional.empty();
        }

        String value = raw.get().trim();

        try {
            long seconds = Long.parseLong(value);
            if (seconds >= 0) {
                return Optional.of(Duration.ofSeconds(seconds));
            }
        } catch (NumberFormatException ignored) {
            // Might be an HTTP-date.
        }

        try {
            Instant target = ZonedDateTime.parse(
                value, DateTimeFormatter.RFC_1123_DATE_TIME)
                .toInstant();
            Duration remaining = Duration.between(receivedAt, target);
            return Optional.of(
                remaining.isNegative() ? Duration.ZERO : remaining);
        } catch (DateTimeParseException ignored) {
            return Optional.empty();
        }
    }
}
~~~

Pass `Instant` captured at **response receipt**. In environments with notable clock drift, inspect the response `Date` header and trust limits per design. HTTP headers can be oversized or malformed; fall back safely on parse failures instead of throwing exceptions that break retry handling. `Optional.empty()` means no valid advice was provided—**not** permission to retry immediately.

### 8.2. Backoff with jitter and total budget

Without `Retry-After`, apply exponential backoff with jitter:

`upperBound = min(maxDelay, baseDelay * 2^attempt)`

`delay = random(0, upperBound)`

With `baseDelay=500ms` and `maxDelay=10s`, retry waits draw randomly from `[0, 0.5s]`, `[0, 1s]`, `[0, 2s]`, etc., spreading out retries across clients. For 429/503 responses carrying `Retry-After`, never let randomization produce a delay **shorter** than the server's instruction; add small positive jitter **after** the minimum mark if deadline allows.

Algorithmic retry loop illustration:

~~~text
deadline = operation budget expiration timestamp
attempt = 0

while attempt < maxAttempts:
    response = callWithPerAttemptTimeout()
    if response succeeded:
        return response
    if status not retryable or request unsafe:
        return/raise error

    minDelay = valid Retry-After if present; otherwise backoff+jitter
    if minDelay exceeds time remaining before deadline:
        return/raise error with scheduling advice
    wait minDelay (optionally plus jitter after minimum)
    attempt += 1

return/raise budget-exhausted error
~~~

This is pseudocode—do not use unbounded `Thread.sleep` inside servlet threads. In reactive/async systems use async schedulers; in batch jobs persist retry schedules in a queue. Request timeouts, downstream timeouts, and overall deadlines must **align** so requests never outlive business budgets.

### 8.3. POST retries and Idempotency-Key

A payment/order creation POST may already have been processed on the server before the connection dropped. Immediate blind resending can create duplicates. When the API supports `Idempotency-Key`:

~~~http
POST /api/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer example-access-token
Content-Type: application/json
Idempotency-Key: order-create-7c8e

{"sku":"JAVA-BOOK","quantity":1}
~~~

The server must store the key **bound to caller/tenant, endpoint, and body fingerprint**, distinguish identical retries from key reuse with a different payload, and return consistent results per contract. Clients **keep the same key** when retrying the same operation. A 429 returned **before** business execution caused no side effects, whereas an ambiguous timeout or intermediate proxy failure leaves the outcome uncertain. Only retry POST/PATCH under a verified idempotency contract. Quota and idempotency ordering must also be explicitly defined: whether replayed requests consume quota is a contractual choice that must stay consistent.

## 9. Operations: measuring 429 and 503 separately

A dashboard showing only “4xx/5xx” rates will never explain why users are disrupted. Track at minimum:

| Signal | 429 | 503 |
|---|---|---|
| Error rate by route, status, and emitting layer (gateway/app) | Yes | Yes |
| **Hashed/anonymized** quota key or client/tenant/plan class | Essential to spot noisy neighbors and misconfigurations | Useful to gauge blast radius |
| Remaining tokens, refill, quota type, burst | Core | Not the default cause |
| In-flight requests, queue depth, pool utilization | Can contribute | Core |
| p95/p99 latency, timeouts, connection errors | Watch secondary effects | Core |
| Retry attempts/successes, wait times, exhausted budgets | Catches clients retrying too fast | Catches retry storms and recovery behavior |
| Dependency health, circuit breaker state, DB pool | Doesn't explain normal 429s | Core |
| Shed requests, errors by instance/region | By quota key if applicable | Core |
| Time to recover and `Retry-After` effectiveness | Shows if clients respect limits | Shows recovery after overload/maintenance |

Never put raw user IDs, access tokens, or full IPs into metric labels: high cardinality and data-leak risk. Use tenant/plan tiers or hashed identifiers in access-controlled trace logs; keep metric dimensions cardinality-bounded. Log `requestId`, route template, status, reason (`rate_limit_exceeded`/`overloaded`), emitting layer, policy ID, and duration.

**429 alerts:** a surge from one client may be a scraper, retry loop, or broken integration. If all clients hit 429 right after a limit change, suspect a bad deploy or shared-key misconfiguration—do not just blame consumers.

**503 alerts:** many affected clients, rising tail latency, saturated pools/queues, failing health checks. Mitigate by shedding load, scaling capacity, enabling caches, shedding at the gateway, shifting traffic, or rolling back depending on root cause. Never “fix” 503 by raising timeouts indefinitely: long-waiting requests hold resources and slow recovery.

### 9.1. Fail-open/fail-closed policy when the limiter breaks

If the Redis quota store disconnects, choose intentionally: temporarily allow (fail-open) to preserve availability on low-risk endpoints, or reject (fail-closed) on high-cost or strict anti-abuse flows. This decision impacts fairness, cost, and safety, and must be documented and monitored. When unable to serve because the quota subsystem itself suffered an infrastructure failure, **503 is more honest than 429**, as there is no evidence the consumer exceeded quota.

### 9.2. Error caching and downstream pressure

Per RFC 6585, 429 must not be stored in HTTP caches. For 503, `Cache-Control: no-store` is a prudent default for responses reflecting transient health, preventing CDNs from serving stale errors after recovery. If edge negative caching for 5xx is configured, enforce short controlled TTLs and active invalidation. User/tenant-specific data must never enter shared caches even when headers aid retries.

You may serve **valid** cached data on public read endpoints or return “stale” results per an explicit contract during upstream failures, but never serve stale data for payments, access permissions, or strongly consistent inventory. When doing so, document freshness/semantics in the response.

## 10. HTTP/Spring testing and load testing

### 10.1. Bucket unit tests

With a `capacity=5, refill=1/s` bucket, cover at least:

1. Five consecutive `take(clientA)` calls succeed; the sixth is rejected with a positive wait time.
2. `clientB` still has quota while A is blocked.
3. Advancing the simulated clock by one second gives A a new token.
4. Concurrent threads hitting the same key never exceed capacity.
5. Long idle periods never refill the bucket past capacity.
6. Different tenant/client keys remain isolated; untrusted input cannot pick arbitrary keys.

The in-memory sample in Section 7 calls `System.nanoTime()`, fine for explaining the algorithm; for **deterministic** time tests, inject the monotonic clock dependency and simulate elapsed time instead of `Thread.sleep`. For distributed limiters, add integration tests across multiple instances and real Redis to verify atomic cross-instance limits.

### 10.2. MockMvc for 429 responses

Assuming `OrderController`, `ApiErrorHandler`, and `SecurityFilterChain` are loaded in the test context, mock `InMemoryClientQuota` and `OrderReader` to test HTTP responses without wall-clock dependence. Spring Boot 3.x example using `@MockBean` (newer stacks may use `@MockitoBean`):

~~~java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.when;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class QuotaHttpTest {
    @Autowired MockMvc mvc;
    @MockBean InMemoryClientQuota quota;
    @MockBean OrderReader orders;

    @Test
    void quotaExceededReturns429AndRetryAfter() throws Exception {
        when(quota.take(anyString()))
            .thenReturn(new QuotaDecision(false, 3));

        mvc.perform(get("/api/orders")
                .with(jwt()
                    .jwt(j -> j.issuer("https://login.example.test")
                               .subject("user-42"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders.read"))))
            .andExpect(status().isTooManyRequests())
            .andExpect(header().string("Retry-After", "3"))
            .andExpect(header().string("Cache-Control",
                org.hamcrest.Matchers.containsString("no-store")))
            .andExpect(jsonPath("$.code")
                .value("CLIENT_RATE_LIMITED"));
    }
}
~~~

This tests **quota → HTTP mapping** and loaded Spring rules, not real JWT signature, issuer/audience, or expiration checks; `jwt()` constructs a mock principal. Add Resource Server integration tests with tokens signed by test keys/JWKS, wrong `aud`, missing scopes, and expired tokens. Ensure invalid requests fail with 401/403 before consuming verified user quota if that is your API contract.

### 10.3. Testing 503 independently of quota

Create a test route guarded by a single-slot `HeavyWorkBulkhead`. Hold one task inside via a latch, send a second request from a **different client with full quota**, and verify:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store

{"status":503,"code":"SERVICE_OVERLOADED"}
~~~

Do not require `Retry-After` if the server has no recovery estimate. After releasing the slot, new requests succeed, and permits do not leak when business code throws exceptions. Tests for **planned maintenance** 503s can assert a scheduled `Retry-After`; verify both value/format and status.

### 10.4. Integration test matrix

| Scenario | HTTP expectation | Additional checks |
|---|---|---|
| Client A exceeds quota, B has quota | A: 429; B: 2xx | Quota keys isolated; valid Retry-After |
| Client A out of quota, API healthy | A: 429 | Not confused with 503 |
| Shared CPU/queue saturated, B has quota | 503 for shed requests | No out-of-order quota deduction violating contract |
| Maintenance mode | 503; Retry-After if schedule known | Writes rejected, not mistakenly 200 |
| Expired token / missing scope | 401 / 403 | Never masked with 429/503 |
| Gateway receives invalid upstream response | 502 | Right error-emitting layer |
| Gateway times out waiting for upstream | 504 | Correlation ID and timeout budget respected |
| Concurrent burst across multiple instances | 429 at shared cap | Atomic quota store, not per-node multiplication |
| `Retry-After` seconds or HTTP-date | Client computes valid delay | Never confuses seconds for ms |
| `Retry-After` exceeds deadline | Client does not retry early | Surfaces error or reschedules |
| Mass 503 across many clients | Retries are jittered | No thundering herd |
| POST after ambiguous timeout | No duplicate order/payment | Server enforces idempotency on retry |
| 429/503 behind a CDN | Headers/body/status not mis-cached | 429 never stored; 503 per policy |
| Quota store disconnected | Clear fail-open/closed behavior | Store error not mislabeled as “client over quota” |
| Overload ends, slots free up | 2xx | Bulkhead leaked no permits |
| Different users/tenants on same Origin | Isolated policies | No cross-tenant quota or data leaks |

### 10.5. Controlled load testing

Run in staging or isolated environments with explicit stop thresholds:

- **Quota scenario:** ramp Client A past threshold while keeping B below; verify 429 for A, 2xx for B, burst/refill accuracy, and zero side effects on 429.
- **Overload scenario:** set a small slot limit and run slow tasks to raise concurrency; verify fast 503s, bounded tail latency, and clean recovery once load subsides.
- **Retry storm scenario:** with and without `Retry-After`, simulate hundreds of clients hitting 503; compare retry QPS with jitter vs. synchronized retries.
- **Dependency scenario:** simulate slow/down DB and open circuit breakers; confirm only dependent routes degrade where architecture allows, and gateway 502/504 remain distinct from 503.
- **Failover scenario:** drain an instance, verify readiness/LB traffic shifting, and confirm in-flight requests produce no duplicate side effects.

Abort load tests immediately if real data is impacted or safety bounds are breached. Never execute real billable side effects just to test HTTP status headers.

## 11. Practice exercises

### Exercise 1: choosing statuses and client reactions

For each case, pick 429, 503, 502, 504, 401, or 403 and explain:

1. User A exhausts 10 CSV exports per hour; User B exports normally.
2. Cluster has 0 processing slots left; several users still have unused quota.
3. API Gateway receives no response from `payment-service` within 3 seconds.
4. Gateway receives an invalid HTTP response from an upstream.
5. A's token has expired.
6. Valid token lacks the `reports.read` scope.

**Hints:** 1→429, 2→503, 3→504, 4→502, 5→401, 6→403. For object/tenant-scoped endpoints, also check ownership; 404 may hide unauthorized resources per contract.

### Exercise 2: token bucket math

A client has bucket `B=4`, refill `r=2 tokens/second`, cost 1 per request. At `t=0` the bucket is full and the client sends 5 immediate requests. At `t=0.5s`, it sends 2 more requests. Determine which requests pass, which get 429, and minimum wait times where needed.

**Hints:** At `t=0`, the first four pass and the fifth gets 429. By `t=0.5s`, ~1 token has refilled, so only one of the two passes; the remaining one must wait ~0.5s for the next token. Assumes no competing requests touch the bucket.

### Exercise 3: fixing a retry storm

A Java client currently handles both 429 and 503 with `while (true) { request(); }` and retries every POST without `Idempotency-Key`. Write new pseudocode supporting seconds/HTTP-date `Retry-After`, exponential backoff+jitter, `maxAttempts`, overall deadline, per-method retry rules, and real server-side idempotency.

**Success criteria:** Never retries before `Retry-After`; never retries infinitely; never repeats side-effecting POSTs without guarantees; stops when `Retry-After` exceeds deadline.

### Exercise 4: separating limiters from bulkheads in Spring

Using the two Java examples above, design `GET /api/reports/{id}` with a 30 requests/minute per-tenant quota and 8 shared heavy execution slots. Specify evaluation order for membership, quota, slots, and report permissions. Write tests for two tenants: A over quota while B is under quota; B within quota while all 8 shared slots are busy.

**Success criteria:** A gets 429 for quota; B gets 503 when shared slots are full; rejected requests produce no side effects; tenant/owner checks remain mandatory.

### Exercise 5: response design and observability

A system lumps all errors into `http_errors_total` and returns `{"message":"Try again"}` for both 429 and 503. Design distinct `application/problem+json` bodies, `requestId`, appropriate `Retry-After`, and dashboard metrics/trace attributes. Propose one alert for misconfigured quotas (every client gets 429) and one for overload (503 spikes alongside queue depth/p99 latency).

**Success criteria:** Root cause, status, policy, and emitting layer are independently measurable; access tokens are never logged and unbounded user IDs are never metric labels.

### Exercise 6: protecting correctness on order-creation retries

A client calls `POST /api/orders`; the server processes it, but the response is lost. The client times out, then sees 503 on retry. Design a flow using `Idempotency-Key` so the client can safely continue the same operation without creating duplicate orders. State how replayed requests affect quota, whether keys bind to tenant/caller, and what error to return if the same key is sent with a different payload.

**Success criteria:** Distinguishes “no response received” from “server did not process”; keeps key stable across all retries; verifies replay on server; never relies solely on 429/503 status codes to prevent duplicate side effects.

## 12. Self-check questions

1. **Does 429 mean the server is broken?** No. Usually the caller exceeded quota; the server can keep serving other clients normally.
2. **Does 503 mean the user called the API too much?** No. 503 indicates the service is temporarily unable to serve valid requests due to overload or maintenance.
3. **Can both 429 and 503 carry Retry-After?** Yes, and it may be absent in either; clients must support both delay-seconds and HTTP-date.
4. **Is `Retry-After: 60` 60 ms or 60 seconds?** 60 seconds.
5. **If Retry-After exceeds the deadline, should the client retry early?** No. Stop, hand off to a scheduler, or report back to the caller.
6. **How does 504 differ from 503?** 504 means a gateway/proxy timed out waiting on upstream; 503 means the service is temporarily unavailable.
7. **Why do we need jitter?** To keep multiple clients from waking up and retrying at the exact same instant.
8. **What else is needed to retry a POST?** A verified server-side idempotency contract or deduplication mechanism; only resend the identical request and key when safe.
9. **Is a token bucket inside each pod enough for a global limit?** No. Shared quotas require an atomic distributed limiter/store or consistent gateway enforcement.
10. **Do 429/503 replace authorization checks?** No. Authentication, scopes, tenants, and resource permissions must still be enforced along a trusted pipeline.

## 13. Standards and checklist

References:

- **RFC 6585, Section 4 — 429 Too Many Requests:** https://www.rfc-editor.org/rfc/rfc6585#section-4
- **RFC 9110, Section 10.2.3 — Retry-After:** https://www.rfc-editor.org/rfc/rfc9110#section-10.2.3
- **RFC 9110, Section 15.6.4 — 503 Service Unavailable:** https://www.rfc-editor.org/rfc/rfc9110#section-15.6.4
- **RFC 9110, Sections 15.6.3/15.6.5 — 502 Bad Gateway and 504 Gateway Timeout:** https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs:** https://www.rfc-editor.org/rfc/rfc9457
- **RFC 9111 — HTTP Caching:** https://www.rfc-editor.org/rfc/rfc9111
- **Spring Security Reference — OAuth 2.0 Resource Server:** https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html
- **Spring Framework Reference — Error Responses/ProblemDetail:** https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html

Checklist when designing an endpoint with rate limiting and resilience:

- Are **quota keys**, windows/refill, bursts, request costs, and client/tenant/route policies defined?
- Are **429 (caller quota)**, **503 (temporary capacity shortage)**, and gateway **502/504** clearly separated?
- Is valid `Retry-After` returned when recoverable timing can be estimated, without fabricating fake delays?
- Do clients apply backoff+jitter, overall deadlines, bounded retries, and idempotency for POST/PATCH?
- Does the shared limiter handle cross-instance concurrency and quota-store failures per policy?
- Does the API still verify access tokens, scopes, and tenant/ownership, with zero side effects on rejected requests?
- Do metrics/logs/traces separate quota, overload, gateway, and dependency errors without leaking secrets?
- Are error responses protected from invalid CDN caching, with 429 obeying RFC 6585 non-cacheability?
- Have you tested **one client exceeding quota while service is healthy** and **service overloaded for clients still within quota**?

**Key takeaway:** **429 describes caller usage limits**, while **503 describes temporary system serving capacity**. HTTP statuses, `Retry-After`, retry policies, idempotency, and operational signals must all reflect the true root cause so REST APIs remain both fair and resilient.
