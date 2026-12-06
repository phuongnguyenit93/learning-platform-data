# Least Frequently Used (LFU) Eviction Policy

## 1. What Problem Does LFU Solve?

Caching helps applications reduce latency and accesses to databases, external services, or expensive computations. However, cache memory is finite. When capacity is reached and new data must be admitted, the system has to decide **which item to keep and which to evict**.

**LFU** (*Least Frequently Used*) is a policy that prioritizes evicting the item with the **lowest usage frequency**, reserving resources for frequently accessed items. For example, if product A is read thousands of times per day while product B is read only once, LFU tends to retain A and pick B as an eviction candidate when memory fills.

This lesson belongs to the **Capacity and Eviction** chapter of the **DATA_CACHING** module. The module's goal is to design caches that lower latency and data source load while controlling correctness, freshness, and capacity; hence we must understand both LFU's strengths and its limitations. The final sections connect to Redis, Caffeine, Spring Cache, and operational metrics.

After this lesson, you should be able to:

1. Explain how LFU counts frequency and selects eviction victims, including ties in frequency.
2. Distinguish **LFU**, **LRU**, **TTL/expiration**, and **invalidation**.
3. Recognize the risk of keeping once-popular items that are now stale in usage; understand the role of **aging/decay**.
4. Distinguish exact LFU from approximate policies in Redis and Caffeine.
5. Evaluate LFU via hit rate, miss rate, source load, memory, latency, and data quality.

## 2. Where Does LFU Fit in a Cache Entry's Lifecycle?

A cache entry typically has a **key**, a **value**, optionally a **TTL**, and management metadata. On a read, the cache looks up the key to determine a *hit* or *miss*. An LFU policy records usage activity to inform eviction decisions when space is needed.

```mermaid
flowchart TD
    A["Application needs to read key K"] --> B{"Valid entry for K exists?"}
    B -->|Yes: HIT| C["Return value; may update usage statistics"]
    B -->|No: MISS| D["Load data from source"]
    D --> E{"Admit new entry into cache?"}
    E -->|No| F["Return result without storing"]
    E -->|Yes| G{"Cache has enough capacity?"}
    G -->|Yes| H["Store new entry"]
    G -->|No| I["Select victim per eviction policy"]
    I --> H
    H --> J["Return result"]
    C --> J
    F --> J
```

In basic LFU, the **victim selection** step favors the key with the smallest usage counter. However, deciding **whether to admit a new entry into cache** (*admission*) is a separate concern: some systems always admit new items and evict old ones; others compare the new item's expected usefulness against existing items.

Four concepts must be kept distinct:

| Mechanism | Why Is an Entry No Longer Used? | Primarily Based On |
| --- | --- | --- |
| **LFU eviction** | Cache needs space; least-used item is selected for removal | Estimated or counted access frequency |
| **LRU eviction** | Cache needs space; longest-unaccessed item is selected | Most recent access time |
| **TTL / expiration** | Entry exceeded its configured validity period | Time and expiration policy |
| **Invalidation** | Application proactively removes it knowing source data changed | Business signal/update |

**LFU does not guarantee fresh data.** An entry can be read millions of times with a high frequency yet still hold stale values. Separate TTLs, updates, or invalidations are needed when business rules require freshness. Conversely, an entry whose TTL has not expired can still be evicted early by LFU if cache capacity runs short.

## 3. How Does LFU Select an Eviction Victim?

To study the principle, consider **simple exact LFU** with three rules:

- Each newly inserted key starts at frequency `1` (an illustrative convention; not every product uses the same initial value).
- Each **hit** read increments the key's frequency by `1`; a miss does not increment a non-existent entry's frequency.
- When the cache is full and a new item must be inserted, evict the key with the lowest frequency. On a tie, evict the **least recently used** key within that frequency group (*LFU with LRU tie-break*).

### 3.1. Simulating a Cache Holding at Most Three Keys

Notation `A:3` means entry A currently has frequency `3`.

| Step | Operation | State After Operation | Decision |
| --- | --- | --- | --- |
| 1 | Write A, B, C | `A:1, B:1, C:1` | Cache holds exactly three entries |
| 2 | Read A twice, both hits | `A:3, B:1, C:1` | A is prioritized for retention |
| 3 | Read B once, hit | `A:3, B:2, C:1` | C has the lowest frequency |
| 4 | Need to write D | `A:3, B:2, D:1` | **Evict C**, then admit D |
| 5 | Read D once, hit | `A:3, B:2, D:2` | B and D tie on frequency |
| 6 | Need to write E | `A:3, D:2, E:1` | **Evict B** because B has been idle longer than D |

