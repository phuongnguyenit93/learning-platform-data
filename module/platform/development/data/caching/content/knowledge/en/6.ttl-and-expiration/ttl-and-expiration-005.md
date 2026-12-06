# Choosing TTL from Business Requirements and Change Frequency

## 1. Problem Statement: TTL Is Not a Guesswork Number

In the **TTL and Expiration** chapter of the **DATA_CACHING** module, one decision that directly affects both performance and correctness is the lifetime of a cached copy, commonly called **TTL (time to live)**. A TTL that is too short forces frequent data reloads, increasing latency and source load. A TTL that is too long can serve outdated data after business state changes while consuming more capacity.

Suppose a product API serves two types of data:

- **Product description** changes only a few times a month and allows users to see an old copy for several minutes.
- **Active price** can change at the exact start of a promotion and must be accurate when confirming an order.

Setting a 30-minute TTL for both simply because "the catalog rarely changes" will fail pricing requirements. Conversely, setting a 1-second TTL for descriptions may send thousands of unnecessary queries to the database.

The overarching goal of DATA_CACHING is to **reduce latency and data-source load while controlling correctness, freshness, and capacity**, applying cache keys, eviction, invalidation, cache stampede prevention, Caffeine, Redis, Spring Cache, and operational measurement. **TTL must be part of the data contract**, not just a technical configuration knob.

After this lesson, you can:

1. Distinguish TTL, expiration, eviction, refresh, invalidation, and actual data age.
2. Translate business requirements into a verifiable **staleness budget**.
3. Measure change frequency and read rates **by key or key group**, instead of extrapolating from system-wide averages.
4. Choose a well-founded initial TTL, state explicit assumptions, and adjust from operational data.
5. Allocate TTLs across Caffeine, Redis, Spring Cache, or CDN without inadvertently extending data age across tiers.
6. Combine TTL with invalidation, versioning, refresh, and load limits during update events or concurrent cache misses.

## 2. What Does TTL Actually Bound?

### 2.1. Distinguishing Six Concepts

| Concept | Meaning | Guarantees Accuracy with Source of Truth? |
| --- | --- | --- |
| **TTL** | Duration a copy is considered valid under cache policy, usually counted from write or load time | No |
| **Expiration** | Entry is no longer eligible for use due to time; a cache may physically clean it later than the expiration timestamp | No |
| **Eviction** | Entry is removed due to memory limits or item-selection policy; can happen before TTL | No |
| **Invalidation** | Proactively invalidating a copy when knowing the source of truth changed | Can shorten staleness, yet still requires handling races and delayed events |
| **Refresh** | Reloading or replacing a copy, proactively or following an access | Accurate only when the read source and publish timing guarantee it |
| **Actual staleness (data age)** | Time elapsed since the data version was observed/created at the source until that copy is returned | Must be measured separately; never deduce mechanically from TTL |

For example, the cache holds price 100,000 VND loaded at 10:00 with a 5-minute TTL. The source price changes to 90,000 VND at 10:01. From 10:01 until the old copy stops being served, the cache may return 100,000 VND even though the entry's TTL has not expired. **A 5-minute TTL does not mean the price can only be 0 minutes stale.**

### 2.2. Timeline: TTL and Update Events

~~~mermaid
sequenceDiagram
    participant C as Cache
    participant D as Database
    participant U as User
    Note over C,D: 10:00: load price 100,000, TTL=300s
    C->>D: Read price
    D-->>C: 100,000
    Note over D: 10:01: DB commits price 90,000
    U->>C: Read at 10:02
    C-->>U: 100,000 (unexpired but stale)
    Note over C: 10:05: old copy's TTL expires
    U->>C: Read at 10:06
    C->>D: Miss, reload
    D-->>C: 90,000
    C-->>U: 90,000
~~~

The diagram assumes a single cache layer, a consistent read source, and no invalidation events. With stacked CDN, Redis, and Caffeine layers, old data can be reloaded from a lower tier right before that tier expires. In that case, **the copy's age relative to the initial source read can exceed any single tier's TTL**.

### 2.3. Hard TTL and Refresh Conditions

- **Expire-after-write:** expires after an interval from when the value was written, replaced, or loaded per provider semantics. Reads do not extend this interval.
- **Expire-after-access / sliding TTL:** expiration extends on read/write activity per provider semantics. A constantly accessed key can persist very long if not invalidated or evicted. Unsuitable by itself for guaranteeing a data age limit.
- **Refresh-after-write:** after an interval, the entry becomes **eligible** to reload; this does not necessarily equal expiration. Some systems still serve the old copy during refresh.
- **Absolute expiration:** a timestamp past which the copy must not be returned relative to a trusted reference, e.g., `sourceReadAt + freshnessBudget`; requires carrying that metadata across tiers.
- **Soft TTL and hard TTL:** a design may start refreshing at a soft threshold and force discarding old copies at a hard cutoff. Use only when both the reload flow and failure behavior are clearly defined.

