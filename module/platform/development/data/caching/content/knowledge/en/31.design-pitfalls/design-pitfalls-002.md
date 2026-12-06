# Treating a High Hit Rate as Proof the System Is Always Fast

## 1. Design Pitfall: 99% Cache HIT Yet Users Still Experience Slowness

In the **Design Pitfalls** chapter of **DATA_CACHING**, a common misconception is: *"The cache hit rate reached 99%, which means the application is almost always fast."* This reasoning confuses **the rate of avoiding a data load** with **the distribution of request completion times**. The goal of caching is to reduce latency and source load **while preserving correctness, freshness, and capacity**; a pretty HIT percentage alone proves none of those goals have been achieved.

Suppose a Spring Boot service serves product cards via Caffeine/Redis. Out of 100,000 requests:

- 99,000 requests get a usable cache HIT, completing cache work in about 8 ms.
- 1,000 requests MISS, requiring a DB read and sometimes a vendor call, taking about 1,500 ms.
- The business API also performs authorization, mapping, response serialization, and HTTP response writes.

If we simplify temporarily and assume **the entire API latency consists only of those two levels**, the mean is:

\[
E[T] = 0.99 \times 8 + 0.01 \times 1500 = 22.92\text{ ms}.
\]

An average of just 22.92 ms can make dashboards look great, yet **1,000 requests take 1.5 seconds**. Under the nearest-rank percentile definition in this discrete two-point example, p99 at the exact 99% boundary can equal 8 ms, while **p99.9 = 1,500 ms**. If HIT drops slightly to 98.5% with 1.5% MISS, p99 falls into the 1.5-second branch. This is why one must not make the oversimplified claim "99% HIT definitely makes p99 slow": **the quantile threshold, conditional distributions, and exact MISS fraction all matter**.

### 1.1. A Request Can Be Marked HIT and the API Still Be Slow

~~~mermaid
flowchart TD
    HTTP["HTTP GET /products/{id}/card"] --> AUTH["Authenticate / authorize"]
    AUTH --> L1{"Caffeine L1"}
    L1 -- HIT --> MAP["Validate DTO / map"]
    L1 -- MISS --> L2{"Redis L2"}
    L2 -- HIT --> MAP
    L2 -- MISS --> DB["PostgreSQL or HTTP source"]
    DB --> PUT["Write Redis / Caffeine"]
    PUT --> MAP
    MAP --> OUT["JSON serialize / network response"]
~~~

A Redis HIT request can still spend time on network RTT, connection pooling, decompression/JSON decoding, authorization, mapping, or writing a large body. Conversely, a cache MISS can be served very fast by the source if the DB buffer cache is hot. **HIT/MISS are not synonyms for "fast/slow."**

### 1.2. Two Questions That Must Be Evaluated Independently

| Question | What to Measure | Insufficient Signal |
| --- | --- | --- |
| Does the cache avoid source loads? | Usable HIT, source calls/request, DB QPS | Raw Redis HIT |
| Do requests meet the SLO? | API p50/p95/p99/p99.9, error rate, timeouts | Cache hit rate |
| Is a cache HIT actually fast? | HIT-conditioned API latency, Redis RTT, decode time | GET returns bytes |
| Are MISSes protected? | MISS-conditioned latency, max source in-flight, duplicate loads | Counting MISSes only |
| Is the HIT data allowed to be served? | Scope, source revision, freshness checks | Key exists |
| Is the optimization cost-effective? | DB work saved, Redis RAM/RTT, JVM heap/GC, total cost | HIT % alone |

**Core rule:** treat hit rate solely as a storage/lookup efficiency metric, while confirming performance through **end-user-observed latency** and **actual source load**.

### 1.3. Learning Objectives

After this lesson, you will be able to:

1. Properly define raw Redis HIT, logical HIT, usable HIT, and per-tier Caffeine/Redis HITs.
2. Compute mean latency across HIT/MISS without deriving percentiles by adding or averaging percentiles.
3. Explain why 98–99% HIT can still leave p99/p99.9 dominated by MISSes or slow HITs.
4. Analyze network RTT, serialization, GC, lock/pool waits, and dependencies outside the cache.
5. Identify TTL expiry bursts, cache stampedes, hot keys, and load surges causing non-linear latency.
6. Detect negative caching, stale HITs, tenant scope mismatches, and "phantom" HITs in metrics.
7. Design dashboards, tracing, and benchmarks segmented by outcome, tier, and route.
8. Make TTL, Caffeine L1, Redis L2, key, eviction, and fallback decisions based on SLOs rather than HIT %.
9. Validate effectiveness against shifts in workload, traffic skew, concurrency, and deployments.
10. Write a runbook for when cache hit rate is high yet users complain of slowness.

## 2. What Is "HIT Rate"? Without the Denominator You Cannot Conclude

### 2.1. Basic Hit Rate Is Only Valid Once the Event Set Is Defined

Assume a logical cache has only two outcomes:

\[
h = \frac{N_{\text{hit}}}{N_{\text{hit}}+N_{\text{miss}}}.
\]

This is the *cache lookup* hit ratio, **not necessarily** the fraction of *HTTP requests* that avoided the source. One request might look up 20 keys; one Redis `MGET` batch might return 100 entries in a single command; one request might perform no lookups at all. Denominators and units must be stated directly on the dashboard.

Example:

~~~text
100 HTTP requests
  80 requests lookup 1 key
  20 requests lookup 10 keys

Total logical lookups:
    80*1 + 20*10 = 280

Hits: 270
Misses: 10
Cache lookup hit rate = 270 / 280 = 96.4%

If the 10 misses are spread across 10 different requests,
those HTTP requests still have to call the source,
and some requests may even suffer multiple misses.
~~~

Per-key hit rate can be high while the most critical requests always MISS. Thus `cache_lookup_total` and `http_requests_total` must never be swapped as denominators.

### 2.2. Raw Redis HIT Differs From Usable HIT

A Redis `GET` command can return bytes that the application **must not use**:

- The value has passed business `freshUntil` even though the Redis TTL has not expired.
- `sourceRevision` is lower than a committed `requiredRevision`.
- Tenant, principal, or entitlement scope does not match.
- The DTO fails deserialization due to schema version mismatch or corrupt data.
- The value has the right type yet fails domain validation.
- A negative-cache marker is misinterpreted as "product found."

Useful definitions:

~~~text
raw_redis_hit_rate =
    GET responses returning bytes / all Redis GET attempts

usable_cache_hit_rate =
    cache entries validated AND served
    / logical cache lookup attempts

source_avoidance_per_request =
    requests not calling source for cached dependency
    / eligible requests
~~~

Record `CACHE_IO_ERROR` **separately**, never mixing timeouts into MISS. For negative caching, define `NEGATIVE_HIT` separately from `HIT_VALID`. If a cache HIT is rejected by the freshness validator, do not count it toward *usable* HITs.

### 2.3. Caffeine L1 and Redis L2 Have Different Denominators

In an application with L1 Caffeine and L2 Redis:

~~~text
100 incoming eligible requests:
  80 Caffeine L1 HIT
  20 L1 MISS -> Redis
      15 Redis L2 HIT
       5 Redis L2 MISS -> source

L1 lookup hit rate = 80 / 100 = 80%
L2 conditional hit rate = 15 / 20 = 75%
End-to-end usable cache avoidance = (80 + 15) / 100 = 95%
Source required for cached dependency = 5 / 100 = 5%
~~~

Do not add 80% + 75% to get 155%, and do not average them to 77.5% to represent the system. For conditional HIT/MISS distributions, **Redis's denominator is only the requests that MISSED L1**, not total requests.

### 2.4. Per-Key HIT Does Not Represent Request Value

Suppose the cache returns 999 HITs for an unimportant public API, yet MISSes once on a critical transactional API. A 99.9% overall hit rate still does not prove transactions have good SLAs.

Track hits/misses by **route template**, feature, or latency/SLO class, and where needed by cache name/tier. Never group by raw `userId`, `productId`, or `cacheKey` because of cardinality, privacy, and monitoring costs.

### 2.5. Value Size Can Make HIT Rate Misleading

~~~text
99% HITs are product IDs with 1 KiB values.
1% HITs are 8 MiB values.

A few large HITs:
    slow Redis transfers,
    heavy object allocation during deserialization,
    JVM GC pauses and slow HTTP responses.
~~~

Counting every HIT as an equal unit ignores payload size, decode CPU, and network bytes. Add histograms for **value bytes**, decode duration, Redis RTT, GC, and requests returning large bodies.

### 2.6. Spring Cache HITs Do Not Confirm the Cache Is Placed Right

If a `@Cacheable` method returns a DTO very quickly on HIT while the controller still runs three other queries, the hit rate can be 99% while request p99 barely moves. Or the cache might be placed too deep: a method is called 30 times per request and all 30 HIT, inflating lookup hit metrics while the path still suffers 30 Redis RTTs. Inspect the **call graph** and actual network round trips.

### 2.7. A High HIT Rate Can Be a Broken Metric

Common instrumentation bugs:

- Counting any non-null return value as a HIT even when loaded from the DB after a MISS.
- Treating Redis command success as a cache HIT even when `GET` returned `nil`.
- Counting deserialization errors or timeouts as MISS.
- Resetting counters after one instance restarts without changing build labels.
- Averaging per-node ratios instead of summing hits over total lookups.
- Mixing local Caffeine HITs with Redis HITs under mismatched denominators.
- Excluding errored or timed-out requests from API metrics.

A dashboard showing a single **"99% cache hit"** tile without specifying denominator, measurement origin, outcome taxonomy, and filters is insufficient design evidence.

## 3. Latency Model: HIT Ratio Does Not Determine p95/p99

### 3.1. A Two-Branch Mean Is Only Part of the Story

If every request takes exactly one of the HIT/MISS paths:

\[
E[T] = P(H)E[T\mid H] + P(M)E[T\mid M],
\]
\[
P(H)+P(M)=1.
\]

For example, 98% HIT at 10 ms total latency and 2% MISS at 1,000 ms total latency:

\[
E[T] = 0.98 \times 10 + 0.02 \times 1000 = 29.8\text{ ms}.
\]

Although the mean is under 30 ms, 2,000 out of 100,000 requests can take 1 second. This is a two-point illustrative example to clarify the logic, not a measured benchmark.

### 3.2. The Quantile of a Mixture Is Not the Average of Quantiles

Do not use this wrong formula:

~~~text
p99(API) = hit_rate*p99(HIT)
           + miss_rate*p99(MISS)
~~~

Given two branches and conditional latency distributions \(F_H(t),F_M(t)\), the combined distribution is:

