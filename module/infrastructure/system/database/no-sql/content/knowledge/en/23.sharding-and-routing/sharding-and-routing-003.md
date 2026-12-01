# Choosing a Shard Key from Access Patterns and Data Distribution

A NoSQL system storing hundreds of millions of events begins exhibiting contradictory symptoms: overall cluster CPU is low, yet one node is constantly overloaded; adding nodes does not increase write throughput; queries fetching one customer's history hit every shard; or one shard holds too much data for a large tenant while other shards sit nearly empty.

The common thread is often the **shard key**—the attribute used to decide which shard a record or unit of data belongs to. Choosing the right shard key distributes data and load according to target goals while routing critical queries to **as few shards as possible**. Choosing poorly forces the architecture into painful trade-offs among **hot partitions**, **scatter-gather**, **cross-shard transactions**, and **expensive data movement**.

This lesson in **Database No SQL → Sharding and Routing** focuses on how to **choose a shard key from access patterns and data distribution**, not merely from column names or uniqueness. We will build a query matrix, compute cardinality/skew, compare keys by tenant, identifier, time, range, hash, and compound keys; analyze **colocation, fan-out, hot keys, and resharding**; contrast how MongoDB, DynamoDB, Cassandra, HBase, Redis Cluster, and search engines interpret them; and design a benchmark and decision process.

> **Scope:** Shard key, partition key, routing key, and row key are **not strictly synonymous** across products. Physical partition structure, split/merge mechanics, hash/range routing, indexing rules, and transaction limits depend on the engine and version. Numerical figures are illustrative learning assumptions, not vendor benchmark results.

## 1. What Does Sharding Solve?

**Sharding** splits a logical dataset into multiple parts and assigns those parts to different storage/coordination units.

For example, a collection **Orders** with 120 million records:

~~~text
                   Logical collection: Orders
                           |
                Shard routing function
                           |
              +------------+-------------+
              |            |             |
            Shard A      Shard B       Shard C
          orders ...    orders ...     orders ...
~~~

When record counts and traffic exceed a single node's capacity, sharding can help:
- Distribute **disk capacity**.
- Distribute **write throughput**.
- Allow multiple nodes to serve **reads**.
- Manage data by **tenant, region, or time**.
- Isolate or relocate a portion of a workload.
- Scale capacity on demand instead of only upgrading single-node hardware.

Yet sharding **is not free**:
- A query may need to touch multiple shards.
- Indexes and joins may no longer reside on the same node.
- Cross-shard transactions are typically more complex or costly.
- Resharding requires copying data, handling concurrent writes, and executing cutovers.
- A single hot shard or hot partition can dominate cluster-wide p99.

### 1.1. Distinguishing Sharding from Replication

| Concept | Primary Goal | Example |
| --- | --- | --- |
| **Sharding/partitioning** | Split data into parts with distinct ownership | `SKU-A` belongs to shard 1, `SKU-B` belongs to shard 2 |
| **Replication** | Maintain multiple copies of the same data subset | Shard 1 has replicas on 3 nodes |
| **Rebalancing** | Move data subsets between nodes/shards | Move a hot partition off an overloaded node |
| **Resharding** | Change the split or `key → shard` mapping | From `tenantId` to `tenantId+bucket` |
| **Routing** | Determine which shard must receive a request | Hash `tenantId` → partition |
| **Secondary index** | Look up data by a non-sharding attribute | Query orders by `paymentStatus` |

A cluster with **16 shards, replication factor = 3** can contain 48 shard data copies (counted as logical replicas) across the system's nodes. **48 replica placements** do not mean 48 independent shards or 48× logical storage capacity.

### 1.2. A Logical Partition Does Not Always Equal a Physical Shard

Many systems layer abstractions:

~~~text
Application key
    -> Logical partition/routing token
    -> Physical partition/tablet/chunk
    -> Storage node
    -> Replica group
~~~

One partition-key value can map to a hash range or a physical unit; one physical shard holds many key values. Some engines automatically split/merge physical partitions, yet **cannot always divide the load of a single ultra-hot logical key** while preserving the same atomicity model.

In operations, you must know which level a metric describes:
- Is **one key value** hot?
- Is **one logical partition** oversized?
- Is **one physical partition/tablet** overloaded?
- Is **one node** hosting multiple hot partitions?
- Is **one data region** experiencing network/replication congestion?

Four different root causes require different remedies.

## 2. The Shard Key Decides Where Data Goes

A general model:

\[
shard = route(shardKey, shardMap)
\]

Where:
- **shardKey:** one or more attributes extracted from a record or request.
- **route:** a hash/range/lookup function or engine mechanism.
- **shardMap:** the mapping from logical partitions or ranges to actual shards.

Example:

~~~~text
Order:
  orderId   = O-901
  tenantId  = T-42
  userId    = U-77
  createdAt = 2026-11-14T09:30:00Z

Candidate key A: tenantId
Candidate key B: orderId
Candidate key C: (tenantId, monthBucket)
Candidate key D: hash(userId)
Candidate key E: (region, tenantId, bucket)
~~~~

Each choice produces **a different distribution and a different access path**. No single key is best for every workload.

### 2.1. Read Paths with a Shard Key

Suppose the application frequently calls:

~~~~http
GET /tenants/T-42/orders?from=2026-11-01&to=2026-11-30
~~~~

If the routing key matches tenant and time window, the request can be directed to a narrow set of shards/partitions.

A query carrying sufficient routing predicates:

~~~~text
tenantId = T-42
monthBucket in {2026-11}
~~~~

can behave completely differently from a query carrying only:

~~~~text
paymentStatus = PENDING
~~~~

If `paymentStatus` is not in the routing key, the system may have to **scatter-gather**, rely on a global index, or use a separate read model.

### 2.2. Scatter-Gather

**Scatter-gather** fans a request out to multiple shards, then merges the results:

~~~~mermaid
flowchart LR
    Q["Query status=PENDING"] --> ROUTER["Router"]
    ROUTER --> A["Shard A"]
    ROUTER --> B["Shard B"]
    ROUTER --> C["Shard C"]
    A --> MERGE["Merge, sort, limit"]
    B --> MERGE
    C --> MERGE
    MERGE --> RES["API response"]
~~~~

Costs can include:
- One RPC to each involved shard.
- Local index lookup/scan on each shard.
- Network transfer of candidate rows.
- Coordinator merge/sort/dedup.
- Tail latency dictated by the slowest shard.
- Cost and concurrency scaling with shard count.

With 64 shards, if every page query hits all 64 shards, increasing the shard count can **make a user query more expensive**, even though storage per shard decreases.

### 2.3. Queries Without a Shard Key Do Not Always Mean Full Scans

Depending on the engine, you may have:
- A global secondary index or key lookup table.
- Local secondary indexes on each shard.
- A lookup index routing to a subset of shards.
- A search engine/read model designed for non-shard-key queries.
- An auto-routing mechanism or sophisticated query planner.

Hence the accurate statement is: **lacking an appropriate routing predicate risks fan-out or requires secondary indexes**, rather than every such query inevitably scanning the entire dataset.

## 3. Start from Access Patterns, Not Column Names

The shard key must be chosen based on **the operations that actually dominate system load and requirements**.

Instead of asking “Which column is most unique?”, list:
- Which APIs are called most frequently?
- Which queries have the strictest p99 SLOs?
- Which fields appear in filters/ranges/sorts?
- How many rows are read/written per request?
- Which units require **atomic updates or transactions**?
- Which tenants/users/devices generate uneven load?
- Which queries are rare yet scan huge volumes?
- Does data grow primarily along **time or tenant**?
- Do geographic regions impose routing or data residency requirements?

### 3.1. Access-Pattern Matrix Example for a Booking System

Suppose a system stores **Bookings**:

| Operation | Primary Predicate | Assumed Request Share | SLO | Special Requirements |
| --- | --- | ---: | --- | --- |
| Create booking | `tenantId + bookingId` | 22% | p99 150 ms | Must not duplicate `operationId` |
| View booking | `tenantId + bookingId` | 30% | p99 80 ms | Point lookup |
| User's booking list | `tenantId + userId + time range` | 18% | p99 120 ms | Sort newest first |
| Room booking schedule | `tenantId + roomId + time range` | 12% | p99 120 ms | Slot conflict check |
| Admin list `PENDING` status | `tenantId + status + time range` | 6% | p99 300 ms | Projection acceptable |
| Find booking by email | `tenantId + normalizedEmail` | 5% | p99 250 ms | Protect PII |
| Monthly revenue report | `tenantId + month` | 4% | Batch | Aggregation |
| Cross-tenant audit | `global/time range` | 3% | Minutes | Can run offline |

**Percentages are illustrative only.** In a real system, gather them from tracing, query logs, metrics, business forecasts, and load tests—never assume linearity with API endpoint count.

### 3.2. Categorizing Access Paths

From the matrix, we observe:
- **`tenantId + bookingId`:** critical point lookup, cleanly routable when `tenantId` is known.
- **`tenantId + userId + time`:** user history query; must avoid opening unbounded partitions.
- **`tenantId + roomId + time`:** tied to the invariant of never double-booking a slot.
- **`tenantId + status`:** tenant-wide query; can fan out if the tenant is huge.
- **Global audit:** never let 3% batch queries dictate partitioning for 97% online traffic.

A shard key should optimize the paths that are **most resource-intensive and hardest to replace**, while other queries can be served via indexes/read models tailored to their access patterns.

