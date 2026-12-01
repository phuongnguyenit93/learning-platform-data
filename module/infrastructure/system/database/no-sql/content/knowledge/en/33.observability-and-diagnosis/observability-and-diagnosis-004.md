# Grouping Queries by Shape and Identifying Expensive Access Paths

A NoSQL dashboard may show **p99 climbing to 1.8 seconds**, read counts rising, and CPU on several nodes approaching 100%. Yet aggregate figures do not answer the crucial questions: **which queries are generating the cost**, **which data access path** they take, and where to optimize without breaking application correctness?

For example, two requests both call:

```http
GET /orders?status=PAID&limit=20
```

One request reads just 20 records via an appropriate index, while the other examines hundreds of thousands of items, filters in the application, sorts, and returns 20 records. Grouping only by URL or mean duration makes it hard to spot the load driver; looking only at the single slowest query makes it easy to overlook a relatively fast query running millions of times a day.

This lesson belongs to **Database No SQL → Observability and Diagnosis** and focuses on two complementary skills:

1. **Grouping queries by shape (query shape/query fingerprint):** clustering commands that share the same business structure and expected access pattern while preserving enough context dimensions to catch edge cases.
2. **Identifying expensive access paths:** mapping logical queries to physical operations such as partition-key lookup, index seek/scan, document fetch, table/collection scan, scatter-gather, post-filter, sort, read repair, or cache miss.

The goal is not "add as many indexes as possible", but rather **selecting the right problematic query group, understanding why it is expensive, proving it with metrics, and verifying that the optimization preserves business results**.

> MongoDB, DynamoDB, Cassandra/ScyllaDB, Redis commands, and Java examples are illustrative. Metric names, query-plan stages, trace/profiler APIs, and indexing capabilities depend on version, configuration, and topology. Never enable high-detail tracing/profiling in high-traffic production without assessing overhead and security.

---

## 1. Why Start With Query Grouping?

Consider raw logs:

```text
GET order O-501  took 12ms
GET order O-502  took 11ms
GET order O-503  took 14ms
GET order O-504  took 13ms
...
GET paid orders for tenant T-A took 740ms
GET paid orders for tenant T-B took 22ms
```

Every command carries a different ID. Aggregating by verbatim request text creates millions of useless groups. Conversely, lumping every request into `"GET /orders"` mixes **point lookups**, **listings**, **filters**, **sorts**, **searches**, and **cross-tenant admin queries** into one bucket.

You need two levels:

```text
Level 1 — Query shape:
    orders.lookup_by_id
    orders.list_by_tenant_status_created_desc
    orders.search_by_text

Level 2 — Access-path/cohort:
    primary-key lookup
    compound index scan
    table scan + post-filter
    single shard
    cross-shard fan-out
    hot tenant / large partition
```

**Query shape tells you what the application is structurally asking; access path tells you what the database actually does to answer it.**

## 2. Learning Objectives

After this lesson, you should be able to:

- Construct query fingerprints that omit sensitive data and avoid unbounded cardinality.
- Distinguish **logical operation**, **query shape**, **parameter cohort**, **query plan/access path**, and **physical requests**.
- Identify metrics that reflect access cost: keys/documents/rows examined, partitions touched, consumed capacity, read bytes, server CPU, network fan-out, and cache misses.
- Rank impact by **frequency × cost**, not just the single slowest query.
- Use traces, profilers, slow logs, and explain plans per NoSQL engine.
- Distinguish post-read `FilterExpression` from key conditions, collection scans from index scans, and key lookups from wide-partition scans.
- Diagnose parameter skew, hot keys, query plan drift, deep pagination, and application/driver bottlenecks.
- Choose remediations: indexes, partition keys, projections, query rewrites, caching, rate limits, or data-model redesigns.
- Measure before/after under matching datasets, query semantics, and consistency contracts.
- Write a runbook and acceptance test suite for the optimization workflow.

## 3. Five Observability Layers of a Query

A request traverses:

```mermaid
flowchart TD
    A[HTTP/Business operation] --> B[Application query shape]
    B --> C[Driver commands and retries]
    C --> D[NoSQL planner/router]
    D --> E[Physical access path]
    E --> F[Partitions, indexes, storage]
    F --> G[Result and client-visible latency]
```

Each layer measures different units:

| Layer | Example | What to know |
| --- | --- | --- |
| Business operation | `listCustomerOrders` | Purpose and SLO |
| Logical query shape | `tenant+status`, sort by time, limit 20 | Structure |
| Driver command | Query attempt 1/2 | Retries, batching, consistency |
| Planner/router | `IXSCAN` or `COLLSCAN`, target 1 or many shards | Access path |
| Storage work | 2,000 index entries, 300 document fetches | Work amplification |
| Caller result | 20 orders, 450ms | Experience, correctness |

One API request can generate multiple DB commands; one DB command can fan out to multiple shards/replicas. RPS counts across layers are therefore **not equivalent**.

## 4. What Is a Query Shape?

A query shape is a **structural** representation of a request, typically stripping concrete parameter literals while retaining components that govern access strategy.

Example:

```javascript
db.orders.find(
  { tenantId: "T1", status: "PAID" },
  { orderId: 1, totalMinor: 1, createdAt: 1 }
).sort({ createdAt: -1 }).limit(20);
```

And:

```javascript
db.orders.find(
  { tenantId: "T2", status: "PENDING" },
  { orderId: 1, totalMinor: 1, createdAt: 1 }
).sort({ createdAt: -1 }).limit(20);
```

Both can be grouped as:

```text
collection: orders
predicate: eq(tenantId) AND eq(status)
projection: orderId,totalMinor,createdAt
sort: createdAt DESC
limitBucket: 1..20
readConsistency: configured level
```

This grouping helps overall statistics, yet **does not prove cost is identical** for T1 and T2: tenant T1 may hold 100 orders while T2 holds 10 million.

## 5. "Same Endpoint" Is Not "Same Shape"

One endpoint:

```http
GET /orders
```

might back:

```text
A: GET /orders?id=O-501
B: GET /orders?customerId=C-1&limit=20
C: GET /orders?status=PAID&sort=-createdAt&limit=20
D: GET /orders?q=laptop&limit=20
E: GET /orders?from=...&to=...&groupBy=day
```

These shapes differ in:

- Predicates/key conditions.
- Sort requirements.
- Result cardinality.
- Search/aggregation semantics.
- Index applicability.
- Partition routing.
- Fan-out.
- Pagination.
- Workload frequency.
- Consistency/read concern.
- Returned data size.

If you group solely by HTTP path `/orders`, C's hotspot gets hidden by A's average.

**Attaching `db.query.shape` or a stable operation name from the repository/service layer** separates them properly.

## 6. "Same Shape" Does Not Guarantee the Same Execution Plan

One template:

```text
tenantId = ?
AND status = ?
ORDER BY createdAt DESC
LIMIT 20
```

can execute very differently when:

```text
Tenant T-small: 100 orders.
Tenant T-large: 50 million orders.
Status PAID selectivity 98% in T-large.
Status FAILED selectivity 0.1%.
```

Depending on engine, indexes, statistics, and partitioning:

- Short key range scan.
- Long index scan.
- Collection/table scan.
- Index scan + document fetch.
- Shard fan-out.
- Filtering across many partitions.
- In-memory or cross-shard sort.

Therefore, examine **parameter distributions** and **plan/access-path fingerprints**, not just shape fingerprints.

## 7. What Should Be Normalized?

A sensible query-shape normalizer can replace:

```text
tenantId="T-A"   -> tenantId=?
orderId="O-501"  -> orderId=?
total > 100000   -> total>?
```

While **preserving critical structure**:

- Collection/table/index/API operation name.
- Predicate fields and operators: `=`, `>`, `IN`, ranges, prefixes, regexes.
- AND/OR structure and optional branches.
- Sort fields and ASC/DESC direction.
- Projection fields and whether full bodies are fetched.
- Pagination mode and a bucket for `limit`/IN-list size.
- Query consistency/read preference.
- Key routing: point-key, partition range, or fan-out.
- Aggregation stages/grouping.
- Presence of join-like lookups or nested subqueries.
- Caller/feature version when query logic changes.

Keeping literal values in the fingerprint explodes group counts. Stripping all structure lumps distinct queries together wrongly.

## 8. An Example of Bad Normalization

Input:

```text
Query A: status = PAID AND createdAt >= 2026-01-01
Query B: status = PAID AND createdAt <= 2026-01-01
```

If normalized only to:

```text
status=? AND createdAt=?
```

both queries are conflated despite opposite range directions.

Similarly:

```text
ORDER BY createdAt ASC
ORDER BY createdAt DESC
```

may require different access paths.

Even with the same `IN`:

```text
customerId IN (2 values)
customerId IN (50,000 values)
```

can produce vastly different network, CPU, and plan costs. Bucket by **element-count range** in `IN`, not individual values.

## 9. Suggested Fingerprint Structure

A descriptor:

```json
{
  "queryShapeVersion": 3,
  "logicalOperation": "orders.listPaid",
  "store": "orders",
  "predicateShape": [
    "eq:tenantId",
    "eq:status",
    "gte:createdAt"
  ],
  "sortShape": ["createdAt:desc"],
  "projectionShape": [
    "orderId",
    "totalMinor",
    "createdAt"
  ],
  "limitBucket": "1-50",
  "pagination": "keyset",
  "accessScope": "tenant",
  "consistencyClass": "session-consistent"
}
```