\[
F_T(t)=hF_H(t)+(1-h)F_M(t).
\]

To find p99, find the threshold \(t\) such that \(F_T(t)\ge 0.99\). In real data, HIT and MISS distributions can overlap: a slow Redis HIT sometimes takes longer than a fast DB MISS. Compute percentiles from histograms or real observations across **all requests**, not from separate branch percentiles.

### 3.3. Sensitivity When MISS Approaches the p99 Boundary

With a model where every HIT is exactly 10 ms and every MISS is exactly 1,000 ms:

| Usable HIT | MISS | p95 (nearest-rank) | p99 (nearest-rank) | p99.9 (nearest-rank) |
| --- | --- | --- | --- | --- |
| 99.9% | 0.1% | 10 ms | 10 ms | 10 ms right at boundary |
| 99.0% | 1.0% | 10 ms | 10 ms | 1,000 ms |
| 98.5% | 1.5% | 10 ms | 1,000 ms | 1,000 ms |
| 95.0% | 5.0% | 10 ms | 1,000 ms | 1,000 ms |
| 90.0% | 10.0% | 1,000 ms | 1,000 ms | 1,000 ms |

This table uses nearest-rank with a large enough sample and exact discrete proportions solely to illustrate boundaries; real systems have variance, queueing, and correlation rather than clean step jumps. Right at 99.9% HIT, p99.9 can still sit at the HIT latency, **yet MISS requests still exist**. To evaluate a 1,000 ms SLO, measure the actual rate of `T > 1000 ms` and error budget rather than relying on one percentile.

### 3.4. Real Models Must Break Down Request Steps

An HTTP request can consist of:

\[
T_{\text{request}} =
T_{\text{queue}} + T_{\text{auth}} + T_{\text{cache}} +
T_{\text{source-if-needed}} + T_{\text{mapping}} +
T_{\text{response}} + T_{\text{other}}.
\]

This is an intuitive diagram for **a sequential path**. When steps run in parallel, actual total time follows the **critical path**, not the sum of all span durations. If the cache HITs in `T_cache` while `T_auth` or `T_other` dominates, a high HIT rate will not make the request fast.

### 3.5. Cache HIT Latency Also Has a Tail Distribution

For example, a Redis GET is mostly 2 ms yet occasionally hits 150 ms due to reconnects or pool queueing. On a GET HIT, the app still records `cache.outcome=hit` while API p99 climbs. You need at least:

~~~text
API p50/p95/p99 by route
API p95/p99 conditioned on cache path
cache logical lookup p95/p99
Redis GET client RTT p95/p99
JDBC/source p95/p99
source fallback p95/p99
timeouts/errors/retries
~~~

A "HIT count" metric does not replace a histogram for `T_hit`.

### 3.6. Never Mix Percentiles Across Routes, Nodes, or Windows Arbitrarily

Node B having 100,000 fast requests does not improve checkout p99 on Node A just because an aggregate dashboard blends them. Never average two per-node p99s: percentiles are not linear like counts. Aggregate **histograms with compatible bucket boundaries** or appropriate raw observations by route/status/window while preserving true traffic weights.

A long-window p99 can mask a 5-minute TTL avalanche; monitor short-window burn rates, p99 by deployment version, and end-user region.

### 3.7. Do Not Mistake Sampled Traces for the Full Distribution

Traces sampled at 1% or intentionally tail-sampled can favor slow or errored requests. Use them to see **why a request was slow**, not 20 traces to compute system-wide HIT rate or p99. Use request metrics and histograms counting every observation by design.

## 4. Cache HITs Also Have Costs: RTT, Decoding, Contention, and GC

### 4.1. Caffeine HIT and Redis HIT Have Different Cost Paths

~~~mermaid
flowchart LR
    APP["Spring Boot JVM"] --> L1{"Caffeine in-process"}
    L1 -- HIT --> RES["Return DTO"]
    L1 -- MISS --> L2{"Redis over network"}
    L2 -- HIT --> DEC["Decode / validate"]
    DEC --> RES
    L2 -- MISS --> SRC[("Source DB or HTTP")]
    SRC --> L2
~~~

A **Caffeine HIT** usually avoids the network yet still pays key/hash computation, lookup, internal synchronization, validation, and sometimes downstream object/JSON creation. A **Redis HIT** requires at least one remote read operation (or pipeline step), involving connection acquisition, RTT, Redis command execution, byte transfer, decoding, and DTO conversion.

Defining HIT without recording the tier invites misjudgment:

~~~text
Request R1:
  Caffeine HIT              0.08 ms
  DTO mapping               2.0 ms

Request R2:
  Caffeine MISS             0.08 ms
  Redis GET                15.0 ms
  JSON deserialize         20.0 ms
  DTO mapping               2.0 ms

Both R1 and R2 are "cache-served" requests,
but R2's path costs more than 10x R1's.
~~~

Numbers are illustrative only. Never assume Caffeine has fixed latency: object contention, heap pressure, or JVM GC can slow the local path as well.

### 4.2. Sequential Round Trips Can Wipe Out Gains

An endpoint needs 30 independent fields and the implementation calls Redis `GET` 30 times **sequentially**:

\[
T_{\text{network floor}}\approx N_{\text{round trips}}\times RTT.
\]

If observed RTT is around 2 ms, 30 trips alone approach 60 ms before counting decoding or logic; this is an order-of-magnitude estimate, not a strict upper or lower bound under congestion, pipelining, or parallelism.

~~~text
Implementation A:
  for 30 keys:
      Redis GET(key)  // 30 sequential awaits

Implementation B:
  Redis MGET(keys)    // fewer round trips when topology allows

Implementation C:
  redesign DTO/cache unit for actual access pattern
~~~

`MGET`/pipelining carries payload overhead, command/server CPU cost, and Redis Cluster hash-slot/topology constraints depending on the client. Reducing round trips helps request latency yet can make cached values too large or updates too coarse; measure and balance.

### 4.3. Big in Bytes and Big in Object Graph Are Not the Same

A 2 MiB Redis HIT value can:

- Spend significant network transfer time.
- Burn CPU on decompression, decryption, or deserialization.
- Allocate many Java objects and collections on the heap.
- Force the garbage collector to process a larger live set or allocation churn.
- Cost serialization time again when returning HTTP JSON.

A large DTO from Redis is not guaranteed to beat an optimized DB query selecting a few columns. Measure **serialized size p50/p95/p99**, decode duration, allocations/GC, Redis egress, and API response size. When needed, store **small use-case-specific projections** instead of caching whole ORM entity graphs.

### 4.4. Connection Pool Wait Can Make Redis HITs Very Slow

~~~text
cache.lookup total                     190 ms
  Redis client connection wait         150 ms
  Redis network / command               25 ms
  Deserialize + validate                15 ms
Result: cache HIT
~~~

If Redis server processing is fast, scaling Redis CPU will not fix a 150 ms wait for a connection. Check client pool pending counts, max connections, thread scheduling, timeouts, and network. Do not raise connection counts without bound: Redis server limits, file descriptors, memory, and total JVM counts also constrain capacity.

### 4.5. Redis Cluster and Failover Affect the HIT Tail

On Redis Cluster, clients can hit `MOVED`/`ASK` redirects, topology refreshes, or reconnects. During failover, a logical HIT may retry and take hundreds of milliseconds; some requests will ERROR and fall back. Measure **Redis client command p99**, redirects/retries/timeouts, and server latency separately. Some commands after errors can have indeterminate outcomes (especially writes), requiring proper retry/idempotency handling.

### 4.6. Caffeine L1 Can Slow Down JVM GC

A large Caffeine cache holds many DTO object graphs on the heap:

~~~text
many cached Java objects
  -> larger retained heap / live set
  -> GC work or memory pressure
  -> occasional long pauses / allocation stalls
  -> API tail latency rises even on L1 HIT
~~~

Looking only at `cache.stats().hitRate()` does not reveal retained heap, object allocation, CPU, or GC pauses. Measure heap used, GC pause histograms, allocation rates, evictions, Caffeine `maximumSize`/`maximumWeight`, DTO sizes, and response latencies. Never assume all GC collectors share the same pause profile; test on the real runtime.

### 4.7. L1 Caches Do Not Auto-Invalidate When Redis Changes

If Redis already holds Product42 rev11 while JVM A's Caffeine L1 still holds rev10, a very fast L1 HIT still **fails freshness**. Adding L1 purely to raise HIT rate can accidentally hide coherence bugs. Verify L1 TTL/size, invalidation subscribers, required revision watermarks, and reconnect policies rather than just speed.

### 4.8. Instrumentation Itself Has Overhead

A Caffeine HIT code path taking a few microseconds can slow down noticeably if it builds tracing spans or JSON logs containing raw keys **on every HIT** at 100,000 QPS. Use counters, appropriate Observation sampling, and low-cardinality aggregated tags, keeping only spans useful for diagnosis. Avoid logging full cache values, user IDs, bearer tokens, or per-key labels.

## 5. A Dependency HIT Still Leaves Plenty of Request Work

### 5.1. Caching One Function Is Not Caching the Whole Endpoint

~~~mermaid
flowchart TD
    REQ["HTTP GET /checkout/summary"] --> AUTH["Authorization / tenant context"]
    AUTH --> PR["ProductCard cache HIT"]
    PR --> INV["Inventory service HTTP call"]
    INV --> TAX["Tax service HTTP call"]
    TAX --> PAY["Discount/price validation DB"]
    PAY --> SER["Response mapping and JSON"]
    SER --> RET["HTTP response"]
~~~

If the ProductCard cache hits 99.8% yet `InventoryService` p99 = 600 ms, ProductCard caching alone cannot pull API p99 down to 20 ms. It eliminates only **one slice of request cost**. For authorization, availability/pricing, and fresh data, the other calls can also be **mandatory**.

### 5.2. Amdahl's Law Sets Realistic Expectations

If, prior to caching, the cacheable portion accounts for fraction \(f\) of total latency **on a sequential path**, and that portion speeds up by factor \(s\):

\[
S \approx \frac{1}{(1-f)+f/s}.
\]

For example, if the cached work was only 20% of total time (`f=0.2`) and a HIT makes that part 10x faster (`s=10`):

\[
S \approx \frac{1}{0.8+0.2/10} \approx 1.22.
\]

End-to-end speedup is only about 22%, **even when the cache is very fast**. This formula is a directional model, not a substitute for measurements under parallel operations, queueing, CPU contention, and latency distributions.

### 5.3. One Request Can Depend on Multiple Cached Items

~~~text
GET /home:
  cache categories    HIT
  cache promotion     HIT
  cache preferences   HIT
  cache recommendations MISS -> vendor timeout
