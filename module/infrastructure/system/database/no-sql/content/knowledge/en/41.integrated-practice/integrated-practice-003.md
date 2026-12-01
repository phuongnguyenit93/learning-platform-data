# Designing Keys and Partitions for Skewed Data

A NoSQL design can perform well on uniform test data yet fail immediately in production: one large customer generates most of the traffic, one flash-sale product receives tens of thousands of updates per second, new records all land in the latest time range, or one partition grows huge while others stay nearly empty. Adding nodes does not automatically fix this if most work remains pinned to **one hot key**, **one replica group**, or **one logical partition**.

This practice focuses on **designing keys and partitions for skewed data** in NoSQL: measuring real distributions, identifying access patterns, predicting hotspots, selecting partition keys, routing, load testing, and adapting when initial assumptions shift.

**Key takeaway:** A good partition key does more than distribute record counts fairly evenly; it distributes **read/write load and storage**, supports **critical queries with acceptable fan-out**, preserves **atomicity and consistency constraints**, and handles **hot tenants/keys** and scaling as load grows.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **primary key**, **partition/shard key**, **sort/clustering key**, **logical partition**, **physical partition**, **shard**, and **replica**.
2. Distinguish **data skew**, **request skew**, **read/write skew**, **hot key**, **hot partition**, **hot shard**, and **temporal hotspot**.
3. Measure and describe distributions using **top-k share, percentiles, cardinality, Gini, load skew ratio, and time-based heatmaps**.
4. Build an **access pattern table** before choosing keys, covering filters, ordering, latency, write rate, consistency, TTL, and atomicity.
5. Compare **range**, **hash**, **composite**, **tenant-aware**, **time bucket**, **salting/bucketing**, and **directory-based routing**.
6. Explain the difference between **high-cardinality keys** and **keys that actually distribute work**, and why hashing alone cannot solve a hot logical key.
7. Design specifically for **event append**, **order lookup**, **tenant timelines**, **inventory counters**, **leaderboards**, and **time-series/latest-first** workloads.
8. Bound **fan-out, write amplification, read amplification, storage/replica footprint, and headroom**.
9. Write Java examples to **generate skewed data, compute statistics, map buckets, plan queries**, and support key-version migrations.
10. Prepare **load test suites, observability, runbooks, and resharding plans** before production rollout.

> **Scope:** The numbers, tenant names, scales, and configurations below are simulated practice scenarios, **not measured benchmarks of any specific engine**. When applying them to MongoDB, Cassandra/ScyllaDB, DynamoDB, Cosmos DB, Redis Cluster, or Elasticsearch/OpenSearch, follow the exact semantics, limits, and version behavior of your deployment.

## 2. Running scenario: multi-tenant order platform

A Java application manages orders for 5,000 business customers (tenants). Each order can contain multiple items; users look up orders by ID and view lists of recent orders. Meanwhile, a flash sale drives continuous concurrent traffic to the same SKU.

### 2.1. Simulated scale

| Characteristic | Illustrative value |
| --- | ---: |
| Number of tenants | 5,000 |
| Long-term stored orders | 200 million |
| Logical Orders + metadata storage | 12 TiB |
| Normal writes/updates | 4,000 operations/s |
| Peak writes | 20,000 operations/s |
| Normal reads | 30,000 operations/s |
| Largest tenant T-A | 45% of total write traffic during flash sale |
| Top 10 tenants | 72% of writes during flash sale |
| Hottest SKU | 30% of reservation traffic |
| `GET Order` requirement | p99 under 150 ms |
| Recent list requirement | p99 under 250 ms |
| Critical reservation | Never deduct stock twice |

This distribution is intentionally **uneven**. It poses three distinct problems:

- T-A generates **9,000 writes/s** out of the 20,000 writes/s peak.
- The top 10 tenants generate **14,400 writes/s**, while all remaining tenants produce 5,600 writes/s.
- A hot SKU can funnel atomic updates onto the same stock record or replica group.

A sound distributed design must separate **hot tenants**, **hot SKU/state invariants**, and **temporal hotspots**, because they do not always share the same solution.

### 2.2. Sample entity

~~~json
{
  "tenantId": "T-A",
  "orderId": "O-20261114-000001",
  "customerId": "C-789",
  "createdAt": "2026-11-14T11:31:00Z",
  "status": "PAID",
  "amountMinorUnits": 259900,
  "currency": "VND",
  "items": [
    {"sku": "SKU-HOT", "quantity": 1},
    {"sku": "SKU-OTHER", "quantity": 2}
  ],
  "version": 7
}
~~~

A business domain spans distinct data shapes:

~~~text
Orders: mutable aggregate, lookup/update by tenant + orderId
OrderEvents: append-only audit history, often time-ordered
Inventory: mutable per SKU/warehouse stock invariant
OrderTimeline: query latest orders for a tenant
Search/Analytics: flexible cross-tenant filters or aggregates
~~~

**Do not force every collection or table into the same partition-key strategy.** A key that works well for an append-only event timeline can be terrible for an inventory counter, and vice versa.

### 2.3. Questions that must be answered

1. If `tenantId` is the partition key, does T-A collapse into a single logical partition?
2. If randomly distributed `orderId` is used, how many partitions must `latest 50 orders of T-A` scan?
3. If `createdAt` is range-partitioned, do new writes pile onto the end of the time range?
4. If T-A is split across 16 buckets, how do fan-out and correctness change?
5. How do you guarantee `reserve(SKU-HOT)` never oversells if stock keys are split?
6. When migrating from key v1 to v2, how are indexes, CDC consumers, idempotency, and pagination cursors affected?

## 3. Terminology: same word “key,” different roles

| Concept | Role | Example |
| --- | --- | --- |
| Business identity | Identifies an entity in the domain | `(tenantId, orderId)` |
| Primary key | Identifies a record in API/schema | Key or tuple depending on engine |
| Partition/shard key | Selects logical partition or routing target | `tenantId`, `hash(orderId)`, `tenantBucket` |
| Sort/clustering key | Record ordering inside a partition or index | `createdAt DESC, orderId` |
| Logical partition | Group of records sharing a partition identity | All events of tenant T-A on day D |
| Physical partition/shard | Physical storage/routing unit or larger container | Shard node group, service partition |
| Replica | Copy for HA, reads, and durability | RF=3 or managed replica set |
| Index key | Accelerates an access path without necessarily moving placement | `(tenantId, status)` |
| Bucket/salt | Extra component to split hot workloads | `(tenantId, bucket)` |
| Routing directory | Lookup mapping key ranges/tenants to shards | `T-A -> [shard-2, shard-5]` |

For instance, `tenantId#07` is only a **bucket identity**; the engine may hash that value and map it onto physical partitions. **16 buckets do not guarantee 16 independent nodes or 16 independent physical partitions.**

### 3.1. Sharding differs from replication

~~~text
Logical keyspace
  ├── Shard 0 -> Replica A, B, C
  ├── Shard 1 -> Replica D, E, F
  └── Shard 2 -> Replica G, H, I
~~~

Sharding divides **data and work ranges**; replication stores **multiple copies** of each shard. Replication factor 3 does not triple the write throughput of a hot key when every mutation must serialize or coordinate on the same logical item or partition.

### 3.2. “Balanced data” differs from “balanced load”

Two shards each hold 2 TiB, yet:

~~~text
Shard A:  500 req/s
Shard B: 9,500 req/s
~~~

Equal storage size **does not** imply equal CPU, disk IOPS, network usage, or p99 latency. One hot key inside Shard B can bottleneck throughput even while Shard A sits nearly idle.

### 3.3. Physical capacity is not just node count

Adding nodes helps when you can **move or split hot partitions**. If all writes must update one document via compare-and-set, adding machines cannot break that serialization point. You must change the **data model or domain coordination protocol**, not merely add servers.

## 4. Measuring skew before designing

### 4.1. Data skew and traffic skew

**Data skew:** uneven distribution of storage bytes, record counts, or record sizes.

**Traffic skew:** uneven distribution of request counts or resource cost—for example, one tiny key serving huge GET/s.

**Temporal skew:** activity concentrated by time window, especially new writes piling onto the trailing edge of a key range.

**Access skew:** a subset of records accessed disproportionately compared to the rest, often showing heavy-tail/Zipf-like behavior.

Never equate record counts with **read/write IOPS**. A write that updates multiple indexes/replicas or a large analytical scan costs far more than a point GET.

### 4.2. Top-k share

\[
\mathrm{TopKShare}=
\frac{\sum_{i=1}^{k} w_{(i)}}{\sum_{i=1}^{N} w_i}
\]

where \(w_i\) is the writes/reads/cost of key or tenant \(i\), and \(w_{(i)}\) is sorted in descending order.

Example:

~~~text
T-A:   45%
T-B:   10%
T-C:    6%
T-D:    5%
T-E:    3%
T-F:    3%
T-G:    2%
T-H:    2%
T-I:    2%
T-J:    2%
Others: 20%
~~~

In this illustration, Top1=45% and Top10=80% (different from the Top10=72% assumption in Section 2.1 because this is an **independent example distribution**). In real reports, never mix different distributions or observation windows.

### 4.3. Max-to-mean load ratio

Suppose 8 shards have write QPS:

~~~text
S0:  400
S1:  500
S2:  600
S3:  650
S4:  700
S5:  750
S6:  800
S7: 5,600
~~~

Total = 10,000 writes/s, mean = 1,250 writes/s/shard.

\[
\mathrm{SkewRatio}=\frac{\max_i w_i}{\operatorname{mean}(w)}
=\frac{5600}{1250}=4{,}48
\]

Max-to-mean = **4.48** means one shard carries 4.48 times the average load. However, also measure **actual capacity**: a hot shard might run on stronger hardware or handle operations with different resource costs.

### 4.4. Gini coefficient

Gini summarizes inequality across a load distribution:

\[
G=\frac{\sum_{i=1}^{n}\sum_{j=1}^{n}|x_i-x_j|}
{2n\sum_{i=1}^{n}x_i}
\]

When all \(x_i\) are equal, \(G=0\); approaching 1 means load is heavily concentrated as \(n\) grows. Never use Gini as a substitute for per-partition hotspot detection: one key taking 30% of traffic is still dangerous even if the overall Gini across many keys looks moderate.

### 4.5. Zipf-like workload

In many workloads, keys at rank \(i\) appear with probability roughly:

\[
p_i\propto \frac{1}{i^\alpha}
\]

where \(\alpha\) tunes skewness. This is a **synthetic load-generation model**, not a claim that real data strictly follows Zipf. Incorporate **real production top-k histograms** whenever available.

### 4.6. Multi-dimensional distributions

Inspect skew across multiple dimensions:

~~~text
tenantId × operationType
tenantId × hour / burst window
tenantId × status
sku × warehouse
partitionKey × write/read/scan cost
shard × CPU/IO/network
requestRoute × fanout
~~~

If reads and writes are lumped together, a tenant with heavy cached reads might look hotter than a tenant doing expensive writes despite very different shard I/O.

## 5. Load-balance formulas: calculate the lower bound first

Given \(N\) independent logical partitions or physical processing units and total request rate \(R\), the ideal average is:

\[
R_{\mathrm{ideal}}=\frac{R}{N}
\]

However, if a single indivisible key receives rate \(r_{\mathrm{hot}}\), then under any placement:

\[
R_{\mathrm{maxPartition}}\ge r_{\mathrm{hot}}
\]

For example, with 20,000 writes/s across 16 shards, ideal load is 1,250 writes/s per shard. If T-A generates 9,000 writes/s and all of T-A sits in one partition:

\[
R_{\mathrm{maxPartition}}\ge 9\,000
\]

T-A alone already creates **7.2×** the ideal average. Even if hashing places T-A onto a random shard, the problem **does not disappear**.

### 5.1. If T-A is split into 12 buckets

Assuming T-A's writes are spread uniformly and independently across those buckets:

\[
\frac{9000}{12}=750\ \mathrm{writes/s/bucket}
\]

Other traffic still needs capacity, and **12 buckets are not guaranteed to map to 12 distinct physical shards**. Internal hot subkeys (such as one Order or SKU) can still cause contention.

### 5.2. Do not treat even division as a guarantee

Randomly bucketed write counts fluctuate; multiple buckets can land on the same host; read and transactional fan-out behave differently from writes. You must **load test and measure mapped partitions/shards** rather than claiming SLO compliance solely from 9,000/12.

### 5.3. Capacity by cost, not request count alone

If a small GET costs 1 cost unit, an update + index write costs 10 units, and a scan costs 1,000 units, total workload cost is:

\[
C=\sum_{\mathrm{operationType}\ t}r_t c_t
\]

Key design should balance **cost per partition** rather than raw record counts. On managed services, use real metrics such as consumed request units, capacity units, or throttled requests instead of synthetic cost weights.

## 6. Start with access patterns, not “what should I hash?”

NoSQL engines typically optimize for a **known set of predictable queries and writes**, rather than treating arbitrary predicates equally. Document concrete access patterns before picking a partition key:

| ID | Query/Operation | Filter, sort | Peak rate | Requirements |
| --- | --- | --- | ---: | --- |
| AP1 | `GET /tenants/{t}/orders/{id}` | `tenantId`, `orderId` | 15,000/s | Point lookup, low p99 |
| AP2 | List 50 newest orders for tenant | `tenantId`, `createdAt DESC` | 4,000/s | Stable cursor, recent-first |
| AP3 | List orders for customer | `tenantId`, `customerId`, time | 3,000/s | Never scan whole tenant |
| AP4 | Create Order | tenant + globally unique order ID | 20,000/s | No duplicates |
| AP5 | Update status by ID | `tenantId`, `orderId`, version | 8,000/s | CAS/idempotency |
| AP6 | Reserve stock | `sku`, `warehouse`, quantity | 10,000/s | Zero oversell |
| AP7 | Aggregate daily revenue | tenant + date range | batch | Eventual read model acceptable |
| AP8 | Query Order audit events | tenant + order + sequence | 2,000/s | Strict version order |

Rates in this table are an **illustrative scenario**; operations may overlap and do not sum directly to Section 2's total writes.

### 6.1. Flag access patterns that cannot tolerate scatter-gather

AP1 and AP5 are latency-sensitive and require **deterministic partition routing**. AP2 may tolerate bounded, controlled fan-out; AP7 can use materialized aggregates or an analytics store instead of cluster-wide scans.

### 6.2. Flag atomicity requirements

AP5 updates an Order with `expectedVersion`; try to keep all fields participating in CAS within a single atomically updatable scope supported by the engine.

AP6 must preserve `available >= 0`. Splitting stock across multiple counters or buckets without a sound escrow, lease, or reservation protocol cannot prevent **overselling under concurrent writes** just by summing totals afterward.

### 6.3. Identify which data can be denormalized

To serve AP2 and AP3, you can build **read-oriented projections**:

~~~text
Canonical Orders by (tenantId, orderId)
RecentOrdersByTenant as read projection
OrdersByCustomer as read projection
RevenueByDay as aggregate projection
~~~

