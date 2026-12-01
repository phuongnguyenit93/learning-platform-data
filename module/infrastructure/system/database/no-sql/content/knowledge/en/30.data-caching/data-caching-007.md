# Hot Keys, Load Distribution, and Replicating Read-Heavy Data

In a NoSQL system, data may be split across hundreds of shards and a cache cluster may span many nodes, yet **a single key** can still absorb the vast majority of traffic. A newly promoted product, a viral post, an exchange rate referenced by every transaction, or a shared configuration can generate tens of thousands of reads per second against the exact same key.

If every request routes to the same cache shard or database partition, the node owning that key can overload even while all other nodes sit mostly idle. This is the **hot key** problem. The solution is not merely adding nodes: you must identify **whether the hotspot sits at the key, partition, network link, cache tier, or data source**, and then pick appropriate measures such as **application-local L1 caches, replicating read copies across cache shards, CDNs, request coalescing, proactive refreshes, and consistency controls**.

This lesson belongs to the **Data Caching** chapter, **Database No SQL** module. After studying it, you should be able to:

- Distinguish **hot keys**, **hot partitions**, **hot shards**, and **cache stampedes**.
- Quantify concentrated load and estimate **how many read copies are actually needed**.
- Understand when read-heavy data can be replicated **without breaking business correctness**.
- Design **L1 local cache – L2 distributed cache – origin NoSQL** hierarchies and refresh mechanisms.
- Understand why **read replication is not an automatic fix for hot writes**.
- Implement examples in Java, Redis, and relevant NoSQL systems.
- Build dashboards, benchmarks, and runbooks for when a key suddenly becomes too hot.

> **Core principle:** for a **hot read key**, distribute **reads that can safely be served from valid copies**, without necessarily splitting the authoritative source data. For a **hot write key**, resolve **write authority, invariants, and contention** before thinking about splitting keys or adding copies.

---

## 1. What Is a Hot Key?

A key is considered *hot* when its operation volume **is large enough to place significant pressure on the resource responsible for serving that key**.

Example:

```text
product:sku-001       35,000 GET/s
product:sku-002          120 GET/s
product:sku-003           90 GET/s
product:sku-004           75 GET/s
...
```

`sku-001` is hot not because the record is larger. It is hot because of **access frequency** and the cost of serving each access.

In Redis Cluster, a cache key maps to a hash slot; that slot belongs to a specific primary. If all `GET product:sku-001` calls land on one primary, that node can saturate while other primaries still have spare capacity.

In a partitioned database, point-read queries for a specific partition key similarly funnel most load onto one small set of nodes/replicas.

### 1.1. The Definition Depends on Resources

A key receiving 3,000 QPS may go unnoticed if it is a 100-byte value served from RAM, yet become dangerous if every read triggers cross-shard queries, transfers a 2 MiB payload, or performs heavy decryption/authorization.

**There is no universal QPS threshold** declaring a key hot across every NoSQL system.

### 1.2. Separating Frequency from Cost

Use a conceptual metric:

\[
\operatorname{Pressure}(k)
\approx \operatorname{Rate}(k)
\times \operatorname{CostPerOperation}(k).
\]

`CostPerOperation` may represent CPU, IOPS, network bytes, connection hold time, or a weighted combination. Measure it in practice; this formula is simply an analytical lens.

---

## 2. How Do Hot Key, Hot Partition, and Hot Shard Differ?

| Phenomenon | Scope of concentration | Example | Typical remediation |
| --- | --- | --- | --- |
| **Hot key** | One logical key | `product:sku-001` | L1 cache, replicated read copies, coalescing |
| **Hot partition** | One partition/range holding many keys or one large key | `tenant:mega-customer` | Change partition key, bucketing, caching, query tuning |
| **Hot shard** | One node/shard receiving heavy load | Many hot partitions on same shard | Rebalance, scale capacity, tune placement |
| **Hot replica** | One replica overly favored by clients | All reads sent to nearest replica | Replica-aware load balancing, concurrency caps |
| **Hot endpoint** | One API experiencing high request rate | `/api/products/sku-001` | CDN, caching, rate limiting, payload trimming |
| **Hot field / atomic value** | One counter/document updated continuously | `likes:video-1` | Sharded counters, aggregation, escrow if valid |
| **Cache stampede** | Many requests rebuilding the same entry together | Key TTL expires | Single-flight, refresh-ahead, TTL jitter |

A hot key **can cause** a hot partition and a hot shard, yet a hot shard can also result from **many moderate keys** landing on the same node.

### 2.1. Why Adding Shards Does Not Necessarily Solve a Hot Key

```text
Before: 3 cache shards
  Shard A: HOT KEY + 300 cold keys
  Shard B: 500 cold keys
  Shard C: 500 cold keys

After: 6 cache shards
  Shard A: HOT KEY + fewer cold keys
  B,C,D,E,F: mostly idle
```

If hashing/routing for the hot key still sends every request to A, **A's load for that key does not drop**.

### 2.2. Moving a Hot Key Is Not Distributing Hot-Key Load

Migrating a hot slot from A to D relieves A while turning D into the new hotspot. **Moving ownership** differs from **serving the same logical read from multiple copies**.

---

## 3. "Hot Data" Is Not Necessarily a "Hot Key"

In caching, *hot data* sometimes refers to the **frequently accessed subset**, e.g., 5% of products driving 80% of reads. A hot key is narrower: **one or a few keys whose load exceeds their owner's capacity**.

Example:

```text
1 million product keys
  30,000 frequently read keys
  1 single key accounts for 28% of GET/s
```

Addressing the whole "working set" may mean adding RAM and tuning eviction. Addressing **one single key** means spreading reads for that key.

### 3.1. What Do LRU/LFU Do?

- **LRU** prefers retaining recently used items.
- **LFU** prefers retaining frequently used items.

If the hot key is already cached with a ~100% hit rate, boosting retention with LFU **won't help**: the bottleneck is now the cache node's network/CPU, not cache misses.

### 3.2. High Cache Hit Rates Can Still Overload

```text
Cache hit ratio = 99.9%
One hot key = 40,000 GET/s
One cache node capacity under SLO = 15,000 GET/s
```

The cache looks "highly effective" by hit ratio yet **lacks capacity on that specific node**.

---

## 4. Skewed Access Distributions: Zipf and Heavy Tails

In many real systems, accesses are uneven across keys. One conceptual model is the **Zipf distribution**:

\[
P(k)=\frac{k^{-s}}{\sum_{j=1}^{N}j^{-s}},
\]

where \(k\) is popularity rank and \(s>0\) represents skew. This models some workloads, **not every application**.

### 4.1. Consequences

When top-ranked popular keys attract most requests, hashing keys uniformly across shards only balances **key counts**, not **QPS**.

### 4.2. Bursty Popularity

A normally quiet key can suddenly turn hot when:

- A celebrity shares an article.
- A flash sale or ticket drop opens.
- A buggy API client loops requests.
- Dashboards poll a shared config continuously.
- Simultaneous process restarts wipe L1 caches.
- A livestream has millions of viewers polling the same status.

Capacity planning must evaluate **spike duration** and recovery behavior, not just daily average QPS.

### 4.3. A Key Can Be Hot per Tenant or Region

`settings:global` may be hot in Region A while quiet in Region B. A tenant-prefixed key may be hot only for a mega-tenant. Measure by **failure domain and network path**, not just cluster-wide top keys.

---

## 5. Where Is the Bottleneck for a Hot Read Key?

A read traverses multiple layers:

```text
Client
   |
   v
API gateway / authentication
   |
   v
App instance (local L1 cache)
   |
   v
Distributed cache cluster (L2)
   |
   v
Source NoSQL / materialized view
```

A hot key can saturate any layer:

| Layer | Potential bottleneck | Symptoms |
| --- | --- | --- |
| API gateway | Connections/QPS per route | `429`/`503`, long queues |
| App instance | JSON serialization, deserialization, GC | High CPU, rising p99 |
| L1 cache | Lock contention, eviction, memory | Slow even locally |
| L2 cache | NIC, event loop, CPU, hot slot | One Redis node at 100% load |
| Network | Cross-AZ bandwidth/RTT | Rising egress, latency spikes |
| Origin NoSQL | Hot partition, IOPS, index/read amplification | Database read p99 climbs |
| Replica path | One overloaded replica, lag | High read latency or stale data |
| Refresh worker | Concurrent recomputes | Stampedes and refresh storms |

### 5.1. Do Not Infer Root Cause from a Single Metric

High CPU on a Redis node is not always a hot key: it could be a heavy Lua script, key scans, huge payloads, or compaction/persistence depending on the implementation.

### 5.2. Measure What Actually Serves Traffic

Inspect per-key `GET/s`, payload size, cache hit rate, CPU/cycles, network MB/s, and per-node latency. **Optimizing the resource actually hitting its ceiling** is what pays off.

---

## 6. Quantifying Load on a Hot Key

Suppose a service has:

- Total read traffic: 100,000 requests/s.
- Hot key share: 36%.
- One cache node sustainably serves ~9,000 reads/s at this payload size and p99 target.
- Target max node utilization: 70% to preserve headroom.

Hot key load:

\[
Q_{\mathrm{hot}}=100\,000\times 0.36
=36\,000\ \mathrm{reads/s}.
\]

Target capacity per copy:

\[
Q_{\mathrm{copy}}=9\,000\times0.70
=6\,300\ \mathrm{reads/s}.
\]

Minimum read copies needed under even distribution:

\[
N_{\min}
=
\left\lceil \frac{36\,000}{6\,300}\right\rceil
=6.
\]

**This is a hypothetical exercise**, not a rule saying "create six Redis keys everywhere." It shows that copy count must come from **effective load, capacity under SLO, and headroom**, not cluster storage size.

### 6.1. Load Is Never Perfectly Balanced

If routers use random selection or caller-based hashing, traffic across copies can skew. `N=6` assumes roughly even distribution; in practice measure per-copy p95/p99 and provision margin for skew.

