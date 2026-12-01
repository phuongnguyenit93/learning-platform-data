# Designing Representative Datasets for Size, Distribution, and Read/Write Ratios

## 1. A Technically Accurate Load Test Can Still Lead to the Wrong Decision

A Java application team uses NoSQL for an order system. They benchmark 1 million documents; each document is 1 KB, keys are chosen uniformly at random, and the workload is 90% GET by ID, 10% INSERT. On the test environment, results reach 20,000 ops/sec with a p99 of 12 ms.

Once deployed to production:

- 1% of large customers generate 60% of traffic.
- Documents range from a few hundred bytes to hundreds of KB due to line-item arrays and metadata.
- 25% of operations are UPDATEs on hot records; some UPDATEs grow document size.
- Queries look up orders by customer and time range rather than primary-key GETs.
- Data spans many months and mostly does not fit in RAM.
- Writes trigger secondary indexes, replication traffic, flush/compaction, and TTL cleanup.
- Traffic concentrates during peak hours, with bursts from campaigns and batch ingestion.

Production behavior does not match the benchmark. That does not necessarily mean the database is poor; **the test created a world completely different from the real world**.

The focus of this lesson in **NoSQL Databases**, chapter **Performance and Benchmarking**, is designing **datasets and operation sequences representative enough** for benchmark results to inform architecture decisions meaningfully.

### Learning Objectives

After this lesson, you can:

1. Define workloads from business behavior rather than generic CRUD percentages alone.
2. Design record size distributions: median, p95/p99, long tail, nested arrays, compressed/on-disk size.
3. Generate realistic distributions for keys, tenants, document age, field cardinality, and skew/hotspots.
4. Specify read/write ratios by operation, time window, load level, and hot spots.
5. Calculate logical data size, working set, growth, index/replica overhead, and headroom.
6. Separate bulk load, warm-up, steady-state, burst, recovery, and long-running tests.
7. Choose open-loop/closed-loop load generation, concurrency, and anti-coordinated-omission criteria.
8. Write generators with fixed seeds, intentional distributions, and referential constraints.
9. Apply engine-specific considerations for MongoDB, DynamoDB, Cassandra/ScyllaDB, and Redis.
10. Measure throughput, latency, tail latency, errors, resource consumption, and post-test data correctness.

## 2. Representative Data Does Not Have to Be Real Data

A **representative dataset** is a dataset whose characteristics closely match production for the factors affecting measurements of a specific question.

It does not have to be a copy of user data:

- It can be synthetic data.
- It can be anonymized, authorized replay with sensitive data stripped.
- It can combine simulated snapshots with distributions measured from telemetry.
- It can include multiple scenarios: normal, peak, extreme data, and future growth.

### 2.1. No Single Dataset “Represents Every Problem”

If evaluating point lookups, key popularity, cache hit/miss, document size, and read consistency matter most.

If evaluating aggregations, number of groups, index selectivity, filter predicates, scan width, and skew may dominate.

If benchmarking write-heavy LSM engines, value size, compaction, tombstones, and data age may matter more than GET response payloads.

### 2.2. The Benchmark Question Dictates Data Design

For example:

> “With 30 million order records, 2,000 creates/sec, and 10,000 reads/sec at peak hours, can the cluster keep GET p99 under 80 ms and write p99 under 120 ms for 6 hours while indexing, replication, and compaction run normally?”

This question requires a very different dataset from “accessing one million keys uniformly for 60 seconds”.

### 2.3. Include Both Baseline and Stress Scenarios

- **Baseline:** Reflects currently observed workloads.
- **Forecast:** Projects tenant/data growth over 6–12 months.
- **Stress:** Tests skew, bursts, oversized records, TTL sweeps, or node failures.
- **Counterfactual:** Tests an isolated change such as a new index or larger cache.

Do not label a stress scenario as “average production”; clearly report it as a design-limit exploration condition.

## 3. Three Core Axes: Size, Distribution, and Read/Write Ratio

### 3.1. Size

How many bytes is a record? Are there nested fields, binary blobs, long metadata, large arrays? How do storage overhead/serialization/compression/indexes change?

### 3.2. Distribution

Which IDs are accessed? Are some keys queried thousands of times more than others? How skewed are tenants, time, partitions, and query fields?

### 3.3. Read/Write Ratio

Within a measurement window, how many GETs, queries, INSERTs, UPDATEs, DELETEs, scans, and batch writes occur? Which operations carry large payloads? Do they hit the same keys or spread out?

### 3.4. The Three Axes Are Not Independent

Large tenants may have bigger records, receive more updates, and dominate p99. Hot keys may be newly created records, while cold keys are often older and sit on disk.

If a generator picks size, record age, tenant, and key popularity **completely independently**, it can miss real-world correlations.

### 3.5. Add Consistency and Time Constraints

A test may also need to specify:

- Consistency level / read preference.
- Transactions / conditional writes.
- Replica placement and replication factor.
- Durability SLO and write acknowledgment.
- Hourly traffic profile.
- Cache warm/cold state.
- TTL and background maintenance.

Do not omit these factors when they alter latency and throughput semantics.

## 4. From User Journeys to a Workload Matrix

Do not start with “80% read, 20% write” before defining what those reads and writes are. Build a table:

| Behavior | Database Operation | Key/Query Pattern | Sample Share | Payload | Business Requirement |
|---|---|---|---:|---|---|
| View order details | GET by (tenantId,orderId) | Point lookup | 35% | Returns one document | Read-your-writes after creation |
| List user orders | Query by customer/time | Partition/range | 25% | 20–50 rows/page | Sort descending |
| Check checkout status | GET operationId | Hot recent keys | 15% | Small | Accurate status |
| Create order | INSERT/conditional | New key | 10% | Medium | No duplicates |
| Update status | UPDATE/CAS | Recent order | 10% | Partial update | Expected version |
| Search | Search/filter | Secondary index | 3% | Multiple rows | Eventual freshness |
| Cancel/delete | DELETE/tombstone | Existing order | 2% | Small | Propagation/retention |

Percentages are illustrative, not a universal app standard. Make them sum to 100% by a clear definition of **one logical operation**.

### 4.1. One User Request Can Trigger Multiple Database Operations

For instance, “checkout” can trigger:

~~~text
1 HTTP POST /checkout
  -> 1 idempotency lookup
  -> 1 stock conditional update
  -> 1 order insert
  -> 1 outbox insert
  -> optional 1 status query
~~~

If the benchmark counts only a single INSERT, it underestimates database load and contention.

### 4.2. Separate Frontend and Internal Traffic

CDC consumers, scheduled jobs, repair, analytics exports, and TTL cleanup may share the same cluster. They do not appear in web request tables, yet still consume I/O, CPU, and network.

### 4.3. Separate Physical Attempts from Logical Operations

A read with retries or speculative execution may emit multiple attempts. Benchmarks should track:

~~~text
logical GET rate
physical DB request rate
attempt amplification
~~~

Counting retries as new business operations can inflate reported throughput or break reconciliation.

## 5. Gather Data Statistics Before Generating

If valid telemetry is available, collect aggregate production statistics:

- Document count and bytes by collection/table/tenant.
- Record size histograms before/after serialization.
- p50/p90/p95/p99/max of array element counts.
- Null/missing/optional field rates.
- Distinct values (NDV) for filter/sort fields.
- Relationships among tenant size, request rate, and document size.
- Record age and growth rate.
- Key popularity / rank-frequency curves.
- Query templates and execution counts.
- Ratio of GET vs range query vs update vs insert.
- Hourly/daily peaks and background jobs.

### 5.1. Do Not Take Only the Mean

Suppose average document size is 4 KB, but:

~~~text
90% records = 1 KB
9% records  = 8 KB
1% records  = 220 KB
~~~

Logical mean:

\[
E[S] = 0.90\times 1 + 0.09\times 8 + 0.01\times 220
     = 3.82\text{ KB}.
\]

A test using only 3.82 KB documents has the same mean yet **no 220 KB records**; it misses fragmentation, network buffers, max document/item limits, and response-size p99.

### 5.2. Practical Histogram

| Document Size Bucket | Sample Share | Potential Impact |
|---|---:|---|
| Under 1 KB | 45% | Cache efficient, many keys |
| 1–4 KB | 35% | Common workload |
| 4–16 KB | 15% | Higher memory/network cost |
| 16–64 KB | 4% | Tail payloads and index work |
| 64–256 KB | 0.9% | Oversized objects |
| Over 256 KB | 0.1% | Stress limits/driver buffers |

Buckets/shares must come from observations or documented assumptions; numbers here are illustrative.

### 5.3. Distinguish Population Distribution from Access-Weighted Distribution

A dataset may have 1% large records, yet if 30% of reads target that large group, the **client-observed response size distribution** differs from the dataset distribution.

Measure all of:

~~~text
P(record size | record exists in dataset)
P(record size | record is read)
P(payload size | API operation)
~~~

### 5.4. Do Not Collect Data Indiscriminately

Do not copy raw production PII/credentials/payment data into load-test environments. Prefer aggregate histograms and synthetic generators. If replay is permitted, enforce consent, anonymization, access controls, and retention policies.

## 6. Logical Size Differs from On-Disk Size and Resident Size

A 5 KB JSON document does not mean the NoSQL engine uses exactly 5 KB on SSD.

### 6.1. Storage Footprint Components

~~~text
Logical values
  + serialization/BSON/row metadata
  + primary index
  + secondary indexes
  + internal storage structures
  + compaction/fragmentation overhead
  + snapshots/backups
  + replication copies
  + temporary rebuild/repair space
~~~

Compression can shrink on-disk bytes, while decompression, indexes, and cache memory still carry costs.

### 6.2. Do Not Apply a Single Multiplier Across All Engines

Index-heavy MongoDB, Cassandra LSM, DynamoDB managed storage, Redis memory, and search inverted indexes have distinct overhead profiles. A “data size × 3” rule of thumb can be a rough starting point, but capacity decisions require measurement.

### 6.3. Request/Response Size Differs from Document Size

A query returning 50 orders with only a projection:

~~~text
orderId, status, total
~~~

produces a different network payload than fetching 50 full documents with nested line items. Generate the true projection/query shape.

### 6.4. Per-Item/Document Limits

Benchmarks should include record-size edge cases near engine limits without generating records past hard limits and blaming performance. Check version- and API-specific limits before stressing.

## 7. Size Distribution: Long Tails Change p99

One option for size generation is a mixture:

\[
P(S) =
\begin{cases}
0.80 & S\text{ in small group}\\
0.17 & S\text{ in medium group}\\
0.03 & S\text{ in large group}
\end{cases}
\]

Here the notation expresses group probabilities rather than an exact continuous density. Within each group, choose a log-normal/truncated distribution so records are not all identical.

### 7.1. Do Not Generate Just Junk Bytes

Two 8 KB documents can perform very differently:

- One long compressible String body.
- Many short indexed fields.
- An array of 100 nested items.
- An incompressible random binary payload.

The data generator must model **structure** and entropy, not just total byte count.

### 7.2. Entropy Affects Compression Ratio

