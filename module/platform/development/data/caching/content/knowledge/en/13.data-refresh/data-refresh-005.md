# Selective Warm-Up After Deployment or Version Change

> **Chapter:** Data Refresh  
> **Module:** DATA_CACHING

A new service version has just been deployed. All health checks are green, yet product-page latency suddenly jumps from tens of milliseconds to hundreds. The cause is not necessarily in the new code: the Caffeine caches of the new instances are **cold**, and the cache key version or data format may also have changed. Thousands of initial requests must query the database, call upstream APIs, and recompute derived data simultaneously.

**Cache warm-up** (*prewarming*) is proactively loading selected entries **before or during a traffic ramp**, rather than waiting for the first request to populate them. However, loading all data into cache can be expensive, fill capacity, drive up evictions, and even overload the database right during deployment. This lesson focuses on **selective warm-up**: prioritizing keys likely to be used soon and deliver real benefit, while safeguarding freshness, consistency, and capacity.

This topic belongs to **DATA_CACHING**: designing caches that cut latency and source load while controlling correctness, freshness, and capacity; practicing cache keys, TTL, eviction, invalidation, stampede protection, and distributed caching with Caffeine, Redis, and Spring Cache, then measuring operational impact.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why **cold caches** appear after deploys, autoscale events, failovers, key/schema changes, or cache-tier restarts.
2. Distinguish **warm-up**, **refresh**, **invalidation**, **migration**, and on-demand loading (*lazy loading*).
3. Select the key set to warm using hotness, re-read probability, miss cost, value size, and sensitivity.
4. Plan **budgeted** warm-ups across source QPS, concurrency, memory, time, and rollback capability.
5. Coordinate warm-up with rolling/canary/blue-green deployments, Caffeine L1, Redis L2, and Spring Cache.
6. Prevent publishing stale copies during concurrent source writes, replica lag, or data-format changes.
7. Test and observe completion rate, cache hits, source load, p95/p99, evictions, errors, and freshness.

## 2. Distinguishing Warm-Up from Other Mechanisms

| Mechanism | When Triggered | Primary Goal | What to Watch Out For |
| --- | --- | --- | --- |
| **Lazy loading / cache-aside** | Request encounters a cache miss | Load only data actually needed | First reads suffer latency; stampede if many miss together |
| **Selective warm-up** | Before or as traffic ramps after deploy/version change | Put **priority keys** into cache early | Loading unused keys wastes source capacity and memory |
| **Refresh** | By time, schedule, or request trigger | Renew existing entries when fresher values are needed | Not synonymous with expiration; loader can fail |
| **Expiration / TTL** | Entry crosses deadline | Stop serving aged values per policy | Mass expiration can cause load spikes |
| **Eviction** | Cache faces capacity pressure | Reclaim space for other entries | Newly warmed keys can be evicted before use |
| **Invalidation** | Source data changes or version rotates | Avoid serving invalidated values | Deleting key groups can cause miss surges |
| **Cache migration** | Changing schema/key/serializer or architecture | Transition representation or namespace | Old-version payloads must never be read by incompatible code |

Warm-up only **pre-populates the cache**. It **does not prove** values are up to date, does not replace post-commit invalidation, and does not guarantee entries stay cached until a request arrives. TTL, capacity, and access permissions apply just as with on-demand loading.

## 3. Scenarios That Cause a Cold Cache

### 3.1. Rolling Deployment Discards Local Caches

With in-JVM Caffeine:

~~~text
Before deploy:
  app-A: Caffeine filled with hot set
  app-B: Caffeine filled with hot set
  app-C: Caffeine filled with hot set

Rolling deploy:
  new app-A: Caffeine empty
  old app-B: Caffeine still has hot set
  old app-C: Caffeine still has hot set
~~~

New `app-A` can send many misses to Redis or the database when it begins taking traffic. Warming `app-A` **does not warm `app-B` or `app-C`** because Caffeine is local. If an autoscaler launches 20 instances at once, all 20 may try to load the exact same keys together.

### 3.2. Changing Cache Schema or Namespace

Suppose the old version used:

~~~text
product:v1:tenant:acme:id:42
  -> {"id":42,"name":"Keyboard","price":159000}
~~~

The new version adds source version and currency:

~~~text
product:v2:tenant:acme:id:42
  -> {"id":42,"name":"Keyboard","price":159000,
      "currency":"VND","sourceVersion":18}
~~~

`v1` keys in Redis may still be full of data, yet new code **must not blindly reinterpret** them as `v2`. If v2 code reads only v2 keys, its cache starts cold even though Redis still holds v1 data.

