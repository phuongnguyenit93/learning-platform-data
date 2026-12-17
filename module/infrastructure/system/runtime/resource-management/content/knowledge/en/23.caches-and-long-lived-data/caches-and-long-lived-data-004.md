# Measuring Hit Rate Alongside Heap Cost and Reload Cost

Caches retain previously read or computed data so subsequent requests can retrieve it faster. A cache with a high hit rate is not necessarily beneficial: it might retain millions of objects in the heap, increasing GC, eviction, and synchronization overhead while the cached data is actually very cheap to reload. Conversely, a cache with a lower hit rate can still deliver high value if its hits avoid expensive database queries, slow service calls, or heavy CPU computations.

Evaluating a cache requires placing three sets of metrics side by side: **access efficiency**, **memory retention cost**, and **reload cost on miss**. Hit rate shows how many lookups are served from the cache; heap footprint shows how much memory data and metadata occupy; reload cost shows how much time, CPU, I/O, connections, and backend capacity misses consume. Data freshness and latency impact must also be included to avoid optimizing one metric while degrading the system.

This lesson guides you through properly defining hit/miss, measuring hit rates by request/byte/cost, estimating retained heap, measuring load penalty, analyzing eviction and cache churn, and deciding whether a cache is worth keeping or needs adjustments to size, TTL, admission policy, or loading strategy.

## Learning Objectives

After this lesson, learners will be able to:

- Define hit, miss, bypass, negative hit, and load failure.
- Compute request hit rate, byte hit ratio, and reload-cost-weighted hit ratio.
- Distinguish cumulative hit rate from interval hit rate.
- Measure heap footprint and retained size of a cache.
- Understand why an entry's shallow size does not equal its actual heap cost.
- Track allocation rate, live set, GC, and eviction.
- Measure time, CPU, I/O, and backend resources consumed per reload.
- Distinguish cache misses from actual backend loads when request coalescing is present.
- Identify cache stampedes, churn, pollution, and cold-start behavior.
- Evaluate trade-offs between memory budget, reload cost, and freshness.
- Use metrics/JMX/JFR/heap dumps to verify cache benefits.
- Design benchmarks and canaries to determine cache size, TTL, and admission policy.

## 1. What Does a Cache Do in the Request Lifecycle?

A cache maps keys to values. When a request needs data, the application looks up the key:

1. If a valid entry exists in the cache, the application returns the value from the cache.
2. If no entry exists, the application loads or computes data from the origin source.
3. The application may store the result in the cache according to policy.
4. Entries are replaced, expired, or invalidated when no longer suitable.

~~~mermaid
flowchart TD
    A[Request needs value] --> B[Cache lookup]
    B --> C{Valid entry found?}
    C -- Yes --> D[Cache hit]
    D --> E[Return cached value]
    C -- No --> F[Cache miss]
    F --> G[Load from source]
    G --> H{Load succeeded?}
    H -- No --> I[Report load failure]
    H -- Yes --> J[Admit value if policy allows]
    J --> K[Return loaded value]
~~~

A cache does not necessarily store every miss result. An admission policy may reject entries that are too large, rarely used, or have low reuse value. In such cases, the request is still served without creating a long-lived entry.

### Components to measure

| Component | Meaning | Related metrics |
|---|---|---|
| Key | Data identifier | Cardinality, key size, access distribution |
| Value | Retained data | Retained bytes, object count, entry age |
| Lookup | A single cache check | Hit, miss, bypass, lookup latency |
| Loader | Function that loads/computes data on miss | Load count, success/failure, load latency |
| Admission | Decision to place value into cache | Admission/rejection count |
| Eviction | Entry removal due to capacity limits | Eviction count, evicted weight |
| Expiration | Entry removal per TTL/idle time | Expiration count, entry age |
| Invalidation | Entry removal due to data change | Invalidation count and propagation delay |

Counting lookups, loads, and entry lifecycles separately explains why a cache exhibits a given hit rate and where resources are being spent.

## 2. Defining Hit Rate Correctly

Hit rate by lookup count:

\[
HitRate = \frac{Hits}{Hits + Misses}
\]

Miss rate:

\[
MissRate = \frac{Misses}{Hits + Misses} = 1 - HitRate
\]

For example, in one measurement interval there are 900,000 hits and 100,000 misses:

- Total eligible lookups: 1,000,000.
- Hit rate: 90%.
- Miss rate: 10%.

Hit rate must use the same definition across every cache and measurement interval. If one cache counts bypasses as misses while another excludes bypasses from the denominator, the two numbers cannot be compared directly.

### Hit, miss, and bypass

- **Hit:** the cache found a valid entry and returned the value.
- **Miss:** an eligible lookup did not find a valid entry.
- **Bypass:** the application intentionally skipped the cache, e.g., the request required latest data or caching was disabled.
- **Load success:** the loader successfully fetched the value after a miss.
- **Load failure:** the loader failed; does not equate to the cache lookup being a hit.
- **Admission rejection:** the value was loaded successfully, but policy declined to store it in the cache.

A bypassed request should not automatically be added to misses if the goal is to measure cache lookup effectiveness. Report bypass counts separately and clearly state the denominator.

### Negative cache hit

A cache may store negative results such as "does not exist", "unauthorized", or "configuration not found". Subsequent lookups can be hits even though the value represents the absence of data.

