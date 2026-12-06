# Designing an Application-Near Cache Layer (Near Cache)

## Learning Objectives

After this lesson, you will be able to:

- Explain what a **near cache** is and how it differs from shared Redis caches, CDNs, and request-scoped memoization.
- Design the **Caffeine L1 → Redis L2 → authoritative source** read path, specifying population, expiration, eviction, and copy invalidation.
- Calculate latency/Redis-traffic savings and memory costs when **each application instance retains its own local key set**.
- Select suitable data for a near cache; design keys with tenant, locale, permission, and output-affecting parameters.
- Analyze consistency bounds caused by **stale L1 entries**, **dropped invalidation events**, **read-fill races**, **replica lag**, and **improperly extended TTLs**.
- Apply Caffeine, Redis, and Spring Cache according to tier responsibilities; know when service orchestration or custom two-level caching is required.
- Build test cases, operational metrics, and rollout/rollback plans for near caches without causing cache stampedes.

## 1. What Is a Near Cache and Why Add One?

In the **DATA_CACHING** module, caching reduces latency and database load while controlling correctness, freshness, and capacity. A shared Redis cache already cuts database queries, yet API requests still pay network round trips to `GET` from Redis, decode payloads, and receive results.

A **near cache** is a replica tier placed **very close to where data is consumed**, typically inside the Java application process's own memory. In Spring applications, a common layout is:

```text
                        +----------------------------+
                        |      API instance A        |
Client A --->           |  Caffeine L1 (near cache)  |
                        +-------------+--------------+
                                      |
                                      | L1 miss
                                      v
                         +------------+-----------+
                         | Shared Redis L2        |
                         +------------+-----------+
                                      |
                                      | L2 miss
                                      v
                         +------------+-----------+
                         | DB / authoritative src |
                         +------------------------+

                        +----------------------------+
                        |      API instance B        |
Client B --->           |  B's separate Caffeine L1  |
                        +-------------+--------------+
                                      |
                                      +----> Shared Redis L2
```

The core benefit is simple: **an L1 hit skips the network call to Redis**. When requests on the same instance repeatedly read small keys, Redis traffic drops dramatically.

In exchange, each instance owns an isolated copy. Redis holding a newer version **does not mean every instance's Caffeine L1 is updated**. A near cache is therefore a trade-off among **latency, Redis load, RAM footprint, and consistency**—not a free optimization.

### Terms to Distinguish

| Component | Where It Lives | Role |
| --- | --- | --- |
| Near cache / L1 | Application RAM, next to request logic | Ultra-fast hits; usually process-local |
| Shared cache / L2 | Redis or shared cache cluster | Shares cached copies across instances |
| Source of truth | Authoritative database or owning service | Determines committed data, versions, and permissions |
| CDN / edge cache | Edge infrastructure near end users | Caches HTTP/static content; distinct policies from in-process near caches |
| Request-scoped memoization | Lives only for a single request/operation | Avoids redundant work mid-request; never shared across requests |

A near cache **does not strictly require Caffeine**, though Caffeine suits Java well thanks to size-bounded eviction, expiration, stats, and thread safety. Nor is Redis the only L2 option; what matters is understanding that **every tier has distinct copies, bounds, and failure modes**.

## 2. Three Read Paths That Must Be Explicit

Suppose an app reads product descriptions for `productId=42`:

```mermaid
flowchart TD
    R[API GET product 42] --> A[Check auth and build canonical cache key]
    A --> B{Valid entry in Caffeine L1?}
    B -->|Yes| X[Return immediately from app RAM]
    B -->|No| C{Valid entry in Redis L2?}
    C -->|Yes| D[Promote valid copy to L1 per policy]
    D --> Y[Return value]
    C -->|No| E[Read authoritative source with concurrency limit]
    E --> F{Value valid and cacheable?}
    F -->|Yes| G[Write Redis L2 and Caffeine L1 safely]
    F -->|No| H[Return per contract without poisoning cache]
    G --> Y
```

### Path 1: L1 Hit

1. Service authenticates/authorizes per policy.
2. Constructs the canonical key for the full data context.
3. Reads `Caffeine.getIfPresent` or `Cache.get`.
4. Validates expiration deadline and minimum revision if required by business rules.
5. Returns from memory, **skipping Redis and the database**.

This minimizes latency, yet is also where **stale values hide easiest**: if A holds v12 in RAM while Redis moved to v13, A keeps serving v12 until L1 invalidates, expires, or detects a version mismatch.

### Path 2: L1 Miss, L2 Hit

1. No valid entry found in L1.
2. Query Redis L2.
3. If L2 is valid, return it and usually **populate L1**.
4. Preserve the **origin's validity deadline**—never treat copying Redis → Caffeine as a fresh authoritative read.

This shields the database, yet pays Redis network RTT and serialization/deserialization costs.

### Path 3: L1 Miss, L2 Miss

1. Load from the authoritative DB/service per contract.
2. Verify cache eligibility, size limits, version, tenant, and hard deadline.
3. Write to L2/L1 per policy.
4. Return data to the caller even if **optional cache writes** fail, if the API contract allows.

This is the costliest path; concurrent misses must be protected by **single-flight, concurrency limits, and backpressure** so traffic does not flood the source.

