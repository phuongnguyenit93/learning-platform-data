# Impact of One-Time Scans Across Large Datasets

## 1. Reading Lots of Data Once Can Slow Down the Cache

In the **DATA_CACHING** module, caching lowers latency and load on the authoritative data source, yet cache capacity is finite. When memory fills, the system must decide **which entries stay** and **which are removed (eviction)** to make room for new data.

Imagine a product lookup API with 300 frequently viewed products. Caffeine or Redis holds those copies, giving normal requests a high **cache hit** rate. A reporting export job starts reading **20,000 different products**, needing each only **once**. If every read goes into the same cache, the export stream can push frequently accessed products out of memory. After the job finishes, users return to familiar products only to suffer cache misses and wait for database reads.

This phenomenon is commonly called **cache pollution** from a **one-time scan** or **sequential scan**: transient data displaces the useful **working set**. The scan job works functionally, yet the caching policy allowed a low-reuse workload to degrade everyday traffic efficiency.

> **Key idea:** One-time access across a large dataset is a **capacity and retention selection** problem, not purely a TTL problem. Resizing the cache or shortening TTL changes symptoms; understand reuse first before deciding.

In this lesson, **one-time scan** means the application reads many distinct keys with low re-read probability while the cache could retain them. This is typical of exports, full catalog walks, periodic syncs, audits, or analytical passes. It does not refer to Redis's **`SCAN`** command, which iterates over the keyspace for its own purpose and mechanism.

## 2. Three Concepts to Separate: Working Set, Admission, and Eviction

### Working Set: Data That Genuinely Needs to Stay Hot

The **working set** is the subset of data accessed frequently enough within a time window that retaining copies yields net benefit. It does not necessarily consist of the newest keys. One product read 1,000 times per minute can be far more worth keeping than 1,000 products appearing once.

An access trace can be split into two groups:

- **Hot keys:** keys reused many times while likely to remain cached.
- **Cold or one-hit keys:** keys read once or rarely re-read before expiring.

This classification is behavioral, not permanent. A once-cold key can turn hot during a promotion; a once-hot key can lose relevance over time.

### Admission: Should a New Entry Enter the Cache?

An **admission policy** decides whether an entry just loaded from the authoritative source deserves cache space, especially compared against an entry already stored. Under simple cache-aside, applications load every cache miss into cache; thus a scan can flood memory with thousands of single-use keys.

A policy capable of **rejecting admission** can preserve more valuable older entries. However, refusing to cache **does not eliminate the initial source query**: requested data still must be fetched from the authoritative source and returned to the caller.

### Eviction: Which Entry Must Leave When Memory Runs Short?

An **eviction policy** picks which entry to remove when freeing space. This differs from **expiration**: TTL expires by time, whereas eviction can remove entries **before TTL ends** due to capacity pressure.

| Mechanism | Decision | Relation to One-Time Scans |
| --- | --- | --- |
| Cache key | Which copies represent the same data? | Scans can generate vast numbers of distinct keys by ID, filter, or page |
| Admission | Is the newly read entry worth caching? | Avoids letting single-read keys take over space |
| Eviction | When full, which entry leaves the cache? | May wrongly evict hot keys to hold scanned keys |
| TTL / expiration | How long may a copy live? | Scans can trigger eviction before TTL; short TTL trims pollution duration yet increases misses |
| Invalidation | When the authoritative source changes, which copies become stale? | Still required after writes; does not stop cold keys from displacing hot ones |

Notably, a **high hit rate before a scan** does not guarantee the cache will withstand an unusual workload. Resilience depends on access distribution over time and how the cache treats newly arriving keys.

## 3. Step by Step: How Does a One-Time Scan Break an LRU Cache?

**LRU (Least Recently Used)** typically favors keeping recently accessed items. When full, the **least recently used** entry leaves the cache. LRU works well for many normal access patterns, yet struggles when a large burst of new keys arrives sequentially.

Suppose a cache holds at most **3 entries**, initially storing A, B, and C. The table lists entries from **least recently used → most recently used**. No keys expire by TTL in this example.

