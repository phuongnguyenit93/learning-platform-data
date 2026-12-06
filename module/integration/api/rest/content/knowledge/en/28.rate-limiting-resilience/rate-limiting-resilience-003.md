# Token bucket, leaky bucket, and counting windows

## 1. Rate limiting is a resource policy, not just returning 429

A retail API may allow users to browse product listings, place orders, and export reports. If a client calls GET 2,000 times/second or submits many concurrent POSTs to create orders, CPU, database, connection pools, and downstream services can become exhausted. **Rate limiting** enforces an access budget over time to protect the system, maintain fairness, and control costs. It differs from:

- **Authentication**: verifying who the caller is.
- **Authorization**: checking whether that caller has permission on a resource.
- **Quota**: total usage over a longer period, e.g., 1 million records/day.
- **Concurrency limit / bulkhead**: limiting the number of *concurrently running* requests.
- **Backpressure**: coordinating production and consumption speeds.
- **Circuit breaker**: temporarily halting calls to a continuously failing dependency.

This lesson belongs to the **Rate limiting and resilience** chapter of the **INTEGRATION_API_REST** module. Learners apply REST design by resource, URI, method/status, JSON contracts, auth/authz, caching, idempotency, and Java/Spring API testing to select a **token bucket**, **leaky bucket**, or **counting window** for real traffic patterns.

After this lesson, you can explain the math behind each algorithm, predict bursts and window-boundary edge cases, design limit keys by principal/tenant/API, implement Java/Spring/Redis enforcement, return proper HTTP 429s, integrate retries, and test atomicity across multiple instances.

**Running scenario:** The Orders API allows each user up to **10 immediate requests**, replenished at **2 requests/second**; meanwhile, a tenant has an overall quota and the payment endpoint must prevent retries from creating duplicate transactions. These numbers are for learning only, not production defaults.

## 2. Define first: limit whom, which operations, over what period?

A rate-limit policy has at least five elements:

| Component | Question | Example |
| --- | --- | --- |
| **Identity/key** | Who shares the budget? | Authenticated tenant + principal |
| **Resource group** | Which endpoints share the budget? | orders-read, orders-write, exports |
| **Capacity** | What is the maximum allowed burst? | 10 tokens |
| **Refill/window** | How does the budget replenish over time? | 2 tokens/second |
| **Cost** | How many units does one request consume? | GET = 1, export = 5 |

You also need **global** limits to protect the whole system, **per-tenant** limits so large tenants do not starve small ones, and **per-principal** limits so one account cannot consume an entire tenant's quota. Typically a request must pass **every limit tier**; exhausting any single tier results in rejection.

Do not derive limit keys from **X-User-Id, tenantId in JSON, or a client-supplied header**. For authenticated APIs, use trusted Spring Security identity and verified tenant. For unauthenticated paths (login/token), you can combine IP/ASN, device signals, client ID, and global guards, keeping in mind **one IP does not equal one person**: NAT, proxies, mobile networks, and IPv6 cause users to share or rotate addresses.

A sample policy specification:

~~~yaml
rateLimitPolicy:
  ordersRead:
    principal:
      burst: 10
      refillPerSecond: 2
    tenant:
      burst: 200
      refillPerSecond: 40
  ordersWrite:
    principal:
      burst: 4
      refillPerSecond: 0.2
    globalConcurrency: 100
  reportExport:
    tenant:
      burst: 5
      refillPerSecond: 0.02
~~~

This YAML illustrates an **application policy**, not built-in Spring Boot properties. To use it, build policy adapters and validation. Rate limits can be **weighted**—for instance, a heavy report export costing 5 tokens—provided weights are documented and calibrated against real resource cost.

## 3. Token bucket: allowing bursts while controlling average rate

Imagine a bucket holding tokens up to capacity **B**, refilled at **r tokens/second**. Each request has cost **c** tokens. When a request arrives:

1. Update accumulated tokens since the last check, capped at B.
2. If current tokens are at least c, subtract c and **allow**.
3. Otherwise, **reject or wait per policy**; never allow going negative over budget.
4. From the token deficit, estimate wait time until enough tokens are available.

Let **T(t)** be the token count just before a request at time t, and **t₀** the last update time:

~~~text
T_before = min(B, T_previous + max(0, t - t0) * r)
allowed  = (T_before >= c)
T_after  = allowed ? T_before - c : T_before
retryAfter = allowed ? 0 : (c - T_before) / r   [seconds]
~~~

Only compute **retryAfter** when **r > 0** and **0 < c ≤ B**. If cost exceeds capacity, *no amount of waiting will ever be enough*, so reject via another policy (validation/quota configuration) instead of returning an infinite Retry-After.

### Concrete example: B = 10, r = 2/s, c = 1

<escape>At t = 0:</escape> bucket is full with 10 tokens. If 10 requests arrive together, all 10 can pass (assuming atomic handling), leaving 0 tokens. The 11th request is rejected. After **0.25 seconds**, 0.5 tokens exist—not enough for one request; after **0.5 seconds**, 1 token exists and one request passes. After **5 idle seconds**, the bucket refills to 10 tokens.

