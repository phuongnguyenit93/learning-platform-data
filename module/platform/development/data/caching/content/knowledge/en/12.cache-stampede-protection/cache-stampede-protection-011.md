# Rate Limiting and Concurrent Request Limits to the Source

## Learning Objectives

Within the **Stampede Protection** chapter of the **DATA_CACHING** module, this lesson guides you in designing limits to protect databases, search engines, or source APIs against **cache stampedes**, bulk cache misses, and concurrent data refreshes.

After this lesson, you will be able to:

- Distinguish **rate limiting** (operations started per time interval) from **concurrency limiting** (operations running simultaneously).
- Understand why TTLs, evictions, invalidation events, and hot keys can cause source load spikes even with caching enabled.
- Combine **single-flight**, token buckets, semaphores/bulkheads, bounded queues, timeouts, and backpressure in the right order.
- Select limits by **source service, tenant, endpoint, workload class, and instance/cluster scope**.
- Estimate initial capacities via **Little's Law**, arrival rates, and service times; recognize when queuing merely postpones overload.
- Implement illustrative patterns with **Java, Caffeine, Redis, and Spring Cache**, while understanding the limits of local and distributed coordination.
- Measure duplicate loads, origin QPS, in-flight requests, wait times, overload responses, p95/p99, and post-fallback data correctness.

## 1. Cache Stampedes Can Still Happen After Enabling a Cache

Suppose `product:SKU-123` is a hot key read **500 times/second**. While valid, almost all requests are cache hits. Right when its TTL expires, 200 requests arrive before the first load completes.

If every request executes:

```text
cache.get(key)
  -> MISS
  -> database.load(key)
  -> cache.put(key, result)
```

the database can receive **many identical queries for the same key**. When thousands of keys hit TTL together or an invalidation wave chills an entire query group, the problem escalates: many independent keys generate fresh load simultaneously.

```mermaid
flowchart TD
    A[Many client requests] --> B{Valid cache hit?}
    B -->|Yes| C[Serve fast from cache]
    B -->|No| D[Miss or refresh needing source]
    D --> E{No limits?}
    E -->|Yes| F[Many concurrent source calls]
    F --> G[Source saturated, timeouts, retries]
    G --> H[More waiting requests, added pressure]
    E -->|No| I[Single-flight + rate/concurrency limits]
    I --> J[Refill counts stay within budget]
    J --> K[Source remains more stable]
```

A crucial question: **what unit should be limited?** In this lesson, the target is **source calls triggered by cache misses or refreshes**, not all cache reads. Placing a limiter before cache hit checks blocks requests served cheaply from RAM, defeating the purpose of caching.

## 2. Rate Limiting and Concurrency Limiting Address Two Different Dimensions

| Criterion | Rate Limiting | Concurrency Limiting |
| --- | --- | --- |
| Concept | Caps how many operations **start** over a time window | Caps how many operations **execute** simultaneously |
| Typical units | Calls/second, tokens/second | In-flight calls, permits |
| Example | At most 300 source loads/second | At most 24 loads running simultaneously |
| Problem addressed | Burst start rates exceeding source QPS quotas | Excessive connections, queued requests, memory, and CPU |
| On limit reached | Wait for token with deadline, or reject/fallback | Wait for permit with deadline, or reject/fallback |
| What it does not guarantee | Low concurrency if the source slows down | Low QPS if every source call finishes ultra-fast |

### 2.1. Is Limiting Rate Alone Enough?

No. Suppose a limiter permits 100 calls/second, yet the database takes **3 seconds** per call during an incident. In steady state, roughly:

```text
In-flight ≈ 100 calls/second × 3 seconds = 300 calls
```

300 active calls can exhaust source connections or server capacity even though the start rate stayed at 100 calls/second.

### 2.2. Is Limiting Concurrency Alone Enough?

Not necessarily either. If the source answers each query in 2 ms, 20 permits can cycle through very rapidly:

```text
Ideal throughput ≈ 20 / 0.002 = 10,000 calls/second
```

A source API with a 500 calls/second quota would still blow past its quota. A rate budget is required whenever source quotas count requests per unit time.

**Rule:** many systems require **both rate limits and concurrency limits**, paired with timeouts and bounded queues.

## 3. A Quantitative Model for Choosing an Initial Budget

Notation:

- `λ`: number of **source calls actually started** per second.
- `W`: average duration of a single source call, in seconds.
- `L`: average number of active source calls, in steady state.

By **Little's Law**, under appropriate assumptions:

```text
L = λ × W
```

For example, with `λ = 600 calls/second` and `W = 0.08 seconds`:

```text
L ≈ 600 × 0.08 = 48 active calls on average
```

If source connection or processing budgets allow only **24 concurrent calls**, you cannot sustain 600 calls/second while `W` stays 80 ms with 24 permits. Ideal capacity under those assumptions is roughly:

```text
μ ≈ concurrency / serviceTime = 24 / 0.08 = 300 calls/second
```

Accepting 600 calls/second while completing 300 calls/second makes backlog grow by ~`300 calls/second` unless rejections or load shedding apply.