Negative caching is useful when negative results are expensive to confirm and rarely change. However, a short TTL or appropriate invalidation is needed so newly created records are not masked by stale negative entries.

Distinguish positive hits from negative hits if they have different freshness policies or business value.

### Zero requests does not mean 100% hit rate

If total lookups equal 0, hit rate is undefined. Some libraries return a default value of 1.0 when there are no requests; dashboards should display N/A or "no samples yet" rather than treating it as a perfect cache.

## 3. Measuring Hit Rate Over Time Intervals

Many cache libraries provide cumulative hit/miss counters from cache creation. Cumulative ratios can mask recent regressions.

Example:

- Since startup: 9 million hits, 1 million misses → 90%.
- In the last 5 minutes: 20,000 hits, 30,000 misses → 40%.

The cache is degrading under the current workload even though the cumulative number remains 90%.

With cumulative counters, compute the delta between two scrapes:

\[
IntervalHitRate =
\frac{\Delta Hits}{\Delta Hits + \Delta Misses}
\]

Where:

\[
\Delta Hits = Hits_{now} - Hits_{previous}
\]

Handle counter resets when processes restart, caches are recreated, or metrics exporters change series. If a counter decreases, start a new window instead of computing a negative delta.

### Measurement windows

Choose a window long enough for a representative sample, yet short enough to detect shifts:

- 1 minute: useful for fast alerting, but noisy under low traffic.
- 5–15 minutes: suitable for standard operational dashboards.
- 1 hour or 1 day: useful for traffic cycles and peak-hour workloads.

Do not compare a 30-second cache warm-up against a full-day steady state. Document warm-up duration, measurement window, and lookup count in the sample.

## 4. Request Hit Rate Does Not Tell the Whole Story

A hit for a 200-byte config object and a hit for a 2 MiB catalog object both count as one hit. Yet the amount of data and work avoided differs dramatically.

### Request hit rate

\[
RequestHitRate =
\frac{\text{Hit lookups}}{\text{Total eligible lookups}}
\]

This metric is suitable when lookups have relatively similar costs and sizes.

### Byte hit ratio

If the cache serves varying data sizes, you can measure:

\[
ByteHitRatio =
\frac{Bytes\ served\ from\ cache}
{Bytes\ requested\ from\ cache}
\]

Byte hit ratio shows how many bytes were served from the cache rather than the origin. Define bytes consistently as logical payload, decompressed bytes, or network-transferred bytes; do not mix units.

### Reload-cost-weighted hit ratio

To evaluate avoided work, assign an estimated reload cost to each key class or workload:

\[
WeightedHitRate =
\frac{\sum_{i \in Hits} ReloadCost_i}
{\sum_{i \in AllLookups} ReloadCost_i}
\]

`ReloadCost` can be CPU time, database service time, remote-call cost, or a consistently normalized cost score. Do not add milliseconds, bytes, and CPU cycles directly without a conversion model.

Example:

- 90% of lookups hit, but the hit keys are very cheap to reload.
- 10% of lookups miss on large data requiring complex queries.
- Request hit rate may be 90%, yet weighted hit rate is much lower.

This is why caches should not be chosen by request hit rate alone.

## 5. Breakdown by Key Type and Workload Group

A cache-wide number can hide underperforming key groups. Break down by stable groups:

- Cache name or domain.
- Endpoint/operation group.
- Tenant tier or workload class if cardinality is controlled.
- Positive/negative result.
- Data size class.
- Loader/source type.
- Hot key/cold key category.
- Read path or consistency mode.

Example table:

| Group | Lookups | Hit rate | Avg reload cost | Interpretation |
|---|---:|---:|---:|---|
| Static configuration | 100,000 | 99% | 2 ms | High hits, but cheap to reload |
| Product metadata | 500,000 | 92% | 18 ms | Likely significant backend savings |
| Permission lookup | 200,000 | 70% | 4 ms | Must inspect consistency and freshness |
| Large report fragment | 20,000 | 35% | 250 ms | Low hit rate, but misses are expensive |

Do not attach raw cache keys, user IDs, session IDs, or request IDs as metric labels. High cardinality can cause the metrics system itself to consume excessive memory and CPU. Use normalized key groups or query fingerprints.

## 6. Measuring Cache Heap Cost

A cache holds references to keys and values. Heap cost is not just payload size; it also includes object headers, references, entry nodes, hash table buckets, TTL/eviction metadata, listeners, statistics, and object graphs kept alive via references.

A single cache entry can keep an entire large object tree alive. If a value holds references to parents, collections, class loaders, or other payloads, that entire reachable object graph stays alive even if callers no longer use it.

### Shallow size and retained size

- **Shallow size:** the direct memory of an object, excluding other objects it references.
- **Retained size:** the amount of memory that could be freed if that object and objects kept reachable solely by it were no longer reachable from other roots.

Retained size is more useful when finding caches holding heap. However, if multiple caches or components reference the same object, do not mechanically sum the retained sizes of individual roots, as that double-counts shared objects.

### Object graph example

~~~mermaid
flowchart TD
    A[Cache map] --> B[Entry node]
    B --> C[Key object]
    B --> D[Value object]
    D --> E[Array / collection]
    D --> F[Nested objects]
    F --> G[Shared reference]
~~~

Entry nodes and map metadata are cache overhead. Values may retain arrays, collections, or nested objects. Shared references may also be retained by other components, so the entire retained graph cannot be attributed solely to one cache.

