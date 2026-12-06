# Evaluating Cache Misses, Cache Stampedes, and Hot Spots

During a flash sale, a featured product page receives **12,000 requests/second**. Prior to peak hours, the cache layer served roughly **99.5%** of lookups. When many popular entries expire simultaneously, the hit ratio drops to **75%**: misses jump from ~**60 to 3,000/second** if each request executes one lookup at that tier. The database and product-rendering service—sized for only a few hundred expensive reads per second—begin timing out. Users see slow pages and failing purchases, while on-call sees frontend CPU looking completely normal.

On the flip side, a single cache key receiving 70% of traffic can **saturate one Redis shard even while cluster-wide hit ratio stays very high**. And when one key misses, thousands of concurrent requests race to the origin to rebuild the exact same value—a **cache stampede**, turning a cache designed to shield load into a load amplifier.

Although **cache misses, cache stampedes, and hot spots (hot keys / hot partitions)** often appear together, they are not identical. To resolve them, operations must pinpoint **which cache layer, which miss class, which key/data family, which fallback path, what user impact, and what data-safety rules apply**.

This lesson belongs to the **Performance Incidents** chapter in **DEVOPS_INCIDENT_MANAGEMENT**, building incident management capability from detection, impact classification, Incident Command, investigation, mitigation, and recovery verification through emergency communication, blameless postmortems, runbook improvements, and game days.

**Learning outcomes:** After this lesson, you will be able to:

1. Distinguish **hits, misses, expirations, evictions, bypasses, revalidations, stale hits**, stampedes, and hot keys per layer.
2. Estimate **miss traffic, origin amplification, concurrent fetches, and DB/vendor fallout** under explicit measurement assumptions.
3. Isolate causes across **synchronized TTLs, mass invalidations, cold caches, memory pressure, key changes, traffic mix shifts, or hot keys**.
4. Evaluate **request coalescing/singleflight, TTL jitter, background refresh, stale-while-revalidate, negative caching, admission, and capacity guards**.
5. Declare recovery only after verifying **user journeys, data freshness/correctness, origin saturation, and stampede recurrence risk**—never cache hit ratio alone.

## 1. Where Do Caches Sit in the User Journey?

A request can traverse **multiple cache layers** before reaching authoritative data. Example:

~~~mermaid
flowchart LR
    U["User / client"] --> C["Browser / CDN edge"]
    C --> G["Gateway / reverse proxy cache"]
    G --> L["Application L1 cache"]
    L --> R["Shared L2 cache: Redis/Memcached"]
    R --> O["Origin service / database"]
    O --> E["Dependency or storage"]
    E --> O
    O --> R
    R --> L
    L --> G
    G --> C
~~~

The arrows represent a **simplified model**; real stacks may skip layers or touch additional dependencies. A **CDN HIT** keeps the request away from the app. An **L1 HIT** saves a Redis call. A **Redis HIT** still uses Redis CPU/network yet avoids a DB query.

| Layer | Commonly Cached Data | Protected Resource | What to Monitor |
|---|---|---|---|
| **Browser/client** | Static assets, permitted offline data. | Network, edge, reload latency. | Client timing, freshness, versions, cache policy. |
| **CDN/edge** | Images, CSS, JS, public content, cacheable API replies. | App/gateway and egress. | Edge HIT/MISS, origin fetches, POPs, TTLs, revalidation, 4xx/5xx. |
| **Gateway/reverse proxy** | Public reads or policy-approved response caches. | App servers. | Cache status, key/Vary rules, stale serving, upstream timing. |
| **Application L1** | Hot reference data, controlled configs, frequently read objects. | L2 cache, network, serialization. | Per-instance HIT/MISS, memory, evictions, reloads. |
| **Shared L2** | Product catalogs/lookups with proper TTL and invalidation. | Databases and data builders. | Redis hits/misses, per-node ops, evictions, memory, network. |
| **Query/result/materialized cache** | Frequently read result sets/aggregates. | DB CPU, IO, query planning. | Query cache coverage, invalidations, locks, refresh age. |

**One global hit ratio cannot explain impact.** A CDN might hit 98% while app L1 hits only 40%, yet L1 sees only **the 2% of requests passing the CDN**. Conversely, Redis hitting 99% still leaves 1% misses—enough to swamp a DB if traffic is huge or each miss triggers an expensive query.

### Do Not Confuse Caches with Sources of Truth

Caches typically hold **derived** data that may lag or omit updates from the authoritative store. Occasionally a “cache” holds primary session or state data; in those cases **data-loss risks and recovery rules differ sharply**. This lesson focuses on read/buffer caches while emphasizing verifying **true data semantics** before deleting, flushing, or changing TTLs.

## 2. Hits, Misses, Bypasses, Stale Hits, and Revalidations Differ

| State | What Happened | Calls Origin? | Misinterpretation Risk |
|---|---|---|---|
| **Fresh HIT** | Valid entry per freshness policy served from cache. | Normally no for this request. | TTL-fresh values are **not automatically authorized** for every caller. |
| **MISS** | No usable entry per lookup policy. | Usually fetches/fills or falls back. | May be coalesced, rejected, or served from the next cache tier. |
| **EXPIRED** | Entry exists past fresh lifetime. | Depends on refresh/stale policy. | TTL expiry does not always physically delete immediately. |
| **EVICTED** | Entry removed to free space or by cache policy. | Next request may miss. | Not identical to expiration; check memory pressure and key churn. |
| **BYPASS** | Policy intentionally skips cache lookup/use. | Often hits origin, or another path. | Must not mix into miss denominators if schemas exclude bypasses. |
| **REVALIDATED** | Aged entry verified against origin (e.g., conditional validator). | Sends round-trip or validation call. | Saves payload bytes yet still creates origin work. |
| **STALE SERVED** | Aged data returned under permitted rules. | May refresh asynchronously without blocking caller. | Latency looks great while freshness/correctness may suffer. |
| **NEGATIVE HIT** | Cache stores “does not exist” or a policy-permitted error. | Temporarily avoids origin calls. | Newly created items get masked by cached 404s; never cache errors blindly. |
| **REFRESH IN PROGRESS** | One actor is rebuilding the entry. | One or more origin fetches running. | Do peer requests wait, receive stale, or stampede origin? |

**Hit ratios** hold meaning only alongside **cache boundary, lookup type, and which outcomes count as hits/misses**. One exporter counts revalidations as hits while another counts misses; changing instrumentation creates phantom regressions.

### Missing Data in Cache Is Not Automatically a Bug

Newly queried items naturally incur **compulsory/cold misses**. When origin retains capacity and SLO latency holds, that is normal operation. An incident occurs when cache misses **break user experience/correctness or exhaust capacity**. Never chase 100% hit ratio regardless of correctness and cost.

## 3. Three Core Issues: Misses, Stampedes, and Hot Spots

| Issue | Core Nature | Characteristic Signs | Example |
|---|---|---|---|
| **Rising cache misses** | Share/count of lookups unserved by cache climbs. | Hit ratio drops, misses/s rise, origin/DB QPS climbs without collapsing. | Short TTL, evictions, key version bump. |
| **Cache stampede** | Many requests concurrently rebuild one/few entries once un-fresh. | Concurrent miss bursts for identical keys, duplicate origin calls, latency/locks spike. | Hot product key expires mid-flash-sale. |
| **Hot key / hot partition** | Traffic skews heavily onto one key/shard/partition/POP. | One node/core/link saturates while cluster totals stay idle. | 70% of traffic reads `product:flash-sale` on one shard. |

A **hot key can still cause outages at 100% HIT**, overwhelming one Redis shard or NIC. A **stampede happens when a hot key MISSes**, dumping load from cache onto DB—yet not every high-miss wave is a stampede. Deploying a new key prefix misses millions of distinct keys via **cold-cache/namespace churn** even without thousands rebuilding a single key.

### Distinguishing “Thundering Herd”

A **thundering herd** is many concurrent tasks waking up or competing for a resource simultaneously; stampedes are one specific case around cache entries/fills. Herds also arise from **autoscaling, reconnects, lock releases, deploys, or synchronized `Retry-After` timers**. The label helps describe concurrency yet never replaces proof of **shared keys, expiration timing, and fetch fan-out**.

## 4. Calculating Hit Ratio, Miss Rate, and Origin Load

### 4.1. HIT/MISS Ratios at One Layer

Assume instrumentation records every lookup at one cache tier with outcomes `fresh_hit` and `miss` only:

\[
\text{Hit ratio}=\frac{H}{H+M}
\]

\[
\text{Miss ratio}=\frac{M}{H+M}=1-\text{Hit ratio}
\]

Where \(H\) is fresh hits and \(M\) is misses over **identical windows and definitions**. With bypasses, stale hits, revalidations, cache errors, or negative hits, **define explicitly** how each counts before combining into denominators.

### 4.2. Example: Huge Miss Growth from a Modest Hit-Ratio Drop

Assume 12,000 requests/s, **one lookup per request** at the measured tier, zero bypasses:

| Moment | Hit Ratio | Miss Ratio | Miss Lookups/s |
|---|---:|---:|---:|
| **Pre-incident** | 99.5% | 0.5% | 60 |
| **Early degradation** | 98% | 2% | 240 |
| **Widespread stampede** | 75% | 25% | 3,000 |
| **Partial mitigation** | 90% | 10% | 1,200 |
| **Stabilizing** | 99.2% | 0.8% | 96 |

Here `miss lookups/s = lookup rate × miss ratio`. Dropping from 99.5% HIT to 75% HIT multiplies miss lookups **50-fold** (3,000/60)—far more dramatic than “down 24.5 percentage points.”

**One miss lookup does not automatically equal one origin fetch.** Request coalescing collapses many misses into one fetch; stale serving avoids blocking callers; retries or fan-out can turn one miss into multiple origin calls. Measure **origin requests/s, successful fills/s, and backend query cost** separately.

### 4.3. Origin Amplification and Coalescing Efficiency

Over a consistent, representative steady window:

\[
\text{Forwarding ratio}=
\frac{N_{\text{origin fetches triggered by misses}}}
{N_{\text{cache misses}}}
\]

If 1,200 misses/s emit only 120 origin fetches/s via **singleflight/stale fallback**, forwarding ratio is ~**0.10**, provided the origin counter counts only fetches triggered by those misses. **Never divide** if origin counters include prefetches, background refreshes, peer caches, or retries from prior windows.

A low ratio **never proves health on its own**: if 1,080 requests/s stall on a 30-second lock and time out, coalescing cut origin traffic while still harming users. Check **coalesced wait latency, stale served, failures, and E2E user outcomes**.

### 4.4. Average Latency Can Swing Sharply

In a model with **5 ms hit latency** and **250 ms miss latency**, one lookup per request:

~~~text
At 99% HIT:
mean ≈ 0.99×5 + 0.01×250 = 7.45 ms

At 95% HIT:
mean ≈ 0.95×5 + 0.05×250 = 17.25 ms
~~~

Dropping just from 99% to 95% **more than doubles** modeled mean latency. Still:

- This is an **idealized mean**, not p95/p99; percentiles cannot be computed as weighted averages of sub-percentiles.
- As misses rise, origin latency **stops staying constant**, climbing from queues/locks into nonlinear feedback.
- If 95% hit at 5 ms and 5% miss at 250 ms, **nearest-rank** overall p95 can stay **5 ms** even while every miss hits 250 ms.

Always inspect **p95/p99 across hits, misses, origin, and user journeys** with sample counts—never a single aggregate percentile.

## 5. What Causes Cache Misses?

### 5.1. Cold Caches and First Accesses

Post-deploy or scale-out, new pods start with empty L1 caches. New L2 nodes or CDN POPs also start cold. **Cold misses** are normal, yet deploying many pods simultaneously triggers **warm-up storms** as every pod fetches hot keys together.

**Evidence:** low L1 hit ratio on fresh pods while L2 stays warm; misses subside as traffic warms pods. Check **pod age, warm events, rollout times, and CDN POPs** before tweaking TTLs or flushing other caches.

