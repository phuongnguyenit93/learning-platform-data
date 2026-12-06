# Comparing Cache Operational Cost vs. Origin Offload Benefit

## Learning Objectives

After this lesson, you can:

- Build an **economic model for caching** rather than judging solely by a high hit ratio.
- Accurately calculate traffic flowing through **Caffeine L1 → Redis L2 → authoritative source**, distinguishing overall hit ratios from per-tier conditional hit ratios.
- Separate **avoidable origin costs** from fixed costs that remain even when cache hit rates are high.
- Budget total cache operational costs including Redis, JVM memory, network, replication, persistence, monitoring, engineering/ops effort, and incident risk.
- Calculate **break-even prices**, net benefit, and sensitivity across traffic, hit rate, TTL, value size, update frequency, and latency.
- Evaluate caches by **p95/p99 latency, origin load, freshness, correctness, capacity, and fault tolerance**—never cutting costs by serving wrong data.
- Design controlled benchmarks/canaries and decide when to add a cache, keep one tier, or remove a tier that fails to pay off.

## 1. A Cache with "95% Hits" Can Still Cost More Than It Saves

In the **DATA_CACHING** module, caches are designed to cut latency and origin load while controlling **correctness, freshness, and capacity**. Running Caffeine, Redis, or Spring Cache still costs money—those costs simply shift onto different resources than the original database.

Reports often state:

> "Redis achieved a 95% hit ratio, so we saved 95% of our database bill."

That conclusion **is invalid** unless you verify:

- Does 95% apply to **all requests**, or only requests that missed Caffeine L1?
- Do cached reads replace origin queries that actually carry **avoidable marginal cost**?
- Does caching introduce **refreshes, warm-ups, reconciliations, retries**, and hidden origin queries?
- Are cached values within valid age/version bounds, or are hits serving **disallowed stale data**?
- How many Redis nodes, replicas, GiB of RAM, network bandwidth, and ops hours are required?
- Can the database actually scale down a tier/instance thanks to caching, or does fixed instance billing stay unchanged despite lower CPU?

Thus, the right question is not simply **"how many requests hit the cache?"** but rather:

> **Is the incremental cost of owning and operating the cache smaller than the cost genuinely avoided at the origin, while upholding latency, availability, and correctness contracts?**

### General Economic Model

```text
Net economic value
  = Origin costs genuinely avoided
  + Validly quantified performance/availability value
  - Incremental cost of the cache system
  - Reasonably quantified operational risk/effort costs

Hard constraints:
  correctness, tenant isolation, freshness, security, durability
  must meet contract; never trade wrong data for cost savings.
```

Never confuse **economic value** with **immediate cash savings on an invoice**. Some gains do not immediately shrink bills—such as cutting p99 to improve UX, deferring database upgrades during seasonal peaks, or keeping the system stable under traffic bursts. Quantify and report those gains separately.

## 2. Define the Right Baseline: Comparing Against What?

A caching decision requires at least **two comparable options**:

| Option | Read Path | Main Cost Drivers |
| --- | --- | --- |
| **A — no new cache** | API → origin, or through existing caches | Origin DB/service, network, and latency |
| **B — add Redis L2** | API → Redis → origin on miss | Redis + remaining origin requests + operations |
| **C — add Caffeine L1 before Redis** | API → Caffeine → Redis → origin | Per-instance heap/CPU + Redis + origin + multi-tier sync |
| **D — tune existing cache** | Adjust TTL, admission, keys, eviction, refresh, or shards | New config costs and correctness/latency effects |

Do not compare Option C against an **uncached database** if the system already runs Redis L2. C's **incremental benefit** over B comes mainly from avoiding part of Redis GETs, RTTs, and network traffic—not automatically avoiding additional database queries.

### Measurement Scope Must Match

Before comparing, align:

1. **Identical workload:** traffic, endpoint mix, tenants, hot/cold keys, value sizes, read/write ratio.
2. **Identical time windows:** normal hours, peak hours, deploy/scale-out events, and origin fault states.
3. **Identical contracts:** authorization, allowed staleness, versioning, availability, and timeouts.
4. **Identical costing methods:** incremental daily/monthly spend vs. provably removable origin capacity.
5. **Identical units:** requests/sec, requests/day, GiB RAM, GiB network, hypothetical USD/day; never compare monthly costs against daily savings.

If the cached endpoint returns stale data while the baseline reads fresh source state, faster and cheaper results **are not a fair comparison**.

## 3. Multi-Tier Traffic Model: Avoid Double-Counting Hits

Consider a pipeline:

```text
Request
   |
   v
Caffeine L1 (per JVM)
   | miss
   v
Redis L2 (shared)
   | miss
   v
Database / search service / authoritative source
```

Let:

- `R`: total cache-eligible reads in the period.
- `h1`: **valid L1 hit** rate across all eligible reads.
- `h2`: **conditional valid L2 hit** rate over L1 misses.
- `O_miss`: origin calls caused by read misses across both tiers, *before coalescing and retries*.

We get:

\[
\begin{aligned}
L1_{\mathrm{hit}} &= R h_1,\\
L2_{\mathrm{lookup}} &= R(1-h_1),\\
L2_{\mathrm{hit}} &= R(1-h_1)h_2,\\
O_{\mathrm{miss}} &= R(1-h_1)(1-h_2).
\end{aligned}
\]

The **effective read-path hit ratio** in this simple model is:

\[
H_{\mathrm{effective}} = h_1 + (1-h_1)h_2
= 1-(1-h_1)(1-h_2).
\]

This is the share of reads **validly served from cache**. Never count entries past hard TTL, failing `sourceVersion`, or violating access scope as valid hits merely because keys reside in RAM.

### Example: 40 Million Reads per Day

Suppose:

- `R = 40,000,000` reads/day.
- `h1 = 65%`.
- `h2 = 80%` **over L1 misses**.