| Time | Tokens before check | Cost | Result |
| --- | ---: | ---: | --- |
| t = 0, 1st request | 10 | 1 | Allowed, 9 left |
| t = 0, 10th request | 1 | 1 | Allowed, 0 left |
| t = 0, 11th request | 0 | 1 | 429; estimated wait 0.5 s |
| t = 0.25 s | 0.5 | 1 | 429; ~0.25 s remaining |
| t = 0.5 s | 1 | 1 | Allowed, 0 left |
| t = 5.5 s with no other requests | 10 | 1 | Allowed, 9 left |

The core distinction: **B governs maximum burst**, whereas **r governs long-term average rate**. If a client continually sends faster than r, the excess gets 429; if idle, budget accumulates up to B. Token bucket **does not guarantee** minimum spacing between allowed requests; 10 concurrent requests can still hit the server simultaneously.

### Edge cases to watch

- **System clock jumping backward** can miscalculate tokens if using wall clock directly. Within a single Java process, use **System.nanoTime()** (monotonic elapsed time) to measure intervals; never use it as an audit timestamp.
- With fractional costs or small refill rates, avoid **integer truncation** that prevents tokens from ever refilling. Store fixed-point integers or doubles with precision/epsilon controls.
- For very heavy requests, cost should reflect **estimated cost before granting admission** and reconcile actual cost if needed; never let clients self-report low cost.
- If tokens are deducted before calling downstream and the request fails, **whether to refund tokens** is a policy choice. Auto-refunding all 5xx can incentivize overload-inducing retries; typically charge per accepted attempt or actual cost, not solely on success.

## 4. Leaky bucket: smoothing rate instead of just blocking bursts

The term **leaky bucket** has two usages in literature: a **traffic shaper with a queue and fixed drain rate**, or a **meter whose leaking water level decides accept/reject**. The meter form is mathematically equivalent to a variant of token bucket, so always clarify **which variant** you are comparing. In this lesson, *leaky bucket* refers to a **queue of capacity Q drained at service rate μ tasks/second**.

~~~mermaid
flowchart LR
    A[Request burst] --> B{Queue has space?}
    B -->|Yes| C[Bounded queue]
    B -->|No| D[429 / Reject]
    C --> E[Worker drains steadily at rate mu]
    E --> F[Downstream]
~~~

If μ = 2 requests/second and Q = 5 queued tasks, 5 simultaneous requests can wait in line. One worker emits roughly **one task every 0.5 seconds**. The 6th request is rejected if the queue is full; wait time at the tail can reach about **2.5 seconds**, excluding downstream processing time. Simple formulas:

~~~text
pending <= Q
departure interval ≈ 1 / μ
worstQueuedWait ≈ Q / μ
~~~

In practice, also account for **in-flight jobs**, worker count, client deadlines, cancellation, and jitter. For synchronous HTTP requiring fast responses, **holding connections in a queue for seconds** can exhaust threads/sockets. If work is long enough to queue, consider **202 Accepted + operation resource** and only return 202 once the job is durably stored; never return 202 and risk losing the job in an in-memory queue.

| Property | Token bucket | Queue-shaper leaky bucket |
| --- | --- | --- |
| Lets bursts hit downstream immediately? | Yes, up to B when full | No, smooths output to rate μ |
| Latency under overload | 429 or wait per policy | Queue delay grows with task count |
| Memory | Small per-key state | Grows with queue depth and payload |
| Risk | Short bursts may still stall downstream | Full queue, expired jobs, crashed workers |
| Best suited for | Online APIs with legitimate bursts | Batch, async APIs, webhook/notification dispatch |

**Leaky bucket does not automatically ensure fairness across tenants.** A single global FIFO queue can be monopolized by a large tenant. Use per-tenant queues, weighted fair queuing, or per-tenant admission quotas for true fairness.

## 5. Fixed window counter: simple but has boundary effects

With a **fixed window** of length W and limit L requests/window, the system counts requests inside windows aligned to a shared boundary:

~~~text
windowId = floor(timestamp / W)
key = tenant + principal + routeGroup + windowId
count[key] += 1
allow iff count[key] <= L
~~~

For example, **L = 100 requests/minute**. Between **12:00:59.900 and 12:00:59.999**, a client sends 100 requests; right after **12:01:00.000**, it can send 100 more in the new window. Thus **200 requests can fall into a very short rolling interval** even though neither clock minute exceeded 100.

Pros: single counter/key and TTL are easy to implement with O(1) math. Cons: boundary bursts, cannot model continuous time cost, and depends on boundary synchronization and fairness.

In Redis, **INCR + EXPIRE must be atomic or failure-safe**. If INCR succeeds and the process crashes before EXPIRE, the key may never expire, causing memory leaks or permanent blocks. Use a Lua script or transaction instead of two unguarded commands.

### Sliding window log: more accurate, higher memory cost

Instead of fixed boundaries, store timestamps of each **accepted** request in (now − W, now]. On arrival, prune expired timestamps, count the rest, accept only if below L, and record the new timestamp.

~~~text
remove timestamps <= now - W
allow = (currentWindowCount < L)
if allow: append timestamp(now)
~~~

Strength: eliminates doubling at window edges and can report when the earliest slot frees up. Cost: **O(requests in window)** memory per key, requiring atomic operations, duplicate-timestamp handling, and high-traffic cleanup. In a Redis sorted set, timestamps need a **unique member ID**; using timestamp alone as the member overwrites concurrent requests in the same millisecond and undercounts.