### 5.2. Synchronized TTL Expirations

Keys populated together with identical TTLs **expire together**. Pre-warming 50,000 keys with a 5-minute TTL can trigger an origin wave exactly 5 minutes later. Signs: **periodic spikes at TTL intervals**, rising expiration counts, sharp hit drops, and duplicate refills.

**Evidence:** distribution of creation/expiry timestamps, fill logs, key-group TTL policies, periodic miss bursts.

### 5.3. Capacity Evictions or Key Churn

Memory budgets, `maxentries`, eviction policies, or new workloads can evict hot keys prior to TTL expiration. Hit ratios fall **even with long TTLs**.

**Evidence:** evictions/s, used memory, bytes/entry, working set size, key churn, per-instance memory pressure, LFU/LRU/TTL settings. Never assume “we need longer TTL” when the cache **lacks memory capacity**.

### 5.4. Overly Broad Invalidation or Key Namespace Changes

Price/stock updates may invalidate too many keys, or a deployment changes key prefixes/versions so existing data **becomes unreachable under new keys**. Mixed-version rollouts can also break key compatibility across pods.

**Evidence:** invalidation events, key namespaces/versions, rollouts, invalidation fan-out, miss onset timing. Never automatically assume a bug if invalidation was required for **business correctness**.

### 5.5. Key Mismatches, `Vary`, and Normalization Consistency

Logically identical requests differing in **query parameter order, encoding, locale, `Authorization`, currency, device flags, or `Vary` headers** fragment into countless redundant keys—exploding key cardinality, lowering hit ratios, and driving evictions.

**Evidence:** key schemas, canonicalization rules, distinct normalized key counts, top route/query patterns, response payload equivalence. **Never merge keys across users/tenants solely to boost HIT** if doing so breaks authorization or data accuracy.

### 5.6. Cache Bypasses or Connection Failures

When Redis times out, SDKs often **fall back directly to the database**, spiking origin QPS while cache exporters **log zero MISSes**; gateways may bypass caches due to `Cache-Control` or auth headers. That is a **cache availability/bypass incident**, not a “TTL miss.”

**Evidence:** cache client timeouts, connect errors, bypass reasons, origin QPS, Redis node health, CDN cache status. When shared caches fail completely, scaling app pods dumps even more raw load onto the DB.

### 5.7. Data Prohibited from Caching

Prices, inventory, access permissions, balances, and payment outcomes demand high freshness or strong consistency. **Intentional misses or bypasses** are sometimes mandatory. Optimizing HIT at the expense of wrong data can outweigh a latency outage. Verify **data classification, max tolerated staleness, and business owners** before touching TTLs or stale rules.

## 6. TTLs, Freshness, and Eviction: Two Distinct Mechanisms

**TTL** sets how long an entry counts as fresh per policy; **eviction** actively removes entries due to capacity, algorithms, or events. An entry can be evicted **before TTL**, or sit in memory post-TTL without serving as fresh.

| Aspect | TTL / Expiration | Capacity Eviction |
|---|---|---|
| **Signal** | Expires per age/freshness rule. | Cache cannot retain entry under size/priority limits. |
| **When to suspect** | Periodic miss spikes matching TTL, cyclic fills/expirations. | Rising evictions, memory pressure, key churn; hot keys displaced. |
| **Candidate fixes** | TTL jitter, refresh-ahead, soft/hard TTLs, coalescing. | Size to working set, cache admission, key partitioning, shrink entry size. |
| **Risk of “raising TTL”** | Serves inappropriate stale data; slows invalidations. | Fails to cure evictions if memory remains tight. |
| **Risk of “adding memory”** | Does not fix synchronized expiration waves. | Shifts pressure to node memory or cost. |

### Soft TTL vs Hard TTL

A common pattern separates:

- **Soft TTL:** past this point the entry needs refresh yet **may serve stale** if business policy permits within bounds.
- **Hard TTL:** past this point data **must never be served**, even if origin is down.

Public product descriptions might allow 60 seconds of stale serving; **payment balances, permissions, or checkout state** demand far tighter rules. Soft/hard TTLs are **design patterns**, not universal built-in switches across every cache product.

### TTL Jitter Never Replaces Proper Invalidation

Adding random jitter to TTLs spreads expirations across time. Yet if policy mandates immediate price updates, **never extend TTL or serve stale while delaying price invalidation**. Separate **performance stampedes** from **data-change invalidation rules**.

## 7. Cache Stampedes: Thousands Rebuilding One Value

Cache stampedes happen when many requests **simultaneously** find an entry un-fresh and **call origin/fill independently** instead of sharing one rebuild.

~~~mermaid
flowchart TD
    K["Hot key expires / just invalidated"] --> M["Many requests MISS at once"]
    M --> F1["Origin fetch 1"]
    M --> F2["Origin fetch 2"]
    M --> FN["Origin fetch N"]
    F1 --> D["Origin DB/API overloaded"]
    F2 --> D
    FN --> D
    D --> S["Pools / locks / workers / latency saturate"]
    S --> T["Timeouts, retries, queues, prolonged MISS"]
    T --> M
    C["Coalescing / singleflight / refresh ownership"] -.-> M
    J["TTL jitter / soft TTL / bounded stale"] -.-> K
~~~

### 7.1. Concurrency Example

A hot key receives **12,000 requests/s**. At TTL expiration, origin takes **1.5 seconds** to rebuild the value. If **every request in those 1.5 seconds bypasses cache to origin** without coalescing or limits, the system can launch roughly:

\[
12\,000\;\text{requests/s}\times1.5\;\text{s}
=18\,000\;\text{origin attempts}
\]

**18,000** is an intuitive bound under very simple assumptions, **not a guaranteed live count**. Real concurrency depends on deadlines, networks, queues, pool caps, early failures, backoffs, throttling, and fill timing. Even **a small fraction of 18,000** can overwhelm origin capacity.

### 7.2. Signals to Verify

- Many traces sharing one **cache key class/hot object** hit origin concurrently after an expiration/invalidation.
- **Fetches per cache miss** or origin queries/s spike out of proportion to unique objects needing refresh.
- Origin latency, **pool pending/lock waits**, timeouts, and retries spiral together.
- Cache fill writes **fail or overwrite each other repeatedly**, delaying refill completion.
- Some callers get stale/hit responses while miss callers suffer **extreme tail latency**.

Never export **raw cache keys containing user IDs or tokens** into metric labels. Use bounded **key family/class** labels, or hashed samples in access-controlled logs/traces when hunting specific hot keys.

## 8. Hot Spots: Hot Keys, Hot Shards, and Hot Origins Differ

A **hot key** receives traffic far exceeding normal distribution expectations. A **hot shard/partition** concentrates resource load because one or more keys map to one node/shard. A **hot origin** is a backend overloaded by concentrated misses or refreshes.

| Phenomenon | Signal | Common Mistake |
|---|---|---|
| **Extreme hot key, continuous HITs** | One Redis shard CPU/network/link pegged while origin reads stay low. | Assuming high HIT ratio means the cache is trouble-free. |
| **Hot key just EXPIRED** | Origin fetches/s explode; competing refills. | Calling it genuine demand growth instead of stampede. |
| **Many distinct keys on one hot shard** | Skewed per-shard ops/CPU or hash distribution. | Optimizing one key while ignoring partitioning. |
| **Hot CDN POP/region** | Elevated misses/latency at one POP while others stay healthy. | Checking global CDN HIT and missing the region. |
| **Hot DB query from cache MISS** | Query counts/locks climb as HIT drops. | Scaling app pods drives even more DB queries. |
| **Hot invalidation/write key** | Heavy invalidation/fill races and version churn. | Stretching TTL without fixing update patterns. |

### 8.1. Why Can One Shard Saturate While the Cluster Looks Idle?

Suppose an 8-shard cache routes 60% of operations for one popular key onto **the exact same shard**. Cluster-wide CPU may sit at 25%, yet that shard saturates from **single-threaded execution, network I/O, bandwidth, or hot memory access**.

Adding more shards **rarely fixes a single hot key** if hashing still pins that key to one shard. Inspect **top-key rates, per-node ops, latency, CPU, network, and client concurrency**, choosing appropriate fixes such as L1 locality, request batching, read replication where architecture/semantics allow, or key-distribution redesign.

### 8.2. Which Layer Amplifies Hot Keys?

- **L1 HITs** shield Redis from hot-key reads.
- **Shared L2 HITs** still slam Redis with GETs, potentially saturating a Redis shard even with zero DB load.
- **L2 MISS/stampede** slams DB/origin with duplicate rebuilds.
- **CDN MISS** at one POP dumps load onto the gateway even before app caches engage.

Thus, “add Redis memory” fails when the issue is a **per-shard network hot key**, and “add DB connections” fails when the problem is a single edge POP bypassing cache.

## 9. Multi-Tier Caching: Compute the Right Denominator Before Concluding

Consider 10,000 requests entering a CDN in one window:

- CDN serves **9,000 HITs** and forwards **1,000 MISSes** to the app.
- App L1 serves **700 HITs** and forwards **300 MISSes** to Redis.
- Redis serves **250 HITs**, leaving **50 MISSes** for origin (assuming no retries, background refreshes, or other fallbacks).

Layer by layer:

| Layer | Lookups at Tier | HIT | MISS | Per-Tier Hit Ratio |
|---|---:|---:|---:|---:|
| **CDN** | 10,000 | 9,000 | 1,000 | 90% |
| **App L1** | 1,000 | 700 | 300 | 70% |
| **Shared L2** | 300 | 250 | 50 | ~83.3% |
| **Origin fetch** | Different lookup boundary | — | 50 | Not applicable |

In this idealized sequential path, only **50/10,000 = 0.5%** of incoming requests hit origin. **Never average `(90% + 70% + 83.3%)/3`** to summarize path efficiency; each tier has a different denominator.

If the CDN enables **stale-while-revalidate**, it serves stale while triggering background refreshes, so origin requests **no longer equal 50** under simple sequential subtraction. Retries or multi-key lookups per request complicate the math further and require direct measurement.

### Questions to Pinpoint Where to Intervene

1. Did misses spike at a **CDN POP**, **fresh L1 pods**, or the **Redis cluster**?
2. Does every miss actually propagate down to the next tier?
3. Are **coalescing, retries, refresh-ahead, stale fallback, invalidations, or cache errors** active?
4. Where is the heaviest cost: **DB queries**, **serialization**, **network**, or **one Redis shard**?
5. Are any cohorts receiving **stale or wrong data**, even with fast responses?

## 10. Building Dashboards Linking Caches, Origins, and User Impact

Incident dashboards should connect **cache → origin → user impact**, not merely display hit ratios:

| Group | Key Metrics | Value During Triage |
|---|---|---|
| **User-facing** | Logical success, client p50/p95/p99, 5xx/429/timeouts, deadline misses. | Establishes real impact and severity. |
| **Cache lookups** | HIT/MISS/BYPASS/STALE/REVALIDATE by layer, region, route/key family; sample counts. | Avoids confusing misses with bypasses or mismatched denominators. |
| **Miss load** | Miss lookups/s, unique key families, misses per hot-key class, TTL expirations. | Exposes miss bursts, key churn, invalidations. |
| **Origin load** | Forwarded fetches/s, duplicate fetches, DB query rate, vendor calls, miss-to-origin fan-out. | Exposes stampedes and real miss cost. |
| **Refresh control** | Singleflight followers/waiters, leader fetch latency, lock contention, refresh failures, stale served/age. | Shows whether coalescing cuts load yet stalls callers. |
| **Cache resources** | Redis per-node CPU/network/ops, memory/evictions, connect errors, L1 size. | Separates cache capacity vs hot shards vs origin overload. |
| **Origin resources** | DB pool pending, locks, CPU/IO, query p95/p99, max connections, queue age. | Isolates downstream bottlenecks. |
| **Correctness** | Freshness age, version mismatches, invalidation lag, permission/tenant isolation tests, reconciliation. | Prevents picking unsafe stale/cross-tenant caching for speed. |
| **Changes** | Deploys, key schema versions, TTL/invalidation edits, cache flushes, failovers, CDN purges. | Aligns timelines without asserting automatic causality. |
| **Monitoring coverage** | Cache exporter health, scrape gaps, sample counts, regional synthetics. | Prevents reading dead caches as zero-miss health. |

