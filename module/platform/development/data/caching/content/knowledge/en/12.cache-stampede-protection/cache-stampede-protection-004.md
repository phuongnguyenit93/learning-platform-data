# Access Hotspots on a Single Key (Hot Key)

Imagine an ongoing promotion: tens of thousands of users simultaneously open the page for **a single product**. Even though the application already has Redis, most requests hit **the exact same cache key**. While the key is valid, Redis or the network path to one node can become overloaded. When the key's TTL expires, many requests see a cache miss simultaneously, flooding the database with queries and causing latency to spike. This is the **single-key access hotspot** problem, commonly called a **hot key**.

This lesson belongs to the **Stampede Protection** chapter of the **DATA_CACHING** module. You will learn how to detect and quantify hot keys, distinguish a hot key from a cache stampede and a hot shard, choose among **local Caffeine cache, Redis, Spring Cache, single-flight, refresh, concurrency limits, and load distribution**, and control TTL, eviction, invalidation, consistency, and capacity. The overarching goal is to **reduce latency and data source load** while preserving **correctness, freshness, and operability**.

## 1. What Is a Hot Key?

A **hot key** is a cache key that receives unusually heavy traffic compared to other keys, or exceeds the safe processing capacity of the component serving it. "Hotness" has no fixed threshold: 2,000 requests/second may be effortless for a small value in Caffeine, yet a bottleneck for a large payload, a slow Redis connection, or a backend whose data is very expensive to rebuild.

Example:

```text
GET catalog:product:v3:t:shop-A:id:p-42   -> 12,000 times/second
GET catalog:product:v3:t:shop-A:id:p-43   ->     30 times/second
GET catalog:product:v3:t:shop-A:id:p-44   ->     18 times/second
...
```

Thus, total key count and overall cache QPS might not look excessive, yet **one specific key** accounts for most of the load. Common causes include:

- A trending product, flash sale, article, or configuration shared across all requests.
- A "global" key holding a shared list, exchange rate, or application state.
- Bots or buggy clients repeatedly requesting the same ID at high frequency.
- Code designing keys too coarsely, lumping many pieces of data into **one shared key**.
- Many requests retrying together on errors, self-amplifying traffic.
- A key frequently being **invalidated or expired**, causing the exact same data to be reloaded repeatedly.

### Distinguishing Three Related Concepts

| Phenomenon | Primary Symptom | Why Are They Different? |
| --- | --- | --- |
| **Hot key** | One key is accessed very frequently | Can occur even at **100% cache hit** |
| **Hot shard / hot node** | One partition or node receives disproportionate load | Can be caused by one hot key **or many keys** hashing onto the same shard |
| **Cache stampede / thundering herd** | Many requests simultaneously try to reload data on a cache miss | Can happen when a hot key expires, or when **many keys** expire simultaneously |

**Conclusion:** a stampede is a burst of load on a miss; a hot key is a property of the **access distribution**. Fixing a stampede with single-flight does not automatically fix an overloaded Redis node when the cache is hitting continuously.

## 2. Two States of a Hot Key: Valid and Expired

### 2.1. Valid: Most Requests Are Cache Hits

```mermaid
flowchart LR
    C1[Client 1] --> API[API instances]
    C2[Client 2] --> API
    C3[Client N] --> API
    API --> R[(Redis shard S holding hot key)]
    R --> API
```

In this state, the database sees little load, yet Redis still has to handle `GET` operations, transmit payloads over the network, copy data, and let clients deserialize it. If 30 instances receive requests and all read Redis for a single key, Redis remains a **point of concentration**.

Therefore, when the hit rate is very high yet Redis p99 rises, examine **QPS/key, bytes/key, Redis node CPU, network bandwidth, connection saturation, and client latency** before blaming the database.

### 2.2. Expired: Many Requests Miss Concurrently

```mermaid
sequenceDiagram
    participant A as API instance A
    participant B as API instance B
    participant C as Redis
    participant DB as Database
    A->>C: GET hot-key -> miss
    B->>C: GET hot-key -> miss
    A->>DB: SELECT product-42
    B->>DB: SELECT product-42
    DB-->>A: value
    DB-->>B: value
    A->>C: SET value EX 30
    B->>C: SET value EX 30
    Note over DB: Other requests may query concurrently
```

If one source load takes 200 ms and the hot key receives 5,000 requests/second, **roughly 1,000 requests** can arrive within that 200 ms window. Not all of them will necessarily query the database: network scheduling, queues, and early-finishing responses can change the outcome. Still, the example shows that **hundreds to thousands of concurrent loads for the same key** is a real risk without coordination.

### 2.3. Invalidation Can Also Trigger a Stampede

Even with a long TTL, a `ProductChanged` operation can `DEL` a hot key being read by thousands of clients. The entire cluster simultaneously hits a miss after invalidation. Therefore, reload protection must cover **expiration, invalidation, eviction, and cache node failure**, not just when TTL reaches 0.

## 3. Quantifying Load via QPS, Size, and Load Duration

