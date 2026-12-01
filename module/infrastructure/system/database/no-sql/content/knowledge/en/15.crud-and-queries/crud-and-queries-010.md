# Full Data Scans and Scenarios Requiring Scope Control

## 1. Problem statement: a query returning few results can still read massive data

In NoSQL applications, many queries look deceptively simple:

- "Find 20 orders currently in status `FAILED`."
- "List the 100 newest events for a device."
- "Find all accounts inactive for 180 days."
- "Export last month's data for auditing."
- "Recompute metrics from the entire event history."

The hard part lies not in the syntax of `find()`, `SELECT`, or `Scan`, but in **the volume of data the DBMS must read or examine** to produce the output.

An example:

~~~text
Entire collection: 50 million events
ERROR-level events: 0.01%
API requests: 20 newest ERROR events
~~~

Without an appropriate access path, a query may traverse huge numbers of records, filter, and sort before returning 20 rows. Even with `LIMIT 20` on the API, the DBMS can still perform massive work ahead of the limit.

Conversely, if the data has a **partition key or index aligned with the filter and sort order**, the query can narrow down to a far smaller scope.

This lesson focuses on:

1. Distinguishing scan types and why full scans happen.
2. Identifying **when a full data scan is reasonable**.
3. Designing query boundaries by tenant, partition, ID, time, depth, and payload size.
4. Controlling large scan queries via pagination, checkpoints, timeouts, rate limits, and monitoring.
5. Recognizing differences across MongoDB, DynamoDB, Cassandra, Redis, and graph models.
6. Practicing how to turn an unbounded query into a workload-aligned read path.

## 2. "Scan" can mean several different things

In NoSQL, the word *scan* generally refers to **iterating across a set of data items**, yet you must ask how wide that set is.

| Access type | Interpretation | Example |
|---|---|---|
| **Point lookup** | Read one item by exact key | Fetch Order by `orderId` |
| **Partition/key-range read** | Read rows within one partition or key range | 50 events for `(deviceId, day)` |
| **Index seek/range scan** | Use an index to locate or scan an index slice | Customer orders within a date range |
| **Full index scan** | Traverse most or all of an index | Compute stats from every indexed key |
| **Full table/collection scan** | Traverse most or all records in a dataset | Read every document due to missing filter/index |
| **Distributed/parallel scan** | Split scanning across workers over segments | Multi-segment export or backfill |
| **Keyspace scan** | Iterate keys in a key-value store | Redis `SCAN` |
| **Graph traversal** | Follow relationships from starting nodes; scope can explode | Traverse all links at high depth |

**Not every index scan is a full collection scan**, and a full scan can be optimal when the application genuinely needs to read most of the data. What matters is **whether meaningful scope bounds exist and whether cost aligns with the query's goal**.

### 2.1. Visualizing two access paths

~~~mermaid
flowchart TD
  A["API: 20 newest PAID orders for customer X"] --> B{"Matching key/index exists?"}
  B -->|"Yes"| C["Locate customer=X and status=PAID slice"]
  C --> D["Read in createdAt DESC order"]
  D --> E["Stop after 20 results"]
  B -->|"No"| F["Traverse large volume of orders"]
  F --> G["Filter customer/status"]
  G --> H["Sort candidates"]
  H --> E
~~~

This diagram shows logical flow, not a rigid physical execution plan. An engine can optimize sorting, yet still examines many candidates without an aligned access path.

### 2.2. A full scan is not always a bug

A job computing a checksum over **all 100 million records** genuinely must inspect the entire dataset or rely on an equivalent verified structure/replica. In that case, a scan is valid business work.

By contrast, a customer-facing API needing only the 20 latest records yet reading every record to find those 20 is a design red flag.

**The right question is not "did it scan?" but "does answering this question truly require reading that much data?"**

---

## 3. Scan cost depends on items examined, not just items returned

Consider these quantities:

- \(N\): total items in the dataset exposed to scanning.
- \(n\): items actually examined by the query.
- \(k\): results returned.
- \(s\): average size per read item.
- \(q\): query rate over a time window.

A rough estimate of logical bytes examined:

\[
B_{\text{scan}} \approx n \times s.
\]

If an unindexed query examines 20 million documents averaging 1 KiB/document:

\[
B_{\text{scan}} \approx 20\,000\,000 \times 1\,024
\approx 20.48\ \text{GB}.
\]

This is **logical data examined**; physical I/O varies with compression, storage layout, caches, projections/columns, and engine optimizations.

At 10 API calls/second, cumulative cost becomes enormous even when each response is only a few dozen KB.

### 3.1. Selectivity

**Selectivity** measures the fraction of data matching a filter.

Example:

~~~text
Collection: 10 million records
Filter status = ERROR: 10,000 records
Match ratio: 10,000 / 10,000,000 = 0.1%
~~~

A highly selective filter **without an index** can still force the engine to read huge numbers of documents to locate the matching ones. A suitable index shrinks the candidate set examined.

Conversely, an index on `status` with only three values (`ACTIVE`, `PAUSED`, `DELETED`) may help little if millions of records share each status and queries filter additional fields.

### 3.2. Costs that must be evaluated together