~~~

There are 3 HITs and 1 MISS in a single request: lookup HIT rate is 75%, yet the request is still slow due to one dependency. If one component has a 95% HIT probability independent of 9 other components, the probability that **all 10 HIT together** is roughly \(0.95^{10}\approx 59.9\%\). Strict independence rarely holds (TTL/warm-up introduce correlation), yet the math shows high per-lookup hit rates do not guarantee the end-to-end path avoids the source.

### 5.4. Sequential Dependencies and Parallel Fan-Out

With 3 sequential calls of 50 ms each, total time is near 150 ms; running them in parallel can drop near max(50,50,50) plus coordination overhead. Yet parallel fan-out also raises downstream concurrency and lets a single very slow branch dominate response time.

Tracing should expose the **critical path** rather than summing all span durations or assuming subtracting one Redis GET from a waterfall lowers p99 by that exact duration.

### 5.5. CPU Bottlenecks Stay Slow Despite Cache HITs

Commonly overlooked components:

- Spring Security filter chains, JWT parsing, or resource-level permission checks.
- JSON encoding, gzip compression, Jackson mapping, and validation.
- Large response transfers over client/mobile networks.
- Thread pool saturation or blocked event loops.
- Lock contention inside business services or cache adapters.
- JPA lazy loading even when the main DTO was cached.
- Container garbage collection or CPU throttling.

When HIT rate rises yet API p99 stands still, inspect the p99 breakdown and CPU/GC/network instead of raising TTLs.

### 5.6. A Cache HIT May Require Extra Permission or Version Checks

If cached data belongs to a tenant or permissions change frequently, the system may need an authoritative entitlement check **before serving**. That work is mandatory for correctness. Never strip out authorization steps for speed because DATA_CACHING goals include **correctness**, not just response time.

A response counted as a HIT that returns another tenant's DTO is a security incident, not a fast success path.

### 5.7. User-Facing Latency Can Differ From Application Latency

An API server span finishes in 20 ms while the end user receives the full JSON after 500 ms due to TLS, network, or client parsing. If UX is the requirement, pair Real User Monitoring or synthetic user journeys with server-side metrics; never use hit rate or server p99 to claim every user globally sees fast responses.

## 6. Rare Yet Correlated MISSes: TTL Avalanches and Cache Stampedes

### 6.1. A Low Overall MISS Rate Does Not Say When MISSes Happen

Assume 1 million requests in an hour with 99% HIT. The 10,000 MISSes could be spread evenly at 2.8/s, or **concentrated in 5 seconds** due to a namespace-changing deploy, a Redis restart, or synchronized TTL expirations. In the burst case:

\[
\text{MISS arrival rate} \approx 10000/5 = 2000\text{ requests/s}.
\]

A DB capable of only 200 source reads/s will overload even though hourly MISSes are just 1%. This explains why an hourly average hit-rate dashboard stays green while API p99 spikes red for a few minutes.

### 6.2. Same-Key vs. Many-Key MISSes Cause Different Overloads

**Same hot key:** 1,000 concurrent requests MISS Product42. Without per-key coalescing, many duplicate source loads run for Product42.

**Many keys:** 1,000 requests MISS 1,000 distinct keys. Per-key single-flight does not reduce global source concurrency.

~~~text
Per-key protection:
    limit duplicate loads for key K

Global source protection:
    limit total in-flight source operations
    across keys, JVMs, partners and DB pools
~~~

Verify both **single-flight/locks** and **bulkheads/rate limiters**; a per-key Redis lock is not a system-wide cure when many keys go cold together.

### 6.3. Local Mutexes Are Not Distributed Locks

~~~text
JVM A: local mutex(Product42) -> one loader in A
JVM B: local mutex(Product42) -> one loader in B
JVM C: local mutex(Product42) -> one loader in C
~~~

Three concurrent source loads can still run. `@Cacheable(sync = true)`, `synchronized`, or Caffeine local caches do not automatically enforce one loader across JVMs. When distributed coordination is required, choose an explicit protocol and test multi-process execution. Redis leases/locks must also handle expiry, ownership, and stale writers via fencing/generations where correctness requires.

### 6.4. Synchronized TTLs, Cold Deploys, and Eviction Bursts

Scenarios to measure:

| Event | Observed HIT Rate | Hidden Impact |
| --- | --- | --- |
| Fixed TTL on many keys together | Sharp drop in a short window | Source MISS surge |
| Rolling deploy changes cache prefix/schema | New namespace is all MISS | Extra DB load, memory v3+v4 |
| Redis evicts due to `maxmemory` | HIT drops or key churn | Frequent reloads, higher p99 |
| Redis restart/failover | GET errors, re-warming | Retry/fallback storm |
| Caffeine JVM restart | L1 cold, Redis L2 warm | Extra network RTT per read |
| Hot group invalidated | Concurrent MISS across keys | Fan-out refresh, pool saturation |

TTL jitter spreads out expirations, yet **must not extend freshness bounds beyond contract**. Pre-warming must bound rate/concurrency instead of reading the entire source at once.

### 6.5. Small Load Increments Can Cause Non-Linear Queueing

As request rate nears service capacity, queueing latency often shoots up sharply; a small burst of MISSes can push the DB pool into saturation. Never argue "a 1% load increase only raises p99 by 1%."

In an idealized M/M/1 model with \( \rho=\lambda/\mu<1 \), mean time in system is \(E[T]=1/(\mu-\lambda)\). As \(\lambda\) approaches \(\mu\), latency climbs steeply. **Real systems are rarely pure M/M/1**, yet the design principle is to measure capacity headroom, queue depth, p99, and admission rejections alongside MISS bursts.

### 6.6. Be Careful With Stale-While-Revalidate and Fallbacks

Controlled stale serving can shield the source in some public use cases, provided:

- Values match tenant/scope and pass validation.
- Absolute stale bounds align with business rules.
- Stale permission or checkout state is not served when disallowed.
- Background refreshes enforce concurrency/rate limits.
- Source outages are not hidden by reporting cache HIT without marking staleness.

A system returning 100% stale values during a Redis outage might show 100% "HIT" while **failing freshness or correctness**.

## 7. Aggregate HIT Rates Hide Which User Segments Are Slow

### 7.1. One System-Wide Number Can Mask a Critical Route

Assume each request performs one logical cache lookup:

| Route | Requests/hr | Usable HIT | API p99 |
| --- | ---: | ---: | ---: |
| `GET /public/categories` | 900,000 | 99.9% | 30 ms |
| `GET /products/{id}/card` | 90,000 | 95% | 180 ms |
| `GET /checkout/summary` | 10,000 | 20% | 2,000 ms |

Overall hit rate weighted by request count:

\[
h = \frac{900000(0.999)+90000(0.95)+10000(0.20)}{1000000} = 98.66\%.
\]

A dashboard might report **98.7% HIT**, yet critical checkout requests have a 2-second p99. This is **aggregate metrics hiding a degraded segment**. Numbers are illustrative, not benchmarks. If a request looks up multiple keys, do not use the request-weighted formula above without adjusting the denominator.

### 7.2. Never Average HIT Percentages Across Nodes

~~~text
JVM A: 900 hits / 1000 lookups = 90%
JVM B: 99 hits / 100 lookups = 99%
~~~

Global hit rate:

\[
h_{\text{global}}=\frac{900+99}{1000+100}\approx90.82\%.
\]

Do not take \((90+99)/2=94.5\%\). **Sum the counters first, then divide**, using identical outcome definitions. Percentiles similarly cannot be combined via arithmetic means; aggregate histograms or all-request observations instead.
This is **traffic-weighted aggregation** by actual per-node lookups; never let a low-traffic node carry the same weight as a node handling millions of requests.

### 7.3. Hot Keys Mask Long-Tail MISSes

Traffic is usually skewed: a few hot keys generate most HITs while tens of thousands of cold keys continuously MISS.

~~~text
Top 1% hot keys:
    80% requests, near-100% cache HIT

99% remaining keys:
    20% requests, frequent MISS
    some expensive source queries
~~~

Monitor by request class, bounded-cardinality popularity buckets (hot/warm/cold), and value-size buckets. Keep raw `productId`, Redis keys, or user IDs out of metric labels.

### 7.4. Large Tenants Can Mask Small Tenants

A large tenant with a stable hot set can pull system-wide HIT rate to 99%, while small tenants suffer frequent cold MISSes and poor API p99. To evaluate fairness, use synthetic tenants with dedicated working sets, permitted tenant classes/tiers, and protected audits when investigating a single customer. **Never expose sensitive tenant IDs in telemetry labels.**

### 7.5. New Nodes After Rollout Have Cold L1s

Scaling from 3 to 20 JVMs leaves new nodes with empty Caffeine L1s, hitting Redis L2 more often. Cluster-wide hit rate may dip only slightly, yet users routed to new nodes pay extra network RTT and decoding. Track latency and hit rate by instance/build with clear lifecycle context rather than assuming cluster aggregates represent every node.

### 7.6. Long Measurement Windows Mask Short Outages

Counters accumulated since startup can display 99.5% HIT even when the last 5 minutes dropped to 60% after a namespace change. Compare **5-minute vs. 1-hour** rates, source QPS, Redis errors, API p99, and error-budget burn rate. In Prometheus, compute rates from monotonic counters over windows rather than dividing mismatched lifetime counts across restarts.

### 7.7. Do Not Cache Errors Just to Raise HITs

An implementation that accidentally caches timeouts, `429`, `503`, or semantically wrong negative results makes subsequent requests "HIT" and cuts source calls. That is not an optimization. Negative caching belongs only to source-confirmed absence/`NOT_FOUND`, properly scoped by tenant/permissions with a contract-compliant TTL. Classify `NEGATIVE_HIT` separately from `HIT_VALID`.

## 8. Green HITs With Wrong Data: Freshness and Access Control Are Independent of Speed

### 8.1. A Redis HIT Does Not Know the DB Just Changed

~~~text
T0: Redis Product42 rev10, TTL 120s remaining.
T1: DB commits Product42 rev11.
T2: Redis GET returns rev10 (HIT).
T3: Application returns rev10.
~~~

Redis TTL only bounds key age since insertion; it does not know the source updated. If business rules allow at most 5 seconds of staleness, a Redis HIT of rev10 past that bound is a **correctness failure** despite low latency. Proper after-commit invalidation, revision validation, and coherence are required.

### 8.2. Tenant Scope Collisions Are Security Incidents, Not Successes

~~~text
Tenant t17, Product42: 129000 VND
Tenant t18, Product42:  99000 VND