Each projection adds maintenance cost, replay/CDC/repair logic, and freshness tradeoffs. Never claim an index or projection updates **in the same transaction** unless the engine actually supports atomic multi-partition writes.

### 6.4. Key cost constraints

Evaluate designs using a cost model:

\[
\mathrm{Cost}=
w_1(\mathrm{writeHotspotRisk})
+w_2(\mathrm{queryFanout})
+w_3(\mathrm{storageOverhead})
+w_4(\mathrm{consistencyRisk})
+w_5(\mathrm{migrationCost})
\]

Weights \(w_i\) depend on business SLOs and risk tolerance, not a universal formula. Financial workflows, for instance, may accept higher read latency to eliminate distributed write anomalies.

## 7. Design A: partition key = `tenantId`

Suppose:

~~~text
Partition key: tenantId
Sort key: createdAt#orderId

Partition T-A:
  Order O1
  Order O2
  ...
  millions of Orders
~~~

### 7.1. Advantages

- AP2 (`latest orders by tenant`) enjoys strong locality when sorting/indexing supports it.
- Tenant isolation is straightforward to reason about for some operations.
- Minimal fan-out for single-tenant queries.

### 7.2. Disadvantages

- A large tenant can become an **oversized or hot logical partition**.
- Tenant T-A generates 9,000 writes/s, pushing all of those writes onto a single partition key.
- A single partition may exceed engine size/throughput limits or create a topology hotspot.
- Lookups by Order ID without `tenantId` require an extra lookup or secondary index.

### 7.3. Practical takeaway

`tenantId` is **query-friendly but throughput-vulnerable** under skewed data. Having 5,000 tenants does not automatically mean the partition key has enough effective cardinality: the **traffic distribution across those 5,000 values** is what decides.

## 8. Design B: partition key = `orderId` or `hash(orderId)`

Suppose Order IDs are well-distributed:

~~~text
Partition key: orderId
Record: Order

O1001 -> hash -> shard 12
O1002 -> hash -> shard 03
O1003 -> hash -> shard 27
~~~

### 8.1. Advantages

- New writes distribute much more evenly, even for tenant T-A.
- AP1 lookup by Order ID targets a single partition.
- AP5 update by Order ID targets a single item/document.

### 8.2. Disadvantages

- AP2 querying all orders for a tenant requires **scatter-gather** across many shards unless backed by an index or projection.
- AP3 by customer faces the same issue.
- Tenant-level export or deletion is harder without primary-partition locality.
- One hot **single `orderId`** stays hot even when `hash(orderId)` spreads distinct IDs cleanly.

### 8.3. Do not confuse monotonically increasing Order IDs with hashed keys

If the engine uses **range sharding on monotonically increasing `orderId` values**, new inserts pile onto the **trailing range chunk**. Using a **hashed shard key** or well-distributed entropy behaves differently. Distinguish **key value distribution** from **partition routing strategy**.

### 8.4. Why UUIDs do not solve everything automatically

UUID, ULID, and Snowflake IDs have different ordering and entropy properties. Hashing random UUIDs spreads **distinct IDs**, yet:

- AP2 still needs a separate access path.
- One ID updated 100,000 times/sec remains a hot key.
- Timestamp-prefixed IDs can still cause hotspots under range partitioning.
- Some engines hash composite keys differently from single fields.

UUIDs do not replace workload and storage-engine analysis.

## 9. Design C: `tenantId + bucket(orderId)`

To split a hot tenant, derive a **virtual bucket** from a deterministic hash:

\[
b=\operatorname{floorMod}(H(\mathrm{orderId}), B)
\]

With \(B=16\):

~~~text
Partition key: (tenantId, bucket)
Sort/clustering key: (createdAt, orderId)

T-A#00 -> Orders subset
T-A#01 -> Orders subset
...
T-A#15 -> Orders subset

T-B#00 -> ...
~~~

### 9.1. Write distribution

Suppose T-A generates 9,000 writes/s across well-distributed Order IDs and 16 effective buckets:

\[
9000/16=562{,}5\ \mathrm{writes/s/bucket}
\]

This is the **expected mean** for T-A alone, not a hard ceiling. Buckets can still share a physical host or suffer from individual hot orders; test empirically.

### 9.2. Point lookup AP1

Given `(tenantId, orderId)`, the client computes the bucket deterministically and queries one partition:

~~~text
bucket = floorMod(stableHash(orderId), 16)
partitionKey = tenantId + "#" + bucket
sortKey = orderId or createdAt#orderId
~~~

If the sort key starts with `createdAt` and a lookup only knows `orderId`, **you do not know the full sort key**. You need:

- An `OrdersById` table/index supporting point lookups.
- Or a sort key starting with `orderId`.
- Or a directory mapping `orderId -> createdAt/bucket`.

Never claim “point GET is O(1)” just because the bucket was computed when the sort key is still missing.

### 9.3. Querying recent orders AP2

To return the **50 newest orders for tenant T-A**, query all 16 buckets (at most per design), collect top candidates, and merge-sort:

~~~text
For bucket in 0..15:
    query latest orders for tenant+bucket
Merge ordered streams
Return global top 50
~~~

You cannot simply read the top 50 from bucket `00` and treat it as the tenant's global top 50.

### 9.4. Fan-out cost

With \(B=16\), one logical tenant timeline read can trigger **16 partition reads**, raising RU/IO/network usage and tail latency. Actual call overhead depends on batch APIs, indexes/projections, and pagination; **16 buckets do not necessarily mean 16 sequential network round trips** if executed in parallel.

A sound design balances **write sharding** against **read fan-out**.

### 9.5. Pagination is no longer trivial

A cursor cannot store only `lastCreatedAt` when each bucket progresses independently and multiple orders share timestamps. A durable cursor needs:

~~~json
{
  "keyVersion": 2,
  "tenantId": "T-A",
  "bucketCount": 16,
  "perBucketCursor": {
    "0": "opaque-0",
    "1": "opaque-1",
    "15": "opaque-15"
  },
  "tieBreaker": {
    "createdAt": "2026-11-14T10:00:00Z",
    "orderId": "O-200"
  }
}
~~~

The cursor must encode the **snapshot/freshness contract**: if records change between pages, new items, duplicates, or skipped items can appear unless the engine supports snapshot/cutoff reads. `tieBreaker` stabilizes ordering, **not snapshot isolation**.

## 10. Choosing bucket count B: no single number fits all

### 10.1. Tradeoff table

For T-A at 9,000 writes/s assuming uniform `orderId` hashing:

| B | Average writes/bucket | Max fan-out to read T-A timeline |
| ---: | ---: | ---: |
| 1 | 9,000 | 1 |
| 2 | 4,500 | 2 |
| 4 | 2,250 | 4 |
| 8 | 1,125 | 8 |
| 16 | 562.5 | 16 |
| 32 | 281.25 | 32 |
| 64 | 140.625 | 64 |

Do not pick 64 just because write load looks nicely spread: AP2 reading the 50 newest orders may touch 64 buckets, driving up p99 latency, fan-out, and read units.

### 10.2. Sizing by capacity target

If one logical bucket should handle at most **800 writes/s at peak** (derived from load testing, after reserving headroom):

\[
B_{\mathrm{min}}=\left\lceil\frac{9000}{800}\right\rceil=12
\]

Choosing \(B=16\) makes modulo arithmetic convenient, though **a power of two is not mandatory**, and `B_min=12` does not prove independent physical placement. Also evaluate per-bucket storage, read fan-out, and residual skew.

### 10.3. B can vary per tenant

Suppose:

~~~text
Small tenants: B=1
Medium tenants: B=4
T-A hot tenant: B=16
~~~

This avoids creating 5,000 × 16 unnecessary partitions. However, clients need a **per-tenant bucket policy lookup**, routing/cache invalidation, and versioning. When T-A grows from 16→32, point lookups for older records will not magically migrate buckets just by changing `B` in client code.

### 10.4. Protecting key-version compatibility

A manifest:

~~~yaml
tenantPartitionPolicies:
  T-A:
    activeVersion: 2
    bucketCount: 16
    routingAlgorithm: "sha256-truncated-modulo"
    migrationState: "CUTOVER"
  T-B:
    activeVersion: 1
    bucketCount: 1
    migrationState: "STABLE"
~~~

**This is illustrative metadata**, not a universal NoSQL configuration format. Changing bucket counts must be paired with **backfill/rekey + version-aware read routing** or immutable policies for historical records.

### 10.5. Modulo causes remapping when B changes

With `bucket = hash(id) mod B`, changing `B` from 16→32 remaps most IDs to new buckets. Unless old records are moved, point GETs under the new policy will **miss existing records**. Options include:

- Storing `keyVersion`/`B` per record or in a directory.
- Querying both old and new placements during the migration window with deduplication/version guards.
- Backfilling/repartitioning everything up to a checkpoint before cutover.
- Using fixed virtual shards + a routing table instead of changing the modulo divisor on data keys.

**Never just edit a `BUCKETS` constant in production code** and treat it as zero-migration scale-out.

## 11. Design D: time buckets for events and history

Suppose we store append-only events:

~~~json
{
  "tenantId": "T-A",
  "orderId": "O-123",
  "eventId": "E-987",
  "occurredAt": "2026-11-14T10:10:15.123Z",
  "eventType": "OrderPaid",
  "aggregateVersion": 4
}
~~~

Suggested key:

~~~text
Partition key: tenantId#YYYY-MM-DD
Clustering/sort key: occurredAt#eventId
~~~

### 11.1. Why are daily buckets helpful?

- Bounds the historical range any single scan touches.
- Enables archiving, dropping, or expiring by retention window with appropriate tooling.
- Scopes time-range event queries cleanly.

### 11.2. Yet today can still be a hot partition

If T-A emits 9,000 events/s during a flash sale, partition `T-A#2026-11-14` still receives all 9,000/s. Time bucketing alone only separates **yesterday from today**—it does not split **concurrent load within today**.

### 11.3. Time bucket + hash subbucket

~~~text
Partition key:
  tenantId#date#bucket(orderId, B)

Sort key:
  occurredAt#eventId
~~~

For example, if T-A uses 16 subbuckets per day, each bucket receives ~562.5 events/s ideally when 9,000 events/s are spread by `orderId`.

### 11.4. Choosing the right granularity

| Time bucket | Advantages | Risks |
| --- | --- | --- |
| Year | Few partitions | Massive/hot partitions |
| Month | Easy periodic archival | Hot tenant still piles writes |
| Day | Balances history and queries | Hot day needs subbuckets |
| Hour | Small partitions | Many partitions; current hour still hot |
| Minute | Tiny size, fast expiration | Huge metadata/read fan-out; bursts still hot |

Do not make buckets arbitrarily tiny. Choose granularity based on **bytes/partition, peak writes/partition, retention, and query time ranges**, and test fan-out.

### 11.5. UTC and timestamp precision

Bucketing by `UTC day` avoids timezone and DST bugs. If business reports require local calendar days, convert timestamps using the **tenant's timezone policy** at query time or store an explicit business-day key. Distinguish event time (`occurredAt`) from ingestion time (`receivedAt`) because late events can arrive after the day they occurred.

### 11.6. Late-arriving events

An event occurred yesterday but arrives today:

~~~text
occurredAt=2026-11-13T23:59:00Z
receivedAt=2026-11-14T00:10:00Z
~~~

If bucketing by `occurredAt`, writers must route into the day-13 partition even while day 14 is active. If bucketing by `receivedAt`, event-time queries must handle out-of-order records. This is a **choice of time semantics**, not merely key formatting.

## 12. Design E: directory/virtual shards for scaling hot tenants

Another option is defining a **sufficiently large fixed set of virtual buckets** and mapping them to physical shard groups:

~~~text
Logical virtual bucket:
  hash(orderId) mod 128

Routing directory:
  bucket 0..31   -> shard group A
  bucket 32..63  -> shard group B
  bucket 64..95  -> shard group C
  bucket 96..127 -> shard group D
~~~

When the cluster adds physical nodes, **ownership of virtual buckets can move** without altering business keys. However:

- Clients/routers need consistent directory and mapping versions.
- Ownership changes require online resharding/rebalancing with fencing and catch-up.
- Virtual bucket count sets the minimum placement granularity.
- An individual virtual bucket that runs too hot still requires subpartitioning, more virtual buckets, or access-pattern changes.

### 12.1. Virtual buckets are not physical replicas

Each bucket may be replicated across multiple nodes; the routing directory must track primary/leader or engine-owned placement. Do not build an ad-hoc application router that fights MongoDB `mongos`, Cassandra's token-aware driver, or DynamoDB managed placement when an engine routing layer already exists.

### 12.2. Consistent hashing vs. modulo

Simple modulo remaps many keys when \(B\) changes. Consistent hashing or rendezvous hashing reduces **key movement between nodes** during topology changes, yet:

- It does not split a single hot key.
- It requires deterministic hashing and consistent membership views.
- It does not replace engine-native resharding requirements.
- If application keys already encode shard-specific formats, routing changes still require migration.

### 12.3. The control plane must also be HA

If the routing directory lives on a single Redis node that goes down, Java clients may fail to route even while all data shards are healthy. You need versioned metadata, cache/watch invalidation, expiration/fallback rules, atomic cutovers, and a directory recovery plan.

## 13. Hot key vs. hot partition: the `SKU-HOT` inventory case

Suppose `SKU-HOT` receives 6,000 reservations/s during a flash sale. Each reservation updates:

~~~text
Inventory(warehouse=W1, sku=SKU-HOT):
  available = available - quantity
  reserved = reserved + quantity

Invariant:
  available >= 0
~~~

When a single record requires atomic compare-and-update, **key `(W1,SKU-HOT)` is a serialization hotspot**. Hashing the SKU onto a different shard only changes **which node gets hot**—it does not eliminate the serialized write bottleneck.

### 13.1. Mistake: splitting the counter into 16 buckets and deducting from any random bucket

~~~text
inventoryAvailable[0..15] each holds a number
write chooses random bucket
read sums all buckets
~~~

If each bucket independently approves quantities without an allocated quota, two workers can simultaneously “sell the last unit” across two buckets. A negative total or oversell is a **business invariant violation**. Never turn inventory accounting into an uncoordinated eventual sum.

### 13.2. Escrow/quota allocation

One viable approach **pre-allocates quotas**:

~~~text
Total stock: 1,000 units
Bucket 0 escrow: 200
Bucket 1 escrow: 200
Bucket 2 escrow: 200
Bucket 3 escrow: 200
Bucket 4 escrow: 200

Each bucket grants reservations <= its owned escrow balance.
~~~

If quotas transfer atomically without double-allocation, each bucket can serialize independently while preserving global `available >= 0`. This requires a strict protocol:

- An authority issuing initial quotas such that total escrow ≤ physical stock.
- Atomic conditional decrements per bucket.
- Safe inter-bucket quota transfers that never create or lose units.
- Idempotent expiration, cancellation, and reservation release.
- Reconciliation when workers/regions fail or commit outcomes are unknown.