## 3. Benefit: Cuts Redis QPS, Not Necessarily Database Misses

Suppose a system receives **20,000 read requests/second**. After deploying a near cache:

- **80%** of requests hit L1.
- Of the **20% L1 misses**, **90%** hit L2.
- The remaining **10% of L1 misses** reach the source.

Assuming one key per request:

\[
\begin{aligned}
\text{Redis QPS} &\approx 20\,000 \times (1-0.80)=4\,000\\
\text{Source QPS} &\approx 20\,000 \times (1-0.80)\times(1-0.90)=400
\end{aligned}
\]

Without a near cache, at comparable miss rates, Redis would absorb nearly **20,000 GET/s** instead of 4,000. Source query volume **does not automatically drop** if L2 already catches those items. The primary win of a near cache is **reducing Redis RTTs, Redis CPU/network, and hot-read latency**.

### Estimating Mean Latency—Do Not Confuse with p99

Suppose end-to-end latencies per path are:

| Path | Share of Total Requests | Illustrative Latency |
| --- | ---: | ---: |
| L1 hit | 80% | 0.2 ms |
| L1 miss → L2 hit | 18% | 2 ms |
| L1 + L2 miss → source | 2% | 45 ms |

\[
E[T] \approx 0.80\times0.2 + 0.18\times2 + 0.02\times45
= 1.42\ \text{ms}
\]

This is only an **illustrative weighted average**, not real telemetry or p99. p99 is governed by the 45 ms source path or worse, even when the average looks tiny. Measure **L1 hit latency, Redis RTT, source latency, end-to-end p95/p99**, and GC overhead separately before drawing conclusions.

## 4. Which Data Suits a Near Cache?

Near caches shine when **a single process repeatedly reads the same small keys**, RAM permits storage, and staleness is bounded.

| Data Class | Consider L1? | Conditions |
| --- | --- | --- |
| Popular product catalog or descriptions | Yes | Proper TTL, invalidation, tenant/locale |
| Infrequently changing configuration | Yes | Updates must propagate cleanly; avoid stale policy retention |
| Reference exchange rates / display prices | Conditionally | Bounded freshness; final transaction prices verified at source |
| Non-sensitive feature flags | Conditionally | Account for rollout/kill-switch propagation delay |
| Arbitrary multi-filter search results | Usually not all | High cardinality; enforce admission and strict size caps |
| Counters changing every millisecond | Poor fit | Multi-process L1 diverges rapidly; check freshness needs |
| Recently revoked permissions | Never trust stale L1 as proof | Verify at authoritative system per security contract |
| Balances / inventory holds at write time | Never decide from L1 | Use transactions / conditional updates at source |
| Secret or per-user data | Only if policy permits and strictly isolated | Never let shared keys leak across users/tenants |

Ask two questions first: **"Is this data safe to cache?"** and **"What happens if L1 lags behind L2?"** Without clear answers, do not add L1 simply because RAM beats Redis.

## 5. Design Cache Keys Before Optimizing Storage

Every L1/L2 key must include all variables that change the output. Example:

```text
productDetail:v3:t=tenant-9:locale=vi:currency=VND:id=42
```

Typical components:

- **Namespace and schema version**: `productDetail:v3` prevents misdecoding across format changes.
- **Tenant**: tenant A data must never serve tenant B.
- **Locale, currency, region, market**: whenever they alter content or pricing.
- **Role/permission scope**: when output depends on roles; better yet, avoid sharing user-specific data casually or isolate scope strictly.
- **ID and canonicalized query**: normalize filters/sorting/pagination when equivalent queries differ syntactically.
- **Generation**: when using namespace versioning to invalidate entire groups.

To limit data exposure, **never place raw access tokens, passwords, or unnecessary PII in keys**. Encode/escape keys unambiguously so fields containing `:` cannot collide. Use explicit delimiters/length prefixes or hashes of canonical inputs—remembering hashes still require including **all relevant dimensions** upfront.

### Must L1 and L2 Use Identical Key Strings?

No. L1 can use `record ProductKey(tenantId, id, locale)` while L2 uses a Redis string. What is mandatory is a **strict one-to-one mapping to the exact same business entity**, never dropping tenant/currency or diverging on schema rules. If L1 omits locale while L2 includes it, L1 serves the wrong language even when Redis is completely accurate.

## 6. L1 and L2 TTLs: Never Double Data Age

Baseline configuration example:

- Caffeine L1: expire-after-write **20 seconds**.
- Redis L2: physical TTL **120 seconds**.
- Authoritative source: Catalog database.

Looking only at 20s and 120s might suggest data can never be older than 120 seconds. Yet this timeline disproves it:

| Time | Event |
| --- | --- |
| 10:00:00 | Load source v7 into L2 with 120s TTL; populate L1 |
| 10:01:59 | L1 20s TTL expires; request reads v7 from Redis L2 |
| 10:01:59 | App puts v7 into L1 and **starts a fresh 20s L1 TTL** |
| 10:02:10 | Redis L2 expires, yet L1 can keep returning v7 |

If the contract states v7 **must not be served after 10:02:00**, independent two-tier TTLs fail. Reading from L2 is not reloading from the source of truth; never reset the copy's source age.