| Step | Key Read | Hit / Miss | Cache After Operation | Evicted Entry |
| --- | --- | --- | --- | --- |
| Initial | — | — | A, B, C | — |
| 1 | A | **HIT** | B, C, A | — |
| 2 | X1 | MISS | C, A, X1 | B |
| 3 | X2 | MISS | A, X1, X2 | C |
| 4 | X3 | MISS | X1, X2, X3 | A |
| 5 | A | **MISS** | X2, X3, A | X1 |

X1, X2, and X3 are three items from the scan job, each appearing once. Although A was just used at step 1, three new key loads push it out of cache. Step 5 must reload A from the authoritative source.

~~~mermaid
flowchart TD
    H["Hot working set: A, B, C"] --> C["LRU cache: 3 slots"]
    S["Scan pass: X1 → X2 → X3 → ..."] --> C
    C --> E["Hot keys get evicted"]
    E --> M["Normal reads after scan suffer MISS"]
    M --> D["Increased DB / source API queries"]
    D --> L["Latency and overload risk increase"]
~~~

Under **pure LRU**, if every new key is admitted and no hot reads interleave, a sequence of at least **C distinct new keys** after the initial state can flush all prior entries out of a cache of capacity **C**. In reality, interleaved hot reads, TTL, admission policies, and approximate LRU algorithms alter exact outcomes.

### Scans Larger Than Capacity: A More Realistic Example

Consider these assumptions:

- Capacity: **1,000 keys**, roughly equal in size.
- Hot working set: **300 keys** already in cache.
- A scan reads **20,000 distinct keys** unlikely to be read again.
- Scan reads arrive consecutively and are all admitted; during the scan no requests revisit the hot working set.

Under pure LRU, after roughly **1,000 new scan key loads**, the previously cached hot keys can be completely displaced. When the scan finishes, the cache mostly holds the **last 1,000 keys of the job**. When the 300 hot keys are requested again, up to **300 misses to reload the working set** can occur on the first pass, on top of the **20,000 source reads already required for the scan**.

Key takeaway from this comparison: **bypassing the cache for the scan does not make the 20,000 records appear for free**. The job still queries the authoritative source once per record processed. Bypassing pays off by **preserving hot copies**, avoiding unnecessary reloads for everyday traffic.

## 4. When Does a One-Time Scan Cause Severe Harm?

Impact depends on more than total scanned records. Examine these ratios and access traits:

| Factor | When Risk Is High | Explanation |
| --- | --- | --- |
| Scan size vs. cache size | Distinct loaded keys far exceed capacity | New keys can replace most existing entries |
| Reuse rate of scanned data | Almost no re-reads within TTL | New entries occupy slots without generating future hits |
| Timing and read density | Fast, continuous stream of keys | Hot keys get no touches to refresh recency |
| Hot working set vs. memory budget | Memory barely fits hot keys | Even a small scan wave triggers harmful evictions |
| Value sizes | Some values are very large | Entry-count caches can lose most bytes to a few entries |
| Miss cost | Source reads are slow or QPS-limited | Hot-key evictions spike p95/p99 and source load |
| Instance count / cache tiers | Every node runs scans and warms caches | Can multiply scanned data and congest shared tiers |

### Reuse Distance Explains LRU

The **reuse distance** of a key is the number of *distinct* keys accessed between two uses of that key. In an ideal LRU cache of capacity **C** without TTL, if at least **C other keys** are accessed between two uses of a key, that key cannot still reside in cache on the second access.

For instance, a cache holds 1,000 items; a product is read again after the system looks up 5,000 distinct new products. A reuse distance exceeding capacity makes eviction likely regardless of prior popularity.

Conversely, if a scan covers only 200 keys and the cache has 5,000 free slots, the scan may trigger zero evictions. **Querying many records is not automatically cache pollution**: the issue is admitting low-reuse copies at the cost of higher-value ones.

### Byte Accounting Matters, Not Just Key Count

Cache capacity can be bounded by **entry count** or **weight/size**. If one export entry holds a 2 MiB list while a normal product entry is 2 KiB, treating both as "one entry" severely skews memory budgets.

