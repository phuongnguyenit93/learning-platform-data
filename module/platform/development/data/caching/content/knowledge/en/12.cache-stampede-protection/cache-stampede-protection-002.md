# Multiple Keys Expiring Simultaneously Causing Source Overload (Cache Avalanche)

> **Chapter:** Stampede Protection  
> **Module:** DATA_CACHING  
> **Focus:** Understanding and preventing the phenomenon where many cache keys lose validity simultaneously, triggering a wave of database/upstream accesses; combining TTL, eviction, invalidation, loading mechanisms, Redis, Caffeine, and Spring Cache to protect latency, correctness, and resources.

## Learning Objectives

After this lesson, you will be able to:

1. Explain **cache avalanche** and distinguish it from a **single hot-key cache stampede**, **cache penetration**, and a cache outage.
2. Estimate source load spikes when cache hit rates drop, and identify the load threshold beyond which a database/upstream can no longer serve stably.
3. Analyze the causes that make many keys expire close together: uniform TTLs, batch warm-up, deployments/version rotation, bulk flushes, eviction, or cache failures.
4. Design **TTL jitter**, proactive refresh, bounded preloading, and multi-tier caching without exceeding the data freshness contract.
5. Combine **per-key single-flight** with **total load limits**, rate limits, bulkheads, circuit breakers, deadlines, and intentional degradation.
6. Apply these principles with Caffeine, Redis, and Spring Cache, and measure effectiveness via cache miss bursts, load concurrency, DB QPS, p95/p99, memory, and stale age.

## 1. What Is a Cache Avalanche?

A **cache avalanche** is a situation where a **large set of keys** simultaneously loses the ability to serve valid values within a short interval, forcing many requests to query or recompute data from the backing source at once. If the resulting traffic exceeds database/API capacity, the failure can cascade from the cache into connection pools, thread pools, queues, upstreams, and ultimately the entire application.

Consider an e-commerce site with many category keys:

```text
catalog:tenant-42:category-001
catalog:tenant-42:category-002
catalog:tenant-42:category-003
...
catalog:tenant-42:category-200000
```

A warm-up job writes these keys into Redis around 09:00 and sets `EX 600` on every key. Around 09:10, many keys are accessed again after their TTL expires. If these requests hit the database unthrottled, query volume can multiply several-fold within seconds.

**Core point:** this is a problem of a *key set* and **aggregate source load**, not merely a single key accessed by many users.

### Propagation Path Diagram

```mermaid
flowchart TD
    A["Many entries hit TTL close together"] --> B["Cache hit rate drops suddenly"]
    B --> C["Many requests miss cache concurrently"]
    C --> D["DB / API receives massive load"]
    D --> E{"Does source have enough capacity?"}
    E -- "Yes" --> F["Reload cache, recover"]
    E -- "No" --> G["Queueing + latency + timeouts increase"]
    G --> H["Retry storms / thread pools exhausted"]
    H --> I["Cascading failure"]
```

An avalanche can happen even when Redis is completely healthy: Redis returns `miss` according to policy, but the volume of work pushed down to the source exceeds system capacity.

## 2. Distinguishing Avalanche, Stampede, Penetration, and Cache Outage

These terms are related, but their optimal mitigations are not identical.

| Phenomenon | Characteristic | Example | Priority Mitigation |
| --- | --- | --- | --- |
| **Cache stampede / hot-key breakdown** | Many requests miss **one hot key** and load it concurrently | 10,000 concurrent requests asking for `homepage` | Per-key single-flight, hot-key refresh, bounded stale |
| **Cache avalanche** | **Many keys** expire, are deleted, or become unavailable close together | 100,000 product keys hit TTL together | TTL jitter, total load throttling, bounded rollout/warm-up, bulkheads |
| **Cache penetration** | Repeated requests for non-existent/uncacheable keys | Bots probing millions of non-existent product IDs | Input validation, negative cache with proper TTL/auth, abuse blocking |
| **Cache outage** | Cache tier is unreachable or reset | Redis failover/outage, cluster loses hot data | Fallbacks, bounded source loading, local cache where appropriate, recovery |
| **Eviction storm** | Many keys lost due to insufficient capacity | Redis near `maxmemory` evicting hot keys | Sizing, admission, eviction policy, and memory monitoring |

Multiple phenomena can occur **at the same time**: Redis downtime makes all keys unavailable, every request misses, and hot keys also suffer stampedes. When investigating, identify the **scope of affected keys**, **cause of misses**, and **which source bears the load**, rather than picking a mitigation by name alone.

**Common mistake:** applying per-key single-flight and assuming avalanche is solved. If 50,000 different keys miss together, single-flight can still spawn **50,000 distinct loads**. Protecting the database requires **capping total loading work**.

## 3. Quantifying the Danger with Numbers

Suppose an API receives 20,000 requests/second. Under normal operation:

- Cache hit rate: 95%.
- Cache miss rate: 5%.
- Each miss generates one DB query of roughly equal cost for simplicity.
- The DB can stably serve up to 3,000 queries of this kind per second.

Normal DB load from cache misses:

\[
Q_{\text{normal}}=20{,}000\times(1-0.95)=1{,}000\ \text{queries/s}
\]

When an avalanche drives the miss rate up to 70%:

\[
Q_{\text{avalanche}}=20{,}000\times0.70=14{,}000\ \text{queries/s}
\]

The incoming load is now **14 times** baseline and roughly **4.7 times** the sustainable capacity of 3,000 queries/s.

If the gap between incoming load and processing capacity is left unbounded, queued work can grow at nearly:

\[
14{,}000-3{,}000=11{,}000\ \text{queries/s}
\]

This is an idealized estimate that excludes rejected requests, timeouts, backpressure, query mix, concurrent connections, or retries. In reality, unbounded queues and retries create feedback loops that worsen the situation.

### Three Numbers You Need Before Choosing a Solution

1. **Peak request traffic** and its distribution by endpoint/tenant.
2. **Source capacity at acceptable latency**, not just maximum QPS before crashing.
3. **Short-window miss rate** (1–10 second windows), not just hourly averages.

A 97% hit rate on a 5-minute dashboard can still hide a 15-second miss burst causing severe timeouts. Measure p95/p99, QPS, and active loads over windows matching incident durations.

## 4. Common Causes of Avalanches

### 4.1. Uniform TTL When Creating Keys in Bulk

A job loads 100,000 keys at 09:00 and assigns `TTL = 600s` to all of them. Clustered expiration is the easiest cause to spot.

### 4.2. Deploying a New Key Version

A new release switches from `product:keyfmt-v3:*` to `product:keyfmt-v4:*`. Every new request looks up an unpopulated namespace and triggers a wave of **cold misses**. This creates an avalanche effect even though old v3 keys never expired.

### 4.3. Broad Invalidation

An update or administrative command deletes all of `catalog:*` while the catalog contains many hot keys. The cache loses value in a short window and floods the database with read load.

### 4.4. Redis Restart, Flush, or Failover

The cache becomes unavailable or many hot entries vanish. If the application immediately bypasses the cache for **every** request, the source receives the full traffic previously absorbed by Redis.

### 4.5. Bulk Eviction Due to Capacity Shortfall

The working set exceeds the memory budget, especially when rolling out two versions in parallel or when one tenant creates many single-use keys. Evicting hot keys drives misses up, making teams suspect TTL issues even though capacity is the root cause.

### 4.6. Dependent Data Switched by Generation

When switching `datasetGeneration = 41 → 42`, computed results for generation 42 do not exist yet. This protects correctness, but you must account for warm-up costs and backpressure when many new keys are accessed simultaneously.

## 5. Timeline of an Avalanche Wave

```mermaid
sequenceDiagram
    participant Clients as Many clients
    participant API as API replicas
    participant Redis as Redis
    participant DB as DB
    Note over Redis: 09:00 Many keys loaded with identical TTL
    Note over Redis: 09:10 Keys expire close together
    Clients->>API: GET many products/categories
    API->>Redis: GET K1, K2, K3, ...
    Redis-->>API: Bulk MISS
    API->>DB: LOAD K1, K2, K3, ...
    Note over DB: QPS / connections / queues surge
    DB-->>API: Slow responses or timeouts
    API-->>Clients: P95/P99 and error rates rise
```

Even if each key only loads **once**, the sheer number of keys needing reload can exceed the DB budget. If a single key is contested by many requests while loading, per-key stampedes add duplicate overhead on top.

You must handle **both dimensions simultaneously**:

- **Across keys (horizontal):** cap the total number of distinct keys allowed to load concurrently.
- **Within a key (vertical):** prevent thousands of requests from redundantly loading the same key.

## 6. First Line of Defense: TTL Jitter

**TTL jitter** is the technique of dispersing entry TTL expirations instead of giving all entries the exact same fixed duration.

If policy allows an entry to live at most 600 seconds, you can choose a random TTL within a range:

\[
TTL_i = 600s - U(0,60s)
\]

Each key then has a TTL between 540 and 600 seconds. Jitter is **subtracted from the maximum TTL**, avoiding extending lifetimes beyond the configured 600 seconds.

### Why Not Always Add Jitter?

For example, `TTL = 600s + random(0,60s)` lets entries live up to 660 seconds. If 600 seconds is the **maximum lifetime from cache put**, adding jitter violates the contract. When the requirement is a minimum TTL rather than a freshness cap, the rule can differ; define boundaries before choosing a distribution.

Maximum cache TTL **is not by itself a staleness bound after DB commit**. If the source changes right after an entry is loaded, even 540–600 seconds is far too long for a business rule requiring updates within 5 seconds. Invalidation/versioning is still required when freshness SLAs are short.

### Benefits and Limits

Jitter makes keys become eligible for expiration at staggered times. However, actual peak reduction also depends on:

- How many keys are actually read again.
- Traffic distribution and hot/cold skew.
- Jitter spread and write-time correlation.
- Source reload speed and duplicate loads per key.
- Non-TTL events such as Redis outages or full flushes.

If 120,000 keys *all actually need refilling* and expirations are uniformly spread over 120 seconds, the average keys expiring per second is near:

\[
120{,}000/120 = 1{,}000\ \text{keys/s}
\]

This is only an estimate of *expiration timestamps*, not an exact prediction of DB QPS. Cold keys may not be read after expiration, whereas hot keys can trigger multiple concurrent misses without single-flight.

