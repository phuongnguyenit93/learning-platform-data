# Using Bloom Filters and Understanding False-Positive Limits

> **Chapter:** Stampede Protection  
> **Module:** `DATA_CACHING`

## 1. The Problem: Many Requests Query Non-Existent Data

Suppose a catalog service has one million products, using Redis to cache product details and a database as the authoritative source. Every second the system receives 5,000 lookup requests, 40% of which ask for **non-existent** product IDs. Every Redis lookup misses; if the application forwards every miss to the database, the source may have to process around **2,000 useless checks per second** solely for missing IDs.

This is commonly called **cache penetration**: queries continuously pass through the cache because the requested data is absent from the source, so the cache cannot retain a normal positive entry. By contrast, an **existing hot key** hitting its TTL simultaneously and triggering concurrent loaders is a **cache stampede**. The two issues can happen together, yet they are **not the same**.

A **Bloom filter** is a probabilistic data structure that quickly answers: “Could this key **belong to the set** of valid IDs, or is it **definitely not in the set loaded into the filter**?” With it, the application can drop most queries for non-existent IDs **before touching the database**, at low memory cost.

In exchange, Bloom filters exhibit **false positives**: occasionally reporting “possibly present” for an ID not actually in the set. It stores no payloads, is not a full result cache, and does not automatically prevent concurrent source loads for an existing hot key.

In the **DATA_CACHING** module, we design cache keys, TTLs, eviction, invalidation, stampede protection, and distributed caching with Caffeine, Redis, and Spring Cache to reduce latency/source load while controlling correctness, freshness, and capacity. A Bloom filter is **an additional screening layer**, not a replacement for those mechanisms.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish cache penetration, cache stampede, and hot-key cache breakdown.
2. Explain how a Bloom filter uses a bit array and multiple hash functions to test set membership.
3. Distinguish **false positives** from **false negatives**, and state the conditions required for zero false negatives.
4. Approximate the bit count, hash count, and remaining source load at a target false-positive rate.
5. Design a read path combining Bloom filters, Redis/Caffeine caches, negative caching, single-flight, and rate limits.
6. Handle newly created data, deleted data, unready filters, exceeded capacity, and multi-instance synchronization.
7. Test/monitor real-world effectiveness and detect risks of returning false `404`s due to incomplete filter state.

## 2. Exact Semantics of a Bloom Filter

Suppose the set of IDs inserted into the Bloom filter is:

```text
S = {P01, P02, P03, P04, ...}
```

When checking `P42`, the filter returns one of two answers:

- **Definitely not present (definitely not in the set inserted into the filter):** at least one required bit is still 0; in the standard Bloom model, that ID was never successfully inserted.
- **Possibly present (might belong to the set):** all required bits are 1; the ID may have been inserted, or merely collided with bits set by other IDs.

| Reality vs. **Set Loaded into Filter** | Bloom Returns "No" | Bloom Returns "Maybe" |
| --- | --- | --- |
| Properly inserted ID | **Never occurs** in an intact standard Bloom | True positive |
| Never-inserted ID | True negative | **False positive** |

The **“no false negatives” property holds only when the representative set is fully loaded, bits have not been erroneously cleared/corrupted, and queries use identical key normalization and hash functions**. It does not imply the filter is always synchronized with a live mutating database.

### 2.1. False-Positive Example

Three distinct IDs can set overlapping bits:

```text
Bit array (illustrative example):
Position:  0 1 2 3 4 5 6 7 8 9 10 11
State:     0 1 1 0 1 1 0 1 0 1  1  0

An uninserted ID might hash to positions 1, 5, 9.
All of these bits are 1 because other IDs set them.
→ Bloom returns POSSIBLY_PRESENT even though the ID does not exist.
```

That does **not mean the API must return a fake product**. When Bloom says “maybe,” the application still checks cache and/or database to **verify real existence**. If the database reports absent, return “not found.”

### 2.2. Why Are There No False Negatives in a Standard Filter?

A standard Bloom filter only **flips bits from 0 to 1** on insertion. Once an ID is inserted, all of its bits are 1, and inserting other IDs never flips those bits back to 0. Thus checking an inserted ID cannot return “no” in the standard model.

However, an application **can still produce business-level false negatives** when:

- A product was just committed to the DB but not yet added to the Bloom filter.
- A node uses a stale filter snapshot or restored from a backup missing new IDs.
- The filter was initialized with incomplete data, changed key normalization, or mispartitioned tenants.
- Bits were manually cleared/modified, or a deletion-capable filter mismanaged its counters.
- The filter cache was lost and code treated “missing filter” as “filter returned no.”

These are **synchronization or implementation bugs**, not contradictions of standard Bloom math. For critical APIs, design a safe fallback when the filter is not guaranteed to contain every newly created ID.