### 3.3. Cache Flushed or Partially Lost

A Redis restart, failover, out-of-memory eviction, cluster topology change, or manual flush can wipe many keys. Warm-up helps recover **a slice** of the critical working set, though you should never blast bulk loads while the source is in distress.

### 3.4. Derived Algorithm Changes

When changing product recommendation logic, ranking, or pricing rules, cached data may be **valid to the serializer** yet **wrong for business logic**. New keys/generations must reflect the algorithm version, and warm-up must compute using **the new logic** from an authoritative source.

## 4. "Selective" Means Not Loading Everything

A solid warm-up plan answers simultaneously:

- **Who will read?** Which tenants, user cohorts, or endpoints actually receive traffic?
- **What is read?** Top product details, first category pages, critical configs, or millions of custom search queries?
- **When is it read?** Within the first 5 minutes of rollout, peak hours, or once a week?
- **How expensive is a miss?** A 2 ms indexed lookup or an 800 ms aggregation?
- **How much memory does a value consume?** Small few-KiB entries or 20 MiB payloads?
- **May this data be cached?** Are there tenant, permission, PII, expiry, and key-validity constraints?
- **Can freshness be ensured?** Could reads hit a lagging replica, or are they updated via events?

Examples:

| Key Group | Priority Level | Rationale |
| --- | --- | --- |
| Shared small config read on every request | **High** | Reused immediately; low warm cost |
| Top 100 best-selling products | **High**, if hotness metrics are reliable | Cuts cold misses on critical read paths |
| Page 1 of 10 major categories | **Medium–high** | Frequently accessed; must preserve exact sort/filter |
| Custom search queries with millions of combinations | **Low**, except a few popular queries | High cardinality; cannot prewarm everything |
| Heavy rarely opened reports | **Situational** | Easily creates wasted work without an upcoming usage session |
| Per-token / per-user permissioned results | **Usually do not bulk warm** | Security risk, high cardinality, and short lifetime |
| Negative cache for non-existent IDs | **Usually do not preload** | Wastes space on cold keys or random IDs |

**Never use historical hotness data blindly.** Product launches, menu updates, promotions, and algorithm changes can make today's hot set differ from yesterday's.

## 5. Selecting Candidates from Observational Data

Reasonable signal sources include:

1. **Read frequency per key group:** request counts or hit/miss counts over recent windows.
2. **Recency:** was the key used in the last 5–30 minutes?
3. **Cache miss cost:** load duration, DB query count, external API cost.
4. **Critical SLOs:** keys serving priority endpoints ahead of shifting traffic to new instances.
5. **Size and TTL:** oversized values or very short TTLs may not be worth warming.
6. **Freshness and permissions:** include only keys safely cacheable in the target scope.

Usually pick **top K** per cache group or tenant/traffic tier, rather than global top K if one huge tenant would crowd out all others' budgets.

### A Simple Prioritization Formula

Assume each key needs **one load ahead of its first read** in the target window. Let:

- `p_i`: probability key `i` receives at least one read before the warmed value expires.
- `L_miss_i`: latency of the first read if it must load from source.
- `L_hit_i`: latency when already warmed and hitting cache.
- `C_warm_i`: warm-up cost at the source (CPU/I/O/network), **not in the same unit** as latency unless converted.
- `S_i`: expected cache bytes/weight consumed.

Estimate **expected first-read latency benefit**:

\[
B_i = p_i \times \left(L_{\mathrm{miss},i} - L_{\mathrm{hit},i}\right)
\]

To prioritize under constrained memory, use a directional score:

\[
\mathrm{priority}_i = \frac{B_i}{\max(S_i,\epsilon)}
\]

This metric is **latency saved per unit of cache size**, not a complete economic model. Evaluate **source warm-up cost** separately: if a key goes unread, prewarming adds an unnecessary load. Even when read, prewarming typically **shifts the load from request time to pre-traffic**, rather than necessarily reducing total source queries.

## 6. Example: Selecting Keys Under a Fixed Budget

Suppose post-deploy warm-up is limited to **50 MiB estimated payload** and **200 source calls**, with hypothetical stats:

| Group | Candidates | Early Read Probability | Miss Latency | Avg Payload | Trial Decision |
| --- | ---: | ---: | ---: | ---: | --- |
| Feature configuration | 10 | 99% | 30 ms | 2 KiB | Load all 10 |
| Hot product details | 100 | 85% | 60 ms | 12 KiB | Load 100 |
| First category pages | 20 | 70% | 200 ms | 80 KiB | Load 20 |
| Rare searches | 20,000 | 1% | 150 ms | 40 KiB | Do not bulk load |
| Monthly reports | 50 | 5% | 2,000 ms | 3 MiB | Load only with clear access history/event |

