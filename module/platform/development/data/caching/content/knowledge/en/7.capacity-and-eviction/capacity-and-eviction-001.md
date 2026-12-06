# Distinguishing Expiration from Capacity Eviction

> **Module:** DATA_CACHING · **Chapter:** Capacity and Eviction
>
> Caching reduces latency and data source load by retaining frequently used results. However, a cache entry can disappear either because **its time to live has expired (expiration)** or because **the cache needs to free space (capacity eviction)**. Both events often lead to a cache miss, yet they have different causes, metrics, and remedies. In the DATA_CACHING module, distinguishing between them is essential for choosing TTLs, eviction policies, cache sizes, invalidation mechanisms, and cache stampede protections—enabling you to implement Caffeine, Redis, and Spring Cache with controlled correctness, freshness, and cost.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the differences between **expiration**, **capacity eviction**, **invalidation**, and **value replacement**.
2. Predict a key's behavior based on time, TTL, entry/memory limits, and victim selection policies.
3. Understand why a key with remaining TTL can still be evicted, and why an expired key is sometimes not physically freed immediately.
4. Configure and observe behavior with Caffeine and Redis; understand Spring Cache's role in applying the cache provider's policies.
5. Diagnose low hit rates, excessive evictions, cache stampedes, and increased source load using appropriate metrics.

## 2. Two Mechanisms with Different Purposes

**Expiration** is when an entry is no longer permitted to be used after a time-based condition, such as 5 minutes after being written. Its primary purpose is to **limit the age or retention time of data**, helping control freshness and copy lifecycle.

**Capacity eviction** is when an entry is selected for removal from the cache to comply with limits such as entry count, total weight, or memory. Its primary purpose is to **protect resources and prioritize useful data** when not every value can be kept.

| Aspect | Expiration | Capacity Eviction |
| --- | --- | --- |
| Cause | Time limit reached according to TTL or expiry policy | Memory/entry-count/weight limit hit; space needed for other data |
| Core Question | “Is this value still permitted to be used at the current time?” | “Which value should make room when capacity is limited?” |
| Can a key be removed while TTL remains? | Not due to premature expiration | **Yes** |
| Can a key be removed while the cache still has space? | **Yes**, when it expires | No need due to capacity pressure |
| Typical Controls | TTL, expire-after-write, expire-after-access, refresh/invalidation mechanisms | Capacity, value size, max weight, LRU/LFU, or replacement algorithms |
| Relation to Correctness | TTL can bound staleness under appropriate assumptions | Eviction usually causes a miss and reload; it does not prove the old value is wrong |
| Impact When Key Disappears | Subsequent reads must reload or return an allowed fallback | Similar, but the cause is lack of space to keep it |

**Invalidation** is a separate action: proactively removing or marking an entry invalid, usually because the data source has changed. For example, after an administrator edits a product description, the application deletes the related key. **Replacement/update** is overwriting a value with a new one; it should not be automatically treated as expiration or eviction.

Crucially, **a cache miss does not reveal its cause**. A key might never have been loaded, might have expired, been evicted, been invalidated, or been lost when a process restarted.

## 3. Lifecycle Diagram of a Cache Entry

~~~mermaid
flowchart TD
    A["Application loads and writes K into cache"] --> B["K exists and may be returned"]
    B --> C{"Event occurs?"}
    C -->|"TTL elapsed / expiry condition met"| D["Expired: do not use K anymore"]
    C -->|"Cache needs to free capacity"| E["Capacity eviction: remove K before TTL"]
    C -->|"Source updated / invalidate command"| F["Proactively invalidate K"]
    C -->|"Unchanged"| G["Cache hit"]
    G --> B
    D --> H["Next read misses"]
    E --> H
    F --> H
    H --> I["Reload from source if appropriate"]
    I --> A
~~~

### Timeline Example

Assume the cache stores each value with a **5-minute TTL from write time** and has a limit of **two keys**:

| Time | Event | Outcome |
| --- | --- | --- |
| 10:00 | Write A and B; both have TTL until 10:05 | Both A and B can hit |
| 10:01 | Write C while only two entries may be kept | One of A/B/C may be removed by the eviction policy even though TTL remains |
| 10:02 | Request reads the recently removed entry | **Miss due to insufficient capacity**, not expiration |
| 10:05 | The remaining entry written at 10:00 was not renewed and reaches TTL | **Expiration** despite no additional capacity pressure |