## 3. How Does a Bloom Filter Work?

A Bloom filter consists of:

- An **array of `m` bits** initialized to all 0s.
- `k` hash functions (or a scheme deriving multiple hash positions) per key.
- **add** operation: sets the key's `k` bits to 1.
- **mightContain** operation: returns “maybe” only if all `k` bits equal 1.

```mermaid
flowchart TD
    A[Normalized product ID] --> B[Hash functions h1...hk]
    B --> C[Pick k positions in bit array]
    C --> D{Is any bit equal to 0?}
    D -- Yes --> E[Definitely never added to filter]
    D -- No --> F[Possibly added]
    F --> G[Verify via cache / source]
```

Lookup and insertion run in roughly `O(k)` time per key, independent of total inserted element count. However, it incurs **hashing CPU, memory, network hops if hosted on Redis, and filter update costs**; it is not automatically faster than every cache option in every environment.

### 3.1. Filter Keys Must Share Semantics with Source Keys

If multiple tenants, locales, object types, or ID partitions exist, normalize identifiers before hashing:

```text
membershipKey = encode(type, tenantId, canonicalProductId)

Example: ("PRODUCT", "tenant-A", "P42")
```

Use an **unambiguous encoding** between components (such as length-prefixing or a canonical serializer) instead of naive concatenation that can collide. Never strip tenant from the key scope to boost hit rates, as that risks cross-tenant data/permission confusion.

Normalization/encoding rules at **build, add, and query time** must match identically, including casing, Unicode forms, and alternative ID formats. Changing the algorithm without rebuilding causes application-level false negatives.

## 4. False-Positive Rate (FPP) and Sizing Formulas

Let:

- `n`: expected number of **distinct elements to be inserted** into the filter.
- `m`: total bits allocated to the bit array.
- `k`: hash positions checked per key.
- `p`: target false-positive probability for **uninserted** IDs under suitable hashing/distribution assumptions.

Standard approximation after inserting around `n` elements:

```text
p ≈ (1 − exp(−k × n / m)) ^ k

k_opt ≈ (m / n) × ln(2)

m ≈ −n × ln(p) / (ln(2)^2)
```

To size a configuration, compute `m` and round `k` to a reasonable integer; measure empirical FPP on representative workloads. The formula is a probabilistic estimate, **not a hard guarantee of “exactly 1% every day.”**

### 4.1. Example: 1 Million IDs, Target 1% FPP

```text
n = 1,000,000 elements
p = 0.01 (1%)

m ≈ −1,000,000 × ln(0.01) / (ln(2)^2)
  ≈ 9,585,059 bits
  ≈ 1,198,133 bytes ≈ 1.14 MiB (bit array alone)

k_opt ≈ (9.585 bits/element) × 0.693 ≈ 6.64
→ Choose roughly 7 hash positions.
```

Compared to storing one million string IDs in a hash set, the bit array alone is tiny. Yet **1.14 MiB excludes** object metadata, provider structures, Redis/module overhead, replication, allocators, or distribution and management costs.

### 4.2. Adding More Elements Without Growing the Bit Array

Keep `m ≈ 9.59 million bits` and `k = 7`; if **2 million IDs instead of 1 million** are actually inserted, approximate FPP becomes:

```text
p ≈ (1 − exp(−7 × 2,000,000 / 9,585,059)) ^ 7
  ≈ 15.7%  (instead of target 1%)
```

As more bits flip to 1, uninserted IDs collide far more often. **Bad capacity sizing** degrades Bloom filtering, pushing useless lookups to cache/DB and invalidating initial benchmarks.

| Target FPP | Approx Bits/Element | Near-Optimal Hashes | Bit Array for 1M IDs |
| --- | ---: | ---: | ---: |
| 10% | 4.79 | 3–4 | ≈ 0.57 MiB |
| 1% | 9.59 | 7 | ≈ 1.14 MiB |
| 0.1% | 14.38 | 10 | ≈ 1.72 MiB |

These are theoretical estimates; Redis/JVM RAM budgets must reserve overhead and deployment-specific margins.

### 4.3. Is a Lower FPP Always Better?

No. Lowering FPP requires more bits and more hashes, raising memory, CPU, and filter distribution cost across instances. Base the target on **acceptable source load**:

```text
Nonexistent-key QPS passing Bloom
    ≈ Nonexistent-key request QPS × observed FPP
```

This estimates **candidates continuing to cache/source checks**, not always database QPS: negative caches may absorb them, rate limits may reject them, or keys may repeat. For genuinely existing lookups, Bloom normally returns “maybe”; it does not directly cut DB reads for real keys experiencing cache misses.

## 5. Where Should a Bloom Filter Sit on the Read Path?

