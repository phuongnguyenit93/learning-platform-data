# Choosing Data Placement per Tier by Size and Access Frequency

A multilevel caching architecture typically consists of **per-JVM Caffeine (L1)**, **shared Redis across instances (L2)**, and an **authoritative database** behind them. Sometimes a CDN, edge cache, or object storage is also used for suitable data. Each tier has distinct characteristics for latency, networking, memory, sharing scope, and freshness. Consequently, **you should not send every kind of data into every tier under the same rule**.

For instance, a product read 5,000 times/second with a 3 KiB summary fits Caffeine well: a handful of small copies can save thousands of Redis GETs. By contrast, a 10 MiB report viewed twice a day should not be replicated across the heaps of 20 API instances. A ~100 KiB value read a few times per minute may make sense in Redis without keeping it in L1.

This lesson belongs to the **Multilevel Caching** chapter of the **DATA_CACHING** module. Its focus is **selecting which data belongs in each tier by size and frequency**, balanced with recomputation cost, freshness, capacity, and real workload behavior. We will apply cache keys, TTL, eviction, invalidation, stampede prevention, and the properties of **Caffeine, Redis, and Spring Cache**, then evaluate via metrics so caching genuinely **reduces latency and source load** while preserving **correctness and freshness**.

## 1. Three Questions Before Caching a Value

For each data class or key group, answer:

1. **How big is the value?** Measure post-serialization bytes, decoded RAM footprint, key overhead, and copy count across instances.
2. **How often is it re-read?** A hot key behaves very differently from a key accessed once and never touched again.
3. **How expensive is a cache miss?** A 3 ms PostgreSQL lookup differs completely from assembling a 2-second multi-table report or calling an external service.

Next, ask: how long may the data **be stale**, does it contain tenant/actor-private data, how frequently does it mutate, and can the tiers **hold it while still invalidating accurately**?

**Starting rule:** cache capacity is finite. Keep data in a tier only when **expected reuse benefit** outweighs memory footprint, network transfer, refresh overhead, and correctness maintenance.

## 2. Each Tier Has Different Roles and Costs

```mermaid
flowchart LR
    U[API request] --> L1{Caffeine L1 - JVM local}
    L1 -->|Hit| R[Return result]
    L1 -->|Miss| L2{Redis L2 - shared}
    L2 -->|Hit| P[Consider L1 promotion]
    P --> R
    L2 -->|Miss| DB[(Authoritative source)]
    DB --> AD[Admission: size, heat, freshness]
    AD -->|Eligible| L2
    AD -->|Eligible for L1| L1
    AD -->|Bypass cache| R
```

| Component | Key Strengths | Constraints to Remember | Best-Suited Data |
| --- | --- | --- | --- |
| **Caffeine L1** | In-JVM memory access, minimal round trips | Per-instance heap and GC; multiple copies; cross-node invalidation is not automatic | **Small, hot** values with bounded freshness |
| **Redis L2** | Shared across nodes, TTL support, absorbs source load for the cluster | Network, serialization, memory/eviction, hot shards, cluster failures | **Small to medium** values reused across nodes |
| **CDN / Edge** (when applicable) | Serves public content close to clients | Purge control, permission partitioning, TTLs, consistency | Static assets, public data, suitable snapshots |
| **Object storage** | Stores/streams large blobs with versioning and low storage cost | Not an in-JVM object cache; needs URL/auth/metadata handling | Images, exported reports, large rarely modified files |
| **DB / source service** | Authoritative correctness and source of truth | Typically slower/costlier under repeated reads | Final transactions, fallbacks, uncacheable data |

**L1 does not always need to exist.** A low-traffic service or one with strict invalidation needs can use Redis directly. Another service with a small dataset that needs no cross-instance sharing may use Caffeine without Redis. Multiple tiers pay off when **network and source load savings** outweigh added consistency and operational costs.

### Cache-Through or Cache-Aside?

In a common cache-aside flow:

- The API checks L1.
- Only on an L1 miss does it check L2.
- Only on an L2 miss does it query the source.
- It **writes only to eligible tiers** based on value type, size, and frequency.

Values read from L2 do **not automatically belong in L1**. Likewise, not every DB query result belongs in Redis.

## 3. Classification by Size and Heat

Start with a simple matrix and refine it using metrics:

| Key Group | Size | Re-Read Frequency | Initial Placement Direction |
| --- | --- | --- | --- |
| **Small & very hot** | Hundreds of bytes to a few KiB | Tens to thousands of GET/s | **L1 + L2** if freshness and authorization allow |
| **Small & cold** | A few KiB | Rarely re-read | **Selective L2** or skip cache |
| **Medium & reasonably hot** | Tens to hundreds of KiB | Repeated access | **L2**; L1 only for special cases with budget |
| **Large & rarely read** | Multiple MiB | Very few GETs | **Skip L1**; consider source/object storage |
| **Large & very hot** | Multiple MiB | High GET rate | **Change representation**: projection, pagination, CDN/object storage, cache metadata |
| **Very frequently updated** | Any | May be hot | Weigh invalidation/refresh cost and staleness before caching |

This is a **qualitative classification**, not rigid engineering thresholds. A 64 KiB value might be small for a RAM-rich service yet excessive when replicated across hundreds of instances. A 2 MiB value is not necessarily uncacheable: if recomputation takes 10 seconds, caching it in a dedicated budgeted store or file distribution layer can make sense—just not inside every API's Caffeine heap.

### Four Contrasting Examples

Suppose we observe:

