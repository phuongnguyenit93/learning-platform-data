# Formulating Assumptions, Risks, and Experiment Questions to Verify

When designing a NoSQL-backed system, statements like “the data is huge,” “traffic is mostly reads,” “we need low latency,” or “the database scales horizontally” are **insufficient to decide data models, partition keys, node counts, indexes, and consistency levels**. Those statements must be translated into **verifiable assumptions**, **concrete risks**, and **experiment questions with clear pass/fail criteria**.

Within the **Workload and Data Requirements** topic, the goal of this step is turning gaps in understanding into an evidence-gathering plan. A NoSQL design only makes sense when aligned with **real queries, data distribution, traffic volume, growth rate, correctness rules, and operational conditions**.

> Running example: a retail platform plans to store product documents in a NoSQL database. The app reads product details by ID, filters by category, updates prices, and serves shoppers. Numbers in this lesson are **illustrative assumptions for designing experiments**, not capabilities or default limits of MongoDB, DynamoDB, Cassandra, or any specific product.

## 1. Distinguishing Requirements, Facts, Assumptions, Hypotheses, and Risks

These concepts are related yet not interchangeable.

| Information Type | Meaning | Example in a NoSQL System |
| --- | --- | --- |
| **Requirement** | What the system must achieve, set by business or operations | 99% of product detail requests respond within 400 ms under peak load |
| **Observed fact** | Measured data with source and time window | 14-day logs show ~72% of requests are lookups by ID |
| **Assumption** | Something temporarily treated as true to move design forward | Over the next 6 months, the read/write mix will not shift significantly |
| **Testable hypothesis** | Specific prediction with conditions and refutation criteria | With 8M docs and 9,000 req/s, Config A keeps p99 under 400 ms |
| **Risk** | Event/condition that can derail targets if it occurs | A “hot” key group overloads one partition despite low cluster-wide CPU |
| **Experiment question** | What must be measured or observed to make a decision | When 70% of reads hit 1% of product IDs, how do p99 and per-partition load change? |

A risk typically originates from an **unverified assumption**, yet not all assumptions carry equal danger. For instance, misestimating product-name length by 10% matters little; misassuming key distribution can choke a partition even after doubling node count.

### 1.1. Write Assumptions So They Can Be Falsified

Vague assumption:

> Users mostly look up products by ID; the system will probably be fast.

Better assumption:

> During peak hours, at least 70% of product read requests are lookups by ID; traffic to the top 1% most popular keys does not exceed 30% of total reads. This will be verified against query logs from the past 14 days and traffic traces representative of promotional sales.

The first statement gives no way to verify. The second specifies **units, scope, time window, data source, and falsification conditions**.

A testable hypothesis should take the form:

**Under conditions X, using approach Y, the system achieves metric Z within threshold T; if not, revisit decision D.**

Example:

> With 8 million products, sale-like skewed key distribution, 9,000 req/s for 10 minutes, and 10% writes, sharding by `productId` keeps API p99 under 400 ms, error rate below 0.1%, and no partition sustained at resource limits beyond the allowed window. If this fails, revisit key distribution, caching, or partitioning design before adding more nodes.

You do not need to assign an exact mathematical probability to every risk. Where historical data is missing, mark **unknown** explicitly and prioritize testing by potential impact.

## 2. Gathering Baseline Assumptions from Requirements and Workload

Before testing, know what you are simulating. Build a **workload profile** covering the following areas.

### 2.1. Data Volume and Shape

- **Initial entity counts:** How many products, users, orders, and events?
- **Record sizes:** Average, p95/p99, maximum; distribution of long/short fields, nested arrays, and attachments.
- **Key cardinality:** How many distinct keys exist, and do any keys receive disproportionate traffic?
- **Relationships and queries:** Is data read by ID, multi-attribute filters, relationship traversal, full-text search, or aggregations?
- **Lifecycle:** Which records mutate frequently, which are immutable, and which expire or move to cold storage?
- **Growth:** New records/day, size growth over time, retention policies, and deletion rules.

Example: **8 million documents × 2 KiB average ≈ 15.3 GiB of raw data** (8,000,000 × 2,048 bytes). This is only a rough baseline before adding **indexes, metadata, replication, logs, free-space headroom, compaction, and growth**. Never treat raw data size as a forecast of actual disk footprint or required RAM.