Do not definitively deduce whether A or B will be evicted before knowing the victim selection algorithm and recent accesses. Practical LRU/LFU implementations may use approximate algorithms or admission policies; limit enforcement may also run on a maintenance schedule.

A key can undergo capacity eviction at **10:01** even though its TTL is only scheduled to expire at **10:05**. Therefore, TTL **does not guarantee that a key stays alive for the full five minutes**. It is an upper bound on usage duration, not a promise of minimum retention time.

## 4. TTL Governs Age, Not a Reservation in RAM

### 4.1. Expire-after-write vs. expire-after-access

These two policies carry different semantics:

- **Expire-after-write:** an entry expires after a duration measured from write/update time as defined by the provider. Hit reads typically **do not extend its age** under this policy.
- **Expire-after-access:** the deadline is measured from the most recent qualifying access, so hit reads can extend the entry's lifetime.

For example, a product description is updated at the source at 09:00 and loaded into cache at 09:01. If the business accepts stale values for at most five minutes from load time, a 5-minute expire-after-write can be part of the solution. If only a 5-minute expire-after-access is used and reads arrive continuously, a hot key could be renewed indefinitely even after source content has changed: **good hit rate but poor freshness**.

Note: TTL measured from the cache write timestamp **does not by itself prove the newly read snapshot is fresh**. If the reload source is a lagging replica or stale upstream cache, you may write an already stale value with a fresh TTL. For strict freshness rules, combine source revisions, data confirmation timestamps, or properly scoped invalidation mechanisms.

### 4.2. Logical Expiration and Memory Reclamation Can Diverge in Timing

An expired value **must not be returned as a valid hit**, yet physically removing it from the storage structure may occur upon re-read or when a maintenance routine runs. For instance:

- In Caffeine, read/write operations and maintenance tasks help clean up expired entries. Do not expect removal callbacks to fire at the exact instant the clock crosses the TTL if no relevant activity or scheduler runs.
- In Redis, expiration uses both access-time checks (*passive/lazy expiration*) and background scanning (*active expiration*). A past-due key might not be physically reclaimed immediately in every situation.

This affects measurements of **remaining stored keys, used memory, and when expired events are recorded**, but it does not mean the application may use expired values as valid ones. Do not use the physical key count at a point in time to infer that expired entries are still being served.

### 4.3. TTL Does Not Replace Invalidation

If a displayed price is cached for 10 minutes but the actual price changes after one minute, TTL only caps the copy's maximum lifetime per policy—it does not push the new update out immediately. If fresh data is required right after publishing, you need **post-commit invalidation**, versioned keys, or an explicitly designed refresh mechanism.

Specifically, **prices at checkout, inventory counts for order confirmation, and access permissions requiring immediate revocation** must not be decided solely from a cache snapshot with remaining TTL. These operations must use an authoritative source and an appropriate consistency mechanism.

## 5. Eviction: When You Cannot Keep Everything

Suppose a search API has one million filter combinations, yet only a few thousand are called repeatedly. If everything is cached until a long TTL expires, memory grows rapidly. A capacity limit protects the system, but choosing **which keys to keep** directly affects the hit rate.

### 5.1. Approaches to Selecting Entries for Eviction

| Approach | Principle | Strengths | Limitations |
| --- | --- | --- | --- |
| **LRU** (Least Recently Used) | Prioritizes removing the least recently accessed entry | Fits when recency reflects likelihood of re-access | A sequential scan can push out useful keys; many products use approximate LRU |
| **LFU** (Least Frequently Used) | Prioritizes keeping frequently used entries | Fits when the hot key set has stable frequency | New keys may struggle to compete; often needs estimation/decay of old history |
| **Random** | Evicts randomly from a candidate set | Simple | May evict very hot keys |
| **TTL-based eviction** within a capacity policy | Prioritizes entries closest to expiration | Can work when many keys have relatively meaningful TTLs | Does not directly reflect access frequency; **distinct from expiration at TTL** |
| **Admission + eviction considering frequency and recency** | Chooses both what deserves admission and what deserves retention | Can improve hit rate under large scans | Requires measurement on specific access patterns; no single algorithm is best for all workloads |

