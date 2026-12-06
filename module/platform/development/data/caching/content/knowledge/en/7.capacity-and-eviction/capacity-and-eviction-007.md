# Admission Policies and Preventing Cache Pollution

## Learning Objectives

After this lesson, you can:

- Distinguish **cache admission policies** from **cache eviction policies**, TTL, and invalidation.
- Explain why caching every read result can reduce hit ratio, increase latency, and add load to the data source.
- Identify **cache pollution** caused by single-read accesses, sequential scans, high-cardinality queries, large values, negative caching, and noisy tenants.
- Propose admission rules based on reusability, source load cost, entry size, access frequency, and staleness risk.
- Design Caffeine, Redis, and Spring Cache setups with appropriate bounds, TTLs, admission, and observability.
- Test caches using workloads with hot keys, cold keys, scans, and shifting access distributions; read metrics to tune policies.

## 1. The Problem: Not Every Read Result Is Worth Keeping

The goal of a **DATA_CACHING** system is to lower latency and reduce data source accesses while maintaining correctness, freshness, and suitable capacity. A simple approach is: on every cache miss, query the database and store the result in cache. This works for repeatedly read data, yet becomes costly if the application receives many **non-repeating** requests.

Suppose a cache holds 100,000 entries. Most live traffic reads 80,000 popular products. An export job or crawler suddenly scans 300,000 other products sequentially, reading each only once. If every miss is cached and the policy only keeps recently accessed items:

1. Scanned products progressively consume cache capacity.
2. Many previously hot entries are pushed out despite still having high read demand.
3. When users resume viewing popular products, the system hits the database again.
4. Cache hit ratio falls while database QPS and p95/p99 latency can climb; newly cached scan entries see little reuse.

This is a form of **cache pollution**: the dataset held in cache no longer reflects the subset delivering the greatest value for upcoming reads.

```mermaid
flowchart LR
    A[Read request] --> B{Cache hit?}
    B -->|Yes| H[Return cached value]
    B -->|No| C[Read authoritative source]
    C --> D{Meets admission criteria?}
    D -->|No| E[Return data without caching]
    D -->|Yes| F[Submit candidate to cache]
    F --> G{Capacity / eviction policy}
    G -->|Keep candidate| J[Entry available for reuse]
    G -->|Reject or evict another entry| K[Stay within retention budget]
    E --> Z[Return result to client]
    J --> Z
    K --> Z
```

Note: **not caching** does not mean returning an error. Data is still returned normally from the source; the system simply avoids keeping a copy for subsequent requests.

## 2. Admission, Eviction, Expiration, and Invalidation Are Four Distinct Decisions

| Mechanism | Question It Answers | Example |
| --- | --- | --- |
| **Admission** | Is the newly loaded result worth taking cache space? | Skipping one-off searches, oversized values, or keys with very low reuse probability |
| **Eviction** | When the budget is full, which entry should be removed? | Preferring frequently read keys over a key that just appeared |
| **Expiration (TTL)** | Is the entry still valid in time per cache policy? | Expiring 5 minutes after a successful write |
| **Invalidation** | Authoritative source changed: which copy must be deleted/refreshed? | Pricing updates a price; delete related price keys after commit |

**Admission decides whether to accept a candidate; eviction decides which entry to sacrifice when keeping a candidate.** A system can use both. With eviction alone ("drop when full"), a stream of cold keys can still compete with and displace hot keys.

TTL limits an entry's lifetime, not how many distinct keys arrive within that TTL window. Invalidation protects freshness on source changes; it does not protect capacity when requests generate too many keys. Likewise, good admission does not ensure data remains accurate: a retained hot key's copy must still be invalidated when the source updates.

### Three Decision Layers on a Cache Miss

A load path can be split into:

1. **Business layer:** is this result allowed to be cached, does it depend on tenant/permissions, and is staleness permitted?
2. **Application budget layer:** does the value exceed byte limits, is the list too long, is the query likely to repeat, or is the namespace/tenant over quota?
3. **Provider layer:** when space is needed, the cache applies entry retention/removal algorithms and TTL, such as Caffeine or Redis.