| Cost | Why it matters |
|---|---|
| I/O and bytes read | Scans pull data from memory or disk |
| Filter CPU | Evaluates predicates across many items |
| Sort/aggregation | May buffer and sort many candidates |
| Network | Distributed scans or large cross-node transfers |
| Read capacity | Some managed DBs bill read units by evaluated data volume |
| Cache pressure | Scans can evict hot working sets from cache |
| p95/p99 latency | Heavy scans degrade unrelated concurrent requests |
| Replica/shard load | Concurrent cluster scans cause resource contention |
| Operational time | Requires sharding, retries, checkpoints, and monitoring |

When reporting benchmarks, never write just "query ran in 2 seconds" without noting records read, data skew, and concurrent load.

## 4. `LIMIT` does not replace selective filtering

MongoDB example:

~~~javascript
db.orders.find({ status: "PAID" }).limit(20);
~~~

Without an aligned access path, the planner may walk the collection until 20 matches appear. If `PAID` is rare, many documents are read; if sorting is added, limiting can occur **only after examining and sorting candidates**.

Query:

~~~javascript
db.orders.find({ status: "PAID" })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20);
~~~

also demands newest-first ordering. A single-field index on `status` may not optimize the sort; evaluate a compound index covering both filter and sort.

A solid API contract defines all at once:

~~~text
WHERE: tenantId = ? AND customerId = ? AND status = ?
ORDER BY: createdAt DESC, uniqueId DESC
LIMIT: 20, max 100
CURSOR: last row's position matching ORDER BY keys
~~~

**A query returning few rows does not prove low read cost.**

## 5. Define scope before running a query

Scope can be bounded along multiple dimensions:

| Dimension | Question | Example |
|---|---|---|
| **Tenant** | Which tenant may the caller view? | `tenantId = callerTenant` |
| **Primary key** | Is the exact ID known? | `orderId = "order-1001"` |
| **Partition** | Can a key group be targeted? | `(deviceId, eventDay)` |
| **Time** | Over what time window? | `eventAt >= from AND eventAt < to` |
| **Status/type** | Which frequent predicates narrow candidates? | `status = FAILED` |
| **Projection** | Which fields does the API need? | Only ID, timestamp, status |
| **Record count** | Maximum items per page? | `pageSize <= 100` |
| **Bucket fan-out** | How many shards/buckets may one request touch? | At most a few buckets per request |
| **Execution time** | Does the query have a timeout budget? | Per API SLO |
| **Relationship depth** | How many graph hops? | 1–2 hops, never unbounded |

A request to "find all data across all tenants for the entire year" must be separated from normal online APIs. It belongs to an **authorized export/batch job**, never an unbounded public endpoint.

### 5.1. Tenant scoping is a security requirement

Never blindly trust client-supplied `tenantId`. The backend must extract allowed tenants from an authenticated context or verify permissions for the requested tenant.

A blazing-fast indexed query missing a tenant constraint still causes **data leaks**. Security and query scoping are part of correctness, not just performance tuning.

### 5.2. Time bounding

Instead of:

~~~text
Fetch all events for device X
~~~

specify:

~~~text
deviceId = X
eventAt >= 2026-11-01T00:00:00Z
eventAt <  2026-12-01T00:00:00Z
limit = 100
~~~

**Half-open** intervals `[from, to)` chain consecutive periods cleanly without boundary overlap. With time-bucketed tables, APIs also route straight to the matching day/month buckets.

### 5.3. Bounding the candidate search space

If a partition holds hundreds of millions of rows, knowing the partition key alone is insufficient. You may also need sort-key ranges, clustering keys, page sizes, and query timeouts.

In sharded clusters, filtering only on `status` without a shard key fans out across every shard. That can be fine for offline reports, yet risky for low-latency SLO APIs.

---

## 6. When is a full data scan a reasonable choice?

### 6.1. Auditing and reconciliation

For example, verifying no orders were lost after a migration. A job scans all IDs or checksums to compare source and destination.

This is a purposeful scan. Run it in batches with appropriate snapshots/watermarks, checkpoints, rate limits, and discrepancy reports.

### 6.2. Logical exports or backups

Exporting all permitted records for a tenant may require reading every eligible record. However, a logical export is not a consistent point-in-time backup while live writes occur.

For an exact point-in-time capture, use the DBMS snapshot/export/backup mechanism or capture concurrent changes alongside the scan.

### 6.3. Backfilling indexes or read models

When adding a new read table, the system must traverse existing data to populate the projection, then consume a change stream/outbox/CDC for ongoing updates.

This is a one-off background job—never run backfill inside user request paths.

### 6.4. Migrations and schema transitions

When restructuring fields or migrating to a new store, scanning every record may be unavoidable. Plan for completeness, reruns, and cutover checks.

### 6.5. Analytical workloads

Some dataset-wide aggregations must examine many rows. If the question repeats frequently, consider:

- Incremental aggregation.
- Daily/monthly summary tables.
- Data warehouses or analytical stores.
- Stream processing updating metrics as data arrives.
- Indexes or materialized views for common filter dimensions.

Never default to scanning an OLTP store for heavy scheduled reports.

### 6.6. Small datasets or rare queries

With a few thousand items and very low frequency, a full scan can be cheaper than maintaining complex indexes. Decide based on size, load, and index write overhead rather than treating every `COLLSCAN` as a fatal flaw.

## 7. MongoDB: recognizing `COLLSCAN` and `IXSCAN`

Suppose collection `orders` stores:

~~~json
{
  "_id": "order-1001",
  "tenantId": "tenant-7",
  "customerId": "customer-42",
  "status": "PAID",
  "createdAt": "2026-11-14T08:15:27.123Z",
  "totalVnd": 1050000
}
~~~

In MongoDB, when comparing time ranges, store `createdAt` as **BSON Date**, not plain JSON strings. The snippet above shows an ISO string for readability.

### 7.1. A query prone to broad scans

~~~javascript
db.orders.find({ status: "PAID" })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20);
~~~

Without a matching index, the plan may run a `COLLSCAN` and/or an expensive sort.

Inspect the execution plan:

~~~javascript
db.orders.find({ status: "PAID" })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20)
  .explain("executionStats");
~~~

Signals to inspect:

- `COLLSCAN`: collection scan.
- `IXSCAN`: index scan; inspect which index and key bounds.
- `totalKeysExamined`: index keys examined.
- `totalDocsExamined`: documents examined.
- Returned record count.
- Sort stage, execution time, and resource usage.

**`IXSCAN` is not automatically cheap**: a full index scan on a huge index can still be expensive. Conversely, `COLLSCAN` can be sensible when most documents match or the collection is tiny.

### 7.2. Narrowing via the API contract

Suppose the real requirement is "the 20 newest PAID orders for a customer in a tenant."

~~~javascript
db.orders.find(
  {
    tenantId: "tenant-7",
    customerId: "customer-42",
    status: "PAID"
  },
  {
    _id: 1,
    createdAt: 1,
    status: 1,
    totalVnd: 1
  }
)
.sort({ createdAt: -1, _id: -1 })
.limit(20);
~~~

A candidate compound index:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  customerId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
});
~~~

Equality fields precede sort fields, allowing a matching query plan to scan a narrow index slice in order.

This is an **index candidate**, not a performance guarantee. Measure the execution plan on representative data. If the API omits `status` while still sorting by `createdAt`, an index placing `status` ahead of time may not be optimal for that variant.

### 7.3. When filters lack selectivity

Suppose 99% of orders are `PAID`. A single-field index on `status` barely reduces work compared to scanning the collection when queries must return large slices.

Evaluate **the combination of filters, sort order, projection, and query frequency**, rather than blindly indexing every field individually.

### 7.4. Intentional scans for batch jobs

When you genuinely need to traverse an entire subset:

~~~javascript
const cursor = db.orders.find(
  { tenantId: "tenant-7" },
  {
    _id: 1,
    tenantId: 1,
    updatedAt: 1
  }
)
.sort({ _id: 1 })
.batchSize(500);
~~~

This illustrates a batch-job cursor. `batchSize` controls documents fetched per cursor batch; **it is not a total cap** and does not bound overall job resources.

For a single tenant, an index on `(tenantId, _id)` supports the filtered, ordered scan. For huge tenants, also add rate limits, checkpoints, and execution time caps.

### 7.5. `maxTimeMS` and projection

~~~javascript
db.orders.find(
  {
    tenantId: "tenant-7",
    customerId: "customer-42"
  },
  {
    _id: 1,
    createdAt: 1,
    totalVnd: 1
  }
)
.sort({ createdAt: -1, _id: -1 })
.limit(50)
.maxTimeMS(2000);
~~~

`maxTimeMS` sets a time budget per MongoDB semantics, **not a ceiling on bytes, CPU, or items read**. Handle timeouts cleanly in drivers, APIs, and infrastructure too.

Projection avoids transferring excess fields. Never return a huge `items` array when a listing screen needs only ID, timestamp, and total.

---

## 8. MongoDB: cursor pagination instead of deep `skip`

An endpoint using:

~~~javascript
db.orders.find({
  tenantId: "tenant-7",
  customerId: "customer-42"
})
.sort({ createdAt: -1, _id: -1 })
.skip(100000)
.limit(20);
~~~

Even with an index, large offsets force the engine to walk past many entries before returning a page. When inserts arrive between reads, offsets also cause duplicates or skips.

### 8.1. Keyset pagination

Sort order:

~~~text
createdAt DESC, _id DESC
~~~

Last record of previous page:

~~~json
{
  "createdAt": "2026-11-14T08:15:27.123Z",
  "id": "order-1001"
}
~~~

Next page fetches items strictly after the last key pair:

~~~javascript
const cursorTime = new Date("2026-11-14T08:15:27.123Z");
const cursorId = "order-1001";

db.orders.find(
  {
    tenantId: "tenant-7",
    customerId: "customer-42",
    $or: [
      { createdAt: { $lt: cursorTime } },
      { createdAt: cursorTime, _id: { $lt: cursorId } }
    ]
  },
  {
    _id: 1,
    createdAt: 1,
    totalVnd: 1
  }
)
.sort({ createdAt: -1, _id: -1 })
.limit(20);
~~~

Assuming string `_id`, comparison matches the cursor type. If `_id` is an `ObjectId`, the cursor must pass BSON `ObjectId`.

A unique tie-breaker prevents skipping items sharing identical timestamps. Still, cursors **do not create snapshots**: records edited to change `createdAt` mid-traversal can shift position. For snapshot exports, use a DBMS-appropriate snapshot mechanism.

### 8.2. Stable pagination during ongoing writes

A reconciliation batch scan can fix a **high-water mark** or snapshot before starting—for example, processing only `createdAt < cutoff` to avoid chasing newly arriving records indefinitely.