10 + 100 + 20 = **130 candidates** in the initial plan. Estimated payload:

~~~text
10 × 2 KiB       =     20 KiB
100 × 12 KiB     =  1,200 KiB
20 × 80 KiB      =  1,600 KiB
--------------------------------
Total payload    =  2,820 KiB ≈ 2.75 MiB
~~~

This is **not heap/Redis footprint**: add keys, metadata, serializers, allocator overhead, and scratch objects. Warming 130 keys fits the 200-call budget, yet you must still honor **source QPS/concurrency**, source mutations during warm-up, and version-safe cache population.

A 3 MiB report read 5% of the time may not be worth warming just for its 2-second miss latency; warming all 50 burns substantial source capacity and memory while most go unused.

## 7. Building a Controlled Warm-Up Manifest

Separate **candidate planning** from **loading execution**. Example logical manifest:

~~~yaml
release: 2026-12-05-catalog-v2
cache_schema: product-details-v2
scope:
  tenant: acme
groups:
  - name: config
    max_keys: 10
  - name: hot-products
    max_keys: 100
  - name: category-first-pages
    max_keys: 20
limits:
  max_source_concurrency: 4
  max_source_qps: 20
  max_total_keys: 130
  deadline_seconds: 30
  stop_if_origin_error_rate_above: 0.05
~~~

This is an **illustrative plan representation**, not a built-in config file or mandatory runtime protocol. Thresholds are hypothetical examples.

A manifest should specify:

- Release version, key/payload schema, and cache group.
- **Bounded** candidate list or generation rule.
- Tenant/authorization scope and anti-PII policy.
- Loading priority, **source QPS** budget, concurrency, timeouts, and retries.
- Cache memory/weight budget and max key count.
- **Stop conditions** when the source errors, overloads, or cache evictions spike.
- Criteria for success, scope reduction, or rollback.

Do not treat a manifest as a static forever-list. After a new deploy, hot sets and traffic shift; refresh candidates from recent telemetry and release context.

## 8. Safe Warm-Up Flow Across the Deployment Lifecycle

~~~mermaid
flowchart TD
    A[Identify new release / cache version] --> B[Select budgeted hot candidates]
    B --> C[Verify schema and source consistency]
    C --> D[Warm with concurrency / QPS limits]
    D --> E{Valid value and right generation?}
    E -->|Yes| F[Write cache with TTL and version]
    E -->|No| G[Drop stale value, log error or bounded retry]
    F --> H[Measure coverage, memory, errors, and origin QPS]
    G --> H
    H --> I{SLOs and budgets within bounds?}
    I -->|Yes| J[Ramp traffic / continue rollout]
    I -->|No| K[Stop or throttle warm-up; keep lazy fallback]
~~~

### Typical Sequence

1. **Before rollout:** inspect live traffic, select candidates, and confirm the new key schema/version.
2. **Start new instances:** initialize caches, expose metrics and health checks; do not launch thousands of tasks at once.
3. **Warm small critical set:** configs, select hot keys, and data required by critical paths.
4. **Assess the source:** watch connection pools, latency, timeouts, cache hits, and memory.
5. **Ramp canary/rolling traffic:** if p95/p99 climbs, lower warm-up concurrency or pause.
6. **Once rollout stabilizes:** finish the warm-up batch and return to normal cache-aside/lazy loading.

**Readiness does not require 100% warm-up completion.** Instances can accept traffic once minimum technical readiness holds, continuing the rest in the background. Gate readiness on warm-up only when truly mandatory, with clear deadlines and fallbacks; infinite waiting turns rollout into a self-inflicted outage.

## 9. Canary, Rolling, and Blue-Green: Warm the Right Tier

### 9.1. Rolling Deployment

Each new Caffeine instance needs to warm **a small local set** if traffic will arrive soon. Never let every instance simultaneously query the database for the entire top K. Options:

- Warm in small batches per instance under a **cluster budget**.
- With Redis L2, let instances fetch schema-matching values from Redis to populate L1.
- Warm only keys that instance is likely to serve, if real routing/partitioning exists.
- Ramp traffic gradually so lazy loading and single-flight naturally discover the hot set.

### 9.2. Canary Deployment

Canaries receive a small traffic slice and may use a new cache schema. Before ramping 1% → 10% → 50%, measure:

- Canary hit rate and origin load vs. baseline.
- Read p95/p99 latency, warm-up QPS, cache write errors.
- Version mismatches and serializer errors.
- Memory/evictions or impact on shared Redis.

Do not warm millions of v2 keys for a 1% canary when most will never be read. Start with dozens of keys and scale up if metrics show clear benefit.

### 9.3. Blue-Green Deployment

While blue v1 still serves traffic, green v2 can warm **a new namespace**:

~~~text
Blue:
  product:v1:tenant:acme:id:42

Green:
  product:v2:tenant:acme:id:42
~~~

No need to run `FLUSHDB` to "clear old version cache" before green is ready. Both v1 and v2 keys can coexist under suitable TTLs/capacity limits, making rollback safer. However, holding two namespaces simultaneously can **nearly double the hot-set footprint**, so plan headroom and eviction capacity accordingly.

## 10. On Version Change: Key Version Differs from Source Data Version

Separate **two kinds of versions**:

| Version | Representation | Purpose |
| --- | --- | --- |
| **Cache schema/algorithm version** | `product:v2:...` | Ensures format/value/computation matches new code |
| **Source data version** | `sourceVersion=18` | Indicates which source commit the record reflects |

A `v2` key **does not guarantee** fresh source data: it may hold `sourceVersion=17` while the DB committed version 18. Conversely, source version 18 does not automatically match v2's serializer.

### Migration Is Not "Copying All Old Values"

If v2 adds a field derived from another table, copying v1 JSON and filling a default produces **wrong data**. Choices:

1. **Recompute from a sufficiently fresh source** for priority keys.
2. **Transform formats** only when proven semantically lossless.
3. **Lazy migration:** read v1, validate/transform conditionally, and store as v2.
4. **Planned dual read / dual write:** transitional bridge to avoid cold misses, handling transactions/versions cleanly without conflicting data.

For copies with private permissions/PII, verify **new access rules** as well—not just byte structure. Never copy values from one tenant into another tenant's namespace.

## 11. Avoiding Duplicate Work Cluster-Wide

Suppose 10 new instances each warm the top 500 products by querying the database:

~~~text
10 instances × 500 source loads = 5,000 source calls
~~~

Yet there are only 500 unique keys. A strategy with Redis L2 and local single-flight cuts much duplicate work, but **local single-flight does not mean one loader cluster-wide**.

Organizational patterns:

- **One cluster-wide orchestrator** warms Redis L2 first; new instances populate Caffeine from L2 as needed.
- **Shard the candidate set** by key or instance so multiple nodes do not load the same source entries.
- **Distributed coordination** for genuinely expensive keys; if using locks/leases, handle timeouts, fencing, and leader crashes.
- **Shared rate limiter** protecting the source, not just 4-thread caps per instance.
- **Deduplication in warm queues** so at most one job runs per key/generation.

Trade-off: cluster coordination adds complexity and metadata. When warming just a few dozen cheap keys, a simpler setup can win. Decide from source-load measurements rather than slapping distributed locks on every key merely because multiple instances exist.

## 12. Preventing Warm-Up from Becoming a Cache Stampede

Warm-up consists of **proactive loads**; unchecked, it can trigger a stampede even while user traffic is low.

| Safeguard | Why Needed |
| --- | --- |
| **Bounded candidate set** | Never enqueue a job for every database row |
| **Source QPS rate limit** | Keep total DB/API requests below budget |
| **Concurrency limit** | Avoid exhausting connection pools and CPU |
| **Small batches with backpressure** | Avoid millions of waiting futures in RAM |
| **Per-key single-flight** | Coalesce warm jobs with live misses on the same key |
| **TTL jitter** | Prevent all warmed entries from expiring simultaneously |
| **Timeouts and retry budgets** | Never hang deployments when the source fails |
| **Circuit breaker / kill switch** | Stop warm-up fast when the source destabilizes |

Suppose the source has 200 queries/second safe capacity and is serving 160 queries/second of real traffic. Warm-up **must not** assume it can spend 200 extra queries/second. An illustrative cap like 20 queries/second preserves **headroom** for live traffic, variance, and retries.

### Warm-Up Must Not Compete Equally with Real Requests

If warm-up and user requests share an 8-permit semaphore, warm-up can grab all 8 permits during spikes. Prioritize **user traffic**—for example via separate limiters/queues for warm-up or allocating only a small fraction of budget to background work. When source load climbs, automatically throttle or pause warm QPS.

## 13. Caffeine: Warming the Local Cache

In Caffeine, warming a key with a loader resembles an actively triggered cache miss:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

final class ProductLocalCache {
    private final ProductRepository repository;
    private final Cache<Long, ProductDto> products = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .recordStats()
        .build();

