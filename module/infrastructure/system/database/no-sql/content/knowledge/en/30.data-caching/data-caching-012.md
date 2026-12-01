# Hit Ratio, Latency, and the Danger of Optimizing a Single Metric

In a **Database No SQL** system, caching reduces reads to the data source, lowers response latency, and absorbs repeated queries. A dashboard often displays **cache hit ratio = 95%** and treats it as a sign of success. However, a high hit ratio **does not by itself prove** that the API is fast, data is fresh enough, the system handles load well, or costs are lower. The 5% of missed requests may cluster onto the slowest queries; a cache returning wrong data still counts as a hit; and increasing TTL to boost the hit ratio can break business correctness.

This lesson belongs to the **Data Caching** chapter of **Database No SQL**. We will measure hit ratio with the right denominator, connect hit rate to **mean, p95/p99 latency, and origin request rate**, analyze multi-tier caches, compare hit gains against miss costs, manage TTL/invalidation, and examine the risks of optimizing a single number while neglecting other SLOs.

A typical scenario:

~~~text
Cache hit ratio:    97%
API p50 latency:     8 ms
API p99 latency:   800 ms
Origin NoSQL CPU:    95%
Support tickets: many users see expired prices
~~~

Looking solely at the hit ratio, the team might celebrate. Looking at user experience and correctness, this can be a serious incident to resolve.

**Core message:** Evaluate caching with a **balanced scorecard of metrics**: hits/misses, percentile latency, data freshness and consistency, origin load, memory/evictions, error rate, cost, and failure behavior.

## 1. Where Does the Cache Sit in a NoSQL System?

A familiar cache-aside flow:

~~~mermaid
flowchart LR
    Client["Client"] --> Java["Java API"]
    Java --> Cache["Redis / Caffeine Cache"]
    Cache -->|"Hit"| Java
    Java -->|"Miss"| Source["Authoritative NoSQL"]
    Source --> Java
    Java -->|"Populate"| Cache
~~~

Layers may include:

- **L1 local cache:** in-JVM memory, such as Caffeine.
- **L2 distributed cache:** Redis or a caching service shared across multiple API instances.
- **Database internal cache:** page cache, block cache, index cache, or query cache if supported by the engine.
- **CDN/HTTP cache:** for responses or content closer to users.
- **Read model/materialized view:** data maintained from events, which may not be a pure TTL-based cache.

When talking about a "cache hit," first ask **a hit at which layer** and **for which request type**. A NoSQL DB's internal block-cache hit ratio is not the same as the API's Redis cache hit ratio.

## 2. The Cache Does Not Replace the Authoritative Data Source

A cache can be wiped and rebuilt from the source, unless the architecture intentionally designates the cache as an authoritative write component under a separate contract.

Distinguish clearly:

| Component | What does it typically store? | Is it itself the authoritative decision source? |
|---|---|---|
| NoSQL source collection/table | Original business data | Yes, if designated as owner |
| Redis cache | Copy of recent values | Usually no |
| Caffeine local cache | Copy inside the Java process | Usually no |
| Search read model | Projection for fast querying | Not by itself the source for business confirmation |
| Database page cache | Data/index pages in RAM | Does not replace storage durability |
| Materialized aggregate | Recomputed data | Governed by projection contract and watermarks |

For example, `ProductCard.available=true` in cache can serve catalog display. Yet when a customer orders the last unit, the API still needs an **atomic conditional update** on the Inventory source to avoid overselling.

## 3. What Is a Cache Hit?

A **Hit** is a cache lookup meeting the existence/validity criteria defined by the measured layer, allowing the cached data to be used per policy.

A **Miss** is a cache lookup that fails to provide the desired result, such as a missing or expired key.

Trickier edge cases exist:

- A value exists but is marked stale.
- A value does not exist, yet a **negative cache marker** is present.
- Cache timeout or network error.
- Lookup returns null because the entity genuinely does not exist in the domain.
- A value exists, but its version is older than required.
- Cache lookup was intentionally bypassed.
- One request needs multiple keys: some hit, some miss.

Therefore, you must state **your counting definition**. Never take one ratio from a caching library and generalize it across every tier of the system.

## 4. Request Hit Ratio Formulas

For eligible recorded lookups:

\[
H=\frac{N_{\text{hit}}}{N_{\text{hit}}+N_{\text{miss}}}
\]

And:

\[
M=\frac{N_{\text{miss}}}{N_{\text{hit}}+N_{\text{miss}}}=1-H
\]

Five-minute example:

~~~text
Cache lookups = 100,000
Hits           = 92,000
Misses         =  8,000

Hit ratio  = 92,000 / 100,000 = 92%
Miss ratio = 8,000 / 100,000  =  8%
~~~

These formulas are valid relative to **the defined denominator**. If the system excludes cache bypasses, timeouts, stale responses, or batch requests from the calculation, that percentage has a narrower scope and must not be advertised as the share of all HTTP requests served by the cache.

## 5. There Are Multiple Different Denominators

| Metric | Denominator | What does it measure? |
|---|---|---|
| Cache lookup hit ratio | Number of cache GET/lookup calls | Serving effectiveness of a single cache tier |
| HTTP request cache hit ratio | Number of eligible HTTP requests | Share of requests satisfied per cache policy |
| Object/key hit ratio | Number of object accesses | Popularity of cached keys |
| Byte hit ratio | Total bytes requested | Share of bandwidth served from cache |
| Origin offload ratio | Origin reads avoided / origin reads needed without cache | Reduction in source load |
| Fresh/valid hit ratio | Hits meeting freshness / eligible lookups | Quality of cached content |
| Transactional correctness rate | Operations preserving invariants / total operations | Correctness dimension, never inferred from hit ratio |

A multi-tier cache may count a single HTTP request as **one L1 miss and one L2 hit**. Simply summing hits and misses across both tiers without redefining the denominator yields misleading numbers.

## 6. Key Hit Ratio Differs from Byte Hit Ratio

Suppose 100 requests arrive:

- 90 requests read 1 KiB objects, all cache hits.
- 10 requests read 10 MiB objects, all cache misses.

**Request hit ratio:**

\[
H_{\text{request}}=90/100=90\%
\]

**Byte hit ratio by requested bytes:**

\[
H_{\text{byte}}=\frac{90\cdot 1\text{ KiB}}
{90\cdot 1\text{ KiB}+10\cdot 10\text{ MiB}}
\]

The resulting byte hit ratio is tiny because nearly all bytes sit in the misses. If the goal is reducing network egress or origin bandwidth, a 90% request hit rate can be severely misleading.

Conversely, caching a few huge objects can yield a high byte hit rate while most frequent requests still miss.

## 7. Origin-Cost-Weighted Ratio

Not every miss costs the same:

~~~text
Lookup Product title miss -> MongoDB point lookup 4 ms
Lookup Recommendation miss -> 5 collections / 300 ms
Lookup Report miss -> aggregate 2 seconds
~~~

A system may track:

\[
\text{Estimated origin work avoided}
=\sum_i N_{\text{hit},i}C_{\text{origin},i}
\]

where \(C_{\text{origin},i}\) is the estimated cost if request group i were not served by the cache.

This weight should be **measured/estimated via benchmarks or tracing**, not assigned arbitrarily across all keys. A cache with an 80% hit ratio can still outperform one at 95% if it caches the most expensive origin queries.

## 8. A Hit Does Not Equal Correct Data

An expired product price can still be returned from the cache:

~~~text
Source: current price = 120,000
Cache:  old price     = 100,000
Lookup: cache HIT
```

Cache metrics count this as a hit because the key held a value. Business logic must view it as a **stale hit** or **invalid hit**.

Separate:

- **Physical hit:** cache holds a value.
- **Contract-valid hit:** value satisfies TTL, version, authorization, and freshness policy.
- **Business-correct response:** data used in critical actions satisfies invariants at the required moment.

Never boost hit ratio by skipping version, tenant, or TTL checks and calling it an optimization.

## 9. Defining Valid-Hit Ratio

A complementary metric:

\[
H_{\text{valid}}=
\frac{N_{\text{hits meeting freshness/authorization contract}}}
{N_{\text{eligible lookups}}}
\]

If you cannot verify staleness on every single request, measure it through:

- Sampling comparisons against the source.
- Source versions/ETags.
- Event-to-cache propagation lag.
- Last update watermarks.
- Audits on APIs with strict requirements.

Never treat `cacheHit=true` as proof that `isFresh=true` unless a verification mechanism backs it.

## 10. Where Is Hit Ratio Recorded?

Metric sources:

- Cache libraries (e.g., Caffeine) counting lookup hits/misses.
- Redis server stats reporting instance-wide keyspace hits/misses.
- Application metrics tracking cacheable requests and response paths.
- Proxy/CDN response headers and telemetry.
- NoSQL engine internal cache stats.
- Distributed traces following a request across multiple tiers.

Each source has **different scopes, rules, and collection lag**. Redis `keyspace_hits` is not automatically the hit ratio of `/orders/{id}`, because one instance may serve multiple apps, key types, and non-GET commands.

## 11. Cache Hit Ratio Over a Time Window

Cache counters are typically cumulative. Dashboards must compute **windowed deltas/rates**:

~~~text
At 10:00: hits=1,000,000; misses=100,000
At 10:05: hits=1,050,000; misses=110,000

Hits during 5 min   = 50,000
Misses during 5 min = 10,000
Window hit ratio    = 50,000 / 60,000 = 83.33%
~~~

Never compute \(1{,}050{,}000/(1{,}050{,}000+110{,}000)\) and call it the hit ratio of the last five minutes.

Server restarts/counter resets, scrape gaps, and low sample counts must be handled in metric queries.

## 12. Low-Traffic Hit Ratios Can Be Noisy

If an instance has:

~~~text
Hits=9
Misses=1
Hit ratio=90%
~~~

just one new miss drops the ratio to 81.8%. When dashboards alert every minute, low-traffic services trigger false alarms.

Monitor alongside:

- Total lookup count.
- Ratios gated by a minimum traffic threshold.
- Windows long enough for statistical conclusions.
- Breakdowns per service/operation.
- Error counts and latency in parallel.

A small sample does not carry the same statistical weight as millions of lookups.

## 13. Hit and Miss Latency

An idealized average breakdown:

\[
E[L]\approx H\cdot E[L_{\text{hit}}]
+(1-H)\cdot E[L_{\text{miss}}]
\]

Here `L_hit` and `L_miss` must both represent **end-to-end latency for equivalent requests**, grouped by hit/miss outcome. If `L_hit` is just Redis RTT while `L_miss` is full HTTP end-to-end latency, adding them is meaningless.

Example:

~~~text
Hit ratio = 95%
Average hit-path latency = 2 ms
Average miss-path latency = 200 ms
```

When groups are defined consistently:

\[
E[L]\approx 0.95\cdot2+0.05\cdot200=11.9\text{ ms}
\]

Even with 95% hits, the 5% misses dominate overall processing time.

## 14. Account for the Entire Miss Path

A cache-aside miss path can include:

~~~text
Parse/auth/routing
    ↓
Cache GET / timeout
    ↓
Database connection selection
    ↓
NoSQL query + index/IO
    ↓
Deserialize/transform
    ↓
Cache SET/serialization
    ↓
HTTP response
```

Therefore:

\[
L_{\text{miss path}}
=L_{\text{common}}
+L_{\text{cache lookup}}
+L_{\text{origin}}
+L_{\text{populate}}
+L_{\text{other}}
\]

This is a **logical decomposition**; do not assume all steps are strictly sequential or independent (async write-back might stay off the critical path).

If a cache GET takes a 100 ms timeout before falling back to origin, the cache can actually **increase** miss latency compared to calling the origin directly.

## 15. Raising Hit Ratio Does Not Guarantee Lower Latency

Consider two options:

| | Option A | Option B |
|---|---:|---:|
| Hit ratio | 90% | 96% |
| Average hit latency | 1 ms | 12 ms |
| Average miss latency | 80 ms | 80 ms |
| Estimated avg latency | 8.9 ms | 14.72 ms |

Calculation:

\[
E[L_A]=0.90\cdot1+0.10\cdot80=8.9
\]

\[
E[L_B]=0.96\cdot12+0.04\cdot80=14.72
\]

**Option B has a higher hit ratio yet slower average latency**, for instance because the remote cache is physically distant, serialization is heavy, or an extra network hop was added.

Cache tuning must evaluate **the cost of a hit**, not just the hit ratio.

## 16. What Are p50, p95, and p99?

A percentile such as p99 is the threshold that **roughly 99% of observations** do not exceed, according to how the histogram/quantile is computed from the dataset. It is not the average of the fastest 99% of requests.

Example of 100 requests sorted by latency:

~~~text
90 requests:  5 ms
9 requests:  40 ms
1 request:   900 ms
```

p50 may sit near 5 ms, while the tail is heavily influenced by the 900 ms request. The exact p99 value depends on the estimator definition and histogram interpolation/bucketing.

When users are sensitive to tail spikes, averages and p50 alone are insufficient.

## 17. Why Misses Easily Dominate p99

If 95% of requests hit and 5% miss, in a clean separated model where every miss is slower than every hit, **the slowest 5%** all fall inside the miss group.

Thus:

- p50 usually sits inside hits.
- p95 may sit near the hit/miss boundary.
- p99 likely sits deep inside the miss distribution.

Never compute:

~~~text
p99(total) = 0.95 * p99(hit) + 0.05 * p99(miss)
```

**Quantiles are not linear like expectations.** Observations/histograms must be merged properly. The hit percentage can look great while API p99 still breaches SLO.

## 18. Mixture Quantiles Are Non-Trivial

Consider:

~~~text
Cache hit path: roughly 3 ms
Cache miss path: roughly 400 ms
Hit fraction: 99.5%
```

If hit and miss distributions are nearly disjoint, overall p99 may still lie in the hit cluster, even though 0.5% of requests wait 400 ms. That does not make the slow 0.5% disappear; monitor **p99.9 or the percentage exceeding the latency threshold** if business risk demands it.

Conversely, if the miss fraction rises to 2%, p99 can jump dramatically even though the hit ratio only slipped from 99.5% to 98%. That is the **tail latency cliff** effect.

## 19. SLOs Must Reflect Real User Experience

Example SLO for an endpoint:

~~~text
99% GET /catalog/product requests
complete within 150 ms
over a rolling 28-day window
```

Never replace this SLO with:

~~~text
Redis hit ratio >= 98%
```

Hit ratio is a **mechanism metric**, whereas latency SLO is the **user-perceived outcome**. A 98% hit cache can still violate thresholds if the hit path is slow or missed requests are extremely costly.

Use hit ratio as an early warning signal, never as a substitute for latency/error/freshness SLOs.

## 20. Hit Ratio and Origin Offload

A major goal of caching is reducing load on the NoSQL source.

Suppose:

~~~text
Request rate = 20,000 per second
Cache hit ratio = 95%
```

In a model where each eligible request triggers at most one origin read on a miss:

\[
R_{\text{origin}}\approx 20{,}000\cdot(1-0.95)=1{,}000/s
\]

If the hit ratio drops to 90%:

\[
R_{\text{origin}}\approx20{,}000\cdot0.10=2{,}000/s
\]

**The hit ratio dropped by only 5 percentage points, yet the origin read rate doubled.**

Still, this formula holds only under the assumed workload and cache logic. A miss can spawn multiple origin queries, be coalesced, require background refreshes, or pass through multiple cache tiers.

## 21. Miss Amplification

One miss does not always trigger just one query:

~~~text
Miss ProductCard:
  1 query Catalog
  1 query Pricing
  1 query Inventory
  1 query Review aggregate
  1 query Seller
```

With 2,000 misses/s where each miss triggers five origin queries:

\[
R_{\text{queries}}\approx 10{,}000/s
\]

instead of 2,000/s.

Measure:

- Origin queries per cache miss.
- Total source read QPS.
- Read capacity/IO consumed.
- Query latency per operation.
- Duplicate concurrent loads on the same key.
- Retry counts when the origin slows down.

A high hit ratio does not guarantee low origin load when miss amplification is high.

## 22. L1 and L2: Conditional Hit Ratio

A Java service has:

~~~text
L1: Caffeine local memory
L2: Redis shared cache
Source: MongoDB
```

Suppose:

- 60% of requests hit L1.
- Out of **the 40% of requests missing L1**, 80% hit L2.

Total fraction served by caches:

\[
H_{\text{total}}=H_{L1}+(1-H_{L1})H_{L2\mid missL1}
\]

\[
=0.60+0.40\cdot0.80=0.92=92\%
\]

Fraction reaching the origin:

\[
P(\text{origin})=(1-H_{L1})(1-H_{L2\mid missL1})
=0.40\cdot0.20=8\%
\]

**The 80% L2 hit rate here is a conditional rate**, not 80% of all HTTP requests. Never add 60% + 80% = 140%.

## 23. L1 Caches Create Per-Process Challenges

Each API instance maintains its own cache:

~~~text
API Pod A -> L1 Caffeine A
API Pod B -> L1 Caffeine B
API Pod C -> L1 Caffeine C
All -> Redis L2 -> NoSQL source
```

Advantages:

- L1 hits are ultra-fast with zero network hops.
- Reduces load on L2.
- Great for small, heavily read hot keys.

Risks:

- Three pods can hold three different versions.
- Rolling deploys cause uneven warm-up.
- Scale-outs introduce cold caches on new pods.
- Invalidations must reach all pods if freshness matters.
- Hit rate measured per pod can vary widely.
- Total RAM equals pod count multiplied by the local cache budget.

Never generalize a 99% hit rate on one warm pod to the entire service.

## 24. Memory Hits and Disk Hits Also Differ

A database or cache engine can involve:

- RAM access.
- SSD tier/cache.
- Object storage/read-through.
- Backend NoSQL source.