| Destination | Formula | Daily Volume |
| --- | --- | ---: |
| Caffeine L1 hits | `40,000,000 × 0.65` | **26,000,000** |
| Redis L2 lookups | `40,000,000 × 0.35` | **14,000,000** |
| Redis L2 hits | `14,000,000 × 0.80` | **11,200,000** |
| Origin calls from read misses | `14,000,000 × 0.20` | **2,800,000** |
| Total valid cache hits | `26,000,000 + 11,200,000` | **37,200,000** |

\[
H_{\mathrm{effective}}=0.65 + 0.35\times 0.80 = 0.93 = 93\%.
\]

**Never add 65% + 80% = 145%.** The two ratios have different denominators. If monitoring reports Redis hit ratio over **all requests Redis receives**, preserve that exact definition when plugging into the formula.

### When Formulas Are Not Enough

Actual **origin query counts** can be higher or lower than `O_miss` due to:

- **Refresh-ahead/SWR** calling the origin even on user cache hits.
- **Warm-up** preloading keys without live requests.
- **Reconciliation** checking versions to detect stale entries.
- **Retries** on origin timeouts, failovers, or transient faults.
- **Single-flight/batch loading** merging multiple misses into one request or batch.
- One request needing **multiple keys** and origin queries instead of a 1:1 mapping.

Therefore, for financial decisions, **measure origin QPS/query CPU and background calls directly**. Use hit-ratio formulas to understand traffic paths, not as billing figures.

## 4. Total Origin Calls Must Include Refreshes and Reconciliation

A simple accounting identity for the window:

\[
O_{\mathrm{cache}} =
O_{\mathrm{miss}}+
O_{\mathrm{refresh}}+
O_{\mathrm{warmup}}+
O_{\mathrm{reconcile}}+
O_{\mathrm{extraRetry}}
-O_{\mathrm{coalesced}}.
\]

Here `O_coalesced` is calls counted in the other terms that **did not actually execute** thanks to coalescing/batching; define metrics carefully so nothing is subtracted twice. The safest approach uses **actual measured origin requests/queries** tagged by reason.

Continuing the example:

| Origin Call Reason | Calls / Day |
| --- | ---: |
| Requests missing both L1 and L2 | 2,800,000 |
| Valid background refreshes | 600,000 |
| Warm-up / reconciliation | 100,000 |
| Extra retries under retry policy | 200,000 |
| **Total hypothetical measured origin calls** | **3,700,000** |

If the uncached baseline calls the origin **40,000,000** times/day for the same work, avoided calls are:

\[
O_{\mathrm{avoided}} =
40\,000\,000-3\,700\,000
=\boxed{36\,300\,000\ \text{calls/day}}.
\]

Avoided volume is **36.3 million**, not the 37.2 million cache hits, because caching still triggered 0.9 million calls for refreshes, warm-up, reconciliation, and retries.

**Beware origins that already have internal caches:** one SQL query might hit the DB buffer pool while another runs heavy index scans/aggregations. Two "avoided origin calls" rarely save identical CPU or I/O. Measure **query mix, marginal cost, and removable resources** by query class.

## 5. Which Line Items Belong in Cache Operational Cost?

Caching is more than Redis node rental. A **Total Cost of Ownership (TCO)** ledger should cover:

| Cost Group | Components | How to Measure or Allocate |
| --- | --- | --- |
| **Redis infrastructure** | Nodes/instances, RAM, CPU, AZs, shards, replicas | Bills/specs allocated by workload |
| **Persistence & durability** | AOF/RDB, backups, snapshots, I/O, restore drills | Disk capacity, backup windows, durability tier |
| **Network** | API ↔ Redis, Redis ↔ replicas, cross-AZ/region, egress | Bytes/req × QPS, topology, contract unit rates |
| **JVM near cache** | Caffeine heap, object overhead, hash/serialize CPU, GC | Heap/RSS, GC pauses, instance count and tier upsizing |
| **Remaining origin cost** | Misses, refreshes, warm-ups, reconciliation, retries | Actual calls and corresponding CPU/IO/read units |
| **Observability** | Logs, traces, metric cardinality, dashboards, alerts | Ingestion/storage volume, monitoring service spend |
| **Operations** | On-call, upgrades, schema changes, capacity planning, incidents | Allocated engineering hours and recurring toil |
| **Engineering & maintenance** | Key design, invalidation, race tests, migrations, rollbacks | Amortized build cost and ongoing upkeep |
| **Risk** | Cache outages, stampedes, disallowed stale data, revenue impact | Separate transparent estimate; never fabricate precision |

Avoid **double-counting items already bundled** into managed service pricing (e.g., replicas or automated backups included in a managed Redis tier). Never bill replicas twice.

### Costs That Do Not Scale Down with Requests

A Redis cluster requires two or more nodes for high availability even at low traffic. Databases behave similarly: with fixed reserved capacity, cutting 10 million reads might **not reduce this month's bill immediately**.

Separate clearly:

- **Fixed/committed costs:** nodes, reserved capacity, on-call staffing, or licenses paid regardless of load dips.
- **Usage-variable costs:** request units, autoscaling vCPUs, I/O, network transfer, write amplification, log ingestion.
- **Step-function costs:** savings realized only when load drops enough to drop shards, downsize instances, or defer an upgrade.

Never claim "saving \$1,000/day on database costs" when production keeps paying for the exact same unscaled DB cluster.

## 6. **Avoidable** Origin Cost Differs from Average Cost

Skipping an origin query can help by:

- Cutting CPU, IOPS, read capacity units, or per-request usage fees.
- Avoiding connection/worker saturation that spikes p99.
- Deferring database upgrades, new shards, or read replicas.
- Preserving headroom for uncacheable origin paths.

Yet when a database sits on a fixed monthly instance that cannot downsize, **short-term direct cash savings can be tiny** even when CPU drops sharply.

Definitions:

- `c_source_avoidable`: **truly avoidable marginal cost** per equivalent origin call, or proven step-cost reduction.
- `O_avoided`: reduced origin calls **net of cache-induced background calls**.
- `C_cache_incremental`: total **incremental** cost of running the caching setup vs. baseline.

Direct savings estimate:

\[
S_{\mathrm{direct}}=
O_{\mathrm{avoided}}\times c_{\mathrm{source\_avoidable}}.
\]

And:

\[
\operatorname{NetBenefit}_{\mathrm{direct}}=
S_{\mathrm{direct}}-C_{\mathrm{cache\_incremental}}.
\]

**Never multiply avoided requests by "average cost per query" if that figure is just fixed spend divided by total QPS.** Dividing fixed spend is an accounting ratio, not proof that eliminating one query saves cash.

### When the Origin Has Multiple Query Types

A cheap primary-key lookup and a heavy aggregation query cannot share one unit price. Stratify:

\[
S_{\mathrm{direct}}=
\sum_{i=1}^{n}
O_{\mathrm{avoided},i}\,c_{\mathrm{avoidable},i}.
\]

For instance, `i` can be product details, full-text search, multi-join pricing, or dashboard loads. If caches mostly hit cheap queries while missing expensive ones, a high hit ratio **may cut very little real load**.

## 7. Complete Financial Example: Strong Hit Rate, Modest Net Benefit

Continuing the **40 million reads/day** example. All numbers are **hypothetical illustrative inputs**, not current Redis, cloud, staffing, or database quotes.

Assume the origin has **avoidable cost** averaging:

\[
c_{\mathrm{source\_avoidable}}=
\$0.000008\ /\text{equivalent origin call}.
\]

Direct savings:

\[
36\,300\,000\times \$0.000008
=\boxed{\$290.40/\text{day}}.
\]

Suppose **incremental daily cost** of the cache setup is:

| Line Item | USD/Day (Hypothetical) | Notes |
| --- | ---: | --- |
| Redis cluster, replicas, storage | 130 | Properly allocated incremental share |
| Extra JVM RAM/CPU for Caffeine L1 | 25 | Incremental upsizing only |
| Network and serialization | 15 | Excluding node-bundled fees |
| Allocated monitoring, maintenance, ops | 55 | Recurring upkeep |
| Methodically estimated incident reserve | 20 | Illustrative; separate from hard bills if unverified |
| **Total incremental cache cost** | **245** | USD/day |

\[
\operatorname{NetBenefit}
= \$290.40-\$245.00
=\boxed{\$45.40/\text{day}}.
\]

Over 30 days:

\[
\$45.40\times 30=\$1\,362.
\]

**Proper interpretation:** under these exact assumptions, origin savings **exceed** cache operating costs by ~\$45.40/day—a relatively narrow margin. The outcome flips negative if actual avoidable origin cost is lower, Redis needs another node, traffic drops, refresh rates climb, or ops costs were underestimated.

Never treat an estimated "incident reserve" as a verifiable invoice line without historical data. Present scenarios **with and without estimated risk adjustments** for transparent decisions.

## 8. Calculate Break-Even Thresholds Before Buying More Cache

When `O_avoided > 0`, the marginal origin cost needed to break even is:

\[
c_{\mathrm{break-even}}=
\frac{C_{\mathrm{cache\_incremental}}}{O_{\mathrm{avoided}}}.
\]

In our example:

\[
c_{\mathrm{break-even}}=
\frac{\$245}{36\,300\,000}
\approx \$0.00000675/\text{call}.
\]

If actual avoidable origin cost sits below this threshold, caching **loses money on direct spend alone**, unless justified by properly quantified performance or availability benefits.

### Sensitivity Analysis

Holding `O_avoided=36.3M` calls/day and `C_cache=\$245/day`:

| Avoidable Origin Cost / Call (Hypothetical USD) | Daily Savings | Daily Net Benefit |
| ---: | ---: | ---: |
| 0.000002 | \$72.60 | **−\$172.40** |
| 0.000004 | \$145.20 | **−\$99.80** |
| 0.00000675 | \$245.03 (approx.) | **≈ \$0** |
| 0.000008 | \$290.40 | **+\$45.40** |
| 0.000012 | \$435.60 | **+\$190.60** |

At rounded `0.00000675`, a few cents' rounding makes no decision difference. What matters is the **high sensitivity to actual "avoidable origin cost"**.

### What If the Database Cannot Downsize Yet?

Suppose immediate avoidable cash cost is only `0.000002` USD/call because DB instances stay fixed. Direct savings are only **\$72.60/day** against **\$245/day** of cache spend. Keeping the cache may still make sense to protect p99, absorb bursts, or **defer future origin upgrades**, yet document it as a **performance/risk mitigation justification** rather than claiming realized cash savings.

## 9. Isolating the Incremental Value of Adding Caffeine L1 to Redis L2

Suppose the system **already runs Redis** and evaluates adding a Caffeine near cache.

At 40 million reads/day and `h1=65%`, L1 avoids roughly:

\[
40\,000\,000 \times 0.65
=26\,000\,000\ \text{Redis lookups/day}.
\]

Yet those are **not 26 million avoided database queries**. L1's incremental benefits can include:

- Avoiding Redis GET/network/serialization on 26 million reads.
- Relieving a hot Redis shard, potentially deferring adding nodes.
- Cutting read latency and Redis RTT sensitivity.

L1's incremental costs include:

- Caffeine RAM across **every JVM** plus heap/GC pressure.
- Hashing/lookup CPU and object allocations.
- L1 invalidation mechanics, versioning/generations, and dropped-event handling.
- Added operational complexity and risk of stale L1 masking fresher Redis entries.

### Marginal Analysis for L1

Assume **truly avoidable** cash cost per Redis lookup is `0.000001 USD`:

\[
S_{L1}=26\,000\,000 \times \$0.000001
=\$26/\text{day}.
\]