From the canonical representation, compute a stable hash:

```text
shapeId = sha256(canonicalQueryDescriptor)
```

No raw query literals need to be exposed. Store `shapeVersion` to distinguish normalization algorithms across deploys.

**Cryptographic hash collisions are rare, yet verification still matters:** store the redacted canonical descriptor to audit fingerprint collisions or changes.

## 10. Use Static Operation Names When Possible

In Java code:

```java
enum QueryShape {
    ORDER_BY_ID,
    ORDERS_BY_CUSTOMER_RECENT,
    ORDERS_BY_TENANT_STATUS_CREATED_DESC,
    PRODUCTS_BY_CATEGORY_PRICE,
    INVENTORY_RESERVE_CAS
}
```

When a repository exposes fixed methods, using a controlled **logical operation name** is usually more reliable than trying to parse every raw CQL/JSON/BSON query into a generic shape.

Still, **a method name alone does not reveal the physical access path**. Combine:

```text
shape ID + store/table + access-path evidence + parameter cohort
```

If a flexible method builds distinct query branches, assign a separate shape to each branch.

## 11. Need a "Parameter Cohort" Between Shape and Literals

When one shape has heavy skew, group further by **safe statistical characteristics**:

```text
tenantSizeBucket = SMALL / MEDIUM / LARGE
timeRangeBucket  = <1d / 1-30d / >30d
inListSizeBucket = 1 / 2-10 / 11-100 / >100
pageDepthBucket  = FIRST / DEEP
payloadBucket    = <1KB / 1-32KB / >32KB
keyHeatBucket    = NORMAL / HOT
```

Cohorts reveal:

```text
orders.listPaid on SMALL tenant -> p99 18ms
orders.listPaid on LARGE tenant -> p99 920ms
```

**Do not turn every `tenantId` or `customerId` into a metric label.** When investigating a specific tenant, use access-controlled, privacy-safe traces and logs instead of spawning millions of time series.

## 12. Distinguish Query Fingerprints From Plan Fingerprints

Think of this table:

| `shapeId` | `planId` | Scenario |
| --- | --- | --- |
| S-001 | INDEX_A | Indexed seek + bounded range |
| S-001 | FULL_SCAN | Planner switched access path |
| S-001 | INDEX_A_FETCH | Index used, yet fetches many docs |
| S-001 | FANOUT_16 | Same shape routed across 16 shards |

`shapeId` describes the logical question; `planId` describes how the engine executed/routed it at measurement time.

Not every NoSQL engine has a **query optimizer or explain plan ID**. For key-value or wide-column stores, a plan may be an **access-pattern descriptor** derived by the app from operation and partition-key coverage.

## 13. You Must Know Key Structure to Judge Cost

NoSQL engines optimize for specific read paths:

- Document: `_id` lookups, compound indexes, aggregation pipelines.
- Key-value: exact key, range key/index lookup, scan.
- Wide-column: partition key + clustering range.
- Graph: adjacency traversal/index-assisted entry points.
- Cache: exact-key commands, hash/list/set traversal, Lua scripts.
- Search read model: inverted index queries, segment scans, sorting, aggregations.

The same business request `"get recent orders"` can be cheap or expensive depending on **data model and key layout**. No single universal flag `indexUsed=true` suffices across all NoSQL engines.

## 14. What Is an "Expensive Access Path"?

An access path is expensive when a request performs **far more physical work or waits on far more resources** than necessary to satisfy the same business contract.

Cost categories:

- CPU for filtering, decoding, sorting, aggregation.
- Memory for working sets, sorts, hash aggregations.
- Disk reads and cache/page faults.
- Cross-shard/cross-replica network traffic.
- Index entry scans.
- Base document fetches after index lookups.
- Read/write capacity units.
- Partition touches and quorum/replication coordination.
- Connection/pool wait.
- Lock/CAS/LWT contention.
- Result serialization and response bytes.
- Async projection lag causing retries/waits.

High query latency **does not automatically** mean an expensive access path: it may have waited on the connection pool while the query took 1 ms. Separate **queue wait**, **storage service time**, and **client/network time**.

## 15. Common Access Paths

```text
Key lookup
    -> reads a single record/item by primary key.

Index seek/range scan
    -> locates a key or range within an index.

Index + document fetch
    -> index locates candidates, then base records are fetched.

Collection/table scan
    -> traverses a large portion or all of the dataset.

Scatter-gather
    -> router sends query to multiple shards and merges results.

Post-filter
    -> reads candidates first, discards most afterward.

In-memory sort
    -> reads candidates, buffers/fetches fields, then sorts.

Wide partition scan
    -> reads many clustering rows/tombstones in one partition.

Fan-out subqueries
    -> one request fires dozens or hundreds of point reads.

Cache miss fallback
    -> normally cheap request hits the NoSQL origin.

Conditional write contention
    -> conflicts, retries, and quorum round trips rise.
```

The diagnostic objective is **identifying which path ran and at what scale**, not slapping a blanket good/bad label.

## 16. A Query Running a Scan Is Not Always Wrong

A scan can be reasonable when:

- The dataset is tiny.
- An offline report runs infrequently.
- Scanning nearly the entire dataset is genuinely required.
- No suitable index exists and maintaining an index would cost more.
- Backfill/repair is properly rate-limited.
- The workload lacks strict foreground SLOs.

Conversely, scanning hundreds of millions of items to return 10 results for a user-facing API warrants investigation.

**Judge by cost relative to purpose and total impact**, not merely the `SCAN` label.

## 17. Distinguish Pre-Read vs. Post-Read Filtering

A predicate can execute:

```text
A. Inside the key/index access path.
B. At the storage/filter stage after reading candidates.
C. In the application after the database returns data.
```

Example:

```text
Source candidates read: 100,000
Rows surviving predicate: 200
Rows returned after limit: 20
```

If A narrows candidates straight to a few dozen, it is vastly cheaper than C, where 100,000 records may cross the network.

Inspect **predicate pushdown** and items/bytes processed *before* filtering.

## 18. Read Amplification of a Query

A simple measure:

\[
A_{\mathrm{read}}=
\frac{\mathrm{records\ or\ index\ entries\ examined}}
     {\max(1,\mathrm{records\ returned})}
\]

Example:

```text
Examined: 80,000 records
Returned: 20 records

Read amplification = 80,000/20 = 4,000
```

Roughly 4,000 records were examined per returned record under this definition.

Notes:

- Index entries examined and documents examined are **two distinct numbers**.
- Engines may read pages, SSTables, or bytes rather than tracking "records examined".
- A read returning 0 results should be reported separately; clamping the denominator to 1 avoids division by zero, but must not hide costly negative queries.
- Costs are influenced by caching, compression, and index-only access.
- Low amplification does not guarantee low latency if network or quorum is slow.

## 19. Selectivity and Cardinality

**Selectivity** of a predicate is the fraction of data matching the predicate. One way to express it:

\[
S=\frac{N_{\mathrm{matching}}}{N_{\mathrm{candidate}}}
\]

Example:

```text
1,000,000 orders total.
status=PAID matches 900,000 orders.
status=FAILED matches 1,000 orders.
```

`status=PAID` retains most of the dataset (broad match), whereas `status=FAILED` selects very few.

An index on `status` alone may barely help a query like:

```text
tenantId=? AND status=PAID
ORDER BY createdAt DESC
LIMIT 20
```

An index/schema aligned with `tenantId + status + createdAt` can perform much better, **if write/index maintenance and partitioning costs are acceptable**.

Never pick indexes just because a field appears in `WHERE` without considering selectivity, sorting, and workload.

## 20. Sorting Can Make a Query Expensive Despite a Good Filter

A query:

```text
tenantId = T1
status = PAID
ORDER BY createdAt DESC
LIMIT 20
```

If the access path locates 100,000 matching orders without the right order, the engine may have to:

```text
fetch candidates
sort by createdAt
select top 20
```

If the index or clustering order already provides that order:

```text
seek prefix tenant+status
scan newest entries
stop after limit
```

the work can be dramatically smaller.

Do not just check "is there an index?". Verify whether the index satisfies **equality prefix, range, sort order, and projection** in that engine.

## 21. Projections/Covering Indexes Reduce Fetches With Trade-Offs

A query needing only:

```text
orderId, totalMinor, createdAt
```

If the index or secondary read model holds all needed fields per contract, the database can skip fetching the base document/body.

Benefits:

- Fewer storage reads.
- Fewer bytes over the network.
- Less decode/serialization work.
- Potential drop in p95/p99.

Trade-offs:

- Larger indexes and higher write amplification.
- Updates must maintain extra indexes/projections.
- TTLs, deletes, and privacy erasures must propagate.
- Secondary indexes carry their own consistency semantics.
- Denormalized data introduces freshness SLOs to monitor.

**Lowering read cost can raise write cost**, so optimize for the whole workload.

## 22. Deep Offset Pagination Is an Expensive Read Path

Example:

```text
GET /orders?limit=20&offset=100000
```

Many storage/query layers must traverse, skip, or sort a huge candidate set before returning 20 records.

An alternative:

```text
GET /orders?limit=20&cursor=<opaque-last-seen-key>
```

Keyset/cursor pagination leverages access order.

Clarify:

- What does the database cursor actually guarantee?
- Is it bound to the query, filter, sort, and tenant?
- Is there snapshot consistency, or can data shift between pages?
- When does the cursor expire?
- Is deep pagination truly a business need or just a UI artifact?
- Can concurrent writes cause duplicates or skipped items?

