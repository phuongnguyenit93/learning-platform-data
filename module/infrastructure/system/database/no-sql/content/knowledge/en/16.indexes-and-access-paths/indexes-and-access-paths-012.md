# Reading Query Plans, Statistics, and Explain Tools Across NoSQL Systems

## 1. Why Inspect How a Query Actually Executes?

Suppose an e-commerce application holds 5 million orders. An admin screen needs **the 20 most recent paid orders for customer C007 in tenant T01**:

```text
tenantId = T01
customerId = C007
status = PAID
sort = createdAt DESC, orderId DESC
limit = 20
```

A query can return the exact right 20 orders while reading millions of documents, dozens of partitions, or tens of thousands of graph edges. On test data with a few rows, this inefficiency stays invisible. Once data volume and concurrent traffic grow, latency, read cost, and CPU/disk load suddenly spike.

To diagnose these issues, distinguish three tool categories:

1. **Execution plan / explain:** shows which steps the DBMS intends or actually uses to execute a query: index lookups, data scans, filters, sorts, graph expansions, base document fetches, etc.
2. **Query statistics / metrics:** reports how many index entries, records, or elements were read; how many results were returned; and how much time, memory, I/O, and capacity were consumed.
3. **Tracing / profiling / monitoring:** reveals which nodes ran operations, how long each took, whether network/disk waits occurred, and behavior over time under real load.

**Not every NoSQL system has an SQL-style `EXPLAIN` command.** MongoDB provides `explain()` with execution stats; Neo4j has `EXPLAIN`/`PROFILE`; Cassandra typically relies on tracing and cluster metrics; DynamoDB reports item scan counts and consumed capacity; core Redis focuses on command monitoring, latency, and key sizes; Elasticsearch/OpenSearch exposes the Search Profile API.

This lesson teaches **which tool to open, which signals to read, and what adjustments to make**, rather than reflexively slapping on another index whenever a query looks slow.

## 2. How Do Indexes and Access Paths Relate?

A data engine must decide **how to locate matching items** before returning results.

Conceptual comparison:

```text
Query: tenant=T01 AND status=PAID, newest first, limit 20
                                    |
               +--------------------+-------------------+
               |                                        |
               v                                        v
       No suitable index                         Suitable index
               |                                        |
       Scan many records                         Seek key range
               |                                        |
       Filter tenant/status                      Scan index slice
               |                                        |
          Heavy sort                             Already ordered?
               |                                        |
            Top 20                                    Top 20
```

These are two illustrative possibilities, **not the only two choices every optimizer has**. An indexed query can still touch many documents; an optimizer may choose a scan when datasets are small, selectivity is low, or estimated cost favors it. Some NoSQL engines fix access paths strictly by partition key rather than picking plans dynamically.

### Terms to Recognize

| Term | Meaning | Question when reading a plan |
|---|---|---|
| **Point lookup** | Lookup by exact key | Does it touch only the needed key/partition? |
| **Index scan / seek** | Traverse an index structure | Which index is used, and how many entries are examined? |
| **Full scan** | Inspect many/all records in scope | Is scanning justified, or is an access path missing? |
| **Fetch / document read** | Retrieve base record after index lookup | Must it read the base document for every candidate? |
| **Filter** | Discard records failing predicates | Does filtering run after reading far too much data? |
| **Sort** | Order results | Does it exploit index order, or spill to memory/disk? |
| **Aggregation** | Group and compute metrics | Must it hold huge intermediate state? |
| **Graph expand** | Traverse edges from nodes | Do fan-out and hop counts explode? |
| **Partition read** | Read data slice by partition key | Does it hit too many partitions/nodes? |
| **Covered query** | Satisfy results purely from index data | Does it skip fetching base documents? |

An effective plan is judged against **the specific query, real dataset, and latency target**, not by whether stage names sound impressive.

## 3. Reading Three Core Numbers: Examined, Returned, and Duration

Suppose the engine reads 100,000 candidates and filters down to 20 results. Look at the ratio:

\[
\text{Read amplification} =
\frac{\text{data units examined}}{\max(1,\text{results returned})}
\]

Reading 100,000 documents to return 20 gives a 5,000:1 document ratio. **That is a signal to investigate, not an absolute error threshold.** An analytical aggregation legitimately scans many records; a point lookup does not.

Another key ratio is *selectivity*:

\[
\text{Selectivity} =
\frac{\text{records matching condition}}{\text{records in evaluated scope}}
\]

A predicate retaining 1% of data is far more selective than one retaining 90%. In practice, **index ordering, field correlation, tenant skew, and sort clauses** decide whether an index pays off.

### Never Equate Different Counters

- **Index entries/keys examined:** how many index entries were inspected; can exceed document count due to multikey arrays, `$or` branches, or index layout.
- **Documents/records examined:** how many base records were read/evaluated.
- **Items scanned:** how many items the datastore evaluated; need not equal items returned.
- **Rows/operators in plan:** intermediate rows flowing through a stage, not necessarily final output rows.
- **Result count:** final items returned after filters, sort, and limit.
- **Elapsed time:** affected by CPU, caches, I/O, network, concurrency, serialization, scheduling, and client overhead.

A plan reporting `nReturned = 0` while scanning millions of documents can still be a severe bottleneck. **Never divide by zero or dismiss zero-result queries while ignoring total read work.**

## 4. Running Query Example

Suppose a MongoDB `orders` collection has this schema:

```javascript
{
  _id: "ORD-1001",
  tenantId: "T01",
  customerId: "C007",
  status: "PAID",
  createdAt: ISODate("2026-11-10T08:30:00Z"),
  totalVnd: 520000,
  shipping: { city: "Hanoi" },
  items: [
    { sku: "P10", quantity: 2 },
    { sku: "P20", quantity: 1 }
  ]
}
```

Target query pattern:

```javascript
db.orders.find(
  {
    tenantId: "T01",
    customerId: "C007",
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
```

When reading explain/diagnostic tools across systems, ask the same set of questions:

1. Does it **filter by tenant and customer keys first** before reading large datasets?
2. Where is the `status` condition applied?
3. Is `createdAt DESC, _id DESC` ordering supported by an index or sort key?
4. How many candidates must the engine read to return 20?
5. Must it buffer intermediate data in memory or disk for sorting/grouping?
6. Is latency stable under real load and data mutations?