**Limits of this calculation:** this is an estimate under simplified assumptions, not a throughput guarantee. As load climbs, `W`, retries, latency distributions, timeouts, and DB saturation shift. Measure **p95/p99 and overload signals** rather than relying solely on average latency.

### 3.1. Where Does the Budget Come From?

Limits can derive from:

- Source API quota documentation or SLAs with the service owner.
- Database connection pool caps, CPU/I/O headroom, query complexity, and lock contention.
- Remaining capacity after subtracting unrelated workloads sharing the source.
- Maximum tolerable p95/p99 latency and post-outage recovery speed.
- Number of application instances capable of sending requests concurrently.

If a source handles at most 400 reads/second and another system uses 100 reads/second, **never allocate all 400 reads/second to cache refreshes**. Keep a dedicated budget with headroom and tune from real observations.

## 4. Placing Limiters at the Right Spot in the Cache Read Path

An intentionally structured pipeline:

```mermaid
flowchart TD
    A[Data read request] --> B[Check auth, normalize cache key]
    B --> C{Valid cache hit?}
    C -->|Yes| D[Return from cache]
    C -->|No| E[Register per-key single-flight]
    E --> F{Loader already running?}
    F -->|Yes| G[Wait on shared result within deadline]
    F -->|No| H[Leader loader]
    H --> I{Acquire concurrency permit?}
    I -->|No| J[Fallback/reject per policy]
    I -->|Yes| K{Rate token available?}
    K -->|No| L[Release permit, then fallback/reject]
    K -->|Yes| M[Call source with timeout]
    M --> N{Valid result?}
    N -->|Yes| O[Write cache with version/TTL]
    N -->|No| P[Classify error, never cache as FOUND]
    O --> Q[Release permit, complete future]
    P --> Q
    Q --> R[Leader and waiters receive result]
```

This flow illustrates **non-blocking token acquisition**: acquire the permit, then try taking a token immediately; if no token exists, release the permit immediately. Another design may check the token before the permit. Mandatory rules: **never hold a permit while waiting long in a token queue**, never leak permits on exceptions, and count only **attempts actually about to call the source** per contract.

### 4.1. Why Should Single-Flight Preceded the Limiter?

With 200 requests missing the same key concurrently:

- Without single-flight: the limiter sees 200 load requests even though one query suffices.
- With single-flight: one leader executes the query; 199 waiters share the result.

The limiter only evaluates **one source load**, avoiding burning budget on duplicate requests.

Still, local single-flight only coalesces within its JVM/cache object; across 8 pods, the same key can still trigger up to 8 loads (or more depending on read paths). Size budgets for the real deployment scope.

### 4.2. One API Call Triggering Multiple Source Operations

If a loader runs **three database queries**, one rate token for the entire loader may undercount **per-query** quotas. Decide explicitly:

- **One token per logical load:** fits when source quotas track combined loads/transactions.
- **One token per RPC/query:** fits when quotas apply per operation.
- **Weighted tokens:** expensive loads consume more tokens based on reliable cost estimates.

Never assume “200 tokens/second = 200 database queries/second” if each token triggers multiple queries.

## 5. Token Bucket: Limiting Rate While Permitting Controlled Bursts

A **token bucket** holds up to `B` tokens and refills at `r` tokens/second.

- Each source call requires `k` tokens.
- If enough tokens exist, the call proceeds and subtracts tokens.
- Otherwise, the system waits within bounds or rejects.
- During idle periods, tokens accumulate **up to `B`**, enabling absorption of brief bursts.

Example:

```text
capacity = 100 tokens
refill   = 40 tokens/second
cost     = 1 token/source call

After idle time: 100 tokens
Burst of 80 calls: 20 tokens left
If 50 more calls arrive suddenly:
    20 calls pass immediately
    30 calls wait or reject per policy
```

**Token buckets permit bursts**, meaning instantaneous rates over very short windows can exceed `r` while honoring medium-term budgets. If a source contract strictly forbids exceeding a threshold over **every tiny window**, pick a compatible algorithm/setting; a token bucket alone does not prove sliding-window compliance.

### 5.1. Comparing Rate-Limiting Algorithms

| Approach | Characteristics | Limitations to Know |
| --- | --- | --- |
| **Fixed window counter** | Counts requests in fixed time intervals | Double-burst possible across window boundaries |
| **Sliding window** | Evaluates calls over a moving window | Extra memory/compute depending on approximation |
| **Token bucket** | Allows bounded bursts up to capacity with steady refill | Bursts can be too large if `B` is misconfigured |
| **Leaky bucket / paced scheduling** | Smooths outbound call spacing | Can increase wait times; needs bounded queues |
| **Adaptive limits** | Adjusts dynamically by latency/errors/saturation | Needs damping to avoid oscillation during failures |

Early on, a token bucket plus concurrency permits are straightforward to implement, yet still require load testing to tune parameters.

## 6. Semaphore / Bulkhead: Limiting Simultaneously Running Calls

A **semaphore** manages `C` permits. Each source call acquires a permit before starting and **releases it in `finally`** when finished or failed.

