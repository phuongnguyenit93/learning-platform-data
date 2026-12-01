# Measuring Shards Touched and Proving Key Selection

In a sharded NoSQL system, the same query may execute on **one shard** or run across **multiple shards** and merge results. This affects how many nodes do work, network traffic, CPU, memory spent merging, and tail latency.

For instance, consider an Order system with 16 shards: looking up by `orderId` may route directly if the shard key matches. Filtering `status="PENDING"` across all tenants, however, can hit all 16 shards. Even when every shard has a `status` index, the router still cannot tell which shards contain matches.

These are two distinct problems:

- **Shard routing:** can the router pinpoint which shards hold the requested data?
- **Local execution:** once at a shard, does the query use an index efficiently?

This lesson belongs to the **Sharding and Routing** chapter of **Database No SQL**. We will measure shards touched per query shape, analyze workloads, compare shard keys, verify with MongoDB `explain`, and extend the reasoning to DynamoDB, Cassandra, and search indexes. The goal is not finding one universal formula, but knowing how to **produce quantitative evidence defending your key choice**.

> A good shard key must route critical queries to reasonably few shards, distribute data and traffic evenly enough, and uphold business constraints and operational goals.

## 1. How Do Shards, Replicas, Chunks, and Partitions Differ?

In a MongoDB sharded cluster:

- A **Shard** holds a subset of a collection's data; each shard is typically a replica set.
- A **Replica** is one copy of data within that shard.
- A **Chunk/range** is a span of shard-key values placed on a shard.
- A **Router (`mongos`)** routes requests using shard keys and placement metadata.
- A **Node** is a process or machine participating in the cluster.

Example:

~~~text
Cluster: 4 shards
  Shard A: replicas A1, A2, A3
  Shard B: replicas B1, B2, B3
  Shard C: replicas C1, C2, C3
  Shard D: replicas D1, D2, D3
~~~

If a query routes to Shard B and one replica member serves it, that counts as **touching one shard**, not three. If one shard holds 200 chunks, a query touching that shard still counts as one shard at the router layer.

In Cassandra or DynamoDB, the term `partition` carries different semantics: logical partition keys and physical storage partitions do not map 1:1 to a MongoDB shard. Whenever reporting “shards touched”, state **which exact unit is being counted**.

## 2. Why Can Routers Skip Shards?

Sharding divides datasets by key. Routers need **predicates on that key** to narrow down shards that could hold matching records.

~~~mermaid
flowchart TD
    API["Order API"] --> Router["Router"]
    Router -->|"Full routing key present"| S1["Shard A"]
    Router -->|"Insufficient info"| S2["Shard B"]
    Router -->|"Insufficient info"| S3["Shard C"]
    Router -->|"Insufficient info"| S4["Shard D"]
~~~

With full shard-key equality, routers can usually target a single shard via metadata, subject to topology and ongoing migrations.

If a query filters solely on non-shard-key fields, routers may have to ask all shards. If a query bounds a range, it can target shards holding chunks intersecting that range.

**Separate** range/chunk routing selectivity from how many index entries or documents get scanned inside each shard.

## 3. Targeted, Multi-Shard, and Scatter-Gather

Three simple execution modes:

| Query Type | Execution Pattern | What to Measure |
|---|---|---|
| Single-shard targeted | Routing proves only one shard can match | One shard executes; local scan/index |
| Multi-shard targeted | A subset of shards holds matching chunks | K shards out of N |
| Scatter-gather | Many or all shards search and merge results | Shard count, bytes, sort/merge cost |

Suppose a collection spans eight shards:

~~~text
Query A: touches shard 2         -> 1/8
Query B: touches shards 2, 5, 7  -> 3/8
Query C: touches all shards      -> 8/8
~~~

There is no rule claiming every multi-shard query is a bug. Global reports legitimately inspect all shards. What you must prevent is **a single-Order lookup broadcasting cluster-wide because the shard key mismatches access paths**.

## 4. Core Metric: Shards Touched

For query `q`, define:

\[
S(q)=|\{\text{shards that actually participate in processing }q\}|
\]

If the collection spans `N_q` eligible shards at that moment, the fan-out ratio is:

\[
F(q)=\frac{S(q)}{N_q}
\]

For `N_q=16`:

- Query touching 1 shard: `F=1/16=6.25%`.
- Query touching 4 shards: `F=4/16=25%`.
- Query touching 16 shards: `F=16/16=100%`.

The denominator should be shards eligible to hold the collection per topology, **not total replica members or physical servers in the cluster**.

Specify which exact count is measured:

- Shards the router plans to contact.
- Shards that actually execute the query.
- Shards returning matching results.
- Replicas involved for consistency/read concern.
- Relevant chunks/ranges touched.

These numbers are not identical.

## 5. Touching One Shard Yet Scanning a Million Documents Still Fails

Suppose a query targets only Shard A, yet lacks a proper index:

~~~text
shardsTouched = 1
documentsExamined = 10,000,000
documentsReturned = 1
~~~

Good routing, terrible local execution.

Conversely:

~~~text
shardsTouched = 16
total documentsExamined = 16
documentsReturned = 1
~~~

Even if 16 shards run fast index probes, total documents scanned looks low while still incurring 16-way network round trips and fan-out work.

Track two axes:

1. **Router efficiency:** were unnecessary shards pruned?
2. **Local plan efficiency:** how much does each shard scan, sort, and merge?

An excellent index **never makes a query targeted** on its own if shard-key predicates are missing.

## 6. Query Shapes: The Key Unit of Analysis

You cannot prove a shard key with one flattering sample query.

Example:

~~~javascript
db.orders.find({ tenantId: "t-001", orderId: "o-100" });
db.orders.find({ tenantId: "t-002", orderId: "o-200" });
~~~

Both share one shape: `GetOrderByTenantAndId`.

Whereas:

~~~javascript
db.orders.find({
  tenantId: "t-001",
  status: "PENDING"
}).sort({ createdAt: -1 }).limit(20);
~~~

is `ListPendingOrdersByTenant`.

