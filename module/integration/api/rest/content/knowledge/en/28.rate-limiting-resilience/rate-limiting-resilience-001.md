# Rate limiting, quota, and concurrency limits

A reporting API can serve 100 requests/second when each query takes only 20 ms. But at the same rate, if a query takes 10 seconds, the system can have around 1,000 requests waiting, exhausting the connection pool or memory. Conversely, a customer sending very few requests where each request exports 500,000 rows of data can still consume more than the allowed budget. **Rate limiting, quota, and concurrency limits solve three different problems**: arrival rate, total usage entitlement, and the number of in-flight jobs occupying resources.

This lesson belongs to the **Rate limiting and resilience** chapter of the **INTEGRATION_API_REST** module. We apply these concepts to REST APIs with clear resources, URIs, HTTP methods, and statuses; implement them with Java/Spring, Redis, and databases; and combine security, idempotency, error responses, testing, and monitoring.

## 1. Objectives and three types of limits

After this lesson, you will be able to:

1. Distinguish **rate limit**, **quota/usage budget**, and **concurrency limit (bulkhead)**; set limits by actor, tenant, endpoint, and cost.
2. Compare **fixed window, sliding window, token bucket, leaky bucket** and choose an algorithm based on burst/fairness.
3. Design admission control at the gateway/service and protect usage invariants in the database.
4. Implement an **atomic limiter with Redis Lua**, use **Semaphore** in Spring for local resources, and understand multi-replica limitations.
5. Return **429 Too Many Requests**, **Retry-After**, 503, and Problem Details semantically; distinguish rejection from a failing dependency.
6. Handle bounded queues, leases, timeouts/cancellation, idempotency, and fail-open/fail-closed policies.
7. Test multiple clients/tenants, concurrent contention, Redis failures, clock skew, retry storms, and false positives.

| Mechanism | Common unit | Example | What it does not solve by itself |
|---|---|---|---|
| **Rate limiting** | Requests/second, requests/minute, or tokens/second | 30 searches/minute/user | Very large total cost per single request |
| **Quota** | Total operations, bytes, SMS, money, or compute units | 2 GiB exported data/day/tenant | Bursts that immediately overload the service |
| **Concurrency limit** | Number of running requests/jobs or permits | Maximum 4 RUNNING export jobs/tenant | Continuous sequential requests exceeding a budget |

Example combined policy for a reporting API: each user gets **60 attempts/minute**, each tenant is capped at **10,000 cost units/day**, and the entire cluster processes only **20 concurrent exports**. These numbers are **illustrative assumptions**, not universal safe thresholds; they must be tuned to actual SLOs and capacity.

### 1.1. Little's Law helps explain concurrency pressure

In steady state, the average number of requests in the system is approximately:

\[
L = \lambda W
\]

where **L** is the number of requests being processed/waiting, **λ** is the average arrival rate, and **W** is the time each request spends in the system. At **100 requests/second** with each request averaging **2 seconds**, there are on average about **200 in-flight requests**. When downstream slows from 2 to 8 seconds while the arrival rate does not drop, in-flight pressure can rise rapidly even though RPS remains constant.

This is an average relationship and does **not** predict p99, bursts, or the exact limits of individual pools. You must measure actual **active requests, latency, pending queue, connection pool, CPU, heap, GC**, and downstream throughput.

## 2. Choosing limit boundaries and identity

Before choosing an algorithm, answer: **“Who uses which resource, over what time period, and what happens when the limit is exceeded?”**

| Scope | Purpose | Key considerations |
|---|---|---|
| **Global** | Protect CPU, DB, upstream APIs, or total budget | One large tenant must not push the entire service into overload |
| **Tenant/organization** | Fairness and plan compliance | Tenant must come from a verified token/identity |
| **User/actor** | Prevent a single account from sending too many requests | Legitimate users may have multiple devices |
| **Credential/client application** | Protect integration channels and billing | Tokens/keys can be reissued; do not use alone for entitlement quotas |
| **IP/network** | Reduce pre-auth abuse | NAT, proxies, and shared networks cause false positives |
| **Endpoint/operation** | Differentiate cost by function | Lightweight GET differs from billable POST export/OTP |
| **Beneficiary/resource** | Limit business entitlements | Do not trust client-asserted beneficiary IDs |

