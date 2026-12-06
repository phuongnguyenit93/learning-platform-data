# Preloading Popular Keys at Startup

## 1. Why Warm Up the Cache Before Receiving Traffic?

In the **cache-aside** pattern, an application typically populates the cache only when a read request arrives and encounters a **cache miss**. While simple, this has a drawback right after application startup, a new release deployment, or a cache loss: many popular keys are absent from memory, causing the first wave of requests to query the database, downstream APIs, or compute layer all at once.

**Cache preloading** (*pre-warming* or *cache warm-up*) is proactively loading a **set of keys predicted to be read frequently** before or right as the application begins serving traffic. The goal is not to cache every record, but to increase the likelihood that early critical requests achieve a **cache hit**, avoiding latency and source-load spikes.

For example, an e-commerce site typically has 200 featured products. When each application replica using in-JVM Caffeine starts up, its local cache is initially empty. If those 200 products are loaded in a controlled way ahead of heavy request volume, the home page can serve fast right from the start. However, if dozens of replicas load simultaneously without limits, warm-up itself can turn into a **cache stampede**.

This lesson belongs to the **Data Refresh** chapter of the **DATA_CACHING** module. The overall module goal is to reduce latency and data source load while controlling correctness, freshness, and capacity; therefore, warm-up must work hand in hand with key design, TTL, eviction, invalidation, load limiting, and measurement.

After this lesson, you should be able to:

1. Distinguish startup preloading from on-demand loading and refreshing existing data.
2. Choose a popular key set that is small enough, properly scoped, and still valid.
3. Decide whether **readiness** should wait for warm-up or let it run in the background.
4. Design warm-up with **concurrency, rate, and time bounds**, avoiding multi-replica load spikes.
5. Apply these techniques to Caffeine, Redis, and Spring Cache, recognizing L1/L2 cache tier interactions.
6. Evaluate real effectiveness, including load cost, utilization of preloaded entries, and stale-data risk.

## 2. Understanding the Three Ways Data Enters a Cache

| Mechanism | When Triggered? | Strength | Primary Risk |
| --- | --- | --- | --- |
| **Lazy loading / cache-aside** | Read request hits a cache miss | Stores only data actually requested | High latency and load surge when cache is cold |
| **Preloading / warm-up** | Proactively at startup, pre-campaign, or after a planned event | Cuts misses for predicted hot keys | Loading wrong keys, wasting capacity, overloading source |
| **Refresh** | Existing entry needs newer data per policy | Improves freshness while keeping read path steady | Synchronized refreshes, late new results, source failures |

**Preloading is not the same as refresh.** Warm-up usually addresses a cache lacking useful entries in a process or new generation. Refresh handles an entry already cached that needs a newer version. A warm-up routine can incorporate refresh, yet its goal must be explicit: **warm up**, **renew**, or **discard invalid copies**.

### "Cold Cache" Has Multiple Levels

```text
Case 1: App A starts up, fresh Caffeine L1 => L1 is cold.
Case 2: Shared Redis L2 still holds valid data => L2 is warm.
Case 3: Redis just restarted with no data => L2 is cold.
Case 4: Deploy changes schema/namespace from v7 to v8 => v8 generation is cold.
```

In Case 1, L1 warm-up can pull data from Redis L2 instead of querying the database. In Case 3, if every replica hits the database directly, source load can surge sharply. In Case 4, retaining v7 data does not help if the new application only reads v8 keys.

Before writing warm-up code, always identify **which tier is cold** and **which source will bear the loading cost**.

## 3. The Cost of Cold Starts and the Benefit of a Hot Set

Suppose an API receives 1,000 reads per second. When the cache is warm, hit rate is 95%; shortly after startup, it is only 20%. For simplicity, assume each miss causes one database read:

```text
Warm cache:
  1,000 x (1 - 0.95) = 50 DB reads/second

Cold cache:
  1,000 x (1 - 0.20) = 800 DB reads/second

Assumed load increase:
  800 / 50 = 16x
```

These figures are **illustrative**, not benchmarks of Caffeine or Redis. If traffic concentrates on a few hot keys with single-flight, actual loads may be lower than misses. Conversely, without cross-replica coordination, one key may be loaded repeatedly by every replica.