### Solution: Carry Source Deadlines with the Value

Store metadata across both tiers:

```text
CachedEnvelope<ProductView>:
    value
    sourceVersion
    sourceLoadedAt
    hardExpiresAt
    businessValidUntil (optional)
    generation (optional)
```

Before returning from any tier, verify:

```text
validAtRead = now < hardExpiresAt
           AND now < businessValidUntil (if set)
           AND notKnownInvalidated
           AND sourceVersion >= requiredVersion (if set)
```

Redis TTL can be capped at **time remaining until the hard deadline**, while L1 keeps its own expiry policy to limit RAM. When L1 loads from Redis at 10:01:59, reads at 10:02:10 **see `hardExpiresAt` = 10:02:00 and reject it**.

**Note:** `sourceLoadedAt` records only when the app **received the source snapshot**, not that the snapshot caught every commit. A slow replica load still yields an old version despite a brand-new `sourceLoadedAt`. Strict freshness needs `sourceVersion`, replica checkpoints, or authoritative reads.

### Soft TTLs and L1 Refresh

L1 can refresh early to hide misses, provided you clarify **where it refreshes from**:

- Refreshing L1 from Redis L2 reduces local misses, yet if Redis is stale it **does not catch up to the database**.
- Refreshing L2 from the database improves shared freshness, yet needs stampede and version controls.
- Refreshing L1 straight from the database multiplies source load across instances, potentially erasing L2's value.

Never lump all three under "refresh succeeded" without tracking **which tier was actually revalidated**.

## 7. Sizing Caffeine Capacity to Your Real Working Set

A near cache consumes **application RAM**, not Redis RAM. With 8 API instances each holding **40,000 entries** averaging 3 KiB (value + key + overhead estimate):

\[
\text{RAM per instance}
\approx 40\,000\times3\ \text{KiB}
=120\,000\ \text{KiB}
\approx117.2\ \text{MiB}
\]

Across 8 instances that totals nearly **938 MiB** under those assumptions alone—**before** other JVM heap usage, GC headroom, direct buffers, and realistic object overhead. Autoscaling to 20 instances multiplies local copies even though the unique business dataset stayed constant.

### Bounding Entry Count or Weight

```java
Cache<ProductKey, CachedProduct> near = Caffeine.newBuilder()
    .maximumSize(40_000)
    .expireAfterWrite(Duration.ofSeconds(20))
    .recordStats()
    .build();
```

`maximumSize` bounds **entry count**, not bytes. When payload sizes vary widely, use `maximumWeight` with a custom `weigher`:

```java
Cache<ProductKey, byte[]> nearSerialized = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((ProductKey key, byte[] value) ->
        Math.toIntExact(Math.min((long) Integer.MAX_VALUE,
                                 96L + value.length)))
    .expireAfterWrite(Duration.ofSeconds(20))
    .recordStats()
    .build();
```

**Caveats:** weights are estimates, not exact heap bytes; 96 bytes of overhead is an assumption to measure. Never mutate stored byte arrays in place, as weights are not recomputed on mutation. Never configure both `maximumSize` and `maximumWeight` on the same cache.

### Admission Prevents L1 Pollution

Near caches should favor **keys read repeatedly on the same instance**, not merely globally popular keys. Bypass or throttle:

- Batch/export jobs scanning hundreds of thousands of keys once.
- Ad-hoc queries with rare filter/page combinations.
- Oversized values consuming excessive heap relative to hit savings.
- Negative caches for random unbounded IDs.
- Noisy-neighbor tenants crowding out other tenants' L1 space.

Caffeine's frequency-aware admission/eviction helps capacity-bounded caches, yet **cannot tell an export request from interactive traffic or detect special security constraints**. Application code should explicitly skip L1 population even after reading from L2 when inappropriate.

## 8. Invalidation: Source Mutations Do Not Clear Every Near Cache

Suppose Product API instances A, B, and C share Redis:

```text
Before update:
  Database v7
  Redis L2 v7
  Caffeine A v7 | Caffeine B v7 | Caffeine C v7

Writer on A: DB COMMIT v8
  -> deletes Redis L2
  -> deletes Caffeine A

After update without fan-out:
  Database v8
  Redis L2 = MISS
  Caffeine A = MISS
  Caffeine B = v7  <-- can still return stale value
  Caffeine C = v7  <-- can still return stale value
```

**Deleting Redis L2 does not touch copies sitting in B's and C's RAM.** Because reads check L1 first, those instances never even ask Redis to notice the key disappeared.

### Four Ways to Manage L1 Freshness

| Strategy | Mechanism | Trade-Off |
| --- | --- | --- |
| **Short L1 TTL, no fan-out** | Accept bounded staleness until expiry | Simple, no immediate invalidation; must account for source age |
| **Invalidation broadcasts** | Writer/consumer pushes events to instances | Faster updates, yet must handle lost events / offline nodes |
| **Version / generation** | Read path verifies version marker or epoch | Cuts stale reads at the cost of metadata RTT / complexity |
| **Bypass L1 on critical reads** | Endpoints with stricter contracts read authoritative source | Trades near-cache speed specifically where correctness demands |