Nor does a 2 KiB average document describe the whole system if a few documents carry multi-megabyte history arrays. Always inspect the tail of the size distribution.

### 2.2. Access Paths and Request Distribution

Measuring total RPS (requests per second) is only step one. Know **how many database operations each request type triggers**:

| API Operation | Assumed Share at Peak | At 9,000 req/s | Data Access to Inspect |
| --- | ---: | ---: | --- |
| View details by ID | 70% | 6,300 req/s | Point read; cache hit/miss; response size |
| Filter by category & attributes | 15% | 1,350 req/s | Indexes, selectivity, sorting, pagination |
| Update product / price | 10% | 900 req/s | Conditional writes, single-record contention, replicas |
| Full-text search | 5% | 450 req/s | Separate search index if any; freshness after updates |

These percentages represent a **sample API mix**, not a default claim that one request equals one query. A single API might call multiple stores, scan multiple partitions, retry, or trigger derived updates. Measure or derive actual DB call counts from real traces.

Key questions to ask:

- **How high do average, p95, and peak climb?** A 1-minute spike differs vastly from a 1-hour sustained peak.
- **Is traffic skewed?** Perhaps 1% of products attract 70% of views during a livestream.
- **Concurrency and arrival rate:** How many requests are queued/in-flight, and how many arrive per second?
- **Do background tasks run concurrently?** Backfills, exports, TTL sweeps, CDC, reindexing, and backups compete for CPU/I/O with online traffic.
- **Do retries amplify load?** Failed requests can trigger more DB calls than successful ones.
- **Does load arrive across multiple geographies?** Network RTT and regional read rules can dictate data placement.

### 2.3. Correctness, Latency, and Recovery Requirements

Beyond speed, state what may be stale and what must never break:

- **Consistency:** Must a user who just updated a price immediately see it on read? Which source supplies locked-in prices at checkout?
- **Transactions and concurrent writes:** Must updates prevent lost writes, inventory oversells, or duplicate orders?
- **Durability:** Under current settings, under which failure scenarios could an API-acknowledged write be lost?
- **Availability:** When a node, zone, or network link fails, does the system pause writes, reject reads, or serve stale reads?
- **SLOs:** p95/p99 latency bounds, sustained throughput, error rates, replication/indexing lag.
- **Recovery:** Concrete values for RPO (acceptable data loss) and RTO (target recovery time).

**You cannot validate a “fast and reliable” system without knowing how fast, at what load, and what counts as failure.**

## 3. Assumption Register: Separating What Is Known from Unknown

Keep an **assumption register** alongside the design document. Each row should include at minimum: ID, assumption, source, confidence, impact if wrong, verification test, owner, and status.

| ID | Assumption to Verify | Current Evidence | Consequence if Wrong | Verification Method |
| --- | --- | --- | --- | --- |
| A01 | ≥ 70% of requests are point reads | Normal-week logs | ID-first data model struggles on filter/search queries | Trace requests on both normal and sale days |
| A02 | Top 1% popular keys receive ≤ 30% of reads | No statistics yet | Hot partitions, sharp p99 spikes | Measure ID distribution and run skewed-key workload |
| A03 | Average doc 2 KiB, p99 < 32 KiB | Staging sample data | Underestimated storage and network bandwidth | Capture real document size histogram |
| A04 | Cache achieves ≥ 85% hit ratio after warm-up | Estimate | Primary DB takes heavier read load than planned | Measure hit/miss and test cold cache |
| A05 | Search sync lag < 5 seconds normally | Unmeasured | Shoppers see stale search results | Measure time from commit until search shows updated doc |
| A06 | Dataset restores within committed RPO/RTO | Paper backup policy only | Data loss or downtime exceeds targets | Restore backup in isolated environment and reconcile data |

**Sources** can be production logs, simulations, product specs, operational history, or expert estimates—each with different confidence. Record small-scale test results strictly within their tested scope; never extrapolate them to production capacity if data, topology, and networking differ greatly.

Record a **verification date or re-validation trigger**. An assumption valid at 100,000 customers may break at 10 million customers, new regions, or flash-sale campaigns.