Simple read path:

```mermaid
flowchart TD
    A[ID lookup request] --> B[Validate format, tenant, access permissions]
    B --> C{Filter ready and fresh enough per policy?}
    C -- No / unsure --> D[Controlled fallback path]
    C -- Yes --> E{Bloom mightContain?}
    E -- Definitely no --> F[Return not found per contract]
    E -- Maybe --> G{Result cache hit?}
    G -- Hit --> H[Return result if scope and freshness valid]
    G -- Miss --> I[Single-flight + loader limits]
    I --> J[Read authoritative source]
    J --> K{Source has data?}
    K -- Yes --> L[Write cache per TTL/version; return data]
    K -- No --> M[Negative cache with TTL if appropriate]
    D --> G
```

The **Bloom negative → not found** shortcut is safe only if the application can prove the filter represents the full valid ID set at decision time, or the contract tolerates bounded update lag. When uncertain, a newly created ID may get a false `404`.

### 5.1. Do Not Let Bloom Filters Bypass Authorization

If a product ID exists yet the caller lacks permission, a Bloom “maybe” **is not proof of authorization**. Enforce authorization along the read path per policy; for private resources, returning `404` vs. `403` or differing response latencies can leak ID existence if designed carelessly.

Validate/normalize tenant, role, key, and existence-hiding rules **before relying on** Bloom results as response signals; never use a Bloom filter as an authorization layer.

### 5.2. Bloom Positive Does Not Prove the Object Exists

`mightContain(id) = true` only means **keep checking**. The record may have been deleted, never existed, or collided on bits. Returning HTTP 200 directly from a Bloom positive is a severe bug.

### 5.3. Bloom Negative Does Not Replace Cache Invalidation

Bloom allows skipping lookups definitely absent from the set, yet **never updates payloads in Redis or Caffeine** when prices, permissions, or stock change. Real entries still require TTLs, invalidation, `sourceVersion`, and endpoint consistency rules.

## 6. Distinguishing Cache Penetration from Cache Stampede

| Scenario | Cause | Is Bloom Filter Useful? | Complementary Mechanisms |
| --- | --- | --- | --- |
| Thousands of random non-existent IDs | Cache always misses; DB must check existence | **Very useful** if filter is complete and FPP fits | Rate limits, negative caching, validation |
| One real hot ID just expired TTL | Many concurrent requests miss and hit DB | **Hardly helps directly** since real IDs always test positive | Single-flight, refresh-ahead, TTL jitter |
| Non-existent ID hitting Bloom **false positive** repeatedly | Bloom lets it pass; requests keep missing | Cannot block this ID alone | Negative caching + single-flight + rate limits |
| 100,000 real keys cold after deploy | Many distinct keys miss cache | Does not help since real IDs test positive | Warm-up, loader bulkheads, source QPS limits |
| Redis outage sends all requests to DB | Cache unavailable | Can screen out non-existent IDs **if standalone filter stays up** | Circuit breakers, fallback budgets |
| DB just inserted new ID before filter updated | Operational false negative vs. source state | **Risks falsely blocking real data** | Sync updates, version watermarks, fallbacks |

Although this lesson sits in **Stampede Protection**, be precise: Bloom filters primarily fight **cache penetration**, a source of wasted load. They are **not a complete solution for cache stampedes**. Real architectures layer defenses across distinct load sources.

## 7. Combining Bloom, Negative Caching, and Single-Flight

Three mechanisms solve three distinct problems:

1. **Bloom filter:** quickly blocks most never-inserted IDs; false-positive probability lets a few pass.
2. **Negative caching:** caches **source-confirmed** “not found” with a short TTL; handles repeated queries for missing IDs, including Bloom false positives.
3. **Single-flight:** on cache misses for the same key, coalesces concurrent requests into one load within supported scope; prevents stampedes.

```text
Non-existent ID that triggers a Bloom false positive:

Call 1 → Bloom positive → negative cache miss
       → single-flight → DB confirms absent → cache NOT_FOUND
Call 2 → Bloom positive → negative cache hit → return not found
Call 3 → Bloom positive → negative cache hit → return not found
```

With Bloom alone and no negative cache, a **false-positive hot key** still hits the source continuously. Conversely, negative caching alone for unrepeated random IDs burns keys/metadata without cutting initial DB hits; Bloom handles that workload well.

### 7.1. Negative Caching Also Carries Freshness Risk

If a previously absent ID is created, an unexpired `NOT_FOUND` entry can keep returning 404 until expiry. Invalidate negative caches **after creating data**, or use short TTLs / version-based read-your-writes when required by business rules.

Never cache `500` errors, timeouts, or permission failures as proof of “non-existent.” When data is deleted and old loaders must not resurrect it, **versioned tombstones** are a separate mechanism, not identical to unversioned negative caches.