| Key / Data Group | Serialized Payload | Read Rate | Miss Cost | Experimental Decision |
| --- | ---: | ---: | ---: | --- |
| Popular product card | 4 KiB | 300 GET/s | 30 ms | L1 + L2 |
| Long article detail | 80 KiB | 12 GET/s | 200 ms | L2; L1 only with clear justification |
| Data export report | 2 MiB | 0.1 GET/s | 3 s to generate | Snapshot/object storage; cache metadata |
| Rarely accessed document | 1 KiB | 0.02 GET/s | 2 ms | Usually bypass cache |

These numbers show **size is not the only factor**: the 2 MiB report has a very expensive miss, so pre-generating **versioned snapshots** beats recomputing every time or duplicating across every JVM.

## 4. Measure "Size" at the Right Layer

A single object occupies very different footprints across layers:

```text
ProductView in Java:
   objects, Strings, Collections, headers, references -> heap footprint

ProductView serialized as JSON:
   UTF-8 byte[] -> serialized payload

Redis:
   key + payload + internal structures + allocator overhead

Network wire:
   protocol framing + payload + TLS (if enabled)
```

Do not use `value.toString().length()` or Java string length as byte counts. UTF-8 strings with Vietnamese characters use multiple bytes per character; JSON adds escaping and type metadata. **Measure after serialization with the real codec** on the Redis write path, and estimate **heap footprint** for Caffeine rather than assuming heap equals JSON bytes.

### Copy Count Changes the L1 Decision

For example, with **12 API instances** and **30,000 items** at 6 KiB payload each:

\[
30{,}000\times6\text{ KiB}\approx175.8\text{ MiB per instance}
\]

\[
175.8\times12\approx2{,}109.4\text{ MiB}
\]

Payloads alone consume roughly **2.06 GiB cluster-wide**, excluding object headers, keys, metadata, GC overhead, and transient copies. If items are not re-read heavily on each node, replicating L1 wastes more than saving Redis GETs is worth.

**L1 memory budgets must be calculated per instance and cluster-wide**, not just by looking at total Redis RAM. Autoscaling instance counts scales total L1 copies too.

## 5. Access Frequency Is Not Reusability

Aggregate endpoint QPS does not tell you how often **each individual key** is re-read. A 10,000 req/s endpoint may see:

- 9,000 req/s hitting 10 ultra-hot keys.
- 1,000 req/s hitting 1,000 distinct keys/s that almost never repeat.

The first group suits L1; the second causes **cache pollution** if every result is blindly cached.

Measure at least:

- **Requests/key per window** (e.g., 1 second, 1 minute, 15 minutes).
- **Reuse distance**: how many other keys are accessed before a key is accessed again.
- **One-hit-wonder ratio** within the TTL window.
- **Top-K keys by requests and bytes**, with sampling/anonymization and bounded cardinality.
- **Per-instance key reuse rate**, distinct from cluster-wide reuse.
- **Update and invalidation frequency** per key group.

A product getting 1,200 GET/s cluster-wide across 12 evenly balanced instances still gets ~100 GET/s/instance—very attractive for L1. Conversely, 120 GET/s across 120 non-repeating IDs yields almost zero hits.

### Heat Changes Over Time

A product can turn hot during a flash sale and return to normal 20 minutes later. Hardcoding admission around last month's "hot products" list leaves L1 filled with items no longer worth keeping.

Use **time-window** re-evaluation, rolling statistics, or adaptive admission/eviction policies. Avoid tracking top-K with an unbounded in-heap map; for large keyspaces, use sampling or bounded-memory sketches.

## 6. Calculate Benefit per Byte Instead of Raw Hit Counts

A decision-guiding model (**not an exact optimization formula**) is:

\[
\text{BenefitRate}_i
\approx
\lambda_i\times p_{\text{reused},i}\times
\Delta L_i
\]

where:

- \(\lambda_i\): read rate (reads/second) for key \(i\).
- \(p_{\text{reused},i}\): probability a read reuses the entry in the target tier given TTL, eviction, mutations, and traffic.
- \(\Delta L_i\): latency/cost saved per hit (e.g., L1 vs. Redis L2, or L2 vs. DB).

Factoring in capacity:

\[
\text{BenefitPerByte}_i
\approx
\frac{\lambda_i\times p_{\text{reused},i}\times\Delta L_i}
{\text{residentBytes}_i\times \text{numberOfCopies}_i}
\]

This is a **relative comparison score**. It omits network saturation, non-linear GC effects, cache contention, update/invalidation costs, and shifting traffic distributions. Do not treat it as a hard threshold without testing.

### Example: Two Values Both Delivering 100 Hits/Second

- **Key A**: 4 KiB; each L1 hit saves ~0.8 ms over Redis.
- **Key B**: 400 KiB; each L1 hit saves ~1 ms, yet costs heavy heap and deserialization CPU.

With identical hit counts:

```text
Key A: 100 × 0.8 ms = 80 ms cumulative latency saved per second
       4 KiB resident (excluding overhead)

Key B: 100 × 1 ms = 100 ms cumulative latency saved per second
       400 KiB resident (excluding overhead)
```

Key B saves slightly more cumulative latency while consuming roughly **100× the payload size**. In a memory-bounded L1, keeping B can evict dozens of A-like keys. Decide based on **marginal utility and eviction impact**, not absolute hit count alone.

### When Does Caching Large Values Still Make Sense?

If source loading is very expensive, the large value is heavily read, and memory budgets allow, caching it in a **dedicated tier** can work. Avoid simplistic rules like "never cache large values." Ask instead: **in which tier, for which readers, and under what budget?**

## 7. Estimating Multilevel Hits/Misses to See Real Gains