Incorrect key:
    product:42

Scoped key:
    product:<trustedTenant>:42:<locale>:<currency>
~~~

If A warms the key and B reads it, B can receive A's price due to missing scope. The system may show near-100% HIT while leaking contract pricing. Keys must incorporate **trusted tenant context** and any request dimensions affecting representation. Authorization must run **before a cache HIT**; in Spring proxy mode, `@Cacheable` method bodies can be skipped on HIT, so never place the sole authorization check inside that body.

### 8.3. Stale-Fill Can Still Happen After Invalidation

~~~mermaid
sequenceDiagram
    participant A as Loader A
    participant DB as Source DB
    participant B as Writer B
    participant R as Redis
    A->>R: GET -> MISS
    A->>DB: Load rev10
    DB-->>A: rev10
    Note over A: Pause before PUT
    B->>DB: Commit rev11
    B->>R: DEL and advance generation
    A->>R: SET rev10
    Note over R: Old value resurrected if unguarded
~~~

Use deterministic barriers across two JVMs to reproduce this. Where correctness demands it, check generation/source revision and perform atomic PUTs in Redis; also verify the final HTTP response **never returns rev10 after a rejected PUT** if stale responses are disallowed.

### 8.4. Caffeine L1 Does Not Automatically See Redis Invalidation

A completed Redis DEL does not automatically remove Caffeine L1 entries on other JVMs. L1 can still HIT rev10 without calling Redis. You need coherence/version gates, invalidation subscribers with reconnect policies, or TTLs short enough for the contract. Redis Pub/Sub does not replay missed messages to offline subscribers; missed events can produce fast yet stale HITs.

### 8.5. Stale-if-Error Must Have Hard Boundaries

For public metadata, controlled stale serving may be acceptable during source errors, provided the value matches tenant/permission scope, passes validation, and has not exceeded its stale limit. For payments, checkout prices, and recently revoked permissions, serving stale data is usually unacceptable.

~~~text
entry.createdAt
entry.freshUntil
entry.staleUntil
entry.sourceRevision
requiredRevision
authorizationContext
~~~

Distinguish `HIT_VALID`, `HIT_STALE_ALLOWED`, `HIT_STALE_REJECTED`, and `CACHE_ERROR`. If Redis returns bytes that fail decoding, never treat them as a servable stale value.

### 8.6. Raising TTL for Higher HITs Has Tradeoffs

Longer TTLs typically boost HITs and lower source loads, yet also extend stale residency, increase memory retention, and raise reliance on invalidation. Overly short TTLs cause MISS bursts and stampedes. Choose TTL based on source update frequency, freshness SLO, cache/source latency, size/eviction, invalidation reliability, and source budgets.

### 8.7. When HIT Is a Positive Indicator

HIT rate supports a positive conclusion only when backed by evidence that:

1. HIT means **usable, authorized, and sufficiently fresh**.
2. API p95/p99/p99.9 improve under an equivalent workload.
3. Source QPS/chargeable calls decrease.
4. Zero stale/tenant leakage violations occur.
5. Redis/Caffeine RAM, CPU/GC, network, and storage costs stay within budget.
6. Redis outage, expiry, and deployment scenarios do not cause overloads or correctness bugs.

If any of these fail, fix the root cause instead of chasing a few extra percentage points of HIT.

## 9. Caffeine, Redis, and Spring Cache: Optimize the Actual Path

### 9.1. Decide Based on Bottlenecks, Not HIT % Alone

~~~mermaid
flowchart TD
    S["Poor API p99 despite high cache HIT"] --> P{"Which path?"}
    P -- "Caffeine L1 HIT" --> L1["Heap, GC, validation, CPU"]
    P -- "Redis L2 HIT" --> L2["Network RTT, pool wait, decode"]
    P -- "Cache MISS" --> M["Source DB/HTTP, retries, stampede"]
    P -- "HIT with remaining dependencies" --> D["Auth, other SQL, serialize response"]
    L1 --> V["Verify correctness and total cost"]
    L2 --> V
    M --> V
    D --> V
~~~

If Redis GET is 3 ms while JSON decoding takes 40 ms, scaling Redis CPU will not solve the main issue. If API p99 is driven by source MISSes, increasing Caffeine size on a node already at 99% L1 HIT may help little. Identify the **critical path** before changing TTL, capacity, or topology.

### 9.2. Caffeine: hitRate Does Not Measure GC or Freshness

~~~java
Cache<ProductKey, ProductCard> local = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .recordStats()
    .build();

CacheStats stats = local.stats();
double hitRate = stats.hitRate();
long evictions = stats.evictionCount();
~~~

This example uses Caffeine APIs assuming proper imports. `hitRate()` is a cache-provider statistic; it does not confirm tenant/permission validation or API latency. `maximumSize` bounds entry count, **not exact Java retained heap bytes**. `maximumWeight`/`weigher` can estimate weight, yet still does not enforce a hard process memory cap.

Measure Caffeine lookup duration, allocations, GC pause histograms, retained heap, and evictions; an oversized L1 can raise hit rate while degrading tail latency.

### 9.3. Redis Command Success Is Not a Usable HIT

~~~text
Redis GET success, result=bytes -> raw HIT
   |
   +-> decode failed -> invalid/error
   |
   +-> validated tenant/revision/freshness?
          |
          +-> no -> unusable, reject/refresh
          +-> yes -> usable HIT
~~~

Redis client spans measure command/RTT; the application adapter measures logical HIT/MISS/INVALID/ERROR. Monitor `used_memory`, `evicted_keys`, `expired_keys`, Redis GET p99, bytes/operation, pool wait, and decode time. Never convert I/O timeouts into MISS without recording an error.

### 9.4. Spring @Cacheable Can Skip the Method Body on HIT

~~~java
@Service
class ProductCardCache {
    private final ProductRepository repository;

    ProductCardCache(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productCard",
               key = "#p0 + ':' + #p1")
    public ProductCard load(String trustedTenant, long productId) {
        // HIT through Spring proxy does not run this body.
        return repository.loadCard(trustedTenant, productId);
    }
}
~~~

Imports, bean configuration, and validation are omitted for brevity. Authentication and resource authorization must run **before calling through the caching proxy**, not only inside the method body; keys need trusted tenant plus locale/currency/projection if output depends on them. Spring proxy mode also has the self-invocation pitfall: `this.load()` can bypass caching advice.

### 9.5. sync=true Does Not Coordinate Multiple JVMs by Default

~~~java
@Cacheable(cacheNames = "productCard", sync = true,
           key = "#p0 + ':' + #p1")
public ProductCard load(String tenant, long id) {
    return source.load(tenant, id);
}
~~~

`sync=true` asks the provider to synchronize loading per implementation capabilities and semantics. **Do not assume it acts as a distributed mutex across all Spring Boot JVMs.** Caffeine coalescing is JVM-scoped; `RedisCacheManager`/`RedisCacheWriter` behavior depends on version, config, and load path. To prevent cross-JVM stampedes, test two processes sharing Redis, measure global source requests, and use coordination + version guards if the contract demands it.

### 9.6. Evict Does Not Make DB and Redis Transactions Atomic

A write transaction can evict cache before the DB commits; another reader MISSes, loads the old DB revision, and PUTs it back just as the writer commits. Having both `@Transactional` and `@CacheEvict` does not make the two systems atomic.

~~~text
A starts source load -> reads rev10.
B commits rev11 and invalidates cache.
A attempts cache PUT rev10.
Expected: old generation/source revision rejected.
~~~

After-commit invalidation/transactional outbox and generation guards help, yet event lag, missed events, and final response correctness still matter. Measure invalidation lag and stale-fill rejections, not only Redis DEL counts.

### 9.7. Do Not Enable Caffeine L1 + Redis L2 for Every Region Out of Habit

L1 avoids Redis RTTs yet multiplies memory by JVM count, complicates TTL/invalidation, and can hold stale data after Redis L2 updates. For heavily read public data, L1 can be very worthwhile; for authorization or checkout state, correctness contracts may forbid it.

Before adopting two tiers, measure **L1 HIT p99**, **L2 HIT p99**, source QPS, Redis/network cost, JVM heap/GC, and missed-invalidation/reconnect tests. Do not compare local JVM HIT ratios alone.

### 9.8. Align Cache Granularity With Access Patterns

If an endpoint only needs 5 out of 40 fields in a Product DTO, caching a small projection cuts Redis bytes, decode allocations, and response mapping. Conversely, splitting every field into its own key can cause 40 sequential Redis GETs, yielding high HITs alongside slow requests. Size cache units around fields read and invalidated together, then verify with traces and benchmarks.

### 9.9. CacheErrorHandler Can Turn a Redis Outage Into a DB Flood

When Spring's `CacheErrorHandler` swallows GET errors so the business method falls through to the source, a Redis outage can trigger 100% source fallback. If dashboards only count **successful GETs** in hit rate, errored requests drop out of the denominator and the HIT ratio can still look high.

~~~text
cache.lookup outcome = hit | miss | invalid | error
source.fallback admission = accepted | rejected
source.load outcome = success | failure | timeout
~~~

Record cache errors separately from MISS and bound fallbacks against a global source budget. Never store cache exceptions or HTTP 5xx responses as valid values; cache PUT/EVICT errors also need explicit error policies, especially post-commit.

### 9.10. Optimizations Must Not Merely Shift the Bottleneck

Cutting Redis round trips via batching can inflate payloads/memory; enlarging Caffeine reduces Redis calls yet creates GC tails; stretching TTLs lowers DB QPS yet raises stale violations. Every change should record before/after metrics across API latency, source consumption, RAM, network, correctness, and ops cost. Declare success only when the **end-to-end budget** improves.

## 10. Metric Design: Measure Cache Paths and API Latency Together

### 10.1. Outcome Taxonomy Must Distinguish Enough States

Suggested outcome set:

| Outcome | When Recorded? | Counts as Usable HIT? |
| --- | --- | --- |
| `hit_valid` | DTO exists, decodes/validates cleanly, served | Yes |
| `hit_stale_allowed` | Validated, served stale within contract | Track separately, never blind-merge |
| `hit_stale_rejected` | Entry exists yet exceeds freshness | No |
| `miss` | Key absent or TTL expired | No |
| `negative_hit` | Authoritative NOT_FOUND with valid TTL/scope | Separate category |
| `decode_invalid` | Bytes present yet codec/schema/value failed | No |
| `scope_mismatch` | Tenant/permission context wrong | No, security alert |
| `io_error` | Redis timeout/network/auth command error | No |
| `fallback_rejected` | Source budget exhausted | No |
| `source_loaded` | Loaded from source | Not a cache HIT |