If extra L1 RAM/CPU alone costs \$25/day **with zero extra operational costs**, direct net benefit is ~**+\$1/day**. Add just \$10/day for monitoring, sync, and failure overhead, and net turns **−\$9/day**. These numbers illustrate sensitivity only, not real unit pricing.

If Redis is a fixed cluster that cannot shed nodes and marginal network cost is negligible, that "\$26 savings" may **never appear on any bill**. Real value then lies in p99 or load headroom—validate with load tests rather than calling it cash savings.

## 10. TTL and Update Frequency Shift Both Sides of the Ledger

Short TTL:

- Limits value residency in cache when **invalidation is absent**.
- Raises miss/refresh/origin QPS for frequently read keys.
- Can increase Redis and origin CPU/network/connection-pool load on synchronized expirations.

Long TTL:

- Raises hit probability and reduces origin reads.
- Retains more entries longer, burning more RAM and potentially evicting other hot keys.
- Raises stale-data risk **if invalidation is not guaranteed**, especially across multiple L1s.

### Estimating Refresh Load for Hot Keys

A continuously read hot key whose load time is tiny compared to TTL, with no invalidation, reloads roughly once per TTL window. Across `N` similar hot keys with TTL `T` seconds:

\[
\text{Approximate refresh QPS}\approx\frac{N}{T}.
\]

With 12,000 hot keys and a 120-second TTL, idealized reload load is ~:

\[
12\,000/120=100\ \text{loads/sec}.
\]

This assumes **uniformly hot keys, staggered deadlines, and effective coalescing**. If all keys warm simultaneously or a namespace generation flips at once, thousands of keys miss/refresh together. `N/T` does not model peak bursts.

**Never optimize TTL purely by hit ratio.** For order-checkout pricing, permissions, or stock counts, extending TTL to save money while serving invalid state violates requirements. Separate copy TTL from **business validity**, `sourceVersion`, and invalidation events.

## 11. Write Rates and Invalidation Can Keep Caches "Perpetually Cold"

A frequently mutated namespace may not be worth caching:

1. Key loads into L1/L2.
2. Source commits a new version; invalidator deletes the key.
3. Next request reads origin and refills cache.
4. Another update arrives quickly, invalidating again.

Here, caching may add only:

- An extra network lookup before every origin query.
- Continuous serialize/deserialize and put/evict churn.
- Event/outbox/consumer traffic.
- RAM and CPU for short-lived entries.

Metrics to collect:

| Metric | Meaning |
| --- | --- |
| `updates_per_key_per_minute` by key group | Mutation rate (never put raw keys in labels) |
| `valid_reads_per_write` | How many valid reads reuse an entry after each mutation |
| `cache_entry_lifetime_ms` | Do entries live long enough to pay back write cost? |
| `cache_evictions_by_reason` | Are TTL, capacity, or invalidation driving churn? |
| `fill_to_first_hit_ms` | Are filled entries ever read again? |
| `one_hit_wonder_rate` | Share of entries read once before eviction/invalidation |

If keys mutate constantly, consider **not caching, caching slower-changing aggregates, strict short TTLs per contract**, or dropping a tier. Admission policies can block non-reusable keys from wasting RAM.

## 12. Value Size and Replicas: Remember Replication and Heap

Large values multiply cache costs across:

- RAM for **key + value + metadata**.
- Network on fills/gets/replication/refreshes.
- Serialization/deserialization, compression, and JVM GC.
- Disk/backups/AOF if Redis uses persistence.

### Redis L2 Sizing Example

Suppose:

- `200,000` concurrent entries.
- `1.5 KiB` average measured payload.
- **Estimated** factor of `1.8`x payload covering keys, allocator overhead, and metadata.
- Two physical copies (e.g., primary + one replica per shard), **excluding headroom**.

\[
\begin{aligned}
\text{Logical payload} &=
200\,000\times1.5\ \mathrm{KiB}
\approx292.97\ \mathrm{MiB},\\
\text{Estimated single copy with overhead} &=
292.97\times1.8
\approx527.34\ \mathrm{MiB},\\
\text{Two physical copies} &\approx1\,054.69\ \mathrm{MiB}.
\end{aligned}
\]

This is a **hypothetical budgeting model**, not real Redis telemetry. Replica buffers, fragmentation, client output buffers, fork/backup headroom, and `maxmemory` policies alter real sizing noticeably. Monitor memory **per node**, not just cluster totals.

### Caffeine L1 Sizing Example

If 8 instances each retain 20,000 entries averaging `2.5 KiB` measured for objects/keys/overhead:

\[
8\times20\,000\times2.5\ \mathrm{KiB}
=400\,000\ \mathrm{KiB}
\approx390.63\ \mathrm{MiB}.
\]

This estimates total RAM across **overlapping local copies**. Never compare 390 MiB of Caffeine against 1,055 MiB of Redis and conclude L1 is cheaper if Java RAM forces upsizing compute instances to dodge GC/OOM. Caffeine `maximumSize` bounds **entry count**, not bytes; when sizes vary widely, use `maximumWeight` with a proper weigher and measure real heap.

## 13. Network and Replication Can Shift the Break-Even Point

Caching introduces an extra network hop on misses plus secondary traffic:

```text
API → Redis: GET
Redis → API: serialized value
API → origin: cache miss / refresh
API → Redis: SET new value
Redis primary → replica: replication
Redis → backup/storage: persistence (per config)
```

If APIs and Redis span **different zones or billed network regions**, transfer costs can be steep. If APIs fetch huge values only to extract one tiny field, near caches or smaller projections cut CPU and network.

An approximate byte-sizing formula for `Q` requests returning `V_i` bytes:

\[
B_{\mathrm{read}}\approx
\sum_{i}\text{lookups}_{i}\times
(\text{request bytes}_{i}+\text{response bytes}_{i}).
\]