### 3.3. QPS Is Not the Only Weight

Two queries:
- Q1 runs 10,000 times/s, each a 1 KiB point lookup.
- Q2 runs 10 times/s, each scanning 1 GiB.

Q2 has low QPS yet can read **10 GiB/s** if real data matches the model. Therefore balance:
- Frequency.
- Bytes scanned/returned.
- CPU per query.
- Shards touched.
- Peak concurrency.
- p99 deadline.
- Business criticality.
- Compaction/index/update overhead.

A rough cost model can use:

\[
Cost_i = frequency_i \times costPerRequest_i
\]

However, **`costPerRequest`** must be measured or reasoned from topology and query plans; do not blindly use filter-field count as a cost proxy.

## 4. Data Distribution: Cardinality Is Necessary, Not Sufficient

**Cardinality of shard-key values** is the number of distinct key values in the dataset under consideration.

Examples:
- **`region`** has 3 values.
- **`countryCode`** has roughly a couple hundred values.
- **`tenantId`** has 50,000 values.
- **`userId`** has 20 million values.
- **`bookingId`** is roughly the total booking count.

Very low cardinality usually makes distributing load across many shards difficult if the engine cannot split a single key value. Yet **very high cardinality does not automatically prove uniform distribution**.

### 4.1. A Key with Thousands of Values Can Still Skew Heavily

Suppose:
- 100,000 tenants.
- 1 large tenant generates **35% of total write traffic**.
- The remaining 99,999 tenants share **65%**.

If `key = tenantId` and each individual tenant is bound to an unsplittable logical partition, **the large tenant can become a hot partition** despite 100,000 distinct values.

When adding shards:
- Small tenants spread out more evenly.
- The large tenant still keeps 35% of the load on the unit responsible for that key, unless the storage engine has a mechanism to distribute it further.

**What matters is load distribution across keys, not merely key count.**

### 4.2. Three Distributions to Measure Separately

1. **Rows per key:** how many records each key value has.
2. **Bytes per key:** total data and index size per key.
3. **Operations per key:** read/write QPS, I/O bytes, and CPU per key.

A key with 100 million historical rows and rare requests can be **storage hot**, whereas a key with a single row updated 50,000 times/s is **write hot**.

### 4.3. Skew and Top-Key Ratios

Useful numbers:
- What % of writes does the top 1 key account for?
- What % of reads do the top 10 keys account for?
- What % of bytes does the top 1% of tenants occupy?
- p50/p95/p99 rows or bytes per key.
- Max-to-average load ratio.
- Gini coefficient/entropy for deeper analysis.
- Distribution during **peak hours**, not just daily totals.

Example:

~~~~text
Total writes: 100,000/s
Shard count: 10
Ideal average: 10,000/s per shard

Actual writes:
  Shard A: 47,000/s
  Shard B:  7,000/s
  ...
  Shard J:  5,000/s
~~~~

Even though aggregate capacity might ideally be 10 × 15,000 = 150,000 writes/s, Shard A already exceeds 15,000 writes/s. The cluster bottlenecks **on the max shard**, not total throughput.

### 4.4. Basic Load-Balance Formula

With `S` shards and total load `R`:

\[
R_{avg} = \frac{R}{S}
\]

Define:

\[
SkewRatio = \frac{R_{maxShard}}{R_{avg}}
\]

If `R=100,000` writes/s, `S=10`, and the hottest shard sees `47,000/s`:

\[
SkewRatio = \frac{47,000}{10,000} = 4.7
\]

This is an intuitive gauge, not the sole standard metric. A high `SkewRatio` indicates a shard is much hotter than average; inspect node capacity, replication, batching, CPU, and I/O as well.

## 5. Attributes to Evaluate in a Shard Key

A candidate shard key should be analyzed across multiple dimensions:

| Dimension | Question |
| --- | --- |
| **Cardinality** | Are there enough distinct values to distribute data and load? |
| **Frequency skew** | Do a few values dominate reads/writes? |
| **Data-size skew** | Do a few keys hold too many bytes or rows? |
| **Query targeting** | How many requests carry enough key info to route? |
| **Range locality** | Can time/range queries be served by few partitions? |
| **Write distribution** | Does continuous ingest pile onto the start/end of a key range? |
| **Transaction scope** | Are records updated together colocated? |
| **Uniqueness** | Are global uniqueness/conditional guards constrained by the key? |
| **Mutability** | Does the key value change over a record's lifecycle? |
| **Growth** | Over 12–24 months, how do hot keys and data evolve? |
| **Geography** | Are there tenant region-routing or residency requirements? |
| **Operational flexibility** | Can we split/migrate/reshard if the key goes bad? |
| **Security** | Does the key expose PII, allow ID guessing, or ease enumeration? |
| **Cost** | Query fan-out, secondary indexes, replication, egress, and storage? |

**There is no absolute score**: dimensions conflict. A key enabling fast point lookups may scatter time-based reports; a key good for range scans may create a hot write range.

## 6. Tenant Keys: Good Locality, Risk of Hot Large Tenants

In multi-tenant apps, picking **`tenantId`** is often tempting because:
- Most queries include `tenantId`.
- Same-tenant data can be grouped or routed cleanly.
- Per-tenant backup/export/migration is easier.
- Certain security/data residency policies align with tenants.
- Per-tenant QPS limits/billing are easier to enforce.

~~~~text
Tenant T1 -> T1's data and requests
Tenant T2 -> T2's data and requests
Tenant T3 -> T3's data and requests
~~~~

However, `tenantId` alone can be a terrible choice when one tenant has massive volume or bursts.

### 6.1. When Can `tenantId` Alone Work?

- Tenant count is sufficiently high.
- No single tenant dominates load.
- Every tenant stays below the engine's partition threshold.
- Queries and invariants mostly stay within a tenant.
- The engine has placement/routing suited for this data shape.
- Workload growth will not unexpectedly create a “mega-tenant”.

### 6.2. When One Tenant Is Huge

Suppose:
- Tenant `T-LARGE` has 12 million bookings, 40% of writes/s.
- Small tenants each have a few thousand bookings.
- A per-tenant logical partition cannot share load simply by adding nodes.

A common option is **`(tenantId, bucketId)`**:

~~~~text
T-LARGE#bucket-00
T-LARGE#bucket-01
...
T-LARGE#bucket-15
~~~~

Buckets can be derived from:
- Hashing `bookingId`.
- Hashing `userId`.
- A time bucket.
- A pre-allocated shard suffix.

However, querying “all bookings of `T-LARGE`” must now **fan out** across buckets. This is an intentional trade-off: **write distribution vs. tenant-wide query locality**.

### 6.3. Including `tenantId` in the Key Does Not Automatically Provide Tenant Isolation

When using `tenantId`:
- Every API must still check the tenant in the auth context.
- Never let a client pick another user's `tenantId`.
- Indexes/read models must enforce tenant isolation.
- Permission filtering must live on the authoritative data path.
- Never treat shard location as proof of access rights.

**The shard key serves routing; authorization is a separate constraint system.**

## 7. Unique ID Keys: Good Distribution, Potentially Costly Group Queries

If every record has a roughly random **`bookingId`**, using `hash(bookingId)` can distribute rows quite evenly.

~~~~text
bookingId=O-101 -> Shard A
bookingId=O-102 -> Shard C
bookingId=O-103 -> Shard B
~~~~

Pros:
- Point lookups knowing `bookingId` can target one shard.
- Write load spreads when IDs/hashes have good entropy.
- Avoids tail-range write piling if hashed across the space.

Cons:
- Queries by **`tenantId`** may hit many shards or require secondary indexes.
- A user's booking list has no natural locality.
- Transactions updating multiple bookings of the same tenant may be cross-shard.
- Per-tenant export/retention is more complex.

### 7.1. “Unique” Does Not Guarantee Uniform Routing

Sequential IDs (`1, 2, 3, ...`) are unique, yet under **range** sharding, new writes concentrate on the latest range.

Conversely, time-ordered IDs increase monotonically, yet under **hash routing**, the system can still distribute well. **Distinguish key-value distribution from how the engine maps keys to physical partitions.**

### 7.2. Choosing `orderId` or `userId`?

If 90% of the workload is:

~~~~http
GET /orders/O-901
~~~~

and queries carry the full `orderId`, routing by `orderId` can be effective.

If 90% of the workload is:

~~~~http
GET /users/U-77/orders?limit=20
~~~~

then routing by `userId` or a `userId`-keyed read projection may fit better.

**The dominant queries must be the primary input, not ID uniqueness.**

## 8. Range Sharding: Good Locality, Boundary Hotspot Risk

**Range-based sharding** groups contiguous key values into intervals.

~~~~text
Shard A: orderDate < 2026-01
Shard B: 2026-01 <= orderDate < 2026-07
Shard C: orderDate >= 2026-07
~~~~

Potential benefits:
- Time/range queries touch only a few shards.
- Ordered data scans are more convenient.
- Archiving/migrating by range can be easier if supported by the engine.

Risks:
- All writes with the newest timestamps can pile into the **trailing range**.
- A spike day/month can make a partition hot.
- Splits/migrations may trigger only after a hotspot already forms.
- One range may have small byte size yet very high QPS, or vice versa.

### 8.1. Monotonically Increasing Keys

For example, `key = createdAt`:

~~~~text
09:00:00 -> tail range
09:00:01 -> tail range
09:00:02 -> tail range
...
~~~~