    ProductLocalCache(ProductRepository repository) {
        this.repository = repository;
    }

    ProductDto getProduct(long id) {
        return products.get(id, repository::loadDetail);
    }

    void warmOne(long id) {
        // Hits if already present; otherwise runs the per-key loader.
        products.get(id, repository::loadDetail);
    }
}
~~~

In this example, the repository and DTO are hypothetical; the loader must honor versions/read sources and handle not-found appropriately. `Cache.get(key, mappingFunction)` synchronizes computation for **the same key within that Caffeine cache**, yet does not bound total distinct keys loading concurrently nor coordinate across JVMs.

### Running Bounded Warm-Up

A warm-up loop can be orchestrated as:

~~~text
candidateIds = verified top 100 IDs
maxConcurrentLoads = 4
maxWarmQps = 20
maxDuration = 30 seconds

for each batch of at most 4 IDs:
    if source errors exceed threshold or budget exhausted -> stop
    load only keys missing or below required version
    record success/miss/failure/bytes metrics
    allow user requests priority access to resources
~~~

This is **scheduler pseudocode**, not a Caffeine API. Never dump thousands of futures into an `ExecutorService` with an unbounded queue while capping only 4 worker threads: queued jobs still consume memory. Bound both **queue depth** and active concurrency.

### Each JVM Has Its Own Working Set

When `app-A` and `app-B` both warm the top 100, both Caffeine instances store **separate copies**, consuming separate RAM. If Redis L2 already holds version-valid values, consider letting L2 feed the loader to reduce database load while still verifying freshness.

## 14. Redis: Warming the New Namespace Without Wiping the Old One

Illustrative Redis commands for release v2:

~~~redis
# V2 uses a new serializer and cache key. Payload was fetched from
# a verified source/version before writing.
SET product:v2:tenant:acme:id:42 \
  '{"id":42,"price":149000,"currency":"VND","sourceVersion":18}' EX 267

SET product:v2:tenant:acme:id:43 \
  '{"id":43,"price":89000,"currency":"VND","sourceVersion":11}' EX 294
~~~

Backslashes denote line continuation for display; in actual Redis CLI runs, place each `SET` on one line. The 267/294-second TTLs illustrate **per-entry jitter** so entries warmed together do not expire together.

### Never Overwrite a Newer Copy

During warm-up:

~~~text
T1  Warm job reads database/replica, gets product 42 sourceVersion=18.
T2  Writer updates source, commits version 19.
T3  Live request updates v2 cache to version 19.
T4  Old warm job SETs v2 to version 18.

Outcome: cache regresses without protection.
~~~

**Warm-up is a cache writer**, so it must obey the same consistency rules as any loader:

- Read from a source fresh enough per contract, avoiding replica lag when versions matter.
- Check generation/schema before publishing.
- If the cache holds a newer version, **never overwrite with an older version**.
- Use atomic compare-and-set or generation/fencing when multiple writers compete.
- Never treat `SET NX` as proof of freshness: `NX` avoids overwriting an existing entry yet still writes **an old copy into an empty key** without source-version control.

Redis `MULTI/EXEC` only groups Redis commands; it does not combine a database transaction and Redis into one atomic commit. If source data changes, post-commit invalidation/updates remain mandatory.

## 15. Spring Cache: Warm Through the Right Proxy and Right `CacheManager`

Spring Cache is typically triggered by `@Cacheable`:

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productDetailsV2", key = "#p0 + ':' + #p1")
    public ProductDto getDetail(String tenantId, Long productId) {
        return repository.loadDetail(tenantId, productId);
    }
}

@Component
public class ProductWarmup {
    private final ProductQueryService queryService;

    public ProductWarmup(ProductQueryService queryService) {
        this.queryService = queryService;
    }

    public void warmOne(String tenantId, Long productId) {
        // Call through the proxied Spring bean, not internal self-invocation.
        queryService.getDetail(tenantId, productId);
    }
}
~~~

This assumes Spring caching is enabled, `CacheManager` has region `productDetailsV2`, and keys/TTLs are properly configured. **Never call a `@Cacheable` method from another method in the same object** expecting caching to run: self-invocation usually bypasses the default proxy.

### Load via Annotation or Put Directly?

**Calling `@Cacheable` through the proxy** reuses the exact read-path loader/key logic. Still verify the real read path, transactions, Redis/Caffeine provider behavior, nulls, exceptions, and TTLs. If warm-up needs metadata like versions, use `CacheManager.getCache(...).put(key, value)` or a dedicated adapter after verifying correctness; **never build a key format different from `@Cacheable`**.