Different NoSQL systems answer these questions with **different tools**.

## 5. MongoDB: `explain()` and Key Stages

MongoDB explains how a query executes. In `mongosh`:

```javascript
db.orders.find({
  tenantId: "T01",
  customerId: "C007",
  status: "PAID"
})
.sort({ createdAt: -1, _id: -1 })
.limit(20)
.explain("executionStats");
```

Common verbosity modes:

| Mode | Core meaning | When to use |
|---|---|---|
| `queryPlanner` | Winning plan and candidate plans | Inspect basic access path |
| `executionStats` | Winning plan plus stats from explain execution | Check keys/docs examined |
| `allPlansExecution` | Adds plan-selection stats across candidate plans | Investigate why optimizer chose a plan |

**Note:** `explain()` uses explain execution/instrumentation mechanics and does not automatically reflect full end-user latency or normal plan-cache behavior. Output JSON layout also evolves across MongoDB versions and execution engines. Never write brittle code hardcoding exact JSON stage paths across all versions.

### 5.1. Fields to Inspect First

In `executionStats`, key fields are:

```text
queryPlanner.winningPlan    -> chosen execution plan
executionStats.nReturned   -> documents returned
executionStats.totalKeysExamined
                            -> index entries inspected
executionStats.totalDocsExamined
                            -> base documents inspected
executionStats.executionTimeMillis
                            -> runtime measured during explain
executionStats.executionStages
                            -> detailed execution stage tree
```

**Hypothetical** example:

```json
{
  "executionStats": {
    "nReturned": 20,
    "executionTimeMillis": 190,
    "totalKeysExamined": 0,
    "totalDocsExamined": 750000
  }
}
```

If a plan reveals a `COLLSCAN` or broad scan to return 20 orders, inspect indexes and query predicates. Never treat these illustrative numbers as a real MongoDB benchmark.

### 5.2. Recognizing `COLLSCAN`, `IXSCAN`, and `FETCH`

A common stage pattern:

```text
LIMIT
  |
  SORT
   |
  COLLSCAN
```

`COLLSCAN` indicates a collection scan. Across 5 million documents, scanning can be expensive, especially when only 20 results are needed.

With a suitable index, you might see:

```text
LIMIT
  |
 FETCH
  |
IXSCAN
```

- `IXSCAN`: traverses index entries.
- `FETCH`: retrieves base documents when extra fields or filters are needed.
- `LIMIT`: stops early once enough results pass earlier stages.

The absence of a **`SORT`** stage can indicate index ordering satisfied the sort, yet always verify the actual plan. Likewise, `IXSCAN` does not guarantee efficiency if it scans millions of index entries to return a tiny result set.

**Version note:** MongoDB supports multiple execution engines, such as classic and slot-based execution (SBE). Some explain outputs show `queryPlan`, `slotBasedPlan`, or differing stage layouts. Read the operational semantics and summary counters rather than expecting every plan to look like an identical `IXSCAN → FETCH` tree.

### 5.3. Creating a Query-Aligned Index

For equality filters on `tenantId`, `customerId`, `status` followed by descending sort on `createdAt` and `_id`:

```javascript
db.orders.createIndex({
  tenantId: 1,
  customerId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
});
```

After creating the index, re-run `explain("executionStats")` with **the exact same filter, sort, projection, and limit**. Ask:

- Did `totalDocsExamined` drop sharply?
- Is `totalKeysExamined` reasonable relative to `nReturned`?
- Was an expensive `SORT` stage eliminated?
- Did the optimizer pick the intended index or another one?
- Are write cost and index size acceptable?

This index works well because equality fields precede ordering fields. Still, **no single index order fits every query**. If the query adds a range condition on `totalVnd`, revisit range placement relative to sorting and dominant queries.

### 5.4. `hint()` Is for Diagnosis, Not the First Fix

You can force an index to compare plans:

```javascript
db.orders.find({
  tenantId: "T01",
  customerId: "C007",
  status: "PAID"
})
.sort({ createdAt: -1, _id: -1 })
.hint({
  tenantId: 1,
  customerId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
})
.explain("executionStats");
```

`hint` helps analyze a specific path. Yet hardcoding hints long-term can turn suboptimal as data distributions, schemas, or optimizer versions change. Use hints deliberately with benchmarks and maintenance plans, never as a default band-aid.

### 5.5. Index Scans Can Still Be Expensive

Suppose the index is:

```javascript
db.orders.createIndex({ status: 1 });
```

If 95% of orders are `PAID`, an index solely on `status` helps very little. Querying tenant `T01`, customer `C007` still examines huge numbers of `PAID` orders across other tenants and customers.

A plan using `IXSCAN` with:

```text
totalKeysExamined = 800000
totalDocsExamined = 500000
nReturned = 20
```

still risks severe slowdowns. **Stage names matter far less than total work done and access-path alignment.**

### 5.6. Covered Queries and Projection

When all filtered and returned fields sit inside the index per database rules, the query can run as a **covered query** without fetching base documents, reducing I/O.

Example:

```javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
});

db.orders.find(
  { tenantId: "T01", status: "PAID" },
  { _id: 1, status: 1, createdAt: 1 }
)
.sort({ createdAt: -1, _id: -1 })
.limit(20)
.explain("executionStats");
```

Check whether `totalDocsExamined` drops to 0 and whether the plan projects directly from the index. **Never assume adding a projection makes a query covered**: if any requested field is missing from the index, or multikey/collation restrictions apply, a `FETCH` still occurs.

### 5.7. Multikey, `$elemMatch`, and Array Conditions

For the `items` array:

```javascript
db.orders.find({
  tenantId: "T01",
  items: {
    $elemMatch: {
      sku: "P10",
      quantity: { $gte: 2 }
    }
  }
});
```

`$elemMatch` ensures both predicates match **the same item**, unlike two separate dot-notation predicates that can match across two different elements. A multikey index on an array path can generate more index entries than documents. When reading `explain`, remember **one document can produce multiple index entries**.

Never jump to assuming `totalKeysExamined > totalDocsExamined` is a bug; it is often normal for multikey or range scans.

### 5.8. Aggregations and Memory-Heavy Stages

MongoDB also supports `explain` on aggregation pipelines:

```javascript
db.orders.explain("executionStats").aggregate([
  {
    $match: {
      tenantId: "T01",
      status: "PAID"
    }
  },
  {
    $group: {
      _id: "$customerId",
      totalPaidVnd: { $sum: "$totalVnd" }
    }
  },
  { $sort: { totalPaidVnd: -1 } },
  { $limit: 10 }
]);
```

Check whether `$match` pushes down into an index scan, whether `$group`/`$sort` consume excessive memory or track too many groups, and how stages display in your version. **Moving `$limit` ahead of `$group` to speed things up breaks correctness**: preserve semantics before optimizing.

### 5.9. Observing Live Queries Beyond `explain`

A single `explain` cannot replace monitoring. MongoDB also provides tools such as **the database profiler, diagnostic slow logs, `currentOp`, and query-shape tracking** depending on version and deployment. Use them to catch real slow queries, concurrency spikes, plan flips, and cache effects.

The profiler can log sensitive query predicates and add overhead. Enable it at scoped levels with strict retention and access controls; never run unbounded full profiling on production just to inspect one query.

## 6. Redis: No General Optimizer Plan for Key–Value Commands

Core Redis executes explicit **commands** such as `GET`, `HGET`, `ZRANGE`, `SMEMBERS`, or `SCAN`. In key–value workloads, most commands follow fixed data-structure paths by key; there is no `EXPLAIN GET key` equivalent to MongoDB's `explain`.

Example:

```redis
HSET order:T01:ORD-1001 status PAID totalVnd 520000
HGET order:T01:ORD-1001 status
HGETALL order:T01:ORD-1001
```

Those two read commands differ in **returned payload volume**. `HGET` reads one field; `HGETALL` reads every field in the hash. On huge hashes, even an exact key lookup with `HGETALL` consumes CPU, network bandwidth, and client memory.

### 6.1. `SLOWLOG`: Which Commands Take Server Processing Time?

```redis
SLOWLOG GET 10
SLOWLOG LEN
```

`SLOWLOG` records commands whose execution time exceeded a configured threshold, helping identify slow server commands.

**Critical limitation:** Redis `SLOWLOG` measures **server-side command execution time**, not end-to-end application latency including network transit and sending large responses to clients. Low `SLOWLOG` timings do not prove users are free of network, connection-pool, or response-parsing delays.

Never change `slowlog-log-slower-than` or `slowlog-max-len` casually in production; consider overhead, potential exposure of command arguments in logs, and operational policy.

### 6.2. `INFO commandstats`: Which Commands Dominate Load?

```redis
INFO commandstats
```

Command statistics report call counts, cumulative processing time, average time, and other counters depending on version. For instance, if `HGETALL` runs millions of times and eats unexpected CPU, switching to `HMGET` for only needed fields can cut cost.

**Cumulative counters do not tell what each user request did** without application metrics and tracing. Compare counter deltas over time rather than staring at one raw snapshot.

### 6.3. `LATENCY` and Health Telemetry

```redis
LATENCY LATEST
LATENCY DOCTOR
INFO stats
INFO memory
```

Depending on configuration and version, latency diagnostics help catch spikes caused by internal events, I/O, forks, or heavy commands. `INFO memory` tracks memory usage and pressure—it is not an execution plan for a `GET`.

### 6.4. `KEYS`, `SCAN`, and Searching by Attribute

Never run:

```redis
KEYS order:*
```

inside a public endpoint to search orders, because `KEYS` scans the entire keyspace and can stall the server at high key counts.

```redis
SCAN 0 MATCH order:T01:* COUNT 100
```

`SCAN` iterates incrementally rather than blocking in one giant sweep, yet:

- `COUNT` is a **work hint**, not a guarantee of returning exactly 100 keys per call.
- You must keep advancing the returned cursor until it returns to the termination cursor.
- While the keyspace mutates, `SCAN` can return duplicates or miss newly added keys compared to a frozen snapshot.
- `SCAN` is still a keyspace traversal, **not a replacement for secondary indexes on frequent lookup endpoints**.

If queries frequently filter by status, category, or price, maintain proper business indexes, a dedicated search engine, or another datastore—and monitor index-to-source sync cost.

### 6.5. Finding "Big Keys" and Bounding Returned Elements

For large sets, `SMEMBERS` dumps every element; for large sorted sets, bound `ZRANGE` to reasonable slices. Low server CPU time helps little if a multi-megabyte payload chokes clients.

Inspect element counts by data type:

```redis
HLEN order:T01:ORD-1001
SCARD orders:by-status:T01:PAID
ZCARD orders:by-time:T01
MEMORY USAGE order:T01:ORD-1001
```

Inspection commands carry their own costs and permissions. On large clusters, sample carefully and avoid heavy key-inspection scans during peak traffic.

**How to read Redis performance:** ask "which command, on which data structure, how large is the key/element count, how long on the server, how long at the client, and is it called too often?"

## 7. DynamoDB: Query/Scan and `ConsumedCapacity`

DynamoDB differs from MongoDB in that tables organize data by **partition key**, optional sort key, and secondary indexes. Efficient access paths are **`GetItem` or `Query` with matching keys**, not arbitrary ad-hoc attribute filtering.

Suppose a table holds:

```text
PK = "TENANT#T01#CUSTOMER#C007"
SK = "ORDER#2026-11-10T08:30:00Z#ORD-1001"
status = "PAID"
totalVnd = 520000
```

### 7.1. Reading Keyed Query Metrics

A low-level Query API request:

```json
{
  "TableName": "Orders",
  "KeyConditionExpression": "#pk = :pk AND begins_with(#sk, :prefix)",
  "ExpressionAttributeNames": {
    "#pk": "PK",
    "#sk": "SK"
  },
  "ExpressionAttributeValues": {
    ":pk": { "S": "TENANT#T01#CUSTOMER#C007" },
    ":prefix": { "S": "ORDER#" }
  },
  "Limit": 20,
  "ReturnConsumedCapacity": "TOTAL"
}
```

The request pins a known `PK` to target one partition and a sort-key prefix. `ReturnConsumedCapacity` reports capacity consumed by the call at the requested detail level.

### 7.2. Key Response Statistics

Fields to understand:

| Field | Interpretation |
|---|---|
| `Count` | Items returned in this response after filtering |
| `ScannedCount` | Items evaluated before applying `FilterExpression` in this request |
| `ConsumedCapacity` | Capacity consumed by the operation per requested reporting mode |
| `LastEvaluatedKey` | Indicates remaining results to fetch on the next page |
| `Items` | Returned items |