Do not ship unbounded `offset`/`skip` while benchmarking only page 1 p50.

## 23. One List Request May Be Hundreds of Point Lookups

Example:

```text
GET /dashboard
    1 query list order IDs
    100 calls getOrderById()
    100 calls getCustomerName()
```

Each point lookup takes only milliseconds, yet:

- 201 DB commands per HTTP request.
- Connection pool and network absorb the fan-out.
- Tail latency climbs waiting on many dependencies.
- At a 10% retry rate, physical operations climb even higher.
- N+1 patterns can hide inside ORM/repository mappers even with NoSQL.

Group by **business operation** alongside query shape to detect **call amplification**:

\[
A_{\mathrm{calls}}=
\frac{\mathrm{DB\ commands}}{\mathrm{business\ requests}}
\]

## 24. Scatter-Gather and Shard Targeting

Consider a query without a shard/partition-key predicate:

```text
Find orders with status=PAID globally.
```

The router may query many shards and then merge/sort.

Per request:

```text
Fan-out: 16 shards
Each shard: index seek + scan
Router: merge 16 streams
```

Adding `tenantId` aligned with the shard key:

```text
Find paid orders for tenant T1.
```

lets the query target one or a subset of shards, depending on data model and topology.

Measure:

- Number of targeted shards.
- Remote calls.
- Bytes transferred.
- Per-shard candidate counts.
- Router merge/sort time.
- Slowest shard latency.
- Retry/partial-response behavior.

**A 200ms query can be expensive because of 16× fan-out rather than one slow shard scan.**

## 25. Hot Keys and Hot Partitions Differ From Full Scans

A request:

```text
GET inventory:SKU-HOT
```

is a tidy point lookup. Yet if tens of thousands of requests/s hit the same key:

- One partition or leader overloads.
- Lock/serialization/CPU pressure spikes.
- A Redis hot slot bottlenecks.
- CAS conflicts climb among writers.
- Replica/network congestion grows.
- Cache invalidations fire incessantly.

The path is **cheap per request** yet expensive across **total workload** due to frequency and skew.

Fixes include caching, read replicas within the consistency contract, request coalescing, throttling, or redesigning contention; adding an index does not solve a hot key.

## 26. Read Cost and Write Cost Must Be Measured Together

A new compound index speeds up reads:

```text
Read candidates:
    50,000 -> 30

Read p99:
    800ms -> 40ms
```

However:

```text
Write latency +15%
Index storage +40%
Compaction/index maintenance increased
```

For a 90%-read workload, this may be a great trade-off. For 90% writes, it may backfire.

Measure:

- Read latency/throughput.
- Write latency/throughput.
- Index storage footprint.
- Flush/compaction/replication overhead.
- Query cache behavior.
- CDC/index update lag.
- Time/cost to backfill the index.
- Rollback/migration plan.

**Never declare an index optimal from a single fast `explain`.**

## 27. Minimum Metrics to Group and Diagnose

| Group | Metric | Meaning |
| --- | --- | --- |
| Traffic | Calls/s by shape | Frequency |
| Latency | p50/p95/p99 | User experience |
| Errors | Timeouts/throttles/conflicts | Quality/overload |
| Work | Docs/keys/rows examined | Amount of data inspected |
| Result | Docs/rows returned | Result size |
| Bytes | Read/response bytes | I/O + network |
| Routing | Targeted partitions/shards | Fan-out |
| Index | Index name/scan type | Access path |
| Queue | Pool acquire/queue wait | Pre-storage delay |
| Retry | Attempts per logical query | Amplification |
| Cost | Capacity units/server time | Resource consumption |
| Hotspot | Per-shard/partition load | Skew |
| Freshness | Replica/projection lag | Read quality |
| Cache | L1/L2 hit-miss | Source amplification |

Not every engine exposes all of these; define mappings and document observability gaps.

## 28. Tracing an HTTP Request Across Multiple DB Commands

A trace might look like:

```text
HTTP GET /customers/C-10/orders  [315ms]
  Auth/tenant policy             [3ms]
  Redis cache lookup             [2ms MISS]
  DB connection acquire          [88ms]
  MongoDB find orders            [170ms]
      queryShape=S-ORDER-LIST
      planShape=IXSCAN+FETCH+SORT
      docsExamined=28000
      nReturned=20
  Serialization                  [10ms]
  Response network               [...]
```

Looking only at `DB find 170ms` misses the **88ms connection pool wait**.

Traces should link:

```text
logicalQueryId
queryShape
driverAttempt
database/collection
plan/access descriptor
target region/shard
cacheStatus
resultCount
duration
```

Never put raw customer IDs or query payloads into metric labels; keep trace IDs and redacted identifiers behind access control.

## 29. Separating Client Latency From Server Execution

A conceptual breakdown:

\[
T_{\mathrm{client}}
=
T_{\mathrm{queue}}
+
T_{\mathrm{network}}
+
T_{\mathrm{server}}
+
T_{\mathrm{deserialize}}
+
T_{\mathrm{retry}}
+
T_{\mathrm{other}}
\]

In practice components overlap in async/fan-out requests; never sum parallel spans as if sequential.

Example:

```text
Java repository call: 620ms
Driver pool wait:     380ms
Network:               40ms
NoSQL execution:       30ms
Retries/backoff:      170ms
```

The query itself **may not have an expensive access path**: the bottleneck is pool starvation/retries.

If misdiagnosed, adding an index fixes nothing.

## 30. Histograms, Percentiles, and Query-Shape Distributions

Do not store only averages:

```text
shape S-1:
    mean 12ms
    p99 210ms
```

A handful of timeouts can pull the tail upward.

Collect:

- Separate p50/p95/p99 per shape.
- Sample/call counts.
- Success vs. failed attempts.
- Per-cohort slices (hot tenant, large partition, deep page).
- Cold-cache vs. warm-cache.
- Client end-to-end vs. server-observed latency.
- Time series by interval rather than a whole-day histogram.

With only 12 requests for a shape, p99 has low statistical confidence. With 1 million requests, the mean can hide huge numbers of users suffering tail latency.

## 31. Sampling Can Distort Priority Order

Suppose APM retains:

```text
100% of slow requests >1s.
1% of normal requests.
```

If you simply count traces:

```text
Shape A: 100 slow traces.
Shape B: 30 normal traces.
```

you cannot conclude Shape A runs more often than B. Sampling favored A.

Do this instead:

- Read aggregated counters/histograms from full traffic or properly weighted estimates.
- Record sampling rates and criteria.
- Separate head-based and tail-based sampled traces.
- Never multiply every sample by `1/p` if sampling probabilities vary or are unknown.
- Use sampled profiler queries for concrete examples, not as total workload frequency metrics.

**A trace proves a query can be expensive; it does not prove how common that query is.**

## 32. Frequency × Cost Is the Foundation of Prioritization

Two shapes:

```text
A: 1,000,000 queries/day, 5ms server time each.
B:     1,000 queries/day, 900ms server time each.
```

Total observed server time:

\[
C_A=1{,}000{,}000\times 0.005=5{,}000\text{s}
\]

\[
C_B=1{,}000\times 0.9=900\text{s}
\]

A consumes more total server time than B, even though B is far slower per caller.

Yet B might still severely violate a user-facing SLO. Prioritize using **both total cost and user impact**, not a single naive ranking.

## 33. "Total Time" Is Not CPU Time

When you multiply:

```text
totalDurationMs = count × meanDurationMs
```

that is **total observed elapsed time**, including waiting. Concurrent queries have overlapping durations; this sum is **not exclusive CPU seconds**.

Where the engine exposes consumed capacity, docs examined, CPU, or disk reads, use those to gauge concrete resource cost.

A solid report covers two angles:

- **Latency/user harm:** SLO violations, p99, timeouts, affected users.
- **Resource pressure:** CPU, I/O, RCU/WCU, read bytes, scanned rows, fan-out, occupied connections.

## 34. A Query-Shape Ranking Table

Hypothetical numbers:

| Shape | Calls/min | p99 | Rows examined/return | Fan-out | Assessment |
| --- | ---: | ---: | ---: | ---: | --- |
| `profile.by_id` | 40,000 | 12ms | 1/1 | 1 | High volume, cheap |
| `orders.by_tenant_recent` | 15,000 | 680ms | 15,000/20 | 8 | High priority |
| `catalog.search_filter` | 2,000 | 1.5s | 150,000/20 | 16 | Slow and expensive |
| `admin.full_export` | 12 | 10s | 2M/2M | 16 | Potentially acceptable if offline |
| `inventory.reserve_cas` | 5,000 | 250ms | 1/1 | 1 | Contention, not a scan |

Do not optimize `admin.full_export` first just because its p99 is highest if it is a rate-limited batch job while `orders.by_tenant_recent` breaks foreground SLOs thousands of times per minute.

## 35. Suggesting an Explainable Priority Score

Do not reduce everything to one "magic" number, but structure triage around:

```text
Priority dimensions:
    affectedRequestRate
    SLOViolationRate
    excessReadWorkPerRequest
    totalPhysicalReadWork
    hotspotConcentration
    correctnessRisk
    remediationComplexity
```

Example:

```text
P0: returns wrong data or cross-tenant leak.
P1: high-traffic user-facing query shape breaching p99 SLO and causing overload.
P2: expensive but rare query running in controlled background mode.
P3: opportunistic cost-reduction candidate.
```

When comparing two candidates, state the **business and resource criteria** driving the decision. Never let an arbitrary score override a correctness issue.