These combine well: **short L1 TTL as a safety net**, outbox/CDC for durable events, consumers fanning out invalidations, and version checks where freshness is tighter.

### Never Delete Before Database Commit

If a writer clears L1/L2 **before** database commit, a concurrent reader can miss and reload old pre-commit data right before the writer commits, leaving stale data cached. Always **commit the source first, then invalidate**.

Even commit → evict has lag and races because the DB, Redis, and Caffeine **do not share a transaction**. To survive post-commit process crashes, persist intent via transactional outbox or CDC. In-process `AFTER_COMMIT` callbacks fix timing, yet **do not survive crashes**.

## 9. Pub/Sub, Durable Events, and Multi-Instance Sync Limits

A common approach emits invalidation events:

```json
{
  "eventId": "evt-42",
  "type": "ProductChanged",
  "tenantId": "tenant-9",
  "productId": 42,
  "sourceVersion": 18,
  "schemaVersion": 1
}
```

Consumers on each instance evict matching L1 keys. Yet distinguish **emitting a signal** from **every instance receiving and applying it**.

### Pub/Sub Is Not Durable

If instance B is offline when a non-durable pub/sub event fires, B **misses it**. Fresh restarts begin with empty local caches; however, if local caches persist or an instance merely lost bus connectivity while still serving traffic, it keeps serving stale data.

Slow or briefly disconnected subscribers can also drop messages per channel semantics. Never claim "pub/sub guarantees all L1s stay accurate."

### Durable Events and Reconciliation

When higher reliability is required:

1. Writer updates the database and inserts an **outbox record in the same transaction**.
2. Publisher relays events to a broker/stream supporting configurable replay.
3. Consumers receive and invalidate keys under their scope.
4. Implement retry/backoff, idempotency, offsets/checkpoints, and backlog metrics.
5. When new or recovering instances connect, reconcile **current version/generation** before trusting local caches.

Even durable delivery does not give **atomicity across DB commits and every instance's L1**. It makes convergence far more reliable, yet lag remains—always clarify whether an ACK means Redis deleted, notification sent, or every L1 cleared.

### Redis Client-Side Caching and Tracking

Some Redis clients/protocols support **server-assisted key tracking and client invalidation**. Consider this instead of hand-rolling pub/sub for keys managed in Redis. Verify client library support, connection modes, reconnect behavior, and failover semantics carefully. Also note: a Redis notification on **Redis key changes** still knows nothing about **DB commits** that have not yet updated/deleted Redis.

## 10. Read-Fill Race: Stale Data Returning After Eviction

A classic near-cache hazard:

| Time | Reader R on B | Writer W on A |
| --- | --- | --- |
| T1 | L1 miss, L2 miss | — |
| T2 | Reads v7 from DB | — |
| T3 | Pauses before `put` | Commits v8 |
| T4 | — | Invalidates Redis & emits L1 event |
| T5 | B receives event, clears L1 key | — |
| T6 | R resumes and **puts v7 into L1** | — |
| T7 | Subsequent request on B hits v7 | — |

This is a **stale refill race**. Even when invalidation reaches the right instance cleanly, a slow reader can reinsert old data **after the event ran**.

```mermaid
sequenceDiagram
    participant R as Reader B
    participant D as Database
    participant W as Writer A
    participant C as Caffeine L1 B
    participant L as Redis L2
    R->>D: Load product v7
    D-->>R: v7
    Note over R: Pauses before cache write
    W->>D: COMMIT v8
    W->>L: DEL key
    W->>C: Invalidation event v8
    C-->>W: Key cleared
    R->>C: put v7 after event
    Note over C: Old version reappears without a guard
```

### Why Comparing Against Existing L1 Entries Is Insufficient

After invalidation deletes the key, L1 is **empty**. A rule like "put if absent" lets R insert v7. Even "never overwrite a newer cached version" fails when no cached value remains to compare against.

Defenses by strictness level:

- **Version floor / tombstone:** retain `minAcceptableVersion=8` with suitable durability/lifetime; R may only put version ≥ 8.
- **Namespace generation:** event advances generation g41 → g42; R reading g41 can only write to g41 while readers query g42.
- **Atomic CAS with trusted floor:** version/generation checks and writes must be atomic at the target cache or strongly coordinated.
- **Sufficiently fresh read source:** if R reads v7 from a lagging replica after primary committed v8, wait for catch-up or route to primary if contracted.
- **Skip near cache for strict decisions:** payments, permissions, and inventory holds belong on authoritative sources when cache guarantees fall short.

**A TTL-based Redis distributed lock does not solve this by itself:** a stalled worker can wake after its lease expires and still `SET`/`put`. Fencing/source versions must be validated **at the write target**.

## 11. L1/L2 Coherence vs. Session Monotonic Reads

When A returns version 18 while B still caches version 17, a user hitting B on their next request sees **version regression**. Promising **monotonic reads** requires more than short TTLs or best-effort pub/sub.

Carry the session's `minimumVersion=18` per resource:

```text
readProduct(session S, key K, minVersion=18):
    local = caffeine.get(K)
    if local != null && local.version >= 18 && local.valid:
        return local
    shared = redis.get(K)
    if shared != null && shared.version >= 18 && shared.valid:
        maybeFillNear(shared)
        return shared
    return readSourceAtLeastVersion(K, 18)
```