Suppose total read traffic is 10,000 req/s:

- **L1 hit rate** across all requests = 85%.
- Among the **15% L1 misses**, **conditional L2 hit rate** = 90%.
- Remaining requests query PostgreSQL (ignoring error/bypass/refresh branches for simplicity).

Then:

\[
Q_{\text{L2}}=10{,}000\times(1-0.85)=1{,}500\text{ req/s}
\]

\[
Q_{\text{DB}}=1{,}500\times(1-0.90)=150\text{ req/s}
\]

Share of requests resolved before the DB:

\[
H_{\text{end-to-end}}
=0.85+0.15\times0.90=98.5\%
\]

| Resolution Path | Share of Total Requests | Requests/Second |
| --- | ---: | ---: |
| Caffeine L1 hit | 85.0% | 8,500 |
| L1 miss, Redis L2 hit | 13.5% | 1,350 |
| Miss both L1 and L2 | 1.5% | 150 |

**Never add 85% + 90% directly.** The L2 hit rate in this example is measured **only over traffic reaching L2**; multiply conditionally. Also do not equate DB misses directly to exact DB QPS when a miss triggers multiple queries, single-flight, batching, retries, or background refreshes.

### Estimating Mean Latency

Assuming full-path branch latencies:

```text
L1 hit:                 0.2 ms
L1 miss -> Redis hit:   2.0 ms
L1+L2 miss -> DB:      50.0 ms
```

then:

\[
E[L]\approx
0.85\times0.2+
0.135\times2+
0.015\times50
=1.19\ \text{ms}
\]

This is only an **illustrative weighted mean**. You cannot compute system-wide p95/p99 by combining branch p95/p99 values. Under DB overload, miss latency spikes sharply, invalidating static models.

## 8. Admission Control: Deciding per Tier

**Admission** decides **whether to insert an entry into a cache tier at all**. It differs from eviction, which chooses entries to drop when the cache faces capacity pressure.

Example initial policy:

```text
L1 (Caffeine):
  only admit ProductSummary <= 32 KiB estimated heap
  proven local reuse on this instance
  no data requiring immediate re-verification on GET
  maximumWeight + expireAfterWrite

L2 (Redis):
  only admit serialized payload <= 256 KiB
  cluster-wide reuse potential
  explicit TTL, namespace, version, and invalidation

Larger than 256 KiB:
  use projection/pagination/snapshot/object storage
  or bypass cache when unsuitable
```

The 32 KiB and 256 KiB thresholds are **illustrative starting assumptions**, not built-in Caffeine/Redis defaults.

### Selective Write Flow

```mermaid
flowchart TD
    A[Cache miss: source data loaded] --> B[Verify permissions, status, revision]
    B --> C[Estimate heap and measure serialized bytes]
    C --> D{L2 beneficial and within threshold?}
    D -->|Yes| E[Write Redis L2 with TTL and version guard]
    D -->|No| F[Skip Redis write]
    E --> G{L1 small, hot, valid?}
    F --> G
    G -->|Yes| H[Write Caffeine L1 within budget]
    G -->|No| I[Skip L1 write]
    H --> J[Return business result]
    I --> J
```

L1 and L2 can make **different admission decisions**. L1 may bypass while L2 retains the entry; or an ultra-hot small value stays in L1 even during brief L2 issues per outage policy. What matters is that admission decisions **never compromise response correctness**.

**Bypassing the cache does not mean `NOT_FOUND`.** The value is still valid at the source. If an item is too large to cache yet valid to return, serve it or paginate/stream appropriately—never turn it into a negative cache entry.

## 9. Caffeine L1: Favor Small, Hot, and Heap-Bounded Entries

Caffeine can bound **entry count** via `maximumSize` or **total weight** via `maximumWeight` and `weigher`. With variable value sizes, weights capture memory consumption better than counts.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

record LocalEntry(
    ProductSummary payload,
    long sourceRevision,
    long estimatedHeapBytes,
    java.time.Instant hardExpiresAt
) {}

Cache<String, LocalEntry> l1 = Caffeine.newBuilder()
    .maximumWeight(128L * 1024 * 1024)
    .weigher((String key, LocalEntry entry) ->
        (int) Math.max(1, Math.min(Integer.MAX_VALUE,
                                  entry.estimatedHeapBytes())))
    .expireAfterWrite(Duration.ofSeconds(15))
    .recordStats()
    .build();
```

This is a **policy template** requiring supporting application types and helpers. `estimatedHeapBytes` should be measured/calibrated under real workloads; **never assume JSON bytes equal heap bytes**.

Before calling `put`:

```java
final long MAX_L1_ENTRY_BYTES = 32L * 1024;