This is a **moving hotspot**: most writes hit the range covering the current timestamp.

Adding physical shards may **fail to split writes immediately** if the layout keeps funneling into one active range and routing/splits do not disperse that traffic.

### 8.2. Do Important Range Queries Require Range Sharding?

No. A system can:
- Hash by tenant/user to distribute writes.
- Sort records **by time inside each partition**.
- Use an appropriate time index.
- Build date-bucketed projections.
- Query a known set of partitions in batches.

The key question is **what scope the range query must span**: the whole system, or one tenant/device's history? If queries almost always include `deviceId`, **partition by `deviceId` + sort by `eventTime`** can beat global sharding by `eventTime`.

## 9. Hash Sharding: Balances Key Values, Trades Off Range Locality

Conceptual routing:

\[
shard = hash(key) \bmod S
\]

With `S=8`, independent keys with well-distributed hashes spread across 8 shards.

Benefits:
- Prevents monotonic growth from pushing all writes into a tail range.
- Disperses diverse keys, especially with high cardinality.
- Point-lookup routing is fast when the full key is known.

Trade-offs:
- Records adjacent in time/ID can land on different shards.
- Range scans lacking a specific shard key may fan out.
- **One hot key** remains one hot key; hashing does not split one value into many values.
- With simple modulo, growing `S` can remap huge numbers of keys; real engines use virtual partitions, token ranges, or dedicated consistent hashing/placement.

### 9.1. Hashing Does Not Split an Elephant Tenant

If:

~~~~text
key = tenantId
hash(T-LARGE) = shard-5
~~~~

then 40% of `T-LARGE`'s traffic still concentrates on `shard-5`, even with a perfect hash function. Hashing only **distributes many distinct keys**, not the traffic of **a single key**.

### 9.2. Hash Prefixes and Product Capabilities

Some engines support **hashed shard keys** natively; some require the application to generate suffixes/buckets; some auto-split physical partitions within limits.

Never assume a `hash(tenantId)` syntax in one database behaves identically to `partition key = tenantId` in another. Routing semantics must be verified on the target engine.

### 9.3. Never Use an Unstable Hash Function Across Versions

If the application generates suffixes itself:

~~~~text
bucket = hash(orderId) mod 16
~~~~

you must standardize:
- A deterministic hash algorithm across Java, Python, and Go.
- UTF-8 encoding and key normalization.
- Signed vs. unsigned hash math.
- Versioned bucket counts.
- How to read older data after changing bucket counts.
- Recovery paths if service configs drift.

A **`16 → 32` bucket** change via modulo without migration can make reads check new buckets while data still sits in old ones.

## 10. Compound Shard Keys: Component Order Dictates Routing

A compound key might look like:

~~~~text
(tenantId, userId)
(tenantId, monthBucket)
(tenantId, roomId, dayBucket)
(region, tenantId, eventId)
(tenantId, bucketId, createdAt)
~~~~

Common goals:
- Narrow queries to a tenant.
- Split large datasets into buckets.
- Keep related records close together.
- Support range queries within a group.
- Spread writes beyond a single key's limits.

### 10.1. Are There Enough Predicates to Route?

Suppose the shard key is defined in a specific order:

~~~~text
(tenantId, bucketId)
~~~~

A request knowing `tenantId` without `bucketId` may have to query **all buckets of that tenant** or rely on specialized routing/indexes.

A request knowing both `tenantId` and `bucketId` can hit a narrower set.

However, **rules for prefix matching, hashing, ranges, and targeted routing depend on the engine**. Do not extrapolate SQL compound-index behavior to every NoSQL composite shard key.

### 10.2. Does Putting a Timestamp at the End of the Key Automatically Distribute Writes?

Not if the prefix identifies an oversized logical partition and the timestamp is merely a **clustering/sort key inside the partition**.

For example, in a model with `partition key = tenantId` and `sort key = createdAt`:

~~~~text
Partition key: T-LARGE
Sort key: 2026-11-14T09:00:01
Sort key: 2026-11-14T09:00:02
...
~~~~

Events still share the same logical partition `T-LARGE` under those semantics. Sorting by time aids range queries within the partition without splitting load across multiple partitions.

### 10.3. Colocation and Distribution Are Conflicting Goals

If all bookings of one user sit in one partition:
- Fetching history is fast.
- Yet an ultra-hot user can overload it.

If bookings are split across many buckets:
- Ingest spreads out.
- History must fan out and merge.

One approach keeps **distributed write paths** and builds **read projections/materialized views** optimized for history queries. That adds storage, processing, eventual freshness, and idempotency requirements.

## 11. Time Bucketing: Splitting by Time to Bound Partitions

For time-series/IoT/logs, keying only by device without bucketing can create unboundedly growing partitions.

~~~~text
deviceId = D-42
eventTime: 2020 -> 2026 -> 2030 ...
~~~~

A design pattern:

~~~~text
Partition key = (deviceId, dayBucket)
Clustering/sort key = (eventTime, eventId)
~~~~

Example:

~~~~text
(D-42, 2026-11-14) -> events sorted by time
(D-42, 2026-11-15) -> next day's events
~~~~

Benefits:
- Bounds partition size per window.
- “Last 24 hours of D-42” usually touches one or two buckets.
- Window-based retention/archival can be simpler.
- Old data does not bloat a single partition forever.

Risks:
- “Full 5-year history” queries must read many buckets.
- A hyperactive device can still overload **today's bucket**.
- Late-arriving data writes into older buckets.
- Must decide between **`eventTime` and `ingestionTime`**.
- Mixed TTLs and historical updates can complicate cleanup/compaction.

### 11.1. Size Buckets by Load and Queries

Suppose one device emits 1,000 events/s at ~1 KiB each:

\[
B_{\text{day}}=1,000\times86,400\times1,024
\]

That is ~**82.4 GiB of payload/day** for a single device. A **daily bucket** can be too large for many engines or create a hotspot even with many other devices.

With hourly buckets:

\[
B_{\text{hour}}=1,000\times3,600\times1,024
\approx3.43\text{ GiB/hour}
\]

This may still be large depending on the engine/system, yet dramatically reduces the size of **one logical bucket**.

You must also measure **write QPS on the active bucket**: switching day → hour does not reduce 1,000 writes/s if all writes for that device in that hour still hit one partition. To split **current write load**, you may need a hash suffix/salt and read fan-out.

### 11.2. Time Buckets Alone Do Not Prevent Hot Current Windows

~~~~text
Partition: (deviceId=D-42, hour=09)
  all 1,000 writes/s during hour 09
~~~~

Options:
- **`(deviceId, hour, bucketId)`** with `bucketId` derived from `eventId` to distribute.
- Throttle/buffer/batch ingestion per contract.
- Split an ultra-hot device into multiple logical producer channels.
- Adjust partitioning to match load and query cardinality.

With 16 buckets added, a “latest 100” query must fetch candidates from multiple buckets and **merge by `(eventTime, eventId)`**—never read only bucket 0.

### 11.3. Event Time vs. Ingestion Time

An event generated at 23:58 on Day D arrives at the server at 00:05 on Day D+1:

- Bucketing by **`eventTime`** aids queries by occurrence time, but sends late writes into older buckets.
- Bucketing by **`ingestionTime`** keeps writes advancing with arrival time, but `eventTime` queries need mapping or secondary indexes.
- Device timestamps can be skewed or spoofed; define validation/canonicalization policies.

A time-series design must define **maximum allowed lateness**, retention, and out-of-order handling upfront.

## 12. Salting and Synthetic Buckets: Fixing Hot Keys at a Read Cost

**Salting** appends a synthetic distribution component to a key.

Suppose tenant `T-LARGE` generates 40,000 writes/s, while one partition sustains 5,000 writes/s in the measured workload. A design might use **16 buckets**:

~~~~text
T-LARGE#00
T-LARGE#01
...
T-LARGE#15
~~~~

If truly evenly distributed, average load per bucket is:

\[
40,000/16 = 2,500\text{ writes/s}
\]

This is an **assumed expectation**, before overhead or key-distribution skew.

### 12.1. Random Salt vs. Deterministic Salt?

**Random salt**:
- Distributes writes fairly evenly.
- Finding a specific entity requires knowing the salt used or storing a mapping.
- Never re-randomize on retry, or one operation could land in a different bucket.

**Deterministic salt**:
- E.g., `bucketId = stableHash(orderId) mod 16`.
- Looking up an order by ID can recompute the bucket.
- If orders are independent, writes spread fairly evenly.
- Tenant queries lacking `orderId` must read multiple buckets.

### 12.2. A Secondary Key Must Not Duplicate Logical Identity

If reservation `OP-101` is created in `bucket=3` but a retry hashes to `bucket=7` due to an unstable hash, both requests could create two reservations. You need:
- Deterministic/versioned hashing.
- Stable operation IDs.
- Properly scoped uniqueness/conditional guards.
- A dedup ledger lookup not broken by bucketing.
- Migration rules when changing the bucketing algorithm.

### 12.3. Bucket Counts Need Not Be Fixed Across All Tenants

A small tenant may need only 1 bucket, while a large tenant needs 16 or 64. You can use **routing metadata**:

~~~~json
{
  "tenantId": "T-LARGE",
  "bucketCount": 16,
  "routingVersion": 3
}
~~~~

However, the application must:
- Verify routing versions consistently.
- Handle `bucketCount` changes via migration.
- Prevent stale writers from using old versions after cutover.
- Query older buckets too if historical data spanned multiple bucket counts.
- Guard against duplicates and missing records.