### When Using `RedisCacheManager`

Cache name `productDetailsV2` needs an explicit prefix and TTL:

~~~java
RedisCacheConfiguration config =
    RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofMinutes(5))
        .computePrefixWith(name -> "app:" + name + ":");

RedisCacheManager manager =
    RedisCacheManager.builder(redisConnectionFactory)
        .cacheDefaults(config)
        .build();
~~~

This expiration is **fixed** by config, without per-entry jitter. Depending on Spring Data Redis/provider support, dynamic per-entry TTL or a Redis adapter with explicit `Duration` may be available. Avoid having warm-up apply randomized TTLs while `@Cacheable` uses a fixed TTL, causing entries to re-align and expire together.

## 16. Warming Does Not Mean Bypassing Authorization

Warm-up often runs under a **system account** rather than a real user. This creates risk if cached values depend on user scope:

~~~text
Wrong:
  warm with admin privileges -> key "dashboard:42"
  regular user reads "dashboard:42" -> receives cached admin data

Sound in principle:
  keys and data are isolated by tenant, scope/permission,
  and every parameter that alters the result.
~~~

Prewarm only **appropriately shareable data** (public, tenant-scoped, or strictly role-scoped). Per-user private data needs an explicit authorization policy; never bulk-warm personal profiles, tokens, login sessions, or PII-bearing results just to lift hit rates.

Add another helpful guard: in the manifest, mark each cache group's **data classification**, tenant scope, key policy, and business owner. Never let a background job that "can read everything" turn into a cross-request data leak channel.

## 17. Warm-Up, TTL, and Synchronized Expiration

Writing 10,000 keys with a 300-second TTL over 2 seconds creates a synchronized wave of deadlines **5 minutes later**. Warm-up may merely shift the load spike from rollout time to TTL expiration.

Mitigations:

1. **Per-entry TTL jitter:** e.g., 240–300 seconds when 300 seconds is the max post-write age.
2. **Stagger warm batches:** do not load everything in the same millisecond.
3. **Controlled refresh:** renew only truly hot keys, spreading source calls over time.
4. **Per-key single-flight:** when a key finally expires, concurrent misses share one load.
5. **Cap total source loads:** across live requests and warm/refresh jobs together.

**TTL jitter only spreads expirations across multiple keys**; it does not stop hundreds of requests from missing **one hot key** simultaneously. Nor does it replace invalidation when source data changes.

## 18. When Source Data Changes Mid-Warm-Up

Suppose a product list is warmed before the green app starts taking traffic:

~~~text
T1  Green begins loading keyboard category (snapshot S1).
T2  DB commits moving product 42 from keyboard to accessory (snapshot S2).
T3  Invalidation event for keyboard is processed.
T4  Warm job still building S1 writes category v2 with old snapshot.
T5  Green receives traffic and may serve S1.
~~~

This is **stale repopulation**: invalidation worked properly, yet an old loader overwrote afterward.

### Handling

- **Generation in key:** warm job reads generation before loading and writes only under **that generation's key**; after an event, new requests use the new generation.
- **Version/snapshot watermark check:** if the warm result falls below the required mark, do not publish.
- **Version-aware compare-and-set:** prevent older values from overwriting newer ones even on late completion.
- **Read a sufficiently fresh source:** lagging replicas return old snapshots even after cache generation advances.
- **Bounded TTL:** limits stale exposure under eventual consistency, though it does not guarantee read-your-writes.

For list/search queries, tracking only IDs currently in the result **is insufficient** when new records enter the filter or change sort order. Track predicate/group dependencies or query-group snapshot generations.

## 19. When Warm-Up Should Not Run or Should Stop

Warm-up must have **stop conditions**:

- Source exceeds CPU, DB connection usage, or p95 load latency thresholds.
- Redis nears `maxmemory` and evictions climb: new warm keys are evicting the active working set.
- New cache schema/serializer has bugs: warming merely multiplies unusable payloads.
- Source replica lags too far behind the required version.
- Candidate count exceeds budget or hotness history is stale.
- Permission/tenant mapping errors, PII exposure, or unverified data scope.
- Release is rolled back or generation is no longer active.
- An active incident is underway: continuing to warm hinders infrastructure recovery.

**Do not roll back the database or halt the whole service simply because a few background keys failed to warm**, unless an explicit contract states the app cannot operate safely without them. Normally, warm-up errors are logged, throttled/stopped, and subsequent requests fall back to lazy loading with timeouts and safe fallbacks.