### 13.3. Quota transfer is a business transaction

~~~text
Transfer 20 units from Bucket A to Bucket B.

Must not make both buckets able to sell the same 20 units
while A/B messages are in flight.
~~~

Use a central authority issuing lease/escrow tokens or a suitable transaction protocol. If you cannot guarantee this invariant, **accepting lower throughput with a single stock authority** is often the safer choice.

### 13.4. Stateful inventory updates differ from event appends

Events like `OrderCreated` and `StockReserved` are independent records that append cleanly across buckets; however, `available` state is atomic and typically needs conditional updates or ledgers. Never assume **aggregate stock invariants** scale the same way append-only event logs do.

### 13.5. Concurrency testing

A test case:

~~~text
Initial stock: 100
Concurrent clients: 1,000
Each attempts reservation quantity=1
Injected faults: timeout after commit, duplicate retry, worker restart
Expected:
  exactly 100 successful unique reservation IDs
  remaining stock never below 0
  900 rejected/not allocated requests
  no idempotency duplicate effects
~~~

If the system allows cancellations/releases during the test, adjust expectations for committed releases; lock down the workload model rather than hardcoding 100 for arbitrary schedules.

## 14. Secondary indexes and read models: the price of write distribution

A key based on `orderId` distributes writes well, making tenant+time AP2 harder. You might maintain:

~~~text
Primary Orders:
  key = (tenantId, orderId)
  storage/routing hashed on orderId or tenant#bucket

RecentOrdersByTenant:
  key = (tenantId, date, bucket)
  sort = createdAt DESC, orderId

OrdersByCustomer:
  key = (tenantId, customerId, bucket)
  sort = createdAt DESC, orderId
~~~

This is a **logical access-path plan**; implementation may use secondary indexes, GSIs, materialized views, dedicated tables, stream processors, or search engines depending on the product.

### 14.1. Read amplification

If T-A's timeline uses 16 buckets, one top-50 query performs 16 routed reads and merges:

\[
\mathrm{ReadFanout}\le16
\]

If each bucket fetches 50 candidates, worst case reads up to \(16\times50=800\) records before merging (ignoring lazy-paging optimizations) just to return 50. The candidate-to-returned ratio is **16×**.

An optimized implementation need not fetch 50 from every bucket unconditionally; it can use **k-way merge, adaptive prefetch, or a maintained top-N projection** if semantics permit.

### 14.2. Write amplification

Every Order mutation may update:

~~~text
Canonical Orders
RecentOrdersByTenant
OrdersByCustomer
Analytics/change stream
~~~

If three stores are maintained via three writes, raw mutation calls triple or more, plus replication and index costs. Measure **write amplification + eventual consistency lag + replay correctness** together.

### 14.3. Projection lag and causal reads

An Order just created in the primary store might not appear immediately in `RecentOrdersByTenant`. If the API promises read-your-writes, use session versions/watermarks, read-after-write fallbacks to the canonical source, or supported synchronous mechanisms—never return “not found” blindly without accounting for propagation delay.

### 14.4. Cross-tenant aggregates

A `top products across all tenants` report should not expect a tenant-partitioned primary key to serve it efficiently. Use stream analytics/OLAP or pre-aggregated models instead of scanning millions of tenant partitions in a synchronous API.

## 15. Write cost and hot indexes

Even when a base table hashes evenly, a **secondary index on timestamp** can still hotspot if every insert carries an increasing sort key and the index partition layout concentrates writes.

### 15.1. Hot base table vs. hot index

~~~text
Orders base writes:  spread across shards
GSI on createdAt:    all new writes target latest time range
~~~

The bottleneck may hide on the index write path; monitor throttling and index partition costs directly rather than inspecting only primary partition-key histograms.

### 15.2. Bucketing indexes

For example, indexing by day plus a random bucket:

~~~text
GSI partition: YYYY-MM-DD#bucket(orderId)
GSI sort:      createdAt#orderId
~~~

Reading global latest orders on day D requires querying multiple buckets; if low-p99 “global latest” is essential, maintain a dedicated **bounded top-K feed**.

### 15.3. Cluster-wide unique constraints

Spreading Order IDs across buckets can make cross-shard uniqueness checks harder. Use globally unique IDs (with collision handling), a unique directory/conditional reservation, or engine-supported global unique indexes; **never merely check `exists` on one shard and insert on another**, as races will break it.

### 15.4. Fan-out inflates tail latency

When a read requires 16 subqueries to succeed, overall p99 exceeds single-subquery p99 even when run in parallel. If each call has an independent 1% probability of being slow, the probability that at least one of 16 is slow is:

\[
P(\ge1\text{ slow})=1-(1-0{,}01)^{16}\approx14{,}85\%
\]

This example assumes **independent events**; real cluster faults are often correlated. Still, it demonstrates why high fan-out makes aggregate tail-latency SLOs hard to meet.

### 15.5. Query fan-out and deadlines

If 16 subreads share a 100 ms deadline, the top-50 API must not wait 100 ms sequentially per subread. Use a concurrent execution plan with bounded fan-out, per-subquery deadlines, cancellation, and a clear partial-result policy. Never return a “complete top 50” when one bucket timed out without exposing partial/staleness semantics.

## 16. Java 17: deterministic bucket function shared across services

A partition-key design must guarantee that **every worker, SDK, and language computes the exact same bucket for the same business key and key version**. Never accidentally rely on `String.hashCode()` across polyglot services without a shared canonical specification.

### 16.1. Illustrative hash function

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

public final class OrderBucket {
    private OrderBucket() {}

    public static int bucket(String orderId, int bucketCount) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Missing orderId");
        }
        if (bucketCount <= 0) {
            throw new IllegalArgumentException("Invalid bucket count");
        }

        byte[] id = orderId.getBytes(StandardCharsets.UTF_8);
        final byte[] digest;
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            digest = md.digest(id);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }

        // First 4 digest bytes interpreted as unsigned 32-bit
        // big-endian, then integer modulo bucketCount.
        int prefix = ByteBuffer.wrap(digest, 0, 4)
            .order(ByteOrder.BIG_ENDIAN)
            .getInt();
        return Integer.remainderUnsigned(prefix, bucketCount);
    }

    public static String partitionKey(
        String tenantId, String orderId, int bucketCount
    ) {
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Missing tenantId");
        }
        return tenantId + "#" + bucket(orderId, bucketCount);
    }
}
~~~

This is **illustrative hashing/routing for application-level buckets**, not a replacement for engine-native partition hashing. SHA-256 has CPU cost, chosen deliberately here because it is easy to specify identically across languages rather than being the fastest non-cryptographic hash.

### 16.2. Commonly overlooked pitfalls

- **Canonicalization:** `"O-123"` differs from `"o-123"` and from different Unicode normalization forms; standardize exact identity rules.
- **Delimiter collision:** `tenantId + "#" + bucket` is safe only with strict escaping/encoding of `tenantId`; prefer structured tuple fields when the engine supports them.
- **Hash version:** SHA-256 first 32 bits big-endian differs from CRC32, FNV, Murmur3, or using all 256 bits.
- **Modulo bias:** A 32-bit space is not evenly divisible by every `B`; the bias is tiny for most designs, but note it if exact uniformity is required.
- **Bucket collisions:** Two `orderId`s landing in the same bucket is normal—partition keys are meant to group multiple orders.
- **Routing ownership:** Distinct buckets can still land on the same physical shard.
- **Permission/tenant identity:** Never trust an arbitrary client-supplied `tenantId`; enforce authorization to prevent cross-tenant access.

### 16.3. Test vectors as a contract

When Java, Python, Node, and CDC workers all compute buckets, publish **test vectors from an approved reference implementation**:

~~~json
{
  "algorithm": "sha256_first_uint32_be_mod_bucketCount",
  "keyVersion": 2,
  "canonicalization": "exact UTF-8 bytes",
  "examples": [
    {"orderId": "O-001", "bucketCount": 16, "expected": "from-reference-run"},
    {"orderId": "O-002", "bucketCount": 16, "expected": "from-reference-run"}
  ]
}
~~~

Never guess expected outputs by hand. Generate and verify vectors in reference tests, then enforce them across every service to prevent routing drift.

## 17. Java: Zipf-like distribution generator for experiments

To compare key strategies fairly, **feed the exact same workload sequence** to each candidate rather than letting different runs generate different request streams.

### 17.1. CDF-based sampler

~~~java
import java.util.Arrays;
import java.util.SplittableRandom;

public final class ZipfSampler {
    private final double[] cdf;
    private final SplittableRandom random;

    public ZipfSampler(int keyCount, double alpha, long seed) {
        if (keyCount < 1 || !Double.isFinite(alpha) || alpha < 0) {
            throw new IllegalArgumentException("Invalid distribution");
        }
        this.random = new SplittableRandom(seed);
        this.cdf = new double[keyCount];
        double total = 0.0;
        for (int rank = 1; rank <= keyCount; rank++) {
            total += 1.0 / Math.pow(rank, alpha);
        }
        double cumulative = 0.0;
        for (int rank = 1; rank <= keyCount; rank++) {
            cumulative += (1.0 / Math.pow(rank, alpha)) / total;
            cdf[rank - 1] = cumulative;
        }
        cdf[keyCount - 1] = 1.0; // Avoid a rounding gap at the tail.
    }

    public int sampleRankZeroBased() {
        double u = random.nextDouble();
        int index = Arrays.binarySearch(cdf, u);
        if (index < 0) {
            index = -index - 1; // First CDF >= u.
        }
        return Math.min(index, cdf.length - 1);
    }
}
~~~

With `alpha=0`, all ranks have equal probability. As `alpha` rises, top ranks are picked much more frequently. `SplittableRandom` produces reproducible simulations from a seed—**never use it for cryptographic security**.

### 17.2. Why seed reproducibility matters

Two key strategies should be evaluated under:

~~~text
same tenant distribution
same ordered sequence of logical operations
same request sizes
same hot periods and query mix
same experiment duration
same random seed
~~~

That ensures differences in shard heatmaps reflect **routing and key design**, not random traffic variance between runs.

### 17.3. Zipf cannot model every kind of skew

Real workloads also exhibit:

- **Single-key flash crowd:** one SKU suddenly draws 60% of requests.
- **Diurnal cycles:** shifts by hour and geography.
- **Tenant growth:** new tenants scaling at uneven rates.
- **Moving hotspot:** the hot key keeps changing over time.
- **Time-order append:** all new records carry current timestamps.
- **Correlated workloads:** one event triggers multiple index writes.

Therefore, test multiple distributions: uniform baseline, low/high-alpha Zipf, **single-key concentration**, bursts, shifting top tenants, late arrivals, and data-size skew.

## 18. Java: shard distribution statistics

Suppose we have a **simulated** mapping from logical record → physical shard index. Count total writes to inspect skew:

~~~java
import java.util.Arrays;

public final class ShardLoadStats {
    public static void print(long[] writesByShard) {
        if (writesByShard.length == 0) {
            throw new IllegalArgumentException("No shards");
        }
        long total = 0L;
        long max = 0L;
        long min = Long.MAX_VALUE;
        for (long count : writesByShard) {
            if (count < 0L) throw new IllegalArgumentException("Negative count");
            total += count;
            max = Math.max(max, count);
            min = Math.min(min, count);
        }
        double mean = (double) total / writesByShard.length;
        double skew = mean == 0.0 ? 0.0 : max / mean;
        System.out.println("writesByShard=" +
                           Arrays.toString(writesByShard));
        System.out.printf(
            "total=%d, min=%d, max=%d, mean=%.2f, maxToMean=%.2f%n",
            total, min, max, mean, skew
        );
    }
}
~~~

### 18.1. Standalone simulation driver

~~~java
import java.util.SplittableRandom;

public final class SimpleShardSimulation {
    public static void main(String[] args) {
        int shardCount = 16;
        int tenantCount = 5_000;
        long[] byTenantKey = new long[shardCount];
        long[] byOrderIdKey = new long[shardCount];
        long[] byTenantBucket = new long[shardCount];

        ZipfSampler tenantPopularity =
            new ZipfSampler(tenantCount, 1.2, 42L);
        SplittableRandom ids = new SplittableRandom(2026L);

        for (int i = 0; i < 1_000_000; i++) {
            int tenant = tenantPopularity.sampleRankZeroBased();
            String tenantId = "T-" + tenant;
            String orderId = "O-" + ids.nextLong();

            int tenantRoute =
                OrderBucket.bucket(tenantId, shardCount);
            int orderRoute =
                OrderBucket.bucket(orderId, shardCount);
            int subbucket =
                OrderBucket.bucket(orderId, 16);

            // Toy physical mapping ONLY:
            int compositeRoute =
                OrderBucket.bucket(tenantId + "#" + subbucket,
                                   shardCount);
            byTenantKey[tenantRoute]++;
            byOrderIdKey[orderRoute]++;
            byTenantBucket[compositeRoute]++;
        }

        System.out.println("Tenant-only routing");
        ShardLoadStats.print(byTenantKey);
        System.out.println("Order-ID routing");
        ShardLoadStats.print(byOrderIdKey);
        System.out.println("Tenant + order subbucket routing");
        ShardLoadStats.print(byTenantBucket);
    }
}
~~~

**Limitations of this simulation:**

- It uses a **toy placement hash**, not the real routing of MongoDB, Cassandra, DynamoDB, or Cosmos DB.
- The loop performs **one write per new Order ID**; it does not simulate hot existing Order or Inventory keys.
- Composite buckets can collide onto the same physical shard.
- Request counts ignore operation I/O/CPU cost and replication overhead.
- To evaluate a real engine, run the workload through its SDK and inspect **actual partition/shard metrics**.

### 18.2. An important counterexample experiment

Modify the loop so **80% of writes repeatedly update the same `orderId="O-HOT"`**. Even though Order-ID routing spreads new inserts evenly, repeated updates to `O-HOT` still hammer **one routing partition**. Conclusion: high key cardinality does not eliminate hotspots when the workload repeatedly mutates one extremely hot key.

### 18.3. Measure bytes and cost, not just counts

You can extend the simulator:

~~~text
request:
  logicalKey
  operationType
  bytesRead
  bytesWritten
  indexWriteCount
  partitionRouting
  latency
~~~

Aggregate per shard:

- Reads/s and writes/s.
- Total read/write bytes.
- Distinct hot keys.
- Max/mean cost.
- Predicted fan-out.
- Simulated overloaded intervals.

Then validate in staging using real driver metrics, since real capacity does not scale linearly with simulated cost units.

## 19. MongoDB: hashed shard keys, ranged keys, and jumbo/hot chunks

A MongoDB sharded cluster uses **shard keys**, **chunks/ranges**, `mongos` routers, and balancer/resharding features depending on version. Choosing a shard key requires evaluating **query paths, cardinality, frequency, and monotonicity**—not merely distinct value counts.