Never use `error.message` or raw keys as metric tags: unbounded cardinality and data-exposure risks apply. Keep outcomes to a fixed enum and cache name/tier/route to an allowlist.

### 10.2. A Minimal Metric Matrix That Explains Latency

| Logical Metric | Required Dimensions | Answers |
| --- | --- | --- |
| API request count | route, status class, deployment version | How many real requests? |
| API duration histogram | route, status class, outcome path | How do HIT/MISS affect p99? |
| Logical cache lookup count | cache name, tier, outcome | How many usable HIT/MISS/ERROR? |
| Cache lookup duration histogram | tier, outcome | Is HIT itself slow? |
| Redis command duration | operation, status, node class | Which RTT/client path is slow? |
| Cache decode duration/bytes | cache, codec class, size bucket | Is value size/CPU problematic? |
| Source load count/duration | source, outcome, retry class | Actual DB/vendor work |
| Pool queue/wait | Redis client, JDBC, HTTP outbound | Which connection pool is backed up? |
| Single-flight wait | leader/waiter, result class | Are stampedes coalesced? |
| Stale/tenant violations | safe category only | Is correctness holding? |
| Memory/GC/evictions | JVM/Redis tier | How much capacity does cache cost? |

These names represent a **telemetry model**, not a promise of exact auto-exported names in any Spring Boot/Micrometer version. Choose histogram buckets matching SLOs (e.g., 5, 10, 25, 50, 100, 250, 500, 1000, 2000 ms), noting accuracy and cost depend on registry and workload.

### 10.3. Instrumenting Logical Outcomes in Java

When using Spring Cache directly, an adapter can measure lookups without exposing raw keys:

~~~java
final class ObservedCardCache {
    private final org.springframework.cache.Cache cache;
    private final MeterRegistry registry;

    ObservedCardCache(
            org.springframework.cache.Cache cache,
            MeterRegistry registry) {
        this.cache = cache;
        this.registry = registry;
    }

    ProductCard find(String canonicalKey) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "error";
        try {
            ProductCard candidate =
                cache.get(canonicalKey, ProductCard.class);
            if (candidate == null) {
                outcome = "miss";
                return null;
            }

            // Illustrates lookup only.
            // Production must validate tenant, revision, freshness.
            outcome = "hit_valid";
            return candidate;
        } catch (RuntimeException ex) {
            outcome = "io_or_decode_error";
            throw ex;
        } finally {
            sample.stop(Timer.builder("cache.logical.lookup")
                .tag("cache", "productCard")
                .tag("tier", "redis")
                .tag("outcome", outcome)
                .register(registry));
        }
    }
}
~~~

This snippet illustrates Micrometer `Timer.Sample` and requires imports plus cache/meter beans. `hit_valid` in code is **only accurate if validation truly ran**; otherwise rename it `hit_candidate` and confirm validity at a higher boundary. Do not catch all errors and simulate MISS. `cache.logical.lookup` measures the lookup **rather than the whole HTTP request**; maintain a separate server duration metric.

Set the `tier` tag to match the actual provider: tagging a Caffeine-backed CacheManager as `redis` corrupts telemetry. With multiple tiers, instrument each layer cleanly alongside one end-to-end API path outcome.

### 10.4. With @Cacheable, Outcome Instrumentation Must Sit in the Right Place

~~~text
HTTP controller/facade span
  └─ Spring caching interceptor
      ├─ Cache.get -> HIT -> return without method body
      └─ MISS -> invoke @Cacheable method body
            └─ Source load
~~~

If you only increment `cache_hit_total` **inside the method body**, you will only observe MISSes because the method body skips on HIT. Use a custom `Cache` wrapper/decorator, instrument the cache abstraction, or use an explicit cache-aside adapter when tracking logical outcomes. Even `@Observed` on a method needs proper AOP integration/scope and may miss HITs depending on advice order. Test through the Spring-managed proxy rather than trusting annotations by inspection.

### 10.5. Record the Full Request Path, Not Just Individual Lookups

For instance, use a **bounded path classification** at the facade:

~~~text
cache.path = l1_hit
cache.path = l2_hit
cache.path = source_miss
cache.path = source_fallback
cache.path = stale_allowed
cache.path = rejected_error
~~~

If a route has multiple cached dependencies, a single tag can be ambiguous; record `critical_dependency_path` or a bounded feature-specific label instead. Never concatenate 100 keys/outcomes into a metric label.

### 10.6. Use Histograms Instead of Summary Averages Alone

Minimum panels:

- API response duration p50/p95/p99 by route and success/error.
- Latency conditioned on `L1_HIT`, `L2_HIT`, `MISS_SOURCE`, `CACHE_ERROR_FALLBACK`.
- Cache lookup HIT duration p95/p99 and Redis GET duration p95/p99.
- Actual source calls/s, max in-flight, rate-limited/rejected counts.
- Cache freshness violation counts and age buckets.
- Redis memory/eviction/expired counters and JVM GC pauses.

A dashboard with only `hit_ratio` and `average_response_time` routinely misses p99, skew, and correlated spikes.

### 10.7. Exemplars and Traces Complement Histograms

Exemplars (when supported by the metrics backend/registry) let you jump from a latency histogram bucket directly to a sampled trace of a corresponding request. The trace waterfall exposes Redis client waits, decoding, JDBC pool waits, source retries, or response serialization.

However, an exemplar is **a sample**, not automatically representative of p99; a tail-sampled error trace carries selection bias. Use metrics for frequency, traces for critical paths, and logs/profilers for deep inspection. Keep raw keys and PII out of trace attributes and exemplars.

### 10.8. HTTP/Header Response Caching Is a Separate Layer From Spring/Redis

An API might be served by a CDN HIT before a request ever reaches Spring Boot. If user-facing p99 is measured at the edge while application cache metrics only count requests hitting origin, the two denominators differ. Separate **HTTP CDN cache**, browser cache, and backend Caffeine/Redis caches; never cite "99% origin HIT" to claim all edge request distributions are fast.

For personalized responses, shared HTTP caching is never a casual trick to boost HITs: caching with the wrong scope is a security failure. Apply proper `Cache-Control` policies and check end-user performance separately.

## 11. Testing Properly: Does Raising HIT Rate Actually Speed Up the API?

### 11.1. Start With a Falsifiable Hypothesis

Avoid vague goals like "increase cache HIT from 95% to 99%." Instead state:

> At 10,000 requests/s with fixed key distribution, payload sizes, and write rate, adding Caffeine L1 with a max 30-second TTL will reduce `GET /products/{id}/card` API p99 from 180 ms to under 100 ms, cut Redis GET/s by at least 50%, keep source QPS within budget, produce zero stale/tenant violations, and keep JVM heap below the configured cap.

This hypothesis can fail. That is a strength: the team can see **why** the change fell short instead of declaring "HIT looks good so we're done."

### 11.2. Establish a True Baseline Before Changing Anything

At least three configurations:

| Arm | Cache Path | What to Measure |
| --- | --- | --- |
| A | No cache for the dependency under test | Source QPS, API latency, CPU/DB costs |
| B | Redis L2 only | Redis GET/SET, serialized bytes, API p99 |
| C | Caffeine L1 + Redis L2 | L1/L2 HIT, heap/GC, freshness, API p99 |

Do not strip authorization or shrink response payloads in B/C and present the result as a pure cache win. Hold offered load, request mix, source data, DB indexes, source RTT, JVM count, authentication, response sizes, and instrumentation policy constant.

### 11.3. Separate Cold Start, Warm Steady State, and Expiry Bursts

A test run only after a 30-minute warm-up yields high HITs and misses:

- Node starts/restarts with cold L1.
- Redis restarts or cold prefixes during rolling deploys.
- 10,000 keys expiring on the same TTL boundary.
- Group-based update invalidations.
- Source API returning `429`/timeouts.
- Redis cluster failovers or network jitter.
- Caffeine evictions under memory pressure.
- New tenants whose working set is cold.

Measure each window separately; report **cold p99, steady-state p99, expiry p99, and recovery p99**. If steady state is fast yet every deploy makes checkout slow for 10 minutes, you cannot claim "the system is always fast."

### 11.4. Workload Skew Strongly Drives Hit Rate

Build reproducible datasets and seeds:

~~~text
W1: One hot key (Product42).
W2: Top 100 hot keys (skew).
W3: 10,000 keys following a Zipf-like distribution.
W4: Uniform random key access.
W5: Mixed tenants, locale and currency.
W6: 20% writes, 80% reads.
W7: Payload p50/p95/p99 size differences.
~~~

A tiny cache can HIT 99.9% on W1 yet < 10% on W4. Never extrapolate production behavior from an easy key set; measure real access distributions under privacy controls.

### 11.5. Record Offered Load Independently of Completed Throughput

When the source overloads, closed-loop load generators naturally throttle their own request rate while waiting on responses, making dashboard throughput appear steady. Record **offered rate, completed rate, queue depth, and rejected/timed-out requests**. Blocking requests in a source pool for 5 seconds just so "source QPS stayed flat" is not a victory.

### 11.6. Measure p99 With Enough Samples and Reasonable Confidence

With 100 requests, p99 is nearly the single slowest request and highly noisy; with millions of requests, histograms stabilize yet still involve bucket resolution, routing skew, and correlation. Do not announce a 5 ms p99 win over 30 ms of background GC/network jitter without repeated runs or adequate sample counts. Report sample count, time window, confidence/variability, and error count.

When requests time out, **never drop them from the latency distribution to report a prettier p99**: analyze timeout/error rates and request deadline SLOs separately. Early rejection yields low latency while failing availability.

### 11.7. Two-Process Tests Expose the Local-Single-Flight Illusion

A 100-thread test inside one JVM can show just one source load thanks to Caffeine local coalescing. Across two JVMs A and B, the same hot key can trigger two loads on a Redis MISS. Use shared Redis, a shared source stub/counter, and deterministic barriers:

~~~text
JVM A and JVM B concurrently GET Product42.
L1/L2 cold; source stub blocks loader(s).
Driver observes requests entering cache path.
Release source loader gate.
Assert actual global source calls and p99.
~~~

Do not use `Thread.sleep(100)` hoping a race aligns. If the source allows only 20 in-flight calls, also include a multi-key case to test the global limiter.

### 11.8. Fault Injection and Acceptance Targets