**Whichever metric turns red first is not necessarily the cause.** DB CPU alerts may fire ahead of cache-miss alerts due to shorter windows. Maintain **event time, detected time, and change time** timelines, proving causal chains across layers via traces and numbers.

## 11. Why Global Hit Ratio Misleads

### 11.1. Shifting Traffic Weights

Consider two data groups:

- **Group A:** public content, highly cacheable.
- **Group B:** payment-method data, lower cacheability and strict deadlines.

| Period | Group A | Group B | Aggregate Hit Ratio by Lookups |
|---|---|---|---:|
| **Before** | 90% lookups, 99% HIT | 10% lookups, 50% HIT | \(0.90\times0.99+0.10\times0.50=\) **94.1%** |
| **After** | 98% lookups, 99% HIT | 2% lookups, 20% HIT | \(0.98\times0.99+0.02\times0.20=\) **97.42%** |

Global hit ratio **climbed from 94.1% to 97.42%**, even as Group B **degraded from 50% to 20% HIT**. Group B's lookup share fell due to traffic mix shifts; B may serve fewer requests yet critical transactions.

Never declare “cache recovered” from aggregates. Compare **lookup shares, sample counts, and hit/miss per identical cohort**, paired with **latency and correctness**.

### 11.2. Other “False Greens”

1. **Cache bypassed without counting MISS:** exporters log only calls hitting cache, keeping hit ratios rosy on remaining calls.
2. **Rising STALE HITs:** latency drops by serving old values while freshness/correctness breaks.
3. **Requests hit 429/503 pre-lookup:** caches serve only surviving traffic; hit ratios climb while users fail.
4. **One hot shard masked by peers:** healthy shards dominate cluster totals while the hot shard times out.
5. **Cold pods drained post-failover:** surviving pods look healthier because traffic moved away—not because the old region recovered.
6. **Overbroad negative caching:** fast cached 404s lift HITs while hiding newly added products.
7. **Fast cached replies skipping auth checks:** cross-tenant cached hits look fast yet leak data.

**Never treat hit ratio as the sole UX SLO.** It is a diagnostic metric explaining performance inside a single cache layer.

## 12. Root-Cause Matrix: Inspecting TTLs, Misses, Shards, and Origin Together

| Observation | Priority Hypothesis | Additional Evidence | Do Not Do Hastily |
|---|---|---|---|
| Miss spikes every 300s precisely; keys expire together. | Synchronized TTLs; periodic stampedes. | TTL distribution, expiration events, fill concurrency. | Flush whole cache or blindly bump DB pool. |
| Misses jump post-deploy; new pods handle heavy load. | L1 cold start or changed key namespace. | Pod age, versions, key prefixes, L2 HITs, warm-up. | Arbitrarily extend TTLs on sensitive data. |
| Memory near ceiling, rising evictions/s, popular keys miss repeatedly. | Capacity/key churn; premature eviction. | Bytes/key, memory policy, working set, key cardinality. | Raise TTL without checking memory caps. |
| HIT stays 99% yet one Redis node CPU/network spikes. | Hot key or shard imbalance. | Per-shard ops, hot-key sampling, network bytes, latency. | Raise DB connections or trust cluster average. |
| Cache MISSes rise and DB queries multiply far faster than MISSes. | Duplicate origin fetches/retries, fan-out, stampede. | Span counts, origin calls/miss, singleflight leaders. | Scale app pods against congested DB. |
| CDN MISSes spike in one POP only. | Cold POP, purge/routing shift, or regional key variance. | Edge cache status, POP ID, origin shield, configs. | Change global TTLs before confirming scope. |
| HIT drops yet origin QPS stays flat. | Coalescing, stale replies, upstream caps, or desynced telemetry. | Followers/waiters, revalidations, rejections, scrape health. | Declare origin overload immediately. |
| Cache timeouts jump while miss counters stay flat. | Cache outage triggering fallback bypass. | Cache client errors, bypass metrics, origin rate. | Assume cache is healthy from hit ratio. |
| Keys vanish post-bulk-update; high invalidation events. | Overbroad invalidation fan-out—or required for correctness. | Data change logs, invalidation scope, versioning. | Disable invalidation disregarding correctness. |
| Freshly filled key immediately misses again. | Key mismatch, race, invalidation-after-fill, ultra-short TTL. | Key derivation/TTL/version, fill/invalidate logs. | Spawn unbounded refresh workers. |
| Fast responses yet wrong prices/stock shown. | Stale data or missing key discriminators. | Comparison against source of truth, versions, policies. | Optimize only latency/hits. |
| Post-singleflight, origin QPS falls yet client p99 climbs. | Followers stall behind slow leader; lock/lease contention. | Leader duration, follower waits, timeouts, fallbacks. | Declare stampede resolved prematurely. |

### Prioritize Checking Counter-Evidence

If suspecting synchronized TTLs, ask: **did many keys truly expire around the fault onset?** If suspecting a hot key, ask: **are per-shard ops skewed and do traces share one dominant key class?** If suspecting evictions, ask: **did evictions climb before the miss burst?** This separates **triggers** from **consequences**, avoiding premature RCA from correlation.

## 13. Assessing Cache/Origin Capacity and Headroom

### 13.1. Origin Bears the **Cost per Miss**, Not Just Miss Count

A miss for a simple product costs one 5 ms query; a miss for a page combining inventory and recommendations fans out into multiple queries, aggregations, and 300 ms vendor calls. Measure **request mix and miss cost per data type**.

| Metric | What You Need to Know |
|---|---|
| **Miss lookups/s** | How many cache lookups went unserved per policy? |
| **Origin calls/s** | How many backend calls actually fired from misses, refreshes, or retries? |
| **Origin CPU/IO/DB locks/pool pending** | Can the backend absorb load or is it stalling/saturating? |
| **Origin request service time** | Time to rebuild one entry—not cache lookup latency. |
| **Singleflight leader/follower counts** | Did misses truly collapse into one origin fetch? |
| **Cache per-shard operations/network** | Is a shard saturating even while origin idles? |
| **Evictions/key churn & memory headroom** | Do hot entries survive across TTLs/working set? |
| **Origin retry attempts** | Can one failed miss fill trigger multiple backend retries? |

### 13.2. Estimating Origin Concurrency

Under steady workload and clean boundaries, Little's Law states:

\[
L\approx\lambda W
\]

If origin genuinely completes **500 fetches/s** with **0.2 s** average sojourn time, average concurrency is ~**100**. If sojourn climbs to 2 seconds while 500 fetches/s **still complete in steady state**, concurrency approaches **1,000**.

**Never apply steady-state formulas during exploding backlogs.** Never confuse **offered origin attempts** with completion throughput when requests reject or time out. In stampedes, pools/queues also cap in-flight concurrency, forcing callers to wait upstream.

### 13.3. Segmented Capacity

No single number like “Redis handles 50,000 QPS” fits every key pattern and payload. A 5 MB value, multi-command pipeline, key scan, or heavy Lua script costs far more than a tiny GET. Likewise, a multi-join DB cache miss differs vastly from a primary-key lookup.

When setting capacity/alerts, account for:

- **Per-node/shard throughput and tail latency**, not just cluster totals.
- **Value-size distributions**, key popularity, serialization/compression overhead.
- **Client connection pools, pipelining/batching**, network limits.
- **Fill/eviction/invalidation churn** during update bursts.
- **DB/vendor quotas** if caches go completely cold or lose a shard/region.
- **Region failover and cold restarts**, never assuming failover traffic lands on warm caches.

### 13.4. Headroom Does Not Fix Itself by Adding Replicas

If a hot key maps to a saturated Redis primary, adding app replicas generates **even more GETs** against that primary. If stampedes overload the DB, raising pool connections worsens lock contention. Scale only **tiers with headroom** while capping aggregate upstream concurrency.

## 14. Designing Telemetry Without Exploding Cardinality

### 14.1. Single Cache Lookup Event

~~~yaml
event_at: '2026-12-01T09:06:12+07:00'
service: product-catalog
environment: production
request_path_class: /product/detail
region: region-a
cache_layer: app_l1
key_family: product_public_detail
key_reference: 'One-way hash, only inside access-controlled traces'
outcome: miss
miss_reason: ttl_expired
lookup_duration_ms: 1.2
age_since_last_refresh_ms: 303000
freshness_policy: stale_allowed_within_60s
origin_fetch_triggered: false
origin_fetch_associated: true
single_flight_role: follower
origin_fetch_reference: 'Protected reference'
user_result: pending
trace_reference: 'Access-controlled trace'
~~~

This is an **illustrative schema**, not a standard Redis, CDN, or OpenTelemetry format. Define real field names, timestamps, and outcomes per stack. Here, the **follower did not trigger an origin fetch** itself, yet linked to the leader's shared fetch (`origin_fetch_triggered: false`, `origin_fetch_associated: true`). Avoid ambiguous booleans that double-count real fetches or fan-out.

### 14.2. Choosing Metric Labels

**Safe under controlled cardinality:** `service`, `environment`, `cache_layer`, `region`, `cache_name`, `key_family`, `route` template, `outcome`, `error_class`, `build_cohort`.

**Unsuitable for time-series labels:** raw `user_id`, `session_id`, `order_id`, email, access tokens, full query strings, full cache keys, or `trace_id`. Hunt specific hot keys via **access-controlled sampled logs/traces, heavy-hitter trackers, or dedicated tooling** rather than millions of time series.

### 14.3. Same Word, Different Instrumentation

- **CDN HIT** describes edge responses; statuses often split across `MISS`, `BYPASS`, `REVALIDATED`, `STALE`.
- **Application L1 HIT** may count every `get` call, even when one request fetches 5 keys.
- **Redis `keyspace_hits`/`keyspace_misses`** reflect Redis-internal command accounting, not directly **HTTP cache hit ratio**.
- **Origin fetches** can stem from foreground requests, background refreshes, prewarming, or retries; separate by source.

Before comparing before/after, record **metric definitions, units, labels, denominators, and schema/rollout changes**.

## 15. Illustrative PromQL for Cache Monitoring

Assume the service instruments `cache_lookups_total` with `cache_layer`, `region`, `key_family`, and `outcome` (`fresh_hit`, `miss`, `bypass`, `stale_served`), plus `cache_origin_fetches_total`, `cache_evictions_total`, `cache_refresh_failures_total`, `cache_refresh_waiters`, and `cache_lookup_duration_seconds_bucket`. All names are **illustrative hypotheses**, not guaranteed defaults across exporters.

### 15.1. Absolute Miss Rate and Clean-Denominator Miss Ratio

~~~promql
# Miss lookups/s by cache layer and region:
sum by (cache_layer, region, key_family) (
  rate(cache_lookups_total{
    service="product-catalog",outcome="miss"
  }[5m])
)

# Miss ratio strictly over fresh_hit and miss lookups.
# Display bypass/stale/revalidate separately when evaluating:
sum by (cache_layer, region, key_family) (
  rate(cache_lookups_total{
    service="product-catalog",outcome="miss"
  }[5m])
)
/
sum by (cache_layer, region, key_family) (
  rate(cache_lookups_total{
    service="product-catalog",
    outcome=~"fresh_hit|miss"
  }[5m])
)
~~~

Never treat a **zero denominator** as 0 miss ratio or healthy cache; mark **no-data/insufficient-traffic** and check service health, CDN traffic shifts, bypasses, and telemetry.

### 15.2. Origin Fetches, Evictions, and Refresh Failures

~~~promql
# Origin fetches/s; counter must separate foreground vs background:
sum by (region, key_family, fetch_reason) (
  rate(cache_origin_fetches_total{
    service="product-catalog"
  }[5m])
)

