# Reading `explain` to Detect Collection Scans and Expensive Sorts

## 1. Why Can a Correct Query Still Bottleneck the System?

A Java endpoint returns the exact 20 newest orders, yet takes 2 seconds once data grows to millions of documents. The same API ran fast in development with a few hundred orders. The cause may lie not in Java, but in how MongoDB **locates documents, filters, sorts, and limits results**.

Consider the requirement:

> Fetch the 20 newest paid orders for tenant `T-01`, sorted descending by creation timestamp; on equal timestamps, sort descending by `_id`.

The query looks simple:

~~~javascript
db.orders.find({
  tenantId: "T-01",
  status: "PAID"
}).sort({
  createdAt: -1,
  _id: -1
}).limit(20)
~~~

Without a suitable access path, MongoDB may examine huge numbers of documents and perform a `SORT` before returning 20 results. **`limit(20)` does not guarantee the server reads only 20 documents**: to determine the 20 newest orders, it still has to locate qualifying candidates and determine their order.

The tool that reveals the execution path is **`explain`**. It returns the **query plan** and, at the right verbosity, **execution statistics**. You need to recognize:

- When `COLLSCAN` signals scanning the collection instead of using a helpful index.
- When `IXSCAN` still reads too many keys, or `FETCH` pulls huge numbers of documents just to filter them.
- When `SORT` consumes heavy memory, CPU, or spills to disk even though the result is a single small page.
- How to design **compound indexes** aligned with filters, sorts, ranges, and pagination.
- How to verify changes against real data and workloads instead of seeing `IXSCAN` and assuming it is optimal.

This lesson belongs to the **MongoDB Queries** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. The module explores how Java applications access MongoDB, Redis, Cassandra, and Neo4j while evaluating indexes, consistency, transactions, scaling, and error handling. This topic focuses on **MongoDB queries via the Java Sync Driver and `mongosh`**; the query-measurement principles and read-model limitations also apply when the application pairs MongoDB with Redis caching, Cassandra timelines, or Neo4j graphs.

## 2. Sample Data and Workload Needed Before Running `explain`

Suppose `orders` stores documents shaped like:

~~~javascript
{
  _id: "O-1024",
  tenantId: "T-01",
  customerId: "C-71",
  status: "PAID",
  createdAt: ISODate("2026-11-20T09:00:00Z"),
  totalAmount: NumberDecimal("125000.00"),
  shippingAddress: {
    city: "Hà Nội",
    district: "Ba Đình"
  },
  items: [
    { sku: "BOOK-01", quantity: 2 },
    { sku: "PEN-07", quantity: 1 }
  ]
}
~~~

This is **illustrative MongoDB shell syntax**; `ISODate` and `NumberDecimal` are not standard JSON. In Java, use corresponding BSON types like `Date`, `Decimal128`, or configured codecs.

There are at least three common query patterns:

| Query shape | Business question | What to watch for |
|---|---|---|
| **Q1: Order list** | `tenantId + status`, sort `createdAt DESC, _id DESC`, limit 20 | Any `COLLSCAN` or `SORT`? |
| **Q2: Orders by customer** | `tenantId + customerId`, sort `createdAt DESC` | Uses the right compound index prefix? |
| **Q3: Search by order line** | `tenantId`, one item matching `sku` and `quantity` | Needs `$elemMatch` and a multikey index? |

To evaluate performance, capture at least:

1. Total document count and distribution by tenant, status, and time.
2. Ratios of `PAID`, `PENDING`, `CANCELLED`; whether large vs. small tenants skew load.
3. Average and p95 document sizes, especially the `items` array.
4. Existing index count, index sizes, and read/write rates.
5. API SLOs, e.g., p95 under 100 ms and p99 under 250 ms **for a defined environment**.

Without this context, an execution plan taken from a 10-document collection is easily misread. MongoDB can quite reasonably choose a collection scan on a tiny collection.

## 3. `explain` Verbosity Levels: Inspecting Plan vs. Execution?

In **`mongosh`**, three common verbosity levels are available:

~~~javascript
// Inspect only how the optimizer intends to run the query.
db.orders.find({ tenantId: "T-01", status: "PAID" })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20)
  .explain("queryPlanner")

// Execute in explain mode and report statistics.
db.orders.find({ tenantId: "T-01", status: "PAID" })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20)
  .explain("executionStats")

// Include statistics on competing candidate plans when available.
db.orders.find({ tenantId: "T-01", status: "PAID" })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20)
  .explain("allPlansExecution")
~~~

| Verbosity | Primary purpose | Key caveat |
|---|---|---|
| `queryPlanner` | Inspect winning plan, rejected plans, and optimizer choices | Lacks full runtime execution statistics |
| `executionStats` | Inspect real work: returned count, keys and docs examined, stages | Incurs execution cost; not a "free" command on large data |
| `allPlansExecution` | Adds trial stats from evaluating candidate plans where available | Does not mean every candidate ran to completion; details vary by planner/engine |

**Never run `executionStats` recklessly in production on queries that might scan huge datasets.** It executes the query work to gather metrics and can spike CPU and I/O. Start with `queryPlanner` or test environments, then measure under control.

MongoDB execution mechanisms and plan formats vary across versions, including the **classic execution engine** and the **slot-based execution engine (SBE)**. `winningPlan` may contain traditional `stage` trees or `queryPlan` alongside `slotBasedPlan` data. Never write a parser coupled rigidly to one JSON path across unknown server versions.

## 4. Reading `explain` Output in a Consistent Order

`explain` output can span hundreds of lines. A practical reading sequence:

1. **Confirm the query shape**: do filter, sort, projection, limit, collation, and options match intent?
2. **Locate the winning plan**: are there `COLLSCAN`, `IXSCAN`, `FETCH`, `SORT`, `LIMIT`, or aggregation stages?
3. **Identify the index**: `indexName`, `keyPattern`, `indexBounds`, and usage conditions.
4. **Read execution statistics**: `nReturned`, `totalKeysExamined`, `totalDocsExamined`, `executionTimeMillis`.
5. **Inspect expensive stages**: sorts, scans, fetches, spills, high rejected-candidate counts, intermediate row counts.
6. **Compare expectation vs. reality**: returning 20 records while examining 300,000 documents tells a very different story from returning 20 while examining 20.

A **simplified learning output**, not verbatim server output:

~~~json
{
  "queryPlanner": {
    "winningPlan": {
      "stage": "SORT",
      "inputStage": {
        "stage": "COLLSCAN"
      }
    }
  },
  "executionStats": {
    "nReturned": 20,
    "executionTimeMillis": 180,
    "totalKeysExamined": 0,
    "totalDocsExamined": 300000
  }
}
~~~

Sound conclusion from this **simulated** example: the query scanned 300,000 documents, examined zero index keys, ran a sort stage, and returned only 20 documents. We should fix the access path and sort before blaming the Java mapper.

### 4.1. What Do the Basic Numbers Mean?

| Field | How to read it | What NOT to infer |
|---|---|---|
| `nReturned` | Documents/rows output within the reported scope | That the database only read this many |
| `totalKeysExamined` | Index keys inspected during execution | That smaller is always better for every query |
| `totalDocsExamined` | Documents inspected/read across relevant execution steps | That it equals **unique** documents in every case |
| `executionTimeMillis` | Server-reported time for that explain run | That it equals user-facing p95/p99 latency |
| `indexName` | Index used by the scan stage | That the index is necessarily optimal |
| `indexBounds` | Index key range traversed | That all predicates were resolved inside the index |

`totalDocsExamined` and `totalKeysExamined` can include repeated reads depending on the plan. Do not treat ratios as absolute mathematical proofs; they are **signals** for investigation.

### 4.2. High `keysExamined` vs. High `docsExamined` Mean Two Different Things

Suppose all four cases return 20 orders:

- `keysExamined=50, docsExamined=20`: index narrowed candidates well; fetching 20 documents was reasonable.
- `keysExamined=200000, docsExamined=20`: index scanned a very wide key range and filtered inside the index, though few documents were fetched.
- `keysExamined=200000, docsExamined=150000`: scanned many index entries and fetched many documents, likely due to an ill-fitting index or residual predicates checked only after `FETCH`.
- `keysExamined=0, docsExamined=500000`: collection scan indicator when the plan contains `COLLSCAN`.

Examine **filter predicates, data distribution, and the actual plan**. A small collection can scan faster than hopping through an index and randomly fetching documents; not every `COLLSCAN` is a bug.

## 5. Detecting `COLLSCAN`: Scanning the Collection Instead of Selective Access

### 5.1. What Is `COLLSCAN`?

`COLLSCAN` is the stage that walks collection documents in the execution plan. It does not use an index scan to narrow candidates for that predicate.

Example:

~~~javascript
db.orders.find({
  tenantId: "T-01",
  status: "PAID"
}).explain("executionStats")
~~~

Without an index serving the filter, a plan can look like:

~~~text
COLLSCAN -> FILTER tenantId/status -> RETURN
~~~

In multi-tenant workloads, scanning the whole collection just to find one tenant's orders wastes CPU and I/O and degrades other tenants. Yet for tiny collections or queries reading nearly all documents, `COLLSCAN` can be reasonable.

### 5.2. Distinguishing "Index Exists" from "Index Helps This Query"

Even if `orders` has an index on `customerId`, a query filtering `tenantId` and `status` gains no benefit from it. **An index is not a field bag that any query can use automatically**; compound indexes enforce specific key structures and prefix/ordering rules.

Example index:

~~~javascript
db.orders.createIndex(
  { customerId: 1, createdAt: -1 },
  { name: "idx_customer_created" }
)
~~~

A `tenantId + status` query lacks any constraint on `customerId`, so this index is not a suitable access path. The optimizer may pick `COLLSCAN` or another index.

### 5.3. Investigating `COLLSCAN`

Ask:

1. Can the predicate use an index, or does it use expressions, unanchored regexes, or mismatched data types?
2. Is there an index with a **matching prefix**?
3. Does the query specify a collation different from the index's collation?
4. Is there an `$or` branch lacking a good index path, or an overly broad optional filter?
5. Are `$ne`, `$nin`, or low-selectivity conditions making an index scan costlier than a collection scan?
6. Is the collection small enough that scanning everything makes sense?
7. Is the index `hidden`, missing in the measured environment, or recently altered?

Never "fix" it with permanent `hint()` before understanding the data. A hint can speed up one tenant while slowing down another, or force a terrible index after data distributions shift.

## 6. Distinguishing `IXSCAN`, `FETCH`, and Index-Supported Queries

When using an index, `explain` can show a tree like:

~~~text
LIMIT
  FETCH
    IXSCAN (idx_tenant_status_created_id)
~~~

`IXSCAN` traverses index entries; `FETCH` retrieves source documents when remaining predicates or unindexed projected fields are needed. Actual stage trees vary by server version, yet the analytical meaning stays similar.

### 6.1. `FETCH` Is Not Automatically a Problem

