# 429, Retry-After, and contractual rate-limit metadata

## 1. From too many requests to a traffic-throttling contract

Suppose a retail application has a Java data-sync client and a frontend calling a REST API. When a client sends too many requests in a time window, the API can return **429 Too Many Requests**. If the client immediately retries in bulk, both the API and its dependencies can overload further. If the server returns only a vague JSON error, the client does not know how long to wait.

**Rate limiting** controls API usage against one or more budgets: request count, payload volume, compute cost, concurrent tasks, or plan capacity. Yet limits only work well for integrated systems when **server and client share a clear HTTP contract** covering:

- Which conditions trigger 429 and how quota scope is calculated.
- When the client may retry: **Retry-After** and/or quota metadata.
- Which headers are published, their units, and their meanings.
- Behavior for **429, 503, 409, timeouts, idempotency**, and requests with side effects.
- How backoff, authorization, observability, and concurrent load testing work.

In the **INTEGRATION_API_REST** module, these choices tie directly to resources/URIs, HTTP methods/statuses, caching, OpenAPI, authentication, authorization, data contracts, and Java/Spring clients.

> **Principle:** 429 is a response **rejecting the current request due to a usage limit**, not a promise that the next attempt will succeed. **Retry-After is a wait-time guide**, while permission to retry write operations must be governed separately by idempotency.

### 1.1. HTTP example of quota rejection

~~~http
GET /api/orders?limit=20 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json

HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 30
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/rate-limited",
  "title": "Too Many Requests",
  "status": 429,
  "detail": "Request quota exceeded; retry later.",
  "code": "RATE_LIMITED"
}
~~~

The JSON uses **Problem Details (RFC 9457)**. Members **type, title, status, detail** carry standard semantics; **code** is a custom extension. Not every API with 429 must return Problem Details, but an API should choose one consistent public error schema. **Never** expose access tokens, another customer's total quota, internal keys, or stack traces in the response.

In this example, **Retry-After: 30** means the client should wait **at least roughly 30 seconds after receiving the response** before retrying under the applicable policy. This value **grants no right** to access the resource, does not cancel prior requests, and does not guarantee a quota slot will be open.

## 2. When to return 429, and when not to?

| Situation | Appropriate HTTP status | Distinguishing point |
|---|---|---|
| Principal/tenant exceeds API request limit | **429 Too Many Requests** | Client is throttled by quota |
| Entire service is temporarily overloaded or in maintenance | **503 Service Unavailable** | Reflects serving capacity, not necessarily individual quota |
| Gateway times out waiting for upstream | **504 Gateway Timeout** | Upstream processing state is uncertain |
| Client missing/invalid bearer token | **401 Unauthorized** | Needs authentication; do not turn into arbitrary 429 |
| Valid token lacking operation permission | **403 Forbidden** | Authorization failure, not exhausted quota |
| Invalid payload/JSON format | **400 Bad Request** | Client must fix input |
| Same Idempotency-Key with different payload | **409 Conflict** | Conflicting business intent; retrying will not fix it |
| If-Match precondition fails | **412 Precondition Failed** | Resource state has changed |
| Client sends too many bytes in one body | **413 Content Too Large** | Payload size limit, not necessarily request-count quota |
| Unclassified internal backend error | **500 Internal Server Error** | Do not mask bugs as 429 |

**429 is not synonymous with “every retryable error.”** Servers use 429 when enforcing rate/volume limits per user or client. A system can also return 503 on global overload with a `Retry-After` if recovery time can be estimated; document the boundary clearly in the contract.

**Do not guess from status alone whether a POST committed.** A request rejected early at the rate limiter before business execution differs from a timeout **after the server created an order**. With multiple gateways, proxies, or network retries, clients should rely on **idempotency/operation status** contracts to determine a request's effect.

### 2.1. Layers that emit 429

~~~text
Java client / Browser
        |
     CDN / WAF       (may limit by IP, bot score)
        |
    API Gateway      (API key, tenant, plan, route)
        |
   Spring Security   (JWT, scope, tenant)
        |
    Application      (business/cost quota)
        |
   Database/Redis    (counters, token bucket, ledger)
~~~

One request may face **multiple policies**. A “100 requests/minute” gateway limit does not guarantee the database has free connections right now. Avoid letting the gateway and application emit **conflicting metadata** or silently turn 429 into 500. Specify clearly which layer emits quota headers, which coordinates `Retry-After`, and the shared error schema.

## 3. Retry-After: syntax, interpretation, and limits

Per HTTP Semantics **RFC 9110**, `Retry-After` has two valid formats:

~~~http
Retry-After: 120
Retry-After: Wed, 21 Oct 2015 07:28:00 GMT
~~~

- **delay-seconds:** a **non-negative** decimal integer in seconds. `Retry-After: 1.5`, `-1`, or `120ms` are invalid here.
- **HTTP-date:** a specific point in time formatted as an HTTP date. Clients must compare against an appropriate clock, accounting for clock skew and network latency.
- **Missing/malformed values:** clients must not hang forever or crash on broken headers; apply bounded backoff or stop if the request is unsafe to retry.
- **Upper bound:** servers may send a very large second count or distant future date; clients must enforce a **max retry delay** and total deadline per product rules.