Start from three quantities:

- \(\lambda_k\): read traffic to key \(k\), in requests/second.
- \(S_k\): average payload size per hit, in bytes.
- \(L_{\text{load}}\): time to read and rebuild the value from the source, in seconds.

### Bandwidth for One Hot Key

If every request queries Redis and returns a payload of size \(S_k\), the bandwidth for the **returned values alone** is approximately:

\[
B_k \approx \lambda_k \times S_k
\]

Assuming \(\lambda_k = 8{,}000\) req/s and \(S_k = 4\) KiB:

\[
B_k = 8{,}000 \times 4\ \text{KiB/s}
= 31.25\ \text{MiB/s}
\]

This covers **response payload data only**; it excludes request framing, protocol overhead, TLS, replication, memory copies, and outbound API bandwidth to users. If the value grows to 128 KiB, the same QPS produces around **1,000 MiB/s** of nominal payload, easily exceeding network and CPU budgets.

**Lesson:** hot-key impact depends on both **access heat** and **payload size**. A small popular key can cache well; a large popular key may require changing the schema/projection or delivery path.

### Concurrent Load on a Miss

By Little's Law approximation in steady state:

\[
N_{\text{in-flight}} \approx \lambda_{\text{miss}} \times L_{\text{load}}
\]

If 5,000 misses/s actually trigger loads and each load takes 0.2 s:

\[
N_{\text{in-flight}} \approx 5{,}000 \times 0.2 = 1{,}000
\]

This number is only an **estimate when the rate is sustained under assumed conditions**, not a guarantee of exactly 1,000 simultaneous queries. When the DB saturates, `L_load` increases, pushing in-flight and queued work even higher — forming an **overload spiral**.

### Estimating the Benefit of a Local Cache

Suppose there are **20 API instances**, each receiving ~400 req/s for the same hot key:

```text
Without L1:
  Redis receives ~8,000 GET/s

With Caffeine L1, real L1 hit ratio 99%:
  Redis receives ~8,000 × (1 - 0.99) = ~80 GET/s
```

This is an idealized calculation of **requests reaching Redis through L1**, excluding background refreshes, invalidations, or other miss causes. It shows why local caching is powerful for ultra-hot keys. However, if L1 keeps old data too long, a high hit rate turns into a **freshness** risk.

## 4. Detecting Hot Keys from Operational Data

You cannot look solely at a `cache_hit_rate=99%` chart and conclude the cache is healthy. A cache can hit nearly 100% while one Redis node is choking on a single key.

### Common Warning Signs

- One or a few Redis shards exhibit much higher CPU, network, or latency than other shards.
- Overall cluster QPS and memory look moderate, yet GET p99 spikes sharply when a product trends.
- DB traffic surges precisely when a key expires or is invalidated.
- **Per-key** cache miss rates spike briefly even though overall hit rate remains high.
- Thread pools or client connections on several API instances block waiting to load the same value.
- Requests for the same ID produce heavy retries, timeouts, or wait concurrently on a distributed lock.

### Measuring Heat Over Time Windows

At minimum, compare:

- **Top keys by GET count over 1-second / 10-second / 1-minute windows**, with bounding and sensitive-data redaction.
- **Top keys by bytes returned**, not just request count.
- **Top keys by source load count** and total load duration.
- **Hot-key share of each shard's total load**.
- **p95/p99 latency on hit and on miss**, by cache region.
- **Traffic growth rate** compared to baseline, rather than absolute thresholds alone.

Redis offers observability options such as application-side stats, node metrics, sampling/tracing, and key-analysis tools depending on version/infrastructure support. Avoid leaving **MONITOR** enabled long-term on high-load production Redis because it incurs high observability overhead and risks exposing sensitive command data. `INFO commandstats` or `INFO stats` provide aggregate command statistics and **do not identify specific hot keys on their own**.

**Design metrics carefully:** never attach every raw `productId`, `tenantId`, token, or key name as a permanent metric label, as cardinality can explode uncontrollably. Use bounded top-K sampling, cache region/shard labels, and access-controlled diagnostic logs.

## 5. Find the Root Cause Before Choosing a Fix

| Symptom | Possible Cause | Check First |
| --- | --- | --- |
| High Redis p99 despite near-100% hit rate | Single key with heavy GETs; large value; network/CPU limits | QPS/key, bytes/key, node/slot load |
| DB QPS spikes when TTL expires | Many callers load the same key concurrently | Loads/key, in-flight count, single-flight |
| Redis/DB bottlenecks after `DEL` | Invalidation makes a hot key cold | Re-warming path and load limits |
| High L1 hit rate yet users see stale values | L1 TTL, failed fan-out invalidation, stale replica source | Event-to-visible lag, revisions, L1/L2 age |
| One tenant impacts other tenants | Noisy neighbor, wrong key scope, or missing quotas | Load breakdown by tenant, authorization |
| Adding Redis shards still leaves one shard overloaded | One hot key still lives on a single hash slot | Redis Cluster slot mapping and key placement |
| Clients retry in bursts after timeouts | Retry storm, missing backoff and circuit breakers | Retry rate, timeouts, queue depth |
| API p99 rises even though Redis is fast | Deserialization, oversized payload, app locks/GC | CPU, GC, serialization timing |