**Precondition:** versions must be reliably ordered within that object's scope; if a replica lags below the required version, wait boundedly, read primary, or error per contract. An L1 hit on version 17—even with remaining TTL—fails `floor=18`.

Read-your-writes is a distinct contract: after the user commits v18, their subsequent reads must see at least v18. For data where **no staleness is permitted in business decisions**, check an authoritative source directly. Near caches do not become linearizable just by sitting in front of Redis.

## 12. Java/Spring Example: Caffeine L1 in Front of Redis L2

An easy-to-reason-about approach uses **explicit service orchestration**. The example below:

- Queries Caffeine L1 first.
- On miss or expired `hardExpiresAt`, queries Redis L2.
- If L2 is valid, populates L1; otherwise loads source.
- On successful source load, writes the entry with its **origin deadline** into applicable tiers.

### Data Structures and L1 Cache Config

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

record ProductKey(String tenantId, long productId, String locale) {}

record CachedProduct(
    ProductView value,
    long sourceVersion,
    Instant hardExpiresAt
) {}

@Configuration
class NearCacheConfig {
    @Bean
    Cache<ProductKey, CachedProduct> productNearCache() {
        return Caffeine.newBuilder()
            .maximumSize(40_000)
            .expireAfterWrite(Duration.ofSeconds(20))
            .recordStats()
            .build();
    }
}
```

### Three-Tier Read Path

```java
import com.github.benmanes.caffeine.cache.Cache;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import org.springframework.data.redis.core.RedisTemplate;
import org.springframework.stereotype.Service;

@Service
public class ProductReadService {
    private final Cache<ProductKey, CachedProduct> near;
    private final RedisTemplate<String, CachedProduct> shared;
    private final ProductRepository source;
    private final ProductAccessPolicy access;
    private final Clock clock;

    public ProductReadService(
            Cache<ProductKey, CachedProduct> productNearCache,
            RedisTemplate<String, CachedProduct> shared,
            ProductRepository source,
            ProductAccessPolicy access,
            Clock clock) {
        this.near = productNearCache;
        this.shared = shared;
        this.source = source;
        this.access = access;
        this.clock = clock;
    }

    public ProductView get(ProductKey key, UserContext user) {
        access.requireCanRead(user, key);

        CachedProduct local = near.getIfPresent(key);
        if (usable(local)) {
            return local.value();
        }
        if (local != null) {
            // Remove only this exact stale object; never delete a newer one put by another thread.
            near.asMap().remove(key, local);
        }

        String redisKey = toRedisKey(key);
        CachedProduct remote = shared.opsForValue().get(redisKey);
        if (usable(remote)) {
            near.put(key, remote);
            return remote.value();
        }

        // Repository returns a validated snapshot with hardExpiresAt
        // computed from successful load time + business deadline.
        CachedProduct loaded = source.loadForCache(key);
        if (!usable(loaded)) {
            throw new IllegalStateException("Source snapshot not cacheable");
        }

        Duration remaining =
            Duration.between(clock.instant(), loaded.hardExpiresAt());
        if (!remaining.isNegative() && !remaining.isZero()) {
            // Cache writes are optimizations; cache errors need explicit policy.
            shared.opsForValue().set(redisKey, loaded, remaining);
            near.put(key, loaded);
        }
        return loaded.value();
    }

    private boolean usable(CachedProduct p) {
        return p != null
            && clock.instant().isBefore(p.hardExpiresAt());
    }