Do not rely on eviction algorithms to replace the first two layers: even though Redis or Caffeine can evict entries when full, the application remains responsible for avoiding bad keys, caching sensitive secrets improperly, or pushing massive responses into cache.

## 3. Common Sources of Cache Pollution

| Pollution Pattern | Situation | Why It Hurts | Mitigation |
| --- | --- | --- | --- |
| **One-hit wonder** | A key is queried once and never read again | Costs one write and RAM slice with zero future hits | Reuse-based admission; consider not admitting on first sight |
| **Scan pollution** | A job sequentially scans 500,000 records | Newly touched keys push hot keys out of cache | Isolate scan workloads, cache bypass, scan-resistant policies |
| **Cardinality explosion** | Search queries have unbounded filters, sorts, pages, or requestIds | Creates countless distinct keys for rarely repeated content | Canonicalize keys, bound combinations, quotas, and admission |
| **Oversized value** | Caching whole export files or 30 MiB result pages | One entry consumes huge RAM/network, evicting many small entries | Per-entry byte cap, projections, or cache small results only |
| **Unbounded negative cache** | Bots probe non-existent IDs continuously | Millions of `NOT_FOUND` keys never queried again | Short TTLs, negative key caps, rate limiting, input filtering |
| **Noisy neighbor** | One tenant sends many unique queries | Crowds out shared cache budget | Logical quotas, per-tenant admission, separate caches when needed |
| **Unselective prefetch** | Warming all products even though users view 1% | Low-value data displaces the real working set | Warm only high-demand predicted keys with strict bounds |
| **Uncanonicalized keys** | Same filters in different parameter order | Multiple keys store identical content | Canonicalize parameters that affect output |

**Cache pollution** in this lesson refers to degraded capacity efficiency from admitting low-utility copies. It must be distinguished from **cache poisoning** in security, where an attacker causes a cache to serve incorrect or malicious content. Systems still need input validation, authorization, and tenant isolation to guard against both risks.

## 4. An Entry's Value Is More Than Access Frequency

A key is worth keeping when it is likely to be re-read, saves substantial source cost, and fits the budget. Factors to weigh:

- **Recency:** was the key read recently?
- **Frequency:** how many times was the key read repeatedly in the observation window?
- **Cost to recompute:** how much latency, CPU, or database work does each miss incur?
- **Value size:** how many bytes does the entry consume in RAM and over the network?
- **Freshness constraint:** does the data change rapidly, requiring heavy invalidation?
- **Tenant/workload priority:** does the key belong to a critical API or a background export task?

An intuitive framing is:

\[
\text{Expected Benefit} \approx
\text{expected future hits}
\times \text{cost saved per hit}
\]

Meanwhile, retention cost covers RAM over time, cache reads/writes, serialization, CPU, and invalidation overhead. This is a **mental model**, not an exact formula every provider automatically optimizes. Future hits are unknown upfront; admission algorithms must estimate them from access patterns or business rules.

### Example Comparing Two Candidates

Suppose there are two values:

| Characteristic | A: Product summary | B: Custom report |
| --- | ---: | ---: |
| Estimated entry size | 2 KiB | 1 MiB |
| Expected repeat accesses while retained | 100 | 1 |
| Source read time per call | 10 ms | 100 ms |
| Total source time potentially saved (illustrative) | ~1,000 ms | ~100 ms |

B occupies roughly the memory of 512 entries of type A while offering lower expected savings. An admission policy considering **cost per byte** would favor A. However, if B were extremely expensive to compute and re-read by many users, the choice could reverse. Set limits using your own workload metrics.

Never confuse "expensive to read again" with "should cache everything": a response with unshareable personal data or strong consistency requirements may be **ineligible for caching**, regardless of computation cost.

## 5. LRU, LFU, and Scan-Resistance Mechanisms

### 5.1. LRU: Prioritizing Recency