### Sliding window counter: estimating instead of storing every timestamp

A lighter option uses the current window counter C and previous window counter P. With e seconds elapsed in window W:

~~~text
estimatedCount = C + P * (1 - e / W)
allow if estimatedCount + cost <= L
~~~

Example: W = 60 seconds; 15 seconds elapsed, P = 80, C = 30. The estimated carryover from the previous window is **80 × 0.75 = 60**, giving estimatedCount = **90**. With L = 100, roughly 10 cost-1 requests can still be accepted.

This algorithm **assumes** requests in the previous window were relatively evenly distributed. If traffic clustered at the end or start of a window, the actual count over the last 60 seconds can differ significantly; the result is **approximate**, unsuitable for strict legal/financial thresholds. Define rounding, atomic counters, and missing previous-window key behavior.

## 6. Operational comparison

There is no single “best” algorithm for every API. Choose by **burstiness, accuracy, state cost, latency, and distributed needs**.

| Criterion | Token bucket | Leaky queue | Fixed window | Sliding log | Sliding counter |
| --- | --- | --- | --- | --- | --- |
| Allows short bursts | **Yes**, up to B | Queues without bursting | Yes, especially at edges | Strictly bounded by W | Reduces edge bursts, approximate |
| Long-term average | Around r | Drain rate μ | Up to L per fixed window | Up to L in any rolling W | Close to L/W |
| Cost per key | O(1) | O(Q) for queue | O(1) counter/window | O(retained events) | O(1), typically 2 counters |
| Time precision | Depends on refill resolution | Depends on scheduler/worker | Inaccurate at boundaries | High, if atomic | Approximate |
| Overload behavior | Reject/wait | Bounded wait or reject | Reject | Reject | Reject |
| Best fit | Request/response REST APIs | Async workers, webhook dispatch | Simple quotas, reporting | Strict caps on few keys | Reasonably fair quotas |

### Sample decisions for a commerce system

- **GET /products** needs to absorb page-reload bursts then settle: **per-principal token bucket + global guard**.
- **POST /payment-intents** has side effects: token bucket admission, **Idempotency-Key**, authorization, and **business invariants** against duplicates. Rate limits do not replace idempotency.
- **POST /exports** creates heavy jobs: tenant quota on creation frequency + **bounded queue**/worker concurrency; 202 only after durable persistence.
- **Login/token endpoint** lacks a principal: multi-dimensional IP + normalized/anonymized account identifier + global circuit; brute-force defense cannot rely on one IP limit alone.
- **Monthly quota billing** requires exact totals: durable metering/accounting, never short-term token buckets in place of ledgers.

**Enforce rate limits at the gateway or service?** Gateways excel at shedding load early and applying coarse rules; services understand business cost, tenant/permissions, and internal concurrency. You can use **two layers**, provided each layer's budget is clearly documented to avoid conflicting 429s or mis-scoping users.

## 7. Java: atomic token bucket within a single process

First, you can test the algorithm without Redis. Use **monotonic time**, hold state, and synchronize locks **per bucket**; inject the clock so tests never have to sleep.

~~~java
public record LimitDecision(
        boolean allowed, long retryAfterMillis, double remaining) {}

public final class LocalTokenBucket {
    private final double capacity;
    private final double refillPerSecond;
    private double tokens;
    private long updatedNanos;

    public LocalTokenBucket(
            double capacity, double refillPerSecond,
            long initialNanos) {
        if (!(capacity > 0) || !(refillPerSecond > 0)) {
            throw new IllegalArgumentException("Invalid policy");
        }
        this.capacity = capacity;
        this.refillPerSecond = refillPerSecond;
        this.tokens = capacity;
        this.updatedNanos = initialNanos;
    }

    public synchronized LimitDecision tryConsume(
            double cost, long nowNanos) {

        if (!(cost > 0) || cost > capacity) {
            throw new IllegalArgumentException("Invalid request cost");
        }

        if (nowNanos > updatedNanos) {
            double elapsedSeconds =
                (nowNanos - updatedNanos) / 1_000_000_000.0;
            tokens = Math.min(
                capacity, tokens + elapsedSeconds * refillPerSecond);
            updatedNanos = nowNanos;
        }

        if (tokens >= cost) {
            tokens -= cost;
            return new LimitDecision(true, 0L, tokens);
        }

        long retryAfterMillis = Math.max(1L,
            (long) Math.ceil(
                (cost - tokens) / refillPerSecond * 1000.0));

        return new LimitDecision(
            false, retryAfterMillis, tokens);
    }
}
~~~

Usage:

~~~java
LocalTokenBucket bucket = new LocalTokenBucket(
    10.0, 2.0, System.nanoTime());

LimitDecision decision =
    bucket.tryConsume(1.0, System.nanoTime());
~~~

This is a **core algorithm**, not a complete production limiter: it only guarantees thread safety **within one JVM**. Across two server instances A and B, each initializes a full bucket so total burst becomes **2 × B**. A local per-tenant/user ConcurrentHashMap also needs **max size, idle eviction, policy versioning, and cardinality protection**, or attackers can exhaust RAM with fake identities.