    private String toRedisKey(ProductKey key) {
        // Assumes tenantId and locale are validated/normalized tokens.
        return "product:v3:t:" + key.tenantId()
            + ":locale:" + key.locale()
            + ":id:" + key.productId();
    }
}
```

**Scope of example:** `ProductView`, `ProductRepository`, `ProductAccessPolicy`, and `UserContext` are illustrative placeholders. `RedisTemplate` needs compatible serializers/deserializers for `CachedProduct`; complete beans, imports, and wiring are omitted. `source.loadForCache` must set accurate deadlines; business validity and required-version checks are not yet implemented inside `usable`.

This code demonstrates **routing and copy age bounds**; it is **not production-complete consistency**. It lacks:

1. **Cold-miss single-flight:** concurrent misses query the source together. Use `near.get(key, loader)` or a per-key coordinator while handling concurrent invalidations.
2. **SourceVersion/generation guards:** an old loader can refill v7 after v8 invalidation; `near.put` and Redis `SET` here do not block regressions.
3. **L2 errors or timeouts:** add cache-failure policies, circuit breakers/backoff, and bounded source fallbacks; not all endpoints may serve stale data.
4. **Physically stale Redis values:** never blindly delete L2 on reading an expired envelope, as another writer may have just replaced it; use conditional cleanup if needed.
5. **Access control:** `requireCanRead` must be authoritative per domain; never pool per-user secrets into shared caches.
6. **Memory admission:** not every loaded item belongs in L1; enforce size and workload filters.
7. **Lagging replicas:** a snapshot with a fresh `hardExpiresAt` does not prove a fresh `sourceVersion`; enforce minimum versions when contracted.

### Why Not Just Stack Two `@Cacheable` Annotations?

Spring Cache `@Cacheable` resolves one cache via `CacheResolver`/`CacheManager`. `CompositeCacheManager` mainly looks up a manager matching a **cache name**, rather than building an **L1 → L2 → source read chain, dual writes, and synchronized invalidation**.

A genuine near cache requires **service orchestration**, a custom two-level cache adapter, or a documented, tested client near-cache library. Verify explicitly:

- Lookup and fallback order.
- Which tiers get written on hit vs. miss.
- How keys are evicted per tier.
- Source vs. local TTL enforcement.
- Redis outages, multi-instance sync, and race guards.

A concise `@Cacheable` annotation cannot substitute for cross-tier consistency design.

## 13. Caffeine `refreshAfterWrite` and Near-Cache Refills

With a `LoadingCache`, Caffeine provides:

- `refreshAfterWrite`: once an entry passes age threshold, an access triggers an async refresh while typically still returning the existing entry meanwhile.
- `expireAfterWrite`: expired entries cease being valid hits.
- `maximumSize`/`maximumWeight`: capacity caps and eviction policies.

Note that **refreshing L1 from Redis** can merely re-copy a stale snapshot, whereas **refreshing L1 straight from the database** on every instance multiplies source queries. If Caffeine refresh exists purely to **prevent local misses**, document it as an L1 refresh; if freshness relative to the source is required, pair it with proper versioning, TTLs, and invalidation.

Never use `expireAfterAccess` as a source-age limit. Repeated L1 hits extend entry lifetime indefinitely, so **source deadlines must be checked explicitly** whenever hard age caps apply.

## 14. Cache Stampedes, Hot Keys, and Redis Pressure

Near caches reduce Redis GETs, yet two scenarios still trigger load spikes:

### 14.1. Many Instances Booting Cold

After a deployment or scale-out, all L1s start empty. If Redis L2 also misses or undergoes broad invalidation, dozens of instances may hit the source simultaneously for the same key.

Mitigations:

- **Local single-flight** across threads in one JVM.
- **Bounded distributed coalescing/leases** when cross-instance duplicate loads must be curbed.
- **Bounded concurrency** on source loads plus jittered backoff retries.
- **TTL jitter** to spread expirations/refreshes without exceeding business hard deadlines.
- **Selective warm-up** for hot keys; avoid preloading every key on deploy.

Redis leases only reduce overlap; once a lease expires, a slow worker can still write stale data. Pair with version/CAS/generation checks at the write point when correctness requires it.

### 14.2. Hot Keys Overloading L2 Despite Having L1

If a super-hot key keeps getting evicted from L1 because L1 is too small or the payload is too large, Redis still gets hammered. Measure **L1 hit ratio on the hot set**, entry sizes, and GC rather than only aggregate hit rate. Under Redis Cluster, a hot key still targets a single shard; near caches ease that load yet do not fix L2 key/tenant skew on their own.

## 15. Near Cache Behavior When Redis or Source Fails

One secondary benefit of L1 is continuing to serve **valid cached entries** when Redis slows down or disconnects. Fallbacks must stay explicit:

| Condition | L1 | Redis L2 | Source | Behavior to Design |
| --- | --- | --- | --- | --- |
| Normal | Valid hit | Not needed | Not needed | Fast L1 response |
| Redis timeout | Valid hit | Error | — | Serve L1 if permissions and `hardDeadline` allow |
| Redis timeout | Miss | Error | Healthy | Read source within concurrency cap; optional cache write |
| Redis timeout | Miss | Error | Error | Return approved error/fallback; never invent cached values |
| L1 stale post-invalidation | Physical hit yet invalid | May have newer v | May have newer v | Reject L1; read sufficiently fresh tier per contract |
| L1/L2 hard-expired | Stale entry in RAM | Expired | Error | Never serve past hard deadline just because source errored |

**Fail-open vs. fail-closed is a business decision**, not a library default. Catalog displays may allow bounded staleness, whereas permissions, checkout pricing, and balances must never make decisions from stale copies.

When Redis drops, **never send all L1 misses straight to the database unbounded**. Use circuit breakers, semaphores/bulkheads, bounded queues, deadlines, and strict retry rules. Across N instances, total fallback load equals the sum across all instances.

## 16. Observability: Know Which Tier Served the Hit

**An L1 hit**, **an L2 hit**, and **a source load** carry vastly different costs. Aggregate `cache_hit_ratio` often masks problems.

| Metric | What to Measure | Signal to Investigate |
| --- | --- | --- |
| `l1_hit_ratio`, `l1_miss_ratio` | Share of requests served validly by near cache | L1 too small, TTL too short, low-locality traffic |
| `l2_hit_ratio_given_l1_miss` | Redis hit share on L1 misses | Redis TTL/eviction, invalidation, key cardinality |
| `origin_load_rate` | Source loads after double misses | Stampedes or abnormal TTL/invalidation churn |
| `l1_get_latency_p50/p95/p99` | RAM lookup/deserialization and contention cost | GC pauses, lock contention, oversized objects |
| `redis_get_latency_p50/p95/p99` | Network RTT and Redis execution | Hot Redis, saturated shard, flaky network |
| `origin_latency_p95/p99` | Double-miss source cost | DB/query/search service bottleneck |
| `l1_eviction_count`, `l1_estimated_weight` | Near-cache churn and heap pressure | Misaligned capacity, admission, or payload sizes |
| `redis_memory_used`, `redis_evicted_keys` | L2 capacity usage | Capacity limits and eviction policies |
| `jvm_heap_used`, `gc_pause_p99` | L1 RAM impact on the app | Near cache slowing down requests via GC |
| `invalidation_lag_l1/l2` | Source commit until tiers stop serving stale data | Slow fan-out/outbox/consumers |
| `version_mismatch_rate` | Sampled L1/L2 versions lagging behind source | Races, replica lag, or dropped events |
| `cache_refill_concurrency`, `coalesced_requests` | Concurrent source loads and single-flight savings | Post-deploy miss storms |
| `fallback_source_qps`, `redis_error_rate` | Whether Redis errors push excess load onto DB | Need tighter circuit breakers or source caps |

**Define hit ratios unambiguously:** L1 hit ratio = valid L1 responses / L1-eligible requests. L2 hit ratio can be tracked **over L1 misses**; mixing denominators under similar labels leads to wrong optimizations.

A Caffeine entry rejected by a **version floor or hard deadline** must not count as a *valid L1 hit*. Separate *physically present* from *validly served*. Raising L1 hit rate by stretching L1 TTL while source-version mismatches climb is not a real improvement.

Never attach raw cache keys, `productId`, or `sessionId` as metric labels—cardinality explodes. Use cache name, instance, region/shard, size buckets, and coarse tenant groups; inspect individual keys via sampled traces/logs.

## 17. Testing Along Controlled Timelines

To verify a near cache is both fast and accurate, combine **fault injection, fake clocks, and concurrency barriers**:

| Test | Setup | Outcome to Verify |
| --- | --- | --- |
| **L1 hit** | Warm A, re-read key on A | Zero Redis GETs / DB reads |
| **L1 miss → L2 hit** | Clear L1 A, keep valid L2 | Return L2 and populate L1 with right key/deadline |
| **Cold miss** | Clear both L1/L2 | Load source within concurrency bounds |
| **Hard deadline expiry** | L2 loaded at T0, L1 reloads from L2 near T0+TTL | Never serve past source hard age |
| **DB commit / invalidation** | A/B/C hold L1 v7, DB commits v8 | Measure when each instance stops serving v7 |
| **Instance B offline** | B misses event, then reconnects | B reconciles/checks versions or expires per contract |
| **Read-fill race** | R loads v7, W commits v8 & evicts, R puts v7 | Guard blocks v7 return when prohibited |
| **Replica lag** | Redis miss, replica v7, primary v8 | Never mark v7 fresh when v8 required |
| **Redis timeout** | L1 A hits, B misses L1 | A serves validly; B uses bounded fallback instead of DB flood |
| **Scale-out** | Scale 4 to 20 instances | Total L1 heap, warm-up, and Redis QPS stay in budget |
| **Cache stampede** | 2,000 concurrent requests miss one key | Single-flight/coordinator curbs duplicate loads |
| **Eviction pressure** | Flood cold keys and large values | L1 retains hot set reasonably well; no OOM |
| **Tenant isolation** | Tenant A/B share ID with distinct data | Keys with tenant scope prevent leaks |
| **Permission revocation** | Cached value present after access revoked | Stale L1 never bypasses authorization |
| **Fresh L2, stale L1** | B holds L1 v7 while Redis holds v8 | Behavior matches consistency contract |
| **Restart / rolling deploy** | Per-pod L1 reset, schema change | No decode errors or excessive source load |

### Testing Hard Deadlines Against Improper Extension

```text
Given:
    Redis L2 entry sourceVersion=7, sourceLoadedAt=10:00:00
    hardExpiresAt=10:02:00
    Caffeine L1 expireAfterWrite=20s