void maybeCacheL1(String key, LocalEntry entry, boolean locallyHot) {
    if (!locallyHot) {
        return;
    }
    if (entry.estimatedHeapBytes() <= 0
            || entry.estimatedHeapBytes() > MAX_L1_ENTRY_BYTES) {
        return;
    }
    if (!entry.hardExpiresAt().isAfter(java.time.Instant.now())) {
        return;
    }
    l1.put(key, entry);
}
```

In production code, bind `l1` to the proper service, handle clocks safely, and **never overwrite a newer version** with a late arrival. Use atomic version-aware `compute` instead of `put` when concurrent writers exist.

**Key limitations:**

- `maximumWeight` manages the **weights** returned by `weigher`, not exact physical RAM. Structural, key, and temporary object overheads still exist.
- Weighers evaluate on write/update; a mutable object growing afterward renders its old weight **inaccurate**. Prefer **immutable** DTOs.
- `maximumSize` or `maximumWeight` **does not replace** a per-entry size cap. One oversized item can incur allocation/serialization cost before eviction.
- `expireAfterWrite` in L1 limits time since **the L1 write**, not time since source validation.
- `recordStats()` reports **this instance's** metrics, not cluster-wide Redis/DB load.
- `cache.get(key, loader)` coalesces same-key loads per instance, yet if the loader returns a huge object it may still be stored unless guarded by admission logic.

### Why Not Keep Everything in L1?

Suppose a 200 KiB detail record sees 2 GETs/minute per instance. Holding it in L1 for 10 minutes consumes heap to save only a few Redis GETs. Meanwhile, 200 KiB could hold dozens of hot summaries read hundreds of times per second. **Utility per byte** strongly favors small, hot items.

## 10. Redis L2: Favor Cluster-Wide Reusable Data

Shared Redis lets one instance load from the DB so all other instances benefit. L2 suits values with **cluster-wide reuse potential**, even if any single instance sees infrequent hits.

Write pattern with TTL:

```redis
SET catalog:prod:productSummary:v3:t:A:id:p-42 "{\"revision\":48,\"name\":\"Backpack\"}" EX 60
TTL catalog:prod:productSummary:v3:t:A:id:p-42
PTTL catalog:prod:productSummary:v3:t:A:id:p-42
```

- `EX 60` sets a 60-second expiry in Redis on `SET`.
- `TTL` and `PTTL` inspect remaining lifetime.
- `GET` does not refresh TTL in standard Redis usage.
- A plain `SET key value` without an expiry or `KEEPTTL` **clears any prior TTL**.
- Keys can be **evicted prior to TTL** under `maxmemory-policy` and memory pressure.

### Measure Size Before Writing

```java
byte[] encoded = objectMapper.writeValueAsBytes(versionedValue);
final int MAX_L2_PAYLOAD_BYTES = 256 * 1024;

if (encoded.length <= MAX_L2_PAYLOAD_BYTES && reusableAcrossNodes) {
    // RedisTemplate<String, byte[]> must configure an appropriate byte[] serializer.
    redisTemplate.opsForValue()
        .set(redisKey, encoded, Duration.ofSeconds(60));
}
```

This is an illustrative snippet, incomplete without surrounding types/config. When version checking is required, **do not issue unconditional `SET`s**; use an adapter with proper CAS/fencing and atomic TTL assignment. The `SET` example here only illustrates byte caps and TTLs.

**Avoid miscounting bytes:** measure values after the **actual serializer** used by the Redis client, not `String.length()`. Also remember Redis memory consumption exceeds `encoded.length` due to keys, data structures, and allocator overhead.

### Total Memory and Eviction Still Need Bounds

Keeping every value under 256 KiB does not mean the total cache fits its budget. With 100,000 keys × 100 KiB, payloads alone take ~**9.54 GiB** before overhead. Coordinate:

- Redis `maxmemory` / memory budget.
- Chosen eviction policy and `evicted_keys` tracking.
- TTLs tuned per value type.
- Cardinality of keys, filters, and pagination.
- Per-tenant or cache-region quotas if needed.
- Per-shard network/CPU and hot-key monitoring.

## 11. Beyond Caches: CDN, Object Storage, and Oversized Data

For a 20 MiB report file, the right fix is rarely raising `MAX_L2_PAYLOAD_BYTES` to 20 MiB or replicating the file into every JVM heap.

An alternative pattern:

```text
Report generator -> object storage saves snapshot rev=84
                                |
                                +--> compact metadata in Redis:
                                     reportId, revision,
                                     size, status, objectReference

Client -> API checks permissions -> receives download/stream path
```

Advantages:

- Avoids storing large blobs in every API instance's heap.
- Avoids pushing the entire file through Redis on every GET.
- Leverages versioned objects and streaming/range requests.
- Redis holds only tiny, frequently queried metadata.

**Never place private download URLs in a public cache**, and never equate knowing an object reference with read authorization. For pre-signed URLs, define TTL, permissions, scope, and leakage protections; issuance must honor current authorization. CDNs suit public content or resources with well-defined cache-key/`Vary`/authorization mechanics.

If a 20 MiB dataset usually renders only 50 rows on screen, **projection/pagination** often beats compression or chunking. Splitting a giant blob across hundreds of Redis keys does not cut total bytes transferred and adds metadata, reassembly, TTL, and revision-skew overhead.

## 12. Spring Cache: Multiple CacheManagers Do Not Create L1 → L2

Spring Cache provides `@Cacheable`, `@CachePut`, and `@CacheEvict` across multiple providers. Yet **configuring both `CaffeineCacheManager` and `RedisCacheManager` does not automatically build a tiered cache with fallback order, promotion, and size/heat admission**.

Common misconceptions:

- **`CompositeCacheManager`** searches managers in order to resolve a cache by name, which does **not** execute Caffeine-then-Redis-then-DB fallback with promotion as designed here.
- `@Cacheable(cacheNames="...")` delegates according to the configured `CacheManager`/resolver; true tiering requires a **multilevel `Cache` adapter** or explicit service layer.
- `@Cacheable(sync=true)` can synchronize same-key loads within a supporting provider, yet **does not create cluster-wide distributed single-flight**.
- TTLs in Spring Cache usually belong to provider/region configuration rather than per-call annotation arguments.
- `@CacheEvict` does not propagate to every Caffeine instance when a Redis key is deleted.

### Service Architecture Separating Tiers

```java
public interface MultiTierProductCache {
    Optional<VersionedProduct> readL1(ProductKey key);
    Optional<VersionedProduct> readL2(ProductKey key);