At step 4, LFU evicts C even though C may have been written more recently than A: the algorithm prioritizes **access count**, not recency alone.

At step 6, B and D both have frequency 2; the tie-breaking rule must be specified. With **LRU tie-break**, B is evicted because B's latest access happened at step 3, whereas D's was at step 5. General LFU algorithms are **not required** to use LRU for tie-breaking: systems may use creation time, random selection, or other criteria.

### 3.2. Thinking About Frequency

If `f(K)` is key K's counter, basic exact LFU selects:

```text
victim = key K with smallest f(K) among existing entries

If multiple keys share the same f(K):
    apply tie-breaker, e.g., least recently used key
```

Here, "frequently" means **within the historical window recorded by the counter**. Without a cap or decay of old counts, counters accumulate from when tracking began. When a system decays counts over time, LFU progressively favors keys used heavily **more recently**.

### 3.3. Pseudocode for an Exact LFU

```text
get(key):
    if key not in cache:
        return MISS
    item = cache[key]
    increaseFrequencyAndUpdateTieOrder(item)
    return item.value

put(key, value):
    if key already in cache:
        updateValueAndApplyDefinedFrequencyPolicy(key, value)
        return
    if capacity == 0:
        return
    if cache is full:
        victim = leastFrequentItemUsingTieBreaker()
        remove(victim)
    insert(key, value, initialFrequency = 1)
```

The pseudocode highlights three details that real implementations must define: **which operations count as usage**, **whether overwriting the same key increments/preserves/resets the counter**, and **how ties break**. Libraries maintain their own internal policies; do not assume every `put` increments frequency like `get`.

An exact LFU can achieve expected `O(1)` time for `get`, `put`, and victim selection by combining a hash table with doubly linked lists grouped by frequency. In return, it incurs extra metadata storage and per-access update work. A naive implementation scanning all keys for the smallest counter takes `O(n)` per eviction, unsuitable for large caches or high loads.

## 4. Comparing LFU and LRU: "Often Used" vs. "Recently Used"

**LRU** (*Least Recently Used*) evicts the entry whose latest access is furthest in the past. **LFU** evicts the entry with the lowest historical/estimated frequency. The two strategies can choose different victims in the same scenario.

Suppose a cache holds A and B, ignoring TTL:

- A was read `1,000` times earlier, but has not been read for 30 minutes.
- B was just read 5 times in the last minute.
- The cache is full and a new item C needs space.

An LFU with un-decayed cumulative counters tends to keep A (`1,000` beats `5`) and evict B. An LRU tends to evict A because A has been idle longer. **Which strategy performs better depends on upcoming reads:** if A continues to be heavily read, LFU keeping A pays off; if demand has shifted to B, holding onto A is wasteful.

| Load Scenario | Where LFU Can Excel | Where LFU Can Struggle |
| --- | --- | --- |
| Stable hot key set, skewed access distribution | Identifies long-term popular keys and protects them from random traffic | Needs time to learn initial frequencies |
| Sequential scan across many keys | Established popular keys are not immediately displaced by single-read items | Depends on admission rules and age of statistics |
| Hot keys shifting rapidly by hour/event | LFU with aging/decay can adapt | Purely cumulative LFU easily clings to past hot keys |
| Each key read strictly once | Little frequency signal to differentiate items | Frequency-tracking overhead yields no benefit |
| Widely varying value sizes | Can pair with weighted limits and suitable policies | Hit counting alone ignores memory cost and per-item savings |

Never conclude "LFU is always better than LRU." Suitability depends on **access workload shape** and miss cost. Adding admission policies and frequency decay can also produce behavior differing from textbook LFU or LRU.

## 5. Why Does LFU Need Aging or Decay?

### 5.1. The "Past Hot Key" Problem

Key `news:old-event` was accessed 50,000 times on day one, then almost nobody reads it afterward. A newly published key `news:new-event` starts receiving heavy reads but has not yet accumulated 50,000 hits. If old counts remain untouched forever, cumulative LFU may keep the old article even after real traffic has moved to the new one.

This is often termed **history-induced cache pollution**: memory is occupied by once-popular entries that no longer deserve priority.

### 5.2. Ways to Make Frequency Reflect Recent Demand

| Approach | Idea | Limitations |
| --- | --- | --- |
| **Decay / aging** | Reduce the weight of older counts over time | Must tune decay speed to workload shift cadence |
| **Time-window counting** | Consider activity only within a recent observation window | Extra memory cost, window rounding/truncation |
| **Approximate frequency sketch** | Use compact structures to estimate popularity | Has estimation error, collisions, and refresh policy dependence |
| **Combining recency with frequency** | Balance "recently accessed" and "often used" | More complex policy than pure LFU |