A **query shape** captures filters, sorts, projections, limits, aggregations, and access paths. Strip literal values, retain structure, and break down by tenant tier or time window whenever they shift fan-out.

## 7. Building a Realistic Workload Table

Suppose an Order system sees these query shapes:

| ID | Purpose | Read Share | Predicates |
|---|---|---:|---|
| Q1 | Fetch single Order | 60% | `tenantId + orderId` |
| Q2 | View newest Orders | 20% | `tenantId + createdAt range` |
| Q3 | View pending Orders | 10% | `tenantId + status` |
| Q4 | Cross-tenant report | 7% | `status + createdAt range` |
| Q5 | Customer history | 3% | `tenantId + customerId` |

Total weight:

\[
60\%+20\%+10\%+7\%+3\%=100\%
\]

**This is an illustrative workload**, not production telemetry.

Real workload tables should also record:

- Read/write QPS and hourly swings.
- Required p95/p99 latency per shape.
- Returned document counts and payload sizes.
- Share across small, medium, and whale tenants.
- Which API calls each shape and whether the shard key is present.
- Necessary cross-tenant queries.
- Related updates, deletes, upserts, and transactions.
- Sorts, groupings, lookups, and pagination.
- Retention window and data growth rate.

Call frequency matters, yet a rare heavy query can still saturate cluster resources.

## 8. Workload Tables Must Reflect Real API Paths

One endpoint:

~~~http
GET /tenants/t-001/orders/o-100
~~~

supplies both `tenantId` and `orderId`.

Another endpoint:

~~~http
GET /orders/o-100
~~~

supplies only `orderId`. If the shard key requires `tenantId`, the second endpoint lacks routing info upfront.

Options depend on system design:

- Require tenant context from authentication.
- Maintain an `orderId -> tenantId` directory lookup.
- Key directly on `orderId` if that is the dominant access path.
- Accept fan-out and bound its cost.
- Build a dedicated read model for that lookup path.

Never assume every API passes `tenantId` just because the schema has the field. Equally, keeping `tenantId` in the shard key **never replaces authorization**: routing keys must still pass trusted auth checks.

## 9. Candidate Key A: Hash by `orderId`

Suppose a collection shards on a hashed key:

~~~javascript
// Illustrative MongoDB example; ensure matching index and topology.
sh.shardCollection("shop.orders", {
  orderId: "hashed"
});
~~~

For equality lookups on `orderId`, routers compute the hash and hit one matching shard.

Pros:

- Clean targeted point lookups by Order ID.
- Well-distributed Order IDs spread write load evenly.
- Lookups by ID work even without `tenantId`.

Cons:

- Listing a tenant's Orders without `orderId` usually touches many shards.
- Per-tenant summaries turn into cross-shard aggregations.
- Tenant-local transactions and uniqueness rules need review.
- Ranges on raw `orderId` lose order-based pruning because hashing scrambles order.
- APIs still require tenant authorization.

A hashed key can shine on point lookups while struggling on list queries.

## 10. Candidate Key B: Hash by `tenantId`

Candidate:

~~~javascript
sh.shardCollection("shop.orders", {
  tenantId: "hashed"
});
~~~

With a single-field hashed key, every document sharing `tenantId` shares the exact hashed shard-key value, concentrating in one routing span.

Pros:

- Equality predicates on `tenantId` typically target one shard.
- Tenant listings and tenant-local operations stay localized.
- With many comparably sized tenants, hashes spread relatively evenly.

Risks:

- One massive tenant piles huge storage and write load onto a single shard.
- Per-tenant traffic can skew heavily even across millions of tenants.
- Cross-tenant reports still scatter.
- You cannot spread one whale tenant across shards with single-field `tenantId` hashing alone.

**Clean targeting does not prove balanced load.**

## 11. Candidate Key C: `tenant` + Hashed `orderId`

A compound hashed shard key, where version and topology allow, can be shaped as:

~~~javascript
sh.shardCollection("shop.orders", {
  tenantId: 1,
  orderId: "hashed"
});
~~~

Verify index requirements, compound-hashed support, and unique-index rules on your exact MongoDB version.

Pros:

- Equality predicates carrying both `tenantId` and `orderId` target cleanly.
- Different Orders inside one tenant spread across multiple chunks/shards when placement permits.
- Reduces the risk of one whale saturating a single shard.

Trade-offs:

- `tenantId`-only queries can touch **multiple shards** if that tenant spans multiple locations.
- Listing Orders by `createdAt` may require shard merging.
- Unique constraints on other business keys face sharding limits.
- Measure fan-out specifically on whale tenants, not tiny test tenants.

## 12. Candidate Key D: `tenant` + Time

A ranged candidate:

~~~javascript
sh.shardCollection("shop.orders", {
  tenantId: 1,
  createdAt: 1
});
~~~

Query:

~~~javascript
db.orders.find({
  tenantId: "t-001",
  createdAt: {
    $gte: ISODate("2026-11-01T00:00:00Z"),
    $lt: ISODate("2026-12-01T00:00:00Z")
  }
});
~~~

lets routers prune chunks outside the matching tenant/time interval.

However:

- `tenantId`-only queries touch multiple shards if the tenant spans multiple time chunks.
- Point lookups by `tenantId + orderId` lacking `createdAt` may hit multiple shards.
- Monotonically increasing timestamps can create a hot chunk for recent writes.
- Very wide time ranges still touch many shards.
- Local indexes are still required for filters and sorts.

Never assume leading `tenantId` **guarantees** single-shard execution.

## 13. Why Doesn't a Shard-Key Prefix Equal One Shard?

Under `{tenantId:1, createdAt:1}`, one tenant's chunks might span:

~~~text
Shard A: tenant=t-001, year 2024
Shard B: tenant=t-001, year 2025
Shard C: tenant=t-001, year 2026
~~~

Query:

~~~javascript
db.orders.find({
  tenantId: "t-001"
});
~~~

touches A, B, and C without a time-range bound.

Adding a one-month `createdAt` predicate prunes excess chunks.

**Supplying a shard-key prefix helps pruning in some cases, yet actual shards touched depend on chunk bounds and placement.**