## 7. Implementing Safe TTL Jitter with Redis

The following Java snippet illustrates a TTL policy **never exceeding** a chosen limit:

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class CacheTtls {
    private CacheTtls() {}

    public static Duration jitteredBelow(
            Duration maxTtl,
            Duration maxJitter) {
        if (maxTtl.isZero() || maxTtl.isNegative()) {
            throw new IllegalArgumentException("maxTtl must be positive");
        }
        if (maxJitter.isNegative()) {
            throw new IllegalArgumentException("maxJitter must be non-negative");
        }

        long maxMs = maxTtl.toMillis();
        long jitterMs = maxJitter.toMillis();

        // Avoid TTL = 0 and sub-millisecond resolution loss.
        if (maxMs < 2L) {
            throw new IllegalArgumentException("TTL must be >= 2 ms");
        }

        long cap = Math.min(jitterMs, maxMs - 1L);
        long subtract = ThreadLocalRandom.current().nextLong(cap + 1L);
        return Duration.ofMillis(maxMs - subtract);
    }
}
```

Usage with Spring Data Redis in a direct cache adapter layer:

```java
Duration ttl = CacheTtls.jitteredBelow(
    Duration.ofMinutes(10),
    Duration.ofSeconds(60)
);

// key/value normalized and serialized appropriately by the application.
redisTemplate.opsForValue().set(key, serializedValue, ttl);
```

**Things to verify:**

- `jitteredBelow` is an example with millisecond precision and does not handle arbitrary extreme `Duration` values; production code must validate SDK limits and overflow before multiplying/converting.
- `ThreadLocalRandom` is suitable for load spreading, **not** for generating security secrets/tokens.
- Writing the value and setting the TTL should happen in a single expiry-capable operation, avoiding a state where the key is written without a TTL if a second command fails.
- This policy applies wherever **new entries are written or overwritten**. If another writer still uses a fixed TTL, keys can still expire in clusters.
- When `maxJitter = 0`, it returns a fixed TTL. You must measure the actual expiration distribution to see if the jitter spread is wide enough.

If you use Spring Cache's `@Cacheable` with `RedisCacheManager` configured with a single fixed TTL per group, do not assume the code above is invoked automatically. For per-entry TTLs, you need an adapter or a dynamic TTL mechanism supported by your version/provider, along with real read/write/invalidate tests.

## 8. TTL Jitter Cannot Replace Capacity Planning

Suppose the source can only sustain 300 loads/second. Spreading 120,000 keys over 120 seconds creates an average of 1,000 keys eligible to expire per second; with hot-key revisits, the source can still be overloaded.

Therefore, treat jitter as a way to **smooth load demand**, and then design a total cap:

\[
Q_{\text{load allowed}}
\leq
Q_{\text{source safe budget}}
\]

The source budget must include non-cached business queries; never allocate 100% of DB capacity to cache refills.

Proper admission and eviction settings matter as well. If the cache spends 50% of its memory on one million single-read filter keys, increasing TTL or jitter only prolongs the waste. You usually need to select reusable keys, cap entry counts, and apply appropriate eviction policies.

## 9. Second Line of Defense: Throttled Preloading and Refresh

**Prefetch/warm-up** loads data likely to be heavily read before peak traffic arrives. **Refresh-ahead** refreshes a subset of hot keys before they expire or before a version switch.

Both techniques help if controlled:

1. Select **hot keys** based on real access patterns, rather than blindly preloading the entire keyspace.
2. Stagger refresh schedules with jitter, avoiding synchronized crons across every replica.
3. Enforce QPS and concurrent load limits against the DB/upstream.
4. Prioritize high-value data of reasonable size.
5. When the source errors or slows down, throttle refresh back; never let warm-up jobs exhaust the connection pool.
6. Publish results with revision/generation guards so older versions do not overwrite newer ones.
7. Ensure post-refresh TTLs match the freshness contract rather than extending lifetimes indefinitely.

### Refresh Does Not Necessarily Run on an Exact Schedule

In Caffeine, `refreshAfterWrite` marks an entry **eligible** for refresh when accessed if an appropriate loader is present; do not mistake it for a cron that scans and refreshes every entry at exact second N. Behavior for returning stale values during refresh or on refresh failure must be verified against the API and library version.

### Warming Up During a Cache Key Version Change

A rollout from `catalog:v3:*` to `catalog:v4:*` can cause widespread cold misses. Instead of letting initial user requests load every v4 key on their own:

- Warm up the hot v4 key set via a batch scheduler.
- Shift traffic gradually once operational checks pass.
- Run a canary to observe hit rates and DB QPS.
- Reserve source recovery headroom in case of rollback.
- Do not assume fresh/valid v3 keys can be reused under the v4 schema.

Do not preload every combination of tenant × locale × filter when the Cartesian product is huge; that cost itself can trigger a self-inflicted avalanche.

## 10. Third Line of Defense: Per-Key Single-Flight

When multiple requests miss **one** key concurrently, only one primary loader should produce the result while other callers share the in-progress work.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Cache / single-flight
    participant DB as DB
    A->>C: get(K)
    C->>DB: load(K)
    B->>C: get(K)
    C-->>B: wait on same in-flight load
    DB-->>C: return value K
    C-->>A: return result
    C-->>B: return result
```

