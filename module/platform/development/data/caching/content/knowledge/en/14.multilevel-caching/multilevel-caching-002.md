# Designing the Read Path for Tier Hits and Misses

> **Chapter:** Multilevel Caching  
> **Module:** DATA_CACHING  
> **Focus:** Building an ordered read path from application-local cache to shared cache and authoritative source; deciding precisely when to return data, backfill, expire, bypass a failing tier, or re-verify versions.

## Learning Objectives

After this lesson, you will be able to:

1. Describe the **L1 hit**, **L1 miss → L2 hit**, and **L1 miss → L2 miss → source** flows in a Caffeine–Redis–database architecture.
2. Distinguish a cache miss, an expired entry, a business-stale entry, a negative hit, a cache error, and a source error.
3. Design **populate/backfill** rules to promote data from lower tiers to upper tiers without improperly resetting valid age.
4. Control races between loads, DB updates, invalidations, refreshes, and multiple instances; identify where revisions or generations are required.
5. Calculate hit rates using conditional probability, estimate realistic latency and source load, and avoid adding hit percentages with mismatched denominators.
6. Apply Caffeine, Redis, and Spring Cache according to actual provider semantics; test multiple tiers and establish SLOs for latency, source load, memory, and freshness.

## 1. Why Do We Need Multilevel Caching?

A single cache rarely optimizes for every goal simultaneously. An **in-JVM** cache delivers fast lookups without network hops, but its memory and state belong to one instance only. A **shared** cache like Redis lets multiple instances reuse the same values, at the cost of network latency, serialization, and a centralized resource. The database or upstream service is typically slower, yet remains the authoritative source of truth.

Example model:

```text
             API request
                 |
                 v
        +------------------+
        | Caffeine L1      |  (local JVM, very fast)
        +------------------+
             | MISS
             v
        +------------------+
        | Redis L2         |  (shared across replicas)
        +------------------+
             | MISS
             v
        +------------------+
        | DB / upstream    |  (authoritative source)
        +------------------+

Refill path:
DB -> Redis L2 -> Caffeine L1 -> response
```

Real-world flows can differ from this three-tier model, but one rule never changes: **every tier is only a copy governed by a contract**, and does not by itself prove it holds the latest source value.

### What a Sound Architecture Must Do

- Return quickly when an **eligible** value is found in a nearby tier.
- Fall through to the next tier only when the current tier truly cannot satisfy the request.
- Never conflate a cache miss with a connection error or business failure.
- When loading from a lower tier, decide whether to store it in upper tiers and for how long.
- Protect the source from concurrent misses and prevent stale overwrites.
- Ensure invalidation, TTLs, and observability cover **all** tiers.

## 2. Five States to Distinguish Before Writing If/Else

Do not design around a binary "has value" vs. "value == null." A lookup can yield distinct outcomes:

| State | Meaning | Typical Appropriate Action |
| --- | --- | --- |
| **VALID_HIT** | Entry exists and satisfies key, schema, version, and request freshness | Return value; optionally trigger background refresh |
| **MISS** | No entry for key, expired/evicted, or never loaded | Fall through to lower tier |
| **STALE_OR_INCOMPATIBLE** | Entry exists but is too old, wrong generation/schema, or below min revision | Do not serve as fresh; invalidate/skip and fall through |
| **NEGATIVE_HIT** | Valid entry confirming data does not exist for this scope/key | Return not-found if permitted and not stale |
| **ERROR / UNKNOWN** | Timeout, network error, deserialization failure, permission error, or uncertain state | Handle per error policy; never equate with miss |

A **miss** is a normal cache outcome; an **error** is an access-layer failure. If Redis times out, depending on the contract, you may bypass Redis to read the source with rate limits—never represent every timeout as `null` and trigger thousands of uncontrolled DB queries.

A **negative hit** is intentionally cached data such as `NOT_FOUND`. It must be distinct from code receiving `null` because Redis lacks the key. Otherwise, the app could repeatedly query the DB for the same nonexistent ID or return 404 during infrastructure failures.

## 3. Full Read-Path Decision Diagram

```mermaid
flowchart TD
    A["Request: key + freshness requirement"] --> B["Check Caffeine L1"]
    B --> C{"Valid L1 entry?"}
    C -- "Yes" --> D["Return L1, record hit"]
    C -- "No" --> E["Check Redis L2"]
    E --> F{"Valid L2 entry?"}
    F -- "Yes" --> G["Check admission and remaining TTL"]
    G --> H["Optionally populate L1"]
    H --> I["Return L2"]
    F -- "No" --> J["Request source load budget"]
    J --> K{"Allowed to load?"}
    K -- "No" --> L["Valid fallback / fast error"]
    K -- "Yes" --> M["Read DB / upstream"]
    M --> N{"Source returns valid data?"}
    N -- "Yes" --> O["Safely publish version to L2, L1"]
    O --> P["Return source result"]
    N -- "Not found" --> Q["Negative cache if permitted"]
    Q --> R["Return NOT_FOUND"]
    N -- "Error" --> L
```

This is a **happy-path diagram with basic error branches**; it does not fully illustrate concurrency or strong consistency requirements. In implementation, check version/authorization on each hit and protect in-flight populate operations.

Operational rule: **return from the nearest tier that meets all requirements**, not simply the first tier that returns non-null.

## 4. Case A: Valid L1 Hit

Suppose a request asks for product `tenantId=t42, productId=p17, locale=vi-VN`. Caffeine on the current instance has a matching entry whose local TTL is valid and whose revision satisfies `minimumRevision` if required by the request.

```mermaid
sequenceDiagram
    participant Client as Client
    participant API as API instance
    participant L1 as Caffeine L1
    Client->>API: GET product(t42,p17,vi-VN)
    API->>L1: getIfPresent(key)
    L1-->>API: VALID_HIT revision 31
    API-->>Client: Product revision 31
```

**Advantages:**