**Least Recently Used (LRU)** evicts the least recently accessed key when space is needed. LRU works well if recently accessed items are likely to be read again soon.

Weakness: a scan over many unique keys turns them into "recently accessed" entries, potentially pushing out hot keys that merely went momentarily unread. In a 100,000-entry cache, scanning more than 100,000 distinct new keys can replace most old entries under **pure LRU** if all keys are admitted.

### 5.2. LFU: Prioritizing Frequency

**Least Frequently Used (LFU)** favors keeping keys accessed many times. A key appearing once generally has lower frequency than a hot key, so LFU often resists scans better than LRU.

Yet LFU has its own trade-off: once-famous keys can linger too long after trends shift unless **aging/decay** gradually reduces past weight. Real LFU implementations typically use approximate counters and/or aging, rather than unbounded exact tables.

### 5.3. TinyLFU and Window TinyLFU

**TinyLFU** estimates frequencies using compact structures to decide whether a new candidate deserves to replace an existing entry. **Window TinyLFU (W-TinyLFU)** pairs a window giving new entries a chance for repeat accesses with frequency-based admission into the main space.

A simplified view:

```text
New request
    |
    v
Recent admission area (window)
    |
    v
Candidate seeks entry to main space
    |
    v
Compare estimated frequency against eviction candidate
    |
    +--> Candidate more useful: admit, evict victim
    |
    +--> Candidate less useful: reject candidate, keep victim
```

This design helps caches adapt when new keys turn hot while limiting the impact of one-hit wonders and scans. This is a **conceptual model**: actual implementations involve window details, probation/protected segments, approximate frequency sketches, and counter maintenance.

**Caffeine** uses a frequency-aware eviction/admission policy, commonly described via W-TinyLFU, for size-bounded caches. This resists pollution from new keys better than pure LRU on many workloads, **without guaranteeing hot keys can never be evicted**. Changing access distributions, varying value sizes, and capacity settings still shape outcomes.

## 6. Application-Level Admission Rules

Provider algorithms should be paired with **explicit guardrails**:

| Rule | When to Apply | Trade-Off |
| --- | --- | --- |
| Skip oversized values | Response exceeds byte/entry cap | Next request hits source, yet small keys are preserved |
| Cache by endpoint type | Do not cache one-off exports; cache product detail APIs | Requires proper classification without rigidity as workloads shift |
| Repeat-count admission | Cache only after signs of repeat queries | Second access may still miss; needs compact counters |
| Bound search pages/filters | Unconstrained queries rarely repeat | Some newly emerging popular queries may be skipped initially |
| Bounded negative caching | Non-existent IDs are costly to verify at source | Avoid retaining `NOT_FOUND` long after an entity is created |
| Namespace or tenant quotas | Shared caches serving multiple data groups | Needs tracking, enforcement, or separate pools/caches |
| TTL by data group | Fast-changing or low-reuse entries | Short TTL raises misses; long TTL increases invalidation needs |
| Bypass by access context | Scans, exports, and periodic jobs | If jobs also hit hot keys, bypassing cache adds source load |

### 6.1. Why Not Always "Cache on the Second Read"?

Admitting after two sightings filters many one-hit wonders, yet a **newly surging hot key** still misses on its first (and possibly next) read. Using an unbounded frequency map can itself pollute memory with millions of cold keys.

Ways to cut metadata cost include **bounded approximate counters**, periodic aging, or Bloom/doorkeeper structures for first-time sightings. Probabilistic structures can yield false positives and do not replace size controls or cache key correctness.

Data that is very costly to load and guaranteed to be read repeatedly (such as shared startup config) can be admitted immediately on first read. Conversely, one-time export queries should bypass cache even when reading from the database is expensive. **Choose admission based on workload traits**, not a single fixed frequency threshold across all keys.

### 6.2. Canonicalize Keys Before Assessing Reusability

Two requests:

```text
search?category=book&sort=price&page=1
search?sort=price&page=1&category=book
```