## 36. Extracting Query Shapes From Application Code

Application code usually knows best:

- Repository method or service operation.
- Endpoint and business intent.
- Conditionally constructed fields and predicates.
- Read/write consistency.
- Pagination.
- User/tenant authorization.
- Retry policy.
- Cache key/usage.
- Expected result size.

A strategy:

```text
1. Name operations by business intent.
2. Assign a static shape ID to each query branch.
3. Record safe parameter cohorts.
4. Record driver attempts and result counts.
5. Link to traces/server diagnostics when needed.
```

Do not rely solely on regex parsing of raw CQL/BSON strings; dynamically built queries can carry subtle semantics, sorting, and index paths.

## 37. Never Expose Data When Logging Queries

Avoid logging:

```text
SELECT users WHERE email="person@example.com"
paymentToken=...
tenantId=...
```

into public metrics, logs, or unguarded APM tools.

Instead log:

```json
{
  "operation": "users.by_email",
  "shapeId": "S-USER-EMAIL",
  "parameterTypes": ["string"],
  "tenantSizeBucket": "medium",
  "resultCount": 1,
  "durationMs": 12
}
```

For single-request investigations, use trace IDs and access-controlled redacted detail logs.

Also check:

- SQL/CQL/BSON bind parameters.
- Whether query plans include literal values.
- Driver exception messages.
- Sampled payloads.
- Slow query logs/stack traces.
- Regulatory retention limits.
- Multi-tenant access controls.

**Observability must never create a bigger security incident than the performance bug under investigation.**

## 38. MongoDB: Explaining Queries With `explain`

MongoDB exposes **query planner/execution stats** via `explain` and related tooling. Stage and field names vary across execution engines and versions; read the output corresponding to your exact version.

Example:

```javascript
db.orders.find(
  {
    tenantId: "T1",
    status: "PAID"
  },
  {
    orderId: 1,
    totalMinor: 1,
    createdAt: 1
  }
).sort({ createdAt: -1 }).limit(20)
 .explain("executionStats");
```

Inspect relevant fields:

```text
winningPlan / queryPlanner details
indexName
COLLSCAN / IXSCAN / FETCH / SORT or equivalent stages
nReturned
totalKeysExamined
totalDocsExamined
executionTimeMillis or related timing
```

Plans and stage names vary by version and topology. Never assume identical field names across all deployments.

## 39. MongoDB: An Expensive Access-Path Example

Suppose:

```text
Shape: orders.by_tenant_status_recent
Input: tenantId=T-large, status=PAID, sort=-createdAt, limit=20

Observed:
    nReturned         = 20
    totalKeysExamined = 250,000
    totalDocsExamined = 120,000
    sort/merge stage present
```

Signals to check:

1. Is the query using an appropriate compound index?
2. Which predicates run inside the index vs. after `FETCH`?
3. Is the sort satisfied by index order?
4. Is it routing across multiple shards?
5. Is `PAID` too common within this tenant?
6. Does the projection force extra document fetches?
7. Do other variants of the same shape pick different plans?
8. Can write workloads afford a new index?

Do not judge from a single `executionTimeMillis` reading, as warm caches, concurrency, data distribution, and background jobs fluctuate.

## 40. MongoDB: Compound Index Aligned to Query Shape

If the workload frequently runs:

```text
tenantId = ?
status = ?
ORDER BY createdAt DESC
LIMIT 20
```

a conceptual candidate index is:

```javascript
db.orders.createIndex(
  { tenantId: 1, status: 1, createdAt: -1 }
);
```

Before creating it, verify:

- Do other predicates alter the prefix?
- Does an equivalent index already exist under another name/order?
- Does the shard key force scattered routing?
- Do `collation` or field types prevent index matching?
- Does the query need extra fields for covering projections?
- Does the data model have many tenants with heavy skew?
- How will index builds impact production?
- How will write latency and storage change?

Optimization must not become "one index per query", because excessive indexes inflate write amplification and operational overhead.

## 41. MongoDB: Profiling/Slow Queries and Query Shapes

Observation sources can include:

- Database profiler/slow operation logs per configuration.
- Diagnostic/current operations.
- Query telemetry/query settings where supported by version.
- Explain plans with representative parameters.
- Index usage statistics/metrics.
- Driver command monitoring and application traces.
- Shard distribution and replication metrics.

Distinguish:

```text
slowms threshold:
    logs only operations exceeding the threshold.

Profiler sampling:
    does not represent full traffic when sampled.

Explain:
    illustrates one query's execution, not a full workload histogram.
```

Do not enable high-verbosity profiling on a busy production cluster without evaluating logging overhead, disk cost, access permissions, and performance impact.

## 42. Query Plans Change Without Application Code Changes

One shape `S` can shift plans because of:

- Changing cardinality or data distribution.
- Added or dropped indexes.
- Database upgrades or optimizer changes.
- Statistics or plan-cache eviction.
- Shard balancing.
- Query settings or hints.
- Collation, type, or predicate branch changes in code.
- Workload shifting from small tenants to large tenants.

This is **plan drift**.

Diagnosis:

```text
Shape S:
    Before plan = compound index seek, p99=40ms.
    After plan  = collection scan, p99=800ms.
```

Record **plan/access-path state alongside a deployment/schema-change timeline**, while avoiding the assumption that a plan fingerprint remains invariant across all DB versions.

## 43. DynamoDB: `Query` and `Scan` Differ Fundamentally

In DynamoDB, a `Query` uses a key condition aligned with the base table or an index. `Scan` reads broadly across the keyspace within the request bounds, often at high cost.

Conceptual example:

```text
Desired:
    List orders by tenantId + createdAt range.

Key design:
    PK = TENANT#T1
    SK = ORDER#<createdAt>#<orderId>
```

A `Query` on partition key plus sort-key range follows the designed access path.

Conversely:

```text
Scan all orders
Filter tenantId = T1
Limit 20
```

may read huge amounts of data before returning matching items, making it unsuitable for foreground traffic on large datasets.

**DynamoDB has no generic query optimizer that auto-discovers an index for arbitrary filters.** Data modeling and table/GSI access patterns dictate the access path.

## 44. DynamoDB: Key Conditions Differ From Post-Read Filters

A structural example:

```text
KeyConditionExpression:
    tenantId = :tenant AND begins_with(sortKey, :orderPrefix)

FilterExpression:
    status = :paid
```

Per API semantics, a `FilterExpression` runs **after items are read in the operation**. It does not push `status` into the key condition unless the index key includes `status`.

A response might report:

```text
Count        = 20
ScannedCount = 10,000
```

The gap warns that many items were read and then discarded.

Understand the nuances:

- `Count`/`ScannedCount` reflect the current response/page scope; if `LastEvaluatedKey` is present, the full query is not finished.
- Consumed capacity tracks data read under the capacity model, not just items surviving the filter.
- `ProjectionExpression` and index projections shape returned data and access design, but do not assume projections reduce consumed read cost proportionally.
- `Limit` sets page evaluation bounds, not "return exactly 20 matching items" when filters drop items.
- `Query` against a GSI has different consistency semantics than base table access; verify against your contract.

## 45. DynamoDB: Observing Access Paths With Access-Pattern Telemetry

A safe log:

```json
{
  "shape": "orders.by_tenant_status_recent",
  "operation": "Query",
  "target": "orders-by-tenant-index",
  "partitionRouting": "single-partition-key",
  "pagesFetched": 14,
  "countReturned": 20,
  "scannedCount": 5600,
  "consumedCapacityUnits": 82.5,
  "sdkAttempts": 2
}
```

Numbers are illustrative.

Useful metrics:

- `Query` vs. `Scan`.
- Target table/index.
- `ReturnedCount` / `ScannedCount`.
- Page count / `LastEvaluatedKey`.
- `ReturnConsumedCapacity` when enabled.
- Throttling and retry attempts.
- Capacity per table/GSI and hot partitions.
- Client elapsed time vs. service latency.
- Strong/eventual consistency mode per API call.
- Result payload bytes.

Do not track only `p99` while ignoring consumed capacity; a 50ms query burning high RCUs will trigger throttling as RPS scales.

## 46. DynamoDB: GSIs Help Reads but Complicate Cost and Freshness

A GSI structured as:

```text
GSI PK: TENANT#T1#STATUS#PAID
GSI SK: createdAt
```

can serve a specific shape efficiently.

Trade-offs:

- GSIs require capacity and storage to stay updated.
- Propagation delay affects read-your-writes.
- Filters and projections must be designed purposefully.
- Item writes/updates can fan out to multiple indexes.
- Partition skew/hot status keys can still occur.
- GSI queries do not offer strongly consistent reads like base table accesses.
- Backfills/migrations require checks for missing/duplicate entries and lag.

If a business rule requires verifying inventory, an eventual index must never replace an authoritative conditional write just for read speed.

## 47. Cassandra/ScyllaDB: Queries Are Modeled Around Partitions and Clustering

A table:

```sql
CREATE TABLE orders_by_customer (
    tenant_id text,
    customer_id text,
    created_at timestamp,
    order_id text,
    status text,
    amount_minor bigint,
    PRIMARY KEY (
      (tenant_id, customer_id),
      created_at, order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC, order_id ASC
);
```

An access pattern:

```sql
SELECT order_id, created_at, status, amount_minor
FROM orders_by_customer
WHERE tenant_id = ?
  AND customer_id = ?
LIMIT 20;
```

reads one partition and a bounded slice of clustering rows.

