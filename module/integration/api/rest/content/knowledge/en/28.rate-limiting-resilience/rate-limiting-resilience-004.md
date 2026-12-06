# Distributed counting and burst handling across multiple nodes

In a REST API running across multiple Java/Spring instances, a limit such as **100 requests/minute per tenant** must hold whether the load balancer routes requests to instance A, B, or C. If each instance increments a counter in local RAM, the same client can be served far beyond the policy. Conversely, if every request depends on a remote counter store, the system must also handle latency, hot keys, connection loss, clocks, and fault tolerance.

This lesson belongs to the **Rate limiting and resilience** group in the REST API design module: we will design identity- and resource-based limits, calculate bursts, perform atomic counting in Redis, integrate with Spring, return HTTP 429/`Retry-After`, and test across multiple nodes. These techniques protect CPU, connection pools, and downstream services; they **do not replace** authentication, authorization, idempotency, timeouts, or circuit breakers.

## 1. The problem: three instances, one policy

Suppose a system has three instances behind a load balancer:

~~~mermaid
flowchart LR
    C[Client / tenant T] --> LB[Load balancer]
    LB --> A[API A]
    LB --> B[API B]
    LB --> D[API C]
    A --> R[(Shared counter)]
    B --> R
    D --> R
~~~

The API contract states: **tenant T may send at most 60 requests/minute**. A common mistake is tracking per instance:

~~~java
// Illustrates a design bug: local counter per instance.
private final AtomicInteger requestsThisMinute = new AtomicInteger();

boolean allow() {
    return requestsThisMinute.incrementAndGet() <= 60;
}
~~~

If three instances each allow 60, a client can reach roughly **180 requests/minute** under balanced traffic; adding a fourth instance accidentally raises the ceiling. When an instance restarts, its counter resets to 0. Sticky sessions do not truly solve this: clients open new connections, instances get replaced, and scaling/failover happens.

**The goal of a distributed limiter** is for all nodes to agree on *one* budget under the same logical key: tenant, user, API key, route group, or a verified combination. Required accuracy must be explicit: some flows need tight enforcement; others tolerate small error margins to reduce latency.

### Commonly confused concepts

| Concept | Question answered | Example |
| --- | --- | --- |
| **Rate** | Sustainable average rate | 10 tokens/second |
| **Burst capacity** | Work accepted in one short spike | Up to 20 immediate requests when bucket is full |
| **Quota** | Budget over a longer interval | 100,000 requests/month per tenant |
| **Concurrency limit** | How many tasks run simultaneously | Max 5 heavy queries/tenant |
| **Request cost** | How many units one request consumes | Heavy report query costs 5 tokens |
| **Retry budget** | How many times a client may retry on failure | Max 2 retries, with backoff and jitter |

Rate limits typically guard arrival speed; concurrency limits guard **how many tasks hold active resources**. An API capped at 10 requests/second can still accumulate hundreds of concurrent tasks if each runs very slowly. Both limits must be designed together.

## 2. Defining policy before picking an algorithm

Let us use a consistent example for `POST /api/v1/orders` after the API authenticates the tenant:

| Property | Illustrative value | Meaning |
| --- | --- | --- |
| Bucket key | `tenantId + routeGroup=orders` | Combines all instances into one quota |
| Refill rate | **10 tokens/second** | Sustained rate |
| Capacity | **20 tokens** | Allows bursts up to 20 unit requests when full |
| Normal request cost | **1 token** | 1 order creation call |
| Complex operation cost | **5 tokens** | E.g., cross-region inventory check |
| Exhausted token result | **HTTP 429** | Tells client to wait |
| Additional concurrency cap | **5 heavy tasks/tenant** | Protects DB and downstream |

These are exercise numbers, **not Spring or Redis defaults**. In real deployments, choose rate/capacity from SLOs, downstream specs, load tests, legitimate request distributions, and product terms.

Do not interpret “10 tokens/second, burst 20” as “no single 1-second window can ever accept more than 10 requests.” When full, 20 requests can be admitted nearly simultaneously. Once drained, the bucket recovers gradually; at cost 1 and 10 tokens/second, each new token takes ~100 ms.

**Token bucket formula:**

\[
T_{\text{new}}=\min\!\left(B,\;T_{\text{old}}+r\,\Delta t\right)
\]