If business logic treats them identically yet the application generates two distinct keys, the cache tracks two cold entries for what is actually one popular query. **Canonicalize** parameters affecting output, include namespaces/schema versions, and retain tenant, permissions, locale, or currency whenever they alter results.

Strip `requestId` or `trackingId` from keys **only if they do not affect the result**. Never simplify keys by omitting tenant or authorization context. Nor should access tokens, passwords, or unnecessary personal data appear in keys. Correct keys are the foundation for measuring frequency and isolating data; admission cannot fix a broken cache key.

## 7. Caffeine: Bounding RAM and Using Frequency-Aware Admission

Caffeine typically stores entries **inside the Java process**, giving each instance its own budget. A cache bounded only by entry count:

```java
Cache<String, ProductSummary> cache = Caffeine.newBuilder()
    .maximumSize(50_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build();
```

In this example:

- `maximumSize(50_000)` controls entry count under Caffeine's policy; **it is not a byte budget**.
- `expireAfterWrite(5 minutes)` handles expiration; it does not know if the database changed.
- `recordStats()` tracks hits, misses, and evictions; it does not automatically capture full source cost or application-rejected cache writes.
- Caffeine retains useful entries when tight on budget using frequency-aware admission/eviction. Never assume a `put` guarantees the key survives until TTL expires.

### When Values Vary Widely in Size

If 1 KiB and 1 MiB values share one cache, `maximumSize` lets one large entry consume as much RAM as hundreds of small ones. Consider `maximumWeight` and `weigher`:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Arrays;

record ProductKey(String tenantId, long productId) {}

Cache<ProductKey, byte[]> summaryCache = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024) // 64 MiB estimated weight
    .weigher((ProductKey key, byte[] payload) -> {
        long estimatedBytes =
            96L  // assumed overhead, must be calibrated by heap measurement
            + key.tenantId().getBytes(StandardCharsets.UTF_8).length
            + Long.BYTES
            + payload.length;
        return (int) Math.min(estimatedBytes, Integer.MAX_VALUE);
    })
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build();

void cacheIfEligible(ProductKey key, byte[] serializedValue) {
    int maxValueBytes = 64 * 1024; // illustrative policy, not a default
    if (serializedValue == null || serializedValue.length > maxValueBytes) {
        return;
    }
    // Copy if caller may keep mutating the array; avoid in-place edits.
    summaryCache.put(key, Arrays.copyOf(serializedValue, serializedValue.length));
}
```

**Example limitations:** 64 MiB is a computed weight, not exact heap usage. Weights may omit internal structures and GC overhead; `weigher` does not re-measure objects mutated in place. Do not use both `maximumSize` and `maximumWeight` on the same builder. The 64 KiB/entry cap is an application decision; larger responses can still be returned normally to clients without caching.

To prevent scan pollution, the service can skip calling `cacheIfEligible` for export jobs after querying the source. Customer-facing reads still use the cache, admitting only policy-compliant entries. Another option is isolating export paths completely from the interactive cache pool so they neither insert entries nor displace hot keys.

### Do Not Confuse Provider Admission with Per-Value Guards

Caffeine decides whether to retain entries based on access history, yet it does not know if a request involves sensitive data, a one-off export API, an over-quota tenant, or a response forbidden from staleness. Those rules must still be enforced in the application's business/admission layer.

## 8. Redis: Eviction Policies Protect RAM; Admission Must Be Designed Separately

Redis commonly serves as a shared cache across instances. Redis supports total memory limits and eviction:

```ini
# redis.conf — example for a dedicated cache instance
maxmemory 512mb
maxmemory-policy allkeys-lfu
```

**`maxmemory` is a per-Redis-instance limit**, not a cluster-wide quota. `allkeys-lfu` favors evicting by approximate access frequency; `allkeys-lru` uses approximate recency. `volatile-*` policies pick only from keys with expiration. With `noeviction`, memory-allocating writes may be rejected once full.

| Configuration or Mechanism | What It Actually Does | What It Does Not Do Automatically |
| --- | --- | --- |
| `allkeys-lru` | Prioritizes evicting less recently used keys (approximate) | Does not block every cold-key scan |
| `allkeys-lfu` | Prioritizes retaining higher-frequency keys (approximate, with aging) | Does not know business value or byte cost per key |
| `volatile-ttl` | Evicts only among TTL keys, favoring soonest to expire | Cannot evict keys without TTL |
| `maxmemory` | Caps memory for configured eviction behavior | Does not impose per-value caps or automatic tenant quotas |
| `SET ... EX` | Sets TTL when writing a key | Does not decide whether the key is worth caching |
| Application-layer policy | Can reject a result before issuing `SET` | Requires defining and measuring admission decisions yourself |

Redis **does not provide a built-in business admission rule** checking "has this query repeated enough?" before every `SET`. Key selection, value caps, skipping one-off queries, and tenant quotas usually belong in the application layer, cache partitioning, or supplementary mechanisms.

Example cache-aside read path blocking oversized entries:

```text
read(key):
    value = redis.GET(key)
    if value exists and is valid:
        return deserialize(value)

    result = source.load(key)
    payload = serialize(result)
    if policy.isCacheable(key, result)
       and len(payload) <= MAX_VALUE_BYTES:
        redis.SET(key, payload, EX=ttlFor(key))
    return result