### 6.2. Copies Can Generate Write Fan-Out at the Source

If every update must refresh six copies, the system incurs **write fan-out** and version-drift risk. Under high update rates, replicating keys can worsen total load.

### 6.3. Don't Forget Other Hot Data on the Same Node

A node may already host several other hot keys. Safe capacity **per copy** must subtract existing background load rather than taking an empty-node benchmark throughput.

---

## 7. Little's Law Explains Why Latency Explodes

In steady state:

\[
L=\lambda W,
\]

where:

- \(L\): average number of requests in flight inside the system.
- \(\lambda\): steady-state throughput.
- \(W\): average time a request spends in the system.

If 10,000 reads/s take 2 ms:

\[
L=10\,000\times0.002=20
\]

roughly 20 concurrent requests in flight on that call path.

If latency climbs to 50 ms at the same arrival rate:

\[
L=10\,000\times0.05=500.
\]

In-flight concurrency surges, queues and connection pools fill up, and tail latency deteriorates further.

### 7.1. One Hotspot Hurts Other Endpoints

A cache node holds many keys. A hot key driving queues up **slows down cold keys on the same node too**, even if those keys see only a few QPS.

### 7.2. Splitting Reads Must Shrink Queues, Not Just Look Good in Total QPS

If you create copies while routers keep favoring copy A, load never spreads. Track **in-flight counts, p99, and actual routing share** per target.

---

## 8. Measuring and Detecting Hot Keys Without Metric Explosion

A naive approach counts accesses per key. In a system with tens of millions of keys, attaching `key` as a metric label on `requests_total` causes **cardinality explosion**, eating RAM and blowing up metrics storage costs.

### 8.1. Recommended Telemetry Sources

- Engine/server key-level statistics if supported at acceptable overhead.
- Sampled access logs with sensitive identifiers redacted or hashed.
- Heavy-hitter sketches: Space-Saving, Count-Min Sketch paired with candidate tracking.
- Sampled tracing by endpoint/shard/partition.
- Client-side instrumentation: top-K key groups or route categories.
- Cache node CPU, QPS, hits/misses, egress bytes, and p99.
- Origin hot partition metrics and throttling.
- Network/link utilization per AZ/region.

### 8.2. Heavy Hitters

For example, track the top 100 keys on each cache shard and export **estimated requests/s** and cost to a dashboard instead of creating a time series per key.

Count-Min Sketch estimates frequencies in bounded memory with **bounded error and collisions**. Space-Saving tracks heavy-hitter candidates, though its algorithmic assumptions must still be understood.

### 8.3. Separate Reads from Writes

A key with:

```text
GET/s = 50,000
SET/s = 1
```

differs completely from:

```text
GET/s = 500
INCR/s = 50,000
```

The first can be served from multiple read copies. The second requires protecting **atomic writes and contention**.

### 8.4. Never Log Sensitive Keys

Cache keys may embed user IDs, emails, session tokens, or tenant IDs. When surfacing hot keys, apply governed pseudonymization/hashing, access controls, and proper retention.

---

## 9. Before Optimizing, Verify "Real Hotspot" vs. "Bad Measurement"

Misleading signals include:

- Measuring the entire endpoint instead of the logical cache key.
- One buggy client retrying aggressively, multiplying QPS.
- Cache miss rate spiking from eviction rather than hot-hit CPU.
- A huge payload saturating network bandwidth even at low request rates.
- Missing origin indexes making every miss very expensive.
- One shard running compaction/backups rather than serving a hot key.
- Connection pools pinned to one node due to client routing bugs.
- A hot key caused by infinite frontend polling.

### 9.1. Quick Investigation Checklist

1. **Which top keys** drive how much QPS?
2. Per-key hit/miss and cache fill rates?
3. CPU/network/IO on the owning node?
4. P95/p99 for that key vs. other keys?
5. Sudden burst, retry loop, or bot traffic?
6. How many requests hit the origin when cache is bypassed?
7. Is a consistency bug causing the app to reload repeatedly?
8. Did a recent key-layout or TTL change funnel routers onto one slot?

Identify the **root cause** before throwing extra copies or shards at the problem.

---

## 10. Read-Load Distribution Strategies

| Strategy | Strengths | Trade-offs | Best fit |
| --- | --- | --- | --- |
| **Local L1 cache** | Each app instance serves reads from its own RAM | Staleness, per-instance memory, invalidation | Read-heavy, rarely updated hot keys |
| **Distributed L2 cache** | Shares cache across instances, curbs origin reads | Each key still has one owner/shard | Large working sets, cross-instance sharing |
| **Multiple logical read copies** | One hot key gets multiple owners, splitting GETs | Update fan-out, versioning, routing | Individual ultra-hot keys, small payloads |
| **Read replicas** | Multiple DB nodes serve reads | Lag, consistency, routing, replication cost | Read-only / eligible eventual reads |
| **CDN / edge cache** | Keeps content close to users | Purge/TTL, public vs. private cache-control | Public, cacheable content |
| **Materialized read model** | Shapes data to match a query pattern | Sync lag, extra storage and pipeline | Read-heavy aggregates |
| **Single-flight** | Collapses concurrent misses into one origin fetch | Waiters, timeouts, cross-instance gaps | Stampedes on miss/refresh |
| **Prewarming / refresh-ahead** | Avoids miss bursts | Refresh cost, stale on failure | Known upcoming hot keys |
| **Rate limit / load shedding** | Protects system beyond capacity | Some clients throttled/rejected | Incidents, invalid/abusive traffic |

Techniques are not mutually exclusive. An architecture often combines **L1 + L2 + single-flight + bounded fallback**, reserving multiple logical copies for a few extreme hot keys.

---

## 11. Multi-Tier Cache Architecture: L1 – L2 – Origin

```mermaid
flowchart TD
    C[Clients] --> LB[Load balancer]
    LB --> A[App instance A]
    LB --> B[App instance B]
    LB --> D[App instance C]
    A --> LA[L1 local A]
    B --> LB2[L1 local B]
    D --> LC[L1 local C]
    LA -->|miss| R[Distributed L2 cache]
    LB2 -->|miss| R
    LC -->|miss| R
    R -->|miss| O[Source NoSQL]
```

### 11.1. L1 Local Cache

Each app instance retains a copy of hot values in local memory. Across 40 app instances receiving balanced traffic and hitting L1, L2 load for a hot key can **drop dramatically**.

### 11.2. L2 Distributed Cache

L2 shares data across instances, preventing every instance from hitting the origin whenever L1 misses or restarts. L2 is typically larger than L1, though every GET incurs a network hop.

### 11.3. Origin

The origin is the NoSQL database or an appropriate authoritative read model. It must be able to rebuild caches after eviction or failure under a clear consistency policy.

### 11.4. Compound Miss Rate

With \(Q\) reads/s and L1 hit rate \(h_1\), requests reaching L2 are roughly:

\[
Q_{\mathrm{L2}}=Q(1-h_1).
\]

If L2 achieves hit rate \(h_2\) **on the requests that missed L1**:

\[
Q_{\mathrm{origin}}=Q(1-h_1)(1-h_2).
\]

This is a simplified probabilistic model. In production, request/key correlations, stampedes, refresh-ahead, and retries shift actual traffic.

### 11.5. An Example

Hot key at 30,000 GET/s, 98% L1 hit rate:

\[
Q_{\mathrm{L2}}=30\,000\times0.02=600\ \mathrm{GET/s}.
\]

If L2 hits 99% of those 600 requests, the origin sees roughly:

\[
600\times0.01=6\ \mathrm{GET/s}.
\]

**This is an illustrative calculation**, not a guaranteed hit rate during cold app starts or cache invalidation waves.

---

## 12. Local Replication: Replicating Hot Values into Every App Instance

When a value is small, rarely changes, and is read continuously, an L1 local cache acts as **read replication** right next to compute.

Example:

```text
L2 Redis holds product:sku-001
    |
    +--> App A holds L1 copy for 10 seconds
    +--> App B holds L1 copy for 10 seconds
    +--> App C holds L1 copy for 10 seconds
    +--> ...
```

During the valid TTL, GETs avoid calling Redis altogether.

### 12.1. Pros

- Eliminates network hops.
- Relieves pressure on a single hot Redis key/slot.
- Cuts tail latency.
- Scales throughput linearly with app instances.
- Avoids maintaining multiple logical Redis copies for moderate hotspots.

### 12.2. Costs

- Extra RAM per instance.
- Updates/invalidations arrive at slightly different times.
- Newly restarted instances start cold.
- Consecutive requests may hit instances holding different versions.
- Cache keys must enforce tenant/permission scoping where needed.

### 12.3. Truly Hot Keys Often Fit L1 First

If a hot value is small and permits a few seconds of staleness, tuning L1 is usually simpler than adding L2 copies. However, for data that must reflect updates immediately, local TTLs may fail the contract.

---

## 13. Choosing L1 TTL: Freshness vs. Refresh Load

TTL governs **how long a copy can be served** after entering the cache.

An example:

```text
Product title/description
  L1 TTL = 5 seconds
  L2 TTL = 2 minutes
  Origin = canonical product document
```

These numbers are **hypothetical**, not universal thresholds. Base them on:

- Maximum acceptable staleness.
- Update frequency.
- Impact if users view stale data.
- Origin/L2 capacity during refreshes.
- Stampede risk and dropped invalidations.
- Session read-your-writes / monotonic-reads requirements.

### 13.1. TTL Does Not Provide Strong Consistency

If L1 caches a copy at T0 and the source changes at T0+1 ms, L1 can return old data until refresh. **Short TTLs only bound age under cache assumptions; they do not provide cross-instance consistency.**

### 13.2. TTL and Versioning

You can store:

```json
{
  "productId": "sku-001",
  "revision": 82,
  "payload": {"title": "Product A"},
  "fetchedAt": "2026-11-14T08:00:00Z"
}
```