Real wire traffic also includes protocol framing, TLS, pooling, compression, keys, headers, and replication/write traffic. Measure NIC bytes in/out, cross-AZ/cross-region traffic, and network pricing **against your actual infrastructure**, never random unit rates.

### Multi-Region Caching

Regional caches cut user RTT inside Region A, yet cross-region synchronization, invalidation, and replica lag inflate network and consistency costs. For permission or transaction data intolerant of staleness, regional caches can cost more in correctness protocols than RTT savings—favor authoritative source reads there.

## 14. Latency: Never Substitute Means for p99

Let:

- `p1`: fraction of requests hitting L1.
- `p2`: fraction of requests served by L2 hits, over **all requests**.
- `pO`: fraction hitting the origin; `p1+p2+pO=1`.
- `L1, L2, LO`: **end-to-end durations of each path**, not isolated lookup times.

Mean approximation:

\[
E[L]\approx p_1E[L_1]+p_2E[L_2]+p_OE[L_O].
\]

Example:

| Path | Share | Illustrative Mean Duration |
| --- | ---: | ---: |
| L1 hit | 65% | 0.2 ms |
| L2 hit | 28% | 2.0 ms |
| Origin | 7% | 60.0 ms |

\[
E[L]\approx0.65(0.2)+0.28(2)+0.07(60)
=4.89\ \mathrm{ms}.
\]

Yet **overall p99 cannot be computed as a weighted mean of branch p99s**. With 7% hitting the origin, high percentiles are likely dominated by origin tails, timeouts, and queueing. Measure **end-to-end request** histograms under real load.

### Latency Gains Do Not Automatically Equal Cost Savings

Caching can:

- Pull p99 down from unacceptable levels into SLO compliance.
- Prevent origin CPU/connection exhaustion and cascading failures.
- Serve higher throughput on the same origin hardware.

Even without shrinking today's invoice, these can justify caching. Describe them accurately as **"SLO compliance / headroom gains"** rather than unproven USD savings.

## 15. Correctness and Staleness Are Constraints, Not Bargainable Costs

A cache looks "ultra-economical" if it serves infinite stale copies and never calls the origin—yet it is worthless if data is wrong.

| Data | Cacheable Read Path | Boundary Never to Cross |
| --- | --- | --- |
| Product description | TTL/SWR per policy | Never serve deleted/expired content or wrong tenant |
| Displayed reference price | Conditional, versioned/bounded age | Checkout prices must verify authoritative Pricing |
| Search ranking | Cacheable by generation | Algorithm/index upgrades need proper version/readiness |
| Displayed inventory | Bounded lag with disclaimers | Reservations/deductions require origin transactions |
| Account balance | Only if contract allows on display screens | Never authorize transfers from stale balances |
| Authorization/permissions | Only under strict security policies | Never use cached copies to ignore revoked access |

### Correctness Costs Often Hidden from Bills

- Engineering after-commit invalidation, outbox/CDC, version guards, and race tests.
- Retaining multiple cache generations across rollouts/rollbacks.
- Origin QPS spent reconciling and healing version skew.
- Incidents where Redis deleted an entry yet JVM Caffeine still served stale hits.
- Stampedes after failovers or namespace generation bumps.
- Securing tenant isolation and sensitive payloads.

Sometimes the cheapest overall choice is **not caching a small, critical operation**, avoiding complex protocols to prove correctness.

## 16. Failure Costs and Operating When Caches Break

Redis spares the origin when healthy, yet simultaneously becomes an API dependency.

### Cache Outages Turn Into Origin Load

At `40 million requests/day`, daily average is:

\[
40\,000\,000/86\,400
\approx463\ \text{requests/sec}.
\]

That is a **daily mean**, ignoring peak hours. When Redis L2 fails, L1 misses immediately fall back to the origin. With `h1=65%`, origin fallback load is roughly:

\[
463\times(1-0.65)\approx162\ \text{requests/sec},
\]

**excluding** background refreshes, multi-key requests, and concurrency bursts. If L1 is also cold from a deploy, the origin receives nearly all traffic—far above the healthy 2.8M misses/day.

Verify:

- Does the origin have headroom during Redis timeouts/failovers?
- Do circuit breakers avoid dumping all traffic onto the origin simultaneously?
- Are **bulkheads/semaphores**, bounded queues, and proper timeouts active?
- Are single-flight, backoff, and jitter preventing retry storms?
- Can the API return fallbacks/stale copies **strictly within contract**?
- When caches recover, does warm-up avoid triggering a second load spike?

Never assume "on cache failure just read the DB" if the DB was aggressively downsized thanks to caching. Hardware savings can carry **higher peak-failure risk** that belongs inside capacity decisions.

### Quantifying Risk Responsibly

If translating incident costs into numbers, ground estimates in **observed historical data** (frequency, duration, user impact, remediation effort) with clear uncertainty bounds. Never invent an arbitrary "cost per Redis outage" and treat it as exact math.

Many organizations treat **availability/error budgets** as hard constraints, using TCO solely to choose among compliant architectures.

## 17. Decision Workflow: Add, Optimize, or Remove Caching?

```mermaid
flowchart TD
    A[Pick endpoint and authoritative source] --> B{Does business logic allow caching?}
    B -->|No| X[Read/write authoritative source]
    B -->|Yes| C[Measure workload and baseline]
    C --> D[Estimate valid hits, origin QPS, refreshes]
    D --> E[Estimate avoided costs and cache TCO]
    E --> F{Meets correctness/freshness/SLO?}
    F -->|No| G[Fix policy or skip caching]
    F -->|Yes| H{Net benefit outweighs cost/risk?}
    H -->|Yes| I[Canary, measure, and bounded rollout]
    H -->|No| J[Simplify or keep current setup]
    I --> K[Monitor origin load, latency, staleness, and cost]
```

### Practical Process