Do not equate algorithms across libraries. Caffeine uses recency/frequency management with specific optimizations (such as a TinyLFU-related admission policy in size-based eviction), whereas Redis offers several distinct eviction configurations. They are not guaranteed to pick the exact same "victim" for the same access sequence.

### 5.2. Capacity Is More Than Key Count

Two million tiny keys can be cheaper than a few thousand huge values; conversely, many very short keys still incur significant overhead. When designing limits:

- **Entry count:** fits when value sizes are relatively uniform, e.g., Caffeine `maximumSize`.
- **Weight / byte estimate:** fits when value sizes vary widely, e.g., Caffeine `maximumWeight` with `weigher`.
- **Cache system memory limit:** e.g., Redis `maxmemory` and `maxmemory-policy`.
- **Per-tenant / per-query-type limits:** evaluate so one group cannot consume the entire shared capacity.

If a cache stores both descriptions of a few hundred bytes and reports of several MiB, limiting solely by key count may poorly predict RAM usage. However, **estimated weights** do not replace actual heap/RSS measurements either: there are still metadata, object headers, serializers, management structures, and fragmentation.

## 6. Caffeine: Configuring TTL and Capacity Simultaneously

Example of a local cache in a Java application. `ProductCard` and `ProductRepository` are hypothetical domain types.

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

public final class ProductCardLookup {
    private final ProductRepository repository;

    private final Cache<String, ProductCard> cache = Caffeine.newBuilder()
            .maximumSize(20_000)                      // Capacity limit.
            .expireAfterWrite(Duration.ofMinutes(4))  // Value age limit.
            .recordStats()
            .build();

    public ProductCardLookup(ProductRepository repository) {
        this.repository = repository;
    }

    public ProductCard read(String tenantId, long productId) {
        // tenantId must come from an authenticated context.
        // Key concatenation example is appropriate when components have strict formats.
        String key = tenantId + ":" + productId;
        return cache.get(key,
                ignored -> repository.loadCard(tenantId, productId));
    }

    public long estimatedEntries() {
        return cache.estimatedSize();
    }
}
~~~

Configuration explanation:

- `maximumSize(20_000)` limits the approximate number of retained entries; under capacity pressure, Caffeine can evict entries according to its management policy.
- `expireAfterWrite(4 minutes)` expires a value after it has existed for that duration since write/update, even with no capacity pressure.
- Both conditions are **simultaneously active**: an entry can expire or be evicted early due to capacity; the numbers 20,000 and four minutes are illustrative and must be tuned using measured data.
- `cache.get(key, loader)` coordinates loading for the same key within the cache instance's scope, which helps when multiple requests miss together; if the loader returns `null`, Caffeine does not store null values via this API. Not-found results must be handled separately if negative caching is desired.
- `recordStats()` provides hit/miss and eviction statistics, but total eviction count alone is insufficient to accurately distinguish expiration from size-based eviction. Removal-cause statistics should be added if the goal is to separate the two.

Caffeine instances in different JVMs hold separate copies; eviction or invalidation on instance A does not automatically remove keys on B. `estimatedSize()` may temporarily include expired entries awaiting maintenance; it is not an exact heap memory measurement.

### 6.1. Identifying Removal Causes in Caffeine

Caffeine provides `RemovalCause`, where causes such as `EXPIRED`, `SIZE`, `EXPLICIT`, and `REPLACED` help classify removals. You can attach a removal listener to record metrics by **cause** instead of guessing from a cache miss:

~~~java
Cache<String, ProductCard> cache = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofMinutes(4))
        .removalListener((key, value, cause) -> {
            if (cause == RemovalCause.EXPIRED) {
                // Increment metric "cache.removal" with cause="expired".
            } else if (cause == RemovalCause.SIZE) {
                // Increment metric "cache.removal" with cause="size".
            }
        })
        .build();
~~~

The example requires importing `RemovalCause` along with the appropriate DTO types and libraries. Removal callbacks may run asynchronously depending on the provider's mechanism; do not design business logic that requires the callback to run **at the exact moment** the TTL expires or synchronously with a request. Do not use the callback as the sole place to persist critical data.