Revisions prevent old updates from overwriting newer ones when keys carry monotonic revisions. However, without knowing **revision 83 already committed at the origin**, revision 82 may still be served as valid within TTL.

---

## 14. TTL Jitter: Preventing Simultaneous Expirations

Suppose 500 app instances start together at 09:00 with an exact 60-second TTL. At 09:01, all 500 L1 entries expire together, spiking L2 load.

**TTL jitter** adds controlled random variance:

\[
TTL_{\mathrm{effective}}
=
TTL_{\mathrm{base}}\times(1+J),
\]

where \(J\) is drawn from a bounded distribution, such as \([-0.1, 0.1]\) in an example.

```text
App A expires after 54 s
App B expires after 58 s
App C expires after 63 s
App D expires after 66 s
```

### 14.1. Jitter Must Respect Freshness SLOs

If data may be stale by at most 60 seconds, never add positive jitter letting a copy live 66 seconds while still treated as valid.

Either use **jitter that only subtracts from TTL** or separate soft-refresh deadlines from hard-expiry deadlines.

### 14.2. Jitter Does Not Solve Single-Instance Stampedes

Multiple threads missing **one key on the same app instance** can still query L2 concurrently. Use single-flight / request coalescing.

### 14.3. Jitter Does Not Prevent L2/DB Cold Starts

When the entire cache cluster flushes or restarts, every L1 misses regardless of prior TTLs. Plan prewarming, rate limiting, and origin protection.

---

## 15. Single-Flight: One Key, One Origin Load

**Single-flight** merges concurrent requests waiting on **the same key** into one fetch/refresh within a scope.

```text
100 requests read product:sku-001
               |
               v
       Local L1 cache MISS
               |
               v
       Single-flight group
           |         |
           |         +--> 99 callers wait for result
           v
      1 query to L2/origin
           |
           v
        Populate L1 cache
           |
           v
      Return to 100 callers
```

### 15.1. Scope Matters

In-process single-flight only merges requests inside one process. If 100 instances start cold together, the origin can still see ~100 fetches.

Distributed refresh coordination or a shared L2 can help, provided you account for lease expiry, stale locks, timeouts, and unknown outcomes.

### 15.2. Enforce Timeouts and Waiter Caps

If a leader fetch hangs, callers must never wait indefinitely. Enforce deadlines, cancellation, concurrency budgets, and clear exception handling.

### 15.3. Single-Flight Differs from Replicated Hot Values

- **Single-flight:** cuts **fetches during misses/refreshes**.
- **Read copies:** cuts **load on a single owner during heavy hits**.

Both may be needed if a key is both ultra-hot and frequently invalidated.

---

## 16. Cache Stampedes and Hot Keys Are Two Different Problems

### 16.1. Hot-Key Hit Pressure

```text
GET 40,000/s -> same Redis shard
Hit rate 99.9%
Cache node saturates CPU/network
```

Solutions: L1 caches, multiple read copies, load balancing, capacity.

### 16.2. Stampede

```text
Hot key expires
  2,000 concurrent requests see MISS
  2,000 origin DB queries simultaneously
```

Solutions: single-flight, refresh-ahead, stale-while-revalidate, TTL jitter, admission control.

### 16.3. Both Can Happen Together

An ultra-hot key can saturate a cache shard on hits and crush the database when TTL expires. Protect **both the hit path and the miss path**.

### 16.4. Never Use Distributed Locks Naively

A Redis lock with TTL can expire while the refresher is paused, leading to two concurrent refreshes. If refreshing is an idempotent read, duplicate refreshes may be tolerable; if refreshing has side effects or publishes versions, enforce proper CAS/fencing.

---

## 17. Stale-While-Revalidate: Returning Stale Data Within a Permitted Window

For display data tolerating brief staleness, *stale-while-revalidate* (SWR) distinguishes:

- **Fresh:** return immediately.
- **Soft expired:** return stale temporarily while one worker refreshes in the background.
- **Hard expired:** no longer usable; wait/reload or return error.

```text
Cache entry
   |
   +-- freshWindow ----------> Return cached
   |
   +-- staleWindow ----------> Return stale + refresh async
   |
   +-- beyondHardExpiry -----> Block/try origin/fail
```

### 17.1. Never Hide Staleness

If an API can serve stale data, the contract should document it or return metadata:

```json
{
  "productId": "sku-001",
  "title": "Product A",
  "meta": {
    "source": "cache",
    "stale": true,
    "lastUpdatedAt": "2026-11-14T08:00:00Z"
  }
}
```

### 17.2. Hard Expiry Is a Safety Guard

When pricing is used to **finalize checkout**, read-only cached display prices may differ from the **authoritative price at order creation**. Never confirm transactions from stale data simply because SWR keeps the UI fast.

### 17.3. Stale-If-Error

Some public endpoints allow serving stale copies during origin outages for longer than usual. Clearly specify duration, stale indicators, and fail-closed conditions.

---

## 18. Refresh-Ahead and Prewarming

For keys known to stay hot, refresh **before TTL expires** to avoid stalling the first post-expiry request.

### 18.1. Refresh-Ahead

A worker checks refresh timing:

```text
cache.createdAt = T0
softRefreshAt    = T0 + 40 s
hardExpireAt     = T0 + 60 s
```

Around `T0+40s`, a worker fetches the new version while requests keep reading the old copy if permitted by policy.

### 18.2. Prewarming After Deploy/Restart

If a deployment restarts 100% of app instances, all L1 caches start cold. Steps:

1. Identify top hot keys from prior telemetry.
2. Preload a bounded set in batches.
3. Enforce global rate limits so the origin is not overwhelmed.
4. Prioritize keys with high caching payoff.
5. Monitor hit rates throughout rollout.

### 18.3. Never Preload the Entire Database

Preloading a million keys can burn more RAM and I/O than the benefit delivered. Use hot-set detection, size/cost caps, and eviction monitoring.

### 18.4. Refreshes Must Also Respect Versions

If a worker refreshing revision 81 finishes after revision 82, avoid **regressive overwrites** of the newer cache entry. Use revision checks/CAS where supported by the cache API.

---

## 19. NoSQL Read Replicas: More Places to Read, Not Free

A replicated database can route certain reads across multiple nodes. This **differs** from creating multiple logical cache keys.

```text
                Source shard
           /         |         \
      Replica A   Replica B   Replica C
           \         |         /
             Read router
```

### 19.1. What It Can Improve

- Distributes read QPS across eligible replicas.
- Improves locality when replicas sit near users.
- Offers failover options when a replica fails.
- Offloads reads from the leader in some engines/topologies.

### 19.2. What It Does Not Automatically Solve

- Write replication fan-out.
- Hot partition CPU on every replica if queries are expensive.
- Read freshness/lag and quorum requirements.
- Whether clients actually balance requests across replicas.
- Shared network links or coordination bottlenecks.
- Capacity when one replica fails and traffic shifts onto surviving replicas.

### 19.3. Quorum Reads Do Not Scale Linearly

If an operation must contact multiple replicas for consistency, adding replicas does not multiply independent read throughput by \(N\) like eventual or cache hits.

### 19.4. Reading the Latest Data Is a Separate Contract

Read replicas can lag. If an API requires **read-your-writes**, **monotonic reads**, or handles financial/permission state, pick matching routes and read consistency instead of blindly sending all reads to lagging replicas.

---

## 20. Redis Cluster: Why Can One Hash Slot Get Very Hot?

Redis Cluster partitions the keyspace into hash slots and maps each slot to one primary owner at a time. Each key belongs to one slot, so clients reading the same key normally hit the same primary unless using read replicas or other client policies.

Logical example:

```text
GET catalog:sku-001 ---> slot S ---> Primary P1
GET catalog:sku-002 ---> slot T ---> Primary P2
GET catalog:sku-003 ---> slot U ---> Primary P3
```

If `sku-001` receives 40% of traffic, P1 gets hot.

### 20.1. Adding Redis Nodes Does Not Split One Key

The key stays mapped to one slot owner; merely resharding slot S onto a new node only **relocates** the hotspot.

### 20.2. Hash Tags Can Intentionally Co-Locate Keys

Redis Cluster uses `{...}` to hash only the tagged substring when multi-key co-location is valid. Example:

```text
cart:{user-42}:header
cart:{user-42}:items
```

These share a slot to support cluster multi-key constraints.

However, **grouping many hot keys under the same hash tag** creates a hot slot. When spreading read copies, never accidentally embed the **same hash tag** across all copies.

### 20.3. Measure Actual Slots Instead of Guessing

Verify slot assignments with admin commands:

```redis
CLUSTER KEYSLOT catalog:sku-001:copy:0
CLUSTER KEYSLOT catalog:sku-001:copy:1
```

Different suffixes may hash to different slots, yet still are not guaranteed to land on different primaries. **Always verify actual mapping and routing.**

### 20.4. Multi-Key Operation Limits

Once copies are spread across hash slots, multi-key commands or Lua scripts requiring same-slot placement will fail. This is a **trade-off between data co-location and load distribution**.

---

## 21. Reading from Redis Replicas: Scalability and Consistency

Some Redis Cluster clients/topologies can read from replicas when supported by version and `READONLY` mode.

### 21.1. Can Boost Read Capacity

A primary with read replicas can serve more GETs if clients actively distribute reads. For rarely changing data, this is worth considering before building multiple logical copies.

### 21.2. Replication Is Typically Asynchronous

Replicas may miss recent writes or change state during failover. Do not route reads to replicas for endpoints needing immediate visibility of every update without understanding the consistency contract.

### 21.3. Do Not Treat Replicas as Independent Cache Shards

Replicas duplicate the same dataset, incurring memory and replication costs. They do not create new ownership partitions; they provide extra read endpoints with replication lag.

### 21.4. Some Requests Must Read the Primary

Depending on key, operation, and SLO, applications may need to read the primary or another authoritative source. Replica read routing requires a **per-data-type policy**.