# Evictions over a 5-minute window:
sum by (cache_layer, region) (
  increase(cache_evictions_total{
    service="product-catalog"
  }[5m])
)

# Refresh failures/s by region and error class:
sum by (region, error_class) (
  rate(cache_refresh_failures_total{
    service="product-catalog"
  }[5m])
)

# Requests currently waiting on a shared refresh:
sum by (region, key_family) (
  cache_refresh_waiters{
    service="product-catalog"
  }
)
~~~

**Note:** Never pass gauge `cache_refresh_waiters` through `rate()` like a counter. If only a counter of past waiting followers exists, `rate(counter)` shows arrival rate of waiters rather than **current waiters**. Eviction counters also differ from TTL expiration counters; track both when exporters support them.

### 15.3. Lookup Latency p95 by Outcome

~~~promql
histogram_quantile(
  0.95,
  sum by (le, cache_layer, region, outcome) (
    rate(cache_lookup_duration_seconds_bucket{
      service="product-catalog"
    }[5m])
  )
)
~~~

This measures latency **strictly inside the instrumented cache client**, excluding origin rebuild time or user E2E. If histograms record only **finished** lookups, callers still blocked on refreshes/locks drop out. Track **coalesced follower wait, origin span latency, in-flight, and user E2E** too.

### 15.4. Same-Path Fetch-to-Miss Ratio

Assuming the counter tracks only **foreground origin fetches triggered by cache misses** without background refreshes or retries:

~~~promql
sum by (cache_layer, region, key_family) (
  rate(cache_origin_fetches_total{
    service="product-catalog",fetch_reason="foreground_miss"
  }[5m])
)
/
sum by (cache_layer, region, key_family) (
  rate(cache_lookups_total{
    service="product-catalog",outcome="miss"
  }[5m])
)
~~~

Use only when `cache_layer`/`region`/`key_family` **share exact scope**, fetch reasons are isolated, and samples suffice. If misses span multiple tiers or skip origin, adapt instrumentation rather than trusting the ratio blindly.

### 15.5. Redis / CDN Exporters Vary

Production stacks expose **`INFO` stats/memory, keyspace hits/misses, evictions, commands, memory policies**, Redis exporters, or **CDN cache statuses**. Metric names vary by exporter/version; **inspect live schemas** before alerting. Never assume a single Redis counter maps directly to business key families or CDN hit ratios.

## 16. SQL Analysis for Per-Cohort Misses and Hot-Key Signals

Warehouse queries over access-controlled logs/events prevent adding millions of Prometheus labels. **PostgreSQL** example on hypothetical `cache_lookup_events` (`event_at`, `cache_layer`, `region`, `key_family`, `key_hash`, `outcome`, `user_request_id_protected`, `origin_fetch_count`).

### 16.1. Miss Rate by Layer and Cohort

~~~sql
SELECT
    cache_layer,
    region,
    key_family,
    COUNT(*) FILTER (
        WHERE outcome IN ('fresh_hit', 'miss')
    ) AS eligible_lookups,
    COUNT(*) FILTER (
        WHERE outcome = 'miss'
    ) AS misses,
    ROUND(
      100.0 * COUNT(*) FILTER (WHERE outcome = 'miss')
      / NULLIF(
          COUNT(*) FILTER (WHERE outcome IN ('fresh_hit', 'miss')),
          0
        ),
      2
    ) AS miss_pct,
    COUNT(*) FILTER (
        WHERE outcome IN ('bypass', 'stale_served')
    ) AS other_outcomes
FROM cache_lookup_events
WHERE event_at >= TIMESTAMPTZ '2026-12-01 09:00:00+07'
  AND event_at < TIMESTAMPTZ '2026-12-01 09:05:00+07'
GROUP BY cache_layer, region, key_family
ORDER BY misses DESC;
~~~

Keep **identical event semantics, sampling, route/key family, and cache layer** across comparisons. Normalize data if a CDN changes status definitions. Sampling can skew totals; note sampling rates and selection logic.

### 16.2. Finding Heavy-Hitter Keys in a Protected Dataset

~~~sql
SELECT
    cache_layer,
    region,
    key_family,
    key_hash,
    COUNT(*) AS lookup_events,
    COUNT(*) FILTER (WHERE outcome = 'miss') AS miss_events,
    SUM(origin_fetch_count) AS recorded_origin_fetches
FROM cache_lookup_events
WHERE event_at >= TIMESTAMPTZ '2026-12-01 09:00:00+07'
  AND event_at < TIMESTAMPTZ '2026-12-01 09:01:00+07'
GROUP BY cache_layer, region, key_family, key_hash
HAVING COUNT(*) >= 100
ORDER BY lookup_events DESC
LIMIT 20;
~~~

**Caution:** Run this against an **access-controlled warehouse**, never directly against a saturated Redis node. `key_hash` must be non-reversible without leaking PII; even hashes can leak behavioral links. `origin_fetch_count` varies by instrumentation—avoid double-counting shared refreshes. Aggregate or mask rare keys before sharing outside.

### 16.3. Separating Hot Keys from Hot Shards

Top-key queries reveal **key popularity**; confirming a Redis shard or CDN POP bottleneck requires **request-time `key → shard/POP` mapping** paired with per-node CPU/ops/network and client latency. Never conclude “top key = bottleneck” from one summary table.

## 17. Triage Decision Tree for Cache Misses, Stampedes, and Hot Spots

~~~mermaid
flowchart TD
    A["Client latency / errors or origin load rising"] --> B["Identify cache layer and user cohort"]
    B --> C{"Did hit/miss/bypass change?"}
    C -->|"Misses rising"| D{"Many requests missing one key/class concurrently?"}
    D -->|"Yes"| E["Stampede? TTL/invalidation/fill race/coalescing"]
    D -->|"No"| F["Cold cache, eviction, namespace churn, traffic mix"]
    C -->|"HIT high yet cache latency climbs"| G["Hot key/shard, per-node ops/CPU/network"]
    C -->|"Bypass/errors rising"| H["Cache outage, policy bypass, or routing"]
    C -->|"Metrics unclear"| I["Verify telemetry, traffic, definitions, no-data"]
    E --> J["Check origin fetches, pools, timeouts, stale, business outcomes"]
    F --> J
    G --> J
    H --> J
    I --> J
    J --> K["Severity by impact; mitigate by bottleneck and freshness"]
    K --> L["Verify recovery by cohort + data correctness + TTL cycle"]
~~~

### Practical Workflow

1. **Define impact:** which pages/routes, users/regions/tenants, p95/p99 latency, timeouts, errors, revenue, or data accuracy.
2. **Verify cache boundary:** CDN, gateway, L1, L2, or DB query/result cache; what exact metric is measured?
3. **Compare traffic and mix:** user demand, request attempts, bypasses, lookups/s; any campaign, deploy, or failover?
4. **Measure MISS and origin:** misses/s, origin fetches/s, duplicate fetches, query cost, per-shard saturation.
5. **Find the trigger:** TTL/expiry, evictions, invalidations, key schema/version, cold pods, cache errors, policy bypasses.
6. **Separate hot keys/partitions:** top key classes, per-node/POP ops, CPU/network, latency, hash distribution.
7. **Assess data sensitivity:** sensitive entries, user/tenant permissions, freshness, price/stock/order impacts?
8. **Assign roles and declare per severity:** if impact/risk warrants, mobilize IC, Technical Lead, cache/DB SMEs, data owner, Comms, Scribe.
9. **Mitigate with verification:** coalescing, origin concurrency caps, TTL jitter/refresh, budgeted warming, key-change rollbacks, or scaling non-bottleneck tiers.
10. **Verify post-change:** E2E latency, misses/origin, backend health, stale age, data correctness, DLQs/queues, previously affected cohorts.
11. **Monitoring and Resolved:** sufficient representative window/TTL cycle, assigned watcher; never close merely because hit ratio climbed.

### Questions to Stay on Track

**If origin QPS jumped:** are many unique keys genuinely missing, or are thousands of requests racing to rebuild **one key**? Across many fresh keys, per-key coalescing **helps little**; address cold caches, key churn, capacity, or admission instead.

**If Redis CPU spiked:** did hit ratio climb or drop? A high-HIT hot key saturates Redis while origin sits idle. Don't tune the DB first.

**If app CPU dropped after enabling stale:** are customers seeing **wrong prices/stock** or restricted data? Fast latency violating correctness remains an incident.

## 18. Selecting Mitigations for the Exact Scenario

| Mitigation | Fits When | Conditions & Risks | Proof of Effectiveness |
|---|---|---|---|
| **Request coalescing / singleflight** | Concurrent MISSes hit one key/computation. | Leader timeouts, stalled followers, multi-instance scope. | Origin fetches/key drop; follower E2E latency and errors meet bounds. |
| **TTL jitter** | Synchronized keys expire together from batch fills. | Won't fix single-key hotspots; never stretch staleness past contract. | Miss spikes flatten; origin peaks drop across TTL cycles. |
| **Refresh-ahead / background refresh** | Critical predictable keys where source permits pre-expiry refresh. | Extra background load; bad data/capacity spikes on bulk refresh. | Fresh HITs rise, origin stays smooth, refresh failures tracked. |
| **Stale-while-revalidate** | Reads tolerating brief staleness. | Data age/accuracy; mandatory authz and invalidations. | User latency drops, stale age within guard, background refreshes pass. |
| **Stale-if-error / fallback** | Temporary origin errors where bounded stale is permitted. | Masks prolonged outages; critical data may forbid stale. | Bounded error reduction while health alerts still fire. |
| **Negative caching** | Verified high-volume lookups for missing IDs. | Stale 404s hide new objects; caching 403/500 risks leaks/errors. | Origin load drops; short TTL and invalidation honor contract. |
| **Hot-key protection / L1 replication** | One high-HIT key saturates one shard. | Memory duplication, inconsistent updates. | Per-shard CPU/latency fall; data consistency passes. |
| **Origin concurrency cap / admission** | Backend saturates from MISSes or refreshes. | Users wait or get rejected; queues need deadlines. | Backend recovers; rejections/timeouts and logical outcomes stay transparent. |
| **Rate-limit origin retries** | Failed miss fills trigger retry waves. | Cache stays stale or fails fast; requires policy. | Retries/fetches fall, goodput rises, errors not inflated. |
| **Expand cache capacity properly** | Working-set evictions on nodes with headroom. | Memory pressure, cost, shard skew unaddressed. | Evictions drop, hot keys stay resident, E2E latency improves. |
| **Roll back key/invalidation regression** | Deploy altered key namespaces or over-invalidated. | Multi-version compatibility, freshness, authz. | MISSes drop while per-version data stays accurate. |
| **Budgeted prewarming** | Cold caches ahead of known traffic events. | Can slam origin, overwrite hot keys, warm stale prices/stock. | Throttled warm-up lifts HIT without exceeding origin capacity. |
| **Controlled cache failover** | Node/POP failure with standby region available. | Cold standby cache, lost session/routing data, post-shift stampede. | Source and target cohorts pass guards without migrating errors. |

### No Single Default Policy Fits All Data

**Product descriptions** may tolerate brief staleness. **Checkout prices, available stock, access permissions, and balances** risk data corruption, policy breaches, or financial loss if stale or cross-tenant. The IC requires **data/business owner** approval for any freshness or consistency change.

## 19. Singleflight and Distributed Refresh Ownership

### 19.1. In-Process Singleflight

Common pattern: when multiple threads miss key K concurrently, **one leader fetches from origin** while followers await its result; once filled and validated, all share the outcome.

~~~text
lookup(K):
    if cache_has_fresh(K):
        return fresh_value(K)

    result = single_flight_by_key(K, function():
        # Inside leader scope, re-check cache to avoid races:
        if cache_has_fresh(K):
            return fresh_value(K)

        if not origin_budget.try_acquire(K.family):
            return permitted_stale_or_explicit_unavailable(K)

        value = fetch_origin_with_deadline(K)
        validate_authorization_and_data_version(value, K)
        store_cache_if_version_current(K, value)
        return value
    )

    if result.ready_within_request_deadline:
        return result.value

    return permitted_stale_or_explicit_unavailable(K)