| Scenario | What Might Hit Rate Look Like? | What Actually Needs Checking |
| --- | --- | --- |
| Redis timeout, DB fallback | Unknown / denominator skewed | Source budget, API p99, errors |
| Redis GET HIT yet codec fails | High raw HIT | Corrupted DTO never served |
| DB outage, stale enabled | High cache HIT | Absolute stale bound, fail-closed on critical data |
| Redis memory eviction | Oscillating HIT | Source load does not explode |
| Rolling schema v3→v4 | New prefix MISSes | Compatibility, bounded cold load |
| Invalidation event lost | High L1 HIT | Data freshness and reconnect recovery |
| Hot-key stampede | Overall HIT stays high | Peak source calls and waiters |
| CPU throttling/GC | HIT unchanged | API p99 and pause distributions |

### 11.9. A Test Must Check Both Correctness and Efficiency

~~~text
PASS only if:
  no unauthorized/cross-tenant data served;
  sourceRevision >= requiredRevision when contract requires;
  source calls and in-flight bounded;
  API p99 and availability meet SLO;
  Redis/Caffeine memory/GC within budgets.
~~~

If p99 improves while stale-read violations climb, the change fails. If HIT rises while Redis egress or total cost balloons, evaluate **net value**, not just HIT percentage.

### 11.10. Record Results in a Before/After Table

| Metric | Baseline No Cache | Redis Only | Caffeine + Redis |
| --- | --- | --- | --- |
| HTTP request count and offered QPS | Measure | Measure | Measure |
| API p50/p95/p99/p99.9 | Measure | Measure | Measure |
| HTTP errors/timeouts | Measure | Measure | Measure |
| L1 usable HIT | N/A | N/A | Measure |
| L2 raw/usable HIT | N/A | Measure | Measure |
| Redis GET/SET p95/p99 | N/A | Measure | Measure |
| Cache decode p95/p99 | N/A | Measure | Measure |
| Actual source calls/s | Measure | Measure | Measure |
| Source pool wait/retry/rejected | Measure | Measure | Measure |
| JVM heap/GC | Measure | Measure | Measure |
| Redis used_memory/evictions | N/A | Measure | Measure |
| Invalidation/stale violations | Check | Check | Check |
| Isolation/authorization violations | Check | Check | Check |
| Est. total infrastructure cost | Measure/estimate | Measure/estimate | Measure/estimate |

Never fill "Measure" cells with fabricated values. A HIT ratio can be derived from counters, yet **it never substitutes for evidence that an experiment actually ran**.

## 12. The Cost Equation: Do More HITs Always Save Resources?

### 12.1. Faster Requests and Cheaper Resources Do Not Always Move Together

A caching strategy can cut database queries while increasing:

- Redis RAM, CPU, and network transfer.
- Client connection pools and cross-AZ egress.
- JVM heap, GC, and instances needed for extra memory.
- Serialization/deserialization CPU.
- Cache invalidation and backfill jobs.
- Monitoring, incident response, and rolling migration overhead.

If many cache HITs read an 8 MiB serialized DTO, network and CPU expenses can stay high despite fewer source calls. Compare **avoided work** against **replacement cache cost** under the same workload.

### 12.2. Estimating Avoided Source Calls

If baseline has \(N_{\text{base}}\) authoritative calls and caching yields \(N_{\text{cache}}\) actual calls on an equivalent workload:

\[
\text{Source calls avoided}=N_{\text{base}}-N_{\text{cache}}.
\]

Illustrative example:

~~~text
100,000 HTTP GET requests
Baseline source calls: 100,000

With Redis:
  usable cache HIT requests: 95,000
  read MISS source calls: 5,000
  retry calls: 600
  refresh/prewarm calls: 800

Actual source calls: 6,400
Avoided calls: 93,600
Reduction: 93.6%
~~~

Never assume actual source calls equal 100,000 × MISS rate in every system: refreshes, retries, duplicate loads, and batch fan-out shift the real number. If an upstream counts HTTP `304` toward quota, it still counts as a billable call.

### 12.3. Cost Efficiency Differs From Hit Efficiency

A cache with 98% usable HIT that pushes p99 from 100 to 160 ms due to GC and doubles JVM RAM requirements may be a bad trade. Another cache with 90% HIT that eliminates **expensive** DB joins while keeping p99 and RAM flat can be far more economical.

Never replace business objectives with "cache as many keys as possible." Classify sources by **true cost**: fast in-memory DB lookup vs. slow joins, billable vendor requests, network egress, or heavy source CPU.

### 12.4. Optimize by Value per HIT

Compare two queries:

~~~text
A: fast lookup 1ms, query cache HIT saves 0.5ms.
B: expensive aggregation 500ms, cache HIT saves 480ms.
~~~

One HIT on B saves far more latency and source load, even though statistics count each HIT as 1. That does not mean caching every aggregation unconditionally: B's output may depend heavily on query params, tenant, or updates requiring complex invalidation. Select based on **expected source cost avoided**, freshness, and memory budgets.

### 12.5. Key Lifecycle and Invalidation Cost

Key versioning aids rolling deploys yet creates **two namespaces** during transition; Redis memory rises temporarily, the source must warm the new prefix, and evictions may climb. Measure migration cold-start, stale behavior, and memory peaks. When long TTLs keep old keys around, an approved retention/cleanup policy may be needed.

### 12.6. A Practical Decision Model

~~~text
Candidate policy:
  P1: Redis only, TTL=60s.
  P2: Caffeine L1=10s + Redis L2=60s.
  P3: Redis TTL=300s with after-commit invalidation.

For each P:
  compare API p99 & 5xx,
  correct/fresh responses,
  actual source QPS,
  peak memory/GC,
  Redis network cost,
  failure modes and operational complexity.
~~~

Do not pick P3 merely for the highest hit rate if lost invalidation events push staleness past the SLO. Do not pick P2 merely for high L1 hit rate if total JVM RAM explodes. **The answer comes from measurements and business contracts.**

## 13. SLOs and Alerts Must Reflect User Experience

### 13.1. Good-Event SLOs Differ From HIT Rate

Illustrative contract:

> Over 30 days, at least 99.9% of eligible `GET /products/{id}/card` requests must return a successful, sufficiently fresh result within **300 ms**, with zero cross-tenant leaks.

A 200 response with the wrong tenant or revision is not a "good event." If a cache HIT takes 500 ms, it still breaches the latency budget. Define the SLO:

\[
\text{Good event ratio}=
\frac{\text{successful, authorized, sufficiently fresh, within-deadline responses}}
{\text{eligible requests}}.
\]

Specify which requests count, plus timeouts, HTTP errors, and freshness/authorization rules per business contract. Never change the denominator after seeing the numbers just to make the SLO pass.

### 13.2. Translating Error Budgets Into Slow Requests

A 99.9% SLO leaves a **0.1% bad-event budget**. Across 1,000,000 eligible requests:

\[
1{,}000{,}000\times0.001=1{,}000\text{ bad events}.
\]

If 1% MISS and every MISS takes 500 ms (above the 300 ms target), that produces ~10,000 bad events: **10x over budget** despite 99% HIT. This is a simplified model; real traffic has slow HITs, fast MISSes, errors/timeouts, and overlapping distributions. Count actual good/bad responses rather than inferring SLO compliance from HIT rate.

### 13.3. Symptom-Driven Alerts

~~~text
API SLO:
    latency bad events, p99/p99.9, HTTP errors/timeouts.

Cache:
    usable HIT/MISS/INVALID/ERROR by tier/route.

Source:
    QPS, max inflight, DB pool pending, retries, 429.

Correctness:
    stale-read and tenant-scope violations.

Infrastructure:
    Redis RTT/pool/eviction, Caffeine heap/GC, network.
~~~

Do not page purely because HIT dipped a few percent on a valid workload shift while API SLOs and source budgets stay healthy. Conversely, if API p99 degrades even at 99% HIT, **alert anyway**. Treat correctness/security violations as distinct incidents rather than "offsetting" them with speed.

### 13.4. Internal Latency Budgets Are Debugging Tools

An illustrative 300 ms API deadline breakdown:

~~~text
cache lookup          <= 30 ms
source load (on MISS) <= 180 ms
auth + mapping + HTTP  <= 90 ms
total HTTP deadline    = 300 ms
~~~

These figures describe a sequential path; real execution involves overlap, queueing, and source selection. A Redis GET budget does not equal the HTTP SLO. When Redis times out, source fallbacks and retries must respect the **remaining deadline**. Never allow 3 retries of 300 ms each inside a 300 ms API target.

### 13.5. Count Errors and Timeouts Separately Even When Latency Is Low

If a Redis outage causes 10% of requests to fail with 503 after 20 ms, p99 **of successful responses only** may actually drop even as availability collapses. Report request counts, timeouts, 4xx/5xx, SLO good-event ratios, and full latency distributions rather than hiding failed requests.

### 13.6. Roll Back When an Optimization Violates the Contract

Consider rollback or halting a canary when:

- Stale/tenant violations or cached permission bypasses occur.
- API bad-event burn rate spikes and traces point to the changed cache path.
- Redis memory/evictions, JVM GC, or DB source saturation exceed budgets.
- Codec/schema migrations trigger errors across versions.
- Unbounded fallbacks cause cascading failures.

Never roll back mechanically over a one-minute dip in HIT rate if metrics confirm cache health and traffic mix shifted legitimately. Act on evidence, not isolated correlation.

## 14. Diagnostic Table: Symptom → Hypothesis → Verification Measurement

### 14.1. Start by Classifying the Path

| Observation | Likely Cause | First Verification |
| --- | --- | --- |
| High HIT, high Redis GET p99 | Network RTT/pool/redirects | Client/server latency, pool wait |
| High HIT, high Caffeine p99 | Heap/GC/CPU contention | JFR/GC logs, allocation profile |
| High HIT, high API p99 | Other dependencies, serialization | Trace full request waterfall |
| High HIT, awful p99.9 | Rare MISS/retry/timeout | Conditional latency distributions |
| High HIT, source QPS still high | Multi-lookups, refreshes, retries | Global source calls/request |
| High HIT, wrong tenant data | Missing key scope/authorization | Two-tenant HIT regression |
| High HIT, stale violations | TTL, lost events, stale-fill | Revision barrier/lag test |
| HIT drops after deploy | Cold namespace/evictions | Prefixes, versions, key count |
| HIT flat during Redis timeout | Counter drops errors | Audit denominator/error taxonomy |
| p99 spike on TTL boundary | Cache avalanche/stampede | Per-second MISS/source in-flight |
| L1 HIT up yet DB QPS stays high | Other dependency hitting DB | Trace SQL/response path |
| HIT up yet total cost up | RAM/GC/egress/ops cost | Before/after resource accounting |

These rows are **hypotheses**, not causal proof. Inspect the path in traces, cross-check metrics, and run controlled experiments.