If the API returns 20 full orders including shipping addresses and items, fetching 20 documents after an index finds 20 candidates is completely sensible. Trouble arises when `IXSCAN` finds tons of candidates and `FETCH` reads hundreds of thousands of documents just to return 20.

**Judge by work ratios, not by the mere presence of a stage name.** For queries needing fields outside the index, `FETCH` is usually necessary.

### 6.2. Are Index Bounds Narrow?

Given:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
})
~~~

and filter `tenantId="T-01"`, `status="PAID"`, the leading fields bound the index scan to **exact equality values**, isolating the exact region before reading in chronological order.

Conversely, if a query filters `status="PAID"` **without `tenantId`**, this index may no longer be an efficient choice. In multi-tenant systems, omitting `tenantId` can also violate tenant isolation, so indexes and filters must reflect **authorization boundaries**.

### 6.3. An `IXSCAN` Can Still Scan Very Widely

Example query:

~~~javascript
db.orders.find({
  tenantId: "T-01",
  totalAmount: { $gte: NumberDecimal("100000.00") }
})
~~~

If only `{tenantId:1, createdAt:-1}` exists, MongoDB can use it to narrow to the tenant and then examine huge numbers of documents to filter `totalAmount`. An index is used, yet **it is not tailored to the primary predicate**.

Inspect `indexBounds` and compare `totalKeysExamined`, `totalDocsExamined`, and `nReturned` to see whether the index narrows enough.

## 7. Detecting `SORT`: When the Database Must Sort Candidates Manually

### 7.1. Index-Ordered Scan vs. Post-Read Sort

Two common execution paths:

~~~mermaid
flowchart TD
    Q["Filter tenantId, status; sort createdAt DESC"] --> A{"Does index provide required order?"}
    A -- "Yes" --> I["IXSCAN in index order"]
    I --> F["FETCH as needed"]
    F --> L["LIMIT 20"]
    A -- "No" --> S["Scan candidates"]
    S --> B["SORT / blocking sort"]
    B --> K["LIMIT 20"]
~~~

With an index in matching order, MongoDB can stream candidates in the desired order and stop once enough results are gathered, under favorable conditions. Without index ordering, the server must **collect and compare many candidates**.

`SORT` in `explain` is a signal to watch, though not always bad. Sorting 30 documents is cheap; sorting 1 million large documents under heavy concurrency drives up latency, memory pressure, and I/O.

### 7.2. Why Does `limit(20)` Not Eliminate All Cost?

An executor can optimize sort + limit to track only the top-k candidates in memory rather than materializing every sorted document. Nevertheless, **it may still have to inspect vast numbers of candidates** to find the top 20. Therefore measure:

- Candidate count entering the sort.
- `totalKeysExamined` and `totalDocsExamined`.
- Sort stage presence and server-reported memory/spill indicators.
- p95/p99 latency, especially under concurrent sorting queries.

**Never look solely at `nReturned=20` and conclude the sort is cheap.**

### 7.3. Memory and Spill-to-Disk

Sorts and aggregations consume memory and—depending on server version, configuration, options, and stage type—may spill temporary data to disk when thresholds are exceeded. Across MongoDB versions, default disk-spilling rules (`allowDiskUseByDefault`) have evolved; verify your version and `allowDiskUse` policy.

In `explain`/diagnostics, indicators such as **`usedDisk`, `spills`, `spilledBytes`, or related memory metrics** may appear depending on engine, stage, and version. Never assume identical field names across every server version.

**Allowing disk spill does not make a query optimal.** Spilling prevents memory-limit failures in some cases at the price of disk I/O and tail latency. Before raising memory limits or enabling disk use, examine indexes, filters, projections, limits, and pipeline stage ordering.

## 8. Compound Indexes for Equality, Sort, and Range

### 8.1. Right Index for Q1

For the order listing query:

~~~javascript
db.orders.find({
  tenantId: "T-01",
  status: "PAID"
}).sort({
  createdAt: -1,
  _id: -1
}).limit(20)
~~~

A suitable candidate:

~~~javascript
db.orders.createIndex(
  {
    tenantId: 1,
    status: 1,
    createdAt: -1,
    _id: -1
  },
  { name: "idx_tenant_status_created_id" }
)
~~~

**Explanation:**

1. `tenantId` and `status` are equality-filtered, creating a tight prefix for this query shape.
2. `createdAt` and `_id` descending support the sort given the leading equality prefix.
3. `_id` acts as a secondary sort key, keeping order **deterministic when `createdAt` ties**.
4. The query can avoid a separate `SORT` stage if the planner picks the ordered index path.

This is a **candidate** index, not an automatic guarantee it wins every plan. Verify with `explain("executionStats")`, data distribution, and load latency.

### 8.2. ESR Rule Is a Guideline, Not a Rigid Formula

A common index-design heuristic is **Equality – Sort – Range (ESR)**:

- **Equality:** exact-match fields usually go first.
- **Sort:** fields used for ordering, when the index can supply the desired order.
- **Range:** bounded conditions on a field, which can limit how trailing index fields are used.

Example query:

~~~javascript
db.orders.find({
  tenantId: "T-01",
  status: "PAID",
  totalAmount: { $gte: NumberDecimal("100000.00") }
}).sort({ createdAt: -1, _id: -1 }).limit(20)
~~~

Two candidates:

~~~javascript
// Prioritize chronological reading, then check amount threshold.
db.orders.createIndex({
  tenantId: 1, status: 1,
  createdAt: -1, _id: -1,
  totalAmount: 1
})

