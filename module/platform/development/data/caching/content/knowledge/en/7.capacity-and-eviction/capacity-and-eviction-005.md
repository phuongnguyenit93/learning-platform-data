# Insertion-Order and Random Eviction Policies

## Learning Objectives

In the **Capacity and Eviction** chapter of the **DATA_CACHING** module, this lesson focuses on two ways to pick which cache entry to remove when space runs out: **FIFO (First In, First Out)** and **Random eviction**. After studying, you can:

- Explain the differences between **eviction**, TTL-based **expiration**, **invalidation**, and **admission**.
- Trace FIFO and Random when a cache is full, distinguishing insertion order from most recent access time.
- Evaluate the pros and cons of each policy based on read distribution, hot keys, value size, and memory budget.
- Distinguish FIFO and Random from LRU and LFU; recognize why simple policies can still produce many cache misses.
- Understand the practical configuration capabilities of **Redis, Caffeine, and Spring Cache** to avoid assuming every provider supports the exact same algorithms.
- Design experiments and measure hit ratio, p95/p99 latency, source load, eviction counts, and operational costs.

## 1. Why Must a Cache Choose an Entry to Evict?

A cache keeps data copies to reduce database queries, API calls, or expensive computations. Yet RAM and cost budgets are always finite. When a cache reaches its limit, the system must usually choose **which entry leaves the cache** to make room for new data.

Suppose a cache holds at most **three keys**. After loading `A`, `B`, and `C`, the system receives a request to insert `D`:

```text
Maximum capacity: 3 entries

Before: [ A | B | C ]
Insert request: D

Decisions needed:
- Should D be admitted into the cache?
- If admitted, should A, B, or C be evicted?
```

Two related yet distinct decisions:

1. **Admission:** is the new entry worth consuming cache resources?
2. **Eviction:** if space is needed, which stored entry should be removed?

Many introductory examples assume **every new entry is admitted**. In real systems, an admission policy may reject a result read only once to protect the hot set. FIFO and Random in this lesson primarily answer **the eviction question**.

### 1.1. Eviction Differs from Expiration and Invalidation

| Concept | Actor | Example | What It Does **Not** Guarantee |
| --- | --- | --- | --- |
| **Eviction** | Capacity policy / cache provider | Cache holds 3 entries; inserting D evicts an entry | Evicted entry is not necessarily stale or incorrect |
| **Expiration (TTL)** | Configured deadline | A lives at most 5 minutes from write time | Does not confirm A still matches the database for 5 minutes |
| **Invalidation** | Application logic / update event | Delete A right after the database updates A | Does not automatically solve cache capacity |
| **Admission** | Policy deciding whether to store | Do not cache results unlikely to be reused | Does not replace invalidation or TTL |

An entry can be evicted **before its TTL** even while the data remains valid. Conversely, a TTL-expired entry may be dropped on access or cleaned up in the background depending on the provider; it does not wait for the cache to fill. **An eviction policy is not a freshness policy.**

### 1.2. Entry-Count Bounds vs. Byte Bounds

These two bounds are not equivalent:

- **Entry count:** at most 10,000 keys/values, regardless of value size.
- **Memory/weight budget:** bounds memory cost or estimated weight, where one large entry can displace many small entries.

For example, 100,000 values with an average raw data size of **2 KiB** require roughly:

```text
100,000 × 2 KiB = 200,000 KiB ≈ 195.3 MiB
```

This is only **raw data**. Real memory also includes keys, metadata, cache structures, Java objects/serialization, allocator overhead, size variance, and headroom. Always measure real footprint rather than just multiplying entry count by an assumed size.

## 2. FIFO: First In, First Out

**FIFO (First In, First Out)** chooses the entry **inserted into the cache earliest among remaining entries** as the next eviction victim.

Queue intuition:

```text
Queue head (oldest)                      Queue tail (newest)
        A                 B                      C

When adding D while full:
- Evict A.
- Keep B, C.
- Append D at the tail.

Result: B -> C -> D
```

FIFO follows **insertion order**, not popularity or most recent access. A continuously read entry can still be evicted if it is the oldest entry in the queue.