```

This pseudocode omits read/write races, cache stampedes, timeouts, and post-commit failures. For sensitive data, `policy.isCacheable` must cover context security, TTL, and business checks. If Redis rejects `SET` due to budget or network errors, the application can return the source result per contract while recording a `cache-write-failure` metric.

### Observing Redis Instead of Guessing

```redis
INFO memory
INFO stats
MEMORY USAGE product:v2:tenant-9:42
```

Metrics to watch include `used_memory`, `maxmemory`, fragmentation, `evicted_keys`, `keyspace_hits`, `keyspace_misses`, Redis latency, and database load. `MEMORY USAGE` samples actual bytes for a key; avoid uncontrolled full-keyspace scans or `KEYS *` on large production instances.

In Redis Cluster, monitor capacity and evictions **per shard**. A single namespace or tenant creating many keys can fill one shard or create a traffic hotspot even when cluster-wide capacity remains. Replicas, buffers, and persistence also require memory budgets; raw payload never equals real RAM.

## 9. Spring Cache: Distinguish Conditions Before and After Method Execution

In Spring Cache, `@Cacheable` caches **method call results** by key. Two attributes are often useful for admission:

- **`condition`:** evaluated before method execution using known arguments. If false, caching is skipped for that invocation.
- **`unless`:** evaluated after the method returns; can inspect `#result` to decide **not to store** the outcome in cache.

Example search API with canonicalized arguments and a small result list:

```java
@Cacheable(
    cacheNames = "searchPage",
    key = "#tenantId + ':' + #query.canonicalHash()",
    condition = "#query.cacheable()",
    unless = "#result == null || #result.size() > 50"
)
public List<ProductView> search(
        String tenantId, SearchQuery query) {
    return searchRepository.search(tenantId, query);
}
```

Assume `SearchQuery` provides `cacheable()` and `canonicalHash()` faithful to business output; the hash must cover every output-affecting argument while tenant isolates data. This is only an **example of query-type and element-count admission**. A 50-object list can still be huge if each object is large; to cap bytes, measure or estimate size using the actual serializer.

**Do not confuse `unless` with skipping the source call:** on a cache miss, the method still executes and fetches data before `#result` is evaluated. `unless` only prevents storing ineligible results. Also, internal calls within the same bean can bypass Spring proxy advice, so verify actual call paths.

Spring Cache does not set Caffeine `maximumSize` or Redis `maxmemory`. Providers still need capacity/eviction and TTL configurations. With multiple cache names, maintain separate budgets and SLOs rather than sharing one threshold across all data types.

## 10. Tuning Admission by Workload Type

### 10.1. Caching Repeatedly Read Product Information