However, a late-written item with an older `createdAt` can still land inside the scanned range. Therefore, if **zero missed records** is mandatory, combine snapshots/change streams/CDC or an equivalent protocol rather than relying on one timestamp cutoff alone.

## 9. DynamoDB: `Scan` vs `Query`

DynamoDB provides three core read operations:

- **`GetItem`**: fetch one item by primary key.
- **`Query`**: read items under a specific partition key, optionally bounded by sort key.
- **`Scan`**: sequentially/segmentedly read items across an entire table or index, per parameters.

### 9.1. A filtered `Scan` still evaluates items first

Illustrative AWS SDK for JavaScript v3 example:

~~~javascript
import {
  DynamoDBClient
} from "@aws-sdk/client-dynamodb";
import {
  DynamoDBDocumentClient,
  ScanCommand
} from "@aws-sdk/lib-dynamodb";

const client = DynamoDBDocumentClient.from(
  new DynamoDBClient({})
);

const page = await client.send(new ScanCommand({
  TableName: "Orders",
  FilterExpression: "#s = :paid",
  ExpressionAttributeNames: {
    "#s": "status"
  },
  ExpressionAttributeValues: {
    ":paid": "PAID"
  },
  ProjectionExpression: "orderId, #s, createdAt",
  Limit: 20
}));

console.log(page.Items);
console.log(page.LastEvaluatedKey);
~~~

**Critical semantics:** DynamoDB `Scan`'s `FilterExpression` runs **after the service reads/evaluates items within the scan page**. Therefore:

- `Limit: 20` caps items evaluated in that pass, not matching items returned.
- A page can return 0 items while `LastEvaluatedKey` is still present.
- Each `Scan` call is also bounded by response evaluation size, typically **1 MB before filtering**.
- Filters and projections do not make unmatched items free in read capacity billing.
- Pagination ends only when `LastEvaluatedKey` is absent.

For instance, if only 1% of items are `PAID`, a page evaluating 20 items can return 0 or 1 item. Never conclude "no PAID orders exist" just because the first response returned empty `Items`.

### 9.2. Querying by partition and sort key

Table design:

~~~text
PK = CUSTOMER#customer-42
SK = ORDER#2026-11-14T08:15:27.123Z#order-1001
~~~

Querying along the exact partition:

~~~javascript
import {
  QueryCommand
} from "@aws-sdk/lib-dynamodb";

const page = await client.send(new QueryCommand({
  TableName: "OrdersByCustomer",
  KeyConditionExpression: "PK = :pk",
  ExpressionAttributeValues: {
    ":pk": "CUSTOMER#customer-42"
  },
  ScanIndexForward: false,
  Limit: 20,
  ProjectionExpression: "PK, SK, totalVnd"
}));

console.log(page.Items);
~~~

`Query` bounds scope via partition key and optional sort-key conditions. When `SK` embeds lexicographically ordered UTC timestamps, `ScanIndexForward: false` reads in descending sort-key order within the partition.

If the list must filter by `status`, using only `FilterExpression` after `Query` can still read many items before filtering. Consider an alternate key design or GSI aligned with the access pattern, weighing write/storage cost and consistency.

### 9.3. Paginating `Scan` to completion

~~~javascript
let lastEvaluatedKey = undefined;

do {
  const response = await client.send(new ScanCommand({
    TableName: "Orders",
    ProjectionExpression: "orderId, updatedAt",
    Limit: 250,
    ExclusiveStartKey: lastEvaluatedKey
  }));

  for (const item of response.Items ?? []) {
    // Process idempotently; avoid buffering entire dataset in RAM.
    await processOneItem(item);
  }

  lastEvaluatedKey = response.LastEvaluatedKey;
} while (lastEvaluatedKey);
~~~

This illustrates batch job logic, not a public endpoint, and omits retries/backoff/durable checkpoints. Production requires:

- Verifying table and data permissions.
- Setting read capacity or concurrency budgets.
- Handling throttling with bounded retry/backoff.
- Persisting checkpoints after each page's items succeed.
- Handling re-read items, disappearing items, or mid-scan edits.
- Pause/resume controls and progress metrics.

### 9.4. `Parallel Scan`

DynamoDB supports splitting scans across segments using `TotalSegments` and `Segment`—for instance, four workers each assigned one segment.

Parallel Scan boosts throughput for large backfills, yet also:

- Increases read capacity pressure and throttling risk.
- Requires **per-segment checkpoints**, not a single shared cursor.
- Provides no global ordering.
- Does not create a table-wide consistent snapshot.

Depending on read consistency and concurrent writes, scanning an active table may not match a single point-in-time view. For exact point-in-time exports, evaluate export/backup/PITR plus post-snapshot change capture instead of relying purely on `Scan`.

## 10. Cassandra: avoid queries lacking a partition key

In Cassandra, primary key design dictates valid access paths.

Example:

~~~sql
CREATE TABLE events_by_device_day (
    tenant_id text,
    device_id text,
    event_day date,
    event_at timestamp,
    event_id text,
    severity text,
    payload text,
    PRIMARY KEY (
      (tenant_id, device_id, event_day),
      event_at,
      event_id
    )
) WITH CLUSTERING ORDER BY (
    event_at DESC,
    event_id DESC
);
~~~

### 10.1. Querying the exact partition