If disk-tier caches count as hits, latency can differ from RAM by orders of magnitude. When evaluating performance, separate **hit paths** by storage tier or at least measure their latencies individually—never assume every hit costs 1 ms.

## 25. Workload Shape Drives Hit Ratio

Caching typically relies on **temporal locality** and **key popularity**.

For example:

- 1% popular keys receive 90% of reads.
- Remaining 99% keys receive only 10% of reads.

A small cache holding hot keys can produce a very high hit ratio, even though most **unique keys** are never cached. That is normal; hit ratio measures **accesses**, not the percentage of total dataset stored.

If the workload shifts from reading hot keys to sequentially scanning millions of keys, the hit ratio can plummet even with unchanged cache size.

## 26. Scan Pollution

A reporting job sequentially reading millions of rarely accessed keys can load cold entries and evict hot entries from the cache.

~~~text
Before report:
  cache holds hot Product keys
  hit ratio high

Report scans 5 million rare keys:
  many misses, many inserts
  hot Product keys evicted

After report:
  user traffic begins to miss
```

Possible mitigations:

- Bypass the cache for scans.
- Smart cache admission policies.
- Dedicated caching for analytics.
- Separate TTL/size policies per operation.
- Cache only objects with sufficient reuse.
- Measure hit ratio per workload class.

A cache should not necessarily store **every piece of data that was just read**.

## 27. LRU and LFU Optimize Different Signals

**LRU** favors recently used entries. **LFU** favors frequently used entries; modern variants blend frequency estimation, admission filtering, and recency.

Trade-offs:

- LRU is vulnerable to scan pollution.
- LFU can cling to keys that used to be hot but no longer are.
- Windowed policies adapt better to workload shifts.
- TTLs and memory bounds remain necessary.
- Key size/weight alters effective item capacity.

Never declare LFU universally superior to LRU or vice versa. Test against real workloads and inspect p99, evictions, freshness, and origin load—not just hit rate.

## 28. Cache Admission Matters as Much as Eviction

**Eviction** decides what to remove when space is needed. **Admission** decides whether a new miss deserves entry into the cache.

A 20 MiB object read only once is rarely worth evicting thousands of small hot objects. Populating every miss unconditionally wastes RAM and bandwidth.

Optimizing admission based on frequency, size, or origin cost may reduce raw hit counts slightly while **sharply lowering origin cost and tail latency**.

## 29. Object Size and Memory Efficiency

A 2 GiB cache memory budget cannot hold 2 GiB of raw payload bytes:

- Key overhead.
- Entry metadata.
- JVM object headers or Redis allocator overhead.
- Serialization structures.
- Fragmentation.
- TTL/index bookkeeping.
- Replication buffers, client buffers, operational headroom.

Measure **resident memory, allocator fragmentation, key counts, eviction rates**, and payload distributions. Pushing max cache size right up to RAM limits risks OOMs or eviction storms.

## 30. How TTL Affects Hit Ratio and Freshness

TTL (time-to-live) bounds how long an entry may be used per policy.

~~~text
Short TTL:
  + fresher via expiration
  - more misses/refreshes

Long TTL:
  + higher hit potential
  - wider stale window if invalidation is missing
  + may retain rarely used objects too long
```

Raising TTL from 5 minutes to 24 hours just to hit 99% can be wrong if prices, permissions, or stock change intraday.

Pick TTLs based on **mutation rate, staleness impact, and invalidation capability**, not a single target hit percentage.

## 31. Expire-After-Write vs. Expire-After-Access

Two common expiration modes:

- **Expire after write:** entry expires a fixed interval after creation/update.
- **Expire after access:** entry lifetime resets whenever accessed.

Expire-after-access can keep a hot key alive indefinitely as long as reads continue, even if **the source changed**. Thus, it does not enforce tight freshness on mutable data without invalidation or refresh policies.

Caffeine supports mixed expiration policies when configured appropriately; do not treat every TTL option as having identical semantics.

## 32. Stale-While-Revalidate

A technique:

~~~text
Request arrives
  cache value within fresh window -> return
  stale but within allowed stale window -> optionally return stale
                                       -> schedule refresh
  too old -> synchronous reload / fail per contract
```

Advantages:

- Smooths out latency spikes when entries expire.
- Absorbs brief origin slowdowns or outages.
- Lets users keep reading non-critical content.

Drawbacks:

- Responses are **intentionally stale** for a window.
- Must explicitly specify which endpoints/fields permit staleness.
- Background refresh workers can fail.
- Never serve stale authorization or payment data where business rules forbid it.

Hit metrics should separate **fresh hits** from **stale-served hits**; merging them makes dashboards look prettier as the stale window widens while freshness degrades.

## 33. Stale-If-Error

When the NoSQL source fails, a system may fall back to cached copies for content like product descriptions. This is a conditional **availability vs. freshness** trade-off.

A guide table:

| Data type | Can stale-if-error be used? |
|---|---|
| Public articles | Usually yes, per policy |
| Product recommendations | Yes, if UI tolerates lag |
| Reference catalog prices | Depends on contract; checkout must verify |
| Inventory checked for order confirmation | No, if it risks overselling |
| Access permission status | No, if immediate revocation is required |
| Wallet balance for spending | Never rely on stale cache as authority |

Track `stale_served_total` and `origin_errors_total` separately. Never record stale responses as unconditional successes for every business SLO.

## 34. Cache Invalidation Is More Complex Than TTL

A source update flow:

~~~text
t0 Catalog updates Product v42 -> v43
t1 Outbox/CDC emits ProductChanged(v43)
t2 Consumer invalidates/refreshes Redis
t3 Each Java L1 instance evicts v42
```

Failures can happen at any link:

- Events lost or redelivered.
- An L1 instance misses the invalidation.
- A consumer writes an older version after a newer one.
- Redis times out during delete.
- Cache warm-up loads from a lagging follower.
- Mismatched ID/generation or tenant key.
- Pipeline backlog.

**Optimizing hit ratio by disabling invalidation** is counterproductive if the cache ends up serving incorrect data.

## 35. Update Cache Before or After Database Commit?

A broken write path:

~~~text
Update Redis cache to new value
Attempt database commit
Database transaction aborts
```

Here the cache ends up holding a value **never committed in the source**.

A common pattern:

~~~text
Commit authoritative source first
Record outbox event atomically if needed
After commit: invalidate or rebuild cache
```

Yet races still arise when a cache-aside reader is concurrently loading older data. You still need TTLs, version guards, sequence/generation numbers, or a suitable protocol; never assume "DB first, cache second" eliminates all races.

## 36. Cache-Aside Race After a Miss

Timeline:

~~~text
t0 Reader A cache miss
t1 A reads Source v10, pauses
t2 Writer updates Source v11
t3 Writer invalidates Cache
t4 A resumes and SET Cache v10
```

The cache now holds the stale version **after invalidation completed**. With delete-on-write and a long TTL, staleness can persist for a long time.

Options:

- Embed `sourceVersion` in cache entries and enforce version guards on write.
- Read source with stronger consistency and revalidate.
- Single-flight / coordinated loaders.
- Bounding stale exposure with shorter TTLs.
- Event-driven repair and periodic reconciliation.
- Change-log offsets or generation tokens.

No single approach comes without trade-offs; choose according to business consistency needs.

## 37. Version Guards to Block Cache Downgrades

A rule:

~~~text
Incoming (generation=1, version=11)
Current  (generation=1, version=12)
-> reject incoming, do not overwrite current

Incoming (generation=1, version=13)
Current  (generation=1, version=12)
-> accept if authorization and schema valid
```

Versions must monotonically advance at the authoritative source—never derive them from local JVM timestamps. A Redis Lua script/CAS or a single-writer component can enforce the guard atomically; separate `GET` then `SET` commands remain racy.

If IDs are ever reused, include a **generation/epoch** so a late v12 event from a deleted entity cannot overwrite v1 of a new entity.

## 38. Negative Caching

A lookup that finds no entity can also be cached:

~~~text
GET Product nonexistent
Source returns NOT_FOUND
Cache stores sentinel NOT_FOUND for 30 seconds
```

Benefits:

- Eliminates repeated misses for non-existent keys.
- Protects the database from ID-probing traffic.
- Shields the source from frequent lookups for absent keys.

Risks:

- Newly created entities are temporarily hidden by an existing sentinel.
- Conflating `NOT_FOUND` with timeouts or permission denied errors.
- Confusing dashboard semantics between negative hits and positive hits.
- Key-space enumeration attacks bloating memory with negative entries.

Negative caches require bounded TTLs and strict key/admission limits. **Never cache 500/timeout errors as NOT_FOUND**.

## 39. How Should Negative Hits Be Counted?

A negative cache marker **prevents an origin query** and thus counts as a hit for origin offload, even though the API still returns 404.

Therefore track:

- `cacheLookupHit`: whether a value or sentinel was found.
- `originAvoided`: whether a source read was skipped.
- `businessFound`: whether the entity exists.
- `httpStatus`: 200, 404, 5xx.

Counting only HTTP 200 as hits makes negative caching appear useless despite saving origin load. Conversely, reporting negative hits as "products found" also corrupts dashboards.

## 40. Cache Penetration, Breakdown, and Avalanche

Three distinct failure patterns:

- **Cache penetration:** heavy traffic targeting non-existent keys, causing continuous misses; negative caching and input validation help.
- **Cache breakdown / hot-key expiration:** a very hot key expires and concurrent requests stampede the origin.
- **Cache avalanche:** large batches of keys expire simultaneously or a cache tier fails, creating a massive miss spike.

None of these behaviors can be captured by a one-hour average hit ratio.

## 41. Cache Stampede

Suppose a hot Product key receives 4,000 requests/s and its TTL expires at one instant. If every missed request hits MongoDB:

~~~text
Thousands of callers -> one missing key
                       -> thousands of source reads
```