This snippet uses doubles to demonstrate fractional tokens. For strict quotas at high request volume, consider **fixed-point integers** (e.g., milli-tokens) and verify rounding/overflow. **System.nanoTime() only measures local elapsed time**; never store it as a timestamp across machines or restarts.

When a request is rejected, the code **does not deduct tokens**. Some APIs also count failed attempts against abuse limits—in that case, use a dedicated attempt/security-event limiter rather than mixing “accepted for processing” with “every attempt.”

## 8. Redis: admission must be an atomic update

In multi-instance deployments, Redis can hold shared rate-limit state. Anti-pattern:

~~~text
GET bucket
compute in Java
SET bucket
~~~

Two instances can both read **10 tokens**, each admit 10 requests, and both write 0 remaining. The system admitted **20 requests** when capacity was 10. Use a **Redis Lua script** or equivalent atomic mechanism to **read state, compute refill, check cost, deduct tokens, and set TTL in one operation**.

Example Lua for **one bucket in one Redis key**. Inputs: `KEYS[1]` is a trusted key, `ARGV[1]` capacity, `ARGV[2]` refill tokens/second, `ARGV[3]` cost:

~~~lua
local capacity = tonumber(ARGV[1])
local rate = tonumber(ARGV[2])
local cost = tonumber(ARGV[3])

if not capacity or capacity <= 0 or
   not rate or rate <= 0 or
   not cost or cost <= 0 or cost > capacity then
    return redis.error_reply("invalid rate-limit policy")
end

local clock = redis.call("TIME")
local nowMs = tonumber(clock[1]) * 1000 +
              math.floor(tonumber(clock[2]) / 1000)

local state = redis.call(
    "HMGET", KEYS[1], "tokens", "updatedMs")

local tokens = tonumber(state[1]) or capacity
local previousMs = tonumber(state[2]) or nowMs
local elapsedMs = math.max(0, nowMs - previousMs)
tokens = math.min(
    capacity, tokens + elapsedMs * rate / 1000)

local allowed = 0
local retryMs = 0
if tokens >= cost then
    tokens = tokens - cost
    allowed = 1
else
    retryMs = math.ceil((cost - tokens) / rate * 1000)
end

redis.call(
    "HSET", KEYS[1],
    "tokens", tokens, "updatedMs", nowMs)

local ttlMs = math.max(
    1000, math.ceil(2 * capacity / rate * 1000))
redis.call("PEXPIRE", KEYS[1], ttlMs)

return {allowed, math.floor(tokens * 1000), retryMs}
~~~

Result fields: **allowed** is 0/1, **remaining milli-tokens** is a floored integer, and **retryMs** estimates wait time until cost can be granted assuming no competing requests. This is **a reference implementation**: verify Redis/Lua performance, TTL/capacity bounds, Redis version, `TIME` inside scripts, and replication/cluster behavior in your target environment.

**Why set a long enough TTL?** If the key expires before the bucket could refill to full, the bucket prematurely resets to full capacity and grants too much. Here TTL is roughly **twice the time to full**, cleaning up idle keys only after they would have refilled anyway. Bound configuration values to avoid excessive TTLs or overflow.

**Time:** Redis `TIME` reads the state-holding server's clock, reducing drift across API nodes. However, Redis failover between machines with skewed clocks can still distort refills. The script clamps negative elapsed time; production needs NTP, clock-jump tests, and failover monitoring. If your Redis version/replication mode restricts `TIME` in this way, pass a **timestamp from a synchronized trusted source** using a tested strategy—never a client-supplied header timestamp.

**Cluster and multiple tiers:** each Lua script is atomic within the accessed shard/key. To deduct **global + tenant + principal** together, keys in Redis Cluster must share a hash slot for a single Lua script; across shards, there is no default atomic multi-key transaction. Do not check three buckets in three calls and deduct the first before knowing the other two pass: requests blocked later would still lose earlier quota, hurting fairness. Options include same-slot multi-key Lua, two admission layers accounting for non-refundable cost, or hierarchical limits with explicit trade-offs.

### Redis failures and safety requirements

When Redis is unavailable, define an **endpoint-specific failure policy**:

- Sensitive internal systems and endpoints defending against brute force or high cost: prefer **fail closed** or a stricter fallback limiter, never silently opening to unlimited.
- Public GETs can use **bounded fail-open** with a local emergency limiter to preserve availability, backed by global concurrency guards and alerts.
- Do not claim every system must fail open or fail closed. Decide from threat model, SLA, tenant isolation, and revenue/outage tolerance.
- Apply circuit breakers and timeouts when calling Redis; never let HTTP requests hang indefinitely waiting on Redis. When falling back to local limiters, totals are **no longer cluster-accurate**; flag the degraded state.

Never put raw access tokens or emails in Redis keys or logs. Build keys from verified principal/tenant IDs and normalized route groups; for sensitive identities, use key-managed HMAC/pseudonymization. Never use **raw URLs** as keys because ID/path/query cardinality creates unbounded buckets.

## 9. Spring MVC integration: after authentication, before business logic

Rate limiting can sit at the **API gateway**, a filter, or a Spring MVC interceptor. For endpoints protected by Spring Security, a **HandlerInterceptor** can read the authenticated principal to resolve tenant/user budgets. This example targets **Servlet Spring MVC**, not WebFlux's `SecurityWebFilterChain`.