## 14. Range vs. Hash

| Dimension | Range Key | Hashed Key |
|---|---|---|
| Full equality | Can target | Can target |
| Range on raw value | Supports range pruning | Does not preserve raw ordering |
| Monotonic values | Risk of trailing hot range | Hashing usually spreads better |
| Time-based queries | Often advantageous | Can scatter |
| Ultra-frequent single value | Concentrates on single key | Still concentrates on identical hash |
| Compound prefix | Depends on chunk bounds | Depends on structure and placement |
| Unique/index semantics | Engine-specific rules | Engine-specific rules with limits |

No option wins universally. Measure against real workloads and value histograms.

## 15. Comparing Candidates Using a Hypothetical Fan-Out Matrix

Assume 16 shards. Purely to illustrate evaluation math, we **assume** shards touched per candidate:

| Shape | Weight | A: hash order | B: hash tenant | C: tenant+hash order | D: tenant+time |
|---|---:|---:|---:|---:|---:|
| Q1 — Get Order | 60% | 1 | 1 | 1 | 2 |
| Q2 — Recent Orders | 20% | 16 | 1 | 4 | 2 |
| Q3 — Pending Orders | 10% | 16 | 1 | 4 | 2 |
| Q4 — Global Report | 7% | 16 | 16 | 16 | 16 |
| Q5 — Customer History | 3% | 16 | 1 | 4 | 2 |

**These values are constructed for calculation practice, not real explain output or benchmarks.** In live systems, cells shift with exact query shapes, tenant sizes, chunk placement, and balancer actions.

The matrix highlights clear trade-offs:

- A excels at Get Order yet suffers on tenant scans.
- B minimizes fan-out for tenant-local queries.
- C keeps tenant-only queries bounded to a subset of shards while keeping Get Order targeted.
- D aids bounded time ranges while making Get Order lacking `createdAt` non-targeted.

## 16. Computing Weighted Average Shards Touched

Let `p_i` be shape `i`'s request weight and `s_i` be shards touched:

\[
\overline S_w=\sum_i p_i s_i
\]

With \(\sum p_i = 1\).

Candidate A:

\[
0.60(1)+0.20(16)+0.10(16)+0.07(16)+0.03(16)=7.00
\]

Candidate B:

\[
0.60(1)+0.20(1)+0.10(1)+0.07(16)+0.03(1)=2.05
\]

Candidate C:

\[
0.60(1)+0.20(4)+0.10(4)+0.07(16)+0.03(4)=3.04
\]

Candidate D:

\[
0.60(2)+0.20(2)+0.10(2)+0.07(16)+0.03(2)=2.98
\]

Optimizing solely for **fan-out under these table assumptions**, B scores lowest.

Yet B can fail badly if one whale generates 70% of writes onto a single shard. Therefore **never finalize a key choice solely from average shards touched**.

## 17. Fan-Out Ratio and Cost-Weighted Fan-Out

Across 16 shards:

\[
\overline F_w=\frac{\overline S_w}{16}
\]

Candidate B achieves `2.05/16 ≈ 12.81%` in this example.

Yet two queries both touching four shards can vary dramatically in cost:

- Query 1: each shard probes one index entry via IXSCAN.
- Query 2: each shard scans 10 million docs, sorts, and ships huge payloads.

Add a cost-weighted metric:

\[
\text{ExpectedCost}=\sum_i p_i \, c_i
\]

where `c_i` represents CPU time, scanned bytes, consumed units, or a well-defined per-shape cost.

Never combine CPU ms and network bytes blindly into one arbitrary score without normalizing and documenting weights.

## 18. Why p95/p99 and Heavy Queries Need Separate Measurement

Suppose 99% of requests hit 1 shard and 1% hit 32 shards:

\[
\overline S=0.99(1)+0.01(32)=1.31
\]

A 1.31 mean looks spotless, yet that 1% hitting 32 shards can still cause:

- Elevated p99 latency.
- Heavy router/merger RAM usage.
- CPU burned on reports across every shard.
- Cache evictions.
- Sudden network spikes.
- Collateral slowdowns for other queries on those shards.

Measure:

- p50/p95/p99 `shardsTouched`.
- Fan-out per query shape.
- Fan-out across small, medium, and whale tenants.
- Local keys/documents examined.
- Per-shard CPU, IOPS, and network usage.
- p95/p99 latencies and timeouts.
- Concurrent scatter-gather query counts.

**A single average cannot replace a full distribution.**

## 19. Indexes Do Not Replace Shard Keys

Suppose the shard key is `tenantId` and every shard carries index:

~~~javascript
db.orders.createIndex({
  status: 1,
  createdAt: -1
});
~~~

Query:

~~~javascript
db.orders.find({
  status: "PENDING"
}).sort({ createdAt: -1 }).limit(20);
~~~

Without `tenantId`, routers still query many shards. The index accelerates local searches **inside each shard**; it does not tell the router which shards hold matches.

Conversely, a targeted single-shard query lacking a local index still degrades into a collection scan.

Evaluations require both halves:

1. **Shard pruning:** how many shards execute the request?
2. **Local plan:** did each shard run IXSCAN or COLLSCAN, and what is the examined/returned ratio?

## 20. Query Patterns That Expand Fan-Out

Audit these structures closely:

- Filters omitting the shard key.
- Filters supplying only a non-selective prefix of a compound key.
- Overly wide range bounds.
- Large `$in` lists of key values.
- `$or` queries with an unconstrained branch.
- Expression/computed filters preventing router key extraction.
- Aggregation `$match` stages placed after stages blocking pushdown.
- `$lookup` joining collections residing on different shards.
- Cluster-wide sorted/limited queries.
- Updates or upserts missing routing predicates.

Example:

~~~javascript
db.orders.find({
  orderId: { $in: ["o-1", "o-2", "o-3"] }
});
~~~

Three IDs might map to one, two, or three shards. **The `$in` array length does not automatically equal shards touched.**

Example:

~~~javascript
db.orders.find({
  $or: [
    { tenantId: "t-001", orderId: "o-1" },
    { status: "PENDING" }
  ]
});
~~~