---

## 22. Multiple Logical Read Copies: Spreading a Hot Key Across Cache Shards

When one key exceeds a single cache shard's capacity and L1/replica routing aren't enough, store **multiple copies of the same read value** under distinct keys.

```text
Canonical product in origin DB
             |
             v
          Copy maker
        /     |      \
       v      v       v
  product:X:0  product:X:1  product:X:2
       |         |           |
    Shard A    Shard B     Shard C
        \        |          /
         \       |         /
            Read router
```

In production, ensure the three copies actually land on **distinct useful cache nodes/slots**. Adding a random suffix does not guarantee physical distribution.

### 22.1. Identifying Logical vs. Physical Keys

- Logical key: `product:sku-001`.
- Physical read copies: `product:sku-001:copy:0`, `...:1`, `...:2`.
- Origin record: product document `sku-001`.

All copies represent the same logical object at a specific revision.

### 22.2. Router Copy Selection

One approach:

\[
i = h(\text{requestId}) \bmod N.
\]

Or use observed random/weighted selection. Hashing by **`productId`** sends every GET for that product to the exact same copy—**failing to solve** the hot key.

### 22.3. Caller-Based Hashing Can Skew

Hashing by `userId` still lets one ultra-active user hammer one copy. Request-level random or round-robin balances more evenly, trading off locality (measure both).

### 22.4. Dynamic Copy Counts

When scaling from \(N=3\) to \(N=6\), routers and refresh pipelines must track **configuration generations**. Never leave a subset of clients reading stale un-updated keys unless compatibility/expiry policies cover it.

---

## 23. The Hardest Part of Read Copies Is Updating Them

Suppose revision 7 is replicated across three shards:

```text
copy:0 -> revision 7
copy:1 -> revision 7
copy:2 -> revision 7
```

The origin updates to revision 8. The copy maker may update shards at different moments:

```text
copy:0 -> revision 8
copy:1 -> revision 7
copy:2 -> revision 8
```

If a router picks `copy:1`, the client reads stale data.

### 23.1. Three Update Policies

1. **TTL-only:** copies expire naturally; simple, accepting staleness across the TTL window.
2. **Invalidate-on-write:** emit events deleting copies; subject to delivery delays and races.
3. **Update-on-write / refresh:** push the new revision payload to all copies; incurs write fan-out and partial failures.

Invalidation and TTL can be combined as defense-in-depth.

### 23.2. No Default Atomic Multi-Copy Commit

When copies sit on separate Redis Cluster primaries, never assume a Redis transaction or Lua script can atomically commit all keys like a general multi-shard transaction.

### 23.3. Update Fan-Out Cost

If a hot key updates \(u\) times/s across \(N\) copies:

\[
W_{\mathrm{replica\ updates}}\approx u\times N.
\]

When \(u\) is large, write load climbs fast. Weigh refresh/network costs against read savings.

### 23.4. Time-Sensitive Data

An exchange rate updating every few seconds may need tiny TTLs or versioned reads. Product details changing a few times daily tolerate wider replication.

---

## 24. Versioned Cache Entries to Prevent Regressive Updates

Every copy should carry its authoritative version/revision:

```json
{
  "logicalKey": "product:sku-001",
  "revision": 82,
  "payload": {
    "title": "Headphones A",
    "displayPrice": 125000
  },
  "loadedAt": "2026-11-14T08:00:00Z"
}
```

If revision 81 arrives after revision 82, the sink must **not overwrite** the newer copy with the older one.

### 24.1. Local Monotonic Version Guard

A cache client can accept `candidate.revision >= current.revision` when revisions are ordered per logical key.

### 24.2. Version Differs from Freshness

Copy revision 82 was accurate at T0 yet is stale once the origin reaches revision 84. Version guards stop **regressive overwrites from out-of-order messages**; they do not magically reveal newer origin commits that haven't arrived yet.

### 24.3. Write-Through Does Not Automatically Prevent Races

If the app writes the origin and concurrently updates the cache, an older request can finish its cache update after a newer one. Use CAS/revisions or ordered invalidation rather than blindly calling "set cache after DB write."

### 24.4. Versioned Key Generation

Another approach:

```text
product:sku-001:rev:82
product:sku-001:rev:83
```

Each revision's payload becomes immutable. However, routers need an **authoritative pointer to the current revision**, plus cleanup/TTL for older versions.

A stale pointer still serves old data, so versioned keys do not provide linearizability on their own.

---

## 25. Never Let Replicas Break Read-Your-Writes

Suppose an admin edits a product name from `"A"` to `"B"`, committing revision 83 at the origin while L1/L2 copies still hold revision 82.

### 25.1. Contracts Can Vary by Flow

- **Public catalog:** may accept returning revision 82 for a few seconds under an explicit cache policy.
- **Admin screen right after saving:** typically needs to see revision 83 or no older.
- **Pricing / checkout:** final price decisions must rely on authority/transactions, not just public caches.
- **Permissions:** revocations must enforce security policies; never honor stale cached permissions unconditionally.

### 25.2. Session Minimum Version

After a write, the API can return:

```json
{
  "productId": "sku-001",
  "committedRevision": 83
}
```

Subsequent session reads request data **at least at revision 83**. Cache routers skip copies with lower revisions, querying a sufficiently fresh source or waiting per policy.

### 25.3. Never Fabricate Revisions

Revisions must be issued or confirmed by the authority. Never generate versions using `System.currentTimeMillis()` on app instances and assume global linear ordering across skewed clocks.

---

## 26. Cache Invalidation: Delete, Emit Events, or Use Epochs?

*Cache invalidation* ensures copies do not serve wrong data past policy limits.

### 26.1. Direct Invalidation

After origin commit, the application tries to delete:

```text
L1 copy A/B/C
L2 copies 0..N-1
```

If an instance is offline, it misses the message. Therefore, keep **hard TTLs** or version/epoch checks as a backup fence.

### 26.2. Event-Driven Invalidation

```mermaid
flowchart LR
    A[Canonical write] --> B[Origin DB commit]
    B --> C[Outbox/CDC event with revision]
    C --> D[Event bus]
    D --> E[App L1 invalidation]
    D --> F[L2 copy refresh/invalidate]
```

Outbox/CDC narrows the "DB committed then crashed before publish" window, yet consumers can still see duplicate or out-of-order events. Enforce **idempotency, ordering/versions, and monitoring**.

### 26.3. Epochs / Generations

A cache namespace can carry a generation:

```text
catalog:epoch:9:product:sku-001
```

When the epoch bumps, routers switch to the new namespace. This avoids deleting keys immediately, yet requires **authoritative and fresh epoch pointers** plus storage cleanup for old epochs.

### 26.4. Never Try Fixing Correctness by "Deleting Cache Before Write"

If you delete the cache first and then write the origin, a concurrent request in between can cache miss and refill **old data** before the write commits—leaving stale data cached post-commit. Use explicit invalidation/ordering protocols.

---

## 27. Cache-Aside, Write-Through, and Write-Behind

Three common patterns:

### 27.1. Cache-Aside (Lazy Loading)

```text
Read:
  L1 -> L2 -> origin on miss
Write:
  Update origin -> invalidate cache
```

Simple and flexible, yet prone to races between read misses and writes/invalidations.

### 27.2. Write-Through

```text
Write:
  Update origin + update cache per orchestration
```

Without a shared transaction across both systems, **partial failures** still occur. Protect cache consistency with versions, outboxes, and retry/invalidation policies.

### 27.3. Write-Behind

```text
Write:
  Cache accepts mutation -> persist origin later
```

Can speed up writes, yet introduces durability, ordering, crash data-loss, and ownership issues. Never use for critical financial or booking data without a rigorous protocol.

### 27.4. Selection Table

| Pattern | Strengths | Hot-key risks |
| --- | --- | --- |
| Cache-aside | Easy to add to read paths | Stampedes and stale fill races |
| Write-through | Cache updated near write time | Slow fan-out and partial writes |
| Write-behind | Fast cache writes | Lost/reordered mutations if durability is weak |
| Event-driven updates | Decouples write API from fan-out | Consumer lag, duplicates/out-of-order |
| Immutable versioned keys | Never overwrites old payloads | Current-version pointer and cleanup |

---

## 28. Negative Caching: Non-Existent Keys Can Get Hot Too

A bot or buggy client can hammer:

```text
GET product:unknown-abc
GET product:unknown-abc
GET product:unknown-abc
```

If the cache does not store **`NOT_FOUND`**, every request reaches the origin.

### 28.1. Negative Cache Entry

```json
{
  "key": "product:unknown-abc",
  "result": "NOT_FOUND",
  "expiresInSeconds": 10
}
```

Values and TTLs are illustrative. Negative caching curbs miss amplification.

### 28.2. Never Cache "Absent" Indefinitely

A newly created product can keep returning `NOT_FOUND` until the negative entry expires. Enforce short TTLs/invalidation and freshness contracts.

### 28.3. Never Leak Existence Across Tenants

If a tenant lacks permission to view a resource, enforce proper error policies and tenant-scoped cache keys. A global `NOT_FOUND`/`FORBIDDEN` cache must never reveal resource existence across tenants.

### 28.4. Guard Against Key-Space Explosion

Bots can query millions of fake IDs, bloating negative caches. Use bounded caches, admission/rate limits, and eviction so the cache itself does not become a DoS vector.

---

## 29. CDN and Edge Caching: Pushing Copies Near Users

When a hot key holds **public, rarely changing** content, a CDN offloads both APIs and central caches:

```text
Users in multiple regions
        |
        v
 CDN edges / edge caches
        |
        v
 Origin API / object storage / NoSQL
```

### 29.1. Good Fits

- Images and static assets.
- Public articles.
- Rendered/HTTP GET product pages.
- Non-sensitive configuration with explicit cache policies.

### 29.2. Unsuitable by Default For