Caffeine provides atomic loader/mapping APIs to avoid multiple concurrent computations for the same key within a single cache instance, for example:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<ProductKey, ProductDto> cache = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofMinutes(10))
    .recordStats()
    .build();

ProductDto product = cache.get(
    productKey,
    key -> repository.loadProduct(key)
);
```

Types `ProductKey`/`ProductDto`/`repository` belong to the application. `cache.get(key, mappingFunction)` coordinates computation for the same key per the provider's mechanism in **that JVM**, but does not coalesce misses across instances, does not solve 50,000 distinct keys missing at once, and does not guarantee loaders will not block threads.

**Decision point:** single-flight addresses *duplicate load on the same key*, whereas an avalanche also requires **capping total load across distinct keys**.

## 11. Capping Total Load: Bulkheads, Semaphores, and Bounded Queues

If the DB has a safe refill budget of around 500 in-flight requests or a measured QPS cap, the application needs **backpressure** instead of forwarding every miss at once.

A basic design:

```text
Cache miss
   |
   +--> join existing in-flight load for this key (single-flight)
   |
   +--> if new key: acquire global/tenant load permit
             |
             +--> granted -> load with timeout -> version-safe publish
             |
             +--> denied
                      -> stale if business permits
                      -> valid fallback
                      -> or fail fast / retry-after
```

### Useful Limits

| Limit | Which Resource Does It Protect? |
| --- | --- |
| **Per-key single-flight** | Prevents duplicate loads for one key |
| **Global in-flight cap** | Caps concurrent distinct-key loads on an instance |
| **Per-tenant quota** | Prevents a spiking tenant from exhausting the shared budget |
| **Bounded executor queue** | Prevents unbounded queues from holding requests/Futures/buffers |
| **DB connection pool limit** | Keeps connections within what the DB can serve |
| **Rate limit/QPS token bucket** | Throttles load start rate per second |
| **Deadlines and timeouts** | Prevents holding permits/connections too long when the source is slow |
| **Load shedding** | Controlled rejection before the app and source collapse |

**Do not equate a per-instance limit with a system-wide limit.** If there are 20 replicas and each allows 100 concurrent loads, the source can receive 2,000 loads. Multiply by peak replica count, subtract headroom for other source queries, and adjust for topology.

For distributed rate limiting, enforcing a cluster-wide load start rate requires an appropriate coordination mechanism rather than relying solely on local semaphores. A per-key distributed lock also does not replace a global QPS budget.

## 12. Source Failures and Responding When Capacity Runs Out

When a cache misses while the source has hit its limit, there are three main options:

1. **Serve bounded stale data**, only when permitted by the business.
2. **Use a defined fallback** such as a default catalog, a semantically valid empty result, or content from a verified snapshot.
3. **Fail fast**: return an error/HTTP 503 or contracted code with appropriate retry signals, rather than holding requests in an unbounded queue.

Never return a fabricated value like `0` for product price, `false` for permissions, or “in stock” when the source is failing. A wrong fallback can cause greater damage than partial unavailability.

### Circuit Breakers and Timeouts

A circuit breaker reduces calls to a failing/slow source, giving the system room to recover. However, it requires:

- Open/closed/half-open rules and a limit on probe requests.
- Timeouts at the network/query layer, not just at the HTTP caller.
- Releasing permits/connections when tasks finish or fail.
- Retries with jittered backoff and a total budget, without multiplying load on the source.
- Avoiding synchronized mass retries across every replica on the same cycle.

When the cache is unavailable, “every request goes straight to the DB” is a dangerous choice unless the DB is sized for 100% of traffic. Graceful degradation and load shedding are part of resilience design.

## 13. Stale-While-Revalidate: Saving Latency Requires a Freshness Contract

A common model:

- **Fresh TTL:** value can be served directly while fresh per policy.
- **Stale grace:** a short window allowing an old version to be served while refresh runs.
- **Absolute stale limit:** a hard limit past a business cutoff if applicable.
- **Refresh loader:** runs within limits, without loading the same key multiple times.

Example policy table:

| Data Group | Can Serve Stale During Avalanche? | Condition |
| --- | --- | --- |
| UI category labels | Possibly | Old version within allowed threshold, no critical permission changes |
| Product recommendations | Possibly | Labeled as “recommendations”, not used to lock price/inventory |
| Displayed price | Contract-dependent | Checkout step must verify with the authoritative source |
| Authorization state | Usually unsafe | Never use expired state to grant access |
| Payment/checkout limits | Do not use stale for decisions | Authoritative read/transaction or fail closed |

**TTL is not maximum source staleness.** If the DB changes immediately after cache population, the value can be stale long before reaching the fresh TTL. A 30-second stale grace plus a 600-second TTL does not prove data is at most 30 seconds behind commit.

During prolonged source outages, do not keep serving stale indefinitely just because users want fast API responses. Every stale fallback must have an **explicit stop condition** and be tracked via stale-served counts and ages.

### Notes on L1 and L2 Caches

Caffeine L1 may load a value from Redis L2 right before Redis TTL expires, and then grant a fresh L1 TTL. This extends the serving lifetime of the underlying data. To bound entry age across tiers, propagate the remaining TTL/appropriate deadline instead of granting a full new cycle to old values. To bound staleness relative to the DB, add revision/invalidation checks; remaining TTL only reflects the Redis lifetime.

## 14. Caffeine: Variable Expiration to Spread Expiration Times

When cached as objects inside the JVM, Caffeine supports custom expiry policies. The following example illustrates creating TTLs up to 10 minutes long, randomly reduced by up to 60 seconds:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

class JitteredExpiry implements Expiry<ProductKey, ProductDto> {
    private static final long MAX_NANOS =
        Duration.ofMinutes(10).toNanos();
    private static final long JITTER_NANOS =
        Duration.ofSeconds(60).toNanos();

    private long nextTtlNanos() {
        long jitter =
            ThreadLocalRandom.current().nextLong(JITTER_NANOS + 1);
        return MAX_NANOS - jitter;
    }

    @Override
    public long expireAfterCreate(
            ProductKey key, ProductDto value, long currentTime) {
        return nextTtlNanos();
    }

    @Override
    public long expireAfterUpdate(
            ProductKey key, ProductDto value,
            long currentTime, long currentDuration) {
        return nextTtlNanos();
    }

    @Override
    public long expireAfterRead(
            ProductKey key, ProductDto value,
            long currentTime, long currentDuration) {
        // Keep remaining duration; reads do not extend expiry.
        return currentDuration;
    }
}

Cache<ProductKey, ProductDto> cache = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfter(new JitteredExpiry())
    .recordStats()
    .build();
```