Padding with `"AAAAAAAA..."` up to 100 KB compresses extraordinarily well, making disk/I/O workload unlike real data.

Conversely, purely random bytes can be harder to compress than JSON with repeated field names/values. Combine domain patterns and measure the compression ratio of generated data.

### 7.3. Nested Array Size Is Also a Distribution

Example:

~~~text
0 items:       1%
1–3 items:    70%
4–10 items:   24%
11–50 items:   4%
51–500 items:  1%
~~~

If every order always has 3 items, the benchmark misses large-array updates, heavy serialization, and pagination/response tails.

### 7.4. Tie Size to Query Patterns

Detail APIs may read full documents, while list APIs fetch only a few fields. Measurements must reflect the actual **retrieval/serialization** per request rather than treating all reads as equal byte sizes.

## 8. Cardinality and Field Value Distributions

**Cardinality / NDV** is the number of distinct values in a field.

Example across one million orders:

~~~text
status:       6 distinct values
country:     20 distinct values
customerId:  200,000 distinct values
orderId:     1,000,000 distinct values
~~~

### 8.1. Why Does NDV Matter?

A query:

~~~text
WHERE status = 'PENDING'
~~~

may match 60% of records if PENDING dominates, whereas:

~~~text
WHERE orderId = 'O101'
~~~

matches one record when `orderId` is unique.

Index selectivity, pages scanned, returned rows, read amplification, and query plans will differ.

### 8.2. Uniformity Is Unrealistic

Six statuses do not necessarily appear 16.7% each. For example:

~~~text
CONFIRMED   62%
DELIVERED   20%
PENDING     10%
CANCELLED    5%
REFUNDED     2%
FAILED       1%
~~~

A benchmark generating uniform statuses misestimates filter selectivity and grouping costs.

### 8.3. Joint Distributions, Not Marginals Alone

`country` and `paymentMethod` may be correlated; large tenants may have a higher ratio of `PENDING` orders. Generating every field independently can yield composite query selectivities very different from production.

### 8.4. Null/Missing Fields

Some legacy documents may omit `shippingAddress`, some set `null`, and some hold an object. These patterns affect partial indexes, query semantics, and response serialization.

## 9. Key Popularity: Uniform, Hotspot, and Zipf

### 9.1. Uniform

With N keys, each key has probability:

\[
P(i)=\frac{1}{N}.
\]

Uniform gives a clean baseline and fits when keys are genuinely accessed evenly. However, many real systems have **a small set of hot IDs**.

### 9.2. Hotspot Distribution

Example:

~~~text
20% hot keys receive 80% of GET traffic.
80% cold keys receive 20% of traffic.
~~~

Not every workload follows an 80/20 split; measure yours. Still, this hot/cold model exposes cache locality and contention missed by uniform access.

### 9.3. Zipfian Distribution

A common rank-based model:

\[
P(i)=\frac{i^{-s}}{\displaystyle\sum_{j=1}^{N}j^{-s}},
\qquad i=1,\ldots,N.
\]

Where i=1 is the most popular key and s controls skew:

- s=0: uniform.
- Higher s: traffic concentrates more heavily on top-ranked keys.
- s near 1 is a common skewed-workload test case, **not a universal constant for all systems**.

### 9.4. Zipfian Does Not Replace Business Data Modeling

Zipf picks **which key is accessed**. Record size, tenant, age, and query shape still need dedicated or conditional modeling. Do not apply Zipf to key indices and assume full production database load has been reproduced.

### 9.5. Hotsets Can Shift

~~~text
09:00 hot keys = newest orders.
12:00 hot keys = active campaigns.
20:00 hot keys = evening region customers.
~~~

A static Zipf distribution over 6 hours may miss warm-cache churn. Test moving hotsets/recency distributions.

### 9.6. Hot Records and Hot Partitions Differ

1,000 hot keys on the same partition can create a hot shard even if no single key is extreme. Conversely, 1,000 hot keys spread across many partitions scale much better.

Benchmarks must account for how partition keys are computed, not just skew across full document IDs.

## 10. Multi-Tenant Skew: A Few Tenants Can Drive Most of the Load

A SaaS platform has 10,000 tenants. Tenant count alone says nothing about request share or storage share.

Example:

| Tenant Tier | Share of Tenants | Share of Stored Records | Share of Traffic |
|---|---:|---:|---:|
| Enterprise | 1% | 45% | 60% |
| Growth | 9% | 35% | 25% |
| Small | 90% | 20% | 15% |

If a generator splits 1 million records and 100,000 requests evenly across tenants, the test will lack hot tenants.

### 10.1. Storage Share and Traffic Share Differ

An old tenant may hold huge historical data with low QPS; a new tenant may have little data yet heavy burst traffic. Model separately:

~~~text
P(tenant in stored data)
P(tenant chosen by read)
P(tenant chosen by write)
P(record age | tenant)
~~~

### 10.2. Tenant-Specific Schemas

Enterprise tenants may carry wide metadata and many indexed attributes; small tenants have compact documents. Generating one uniform schema size across all tenants misrepresents network and memory pressure.

### 10.3. Tenant-Aware Caching

One tenant driving 60% of traffic can dominate the cache working set, evicting other tenants. Measure latency by tenant tier, not only cluster-wide p99.

### 10.4. Tenant ID as Partition Key?

If a DynamoDB PK is simply `TENANT#id` for all orders of a giant tenant, it can create a hotspot. Benchmarks must reflect item collections, sort keys, access distributions, and real partitioning limits.

### 10.5. Fairness

When an enterprise tenant spikes, are small tenants impacted? SLIs should track latency/errors by tenant tier and workload class so starvation is not hidden by averages.

## 11. Time Distributions: New, Old, and Seasonal

Many systems show **age-biased** read distributions:

~~~text
Orders created in last 24 hours: 50% reads.
Orders 1–30 days old:            30% reads.
Orders 1–12 months old:          15% reads.
Older orders:                     5% reads.
~~~

Replace illustrative ratios with measured telemetry whenever available.

### 11.1. Recency and Cache

If 80% of reads target records created within 48 hours, a warm cache can hold nearly the entire hot working set. Uniform reads across 12 months artificially depress the cache hit rate.

### 11.2. Recency and Storage Layout

Wide-column/LSM stores hold newer and older SSTables; time-series data is often bucketed. Writing to the current partition behaves differently from updating last year's data in terms of compaction and read amplification.

### 11.3. Seasonal Bursts

Black Friday/campaigns, end-of-month billing runs, and start-of-workday surges create peaks. A constant Poisson rate fails to capture all bursts.

### 11.4. Late Arrivals and Backfills

Events written today with an `eventTime` from last month touch older partitions and distinct query windows. If a generator always sets `eventTime=now`, it cannot test late writes/tombstones/compaction.

### 11.5. Choosing an Age Model

You can combine:

- Uniform creation within historical buckets.
- Piecewise rates by day/hour.
- Exponential recency decay.
- Campaign creation bursts.

The goal is reproducing access patterns, not forcing an idealized theoretical curve at all costs.

## 12. Working Set: The Subset Read Repeatedly

**Working set** is the subset of data accessed within a time window, which can differ dramatically from total data volume.

Example:

~~~text
Total canonical documents: 100 million.
Last-day active documents: 2 million.
Most GET traffic targets the active set.
~~~

### 12.1. Small vs Large Working Sets Produce Different Results

If the hot working set fits in RAM/cache, read p99 stays low. Once the working set exceeds RAM, disk I/O, compaction interference, and evictions climb.

### 12.2. Define It by Time Window

The 5-minute working set may be 200,000 keys, while the daily working set is 6 million keys. Always specify the window rather than saying “working set = 2 million”.

### 12.3. Byte-Weighted Working Set

Do not count only keys; 100,000 documents of 100 KB differ from 100,000 documents of 1 KB.

~~~text
Working-set keys = 1 million
Average touched bytes per key = 5 KB
Approx. logical touched bytes = 5 GB
~~~

In practice, caching also involves index pages, decompressed blocks, headers/overhead, and eviction policies, so 5 GB of touched data does not mean exactly 5 GB of cache RAM suffices.

### 12.4. Warmup Needs Both Data and Access Distribution

Prewarming with uniform GETs before measuring a Zipf hotset leaves the cache in a different state than production. Warmup traffic should mirror query mix and popularity before recording metrics.

## 13. Designing Distributions Around Inter-Field Relationships

Synthetic data can match each field's individual histogram while getting relationships wrong.

Example:

~~~text
Enterprise customers often place multi-item orders.
Campaign X often sells large-sized products.
EU tenants have different active hours than APAC.
Pending orders are usually very recent records.
~~~

### 13.1. Conditional Sampling

Instead of:

~~~text
tenant = randomTenant()
items = randomItemCount()
age = randomAge()
status = randomStatus()
~~~

use:

~~~text
tenantTier = sampleTenantTier()
tenant = sampleTenant(tenantTier)
age = sampleAge(tenantTier)
status = sampleStatus(age, tenantTier)
items = sampleItemCount(tenantTier, status)
~~~

### 13.2. Correlation Changes p99

If large records happen to be read during peak hours, tail latency takes a heavier hit than if large records were all cold.

### 13.3. Do Not Confuse Correlation with Causation

Telemetry may show large tenants tend to have larger records without proving tenant size **causes** record size. For benchmarks, reproducing the joint distribution whenever it affects results is enough—do not assert causation.

### 13.4. Correlation with Partition Keys

If all updates for a tenant hit the current time partition in a short span, backend behavior differs from uniform random partition updates. Generate accurate key shapes and routing.

## 14. Read/Write Ratios: A Single Percentage Is Insufficient

“80% reads, 20% writes” is ambiguous:

- Is a read a 1-item GET or a 10,000-row scan?
- Is a write an INSERT, partial UPDATE, increment, array append, or DELETE?
- How much does an UPDATE grow the document?
- Do writes involve transactions, conditional guards, index updates, or outboxes?
- Do reads bypass cache or hit Redis?
- Is there background ingestion?

### 14.1. Classify Operations

A breakdown table:

| Operation | Share | Target | Logical Size | Query/Condition |
|---|---:|---|---:|---|
| Point GET | 45% | Hot/cold key mix | 1 doc | Primary key |
| Range/list GET | 20% | Tenant+time | 20 docs/page | Indexed range |
| Filter query | 5% | Status+region | 10–200 docs | Secondary index |
| INSERT | 10% | New key | 0.5–80 KB | Optional conditional |
| Partial UPDATE | 15% | Recent keys | Few fields | CAS/version |
| DELETE/expire | 5% | Old keys | Tombstone | Retention |

Percentages sum to 100% under a single definition of logical database operations.

### 14.2. Read Mix Under Cache Policies

If 45% GETs are 70% served from cache, the backend GET rate differs from 45% of total user requests. Track:

~~~text
Client-level mix
Cache-level hit/miss
Backend physical operation mix
~~~

### 14.3. Writes Can Trigger Hidden Reads

A conditional insert may require state checks or quorum coordination. Counting one write at the client does not mean the backend performs only one I/O.

### 14.4. DELETE Is a Write