With weighted-eviction caches, you can estimate entry size. Yet application-calculated weights may miss object, key, internal structure, and serializer overhead. Measure real memory, apply entry/size caps, and avoid caching huge low-reuse payloads.

## 5. Comparing Eviction Policies Under Scan Workloads

Different algorithms use different signals to decide which entries to retain:

| Algorithm / Policy | Primary Signal | Behavior Under One-Time Scans | Trade-Offs |
| --- | --- | --- | --- |
| **FIFO** | Insertion time | Oldest entries may be evicted even if heavily read | Simple but lacks reuse signals |
| **LRU** | Recency of access | Dense scans push out hot keys because scan keys look fresh | Suits temporal locality; scan-sensitive |
| **LFU** | Access frequency | Long-term hot keys have a chance to survive one-time keys | Old counts can let formerly hot keys linger without aging |
| **Approximate LRU/LFU** | Sampled stats or approximate counters | Usually lowers overhead, yet choices differ from exact LRU/LFU | Must observe behavior on real workloads |
| **Window TinyLFU** | Recency window + frequency sketch for admission | Often curbs single-read keys from displacing valuable ones | Needs time to learn new keys; still has evictions and edge cases |
| **Bypass / no admission for bulk scans** | Application-identified workload semantics | Keeps scan keys out of the hot cache | Misses hits if scanned keys are actually re-read; must identify paths accurately |

### Why Does LRU Suffer Under Scans?

LRU answers "which entry was used **recently**?" rather than "which entry is likely to be used **repeatedly**?" During a scan, newly read X1, X2, and X3 all look "fresh," even with low re-read odds.

### Does LFU Resist Scans Better?

LFU uses frequency instead of recency alone. If A was read 500 times and X1 just once, keeping A generally makes sense. Yet LFU is imperfect: keys hot last week can block newly trending keys unless counters have time-based **aging/decay**. With approximate algorithms, recorded counts also do not equal exact read totals.

### Caffeine's Window TinyLFU

When configured with size bounds, **Caffeine** uses an eviction policy based on **Window TinyLFU**: one area reacts to recent accesses while a frequency estimator decides which candidates deserve the longer-lived main space.

Conceptually:

1. New entries get a chance in a **window** reserved for recent arrivals.
2. When space must be freed, the algorithm weighs the new candidate against a main-space entry using recent frequency signals.
3. Many single-read entries fail to qualify to displace frequently reused items.

This policy generally provides better **scan resistance** than pure LRU, without guaranteeing every hot key stays unconditionally. Scan items still enter the short-lived window, genuinely valuable new keys still need time to be learned, and results depend on cache size, traffic shifts, and request distributions.

**Architectural note:** admission and eviction policies can work together; never assume every cache labeled "LRU" or "LFU" runs exact textbook rules, nor assume every backend supports admission rejection at the same level as Caffeine.

## 6. Measures to Protect the Hot Working Set

### 6.1. Keep One-Time Scan Data Out of User-Facing Caches

If the system **knows upfront** an endpoint operates on bulk data without intending to reuse copies, the clear choice is **reading directly from the authoritative source** or an analytics replica rather than routing through the interactive cache-aside path.

~~~mermaid
flowchart LR
    I["Interactive API"] --> C["Hot product cache"]
    C -->|"miss"| D["Authoritative data source"]
    E["Export / batch scan"] -->|"stream or batch read; do not populate hot cache"| D
~~~

**Bypassing must cover both reads and cache-population writes of the bulk path.** If an export repeatedly calls a **`@Cacheable`** method, merely skipping explicit cache warming in export code is insufficient: cache misses on that method will still populate the cache.

Examine why the scan runs. A full export should stream via cursor or controlled pagination instead of loading everything into heap; avoid long-held transactions and cap QPS so load does not overwhelm the authoritative source directly.

### 6.2. Separate Caches for Different Access Patterns

If scanned data might be reused briefly yet has little value to the hot API, create:

- **Interactive cache:** capacity dedicated to repeatedly viewed user keys, with matching TTL and freshness eviction.
- **Analytics/batch cache:** separate budget, short TTL, or small entry cap to avoid crowding the interactive cache.