~~~sql
SELECT event_id, event_at, severity
FROM events_by_device_day
WHERE tenant_id = 'tenant-7'
  AND device_id = 'sensor-01'
  AND event_day = '2026-11-14'
LIMIT 100;
~~~

The query supplies the full partition key, letting the DBMS target one partition and read in clustering order. With a time range:

~~~sql
SELECT event_id, event_at, severity
FROM events_by_device_day
WHERE tenant_id = 'tenant-7'
  AND device_id = 'sensor-01'
  AND event_day = '2026-11-14'
  AND event_at >= '2026-11-14T08:00:00Z'
  AND event_at < '2026-11-14T09:00:00Z'
LIMIT 100;
~~~

Read scope is tightly bounded, though an oversized or hot partition can still be costly.

### 10.2. Why `ALLOW FILTERING` requires caution

A query such as:

~~~sql
SELECT event_id, event_at
FROM events_by_device_day
WHERE severity = 'ERROR'
ALLOW FILTERING;
~~~

can force Cassandra to read/inspect large amounts of data because `severity` is absent from the primary key and lacks a suitable index. `ALLOW FILTERING` lets Cassandra run a filter unsupported by key layout—**it does not make that filter a cheap access path**.

This is especially dangerous on endpoints needing stable p95 latency or tables with billions of events. Never use `ALLOW FILTERING` as a routine production fix.

### 10.3. Designing a query-aligned read table

If the business frequently needs "100 newest ERROR events for a tenant on a day," design a dedicated table:

~~~sql
CREATE TABLE error_events_by_tenant_day (
    tenant_id text,
    event_day date,
    event_at timestamp,
    event_id text,
    device_id text,
    payload text,
    PRIMARY KEY (
      (tenant_id, event_day),
      event_at,
      event_id
    )
) WITH CLUSTERING ORDER BY (
    event_at DESC,
    event_id DESC
);
~~~

When writing an `ERROR` event, the application also writes to this read table via an appropriate sync path. Query:

~~~sql
SELECT event_id, event_at, device_id
FROM error_events_by_tenant_day
WHERE tenant_id = 'tenant-7'
  AND event_day = '2026-11-14'
LIMIT 100;
~~~

Read tables serve predictable patterns well, yet introduce **write amplification, data duplication, and synchronization responsibility**. If a tenant emits huge ERROR volumes, tenant-day partitions may need extra bucketing.

### 10.4. Full-table scans for intentional jobs

Backfilling or exporting a large Cassandra table typically requires token-range scanning or distributed connectors. An unbounded `SELECT *` from a single client is unworkable across billions of rows.

You need:

- Splitting work across token ranges, partitions, or key ranges.
- Driver paging and bounded concurrency.
- Avoiding overloading nodes serving live traffic.
- Tracking retries, tombstones, timeouts, and topology changes.
- Snapshots/CDC if a consistent export during ongoing writes is required.

Cassandra does not make broad scans cheap merely because nodes are distributed.

---

## 11. Redis: `SCAN` vs `KEYS`

In a key-value store like Redis, applications sometimes enumerate keys for maintenance or cleanup.

### 11.1. `KEYS` carries major risk

~~~text
KEYS session:*
~~~

`KEYS` scans the entire keyspace in one command and can block/stall the server, especially with large key counts. Never run it repeatedly on production request paths.

### 11.2. `SCAN` is incremental iteration

Example:

~~~text
SCAN 0 MATCH session:* COUNT 1000
~~~

Each `SCAN` call returns:

- A new cursor.
- A batch of keys found in that iteration.

The client keeps passing the returned cursor until it returns to `0`.

`COUNT` is a **hint of work per call**, not a guarantee of returning 1,000 keys. `MATCH` filters keys returned by pattern, which does not mean Redis only inspects matching keys.

### 11.3. `SCAN` is not an immutable snapshot

Over a full `SCAN` loop:

- The same key may appear multiple times.
- Keys added/deleted mid-scan follow Redis scan guarantees, not a keyspace-wide snapshot.
- Clients must process keys idempotently to tolerate duplicates.
- An empty key array does not mean completion; check the cursor.

Pseudocode example:

~~~javascript
let cursor = "0";

do {
  const result = await redis.scan(cursor, {
    MATCH: "session:*",
    COUNT: 1000
  });

  cursor = result.cursor;

  for (const key of result.keys) {
    await processKeyIdempotently(key);
  }
} while (cursor !== "0");
~~~

This illustrates logic; concrete Redis library APIs vary. In Redis Cluster, scanning the full keyspace must iterate across relevant nodes per client library support rather than assuming a single `SCAN` covers the whole cluster.

### 11.4. Avoid relying on keyspace scans in hot paths

If listing sessions by user or tenant frequently, maintain explicit index structures (sets/sorted sets) with matching TTLs and cleanup logic. Self-managed indexes must also stay consistent when keys expire or are deleted.

**`SCAN` fits certain batch maintenance jobs, not default business queries.**

## 12. Graph databases: bound starting nodes and traversal depth

A graph traversal can start from one node or from all nodes.

~~~cypher
MATCH (u:User)
RETURN u.userId
LIMIT 50;
~~~

This query has no specific node filter; it may scan `User`-labeled nodes to emit output. `LIMIT 50` caps returned rows and may stop early under some plans, yet gives no stable order without sorting.