- Account balances.
- Authorization decisions.
- Personal shopping carts.
- Addresses/PII in responses.
- Payment/booking statuses needing fresh source checks.

### 29.3. `Cache-Control`, `ETag`, and Purges

HTTP caches use standard directives and validators. However, issuing a CDN purge does not clear every edge instantaneously—understand provider SLAs and policies when content updates or permissions change.

### 29.4. Multi-Tier Replication Expands the Invalidation Surface

Propagating a change across origin → L2 → L1 → CDN introduces layered latencies. Own an **end-to-end freshness contract** rather than assuming individual tier TTLs magically add up safely.

---

## 30. Hot Write Keys: Read-Heavy and Write-Heavy Are Different Problems

Example:

```text
GET product:sku-001  40,000/s
```

can be scaled across read copies.

However:

```text
INCR views:video-1  40,000/s
```

or:

```text
UPDATE inventory:sku-001  40,000/s
```

is **write load** against a single logical object with strict atomicity rules.

### 30.1. Adding Copies Does Not Create Extra Write Authority

If every update must commit at one authority, replication usually **adds write overhead**. More copies do not grant independent writers while preserving order and invariants.

### 30.2. Sharded Counters Allow Certain Aggregations

For `views` tolerating approximate or slightly delayed counts:

```text
views:video-1:bucket:0
views:video-1:bucket:1
views:video-1:bucket:2
...
```

Writers pick a bucket and readers sum buckets.

However, this changes the **data model and consistency**; if exact real-time totals are needed, design appropriate read aggregation or background materialization.

### 30.3. Inventory Is Not a View Counter

Never split `available=1` into ten independent counters letting ten writers confirm selling the last unit. When invariants forbid overselling, use reservation authorities, escrow, conditional writes, or explicit allocation protocols.

### 30.4. Changing the Write Model Adds Read Cost

Sharded counters ease write contention at the cost of reading and aggregating more fragments, potentially needing a materialized read model with its own lag and error budget.

---

## 31. Replicating Read Models Instead of Replicating Every Raw Record

A hot key may represent an **aggregated result** rather than a raw document:

```text
Top 10 best-selling products
Public regional weather
Total view counts
Daily deals catalog
```

If every GET executes an expensive aggregation, building a **materialized read model** and caching its output is far more efficient.

```mermaid
flowchart LR
    A[Canonical NoSQL documents] --> B[Change stream / events]
    B --> C[Aggregator]
    C --> D[Materialized read model]
    D --> E[L2 cache]
    E --> F[L1/CDN]
```

### 31.1. Read Models Carry Source Revisions/Watermarks

Attach processing timestamps and data offsets:

```json
{
  "key": "trending:category:electronics",
  "payload": ["sku-001", "sku-058"],
  "sourceWatermark": "event-offset-10020",
  "updatedAt": "2026-11-14T08:00:00Z"
}
```

Watermarks reflect actual event-stream offsets; never invent synthetic numbers in place of commit guarantees.

### 31.2. Rebuild and Backfill

Read models may need full rebuilds from the source if events are lost or schemas evolve. Avoid relying solely on volatile caches to reconstruct non-recomputable outputs.

### 31.3. Separate Read Paths from Write Paths

An endpoint showing approximate view counts can read a materialized counter; a checkout endpoint must read the source holding pricing/inventory authority.

---

## 32. Java: L1 Cache and Single-Flight for a Hot Product

This Java 17 example shows how to **coalesce concurrent loads for the same key on one app instance**. It deliberately uses only the Java standard library to illustrate mechanics. In production, prefer a cache library with **max-size eviction, expiration, stats, bounded loading, and refresh policies** such as Caffeine.

```java
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import java.util.function.Function;

public final class LocalHotProductCache {
    public record Key(String tenantId, String productId) {}

    public record ProductSnapshot(
        String title, long revision
    ) {}

    private record Entry(
        ProductSnapshot value, long expiresAtNanos
    ) {}

    private final ConcurrentHashMap<Key, Entry> cache =
        new ConcurrentHashMap<>();

    private final ConcurrentHashMap<
        Key, CompletableFuture<ProductSnapshot>
    > inFlight = new ConcurrentHashMap<>();

    private final Function<Key, ProductSnapshot> loader;
    private final Executor executor;
    private final long ttlNanos;

    public LocalHotProductCache(
            Function<Key, ProductSnapshot> loader,
            Executor executor,
            Duration ttl
    ) {
        this.loader = Objects.requireNonNull(loader);
        this.executor = Objects.requireNonNull(executor);
        this.ttlNanos = ttl.toNanos();
        if (ttlNanos <= 0) {
            throw new IllegalArgumentException("TTL must be positive");
        }
    }

    public CompletableFuture<ProductSnapshot> get(Key key) {
        Objects.requireNonNull(key);

        Entry current = cache.get(key);
        long now = System.nanoTime();
        if (current != null && now - current.expiresAtNanos() < 0) {
            return CompletableFuture.completedFuture(current.value());
        }

        CompletableFuture<ProductSnapshot> mine =
            new CompletableFuture<>();

        CompletableFuture<ProductSnapshot> previous =
            inFlight.putIfAbsent(key, mine);

        if (previous != null) {
            return previous; // Join the already running fetch.
        }

        try {
            executor.execute(() -> {
                try {
                    ProductSnapshot fresh = loader.apply(key);

                    cache.compute(key, (ignored, old) -> {
                        if (old != null
                                && old.value().revision()
                                   > fresh.revision()) {
                            return old;
                        }
                        return new Entry(
                            fresh,
                            System.nanoTime() + ttlNanos
                        );
                    });

                    mine.complete(fresh);
                } catch (Throwable failure) {
                    mine.completeExceptionally(failure);
                } finally {
                    inFlight.remove(key, mine);
                }
            });
        } catch (RejectedExecutionException overloaded) {
            inFlight.remove(key, mine);
            mine.completeExceptionally(overloaded);
        }

        return mine;
    }
}
```

### 32.1. What This Achieves

- `cache` stores TTL-bounded L1 entries.
- `inFlight` keeps at most one `CompletableFuture` per active key fetch.
- `putIfAbsent` elects one caller as the fetch initiator.
- Other callers share the same future instead of issuing extra queries.
- `revision` reduces the risk of older refreshes overwriting newer revisions **within one process**.
- `Executor` can be bounded to cap background load.

### 32.2. Limitations to Know

This is **not a complete production cache**:

- `ConcurrentHashMap` lacks max-size eviction and memory caps.
- No distributed invalidation across instances.
- No cancellation, deadlines, or waiter caps inside `get()` itself.
- Loaders can hang if the database driver lacks timeouts.
- No metrics, TTL jitter, hard/soft expiry, or negative caching.
- If an older refresh finishes after a newer one, `get()` still returns that load's `fresh` value to waiting callers; the code only stops **cache storage** from regressing. For monotonic reads, check minimum versions and return a fresh enough copy.
- If source revisions are non-monotonic or reused after migration, comparing `long` fails.
- For very large TTLs, adding nanosecond timestamps must watch overflow/clock policy.

### 32.3. Separate Security from Cache Mechanics

`Key` carries `tenantId`, yet callers must obtain tenant from the **auth context**, never trusting client-supplied values. Also scope by read permission if users inside one tenant have different access levels.

### 32.4. Caffeine for Production

A dedicated caching library supplies `maximumSize`, `expireAfterWrite`, async loading, stats, and efficient eviction. You must still enforce **freshness, authorization, and origin protection** separately; the library knows nothing about your business invariants.

---

## 33. Java and Redis: Controlled Read-Copy Selection

Example with Jedis and Redis keys populated by a **refresh pipeline**. The code hashes request IDs to spread reads, not to generate source data.

```java
import java.util.Objects;
import redis.clients.jedis.JedisPooled;

public final class RedisHotKeyReader {
    private final JedisPooled redis;
    private final int readCopies;

    public RedisHotKeyReader(JedisPooled redis, int readCopies) {
        this.redis = Objects.requireNonNull(redis);
        if (readCopies <= 0) {
            throw new IllegalArgumentException("readCopies > 0");
        }
        this.readCopies = readCopies;
    }

    public String read(
            String productId, String requestId) {
        Objects.requireNonNull(productId);
        Objects.requireNonNull(requestId);

        int copyIndex = Math.floorMod(
            requestId.hashCode(), readCopies
        );

        String cacheKey =
            "catalog:product:" + productId
            + ":copy:" + copyIndex;

        return redis.get(cacheKey);
    }
}
```

### 33.1. This Is Not a Complete Solution Yet

- `productId` needs validation/encoding and tenant/namespace scoping if private.
- `requestId` needs sufficient dispersion; if callers reuse the same ID, routing still skews.
- `hashCode()` does not guarantee perfectly balanced copy selection across all workloads.
- `redis.get` can return `null` if a copy misses or isn't seeded yet.
- Lacks revision/freshness checks; verify payloads and minimum versions.
- Lacks fallbacks, single-flight, rate limits, and timeouts.
- Does not guarantee `copy:*` keys reside on distinct Redis nodes.

### 33.2. Never Fan Out Writes to N Copies Synchronously on Requests

If every app write synchronously runs `SET` across 20 copies, write latency and partial-failure exposure climb. Use a **dedicated cache update protocol**, typically event/version-driven with lag monitoring.

### 33.3. Copy Routing When N Changes

When scaling `readCopies` from 3 to 5, pre-populate the new copies first, roll out versioned router config, and retire old copies safely. Never roll out config that makes half the instances read unseeded keys.

---

## 34. Pseudocode: Refreshing Read Copies by Revision

A refresh worker receives an event:

```text
ProductUpdated(productId, revision, payload)
```

The worker should:

1. Validate event ID and source access permissions.
2. Build the read payload under the current schema.
3. Write each copy with a guard **never regressing revision**.
4. Track which copies succeeded and retry failures.
5. While incomplete, never claim all copies are fresh.
6. Maintain TTL/rebuild and reconciliation mechanisms.