~~~

This pseudocode **is non-runnable** and illustrates principles only. For sensitive keys, enforce authorization **on cache hits and follower paths too**, not just the leader. Separate permissions in key/namespace structure from the start rather than patching checks downstream.

### 19.2. Multi-Instance: Local Singleflight Is Insufficient

Across **100 pods**, local singleflight still permits **100 leaders fetching the same key**. Options include:

- **Shared refresh locks/leases** with finite TTLs, authorization, and waiter tracking.
- **Origin request coalescing** at the gateway/shared cache tier.
- **Bounded stale serving** so followers avoid blocking.
- **Admission budgets** capping global refreshes per key family/dependency.

These introduce tradeoffs: distributed locks carry latency, cost, and failure modes of their own. If a distributed lock store degrades, anti-stampede logic must never become a new hang bottleneck.

### 19.3. Dangerous Races

| Race | Risk | Guard |
|---|---|---|
| Leader dies mid-fetch. | Followers hang indefinitely. | Lease timeouts, cancellation, budgeted retries, safe fallbacks. |
| Lease expires while old leader runs. | Two leaders race; stale data overwrites fresh. | Versioning/CAS, fencing tokens, monotonic source checks. |
| Invalidation lands between fetch and fill. | Old data gets written back post-update. | Versioned keys, version comparisons, invalidation epochs, commit ordering. |
| Followers lack independent deadlines. | Origin QPS falls yet user calls hang to timeout. | Follower wait deadlines, explicit stale/error outcomes. |
| Overbroad lock key. | Unrelated keys serialize behind one lock. | Scope tightly to exact key/group; maintain fairness. |
| Inconsistent/narrow lock keys across pods. | Duplicate leaders fail to coalesce. | Canonical key formats and unified ownership. |
| Unjittered retries on leader failure. | Second herd on lock release. | Backoff, budgets, structured failure handling. |

**Never use distributed locks to promise exactly-once side effects.** Stampede guards cut duplicate fetches; authoritative correctness requires proper versioning, transactions, and authorization.

### 19.4. Measuring True Effectiveness

Coalescing succeeds only when all hold:

- **Origin fetches/s drop** relative to miss lookups/s in the same scope.
- **Leader fetch latency and failures** remain bounded.
- **Follower wait p95/p99** and user E2E stay within deadlines.
- Zero prolonged **refresh lock contention** or single-service bottlenecks.
- Leader failures or pod restarts trigger zero **recovery herds**.

## 20. TTL Jitter, Refresh-Ahead, and Bounded Stale Serving

### 20.1. TTL Jitter

Suppose base TTL \(T=300\) seconds and policy permits \(\pm10\%\) variance:

\[
T_{\text{actual}}=T\times U(0.9,\;1.1)
\]

Entries carry TTLs between **270 and 330 seconds** barring early invalidation/eviction. Uniform distribution is **one example**. Where data enforces a **hard max freshness**, jitter **must never** push TTL past that cap—jitter only downward toward earlier expiry.

**TTL jitter spreads multi-key expirations**, yet does not stop stampedes on **one single hot key**: thousands still hit its single expiry instant unless protected by coalescing/refresh/stale/admission.

### 20.2. Refresh-Ahead and Probabilistic Early Expiration

**Refresh-ahead:** proactively refreshes keys pre-TTL based on recent hits, criticality, and origin budgets. Avoid refreshing the entire keyspace on a shared schedule, which recreates bursts.

**Probabilistic early expiration:** lets requests trigger early refreshes with probability rising near TTL expiry so keys refill ahead of expiration. Requires **refresh ownership/coalescing and budgets**, otherwise multiple “selected” requests stampede together.

### 20.3. Stale-While-Revalidate

Once past soft TTL yet before hard TTL:

1. Serve **stale** if permitted for that data class.
2. One leader refreshes **without blocking concurrent callers**.
3. Track `stale_served_count`, data age, and background refresh success/failures.
4. If refreshes keep failing past hard TTL, enforce **explicit error/alternate fallback** per policy—never extend staleness infinitely.

For **security, authorization, or financial** data demanding strict freshness, never turn on stale serving just to turn latency green. Freshness changes mid-incident require **data-owner review**.

### 20.4. Negative Caching

When heavy traffic queries definitively **non-existent** objects, short 404 caching cuts origin load—provided:

- Keys incorporate **tenant, scope, and target** to prevent information leaks.
- Short TTLs pair with invalidation upon object creation.
- Never blindly cache authorization/permission denials that lag policy updates.
- Never cache **transient 500s/timeouts** as “not found,” breaking valid items.
- Track **negative hits, stale negative outcomes**, and newly created-object visibility separately.

### 20.5. Decision Matrix by Data Classification

| Data Type | Stale Tolerable? | Notes |
|---|---|---|
| **Versioned static assets/images** | Usually yes, with immutable URLs/keys. | Never mix private/public assets; version/purge cleanly. |
| **Public product descriptions** | Often within product-owner bounds. | Legal/price text may still require fast updates. |
| **Prices & promotions** | Depends on product policy and price-lock point. | Stale displayed prices spark disputes or mischarging. |
| **Inventory / reservations** | Typically demands tight consistency. | Never commit stock reservations solely from cached stock. |
| **Permissions / tenant ACLs** | Rarely tolerates staleness beyond security policy. | Cross-tenant leak risk; invalidation must be reliable. |
| **Balances / charges / payment state** | Requires authoritative verification and strong contracts. | Never report paid/unpaid from unverified stale caches. |
| **Recommendations / optional extras** | Usually flexible when permitted. | Still bound stale age and monitor. |

**Principle:** Cut stampedes by **cutting origin fan-out**, never by silently trading away data correctness.

## 21. Data Correctness, Authorization, and Cache Failure Safety

Cache incidents can look purely performance-related while hiding **security or business-integrity flaws**. Dropping `tenant_id` from a cache key to lift hit ratio leaks Customer B's data to Customer A; serving expired promotional prices mischarges checkouts.

### 21.1. Pre-Policy Correctness Checklist

1. **Source of truth:** where does canonical data live; is cache purely derived or primary state?
2. **Identifiers and namespaces:** do keys isolate tenant, region, locale, permissions, variants, versions, and objects?
3. **Freshness contract:** are hard max ages, update invalidations, and fail-closed rules defined?
4. **Authorization:** do permissions remain enforced on cache hits, stale replies, and coalesced followers?
5. **Write/read consistency:** post-price/stock update, how long can stale entries serve, and how does checkout verify?
6. **Invalidate–refresh races:** can pre-update fetches overwrite post-update versions?
7. **Key collisions:** canonical normalization, encoding, hash versions—especially during mixed-version deploys.
8. **Error caching:** can negative caches or transient errors hide newly created items or permission grants?
9. **Sensitive data:** do cache logs, keys/values, or debug dumps leak PII/tokens; are traces access-controlled?
10. **Failover consistency:** do standby regions, CDN POPs, and Redis replicas match freshness and authz policies?

### 21.2. Separating Safe Read Paths from Write/Transaction Paths

In e-commerce, you can safely:

- Allow **product descriptions** 30–60s staleness during slow origin if product-owner approved.
- Require **final prices, reservations, and payment state** to validate against authoritative sources at transaction time regardless of cached catalog pages.
- Refuse to fake checkout success if authoritative price/stock validation is unavailable.
- Preserve **idempotency and reconciliation** on writes when users retry slow pages/checkouts.

An intervention lowering p95 while showing **wrong prices or cross-tenant data** fails mitigation. Any security/data risk triggers dedicated workflows and risk-based severity, even for tiny cohorts.

### 21.3. Avoid “Flushing the Whole Cache”

Wiping an entire cache can:

- Turn **every subsequent request** into a miss, causing a fleet-wide **cold-cache stampede**.
- Push DB CPU, locks, pools, and vendor calls past capacity.
- Destroy primary/session state if any cache slice stores non-derived data.
- Break data retention or disrupt older app versions.

Use **scoped, owned invalidation with warm-up/admission plans** only to purge bad data—never flush as a reflex to low hit ratios.

## 22. Severity Classification and Incident Command

### 22.1. Impact Matters More Than MISS Percentage

There is no universal “HIT below 90% = SEV2.” Base severity on:

| Factor | Question |
|---|---|
| **User impact** | How many users, requests, or logical transactions slow down, fail, or miss deadlines? |
| **Business criticality** | Are static pages slow or are checkout/pricing/sensitive permissions broken? |
| **Scope** | One POP, region, shard, tenant, key family, or system-wide? |
| **Trajectory & blast radius** | Are misses/s, origin fetches, backend queues, or pool waits accelerating or spreading? |
| **Data/security** | Wrong stale prices/stock, cross-tenant leaks, auth mismatches, or transaction side effects? |
| **Mitigation options** | Are coalescing, safe stale, origin capacity, failovers, rollbacks, and approvers ready? |
| **Duration** | How long have deadlines slipped; will the next TTL expiry cycle re-trigger? |

A 20-point HIT drop on a non-critical cache may be minor; **one mis-cached permission key** can demand urgent security escalation even with normal MISS and latency charts.

### 22.2. Role Assignments

| Role | Responsibility |
|---|---|
| **Incident Commander (IC)** | Scope/impact, severity, recovery priorities, change coordination, comms cadence, state calls. |
| **Technical Lead** | Maps request/cache/origin paths, analyzes misses/evictions/stampedes/hot shards, tests hypotheses, designs mitigations. |
| **CDN/gateway owner** | POPs, purges, cache statuses, stale/revalidation, edge-to-origin routing, WAF/limits. |
| **Application/cache owner** | L1/L2 key schemas, TTLs, coalescing, refreshes, client errors, rollout configs. |
| **Redis/infra/platform SME** | Node/shard ops, CPU/network/memory/evictions, replication, quotas, failovers, capacity. |
| **Database/origin SME** | Origin query cost, locks, pool pending, downstream headroom, refill correctness. |
| **Data/security/product owner** | Stale/negative-cache correctness, authz, prices/stock, sensitive data, risk acceptance. |
| **Communications Lead** | Updates on degraded journeys, safe workarounds, scope, next update times. |
| **Scribe** | Timeline, metrics, changes, actors, hypotheses, evidence, approvals, handoffs. |

Small teams combine roles. However, **changes to freshness, authorization, or transactional data require policy approvals**; ICs never bypass data guards merely because origin is saturated.

### 22.3. One Incident or Multiple Incidents?

One TTL stampede can fire **CDN MISS, Redis latency, DB connection pool, 5xx, and checkout latency** alerts simultaneously. When sharing one source and wave, **link alerts into one incident** with per-dependency workstreams. Only split if **an independent fault or secondary impact requires separate recovery**—linking causal proof rather than hiding scope.

### 22.4. Declaration Summary Template

~~~text
Incident: INC-CACHE-271
State: RESPONDING; Severity: provisional SEV2 per impact policy
Impact: product pages and partial checkout slow/failing in region A
Impact start: 09:02, estimated from client RUM and origin metrics
Cache scope: CDN → app L1 → shared L2, key family product_public_detail
Evidence: HIT fell 99.5%→75%, misses/s ~60→3,000, DB pool wait rising
Hypothesis: TTL/invalidation burst and concurrent origin fills on same key
Unknown: whether pricing/inventory correctness is impacted
IC: on-call; TL: Product service; SMEs: cache/DB/data
Next action: trace sampled hot key, cap origin concurrency
Next update: 09:20; Comms aligned to verified scope
~~~

Production records need **dates, timezones, actors, and data sources**, not just `HH:MM`. Teams detect faults at different metric lags, so “first alert fired” never proves “impact began there.”

## 23. End-to-End Scenario: Flash Sale, Hot Key, and Stampede

**Hypothetical scenario:** A featured product page receives **12,000 requests/s**; `product_public_detail` dominates traffic. Public product records cache at edge, app, and Redis; descriptions permit **up to 60s staleness** with product-owner sign-off, yet **final prices/stock** must validate via a separate business path before order confirmation.