For data with strict staleness limits, always ask: **when does TTL start counting, who can extend it, do other layers hold stale copies, and what happens when the source is unavailable?**

## 3. Start from the Business Freshness Contract

Before measuring change frequency, describe "required freshness" in testable terms. A statement like "data should be fairly fresh" is insufficient for configuration.

### 3.1. Four Business Questions

1. **Where is the data used?** Informational display only, search navigation, or transaction confirmation?
2. **If a user sees a stale copy, what is the consequence?** Outdated UI text, skewed reports, order rejections, mispricing, or quota overruns?
3. **How stale may it be at most, and at which percentile?** For instance, "95% of views reflect updates within 30 seconds" differs completely from "no request may use data older than 30 seconds."
4. **Are there events requiring immediate updates?** Permission revocation, scheduled price switches, security policy edits, or inventory updates?

### 3.2. Example Freshness Contracts

| Data Group | Usage Point | Illustrative Requirement | Impact on TTL |
| --- | --- | --- | --- |
| Content-hashed images/JS/CSS | UI rendering | Content immutable per URL | Can cache very long and change URLs on release |
| Product descriptions | Catalog display | Tolerates old copy within ~5 minutes | TTL can be in minutes; evict early if reliable events exist |
| Region/category reference lists | Reference lookup | Changes rarely, sync per publish | Versioned keys or events; long TTL as fallback |
| Display price | Product viewing | Short lag tolerable per contract | Short TTL plus invalidation on price publish |
| Checkout price | Transaction | Must use valid price at confirmation | Cross-check source of truth/transaction version, not TTL alone |
| Revoked access permissions | Security | Revoked users must not continue receiving access | Consistent permission checks; TTL alone is usually insufficient |
| Dashboard summary metrics | Observation | 10–15 minute lag acceptable if labeled | Longer TTL; can refresh in batches |

**Distinguish two stages:** the same product may use cached prices for **display** while rechecking at **checkout**. Because requirements differ, TTL policies and read paths can differ too.

### 3.3. Commitments Should Be Documented

Example for a cache:

~~~yaml
dataClass: product-description
sourceOfTruth: catalog-db
readUse: display-only
freshnessBudget: 300s
changeSignal: product-updated-event
onInvalidationFailure: expire-by-ttl
onCacheMiss: read-db-with-timeout
onSourceFailure: return-error-or-approved-fallback
owners: catalog-team
~~~

This is a **conceptual** specification, not a direct Spring/Redis config. Its key value is ensuring business and engineering teams share the exact **maximum allowed staleness**, update path, and failure behavior.

## 4. Measuring Change Frequency: When and On Which Keys Does Data Update?

A single table update may affect only a small subset of keys. Do not compute "catalog updates 10,000 times per day" and conclude every product changes constantly.

### 4.1. Collect Business-Meaningful Change Signals

- **Per-key update frequency:** how often does each product, config, tenant, account, or price group change during the observation window?
- **Time-between-changes:** distribution of intervals between changes, especially p10/p50/p90 and the shortest interval for hot keys.
- **Magnitude and impact:** description edits are usually less severe than price switches or permission revocations.
- **Scheduled timing:** prices switch at sale start, reports close hourly, catalogs import in batches.
- **Update pipeline latency:** DB commit timestamp → event emitted → consumer processed → all required caches evicted/refreshed.
- **Version traceability:** is there a `revision`, `updatedAt`, event sequence, or event ID to cross-check when data changes?

A key that rarely changes can still change abruptly during a campaign. Measure across **seasons, peak hours, and anomalous events**, rather than taking last week's average as the sole benchmark.

### 4.2. Read Frequency Also Matters

TTL affects two keys differently:

- Key A accessed **100 times/second**: a 60-second TTL avoids many source reads, yet a single miss can leave hundreds of requests waiting together.
- Key B accessed **once per hour**: a 60-second TTL usually expires before the next request, yielding few cache hits; preloading may even be wasteful.

Therefore, compare **reads/writes per key** rather than picking TTL solely from update frequency. Keys with high cardinality or private data must be aggregated into metrics by group without placing sensitive values into labels.

### 4.3. When the Source Emits No Update Events

If update events cannot be received, TTL becomes a mechanism limiting reuse of copies whose staleness is unknown. In that situation:

1. Group data by change rate and risk level.
2. Estimate intervals between changes from history or comparison samples.
3. Choose a TTL smaller than the **freshness budget** with a safety margin for source, network, and multi-tier latency.
4. Monitor stale reads by sampling against the source of truth and adjust.

A TTL derived from update distributions yields only a **probability** of encountering a stale copy, not a guarantee of correctness at every moment.