```text
C = 3

Call A: acquires 1 permit -> running
Call B: acquires 1 permit -> running
Call C: acquires 1 permit -> running
Call D: no permit available -> brief wait / reject / fallback
```

Bulkheading enforces **budget isolation**: one struggling dependency cannot consume all workers/connections and stall unrelated dependencies.

### 6.1. Permit Scope

You can scope limits by:

- **Source service:** all requests hitting the pricing API.
- **Query class:** heavy search queries separate from primary-key lookups.
- **Tenant:** prevents one tenant from exhausting shared capacity.
- **Priority:** interactive user requests vs. cache prewarming.
- **Instance:** per-pod semaphores must be summed to cluster totals.

A single global semaphore across all dependencies causes **head-of-line blocking**: a slow search API holds permits, blocking calls to a healthy catalog database. Isolate budgets by dependency or query class whenever characteristics diverge.

### 6.2. Wait for a Permit or Reject Immediately?

| Approach | Best Fit | Risk |
| --- | --- | --- |
| Non-blocking `tryAcquire()` | Interactive APIs with tight deadlines and clear fallbacks | Higher rejection rate during micro-bursts |
| `tryAcquire(timeout)` | Brief waits can smooth short spikes and cut failures | Increases p95/p99; requires careful deadline tracking |
| Bounded queue | Background tasks/refreshes can tolerate queuing | Overlong queues cause stale data and RAM consumption |
| Unbounded waiting | Rarely appropriate for production requests/refreshes | Hung requests, socket/heap growth, slow recovery |

A 32-permit semaphore protects **32 concurrent operations for that semaphore alone**. Across 10 pods each with 32 permits, theoretical concurrency reaches **320**, before even counting other services calling the same source.

## 7. Queue Limits and Backpressure

A limiter cannot turn a 300 calls/s source into a 600 calls/s source merely by **queuing everything**.

With arrival rate `λ`, service rate `μ`, and backlog `B`:

```text
If λ > μ over an extended period:
  B(t + Δt) ≈ B(t) + (λ - μ) × Δt

Example:
  λ = 600 calls/second
  μ = 300 calls/second
  After 60 seconds: backlog grows by ~18,000 calls
```

18,000 waiting calls burn memory, miss deadlines, and trigger a **thundering herd** when the source recovers.

### 7.1. Pre-Design Overload Policies

Options include:

1. **Bounded stale responses** (*stale-while-revalidate*) when the domain permits and entries have not passed hard freshness limits.
2. **Controlled rejection:** `429 Too Many Requests` when client/tenant quotas are exceeded; `503 Service Unavailable` when the source layer is overloaded or unavailable, per API contract.
3. **Retry guidance** via `Retry-After` when appropriate; clients must apply backoff/jitter.
4. **De-prioritizing prewarm/background refresh** below critical interactive traffic.
5. **Bounded queues** for background jobs, capped by entry/byte counts and max age.
6. **Upstream rate limiting** to dampen concurrent hot-key floods during source degradation.
7. **Circuit breakers** when errors/timeouts spike so useless attempts stop early.

**Never assume stale exists = safe to serve stale.** Permissions, inventory reservations, payments, and strict real-time computations may need to fail closed or query the source.

### 7.2. Timeouts and Retries Must Not Amplify Load

Every retry consumes **another unit of source budget** if it hits the source. Apply the same rate/concurrency limits to retries, plus:

- End-to-end request deadlines.
- Maximum retry counts, strictly for eligible transient failures.
- Exponential backoff with jitter so requests do not retry in lockstep.
- Idempotency keys for write operations if duplicate application is possible.
- Never infinitely retry limiter rejections: that just turns overload into a hidden queue.

## 8. Java Example: Rate and Concurrency Filters

An illustrative pattern combining **Caffeine** as an in-app cache, an **in-JVM token bucket**, and a **Semaphore** bulkhead. This is teaching code: `Product`, `ProductRepository`, and `OriginBusyException` are placeholder domain types; production apps need dependencies, HTTP mappings, metrics, and timeout configs.

### 8.1. Minimal In-JVM Token Bucket

```java
public final class LocalTokenBucket {
    private final double refillPerSecond;
    private final double capacity;
    private double tokens;
    private long lastNanos;

    public LocalTokenBucket(double refillPerSecond, double capacity) {
        if (!(refillPerSecond > 0.0) || !(capacity >= 1.0)
                || !Double.isFinite(refillPerSecond)
                || !Double.isFinite(capacity)) {
            throw new IllegalArgumentException("invalid rate/burst");
        }
        this.refillPerSecond = refillPerSecond;
        this.capacity = capacity;
        this.tokens = capacity;
        this.lastNanos = System.nanoTime();
    }

    public synchronized boolean tryConsumeOne() {
        long now = System.nanoTime();
        double elapsedSec = Math.max(0.0,
                (now - lastNanos) / 1_000_000_000.0);
        tokens = Math.min(capacity, tokens + elapsedSec * refillPerSecond);
        lastNanos = now;

        if (tokens < 1.0) {
            return false;
        }
        tokens -= 1.0;
        return true;
    }
}
```