## 4. From Assumptions to a Risk Map

Risks are more than “NoSQL is slow.” Describe each risk as **cause → symptom → impact → detection → mitigation**.

| Risk Category | Concrete Scenario | Observable Signals | Experiment / Mitigation |
| --- | --- | --- | --- |
| **Hot partition key** | Many requests hit the same partition or a few keys | Rising p99, throttling, one node/partition saturated while others sit idle | Replay skew, measure per-partition load; revisit keys, sharding, or cache |
| **Missing index** | Filter/sort queries scan excessive documents | Read amplification, CPU/I/O growing with dataset size | Inspect query plans, benchmark at realistic scale; add access-aligned indexes |
| **Over-indexing** | Every write updates many secondary indexes | Rising write latency, storage footprint, and write cost | Compare write throughput and storage across index variants |
| **Bloating documents** | Nested arrays grow unboundedly | Heavy update I/O, slow serialization, hitting doc size caps | Generate realistic size tails; split structures when needed |
| **Over-optimistic caching** | Low cache hit rate or cache outage | Read spike hitting primary, cascading timeouts | Disable cache in controlled test; test fallbacks, rate limits, warm-up |
| **Consistency mismatch** | Stale reads yield wrong prices or bookings | Read-after-write failures, version conflicts | Test concurrent writes, failovers, and real read consistency modes |
| **Lagging replication/CDC** | Consumers fall behind writes or hit retry loops | Rising lag, incomplete projections, growing queues | Spike/soak tests, consumer restarts, replays, source reconciliation |
| **Duplicates / out-of-order** | Re-sent or reordered events | Double-counting, projections overwritten by older versions | Inject duplicate/out-of-order events; verify idempotency |
| **Topology changes** | Rebalance, failover, or scale-out under heavy load | Tail latency spikes, shrinking cluster headroom | Rehearse node additions/removals and component faults |
| **Rising storage & cost** | Replicas, indexes, logs, egress, and backups exceed budget | Storage/throughput/bill growing faster than raw data | Model multiple growth scenarios; measure resource cost per load unit |
| **Unusable backups** | Backups succeed yet restores fail or take too long | Missed RPO/RTO despite having backups | Run restore drills, time recovery, verify data integrity |

### 4.1. Prioritize by Impact, Uncertainty, and Reversibility

Early on, avoid inventing fake precision probabilities for risks. Use a qualitative triage matrix:

- **High impact:** Loss of acknowledged data, wrong inventory, data leaks, unrecoverable state, missed checkout SLOs.
- **High uncertainty:** No trustworthy measurements yet, or assumptions tied to unpredictable user behavior.
- **Hard to reverse:** Changing partition keys, identity schemes, consistency contracts, or running massive data migrations.

Prioritize testing risks that combine **high impact, low evidence, and hard reversibility once in production**. Tuning a cache can wait if easily changed; picking the wrong partition key can force painful data migrations and downtime.

## 5. Formulating Experiment Questions Answerable with Numbers

A strong question specifies target, conditions, metrics, and decision action.

| Under-Specified Question | Testable Experiment Question |
| --- | --- |
| Is NoSQL fast? | With 8M records, 6,300 point reads/s, and 900 writes/s, what are API and DB p95/p99? |
| Does it scale horizontally? | Scaling from N to 2N nodes under identical key skew, how much do throughput and p99 improve vs. cost? |
| Is sharding balanced? | With 70% traffic on 1% of keys, what is the busiest partition’s load vs. median? |
| Does caching help? | At 0%, 50%, and 85% hit ratios, how do primary load, API p99, and error rates shift? |
| Are updates consistent? | After an acked write, how soon do replica/search reads return new data; which actions must hit primary? |
| Can it survive faults? | Losing one node at peak load, how long until service recovers and are any acked writes lost? |
| Does data growth hurt? | With 10× data at constant req/s, which filter queries, indexes, and maintenance jobs degrade? |

Define **pass thresholds** and **failure actions** before running tests. Setting thresholds after seeing results turns testing into confirmation bias.

### 5.1. Experiment Specification Template