In Caffeine, `maximumWeight` and `weigher` are useful when values vary greatly in size. The system must define a stable, non-negative weight reflecting relative cost. Weights are usually determined when an entry is written/updated; if a mutable object grows afterward, the cache does not automatically know the new byte count. Use immutable DTOs and measure actual RAM to avoid mistaking weight for an absolute heap limiter.

## 7. Redis: TTL and maxmemory-policy Operate Independently

Redis can hold each key with a TTL while simultaneously enforcing `maxmemory` and `maxmemory-policy`. Example for a **test** environment:

~~~conf
# redis.conf (illustrative example, not a universal production configuration)
maxmemory 256mb
maxmemory-policy allkeys-lfu
~~~

Write command with TTL:

~~~redis
SET catalog:product:v2:tenant:42:id:982 "{\"title\":\"Notebook\"}" EX 180
TTL catalog:product:v2:tenant:42:id:982
~~~

If Redis needs to free memory while the key still has remaining TTL, the `allkeys-lfu` policy can select that key for early eviction. If there is no memory pressure, the key will still expire after 180 seconds if no new writes occur.

**Note on SET and TTL:** In Redis, a plain `SET` that overwrites a key without specifying an expiration clears the previous TTL; pass `EX`/`PX` or use `KEEPTTL` when you genuinely want to preserve the existing TTL. Do not split `SET` and `EXPIRE` into two separate commands if an intermediate failure could leave a key with no lifetime limit.

### 7.1. Eviction Policies to Distinguish

| Redis maxmemory-policy | Candidate Set for Removal Under Capacity Pressure | Meaning and Risks |
| --- | --- | --- |
| `noeviction` | Does not proactively evict keys due to maxmemory | Writes requiring additional memory may fail; do not assume every SET succeeds |
| `allkeys-lru` | Any eligible key | Prioritizes removing less recently accessed keys via an approximate mechanism; a key's TTL does not exempt it from eviction |
| `allkeys-lfu` | Any eligible key | Prioritizes retaining frequently accessed keys via an approximate LFU mechanism |
| `allkeys-random` | Any eligible key | Selects randomly; may evict hot keys |
| `volatile-lru` | Only keys with an expiration configured | Keys without a TTL are excluded from the candidate set; easily causes pressure if most keys lack a TTL |
| `volatile-lfu` | Only keys with an expiration | Must ensure the candidate set is large enough; lacking eligible keys can lead to write errors |
| `volatile-ttl` | Only keys with an expiration | Tends to pick keys closest to expiring, but the action happens **before TTL elapses**, so it is still capacity eviction |

Redis's LRU/LFU algorithms are implemented using mechanisms suited for operational efficiency and should not be assumed to be a perfect LRU queue or exact access counter. Available policies and detailed behavior may depend on the Redis version; verify the actual configuration in operation.

If `volatile-*` does not have enough keys with TTLs to free, operations requiring additional memory may fail. When using Redis strictly as a cache rebuildable from a DB, `allkeys-lru` or `allkeys-lfu` are common candidates to benchmark; **no single policy fits every workload**. Avoid placing critical keys that only exist inside the same Redis namespace where arbitrary eviction is permitted.

### 7.2. Observing expired_keys and evicted_keys

Read commands for diagnostics:

~~~redis
INFO stats
INFO memory
TTL catalog:product:v2:tenant:42:id:982
~~~

| Observed Metric | Interpretation |
| --- | --- |
| `expired_keys` in `INFO stats` | Number of keys removed by the expiration mechanism since the counter started; usually a cumulative counter |
| `evicted_keys` in `INFO stats` | Number of keys evicted due to memory pressure under the configured policy |
| `keyspace_hits` / `keyspace_misses` | Successful/failed lookup counts reported by Redis stats; must be measured over time intervals |
| `used_memory`, `maxmemory` | Memory allocated by Redis / configured limit, not absolute actual RSS |
| `TTL key` returns positive number | Key currently has remaining lifetime in seconds |
| `TTL key` returns `-1` | Key exists but has no expiration |
| `TTL key` returns `-2` | Key currently does not exist |

**You cannot infer the cause from `TTL key = -2`.** A missing key could be due to expiration, eviction, `DEL`, a restart, never having been loaded, or a namespace change. Nor can you **divide `expired_keys` by `keyspace_misses` to get the percentage of misses caused by TTL**: one key expires once yet can cause thousands of concurrent request misses; expiration counters may also be updated only after cleanup runs.

