# Periodically Reviewing Cache Regions That No Longer Deliver Benefit

A cache region typically begins life to solve a concrete problem: slow database queries, expensive downstream APIs, heavily read dashboards, or a hot key triggering thousands of concurrent loads. Six months later, the query is optimized, data moved to a materialized view, feature traffic declined, or Redis incurs extra operational overhead—yet the old cache stays around. Operations teams keep maintaining TTLs, memory quotas, serializers, invalidation logic, and dashboards purely because "the cache was already there."

The opposite mistake is just as common: a cache has a low hit ratio and gets dismissed as useless, even though each hit avoids a multi-second aggregation query or shields a strictly quota-limited downstream API. Deleting it might reclaim a sliver of RAM while unleashing timeouts, origin cost spikes, and SLO breaches. **Therefore, hit rate alone is never enough to decide whether to keep or retire a cache.**

This lesson, **"Periodically Reviewing Cache Regions That No Longer Deliver Benefit,"** belongs to the **Operations** chapter of **DATA_CACHING**. Within the scope of designing caches to reduce latency and origin load while controlling **correctness, freshness, and capacity**, this article develops a periodic review methodology covering cache keys, TTLs, eviction, invalidation, stampede protection, distributed caching, and **Caffeine, Redis, and Spring Cache** implementations. The goal is not deleting as many caches as possible, but **proving whether a cache region still yields marginal value**, picking the right adjustments, and safely retiring unneeded regions without overloading origins or breaking business rules.

## 1. A Cache Region Is a Performance Hypothesis with Maintenance Cost

A *cache region* is a group of entries sharing a functional scope, storage policy, and operational ownership. Examples:

```text
product_card             -> heavily read product DTO
merchant_dashboard       -> per-merchant summary report
negative_product_lookup  -> short-lived NOT_FOUND result cache
exchange_rate_snapshot   -> versioned/sourced reference exchange rate
legacy_customer_search   -> search results for an obsolete feature
```

Every region embodies a hypothesis:

> Keeping a temporary copy of read results saves enough latency, compute, and origin cost to outweigh cache resources, operational burden, and staleness risk.

This hypothesis must be **measured and revisited** whenever traffic, data origins, infrastructure, or business contracts evolve.

A region no longer pays off if keeping it costs more than its marginal benefit **under real workloads and SLOs**, or if it violates safety/correctness requirements that cannot be reasonably mitigated.

## 2. Four Value Groups vs. Four Cost Groups to Compare

| Dimension | Value a Cache Can Create | Cost or Risk |
| --- | --- | --- |
| **Latency** | Cuts response time, especially p95/p99 | Cache network hops, serialization/deserialization, locks/waits |
| **Origin load** | Avoids DB queries, remote calls, heavy computation | Miss/refresh/retry paths add extra work and stampedes |
| **Resilience** | Allows contract-bounded stale responses when origins slow down | Bad fallbacks, broken invalidations, new failure dependencies |
| **Infrastructure cost** | Lowers origin CPU/IO, egress, and paid API quotas | Redis RAM/replicas, Caffeine heap/GC, ops overhead |
| **Correctness** | Can hold versioned snapshots for fast reads | Stale reads, wrong negative caches, stale refills |
| **Security** | Never a primary security goal of caching | Cross-tenant/user leaks, extra copies of sensitive data |
| **Engineering** | Reuses results, simplifies specific read paths | Invalidation, serialization, testing, and rollback code |
| **Operability** | Smooths origin traffic spikes | Extra topologies, metrics, alarms, and incident paths |

Four broad pillars must be evaluated distinctly: **user experience, origin protection, infrastructure cost, and correctness/security risk**. A region can score strongly on one pillar yet fail another; final decisions balance service goals.

## 3. Tighten the Definition of "No Longer Beneficial"

Signals **worth investigating**, not automatic proof to delete:

- Almost zero requests read the region anymore.
- Entries stay cached yet produce very few usable `HIT`s.
- Origin queries were optimized so origin loads are cheap now.
- TTL is far shorter than typical re-read intervals.
- Key cardinality is extreme, leaving nearly every key read-once.
- Oversized payloads drive up GC or memory fragmentation.
- A region shows high hit counts yet mostly stores bad/unused payloads.
- High eviction rates prevent hot entries from surviving long enough.
- Invalidation/write overhead outweighs avoided read savings.
- The region only serves a sunset feature.
- Identical results sit cached across multiple tiers/regions with negligible marginal lift.
- New origin materialized views already meet p99 SLOs without the legacy region.

**A "safe to remove" conclusion is valid only after auditing read paths, origin impact, correctness, recoverability, and controlled experiments.**

## 4. Unused vs. Low-Hit vs. Negative-Marginal-Value Regions

Three distinct cases:

**A. Unused Region**

```text
productLegacyCard:
    0 cache lookups / 30 days
    2 GiB old Redis keys with long TTLs
    0 active callers across tracing/route inventory
```

A clear retirement candidate—still verify **background jobs, infrequent traffic, and uninstrumented consumers**.

**B. Active Yet Low-Hit Region**

```text
merchantCustomReport:
    500 requests / day
    5% usable hit
    Each source load costs 3s and expensive OLAP quota
```

25 hits/day can still matter enormously, especially when origin workloads sit near limits.

**C. High-Hit Region with Zero Marginal Benefit**

```text
productSmallFlag:
    50,000 hits/s
    source lookup already from cheap in-process immutable map
    Redis GET adds network hop and serialization overhead
```

High hit rates never prove a cache helps. Check the **counterfactual**: if you bypass the region, what happens to latency, origins, RAM, and risk?

## 5. Every Region Needs an Owner and a Review Contract

Before measuring, build an inventory:

| Field | Questions |
| --- | --- |
| Region / version | What stable ID, cache name, and key namespace apply? |
| Business owner | Who owns freshness rules and stale-data consequences? |
| Engineering owner | Who maintains loaders, invalidation, and tests? |
| Source of truth | Which PostgreSQL table, HTTP service, or warehouse? |
| Read paths | REST, GraphQL, batch jobs, or scheduled refreshes? |
| Data audience | Public, tenant-wide, user-specific, or permission-scoped? |
| L1/L2 topology | Caffeine, Redis, CDN, ORM, or multi-tier combination? |
| Cache policy | TTL, size/weight limits, admission, stale allowance? |
| Consistency contract | `minRevision`, `maxAge`, invalidation events? |
| SLO | p99, origin QPS, freshness, user availability? |
| Operating cost | Heap, Redis RAM, network, backups/replicas, alerts? |
| Last review | When reviewed, what decision made, when to review next? |

This is an **operational governance artifact**; it does not require inventing an extra global JSON metadata file for this lesson. In real projects, maintain it inside a service catalog or governed registry.

**Missing ownership is a reason to assign responsibility**, not an excuse to blindly delete a cache still shielding production.

## 6. High-Level Periodic Review Workflow

```mermaid
flowchart TD
    S[Review cycle / workload shift] --> I[Inventory & verify active callers]
    I --> M[Measure value: usable hits, latency, avoided work]
    M --> C[Measure cost: memory, network, writes, incidents]
    C --> R[Assess correctness / privacy / resilience]
    R --> D{Sufficient evidence?}
    D -->|No| OBS[Add instrumentation / sample full cycle]
    OBS --> M
    D -->|Yes| OPT{Keep, tune, merge, or retire?}
    OPT -->|Keep| DOC[Lock owner, SLO, and next review date]
    OPT -->|Tune| EXP[Canary TTL, capacity, key, or admission change]
    OPT -->|Retire| BYP[Guarded cache bypass + origin budget]
    EXP --> EVAL[Measure impact vs. control]
    BYP --> EVAL
    EVAL --> G{Guardrails met?}
    G -->|No| RB[Safe rollback]
    G -->|Yes| COMMIT[Roll out, clean lifecycle, monitor post-change]
    COMMIT --> DOC
    RB --> DOC
```

Review notes must capture **metric definitions, observation windows, traffic samples, risks, decisions, and rollback triggers**—never just "hit ratio low — delete."

## 7. Inventory Across Multi-Tier Caches

A request flow may pass through:

```text
Browser / CDN cache
  -> API local Caffeine
  -> shared Redis
  -> Hibernate entity/query cache
  -> PostgreSQL read replica
```

When reviewing a region, understand **where copies truly live**. If Caffeine L1 hits 95%, Redis L2 sees only 5% of traffic. Redis L2 might remain cheap and vital during cold restarts, or cost more than its day-to-day marginal gain.

In particular:

- `@Cacheable(cacheNames="productCard")` targets one specific `CacheManager`.
- Two `CacheManager`s do not automatically form L1/L2.
- Custom multi-level adapters must be measured per tier.
- ORM L2 caches can still cache the same entity even when the app bypasses Spring Cache.
- Request-scoped GraphQL `DataLoader` memoization can reduce observed origin calls.
- HTTP CDNs absorb traffic before it ever reaches the API, meaning API hit metrics do not capture all client requests.

**Never delete a Redis region over low API hit rates without checking its role on rare yet critical paths.**

## 8. Measure Physical Hits, Usable Hits, and Data Age Separately

Presence in Redis does not guarantee usability. Example:

```json
{
  "tenantId": "tenant-A",
  "viewVersion": 4,
  "sourceRevision": 91,
  "asOf": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:00:30Z",
  "payload": {"status":"ACTIVE"}
}
```

When read at `T+45s`, Redis still returns bytes if physical TTL exceeds 45s. Yet the **business usable hit** is false because `hardExpiresAt` passed.

Metrics to track:

- `lookup.hit_physical`: provider found a key.
- `lookup.hit_usable`: payload passed scope, schema, revision, and freshness checks.
- `lookup.invalid_scope`: wrong tenant/audience payload—an incident to investigate.
- `lookup.invalid_revision`: failed `minRevision`.
- `lookup.stale_rejected` and `stale_served_allowed`.
- `lookup.miss`: backend confirmed entry absent.
- `lookup.error`: backend failed or returned invalid states due to infra errors.

**A region with 95% physical hits yet 20% usable hits wastes RAM, read I/O, and deserialization CPU** while still calling the origin.

## 9. Hit Rates Mean Nothing Without the Right Denominator

If `H` is usable hits, `M` is valid misses, `I` is invalid candidates, and `E` is errors:

\[
H_{\text{usable among attempted}}
=\frac{H}{H+M+I+E}
\]

Typical provider hit rate:

\[
H_{\text{provider}}
=\frac{H_{\text{physical}}}
{H_{\text{physical}}+M_{\text{provider}}}
\]

These two formulas diverge whenever invalid candidates or errors occur, or providers count differently.

Example:

```text
Physical HIT=9,000
Physical MISS=1,000
Among HITs: 3,000 failed revision/freshness or schema checks
Redis logical ERROR=500
```

Usable `HIT=6,000`; attempted logical lookups=`10,500` if errors represent additional lookup attempts:

\[
H_{\text{usable}}=6{,}000/10{,}500\approx57{,}14\%
\]

Meanwhile, raw physical hit rate across 10,000 backend hit/miss outcomes reads 90%.

**Evaluate business value via usable hits and avoided origin work**, not Caffeine `hitRate()` or Redis `keyspace_hits` alone.

## 10. Redis Server Metrics Do Not Represent Any Single Region

Redis `INFO stats` exposes `keyspace_hits`, `keyspace_misses`, `evicted_keys`, and more. Yet the Redis server has no idea:

- Whether an entry belongs to `productCard` or `customReport`.
- How many requests Caffeine L1 already absorbed.
- Whether the caller still has permission to view the value.
- Whether the entry meets `minRevision` or hard freshness bounds.
- Whether a hit actually skipped a DB query.
- Whether multiple services share the Redis cluster.

You therefore need **app-level metrics per region and tier**, pairing them with Redis server metrics for CPU, RAM, evictions, fragmentation, connections, and cluster health. Never treat server `keyspace_hits` and app hit counters as identical units.

## 11. "One Cache Hit" Does Not Automatically Save "One DB Query"

A result cache:

```text
Request:
    GET /dashboard
Cache HIT:
    no dashboard aggregate recomputation
    but application still loads permissions, merchant scope, quotas
```

A single hit may avoid 0, 1, or 15 SQL queries depending on architecture. Conversely, fallback loaders might hit a super-cheap DB index or read from an in-memory read model.

To measure **source work avoided**, instrument at the origin boundary:

- SQL query counts, CPU, and IO per query class.
- Real downstream HTTP calls.
- Origin loader leaders vs. coalesced followers.
- Payload bytes and computation time.
- Connection pool wait and p95/p99.
- Any structural difference between hit and miss paths.

Especially after an origin query gets optimized, origin cost drops dramatically even though the cache region stays untouched. **Always review using current origin costs**, not performance figures from a year ago.

## 12. Computing Redis L2 Marginal Value Behind Caffeine L1

Suppose:

```text
API reads = 40,000/s
Caffeine L1 usable hit = 90%
Redis L2 conditional usable hit = 80%
```

Redis receives:

\[
Q_{L2}=40{,}000(1-0{,}90)=4{,}000/s
\]

Redis shields approximately this many origin fallback candidates:

\[
Q_{\text{avoided by L2}}=4{,}000\times0{,}80=3{,}200/s
\]

Removing L2 while keeping L1 in this simplified model sends:

\[
Q_{\text{source,without L2}}\approx4{,}000/s
\]

instead of the usual `800/s`—**3,200 extra physical origin candidates/s**, before factoring coalescing, retries, and skew.

Even with 90% L1 hits fleet-wide, L2 still acts as a massive shield for the origin. **Never dismiss a secondary tier against total API traffic while ignoring its conditional hit denominator.**

## 13. Cache Costs Include Many Overlooked Components

For Redis L2:

- RAM for keys, values, metadata, and allocator fragmentation.
- Replication/HA capacity and failover headroom.
- CPU for commands and serialization.
- Network traffic, TLS, and connection pools.
- Redis Cluster slot skew and rebalancing overhead.
- Monitoring, logging, and snapshots/backups if enabled.
- Managed Redis instance charges and operational support.
- Secrets/ACL/TLS management, rotations, and certificates.
- Incident fallout when Redis becomes unavailable.
- Error handling, retries, backoff, and stampede control.
- Invalidation code, serializer migrations, and regression suites.

For Caffeine L1:

- Java heap and live resident object graphs.
- GC pauses, heap fragmentation, and allocation spikes.
- `maximumWeight` estimates not mapping 1:1 to JVM heap bytes.
- Duplicate copies multiplied across JVM pods.
- Local stale windows and invalidation fan-out complexity.
- Cold restarts and rolling deploy misses.

**Never divide a managed Redis bill by region count** assuming deleting one region shrinks the invoice proportionally. Cloud plans often step by fixed instance tiers; dropping 1 GB saves zero cash if remaining regions require the same cluster size plus headroom.

## 14. Net-Benefit Models Do Not Need Fake Precision

A conceptual model over an observation window:

\[
V_{\text{net}} =
V_{\text{source saved}}+
V_{\text{latency and availability}}-
C_{\text{cache infrastructure}}-
C_{\text{maintenance}}-
C_{\text{risk}}
\]

Terms carry different units; never force every UX or risk factor into contrived dollar numbers without rigorous methodology.

A narrower infra cost model:

\[
C_{\text{saved source}}
= N_{\text{avoided physical source work}}\times
c_{\text{source per unit}}
\]

\[
C_{\text{net infra}}
= C_{\text{source saved}}-
(C_{\text{memory}}+C_{\text{cache CPU/network}})
\]

Caveats:

- `c_source` is **marginal cost**, not total DB spend divided by queries.
- Caches may slash **peak origin provisioning needs** even when steady-state bill deltas look modest.
- Availability and freshness gains belong against explicit SLOs.
- Incident risk carries uncertainty; never fabricate precise dollar figures to force decisions.
- Engineering maintenance burden can dominate and requires explicit assumptions.

**Report ranges and uncertainty** instead of pretending ROI reaches two-decimal accuracy.

## 15. Illustrative Financial Calculation and Its Limits

Suppose a region handles 5 million logical reads/day with a 70% usable hit rate, and each hit genuinely avoids one billed downstream HTTP call priced at **$0.0002/call** per vendor contract.

\[
N_{\text{avoided}}=
5{,}000{,}000\times0{,}70
=3{,}500{,}000 \text{ calls/day}
\]

\[
V_{\text{API calls saved}}=
3{,}500{,}000\times0{,}0002
=700\ \text{USD/day}
\]

If incremental Redis cost is $40/day and ops maintenance estimates $20/day, **illustrative direct net savings** approximate $640/day before latency, error, or incident adjustments.

Yet if the downstream API is unmetered and sits far below capacity, cash savings may near zero—even though avoiding 3.5M calls/day protects peaks. **Never convert proxy unit rates into guaranteed hard cash savings.**

## 16. When Is a Low-Hit Cache Still Highly Valuable?

Example report cache:

```text
Requests/day       = 100
Usable hits        = 5
Source cost/miss   = 30 seconds CPU-heavy aggregation
Cache lookup       = 5 ms
Payload            = 10 KiB
TTL                = 2 hours, correct invalidation
```

Though hit rate is only 5%, five hits avoid roughly 150 seconds of heavy origin computation daily and shield a critical path. Value hinges on origin headroom and p99 deadlines.

Do not reflexively delete low-hit regions when:

- Origin queries are extremely expensive.
- A high-priority client cohort re-reads keys reliably.
- The cache shields rate-limited third-party partners.
- Origin cold starts carry heavy penalties.
- Hits concentrate during **peak hours**, diluted in daily averages.
- Business rules rely on bounded stale fallbacks during origin outages.

**Judge caches by avoided work value, never hit percentages alone.**

## 17. When Is a High-Hit Cache Still Not Worth Keeping?

Another scenario:

```text
In-process config map source lookup: ~0.03 ms
Redis GET + deserialize:             ~2 ms
Cache region hit rate:               99%
Data updated every 5s
Every write needs Redis put/invalidate
```

Calling Redis to cache data already living in an in-process map **adds latency** and network dependencies. Verify end-to-end via controlled benchmarks; numbers above are illustrative.

Similarly, caching a per-user `boolean featureFlag` in Redis while still hitting auth/other backends per request adds keyspace bloat while saving almost zero origin work.

**Never overlook newly optimized origin lookup paths when reviewing legacy regions**: data may now read cheaply via materialization or new indexes.

## 18. Latency Comparisons Must Use p95/p99 Under Identical Conditions

A region shows:

```text
Cache HIT latency      = 3 ms
Cache MISS+source      = 90 ms
Overall request p99    = 160 ms
Without region:
    source read p99    = 20 ms after indexing optimization
```

Comparing metrics across two different eras invalidates claiming "cache beats origin by 90 ms" if the 90 ms miss measurement predates indexing fixes. Measure **contemporaneously** under identical traffic mixes, loads, and origin health.

Compare:

- Per-route/cohort p50/p95/p99 API latency.
- Time inside cache lookup, deserialization, and origin loads.
- Origin pool wait vs. query execution time separately.
- Cache `GET`/`PUT`/invalidation error rates.
- User-visible degradation and freshness violations.
- Tails during origin peaks and cold caches.
- Caffeine GC impact.
- Multi-tenant fairness.

**Stage percentiles do not sum directly into API p99.** Inspect distributed traces across full request paths.

## 19. Observe Full Load Cycles, Not Just Quiet Hours

A one-week observation window can miss:

- End-of-month financial closeouts.
- Black Friday / promotional campaigns.
- End-of-day bulk imports.
- Scheduled reconciliations.
- Post-weekly-deploy cold starts.
- Database backup/maintenance windows.
- Seasonal product catalogs.
- Major product launches.
- Permission-revocation and invalidation waves.

Suppose `legacyMonthlyReport` sees zero traffic 25 days a month yet spikes heavily during the final 5 days. **Never delete based on a quiet 7-day sample.**

Select **windows spanning complete business cycles**, or mark incomplete coverage explicitly. For rare yet critical paths, rely on owners, runbooks, and synthetic validation rather than trailing hit counts alone.

## 20. Regions Under 1% of Traffic Can Still Be Critical Paths

A region seeing 2% of total traffic might serve mandatory ultra-low-latency operations like pre-checkout stock hints or contract price previews. Low traffic share never equates to low impact.

Segment by cohort:

- User journey / business capability.
- Route and operation class.
- Peak vs. off-peak windows.
- Tenant tier/plan (keeping metric cardinality low).
- Freshness and latency SLOs.
- Data origin / downstream dependency.
- Incident failure modes.

When keeping a critical-path cache, **verify strong-consistency paths still validate against origins directly**; caches must never weaken domain invariants.

## 21. Measure Key Reuse Before Tweaking TTLs or Capacity

A key design:

```text
region = merchant_dashboard
key = tenant + merchant + date + arbitrary filters + page
```

If nearly every filter permutation is unique, caches fill with one-hit entries.

Measure:

- Distinct keys per window (using approximations if needed).
- Requests-per-key distribution/histograms.
- One-hit wonders: entries evicted/expired before any second hit.
- Retention lifetime.
- Payload size distribution.
- Caffeine/Redis admission and eviction rates.
- Keys generated per incoming request.
- Cacheable vs. uncacheable traffic splits.
- Filter canonicalization: do logically identical queries mint separate keys?

**Never place raw keys, users, or tenant IDs in Prometheus labels.** Use sampled fingerprints, aggregates, and privacy controls.

## 22. Overly Short TTLs Can Make Regions Look "Worthless"

If each key gets queried once every 20 seconds while TTL sits at 5 seconds, hits stay near zero—every cached entry expires just before the next read.

Options:

1. Lengthen TTL **if freshness contracts permit**.
2. Adopt deadline-bounded refresh-ahead / stale-while-revalidate.
3. Replace with materialized views/caches for slow-changing datasets.
4. Cache only hot keys.
5. Retire caching if the origin is cheap enough.
6. Vary TTLs per sub-domain semantics.

Never bump TTL from 5s to 2h just to make hit charts green when `maxAge=30s`. **Physical TTL never authorizes violating hard freshness contracts.**

## 23. Negative Caching: Different Economics from Positive Caching

Caching origin-confirmed `NOT_FOUND` results can:

- Shield origins against repeated lookups for non-existent IDs.
- Dampen enumeration spikes and polling loops.
- Reduce DB queries under brief negative TTLs.

Risks:

- Newly created records stay hidden until negative entries invalidate.
- User `U1`'s `FORBIDDEN` leaks as cached `NOT_FOUND` for `U2`.
- Redis timeouts or DB errors masquerade as domain `NOT_FOUND`.
- Missing tenant scope in keys.
- Excessively long negative TTLs hide fresh data.
- Failing to distinguish empty lists/zero counts from misses.