**Limitations of this example:**

- `ProductKey`/`ProductDto` are application types; this is illustrative code assuming a Caffeine dependency.
- `MAX_NANOS` and `JITTER_NANOS` are example policy values, not universal TTLs for every dataset.
- Custom expiry only spreads expiration times **within a single instance**; it does not cap total DB loads across the cluster.
- If a late loader puts an old v1 value into the cache, a fresh TTL can keep v1 served. You must guard revision/generation on the populate path.
- `maximumSize` bounds entry count, not heap byte budget; measure size/eviction/GC and consider weights if value sizes vary widely.

## 15. Spring Cache: What Does sync=true Solve?

Spring Cache provides the `sync=true` attribute on `@Cacheable` to request per-key load coordination via a supporting cache provider:

```java
@Cacheable(
    cacheNames = "product-details",
    key = "#tenantId + ':' + #productId + ':' + #locale",
    sync = true
)
public ProductDto getProduct(
        String tenantId, String productId, String locale) {
    return productRepository.load(tenantId, productId, locale);
}
```

**Do not overgeneralize beyond the actual contract:**

- Actual coordination behavior depends on the chosen `CacheManager` and cache implementation. Always test the exact provider.
- `sync=true` does not create a distributed lock across JVMs simply because multiple service instances point to Redis.
- It prevents some duplicate per-key loads, but does not limit the number of **different keys** missing simultaneously.
- Spring Cache does not automatically provide TTL jitter, global load budgets, stale grace, or version fencing.
- Cache keys must include tenant, locale, and permission scope if they affect output; a cross-tenant cache hit is worse than a miss storm.

If a workload uses Spring Cache + Redis, you may need an explicit **loader coordinator** at the service or gateway layer to control total concurrency, QPS, and fallbacks, rather than expecting a cache annotation to protect the database by itself.

## 16. Redis: Investigating Expiration and Eviction Bursts

Redis provides several metrics to distinguish TTL-driven avalanches from cache capacity issues or outages:

```redis
INFO stats
INFO keyspace
INFO memory
INFO clients
PTTL catalog:v4:t42:category-17
```

Commonly inspected fields include:

| Metric | Interpretation and Notes |
| --- | --- |
| `keyspace_hits` and `keyspace_misses` | Total Redis hits/misses; take **deltas over time** rather than drawing conclusions from raw counters |
| `expired_keys` | Total keys Redis has processed as expired; does not necessarily match the exact number of requests missing per second |
| `evicted_keys` | Keys removed due to maxmemory/eviction; sharp increases point to insufficient capacity |
| `used_memory` / `used_memory_rss` | Dataset and process memory; RSS may differ due to allocator/buffers |
| `connected_clients`, blocked clients | Signs of connection and operational pressure |
| `PTTL key` | Remaining lifetime of a specific key in ms; `-1` means no expiry, `-2` means key does not exist |
| Redis latency, CPU, command rate | Is Redis overloaded or still returning misses fast? |
| Key count by namespace/tenant | Distinguishes old data versions, new keys, and skew across groups |

**Measure carefully:** calling `PTTL` directly on many keys also generates load. Never run `KEYS *` in production to inspect expiring keys. To check TTL distributions, use budgeted sampling or a bounded scanning tool; `SCAN` is incremental and does not produce an atomic snapshot.

When Redis `INFO stats` shows `expired_keys` rising, correlate timestamps with request misses/DB QPS. A cache outage can cause the application to bypass Redis and drive high DB load while Redis **does not record misses** during its unavailability.

## 17. Multi-Tier Scenario: Redis Is Healthy Yet the DB Still Overloads

A system has 8 Spring Boot instances, each with Caffeine L1, sharing Redis L2. Many hot keys in L1 were loaded in the same batch and hit TTL within the same minute.

There are three possibilities:

1. **L1 miss, Redis hit:** spares the DB; mainly increases Redis traffic and serialization.
2. **L1 miss, Redis also misses:** requests hit the DB; if many keys expire at both tiers, a severe avalanche occurs.
3. **L1 miss, Redis unavailable:** the application chooses to read the DB directly; without limits, the DB absorbs the entire burst.

**Protection design:**

- Stagger TTLs or refresh times across L1 instances and inside Redis.
- When fetching from L2, never grant an L1 TTL longer than the provable validity budget of the L2 value.
- Cap total loads after an L2 miss, not just from L1.
- Protect the read path with circuit breakers/bulkheads when Redis is unavailable.
- Ensure no single tenant can monopolize the refill pool.
- When the DB commits data changes, propagate invalidation/versions to all tiers rather than using large TTLs as an excuse to skip correctness.

If Redis is the shared cache, L1 can still serve hot keys during an outage **if values still satisfy the freshness contract**. Never reuse revoked-permission or expired data just to protect availability.

## 18. Preventing Avalanches During Bulk Invalidation

There are cases where bulk deletion is **the right thing to do**: for example, when permission rules change or a new dataset is published. You cannot simply lengthen TTLs to avoid the miss wave.

Instead of deleting everything and letting requests stampede the DB, you can:

1. **Versioned keys/generations:** new readers use the new namespace; old data expires per policy. Prewarm hot keys of the new generation.
2. **Invalidate strictly the affected scope:** avoid wiping every tenant when only one tenant changed.
3. **Phased rollouts:** shift a fraction of traffic to the new namespace while monitoring DB QPS.
4. **Rate-limited backfill:** gradually populate the new cache before switching all traffic, publishing only from the right source version.
5. **Bounded load + fallback:** when the source exceeds budget, throttle or shed load in a controlled manner.
6. **Retain necessary immutable versions:** do not delete old keys immediately if rollbacks or history still depend on them; that is a separate lifecycle decision.

**Do not sweep/delete the old namespace broadly right while shifting traffic** if doing so creates extra misses and overloads the source. Releases, invalidation, warm-up, and cleanup must be coordinated.

## 19. Correctness Boundary: Stampede Protection Does Not Create Consistency

Preventing multiple requests from calling the source concurrently does not guarantee the loaded result is the **right version**.

Timeline:

```text
t0   Cache miss K; loader A reads source revision 10
t1   Writer commits revision 11; invalidates K
t2   Loader A finishes late, puts revision 10 with a fresh TTL
t3   Subsequent requests hit revision 10 without querying the source
```

Single-flight can even cause multiple requests to **share a stale result** if the running task read an outdated snapshot. Measures must work together:

- Keys include tenant/locale/rulesVersion and all output-affecting dependencies.
- Post-commit invalidation, with outbox/events if signals must not be lost.
- Prevent stale loaders/refreshes from publishing using revisions/generations or proper fencing.
- Read paths verify minimum accepted revision where read-your-writes is required.
- Stale fallbacks are limited to permitted data, bounded, and detectable once expired.

**Priority:** for permissions, balances, checkout, or transaction-critical inventory, the authoritative source/transaction takes precedence over cache hit ratios and timeout avoidance.

## 20. Coordinating Multi-Layer Defenses

A practical decision sequence:

```mermaid
flowchart TD
    A["Request with accurate cache key"] --> B{"Fresh cache hit?"}
    B -- "Yes" --> C["Return valid value"]
    B -- "No" --> D{"In-flight load running for key?"}
    D -- "Yes" --> E["Join load with request deadline"]
    D -- "No" --> F{"Source budget / permit available?"}
    F -- "Yes" --> G["Start load with timeout"]
    G --> H{"Source data valid and right revision?"}
    H -- "Yes" --> I["Publish with version guard + TTL jitter"]
    I --> C
    H -- "No" --> J["Fallback or error per contract"]
    F -- "No" --> K{"Stale permitted?"}
    K -- "Yes" --> L["Serve stale within bounds, do not reset TTL indefinitely"]
    K -- "No" --> J
    E --> H
```

Note that this diagram is conceptual: the join-in-flight branch receives the result/exception of the running load; it must not publish the same result a second time. Deadlines and timeouts of waiting requests **must not accidentally cancel shared work** still needed by other requests.

When no permits remain and only an **expired** old value exists, never serve stale against contract. The system must accept intentional error responses to avoid serving wrong data.

## 21. SLOs, Metrics, and Alerts

Avalanches are best detected by **correlating multiple metrics** rather than looking at a single hit-rate chart.

| Metric | Question to Answer |
| --- | --- |
| `cache_hits_total / cache_misses_total` | How much did the miss rate change over 1–10 seconds? |
| `cache_expired_total` | Are many entries expiring simultaneously? |
| `cache_evicted_total` | Is there a capacity-driven eviction storm? |
| `cache_load_started_total` | How many load jobs actually started? |
| `cache_inflight_loads` | How many keys are loading concurrently? |
| `cache_coalesced_waiters_total` | How many same-key requests is single-flight coalescing? |
| `cache_load_rejected_total` | How many misses were denied permits or shed? |
| `cache_load_queue_wait_seconds` | How long do jobs wait on executor/source? |
| `cache_load_duration_seconds` | Key load time p50/p95/p99 |
| `db_query_qps / db_active_connections` | Is the source approaching its safe budget? |
| `db_timeout_total / retry_total` | Is the incident causing retry amplification? |
| `api_latency_p95/p99 / error_rate` | How much latency and error are users seeing? |
| `stale_served_total / stale_age_seconds` | Is correctness being traded off to shed load? |
| `cache_memory / eviction / cardinality` | Is capacity the underlying root cause? |