Two Caffeine caches with **separate `maximumSize`/`maximumWeight`** reduce slot competition within each cache, though they still share the JVM heap. Two Spring cache names or two Redis prefixes **do not automatically create separate memory limits** inside the same Redis instance under one `maxmemory` policy; isolate instances/resources or enforce true quotas if infrastructure budget isolation is needed.

### 6.3. Pick Suitable Admission/Eviction Policies

When requests arrive through one shared API without cleanly separating scans at the business layer, a policy curbing **one-hit wonders** like Window TinyLFU helps. For Redis, consider an **LFU** policy when access frequencies are heavily skewed.

Still, **LFU at eviction** differs from **skipping admission before writing**: scanned keys still get written to Redis and evicted later under pressure. When bulk workloads are clearly identifiable, bypassing is more direct and easier to reason about.

### 6.4. Reduce Bursts and Control Source Load

If multiple batch workers scan concurrently, dampen impact by:

1. Bounding worker concurrency and source query rate.
2. Sizing batches moderately; avoid loading massive waves of uncached keys at once.
3. Applying dedicated admission or bypass for low-reuse results.
4. Measuring interactive miss spikes during and after scans, not just batch completion time.

**TTL jitter** reduces simultaneous expirations, yet cannot prevent *new* scan writes from evicting hot keys. **Single-flight** prevents duplicate concurrent loads of one hot key, yet does not stop 20,000 distinct scan keys from filling the cache.

## 7. Applying with Caffeine: Capacity Limits and Eviction Tracking

A local Java cache built with Caffeine:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductDto> interactiveCache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .recordStats()
        .build();
~~~

**`maximumSize(10_000)`** bounds nominal entry count; Caffeine's eviction policy enforces the limit. This is not an exact byte limit, and estimated size may fluctuate briefly due to internal maintenance. **`expireAfterWrite`** bounds age since load/write; it does not prevent early removal under capacity pressure.

For weighted policies, use **`maximumWeight`** and **`weigher`** instead of plain entry counts. For example, with byte-array values:

~~~java
Cache<String, byte[]> payloadCache = Caffeine.newBuilder()
        .maximumWeight(100L * 1024 * 1024)
        .weigher((String key, byte[] value) -> value.length)
        .recordStats()
        .build();
~~~

The example sets a **100 MiB budget for total weigher-reported payload weight**; it is not a promise that JVM heap stays strictly at 100 MiB. The weigher must be stable for stored values; mutating a byte array in place after weighing does not recompute weight like a fresh write. Avoid logic and measurement bugs by caching immutable values or replacing entries via controlled `put` calls.

### Metrics to Read from Caffeine

~~~java
var stats = interactiveCache.stats();
double hitRate = stats.hitRate();
long evictions = stats.evictionCount();
long estimatedEntries = interactiveCache.estimatedSize();
~~~

To isolate scan impact, measure **counter deltas** over a defined window, separating interactive calls from batch calls where possible. High eviction counts are not always bad; what matters is **evictions dropping high-reuse entries**, driving up interactive misses and source load.

Multi-JVM deployments run separate Caffeine caches. When scans execute across all instances, memory budgets and working sets shift **per JVM**. Copies across instances can also hold staggered TTL ages, so inspect per-node metrics rather than cluster sums alone.

## 8. Applying with Redis: Memory Policies Affect the Whole Instance

Redis often serves as a shared cache across instances. When used with bounded memory, configure **`maxmemory`** and **`maxmemory-policy`**. Illustrative config **for a dedicated Redis cache**:

~~~text
maxmemory 512mb
maxmemory-policy allkeys-lfu
~~~

Familiar options:

| Policy | Keys Eligible for Removal | What to Know Under Scans |
| --- | --- | --- |
| **allkeys-lru** | Keys in the dataset | **Approximate** LRU; recent scan keys can still displace useful keys |
| **allkeys-lfu** | Keys in the dataset | **Approximate** LFU; often better when hot keys have high frequency and scan keys appear once |
| **volatile-lru** | Only keys with TTL | Non-TTL keys are ineligible; may lack enough keys to free memory |
| **volatile-lfu** | Only keys with TTL | Depends on which keys have TTLs; does not protect total memory if many keys lack TTL |
| **volatile-ttl** | Only keys with TTL | Prioritizes keys expiring sooner; does not consider frequency directly |
| **allkeys-random** | Keys in the dataset | Random eviction; does not protect hot working sets |
| **noeviction** | No proactive eviction under this policy | At the limit, memory-allocating commands may error instead of evicting keys |

**Note:** Redis LFU and LRU rely on estimation/sampling rather than exact global tracking across all keys. Redis LFU decays frequency over time; effectiveness depends on access patterns, memory bounds, and configuration.

If Redis also stores sessions, queues, or authoritative state, **never enable eviction across all keys carelessly**, as critical entries can be evicted. Caches and durable data should be isolated by budget/resources and matching policies. In Redis Cluster, memory/eviction operates per node/shard; do not equate one node's `maxmemory` with the exact cluster budget.

### Checking Impact via Redis Metrics

Useful read-only administrative commands:

~~~redis
INFO memory
INFO stats
INFO commandstats
~~~

Monitor **`used_memory`**, **`maxmemory`**, **`evicted_keys`**, **`expired_keys`**, **`keyspace_hits`**, **`keyspace_misses`**, latency, and `GET`/`SET` counts over the same window. **`evicted_keys`** differs from **`expired_keys`**: capacity eviction is not normal TTL expiration. Redis counters are usually cumulative, so take deltas between timestamps and inspect per node in clusters.

Never rely solely on Redis-reported hit rate to decide: that ratio can blend many key types and apps without separating bulk traffic from user APIs. Add service-level metrics for critical endpoints segmented by workload.

## 9. Spring Cache: Do Not Let Export Endpoints Pollute Interactive Caches

Spring Cache provides the **`@Cacheable`** abstraction, which cannot tell if a call comes from an export job that will never re-read the entry. If an export calls a **`@Cacheable`** method thousands of times per product, the cache provider can receive thousands of new keys.

Example contrasting two read paths:

~~~java
@Service
public class ProductReader {
    private final ProductRepository repository;

    public ProductReader(ProductRepository repository) {
        this.repository = repository;
    }

    // Interactive read path: keys likely reused across many requests.
    @Cacheable(
        cacheNames = "interactiveProduct",
        key = "#tenantId + ':' + #productId",
        unless = "#result == null"
    )
    public ProductDto getForDetail(String tenantId, long productId) {
        return repository.findByTenantIdAndId(tenantId, productId)
                .map(ProductDto::from)
                .orElse(null);
    }

    // Export path: bypasses @Cacheable per product.
    @Transactional(readOnly = true)
    public void exportTenant(String tenantId, Consumer<ProductDto> sink) {
        try (Stream<Product> rows = repository.streamForTenant(tenantId)) {
            rows.map(ProductDto::from).forEach(sink);
        }
    }
}
~~~

This is a Java/Spring architectural sketch: the repository must declare the corresponding stream method, import types, and manage connection/transaction lifecycles, pagination, or cursors suitable for the actual database. **`@Transactional(readOnly = true)`** does not guarantee holding one long transaction during a massive export is optimal; for long workloads, consider batching, time limits, and dedicated data access paths.

The principle to preserve is that **export endpoints follow an explicit read path that never accidentally populates the interactive cache with single-read keys**. If the same product read API serves both flows, split the raw source-query method from the cached method, or assign two distinct caches with different policies.

**Do not assume changing cache names in annotations isolates Redis memory.** If two cache names share one Redis instance under the same `maxmemory` limit, export traffic can still evict interactive keys unless export data is left uncached or budgets are genuinely isolated.

### What If Only One Shared Endpoint Exists?

When you cannot tell upfront which requests will be reused, consider backend admission policies, capacity bounds, suitable TTLs, and trace monitoring. Some data can be cached by page or aggregate query, provided filter stability and key variants are watched; generating keys for every filter combination can bloat caches faster than any benefit.