Poorly managed routing metadata can cause subtler data corruption than the original hot shard.

## 13. Query-Driven Data Modeling and Separate Read/Write Models

A dataset often has multiple access patterns that **cannot all be optimized by a single shard key**.

Examples:
- Read booking by `bookingId`.
- Booking history by `userId`.
- Room schedule by `roomId` and time.
- `PENDING` orders by tenant/status.

One option is a correctness-focused **source of truth** paired with read projections:

~~~~mermaid
flowchart LR
    API["Booking API"] --> SOURCE[("Booking authority: routed by slot/order")]
    SOURCE --> OUT["Outbox / CDC"]
    OUT --> U[("BookingsByUser")]
    OUT --> R[("BookingsByRoom")]
    OUT --> S[("PendingByTenant")]
~~~~

Each projection can use a different partition/routing key:
- **`BookingsByUser`:** `(tenantId, userId, monthBucket)`.
- **`BookingsByRoom`:** `(tenantId, roomId, dayBucket)`.
- **`PendingByTenant`:** `(tenantId, status, timeBucket)`, bucketed for large tenants.

Benefit: fast queries without forcing the source to serve every fan-out.

Costs:
- Extra writes / index amplification.
- Eventual lag.
- Retries, out-of-order, and duplicate events.
- Rebuilds and reconciliation.
- Source records must carry clear `operationId`/version.
- Never use a lagging read projection as the final decision point for unique room slots.

**Denormalization and sharding must be designed together**: if 4 critical queries clash heavily on locality, you usually need multiple access paths rather than one magic key.

## 14. Colocation: Should Co-Transacted Items Share a Shard?

If two records are always updated together, placing them on the same shard **may** cut network cost or enable transactions/atomicity within engine-supported boundaries.

Example storing a room slot:

~~~~json
{
  "slotKey": "TENANT#T-42#ROOM#R-08#DAY#2026-12-01",
  "status": "FREE",
  "bookingId": null,
  "version": 17
}
~~~~

A reservation request uses a conditional update on **`slotKey`**:

~~~~text
IF status == FREE
THEN status = RESERVED, bookingId = B-901, version += 1
~~~~

In models supporting atomic item updates, a logical slot serves as the **contention arbiter**.

### 14.1. Same Shard Does Not Automatically Mean Transaction

A system may guarantee atomicity only:
- Within one document.
- Within one item.
- Within one partition.
- Within a bounded transaction scope.

If two entities sit on the same physical shard yet the API lacks matching multi-row transactions, **do not assume they commit together**.

### 14.2. Different Shards Do Not Automatically Mean Impossible Transactions

Some NoSQL databases provide **distributed transactions** across shards, with specific limits and costs. They can be atomic yet increase:
- Coordination and locking/metadata overhead.
- Round trips.
- Retries/aborts under contention.
- Commit-outcome ambiguity on disconnects.
- p99 latency and unavailability when one shard lacks quorum.

Thus colocation optimizes the **transaction path**, rather than implying “cross-shard is impossible”.

### 14.3. Design Aggregates Around Invariants

If business rules require:
- Each room slot has at most one active booking.
- One `operationId` reserves a slot at most once.
- Tenant quotas are never exceeded.

Identify **which object/transaction enforces each invariant** before picking keys. Simply putting data in the same tenant is insufficient if two concurrent operations contend for the same slot.

## 15. Unique Constraints, Idempotency, and Routing

A shard key affects how the system enforces **unique indexes or conditional guards**.

Suppose **global email uniqueness** is required. If user data is sharded by `tenantId`, the same `normalizedEmail` can appear on multiple shards. A **per-shard local** unique constraint will not necessarily prevent global duplicates.

Options to analyze:
- Does the engine support a global unique index?
- Must the unique key include the shard key?
- Can the invariant be scoped to a tenant?
- Can you build an email-keyed registry/authority to claim uniqueness?
- Can IDs come from an authoritative issuer with duplicate checks?
- Would registry lookups create a hot partition?

### 15.1. Business Uniqueness Must State Its Scope

Two different contracts:
1. **`(tenantId, normalizedEmail)`** unique: the same email can exist in two different tenants.
2. **`normalizedEmail`** globally unique: no two tenants may share an email.

Choosing `tenantId` as the shard key suits (1) better than (2), though exact behavior depends on the engine's unique index/transaction mechanics.

### 15.2. Idempotency Ledgers Must Be Found by a Stable Key

If every retry creating a booking carries `operationId` `OP-101`:
- The same `OP-101` must map back to **the exact same logical operation record**.
- The routing key should resolve deterministically.
- The ledger and side effect need matching atomicity/consistency boundaries.
- Resharding must preserve lookup of older `OP-101` records.
- Never pick a fresh random bucket on each HTTP attempt.

**Sharding can break retry deduplication if routing for the same operation is unstable.**

## 16. Shard-Key Mutability and Record Lifecycle

A tempting filter field may **change frequently**:
- `orderStatus`: `PENDING → CONFIRMED → CANCELLED`.
- User tier: `FREE → PREMIUM`.
- Tenant region: `VN → EU` due to migration.
- Document owner/team.
- `lastUpdatedAt` timestamp.

If the shard key contains mutable fields, every update may have to **move the record to another shard** or hit engine restrictions depending on the product.

### 16.1. Using `status` as the Shard Key Causes Hotspots and Moves

~~~~text
Key: status

Every new order starts as PENDING.
After a few seconds, it transitions to CONFIRMED.
~~~~

Problems:
- Low cardinality on `status`.
- Write hotspot on `PENDING`.
- Records switch partitions when status changes.
- Status queries have locality yet poor selectivity.
- One shard may absorb most new writes.

Better alternatives typically:
- Use a stable, high-cardinality, well-distributed key for the source.
- Build an index or **`PendingOrders` projection** keyed by status/time.
- Bucket admin dashboards when necessary.

### 16.2. Tenant Region May Change Due to Residency Policy

If choosing `(region, tenantId)`:
- Data can be placed per region when supported by the engine.
- Yet moving a tenant requires migration/cutover.
- Legal rules may restrict copying backups, logs, and replicas to other regions.
- Changing region metadata without moving data does not satisfy data residency.

**Location-aware sharding** is an operational and compliance plan, not just adding a `region` field to a key.

## 17. Query Sorting and Pagination Depend on the Shard Key

A query:

~~~~http
GET /users/U-77/orders?sort=createdAt_desc&limit=20
~~~~

If `U-77`'s orders sit together in one partition or a small bucket set, the storage engine can read along the sort key/range cheaply.

If orders scatter across 128 shards:
- Every shard must return candidates.
- The router merges by `createdAt`.
- Far more than 20 rows may be read.
- Cursors must maintain stable ordering and tie-breakers.
- Multi-page pagination easily duplicates/misses items under concurrent writes.

### 17.1. Cursor Pagination

A sound cursor can carry:
- `createdAt` of the last item.
- `orderId` tie-breaker.
- Shard routing/version.
- Snapshot/consistency token if supported by the engine.

Never use huge offsets on scatter-gather queries without measuring cost.

### 17.2. Time-Range Sorting Within a Partition

If `key = (tenantId, userId, monthBucket)` and `sort key = (createdAt, orderId)`, a 30-day history query reads one or a few buckets, while cross-month queries require merging.

If a “latest 20” query must read 16 salted buckets:
- Request top-k candidates from each bucket.
- Merge globally by `(createdAt, orderId)`.
- Handle pages/cursors consistently.
- Avoid missing events in lagging buckets.

**Sorting and pagination correctness is part of access-pattern design**, not just performance.

## 18. MongoDB Example: Choosing a Shard Key by Query Shape

In MongoDB sharding, designers commonly weigh:
- **Ranged shard keys** to support range-query locality.
- **Hashed shard keys** to disperse values instead of piling into the trailing range.
- **Compound shard keys** whose prefix/fields match common query shapes.
- **Zone sharding** when placement rules are needed.
- **Targeted queries** when the router can infer shards/ranges.
- Version-specific chunk movement, resharding, and unique index constraints.

Example source collection:

~~~~json
{
  "_id": "O-901",
  "tenantId": "T-42",
  "userId": "U-77",
  "createdAt": "2026-11-14T09:30:00Z",
  "status": "CONFIRMED",
  "totalMinor": 1390000
}
~~~~

### 18.1. A Shard Key on `createdAt` Alone

May assist certain time-range queries, but if the key increases monotonically, new writes risk piling into the trailing range under **range routing**. To assess the impact, inspect chunk/range placement and real write distribution.

### 18.2. A Hashed Key on `_id`

Illustrative syntax in the MongoDB shell once the collection and cluster prerequisites are prepared:

~~~~javascript
sh.shardCollection(
  "commerce.orders",
  { _id: "hashed" }
);
~~~~

This can distribute point writes by hashed `_id`, yet queries providing only `tenantId` or `createdAt` **do not automatically get targeted routing**. Other indexes can speed up local scans without changing routing requirements unless planned otherwise.

Never copy commands into production without checking:
- Existing collections/indexes.
- Desired unique constraints.
- Cluster/shard topology.
- Existing data and resharding plan.
- Version support and limits for the chosen shard key.

### 18.3. Compound Key by Tenant

Another candidate:

~~~~javascript
sh.shardCollection(
  "commerce.orders",
  { tenantId: 1, orderId: 1 }
);
~~~~