Yet if the application asks:

```text
All PAID orders across all customers,
sorted by created_at.
```

this table does not automatically provide a fast direct access path just because CQL looks like SQL.

In wide-column NoSQL, **data models/tables are designed per query**, making query-shape grouping a direct input to table design.

## 48. Cassandra/ScyllaDB: Costly Partition-Range Reads

A shape:

```text
customerOrders.recent
```

may fly for customers with hundreds of rows yet crawl for a tenant/customer holding millions of rows in one partition.

Causes may include:

- Large partitions.
- Wide clustering scans.
- Tombstones.
- Oversized rows/pages.
- SSTable overlap/compaction backlog.
- Coordinator/replica read amplification.
- Replica/consistency wait.
- Cross-DC network latency.
- Driver paging overhead across many pages.

Hence add cohorts:

```text
partitionSizeBucket=SMALL/MEDIUM/LARGE
tombstoneDensityBucket=LOW/HIGH
pageCountBucket=1/2-10/>10
```

Never assume all requests of the same shape incur the same cost.

## 49. `ALLOW FILTERING` Is Not a General Indexing Solution

In CQL, allowing filtering or using a particular secondary index may be valid depending on engine, version, and schema, yet it **does not automatically turn a query into an efficient partition-key lookup**.

Example:

```text
SELECT ... WHERE status='PAID'
```

If the schema lacks a matching access path, the engine may scan/filter large amounts of data or require a dedicated table/read model.

Design direction:

```text
orders_by_customer
orders_by_tenant_status
orders_by_show_recent
```

Each table/partition serves a planned query family accounting for:

- Partition-key cardinality/skew.
- Clustering order.
- Time bucketing.
- TTLs/tombstones.
- Denormalization cost.
- Consistency across multiple views.
- Backfill and delete propagation.

Do not create unbounded tables for every filter combination; rank shapes by workload and cost.

## 50. CQL Tracing and Diagnostics

Observability sources can include:

- Driver metrics: request latency, speculative execution, retries, connection/pool state.
- Sampled or targeted query tracing for specific requests.
- Node/table metrics and partition/compaction/tombstone statistics.
- Version-appropriate slow-query/trace tooling.
- `nodetool`/Scylla monitoring tools.
- System tracing tables where configured and supported.

Keep in mind:

- Query tracing carries overhead; never enable broadly on busy clusters.
- One trace can emit many coordinator/replica events.
- Timeouts on conditional/LWT queries carry distinct outcome semantics.
- CQL `SELECT` page size, consistency level, and partition routing must be noted.
- If latency comes from cross-DC networking, adding indexes won't fix it.
- Per-table metrics cannot distinguish shapes sharing one table; tie back to the application operation name.

## 51. Redis: No MongoDB-Style Query Planner

Redis uses command-level access patterns:

```text
GET key
MGET keys...
HGET hash field
HMGET hash fields...
HGETALL hash
LRANGE list start stop
ZRANGE ...
SCAN cursor
KEYS pattern
EVAL script ...
```

Cost depends on:

- Command complexity and collection size.
- Number of keys, fields, or elements.
- Payload bytes.
- Client serialization/deserialization.
- Number of round trips.
- Pipelining/batching.
- Lua script execution.
- Hot keys/slots.
- Redis server CPU/event loop, memory, and network.
- Replication/persistence/failover behavior.

For instance, `HGETALL` on a huge hash reads and serializes hundreds of thousands of fields when the business logic needs only two; `HMGET` or a field-level design can be much cheaper if appropriate.

## 52. Redis: `SLOWLOG` Does Not Capture Full Latency

Redis offers tools such as `SLOWLOG`, command statistics, and latency monitoring depending on version and configuration.

Distinguish:

```text
Redis command execution time
    != Java client end-to-end latency.
```

A fast server `GET` can still be slow end-to-end due to:

- Connection acquisition.
- TLS/network RTT.
- Large response payloads.
- Client CPU/deserialization.
- Pool saturation.
- Retries/reconnects.
- Cluster redirections.
- Load balancer/proxy hops.
- Hot-slot queuing.

`SLOWLOG` focuses on **server-side command execution time**, excluding network transfer and application queuing.

`MONITOR` or verbose profiling can add heavy overhead and expose data; use only within safe bounds.

## 53. Redis: Avoid Keyspace-Wide Operations on the Foreground Path

Dangerous on a large keyspace:

```text
KEYS order:*
```

Scanning the entire keyspace can block other commands depending on topology.

`SCAN` iterates incrementally, yet:

- It does not turn a full keyspace scan into a point lookup.
- It can yield duplicates or miss keys modified during iteration per documented semantics.
- Batch size, concurrency, cursors, and rate must be bounded.
- It is unsuitable as the primitive for a high-speed online search endpoint without a proper index.

For order listings, it is usually far better to **maintain a per-tenant/customer index, set, or sorted set** with a designed lifecycle and clear consistency model.

## 54. Cost of Cache Misses and Negative Lookups

A shape:

```text
profile.by_user_id
```

can take two execution paths:

```text
A. Redis HIT -> 2ms
B. Redis MISS -> NoSQL source -> 70ms
```

During a TTL expiry wave, `cache_miss_ratio` spikes:

```text
100,000 GET/s
95% hit -> 5,000 source GET/s

100,000 GET/s
50% hit -> 50,000 source GET/s
```

Same query shape, same endpoint, yet origin database load jumps 10×.

Group additionally by:

```text
cacheStatus = HIT / MISS / BYPASS
sourceReadPath = PRIMARY / REPLICA / INDEX / PROJECTION
```

**A low cache hit rate is a hypothesis**; cross-check hit/miss counts, origin QPS, and server metrics before changing TTLs.

## 55. Diagnosing Query Plans Over Time

A query shape shifts:

```text
T0:
    p99 45ms
    index examined 80
    docs examined 20

T1:
    p99 900ms
    index examined 200000
    docs examined 120000
```

Questions to ask:

1. Did data size or cardinality change?
2. Was a new code path or predicate enabled?
3. Was an index missing, hidden, or dropped?
4. Did plan/optimizer behavior change?
5. Did the query route to a different shard?
6. Did a larger tenant/customer appear?
7. Did `limit` or time-range parameters widen?
8. Did cache or replica routing change?
9. Is a background index build or compaction running?
10. Did driver retry or timeout config change?

A **deployment timeline** correlating app versions, schema/index versions, DB upgrades, and incidents speeds up regression triage.

## 56. Building an Actionable "Query Inventory"

Example table:

| Shape | Purpose | Access expectation | Current path | Priority owner |
| --- | --- | --- | --- | --- |
| `orders.by_id` | Order details | Primary key | Key lookup | Orders |
| `orders.by_tenant_status_recent` | Order list | Partition+compound index | Abnormal full scan/fan-out | Orders |
| `inventory.reserve` | Reserve stock | Conditional keyed write | Hot key/CAS | Inventory |
| `catalog.search` | Search | Search projection/index | Index + large post-filter | Catalog |
| `dashboard.summary` | Reporting | Materialized summary | Many point reads | Analytics |

An inventory should record:

- Definition/fingerprint version.
- Expected access path.
- SLO and correctness contract.
- Observed metrics and representative explain/trace.
- Index/schema dependencies.
- Owner.
- Change history.
- Known parameter cohorts.
- Remediation plan.

Never require teams to paste raw query literals into this manifest.

## 57. Java: Attaching Static Shapes at the Repository Layer

Java 17 example:

```java
public enum QueryShape {
    ORDER_GET_BY_ID,
    ORDER_LIST_BY_CUSTOMER_RECENT,
    ORDER_LIST_BY_TENANT_STATUS,
    INVENTORY_RESERVE_CAS,
    CATALOG_SEARCH_FILTERED
}

public record QueryDescriptor(
        QueryShape shape,
        String targetStore,
        String accessScope,
        String consistency,
        String parameterCohort
) {
}
```

Repository:

```java
public List<Order> findPaidOrders(
        String tenantId, PageCursor cursor) {

    QueryDescriptor descriptor = new QueryDescriptor(
        QueryShape.ORDER_LIST_BY_TENANT_STATUS,
        "orders",
        "TENANT",
        "READ_CONTRACT_V1",
        tenantSizeBucket(tenantId)
    );

    return telemetry.measure(
        descriptor,
        () -> performNoSqlQuery(tenantId, cursor)
    );
}
```

`telemetry`, `Order`, `PageCursor`, and adapters here are abstractions rather than a complete program. Core point: **operation identity comes from controlled code**, not from tenant names or literal queries.

## 58. Java 17: A Simple Shape-Aggregation Demo

The following example compiles standalone on Java 17. It aggregates samples by **static shape name**, counting calls, total duration, records examined, and records returned. It illustrates the **basis of cost attribution**, not a production histogram/observability system.