### 19.1. Example shard key by `tenantId`

~~~javascript
// CONCEPTUAL key example; never run shardCollection
// or reshardCollection in production without a migration plan.
{
  tenantId: "T-A",
  orderId: "O-100"
}
~~~

If `tenantId` alone is the shard key, a very hot tenant can concentrate inside a key range or placement that cannot split along the workload's concurrency axis. A shard key with **low effective cardinality under traffic** causes load imbalance even when total tenant count is large.

### 19.2. Hashed shard keys

Hashing a field with many distinct values spreads writes better than ranging on monotonically increasing values:

~~~text
Ranged increasing orderId:
  many newest writes -> end of current range

Hashed orderId:
  distinct orderIds -> spread across hash keyspace
~~~

Yet if a single Order ID is hot, a hashed shard key still places **that one document/identity** on one shard; MongoDB does not split a single document into multiple independent write authorities.

### 19.3. Targeted vs. scatter-gather queries

Queries including complete shard-key routing predicates can typically **target** a small subset of shards; queries lacking the shard key may broadcast (scatter-gather). Query planners and indexes optimize per-shard access paths, **not eliminate cross-shard fan-out**.

Example:

~~~javascript
// When supported by shard key/routing:
db.orders.findOne({tenantId: "T-A", orderId: "O-100"});

// Filtering only by status may fan out widely:
db.orders.find({status: "PAID"}).limit(20);
~~~

Never assume a query is targeted merely because its filter uses a field **that is not a valid shard-key prefix/compound routing match**; verify actual query targeting for your MongoDB version and topology.

### 19.4. Compound keys and field order

Field order in a compound shard key changes router targeting:

~~~text
(tenantId, orderId)
versus
(orderId, tenantId)
~~~

Putting `tenantId` first preserves tenant locality in certain strategies; hashed vs. ranged components and chunk-splitting behavior govern hotspot resistance. Verify against your MongoDB version's documentation, `explain()`, and shard statistics.

### 19.5. Resharding does not change invariants

When changing a shard key:

- Monitor balancer/migration/resharding progress.
- Measure source/target load during copy and catch-up.
- Control write amplification and storage headroom.
- Preserve transaction and idempotency correctness.
- Update indexes, query plans, and application assumptions.

Metadata-level resharding completion does not by itself prove **low p99** or balanced tenant load.

### 19.6. Metrics to capture

~~~text
per-shard dataSize / docs
per-shard read/write ops and CPU
number and size distribution of chunks/ranges
balancer/migration activity
targeted vs broadcast query ratio
hot-key patterns
query p95/p99 and index usage
~~~

Never treat nearly equal chunk counts as proof that traffic is balanced.

## 20. Cassandra/ScyllaDB: partition keys and clustering columns

In Cassandra/ScyllaDB, the **partition key is hashed into a token** and placed by token ranges and replica strategy; clustering columns control row order inside each logical partition. Unlike some engines, **records sharing a partition key have very strong read locality**.

### 20.1. Wrong design for huge tenants

~~~sql
-- Illustrative anti-pattern schema for a hot tenant
CREATE TABLE order_events_by_tenant (
    tenant_id text,
    event_time timestamp,
    event_id text,
    payload text,
    PRIMARY KEY ((tenant_id), event_time, event_id)
);
~~~

T-A's entire history sits inside one logical partition, growing oversized and absorbing excessive writes. Adding nodes cannot split `tenant_id=T-A` into independent partition keys.

### 20.2. Time + hash bucket