1. **Pick a clear workload:** e.g., tenant/locale catalog queries.
2. **Map the existing read path:** CDN, L1, L2, DB buffer pools, or other caches?
3. **Measure traffic and reuse:** requests/key, hot-set shape, read/write ratio, value size, bursts.
4. **Define the contract:** permissions, hard TTL, invalidation, consistency, `sourceVersion`, availability.
5. **Measure baseline:** origin QPS/CPU/I/O, API p95/p99, network, resource allocations.
6. **Trial a minimal cache policy:** TTL, max size, admission, canonical keys, controlled negative cache.
7. **Measure post-canary:** valid hits, actual origin load, refreshes, Redis RTT, JVM heap/GC, version mismatches.
8. **Build the TCO model:** **incremental** infra/staffing spend vs. **genuinely avoidable** origin costs.
9. **Run sensitivity checks:** lower hits, cheaper origin than assumed, skewed traffic, higher writes, Redis faults.
10. **Decide:** expand, keep, trim TTL, exclude cold keys, or drop a tier; prepare rollback switches.

## 18. Quick Java Economic Calculator

This Java 17 snippet is an **illustrative calculator**, connecting to neither Redis nor a DB. It models two tiers at one key/request with no miss coalescing and assumes accurate avoidable-cost inputs from finance telemetry.

```java
public class CacheCostEstimator {
    public record Assumptions(
        long readsPerDay,
        double validL1HitRatio,
        double validL2HitGivenL1Miss,
        long additionalOriginCallsPerDay,
        double avoidableOriginCostUsdPerCall,
        double incrementalCacheTcoUsdPerDay
    ) {}

    public record Result(
        double l1Hits,
        double redisLookups,
        double l2Hits,
        double demandOriginCalls,
        double totalOriginCalls,
        double avoidedOriginCalls,
        double savingsUsdPerDay,
        double netBenefitUsdPerDay,
        double breakEvenCostUsdPerCall
    ) {}

    public static Result estimate(Assumptions a) {
        if (a.readsPerDay() < 0 ||
            a.additionalOriginCallsPerDay() < 0 ||
            a.validL1HitRatio() < 0 || a.validL1HitRatio() > 1 ||
            a.validL2HitGivenL1Miss() < 0 ||
            a.validL2HitGivenL1Miss() > 1 ||
            a.avoidableOriginCostUsdPerCall() < 0 ||
            a.incrementalCacheTcoUsdPerDay() < 0) {
            throw new IllegalArgumentException("Invalid assumptions");
        }

        double reads = a.readsPerDay();
        double l1 = reads * a.validL1HitRatio();
        double redis = reads - l1;
        double l2 = redis * a.validL2HitGivenL1Miss();
        double originDemand = redis - l2;
        double originTotal =
            originDemand + a.additionalOriginCallsPerDay();

        // Baseline assumption: identical workload calls origin once per read.
        double avoided = reads - originTotal;
        double savings =
            avoided * a.avoidableOriginCostUsdPerCall();
        double net = savings - a.incrementalCacheTcoUsdPerDay();
        double breakEven = avoided > 0
            ? a.incrementalCacheTcoUsdPerDay() / avoided
            : Double.POSITIVE_INFINITY;

        return new Result(l1, redis, l2, originDemand,
            originTotal, avoided, savings, net, breakEven);
    }

    public static void main(String[] args) {
        Assumptions a = new Assumptions(
            40_000_000L, 0.65, 0.80, 900_000L, 0.000008, 245.0
        );
        Result r = estimate(a);
        System.out.printf("Origin calls/day: %.0f%n", r.totalOriginCalls());
        System.out.printf("Avoided calls/day: %.0f%n", r.avoidedOriginCalls());
        System.out.printf("Net USD/day: %.2f%n", r.netBenefitUsdPerDay());
        System.out.printf("Break-even USD/call: %.8f%n",
                          r.breakEvenCostUsdPerCall());
    }
}
```

Expected output for the inputs:

```text
Origin calls/day: 3700000
Avoided calls/day: 36300000
Net USD/day: 45.40
Break-even USD/call: 0.00000675
```

**Constraints to preserve in reports:**

- `additionalOriginCallsPerDay` covers refreshes/warm-up/retries/reconciliation **without double counting**; with single-flight or batching, plug in measured origin command counts.
- `readsPerDay` assumes a baseline of one origin call per read; real baselines may differ.
- `avoidableOriginCostUsdPerCall` must reflect **reducible spend**, not fixed DB bills divided by requests.
- `incrementalCacheTcoUsdPerDay` must be relative to the baseline—never count pre-existing Redis spend when evaluating adding L1 alone.
- The calculator uses `double` for approximate analysis; never use it as an accounting ledger or official billing substitute.
- If `avoided <= 0`, caching saves zero origin calls and per-call break-even is meaningless; revisit your baseline.

## 19. Experiments: Measuring Before and After Honestly

A cache A/B or canary is valid only when observed differences stem **from cache policy**, not mismatched traffic or deployments.

### Minimal Experiment Design

| Phase | Action | Purpose |
| --- | --- | --- |
| **Baseline** | Measure across days, normal and peak hours | Understand origin, traffic, latency, and spend beforehand |
| **Canary** | Enable cache on subset of instances/traffic, matching tenants/types | Controlled comparison limiting blast radius |
| **Warm phase** | Explicitly separate cold vs. warm and eviction counts | Avoid reporting fresh-warm hits as steady state |
| **Steady state** | Measure across full TTL, update, and invalidation cycles | Capture true refresh and origin load costs |
| **Failure drill** | Simulate Redis timeouts, shard failovers, cold caches | Verify origin survives fallbacks |
| **Rollout** | Expand incrementally with L1/L2 bypass switches ready | Bound risk and preserve abort triggers |

**Avoid unintentional shadow traffic doubling origin load.** If a canary runs the new cache path while simultaneously reading the origin to diff every response, the test inflates the exact origin cost it tries to measure. Use sampling, test data, or capped verification ratios, and account for verification overhead.