- Avoids a Redis round trip and database query.
- Avoids network serialization/deserialization for objects already in heap.
- Optimizes p50 latency for hot requests.

**Keep in mind:** Redis may already hold revision 32 while Caffeine still holds 31. An L1 hit **does not prove** the rest of the system lacks a newer revision.

Therefore, `VALID_HIT` rules must be defined per data class: catalog browsing might allow a few seconds of staleness; read-your-writes requires checking a minimum revision; order placement requires verifying at the appropriate source.

### Should You Check Redis on Every L1 Hit?

If every L1 hit calls Redis to compare the current version, L1's network-savings benefit diminishes. Still, for data needing tight freshness, verification may be necessary. Choose based on the business contract, for instance:

- Use L1 only for low-risk data with short TTLs and reliable invalidation.
- Carry a revision token in requests/sessions for data needing a minimum version.
- Bypass L1/L2 and verify at the source at decision points.

There is no free option that simultaneously achieves "never contact a lower tier" and "always know every latest change in lower tiers."

## 5. Case B: L1 Miss, Valid L2 Hit

Caffeine may miss because the key was never loaded, its TTL expired, it was evicted, or the instance just started. Redis still holds a valid payload.

```mermaid
sequenceDiagram
    participant Client as Client
    participant API as API instance
    participant L1 as Caffeine L1
    participant L2 as Redis L2
    Client->>API: GET key K
    API->>L1: lookup(K)
    L1-->>API: MISS
    API->>L2: GET K
    L2-->>API: VALID_HIT revision 31 + expiry
    API->>L1: Optionally populate K with remaining TTL
    API-->>Client: Value revision 31
```

**Advantages:** no DB call; multiple instances share L2 data even while local L1s are cold.

**Decisions that must be explicit:**

1. **Should L1 be populated?** If a key is rarely repeated, keeping an L1 copy may not justify the heap memory. Use admission policies and Caffeine `maximumSize`/`maximumWeight`.
2. **How long can L1 keep it?** Never unconditionally grant a full new TTL when L2 is about to expire.
3. **Is the payload compatible?** Verify serializer/schemaVersion, tenant, and projectionVersion.
4. **Is the value too large?** Reading from L2 may be fine, yet keeping large objects in heap might be undesirable.
5. **Does the L2 hit meet minimumRevision?** An entry at revision 29 is invalid for a caller that just wrote revision 31.
6. **Is negative caching used?** If L2 stores `NOT_FOUND`, L1 may cache the negative entry with a typically shorter TTL and proper scope.

In multilevel caching, **promoting to an upper tier is a separate decision**—not every L2 hit must create an L1 entry.

## 6. Case C: Both L1 and L2 Miss, Source Read Required

```mermaid
sequenceDiagram
    participant Client as Client
    participant API as API instance
    participant L1 as Caffeine L1
    participant L2 as Redis L2
    participant DB as DB
    Client->>API: GET key K
    API->>L1: lookup(K)
    L1-->>API: MISS
    API->>L2: lookup(K)
    L2-->>API: MISS
    API->>DB: Load K with deadline
    DB-->>API: Snapshot revision 31
    API->>L2: Publish K if revision valid
    API->>L1: Populate if still eligible
    API-->>Client: Snapshot revision 31
```

In this path, missing both tiers should trigger **one real source read**. However, if 100 requests miss K simultaneously, or 10,000 distinct keys miss, many concurrent loaders can launch. The read path must be protected by single-flight and an aggregate load budget.

### Population Order: L2 First, Then L1?

In sequential execution, populating **L2 before L1** lets other replicas reuse the result sooner; still, no simple ordering makes the two caches an atomic transaction.

- If the DB returns a valid snapshot and the Redis put fails, you may return the DB result per contract, but must record the cache publication failure.
- If the L2 publish succeeds and the L1 put fails, the request can still return the snapshot; the next request misses L1 and hits L2.
- If another writer commits a newer revision in the meantime, neither L2 nor L1 may **regress** due to a slow loader finishing late.
- If a caller cancels while populating, do not improperly abort a shared load or leave it running unbounded.

**Never sacrifice correctness just to force a cache population to succeed.** Caches are copies; the database/upstream owns the truth.

## 7. A Source Miss Does Not Always Mean "Does Not Exist"

The source also produces multiple outcomes:

| DB / Upstream Outcome | Read-Path Handling |
| --- | --- |
| Sufficiently fresh snapshot | Return snapshot; consider populating L2 and L1 with version guard |
| Confirmed non-existent | Return NOT_FOUND; optionally negative-cache with appropriate TTL |
| Insufficient revision due to read replica lag | Do not publish as fresh; read authoritative source or wait within deadline |
| Timeout or network error | Never cache as NOT_FOUND; apply bounded retry/fallback |
| Permission denied | Return authorization error per request; never use unauthenticated global negative cache |
| Result too large / uncacheable | Return directly without populating cache |
| Incompatible schema | Do not put bad payload; validate version or error per contract |

A `null` from a repository must not be overloaded to mean "not found," "unauthorized," and "DB error." The read coordinator needs typed business outcomes, not just a null check.

## 8. Variant: Bypassing a Tier When Appropriate

An architecture does not require every request to traverse every tier. For example:

- Keys with very large payloads skip Caffeine L1 while staying in Redis L2.
- Sensitive personalized results read the source or use strictly scoped keys/authorization.
- During a Redis outage, selected requests can read the DB under rate limits rather than stalling on L2.
- For read-your-writes, if L1 or L2 falls short of the minimum revision, bypass cache to read the primary DB.
- Requests near their deadline can return a valid fallback or fail fast rather than starting a slow load.

Still, **bypassing Redis on failure does not mean dumping all traffic onto the DB**. If Redis previously absorbed 95% of requests, unthrottled fallback turns a Redis outage into a database outage.

### Fail-Open or Fail-Closed?

Decide by business domain:

- **Fail-open for low-risk display:** serve stale snapshots within a declared bound.
- **Fail-closed for permissions/final pricing:** when freshness or permissions cannot be verified, do not treat stale copies as valid; return a transient error.
- **Bounded fallback:** allow a capped volume of requests to hit the DB, shedding the rest or serving valid alternatives.

## 9. Multi-Tier TTL: The "Stale Extension" Bug

A major hazard occurs when each tier starts its TTL from **insertion time into that tier**.

```text
t=0s    Redis L2 stores product revision 10, TTL 10s
t=1s    DB commits revision 11; invalidation is lost
t=9s    L1 misses, Redis still hits revision 10
        L1 stores revision 10 with a fresh 10s TTL
t=10s   L2 expires revision 10
t=18s   L1 can still return revision 10
t=19s   L1 finally expires
```

Both L1 and L2 had a 10-second TTL, yet stale data could be served nearly **18 seconds after the DB commit**.

### Remaining-TTL Capping Rule

If both tiers use TTL to bound copy age, one mitigation is:

\[
TTL_{L1,\text{effective}}
\leq
\min(TTL_{L1,\max},\ TTL_{L2,\text{remaining}}-\delta)
\]

where `δ` is a safety margin for network latency, scheduling jitter, and state changes while reading the TTL.

When `TTL_L2_remaining - δ <= 0`, do not populate L1 from that value. If Redis `PTTL` returns `-1` (key exists with no expiry) or `-2` (key does not exist), handle them as distinct states rather than converting them blindly into positive or negative TTLs.

**Limitation:** issuing `GET` and `PTTL` as two separate Redis commands allows the value and TTL to change between calls. Stricter requirements need metadata and value fetched atomically via an appropriate API/script, along with version verification.

**More importantly:** Redis remaining TTL does not prove the DB has not changed. Bounding staleness **since source commit** still needs invalidation, versioning, or read validation. Propagating TTL only prevents inadvertently renewing cache age.

## 10. Absolute Timestamps, Clock Skew, and Deadlines

Some systems embed metadata directly:

```json
{
  "tenantId": "t42",
  "entityId": "p17",
  "revision": 31,
  "projectionVersion": "product-detail-v3",
  "sourceUpdatedAt": "2026-12-05T01:00:00Z",
  "expiresAt": "2026-12-05T01:00:30Z",
  "payload": {
    "name": "Office Desk"
  }
}
```

`expiresAt` is a wall-clock timestamp requiring `Instant`/UTC and a controlled time source. If Application A's clock is 8 seconds ahead of Redis, computing deadlines on App A and comparing against Redis clocks can distort lifetimes.

For relative TTLs, prefer Redis `EX/PX` durations and Caffeine's monotonic ticker for elapsed time. For cross-tier absolute deadlines, define **who authoritatively issues timestamps**, expected clock skew, and behavior when clocks cannot be trusted.

Never send `System.nanoTime()` from JVM A to JVM B as a Unix timestamp. It measures local elapsed intervals and lacks a shared epoch across processes.

## 11. Populate and Admission Policies for Capacity Control

A multilevel read path does not need to copy every value into every tier. Evaluate these properties:

| Property | Impact on L1/L2 Storage Decision |
| --- | --- |
| Re-access frequency | Hot keys benefit more from L1 than one-off reads |
| Heap object size | In-memory object graphs can exceed serialized JSON size |
| Serialization/network cost | Redis hits still pay round trips and deserialization |
| TTL/freshness | Very short TTLs may not justify L1 insertion |
| Sensitivity | Needs tenant, user, or permission isolation? |
| DB/upstream cost | Expensive loads make L2/L1 retention more valuable |
| Memory pressure | Eviction/admission can favor reusable keys |
| Key cardinality | Filter/user-specific queries easily generate huge unique key sets |

**Caffeine** uses `maximumSize`/`maximumWeight` and eviction/admission; **Redis** uses `maxmemory` policies and TTL. They do not share a single budget. Promoting an L2 hit to L1 right before expiry causes more churn than benefit.

When a source load returns a large payload that is ineligible for caching, the request can still return it directly. Do not force caching just to satisfy "read path completed."

## 12. Negative Caching in Multilevel Architectures

If the DB confirms a product does not exist, the app can cache a `NOT_FOUND` **sentinel** in L2 and L1 to avoid repeated queries.

```text
GET product(t42,p99)
  -> L1 MISS
  -> L2 MISS
  -> DB: genuinely absent
  -> cache NOT_FOUND with short TTL and proper scope
  -> return 404
```

Design these fields carefully:

- Identity: tenant, entity ID, locale, and anything else affecting existence.
- Kind: `PRESENT` or `NOT_FOUND`, avoiding ambiguous nulls.
- Revision/generation if possible, preventing stale 404s right after entity creation.
- Appropriately short TTL with invalidation on CREATE.
- Distinction between true 404 and timeouts, 403s, or upstream errors.

**Multilevel risk:** after CREATE, the Redis negative entry may be deleted while Caffeine L1 on one replica still holds `NOT_FOUND`, causing users to keep seeing 404. Propagate invalidations to every L1 or check versions accordingly.

Never cache "forbidden" globally if the decision depends on user, role, or permission state. Caching does not replace authorization.

## 13. Concurrent Requests Multiplying Cache Misses

Suppose K is absent from both L1 and L2. Within 100 ms, 1,000 requests on one instance look up K:

```text
Request 1: L1 MISS -> L2 MISS -> DB LOAD K
Request 2: L1 MISS -> L2 MISS -> DB LOAD K
...
Request 1000: L1 MISS -> L2 MISS -> DB LOAD K
```

This is a **per-key cache stampede**. Good design coalesces concurrent requests for the same key into a single load within **one instance**:

```java
// Illustrating single-JVM Caffeine API.
ProductDto value = localCache.get(
    productKey,
    key -> loadThroughRedisThenDb(key)
);
```

Caffeine's `Cache.get(key, mappingFunction)` coordinates same-key computation locally per provider semantics. However:

- Across 20 instances, each instance can still launch one load for K.
- A blocking mapping function holds execution threads; enforce timeouts and bounded DB client concurrency.
- The mapping may throw or return null; ensure errors are never cached as `NOT_FOUND`.
- 10,000 **distinct keys** missing at once still trigger 10,000 loads without a global source limit.

To prevent a **cache avalanche**, add global/per-tenant load budgets, bounded queues, rate limits, and load shedding. Per-key distributed locks help in some cases, provided they use leases/fencing, retries, and re-reads—they do not bound aggregate QPS.

## 14. Preventing Duplicate Loads and Out-of-Order Writes Across Instances

On an L2 miss, both instance A and B may query the DB for the same key. A distributed lock is not always needed:

- If the source is cheap and collisions are rare, lock overhead can outweigh the savings.
- If a key is extremely hot and the source is expensive, use distributed coalescing or proactive warm-up.
- If source responses carry revisions, an **atomic version-aware publish** prevents stale values from overwriting newer ones even when duplicate loads occur.

**Race example:**

```mermaid
sequenceDiagram
    participant A as Instance A
    participant B as Instance B
    participant DB as DB
    participant L2 as Redis
    A->>DB: Load revision 20
    B->>DB: Load revision 21
    DB-->>B: Revision 21
    B->>L2: Put revision 21
    DB-->>A: Revision 20 (arrives late)
    A->>L2: Put revision 20
    Note over L2: Blind put regresses cache from 21 back to 20
```

Do not treat client-side `GET revision → IF → SET` as atomic. Use provider-appropriate conditional operations alongside monotonically increasing source revisions.

**When an entry is evicted/expired:** comparing only against an existing entry is insufficient. An old loader can write into an empty slot; if strong consistency is required, enforce reliable generation/min-revision barriers or verify at the source at decision points.

## 15. Source Updates and Cross-Tier Invalidation

The read path cannot be separated from the write path. Suppose the DB commits revision 22 and revision-21 copies must be cleared:

```text
Write service
  -> DB COMMIT revision 22
  -> emit PRODUCT_CHANGED(revision 22)
  -> invalidate/update Redis L2
  -> send invalidation/version to each Caffeine L1
```

**Risks:**

1. DB commit succeeds, but event publishing or Redis invalidation fails.
2. Redis L2 is updated, while an offline JVM misses the event and keeps 21 in L1.
3. An old event arrives after a newer one, wrongly deleting or regressing revisions.
4. A loader started reading 21 before commit, finishes after invalidation, and repopulates 21 into L1/L2.
5. Updates affect derived keys such as lists, search results, and aggregates.
6. Namespace version changes leave old keys lingering in L1 or Redis while readers switch keys.

**Common combined defenses:** transactional outbox in the DB transaction, idempotent consumers, revision/generation fencing, L1 resync, TTLs as a safety net, and read-path bypass when freshness cannot be proven.

Never describe `@Transactional` + `@CacheEvict` or "send Pub/Sub" as an atomic cross-store operation. Verify commit timing, delivery timing per tier, and failure recovery.

## 16. Read-Your-Writes and Monotonic Reads

Two consecutive requests from the same user can hit different instances:

```text
PUT profile -> DB commit revision 35
GET profile -> API A, L1 revision 34
GET profile -> API B, L1 revision 35
GET profile -> API A, L1 revision 34
```

Every L1 can have a **valid TTL hit**, yet the user observes data moving backward.

### Designing the Read Path for These Guarantees

An API can return a minimum revision token after a write:

```json
{
  "status": "committed",
  "resourceId": "p17",
  "revision": 35
}
```

Subsequent reads carry `minimumRevision=35`. Then:

- L1 revision 34: **do not return**; fall through to L2.
- L2 revision 35 or newer: return if all other checks pass.
- L2 revision 34: **do not return**; read an authoritative source or wait for replica catch-up within deadline.
- DB read replica revision 34: insufficient; route to primary or a version-capable read path.
- If no path can prove the minimum revision: return an error/timeout per contract rather than silently downgrading `minimumRevision`.

**Limitation:** revision 35 protects that client's read-your-writes, but does not prove the system has not already advanced to revision 36. Requiring the absolute latest / linearizable state demands stronger mechanisms.

## 17. Refresh and Staleness Controls per Tier

Caffeine's `refreshAfterWrite` can reload an entry once it passes a threshold and is accessed, while Redis keeps its own TTL. Some designs also allow stale-while-revalidate.

Distinguish these boundaries:

| Milestone | Meaning |
| --- | --- |
| **Refresh threshold** | Entry is eligible to trigger a background reload |
| **Expiry** | Entry can no longer be served as fresh under cache policy |
| **Stale grace** | Window allowing stale responses during refresh or source failure |
| **Maximum source staleness** | Business cap elapsed since source committed a newer version |
| **Revision floor** | Lowest version the request is permitted to receive |

L1 may continue serving old values during refresh depending on provider/policy. That works well for catalog pages, but is unsafe for permissions or order checkout.

**Avoiding stale extension loops:** L1 refreshes from L2 while L2 still holds stale data; each refresh resets L1's full TTL. Without a source revision or origin deadline, stale data can outlive every individual TTL many times over.

For strict accuracy requirements, prefer authoritative reads or version validation over "refreshing more frequently makes it right."

## 18. Tier Failures: Define Explicit Fallbacks Instead of Catch-Alls