## 5. From Freshness Budget to Initial TTL

### 5.1. Prioritize Business Limits First

Suppose the contract allows displayed data to be stale by at most **120 seconds** after a source change. A single cache tier reading directly from the source, without refreshing from stale copies, can choose a TTL not exceeding 120 seconds (usually with a safety margin). Even so, check the assumption: replication lag, transactions, event delivery, clock skew, and other cache layers can affect data age.

With multiple tiers, **never** set every tier to a 120-second TTL and assume total maximum staleness is also 120 seconds. A tier closer to users can load a nearly expired copy from a lower tier and grant it a brand-new TTL.

One design calculation:

~~~text
freshness budget
  >= age already accumulated upstream
   + age permitted in current cache
   + safety allowance for propagation/measurement
~~~

This is an **allocation budget**, not a universal identity for every cache. If `age already accumulated upstream` cannot be determined, total freshness cannot be proven by inspecting each TTL in isolation.

### 5.2. Choosing Among Three Constraints

| Constraint | Condition | Effect on TTL |
| --- | --- | --- |
| **Correctness/freshness** | How old data may be; whether certain changes must be visible immediately | Sets an **upper bound** or mandates invalidation/versioning/source checks |
| **Performance/source load** | How expensive a miss is, how often keys are read, how much QPS the source tolerates | Encourages longer TTLs while preserving freshness |
| **Capacity/operations** | Key count, value size, eviction, cache tiers, refresh overhead | Limits retained items and useful duration |

Choose TTL inside the region that **both meets business requirements and yields measurable benefit**. If no overlap exists (e.g., data must be accurate immediately after commit yet the source cannot absorb all reads), a single TTL number cannot solve it. Update architecture, events, versioning, or revalidation at decision points is needed.

### 5.3. Preliminary TTL Selection Example

Suppose the profile shows:

- A hot product's description changes twice per day on average.
- Display requests allow copies up to 3 minutes old; after an update event, refresh should happen as soon as possible.
- The application has post-commit invalidation, though events occasionally lag by a few seconds.
- The source can handle misses from a set of hot keys when TTL is in the tens of seconds.

You might test a **60–120 second** TTL with event-driven eviction, then measure staleness and QPS metrics. **60–120 seconds is an experimental hypothesis in this scenario**, not a rule saying "two changes/day equals a one-minute TTL."

If prices change only monthly yet can change abruptly at 00:00 and must take effect immediately for order checkout, even a very long TTL fails the contract at the price switch. Low average change frequency does not let you ignore **severity and timing of changes**.

## 6. A Probabilistic Model to Understand Stale Risk

Mathematical modeling helps compare policies before running live load. Suppose a key changes independently as a Poisson process with average rate `λ` changes/second. This is an **illustrative assumption**, often unsuitable for fixed price schedules, batch updates, promotional events, or correlated changes.

If a snapshot was read from the source at time 0 and has existed for `a` seconds, the probability that **the source changed at least once** in that interval is:

\[
P(\text{changed within }a)=1-e^{-\lambda a}
\]

If a key changes once every 30 minutes on average, `λ = 1 / 1800` s⁻¹:

| Snapshot Age `a` | Probability Source Changed at Least Once (Model) |
| ---: | ---: |
| 30 seconds | Approx. 1.65% |
| 60 seconds | Approx. 3.28% |
| 300 seconds | Approx. 15.35% |
| 900 seconds | Approx. 39.35% |

Sample calculation for `a=300` seconds:

\[
1-e^{-300/1800}\approx 0{,}1535=15{,}35\%
\]

**Do not misinterpret:** the probability above is the likelihood of **at least one source change** since loading, **not directly equal to the stale response ratio**. Estimating stale response ratio also requires the copy-age distribution at request time, read traffic, refreshes, and invalidations; the source could also change and revert to the previous value.

The model shows risk growing with both TTL and change rate, yet **does not prove** the system meets a hard freshness limit. When the business has scheduled change events, simulate that scenario directly rather than using Poisson.

### 6.1. When Sampling Copy Age Uniformly Across a TTL

In a supplementary model only, assuming copy age `a` is sampled uniformly over `[0,T]`, the average probability a change occurred is:

\[
P_{\text{change,avg}}=1-\frac{1-e^{-\lambda T}}{\lambda T}
\]

This formula is useful for **qualitative comparisons** across TTLs under specific assumptions; in reality, snapshot age across requests is not necessarily uniformly distributed. Do not treat it as a "production stale rate" report without validating assumptions against data.

## 7. How Read Frequency Determines Cache Hits and Source Load

Suppose a key receives Poisson requests at rate `r` requests/second, each miss reloads into cache; TTL is `T` seconds under **expire-after-write**, no eviction, no background refresh, load is very fast relative to `T`, one loader per miss, and requests are independent. Then:

- Each cycle starts with one load, stays live `T` seconds, then waits an average of `1/r` seconds for the next request causing a miss.
- Average loads per second are approximately:

\[
\text{source loads/s}\approx\frac{r}{1+rT}
\]

- Cache hit ratio is approximately:

\[
\text{hit ratio}\approx\frac{rT}{1+rT}
\]

Example for one key:

| Read Rate `r` | TTL `T` | Modeled Hit Ratio | Modeled Source Loads/s |
| --- | ---: | ---: | ---: |
| 10 requests/second | 60 seconds | Approx. 99.83% | Approx. 0.0166 |
| 0.01 requests/second | 60 seconds | 37.5% | 0.00625 |
| 0.01 requests/second | 300 seconds | 75% | 0.0025 |

For hot keys, raising TTL drastically reduces source loads, though overly long TTLs can violate the freshness budget. For rare keys, much longer TTLs may not even be worth keeping due to memory cost across millions of keys and eviction.

**Do not take these formulas directly as production configurations.** Real systems have hourly traffic patterns, multiple instances, multi-tier caches, asynchrony, network timeouts, hot-key bursts, negative caching, and refreshes. Measure actual source QPS, p95/p99, hit/miss ratios, and memory.

## 8. Grouping TTLs by Business Lifecycle

An application does not need one universal TTL. A manageable policy usually binds to **data groups sharing the same contract**, rather than computing per-request TTLs without clear justification.

| Group | Starting TTL for **Experimentation**, Not Universal Standard | Accompanying Conditions |
| --- | --- | --- |
| Content-hashed static assets | Hours to months per HTTP/CDN policy | Immutable URLs; publish new URL when content changes |
| Rarely changing reference catalogs | Minutes to hours | Invalidation or versioning on publish; watch rollbacks |
| Product descriptions | Tens of seconds to minutes | Measure edit frequency and freshness budget |
| Display prices | Seconds to tens of seconds, if business permits | Price update events and scoped cache partitioning |
| Search results | Seconds to minutes depending on volatility and query combinations | Normalize keys, bound cardinality, include sort/filter/tenant |
| Aggregated dashboard pages | Tens of seconds to many minutes | Display "last updated" timestamp; can precompute/refresh |
| Not found (negative cache) | Usually very short | Do not cache timeouts/5xx or "unauthorized" as "does not exist" |
| Permissions, balances, inventory at decision points | Possibly **do not cache** | Transaction/version/source checks; TTL alone does not guarantee accuracy |

These ranges only make sense when tied to **concrete requirements**. For instance, "30-second TTL for display prices" does not imply "30-second TTL for checkout prices." Any change with severe consequences requires stronger checks than TTL.

### 8.1. Per-Key TTL When Volatility Is Uneven

Within the same catalog, "flash-sale products changing by the minute" and "parts stored for a year" may need different policies. You can use:

- **Several caches/namespaces by data class**, each with a clear fixed TTL.
- **Per-key TTL** from validated policies and metadata; enforce upper bounds and prevent callers from picking arbitrary TTLs.
- **Revision/version-based TTL** paired with post-publish invalidation.
- **Validity-window-bounded TTL**: if a price ends at 12:00, never cache that price copy past 12:00 even if the default TTL is long.

Do not rely on client-reported `updatedAt` to grant longer TTLs. Metadata timestamps, versions, and provenance must be trustworthy.

## 9. TTL in Multi-Tier Systems: Caffeine, Redis, and HTTP/CDN

### 9.1. Two Tiers Do Not Share the Same Freshness Clock

Example:

~~~text
Client -> API
       -> Caffeine L1: expireAfterWrite = 15s
       -> Redis L2: key TTL = 120s
       -> Database (source of truth)
~~~

Suppose Redis loads a copy from the database at 10:00:00. If Caffeine misses at 10:01:59 and loads the old copy from Redis right before Redis expires, L1 can continue serving that old copy until around 10:02:14. **The original copy has now lived roughly 134 seconds**, longer than Redis's 120-second TTL and Caffeine's 15-second TTL considered separately.

Under simple assumptions, copy age can accumulate **nearly up to the sum of allowed windows across consecutive tiers**. CDNs, reverse proxies, and client caches can add more time, especially when stale-while-revalidate is enabled.

### 9.2. Protecting the Freshness Budget Across Tiers

A snapshot can carry metadata:

~~~json
{
  "schemaVersion": 4,
  "sourceRevision": 1028,
  "sourceReadAt": "2026-12-05T02:00:00Z",
  "freshUntil": "2026-12-05T02:02:00Z",
  "data": {
    "productId": "123",
    "description": "SSD Drive"
  }
}
~~~

When L1 loads from L2, it calculates **remaining TTL** based on a trustworthy deadline:

~~~text
remaining = freshUntil - now
ttlL1 = min(configuredL1Ttl, remaining)
if remaining <= 0:
    treat as stale/miss; follow source or revalidation policy
~~~

Do not re-issue a full 15-second TTL when the snapshot has already reached absolute expiration. Handle clock skew, `freshUntil` provenance, replication lag, and revision ordering; deadlines are only useful if metadata is trustworthy. A structure supporting version comparison is even more helpful during invalidation races.

### 9.3. HTTP Cache Is a Real Tier

For public responses:

~~~http
Cache-Control: public, max-age=30, s-maxage=90
ETag: "catalog-rev-1028"
Vary: Accept-Language
~~~

`max-age` and `s-maxage` govern freshness for HTTP caches (private and shared per respective semantics), while `ETag` supports revalidation. An API with a 60-second Redis TTL where a CDN still holds responses longer can stop users from seeing new data even after Redis evicts.

For responses containing private data, set appropriate policies such as `private` or `no-store` per security requirements; merely adding user ID to the Redis key does **not** protect copies already cached at a CDN. If responses use `stale-while-revalidate`, stale serving time can extend by the allowed window; factor it into the business contract.

## 10. Configuring TTL with Caffeine

Caffeine is a local cache inside the Java process. It is very fast, yet each JVM holds its own copy, and one JVM's TTL does not sync with another's.

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductSnapshot> descriptionCache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(2))
    .recordStats()
    .build();

ProductSnapshot value = descriptionCache.get(
    "catalog:v4:tenant:42:product:123",
    key -> loadImmutableSnapshotFromSource(key)
);
~~~

This is an abbreviated example: `ProductSnapshot` and `loadImmutableSnapshotFromSource` are application components to define. `recordStats` exposes hits/misses and evictions for observation, though metrics must be exported to a suitable monitoring system.

Notes:

- `expireAfterWrite(Duration)` does not extend TTL on reads alone. An expired entry is not used as a valid hit; **physical cleanup** may happen later when Caffeine runs maintenance.
- `expireAfterAccess(Duration)` carries **sliding inactivity** semantics, fitting caches that want to retain active keys, yet is not a hard freshness bound on source data.
- `refreshAfterWrite(Duration)` makes entries eligible for refresh after an interval; refreshes are typically triggered when the key is accessed and may return the old copy while reloading. It **does not automatically periodically** refresh every key sitting in the cache.
- For per-entry TTL, Caffeine supports custom expiry in certain APIs; test semantics with loaders and update timing rather than forcing a cache-wide `expireAfterWrite` into a per-key policy.
- `maximumSize` and eviction address capacity. Entries evicted before TTL can trigger reloads; a long TTL does not guarantee cache hits.

If the API uses Caffeine as L1 in front of Redis, the loader must read freshness metadata from Redis and avoid caching business-expired copies into L1.

## 11. Configuring TTL with Redis

Redis is a shared cache over the network, typically used with TTL keys when data can be reloaded. Example:

~~~redis
SET catalog:v4:tenant:42:product:123 "{...serialized snapshot...}" EX 120
GET catalog:v4:tenant:42:product:123
TTL catalog:v4:tenant:42:product:123
PTTL catalog:v4:tenant:42:product:123
DEL catalog:v4:tenant:42:product:123
~~~

- `EX 120` sets a 120-second expiration alongside `SET`; `PX` can be used for millisecond TTLs. This is the **Redis key's** TTL, not a source data timestamp.
- `TTL` returns remaining seconds; `PTTL` returns milliseconds. For keys existing without expiration, both commands return `-1`; missing keys return `-2`.
- `SET key value` without a TTL-preserving option replaces the value and **clears the prior expiration**. When updating expiring keys, use `SET ... EX/PX` or a defined retention/new-deadline policy; avoid accidentally creating non-expiring keys.
- TTL expiration marks the key invalid; Redis uses access-time and background expiration mechanisms. Do not use physical deletion timestamps to calculate freshness.
- `maxmemory` and eviction policies can drop keys early. Setting TTL alone does not guarantee sufficient RAM or replace sizing.

### 11.1. Jitter to Avoid Simultaneous Mass Expiration

If 10,000 products are all loaded during deployment with an exact 120-second TTL, many keys can miss together. You can spread TTLs:

~~~text
freshnessBudget = 120s
jitter = random integer from 0..20s
effectiveTTL = 120s - jitter   # Falls in [100s, 120s]
~~~

**Why subtract jitter?** If 120 seconds is already the **maximum limit** allowed by the freshness budget, adding up to 20 random seconds can breach that limit. With policies using only a nominal target TTL, the jitter range may differ, yet it must always respect the freshness budget and downstream layers.

Jitter reduces expiration synchronization **across keys**; it does not prevent thousands of requests for **a single hot key** from missing together. Hot keys require single-flight, loader coordination, and load limits.