In Redis, `expired_keys` and `evicted_keys` are server-level counters, not broken down by cache name by default. With Caffeine, some stats are built in, while queue wait, rejected loads, or stale age typically require service-level instrumentation.

**Avoid metric labels with raw keys**, user IDs, or query strings; high cardinality strains observability memory and can leak sensitive data.

### Example SLOs

- Read endpoint p99 latency stays below 500 ms under declared load.
- When 70% of keys miss concurrently, DB refill QPS stays under the 2,000/s safe budget.
- Overloaded requests are handled via clear fallbacks/503s without exhausting the connection pool.
- Stale values are only served for permitted data classes and never exceed freshness limits.

These are **illustrative** thresholds that must be calibrated to your real system. Alerts should fire before DB connection saturation, timeouts, and retries escalate together.

## 22. Testing Avalanches Under Controlled Scenarios

Testing a single hot key is not enough. You must trigger **many distinct keys missing concurrently** under bounded load to measure protection mechanisms.

| Scenario | How to Reproduce in Test | What to Verify |
| --- | --- | --- |
| Thousands of keys with same TTL | Load 10,000 keys in a short window, let them expire together | Peak source load, queue depth, and p99 |
| TTL jitter | Load the same key set with staggered TTLs | Expiration distribution, miss burst reduction |
| Many cold keys post-release | Switch to unpopulated keyfmt-v2 | Warm-up/rollout and source budget |
| Same-key single-flight | Send 100 concurrent requests for one hot key | Actual loads per instance |
| Many distinct keys | Send requests for 5,000 missing keys | Does the global concurrency cap work? |
| Redis unavailable | Block Redis for part of the test | Does not push all traffic to DB beyond budget |
| Redis memory full | Force eviction in a dedicated environment | Identify eviction misses, not mistaken for TTL |
| DB 10x slower | Inject faults into loader | Deadlines, queue bounds, and circuit breaker work |
| Stale fallback | Stop upstream while cache holds old values | Only permitted data classes serve stale |
| Writer updates mid-load | Commit new revision before old loader completes | Old revision is not published |
| Multiple replicas | Run N instances missing the key set concurrently | Total DB QPS stays within cluster budget |
| Tenant traffic spike | One tenant creates massive new keys | Quotas/bulkheads protect other tenants |
| Incident recovery | Restore DB/Redis health | Warm-up does not cause a second load wave |

**Load testing safety rule:** enforce RPS caps, time limits, key limits, and kill switches. Never flush caches or inject sudden bursts in production just to simulate an avalanche.

### Measuring Each Mitigation Properly

Compare at least three configurations on the same workload:

1. Fixed TTL, no throttling.
2. TTL jitter + per-key single-flight.
3. TTL jitter + single-flight + global load budget and proper fallback.

Record miss bursts, p95/p99, DB QPS, in-flight loads, error/stale rates, and memory concurrently. Measuring only average hit rate misses the core protection benefit during source peaks.

## 23. Runbook During an Active Avalanche

When DB QPS and API latency rise together:

1. **Confirm signals:** short-window hits/misses, expired/evicted counters, Redis errors, recent deployments, bulk invalidations, cache key versions.
2. **Classify root cause:** synchronized TTLs, Redis outage, cold cache, eviction, or source slowdown; one incident may combine multiple causes.
3. **Protect the source first:** activate prepared rate limits, bulkheads, queue bounds, load shedding, and circuit breakers.
4. **Control retries:** dampen synchronized retries, enforce backoff/jitter, prevent expired-deadline requests from generating further load.
5. **Serve stale strictly per policy:** display data may degrade; payment/authorization decisions must use the source or fail closed.
6. **Pause miss-inducing operations:** non-essential bulk invalidations, aggressive warm-ups, running namespace cleanups.
7. **Controlled recovery:** warm hot keys in batches, ramp traffic gradually, do not unleash all loaders simultaneously.
8. **Monitor aftermath:** DB connections, p99, Redis memory, cache hit recovery, and stale age; lift limits only after the source stabilizes.
9. **Investigate root cause:** TTL histograms, key format changes, wrong capacity, overlapping crons, event failures, or missing per-tenant quotas.

Do not blindly increase timeouts. Longer timeouts when the source is already overloaded only hold more threads, connections, and queues, prolonging the incident.

## 24. Practice Exercise: Protecting a Multi-Tenant Catalog API

A catalog service has:

- Peak traffic of 12,000 requests/second.
- Redis L2 with 240,000 keys, many warmed up simultaneously; fixed 10-minute TTL.
- 12 Spring Boot replicas, each with Caffeine L1.
- Normally 90% of requests are served from cache (combined L1/L2), meaning ~1,200 requests/second reach the source.
- The database can stably handle up to 3,000 cache-refill queries/second after subtracting other business workloads.
- When keys expire together, total miss rate jumps to 60% briefly.
- Certain categories may be at most 30 seconds stale after a source update; checkout product prices must be verified at the authoritative source.