| Scenario | Viable Response | What to Avoid |
| --- | --- | --- |
| L1 timeout / local object error | Bypass L1; check Redis or source | Failing the entire request over a local cache glitch |
| L1 holds old schema | Do not deserialize/serve; invalidate/bypass | Ignoring version and serving malformed DTOs |
| Normal Redis miss | Load source within budget | Logging misses as infrastructure errors |
| Redis timeout / unavailable | Circuit breaker and bounded DB fallback; optionally serve valid L1 | Routing all traffic straight to DB unbounded |
| Redis hit with too-low revision | Controlled skip/invalidate; read fresh source | Returning solely because "Redis hit" |
| DB timeout when both tiers miss | Serve stale only if business allows; fallback or error | Caching DB error as `NOT_FOUND` |
| DB read replica lag | Read primary or wait for minimum revision | Populating L1/L2 with stale data marked as fresh |
| Large entry exceeds L1 admission | Return L2 hit without storing in L1 | Forcing oversized objects into heap |
| Cache put fails after source load | Return loaded snapshot if contract allows | Reporting cache put failure as DB read failure |
| An L1 missed invalidation | Resync / generation check / freshness bypass | Assuming Redis update implies all JVMs are fresh |

**Protecting the source:** cap DB calls **cluster-wide**, not merely via local semaphores. Across 16 replicas allowing 50 concurrent fallbacks each, the source could receive 800 concurrent queries.

Retry with jitter/backoff and deadlines; stop retrying once the request expires. Stale fallback must whitelist eligible data classes, max age, and versions; permissions and payments should fail closed when uncertain.

## 19. Caffeine L1: Configuring Capacity and Entry Lifetime

Basic Caffeine configuration example:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<ProductKey, CacheEnvelope<ProductView>> l1 =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(20))
        .recordStats()
        .build();
```

`ProductKey`, `ProductView`, and `CacheEnvelope` are application-defined types.

**Practical implications:**

- Only one JVM holds `l1`. Other instances maintain separate caches.
- `maximumSize` bounds entry count per provider policy, not exact heap bytes.
- `expireAfterWrite` measures age from the L1 write/update. Populating L1 from a nearly expired Redis entry for 20s can **extend the origin copy's lifetime**.
- `recordStats` tracks local hits/misses, without correlating requests to L2 or the source.
- Eviction prior to TTL expiry is normal under capacity pressure.

If you need per-entry remaining TTL, use an appropriate `Expiry` policy or envelope-enforcing adapter instead of fixed `expireAfterWrite`. Never configure a fixed L1 TTL while claiming code automatically preserves Redis's remaining TTL.

## 20. Redis L2: Keys, Expiry, and Serialization

Suppose L2 stores a JSON/binary envelope with revision metadata:

```text
Key: product:keyfmt-v3:t42:p17:vi-VN

Value:
{
  "revision": 31,
  "projectionVersion": "product-detail-v3",
  "name": "Office Desk"
}
```

Illustrative Redis commands:

```redis
SET product:keyfmt-v3:t42:p17:vi-VN "serialized-envelope" PX 60000
PTTL product:keyfmt-v3:t42:p17:vi-VN
```

- `PX 60000` sets a 60,000 ms relative expiry.
- `PTTL` returns remaining milliseconds at execution time.
- `-1`: key exists without expiry; `-2`: key does not exist.
- Redis may evict keys prior to TTL depending on `maxmemory-policy` and memory usage.
- Redis replicas/read routing can lag; do not assume every Redis replica reflects a write immediately upon primary acknowledgment.

### Controlling Key Format

Keys must include every variable affecting the output: tenant, locale, projectionVersion, rulesVersion, or authorization scope when truly required. Never share entries across tenants or unauthorized users.

A key format might look like:

```text
product:{schemaVersion}:{tenantId}:{productId}:{locale}
```

Matching keys across tiers is **not enough** if serializers or value schemas differ between L1 and L2. Envelopes need clear versioning to avoid deserialization failures during rolling deployments.

## 21. Java: Structuring a Dedicated Read Coordinator

The example below expresses the **L1 → L2 → DB** path and its guard points clearly. `SourceRepository`, `RedisEnvelopeStore`, `LocalEnvelopeStore`, `FreshnessPolicy`, and result types are application-defined; this is **structured Java pseudocode**, not a standalone compilable project.

```java
public final class ProductReadCoordinator {
    private final LocalEnvelopeStore l1;
    private final RedisEnvelopeStore l2;
    private final SourceRepository source;
    private final FreshnessPolicy policy;
    private final LoadBudget loadBudget;