When:
    At 10:01:59, L1 miss -> L2 hit v7 -> put L1
    At 10:02:10, request reads same key
Then:
    L1 must reject v7 because hardExpiresAt passed
    L1 TTL from 10:01:59 does not extend source freshness
    Request follows source-read / approved fallback contract
```

This test is essential because checking only "L1 TTL < Redis TTL" misses the bug entirely.

## 18. Phased Near-Cache Rollout Plan

A safe rollout separates performance tuning from consistency hardening:

1. **Measure baseline:** Redis QPS/RTT, DB QPS, API p95/p99, heap/GC, mutation rate, and hot-key skew.
2. **Pick a manageable namespace:** e.g., slow-changing product descriptions; never start with permissions or balances.
3. **Define key/envelope:** schema version, tenant/locale, source version, hard deadline, L1/L2 TTLs, and invalidation scope.
4. **Deploy small, capped L1:** Caffeine `maximumSize`/`maximumWeight`, expiry rules, admission, and stats.
5. **Define fallback paths:** L1 hit/miss, Redis errors, source errors; bounded retries and backpressure.
6. **Add invalidation/reconciliation:** commit hooks, outbox/pub-sub/events, versioning/generations, and reconnect recovery.
7. **Canary by instance/traffic:** compare latency, Redis GET/QPS, DB QPS, GC, stale/version mismatches, and errors.
8. **Expand capacity gradually:** raise L1 size only when metrics prove per-MiB utility without hurting GC.
9. **Include an L1 kill switch:** feature flag/bypass for L1 during consistency incidents without disabling Redis L2.
10. **Run failover drills:** Redis outages, dropped events, process restarts, warm-ups, and read-fill races before full rollout.

When toggling off L1 in an emergency, Redis GETs surge. Your **rollback plan must ensure Redis has headroom for full traffic** and cap DB fallback if Redis degrades too.

## 19. Hands-On Exercise: Four-Instance Product API

A Product API runs **4 Spring instances**, each with Caffeine L1 and shared Redis L2. Users frequently read a hot set of 30,000 products; Redis stores descriptions with a 180-second TTL. Each L1 sets `maximumSize=20,000` and `expireAfterWrite=30 seconds`. The Catalog DB is the authoritative source with incrementing versions per commit. A read replica occasionally lags by 10 seconds.

At peak:

- API receives **12,000 reads/second**.
- Valid L1 hit ratio = **75%**.
- On L1 misses, valid Redis hit ratio = **92%**.
- Catalog batch updates can mutate 10,000 products in a short burst.

**Tasks:**

1. Draw **Caffeine A/B/C/D → Redis → Catalog**, distinguishing L1 hit, L2 hit, and source miss paths.
2. Estimate Redis GET QPS (`12,000 × 25% = 3,000` GET/s) and source load QPS (`3,000 × 8% = 240` loads/s before stampedes and overhead).
3. Assuming 2 KiB average value plus 1 KiB key/object overhead per entry, estimate RAM for **20,000 entries per L1** and across all 4 instances.
4. Prove with a timeline why L1 30s + Redis 180s can still serve a value **older than 180 seconds** if promoted right before Redis expiry.
5. Propose an envelope with `sourceVersion`, `sourceLoadedAt`, `hardExpiresAt`, and generation if needed.
6. When Catalog commits v9 of product 42 and Redis is evicted while Caffeine B holds v8, describe two ways to stop B serving v8 per consistency needs.
7. If a Redis pub/sub event fires while B is offline, how does B recover? Why can't pub/sub alone prove every instance received it?
8. If a reader on C loads v8 from the replica and puts it after writer commits v9/invalidates, what guard stops stale refills?
9. For 2,000 concurrent misses on product 42, propose local single-flight, cluster-wide query caps, and protection against expired-lease workers writing stale data.
10. Define at least eight tiered metrics: L1 hits, conditional L2 hits, Redis RTT, source QPS/p99, JVM heap/GC, invalidation lag, version mismatches, and cache evictions.
11. Design canary and rollback plans: if most L1 caches are disabled, how must Redis handle the returning traffic?

**RAM calculation hint:** at 3 KiB/entry, a full 20,000-entry L1 uses `60,000 KiB ≈ 58.6 MiB`; four instances use ~`234.4 MiB` before headroom and extra overhead. Separate L1s across 4 instances heavily duplicate keys; cutting Redis GETs does not mean cutting total memory.

## 20. Design Checklist

- [ ] Near cache explicitly scoped as app-local L1; Redis or shared tier sits behind it.
- [ ] Baseline measured, proving key reuse justifies near caching.
- [ ] L1 keys contain full tenant, locale, currency, permissions, and output-varying parameters.
- [ ] L1 and L2 share identical key semantics, schema/value contracts, and versions even if physical formats differ.
- [ ] `hardExpiresAt` anchored to successful source load; copying L2 → L1 never extends source age.
- [ ] L1 enforces size/weight caps, eviction, and admission; heap/GC headroom measured per instance.
- [ ] Post-commit invalidation covers Redis L2 and all Caffeine L1s per contract.
- [ ] Dropped events, offline/reconnect recovery, retries, and version/generation reconciliation designed.
- [ ] Guards protect against post-invalidation stale read-fills, version floors, and replica lag.
- [ ] Non-staleable decisions never trust near cache as source of truth.
- [ ] Spring Cache `@Cacheable`/`CompositeCacheManager` not mistaken for self-syncing two-level caches.
- [ ] Single-flight, bounded concurrency, TTL jitter, circuit breakers, and safe fallbacks in place.
- [ ] Metrics track L1 hits, conditional L2 hits, Redis latency/QPS, source QPS, p95/p99, heap/GC, eviction, and staleness.
- [ ] Tests cover hard deadlines, rollback/commit, dropped events, races, multi-instance behavior, failovers, and cold starts.
- [ ] L1 kill-switch, canary plan, and Redis capacity headroom prepared for near-cache rollback.

## Conclusion

**A near cache places a replica tier directly inside the application** to cut RTT and Redis load, shining when instances repeatedly read small, hot keys. Every Caffeine L1 also introduces **its own memory footprint, TTLs, eviction, freshness bounds, and invalidation hazards**. Sound designs preserve origin deadlines across L1/L2, distinguish valid hits from expired entries, guard refills during source updates, coordinate multi-instance invalidation, and throttle cold-cache loads. With Caffeine, Redis, and Spring Cache, prove real value through **latency, Redis/source QPS, version mismatches, memory, and GC**—never hit ratios alone.