Product detail endpoints typically have a hot key set. Admitting on misses can generate hits across many subsequent requests. Under frequent scans, use hot-key-preserving policies or split export traffic off the interactive cache.

### 10.2. Caching Search Results with Nearly Unbounded Combinations

Free-form search with filters/locales/sorts/pages can spawn millions of keys. Approaches:

1. Canonicalize parameters that alter results.
2. Cap page numbers, filter counts, and result sizes.
3. Skip caching queries with unstable parameters or low-reuse outcomes.
4. Consider caching individual product projections by ID to reuse across pages, trading off response assembly cost.
5. Separate search namespaces from pricing, inventory, or critical config caches.

### 10.3. Negative Caching and Invalid Requests

Absence in the database **differs from** a source error. A short-TTL `NOT_FOUND` sentinel can reduce repeated lookups for missing IDs, provided you:

- Define exact status codes confirming "does not exist," avoiding caching timeouts or 5xx errors as `NOT_FOUND`.
- Invalidate negative keys when new entities are created or change state.
- Cap negative entries per tenant or apply rate limits if random requests can generate unbounded keys.
- Never cache "unauthorized" responses under a shared key across users; permission-dependent data needs properly scoped keys or auth checks.

### 10.4. Batch Imports, Exports, and Prefetching

A full-dataset batch scan has completely different read behavior than interactive pages. When a job reads each record once, bypassing cache protects the hot working set and saves memory. Yet **cache bypass does not make source queries free**: use batch queries, rate limits, and source capacity isolation so jobs do not slow online APIs.

Selective prefetching should preload only keys predicted to receive heavy reads, in bounded counts, without crowding out live traffic budgets.

## 11. Admission and Capacity Must Be Designed Together

An approximate cache budget:

\[
M \approx N \times (B_\text{key} + B_\text{value} + B_\text{overhead})
\]

Where `N` is concurrent entries, and byte components are measured at the actual storage tier. This is a rough calculation because Redis and the JVM add distinct overhead, fragmentation, and management structures.

Example cache with 80,000 hot keys averaging 1.5 KiB total per entry:

\[
80{,}000 \times 1{.}5\ \text{KiB}
= 120{,}000\ \text{KiB}
\approx 117{.}2\ \text{MiB}
\]

If only 100 MiB is allocated per instance, the assumed hot working set cannot fit completely. Even with great admission, the cache must still prioritize keys or raise budgets after measurement. Conversely, granting 512 MiB will not cure pollution if the application keeps admitting keys never read again.

**Entry-count limits** and **weight/byte limits** are not interchangeable either. When values vary widely, one large entry can consume more RAM than hundreds of small ones. For multi-tenant or multi-namespace caches, add quotas and resource separation where needed; Redis `maxmemory` does not enforce per-prefix quotas automatically.

A sample admission policy:

```text
candidate = result_of_source_load

if not authorized_to_cache(candidate):
    return result_without_caching
if serialized_size(candidate) > MAX_ENTRY_BYTES:
    return result_without_caching
if query_is_one_off_export or query_cardinality_unbounded:
    return result_without_caching
if namespace_or_tenant_over_budget:
    return result_without_caching

cache.put(key, candidate)  # Provider may still decide to retain or evict.
return result
```

This pseudocode does not require **every** application to implement all four checks. Rules must stem from data contracts, workload traits, and provider capabilities. Overly strict thresholds reject genuinely hot keys and push higher load onto the database.

## 12. Which Metrics Measure Cache Pollution?

**A high hit ratio is not the only goal.** Observe the costs behind it:

| Metric | What It Reveals |
| --- | --- |
| `cache_hit_ratio` and `miss_ratio` by cache name | Is source access frequency actually dropping? |
| **Byte hit ratio** | Are hits saving large data transfers or only tiny values? |
| `unique_keys_seen_per_window` | Is cardinality growing abnormally? |
| `one_hit_key_estimate` / frequency histogram | How many keys are read strictly once? |
| `admission_accepted/rejected` by reason | What share is skipped for oversize, one-off, or over-quota? |
| `eviction_count` and eviction rate | Is the cache churning as it fills and replaces keys? |
| `origin_qps`, `origin_latency_p95/p99` | Is cache pollution shifting load to the database? |
| `api_latency_p95/p99` | Are users actually seeing faster responses? |
| `value_size_bytes_p50/p95/p99` | Are outlier values wasting capacity? |
| `cache_memory_used`, `jvm_heap_gc` | Is the cache causing memory/GC pressure? |
| `invalidation_lag`, `stale_read_rate` | Is tuning admission inadvertently preserving stale data? |

**Byte hit ratio** needs an explicit definition, e.g., payload bytes served from cache divided by total payload bytes across eligible reads. The measured figure does not always equal physical network bytes or saved RAM; document the formula and keep it consistent across benchmarks.

Tracking per-key sightings also requires bounded counters and windows; never put **full raw keys** in metric labels, as that blows up monitoring system cardinality. Use sampling, sketches, histograms, and grouping by namespace/tenant.

### Typical Warning Signs

- **Misses, evictions, and origin QPS rise** after an export run: suspect scan pollution.
- **Memory rises rapidly without hit ratio improving**: suspect one-hit wonders, large values, or uncanonicalized keys.
- **Admission rejections and origin QPS both rise**: policy may be too strict or workload shifted.
- **High hit ratio alongside high stale reads**: invalidation/freshness issue, unsolvable by admission.
- **One tenant dominates RAM**: enforce noisy-neighbor controls and quotas.

## 13. Experiment: Comparing Admit-All vs. Selective Admission

### Setup

Suppose a cache holds **100,000 equal-sized entries**, currently containing 80,000 hot keys. Test workload:

1. Phase A: repeatedly read 80,000 hot keys under a skewed distribution to warm the cache.
2. Phase B: an export job scans 300,000 new keys, each appearing strictly once.
3. Phase C: resume reading the 80,000 hot keys under the Phase A distribution.

Compare at least three setups:

| Setup | How It Operates | Hypothesis to Test |
| --- | --- | --- |
| **Pure LRU + admit all misses** | New keys displace older ones by recency when full | Vulnerable to long scans |
| **Frequency-aware admission/eviction** | Uses access history to favor likely-repeated keys | Can retain more hot keys, though not strictly guaranteed |
| **Selective bypass for exports** | Export job reads source without writing interactive cache | Protects the working set, though export still loads source |

For fair comparison, hold memory limit, TTL, value sizes, workload order, and source conditions constant. Test both after initial warmup and after the policy has learned the access distribution. Record **p95/p99 API latency, per-phase hit ratio, evictions, origin QPS, and memory**. Never judge solely from an aggregate hit ratio spanning the scan phase, since non-repeating scans inevitably incur misses.

### Expected Analysis

Under **pure LRU admitting all misses**, 300,000 unique keys exceed the 100,000-entry capacity, so by scan end most retained entries belong to the scan, displacing hot keys. Meanwhile, frequency-aware policies or export bypass **can** retain more hot keys. Real results still depend on policy details, frequency decay, value sizes, and when hot-key reads resume.

**Latency measurement note:** if exports bypass cache yet still query the database, export traffic must be rate-limited. Do not claim lower total source load merely from lower cache pollution; the payoff usually appears clearly when users re-read hot keys in Phase C.

## 14. Tests That Catch Policy Bugs Early