Illustrative key for a limiter: **environment + policy version + tenantId + verified userId + operation**. Identifying data should be pseudonymized/HMACed if broadly shared in Redis/metrics; never put **raw JWTs, session IDs, emails, or phone numbers** into logs and keys. Authenticate and resolve the tenant **before applying per-tenant quotas**; pre-auth can use separate quotas by network/OTP destination and a shared budget.

**IPs from X-Forwarded-For are not inherently trustworthy**: only use them when the edge ingress/proxy strips client-supplied headers and establishes a trusted proxy chain; do not build rate limiters based on client-asserted IPs. An IP is not proof of a single person: blocking all users behind a NAT because one person spams is bad policy.

### 2.1. Limits do not replace authorization

Even a request that has not exceeded any limit must still pass checks for **scope/role, tenant, owner, and resource state**. Conversely, a completely valid token can still send too many requests or occupy thousands of slots. For high-value entitlements, enforce quotas by **verified beneficiary** rather than solely by JWT or IP count.

Per-user limits must also account for **attackers intentionally exhausting a victim's quota** with repeated password-reset/OTP requests. Use cooldowns and anti-abuse policies that separate unauthenticated requests from authenticated users; appeal workflows must avoid being abused as a DoS vector.

## 3. Rate limit algorithms and fairness

### 3.1. Fixed window counter

Divides time or counts from the first request into windows, allowing at most **N requests/window**. Redis **INCR + TTL** is easy to implement and low-cost, but at the boundary between two windows, an actor can generate nearly **2N requests in a short span**. Epoch-aligned windows allow many clients to reset simultaneously; windows starting from the first request reduce synchronized resets but still allow bursts across individual boundaries.

### 3.2. Sliding window

**Sliding log** stores event timestamps and counts within a sliding interval, providing tighter limits closer to reality at the cost of higher memory/CPU and record cleanup. **Sliding window counter** interpolates between two time buckets to lower cost, but it is only an approximation; when strict fairness is required, test boundary errors.

### 3.3. Token bucket

A bucket has **capacity B**, and tokens are replenished at rate **r tokens/second** up to B; each request consumes tokens equal to its cost. It allows a small burst while maintaining an average rate. For example, B=20 and r=5/s allows a burst of up to 20 requests after an idle period, then roughly 5 requests/s in steady state. **This does not mean 20 requests run concurrently**.

Token bucket supports **weighted cost**: GET item uses 1 token, while a large report export uses many tokens. Define weights based on actual resource usage, prevent clients from self-reporting cost, and handle cases where actual cost is only discovered after execution.

### 3.4. Leaky bucket or bounded queue

Smooths processing rate by placing requests into a queue and draining at a steady pace. If the queue is unbounded, rising requests cause **latency, RAM, and deadlines** to grow without bound: the system shifts from overload errors to crashing from memory exhaustion. Set **max queue length, wait timeout, fairness, and early rejection policies**.

| Goal | Candidate | Reason |
|---|---|---|
| Simple per-user limit with low overhead | Fixed window | Easy to operate, tolerates boundary bursts |
| Fairness over a rolling 60 seconds | Sliding log/counter | Reduces boundary exploitation |
| Short UX bursts with average rate limit | Token bucket | Fits interactive user traffic |
| Protecting downstream with steady processing rate | Leaky bucket/bounded queue | Smooths load, though wait latency must be bounded |

Do not pick the same algorithm for every route just because a library provides it out of the box. **Limit, burst, concurrency, and queue** values must be designed together along cost boundaries.

## 4. Multi-layered admission control

~~~mermaid
flowchart LR
    C["HTTP client"] --> G["Gateway: TLS, global body/rate"]
    G --> A["Spring Security: identity/scope"]
    A --> R{"Actor/tenant rate budget"}
    R -->|exceeded| E["429 + Retry-After"]
    R -->|allowed| Q{"Quota / cost budget"}
    Q -->|no entitlement| B["409/422 per contract"]
    Q -->|available| S{"Bulkhead: in-flight permits"}
    S -->|full| O["429/503 by cause"]
    S -->|available| D["Business service + DB/queue"]
    D --> F["Response + metrics"]
~~~

The **gateway** protects general load before requests consume expensive resources; the **security filter** verifies identity; the **service** calculates entitlement/cost; the **bulkhead** protects connections/workers; and the **database** enforces invariants. Not every system must have all layers in this exact order; checking the **idempotency record** for completed requests must be placed sensibly so replays do not incur new costs/entitlements without opening a path for replay spam.