### 2.1. Step-by-Step Simulation

A cache has capacity for three entries and starts empty. The request sequence is:

```text
A, B, C, A, D, A
```

Assumptions: every cache miss successfully loads the new key; no TTL, invalidation, or admission rejection; order shown from **oldest → newest**.

| Step | Request | Hit/Miss | FIFO Cache After Step | Evicted |
| ---: | --- | --- | --- | --- |
| 1 | A | Miss | A | — |
| 2 | B | Miss | A, B | — |
| 3 | C | Miss | A, B, C | — |
| 4 | A | **Hit** | A, B, C | — |
| 5 | D | Miss | B, C, D | **A** |
| 6 | A | Miss | C, D, A | **B** |

FIFO yields **1 hit out of 6 requests**, a hit ratio of `1/6 ≈ 16.7%`. Reading `A` at step 4 does not move A to the tail of the queue, so A remains the oldest entry and is evicted at step 5.

### 2.2. Which Operations Change FIFO Order?

Spell this out clearly in the cache contract:

| Operation | Standard Insertion-Order FIFO |
| --- | --- |
| Reading an existing key (hit) | Does **not** change position |
| Loading a missing key | Places key at the tail |
| Loading when full | Evicts head entry, then appends new key |
| Explicitly deleting/invalidating a key | Removes entry from the queue |
| Key expires by TTL | Removes from valid entries per TTL policy |
| Overwriting an existing key's value | Must **explicitly define** whether it keeps position or counts as re-insertion |

A FIFO implementation preserving **insertion order** typically keeps the original position when replacing an existing key's value; deleting and re-inserting treats the key as a fresh insertion. Do not leave such differences as surprises during library upgrades.

### 2.3. Advantages of FIFO

- **Easy to understand and simulate:** insertion order is an explicit selection rule.
- **Minimal metadata:** no need to update position on every hit read.
- **Predictable access cost:** a linked queue or equivalent lets you evict the oldest entry efficiently when bounded by key count.
- **Fits simple requirements:** when many entries have similar value and low post-load reuse, avoiding complex hotness-tracking algorithms.

**Main limitation:** FIFO does not know which entries are still accessed frequently. It can evict a hot key simply because it was loaded early, causing repeated misses, higher source load, and potential stampedes.

## 3. Random Eviction: Picking a Victim at Random

**Random eviction** selects an entry from the **eviction-eligible** set using a random mechanism rather than insertion order or usage history.

With `A, B, C` in cache and `D` arriving, in an ideal **uniform** model over the three entries:

```text
P(evict A) = 1/3
P(evict B) = 1/3
P(evict C) = 1/3
```

One run might evict B; another might evict A. **You cannot assert with certainty which entry will leave the cache on a single run** without knowing the random outcome.

### 3.1. Simulating the Same Access Sequence

With `A, B, C, A, D, A` and capacity for three entries:

1. A, B, C are the first three misses; the cache holds A, B, C.
2. Reading A at step 4 is a hit.
3. When inserting D at step 5, Random chooses one of A, B, C.
4. If Random evicts **A** (probability `1/3`), step 6 will miss.
5. If Random evicts **B or C** (probability `2/3`), step 6 will hit.

Under the **uniform choice model and given trace**, expected hits:

```text
Guaranteed hit at step 4 = 1
Expected hit at step 6   = 2/3

Total expected hits = 1 + 2/3 = 5/3
Expected hit ratio  = (5/3) / 6 = 5/18 ≈ 27.8%
```

This is a **probabilistic expectation for a specific example**, not a guaranteed outcome or proof that Random always beats FIFO. A particular Random run can do better, equal, or worse than another policy depending on trace and random draws.

### 3.2. Advantages and Limitations

| Aspect | Notes |
| --- | --- |
| Simple selection criterion | No need to store frequency or access timestamps for every entry |
| Independent of insertion order | An old entry is not automatically the next victim |
| Good baseline | Useful for checking whether a complex policy actually beats simple selection |
| Hard to predict single evictions | Results vary across runs if seeds or key sets change |
| Does not protect hot keys | Highly popular entries still have non-zero eviction probability |
| Ignores size and reload cost | Small and large entries can have equal odds under uniform key choice |
| Requires valid candidate filtering | Must avoid picking pinned entries or keys outside the evictable scope |