If one branch lacks shard-key constraints, the planner may hit many shards. Verify via actual `explain` output instead of guessing from the first branch.

## 21. Keep Key Data Types Consistent

Four filters that look superficially similar yet behave completely differently:

~~~javascript
{ tenantId: "42" }
{ tenantId: 42 }
{ tenantId: null }
{ tenantId: { $exists: false } }
~~~

String, numeric, null, and missing values carry distinct BSON semantics in MongoDB.

Inconsistent types can:

- Cause queries to silently miss stored documents.
- Trigger scatter fallbacks when keys are omitted or mismatched.
- Make indexes and routing erratic.
- Threaten tenant isolation.
- Break cardinality assumptions.

Standardize `tenantId`, `orderId`, time-bucket formats, BSON types, and null/missing policies upfront.

## 22. MongoDB `mongos`: Observe Routing at the Right Layer

In a MongoDB sharded cluster, clients query `mongos`, which uses shard-key metadata and chunk maps to select target shards.

~~~text
Application
    |
  mongos
    |
    +-- Shard A (chunks...)
    +-- Shard B (chunks...)
    +-- Shard C (chunks...)
    +-- Shard D (chunks...)
~~~

Running `explain` directly against one member node of a shard reveals only the local execution plan, hiding router-level fan-out. Always **run routing checks through the actual sharded cluster entry point**.

Placement shifts dynamically as chunks migrate, collections reshard, or topologies evolve.

## 23. MongoDB `explain`: Essential Observation Step

On a sharded cluster, compare targeted:

~~~javascript
const query = {
  tenantId: "t-001",
  orderId: "o-100"
};

const explained = db.orders
  .find(query)
  .explain("executionStats");

printjson(explained);
~~~

against tenant-only:

~~~javascript
const explained = db.orders
  .find({
    tenantId: "t-001",
    status: "PENDING"
  })
  .sort({ createdAt: -1 })
  .limit(20)
  .explain("executionStats");

printjson(explained);
~~~

and aggregations:

~~~javascript
const explained = db.orders
  .explain("executionStats")
  .aggregate([
    {
      $match: {
        tenantId: "t-001",
        createdAt: {
          $gte: ISODate("2026-11-01T00:00:00Z")
        }
      }
    },
    {
      $group: {
        _id: "$status",
        total: { $sum: 1 }
      }
    }
  ]);

printjson(explained);
~~~

These commands generate **empirical evidence**—never assume output field schemas stay identical across all cases. Exact explain shapes vary across MongoDB versions, classic vs. SBE engines, sharded plans, and pipeline stages.

## 24. What to Read From `explain`

When inspecting explain output, check:

- Which shards appear in the execution plan.
- Whether the query hits one shard, a subset, or all shards.
- Whether a router-level merge stage runs.
- Whether filters push down to shards.
- `totalKeysExamined` and `totalDocsExamined` when reported.
- `nReturned` and execution timing stats.
- Whether local plans use IXSCAN or COLLSCAN.
- Where sorts, limits, and groups execute (per shard vs. merge).
- Whether `$lookup` touches secondary collections.
- Whether targeted shards expand between small and whale tenants.

Explain output may include per-shard plans, `SHARD_MERGE`, or equivalent stages—**never build fragile parsers tied to one field name across every version**.

### Example Standardized Measurement Record

This JSON is a **custom telemetry schema captured by your team**, not a native MongoDB format:

~~~json
{
  "queryShape": "GetOrderByTenantAndId",
  "topologyShardCount": 16,
  "targetedShardIds": ["shard-a"],
  "shardsTouched": 1,
  "docsExamined": 1,
  "nReturned": 1
}
~~~

Wider query example:

~~~json
{
  "queryShape": "CrossTenantReport",
  "topologyShardCount": 16,
  "targetedShardIds": [
    "shard-a", "shard-b", "shard-c", "shard-d"
  ],
  "shardsTouched": 4,
  "docsExamined": 80000,
  "nReturned": 125
}
~~~

Never expect `targetedShardIds` as a built-in explain property—it represents a **team-defined logging format**.

## 25. Distinguish Executing Shards from Matching Shards

Suppose a lookup searches for a customer code:

~~~text
Shard A: 0 documents found
Shard B: 0 documents found
Shard C: 1 document found
Shard D: 0 documents found
~~~

If the router dispatched the query to all four shards:

~~~text
shardsTouched = 4
shardsWithMatches = 1
documentsReturned = 1
~~~

Reporting fan-out as 1 because only one shard matched is wrong. Likewise, never count traversed chunks and label them shards.

## 26. Per-Stage Accounting in Complex Aggregations

A pipeline may:

1. Match from part of a primary collection.
2. Group locally per shard.
3. Merge at router/merger.
4. `$lookup` a secondary collection.
5. Sort and limit globally.

Counting only the initial `$match` shards ignores `$lookup` fan-out or cross-collection overhead.

Report scope explicitly:

- Shards touched on the **primary collection**.
- Shards touched across **all participating collections**.
- Subrequests per pipeline stage.
- Intermediate bytes shipped through routers.
- CPU and sort memory on merge stages.

In architecture reviews, avoid throwing out an unexplained `shardsTouched` figure whose counting boundaries readers cannot verify.

## 27. Is `explain` Production Evidence?

Not entirely. `explain` reveals plan shapes and test execution, yet misses:

- Daily call volume per query shape.
- Traffic weight of whale tenants.
- Production load and concurrency.
- Cache-miss penalties.
- Daily chunk-migration churn.
- p99 latency spikes when one shard degrades.
- Error and throttling rates.
- Resource contention from co-scheduled APIs.

**Combine `explain` with live telemetry and load testing** before committing to a key.

### When to Measure

- Steady state with a calm balancer.
- Peak traffic hours.
- After substantial data growth.
- When onboarding a new whale tenant.
- After chunk migrations or rebalances.
- After index or query-builder updates.
- After MongoDB version upgrades affecting planners or explain shapes.

A tenant-prefix query might hit two shards today and three tomorrow after chunk splits.