Preloading the right **hot key set** improves this window at far lower cost than loading the entire database. However, if the 200 keys are poorly chosen, warm-up consumes memory and I/O without improving real request hit rates.

### The Goal Is Not "100% Full Cache"

Success criteria should be:

- Critical read paths suffer fewer misses during the **startup window**.
- Source databases/APIs **stay within load budgets** when multiple instances deploy together.
- Loaded entries have **the right version and access permissions**.
- Memory used for warm-up does not evict more valuable entries.
- When warm-up fails, the app has clear readiness, retry, and fallback policies.

## 4. Selecting the Popular Key Set from Data

A useful cache usually exhibits skewed access: a small subset of keys receives most hits. Keys to preload can come from:

1. **Recent access statistics:** top-N by read count over the last 15 minutes, 1 hour, or several days depending on product stability.
2. **Known business priorities:** featured products, common configs, main menus, upcoming campaign landing pages.
3. **Prior operational runs:** recently recorded hot keys persisted in a dedicated metadata store.
4. **Miss cost:** a key read slightly less often that takes 500 ms to compute can be more worth warming than a 2 ms lookup.
5. **Startup-time relevance:** keys needed immediately after deploy differ from keys popular over the week that are no longer relevant.

**Never list all keys in Redis to measure popularity.** Key presence reveals nothing about true access frequency; some keys may already be stale, near expiration, or from an old version.

### 4.1. Top-N by Hits Is Not Always Optimal

Consider three groups:

| Group | Reads/min | Source Load Cost | Storage Size | Observation |
| --- | ---: | ---: | ---: | --- |
| A: product config | 6,000 | 2 ms | 2 KiB | Hot, but misses are very cheap |
| B: category recommendations | 500 | 180 ms | 30 KiB | Fewer reads, but misses are expensive |
| C: rare reports | 10 | 2 s | 5 MiB | Expensive misses, but rarely used |

No single ordering fits all cases. An illustrative ranking method:

```text
estimatedBenefit(K) =
    predictedRequestsDuringWarmupWindow(K)
    x probabilityOfMissWithoutWarmup(K)
    x expectedCostPerMiss(K)

priority(K) ≈ estimatedBenefit(K) / estimatedCacheBytes(K)
```

This formula is an **evaluation framework**, not Redis or Caffeine's default eviction algorithm. Also weigh freshness, load time, tenant scope, source quotas, and the risk an entry gets evicted immediately after warming.

### 4.2. The Hot Set Needs an Updatable Source

Example metadata:

```json
{
  "cacheRegion": "productDetails",
  "schemaGeneration": "v8",
  "generatedAt": "2026-12-05T00:00:00Z",
  "keys": ["SKU-42", "SKU-99", "SKU-120"],
  "sourceWindowMinutes": 60,
  "maxKeys": 200
}
```

This is a **hypothetical manifest structure**, not a mandatory format. In production, validate the manifest source, check list age, cap key count, and verify schema version. Never reuse an outdated list without checking campaigns, user distributions, or key-format changes.

**Authorization warning:** If results depend on tenant, locale, currency, or user permissions, keys and warm lists must represent the full context. Never warm private user data into an improperly partitioned shared cache just to boost hit rates.

## 5. Sizing the Hot Set: Bounded by Capacity and Time

A practical warm-up policy typically enforces multiple budgets:

| Budget | Question to Answer |
| --- | --- |
| **Max key count** | At most how many keys should be warmed per instance/region? |
| **Capacity** | Does the total weight of warmed items fit within RAM and eviction limits? |
| **Time** | How many seconds remain before serving traffic? |
| **Source load** | How much extra QPS can the database/API absorb? |
| **Concurrency** | How many concurrent loaders are allowed per pod and cluster-wide? |
| **Freshness** | If the list/values change, what invalidation or versioning handles it? |
| **Error tolerance** | How many failed key loads are acceptable before marking degraded? |

### A Planning Calculation

Suppose we warm **400 keys**, average load takes **50 ms**, with at most **8 concurrent loaders**:

```text
Ideal load time if all 8 slots stay busy:
  400 x 0.05 seconds / 8 = 2.5 seconds

Ideal load throughput of one pod at 50 ms:
  8 / 0.05 = 160 loads/second
```