**Do not add a distributed lock if the real issue is Redis enduring too many cache hits.** Locks only coordinate loading; they do not reduce GET hits on a key already in Redis. Conversely, adding a local cache reduces Redis GETs but does not necessarily solve **thousands of concurrent database loads when both L1 and L2 miss**.

## 6. Option 1: Per-Key Single-Flight Within One Process

**Single-flight** means that at any given moment, multiple requests needing to load the same key **share a single load task** instead of each request querying the source. One request acts as the **leader** executing the load; the remaining requests are **followers** waiting on the same result.

```text
T=0ms: Request A misses -> leader, starts SELECT
T=4ms: Request B misses -> joins A
T=9ms: Request C misses -> joins A
T=120ms: SELECT finishes -> A, B, C receive the same result
```

Advantages:

- Reduces DB load counts for one key during a miss.
- Reduces connection pool pressure and serialization cost.
- Requires no distributed lock if the application runs a single instance.

Disadvantages:

- A slow leader delays all attached followers.
- Followers require explicit **timeouts, waiter limits, and wait cancellation**.
- Unauthorized data must never be shared across actors/tenants.
- Other instances **do not automatically share** this instance's loading work.

### Example with Caffeine

Caffeine provides atomic per-key loading APIs within the scope of one cache instance:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductView> cache = Caffeine.newBuilder()
    .maximumSize(100_000)
    .expireAfterWrite(Duration.ofSeconds(15))
    .recordStats()
    .build();

ProductView loadProduct(String key, UUID tenantId, UUID productId) {
    // All requests must pass authorization before reaching here.
    // Every dimension affecting output must be properly encoded in the key.
    return cache.get(key, ignored ->
        repository.findByTenantIdAndId(tenantId, productId)
            .map(ProductView::from)
            .orElseThrow(ProductNotFoundException::new));
}
```

Caffeine's `cache.get(key, mappingFunction)` coordinates value computation for the **same key within one instance**, preventing multiple concurrent mapping function calls. The value is cached if the loader succeeds per contract. If the loader throws an exception, Caffeine does not automatically store a fake `NOT_FOUND`; the application must decide negative caching and error handling explicitly.

**Technical notes:** this example focuses solely on concurrency; imports, constructors, and repository/DTO definitions are needed in real code. If data depends on permissions/actors, never accidentally use a shared key and serve personalized content to someone else. With `tenantId` and `productId` as inputs, the key must use a corresponding stable derivation. Perform permission checks **before** calling the cache because cache hits skip the loader body.

## 7. Spring Cache: How Far Does `@Cacheable(sync = true)` Go?

With a per-key loading method:

```java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    @Cacheable(
        cacheNames = "productCardV3",
        key = "T(com.example.cache.Keys).product(#p0, #p1)",
        sync = true
    )
    public ProductCard read(UUID tenantId, UUID productId) {
        return repository.findByTenantIdAndId(tenantId, productId)
            .map(ProductCard::from)
            .orElseThrow(ProductNotFoundException::new);
    }
}
```

`sync = true` asks Spring to coordinate computation for the same key via **the cache provider's supported mechanism**. It can reduce duplicate loading in some implementations; however, **do not assume** it creates a distributed lock across multiple API instances. Actual behavior depends on the `CacheManager`/provider and how Spring invokes the method.

Check these points before relying on it:

- Every request must pass through the **Spring cache proxy**. Self-invocation within the same bean can bypass the interceptor.
- Verify the synchronization scope: one JVM, one cache instance, or truly distributed?
- `sync=true` has Spring restrictions on operation/cache combinations; do not assume options like `unless` or multiple cache names can be combined freely.
- TTL and eviction are managed by the provider, not by the `sync` attribute.
- Actor authorization must run in a layer invoked on both cache hits and misses.
- When the loader fails, verify what error followers receive and whether a retry storm follows.

**Test with multiple real instances:** if 20 requests on one JVM produce only one database query while 20 JVMs still produce 20 queries for the same key, decide whether that is acceptable or requires another coordination layer based on source capacity.

## 8. Option 2: Distributed Single-Flight Across Multiple Instances

When all API instances miss in Redis together, local single-flight can cut 1,000 requests down to 20 loads (with 20 instances), yet the source still receives multiple queries for the **same key**. If the value is very expensive to rebuild, consider a **per-key distributed lock or leader coordination**.

Desired flow:

```mermaid
flowchart TD
    A[Redis GET hot key] --> B{Cache hit?}
    B -->|Yes| H[Return valid value]
    B -->|No| C{Acquire per-key load right}
    C -->|Leader| D[Read source with timeout]
    D --> E[Check version/freshness]
    E --> F[Conditional cache put]
    F --> G[Release right safely]
    G --> H
    C -->|Follower| I[Bounded wait and re-read cache]
    I --> J{Value ready?}
    J -->|Yes| H
    J -->|No| K[Fallback, jittered backoff retry, or return error]