~~~yaml
experimentId: EXP-HOT-KEY-01
decision: "Is partitioning by productId safe enough for sale traffic?"
assumption: "A tiny subset of productIds may absorb most reads"
hypothesis: >
  At 9,000 API requests/s with 70% of reads hitting 1% of productIds,
  the chosen config keeps API p99 <= 400 ms and errors < 0.1%.
environment:
  datasetRecords: 8000000
  datasetDistribution: "sizes, categories, and hotness matching production"
  topology: "specify nodes, machine types, replicas, network, and region"
  client: "specify load generator, connection pool, and timeouts"
workload:
  pointReadPercent: 70
  filteredReadPercent: 15
  updatePercent: 10
  fullTextSearchPercent: 5
  peakRequestsPerSecond: 9000
  peakDurationMinutes: 10
  keySkew: "70% of point reads on 1% of keys"
measure:
  - "offered RPS and achieved RPS"
  - "p50/p95/p99 end-to-end latency"
  - "error rate and timeouts"
  - "throttling, saturation, per-node/per-partition load"
  - "CPU, memory, I/O, network, and queue depth"
passCriteria:
  p99ApiMillisecondsMax: 400
  errorRatePercentMaxExclusive: 0.1
nextIfFail: "Revisit key distribution, caching, access patterns, and partitioning"
~~~

This is an **experiment specification template**, not a runnable config for a specific tool. Implement matching realistic load and specify **which endpoints**, error filters, percentile math, and measurement windows apply. The 400 ms and 0.1% thresholds merely illustrate pre-committed criteria; real targets must come from your system’s requirements.

## 6. Designing Experiments That Isolate Root Causes

### 6.1. Generate Realistic Data, Not Just Large Row Counts

A dataset of “8 million identical records with uniform random keys” produces misleadingly pretty numbers if production features:

- One category with millions of products and another with dozens.
- Null values, sparse fields, long attribute lists, and huge outlier documents.
- A few accounts or merchants driving abnormally high traffic.
- Recent records read far more frequently than older ones.
- Queries with varied filter combinations, selectivities, and pagination depths.

Synthesize or anonymize datasets preserving **size histograms**, **cardinality**, **key skew**, **missing-field rates**, **filter selectivity**, **field correlations**, and **ingestion rates** close to production. If real data is unavailable, run multiple boundary scenarios and mark them clearly as assumptions.

### 6.2. Model Traffic with Realistic Arrival Pacing

Distinguish:

- **Offered load:** Requests/sec the load generator attempts to send.
- **Achieved throughput:** Requests/sec the system actually completes.
- **Concurrency:** Simultaneous requests currently executing or queued.
- **Latency:** Wait time per request, including or excluding network depending on probe location.

Past saturation, throughput plateaus, queues lengthen, and latency climbs. A **closed-loop** load generator waits for each reply before issuing the next request, inadvertently throttling itself when the backend slows down; resulting charts showing “fewer requests, acceptable latency” do not prove the system handles external demand. To measure incoming-traffic capacity, consider an **open-loop** model that tracks delayed or rejected requests and avoids *coordinated omission* distortion.

Per request, record operation type, target key/partition, scheduled vs. actual send time, success/failure outcome, elapsed duration, and retry metadata. Capture both **client-side timing** and database-side metrics to separate bottlenecks across networking, connection pools, app servers, and storage.

### 6.3. Experiment Scenario Matrix

| Scenario | What Changes | Goal |
| --- | --- | --- |
| **Baseline** | Fixed data, indexes, and topology; normal load | Establish baseline latency, throughput, and resource usage |
| **Ramp** | Gradually step up req/s until SLOs break | Find saturation point and safe capacity rather than peak burst alone |
| **Spike** | Sudden surge modeled on flash sales | Inspect queues, connection pools, throttling, and post-peak recovery |
| **Hot key / partition** | Keep total req/s constant; increase key skew | Expose localized bottlenecks hidden behind cluster averages |
| **Data growth** | Scale documents 1×, 3×, 10× | Measure impact on indexes, filter queries, storage, and maintenance |
| **Index alternatives** | Compare candidate index designs | Trade off read latency, write throughput, and disk footprint |
| **Cache cold / failure** | Cold cache, low hit ratio, or cache outage | Measure primary DB resilience and fallback paths |
| **Soak** | Sustain representative load for hours | Catch memory leaks, compaction stalls, queue buildup, and latency drift |
| **Failure / failover** | Inject component faults in authorized environments | Check error spikes, consistency, recovery, and RTO compliance |
| **Rebuild / restore** | Restore from backup or rebuild projections/indexes | Validate runbooks, duration, and data integrity |

