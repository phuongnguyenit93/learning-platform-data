# Handling Partial Data Loss or Full Cache Flush

> **Chapter:** Fault Tolerance  
> **Module:** DATA_CACHING

A Spring Boot system serves 20,000 read requests per second, using per-JVM **Caffeine L1** and shared **Redis L2**. Normally 95% of requests are answered from caches, with only 5% hitting the database. After a config change or Redis incident, most keys disappear. Within seconds, thousands of clients experience simultaneous cache misses; the database, sized for 1,000 reads/second, is pushed near 20,000 reads/second. Redis is back online, yet the data source and entire API can still collapse from overload while caches refill.

A subtler incident occurs when Redis loses only **part of its keys** due to eviction, synchronized TTL expiry, or an unavailable shard. Caffeine on already-warm pods keeps hitting while newly started pods suffer heavy misses. Observed latency and returned data become **inconsistent across instances**. If the system uses uncontrolled stale caches, some requests may even receive outdated data or stale access permissions.

The topic **"Handling Partial Data Loss or Full Cache Flush"** in the **Fault Tolerance** chapter of **DATA_CACHING** teaches how to anticipate, detect, and recover from these situations. Consistent with the whole module: reduce latency and source load via cache keys, TTLs, eviction, invalidation, stampede protection, and distributed caching with **Caffeine, Redis, and Spring Cache**, while preserving **correctness, freshness, capacity, and operability**.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **valid cache misses**, **expired**, **evicted**, **explicitly deleted**, **read errors**, **schema mismatches**, **lost shards**, and **completely cold caches**.
2. Explain why caches are **losable copies**, whereas authoritative sources and business invariants must never depend on caches retaining values.
3. Predict consequences of partial/full loss across **per-JVM Caffeine L1**, **Redis L2**, application instances, and databases.
4. Design **graceful degradation** read paths: cache misses/failures, bounded source access, retry budgets, and contract-compliant fallbacks.
5. Use **single-flight, distributed coordination, rate/concurrency limits, backpressure, and load shedding** to prevent cache stampedes during refills.
6. Plan **selective warming** with budgets, deadlines, hot-key prioritization, and stop criteria.
7. Prevent **stale repopulation**, false negative caches, or lost **read-your-writes** after cache data vanishes.
8. Use instrumentation and fault injection to test partial eviction, full flushes, Redis outages/restarts, and multi-instance recovery.
9. Build runbooks with proper recovery sequencing and SLO/RTO targets without turning cache incidents into database outages.

## 2. Foundational Principle: Caches Are Allowed to Disappear

A typical cache is not the business source of truth. For products, orders, or payments:

~~~text
Database / authoritative service
    -> holds authoritative versions/transactions.

Caffeine / Redis
    -> read-optimization copies; may expire, be evicted, or become unreachable.
~~~

The system needs a **correct cache-miss handling path**, which does not mean every miss must immediately flood the database. That path must evaluate **freshness, load, timeouts, permissions, and source errors**.

### Three Distinct Guarantees

| Guarantee | Goal | What Cache Loss Affects |
| --- | --- | --- |
| **Correctness** | Never return wrong tenant/version/permissions or turn errors into absence | Must never be broken |
| **Availability** | Keep serving critical requests when one tier fails | Can degrade controllably |
| **Performance** | p95/p99 and source QPS within budget | May degrade temporarily; must bound recovery |

Not every cache is safe to lose: a system using Redis for **sessions, rate limits, locks, queues, or token revocations** is no longer purely "reloadable read-result caching." This lesson focuses on **data caches**; stateful/coordination stores require dedicated durability and failure plans.

## 3. Reference Topology: Redis L2 and Multiple Caffeine L1s

```mermaid
flowchart TB
    CL[Clients / Load Balancer] --> A[Spring Boot App A]
    CL --> B[Spring Boot App B]
    CL --> C[Spring Boot App C]
    A --> LA[(Caffeine L1 A)]
    B --> LB[(Caffeine L1 B)]
    C --> LC[(Caffeine L1 C)]
    A --> R[(Redis L2)]
    B --> R
    C --> R
    A --> DB[(Database / authoritative source)]
    B --> DB
    C --> DB
    R -. Invalidation events .-> A
    R -. Invalidation events .-> B
    R -. Invalidation events .-> C
```

Each L1 lives **inside a single JVM heap**. Restarting App A makes L1 A cold without wiping L1 B/C. Redis L2 is shared, so losing keys in Redis affects every JVM **when they need L2**. However, L1 B/C may keep hitting until their own TTLs/invalidations; thus **rising Redis MISSes do not prove every user sees a cache miss**.

### Distinguish Two Architectures

- **Direct Spring `RedisCacheManager`:** all lookups through cache advice hit Redis unless a separate local tier is explicitly built.
- **Caffeine L1 → Redis L2 → source:** the app needs a cache adapter/service implementing lookup/promotion/eviction and consistency. Listing both `CaffeineCacheManager` and `RedisCacheManager` inside `CompositeCacheManager` **does not automatically create an L1/L2 read-through pipeline**.

During incidents, know **the actual executing cache path**, rather than guessing from bean names or Redis/Caffeine configuration presence.

## 4. Incident Classification Matrix: Not All Misses Are Alike

| Phenomenon | Observable Signal | Common Cause | Initial Handling Path |
| --- | --- | --- | --- |
| **Single-key cold miss** | GET returns valid "no value" | Key never loaded | Load source within budget |
| **TTL expiration** | Key existed, now expired | Soft/hard TTL reached | Revalidate/reload; prevent simultaneous bursts |
| **Capacity eviction** | Key vanished before TTL | Caffeine weight/size, Redis maxmemory policy | Valid miss; tune admission/capacity |
| **Targeted invalidation** | Key deleted after DB update | Business event or explicit DEL | Load new version, block old loaders |
| **Partial key loss** | Group/range of keys misses | Selective flush, policy, shard/node, namespace shift | Scope + throttle load |
| **Full logical cache loss** | Most keys in namespace miss | Flush, Redis data loss, new keyspace migration/release | Recovery mode + staged warm |
| **Cache read error** | Timeout, connection refused, deserialize exception | Redis down/network/serializer | **Never** treat as cached ABSENT |
| **L1 stale when L2 lost** | One pod hits stale, another misses | Event gap, version drift, L1 TTL | Check freshness/version |
| **Negative cache lost** | Many "non-existent" lookups hit source | Negative entries expired/deleted | Cap lookups, cache only trusted ABSENT |
| **Redis failover** | Temporary errors, key changes, or data loss per config | Replica promotion/replication lag | Reconnect, version validation, never assume zero data loss |
| **Version/serializer mismatch** | GET key decode error or miss from new namespace | Rolling deployment | Schema-aware miss/error handling |

**Valid cache misses**, **cache errors**, and **domain not-found** are three separate outcomes. A Redis timeout **is not** confirmation that product 42 does not exist.

## 5. Partial Loss and Full Loss Propagate Differently

### Partial Loss

Redis loses only a few hot keys, a product group, or keys on one shard:

~~~text
Traffic: 20,000 requests/s
L1 still hits 70% of requests
L2 hits most remaining requests
A group of 50 keys suddenly MISSes continuously
~~~

Primary risk is a **hot-key stampede**: many requests hit the same expensive key, load the source concurrently, and overwrite each other.

### Full Loss

Redis dataset is empty or the app switched prefixes/versions making old keys unreadable:

~~~text
Traffic: 20,000 requests/s
L1 retains some hits, yet L2 is mostly cold
As L1 expires or pods restart: source sees widespread misses
~~~

Primary risk is a **wide-key miss storm**: thousands of distinct keys must reload. **Per-key single-flight does not cap total load across distinct keys**, because 10,000 separate keys still create 10,000 source loads.

### Losing One Tier Does Not Mean Losing the Source

If Redis is merely **temporarily unreachable**, Redis data may still be intact; running `FLUSHALL` on reconnect is counterproductive. If Redis was wiped empty, resetting connections will not restore previously cached app data. Diagnose state before acting.

## 6. Explicit SLOs and Consistency Assumptions Must Be Written Down

Example product catalog service:

~~~text
Peak traffic: 20,000 requests/s.
Normal source reads: <= 1,000 requests/s.
Safe source read budget during recovery: <= 1,500 requests/s.
Typical product: eventual freshness within 60 seconds.
Read-your-writes request: must not return version lower
  than committedVersion supplied by trusted server path.
Redis outage policy: fail over to source within budget,
  otherwise 503 / bounded retry for noncritical traffic.
~~~

These are **hypothetical numbers** for illustration, not production defaults. Other systems may grant stale grace windows, or forbid staleness for transaction prices, access permissions, and financial data.

### When Cache Loss Impacts Three Goals

1. **Correctness:** can reload accurately from source, yet must check versions, security, tenants, and negative semantics.
2. **Latency:** sources are usually slower than Redis/Caffeine hits; cold caches raise p99.
3. **Source load:** sudden request spikes can overwhelm database pools/CPU, turning cache loss into a cascade outage.

Fault tolerance does not mean forcing HTTP 200 at all costs. Near source saturation, **bounded errors with sensible Retry-After** can beat hanging every request until timeout and exhausting resources.

## 7. Separating Missing, Null, Empty, Exceptions, and Stale

The cache tier must explicitly represent:

~~~java
sealed interface LookupResult<T> {
    record Hit<T>(T value, long sourceVersion) implements LookupResult<T> {}
    record Miss<T>() implements LookupResult<T> {}
    record Failure<T>(String type) implements LookupResult<T> {}
}
~~~

This illustrates design; `Failure.type` must not leak secrets or raw exception messages. In the business domain, also distinguish `FOUND(value)`, `ABSENT`, and `EMPTY_RESULT`:

| Observation | Meaning | How Is It Stored? |
| --- | --- | --- |
| L1/L2 MISS | No valid cache entry | May load source |
| Cache value is `ABSENT` | Source confirmed no record | Dedicated negative TTL/invalidation |
| Cache value is `EMPTY_LIST` | Query succeeded with empty result | Query membership/version policy |
| Redis timeout | Unknown whether key exists | Failure path, **never** convert to ABSENT |
| DB timeout | Unknown whether record exists | Return error/permitted fallback |
| Stale entry v17 | Entry has data yet below required version | Reject or revalidate; never return as fresh HIT |
| Deserialization error | Bytes do not decode under schema | Quarantine/miss/error metrics; never parse to business null |