### 11.2. Redis TTL and Business Freshness

A Redis key showing `TTL=100` seconds means only that 100 seconds remain until Redis's stored deadline. It **does not tell** when that value was fetched from the database, which CDN/L1 it passed through, or whether an update event occurred. When critical, values need trustworthy revision/`sourceReadAt`/`freshUntil` fields.

Do not use Redis TTL to validate balances, permissions, or checkout prices when the business requires strong consistency.

## 12. Spring Cache: Separating Lifetimes by Business Cache

Spring Cache is an **abstraction**, not a storage engine. Actual TTL lives in the provider (e.g., Redis or Caffeine) and `CacheManager` config. Two identical `@Cacheable` annotations can exhibit different semantics when swapping providers.

Spring Boot / Spring Data Redis example:

~~~java
import java.time.Duration;
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;

@Configuration
@EnableCaching
class CachePolicyConfiguration {
    @Bean
    RedisCacheManager cacheManager(RedisConnectionFactory connectionFactory) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofSeconds(30))
                .disableCachingNullValues();

        Map<String, RedisCacheConfiguration> policies = Map.of(
            "productDescriptions",
            defaults.entryTtl(Duration.ofMinutes(2)),
            "searchResults",
            defaults.entryTtl(Duration.ofSeconds(20)),
            "referenceCatalog",
            defaults.entryTtl(Duration.ofMinutes(30))
        );

        return RedisCacheManager.builder(connectionFactory)
            .cacheDefaults(defaults)
            .withInitialCacheConfigurations(policies)
            .build();
    }
}
~~~

This configures TTL by **cache name** for illustration; a real application must set up connections, value serializers/schemas, timeouts, error handling, and load limits. Never use default serializers for sensitive data without verifying safety, compatibility, and operational format.

~~~java
@Service
class CatalogQueryService {
    @Cacheable(
        cacheNames = "productDescriptions",
        key = "'v4:tenant:' + #p0 + ':product:' + #p1"
    )
    public ProductSnapshot describe(String tenantId, String productId) {
        return repository.loadDescriptionSnapshot(tenantId, productId);
    }
}
~~~

In the example, `repository` and `ProductSnapshot` are components already defined by the application. When Spring invokes the method **through a proxy**, cache hits skip the method body; misses read the source. Direct intra-bean calls (*self-invocation*) normally bypass the interceptor and therefore lack expected caching behavior.

### 12.1. Four Things to Verify

1. **Which provider is active?** If `CaffeineCacheManager` is chosen instead of `RedisCacheManager`, the Redis TTL configs above have no effect on Caffeine.
2. **Is the key sufficiently scoped?** Tenant, locale, segment, permissions, or logic version must be present if they affect output; short TTLs do not cure cross-user data leaks.
3. **Does the write path invalidate after commit?** `@CacheEvict` is an API requesting cache removal; it does not prove all races between transactions and loaders are gone.
4. **Which cache groups need different TTLs?** Prices, descriptions, search results, and reference code tables need business-aligned policies instead of one global value.

If using Caffeine L1 and Redis L2, configuring two cache managers does not automatically wire an L1 → L2 read chain; verify a multi-tier component that properly coordinates TTLs, remaining age, invalidation, and fallback.

## 13. Combining TTL with Invalidation and Versioning: Why Use Both?

TTL handles cases where **updates are unknown or undeliverable**, while invalidation handles cases where **changes are known**. Versioning helps prevent old copies from being republished.

### 13.1. Race Between Loader and Writer

~~~mermaid
sequenceDiagram
    participant R as Request A
    participant D as Database
    participant W as Writer B
    participant C as Cache
    R->>D: Read product revision 10
    W->>D: Commit revision 11
    W->>C: DEL key (invalidation)
    D-->>R: Read result revision 10
    R->>C: SET revision 10 + TTL
    Note over C: Stale copy is placed back into cache!
~~~

If Request A read old data before commit yet populates the cache **after** the writer deleted the entry, a fresh TTL can keep the old copy alive for another full cycle. Setting a 5-second TTL only narrows the stale window under simple conditions without eliminating the race.

Additional strategies depending on required correctness:

- Post-commit, emit invalidation events via a reliable mechanism (e.g., transactional outbox).
- Store **revision** inside the snapshot and enforce a rule preventing older versions from overwriting newer ones at publish time, given trustworthy metadata and required atomic operations.
- Use **versioned keys** so on version change, new requests stop querying the old key. Still set TTL/cleanup for old keys.
- For decisions requiring strict accuracy, check the source of truth/transaction directly at decision time.

**Event-driven invalidation does not inherently carry strong guarantees**: events can be delayed, duplicated, lost, or arrive out of order. Correctness comes from the whole transaction, versioning, and read-path lifecycle, not from a single `DEL` command.