Not every test runs simultaneously. To isolate one decision’s impact, **hold other variables as steady as possible**. When indexes, caches, and workloads interact, run controlled factorial combinations instead of drawing conclusions from one isolated run.

### 6.4. Prepare and Document for Reproducibility

A benchmark run is useful only when others know the exact conditions behind the numbers:

1. Record database, driver, OS, instance/CPU/RAM/disk types, network, shard/replica configs, and component placement.
2. Record dataset snapshot/seed, size, indexes, cache state, warm-up timing, and whether background traffic existed.
3. Record load-generator code/commit, operation mix, key distribution, timeouts, retries, connection pools, and client counts.
4. Repeat runs enough times to detect random variance. Never report only the single best run.
5. Align timestamps and scopes; exclude warm-up periods from SLO evaluation windows.
6. Archive raw outputs/histograms, resource graphs, and error logs for later review.

Verify **the load generator itself is not the bottleneck**. If load clients hit 100% CPU, saturate network NICs, or exhaust ephemeral sockets, measurements reflect client limits rather than database capacity.

## 7. Measuring What Actually Determines Success

### 7.1. Never Substitute Average Latency for p99

Suppose 99 requests finish in 20 ms and 1 request takes 2,000 ms. The average is only ~39.8 ms, yet a subset of users waits far too long. Thus:

- **p50** captures median experience.
- **p95/p99** exposes the slow tail, crucial when requests fan out across multiple services.
- **Max** helps investigation though it is sensitive to sample counts and outliers.
- **Error / timeout rates** must accompany latency; excluding timed-out requests from percentiles creates artificially rosy metrics.

In distributed systems, API p99 rarely equals single-query p99. APIs also pay for network hops, app logic, caching, multiple DB calls, and queues.

### 7.2. Minimal Observability Suite

| Layer | What to Observe | Question Answered |
| --- | --- | --- |
| Client / API | Offered/achieved RPS, concurrency, latency histograms, 4xx/5xx, timeouts, retries | Do users receive accurate results on time? |
| Database | Read/write throughput, query latency, scanned/returned ratios, slow queries, index usage | Which workload degrades queries or writes? |
| Partition / node | CPU, RAM, disk IOPS/latency, network, queues, throttling, key distribution | Is there local saturation or load skew? |
| Replication / stream | Replication lag, CDC/consumer lag, backlog, replay failures | Are replicas and derived stores keeping up? |
| Cache | Hit/miss, evictions, memory, response latency, fallback rate | Is the cache truly offloading primary? |
| Capacity / cost | Data + indexes + replicas + logs, write volume, request units, backup/egress | Is the design viable as data and traffic grow? |
| Correctness | Lost updates, duplicates, stale reads, invariant violations, record reconciliation | Is the system fast yet returning wrong answers? |

Plot metrics along a **shared timeline**: at the exact second p99 jumped, which partition hit I/O limits, did queues lengthen, and did cache hit rates drop? Time correlation reveals suspects, though controlled isolated tests remain necessary to confirm causality.

### 7.3. Safe Operating Capacity Differs from Maximum Capacity

If a system hits 12,000 req/s for one minute right before errors surge, that **does not mean** you should run production at 12,000 req/s. Reserve headroom for:

- Unforecasted bursts, retry storms, and shard rebalancing.
- Node/replica loss, leader elections, or repair tasks.
- Organic data growth, new campaigns, backups, and compaction.

**Headroom** is the buffer between operating load and the point where SLOs start breaking. Size headroom around recovery needs and real traffic volatility; no single fixed percentage fits all NoSQL systems.

## 8. Verifying Correctness and Failure Assumptions

Evaluating NoSQL solely on throughput misses the gravest failure mode: **returning success while corrupting business state**.

### 8.1. Testing Concurrent Writes