**Limitations:** `ScannedCount` is not "total items in the table," and `ConsumedCapacity` cannot be inferred from `Count` alone. Response metrics describe a single request/page, not the whole logical query if the client pages across multiple calls.

### 7.3. Why `FilterExpression` Does Not Replace a Keyed Access Path

Suppose you add:

```json
{
  "FilterExpression": "#status = :paid",
  "ExpressionAttributeNames": {
    "#status": "status"
  },
  "ExpressionAttributeValues": {
    ":paid": { "S": "PAID" }
  }
}
```

These are extra Query request fields, not a standalone request JSON.

`FilterExpression` runs **after DynamoDB reads the items matching `KeyConditionExpression` in that page**. Thus, discarding non-matching items does not shrink read work or consumed capacity.

Example:

```text
KeyCondition reads/evaluates 100 items
FilterExpression retains 4 items

ScannedCount = 100
Count        = 4
```

This is illustrative, not real metrics from a live request. If the dominant pattern is "PAID orders by tenant and time" while the table is keyed only by customer, design a **GSI or alternate key structure** to put `status` into the key path instead of relying solely on filters.

### 7.4. `Limit` and Pagination

In DynamoDB, `Limit` caps the number of items evaluated in a single `Query` request (alongside system page limits); it does not guarantee returning `Limit` items after filtering.

Therefore:

```text
Count = 0
LastEvaluatedKey = present
```

**does not mean no more data exists.** Clients must continue paging with `ExclusiveStartKey` until `LastEvaluatedKey` is absent or an API page/budget cap is reached.

### 7.5. `Query` vs `Scan`

- `GetItem`: retrieves one item given the full primary key.
- `Query`: reads a range by partition key and supported sort-key conditions on a table or index.
- `Scan`: sweeps across items in a table or index, typically expensive on large tables.

Never say `Scan` is always wrong: it fits exports, batch jobs, or rare admin analytics. Yet using `Scan` on an online endpoint seeking 20 orders for one customer out of millions signals **keys/indexes misaligned with access patterns**.

### 7.6. Monitoring and DynamoDB Limits

Beyond response metadata, monitor **CloudWatch** and operational telemetry such as:

- Consumed read/write capacity and throttle limits.
- Latency of successful operations.
- Throttled requests and errors.
- Impact of hot key distributions (*hot partitions*).
- Table and GSI capacity utilization.

DynamoDB has no MongoDB-style `EXPLAIN` for every Query. **Key design, item read counts, and consumed capacity** are the primary diagnostics for access paths. GSIs carry their own consistency and write costs; never look at one fast Query and ignore write amplification across multiple indexes.

## 8. Cassandra: CQL Tracing, Partition Keys, and Cluster Metrics

Cassandra prioritizes queries by **partition key** and **clustering columns**. It does not act like a cost-based optimizer picking arbitrarily among equivalent plans for any CQL statement.

Suppose table:

```sql
CREATE TABLE orders_by_customer (
    tenant_id text,
    customer_id text,
    created_at timestamp,
    order_id text,
    status text,
    total_vnd bigint,
    PRIMARY KEY ((tenant_id, customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

This access path is built for orders of **one customer inside one tenant**.

### 8.1. Proper Query With Partition Key

```sql
SELECT order_id, created_at, status, total_vnd
FROM orders_by_customer
WHERE tenant_id = 'T01'
  AND customer_id = 'C007'
  AND created_at >= '2026-11-01T00:00:00Z'
  AND created_at < '2026-12-01T00:00:00Z'
LIMIT 20;
```

With both `tenant_id` and `customer_id`, the coordinator targets the exact partition. Clustering predicates bound the slice along on-disk clustering order. Verify exact clustering range syntax and restrictions against your CQL version and table schema.

### 8.2. CQL Tracing in `cqlsh`

```sql
TRACING ON;

SELECT order_id, created_at, status, total_vnd
FROM orders_by_customer
WHERE tenant_id = 'T01'
  AND customer_id = 'C007'
LIMIT 20;