**Random does not mean picking a random byte in memory.** A uniform per-key policy gives equal probability to eligible entries; cache providers may differ in implementation details, so verify actual semantics.

### 3.3. Risk to the Hot Set

Suppose a cache holds 100 keys, of which **3 are very hot**. If Random uniformly chooses one of the 100 entries as a victim, the probability of evicting **any hot key in one eviction** is:

```text
P(evicting a hot key) = 3 / 100 = 3%
```

This 3% figure is a **probability within the assumed model**. Over many evictions, the likelihood of at least one hot key being evicted rises, though draws are not simply independent as the entry set changes. If a hot key is evicted, subsequent requests for it can miss and send heavy load to the source.

Random choice does not by itself prevent cache stampedes. Combine it with single-flight / load coordination, source concurrency limits, TTL, or appropriate refresh.

## 4. Comparing FIFO, Random, LRU, and LFU

FIFO and Random often serve as two simple baselines. In practice, systems also use **LRU** (Least Recently Used) and **LFU** (Least Frequently Used), as well as hybrid policies combining access history and admission.

| Policy | Prioritizes Evicting | Tracks Reads to Decide? | Typical Risk |
| --- | --- | --- | --- |
| **FIFO** | Entry inserted longest ago | No | Evicts old hot keys even if just read |
| **Random** | Randomly chosen eligible entry | No | Accidentally evicts very hot keys |
| **LRU** | Least recently used entry | Yes, by recency | Large scans can displace the hot set without proper admission |
| **LFU** | Entry with lowest usage frequency | Yes, by frequency | Previously hot data can linger if history is not decayed |

**LRU differs from FIFO:** on the same trace `A, B, C, A, D, A` with a three-entry cache, LRU treats the hit on A at step 4 as recent usage, so when inserting D it evicts B and keeps A. On that example LRU gets **2 hits / 6 requests = 33.3%**. This demonstrates the mechanistic difference, **not proof that LRU always beats FIFO/Random**.

### 4.1. The Best Policy Depends on the Workload

No single policy wins across all access sequences:

- If there is **temporal locality** (keys just read are likely to be read again soon), recency can help.
- If there is a **stable hot set**, frequency signals or frequency-based admission can protect heavily used entries.
- If keys are accessed fairly uniformly with no clear hot set, FIFO/Random may suffice with minimal management overhead.
- If the load is a **one-pass scan** over many new keys, caching every result pollutes the cache; switching FIFO to Random will not solve the root cause.
- If one key receives most requests yet holds a huge value, consider hit ratio, byte hit ratio, and reload cost; counting reads alone is insufficient.

Measure from traces or live workloads rather than choosing an algorithm by name alone.

## 5. FIFO and Random in Byte-Bounded Systems

A common design mistake is assuming every key consumes the same memory. When value sizes vary widely, one eviction may not free enough space for a new entry.

Example:

```text
Raw data limit: 10 MiB
Currently used: 9 MiB
New value: 4 MiB

Need to free at least: 9 + 4 - 10 = 3 MiB
```

If FIFO evicts the head entry of only 100 KiB, there is still not enough room; it may need to **keep evicting older entries** until the budget fits. Random may likewise have to pick **multiple victims**, and uniform per-key selection does not necessarily optimize RAM freed.

Real systems also incur memory fragmentation, key/metadata overhead, and internal structures. **Bounded admission** must be verified against provider-managed memory, not just summed raw JSON sizes.

### 5.1. Entries Larger Than the Budget

If a single value exceeds the entire allowed budget, the system needs a clear policy:

- Reject caching the entry and read from the source when needed.
- Return the normal result for the current request without keeping a copy.
- Partition caches by data type or cost if genuinely justified.
- Never evict every hot entry just to squeeze in one low-benefit value.