```java
import java.util.*;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.LongAdder;

public final class QueryShapeStatsDemo {

    enum Shape {
        ORDER_BY_ID,
        ORDERS_BY_TENANT_STATUS,
        CATALOG_FILTERED_SEARCH
    }

    static final class Stats {
        final LongAdder calls = new LongAdder();
        final LongAdder elapsedNanos = new LongAdder();
        final LongAdder examined = new LongAdder();
        final LongAdder returned = new LongAdder();
        final LongAdder errors = new LongAdder();

        void add(
                long durationNanos,
                long recordsExamined,
                long recordsReturned,
                boolean error) {

            calls.increment();
            elapsedNanos.add(durationNanos);
            examined.add(recordsExamined);
            returned.add(recordsReturned);
            if (error) {
                errors.increment();
            }
        }
    }

    static final class Collector {
        private final Map<Shape, Stats> byShape =
                new ConcurrentHashMap<>();

        void record(
                Shape shape,
                long durationNanos,
                long examined,
                long returned,
                boolean error) {

            byShape.computeIfAbsent(shape, k -> new Stats())
                   .add(durationNanos, examined, returned, error);
        }

        void report() {
            byShape.forEach((shape, stats) -> {
                long count = stats.calls.sum();
                double meanMs = stats.elapsedNanos.sum()
                        / (double) Math.max(1, count)
                        / 1_000_000.0;

                double amplification = stats.examined.sum()
                        / (double) Math.max(1, stats.returned.sum());

                System.out.printf(
                    "%s calls=%d errors=%d meanMs=%.2f " +
                    "examined=%d returned=%d observedAmp=%.1f%n",
                    shape,
                    count,
                    stats.errors.sum(),
                    meanMs,
                    stats.examined.sum(),
                    stats.returned.sum(),
                    amplification
                );
            });
        }
    }

    public static void main(String[] args) {
        Collector collector = new Collector();

        for (int i = 0; i < 1000; i++) {
            collector.record(
                Shape.ORDER_BY_ID,
                2_000_000,
                1, 1, false);
        }

        for (int i = 0; i < 30; i++) {
            collector.record(
                Shape.ORDERS_BY_TENANT_STATUS,
                400_000_000,
                50_000, 20, false);
        }

        collector.record(
            Shape.CATALOG_FILTERED_SEARCH,
            900_000_000,
            300_000, 20, false);

        collector.report();
    }
}
```

**Technical limitations:**

- `LongAdder` provides near-concurrent counters without multi-field atomic snapshots.
- No p95/p99 histograms, sampling, time windows, or per-cohort tags.
- Samples assume a `recordsExamined` unit, whereas each NoSQL engine defines work differently.
- `observedAmp` divides summed numerator by summed denominator rather than averaging per-request amplification.
- Does not separate retried attempts; tracking logical vs. physical requires recording both.
- Lacks alerts, trace IDs, persistence, and security controls.
- In production, use standardized metric libraries, histograms, and traces rather than copying this toy collector.

## 59. Java: Measure Time Without Equating It to Server Cost

A simple wrapper:

```java
long started = System.nanoTime();

try {
    return repository.loadOrders(query);
} finally {
    long elapsedNanos =
            System.nanoTime() - started;

    metrics.recordClientLatency(
        "orders.by_tenant_status",
        elapsedNanos);
}
```

This is **client-observed repository latency**, which can include pool wait, network, and retries.

If the driver or database reports `serverExecutionTime`, `docsExamined`, or `consumedCapacity`, record those metrics **separately**. Never label `elapsedNanos` as `dbCpuTimeNanos`.

Also avoid:

```text
metrics.tag("orderId", orderId)
metrics.tag("query", rawBsonJson)
```

due to cardinality explosion and sensitive-data exposure.

## 60. Java/OpenTelemetry: Suggested Trace Attributes

A conceptual span schema:

```text
db.system.name              = "mongodb"
db.namespace                = "shop.orders"
db.operation.name           = "find"
db.query.shape              = "orders.by_tenant_status_recent"
db.query.shape_version      = "3"
db.access.route_class       = "targeted"
db.access.path_class        = "IXSCAN_FETCH_SORT"
db.response.returned_count  = 20
db.response.examined_count  = 28000
db.client.attempt           = 2
db.client.cache_status      = "MISS"
db.consistency.class        = "session"
```

Field names are **suggestions**, not a claim that all belong to current official OpenTelemetry semantic conventions. In implementation, follow official conventions for your version and use a custom namespace for app-specific attributes.

A span carrying a trace ID does not prove source queries are sampled exhaustively; pair aggregate metrics with sampled traces.

## 61. When Should You Capture `explain` or a Query Plan?

Capture plans when:

- A shape exhibits abnormal read amplification.
- p99 climbs alongside CPU/I/O.
- Plan drift follows a deploy or index change.
- One shape behaves very differently across parameter cohorts.
- A new query is about to enter production.
- You want proof an index/schema fix reduced scanned work.
- A hot shard shows heavy load unexplained by RPS.

Avoid:

- Running full `explain` on every production request.
- Running `executionStats` on a very expensive scan without bounds or approval.
- Forgetting to substitute representative bind parameters.
- Concluding from a single `explain` on a 100-row dataset.
- Treating a query plan as proof of business correctness.

`explain` is **diagnostic evidence for an access path**, not a substitute for load testing and data reconciliation.

## 62. Workflow for Investigating a Slow Query

A practical sequence:

```text
1. Identify the concrete SLO/symptom.
2. Filter by business endpoint and database operation.
3. Group by stable query shape.
4. Rank by frequency × cost + SLO violations.
5. Slice by cohorts (tenant size, range, page depth, hot keys).
6. Inspect representative sampled traces per cohort.
7. Separate queue/network/client time from server execution.
8. Selectively capture access paths, explain plans, and metrics.
9. Confirm root cause via data shape, indexes, and shard topology.
10. Propose a candidate fix along with its write/storage cost.
11. A/B benchmark under matching workload and consistency.
12. Roll out via canary and monitor for regressions and freshness impact.
```

Never start with `createIndex()` before confirming the request is actually suffering a scan.

## 63. End-to-End Walkthrough Scenario: Paid Orders List

Business endpoint:

```http
GET /v1/orders?tenantId=T1&status=PAID&limit=20&sort=-createdAt
```

Application view:

```text
shapeId = orders.by_tenant_status_recent
expected rows = 20
caller SLO p99 <= 200ms
```

Assumptions:

```text
Traffic: 8,000 calls/minute.
Large-tenant p99: 900ms.
Small-tenant p99: 45ms.
```

Trace of one large-tenant request:

```text
API duration: 980ms
Pool wait:    20ms
DB duration:  880ms
Serialize:    10ms
Other:        70ms
```

DB plan/access telemetry:

```text
Targeted shards: 8
Index entries examined: 300000
Documents fetched:      150000
Returned:                   20
```

This points strongly to **access path + fan-out**, not the connection pool.

## 64. Formulating a Falsifiable Hypothesis

Hypothesis:

> Large-tenant queries are slow because the `status` predicate and `createdAt` sort are not served efficiently by the current index; the engine scans many candidates across multiple shards and then sorts/merges.

To test:

- Inspect existing indexes and the actual winning plan.
- Compare small vs. large tenant cohorts.
- Compare `keysExamined`, `docsExamined`, and `nReturned`.
- Check targeted shard count and router merges.
- Test a candidate index/schema in staging.
- Check `status=PAID` selectivity.
- Hold `limit`, projection, read consistency, and dataset equivalent.
- Compare CPU and write amplification after the index change.

If observed scans are low and server execution is only 10ms, the hypothesis is falsified; return to traces to check queues, networking, or locks.

## 65. Candidate Fixes for This Scenario

**A. Compound index aligned with prefix/filter/sort**

```text
tenantId + status + createdAt DESC
```

Can reduce examined candidates if engine and shard topology align.

**B. Read model / query-specific collection**

```text
orders_by_tenant_status_recent
```

Useful when low latency/fan-out cannot be met by an index on the origin; trades off denormalization, CDC, and freshness management.

**C. Adjust shard/partition key**

If all queries scope by tenant while data spreads across many shards, reconsider data placement. This is a major architectural change carrying hotspot and migration risks.

**D. Keyset pagination**

Replace deep offsets with a cursor on `createdAt + orderId`.

**E. Projection and fields**

Trim fetched/returned bytes if the UI needs only a few fields, preserving privacy and consistency.

**F. Rate-limit expensive admin filters**

When ad-hoc reporting cannot index every combination, run it as an async/quota-bounded reporting workload.

Never apply every fix at once; choose based on evidence and trade-offs.

## 66. How to Measure Before and After?

A verification checklist:

| Condition | Before | After |
| --- | --- | --- |
| Data distribution | Same | Same or equivalent replay |
| Query shape | Same | Same |
| Filter/projection/sort | Same | Same |
| Consistency/durability | Same | Same |
| Cache state | Documented | Equivalent |
| Query mix/concurrency | Same | Same |
| Parameter cohorts | Small/large/hot | Same proportions |
| Query result correctness | Baseline | Compare outputs/invariants |
| Explain/path metrics | Recorded | Recorded |
| p95/p99 + throughput | Recorded | Recorded |
| Write cost + index size | Recorded | Recorded |
| Background jobs | Recorded | Recorded |

If you change **schema, workload, and cache hit ratio simultaneously** and claim p99 improved, you cannot tell which change caused the difference.

## 67. Example of a Quality Change Report

Hypothetical example:

```text
Shape:
    orders.by_tenant_status_recent (S-001)

Before:
    8,000 calls/minute
    large-tenant p99 = 900ms
    examined median = 50,000
    fan-out median = 8 shards
    returned median = 20

Change:
    compound index candidate
    query projection narrowed
    rollout canary 5% -> 25% -> 100%

After:
    large-tenant p99 = 120ms
    examined median = 35
    fan-out still = 8 shards
    returned median = 20

Cost:
    index storage increased
    write p99 +7%
    no change to query semantics
    read-model freshness unchanged
```

The conclusion may be that **the index solved scan cost but not fan-out**, leaving routing/data placement as the next optimization lever. Numbers are illustrative, not real measurements.