This is only an **assumption-based estimate**: it omits queuing, connection setup, JVM startup, varying payload sizes, retries, or source latency rising under load. If 6 pods start simultaneously, peak rate can reach roughly `6 x 160 = 960` loads/second unless they share results or enforce a cluster quota. If the database only tolerates 100 warm-up QPS, **a rate limit or cluster quota is mandatory**, even though 8 loaders per pod looks small.

**Concurrency limits differ from rate limits:** capping at 8 concurrent tasks does not keep launch rates below 100 requests/second if each task finishes very quickly. Nor should you allow an unbounded queue just to load every key at any cost.

## 6. Where Does Warm-up Fit in the Startup Lifecycle?

Three approaches exist:

| Approach | Readiness | Strength | Trade-off |
| --- | --- | --- | --- |
| **Synchronous critical warm-up** | Ready only after the critical set finishes or meets threshold | Cuts misses right as traffic arrives | Longer startup; source failure can block readiness |
| **Asynchronous/background warm-up** | App becomes ready early; warming continues with bounds | Faster availability, does not block deploys | Early requests suffer some misses |
| **Tiered critical + background** | Small critical set gates readiness; remainder runs in background | Balances startup latency and cache coverage | Needs metrics, deadlines, and two-phase coordination |

A prioritized flow:

```mermaid
flowchart TD
    A["Application starts"] --> B["Validate config and hot-keys metadata source"]
    B --> C["Identify bounded critical hot set"]
    C --> D["Load critical group with deadline and concurrency limit"]
    D --> E{"Readiness threshold met?"}
    E -->|Yes| F["Enable readiness to receive traffic"]
    E -->|No| G["Per policy: stay not-ready or mark degraded"]
    F --> H["Load background group within remaining quota"]
    H --> I["Monitor hit rate, DB QPS, staleness, and load errors"]
    G --> I
```

### 6.1. Liveness Is Not Readiness

- **Liveness** checks whether the process is alive or deadlocked; never trigger infinite restart loops just because a few warm keys failed.
- **Readiness** signals the process can handle traffic per service contract. If the service only operates safely once a critical dataset is loaded and the source cannot absorb cold misses, readiness can depend on a warm-up threshold.
- **Startup probes** (where infrastructure supports them) prevent misjudging a process with expected startup duration, but do not verify the cache is warm.

There is no rule requiring **100% of the hot set to finish before readiness**. An app with a safe lazy fallback can become ready even with 20% unwarmed. Policy depends on SLOs, miss cost, and source capacity.

### 6.2. Set Deadlines per Phase

```text
Total startup: max 30 seconds per deployment budget
Critical warm: max 5-second budget
Background warm: runs after ready, max 2 minutes
Each source load: client/driver timeout, e.g., 500 ms
Queue wait: must not exceed remaining deadline
```

Numbers are illustrative, not universal defaults. If warming runs slower than expected, have a clean stop or degraded path—never let one hung future block a pod from ever taking traffic.

## 7. Controlled Warm-up Algorithm

A typical design takes two inputs: a prioritized key list and a time-bounded loader.

```text
warmUp(region, manifest, startupBudget):
    validateRegionAndGeneration(manifest)
    keys = deduplicateAndRank(manifest.keys)
    keys = takeAtMost(keys, maxWarmKeys)
    keys = filterByTenantScopeAndCurrentRules(keys)

    for each key while within budget:
        if cache has valid entry:
            markAlreadyWarm(key)
            continue

        // Single-flight to coalesce with real requests on the same key
        flight = getOrCreateFlight(key)
        if new flight:
            admitWithBoundedQueueAndSourceQuota(flight)
        waitOrObserveWithinDeadline(flight)

    recordLoadedSkippedFailedAndLatency()
    cancelQueuedWorkPastDeadline()
    doNotPublishResultsFromOldGeneration()
```

**Non-negotiable safeguards:**

1. **Check cache before loading:** avoid re-reading Redis/Caffeine keys that already hold valid values.
2. **Cap key count and deduplicate:** a list with 10,000 duplicates of the same SKU must not become 10,000 requests.
3. **Bound source load:** warm-up must share or draw from an allocated query budget, avoiding excessive contention with live traffic.
4. **Enforce source timeouts:** timing out a future does not necessarily abort the underlying JDBC/HTTP call; configure driver timeouts and real cleanup.
5. **Prevent stale fills:** if the source updates/invalidates mid-warm, old load results must not overwrite newer values.
6. **Distinguish errors:** confirmed record absence differs from timeouts/network errors; never cache transient errors as "not found."