`synchronized` here wraps only a **tiny in-memory token update**, never a database call. `System.nanoTime()` measures monotonic elapsed durations without wall-clock jumps; still verify numerical behavior over very long uptimes.

An in-JVM token bucket enforces a **per-instance** budget. Ten pods each configured for 200 tokens/second allow roughly **2,000 calls/second** under matching load, not a 200 cluster quota.

### 8.2. Caffeine Loader Calling the Source Only Past Both Limits

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.Semaphore;

public final class ProtectedProductLookup {
    private final Cache<String, Product> cache = Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofMinutes(2))
            .recordStats()
            .build();

    private final LocalTokenBucket rate = new LocalTokenBucket(200.0, 80.0);
    private final Semaphore sourceSlots = new Semaphore(24);
    private final ProductRepository repository;

    public ProtectedProductLookup(ProductRepository repository) {
        this.repository = repository;
    }

    public Product find(String canonicalKey) {
        // Caffeine loads by key if entry is absent.
        return cache.get(canonicalKey, key -> loadWithLimits(key));
    }

    private Product loadWithLimits(String key) {
        if (!sourceSlots.tryAcquire()) {
            throw new OriginBusyException("source concurrency budget exhausted");
        }

        try {
            if (!rate.tryConsumeOne()) {
                throw new OriginBusyException("source rate budget exhausted");
            }

            // Repository must enforce timeout, deadline, and explicit source.
            return repository.loadByCanonicalKey(key);
        } finally {
            sourceSlots.release();
        }
    }
}
```

Explanation:

- **Cache hits** bypass `loadWithLimits`, consuming neither tokens nor permits.
- Caffeine `Cache.get(key, mappingFunction)` coordinates same-key loading within **the same cache object/JVM**; distinct keys load in parallel up to the permit cap.
- No permit → fail fast with overload; **no unbounded waiting**. This keeps queues out of the app/API, requiring proper error responses.
- No token → release permit in `finally`. Both limits must pass before calling the source.
- If `repository.load...` returns `null`, Caffeine **does not cache null**, so future calls miss again; negative caching needs a non-null result type and separate TTL when permitted.
- A `tryAcquire` can fail right before another call releases its permit; that is expected under fail-fast admission.
- Nothing here ensures newly loaded data stays fresh if the source changes mid-load; add invalidation/version/generation per contract.

**Concurrency limits do not replace executor policies.** A database client spawning async tasks/futures after returning from a method can cause the permit to be released **before I/O actually finishes**. Bind permit release to **actual task completion**, including timeouts and cancellations—do not blindly use `finally` around an async initiation call.

### 8.3. Why Not Put the Limiter in Front of Every API Request?

With a 99% cache hit ratio, 10,000 requests/second translate to ~100 cache misses/second in a simple model. Capping all API requests at 200/second **blocks thousands of cheap cache hits**.

If you also want DDoS protection or per-client abuse throttling, place a separate **ingress API rate limit** in front. That is a distinct budget from the **miss-path source rate limit**; keep their metrics and behaviors separate.

## 9. Watch Out: Single-Flight Can Create Hidden Wait Queues

A slow per-key loader can leave thousands of requests awaiting one internal future or lock:

```text
Hot key K misses
    1 leader calls database (stalled for 3 seconds)
    5,000 waiters await result
```

The database sees only one load, yet the application still holds 5,000 requests, burning threads/heap/sockets and hurting p99. Add:

- **Maximum waiter caps** per key or request group.
- **Request/waiter deadlines**.
- Total waiting-request caps or gateway pre-admission when needed.
- Appropriate error/stale paths once deadlines expire.
- Cancellation rules: one waiter timing out **must not cancel the shared task** if other waiters still need it, unless contracted otherwise.

**Single-flight deduplicates loads; it does not cap total waiting pipeline concurrency.**

## 10. Allocating Rate and Concurrency Across Multiple Instances

Infrastructure example:

```text
               Load balancer
             /      |       \
          Pod A    Pod B    Pod C
             \      |       /
              Redis L2 cache
                    |
                Product DB