### Heap footprint does not equal entry count times average payload

Simple estimate:

\[
EstimatedHeap \approx
EntryCount \times (KeyBytes + ValueBytes + EntryOverhead)
\]

This is only a rough model. It can miss:

- Hash table capacity and unused buckets.
- Object alignment and compressed references.
- Collection backing arrays.
- Shared objects and duplicate references.
- TTL/eviction metadata.
- Listeners, callbacks, and stats state.
- String representations and char/byte arrays.
- Object graphs retained through values.
- Temporary allocations in loaders and serialization.

Use an estimator for initial budgeting, then verify with heap profiles/dumps.

## 7. Measuring Cache Footprint on the JVM

Combine multiple sources:

### Heap usage

Use `MemoryMXBean` or JMX to track heap used, committed, and max. Per memory pool, track old generation/tenured usage if exposed by the collector.

JVM-wide heap used is not solely cache. It also includes request state, off-heap thread stacks, frameworks, class metadata, temporary allocations, and other objects.

### Live set after GC

Compare heap usage after equivalent GC cycles or use live-set analysis. As the cache warms up, the post-GC live set can rise and stay elevated.

Do not actively call `System.gc()` in production just to measure cache. GC may be disabled, is only a hint, and distorts latency.

### Allocation rate

Cache lookups may avoid loads, yet key construction, wrappers, metric tagging, deserialization, and copying still allocate. Measure bytes allocated per operation and allocation rate to see whether the cache truly reduces allocations or merely shifts where they occur.

### Heap dump and dominator tree

Heap dumps help identify which objects retain cache entries and value graphs:

- Locate cache maps/segments/roots.
- Inspect the dominator tree.
- Check retained size.
- Compare key/value class counts.
- Find unexpected listeners or references.
- Check expired entries still reachable because cleanup has not run or another cache references them.

Heap dumps can contain sensitive data; collect, store, and share them strictly under security procedures.

### JFR

Java Flight Recorder helps observe allocations, GC, object statistics, and latency over a run window. JFR fits identifying allocation hotspots and cache warm-up impact, though it does not always provide exact retained size per cache.

## 8. Cache Size, Weight, and Heap Limits

A cache needs explicit limits. Two common kinds:

- **Maximum size:** limits entry count.
- **Maximum weight:** limits total application-estimated weight.

Maximum size fits when entries are relatively uniform in size. Maximum weight is useful when value sizes vary widely.

Weight does not automatically equal actual retained heap size. Weighers are typically key/value estimation functions; map overhead, entry nodes, alignment, and object graphs may not be fully accounted for.

### Caffeine example

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;

Cache<String, Profile> cache = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((String key, Profile value) ->
        estimateBytes(key, value))
    .recordStats()
    .build();
~~~

This example illustrates a cache with a 64 MiB weight budget. `estimateBytes` must return a non-negative integer in the same weight unit—here, estimated bytes. This is not a guarantee that the cache occupies exactly 64 MiB of heap; reserve extra headroom for metadata and object graphs.

A weigher is an estimate evaluated when an entry is added or updated. If a value is mutated in place after insertion, weight does not recompute automatically just because the object grew or shrank. Prefer immutable values or replace the entry with a new value so the cache updates weight. Check the contract and version of the library in use.

For very large entries, check the `int` limit on per-entry weight and define a policy for entries exceeding the budget. Never let the estimator overflow or return negative weights.

### Setting cache budget from heap budget

Do not allocate the entire heap to caching. One planning approach:

\[
CacheBudget =
HeapBudget - BaselineLiveSet - RequestHeadroom - SafetyMargin
\]

Where:

- `HeapBudget`: usable heap configured for the application.
- `BaselineLiveSet`: live data required when caches are small or disabled.
- `RequestHeadroom`: memory required for peak requests/concurrency.
- `SafetyMargin`: margin for bursts, GC, and estimation error.

This is a budgeting model, not an exact sizing formula. Verify under realistic load and heap profiling.

### Multiple caches must share one budget

If every team sets `maxWeight` independently, total caches can exceed the heap budget. Manage a process-wide total budget and allocate to individual caches:

| Cache | Weight budget | Rationale |
|---|---:|---|
| Configuration | 8 MiB | Small entries, cheap reload |
| Product metadata | 64 MiB | High reuse |
| Authorization | 16 MiB | Requires tight freshness |
| Report fragments | 96 MiB | Large entries, expensive misses |
| Total | 184 MiB | Must verify overhead and live set |

Numbers are illustrative only. Each cache's budget must be tuned to retained heap, hit value, reload cost, and consistency requirements.

The above budget is typically per process/instance. If a service runs 8 replicas and each keeps a 184 MiB local cache, total cluster cache footprint can approach 8 times that number, excluding overhead and warm-up variance. Track both per-instance footprint and total replica count to project backend and memory capacity.

## 9. How Do TTL, Expiration, and Eviction Affect Hit Rate?

TTL defines how long an entry is considered valid per policy. Expiration can happen by time since write or idle access depending on the cache library.

Eviction happens when the cache needs to free capacity or per replacement policy. An entry can be evicted before TTL if the cache hits its size/weight limit.

Common miss causes:

- Key has never been cached.
- Entry exceeded TTL.
- Entry was evicted due to capacity.
- Invalidation due to data changes.
- Cache restart or cold start.
- Admission policy declined to store the value.
- Keys differ due to inconsistent normalization.
- Value rejected after validation failure.