Here `B` is burst capacity, `r` is token refill rate, and `Δt` is time elapsed since the last update. A request of cost `c` is accepted when `T_new ≥ c`, storing `T_new − c`. If insufficient, state is not deducted; an approximate wait time is:

\[
t_{\text{retry}}=\frac{\max(0,c-T_{\text{new}})}{r}.
\]

Example: at `t=0` a 20-token bucket accepts exactly 20 cost-1 requests; the 21st is rejected. After 0.1 s roughly 1 token is available; after 1 s roughly 10 tokens are available assuming no new requests. If a client sends 30 requests **simultaneously**, at the same logical instant only the first 20 can be accepted. In real environments, Redis processes requests sequentially while time advances, so over a nonzero span slightly more than 20 may pass due to refill.

## 3. Choosing an algorithm: how much burst is acceptable?

| Algorithm | Idea | Pros | Trade-offs |
| --- | --- | --- | --- |
| **Fixed window counter** | Count within fixed intervals, e.g., each minute | Easy via `INCR` + TTL | Can double bursts across window boundaries |
| **Sliding log** | Store each request timestamp in a rolling window | Accurately expresses “N requests in the last 60s” | Memory and ops grow with request count |
| **Sliding window counter** | Estimate from current and previous windows | Low cost, smoother than fixed window | Approximate; not exact for every rolling interval |
| **Token bucket** | Refill tokens over time up to capacity | Explicit burst tuning; fits interactive APIs | Allows fast bursts up to `B`; requires synced state |
| **Leaky bucket / GCRA** | Pace arrivals against theoretical arrival time | Smooths output rate and bounds burst | Needs proper tolerance/burst definition |

Fixed-window problem example: at 100 requests/minute, a client can send 100 requests at **12:00:59** and 100 requests at **12:01:00**. Within roughly 2 seconds, 200 requests occur without exceeding either minute's counter. Token bucket avoids calendar-boundary effects like that, while **explicitly allowing bursts** up to capacity.

Match the algorithm to your API promise. If you require “at most 100 requests in *any* rolling 60-second period,” a token bucket only bounds burst/rate and does not guarantee that sliding-window invariant. You can combine multiple limits: short-term token bucket, hourly/daily quota, and concurrency limit.

## 4. Why atomicity is mandatory

Suppose a bucket has exactly 1 token left. Two instances run concurrently:

~~~text
Instance A: GET tokens -> 1
Instance B: GET tokens -> 1
Instance A: checks enough, SET tokens -> 0; ACCEPT
Instance B: checks enough, SET tokens -> 0; ACCEPT
Result: two requests admitted, yet only one token existed.
~~~

**Read–modify–write across separate Redis commands is not atomic.** Moving a counter into Redis without making the sequence atomic still leaves a race condition. In fixed window, `INCR` is atomic, but setting TTL separately must still be designed carefully so keys never leak without expiry. For token bucket, **reading time, calculating refill, checking cost, deducting tokens, and writing state** must form one atomic unit.

Common options:

- Redis **Lua script** or Redis Function executing one logical transaction on a single shard.
- Compare-and-set/optimistic concurrency transactions if the store supports them, with retry loops and contention monitoring.
- A central quota service owning state, called by API nodes over RPC with timeouts and concurrency bounds.
- Leasing quota slices to nodes in advance, reducing central round trips at the cost of clear allocation, expiry, and return rules.

Do not use `synchronized` or `ReentrantLock` inside one JVM to coordinate multiple instances: they only lock threads within **one** process.

## 5. Atomic token bucket with Redis Lua

The Lua script below uses **one Redis key per bucket**, storing `tokens` and `last_ms` fields in a hash. Each request invokes it with:

- `KEYS[1]`: bucket key, e.g., `rl:v1:orders:{a9e0c8de}` (opaque ID of verified tenant).
- `ARGV[1]`: capacity `B=20`.
- `ARGV[2]`: refill rate in **tokens/millisecond**: 10 tokens/second = `0.01` tokens/ms.
- `ARGV[3]`: request cost, e.g., `1`.

Using **Redis's clock** via `TIME` avoids relying on individual API nodes' system clocks for refill math. If a stored timestamp is ahead of current time, the script keeps effective time monotonic; operations still require time synchronization and failover testing.