Pre-event, the tracked cache layer runs at **99.5% HIT** (~**60 misses/s** at one lookup per request). One hot product key drives **70% of traffic** (~8,400 lookups/s). Many keys warmed together with identical TTLs; a catalog-update invalidation expires entries right as origin slows.

### 23.1. Metrics Across Phases

| Signal | 08:55 — Baseline | 09:06 — Incident | 09:19 — Mitigating | 09:33 — Stabilizing |
|---|---:|---:|---:|---:|
| **Lookups/s at tracked tier** | 12,000 | 12,000 | 12,000 | 12,000 |
| **Fresh HIT ratio** | 99.5% | 75% | 90% | 99.2% |
| **Miss lookups/s** | 60 | 3,000 | 1,200 | 96 |
| **Miss-driven origin fetches/s** | ~55 | ~2,600 | ~120 | ~75 |
| **Safe origin capacity for mix** | ~500 fetches/s | ~500 fetches/s, overloaded | ~500 fetches/s | ~500 fetches/s |
| **User-facing product p95** | ~170 ms | ~4,500 ms | ~350 ms | ~190 ms |
| **Client timeouts / 5xx** | Low | Spiking sharply | Down, still present | Back in policy band |
| **DB pool wait / query latency** | Low | High | Falling | Steady |
| **Refresh waiters / stale served** | Low | Uncontrolled | Coalescing + bounded stale | Low and monitored |
| **Checkout price/stock data** | Accurate per source | Needs separate check | Mandatory separate check | Reconciled & E2E pass |

**How to read:**

- At 09:06, **3,000 misses/s** does not equal **3,000 origin fetches/s**. Separate metrics show ~**2,600 forwarded fetches/s**; the gap reflects coalescing, rejections, stale serving, or semantic differences requiring explicit tracking.
- Origin's verified capacity is ~**500 fetches/s**, so **~2,600** offered calls cause clear overload. Never subtract `2,600 − 500` to claim exact DB queue counts because timeouts, drops, and in-flight work vary.
- At 09:19, HIT is only **90%** yet origin fetches fall to ~**120/s** thanks to guarded coalescing/stale. Technical load dropped, while errors and stale correctness still require verification.
- At 09:33, origin fetches drop and user latency recovers—**not yet Resolved** until the next TTL cycle, checkout paths, and data pass checks.

### 23.2. Hypothesized Causal Chain to Investigate

~~~mermaid
flowchart TD
    A["Keys warmed together / catalog invalidation"] --> B["TTLs expire together; hot key MISSes"]
    B --> C["Multiple pods rebuild / fetch origin concurrently"]
    C --> D["DB queries and connection pool overload"]
    D --> E["Origin latency climbs / refreshes fail"]
    E --> F["Prolonged MISSes; client retries and timeouts"]
    F --> C
    G["Singleflight + bounded stale + origin budget"] -.-> C
    H["TTL jitter + targeted refresh + version guard"] -.-> B
~~~

**This is an investigation hypothesis**, never proven solely because a deploy coincided with misses. Inspect traces, cache fill/invalidation logs, and DB query timings to separate TTLs, invalidation, or pre-existing origin lag.

### 23.3. Incident Command Timeline

| Time (UTC+07:00) | Observation / Decision | Evidence / Owner |
|---|---|---|
| **08:55** | Cache and origin baselines steady; campaign launch approaching. | On-call checks prewarm, hit/miss, DB quotas, synthetics. |
| **09:00** | Launch opens; demand steady ~12,000 lookups/s at tracked tier. | Log campaign/traffic marker; do not auto-declare. |
| **09:02** | Product-page p95 and partial checkout deadline misses climb. | **Estimated impact start**, RUM and synthetics. |
| **09:05** | Origin pool wait, miss burst, and user SLI alerts fire. | **DETECTED**; verify samples/telemetry. |
| **09:06** | HIT 75%, ~3,000 misses/s, ~2,600 origin fetches/s, DB overloaded. | On-call suspects stampede; checks layer and hot key. |
| **09:08** | IC declares provisional SEV2 by impact, opens bridge, assigns roles. | IC, Product TL, CDN/Redis/DB SMEs, data owner, Comms, Scribe. |
| **09:11** | Traces show concurrent refills on same key; aligned expiries/invalidations. | Strong evidence for TTL + refill race hypothesis; single root cause open. |
| **09:15** | IC approves origin fetch cap, per-key coalescing, max 60s stale **strictly for public descriptions**; prices/stock excluded. | Change owner, data approval, rollback plan, success metrics. |
| **09:19** | Origin fetches ~120/s, page p95 ~350 ms; HIT 90%, residual errors remain. | **Mitigating**, never declare Resolved. |
| **09:24** | Team checks invalidation ordering, cache versions, checkout E2E; catches one POP with high MISSes. | Opens POP workstream while keeping clear user scope. |
| **09:29** | Affected POP handled safely; DB pools and refreshes steady with zero global flush. | Technical Lead confirms extended scope handled. |
| **09:33** | HIT 99.2%, misses ~96/s, origin ~75/s; latency/timeouts pass initial guards. | IC enters **MONITORING**, 20-minute window watching TTL cycle. |
| **09:43** | Representative expire/refresh cycle produces zero secondary spike; checkout prices/stock accurate. | Data + Cache owners verify; Monitoring continues. |
| **09:53** | Stability window met; previously failing cohorts, E2E, and data pass criteria. | IC confirms **RESOLVED**, logs sources and residual risks. |
| **09:58** | Communications Lead updates customers on recovery. | Notification timestamp distinct from `recovered_at`. |
| **10:10** | Bridge closes; hands off TTL jitter, prewarm, and alert tests. | CLOSED; postmortem and owned action items proceed. |

### 23.4. Reading Timestamps Accurately

- **Impact start:** 09:02, **detected:** 09:05 → **3-minute** detection delay.
- **Declared:** 09:08 → detection to declare **3 minutes**.
- **Mitigation action:** 09:15; **initial improvement:** 09:19 (kept distinct).
- **Monitoring:** 09:33–09:53 → **20 continuous minutes** per illustrative criteria.
- **Impact start to recovered decision:** 09:02–09:53 = **51 minutes** per convention.
- **Public update:** 09:58, **Closed:** 10:10; neither adds to downtime once impact ended earlier.

This reflects **one incident**, not multi-incident MTTD/MTTR averages. If later evidence shifts `impact_end`, log **evidence-backed `impact_end`** and **decision timestamp** separately via audited correction rather than silent edits.

### 23.5. Why Not Flush the Cache or Widen the DB Pool?

**Flushing the cache:** turns every key into a miss, slamming the DB. When one hot key or group stampedes, global flushes explode the blast radius.

**Widening the DB pool:** adds competing queries onto an already-overloaded DB; connection limits are not throughput capacity. Address queries/locks/IO and prioritize **coalescing + origin-budget admission**.

**Enabling stale for all data:** speeds up pages while **corrupting checkout prices, stock, or auth**. Allow bounded stale strictly on approved data classes with versioned authoritative checks at transaction time.

**Extending TTLs infinitely:** hides the next expiration wave while creating correctness debt—and never helps a hot shard overloaded by HITs.

## 24. Sample Action Card and Change Approval

~~~yaml
incident_id: INC-CACHE-271
severity: SEV2
state: RESPONDING
action_id: MIT-03
reason: 'Product detail MISS burst; concurrent origin fetches on same hot key'
hypothesis_confidence: probable_not_confirmed
scope:
  cache_layer: app_l1_and_shared_l2
  key_family: product_public_detail
  region: region-a
owner: 'Product Technical Lead'
decision_owner: 'Incident Commander'
approval:
  change_policy: required
  data_owner: 'Permits max 60s stale on public descriptions only'
action:
  single_flight: enabled_for_public_product_details
  max_stale_age_seconds: 60
  origin_concurrency_budget: 'Bounded to verified capacity'
excluded_from_stale:
  - final_checkout_price
  - inventory_reservation
  - authorization_and_tenant_acl
risks:
  - 'Followers may time out if leader fetch stalls'
  - 'Invalidation race could serve prior version'
  - 'Per-pod L1 cannot coalesce fleet-wide without shared guard'
rollback: 'Restore config per change policy; never flush entire cache'
verify:
  - 'Origin fetches/s and DB pool waits fall'
  - 'Client p95/p99, errors, and deadline misses fall'
  - 'Stale age stays under hard cap; prices/stock stay accurate'
  - 'No stampede recurrence across TTL cycle'
next_check_at: '2026-12-01T09:19:00+07:00'
~~~

**Purely an illustrative coordination record**, not a runnable config for Redis, CDNs, or Kubernetes. Size concurrency caps from **verified origin capacity** and specify fallback behavior when budgets exhaust. Maintain full audits with actors, approvers, checkpoints, and rollback paths.

## 25. Communicating During Cache and Product-Page Incidents

To customers, “cache stampede” is internal jargon. Public updates should explain **which features are slow/broken, which cohorts are impacted, any data caveats, and when the next update arrives**. Never expose sensitive keys, shard layouts, internal endpoints, or unverified root causes.

### Initial Update Template

> **09:10 — Investigating.** Some users in region A are experiencing slow product-page loads or missing content. We are inspecting product data serving and related checkout impacts. Next update at 09:25.

### Mitigating Update Template

> **09:20 — Mitigating.** We adjusted product-content serving and refresh behavior. Page load times have improved, though some requests may still run slow. Details required at order placement continue to be validated through authoritative transaction checks. Next update at 09:35.

### Monitoring Update Template

> **09:35 — Monitoring.** Product pages are operating more steadily while engineering verifies previously affected regions, displayed data accuracy, and stability across content refresh cycles. We will update once verification completes.

### Resolved Update Template

> **09:58 — Resolved.** Product-content serving was verified stable at 09:53. Engineering verified product-page experience, related transaction outcomes, and data accuracy against recovery criteria. We continue improving serving resilience during high traffic.

**If evidence shows wrong prices, wrong stock, or data leaks**, never use the “slowness only” template above. Update the impact statement immediately with business/security owners and the Communications Lead per policy.

## 26. Monitoring and Resolved Criteria: Beyond Green HITs

### 26.1. Entry Criteria for Monitoring

- **User p95/p99, logical success, and deadline misses** return to expected ranges across affected cohorts.
- **Misses/s, origin fetches/s, duplicate refreshes, and backend queues/pools** stop growing uncontrollably.
- Degraded cache layers, POPs, and hot shards have owners, with no cohort hidden in aggregates.
- Stale, negative-caching, TTL, and coalescing policies operate **within correctness bounds** approved by data owners.
- Residual backlogs, refresh failures, or low-sample groups carry **plans, watchers, and active verification**.
- Plans include observing across a **meaningful TTL/expiration cycle or data-change window**, never just 2 minutes post-warm-up.

### 26.2. Recovery Evidence Pack

| Criteria Group | Mandatory Scoped Evidence | Traps to Avoid |
|---|---|---|
| **User journey** | E2E product page/checkout, latency, errors, deadlines per cohort. | Great cache HIT alongside client timeouts. |
| **Cache semantics** | HIT/MISS/BYPASS/STALE/REVALIDATE and sample counts at exact tier. | Confusing bypass/no-data with low misses. |
| **Origin capacity** | Origin fetches, pool pending, DB query p95/locks/IO healthy with headroom. | Watching only app CPU or Redis HIT. |
| **Stampede guard** | Duplicate fills/leaders/followers, lock waits, refresh failures bounded; holds across expiry cycle. | Singleflight lowers origin QPS while followers time out. |
| **Hot spots** | Per-shard/POP ops, latency, CPU/network verified. | Low cluster average hiding one saturated shard. |
| **Freshness** | Stale age/hard TTL, invalidation lag, data matches source of truth. | Faster pages showing wrong prices/stock/ACLs. |
| **Privacy/security** | Zero cross-tenant leaks; keys/headers isolate permissions; data-owner sign-off. | Merging keys to lift HIT across tenants. |
| **Cohort coverage** | Impacted regions, tenants, routes, versions, key families measured or synthetically probed. | Zero-traffic POP assumed healthy. |
| **Backlog/secondary impact** | Pending queues, retries/DLQs, related transactions reconciled. | Closing when cache recovers while order pipelines lag. |
| **Stability** | Representative Monitoring window or business cycle without recurrence. | One green point immediately post-fill. |
| **Decision** | Technical Lead/cache+origin SMEs and data owner confirm; IC logs sources/timestamps. | Bot auto-resolving when HIT crosses threshold. |