### Questions

1. What is the theoretical source load from cache misses under normal operation and during the avalanche?
2. How many times normal load is the post-expiry miss peak, and how many times the 3,000 QPS safe budget?
3. If expirations of the 240,000 keys are spread over 120 seconds, how many keys expire per second on average assuming a uniform distribution? Why is that not the exact DB QPS?
4. If Caffeine uses per-key single-flight, is that enough to protect the database?
5. Design a total load limit given 12 replicas and only 3,000 DB QPS allocated to refills.
6. Choose a stale policy for categories and for checkout decisions; does a 10-minute TTL satisfy 30-second post-update freshness?
7. When Redis failover causes requests to bypass cache, how should the application respond to avoid collapsing the DB?
8. Select at least eight metrics and three tests to prove the solution mitigates avalanches.

### Suggested Answers

**Q1 — QPS:**

\[
Q_{\text{normal}}=12{,}000\times(1-0.90)=1{,}200/s
\]

\[
Q_{\text{avalanche}}=12{,}000\times0.60=7{,}200/s
\]

**Q2 — Ratios:** the avalanche generates **6x** normal source load and **2.4x** the 3,000 QPS safe budget.

**Q3 — Spreading expiration times:**

\[
240{,}000/120=2{,}000\ \text{keys/s}
\]

That is the *average keys expiring* under assumptions, not real DB load. Cold keys may not be read again; hot keys may trigger multiple concurrent requests; and baseline misses unrelated to expiry still occur. Measure the workload and add QPS caps.

**Q4 — Single-flight:** only reduces duplicate queries for the **same key within a cache instance**; it does not stop thousands of distinct keys or coordinate across all replicas.

**Q5 — Budget:** enforce a global refill QPS budget below 3,000, leaving headroom for other workloads and bursts. If using per-replica limits only, account for 12x when all replicas run; combine per-tenant quotas, bounded concurrency, load shedding, and appropriate distributed coordination.

**Q6 — Freshness:** a 10-minute TTL does not guarantee 30-second freshness after DB updates. You need event invalidation/revisions or bounded source verification on the read path. Serve stale categories only under permitted conditions; checkout must never rely on stale prices/inventory for decisions.

**Q7 — Redis outage:** do not push all 12,000 requests/s to the DB if it only sustains 3,000 refill QPS. Cap load, use still-valid local caches, apply intentional fallbacks or fail fast; recover gradually and monitor the source.

**Q8 — Metrics/tests:** short-window cache hits/misses, expired/evicted counts, in-flight loads, coalesced waiters, rejected loads, DB QPS/connections, request p95/p99, timeouts/retries, memory, and stale age. Test simultaneous expiry of 10,000 keys, concurrent multi-key misses across 12 replicas, Redis unavailability, slow DB, and old loaders completing after commits.

## 25. Cache Avalanche Protection Implementation Checklist

- [ ] Distinguished multiple keys missing together from a single hot-key stampede.
- [ ] Measured peak RPS, baseline hit rate, and source safe load budget.
- [ ] Identified keys created together via warm-up, cron, rollout, or bulk invalidation.
- [ ] Verified TTL jitter distribution is measured and never exceeds hard expiry where required.
- [ ] Planned hot-key warm-up/refresh in batches with QPS caps.
- [ ] Implemented per-key single-flight with a clearly defined scope.
- [ ] Enforced global/per-tenant limits for distinct keys missing concurrently.
- [ ] Bounded thread pools and queues; added timeouts, backoff, circuit breakers, and load shedding.
- [ ] Ensured Redis outages do not trigger unbounded full-traffic bypass to the source.
- [ ] Evaluated TTL, eviction, and cache key versions alongside capacity planning.
- [ ] Defined stale fallback whitelists, expiration limits, and stop criteria.
- [ ] Added revision/generation guards to prevent old loaders from resetting TTLs on stale values.
- [ ] Tested real coordination across L1 Caffeine, Redis L2, and Spring Cache.
- [ ] Instrumented metrics for miss bursts, DB QPS, load concurrency, errors, latency, and stale age.
- [ ] Tested cold starts, bulk expirations, invalidations, Redis outages, and version rollouts.
- [ ] Prepared runbooks, thresholds to pause warm-up/invalidation, and throttled recovery procedures.

## Conclusion

**A cache avalanche is an event where many cache keys lose validity within a short period, flooding the backing source with read/computation load.** It differs from a single hot-key stampede: reducing duplicate loads per key is necessary, yet insufficient when thousands of independent keys miss simultaneously.

A resilient architecture combines **TTL jitter, throttled refresh/warm-up, per-key single-flight, global load budgets, backpressure, semantically valid fallbacks, and short-window observability**. Furthermore, TTL/eviction and resilience only matter when cache keys are accurate, invalidation/revisions protect data from going stale past limits, and the system never substitutes cached values for the authoritative source in critical decisions.

When applying Caffeine, Redis, and Spring Cache, verify under realistic multi-key load and fault injection: reduce peak DB QPS, stabilize p95/p99, stay within memory/queue budgets, and never trade correctness or freshness for a higher hit rate.