### 14.2. Example A — Cache HIT Yet Request Slow Due to Another API

~~~text
HTTP GET /products/{id}/card [620ms]
  auth/check                     [8ms]
  Redis cache.lookup            [12ms, HIT]
  inventory.externalCall       [570ms]
  JSON response                 [10ms]
~~~

Raising Redis TTL will not speed up a 570 ms inventory call. Investigate inventory latency, retries, circuit breakers/bulkheads, or a separate cache if business freshness permits. Never cache transactional reservation inventory just to improve p99 at the expense of correctness.

### 14.3. Example B — Redis HIT Yet Waiting on Connection Pool

~~~text
cache.lookup total:            204ms
  Redis connection acquire:    160ms
  Redis command/network:        20ms
  deserialize/validate:         24ms
~~~

Redis server command processing may take only a couple of milliseconds; 160 ms is client queueing/pooling. Measure connection pools, concurrency, client scheduling, network, and Redis max connections. Blindly enlarging pools can overload the server.

### 14.4. Example C — Caffeine HIT and GC

~~~text
Caffeine HIT ratio:     99.9%
JVM live heap:          rising
GC pause p99:           rising
API p99:                rising
~~~

Profile retained heap, object graphs, cache weight/size, and allocations. Consider shrinking L1 size, adopting smaller immutable projections, or tuning JVM heap/collectors after measuring. Never assume Caffeine HITs are always fast under heavy heap pressure.

### 14.5. Example D — Rolling Deploy Triggers a MISS Burst

~~~text
09:00 deploy v4, new Redis namespace
09:01 new instances cold, DB QPS rises
09:02 JDBC pool pending rises, API p99 violates SLO
09:10 cache warms, HIT rate recovers
~~~

Review staggered rollouts, bounded pre-warm/source concurrency, TTL jitter, and namespace versioning. Do not label this "Redis is slow" when Redis GET returns MISS rapidly.

### 14.6. Example E — High HIT Metrics Yet Source Calls Do Not Drop

Possibilities:

- One request looks up many keys and counts all HITs.
- The controller still queries DB for authorization, inventory, or another projection.
- Background refreshes/pre-warming and retries consume source calls.
- Instrumentation records HIT after a source load.
- Key scope mismatches or the cache provider is bypassed.
- Sampled traces conceal some source calls.

Count **actual source operations** from JDBC/vendor metrics over the same window/route and reconcile against logical cache paths. Never infer source calls from HIT rate alone.

### 14.7. Example F — Cache Stampede Despite 98% Hourly HIT

If 2% MISSes bunch into a few seconds, global source concurrency can multiply over normal levels. Measure MISS/s at fine resolution, per-key duplicate loads, max source in-flight, single-flight waiters, and retries. Pair per-key coalescing **with** a global source budget; if using Redis locks, handle lease expiry, ownership, and fencing.

### 14.8. Example G — Raising TTL Makes HIT Look Nice While Prices Go Stale

Bumping TTL from 30 to 600 seconds can produce 99.9% HIT while breaking prices that change every minute. Test after-commit invalidation, stale-fill races, freshness bounds, and Caffeine L1 reconnects. Never dismiss stale data as a minor tradeoff for low latency.

### 14.9. Example H — HTTP CDN HIT Leaks Private Data

If a CDN caches `/me/profile` by URL, user A's response can be served to B despite great HIT rate and origin QPS. That is a security bug, not an optimization. Classify public/private HTTP responses, enforce `Cache-Control: private, no-store` plus CDN bypass/forbid-store for private data, and verify with two-account tests. Never confuse CDN HITs with Redis backend HITs.

### 14.10. Document Decisions in Verifiable Form

~~~text
Symptom:
    API p99 600ms, cache HIT 99%.

Hypothesis:
    Inventory source latency dominates critical path.

Evidence:
    Representative traces show inventory HTTP p99 high.

Change:
    Bound concurrency/timeout and optimize inventory path.

Acceptance:
    API good-event SLO improves, no stale/scope violations.

Validation:
    Same offered workload; compare latency, errors and source QPS.
~~~

Without before/after data, do not declare the issue fixed.

## 15. Runbook: Cache HIT Stays High Yet Users Report API Slowness

### 15.1. Trigger Signal

Hypothetical operational alert:

~~~text
Alert: GET /products/{id}/card p99 > 500 ms for 5 minutes.
Dashboard: productCard cache HIT = 99.1%.
DB: connection pending rising.
Redis: p50 GET normal; client p99 occasional spikes.
Users: checkout page intermittently slow.
~~~

Never dismiss the alert with "cache is at 99% HIT." Pinpoint **which requests**, **which processing branch**, and **which time window** are slow.

### 15.2. Ordered Investigation Workflow

~~~mermaid
flowchart TD
    START["API p99/5xx SLO alert"] --> VERIFY["Verify route, time window, errors"]
    VERIFY --> SPLIT{"Split request path"}
    SPLIT --> H1["Slow L1 HIT"]
    SPLIT --> H2["Slow Redis HIT"]
    SPLIT --> M["Slow MISS/source/fallback"]
    SPLIT --> O["Slow other dependencies"]
    H1 --> GC["Heap, GC, CPU, validation"]
    H2 --> REDIS["Pool, RTT, decode, payload"]
    M --> SOURCE["DB/vendor QPS, retries, stampede"]
    O --> TRACE["Auth, other SQL, serialize, network"]
    GC --> SAFETY["Verify freshness and tenant safety"]
    REDIS --> SAFETY
    SOURCE --> SAFETY
    TRACE --> SAFETY
    SAFETY --> TEST["Canary change + compare SLO/cost"]
~~~

Each branch is an investigation direction. Use metrics for scope, traces on representative requests for critical paths, and JFR/GC/DB/Redis metrics for root cause. Never generalize the whole system from one cherry-picked trace.

### 15.3. Step 1 — Verify the HIT Metric

Ask:

- Does the metric measure **Caffeine L1**, **Redis L2**, **HTTP CDN**, or the application?
- Is the denominator cache lookups, Redis commands, logical GETs, or HTTP requests?
- Are invalid, stale, negative, or errored results counted as HIT?
- Are counters summed cluster-wide before dividing?
- Does the 5-minute window match the API p99 alert window?
- Which JVM versions, tenants, and routes contribute?
- Does one request perform multiple lookups or background refreshes?

If the metric is flawed, fix instrumentation/labels before choosing a solution. Yet **do not wait for metric fixes before shedding source load during an outage**; containment can run alongside diagnosis.

### 15.4. Step 2 — Segment End-to-End Latency

Collect p95/p99 and request counts across:

~~~text
Route /products/{id}/card
  L1_HIT
  L2_HIT
  SOURCE_MISS
  CACHE_IO_ERROR_FALLBACK
  STALE_ALLOWED
  REJECTED_ERROR
~~~

Include successful, failed, and timed-out requests. If 99% L1 HITs are fast and 1% MISSes are huge, protect the source/miss path. If L1 HITs themselves show high p99, focus on JVM/GC. If all cache paths are fast yet the API lags, inspect dependencies outside the cache.

### 15.5. Step 3 — Inspect Source QPS and Queueing

Measure DB queries/s, JDBC pool pending, lock waits, vendor call counts, retries/429s, and source in-flight. A short MISS burst can saturate pools while hourly HIT averages hide the spike. If stampeding occurs, inspect per-key duplicate loads and global source admission budgets. Never open unbounded fallbacks to "save availability."

### 15.6. Step 4 — Inspect Redis/Client and JVM

When Redis HITs are slow: compare client RTT vs. Redis server command latency, pool waits, payload bytes, cluster redirects, CPU throttling, and network. When Caffeine HITs are slow: measure retained heap, GC pauses, allocations, lock contention, and DTO validation. Do not scale up Redis servers when JVM JSON decoding is the bottleneck.

### 15.7. Step 5 — Check Whether Data Is Correct or Just Fast

Check stale-read violation metrics, `requiredRevision`, tenant scopes, authorization paths, invalidation lag, and event losses. If wrong prices, cross-tenant data, or stale permissions are returned, handle the **correctness/security incident** before optimizing p99. Never use unbounded stale serving to mask a source outage.

### 15.8. Step 6 — Isolate Changes and Roll Back Safely

Make small configuration adjustments one at a time:

- Bounded source fallback / bulkhead.
- TTL jitter without breaching freshness limits.
- Caffeine size/weight tuned to memory/GC.
- Redis `MGET`/pipelining matched to access patterns.
- Smaller cache projections/DTOs and faster codecs.
- Accurate invalidation/revision guards.
- Staggered warm-up / cold namespace rollouts.

Canary on a slice of traffic/instances and compare over identical workloads and time windows while keeping correctness dashboards visible. If violations emerge or budgets break, roll back per plan; never use HIT % as the sole rollout gate.

### 15.9. Incident Report and Evidence

~~~text
Impact:
  Routes, versions, regions, tenants classes, time window.
  User-facing p99, 5xx, timeouts and correctness violations.

Metric interpretation:
  HIT metric definition, denominator, tier, sampling.
  Hit/Miss/Error/Invalid by cache and route.

Root cause:
  Example: cold namespace + synchronized expiry
  triggered DB pool wait and source retries.

Evidence:
  Per-second source calls, Redis p99, JDBC pending,
  representative traces, heap/GC logs.

Mitigation:
  Source bulkhead + gradual prewarm.

Validation:
  p99 and good-event SLO recover;
  source QPS stays inside budget;
  no stale/tenant violations.

Follow-up:
  Add fault/expiry/cold-start regressions and alerts.
~~~

Never log full cache keys, user identities, session cookies, or PII into tickets or traces. Use protected correlation IDs where needed.

### 15.10. When Can We Declare the Incident Resolved?

Not merely when "Redis reconnected" or "HIT ratio is back at 99%." Confirm:

1. API good-event SLO, p99/p99.9, and error/timeout rates have returned to acceptable levels.
2. Source QPS, in-flight, pool waits, and retries have healthy headroom.
3. Redis GET/SET and decode durations are stable across cache tiers.
4. JVM heap/GC are within budget.
5. Invalidation, freshness, and tenant correctness show zero violations.
6. The root cause has been reproduced in staging or backed by solid evidence.
7. Regression tests and canary alerts detect recurrence.

**Keeping 99% HIT after the fix is nice, yet end-to-end results are what prove the change worked.**

## 16. Comprehensive Lab: Disproving High HIT Equals Fast

### 16.1. Architecture Context

A multi-tenant Spring Boot ProductCard API:

~~~text
GET /products/{id}/card?locale=vi-VN&currency=VND