### 7.2. Single-Flight Has Scope Limits

Caffeine `LoadingCache.get` coalesces loads **for the same key within one cache instance/JVM**. Across four JVMs, four loaders can still run for one ID. Ordinary Redis `GET` and `SET` do not automatically coalesce database loads across instances. If hot keys overload the source, evaluate distributed coordination adapters, leased locks, double-checks, and concurrency caps.

Distributed locks **do not guarantee correctness** after lease expiry: an old worker can write late. Across source updates/deletions, apply proper versions/fencing/tombstones. Bloom filters replace none of these.

## 8. Calculating Source Load Before and After Adding Bloom

Return to the 5,000 RPS API example:

- 60% query existing IDs: **3,000 RPS**.
- 40% query non-existent IDs: **2,000 RPS**.
- Bloom holds all existing IDs, with a **1%** target FPP on absent IDs.

Assume for simplicity: no negative cache, every missing-ID request passing Bloom hits the DB once; ignoring rate limits, retries, and concurrency.

```text
Without Bloom:
  Source QPS confirming missing IDs ≈ 2,000

With Bloom, observed FPP near 1%:
  Source QPS for missing IDs passing Bloom ≈ 2,000 × 0.01
                                            ≈ 20

Avoided source checks (estimate):
  2,000 − 20 = 1,980 QPS
```

**Do not claim total DB QPS drops to 20.** The 3,000 RPS for real IDs still causes cache misses, source loads, and refreshes. If real-ID cache hit rate is 90%, the source still receives roughly:

```text
Origin QPS for real IDs ≈ 3,000 × (1 − 0.90) = 300
Estimated total QPS     ≈ 300 + 20 = 320
```

This is an average-case model assuming one source call per miss. Stampedes, retries, background refreshes, and negative cache hits alter real numbers. Measure **origin QPS on the database**, not just Bloom positive counts.

### 8.1. When FPP Rises Due to Exceeded Capacity

If actual FPP climbs from 1% to ~15.7% after inserting double the planned IDs into a fixed filter, missing-ID QPS passing Bloom rises from ~**20 to 314**. That does not corrupt data directly, yet erodes load protection and can cause outages under heavy traffic.

Thus setting `expectedInsertions`, enabling expansion, or rebuilding filters is not just memory tuning; it is part of **origin QPS budgeting**.

## 9. RedisBloom: Using a Centralized Filter

Redis can provide Bloom filters via **RedisBloom** (a module/feature in Redis Stack or environments with the extension installed). `BF.*` commands **are not built into every Redis server**; verify server version and installed modules before using them.

### 9.1. Lab Command Example

```redis
BF.RESERVE lesson:product:bf 0.01 1000000
BF.ADD lesson:product:bf "tenant-A:P42"
BF.ADD lesson:product:bf "tenant-A:P43"
BF.EXISTS lesson:product:bf "tenant-A:P42"
BF.EXISTS lesson:product:bf "tenant-A:P99"
BF.INFO lesson:product:bf
```

Where:

- `BF.RESERVE key error_rate capacity` creates a filter with target FPP and expected elements.
- `BF.ADD` inserts a membership key.
- `BF.EXISTS` returns `1` when **possibly present** and `0` when **not in the inserted set**, per filter semantics.
- `BF.INFO` reports configuration/state; exact fields vary by version.

For example, `P99` is **not guaranteed** to return 0: it can hit a false positive. Never treat `1` as proof of existence in the DB.

### 9.2. Notes on Scalable Bloom Filters

Some RedisBloom configurations support scaling via chained sub-filters as capacity fills. Know the **initial capacity, expansion factor, and target error rate** settings: scaling increases resource usage and lookup checks, while error/performance policies depend on module and version.

Never assume `BF.RESERVE` preserves FPP across unlimited expansions without testing. With non-scaling or maxed-out configs, adds can error; the application **must never ignore add errors while still treating Bloom negative reads as authoritative**.

### 9.3. When Redis Errors, Bloom Must Return an UNKNOWN State

If Redis is unreachable, the Bloom key was lost/evicted, or the server has not finished restoring the filter, never treat that as “ID absent.” Application interfaces should expose three outcomes:

```text
Membership = DEFINITELY_ABSENT | MAYBE_PRESENT | UNKNOWN
```

On `UNKNOWN`, switch to a **budgeted fallback**: check other caches, read the source with timeouts, rate limits, bulkheads, or return an appropriate error per contract. Never turn a Bloom timeout into `404` because timeouts prove nothing about absence.

## 10. Java Example: Local Bloom Filter as a Screening Gate