Measure miss reasons if exposed by the library; otherwise, instrument key paths at the application layer. Do not assume every miss means the cache is too small.

### Long TTL vs. short TTL

Long TTLs can raise hit rate, but increase stale-data risk and retain entries longer. Short TTLs improve freshness, but increase reload cost and churn.

TTL should be based on:

- Data change frequency.
- Staleness tolerance.
- Invalidation mechanisms.
- Reload cost.
- Key count and memory budget.
- Background refresh capability.

### Expiration does not necessarily free heap at the exact timestamp

Some caches execute expiration cleanup on access, via scheduler, or in maintenance passes. Logically expired entries may not be physically removed immediately. Measure estimated size, expired counts, and heap footprint separately; do not assume TTL expiry instantly lowers heap.

## 10. Eviction Policy and Admission Policy

Eviction decides which entry leaves the cache when capacity is needed. Admission decides whether a new entry is stored.

Common policies:

- **LRU:** removes least recently accessed entries.
- **LFU:** prioritizes retaining frequently accessed entries.
- **TinyLFU/W-TinyLFU:** uses frequency information for admission/eviction decisions and prevents scan pollution.
- **FIFO/segmented policies:** selects by order or lifecycle segments.
- **Size/weight-aware:** considers entry size rather than count alone.

No single policy fits all workloads. LRU suits some temporal locality patterns, yet sequential scans can push hot entries out. LFU can retain once-hot keys that are no longer needed. Admission policies help avoid caching one-off data.

### Cache pollution

A workload scanning millions of keys once can evict frequently accessed keys. Post-scan hit rate drops even though cache capacity did not change.

To detect:

- Track eviction rate.
- Track hit rate of hot-key groups.
- Observe key frequency distributions.
- Compare cache size to working set.
- Evaluate admission policies or segmented caches.

Do not log individual keys for analysis if cardinality is high; use sampling or sketches/frequency histograms.

### Cache churn

Churn happens when entries are continuously added and evicted:

- Entry count is stable, yet eviction and load rates are high.
- The same keys are reloaded repeatedly.
- The cache retains many rarely used entries.
- TTL/size policies do not fit the working set.

Hit rate can suffer from churn. However, high eviction rate alone is not automatically a bug: a bounded cache must evict when full. Examine avoided reload value and memory cost.

## 11. Measuring Reload Cost on Miss

Reload cost is not solely the duration of the loader statement. It can include:

- Waiting on a connection pool.
- Database execution and fetching.
- Remote API latency.
- Network transfer.
- CPU computation.
- Deserialization/decompression.
- File/object storage I/O.
- Lock or queue waits.
- Retries/backoff.
- Authentication and TLS.
- Mapping/copying into the object model.

Measure critical components separately to know what costs the cache is avoiding.

### Loader metrics

| Metric | Meaning |
|---|---|
| `load attempts` | Number of times the loader is actually invoked |
| `load success` | Successful loads |
| `load failure` | Failed loads |
| `load duration` | Time from start to completion |
| `loader CPU time` | CPU time consumed if measurable |
| `backend wait` | Time waiting on DB/API/connection pool |
| `bytes loaded` | Payload read from origin |
| `retries per load` | Number of retries within a load |
| `load concurrency` | Number of concurrently running loaders |
| `load queue wait` | Time waiting before loader begins |

Measure p50/p95/p99 and distributions, not just averages. A rare group of keys with an extreme miss penalty can determine the value of a cache.

### Miss does not always equal a backend load

When multiple concurrent requests miss the same key, the cache may coalesce/single-flight loads:

- 100 requests look up the same key.
- 100 lookup misses as observed by callers, or only 1 loader depending on implementation.
- A single backend load can serve all 100 requests.

Define counters clearly:

- Lookup misses: cache lookups that found no entry.
- Loader invocations: actual calls made to the origin source.
- Coalesced waiters: requests waiting on an in-flight load result.
- Load successes/failures: loader outcomes.

Do not use loader invocation count as the hit-rate denominator if the cache library defines hit/miss per lookup.

## 12. Cost Avoided by the Cache

For each key group \(i\):

\[
AvoidedReloadCost_i \approx HitCount_i \times AverageReloadCost_i
\]

Total avoided reload cost:

\[
AvoidedReloadCost \approx \sum_i AvoidedReloadCost_i
\]

This is an estimate. When loads involve concurrency, shared work, or cache coalescing, you cannot sum wall-clock latencies and call that CPU time saved.

`AverageReloadCost_i` must be estimated for that key group's workload. Average loader cost measured only on current misses can be skewed because hot keys rarely appear in the miss set, while observed misses skew toward cold keys. Use a baseline with caching disabled, controlled replay, or per-group loader cost sampling to estimate the counterfactual. If multiple lookups would have coalesced into one backend load, do not multiply every hit by an independent load and claim that as actual backend work avoided.

Use proper units:

- CPU milliseconds avoided.
- Database service time avoided.
- Remote bytes avoided.
- Backend request count avoided.
- Estimated monetary/API cost avoided.
- Request latency impact measured separately.

### Cache costs must also be counted

A cache introduces costs:

- Lookup/hashing/locking.
- Object allocation for keys/wrappers/metrics.
- Retained heap size.
- GC scanning and collection.
- Refresh/invalidation traffic.
- Serialization/copying.
- Synchronization across threads.
- Operational complexity and stale-data risk.