    void maybePutL1(ProductKey key, VersionedProduct value);
    void maybePutL2(ProductKey key, VersionedProduct value);

    void invalidateAfterCommit(ProductKey key, long revision);
}
```

The read path can orchestrate as follows:

```text
readProduct(actor, tenantId, productId):
    authorize(actor, tenantId, productId)
    key = normalizedKey(tenantId, productId)

    l1 = cache.readL1(key)
    if usableByFreshnessPolicy(l1):
        return l1.payload

    l2 = cache.readL2(key)
    if usableByFreshnessPolicy(l2):
        if eligibleForL1(l2, estimatedHeapSize, observedLocalHeat):
            cache.maybePutL1IfFresh(key, l2)
        return l2.payload

    value = loadFromAppropriateAuthoritativeSource(key)
    if eligibleForL2(value):
        cache.maybePutL2IfFresh(key, value)
    if eligibleForL1(value):
        cache.maybePutL1IfFresh(key, value)

    return value.payload
```

This is **architectural pseudocode**, not default Spring behavior. Add timeouts, retries, schema validation, authorization, version guards, negative-result handling, and single-flight on source loads. When a cache entry is too stale, bypassing must never return stale data as authoritative.

### Why Build a Dedicated Orchestration Layer?

L1 and L2 can have distinct admission rules, and entries need `sourceRevision`/`hardExpiresAt` metadata. Relying on a single annotation across the whole read path makes it hard to control:

- Whether an L2 hit promotes to L1.
- Whether a 128 KiB value gets copied into every instance heap.
- Whether L1 TTL extends source age.
- Whether post-commit invalidation reaches both tiers.
- Which fallback policy runs when Redis fails.

An orchestration layer makes these rules **explicit, testable, and measurable**.

## 13. Never Reset Freshness When Promoting L2 to L1

A subtle multilevel bug:

```text
T=0s   PostgreSQL -> Redis L2: rev=17, TTL 60s
T=55s  API misses L1, reads rev=17 from Redis, writes to Caffeine TTL 20s
T=60s  Redis L2 expires
T=70s  Caffeine L1 still hits rev=17
T=75s  Caffeine finally expires
```

Here rev 17 lived 70 seconds despite Redis L2 having a 60-second TTL. Therefore, **never take `min(TTL_L1, TTL_L2)` as the global staleness cap**.

### Propagate the Source Hard Deadline

Carry one shared envelope across tiers:

```json
{
  "schemaVersion": 3,
  "sourceRevision": 17,
  "validatedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "payload": {"id":"p-42","name":"Backpack"}
}
```

If L1 promotes the entry at T=55s, its final deadline remains **T=60s**, not T=75s. You can:

1. **Check `hardExpiresAt` on every L1 hit**; treat expired entries as misses even if still in RAM.
2. Set L1's effective TTL to **min(L1 TTL, time remaining until hard deadline)** while still keeping metadata against clock skew or other branches.
3. Use a per-entry expiration policy with safely bounded durations if needed.

Copying from Redis **is not an authoritative source read**. Only reset `validatedAt` upon verified revalidation against a **sufficiently fresh source per consistency contract**.

### Clocks Across Nodes

- Within one JVM, use monotonic clocks/tickers for TTL durations.
- When passing `hardExpiresAt` across JVMs/Redis, share timestamp conventions and account for **clock skew**.
- Never compare `System.nanoTime()` from JVM A directly against JVM B.
- For strict bounds, use safety margins or stronger verification than untrusted timestamps alone.

**Entry age is not source freshness.** If a PostgreSQL replica lags, a freshly loaded Redis value at age 0 is still older than the primary's version. Source revisions and proper read routing remain essential.

## 14. Invalidation: More Tiers Mean More Places That Can Go Stale

Suppose a product sits in 12 Caffeine instances and one Redis L2. A writer updates the price in PostgreSQL and deletes the Redis key.

```mermaid
sequenceDiagram
    participant W as Writer
    participant DB as Database
    participant R as Redis L2
    participant A as Caffeine L1-A
    participant B as Caffeine L1-B
    W->>DB: UPDATE rev 17 -> rev 18; COMMIT
    W->>R: Invalidate product key
    Note over A,B: L1s may still hold rev 17
    A->>A: GET rev 17 from local cache
    B->>B: GET rev 17 from local cache