**Early rejection (load shedding)** can be better than accepting every request and letting it time out after 20 seconds. Blocking closer to the overload source avoids wasted work. However, fairness must also be protected: one large tenant must not consume all global permits and starve others; you can use **global + per-tenant bulkheads** and policy-reserved capacity.

### 4.1. Queues and asynchronous jobs

For a POST creating an export job: **202 Accepted** is only valid once the system has **durably persisted the job/operation** for the client to track. Before that, check the **active job quota**, total bytes/cost, and queue capacity. If the queue is full or the job store fails, do not return a fake 202; return an appropriate overload/dependency error, potentially **503**. Return **Location: /v1/jobs/{id}** per contract, then manage state transitions **QUEUED → RUNNING → COMPLETED/FAILED/CANCELLED**, TTL, and cleanup.

## 5. Redis: atomic limiter across multiple instances

A **ConcurrentHashMap** counter on each Spring instance only limits per process. With five replicas, a user can receive multiples of the intended limit as the load balancer distributes requests. Redis or a centralized rate-limit service checks the **same key across all instances**. Of course, Redis does not make the network exactly-once, and failover/partition scenarios still require explicit policies.

### 5.1. Fixed window with Lua

Suppose we enforce **10 requests/60 seconds** starting from the first request in the window, per **actor + operation**. Lua updates the counter and reads the TTL in **a single Redis call**:

~~~lua
-- KEYS[1]: server-generated, pseudonymized key.
-- ARGV[1]: TTL in milliseconds.
local n = redis.call('INCR', KEYS[1])
if n == 1 then
    redis.call('PEXPIRE', KEYS[1], tonumber(ARGV[1]))
end
local ttl = redis.call('PTTL', KEYS[1])
return {n, ttl}
~~~

**Atomic INCR and PEXPIRE in Lua** prevents a process crash after incrementing the counter but before setting the TTL. If **n ≤ 10**, allow; if **n > 10**, return 429 and suggest a wait duration matching the TTL. **Rejected requests are still counted** under this policy to curb spam; if you need to limit “successful calls,” use a separate quota in the service/DB.

Spring Data Redis example:

~~~java
import java.util.List;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.stereotype.Component;

record RateDecision(boolean allowed, long retryAfterSeconds) {}

@Component
class RedisRequestLimiter {
    private static final long LIMIT = 10;
    private static final long WINDOW_MS = 60_000;
    private static final String LUA = """
            local n = redis.call('INCR', KEYS[1])
            if n == 1 then
                redis.call('PEXPIRE', KEYS[1], tonumber(ARGV[1]))
            end
            local ttl = redis.call('PTTL', KEYS[1])
            return {n, ttl}
            """;

    private final StringRedisTemplate redis;
    private final DefaultRedisScript<List> script;

    RedisRequestLimiter(StringRedisTemplate redis) {
        this.redis = redis;
        this.script = new DefaultRedisScript<>();
        this.script.setScriptText(LUA);
        this.script.setResultType(List.class);
    }

    RateDecision check(String trustedOpaqueKey) {
        // trustedOpaqueKey is generated server-side from verified principal + operation.
        String key = "limit:search:v1:" + trustedOpaqueKey;
        List<?> result = redis.execute(script,
                List.of(key), String.valueOf(WINDOW_MS));
        if (result == null || result.size() != 2) {
            throw new LimiterUnavailable();
        }
        long count = ((Number) result.get(0)).longValue();
        long ttlMs = ((Number) result.get(1)).longValue();
        if (ttlMs < 0) {
            throw new LimiterUnavailable();
        }
        long waitSeconds = Math.max(1, (ttlMs + 999) / 1000);
        return new RateDecision(count <= LIMIT,
                count <= LIMIT ? 0 : waitSeconds);
    }
}

class LimiterUnavailable extends RuntimeException {}
~~~

This is **a fixed-window limiter**, not a token bucket. Atomicity is guaranteed for **a single script on a single Redis primary at execution time**; failover can lose un-replicated updates, and Redis Cluster requires keys used in the same script to map to the same slot. When a window expires, using a script with **PTTL near 0** can allow retries right at the boundary; clients still need backoff/jitter to avoid load spikes.

**Do not accept self-reported keys in HTTP headers.** Construct keys from verified user/tenant and route template, optionally using **HMAC** to avoid exposing PII. Set TTLs on all limiter keys, bound cardinality, and monitor memory. With millions of unique keys generated by an attacker, Redis itself can suffer exhaustion; validate inputs and enforce pre-auth admission at the edge.