## 20. Monitoring Warm-Up Results: Coverage Is Not Hit Rate

A useful dashboard:

| Metric | Question to Answer |
| --- | --- |
| `warmup_candidates_total` | How many keys did the plan intend to try? |
| `warmup_started_total` | How many jobs actually started? |
| `warmup_success_total` | How many keys were populated/confirmed valid? |
| `warmup_failure_total` | Failures by source, cache write, serializer, version, or timeout? |
| `warmup_skipped_total` | How many keys were already warm, oversized, out of scope, or over budget? |
| `warmup_duration_seconds` | How long did priority keys take? |
| `warmup_source_qps` and concurrent loads | Did warm-up overload the source? |
| `warmup_bytes_estimated` | How much memory/weight was added? |
| L1/L2 cache hits/misses | Were warmed entries actually reused? |
| `origin_load_total`, origin QPS peak | Did peak origin load drop during traffic shift? |
| p50/p95/p99 API latency | How did user latency change? |
| Eviction count, heap/GC, Redis memory | Did warm-up displace other useful keys? |
| Stale hits / version mismatches | Did warm-up publish outdated snapshots? |

**Coverage** can be calculated as:

\[
\mathrm{warmup\ coverage}
= \frac{\mathrm{candidate\ keys\ confirmed\ valid}}
{\mathrm{eligible\ candidate\ keys}}
\]

For example, 90/100 candidates valid gives 90% coverage. Yet **90% coverage does not prove 90% of traffic hits**: the remaining 10 unwarmed keys could account for 80% of requests. Also track **traffic-weighted coverage** or endpoint hit rate during ramp-up.

### An Illustrative Before/After Measurement

~~~text
Without warm-up:
  First 60 seconds: origin peak = 350 QPS
  GET product p99 = 420 ms

Selective warm-up with 20 source QPS budget:
  First 60 seconds: origin peak = 210 QPS
  GET product p99 = 180 ms

Trade-off:
  130 proactive loads executed before traffic shift
  Redis/Caffeine memory rises with retained entries
~~~

These are **illustrative figures**. Real impact requires comparing under matching releases, traffic, Redis/source state, memory, and mutation rates. Never conclude a lower origin peak means total source calls decreased.

## 21. Testing Warm-Up Across Rollout Scenarios

| Scenario | Expected Outcome |
| --- | --- |
| New Caffeine instance starts empty | Warms only candidates; does not copy entire old instance cache |
| Redis L2 already holds valid v2 values | Avoids redundant DB queries; can use L2 to warm L1 |
| Redis has v1 only, green code uses v2 | Does not deserialize v1 with incompatible v2 logic |
| Warm batch has 100 keys, concurrency limit 4 | Never exceeds granted concurrent source loads |
| Source crosses latency/error threshold | Warm throttles or stops; never starves live requests |
| Two instances warm the same hot key | Deduplication/load caps hold, or duplicate loads stay within budget |
| Writer commits v19 while warm reads v18 | Does not overwrite v19 with snapshot 18 |
| List membership changes mid-warm | Generation/snapshot check prevents serving stale list against contract |
| Negative cache ABSENT from before INSERT | Does not warm and preserve stale ABSENT after product creation |
| Warm timeout or Redis write error | Failure recorded; lazy fallback works; no false completion report |
| Payload exceeds size limit | Skipped or routed to proper tier; does not bulk-evict hot set |
| Rollback from green to blue | Blue still reads v1 namespace cleanly; v2 keys have TTL/cleanup |
| Health check during active warm | Readiness follows contract; never hangs forever on one cold key |
| Tenant-isolated data | Never leaks data via under-scoped keys or system tokens |

### Controlled Race Testing

Place barriers/latches to enforce the exact order:

~~~text
1. Warm leader starts source read for product:42, holds version 18 result.
2. Another writer commits version 19.
3. Cache invalidation/update for version 19 completes.
4. Release warm loader so it attempts to write version 18.
5. Verify cache did not regress and reads requiring minVersion=19 never see 18.
~~~

A sequential "run warm then update" test cannot catch stale repopulation; you must construct races over **completion order**.

## 22. Practice Exercises

### Exercise A — Pick Top 3 Warm Groups

Post-deploy, an app has a 5 KiB config key used by every request, 100 hot product details, 20,000 low-repeat search queries, and 30 4 MiB reports. You have a budget of 100 MiB and 300 source calls. Pick the initial priority set.

**Hint:** the config and hot product details are usually worth warming first; custom searches and rare reports should not be chosen merely for high miss cost. Use `p(read soon)`, size, and source cost to finalize.