### 34.1. Illustrative Redis Lua Guard on One Key

```lua
-- KEYS[1]: a cache key
-- ARGV[1]: new revision (non-negative integer)
-- ARGV[2]: serialized payload
-- ARGV[3]: TTL seconds

local previous = redis.call('HGET', KEYS[1], 'revision')
local incoming = tonumber(ARGV[1])

if incoming == nil then
    return redis.error_reply('invalid revision')
end

if previous ~= false and tonumber(previous) > incoming then
    return 0
end

redis.call(
    'HSET', KEYS[1],
    'revision', ARGV[1],
    'payload', ARGV[2]
)
redis.call('EXPIRE', KEYS[1], tonumber(ARGV[3]))

return 1
```

This is an **illustrative script**, lacking full validation, error handling, and version overflow policies for production.

### 34.2. Atomic on One Key Does Not Mean Atomic Cluster-Wide

The script runs atomically within one Redis server/key per engine semantics. When copies live on different Redis Cluster shards, **there is no guarantee that scripts across all shards commit at the same instant**.

### 34.3. Tier Consistency Policies

- **Public catalog:** allows copies to lag by a few seconds within freshness SLOs.
- **Admin read-after-write:** skips stale copies, queries authority or minimum revision.
- **Bookings / payments:** never decides invariants from cached copies.

---

## 35. MongoDB: Caching Hot Documents and Choosing Read Preferences

MongoDB supports point reads on documents plus configurable read concerns/preferences per topology. When one document receives extreme read traffic, caching relieves pressure on the document access path.

### 35.1. Illustrative Read Path

```text
App L1 -> Redis L2 -> MongoDB collection
```

The application hits MongoDB only on cache misses or when the contract demands a fresher read.

### 35.2. Indexed Point Reads

Example:

```javascript
db.products.findOne({
  _id: "sku-001",
  tenantId: "tenant-a"
});
```

With `_id` properly indexed and tenant scope enforced, this is a standard point read. Even indexed, tens of thousands of reads/s consume CPU, network, and internal cache resources.

### 35.3. Reading from Secondaries

Read preferences allow routing to secondaries in supported scenarios, yet introduce **replication lag** and distinct read-concern semantics. Never assume secondary reads show the latest committed write right away.

### 35.4. Invalidation via Change Streams

A pipeline can use change streams or an outbox to emit invalidations. Track resume tokens, retention/recovery, event ordering, and consumer downtime windows.

### 35.5. Continuously Written Hot Documents

If the same document is updated 20,000 times/s, read caching will not reduce write contention. Examine **update patterns, conditional writes, data partitioning, and workload shape**, not just extra Redis copies.

---

## 36. Cassandra: Replicas, Hot Partitions, and Caching

In Cassandra, the partition key determines which replica nodes own the data. For a hot partition, those owning replicas take heavy load.

### 36.1. Read Consistency Affects Load Distribution

Different consistency levels entail different replica coordination and freshness/availability semantics. Never downgrade `LOCAL_QUORUM` to `ONE` solely for higher QPS if business rules require stronger consistency.

### 36.2. Client-Side Caching

An L1 cache inside the Java service cuts read volume hitting Cassandra for ultra-hot keys, especially when values change infrequently.

### 36.3. Data Bucketing for Write Hotspots

If a partition holds a continuously growing feed, bucket by day/hour or add a synthetic shard key. Note that this is a **data model change**, distinct from replicated read caches. Bucketing can raise read fan-out across buckets.

### 36.4. Materialized Projections

Create read-model tables tailored to supported access patterns and cache their results. Enforce event/update ordering and never expect read models to gain strong consistency automatically.

---

## 37. DynamoDB and Managed NoSQL: Adaptive Capacity Still Has Limits

A hot partition key in managed key-value NoSQL can cause throttling even when the table has plenty of total provisioned capacity. Some services offer **adaptive capacity / partition splitting** under product-specific rules, yet never assume every single-key workload scales infinitely.

### 37.1. Caching Layer

Read-heavy, slowly changing data fits L1, distributed caches, or compatible caching tiers. Clarify whether reads need strong consistency or eventual consistency; caches do not carry strong-read guarantees automatically.

### 37.2. Hot GSI Keys

A GSI or read model with a low-cardinality partition key can hotspot even when the base table is evenly distributed. Analyze **every access path**, not just the primary key.

### 37.3. Read Capacity and Item Size

Read cost scales with item size, API type, and consistency mode. A large hot key consumes far more throughput than a small one. Track consumed capacity and throttling metrics, not only QPS.

### 37.4. Never Use Caches as Source of Truth for Conditional Writes

A DynamoDB conditional write protects invariants at the source; a stale cache claiming "in stock" cannot replace that condition.

---

## 38. When Not to Replicate Read Data

### 38.1. Sensitive Authorization Data

Authorization decisions replicated across many caches can miss timely revocations. Without strict enforcement protocols, fail closed or check the authority on critical actions.

### 38.2. Balances and Payment States

Never use stale caches to decide whether to capture, refund, or allow withdrawals. Use authoritative sources, idempotency, and transaction semantics.

### 38.3. Last-Unit Inventory

Read-only copies can display "available," while reservations must execute conditional writes at the authority. If the UI must immediately reflect placed reservations, enforce stricter freshness policies.

### 38.4. Near-Continuously Mutated Data

When update rates are high and contracts demand strict freshness, write fan-out and invalidation across N copies cost too much or fail consistency.

### 38.5. Huge, Rarely Reused Payloads

Replicating a 100 MiB object across multiple cache nodes for occasional GETs burns more RAM/network than it saves. Use object storage/CDNs or cache smaller projections.

### 38.6. User-Scoped Private Data

A global key for private responses risks cross-user/cross-tenant leaks. Every cache tier must enforce scope via authentication and authorization.

---

## 39. Cache Keys and Multi-Tenant Access Control

A logical key may need:

```text
tenant:{tenantId}:product:{productId}:revision:{r}
```

However, `tenantId` must come from the **authenticated context**; string concatenation from raw requests is insufficient.

### 39.1. Factors Defining Cache Identity

- Tenant / organization.
- Locale and currency.
- Permission level or role.
- Feature flags / A-B experiments.
- Data residency / region.
- Representation / schema version.
- Sensitivity level and response projection.

### 39.2. Never Share One Copy When Payloads Differ per User

`GET /me/profile` must be cached per caller scope and read permissions. Using one global hot key across all callers causes data leaks.

### 39.3. Key Cardinality and Memory

Too many key dimensions drop hit ratios and bloat memory. Separate the **public invariant** portion from user-specific data so caching stays effective without mixing permissions.

### 39.4. Never Mistake Key Hashing for Security

Hashing or encoding a user ID in a cache key does not grant access control or guaranteed anonymity. Enforce ACLs independently.

---

## 40. Rate Limiting and Protecting Against Hot-Key Abuse

A hot key can reflect legitimate demand (livestreams) or abnormal behavior (bots, retry loops).

### 40.1. Classify Traffic Sources

- Genuine user traffic.
- Partner integrations polling aggressively.
- Batch jobs.
- Bots / abusive clients.
- Frontend retry bugs.
- Overly frequent monitoring probes.

### 40.2. Controls

- Request coalescing and client-side caching.
- Per-tenant/user/API-key rate limits.
- Exponential backoff on transient errors.
- Circuit breakers protecting overloaded sources.
- `429` responses with retry guidance per API.
- CDN/edge caching for public content.
- Smaller payloads and longer refresh intervals on clients.

### 40.3. Do Not Reject Critical Requests Indiscriminately

If a cache node serves both bookings and analytics, prioritize critical paths. Isolate bulkheads, connection pools, and read/write budgets by SLA.

### 40.4. Do Not "Fix" Load by Adding Retries

When a cache node is hot, immediate retries amplify QPS. Enforce retry budgets, jitter, and safe fallbacks.

---

## 41. Cache Node and Replica Failures: Avoid Thundering Herds

A key has six read copies, each handling 6,000 GET/s. If one shard dies:

```text
6 copies -> 5 copies
36,000 GET/s / 5 = 7,200 GET/s per copy
```

If safe capacity is 6,300 GET/s per copy from our earlier example, the system **breaches headroom targets** even though the remaining copies are still up.

### 41.1. N-1 Capacity

Size capacity to survive losing a node, copy, or failure domain. Never size using healthy-state minimums and assume fault tolerance.

### 41.2. Routing Failover

Clients must know which copies are healthy; never retry a dead copy endlessly. Use health-aware routing, attempt caps, and permitted stale L1 fallbacks.

### 41.3. Never Dump All Load onto the Origin

If L2 cache fails and every app instance falls back to MongoDB/NoSQL simultaneously, it triggers a **cache avalanche**. Use origin bulkheads, single-flight, rate limits, and stale-if-error where endpoints allow.

### 41.4. Controlled Warm-Up

When a shard or cache recovers, do not throw 100% of traffic at it instantly. Prewarm the hot set, verify revisions, and ramp traffic gradually.

---

## 42. Measuring Benefit with Problem-Matched Benchmarks

An experiment might compare:

| Option | Hot-key p99 | Cache-node CPU | Origin QPS | Memory cost | Max stale age | Recovery behavior |
| --- | --- | --- | --- | --- | --- | --- |
| Single L2 key | Measure | Measure | Measure | Measure | Measure | Measure |
| L1 + L2 | Measure | Measure | Measure | Measure | Measure | Measure |
| L2 with 4 logical copies | Measure | Measure | Measure | Measure | Measure | Measure |
| L1 + 4 copies | Measure | Measure | Measure | Measure | Measure | Measure |
| Add SWR / single-flight | Measure | Measure | Measure | Measure | Measure | Measure |
| Appropriate read replicas | Measure | Measure | Measure | Measure | Measure | Measure |

**Never invent results.** Measure using payload sizes, read/write ratios, hot-key skew, and node capacities representative of production.

### 42.1. Workloads Must Include Skew