This can cause:

- Origin connection pool saturation.
- CPU/IO spikes.
- Rising p99 latency.
- Retry amplification.
- Cache population races.
- Cascading failure from cache into the DB.

The daily hit ratio might still say 99% even while a few-second stampede knocks over the source database.

## 42. Single-Flight / Request Coalescing

One mitigation: allow only one request per key to execute the origin load while others wait for its result.

~~~mermaid
flowchart LR
    R1["Request A"] --> Gate["Load coordinator for key K"]
    R2["Request B"] --> Gate
    R3["Request C"] --> Gate
    Gate -->|"One source read"| DB["NoSQL source"]
    DB --> Gate
    Gate --> R1
    Gate --> R2
    Gate --> R3
~~~

Within a single JVM, a loading cache library can coordinate concurrent loads for the same key per contract. Across multiple API instances, local single-flight collapses only within each process; distributed coordination or an L2 cache may be needed.

Always bound wait times and handle loader errors so a "loading lock" is never held forever.

## 43. Jittering TTL to Prevent Synchronized Expiration

If a batch import loads 1 million keys with an exact 600-second TTL, they can expire simultaneously.

Add random jitter:

~~~text
base TTL = 600 seconds
actual TTL = 600 + random(0..120) seconds
```

Or use a policy-defined distribution to spread miss/refresh times.

Never push jitter past mandatory freshness limits. If policy allows at most 10 minutes of staleness, the maximum TTL must stay within that contract—never tack on 2 extra minutes purely to smooth avalanches.

## 44. Refresh-Ahead

For hot keys with predictable access, background workers can refresh before TTL expiration:

~~~text
Entry loaded t0
TTL expires t0+10min
Refresh starts t0+8min
```

Benefits:

- Eliminates synchronous user-facing misses.
- Cuts p99 spikes from expirations.
- Keeps origin load steadier and more predictable.

Drawbacks:

- Queries the source even for keys no longer being read.
- Increases background work.
- Refreshes can cache stale data if reading from lagging replicas.
- Can add origin load right when the DB is already slow.

Measure **refresh efficiency**: how many refreshes actually serve subsequent hits, alongside total cost and data freshness.

## 45. Circuit Breakers and Cache Outages

A remote cache can itself become a latency bottleneck:

~~~text
Redis latency spikes to 150 ms
Java waits for Redis GET
Then falls back to NoSQL anyway
```

If every request waits on a long timeout, the cache slows down the entire system.

Policies can include:

- Short cache timeouts separated from origin deadlines.
- Temporarily bypassing the cache when a circuit breaker opens.
- Using L1 for low-risk data.
- Capping concurrent origin fallbacks.
- Applying stale-if-error to permitted content.
- Backpressure when the origin cannot handle full miss traffic.
- Failing fast with appropriate errors instead of cascading.

During outages, naive hit ratios may **exclude bypassed requests**; a dashboard showing only Redis hits/misses hides the outage.

## 46. Cache Bypasses Must Be Measured

Some requests intentionally go straight to the origin:

- Admin reads requiring live data.
- Payment/authorization checks.
- `Cache-Control: no-cache` per contract.
- APIs carrying consistency tokens.
- Bulk exports/scans avoiding cache pollution.
- Authorized debugging/incident tools.

Instrument:

~~~text
eligible_requests
cache_lookups
cache_hits
cache_misses
cache_bypasses
cache_errors
origin_queries
```

If bypasses rise from 1% to 40% while the hit ratio on the remaining lookups stays at 99%, total origin load still surges dramatically.

## 47. Hot-Key Skew and Multi-Tenant Fairness

Consider two tenants:

~~~text
Tenant A: 1 million requests, 99% hit
Tenant B: 1 thousand requests, 40% hit
```

Aggregate hit ratio sits near 99%, yet Tenant B suffers poor performance. If B is checking out or has a latency-sensitive workload, aggregate service metrics hide the pain.

Slice metrics by:

- Operation type.
- Tenant tier/class.
- Region/availability zone.
- Data size bucket.
- Client platform.
- Hot vs. cold key class.
- New vs. returning users.

Watch **metric cardinality**: never attach millions of raw tenant IDs or key IDs as Prometheus labels. Use cohorts, traces, logs, and appropriate sampling.

## 48. Simpson's Paradox in Hit Ratio

A shift in workload mix can make the overall hit ratio climb even while every subgroup's hit ratio falls.

Example:

| | Period A requests | Hit A | Period B requests | Hit B |
|---|---:|---:|---:|---:|
| Hot catalog | 100 | 99% | 900 | 98% |
| Rare reports | 900 | 50% | 100 | 40% |

Period A:

\[
H_A=(100\cdot0.99+900\cdot0.50)/1000=54.9\%
\]

Period B:

\[
H_B=(900\cdot0.98+100\cdot0.40)/1000=92.2\%
\]

The aggregate jumps sharply even though **hot catalog dropped from 99% to 98% and reports dropped from 50% to 40%**, simply because traffic shifted toward the easier-to-hit category.

Compare identical cohorts and control for workload mix before concluding cache efficiency improved.

## 49. High Hit Ratios Can Result from Anomalous Traffic

A bot hammering GET on the same key can push hit ratio near 100%, while:

- Real users requesting fresh keys miss constantly.
- Origin load for critical queries climbs.
- Business conversion falls.
- Rate limits/abuse detection fail to catch the spike.
- Real users' p99 latency worsens.

Analyze hit ratios over **eligible, authenticated, representative traffic**, not just raw unsegmented GET volume.

## 50. Warm-Up and Cold Starts

During deployments or scale-outs:

~~~text
New Java pod starts
L1 cache empty
Requests arrive
L1 miss ratio spikes
L2/origin load increases
```

A service with 95% L1 hits before deploy can temporarily suffer low rates when many new pods start up. Consider:

- Tracking warm-up separately from steady state.
- Pod age.
- Bounded hot-key preloading.
- L2 Redis shielding the origin from L1 misses.
- Rollout pacing strategy.
- Cold-start error/latency budgets.
- Cache admission and sizing.

Do not exclude cold starts entirely from SLOs if users still feel the impact; measure them separately for diagnostics.

## 51. Cache Sizing and Working Set

The **working set** is the set of data accessed within a window of interest.

If the hot working set is 5 GiB while the cache has only 500 MiB, eviction churn runs high. Conversely, caching the entire dataset is suboptimal when most keys are read once.

Key questions:

- What share of reads goes to the Top-N keys?
- What is the key size distribution?
- What is the reuse distance/time?
- Does TTL expire before keys are read again?
- What is the origin cost per key category?
- What are memory overhead and fragmentation?
- What is the upper bound on data freshness?

Increasing cache size has **diminishing returns**. Beyond a knee point, extra RAM adds little origin offload while raising cost.

## 52. Hit Ratio vs. Capacity Curve

An empirical experiment:

~~~text
Cache 0.5 GiB -> 80% hits
Cache 1.0 GiB -> 90% hits
Cache 2.0 GiB -> 94% hits
Cache 4.0 GiB -> 95% hits
```

If the goal is cutting p99 or DB reads, jumping from 2 to 4 GiB may not justify the cost—unless that final 1% of misses is extraordinarily expensive.

Never size capacity by hit ratio alone; plot concurrently:

- Cache cost.
- Origin read QPS/cost.
- End-to-end p95/p99.
- Freshness/error rates.
- Evictions and GC pressure.
- Capacity headroom.

## 53. How Memory Pressure Affects Java

An oversized Caffeine L1 cache can increase:

- JVM heap occupancy.
- GC pauses and tail latency.
- Allocation/serialization overhead.
- OOM risk.
- Container memory pressure.
- Restart/cold-start frequency.

A cache that "hits more" yet causes 500 ms JVM pauses can make API p99 worse.

Measure heap live set, allocation rate, GC pauses, evictions, load penalty, and request latency; enforce upper bounds on size/weight.

## 54. Caffeine in Java: Cache-Aside Example

Using the Caffeine library, a simple local cache:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.stats.CacheStats;

import java.time.Duration;

public final class ProductReadCache {
    private final Cache<String, ProductCard> cache;
    private final ProductRepository source;

    public ProductReadCache(ProductRepository source) {
        this.source = source;
        this.cache = Caffeine.newBuilder()
            .maximumSize(50_000)
            .expireAfterWrite(Duration.ofMinutes(5))
            .recordStats()
            .build();
    }

    public ProductCard get(String tenantId, String productId) {
        String key = tenantId + "#" + productId;
        return cache.get(key, k ->
            source.loadAuthoritative(tenantId, productId)
        );
    }

    public void invalidate(String tenantId, String productId) {
        cache.invalidate(tenantId + "#" + productId);
    }

    public CacheStats stats() {
        return cache.stats();
    }
}
~~~

`ProductCard` and `ProductRepository` are illustrative domain types; this snippet demonstrates cache setup, loading, and instrumentation—**it is not a complete compilable application without those types and dependencies**.

Keep in mind:

- `cache.get(key, mappingFunction)` coordinates concurrent loads per key within the cache instance per contract.
- `null` returned by a loader is not cached as a positive value under standard semantics.
- This is strictly an in-JVM L1 cache, not shared across pods.
- TTL does not replace invalidation when the source mutates.
- Never rely on cached values as authority for critical invariants.
- `recordStats()` carries overhead; observe its impact under realistic workloads.

## 55. Caffeine Stats: Reading the Fields Properly

Example:

~~~java
CacheStats stats = productCache.stats();

double hitRate = stats.hitRate();
double missRate = stats.missRate();

long requestCount = stats.requestCount();
long hitCount = stats.hitCount();
long missCount = stats.missCount();
long loadSuccesses = stats.loadSuccessCount();
long loadFailures = stats.loadFailureCount();
long evictions = stats.evictionCount();

double avgLoadPenaltyNanos = stats.averageLoadPenalty();
~~~

**`averageLoadPenalty` measures Caffeine loader duration per its API**, not HTTP p99. `hitRate()` is cumulative for that cache object; to see rolling windows, export counters and compute rates/deltas in your monitoring system.

Do not make major decisions from hit rates on caches with low sample counts.

## 56. Caffeine Hit Rate Does Not Cover the Entire Service

An API flow may look like:

~~~text
GET product
  L1 Caffeine hit
  OR L1 miss -> Redis L2 hit
  OR both miss -> MongoDB
```

Seeing a 70% Caffeine hit rate and concluding 30% of requests hit MongoDB is wrong. That 30% still passes through Redis, where most may hit L2.

Measure the full request path and L2 conditional hit rate to compute actual origin offload.

## 57. Redis `keyspace_hits` and `keyspace_misses`

Redis exposes counters such as:

~~~text
INFO stats
keyspace_hits:<counter>
keyspace_misses:<counter>
~~~

Illustrative calculation:

\[
H_{\text{Redis}}=
\frac{\Delta keyspace\_hits}
{\Delta keyspace\_hits+\Delta keyspace\_misses}
\]

These counters track **Redis server/instance** operations per lookup command semantics—not the isolated hit ratio of your Java API.

If Redis shares session caches, feature flags, and product caches, add **application metrics** to separate hits/misses by workload.

## 58. What Else Should You Check in Redis INFO?

Useful metric groups:

- `used_memory`, `used_memory_rss`.
- `maxmemory` and eviction policy.
- `evicted_keys`, `expired_keys` per server semantics.
- Connection count.
- Ops/sec, instantaneous throughput.
- Command latency / slowlog.
- Key counts/TTL distribution.
- Fragmentation/allocator stats.
- Network input/output.
- Replication/persistence health.
- Java client error/timeout metrics.

A cache showing 99% hits while hovering near OOM, evicting constantly, or bloating replication buffers is still unhealthy.

## 59. Java Redis: Instrumenting Every Request Branch

Pseudocode:

~~~java
public ProductCard getProduct(String key) {
    long started = System.nanoTime();

    String cached = redis.get(key);
    if (cached != null) {
        metrics.cacheHit.increment();
        ProductCard card = deserialize(cached);
        metrics.cacheHitPath.record(
            System.nanoTime() - started
        );
        return card;
    }

    metrics.cacheMiss.increment();
    ProductCard card = productSource.load(key);

    // Apply proper population policy, TTL, and version guard.
    redis.setex(key, 60, serialize(card));

    metrics.cacheMissPath.record(
        System.nanoTime() - started
    );
    return card;
}
~~~

This is **Java pseudocode**, not a complete class/SDK; `metrics`, `redis`, `productSource`, and serializers are abstractions.

Notice this example intentionally exposes a bug: between `load` and `setex`, the source may mutate, so production code must handle **stale population races**, Redis timeouts, negative caching, tenant namespacing, and deadlines. Never treat illustrative code as production-hardened against every edge case.

## 60. Track Cache Timeouts Separately from Cache Misses

A Redis GET can end in:

- Hit.
- Miss.
- Timeout.
- Connection failure.
- Authentication/authorization failure.
- Invalid payload / deserialization failure.
- Stale versioned value.

Never lump all exceptions into valid misses, as doing so hides reliability incidents.

A cleaner metric set:

~~~text
cache_lookup_total{result="hit"}
cache_lookup_total{result="miss"}
cache_lookup_total{result="timeout"}
cache_lookup_total{result="error"}
cache_lookup_total{result="stale"}
cache_bypass_total
```

In production monitoring, adhere to naming conventions, prevent high label cardinality, and keep outcome branches mutually exclusive when computing ratios.

## 61. An Application-Layer Metric Schema

Conceptual example:

~~~text
cache_lookup_total{
  cache="product",
  tier="l1",
  result="hit"
}

cache_lookup_total{
  cache="product",
  tier="l2",
  result="miss"
}

cache_path_duration_seconds_bucket{
  cache="product",
  path="origin_fallback",
  le="0.2"
}

cache_population_total{
  cache="product",
  result="success"
}

cache_data_staleness_seconds_bucket{
  cache="product",
  le="30"
}
~~~

Never put raw `productId` values on Prometheus labels across millions of products. Use tracing, sampling, or governed logs when diagnosing individual keys.

## 62. PromQL: Windowed Hit Ratio

Assuming counters are exported as above:

~~~promql
sum(rate(cache_lookup_total{
  cache="product",tier="l1",result="hit"
}[5m]))
/
sum(rate(cache_lookup_total{
  cache="product",tier="l1",result=~"hit|miss"
}[5m]))
~~~

This PromQL query computes L1 **hit/(hit+miss)**. Timeouts, stale hits, and bypasses are excluded from the denominator; if your dashboard needs **effective hits per eligible request**, adjust the denominator accordingly.

When the denominator is zero during idle periods, dashboards should display no-data rather than falsely claiming 100% hits.

## 63. PromQL: Origin Fallback Ratio

If every request carries a single response-path label at the application layer:

~~~promql
sum(rate(api_cache_path_total{
  route="product_get",path="origin"
}[5m]))
/
sum(rate(api_cache_path_total{
  route="product_get",path=~"l1|l2|origin|bypass"
}[5m]))
~~~

This metric tracks **the share of requests hitting the origin** across declared paths. If one request traverses multiple paths or retries, adjust instrumentation so each incoming request is counted once at request scope.

## 64. PromQL: p99 from Histograms

Assuming an HTTP end-to-end latency histogram is exported:

~~~promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(http_server_request_duration_seconds_bucket{
      route="product_get"
    }[5m])
  )
)
~~~

Metric names and labels are illustrative. Ensure histogram buckets cover your SLO range, instance aggregation is valid, and sample volume is sufficient. Never average per-instance p99 values to estimate fleet-wide p99.

If using Prometheus native histograms, syntax and aggregation differ from classic bucketed histograms.

## 65. Measure Hit-Path and Miss-Path Latency Separately

Maintain at least three latency distributions:

1. **Hit-path end-to-end latency**.
2. **Miss-path end-to-end latency**.
3. **Overall API latency**.

Also track:

- Redis/network GET latency.
- Origin database query latency.
- Cache serialization/deserialization time.
- Populate/refresh latency.
- Queue wait / connection pool checkout time.
- Retry / circuit-breaker overhead.

Never infer a 1 ms HTTP response solely from a 1 ms Redis GET: networking, client serialization, auth, and business logic all add time.

## 66. Every Endpoint Needs Its Own Cache Policy

| Endpoint | Cache strategy | Primary risk |
|---|---|---|
| GET public article | Long TTL + invalidation | Stale content |
| GET Product Card | TTL + version/event invalidation | Stale price/status |
| GET Inventory display | Short TTL / read model | Misleading availability hint |
| POST Checkout | Source conditional write | Must never rely on cache as authority |
| GET User Permissions | Usually strict freshness | Revocation lag |
| GET Analytics Dashboard | Watermarked aggregate cache | Outdated report or missing partitions |
| GET Recommendations | Bounded staleness allowed | Personalization lag |
| Admin audit export | Bypass / snapshot read | Scan pollution and integrity |

Never apply a global 24-hour TTL across every collection purely for prettier cache hit dashboards.

## 67. Cache Data Age and Freshness SLOs

A projection may carry:

~~~json
{
  "productId": "p-101",
  "sourceVersion": 42,
  "projectedAt": "2026-11-14T09:00:00Z",
  "content": { "status": "ACTIVE" }
}
~~~

`now - projectedAt` measures **age since the projection was written**, not necessarily lag relative to the latest authoritative source commit.

For stronger freshness visibility, track:

- Source commit version/timestamp with clear semantics.
- Consumer applied version.
- Last validated version.
- Sampling audits against the authoritative source.
- Change-log watermarks.
- Event-to-visible delay SLOs.

A cache entry refreshed at 10:00 from lagging replica v40 while the source is already at v42 is not fresh simply because its timestamp looks recent.

## 68. The Cost of a Cache Hit

Costs invisible in hit ratio numbers:

- RAM and replication memory.
- Redis cluster nodes / managed cache fees.
- Cross-AZ/cross-region network egress.
- TLS handshakes and connections.
- Serialization CPU.
- JVM heap/GC overhead.
- Extra Redis GET network roundtrips.
- Cache invalidation/event pipeline costs.
- Operational complexity.
- Data transfer during resharding.
- Standby capacity reserved for failovers.

Even hits carry a cost, and misses often pay **both** the cache lookup cost and the origin query cost.

## 69. A Simple Cost/Benefit Model

Let:

- \(R\): eligible requests per month.
- \(H\): hit ratio.
- \(C_o\): average origin read cost without caching.
- \(C_c\): average cache lookup cost.
- \(C_m\): monthly cache memory/ops cost.
- \(C_i\): invalidation/refresh cost.

Approximate model:

\[
C_{\text{with cache}}
\approx R C_c + R(1-H)C_o + C_m + C_i
\]

Without caching:

\[
C_{\text{no cache}}\approx R C_o
\]

Break-even cost condition in this model:

\[
R H C_o > R C_c+C_m+C_i
\]

Treat this strictly as a reasoning aid; reality adds miss amplification, variable origin costs, network transfers, capacity tiers, batching, coalescing, and SLO risk. Never mistake a toy formula for a cloud invoice.

## 70. CPU Load and NoSQL Cost

In DynamoDB, misses consume read capacity units; in MongoDB, misses drive index/disk IO and CPU; in Cassandra, misses amplify coordinator/replica reads; meanwhile, Redis introduces its own RAM and operational costs.

Do not assume "95% hits means a 95% drop in origin bill" when:

- Caching only covers a subset of endpoints.
- One miss spawns multiple queries.
- The origin still handles all writes.
- Idle/committed instance costs remain fixed.
- Read units scale with item size and consistency level.
- Caching adds refresh/background read overhead.
- Cross-region data transfer increases.

Calculating ROI requires measuring real workloads and real sources.

## 71. Caching Can Mask Poor Query Design

If an unindexed NoSQL query takes 2 seconds yet enjoys a 99% cache hit rate, the team may overlook it. When the cache flushes, deploys, or keys expire en masse, the surge of misses crashes the origin.

Demand a **resilient miss path**:

- Proper indexes and query plans.
- Timeouts and circuit breakers.
- Load shedding/backpressure.
- Batching/coalescing.
- Headroom capacity for cache-failure scenarios.
- Retry budgets.
- Warm-up/restore plans.

**A cache is an optimization layer, not a license to ship an unviable origin path.**

## 72. Benchmarks Must Include Both Cold and Warm Phases

A benchmark executed after preloading all hot keys only captures steady-state hit latency.

Separate clearly:

1. **Cold cache:** starting empty.
2. **Warm-up:** rising hit ratio.
3. **Steady state:** stable workload.
4. **Churn:** shifting key popularity or schemas.
5. **Flush/failover:** cache loss or restart.
6. **Burst:** sudden traffic spike.
7. **Write-heavy phase:** heavy invalidations.
8. **Scan-heavy phase:** pollution resistance.
9. **Region failover:** altered network/cross-region latency.

Never compare cold-start metrics of Option A against warm-state metrics of Option B and claim B is faster.

## 73. Benchmark Workloads Must Be Representative

A synthetic test over 100 keys and 1 million requests easily hits 99.99%, whereas production carries 20 million unique keys, multiple tenants, skew, and TTL churn.

Specify:

- Request QPS and concurrency.
- Unique key cardinality.
- Zipf/hot-key distributions or production traces.
- Read/write mix.
- Object size distribution.
- TTL/invalidation rates.
- Origin latency distribution.
- Cold/warm mix.
- Tenant/region mix.
- Cache capacity and eviction policies.
- Error/failover injection cases.

Never pick a benchmark solely because it flatters one easy metric.

## 74. A/B Experiments Over Naive Before/After Comparisons

Suppose you plan to raise cache TTL from 5 minutes to 30 minutes.

A sound experiment:

- Randomizes users/requests/keys to prevent cross-contamination.
- Keeps workloads comparable.
- Monitors hit ratio, p95/p99, source QPS, memory, and cache cost.
- Tracks freshness violations and stale responses.
- Watches errors/rollbacks and per-tenant cohorts.
- Includes explicit guardrails and a kill switch.
- Runs long enough to span warm-up, eviction, and write churn.

If both variants share a Redis namespace, they will pollute each other's TTLs/entries; isolate namespaces or partition keys cleanly.

## 75. Guardrails Against Metric Gaming

Example objective:

~~~text
Primary objective:
  Reduce GET Product p99 from 300 ms to 180 ms

Guardrails:
  Cache data staleness <= allowed SLO
  Checkout correctness unchanged
  Origin DB QPS below safe capacity
  Redis memory headroom >= policy
  Error/timeout rate not worse
  Cost per 1k eligible requests within budget
  No material regression for smaller tenants
~~~

If hit ratio gains 4 points while stale price violations double, the experiment fails its guardrails.

## 76. Ways "Optimizing One Metric" Causes Harm

| Action | Improved metric | Potential harm |
|---|---|---|
| Setting huge TTLs | Hit ratio | Stale data, delayed revocations |
| Caching every object | Lookup hits | Scan pollution, memory bloat |
| Co-locating keys on one slot/node | Locality/single-key hit | Hot shard, imbalance |
| Sizing cache right up to RAM | Hit ratio | OOM/GC/eviction storms |
| Counting only successful Redis GETs | Dashboard hit rate | Hides cache timeouts/bypasses |
| Skipping read verification | Lookup latency | Wrong data, security exposure |
| Stale-if-error on every endpoint | Availability | Wrong inventory/authorization |
| Increasing retries on misses | Retry success rate | Retry storms, tail latency |
| Disabling negative TTLs | Short-term freshness illusion | Cache penetration origin overload |
| Aggressive refresh-ahead | High hits | Background origin QPS/cost spike |
| Caching unindexed slow queries | Warm p50 | Origin meltdown upon cache flush |
| Watching only p50 | Average UX | Tail spikes and small cohorts ignored |
| Watching only p99 | Tail latency | Higher cost or compromised freshness |

**The optimal configuration rarely has the absolute highest hit ratio; it is the configuration meeting overall goals within all constraints.**

## 77. A Minimal Complete Dashboard

Display these groups side by side:

**Traffic and cache behavior**

- Eligible requests/s.
- L1/L2 hits, misses, bypasses, errors.
- Effective hit rate and origin fallback rate.
- Key size distribution, evictions, expirations.

**User experience**

- HTTP p50/p95/p99 and % requests under latency SLO.
- Hit-path/miss-path distributions.
- Cache lookup timeouts and circuit breaker state.
- Error rates and fallback success rates.

**NoSQL origin**

- Read QPS and queries per miss.
- CPU/IO/throughput quotas.
- Query p95/p99.
- Throttling and connection pool saturation.
- Hot partition/key indicators.

**Correctness and freshness**

- Stale-served count.
- Event-to-cache lag.
- Source sampling mismatch rate.
- Invalidation failures.
- Duplicate/negative cache anomalies.

**Cost and health**

- RAM/RSS/headroom and fragmentation.
- Redis infrastructure/network costs.
- Java GC pauses.
- Origin cost per request.
- Cache refresh/populate throughput.

## 78. Conflicting SLOs Require Clear Priority Rules

A service might state:

~~~text
Latency SLO: 99% requests < 150 ms
Freshness SLO: 99.9% catalog values < 30s behind source
Cost budget: <$X / 1M reads
```

A single TTL may fail to satisfy all three at once. Define priorities and **different execution paths per endpoint**:

- Catalog views tolerate short-lived staleness to preserve low latency.
- Checkout verifies source conditions, accepting higher latency.
- Admin/security actions prioritize correctness and authorization freshness.
- Analytics read models display data-as-of timestamps instead of pretending to be real-time.

No single cache policy can optimize an entire heterogeneous system when business invariants differ.

## 79. Not Every Cache Miss Is Bad

A cache miss can be the intended outcome:

- A key was just created/updated and properly invalidated.
- Cache was intentionally bypassed for a consistency-sensitive query.
- A stale entry was purged instead of serving a wrong price.
- An object was too large or too cold to warrant caching.
- A tenant opted out of caching PII.
- Data deletion required immediate cache purging.

A system with a 90% valid-hit ratio and zero correctness violations beats a 99% hit system acting on stale data for irreversible operations.

## 80. When Hit Ratio Drops, What Should You Ask?

Investigation checklist:

1. Did traffic volume, key cardinality, or request mix change?
2. Did a deployment or scale-out leave L1 caches cold?
3. Did Redis key evictions or `expired_keys` jump?
4. Did cache TTL, config, or invalidation rules change?
5. Is a scan job causing cache pollution?
6. Are cache lookup timeouts/errors being miscounted as misses?
7. Is a specific tenant or region driving the drop?
8. Did new keys spike due to a seasonal/marketing campaign?
9. Did origin QPS/CPU/IO rise proportionally?
10. Did API p95/p99, error rate, or freshness actually degrade?

Never reflexively raise TTL or RAM before diagnosing the root cause.

## 81. When Hit Ratio Rises Yet p99 Worsens

Another diagnostic checklist:

1. Did hit-path Redis RTT increase?
2. Is serialization/decompression CPU spiking?
3. Is Java L1 causing longer GC pauses?
4. Are miss-path origin queries abnormally slow?
5. Did miss amplification or retry storms intensify?
6. Are cache GETs timing out before falling back?
7. Did the workload shift toward heavier requests?
8. Is a slow tenant/region cohort hidden inside averages?
9. Were cache outages/bypasses omitted from the hit ratio?
10. Are percentile histograms configured with proper buckets and aggregation?

Answering requires latency breakdowns—never guess from hit ratio alone.

## 82. When Origin QPS Climbs Despite Constant Hit Ratio

Possible reasons:

- Total traffic volume rose.
- The share of cache-eligible requests grew.
- Each miss now triggers more source queries.
- Background refreshes/warm-up jobs increased.
- L1 misses stayed stable while L2 conditional hit rate shifted.
- Negative cache policy changed.
- Origin retries/speculative requests rose.
- A new cache bypass path was introduced.
- Cache key structure changed cardinality.
- Certain tenants stopped using the cache.

Measure **origin queries per incoming request** and **origin queries per cache miss** alongside hit ratio.

## 83. When Memory Climbs While Hit Ratio Stalls

Possible causes:

- The cache is filling with cold large objects.
- Entry metadata/fragmentation grew.
- TTL exceeds key reuse intervals.
- Non-evictable keys or metadata accumulated.
- Allocation/GC pressure increased.
- Admission policy is too permissive.

Consider weight-based sizing, stricter admission, per-object max size caps, per-group TTLs, or excluding uncacheable queries—never blindly add RAM just because usage maxed out.

## 84. Protecting Data Security in Caches

Even with tenant IDs in keys, missing authorization checks can leak data:

~~~text
cache key = product:100
Tenant A fills cache
Tenant B requests product:100
API returns Tenant A content
```

Enforce:

- Tenant and principal namespacing per data contract.
- Never cache user-specific data under shared keys.
- Never skip authorization checks on the read path.
- Proper encryption, secret management, and TLS.
- TTL/invalidation policies for tokens and revoked permissions.
- PII retention rules applied to Redis dumps and backups.
- Never logging raw cached payloads containing sensitive fields.

A high hit ratio achieved by sharing keys across tenants **is a failure** if it leaks data.

## 85. Cached Data Can Be Replayed After Deletion

If the source deletes a Product or PII record, a delayed update event can repopulate a cache or search projection.

Version/generation guards and tombstone retention prevent stale resurrection:

~~~text
Delete source generation=1 version=40
Cache marker tombstone v40
Delayed update v39 arrives
-> reject, do not resurrect
```

Periodic reconciliation jobs catch orphaned cache/search entries, yet **never replace timely deletion obligations** for sensitive data.

## 86. Case Study: Misguided Hit Ratio Optimization

Assume a service:

~~~text
GET /catalog/product
Requests: 10,000/s
Hit ratio: 90%
Hit latency avg: 3 ms
Miss latency avg: 150 ms
```

Approximate mean:

\[
0.90\cdot3+0.10\cdot150=17.7\text{ ms}
\]

The team increases TTL from 5 minutes → 24 hours:

~~~text
New hit ratio: 99%
Hit latency avg: 3 ms
Miss latency avg: 150 ms
New avg approx: 4.47 ms
```

Dashboards look great. Yet if stale-price rates surge and checkout rejects or reconciles extra failures, net value turns negative.

A better solution combines field-level TTLs + event invalidation + checkout source verification + staleness SLO tracking. Note that these case-study numbers are **hypothetical analytical values**, not empirical benchmarks.

## 87. Case Study: Higher Hit Ratio, Higher Total Cost

Assume:

~~~text
Option A:
  1 GiB cache
  hit=90%
  cache cost=$100/month

Option B:
  8 GiB cache
  hit=94%
  cache cost=$650/month

Origin savings from extra 4% hits:
  estimated $150/month
```

Without additional latency or capacity benefits, spending +$550 on caching to save ~$150 on origin reads makes little financial sense.

However, if the origin cannot scale or that extra 4% of misses breaks p99 SLOs, the calculus shifts. **Evaluate ROI alongside SLOs and outage risk, not dollars alone.**

## 88. Case Study: Redis L2 and Caffeine L1

Assume:

~~~text
HTTP requests: 10,000/s
L1 hit ratio: 70%
L2 hit ratio conditional on L1 miss: 90%
```

Request flow:

~~~text
L1 hits:     7,000/s
L1 misses:   3,000/s
L2 hits:     2,700/s
Origin reads:  300/s
```

Combined hit ratio over incoming requests:

\[
(7000+2700)/10000=97\%
\]

If newly scaled-out pods drop L1 hits to 40% while L2 stays at 90% of L1 misses:

~~~text
Origin reads = 10,000 * 0.60 * 0.10 = 600/s
```

Origin load **doubles** even though L2's conditional hit rate barely budged. Monitor both tiers, cold starts, and origin QPS together.

## 89. Case Study: The Percentile Cliff

Suppose:

~~~text
All hits: ~5 ms
All misses: ~400 ms
```

At a 0.5% miss ratio, nearly all of the fastest 99% of requests are hits; p99 likely hovers around 5 ms depending on dataset estimation.

If the miss ratio climbs to 2%, slow requests now span 2% of traffic; p99 jumps toward 400 ms. Hit ratio only fell 1.5 percentage points, yet p99 multiplied dramatically.

Takeaway: watch **latency SLO violation rates, p99/p99.9, and raw miss counts** rather than interpolating percentiles linearly from hit ratios.

## 90. Exercise A — Computing Hit Ratio

A cache records 18,000 hits and 2,000 misses over five minutes.

**Question:** What are the hit ratio and miss ratio?

**Solution outline:**

\[
H=18000/20000=90\%,\qquad M=10\%
\]

## 91. Exercise B — Origin QPS

A service receives 5,000 eligible lookups/s, each miss triggers one origin query, and hit ratio is 96%.

**Question:** Roughly how many origin queries/s occur?

**Solution outline:**

\[
5000\cdot(1-0.96)=200/s
\]

Do not use this result if a miss triggers multiple queries or uncounted bypasses/refreshes exist.

## 92. Exercise C — A Small Hit Ratio Drop

Traffic is 20,000/s and hit ratio falls from 95% to 90%.

**Question:** How do origin reads change under a 1-miss-to-1-read model?

**Solution outline:** From 1,000/s to 2,000/s—it doubles.

## 93. Exercise D — Average Latency

Hit ratio is 95%, average hit path takes 2 ms, miss path takes 200 ms.

**Question:** What is the approximate average latency?

**Solution outline:**

\[
0.95\cdot 2+0.05\cdot200=11.9\text{ ms}
\]

Valid only when both latency groups share the same end-to-end scope.

## 94. Exercise E — Higher Hit Ratio Yet Slower

Option A hits 90% with 1 ms hit path and 80 ms miss path. Option B hits 96% with 12 ms hit path and 80 ms miss path.

**Question:** Which option achieves lower average latency?

**Solution outline:** A ≈ 8.9 ms; B ≈ 14.72 ms. Option B hits more often, yet every hit costs far more.

## 95. Exercise F — L1/L2

L1 hits 60%; among L1 misses, L2 hits 80%.

**Question:** What is the origin fallback fraction?

**Solution outline:** \(0.4\times0.2=8\%\). Total cache-served fraction is 92%.

## 96. Exercise G — Non-Linear p99

Someone writes:

~~~text
p99 = hitRate*p99Hit + missRate*p99Miss
```

**Question:** Is this formula valid?

**Solution outline:** No. The quantile of a mixture is not a weighted average of component quantiles; aggregate histograms or raw request samples instead.

## 97. Exercise H — Negative Caching

A non-existent key is requested 100,000 times/s, each miss hitting the database.

**Question:** How can you reduce the load?