In a **429**, the header advises how long to wait before retrying the request; in a **503**, it indicates how long the server expects to remain unavailable. `Retry-After` is also defined for 3xx redirects; never interpret every occurrence as “quota exhausted.”

### 3.1. Timing pitfalls

Consider two responses expressing timing:

~~~http
HTTP/1.1 429 Too Many Requests
Date: Wed, 18 Nov 2026 10:00:00 GMT
Retry-After: 45
~~~

~~~http
HTTP/1.1 429 Too Many Requests
Date: Wed, 18 Nov 2026 10:00:00 GMT
Retry-After: Wed, 18 Nov 2026 10:00:45 GMT
~~~

Both express the intent “wait roughly 45 seconds,” yet they are **not identical when a client has a skewed clock or receives the response late**. When an API can choose, delay-seconds is usually simpler to implement; if using HTTP-date, clients should parse standard HTTP dates, enforce time caps, and mitigate large clock skew.

**Do not assume Retry-After is when every quota resets.** A user can hit **per-second**, **per-minute**, and **per-day** limits, or concurrency limits. When multiple constraints apply, metadata should identify the policy/bottleneck per contract; clients cannot deduce it from a single `Retry-After`.

### 3.2. Precedence between Retry-After and quota metadata

If a response contains both `Retry-After` and quota metadata, **clients should treat `Retry-After` as the direct wait guidance**, subject to their own deadline and retry budget. Remaining metadata helps pace future requests, though quota can still shift due to load, plan changes, or other clients sharing the budget.

For example, `remaining=20` **is not a guarantee** that the next 20 requests will succeed: quotas may be shared across concurrent tasks, multiple routes, or gateways; policies may also constrain concurrency, total bytes, or cost points.

## 4. Quota metadata: interoperable only when syntax is explicitly defined

In practice, many header styles convey limit state. An API must publish **header names, units, windows, reset semantics, partition keys, and validity periods**. You cannot simply write “returns RateLimit headers” and leave SDKs to guess.

### 4.1. Common X-RateLimit-* headers are provider conventions

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 7
X-RateLimit-Reset: 1795000000
Cache-Control: private
~~~

**This is a proprietary convention example**, *assuming* `X-RateLimit-Limit` is 100 window requests, `X-RateLimit-Remaining` is requests left, and `X-RateLimit-Reset` is a **Unix timestamp in seconds**. Another provider might define Reset as **seconds remaining**, an HTTP-date, or milliseconds; **never guess from the header name**. `X-RateLimit-*` fields do not constitute a uniform standard that SDKs can parse arbitrarily across partners.

If an API defines custom headers, publish exact details:

| Attribute | Concrete contract example |
|---|---|
| Applicable policy | `orders.read` per tenant and API client |
| Window | 100 requests per 60 seconds, fixed window |
| Limit | 100 request units |
| Remaining | Units remaining after the processed request |
| Reset | UTC Unix epoch seconds, **not milliseconds** |
| Counting unit | 1 GET = 1 quota unit; POST may differ |
| Other policies | Additional daily quota, concurrency, cost-based caps |
| Multiple layers | Metadata emitted by gateway; app does not overwrite |

### 4.2. RateLimit-Policy and RateLimit in the IETF standardization track

IETF HTTPAPI is developing **RateLimit-Policy** and **RateLimit** to standardize quota advertising. **The 2026 Internet-Draft should not yet be treated as a finalized RFC contract**; implementers must pin versions, track spec updates, and test client compatibility.

Example syntax **from the Internet-Draft**:

~~~http
RateLimit-Policy: "perminute";q=100;w=60
RateLimit: "perminute";r=0;t=25
Retry-After: 25
~~~

In the reference syntax: **q=100** is the policy's quota units over **w=60** seconds; **r=0** is remaining quota and **t=25** is the remaining validity duration advertised for the policy. These parameters are **Structured Fields**, not ad-hoc CSV; production systems should use a spec-compliant parser rather than naive string splitting.

Real policies may involve multiple windows or units other than **request count** (e.g., bytes, cost, in-flight). Quota values are **coordination hints**, not replacements for 429/503, authentication/authorization, or SLA guarantees. When a response also includes `Retry-After`, applications should prioritize the appropriate wait signal and not assume `t` always equals `Retry-After` on every API.