### 5.2. Integrity versus availability

When Redis is unavailable, you face a choice between **fail-open or fail-closed**:

- For **public catalog GETs**: you may allow a conservative fallback from the gateway, emit metrics, and alert, if the risk is acceptable.
- For **paid SMS sending, limited-stock purchases, voucher claims**: do not allow consuming value if the mandatory limiter/quota cannot be verified; return an infrastructure error such as **503**, rather than falsely reporting 429 as if the user exceeded their limit.
- For **replaying already-committed idempotent results**: you may return the stored result if safely verified from the operation store per contract, without creating new side effects.

Policies must be approved before an incident, with tests and runbooks; do not silently fall back to local counters that produce different limits across replicas. Configure Redis timeouts shorter than the **request deadline**; the limiter must not block all threads waiting on Redis until the entire service runs out of resources.

## 6. Quota: usage limits with business value

A rate limiter answers “how many attempts?” A **quota** answers “how much entitlement or resource can be used?” A tenant might be allowed to export **2 GiB of data/day** even with only three POSTs; a customer might receive **one voucher/campaign** even when sending requests slowly; an account might be capped at **ten active jobs**. Quotas can have **billing cycles, timezones, rollover, top-ups, and refund policies on job failure**, all of which must be published in the contract.

### 6.1. Cost reservation and settlement

For expensive exports whose exact cost is only known after execution:

1. Estimate the **maximum allowed cost** from server-side data; do not trust a client's **estimatedCost** field.
2. Within a transaction, **reserve** sufficient budget via a conditional update, recording the operation ID, unit price, and TTL.
3. Run the job only after it is durably persisted; track actual usage against byte/CPU/time caps.
4. On success, **settle** the actual cost; on failure/cancellation per policy, **release the unused portion** exactly once.
5. Crashed workers are handled by a reconciler; do not leave reservations “hanging” indefinitely.

You do not necessarily refund every quota if the API already consumed resources even though the client disconnected; policies for **charge-on-attempt, charge-on-success, or charge-on-usage** must be clear and consistent. Clients must not be able to issue new requests to reclaim quota simply by dropping connections.

### 6.2. Atomic updates in the DB

A straightforward way to deduct granted quota before creating a job:

~~~sql
-- :cost > 0 is validated server-side before the transaction.
UPDATE tenant_budgets
   SET remaining_units = remaining_units - :cost
 WHERE tenant_id = :tenant_id
   AND period_id = :period_id
   AND remaining_units >= :cost;
~~~

Only when **affected rows = 1** should the reservation/job be created **in the same DB transaction**. Two concurrent requests competing for the last portion of quota cannot both overdraw if the operation is atomic. Add a **unique constraint on (tenant_id, operation_id)** or an idempotency record so retries do not deduct twice. Never do `SELECT remaining; if (enough) UPDATE` without concurrency protection.

If the budget counts **successful calls**, do not treat Redis INCR as the source of truth: use a **ledger + constraints** to enable auditing, adjustments/refunds, and duplicate event handling. A single DB transaction does not automatically span payments at a PSP or message brokers; use a **transactional outbox, operation ID, and idempotent consumer** when effects cross system boundaries.

### 6.3. Exhausted quota vs. system overload

An exhausted plan quota can be represented by **403** for missing entitlement, **409** for a limit-state conflict, or **422** when the request cannot be processed under the business contract. You do not have to return **429** if waiting a few seconds will not fix it. Conversely, rapid requests exceeding a per-minute cap use **429**; a server out of capacity through no fault of a single actor can use **503**.

## 7. HTTP contract when rejecting requests

~~~http
GET /v1/reports?limit=20 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 34
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/rate-limited",
  "title": "Too many requests",
  "status": 429,
  "detail": "Try again later.",
  "code": "RATE_LIMITED"
}
~~~

**429** indicates the client sent too many requests within a time window under policy; **Retry-After** in HTTP can be **delay-seconds or an HTTP-date**. Do not return 429 with a Retry-After exceeding the contract's supported wait window; clients still need jitter/budgets. If emitting headers indicating **limit/remaining/reset**, clearly document their names, scopes, units, algorithm, and how they behave under multi-layer limits. **Limit headers do not grant extra rights beyond business quotas**.