```

If each pod configures:

```text
originSlots = 24
originRate  = 200 calls/second
```

then combined theoretical capacity across three active pods is:

```text
Concurrent loads ≈ 3 × 24 = 72
Origin starts/s  ≈ 3 × 200 = 600
```

These are **simple combined ceilings** before accounting for cache hits, single-flight, Redis L2, and real load. Autoscaling from 3 to 9 pods without updating per-pod caps **triples** aggregate source budgets.

### 10.1. Budget Allocation Strategies

| Design | Advantage | Risk |
| --- | --- | --- |
| Even `global/N` per pod | Simple, zero per-request coordinator | Autoscaling changes `N`; idle pods waste unused quota |
| Shared distributed rate limiter | Enforces group-wide quotas | Adds network/dependency; Redis/broker outages impact admission |
| Gateway/edge request limits | Cuts inbound client traffic | Blind to internal cache misses/refreshes |
| Centralized refresh queue | Controls workers and source pacing | Adds latency and backlog; needs durable queues if committed |
| Adaptive per-pod + global cap | Adapts to saturation | Complex; must damp oscillations and overshoots |

If a source API enforces a **hard cluster-wide quota**, local limiters alone may fall short. Conversely, if bottlenecks are **per-pod connection pools**, distributed rate limits cannot replace local semaphores.

### 10.2. Fairness Across Tenants, Endpoints, and Priorities

One tenant can miss millions of keys and starve every other tenant's budget. Design layered quotas:

- **Global budget:** never exceeds source capacity.
- **Per-tenant budget:** prevents one tenant from monopolizing shared capacity.
- **Per-endpoint/query-class budget:** prevents heavy searches from starving primary-key reads.
- **Background budget:** prewarming/refreshes consume leftover headroom at lower priority than interactive reads.

Requests passing **multiple quota layers** must acquire resources in a consistent order and immediately release earlier resources if later checks fail, avoiding deadlocks and leaked permits. Also, **consumed rate tokens** are rarely refunded cleanly on task failures: clarify whether tokens count *attempts* or *successful calls*.

## 11. Redis: Sharing Rate Limits Across Instances

Redis can track limiter state by scope, e.g.:

```text
origin-rate:{catalog-prod}:tenant-42:pricing-read
origin-rate:{catalog-prod}:global-read
```

For consistent admission, a Lua script can atomically read and update **one bucket key's state** in Redis. Illustrative token bucket using Redis server time:

```lua
-- KEYS[1]: bucket state key
-- ARGV[1]: capacity (>= 1)
-- ARGV[2]: refill tokens per second (> 0)
-- ARGV[3]: cost of this attempt (> 0)
-- ARGV[4]: state TTL in milliseconds (> 0)

local capacity = tonumber(ARGV[1])
local rate = tonumber(ARGV[2])
local cost = tonumber(ARGV[3])
local ttlMs = tonumber(ARGV[4])

if not capacity or not rate or not cost or not ttlMs
   or capacity < 1 or rate <= 0 or cost <= 0
   or cost > capacity or ttlMs <= 0 then
    return redis.error_reply("invalid bucket arguments")
end

local t = redis.call("TIME")
local nowMs = tonumber(t[1]) * 1000
    + math.floor(tonumber(t[2]) / 1000)

local state = redis.call("HMGET", KEYS[1], "tokens", "tsMs")
local tokens = tonumber(state[1]) or capacity
local previous = tonumber(state[2]) or nowMs
local elapsedMs = math.max(0, nowMs - previous)

tokens = math.min(capacity, tokens + elapsedMs * rate / 1000)

local allowed = 0
local retryMs = 0
if tokens >= cost then
    tokens = tokens - cost
    allowed = 1
else
    retryMs = math.ceil((cost - tokens) * 1000 / rate)
end

redis.call("HSET", KEYS[1], "tokens", tostring(tokens),
                         "tsMs", tostring(nowMs))
redis.call("PEXPIRE", KEYS[1], ttlMs)
return {allowed, retryMs}
```

### 11.1. What the Script Shows and Does Not Guarantee

- On a single Redis bucket key, state checks and updates run atomically within that server/slot.
- Redis `TIME` avoids pod clock skew, though infrastructure clock stability, failovers, and arithmetic limits still need verification.
- `capacity` bounds bursts; `rate` governs refill. `retryMs` estimates time until enough tokens accumulate assuming no competing traffic.
- Bucket TTL must exceed full-refill and idle periods; if the key expires, the next call treats the bucket as **full again**.
- This script handles **one bucket**. If a request must pass both global and tenant quotas, two separate calls are not atomic across both buckets; multi-key Lua **sharing a hash slot** or another coordination architecture may be needed.
- Redis Cluster requires keys in multi-key scripts to share an eligible slot. Avoid pinning all hot traffic onto one hash tag without accounting for hot slots.
- Rate limiting is admission control; granting a token does not guarantee the source call succeeds, and timeouts/errors do not refund tokens by default.
- When Redis is unavailable, pre-decide **fail-open vs. fail-closed** policies. Under hard quotas or crash risk, letting every request pass can be hazardous.

Test compatibility with your Redis version, persistence/failover settings, script replay, and key counts; this snippet is not a complete production configuration.

### 11.2. Redis Rate Limiting Does Not Automatically Cap In-Flight Calls

Redis tracks how many calls **started**, yet slow DB calls stay active long after tokens are spent. Pair with local semaphores and/or an appropriate distributed concurrency limiter.

A distributed semaphore must handle **lease expiration, worker crashes, permit revocation, owner tokens, and fencing**. Naive `INCR` on start and `DECR` on exit is unsafe: crashes leak permits, and resetting counter TTLs while work runs breaks invariants.

Many teams prefer **global rate limiters + per-pod local concurrency caps sized for cluster totals** instead of complex distributed semaphores, provided source budgets and operations are satisfied.

## 12. Caffeine: Cache Hits, Loader Sync, and Source Caps

Caffeine provides **per-key loading coalescing within a cache object** via `Cache.get(key, mappingFunction)`, cutting internal duplicate loads. Still:

- It does not enforce a cluster-wide **hard origin QPS budget**.
- `maximumSize` and `expireAfterWrite` govern entry count/age, **not database calls per second**.
- Evicting a hot key triggers loader re-execution; cache capacity and eviction directly affect source load.
- Local Caffeine caches across pods do not share in-flight loaders. With Redis L2, evaluate L1 miss → L2 miss → source flows to prevent needless source calls.

Detailed flow:

```text
Client
  -> Caffeine L1 (HIT: return)
  -> Redis L2    (HIT: populate L1, return)
  -> single-flight loader / admission
  -> rate + concurrency budgets
  -> database
  -> populate L2, then L1 (per version/TTL policy)