~~~lua
-- Stored as classpath resource: redis/token-bucket.lua
local key = KEYS[1]
local capacity = tonumber(ARGV[1])
local refillPerMs = tonumber(ARGV[2])
local cost = tonumber(ARGV[3])

if not capacity or not refillPerMs or not cost
   or capacity <= 0 or refillPerMs <= 0
   or cost <= 0 or cost > capacity then
    return redis.error_reply("invalid token bucket policy")
end

local clock = redis.call("TIME")
local nowMs = tonumber(clock[1]) * 1000
            + math.floor(tonumber(clock[2]) / 1000)

local stored = redis.call("HMGET", key, "tokens", "last_ms")
local tokens = tonumber(stored[1]) or capacity
local lastMs = tonumber(stored[2]) or nowMs

-- Prevent effective time from moving backward on clock adjustments.
local effectiveNow = math.max(nowMs, lastMs)
local elapsedMs = effectiveNow - lastMs
tokens = math.min(capacity, tokens + elapsedMs * refillPerMs)

local allowed = 0
local retryAfterMs = 0
if tokens >= cost then
    tokens = tokens - cost
    allowed = 1
else
    retryAfterMs = math.ceil((cost - tokens) / refillPerMs)
end

-- Key expires after enough time for the bucket to refill to full.
-- Do not retain keys forever for inactive tenants.
local ttlMs = math.max(1000, math.ceil(2 * capacity / refillPerMs))
redis.call("HSET", key,
           "tokens", tostring(tokens),
           "last_ms", effectiveNow)
redis.call("PEXPIRE", key, ttlMs)

-- Redis returns an integer array [allowed, remaining, retryAfterMs].
return {allowed, math.floor(tokens), retryAfterMs}
~~~

**Key reading notes:**

1. Lua scripts run atomically with respect to Redis commands on the same primary/shard. Two instances cannot read the same token count and both over-deduct.
2. Uninitialized buckets start full at `capacity`. This is a policy choice; sensitive endpoints may initialize quotas more conservatively.
3. `cost > capacity` is an **invalid configuration/request cost**, not a condition solved by waiting. Validate costs from trusted business logic and reject early.
4. `retryAfterMs` is an estimate at decision time, **not a reservation**. Other requests can spend newly refilled tokens before the client retries.
5. The script stores tokens as floating-point values, which can introduce rounding drift. For strict exact quotas or huge counts, consider fixed-point integers and arithmetic bounds.
6. TTL bounds stored keys when tenants/identities go idle. Continuously active tenants keep live keys, so still defend against caller-induced **high-cardinality keys**.

**Durability of atomicity:** The script only prevents interleaving on the active primary. If the Redis primary fails before updates replicate, asynchronous replication can lose recent token deductions on failover. Thus **Redis Lua is not a crash-proof quota ledger across all failures**. For billing, monetary, or regulatory quotas requiring strict accuracy, use stronger transactional storage or reservation protocols.

In **Redis Cluster**, all keys touched by one script must map to the same hash slot. The example above uses **one key**, so it obeys this rule. Do not add a global counter in another slot to the same Lua script without redesigning data partitioning.

## 6. Java/Spring integration with Redis

In Spring Boot 3.x, Spring Data Redis, and Java 17+, save the script above at `src/main/resources/redis/token-bucket.lua` in your **demo application**. Avoid rolling multi-command read–modify–write loops on the client.

~~~java
import java.util.List;
import java.util.UUID;
import org.springframework.core.io.ClassPathResource;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.data.redis.core.script.RedisScript;
import org.springframework.stereotype.Service;

@Service
public final class DistributedRateLimiter {
    private final StringRedisTemplate redis;
    private final RedisScript<List> script;

    public DistributedRateLimiter(StringRedisTemplate redis) {
        this.redis = redis;
        DefaultRedisScript<List> loaded = new DefaultRedisScript<>();
        loaded.setLocation(new ClassPathResource("redis/token-bucket.lua"));
        loaded.setResultType(List.class);
        this.script = loaded;
    }