If the source is in an outage and Redis is also lost, **accurate results cannot be inferred**. Serve cached stale only when cache entries remain and contracts permit; once caches are completely empty, never fabricate default values to return success.

## 8. Recovery Principle: Check the Source Before Refilling

A runbook with three decision points:

```mermaid
flowchart TD
    A[Cache miss / widespread errors] --> B{Cache read failed?}
    B -->|Yes| C[Classify Redis/network/provider failure]
    B -->|No| D[Confirmed cache miss / eviction]
    C --> E{Source healthy and budget available?}
    D --> E
    E -->|Yes| F[Bounded load + validate version]
    E -->|No| G{Allowed stale/fallback exists?}
    G -->|Yes| H[Serve explicitly permitted fallback]
    G -->|No| I[Fail fast with 503 / retry policy]
    F --> J{Value still eligible to publish?}
    J -->|Yes| K[Populate cache with TTL/version]
    J -->|No| L[Discard stale publication / revalidate]
```

"Cache read failure" and "cache miss" may share one loader in some implementations, yet **telemetry and load decisions must stay separate**. Any fallback must check permissions, tenant, `minVersion`, `hardDeadline`, and request deadline.

## 9. Controlling Recovery Modes with a State Machine

Systems need not unleash all requests onto the DB the instant Redis starts missing. Model operational states:

```mermaid
stateDiagram-v2
    [*] --> NORMAL
    NORMAL --> SUSPECT: miss/error spike
    SUSPECT --> NORMAL: short anomaly resolved
    SUSPECT --> DEGRADED: confirmed cache loss/outage
    DEGRADED --> RECOVERING: source budget + cache available
    RECOVERING --> NORMAL: metrics stable + warm coverage
    RECOVERING --> DEGRADED: errors, overload or version gap
    DEGRADED --> NORMAL: recovered and verified
```

Behavior definitions:

| State | Lookup | Source Loading | Warm-Up | Gate |
| --- | --- | --- | --- | --- |
| **NORMAL** | L1 → L2 → source | Daily budget | Hot-path/lazy only | Normal SLOs |
| **SUSPECT** | Measure per-tier misses/errors | Tighten concurrency on anomalies | Hold heavy loading | Alert, verify root cause |
| **DEGRADED** | May bypass failing tier, keep valid L1 | Hard budget, priority, breaker | Pause if DB weak | Protect DB/API |
| **RECOVERING** | Gradually restore L2 and L1 | Split budget: user requests + warm | Small batches of hot keys | Version, memory, QPS, p99 |

Transitions need **hysteresis** (asymmetric entry/exit thresholds and long enough observation windows) to prevent flapping as hit rates oscillate. Across multiple JVMs, states may be node-local, yet source load budgets must coordinate so **the sum across nodes** never exceeds the budget.

### Avoid Storing Recovery Flags Solely in Failing Systems

If the `DEGRADED` flag lives only inside the failing Redis, apps cannot read controls when needed most. Use control planes with proper fallbacks or pre-deployed local-safe defaults. A central controller can hand out tokens while local caps still protect the source when the controller is unreachable.

## 10. Estimating Miss Storms After Cache Loss

Let:

- \(Q\): API request rate, requests/s.
- \(h_1\): L1 hit probability across lookup requests.
- \(h_2\): L2 hit probability **conditional on L1 miss**.
- \(m\): average source reads per miss requiring reload.

In a simple model without retries/coalescing:

\[
Q_{\mathrm{source}} = Q(1-h_1)(1-h_2)m
\]

Suppose \(Q=20{,}000\), \(h_1=0.70\), \(h_2=0.85\), \(m=1\):

\[
Q_{\mathrm{source}} =
20{,}000\times0.30\times0.15=900\ \mathrm{reads/s}
\]

If Redis loses all keys so \(h_2\to0\) while L1 stays warm:

\[
Q_{\mathrm{source}}\approx20{,}000\times0.30=6{,}000
\]

Adding a rolling restart making L1 cold too can send **nearly 20,000 reads/s** at the source without admission/concurrency budgets—over 20× baseline.

### Why Is This Only an Estimate?

Same-key requests may coalesce, one source call may load multiple rows, retries/background refreshes add load, and timeouts undercount counters. **Measure actual source executions/DB queries** rather than inferring from HTTP request counts.

### Recovery Time by Key Count

If \(N=120{,}000\) keys must load and the warm-up budget is \(B=300\) source loads/s:

\[
T_{\min}=\frac{N}{B}=\frac{120{,}000}{300}
=400\ \mathrm{s}
\]

Roughly 6 minutes 40 seconds **is a theoretical lower bound**, excluding retries, network overhead, large keys, writes, and user impact. You do not need the entire keyspace: the top hot set brings most of the gain.

## 11. Source Budgets Must Be Cluster-Wide

A classic error:

~~~text
DB safe recovery budget = 1,500 reads/s.
20 pods with local limiter = 1,000 reads/s/pod.
Potential total = 20,000 reads/s.
~~~

**Local limiters are not global limiters.** Conservative per-node split by max replicas:

\[
B_{\mathrm{per\ node}} \leq
\frac{B_{\mathrm{cluster}}}{N_{\max}}
\]

For example, \(1500/20=75\) source reads/s/node. That can underutilize capacity when few pods run; more flexible options include global token budgets, adaptive sharing, or queues at the source service. **When coordination fails, local caps must remain safe.**

### Partitioning Live Traffic and Warm-Up

~~~text
Source recovery budget 1,500 reads/s:
  - Live high-priority misses: max 1,000
  - Low-priority API misses: max 200
  - Background warm-up: max 300
~~~

These are illustrative figures. Warm-up must **yield** whenever DB pool waits or p99 rise. Never let cache refill jobs eat up the connection pool and fail live user requests.

### When the Source Overloads

Bound waits, prioritize critical traffic, return bounded errors with sensible `Retry-After`, and use retries with jitter. When the backend lacks capacity, `503 Service Unavailable` usually fits better than implying user quota abuse via `429 Too Many Requests`, subject to your API contract.

## 12. Concurrency Budgets Differ from QPS Budgets

Suppose DB reads average 100 ms. Serving 1,000 loads/s in a steady model gives average concurrent loads:

\[
L=\lambda W=1000\times0.1=100
\]

This is **Little's Law** for rough estimation, not a mandatory semaphore setting. As DB p99 climbs, queues/in-flight grow too:

- **Rate limit:** caps load starts per unit time.
- **Semaphore:** caps concurrently executing loads.
- **Bounded queue:** caps callers waiting for permits.
- **Deadline:** stops holding sockets/threads forever.
- **Circuit breaker:** avoids hitting continuously failing dependencies; half-open probes are budgeted.

Never just set `maximumPoolSize=100` with unbounded queues, because memory/timeouts can still trigger cascades.

### Pseudocode

~~~text
cache lookup(key):
  valid HIT -> return
  MISS or fallback-eligible cache-read failure ->
    try source permit before deadline:
      available -> source load, validate, conditional publish
      unavailable -> permitted stale/fallback or explicit error
~~~

Budgets must encompass **scheduled refreshes, retries, canaries, warm-up, and live misses**. Splitting into separate limiters without summing against a total quota can still overload the DB.

## 13. L1 Keeps Data When Redis L2 Is Lost: Use or Discard?

| L1 Entry | Request | Usable? |
| --- | --- | --- |
| Within hardDeadline, matching version | Eventual read | Possibly per contract |
| Version v17, request has `minVersion=18` | RYW | **No** |
| Past hardDeadline | Strict freshness | Never return as fresh |
| User permissions revoked | Sensitive data | Must check current authorization |
| L1 v17, Redis lost events/generation | Current rules/prices | Needs revalidation/version barrier |
| Public immutable artifact by content hash | Matching immutable URL/version | Yes if integrity holds |

### Bounded Stale Fallback

A stale grace applies only when the entry **still exists** and the contract allows it. Store metadata:

~~~java
record CacheEnvelope<T>(
    T value,
    long sourceVersion,
    Instant validatedAt,
    Instant hardDeadline,
    String schemaVersion
) { }
~~~

If `expireAfterWrite` makes Caffeine evict values as soon as soft TTL ends, **no value remains for fallback**. Retain envelopes until a longer hard deadline while read paths enforce soft vs hard TTL, rather than expecting Caffeine to manage two deadlines natively.

### Do Not Re-Mint Data Age

When Redis recovers, promoting L1 → L2 or L2 → L1 **must not reset `validatedAt`/`hardDeadline`** unless the source was revalidated. A 9-minute-old snapshot does not become fresh just because it was written to Redis with a 10-minute TTL.

## 14. Hot-Key Stampedes: Partial Loss Still Causes Major Incidents

A shared exchange-rate or metadata key gets evicted from Redis. JVMs lacking L1 entries all miss together:

```mermaid
sequenceDiagram
    participant R as Concurrent HTTP callers
    participant A as Application Caffeine
    participant X as Redis
    participant DB as Source
    R->>A: GET key K concurrently
    A->>X: GET K
    X-->>A: MISS
    A->>DB: Many loads without coalescing
    DB-->>A: Same source snapshot
    A-->>R: Responses
```

**Local solution:** Caffeine `Cache.get(K, loader)` or shared per-key in-flight futures merge same-key source loads **within one JVM**. Futures must complete on both successes and errors, and one caller cancelling must not accidentally kill a computation shared by others.

**Cross-JVM solution:** accept bounded duplicate loads within budget or use distributed leases/coordination with bounded waits and fencing/version checks. Spring `@Cacheable(sync=true)` does not guarantee one cluster-wide loader across separate JVMs/providers.

### Under Full Loss, Per-Key Single-Flight Is Insufficient

100,000 unique missing keys do not coalesce with each other. You need **global source budgets and admission** alongside coalescing. A design preventing only single-key duplication will not protect the DB from wide-key miss storms.

## 15. TTL Jitter and Avoiding a Second Synchronized Expiry Wave

50,000 keys loaded together after a deploy with a 10-minute TTL can expire simultaneously 10 minutes later, causing a **second miss wave**.

Solutions:

- **Subtractive jitter:** effective TTL between 8–10 minutes when hard freshness limit is 10 minutes.
- **Bounded refresh ahead:** reload hot keys prior to soft expiry; always enforce source versions and source budgets.
- **Staggered prewarm:** load in groups to avoid shared deadlines.
- **Hotness admission:** keep one-off keys out of warm queues.
- **Bounded refresh:** scheduled refreshes share quotas with user misses.

Never use additive jitter pushing entries past hard deadlines. In Caffeine, per-entry TTL jitter requires `Expiry` or custom envelope metadata; `expireAfterWrite(Duration)` sets a **fixed** TTL across all entries.

### Expiration Is Not Refresh

`refreshAfterWrite` on loading caches sets a **refresh eligibility threshold**, not hard expiration. Some configurations serve old copies while loading new ones; use only when freshness contracts allow, and test loader failures.

## 16. Restoring Redis from Old Snapshots Can Resurrect Stale Data

Redis supports persistence/replication depending on deployment (RDB, AOF, managed snapshots), yet when using Redis as a **data cache**, systems usually have an authoritative source to reload from rather than treating Redis backups as truth.

~~~text
00:00 Redis RDB snapshot contains price v17.
00:05 DB COMMITs price v18; invalidation deletes v17.
00:10 Redis restarts from 00:00 snapshot.
00:11 Redis may hold price v17 again.
~~~

**Restores can reintroduce previously invalidated values.** Check source versions/generations/`hardDeadline`, isolate namespaces if needed, or revalidate critical keys. Never equate "Redis data is back" with "cache is safe."

### Failover Does Not Mean Zero Data Loss

- Redis replication and failover can incur lag/data loss per topology/config.
- Redis Cluster can lose or isolate only a subset of hash slots.
- RDB/AOF are durability options, **not replacements for cache business consistency contracts**.
- For easily reconstructible cached values, reloading controllably from source can be safer than trusting old snapshots.

## 17. Distinguishing FLUSH, Namespace Changes, and Redis Outages

~~~text
FLUSHDB: wipes keys in target logical database per command scope.
FLUSHALL: wipes keys server-wide per command scope.
Release v3: stops reading app:v2: prefix even though keys still exist.
Redis unavailable: keys may exist yet clients cannot connect.
Replica failover: partial data may be missing.
~~~

**Do not conclude `FLUSHALL` occurred just because hit rates dropped.** Check audits, rollouts, bounded key scans/counts, Redis errors, cluster topologies, serializer changes, and namespaces.

### Namespace Migration Is Also a Full Logical Cold Start

If a new release reads only `app:v3:*`, the entire v3 cache starts cold even with abundant v2 data in Redis. Never copy v2 → v3 if serializers, logic, or business `sourceVersion` differ. Stage-warm v3 keys while temporarily retaining v2 for rollbacks if safe; budget memory overhead.

### Keyspace Notifications Are Not Reliable Event Logs

Redis keyspace notifications require explicit config and have delivery limits; Pub/Sub never replays messages missed while listeners were offline. If JVM B keeps Caffeine L1 during Redis data loss and misses invalidations, you need **generation/reconciliation/TTL/version barriers** per consistency requirements.

## 18. Mass Negative Cache Loss: Do Not Turn Errors into 404s

A platform receives heavy lookups for non-existent product IDs. Negative caching lowers source load, yet losing Redis negative entries can unleash **millions of empty-result SELECTs**.

~~~text
Before incident:
  80% of absent-key lookups return ABSENT from cache.

After incident:
  Requests query absent IDs -> DB SELECT.
  On timeout, apps may be tempted to return null as "not found."
~~~

Distinguish:

- `NOT_FOUND` from a **successful** source query can be cached as `ABSENT` with a dedicated short TTL.
- `EMPTY_LIST` is a valid query result needing query-membership invalidation/dependencies.
- Redis/DB timeouts, permission denials, serializer errors **are not ABSENT**.
- New `INSERT`s must invalidate cached negative records; version barriers may be required for read-your-writes.
- Negative cache TTLs must be bounded since keys can appear later; never raise TTLs just to inflate hit rates.

### Protecting the Source Against Many Non-Existent IDs

Rate-limit lookups by tenant/origin, validate ID formats, and enforce global source budgets. **Never blindly cache every arbitrary invalid ID string**; attackers can bloat keyspaces. Rate-limit malicious random misses or deprioritize unique one-off keys.

## 19. Partial Query Cache Loss: Consider Dependencies and Membership

Suppose Redis loses several entries of paginated search results:

~~~text
search:tenantA:q=keyboard:page=1 -> MISS.
search:tenantA:q=keyboard:page=2 -> HIT old snapshot.
product:42 -> HIT new version.
~~~

If pages come from different snapshots, users can see duplicates, missing items, or inconsistent ordering. This is more than a hit-rate issue.

### Contract-Based Options

- Snapshot/query generation embedded in keys of entire paginated results.
- Cursor-based pagination pinned to snapshots/watermarks.
- Invalidation by category/search group, not only product details.
- Shared TTL/`hardDeadline` across pages when eventual reads are acceptable.
- Where strict consistency is required, route queries to one source snapshot or return proper errors/retries.

**Cache loss does not inherently create wrong data** if each source load fetches a valid snapshot, yet mixing stale and fresh cached pages in one UX breaks pagination semantics.

## 20. Security/Tenant Scope During Degraded Modes

When Redis goes down, never disable authorization to "save source load." Severe bugs happen on fallbacks:

~~~text
Normal key: tenantA:product:42.
Degraded fallback lookup: product:42 (drops tenant).
=> Can return another tenant's data.
~~~

Or the app serves a `stale L1` holding revoked permissions because the DB is unavailable. For permission-sensitive data, failing closed is usually safer than stale allows.

### Invariants That Never Change During Recovery

1. Authorization checks run on **every request** at proper boundaries, including cache hits.
2. Keys and fallbacks always retain tenant/permission/locale/market scope affecting results.
3. Never use stale data to grant permissions when revocations require immediate effect.
4. Never let Redis failures skip source version/`minVersion` checks on critical transactions.
5. Logs/metrics must omit raw tokens, PII, or high-cardinality key digests.

## 21. Prioritized Cache Recovery: Hot Keys First, Never Load Everything

After full loss, "scan DB and load all records" is usually wasteful because:

- Most keys may go untouched for days.
- Loading everything triggers heavy source reads, deserialization/serialization, Redis writes, and network traffic.
- Redis has finite capacity; overly broad warm-ups can **evict hot keys you just loaded**.
- Some keys depend on permissions/tenants/current versions and cannot be reused safely without validation.

Instead, pick the hot set from **safe traffic history** (pre-incident, independent of lost Redis) and prioritize:

| Factor | Meaning | Caveat |
| --- | --- | --- |
| Request frequency | How often key was read | Bots/random IDs can skew counts |
| Recency | Whether key was used recently | One-off spikes are not lasting hot keys |
| Miss cost | DB/compute cost per miss | Caching expensive one-offs may still waste resources |
| Key size | RAM and network cost | Huge keys crowd out many small keys |
| Expected future demand | Likelihood of reads in recovery window | Estimate only, never guaranteed |
| Security/tenant scope | Safe to prewarm multi-tenant? | Never preload sensitive data from unprivileged manifests |
| Freshness/version | Is source snapshot fresh enough? | Never prewarm v17 when current must be v18 |

### Illustrative Priority Score

For key \(i\), estimated benefit:

\[
V_i = p_i(C_{\mathrm{miss},i}-C_{\mathrm{hit},i})
\]

and capacity efficiency:

\[
E_i = \frac{V_i}{\max(s_i,1)}
\]

Where \(p_i\) is probability key is needed in the recovery window, \(s_i\) is expected bytes, and \(C\) uses **one consistent unit** (latency, CPU time, or cost). This is only a heuristic; balance fairness across tenants/priority classes and never use scores as business-logic guarantees.

## 22. Warm-Up Manifests and Operational Budgets

An illustrative **design manifest**, not an official Spring/Caffeine/Redis format:

~~~yaml
runId: cache-recovery-2026-12-05-001
sourceRevision: catalog-generation-241
keySchema: product-detail-v3
groups:
  - name: featured-products
    keysCount: 300
    priority: high
  - name: popular-category-first-pages
    keysCount: 80
    priority: medium
  - name: long-tail-products
    keysCount: 50000
    priority: lazy-only
budget:
  sourceQps: 300
  sourceConcurrency: 20
  redisWriteQps: 600
  maxBytesToWarm: 104857600
  deadlineSeconds: 600
stopWhen:
  sourceP99MillisAbove: 250
  dbPoolPendingAbove: 20
  redisWriteErrorsAbove: 5
~~~

Thresholds are illustrative; `sourceRevision` must come from a trusted source rather than assuming all groups share one version when business logic differs. `keysCount` does not instruct reading a lost Redis list; candidate lists come from **aggregated hot-key logs, materialized manifests, or authorized data sources**.

### Recovery Sequence

1. **Stop destructive operations** and isolate: stop extra full purges until root cause is clear.
2. **Protect the source** with source QPS/concurrency budgets; prioritize live critical requests.
3. **Verify Redis stability:** connectivity, memory, auth, replication/topology, write path.
4. **Pick a new namespace/version if needed** so stale restored values are not reused accidentally.
5. **Warm hot sets in batches** via manifests carrying source watermarks/tenant scopes.
6. **Observe** Redis hits/evictions, DB QPS, p95/p99, queues, freshness/version rejects.
7. **Increase batches gradually** if healthy; throttle/stop immediately when stop criteria fire.
8. **Leave long tails to lazy demand** rather than trying to preload every key.

### Preventing Warm-Up Workers from Stepping on Each Other

Across multi-JVM clusters, avoid having every pod run the same 300-key manifest independently without coordination. Use controller jobs with ownership/partition assignment and idempotent key writes. Even when workers restart, jobs need deadlines, retry/backoff, and must stay inside source budgets.

## 23. Warm-Up Must Not Become a New Source of Stale Data

When warming keys, never trust yesterday's snapshot if business contracts demand current data. Every warmed key must bind:

~~~text
cache key with tenant / schema / source generation.
sourceVersion from authoritative source or valid snapshot.
validatedAt and hardDeadline.
serialization version and integrity information when required.
~~~