| Cause | Typical status | What the client should do |
|---|---|---|
| Unauthenticated | **401** + appropriate WWW-Authenticate | Re-authenticate |
| Missing scope/permission | **403**, or 404 when hiding resource | Do not blindly retry |
| Body too large | **413 Content Too Large** | Reduce payload size |
| Actor/tenant rate limit | **429** | Wait Retry-After/budget, reduce rate |
| Insufficient business quota/plan | **409/403/422** per contract | Modify request/upgrade plan/wait for new period if allowed |
| Service overload or broken limiter | **503** | Backoff, bounded retry if safe |
| Stale If-Match | **412** | Re-read version, resolve conflict |
| Reused Idempotency-Key with different payload | **409** per contract | Do not change payload under the same key |

**Retry-After does not guarantee the next attempt will succeed**: limits may apply concurrently at user, tenant, global, and downstream levels. Even for an **idempotent GET**, mass retries still cause a thundering herd. For a POST creating an order, 429/503/timeout does not prove the previous attempt failed to commit; use a **scoped Idempotency-Key with payload fingerprint** or a status lookup endpoint to prevent duplicates.

## 8. Concurrency limits: bulkhead and backpressure

**Concurrency limits** control the number of **actively executing** tasks, rather than counting arriving requests over time. If each task holds a DB connection or waits on an HTTP dependency, the in-flight count must stay below actual capacity with **headroom** for health checks, admin, retries, and critical flows.

Example: an upstream supports at most **40 connections**, and four service replicas call it concurrently. Setting **40 permits per replica** is wrong: total concurrency could reach 160. Granting **8 permits/replica** keeps evenly distributed load around 32 calls, but autoscaling or skewed traffic still requires a **global limit** or upstream-side admission. A process-local limit is only a **local bulkhead**—useful, yet insufficient to prove cluster-wide contract compliance.

### 8.1. Java Semaphore for synchronous tasks

~~~java
import java.util.concurrent.Semaphore;
import org.springframework.stereotype.Service;

class BulkheadFull extends RuntimeException {}

interface ReportEngine {
    ReportView generate(VerifiedActor actor, ExportRequest input);
}

@Service
class SynchronousReportRunner {
    private final Semaphore permits = new Semaphore(8, true);
    private final ReportEngine engine;

    SynchronousReportRunner(ReportEngine engine) {
        this.engine = engine;
    }

    ReportView run(VerifiedActor actor, ExportRequest input) {
        if (!permits.tryAcquire()) {
            throw new BulkheadFull();
        }
        try {
            return engine.generate(actor, input);
        } finally {
            permits.release();
        }
    }
}
~~~

The illustrative code assumes **VerifiedActor, ExportRequest, ReportView** are defined in the domain. **tryAcquire()** rejects immediately when full, avoiding unbounded request queuing. **finally** releases the permit even if the business method throws an exception. Setting **fair=true** provides relatively fair ordering within the process, not fairness across tenants or the cluster.

**Semaphore does not account for requests QUEUED at the gateway, in the DB pool, downstream, or on other replicas.** If the engine runs a long task after returning HTTP 202, tie state/permits to the **job lifecycle** rather than releasing immediately after job creation. Use thread pools/queues with explicit capacity; do not rely on creating more virtual threads to bypass real resource limits.

### 8.2. With WebFlux, release permits even on cancel

Do not place **Semaphore.acquire()** or **Thread.sleep()** on the Reactor event loop. An illustrative non-blocking approach using **tryAcquire()**:

~~~java
import reactor.core.publisher.Mono;
import java.util.concurrent.Semaphore;

class ReactiveBulkhead {
    private final Semaphore permits = new Semaphore(8);

    <T> Mono<T> guard(Mono<T> work) {
        return Mono.defer(() -> {
            if (!permits.tryAcquire()) {
                return Mono.error(new BulkheadFull());
            }
            return Mono.defer(() -> work)
                    .doFinally(signal -> permits.release());
        });
    }
}
~~~

This snippet holds the permit **for the subscription lifecycle**, covering complete, error, or cancel. However, **HTTP cancellation does not guarantee the remote server stopped or a PSP has not committed**; if guarding an external task outside the process, release the permit/job record when the work is confirmed finished rather than treating client disconnect as completion. For long-lived streams like SSE, a subscription can hold a permit for a long time: design dedicated connection quotas, heartbeats, max session durations, and cleanup.

### 8.3. Cluster-wide concurrency limits

In the DB, you can maintain an active job counter and update it when **accepting an actual job**:

~~~sql
UPDATE tenant_job_limits
   SET active_jobs = active_jobs + 1
 WHERE tenant_id = :tenant_id
   AND active_jobs < max_active_jobs;
-- affected_rows = 1: one slot acquired.
~~~

In the same transaction, create a **job/lease record** with a unique operation ID. When the job transitions validly from **RUNNING/QUEUED → COMPLETED/FAILED/CANCELLED**, conditionally update state to **release the slot once**. If a worker crashes, leases have an **expiry/heartbeat**, and a reconciler must verify the job is truly no longer running before reclaiming it; if an old worker comes back, use a **fencing token/version** to prevent two workers from writing results.

Simple Redis **INCR then DECR** is **insufficient** for distributed permits: worker crashes or network partitions can leave counters stuck. Use a distributed semaphore with proven leases/owners, fencing, and cleanup, or DB-backed active-job records when correctness is critical. If queued jobs consume no processing resources, you can set separate limits for **queued** and **running**.

## 9. Spring REST: combining actor limits with HTTP responses

A report-reading API must be protected by **Spring Security before applying identity-based rate limits**. The code below connects the previous parts at the HTTP boundary, while **JWT issuer/audience validators, verified actor resolvers, repositories, and metrics** must be properly configured.

~~~java
import java.util.List;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

record VerifiedActor(String tenantId, String userId, String opaqueLimitKey) {}
record ReportSummary(String id, String title) {}

interface VerifiedActorResolver {
    VerifiedActor fromValidatedJwt(Jwt jwt);
}

interface ReportService {
    List<ReportSummary> findVisible(VerifiedActor actor, int limit);
}

class TooManyRequests extends RuntimeException {
    final long retryAfterSeconds;
    TooManyRequests(long seconds) { this.retryAfterSeconds = seconds; }
}

@RestController
class ReportController {
    private final VerifiedActorResolver actors;
    private final RedisRequestLimiter limiter;
    private final ReportService reports;

    ReportController(VerifiedActorResolver actors,
            RedisRequestLimiter limiter, ReportService reports) {
        this.actors = actors;
        this.limiter = limiter;
        this.reports = reports;
    }

    @GetMapping("/v1/reports")
    ResponseEntity<List<ReportSummary>> list(
            @AuthenticationPrincipal Jwt jwt,
            @RequestParam(defaultValue = "20") int limit) {
        if (limit < 1 || limit > 100) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Invalid limit");
        }
        VerifiedActor actor = actors.fromValidatedJwt(jwt);
        RateDecision decision = limiter.check(actor.opaqueLimitKey());
        if (!decision.allowed()) {
            throw new TooManyRequests(decision.retryAfterSeconds());
        }
        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(reports.findVisible(actor, limit));
    }
}
~~~

**opaqueLimitKey** must be computed **server-side** from tenant + actor + operation, never taken from client query parameters/headers. `findVisible` must continue to verify **ownership/tenant**; if unauthorized, return 403/404 per policy rather than returning someone else's report just because the limiter allowed the call.

Error handler component:

~~~java
import java.net.URI;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class LimitProblemAdvice {
    @ExceptionHandler(TooManyRequests.class)
    ResponseEntity<ProblemDetail> tooFast(TooManyRequests ex) {
        ProblemDetail p = ProblemDetail.forStatusAndDetail(
                HttpStatus.TOO_MANY_REQUESTS, "Try again later.");
        p.setType(URI.create(
                "https://api.example.test/problems/rate-limited"));
        p.setTitle("Too many requests");
        p.setProperty("code", "RATE_LIMITED");
        return ResponseEntity.status(HttpStatus.TOO_MANY_REQUESTS)
                .contentType(MediaType.valueOf("application/problem+json"))
                .header(HttpHeaders.RETRY_AFTER,
                        Long.toString(ex.retryAfterSeconds))
                .header(HttpHeaders.CACHE_CONTROL, "no-store")
                .body(p);
    }

    @ExceptionHandler(LimiterUnavailable.class)
    ResponseEntity<ProblemDetail> unavailable(LimiterUnavailable ex) {
        ProblemDetail p = ProblemDetail.forStatusAndDetail(
                HttpStatus.SERVICE_UNAVAILABLE,
                "Admission control is temporarily unavailable.");
        p.setProperty("code", "ADMISSION_UNAVAILABLE");
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
                .header(HttpHeaders.CACHE_CONTROL, "no-store")
                .body(p);
    }
}
~~~