A local Bloom filter can live inside the JVM, e.g., via Guava. Illustrative snippet (requires Guava dependency, imports, and a real data source):

```java
import com.google.common.hash.BloomFilter;
import com.google.common.hash.Funnels;
import java.nio.charset.StandardCharsets;

BloomFilter<CharSequence> productIds = BloomFilter.create(
    Funnels.stringFunnel(StandardCharsets.UTF_8),
    1_000_000L,
    0.01
);

// Add only IDs confirmed valid at the snapshot/epoch being built.
productIds.put("tenant-A:P42");
productIds.put("tenant-A:P43");

boolean maybeExists = productIds.mightContain("tenant-A:P42");
// true: still need cache/DB to fetch payload and verify version.
```

With an in-JVM filter:

- Lookups avoid Redis network hops; in return, every instance keeps its own bit array copy.
- Adding a new product on instance A **does not automatically update** Bloom on instances B, C, and D.
- Swapping snapshots requires a **complete build, event catch-up, and epoch cutover**; never swap in an incomplete filter.
- A local filter recovering after restart may be incomplete; treat it as `UNKNOWN`/unready until built.
- Bloom holds no payloads; Caffeine or Redis caches are still needed for real results.

### 10.1. Pseudocode Combining Bloom, Cache, and Loader

```text
getProduct(request, productId):
    scope = authorizeAndNormalize(request, productId)
    membership = bloom.check(scope.membershipKey)

    if membership == DEFINITELY_ABSENT
       and bloom.isCompleteForRequiredVersion(scope):
        return NOT_FOUND

    # MAYBE_PRESENT or UNKNOWN / snapshot not fresh enough:
    cached = resultCache.get(scope.cacheKey)
    if cached is acceptable under freshness/authorization contract:
        return cached

    return singleFlightLoad(scope.cacheKey, deadline, () -> {
        result = authoritativeSource.read(scope)
        if result == NOT_FOUND:
            negativeCache.put(scope.cacheKey, NOT_FOUND, shortTtl)
            return NOT_FOUND

        outcome = resultCache.putWithVersionGuard(
            scope.cacheKey, result, suitableTtl
        )
        if outcome == REJECTED_STALE_VERSION:
            # Loader may have read a lagging replica while source changed.
            # Never return stale result once guard rejects it.
            return readCurrentOrFailByConsistencyContract(scope)
        return result
    })
```

Names like `isCompleteForRequiredVersion`, `singleFlightLoad`, `putWithVersionGuard`, and `readCurrentOrFailByConsistencyContract` are **illustrative design APIs**, not built-in Guava, Redis, or Spring Cache methods. The core rule is **never trusting a Bloom negative from an insufficiently fresh snapshot as conclusive proof about the live DB**, and never returning stale data when a version guard rejects it.

## 11. Updating Bloom When Data Mutates

### 11.1. Creation: The Riskiest Window

Suppose at `t0`, Bloom lacks ID `P42`. At `t1`, the app commits a new record in the DB; at `t2`, a client reads `P42`; at `t3`, a worker finally receives the event and adds `P42` to Bloom.

```text
t0   Bloom: P42 = absent
t1   DB: INSERT P42 committed successfully
t2   GET P42 → Bloom negative → false 404 if Bloom is treated as authoritative
t3   Worker: BF.ADD P42
```

Mathematically, Bloom has zero false negatives for the **inserted ID set**, yet at `t2` it **has not inserted P42 yet**. From the live DB's perspective, the filter produced an **operational false negative**.

Handling options:

1. **Update before publishing creation:** add the ID to Bloom before the record becomes visible. If the DB transaction later rolls back, Bloom retains a **harmless extra false positive** (extra check load, zero false 404s). Evaluate cost and rollback/retention needs; there is no automatic cross-transaction between DB and Redis.
2. **Sync via outbox:** write the creation event in the same DB transaction and propagate to Bloom. Acknowledge the lag window; endpoints requiring immediate reads must **bypass the filter or check versions** during that window.
3. **Snapshot + watermarked change feed:** trust a filter snapshot only up to a known watermark, apply post-snapshot changes, and fail open on requests requiring newer state.
4. **Special post-create read path:** clients carry a token/version from creation and read the authoritative source if Bloom has not caught up.

You cannot simultaneously run an async-only filter update **and** guarantee “zero false 404s on every GET right after commit” without extra read-path protection.

### 11.2. Deletion: Standard Bloom Does Not Support Per-Key Deletion

In a standard Bloom filter, each bit can be shared by many IDs. Clearing `P42`'s bits could accidentally zero a bit needed by `P43`, causing a **false negative** for `P43`. Therefore, **never clear bits manually** when a product is deleted.

Reasonable options:

- Leave deleted IDs in Bloom: checks return “maybe,” cache/DB confirms deletion, and API returns 404. This is a **stale positive**, never resurrecting deleted objects.
- Rebuild the filter from live IDs per snapshot/epoch, catching up changes occurring during the build.
- Use a **counting Bloom filter** or deletion-capable structure if truly needed, provided counters and concurrency are verified. It uses more memory and can cause false negatives on bad decrements or overflow/underflow.

**Note:** a Bloom “positive” for a deleted ID is not data returned to clients; it merely sends the check to the verification tier. To stop old loaders/events from resurrecting deleted records in cache, use **versioned tombstones**, invalidation, and `sourceVersion` guards—not Bloom alone.

### 11.3. New Snapshots: Never Cut Over Half-Loaded

Epoch-based filter replacement flow:

```mermaid
flowchart TD
    A[Snapshot at version watermark W] --> B[Build new Bloom from ID set]
    B --> C[Consume changes after W in proper order]
    C --> D{Caught up to required watermark?}
    D -- No --> E[Keep catching up; new filter must not conclude absent yet]
    E --> D
    D -- Yes --> F[Atomic cutover of epoch / snapshot pointer]
    F --> G[Monitor lag and keep fallback path for newer mutations]
```

Across multiple instances, nodes may run different epochs briefly. Unless an epoch is proven to cover all queryable IDs, route uncertain requests to source verification rather than guessing all filters are synced.

### 11.4. Multi-Tier Caches and Update Pipelines

With Caffeine L1 and Redis L2, never assume updating RedisBloom automatically invalidates L1. These are **two separate state groups**:

- **Membership filter:** whether an ID might exist in the source.
- **Result cache:** payload/version currently served for that ID.

After INSERT/DELETE/UPDATE, handlers must satisfy each group's consistency contract. Reads can hit stale L1 **before** ever reaching RedisBloom; placing Bloom at L2 cannot protect a local cache serving stale payloads.

## 12. Integrating Spring Cache Without Mixing Responsibilities

Spring Cache `@Cacheable` caches method results; it does not build or maintain Bloom filters:

```java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "products", key = "#id", sync = true)
    public ProductView load(String id) {
        return repository.loadView(id);
    }
}
```

This is a Spring Cache method example; it requires `@EnableCaching` and a configured `CacheManager`. `sync = true` requests provider-level per-key synchronization **when supported** and usually applies per provider scope, **not distributed single-flight across all JVMs by default**.

To integrate Bloom, place membership checks in a **facade/adapter in front of the cacheable service**, ensuring:

- Inputs are normalized and permission scopes checked.
- Bloom `UNKNOWN` or lagging snapshots never become 404s.
- Both data loading and negative caching retain timeouts, TTLs, invalidation, and duplicate-load protection.
- Proxy-mode `@Cacheable` normally does not intercept same-bean self-invocation; test the actual execution path.
- Caffeine/Redis `CacheManager` governs TTL, eviction, and loader behavior; annotations never conjure RedisBloom automatically.

## 13. Safety Policies When Filters Fail, Lose Data, or Are Attacked

| Scenario | Dangerous Behavior | Recommended Design |
| --- | --- | --- |
| RedisBloom unavailable | Every error treated as “does not exist” | Return `UNKNOWN`; bounded fallback or contract error |
| RedisBloom key deleted / cold restart | Empty Bloom returns absent for all IDs | Never mark ready until rebuild/catch-up finishes |
| Outbox/event adds new IDs slowly | GET right after create gets false 404 | Bypass filter via min-version or ensure sync update |
| High FPP from exceeded capacity | Many non-existent IDs pass; source spikes | Measure FPP, rebuild/expand, rate limit, and negative cache |
| Attacker probes false-positive keys | Specific absent IDs slip past filter repeatedly | Rate limit per client/scope; negative cache; monitor hot unknowns |
| Redis cache also failing | Unbounded direct DB fallback | Circuit breakers, bulkheads, timeouts, and origin QPS budget |
| Manual bit clearing on standard filter | Existing IDs falsely return absent | Never clear bits; rebuild or use verified deletion structure |
| Filter “positive” treated as authenticated | Cross-tenant data leak | Independent authorization; properly partitioned keys |

**Fail-safe mindset:** an insufficiently fresh filter must be treated as **lacking authority to conclude absence**. Source fallbacks must still be bounded so a filter outage never triggers a database outage. For endpoints requiring strict accuracy, return a contracted error if the authoritative source is unreachable rather than fabricating 404s.

## 14. Observing Bloom Effectiveness and Correctness

Redis hit rate alone cannot evaluate Bloom. Measure:

| Group | Metrics | Interpretation |
| --- | --- | --- |
| Bloom outcomes | `definitelyAbsent`, `maybePresent`, `unknown` | How many requests were screened vs. sent for verification |
| False positives | `bloomPositiveAndSourceNotFound` on verified samples | Estimates observed FPP **on IDs absent from the reference snapshot** |
| Operational false negatives | Real source ID returned absent by filter | Critical sync/build/normalization bug; must alert |
| Filter capacity | Elements added, configured capacity, bit utilization, memory | Evaluates rising FPP risk and rebuild/expansion needs |
| Filter synchronization | Snapshot epoch, event lag, watermark, build status | Is the filter fresh enough to issue 404 decisions? |
| Cache and source | Redis/Caffeine hits/misses, negative-cache hits, origin QPS | Measures actual DB calls avoided |
| Stampede | Loader concurrency, waiters, repeated loads per key | Bloom does not replace single-flight; detect stampedes |
| SLOs | API p50/p95/p99, error rate, stale responses/versions | End-to-end effectiveness and correctness |
| Resources | Bloom memory, Redis RSS, hashing CPU, network, JVM heap/GC | Balances FPP against resource cost |

### 14.1. Sampling FPP Accurately

FPP is the probability Bloom returns positive **for an uninserted key**. Measure using a sample of IDs **verified absent in the corresponding source snapshot**, checking what fraction returns `maybePresent`. Never divide:

```text
positive Bloom requests / all requests
```

and call it FPP, since most positives may be real existing IDs. Nor can you just look at **API 404 rate**, because Bloom already blocked some before the DB and 404s can also stem from permissions or sync lag.

Testing 100,000 IDs genuinely absent from the set at a 1% target FPP yields ~1,000 expected false positives, **not a guarantee of exactly 1,000**. Account for statistical variance and test against realistic/adversarial ID distributions.

### 14.2. Controlling Metric Cardinality

Never attach arbitrary IDs, users, or tenants as Prometheus labels: cardinality explodes into millions of series and leaks data. Use namespace, type, epoch, and outcome; inspect details via controlled sampling/tracing with sensitive values masked.

## 15. Integration Practice Lab

### 15.1. Context and Goals

Build a product lookup service with:

- Test database containing **100,000 valid IDs**.
- Redis as result cache, optionally RedisBloom or local Guava filter.
- One traffic stream generating **non-existent** IDs, one stream hitting an existing hot ID, and one stream inserting new products.
- Initial target FPP **1%**, 60-second result TTL, and short negative-cache TTL per test needs.

These values are **illustrative learning settings**, not universal standards.

### 15.2. Experiment Steps

1. Run **baseline without Bloom**, generating random non-existent IDs; measure origin QPS, p95/p99, and errors.
2. Build Bloom from **the complete existing ID set at a defined snapshot**; verify READY state and epoch.
3. Re-run the same workload: measure `bloomDefinitelyAbsent`, observed FPP, and origin QPS. Confirm zero real IDs in the snapshot test absent.
4. Enable short-TTL negative caching; repeatedly query a **false-positive ID** to observe source QPS drop.
5. Fire 100 concurrent requests at an existing **hot ID** upon cache expiry; confirm Bloom does not cut loads on its own, then enable single-flight and compare.
6. Insert IDs past target capacity; measure FPP, memory, and per-lookup latency.
7. Create a new product and **deliberately delay the Bloom add**; observe false-404 risk and test min-version/epoch fallback.
8. Delete a product; leave Bloom positive and confirm the API still returns not found from source/cache without resurrecting stale payloads.
9. Kill RedisBloom or delete **only the test filter**; the app must return `UNKNOWN`/fallback rather than mass 404s.
10. With multiple JVMs, keep two instances on different filter epochs to verify read-path consistency and replay/catch-up.

### 15.3. Minimum Test Matrix

| Test | Expectation |
| --- | --- |
| ID inserted in Bloom | `mightContain = true` in an intact filter |
| Uninserted ID | Mostly negative; an acceptable fraction tests false positive |
| Bloom positive, absent in DB | API still returns not found; never fabricates payload |
| Bloom negative, newly in DB before filter sync | Never returns false 404 if read-after-write required; fallback works |
| Inserted past capacity | FPP rises or filter expands per implementation; measured and handled |
| Two tenants sharing same product ID | Never conflates permissions or membership keys across tenants |
| Hot-key cache expires | Bloom stays positive; single-flight/bulkheads handle the stampede |
| Bloom outage | Errors never treated as negative; origin QPS stays bounded |
| Reloading from stale snapshot | Remains unready or restricted to permitted epochs |
| Deleted product | Bloom may stay positive; source/version/tombstone blocks old payloads |
| Unexpired negative cache after create | Invalidated or bypassed via read-your-writes appropriately |
| 100,000 verified non-existent keys | Observed FPP approximates target within experimental variance |