// Prioritize tightening the amount range first; may trigger a sort.
db.orders.createIndex({
  tenantId: 1, status: 1,
  totalAmount: 1,
  createdAt: -1, _id: -1
})
~~~

If the amount threshold is **very selective**, reading few candidates and sorting can be cheap. If the amount threshold is **unselective** and users only want the 20 newest orders, the sort-first index can perform better. **Never create both indexes in production just in case**; measure workload, index footprint, and read/write ratios before deciding.

### 8.3. Index Reversal and Equality Prefixes

MongoDB can scan an index in reverse for compatible sort patterns. Therefore you do not always need two indexes solely to serve both ascending and descending orders of the same field sequence. However, **multi-field sorts with mixed directions** must be evaluated against matching directions; do not assume one index covers arbitrary ascending/descending combinations.

Adding a sort field not sitting at the matching index position can still force a sort stage even when leading fields are indexed.

## 9. Reading `explain` Before and After Index Creation

Suppose Q1 is tested on a **simulated** large order dataset:

| Metric | Before: no tailored index | After: matching candidate index |
|---|---:|---:|
| `nReturned` | 20 | 20 |
| `totalKeysExamined` | 0 | 20 |
| `totalDocsExamined` | 600,000 | 20 |
| Notable stages | `COLLSCAN`, `SORT` | `IXSCAN`, `FETCH`, `LIMIT` |
| `executionTimeMillis` | 240 | 5 |

**All numbers in this table are illustrative, not executed benchmarks.** On real data, index scans may check more than 20 keys, caches can warm up subsequent runs, or the optimizer may choose a different plan.

### 9.1. Minimal A/B Measurement Workflow

1. Save the query shape and **representative** parameters; avoid logging sensitive tenant or customer IDs.
2. Run `explain("queryPlanner")`, followed by controlled `executionStats`.
3. Record winning plan, index name, keys/docs examined, `nReturned`, sort/spill, and server version.
4. Create the candidate index via an approved migration in staging or a controlled rollout.
5. Re-run **the exact same query and data distribution**, verifying identical results.
6. Measure p50/p95/p99 and resource usage under matched load, not just one `explain`.
7. Evaluate **write cost and index size** afterward; read optimizations can slow down writes.

### 9.2. `explain` Is Not a System-Wide Benchmark

`explain` analyzes the access path. It behaves differently from normal queries, including plan-cache interactions that diverge from steady-state production runs. `executionTimeMillis` is **a single server-side observation** under that run's conditions; it omits network latency, BSON deserialization, connection pool waits, application mapping, and queueing.

If an API takes 300 ms while `explain` reports 5 ms, inspect **connection pools, read preference, payload sizes, Java codecs, TLS/network, N+1 queries per request, and caches**. Do not tweak indexes when the database query itself is already efficient.

## 10. Covered Queries: Skipping Full Document Fetches

A query is **covered** (*covered query*) when MongoDB can satisfy filter and projection fields directly from the index without fetching documents, under eligible conditions.

Suppose an API returns only `tenantId`, `status`, and `createdAt`:

~~~javascript
db.orders.find(
  { tenantId: "T-01", status: "PAID" },
  { _id: 0, tenantId: 1, status: 1, createdAt: 1 }
).sort({ createdAt: -1 }).limit(20)
~~~

With a matching index:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1
})
~~~

This is a **candidate** to filter, sort, and project solely from the index. In `explain`, `totalDocsExamined=0` is a strong indicator of avoiding document fetches, subject to index, multikey, and projection rules.

**Watch out for `_id`:** MongoDB returns `_id` by default in many projections. If the index lacks `_id`, accidentally leaving `_id` in the projection prevents covering. When the API needs `_id`, align the index/projection rather than dropping ID against contract.

### 10.1. Covered Does Not Always Beat Document Fetching

If the API needs address and items, `FETCH` is expected. Cramming **every payload field** into an index usually backfires: indexes bloat, writes slow down, arrays complicate matters, and you still cannot cover every query shape.

For summary views, a narrow **read DTO/projection** makes more sense than deserializing a full order POJO. When using `MongoCollection<OrderDoc>` with partial projections, **never pass a partially populated POJO to replace the whole document**, or unprojected fields will be wiped or corrupted.

## 11. Pagination: Large `skip` and Unstable Sorts

Example:

~~~javascript
db.orders.find({ tenantId: "T-01", status: "PAID" })
  .sort({ createdAt: -1, _id: -1 })
  .skip(100000)
  .limit(20)
~~~

Even when an index supports the sort, skipping 100,000 results still requires walking a huge number of index entries. For deep pages, **keyset pagination** is usually far better than offset pagination.

### 11.1. Keyset for Descending Two-Field Sort

Suppose the previous page's last item has:

~~~javascript
{
  createdAt: ISODate("2026-11-20T09:00:00Z"),
  _id: "O-1024"
}
~~~

Next page query:

~~~javascript
db.orders.find({
  tenantId: "T-01",
  status: "PAID",
  $or: [
    { createdAt: { $lt: ISODate("2026-11-20T09:00:00Z") } },
    {
      createdAt: ISODate("2026-11-20T09:00:00Z"),
      _id: { $lt: "O-1024" }
    }
  ]
}).sort({ createdAt: -1, _id: -1 }).limit(20)
~~~

This matches descending order: fetch records with **older** timestamps, or equal timestamps with **smaller** IDs per `_id`'s comparison order.

**Prerequisite:** all `_id` values must share a consistent BSON type and collation matching the pagination order. If `_id` is an `ObjectId`, cursor tokens must preserve that type rather than converting to hex strings and comparing mismatched types.