```

### A Time-Bounded Lock in Redis

Redis pseudocode example:

```redis
SET loadlock:{t-A:p-42} "unique-random-owner-token" NX PX 3000
```

`NX` acquires the lock only if the key does not exist, while `PX 3000` sets a 3-second lease. Each holder needs an unpredictable unique token to avoid accidentally deleting someone else's lock. On completion, **never** run an unconditional `DEL lockKey`; use atomic token verification and deletion:

```lua
-- release_lock_if_owner.lua
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
```

This prevents request A from deleting a lock acquired by B after A's lock expires. However, it **does not stop A from writing an old value after the lock has expired**.

### Why Can a Lock Alone Still Be Wrong?

```text
T0  A acquires lock, reads DB rev 10; pauses for 4 seconds
T1  A's lock expires at second 3
T2  B acquires lock, reads DB rev 11; writes cache rev 11
T3  A wakes up, writes cache rev 10
=> Stale overwrite without a version guard
```

Therefore, when regression writes must be prevented, use **source revision + atomic put-if-newer/CAS** or a **fencing token checked downstream**. A lock owner token **does not automatically equal** a business revision. Additionally:

- Lock TTLs need a time budget, yet timeouts do not guarantee the old worker stopped.
- When a leader crashes, followers need timeouts and recovery paths.
- Followers must not busy-loop `GET` on Redis; use backoff/jitter and wait bounds.
- Redis failures can send many requests to fallback concurrently; enforce **source load limits**.
- Distributed locks add complexity and overhead; use them only when measured benefits outweigh risks.

**Redis Cluster:** if a script/transaction touches both the lock key and the value key, both keys must map to the same hash slot for atomic multi-key operations. Use a hash tag containing the normalized tenant + product ID. Never use one shared hash tag for an entire tenant, as that creates a hot slot.

## 9. Option 3: Keep a Hot Copy in Caffeine L1

When a hot key is **hitting continuously** in Redis, the effective fix is often reducing Redis GETs via a **local cache**:

```text
Request -> Caffeine L1 -> Redis L2 -> DB
               ^ hits here, no Redis network hop
```

L1 improves latency and distributes QPS across JVMs. For example, with 20 instances each caching a 4 KiB entry, total payload memory is only ~80 KiB excluding overhead, while drastically cutting L2 GET traffic when hit rates are high.

The trade-offs are **freshness and capacity**:

- Each instance keeps its own copy with its own TTL.
- A `DEL` command on Redis **does not remove** stale values from Caffeine L1.
- An offline node can miss invalidation events.
- An L1 miss can load an old copy from Redis L2 if L2 was not cleared.
- If data is personalized, L1 keys must be scoped accordingly rather than sharing one value across all actors.
- Large payloads multiply by instance count, increasing heap pressure and GC.

### When Should L1 Have a Shorter TTL Than L2?

A shorter L1 TTL and longer L2 TTL are often used to limit how long nodes keep local copies. However, **L1 can reload an old copy from L2 and start a fresh TTL**, so do not treat `min(TTL_L1, TTL_L2)` as the system-wide staleness bound.

When the business requires a hard freshness deadline, carry metadata like `validatedAt`/`hardExpiresAt` from the source verification rather than extending it when copying from L2. For critical updates, add **broadcast invalidation or generation/revision checks** beyond TTLs.

## 10. Invalidation for Hot Keys: Delete Accurately Without Creating a New Stampede

When a product updates, invalidation is necessary to stop serving stale content. Yet for a hot key receiving 10,000 GET/s, **deleting the key immediately during peak hours** can trigger a massive miss wave.

Do not **skip invalidation** out of fear of stampedes on freshness-sensitive data. Instead, design a controlled transition path:

1. Writer commits the change at the source and increments the revision.
2. Post-commit event announces the object changed.
3. Invalidate or switch **generation/versioned keys** per policy.
4. Use single-flight or controlled prewarming so only limited loaders build the new version.
5. Let subsequent requests fetch a version meeting the minimum revision, or respond within allowed freshness limits.
6. Prevent old requests from overwriting with a lower revision after invalidation.

### Versioned Keys and Pointers

```text
catalog:product:{t-A:p-42}:rev:17
catalog:product:{t-A:p-42}:rev:18
catalog:product:{t-A:p-42}:currentRevision -> 18
```

Values keyed by revision can be immutable, preventing readers from overwriting a newer rev with an older rev on the same key. However, the **`currentRevision` pointer must update monotonically without regressing**, readers must learn the current revision within required freshness, and old keys need TTLs/cleanup so memory does not grow unboundedly.

Versioned keys can enable **prewarming rev 18 before switching the pointer** once the source has committed and the contract allows it; still, do not assume this is atomic across the database, Redis, and Caffeine. Where strong consistency is mandatory, enforce real version conditions and check boundaries.

### Conditional Overwrites Instead of "Last SET Wins"

A request loading rev 17 may finish after an update to rev 18. Redis/Caffeine do not automatically compare `sourceRevision` order on `put`. Use appropriate CAS/fencing or a version floor to block stale fills. In particular, comparing only against the currently stored value **is insufficient** if the key was just deleted (`DEL`) and no minimum-version floor remains.

## 11. Soft TTL and Early Refresh for Ultra-Hot Keys

One way to reduce stampedes is reloading **before the key expires completely**, commonly called *refresh-ahead* or *stale-while-revalidate* depending on the exact design.

Suppose:

```text
validatedAt = 10:00:00
softTTL     = 20 seconds
hardTTL     = 30 seconds