Example of periodic decay with a simple rule:

```text
Old frequencies:
  A = 1,000, B = 80, C = 10

After one halving step (example):
  A = 500, B = 40, C = 5

If decayed over multiple cycles while B receives more accesses:
  B can overtake A, reflecting current demand
```

This illustrates **aging logic**, not the exact algorithm of Caffeine or Redis. Decay strategies must be tested under live workloads: decaying too slowly clings to history; decaying too quickly erases the advantage of popular keys prematurely.

Counters need not grow unbounded. In real cache implementations, counts may be **approximate**, saturated at a cap, or adjusted over time. Therefore, do not treat internal frequency metrics as "exact access count since application start" unless the technology documentation guarantees it.

## 6. How Do LFU, TTL, Updates, and Capacity Interact?

LFU only determines priority order when **evicting entries for capacity**. It does not automatically solve:

1. **TTL-expired entries:** an expired entry must not continue being served as a valid hit merely because it has high frequency; stale entries may be removed or reloaded via loader.
2. **Source data changes:** requires cache updates or invalidation; wrong data can still be very popular.
3. **Large values:** a 40 MiB entry causes more pressure than many small entries. Entry-count limits and weight/memory limits are distinct management mechanisms.
4. **Concurrent cache misses:** when a hot key is evicted or expires, many requests may query the source simultaneously (*cache stampede*). LFU does not prevent stampedes; consider single-flight, per-key synchronized loading, sensible refresh, or TTL policies.
5. **Multi-tenant groups:** global frequency can favor high-traffic tenants; if fairness is needed, consider quotas or cache partitioning.

### Does Overwriting the Same Key Change Frequency?

Suppose the cache stores `product:42 → V1`, and the application updates it to `V2`. At least three valid decisions exist depending on business needs:

- **Preserve frequency** because it remains the same logical key and prior traffic still reflects popularity.
- **Reset frequency** because the new value changes characteristics, load cost, or usage value.
- **Use the provider's native policy** because the algorithm blends estimated frequency with an admission probation phase.

No universal LFU rule requires all providers to behave identically. When changing TTL or updating values, distinguish **expiration timestamps** from **access statistics used for eviction**.

### "Frequency per Byte" Metric

When optimizing for memory, intuition favors keeping items with high hits relative to storage cost:

```text
benefit_per_byte ≈ estimated_saved_source_cost / estimated_bytes
```

However, this is merely a **benefit analysis criterion**. Simple LFU does not automatically use this formula when selecting victims. Algorithms accounting for size, load cost, and popularity may be needed when entries are non-uniform.

## 7. Redis: Approximate LFU via Eviction Configuration

Redis offers LFU-based eviction policies, commonly:

- **`allkeys-lfu`:** when eviction is needed to meet memory limits, keys in general can become candidates, including keys without TTL.
- **`volatile-lfu`:** considers only keys with an expiry set; if too few eligible keys exist, some write operations may fail to free space and return memory errors.

Illustrative `redis.conf` example for a **dedicated Redis cache**, with sizing tuned to the environment:

```conf
maxmemory 256mb
maxmemory-policy allkeys-lfu
maxmemory-samples 5

# Parameters tuning LFU behavior:
# lfu-log-factor 10
# lfu-decay-time 1
```

The commented parameters here only highlight configuration names to understand, not required values to apply. `maxmemory` sets the memory policy threshold, `maxmemory-policy` chooses the eviction rule, and `maxmemory-samples` controls how many candidates Redis inspects during eviction.

**Redis LFU is not an exact all-time hit counter.** Redis uses an approximate frequency counter with probabilistic/logarithmic increments and time-based decay. Eviction relies on **candidate sampling**, so the evicted key is not necessarily the globally least-read key across all of Redis in an absolute comparison.

Inspection commands usable in a test environment:

```redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
CONFIG GET maxmemory-samples

INFO memory
INFO stats

# When an LFU policy is enabled and the key exists:
OBJECT FREQ product:SKU-42
```

`OBJECT FREQ` reflects an **approximate internal LFU counter**, not the exact total `GET` count. `INFO stats` exposes metrics such as `keyspace_hits`, `keyspace_misses`, and `evicted_keys` for cache observation; compute deltas between timestamps over equal intervals. When comparing frequencies across keys, remember counters decay and eviction candidates are sampled.

**Data note:** Under `allkeys-lfu`, a key can be evicted even without a TTL. A Redis cache under memory pressure must not be the sole store for business data requiring durability. Redis's support for RDB/AOF does not turn an eviction policy into a zero-data-loss guarantee for a system of record.