### Exercise B — Serializer Change

Cache v1 holds a DTO without `currency`; v2 requires `currency`. Should you copy v1 JSON to v2 keys and default `currency="VND"` for every product?

**Hint:** no, unless proven source data is always VND and old values match the new logic. Recompute from source or apply a schema/version-verified transformation.

### Exercise C — Ten Instances Prewarming Together

Each instance warms the same 500 keys from the database. How many source calls can happen without a shared cache tier or coordination? Suggest two ways to reduce load.

**Hint:** up to 5,000 calls; warm Redis L2 once then populate L1, shard candidates across instances, use a cluster rate limiter, or deduplicate jobs.

### Exercise D — Warm-Up Raises Hit Rate but Increases Evictions

After warming, hit rate rises 2 percentage points, yet Redis evictions double and important keys repeatedly reload. Should this warm-up be declared a success?

**Hint:** not yet. Measure origin load, p95/p99, memory, hot-key evictions, and freshness; shrink candidate set or separate cache-group budgets.

### Exercise E — Data Changed Mid-Warm

A warm job reads version 10, a writer commits version 11 and `SET`s version 11 in cache, and then the warm job writes version 10. Why doesn't `SET NX` solve every case?

**Hint:** `NX` prevents overwriting when the key **exists**, yet when the key is empty, an old value can still be published. You need version/generation/fencing and a sufficiently fresh source.

### Exercise F — Readiness and Timeouts

Startup must warm 5,000 entries, yet the DB is overloaded and each entry takes 2 seconds. If readiness waits forever for all 5,000 entries, what happens during rollout?

**Hint:** new instances never become ready, old instances may shrink during rolling deploy, cutting serving capacity and prolonging an outage. Gate only on a minimal critical set with timeouts/aborts and lazy fallback.

### Exercise G — Post-Warm TTLs

A batch of 10,000 keys warms in 2 seconds with the same 300-second TTL. Does warming eliminate the load spike 5 minutes later?

**Hint:** no; it may merely defer the spike until TTL expiration. Use per-entry TTL jitter, batch pacing, and single-flight for hot keys.

## 23. Production Deployment Checklist

- [ ] Identified **why the cache is cold**: new local instance cache, new namespace, Redis data loss, or derived algorithm change.
- [ ] Selected hot-key candidates from read frequency/recency, miss cost, size, and early-read probability.
- [ ] Partitioned and budgeted by tenant, endpoint, and cache group; never warm the entire database.
- [ ] Manifest specifies release/schema version, QPS caps, concurrency, memory/weight, and deadlines.
- [ ] Warm mechanism includes a kill switch, retry budget, timeouts, and priority for user traffic.
- [ ] Never blocks readiness indefinitely; warms only the minimal required critical set before traffic.
- [ ] Caffeine L1 scoped per JVM; Redis L2 scoped to shared keyspace and cluster budget.
- [ ] Deduplicates/coalesces warm jobs with live misses on the same key.
- [ ] On schema changes, cache keys or serializers are versioned; rollback never requires flushing all of Redis.
- [ ] Warmed values come from a sufficiently fresh source; source version/generation checked under concurrent writes.
- [ ] Old warm loaders cannot overwrite newer entries; stale repopulation prevented.
- [ ] Keys enforce tenant, permission, and parameter isolation; never warm unauthorized PII/sessions/personalized results.
- [ ] TTL, jitter, eviction, and capacity evaluated so warming never evicts the hot set.
- [ ] Lazy-loading fallback active when warming fails without faking cache readiness.
- [ ] Measure coverage, L1/L2 hits, peak source QPS, p95/p99, memory, evictions, errors, and stale results.
- [ ] Tested canary/rolling/blue-green, parallel multi-instance warm, rollback, and concurrency races.

## Summary

**Selective warm-up after deployment or version change** populates **the cache entries with the highest usage probability and latency payoff** before live traffic causes cold misses. It is especially helpful when JVMs/Caffeine restart, Redis rotates namespaces, or schemas/serializers/derived algorithms change. However, warm-up **is not loading all data**: it requires hotness, size, source cost, deadlines, rate limits, concurrency limits, memory budgets, and clean rollback paths. With Caffeine, each instance owns a local cache; with Redis L2, instances share results yet still need coordination; with Spring Cache, warm through the right loader/proxy and exact key format. Every warm job must obey **version/generation, post-commit invalidation, authorization, and TTL** so stale data is never published. Evaluate by **traffic-weighted coverage, origin peaks, p95/p99, evictions, cache memory, and actual freshness**, not just the count of loaded keys.