Admission rules can matter **more** than choosing FIFO vs. Random here.

### 5.2. Multiple Tenants Sharing a Cache

Suppose one tenant generates hundreds of thousands of low-reuse keys. In a shared cache, new keys can steadily push other tenants' entries out under FIFO or Random. Prefixes like `tenant-42:` distinguish keys but **do not grant an isolated RAM quota**.

When fair isolation is required, consider partitioning budgets by tenant/domain, separate cache objects, or separate infrastructure based on risk. Also measure hit ratio and evictions by low-cardinality groups so a large tenant cannot mask problems for others.

## 6. How Do FIFO and Random Interact with TTL?

FIFO and Random pick entries to evict **for capacity**; TTL determines when entries **expire by time**.

Example:

```text
A: loaded at 10:00, TTL 30 minutes
B: loaded at 10:01, TTL 10 seconds
C: loaded at 10:02, TTL 5 minutes
```

At 10:02:30, B has expired under a fixed-TTL model. If the cache sweeps expired entries before running eviction, it can admit D **without evicting A or C for capacity**. Conversely, if B has not yet been physically purged, the provider must still ensure B is never served as a valid entry.

**Do not treat FIFO as "the entry with the least remaining TTL gets evicted."** FIFO follows insertion order; selecting by remaining lifetime requires a different policy.

| Event | FIFO/Random | TTL/Freshness |
| --- | --- | --- |
| Key read very often | FIFO keeps order unchanged; Random ignores reads | May still have TTL or already be stale |
| Key hits TTL | Entry is no longer valid to serve | Expiration policy decides |
| Database updates record | Eviction policy does not know automatically | Requires invalidation/revalidation |
| Cache full on new key load | Eviction picks a victim | Victim may still have remaining TTL |
| L1 Caffeine and L2 Redis | May have different policies/budgets | TTL and invalidation must be coordinated |

### 6.1. When Eviction Happens Earlier Than TTL

A key with a 10-minute TTL gets evicted after 15 seconds due to capacity pressure. The next read becomes a **miss**, triggering an extra source query or L2 fetch. Thus, even with a long TTL, hit ratio stays low when the cache **cannot hold the working set**.

### 6.2. Eviction Can Amplify Stampedes

If a hot key is unexpectedly evicted, hundreds of requests for that key can immediately miss. This occurs whether FIFO evicted it for age or Random happened to pick it. Single-flight, concurrent load limits, and source resilience must be designed in.

## 7. Simple FIFO Simulation in Java

**Java `LinkedHashMap`** can preserve **insertion order** and evict the head entry past a threshold. The following snippet illustrates an **in-process entry-count FIFO cache**, omitting TTL, concurrency control, and distribution.

```java
import java.util.LinkedHashMap;
import java.util.Map;

public final class FifoCache<K, V> {
    private final Map<K, V> values;

    public FifoCache(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be > 0");
        }

        values = new LinkedHashMap<K, V>(16, 0.75f, false) {
            @Override
            protected boolean removeEldestEntry(
                    Map.Entry<K, V> eldest) {
                return size() > capacity;
            }
        };
    }

    public V get(K key) {
        return values.get(key);
    }

    public void put(K key, V value) {
        values.put(key, value);
    }
}
```

The final constructor argument `false` selects **insertion order**, not access order. Therefore `get(A)` does **not** move A to the tail. When inserting a new key makes `size() > capacity`, `removeEldestEntry` evicts the earliest-inserted entry.

Usage example:

```java
FifoCache<String, String> cache = new FifoCache<>(3);

cache.put("A", "a");
cache.put("B", "b");
cache.put("C", "c");
cache.get("A");      // A remains the oldest entry
cache.put("D", "d"); // A is evicted
```

**Limitations to remember:**

- This `LinkedHashMap` is **not thread-safe**. Concurrent usage requires proper locking/synchronization; simply adding `synchronized` still does not solve TTL, duplicate loads, or multi-instance scaling.
- Updating an existing key's value via `put` normally **keeps its insertion-order position**. If the application wants "overwrite = newest," explicitly define and implement remove-and-reinsert behavior.
- `capacity` only counts entries; byte footprint and source load remain unbounded.
- This code exists solely to explain FIFO; production applications should prefer proven cache providers handling concurrency, expiration, metrics, and operations.