A benefit model:

\[
NetBenefit \approx AvoidedReloadCost
- CacheLookupCost
- MaintenanceCost
- MemoryPressureCost
\]

Freshness risks and consistency violations are typically correctness constraints and should not be arbitrarily turned into a small cost term to trade away.

Do not subtract bytes directly from milliseconds. If a composite score is desired, convert components into a defined business or resource cost unit.

## 13. Example Calculating Hit Rate and Reload Cost

Suppose over 15 minutes:

- 1,000,000 cache lookups.
- 820,000 hits.
- 180,000 misses.
- 150,000 loader invocations because some misses coalesced.
- Average loader service time is 12 ms.
- Cache lookup latency p95 is 0.2 ms.

Request hit rate:

\[
820{,}000 / 1{,}000{,}000 = 82\%
\]

Miss rate is 18%.

If 820,000 hits correspond to avoidable reloads averaging 12 ms, a simple model estimates 9,840 seconds of avoided backend service time. This figure is meaningful only if 12 ms is an additive service cost attributable to hit lookups; do not treat it as 9,840 seconds of cumulative user latency saved.

Check further:

- 150,000 loader invocations vs. 180,000 misses: what coalescing or admission behavior occurred?
- How many miss loads failed?
- How much loader CPU time was spent?
- How much database wait time occurred?
- How much did retained heap size grow?
- Did GC pause/CPU increase?
- Was cached data stale?
- Did p95/p99 request latency improve?

An 82% hit rate alone is insufficient to decide whether to keep the cache.

## 14. Comparing Two Caches with Different Hit Rates

Suppose:

| Metric | Cache A | Cache B |
|---|---:|---:|
| Request hit rate | 95% | 55% |
| Avg reload cost | 1 ms | 80 ms |
| Estimated heap | 500 MiB | 80 MiB |
| Lookup volume | 1 million | 200,000 |
| Freshness requirement | 5 minutes | 1 hour |

Cache A has a high hit rate, yet each miss is very cheap and it consumes lots of heap. Cache B has a lower hit rate, yet misses are much more expensive and its footprint is small.

To evaluate, calculate total backend work avoided in appropriate units, then compare against heap/GC cost, freshness, and SLOs. Cache B may be more worth keeping despite its lower hit rate. Cache A may need size reduction, dropping some keys, or replacement with a cheaper lookup.

## 15. Cache Stampedes and Reload Spikes

A cache stampede occurs when multiple requests simultaneously miss the same key or group of keys, causing multiple loaders to run concurrently.

Causes:

- Overlapping TTLs across many entries.
- Cache restart/cold start.
- A hot key expiring.
- Bulk invalidation.
- Slow backend lengthening loads.
- Multiple instances without shared caches.
- Simultaneous retries after an outage.

Consequences:

- Backend request spikes.
- DB/API connection pool exhaustion.
- Growing threads and queues.
- Heap growth from multiple temporary data copies.
- Rising request latency and error rates.

### Single-flight or request coalescing

For a given key, only one loader runs; other requests wait for the same result. This lowers backend load, though waiters still consume request state and can hold threads/queues.

Bound waiter counts and wait times. If a loader fails, avoid letting every waiter immediately retry independently and trigger a new storm.

### TTL jitter

Add jitter to expiration times so entries do not expire simultaneously:

~~~text
effective_ttl = base_ttl + random(-jitter, +jitter)
~~~

Choose jitter compatible with freshness requirements; never let TTL plus jitter exceed the maximum permitted stale age.

### Stale-while-revalidate

Some systems can return an old entry within a stale grace period while refreshing in the background. Use only if the business accepts stale data and has a clear age limit. For authorization, balances, or strictly consistent data, stale serving may be inappropriate.

## 16. Cache Warm-Up and Cold-Start Behavior

Caches typically start empty after a deploy or restart. During warm-up:

- Hit rate is low.
- Miss/load rates are high.
- The backend may face concentrated load.
- Heap grows rapidly as entries are admitted.
- GC and allocation rates can exceed steady state.

Do not use warm-up intervals to judge steady-state hit rates, yet do not ignore them either: cold starts are real production events.

Strategies:

- Preload only known high-value key subsets.
- Warm at a rate-limited pace.
- Spread warm-up load across instances.
- Bound loader concurrency.
- Retain old caches across deploys if architecture supports doing so safely.
- Avoid preloading the entire dataset if most of it is never accessed.

Measure time to reach target hit rate, peak backend load, and heap growth during warm-up.

## 17. Freshness and the Cost of Stale Hits

A cache hit is only valuable if the data still meets freshness requirements. A stale entry may still be counted as a hit by the cache library, yet from a business perspective it may be an incorrect result.

Track:

- Entry age on hit.
- Share of hits whose age exceeds soft TTL.
- Share of responses serving stale data.
- Invalidation propagation delay.
- Refresh successes/failures.
- Version mismatches.
- Maximum stale age.
- Fallbacks to origin.

### TTL and invalidation

TTL is a time bound; invalidation reacts to data changes. If a system needs near-instant updates, a long TTL alone may not suffice.

One model:

- Fresh TTL: entry is considered fresh.
- Stale grace: can be served temporarily if business rules permit.
- Hard expiration: must no longer be served; must reload or return an error.

Do not serve stale data indefinitely when loaders fail. Have clear policies per data type.