Scenario: two staff members edit a product’s price starting from version 7.

~~~text
T0: Price = 1,490,000, version = 7
T1: Client A reads version 7
T2: Client B reads version 7
T3: Client A writes price 1,390,000 conditioned on version = 7 → succeeds
T4: Client B writes price 1,590,000 conditioned on version = 7 → must be rejected or resolved as a conflict
~~~

Tests must verify **real behavior of drivers, write statements, consistency/transaction configs, and API logic**—never assume that because a database advertises a feature, the app automatically uses it properly.

Related questions include:

- Can two concurrent requests reserving the last unit of stock both succeed?
- Can a retried checkout create two orders?
- When a connection drops after DB commit but before the client receives the reply, can the app retry safely?
- Do replica reads right after a write satisfy read-your-writes?
- After failover, do any acknowledged writes vanish? Does that match configured durability?

### 8.2. Testing Replicas and Derived Stores

When caches, search indexes, or read models exist, distinguish:

**Primary write succeeded** ≠ **every replica and view is updated**.

A freshness test can write records with versions and timestamps, then measure when each read path observes that version. Report p50/p95/p99 visibility lag distributions and any dropped events—rather than writing “eventual consistency works.”

For consumers, deliberately inject duplicate events, out-of-order events, dropped connections, and restarts to test **idempotency, checkpoints, replays, and reconciliation**. Behavior must match event semantics: for delta increment/decrement events, a naive “accept if version is higher” rule fails if intermediate versions were skipped.

### 8.3. Testing Recovery

Assuming “nightly backups keep us safe” proves neither RPO nor RTO. Run bounded recovery drills:

1. Note the latest backup timestamp and subsequent write state.
2. Restore into an isolated environment and measure elapsed time until data verification completes.
3. Reconcile record counts, checksums, or business invariants across appropriate samples or full datasets.
4. Document exact data loss windows and actual time to reach a usable system.
5. Test resuming write/event pipelines after restore where required, not merely verifying backup files exist.

In distributed systems, run fault injection in authorized test environments with clear blast-radius limits and abort switches. Never break production solely to test a design hypothesis.

## 9. Complete Example: Choosing Access Keys for a Product Store

An engineering team considers keying products by **productId** with an index on **categoryId + status + price**. Assumed test requirements:

- Dataset: 8 million products, 2 KiB average size, skewed size distribution.
- Peak load: 9,000 req/s for 10 minutes, matching the mix in Section 2.
- Data dynamics: frequent price edits during sales; top 1% IDs may receive 70% of point reads.
- Sample SLOs: API p99 < 400 ms, errors < 0.1% at peak; concurrent write guards must hold.

### 9.1. Hypotheses to Verify

| ID | Hypothesis | How to Test | Dependent Decision |
| --- | --- | --- | --- |
| H01 | ID point reads meet SLOs under normal and sale loads | Ramp + hot-key workload over 8M records | Are caches or partitioning changes needed? |
| H02 | Category filter index holds up on huge categories with sorting | Query plans + skewed category data | Which index layout and pagination strategy to adopt? |
| H03 | Conditional writes prevent lost updates under heavy contention | Concurrent writers on same version, audit final state | Does update logic uphold business invariants? |
| H04 | When cache fails, fallback does not crash primary DB | Cold-cache / circuit-breaker run under controlled load | What rate limits and shedding strategies apply? |
| H05 | Losing one node keeps recovery targets and honors write contracts | Fault injection + read/write reconciliation | Are topology, replicas, timeouts, and retries sufficient? |
| H06 | At 3× data volume, costs and indexes stay within budget | Generate growth dataset and rerun identical workload | Must indexes, storage tiers, or budgets change? |

### 9.2. Interpreting Illustrative Test Results

Suppose the team runs tests and observes **illustrative** outputs:

| Scenario | Achieved Throughput | API p99 | Error Rate | Observation |
| --- | ---: | ---: | ---: | --- |
| Normal, near-uniform ID distribution | 9,000 req/s | 190 ms | 0.02% | Passes sample thresholds |
| Same load, hot keys | 8,400 req/s | 870 ms | 1.8% | Misses SLO; likely localized bottleneck |
| Hot keys, warm cache | 9,000 req/s | 300 ms | 0.04% | Improves reads; still check cache misses and writes |
| Hot keys, cache unavailable | 7,600 req/s | 1,200 ms | 3.1% | Needs load shedding/fallback and capacity headroom |