Uniform-key benchmarks miss hotspots. Include:

- One key taking 20–40% of reads.
- Top 10 keys taking the bulk of reads.
- Broad distribution of cold keys.
- Flash-sale bursts.
- Concurrent updates alongside reads.
- Multi-tenant traffic.
- Simultaneous cache instance restarts.

### 42.2. Test Both Cache Hits and Cache Misses

A design with gorgeous steady-state hit p99 can still collapse when keys expire or L2 restarts.

### 42.3. Test Failure Domains

Lose a cache primary, an AZ, or a replica; inject flaky networks, delayed invalidations, and overloaded origins.

### 42.4. Include Correctness Targets

Alongside throughput, verify:

- Zero stale data served past freshness SLOs.
- Session minimum revisions honored.
- Zero cross-tenant/ACL leaks.
- Zero double-bookings or double-charges from stale caches.
- Zero revision regressions after event replays.
- No unbounded memory or in-flight queue growth.

---

## 43. Operational Flowchart from Detection to Mitigation

```mermaid
flowchart TD
    A[Alert: High p99/CPU on one cache shard] --> B[Measure top keys and hot partitions]
    B --> C{Read or write hotspot?}
    C -->|Read| D{High cache hit rate?}
    D -->|Yes| E[L1 / read copies / replica routing]
    D -->|Many misses| F[Single-flight, TTL jitter, refresh-ahead]
    C -->|Write| G[Check invariants and contention]
    G --> H[Conditional write / bucketing / aggregate / authority]
    E --> I[Versioning/TTL/invalidation and tenant scope]
    F --> I
    H --> J[Test correctness and consistency]
    I --> J
    J --> K[Canary + benchmark]
    K --> L[Monitor p99/QPS/failures]
```

### 43.1. Fix Root Causes First

If a hot key stems from a frontend polling bug, fixing the interval or switching to push events eliminates tens of thousands of GET/s—cheaper than replicating cache copies.

### 43.2. Account for Cooling Popularity

A key can cool down after a campaign. Dynamic replication policies should scale copies down and clean up unused keys to avoid permanent overhead.

### 43.3. Don't Toggle Multiple Optimizations at Once

Enabling L1, changing TTLs, and creating 10 Redis copies simultaneously makes it impossible to isolate which change helped or which increased staleness. Canary one measured change at a time.

---

## 44. Runbook When a Hot Key Causes an Incident

### Phase A — Confirm

1. Identify the node, shard, or slot with elevated p95/p99.
2. Measure top hot keys by read/write QPS and payload bytes.
3. Compare cache hits/misses, evictions, network, and origin traffic.
4. Check for retry storms, bot traffic, or frontend polling loops.
5. Confirm whether it is one hot key or an entire partition/shard.
6. Verify whether the data class permits stale copies/replication.

### Phase B — Relieve Immediate Pressure

7. Curb unbounded retries and apply per-client/tenant rate limits.
8. Protect the origin via bulkheads, single-flight, and bounded concurrency.
9. If an approved L1 cache exists, increase local hit effectiveness under bounds.
10. Enable stale-if-error on public endpoints where permitted by contract.
11. Pause non-essential scans, batch jobs, and analytics competing for resources.
12. Never weaken consistency or write authority just to "wave through" bookings or payments.

### Phase C — Sustainable Read Distribution

13. Choose L1, read replicas, CDN, or logical copies matched to the workload.
14. Size copy count from QPS/capacity/headroom, including N-1 failure.
15. Verify physical placement of copies.
16. Define router selection strategy and versioned rollouts.
17. Design TTLs, invalidation, refresh-ahead, and source revisions.
18. Control update fan-out and event lag.
19. Canary and monitor per-node, per-copy, and per-tenant p99.

### Phase D — Recovery and Review

20. Test L1 cold starts, cache failovers, and origin overload.
21. Verify stale bounds, read-your-writes, and authorization.
22. Monitor remaining capacity if one copy is lost.
23. Scale copies down with cleanup once popularity fades.
24. Document the key, owner, traffic pattern, and chosen design.
25. Update freshness SLOs and capacity plans.

---

## 45. Common Misconceptions

### 45.1. "More shards automatically split a hot key's load"

No. A logical key maps to one owner/partition. Adding shards only spreads **other keys**.

### 45.2. "Moving the hot key to another shard solves it"

It usually just moves the hotspot to the new node. You need **multiple read-serving locations** or to fix the request source.

### 45.3. "99% cache hit means no overload"

A cache node can still saturate CPU/NIC serving too many hits for the same key.

### 45.4. "LFU lets one key handle unlimited QPS"

LFU keeps the key in RAM; it does not multiply request-handling capacity on that node.

### 45.5. "Creating three copy keys guarantees three distinct Redis nodes"

No. Their hash slots can still land on the same primary. Inspect actual slot placement.

### 45.6. "Hashing by the hot key distributes copies evenly"

If the hash input is the **constant hot key itself**, all requests still pick the exact same copy. Distribute by request or caller as appropriate.

### 45.7. "Sharing one hash tag across all copies is good"

It pins every copy to the same slot, defeating read distribution.

### 45.8. "Read copies should update atomically via a cluster-wide Redis transaction"

Redis Cluster does not support arbitrary cross-slot atomic transactions. Design around eventual propagation and versioned update protocols.

### 45.9. "A version guard guarantees reading the newest data"

Version guards stop regressive writes relative to what the cache already saw; they cannot detect newer origin commits that haven't arrived yet.

### 45.10. "A 60-second TTL guarantees data is never older than 60 seconds"

You must define when age starts, source freshness, read-replica/CDC lag, and refresh behavior. TTL alone proves no end-to-end staleness bound.

### 45.11. "TTL jitter suffices against stampedes"

No. Concurrent misses inside an instance still need coalescing; cluster-wide cold starts can still overload the origin.

### 45.12. "Single-flight distributes cache hit load"

Single-flight mainly coalesces **misses/refreshes**; without L1, it does not reduce 30,000 hits/s hitting one remote owner.

### 45.13. "L1 caches have no risks because they're just in RAM"

They can serve stale data, miss permission revocations, or consume excessive RAM; enforce TTLs, invalidation, and size caps.

### 45.14. "Reading from replicas is always linearizable and fresh"

Replicas can lag; read consistency depends on engine, role, session, and API contract.

### 45.15. "Replicating a hot write key scales throughput like a hot read key"

Not automatically. Writes require authority, ordering, and invariants; replication often increases write fan-out.

### 45.16. "View counters and inventory can be sharded identically"

View counts tolerate delayed aggregation; last-unit inventory must uphold uniqueness and prevent overselling.

### 45.17. "Cache invalidation events always arrive in order"

Brokers and consumers retry and reorder events. Use revisions, idempotency, retention, and reconciliation.

### 45.18. "On cache miss, fall back to the origin without limits"

When a cache node dies, 100% direct fallback can bring down the database. Enforce bulkheads, admission control, and stale policies.

### 45.19. "Put everything on a CDN"

Private profiles, authorization, payments, and sensitive data have strict permission, cache-control, and consistency boundaries unlike public assets.

### 45.20. "We don't need N-1 capacity because we have enough copies"

When one copy, node, or AZ fails, traffic shifts to survivors. Plan failure capacity and routing.

### 45.21. "Logging a metric per raw key is the only way to find hot keys"

That causes cardinality explosions and leaks identifiers. Use sampling, heavy-hitter sketches, and controlled labels.

### 45.22. "As long as p50 is fine, hot keys don't matter"

Hot keys spike queues, degrade p99, and slow down unrelated endpoints sharing the node.

### 45.23. "Keep creating copies even with thousands of updates/s"

Write fan-out and invalidation lag can outweigh read gains. Measure read/write ratios and freshness requirements.

### 45.24. "Updating origin then deleting cache has zero races"

A concurrent read miss can still refill stale data. Enforce versioned write/invalidation protocols.

### 45.25. "Encoding/hashing cache keys secures permissions"

No. Check tenant/authorization per request and bind cache identity to the proper scope.

---

## 46. Practice Exercises

### Exercise 1 — Recognizing Hotspots

A Redis cluster has 8 primary nodes. One key receives 25,000 GET/s while every other key gets under 200 GET/s. The node owning the hot key sees spiking p99.

**Question:** Will adding 4 more primaries definitely reduce load for that key?

**Hint:** No; the logical key still maps to one slot/owner unless read replicas, L1, or a read-copy strategy is used.

### Exercise 2 — Distinguishing Hot Key vs. Hot Partition

A Cassandra partition holds 5 million records, and every request reads a long range. Is this necessarily a single key getting too many point GETs?

**Hint:** No. It may be a hot partition caused by large partitions, range reads, and access patterns.

### Exercise 3 — Calculating Hot QPS

Total reads = 80,000/s; key A accounts for 25%. Compute key A's QPS.

**Hint:** 20,000 reads/s.

### Exercise 4 — Minimum Copy Count

Key A receives 20,000 reads/s. Each copy serves at most 6,000 reads/s under SLO. What is the minimum number of copies under ideal even splitting?

**Hint:** \(\lceil 20\,000 / 6\,000 \rceil = 4\).

### Exercise 5 — Headroom

Each node benchmarks at 10,000 GET/s, and you want at most 60% utilization. Hot key load is 25,000 GET/s. Compute the minimum number of copies within budget.

**Hint:** \(\lceil 25\,000 / 6\,000 \rceil = 5\).

### Exercise 6 — N-1 Failure

You have 5 copies, each safely handling 5,000 GET/s, serving 25,000 GET/s total. What happens if one copy dies?

**Hint:** The remaining 4 copies must each handle an average of 6,250 GET/s, breaching safe capacity.

### Exercise 7 — L1 Hit Rate

Hot key receives 40,000 GET/s with a 97.5% L1 hit rate. How many GET/s reach L2 in the approximate model?

**Hint:** 1,000 GET/s.