1. **One-hit wonder:** send 100,000 new single-read keys; observe admitted count, evictions, and subsequent hit ratio.
2. **Scan + hot set:** run a scan after warming cache; confirm hot keys maintain targeted hit probabilities.
3. **Newly emerging hot key:** a new key receives continuous reads; verify admission adapts rather than locking out new keys.
4. **Oversized value:** source returns a 20 MiB response; API returns normally without triggering mass evictions.
5. **Equivalent keys:** changing filter order does not produce two different cache keys for identical business output.
6. **Cardinality-attack tenant:** one tenant sends many unique queries; other namespaces/tenants keep their budgets protected.
7. **Negative caching:** many non-existent IDs; verify TTL, quotas, and that 5xx errors are not cached as `NOT_FOUND`.
8. **Source error:** after refusing to cache a key, the next request still receives proper error/fallback behavior; admission does not hide source errors.
9. **Invalidation:** keys retained due to high frequency are still properly deleted when the source commits updates.
10. **Multi-instance:** Caffeine across processes does not sync automatically; Redis Cluster can skew keys/traffic across shards.
11. **Synchronized TTL:** hot keys expire together; verify single-flight, jitter, and load caps against cache stampedes.
12. **Workload shift:** product trends shift during a campaign; frequency policies must adapt to new hot keys.

## 15. Practice Exercise

A Product API uses Caffeine L1 per instance and shared Redis L2. The cache has two groups: `productDetail` (hot keys, small values) and `searchPage` (diverse queries, large values). A marketing campaign surges search traffic where 70% of queries occur only once. Redis capacity is tight and database QPS is climbing.

**Tasks:**

1. Identify at least four causes of cache pollution that could arise in this system.
2. Distinguish what belongs to **admission**, **eviction**, **TTL**, and **invalidation** when Catalog renames a product.
3. Propose search key canonicalization, query exclusion rules, and byte/entry caps.
4. Pick a Caffeine policy (`maximumSize` or `maximumWeight`) matching how value size is measured, and a suitable Redis policy when Redis holds only rebuildable cache data.
5. Design how to protect `productDetail` from large `searchPage` waves: separate budgets, logical quotas, admission, or separate Redis instances.
6. Set up a three-phase hot–scan–hot experiment, list at least six metrics, and define signs of genuine improvement.
7. Explain why an admission policy that reduces evictions yet steadily raises origin QPS may not be a good choice.
8. For source-modified data, why do keys retained by high frequency still need invalidation rather than relying purely on TTL?

**Answer Hints:** Do not admit every search result merely because Redis still has room; use canonicalized keys, value caps, rules skipping low-reuse queries, and per-group budgets. Also verify admission is not too harsh on newly popular queries. Protecting the cache does not remove the need to protect the source: exports, crawls, and uncached queries must be rate-limited or batched sensibly.

## 16. Production Readiness Checklist

- [ ] Identified hot keys, cold keys, and single-read requests per workload group.
- [ ] Separated admission, eviction, expiration, and invalidation in the design.
- [ ] Canonicalized cache keys containing tenant, permissions, locale, and output-affecting parameters.
- [ ] Enforced policies skipping oversized values, high-cardinality queries, and uncacheable data.
- [ ] Set entry/weight caps, TTLs, and admission tuned to each namespace's traits.
- [ ] Understood Caffeine's frequency-aware behavior; avoided assuming `put` retains entries until TTL ends.
- [ ] Configured Redis `maxmemory`/eviction and checked per node/shard; did not rely on `maxmemory` as a per-tenant quota.
- [ ] In Spring Cache, distinguished pre-call `condition` from post-result `unless`.
- [ ] Evaluated negative caching, scans, prefetching, noisy tenants, and abnormal response sizes.
- [ ] Verified eviction/TTL do not replace invalidation when source data changes.
- [ ] Measured phased hit ratio, byte hits, admission rejections, evictions, origin QPS, p95/p99 latency, RAM, and stale data.
- [ ] Tested policies against shifting hot sets, crashes/cache loss, multi-instance behavior, and cache stampedes.

## Conclusion

**Preventing cache pollution begins with deciding what data to admit, not merely which keys to evict when full.** An effective cache retains copies likely to be re-read and delivering high value per unit of space, while curbing one-hit wonders, scans, unbounded key-generating queries, and giant values. Caffeine provides frequency-aware eviction/admission; Redis provides memory limits and eviction policies; Spring Cache expresses caching rules at the application layer. Combining these mechanisms with clean keys, TTLs, invalidation, source load limits, and live workload measurements lets caches cut latency while controlling correctness, freshness, and capacity.