```

If Caffeine `get` wraps both L2 lookup and source loading in code, JVM single-flight runs before Redis. Avoid accidentally **counting an L2 Redis hit as an origin database load**; track counters and budgets separately per dependency.

### 12.1. Negative Caching and Source Errors

For genuinely missing keys, verified `NOT_FOUND` results can use short TTLs to curb penetration. However:

- Never store `TIMEOUT`, `RATE_LIMITED`, or `DATABASE_ERROR` as `NOT_FOUND`.
- Keep NOT_FOUND short-lived if resources may be created soon.
- Post-CREATE/RESTORE invalidation must clear negative markers.
- In Caffeine, `null` is never stored as a normal value; use a non-null marker/result type when business permits.

If a limiter rejects a loader, never cache “not found” simply because the source wasn't reached. Separate **SOURCE_BUSY** from **NOT_FOUND** in APIs and telemetry.

## 13. Spring Cache: Loader Synchronization Is Not a Source Bulkhead

`@Cacheable(sync = true)` asks the `CacheManager`/provider to synchronize concurrent loads for the same entry:

```java
@Cacheable(
    cacheNames = "product-detail",
    key = "#tenantId + ':' + #sku",
    sync = true
)
public ProductDetail load(String tenantId, String sku) {
    return protectedRepository.load(tenantId, sku);
}
```

`protectedRepository` can enforce **rate limits, concurrency permits, timeouts, and retries** right where origin RPCs happen. Key caveats:

- `sync=true` does **not** set database QPS or connection caps.
- Synchronization scope depends on the provider; do not assume distributed single-flight across pods.
- Wrong cache names, keys, or tenant scopes cause cross-tenant sharing or redundant loads.
- Check Spring Cache restrictions on `sync=true` against your version and config.
- Under standard proxy mode, self-invocation (`this.load(...)`) bypasses cache interception.
- `@CacheEvict` handles invalidation, not source rate budgets or loader races.

Placing limiters in the repository/source client enforces protection for **all callers**, not solely `@Cacheable` methods. Still, avoid bundling unrelated operations under one global DB cap; segment by dependency and cost.

## 14. Refreshes, Soft TTLs, and Bounded Stale Fallbacks

To reduce hard-expiration bursts, separate:

- **Soft TTL:** when refreshes should start.
- **Hard TTL:** when old copies may no longer be served per contract.
- **Background refresh:** per-key refresh worker subject to dedicated rate and concurrency caps.

Example:

```text
Soft TTL: 4 minutes
Hard TTL: 5 minutes

0–4 minutes:     serve normal cache hit
4–5 minutes:     may serve stale and trigger coordinated refresh
After 5 minutes: do not serve stale past hard freshness limit
```

Between minutes 4 and 5, concurrent requests can all trigger refreshes without single-flight. Bound refresh concurrency and rate **just like any other source read**. Never let background refreshes starve mandatory fresh-read requests of permits.

Some domains forbid stale serving due to transaction or authorization rules. There, hard TTLs require waiting/loading fresh data or failing safely; **never breach freshness limits just to boost hit rates**.

### 14.1. TTL Jitter Disperses Load Without Replacing Limits

If 10,000 keys warm together with a 300-second TTL, they expire together. Jitter in `270–300 seconds` disperses part of the load when 300 seconds is the **maximum freshness bound**.

However:

- A single hot key still stampedes on expiry.
- Event-driven invalidations wipe groups immediately regardless of TTL.
- Adding jitter **past 300 seconds** violates hard freshness limits unless permitted.
- Jitter never caps origin QPS or in-flight calls; limiters and circuit breakers remain mandatory.

## 15. Prevent Unfair Competition Between Background Prewarm/Refresh and Live Traffic

A prewarm job loading 50,000 keys at deploy can consume all user-request tokens and permits. Sharing one unprioritized budget can yield high hit rates after warm-up while ruining user latency during it.

Suggested split:

```text
Catalog source: 300 calls/s available for cache loaders