### Avoid Having Warm-up Starve Real Requests

If warm-up consumes every query slot, user requests queue behind non-urgent preloads. Reserve budget for live traffic, prioritize flights that live requests have joined, or throttle warm-up concurrency when `source_qps`/source p95 crosses a threshold.

## 8. Caffeine: Preloading Local Cache in Java

Caffeine is an **in-JVM** cache. Each time a new cache is created at process startup, it begins empty; it does not inherit RAM from a previous JVM or another pod.

An example with a Java configuration bean and repository:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.time.Duration;

@Configuration
class ProductCacheConfiguration {
    @Bean
    Cache<String, ProductDto> productLocalCache() {
        return Caffeine.newBuilder()
            .maximumSize(5_000)
            .expireAfterWrite(Duration.ofMinutes(10))
            .recordStats()
            .build();
    }
}
```

Using an `ApplicationRunner` to warm a **small, managed, bounded** key set:

```java
import com.github.benmanes.caffeine.cache.Cache;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.stereotype.Component;
import java.util.List;

@Component
class ProductHotKeyWarmup implements ApplicationRunner {
    private final Cache<String, ProductDto> productLocalCache;
    private final ProductRepository repository;

    ProductHotKeyWarmup(Cache<String, ProductDto> productLocalCache,
                        ProductRepository repository) {
        this.productLocalCache = productLocalCache;
        this.repository = repository;
    }

    @Override
    public void run(ApplicationArguments args) {
        // Example: small critical set only; list must come from a trusted source.
        List<String> hotSkus = List.of("SKU-42", "SKU-99", "SKU-120");

        for (String sku : hotSkus) {
            try {
                // get(key, loader) avoids duplicate computation for the same key
                // within this cache instance per Caffeine's contract.
                productLocalCache.get(sku, repository::findBySku);
            } catch (RuntimeException loadFailure) {
                // Do not swallow silently: record metrics/logs and apply readiness policy.
                // Example continues so remaining keys can still be attempted.
            }
        }
    }
}
```

**This is a minimal illustration**, not a production warm-up pipeline handling every failure mode: `ProductDto`, `ProductRepository`, query timeouts, logging, error counters, and readiness policies must be added per project.

Notes:

- `ApplicationRunner` runs during Spring Boot startup, and synchronous work inside `run` lengthens startup. Use this direct approach only for small sets with timed-out sources; for larger sets, use bounded background workers and explicit readiness signals.
- `get(key, mappingFunction)` on Caffeine coordinates per-key computation within that cache; it is **not a distributed lock** across pods.
- `maximumSize(5_000)` bounds entry count, not retention guarantees if later traffic shifts. Eviction still occurs.
- `expireAfterWrite(10 minutes)` measures age from write time. **Warming too early** leaves entries close to expiration when traffic starts. Monitor the gap between load and serve times.
- If the loader returns `null` for a non-existent key, Caffeine does not store null as a regular cache entry; design separate negative caching if needed.

### Why Not Load Everything in an Unbounded Loop?

With tens of thousands of keys, a synchronous loop lengthens startup and risks hitting deployment timeouts. Switching to an `ExecutorService` with an **unbounded queue** is equally dangerous: it merely trades wait time for piles of futures sitting in RAM. Use semaphores/bounded executors, key caps, deadlines, and background rejection policies.

## 9. Spring Cache: Warm the Right Provider and Avoid Self-Invocation

Spring Cache provides an abstraction via `@Cacheable`, `CacheManager`, and cache region names. Given a method:

```java
@Cacheable(cacheNames = "products", key = "#sku")
public ProductDto getProduct(String sku) {
    return repository.findBySku(sku);
}
```

there are two ways to preload:

**Approach A — call the method through a valid Spring proxy:** From another bean, invoke the `@Cacheable` service bean so calls pass through the interceptor. On miss, the method runs and the provider updates the cache. **Self-invocation via `this.getProduct(sku)` inside the same bean** typically skips the proxy under default Spring proxy mode, failing to cache.

**Approach B — write via the explicit cache API** when finer control is needed:

```java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;