Request:
  authenticate caller
  verify tenant/product scope
  Caffeine L1 lookup
  Redis L2 lookup if L1 MISS
  DB source load if L2 MISS
  validate source revision / freshness
  return serialized JSON

Writes:
  DB transaction COMMIT
  outbox event
  cache invalidation / generation watermark
~~~

~~~mermaid
flowchart LR
    USER["Client"] --> A["Spring API JVM A"]
    USER --> B["Spring API JVM B"]
    A --> CA["Caffeine L1 A"]
    B --> CB["Caffeine L1 B"]
    A --> R[("Redis L2")]
    B --> R
    A --> S[("PostgreSQL source")]
    B --> S
    S --> E["Outbox / invalidate event"]
    E --> R
~~~

*Note:* The Redis→DB edge means **the application reads the DB after a Redis MISS**, not that Redis queries PostgreSQL directly. Both JVMs share a source/load quota; Redis has a memory limit; ProductCard carries `sourceRevision` and trusted tenant scope.

### 16.2. Exercise 1 — Compute Three Types of HIT Rate Properly

Given 10,000 eligible HTTP requests, each performing one logical ProductCard lookup:

~~~text
L1 Caffeine HIT_VALID: 8,000 requests.
L1 MISS: 2,000 requests.
Among L1 MISS:
    Redis L2 HIT_VALID: 1,600 requests.
    Redis L2 MISS:       300 requests.
    Redis decode error:  100 requests.
~~~

Questions:

1. L1 HIT rate?
2. L2 valid-hit fraction over the 2,000 lookups?
3. End-to-end usable cache avoidance (excluding decode errors)?
4. Fraction of requests forced to handle MISS or decode invalid?
5. If cache decode errors trigger bounded DB fallback, must source call count equal 400?

**Answers:**

- L1 = 8,000/10,000 = **80%**.
- L2 valid hit = 1,600/2,000 = **80%**. L2 raw HIT may differ if Redis still returned bytes for the 100 decoder failures.
- End-to-end usable avoidance = (8,000+1,600)/10,000 = **96%**.
- MISS/invalid paths = (300+100)/10,000 = **4%**.
- Source calls need not be exactly 400: decode errors may fail closed, DB loads may retry, refreshes may run in the background, and two JVMs may duplicate loads. **Count actual source operations**.

Do not add 80% + 80% = 160% as a "global HIT" or confuse 80% L2 with 80% of all requests.

### 16.3. Exercise 2 — Mean and Quantiles of a Two-Point Distribution

Assume 99% of requests complete in 8 ms and 1% in 1,500 ms with no errors:

\[
E[T]=0.99(8)+0.01(1500)=22.92\text{ ms}.
\]

Under nearest-rank and an ideal discrete two-level distribution:

- p95 = 8 ms.
- p99 = 8 ms (right at the 99% boundary).
- p99.9 = 1,500 ms.

If MISS rate rises to 1.5% and every miss still takes 1,500 ms, p99 jumps onto the MISS branch. **This is a teaching example for quantiles, insufficient for predicting percentiles in systems with jitter and overlapping branches.**

Extension: if the API targets **99.9% of requests under 300 ms**, 1% MISS over 1,000,000 requests equals 10,000 bad events, exceeding the 1,000 budget. Explain why 99% HIT fails this SLO.

### 16.4. Exercise 3 — Prove Redis HITs Can Also Be Slow

Set up three scenarios in an isolated test environment:

~~~text
A: Redis RTT low, payload 1KiB.
B: Redis RTT high / client pool wait.
C: Redis RTT low, payload large + slow deserialization.
~~~

Record `cache.logical.lookup duration`, Redis client spans, decode duration, API p99, and source calls. Verify B and C share the **same usable HIT** as A (unless invalid) while exhibiting different latencies. Never use production Redis or inject network faults outside test environments.

### 16.5. Exercise 4 — Compare Three Cache Policies

Compare:

~~~text
P0: no cache
P1: Redis L2 only, TTL=60s
P2: Caffeine L1=10s + Redis L2=60s
~~~

Across the same traffic mix containing hot keys, long-tail keys, multiple tenants, and writes:

1. Measure p50/p95/p99/p99.9 and errors.
2. Measure global source calls/s, retries, max in-flight.
3. Compute L1, L2, and end-to-end usable HIT using exact denominators.
4. Measure Redis GET bytes/RTT, evictions, and JVM heap/GC.
5. Check cross-tenant isolation, authorization, and freshness.
6. Run both warm state and cold start/TTL expiry.
7. Document differences in infrastructure cost and ops complexity.

Do not choose P2 solely for higher HIT; it must improve the **good-event SLO** and total cost without breaking correctness.

### 16.6. Exercise 5 — Reproduce a Cache Stampede

Send 100 concurrent requests for one hot key and 100 requests across 100 distinct keys on **two independent JVMs**:

~~~text
Test same-key:
    require global source counter for duplicate loads.

Test many-key:
    require max source in-flight under configured budget.

Test leader crash:
    verify bounded wait/lease expiry and no stale writer.

Test cold v4 namespace:
    verify prewarm/source QPS and API p99.
~~~

Test with a deterministic timed source gate rather than `Thread.sleep`. Single-flight inside JVM A alone does not prove distributed coalescing across A and B.

### 16.7. Exercise 6 — Intentionally Trigger a Stale HIT

~~~text
T0: A caches Product42 rev10.
T1: B commits rev11.
T2: Invalidation event delayed / A L1 subscriber offline.
T3: A GET Product42.
~~~

Assert `sourceRevision` on the response per freshness contract rather than just `cache.lookup=hit`. For data requiring read-after-commit, returning rev10 past the guarantee point must fail. When a stampede loader loads rev10 and B commits rev11, a guarded PUT rejection is not enough if A still returns rev10 in the HTTP response.

### 16.8. Exercise 7 — Design Dashboards and Alerts

Create at least three panels:

**API panel:** request rate, p50/p95/p99/p99.9 by route, status/error/timeout, SLO bad-event ratio.

**Cache panel:** L1/L2 HIT/MISS/INVALID/ERROR, logical lookup p99, Redis RTT/pool wait, payload/decode, evictions.

**Source/correctness panel:** DB/vendor QPS, retries, max in-flight/429, stale violations, invalidation lag, tenant-scope violations, JVM GC.

Configure an alert **when API SLO degrades despite steady HIT**, and an alert when **cache errors drive up source QPS**. Keep raw cache keys, user IDs, and tokens out of metric labels.

### 16.9. Results Table for the Learner to Complete

| Metric | P0: No cache | P1: Redis L2 | P2: Caffeine + Redis |
| --- | --- | --- | --- |
| API eligible count | Measure | Measure | Measure |
| Usable cache HIT | N/A | Measure | Measure |
| API p50/p95/p99/p99.9 | Measure | Measure | Measure |
| API 5xx/timeout and SLO bad events | Measure | Measure | Measure |
| Redis GET p99/bytes | N/A | Measure | Measure |
| Cache decode p99 | N/A | Measure | Measure |
| Global source calls/s | Measure | Measure | Measure |
| Source max in-flight/queue wait | Measure | Measure | Measure |
| JVM retained heap/GC | Measure | Measure | Measure |
| Redis memory/evictions | N/A | Measure | Measure |
| Refresh/invalidations/lag | Measure if present | Measure | Measure |
| Stale/tenant scope violations | Check | Check | Check |
| Estimated infrastructure cost | Measure/estimate | Measure/estimate | Measure/estimate |

"Measure" cells require real measurements; never enter fabricated numbers and present them as production benchmarks.

### 16.10. Self-Check Questions

- Does a 99% cache HIT rate automatically imply low API p99?
- Why can p99.9 be terrible even when p99 is good at exactly 99% HIT?
- When does p99 jump from the HIT branch to the MISS branch in a two-point model?
- Why can the percentile of a mixture never be computed by averaging percentiles?
- Do 80% L1 HIT and 80% L2 HIT add up to 160% global HIT?
- How does a raw Redis bytes HIT differ from a usable cache HIT?
- If Redis `GET` returns `nil`, is the successful command a cache HIT?
- If JSON deserialization fails, may we record MISS and call the source without recording an ERROR?
- Does a request looking up 20 keys skew an HTTP-request-based HIT ratio?
- Why can public-category HITs mask checkout p99?
- Why does averaging two JVMs' HIT ratios not equal the counter-summed ratio?
- When Redis HITs have slow p99, how do you separate pool wait, RTT, and decode time?
- When Caffeine HIT is high yet JVM GC pauses are large, what should you measure?
- Why can raising TTL raise hit rate while making data wrong?
- Does Redis DEL automatically invalidate Caffeine L1 across all JVMs?
- Does user A's HIT prove tenant B is also authorized?
- Does a `@Cacheable` HIT run the authorization logic inside the method body?
- Does `@Cacheable(sync=true)` guarantee distributed single-flight by default?
- Is per-key single-flight enough to protect the DB when 1,000 distinct keys MISS together?
- Why can an hour with 99% HIT still experience a MISS burst that causes a source outage?
- Does 1% trace sampling accurately compute system-wide HIT rate?
- When source calls do not drop despite high HIT, what are the possible causes?
- Why does scaling Redis capacity not fix 40 ms of client JSON decoding?
- When is batch Redis `MGET` better than 30 sequential GETs, and what are the tradeoffs?
- Why is cluster p99 not the average of per-node p99s?
- Why must errors and timeouts be included in SLOs instead of omitted from histograms/reports?
- Is a cache that cuts DB QPS yet raises RAM/GC/egress guaranteed to be more economical?
- Which alert matters more: a 2% HIT dip or a cross-tenant violation?
- What evidence is sufficient to declare a caching optimization successful?

**Conclusion:** In **Design Pitfalls**, the mistake of **"treating a high hit rate as proof the system is always fast"** comes from letting a single lookup ratio stand in for the entire **latency distribution, source stability, and data correctness**. A 99% HIT rate can coexist with awful p99.9, slow Redis HITs from pool/RTT/decode overhead, GC-stalled Caffeine HITs, or small correlated MISS bursts pushing the DB into saturation. HITs can also be stale, corrupt, or cross-tenant and **must not count as successes**. Measure **API p95/p99/p99.9, usable HIT per tier/route, source calls and pool waits, Redis bytes/latency, JVM heap/GC, TTL/invalidation lag, and freshness/scope violations** under the same workload. Only when these end-to-end metrics satisfy SLOs and operational budgets does caching with Caffeine, Redis, and Spring Cache truly help DATA_CACHING **reduce latency and source load** while controlling **correctness, freshness, and capacity**.