## 8. Simulating Random Eviction

Random eviction picks an entry from the eligible set. Pseudocode assuming access/writes to underlying structures are properly synchronized:

```text
put(key, value):
    if key already exists:
        update value per contract
        return

    if capacity == 0:
        do not cache value
        return

    if cache is full:
        victim = uniformly pick a random existing key
        remove victim from cache

    insert key -> value

get(key):
    if key still in cache:
        return value
    else:
        return CACHE_MISS
```

In a simple implementation, you can maintain:

- `Map<Key, Value>` for average O(1) lookup.
- `List<Key>` to select a random index.
- `Map<Key, Index>` to track each key's list position and delete via **swap-with-last**, if average O(1) is required.

All structures must stay consistent across concurrent reads/writes, key updates, TTL removals, and invalidations. **Picking a random key by scanning the entire map on every eviction** costs O(n) and erodes caching benefits under high traffic.

For reproducible test runs, a simulation can use a **fixed RNG seed**. In production, Random outcomes depend on traces and implementations; never conclude a policy is superior from a single run.

## 9. Practical Capabilities of Redis, Caffeine, and Spring Cache

### 9.1. Redis: Includes Random Policies Under Memory Pressure

Redis uses `maxmemory` and `maxmemory-policy` to control behavior when the configured memory limit is reached. Two policies directly relevant here:

| Redis Policy | Meaning |
| --- | --- |
| `allkeys-random` | Picks randomly from **all eligible keys in the keyspace** |
| `volatile-random` | Picks randomly from **keys with an expiration set** |

Illustrative configuration example:

```text
maxmemory 512mb
maxmemory-policy allkeys-random
```

When running Redis, observe configuration and stats using authorized commands:

```text
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
INFO memory
INFO stats
```

`evicted_keys` in Redis stats signals eviction count; read it alongside `used_memory`, hit/miss ratios, key counts, and source latency. A rising `evicted_keys` value does not by itself show whether an algorithm is good or bad, as it depends on workload and memory pressure.

**Important notes:**

- Redis **does not offer `allkeys-fifo` as a standard maxmemory policy**. If FIFO is strictly required, build a separate order-management layer or pick a suitable store; do not mistake `allkeys-lru` for FIFO.
- `volatile-random` can only choose from TTL keys. If none qualify and memory is at the limit, memory-allocating commands may fail depending on Redis behavior/config.
- Application/tenant namespaces are naming conventions; `maxmemory` policies apply at the instance scope and do not split budgets per prefix.
- Redis also provides LRU/LFU/TTL-based policies and `noeviction`. Choose policies based on workload, data stability, shared cache usage, and non-evictable keys.
- If Redis also stores **queues or durable state**, do not assume random cache eviction is safe for those critical keys. Separate roles or infrastructure if required.

**Do not change production `maxmemory-policy` merely to experiment.** Run comparisons in a controlled environment with comparable workloads and configurations before deciding.

### 9.2. Caffeine: Provider with Optimized Admission/Eviction

Caffeine supports bounds such as `maximumSize` and `maximumWeight`, along with time-based expiration. Caffeine's entry management relies on access/admission signals; **there is no standard builder option to simply switch the policy to FIFO or Random** like the two theoretical policies above.

Example cache configuration by **entry count**:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, Product> cache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .recordStats()
        .build();