Track explicitly:

```text
negative_hits_verified
negative_source_rechecks
false_negative_window
negative_cache_scope_failures
source_queries_avoided
```

A low-hit negative region blocking expensive missing lookups can still pay off. Conversely, high negative hits caused by reusing one stale 404 across users is a **correctness failure**, not a win.

## 24. High-Churn Invalidations Cost More Than Read Charts Show

A `merchant_dashboard` cache may depend on:

```text
OrderCreated
OrderPaid
OrderRefunded
OrderCancelled
MerchantTransferred
TenantPermissionChanged
ExchangeRateUpdated
```

Write paths must execute:

- Multi-key writes/evictions along dependency graphs.
- CDC/outbox event publication.
- Invalidation retries during Redis blips.
- Monotonic version enforcement.
- Missed-event reconciliation.
- Multi-JVM L1 invalidation fan-out.
- Commit-to-visible lag tracking.
- Backward-compatible serializer maintenance.

**If each origin write invalidates thousands of entries while the region saves only a handful of reads**, consistency and maintenance taxes outweigh read gains. Evaluate materialized aggregates, bucketed caching, or dropping query-level caches.

## 25. Freshness and Correctness Gate Every Economic Decision

Never "keep a cache because it's cheap" if it exhibits:

- Cross-tenant or cross-user leaks.
- Serving data past revoked permissions under strict SLOs.
- Breaching hard freshness deadlines.
- Resurrecting stale revisions after invalidation.
- Synthesizing fake 404s or zeros on origin errors.
- Retaining unnecessary tokens/secrets.
- Treating best-effort Redis as durable state for payments/orders/inventory.
- Lacking verifiable origin authority and recovery procedures.

During security incidents, **disable unsafe cache paths immediately** while keeping origins protected via admission/bulkheads. Cost savings never justify permission bugs.

## 26. Caffeine: Start with `recordStats()`, Don't Stop There

Native Caffeine cache:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;

Cache<String, ProductCard> cache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(java.time.Duration.ofSeconds(30))
    .recordStats()
    .build();
```

Built-in stats track:

- Hit count, miss count, `hitRate`.
- Eviction counts/weights per API/version.
- Load success/failure/timings when loaders run through Caffeine.
- `estimatedSize()` when queried.

Limitations:

- Covers only **one cache instance per JVM**.
- `estimatedSize()` does not report heap bytes.
- Provider hits know nothing about tenants, scopes, revisions, or freshness.
- Manual `get` + origin load + `put` bypasses native loader stats.
- Rolling restarts wipe counters repeatedly.
- Leader/follower coalescing and physical retries require separate instrumentation.
- Mutable values drift out of sync with initial weights.

**Never base final region evaluations on `cache.stats().hitRate()` alone.**

## 27. Evaluate Caffeine L1 Costs Multiplied Across All Replicas

Suppose:

```text
50 app JVMs
Local cache productCard max logical weight = 40 MiB/JVM
Observed actual JVM cache footprint around 70 MiB/JVM
```

Estimated fleet footprint:

\[
50\times70=3{,}500\ \text{MiB}
\approx3{,}42\ \text{GiB}
\]

Compare against:

- Reduced Redis requests and origin reads.
- GC p99 and heap headroom.
- Autoscaling peak pod counts.
- Local invalidation consistency.
- Startup warm-up bursts.
- Container `OOMKill` exposure.
- Tail SLOs on pods seeing skewed hot keys.

If shrinking L1 from 40 MiB to 10 MiB saves GC/heap dramatically while lowering hit rate by only 0.2%, tuning wins—provided you measure **resulting Redis and DB QPS deltas**, not JVM hit rates alone.

## 28. Redis L2 Can Still Earn Its Keep Behind a High-Hit L1

A 98% L1 hit ratio does not make L2 redundant automatically when:

- Rolling restarts wipe L1 cold across pods.
- Requests hit newly scaled pods.
- Memory-tight pods keep L1 small.
- Multiple JVMs share overlapping hot keys.
- Origin DB ceilings are tight.
- Origin outages require contract-bounded stale L2 fallbacks.

Shared Redis L2 pools cross-pod hits and dampens stampedes. Evaluate across **both steady state and fault/restart scenarios**—dropping L2 may leave steady p50 intact while wrecking p99 during deploys.

## 29. Removing a Redis Region Does Not Always Lower Cloud Bills

Consider a managed Redis Cluster:

```text
6 master nodes × fixed instance size
Region A uses about 2 GiB
Region B uses about 0.5 GiB
Region C uses about 0.2 GiB
```

Retiring B while A still requires 6 primaries keeps **monthly bills unchanged**. Even so, retiring B still gains:

- Extra RAM headroom.
- Fewer eviction collisions harming A.
- Lower replication/network traffic.
- Faster failovers and recoveries.
- Delayed tier upgrades during future growth.

Distinguish **marginal cash savings**, **resource headroom**, and **operational simplification**. Verify real billing/placement tiers with infra owners rather than multiplying `bytes × unit price`.

## 30. Minimum Region Review Scorecard

| Scorecard Field | Information to Capture |
| --- | --- |
| Review window | Start/end dates; confirms full business cycle covered |
| Ownership | Business + engineering + operations owners |
| Active traffic | Logical requests/s, peak and monthly totals |
| Valid hits | Usable `HIT`s, negative `HIT`s, permitted stale serves |
| Avoided work | DB/HTTP calls and compute avoided |
| Origin pressure | Peak physical QPS/in-flight, p99, quotas |
| Cache costs | Caffeine heap/GC; Redis bytes/CPU/commands |
| Failure overhead | Cache errors, retries, refreshes, invalidations |
| Correctness | `minRevision`, hard deadlines, stale violations |
| Security | Tenant/policy checks, PII/credential audits |
| Alternatives | Query tuning, admission rules, materialization |
| Experiment | Control vs. treatment and safety caps |
| Decision | `KEEP` / `TUNE` / `MERGE` / `RETIRE` / `OBSERVE` |
| Follow-up | Owner, deadline, rollback, next review date |

**Write "insufficient data" whenever telemetry or full cycles are missing** rather than filling zeros into unknown cells.

## 31. Example Scorecard Across Three Diverse Regions

| Region | Usable Hit | Origin Load Avoided | Resources | Top Risk | Suggestion |
| --- | ---: | --- | --- | --- | --- |
| `ProductCard` | 94% | Many origin reads/s | Moderate Caffeine + Redis | Invalidation needs versioning | Keep; shrink payload size |
| `CustomReport` | 8% | Few calls, 6s each | Heavy payload / high GC | Filter cardinality bloat | Test materialized buckets / bypass |
| `LegacySearchV1` | Near 0 over 90d | Unproven | Legacy Redis keyspace | Unclear callers | Verify callers and trial retire |

Values are **illustrative examples**, not universal verdicts. For `CustomReport`, check whether hits align with origin peaks; for `LegacySearchV1`, audit monthly batch jobs and legacy dashboards before deleting.

## 32. Define "Unused" Carefully Before Claiming Zero Callers

A region logging zero `@Cacheable` calls may still be accessed through:

- Native Caffeine APIs.
- Direct `RedisTemplate` calls.
- Background jobs.
- GraphQL resolvers.
- Scheduled refreshers.
- Batch imports/reconciliations.
- Legacy mobile app versions.
- Rare end-of-quarter endpoints.
- Other services sharing the Redis prefix.

Before declaring a region unused:

1. Inventory callers across code/ownership registries within **authorized service scopes**.
2. Enable per-region adapter telemetry.
3. Observe through full business cycles.
4. Confirm planned future use with business owners.
5. Check origin fallback capacity once the region disappears.
6. Tag `RETIRE_CANDIDATE` before purging any keys.

**Zero metrics can simply mean missing instrumentation**, not zero callers.

## 33. Decision Framework: KEEP, TUNE, MERGE, RETIRE, or OBSERVE

Five clear decisions:

| Decision | When Appropriate | Actions |
| --- | --- | --- |
| **KEEP** | Proven avoided origin work, SLO/origin protection, bounded risk | Keep policies and schedule next review |
| **TUNE** | Valuable, yet suboptimal TTL, capacity, key, or admission rules | Canary one policy adjustment |
| **MERGE** | Multiple regions cache identical views unnecessarily | Consolidate keys/serializers/invalidation via migration |
| **RETIRE** | Zero lasting benefit; origins meet SLOs with ample headroom | Guarded bypass → remove code/config → clean keys |
| **OBSERVE** | Insufficient data or incomplete business cycle | Add instrumentation and set review deadline |

Warning: **MERGE never means collapsing user-specific data into a tenant-wide key.** Merge only when representations legitimately share authorization, tenant, view, and consistency contracts.

### Key Decision Principle

If a region enforces an invariant or shields origins during rare yet critical peaks, never retire it solely over low averages. Conversely, if a region serves cross-scope data, **disable it immediately** without waiting for quarterly review scores.

## 34. Weighted Scorecards Are Discussion Aids, Not Mathematical Proofs

Teams may score regions (`0..5`):

```text
- Source work avoided          0..5
- User latency/SLO value       0..5
- Resilience protection        0..5
- Infrastructure cost penalty  0..5
- Maintenance complexity       0..5
- Correctness/security risk    0..5
```

Apply domain weights carefully:

- No weighted score may ever override a **blocking security defect**.
- Different reviewers score differently; record assumptions.
- Base final actions on **before/after empirical tests**, never raw rubric points.
- Never compare regions across mismatched journeys/SLOs mechanically.
- Financial cost and security risk measure differently; avoid false precision.
- Use `low benefit / high risk` buckets simply to prioritize audits first.

**Scorecards prioritize reviews; live experiments prove retirement safety.**

## 35. Never Delete Regions Directly: Build Guarded Bypass Paths

A safe retirement workflow:

```mermaid
flowchart TD
    INVENTORY[Region candidate] --> PRE[Preflight origin budget / correctness]
    PRE --> FLAG[Feature flag: cached vs bypass]
    FLAG --> CANARY[1% low-risk traffic with bounded origin load]
    CANARY --> CHECK{SLO + origin + correctness pass?}
    CHECK -->|No| ROLLBACK[Restore cached path]
    CHECK -->|Yes| RAMP[5% -> 10% -> 25% -> 50%]
    RAMP --> CHECK2{Pass at each ramp?}
    CHECK2 -->|No| ROLLBACK
    CHECK2 -->|Yes| FULL[100% bypass under monitoring]
    FULL --> GRACE[Observation window / noncache dependencies]
    GRACE --> CODE[Remove code/config/metrics carefully]
    CODE --> TTL[Let Redis keys expire or scoped cleanup]