    public ReadResult read(ProductKey key, long minimumRevision) {
        // Authorization must run per caller before/on the read path;
        // never rely on tenant-scoped keys as a substitute for access checks.

        CacheEnvelope local = l1.find(key);
        if (policy.accept(local, key, minimumRevision)) {
            return ReadResult.fromL1(local.value());
        }

        RemoteLookup remote;
        try {
            remote = l2.findWithLifetime(key);
        } catch (CacheTransportException failure) {
            remote = RemoteLookup.unavailable();
        }

        if (remote.isHit()
                && policy.accept(remote.envelope(), key, minimumRevision)) {
            // Adapter populates only when remaining TTL and admission allow.
            // Never reset to a full new TTL regardless of L2 age.
            l1.putIfEligibleAndNotOlder(
                key, remote.envelope(), remote.remainingTtl());
            return ReadResult.fromL2(remote.envelope().value());
        }

        // Per-key single-flight must wrap this path,
        // while LoadBudget protects against many keys missing at once.
        try (LoadPermit permit = loadBudget.tryAcquireOrThrow()) {
            SourceSnapshot snapshot =
                source.loadAtLeastRevision(key, minimumRevision);

            if (snapshot.isNotFound()) {
                // Only negative-cache verified non-existence.
                l2.putNegativeIfAllowed(key, snapshot);
                l1.putNegativeIfAllowed(key, snapshot);
                return ReadResult.notFound();
            }

            CacheEnvelope fresh = CacheEnvelope.from(snapshot);
            l2.publishIfNotOlder(key, fresh);
            l1.publishIfNotOlder(key, fresh);
            return ReadResult.fromSource(fresh.value());
        }
    }
}
```

### What This Example Does Not Automatically Guarantee

1. `l1.find`, `l2.findWithLifetime`, and `policy.accept` must distinguish `MISS`, `STALE`, `NEGATIVE_HIT`, and `ERROR`; those branches are omitted for readability. Do not copy verbatim into production APIs.
2. `loadBudget` needs timeouts, **cluster-wide** QPS/concurrency caps (or local limits sized by replica count), and defined error/fallback behavior when permits run out.
3. `source.loadAtLeastRevision` is an **application-defined** contract. Standard repositories do not guarantee minimum revisions automatically, especially against read replicas.
4. `publishIfNotOlder` must use an atomic fenced mechanism and handle empty cache slots. Client-side revision checks alone are insufficient.
5. `putIfEligibleAndNotOlder` must honor remaining TTL, schema, capacity, and revision; fixed-expiry Caffeine caches need structural adjustments for per-entry TTLs.
6. If L2 publish fails after a successful DB read, dedicated response handling and metrics are needed; this example omits catch/repair logic.
7. Negative caching needs separate TTL, generation, and authorization semantics; never cache errors as `NOT_FOUND`.
8. Concurrent loads must be coalesced per key at the coordinator boundary; do not assume the DB or client library coalesces them.

**Purpose of a read coordinator:** centralize tier selection, freshness, error handling, and telemetry in one testable component. Stacking annotations rarely makes these policies explicit.

## 22. Spring Cache: CompositeCacheManager Does Not Create L1 → L2

A very common misconception: configuring `CompositeCacheManager` with `CaffeineCacheManager` and `RedisCacheManager` **does not automatically mean** `@Cacheable` queries Caffeine, then Redis, then the DB.

In essence, a composite manager selects a `Cache` provided by one of its child managers by cache name; it does not implement **L1 miss → L2 lookup → backfill** semantics by default. Manager ordering is not tier lookup ordering.

To implement a real multilevel read path, choose among:

1. A **service facade / read coordinator** calling L1, L2, and repository explicitly.
2. A **custom `Cache` implementation** encapsulating L1/L2 semantics behind Spring Cache, tested across all hit/miss/error paths.
3. A **multilevel library/provider** with verified expiry, invalidation, concurrency, and failure behavior; still inspect its exact contract.

### sync=true Does Not Replace Distributed Coordination

Example:

```java
@Cacheable(
    cacheNames = "product-details",
    key = "#tenantId + ':' + #productId + ':' + #locale",
    sync = true
)
public ProductDto getProduct(
        String tenantId, String productId, String locale) {
    return repository.loadProduct(tenantId, productId, locale);
}
```

`sync=true` requests synchronized loading as supported by the active `Cache`, but does not provide distributed locks, global DB budgets, or L1→L2 chaining if the cache adapter lacks them.

Additionally, proxy-based caching may not fire on self-invocations like `this.getProduct(...)`. Test against actual bean wiring, `CacheManager`, serializers, cache names/prefixes, TTLs, and invocation paths.

## 23. Computing Conditional Hit Rates—Never Add Directly

Let:

- `h1`: probability of a **valid L1 hit**.
- `h2`: probability of a **valid L2 hit given an L1 miss**.
- Assume requests follow L1→L2→DB without bypasses or errors.

Then:

\[
P(\text{L1 hit})=h_1
\]

\[
P(\text{L2 hit})=(1-h_1)h_2
\]

\[
P(\text{source load})=(1-h_1)(1-h_2)
\]

Example:

- 80% of valid requests are served from L1.
- Of the 20% missing L1, 75% hit Redis L2.

We get:

\[
P(\text{L1 hit})=0.8
\]

\[
P(\text{L2 hit})=0.2\times0.75=0.15
\]

\[
P(\text{DB load})=0.2\times0.25=0.05
\]

Thus **5% of requests** hit the DB in this idealized model—not 20% or 25%. End-to-end cache hit rate is 95%.

**Do not add 80% + 75% = 155%.** The 75% L2 hit rate uses **only L2 lookups after L1 misses** as its denominator, not total requests.

### Illustrative Mean Latency

Suppose **end-to-end path** latencies are:

- L1 hit: 0.3 ms.
- L1 miss + L2 hit: 3 ms.
- L1 miss + L2 miss + DB: 45 ms.

\[
E[T]\approx
0.80\times0.3
+0.15\times3
+0.05\times45
=2.94\ \text{ms}
\]

This is an assumed mean, not p95/p99; timeouts, queuing, network variance, deserialization, lock contention, and source misses drive tail latency much harder. In this example, the L1 lookup cost on an L1 miss is already included in the L2/DB path timings—avoid double counting.

### Source Load Under Peak Traffic

If an API handles 12,000 req/s and 5% reach the DB:

\[
Q_{\text{DB}}\approx12{,}000\times0.05=600/s
\]

If Redis L2 disconnects while L1 still hits 80%, roughly 2,400 req/s may require fallback depending on hotness and freshness. Have load shedding/source budgets in place rather than assuming the DB can absorb that spike.

## 24. Per-Tier and End-to-End Observability

A multilevel dashboard must separate **lookup counts** from **request counts**:

| Metric | Meaning |
| --- | --- |
| `requests_total` | Total requests entering the read coordinator |
| `l1_valid_hits_total` | Requests satisfied at L1 with a valid value |
| `l1_misses_total` | Requests advancing because L1 lacked an entry |
| `l1_rejected_stale_total` | L1 had a value that failed revision/freshness checks |
| `l2_lookups_total` | Actual lookups issued to Redis |
| `l2_valid_hits_total` | Requests satisfied at L2 |
| `l2_misses_total` | Redis lacked a usable entry |
| `l2_errors_total` | Timeouts/transport/serialization errors (distinct from misses) |
| `source_load_started_total` | Actual source loads initiated |
| `source_load_deduplicated_total` | Same-key requests coalesced |
| `cache_fill_l1/l2_success_total` | Successful populations per tier |
| `cache_fill_rejected_revision_total` | Stale fills rejected by revision/generation |
| `cache_negative_hit_total` | Requests served by negative entries |
| `cache_stale_served_total` | Responses served stale relative to valid source checks |
| `cache_stale_age_seconds` | Staleness since source commit where reliably measurable |
| `cache_l1_l2_revision_gap` | Revision difference across tiers on sampled keys |
| `redis_latency / db_latency / api_p95_p99` | Component and end-to-end latencies |
| `cache_memory / eviction_total` | Capacity and eviction pressure per tier |

### Important Statistical Conditions

- `L1 hit rate = L1 valid hits / requests eligible for L1`.
- `L2 conditional hit rate = L2 valid hits / L2 lookups`.
- `End-to-end cache hit rate = (L1 valid hits + L2 valid hits) / total eligible requests`.
- Cache bypasses and errors should be reported separately so they do not skew denominators.
- Never use raw keys, `tenantId`/`userId`, or sensitive payloads as high-cardinality metric labels.

In tracing, attach attributes like `cache.outcome=L1_HIT/L2_HIT/SOURCE/NEGATIVE/ERROR` and controlled revision tags (without sensitive payloads). If DB QPS spikes, per-tier metrics pinpoint whether the cause is L1 expiry, Redis eviction, a cold namespace, or a Redis outage.

## 25. Testing Every Path and Race Condition

| Scenario | Precondition | Expected Result |
| --- | --- | --- |
| Valid L1 hit | L1 rev 30, L2 rev 30 | Return L1, zero Redis/DB calls |
| L1 miss, L2 hit | L1 empty, Redis rev 30 | Return Redis, populate L1 if TTL/admission allow |
| Both miss | L1/L2 empty, DB rev 30 | Query DB once per coalescing scope; populate appropriately |
| L1 stale, L2 fresh | L1 rev 29, L2 rev 30, minRevision 30 | Skip L1, return L2 |
| L1 fresher than L2 | L1 rev 30, L2 rev 29 | Do not regress L1 from Redis; read path obeys policy |
| L2 with 100 ms TTL left | L1 miss; Redis entry near expiry | Do not grant full L1 TTL extending stale lifetime |
| Redis returns PTTL -1/-2 | L1 miss | Distinguish no-expiry keys from missing keys |
| L2 timeout | Redis unreachable | Bounded fallback; never treat timeout as `NOT_FOUND` |
| DB failure | Both miss, DB unavailable | Do not negative-cache error; return proper fallback/error |
| Entity absent in DB | Both miss, genuine 404 | Scoped negative cache with TTL and CREATE invalidation |
| CREATE after negative hit | L1/L2 hold `NOT_FOUND` | Invalidation/version prevents lingering 404s past SLO |
| Two loads same key | 100 concurrent requests in one JVM | Single-flight limits loads per provider contract |
| Many distinct keys miss | 10,000 keys at once | Global/per-tenant budget protects DB |
| Two instances load concurrently | A/B miss same key in L2 | No revision regression despite out-of-order completion |
| Writer commits mid-load | Load rev 30, commit rev 31, then load 30 finishes | No stale publish violating contract |
| L1 misses invalidation | Redis updated, one JVM still holds old rev | Resync/bypass/freshness contract holds |
| Read replica lag | DB primary rev 31, replica rev 30 | Never return rev 30 when `minRevision=31` |
| Schema rollout | One instance keyfmt-v2, another v3 | No cross-version deserialization errors or pollution |
| Early Redis eviction | L2 key evicted before TTL | Normal miss; clean source load without overload |
| Cache publication failure | DB read succeeds, L2 put fails | Accurate response and metrics; DB success never becomes 404 |

**Timing tests:** use fake tickers for Caffeine, timeout fault injection for Redis, latches/barriers to order loaders and writers, and multi-replica integration tests. Do not write a single `getIfPresent` unit test and assume the entire multilevel read path works.

### Permissions and Multi-Tenancy Case

Create two tenants sharing the same `productId` with distinct payloads and access them across multiple instances. If keys omit tenant ID or decoders skip scope checks, the cache can leak cross-tenant data despite great hit rates. Correctness tests must prioritize this.

## 26. Example Design: Multi-Tenant Product API

A service has:

- 12 Spring Boot replicas.
- Caffeine L1 capped at 20,000 entries per JVM.
- Redis L2 with a 60-second TTL and capacity eviction.
- PostgreSQL as the authoritative data source.
- Hot products driving 80% of reads; most long-tail keys rarely repeat.
- Requirement: product detail pages tolerate short staleness per contract; checkout pricing must verify at the source.
- Read requests may carry `minimumRevision` right after a client write.

### Starting Design

**L1 hit:** return only when key/tenant/projection match, entry is unexpired, and `minimumRevision` is met. Otherwise, do not count as a valid hit.

**L1 miss, L2 hit:** read Redis envelope; verify revision, schema, and remaining TTL; populate L1 only if worthwhile and without unduly extending L2 lifetime. For oversized entries, return Redis without L1 insertion.

**Both miss:** apply per-key single-flight and cluster-wide load budgets; read a source meeting `minimumRevision`; put into Redis with a version guard and populate L1 selectively; if confirmed absent, apply separate negative caching.

**Source update:** DB commits new revision and emits event/outbox; invalidate Redis and L1s, handle duplicate/out-of-order events, and resync instances that missed notifications. Never rely on the 60-second TTL as a consistency guarantee.

**Redis failure:** valid L1 hits may continue serving; requests needing L2 or DB pass through a circuit breaker and global source cap. If no valid source/cache exists, fail clearly instead of flooding the DB.

**Metrics:** measure outcomes across L1/L2/source, conditional hit rates, tail latency, DB QPS, revision mismatches, L1-to-L2 TTL gaps, evictions, stale age, and errors/fallbacks.

### Separate Decisions for Detail Display vs. Order Confirmation

| Flow | Cache Allowed? | Evidence Required Before Returning |
| --- | --- | --- |
| GET product detail | Yes, if bounded staleness allowed | Tenant/schema/revision/expiry and freshness limit |
| GET right after update | Yes, with min revision or bypass | At least the committed revision |
| POST confirm order | Do not rely on cache hit for final decision | Price/stock/rules from authoritative source or transactional snapshot |

This keeps caching as a read optimization rather than a substitute for business invariants.

## 27. Practice Exercise: Analyzing Read Paths and Load Budgets

An API has the following **assumed** parameters:

- 10,000 requests/second.
- Valid L1 hit rate is 70% of all requests.
- Among L1 misses, Redis L2 valid hit rate is 80%.
- End-to-end latencies: L1 hit 0.4 ms; L2 hit after L1 miss 4 ms; source after double miss 60 ms.
- A 2-minute Redis outage occurs; the DB can safely handle only 1,500 read requests/second.
- L1 TTL is 15 seconds; L2 TTL is 60 seconds.
- A source update can occur right after L2 loads, with delayed invalidation.

### Questions

1. What percentage of requests are served from L2 and what percentage hit the source under normal operation?
2. What is the theoretical normal DB query/s load?
3. What is the mean latency under the three-path model? Why does it not determine p99?
4. During the Redis outage, if L1 still hits 70%, how many requests/s need fallback? Why can't all of them go to the DB?
5. If L1 misses at second 59 and loads a nearly expired L2 entry, what is the risk of granting a fresh 15-second L1 TTL?
6. If L1 has rev 12, Redis has rev 13, and a request requires `minimumRevision=13`, how must the read path behave?
7. If both tiers miss simultaneously for 10,000 distinct keys, is per-key single-flight enough?
8. When the DB returns a genuine "not found," which tiers should negative-cache it and how should CREATE invalidate it?
9. Which metrics and tests prove the read path will not reintroduce an old revision after a writer commits?

### Reference Answers

**Q1 — Conditional probabilities:**

\[
P(\text{L2 hit})=(1-0.70)\times0.80=0.24
\]

\[
P(\text{source})=0.30\times0.20=0.06
\]

So **24%** of requests are served from L2 and **6%** read the source; 70% stop at L1.

**Q2 — Source load:**

\[
10{,}000\times0.06=600\ \text{queries/s}
\]

**Q3 — Mean latency:**

\[
0.70\times0.4
+0.24\times4
+0.06\times60
=4.84\ \text{ms}
\]

An assumed mean cannot predict p99 because queuing, timeouts, GC, and shifting source latency can stretch the tail dramatically.

**Q4 — Redis outage:** roughly 30% × 10,000 = **3,000 requests/s** lose the L2 path. Sending all to the DB exceeds the 1,500/s budget. Bounded fallback, load shedding, conditional stale serving, or fast failure is required. L1 hit rate may also decay over time while Redis stays down.

**Q5 — Multi-tier TTL:** a nearly expired L2 value gets extended by 15 seconds in L1. Propagate remaining TTL/deadlines properly and combine with versioning/invalidation for staleness relative to source commits.

**Q6 — Revision:** do not serve L1 rev 12; inspect Redis rev 13, which meets `minimumRevision` and can be returned if other checks pass. Populate L1 only with rev 13 per policy.

**Q7 — Multiple keys:** single-flight does not cap the total number of distinct keys missing concurrently. Cluster load/QPS budgets, bounded queues, tenant quotas, and controlled retries are needed.

**Q8 — Negative cache:** store in L2 and L1 with short, properly scoped TTLs. On CREATE, invalidate across tiers or use generation/revision checks to stop serving 404s.

**Q9 — Testing:** race between DB commit and in-flight load, lost invalidation events, two-writer reordering, Redis timeouts, L2 eviction, and read replica lag; measure revision mismatches, stale served, L1/L2 hit/miss, and DB QPS.

## 28. Multilevel Read-Path Acceptance Checklist

- [ ] Clear diagram of L1, L2, source, and per-instance placement.
- [ ] `VALID_HIT`, `MISS`, `STALE`, `NEGATIVE_HIT`, and `ERROR` defined per provider.
- [ ] L1 hit never blindly assumed to be latest; explicit freshness policy exists.
- [ ] L1 miss → L2 hit has rules for population, admission, schema, version, and remaining TTL.
- [ ] Double miss → source has single-flight, timeouts, global/per-tenant budgets, and error paths.
- [ ] Cache transport errors are never confused with misses or `NOT_FOUND`.
- [ ] Negative caching defines scope, TTL, CREATE/DELETE invalidation, and permission handling.
- [ ] All load/refresh/repair/write paths guard revisions/generations as needed.
- [ ] Protection exists against both single-key stampede and multi-key avalanche.
- [ ] Redis outages do not route all traffic to the DB unbounded.
- [ ] Upper tiers do not reset TTLs in ways that exceed contractual staleness.
- [ ] Multi-replica L1 caches have event invalidation/resync or explicit verification.
- [ ] Plans exist for read-your-writes, monotonic reads, and authoritative reads on sensitive operations.
- [ ] Spring Cache/`CompositeCacheManager` tested for true semantics rather than assumed from manager order.
- [ ] Caffeine heap/capacity and Redis `maxmemory`/eviction measured independently.
- [ ] Read sources checked for read replicas and replica lag.
- [ ] Metrics cover L1/L2 conditional hit rates, source loads, publication errors, staleness, eviction, and latency.
- [ ] All three paths, error branches, multi-replica runs, timeouts, and races thoroughly tested.
- [ ] Cache hits clearly separated from authoritative transactional decisions.

## Conclusion

**A multilevel cache read path is not merely `get L1 → get L2 → query DB`.** Every step must verify whether a value is eligible for use, whether it may be promoted upward, what lifetime it may retain, and how to behave when a tier fails or the source updates.

With Caffeine L1, Redis L2, and a database source, a robust design **returns from the nearest tier holding a valid value; descends only when necessary; populates with restraint; prevents duplicate loads and version regressions; pairs invalidation/versioning with TTLs; and measures hits/misses per tier and end-to-end**. These principles allow DATA_CACHING to cut latency and source load while keeping correctness, freshness, capacity, and resilience under control.