10:00:00–10:00:20 -> serve existing copy
10:00:20–10:00:30 -> at most one leader may refresh; stale may be served
                      if business policy permits
after 10:00:30    -> old copy must no longer be served
                      if hard deadline is strictly enforced
```

```mermaid
flowchart TD
    A[GET hot key] --> B{Past hard deadline?}
    B -->|Yes| C[Do not use old copy; wait for fresh source or return error]
    B -->|No| D{Past soft TTL?}
    D -->|No| E[Return cache hit]
    D -->|Yes| F[Attempt reload, at most one leader]
    F --> G[Return old copy if permitted while refreshing]
```

This keeps thousands of readers from blocking on one refresh, with limitations:

- **Soft TTL** is only when *refresh attempts become eligible*, not a guarantee the source was read at that exact instant.
- If refresh fails, **never extend the hard deadline** merely because traffic is arriving.
- When the source changes early, invalidation is still needed if TTL cannot meet the freshness SLO.
- A refresh reading from a lagging replica can recreate an old copy; require source revision/generation checks where needed.
- Refreshing too frequently across many keys can cause heavy **background load** despite a nice hit rate.

### Caffeine `refreshAfterWrite` Differs from Expire

Caffeine supports `refreshAfterWrite` for a `LoadingCache` with an appropriate loader; refreshes are typically triggered on access past the threshold and can serve the existing value during reload. `expireAfterWrite` defines when an entry is no longer valid as a hit.

```java
LoadingCache<String, ProductView> cache = Caffeine.newBuilder()
    .maximumSize(50_000)
    .refreshAfterWrite(Duration.ofSeconds(20))
    .expireAfterWrite(Duration.ofSeconds(30))
    .build(key -> authoritativeProductReader.load(key));
```

This illustrative snippet requires imports and a loader definition. `refreshAfterWrite(20s)` does **not** guarantee fresh data is loaded at exact second 20; verify latency/timeouts and whether the read source is fresh enough. If a hard deadline from source verification is required, `expireAfterWrite` alone may be insufficient when refreshing from stale sources or across tiers.

## 12. TTL Jitter: Prevents Simultaneous Expiration, Does Not Fix Hot-Key Hits

**TTL jitter** spreads expiration timestamps across many keys created together:

```text
Instead of every key having TTL=60s:
  key-1: 51s
  key-2: 56s
  key-3: 59s
  ...
```

If the freshness budget allows at most a 60-second TTL, choose jitter **never exceeding 60 seconds**. Avoid adding a random 0–15 seconds on top of a hard limit when maximum age is contracted.

Jitter helps with **many keys** prewarmed or invalidated in batches. But if **only one hot key** gets 10,000 GET/s, changing its TTL from 60 to 54 seconds neither reduces GETs during hits nor coalesces misses on that key. Combine local caching/single-flight/refresh based on the actual root cause.

### Jitter and Real-World Impact

If shorter TTLs lower the hit rate, jitter can produce **more misses** than a longer fixed TTL; measure source load during peak hours and p95/p99 rather than merely looking at a "more spread out" expiration chart.

## 13. Hot Keys in Redis Cluster: Adding Shards Does Not Split a Key

Redis Cluster maps each key to a **hash slot**, and maps slots to nodes/shards. For a single key, **one ordinary key record lives on a single slot**. Adding nodes distributes **multiple keys**, but **does not automatically split one key** into independent read replicas across nodes.

```text
                   Redis Cluster