### 11.2. Keyset Is Not an Immutable Snapshot

When new orders arrive or statuses change between requests, the list can shift. Keyset avoids deep-offset costs and gives deterministic ordering, yet **does not freeze a consistent snapshot across multiple HTTP requests**. If business rules require an invariant list across pages, define an explicit snapshot/version/time-boundary mechanism with matching guarantees.

Inspect `explain` on **page 1, deep pages, and tied-`createdAt` cases**. Align the index with filter and sort; `$or` can produce complex plans, so verify empirically.

## 12. `explain` for Aggregation Pipelines: Reading Beyond `find` Trees

Aggregations can combine `$match`, `$project`, `$sort`, `$limit`, `$group`, `$unwind`, and `$lookup`. Not every stage maps directly to an index lookup.

Example:

~~~javascript
db.orders.aggregate([
  { $match: { tenantId: "T-01", status: "PAID" } },
  { $sort: { createdAt: -1, _id: -1 } },
  { $limit: 20 },
  { $project: {
      _id: 1,
      status: 1,
      createdAt: 1,
      customerId: 1
  } }
]).explain("executionStats")
~~~

When a pipeline starts with compatible `$match` and `$sort`, MongoDB can push operations down to index access per optimizer rules. Still, **stage ordering and intermediate transformations** govern index eligibility.

### 12.1. `$unwind` and `$group` Can Multiply Intermediate Data

~~~javascript
db.orders.aggregate([
  { $match: { tenantId: "T-01" } },
  { $unwind: "$items" },
  { $group: {
      _id: "$items.sku",
      totalQuantity: { $sum: "$items.quantity" }
  } },
  { $sort: { totalQuantity: -1 } },
  { $limit: 10 }
]).explain("executionStats")
~~~

Here `$sort` orders by the **newly computed aggregate `totalQuantity`**, not an existing field on `orders`. Therefore creating an index on `items.quantity` cannot eliminate the post-`$group` sort.

If a tenant has 500,000 orders with 10 items each, `$unwind` generates millions of intermediate records. Inspect inter-stage input/output counts, memory, spill, and latency; if this query powers a frequent dashboard, consider a **pre-aggregated read model** updated with clear rules.

### 12.2. Aggregation `explain` Formats Vary with the Optimizer

Plans may live under `stages` (e.g., a `$cursor` stage) or top-level `queryPlanner` depending on the pipeline and version. The optimizer can **coalesce, push down, or reorder** stages when semantics allow. Therefore:

- Do not assume output always contains `stages[0].$cursor.queryPlanner.winningPlan`.
- Read **stage names and actual statistics** instead of relying purely on JSON position.
- Verify `$match` is pushed ahead of expensive stages when permitted.
- Never add early `$project` blindly; the optimizer often prunes unused fields automatically. Measure the difference.

## 13. Multikey Indexes: Arrays Can Increase Scan Cost

MongoDB uses **multikey indexes** to index elements of array fields. A document with many array items generates many index entries, affecting index footprint and scan costs.

Business example: find orders with **an item** having SKU `BOOK-01` and `quantity >= 2`.

~~~javascript
db.orders.find({
  tenantId: "T-01",
  items: {
    $elemMatch: {
      sku: "BOOK-01",
      quantity: { $gte: 2 }
    }
  }
}).limit(20)
~~~

Writing `"items.sku"="BOOK-01"` and `"items.quantity">=2` independently allows matching across **two different items**. **A good index will not fix that logic error.**

Candidate index:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  "items.sku": 1,
  "items.quantity": 1
})
~~~

This is a compound multikey index over fields of **the same `items` document array**, subject to multikey restrictions. Inspect `indexBounds`, how `$elemMatch` bounds combine, and `keysExamined/docsExamined`. Never combine fields from **two independent arrays** into a compound multikey index casually; MongoDB restricts parallel arrays.

### 13.1. Complexities When Sorting with Arrays

Sorting on array/multikey fields follows semantics distinct from scalar sorting: MongoDB picks specific array elements as sort keys depending on direction and query, and imposes strict conditions to skip `SORT`. Never assume "indexing `items.sku` makes sorting by SKU cheap and business-accurate".

If the application needs to display **order lines** by SKU and paginate per line, modeling a dedicated line-item collection or read model often fits better than sorting parent documents containing arrays and inferring element order.

## 14. Partial Indexes, Optional Fields, Collation, and Hard-to-Optimize Filters

### 14.1. Partial Indexes for Frequently Queried Subsets

Suppose 10% of orders are `PAID`, and most reporting queries inspect only that status. A partial index shrinks the indexed dataset:

~~~javascript
db.orders.createIndex(
  {
    tenantId: 1,
    createdAt: -1,
    _id: -1
  },
  {
    name: "idx_paid_tenant_created",
    partialFilterExpression: { status: "PAID" }
  }
)
~~~

Query `{tenantId:"T-01", status:"PAID"}` qualifies to use this index because its filter **implies the partial index predicate**. Queries omitting `status:"PAID"` cannot safely use it without risking missing documents.

**Partial, unique, TTL, and sparse indexes have distinct semantics**; choose based on read patterns, writes, and missing-field handling.

### 14.2. `null`, Absent Fields, and Negation Filters

Optional fields make selectivity harder to gauge:

~~~javascript
// Matches explicit null and possibly missing fields.
db.orders.find({ "promotion.code": null })

// Only where promotion.code exists.
db.orders.find({ "promotion.code": { $exists: true } })

// Negation can also match documents missing the field.
db.orders.find({ status: { $ne: "PAID" } })
~~~