```

Percentage steps are examples scaled to origin headroom. Start at **0.1% or synthetic traffic** when misses are expensive, and never run live bypass tests if origins lack headroom.

### Why Require a Kill Switch?

When origin QPS surges, teams can flip traffic back to caching without waiting on redeployments. Feature flags require:

- Explicit owners and change permissions.
- Audit trails and config revisions.
- Safe defaults when flag services go unreachable.
- Timeouts/TTLs bounding experiments.
- Consistent cohort routing (avoiding untraceable request-by-request drift).
- Origin rate limiters guarding against unbounded load.
- Independent monitoring guardrails.

## 36. Spring `@Cacheable(condition=...)` Supports Bypass Trials Without Protecting Origins

Conditional caching pattern:

```java
@Cacheable(
    cacheNames = "productCard",
    cacheManager = "localCacheManager",
    key = "#p0.tenantId() + ':' + #p0.productId()",
    condition = "@regionPolicy.cacheEnabled('productCard')"
)
public ProductCard load(ProductKey query) {
    return sourceRepository.loadProduct(
        query.tenantId(), query.productId());
}
```

When `condition` evaluates false, calls execute the loader directly without caching for that invocation. **If all traffic flows here, disabling caching multiplies origin load immediately.** `@Cacheable(condition=...)` supplies neither bulkheads/rate limits nor single-query guarantees.

Remember:

- Calls must go through the Spring proxy; self-invocation bypasses advice.
- Bind and test SpEL beans (`regionPolicy`) and key expressions carefully.
- Run authorization prior to cached lookups rather than inside skippable method bodies.
- Encode full tenant/resource/representation scope in keys.
- `unless` runs post-method execution unlike `condition`; never use `unless` as an origin-bypass switch.
- Avoid reading raw environment variables per call without consistency/rollback controls.

**Bypass paths demand dedicated origin admission guards**, not just an annotation flag.

## 37. Design Facades Separating Cached/Bypass Paths with Origin Limiters

Clear architecture:

```text
ProductServiceFacade
    -> authorize principal/tenant/product
    -> choose treatment (cached or bypass) under signed config
    -> if cached: CachedProductReader (Spring Cache/Caffeine/Redis)
    -> if bypass: BoundedProductLoader
    -> both paths enforce source tenant predicates
    -> both paths produce same domain outcome
```

Illustrative pseudocode:

```java
final class ProductServiceFacade {
    private final ProductAccessPolicy policy;
    private final CachedProductReader cached;
    private final BoundedProductLoader boundedSource;
    private final RegionExperiment experiment;

    ProductCard get(UserPrincipal principal, ProductKey query) {
        policy.assertCanRead(principal, query);

        if (experiment.isBypassCohort(
                "product_card", principal, query)) {
            return boundedSource.load(
                query, "region_retire_canary");
        }

        return cached.read(query);
    }
}
```

Interfaces/classes must be implemented cleanly in app code; pseudocode omits full imports/DI. **Cohort selection** never grants permissions; authorization runs uniformly and origins always enforce tenant predicates.

### What Should `BoundedProductLoader` Enforce?

- Remaining request deadline checks.
- Concurrent physical origin caps and QPS limits (service/cluster-wide).
- Distinct states: `FOUND`, `NOT_FOUND`, `TIMEOUT`, `REJECTED`.
- Never converting Redis timeouts into business `NOT_FOUND`.
- Idempotent bounded retries if appropriate, avoiding nested retry storms.
- Single-flight coalescing when duplicate keys surge.
- Logging/metrics tracking origin attempts by reason and cohort.
- Preventing giant report/query payloads from lingering in RAM.

## 38. Never Turn Live Production Origins into Unbounded Labs

Testing L2 removal can throw thousands of QPS at PostgreSQL. Before testing:

1. Measure current physical DB attempts.
2. Measure safe pool saturation and concurrency limits.
3. Verify headroom **at peak hours**.
4. Project delta load per canary traffic slice.
5. Cap both treatment traffic ratios and origin permits.
6. Prepare alerts and manual/auto abort runbooks.
7. Secure origin-owner approval for the test.
8. Plan mitigations if an unrelated cache outage overlaps the test.
9. Guarantee payment/stock invariants remain unaffected.
10. Validate in staging/controlled replay first wherever possible.

**Goals to "save Redis spend" must never gamble database availability.**

## 39. Formula Estimating Origin Load Increase When Disabling a Region

Given `R` eligible requests/s, usable hit rate `h`, and average `q` physical origin calls saved per usable hit (ignoring downstream tier reuse):

\[
\Delta Q_{\text{source}}
\approx R\times h\times q
\]

Example:

```text
R = 4,000 eligible lookups/s
h = 0.40 usable hit
q = 1 DB query per avoided load (assumed)
```

\[
\Delta Q\approx4{,}000\times0{,}40=1{,}600\text{ queries/s}
\]

This is a **first-order estimate**. Under live bypass, single-flight, batching, ORM caching, TTLs, backpressure, and retry behavior shift actual physical calls. Confirm empirically via canary rather than math alone.

### At 1% Canary

Estimated average increase:

\[
\Delta Q_{1\%}\approx1{,}600\times0{,}01=16/s
\]

If the origin already runs near limits, +16/s still matters. If the 1% slice hits hot keys or expensive tenants disproportionately, simple averaging fails—use stratified sampling and live telemetry.

## 40. Causal Experiments: Naive Before/After Checks Mislead

Weak reasoning:

```text
October: cache enabled, DB CPU 80%
November: cache disabled, DB CPU 50%
=> removing cache reduced DB CPU?
```

Invalid—November might have seen lower traffic, a new DB index, upgraded hardware, or shifted routes.

Ensure fair comparison:

- Run control (cached) and treatment (bypass) **concurrently** whenever feasible.
- Match app and query versions.
- Balance request types, tenant classes, and payload sizes.
- Track cache, server, and DB health throughout.
- Ensure neither cohort lands disproportionately on degraded pods or hot shards.
- Track API p99 alongside origin QPS/concurrency.
- Account for cross-cohort **interference** on shared DB/Redis resources.
- Evaluate peaks and uncertainty rather than means alone.

**Canaries generate causal evidence of one change**, avoiding confounding multiple shifting variables across charts.

## 41. Holdout Cohorts: Stable Assignment Without Leaking Data

Approach:

```text
Use server-controlled experiment flag
BYPASS = hash(stable authorized principal/tenant cohort id + experiment salt)
         falls within approved treatment allocation
```

Guidelines:

- Hashing selects cohorts only—**never bypasses authorization**.
- Never expose raw tenant IDs in metric labels.
- Under skewed tenant sizes, per-request randomization creates duplicates and confounds warm-up; stratify by cohort appropriately.
- Keep cohort assignment stable across time for latency comparisons.
- Check user consistency if one user spans cached vs. bypass paths carrying distinct freshness behavior.
- Never log secret experiment salts if anti-gaming requires secrecy.
- Exclude strong-consistency checkout/inventory flows unless explicitly approved.

When treatment slows a shared DB, **control degrades too (interference)**—measure aggregate system effects rather than treating cohorts as isolated worlds.

## 42. Pick Observation Windows Long Enough to Eliminate Bias

A 2-minute test only observes:

- Warm Caffeine L1s.
- Warm Redis L2s.
- Hot DB buffer/page caches.
- Zero refresh/invalidation bursts.
- Zero scheduled reporting runs.

Cover:

1. Warm-up and steady state.
2. Peak and off-peak hours.
3. Relevant full TTL cycles.
4. Hot, warm, and cold key mixes.
5. At least one rolling pod restart in staging where applicable.
6. Live writes and invalidations.
7. Safe origin slow/error drills.
8. Full query/payload size distributions.
9. Tenant scoping and security regressions.
10. Adequate sample sizes and statistical confidence thresholds.

**Test durations follow workload dynamics**, not a rigid "standard" day count applied blindly everywhere.

## 43. Never Decide Retirement Using Hit Rate Alone

Compare **control vs. treatment** across:

| Metric | Why Needed |
| --- | --- |
| Eligible request QPS | Denominator and traffic mix |
| Cache usable hits | Reads genuinely avoiding origins |
| Physical origin attempts | Separates logical calls from real DB hits |
| Origin CPU/IO/pool wait | Measures origin strain |
| API p95/p99 | User latency impact |
| User-visible 5xx / degraded responses | Availability impact |
| Freshness / `minRevision` breaches | Read-your-writes and freshness |
| Cache errors / retries | Cache infra quality |
| L1 heap / GC | Caffeine cost |
| Redis bytes / CPU / evictions | L2 cost |
| Invalidation lag / backlog | Consistency tax |
| Scope / authz errors | Security safety |
| Cost estimate confidence | Verifies claimed savings |
| Rollback duration | Recovery speed on failure |

**If treatment slashes Redis calls while pushing DB p99 from 100 ms to 900 ms**, the region earns its keep despite Redis spend.

## 44. Micrometer: Region-Level Review Instrumentation

Instrument adapters explicitly without relying solely on provider defaults:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Timer;

import java.time.Duration;
import java.util.Set;

final class RegionReviewMetrics {
    private static final Set<String> OUTCOMES =
        Set.of("hit_usable", "miss", "invalid", "error");

    private final MeterRegistry registry;

    RegionReviewMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    void lookup(String region, String tier, String outcome) {
        String safe = OUTCOMES.contains(outcome)
            ? outcome : "error";

        Counter.builder("app.cache.region.lookup")
            .tag("region", region)
            .tag("tier", tier)
            .tag("outcome", safe)
            .register(registry)
            .increment();
    }

    void sourceAttempt(String region, String reason) {
        Counter.builder("app.source.attempt")
            .tag("region", region)
            .tag("reason", reason)
            .register(registry)
            .increment();
    }

    void latency(String region, String path, Duration elapsed) {
        Timer.builder("app.cache.path.duration")
            .tag("region", region)
            .tag("path", path)
            .register(registry)
            .record(elapsed);
    }
}
```

**Educational skeleton only.** In real systems:

- Allowlist `region`, `tier`, `reason`, and `path` to bound cardinality.
- Pick histogram buckets matching SLOs.
- Count each logical cache lookup **once** without double-counting retries.
- Separate origin attempts started vs. completed/failed and physical calls.
- Never embed raw keys, users, tenants, or exception strings in labels.
- Verify real Prometheus series names against your Micrometer registry/exporter version.
- Never treat metrics as accurate unless bypass paths are instrumented symmetrically.

## 45. PromQL: Measure Traffic and Usable Hits per Region

Assuming Micrometer exports:

```text
app_cache_region_lookup_total{
    region="product_card",
    tier="l2",
    outcome="hit_usable|miss|invalid|error"
}
```

Region lookup rate/s:

```promql
sum by (region, tier) (
  rate(app_cache_region_lookup_total[5m])
)
```

Usable hit ratio across **all classified logical lookups**:

```promql
sum by (region, tier) (
  rate(app_cache_region_lookup_total{
    outcome="hit_usable"
  }[5m])
)
/
clamp_min(
  sum by (region, tier) (
    rate(app_cache_region_lookup_total[5m])
  ),
  1e-9
)
```

Assumes exactly one final outcome per lookup. When traffic drops to zero, tiny denominators yield zero or gaps; enforce **minimum-traffic checks** so missing traffic never gets labeled "useless region."

## 46. PromQL: Measure Origin Work Driven by Misses/Bypasses

Example:

```text
app_source_attempt_total{
    region="product_card",
    reason="cache_miss|cache_error|retire_canary|refresh|other"
}
```

Origin QPS by reason:

```promql
sum by (region, reason) (
  rate(app_source_attempt_total[5m])
)
```

Comparing cached control vs. bypass treatment requires dedicated cohort labels at the **API/loader boundary**, not solely `reason=retire_canary` if origins serve other workloads.

**"Saved work" cannot simply equal hit count** unless hits genuinely replace origin work. For costly queries, attach measured cost weights per query class and sample distributed traces.

## 47. PromQL: Memory, Evictions, and Invalidation Costs

Assuming Redis exporters publish matching series:

```promql
sum by (instance) (
  rate(redis_evicted_keys_total[5m])
)
```

```promql
redis_memory_used_bytes
```

Caffeine metric names vary by registry; verify exact tags and `CacheManager` bindings for `cache_size` and `cache_evictions_total`.

Never blame shared Redis `evicted_keys` totals on one region blindly. Even when estimating per-prefix RAM, avoid running `KEYS *` on live production Redis.

### Invalidation Overhead

Track:

- `cache_invalidation_event_total`.
- `cache_invalidation_attempt_total` and failures.
- `cache_invalidation_pending`.
- `commit_to_visible_lag_seconds`.
- `stale_write_rejected_total`.
- Origin write latency with vs. without invalidation.

If a low-read region fires thousands of invalidations per origin write, **write amplification** can outweigh read benefits.

## 48. Trace One `HIT` Request vs. One Bypass Request

Example:

```text
Cached path:
HTTP GET /products/{id}              10ms
  authorization                      2ms
  Caffeine get                        0.3ms HIT
  response projection                 2ms
  other overhead                      ...

Bypass path:
HTTP GET /products/{id}              35ms
  authorization                      2ms
  source bulkhead wait                2ms
  PostgreSQL read                    20ms
  response projection                 2ms
  other overhead                      ...
```

Durations are illustrative; overlapping spans and overhead prevent strict arithmetic sums.

Attach low-cardinality trace attributes:

```text
cache.region = product_card
cache.tier = l1
cache.outcome = hit_usable
cache.experiment = control
source.reason = retire_canary
config.revision = stable-revision
```

These illustrate a **custom schema**, not universal OTel defaults. Omit raw keys, PII, and tenant/user IDs unless explicitly governed by privacy rules.

## 49. L2 Retirement Must Evaluate Cold Restarts and Outages

Disabling L2 during steady state may pass SLOs easily. Yet when 20 pods restart and drop Caffeine L1, Redis L2 acts as the lone buffer protecting origins:

```text
Steady:
    L1 usable hit = 97%
    L2 conditional hit = 90%

Rolling deployment:
    L1 usable hit may drop temporarily to 30%
    L2 conditional hit can remain high
```

Deleting L2 unleashes huge origin surges during deployments despite tiny steady-state deltas.

Mandatory scenarios prior to L2 retirement:

- Single-pod cold restart.
- Multi-pod rolling deployment.
- Pod autoscaling bursts.
- Downstream latency spikes.
- Diurnal hot-set rotation.
- Multi-JVM cold hot-key misses.
- DB maintenance / replica failover.

**Caches often justify their cost far more in tail incidents than steady-state throughput.**

## 50. Retiring Caffeine L1 While Keeping Redis L2

Expected impacts:

- Requests previously hitting local L1 now issue Redis `GET`s.
- Redis network QPS and tail latency climb.
- Redis connection pools may saturate.
- Caffeine heap and GC pressure drop; JVM footprint shrinks.
- Conditional Redis L2 hit ratios shift due to larger denominators.
- Multi-JVM consistency often simplifies by removing stale L1 windows.
- Origin load stays modest while Redis holds up, yet spikes harder if Redis drops.

Validate empirically:

\[
\Delta Q_{\text{Redis}}\approx
Q_{\text{former L1 usable hits}}
\]

under the simple assumption every former L1 hit becomes one Redis lookup. Measure actual Redis commands too, accounting for retries and code-path shifts.

**Lower JVM heap never justifies dropping L1** if Redis RTT/p99 or network spend spikes unsafely.

## 51. Retiring Redis L2 While Keeping Caffeine L1

Expected impacts:

- Redis RAM, CPU, and network drop.
- L1 cold misses fall directly onto origins or remaining tiers.
- Cross-JVM reuse disappears.
- Origin QPS, connection pools, and CPU climb.
- Single-JVM Caffeine single-flight **no longer** protects fleet-wide across pods.
- Origin failovers and cold deploys suffer sharper bursts.
- Invalidation pipelines may simplify, provided L1 local invalidations still fire reliably.
- Missing revocation/update events still expose stale L1 risk.

**L2 retirement gates** must test origin headroom under fault and restart bursts—not steady-state origin QPS alone.

## 52. Reviewing Full Cache Removal (Both Tiers)

Before removing caching completely, confirm:

- DB queries / origin HTTP endpoints meet throughput and latency budgets.
- Origin bulkheads and rate limiters remain active.
- Enumeration/polling protection isn't lost with negative caching.
- Upstream API rate quotas won't exhaust.
- Removing caching doesn't expose hidden N+1 queries.
- Read replicas or materialized views satisfy freshness contracts.
- Authorization and tenant predicates enforce strictly at origins.
- End-to-end request deadlines still pass.
- Autoscale and peak origin surges fit inside reserve capacity.
- Retry storms and incidents cannot overwhelm unprotected origins.
- Real cost savings materialize via smaller instance tiers/fewer pods.

**Retiring a cache region after genuine origin optimization is a win**, valid only once guarded canaries confirm safety.

## 53. Never Confuse a Result Cache with Critical State Stores

A Redis instance may hold:

```text
product_result_cache
permission_generation
idempotency_dedup_marker
distributed_lock_lease
session_state
```

Many keys are not best-effort result caches. If a "low-hit region" happens to be `idempotency_dedup_marker`, removing it causes duplicate delivery side effects regardless of tiny hit counts.

Classify explicitly:

| Class | Retirement Criteria |
| --- | --- |
| Best-effort cache-aside | Authoritative origin + bounded fallback |
| Authorization decision cache | Revocation/fail-closed guarantees + security review |
| Lock / lease | Coordination semantics, fencing, failure modes |
| Dedup / idempotency marker | Replay windows + durable identity/outcomes |
| Session state | Authentication/session contracts |
| Materialized projection | Rebuild pipelines, watermarks, durable origin |
| Rate-limit counter | Security/abuse enforcement rules |
| Ordinary KV source of truth | Never treat as evictable cache |

**Never score arbitrary Redis keys via "hit rate vs. RAM."** Data classification dictates safety conditions.

## 54. When a Cache Region Duplicates a Materialized View

Legacy design:

```text
merchantDashboard Redis:
    cache SQL SUM/COUNT over orders
    TTL=10s
    invalidation on many order events
```

Modern architecture:

```text
merchantMetricsDaily PostgreSQL projection:
    incremental aggregate by tenant/merchant/day
    CDC watermark
    indexed read, p99=15ms
```

Replacing the Redis cache with direct projection reads works when:

- Projection completeness and freshness meet contracts.
- Indexed origin query cost stays low.
- Origins sustain peak QPS easily.
- CDC consumers keep projections reliably current.
- Watermark lag never surfaces bad totals.
- Tenant authorization stays enforced on the projection path.
- Bypassing doesn't downgrade from 10s stale cache to 5-minute stale projections.

Sometimes keeping a **tiny Caffeine L1 in front of the projection** outperforms heavy-invalidation Redis L2—confirm via A/B testing.

## 55. Merging Regions to Eliminate Duplicate Storage and Invalidation

Two regions:

```text
productCardSummary: key tenant+product, TTL 30s
productListCard:    key tenant+product, TTL 30s
```

If both share the **exact DTO, visibility, and origin revision**, merging cuts duplicates. Watch out for subtleties:

- Summary views might hide purchase prices present in list views.
- User permissions may differ.
- Locale, currency, or schema versions may differ.
- One region refreshes more aggressively.
- Invalidation dependency graphs diverge.
- Cache hits from one role must never serve another role erroneously.
- API projection shapes may carry distinct response semantics.

**Merge only after proving payload and permission equivalence**, or cache clean tenant entities inside a protected boundary and project/filter per authorized caller.

## 56. Tuning TTL Often Beats Deleting an Entire Region

When misses spike because entries expire too fast:

```text
Requests/key every 15s
Current physical TTL 5s
Business maxAge 60s
Invalidation reliable
```

Raising TTL to 20s **may** unlock healthy reuse, provided you test:

- Real freshness and `hardExpiresAt`.
- Post-commit invalidation coverage.
- Redis residency and eviction impact.
- Negative-cache creation rules.
- Jitter and soft refreshes.
- Legacy payload compatibility on rollback.
- Origin QPS and p99.

If boosting hit ratios keeps stale prices or permissions alive past policy limits, **reject the change**. Freshness and security are non-negotiable guardrails for sensitive data.

## 57. Fix Key Cardinality Before Declaring Caching Useless

Key example:

```text
t:tenant-A:merchant:17:
filters=sort-by-created&page=0&limit=20&
locale=vi-VN&currency=VND&role=viewer
```

Cardinality explodes when:

- Identical filters appear in varying parameter orders.
- Explicit vs. implicit default filters diverge.
- Unicode normalization or casing drifts across IDs.
- Unneeded millisecond timestamps sneak into keys.
- Deep pagination/sorts multiply rarely reused variants.
- Role scopes are either over-granular or under-scoped.
- Prefixes/schema versions churn constantly.

Fixes:

- Canonical, strongly typed query identities.
- Normalize parameters strictly where semantics stay identical.
- Cache pre-aggregated/materialized buckets instead of arbitrary filter permutations.
- Gate cache admission on reuse signals.
- Trim payload fields to essential projections.
- Keep tenant/permission scoping intact when consolidating keys.

**Never strip tenant/user dimensions from keys just to raise hit rates.** That opens direct cross-tenant data leaks.

## 58. Tune Capacity and Admission Before Retiring

A region runs:

```text
100,000 unique keys/day
95% keys read once
Caffeine maxEntries=200,000
Redis stores all payloads with TTL 24h
```

It wastes RAM retaining cold keys that never hit twice. Try:

- Shrinking `maximumSize` / `maximumWeight`.
- Applying workload-tuned Caffeine admission/eviction.
- Skipping oversized payloads.
- Bypassing one-off report keys.
- Caching only business-critical hot subsets.
- Separating negative TTLs from positive TTLs.
- Lowering Redis physical TTL below hard deadlines.
- Isolating hot regions from noisy neighbors.
- Plotting sampled capacity curves before tuning.

**A region can become highly profitable at 1/10th its current footprint.** Right-sizing often carries less risk than abrupt removal.

## 59. Review Cadence: Scheduled and Event-Driven

Suggested cadence (adapt to org risk):

| Trigger / Cadence | Focus |
| --- | --- |
| Weekly | Anomaly triage: errors, evictions, RAM, origin QPS |
| Monthly | Cost/benefit reviews of large or high-risk regions |
| Quarterly | Full region audit, ownership verification, unused candidates |
| Post feature sunset | Clean up caches left behind by retired features |
| Post DB/materialization tuning | Re-measure marginal avoided origin work |
| Post Redis resize / pricing shift | Re-check cash savings and headroom |
| Post stale / security incident | Re-audit contracts or disable unsafe regions |
| Post traffic-pattern shift | Re-evaluate TTLs, sizing, and admission |
| Post Redis topology / infra change | Compare per-shard cost and fault resilience |
| Pre capacity budget renewal | Decide regions to retain, optimize, or retire |

**Event-driven reviews** match scheduled reviews in importance: a region justified last year can turn dead weight once upstream data pipelines change.

## 60. Standardize Review Records and Ownership

Concise template:

```text
Region:
Owner:
Business capability:
Source of truth:
Review window:
Next review:
Traffic and cohorts:
Usable hits / error rate:
Avoided source work (measured/estimated):
Incremental CPU/RAM/network cost:
Operational code/invalidation complexity:
Freshness/security risks:
Alternative path:
Safe source budget:
Experiment design (control/treatment):
Decision:
Approval:
Rollback owner/runbook:
Post-decision metrics:
```

Solid records link directly to **internal dashboards, traces, and config revisions** rather than standalone chart screenshots. Never store raw keys or PII to prove performance.

### Sign-Off Roles

- Business owner: freshness, SLOs, and user experience.
- Engineering owner: origin correctness and code cleanup.
- SRE/platform: Redis/DB headroom, error budgets, and rollout controls.
- Security/privacy: whenever data touches sensitive attributes.
- Data owner: whenever caches wrap analytical/derived projections.

Not every tweak demands a heavyweight committee; scale governance **proportionally to operational risk**.

## 61. Canary Alerts During Bypass/Retirement Trials

During bypass treatments, alert on:

- `source_attempts_per_sec` breaching preflight budgets.
- Abnormal DB pool waits or in-flight spikes.
- API p99, timeouts, or degraded responses crossing guardrails.
- Downstream `429`/`5xx` or exhausted API rate quotas.
- User-visible correctness or freshness divergence.
- Tenant scope mismatches or anomalous `403`/`404` shifts.
- Retry amplification and open circuit breakers.
- JVM GC/heap or Redis memory shifts across tiers.
- Residual unexpected `GET`/`SET` hits against the retiring region.
- Unknown callers or background jobs hitting legacy prefixes.

**Bind thresholds to real SLOs and measured headroom**—e.g., "abort if DB in-flight exceeds 80% safe capacity for 5m" works only after calibrating what 80% means locally. Never copy generic thresholds blindly.

## 62. Separate Genuine Gains from Cross-Region Cannibalization

Retiring one Redis region shrinks RAM, causing ripple effects:

- Neighboring regions suffer fewer evictions and gain hit rate.
- Origin QPS rises for the retired region.
- Caffeine L1 keeps entries longer under healthier heap/GC.
- DB connection queues grow.
- Cache connection counts drop.

Claiming "we saved 500 MiB of Redis RAM" hides failure if origin CPU jumps 40% and API p99 worsens.

Evaluate **whole-system deltas** across origins, caches, apps, operations, user SLOs, and freshness. Sometimes shrinking one noisy region unlocks big gains for co-located critical regions—measure those indirect effects too.

## 63. Quantitative Case: Small Region Actively Shielding the DB

Given:

```text
Product query traffic         = 10,000 reads/s
Caffeine L1 usable hit         = 85%
Redis L2 conditional hit       = 90%
Source physical query budget   = 600/s
Source read time               = 200ms
```

Under a simplified model:

\[
Q_{L2}=10{,}000(1-0{,}85)=1{,}500/s
\]

\[
Q_{\text{source,normal}}=1{,}500(1-0{,}90)=150/s
\]

Dropping Redis L2 while retaining Caffeine L1:

\[
Q_{\text{source,without L2}}\approx1{,}500/s
\]

That hits **10x** baseline and **2.5x** safe origin budget. Though L2 sees just 15% of total API reads, it shields ~1,350 origin candidates/s.

### Concurrency

At ~200 ms per origin read:

\[
L_{\text{normal}}\approx150\times0{,}2=30
\]

\[
L_{\text{without L2}}\approx1{,}500\times0{,}2=300
\]

If the origin supports 100 concurrent reads, removing L2 fails unless single-flight, origin limiters, or query optimization close the gap.

**Decision: KEEP/TUNE**—never retire based solely on L2's 15% request share. Validate actual physical query counts at the origin boundary.

## 64. Quantitative Case: Expensive RAM for a Cheap Origin

Suppose `searchSuggestion` shows:

```text
Queries/day                    2,000,000
Usable hit                     3%
Unique keys/day                1,700,000
Average Redis resident bytes   1,200 bytes/key
Source query p99               4ms
Cache lookup p99               2ms
Cache invalidation events/day  900,000
Source spare query capacity    High (measured)
```

Daily usable hits:

\[
2{,}000{,}000\times0{,}03=60{,}000
\]

If all 1.7M daily keys lived simultaneously:

\[
1{,}700{,}000\times1{,}200
=2{,}040{,}000{,}000\text{ bytes}
\approx1{,}90\text{ GiB}
\]

This is an **illustrative concurrent-residency upper bound**; shorter TTLs or evictions keep live RAM smaller. Measure true occupied bytes.

Removing caching shifts ~60,000 queries/day to origin (assuming 1:1 avoidance), averaging:

\[
60{,}000/86{,}400\approx0{,}69\text{ queries/s}
\]

Measure peak-hour skew beyond daily averages. With fast origins, ample headroom, and massive invalidation churn (900k/day), this region is a clear candidate for **TUNE or canary RETIRE** (subject to strict tail latency goals between 4 ms vs. 2 ms).

## 65. Quantitative Case: Low-Average Yet Peak-Critical Region

Consider `monthlySettlementPreview`:

```text
Daily average requests        10
End-of-month requests         100,000 in 1 hour
Source cost                   500ms per query
Cache usable hit at peak      95%
Source safe QPS               10/s
```

During that peak hour:

\[
Q_{\text{peak}}\approx100{,}000/3{,}600=27{,}78/s
\]

Uncached 1:1 traffic overwhelms the 10/s safe origin limit.

With 95% usable hits at peak:

\[
Q_{\text{source,peak}}\approx27{,}78(1-0{,}95)=1{,}39/s
\]

Idealized assuming one origin call per miss against a 10/s limit. This region looks nearly "dead" all month yet proves **vital** during month-end closeouts. Reviews must span peak events before considering retirement.

## 66. Rate the Confidence of Observability Data

Every scorecard must score data confidence:

| Level | Evidence |
| --- | --- |
| **HIGH** | Instrumented request/origin boundaries, full business cycles, controlled experiments |
| **MEDIUM** | Complete counters, origin cost sampled cleanly, no live canary yet |
| **LOW** | Redis server counters only; unknown callers or true origin work |
| **UNKNOWN** | Missing metrics, reset counters, broken telemetry, unrepresentative windows |

Action rules:

- `HIGH`: proceed confidently under guardrails.
- `MEDIUM`: prepare staging tests or bounded canary trials.
- `LOW`: fix observability and ownership before acting.
- `UNKNOWN`: never record zero hits and never retire while critical unknowns remain.

**Never convert missing telemetry into `0` in reports**, or teams confuse blind spots with zero traffic.

## 67. Retirement Is a Multi-Step Lifecycle, Not One Redis Delete

Safe lifecycle across six states:

```text
ACTIVE
  -> MEASURING
  -> BYPASS_CANARY
  -> BYPASS_ALL
  -> CODE_RETIRED
  -> CACHE_DATA_EXPIRED / CLEANED
```

At every stage track:

- Which code paths still read/write the region.
- Maximum remaining lifetime of old entries.
- Which managers still configure the region.
- Origin traffic delta under live load.
- Whether rollback needs flag flips or code deploys.
- How long alerts/dashboards stay active.
- Whether background jobs/CDC consumers still publish invalidations.
- Whether authz and freshness guards stay enforced.

**Deleting `@Cacheable` does not purge Redis keys; deleting Redis keys does not stop active code from hitting the region.**

## 68. Shadow/Measurement Phase Before Broad Bypassing Is Safe

When origins lack immediate bypass headroom, gather evidence safely via:

- Live `HIT`/`MISS` and usable snapshot metadata.
- Measuring origin costs during **natural cache misses**.
- Small, bounded synthetic origin probes if authorized.
- DB `EXPLAIN`/query profiling in isolated environments.
- Replaying captured workloads in staging.
- Sampling memory usage and key reuse.
- Measuring invalidation and serialization CPU overhead.

**Shadow reads** (reading origins asynchronously alongside cached responses) validate correctness yet still burn DB QPS, risk origin side effects unless strictly read-only, and amplify load quickly. Enforce tight budgets and verified idempotency.

### Limits of Shadow Reads

Shadowing never reveals real bypass user latency (responses still come from caches) nor guarantees 100% traffic stability. **A live canary or equivalent load test remains mandatory.**

## 69. Stop-Writes-First Differs from Stop-Reads

Some teams try:

```text
Stop cache PUT/refresh:
    existing entries gradually expire
    lookups continue until entries gone
```

Advantage: smooths origin load ramps instead of spiking hits to 0 instantly. Caveats:

- Long-TTL keys outlive short observation windows.
- Keys lacking TTLs never vanish automatically.
- Reads still serve stale/unsafe entries if validation is weak.
- Post-commit invalidations must remain wired until zero cached entries remain.
- Multiple app versions may keep writing keys.
- Origin load climbs along expiry/eviction curves rather than evenly.

**Only use "stop writes first" when existing entries stay safe and bounded by freshness contracts.** For cross-tenant leaks, halt reads immediately instead of waiting for TTL expiry.

## 70. Full-Bypass Stage Must Keep Rollback Safe

At 100% bypass:

- APIs still enforce authorization, `minRevision`, and domain semantics.
- Origin loaders honor bounded rates/concurrency.
- Zero cache `HIT` metrics are expected—not a broken telemetry pipeline.
- Bypass counters emit explicitly.
- Physical origin attempts and p99 remain under active watch.
- Redis stops receiving `GET`s for the region (verify no stray consumers/services remain).
- Feature-flag rollbacks stay valid throughout the grace window.
- Rollback paths must prevent resurrecting expired schemas or stale values.

### A Tricky Rollback Scenario

A retired region still holds `v3` serialized bytes in Redis; after enabling bypass, origin schemas advance to `v4`. Flipping caching back on lets `v3` readers decode stale/incompatible formats blindly unless guarded. **Rollback is more than flipping a flag**—validate namespace/format/hard-deadline compatibility beforehand.

## 71. Removing Spring Cache Code Requires Full Call-Path Audits

Once bypass runs stably:

1. Verify zero remaining `@Cacheable`/`@CachePut`/`@CacheEvict` or native cache calls for the region.
2. Clean up scheduled refresh and prewarm jobs.
3. Audit CDC/outbox invalidation consumers.
4. Check repository paths previously split solely for cache annotation proxying.
5. **Preserve authorization checks** that sat outside cached methods protecting origin access.
6. Clean up `CacheManager` registrations and cache-name maps.
7. Remove TTL/`maxSize`/serializer settings only once zero consumers remain.
8. Update dashboards and alerts referencing the region.
9. Retain regression tests for origin semantics and tenant isolation.
10. Deploy code removal behind canary and rollback plans.

Never rename `@Cacheable` methods without checking private callers and transaction boundaries. **Treat cache removal as critical read-path refactoring**, not trivial dependency cleanup.

## 72. Redis Data Cleanup: Natural TTL Expiry First, Scoped Purge Second

When legacy keys carry TTLs, **stopping writes and letting entries expire naturally** under verified retention policies carries minimal risk.

If RAM must be reclaimed early:

- Confirm the prefix belongs exclusively to the retired region across all services.
- Lock down key versions and tenant scopes.
- Confirm zero running app versions still read or write the prefix.
- Secure owner and backend-ops approvals.
- Use **batched `SCAN` + throttled `UNLINK`/`DEL`** with strict prefix guards inside approved ops tools.
- On Redis Cluster, traverse every primary node or use cluster-aware tooling.
- Cap scan rates, key counts, wall time, and monitor RAM/latency.
- Never run `KEYS *` on busy production Redis.
- Never run `FLUSHALL` on shared Redis to retire a region.
- Never run automated prefix cleanup scripts without dry runs.