### When to Consider allkeys-lfu Instead of volatile-lfu?

If the entire Redis instance acts strictly as a rebuildable cache, `allkeys-lfu` allows the policy to select across the entire keyspace. If the same instance mixes TTL keys and non-TTL keys, `volatile-lfu` only evicts TTL keys yet risks running short of candidates. A safer design is usually **separating durable data and cache data** by role/instance, then configuring eviction for the exact scope.

## 8. Caffeine: W-TinyLFU Is Not Pure LFU

Caffeine is an in-process Java caching library. When configured with capacity bounds, Caffeine uses a modern management/admission policy based on **Window TinyLFU** (*W-TinyLFU*), combining frequency estimates with recency information rather than maintaining exact LFU counters for all keys and always picking the lowest total hits.

Simple example:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;

Cache<String, String> productCache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .recordStats()
    .build();

productCache.put("product:SKU-42", "Mechanical Keyboard");
String value = productCache.getIfPresent("product:SKU-42");

System.out.println(productCache.stats());
```

Here:

- `maximumSize(10_000)` bounds entry count per its capacity policy; it does not guarantee exactly 10,000 entries exist at every instant.
- Caffeine gathers access signals to manage entries. `recordStats()` enables hit/miss/eviction statistics for observation; it is **not a switch that turns on LFU**.
- When full, retention/admission depends on internal policy. You cannot use the exact LFU table in Section 3 to predict with certainty which key Caffeine will evict.
- To control TTL, add `expireAfterWrite` or `expireAfterAccess`; these govern expiration, not frequency-based victim selection.

If sizes differ significantly across entries, Caffeine also supports weighted bounds:

```java
Cache<String, byte[]> payloadCache = Caffeine.newBuilder()
    .maximumWeight(50_000_000)
    .weigher((String key, byte[] value) -> value.length)
    .recordStats()
    .build();
```

The example defines weight as the `value` content byte length and caps total weight at roughly 50 million units. **This is not an exact measurement of total JVM RAM:** object overhead, keys, cache structures, and post-insertion object mutations are not automatically accounted for. Avoid retaining a byte array and modifying its size/content in ways that invalidate weight; using immutable values or creating new instances is safer.

With Caffeine, evaluate **hit rate, hits/misses across shifting load phases, and adaptability** rather than claiming it runs pure LFU.

## 9. Spring Cache: Annotations Do Not Select LFU

Spring Cache provides an abstraction to declare cached methods. Example:

```java
@Cacheable(cacheNames = "productDetails", key = "#sku")
public ProductDto findProduct(String sku) {
    return repository.findBySku(sku);
}