### Cache key correctness

A high hit rate does not prove the cache key is correct. If a key omits tenant, locale, permission scope, version, or important filters, the cache can return the wrong data.

Include every dimension affecting the result in the key or design proper partitioning. Test cross-tenant and authorization isolation; correctness always outweighs hit rate.

## 18. Measuring Memory Pressure and GC Cost

Caches retaining long-lived objects can increase the rate of objects surviving young GCs and getting promoted to old generation. A larger heap can force GC to scan more objects and increase pause times or concurrent GC CPU depending on the collector.

Track simultaneously:

- Heap used/committed/max.
- Old-generation occupancy.
- Live set after equivalent GCs.
- Allocation rate.
- Promotion rate.
- GC pause p95/p99.
- Concurrent GC CPU.
- Full GC count/time.
- Eviction and expiration rates.
- Estimated cache retained heap.

A faster cache hit that increases p99 GC pauses can worsen request p99.

### Heap headroom

Running caches near `Xmx` leaves little headroom for request bursts, deserialization, temporary buffers, and deployment warm-up. Reserve enough space for peak workloads and live-set fluctuations.

Do not set `maxWeight` based solely on an idle heap snapshot. Run load tests with production-like request concurrency, payloads, and GC behavior.

### Heap and off-heap

Caches may hold heap objects, direct buffers, or native resources. Heap metrics do not capture all native/off-heap memory. If values reference direct buffers, also track `BufferPoolMXBean`, process RSS, and container memory as appropriate.

Do not conclude "heap has free space" means the process has plenty of memory; native memory, thread stacks, metaspace, and socket buffers still consume the container limit.

## 19. Monitoring Caches with Caffeine Statistics

Caffeine can enable statistics via `recordStats()`:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.stats.CacheStats;

Cache<String, Profile> cache = Caffeine.newBuilder()
    .maximumSize(100_000)
    .recordStats()
    .build();

Profile profile = cache.get(key, this::loadProfile);

CacheStats stats = cache.stats();
long hits = stats.hitCount();
long misses = stats.missCount();
long loadSuccess = stats.loadSuccessCount();
long loadFailure = stats.loadFailureCount();
long totalLoadNanos = stats.totalLoadTime();
long evictions = stats.evictionCount();
double cumulativeHitRate = stats.hitRate();
double averageLoadPenaltyNanos = stats.averageLoadPenalty();
~~~

These APIs are Caffeine examples. `recordStats()` enables statistics collection; if not enabled, metrics may not be collected as expected.

Collecting statistics carries instrumentation overhead. Benchmark the overhead of enabling `recordStats()` under representative load, especially for caches with very high lookup rates; if overhead is significant, consider sampling or metrics at an appropriate application layer.

`CacheStats` is a cumulative snapshot. Use deltas between snapshots to calculate interval rates and interval load durations. `averageLoadPenalty` is the average load time in the library's nanosecond unit; verify the exact API version in use.

### Cumulative hit rate

`stats.hitRate()` reflects cumulative counters since cache creation. Do not use it instead of interval hit rate to detect recent shifts.

If no lookups have occurred, some APIs return a default hit rate value. Dashboards should check `requestCount` before displaying percentages.

### Eviction count is not a memory leak

Increasing evictions can be normal behavior when a cache reaches its limit. Examine eviction rate alongside post-eviction hit rate, load count, weight, and reload cost. If evictions are high and the same keys are reloaded repeatedly, the cache may be too small or admission/TTL settings unsuitable.

### Estimated size

Cache `estimatedSize()` is an estimate of entry count, not exact heap bytes. Use heap profiling or weight estimators to assess footprint.

## 20. Instrumentation for Custom Caches

If managing a custom cache, update counters at exact lookup decision points. Simple example:

~~~java
V value = map.get(key);

if (value != null) {
    hits.increment();
    return value;
}

misses.increment();
return loadAndMaybeStore(key);
~~~

This snippet only illustrates instrumentation; it does not handle null values, expiration, concurrent loads, or cache stampedes. If multiple threads miss the same key simultaneously, `loadAndMaybeStore` needs coalescing or proper atomic computation.

Do not increment the hit counter before verifying the entry is still valid. If TTL has expired or validation fails, that is a miss under policy.

### Counters and timers

At minimum:

- `lookup_total{result=hit|miss|bypass|negative_hit}`
- `loader_invocations_total{source}`
- `loader_failures_total{reason_class}`
- `loader_duration`
- `cache_entry_count`
- `cache_weight_estimate`
- `cache_evictions_total`
- `cache_expirations_total`
- `cache_invalidations_total`
- `cache_load_waiters`
- `cache_entry_age`
- `stale_served_total`

Metric names and labels must be stable. Never create series per raw key.

### Metrics should not slow down lookups

Counter increments are usually cheap, but dynamic metric labels, overly fine-grained histograms, or lock contention can increase lookup cost. Benchmark with instrumentation enabled and disabled to measure overhead.

## 21. Dashboards Combining Hit Rate, Heap, and Reload Cost

A good dashboard does not lump everything into one gauge. Group along three axes:

**Lookup efficiency**

- Interval request hit rate
- Byte hit ratio
- Weighted hit rate
- Hit/miss by cache and workload
- Bypasses and negative hits

**Memory cost**

- Estimated cache weight
- Entry count and entry age
- Heap used/live set/old generation
- Allocation and GC pauses
- Eviction/expiration/churn