This assumes a normalized `orderId` field and appropriate index/uniqueness preconditions. It can target queries carrying `tenantId` via range/compound sharding, though giant tenants or sequential `orderId`s still require skew and hotspot analysis.

**A compound shard key does not guarantee each tenant stays on a single shard**, because ranges can be split/migrated across shards; furthermore, query targeting depends on predicates and the shard map.

### 18.4. `explain` and Targeted Routing

For common queries:

~~~~javascript
db.orders.find({
  tenantId: "T-42",
  orderId: "O-901"
});

db.orders.find({
  tenantId: "T-42",
  status: "PENDING"
}).sort({createdAt: -1}).limit(20);
~~~~

Inspect **`explain`/query plans** and metrics:
- Number of shards targeted.
- Indexes used on each shard.
- Keys/documents examined.
- Bytes returned.
- Merge/sort overhead.
- p99 for small vs. large tenants.

Never infer from a query “using an index” that it touches only one shard.

## 19. DynamoDB Example: Partition Key and Sort Key

In DynamoDB, the table's **partition key** is central to distribution/routing; when a table uses a composite primary key, the **sort key** organizes/orders items sharing the same partition-key value per the service model.

Example **EventsByDevice** table:

~~~~text
PK = DEVICE#D-42#DAY#2026-11-14
SK = TIME#2026-11-14T09:30:00Z#EVENT#E-901
~~~~

Querying one day for a device uses the exact PK and an appropriate sort-key condition.

### 19.1. An Extremely Hot Partition Key

If:

~~~~text
PK = TENANT#T-LARGE
~~~~

and that tenant drives tens of thousands of writes/s on the same logical key, evaluate hot-key behavior, service-managed internal partitions, adaptive capacity, and **real workload limits**; do not assume adding provisioned capacity lets any hot key scale infinitely.

A salted design:

~~~~text
PK = TENANT#T-LARGE#BUCKET#07
SK = ORDER#O-901
~~~~

Tenant-wide queries require fanning out across buckets unless another index/projection exists.

### 19.2. The Sort Key Does Not Distribute Partition-Key Traffic

If all items share the same PK and SK increases with timestamp, **SK suits range queries within that key**, but do not assume SK creates multiple new logical partition keys. This is a common confusion when comparing with MongoDB ranged compound shard keys.

### 19.3. GSIs Are Separate Access Paths with Their Own Freshness

A **Global Secondary Index** has its own partition/sort key serving a different pattern, updated asynchronously per DynamoDB's contract.

Example:
- Source table keyed by `PK = ORDER#orderId`.
- GSI keyed by `GSI_PK = TENANT#tenantId`, `GSI_SK = CREATED#timestamp`.

You can query a tenant's orders via the GSI, but:
- The GSI can lag.
- The GSI can have its own hot keys.
- The GSI adds storage/write cost.
- Never use a stale GSI to reserve inventory or confirm commits.

**Index keys also need cardinality and skew analysis**, not just the base shard key.

## 20. Cassandra Example: Partition Key and Clustering Columns

In Cassandra, the **partition key** determines token hashing and partition placement; **clustering columns** determine row layout/sorting inside a partition per the schema.

Example:

~~~~sql
CREATE TABLE events_by_device_day (
    device_id text,
    day_bucket date,
    event_time timestamp,
    event_id timeuuid,
    temperature double,
    PRIMARY KEY (
        (device_id, day_bucket),
        event_time,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC,
    event_id DESC
);
~~~~

Here:
- **Partition key:** `(device_id, day_bucket)`.
- **Clustering columns:** `event_time`, `event_id`.
- Queries by device/day pinpoint a partition and read records in time order.
- `event_time` alone is insufficient to route to partitions holding all devices.

### 20.1. What Does an Oversized Partition Cause?

When one device accumulates years of data in one partition:
- SSTable/row indexes/tombstones can make scans heavy.
- Reads and writes to that partition concentrate too heavily.
- Compaction/repair/TTL become resource-intensive.
- Full-history queries drag out.

Daily/hourly time bucketing bounds partition size, though you must check **partition size, read patterns, and late events**.

### 20.2. Clustering Keys Do Not Fix a Hot Partition

If one device emits 50,000 events/s all sharing `(device_id, day_bucket)`, making `event_time` a clustering column does not split the load across partitions. You may need to add **`bucket_id` to the partition key** or alter ingestion architecture.

~~~~sql
-- Alternative model; weigh query fan-out:
PRIMARY KEY (
    (device_id, day_bucket, bucket_id),
    event_time,
    event_id
)
~~~~

Fetching all events for a day requires querying multiple buckets and merging results. `bucket_id` must derive stably from `eventId`/routing, not be re-randomized on retries.

### 20.3. Do Not Use `ALLOW FILTERING` to Patch a Bad Shard Key

If an access pattern routinely queries without the partition key, scanning vast data via **`ALLOW FILTERING`** or unmeasured scans can violate production SLOs. Model tables/queries for the pattern or use secondary indexes suited to version capabilities and workload.

**CQL data modeling is query-first**; never treat all SQL-style filters as equal in cost.

## 21. HBase Example: Row Keys, Region Splits, and Hotspots

In HBase, the **row key** is lexicographically sorted and governs region boundaries/table scans. If row keys increase monotonically:

~~~~text
20261114090000#event-1
20261114090001#event-2
20261114090002#event-3
~~~~

New writes concentrate on the **trailing region** due to key contiguity.

Techniques to consider:
- Hash/salt prefixes to disperse writes.
- Reversed timestamps or component reordering for specific query orders.
- Planned region pre-splitting.
- Compound row keys containing tenant/device/time buckets.
- Scan and fan-out design when adding salts.

### 21.1. Salting Helps Writes but Complicates Range Scans

If the row key is:

~~~~text
<bucket>#<deviceId>#<timestamp>#<eventId>
~~~~

then scanning all events of a device over time may require reading multiple buckets, unless a rule ties `bucket` to `device`/`event`.

**Optimizing write distribution must include a read-back plan**, not just write-throughput benchmarks.

### 21.2. Region Splitting Is Not an Infinite Cure for One Hot Key

The system can auto-split regions when reaching size thresholds, yet concentrated writes to **a single row key** or narrow key band still require application-level design. Never assume auto-splitting always fixes hot rows.

## 22. Redis Cluster Example: Hash Slots and Hash Tags

Redis Cluster divides keys across **hash slots** and assigns slots to nodes; colocating related keys in the same slot can matter for multi-key operations.

Example:

~~~~text
order:{T-42}:O-901
inventory:{T-42}:SKU-9
operation:{T-42}:OP-101
~~~~

The **`{...}`** substring acts as a hash tag in Redis Cluster slot calculation, mapping keys with the same tag to the **same slot** per Redis Cluster rules.

### 22.1. Colocation Has a Price

If every key for tenant `T-LARGE` shares `{T-LARGE}`, they pile into one slot, causing a **slot hotspot**. That aids multi-key operations needing a single slot, yet prevents spreading a large tenant.

Another option is tagging by bucket:

~~~~text
order:{T-LARGE#07}:O-901
inventory:{T-LARGE#07}:SKU-9
~~~~

Now keys in different buckets no longer share a slot; multi-key transactions/scripts face cross-slot constraints. Choose based on **which invariant must share an execution boundary**.

### 22.2. Redis Cluster Keys Do Not Equal General NoSQL Sharding Transactions

An atomic command/script on one slot/node does not protect:
- Inventory in another slot.
- A MongoDB Order source.
- A payment provider.
- A search index.
- Replica failover durability in all scenarios.

**Never use hash tags to imply cross-service ACID transactions.**

## 23. OpenSearch/Elasticsearch Example: Routing and Shard Fan-Out

In search engines, primary shards and routing decide which shard stores a document. Default routing often uses document ID; some systems support **custom routing** by tenant or another attribute.

If every document of tenant `T-42` carries `routing=T-42`, queries with matching routing can hit only the routed shard, cutting fan-out.

However:
- Oversized tenants can create shard hotspots.
- Global queries without routing still hit many shards.
- A document needs consistent routing across index, update, and delete.
- Search indexes have refresh/query-visibility lag.
- Shard sizing and replica count affect heap, CPU, merges, and p99.

### 23.1. Good Routing Cannot Cure a Bad Query Plan

A query hitting the right shard that still scans millions of documents remains slow. Combine:
- Mapping/index design.
- Filter selectivity.
- Search sorting/aggregations.
- Shard sizing and caching.
- Query routing and fan-out.
- Freshness SLOs.

Do not treat shards touched as the sole performance metric.

## 24. Data Locality and Geographic Shard Placement

A candidate key might include `region`:

~~~~text
region = VN | EU | US
tenantId = ...
~~~~

However, **`region` alone has low cardinality** and is unsuitable as a distribution key across hundreds of shards if treated as an unsplittable key unit.

A layered model might have:
- `region` governing **placement policy** or namespace.
- `tenantId`/`bucketId` governing logical partitions within the region.
- Replica groups spanning required availability zones.
- Read replicas or caches serving near users.
- Cross-region replication per durability/freshness contracts.

### 24.1. Geo-Routing Does Not Automatically Satisfy Data Residency Laws

If a requirement forbids a tenant's PII from leaving VN, verify:
- Primary shard placement.
- Replicas.
- Backups/snapshots.
- Logs, metrics, and CDC.
- Search/read models.
- Support exports.
- Disaster recovery targets.

A shard key `region=VN` does not prevent the system from shipping replicas or backups to the EU.

### 24.2. User Location Can Differ from Data Home Region

A user traveling from VN to the EU:
- Tenant data stays anchored in VN per policy.
- EU can read local eventual caches/projections if permitted.
- Checkout or sensitive updates may need to round-trip to the VN authority.
- Session consistency/read-your-writes needs appropriate context.

**Choosing a shard key by current client location** can trigger needless migrations and break stable identity; distinguish user location from **home region/data ownership**.

## 25. Capacity Calculations for Candidate Keys

An assumed IoT system:
- 12 million events/day.
- ~1 KiB payload per event before indexing/compression.
- 30-day hot retention.
- Replication factor = 3.
- 24 logical shards.

### 25.1. Daily Logical Payload

\[
12,000,000\times1,024
=12,288,000,000\text{ bytes}
\]

In GiB:

\[
\frac{12,288,000,000}{1024^3}\approx11.44\text{ GiB/day}
\]

### 25.2. 30 Days and Replication

\[
11.44\times30\approx343.32\text{ GiB logical}
\]

\[
343.32\times3\approx1,029.97\text{ GiB}
\]

That is roughly **1.01 TiB replicated payload**, before compression, indexes, WAL, compaction temp space, snapshots, tombstones, and placement skew.

### 25.3. Average per Shard

If the 24 logical shards are perfectly balanced:

\[
343.32/24\approx14.31\text{ GiB logical/shard}
\]

Yet if the hottest shard holds **22% of bytes**:

\[
343.32\times0.22\approx75.53\text{ GiB}
\]

One shard can be **5.28×** larger than the average even while the cluster overall still has headroom.

### 25.4. Storage Skew and Traffic Skew Differ

A shard with 75 GiB of cold history might not hurt p99, whereas a 10 GiB shard with a key updated 50,000 times/s can become the bottleneck.

Sizing must track at least:
- Bytes per shard/partition.
- Read QPS/CPU/IO per shard.
- Write QPS/IO per shard.
- Index/compaction amplification.
- Max/hot percentiles, not just averages.
- Replica placement and node headroom.
- Burst and recovery traffic.

## 26. A Candidate-Key Scoring Matrix

Suppose three candidates for Bookings:
- **A:** `hash(bookingId)`.
- **B:** `tenantId`.
- **C:** `(tenantId, monthBucket, hashBucket)`.

Illustrative **hypothetical** scoring on a 1–5 scale (higher is better for the stated goal):

| Criterion | Weight | A | B | C |
| --- | ---: | ---: | ---: | ---: |
| Point lookup `bookingId` | 25% | 5 | 3 | 4 |
| Tenant/time booking list | 20% | 1 | 5 | 4 |
| Balancing large-tenant writes | 25% | 5 | 1 | 4 |
| Routing/migration simplicity | 10% | 4 | 5 | 2 |
| Bounding partition size | 10% | 5 | 1 | 4 |
| Workflow colocation | 10% | 2 | 4 | 3 |

Total score:

\[
Score(candidate)=\sum_i weight_i\times score_i
\]

For A:

\[
0.25(5)+0.20(1)+0.25(5)+0.10(4)+0.10(5)+0.10(2)=3.80
\]

For B:

\[
0.25(3)+0.20(5)+0.25(1)+0.10(5)+0.10(1)+0.10(4)=3.00
\]

For C:

\[
0.25(4)+0.20(4)+0.25(4)+0.10(2)+0.10(4)+0.10(3)=3.70
\]

These scores are **subjective illustrations**, not product evaluations. A and C are close, so the decision must weigh:
- Actual SLOs.
- Cost of required additional read models.
- Projected skew.
- Migration risk.
- Transaction/uniqueness constraints.
- Benchmarks on the target engine.

**Scoring clarifies trade-offs; it does not replace correctness and capacity testing.**

## 27. Designing a Stable Routing Strategy

When the application computes buckets itself, avoid fragmented logic across services.

A metadata structure:

~~~~json
{
  "routingAlgorithm": "stable-hash-v1",
  "routingVersion": 3,
  "tenantId": "T-42",
  "bucketCount": 16,
  "effectiveFrom": "2026-11-01T00:00:00Z"
}
~~~~

A booking carries:
- `bookingId`.
- `tenantId`.
- `routingVersion`.
- `bucketId` resolved at creation.
- `createdAt`.
- `operationId`.

### 27.1. Java Code Illustrating Deterministic Bucketing

~~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

public final class BucketRouter {
    private BucketRouter() {}

    public static int bucketFor(String immutableId, int bucketCount) {
        if (immutableId == null || immutableId.isBlank()) {
            throw new IllegalArgumentException("immutableId is required");
        }
        if (bucketCount <= 0) {
            throw new IllegalArgumentException("bucketCount must be positive");
        }

        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(immutableId.getBytes(StandardCharsets.UTF_8));
            long first64 = ByteBuffer.wrap(digest).getLong();

            // Unsigned integer modulo, deterministic for the same input.
            return (int) Long.remainderUnsigned(first64, bucketCount);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }
}
~~~~

Usage example:

~~~~java
String bookingId = "O-901";
int bucket = BucketRouter.bucketFor(bookingId, 16);

// Same bookingId and same bucketCount produce the same bucket.
String logicalPartition = "TENANT#T-42#BUCKET#" + bucket;
~~~~

This is an **educational helper**, not the shard-placement algorithm used by MongoDB/DynamoDB/Cassandra/Redis. Never alter encoding, hashing, modulo, or bucket counts for production data without versioned routing and migration.

### 27.2. Stable Routing Also Needs Stable Inputs

If a client retrying a booking creation generates a **new `bookingId`**, even a deterministic hash can pick a different bucket. Therefore:
- Choose `operationId` before sending.
- Keep logical booking identity stable across retries.
- Write the operation ledger/unique guard at the right scope.
- Never include a fresh timestamp per attempt in the routing key if representing the same intent.
- Never rely on random salts that change across retries.

### 27.3. A Router Must Know Older Data Versions

If the system migrates from 16 to 32 buckets:
- Data created pre-cutover uses the old mapping.
- Data created post-cutover uses the new mapping.
- Reads by `bookingId` need `routingVersion` or metadata lookup.
- Tenant-wide queries must read buckets across active versions.
- Migration can move data incrementally and mark completion.

**Changing router config without being able to look up older records is a routing bug**, not merely a performance dip.

## 28. Resharding: Why Is a Wrong Key Expensive to Fix?

**Resharding** can mean:
- Increasing node/physical partition counts while keeping the same logical key.
- Moving chunks/ranges between nodes.
- Changing a collection/table's shard key.
- Splitting a large tenant into multiple buckets.
- Moving a tenant's data to another region.
- Extracting a new read model to cut fan-out.

Not every operation has the same difficulty.

### 28.1. Steps Often Needed When Changing a Shard Key

1. Design the new key/routing.
2. Create required indexes/schemas.
3. Move or copy data from the old mapping.
4. Capture new writes occurring during copy.
5. Replay CDC/outbox in order/by version.
6. Verify row counts, checksums, and business invariants.
7. Cut over read/write routing.
8. Maintain rollback or dual-read strategies.
9. Retain old mappings long enough for retries/late messages.
10. Reclaim old data per retention/backup procedures.

### 28.2. Dual-Writing Can Cause Inconsistency

A naive plan:

~~~~text
Write old shard
Write new shard
Return success
~~~~

If old succeeds and new times out, data diverges. If a retry uses a new `operationId`, duplicates can occur.

You need a more reliable migration mechanism:
- A single authoritative source in each phase.
- Snapshot + CDC or transactions/outbox per engine capabilities.
- Versioned applies and idempotency.
- Verification/reconciliation.
- Fencing against old writers after cutover.

### 28.3. Online Resharding Also Has a Cost

Even when a product supports online resharding, budget for:
- Network copy/egress.
- CPU and disk I/O.
- Index maintenance/compaction.
- Slower queries and elevated p99.
- Temporary storage headroom.
- Contention with transactions/DDL.
- Failover/rollback behavior.

Never treat “the engine auto-rebalances” as an excuse to ignore growth and hot keys.

### 28.4. A Logical Hot Key May Not Be Fixable by Rebalancing

If a single `userId` sees 80,000 writes/s and every update must hit **one atomic record**, moving that record to a beefier node just relocates the hotspot. Consider:
- Can semantics decompose into an append-only event log/partitions?
- Can updates batch? Under what data-loss tolerance?
- Can sharded counters and merging work if eventual consistency fits?
- Can escrow/bounded counters allocate quota?
- Can contention drop by revising invariants/APIs?

**Adding nodes solves distribution across keys, not contention inside a single key.**

## 29. Hot Shards and Hot Keys: Triage Runbook

A dashboard alerts:
- Write p99 climbs.
- Node A CPU at 95%.
- Nodes B, C, D below 40%.
- Cluster storage only 55%.

Do not rush to scale cluster size or reshard.

### Step 1 — Identify What Is Hot

- CPU, disk IOPS, WAL/fsync, network, or memory?
- Read or write path?
- Is compaction, repair, migration, or snapshot running?
- Just one API or specific tenant?
- Is per-key request rate concentrated?

### Step 2 — Identify the Hotspot Level

- One row/document?
- One logical partition key?
- One physical partition/chunk/tablet?
- One node hosting multiple hot shards?
- One region due to traffic routing?
- One coordinator due to scatter-gather?

### Step 3 — Inspect Query Routing

- Which queries lack the shard key?
- Fan-out count p50/p95/p99?
- Local index selectivity?
- Per-shard documents examined/bytes scanned?
- Coordinator merge/sort cost?
- Is there a giant tenant or dense time bucket?

### Step 4 — Pick the Right Fix

| Cause | Possible Mitigation to Consider |
| --- | --- |
| One physical shard hosts multiple hot keys | Rebalance/split/migrate per engine |
| One logical tenant key is too hot | Tenant bucketing/salting, query projections |
| Current time range is a tail hotspot | Hash prefix or time+bucket; weigh range-read cost |
| Status query lacks routing | Read projection/index by status/tenant |
| One counter row is ultra hot | Batch/sharded counter if semantics allow; stricter guards otherwise |
| One node lags from compaction | Tune maintenance/capacity before changing shard key |
| Too many cross-shard transactions | Adjust aggregate boundaries or controlled batching |
| Search shard is oversized | Review shard sizing/index/query design, replicas/routing |

### Step 5 — Set Success Criteria

Do not just ask “Did CPU drop?”. Require:
- Hot shard QPS/CPU/I/O dropped.
- Critical API p99 meets SLO.
- Fan-out and bytes scanned within budget.
- Zero lost/duplicated records across migration.
- Business invariants hold.
- Headroom for 2–3× peaks and recovery.
- Data distribution remains stable over 6–12 months of growth.

## 30. Benchmarking Shard Keys on Realistic Data Distributions

Testing shard keys on completely uniform sample data breeds false confidence. Simulate:
- Many small tenants and a few massive ones.
- Zipfian popularity across products/users.
- Time-based bursts and peak hours.
- Monotonically increasing writes by timestamp/ID.
- Per-tenant and cross-tenant queries.
- Random + sequential point lookups.
- 1-day, 7-day, and 30-day range queries.
- Late arrivals, updates, and deletes.
- Transactions and `operationId` retries.
- Failover, rebalancing, and index lag.

### 30.1. Benchmark Matrix

| Scenario | Candidate Key | What to Record |
| --- | --- | --- |
| Uniform IDs | `hash(bookingId)` | Shard balance, point reads |
| Zipfian tenant | `tenantId` | Hot tenant/write p99 |
| Tenant + hash buckets | `(tenantId, bucketId)` | Tenant-list fan-out, write distribution |
| Sequential IDs | `range(createdAt)` | Tail hotspot, chunk splits |
| IoT devices | `(deviceId, dayBucket)` | Partition size, latest-events reads |
| Hot IoT device | `(deviceId, dayBucket, hashBucket)` | Write balance, merging latest |
| Room slot | `(tenantId, roomId, day)` | Conditional-reserve contention |
| Global status query | Source key vs. projection | Scatter count and index lag |
| Growing cluster | `8 → 16 → 32` shards | Remap/migration/rebalance cost |
| Region failure | Geo-aware placement | RPO/RTO and routing |
| Retry after timeout | Stable vs. changed bucket | Duplicate-operation risk |
| Data skew drift | Shifting tenant popularity | Max/avg load over time |

### 30.2. Minimum Metrics

**Query routing:**
- Number of shards contacted per request.
- Fraction targeted vs. scatter-gather.
- Coordinator merge/sort CPU.
- Network bytes across shards.
- p50/p95/p99 latency per endpoint/query shape.

**Data and load distribution:**
- Rows/bytes per logical key/physical shard/node.
- Reads/writes per key/shard.
- p95/p99/max key size.
- Top-N key QPS and skew ratio.
- Per-shard disk, CPU, cache, I/O queue, and compaction backlog.

**Correctness and operational behavior:**
- Duplicate/missing records across reshards.
- Unique constraint/invariant violations.
- Cross-shard transaction aborts/latency.
- Retry/timeout/`UNKNOWN` operation counts.
- Replica lag/failover time.
- Read-model freshness.
- Migration duration and extra network/storage footprint.

### 30.3. Illustrative Experiment Spec

~~~~yaml
experiment: shard-key-selection-access-patterns
dataset:
  tenants: 80000
  users: 10000000
  bookings: 120000000
  largeTenantWriteSharePercent: 35
  zipfianPopularity: true
  hotRetentionDays: 90
workload:
  offeredReadsPerSecond: 40000
  offeredWritesPerSecond: 15000
  peakMultiplier: 3
  operations:
    - get_booking_by_tenant_and_id
    - list_user_bookings_last_30_days
    - list_room_bookings_by_day
    - create_booking_conditional_slot
    - list_pending_by_tenant
    - global_audit_batch
candidates:
  - hash_booking_id
  - tenant_id
  - tenant_month_hash_bucket
  - room_day_bucket_with_user_projection
faults:
  - leader_failover
  - hot_tenant_burst
  - slow_shard
  - reshard_during_ingest
  - lost_commit_ack
measure:
  - per_query_shard_fanout
  - per_shard_rows_bytes_qps
  - max_to_avg_load_ratio
  - latency_p50_p95_p99
  - scanned_bytes_and_documents
  - cross_shard_transaction_cost
  - index_projection_lag
  - migration_duration_and_headroom
  - correctness_and_duplicate_operation_count
~~~~

This is a **benchmark specification template**, not a direct config for MongoDB/Cassandra/DynamoDB. Variable names and numbers must be implemented in a load generator and adapted to the engine.

### 30.4. Hypothetical Results

| Candidate | Write p99 | Read Latest User p99 | Shards per User Query | Hot Shard / Avg Load | Notes |
| --- | ---: | ---: | ---: | ---: | --- |
| `hash(bookingId)` | 80 ms | 420 ms | 32 | 1.3× | Even writes, history fans out |
| `tenantId` | 380 ms | 70 ms | 1 | 8.0× | Mega-tenant causes hotspot |
| `tenantId + 16 buckets` | 115 ms | 140 ms | 16 | 1.7× | Must merge across buckets |
| `tenantId + 4 buckets` | 190 ms | 100 ms | 4 | 3.2× | Less fan-out, worse load balance |
| `room-day + projection by user` | 130 ms | 95 ms | 1–2 on projection | 1.8× | Index/read-model lag exists |

**Numbers are entirely hypothetical.** Explicitly record whether read p99 is from the source or projection, projection freshness, and SLO violation rate. Never decide from a single column.

## 31. Verifying Shard Keys Under Network Faults and Topology Changes

Shard routing can be impacted by:
- Slow cluster topology updates.
- Node relocation/failover.
- Stale metadata caches on routers.
- Request timeouts during chunk/tablet moves.
- Concurrent writes at cutover.
- Retries using a different routing algorithm version.
- Replicas that have not yet applied recent updates.

### 31.1. Topology Changes Must Not Lose Logical Identity

If Shard A transfers ownership of range K to Shard B:
- Clients may send requests to A using stale metadata.
- A/the router must redirect/retry per protocol, never silently create conflicting data.
- Committed writes with lost ACKs must be resolved via `operationId`.
- Never return two different business versions for the same key after cutover.

### 31.2. A Successful Reroute Does Not Prove Idempotency

Suppose an **`increment +1`** command goes to the old shard, commits, and its ACK is lost; the router retries on the new shard. Without operation identity/dedup, `+1` can apply twice.

**Shard routing correctness and operation idempotency must be verified independently.**

### 31.3. Rollback/Cutover Testing

A test should:
1. Seed data with `operationId`/version.
2. Run concurrent inserts, updates, and deletes.
3. Initiate shard/range migration.
4. Have clients use both old and new routing metadata.
5. Drop ACKs on some committed writes.
6. Fail over the node holding the range.
7. Verify counts, checksums, operation ledgers, and invariants.
8. Confirm stale routers redirect safely.
9. Measure p99, error rate, backlog, and cutover time.

Never run destructive fault injection on production without proper planning and authorization.

## 32. Common Shard-Key Design Traps

1. **“Picking the most unique column is enough.”** Ignores query routing, locality, and hotspots.
2. **“High cardinality means uniform load.”** One key can drive 40% of traffic.
3. **“Even data size means even CPU.”** A small yet super-hot key still bottlenecks.
4. **“Use ascending timestamps to spread writes.”** Range sharding piles onto the tail.
5. **“Hash timestamps and range scans stay the same.”** Hashing destroys range locality.
6. **“Hashing `tenantId` splits a huge tenant.”** One `tenantId` still hashes to one key.
7. **“Sort keys automatically split logical partitions.”** False in many partition+sort models.
8. **“Adding 32 shards fixes any hot key.”** Not if one key's load cannot be split.
9. **“Use `status=PENDING` as shard key for fast queries.”** Low cardinality, mutable, and write-concentrated.
10. **“Any indexed query hits just one shard.”** Routing and local indexes differ.
11. **“Missing shard key guarantees a full table scan.”** Global indexes/read models may exist; check the query plan.
12. **“`tenantId` is only for security.”** It can also be a routing dimension, though not a substitute for authorization.
13. **“Same shard automatically gives transactions.”** Atomicity depends on engine/API.
14. **“Different shards can never share a transaction.”** Some engines offer distributed transactions with overhead.
15. **“Only 1% of queries are global, so ignore them.”** Rare queries can still scan GiBs each.
16. **“A salted key speeds up reads.”** It can increase fan-out.
17. **“Randomizing the bucket per retry is safe.”** Can create duplicate business effects.
18. **“Changing modulo 16→32 is a simple config change.”** Older mappings need versioning/migration.
19. **“Global uniqueness solves itself when hashing IDs.”** Unique constraints have their own scope.
20. **“Mutable shard keys have zero cost.”** May force record moves or hit limits.
21. **“Putting `region` in the key guarantees residency.”** Replicas, logs, and backups must also be governed.
22. **“A read projection can decide final stock.”** Projections can be stale.
23. **“Auto-rebalancing handles every moving hotspot.”** Check split granularity and speed.
24. **“Cassandra clustering columns spread data to other nodes.”** Only the partition key sets tokens/placement.
25. **“Ascending timestamp HBase rowkeys balance writes.”** Usually creates tail hotspots.
26. **“Tenant Redis hash tags both colocate and scale infinitely.”** One hash slot has finite capacity.
27. **“MongoDB hashed keys target 1 shard for time-range queries.”** Not guaranteed.
28. **“GSIs cannot have hotspots because they are not the source table.”** GSIs have their own keys and load.
29. **“Measuring average shard QPS is enough.”** Track max/p99 and top-N keys.
30. **“High p99 means immediately change the shard key.”** Could be compaction, disk, or query plans.
31. **“Online resharding needs no testing.”** Migrations still affect correctness and cost.
32. **“Testing uniform random IDs is enough.”** Production sees Zipfian skew and bursts.
33. **“16-shard fan-out is always slower than a point lookup.”** Depends on query/index/cache; benchmark it.
34. **“Routing info can live only in RAM.”** Restarts/cutovers can lose mappings.
35. **“Shard keys are independent of replication.”** Placement, quorums, and failure domains impact latency and availability.
36. **“One shard key serves all access patterns.”** Many systems need separate read models/indexes.

## 33. Hands-On Exercise: Selecting a Shard Key for a Booking System

A booking system uses Java 21 and NoSQL with these assumptions:

- **80,000 tenants**.
- **120 million bookings** stored.
- **40,000 reads/s**, **15,000 writes/s** normal; peak is **3×**.
- Largest tenant accounts for **35% of writes**.
- 60% of queries filter by **`tenantId + bookingId` or `tenantId + userId`**.
- 20% of queries filter by **`tenantId + roomId + date range`**.
- 10% admin queries filter by **`tenantId + status`**.
- 10% analytics/batch queries scan system-wide.
- A room slot may have at most one active booking.
- Retries after write timeouts must never create duplicate bookings.
- 32 logical shards, multiple replicas per system policy.
- Listing p99 under **200 ms**, checkout p99 under **250 ms**.
- Analytics paths can take minutes; search/read models have separate freshness SLOs.

### Part A — Build the Access-Pattern Matrix

Tabulate:
- Operation.
- Predicate/filter.
- Sort/range.
- Peak QPS.
- Records returned.
- SLO.
- Atomicity/invariant.
- Candidate routing key.

Distinguish **exploratory read paths** from **write paths enforcing slot reservations**.

### Part B — Three Candidate Keys

Analyze:
1. Hash by `bookingId`.
2. `tenantId` alone.
3. `(tenantId, monthBucket, hashBucket)`.

For each candidate, state impact on:
- Point lookup.
- List by user.
- List by room/day.
- Tenant-wide admin query.
- Storage/write skew.
- Transaction locality.
- Resharding complexity.

Never conclude based on cardinality alone.

### Part C — Calculate the Hot Tenant

Peak write traffic:

\[
15,000\times3=45,000\text{ writes/s}
\]

The large tenant takes 35% of peak (assuming constant ratio):

\[
45,000\times0.35=15,750\text{ writes/s}
\]

If one logical partition has an assumed sustainable ceiling of **2,500 writes/s** in benchmarks, can bare `tenantId` handle it? How many buckets are needed at minimum assuming perfect distribution and excluding overhead/headroom?

**Hint:** `15,750 / 2,500 = 6.3`; theoretically at least **7 buckets**, though production would pick more for headroom and skew tolerance.

### Part D — Bucket Fan-Out

If a tenant uses 16 buckets, querying the 20 newest bookings requires:
- Querying how many buckets?
- Fetching how many candidates from each bucket to merge?
- Sorting by `(createdAt, bookingId)` how?
- Can pagination miss/duplicate items under heavy writes?
- What read projection by user/room would work better?

Do not blindly conclude every bucket must return 20 records in every query plan; describe top-k/cursor strategies and testing.

### Part E — Source and Projections

Design tables/collections for:
- **Booking authority**.
- **RoomSlot guard**.
- **BookingsByUser**.
- **BookingsByRoom**.
- **PendingByTenant**.
- **OperationResult** and outbox.

State the exact transaction/conditional-write boundary protecting the slot, which parts are eventual, and how to avoid confirming bookings from stale projections.

### Part F — Java Deterministic Routing

Use the Java helper to bucket by **stable `bookingId`** with versioned bucket counts. Describe what happens when:
- A client retries with the same `operationId`.
- Routing version changes `16 → 32`.
- A client on an older instance sends with the old mapping.
- A booking must be looked up without knowing `tenantId`.
- A tenant-wide admin query must span multiple buckets.

### Part G — Multi-Region and Residency

Tenant `T-42` has home region `VN`, while the user is in `EU`. Propose:
- Where does the authority live?
- Can local caches/projections be read?
- How does checkout wait on or route back to the home region?
- Which policies must replication, backups, and logs obey?
- If the `EU↔VN` link drops, what must the UI report so bookings are not falsely confirmed?

### Part H — Benchmarks and Fault Injection

Design tests for:
1. Uniform booking IDs.
2. One tenant driving 35% of writes.
3. One user driving 20% of reads.
4. 30-day history queries.
5. Concurrent room/day conflicts.
6. Failover right during booking creation.
7. Lost ACK after commit followed by retry.
8. Resharding `16 → 32` buckets.
9. Search indexer paused for 10 minutes.
10. HBase-style sequential timestamp hotspot or equivalent range-sharding NoSQL case.

For each test, record **p99, max/avg shard load, fan-out count, bytes scanned, timeouts, duplicate/missing records, invariant violations, and migration cost**.

### Part I — Design Critique

A colleague proposes:

> “Use `tenantId` as the shard key because every query has a tenant. If a tenant gets too big, just add nodes. Ignore indexes because NoSQL distributes automatically. For reports, scanning 32 shards is negligible.”

Point out why:
- `tenantId` has high cardinality yet skewed load across tenants.
- Adding nodes does not split a single logical hot key unless the engine supports it.
- Status/user/room queries have different access patterns.
- Scatter-gather incurs network/merge/tail-latency costs.
- Bucketing improves distribution at the expense of fan-out.
- Read projections help yet introduce lag and operational cost.
- Engine-specific routing, indexes, and benchmarks must be verified.

### Suggested Solution Direction

A fitting architecture can use **`slotKey`** as the authority for single-reservation correctness, **`operationId`** to prevent duplicates, and **read projections** by user/room/status to optimize specialized queries. When a large tenant causes a hotspot, add bucketing on a stable identifier alongside a routing version; accept controlled fan-out or use projections to cut read costs. For IoT/time-series, time bucketing caps partition size yet requires salting/bucketing if the active window is super hot. Never overlook **quorums, region placement, migration, and query visibility** when choosing a key.

## 34. Pre-Production Shard-Key Decision Checklist

1. **Do you have an actual and forecasted access-pattern matrix?**
2. **Which queries must target very few shards?**
3. **Have you measured per-key QPS/bytes/latency?**
4. **How much peak load do top tenants/users/devices generate?**
5. **Is cardinality sufficient and distribution truly uniform?**
6. **Does the key increase monotonically and risk tail hotspots?**
7. **What are the exact hash/range/compound routing rules of the engine?**
8. **Do hashes/salts break required sorts or range queries?**
9. **Can one logical key be split across multiple physical partitions?**
10. **Does a hot key need an extra `bucketId`?**
11. **Is `bucketId` deterministic and stable across retries?**
12. **Are bucket counts and routing metadata versioned?**
13. **Which invariants require colocation or transactions?**
14. **Are uniqueness constraints global, tenant-local, or per-shard?**
15. **Is the idempotency ledger routed deterministically?**
16. **Can the shard key mutate over a record's lifecycle?**
17. **Which indexes/read models support queries missing the routing field?**
18. **Do read projections have freshness SLOs and reconciliation?**
19. **Do cross-shard queries have clear p99/CPU/network budgets?**
20. **Have you tested with skew, bursts, and hot current time buckets?**
21. **Is there headroom for compaction, repair, rebalancing, and recovery?**
22. **Do replica placements satisfy failure domains and residency?**
23. **Have you tested lost ACKs, failovers, and duplicate operations during resharding?**
24. **Does increasing shard count push fan-out costs past SLOs?**
25. **Are migration, cutover, rollback, and auditing paths established?**

**Conclusion:** Choosing a shard key in NoSQL is not “pick the most unique column” or “hash everything evenly”; it is **constrained optimization across access patterns, storage distribution, load distribution, locality, atomicity boundaries, and operational cost**. A good key routes critical queries **to the right scope**, prevents a handful of tenants/keys/time ranges from dragging the cluster into a hotspot, and keeps **idempotency, transactions, failover, and migration** clear. When access patterns conflict, separate the **source of truth** from **read projections/indexes** with transparent freshness contracts. Evaluate on **real skewed data and peak-hour load**, track **max shard load, fan-out, bytes scanned, p99, and correctness**, and choose keys by evidence rather than field names.