## 68. Never Relax Consistency to Speed Up a Payment Query

A query:

```text
GET /payments/P-501/status
```

may be slow because it must read from the authoritative source under a strong consistency contract. Switching to an eventual cache might trim p99 while causing:

```text
Payment source = CAPTURED
Cache = PENDING
```

If the API promises immediate authoritative status, this is a **change to the correctness contract**, not an equivalent optimization.

Accept a read model or cache only when:

- The freshness promise is explicitly redefined.
- The UI surfaces non-authoritative/pending freshness clearly.
- Workflows make no financial decisions on stale data.
- A source-backed status path exists for critical checks.

**An optimization plan must preserve business invariants, not just reduce read duration.**

## 69. Never Estimate Total Cost From Returned Document Count Alone

Two queries:

```text
Query A:
    returned = 10
    examined = 10

Query B:
    returned = 10
    examined = 1,000,000
```

Both return 10. Logging only API `response.items.length=10` erases the cost difference.

Similarly, a `NOT_FOUND` result can be very expensive if the database scans many partitions looking for a nonexistent item.

Track:

```text
returnedCount
examinedCount or readUnits
pagesFetched
bytesRead
partitionsTouched
```

where the engine supports them, to catch **expensive negative queries**.

## 70. "Cheap" Read Queries That Retry Repeatedly

A point `GET` has:

```text
1 logical request
3 driver attempts
2 redirects
1 successful result
```

The server handles multiple physical requests even though the repository logged one call.

When ranking shapes, include:

```text
logicalQueriesPerSecond
physicalDbAttemptsPerSecond
attemptsPerLogicalQuery
retriesDueToTimeout/Throttling
```

If `attemptsPerLogicalQuery` rises, investigate why before adding replicas or indexes. **Retry amplification can be both a symptom and a cause of overload.**

## 71. The Slowest Query Is Not Always the Most Expensive Overall

Three cases:

```text
A: 10ms × 1,000,000/day
B: 3s × 10/day
C: 500ms × 100,000/day
```

A accumulates large total observed duration due to volume; B hurts a handful of foreground/reporting calls; C is both frequent and slow.

Prioritization should ask:

- Which shape consumes the most **total consumed capacity**?
- Which shape drives the most **SLO violations**?
- Which shape pushes a hot shard into throttling?
- Which shape triggers **correctness/unknown-outcome timeouts**?
- Which shape has a low-risk, easy fix?
- Which shape runs offline only and can be rescheduled?

**Do not optimize whatever tops the slow log by latency without workload frequency.**

## 72. Formula for Total Work by Shape

A rough index:

\[
W_s = N_s \times \overline{C_s}
\]

Where:

- \(N_s\): executions of shape \(s\) in the measurement window.
- \(\overline{C_s}\): average per-execution cost in the chosen unit.

Example:

```text
Shape A:
    100,000 calls
    12 RCU each
    => 1,200,000 consumed units

Shape B:
    200 calls
    400 RCU each
    => 80,000 consumed units
```

Here A consumes far more capacity even though B is costlier per call. This is a prioritization heuristic; for engines with specific billing/capacity models, measure real cost and read/write mix.

Never add DynamoDB RCUs and MongoDB CPU-ms into an undefined "universal cost unit".

## 73. Measure by Phase During Traffic Bursts

A shape may exhibit:

```text
Steady:
    cache HIT 95%
    p99=20ms

Burst:
    cache HIT 20%
    p99=1000ms

Recovery:
    cache HIT 90%
    p99=80ms
```

Aggregating over the whole day hides the burst.

Track per-phase or windowed metrics:

- Offered vs. completed QPS.
- Cache hit/miss.
- Source query shape counts.
- Scanned/returned ratio.
- Query-plan/cohort distribution.
- Queue wait.
- Per-shard hotspots.
- Retries.
- Projection freshness.

**Query-shape rankings can flip completely during flash sales or rebuilds**, so never rely solely on daily averages.

## 74. Incident Runbook for Abnormal p99 Spikes

### Phase A — Scope

1. Identify affected APIs, users, and breached SLOs.
2. Record start time, affected regions, and tenant tiers.
3. Separate connection, pool, storage, and read-model lag errors.
4. Group DB requests by stable query shape.
5. Rank by count, p99, slow-count, and total consumed work.
6. Check whether traffic generator/workload mix shifted.

### Phase B — Locate the Access Path

7. Slice by large/small and hot/cold parameter cohorts.
8. Inspect representative traces for both fast and slow cases.
9. Inspect indexes, partition routing, and fan-out.
10. Observe scanned/returned, read units, pages, and bytes.
11. Check plan drift, slow queries, and engine profiler output.
12. Separate wait time from server execution.

### Phase C — Form Hypotheses

13. Check for missing or misordered indexes.
14. Check for post-read filters or expensive sorts.
15. Check for deep pagination.
16. Check for hot partitions or large partitions.
17. Check for cache miss storms.
18. Check for N+1 calls and retry amplification.
19. Check compaction, GC, replication, and CDC.
20. Cross-check deploy, schema, index, and DB timelines.

### Phase D — Test a Safe Fix

21. Pick one change falsifiable by metrics.
22. Verify semantics and authorization remain unchanged.
23. Benchmark in staging with representative data shapes.
24. Compare p95/p99, work cost, and write amplification.
25. Assess impact on freshness, index builds, and storage.
26. Roll out canary with explicit rollback criteria.

### Phase E — Post-Rollout Verification

27. Compare matching shapes/cohorts before and after.
28. Check the full workload and hot tenants.
29. Monitor for regressions on other write paths.
30. Verify query results, pagination, and deletes.
31. Monitor error rates, retries, and timeouts.
32. Update the query inventory and runbook.
33. Document residual risks if scans or fan-out remain.

## 75. Common Misconceptions

**"The slowest query is always the top one to fix."** Not necessarily; consider frequency, business impact, and total resource cost.

**"Same URL means same query."** No; optional filters, sorts, and pagination create distinct shapes.

**"Same shape means same plan and cost."** No; parameter skew, data distribution, and topology can differ.

**"Hashing the raw query makes a good fingerprint."** Literals create unbounded groups and may leak PII.

**"Stripping all literals is enough."** You can lose IN-list size, range direction, sort order, and limits that alter cost.

**"Using an index means the query is optimal."** It may still scan huge index ranges, `FETCH` many docs, or `SORT`.

**"`nReturned=20` means the database read only 20."** It may have scanned hundreds of thousands of candidates.

**"`FilterExpression` cuts consumed read cost like a key condition."** No; understand read-before-filter semantics.

**"Scans are always wrong."** Properly bounded batch/offline scans can be valid.

**"Multi-shard queries are always poor performance."** Acceptable for global search if required, though fan-out must be measured.

**"Just add shards to fix a hot key."** A single key or invariant still bottlenecks on one owner.

**"Slowlog latency equals user latency."** Network, pool wait, retries, and serialization can dominate.

**"Sampled traces reveal the most frequent query."** Sampling bias can invert rankings.

**"Averaging per-minute p99 gives hourly p99."** Mathematically invalid for histograms.

**"Read optimizations carry zero write cost."** Indexes and denormalized views require write maintenance.

**"Dropping consistency for lower latency is the same benchmark."** The correctness contract changed.

**"Query plans tested on a few hundred rows represent production."** They miss cardinality, skew, and compaction.

**"A `tenantId` metric label speeds debugging."** It risks cardinality explosion and security exposure.

**"Queries returning `NOT_FOUND` are cheap."** Negative queries can scan vast amounts of data.

**"A slow query shape has only one cause."** Scans, pool wait, networking, and cache misses can stack.

## 76. Hands-On Exercise 1: Creating Query Fingerprints

Given four commands:

```javascript
// A
db.orders.find({tenantId:"T1",status:"PAID"})
         .sort({createdAt:-1}).limit(20);

// B
db.orders.find({tenantId:"T2",status:"PAID"})
         .sort({createdAt:-1}).limit(20);

// C
db.orders.find({tenantId:"T1",status:"PAID"})
         .sort({createdAt:1}).limit(20);

// D
db.orders.find({tenantId:"T1",status:{$in:["PAID","FAILED"]}})
         .sort({createdAt:-1}).limit(100);
```

Requirements:

1. Should A and B share the same shape?
2. Does C need a distinct shape?
3. How does D differ in operator, IN-size, and limit?
4. Propose a canonical descriptor for each group.
5. If tenant T2 is 1,000× larger than T1, which cohort surfaces it?
6. Name two fields that must never become metric labels.

Hint: `sort direction`, predicate operators, and limit buckets matter; specific tenant IDs must not become high-cardinality labels.

## 77. Hands-On Exercise 2: Distinguishing Scans From Post-Filters

A query returns:

```text
examined = 250000
returned = 25
duration = 800ms
```

Requirements:

- Compute the examined/returned ratio.
- List ways it can arise: collection scan, wide index scan, post-filter, fan-out.
- Which extra metrics distinguish them?
- Why is a single duration measurement insufficient?
- If the same query on a small tenant has `examined=30`, what do you conclude about parameter skew?
- Propose an index, partitioning, or query-rewrite hypothesis to test.

## 78. Hands-On Exercise 3: DynamoDB Read Cost

Two access patterns:

```text
A:
    Query base table with PK=TENANT#T1 and SK range.
    Count=20, ScannedCount=22, pages=1.

B:
    Query a broad tenant partition.
    Filter status=PAID after read.
    Count=20, ScannedCount=8000, pages=40.
```