## 28. Logs, Profiler, and Correlation IDs

Subject to platform support and permissions, combine:

- Database profiler / slow-query logs.
- API gateway traces.
- Router-side telemetry.
- Shard-side logs and traces.
- Query shapes or query hashes.
- Per-request correlation IDs.

In `mongosh`, `comment` attaches trace tags where supported:

~~~javascript
db.orders.find({
  tenantId: "t-001",
  status: "PENDING"
}).comment("shape=ListPendingOrders;trace=example-001");
~~~

Note that **client driver command monitoring typically observes commands sent to `mongos`**, not internal per-shard subrequests. Production shard fan-out counts require server/router telemetry or explain verification.

Profiling adds overhead and may record sensitive fields; never enable high-rate sampling or dump raw PII logs without compliance safeguards.

## 29. Reproducible Measurement Table

| Field | Example | Interpretation |
|---|---|---|
| `timestamp` | 2026-11-14T09:00:00Z | Topology snapshot marker |
| `shape` | GetOrder | Query classification |
| `keyCandidate` | TenantHash | Evaluated option |
| `tenantClass` | Whale | Data tier |
| `eligibleShards` | 16 | Denominator |
| `shardsTouched` | 4 | Fan-out |
| `shardIds` | a,b,c,d | Evidence |
| `docsExamined` | 12000 | Local scan cost |
| `keysExamined` | 12500 | Local index work |
| `nReturned` | 20 | Output count |
| `durationMs` | 35 | Measured latency |
| `bytesReturned` | 48000 | Network payload |
| `topologyVersion` | snapshot-17 | Placement reference |

Not every field comes straight from `explain`; some require profilers, tracers, or counters. Leave unobservable fields blank and document gaps instead of fabricating figures.

## 30. Common Fan-Out Measurement Mistakes

- Counting connection-pool endpoints as shards.
- Counting replica acknowledgments as shards.
- Counting chunks instead of shards.
- Counting only shards returning matching docs.
- Double-counting retries to the same shard as distinct shards without separating attempts.
- Treating a local single-shard `explain` as cluster-wide fan-out.
- Inferring router subrequests solely from client command counts.
- Benchmarking toy queries differing from actual ORM/driver queries.
- Omitting `$lookup`, merges, and secondary read models.
- Measuring app-cache hits and calling them database reads.
- Mixing collection A shards with collection B replicas.
- Comparing two candidates on mismatched shard counts, topologies, or datasets.

Aim for **explicitly defined, verifiable, reproducible counts**—not whichever metric is easiest to grab.

## 31. Never Overlook Write Paths

Shard keys govern writes too:

- Inserting new documents.
- Updating by full shard key.
- Updating by business ID alone.
- Deleting by tenant and ID.
- Bulk inserting across multiple tenants.
- Upserting with incomplete shard-key filters.
- Multi-document transactions.
- Uniqueness checks.
- Event-driven projection updates.

In MongoDB, updates, deletes, and upserts lacking sufficient shard-key predicates follow strict rules and limitations varying by command and version. Never assume keyless writes safely broadcast everywhere.

Likewise, a batch of 1,000 Orders touches many shards even if every individual insert targets one. State clearly whether measurements cover **per-document or per-batch fan-out**.

## 32. Atomic Scopes and Cross-Shard Transactions

If Orders live on Shard A while Inventory sits on Shard B, placing an order and decrementing stock may need a multi-shard transaction or saga depending on engine and aggregate boundaries.

Keys colocating all entities of one tenant onto one shard cut down cross-shard transactions, yet risk making whale tenants hot.

Evaluate:

- Which document holds the protected invariant?
- Does the engine support cross-shard commits cleanly?
- Transaction latency, abort rates, and retry behavior.
- Whether uniqueness checks cover full scopes.
- Idempotency under timeouts.
- Whether external side effects need outboxes or sagas.

**Low fan-out never proves business correctness automatically**, and high fan-out does not automatically break transactions—outcomes depend on engine guarantees.

## 33. Global Sorting and Pagination

Query:

~~~javascript
db.orders.find({
  status: "PENDING"
}).sort({ createdAt: -1 }).limit(20);
~~~

Without a shard key in the filter, routers must query all shards to assemble the global top 20. Even well-indexed shards must ship candidates to a merge stage.

`limit(20)` never limits execution to 20 shards or 20 examined documents.

Deep `skip` gets especially expensive. Cursor/keyset pagination on `createdAt` plus a tie-breaker improves deep paging yet **never lowers shard fan-out** while routing keys stay absent.

## 34. Dedicated Read Models for Global Reports

A report summing Orders every minute across every tenant inherently spans shards if tenant data distributes cluster-wide.

Rather than ruining OLTP shard keys for one report:

- Maintain daily/per-tenant materialized aggregates.
- Update counters asynchronously via outbox/CDC streams.
- Offload analytics onto OLAP warehouses.
- Schedule heavy batches off-peak.
- Expose explicit read-model freshness SLAs.

Remember asynchronous projections can lag, so expose `dataAsOf` honestly. Never drive payment or inventory authorization off stale eventual reports.

## 35. Data Distribution and Load Distribution Are Distinct Problems

Shrinking shards touched per query can funnel all requests onto one overloaded shard.

Measure both dimensions:

**Data skew:** document counts, storage bytes, index bytes, and chunk/range distribution per shard.

**Traffic skew:** read/write QPS, CPU, disk IOPS, network, queue depths, tail latency, replication lag, and throttling per shard.

An intuitive indicator:

\[
\text{LoadSkewRatio}=
\frac{\max(\text{load per shard})}
{\operatorname{mean}(\text{load per shard})}
\]

If one shard runs at 80% CPU while most sit at 10%, bottlenecks loom even when every single query is cleanly targeted.

Evaluate across time windows and load classes: a brief 80% CPU burst differs sharply from hours of sustained saturation.

## 36. High Cardinality Still Permits a Hot Tenant

Suppose one million tenants exist:

~~~text
tenant-whale: 70% of total writes
remaining 999,999 tenants: 30% of total writes
~~~