### 26.3. Recovery Must Survive the Next TTL Cycle

Merely **re-warming the entire keyset** pushes hit ratio up right away. If keys still share a 300-second TTL from that warm-up, **stampedes can return 5 minutes later**. Recovery checks must span a **representative expire/refresh cycle** or approved controlled test proving guards withstand expiration. The 20-minute window in the scenario is **illustrative**, not universal.

If low traffic prevents key expirations during Monitoring, run active probes and document **evidence bounds** rather than mistaking quiet charts for proof.

### 26.4. When Mitigations Only Protect Partially

Origin concurrency caps may stabilize the DB while **15% of users hit 503**. Bounded stale may keep product pages up while **checkout pricing/stock paths fail**. Here, state remains **MITIGATING/RESPONDING or conditional MONITORING per policy**, never full-scope **RESOLVED** while serious customer impact persists.

### 26.5. Recurrence

If miss/origin bursts return during Monitoring, the IC re-evaluates severity, updates workstreams, and returns to **RESPONDING** per policy—**resetting** continuous stability windows. Post-Resolved recurrences create new events under **reopen or linked-incident** policies while keeping historical timestamps intact.

## 27. Blameless Postmortems and Verifiable Action Items

### 27.1. Post-Incident Questions

1. **Who was impacted?** Users/operations, regions/POPs/tenants, latency, errors, price/stock/correctness?
2. **Initial trigger?** Synchronized TTL expiry, invalidation change, Redis outage, cold L1, key-schema deploy, or flash crowd?
3. **Amplification path?** Lookups, misses, origin fetches, retries, and duplicate same-key fills?
4. **Choke layer?** Edge, L1, L2 shard, DB pool, queries/locks, vendor quota, network, or coalescing leader waits?
5. **Observability:** why did dashboards show only global HIT; were per-region, expired, evicted, stale, bypass, and hot-shard metrics missing?
6. **Data contracts:** were freshness rules, permissions, and invalidation ordering known and accessible mid-incident?
7. **Mitigations:** why pick stale/coalescing/admission vs rollback; did rejections or stale data harm users?
8. **Secondary fallout:** DB queues, payment/order retries, DLQs, client timeouts, or receiving POPs/regions?
9. **Recovery:** did checks span post-warm-up TTL cycles, hot keys, and low-traffic cohorts?
10. **Prevention:** missing cache capacity, key partitioning, TTL jitter, prewarm budgets, correctness tests, or fault injection?
11. **Roles/authority:** were IC, technical owners, security/data owners, and approvals clear for safe action?
12. **Lessons:** do action items carry owners, deadlines, and acceptance tests rather than vague wishes?

### 27.2. Systemic Analysis Over Blaming Individuals

Weak conclusion: **“On-call forgot to warm the cache.”** More useful analysis:

> “The warm-up tool assigned an identical TTL to all keys within one minute; the app lacked jitter or cross-pod refresh ownership. Dashboards showed only aggregate HIT without duplicate origin fetches or per-key-family misses, so stampede impact surfaced late via DB pool waits. Runbooks lacked hard freshness guards for pricing data.”

This pinpoints **fixable design and observability conditions** instead of demanding responders “be more careful.”

### 27.3. Illustrative Action Items

| Finding | Action | Illustrative Owner | Acceptance Criteria |
|---|---|---|---|
| Identical 300s TTLs expired together. | Apply bounded TTL jitter and budgeted refresh-ahead. | Cache/platform owners | 50,000-key expiry drill keeps origin within guards and freshness valid. |
| Many pods fetched one hot key simultaneously. | Add coalescing/shared refresh ownership, timeouts, version guards. | Application owner | 10k-QPS single-key load test meets origin-call and follower-p99 targets. |
| Hot Redis shard saturated despite good HIT. | Add per-shard ops/latency, hot-key analytics, L1/read distribution. | Redis/platform owners | Hot-key injection alerts exact shard with zero wrong stale data. |
| Cache evictions unmonitored. | Add working-set, key-churn, eviction counters, capacity sizing. | Observability owner | Memory-pressure test cleanly separates evictions from TTL expiry. |
| Origin fetches multiplied on cache miss. | Add origin concurrency budgets and scoped fetch/miss metrics. | Backend owner | Cold-cache simulation stays within DB capacity and logs rejections. |
| Global HIT hid region A misses. | Dashboard of `cache_layer × POP/region × key_family` with sample counts. | Monitoring owner | Single-POP miss injection fires alert even with green aggregate. |
| Stale risk could mask wrong prices. | Classify data freshness and test checkout authoritative price/stock checks. | Data/product owners | Stale-catalog game day still validates accurate prices/stock at checkout. |
| Keys lacked tenant/auth isolation. | Audit canonical keys, Vary/auth rules, cross-tenant tests. | Security/backend owners | Cross-tenant tests never leak across warm or cold caches. |
| Recovery skipped TTL cycle validation. | Require representative expire/refresh and synthetic checks. | Reliability owner | Post-refill expiry game day passes without recurrence. |
| Runbook suggested broad flushes. | Revise runbook for scoped invalidation, budgeted prewarm/admission, approvals. | Incident program owner | Drill confirms on-call avoids global flushes and recovers safely. |

Production items require **owners, deadlines, priorities, tickets, and recorded acceptance test evidence**. Never close items after merely adding Redis RAM or changing TTLs without proving **better UX and correctness**.

## 28. Game Day: Reproducing Cache Misses, Stampedes, and Hot Keys

### 28.1. Goals

Drills must test three **distinct yet related** failures: broad misses from working set/TTLs, duplicate origin fetches from stampedes, and a hot shard even at high HIT. Run inside **approved environments** with capacity guards, sandbox data, halt triggers, and rollbacks.

| Drill Round | Safe Fault Injection | What Must Be Proven |
|---|---|---|
| **Cold L1 pods** | Canary rollout with empty caches on a few pods. | Sees L1 HIT drop while L2/origin hold; budgeted prewarm. |
| **Synchronized TTLs** | Fill test keys with identical TTLs and spike traffic at expiry. | Identifies miss burst; jitter/refresh trims peak. |
| **Hot key TTL expiry** | High-traffic public key hits slow test origin. | Singleflight/coalescing limits duplicates; followers meet latency guards. |
| **Hot Redis shard at high HIT** | Skew synthetic reads onto one test shard. | Per-shard metrics catch it instead of trusting cluster average. |
| **Capacity eviction** | Shrink sandbox cache memory or inject bounded key churn. | Separates eviction from expiry; avoids bad TTL fixes. |
| **Invalidation-after-fill race** | Mutate test data mid-refresh. | Versioning/CAS blocks stale overwrites of newer data. |
| **Cold CDN POP or failover** | Route test cohort to unwarmed POP/region. | Regional/POP dashboards and origin budgets respond cleanly. |
| **Cache outage → bypass** | Inject bounded cache client timeouts. | Origin admission protects backend; BYPASS/no-data metrics stay accurate. |
| **Stale catalog vs prices** | Stale test catalog paired with authoritative checkout checks. | Pages load fast while transactions stay accurate. |
| **Recovery herd** | Relax limits simultaneously after test origin recovers. | Coalescing, jitter, and pacing prevent secondary peaks. |

### 28.2. Game-Day Flow

1. **Baseline:** state expected HIT/MISS/origin fetches, user p95, correctness, cache resources.
2. **Bounded fault:** trigger one branch (TTL, cold cache, hot shard, or invalidation).
3. **Track timestamps:** verify event start, detection, cohort scope; compare MISS/s vs origin/s.
4. **Simulated declaration & roles:** IC, Technical Lead, CDN/cache/DB owners, data/security, Comms, Scribe.
5. **Select mitigation:** hypothesis, counter-evidence, owner, approval, scope, rollback, expected metrics.
6. **Verify impact:** are users still rejected/timing out; is stale valid; is origin genuinely healthy?
7. **Test next TTL cycle:** never stop right after a single warm-up.
8. **Handoff and postmortem:** timeline, missing guards, owners, acceptance tests.

### 28.3. Passing Criteria

- Team distinguishes **broad key misses, single-key stampedes, and high-HIT hot shards**.
- Tracks **cache hit/miss, origin fetches, duplicate fills, backend saturation, and user E2E** together.
- Avoids **global cache flushes** or blindly widening DB pools.
- Gains **data-owner sign-off** for stale/TTL/negative-cache edits with zero cross-tenant leaks.
- Backs actions with **rollbacks, origin concurrency budgets, and monitoring owners**.
- Validates recovery across a **TTL/refresh cycle** with per-cohort synthetics.
- Outputs postmortem **action items and acceptance tests**.

Never trigger production traffic spikes, keyspace flushes, mass invalidations, or test data corruption in live customer environments without approvals, isolation, impact limits, and recovery plans.

## 29. Response Runbook: From Miss Burst to Recovery

~~~text
1. CONFIRM USER IMPACT
   Client p95/p99, errors/timeouts, logical outcomes, data correctness.

2. IDENTIFY CACHE BOUNDARY
   Browser/CDN/POP, gateway, L1 pods, Redis L2, DB/result cache.

3. READ STATES AND DENOMINATORS
   Fresh HIT, MISS, BYPASS, STALE, REVALIDATE, sample counts.

4. COMPARE RATES
   User requests, cache lookups/s, MISS/s, origin fetches/s, retries.

5. FIND TRIGGER
   TTL expiry, eviction, invalidate/purge, key version, cold start, outage.

6. FIND HOT SPOTS
   Hot key class, per-shard/POP ops, CPU/network, hot origin query path.

7. INSPECT SLOW PATHS
   Singleflight leader/followers, refresh locks, pool waits, DB latency.

8. ASSESS FRESHNESS AND AUTHZ
   Tenant isolation, auth/ACL, prices/stock, negative/stale policies.

9. DECLARE AND DELEGATE
   Impact-based severity, IC, TL, CDN/cache/DB/data SMEs, Comms/Scribe.

10. MITIGATE SAFELY
    Coalescing, origin budget, targeted TTL/refresh, scoped rollback.

11. VERIFY BY USERS + ORIGIN
    Not just higher HIT: p95, goodput, 429/5xx, pools, stale age, correctness.

12. WATCH RECURRENCE CYCLE
    Expire/refresh, warm origin, previously failing regions/POPs, owner, window.

13. RESOLVE / COMMUNICATE
    IC logs evidence/timestamps; Comms states exact scope.

14. LEARN
    Blameless postmortem, sizing, alerts, runbook, game day.
~~~

### Incident Commander Checklist

- [ ] Verified **user and data impact**, not merely HIT/MISS ratios?
- [ ] Confirmed **cache layer and denominator** for every key metric?
- [ ] Separated **MISS, BYPASS, STALE, and REVALIDATION** with sample counts?
- [ ] Calculated **MISS lookups/s and origin fetches/s** over identical scope?
- [ ] Checked **TTL/expiry, eviction, invalidation, key namespace, cold pods**?
- [ ] Inspected **per-shard/POP/key-family hot spots** rather than cluster averages?
- [ ] Recognized that **one high-HIT hot key** can still saturate a Redis shard?
- [ ] Checked **follower waits, leader fetches, refresh failures, and retry fan-out**?
- [ ] Cross-checked **origin DB pools/locks/IO and overall logical goodput**?
- [ ] Obtained **data/security owner sign-off and freshness guards** for stale/TTL/key changes?
- [ ] Refused to weaken access control or tenant isolation to raise HIT?
- [ ] Backed every mitigation with **actor, approver, scope, rollback, and checkpoint**?
- [ ] Accounted for **rejected users** when applying admission/load shedding?
- [ ] Verified across the **next TTL cycle or representative synthetic**, avoiding fake warm-cache greens?
- [ ] Verified previously failing **cohorts/POPs/regions**, rejecting false no-data greens?
- [ ] Checked **DB, queues, checkout, and price/stock correctness** fallout?
- [ ] Confirmed Resolved from **evidence**, keeping public notice timestamp separate?
- [ ] Assigned **owners/acceptance tests** in the postmortem for missing guards?