~~~sql
CREATE TABLE order_events_by_tenant_day_bucket (
    tenant_id text,
    day_utc date,
    bucket smallint,
    event_time timestamp,
    event_id text,
    order_id text,
    payload text,
    PRIMARY KEY (
        (tenant_id, day_utc, bucket),
        event_time,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC,
    event_id ASC
);
~~~

This is an **example schema**; verify data types, compaction/TTL, query patterns, and CQL version before production use. The key takeaway is wrapping `(tenant_id, day_utc, bucket)` inside the **composite partition key parentheses**.

### 20.3. Proper clustering order still requires querying multiple buckets

Each partition returns events sorted by descending time; to get the global latest 50 for a tenant/day, query all buckets for that day and merge. Cassandra does not provide a global `ORDER BY` across arbitrary partition keys like a general relational table.

### 20.4. Partition size matters

Oversized partitions cause:

- Read amplification and long scans.
- Memory and storage pressure proportional to partition size.
- High compaction and tombstone overhead.
- Hot replica sets and slow repairs.

Choose day/hour granularity and `B` based on **bytes per partition**, not write QPS alone.

### 20.5. TTL and time-bucket deletion

TTL creates tombstones along with compaction and repair work. Daily-bucket schemas can support retention management at partition or table boundaries in certain models, yet you must never drop tombstones or shrink `gc_grace_seconds` below safe replica synchronization bounds.

### 20.6. LWT/conditional mutations

Lightweight transactions/conditional writes carry distinct latency and consensus costs—do not treat them as an arbitrary write-sharding primitive for a hot inventory counter. When the business requires `stock >= 0`, validate a proper serializable invariant or escrow protocol instead of treating ACKs across partitions as one atomic transaction.

### 20.7. Token-aware drivers

The Java driver knows the partition key and routes directly to a replica coordinator. If the application omits partition-key components or encodes keys inconsistently, token-aware routing and query efficiency degrade. Test actual request routing, replica hits, and slow partitions.

## 21. DynamoDB: partition keys, sort keys, GSIs, and hot items

DynamoDB is a managed service distributing data by **partition key**; partition key and sort key together identify each item in tables with a composite primary key. Do not assume one logical partition key maps permanently to a fixed machine; the service applies internal splitting and auto-scaling mechanisms depending on access patterns and features.

### 21.1. A design prone to hot partitions

~~~text
PK = TENANT#T-A
SK = ORDER#2026-11-14T11:31:00Z#O-100
~~~

Tenant timeline queries have locality, yet all T-A writes funnel into one PK. A hot item can hit per-item/per-partition throughput limits independently.

### 21.2. Write sharding by tenant/time

~~~text
PK = TENANT#T-A#DAY#2026-11-14#BUCKET#07
SK = TS#2026-11-14T11:31:00Z#ORDER#O-100
~~~

Querying the latest orders for a tenant/day requires reading multiple `PK`s and merging; the SDK consumes read capacity for each query. For direct Order lookups, maintain an **OrdersById** table/index keyed by tenant+order ID or an exact mapping.

### 21.3. GSIs have their own hot partitions

A GSI with `PK = STATUS#PAID` can absorb heavy writes and updates; skew does not vanish merely because the base table is well-distributed. When designing a GSI, evaluate:

- Projected item size.
- Write and update frequency.
- Index PK cardinality and access skew.
- Consistency/freshness (GSIs typically have eventual update semantics).
- Additional read queries, rates, and costs.

### 21.4. Adaptive capacity is not magic

Managed capacity redistribution and splitting can mitigate some hotspots, yet hot single-item contention, sustained rates, schema choices, and transaction constraints still matter. Never turn “each partition always does X writes/s” into a hardcoded rule, because limits depend on item size, capacity mode, current service capabilities, and workload.

### 21.5. Conditional writes and transaction semantics

An Order version update can use condition expressions; a condition conflict is not transient throttling to retry blindly. If inventory spans multiple buckets, use a domain-level escrow/protocol rather than randomly issuing `ADD stock` across arbitrary items.

### 21.6. Batch APIs and retries

Batch operations can return unprocessed items; retry only the remaining subset with backoff rather than treating the whole batch as failed. Benchmarking write sharding must track **consumed capacity, throttled requests, hot keys, and GSI impact**—not just total table RPS.

## 22. Azure Cosmos DB for NoSQL: logical partition keys and RU hotness

Cosmos DB for NoSQL routes by **partition key** and meters capacity in Request Units (RUs); a hot logical partition key can hit throttling even when total account/container RU capacity has headroom, depending on configuration and current features.

### 22.1. Tenant-only partition key

~~~json
{
  "id": "O-100",
  "tenantId": "T-A",
  "orderStatus": "PAID"
}
~~~

With `/tenantId` as the partition key, T-A can become a hot logical key. Raising total provisioned RUs does not automatically remove a **per-key throughput ceiling**.

### 22.2. Synthetic partition key

~~~json
{
  "id": "O-100",
  "tenantId": "T-A",
  "tenantDayBucket": "T-A#2026-11-14#07"
}
~~~

With `/tenantDayBucket` as the container partition key, each tenant/day spans multiple logical partition keys. Direct lookups must know both the partition key and `id`, or use an appropriate mapping, index, or query path.

### 22.3. Hierarchical partition keys

Some Cosmos DB configurations support **hierarchical partition keys** with service-version-specific splitting and placement behaviors. Do not assume `/tenantId` or hierarchical `/tenantId,/day,/bucket` behaves identically to a synthetic string key: query routing, transactional batch scope, uniqueness, and limits can differ.

### 22.4. RUs do not distribute by item count

One tenant running tiny point reads and another running large scan queries consume vastly different RUs. Measure:

~~~text
requestCharge/RU by operation
429 throttling by partition key / logical range
query fanout / cross-partition queries
physical partition load and hotness
consistency/session token behavior
~~~

Adding 16 buckets while causing every read to fan out cross-partition can **increase total RU consumption**, raising bills even as write throttling drops.

### 22.5. Transactional batch scope

Operations in a transactional batch are scoped to a single logical partition key per product rules. Splitting an entity requiring atomic multi-record updates across synthetic partition keys can **forfeit single-partition atomic batches**. Record this tradeoff explicitly in your decision record.

## 23. Redis Cluster: hash slots and hot keys

Redis Cluster partitions the keyspace into **hash slots**, with each primary owning a subset of slots and replicas configured per topology. Every key maps to a deterministic slot; a hot key can overload one primary even when slots are evenly distributed.

### 23.1. Hash slot mapping

When a tenant has many keys, key naming and **hash tags** control colocated placement:

~~~text
order:T-A:O1
order:T-A:O2

order:{T-A}:O1
order:{T-A}:O2
~~~

In Redis Cluster, the substring inside `{...}` determines the hash slot per documented hash-tag rules. Placing `{T-A}` on all Orders **deliberately pins every key to one slot**, which helps certain multi-key commands but hurts hot-tenant distribution.

### 23.2. Avoid overly broad hash tags

If an atomic multi-key operation spans a few related keys, colocating them may be necessary; however, colocating an **entire large tenant** creates a hot slot. Partition by Order, operation group, or bucket, and document precisely which commands require atomicity.

### 23.3. Counter sharding

An approximate read-only counter can be split across 16 counters:

~~~text
viewCount:SKU-HOT:b00
...
viewCount:SKU-HOT:b15
~~~

Writes pick a bucket; reads sum across all buckets. This works for **approximate/eventual aggregations**, not strict inventory stock invariants.

### 23.4. Moving a hot key does not cool it down

Migrating the slot containing a hot key to another primary can rebalance total cluster load, yet if a single key exceeds one primary's capacity, you still must **shard the value/semantics, add caches/replica reads, batch updates, or redesign the access pattern**.

### 23.5. Measurement

In Redis Cluster, monitor per-primary CPU, commands/s, network, memory, slowlog, hot keys, slot ownership, and replication health. Equal slot counts per primary are not proof of balanced QPS.

## 24. Elasticsearch/OpenSearch: routing keys, primary shards, and search fan-out

Elasticsearch/OpenSearch routes documents into **primary shards** based on routing values and index settings; replicas support availability and read scaling per product semantics.

### 24.1. Routing by tenant

~~~text
_routing = tenantId
~~~

Tenant queries can target fewer shards depending on routing and index settings. Yet all documents for T-A land in one routing shard, creating a hotspot. For huge tenants, consider **routing partition sizes** or version-appropriate index designs.

### 24.2. Routing by Order ID

Indexing spreads evenly across distinct IDs, while tenant queries fan out across shards. Decide based on your read/write mix.

### 24.3. Search-oriented denormalization

Tenant timelines can be served via dedicated per-tenant/time indexes or tailored index strategies, though excessive index and shard counts create metadata, heap, and operational overhead. Never create a separate index per tiny tenant by default.

### 24.4. Hot shards and document updates

A continuously updated document puts write and indexing pressure on its primary shard. Adding replicas does not increase write throughput for that single document. With ingest pipelines, heavy analyzers, and complex mappings, **operation cost** varies dramatically by field and value.

### 24.5. Fan-out and search p99

A query spanning many shards waits for all subresults; skew in shard size or CPU lets the slowest shard dictate search p99. Monitor shard-level slowlogs, rejections, thread-pool queues, and routing metrics—not just cluster-wide aggregate QPS.

## 25. Comparing what “partition key” means across systems

| NoSQL engine | Primary key role | Warning under skewed data |
| --- | --- | --- |
| MongoDB sharded | Shard key and routing/chunks | Low-cardinality/monotonic keys, hot shards, scatter-gather |
| Cassandra/ScyllaDB | Hashes partition key to token | Huge/hot logical partition key hard to split |
| DynamoDB | Partition key and optional sort key | Hot partitions/items, GSI PK skew, RU/capacity limits |
| Cosmos DB for NoSQL | Logical partition key / physical partitions | Hot RU keys, transactional batch scope |
| Redis Cluster | Hash slot from key/hash tag | Hot keys/slots; overly broad colocation |
| Elasticsearch/OpenSearch | Routing to primary shard | Hot shards, search fan-out, too many small shards |

**Never treat `partition key` as an identical concept across every product.** Sound architecture starts from invariants and access patterns, then maps them onto each engine's routing, consistency, and size constraints.

## 26. Building an experiment: comparing A/B/C under the same workload

A proper practice evaluates **all three key designs** under the exact same traffic model:

~~~text
A: partitionKey = tenantId
B: partitionKey = stableHash(orderId)
C: partitionKey = tenantId#bucket(orderId, 16)
~~~

### 26.1. Seed dataset

Prepare a synthetic dataset:

- 5,000 tenants.
- T-A generates 45% of peak writes; top 10 generate 72%.
- 20 million Orders (staging scale) with varying document sizes.
- A subset of Orders 100× larger than median.
- One hot SKU and several frequently updated Order IDs.
- Increasing `createdAt` with late-arriving updates/events.
- Deletes, TTLs, and archived Orders with varying retention.

**Never use real customer data or PII** without proper policy and authorization; synthetic data reproduces skew profiles cleanly.

### 26.2. Test scenarios

| Test | Workload | What to observe |
| --- | --- | --- |
| U0 | Uniform keys, low load | Baseline latency/capacity |
| S1 | Zipf tenant skew | Hot tenant placement |
| S2 | T-A 45% writes | Partition capacity ceiling |
| S3 | One Order receives 30% updates | Hot single-item bound |
| S4 | One SKU 30% reservations | Data invariant under contention |
| S5 | T-A latest-50 queries 10× spike | Fan-out/read amplification |
| S6 | Monotonic timestamp inserts | Rightmost range hotspot |
| S7 | 5× burst traffic for 60s | Queueing/admission/resilience |
| S8 | T-A grows from 16→32 buckets | Backfill/cutover/dual placement |
| S9 | Node/shard relocation during peak | Recovery and routing correctness |
| S10 | Deletes/TTL in hot partition | Tombstones/compaction and reads |
| S11 | Mixed large and small documents | Weighted cost skew |
| S12 | One AZ failure + rebalancing | Degraded capacity and replica placement |

### 26.3. Parameter matrix

~~~yaml
benchmark:
  dataset:
    tenants: 5000
    orders: 20000000
    medianDocumentBytes: 2000
    largeDocumentSharePercent: 2
  load:
    normalWriteRps: 4000
    peakWriteRps: 20000
    normalReadRps: 30000
    hotTenantWriteShare: 0.45
    hotSkuReservationShare: 0.30
    durations:
      warmupMinutes: 10
      steadyMinutes: 20
      burstMinutes: 5
      recoveryMinutes: 10
  variants:
    - tenant-only
    - order-id-hash
    - tenant-plus-16-buckets
    - tenant-day-plus-16-buckets
  validation:
    queryResultsCorrect: true
    duplicateBusinessEffectsAllowed: false
    lostDeletesAllowed: false
~~~

This is an **experiment specification**, not a config file for any specific load generator. Real runs must also specify cluster size, RF, capacity mode, versions, client counts, networking, index definitions, and cost limits.

### 26.4. Open-loop offered load

Use a load generator that dispatches traffic on a schedule independent of backend latency to avoid **coordinated omission** when the database slows down. Report concurrently:

~~~text
scheduled logical RPS
actual sent logical RPS
accepted/rejected logical RPS
physical backend requests
latency including queue and retry
~~~

If a load generator runs purely closed-loop, RPS drops as responses slow down, masking overload and reporting falsely optimistic “healthy p99” numbers.

### 26.5. Metrics to record per shard

~~~text
shard_id
resident logical bytes and record count
physical bytes and replica placements
partition/key count
read QPS / write QPS
CPU, memory, disk IOPS/throughput, network
throttling/rejections/timeouts
p50/p95/p99 per operation
hot tenant/key top-k
compaction/repair/rebalance activity
~~~

A key strategy with a 1.4 max-to-mean write ratio that inflates read fan-out p99 by 4× can be worse than a 2.0 ratio that meets all SLOs. **Never optimize a single metric in isolation.**

## 27. Illustrative result table: spotting tradeoffs

Suppose load tests run under identical workloads and yield:

| Design | Max/mean writes/shard | AP1 p99 | AP2 p99 | AP2 partitions/read | Initial conclusion |
| --- | ---: | ---: | ---: | ---: | --- |
| A: tenant-only | 7.1 | 60 ms | 75 ms | 1 | Hot tenant overloads shard |
| B: orderId hashed | 1.3 | 55 ms | 410 ms | 32 | Timeline reads too costly |
| C: tenant+16 bucket | 1.8 | 70 ms | 180 ms | 16 | Better balance in this example |
| D: tenant+day+16 bucket | 1.7 | 80 ms | 200 ms | 16/day | Better retention, multi-day fan-out |

**These are illustrative numbers for reading tradeoffs**, not benchmarks of any NoSQL product. Production decisions require real measurements, confidence intervals/repeat runs, and business sign-off.

### 27.1. Never assume D always beats C

If AP2 needs 30 days of history, D can touch \(30\times16=480\) partition-key ranges before optimization, whereas C (`tenant+bucket`) queries history across 16 larger partitions. Time bucketing helps retention at the expense of multi-window queries.

### 27.2. Per-operation SLOs

A design missing AP2 p99 might still meet it by:

- Adding a bounded `RecentOrdersByTenant` projection.
- Adjusting the pagination strategy.
- Using smarter k-way merges.
- Caching within an approved freshness window.

Always weigh **projection maintenance and correctness costs** before deciding.

### 27.3. Distinguish backend p99 from user-facing p99

AP2 calls 16 buckets; per-bucket database p99 may look great while Java merging, queuing, networking, and cancellation push API p99 high. Report trace breakdowns:

~~~text
API admission and auth
bucket lookup policy
parallel subqueries
slowest subquery
merge sort / serialization
response send
~~~

## 28. Repeatable partition-key selection workflow

A decision flow:

~~~mermaid
flowchart TD
    A["List access patterns and invariants"] --> B["Measure key, read/write and size skew"]
    B --> C{"Any hot single-item invariant?"}
    C -->|Yes| D["Redesign coordination/escrow/serialization"]
    C -->|No| E["Generate key candidates"]
    D --> E
    E --> F["Estimate data/write distribution and read fanout"]
    F --> G["Simulate same workload for each candidate"]
    G --> H["Load test with real SDK and cluster"]
    H --> I{"SLO, correctness, capacity, cost all pass?"}
    I -->|No| E
    I -->|Yes| J["Plan key version, migration and rollback"]
    J --> K["Canary and observe"]
~~~

### 28.1. Define a “capacity envelope”

Example planning envelope per key/partition:

~~~text
Maximum logical partition payload: vendor limit with headroom
Peak writes per partition: <= measured safe threshold
Peak read cost per partition: <= measured safe threshold
Shard p99 under degraded mode: <= operation SLO
Maximum fanout for critical API: bounded and measured
Replication/backup overhead: budgeted
~~~

Never fill thresholds from marketing brochures; use **measured thresholds** on your actual setup alongside official product limits.

### 28.2. Schema-level guardrails

Examples:

- Require `tenantId` from auth context when creating an Order.
- Enforce unique `(tenantId, orderId)`/operation ID identity per engine.
- Attach `keyVersion` and `bucketCount` matching routing policy.
- Allow queries only via supported access patterns on high-traffic paths.
- Reject unbounded scans and deadline-free requests.
- Alert when any tenant or partition exceeds share thresholds.

### 28.3. Never optimize only the write path

Cutting max shard writes from 9,000 to 600/s at the price of 64-way read fan-out can multiply total cost. For read-heavy workloads, calculate **weighted total cost** realistically.

## 29. Data footprint, replicas, and headroom

Suppose logical Orders data is 12 TiB with replication factor 3:

\[
12\times3=36\ \mathrm{TiB}
\]

This is the **minimum raw replicated logical payload assuming full copies**, excluding indexes, WAL/commit logs, compaction space, snapshots, compression differences, backups, and search systems.

### 29.1. With 12 data nodes

Assuming perfect distribution:

\[
36/12=3\ \mathrm{TiB/node}
\]

If each node has only 4 TiB usable capacity, 3 TiB/node already hits 75% before overhead. That can be **dangerously tight** for rebuilds and compaction even though average bytes look fine.

### 29.2. With a shard skew factor of 2

One node can end up holding roughly 6 TiB under a 3 TiB mean × 2 skew, exceeding the 4 TiB usable limit. This illustrates why sizing requires **max, skew, and headroom**, not merely total data divided by nodes.

### 29.3. Replica placement and failure domains

Hash buckets spread across logical partitions, yet replicas must still span AZs/racks per your failure model. Never claim “16 buckets = survives AZ loss” if all replicas sit in one failure domain.

### 29.4. When rebalancing is needed

Adding nodes or reassigning bucket ownership triggers:

- Copying data and indexes.
- Network/disk I/O and compaction.
- Temporary storage spikes.
- Replication/log catch-up.
- Routing metadata updates.
- Potential transaction/CDC interactions.

A design that meets SLOs only on a calm cluster yet collapses on p99 during resharding is **not ready**.

### 29.5. Availability under peak after failure

If hot-tenant traffic already consumes 80% of safe per-shard throughput when healthy, losing one replica or AZ can push remaining nodes over capacity. Test **peak workload + one-AZ loss + active rebalancing**, not only healthy full-cluster benchmarks.

## 30. Migration workflow when changing partition keys

Changing a partition key often requires **creating a new table/collection/index, backfilling, CDC catch-up, and cutover**; not every engine supports altering keys in place. A general protocol:

~~~mermaid
flowchart LR
    V1["Old key version v1"] --> B["Snapshot/backfill to v2"]
    B --> C["Replay change stream / dual-write policy"]
    C --> D["Reconcile keys, values, versions, deletes"]
    D --> E["Shadow reads v2"]
    E --> F["Route reads/writes to v2"]
    F --> G["Fence v1 writes"]
    G --> H["Retain v1 backup/rollback window"]
    H --> I["Decommission v1 after gates"]
~~~

### 30.1. Backfill snapshot boundary

Establish a **consistent source cut** or a documented backfill+change-capture protocol. Scanning v1 first and starting CDC only after the scan finishes drops writes that occurred in between.

### 30.2. Record IDs and routing key versions

During a 16→32 bucket migration:

~~~json
{
  "tenantId": "T-A",
  "orderId": "O-100",
  "keyVersion": 2,
  "bucketCount": 16,
  "bucket": 7
}
~~~

If the same entity appears in both v1 and v2 during transition, use **`operationId`/`recordVersion`** to resolve the latest state and prevent duplicate effects. Never treat client-sent `updatedAt` as authoritative ordering.

### 30.3. Read routing during the migration window

Options:

- Read only v1 until v2 catches up and cuts over.
- Read primary v1, shadow-query v2, and compare results.
- Read v2 with monitored/guarded fallback to v1 right after cutover.
- Dual-read via a versioned directory as records migrate incrementally.

Fallbacks must never return stale data that violates read-your-writes; every strategy needs clear **authority, precedence, and error policies**.

### 30.4. Dual-write carefully

Applications writing both v1 and v2 face edge cases:

~~~text
v1 write succeeds; v2 fails
v2 succeeds; v1 times out after commit
delete applied in one but not the other
concurrent updates arrive out of order
~~~

Without a distributed transaction, use outbox/CDC/idempotency and reconciliation—never treat two separate API calls as atomic.

### 30.5. Finalizing cutover

A cutover plan specifies:

~~~text
source commit position L0 (per shard if necessary)
target applied/durable position through L0
reconciliation report at equivalent state
write fencing / authority epoch
new routing directory/version
client rollout status
rollback and forward recovery plan
~~~

### 30.6. Resharding must not break pagination

If a pagination cursor holds 16 per-bucket positions, migrating to 32 buckets raises questions:

- Do you preserve routing versions for old cursors?
- Do old cursors expire cleanly with a defined error?
- Is there a snapshot watermark preventing duplicates or gaps?
- Is there a bucket mapping between old and new layouts?

Never silently interpret a v1 cursor with v2 routing logic.

### 30.7. Decommissioning the old source

Delete v1 only when:

- No writers, readers, or CDC consumers still depend on v1.
- Keys, versions, deletes, and TTLs are reconciled.
- New backups and PITR restores are verified.
- The rollback window has closed or forward recovery is ready.
- Retention, privacy, and legal holds are satisfied.
- Runbooks, alerts, and IAM rules are updated.

Key redesign is a **data lifecycle change**, not just refactoring one field.

## 31. Monitoring skew and early alerts

A good dashboard reveals **who is hot, where the heat lands, which resource is saturating, and which access patterns suffer**.

### 31.1. Minimum metric set

| Layer | Metrics | Question answered |
| --- | --- | --- |
| Business workload | Top tenants, SKUs, key classes; reads/writes/s | Who is driving disproportionate load? |
| Data distribution | Bytes/records per logical partition/shard | Is data volume skewed? |
| Traffic distribution | Requests/cost per partition/shard | Is load abnormally concentrated? |
| Query | Targeted vs. scatter-gather, fan-out | Are queries touching too many partitions? |
| API | p50/p95/p99, errors, timeouts | How are users impacted? |
| Capacity | CPU/IOPS/disk/network/RU/throttling | Where is the resource bottleneck? |
| Replication | Follower lag, quorum/leader status | How healthy are replicas and correctness? |
| Background | Compaction, repair, rebalancing | Do hotspots collide with maintenance? |
| Cost | Per-operation RUs/index writes/egress | How much does bucketing raise the bill? |
| Key migration | Old/new versions, CDC lag, mismatches | Is rekeying complete and consistent? |

### 31.2. Aggregate metrics

~~~text
top1_write_share
top10_write_share
max_to_mean_write_cost_per_shard
max_to_mean_storage_bytes_per_shard
per_tenant_hot_buckets
read_query_fanout_p50_p95_p99
throttled_operations_by_route
one_key_update_contention
~~~

Avoid putting raw `orderId` or PII into metric labels due to high cardinality and data leakage. Store hot-key samples in access-controlled diagnostic channels with retention limits, hashing or aggregating where appropriate.

### 31.3. Never rely only on daily average heatmaps

A shard handling 100 writes/s for 23 hours and 10,000/s for 1 hour has a daily average of:

\[
\frac{23\times100+1\times10000}{24}
\approx512{,}5\ \mathrm{writes/s}
\]

The 512.5/s average hides the **10,000/s peak**, yet timeouts occur during that burst. Track 1m/5m maxima and percentiles across peak business windows.

### 31.4. Alert on capacity, not relative skew alone

A max/mean ratio of 4 can be harmless on a nearly idle cluster, while a ratio of 1.5 can be fatal when every shard sits at 90% capacity. Trigger on both:

~~~text
imbalance threshold exceeded
AND/OR
specific shard/partition resource ceiling exceeded
~~~

### 31.5. Alert when the top tenant changes

Do not hardcode alerts only for T-A. Another tenant T-Z can jump to #1 during a campaign. Use dynamic top-k detection and owner/cost classification.

### 31.6. Distinguish “hot reads” from “hot writes”

If a key gets 50,000 GET/s and tolerates bounded freshness, caching or read replicas can help. If it gets 50,000 conditional UPDATE/s, caching **cannot** solve distributed serialization—you must change domain coordination or sharding.

## 32. Runbook for hot partitions under load

### Step 1 — Identify the hotspot type

Ask:

~~~text
Is it data size skew?
Is it reads, writes, or one expensive query?
Is it one logical key, one tenant, or one physical shard?
Is it a monotonically increasing range?
Is it a secondary index / search shard hotspot?
Is it correlated with failover/rebalance/compaction?
~~~

### Step 2 — Protect the service

- Uphold consistency and transaction contracts.
- Bound request concurrency, retries, scans, and batch work.
- Rate-limit or shape noncritical per-tenant traffic if policy allows.
- Avoid running full backfills or repairs during peak hours.
- Return controlled errors rather than sacrificing data integrity.

Never “fix” overload by lowering durability or removing safety conditions from inventory updates.

### Step 3 — Find short-term mitigations

| Scenario | Mitigations to consider |
| --- | --- |
| Read hotspot on immutable catalog | Caching / read replicas within freshness bounds |
| Hot tenant with many distinct Order IDs | Repartition via tenant/time + hash buckets |
| Single hot Inventory item | Escrow/quota/serialization/admission control |
| End-of-range sequential writes | Hashed routing / appropriate subbuckets |
| Unbounded analytics scans | Materialized aggregates / indexes / batch isolation |
| Hot GSI | Distribute index keys / redesign projections |
| Hot Redis Cluster hash tag | Narrow colocation scope / reroute |
| Rebalance causing I/O pressure | Throttle migration, add capacity headroom |

### Step 4 — Measure the effect

Track before and after:

- Actual routed shard load.
- Backend throttling and error rates.
- User-facing p99.
- Read fan-out and cost.
- Domain invariants and duplicate rates.
- Replication and recovery health.

### Step 5 — Build the long-term fix

If changing partition keys, design key versioning, backfill/change-capture, compatibility routing, and rollback. Never push simultaneous schema/connector changes to production without testing under realistic skew.

### Step 6 — Update operational knowledge

Document the hot-key root cause, routing rule, capacity envelope, bucket count/version, pagination behavior, migration evidence, and ongoing monitoring.

## 33. Case study A — Large tenant breaks tenant-keyed partitioning

### Context

A system has 10,000 tenants, 99.9% very small; T-A drives over 50% of peak writes. Partition key is `tenantId`.

### Symptom

The shard holding T-A suffers several times more write QPS than others; adding 4 nodes does not reduce load on partition key T-A.

### Root cause

High tenant count does not guarantee **effective traffic cardinality**; one key still dominates.

### Resolution

Use `(tenantId, stableHash(orderId)%B)` with a per-tenant bucket policy for T-A; maintain a query projection for latest orders; execute backfill/cutover and measure p99/fan-out. Any single-hot-Order case still needs its own handling.

## 34. Case study B — UUIDs help writes, hurt timelines

### Context

Primary key is a random Order ID; writes spread evenly. Before cutover, AP2 `latest 50 per tenant` read one partition; afterward, it scans across the whole cluster.

### Symptom

Write p99 improves, while tenant timeline p99 spikes and RU/network costs surge.

### Lesson

A key optimized for write distribution is not automatically good for reads. Build a targeted `RecentOrdersByTenant` projection or index while explicitly managing freshness, fan-out, and update costs.

## 35. Case study C — Monotonic time key creates a rightmost hotspot

### Context

A team shards by `createdAt` range, and every new event arrives with an increasing timestamp.

### Symptom

New inserts pile onto the highest key range even though 200 million historical events span many ranges.

### Resolution

Use hash subbuckets/time buckets or engine-supported hashed shard keys, weighing range-query cost and ordering. Never assume “just adding an index on `createdAt`” changes physical write placement.

## 36. Case study D — `Hash(Order ID)` cannot fix a hot Order

### Context

Every flash sale updates one Order aggregate many times per second; the shard key already hashes `orderId`.

### Symptom

Other Orders stay balanced, yet the shard holding `O-HOT` overloads from serialized updates. Hashing places `O-HOT` on a random shard—it **does not split `O-HOT` itself**.

### Resolution

Evaluate append-only event storage with async materialization, batch coalescing, versioned conditional updates, or splitting independent sub-aggregates. Preserve domain invariants; for a true serialization point, enforcing throughput ceilings and admission control may be the right choice.

## 37. Case study E — Random inventory shards cause overselling

### Context

Stock is 100; 10 counters are created each initialized with `available=100`, and each reservation picks a random counter and decrements it.

### Outcome

Up to 1,000 units can be sold because all 10 buckets believe they own 100 units. This is a **data model violating a global invariant**, not a hashing bug.

### Resolution

Allocate escrow quotas summing to ≤ 100, atomically decrement per owned quota, transfer quotas safely, and enforce idempotency. Otherwise, keep one authoritative stock record.

## 38. Case study F — 64 buckets cause excessive read fan-out

### Context

Tenant T-A is split into 64 buckets to ease writes; a mobile API polls recent Orders every 2 seconds.

### Symptom

Each AP2 request spawns dozens of subqueries, driving up p99, costs, and SDK connection-pool saturation during read peaks.

### Resolution

Reduce `B` per measured capacity if safe, or add a bounded recent-order feed/index, adaptive k-way merge, and per-bucket cursor pagination. Measure both **write capacity and AP2 p99**.

## 39. Case study G — Changing `BUCKETS=16` to 32 “loses” Orders

### Context

Java code previously computed `hash(orderId)%16`. A new deployment changes it to `%32` without backfilling old records.

### Symptom

Point GETs route to new buckets and return `NotFound` even though records still reside in the old buckets.

### Resolution

Use immutable key versions/bucket policies, a routing directory, or version-guarded dual reads during migration, followed by copy/catch-up/reconciliation and cutover. Never alter stored partition-key mappings via a bare constant rollout.

## 40. Case study H — Hot GSI despite a balanced base table

### Context

The base table hashes evenly by Order ID, while a GSI uses `status="PAID"` as its PK. During traffic spikes, most updates transition orders to `PAID`.

### Symptom

Index write paths throttle, slowing or failing base writes depending on service behavior. Because base-PK histograms look uniform, the team initially assumes the database is healthy.

### Resolution

Salt or bucket the index key (`status#day#bucket`), build a domain projection or query-specific aggregate, and measure index capacity, write amplification, read fan-out, and consistency.

## 41. Case study I — Redis hash tags pin an entire tenant to one slot

### Context

All Redis keys follow `order:{T-A}:id` to support multi-key scripts.

### Symptom

All T-A traffic hits one slot and primary. Adding primaries leaves the hot slot bottlenecked.

### Resolution

Shrink colocation scope, grouping by order or bucket for smaller atomic operations. Explicitly identify **which multi-key commands lose cross-slot atomicity** when keys move across slots.

## 42. Case study J — Hourly partitions with late-arriving events

### Context

An event occurs at 23:58 and reaches the database at 00:10. Writers partition by ingestion day, while business reports query by event day.

### Symptom

Daily reports miss the event because it landed in the next day's partition.

### Resolution

Define `occurredAt` vs. `receivedAt`, late-data windows, event-time indexes, and query-window/correction workflows. Time bucketing is a **semantic decision**, not merely size management.

## 43. Case study K — Skew by bytes rather than QPS

### Context

Two shards each take 2,000 writes/s, yet Shard A receives large documents averaging 100 KiB while Shard B receives 1 KiB.

### Symptom

Shard A experiences ~100× higher raw payload disk, network, and compaction throughput and hits I/O ceilings first.

### Resolution

Weight workloads by bytes and index amplification, offload large blobs to object storage keeping references, and verify metadata, backups, and RPO. Never count writes alone.

## 44. Case study L — Hotspot “migrates” across campaigns

### Context

Today T-A is hot; next week T-Z surges. Configuration hardcodes `T-A=16 buckets`.

### Symptom

T-Z still sits on a single partition, causing a fresh outage even though the team thought they “fixed hot tenants.”

### Resolution

Automate top-k monitoring, versioned tenant policies, criteria for raising `B`, migration orchestration, and per-tenant capacity alerts—never hardcode tenant names in long-lived data models.

## 45. Case study M — Balanced partitions, broken replica placement

### Context

16 buckets spread evenly across 8 shard groups, yet most replicas sit in AZ A. When AZ A goes down, multiple groups lose quorum despite healthy steady-state per-shard load.

### Lesson

Partition keys solve work distribution, **not replica or AZ placement**. Evaluate topology, failure domains, and N+AZ capacity independently.

## 46. Case study N — Scatter-gather turns one read into 100 requests

### Context

API request `GET /tenant/T-A/orders/recent` lacks a routing key and fans out across 100 shards; during a partial brownout, one shard slows down.

### Symptom

Latency is dominated by the slowest shard while CPU and request counts inflate; API p99 spikes even though most shards are healthy.

### Resolution

Use tenant-focused projections, bounded fan-out and merging, consistent pagination/freshness, and strict deadlines. Measure **physical backend operations per logical read**.

## 47. Case study O — Clean partitioning, but CDC rekeying drops deletes

### Context

Backfilling from key v1 to key v2, the change stream replays only `INSERT` and `UPDATE`, dropping deletes.

### Consequence

Records deleted in v1 survive in v2 and resurrect after cutover.

### Resolution

Reconcile keysets, versions, and deletes against a source cut; maintain continuous CDC changes, idempotent event application, query verification, and old backup/rollback bounds.

## 48. Case study P — Caching masks hotspots in the lab

### Context

A load test uses only 1,000 Order IDs with a 95% cache hit rate, whereas production sees huge active-ID cardinality and 30% writes.

### Symptom

Lab p99 looks spotless; production cache misses drive up storage IOPS and expose a hot shard.

### Resolution

Generate workloads matching production **key cardinality, cache-hit ratio, read/write mix, and skew**; run cold-cache, warm-cache, and hot-partition experiments.

## 49. Anti-patterns in key design for skew

| Anti-pattern | Why it fails | Fix |
| --- | --- | --- |
| Exactly one partition per tenant regardless of size | Hot tenant becomes a bottleneck | Tenant/time/hash subbuckets |
| Counting records only | Ignores traffic and I/O skew | Track QPS/cost/bytes per partition |
| Hashing a single hot item | Cannot split the item itself | Domain redesign / escrow / admission |
| Pure `createdAt` range key | Monotonic trailing-edge writes | Access-driven hash/range hybrid |
| Changing modulo `B` directly in code | Historical keys remap buckets | Versioned routing / rekeying |
| Treating bucket = physical node | Host collisions, ignored RF | Measure actual shards and replicas |
| Maximizing buckets blindly | Huge read fan-out and cost | Optimize measured tradeoffs |
| Omitting `tenantId` from routing/security | Cross-tenant data exposure | Enforce authorized tenant context |
| Prefixing keys by client clock | Skewed/late timestamps | Canonical timestamp policy |
| Assuming GSIs are free | Index write hotspots and RU cost | Analyze index workload |
| Monitoring only average CPU | Hides hot partitions and p99 spikes | Per-shard p99 and top-k |
| Separate index per tenant | Small-shard/metadata overhead | Shared indexed schema/policy |
| Partitioning by low-cardinality status | Low-cardinality hot partitions | Composite/high-cardinality keys |
| Materializing every possible query | Extreme write amplification | Prioritize critical access paths |
| Hashing via `Math.abs(hashCode())` | `MIN_VALUE` bug / cross-language drift | Documented deterministic hash |
| Ignoring sort/clustering key design | Timeline queries lose targeting | Co-design access paths |
| Rebalancing during peak without headroom | Disk and network saturation | Capacity and maintenance windows |
| Deleting v1 right after bulk copy | CDC gaps, lost deletes, data loss | Reconciliation and rollback gates |
| Count-only reconciliation | Missing and duplicate records cancel out | Key/version/delete comparison |
| Sharding inventory counters without escrow | Overselling | Atomic quota protocol |
| Running `SCAN` on one Redis primary | Misses other hash slots | Cluster-aware slot coverage |
| Skipping real SDK routing tests | Toy hash diverges from engine | Real SDK load experiments |

## 50. Practice exercises

### Exercise 1 — Top-k share

A system has 10 tenants with writes/s:

~~~text
T1=4800, T2=1600, T3=900, T4=700, T5=600,
T6=500, T7=300, T8=250, T9=200, T10=150
~~~

1. Total writes/s?
2. Top1 share and Top3 share?
3. If partitioned by `tenantId`, which tenant warrants priority inspection?
4. Can you conclude overload solely from Top1 share?

### Exercise 2 — Max-to-mean shard load

8 shards have writes/s:

~~~text
400, 500, 600, 650, 700, 750, 800, 5600
~~~

1. Total and mean?
2. Max-to-mean ratio?
3. If the per-shard threshold is 2,000 writes/s, which shard violates it?
4. If 8 nodes are added without splitting the hot logical key, what happens?

### Exercise 3 — Hot tenant lower bound

Peak is 20,000 writes/s, tenant T-A accounts for 45%, across 16 physical shards.

1. T-A writes/s?
2. Ideal mean writes/s/shard?
3. With a tenant-only key that never splits T-A, what is the lower bound on the shard holding T-A?
4. What is the ratio of that lower bound to the ideal mean?

### Exercise 4 — Sizing bucket count

Tenant T-A sends 9,000 writes/s. Each bucket should stay below 750 writes/s at peak per measured safe throughput.

1. Theoretical \(B_{\min}\)?
2. With `B=16`, expected writes/s/bucket?
3. If hash skew makes the hottest bucket 30% above expected, what is that bucket's writes/s?
4. Under the 750 limit, does `B=16` still pass in this skew model?

### Exercise 5 — Timeline read fan-out

A tenant uses 32 hash buckets. The API returns the latest 50 Orders, and the implementation fetches 50 candidates per bucket before merging.

1. Number of routed partition queries?
2. Maximum candidates fetched?
3. Candidate-to-returned ratio?
4. What optimizations are needed if AP2 runs at 5,000 RPS?

### Exercise 6 — B balances writes but hurts reads

Two options:

~~~text
A: 1 tenant partition, AP2 fanout=1, max writes/key=9000/s
B: 32 subbuckets, AP2 fanout=32, expected max writes/bucket=281.25/s
~~~

1. If each backend subquery costs 1 cost unit, how does AP2 base cost compare?
2. Why does p99 not automatically increase by exactly 32×?
3. What steps can reduce fan-out?
4. When must you accept B despite costlier AP2?

### Exercise 7 — Time buckets

T-A emits 100,000 events/minute. Data model key is `tenantId#day` with no hash subbuckets.

1. Does switching to `tenantId#hour` split writes within the **same minute**?
2. If adding `B=20` hash subbuckets, what is expected events/s/subbucket?
3. Which partition ranges must a 1-week query inspect?
4. How do late events affect routing?

### Exercise 8 — Changing modulus from 16 to 32

Old code stored Orders with `bucket=hash(orderId)%16`; new code reads `bucket=hash(orderId)%32`.

1. Are old Orders guaranteed to still route accurately?
2. What metadata/`keyVersion` is required?
3. Can you dual-read old/new temporarily? Under what conditions?
4. When may old placements be deleted?

### Exercise 9 — Single hot item

One `Order O-HOT` is updated 3,000 times/s while other Orders spread evenly.

1. Does hashing `orderId` across 100 shards split `O-HOT` writes?
2. When can appending events or splitting sub-aggregates fit?
3. If the Order needs sequential CAS versioning, what constraint remains?
4. How do you set admission and throughput targets?

### Exercise 10 — Inventory escrow

Stock of 1,000 units is split into quotas:

~~~text
B0=200, B1=250, B2=300, B3=250
~~~

1. Total quota?
2. If B0 runs out while B2 has 40 left, can B0 unilaterally add 40?
3. What minimal steps transfer 40 units safely?
4. If the transfer response times out, how do you handle the unknown outcome?

### Exercise 11 — Oversell counterexample

10 inventory counters are all initialized to `available=100` for a physical stock of 100.

1. What is the theoretical maximum sold if each bucket decides independently?
2. Which domain invariant is violated?
3. Why can summing afterward never “fix” an already-oversold physical item?
4. How do you redesign it with quotas?

### Exercise 12 — Hot GSI

DynamoDB base PK distributes by Order ID, while GSI PK is status `PAID`, receiving 80% of updates.

1. Why are even base-table metrics insufficient?
2. How does changing GSI PK to `status#day#bucket` help?
3. What must the `all PAID today` query do?
4. What new RU, fan-out, and eventual-consistency costs arise?

### Exercise 13 — Tenant locality vs. Order lookup

Cassandra table key:

~~~text
Partition: (tenantId, dayUtc, bucket)
Cluster: (createdAt DESC, orderId)
~~~

A GET knows only `(tenantId, orderId)` without `createdAt`.

1. Can you point-read a row with the current primary key?
2. Which access paths solve this?
3. Why separate `orders_by_id` from `events_by_tenant_day_bucket`?
4. How do you keep the two tables synchronized?

### Exercise 14 — MongoDB ranged key

MongoDB shard key uses increasing `createdAt` range; new writes pile onto the end of the range.

1. What type of skew is this?
2. What tradeoff does switching to a hashed key create for date-range queries?
3. Can a query filtering only by `tenantId` scatter-gather?
4. Does the balancer instantly eliminate a hot trailing range?

### Exercise 15 — Redis hash tags

Keys:

~~~text
cart:{T-A}:C1
cart:{T-A}:C2
cart:{T-A}:C3
~~~

1. Do they share the same hash slot under Redis Cluster rules?
2. How does switching to `cart:{T-A#bucket}:C1` distribute load?
3. What is the risk to multi-key scripts/transactions?
4. If only cart C1 is hot, does bucketing by cart ID split C1?

### Exercise 16 — Cosmos logical partitions

A container uses partition key `/tenantId`, with 60% of RUs driven by T-A. The team doubles total RU/s.

1. Is T-A guaranteed to stop throttling?
2. How does synthetic key `/tenantDayBucket` help?
3. Do transactional batches across buckets remain single-partition atomic?
4. How must session read-your-writes be preserved?

### Exercise 17 — Search routing

An Elasticsearch index uses `_routing=tenantId`; T-A drives 70% of indexing.

1. Why does T-A concentrate on one primary shard?
2. How can routing partition strategies or data/index models mitigate this?
3. What price do tenant timeline and global search pay?
4. If T-A is read-hot rather than write-hot, what changes?

### Exercise 18 — Data skew by bytes

Two shards both take 2,000 writes/s:

~~~text
Shard A median payload 1 KiB
Shard B median payload 100 KiB
~~~

1. Raw payload write throughput using median × rate for each shard?
2. Why is comparing writes/s insufficient?
3. What index, WAL, and replica costs must be factored in?
4. When should blobs be moved out of NoSQL documents?

### Exercise 19 — Fan-out tail latency

Each independent subquery has a 2% chance of being slow. An API waits for all 20 subqueries.

1. Probability that at least one subquery is slow?
2. Why is independence a strong assumption?
3. If subqueries share physical nodes or network paths, how does correlated failure behave?
4. How could a materialized top-N feed help?

### Exercise 20 — RF and storage headroom

Logical data is 12 TiB, RF=3, across 12 nodes with 4 TiB usable/node.

1. Raw replicated payload?
2. Average per node if uniform?
3. Normal payload-only storage utilization?
4. Why is headroom insufficient for indexes, compaction, and failures?

### Exercise 21 — Partition data size

T-A emits 5,000 events/s, average event 2 KiB, daily buckets with `B=8`.

1. Total raw bytes/day for T-A under these assumptions?
2. Expected raw bytes per bucket/day?
3. What extra overhead must be added when picking a cap?
4. With a 20 GiB max desired partition size, does `B=8` pass under the data-size model?

### Exercise 22 — Timezones and late events

Business reports use the tenant's local timezone, event time is UTC, and data can arrive up to 48 hours late.

1. How should canonical event timestamps be stored?
2. What are the tradeoffs of UTC vs. local-calendar bucketing?
3. How must daily report queries cover 48-hour late arrivals?
4. May TTL/retention drop an old bucket right after midnight?

### Exercise 23 — Cluster expansion

An application hashes into 128 virtual buckets mapped to 4 shard groups. The team adds 4 more groups.

1. Keeping the 128 bucket identities unchanged, what steps are required?
2. Why does updating the routing table before copying data cause 404s or data loss?
3. What cutover, epoch, and fencing are needed?
4. If a single virtual bucket stays hot, will adding more physical nodes fix it?

### Exercise 24 — CDC during key migration

Backfill to v2 finishes at L1000; source v1 continues writing up to L1500, while the v2 connector has applied up to L1490.

1. Can you cut over immediately?
2. At which watermark must records, deletes, and versions be reconciled?
3. Under cross-shard transactions, is a scalar `L` sufficient?
4. How long must old routing be retained?

### Exercise 25 — Pagination cursors

T-A has 16 buckets, and the API returns 50 Orders/page. The cursor stores only `lastCreatedAt`, while many Orders share timestamps.

1. Why can records be duplicated or skipped?
2. What deterministic tie-breaker is needed?
3. Are per-bucket positions needed?
4. When bucket policy upgrades to v3, how should v2 cursors be handled?

### Exercise 26 — Hot partitions vs. replica placement

A cluster spans 3 AZs with nearly even logical bucket distribution, yet all 3 replicas of a hot shard sit in AZ A.

1. Does a good hash key guarantee AZ resilience?
2. What happens if AZ A fails?
3. What replica placement configuration is required?
4. How do you measure N+AZ headroom?

### Exercise 27 — Adaptive tenant policy

T-A uses `B=16`, T-B uses `B=1`. Next month T-B surges to 10,000 writes/s.

1. Can T-B's `B` be changed straight to 16?
2. What metadata/`keyVersion` and migration are needed?
3. When can auto-tuning `B` cause oscillation?
4. How should hot-tenant thresholds be grounded in measured capacity?

### Exercise 28 — Open-loop skew test

A closed-loop load generator uses 1,000 clients, each waiting for a response. A hot shard slows from 20 ms to 1 s.

1. Why can measured RPS drop?
2. With an open-loop 10,000 offered RPS test, what must be monitored?
3. How can coordinated omission mask true p99?
4. Can the driver, browser, or load generator become the bottleneck?

### Exercise 29 — Capstone: designing the Order Service

Requirements:

~~~text
5,000 tenants, 200 million Orders
Peak 20,000 writes/s; T-A contributes 45%
30,000 reads/s
AP1: GET by tenant+orderId p99 <150ms
AP2: latest50 orders per tenant p99 <250ms
AP3: search by customer and time
Inventory SKU-HOT: 30% of reservations
Need durable write outcome and no oversell
3 AZ, must tolerate one AZ failure
~~~

Propose a design specifying:

1. Canonical Orders primary/routing key.
2. Tenant timeline projection/index and pagination.
3. Customer query access path.
4. Hot-tenant bucket policy and versioning path.
5. Inventory invariant/escrow or single authority.
6. Fan-out, cost, and capacity estimates.
7. Replica/AZ placement and degraded headroom.
8. Key migration, CDC, and rollback plan.
9. Load tests, SLIs/alerts, and acceptance gates.

### Exercise 30 — Critiquing a proposal

A proposal states:

> “Use `tenantId` as the partition key because 5,000 tenants are surely balanced. Set `createdAt` as the sort key so every tenant write runs fast. When a tenant gets hot, just add nodes. If still hot, change `BUCKETS=16` to 32 right in Java. Fetch recent orders by querying all buckets without per-bucket cursors. Split inventory into 10 counters each holding full initial stock. Prefix all Redis keys with `{tenantId}` for atomicity. Dashboard only total table QPS—no per-shard metrics needed. After migration, delete v1 as soon as record counts match.”

Identify **at least ten flawed assumptions or missing proofs**; rewrite the design and test/rollout checklist to satisfy access patterns, performance, consistency, and recovery.

## 51. Sample solutions and analysis guide

### 51.1. Exercise 1 — Top-k

Total = **10,000 writes/s**.

\[
\mathrm{Top1}=\frac{4800}{10000}=48\%
\]

\[
\mathrm{Top3}=\frac{4800+1600+900}{10000}=73\%
\]

T1 warrants priority inspection because one `tenantId` drives nearly half the traffic. However, **48% alone does not prove overload** if the partition/shard has enough capacity, per-item cost is small, and placement/reads are unaffected; measure actual cost and SLOs.

### 51.2. Exercise 2 — Shard skew

Total = **10,000 writes/s**, mean = **1,250 writes/s**.

\[
\mathrm{MaxToMean}=\frac{5600}{1250}=4{,}48
\]

Only the 5,600 writes/s shard breaches the 2,000/s threshold. Adding nodes will not split a **hot single partition key** if the engine cannot split or reroute work under required semantics.

### 51.3. Exercise 3 — Lower bound

\[
R_{T-A}=20\,000\times45\%=9\,000/s
\]

\[
R_{\mathrm{ideal}}=20\,000/16=1\,250/s
\]

\[
9000/1250=7{,}2
\]

The shard holding all of T-A carries at least 7.2× the ideal mean, **before counting any other tenants sharing that shard**.

### 51.4. Exercise 4 — Minimum B

\[
B_{\min}=\lceil9000/750\rceil=12
\]

With `B=16`:

\[
9000/16=562{,}5/s
\]

If the hottest bucket runs 30% above expected:

\[
562{,}5\times1{,}3=731{,}25/s
\]

Under these assumptions, **731.25 is below 750**, so `B=16` stays within the average limit for that hot bucket. However, this is not proof of per-physical-node capacity, burst headroom, or a guarantee that every bucket stays under 750.

### 51.5. Exercise 5 — Fan-out

32 buckets ⇒ up to **32 partition queries**, 50 candidates each ⇒ **1,600 candidates** to return 50; candidate-to-returned ratio = **32×**. Requires lazy/adaptive k-way merge, bounded fan-out, projections/indexes, and per-bucket cursors if API p99 must stay low.

### 51.6. Exercise 6 — Reads vs. writes

At 1 cost unit/subquery: AP2 base query cost is **1 vs. 32 units**, excluding network and merge overhead. P99 does not necessarily grow 32× thanks to parallel subqueries, caching, and adaptive fetching; yet more subqueries increase slowest-shard tail exposure. Accept B when tenant-only violates write capacity or correctness and read SLOs remain achievable.

### 51.7. Exercise 7 — Time buckets

Switching day→hour **does not split writes within the same hour/minute** because all share the same hour key.

\[
100\,000\text{ events/min}\div60\approx1666{,}67/s
\]

With 20 buckets:

\[
1666{,}67/20\approx83{,}33/s/bucket
\]

A 1-week query may scan 7 days × 20 buckets under `day+bucket`, or 168 hours × 20 under `hour+bucket`, before optimization. Late events must route according to the chosen event-time or ingestion-time policy rather than silently shifting timestamp semantics.

### 51.8. Exercise 8 — Modulo migration

Changing `B=16→32` remaps many old keys. You need **`keyVersion`**, stored `bucketCount`, a versioned directory or explicit old/new lookups during migration, backfill/CDC/cutover, and deduplication/conditional application. Delete old placements only after reconciling versions/deletes, verifying new backups, and passing the rollback window.

### 51.9. Exercise 9 — Hot Order

Hashing places `O-HOT` on **one** shard; it cannot split 3,000 updates/s targeting the same entity. When sequential CAS versioning serializes every update, coordination and storage impose a throughput ceiling. Consider appending events or splitting independent sub-aggregates when invariants allow, or keep one authority with admission control and batching.

### 51.10. Exercise 10 — Escrow

\[
200+250+300+250=1000
\]

B0 cannot unilaterally add 40 while B2 is still allowed to sell those 40 units. Use a reservation/lease/transfer protocol preventing **double allocation**: debit/lock the source quota and durably record transfer state before crediting the destination, with idempotency IDs and outcome lookups on timeout.

### 51.11. Exercise 11 — Oversell

10 buckets each initialized with `available=100` can accept **1,000 reservations** for 100 real units—overselling by 900. Divide the 100 physical units into quotas summing to ≤ 100 and enforce atomic transfers and per-bucket decrements per protocol.

### 51.12. Exercise 12 — GSI hotspot

Evenly distributed base PKs do not guarantee uniform GSI PK cardinality or load. `PAID` is a low-cardinality index key; sharding it as `status#day#bucket` spreads writes while forcing `all PAID today` queries to fan out and merge/aggregate. Measure GSI write cost, consumed capacity, eventual lag, and query p99.

### 51.13. Exercise 13 — Clustering key and point lookup

Knowing `(tenantId,orderId)` without `dayUtc,bucket,createdAt` cannot form a complete primary-key lookup in the example table. Maintain **`orders_by_id`** (keyed by tenant+orderId) alongside **`events_by_tenant_day_bucket`** for timelines, synchronized via atomic transactions if supported or outbox/CDC with idempotency and freshness policies.

### 51.14. Exercise 14 — Range hotspot

Increasing `createdAt` pushes writes to the rightmost range. Hashed keys spread distinct IDs at the cost of less targeted date-range scans. Balancers and chunk splits help within engine bounds, though you must never assume splits instantly fix hotspots without measurement.

### 51.15. Exercise 15 — Redis hash tags

Keys `cart:{T-A}:...` hash the same `{T-A}` substring and thus share a hash slot. Tagging by bucket spreads across slots while breaking multi-key operations **that cross slots**. If a single cart `C1` is genuinely hot, requests for `C1` still land in one bucket.

### 51.16. Exercise 16 — Cosmos RUs

Doubling total RUs does not automatically clear throttling on a single hot logical partition. Synthetic key `/tenantDayBucket` splits T-A across logical keys at the cost of query fan-out and needing PK values. Transactional batches across distinct PKs **are no longer single-partition atomic**; manage consistency and session tokens per contract.

### 51.17. Exercise 17 — Search routing

`_routing=tenantId` funnels T-A documents into one routing shard, risking hotspots. Options include engine-supported routing partition settings, index modeling, splitting hot tenants, or ingest reshaping. Changing routing typically raises read fan-out for tenant queries; for read-heavy hotspots, consider replicas or caches within freshness bounds.

### 51.18. Exercise 18 — Data bytes

Shard A:

\[
2000\times1\ \mathrm{KiB/s}=2000\ \mathrm{KiB/s}
\approx1{,}95\ \mathrm{MiB/s}
\]

Shard B:

\[
2000\times100\ \mathrm{KiB/s}=200\,000\ \mathrm{KiB/s}
\approx195{,}31\ \mathrm{MiB/s}
\]

Shard B carries ~**100×** Shard A's raw payload under the median assumption; in practice, use full payload distributions/averages plus index, WAL, and replica multipliers, since median × QPS need not equal true byte throughput.

### 51.19. Exercise 19 — Slowest subquery

With an independent 2% slow probability across 20 subqueries:

\[
P(\ge1\text{ slow})=1-(0{,}98)^{20}
\approx33{,}24\%
\]

When subqueries share nodes or network links, failures correlate and the independence formula breaks down; run fault-load tests. A bounded top-N projection cuts fan-out at the cost of write maintenance.

### 51.20. Exercise 20 — RF storage

12 TiB logical × RF3 = **36 TiB replicated raw payload**. Across 12 nodes, mean is **3 TiB/node**, or **75%** of 4 TiB usable capacity before indexes, compaction, snapshots, and overhead—leaving dangerous risk during node failures or rebalancing.

### 51.21. Exercise 21 — Partition size

A day has \(86\,400\) seconds:

\[
5000\times86400\times2=864\,000\,000\ \mathrm{KiB}
\]

\[
\frac{864\,000\,000}{1024^2}\approx823{,}97\ \mathrm{GiB/day}
\]

With `B=8`:

\[
823{,}97/8\approx103{,}00\ \mathrm{GiB/bucket/day}
\]

**`B=8` fails the 20 GiB logical payload/partition target** under uniform assumptions. The byte-based lower bound is \(\lceil823{,}97/20\rceil=42\) buckets; add headroom and evaluate read fan-out/cost before picking `B`. Recalculate if events span only part of the day.

### 51.22. Exercise 23 — Virtual buckets

The 128 virtual bucket identities stay intact when scaling 4→8 shard groups; move selected buckets' data and ownership via engine-supported rebalancing, synchronizing directory versions and cutover. Updating the directory before data finishes copying routes requests to empty shards. If a single virtual bucket is itself hot, you still must split the subkey or domain workload.

### 51.23. Exercise 24 — CDC gap

Target applied through L1490 while source committed to L1500 ⇒ an **unapplied suffix** remains in the scalar log model. Never cut over when zero-loss is required without reconciling first. Across multiple shards or distributed transactions, a single scalar `L` is insufficient—use per-shard positions or a global cut protocol.

### 51.24. Exercise 25 — Cursors

`lastCreatedAt` fails on identical timestamps and independent per-bucket progress; include a stable `(createdAt, orderId)` tuple, per-bucket cursors/watermarks, and `keyVersion`. When policy upgrades to v3, handle v2 cursors via compatibility routing or explicit expiration/restart—never reinterpret them silently.

### 51.25. Exercise 26 — Replica placement

Hash/bucket distribution does not ensure AZ independence. If all replicas sit in AZ A, losing AZ A causes unavailability or data loss depending on durability semantics. Spread replicas across failure domains and verify N+AZ CPU, I/O, and storage headroom with single-AZ fault tests.

### 51.26. Exercise 27 — Adaptive policy

Never change `B` directly while historical data remains on old routing. Use policy versions, backfill/CDC, gradual cutover, and split-authority guards. Auto-tuning `B` requires hysteresis, minimum observation windows, and a cost model to avoid oscillation under fluctuating traffic.

### 51.27. Exercise 28 — Open-loop

Closed-loop workers wait for responses, so rising latency lowers RPS and hides overload. Open-loop generators maintain the offered schedule while reporting sent/accepted/queued/rejected rates, driver/SDK retries, user latency, and generator saturation. Coordinated omission makes p99 look artificially low.

### 51.28. Exercise 29 — Sample architectural approach

A viable design **to enter staging tests**, not a final verdict:

~~~text
Canonical Orders:
  Business identity (tenantId, orderId)
  Routing/partition derived from stable orderId or tenant+bucket
  Conditional version update with operationId

RecentOrdersByTenant:
  Partition (tenantId, UTC day, bucket)
  Sort (createdAt DESC, orderId)
  Query latest50 via bounded parallel fan-out + k-way merge

OrdersByCustomer:
  Partition (tenantId, customerId, timeBucket/bucket)
  Sort by createdAt

Inventory:
  Single authority for SKU-HOT OR proven escrow/quota protocol
  Stable reservation IDs + atomic conditional decrement

Operations:
  Per-keyVersion routing directory/manifest
  Replicas across AZs, degraded N+AZ capacity
  Backfill + CDC + reconciliation + versioned cursor
  Per-shard top-k and p99/cost dashboards
~~~

**Decision gates:** AP1/AP2 p99, peak partition throttling, zero oversell/duplicates, realistic fan-out cost, single-AZ failure performance, and verified restore/rollback. Failing any gate requires adjusting keys, projections, or capacity.

### 51.29. Exercise 30 — Proposal flaws

1. 5,000-tenant cardinality does not mean uniform traffic.
2. One large tenant can absorb 45% of traffic.
3. A `createdAt` sort key does not split hot writes.
4. Adding nodes does not automatically split a hot logical partition.
5. No measured per-key/shard capacity ceiling is given.
6. Changing modulo 16→32 remaps existing keys.
7. Missing backfill, cutover, CDC, and `keyVersion`.
8. Multi-bucket timeline queries need bounded fan-out and merge.
9. Timestamp-only cursors skip or duplicate records.
10. Initializing 10 inventory counters with full stock oversells.
11. Broad `{tenantId}` Redis hash tags pin all keys to one slot.
12. Aggregate table QPS hides hot shards and index partitions.
13. Matching record counts do not prove keysets, versions, or deletes match.
14. Deleting v1 before rollback/backup gates risks data loss.
15. Ignores GSI, search, and read-projection write amplification.
16. Lacks fault/load tests for hot tenants, bursts, and AZ outages.
17. Lacks idempotency, conditional versions, and write-outcome recovery.
18. Fails to measure storage skew, IOPS, p99, fan-out, and cost.

A sound plan: access-pattern inventory → measure top-k and capacity → pick candidate keys → simulate shared workload → staging load/fault benchmarks → `keyVersion`/backfill/CDC/rollback → metric-gated canary → decommission after gates.

## 52. 60-point checklist for key and partition design

### 52.1. Requirements and data model

1. Listed critical access patterns, RPS, and p99 targets?
2. Distinguished GET by ID, timelines, range queries, analytics, and batch jobs?
3. Defined business identities and unique constraints?
4. Identified read-your-writes, transaction consistency, and conditional mutation needs?
5. Classified state as source-of-truth, event log, cache, or projection?
6. Separated mutable entities, append-only logs, counters, and blobs?
7. Identified records/operations that must share an atomic boundary?
8. Designed keys and cursors for stable pagination and ordering?
9. Evaluated multi-tenant isolation and authorization requirements?
10. Checked how retention, TTL, backups, and archives depend on keys?

### 52.2. Measuring skew

11. Measured top-1 and top-10 shares separately for reads and writes?
12. Measured max-to-mean per-shard load and capacity saturation?
13. Inspected hourly/minute heatmaps rather than daily averages alone?
14. Measured bytes/partition and large-document distributions?
15. Distinguished hot single keys from hot logical partitions?
16. Measured read cost vs. write cost vs. index/replica overhead?
17. Checked SKU, customer, tenant, region, and time skew?
18. Accounted for shifting hotspots from campaigns or growth?
19. Checked actual physical shard ownership and replica placement?
20. Protected PII and cardinality when collecting hot-key diagnostics?

### 52.3. Keys and query design

21. Compared tenant-only, order-hash, composite, and bucketed keys?
22. Computed lower bounds from hot tenant/partition rates?
23. Sized bucket counts using measured safe thresholds and headroom?
24. Verified data-size ceilings per logical partition?
25. Distinguished time buckets from hash subbuckets?
26. Handled late-arriving events and UTC vs. local timezone semantics?
27. Enforced deterministic hashing, canonicalization, and cross-service test vectors?
28. Included `keyVersion`/directory support when bucket counts change?
29. Calculated targeted vs. scatter-gather behavior and query fan-out/p99?
30. Explicitly designed indexes/projections for customer and timeline queries?

### 52.4. Data correctness and hot mutable state

31. Separated single hot-item contention from record distribution?
32. Used conditional updates, optimistic versions, and idempotency keys?
33. Defined unknown-write-outcome and retry semantics?
34. Proven zero oversell or single authoritative serialization for inventory?
35. Enforced quota-sum and transfer invariants if using escrow?
36. Planned duplicate-reservation prevention on timeouts/replays?
37. Accounted for write amplification from secondary indexes/materialized views?
38. Quantified projection freshness and catch-up lag?
39. Tested session consistency and fallbacks when read models lag?
40. Verified atomic batch/transaction scope when data spans buckets?

### 52.5. Benchmarking and operations

41. Built staging datasets, skew, and traffic mixes matching production?
42. Run uniform, Zipf, hot-key, burst, and time-append tests?
43. Used open-loop load and tracked offered vs. accepted RPS?
44. Observed real SDK routing, backend attempts, and p99?
45. Verified physical shard distribution, not just logical buckets?
46. Tested single-AZ failures and degraded capacity/rebalancing?
47. Tracked CPU, IOPS, disk, network, RUs, throttling, and cost?
48. Configured rate limits, bounded concurrency, and hotspot circuit breakers?
49. Tested cold/warm caches and large-document tails?
50. Written runbooks for hot tenants and partition growth?

### 52.6. Migration, backups, and final sign-off

51. Confirmed whether the engine supports changing partition keys directly?
52. Prepared a `keyVersion`/bucket-count/directory migration plan?
53. Defined consistent snapshot/backfill and CDC continuation?
54. Reconciled keys, values, versions, deletes, and TTLs before cutover?
55. Designed fencing/authority epochs to prevent old/new divergence?
56. Handled pagination cursor compatibility across rekeying?
57. Verified backup, PITR, recovery, and rollback/forward-repair plans?
58. Defined canary success, p99, cost, and consistency acceptance gates?
59. Completed owner, ADR, schema/docs, dashboard, and on-call handoffs?
60. Scheduled old-key decommissioning only after retention and approval gates?

## 53. Architecture Decision Record template

~~~markdown
# ADR — Order partition-key strategy for skewed tenants

## Business context
- Top tenant share during peak: [measured]
- Important access patterns and SLOs: [measured]
- Business invariants: [listed]

## Candidate strategies
1. tenant-only
2. hashed order ID
3. tenant + stable order bucket
4. tenant + UTC-day + stable order bucket

## Evidence
- Top-k tenant/key distributions: [link]
- Per-shard load / bytes / index hotness: [link]
- Simulated and real SDK load tests: [link]
- AP1/AP2 p99 and fan-out: [link]
- Storage and AZ-failure capacity: [link]

## Decision
- Canonical Orders PK/shard routing: [explicit]
- Timeline/customer read model: [explicit]
- Bucket count, hash algorithm and version: [explicit]
- Inventory consistency/escrow policy: [explicit]

## Trade-offs
- Write distribution versus read fan-out
- Extra index/projection writes and freshness lag
- Pagination complexity
- Data movement and rebalancing cost
- Operational dependencies and failure domains

## Migration
- Snapshot/backfill boundary: [source position]
- CDC/high-water and reconciliation: [evidence]
- Shadow reads / canary / cutover epoch: [plan]
- Rollback and retained backup: [plan]

## Acceptance
- Per-shard safe load/bytes: [measured thresholds]
- User API success and p99: [measured SLO]
- Zero duplicate reservation/oversell: [test]
- One-AZ degraded mode: [test]
- Cost ceiling and alert thresholds: [approval]
~~~

This is an **argumentation template**, not an approved ADR. Replace `[measured]` placeholders with sourced measurements rather than guesses.

## 54. Step-by-step implementation plan

For the Order Service problem, follow this sequence:

1. **Observe current behavior:** gather read/write traffic by tenant, key, date, p99, backend cost, and top-k share. Confirm T-A's 45% share empirically rather than guessing.
2. **Classify access patterns:** AP1 and AP5 require direct lookups; AP2/AP3 can use read models; inventory requires a zero-oversell invariant.
3. **Propose candidate keys:** tenant-only, hashed `orderId`, `tenant+bucket`, `tenant+day+bucket`. Document consistency and size assumptions.
4. **Run initial sizing math:** T-A at 9,000/s with `B=16` yields 562.5/s/bucket expected; 16-way AP2 fan-out; check storage, index, and replication capacity.
5. **Simulate reproducible workloads:** fixed seed across uniform + Zipf + hot-key/bursts; inspect per-shard max-to-mean and fan-out.
6. **Test on the real engine:** configure keys/indexes, SDK routing, per-shard metrics, p99, throttling, and storage costs; include the hot-SKU scenario.
7. **Guard correctness:** versioned conditional writes, idempotency, authoritative stock or escrow protocol, and projection freshness policies.
8. **Prepare migration:** `keyVersion`, source cut, backfill, CDC continuation, dual routing, and snapshot consistency.
9. **Reconcile and cut over:** compare keysets, versions, and deletes; switch routing with fencing, canary rollout, and rollback readiness.
10. **Post-rollout review:** monitor emerging hotspots, read amplification, physical placement/AZ failures, backup/restore, and runbooks.

None of these 10 steps allows substituting a toy hash simulator for **real-engine testing** when making production decisions.

## Conclusion

**Designing keys and partitions for skewed data coordinates data layout, queries, load, and business correctness.** There is no universal rule like “just hash it” or “just add more buckets.”

Key takeaways to remember:

- **High key cardinality is not enough:** actual distribution of reads, writes, and resource cost determines hotspots.
- **Hashing distributes distinct keys**, but cannot break the bottleneck of a single hot mutable item.
- **Tenant-only locality helps reads yet creates hot partitions** when one tenant drives 45% of traffic.
- **Composite hash buckets split hot tenants**, at the cost of higher read fan-out, complex pagination, and index/projection overhead.
- **Time bucketing splits historical volume**, while hot current-time writes may still need hash subbuckets.
- **Adding nodes does not expand atomic boundaries:** `available >= 0` inventory still requires serialization, escrow, or a strict quota protocol.
- **Sort/clustering keys and query paths must be co-designed with partition keys**—never optimize writes while neglecting GET-by-ID or latest-50.
- **Secondary indexes develop their own hotspots**, even when the base table is perfectly balanced.
- **Bucket counts need versioning and routing policies:** changing `%16` to `%32` without migration makes existing records unreachable.
- **Physical placement, replica/AZ distribution, and N+AZ headroom** are distinct concerns; virtual buckets are not physical nodes.
- **Testing must include real skew, bursts, fan-out, and fault/recovery drills**, validating per-shard load, p99, RUs/IOPS, and business invariants.
- **Migration is a dual-state process:** backfill, capture changes, reconcile, fence, cut over, back up, and maintain a rollback plan.

Final question when evaluating any design:

> **“For our hottest tenant or key, how much work and byte volume hits each partition at peak; how many partitions does each critical query touch; which operations require atomicity; and do load tests prove every requirement still holds when hotspots shift or a failure domain disappears?”**

When you can answer that with reproducible workloads, real per-shard metrics, and reconciliation evidence, partition-key selection becomes a **grounded NoSQL engineering decision** rather than guesswork.