**Reload cost**

- Loader invocations and failures
- Load latency p50/p95/p99
- Backend CPU/service time
- DB/API wait and bytes loaded
- Coalesced waiters and stampedes

Annotate deploys, cache clears, TTL/config changes, and backend incidents. If hit rate drops at the same time as a deploy, it may be a cold start. If hit rate is steady while loader latency climbs, the backend or key distribution may have shifted.

## 22. Choosing Cache Size Experimentally

A process:

1. Measure a baseline with the cache disabled or at a small size.
2. Record request volume, latency, backend work, heap live set, and GC.
3. Enable the cache with a small size/weight and suitable TTL.
4. Warm up with a representative workload.
5. Measure interval hit rate, weighted hit rate, and reload work avoided.
6. Increase size in increments.
7. Record estimated retained heap and GC cost after each step.
8. Monitor eviction, churn, and stale rate.
9. Stop increasing when reload gains diminish or memory/GC cost spikes.
10. Pick a size with headroom below saturation and validate under peak traffic.

The curve typically shows diminishing returns: initial size increases boost hit rate significantly, while later increases mostly retain rare keys.

~~~mermaid
flowchart TD
    A[Choose candidate cache size] --> B[Run representative workload]
    B --> C[Measure hit value, heap and reload cost]
    C --> D{Net benefit improves safely?}
    D -- Yes --> E[Increase size one step]
    E --> B
    D -- No --> F[Keep previous safe size]
    F --> G[Validate peak traffic and freshness]
~~~

Do not use maximum hit rate as the stopping criterion. Stop when marginal benefit falls below memory, GC, freshness, and operational costs.

## 23. Benchmarks Must Represent Real Workloads

A benchmark using only uniform random keys may not reflect production. Caches usually exhibit locality and skew:

- Zipf-like distribution: a few keys are accessed very frequently.
- Sequential scan: many keys are accessed only once.
- Bursty hot key: one key experiences a sudden traffic spike.
- Tenant skew: one tenant drives most of the traffic.
- Mixed value sizes: small and large entries interleaved.
- High cardinality: continuous stream of new keys.
- Cold start: empty cache after restart.
- Expiration wave: many entries expiring close together.
- Backend degradation: slow or failing loaders.

Benchmarks should reproduce key distribution, value sizes, concurrency, TTL, invalidation, and request rates close to production.

### Warm and cold runs

Measure separately:

- Cold start: empty cache.
- Warm-up: cache accumulating its working set.
- Steady state: stabilized hit/miss.
- Post-invalidation: data cleared or version changed.
- Recovery: backend recovering after an outage.

### A/B and canary

Compare instances with and without cache, or two cache configs under equivalent traffic windows. Control for differences in node size, JVM flags, traffic mix, and backend load.

Do not conclude from a single short run. Repeat runs to reduce noise and confirm p95/p99.

## 24. Example: Deciding to Shrink Cache Size

Suppose the current cache has:

- Weight budget: 512 MiB.
- Request hit rate: 94%.
- Weighted hit rate: 91%.
- Old-gen live set increased by 400 MiB compared to cache disabled.
- GC CPU increased by 7 percentage points.
- p99 request latency improved by 4 ms.
- Low eviction rate.
- Half of the entries are hit only once.

Analysis:

1. Check retained heap to confirm the 400 MiB is actually held by the cache.
2. Group entries by frequency and reload cost.
3. Check whether the hit-once group is cheap to reload.
4. Test an admission policy against scan pollution.
5. Step down the budget and measure weighted hit rate.
6. Retain hot or expensive-to-reload keys.
7. Verify freshness and p99 under peak load.

If shrinking to 256 MiB lowers weighted hit rate by only 1 point while GC CPU drops and p99 still meets SLO, the smaller configuration may be more efficient. This is an illustrative example; actual decisions must rely on measurements.

## 25. When Cache Hit Rate Is High Yet the System Is Still Slow

Several possibilities:

- Cache lookups suffer lock contention.
- Key hashing/normalization burns CPU.
- Value deserialization/copying after a hit remains expensive.
- Hits return large objects causing downstream allocation.
- GC scans many cached objects.
- A hot key creates contention.
- Response serialization still burns CPU.
- Network/client responses are slow at a later stage.
- Cache hits return stale data requiring revalidation.
- The cache sits in a remote tier so hits still incur network round trips.

Measure lookup latency separately; do not assume cache hits are always fast. Break down end-to-end request spans to see whether time goes into the cache, loader, or later steps.

## 26. When Heap Is High Yet Hit Rate Is Low

Causes:

- Cache size is too large relative to the working set, or mismatched.
- Key cardinality is too high.
- TTL is too long.
- Admission policy caches single-use keys.
- Values retain large object graphs.
- Entries expired, but cleanup has not yet run.
- Cache fails to invalidate/evict properly.
- An external reference outside the cache still holds values.
- Cache holds multiple copies of the same data.
- Cache key normalization generates many nearly identical keys.

Investigate via entry count, weight, heap dominators, key distribution, and eviction/expiration. Do not merely lower `Xmx` or force GC; find the root references retaining objects.

## 27. Distinguishing Cache Retention from a Memory Leak

A cache retaining objects for a long time may be expected behavior. It becomes a problem when:

- Entries are unbounded or policies fail to apply.
- New keys grow without bound.
- TTL/eviction does not clean entries as expected.
- Listeners, scheduled tasks, or closures retain values after eviction.
- Old cache references are not replaced on config reload.
- Old ClassLoaders or application contexts remain held by the cache.
- A request-local cache accidentally becomes static/global.

Compare heap dumps across multiple points in time. If cache retained size grows with cardinality without plateauing, inspect budgets/admission. If cache entry count drops yet objects remain alive, search for references outside the cache.

### Eviction does not mean objects are GC'd immediately

Once the cache drops its reference, objects only become GC-eligible if no other strong references remain. Nor does GC run immediately upon eviction. Heap used may not drop even after cache size decreases.

Track entry count/weight alongside live set after equivalent GCs; those two metrics answer different questions.

## 28. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Looking only at request hit rate | Ignores the value of individual misses | Measure byte and reload-cost-weighted hits |
| Using cumulative counters for short-term alerts | Masks recent degradation | Compute windowed deltas |
| Counting bypasses as misses | Distorts the denominator | Report bypasses separately |
| Treating negative hits like positive hits | Misses differing freshness rules | Separate result categories |
| Using entry count as heap size | Underestimates or misestimates | Heap profiles and retained size |
| Summing retained size across multiple roots | Double-counts object graphs | Analyze dominators/shared references |
| Setting `maxWeight` equal to actual heap | Exceeds budget due to overhead | Leave headroom and verify |
| Raising TTL just to boost hit rate | Serves stale data | Freshness SLOs and invalidation |
| Increasing cache size without measuring reload cost | Retains low-value keys | Measure marginal benefit |
| Mistaking eviction for a leak | Misdiagnosis | Correlate size, loads, and churn |
| Ignoring warm-up | Backend spikes on deploy | Measure cold starts separately |
| Not coalescing concurrent misses | Cache stampede | Single-flight and bounded waiters |
| Using raw keys as metric labels | Cardinality explosion | Stable key/operation groups |
| Measuring only average load latency | Misses the tail | Track p50/p95/p99 |
| Using heap metrics to judge total memory | Misses native/off-heap | Track RSS, direct buffers, and container |
| Assuming a hit means valid data | Wrong cache key or stale data | Test isolation, versioning, and freshness |

## 29. Operational Runbook When a Cache Shows Anomalies

When hit rate drops or heap rises:

1. Identify cache name, time window, and request volume.
2. Check counter resets, bypasses, and negative hits.
3. Compare interval hit rate against steady-state baseline.
4. Inspect miss reasons, load invocations, and coalesced waiters.
5. Check TTL, invalidation, deploys, and cache warm-up.
6. Inspect entry count, estimated weight, and eviction/expiration.
7. Correlate heap used, live set, old-gen, and GC.
8. Use heap dumps/JFR if retained graphs or allocations are unclear.
9. Measure reload duration, backend CPU, DB/API waits, and bytes.
10. Check freshness/stale serving and cache key correctness.
11. Test adjusting budgets or admission policies on a canary.
12. Verify request p95/p99, backend load, and memory headroom after changes.

If the backend is overloaded by a stampede, lower loader concurrency, enable coalescing, and apply backoff; never flush caches en masse as that can worsen the situation.

## 30. Cache Evaluation Checklist

- [ ] Hit, miss, bypass, negative hit, and load failure are separately defined.
- [ ] Hit rate is calculated via interval deltas.
- [ ] Request counts are present to detect tiny samples or zero traffic.
- [ ] Byte hit ratio is tracked if value sizes vary significantly.
- [ ] Weighted hit rate or reload work avoided is tracked.
- [ ] Loader invocations are separated from lookup misses.
- [ ] Load latency includes p50/p95/p99.
- [ ] Backend CPU/service time, waits, and bytes loaded are tracked.
- [ ] Entry count and weight estimates are tracked.
- [ ] Retained heap size is verified via profiles/dumps when needed.
- [ ] Heap live set, old-gen, allocation, and GC metrics are tracked.
- [ ] Cache budget includes headroom for requests and non-cache objects.
- [ ] TTL, invalidation, and stale-serving policies are explicit.
- [ ] Eviction/admission policies match the workload.
- [ ] Coalescing or hot-key stampede protection is in place.
- [ ] Metrics avoid raw keys or high-cardinality labels.
- [ ] Benchmarks cover cold, warm, steady, burst, scan, and expiration scenarios.
- [ ] Canary/A-B testing precedes major size/TTL changes.
- [ ] Decisions rely on reload cost avoided vs. memory/GC cost.
- [ ] Cache keys enforce tenant, version, and permission isolation.

## Conclusion

Hit rate tells you how many lookups a cache serves, but does not fully capture how much work the cache saves. Measure byte hit ratio and reload-cost-weighted hit rate as well to distinguish cheap hits from hits avoiding expensive queries or computations.

Heap footprint must be evaluated by retained object graphs, metadata, and GC impact. Entry count or `maximumWeight` are estimates; use JMX, JFR, and heap dumps to verify when needed. Simultaneously measure loader invocations, load duration, backend waits, CPU, and bytes to understand the true cost of misses.

A good cache delivers net benefit within established memory budgets and freshness requirements. Choose size, TTL, admission, and refresh based on representative workloads; measure cold start, steady state, and peak traffic separately. When request hit rate, weighted benefit, retained heap, GC, and reload cost are viewed together, caches can reduce backend load without silently exhausting heap or lengthening response times.