To match only **explicit BSON null**, use a type/presence predicate matching your schema (such as `$type:"null"`). Negations like `$ne` often have low selectivity, so indexes may not narrow candidates much.

**Semantic correctness comes before optimization**: select the exact right record set first, then decide indexes. Never alter query semantics just to force an `IXSCAN`.

### 14.3. Collation Must Match

If a query compares or sorts strings with a **collation** (e.g., case-insensitive rules), an index using a different collation may not serve those string comparisons or sorts effectively.

When running `explain` on customer or product name queries, check:

- Query collation vs. index collation.
- Stored field types: are strings, numbers, or dates mixed?
- Is locale sorting genuinely required, or would a normalized key suffice?
- Are unanchored regexes or patterns preventing narrow index scans?

Never build a case-insensitive index expecting every `regex` query to utilize it; regex and collation have distinct limits.

### 14.4. `$or`, `$in`, and Optional Filters

A query with multiple `$or` branches or a large `$in` may use multiple index scans followed by merge/sort, or choose another scan strategy. Inspect the winning plan tree, each branch, and keys examined. For APIs with many optional filters, **resist creating a compound index for every permutation**; group high-traffic query shapes, measure selectivity, and build targeted indexes.

## 15. Java Sync Driver: Running `explain` Directly from a Repository

With the MongoDB Java Sync Driver, call `explain(ExplainVerbosity)` on `FindIterable`. Example diagnostic adapter intended strictly for test environments or controlled operational tools:

~~~java
import com.mongodb.ExplainVerbosity;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import org.bson.Document;
import org.bson.conversions.Bson;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Sorts.descending;

final class OrderExplainProbe {
    private final MongoCollection<Document> orders;

    OrderExplainProbe(MongoDatabase database) {
        this.orders = database.getCollection("orders");
    }

    Document explainLatestPaidOrders(
        String tenantId, int limit
    ) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be 1..100");
        }

        Bson filter = and(
            eq("tenantId", tenantId),
            eq("status", "PAID")
        );
        Bson sort = descending("createdAt", "_id");

        return orders.find(filter)
            .sort(sort)
            .limit(limit)
            .explain(ExplainVerbosity.EXECUTION_STATS);
    }
}
~~~

`MongoDatabase` is injected by the application with a shared `MongoClient`, pool, read preference, TLS, and authentication already configured. This example only shows **how to invoke `explain`**, not creating new clients or running explain on every production request.

### 15.1. Reading Top-Level Stats Safely Without Hardcoding Stage Paths

~~~java
import org.bson.Document;

static void printTopLevelStats(Document explain) {
    Document stats = explain.get("executionStats", Document.class);
    if (stats == null) {
        System.out.println(
            "No top-level executionStats; inspect explain structure"
        );
        return;
    }

    System.out.println(
        "nReturned=" + stats.get("nReturned")
        + ", keysExamined=" + stats.get("totalKeysExamined")
        + ", docsExamined=" + stats.get("totalDocsExamined")
        + ", timeMs=" + stats.get("executionTimeMillis")
    );
}
~~~

This helper belongs in a diagnostic utility. It is **insufficient to parse every aggregation or SBE output**; stage details and disk spills may live at different paths. In production, emit low-cardinality metrics rather than logging raw explain documents containing sensitive literals.

### 15.2. Writing the Real Java Query and Explaining the Exact Same Shape

~~~java
import com.mongodb.client.MongoCollection;
import java.util.ArrayList;
import java.util.List;
import org.bson.Document;
import org.bson.conversions.Bson;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Sorts.descending;

static List<Document> latestPaidOrders(
    MongoCollection<Document> orders,
    String tenantId, int pageSize
) {
    if (pageSize < 1 || pageSize > 100) {
        throw new IllegalArgumentException("Invalid page size");
    }

    Bson filter = and(
        eq("tenantId", tenantId),
        eq("status", "PAID")
    );
    return orders.find(filter)
        .sort(descending("createdAt", "_id"))
        .limit(pageSize)
        .into(new ArrayList<>());
}
~~~

Both methods use **semantically identical filter/sort/limit**. If the real query uses `projection`, `collation`, `readPreference`, `hint`, `skip`, or `maxTime`, the probe must mirror them too. Explaining a different query shape will not diagnose the slow query.

### 15.3. Explaining Aggregation from Java

~~~java
import com.mongodb.ExplainVerbosity;
import com.mongodb.client.MongoCollection;
import java.util.List;
import org.bson.Document;

import static com.mongodb.client.model.Aggregates.limit;
import static com.mongodb.client.model.Aggregates.match;
import static com.mongodb.client.model.Aggregates.sort;
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Sorts.descending;

static Document explainAggregation(
    MongoCollection<Document> orders, String tenantId
) {
    return orders.aggregate(List.of(
        match(and(
            eq("tenantId", tenantId),
            eq("status", "PAID")
        )),
        sort(descending("createdAt", "_id")),
        limit(20)
    )).explain(ExplainVerbosity.EXECUTION_STATS);
}
~~~

Exact APIs must match the driver version in your project. When using **Spring Data MongoDB**, `MongoTemplate` abstracts over the raw driver; verify how to run `explain` in your stack version instead of mixing mapping APIs.

## 16. Creating Indexes from Java: Do It in Migrations, Not Per Request

The MongoDB Java Driver provides `Indexes` and `IndexOptions`:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.IndexOptions;
import com.mongodb.client.model.Indexes;
import org.bson.Document;