```

**A `DEL` in Redis does not clear Caffeine copies.** Furthermore, if Kafka consumers share the same consumer group across instances, an event **is not broadcast to every instance**; each partition record normally goes to one consumer in the group.

Coordination options:

- **Short L1 TTL + L2 invalidation** when bounded lag is acceptable.
- **Broadcast invalidation to all instances** or pub/sub channels, handling reconnects/missed events.
- **Generation/version checks** on L1 reads to verify local validity.
- **Omit L1 for data needing immediate updates** if coherence costs too much.
- **Read authoritative sources** at critical decision points like checkout pricing, inventory reservation, or sensitive permissions.

### Stale Fill After Cache Deletion

A request may read rev 17 before commit, then write rev 17 into Redis **after** a consumer deleted the key for rev 18. Comparing only against existing values fails when the key is now empty.

If the business must prevent this race, pair **version floors/tombstones/generations** with atomic compare-and-set writes—not just TTLs or `DEL`. Redis can use Lua or CAS; Caffeine's `asMap().compute` only protects a single instance. Late events and read replica lag still need separate handling.

## 15. Placement Policy Must Account for Update Cost

High read volume alone does not justify caching at every tier. A key read 100 times/second yet **mutated 50 times/second** forces 40 API instances to receive invalidation fan-outs and warm up repeatedly—overhead can outweigh saving Redis GETs.

Factor into placement decisions:

| Factor | Effect on Tier Selection |
| --- | --- |
| **High read frequency** | Favors L1/L2 when real reuse exists |
| **High update frequency** | Shrinks version reuse window, increases invalidations and misses |
| **Large fan-out** | Every update touches many L1 copies |
| **Read replica lag** | Refilled entries may still be stale despite a fresh TTL |
| **Large payloads** | Raises network, heap, GC, and per-copy memory costs |
| **Very short TTLs** | Cold keys rarely hit; frequent refreshes/loads |
| **Data sensitivity** | May prohibit L2 sharing or require strict keys/authorization |
| **Negative caching** | Requires explicit sentinels, short TTLs, and post-CREATE invalidation |

Pragmatic guidelines:

- **Hot + rarely updated + small:** strong candidate for L1 and L2.
- **Hot + frequently updated:** L2 with fast invalidation, very short or version-aware L1; sometimes skip L1.
- **Cold + large:** usually skip L1; consider snapshots/streaming.
- **Cold + cheap to build:** often skip both tiers.
- **Transaction-critical data:** use cache only as a display hint while verifying at the source on commit.

## 16. Choosing Tier TTLs Without Doubling Age

Illustrative policy:

```text
ProductSummary:
  Hard freshness age since source validation: max 60s
  Redis L2 physical TTL: max 60s
  Caffeine L1 TTL: max 10s and never past hardExpiresAt
  Invalidation: post-commit event on product change
  Refresh: coordinated for hot keys, with revision checks