## 16. Common Mistakes

**Mistake 1: “Bloom positive means the database definitely has the ID.”** Bloom means **maybe**; false positives must be verified via cache/source.

**Mistake 2: “Bloom has zero false negatives, so returning 404 on filter negative is always safe.”** That holds only for the loaded set. A newly INSERTed DB row not yet in Bloom causes false 404s.

**Mistake 3: “Bloom filters solve all cache stampedes.”** They primarily reduce cache penetration from absent IDs; real hot keys still need single-flight, TTL jitter, refreshes, or loader caps.

**Mistake 4: “1% FPP means 1% of all requests fail.”** FPP applies to non-member IDs, and the API still verifies them, so it is not a wrong-response rate.

**Mistake 5: “Setting 1M capacity but adding 2M IDs hurts nothing.”** FPP climbs sharply on a fixed filter, driving up source load.

**Mistake 6: “When deleting a product, just clear its bits.”** Bits may be shared with other IDs, creating false negatives.

**Mistake 7: “Updating RedisBloom automatically updates all Caffeine L1 caches.”** Filter membership and result caches are separate states; JVM L1s can still serve stale payloads.

**Mistake 8: “Filter timeout means the ID definitely does not exist.”** Connection errors are `UNKNOWN`, requiring safe fallbacks or contracted errors.

**Mistake 9: “Negative caches can hold 404 forever.”** IDs can be newly created; use TTLs/invalidation or version guards.

**Mistake 10: “0% false positives is the default goal.”** Bloom trades FPP against bits, hash cost, and memory. If 100% exact membership is mandatory, pick an exact verification structure.

## 17. Self-Check Questions

**Q1.** Bloom returns positive for `P99`, yet the DB lacks that product. What should the system return, and what phenomenon is this?

*Hint:* Return not found per contract. Bloom positive is a **false positive** if P99 was never added; never return a fake product.

**Q2.** Why can a standard Bloom have zero mathematical false negatives while the API still returns false 404s right after creating a product?

*Hint:* DB and Bloom do not update atomically; snapshots/workers may not have inserted the newly committed ID yet.

**Q3.** Roughly how many bits and hashes does a filter sized for 1 million IDs at 1% FPP use?

*Hint:* Around 9.59 million bits (~1.14 MiB bit array) and 7 hash positions per optimal formulas.

**Q4.** If elements double while keeping a fixed filter, what happens to FPP?

*Hint:* It climbs because more bits are 1; in the lesson's example, from ~1% up to ~15.7%.

**Q5.** An existing hot key `P42` just expired its TTL and 200 requests miss together. Does Bloom ensure only one request hits the DB?

*Hint:* No. Because P42 exists, Bloom tests positive; you need single-flight/request coalescing.

**Q6.** A non-existent ID hits a Bloom false positive and is queried 1,000 times repeatedly. What prevents 1,000 DB calls?

*Hint:* TTL-bounded negative caching after the source confirms absence, combined with single-flight and load limits.

**Q7.** Why must you never clear an ID's bits directly from a standard Bloom filter?

*Hint:* Bits are shared by other elements; clearing bits can cause false negatives for IDs still in the set.

**Q8.** RedisBloom is unreachable and the app gets timeouts. Should it return 404 for every ID to protect the DB?

*Hint:* No. Timeouts do not prove absence; return `UNKNOWN` and apply budgeted fallbacks or defined errors.

**Q9.** At 5,000 RPS with 40% non-existent IDs, 1% Bloom FPP, and all false positives hitting the DB, how much non-existent QPS reaches the DB in the simple model?

*Hint:* `5,000 × 0.40 × 0.01 = 20 QPS`, excluding misses on real IDs.

**Q10.** Why is `Bloom positive / total requests` not the false-positive rate?

*Hint:* The denominator of FPP must be non-member IDs; many positives come from real keys actually inserted.

## Key Takeaway

A **Bloom filter** is a memory-efficient membership gate that blocks most queries for **IDs absent from the loaded set**. It can produce **false positives**: a positive only means *possibly present*, and actual existence must be confirmed via cache/source. Standard Blooms have no false negatives for an intact, fully loaded set; **improper DB–filter synchronization can still cause false 404s for newly created IDs**.

In **DATA_CACHING**, size bit arrays and hash counts for target **FPP and origin QPS**, monitor capacity/epochs, and handle INSERTs, DELETEs, and filter outages safely; pair with **negative caching** for repeated non-existent IDs and **single-flight, bulkheads, and TTL/invalidation** for cache misses. Bloom filters defend against **cache penetration**, not **cache stampedes on real hot keys**. Measure **observed FPP, operational false negatives, p95/p99, source load, freshness, and memory cost** before concluding the system is protected.