Cache-aside flows must still honor **post-update invalidation against the authoritative source**. Good admission/eviction allocates capacity; it does not guarantee cached values are current.

## 10. Does Increasing Cache Capacity Solve the Problem?

Suppose **H hot keys** and **S distinct scan keys** are loaded together, each with average weight **w**. To **hold all of them simultaneously** without eviction, minimum raw payload capacity is simply:

\[
C_{\text{required}} \ge (H+S)\times w
\]

With **H = 300**, **S = 20,000**, and **w = 2 KiB**, ideal raw payload alone is roughly **39.6 MiB**; cache overhead, keys, serializers, and runtime memory are excluded.

Yet if those 20,000 scan keys are used only once, expanding capacity to keep everything until TTL expires yields negligible hits. The system burns memory and operational cost storing un-reused data.

Instead of asking "how much cache is needed to hold every record from every request?", measure:

1. How large is the **actual hot working set** in keys, bytes, and time window?
2. What are key **reuse distances** and repeat access frequencies?
3. **What percentage of keys are read only once** before eviction or expiration?
4. How much space do **scan misses** occupy, and how many post-scan misses hit displaced hot keys?
5. Does adding memory **cut source load and user latency** enough to justify the cost?

If the working set itself exceeds the budget, expanding capacity makes sense. If the issue is a huge non-reusable scan, **bypass, admission, or source-load separation** hits the target more directly.

## 11. Distinguishing Scan Pollution from Other Issues

All of these phenomena generate cache misses, yet require different fixes:

| Phenomenon | Symptom | Remedy to Consider |
| --- | --- | --- |
| **Scan pollution** | Many new single-read keys; evictions rise; hot-traffic hits drop after batch | Bypass, scan-resistant admission, separate pools |
| **Cache stampede** | Many requests miss **the same key** simultaneously; duplicate loads | Single-flight, synchronized loader, refresh-ahead, proper locking |
| **Synchronized expiration** | Many keys hit TTL nearly together; periodic miss bursts | TTL jitter, coordinated refresh, staggered TTLs |
| **Working set exceeds cache** | Consistently low hit rate even without batches; keys show reuse | Selective capacity increase, partitioning, or key optimization |
| **Excessive key cardinality** | Each locale/filter/page/user variant spawns a low-reuse key | Canonicalize keys, rethink what is cached, prune unneeded variants |
| **Frequent cache invalidation** | Keys deleted shortly after every update; little time for hits | Revisit cache suitability, TTL, and write paths |
| **Eviction from oversized values** | Total key count is low yet memory stays full | `maximumWeight`, cap value sizes, avoid caching giant results |

For instance, two thousand concurrent requests reading **the same product 42** is a duplicate-miss problem on one key; one job reading **two thousand different products** is a capacity or key-sweep load problem. Both can occur together, yet adding single-flight for key 42 alone will not stop two thousand scan keys from driving evictions.

## 12. Practice Lab: Verifying Scan Resistance

The goal of this lab is to **measure how a scan affects hot keys**, rather than looking only at overall post-run hit rate. You can run it in Caffeine on the JVM and repeat it against a test Redis cache.

### 12.1. Workload Design

Practice assumptions:

- Cache holds at most **1,000 equally sized keys**.
- **300 hot keys** are read repeatedly under a skewed distribution: some keys much hotter than others.
- A **scan** reads **10,000 distinct cold keys**, each strictly once.
- TTL is long enough not to expire during the run; fix source data and cap total requests for comparability.

Run three phases:

1. **Warm-up:** access hot keys long enough to stabilize the working set; measure baseline hit rate, evictions, and source load.
2. **Scan:** maintain controlled interactive traffic while sequentially reading 10,000 cold keys; measure cache shifts during the scan.
3. **Recovery:** stop the scan while continuing interactive traffic; measure misses needed to reload hot keys and time until hit rate recovers.

### 12.2. Three Configurations to Compare