Explain:

1. Why do both return 20 items yet differ dramatically in cost?
2. Does `FilterExpression` avoid reading discarded items?
3. When should you design a GSI or a separate read model?
4. Which contract can GSI freshness affect?
5. Why check consumed capacity and throttling?
6. If B runs only nightly, can a bounded scan be acceptable?

## 79. Hands-On Exercise 4: Cassandra Large Partitions

A table has PK `(tenantId, customerId)` and clustering `createdAt DESC`. One customer owns 5 million orders.

Requirements:

- List symptoms of a large/hot partition.
- Distinguish a first-page query from a full history export.
- Measure page counts, tombstone scans, partition sizes, and coordinator latency.
- Propose time bucketing while still serving recent queries.
- Analyze risks of paging across multiple buckets.
- Check correctness for time-range queries under concurrent writes.

## 80. Hands-On Exercise 5: Slow Redis in the App, Invisible in `SLOWLOG`

Symptoms:

```text
Java GET elapsed: 600ms.
Redis server command time: <1ms.
```

Inspect:

- Driver connection pool.
- Network RTT/TLS.
- Client deserialization.
- Retries/reconnects.
- Cluster `MOVED`/`ASK` redirections.
- Large response payloads.
- JVM GC.
- Application queue waits.
- Hot keys/slots and Redis `commandstats`.

Explain why adding a MongoDB index will not fix this symptom.

## 81. Hands-On Exercise 6: Prioritizing Optimizations

Given:

```text
Shape A:
    300,000 calls/hour, mean server 10ms, p99 60ms.

Shape B:
    4,000 calls/hour, mean server 500ms, p99 2s.

Shape C:
    50 calls/hour, mean server 10s, offline reports.
```

Requirements:

1. Compute total observed server duration for each shape.
2. Propose a priority order based on total resource pressure.
3. Propose a priority order based on foreground p99 SLOs.
4. What data is still missing to make a final decision?
5. If B hits 8 shards per call, how does that change the ranking?
6. If 30% of A's requests retry 3 times, what else must be counted?

## 82. Hands-On Exercise 7: Designing a Query-Shape Dashboard

Design a minimal dashboard including:

```text
shapeId
logicalCallsPerSecond
physicalAttemptsPerSecond
p50/p95/p99
errorsByClass
examinedCount / returnedCount
serverCostUnits
cacheHitMiss
partitionFanout
planAccessClass
tenantSizeBucket
```

Requirements:

- Do not use raw queries/literals as labels.
- Include charts by phase and deployment annotations.
- Link safely to sampled traces.
- Separate index paths from queue waits.
- Include alerts for SLO violations and total cost.
- Include markers for query plan drift.
- Include owner and remediation notes.

## 83. Query Observability Test Matrix

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| T01 | Same shape, different IDs | One shape group, not one group per ID |
| T02 | Different sort direction | Not conflated if access path differs |
| T03 | IN-list 2 vs. 5,000 | Cohort/cardinality signal present |
| T04 | Small vs. large tenant | Skew cohort captured |
| T05 | Same shape, different plan | Plan drift visible |
| T06 | Indexed query vs. scan | Examined/returned and path class differ |
| T07 | Empty result with large scan | Negative query cost not ignored |
| T08 | Shard targeting 1 vs. 16 | Fan-out and network visible |
| T09 | Cache HIT vs. MISS | Origin QPS separated |
| T10 | Driver retry x3 | Logical vs. physical attempts kept separate |
| T11 | Pool wait 300ms, server 5ms | Not misdiagnosed as scan |
| T12 | Deep offset page | Pagination cost measured |
| T13 | Large CQL partition | Row/page/tombstone signals |
| T14 | DynamoDB post-filter | `Count`/`ScannedCount`/capacity accurate |
| T15 | Redis `HGETALL` large hash | Payload/command cost clear |
| T16 | Slowlog sampling bias | Raw event counts not treated as frequency |
| T17 | Profiling enabled | Overhead/privacy controlled |
| T18 | New index | Read p99 improves, write impact measured |
| T19 | Cross-tenant query | No payload or data leakage |
| T20 | CDC read projection | Freshness not overlooked |
| T21 | Offline batch scan | Not mistaken for foreground query |
| T22 | Hot key writes | CAS/contention tracked instead of index scan |
| T23 | Database failover | Retries and uncertainty separated |
| T24 | Query shape version rollout | Trends remain comparable |
| T25 | Query results before/after fix | Business semantics preserved |
| T26 | Large load burst | Per-phase rankings remain meaningful |
| T27 | Mixed query plans after upgrade | Plan/cohort breakdown available |
| T28 | Generator overload | Capacity not misstated |

## 84. Acceptance Criteria for the Diagnostic System

| ID | Criterion | Verification |
| --- | --- | --- |
| AC-01 | Query shapes stable, free of literal PII | Fingerprint tests |
| AC-02 | Shapes distinguish predicates/operators/sort/projection | Unit tests |
| AC-03 | Cohorts cover skew/limit/range | Integration metrics |
| AC-04 | Logical operations linked to DB commands | Traces |
| AC-05 | Physical retries not counted as logical calls | Counting tests |
| AC-06 | Client/queue/server latencies measured separately | Trace inspection |
| AC-07 | p95/p99 and sample counts tracked per shape | Metric histograms |
| AC-08 | Profiler sampling disclosed | Config/report audit |
| AC-09 | Examined/returned or cost proxy tracked | Driver/DB diagnostics |
| AC-10 | Routing/fan-out tracked | Shard diagnostics |
| AC-11 | Scans distinguished from index/key lookups | Explain/access tests |
| AC-12 | DynamoDB filter cost interpreted accurately | Query response tests |
| AC-13 | CQL partition/paging/tombstone load measured | Wide-column tests |
| AC-14 | Redis command vs. client latency separated | Network/pool tests |
| AC-15 | Cache HIT/MISS effect on rankings identified | Burst tests |
| AC-16 | Plan drift alerted | Schema/deploy tests |
| AC-17 | Query cost ranked by frequency × cost | Dashboard review |
| AC-18 | Foreground SLO violations prioritized separately | Triage drills |
| AC-19 | Changes preserve consistency and invariants | Functional tests |
| AC-20 | Before/after maintain workload and data distribution | Benchmark plan |
| AC-21 | New indexes measure write/storage overhead | Load tests |
| AC-22 | Read models have freshness SLOs | CDC lag tests |
| AC-23 | Tenant scope and log redaction enforced | Security review |
| AC-24 | Query inventory has owner and access expectations | Documentation |
| AC-25 | Production profiling overhead bounded | Ops runbook |
| AC-26 | Incidents capture evidence and rollback plans | Retrospective |
| AC-27 | No context-free "scans are bad" declarations | Architecture review |
| AC-28 | Never treat a single `explain` as a full benchmark | Performance methodology |

## 85. Query Shape Diagnosis Report Template

```markdown
# Query Shape Investigation

## Scope
- Business operation:
- Query shape ID/version:
- Data store, version, cluster topology:
- Time window, sampling method:
- Traffic/tenant/data cohorts:

## Symptoms
- User-facing SLO violation:
- Logical QPS and physical attempts:
- p50/p95/p99 latency:
- Errors and retries:
- Impacted users/tenants:

## Access path
- Expected path:
- Actual route/index/scan:
- Examined/returned or consumed capacity:
- Partition/shard fan-out:
- Cache hits/misses:
- Pool/network/server split:
- Representative explain/trace:

## Hypothesis
- Likely cause:
- Competing explanations:
- Evidence that would falsify hypothesis:

## Proposed change
- Query/index/schema/routing adjustment:
- Expected resource cost improvement:
- Write/storage/freshness trade-offs:
- Correctness and security constraints:

## Validation
- Matching workload/cohorts:
- Before/after latency and resource cost:
- Write amplification impact:
- Result equality / invariant tests:
- Canary and rollback thresholds:

## Decision
- PASS / FAIL / INCONCLUSIVE:
- Residual risks:
- Owner and follow-up:
```

This report turns "the database is slow" into an **evidence-backed, actionable conclusion**.

## Conclusion

**Grouping queries by shape and identifying expensive access paths** takes NoSQL observability from high-level averages straight to the source of load. Start with a **stable query shape/fingerprint**: keep predicate operators, sorts, projections, pagination, and consistency while omitting raw literals and per-user/tenant metric labels. Next, separate **logical queries**, **parameter cohorts**, **physical access paths**, and **driver attempts** to see how one shape behaves differently across datasets and topologies.

Real cost is more than latency. A query may scan 100,000 records to return 20, fan out across shards, burn capacity units, hit a hot partition, fetch deep pages, or increase write amplification from a new index. Conversely, a slow request may merely be waiting on a connection pool or retrying. Combine **p95/p99, frequency × cost, examined/returned, bytes/pages, fan-out, cache hits, retries, and selective traces/explain plans**. Specific signals differ across MongoDB, DynamoDB, Cassandra/ScyllaDB, and Redis, yet the investigative method stays unified.

Finally, ground optimizations in **falsifiable hypotheses** and benchmark under matching workloads, data distributions, consistency, correctness, and SLOs. An index, read model, or cache only helps if it reduces an expensive access path **without breaking result semantics or shifting unmeasured costs elsewhere**. The goal is not "zero scans" or "every query fast", but **knowing which query groups matter, why they are expensive, which change helps, and having evidence to run reliably long-term**.