### Versions and Races

~~~text
T1 Warm worker reads product v18.
T2 Writer COMMITs product v19 and invalidates v18.
T3 Warm worker finishes late, SETs Redis v18.
~~~

If workers only call `SET`, they **reintroduce stale copies** after invalidation. Use version-aware conditional publication, generation fencing, or pre-publish revalidation per consistency contract; separate read-version then `SET` commands are **non-atomic** when writers interleave.

### Incomplete Warm-Ups Can Still Be Valuable

Once 80% of hot traffic share is loaded, recovery may allow returning to NORMAL even with huge long-tail keys still cold. Define **traffic-weighted coverage** instead of merely counting warmed key percentages:

\[
\mathrm{coverage}_{\mathrm{traffic}} =
\frac{\sum_{i\in\mathrm{warm}} w_i}
{\sum_{i\in\mathrm{candidate}} w_i}
\]

Where \(w_i\) is expected request weight. 100 warm keys carrying 90% of traffic outperform 10,000 keys carrying 5%.

## 24. Spring Cache Reality: Read, Write, and Evict Failures

With the Spring Cache abstraction, error handling can be customized per operation via `CacheErrorHandler`. Policies **cannot be identical**:

| Operation | On Error | Reference Policy |
| --- | --- | --- |
| `GET` cache | Unknown if key exists | May skip cache and load source **if budget remains** |
| `PUT` cache | Source compute succeeded yet copy save failed | May return source data and report degraded |
| `EVICT` after DB update | Old value may keep serving | **Must not silently ignore** if consistency requires invalidation |
| `CLEAR` cache group | Some keys may remain | Needs alerts, retries/reconciliation/fencing as appropriate |

### CacheErrorHandler Example

~~~java
@Configuration
@EnableCaching
class CacheFailureConfiguration implements CachingConfigurer {
    private final CacheFailureMetrics metrics;

    CacheFailureConfiguration(CacheFailureMetrics metrics) {
        this.metrics = metrics;
    }

    @Override
    public CacheErrorHandler errorHandler() {
        return new CacheErrorHandler() {
            @Override
            public void handleCacheGetError(
                    RuntimeException e, Cache cache, Object key) {
                metrics.getFailure(cache.getName());
                // Allows target method execution when using
                // appropriate CacheInterceptor; source loader needs its own budget.
            }

            @Override
            public void handleCachePutError(
                    RuntimeException e, Cache cache,
                    Object key, Object value) {
                metrics.putFailure(cache.getName());
                // Reference policy: drop cache write, keep source result.
            }

            @Override
            public void handleCacheEvictError(
                    RuntimeException e, Cache cache, Object key) {
                metrics.evictFailure(cache.getName());
                throw e; // Do not pretend invalidation succeeded.
            }

            @Override
            public void handleCacheClearError(
                    RuntimeException e, Cache cache) {
                metrics.clearFailure(cache.getName());
                throw e;
            }
        };
    }
}
~~~

This example code needs imports, `CacheFailureMetrics`, `CacheManager` wiring, and integration tests against real Spring versions. Swallowing a `GET` error lets the target method run, **yet annotations do not automatically enforce DB bulkheads**. Bound the source inside adapters/services.

### Especially Dangerous: Post-Commit Evict Errors

If `@CacheEvict` runs after the DB commits, a cache eviction exception **cannot roll back already-committed data**. Returning an HTTP error can cause clients to retry an already-succeeded transaction. When durability is required, use outbox/CDC or invalidation protocols with retries/idempotency and version barriers. `throw e` above merely **avoids hiding errors**, rather than forming a complete distributed transaction strategy.

## 25. Avoiding Spring Self-Invocation Breaking Recovery/Invalidation

~~~java
@Service
class ProductService {
    @Cacheable("products")
    public Product getProduct(long id) {
        return repository.load(id);
    }

    @CacheEvict(cacheNames = "products", key = "#id")
    public void evictProduct(long id) { }

    public void update(long id, UpdateRequest request) {
        repository.update(id, request);
        this.evictProduct(id); // Bypasses Spring proxy advice.
    }
}
~~~

After updating, the app assumes the cache was cleared, yet `this.evictProduct` skips the AOP proxy in proxy mode. With populated Redis and multi-JVM Caffeine L1s, this can be mistaken for "cache failed to recover cleanly after incident." Tests must verify the real advice path.

### How to Fix

- Extract `ProductCacheInvalidator` into a separate Spring bean invoked via proxy.
- Or call `CacheManager`/cache adapters directly, defining key + version + after-commit timing.
- On DB transactions, emit invalidation **after commit**; use outbox when event durability is required.
- Test that keys/tenants/schemas match across read, put, and evict.

Switching `proxyTargetClass=true` does not fix self-invocation. Nor should data access authorization sit inside methods skipped by `@Cacheable` on hits.

## 26. Caffeine L1: An Entry Remaining in RAM Is Not Automatically Safe

Example local cache bounded by entry count and write duration:

~~~java
Cache<ProductKey, CacheEnvelope<ProductDto>> l1 =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(30))
        .recordStats()
        .build();
~~~

Code needs matching imports/domain types. After restarts, L1 is empty; on evictions, keys can vanish **before 30 seconds**. A local cache warming back up does not mean Redis L2 has recovered.

### Caffeine Loader Coalescing

~~~java
CacheEnvelope<ProductDto> value =
    l1.get(key, k -> loadWithBoundedSourceBudget(k));
~~~

When the mapping function executes inside one cache instance, Caffeine avoids duplicate computation for the same key **within one JVM**. Yet a loader blocked on a slow DB stalls same-key callers; distinct missing keys still share semaphores/rate limits.

With `AsyncLoadingCache` or in-flight futures, test failure/cancellation, complete exceptions to waiters, and never retain failed futures indefinitely. Never assume every wrapper uses coalescing APIs properly.

### Total L1 Loss During Deploys

During rolling restarts, only some pods start cold at once—far better than restarting 100% of pods while Redis is also cold. Yet if every new pod prewarms thousands of keys unboundedly, rollouts still overload sources. Cap concurrently initializing pods and their load budgets.

## 27. Java Facade: Cache Read Errors Do Not Open DB Floodgates

An explicit design (helpers are application abstractions):

~~~java
final class ResilientProductReader {
    private final Cache<ProductKey, CacheEnvelope<ProductDto>> l1;
    private final RedisSnapshotAdapter l2;
    private final ProductRepository source;
    private final SourceBulkhead bulkhead;
    private final Clock clock;

    ProductDto get(ProductKey key, long minVersion) {
        Instant now = clock.instant();
        CacheEnvelope<ProductDto> local = l1.getIfPresent(key);
        if (acceptable(local, minVersion, now)) {
            return local.value();
        }

        try {
            CacheEnvelope<ProductDto> remote = l2.read(key);
            if (acceptable(remote, minVersion, clock.instant())) {
                promoteWithRemainingDeadline(key, remote);
                return remote.value();
            }
        } catch (CacheUnavailableException cacheFailure) {
            metrics.recordCacheReadFailure(cacheFailure);
            // Cache failure is NOT ABSENT.
        }

        try (SourcePermit permit = bulkhead.tryAcquire(Duration.ofMillis(50))) {
            if (permit == null) {
                throw new SourceOverloadedException();
            }
            ProductWithVersion found = source.loadAtLeast(key, minVersion);
            CacheEnvelope<ProductDto> fresh = envelope(found);
            if (!acceptable(fresh, minVersion, clock.instant())) {
                throw new SourceNotFreshException();
            }

            try {
                l2.putIfNotOlder(key, fresh);
            } catch (CacheUnavailableException cacheFailure) {
                metrics.recordCacheWriteFailure(cacheFailure);
            }
            putLocalIfNotOlder(key, fresh);
            return fresh.value();
        }
    }
}
~~~

This is **architectural Java pseudocode**, not self-compiling classes: `SourceBulkhead`, `CacheUnavailableException`, `ProductWithVersion`, `metrics`, `putIfNotOlder`, `acceptable`, `SourcePermit`, etc., need implementing. The snippet shows only the `FOUND` result; real projects must separate `ABSENT`, empty, and source errors.

### Four Guarantees to Test

1. Source permits release on every path, including timeouts/exceptions.
2. `tryAcquire` waits boundedly without blocking web threads infinitely.
3. `putIfNotOlder` must be **atomic/version-safe** under competing writers; separate client GET → SET is not CAS.
4. `putLocalIfNotOlder` never regresses below watermarks the JVM already observed.

If `loadAtLeast` requires primary reads due to replica lag, the source layer must genuinely guarantee the minimum watermark. Method naming alone does not create consistency.

## 28. Redis Outages: Timeouts, Breakers, and Probing

~~~text
NORMAL:
  Redis GET fast -> HIT or MISS.
SUSPECT:
  L2 error rate rising, timeouts stretching.
DEGRADED:
  Circuit breaker OPEN for bounded interval.
  Bypass Redis GET, keep valid L1 or bounded source load.
HALF_OPEN:
  Limited probes to Redis.
RECOVERING:
  Redis reachable again yet keyspace may be cold.
  Staged fill, watch DB budget and Redis p99/errors.
~~~

A CLOSED breaker **does not mean the cache is warm**. Cold-miss budgets must remain active until source metrics stabilize.

### Never Blindly Retry Every Operation

- Retrying GETs raises p99 if timeouts are long.
- Retrying SETs can be safe for idempotent keys/values/versions, yet TTL must stay accurate.
- Retrying post-commit invalidation requires durable events, idempotency, and version barriers; never loop infinitely inside HTTP requests.
- Redis `OOM command not allowed`/noeviction cannot be cured by retry storms; fix admission/capacity.

### Overall Request Deadlines

A 500 ms HTTP deadline must never wait 400 ms for Redis, then 400 ms for source, and 400 ms on retries. Partition the overall deadline across cache, source, queues, serialization, and authorization.

## 29. Redis Capacity: Common Cause of Partial Loss

As Redis nears `maxmemory`, eviction policies discard subsets of keys. Metrics evolve as:

~~~text
used_memory / maxmemory rises.
evicted_keys rises.
keyspace_hits falls.
source loads and p99 rise.
~~~

Yet distinguish:

- **`expired_keys`:** keys expiring via TTL.
- **`evicted_keys`:** keys evicted due to policy/memory pressure.
- **`keyspace_misses`:** lookups finding nothing, from many causes.
- **Rejected writes/OOM:** Redis may reject PUT/SETs while some GETs still HIT.

Redis counters are usually node/process-scoped and reset on restarts; Redis Cluster must be observed **per shard**, not just aggregate RAM.

### Reducing Excessive Eviction

1. Analyze hot keys, actual byte sizes, and TTL retention.
2. Stop admitting large/one-off keys unlikely to be reused.
3. Clean up old namespaces controllably after rolling deploys.
4. Tune capacity/maxmemory policies to workload and persistence overhead.
5. Stop apps from endlessly repopulating low-value keys post-eviction.
6. Never run `KEYS *` or arbitrary mass-deletes in production.

**Eviction is valid behavior under capacity policies.** Bugs usually stem from apps failing to budget misses, freshness, and admission.

## 30. Cache Schema Mismatch: Logical Loss Rather Than Byte Loss

~~~text
App v1 writes product DTO schema v1.
App v2 reads same Redis key with serializer v2.
App v2 fails deserializing or misreads fields.
~~~

Some apps delete failing entries as misses; some return 500; worse is silently parsing default values.

- **Version namespaces** when serializer/engine semantics become incompatible.
- Store `schemaVersion`/`sourceVersion` in cache envelopes and reject mismatches.
- Deserialization failures are **cache errors**, not domain `ABSENT`.
- Fall back to source only while source budget and authorization hold.
- Never use a namespace mismatch as an excuse to `FLUSHALL` the cluster.
- Rolling deploys must test v1→v2 and v2→v1; never copy old values just to keep hit rates pretty.

A value can remain valid JSON yet **carry wrong business semantics**. Test both deserialization compatibility and version correctness.

## 31. Read-Your-Writes and Cache Loss After a Transaction

A user writes via App A, then reads via App B:

~~~text
PUT App A /products/42 -> DB committedVersion=19.
GET App B /products/42?minVersion=19.
~~~

With Redis L2 empty, B may query a **lagging DB replica**, receive version 18, and populate Redis with v18. Cache loss exposed **source replica lag** normally masked by cache hits.

### Contracts That Must Hold

- Request `minVersion=19` must never return HTTP 200 with v18.
- Source adapters route to primary or wait boundedly for the replica to hit the watermark; if unmet, error per contract.
- Never cache copies below the watermark just because it is the "first refill."
- If B holds L1 v18 inside stale grace, RYW must still reject v18.
- When A commits yet invalidation/publish fails, outbox/CDC or version barriers must bridge the gap if consistency requires.

**Cold caches never relax correctness requirements.** Source backpressure may temporarily reject a request, yet must never serve v18 claiming it satisfies v19.

## 32. Invalidation Events Lost While Redis Is Unavailable

~~~text
10:00 App B L1 holds product v18.
10:01 App B subscriber disconnects.
10:02 App A DB COMMITs v19, emits event via Redis Pub/Sub.
10:03 App B reconnects; L1 still holds v18.
~~~

Redis Pub/Sub does not replay missed messages. Even if Redis data survives intact or partially vanishes, B may never learn v19 committed.

### Protections

1. **Reconciliation on reconnect:** selectively clear/invalidate local L1, compare generations or source watermarks.
2. **Bounded L1 TTL:** limits stale windows for eventual reads; never replaces RYW.
3. **Version barriers:** requests requiring v19 reject v18.
4. **Durable event paths:** transactional outbox/CDC and durable consumer replay/offsets when invalidations cannot be missed.
5. **Reconciliation budgets:** wiping L1 en masse causes miss storms, so apply source quotas.

**A producer outbox that ultimately only PUBLISHes to Pub/Sub still gives B zero replay** across disconnects. You need durable/replayable delivery or proven reconciliation.

## 33. When to Serve Stale vs When to Fail Closed?

| Data | On Cache Loss / L2 Error | Can Use Stale L1? |
| --- | --- | --- |
| Public marketing content | Load source within budget, or stale grace | Yes if freshness limits permit |
| Product catalog preview | Bounded source + optional stale | Per contract and version |
| Reference display price | Fresh-enough source if possible; else per UX contract | Only if explicitly marked as reference |
| Checkout price / transaction stock | Verify authoritative version before commit | Never use stale for commit decisions |
| Permissions/token revocation | Authoritative authorization, may fail closed | Usually no if permissions may be revoked |
| Accounts/balances | Business-required source consistency | Never automatically serve stale for transactions |
| Immutable content-addressed artifacts | Can read integrity-verified copies | Yes if content identity matches |

### Stale Must Carry Age and Version

To serve stale responsibly, record `sourceVersion`, `validatedAt`, `hardDeadline`/grace, tenant scope, and fallback reason. If L1 is completely lost, no copy exists to stale-serve. **Never invent fake data** or default `empty` just because the source is also down.

## 34. Losing All Redis During a Rolling Deployment: Double Cold Start

A scenario:

~~~text
T0 Redis data loss, most old pods' L1s stay warm.
T1 Deploy begins restarting pods.
T2 Each new pod has cold L1 and cold Redis L2.
T3 Source QPS surges sharply.
T4 Autoscaler adds pods due to rising latency.
T5 More fresh pods start cold, driving source QPS higher.
~~~

This is a **destabilizing feedback loop**. Measures:

- Freeze/slow rollouts during recovery if operational processes allow.
- Cap startup concurrency; never run warm-all inside readiness gates.
- Keep readiness focused on core app ability; cache warming runs separately and degrades under load.
- Never scale out unboundedly on latency when the real bottleneck is a saturated database.
- Prioritize restoring Redis L2 hot keys ahead of deployment waves.
- Enforce cluster-wide source budgets rather than trusting local limiters as pod counts grow.

**Adding pods adds zero database capacity**; when every request hits the source, scaling out web tiers worsens source overload.

## 35. Recovery and Correctness: Old Data Can Reappear After Deletion

Classic race:

```mermaid
sequenceDiagram
    participant A as App A loader
    participant DB as Authoritative DB
    participant W as App B writer
    participant R as Redis
    A->>DB: Read snapshot v18
    DB-->>A: v18, loader waits
    W->>DB: Commit v19
    W->>R: DEL key / publish invalidation v19
    A->>R: SET v18 after invalidation
    Note over R: Old value can reappear!
```

Thus "Redis `DEL` succeeded" is insufficient. Options:

- Embed source version in values and enforce **atomic conditional publication** rejecting older versions.
- Use generation/fencing so loaders started before invalidation get rejected.
- Use immutable versioned keys with a reliably resolved current-revision pointer.
- On read paths requiring `minVersion`, reject cached values older than the commit.
- Ensure source replicas never emit v18 as current once v19 is known.

A client-side **GET version → SET** is non-atomic against concurrent writers. Redis Lua/CAS or topology-compatible generation/lease protocols may be needed; test the race right at the publication boundary.

## 36. Integration Testing: Must Use Two Independent Spring Boot Processes

A single `@SpringBootTest` with two threads shares the same heap/JVM and Caffeine, failing to test how pod B's L1 behaves when A/L2 lose state. Minimal multi-process test:

```mermaid
flowchart TB
    T[HTTP test harness] --> A[App A / JVM A]
    T --> B[App B / JVM B]
    A --> L1A[(Caffeine L1 A)]
    B --> L1B[(Caffeine L1 B)]
    A --> R[(Redis L2 isolated)]
    B --> R
    A --> DB[(PostgreSQL isolated)]
    B --> DB
    T -. test-only fault injection .-> R
    T -. assertions / metrics .-> DB
```

Run two Spring Boot containers via Docker Compose/Testcontainers or two Java processes via `ProcessBuilder`. **Testcontainers spinning up Redis/Postgres inside one `@SpringBootTest` does not create two app JVMs.**

### Readiness and Identity

The harness waits for:

- App A/B HTTP ready, schema migrations/fixtures done.
- Distinct `processInstanceId`/`cacheInstanceId`.
- Both A/B connected to **the exact same test Redis/DB instance**.
- When testing invalidation events, subscribers are actually subscribed and reconciled.
- Source query counters measurable and resettable/delta-readable per `runId`.

### Operate Strictly in Isolated Environments

Commands like `FLUSHDB`, `FLUSHALL`, restarting/stopping Redis, or simulated partitions belong **exclusively** on run-owned test Redis/containers. Never run them against shared production/staging caches; wiping Redis can destroy sessions, locks, or queues outside this lesson's scope.

## 37. Test 1 — Losing One Hot Key While All JVMs Read

~~~text
Given:
  Product 42, version 18 in DB.
  L1 A/L1 B empty for this key; Redis L2 holds entry.
When:
  Delete exact test Redis key product:42.
  Fire 100 concurrent requests to A and B for the same key.
Then:
  No responses return wrong version/tenant.
  Actual DB source loads stay within promised
  coalescing/budget limits.
  Redis repopulates with right envelope/version.
  In-flight futures clean up after success/error.
~~~

If the design uses local single-flight only, multiple JVMs may compute duplicates. **Do not assert exactly one cluster-wide DB query without a distributed coordinator.** Replace with explicit budgets and expected duplicate upper bounds per topology.

### Variant: Loader Failure

Block DB loading key 42 to force timeouts; all waiters must receive proper errors/fallbacks and in-flight state must clean up. Once DB recovers, new requests retry per policy; never return `ABSENT` just for a source timeout.

## 38. Test 2 — Losing a Key Range on a Shard/Group

~~~text
Given:
  1,000 hot keys spread across partitions.
  Warm selected keys into Redis and partial L1.
When:
  Make one key group/shard unavailable in test topology,
  or selectively delete test keyspace belonging to runId.
Then:
  Unaffected keys retain normal hit rates/latency.
  Affected keys use bounded source loads without flooding DB.
  Zero cross-tenant/old-schema fallbacks.
  Eviction/partial-loss metrics reflect only the affected group.
~~~

If production runs Redis Cluster, **test on a real multi-shard topology** for hash-slot/failover behavior; deleting 100 keys in standalone Redis simulates partial key loss without proving Cluster routing/failover.

## 39. Test 3 — Empty Redis, L1 Expiring Incrementally