With single-field hashed `tenantId`, `tenant-whale` still maps to one hashed value, creating a hot shard.

Measure:

- Distinct key counts.
- Top-N heavy hitters.
- Documents and bytes per key.
- Read/write QPS per key.
- Growth trajectories.
- Monotonicity or time correlation.
- Hot-key update frequency on individual documents.
- Largest tenant size versus single-shard capacity.

**Cardinality never replaces frequency distributions and request rates.**

## 37. Ways to Mitigate Hot Shards

| Approach | Benefit | Trade-Off |
|---|---|---|
| Hash `orderId` | Spreads writes across distinct Orders | Tenant-only scans touch many shards |
| `tenant` + hashed `orderId` | Spreads whale tenant Orders | Tenant listings require merging |
| `tenant` + time bucket | Prunes bounded time windows | Current bucket can turn hot |
| Isolate whale tenants | Dedicated capacity isolation | More complex routing and operations |
| Per-tenant read models | Fast tenant lists | Sync cost and eventual lag |
| Sharded counters | Cuts single-key contention | Harder global sums and strict invariants |
| Per-entity queues | Serializes ordered writes | Extra latency and complexity |

Never slap random suffixes onto write keys just to balance inserts if readers end up scanning all buckets. Always design **deterministic read-path bucket lookup**.

## 38. Zone Sharding, Placement, and Compliance

When regulations pin tenant data to a specific region or availability zone, shard keys carry strict locality requirements.

Verify:

- Does data sit strictly inside allowed zones?
- Do targeted queries cross WAN links unnecessarily?
- Could losing one zone wipe out every replica of a shard?
- Do policies govern cross-region tenant migration?
- Where may cross-region reports process tenant data?
- Do caches or search projections replicate bytes outside allowed zones?

The lowest-fan-out key still fails if it breaches data residency or sends targeted queries across slow remote regions.

## 39. Keeping Experiments Fair

When benchmarking candidate keys, match:

1. Identical query catalogs and traffic weights.
2. Representative dataset scale and skew.
3. Equal shard counts or comparable topologies.
4. Well-tuned indexes per candidate, accounting for index overhead.
5. Observable balancer and chunk-placement states.
6. Identical concurrency, cache warm/cold rules, and load generators.
7. Explain outputs spanning small, medium, and whale tenants.
8. Tests covering equality, ranges, `$in`, `$or`, and aggregations.
9. Per-shard storage, QPS, CPU, and latency measurements.
10. Growth, degraded-shard, and chunk-migration drills.
11. Workload-weighted summary scores.
12. Unverified assumptions and test limits documented upfront.

Never compare Candidate A measured on 10,000 docs against Candidate B measured on 100 million docs and crown A winner.

## 40. Segment Tenants So Averages Do Not Mislead

Illustrative breakdown:

~~~text
Small tenants: p95 shardsTouched = 1
Medium tenants: p95 shardsTouched = 2
Whale tenants: p95 shardsTouched = 12
~~~

Claiming “tenant queries always touch one shard” would be false.

Segment tenants by bytes, Order counts, and QPS:

- p50 tenant size.
- p90/p99 tenant size.
- Top 1% tenants by write rate.
- Rapidly growing tenants.
- Tenants carrying multi-year history.
- Tenants generating write bursts.
- Recently migrated tenants.

Report fan-out numbers alongside the **size and load tier tested**.

## 41. Two Evidence Pillars for Approving a Key

### Routing Evidence

- Core query shapes cataloged.
- `explain` captured per shape with realistic predicates.
- Defined targeted vs. executing shard counts measured.
- Behavior documented when queries omit the shard key.
- Fan-out measured for ranges, `$in`, `$or`, and global aggregations.
- Rare expensive queries explicitly accounted for.

### Capacity and Correctness Evidence

- Storage, QPS, and hot shards stay within cluster budgets.
- No unmitigated ultra-hot tenants or hot keys.
- p95/p99 latencies and error budgets hit SLOs.
- Unique constraints and tenant isolation remain valid.
- Transaction and cross-shard costs remain acceptable.
- Rebalancing and failovers stay within SLO bounds.
- Resharding trigger criteria and runbook exist.

Routing perfection alone can produce hot shards; pure hash balance alone can turn every list screen into scatter-gather.

## 42. Documenting Decisions with Empirical Data

An ADR or decision record might capture:

~~~yaml
collection: orders
topic: shardKeyDecision
sourceOfTruth: orderDocuments
numberOfShardsInTest: 16
workload:
  GetOrder: 60
  ListRecentOrders: 20
  PendingOrders: 10
  CrossTenantReport: 7
  CustomerHistory: 3
candidate: "tenantId + hashed(orderId)"
evidenceRequired:
  - explainForRepresentativeQueryShapes
  - fanoutByTenantSegment
  - p95p99ReadLatency
  - writeQpsAndCpuByShard
  - topHeavyTenants
  - docsAndKeysExamined
  - uniqueConstraintReview
  - transactionScopeReview
  - failureAndRebalanceTest
tradeoffs:
  - tenantOnlyQueriesMayTouchMultipleShards
  - globalReportsRequireReadModel
  - pointLookupNeedsTenantAndOrderId
mitigations:
  - precomputedAnalytics
  - boundedDateRangeForLists
  - monitoringOfHotTenants
  - reshardingRunbook
status: proposed
~~~

This YAML is an **architecture record**, not executable database config. Measurements and pass/fail gates must come from real tests and telemetry.

## 43. DynamoDB: Logical Partitions Are Not MongoDB Shards

DynamoDB routes requests via partition keys and optional sort keys. Supplying exact keys lets `GetItem`/`Query` target matching item collections.

Remember:

- Physical partitions are managed transparently by AWS.
- A logical partition key does not expose a named public physical shard.
- Hot partition keys trigger capacity limits and throttling.
- Application bucket fan-out counts distinct PK queries issued, not directly observable physical partitions touched.

Single-tenant key example:

~~~text
PK = TENANT#t-001
SK = ORDER#2026-11-14#o-100
~~~

Tenant queries read smoothly, yet huge tenants may need buckets:

~~~text
PK = TENANT#t-001#BUCKET#2026-11
SK = ORDER#o-100
~~~

Fetching 12 months requires querying 12 buckets and merging—**logical-key/request fan-out**, not 12 confirmed physical partitions.

### Proving Key Choices in DynamoDB

Track API-exposed metrics:

- `ConsumedCapacity` when requested.
- `ScannedCount` versus `Count`.
- QPS and latency per access pattern.
- Number of PKs/buckets queried per API call.
- Throttling events and Contributor Insights / hot-key diagnostics.
- GSI capacity and propagation cost.
- RCU/WCU consumption under real shapes.

Where the API hides physical partition counts, state **not directly observable** rather than inventing figures.

## 44. Cassandra: Token-Aware Routing

In Cassandra, partition keys hash to ring tokens placing partitions across replicas per replication strategy.

CQL example:

~~~sql
CREATE TABLE orders_by_tenant (
  tenant_id text,
  bucket text,
  created_at timestamp,
  order_id text,
  status text,
  PRIMARY KEY ((tenant_id, bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (
  created_at DESC,
  order_id ASC
);
~~~

Full partition-key query:

~~~sql
SELECT *
FROM orders_by_tenant
WHERE tenant_id = 't-001'
  AND bucket = '2026-11';
~~~

routes directly via token-aware drivers and coordinators.

Reading 12 buckets issues multiple partition queries. Distinguish:

- **Logical partition keys** queried.
- **Replica nodes** consulted under the chosen consistency level.
- **Coordinator hops** and network round trips.
- **Physical nodes** holding token ranges.

With `RF=3` and read `CL=QUORUM`, multiple replicas participate for one partition—**never report replica count as independent data shards**.

### Cassandra Traps

- Queries omitting partition keys clash with data modeling and may fail or stall.
- `ALLOW FILTERING` never substitutes for proper partition-key design.
- Oversized partitions trigger hotspots, read slowdowns, and compaction strain.
- Overly tiny buckets force heavy multi-partition fan-out.
- Driver tracing and latencies expose routing paths, though CQL has no universal `shardsTouched` field.

## 45. Elasticsearch/OpenSearch: Search Shards

In distributed search engines, queries can fan out across search shards. Using matching `_routing` values at index and query time narrows active shards where appropriate.

Shard-search APIs and profiling let you inspect:

- Which indexes and shards execute a query.
- How alias/multi-index patterns expand fan-out.
- Whether query routing matches index-time routing.
- Shard-level latency and coordinator merge distributions.
- Which replica shard serves reads.

Still, search shards **are not** your primary source's MongoDB shards. Never combine counts from two engines into one vague metric.

Search indexes also trail source commits asynchronously; clean routing does not guarantee real-time freshness.

## 46. Does the Key Hold Up as Shard Count Grows?

Re-test shard-key choices as clusters expand from 4 to 16 or 32 shards:

- Point lookups typically stay at 1 shard.
- Tenant scans once hitting 1 shard may spread across multiple shards post-splitting.
- Global reports expand from 4 shards to 32.
- Hashing spreads data more evenly while making cross-shard transactions/merges costlier.
- Single-field `tenantId` still bottlenecks whale tenants on one shard.

Measure **fan-out as a function of cluster size N**, not one static snapshot. Hitting 4 shards out of 4 versus 4 out of 32 looks vastly different in ratios, yet raw merge cost must also be measured separately.

## 47. Chunk Migration and Resharding

When chunks relocate from Shard A to Shard B, router metadata and shard fan-out change live over time.

Resharding journeys often involve:

- Backfill/copying.
- Supported change capture or transitional dual-read/write protocols.
- Updating indexes and uniqueness guards.
- Monitoring transaction retries.
- Updating routing APIs.
- Syncing CDC and search projections.
- Controlled cutover and rollback plans.

Never treat “change shard key” as a zero-cost instant toggle. Solid ADRs document **explicit thresholds triggering resharding reviews**.

## 48. Fault Testing and Fan-Out Stability

| Scenario | What to Verify |
|---|---|
| Slow shard | How steeply does scatter-gather p99 rise? |
| Unavailable shard | How do targeted vs. multi-shard queries fail/degrade? |
| Active chunk migration | Do queries retry, time out, or reroute cleanly? |
| Cluster scale-out | How do fan-out and capacity scale? |
| Whale traffic spike | Does the hot shard breach ceilings? |
| Concurrent global report | Does analytics starve OLTP traffic? |
| Cross-shard transaction | Do latencies and abort rates stay bounded? |
| Out-of-order events | Do read models avoid version regressions? |
| GSI/index lag | How far can views diverge from source? |

Run fault injection strictly in authorized isolated environments. Record topology, dataset, query shapes, and load profiles so results stay reproducible.

## 49. Verifiable Decision Workflow

~~~mermaid
flowchart TD
    A["Catalog query shapes + frequencies"] --> B["Propose candidate shard keys"]
    B --> C["Build representative dataset/topology"]
    C --> D["Explain: measure shard fan-out"]
    D --> E["Load test: latency and resources"]
    E --> F["Measure skew/hot keys"]
    F --> G{"Invariants + SLOs met?"}
    G -->|"Yes"| H["Record ADR, canary rollout"]
    G -->|"No"| I["Refine key/index/read model"]
    I --> C
    H --> J["Monitor and re-evaluate"]
~~~

If global reporting is rare yet heavy, build a dedicated read model. If whale tenants choke writes, accept higher tenant-scan fan-out to disperse writes. If point lookups dominate, ensure APIs supply full shard keys reliably.

No “best key” exists apart from workloads and business invariants.

## 50. Exercise 1 — Counting Shards vs. Replicas

A cluster has 8 shards, each a 3-member replica set. A query routes to one shard and reads from one replica member.

**Question:** did the query touch 1, 3, or 8 shards?

**Suggested answer:** 1 shard. Three is the shard's replica factor; eight is the collection's total shards.

## 51. Exercise 2 — Weighted Average Fan-Out

A cluster has 12 shards. Q1 touches 1, Q2 touches 3, Q3 touches 12, at traffic shares 50%, 30%, and 20%.

\[
\overline S=0.5(1)+0.3(3)+0.2(12)=3.8
\]

**Question:** does 3.8 prove low latency?

**Answer:** no. It gives only expected shards touched; inspect docs examined, bytes, p95/p99, and hot shards.

## 52. Exercise 3 — Compound Key Prefix

Shard key is `{tenantId:1, createdAt:1}`. A query filters solely on `tenantId=t-001`.

**Question:** is it guaranteed to hit one shard?

**Answer:** no. A tenant can span multiple `createdAt` chunks across several shards.

## 53. Exercise 4 — Hash vs. Range

Shard key hashes `orderId`. A query searches `orderId` between `o-1000` and `o-2000`.

**Question:** does a range on raw `orderId` map to one contiguous hash range?

**Answer:** no. Hashing destroys raw ordering. Measure actual pruning behavior.

## 54. Exercise 5 — Indexes vs. Shard Routing

Shard key is `tenantId`, with index `{status:1}` on every shard. A query filters solely on `status="PENDING"`.

**Question:** is it guaranteed to target one shard?

**Answer:** no. The index speeds up local scans on each shard, while the router lacks `tenantId`.

## 55. Exercise 6 — Shards Returning Matches

A query hits 16 shards; only one returns a matching document.

**Question:** what is `shardsTouched`?

**Answer:** 16 if all 16 executed the query. Matching on one shard does not mean only one was touched.

## 56. Exercise 7 — Hot Tenant

One million tenants exist, yet one drives 70% of writes under a single-field hashed `tenantId` key.

**Question:** is high cardinality enough?

**Answer:** no. One hot tenant still piles onto one shard. Measure heavy hitters and per-shard QPS.

## 57. Exercise 8 — Choosing a Key From Metrics

Candidate B averages 2.05 shards touched; Candidate C averages 3.04. Yet B sends 70% of writes to one shard while C spreads evenly and meets p99 SLOs.

**Question:** must we pick B?

**Answer:** no. Average fan-out is just one signal; load balance, latency, headroom, and correctness make C stronger.

## 58. Exercise 9 — DynamoDB Partitions

An app queries one DynamoDB logical partition key.

**Question:** can you conclude it touched exactly one physical partition?

**Answer:** not from the API key alone. Physical partition layout is service-managed; track published metrics and app-layer PK counts.

## 59. Exercise 10 — Cassandra Replication

Cassandra runs `RF=3` and read `CL=QUORUM` for one logical partition key.

**Question:** did it touch two independent “data shards” because two replicas answered?

**Answer:** no. Those are replicas of one logical partition, distinct from separate MongoDB shards.

## 60. Exercise 11 — Global Sorting

A query fetches the global top 20 `PENDING` Orders across 32 shards.

**Question:** does `limit(20)` cap execution to at most 20 shards?

**Answer:** no. Routers may need candidates from all 32 shards.

## 61. Exercise 12 — Balancer Shifts

A `tenantId` query touched 2 shards yesterday and 3 today without code deploys.

**Question:** likely cause?

**Answer:** chunk splits or balancer migration. Record topology snapshots and compare `explain` plans across timestamps.

## 62. Exercise 13 — Business Invariants

`GetStock` targets one shard, yet checkout reads `available` and writes back unconditionally.

**Question:** does a great shard key stop overselling?

**Answer:** no. Enforcing invariants requires conditional writes or transactions at the authority.

## 63. Exercise 14 — Rare Heavy Reports

99% of requests hit one shard; 1% of reports hit 32 shards and scan huge ranges.

**Question:** should you redesign the main shard key around the report first, or pursue alternatives?

**Answer:** measure total cost. Offloading analytics to read models, batches, or precomputed views preserves OLTP performance.

## 64. Checklist for Proving a Shard Key

1. Catalog query shapes with real read/write shares.
2. Map which APIs carry which shard-key fields.
3. Enforce tenant scope and authorization cleanly.
4. Prepare test data covering small, medium, and whale tenants.
5. Measure key cardinality **and** frequency skew.
6. Run `explain` through the actual cluster router.
7. Count targeted/executing shards without confusing them with replicas.
8. Verify equality, prefix, range, `$in`, and `$or` queries.
9. Record local plans, keys/docs examined, and `nReturned`.
10. Break down fan-out by query shape, tenant tier, and time window.
11. Capture p95/p99 latency, errors, and timeouts.
12. Track storage bytes, read/write QPS, and CPU/IOPS per shard.
13. Evaluate hot tenants, hot ranges, and growth projections.
14. Plan cross-shard aggregations or dedicated read models.
15. Verify unique constraints, transactions, and idempotency.
16. Separate cache/search routing telemetry from the primary database.
17. Test balancers, chunk migrations, and shard scale-out.
18. Label unobservable figures clearly as estimates or unknown.
19. Document trade-offs, risks, and rollback paths in an ADR.
20. Maintain live dashboards and post-launch key-review triggers.

## 65. Conclusion

Measuring shards touched provides a direct check on how well a shard key fits your workload. Yet a strong shard key requires more than hitting “one shard”:

- **Routing:** are critical queries pruned effectively?
- **Local execution:** do shard-local indexes and query plans run efficiently?
- **Load distribution:** are storage and write traffic balanced?
- **Latency:** do p95/p99 and failure behavior hold SLOs?
- **Correctness:** do tenant isolation, uniqueness, and invariants hold?
- **Scalability:** how does fan-out behave as shards grow or chunks migrate?

Weighted sums:

\[
\overline S_w=\sum_i p_i S(q_i)
\]

compare traffic-weighted fan-out cleanly, yet never replace resource utilization, tail latency, and skew diagnostics.

> **Prove shard keys using query plans, workload distributions, and business invariants—never merely field names, cardinality alone, or one flattering query.**

A sound decision explains why certain queries accept fan-out, why others stay strictly targeted, how hotspots remain bounded, and what signals trigger redesign. That turns shard-key selection into a measurable, verifiable, and maintainable NoSQL architecture choice.