**This is a runbook design checklist**; no live delete commands execute here. Cache artifacts can linger in backups/snapshots under retention policies—verify deletion rules whenever privacy regulations apply.

## 73. Caffeine L1 Post-Retirement: When Is Heap Really Freed?

Even after new code drops an L1 region:

- Older JVMs keep running legacy beans/caches during rollouts.
- Static maps may retain references.
- `CacheManager` may auto-recreate caches if names are requested.
- Pending async refresh tasks still hold object references.
- In-flight requests retain payload handles.
- JVM GC collects asynchronously rather than instantly.
- Rolling deployments take time to drain.

Inspect heap/GC **after fleet rollout completes**, not immediately on flag flip. Even explicit `cleanUp()` on Caffeine does not shrink process RSS immediately; measure live sets, GC pauses, and cache counts.

**Verify L1 savings via pod heap/RSS across replicas**, rather than subtracting deleted `maximumSize` config numbers.

## 74. Keep Regression Tests After Caching Is Gone

Tests asserting Redis `HIT` behavior retire with the region, yet these remain mandatory:

- Tenant A/B requests sharing resource IDs never mix data.
- Role/permission revocations take effect cleanly.
- Origin `NOT_FOUND` remains distinct from `SOURCE_UNAVAILABLE`.
- Zero counts (`COUNT=0`) and empty lists serialize accurately rather than faking misses.
- Read-your-writes / `minRevision` enforcement holds.
- Transactional origin consistency stays intact.
- API HTTP status codes and payload shapes stay unchanged.
- Pagination, filter, and sort identities remain exact.
- Fault timeouts and origin bulkheads stay active.
- Retry idempotency for writes (where relevant) holds.
- Origin attempts continue emitting traces/metrics.
- API p99, availability, and freshness SLOs hold.

**Retiring caches never retires security or correctness tests.** Removing caches often simplifies consistency testing, while origin protection tests gain importance.

## 75. Test Matrix for Reviewing and Retiring Cache Regions

| Case | Setup | Must Prove |
| --- | --- | --- |
| 01 | Region idle for 7 days | Do not declare unused if business cycles run longer |
| 02 | Missing counter or downed exporter | Never convert unknown into zero |
| 03 | Physical `HIT` yet stale | Excluded from usable hits |
| 04 | `HIT` for wrong tenant | Blocks leak; counted as incident, not benefit |
| 05 | Redis `nil` | Valid `MISS`, not error |
| 06 | Redis timeout | `ERROR` + bounded fallback |
| 07 | Cached negative `NOT_FOUND` | Domain semantics and tenant scope intact |
| 08 | Cached `COUNT=0` | Serves `HIT` value `0`, not fake miss |
| 09 | Caffeine-only bypass | Redis QPS rise measured accurately |
| 10 | Redis-only bypass | Origin leaders/physical attempts increase cleanly |
| 11 | Both tiers bypassed | Origin budget and user p99 stay within guardrails |
| 12 | Single hot key post-bypass | Single-flight/limiters avert stampedes |
| 13 | High-cardinality cold keys | Admission/capacity tests measure true gain |
| 14 | Giant payloads / heavy codecs | GC/RAM overhead quantified |
| 15 | Optimized origin query | Marginal value re-measured against new query |
| 16 | Peak origin QPS | Treatment stays under safe capacity |
| 17 | Origin pool/concurrency saturation | Bounded queues and timeouts engage |
| 18 | Rolling pod restarts | L2 protection during cold L1 verified |
| 19 | Autoscaling pod burst | Fleet-wide origin permits hold budget |
| 20 | Downstream `429`/`5xx` quotas | Bypass retries do not exhaust quotas |
| 21 | Post-commit invalidation | Correctness maintained across keep/tune/retire |
| 22 | Late-loader stale-fill race | Revision guards continue protecting caches |
| 23 | Origin read-replica lag | Freshness / `minRevision` honored |
| 24 | Misassigned bypass cohort | Never bypasses authz or leaks tenants |
| 25 | Raw keys in metric labels | Cardinality/privacy check fails cleanly |
| 26 | Background job still calls `PUT` | Retirement blocked until all writers migrate |
| 27 | Legacy Redis keys lack TTL | Explicit cleanup review; zero reckless deletes |
| 28 | Prefix collision | Neighboring regions untouched |
| 29 | `@Cacheable` self-invocation | Proxy bypass never skews telemetry |
| 30 | Separate Caffeine managers | Verify exact cache instance behavior |
| 31 | Redis Cluster reshard | Bypass/degradation preserves origin semantics |
| 32 | Security-critical permissions | Revocation / fail-closed rules stay strict |
| 33 | Flag service unavailable | Policy defaults apply safely without crashes |
| 34 | Canary p99/error trigger hit | Verified abort and rollback execute |
| 35 | Restart during bypass | Zero hidden dependence on legacy caches |
| 36 | Stale value after rollback | Wrong-generation payloads rejected |
| 37 | Error budget consumed | Rollout halts per policy |
| 38 | Fixed-tier cache billing | Unverified cash savings never claimed |
| 39 | Rare monthly report burst | Review covers full cycle |
| 40 | Complete region retirement | Unified lifecycle cleanup across config/code/metrics/keys |

**A unit test asserting "flag=false invokes repository" never proves live load safety.** Always test origin saturation, concurrent misses, and cross-tenant paths.

## 76. JUnit: Unit-Testing Bypass Selection Without Bypassing AuthZ

Skeleton test:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

// Illustrative service interfaces; define UserPrincipal,
// ProductKey, ProductCard, AccessPolicy, CachedReader,
// BoundedSourceLoader, and Experiment in your codebase.
class RegionRetirementFacadeTest {

    @Test
    void bypassStillRequiresAuthorization() {
        AccessPolicy policy = mock(AccessPolicy.class);
        CachedReader cached = mock(CachedReader.class);
        BoundedSourceLoader source = mock(BoundedSourceLoader.class);
        Experiment experiment = mock(Experiment.class);

        UserPrincipal user = new UserPrincipal("u1");
        ProductKey key = new ProductKey("tenant-A", "p42");

        doThrow(new AccessDeniedException("Forbidden"))
            .when(policy).assertCanRead(user, key);

        ProductFacade facade =
            new ProductFacade(policy, cached, source, experiment);

        assertThrows(
            AccessDeniedException.class,
            () -> facade.get(user, key)
        );

        verifyNoInteractions(cached, source);
    }
}
```

This is a **pseudocode test fixture**: interfaces and domain objects must exist in real code before compiling standalone.

Key takeaway: facades must authorize **before** deciding cached vs. bypass paths. Pair with integration tests exercising **real Spring proxies, Redis, and Caffeine hits**—not Mockito alone—to catch permission checks misplaced inside `@Cacheable` methods.

## 77. Testing Origin Budgets in Canary Using Clocks and Permits

Acceptance test template:

```text
Given:
    source safe rate = 500 physical reads/s
    source safe concurrency = 100
    steady source work = 300 reads/s
    bypass region expected delta = +800 reads/s at 100%

When:
    enable bypass for 1% traffic
    run peak-distribution replay in isolated staging
Then:
    source attempts <= safe budget for test conditions
    source inflight <= concurrency budget
    no unbounded queue/retry storm
    API freshness and authorization preserved
    source throttled requests produce explicit degraded outcome
    metrics distinguish cache miss from source rejected
```

If 1% shows `+8/s`, jumping to 25% **could** add `+200/s`, pushing origin load right to its `500/s` ceiling—yet queuing causes p99 to spike non-linearly near saturation. Never extrapolate linearly right up to maximum limits.

**Hitting 500/s on a 500/s limit leaves zero headroom for concurrent incidents.** Preserve safety margins and rollback controls.

## 78. Runbook When a Retirement Canary Overloads the Origin

1. Identify active treatment allocation and flag-flip timestamp.
2. Check actual physical origin attempts, concurrency, and pool waits.
3. Compare API p99/5xx, downstream `429`/`503`, and freshness metrics.
4. Verify cache `HIT`/`MISS`/`ERROR` classifications remain clean.
5. Halt ramping and revert to the last safe allocation immediately when error budgets burn.
6. If the old cached path had correctness/security defects, **do not re-enable unsafe caches**; use protected degraded modes / origin admission instead.
7. Bound retries and enforce origin bulkheads.
8. Pause non-critical warming/reconciliations under approved procedures.
9. Confirm origin load drops back to health.
10. Verify keys, serializers, and hard deadlines before rolling back cached reads.
11. Audit cohort skew and key distributions explaining estimation errors.
12. Record findings accurately—never label a region "useless" when the canary aborted over origin limits.
13. Explore TTL/admission/origin query tuning to cut costs safely without full removal.
14. Update runbooks and next review dates.

**Never "fix" DB overload by raising timeouts to queue queries longer**—that deepens queues and ruins p99.

## 79. Runbook When a Region Has Great Hit Rates Yet Users See Slowness

Scenario:

```text
Caffeine provider hitRate = 98%
API p99                   = 900ms
Redis GET p99             = 10ms
DB p99                    = 20ms
```

Possible explanations:

- The 98% hit rate reflects a trivial cache region while slow endpoints hit another region.
- Physical `HIT`s fail validity, forcing hidden origin loads.
- Giant payload serialization/JSON mapping consumes CPU.
- Mutated Caffeine objects or heavy GC pauses stall threads.
- Authorization checks or external API calls dominate p99.
- Broken Prometheus denominators or unrepresentative traffic.
- Single-flight follower contention or locks.
- Over-dimensional keys isolate hits inside tiny cohorts.

Investigation:

1. Attribute latency cleanly per route and cache region.
2. Inspect full distributed traces on slow requests to find real branches.
3. Separate physical vs. usable hits.
4. Measure deserialization, lock contention, and follower waits.
5. Check GC, CPU, and thread-pool saturation.
6. Evaluate origin-safe controlled bypasses if warranted.
7. If caching sits off critical paths or hurts latency, shrink/retire it; otherwise fix the true bottleneck branch.

**High cache hit ratios never excuse broken user SLOs.** Judge value from end-to-end latency and origin protection.

## 80. Even a KEEP Decision Requires Operational Action

Keeping a region does not mean "change nothing." Reviews should conclude explicitly:

```text
KEEP productCard Redis L2 because:
    avoids ~3,200 source candidates/s
    protects DB during L1 rolling restarts
    correctness version floor confirmed
    Redis incremental memory ~1 GiB per cluster (measured)
    no current viable source optimization

Actions:
    tighten cache key namespace version
    cap cold filter variants
    fix invalidation lag instrumentation
    measure per-shard memory and replicas
    set next review in 3 months
```

Evidence-backed `KEEP` records stop repetitive debates and protect resource budgets. **Valuable regions still need owners, alerts, and scheduled re-reviews.**

## 81. Comprehensive Exercise: Reviewing a SaaS Cache Portfolio

Service profile:

```text
Module: DATA_CACHING
Spring Boot JVMs: 30
L1: Caffeine per JVM
L2: Redis Cluster, 3 master shards
Source: PostgreSQL read model, safe physical query budget 500/s