## 30. Common Mistakes

| Mistake | Why Wrong | How to Avoid |
|---|---|---|
| **99% HIT means zero cache problems.** | One hot key/shard can saturate despite high HIT. | Per-shard ops/latency, hot keys, user E2E. |
| **A 2% HIT drop is tiny impact.** | Misses/s multiply sharply from high-HIT baselines. | Calculate MISS/s, origin fetches, and capacity. |
| **MISS equals origin request.** | Coalescing, stale, bypass, refreshes, retries alter ratios. | Separate scoped counters and fetch reasons. |
| **Cache misses are always TTL.** | Could be evictions, cold caches, key churn, bypass, or cache errors. | Inspect expirations/evictions/invalidations and layers. |
| **All misses are stampedes.** | Many cold unique keys lack duplicate same-key fills. | Access-controlled key-class traces and fetch duplication. |
| **Local singleflight covers the whole fleet.** | N pods still launch N leaders. | Shared refresh ownership/budgets where needed. |
| **Adding Redis shards always fixes hot keys.** | The hot key still pins one shard. | L1 caching, read distribution, semantics-safe replication/fan-out. |
| **Raising TTLs indefinitely.** | Stale data, slow invalidations, price/auth risks. | Freshness contracts, soft/hard TTLs, data approvals. |
| **Negative-caching every error.** | 500/403s get served wrongly or leak access states. | Negative-cache strictly by error contract with TTL/invalidations. |
| **Flushing caches to clean up.** | Triggers cold-cache stampedes and origin overload. | Scoped invalidation and budgeted warm-up. |
| **Widening DB pools when DB slows.** | Worsens lock/IO contention and concurrency. | Origin budgets, query analysis, coalescing. |
| **Low p95 after stale means recovered.** | May serve old/wrong data or keep returning 429s. | Business correctness, age, errors, user deadlines. |
| **Low origin QPS means every request is fine.** | Followers may stall or reject. | Coalesced waits, timeouts, logical goodput. |
| **One healthy POP means whole CDN is fine.** | Other regions suffer cold caches/high misses. | Per-POP/region/cohort recovery checks. |
| **Zero cache metrics means zero MISSes.** | Exporter broken or traffic bypassing cache. | Coverage checks, origin/edge/client observations, synthetics. |
| **Fixing invalidation by dropping tenant from key.** | Risks cross-tenant data leaks. | Properly scoped key schemas, authz, security tests. |
| **Resolving immediately after prewarm.** | Next TTL cycle can re-trigger stampede. | Observe refresh/expiration cycles and guards. |
| **Blaming on-call for “not adding cache RAM.”** | Hides concurrency, key skew, or design flaws. | Blameless analysis of capacity, guards, and observability. |

## 31. Self-Check Exercises and Answers

### Exercise 1 — Computing MISSes

A cache layer receives 12,000 lookups/s (one lookup per request) at 99.5% fresh HIT. How many misses/s occur?

**Answer:** \(12{,}000\times0.005=60\) misses/s, assuming identical **cache boundary** and denominator.

### Exercise 2 — By What Factor Did MISSes Jump?

At the same 12,000 lookups/s, HIT falls from 99.5% to 75%. Find the new misses/s and multiplier.

**Answer:** New miss ratio 25% → **3,000 misses/s**. Jumping from 60 to 3,000 is a **50x increase**. Never conclude origin load also grew exactly 50x if coalescing or fallbacks exist.

### Exercise 3 — Origin Fetches vs MISSes

A system observes 1,200 miss lookups/s and 120 miss-triggered foreground origin fetches/s with matching scope and no background/retry calls. What is the forwarding ratio?

**Answer:** \(120/1{,}200=0.10\), or **10%**. Coalescing/stale may be working, yet verify **follower latency, rejected demand, and correctness** before declaring recovery.

### Exercise 4 — Single-Key Stampede

A key sees 12,000 requests/s, expires, and origin takes 1.5 seconds to rebuild with no coalescing so every request hits origin. Roughly how many origin attempts can fire in 1.5 seconds?

**Answer:** \(12{,}000\times1.5=18{,}000\) attempts in the idealized model. Real counts differ due to pools/timeouts/admission/networks; treat as a **duplicate fan-out warning**, not an exact prediction.

### Exercise 5 — 99% HIT Yet Redis Is Slow

A Redis cluster averages 25% CPU and 99% HIT, yet one shard hits 100% CPU while most traffic targets one hot key. Can cache bottlenecks be ruled out?

**Answer:** **No.** A hot shard can saturate even on pure HITs. Inspect per-node/shard ops, network, latency, and key popularity; widening DB pools will not help.

### Exercise 6 — TTL or Eviction?

A cache has a 10-minute TTL, yet hot keys disappear after 40 seconds alongside rising evictions/s and memory hitting limit. What should be checked first?

**Answer:** **Capacity eviction / key churn**, not TTL expiration. Inspect working set, entry sizes, policies, churn, and memory/sharding; raising TTLs may do nothing.

### Exercise 7 — Cold Cache Post-Deploy

A rollout boots 20 new pods. L1 HIT plunges suddenly while Redis L2 HIT stays high and DB QPS holds flat. Can we conclude an origin stampede?

**Answer:** **Not yet.** It may simply be L1 cold start absorbed by L2. Inspect pod age/rollout, L2 load/latency, and origin fetches; never equate every L1 miss with a DB miss.

### Exercise 8 — Same HIT Per Group Yet Shifted Traffic

Before: Group A is 90% of lookups at 99% HIT; Group B is 10% at 50% HIT. After: Group A is 98% at 99% HIT; Group B is 2% at 20% HIT. Find aggregate HIT before and after.

**Answer:** Before **94.1%**; after **97.42%**. Despite a prettier aggregate, Group B degraded severely. Compare by **cohort and traffic mix**.

### Exercise 9 — Two Cache Tiers

CDN sees 10,000 requests with 9,000 HITs. 1,000 reach L1, which hits 700 and sends 300 to Redis; Redis hits 250, leaving 50 misses for origin. In this sequential model, what fraction of incoming requests fetch origin?

**Answer:** **50/10,000 = 0.5%**. Never average the three hit ratios because their denominators differ. Adjust math if background refreshes or retries exist.

### Exercise 10 — Coalescing Across 100 Pods

Each pod runs local singleflight while 100 pods simultaneously miss one key. At most how many leaders can run if each pod gets at least one concurrent request?

**Answer:** Up to **100 leaders**, one per pod. Reducing further requires shared refresh ownership, origin budgets, or shared-tier coalescing plus follower deadlines.

### Exercise 11 — Stale Serving for Checkout Prices

The checkout-pricing origin slows down; on-call suggests 5-minute stale-while-revalidate across the entire checkout API to cut latency. Reasonable?

**Answer:** **Not by default.** Final prices, stock, and payment terms carry correctness risks governed by contracts and data owners. Bound staleness strictly to **approved product-description content** while validating checkout against authoritative sources.

### Exercise 12 — Negative Caching the Wrong Error

The catalog origin returns 500 due to a DB timeout; a change proposes caching it as “product not found” for 30 minutes. What is the risk?

**Answer:** **Broken semantics.** Transient 500 is not 404; caching “not found” hides valid products long after the DB recovers. Classify errors and honor TTL/invalidation contracts without mis-caching faults.

### Exercise 13 — TTL Jitter

TTL is 300 seconds with uniform jitter from 90% to 110% of TTL. What is the resulting TTL range?

**Answer:** **270–330 seconds**, assuming freshness policy allows up to 330 seconds. Under a strict 300-second hard ceiling, never pick parameters exceeding the limit; jitter strictly inside safe bounds.

### Exercise 14 — Leader Refresh Stalls

Singleflight drops origin QPS from 2,000 to 10/s, yet followers wait 20 seconds and time out because the leader hangs. Can mitigation be declared successful?

**Answer:** **No.** Origin load fell while users still fail. Enforce leader leases/deadlines, follower timeouts, policy-compliant stale/error fallbacks, and measure E2E outcomes.

### Exercise 15 — Invalidation Race

Worker A fetches an old version, Worker B updates data and invalidates the key, and Worker A then writes the old version back. Name the issue and guard.

**Answer:** **Stale overwrite after invalidation.** Enforce versioning/CAS, invalidation epochs, or commit/fill ordering controls so caches never resurrect stale values post-update.

### Exercise 16 — Does High Cache HIT Prove Proper Authorization?

A page responds quickly, yet its cache key omits `tenant_id` and serves another tenant's data. Is this an acceptable performance win?

**Answer:** **No.** It risks cross-tenant data leakage; treat as a security/correctness incident, fix key scoping/authz, and audit exposed data. Hit ratio never outranks access control.

### Exercise 17 — Origin Queue Post-Stampede

After coalescing, cache HIT climbs and Redis stabilizes, yet the DB still holds heavy pending queries and checkout timeouts climb. Can the whole incident be Resolved?

**Answer:** **No.** Inspect DB backlog/queues, client outcomes, origin retries, and impacted cohorts. Cache-tier improvement does not prove business journeys recovered.

### Exercise 18 — Timestamps

Impact begins 09:02, detected 09:05, declared 09:08, mitigation 09:15, Monitoring 09:33, Resolved 09:53, public update 09:58, Closed 10:10. Find detection delay and impact-to-recovered duration.

**Answer:** Detection delay **3 minutes**; 09:02 to 09:53 is **51 minutes** per scenario convention. Notice and Closed times do not define impact end.

### Exercise 19 — Zero Traffic After POP Shift

Post-failover, region A's POP shows blank cache hit ratios and 0 errors because traffic shifted to POP B. Does that prove POP A recovered?

**Answer:** **Not yet.** Zero requests in A means no-data, not healthy POP A. Check routing/POP B, valid synthetics or representative traffic, and verify A directly if within scope.

### Exercise 20 — Testing the TTL Cycle Post-Prewarm

A team warms 100,000 keys with a uniform 5-minute TTL. Post-warm-up, HIT hits 99.9% and latency looks great, before the next expiry hits. Resolve right away?

**Answer:** **Insufficient proof against stampede recurrence.** Uniform TTLs can expire 100,000 keys together 5 minutes later. Observe or drill across an expiration cycle with origin budgets, jitter/coalescing, and correctness checks.

## 32. Conclusion

**Cache misses, cache stampedes, and hot spots are related yet distinct problems requiring different remedies.** Miss ratio reflects lookup-miss probability at one tier; stampedes reflect **concurrent duplicate rebuild attempts** upon losing freshness; hot keys/shards reflect **skewed load distribution** capable of saturating nodes even at near-100% HIT.

To diagnose accurately, examine **cache layers, HIT/MISS/BYPASS/STALE definitions, lookups, misses/s, origin fetches, key/shard/POP distributions, TTLs/evictions, and E2E user outcomes** within identical windows. A tiny hit-ratio dip at high traffic can multiply misses dramatically; effective coalescing can drop origin fetches while still stalling followers; unsafe stale policies can turn latency bugs into severe data breaches.

During incidents, the Incident Commander coordinates **TTL jitter, coalescing, bounded refresh/stale, hot-key defenses, admission, and capacity guards** with approvers and rollbacks. **Never resolve solely on green cache HITs**: confirm origin recovery, all affected user cohorts, data correctness, and survival across a representative TTL/refresh cycle. Blameless postmortems, runbooks, and game days turn those lessons into **durable prevention and trustworthy recovery for live operations**.