### 13.2. When Data Changes on a Schedule

Promotional prices apply from 12:00 to 12:30. If a price loads at 11:59 with a 10-minute TTL, users may see prices outside the valid window.

A better design **never lets a cache deadline cross the nearest validity transition**:

~~~text
ttl = min(policyTTL, nextBusinessTransition - now - safetyAllowance)
~~~

If `ttl <= 0`, refresh or switch data versions before serving. Verify the time source, timezone, proper publication of transition data, and synchronization across instances. For checkout transactions, still verify active prices at business commit time.

## 14. TTL and Cache Stampede: Clustered Expirations Can Break SLOs

Very short TTLs can keep data fresher yet cause many requests to **miss simultaneously**, especially on hot keys. Longer TTLs lower average misses but can create a large wave when keys expire.

Mitigations:

| Risk | Suitable Solution | Limits to Remember |
| --- | --- | --- |
| Many requests miss the same key | Per-key single-flight/load coalescing; limit concurrency | Caffeine coalesces within one JVM, not cluster-wide |
| Many keys expire TTL together | Bounded jitter, avoid simultaneous batch warmups | Must not exceed freshness deadline |
| Slow loader or failing database | Timeouts, backpressure, circuit breakers, backoff retries | No unbounded concurrent retries; use approved fallback |
| Hot key must keep low latency | Refresh-ahead or controlled prewarming | Serve old copies only if business allows |
| Non-existent keys queried continuously | Short-TTL negative cache with proper scope | Never turn transient errors into "does not exist" |
| Redis temporarily unreachable | Fallback policy to source with rate-limited load | Fallback must not crash the database from overload |

### TTL, Refresh, and Stale-While-Revalidate Are Not the Same

- **TTL / expire:** past the deadline, cache does not use the entry as a fresh hit.
- **Refresh:** fetches a new copy; may occur before the entry expires.
- **Stale-while-revalidate:** allows returning an old copy within a defined window during refresh if supported by the system and permitted by business rules.

Do not use stale-while-revalidate on balance, inventory, or permission checks if returning stale data can break invariants. For display data tolerating staleness, include the **extra stale window** in the total budget.

## 15. Measuring TTL in Production and Tuning by Group

A TTL setting becomes an evidence-based decision only with **before/after baselines and metrics**.

| Metric | What to Measure / Ask |
| --- | --- |
| **p50/p95/p99 latency** | Did raising TTL reduce misses and tail latency, or only improve the mean? |
| **Cache hit/miss ratio per tier** | What are L1 hits, L2 hits, and DB misses; are ratios accidentally merged? |
| **DB/source QPS, CPU, I/O** | Did TTL length actually reduce origin load during peak hours? |
| **Data age when returned** | How long ago was the snapshot loaded from source; does it exceed the freshness budget? |
| **Stale reads by revision** | How many responses differ from source version when sampled against origin? |
| **Invalidation propagation latency** | After commit, how long until every tier stops serving the old copy? |
| **Evictions, cache size, Redis memory, JVM heap/GC** | Did long TTLs bloat the working set and evict hot keys early? |
| **Load duration, retries, failures, stampede events** | Did short TTLs spike load work or propagate outages? |
| **Key cardinality and serialized value size** | Should keys be fixed, grouped, or quota-limited rather than just tuning TTL? |
| **Rolling deployment / cold-start latency** | Did changing TTL/schema slow startup and increase misses? |

Never treat **high hit ratio as proof of correctness**. Returning a stale value 100,000 times yields a great hit ratio while being wrong all day. Likewise, a low hit ratio on rare keys is not necessarily a problem if values are small, source reads are fast, and cache capacity is sensibly bounded.

### 15.1. Controlled TTL Tuning Process

1. **Document the contract:** which data, freshness budget, tenant/permission scope, source of truth, update events, and stale impact.
2. **Measure baseline:** requests/key, updates/key, source QPS, latency percentiles, data age, memory, and evictions.
3. **Form a TTL hypothesis:** state duration, workload assumptions, tier count, safety margins, and expected source savings.
4. **Roll out to canary or one cache group:** change one TTL cleanly; avoid changing multiple policies at once.
5. **Test update scenarios:** price switches mid-TTL, delayed events, slow loaders overwriting, L1/L2 version drift, source errors, and mass expiration.
6. **Compare numbers and decide:** if p99 improves yet staleness breaches budget, shorten TTL or improve invalidation/versioning. If DB QPS fails to drop, inspect key cardinality, read frequency, and evictions.
7. **Record policy with owner:** update TTL catalog, rollback criteria, dashboards, and freshness alerts. Repeat when workload or business rules change.

### 15.2. Symptom-Driven Adjustment Rules