@CacheEvict(cacheNames = "productDetails", key = "#sku")
public void invalidateProduct(String sku) {
    // Assumes the source update has been handled appropriately.
}
```

`@Cacheable` marks the cache lookup site and key, while `@CacheEvict` triggers proactive removal. Whether **LFU, LRU, W-TinyLFU, TTL, or memory limits** actually apply is determined by the underlying `CacheManager`, provider, and configuration. There is no general rule that adding `@Cacheable` enables LFU.

If Spring Cache uses Redis, check the Redis instance's eviction policy. If it uses Caffeine, check `maximumSize` or `maximumWeight` and Caffeine's internal algorithm. Two applications using identical annotations can exhibit different eviction behavior because their providers and operating conditions differ.

Also ensure methods are invoked through the configured Spring Cache mechanism; internal calls bypassing the interceptor/proxy can cause unexpected hit/miss discrepancies. Distinguish business-driven `@CacheEvict` from automatic eviction due to capacity limits.

## 10. Measuring LFU: Are More Hits Always Better?

**Hit rate** shows the proportion of lookups served from cache:

```text
hit_rate  = hits / (hits + misses) * 100%
miss_rate = misses / (hits + misses) * 100%
```

In one measurement window, 8,500 hits and 1,500 misses give an `85%` hit rate. Yet a cache at 85% hits is not necessarily better than one at 82% hits if the remaining misses are very expensive, cached values are large, or data is stale.

| Metric | Question to Answer |
| --- | --- |
| `hits` / `misses` and hit ratio by key group | What kinds of data is LFU retaining? |
| `evictions` over time | How severe is memory pressure? |
| `cache_size`, `used_memory`, and capacity limit | Is it hitting the ceiling continuously? |
| `source_qps` and source load time | How much database/API load is saved? |
| p50/p95/p99 API latency | How does end-user response time actually change? |
| Metadata/CPU update cost | Does frequency tracking introduce overhead? |
| Hit rate after demand shifts from group A to B | Does the policy retain "past hot keys" too long? |
| Stale reads exceeding threshold | Is LFU inadvertently preserving stale values lacking invalidation? |

### Two-Phase Load Experiment

You can construct a small test:

1. **Phase 1:** 80% of reads target group A; 20% spread across group B.
2. **Phase 2:** reverse it—80% read group B; group A receives minimal requests.
3. Hold cache capacity, data sizes, and miss model fixed; compare LRU, LFU without aging, and LFU with decay/admission.
4. Record metrics per phase, especially **adaptation time after the phase shift**.

Hypothetical figures *for analytical illustration*, not a technology benchmark:

| Policy | Phase 1 Hit Rate | First 5 Minutes of Phase 2 | What to Observe |
| --- | ---: | ---: | --- |
| LRU | 89% | 80% | Does it adapt quickly when the hot set shifts? |
| Cumulative-only LFU | 92% | 60% | Does it cling to group A too long due to history? |
| LFU with decay/admission | 91% | 84% | Does it balance long-term popularity with new shifts? |

These numbers merely illustrate trade-offs. There is no fixed conclusion that LFU with decay always achieves 84% hits or always beats LRU. Live workloads, key counts, decay intervals, miss costs, item sizes, and specific algorithms can reverse rankings.

**Accurate evaluation:** LFU does not replace TTL or invalidation. If hit rate rises alongside stale reads, review expiration deadlines or source update hooks; never use hit rate as the sole criterion.

## 11. Common Implementation and Operational Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Confusing LFU with LRU | Mispredicting which item gets evicted | Identify actual frequency, recency, and tie-break criteria |
| Using forever-cumulative counters | Old hot keys monopolize the cache | Consider aging, time windows, or adaptive admission |
| Counting every miss as a hit on cached keys | Misinterpreted statistics | Explicitly define which events modify frequency |
| Keeping excessive frequency metadata | Spending memory/CPU just to save cache | Compare benefit against overhead; consider approximate algorithms |
| Leaving entry count/capacity unbounded | Can exceed memory budget | Configure limits and monitor evictions/memory |
| Using only LFU while skipping TTL/invalidation | Serving stale data despite high hits | Design freshness and source synchronization separately |
| Using Redis `volatile-lfu` with almost no TTL keys | Insufficient candidates to free memory | Audit eligible keys and instance policy |
| Assuming Caffeine `recordStats()` turns on LFU | Misunderstanding the real policy | Separate statistics collection from capacity management |
| Storing irreplaceable primary data in an evictable cache | Risk of losing business data | Persist in durable storage; treat cache as rebuildable |
| Benchmarking only with a static hot key set | Missing LFU weaknesses when demand shifts | Test multiple load phases and add failure/eviction scenarios |

## 12. Self-Check Exercises

**Exercise 1.** A cache holds three entries, accessed `A` 12 times, `B` 5 times, and `C` 2 times. When adding `D`, which entry will basic LFU select? Assume all entries are valid with no other conditions.

**Exercise 2.** A cache holds `A:4`, `B:4`, `C:6`. B was accessed more recently than A. Under LFU with LRU tie-break, which entry is evicted?

**Exercise 3.** A news page was popular all last week but receives few reads lately; a new page just surged in views. Why might cumulative LFU keep the old page too long? Name one improvement.

**Exercise 4.** A key has high frequency yet its TTL has expired. Should LFU keep serving that value solely because it was read often?

**Exercise 5.** Switching Redis from `allkeys-lfu` to `volatile-lfu` changes the eviction candidate set in what way?

**Exercise 6.** A method uses `@Cacheable` backed by Caffeine with `maximumSize`. Can that policy be accurately described as pure LFU based on total access count?

**Suggested Answers:**

1. **C**, as it has the lowest frequency (`2`).
2. **A**, because A and B tie at frequency `4` while A was used less recently than B.
3. Old counters remain large even after demand shifts; use decay/aging, frequency windows, or adaptive admission.
4. **No**. Expiration and eviction are separate policies; expired data does not stay fresh just because it was popular.
5. `volatile-lfu` can only select keys with an expiry set, whereas `allkeys-lfu` considers keys generally; watch out for insufficient eligible candidates.
6. **No**. Caffeine's bounding policy is based on W-TinyLFU and factors like recency/admission, not a pure per-key LFU counter.

When choosing LFU in **DATA_CACHING**, treat it as a way to **prioritize resources by popularity**, not a mechanism guaranteeing accurate or fresh data. Final decisions should rest on access shape, adaptability when hot sets shift, capacity limits, miss costs, and actual measured metrics.