hot-key --slot S--> Node A (12,000 GET/s)
other keys --------> Node B (1,000 GET/s)
other keys --------> Node C (900 GET/s)
```

If Node A is overloaded by a hot key, adding Node D and resharding other slots does not inherently split the hot key's 12,000 GET/s evenly.

### Approaches to Consider

**1. Local cache in front of Redis:** usually the simplest option for small hot keys with high hit rates and identical content across requests.

**2. Offload reads to permitted replicas:** depending on the Redis topology, some reads can be routed to replicas when replication lag is acceptable and consistency controls exist. Replicas are unsuitable when reads must immediately reflect new writes.

**3. Deliberately replicate the value across multiple physical keys:** for example:

```text
popular:v4:product:p-42:copy:0
popular:v4:product:p-42:copy:1
popular:v4:product:p-42:copy:2
popular:v4:product:p-42:copy:3
```

Clients pick a copy via a consistent hash or load-distribution scheme. Keys must not share the same hash tag if you want them spread across slots; verify actual slot placement. This approach **increases memory and write/invalidation cost**, and risks copies having different revisions/TTLs. Apply versioned payloads, synchronized invalidation/updates, and recovery mechanisms before using it.

**4. Change storage or delivery paths:** for public content or large blobs, CDN/edge caches, object storage, streaming, or published snapshots can fit far better than a Redis hot key.

Avoid using a **random key suffix** on every GET without copy management; clients could read a different stale version on each request, making observability and invalidation difficult.

## 14. Derived Data and Choosing the Right Hot-Key Scope

A hot key is sometimes a symptom of overly coarse key design:

```text
catalog:all-products         -> giant entire-catalog list
catalog:top-products         -> system-wide shared content
catalog:price:t:A:id:p-42    -> small price value
```

If one key holds an oversized payload, replicating the key merely **replicates the cost**. Instead:

- Split lists with **pagination/cursors** and cache only frequently read pages.
- Cache **projections** tailored to the endpoint rather than bundling every detail/review into a summary.
- Partition by tenant, locale, or data group when **outputs actually differ**.
- For popular aggregations, consider **materialized views** or precomputations with revisions/TTLs.
- Do not split keys along arbitrary dimensions that destroy sharing; partitioning must reflect semantics and access needs.

**Security caution:** if data varies by actor or permissions, sharing one global hot key can leak data. Authorization checks must run at a mandatory boundary for both cache hits and misses. Keys should include result-affecting dimensions like tenant and appropriate permission partitions, while keeping raw tokens or PII out of keys/logs.

## 15. Backpressure and Rate Limiting: Fallback Sources Are Not Infinite

Even with Redis and single-flight, **source capacity** remains finite. A hot key may be uncacheable (oversized payload), the cache may be failing, or loaders may keep timing out. Letting every request hit the DB can trigger a cascading service collapse.

Protective measures:

1. **Bounded concurrency:** cap active source loads service-wide and per key.
2. **Bounded waiter queues:** cap followers waiting on a leader; excess requests receive appropriate errors or business-approved degraded responses.
3. **Per-stage timeouts:** cache GET, lock acquisition, DB query, refresh, and response.
4. **Retries with exponential backoff + jitter:** avoid synchronized fixed-interval retries, and enforce a total retry budget.
5. **Rate limiting by actor/tenant/key:** prevent bots or buggy clients from monopolizing resources.
6. **Circuit breakers/bulkheads:** when the source fails or saturates, stop all requests from hammering it.
7. **Intentional degraded mode:** for reference data, serve stale within a hard deadline; for sensitive decisions, fail rather than using overly stale copies.

**Do not treat rate limiting as a substitute for caching.** It protects the source from overload but can reduce user availability. Set limits based on measured DB capacity, business priority, and p95/p99 latency targets.

### Avoiding Retry Storms

```text
1,000 concurrent misses
  -> 1,000 DB timeouts
  -> each request retries 3 times immediately
  -> total attempts can jump to 4,000