| Scenario | Cache Behavior | Hypothesis to Test |
| --- | --- | --- |
| **A — Simulated pure LRU** | Admits every miss; evicts by recency | Hot keys are easily pushed out once cold keys are numerous enough |
| **B — Caffeine with maximumSize** | Window TinyLFU guides admission/eviction | Can retain hot keys better when cold keys are single-read |
| **C — Scan bypass** | Only interactive traffic populates cache | Limits hot-key eviction from batches, though scans still read the source |

Do not assume B always wins under all conditions: Caffeine still pays loading and metadata update costs, and access patterns or window sizes can alter outcomes. The goal is **measuring concrete behavior**, not confirming a preconceived result.

### 12.3. Metrics and Evaluation Criteria

| Metric | During Scan | After Scan |
| --- | --- | --- |
| Hit rate **of interactive API alone** | Does it drop as cold keys pass through cache? | Does it recover quickly or slowly? |
| Hot-key misses | How many previously hitting items switch to misses? | How many reloads are required? |
| Eviction count/weight | Does it spike alongside scanned key count? | Does churn persist while reloading hot keys? |
| Source DB/API QPS | How much necessary vs. extra load does the scan create? | How much residual load remains from polluted cache? |
| User API p95/p99 | Do spikes appear as cache misses climb? | Do users continue experiencing elevated latency? |
| Cache memory & working set size | What share of space do cold keys occupy? | How fast do hot keys reclaim space? |

**Do not lump all requests into one aggregate hit rate.** If a batch reads 10,000 cold keys without repetition, total hit rate inevitably drops during the scan even if hot keys stayed 100% intact. The key signal of cache pollution is **the impact on traffic that must stay hot**: hot-key misses, evictions, and recovery latency.

An extra custom metric for analysis:

\[
\text{Hot retention ratio} =
\frac{\text{hot keys still present immediately after scan}}
{\text{hot keys present before scan}}
\]

This metric is meaningful only if the hot set is known beforehand and checking presence does not alter cache access/recency ordering. If the cache API lacks non-intrusive existence checks, use eviction events or count misses during a fixed recovery read sequence.

### 12.4. Expected Results and Interpretation

If the workload is truly a **non-reusable one-time scan**, bypass generally preserves hot keys and avoids post-scan reloads. If scanned data is actually re-read shortly after, bypass forfeits useful hits; a dedicated batch cache or a different admission policy may perform better.

If switching LRU to LFU/Window TinyLFU cuts evictions yet **p99 fails to improve**, verify whether misses actually sit on user-facing paths, or whether the authoritative source itself is bottlenecked by the scan traffic even uncached. Caching only speeds repeat accesses; it cannot avoid the first read of each new record.

## 13. Correctness and Operational Caveats When Changing Policies

In distributed systems, changing eviction or admission must preserve data guarantees:

- **Authoritative data source:** caches hold copies. If an entry is evicted, the system must have a valid reload path; never put unrecoverable data in a freely evictable cache.
- **TTL and invalidation:** retaining hot keys longer never justifies serving old versions after authoritative updates. Post-commit invalidation or version/freshness checks remain necessary.
- **Multi-tier caches:** bypassing Caffeine while still writing to Redis can pollute Redis L2. To protect both tiers, inspect read/write paths at each layer; conversely, you may deliberately cache certain data only in L2 if measurements justify it.
- **Tenants and access control:** consolidating keys or sharing caches for higher hit rate must never drop tenant, user, locale, version, or permission dimensions when they alter outputs.
- **Failure controls:** when mass evictions push load onto the authoritative source, timeouts, circuit breakers, and concurrency limits prevent cascading outages; these protections do not replace choosing an appropriate cache policy.
- **Routing batch traffic:** isolate read pools or read replicas where feasible, while accounting for replica lag and transaction visibility. Never assume offloading batches to a replica is free.

For Spring Cache, verify the active `CacheManager`, TTL, eviction policy, and cache names in use. For Redis, **`maxmemory`** and policy apply at the resource level; for Caffeine, **`maximumSize`/`maximumWeight`** apply per JVM cache. Renaming caches or adding annotations does not automatically repartition physical memory.

## 14. Design Scenario: Full Catalog Export During Peak Hours