In LSM systems, DELETE writes tombstones until compaction physically reclaims space. In MongoDB, deleting index keys and replication oplog entries also carries cost. Never ignore DELETEs thinking “deleting shrinks data”.

## 15. Ratios Over Time Differ from Full-Day Totals

Example:

| Window | Total RPS | Reads | Writes | Context |
|---|---:|---:|---:|---|
| 02:00–03:00 | 2,000 | 50% | 50% | Batch import |
| 09:00–12:00 | 8,000 | 80% | 20% | Business hours |
| 19:00–20:00 | 15,000 | 90% | 10% | Campaign |
| 23:00–00:00 | 3,000 | 70% | 30% | Sync/maintenance |

Data is illustrative, not an SLA.

### 15.1. Daily Averages Hide Peaks

A system averaging 5,000 ops/sec across the day with a 15,000 ops/sec peak must be tested at peak if the goal is holding SLOs.

### 15.2. Read Peaks and Write Peaks May Not Coincide

Promotional campaigns drive read peaks; end-of-day sync drives write peaks. Both scenarios are needed separately, plus a worst-case overlap if realistic.

### 15.3. Short Windows and Bursts

1-minute and 1-second peaks can far exceed 1-hour averages. Per-minute telemetry averages can miss microbursts that build queues and spike latency.

### 15.4. Planned Time-Varying Traffic Model

~~~text
Phase A: baseline for 10 minutes.
Phase B: ramp 3,000 -> 10,000 ops/sec.
Phase C: sustained peak for 30 minutes.
Phase D: sudden 2x burst for 60 seconds.
Phase E: recovery under normal traffic.
~~~

Durations/rates are illustrative; actual tests choose values based on SLOs, generator capacity, and production profiles.

## 16. Update Patterns Matter Just as Much as Write Ratios

Two workloads both have 20% writes yet behave very differently:

~~~text
A: 20% INSERT immutable new records.
B: 20% UPDATE same 100 hot records.
~~~

### 16.1. Contention

UPDATE/CAS on hot keys induces conflicts, retries, and serialization. INSERTing random keys yields a very different I/O profile.

### 16.2. Update-in-Place vs Append

Updating a small `status` field has different cost from appending 1 KB to a 300 KB array. The NoSQL engine and data model determine write amplification.

### 16.3. Partial Update vs Full Replacement

~~~text
PATCH status only
PUT whole 100 KB document
~~~

If production uses full replacement while the benchmark only updates a tiny field, network, concurrency, and write costs are underestimated.

### 16.4. Tombstones, TTL, and Churn

A workload of 20% inserts and 20% deletes keeps logical count constant while generating heavy writes, compactions, and tombstones. Never assume constant dataset size means zero storage churn.

### 16.5. State Transitions Must Be Valid

For Order:

~~~text
DRAFT -> CONFIRMED -> SHIPPED -> DELIVERED
        \-> CANCELLED
~~~

The generator should produce valid transitions, because invalid operations may be rejected early without generating the same storage load as successful writes.

## 17. Estimating Dataset Size and Growth

A basic logical estimate:

\[
V_{\text{logical}}
=\sum_{i=1}^{N}S_i
\approx N\times E[S].
\]

With 20 million documents at 3 KB mean serialized logical size:

\[
V_{\text{logical}}\approx 20,000,000\times 3\text{ KB}
=60\text{ GB}
\]

using decimal KB conventions in this example. This is **not** yet disk allocation.

### 17.1. Size by Record Type

An application has:

~~~text
Orders:        20 million records × 3 KB
Order events: 100 million records × 0.5 KB
Customers:     2 million records × 1.5 KB
~~~

Approximate logical values:

~~~text
Orders:       60 GB
Order events: 50 GB
Customers:     3 GB
Total:       113 GB
~~~

That is payload estimate alone—before indexes, replication, compression, tombstones, temp files, and backups.

### 17.2. Calculate Index Storage Separately

If secondary indexes track `tenantId`/`status`/`createdAt`, storage per indexed entry varies by engine and value cardinality. Never assume index size is zero or an unmeasured fixed percentage.

### 17.3. Replication Factor

If the database stores RF=3, three replicas exist across the cluster for many data parts, yet you cannot blindly multiply every number (cache, object metadata, compression, indexes) by 3 ignoring placement and engine internals. Use RF for rough estimates, then measure actual per-node disk usage.

### 17.4. Headroom and Temporary Compaction Space

LSM engines require spare disk for flush/compaction/repair and snapshots. A test run at 10% disk usage misses the risks when a cluster is 75% full.

### 17.5. Units Must Be Consistent

MB/GB can mean decimal ($10^6$/$10^9$) or binary (MiB/GiB). State units explicitly in reports; confusing GB and GiB introduces substantial error at multi-TB scale.

## 18. Capacity Is Not Just Today: Retention and Lifespan

Suppose 2,000 inserts/sec at 1 KB average record size.

One day produces:

\[
2,000\times 86,400=172,800,000\text{ inserts/day}.
\]

Logical ingest is roughly 172.8 GB/day using decimal KB and ignoring metadata.

### 18.1. Retention Reshapes Total Size

Keeping 30 days at a fairly steady ingest rate, new payload alone is roughly:

\[
172.8\times 30 = 5,184\text{ GB}.
\]

This is not minimum cluster capacity once replication/indexes/compaction are added.

### 18.2. TTL Does Not Mean Immediate Physical Deletion

Some NoSQL engines handle TTL/tombstones and cleanup asynchronously. Steady-state dataset bytes after many days do not necessarily equal “inserts/day × TTL days”.

### 18.3. Data Lifecycle

~~~text
CREATED -> ACTIVE -> ARCHIVED -> EXPIRED -> PHYSICALLY_REMOVED
~~~

Benchmarks need records in each state and matching background jobs acting upon them.

### 18.4. Overwrite vs Append Ratio

If 20% of writes overwrite existing values, logical document count does not rise linearly with write ops, yet disk and memory bandwidth are still consumed.

### 18.5. Brand-New Datasets Do Not Reflect Aged Data

A freshly bulk-inserted cluster has not undergone weeks of compaction, tombstones, index churn, and backups. When targeting steady state, synthesize realistic age/fragmentation or run sufficient maintenance cycles where feasible.

## 19. Data Model Determines Benchmarking Cost

Generate data using the **intended production schema**, not a simplistic key/value table.

### 19.1. Document NoSQL

~~~json
{
  "tenantId": "T17",
  "orderId": "O101",
  "customerId": "U801",
  "status": "CONFIRMED",
  "totalMinor": 150000,
  "createdAt": "2026-11-14T08:00:00Z",
  "items": [
    {"sku": "SKU-01", "quantity": 2, "unitPriceMinor": 75000}
  ],
  "shipping": {"country": "VN", "city": "Ho Chi Minh"},
  "attributes": {"source": "mobile"}
}
~~~

This JSON is illustrative; storage types are not automatically BSON Strings. In MongoDB, choosing BSON DateTime/Decimal128/Int64 affects serialization, queries, and indexes.

### 19.2. Access-Pattern Table

In Cassandra:

~~~text
orders_by_customer((tenantId,customerId),createdAt,orderId)
~~~

Rows must match real partition-width distributions. 1 million rows across 1 million partitions differ completely from 1 million rows in a single customer partition.

### 19.3. Composite Keys in DynamoDB

~~~text
PK = TENANT#T17#CUSTOMER#U801
SK = ORDER#2026-11-14T08:00:00Z#O101
~~~

If one hot customer writes 5,000 orders/sec to the same partition key, results differ dramatically from evenly spread keys.

### 19.4. Redis Cache

Do not generate just one Redis key per document. Model:

~~~text
cache order summary
cache product details
negative cache keys
session keys
rate-limit counters
~~~

Each has its own TTL, size, hit rate, and update pattern.

### 19.5. Query-Valid Data

If a benchmark queries `orders_by_customer` while the generator assigns `customerId` inconsistently with `orders_by_id`, queries may return empty results, producing artificially great p99 because the engine reads no rows.

## 20. Referential Consistency in Synthetic Data

NoSQL stores rarely enforce foreign keys like relational databases, yet applications maintain logical relationships.

### 20.1. Generate Entities in Dependency Order

~~~text
1. Generate tenants.
2. Generate customers within tenants.
3. Generate products.
4. Generate orders referencing valid customers/products.
5. Generate order events and payments referencing orders.
~~~

### 20.2. Relationships Must Reflect Real Multiplicity

Whether a customer has 1 order or 50,000 orders impacts partition width, read queries, and update hotspots. Do not pick `customerId` uniformly at random per order if your real product has power users.

### 20.3. Intentional Orphan or Missing Ratios

If production has 0.2% orphaned events from legacy migrations, create a dedicated test scenario for that error path. Do not accidentally leave 80% of data orphaned and call it representative.

### 20.4. Business Constraints

Order `total` may be derived from line items, matching currency, positive quantities, and valid statuses. A benchmark generating many invalid writes ends up measuring validation-rejection speed instead of write throughput.

### 20.5. Duplicate IDs

Generate duplicate keys only when testing conflict handling/conditional writes. If a bulk-insert load test accidentally collides on IDs, error rates and post-seed dataset size will differ from expectations.

## 21. Result Cardinality Distribution and Negative Queries

A read workload may consist of:

~~~text
85% GET existing key
10% GET previously deleted key
 5% GET never-existing key
~~~

### 21.1. Positive Cache Hit

Reads to existing hot keys are often cached; source QPS is lower than API QPS.

### 21.2. Negative Cache Hit

Reads to missing hot keys may be negative-cached. If all benchmark reads target existing keys, cache penetration and miss/error paths are never tested.

### 21.3. 404 Differs from Timeout

A valid source `NOT_FOUND` has different cost than a timeout/retry; do not turn errors into missing records just to keep success metrics tidy.

### 21.4. Zero-Hit Searches

A filter query can return 0, 1, or 1,000 rows. Model realistic result-cardinality distributions instead of crafting queries that always match exactly one record.

### 21.5. Empty Pages and Deep Pagination

Page 1 of 50 records is typically much faster than page 10,000 under deep offset/skip in several access patterns. Benchmarks must include realistic paging depths or cursor designs.

## 22. Read/Write Byte Ratio Differs from Read/Write Operation Ratio

Example:

~~~text
90% GET operations, each returning 1 KB.
10% INSERT operations, each writing 100 KB.
~~~

Across 100 operations:

~~~text
Read logical payload: 90 × 1 KB = 90 KB.
Write logical payload: 10 × 100 KB = 1,000 KB.
~~~

Despite “90% reads”, **logical write payload bytes are roughly 11.1 times read payload bytes** in this example. Backend write amplification and replication can push physical write I/O even higher.

### 22.1. Model Bytes/Sec as Well

For each operation class c:

\[
\text{LogicalBytesPerSecond}
=\sum_c \lambda_c E[B_c].
\]

Where \(\lambda_c\) is operations/sec and \(E[B_c]\) is the mean payload bytes associated with that class.

### 22.2. Separate Network from Storage I/O