Queries should start from an indexed identifier:

~~~cypher
MATCH (me:User {userId: $viewerId})
      -[:FOLLOWS]->(followed:User)
RETURN followed.userId AS userId
ORDER BY userId
LIMIT 50;
~~~

If `userId` has a matching unique constraint/index, the DBMS locates the starting node and walks outgoing edges.

### 12.1. Multi-hop traversal

~~~cypher
MATCH (me:User {userId: $viewerId})
      -[:FOLLOWS*1..2]->(candidate:User)
WHERE candidate <> me
RETURN DISTINCT candidate.userId AS candidateId
LIMIT 50;
~~~

Even two hops can explore vast numbers of paths if the source follows many high-degree accounts. `LIMIT 50` at the end **does not automatically bound intermediate path expansion and deduplication**.

Bound scope with:

- Key-anchored starting nodes.
- Explicit relationship types.
- Explicit edge directions.
- Maximum hop depth.
- Node/edge filters where applicable.
- Time/query budgets and profiling.

Graph traversal is relationship-driven reading, not automatically a full node scan—yet without a starting anchor or depth bound, it can generate huge workloads.

---

## 13. Large scans must use pagination, checkpoints, and resource caps

When a full scan is genuinely required, never execute it as a single synchronous request.

### 13.1. Breaking work into manageable pieces

A sound job should:

1. Define scope: tenant, date range, key set, snapshot, or watermark.
2. Partition the scope into stable segments/buckets.
3. Process small batches.
4. Save a checkpoint after each batch succeeds.
5. Apply bounded retries/backoff and worker caps.
6. Support pause and resume.
7. Track processed counts, errors, throughput, lag, and cost.
8. Reconcile final outputs.

### 13.2. Checkpoints are more than offsets

Example:

~~~json
{
  "jobId": "backfill-orders-20261114",
  "tenantId": "tenant-7",
  "segmentId": "segment-03",
  "lastProcessedId": "order-103900",
  "processedCount": 3900,
  "failedCount": 2,
  "snapshotWatermark": "source-version-8112"
}
~~~

Checkpoints must answer:

- Which range is **durably** processed?
- If the last page retries, will side effects duplicate?
- What happens if records are inserted/deleted mid-scan?
- How does another worker resume cleanly on takeover?
- In parallel scans, are checkpoints tracked per segment?

### 13.3. Per-item processing idempotency

A backfill that overwrites by ID/version is straightforward to rerun. A job that "increments a counter" per record can double-count on retry without deduplication.

Distinguish:

~~~text
Set value by ID and version     -> can be designed idempotently
Add revenue per record          -> must prevent double-counting
Send email per record           -> external side effect needing separate guards
Delete per record               -> must avoid deleting newly created data
~~~

### 13.4. Throttling and backpressure

A scan job must never starve online DBMS capacity and cause customer API timeouts. Use:

- Rate limits on items/bytes/read capacity.
- Concurrency/segment limits.
- Exponential backoff with jitter on throttling.
- Monitoring p95/p99 of online workloads.
- Automatic pausing under high load.
- Off-peak scheduling windows if SLOs allow.

Backpressure is not just shrinking `batchSize`. Tiny batches across thousands of concurrent workers still generate massive load.

## 14. Data changing mid-scan: do you need a snapshot?

A full scan can run for hours. Meanwhile:

- New items are created.
- Items are deleted.
- Status fields change.
- Partition keys or sort keys change.
- Data moves across shards/buckets.

Scan results do not automatically equal "the entire dataset at one exact instant."

### 14.1. Three distinct goals

| Goal | Strategy to evaluate |
|---|---|
| Process all items present at start time | Consistent snapshot/export or timestamped read mechanism |
| Process existing items plus mid-scan mutations | Snapshot/backfill paired with CDC/change stream |
| Gradually refresh a read model tolerating eventual consistency | Idempotent scans and periodic reconciliation |

If a job demands "never miss a single change," an ascending ID cursor alone is insufficient—especially if late records arrive with IDs below the cursor or keys change.

### 14.2. High-water marks

Fixing a cutoff helps some workloads:

~~~text
Process only createdAt < 2026-11-14T08:00:00Z
~~~

This stops the job from chasing newly created records indefinitely, yet **does not automatically catch late-arriving items stamped with older `createdAt`**. Changes after the snapshot must be captured separately if completeness is required.

### 14.3. Strong single-item reads do not create a full-scan snapshot

Some DBMSs support strongly consistent reads per item. That does not automatically give a **long-running scan** a single consistent snapshot. Distinguish per-request/item/page guarantees from "the entire set as of time T."

## 15. Controlling scope in production APIs

An endpoint accepting arbitrary parameters quickly turns into "full scan as a service" without enforced boundaries.

### 15.1. An API contract

~~~http
GET /tenants/tenant-7/events?deviceId=sensor-01&from=2026-11-01T00:00:00Z&to=2026-11-02T00:00:00Z&limit=100
~~~

The backend must:

1. Authenticate caller and verify allowed tenant.
2. Require `deviceId` or another index-aligned locating key.
3. Cap maximum time span per endpoint type.
4. Cap `limit`, response bytes, and timeout.
5. Enforce deterministic sort and tie-breakers.
6. Return an opaque cursor bound to filter/sort and tenant.
7. Reject oversized requests or route them to async export jobs.

### 15.2. Never filter after taking a fixed page