Cache products = cacheManager.getCache("products");
if (products != null) {
    String sku = "SKU-42";
    if (products.get(sku) == null) {
        ProductDto value = repository.findBySku(sku);
        if (value != null) {
            products.put(sku, value);
        }
    }
}
```

This shows the core logic; real code belongs in an appropriate bean/method. **Check-then-put is not atomic**, so competing loaders/readers require single-flight, version/fencing, or suitable coordination. With `TransactionAwareCacheManagerProxy`, `put` operations may be deferred inside active transactions; verify commit boundaries and never use warm-up to publish uncommitted data.

### Spring Lifecycle Pitfalls

Avoid issuing large volumes of network queries in `@PostConstruct`: beans, proxies, transactions, connections, and readiness may not yet be in a suitable state for long warm-up routines. `ApplicationRunner`, `ApplicationReadyEvent`, or a dedicated coordinator may fit better depending on requirements; **startup events do not guarantee no traffic has arrived**, and async listeners do not block readiness by default. If readiness must depend on warm-up, build an explicit readiness signal and test it in the deployment environment.

**Backend defines scope:** with Spring Cache backed by Caffeine, warming warms only that JVM. With Spring Cache backed by Redis, entries go into shared Redis, so one pod can warm for many pods if they share namespace and version.

## 10. Redis: Check the Shared Tier Before Loading

In Redis, keys may already exist before a new application instance boots. Unlike in-RAM Caffeine, **shared Redis may already be warm**; never blindly wipe Redis on startup only to reload from the database.

Example namespace layout:

```text
productDetails:v8:SKU-42
productDetails:v8:SKU-99
productDetails:v8:SKU-120
```

Illustrative Redis commands:

```redis
# Quickly check known keys from the manifest.
MGET productDetails:v8:SKU-42 productDetails:v8:SKU-99

# Example only: set a value with TTL after loading/checking the source.
SET productDetails:v8:SKU-120 "{\"sku\":\"SKU-120\",\"version\":11}" EX 300

# Inspect remaining TTL of a key.
TTL productDetails:v8:SKU-120
```

These commands **do not form an atomic warm-up algorithm**: a writer can change the data between the source read and `SET`. If business rules forbid overwriting with older data, guard with versions/generations and atomic compare-and-write or equivalent design. When setting TTLs, align value and lifetime policies.

### 10.1. Pipelining and Bulk Loading

For larger key sets, **pipeline** Redis checks/writes to cut round trips, and batch-load from the source where the repository supports it. However:

- Pipelining only changes how multiple Redis commands are sent; it **does not merge SQL queries** or make the whole batch commit atomically.
- Never send unbounded batches; batch sizes and in-flight command counts must respect CPU/memory/network budgets.
- `MGET` fits string keys and known key lists; Redis Cluster requires respecting hash-slot rules for multi-key operations.
- Never run `KEYS productDetails:*` on busy Redis to guess a hot set; `SCAN` for admin traversal still **provides no popularity ranking** and consumes I/O.
- Avoid overwriting a valid newer value with an older load simply because warm-up ran afterward; pick an appropriate version-check strategy.

### 10.2. One Pod Warms Redis, Many Pods Share It

If 10 pods share one Redis namespace, having every pod load 500 keys from the database can trigger **5,000 source reads** instead of 500, even for identical target data. Mitigations:

1. Have a single coordinator or dedicated job warm Redis L2, while other pods check/read L2.
2. Use per-key single-flight/distributed locks with deadlines and token-checked unlocks; never confuse locks with data versions.
3. Enforce a cluster-wide warm-up quota (QPS/concurrency), even when each pod has a local limit.
4. Populate per-pod L1 from **already-warmed Redis** instead of all pods hitting the database.

A **TTL-based distributed lock** does not stop the owner's work when the lease expires. The old owner can return late and overwrite newer data; use version/fencing if your consistency contract requires it.

## 11. Two-Tier Caching: Warm L2 Then L1

In this topology:

```mermaid
flowchart LR
    A["App A: Caffeine L1"] --> R["Redis L2"]
    B["App B: Caffeine L1"] --> R
    R --> D["Database"]
    W["Warm-up coordinator"] --> R