A 1 KB GET may cause the backend to read multiple index/data blocks. Updating a 100-byte field may write multiple blocks/index entries. Logical bytes do not equal physical I/O.

### 22.3. Account for Size Tails

Mean bytes/sec hides requests returning 10 MB. Record request/response byte histograms and correlate latency with payload buckets.

## 23. Index and Query Selectivity Must Be Reproduced

Suppose MongoDB has an index on:

~~~text
(tenantId, status, createdAt)
~~~

A query:

~~~text
tenantId=T17
status=PENDING
createdAt in last 7 days
limit=50
~~~

has performance governed by:

- Total records belonging to tenant `T17`.
- Share of `PENDING` orders for that tenant.
- `createdAt` distribution.
- Sort/pagination behavior.
- Whether the query is covered by the index or must fetch full documents.

### 23.1. Always-Unique Queries Are a Different Test

If a generator makes `status` nearly unique so every query matches 1 row, index selectivity looks far rosier than reality.

### 23.2. Composite Predicates and Correlation

`tenantId` and `status` predicates can correlate. Using marginal NDVs independently can yield result counts very different from production.

### 23.3. Covering / Index-Only Paths

A list API fetching only indexed fields can be much faster than full-document fetches. Do not use covered projections for all reads if production fetches nested objects.

### 23.4. Index Build Timing

Benchmarking inserts before creating secondary indexes misses write overhead once indexes exist. Separate:

~~~text
Bulk load without secondary indexes (setup)
Build indexes (maintenance phase)
Measure writes with indexes active (steady state)
~~~

### 23.5. Query Plans Can Change with Data Volume

At 10,000 records, a scan may be fast enough; at 100 million records, plans, indexes, and memory pressure change. An undersized dataset can drive wrong optimization choices.

## 24. Partition and Shard Hotspots

NoSQL engines typically distribute data by partition/shard keys.

### 24.1. Poor Partition Key

~~~text
PK = day="2026-11-14"
~~~

If all of today's writes land on the same logical partition, that partition grows wide/hot regardless of cluster node count.

### 24.2. Bucketing

~~~text
PK = (day, bucket=hash(userId)%32)
~~~

spreads write traffic but increases fan-out queries and complexity. Benchmarks must measure both writes and queries after changing the data model.

### 24.3. Hot Items

One counter item updated 10,000 times/sec can hit contention/throttling even while 1 million other items sit idle.

### 24.4. Key-Range Skew

With range sharding or sort-key locality, monotonically increasing timestamps can concentrate writes. Do not assume random UUID distributions represent sequential-key workloads.

### 24.5. Per-Shard/Partition Metrics

40% cluster-wide CPU does not mean everything is fine: one shard may sit at 100% CPU or saturated disk/network I/O. Collect per-node, per-partition, and top-key metrics where supported.

## 25. TTL, Tombstones, and Cleanup Impact Benchmarks

A freshly seeded dataset has few tombstones. Production may have:

~~~text
20% records deleted/expired over their lifecycle.
15% keys overwritten multiple times.
Background compaction/cleanup running continuously.
~~~

### 25.1. TTL Expiration Does Not Always Reclaim Disk Immediately

Logical reads may filter expired data before storage space is reclaimed. Understand engine semantics and retention.

### 25.2. Tombstones Hurt Reads

In some LSM read paths, accumulated tombstones/versions inflate read amplification or scan cost. Clean datasets underestimate tail latency.

### 25.3. Compaction Write Amplification

LSM merges generate background I/O; a 1-minute test right after ingest misses compaction backlogs. Evaluating sustained ingest requires tracking throughput and backlog long enough.

### 25.4. Temporary Disk Headroom

Compaction/rebuilds require free disk space. Benchmarks must evaluate peak storage demand, not just starting disk consumption.

### 25.5. Test Maintenance Scenarios Separately

Run TTL sweeps, index rebuilds, backup snapshots, or repairs in a controlled test environment to observe read/write latency under overlapping background work.

## 26. Generators Must Specify Distributions, Not Just Randomness

A representative data generator needs an **independent configuration specification**:

~~~yaml
seed: 20261114
dataset:
  tenants: 10000
  orderCount: 20000000
  orderSizeModel:
    smallProbability: 0.80
    mediumProbability: 0.17
    largeProbability: 0.03
  orderAge:
    pastDays: 365
traffic:
  keyPopularity: zipf
  zipfExponent: 0.9
  readHotsetDays: 7
  readRatio: 0.70
  writeRatio: 0.30
~~~

This YAML expresses intent, **not a runnable config for a specific benchmark tool**. In implementation, validate details like key distributions, operation weights, and phasing against a strict schema.

### 26.1. Fixed Seed

Use a fixed random seed so you can reproduce the exact dataset when comparing two schema versions or databases.

### 26.2. Do Not Save Only the Seed

A seed alone is insufficient if:

- Generator code changed.
- Thread counts or chunk order changed.
- Random draws depend on thread scheduling order.
- `Time.now` is called at varying wall times.

Record generator version, config hash, snapshot cutoff, ordering, and execution environment.

### 26.3. Stable Per-Record Generation

One reproducible approach:

~~~text
recordSeed = mix(globalSeed, tenantId, recordOrdinal)
~~~

Each record derives from an identity-based seed independent of which worker creates it first. This is invaluable when seeding partitions in parallel.

### 26.4. Intentional Error Injection

Keep shares of invalid operations, duplicate IDs, or unavailable reads **separate** when testing error handling. Do not unknowingly mix 30% invalid writes into a baseline throughput run.

### 26.5. Log Target vs Generated Histograms

A generator configured for “1% documents >64 KB” might emit only 0.1% due to a bug or rounding. Reports should show both target distributions and observed post-generation distributions.

## 27. Java: Mixture-Based Record Size Generation

A simple JDK example illustrating **bucket selection**:

~~~java
import java.util.SplittableRandom;

public final class SizeSampler {
    private final SplittableRandom random;

    public SizeSampler(long seed) {
        this.random = new SplittableRandom(seed);
    }

    public int nextPayloadSizeBytes() {
        double p = random.nextDouble();
        if (p < 0.80) {
            return random.nextInt(512, 4097);         // Small
        }
        if (p < 0.97) {
            return random.nextInt(4096, 32769);       // Medium
        }
        return random.nextInt(32768, 262145);         // Large
    }
}
~~~

### 27.1. This Is Bucket-Uniform, Not a Measured Size Distribution

Within each bucket, values are uniformly sampled across a byte range. If production has a log-normal or heavy tail **inside** a bucket, use appropriate samplers.

### 27.2. Target Payload vs Serialized Size

Returning `targetBytes=4,096` does not mean the serialized BSON/JSON document is exactly 4,096 bytes. Field names, nested documents, and metadata add overhead; measure actual serialized bytes.

### 27.3. Avoid Padding with a Repeated String

Do not pad bodies with 4,096 `'A'` characters. Generate realistic fields/nested lists and representative-entropy text, tuning lengths toward target sizes.

### 27.4. Validate Record Limits

If target sizes exceed an engine's item limit, do not attempt inserts and count rejections as throughput. Place boundary-validation tests in a separate scenario.

## 28. Java: Controlled Hot/Cold Key Selection

An 80/20-style sampler:

~~~java
import java.util.SplittableRandom;

public final class KeySampler {
    private final SplittableRandom random;
    private final long hotKeyCount;
    private final long totalKeys;

    public KeySampler(
            long seed,
            long totalKeys,
            double hotFraction
    ) {
        if (totalKeys < 2 || hotFraction <= 0 || hotFraction >= 1) {
            throw new IllegalArgumentException("invalid key configuration");
        }
        this.random = new SplittableRandom(seed);
        this.totalKeys = totalKeys;
        this.hotKeyCount = Math.max(1, Math.min(
                totalKeys - 1,
                (long) Math.floor(totalKeys * hotFraction)
        ));
    }

    public long nextKey() {
        if (random.nextDouble() < 0.80) {
            return random.nextLong(hotKeyCount);
        }
        return hotKeyCount
                + random.nextLong(totalKeys - hotKeyCount);
    }
}
~~~

Here **`hotFraction` of keys receive 80% of attempts**; only when `hotFraction=0.20` does it match the 80/20 example. For other values, it forms a general two-tier hot/cold model.

### 28.1. Not Zipf

Inside the hot subset, keys are chosen uniformly. Rank-based Zipf produces a continuous curve and can concentrate much more heavily on top-1 keys.

### 28.2. Link Key Age and Tenant

If `hotKeyCount` is always the start of the key range, hot keys may end up being the oldest keys. Production traffic often heats the newest records; map hot ranks to IDs by age when needed.

### 28.3. Key-to-Partition Mapping

Compute the partition key for each selected key and verify traffic share per partition, not just per `entityId`.

### 28.4. Moving Hotsets

Long-running workloads can rotate hot-key mappings every 10 minutes to simulate trends/campaigns. Do not rotate too quickly if production hotsets remain steady for hours.

## 29. Java: Weighted Operation Selection

Example classifier:

~~~java
import java.util.SplittableRandom;

public enum Operation {
    POINT_READ,
    RANGE_READ,
    INSERT,
    UPDATE,
    DELETE
}

public final class OperationSampler {
    private final SplittableRandom random;

    public OperationSampler(long seed) {
        this.random = new SplittableRandom(seed);
    }

    public Operation next() {
        double p = random.nextDouble();
        if (p < 0.45) return Operation.POINT_READ;
        if (p < 0.70) return Operation.RANGE_READ;
        if (p < 0.80) return Operation.INSERT;
        if (p < 0.95) return Operation.UPDATE;
        return Operation.DELETE;
    }
}
~~~

### 29.1. Only the First Step

The sampler does not yet decide:

- Positive vs missing read?
- Point read using Zipf vs recency?
- Which tenant and page size for range reads?
- Which field and size growth for UPDATEs?
- Tombstone, retention, and cleanup policies for DELETEs?

### 29.2. Logical Operations Must Trigger Real Work

Benchmarks must not count a no-op validation rejection as a successful write. In reports, separate attempted, accepted, committed, and rejected operations.

### 29.3. Weights Vary by Phase

A fixed 45/25/10/15/5 sampler can serve as a baseline, while peak import phases require different weights. Store per-phase configs and record transition timestamps to explain results.

## 30. Generate Structured JSON/BSON Instead of Raw “Value Bytes”

An Order generator can follow:

~~~text
tenantId sampled from tenant population.
customerId sampled within tenant.
createdAt sampled from tenant age distribution.
status sampled conditional on age.
itemCount sampled conditional on tenant tier.
itemPrices sampled from currency-specific price distribution.
totalMinor computed from item prices/quantities/discounts.
metadata fields selected by schema version.
~~~

### 30.1. Totals Must Match Line Items

If `totalMinor` is randomized independently of line-item prices, business invariants may reject writes or records become nonsensical to the API.

### 30.2. Time Fields

Timestamps must be consistent:

~~~text
createdAt <= updatedAt
paidAt >= createdAt when status=PAID
deletedAt present only if deleted
~~~

### 30.3. Nested Arrays Affect Update Size and Frequency