Interactive mandatory misses: priority budget
Background refreshes:         lower budget
Bulk prewarm:                 small rate, pausable under high source load
```

This is a policy example; keep sub-budgets consistent under the total cap. Use priority queues, dedicated token pools, max quotas, or reservations. Where strong fairness is needed, prevent one tenant/priority tier from starving others.

Define **one total source budget** with aligned sub-limits, then test under cold caches, rolling deploys, source outages, and autoscaling.

## 16. Circuit Breakers and Overload Responses: Never Turn Capacity Limits into Data Errors

A limiter says “no source budget right now,” not “data does not exist.”

| Scenario | Appropriate Behavior | What to Avoid |
| --- | --- | --- |
| Valid cache hit | Return directly | Spending origin tokens |
| Miss with no permit | Return 503 or valid stale | Infinite waits, hot retries |
| Client over quota | Return 429 per contract | Caching error as NOT_FOUND |
| DB timeout | Circuit breaker/backoff, fail-safe | All waiters retrying simultaneously |
| Background refresh over budget | Defer/skip refresh, keep within hard TTL if allowed | Starving critical reads |
| L1 miss, L2 hit | Serve L2, populate L1 per policy | Counting as DB miss against DB budget |
| Genuine source 404 | Short negative cache if appropriate | Confusing real 404 with source overload |
| Source returns stale after update | Version/generation/invalidation | Assuming every successful load is fresh |

Error/latency-driven circuit breakers need bounded **half-open** probe limits. Never let the entire cluster probe simultaneously when a breaker transitions.

### 16.1. Fail-Open or Fail-Closed When a Redis Limiter Fails?

- To **protect hard quotas or prevent database collapse**, fail closed or fall back to very conservative local caps.
- When limiters act purely as optimizations and headroom exists, bounded local fallbacks preserve availability.
- Limiter failures **must be metered and alerted**, never silently bypassed without bounds.
- Never confuse rate-limiter failures with authorization errors or missing data.

## 17. Observability: Metrics Must Measure the Right Layer

| Metric | Question to Answer |
| --- | --- |
| **L1/L2 cache hit ratios** | How many source requests were avoided? |
| **Logical misses / unique-key loads** | Did single-flight coalesce misses into fewer source calls? |
| **Duplicate load rate** | How often did the source reload the same key concurrently? |
| **Origin calls started/s** | What is the real rate hitting DB/API post-admission? |
| **Origin in-flight / permit utilization** | Are concurrency caps reached, creating waiter backlogs? |
| **Rate denials / concurrency denials** | Distinguishes missing tokens from exhausted permits |
| **Limiter wait time p50/p95/p99** | How much latency do limits add? |
| **Origin latency p50/p95/p99 and timeouts** | Is the source degrading or recovering? |
| **Pending waiters / queue depth / oldest age** | Are hidden queues or background tasks stalling? |
| **Stale fallbacks / rejects / 429 / 503** | Do UX and overload behavior match contracts? |
| **Retry counts, breaker opens, half-open probes** | Are retries amplifying or probes flooding? |
| **Cache expirations/invalidations/evictions** | Are misses caused by TTL, mutations, or low RAM? |
| **Stale data violations** | Did served data breach hard freshness limits? |
| **Per-tenant fairness** | Is one tenant hogging the budget? |
| **Memory and old-key counts** | Are caches or in-flight registries pressuring memory? |

Separate **client requests**, **cache lookups**, **cache misses**, **leader loads**, and **origin RPCs**—they are not the same unit.

Never use raw cache keys, user IDs, or operation IDs as high-cardinality metric labels. Group by domain/tenant tier/endpoint class; record specific IDs in sampled, access-controlled traces/logs.

### 17.1. Quantitative Analysis Example

Suppose after a group invalidation:

- 1,200 client requests/second.
- 50% hit in L1/L2.
- 600 logical misses/second remain.
- Single-flight collapses them to 120 distinct loader attempts/second.
- Origin limiter budgets 150 calls/second and 20 in-flight calls.

If average source latency is 80 ms, expected in-flight calls for 120 starts/second are roughly:

```text
L ≈ λ × W = 120 × 0.08 = 9.6 calls
```

So 20 permits hold headroom **assuming an unthrottled source**. If latency rises to 250 ms, average demand jumps to:

```text
L ≈ 120 × 0.25 = 30 calls
```

which exceeds 20 permits and forces queuing/rejections. **Keeping rate under 150 is still not enough to protect concurrency.** Monitor both dimensions independently.

## 18. Testing Matrix and Fault Injection

| Case | Pass Condition |
| --- | --- |
| L1 or L2 cache hit | Consumes zero DB tokens/permits if DB isn't called |
| 200 concurrent misses on one key | Loader count stays within contracted single-flight scope |
| 200 misses on 200 distinct keys | Stays under concurrency/rate budgets; no absurd global lock serialization |
| Out of rate tokens | Zero source calls; returns fallback/rejection per contract |
| Out of semaphore permits | Zero leaked permits; zero unbounded waits |
| Loader throws exception | Futures/waiters get errors; permit released; error not cached as FOUND |
| Loader returns NOT_FOUND | Negative-cached only when confirmed, with proper TTL and invalidation |
| Redis limiter unreachable | Fail-open/fail-closed/fallback per policy with alerts firing |
| Autoscale 3 → 10 pods | Global origin cap stays within design |
| Source slows from 80 ms to 2 s | In-flight cap holds active calls; no infinite queue |
| Simultaneous source timeouts | Bounded retries with backoff/jitter; no doubled load |
| Redis L2 hit after L1 miss | Never miscounted as a DB load |
| Prewarm job during live traffic | Background never starves interactive budgets |
| Key invalidated mid-load | Old value never written as fresh; version/generation protected |
| Multiple tenants sharing source | No tenant monopolizes budget against policy |
| Many keys hit TTL together | Origin QPS, p99, and rejections remain within measured bounds |
| Multi-bucket distributed rate limit | Global + tenant quotas enforced per contract without opaque double-charging |
| Full queue or expired deadline | Backpressure works; no unbounded queued tasks |

### 18.1. An Executable Load-Test Script

1. Start cold and record a **no-limiter baseline** strictly in a protected test environment.
2. Drive 1,000 requests/second: 70% to 10 hot keys, rest to sparse keys.
3. Enable single-flight; measure **actual origin loads** and waiter counts.
4. Enable token bucket, vary `r` and `B`; measure rate denials, bursts, and tail latency.
5. Enable semaphore, test `C=8,16,32`; measure p95/p99, timeouts, and DB saturation.
6. Slow the source 10x and verify queues, retries, backpressure, and stale fallbacks.
7. Scale instance counts and verify **total budget**, not just per-pod caps.
8. Inject invalidation mid-load and verify post-refill data correctness/versions.

Conclude the design succeeds only when **latency and source load drop as targeted** without excessive staleness, uncontrolled rejections, or unbounded queues.

## 19. Case Study

A catalog service runs **6 pods**, each with Caffeine L1, sharing Redis L2. Its source API enforces a **900 reads/second** operational cap and the team wants at most **120 concurrent calls cluster-wide**. A new deployment invalidates 3,000 keys at once while receiving ~4,000 client requests/second.

Proposed settings:

```text
Per pod:
- Token bucket 300 tokens/second, burst 200
- Semaphore 30 permits
- No single-flight
- Unbounded queue when permits run out
- Immediate 3 retries on timeout
```

**Questions:**

1. Why does knowing client traffic is 4,000/s not tell you how many calls hit the source?
2. With 6 pods at 300/pod, what is the combined rate ceiling? Does it fit the 900/s budget?
3. With 6 pods at 30 permits/pod, what is the combined in-flight ceiling? Does it fit 120?
4. Why is single-flight needed when many requests miss one hot key?
5. Why can an unbounded queue worsen p99 and memory even if source QPS does not rise?
6. If the source takes 0.1 s/call and needs 900 calls/s, what is average concurrency via Little's Law?
7. If source latency rises to 0.3 s, how does concurrency demand change? Is 120 enough to sustain 900 calls/s under the simplified model?
8. Should a Redis L2 cache hit consume a source API rate token?
9. When permits run out, can expired promotional prices past hard deadlines be served stale? Why or why not?
10. If a distributed Redis limiter fails, what must the team pre-decide?
11. Why do immediate 3x retries on timeout worsen source overload?
12. Pick metrics showing the source is protected while users keep an acceptable experience.

**Reference answers:**

- Client requests may hit or miss cache; single-flight also merges misses into one source call. Count actual **origin calls started**.
- `6 × 300 = 1,800 starts/s`, exceeding 900 if pods spend full quotas; bursts spike even higher briefly.
- `6 × 30 = 180 in-flight`, exceeding 120. With even load and stable pod count, start near 150 tokens/s and 20 permits per pod, and re-coordinate on autoscale.
- Per-key single-flight stops redundant identical loads, without replacing total source caps.
- Unbounded queues inflate backlogs, heap, sockets, and wait times; requests expire before running.
- At 900 calls/s and 100 ms: `L ≈ 900 × 0.1 = 90`.
- At 300 ms: `L ≈ 900 × 0.3 = 270`, above 120; 120 permits at 300 ms sustain only ~`400 calls/s`. Cut admission, serve valid stale, or scale source capacity.
- L2 hits skip the source API, so they consume no source tokens unless a separate Redis budget exists.
- No. Hard business deadlines must never be breached due to missing permits; fail safely or read the source per contract.
- Pre-decide fail-closed, conservative fail-open, bounded local fallbacks, and alerts per hard quota needs.
- Unbacked retries multiply calls right when the source is weakest; enforce shared rate/concurrency budgets, deadlines, jitter, and retry limits.
- Track origin QPS/in-flight, limiter denials, cache hits/misses, single-flight dedupes, wait times, queue ages, p95/p99, 429/503s, timeouts, stale violations, and memory.

## Key Takeaway

**Rate limiting** controls how many source loads start over time; **concurrency limiting** controls how many run simultaneously. They complement and never replace each other. Place admission after cache hits and single-flight so you limit only **actual source work**, pairing token buckets or suitable rate limiters with semaphores/bulkheads, bounded queues, timeouts, and backpressure. In multi-pod deployments, calculate **cluster-wide budgets**, allocate fairly across tenants/workloads, and define fail-open/fail-closed rules for limiter outages. Caffeine and Spring Cache coalesce loaders within provider boundaries; Redis stores shared limiters without providing distributed concurrency safety automatically. TTLs, invalidation, negative caching, stale fallbacks, and versions remain necessary for **freshness and correctness**. Finally, judge success only after measuring **origin QPS, in-flight calls, duplicate loads, p95/p99, rejection rates, queues, memory, and freshness** under both normal load and source degradation.