```

A sensible sequence in many cases:

1. **Verify Redis L2 uses the right namespace/schema version.**
2. Coordinator loads missing critical keys into L2 under load limits.
3. Each pod uses L2 to warm a small L1 subset, avoiding direct DB queries from every pod.
4. Enable readiness per each pod's contract; background sets can load afterward.
5. On source updates, emit invalidations/versions to **both L1 and L2** per system guarantees.

**L2 does not have to finish 100%** before L1 can warm. If Redis is unreachable, you can choose to fail readiness, degrade to rate-limited DB reads, or skip warming depending on requirements. What you must never do is silently bypass limits and let 10 pods hammer the source simultaneously.

### Rolling Deploy vs. Full-Cluster Restart

- **Rolling deploy:** older pods continue serving and Redis L2 stays warm; new pods warm from the shared tier cleanly in waves.
- **Full-cluster restart or namespace change:** multiple caches are cold together; surge risk is higher, so use a dedicated warm job, canaries, and cluster-wide caps.
- **Sudden scale-out:** many new pods boot with cold L1s at once; if each warms 1,000 keys, L2 read traffic scales with pod count. Even without DB reads, Redis can suffer network/CPU saturation.

Never assume "startup warm completed on App A" means all pods or cache regions are ready.

## 12. TTL, Eviction, and Invalidation During Warm-up

Preloading a value into cache only helps if it is **still valid** when needed.

### 12.1. TTL Starts Before Traffic Arrives

If `expireAfterWrite = 60s` and a key warms at `t = 0s`, yet slow startup keeps the app from taking traffic until `t = 70s`, that entry has already expired. Warm-up loses its effect.

Fixes include warming critical entries closer to readiness, aligning TTL with freshness requirements, or using refresh properly. **Never increase TTL merely to keep the cache warm if data may not be that stale.**

### 12.2. Eviction Can Drop Newly Warmed Entries

If Caffeine is capped at 5,000 entries and warm-up pushes 20,000 entries, capacity eviction drops entries. Overloading wastes CPU/DB QPS without improving hit rates. Size the hot set to fit **entry count or weight limits**; when value sizes vary, estimate memory per data domain.

### 12.3. Invalidation Can Occur Mid-Load

```mermaid
sequenceDiagram
    participant P as Preloader
    participant DB as Database
    participant W as Writer
    participant C as Cache
    P->>DB: SELECT K
    DB-->>P: V10
    Note over P: Pauses before PUT
    W->>DB: UPDATE K = V11, COMMIT
    W->>C: INVALIDATE K
    C-->>W: ACK
    P->>C: PUT K = V10
    Note over C: Warm-up writes back stale value
```

This is a **stale fill**: a preloader is still a loader and can race with updates/invalidations. It gets no exemption just for running at startup. Protections:

- Attach source version to values and publish only when version meets known floors.
- Use namespace generations/epochs; preloaders write to the generation they read, never into a newer post-invalidation generation.
- Make version/generation checks **atomic with the write** within the protected cache scope; checking and PUTting in two separate steps lets invalidation slip in between.
- Have a strategy to reload or drop results if the version changed.

If a cache lacks fencing/versioning, acknowledge that the system provides eventual consistency bounded by TTL/retries rather than claiming warm-up guarantees the latest data.

## 13. Can Warm-up Increase Load Instead of Reducing It?

Yes, if:

- You preload many keys that real requests rarely read.
- Every pod performs the same source load without checking shared caches.
- Concurrency/rate limits are missing, or warm jobs outprioritize live traffic.
- The manifest is stale, carrying wrong-context keys or old cache versions.
- Warm-up retries failures aggressively and causes a retry storm.
- Entries expire right after warming, get evicted, or a deployment bumps the generation again.

### Separating Data-Loading Paths

```text
Real requests ─┐
               ├─> shared source loader budget ─> Database/API