Decouple the admission interface from its implementation so you can swap a local bucket for Redis without touching controllers:

~~~java
public interface AdmissionPolicy {
    LimitDecision acquire(
        String routeGroup, String tenantId,
        String principalId, double cost);
}

public interface TrustedTenantResolver {
    String requireTenant(Authentication authentication);
}
~~~

**TrustedTenantResolver** uses only claims verified by the resource server or tenant membership checked against the database. Never read raw `tenantId` from request headers or bodies to construct limit keys.

An illustrative interceptor for the Orders API:

~~~java
@Component
public final class OrdersLimitInterceptor
        implements HandlerInterceptor {

    private final AdmissionPolicy admission;
    private final TrustedTenantResolver tenants;

    public OrdersLimitInterceptor(
            AdmissionPolicy admission,
            TrustedTenantResolver tenants) {
        this.admission = admission;
        this.tenants = tenants;
    }

    @Override
    public boolean preHandle(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler) throws IOException {

        Authentication auth =
            SecurityContextHolder.getContext().getAuthentication();

        if (auth == null || !auth.isAuthenticated()
                || auth instanceof AnonymousAuthenticationToken) {
            throw new AuthenticationCredentialsNotFoundException(
                "Authentication required");
        }

        String tenant = tenants.requireTenant(auth);
        String principal = auth.getName();
        String group = request.getMethod().equals("POST")
            ? "orders-write" : "orders-read";

        LimitDecision result =
            admission.acquire(group, tenant, principal, 1.0);

        if (result.allowed()) {
            return true;
        }

        long seconds = Math.max(
            1L, (result.retryAfterMillis() + 999L) / 1000L);

        response.setStatus(429);
        response.setContentType("application/problem+json");
        response.setCharacterEncoding("UTF-8");
        response.setHeader("Cache-Control", "no-store");
        response.setHeader("Retry-After", Long.toString(seconds));
        response.getWriter().write("""
            {"type":"https://api.example.com/problems/rate-limit",
             "title":"Too Many Requests",
             "status":429,
             "code":"RATE_LIMIT_EXCEEDED"}
            """);
        return false;
    }
}
~~~

Register the interceptor on paths already guarded by security policies:

~~~java
@Configuration
public class RateLimitMvcConfiguration
        implements WebMvcConfigurer {

    private final OrdersLimitInterceptor ordersLimit;

    public RateLimitMvcConfiguration(
            OrdersLimitInterceptor ordersLimit) {
        this.ordersLimit = ordersLimit;
    }

    @Override
    public void addInterceptors(InterceptorRegistry registry) {
        registry.addInterceptor(ordersLimit)
            .addPathPatterns(
                "/api/v1/orders",
                "/api/v1/orders/**");
    }
}
~~~

**Implementation notes:**

1. **SecurityFilterChain must require authentication** on endpoints rate-limited by principal. The interceptor's fallback check does not replace security filters.
2. **CORS preflight** must be handled properly by Spring Security/CORS before this logic; never require a Bearer token on OPTIONS preflight. If the interceptor ever sees OPTIONS, do not charge quota or route it through a proper CORS handler.
3. Mapping POST to **orders-write** and other methods to **orders-read** is illustrative only. Production requires an **explicit route-group/method table**; avoid treating DELETE as a read or using raw IDs in keys.
4. The interceptor runs before the controller, whereas object-level authorization in the service has not run yet. Thus a request that later returns 403 may still consume quota; document in policy whether **attempted requests** are charged.
5. On Redis errors, **AdmissionPolicy** applies its defined failure policy; never swallow exceptions and grant unlimited access. The demo JSON body is static so user/tenant names are not reflected.
6. Ensure policies never return negative or overflowing `retryAfterMillis`. The second-rounding snippet is simple for short limits; guard rounding on very large values.

For **Spring WebFlux**, use **WebFilter** and `ReactiveSecurityContextHolder`; never copy `HandlerInterceptor` directly or run blocking Redis/JDBC calls on the event loop. At a gateway, apply the same identity/trust rules and return 429 before requests hit the service.

## 10. HTTP 429, Retry-After, and contract transparency

When the server **rejects for exceeding a rate limit**, the standard status is **429 Too Many Requests**. It differs from **503 Service Unavailable** (dependency/infrastructure temporarily unavailable) and **403 Forbidden** (unauthorized). Do not use rate limiting in place of authorization: invalid tokens still require **401**, missing scopes may return **403**; check order across gateway and security layers affects which status fires first, so test it.

Example:

~~~http
GET /api/v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 2
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/rate-limit",
  "title": "Too Many Requests",
  "status": 429,
  "detail": "Temporary rate limit exceeded.",
  "code": "RATE_LIMIT_EXCEEDED"
}
~~~