static String createLatestPaidIndex(
    MongoCollection<Document> orders
) {
    return orders.createIndex(
        Indexes.compoundIndex(
            Indexes.ascending("tenantId", "status"),
            Indexes.descending("createdAt", "_id")
        ),
        new IndexOptions().name("idx_tenant_status_created_id")
    );
}
~~~

This helper belongs in a **migration script or controlled deployment step**, never inside a GET controller. On large collections:

- Estimate index size, RAM footprint, and impact on write throughput.
- Plan staged rollouts, resource monitoring, and rollback/hiding options where server version supports it.
- Verify the index exists on the right cluster/database with exact collation and partial filter.
- Never drop old indexes solely because one new query shape runs faster; audit the full workload.

**Every new index incurs maintenance cost on writes to affected documents**, especially wide or high-fanout multikey indexes. Read tuning must always account for write paths and operational overhead.

## 17. When `explain` Looks Good Yet the API Remains Slow

A query showing `IXSCAN`, `docsExamined=20`, and no `SORT` can still produce a slow endpoint due to bottlenecks **outside the query executor**:

| Bottleneck | Symptom | How to check |
|---|---|---|
| Connection pool exhaustion | Long wait for a connection, timeouts before query runs | Pool metrics, active/wait queue, concurrency limits |
| Network / TLS | Server executes fast, total request is slow | Network RTT, topology, TLS handshakes, packet loss |
| Large payload | High byte volume, heavy GC/memory allocation | Projections, document sizes, BSON decoding, memory profiles |
| Java mapping | Fast query but slow POJO mapping or codec errors | Measure deserialization, DTO mapping, collection sizes |
| N+1 queries | One request triggers many sub-queries | Per-request traces, query/repository call counts |
| Lagging replica reads | Query runs fast yet returns stale data | Read preference/concern, session context, replication lag |
| Redis cache miss | GET falls through cache to MongoDB frequently | Hit rate, TTL/eviction, fallback cost |
| Downstream latency | Calls Cassandra/Neo4j or external APIs after MongoDB | Distributed tracing, critical path |
| Retry storm | Timeouts trigger bursts of retries, worsening congestion | Retry metrics, circuit breakers, deadlines |

**Reducing scans does not fix consistency issues.** MongoDB can return a document from a lagging secondary while `explain` shows a clean plan. If the API requires read-your-writes, apply the right read/write/session policy rather than adding more indexes.

## 18. Analyzing Slow Queries Safely in Production

### 18.1. Gather Evidence Before Changing Anything

A slow-query dossier should include:

~~~text
Operation: GET /orders (latest paid)
Query shape: tenantId=?, status=PAID
Sort: createdAt DESC, _id DESC
Projection: summary fields
Page size: 20
Collection size & document size: measured
MongoDB server/driver version: recorded
Index list relevant to shape: recorded
Explain: winning plan + keys/docs examined + sort/spill
API latency: p50 / p95 / p99
Store health: CPU, IOPS, cache, connection pool, replica lag
~~~

**Never expose raw queries containing tenant codes, customer names, or sensitive literals on shared dashboards.** Use query shapes/fingerprints, redaction, and role-based access control. Avoid logging raw `Document.toJson()` of every query.

### 18.2. Profiler, Slow Operations, and Telemetry Beyond `explain`

MongoDB offers slow-operation logs, metrics, profiling, and diagnostics depending on version and hosting. They reveal **which queries actually dominate production traffic**, rather than relying on one developer-guessed example.

When raising profiling verbosity, assess resource overhead, retention, and sensitive data capture. On busy clusters, altering profiling levels or running heavy `explain` sweeps can hurt performance; follow approved operational procedures.

### 18.3. Plan Cache and Data Skew

The optimizer caches chosen plans for eligible query shapes. `explain` does not always use or update the plan cache identically to regular queries; index changes or data shifts can flip the real plan. When investigating unexpected production slowdowns:

- Compare multiple executions across representative filter values.
- Verify which index the server actually picked for logged slow queries.
- Test both a huge tenant and a tiny tenant.
- Avoid judging from **a single `explain` on freshly warmed cache**.
- Prepare a rollback plan in case index/plan changes regress another workload.

## 19. Diagnostic Workflow Suitable as a Runbook

~~~mermaid
flowchart TD
    A["Slow API / query"] --> B["Confirm query shape and SLO"]
    B --> C["Controlled explain queryPlanner + executionStats"]
    C --> D{"COLLSCAN?"}
    D -- "Yes" --> E["Check index prefix, filter, selectivity, schema"]
    D -- "No" --> F{"IXSCAN still examining many keys/docs?"}
    F -- "Yes" --> G["Inspect indexBounds, FETCH, adjust compound index"]
    F -- "No" --> H{"Expensive SORT / spill?"}
    E --> I["Select candidate index / query model"]
    G --> I
    H -- "Yes" --> J["Align index sort, limit, sort stages, and pipeline"]
    J --> I
    H -- "No" --> K["Measure network, pool, codec, read consistency"]
    I --> L["Test result correctness + before/after explain"]
    L --> M["Load benchmark: p95/p99 + write cost"]
    M --> N{"Meets SLO without breaking other workloads?"}
    N -- "Yes" --> O["Monitored rollout with rollback plan"]
    N -- "No" --> P["Revisit schema/read model or alternative solution"]
~~~

To avoid endless trial and error, set a **stopping criterion**: only introduce an index when an important query has measured scan/sort cost evidence and a candidate index demonstrably solves it across representative workloads.

## 20. Practice Exercises: Investigating Three MongoDB Queries