    public Decision tryConsume(UUID authenticatedTenantId, int cost) {
        if (authenticatedTenantId == null || cost < 1 || cost > 20) {
            throw new IllegalArgumentException("invalid tenant or cost");
        }

        // ID comes from authenticated context, never a client-set header.
        // {tenant-id} can also serve as a Redis Cluster hash tag.
        String key = "rl:v1:orders:{" + authenticatedTenantId + "}";
        List<?> result = redis.execute(
            script, List.of(key), "20", "0.01", Integer.toString(cost)
        );
        if (result == null || result.size() != 3) {
            throw new IllegalStateException("rate limiter returned no decision");
        }

        boolean allowed = ((Number) result.get(0)).longValue() == 1;
        long remaining = ((Number) result.get(1)).longValue();
        long retryAfterMs = ((Number) result.get(2)).longValue();
        return new Decision(allowed, remaining, retryAfterMs);
    }

    public record Decision(
        boolean allowed, long remaining, long retryAfterMs
    ) {}
}
~~~

`StringRedisTemplate` reuses the same `RedisScript` across instances; Spring Data Redis caches scripts and uses `EVALSHA`/`EVAL` as needed. Even if class names differ in real codebases, the mechanism stays the same: **one atomic Redis call per token consumption**.

In the service/controller, only perform expensive work after admission succeeds:

~~~java
// tenantId must come from the principal/JWT verified by Spring Security.
DistributedRateLimiter.Decision decision =
    limiter.tryConsume(tenantId, 1);

if (!decision.allowed()) {
    long seconds = Math.max(
        1, (decision.retryAfterMs() + 999) / 1000
    );
    ProblemDetail problem = ProblemDetail.forStatus(429);
    problem.setTitle("Rate limit exceeded");
    problem.setDetail("Please try again shortly.");
    problem.setProperty("code", "RATE_LIMITED");

    return ResponseEntity.status(429)
        .header("Retry-After", Long.toString(seconds))
        .header("Cache-Control", "no-store")
        .contentType(MediaType.parseMediaType("application/problem+json"))
        .body(problem);
}

// Continue with business validation, resource authorization,
// idempotency, and order creation in the appropriate service.
~~~

Additional controller imports include `org.springframework.http.ProblemDetail`, `MediaType`, and `ResponseEntity`. This snippet shows handler logic returning `ResponseEntity<?>`, not a complete Spring application with authentication configuration.

**Where to enforce limits:** For authenticated tenants, run limits after principal verification but before expensive reads/writes. To stop floods on login or unauthenticated traffic, add limits at the gateway/pre-auth layer; key by trusted signals like ingress-normalized client IP and/or account name while avoiding treating IP as a sole identifier. Never trust raw `X-Tenant-ID`, `X-User-ID`, or `X-Forwarded-For` sent directly from the Internet.

**Do not confuse rate limiting with idempotency:** A retried order-creation request carrying an `Idempotency-Key` may need to return the cached outcome rather than creating a second order. Whether retries deduct tokens is a contractual choice; idempotency itself must still be enforced independently via keys/request fingerprints and business state.

## 7. HTTP contract when limited

When a caller's quota is exhausted, the API can return **429 Too Many Requests**. Do not substitute 403 for every quota exhaustion: 403 signals access-permission policy, while 429 tells the client to slow down. Return **503 Service Unavailable** when the system is temporarily unable to serve due to general overload, not necessarily because a client exceeded quota.

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 1
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Rate limit exceeded",
  "status": 429,
  "detail": "Please try again shortly.",
  "code": "RATE_LIMITED"
}
~~~

`Retry-After` can be non-negative integer seconds or an HTTP-date; the example uses seconds rounded up. This header is a **retry timing hint**, not a guarantee that tokens will be ready if competing traffic continues. If responses emit `RateLimit`/`RateLimit-Policy` or legacy `X-RateLimit-*` headers, stay consistent on names, units, multi-window semantics, and reset timestamps. Never include security details or another tenant's identity in bodies/headers.

**Proper client handling of 429:**

1. Parse `Retry-After` if present and valid; cap wait duration against the application's deadline.
2. When the server provides no hint, use exponential backoff with **jitter** so clients do not retry at the exact same instant.
3. Retry only operations that are safe to retry. For resource-creating POSTs, use server-supported idempotency; never loop infinitely and create duplicates.
4. Respect retry budgets, cancellation, and deadlines; surface helpful messages when operations cannot complete.