~~~text
Given:
  Redis L2 holds 20,000 test keys, App A/B L1 partially warm.
  DB safe recovery budget configured for run.
When:
  On isolated test Redis, clear logical cache namespace.
  Send hot/cold key workload across A/B.
  Restart App B making L1 B cold.
Then:
  Source QPS/concurrency/queue deadline budgets are never exceeded.
  Live critical traffic stays prioritized.
  Warm-up loads hot keys in batches, halting if source overloads.
  Source version/RYW/tenant correctness never relaxes.
  Redis/Caffeine metrics recover verifiably.
~~~

**Important:** warming 100% of keys is not mandatory. If 90% traffic-weighted hot coverage is achieved with 5% of the keyspace, warm-up meets operational goals once p95/p99/source QPS stabilize.

### Negative Caches in the Same Test

Mix truly absent IDs with real products. Even when Redis negative entries vanish, apps must cache `ABSENT` only after source confirmation; Redis/DB timeouts must emit distinct errors. Verify source load budgets defend against random-key attacks.

## 40. Test 4 — Redis Connection Errors Where Keys May Still Exist

~~~text
Given:
  Redis holds v18, App A keeps valid L1.
When:
  Block network between App B and Redis in test.
  App B GETs, then Redis connectivity returns.
Then:
  Cache error metric rises, not counted as pure cache MISS.
  B uses bounded source/fallback or errors per contract.
  No retry storm pushes requests past deadlines.
  Redis becoming reachable again triggers no FLUSH/duplicate mass warm.
~~~

Test variants: Redis GET timeout, Redis SET OOM, Redis DEL failure, serializer mismatch. Each failure needs its own outcome; especially **post-commit eviction failures** must trigger retries/reconciliation/version barriers instead of being swallowed.

### Proving Reconnects Can Observe Stale Copies

While disconnected, App A commits v19 while B keeps L1 v18. When Redis recovers, B must not mark itself SAFE merely on TCP connect; handle subscriber event gaps or check source versions per contract.

## 41. Test 5 — Race: Old Loader Finishes After Invalidation

Never fire 1,000 random requests hoping a race happens. Use test hooks with barriers between **source snapshot read** and **cache publication**:

```mermaid
sequenceDiagram
    participant T as Test harness
    participant A as App A
    participant B as Writer B
    participant DB as Source
    participant R as Redis
    T->>A: Arm loader barrier for K
    T->>A: GET K
    A->>DB: Read committed v18
    DB-->>A: v18
    A-->>T: Barrier entered before put
    T->>B: PUT K commit v19
    B->>R: Invalidate K/generation v19
    B-->>T: committedVersion=19
    T->>A: Release loader barrier
    A->>R: Attempt publish old v18
    R-->>A: Reject/stage under old version
    T->>B: GET K minVersion=19
    B-->>T: >= v19 or valid bounded error
```

### Pass Criteria

- Test captures snapshot v18 **before commit**, not blocked before DB SELECT (otherwise A could read v19).
- After v19 commits, loader v18 never publishes/serves under the current key against contract.
- RYW request `minVersion=19` never returns v18 even if L1 is stale.
- If A started before commit and eventual contract allows, v18 for initial request A may be valid; state boundaries explicitly.
- Barriers enforce deadlines and cleanup in `finally` so CI never hangs.

### Testing Transaction Rollbacks

When a writer updates v19 **uncommitted**, never publish v19 into shared caches and then roll back leaving readers seeing uncommitted prices. Post-commit invalidation is essential, yet stale repopulation from pre-commit loaders must still be blocked.

## 42. Test 6 — Warm-Up Stops When DB Overloads

~~~text
Given:
  Empty test Redis; manifest with 50,000 keys.
  Background source budget = 300 loads/s.
When:
  Warm worker loads batches, DB p99 crosses stop criteria.
Then:
  Warm worker reduces or halts source request rate.
  No unbounded queueing.
  Live high-priority requests keep priority slots.
  Metrics record attempts/successes/errors/skipped.
  Can resume once source stabilizes and revision stays valid.
~~~

Variants:

- A large key triggers Redis OOM/rejected write: do not loop PUTs infinitely.
- Redis L2 restarts again mid-warm: workers are idempotent, causing no duplicate storm.
- A/B both receive warm triggers: never double total source loads.
- Release shifts namespaces mid-warm: old workers publish only to old generation or get fenced out.
- Replica lag: never write v18 into v19 namespace just to "finish the manifest."

## 43. Observability: Separating Cold Cache, Redis Down, and Slow DB

| Signal | Source | Helps Answer |
| --- | --- | --- |
| `cache_l1_hit/miss` | Caffeine A/B | Which pods are cold vs holding local entries? |
| `cache_l2_hit/miss` | Redis adapter | Is L2 truly missing or skipped via L1 hits? |
| `cache_read_errors_total` | Adapter/CacheErrorHandler | Redis timeouts/connections/schema failures? |
| `cache_put_errors_total` | Redis/Caffeine adapter | Compute succeeded yet populate failed? |
| `cache_evict_errors_total` | Invalidation pipeline | Could DB updates leave stale entries? |
| `source_loads_total` | Repository adapter/DB | How much did actual source load rise? |
| `source_load_inflight` | Bulkhead | Exceeding concurrency budgets? |
| `source_queue_wait_seconds` | Source gate | Are queues driving p99? |
| `source_rejected_total` | Load shedding | How many requests rejected to save DB? |
| `source_pool_pending/active` | JDBC pool | Is the pool exhausting? |
| `redis_evicted_keys` | Per-node Redis | Capacity evictions climbing? |
| `redis_expired_keys` | Per-node Redis | TTLs expiring in synchronized waves? |
| `redis_used_memory/maxmemory` | Redis | Memory pressure? |
| `redis_connection_errors` | Client | Network/failover/reconnects stable? |
| `cache_entry_source_age` | Read adapter | How long since values were revalidated? |
| `cache_version_rejects_total` | Freshness/RYW guard | Are stale entries blocked properly? |
| `cache_warm_attempts/succeeded` | Warm worker | How many keys attempted/loaded cleanly? |
| `cache_warm_traffic_coverage` | Traffic histogram | How much hot traffic is warmed? |
| `cache_invalidation_lag_seconds` | Event pipeline | Slow JVM event reception/application? |
| `subscriber_connected/reconciled` | Listener | Is the node safe after reconnect? |
| HTTP p95/p99, 5xx | Gateway/app | Did impact reach clients? |
| CPU/GC/heap/network | App/Redis/DB | Is recovery creating resource pressure? |

Metric names are illustrative; Actuator/Micrometer, Caffeine, and Redis exporters use version-specific names. `source_loads_total`, `cache_version_rejects_total`, and warm coverage typically require custom instrumentation.

### Reading the Right Denominator

- L1 hit rate = L1 hits / total L1 lookups.
- L2 conditional hit rate = L2 hits / L1 misses reaching L2.
- Redis `keyspace_misses` ignores requests already hitting Caffeine.
- Total source loads must sum **across all JVMs** or read DB counters scoped to `runId`.
- Redis restarts reset counters; use **rates, deltas, and restart markers**.

### Alert on Source Impact

Brief hit-rate dips may reflect normal traffic shifts. Alerts work best combining:

~~~text
L2 miss/error spike
AND source QPS / DB pool waits rising
AND API p99 or error budget degrading
~~~

Rising Redis errors with high L1 hits and calm DB still warrant fixing, yet differ in urgency from incidents already overloading the DB. Use **measured impact**, rather than assuming every cache miss is a critical outage.

## 44. Runbook: Detect → Protect → Refill → Verify

### A — Detect

1. Identify miss/error spikes across L1/L2 and Redis nodes/shards.
2. Check source QPS, JDBC pools, p99, API errors, and replica lag.
3. Classify partial eviction, TTL waves, namespace rollouts, flushes, Redis outages, or serializer mismatches.
4. Note affected tenants/groups, source versions, and incident start time.

### B — Protect

1. Pause broad warm jobs, unnecessary retries/refreshes.
2. Enforce **cluster-wide** rate/concurrency budgets, prioritizing live critical traffic.
3. Permit stale grace **strictly when contracts allow**; fail closed on tight permissions/transactions.
4. Ensure breakers/fallbacks never turn cache errors into `ABSENT` or fake success.
5. If rollouts/autoscaling add cold pods, throttle per operational procedures.

### C — Recover

1. Confirm Redis read/write paths are stable with accurate auth/topology.
2. Check whether restored datasets need a new namespace generation or revalidation.
3. Use hot-key manifests carrying source revisions, capping bytes/QPS/concurrency/deadlines.
4. Warm in batches, coordinating workers to avoid duplicate source loads.
5. Watch `minVersion`/invalidation gaps/stale publications before ramping traffic.

### D — Confirm Closure

1. Correctness PASSES across updates, negative caches, tenants, and RYW.
2. Source load/DB pool/p95/p99 sit within recovery SLOs.
3. Redis hits stabilize, evictions stay flat, memory keeps headroom.
4. Pods/subscribers reconciled after event gaps.
5. Recovery created no synchronized TTL expiry wave.
6. Write postmortem: root cause, timeline, affected clients, missing guardrails.

### What Not to Do

Never run `FLUSHALL` again "to reset clean," restore old data without checking versions, wipe Caffeine L1 across all JVMs simultaneously, or launch warm-all before DB capacity allows. Those actions turn containable incidents into wide outages.

## 45. Case Study: Redis Loses All Keys, Database Overloads During Recovery

**Hypothetical context:**

~~~text
24 Spring Boot pods.
Caffeine L1 maximumSize=10,000, expireAfterWrite=30s.
Shared Redis L2, product DTO TTL=5 minutes.
Source database: safe sustained 1,500 read queries/s.
API-wide traffic: 18,000 GET requests/s.
Normal L1 hit: 75%, L2 conditional hit: 80%.
~~~

### Before the Incident

Under an approximate model where each miss needs one source read:

\[
Q_{\mathrm{DB,normal}}=
18{,}000(1-0.75)(1-0.80)
=900\ \mathrm{reads/s}
\]

The database has sufficient 1,500 reads/s budget for source load. Redis/Caffeine offload as expected.

### The Incident