### Sample Per-Request Log/Metric Fields

```text
cache_layer_served = L1 | L2 | ORIGIN | FALLBACK
cache_valid_hit = true | false
origin_call_reason = MISS | REFRESH | WARMUP | RECONCILE | RETRY
source_version = <version if present>
cache_version = <version if present>
cache_age_ms = <age since successful load>
latency_ms = <end-to-end>
payload_bytes = <measured size>
```

These fields are an **observability schema**, not fixed standard metric names. Never put unbounded cache keys, `userId`, `productId`, or `sessionId` into metric labels; stick to low-cardinality namespaces, endpoints, tiers, tenant tiers, and miss reasons. Use sampled traces/logs with PII protections for per-key debugging.

## 20. Operational Metrics Comparing Cost vs. Benefit

| Metric / Data | Question It Answers |
| --- | --- |
| `eligible_reads_total` by endpoint/cache | How many requests can leverage caching? |
| `l1_valid_hit_ratio` | How many requests are validly served by Caffeine L1? |
| `l2_hit_ratio_given_l1_miss` | Is Redis still effective on L1 misses? |
| `origin_calls_by_reason` | How many origin calls come from misses/refreshes/retries/reconciliation? |
| `source_cpu/io/connection_pool` | Did query reduction actually free origin resources? |
| `api_latency_p50/p95/p99` | Did caching improve user tail latency? |
| `redis_latency_p95/p99`, `redis_qps_by_node` | Are any Redis shards hot or network-delayed? |
| `redis_memory_used/fragmentation/evictions` | Is L2 under-provisioned or over-provisioned? |
| `caffeine_size/estimated_weight` | Per-instance working set and L1 RAM |
| `jvm_heap_used/gc_pause_p99` | Is near-caching straining heap/GC? |
| `value_serialized_bytes` | Are keys/values abnormally large? |
| `refresh_success/fail/retry` | Cost and load spent maintaining freshness |
| `invalidation_lag_p95/p99` | How fast do stale copies clear the read path after commit? |
| `stale_response_rate/version_mismatch` | Is caching saving money by serving invalid versions? |
| `cache_unavailable/fallback_origin_qps` | Does Redis failure overload the origin? |
| `infrastructure_cost_by_service` | Real spend on Redis, JVM, network, and monitoring |
| `avoidable_origin_cost` | Which origin costs were provably cut or deferred? |

A dashboard showing only "99% Redis hit" without **origin load, stale rate, p99, and cost baseline** cannot support financial decisions. Likewise, "DB CPU down 50%" must connect to actual instance downsizing, headroom, or traffic trends.

## 21. Common Cache Costing Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Multiplying **hit ratio × DB bill** | Ignores cheap vs. expensive queries and fixed vs. marginal costs | Measure avoided origin queries and genuinely reducible spend |
| Adding L1 and L2 hit ratios directly | Different denominators | Use `h1 + (1−h1)h2` |
| Omitting refreshes/warm-ups | Caches still read the origin outside miss paths | Track `origin_calls_by_reason` |
| Pricing only Redis primaries | Omits replica RAM, backups, network, on-call | Build full-cluster/provider TCO |
| Ignoring Caffeine RAM | Assumes L1 is free because "JVM already exists" | Measure heap/GC and instance upsizing costs |
| Raising TTL regardless of staleness | Technical gains rely on invalid data | Enforce correctness/freshness as hard constraints |
| Measuring mean and inferring p99 | Percentiles do not sum linearly | Measure end-to-end histograms on real workloads |
| Measuring warm-only and skipping cold starts | Deploys/failovers cause miss bursts | Test warm-up, faults, and scale-out |
| Ignoring cold-key costs | One-off keys waste RAM and CPU | Use admission, size caps, hot-set segmentation |
| Forgetting multi-AZ/network Redis fees | Replication and transfer can be expensive | Measure wire bytes, topology, and real deployment rates |
| Over-downsizing the database | Cache outages trigger origin storms | Define and preserve degraded-mode capacity |
| Claiming fixed origin savings | Monthly bills cannot shrink right away | Separate headroom/upgrade deferral from cash savings |
| Running unthrottled shadow verification | Measurement itself doubles origin load | Sample, cap concurrency, and report test overhead |
| Ignoring auth bugs or lost invalidations | One wrong hit can cost more than many good hits | Verify versions, origin checks, and fault tests |

## 22. Testing Performance and Cost Under Adverse Scenarios

Load tests limited to warm cache hits paint an unrealistically rosy picture. Test suites need:

1. **Uncached baseline:** measure origin QPS/CPU/p95/p99, connections, network, and real cost.
2. **Warm L1, warm L2:** confirm L1 hits skip Redis and L2 hits skip origin.
3. **Cold start:** clear L1, then clear both L1/L2; check origin QPS, tail latency, and warm-up duration.
4. **Synchronized TTL expiry:** expire many keys together; measure refresh concurrency, single-flight, and retries.
5. **Write-heavy/invalidation:** mutate one key group constantly; measure fill-to-first-hit and churn.
6. **Hot Redis shard:** skewed keys/big tenants; check p99, per-shard CPU, and hash-tag policies.
7. **Redis timeouts/failover:** verify capped fallback origin QPS and valid stale handling.
8. **Caffeine GC pressure:** raise L1 size/weight, measure heap/RSS and p99 GC pauses.
9. **Stale refill race:** reader loads v7, writer commits v8 and invalidates, reader puts late; guards must reject v7.
10. **Replica lag:** read replica returns v7 while primary holds v8; never treat v7 refresh as valid when v8 is required.
11. **Canary rollback:** disable L1 → watch Redis QPS; disable Redis → watch DB QPS; verify downstream capacity.
12. **Tenant isolation:** same ID across tenants must return distinct values; never cut costs with context-free keys.
13. **Negative caching:** flood missing IDs, then create records; ensure old NOT_FOUND clears promptly.
14. **Undersized cache:** induce heavy evictions as hits drop; see if saving RAM costs more at the origin.
15. **Operational resilience:** fault outbox/invalidation consumers, measure backlog, commit-to-invalidation lag, and extra origin load.