Warm-up job ───┤
Refresh job ───┘
```

If warm and refresh use an unbounded executor while real requests are throttled elsewhere, the source can still overload. Monitor **all** data-loading paths, not just cache misses on HTTP endpoints.

### Retries When Warm-up Fails

Failures can be classified as:

| Outcome | Reference Handling |
| --- | --- |
| **Confirmed non-existent key** | Skip or negative-cache with a separate TTL if required |
| **Timeout / transient network error** | Bounded retries, exponential backoff + jitter, honor total deadline |
| **DB overloaded or circuit open** | Stop/throttle warm; do not push extra load onto the source |
| **Wrong schema/version data** | Do not publish; alert on config error and fix manifest |
| **Insufficient cache capacity** | Shrink hot set, prioritize critical keys, inspect evictions |
| **Preloader stopped by deploy/scale-down** | Clean up tasks/connections; prevent old owner from late writes to new generation |

**Never treat a timeout as "key does not exist."** Storing transient errors as negative cache entries can hide real products from users for the entire TTL.

## 14. Measuring Effectiveness After Startup

Evaluating warm-up requires both **key-selection quality** and **loading cost**:

| Metric | Question |
| --- | --- |
| `warmup_candidates_total` | How many keys were in the candidate list? |
| `warmup_loaded_total` / `already_present_total` | How many entries were actually loaded vs. already cached? |
| `warmup_failed_total` / `skipped_total` | How many keys failed, were throttled, or were ineligible? |
| `warmup_duration_ms` | How long was startup delayed? |
| `warmup_source_qps` / `db_active_connections` | How much source load did warm-up generate? |
| `warmup_inflight_loads` / `queue_depth` | Did loads hit limits or build queue backlogs? |
| `warmup_key_used_total` | How many preloaded entries were actually read by requests after ready? |
| `cold_start_cache_hit_rate` | How did hit rate change in minutes 1, 5, and 15? |
| `api_latency_p95_p99` | Did users see lower tail latency? |
| `cache_evictions_after_warmup` | Were warmed entries evicted quickly due to memory limits? |
| `stale_values_served` / `version_mismatch` | Were stale values loaded or served past limits? |
| `readiness_delay_ms` | Did warm-up delay serving or rollout? |

Metric names are **design suggestions**, not built-in metrics provided out of the box by Caffeine, Redis, or Spring Cache. Never put individual `cacheKey` values in time-series labels; key count will explode cardinality.

### Ratio of Warmed Entries Actually Used

Suppose 250 keys are preloaded, yet in the first 5 minutes after readiness only 75 of them are read:

```text
warmup_useful_key_ratio = 75 / 250 = 30%
```

30% alone is neither good nor bad: those 75 keys might carry 95% of traffic. Combine it with **requests served faster**, **source reads avoided**, **preload cost**, and **capacity**. A small set of very hot keys usually beats a large set rarely touched.

### Fair Before/After Comparisons

When evaluating, hold conditions comparable: pod count, traffic, dataset, source latency, and cache settings. Compare:

1. Cold start **without warm-up**.
2. Warming **critical hot set only**.
3. Critical + quota-bounded background warm-up.

Examine hit rate and p95/p99 within the **startup window**, not only 24-hour averages where cold-cache effects wash out in a few minutes.

## 15. Testing Warm-up

### 15.1. Correct List and Scope

```text
Manifest:
  [SKU-42, SKU-42, SKU-99, wrong-tenant key]

Assert:
  SKU-42 is deduplicated.
  Wrong-tenant key is not loaded into shared cache.
  Total keys do not exceed maxWarmKeys.
  Keys/namespace match schema generation.
```

### 15.2. No Load Surge When Multiple Pods Start

```text
Simulate 8 instances starting simultaneously.
Hold source slow using a test latch.

Assert:
  Each instance respects local concurrency.
  Cluster total respects declared source quota.
  Pods sharing Redis do not query DB redundantly without bound.
  Queue depth and wait times stay bounded.
```

### 15.3. Readiness and Load Errors

```text
Critical group has 10 keys; 1 key times out.

Assert:
  Warm-up finishes or transitions state by deadline.
  Readiness matches threshold: not-ready or degraded.
  Startup does not hang forever.
  Live requests still have a defined error/fallback path.
```

### 15.4. Invalidation Mid-Preload

```text
Preloader reads V10 from DB, pauses before cache write.
Writer COMMITs V11, INVALIDATEs K, and bumps generation.
Preloader resumes and tries to publish V10.