**Context:** A Java service stores 2 million orders in MongoDB across ~30 unevenly distributed tenants. `orders` has `tenantId`, `status`, `customerId`, `createdAt`, `totalAmount`, an `items` array, and `shippingAddress`. Peak traffic serves mostly 20-order newest-first views. Redis acts only as a cache; Cassandra stores timelines and Neo4j serves recommendations—neither is authoritative for order status.

### Exercise A – Diagnosing a Collection Scan

Query:

~~~javascript
db.orders.find({
  tenantId: "T-01",
  status: "PAID"
}).sort({ createdAt: -1, _id: -1 }).limit(20)
~~~

**Simulated** explain output:

~~~text
winningPlan: SORT <- COLLSCAN
nReturned: 20
totalKeysExamined: 0
totalDocsExamined: 1,850,000
executionTimeMillis: 760
~~~

**Requirements:** Identify the two costly stages; propose an index; name three metrics to compare afterward; and explain why "limit 20 means reading only 20" is false.

### Exercise B – Index Scan That Remains Costly

Existing index `{tenantId:1, createdAt:-1}`. Query filters `tenantId="T-01"` and `totalAmount>=100000`, sorts `createdAt DESC`, limit 20. **Simulated** explain:

~~~text
winningPlan: LIMIT <- FETCH <- IXSCAN
nReturned: 20
totalKeysExamined: 120,000
totalDocsExamined: 120,000
~~~

**Requirements:** Explain why `IXSCAN` here is still suboptimal; compare prioritizing the `totalAmount` range vs. prioritizing the `createdAt` sort; design a benchmark for two contrasting amount distributions.

### Exercise C – Aggregation Cannot Avoid Sort via a Raw Item Index Alone

Pipeline:

~~~javascript
db.orders.aggregate([
  { $match: { tenantId: "T-01" } },
  { $unwind: "$items" },
  { $group: {
      _id: "$items.sku",
      quantity: { $sum: "$items.quantity" }
  } },
  { $sort: { quantity: -1 } },
  { $limit: 10 }
])
~~~

**Requirements:** Explain why indexing `items.quantity` cannot eliminate `$sort` on summed `quantity` after `$group`. Propose a pre-aggregated read model if queried very frequently; specify update strategy, freshness lag, and correctness checks if fed by an event stream.

### Solution Hints

**A:** `COLLSCAN` scans the collection and `SORT` orders candidates. Candidate index `{tenantId:1,status:1,createdAt:-1,_id:-1}`. Verify the winning plan switches to `IXSCAN` and drops `SORT`; compare `totalKeysExamined`, `totalDocsExamined`, `nReturned`, p95/p99, and write cost. `limit` never eliminates finding and ordering candidates.

**B:** The current index filters only by tenant and then reads 120k documents just to check `totalAmount`. `{tenantId:1,totalAmount:1,createdAt:-1}` tightens the amount range while needing a separate sort; `{tenantId:1,createdAt:-1,totalAmount:1}` preserves chronological order while checking many keys against the amount predicate. Decide using `explain` and workload data, not stage names alone.

**C:** Per-SKU totals exist only **after `$group`**; an index on individual item quantities does not pre-sort those sums. Maintain a `sku_sales_summary` projection updated from committed events using event IDs for deduplication, explicit consistency lag SLAs, and periodic reconciliation against the source.

## 21. Checklist for Reviewing a Query Optimization Pull Request

1. **Correctness:** Are filter, tenant scope, optional fields, array `$elemMatch`, and sort business-accurate?
2. **Query shape:** Are filter, sort, projection, collation, limit/skip, and read preference explicitly documented?
3. **Explain:** Are winning plan, index name, bounds, and execution stats provided?
4. **Scan:** Is `COLLSCAN` genuinely a bottleneck, or is the collection tiny / mostly matched?
5. **IXSCAN:** Are keys/docs examined proportional to `nReturned` and selectivity?
6. **FETCH:** Are many documents fetched only to be discarded? Can projection narrow payload?
7. **SORT:** Is there a blocking sort, memory pressure, disk spill, or an index-ordered alternative?
8. **Index:** Have equality/sort/range order, sort directions, partial filters, multikey limits, and collations been checked?
9. **Pagination:** Are deep `skip`s replaced with keyset pagination where suited, with deterministic tie-breakers?
10. **Aggregation:** Does `$match` narrow early; do `$unwind`/`$group`/`$sort` blow up intermediate rows?
11. **Java mapping:** Are codec/POJO overhead, payload size, and round-trip counts measured separately?
12. **Production safety:** Are indexes rolled out via migrations, with write amplification and rollback plans evaluated?
13. **Testing:** Do before/after results match on representative skewed distributions under concurrency?
14. **SLOs:** Do p95/p99, throughput, CPU, I/O, pool wait, and error rates actually improve?
15. **Consistency:** Does a faster query reading from a lagging replica or stale cache violate user expectations?

## 22. Key Takeaways

`explain` is a tool for **inspecting the execution path**, not a silver bullet replacing tests. `COLLSCAN` reveals document scanning, `IXSCAN` reveals index scanning, `FETCH` reveals document retrieval, and `SORT` can indicate costly post-scan sorting. Always inspect **both the plan tree and the metrics: `keysExamined`, `docsExamined`, `nReturned`, and sort/spill details**.

When tuning MongoDB queries from Java, start with **query shape and correctness**, align indexes with filter/sort/range, verify with `explain`, and measure p95/p99 under load. Do not blindly keep adding indexes for every slow query: weigh projections, pagination, aggregations, document sizes, read consistency, and write-path overhead. A sound solution **returns exact data, consumes fewer server resources, and sustains stable performance as the system scales**.