```

**Why is L1 TTL usually shorter?** It limits how long a local copy can stay unaware of shared-tier invalidations. Yet **a short L1 TTL does not ensure users see new data** if L1 keeps refilling from a stale L2.

A complete policy defines:

1. **Physical TTL** per provider.
2. **Hard deadline** from a sufficiently fresh source validation, carried across tiers.
3. **Invalidation** upon known mutations.
4. **Version/revision policy** for concurrent readers, refreshers, and writers.
5. **Error fallback** with explicit business staleness limits.

When using stale-while-revalidate, define both a **soft threshold** and a **hard deadline**. Slow or failing refreshes must not silently extend the hard deadline. For data that cannot be served past expiry, readers must wait within a deadline or return an error/degraded response rather than stale values.

## 17. Stampede Defense When Multiple Tiers Miss Together

A hot key may live in Caffeine across many instances. When the source changes, all L1s and Redis invalidate together, sending thousands of requests toward the DB.

```text
API node A: L1 miss -> L2 miss -> SELECT
API node B: L1 miss -> L2 miss -> SELECT
...
API node Z: L1 miss -> L2 miss -> SELECT
```

Tools:

1. **Local single-flight:** coalesce same-key requests within one JVM.
2. **Distributed coalescing when needed:** curb cross-instance duplicate loads using bounded leases/coordinators with owner tokens.
3. **Version guards/fencing:** old leaders cannot write lower revisions after a newer leader, even after lease expiry.
4. **Refresh-ahead for hot keys:** reload before expiry if source/freshness permits.
5. **TTL jitter:** staggers expirations across **distinct keys**; does not fix single-key overload on hit/invalidation.
6. **Backpressure:** source concurrency limits, bounded queues, retry/backoff, circuit breakers.
7. **Cache small metadata instead of huge blobs:** avoid cache misses triggering repeated giant file builds.

**Distributed locks do not help when Redis is overloaded by cache hits.** There, the right remedies are L1, smaller payloads, permissible replica reads, or CDN/edge caching. Diagnose the **actual bottleneck** first.

## 18. Protecting Key Scope and Personalized Data

Data placement is not purely a memory question. Both L1 and L2 can cause **data leaks** if keys or authorization timing are flawed.

Unsafe key example:

```text
userDashboard:user-42
```

If multiple tenants share user IDs or dashboards vary by role/permission, that key is under-scoped. Include every dimension affecting output:

```text
dashboard:v4:t:tenant-A:u:user-42:roleVersion:8
```

Even with `roleVersion`, you cannot skip authorization. **Permission checks must run on every request** along a mandatory path, because Spring `@Cacheable` cache hits skip the method body. Serving a cached role-based response after revocation is a security bug.

### Placement Rules for Sensitive Data

- Never store personalized payloads under public/shared keys.
- Never share namespaces across tenants without tenant scoping.
- Never over-cache sensitive permissions beyond business limits.
- Never cache immediately revocable data without a verification path.
- Never put raw tokens, emails, or PII into keys/metrics/logs when safer identifiers exist.
- For CDNs/edge caches, cache only public data or responses with well-designed `Vary`, authorization, and invalidation.

A shared hot key might boast a high hit rate, yet leaking another tenant's data is a **security failure**, not an optimization win.

## 19. Observing Every Tier and Tuning Admission

Metrics must go beyond aggregate cache hit rate:

| Metric | Question It Answers |
| --- | --- |
| `l1_hit_rate` by instance/region | How often are keys reused right in the JVM? |
| `l2_hit_rate` **on requests reaching L2** | What share of L1 misses does Redis resolve? |
| `l2_requests_per_second` | Is L1 genuinely cutting Redis network traffic? |
| `source_query_qps` | How much DB load remains after double misses? |
| `payload_serialized_bytes` p50/p95/p99/max | Which values drive network and Redis memory? |
| `estimated_heap_bytes` and GC/heap | Is L1 crowding application memory? |
| `cache_admission_accepted/rejected_total` | How many keys bypass due to size/heat/freshness? |
| `cache_evicted_total` and Redis `evicted_keys` | Are capacity limits dropping hot keys? |
| `cache_expired_total` | Are misses caused by TTL or eviction/invalidation? |
| `hot_key_topK_requests` and bounded topK bytes | Which keys consume disproportionate resources? |
| `refresh_duration`/`refresh_failures` | Are background refreshes adding load without improving freshness? |
| `commit_to_visible_lag` / stale-read sampling | When do updates actually become visible? |
| `version_regression_rejected_total` | Are stale reads/loads attempting to overwrite newer data? |
| `redis_node_cpu/network/latency` | Is a hot shard saturating despite a high hit rate? |
| `cache_failover_bypass_requests` | During Redis outages, is the backend at risk of overload? |

For per-key metrics, **never create labels for every `tenantId`/`productId`**. Use bounded top-K sampling, buckets by value type, and access-controlled logs/traces. Also measure sizes at both levels: serialized bytes for L2 and estimated heap for L1.

### Avoid Drawing Conclusions from One Metric

- **99% L1 hit** does not prove values are the right version.
- **Low Redis memory** does not prove efficiency: requests might all be bypassing straight to the DB.
- **High L2 hits** with a saturated Redis node may indicate one hot key or oversized values.
- **Lower DB QPS** paired with surging memory/GC can still slow down the API.
- **Better API p99** with worsening commit-to-visible lag can break business contracts.

Placement is a **multi-objective trade-off** requiring end-to-end measurement.

## 20. Phased Rollout Process

### Phase A — Classify Data Groups

Identify cache regions such as `productSummary`, `productDetail`, `categoryPage`, `reportMetadata`. For each group:

1. Measure p50/p95/p99 payloads, serialized bytes, and estimated heap.
2. Measure hits/misses, key reuse frequency, and miss cost.
3. Document freshness, invalidation, tenant scope, and sensitivity requirements.
4. Determine instance count, memory budgets, and Redis network capacity.
5. Classify keys as small/hot, medium/reused, large/cold, or uncacheable.

### Phase B — Test Conservative Admission

- Admit **small, hot summaries** to L1/L2.
- Admit **medium details with reuse** to L2 without rushing into L1.
- Bypass **large/cold reports**, or store snapshots outside cache.
- Configure appropriate TTLs and version metadata.
- Enforce `maximumWeight`/memory caps and per-entry size ceilings.

### Phase C — Measure on Representative Traffic

Compare baseline and canary:

| Criterion | Baseline (No L1 or Old Admission) | New Canary Policy |
| --- | --- | --- |
| API p50/p95/p99 | Measured | Measured |
| Redis GET/s, network | Measured | Measured |
| DB QPS and query p99 | Measured | Measured |
| L1/L2 hits and misses by region | Measured | Measured |
| Heap, GC, Redis used memory/evictions | Measured | Measured |
| Version mismatches, stale-read lag | Measured | Measured |
| Admitted/rejected bytes and key counts | Measured | Measured |

**Canaries must not corrupt a shared Redis key with conflicting TTLs/serializers** across builds writing to the same namespace. When changing schemas/serializers, use versioned keys or coordinated rolling deployments to avoid decoding mismatches.

### Phase D — Tune and Rollback

- If Redis GETs drop while GC spikes, lower L1 thresholds or use leaner projections.
- If DB QPS rises from bypassing hot medium/large keys, revisit L2 admission or use snapshots.
- If cache hits stay high while stale lag grows, inspect invalidation/fan-out/TTLs and read replicas.
- If one shard saturates, inspect hot keys, bytes, and key placement before simply adding Redis nodes.
- If Redis memory grows, examine cardinality, eviction, TTLs, and derived keys.
- Set rollback triggers on **latency, source load, capacity, and freshness**—not hit rate alone.

## 21. Multilevel Design Test Matrix

| Scenario | Outcome to Verify |
| --- | --- |
| 4 KiB value, heavily read on same key | Admitted to L1 and L2; noticeably reduces Redis GETs |
| 200 KiB value, rarely repeated on same instance | Stored in L2 only or bypassed; not automatically put in L1 |
| Value exceeds L2 ceiling | Served accurately or via alternate path; never turned into `NOT_FOUND` |
| Two tenants share `productId` | No cross-tenant keys/payloads; every path checks permissions |
| Key grows after adding schema fields | Admission re-evaluated; no heap blowup |
| Caffeine hits after Redis TTL expires | Origin hard deadline is never extended |
| L1 reloads old value from L2 before expiry | Does not reset source `hardExpiresAt` |
| Redis evicts key before TTL | Read path handles L2 miss normally without assuming DB deletion |
| 12 instances retain L1 values | Aggregate memory/GC measured and within budget |
| Writer commits UPDATE and deletes only Redis | L1 policy does not keep stale data past SLO |
| Reader rev 17 fills after invalidation rev 18 | Version guard/floor blocks fill when consistency demands |
| Hot key expires across nodes simultaneously | Single-flight/backpressure limits DB loads |
| Complete Redis outage | Graceful degradation/timeouts and bounded source QPS |
| Reports offloaded to object storage | Metadata cache tracks correct revision; download authorization enforced |
| Read replica lags while cache entry is freshly loaded | Small cache age is never mistaken for latest data |
| Background refresh runs continuously on cold keys | Refresh disabled where cost outweighs benefit |
| Query filters create millions of variants | Key cardinality bounded and cache pollution prevented |
| Spring uses two CacheManagers | Tested for real L1→L2 and promotion; composite never assumed tiered |
| Migrating from Redis-only to L1+L2 | Keys/versions/TTLs/invalidation remain consistent post-rollout |
| Per-ID metric labels | No high-cardinality label explosion |

Build **intentional race conditions** using latches/barriers and controlled cache clocks rather than running only sequential GET tests. Multilevel tests should run across multiple real API instances or an accurate multi-node harness—not just one instance with an in-memory stub.

## 22. Design Exercise: 12-Instance Catalog and Three Data Classes

A catalog API runs with:

```text
12 API instances (JVM)
Caffeine L1: 128 MiB/instance budget
Redis L2: 4 GiB budget for catalog region
PostgreSQL: authoritative source