Measure **deltas over time** for counters and correlate them with `GET`/`SET` traffic, hit rate, DB QPS, TTL policy, and value sizes. `used_memory` is affected by Redis data structures, fragmentation, and auxiliary memory; actual RSS can exceed `maxmemory` depending on runtime behavior.

## 8. Spring Cache: Configuration Lives in the Provider, Not in @Cacheable

`@Cacheable` lets Spring manage lookups and cache population. It does not itself choose TTL, size limits, or eviction policies. Those rules are enforced by Caffeine, Redis, or the corresponding `CacheManager`.

Spring Cache example using Caffeine:

~~~java
@Configuration
@EnableCaching
public class CacheConfiguration {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
                new CaffeineCacheManager("productCards");
        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofMinutes(4))
                .recordStats());
        return manager;
    }
}

@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productCards",
        key = "#p0 + ':' + #p1",
        sync = true
    )
    public ProductCard getCard(String tenantId, long productId) {
        return repository.loadCard(tenantId, productId);
    }
}
~~~

The example requires Spring Cache and Spring Caffeine dependencies/imports along with the corresponding DTO and repository; `public` classes should be placed in separate Java files. `sync = true` can reduce duplicate loads for the same key when supported by the provider within one cache scope; it does **not** automatically turn multi-JVM Caffeine caches into a distributed lock. Methods must be invoked through the Spring proxy; self-invocation within the same bean typically bypasses caching advice.

For `RedisCacheManager`, TTL and serialization must be explicitly configured per cache, whereas `maxmemory` and eviction policy are **Redis operational configurations**. If multiple applications share the same Redis instance, memory policies can cause them to impact one another. Setting a TTL on a Spring cache name does not allocate an isolated RAM budget for that cache.

## 9. Why Both Expiration and Eviction Cause Misses Yet Require Different Fixes

Suppose hit rate drops from 90% to 55% and DB QPS increases. Either cause can produce misses, but the remedies differ:

| Observation | Hypothesis | Next Check | Remediation Direction |
| --- | --- | --- | --- |
| `expired_keys` spikes; cache is not full; the same keys are requested again right after each TTL | TTL is too short relative to the reuse interval | Reuse time distribution, source age, freshness requirements | Consider increasing TTL **only if** business rules allow, or use refresh-ahead |
| `evicted_keys` spikes; `used_memory` is near budget | Capacity is insufficient for the working set | Key cardinality, value sizes, policy, hit rate by group | Reduce payload size, increase capacity appropriately, adjust policy/cacheable items |
| Many keys hit TTL in the same second; DB QPS spikes | Cache stampede due to synchronized expiration | Miss bursts, loader concurrency, TTL distribution | TTL jitter, single-flight, controlled refresh |
| Hot keys are evicted despite long TTLs | Large key set, admission/policy ill-suited to workload, or large values crowding space | Hot keys, scan traffic, group-level evictions | Evaluate admission, separate value types, LFU/LRU policy, and capacity |
| `TTL key = -1` for many keys that should expire | Writes omit TTL or a new `SET` drops TTL | Write paths, serializers, Redis commands | Write `SET` with `EX`/`PX`; test all update paths |
| Cache just deployed/restarted; misses rise while expired/evicted do not | Cold start | Restart timestamps, memory/cache size, DB load | Selective warmup and source load limiting |
| After source updates, keys are `DEL`eted and reloaded repeatedly | Proactive invalidation | Events/commits, invalidation logs, versions | Evaluate write frequency and cache lifecycle rather than blindly raising TTL |

Changing TTL to "fix eviction from insufficient RAM" may not help, and can sometimes keep keys alive longer and worsen pressure. Conversely, adding RAM to "fix stale data" does not guarantee freshness; stale values may even stay longer if TTL is inappropriate.

## 10. Capacity, Working Set, and Memory Efficiency

The **working set** is the group of keys accessed frequently enough within a meaningful time window. If the working set exceeds the cache's storage capacity, many reads will have to reload even before TTL expires. If most keys are queried only once, increasing capacity may also fail to raise the hit rate noticeably.