### PASS / FAIL Criteria Table

| Dimension | PASS Condition |
| --- | --- |
| Correctness | Never serves entries rejected by permissions, hard deadlines, or contract version floors |
| Latency | API p95/p99 meets SLO under normal **and** peak traffic |
| Origin protection | Origin QPS/CPU drops as projected; no fallback miss storms on failure |
| Capacity | Redis/heap/GC stay within budget with headroom |
| Economics | Incremental cache cost and genuinely avoidable origin cost align over identical windows |
| Reliability | Can fail over, bypass, or roll back without breaking business invariants |
| Operational clarity | Dashboards clearly trace miss, invalidation, and refresh causes |

## 23. Hands-On Exercise: Should We Buy Redis and Caffeine?

An e-commerce platform runs 10 API instances. Product and catalog reads receive **40 million requests/day**. Currently those endpoints query the DB directly; the team evaluates adding Redis L2 and Caffeine L1.

Exercise assumptions:

| Parameter | Assumed Value |
| --- | ---: |
| Cache-eligible reads/day | 40,000,000 |
| Valid Caffeine L1 hit ratio | 65% |
| Valid Redis L2 hit ratio over L1 misses | 80% |
| Origin calls from refresh/warm-up/retry/reconcile | 900,000/day |
| Genuinely avoidable origin cost | \$0.000008/call |
| Total incremental Redis + L1 + network + ops + risk cost | \$245/day |
| Target L1 entries / instance | 20,000 |
| Estimated size per L1 entry | 2.5 KiB |

**Tasks:**

1. Calculate **Caffeine L1 hits**, **Redis GETs**, **Redis hits**, and **origin misses**; explain why 65% and 80% cannot be added.
2. Calculate total origin calls after adding caches, including 900,000 background calls, then compute avoided origin calls.
3. Calculate daily avoided origin cost, incremental TCO, and daily net benefit.
4. Calculate `c_break-even`; swap avoidable origin cost to `\$0.000004`/call and check whether the conclusion reverses.
5. If the database is a fixed cluster **that cannot downsize**, does "query savings" automatically turn into cash invoice reductions?
6. Compute theoretical L1 RAM across 10 instances from the stated entry size; list additional overhead/GC/headroom metrics to measure.
7. If Redis L2 fails while L1 still hits 65%, how many daily reads fall onto the origin under a simple model? What risks appear at peak?
8. Why can system p99 not be calculated by averaging the three tiers' p99s? Which histogram should be measured?
9. If Catalog updates 10,000 product descriptions simultaneously, how can invalidation raise costs? Propose single-flight/warm-up mitigations.
10. Design a one-week canary covering peak traffic, cold starts, fault drills, and metrics for finance, freshness, QPS, memory, and GC.
11. If adding L1 cuts Redis GETs yet raises GC p99 without allowing Redis shard reductions, should you keep L1 solely for its high hit ratio? Propose decision criteria.
12. For Checkout, why should prices never be finalized directly from cached copies merely to save Pricing queries?

**Hint:** 26M L1 hits, 14M Redis GETs, 11.2M Redis hits, 2.8M demand origin misses. Total origin calls including 0.9M background = 3.7M; avoided = 36.3M. At `\$0.000008`/call, origin benefit is `\$290.40`/day and net benefit is `\$45.40`/day under assumptions. When origin capacity cannot downsize, separate **actual invoice reduction** from **improved headroom/latency**.

## 24. Decision Checklist

- [ ] Baseline reflects the real running system, not an obsolete imaginary setup.
- [ ] Identified authoritative sources, cache-eligible endpoints, and data boundaries forbidding staleness.
- [ ] L1/L2 hit ratios use accurate denominators and count **valid hits** only.
- [ ] Origin QPS includes misses, refreshes, warm-ups, reconciliation, retries, and single-flight effects.
- [ ] Origin queries are segmented by class/cost instead of using an arbitrary flat average.
- [ ] Proved **avoidable origin spend**, not merely lower CPU on a fixed-price cluster.
- [ ] Cache TCO covers Redis, replicas, JVM RAM/GC, network, monitoring, maintenance, and risk.
- [ ] Avoided double-counting provider costs bundled into managed nodes.
- [ ] Calculated break-even and sensitivity across traffic, hit rates, TTL, origin cost, freshness, and invalidation rate.
- [ ] Sized RAM per node/instance including payloads + overhead + replication + headroom.
- [ ] Tested end-to-end p95/p99 rather than estimating percentiles from means.
- [ ] Guarded against stale refills, lagging replicas, post-commit invalidation races, and multi-instance faults.
- [ ] Ensured cache failures cannot crash the origin via unbounded fallbacks.
- [ ] Canary includes a control group, cold/warm phases, bursts, and safe real/simulated faults.
- [ ] Measured version mismatches, stale responses, invalidation lag, and tenant isolation.
- [ ] Decided to keep, tune, or drop caches based on **net value + correctness/SLO constraints**, not hit ratio alone.
- [ ] Prepared rollback/bypass switches for L1 or L2 and sized downstream layers to handle disabling cache.

## Conclusion

**Caching creates operational value only when origin-load reduction and service-quality gains outweigh the total cost of owning redundant copies.** High hit rates do not automatically save money: you must properly model Caffeine/Redis tiers, remaining origin reads from refreshes and retries, truly reducible origin spend, memory/replication/network, GC, and operational toil. Break-even formulas provide a starting guide, while canaries, fault drills, and latency/origin-QPS measurements prove real-world payoff. Above all, never buy performance with wrong data: TTLs, invalidation, versioning, authorization, and authoritative source decisions must always satisfy the business contract.