~~~text
T0 Redis L2 keyspace cleared in cache environment.
T1 L1 still hits 75%, yet 25% of requests drop to cold L2.
T2 DB potentially receives 4,500 source reads/s.
T3 DB pool waits climb, p99 rises, retries start.
T4 Autoscaler adds pods; new pods start with cold L1.
T5 DB takes even heavier load; 5xx errors appear API-wide.
~~~

Redis restoring connectivity at T1 **does not solve** overload because the dataset stays cold. Unbounded retries push loads past initial miss counts.

### Mistakes in Handling

1. Restarting all 24 pods to "reconnect Redis" → destroys remaining L1 hits.
2. Running bulk warm for 200,000 product IDs immediately → steals source slots from live traffic.
3. Extending Caffeine TTL indefinitely for stale entries → users see stale prices after commits.
4. Retrying Redis `SET` every 50 ms during OOM → worsens Redis overload.
5. Running `FLUSHALL` again because some pods kept old values → wipes newly recovered cache data.

### Controlled Recovery Plan

**First minute:** enable recovery gates, cluster-wide source concurrency/rate caps, prioritize critical requests; keep **still-valid** L1 entries per `hardDeadline`/version. Pause broad warm jobs and cold-pod rollouts.

**Once Redis stabilizes:** start warming 1,000 hot product keys, capped at **200 source loads/s** inside remaining budget after reserving quota for live traffic. Partition warm work by tenant/size; avoid 24 pods running the same manifest concurrently.

**As traffic-weighted hits recover:** expand to popular category first pages/next hot keys, stopping whenever DB p99/pool pending crosses thresholds. Long-tail requests lazy-load with bounded permits or return temporary errors under overload.

**Upon completion:** measure L1/L2 hits, Redis memory/evictions, actual DB QPS, API p95/p99, RYW failures, and subscriber states. Keep watching 5 minutes later to avoid a new TTL wave when hot keys expire together.

### Budget Math

If live traffic still generates 1,000 source reads/s and the DB safe budget is 1,500:

~~~text
Total DB budget: 1,500 reads/s.
Live reserved:   1,000 reads/s.
Warm reserved:     200 reads/s.
Safety headroom:   300 reads/s.
~~~

Never assume live stays fixed at 1,000; recovery controllers must measure **actual source load** and scale back warming whenever live misses rise. Headroom must account for source query complexity, write workloads, and DB background tasks.

### Criteria for Success

- Never return versions below `committedVersion` for RYW requests.
- Cache failures never turn into `NOT_FOUND`/`EMPTY`.
- Source QPS/concurrency and DB pool waits stay within chosen limits.
- Hot-set warming reaches target traffic coverage; full-keyspace warming is not mandatory.
- Redis errors/evictions decline without retry storms or stale repopulation.
- Rolling deploys and autoscaling do not reignite cold miss storms.

## 46. Fault-Tolerance Behavior Acceptance Matrix

| Incident or State | Meaningful Pass Criteria | Commonly Missed Failure |
| --- | --- | --- |
| Single Redis key deleted | Bounded source load, accurate result | Same-key stampede |
| Group of keys evicted | Only affected group sees extra misses, DB unflooded | Fallback scanning whole keyspace |
| Full logical Redis loss | Recovery mode, staged warm, bounded source QPS | Warm-all/retry storm |
| Redis read timeout | Error metric, budgeted fallback or explicit error | Treating timeout as cache miss/ABSENT |
| Redis put OOM | Never returns wrong business result | Infinite SET retries |
| Post-commit Redis evict fails | Retry/reconcile/version safety | Swallowing exception and faking success |
| L1 keeps value, L2 empty | Serve only if version/age/tenant permit | "Still in RAM means safe" |
| L1 v17, request minVersion v18 | Never 200 with v17 | Skipping RYW to boost availability |
| DB replica lag | Wait/route primary/bounded error | Populating cache with stale snapshot |
| Source timeout | Explicit error, never cached ABSENT | Negative poisoning |
| Redis serializer mismatch | Telemetry + quarantine/miss/error | Default fields corrupting DTOs |
| Redis restored from old snapshot | Revalidate/versioned namespace | Resurrecting invalidated values |
| Pub/Sub reconnect | Reconciliation/version checks | Assuming missed messages replay |
| Loader v18 finishes after v19 | Never overwrites current key with v18 | Asserting only that DEL succeeded |
| Parallel warm jobs | Quota/ownership, no duplicate source storms | Every pod running full manifest |
| Warm job sees DB p99 rise | Throttles/pauses per stop criteria | Warming starving live traffic |
| Synchronized key TTLs | Expiry load stays within budget | Creating post-recovery second wave |
| Multi-tenant fallbacks | Never serve cross-tenant values | Dropping tenant from key when degraded |
| Caffeine JVM restart | L1 cold yet honors contract | Assuming shared Redis keeps L1 warm |
| Autoscaling during cache loss | Source budget stays invariant to pod count | Scale-out overloading DB |
| Partial search-group loss | Consistent snapshot/membership per policy | Mixing pages across generations |
| User permissions revoked | Authorization runs on every request | Stale cache granting banned access |
| Negative cache lost | 404 only on source-confirmed absence | DB timeouts treated as 404 |
| Bounded errors under overload | 503/proper error with retry control | Infinite queueing until crash |

### Separating Correctness Passes from Performance Passes

A system returning exact fresh versions while firing 20,000 source loads/s at a 1,500-capacity DB **fails resilience performance**. A system blazingly returning stale v17 for `minVersion=v18` **fails correctness**. Test reports must include **both source QPS/latency and result version/freshness**, never just HTTP status.

## 47. Case Study Exercises with Suggested Answers

### Case A — Redis Wiped Yet L1 Remains Warm

Redis is wiped completely; 20 pods' Caffeine L1s still hit 70%. Should you immediately restart all pods to "reset state"?

**Hint:** No. Restarting wipes the remaining 70% hits and spikes DB source loads. Protect the DB first, keep valid L1s, recover Redis selectively, and only then stage rollouts if needed.

### Case B — Separating Misses from Errors

`GET Redis key K` hits a connection timeout. Code converts the exception to `Optional.empty()` and caches ABSENT. What is wrong?

**Hint:** A timeout does not prove K is missing, much less that the source record is absent. Separate cache errors from source not-found, and apply source-budgeted fallbacks.

### Case C — QPS from 20,000 Requests

20,000 reads/s, 70% L1 hit, 85% conditional L2 hit; one source read per miss. Baseline DB load and load when L2 is empty?

**Hint:** Baseline `20,000×0.30×0.15=900 reads/s`. With L2 at 0: `20,000×0.30=6,000 reads/s`, before retries/coalescing.

### Case D — Local Limiters Are Insufficient

DB sustains 1,500 reads/s; 20 pods each configure a 1,000 reads/s limiter. Is the DB protected?

**Hint:** No. Combined total can reach 20,000 reads/s. Use global budgets or divide caps by max pod counts, plus local fallbacks when coordination fails.

### Case E — Source Concurrency

DB serves 1,000 reads/s averaging 100 ms each. Average in-flight count per Little's Law?

**Hint:** Roughly 100, yet this is not a safe semaphore limit when tail latency rises; benchmark DB/pools/QPS and add buffers.

### Case F — 100,000 Keys Lost Together

Single-flight ensures at most one loader per key per JVM. Does it prevent 100,000 loads hitting the DB?

**Hint:** No. Single-flight only merges same-key calls; cap aggregate distinct-key loads and admission.

### Case G — One Hot Key Evicted

A hot product is evicted from Redis while 12 JVMs lack local copies. What do you inspect besides HTTP 200?

**Hint:** Actual source load counts, local/distributed coalescing behavior, DB QPS, retries, p99, version/tenant correctness, and Redis repopulation.

### Case H — Redis Restored from Old RDB

DB committed v19 and Redis DELed v18. On restart, Redis restores a snapshot containing v18. Can clients treat it as a normal HIT?

**Hint:** Not automatically. Check versions/generations/`hardDeadline` or switch namespaces to prevent resurrecting stale entries.

### Case I — Caffeine `expireAfterAccess`

App B holds product v18 while frequent requests keep extending `expireAfterAccess` idle expiration. Redis was wiped. Is this TTL suitable to guarantee updates within 5 minutes?

**Hint:** No. Hot entries can live indefinitely past desired freshness windows. Use `hardDeadline`/version checks/separate invalidation.

### Case J — `CacheErrorHandler` Swallows Redis Eviction Error

Writer commits v19 yet Redis DEL fails; the handler ignores the exception. What can happen?

**Hint:** JVMs/Redis keep v18, serving stale data. You need durable invalidation retries/reconciliation, version barriers, and error detection; post-commit exceptions also cannot roll back committed DB writes.

### Case K — Negative Cache Lost

Redis negative cache is empty; thousands of requests for absent IDs hit the DB. When the DB times out, should we cache `NOT_FOUND` for 5 minutes?

**Hint:** No. Timeouts do not prove absence. Bound source reads, negative-cache only confirmed absences, and tie TTL/invalidation to INSERTs.

### Case L — Warm Job Running on Every Pod

24 pods are each told to warm 1,000 hot keys concurrently. Drawback?

**Hint:** Can create 24,000 loads for 1,000 keys, fighting over DB pools. Use a coordinator/partitioning/leader/idempotency and cluster-wide quotas.

### Case M — Warming 100% of Keyspace

1 million keys, yet the top 1,000 generate 90% of traffic. When Redis is cold, what should take priority?

**Hint:** Warm the 1,000 hot keys within budget, keeping long tails lazy/bounded. Measure traffic-weighted coverage, not raw warmed key counts.

### Case N — Redis OOM and Retries

Redis rejects SETs under `noeviction`; the app immediately retries 20 times. Helpful?

**Hint:** Usually no; capacity does not grow from retrying, and extra load makes it worse. Cut admission/value sizes, tune maxmemory policies/capacity, and record cache write errors.

### Case O — Version Barriers During Recovery

User PUTs product v19 on App A; cold App B queries a v18 DB replica. Can it return 200 with v18 because "cache was just lost"?

**Hint:** No if the request carries `minVersion=19`. Route to primary/wait boundedly for watermark or return error—never degrade correctness.

### Case P — Pub/Sub Gaps During Redis Failures