| Observation | Investigate Before Changing TTL |
| --- | --- |
| Low hit ratio, high DB QPS | Are keys normalized? Do keys repeat or get read once? Eviction before TTL? |
| High hits yet users report stale data | Event invalidation, cross-tier deadlines, key versioning, and source revision |
| P99 spikes right at expiration | Hot-key stampedes, single-flight, refresh, jitter, and DB concurrency |
| Redis memory full | Value size, key count, eviction policy, TTL, and tenant/cardinality |
| API slow right after deploy | L1/L2 cold starts, namespace versioning, warmup plan |
| Retries surge when DB errors | Timeouts, circuit breakers, fallback policies, and loader retry budgets |
| Wrong prices right at campaign start | Business transition times, timezones, post-commit events, cache deadlines crossing effective hours |

## 16. Practice Lab: Choosing TTL for an E-Commerce System

Suppose an application has:

- **Caffeine L1** across 8 API instances, each JVM capped at 20,000 entries.
- **Redis L2** shared cluster-wide; database is the source of truth.
- Product descriptions are read 50 times/second on hot keys, edited twice/day.
- Display prices switch on campaigns at 09:00 and 18:00; checkout prices must be exact at confirmation.
- Filtered search results repeat often, yet the key space is huge.
- Business requires displayed descriptions **no older than 180 seconds** under controllable assumptions, and display prices **no older than 30 seconds** when invalidation lags.

### Task 1: Write Contracts and Groupings

Create a table for four groups: descriptions, display prices, checkout prices, and search results. Each row needs:

| Column to Fill | Question |
| --- | --- |
| Source of truth | Where does master data live and how is it updated? |
| Staleness budget | Hard or percentile-based? Any mandatory switch timestamps? |
| Cache key | Which tenant, locale, filters, segment, and version affect output? |
| L1 / L2 TTL | Can copies extend lifetime when crossing tiers? |
| Invalidation | Post-commit, who emits events or bumps revisions? |
| Fallback | When Redis/DB fails, are old copies allowed? |
| Metrics | How are freshness, hit ratio, QPS, latency, and memory measured? |

### Task 2: Propose an Initial Policy

For **starting tests**, you might consider:

- Descriptions: Redis 120-second TTL and Caffeine 10-second TTL, **plus an absolute deadline** from source load time, event invalidation, and a safety margin inside the 180-second budget.
- Display prices: Redis TTL at most 20 seconds, L1 at most 5 seconds, **and** a 30-second deadline from the source snapshot; events/versions must refresh when campaign prices switch.
- Checkout prices: do not rely on cache to confirm prices; read/verify source of truth and transactional pricing rules.
- Search: group popular queries, consider short TTLs matched to volatility and cardinality/size caps; avoid caching arbitrary filter combinations unconditionally.

This is a **proposal requiring verification**. Chosen TTL sums do not prove freshness because loaders, replication, CDNs, rollouts, and events can lengthen data age. Deadline/revision logic and update-path testing are required.

### Task 3: Design Experiments That Could Break the Policy

1. Load a description from DB into Redis, wait near TTL end, then let a Caffeine instance load it: verify the 180-second deadline is not exceeded.
2. Switch a price at 09:00 right after Redis loaded the old price: measure time until no tier serves the old price.
3. Let a slow loader read an old revision while a writer commits a new revision and evicts: verify the slow loader does not overwrite the newer snapshot under policy.
4. Send 1,000 requests to one hot key after expiration: measure DB query count, p99 latency, and single-flight effectiveness.
5. Lower Redis TTL from 120 to 30 seconds in canary: observe source QPS, hit ratio, stale data, and evictions.
6. Increase search filter combinations 10x: evaluate whether long TTLs fill Redis without improving hit ratio.

### Self-Check Questions

1. Why is "each key changes once per day" **not enough** to pick a 1-day TTL?
2. Do a 60-second Redis TTL and a 10-second Caffeine TTL guarantee data is at most 60 seconds old? Why?
3. In Caffeine, how do `expireAfterAccess` and `expireAfterWrite` differ for ultra-hot keys?
4. What happens to Redis TTL if you call `SET key value` without specifying expiration or `KEEPTTL`?
5. Why can adding jitter by **adding** 30 seconds onto a 120-second hard TTL violate the contract?
6. If cache hit ratio reaches 99% yet wrong prices are still returned right at 09:00, which metrics and update paths should be investigated?
7. When should you remove caching from a decision point instead of shrinking TTL further?

**Completion criteria:** you choose TTL from **business requirements and real change frequency**, clearly state assumptions on reads/writes, resources, multiple tiers, and freshness clocks; combine TTL with invalidation/versioning when needed; and verify via data age, revisions, hit ratio, p95/p99, DB QPS, and memory. Only then does TTL become a tool for cutting latency and source load in **DATA_CACHING** without sacrificing correctness.