**Retry-After** can be **non-negative integer seconds** or an **HTTP-date**. Servers may round up (e.g., returning 1 when 0.2 seconds remain) so clients do not retry too early. This header is a **retry timing hint**, not a guarantee that tokens will be available if other traffic continues arriving. If responses emit **RateLimit**/**RateLimit-Policy** or legacy `X-RateLimit-*` headers, keep names, units, multi-window semantics, and reset formats consistent. Never put secrets or another tenant's identity in response headers or bodies.

Clients should:

- Read status 429, `Retry-After`, and stable error codes—**do not parse localized `detail` text**.
- Wait with **backoff/jitter** and an **overall deadline**, never infinitely; prevent synchronized retry spikes when many clients expire together.
- Avoid holding connections open waiting once rejected; in UIs, show clear feedback and temporarily throttle user actions.
- Never generate a new idempotency key on every retry of a POST with side effects.
- Never treat estimated remaining tokens as a guaranteed fixed entitlement.

APIs may publish **RateLimit** or **X-RateLimit** fields according to their chosen standard/header contract; **do not mix formats between gateway and service** or treat any header name other than `Retry-After` as universal. If exposing remaining counts, base them on the **policy that actually blocked the request**, accounting for multiple tiers and tenant privacy.

### OpenAPI 3.1: documenting rate-limited responses

~~~yaml
openapi: 3.1.0
info: { title: Orders API, version: 1.0.0 }
paths:
  /api/v1/orders:
    get:
      summary: Query orders
      security:
        - bearerAuth: []
      responses:
        '200': { description: Success matching order schema }
        '401':
          description: Valid access token required
          headers:
            WWW-Authenticate:
              schema: { type: string }
        '429':
          description: Rate limit exceeded; retry later
          headers:
            Retry-After:
              required: true
              description: Wait seconds or HTTP-date
              schema: { type: string }
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/RateLimitProblem'
components:
  securitySchemes:
    bearerAuth: { type: http, scheme: bearer }
  schemas:
    RateLimitProblem:
      type: object
      required: [type, title, status, code]
      properties:
        type: { type: string, format: uri-reference }
        title: { type: string }
        status: { type: integer, const: 429 }
        detail: { type: string }
        code: { type: string, const: RATE_LIMIT_EXCEEDED }
~~~

This contract assumes **every 429 emitted by Orders API includes Retry-After**. If a gateway layer does not guarantee that header, update the OpenAPI spec and contract tests accordingly. Schemas only describe responses; Spring and the gateway must still enforce actual limiters and security.

### Other REST statuses to preserve

| Scenario | Suggested status | Note |
| --- | --- | --- |
| Budget available, GET succeeds | 200 | Quota does not alter representation |
| Export job durably persisted | 202 | Limit queue/concurrency; separate GET operation status |
| Client lacks authentication | 401 | WWW-Authenticate matching bearer scheme |
| Client lacks permission | 403 or intentional 404 | Do not leak other tenants' resources |
| Rate limit exceeded | **429** | Retry-After based on estimated wait |
| Downstream/ingress overloaded | **503** when accurate | May include Retry-After; use circuit/bulkhead |
| Invalid JSON/validation | 400/422 per contract | Do not return 429 simply because body is invalid |

When requests traverse **multiple layers** (gateway, load balancer, service), align error codes and headers; an outer layer may block before authentication to protect login or network capacity, so never infer that a 429 proves identity was authenticated.

## 11. Combining rate limits with resilience

**A rate limiter answers “may this request start?”**; it does not answer “how many requests are currently running?” or “is downstream healthy?” A safe API typically combines:

~~~mermaid
flowchart LR
    A[HTTP request] --> B[Authn + route policy]
    B --> C[Rate limit per tenant/user]
    C -->|Allowed| D[Concurrency bulkhead]
    C -->|Quota exhausted| E[429]
    D -->|Slot available| F[Business handler]
    D -->|Full| G[429 or 503 per policy]
    F --> H[Downstream timeout / circuit breaker]
~~~

- **Rate limit** caps arrival rate, typically by identity/tenant/route group.
- **Concurrency limit** caps active executions, vital for slow endpoints. A rate of 10 requests/second where each holds a DB connection for 30 seconds still creates **300 concurrent requests**.
- **Timeouts/deadlines** prevent unbounded resource retention.
- **Circuit breaker** temporarily stops calling failing downstreams to avoid amplifying incidents.
- **Bounded queue** works only if clients tolerate delay or an async model is defined.

Separate **normal traffic quotas** from **retry traffic**. If clients auto-retry both 429 and 503 across multiple layers, 100 requests can multiply into hundreds of new attempts. Retry policies must bound **attempts, total time, jitter, Idempotency-Key**, and consider how many tokens retries consume.

**Rate limits do not replace idempotency.** Two identical POSTs may both be allowed by the token bucket yet create two orders. Use unique business keys/`Idempotency-Key` plus transactions for data integrity, and rate limiters for load protection. Conversely, an idempotent request might still receive 429 under overload; servers need a policy addressing stored-result replays so clients are not forced into useless waits or excessive quota burn.

### Interaction with caching

GET cache hits at a CDN/gateway often never reach the service. Thus service-level limits measure **origin requests**, not all user activity. If policy aims to bound total traffic or public abuse, enforce guards at the edge before cache or structure multi-tier limits. Never cache user-specific responses under a shared key across tenants; both cache and limiter must respect authentication, `Vary`, and security policies.

## 12. Security and cross-tenant fairness

A mathematically sound algorithm using **untrusted identity keys** still enables bypasses or denial-of-service against other users.

| Context | Appropriate limit key | Avoid |
| --- | --- | --- |
| Authenticated Bearer API | Trusted issuer + tenant + principal/client + route group | Raw tokens, `tenantId` from JSON |
| API key | **Verified** key ID + tenant | Storing plaintext API secrets in Redis/logs |
| Login/password reset | Global + IP/network + controlled account identifier | Single IP bucket that blocks entire NAT networks |
| Public API | Global + valid network/device signals | Trusting client-sent `X-Forwarded-For` |
| Exports/admin | Actor + tenant + action/cost + concurrency | Sharing general GET rate with high-cost operations |

Behind a proxy, extract IP only from a configured **trusted proxy chain**. `Forwarded`/`X-Forwarded-For` headers from the Internet can be forged to create infinite buckets or exhaust a victim's quota. For IPv6, NAT, and mobile networks, design suitable grouping instead of equating one IP to one person.

**Denial-of-wallet:** an unauthorized client might attempt to use another tenant's name to burn that tenant's budget. Verify principal/tenant, separate **security-attempt limits** from **business quotas**, and carefully order authorization checks vs. limiters. Using raw URLs/queries/resource IDs as Redis keys also creates **key explosion** risk; use route templates, versioned key prefixes, max key counts/TTLs, and never let arbitrary IDs spawn new policy buckets.

Tenant A's API limits must never leak to Tenant B via headers or response bodies. Limit logs must mask tokens and IP/PII per policy; metric labels should use route group/tier/status rather than a label per user. Service-account exemptions must have an owner, expiration, scope, and global guard—never unlimited bypass simply for being “an internal service.”

**Redis outage:** pick fail-closed/bounded fallback based on threat model. For login, token issuance, or high-cost business flows, never fall back to unlimited on Redis error. For public GETs, a local emergency limiter with degraded alerts may be used, noting limits are **no longer cluster-accurate**.

## 13. Observability and controlled policy changes

Metrics to monitor:

- Accepted/rejected rate by **route group, tenant tier, and policy version**.
- Retry-After distribution, early-retry client rate, and 429/503 errors.
- Redis latency, timeouts, memory, key counts, script failures, and failovers.
- P95/p99 request latency, connection pool wait, and concurrency/bulkhead occupancy.
- Queue length, job age, TTL/evictions, and retry amplification.

If 429s rise while downstream sits idle, limits may be too tight. If 429s are low while p99/DB saturation spikes, inspect concurrency, queues, costs, and global caps. When testing new policies, run **shadow mode** (compute decisions without blocking) followed by canaries; shadow mode must not mutate real quota state and deprive clients.

Changes to **B/r/cost** require versioning and bucket migration rules. If one instance enforces old thresholds while another enforces new ones, outcomes diverge; plan rollouts, rollbacks, and state-transition tests.

## 14. Testing: clocks, concurrency, HTTP, and real Redis

### Unit testing the token bucket without sleep

~~~java
@Test
void burstAndRefillArePredictable() {
    LocalTokenBucket bucket =
        new LocalTokenBucket(10.0, 2.0, 0L);

    for (int i = 0; i < 10; i++) {
        assertTrue(bucket.tryConsume(1.0, 0L).allowed());
    }

    LimitDecision denied = bucket.tryConsume(1.0, 0L);
    assertFalse(denied.allowed());
    assertEquals(500L, denied.retryAfterMillis());

    assertFalse(bucket.tryConsume(
        1.0, 250_000_000L).allowed());
    assertTrue(bucket.tryConsume(
        1.0, 500_000_000L).allowed());
}
~~~

Also test **backward clock jumps**, cost = capacity, cost > capacity, refilling without exceeding B, fractional tokens, and idle TTLs. For sliding log, test two requests in the same millisecond with different member IDs; for sliding counter, skew traffic at window start/end to measure approximation error.

### Concurrency test within one JVM

~~~java
@Test
void simultaneousCallsNeverSpendBeyondCapacity()
        throws Exception {

    LocalTokenBucket bucket =
        new LocalTokenBucket(10.0, 1.0, 0L);
    ExecutorService pool =
        Executors.newFixedThreadPool(16);
    CountDownLatch start = new CountDownLatch(1);

    try {
        List<Future<Boolean>> results = new ArrayList<>();
        for (int i = 0; i < 100; i++) {
            results.add(pool.submit(() -> {
                start.await();
                return bucket.tryConsume(1.0, 0L).allowed();
            }));
        }
        start.countDown();
        long passed = 0;
        for (Future<Boolean> f : results) {
            if (f.get()) passed++;
        }
        assertEquals(10L, passed);
    } finally {
        pool.shutdownNow();
    }
}
~~~

This test only proves thread safety for **one object/JVM**. Run integration tests against real Redis (e.g., Testcontainers), multiple API nodes, and a shared key; verify total admitted never exceeds capacity simultaneously. Test Redis failover, key expiration, policy changes, high latency, and cross-slot two-key errors rather than mocking Redis to always succeed.

### HTTP testing with MockMvc

Using Spring Boot/Security test with the registered interceptor and mocked `AdmissionPolicy`:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrdersLimitHttpTest {
    @Autowired MockMvc mvc;

    @MockBean AdmissionPolicy admission;
    @MockBean TrustedTenantResolver tenants;

    @Test
    void limitExceededReturns429() throws Exception {
        given(tenants.requireTenant(
            any(Authentication.class))).willReturn("tenant-a");

        given(admission.acquire(
            "orders-read", "tenant-a", "sub-a", 1.0))
            .willReturn(new LimitDecision(false, 1500L, 0.0));

        mvc.perform(get("/api/v1/orders")
                .with(jwt()
                    .jwt(j -> j.subject("sub-a"))
                    .authorities(
                        new SimpleGrantedAuthority(
                            "SCOPE_orders:read"))))
            .andExpect(status().isTooManyRequests())
            .andExpect(header().string("Retry-After", "2"))
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.parseMediaType(
                    "application/problem+json")))
            .andExpect(jsonPath("$.status").value(429))
            .andExpect(jsonPath("$.code")
                .value("RATE_LIMIT_EXCEEDED"));
    }
}
~~~

This is a **Spring Boot 3.x skeleton** requiring matching imports, JUnit/Mockito, and security route configuration. Newer Boot versions may use different mock annotations; **`jwt()` in `spring-security-test` does not validate JWT signature/issuer/audience**, so test the decoder separately. A single 429 test proves interceptor/HTTP mapping, not multi-instance Redis atomicity.

| Integration case | Expectation |
| --- | --- |
| 10 immediate requests and 11th request | Exactly 10 accepted when B=10; 11th rejected |
| Fixed window near boundary | Quantifies near-2L bursts over a short span |
| Sliding log / duplicate timestamps | No undercounting from duplicate members |
| Sliding counter skewed traffic | Error measured and within policy tolerance |
| 100 concurrent requests via Redis | Atomic admission on shared bucket |
| Two tenants and two users | No cross-charging or data leakage |
| Missing token, missing scope, CORS preflight | Proper 401/403/CORS; never replace security with 429 |
| Rate-limited API response | Valid Retry-After, JSON Problem Details, no-store |
| POST timed out then retried | Preserves Idempotency-Key; no duplicate resource |
| Redis outage/failover, clock skew | Correct failure policy; no unintended unlimited access |
| Many keys/TTL/idle eviction | No premature resets or memory leaks |
| Full queue, job cancellation | No leaked tasks/connections; 202 only after durable enqueue |

Load tests must be bounded and run in authorized environments. Measure rate, burst, concurrency, and attempt counts—not just throughput. For WebFlux, test reactive schedulers and backpressure separately; these examples target Spring MVC.

## 15. Exercise: three-instance Orders and Reports system

A Spring MVC system has **3 API instances**, shared Redis, and a database pool of 60. Routes:

- **GET /api/v1/orders:** dashboard needs legitimate bursts; cache hits possible.
- **POST /api/v1/orders:** creates orders with side effects and **Idempotency-Key**.
- **POST /api/v1/reports:** creates heavy jobs, returns 202, uses a bounded queue.
- **POST /api/v1/auth/login:** unauthenticated caller, credential-stuffing risk.

Complete the following:

1. Select token bucket, leaky queue, or fixed/sliding window per route; explain accuracy, fairness, burst, and cost.
2. Simulate **B=10, r=2/s** with 12 requests at t=0, then requests at t=0.25 and t=0.5. Compute accepted requests and Retry-After.
3. Design Redis keys by trusted tenant/principal/route group and global quota. Analyze source IP handling for login.
4. Write a Java/Spring interceptor returning **429 + Retry-After + application/problem+json**; preserve 401/403, OPTIONS preflight, and token isolation.
5. Implement an atomic Lua bucket; evaluate TTL, heavy costs, Redis Cluster, failover, and fail-closed/bounded fallbacks.
6. Design the report queue: bounded capacity, μ jobs/s, operation resource, and cancellation; return 202 only when durably persisted.
7. Write at least **10 tests**: burst, refill, fixed boundary, sliding approximation, concurrency, auth/tenant, 429, Redis outage, and POST retry.
8. Propose metrics, canary rollout, and rollback when a new limit triggers unexpected 429s.

**Deliverables:** policy table, formulas, HTTP transcript, Java/Spring code, Redis script, test matrix, and an ADR outlining trade-offs.

## 16. Checklist and conclusion

| Question | Criterion |
| --- | --- |
| Are limiter keys trustworthy? | Tenant/principal/route group from auth, not raw headers |
| Are thresholds defined? | Clear B, r, cost, window, burst, and policy version |
| Does the algorithm fit? | Token bucket for bursts; queue shaper for async; windows for quotas |
| Atomic across instances? | Redis Lua or equivalent, with clear consistency policy |
| Is active load bounded? | Concurrency, timeouts, bounded queues, circuit breakers |
| Is HTTP semantics right? | 429, Retry-After, Problem Details; never confused with 401/403/503 |
| Are POST retries safe? | Idempotency-Key and transactional/reconciled persistence |
| Measured and tested? | Clock-controlled, concurrent, Redis, MockMvc, canary |

**Conclusion:** **Token buckets** allow bounded bursts while maintaining an average rate; **queue-based leaky buckets** smooth work at the cost of latency; **fixed/sliding windows** count requests over time trading off boundary behavior, memory, and precision. A reliable rate limiter requires **verified identity, atomic updates, proper HTTP contracts, complementary overload limits, and concurrency testing**—not merely an in-memory counter.