An e-commerce system runs **6 Spring Boot instances** with Caffeine L1 and Redis L2. The product view API is read-heavy, while a daily export reads every product record once. The cluster has **4,000 hot keys**, and the export reads **120,000 cold keys**.

**Symptoms:** during and after the export, product API hit rate falls; Redis reports rising evictions, Caffeine nodes record many fresh loads, DB QPS climbs, and API p99 worsens despite steady user traffic.

Investigation and remediation workflow:

1. **Isolate:** separate metrics between interactive APIs and the export job; check whether export start aligns with eviction/miss spikes.
2. **Trace cache paths:** verify whether the export calls the same **`@Cacheable`** method as the API; inspect both Caffeine and Redis, since skipping L1 does not guarantee skipping L2.
3. **Measure reuse:** confirm whether export cold keys are re-read within TTL. If read only once, caching them has minimal value.
4. **Change the export path:** stream or read batches directly from an appropriate source, throttle concurrency/QPS, and avoid populating the interactive cache.
5. **Review policy for unclassified traffic:** consider Window TinyLFU / Redis LFU and size caches for the hot working set rather than total record count.
6. **Re-run the same workload:** compare post-export hot-key misses, evictions, DB QPS, API p95/p99, and export duration. Evaluate total source load, not just hit rate.
7. **Ensure correctness:** post-update reads must still invalidate against the authoritative source. Bypassing must preserve authorization, tenant checks, and export consistency requirements.

**Desired outcome:** scanned data completes properly while caches keep high-reuse entries and user APIs remain largely unaffected. Real improvement must be verified with traces and metrics; never assume a fixed hit-rate gain purely from batch size.

## 15. Self-Check Questions

1. An LRU cache holds 500 keys, then receives 2,000 distinct unseen keys. Without interleaved accesses, what happens to the previously cached keys? Can TTL prevent this?
2. Why does a direct database export still generate source load even when bypassing cache to protect it?
3. If **overall hit rate** drops after an export while the user-API-only hit rate stays constant, can you conclude harmful cache pollution occurred?
4. Why do LFU or Window TinyLFU generally resist scans better than pure LRU? Which cases still challenge them?
5. Why does creating two cache names in Spring Cache backed by a single Redis instance **not** automatically isolate memory budgets?
6. Scanned data consists of a few huge keys rather than many small ones: what risk might **`maximumSize`** miss?
7. A batch access flows through **Caffeine L1 → Redis L2 → database**. If you only skip populating L1, which tier can still be polluted?
8. Propose metrics to distinguish a single-hot-key cache stampede, a wave of TTL expirations, and scan pollution from thousands of cold keys.

## 16. Operational Principles to Carry Forward

A concise cache contract for interactive data can capture key decisions:

~~~yaml
# Design illustration, not runnable Spring/Redis configuration directly
cache: interactive-product
sourceOfTruth: product-service
expectedWorkingSet: hot-product-keys
scope: per-JVM-L1-and-shared-L2
keyDimensions: [schemaVersion, tenantId, productId, locale]
admission:
  interactiveReads: enabled
  oneTimeExportScan: bypass
capacity:
  caffeine: bounded-by-size-or-weight
  redis: dedicated-cache-budget-and-eviction-policy
expiration: data-specific-ttl
invalidation: after-source-commit
observability:
  - interactive-hit-rate
  - hot-key-misses-after-batch
  - evictions-per-minute
  - source-qps
  - request-p99
~~~

**Not every read deserves to leave a copy behind.** A one-time scan across a large dataset can fill caches with low-reuse keys, push the hot working set out of memory, and force regular traffic back onto the authoritative source. Choices around **admission**, **eviction**, **capacity budgets**, and **batch access paths** govern this impact.

In **DATA_CACHING** practice, use **Caffeine** and eviction/hit metrics to observe JVM working sets; inspect **`maxmemory-policy`** and **Redis** metrics to understand shared scope; check whether **Spring Cache** is inadvertently populating export results. Regardless of strategy, the ultimate goal remains **lowering latency and data source load without sacrificing correctness, freshness, or memory budgets**.