Semantically wrong:

~~~text
1. Read the 100 newest items for the tenant.
2. Filter items with deviceId = sensor-01.
3. Return up to 20 items.
~~~

If the first 100 items hold nothing for that device while 20 matching items sit further back, the API returns too few results even though data exists.

Instead, **filter by `deviceId` within the candidate path and take 20 matches** via an aligned key/index.

On DBMSs where `FilterExpression` runs after a read cap, the backend must paginate per engine semantics until enough matches arrive or data ends.

### 15.3. Rejecting unbounded queries

Cases to reject upfront at the API layer:

- Both `from` and `to` omitted without a narrow locating key.
- Requesting an entire tenant when tenants hold hundreds of millions of items.
- Oversized or missing maximum `limit`.
- Sorting by an attribute lacking a supporting access path.
- Graph queries without bounded hop depth.
- Fan-out scans across all shards on end-user endpoints.

When large requests are legitimate, expose an **asynchronous job with status tracking and downloadable output**, rather than turning one HTTP request into a multi-hour task.

## 16. Security when running scans

Broad scans heighten exposure risk because they touch far more items than normal reads.

### 16.1. Tenant isolation

Even when a job exports data for a single tenant, tenant filtering must be enforced **before data leaves the authorized boundary**, never by loading all tenants into app memory and filtering later.

Forgetting a tenant predicate in `Scan` or `find` can leak unauthorized records into logs or exports.

### 16.2. Least privilege

- Separate batch/export permissions from normal online endpoint roles.
- Restrict accessible collections/tables and sensitive fields.
- Never log full payloads of scanned records.
- Encrypt exported files and enforce retention expiration.
- Audit who triggered scans, what scope was accessed, and where outputs went.
- Cap concurrent scan jobs per tenant.

### 16.3. Scans and expired data

If an item passed `expiresAt` before physical TTL cleanup ran, export jobs may still encounter it. Enforce retention/authorization filters on export paths rather than equating "still in DB" with "eligible to export."

### 16.4. Resource exhaustion risks

Endpoints allowing arbitrary scan queries become denial-of-service vectors. Enforce quotas, rate limits, timeouts, concurrency caps, authentication, and strict scope rejection.

These are operational safety controls, not merely performance tweaks.

---

## 17. Decision flow: key lookup, partial scan, or full scan?

~~~mermaid
flowchart TD
  A["Define business question"] --> B{"Need entire dataset?"}
  B -->|"No"| C["Identify tenant, ID, time range, sort"]
  C --> D{"Key/index serves this?"}
  D -->|"Yes"| E["Query within partition/index range"]
  D -->|"No"| F["Design index/read model or constrain API"]
  B -->|"Yes"| G{"Online request path?"}
  G -->|"No"| H["Checkpointed, throttled batch/export"]
  G -->|"Yes"| I["Use aggregate/index/cache with strict budget"]
  E --> J["Measure rows/bytes scanned and p95/p99"]
  F --> J
  H --> K["Reconcile, monitor progress and staleness"]
  I --> J
~~~

Ask in order:

1. What percentage of the dataset does the output actually span?
2. Can you filter by tenant, ID, or partition key?
3. Can you bound the time window or relevant physical buckets?
4. Does an index cover both filters and sort order?
5. Does the API need live raw data, or can an aggregate/read model serve it?
6. If a scan is unavoidable, can it run asynchronously outside request paths?
7. Are retries, checkpoints, and reconciliation in place?
8. Are resource budgets and data permissions properly enforced?

## 18. Synthesis practice: an IoT logging system

Suppose records look like:

~~~json
{
  "eventId": "evt-9001",
  "tenantId": "tenant-7",
  "deviceId": "sensor-01",
  "severity": "ERROR",
  "eventAt": "2026-11-14T08:15:27.123Z",
  "ingestedAt": "2026-11-14T08:15:30.000Z",
  "payload": "..."
}
~~~

Requirements:

| ID | Question | Characteristics |
|---|---|---|
| Q1 | Fetch one event by ID | Point lookup |
| Q2 | Fetch 100 newest events for a device on one day | Partition/range read |
| Q3 | Fetch 100 newest ERROR events for a tenant in 24h | Status + time query |
| Q4 | Export all events for a tenant from last month | Intentional large scan |
| Q5 | Rebuild hourly summary tables | Backfill/aggregation |
| Q6 | Find events whose payload contains an arbitrary substring | Likely needs search index/specialized feature |

### 18.1. Choosing structure for Q2

Wide-column example:

~~~text
Partition key = (tenantId, deviceId, eventDay)
Clustering    = (eventAt DESC, eventId DESC)
~~~

Q2 reads just the matching partition and time slice. For Q3, a table/index keyed by `(tenantId, severity, eventDay)` clustered by time may be needed if Q3 is critical. Never run full scans on raw events for every Q3 call.

### 18.2. Turning Q4 into a batch job

Q4 asks for all of last month's events: scanning is legitimate. Still, you must:

- Verify tenant and date window from authorized context.
- Use snapshots or watermarks/CDC if export completeness is required.
- Split by day/partition or segment.
- Apply rate limits and worker caps.
- Save checkpoints per batch.
- Encrypt exported files, write a manifest, and verify checksums.
- Never load the whole output into one API server's RAM.

### 18.3. Picking the right tool for Q6