If production frequently appends line items or metadata, the generator must execute those same update shapes rather than only creating documents initially.

### 30.4. Identifiers Must Remain Stable

When an INSERT request retries, `operationId` must stay identical across attempts when testing idempotency. Generating a new ID per retry changes business semantics.

### 30.5. Engine-Specific Output Formats

For MongoDB, write BSON with proper numeric/date types; for DynamoDB, schema-accurate Number/String/Map/List types; for Cassandra, CQL type bindings; for Redis, proper serialization and TTLs.

## 31. Why Seed Data Before Measuring

An empty dataset differs greatly from production:

- Indexes are tiny and fit entirely in memory.
- No aged records or fragmentation exist.
- No tombstones or expired data exist.
- Caches hold no access history.
- No realistic tenant/hot-key distribution exists.

### 31.1. Bulk-Load Phase

~~~text
Step 1: create schema and indexes according to test plan.
Step 2: generate base population.
Step 3: ingest/verify record count, type distribution.
Step 4: run maintenance and wait for stable baseline as appropriate.
Step 5: warm workload, then measure.
~~~

### 31.2. Index Timing Must Be Reported

Measuring “ingest 10 million docs without indexes and build indexes afterward” is a different problem from “sustained inserts with 5 live secondary indexes”.

### 31.3. Preloading and Data Placement

In distributed databases, seeding quickly into few partitions or one node can skew data placement. After seeding, verify disk usage, shard/replica distribution, and compaction/rebalance state.

### 31.4. Datasets Must Not Drift Unnoticed Between Runs

If run A starts with 10 million docs and run B starts with 15 million because writes were not reset, p99 comparisons are unfair. Reset from snapshots or design sequenced runs with recorded state.

### 31.5. Exclude Warmup When Targeting Steady State

When reporting steady-state p99, label cache warming, index initialization, and JIT warmup separately. Meanwhile, cold-start performance may warrant its own standalone test.

## 32. Cold-Cache, Warm-Cache, and Mixed-Cache

### 32.1. Cold-Cache

The cache lacks the working set; most reads hit the database. Used to evaluate restarts/recovery, cold deployments, or cache outages.

### 32.2. Warm-Cache

The cache holds frequently accessed keys matching the popularity distribution. Useful for normal operating conditions.

### 32.3. Mixed-Cache

Some keys are warm, alongside newly created data, random misses, and moving hotsets. Often mirrors production more closely than purely cold or purely warm states.

### 32.4. Do Not Force Artificial Cold-Cache Unsafe Targets

Never run `FLUSHALL` on a shared Redis environment just to get a cold cache. Use a dedicated test cache or controlled environment with proper authorization and recovery plans.

### 32.5. Cache Size Ratio

Instead of writing “Redis RAM 16 GB”, report:

~~~text
Working-set logical bytes = 24 GB.
Cache effective capacity estimate = 12 GB.
Key popularity Zipf s=0.9.
Observed cache hit rate = 72%.
~~~

Numbers are illustrative; measure actual memory overhead, serialization, and eviction policies.

## 33. Open-Loop vs Closed-Loop Load Generation

### 33.1. Closed-Loop

A client sends a request, waits for the response, and then sends the next request:

~~~text
send -> wait -> send -> wait -> ...
~~~

When the server slows down, the client automatically throttles its rate. Observed throughput may look stable even while failing the desired **user arrival rate**.

### 33.2. Open-Loop

The generator attempts to issue requests on an arrival schedule:

~~~text
scheduled arrivals at target rate
-> requests may overlap
-> queue and latency expose saturation
~~~

Open-loop fits testing how the system handles a fixed or varying arrival rate.

### 33.3. Open-Loop Does Not Mean Unbounded Sending

Load generators still need bounded queues, max outstanding limits, deadlines, and tracking for dropped/late requests. If the generator itself saturates, failures cannot be blamed on the database.

### 33.4. Little's Law

Under steady-state conditions:

\[
L=\lambda W.
\]

Where L is average concurrent work items, \(\lambda\) is steady-state completed throughput or arrival rate, and W is average time in the system.

For example, at 5,000 ops/sec and 20 ms mean latency:

\[
L = 5,000\times 0.020 = 100.
\]

Roughly 100 in-flight operations on average in a stable model. When queues grow unboundedly, stability no longer holds, so do not use this simple formula to claim SLO compliance.

### 33.5. Choose by Question

Closed-loop helps model finite clients with think time; open-loop suits arrival-rate SLOs. Both can be run as separate tests with explicitly documented semantics.

## 34. Coordinated Omission: Underestimating Latency Under Slowdowns

**Coordinated omission** occurs when a generator records only requests actually sent, yet pauses sending while waiting on slow responses, skipping arrivals that would have occurred during the slowdown.

Example:

~~~text
Target: 1 request every 10 ms.
Server stalls for 1 second.
Closed-loop client waits, skipping 100 scheduled requests.
Metrics only show one request taking 1 second.
~~~

### 34.1. Why Is This Wrong?

Real users/arrival streams keep arriving and queuing up. Not issuing expected requests causes latency histograms to omit the wait experienced by those arrivals.

### 34.2. Record Scheduled Start Times

An open-loop generator can log:

~~~text
scheduledAt
actualSentAt
completedAt
~~~

separating scheduling delay from service duration and end-to-end latency.

### 34.3. Tools with Correction Mechanisms

Some load/latency tools offer expected-interval correction modes. However, correction does not replace verifying whether the generator actually delivered target load. Always report requested, attempted, completed, timed-out, and dropped rates.

### 34.4. Tail Latency

Measure p50/p95/p99/p99.9 and maximums meaningfully given sample size and confidence. A 100-request test cannot represent p99.9; increase sample counts and measurement duration appropriately.

### 34.5. Timeouts Are an Outcome, Never Drop Them from Histograms

If 5% of requests time out, reporting p99 on only the 95% successes conceals SLO violations. Separate successful latency distributions from failure/timeout rates and compute service-level SLOs per definition.

## 35. Controlling the Load Generator Is Part of the Experiment

### 35.1. Do Not Let the Generator Become the Bottleneck

If the Java load client hits 100% CPU, network exhaustion, or GC pauses, low backend throughput may reflect the generator rather than the NoSQL store.

### 35.2. Generator Placement

A client co-located on the database machine differs from a client traversing a real network. Measure network latency, TLS, serialization, connection pools, and cross-AZ/region paths matching production deployment.

### 35.3. Connection Pooling

A benchmark opening a new TCP connection per request differs from a Java service using a driver pool. Conversely, a 2-connection pool can create an artificial bottleneck.

### 35.4. Async vs Blocking Clients

Async drivers sustain more in-flight operations with fewer threads, yet do not make queries free. Measure queue depth, outstanding futures, and timeout policies.

### 35.5. Avoid Mutating Payload Serialization in Tests

A generator using a different Gson/Jackson serializer than the real app can emit different BSON/JSON types, nesting, and byte sizes. For end-to-end benchmarks, go through the real API/driver path or verify serialization equivalence.

### 35.6. Report Actual Arrival Rate

If target rate is 20,000 ops/sec yet the generator only sends 12,000 ops/sec, never claim the database “met SLO at 20,000” just because the config requested it.

## 36. MongoDB: Document Size, Arrays, Indexes, and Query Shape

MongoDB fits many document workloads, yet a benchmark inserting only flat 1 KB documents misses:

- Long embedded arrays and variable-length fields.
- A collection with multiple secondary indexes.
- Queries by tenant/status/date with sorting.
- Partial updates vs full-document replacements.
- Read preference / read concern / write concern.
- Shard key distribution and jumbo/hot ranges.
- TTL indexes and background cleanup.

### 36.1. Illustrative Dataset

~~~json
{
  "tenantId": "T17",
  "orderId": "O101",
  "customerId": "U801",
  "status": "CONFIRMED",
  "createdAt": {"$date": "2026-11-14T08:00:00Z"},
  "totalMinor": {"$numberLong": "150000"},
  "items": [
    {"sku": "SKU-01", "quantity": 2, "unitPriceMinor": 75000}
  ]
}
~~~

This Extended JSON illustrates types; plain JSON files will not automatically preserve BSON types on insert unless the loader parses Extended JSON.

### 36.2. Query Classes

~~~javascript
db.orders.findOne({tenantId: "T17", orderId: "O101"});

db.orders.find({
  tenantId: "T17",
  status: "PENDING",
  createdAt: {$gte: startDate, $lt: endDate}
}).sort({createdAt: -1}).limit(50);
~~~

The generator must produce distributions for `tenantId`, `status`, and `createdAt` so queries exhibit representative selectivity.

### 36.3. Multikey Indexes

Indexing array fields carries different semantics and storage costs than scalar indexes. If 1% of orders contain 500 items, index fan-out can have major impact; do not omit the tail.

### 36.4. Sharding

Sharding solely by `tenantId` concentrates large tenants; hashed shard keys can force scatter-gather on range queries. Benchmarks must match production shard keys, indexes, and query routing.

### 36.5. Reading from Replicas

Read preference/concern alters both latency and freshness. Do not use secondary reads to advertise low p99 while ignoring stale/missing reads if the API requires read-your-writes.

### 36.6. Document Growth

Partial updates that steadily grow documents can carry different costs than fixed-size status updates. Model age and growth distributions.

## 37. DynamoDB: Key Access, Item Size, and Hot Partitions

DynamoDB operates by key/item/access pattern; benchmarks must specify:

- Partition key / sort key design.
- Point `GetItem` vs `Query` vs `Scan`.
- Item size distributions.
- Read/write consistency.
- Conditional writes, transactions, TTL.
- Secondary indexes and write amplification.
- Provisioned/on-demand capacity, throttling, and deployment account/table limits.

### 37.1. Key Shape Example

~~~text
PK = TENANT#T17#CUSTOMER#U801
SK = ORDER#2026-11-14T08:00:00Z#O101
~~~

60% of requests hitting T17 spread across thousands of customer keys behaves very differently from 60% of requests slamming a single PK.

### 37.2. Item Size and Capacity

DynamoDB meters capacity by item size, consistency, and API. A few-hundred-byte item differs from a few-hundred-KB item even though both are one `PutItem`.

Do not forecast capacity from 10,000 ops/sec alone without an item-size histogram. Transactional APIs and GSIs also have different capacity costs than non-transactional base-table writes.

### 37.3. Query Result Pages

`Query` has per-request pagination and size limits; reading 1,000 items may require multiple physical requests rather than one read operation just because the business API returns a list.

### 37.4. GSI Selectivity

GSI queries have different projections and consistency than base tables. Populate realistic value distributions in index keys; never use empty results as a proxy for real queries.

### 37.5. Hot Keys and Adaptive Behavior

Skewed key distributions can trigger throttling/latency spikes. While the service has partitioning and adaptive mechanisms, never assume they absorb every hot key. Measure actual throttles, consumed capacity, retries, and p99.

### 37.6. Reserved Capacity and Costs

When comparing DynamoDB schemas A vs B, document capacity mode, GSI count, transactional vs standard APIs, and request costs. Higher speed at multiples of cost is not a free win.