In a real application, **SecurityFilterChain** requires a valid JWT with **SCOPE_reports:read**, verifies audience/issuer, and secures other routes. The code above cannot run standalone without real beans/dependencies; it illustrates the responsibility boundary **controller – limiter – service – error advice**. When using **cookie sessions** instead of bearer-only tokens, CSRF protection is required for write operations; rate limits **do not replace CSRF, authentication, or authorization**.

**429 should not mask Redis/DB errors.** If the limiter times out, 503 errors need dedicated logging/tracing and error budgets without marking the actor as abusive. If responses are cached, rate-limit metadata containing private data must follow cache policies; for user-specific data, **Cache-Control: no-store** is usually safer.

## 10. Retries, cancellation, and client-side limits

**Rate limiting is a two-way contract**: the server actively rejects requests exceeding capacity, and the client must respect Retry-After and self-pace its call rate. If thousands of clients all retry at exactly 60 seconds, load spikes at a single instant; apply **jitter, exponential backoff, max retry counts, and deadlines**. Especially if the gateway, service, and SDK each retry independently, attempts can multiply.

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 10
Content-Type: application/problem+json

{"type":"about:blank","title":"Service temporarily unavailable","status":503}
~~~

**Retry-After** on a 503 suggests a recovery window, not a guarantee of success. Clients should not retry **401, 403, 400**, and must not automatically retry non-idempotent operations after a timeout based solely on status. Bounded retries are fine for GET, though results may legitimately change between attempts; for POST, you need an operation ID and result reconciliation after a lost response.

**Cancellation is not rollback**: when a client disconnects, WebFlux may cancel the publisher or a Servlet worker may finish the request lifecycle, but background jobs, queries, or external payment side effects may already have committed. Concurrency permits for **in-flight HTTP** can be released on disconnect, whereas permits for **actual jobs** should only be released by the job state machine. Clearly define what resource each permit represents.

### 10.1. Operational metrics and alerting

Track at minimum: **allowed/rejected requests**, 429/503, remaining quota, active/queued jobs, permit utilization, wait time, Redis latency/errors, DB pool, p95/p99, CPU/memory/GC, retry rate, cancellation, and actual cost units. Separate **actor-limited** from **global-overload** to tell policy issues apart from capacity issues.

Set metric labels by **route template, policy name/version, status family, and pseudonymized tenant group**—not raw URLs containing tokens, unique request IDs, or emails. Measure **false positives** among batch partners, users with accessibility needs, and NAT networks. Support workflows need safe reason codes, policy expirations, and an appeals process without exposing Redis keys or internal detectors.

## 11. Testing the right unit of limits

| Test | Appropriate layer | Outcome to prove |
|---|---|---|
| 10 valid requests in 60 seconds, 11th request | Redis integration | 10 allowed; 11th denied with Retry-After |
| 30 concurrent requests with same key across replicas | Redis/real concurrency | Committed window capacity is not exceeded |
| Burst straddling two windows | Clock-controlled test | Quantifies fixed-window boundary error accurately |
| Two tenants using the same route | Security + Redis integration | Keys/quotas isolated; tenant A does not consume B's quota |
| Shared NAT IP | End-to-end policy | All users are not blocked solely for sharing an IP |
| Redis timeout/cluster failover | Fault injection | Fallback/503 policy applies without false 429s |
| Global semaphore out of permits | Service integration | Early rejection; no unbounded pending queue |
| Task throws exception or client cancels | Unit/reactive test | Permit released exactly once per chosen lifecycle |
| Two exports competing for last quota | DB concurrency test | No overdraw; operation record and quota commit atomically |
| Duplicate Idempotency-Key after lost response | HTTP + DB | Quota is not deducted and job is not created twice |
| Job worker crashes then restarts | Lease/fencing test | Cleanup never leaves two workers owning the same slot |
| Gateway + downstream both retrying | Load test | Total attempts stay within retry budget |

Example integration test for the Redis limiter (requires a **test Redis instance or Testcontainers**, JUnit 5, and an isolated Spring context—never use production Redis):

~~~java
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
class RedisRequestLimiterIT {
    @Autowired RedisRequestLimiter limiter;