**References:** [RFC 9110 – Retry-After](https://www.rfc-editor.org/rfc/rfc9110#section-10.2.3), [RFC 6585 – 429](https://www.rfc-editor.org/rfc/rfc6585#section-4), [RFC 9457 – Problem Details](https://www.rfc-editor.org/rfc/rfc9457), and [IETF HTTPAPI RateLimit Internet-Draft](https://datatracker.ietf.org/doc/draft-ietf-httpapi-ratelimit-headers/). Product header/quota names must follow **the deployed contract**, rather than assuming all APIs are uniform.

## 5. Designing quotas: algorithms, partitioning, and control points

A **rate limit policy** should answer: *Who* is limited, *which operations* consume quota, what the *unit* is, how the *window/reset* works, and *who* enforces it.

### 5.1. Common algorithms

| Algorithm | How it works | Pros / risks |
|---|---|---|
| **Fixed window counter** | Counts requests in each fixed time slice | Easy to build; can allow bursts nearly **twice the limit** across window edges |
| **Sliding window log/counter** | Window shifts with time; exact log or weighted approximation | Smoother than fixed window, but costs storage/compute or introduces approximation error |
| **Token bucket** | Bucket with max capacity; tokens refill at a rate and requests spend tokens | Supports short bursts and long-term rate; requires atomic refill/consume |
| **Leaky bucket / paced queue** | Smooths outflow at a predetermined pace | Useful for load smoothing; long queues add latency and may need rejection |
| **Concurrency limiter** | Caps simultaneously executing requests | Protects busy resources; not equivalent to N requests/minute |
| **Cost-based quota** | Each request spends different points | Reflects heavy queries; must define/cap costs to prevent abuse |

Example **token bucket** with capacity **10**, refill **1 token/second**: a simple GET uses 1 token, while a heavy search uses 3 tokens. A burst of 10 quick GETs succeeds, then the 11th receives 429 until refilled. **Retry-After** can reflect the time needed to accumulate enough tokens for that request—not just time until the first token appears if the call costs 3.

A fixed window of 100 requests/minute allows 100 requests at second 59 and 100 requests at second 60. This **does not necessarily violate the fixed-window policy**, yet can overwhelm backend capacity. Thus plan quotas and **overload protection** (concurrency/circuit breaker/bounded queues) should operate as complementary layers.

### 5.2. Partitioning by identity, tenant, API key, and route

~~~text
request
  -> authenticate caller / validate API key
  -> identify tenant and entitlement
  -> select route + cost + applicable policies
  -> atomically reserve quota
  -> authorize object / validate input / execute business
  -> emit consistent HTTP status and rate metadata
~~~

**Policy scopes** can work together:

- 100 requests/minute per **API key** to protect integrations.
- 1,000 requests/minute per **tenant** to ensure fairness when multiple keys belong to one company.
- 10 requests/second per **user** on CPU-heavy search endpoints.
- 5 concurrent requests for **export/report**; separating concurrency from rate.
- **Daily budget** for expensive operations, separate from short-term limits.

If a request must pass **all** limits, policy must specify which quotas are charged if another policy rejects. With multiple buckets, check/reserve consistently to avoid **partial quota deductions** from cross-node races. Distributed enforcement commonly uses Redis/atomic scripts, a gateway with a shared quota store, or a dedicated quota service depending on load and risk.

**Do not limit solely by IP** for authenticated APIs: many legitimate users behind NAT share one limit while bots rotate IPs. IP can serve as an anti-abuse layer, provided you resolve the **true client address through a trusted proxy chain**. Never trust caller-supplied **X-Forwarded-For** values directly for quota or tenant decisions.

### 5.3. Implementation choices that affect the contract

For requests missing a JWT or with an invalid token, usually handle **401** before returning tenant-based quota errors so you do not leak account state to unauthenticated callers. Gateways can still apply **IP/anonymous throttling** pre-auth to stop brute force; document which layer emits 429 and the 401/429 precedence.

For invalid request bodies (400) and **Idempotency-Key** replays:

- APIs may charge quota for every arriving attempt, or only authenticated/valid requests; **publish the counting rule** whenever it affects customer entitlements.
- Replaying the same intent is **not automatically quota-free**; that depends on the contract. Servers must avoid charging *business costs* twice when deduplicating, yet may still count transport requests to prevent spam.
- When an outcome is **unknown** due to timeout, never swap in a new key to “bypass limits”; keep the idempotency key and query status per contract.

### 5.4. Multiple replicas, clocks, and consistency

If each Spring pod keeps a local 100/minute counter, 10 pods allow **1,000/minute**, violating a 100/minute tenant quota. Use a **shared counter/token bucket** or a quota-distribution design with proven bounds. For token buckets, **check + consume** must be atomic; use consistent time/TTL handling, addressing clock skew, Redis evictions, and planned restarts.

When the quota store is unavailable, choose **fail-open or fail-closed** by sensitivity:

- **Fail closed** on financial risk, credential stuffing, or high-abuse endpoints; return **503** for quota infrastructure outages when appropriate, rather than faking 429 as if quota were measured.
- **Monitored fail open** can be chosen for low-sensitivity reads prioritizing availability, paired with node-local emergency limiters and alerts.

Never silently bypass limiters on Redis timeout if doing so can take down the system. Track **allowed/denied**, quota store p95/p99 latency, 429 counts, bucket saturation, retry-after values, 503 rates, and cross-tenant unfairness—without putting secret tenant IDs or API keys into high-cardinality metric labels.

## 6. CORS, security, and caching when returning quota metadata

**429 is not an authentication tool.** APIs must verify JWT/API keys, issuer/audience, tenant, and scopes; 429 responses must never expose Client B's policies or detailed quotas to Client A. A user authorized for an endpoint can still hit a quota, while unused quota **never grants permission** to access a resource.

### 6.1. Problem Details and sensitive data

Use stable error codes like **RATE_LIMITED**, **RATE_LIMIT_IN_PROGRESS**, and **SERVICE_OVERLOADED**, distinct from authentication/authorization codes. Public messages must never contain internal IPs, Redis keys, out-of-scope account IDs, secret anti-bot rules, or stack traces.

For private endpoints, **429 with `Cache-Control: no-store`** is a safe default so proxies do not share errors or metadata across users. If an API caches identity-scoped representations, carefully design cache keys, `Authorization`/`Vary`, and metadata exposure; **never attach User A's quota details to a cached 200 served to User B**.

### 6.2. Browser frontends must be able to read Retry-After

When JavaScript on **https://app.example.test** calls an API at **https://api.example.test**, the browser enforces **CORS** on response reading. To let the frontend read **Retry-After** and non-safelisted metadata headers, the server must expose them:

~~~http
HTTP/1.1 429 Too Many Requests
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Retry-After, RateLimit, RateLimit-Policy
Vary: Origin
Retry-After: 30
Content-Type: application/problem+json
~~~

When using cookies/credentials, configure **Access-Control-Allow-Credentials** and a strict origin allowlist per policy; **CORS does not replace CSRF protection**. A frontend may fail to read quota headers even though the network tab shows 429 if **Access-Control-Expose-Headers** is missing. Native Java `HttpClient` does not enforce browser CORS, so **pure Java tests cannot prove browsers can read those headers**.

Custom request headers like **Idempotency-Key** trigger browser **OPTIONS preflight** requests. Configure CORS methods/headers appropriately and handle preflight before requiring tokens for the actual POST. That is separate from a 429 on the actual request.

## 7. Complete HTTP contract: rules to publish

So clients and SDKs never have to guess, a minimal rate-limit contract should publish:

| Decision | Orders API example |
|---|---|
| Who is limited | Verified Tenant ID + client ID |
| Quota unit | GET/POST = 1 request; export = 5 quota units |
| Window/algorithm | 100 units/60 s token bucket, max burst 20 |
| Covered endpoints | /api/orders and /api/orders/{id}, excluding health |
| Rejection response | 429 + Retry-After + Problem Details code RATE_LIMITED |
| Metadata policy | RateLimit/RateLimit-Policy per pinned draft version or custom provider headers |
| Reset and units | Seconds/datetime, rounding rules, multiple policies |
| Cache and CORS | no-store for sensitive responses; expose Retry-After if needed by browsers |
| Retries | Exponential backoff + jitter, overall deadline, preserve Idempotency-Key on POST |
| In-flight/replays | Do they deduct quota? How does 409 differ from 429? |
| Quota exhausted vs. outage | 429 for exceeded quota; 503 for global failure/overload |
| Limit governance | Who updates policies, how changes are announced, where customers view usage |

**There is no technical justification for hard-coding sample values as universal defaults.** How many requests an API grants, when limits reset, and whether bursts are allowed are product/operational decisions; misinterpreting even a single Reset unit can cause clients to fire thousands of premature retries.

## 8. Spring MVC: returning 429 and Problem Details at the right layer

The following example illustrates a controller that **deducts quota only after Spring Security has authenticated and verified scope**. The sample API reads tenant-scoped private orders with quota cost = 1 per GET. **Quota decisions** come from an independent service; the controller does not implement the algorithm or distributed counter.

~~~java
import java.net.URI;
import java.time.Duration;
import java.util.List;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record Caller(String subject, String tenantId) {}
record QuotaDecision(
        boolean allowed,
        long remaining,
        Duration retryAfter) {}
record OrderSummary(String id, String status) {}

interface OrderQuota {
    // Executes ATOMIC check+reserve on the quota store.
    QuotaDecision checkAndReserve(
            Caller caller, String operation, int cost);
}

interface OrderReadService {
    // Must filter by tenant/owner/assignment in the DB.
    List<OrderSummary> listVisible(Caller caller);
}

@RestController
@RequestMapping("/api/orders")
class OrdersController {
    private final OrderQuota quota;
    private final OrderReadService orders;

    OrdersController(OrderQuota quota, OrderReadService orders) {
        this.quota = quota;
        this.orders = orders;
    }

    @GetMapping(produces = "application/json")
    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    ResponseEntity<?> list(@AuthenticationPrincipal Jwt jwt) {
        Caller caller = fromVerifiedJwt(jwt);
        QuotaDecision decision =
            quota.checkAndReserve(caller, "orders.read", 1);

        if (!decision.allowed()) {
            ProblemDetail problem = ProblemDetail.forStatus(
                HttpStatus.TOO_MANY_REQUESTS);
            problem.setType(URI.create(
                "https://api.example.test/problems/rate-limited"));
            problem.setTitle("Too Many Requests");
            problem.setDetail("Request quota exceeded; retry later.");
            problem.setProperty("code", "RATE_LIMITED");

            // Assumes QuotaDecision returns a valid, capped duration.
            long ms = Math.max(0L, decision.retryAfter().toMillis());
            long seconds = Math.max(1L, ms / 1000 + (ms % 1000 == 0 ? 0 : 1));

            return ResponseEntity.status(HttpStatus.TOO_MANY_REQUESTS)
                .header("Retry-After", Long.toString(seconds))
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .cacheControl(CacheControl.noStore())
                .body(problem);
        }

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(orders.listVisible(caller));
    }

    private static Caller fromVerifiedJwt(Jwt jwt) {
        if (jwt == null || jwt.getSubject() == null
                || jwt.getSubject().isBlank()) {
            throw new AccessDeniedException("Missing subject");
        }
        String tenant = jwt.getClaimAsString("tenant_id");
        if (tenant == null || tenant.isBlank()) {
            throw new AccessDeniedException("Missing tenant context");
        }
        return new Caller(jwt.getSubject(), tenant);
    }
}
~~~

**Boundaries of this example:**

- Requires configured **SecurityFilterChain**, JWT issuer/audience/scope mapping, **@EnableMethodSecurity**, and appropriate Spring Boot dependencies. Without method security enabled, `@PreAuthorize` has no effect; routes must also be guarded in `SecurityFilterChain`.
- **OrderQuota.checkAndReserve** needs a Redis/distributed implementation, partitioning by tenant/principal/operation, clock handling, and concurrency tests. Returning 429 in a controller **does not by itself enforce** limits across nodes.
- **OrderReadService.listVisible** must filter records by tenant/owner, not rely on scope alone. Accessing data before checking quota lets callers burn CPU/DB even when over limit.
- **Never trust client-supplied `tenant_id`, cost, or quota keys** from JSON/headers. Caller context must come from verified access tokens plus membership policies.
- When quota resolution fails (Redis timeout, config error), **never fabricate a `QuotaDecision` with `allowed=false` as if the user ran out of quota**. Classify outages and apply the failure policy—typically 503 when unable to verify permission in fail-closed mode.
- If rate limiting is also enabled at a **gateway/filter before the controller**, share the same error contract and handle 401/403, CORS preflight, and service endpoints cleanly. Do not try to replace global gateway policies with controller annotations.

### 8.1. Spring Security and precedence order

Sample route guard configuration (fragment of `@Bean SecurityFilterChain`):

~~~java
http
    .authorizeHttpRequests(auth -> auth
        .requestMatchers(HttpMethod.GET, "/api/orders/**")
            .hasAuthority("SCOPE_orders.read")
        .anyRequest().denyAll())
    .oauth2ResourceServer(oauth2 ->
        oauth2.jwt(Customizer.withDefaults()));
~~~

In a real app, gateway quota checks may run **before** reaching Spring Security. Therefore test the exact order:

1. **No token** → per auth policy, typically 401 with **WWW-Authenticate**.
2. **Wrong scope** → 403, without fetching orders or leaking another tenant's quota.
3. **Valid scope but out of quota** → 429 + Retry-After.
4. **Valid scope/quota for an unauthorized order** → 403/404 per object policy.

To defend a login endpoint against brute force, **pre-auth** IP/anonymous quotas can follow a different order; document that separately. For browser APIs, allow CORS preflight appropriately without deducting order-creation quota or requiring the actual POST's bearer token.

### 8.2. WebFlux differs in orchestration, not HTTP status

In WebFlux, the quota service should return **Mono<QuotaDecision>** using a non-blocking pipeline. Avoid calling `block()` on the event loop. One approach:

~~~java
// Fragment in a reactive handler after authenticating the caller.
return quota.reserveReactive(caller, "orders.read", 1)
    .flatMap(decision -> decision.allowed()
        ? orders.listVisibleReactive(caller)
            .map(ResponseEntity::ok)
        : Mono.just(toTooManyRequests(decision)));
~~~

**toTooManyRequests** builds the 429/Problem Details/Retry-After response similarly to the Spring MVC example; this snippet is Java pseudocode whose return types must match your real app. Never unconditionally `retryWhen` inside the server after quota rejection. The client decides when to wait and retry per contract.

## 9. Java HttpClient: parsing both Retry-After forms

Java clients typically receive **java.net.http.HttpResponse** and should not depend on SDK error strings to decide retry delays. The helper below parses **the exact wait time requested by the server**, while the retry layer compares it against the **wait budget** and stops if insufficient; **never shorten Retry-After to retry early**. It handles common **IMF-fixdate** strings via `DateTimeFormatter.RFC_1123_DATE_TIME`; for legacy HTTP-date formats, production may need a dedicated HTTP-date parser if required by contract.

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.math.BigInteger;
import java.util.Optional;

final class RetryAfterParser {
    private RetryAfterParser() {}

    static Optional<Duration> parse(
            String header, Clock clock) {
        if (header == null || header.isBlank() || clock == null) {
            return Optional.empty();
        }

        String value = header.trim();
        try {
            Duration delay;
            if (value.matches("[0-9]+")) {
                // Retry-After: 120 (integer seconds)
                // Huge values still mean "wait a very long time",
                // NOT malformed to trigger an early retry.
                BigInteger seconds = new BigInteger(value);
                long safeSeconds = seconds.min(
                    BigInteger.valueOf(Long.MAX_VALUE)).longValue();
                delay = Duration.ofSeconds(safeSeconds);
            } else {
                // Retry-After: Wed, 18 Nov 2026 10:00:45 GMT
                var instant = ZonedDateTime.parse(
                    value, DateTimeFormatter.RFC_1123_DATE_TIME
                ).toInstant();
                delay = Duration.between(clock.instant(), instant);
            }
            if (delay.isNegative()) delay = Duration.ZERO;
            return Optional.of(delay);
        } catch (NumberFormatException
                 | DateTimeParseException
                 | ArithmeticException invalid) {
            return Optional.empty();
        }
    }
}
~~~

**Injecting Clock** enables deterministic testing. When seconds exceed `Long.MAX_VALUE`, the parser preserves “wait a very long time” via a huge duration so the retry layer **stops** instead of treating it as a missing header. On missing/invalid headers, the client picks bounded backoff or stops per policy. When a valid value exceeds the **retry budget/deadline**, **surface the error to the caller** instead of truncating the delay to send an early request.

### 9.1. A GET client with a retry budget

The blocking Java `HttpClient` example below retries **GET** only on 429. It never auto-retries POST:

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Clock;
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

final class OrdersReadClient {
    private final HttpClient client;
    private final Clock clock;

    OrdersReadClient(HttpClient client, Clock clock) {
        this.client = client;
        this.clock = clock;
    }

    HttpResponse<String> getWithLimitRetry(
            URI uri, String bearerToken)
            throws IOException, InterruptedException {
        long deadline = System.nanoTime()
            + TimeUnit.SECONDS.toNanos(15);

        for (int attempt = 1; attempt <= 3; attempt++) {
            HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .header("Authorization", "Bearer " + bearerToken)
                .GET()
                .build();
            HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

            if (response.statusCode() != 429 || attempt == 3) {
                return response;
            }

            // Do not parse RateLimit-* instead of Retry-After unless
            // the contract explicitly defines their units and reset semantics.
            Duration wait = response.headers()
                .firstValue("Retry-After")
                .flatMap(raw -> RetryAfterParser.parse(
                    raw, clock))
                .orElse(Duration.ofMillis(
                    200L * attempt
                    + ThreadLocalRandom.current().nextLong(100L)));

            long remaining = deadline - System.nanoTime();
            // Valid Retry-After longer than the budget => stop, NOT
            // shorten the server's requested wait and retry early.
            if (remaining <= 0
                    || wait.compareTo(Duration.ofSeconds(10)) > 0
                    || wait.compareTo(Duration.ofNanos(remaining)) > 0) {
                return response; // Return 429 for caller to decide.
            }
            Thread.sleep(wait.toMillis()); // Blocking threads only.
        }
        throw new IllegalStateException("Unreachable");
    }
}
~~~

This is a **learning example**: a production HTTP client also needs retries for contractual network/503 errors, circuit breakers, connection pooling, observability, total request/byte limits, and per-caller concurrency control. **Never log `bearerToken`** or accept arbitrary user-supplied URIs to prevent SSRF. Note that `HttpClient.send()` and `Thread.sleep()` are blocking and **must not be called on a Spring WebFlux event loop**.

For **order-creation POSTs**, if a timeout or 429 occurs, clients can only retry safely when the endpoint supports idempotency and keeps the **exact same `Idempotency-Key` and logical payload** across attempts. On **202**, poll operation status per contract; on **409** from a key-payload conflict, never generate a new key and retry automatically.

## 10. OpenAPI: turning quotas into an SDK contract

An API should never just write “may return 429” in free-form prose. Document **status codes, response media types, headers, and error schemas**, alongside external documentation of quota partitioning, costs, resets, TTLs, and retry policies. Abbreviated **OpenAPI 3.1** example:

~~~yaml
openapi: 3.1.0
info:
  title: Orders REST API
  version: 1.0.0
paths:
  /api/orders:
    get:
      operationId: listOrders
      security:
        - bearerAuth: []
      responses:
        '200':
          description: List of visible orders
        '401':
          description: Authentication required
        '403':
          description: Insufficient scope
        '429':
          description: Request quota exceeded for this caller
          headers:
            Retry-After:
              description: >
                RFC 9110 HTTP-date or nonnegative integer seconds.
                Subject to the client's deadline/retry budget.
              schema: {type: string}
            RateLimit:
              description: >
                Optional quota metadata in the selected IETF draft
                format when enabled by this API version.
              schema: {type: string}
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
        '503':
          description: Service temporarily unavailable
components:
  securitySchemes:
    bearerAuth: {type: http, scheme: bearer, bearerFormat: JWT}
  schemas:
    ApiProblem:
      type: object
      required: [type, title, status, code]
      properties:
        type: {type: string, format: uri-reference}
        title: {type: string}
        status: {type: integer}
        detail: {type: string}
        code: {type: string}
~~~

This is a **learning fragment**, omitting query parameters, response list schemas, pagination, and full security scopes. **Retry-After may be absent** if the server cannot predict when retries can succeed. If using metadata like `X-RateLimit-Reset`, put the exact header in OpenAPI and state **epoch vs. delta seconds**. APIs can preserve an older contract version so SDKs do not break during metadata format transitions.

In Java/Spring, annotation-based OpenAPI generators **cannot automatically infer** quota policies enforced at a gateway. Add 429/503 responses and headers to OpenAPI from a single source of truth, and run **contract tests** verifying the gateway, Spring, and spec do not contradict each other.

## 11. Testing quotas and Retry-After across layers

### 11.1. JUnit testing the parser without a real clock

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class RetryAfterParserTest {
    private final Clock clock = Clock.fixed(
        Instant.parse("2026-11-18T10:00:00Z"),
        ZoneOffset.UTC);

    @Test
    void acceptsSecondsAndHttpDate() {
        assertEquals(Optional.of(Duration.ofSeconds(12)),
            RetryAfterParser.parse("12", clock));

        assertEquals(Optional.of(Duration.ofSeconds(45)),
            RetryAfterParser.parse(
                "Wed, 18 Nov 2026 10:00:45 GMT", clock));
    }

    @Test
    void preservesLongDelayAndIgnoresInvalid() {
        // Caller stops retrying when this exceeds its wait budget.
        assertEquals(Optional.of(Duration.ofSeconds(9999)),
            RetryAfterParser.parse("9999", clock));
        assertEquals(Optional.of(Duration.ofSeconds(Long.MAX_VALUE)),
            RetryAfterParser.parse(
                "999999999999999999999999999", clock));
        assertEquals(Optional.empty(),
            RetryAfterParser.parse("-1", clock));
        assertEquals(Optional.empty(),
            RetryAfterParser.parse("20ms", clock));
    }
}
~~~

Also test empty headers, huge numbers, past dates, large client clock skew, and the branch where the client **does not retry** when `Retry-After` exceeds its deadline. Never use `Thread.sleep` in parser unit tests; test schedulers/retries using a **fake clock or virtual time** with Reactor.

### 11.2. MockMvc: rejecting before invoking the business service

This fragment relies on `OrdersController` and the interfaces in Section 8, with MockMvc/Mockito/Spring Security Test configured:

~~~java
when(quota.checkAndReserve(
        new Caller("buyer-17", "tenant-A"), "orders.read", 1))
    .thenReturn(new QuotaDecision(
        false, 0, Duration.ofSeconds(7)));

mockMvc.perform(get("/api/orders")
        .with(jwt()
            .jwt(j -> j.subject("buyer-17")
                .claim("tenant_id", "tenant-A"))
            .authorities(new SimpleGrantedAuthority(
                "SCOPE_orders.read"))))
    .andExpect(status().isTooManyRequests())
    .andExpect(header().string("Retry-After", "7"))
    .andExpect(content().contentTypeCompatibleWith(
        MediaType.APPLICATION_PROBLEM_JSON))
    .andExpect(jsonPath("$.code").value("RATE_LIMITED"));

verifyNoInteractions(orders);
~~~

Add imports and fixtures in a real test class; a `@WebMvcTest` may need to import `SecurityFilterChain`, method security, and matching mock beans. **Spring Security Test's `jwt()` does not prove JWT signature/issuer/audience are verified by a real `JwtDecoder`**. Test 401/403 and object-level authorization with dedicated security integration tests.

### 11.3. Testing concurrency, quota windows, and real requests

| Test case | Must prove |
|---|---|
| 100 concurrent requests, quota allows only 40 | **Never exceeds 40 allowed** in the defined scope; not just sequential tests |
| 3 pods sharing one tenant quota | Does not allow 3× requests from local counters |
| Fixed window at last/first second boundary | Matches published algorithm; no clock-skew bugs |
| Token bucket with burst and cost=3 | Retry-After accounts for all tokens required by cost |
| Users A and B in the same tenant | Shared tenant quota and separate user quota work per published contract |
| Different tenants misconfigured with same API key string | No cross-tenant mixing or access; identity must be verified |
| Quota exhausted before querying DB | Business service not invoked; stable 429 response |
| Redis/quota service down | Failure policy enforced; no fake 429s or unbounded allows |
| Client receives 429 then 200 | Retries right number of times/waits, preserves auth/trace, no storm |
| POST after lost response | Keeps same Idempotency-Key; single business effect |
| Draft metadata and custom headers | Parsed with exact names/units; remaining never treated as a guarantee |
| Browser calling API cross-origin | JS reads Retry-After via exposed headers when origin is allowed |

With real Redis, databases, or gateways, prefer **integration/fault-injection tests** (using Testcontainers or staging) over mocking a counter that always returns true. With **WireMock/MockWebServer**, serve a 429 with `Retry-After` followed by 200, and assert request count, deadline, and retry attempts. Avoid multi-minute sleeps in unit tests; use a controllable scheduler or fake clock wherever possible.

**Client/backend alignment:** if 429 comes from a CDN ahead of the Spring API, MockMvc tests will never see the CDN's limits. Run **end-to-end tests through a production-like path** to verify headers behind proxies and ensure auth/CORS/error schemas remain intact.

## 12. Hands-on exercises and answers

**Exercise 1 — Distinguishing statuses.** `GET /api/orders` with a valid JWT exceeds the tenant quota; on another occasion the entire database cluster is in maintenance. Which status codes should be returned? **Answer:** The first case is typically **429**, the second typically **503**, optionally with an appropriate `Retry-After`; never use 403 for quota exhaustion.

**Exercise 2 — Time units.** The server returns `Retry-After: 90`; the client waits 90 **milliseconds**. What is wrong? **Answer:** Delay-seconds are **seconds**; wait roughly 90 seconds while respecting max deadline/retry policy.

**Exercise 3 — Reset header.** API A sends `X-RateLimit-Reset` as **Unix epoch seconds**, while API B sends **seconds until reset**. Can an SDK use a single parser for both? **Answer:** No. These are provider-specific contracts; build separate adapters, document units clearly, and test boundary values and clock skew.

**Exercise 4 — Multiple policies.** A user still has 10 requests/minute remaining but exhausted 2 requests/second. Why can they still get 429? **Answer:** Both quotas apply simultaneously; remaining budget in the per-minute policy does not guarantee capacity in the per-second policy. Only the bottleneck's `Retry-After`/policy per contract supports proper scheduling.

**Exercise 5 — Order creation POST after timeout.** A Java client sends POST with `Idempotency-Key: A` and the network times out after the server may have committed. The user clicks again and the SDK generates key B. **Answer:** Risks duplicate orders. If supported by the API, keep key A, the original logical body, and use status inquiry/reconciliation; never blindly retry every POST.

**Exercise 6 — Tenant fairness.** A gateway limits to 100/min/IP, and 50 enterprise users behind NAT all get 429 despite sending only 3 requests each. **Answer:** IP-only limiting is unfair here; add quotas keyed by verified principal/tenant/API key, keeping IP anti-abuse under its own policy.

**Exercise 7 — CORS.** A browser receives 429 with `Retry-After`, yet `response.headers.get("Retry-After")` returns null in JavaScript. **Answer:** Check CORS and `Access-Control-Expose-Headers: Retry-After`, origin allowlists, and credentials. `curl` seeing the header does not prove browsers can read it.

**Exercise 8 — Testing concurrency.** Ten sequential MockMvc calls consistently return 429 after the 5th request. Does that prove a 5-request quota holds across 3 pods? **Answer:** Not yet. Test concurrently across multiple clients/pods against a real quota store, checking atomic reservations, resets, races, and Redis outage behavior.

## 13. Implementation checklist and conclusion

- [ ] Are 429, 503, and 401/403/409/412 cleanly distinguished by HTTP semantics?
- [ ] Does `Retry-After` support both **delay-seconds and HTTP-date**, with clients refusing early retries when wait exceeds deadline?
- [ ] Are quota scope/units/window/cost/burst/TTL and algorithm explicitly published?
- [ ] Are `RateLimit` or `X-RateLimit` headers **pinned by syntax and units in the contract**, never guessed?
- [ ] Is there an **atomic quota store** across replicas, with store-outage and clock-skew behavior designed?
- [ ] Are auth/tenant/ACLs verified, never trusting arbitrary client `X-Forwarded-For` or tenant fields?
- [ ] Do Problem Details use machine-readable codes without leaking Redis keys, tokens, PII, or other users' quotas?
- [ ] Have `Cache-Control`, proxies, CORS exposed headers, and error responses been tested?
- [ ] Do client retries enforce **backoff + jitter and deadlines**, respecting `Retry-After` without infinite loops?
- [ ] Do side-effecting POSTs use an **idempotency contract** or operation status instead of blind retries?
- [ ] Are OpenAPI, gateway/Spring policies, and contract test suites consistent?
- [ ] Do you have concurrency tests, fault injection, 429/503 metrics, and quota-store outage alerts?

**Conclusion:** **429 Too Many Requests** communicates API usage limits; **Retry-After** guides wait time in seconds or HTTP-date; **quota metadata** is only useful when clients know the exact syntax, units, and contractual policy. A resilient REST system needs properly partitioned quotas, atomic enforcement, clear HTTP responses, budgeted client retries, and **idempotency/authorization/load testing** to contain failures instead of amplifying them.