If `payload` holds text and users frequently search arbitrary substrings, full-scanning every document per search is prohibitive. Consider a full-text/search index or dedicated search engine with clear authorization and freshness SLAs.

However, if Q6 runs rarely inside one already-bounded device/day slice, scanning that bounded slice can be acceptable. **Do not introduce a new database just for one unmeasured rare query.**

## 19. Self-practice exercises

### Exercise 1: Distinguishing scan cost

A collection has 100 million documents. An API asks for the 10 latest documents where `customerId = C42`.

Explain:

1. Why `limit(10)` does not guarantee low read volume.
2. Which filter and sort the query needs.
3. Which compound index fits.
4. Which metrics in `explain("executionStats")` to inspect.
5. If C42 alone has 20 million documents, what extra boundaries are needed?

*Hint:* use `customerId` with `createdAt DESC, _id DESC`; consider time partitioning and keyset pagination per workload.

### Exercise 2: DynamoDB Scan with empty pages

A `Scan` uses `Limit = 100` and `FilterExpression` for status `FAILED`. The response returns `Items = []` with non-empty `LastEvaluatedKey`.

Explain why you cannot conclude no `FAILED` items exist, and write the continuation loop for the next page.

### Exercise 3: Cassandra and `ALLOW FILTERING`

A table is keyed by `(tenantId, deviceId, eventDay)`. Users frequently query all ERROR events for a tenant without knowing `deviceId`.

Address:

1. Why the original table cannot serve this pattern efficiently.
2. Why `ALLOW FILTERING` is not a sound default fix.
3. What read table or index layout fits.
4. If a tenant has massive traffic, what issue can a tenant-day partition hit?

### Exercise 4: Redis `SCAN` and retries

A job uses `SCAN` to process all `session:*` keys while keys are created and deleted. Explain why duplicates must be handled, why a `SCAN` pass is not a snapshot, and when another index or snapshot source is needed.

### Exercise 5: Audit export

A job must export 500 million records while writes continue.

Design:

- Segment splitting.
- Snapshot cutoff or change capture.
- Checkpoint structure.
- Read throughput limits.
- Idempotent retry rules.
- Detecting missing or duplicated records.
- Securing exported files and verifying final completeness.

### Exercise 6: Cost calculation

Suppose each full scan logically reads ~25 GiB and runs 12 times/day.

Total logical volume examined:

\[
25 \times 12 = 300\ \text{GiB/day}.
\]

This is not actual disk bytes; caches, compression, indexes, and engine behavior alter physical I/O. Compare this with an indexed approach examining 50 MiB per run, factoring in index storage and write maintenance costs.

## 20. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating `LIMIT` as a scan work cap | Query still reads massive data | Design filters/indexes and measure examined rows/keys |
| Filtering tenant in app code after fetching | Data leak risk and wasted resources | Enforce permissions and filter at source |
| Running scans on end-user endpoints | Timeouts, DBMS saturation | Bound scope or offload to async batch/export |
| Indexing every field individually | Higher write/storage overhead | Align indexes with access patterns and monitor usage |
| Assuming `IXSCAN` is always fast | Full index scans can still be huge | Inspect key bounds and keys examined |
| Using `ALLOW FILTERING` to patch Cassandra schemas | Unpredictable distributed scans | Redesign partitions/read models |
| Treating DynamoDB `Scan Limit` as post-filter count | Empty pages or missed items | Follow `LastEvaluatedKey` to completion |
| Running Redis `KEYS` repeatedly on large keyspaces | Server stalls | Use `SCAN` in batches or maintain explicit indexes |
| Stopping a scan loop on one empty page | Skips remaining data | Check cursor/continuation token properly |
| Skipping checkpoints | Failed jobs restart from zero | Persist per-segment progress |
| Non-idempotent retries | Double-counting or duplicate side effects | Deduplication, versioning, conditional writes |
| Ignoring snapshot semantics | Incomplete or inconsistent exports | Use snapshots/CDC and reconciliation |
| Running too many parallel scans | Throttling and degraded online APIs | Enforce concurrency budgets and backpressure |
| Unbounded graph traversals | Path explosion | Anchor start nodes, bound edge types/hops/timeouts |
| Ignoring TTL on export paths | Exports expired records | Apply retention filters during export |
| Measuring only average latency | Hides p99 spikes, cache churn, hotspots | Measure examined bytes/keys, p95/p99, throughput |

## 21. Conclusion

**Full data scans are not inherently wrong**, yet must be treated as deliberate decisions with clear scope, purpose, and resource budgets.

For online queries:

- Narrow data by **tenant, ID, partition key, and time range** whenever possible.
- Pick indexes/read models aligned with both **filters and sort order**.
- Cap page sizes, projections, timeouts, and touched partitions.
- Never assume `LIMIT` or post-read filters guarantee low read work.
- Inspect execution plans, examined records/keys, and p95/p99 rather than just returned row counts.

For jobs that genuinely require full scans:

- Keep them off online request paths.
- Segment, paginate, checkpoint, and retry idempotently.
- Throttle throughput/concurrency to protect primary workloads.
- Define consistency expectations while underlying data mutates.
- Reconcile outputs, secure exported data, and audit access.

**Strong NoSQL CRUD and query design is not just about returning the right data—it is knowing exactly how much data must be traversed, why, and how to bound its impact on the entire system.**