Total traffic: 8,000 requests/s

Group A - ProductSummary:
  4 KiB/entry serialized
  500 hot products, 6,000 requests/s total
  Source miss latency 25 ms
  Infrequent updates

Group B - ProductDetail:
  120 KiB/entry serialized
  10,000 products, 1,500 requests/s total
  Source miss latency 120 ms
  Some fields change every few minutes

Group C - ExportReport:
  8 MiB/entry
  300 reports, 500 requests/s total
  2 seconds/report to generate at source
  Low per-instance reuse per report

Requirements:
  ProductSummary/Detail require post-UPDATE invalidation
  Displayed data has a business staleness bound
  Final pricing and inventory reservation require authoritative source verification
```

### Questions

1. Which group is the best fit for **L1 + L2**? Base your answer on per-key reuse and size, not just total requests.
2. For Group A, if each JVM caches 500 entries × 4 KiB, roughly how many KiB of payload per instance and across 12 instances (excluding heap overhead)?
3. If Group A achieves a **98% L1 hit rate** on 6,000 req/s, roughly how many Redis GET/s are avoided compared to no L1 (ignoring refreshes)?
4. For Group B, if every JVM kept all 10,000 values × 120 KiB, how many MiB of payload per JVM would that take? Does it fit the 128 MiB budget?
5. Group C has a 2-second miss cost: why might simply skipping caching overload the source? How would you propose snapshots/object storage or pagination?
6. If a ProductDetail loads from Redis L2 right before TTL expiry, how do you avoid extending **hard age** in Caffeine?
7. On UPDATE product rev=18, how should L1 and L2 invalidation work? Why is `DEL` on Redis alone insufficient?
8. If a rev=17 reader arrives late after rev=18 invalidation, what guards prevent a regressive write?
9. Which metrics prove the new policy improves performance without hurting memory/GC or stale lag?
10. If autoscaling grows from 12 to 24 instances, how do L1 copy costs and distributed refresh counts change?

### Calculation Hints

- **Group A:** \(500\times4\text{ KiB}=2{,}000\text{ KiB}\approx1.95\text{ MiB}\) payload/JVM. Across 12 JVMs ≈ **23.44 MiB** payload, before object/metadata overhead.
- With 98% L1 hits on 6,000 req/s, only \(6{,}000\times0.02=120\) GET/s reach Redis via L1 instead of ~6,000 GET/s; nominally saving **5,880 GET/s**.
- **Group B:** \(10{,}000\times120\text{ KiB}=1{,}200{,}000\text{ KiB}\approx1{,}171.88\text{ MiB}\) payload/JVM—**far exceeding** 128 MiB even before overhead. L2 or selective admission fits better than caching everything in L1.
- **Group C:** at 500 req/s with 2 seconds per build, lacking reuse, snapshots, or single-flight can overwhelm the source. Understand **requests/key** and snapshot sharing rather than just aggregate requests.
- **Autoscale:** adding instances lowers per-JVM request rate, yet multiplies local L1 footprints and uncoordinated refresh jobs.

### Tier Data Placement Checklist

- [ ] Measured size distribution **after serialization** and estimated heap, not string character length.
- [ ] Measured per-key access frequency **per instance** and **cluster-wide**.
- [ ] Documented miss cost, reuse frequency, mutation rate, and acceptable staleness.
- [ ] Separate admission thresholds defined for Caffeine L1 and Redis L2.
- [ ] Appropriate `maximumWeight`/memory limits, eviction, TTLs, and per-entry size caps configured.
- [ ] Avoided replicating large blobs across JVMs when projection/streaming/object storage works better.
- [ ] L1 does not extend hard expiration when promoting from L2.
- [ ] Post-commit invalidation covers all relevant tiers and derived keys.
- [ ] Version/fencing present when needed to block stale fills and lagging replica reads.
- [ ] Single-flight/backpressure handles multi-tier misses.
- [ ] Spring Cache tested with a genuine multilevel adapter rather than assuming multiple managers cascade.
- [ ] Metrics track L1/L2 hits, Redis QPS, DB QPS, p95/p99, memory/GC, and freshness.
- [ ] Canary/rollback plan exists alongside periodic re-evaluation as key heat shifts.

## Conclusion

**Data belongs in the cache tier that delivers the highest reuse benefit relative to the memory and operational cost that tier bears.** **Small, locally repeated** values fit Caffeine L1; **medium values reused across instances** fit Redis L2; **large, cold, or specially delivered** datasets should be projected, paginated, stored in snapshots/object storage, or bypassed. Combine **size, frequency, miss cost, copy count, update rate, and freshness SLOs** instead of optimizing for hit rate alone.

Whenever adding cache tiers, preserve **source-validated TTLs, post-commit invalidation, version guards, and authorization**. Use admission, weights, and eviction to bound capacity, single-flight to avoid miss floods, and track **latency, Redis GETs, DB QPS, heap/GC, and freshness** to ensure benefits genuinely outweigh costs.