A rough estimation formula:

~~~text
Payload RAM ≈ live entries × average value size

Actual RAM  ≈ payload + key bytes + metadata + allocator/fragmentation
              + provider-specific operational overhead
~~~

Example with 100,000 values averaging 10 KiB each:

~~~text
100,000 × 10 KiB = 1,024,000,000 bytes ≈ 0.954 GiB for values alone
~~~

This figure **excludes** key sizes, Redis overhead, replicas, JVM heap object headers, or bandwidth. If p99 payloads are many times larger than the mean, using the average to forecast limits can be unsafe. Measure the size distribution and cap abnormal values.

Good design usually starts by caching only the data actually needed: small DTOs instead of full ORM entities; bounded page sizes; canonicalized query keys to avoid artificial cardinality; and keeping very large reports out of the same cache group as thousands of small keys when they degrade hit rate.

### Do Not Reflexively Increase Capacity to Hold Every Key

Adding RAM costs money and can mask cardinality issues. If 95% of search queries occur only once, keeping those results in cache barely reduces source load; they even push hot keys out. An admission policy or caching only shared sub-computations can sometimes outperform doubling RAM.

In distributed systems, each Caffeine instance has its own working set; total RAM consumption is summed across JVMs, not just one process's `maximumSize`. Shared network Redis reduces L2 duplication but pays round-trip/serialization costs and still requires key limits.

## 11. Expiration or Eviction Can Trigger a Cache Stampede

A hot key in cache serves 3,000 requests/second. When its TTL expires, 200 nearly simultaneous requests all miss; if each queries the source directly, the DB takes 200 duplicate loads. This phenomenon is a **cache stampede**.

Capacity eviction can also cause a stampede: a hot key is pushed out due to lack of space right before many requests need it at once. Mitigations overlap, yet identifying the root cause matters:

- **Single-flight / request coalescing:** only one loader fetches a given key within the coordination scope; Caffeine's loading API can help within one JVM, while multi-instance Redis setups may need distributed coordination or a coalescing layer.
- **TTL jitter:** prevents many **different keys** from expiring at the exact same moment, though it does not stop concurrent requests from missing **the same key**.
- **Refresh-ahead:** refreshes frequently used keys before TTL expires if business rules and source budget allow.
- **Stale-while-revalidate:** temporarily serves an older copy within a controlled window, **only when the business tolerates stale data**.
- **Reasonable admission/capacity:** for capacity churn, retain hot keys instead of repeatedly evicting and reloading them; increasing TTL does not address this root cause.
- **Rate limits, timeouts, and max source load:** protect the DB if the cache is cold or unreachable.

Never use stale fallback for decisions requiring the latest state, such as charging money or immediately revoking permissions. A cache can generally be lost entirely; the source must have a controlled recovery path rather than taking unbounded load spikes.

## 12. Measurement and Diagnosis Practice

A test plan should isolate **two independent conditions** before testing them together:

1. **Expiration only:** use a capacity larger than the working set, set a short TTL, write an entry, and read after TTL. Verify misses upon expiration without blaming insufficient RAM.
2. **Capacity only:** set a long TTL, use a small size limit, and load more distinct keys than can fit. Verify that some keys miss despite remaining initial TTL, and observe size removals / evicted counters.
3. **Both:** set realistic TTL and capacity limits, and run a representative workload to see which mechanism dominates.
4. **Cold start and failures:** restart the cache, generate a traffic burst, and measure concurrent loaders, DB QPS, p95/p99, and system recovery time.
5. **Source updates:** test post-commit invalidation; verify stale data does not persist beyond allowed limits across all cache tiers.

| Metric | How to Read the Result? |
| --- | --- |
| Cache hit ratio = hits / (hits + misses) | Shows reuse across actual cache lookups; does not identify the miss cause |
| Expired removal count/rate | Increases when entries reach their deadline and are cleaned by the expiry mechanism |
| Capacity eviction count/rate | Increases when the cache drops entries due to capacity limits |
| Entry count, RAM/heap/RSS, value size p50/p95/p99 | Checks capacity usage and overhead |
| DB/source QPS, CPU, connection pool, request p95/p99 | Proves whether the cache reduces load or leaves the system vulnerable on misses |
| Stale age and invalidation lag | Checks data correctness, not just hit ratio |
| Concurrent loads per key, miss bursts | Detects stampedes following TTL or eviction |