## 38. Cassandra/ScyllaDB: Partition Width, LSM, and Consistency

A wide-column table:

~~~sql
CREATE TABLE orders_by_customer (
  tenant_id text,
  customer_id text,
  created_at timestamp,
  order_id text,
  status text,
  total_minor bigint,
  PRIMARY KEY ((tenant_id, customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC);
~~~

### 38.1. Partition Width Distribution

If 80% of customers have 1–5 orders, 19% have 6–100, and 1% have thousands of orders, model this distribution. Uniform rows per partition hide wide-partition read and compaction costs.

### 38.2. Read Patterns

~~~sql
SELECT created_at, order_id, status
FROM orders_by_customer
WHERE tenant_id = ?
  AND customer_id = ?
LIMIT 50;
~~~

differs from:

~~~sql
SELECT * FROM orders_by_customer
WHERE tenant_id = ? AND customer_id = ?;
~~~

Reading an entire partition for a power user creates very different network and heap pressure than paginated reads.

### 38.3. LSM Steady State

Initial bulk ingest creates SSTables, then writes/updates/deletes introduce versions and tombstones; compaction strategy drives disk/network I/O. Long-running tests must observe compaction backlog, read/write amplification, and write stalls.

### 38.4. TTL / Time-Window Data

With a 7-day TTL and time-bucketed writes, include expired data and late writes rather than only fresh live rows.

### 38.5. Consistency and Replication

Measure with the application's CL and replication factor. A `ONE` read and a `QUORUM` read have different latency, availability, and freshness; never compare them directly ignoring the correctness contract.

### 38.6. Batch / LWT

If production uses LWT/conditional claims or logged batches, regular write benchmarks cannot substitute. Measure conflicts, retry rates, coordinator load, and cross-partition effects separately.

## 39. Redis: Key Distribution, TTL, Cache Churn, and Memory

Redis may act as a cache, queue, rate-limit store, or operational state store depending on architecture. Workloads must match its role.

### 39.1. Heterogeneous Redis Values

~~~text
product:detail      -> JSON String 2–20 KB
order:summary       -> Hash 100 B–2 KB
user:session        -> String 0.5–5 KB
notfound:product    -> Small negative sentinel, TTL seconds
rank:products       -> Sorted Set
~~~

### 39.2. Key Popularity and Eviction

Zipf distribution alongside cache capacity determines hit rates and churn. Uniform keys can artificially depress hit rates compared to a hot catalog; conversely, hammering one hot key makes cache results look unrealistically good.

### 39.3. TTL Distribution

Do not set a 300-second TTL on every key if production uses:

~~~text
session 30 min
product 5 min
negative 5 sec
temporary rate-limit bucket 1 min
~~~

Expirations per second drive expiration/eviction work and cache misses.

### 39.4. Memory Footprint

Redis per-key/value metadata overhead can dominate tiny payloads. 10 million 1-byte negative sentinels consume far more than 10 MB of RAM.

### 39.5. Benchmark Hit Rates Must Emerge from Workload

Forcing “cache hit rate = 95%” by polling the same key repeatedly misrepresents production. Generate realistic key popularity, working-set size, and TTLs, then **observe the hit rate**; if testing a fixed hit target, document it as a synthetic scenario.

### 39.6. Multi-Level Caches

Java applications often place local Caffeine in front of Redis. A local cache hit never appears in Redis metrics. Measure request rates at every tier when sizing Redis/NoSQL clusters.

## 40. Search/Analytics Workloads Are Not Point Reads

An OpenSearch/Elasticsearch system or analytics projection handles:

~~~text
Full-text query
Filters + sort
Aggregations
Top-k search
Deep pagination/scroll
Index refresh
Bulk indexing
~~~

### 40.1. Corpus Vocabulary Distribution

Generating 1 million documents containing identical `"test document"` text fails to simulate term frequency, field lengths, analyzers, and real inverted indexes.

### 40.2. Query Term Popularity

User search queries also have hot terms, long-tail rare terms, and misspellings. Always-unique queries exercise only the rare-term path.

### 40.3. Facet Cardinality

Aggregating by `country` (20 groups) differs from `customerId` (1 million groups). Generate accurate distinct values and group skew.

### 40.4. Query Result Size

Common keywords may match 30% of documents while rare ones match 5; top-k, sorting, and aggregation costs differ dramatically.

### 40.5. Ingest + Search Overlap

Index refreshes and segment merges during bulk ingest alter search latency. Never test queries solely against a static index if production indexes continuously.

## 41. YCSB and Benchmark Frameworks: Tools, Not Production Definitions

YCSB (Yahoo! Cloud Serving Benchmark) provides standard workload abstractions for evaluating key-value/database serving with configurable operation mixes and key selection distributions.

### 41.1. Value

- Shared methodology for repeatable comparisons.
- Configurable operation proportions.
- Built-in key selection distributions.
- Bindings for several stores.
- Basic throughput/latency telemetry.

### 41.2. Limitations

Preset workloads like read-heavy, update-heavy, or scan-heavy are **starting points**, not real application profiles.

If production queries secondary indexes on nested documents, a primary-key GET/UPDATE benchmark can lead to wrong conclusions.

### 41.3. Binding/Driver Semantics

When selecting a benchmark binding, verify:

- Driver/SDK version.
- Read/write concern.
- Batching behavior.
- Retries and timeouts.
- Data serialization types.
- Connection pool settings.
- Record field count/length.

### 41.4. Workload Mix and Byte Sizes

Even when “95% read” matches production, record sizes and key popularity may differ—requiring custom workloads/datasets or application-specific load tests.

### 41.5. Microbenchmarks vs End-to-End Tests

A driver-to-DB benchmark evaluates the storage path. End-to-end API load tests also capture Java JSON serialization, auth, caches, networking, and downstream calls. Both are valuable, answering different questions.

## 42. Instrumentation Needed at Every Layer

### 42.1. Client/Generator

~~~text
target ops/sec
actual sent ops/sec
completed ops/sec
in-flight requests
generator CPU/GC/network
timeout/cancelled/dropped
latency distribution by operation class
~~~

### 42.2. Java Service

~~~text
HTTP throughput and status
thread/connection pool utilization
queue wait time
GC pauses and heap allocation
cache hit/miss/negative hit
downstream retries
serialization CPU/bytes
~~~

### 42.3. Database

~~~text
CPU and memory
read/write IOPS and throughput
disk queue and utilization
per-node/per-shard load
cache/page hit rate
replication lag/quorum failures
compaction/flush/checkpoint
index usage
locks/conflicts/throttles
data size over time
~~~

### 42.4. Network

~~~text
latency between client/service/database
packets/bytes/sec
connection resets
TLS overhead
cross-AZ/Region traffic
~~~

### 42.5. Business Correctness

~~~text
duplicate order count
incorrect inventory reservations
stale-read incidents
lost updates
idempotency conflicts
data checksum mismatches
~~~

A benchmark that boosts throughput while producing wrong business outcomes is never a success.

## 43. Latency Histograms Must Tie Back to Input Distributions

A single aggregate p99 across mixed operations can hide slow queries:

~~~text
GET by ID:           p99=15 ms
Recent order list:   p99=70 ms
Old order list:      p99=900 ms
Bulk update:         p99=1200 ms
~~~

### 43.1. Break Down by Operation Class

Report p50/p95/p99 separately for GET, range, filter, INSERT, UPDATE, and DELETE.

### 43.2. Break Down by Item Size

~~~text
GET <4 KB
GET 4–64 KB
GET >=64 KB
~~~

### 43.3. Break Down by Tenant Tier

Enterprise vs small tenants can have starkly different p99 due to hot partitions and larger documents.

### 43.4. Break Down by Key Temperature

Hot-cache vs cold-disk reads. Aggregate p99 can drop after tuning simply because hot keys increased, even while cold-read p99 stayed unchanged.

### 43.5. Histograms Must Not Lose Resolution to Coarse Buckets

Use latency tools with suitable precision; avoid lumping 0–1000 ms into one wide bucket when the SLO is 80 ms.

### 43.6. Sample Size

Estimating p99.9 meaningfully requires enough tail samples and representative duration. Never publish a single p99.9 number after 1,000 requests without stating uncertainty.

## 44. Structuring a Test Plan by Data State

A plan can separate phases clearly:

| Phase | Dataset State | Workload | Goal |
|---|---|---|---|
| Preparation | Schema/indexes ready | Seed generator | Create base population |
| Settling | Newly seeded data | Reasonable maintenance/idle | Stabilize background |
| Warm-up | Cold or partially warm cache | Representative mix | Initialize caches/JIT |
| Baseline | Stable data and working set | Normal day | Measure steady state |
| Peak | Same distribution, higher rate | 30–60 min peak | Peak-hour SLO |
| Burst | Current data + hot keys | Short 2x spike | Queue/throttle/recovery |
| Aging | Growing data / TTL active | Long-running writes | Compaction/retention |
| Failure | Faulty replica/node/consumer | Same workload | Graceful degradation |
| Recovery | Recovering from fault | Continued workload | Catch-up/backlog |

Durations in the table are illustrative; run long enough to trigger the background cycles under study.

### 44.1. Phase Transitions Must Be Logged

Log timestamps when load ramps up, backups start, nodes go down, compaction spikes, and traffic returns to normal.

### 44.2. Do Not Merge Phases into One Meaningless p99

If a 10-minute warmup is slow and 50 minutes of steady state are fast, one combined p99 hides whether normal operations are healthy or restarts are slow. Report per phase.

### 44.3. Data Drift Within a Run

INSERT/DELETE alters the dataset. Over a 24-hour benchmark, key populations and working sets shift. Generators must handle newly created and deleted keys without generating unintentional invalid queries.

### 44.4. Recovery Does Not Mean Instant Throughput Return

After failover, pending writes, repair/compaction, cold caches, or streaming backlogs can keep p99 elevated for minutes. Record recovery time and backlog drain rate.

## 45. A/B Benchmarks Must Control Variables

Suppose you compare:

~~~text
A: MongoDB indexes {tenantId, createdAt}
B: MongoDB indexes {tenantId, status, createdAt}
~~~

### 45.1. Hold Dataset Equivalent

Both runs must share the same seed/schema versions, population, key popularity, size distribution, and workload phase if isolating the index change.

### 45.2. Hold Infrastructure Equivalent

Match node size, disk class, network, replica/shard topology, and client placement; otherwise differences may come from hardware.

### 45.3. Hold Consistency Contract Constant

Do not compare A on strong primary reads with B on eventual GSI reads and declare B faster if business requires strong reads.

### 45.4. Randomize Run Order / Carryover

Always running A before B can favor B via warm OS cache/JIT or penalize B via disk fragmentation. Alternate run order, reset state, or repeat runs as budget allows.

### 45.5. Multiple Repetitions

A single run can suffer noise from GC, background compaction, or cloud noisy neighbors. Run multiple iterations and report variance/ranges instead of cherry-picking the fastest run.

### 45.6. Do Not Overclaim Causality Beyond the Test Data

If B improves p99 on a synthetic dataset, the valid conclusion is **B improved on that configuration/workload**; production may differ, so validate with shadow/canary rollouts.

## 46. Beyond Baseline Stress: Stress One Dimension at a Time

To learn system sensitivities, run controlled stress scenarios:

### 46.1. Size Stress

Increase the share of >64 KB records from 1% to 5% while keeping key popularity and operation mix fixed.

### 46.2. Skew Stress

Hold total requests/sec fixed and shift uniform → Zipf s=0.8 → s=1.1 to inspect hot partitions/caches/lock contention.

### 46.3. Working-Set Stress

Hold QPS and document size fixed, expanding the working set from 4 GB to 40 GB to inspect cache eviction and disk I/O.

### 46.4. Write Mix Stress

Hold QPS fixed, increasing writes 10% → 30% → 50% while watching write stalls, replication lag, and compaction.

### 46.5. TTL/Deletion Stress

Keep live document count nearly constant while increasing overwrite/delete rate, watching tombstone backlogs and reads.

### 46.6. Tenant Hotspot Stress

Hold overall QPS fixed, increasing the top tenant's share from 20% to 60%, measuring fairness and per-partition throttling.

### 46.7. Burst and Failure Stress

Keep the normal profile, inject a spike, and fail a replica/node in an authorized test environment; track throughput, p99, and recovery.

### 46.8. Do Not Mix Every Extreme and Call It Baseline

Raising size, skew, writes, and retries simultaneously helps find a combined breaking point, yet obscures individual bottlenecks. Run both single-factor tests and combined worst-case tests.

## 47. Post-Test Correctness Verification

A database can respond very fast if writes are rejected, queries return empty, or the generator ignores response payloads.

### 47.1. Count Reconciliation

Given:

~~~text
Initial records: 1,000,000
Committed unique inserts: 100,000
Committed deletes: 20,000
No duplicate IDs or TTL expiry within scope
~~~

Expected final count:

\[
1,000,000+100,000-20,000=1,080,000.
\]

The “unique committed” condition matters: uncontrolled retries/idempotency or TTL expirations can shift counts.

### 47.2. Sampled Value Checks

Re-read a sample of records after writes, checking expected status, version, amount, and array length. Under eventual consistency, wait past watermarks or read from an authoritative source before flagging mismatches.

### 47.3. Lost Updates

Under concurrent updates, verify version/conditional outcomes and business invariants. If two writers both report “success” while one update vanishes, high throughput is untrustworthy.

### 47.4. Duplicate Effects

With order-creation retries, verify one `operationId` did not produce two orders or two payment captures. Count both attempts and logical outcomes.

### 47.5. Time and TTL Checks

Verify expired data respects read contracts, unexpired data is still returned, and stale replication does not skew conclusions in strong-read use cases.

### 47.6. Query Result Cardinality

If a range-GET workload expects a median of 20 rows yet observes median 0, the benchmark is measuring empty-query paths. That is a test-data bug, not a latency achievement.

## 48. What Does a Reproducible Performance Report Need?

Sample report template:

~~~yaml
experimentId: orders-peak-2026-11-14
dataset:
  generatorVersion: 3
  configHash: sha256-example
  seed: 20261114
  orderCount: 20000000
  logicalBytes: 60000000000
  schemaVersion: 2
  sizeBuckets: [small, medium, large]
  tenantSkewModel: tiered
  keyPopularity: zipf_s_0_9
workload:
  pointReadPercent: 45
  rangeReadPercent: 25
  insertPercent: 10
  updatePercent: 15
  deletePercent: 5
  offeredRateOpsPerSecond: 12000
  loadModel: open_loop
environment:
  cacheState: warm
  topology: example-replicated-cluster
  consistency: application-contract
results:
  actualSentOpsPerSecond: null
  completedOpsPerSecond: null
  p99ByOperation: {}
  errorRate: null
  physicalAttemptAmplification: null
~~~

This is an illustrative report structure, not real measurement output or a specific product configuration. Populate `null` fields from telemetry.

### 48.1. Environment Metadata

Record engine/version, driver/version, node count, disk/network, replication/consistency, indexes, cache capacity, and performance-relevant settings.

### 48.2. Time Window Metadata

Record phase intervals, warmup duration, start/end timestamps, dataset mutations, and background maintenance.

### 48.3. Throughput Cannot Omit Errors

A run at 50,000 requests/sec with 20% timeouts should never be declared better than 40,000 requests/sec with 0.1% errors based on offered throughput alone.

### 48.4. Cost and Durability

If a schema increases throughput by 20% while doubling disk usage/gateway costs or weakening durability/consistency, report those trade-offs explicitly.

## 49. Common Mistakes

| Mistake | Consequence | Better Approach |
|---|---|---|
| Every record is 1 KB | Misses long tail | Generate size/nesting histograms |
| Measure only mean document size | Hides oversized records | p50/p95/p99/max and access-weighted |
| Body filled with `'A'` | Artificially high compression | Realistic entropy and schema |
| Uniform keys when production is skewed | Misses hot partitions | Zipf/hotset from telemetry |
| Uniform tenants | Hides enterprise hotspots | Tiered tenant size/traffic |
| Independent field generation | Wrong query selectivity | Conditional/correlated sampling |
| 90% GET without query shapes | Misses range/scan cost | Operation templates |
| Read/write mix counts API methods only | Misses downstream writes/reads | Logical + physical attempts |
| No pre-seeded data | Indexes/disk unrealistically small | Full-scale base population |
| Benchmark volume is 1% of production | Everything fits in cache | Scale to target |
| Secondary indexes disabled | Write cost too low | Build production indexes |
| Omit TTL/deletes/backfills | No tombstones/compaction | Realistic lifecycle |
| Update random cold keys instead of hot keys | Misses contention | Hot update distribution |
| Test only average RPS | Misses bursts | Time-varying rates |
| Closed-loop generator reports target RPS | Coordinated omission | Scheduled arrivals and actual rate |
| Drop timeouts from p99 | Hides failures | Report errors/timeouts separately |
| Cache always 100% warm | Overly fast reads | Cold/warm/mixed scenarios |
| Skip dataset reset between A/B runs | Uncomparable results | Snapshot/config/seed |
| Treat empty GSI reads as fast GETs | Path unlike production | Match consistency/query semantics |
| Queries always return 0 rows | Artificially good p99 | Result cardinality distribution |
| Report only cluster average CPU | Hides 100% shard | Per-node/per-partition metrics |
| 2-minute run concludes LSM steady state | No compaction backlog yet | Long-running aging test |
| Random tests contain real PII | Security risk | Synthetic/approved anonymization |
| Record seed without generator version | Unreproducible | Seed+config+code+snapshot |
| Count failed writes as successful throughput | False performance | Accepted/committed/error breakdown |
| Ignore fairness | Small tenants starved | p99 by tenant tier |
| Skip post-test record count check | Silent data loss/duplication | Reconciliation |

## 50. Checklist for Designing Representative Datasets

### 50.1. Data

- Do we have BSON/JSON/item size histograms rather than just a mean?
- Are nested arrays, optional fields, string entropy, and schema versions realistic?
- Do tenant cardinality, tiers, and record counts match distributions?
- Are correlations preserved among tenant, age, status, and record size?
- Are historical data, TTL, expired/deleted, and late-arriving records included?
- Are indexes, replicas, and partition keys aligned with deployment?

### 50.2. Traffic

- How many DB requests does each user journey generate?
- What are the point GET, range, filter, scan, update, insert, and delete ratios?
- How do reads distribute across hot vs cold keys?
- Are time-of-day peaks, bursts, and batch jobs represented?
- Are retries/speculative attempts and consistency levels accurate?
- What are query result sizes, page depths, and positive vs missing ratios?

### 50.3. Experiment

- Are base population scale and warmup appropriate?
- Is open-loop vs closed-loop clearly defined?
- Are actual sent vs target offered rates recorded?
- Do generator CPU/GC/network have sufficient headroom?
- Does the run last long enough for compaction/TTL/maintenance to reflect steady state?
- Do A/B tests keep dataset, schema, and infrastructure identical?

### 50.4. Measurement

- Are p50/p95/p99 broken down by operation, size, tenant, and hot/cold?
- Are completed throughput, errors, throttles, and timeouts recorded?
- Are CPU, I/O, memory, compaction, replication, and per-partition metrics collected?
- Are post-test count/checksum/business invariant checks run?
- Are config, seed, generator version, and actual data profiles archived?

## 51. Exercise 1 — Why Same Average Size Is Not Representative

Two datasets have the same record count:

~~~text
Dataset A:
  100% documents = 4 KB

Dataset B:
  90% documents = 1 KB
   9% documents = 8 KB
   1% documents = 220 KB
~~~

Tasks:

1. Compute the mean record size of B.
2. Why does B have a mean near A yet potentially a very different p99 response size?
3. If only 1% of records are large yet 25% of GETs hit that group, how does the access-weighted mean change?
4. State the impacts on serialization, compression, network, and max item size.
5. Design a histogram sampler instead of a fixed-size generator.

## 52. Exercise 2 — Estimating Logical Storage

A system has:

~~~text
Orders:        20,000,000 × 3 KB
Order events: 100,000,000 × 0.5 KB
Customers:     2,000,000 × 1.5 KB
~~~

1. Compute logical GB in decimal units.
2. If replication factor=3, why is logical GB ×3 only a rough estimate?
3. What overheads are missing?
4. If each order has 3 secondary indexes, what additional measurements are needed?
5. How much headroom is needed for compaction/index rebuilds per engine characteristics?

## 53. Exercise 3 — Estimating Growth and Retention

A system writes 2,000 events/sec at 1 KB average size with 30-day retention.

1. Compute events/day.
2. Compute logical ingest GB/day.
3. Compute 30-day logical bytes in ideal steady state.
4. If 10% of records are expired while tombstones have not been compacted, how does disk usage differ from logical count?
5. If nighttime traffic doubles, is the daily-average calculation still sufficient?
6. Sketch a multi-day scenario including TTL sweeps and compaction.

## 54. Exercise 4 — Choosing a Key Distribution

A system has 1 million keys. Telemetry shows the top 5% of keys receive 70% of GETs.

1. Does uniform key selection represent this system?
2. Design a 70/30 two-tier sampler.
3. Compare the two-tier sampler with Zipf.
4. If hot keys shift hourly, how must the generator adapt?
5. If hot keys share one partition, how is throughput impacted?

## 55. Exercise 5 — Modeling Tenant Skew

A SaaS platform:

~~~text
10,000 tenants total.
100 enterprise tenants produce 60% requests.
900 growth tenants produce 25%.
9,000 small tenants produce 15%.
~~~

1. Compute average traffic share per tenant in each tier.
2. If records/tenant also differ, which two separate distributions are needed?
3. Generate `tenantId` by request share without giving every enterprise tenant identical traffic.
4. If the top enterprise tenant spikes 10x for 1 minute, which metrics reveal a hot partition?
5. Propose a fairness SLO for small tenants.

## 56. Exercise 6 — Designing Meaningful Read/Write Ratios

A dashboard shows:

~~~text
GET by ID 45%
GET list 25%
INSERT 10%
UPDATE 15%
DELETE 5%
~~~

1. Compute total read/write ratio by operations.
2. Why is “70% read ratio” insufficient?
3. If `GET list` returns 50 rows and `GET by ID` returns 1, compare response bytes assuming equal row size.
4. If `UPDATE` is a conditional write on hot keys, what is the contention impact?
5. Propose distributions for page size, key popularity, update-field shapes, and error paths.

## 57. Exercise 7 — Operation Ratio Differs from Byte Ratio

A workload has 90% 1 KB GETs and 10% 100 KB INSERTs.

1. Over 100 operations, compute logical read bytes.
2. Compute logical write bytes.
3. Despite more reads, which type carries greater logical payload?
4. How can replication and indexes amplify write I/O further?
5. Propose measuring actual database IOPS and bytes/sec rather than payload math alone.

## 58. Exercise 8 — Cardinality Distribution and Selectivity

One million Orders have:

~~~text
status:
  CONFIRMED  62%
  DELIVERED  20%
  PENDING    10%
  CANCELLED   5%
  REFUNDED    2%
  FAILED      1%
~~~

1. Roughly how many records does a `status=PENDING` filter match with no other predicates?
2. If a generator produces uniform statuses, by how much is the estimate off?
3. Pick two query templates distinguishing low vs high selectivity.
4. If `status` depends on tenant tier and record age, how should it be generated?
5. Which metrics reveal query scan/return ratios?

## 59. Exercise 9 — Working Set vs Dataset

~~~text
Total records: 100 million.
Hot records in one day: 2 million.
Mean logical size of a hot record: 5 KB.
Redis cache estimated effective capacity: 6 GB.
~~~

1. Compute logical hot working-set bytes.
2. Why can you not infer cache hit rate simply by dividing 6 GB / 10 GB?
3. How do Zipf and record-size correlation impact cache efficiency?
4. Propose one warm-cache and one cold-cache test.
5. Describe how to measure working set over 5 minutes and 24 hours.

## 60. Exercise 10 — Index Builds and Steady State

You want to measure INSERTs with 5 indexes in MongoDB.

1. If you seed 20 million records with indexes disabled and measure writes before building indexes, is that representative of production?
2. Distinguish bulk-load performance from steady-state insert throughput.
3. If an index build runs mid-test, should it be reported as a separate phase or merged?
4. How do queries by tenant/status/createdAt depend on NDV and correlation?
5. If 1% of documents contain a 500-item array, how do multikey indexes behave differently?

## 61. Exercise 11 — Cassandra Partition Width

An `orders_by_customer` table has distribution:

~~~text
80% customers: 1–5 orders.
19% customers: 6–100 orders.
 1% customers: 1,000–20,000 orders.
~~~

1. Why does testing a uniform 10 orders/customer misjudge performance?
2. How does a `LIMIT 50` query differ from a full partition scan?
3. What are the impacts on network, memory, and compaction?
4. If data has experienced heavy DELETEs/TTL, what must the generator add?
5. Propose metrics for wide/hot partitions and read amplification.

## 62. Exercise 12 — DynamoDB Hot Partitions

Schema:

~~~text
PK = TENANT#T17
SK = ORDER#<timestamp>#<orderId>
~~~

Tenant T17 accounts for 65% of writes and has millions of orders.

1. Why can one PK become a bottleneck even on an auto-scaling service?
2. Propose a customer- or hash-bucketed PK.
3. How do fan-out reads change after bucketing?
4. With items ranging 1–200 KB, does consumed capacity depend solely on ops/sec?
5. List the throttle, latency, and consumed-capacity metrics to collect.

## 63. Exercise 13 — Redis TTL and Cache Churn

Redis holds:

~~~text
product details: 5 min TTL
session:        30 min TTL
negative keys:   5 sec TTL
rate limit:      1 min TTL
~~~

1. If a generator sets a 5-minute TTL on every key, what skew does it introduce?
2. When 100,000 negative entries expire simultaneously, what can happen?
3. In what two ways do jitter and single-flight help?
4. Why do working set and Zipf govern cache hit rates?
5. With Caffeine in front of Redis, how do you know how many API GETs actually reach Redis?

## 64. Exercise 14 — Open-Loop and Coordinated Omission

A closed-loop generator has 100 users, each sending a new request only after the previous finishes. When the server hangs for 2 seconds, generator throughput drops sharply.

1. Why does this hide real-traffic backlog?
2. Design a 5,000 ops/sec open-loop target with bounded outstanding requests.
3. Distinguish `scheduledAt`, `actualSentAt`, and `completedAt`.
4. If the generator sends only 3,000 ops/sec because its CPU is maxed, can you claim the system sustains 5,000 ops/sec?
5. If 10% of requests time out, why is reporting only success p99 incomplete?

## 65. Exercise 15 — Little's Law

A stable system processes 8,000 requests/sec at 25 ms mean total latency.

1. Estimate mean concurrent requests via Little's Law.
2. If throughput stays 8,000 while mean latency climbs to 200 ms, how does estimated concurrency change?
3. If offered rate is 15,000 yet throughput is only 8,000 with continuously growing queues, is the system still stable?
4. Why does adding client threads fail to automatically increase backend capacity?
5. Choose max-outstanding and rejection metrics for the generator.

## 66. Exercise 16 — Long-Term LSM Testing

Cassandra handles 10,000 updates/sec in hour 1 with low p99. After 8 hours, p99 rises and disk usage climbs.

1. Which background processes can cause this behavior?
2. How should compaction backlog, write stalls, tombstones, and disk headroom be measured?
3. Why is a 10-minute benchmark after a clean bulk load insufficient?
4. With a 7-day record TTL, does a 4-hour test capture the full lifecycle?
5. Design an aged dataset or extended test within environment constraints.

## 67. Exercise 17 — Synthetic Data Ignoring Relationships

A generator creates:

~~~text
Order.customerId chosen uniformly among all customers.
Order.total chosen randomly unrelated to line items.
Order.status chosen uniformly across all ages.
~~~

1. List three common deviations from real business data.
2. Why can invalid totals make a benchmark measure rejection paths?
3. Design sampling conditional on `tenantTier`, `orderAge`, and `customerActivity`.
4. Enforce `createdAt <= paidAt <= shippedAt` whenever those timestamps exist.
5. Propose histogram/aggregate checks to confirm the generator produces intended data.

## 68. Exercise 18 — Comparing Two Indexes

Compare MongoDB:

~~~text
Config A index: (tenantId, createdAt)
Config B index: (tenantId, status, createdAt)
~~~

1. List variables that must stay identical between A and B.
2. If B runs second on already-warmed data, why is the comparison unfair?
3. Which query templates benefit B, and when?
4. Should write cost and index storage be measured alongside read p99?
5. Propose multiple runs and variance analysis.
6. When should you shadow/canary in production rather than concluding directly?

## 69. Exercise 19 — Designing a Load Test Report

A benchmark yields:

~~~text
Offered:   20,000 ops/sec
Sent:      17,000 ops/sec
Completed: 15,000 ops/sec
Timeout:    2,000 ops/sec
Generator CPU: 98%
DB CPU:        42%
~~~

1. Can you conclude DB max capacity is 15,000 ops/sec?
2. Which indicators point to a generator bottleneck?
3. What additional metrics are needed: in-flight, queue, network, per-node CPU?
4. How should p99 be reported per operation/error group?
5. What warnings about actual vs target rate must be included in the report?
6. How would you redesign the load client or distribute the generator?

## 70. Exercise 20 — Building a Complete Workload Matrix

An ordering platform has:

~~~text
1 million customers
20 million orders
10 thousand tenants
Read-heavy normal day
Write-heavy import phase
Some power users have thousands of orders
Orders retain 12 months
~~~

Design requirements:

1. Histograms for order size and `lineItemCount`.
2. Tenant tier distribution (storage vs traffic).
3. Status distribution conditional on age.
4. Read key distribution (Zipf or moving hotset).
5. Point/range/filter query templates.
6. Write mix covering insert, status update, and delete.
7. TTL/retention/backfill scenarios.
8. Base dataset seed/rebuild plan.
9. Warm-up, normal, peak, burst, and failure phases.
10. SLIs for p95/p99/error/compaction/cache hit/correctness.
11. Benchmark configuration reproducible from seed and generator version.

## 71. Summary: Only Representative Data Produces Meaningful Measurements

A benchmark is not valid merely because SQL/CQL/NoSQL operations succeeded and the p99 chart looks pretty. It is useful only when it faithfully represents **what the system will actually have to process**.

Principles to remember:

1. **Start from user journeys and load-testing questions.** A generic read/write ratio omits query shapes, result sizes, consistency rules, and backend operations.
2. **Generate accurate size distributions.** Matching production's mean without p95/p99 and large nested arrays misrepresents network, I/O, compression, and tail latency.
3. **Generate accurate access distributions.** Uniform, Zipf, 80/20 hotsets, and moving hotsets create distinct cache and partition contention profiles.
4. **Preserve tenant skew and correlations.** Large tenants, hot recent requests, hot updates, and oversized records frequently coincide.
5. **Make read/write ratios meaningful.** Separate point GET, range, filter, INSERT, partial UPDATE, DELETE, retries, and business transactions.
6. **Account for bytes, not just operations.** 90% small GETs may transfer fewer logical payload bytes than 10% large writes.
7. **Match the production data model.** Document nesting, indexes, partition keys, sort keys, UDTs, GSIs, Redis TTLs, and query shapes dictate cost.
8. **Build datasets with realistic scale and age.** A warm-cached million-record set is not equivalent to hundreds of millions of records with tombstones, compaction, index churn, and retention.
9. **Observe working sets and cache states.** Cold, warm, and mixed caches paired with realistic key popularity reveal p99 and throughput under each condition.
10. **Specify open-loop vs closed-loop explicitly.** Never let clients waiting on the server throttle offered load and claim the system handles peak; guard against coordinated omission.
11. **Measure actual offered/sent/completed rates and failures.** A 20,000 ops/sec target does not mean the generator actually sent or the database committed that many operations.
12. **Measure across dimensions.** p99 by operation, size, tenant, and hot/cold; CPU, disk, compaction, replication, throttling, and network per node/partition.
13. **Reconcile correctness.** Record counts, business invariants, duplicate writes, lost updates, and query result cardinalities are part of performance reporting.
14. **Make experiments reproducible.** Archive seeds, generator versions, config hashes, dataset snapshots, engine/driver versions, indexes, and phase timings.
15. **Run controlled comparisons.** Change one variable at a time to isolate its effect; run combined stress separately to find breaking points.
16. **Never mishandle sensitive data.** Synthetic data preserving histograms and correlations is far safer than raw production dumps in most settings.

To sanity-check before running a benchmark, ask:

> **“If real data has long-tail sizes, a handful of very hot tenants, reads concentrated on fresh records, and writes mutating the same partitions for hours, do this dataset and operation sequence create those exact pressures—or am I benchmarking an artificially easy world?”**