```

This example **does not create FIFO or Random**; `maximumSize` merely sets an entry limit and Caffeine applies the provider's internal policy. `recordStats()` supports observing hits/misses/evictions through the cache statistics API.

When values vary widely in size, Caffeine offers `maximumWeight` and `weigher` to estimate cost. The weigher must be consistent and fast; weight is not an automatic heap measurement, so combine it with real memory tracking.

Do not hand-roll FIFO/Random to replace a well-tuned production provider unless clear requirements and benchmark evidence demand it.

### 9.3. Spring Cache: An Abstraction That Does Not Choose the Eviction Algorithm

With Spring Cache:

```java
@Cacheable(
    cacheNames = "product-detail",
    key = "#p0 + ':' + #p1"
)
public Product loadProduct(String tenantId, String sku) {
    return repository.findByTenantAndSku(tenantId, sku);
}
```

`@Cacheable` marks a caching point in the read path. It **does not choose FIFO, Random, LRU, or LFU**. Memory-based eviction depends on the capabilities and configuration of the underlying **cache provider**:

- If Spring Cache uses **Redis**, the memory policy comes from the Redis instance/cluster configuration and key distribution.
- If Spring Cache uses **Caffeine**, entry/weight limits and provider policies are configured via `CacheManager` or Caffeine settings.
- `@CacheEvict` explicitly removes entries per business logic; it **differs** from automatic eviction due to insufficient capacity.

When measuring, verify the actual active `CacheManager`, provider settings, and live metrics instead of inferring from annotations.

## 10. Designing an Experiment to Compare FIFO and Random

To evaluate whether to choose FIFO, Random, or another policy, start with a representative trace or workload:

1. Collect **logical cache keys** at read points, separating tenant, locale, and output-affecting parameters.
2. Pick multiple time windows: normal hours, peak load, hot-key spikes, and hot-set transitions.
3. Keep **capacity budget and TTL/admission policies identical** when comparing FIFO and Random. Changing all three prevents attributing differences to eviction.
4. Simulate both cold start and warmed steady state; for Random, repeat across multiple seeds to inspect outcome variance rather than one run.
5. If values differ in size, compare under **byte/weight** limits and record total chosen capacity.
6. Measure on live-like workloads or replays with source load limits, accounting for concurrent misses and data freshness.

### 10.1. Metrics to Track

| Metric | Purpose |
| --- | --- |
| **Request hit ratio** | Percentage of lookups served by the cache |
| **Byte hit ratio** | Ratio of data bytes served from cache to total bytes requested; useful when value sizes vary |
| **Origin QPS** | Reload count from database/API; reflects load-shedding effectiveness |
| **Miss cost / saved origin cost** | Some misses are far more expensive than others |
| **Eviction count/rate** | How often entries are removed due to capacity |
| **Evicted entry reuse** | Is an evicted entry requested again shortly after? |
| **Entry count / used memory / weight** | Is the cache staying within its actual budget? |
| **p50/p95/p99 latency** | Latency across hits and misses, especially the tail |
| **Expiration vs. eviction** | How many misses stem from TTL expiry vs. capacity pressure |
| **Stale data / invalidation lag** | Is data still accurate and fresh enough; eviction alone never ensures freshness |
| **Hot-key duplicate loads** | Does the cache trigger stampedes when a key is evicted? |

Do not optimize purely for hit ratio. A cache with 95% hits where the 5% misses hit very expensive requests can still suffer terrible p99. Conversely, raising hit ratio by over-extending TTL can serve unacceptably stale data.

### 10.2. Example Result Analysis

Suppose a test with identical request traces and capacity yields:

| Policy | Hit Ratio | Origin Reads / 10,000 Requests | Evictions | Notes |
| --- | ---: | ---: | ---: | --- |
| FIFO | 72% | 2,800 | 2,000 | Many older yet hot keys were evicted |
| Random | 76% | 2,400 | 1,900 | Averaged over multiple seeds; run-to-run variance exists |
| LRU | 81% | 1,900 | 1,500 | This trace exhibits temporal locality |

**The figures above are hypothetical illustrations**, not real benchmarks of Redis, Caffeine, or any specific system. They show how to compare options. If users tolerate at most 30-second staleness, every scenario must enforce appropriate TTL/invalidation before comparing speed.

If one source read takes 50 ms and a hit takes 5 ms, you can estimate ideal average latency from hit ratio. Yet note explicitly that **the miss path typically includes cache lookup, source query, processing, and cache write**, so never treat a simplified formula as production measurement.

## 11. When to Choose or Avoid Each Policy?

| Condition | FIFO | Random |
| --- | --- | --- |
| Need a simple mechanism with predictable victim selection | **May fit** | Unpredictable victim selection |
| Durable hot set where old keys are read continuously | **Prone to evicting hot keys** | Still carries probability of evicting hot keys |
| Many new single-read keys | Can flush the hot set by insertion order | Can drop hot keys randomly; needs admission |
| Want a benchmark baseline for complex policies | Useful | Useful, test multiple seeds |
| Want a built-in policy directly in Redis | No standard FIFO `maxmemory-policy` | Has `allkeys-random` and `volatile-random` |
| Using standard Caffeine | Not a standard builder mode | Not a standard builder mode |
| Need freshness control | Requires independent TTL/invalidation | Requires independent TTL/invalidation |
| Multiple tenants share one budget | Can cause resource contention | Can cause resource contention |

Good cache design sometimes opts to **not cache an entry**, split caches by domain, adjust budgets, tune keys/TTL, or prevent stampedes before swapping FIFO and Random.

## 12. Case-Study Exercise

A product pricing read service has a cache holding at most **4 entries**. Data is loaded along the sequence:

```text
A, B, C, D, A, E, A
```

The cache starts empty; no TTL or invalidation applies in this simulation; all misses load successfully.

**Questions:**

1. After the first four requests, which keys are in cache and what is the FIFO order?
2. When the fifth request reads A, does FIFO move A to the tail of the queue?
3. When inserting E on the sixth request, which key does FIFO evict?
4. On the seventh request reading A, does FIFO return a hit or miss? What is the total FIFO hit/miss count over the 7 requests?
5. If Random picks uniformly among the four entries when loading E, what is the probability it evicts A? What is the probability the final request to A still hits?
6. Suppose E is 6 MiB while the byte budget only has 1 MiB free. Why might "evict one key" not suffice?
7. If A is a promotional price that changes dynamically, do FIFO or Random guarantee A stays fresh?
8. Redis is configured with `volatile-random`, yet most keys lack a TTL. What must be checked when the cache fills?
9. A Spring app uses Caffeine with `@Cacheable`; how do you confirm it does **not automatically become FIFO** just by setting `maximumSize`?
10. If 70% of reads target 10 hot keys, what should you measure before deciding to keep FIFO or Random?

**Reference Hints:**

- After four requests: `A → B → C → D`.
- Request 5 is a **hit on A**, leaving FIFO order unchanged.
- Loading E evicts **A** because A entered earliest. After step 6 the cache holds `B → C → D → E`.
- Final request for A is a **miss**, causing FIFO to evict B and insert A; the sequence has **1 hit and 6 misses**, hit ratio `1/7 ≈ 14.3%`.
- Random at step 6 has four candidates: probability of evicting A is `1/4 = 25%`; probability the last request for A still hits is `3/4 = 75%`, assuming uniform selection.
- Byte/weight budgets apply; multiple entries may need eviction, or E may be rejected from admission.
- FIFO/Random are capacity mechanisms; they do not replace TTL, invalidation, or version checks.
- Under `volatile-random`, only keys with expiration are candidates; when eligible candidates run out, memory-allocating commands may fail.
- Spring Cache is an abstraction; check the actual `CacheManager` and provider. Caffeine `maximumSize` does not configure FIFO.
- Measure top-K, hit ratio, evictions and post-eviction reuse, origin QPS, p95/p99, byte budget, TTL, and staleness before changing policies.

## Remember

**FIFO evicts the earliest-inserted entry; Random picks an eligible entry randomly.** FIFO is easy to simulate and avoids order updates on hits, yet can evict old keys that are still very hot. Random avoids insertion-order bias yet fails to protect hot keys and varies across runs. Both are strictly **capacity** mechanisms: they do not replace TTL, invalidation, access control, or stampede protection. In implementation, know that Redis offers Random via memory configuration, while Caffeine and standard Spring Cache APIs have no equivalent FIFO/Random toggles. Evaluate on representative workloads with equal budgets and TTL policies, then verify **latency, source load, freshness, and real memory** before choosing a policy.