You cannot conclude “just enable caching and we’re done.” Results point to **key distribution** as a core risk. Inspect per-partition metrics, request routing, retries, and cache misses, and re-test under equivalent conditions before locking the design. If writes also contend on the same hot key, a read cache will not fix write contention.

A sound decision might be: keep `productId` point reads, cache hot products, define fallbacks and rate limits, review partition strategy for write patterns, and configure hot-partition alerts. Anchor the decision to **evidence and tested scope**, avoiding turning one test into a blanket guarantee for all future traffic.

## 10. Recording Conclusions and Residual Risks

At the end of a verification cycle, produce a concise, traceable **decision record**:

~~~text
Decision: Use productId as primary access key for Product Store
Verification date: YYYY-MM-DD
System version: <database/driver/topology/config/commit>
Confirmed assumptions: A01, A03
Refuted assumptions: A02 (key skew higher than projected)
Results: EXP-BASE-01, EXP-HOT-KEY-01, EXP-FAILOVER-01
Passing scope: <dataset, workload, SLOs, and measured bounds>
Remaining risks: Sale traffic exceeding 9,000 req/s, simultaneous cache invalidation
Mitigations: Hot-partition alerts, rate limits, fallbacks, continued testing
Owner: <responsible team/person>
Re-verification trigger: <when traffic grows X% or after major data changes>
~~~

Where evidence is absent, explicitly write **UNKNOWN**. When an assumption is refuted, update the design, data model, or requirements—never silently relax thresholds to make a test look green. For temporary decisions made under schedule pressure, document **risk-acceptance conditions and review triggers**.

### Common Reasoning Errors

1. **Picking a technology first, then hunting for a workload to justify it.** Start from read/write paths and invariants, then select the data model.
2. **Testing only small, uniform, steady workloads.** Results fail to represent hot keys, growth, bursts, and long-tail queries.
3. **Reporting a single peak throughput number.** Always pair it with latency percentiles, error rates, offered load, and test conditions.
4. **Averaging across the whole cluster.** One hot partition can time out even while average CPU looks low.
5. **Trusting generic consistency claims.** Verify exact operations, consistency levels, drivers, replicas, and application update flows.
6. **Declaring failover successful as soon as HTTP 200 returns.** Also audit committed data, outage duration, error spikes, and duplicate-request handling.
7. **Failing to log assumptions and evidence.** When the product evolves, the team will not know which architectural decisions need re-testing.

## 11. Practice Exercise

Suppose a booking application manages 2 million rooms and processes 100,000 bookings per day. New requirements:

- Users search rooms by city, dates, price, and amenities.
- Certain cities experience tens of times higher demand than the rest.
- Two users must never reserve the same room for overlapping dates.
- Search listings may lag by a few seconds, yet reservation confirmation must be accurate at booking time.
- The system plans promotional sales generating 5× normal traffic.

Write down **three assumptions**, **three high-impact risks**, and **three experiment questions**. For each question, specify synthetic data, traffic shape, measurements, pass thresholds, and failure actions. One sample approach:

| Assumption | Risk | Experiment to Run |
| --- | --- | --- |
| Demand distribution across cities stays fairly stable | Geographic partitions overheat during sales | At 5× peak load skewed toward top cities, do p99 and per-partition load meet SLOs? |
| Room hold logic guards overlapping date ranges | Double bookings under concurrent requests | With N requests competing for the same room/dates, can more than one hold succeed? |
| Search index updates fast enough for browsing UX | Users see already-booked rooms or stale prices | What is commit-to-search visibility lag, and does confirmation recheck availability? |

The core takeaway of workload and requirements analysis in NoSQL is that **every major design choice rests on an underlying assumption**. Write that assumption down, state the consequences if it fails, and design realistic tests to **refute or reinforce the decision with evidence**. The goal is not merely “the system runs,” but knowing **which requirements it meets, within what limits, what risks remain, and when to re-verify**.