Assert:
  Cache does not regress to V10 if system commits to blocking stale fills.
  Old load result is dropped or written to an unread namespace.
```

### 15.5. Caffeine L1 and Redis L2

```text
App A and App B use separate Caffeine L1s and shared Redis L2.
Warm L2 then warm App A's L1.

Assert:
  L2 holds valid entries and App A hits L1.
  App B does not magically hit L1 until warmed in B's JVM.
  App B can fetch from L2 (if configured that way).
  Source invalidation reflects across both tiers per contract.
```

### 15.6. Eviction and TTL

- Load nearly up to/at the cache limit; verify hot entries are not mass-evicted due to an oversized warm set.
- Use a fake clock to verify TTL expires relative to write time, not readiness time.
- Test rolling deploys, concurrent scale-outs, and temporary Redis/DB unavailability.
- Test canceled/timed-out warm jobs: no leaked futures, queue items, connections, or lingering locks.

## 16. Implementation Checklist

- [ ] Identified **cache tier/region to warm**: Caffeine L1, Redis L2, or both.
- [ ] Key list comes from a **trusted metadata source** with age, generation, and size bounds.
- [ ] Keys correctly include tenant/locale/currency/permissions; no cross-user data leaks.
- [ ] Defined a small **critical set** and SLO-based readiness policy; never block indefinitely on all keys.
- [ ] Warm-up/background and real traffic share and obey the **source load budget**.
- [ ] Real timeouts on JDBC/HTTP clients, bounded queues, concurrency caps, and rate limits where needed.
- [ ] Pods do not redundantly load every key from the database simultaneously.
- [ ] TTL, eviction, invalidation, and version/fencing guard against stale loads.
- [ ] Track warm loaded/failed/skipped/used metrics and cold-start p95/p99.
- [ ] Tested cold start, Redis restart, rolling deploy, scale-out, and source errors.

## 17. Self-Check

**Q1.** Why can cache-aside create a database query spike when Caffeine caches on multiple pods start up?

**Q2.** Shared Redis L2 still has all valid keys while Caffeine L1 just restarted. Must you query the database again to warm L1?

**Q3.** An app warms 400 keys, average load takes 50 ms, with 8 concurrent loaders. What is the approximate ideal load time? Why is this not a startup-time guarantee?

**Q4.** If 6 pods each have a concurrency limit of 8, why is the local limit insufficient when the database only allows 100 warm loads/second?

**Q5.** Why might calling `this.getProduct(sku)` inside the same `@Cacheable` bean fail to warm the cache in Spring?

**Q6.** A preloader loads `V10`, a writer commits `V11` and invalidates, and then the preloader PUTs `V10`. What bug occurred and what is the principled fix?

**Q7.** 250 keys are warmed, yet only 75 are used in the first 5 minutes. What is the useful-key ratio? Why can you not evaluate warm-up on this ratio alone?

**Q8.** Why can `expireAfterWrite` cause an early-warmed entry to expire before the app starts receiving traffic?

**Suggested Answers:**

1. Each JVM's L1 starts cold; concurrent misses and per-pod loaders can all hit the source together.
2. No. L1 can populate from already-warm Redis L2 if values, namespaces, and versions match.
3. About `400 x 0.05 / 8 = 2.5 seconds` under ideal assumptions; real runs add queuing, I/O variance, retries, and contention.
4. Up to 48 loaders can run concurrently and launch rates can exceed the budget; cluster-wide rate/quota caps are needed.
5. Self-invocation can bypass the Spring proxy so the `@Cacheable` interceptor does not run. Call via another bean proxy or the proper `CacheManager` region.
6. **Stale fill**; use version/generation with atomic verification at publish time, or discard old results.
7. **30%**; also weigh hits improved, load cost, latency, and data size.
8. TTL begins at cache write time; if startup or queuing drags on, the deadline can pass before traffic arrives.

**Conclusion:** In **DATA_CACHING**, preloading popular keys at startup reduces **cold-start misses**, rather than stuffing the cache full at any cost. An effective process picks the right hot set, distinguishes L1 from L2, aligns with sensible readiness, bounds source load per pod and cluster-wide, and protects freshness when the source changes. Success is measured by **actual reductions in user latency and database load**, not just the count of cached entries.