### Exercise 8 — L2 Hit Rate

1,000 GET/s reach L2 with a 99% L2 hit rate. Roughly how many GET/s reach the origin?

**Hint:** 10 GET/s ignoring refreshes or retries.

### Exercise 9 — Little's Law

15,000 GET/s with 4 ms average latency. Estimate steady-state in-flight requests.

**Hint:** 60.

### Exercise 10 — L1 Cold Start

After rolling out 200 app instances, all caches miss the same hot key. Why can this cause a stampede even though L1 previously hit 99%?

**Hint:** All restarted simultaneously with empty caches; prewarming, coalescing, and origin rate limits are needed.

### Exercise 11 — Single-Flight Scope

An app has 50 instances; each coalesces 100 misses into one fetch. How many concurrent fetches can still reach the origin?

**Hint:** Roughly 50 (one fetch per instance); single-flight does not coalesce cluster-wide automatically.

### Exercise 12 — TTL Jitter

100 copies have a fixed 60-second TTL and expire almost together. How can bursts be curbed?

**Hint:** Jitter, refresh-ahead, SWR, and single-flight—not jitter alone.

### Exercise 13 — Consistency

An admin just updated a product from revision 9 to 10. L1 on another instance still holds revision 9. When is returning 9 allowed?

**Hint:** Depends on the freshness contract; if a session requires `minRev=10`, bypass, wait, or fetch fresh.

### Exercise 14 — Version Race

Event rev11 reaches the cache before event rev10. With an unconditional `SET`, what happens?

**Hint:** rev10 overwrites rev11 backward; use version guards and ordering.

### Exercise 15 — Redis Hash Tags

Three copy keys share the same `{sku-001}` hash tag. What is the risk in Redis Cluster?

**Hint:** They land in the exact same hash slot, failing to spread load.

### Exercise 16 — Redis Physical Placement

Are three distinct copy keys guaranteed to live on three different primaries?

**Hint:** No. Check actual slot assignments and node owners.

### Exercise 17 — Copy Router

If you compute `copyIndex = hash(productId) % N`, does that spread GETs for a single hot product?

**Hint:** No, because `productId` stays constant across requests.

### Exercise 18 — Write Fan-Out

A hot key has 12 copies and the origin updates 200 times/s. If every update refreshes every copy, roughly how many copy writes/s occur?

**Hint:** 2,400 copy writes/s, before retries.

### Exercise 19 — Hot Counter

A view counter receives 100,000 increments/s. Does adding read replicas solve write authority?

**Hint:** No. Use sharded counters/aggregation or a controlled write-model change.

### Exercise 20 — Inventory

Only one unit remains, yet two cache copies both display `available=1`. Can two units be sold?

**Hint:** No, provided checkout enforces conditional writes/reservation authority; never rely on cache to allocate stock.

### Exercise 21 — Negative Caching

A non-existent ID is queried 30,000 times/s. How does negative caching help, and what pitfalls must be watched?

**Hint:** Cuts DB misses; watch TTL, size bounds, tenant scope, and newly created records.

### Exercise 22 — Cache Avalanche

Redis L2 goes down and the app sends all 100,000 GET/s to MongoDB. What mechanisms protect the origin?

**Hint:** Permitted L1 stale fallback, bulkheads, rate limits, single-flight, load shedding, and gradual recovery.

### Exercise 23 — CDN

A public article is read millions of times. When is a CDN better than replicating 10 Redis keys?

**Hint:** When content is public cacheable, benefits from edge locality, and has suitable purge/TTL policies.

### Exercise 24 — Authorization

Two tenants share product ID `sku-001` with different prices. Can they share one global cache key?

**Hint:** No; keys/scopes and authorization must separate tenants or isolate public data explicitly.

### Exercise 25 — Heavy Hitters

Why can a `cacheKey` metric label across millions of keys be dangerous?

**Hint:** Cardinality explosion and identifier leakage; use top-K, sampling, or sketches.

### Exercise 26 — Benchmark

Design an experiment comparing L1-only, L2-only, L1+L2, and 4-copy L2 under skewed traffic. What must be measured?

**Hint:** p95/p99, origin QPS, cache node CPU/NIC, bytes, memory, hit/miss, freshness, and failover.

### Exercise 27 — Event Invalidation Risk

An invalidation worker disconnects for 3 minutes. How do you ensure the cache does not serve stale data indefinitely?

**Hint:** Hard TTLs, source revision / min-version gates, resync/reconciliation, and lag alerts.

### Exercise 28 — Comprehensive Design

A Java product catalog app handles 200,000 reads/s; 60% concentrate on 20 products, and one product takes 25%. Redis Cluster has 6 primaries, MongoDB is the origin, and products update every few minutes. Design:

1. How to measure top hot keys and distinguish reads vs. writes.
2. L1/L2 cache hierarchy.
3. TTL, jitter, SWR, and refresh-ahead.
4. Instance-level single-flight and distributed origin protection.
5. When multiple Redis read copies are warranted.
6. Key design, routing, and verifying slot placement.
7. Versioned entries and CDC/outbox invalidation.
8. Read-your-writes for admins; source authority at checkout.
9. N-1 capacity calculations.
10. Tenant/ACL protection.
11. Load and chaos testing.
12. Monitoring and rollback.

**Hint:** Never pick a "pretty" TTL or copy count before establishing baselines for p99, capacity, and freshness SLOs.

---

## 47. Hot-Key Read Scaling Design Checklist

### A. Diagnosis

1. Measure top keys by QPS **and** cost per operation.
2. Distinguish hot key/partition/shard and read vs. write load.
3. Measure hits/misses, payload bytes, CPU, network, disk, and p99.
4. Analyze traffic skew, bursts, and retry behavior.
5. Verify a genuine hot key vs. routing bugs or frontend polling.
6. Assess source authority and cache failover capability.

### B. Strategy Selection

7. Prioritize eliminating unnecessary client or API requests first.
8. Consider L1 local caches for small, rarely updated data.
9. Keep an L2 distributed cache to shield the origin.
10. Use single-flight/coalescing on misses and refreshes.
11. Apply TTL jitter, refresh-ahead, or SWR when freshness permits.
12. Evaluate read replicas, CDNs, or materialized read models per workload.
13. Create multiple read copies only when a single hot owner is the real bottleneck.
14. Route copy selection per request/caller rather than hashing the static logical key.
15. Verify physical cache-node/slot placement.
16. Size read copies from QPS, capacity, headroom, and N-1 failure.

### C. Maintaining Data Correctness

17. Define TTL and max staleness per business contract.
18. Separate stale-tolerant display reads from authoritative decisions.
19. Include revisions/epochs and block regressive refresh overwrites.
20. Design invalidation/update fan-out and partial-failure recovery.
21. Keep hard TTLs/resync so lost invalidations never leave permanent staleness.
22. Enforce read-your-writes / minimum versions where endpoints require it.
23. Scope cache keys by tenant, ACL, and locale as needed.
24. Never substitute read copies for atomic writes or unique reservations.
25. Align NoSQL consistency and read preferences with business requirements.

### D. System Protection

26. Mitigate cache stampedes, cold starts, and origin avalanches.
27. Enforce concurrency limits, rate limits, and bulkheads for L2 and origin.
28. Cap memory and configure eviction for both L1 and L2.
29. Keep top-K telemetry cardinality-bounded and free of PII.
30. Test heavy skew, update races, cache restarts, node loss, and AZ failures.
31. Monitor update lag, revision skew, and stale results.
32. Maintain rollback runbooks and scale down copies when hotness fades.
33. Measure actual improvements in p99, cost, availability, and correctness.

### Final Decision Matrix

| Situation | Primary direction | Key caveats |
| --- | --- | --- |
| Hot key has high L2 hit rate but shard CPU/NIC saturates | L1 cache, read replicas, or logical read copies | Don't just add RAM |
| Hot key misses simultaneously | Single-flight, jitter, SWR, refresh-ahead | Protect the origin |
| Redis hash slot gets hot | Measure slot/owner and pick replication or read copies | Simply moving slots may just relocate hotspot |
| Many keys hot on the same shard | Rebalance, placement, shard key, cache sizing | No need to replicate every individual key |
| Stale L1 after admin write | Minimum revision, bypass, or refresh | TTL alone is not read-your-writes |
| Read replicas lag | Read consistency / session policy | Never use for invariant-critical reads |
| Hot key mutates continuously | Reconsider copies/heavy fan-out | Write amplification and stale copies |
| Hot counter incremented continuously | Sharded counter or aggregate model | Never apply this pattern to inventory |
| Viral public catalog | CDN/edge plus L1/L2 | Match purge/freshness to contract |
| Non-existent key hammered heavily | Negative caching + rate limits | Bounded size, TTL, tenant scope |
| L2 Redis dies | Permitted L1 stale, origin bulkheads, load shedding | Prevent cache avalanche |
| One copy dies | N-1 capacity + health-aware routing | Never retry dead copy endlessly |
| Multi-tenant private data | Scope keys and enforce authorization | Never share a global copy |
| Suspected bottleneck | Top-K telemetry + per-node profiling | Avoid metric cardinality explosion |

**Conclusion:** A **hot key** is an access concentration that overloads a specific serving resource, not merely "frequently read data." For read-heavy, slowly changing values, serving capacity scales via **L1 local replication, L2 read copies, read replicas, CDNs, and read models**, paired with **single-flight, TTL jitter, refresh-ahead, and SWR** to prevent stampedes and protect the origin. Every copy introduces costs in **memory, update fan-out, invalidation lag, cache consistency, and failover capacity**. Size and design around **QPS, resources, p99, and freshness contracts**, preserve tenant and authorization scopes, and never let stale caches decide critical invariants like inventory or payments. For **hot writes**, the challenge is write authority and contention—requiring sound data architecture rather than simply replicating more keys. A strong design distributes **valid read load** while knowing unambiguously which copy is authoritative, which may be stale, and how the system recovers when caches fail.