Counters are usually cumulative: analyze **deltas over time intervals** and correlate them with traffic instead of comparing raw totals across two instances with different uptimes. One expiration or eviction is a **per-key** event, whereas many requests can miss that same key; do not assume every miss represents a separate expiration event.

### Simulation Exercise

In one minute, the application queries the cache 10,000 times and gets 8,000 hits and 2,000 misses. The hit rate is **80%**. Redis records 120 expired keys and 450 evicted keys during the same interval.

**You cannot say 120 of the 2,000 misses were caused by TTL and 450 of the 2,000 misses were caused by insufficient RAM.** One expired key can cause hundreds of misses; one evicted key might never be read again; some misses come from new keys. You need group-level request tracing, removal causes, controlled experiments, and key distributions to attribute causes rigorously.

## 13. Four Decision-Making Scenarios

### Scenario A — 9 Minutes Left on TTL, Yet the Key Vanishes

A Redis cache has a 10-minute TTL; a value was written one minute ago. Redis `maxmemory` is nearly full under `allkeys-lru`; suddenly the key is gone.

**Analysis:** Capacity eviction is entirely possible because TTL is a **maximum** lifetime, not a guaranteed 10-minute retention right. Check `evicted_keys` deltas, memory usage, and access patterns. If capacity churn happens frequently, consider reducing value sizes/cardinality, changing the eviction policy to match the workload, or scaling capacity with justification.

### Scenario B — High Hit Rate, Yet Data Is Too Stale

The application uses Caffeine expire-after-access of 30 minutes for reference prices. One product is read every second, so the key keeps renewing even after the source changes.

**Analysis:** Staleness can persist far too long. If the business requires bounding age since load time, consider expire-after-write, update-driven invalidation, or versioned keys. Do not treat hit rate as proof of correctness.

### Scenario C — Plenty of Free RAM, Yet Keys Expire

Redis uses only 30% of its RAM budget, but a key created 5 minutes ago had a 60-second TTL. Subsequent reads miss.

**Analysis:** Expiration still occurs even with no memory pressure; increasing `maxmemory` will not keep keys alive past TTL. Evaluate TTL against allowed staleness, reuse rate, and refresh options.

### Scenario D — Cache Capacity Doubled, Yet DB Still Overloads

The team doubled Redis RAM, but every key has an exact 60-second TTL and was warmed up together. Every minute, the DB suffers a sharp query spike.

**Analysis:** The primary issue may be synchronized expiration and a stampede, not insufficient capacity. Try TTL jitter, refresh-ahead, single-flight/distributed coordination, and loader limits. Re-measure source requests, not just free RAM.

## 14. Production Readiness Checklist

- [ ] Distinguished expiration, capacity eviction, explicit invalidation, replacement, and cold start.
- [ ] Derived TTL from the **freshness contract**; do not expect TTL to keep keys alive for the full duration.
- [ ] Decided between expire-after-write and expire-after-access according to business semantics.
- [ ] Estimated working set, key cardinality, value size distribution, and capacity limits.
- [ ] Chosen an eviction policy based on actual access patterns rather than assuming "LRU is always best".
- [ ] Ensured all Redis write paths requiring TTL attach TTL properly without accidentally dropping expiration.
- [ ] Measured expired and capacity evictions separately; never inferred cause solely from cache misses.
- [ ] Monitored hit rate, RAM, p95/p99, DB QPS, and cached copy age/freshness.
- [ ] Planned for cold starts, post-expiration/eviction stampedes, and load-limiting fallbacks.
- [ ] Designed invalidation on source changes, Caffeine/Redis distributed behavior, and authoritative sources for transactions.
- [ ] Tested TTL, capacity, and failures **independently and then combined** before tuning configuration.

**Remember:** **Expiration answers “until when is this cached copy permitted to be used?”, while capacity eviction answers “which copy should the cache keep when space runs out?”**. Both produce misses, yet they are not interchangeable and do not guarantee source data correctness. Good design requires an appropriate TTL, a realistic memory budget, access-pattern-aligned eviction, and metrics proving both latency reduction and source protection when cache contents change or disappear.