    @Test
    void rejectsEleventhAttemptWithinWindow() {
        String isolatedKey = "test-" + UUID.randomUUID();
        for (int i = 0; i < 10; i++) {
            assertTrue(limiter.check(isolatedKey).allowed());
        }
        RateDecision rejected = limiter.check(isolatedKey);
        assertFalse(rejected.allowed());
        assertTrue(rejected.retryAfterSeconds() >= 1);
        assertTrue(rejected.retryAfterSeconds() <= 60);
    }
}
~~~

This test proves **one key** in one Redis is limited to the right **sequential** count; it does **not** yet prove atomicity under multi-instance races or cross-tenant fairness. Use a barrier to trigger multiple concurrent clients, measure allowed requests at the DB/HTTP layer, and run with production-like connection pools. For quotas, assert **remaining is non-negative, no two reservations share an operationId, and job table counts match**, rather than checking HTTP 429 alone.

With **MockMvc + spring-security-test**, verify tokenless requests return **401**, insufficient scopes return **403**, other tenants' resources do not leak, and over-budget actors receive **429 + Retry-After + code**. Mock JWT tests only check filters/routes and do **not** prove signature/issuer/audience validation; add real identity or JWKS integration tests. WebFlux cancellation tests need StepVerifier or HTTP connection resets, avoiding equating a cancel signal with worker rollback.

## 12. Exercise: designing limits for an export API

A service has **4 Spring replicas**, **shared Redis**, and PostgreSQL. Each tenant gets **20,000 cost units/day**, each user gets **30 export attempts/minute**, at most **3 RUNNING jobs/tenant**, and the whole system allows at most **40 RUNNING jobs**; each export's actual cost is only known after processing. Mobile clients may retry POSTs after timeouts.

Design:

1. **Admission pipeline** from gateway, tenant authentication, rate limit, and quota reservation to job creation.
2. **Redis keys/TTL and algorithm** for 30 requests/minute, describing burst behavior near window boundaries.
3. **SQL invariants and transactions** to keep quotas non-negative and active slots within 3/40 when replicas contend concurrently.
4. **Idempotency-Key and state machine** ensuring POST retries neither create two jobs nor deduct quota twice; how to return **202 + Location**.
5. **HTTP contract** when a user exceeds rate, quota runs out, system capacity is full, Redis fails, or a worker dies.
6. **Test matrix** covering two tenants, 50 concurrent requests, Redis failure, duplicate POST, cancellation, and worker crash.

**Hint:** put rate limits in Redis and cost quotas in a **DB transaction + ledger**; per-tenant/global concurrency must be tracked in the **same coordinator** or via proper lease/fencing design. Active job limits differ from HTTP request limits. Return 429 when an actor is too fast, 503 on overload or control-plane outage, and the published business status when quota is exhausted. Retrying with the same operation ID creates no new side effects.

## 13. Checklist and references

- [ ] Distinguish rate, usage quota, concurrency, and cost, with clear units/periods.
- [ ] Limit by trusted identity, tenant, and operation; use IP only as a supplementary signal.
- [ ] Choose fixed/sliding/token bucket based on burst and fairness, not one algorithm for every route.
- [ ] Update Redis atomically with TTLs, memory budgets, and error/failover policies.
- [ ] Protect critical quotas/active jobs in the DB with conditional updates, unique keys, and transactions.
- [ ] Enforce bounded queues, deadlines, backpressure, and early admission.
- [ ] Do not confuse **429 rate**, **409/422 quota**, and **503 overload**; keep Retry-After and Problem Details consistent.
- [ ] Test POST retries/idempotency, cancellation, lease cleanup, and outbox.
- [ ] Monitor false positives, NAT, costs, p95/p99, Redis/DB pools, and retry storms.

References: **RFC 6585 (429 Too Many Requests)**, https://www.rfc-editor.org/rfc/rfc6585.html; **RFC 9110 HTTP Semantics**, https://www.rfc-editor.org/rfc/rfc9110.html; **RFC 9457 Problem Details**, https://www.rfc-editor.org/rfc/rfc9457.html; **Spring Security Reference**, https://docs.spring.io/spring-security/reference/; **Spring Data Redis scripting**, https://docs.spring.io/spring-data/redis/reference/redis/scripting.html; **Redis Lua scripts**, https://redis.io/docs/latest/develop/programmability/eval-intro/.

**Conclusion:** Rate limiting protects **request rate**, quotas protect **total usage/cost**, and concurrency limits protect **concurrent jobs**. A resilient REST API combines all three with authentication/authorization, atomic writes, retry/idempotency, backpressure, and real observability. **No standalone limiter can replace enforcing business invariants at the commit point.**