Business contracts:
    ProductCard       max data age 30s, tenant-specific
    MerchantDashboard max data age 15s, merchant authorization
    NegativeProduct   NOT_FOUND max age 5s, invalidate after CREATE
    PaymentDedup      exactly-once business identity at durable DB

Measured 30 days:
    ProductCard:
        40,000 reads/s at peak
        L1 usable hit=92%
        L2 conditional usable hit=95%
        Redis memory ~2 GiB allocated region-related
        Invalidation lag p99 <5s

    MerchantDashboard:
        800 reads/s at peak
        usable hit=8%
        each source query CPU-heavy, p99=700ms
        payload 1 MiB
        invalidation events 10,000/minute

    NegativeProduct:
        500 reads/s at peak
        usable negative hit=70%
        source lookup p99=2ms
        about 100 MiB Redis memory

    LegacySearchV1:
        no observed traffic for 45 days
        Redis memory ~800 MiB
        remaining keys may have TTL 180 days

    PaymentDedup:
        only 2 duplicate events/day
        Redis marker hit rate extremely low
        durable DB idempotency record exists
```

### Questions

1. Which region looks least beneficial from current metrics alone?
2. Can you conclude `LegacySearchV1` has zero callers solely from 45 days of empty traffic?
3. For `ProductCard`, how many L2 lookups/s arrive at peak?
4. Roughly how many origin candidates/s does `ProductCard` Redis L2 shield?
5. How would deleting `ProductCard` Redis L2 affect the 500/s DB budget?
6. Should `MerchantDashboard` (8% hit) be deleted immediately? Why or why not?
7. With `MerchantDashboard` origin queries at 700 ms p99, what solutions should be tried first?
8. What must you measure to quantify invalidation cost?
9. Why shouldn't `NegativeProduct` (70% hit against a 2 ms origin) be dismissed prematurely?
10. What must negative caching distinguish from Redis timeouts?
11. Does `PaymentDedup`'s tiny hit rate permit arbitrary eviction?
12. How does having a durable DB idempotency record change how the Redis marker is treated?
13. Which region demands strict permission-scope audits prior to canarying?
14. If `MerchantDashboard` cached raw PII, what extra steps enter the review?
15. Can 2 GiB of Redis memory be priced linearly as `2 GiB × unit price`?
16. If you halve `ProductCard` L1 capacity, which metrics must you watch?
17. How do you design an experiment comparing origin query p99 with vs. without cache?
18. Which monthly cycle factors belong in the review?
19. Write DB-protecting canary abort conditions.
20. Why is disabling a feature flag insufficient if the origin lacks limiters?
21. What must be verified before stripping `@Cacheable` from a bean?
22. How do you clean up legacy Redis keys without harming active regions?
23. If a background job still writes to `LegacySearchV1`, how does your plan shift?
24. During Redis Cluster failover, do steady-state metrics forecast full impact?
25. Build a scorecard assigning `KEEP`/`TUNE`/`MERGE`/`RETIRE`/`OBSERVE` to each region.
26. Which metrics rank high/medium/low confidence?
27. After retiring a region, how long must monitoring stay active and under which guardrails?
28. If a canary improves API p99 yet multiplies origin QPS 4x, what action follows?
29. On rollback, why forbid serving legacy entries past their hard deadline?
30. List three signs indicating an apparent "positive cache ROI" was measured wrongly.

### Quantitative Analysis

For `ProductCard`:

\[
Q_{L2}=40{,}000(1-0{,}92)=3{,}200/s
\]

\[
Q_{\text{source,baseline}}=3{,}200(1-0{,}95)=160/s
\]

Removing Redis L2 while keeping Caffeine L1:

\[
Q_{\text{source,candidates}}\approx3{,}200/s
\]

Adds ~3,040 candidates/s—20x baseline (160/s) and 6.4x the 500/s safe budget assuming one physical query per candidate. **Keep or tune `ProductCard` Redis L2; never retire directly.**

`MerchantDashboard`: 8% of 800 peak reads/s equals ~64 usable hits/s. If each spares a CPU-heavy 700 ms query, 64/s matters—yet 1 MiB payloads and 10,000 invalidations/minute impose steep write/GC costs. Measure true origin CPU, query costs, and working sets; explore **TUNE / materialized views / payload-size admission**.

`NegativeProduct`: 70% of 500/s equals 350 avoided origin checks if snapshots stay valid. A 2 ms origin might cope with headroom, yet negative caches also shield against enumeration/peaks. **Run a guarded canary** instead of judging purely from 2 ms query time.

`LegacySearchV1`: clearest retirement candidate, though 45 days can miss quarterly jobs/fallback paths. Obtain owner sign-off and instrument hidden consumers first.

`PaymentDedup`: **never evaluate as a best-effort cache.** Because durable DB idempotency already exists, Redis markers act purely as a fast-path optimization—still verify replay windows, unknown outcomes, and ordering before touching it; never let Redis evictions break idempotency correctness.

## 82. Acceptance Matrix for a `RETIRE` Decision

| Requirement | Required Evidence |
| --- | --- |
| No critical benefit remaining | Origin cost/latency measured over complete cycles |
| Origin capacity sufficient | Peak physical attempts/concurrency + headroom verified |
| Origin correctness | Domain, tenant, permission, and revision guarantees intact |
| Fault tolerance | Redis/DB failure paths bounded via retries/bulkheads |
| Valid canary results | Identical-condition control vs. treatment with sufficient traffic |
| Unskewed workload check | Query/tenant/peak distributions verified |
| User SLOs met | p99, availability, and freshness hold |
| Genuine cost delta | Cash billing vs. headroom vs. maintenance separated honestly |
| Background dependencies cleared | Jobs, legacy clients, and cross-service consumers audited |
| Safe rollback | Flag/code, namespace/schema, and entry-age rules ready |
| Scoped cleanup | Exclusive prefix, TTL/`SCAN` plan, zero `FLUSHALL` |
| Post-retirement monitoring | DB/Redis/API telemetry, alerts, and owners active |
| Decision audit | Review window, assumptions, and approvals recorded |
| Security/legal compliance | Privacy, retained snapshots/artifacts, deletion handled |

**Passing this checklist justifies rollout—never guarantees future traffic won't evolve.** Re-trigger reviews whenever features, origins, or workloads shift.

## 83. Periodic Review Checklist for the Entire Cache Portfolio

- [ ] Every region names business owner, engineering owner, and source of truth.
- [ ] Inventory spans L1/L2/ORM/CDN and direct native Redis callers.
- [ ] Active origin callers verified, including background jobs.
- [ ] Observation windows cover daily, peak, monthly, and seasonal cycles.
- [ ] Key scoping across tenant/user/role/representation documented.
- [ ] Physical `HIT`s separated cleanly from usable `HIT`s.
- [ ] Valid `MISS`es never mixed with `CACHE_UNAVAILABLE` errors.
- [ ] Negative `NOT_FOUND` separated from origin timeouts and permission denials.
- [ ] Zero counts / empty lists distinguished cleanly from cache `MISS`es.
- [ ] Actual physical origin attempts and peak concurrency measured.
- [ ] Current origin cost verified post indexing/materialization optimizations.
- [ ] End-to-end API p95/p99 tracked rather than cache `GET` timings alone.
- [ ] Freshness, `minRevision`, and commit-to-visible lag tracked.
- [ ] Multi-pod Caffeine L1 footprints summed across replicas.
- [ ] Redis RAM, replication/fragmentation, and per-shard skew measured.
- [ ] Per-region metrics carry clear units and exact denominators.
- [ ] Invalidation and write amplification quantified.
- [ ] Key reuse/cardinality and oversized payloads audited.
- [ ] Code complexity, serializer migrations, and incident overhead documented.
- [ ] Direct billing savings distinguished from headroom savings.
- [ ] Low-hit yet high-origin-cost regions reviewed individually.
- [ ] Non-cache state stores excluded from best-effort cache scoring.
- [ ] Alternatives explored: origin tuning, materialization, TTLs, admission, merging.
- [ ] Decisions recorded explicitly as `KEEP`/`TUNE`/`MERGE`/`RETIRE`/`OBSERVE` with rationale.
- [ ] Unknown metrics never filled as zeros.
- [ ] Canary/bypass paths capped inside origin budgets.
- [ ] Origin bulkheads, rate limiters, and deadlines active before bypassing.
- [ ] Audited kill switch configured with safe defaults.
- [ ] Control vs. treatment evaluated in matching traffic/time windows.
- [ ] Cold starts, rolling deploys, autoscales, and Redis outages tested.
- [ ] Authorization, tenant, and security regressions tested.
- [ ] Owner-approved stop/rollback thresholds configured.
- [ ] Post-retirement cleanup covers code, annotations, `CacheManager`, TTLs, configs.
- [ ] Redis cleanup runs via natural TTL expiry or approved scoped operations.
- [ ] Zero `FLUSHALL` or destructive `KEYS *` on shared production Redis.
- [ ] Alerts/telemetry kept alive through grace observation windows.
- [ ] Config revisions and audit approvals logged.
- [ ] Follow-up review date scheduled for `KEEP`/`TUNE` regions.
- [ ] Incident runbooks cover origin saturation or stale rollback data.
- [ ] Security, retention, and privacy obligations verified.

## 84. Post-Review Conclusion Rule

A poor conclusion reads:

```text
Hit rate 4% -> useless cache -> DELETE
```

Write instead:

```text
Region legacy_customer_search:
    90 days verified zero active consumers
    Current origin path p99 18ms; peak headroom exceeds projected delta
    Redis keyspace holds ~600 MiB (measured)
    Contains zero correctness-critical state
    Canary bypass 1% -> 100% across full business cycle: PASS
    Origin p99/in-flight below abort thresholds
    Zero cross-tenant mismatches or stale regressions
    Decision: RETIRE
    Cleanup: stop writes, grace window, let scoped keys expire
    Rollback: old compatible cache path gated, hard deadlines enforced
    Owner/next check: ...
```

Figures and choices are **illustrative**; what matters is documenting **evidence, boundaries, and accountability**. For regions actively protecting origins, an evidence-backed `KEEP` holds every bit as much engineering value as a `RETIRE`.

## Conclusion

**Periodically reviewing cache regions that no longer deliver benefit** is how teams govern cache ROI over time. In **DATA_CACHING**, weigh **genuine latency and origin-work reductions** against **RAM, CPU, network, invalidation churn, code complexity, and stale/scope risks**. Metrics like **hit rates, key counts, and Redis `used_memory`** help, yet fall short without usable-hit definitions, incremental origin savings, peak dynamics, and origin headroom.

For **Caffeine**, factor in per-JVM replication, GC, and cold restarts. For **Redis**, measure L2's marginal value behind L1, per-node RAM, key churn, and failover shielding. For **Spring Cache**, confirm actual `CacheManager`/proxy paths, enforce authorization on cache hits, and remember deleting annotations alone leaves legacy paths exposed. Across distributed caches, preserve single-flight, origin bulkheads, and deadlines; across TTL/eviction/invalidation, enforce hard freshness, version guards, and read-your-writes contracts.

A region may be **kept, tuned, merged, observed, or retired**. When retiring, execute **guarded bypasses, controlled canaries measuring physical origin attempts, SLO/freshness/security checks, safe rollbacks, and scoped cleanup**. Never blanket-wipe Redis or pull cache plugs abruptly just to claim savings. **A cache earns its keep while delivering measurable value in live workloads; a cache retires cleanly when the system stays safe, accurate, and within origin budgets without it.**