TRACING OFF;
```

When tracing is enabled with proper permissions/configuration, `cqlsh` prints a session trace showing server steps such as coordinator routing, replica requests, SSTable reads, and microsecond timings.

Traces vary across Cassandra versions, topologies, caches, queries, consistency levels, and cluster health. Tracing adds overhead; **never leave it enabled on all production traffic for routine monitoring**.

### 8.3. What to Look For in a Trace?

- Which coordinator handled the query?
- How many replicas and partitions were contacted?
- Were there delays from replicas, disk I/O, compaction, or tombstones?
- Are there signs of reading far more data than returned?
- How does trace duration compare to client-observed latency?
- Did the query read one oversized partition or fan out across many?

Explicit partition-key queries normally bound read scope far more tightly than scans over non-key columns.

### 8.4. `ALLOW FILTERING` Is Not Equivalent to an Appropriate Index

Unsuitable query against the customer-keyed table:

```sql
SELECT *
FROM orders_by_customer
WHERE status = 'PAID';
```

`status` is neither a partition key nor a clustering column here. In most cases CQL rejects this or demands `ALLOW FILTERING`, depending on schema/indexes. Forcing `ALLOW FILTERING` lets the query read and discard massive data; **that is never a sign of an optimized query**.

If finding `PAID` orders by tenant and month is frequent, design a dedicated read table:

```sql
CREATE TABLE orders_by_status_month (
    tenant_id text,
    status text,
    month_bucket text,
    created_at timestamp,
    order_id text,
    customer_id text,
    total_vnd bigint,
    PRIMARY KEY ((tenant_id, status, month_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

The trade-off is synchronizing this view when orders change status or are deleted. For huge tenants, monthly buckets may still grow large; verify data sizes and skew.

### 8.5. Operational Statistics

Beyond tracing, Cassandra offers cluster tools and metrics such as:

```text
nodetool tablestats
nodetool tablehistograms <keyspace> <table>
```

Depending on version, these show table stats, latency histograms, and SSTable/partition/tombstone distributions. Also monitor client-side latency, read/write timeouts, compaction backlogs, GC pauses, disk I/O, and partitions/rows read.

Particularly in LSM-trees, **tombstone buildup or oversized partitions** can slow queries even when the exact partition key is known. Tuning Cassandra goes far beyond "has `WHERE partition_key`."

## 9. Neo4j: `EXPLAIN` vs `PROFILE`

In Neo4j, Cypher describes graph patterns. Tools:

- **`EXPLAIN`:** generates the planned execution tree **without running the query**.
- **`PROFILE`:** executes the query and collects actual per-operator metrics.

Graph example:

```text
(Customer {tenantId:T01, customerId:C007})
             |
          [:PLACED]
             |
             v
       (Order {status:PAID})
             |
          [:HAS_LINE]
             |
             v
          (OrderLine)
```

### 9.1. Inspecting a Plan Without Execution

```cypher
EXPLAIN
MATCH (c:Customer {tenantId: 'T01', customerId: 'C007'})
      -[:PLACED]->(o:Order)
WHERE o.tenantId = 'T01'
  AND o.status = 'PAID'
RETURN o.orderId AS orderId
ORDER BY orderId
LIMIT 20;
```

Plans may show operators such as:

- `NodeIndexSeek`: locates starting nodes via index.
- `NodeByLabelScan`: scans all nodes carrying a label.
- `Expand(All)` or expand variants: traverses relationships.
- `Filter`: checks property predicates.
- `Sort`: sorts rows.
- `Limit`: caps output rows.
- `CartesianProduct`: pairs two disconnected branches without join predicates.

**Operator names and layouts evolve** across planner/runtime versions. Focus on which anchor nodes start the plan, how many edges expand, and how intermediate row counts grow.

### 9.2. `PROFILE` to Measure Actual Work

```cypher
PROFILE
MATCH (c:Customer {tenantId: 'T01', customerId: 'C007'})
      -[:PLACED]->(o:Order)
WHERE o.tenantId = 'T01'
  AND o.status = 'PAID'
RETURN o.orderId AS orderId
ORDER BY orderId
LIMIT 20;
```

Depending on version and runtime, profiles report:

| Metric / operator | Meaning |
|---|---|
| `Rows` | Actual rows flowing through each operator |
| `DbHits` | Storage/data access operations per Neo4j accounting |
| `Estimated Rows` | Planner estimate compared against actual `Rows` |
| Page cache hits/misses | Whether reads came from cache or storage |
| `Expand` | Relationship traversal work from nodes |
| `Sort`/`Eager` | Potential memory buffering of intermediate rows |
| `CartesianProduct` | Can explode into massive combinations if unintended |

**Warning:** `PROFILE` **executes the query**. Putting `PROFILE` in front of `CREATE`/`MERGE`/`SET`/`DELETE` mutates real data. Only profile write queries in controlled environments/transactions. Use `EXPLAIN` to inspect plans safely before execution.

### 9.3. Indexing Anchor Nodes

If queries frequently look up Customers by tenant and ID:

```cypher
CREATE INDEX customer_lookup IF NOT EXISTS
FOR (c:Customer)
ON (c.tenantId, c.customerId);
```

Once the index is online, re-run `EXPLAIN`/`PROFILE` to verify the planner picks an index seek. Graph queries can still run slowly if node `C007` has **millions of `PLACED` edges**: the index finds the starting node, yet does not eliminate the cost of traversing all attached edges.

### 9.4. Beware Fan-Out and Multi-Hop Traversals

A deep traversal:

```cypher
MATCH p = (s:Service {serviceId: 'API'})
          -[:DEPENDS_ON*1..4]->(target:Service)
RETURN target.serviceId, length(p) AS hops
LIMIT 100;
```

Capping output at `LIMIT 100` **does not guarantee traversing only 100 paths**. On dense or cyclic graphs, intermediate paths can explode combinatorially. Inspect expansion operators, `Rows`, `DbHits`, and per-hop predicates. Constrain hop depth, relationship types, anchor nodes, timeouts, and path uniqueness semantics per domain rules.

### 9.5. Spotting Unintended Cartesian Products

```cypher
MATCH (c:Customer {tenantId: 'T01'}),
      (p:Product {tenantId: 'T01'})
RETURN c.customerId, p.sku;
```

With 10,000 Customers and 10,000 Products, two disconnected patterns generate **100 million pairs**. A `CartesianProduct` operator in a plan is a red flag asking "do we really intend to pair every customer with every product?" If the goal is products a customer bought, connect them via **relationship patterns** rather than joining two unlinked sets.

## 10. Elasticsearch/OpenSearch: Search Profile API and Search Statistics

Elasticsearch/OpenSearch often runs as a search/read model alongside a primary database. Access paths rely on indexes, shards, and inverted indexes, distinct from Redis point lookups or DynamoDB partition keys.

Example filtering by keyword, numeric range, and sort:

```http
POST /orders_search/_search
Content-Type: application/json

{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantId": "T01" } },
        { "term": { "status": "PAID" } },
        { "range": { "totalVnd": { "gte": 200000 } } }
      ]
    }
  },
  "sort": [
    { "createdAt": { "order": "desc" } },
    { "orderId": { "order": "desc" } }
  ],
  "size": 20
}
```

This assumes `tenantId`, `status`, and `orderId` use exact/sortable mappings (such as `keyword`), `totalVnd` is numeric, and `createdAt` is `date`. On analyzed `text` fields, `term` queries and sorting behave differently; always check real mappings.

### 10.1. Enabling Profiling Deliberately

```http
POST /orders_search/_search
Content-Type: application/json

{
  "profile": true,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantId": "T01" } },
        { "term": { "status": "PAID" } }
      ]
    }
  },
  "size": 20
}
```

With profiling enabled, responses include per-shard breakdowns of:

- Which query components executed.
- Relative time spent across query stages.
- Collector and sub-query breakdowns.
- How query branches were evaluated.

**Key limitation:** profiling adds overhead, and internal profiler timings usually **do not equal total end-to-end latency** (omitting scheduling, queuing, network, fetch/serialization, or unprofiled phases depending on version). Never enable `"profile": true` on all production requests.

### 10.2. Reading Search API Response Statistics

Responses typically include:

```text
took                 -> search-engine reported processing time
timed_out            -> whether the query hit its timeout
_shards.total        -> shards involved
_shards.failed       -> whether any shard failed
hits.total           -> total hits (subject to track_total_hits policy)
hits.hits            -> hits for the current page
profile              -> profiling breakdown when requested
```

Never confuse **`hits.total` with documents scanned**. When total-hit tracking is capped, `hits.total` reports a lower bound (`gte`) rather than an exact count. Check `relation` and `track_total_hits` when exact counts matter.

### 10.3. `_explain` Differs From Search Profile

Search engines also offer a `_explain` endpoint explaining **why one specific document matched and how its score was computed**. That is not a cluster-wide execution plan.

- **Document Explain:** answers "why did this document match and get this score?"
- **Search Profile:** answers "where did query execution spend time across search components?"
- **Search metrics / slow logs:** answer "are live queries slow under load, and which shards struggle?"

Pick the right tool for the question rather than seeing the word "explain" and expecting MongoDB-style `COLLSCAN/IXSCAN`.

### 10.4. Shards, Mappings, and Sorting

Queries spanning multiple shards collect partial results from each shard and merge/sort them for the final page. Latency depends on shard count, filters, cardinality, caches, index dictionaries, node resources, and sorting.

Repeated filters benefit from filter caches; on continuously mutating data, cache hit rates and index maintenance matter too. Never assume a query that is fast on a fresh small index with few shards keeps the same cost as data and shard counts multiply.

## 11. Couchbase: An Example NoSQL System With Its Own `EXPLAIN`

Couchbase supports SQL++ (formerly N1QL) queries via its Query service and indexes. It is a helpful example because **it is NoSQL yet provides an SQL-like planner `EXPLAIN`**.

Conceptual example:

```sql
EXPLAIN
SELECT o.orderId, o.status, o.createdAt
FROM orders AS o
WHERE o.tenantId = "T01"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

In real deployments, `orders` must resolve to the proper bucket/scope/collection keyspace; the query merely illustrates common syntax.

Plans can contain operators like **`IndexScan`, `Fetch`, `Filter`, `Order`, `Limit`**, or version-specific variants. Check:

- Does it use a secondary index or fall back to a primary/broad scan?
- Does a `Fetch` stage read base documents?
- Does sorting occur after fetching many records?
- How far do predicates push down into the index scan?

Beyond `EXPLAIN`, Query service profiling and metrics measure actual timings and item counts. Verify profiling switches, output schemas, and metric scopes against your Couchbase version.

**General lesson:** another document engine may expose `EXPLAIN`, yet its operator names and index mechanics differ from MongoDB; understand the engine's model rather than matching keywords blindly.

## 12. Quick Comparison of Tools Across Systems

| System | Primary inspection tools | Access-path signals | Common misreadings |
|---|---|---|---|
| MongoDB | `explain("executionStats")`, profiler/metrics | `IXSCAN`, `COLLSCAN`, `FETCH`, keys/docs examined | `IXSCAN` doesn't guarantee low work; explain isn't user latency |
| Redis | `SLOWLOG`, `INFO commandstats`, `LATENCY`, key cardinality | Command type, key size, server duration | `SLOWLOG` excludes network and client latency |
| DynamoDB | `Count`, `ScannedCount`, `ConsumedCapacity`, CloudWatch | `GetItem`/`Query` by key vs `Scan`; post-read filter | `FilterExpression` doesn't save reads like an index |
| Cassandra | `TRACING ON`, cluster metrics / `nodetool` | Partition/clustering keys, replica reads, tombstones | Tracing is not a general SQL-style optimizer plan |
| Neo4j | `EXPLAIN`, `PROFILE` | Index seek, label scan, expand, `Rows`/`DbHits` | `PROFILE` actually executes write queries |
| Elasticsearch/OpenSearch | `profile: true`, Search API stats, slow logs | Shards, query/collector time, search/fetch | Profiler timings don't cover all end-to-end steps |
| Couchbase | SQL++ `EXPLAIN`, Query metrics/profile | Index scan, fetch, filter, order | Version-specific format; index doesn't guarantee covered |

Tool selection must follow **the system's own query architecture**. No single counter equates Redis commands, DynamoDB capacity units, and Neo4j `DbHits` directly.

## 13. A Repeatable Process for Investigating Slow Queries

Suppose `GET /orders?status=PAID` shows high p95 latency. Never start by adding random indexes. Follow a structured workflow:

### Step 1 — Confirm the Exact Question and Invariants

Write down:

```text
Query name: ListPaidOrdersForCustomer
Principal: tenant from authentication
Filter: tenantId = ?, customerId = ?, status = PAID
Sort: createdAt DESC, _id DESC
Limit: 20
SLA: p95 <= product-defined threshold
Consistency: is an eventual read model acceptable or must it read source?
```

Never optimize by dropping authorization filters or mandatory business predicates.

### Step 2 — Capture a Contextual Baseline

Measure:

- p50/p95/p99 latency at both API and database layers.
- Dataset size, tenant counts, and `PAID` order share.
- QPS and concurrency during measurement.
- Cache hit ratio, CPU, memory, disk I/O, network, and throttling.
- Returned vs examined counts using each system's tools.

**Never compare a cold-cache run on environment A against a warm-cache run on environment B and claim the new index made it faster.**

### Step 3 — Use the Right Tool to Inspect the Read Path

```text
MongoDB       -> explain executionStats
Redis         -> SLOWLOG + INFO + size/cardinality + app latency
DynamoDB      -> ReturnConsumedCapacity + Count/ScannedCount
Cassandra     -> cqlsh TRACING + cluster metrics
Neo4j         -> EXPLAIN, then PROFILE for read MATCH queries
Elasticsearch -> search profile + took/shard stats/slow logs
Couchbase     -> EXPLAIN + query metrics
```

Not every tool prints a tree-shaped execution plan. The goal is seeing **the actual access path and work performed**.

### Step 4 — Pinpoint Where Cost Comes From

Common culprits:

1. **Over-broad reads:** full scans, missing partition keys, or wide ranges.
2. **Misaligned indexes:** an index exists, yet filters/sorts cannot exploit it well.
3. **Low selectivity:** common status where a single-field index narrows too little.
4. **Heavy sort/group:** reading and sorting millions of candidates.
5. **Hot keys/partitions:** one tenant/customer concentrates data or traffic.
6. **Graph fan-out:** high-degree nodes or deep multi-hop traversals.
7. **Tombstones/compaction:** dead data inflating storage-engine reads.
8. **External bottlenecks:** network, connection pools, throttling, GC, serialization, or downstream services.

Not every slow query comes from a missing index.

### Step 5 — Propose Small Changes and Re-Measure

Targeted fixes:

- Compound index matching equality + sort/range in MongoDB.
- Replacing `Scan` with `Query` on a PK/GSI in DynamoDB.
- Designing an access-pattern table in Cassandra.
- Anchoring graph traversals on indexed nodes and bounding hops/relationships.
- Eliminating `KEYS` and `HGETALL` on large Redis structures.
- Replacing broad regex/wildcards with proper search queries and bounded inputs.

Verify every change preserves **identical query semantics**. A query that got faster by dropping a tenant filter or skipping an `$or` branch is broken, not optimized.

### Step 6 — Check Write and Operational Costs

Adding an index speeds reads while also:

- Increasing storage footprint.
- Adding write-time index maintenance.
- Slowing bulk imports and updates.
- Increasing replication and backup costs.
- Risking hot partitions or adding read-model sync complexity.

Evaluate **total cost and SLOs**, not one isolated read query.

### Step 7 — Observe Post-Deployment

Track metrics by query name/shape, p95/p99 latency, examined counts, timeout/throttle errors, and read-model lag. Compare before/after under matched conditions or via canary rollouts, with rollback ready if other queries regress.

## 14. Practical Scenario: Why Does an Indexed Query Still Scan So Much?

Suppose MongoDB has:

```javascript
db.orders.createIndex({ status: 1 });
```

And the API runs:

```javascript
db.orders.find({
  tenantId: "T01",
  customerId: "C007",
  status: "PAID"
})
.sort({ createdAt: -1 })
.limit(20)
.explain("executionStats");
```

When `status = PAID` is very common, `{status: 1}` may scan huge numbers of index entries, fetch documents, filter tenant/customer afterward, and run an in-memory sort. You see:

```text
nReturned: small
totalKeysExamined: huge
totalDocsExamined: substantial
winningPlan: uses IXSCAN yet still performs heavy work
```

An index aligned to the access pattern:

```javascript
db.orders.createIndex({
  tenantId: 1,
  customerId: 1,
  status: 1,
  createdAt: -1
});
```

narrows on all three equality predicates and traverses in `createdAt` order. If deterministic ordering on tied timestamps is required, include `_id` in both sort and index and re-evaluate.

### What You Must NOT Infer From This Example

- Never assume the planner will automatically pick the new index on every dataset.
- Never claim a specific speedup factor without measuring.
- Never claim `{status: 1}` is universally useless; another workload might benefit from it.
- Never assume the same index optimizes customer queries, date-range queries, array SKU queries, and aggregations.

**The job of `explain` and benchmarks is replacing those assumptions with evidence.**

## 15. Sample Data, Selectivity, and Representativeness

A plan that flies on 100 test rows can crawl on 5 million production rows due to:

- Different status ratios (5% PAID vs 95% PAID).
- A few giant tenants dominating the collection.
- Heavily skewed `customerId` distributions.
- Some documents holding huge `items` arrays.
- Tied `createdAt` timestamps affecting sorting and pagination.
- Recent deletes leaving tombstones and fragmentation.
- Fragmentation and cache pressure shifting over time.
- Concurrent requests and live write loads.

Benchmark across at least these slices:

| Test slice | Why it is needed |
|---|---|
| Small vs giant tenants | Exposes load skew |
| Common vs rare statuses | Tests index selectivity |
| Matching vs zero-result queries | Spots wasteful scans |
| First page vs deep pages | Tests pagination stability |
| Small vs large documents | Measures fetch/serialization cost |
| Warm vs cold cache | Measures true storage I/O |
| Low vs peak traffic | Exposes contention and throttling |
| Narrow vs wide range queries | Tests index bounds and sorting |

Never report a bare "5 ms query" without stating dataset size, query shape, and test conditions.

## 16. Security When Using Explain and Monitoring Tools

Execution plans, slow query logs, and traces can expose:

- Collection/table/index names and internal schemas.
- Filter predicates, customer IDs, tenant IDs, and query values.
- Node/cluster hostnames or connection topologies.
- Sensitive field names.
- Raw query text or payloads that must remain confidential.

Therefore:

1. Restrict diagnostic tools strictly to authorized operators.
2. Never expose public endpoints like `/explain?query=...` accepting raw client queries.
3. Scope production profiling/tracing by policy; never leave full capture enabled needlessly.
4. Redact PII in logs and aggregate by query shape rather than raw values where possible.
5. Enforce retention limits and access controls on logs and traces.
6. Before running Neo4j `PROFILE` or any mutating diagnostic query, verify write impact explicitly.
7. Use aggregate cost metrics rather than putting high-cardinality user IDs into metric labels.

Explain outputs serve engineering diagnostics; **they never replace application-level query authorization**.

## 17. Common Misconceptions

| Misconception | Why it is inaccurate | Accurate view |
|---|---|---|
| "Having an index guarantees a fast query" | Index may lack selectivity or sort alignment | Inspect keys/docs examined and actual plan |
| "Seeing `IXSCAN` means everything is fine" | Can still scan millions of keys | Compare examined keys/docs to returned rows |
| "`COLLSCAN` is always a bug" | For tiny tables or full reads, scanning can win | Judge by dataset size and query goal |
| "`nReturned=0` means zero cost" | May scan the whole collection to prove zero matches | Measure work performed, not just output |
| "`EXPLAIN` always runs the query" | Varies by engine/verbosity; Neo4j `EXPLAIN` does not execute | Distinguish explain, profile, and execution stats |
| "`PROFILE` is read-only observation" | Neo4j `PROFILE` executes the query, including writes | Run under strict control |
| "DynamoDB `FilterExpression` saves reads" | Runs after reading items in the page | Use keys/GSIs matching access patterns |
| "Redis can `EXPLAIN` every `GET`/`HGET` like SQL" | Core Redis lacks SQL-style query plans | Use `commandstats`, `SLOWLOG`, `LATENCY`, key sizes |
| "`SCAN` is a secondary field index" | It iterates keys, not attribute indexes | Build proper access structures |
| "Knowing the partition key in Cassandra is enough" | Wide partitions, tombstones, replicas, and I/O still slow reads | Use tracing and table/partition metrics |
| "Indexing the start node makes all graph traversals fast" | Multi-hop fan-out can explode | `PROFILE` `Expand`, `Rows`, and `DbHits` |
| "Search profile time equals full response latency" | Adds overhead and covers specific internal stages | Also track `took`, slow logs, and client latency |
| "Adding indexes is free" | Adds write cost, RAM, disk, and ops burden | Measure total read/write workload |
| "One fast run proves optimization" | Cache, load, and skew vary | Repeat benchmarks and watch p95/p99 |
| "Let clients run explain directly for convenience" | Leaks schema/data and invites resource abuse | Restrict to ops and safe query templates |

## 18. Practice Exercises

### Exercise 1 — Reading MongoDB `explain`

A hypothetical `explain` returns:

```json
{
  "executionStats": {
    "nReturned": 20,
    "totalKeysExamined": 0,
    "totalDocsExamined": 1200000,
    "executionTimeMillis": 360
  }
}
```

The query searches for 20 `PAID` orders for one customer in one tenant. List the warning signals to investigate; propose an index on tenant, customer, status, and `createdAt`; and explain why you cannot claim exact speedup without re-running on real data.

### Exercise 2 — `IXSCAN` Yet Still Slow

A MongoDB query reports `nReturned=20`, `totalKeysExamined=850000`, `totalDocsExamined=450000`. Does seeing `IXSCAN` mean the query is optimized? How does `status=PAID` appearing in 95% of orders affect it?

### Exercise 3 — Heavily Filtered DynamoDB Query

A Query response reports `ScannedCount=1000`, `Count=10`, and a non-null `LastEvaluatedKey`. Why does receiving only 10 items not prove the read was cheap? Should pagination stop? When would a status GSI or alternate key design help?

### Exercise 4 — Tracing Cassandra

A Cassandra query omits the partition key and filters only by `status`. Explain why this mismatches `orders_by_customer`. Propose a table keyed by `(tenant_id, status, month_bucket)` and list at least two tracing/cluster metrics to watch when partitions grow large.

### Exercise 5 — Neo4j `EXPLAIN` and `PROFILE`

A query starts at Customer and traverses `PLACED` and `HAS_LINE`. The plan shows `NodeByLabelScan`, `Expand(All)`, and rapidly growing `Rows`. Identify how to anchor the start node via ID/index and bound fan-out. Why is `LIMIT 20` alone not guaranteed to cap all traversal work?

### Exercise 6 — Redis `SLOWLOG`

An API takes 300 ms while Redis `SLOWLOG` shows `HGET` took just 0.1 ms on the server. List other places to measure: network, connection pool, serialization, sequential command round trips, big keys, and app processing. Why can `SLOWLOG` not substitute for full request latency?

### Exercise 7 — Elasticsearch Profile

A Search API reports high `took` across multiple shards. Describe the difference between `"profile": true`, `hits.total`, `took`, and document `_explain`. Why does `hits.total` not report how many documents the engine actually inspected?

### Exercise 8 — Before-and-After Experiment

Design a measurement plan before adding an index: baseline query shape, representative data, p95 latency, keys/docs examined or capacity, cache hit rate, and write load. After adding the index, which checks confirm results remain accurate and total cost stays within budget?

### Exercise 9 — Queries Returning Zero Results

An API looking up nonexistent order IDs shows high p99 latency. Why is `resultCount=0` still worth investigating? In MongoDB, which counters matter? In DynamoDB, distinguish key lookup vs `Scan`? In Redis, how do missing-key lookups differ from pattern scans?

### Exercise 10 — Operational Security

A developer wants a public endpoint accepting raw MongoDB filters or Cypher queries and returning explain output. Analyze the security, authorization, resource-exhaustion, and schema-leakage risks, and propose an operator tool restricted to parameterized query templates and proper RBAC.

## 19. Practical Checklist Before Declaring a Query Healthy

Quick self-check during investigations:

1. **Did we test the real query shape?** Filters, sort, projection, limit, consistency level, and permissions matching production?
2. **Do we have representative data?** Volume, tenant skew, selectivity, record sizes, caches, and concurrent load?
3. **Do we know the exact access path?** Index/partition/graph expansion/command/key?
4. **Do we know actual work done?** Keys/docs/items/rows examined, `DbHits`, capacity units, shards/partitions?
5. **Is the bottleneck inside or outside the database?** Network, pools, app code, serialization, retries, and contention?
6. **Were correctness and authorization preserved?** No dropped tenant filters, business predicates, stable sorts, or access checks?
7. **Do we know the solution's full cost?** New indexes, write amplification, backups, migrations, and sync overhead?
8. **Did we re-measure afterward?** p95/p99, regressions, updated query plans, and production monitoring?

This checklist structures investigations; **it is not an automated recipe across every NoSQL engine**.

## 20. Conclusion

**Reading query plans, statistics, and explain tools** bridges **index/access-path design** and **real-world NoSQL behavior**.

- **MongoDB:** use `explain("executionStats")` to inspect index/collection scans, fetches, sorts, and keys/docs examined; combine with profiler/metrics under real load.
- **Redis:** monitor command types, server timings, key sizes, element counts, and end-to-end latency; do not hunt for nonexistent SQL-style plans on core key–value commands.
- **DynamoDB:** understand `GetItem`/`Query`/`Scan`, `Count`, `ScannedCount`, `ConsumedCapacity`, `LastEvaluatedKey`, and `FilterExpression` limits.
- **Cassandra:** verify partition/clustering access patterns, tracing, and cluster stats; watch for oversized partitions, replica delays, and tombstones.
- **Neo4j:** use `EXPLAIN` for pre-execution plans and `PROFILE` for live operator stats, especially `Expand`, `Rows`, `DbHits`, and `CartesianProduct`.
- **Elasticsearch/OpenSearch:** use Search Profile and shard/search metrics appropriately; never confuse document-score `_explain` with a full execution plan.
- **Couchbase:** inspect SQL++ `EXPLAIN` and Query metrics using the engine's own operators.

The goal is never "every query must use an index," but rather **knowing how much data the system reads, why it reads it, how fast it performs under real load, and which changes improve efficiency while preserving domain correctness**. With that discipline, adding indexes, changing partition keys, splitting read models, or rewriting queries becomes an evidence-driven engineering decision rather than guesswork.