For instance, 10,000 clients receiving `Retry-After: 1` and retrying together after 1 second can trigger a **thundering herd**. Controlled jitter, queuing, or server-side admission control smooths the returning wave; never arbitrarily raise capacity to the point of crashing the DB.

## 8. Multi-node bursts and downstream protection

Suppose **5 API instances** each receive 10 concurrent requests from the same tenant. If the central bucket has 20 tokens left, exactly 20 cost-1 requests pass initially; the rest get 429, even when arriving across different instances. That is the essence of a **global per-tenant limit**.

Yet 20 requests passing within a few milliseconds can still overwhelm an 8-connection DB pool. Therefore separate the layers:

~~~mermaid
flowchart LR
    C[Client] --> G[Gateway: IP / global safety]
    G --> A[API instances]
    A -->|Check token| R[(Redis per-tenant token bucket)]
    A -->|If allowed| S[Admission / concurrency limit]
    S --> Q[(DB and downstream)]
~~~

Here API instances **consult Redis for admission**, then enter the concurrency layer when allowed. Concurrency limits can use a shared semaphore or job-admission guard; a local semaphore per instance enforces an **instance-level** cap that must be summed or coordinated if the contract mandates a system-wide limit.

For expensive operations:

- Charge cheap requests 1 and report-generation requests 5, ensuring cost is calculated from server-verified data.
- Set **max in-flight** caps, timeouts at gateway/service/DB, circuit breakers for flaky downstreams, and bounded queues if async execution fits the domain.
- When queuing jobs, separate the limit on **accepted jobs** from **worker drain rate**. Return 202 Accepted with a job status URL if the API contract is truly async.
- When downstream saturates, prefer 503 or fast rejection over accepting and holding thousands of pending requests.

**Partitioning quotas across layers:** Gateways can apply a coarse global safety ceiling, services apply per-tenant quotas, endpoints apply business costs, and DBs enforce concurrency caps. Each layer needs clear keys, windows, and rejection reasons; if layers deduct tokens at different points, define how they coordinate to prevent wasted deductions, double charging, or retry storms.

## 9. Scalability: one hot bucket and quota leasing

Centralized Redis Lua is convenient, yet **a single key for a massive tenant** resides on one Redis primary/shard. At tens of thousands of requests/second hitting one key, it becomes a hot key. Redis Cluster spreads **different keys** across shards, but cannot split a single logical bucket into multiple keys while preserving strict exactness.

| Design | Accuracy | Cost / trade-off |
| --- | --- | --- |
| Single shared bucket in Redis | Atomic per shard; affected by failover | ~1 Redis round trip/request; hot key |
| Independent local counters per node | Total quota scales with node count | Cheap but breaks global contract |
| Quota leasing with central allocation | Never exceeds granted tokens **if centrally allocated atomically and consumed properly** | Fewer round trips; stranded idle leases, weaker instant fairness |
| Distributed estimation / periodic sync | Can overshoot; error depends on sync interval | Lower latency/central load; unfit for strict quotas |
| Quota ledger in transactional DB | Stronger durability and consistency | Expensive, higher contention, hard to scale at high QPS |

**Quota leasing:** A central store holds total budget and pre-allocates 5 tokens to A, 5 to B, and 5 to C. Each instance admits requests only from its leased tokens. If central allocation is atomic, nodes cannot mint extra tokens, though requests at A may be rejected while B holds unused tokens. When a node dies, its leased tokens go unused; TTLs, revocation, and lease epochs are needed so stale nodes cannot spend old leases after handoff.

Across geographic regions, one central counter adds cross-region latency; regional Redis stores synced asynchronously introduce **drift**. Explicitly choose between “approximate global quota favoring availability” and “strict quota accepting latency and availability risk.” Never promise hard global bounds while deploying eventual consistency.

## 10. Redis loss, failover, and fail-open/fail-closed decisions

The rate limiter itself can become a failure point. On Redis timeouts, the service must make an intentional choice per endpoint rather than failing randomly via unhandled exceptions:

| Scenario | Approach to consider | Risk to document |
| --- | --- | --- |
| Public catalog pages, cheap reads | **Guarded fail-open**: temporary local fallback + gateway cap | May exceed global quota during outage |
| Login/OTP or brute-force targets | **Fail-closed or strict cap**; isolate anti-abuse policy | Reduced availability while store is down |
| Ordering / sensitive transactions | Depends on threat model; separate admission & transaction/idempotency | Redis loss must not cause duplicate writes or auth bypass |
| Slow Redis / primary failover | Short timeouts, circuit breaker, shed traffic, monitored recovery | Returns 503 or local fallback per policy |
| Clock adjustments or stale replica state | Monitor skew, failover, replica lag, cap abnormal refills | Incorrect refills or lost recent deductions |