```

If HTTP gateways/clients also auto-retry, traffic can multiply many times over. Only **one or a few clearly designated layers should own retries**, with total timeouts, attempt caps, and backoff/jitter.

## 16. Negative Hot Keys: When Everyone Queries a Non-Existent ID

A key with no positive value can still become ultra-hot—for example, bots hammering a non-existent product code:

```text
GET product:t:A:id:bad-id -> 10,000 requests/s -> DB NOT_FOUND
```

Use **negative caching** for absence results **confirmed by the authoritative source**, with short TTLs and an explicit sentinel:

```json
{
  "kind": "NOT_FOUND",
  "schemaVersion": 1
}
```

Distinguish clearly:

- **NOT_FOUND:** authoritative source confirmed the resource does not exist in the query scope.
- **FORBIDDEN:** actor is not permitted to read; must never become a shared negative marker causing authorization bypass/errors.
- **TIMEOUT/ERROR:** no proof of absence.
- **CACHE_MISS:** cache has no valid entry yet; must check source.

Negative caches reduce source queries when the same invalid ID repeats, yet if data **is just created**, the negative marker must be invalidated or expire quickly. An older read can still populate a negative marker **after** a create event; enforce freshness bounds or appropriate revisions/generations.

If clients generate millions of random IDs, caching every negative result **bloats key counts**. Combine syntax checks, quotas, short TTLs, admission control, and rate limits; negative caches are not meant to “store every bad request.”

## 17. Fast Cache Hits with Stale Data: The Special Trade-Off of Hot Keys

For an ultra-hot key, **a small skew impacts a huge volume of requests**. If a product gets 20,000 GET/s and its price is stale for 5 seconds, traffic-wise up to 100,000 reads happen during that gap. Never ignore business consequences just for a good hit rate.

Choose serving policies by data type:

| Value Type | Can Serve Stale? | Typical Design Considerations |
| --- | --- | --- |
| Public descriptions/articles | Yes, within published bounds | L1 + L2, early refresh, invalidation, and hard deadline |
| Reference display prices | Yes, briefly | Event invalidation, revisions, note final price verified at checkout |
| Final checkout prices | Do not rely solely on stale cache | Verify at authoritative source/quote service |
| Displayed stock counts | Possibly per defined SLO | Cache for browsing; reserve inventory atomically in DB |
| Immediately revocable permissions | Do not treat cache as sole guarantee | Authoritative permission-check path |
| Emergency feature-kill config | Depends on safety requirements | Versions/generations or sufficiently fresh check; avoid default long TTLs |

**Hot-key protection must go hand in hand with consistency.** A system can prevent stampedes yet still serve the whole cluster stale data after a new version commits.

## 18. Measuring Effectiveness and Operating Hot Keys

Once in production, measure **load-shedding impact** and **correctness**, not just hit rate:

| Metric | Purpose |
| --- | --- |
| `hot_key_topk_requests` via sampling/aggregation | Which keys receive the most GETs in a measurement window? |
| `hot_key_topk_bytes` | Which keys consume the most bandwidth or serialization? |
| `l1_hit_rate`, `l2_hit_rate` | Is the local cache reducing Redis GETs? |
| `source_loads_per_key` via bounded top-K | Does one expiration trigger multiple duplicate-key DB queries? |
| `singleflight_leader_count` / `joined_waiters` | How many requests are coalesced into one load? |
| `inflight_loads`, `waiter_queue_length` | Are queues growing too large? |
| `redis_node_cpu/network/latency` | Is one shard bottlenecked despite high hit rate? |
| `redis_evicted_keys`, `expired_keys` | Are misses caused by capacity or TTL? |
| `cache_refresh_failures` / refresh duration | Are refreshes keeping up with traffic/source? |
| `commit_to_visible_lag` and stale-read sampling | Are L1/L2 holding stale values past SLA? |
| `source_qps` and p95/p99 latency | Are protections actually reducing backend load? |
| Retries, timeouts, rate-limit rejections | Are there signs of retry storms or abusive clients? |

**Do not attach raw keys as unbounded labels.** Use short-window top-K, controlled hashing, and grouping by cache region or shard/tenant tier; store detailed investigative traces where access control and retention apply.

### Runbook When a Hot Key Causes an Incident

1. **Confirm where the bottleneck is:** Redis GET hits, DB loads on misses, API serialization, or client retries?
2. **Check the exact key and safety level:** is it public data, tenant data, or personalized output?
3. **Protect the source immediately:** cap concurrent loads, coalesce, enforce timeouts/backoff, and rate limit per policy.
4. **If Redis is bottlenecked on hits:** enable/tune local caching with appropriate TTL/freshness, shrink payloads, or use a dedicated distribution path.
5. **If the DB is bottlenecked on misses:** apply single-flight, controlled early refresh, selective prewarming, and invalidation handling.
6. **Verify freshness:** current revision, invalidation events, replica lag, L1/L2, stale fills; never trade correctness for unbounded stale serving.
7. **Canary and re-measure:** Redis QPS, DB QPS, p95/p99 latency, memory, and commit-to-visible lag; roll back if constraints are violated.

Do not change TTLs en masse or run `FLUSHALL` on Redis without assessing impact; wiping the entire cache can create a **larger miss storm** than the original incident.

## 19. Hot-Key Testing Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Single key receiving 10,000 GET/s while valid | Redis/API stay within SLO; measure bytes and p99 |
| Key expires while 1,000 requests arrive together | DB loads coalesced/bounded, not 1,000 queries |
| 20 API instances miss simultaneously | Do not mistake local single-flight for global; measure total source loads |
| Leader loader times out | Waiters get bounded timeout/fallback; no infinite hang |
| Redis lock expires before loader finishes | Old worker does not overwrite newer copy; unlock checks owner token |
| Redis Cluster hot shard | Adding shards does not split one key by default; verify slot/node metrics |
| Redis GET hit with 128 KiB value | Monitor network, CPU, GC; do not assume cache hits are free |
| Hot key invalidated after UPDATE | New data appears within SLO, DB suffers no stampede |
| Caffeine instance missed invalidation | TTL/hard deadline or revision protects freshness |
| Refresh from lagging replica | Never reset hard deadline using an old copy |
| TTL jitter across many keys | Cuts miss peaks without exceeding freshness limits |
| Stale-while-revalidate during source error | Never serves entries past hard deadline |
| Negative hot key just CREATED | `NOT_FOUND` marker cleared/expired properly; does not hide new record |
| Bot sending millions of distinct IDs | Cardinality, rate, and cache capacity bounded |
| Tenant B actor querying tenant A's key | No shared payload or authorization bypass |
| Redis goes down and all requests fall back | DB protected by bulkheads/rate limits/degrade policy |
| Canary enables 4 copies of a hot key | Invalidation/TTL/revisions stay consistent across copies |
| Spring `@Cacheable(sync=true)` across multiple nodes | Measure real sync scope; do not assume a single cluster-wide DB load |

A useful test is **deliberately slowing the loader to 500 ms**, hitting a newly expired hot key with concurrent requests, and counting repository invocations. Then repeat with **multiple instances**, Redis timeouts, invalidation events, and leader crashes. Load counts depend not only on QPS, but also processing duration, waiter limits, and coordination mechanisms.

## 20. Design Exercise: Flash Sale with a Hot Key

A system has:

```text
20 API instances
GET /products/p-42: 12,000 requests/second
Redis Cluster: 3 primaries, hot key p-42 on shard A
Product summary: 6 KiB
Caffeine L1 currently: none
Redis L2 TTL: 30 seconds
DB product summary load: 180 ms per call
After price update: reference price must appear in <= 5 seconds
Checkout: must verify final price at authoritative source
```

A `ProductChanged` event deletes the hot key at T0. Many APIs receive requests and query the DB simultaneously. Meanwhile, an administrator starts a promotion causing frequent price changes.

**Questions:**

1. Calculate nominal Redis payload bandwidth for 12,000 GET/s if all hit and each value is 6 KiB.
2. During a 180 ms source load, roughly how many requests can arrive at a steady 12,000 req/s?
3. If Caffeine L1 is enabled with a 99% hit rate per instance, roughly how many GET/s reach Redis?
4. Why does `@Cacheable(sync=true)` on each instance not necessarily limit the cluster to one DB load?
5. Should you use a distributed lock or local cache to solve **(a) Redis bottlenecked on hits** and **(b) DB bottlenecked on misses**? What combination may be needed?
6. If the lock TTL is 300 ms while a loader stalls for 700 ms, how can a stale overwrite happen?
7. Design TTL/soft refresh/hard deadline parameters to meet “new reference price within 5 seconds” despite replication lag.
8. If Redis Cluster adds 2 more nodes, why can a hot shard still exist?
9. Which metrics prove the solution is effective while meeting freshness?
10. Why must **final price confirmation** never rely on Redis/Caffeine even at a 99.99% hit rate?

### Calculation Hints

- Payload bandwidth: \(12{,}000 \times 6\ \text{KiB/s} = 72{,}000\ \text{KiB/s} \approx 70.3\ \text{MiB/s}\), excluding network overhead.
- Over 180 ms, roughly \(12{,}000 \times 0.18 = 2{,}160\) requests arrive assuming uniform traffic; **do not assume all hit the DB** if coalescing is present.
- If Caffeine L1 achieves a true 99% hit rate across these requests, Redis receives around \(12{,}000 \times 0.01 = 120\) GET/s via L1, excluding refreshes/invalidations.
- Local caches reduce **Redis GET hits**; single-flight/coordination reduces **source loads on misses**. Choose based on real metrics.
- Five-second freshness requires budgeting event, L1, L2, replica, and refresh delays; if the source cannot be verified in time, **do not keep serving an old price as guaranteed**.

### Pre-Production Checklist

- [ ] Distinguished hot key, hot shard, and cache stampede.
- [ ] Collected short-window top-K requests/bytes/loads by key and Redis shard.
- [ ] Measured L1 and L2 hit/miss rates separately, not just total hit rate.
- [ ] Added single-flight/source limits on hot-key misses, with timeouts and waiter budgets.
- [ ] If using distributed locks, ensured owner tokens, TTLs, leader crash handling, and version guards.
- [ ] Ensured L1 reduces Redis GETs while maintaining proper TTL/invalidation/consistency.
- [ ] Avoided assuming adding Redis shards automatically splits a single hot key.
- [ ] Verified refresh/jitter does not breach hard freshness deadlines or overload the background.
- [ ] Controlled payload size, tenant scope, authorization, negative caching, and key cardinality.
- [ ] Benchmarked/canaried hit storms, miss storms, cache failures, invalidation, and replay.
- [ ] Prepared load-shedding and rollback runbooks based on Redis QPS, DB QPS, p99, and stale-read SLOs.

## Conclusion

**A hot key is a concentration of access on a single key, not merely a cache miss problem.** While the key is hitting, Redis nodes, networks, and client CPUs can still saturate; when the key expires or is invalidated, thousands of requests can hit the source together and cause a cache stampede. Pick solutions matching the real bottleneck: **Caffeine L1 to cut Redis GETs**, **single-flight/distributed coordination to cut duplicate loads**, **refresh, jitter, and backpressure to control bursts**, or alternative delivery/representations for oversized keys. At the same time, enforce **TTLs, invalidation, version guards, tenant isolation, and hard freshness deadlines** aligned with business rules. Evaluate using **QPS/key, bytes/key, per-shard load, source load counts, p95/p99 latency, and change-to-visible lag**, rather than cache hit rate alone.