**Solution outline:** Validate key syntax and store bounded negative cache sentinels with appropriate TTL/key limits; never cache timeouts or 403s as NOT_FOUND.

## 98. Exercise I — Cache Stampede

A hot key receives 4,000 requests/s, its TTL just expired, and each miss triggers 5 NoSQL queries.

**Question:** What is the risk?

**Solution outline:** A burst of misses can generate thousands of origin queries in seconds; apply coalescing, staggered TTLs/refresh-ahead, and backpressure.

## 99. Exercise J — Stale Hit

Redis holds an old price; GET returns it and increments the hit counter while the source already updated the price.

**Question:** Is the hit ratio accurately capturing correctness?

**Solution outline:** No. Track freshness/versions separately and verify against the source at checkout.

## 100. Exercise K — Simpson's Paradox

The hot group dropped 99→98% and the rare group dropped 50→40%, yet overall hit ratio rose because hot traffic took a larger share.

**Question:** Can we conclude caching improved?

**Solution outline:** No; compare matching cohorts and normalize for workload mix.

## 101. Exercise L — Redis Global Stats

Redis INFO reports a 99% keyspace hit rate while the Product endpoint sees only 65% effective hits.

**Question:** Is there a contradiction?

**Solution outline:** No. Redis global stats aggregate multiple workloads and exclude application-level bypasses/request routing.

## 102. Exercise M — Oversized Cache

Growing the local JVM cache from 1 GiB to 5 GiB nudges hit ratio from 92% to 93%, while GC p99 jumps sharply.

**Question:** How should you decide?

**Solution outline:** Weigh end-to-end p99, origin savings, and GC/memory cost; a single point of hit rate may not be worth the trade-off.

## 103. Exercise N — Cache Bypass

40% of requests bypass the cache; the remaining 60% of lookups hit 99%.

**Question:** Can you claim 99% of all HTTP requests are served by the cache?

**Solution outline:** No. The maximum cache-served fraction is \(0.60\times0.99=59.4\%\) assuming disjoint groups as defined.

## 104. Exercise O — Scan Pollution

An analytics job reads millions of keys once, evicting hot keys.

**Question:** Should increasing TTL be your first response?

**Solution outline:** Unlikely. Consider cache bypass/admission policies or separating workload caches; monitor evictions and user-endpoint hit rates.

## 105. Exercise P — Freshness and Security

The cache stores `userActive=true` even though the source revoked access; a 24-hour TTL keeps hit ratios high.

**Question:** Is it safe to authorize money transfers from this cache?

**Solution outline:** No when policy demands live authorization; use authoritative verification and strict invalidation/freshness contracts.

## 106. Exercise Q — Cache Outage

Redis GET times out after 500 ms before Java falls back to MongoDB in 20 ms.

**Question:** Is the cache helping latency?

**Solution outline:** No along this path; errors/misses take ~520 ms plus overhead, requiring tight timeouts, circuit breakers, bypasses, and origin capacity controls.

## 107. Exercise R — Invalidation Race

A reader loads source v10 and pauses; a writer commits v11 and deletes the cache; the reader resumes and writes v10 back into the cache.

**Question:** Are TTLs and invalidate-on-write enough?

**Solution outline:** They do not eliminate the race. Use version guards/revalidation or an appropriate protocol; TTL only bounds exposure duration.

## 108. Exercise S — Byte Hits vs. Request Hits

90 small 1 KiB requests hit; 10 large 10 MiB requests miss.

**Question:** Does the high request hit ratio mean huge bandwidth savings?

**Solution outline:** No; byte hit ratio is tiny because misses carry nearly all the bytes.

## 109. Exercise T — Evaluation Plan

A team wants to increase Caffeine `maximumSize` to lift hits from 95% to 97%.

**Question:** Which guardrails are needed?

**Solution outline:** HTTP p95/p99, GC pauses, memory headroom, source QPS, stale/invalid hits, error rates, evictions, cost, plus cold-start and tenant cohort checks.

## 110. NoSQL Cache Measurement Checklist

1. Does hit ratio measure **cache lookups, HTTP requests, or bytes**?
2. Does the lookup denominator properly account for misses, errors, bypasses, and stale entries?
3. Are sample sizes and time windows adequate for conclusions?
4. Are L1, L2, and origin paths separated clearly?
5. Is L2 hit ratio explicitly labeled **conditional on L1 miss**?
6. Is effective cache-served fraction tracked against total incoming requests?
7. Are valid/fresh-hit metrics tracked where business requires freshness?
8. Are end-to-end hit-path and miss-path latencies measured separately?
9. Are p50, p95, p99, and SLO violation rates tracked?
10. Are proper histograms used instead of averaging per-pod p99s?
11. Is miss amplification / origin queries per miss measured?
12. Are origin QPS, CPU/IO/quotas, and query latencies visible?
13. Are cache timeouts and bypasses prevented from hiding behind Redis stats?
14. Are negative hits and cacheable 404s tracked with explicit semantics?
15. Are stampede and avalanche protections in place?
16. Are TTLs aligned with freshness policies rather than hit ratio targets alone?
17. Do L1 invalidations reach all Java instances?
18. Do version/generation guards prevent stale writes?
19. Is authoritative source validation enforced for critical invariants?
20. Are public, personal, financial, and authorization datasets separated?
21. Are Redis memory, RSS, fragmentation, and evictions monitored?
2. Are Java GC pauses, heap occupancy, and Caffeine load penalties tracked?
23. Are working sets, object sizes, and admission policies defined?
24. Are cold starts, steady states, bursts, and cache outages tested separately?
25. Are metrics sliced by tenant cohort, region, and operation?
26. Are high-cardinality labels like raw keys/tenant IDs avoided?
27. Are per-request cost and memory/network overheads calculated?
28. Is the origin benchmarked under cache bypass/flush conditions?
29. Do experiments enforce data-correctness guardrails?
30. Do runbooks exist to roll back TTL, capacity, or admission changes?

## 111. Sample Cache Observability Contract

~~~yaml
service: ProductReadApi
cache:
  architecture: L1_Caffeine_L2_Redis
  keyScope: tenantIdAndProductId
  sourceOfTruth: CatalogNoSQL
  ttl:
    policy: perDataClass
    invalidateOnSourceChange: true
  ordering:
    useSourceVersion: true
    rejectOlderPayload: true
  negativeCaching:
    allowedForAuthoritativeNotFound: true
    maxTtl: bounded
measurement:
  denominator: eligibleApiReads
  requestPaths:
    - l1Hit
    - l2Hit
    - originMiss
    - bypass
    - cacheError
  lookupOutcome:
    - hit
    - miss
    - stale
    - timeout
    - error
  metrics:
    - effectiveHitRatio
    - freshHitRatio
    - originQueriesPerRequest
    - cacheHitLatency
    - cacheMissLatency
    - apiP95
    - apiP99
    - sourceQps
    - evictions
    - memoryRss
    - gcPause
    - staleServedCount
    - costPerThousandRequests
slo:
  latency: definedPerEndpoint
  freshness: definedPerDataClass
  correctness: sourceValidationAtBusinessCommit
resilience:
  singleFlight: enabledWhereUseful
  ttlJitter: withinFreshnessBound
  redisTimeout: bounded
  originBackpressure: required
experimentGuardrails:
  - noIncreaseInStaleViolations
  - noOriginOverload
  - noApiTailLatencyRegression
  - noUnacceptableCostIncrease
tests:
  - coldStart
  - hotKeyExpiration
  - invalidationRace
  - redisTimeout
  - cacheFlush
  - loadSpike
  - staleAuthorization
~~~

This YAML is an **illustrative design contract**, not a configuration file natively parsed by Caffeine, Redis, MongoDB, or Spring Boot. Guarantees must be enforced via real drivers, instrumentation, and policies.

## 112. Conclusion

**Cache hit ratio is a useful signal, not the ultimate goal.** It reports what fraction of lookups found cached entries under a specific counting rule; it does not tell you how fast the API is, whether the origin can survive misses, whether the cache is serving stale values, or whether total cost dropped.

When evaluating caching in Database No SQL, always weigh together:

- **Hit/miss ratios** with clear denominators, broken down by tier and workload.
- **p50/p95/p99 latency** across overall requests, hit paths, and miss paths.
- **NoSQL origin load** including queries per miss, CPU/IO, throttling, and hot partitions.
- **Freshness/correctness** covering TTLs, invalidation, stale hits, tenant/auth isolation, and version guards.
- **Resilience** covering stampedes, outages, negative caching, circuit breakers, and cold starts.
- **Costs** covering RAM, GC, Redis networking, replication, origin reads, and operations.

> **Successful cache optimization is not hitting 99% on a dashboard at any cost; it is keeping data sufficiently accurate, keeping user responses within SLOs, maintaining origin headroom during misses, and keeping overall cost and risk acceptable.**

A strong NoSQL engineer always asks **"Whose hits, at which layer, how much real work was saved, how fast is the worst case, and is the data still correct?"** before raising TTLs, expanding cache size, or swapping eviction policies.