**Fail-open** means continuing to serve when quota cannot be checked; **fail-closed** means rejecting or pausing. Neither fits every API universally. For example, a fallback of “10 req/s per node” across 10 nodes allows 100 req/s total; keep local fallbacks conservative and time-bounded if used.

Never block HTTP threads waiting indefinitely on Redis. Enforce timeouts, bounded connection pools, metrics, alerts, and controlled recovery to normal mode. During primary replacement, note that Redis replication is typically async; atomic scripts prevent concurrency races while running, not state loss across failovers.

## 11. Key security and defending counters against abuse

Key selection determines who shares a quota with whom:

- **Tenant/user identity:** extract from signature-verified JWTs and trusted claims or server-side sessions/principals. Never take `X-Tenant-ID` or JSON body fields asserted by the client.
- **Route group:** use fixed labels like `orders.write` or `reports.read`; avoid embedding random IDs as separate per-request keys (`/orders/123`, `/orders/124`), which fragments quotas.
- **Unauthenticated sources:** use client IPs resolved by trusted proxies, optionally combined with account/login identifiers per anti-abuse policy. Only trust `Forwarded`/`X-Forwarded-For` from controlled ingress hops. NAT, IPv6 rotation, and shared IPs cause pure IP limits to trigger false positives and bypasses.
- **Data protection:** never store raw Bearer tokens, emails, or phone numbers in Redis keys; use opaque IDs or governed hashes. Apply clear namespaces and policy versions, e.g., `rl:v1:orders:{tenantOpaqueId}`.
- **Memory protection:** every key needs a finite TTL, key-cardinality limits, key-count metrics, and careful eviction/`maxmemory` settings. Attackers can forge endless identities to exhaust memory.

Rate limiting is a **fairness** control, not a reason to skip authorization. Exhausted quota gets 429; unauthorized access still gets 401/403 per contract regardless of remaining tokens.

## 12. Distributed testing, boundary math, and observability

### 12.1. Recommended test cases

| Test | Setup | Expected result |
| --- | --- | --- |
| Multiple instances, one bucket | 3 instances send concurrent requests with **same tenant key** | Total admitted obeys the shared bucket, not 3× |
| Token contention | 1 token left; two cost-1 requests arrive together | Only one admitted before refill |
| Burst exhaustion | Full bucket capacity 20, 25 near-simultaneous requests | At most 20 admitted at the same logical instant; others 429 minus any refill during test |
| Token recovery | Drain bucket then advance simulated clock 100 ms | At 10/s and cost 1, ~1 new token becomes available |
| High-cost request | 4 tokens left, cost-5 request | 429; tokens untouched; wait time ~100 ms |
| Node switching / restart | Sequential requests via A, B, C; restart B | Shared quota persists in Redis |
| Tenant isolation | Tenant A out of tokens, Tenant B has quota | B is still served; no cross-blocking |
| Redis unavailable | Timeout/connection refused | Follows published fail-open/fail-closed policy |
| Redis failover | Primary promotion under controlled load | No deadlock, alerts fire; count loss/overshoot measured against RPO |
| HTTP 429 response | Rejected request via real HTTP | Valid `Retry-After`, JSON Problem Details, expensive service skipped |
| Concurrent slow requests | 10 rps where each request runs 2 seconds | In-flight count capped independently of rate |

**Test timing note:** Using real Redis `TIME`, 25 requests arriving over tens or hundreds of milliseconds can let tokens refill mid-test. Do not assert “strictly 20 accepted” without controlling time. You can use a test script variant accepting a fake clock, or bound accepted counts against **`B + r × elapsed`** within observation tolerance. Keep fake-clock test hooks separate from production scripts using central `TIME`.

Sketch of a Java/JUnit concurrency test using a fresh bucket and a very low rate so no tokens refill during the test run:

~~~java
@Test
void atomicBucketDoesNotMultiplyWithNodeCount() throws Exception {
    UUID tenant = UUID.randomUUID(); // Fresh bucket, no prior state.
    int attempts = 40;
    ExecutorService pool = Executors.newFixedThreadPool(12);
    CountDownLatch start = new CountDownLatch(1);
    try {
        List<Future<Boolean>> results = new ArrayList<>();
        for (int i = 0; i < attempts; i++) {
            DistributedRateLimiter target = instances.get(i % instances.size());
            results.add(pool.submit(() -> {
                start.await();
                return target.tryConsume(tenant, 1).allowed();
            }));
        }
        start.countDown();
        long accepted = 0;
        for (Future<Boolean> future : results) {
            if (future.get(5, TimeUnit.SECONDS)) {
                accepted++;
            }
        }
        // Illustrative: test with a very low policy refill rate
        // so refill adds no tokens during test execution.
        assertEquals(20, accepted);
    } finally {
        pool.shutdownNow();
    }
}
~~~

This assumes `instances` are clients/services connected to the **same Redis**, configured with a **very low test rate** instead of production's `0.01 tokens/ms` so mid-test refills do not occur. This is a sketch for building Testcontainers Redis or test-Redis integration tests, not standalone preconfigured code. Required imports include `java.util.UUID`, `java.util.concurrent.*`, `java.util.List`, `java.util.ArrayList`, and JUnit Jupiter `@Test`/`assertEquals`.

### 12.2. Metrics to track

Monitor at minimum:

- **Allowed/denied** counts by route group and policy, and 429 rate by tenant tier (using low-cardinality labels).
- Redis call p50/p95/p99 latency, timeouts, script error rate, Redis CPU, memory, evictions, hot keys, and replica lag.
- Actual bursts, request cost, active tasks, queue depth, 503 errors, and DB connection pool saturation.
- Fail-open/fail-closed counts, fallback duration, allowed variance across regions/instances, and retry storms after 429s.

Never attach raw `tenantId`, IP, access token, or Redis keys as high-cardinality metric labels; keep logs bounded, masked, or hashed where needed. Investigate specific tenants through access-controlled logs/traces rather than spawning millions of time series.

## 13. Exercises and self-check questions

**Exercise 1 — Burst calculation.** A limiter has capacity 15 tokens and refills 5 tokens/second. At `t=0` the bucket is full and 15 cost-1 requests are accepted. Assuming no other traffic: (a) when can the next cost-1 request be accepted? (b) after 2 seconds, at most how many consecutive cost-1 requests can be accepted at once? (c) will a cost-12 request arriving after 2 seconds be accepted? (d) does a 15-requests/3-seconds fixed-window limiter exhibit the same burst behavior near window boundaries?

**Exercise 2 — Fixing a race condition.** Two instances both observe 1 token left before writing. Show why separate `GET` and `SET` commands fail, and explain how the Lua script above prevents two calls from both being accepted. If moving to Redis Cluster and adding a global quota key to the script, what hash-slot constraint applies?

**Exercise 3 — System design.** A service has 8 instances and three tenant tiers: Free 2 rps/burst 5, Pro 20 rps/burst 40, Enterprise 100 rps/burst 200. Specify: trusted quota keys, per-tier burst/rate settings, when to use central Redis, how to handle an Enterprise tenant creating a hot key, and fail-open/fail-closed choices for login vs. catalog read endpoints.

**Exercise 4 — Handling 429.** Write a Java client using `HttpClient` to send a POST with `Idempotency-Key`, handle `Retry-After`, and retry up to two times with backoff/jitter and a deadline. Explain why arbitrary POSTs cannot be safely retried when the server lacks idempotency support.

**Answer hints:** Exercise 1: (a) ~0.2 seconds; (b) 10 tokens; (c) no, only 10 tokens exist; (d) fixed windows allow back-to-back bursts across boundaries, whereas token buckets refill continuously. Exercise 2: separate read/write causes lost updates; Lua runs read–compute–write atomically on one shard; multi-key Redis Cluster scripts require keys in the same hash slot. Exercise 3: authenticated tenant keys, tiered capacities, quota leasing for hot keys, explicit timeouts/fallbacks, and stricter anti-abuse on login. Exercise 4: waits and retry budgets prevent synchronized waves; idempotency prevents duplicate business effects when the client cannot tell whether the prior attempt completed.