B has L1 v18; its subscriber disconnects right when A commits v19. Does reconnecting auto-replay the event?

**Hint:** No. Redis Pub/Sub has no durable replay. You need reconciliation/TTLs/version barriers or end-to-end durable consumer protocols.

### Case Q — Late-Finishing Loader

A reads v18, B commits v19 and DELs Redis, A SETs v18 afterward. Why is testing "DEL succeeded" still insufficient?

**Hint:** v18 gets repopulated. Test publication races and enforce fencing/version-safe CAS/current-generation checks.

### Case R — New Cache Key Schema

Deploy v3 uses a new namespace; Redis still holds all `v2` keys yet the app cannot read them. Is this "Redis data loss" or "logical cold start"?

**Hint:** Logical cold start. Never blindly copy v2 if schemas/rules differ; stage-warm the v3 namespace and clean up controllably.

### Case S — Redis Hit Rate Looks Fine Yet DB Overloads

L1 hit rate is high and Redis hit rate looks fine, yet the DB pool exhausts. Which load sources must be checked?

**Hint:** Background warm jobs, refreshes, retries, source version checks, non-cached endpoints, key fan-out, DB writes, and duplicate loads. Hit rates measure only part of the path.

### Case T — Stale Grace for Access Permissions

Redis is down; L1 holds an `ALLOW` permission v17 while an admin just revoked v18. Should stale allow be served to keep availability?

**Hint:** Usually no for permissions needing strict revocation. Fail closed or check sufficiently fresh sources; never apply generic stale grace to sensitive data.

### Case U — Restarting All Apps While Redis Is Cold

Why can simultaneous autoscaling/rolling restarts raise source QPS even though app instances increased?

**Hint:** New JVMs lack L1 while Redis is also cold; adding web compute/network creates zero DB capacity.

### Case V — Testcontainers Alone Is Insufficient

A JUnit `@SpringBootTest` uses a Redis Testcontainer and 100 threads. Does it prove two-pod L1 isolation?

**Hint:** Not yet. You need two independent Java processes/containers with distinct `cacheInstanceId`s sharing Redis L2/DB.

### Case W — Post-Warm TTL Wave

50,000 keys warmed within one minute, all with an exact 10-minute TTL. What incident can recur?

**Hint:** Synchronized expiry and a second-wave miss storm. Spread valid TTLs with jitter/subtractive refreshes and source budgets.

### Case X — Search Pagination

L2 page 1 misses and loads from a new snapshot; page 2 hits an old copy. Users see duplicates/missing items. What needs checking?

**Hint:** Query membership/snapshot generations, pagination consistency, grouped invalidation, and contract-aligned TTLs.

## 48. Production Checklist: Preparing Before Cache Data Loss

### Business Models and Contracts

- [ ] Identified losable cache data; never mixed with stateful Redis sessions/locks/queues lacking dedicated durability plans.
- [ ] Separated per-JVM Caffeine L1 and shared Redis L2 along actual read-through paths.
- [ ] Authoritative data sources exist with clear version/transaction contracts.
- [ ] Distinguished cache hits, legitimate misses, expirations, evictions, read errors, serializer errors, and negative/empty values.
- [ ] `ABSENT` is cached only after source confirmation, never turning timeouts into not-found.
- [ ] Every route declares consistency/freshness contracts: eventual, RYW, authorization, immutable, or strict transactional.
- [ ] Stale grace and `hardDeadline` are defined per data class rather than permitting staleness everywhere.
- [ ] Recent writers can reliably propagate `committedVersion`/`minVersion` across instances.

### Load Caps and Fallbacks

- [ ] Estimated miss storms from traffic and conditional hit rates; measured actual source loads.
- [ ] **Cluster-wide** source rate/concurrency budgets exist, with safe local caps when coordination fails.
- [ ] Bounded queues/waits/overall request deadlines cover cache and source—no infinite waits.
- [ ] Rate limits, bulkheads, circuit breakers, and retry budgets do not conflict.
- [ ] Warm-up/background refreshes share budgets with live traffic.
- [ ] Critical APIs are prioritized with backpressure/load shedding near source saturation.
- [ ] Redis-failure fallbacks are explicit: valid L1, bounded source, or valid errors—never fabricated data.
- [ ] Caller timeouts/cancellations never break in-flight work still needed by other callers.
- [ ] Local single-flight cleans up errors; distributed coordination uses owners/leases/fencing.
- [ ] Never assumed Spring `sync=true` yields exactly-once computation across Redis Cluster.

### Keys, TTLs, Invalidation, and Persistence

- [ ] Cache keys separate tenant, resource, schema, and source generation/version when needed.
- [ ] Redis `maxmemory`/eviction policies and Caffeine `maximumSize`/Weight fit the workload.
- [ ] Retention TTLs and hard freshness deadlines are never reset on L1/L2 promotion.
- [ ] TTL jitter or staggered refreshes avoid post-warm second waves.
- [ ] Redis restores from RDB/AOF verify source versions/generations before trusting restored entries.
- [ ] Redis failovers, Cluster hash slots, and per-shard metrics are verified if production uses those topologies.
- [ ] After-commit invalidation exists, with durable relays/outboxes when events cannot be lost.
- [ ] Pub/Sub disconnects/reconnects reconcile rather than assuming missed messages replay.
- [ ] Old loaders cannot overwrite newer versions after DEL/invalidation.
- [ ] CAS/version-safe publication is genuinely atomic per topology; never fake CAS via GET then SET.
- [ ] Search/derived-query caches use group/snapshot generations handling INSERT/DELETE membership.
- [ ] Negative caches have dedicated TTL/invalidation and resist random-key cardinality abuse.
- [ ] During rolling deploys, old/new serializers, namespaces, and memory overhead stay controlled.

### Spring, Errors, and Security

- [ ] Spring `CacheManager`/`CacheErrorHandler` tested against real providers, not mocks.
- [ ] `@Cacheable`/`@CacheEvict` avoid self-invocation bypasses via `this`.
- [ ] Cache read, put, evict, and clear failures have **distinct** metrics/policies; never silently swallow evict errors.
- [ ] DB commits and cache invalidations are never mistaken for one atomic distributed transaction.
- [ ] Cache hits/fallbacks enforce authorization at proper boundaries; never use stale permissions to grant access.
- [ ] Degraded paths keep tenant/permission scope; never drop key fields just to save CPU.
- [ ] Never expose raw tokens, PII, cache keys, or high cardinality in public metric labels.
- [ ] Never expose test-only fault endpoints/Redis admin commands in production.

### Recovery Operations and Observability

- [ ] Cache health/miss-spike alerts correlate with source QPS/DB pools/p99 and API errors.
- [ ] Recovery state machines/operational modes have hysteresis against flapping.
- [ ] Hot-key manifests derive from trusted stats rather than depending on lost Redis keyspaces.
- [ ] Warming follows priority/traffic-weighted coverage rather than demanding full keyspaces.
- [ ] Warm jobs enforce `sourceQps`, concurrency, Redis write QPS, bytes, deadlines, and stop conditions.
- [ ] Warm-up workers have ownership/partitioning so pods do not multiply loads.
- [ ] Warm-up yields to live traffic, pausing whenever DB p99/pool pending crosses thresholds.
- [ ] Metrics cover L1/L2 hits, Redis evictions/expirations, load executions, queues/retries/errors, and source version rejects.
- [ ] Runbooks investigate partial vs full data loss, Redis unavailable vs empty, namespace changes, and schema mismatches.
- [ ] Never use `FLUSHALL` or mass-deletes in production as default recovery steps.
- [ ] Practiced dry runs in test environments covering DB budgets and rolling restarts.

### Acceptance Tests

- [ ] Two independent JVMs + test Redis/PostgreSQL with distinct process/cache identities.
- [ ] Lost hot key with 100 concurrent callers stays within source load budgets.
- [ ] Evicted key group does not disrupt unrelated data.
- [ ] Full Redis loss plus App B restart keeps DB within cluster-wide quotas.
- [ ] Redis timeouts/SET OOM/DEL failures classify cleanly without turning into false cache misses/ABSENT.
- [ ] Tested negative caches post-INSERT and query membership post-UPDATE/INSERT/DELETE.
- [ ] Lost publisher events/reconnects and restored old cache data never serve wrong versions.
- [ ] Barrier test of v18 loader finishing after v19 commit never repopulates current key wrongly.
- [ ] RYW `minVersion` holds even when Redis is cold or replicas lag.
- [ ] Warm jobs halt on DB overload and resume idempotently when healthy.
- [ ] Recovery completion checks **both correctness and performance**, not only hit rates or HTTP 200.

## 49. Summary

**Caches can lose part of their keys or be flushed completely** without meaning the authoritative data source was lost. Yet thousands of requests shifting simultaneously from **Caffeine L1 and Redis L2** straight to the DB can turn a minor cache loss into a **cascading outage**, especially when retries/refreshes/autoscaling multiply load. Separate **cache MISS**, **expiration/eviction**, **read errors**, **negative/empty results**, and **data version mismatches** before deciding fallbacks.

Fault tolerance does not mean "on cache miss, just query DB." You need **cluster-wide bounded source load**, local single-flight and distributed coordination where beneficial, bounded queues/deadlines, circuit breakers, and load shedding when sources saturate. After full loss, **warm selectively by hot-key traffic and cost**, using manifests with QPS/concurrency/bytes/deadline budgets, throttling or stopping warms whenever DB p99 degrades. Keep valid L1 entries, yet never use stale caches to bypass tenants, permissions, or read-your-writes.

Every result needs proper **`sourceVersion`/freshness metadata** so old copies never re-mint freshness, invalidated snapshots never resurrect, and v18 loaders never overwrite committed v19. Spring `@Cacheable`, Caffeine, and Redis accelerate read paths, yet correctness also requires verifying **proxies/self-invocation, after-commit invalidation, Pub/Sub gaps, serializer versions, Redis failovers, and source replica lag**.

Finally, **run fault-injection tests across two independent Spring Boot JVMs with isolated Redis/DB**, measuring actual source executions, Caffeine/Redis hits, cache errors, Redis evictions, DB pool waits, p95/p99, and rejected lower versions. **Successful recovery** means the service keeps returning contract-compliant data at sustainable load and latency—not merely when every key is reloaded or Redis answers PONG.
