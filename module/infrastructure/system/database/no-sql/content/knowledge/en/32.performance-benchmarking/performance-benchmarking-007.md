# Measuring Records, Partitions, and Bytes Read per Query

A NoSQL query returning 20 records in 30 ms might be highly efficient. Or the database might have examined 200,000 records, touched hundreds of partitions, and read hundreds of MiB just to find those 20 results. When data is small or sits in RAM, this cost stays hidden. As load grows, the query triggers **read amplification**, saturating I/O, CPU, and network and inflating cluster-wide p95/p99 latency.

Conversely, a query returning few records is not automatically cheap: one document holding a 15 MiB binary field transfers massive bytes even for a single returned document. A `COUNT` query returning one number may still have scanned vast records. `LIMIT 20`, cache hits, and prepared statements **do not automatically prove** the system performed work proportional to 20 records.

To measure properly, answer three independent questions:

1. **How many records, index entries, cells, or items were examined?**
2. **How many logical partitions, database shards, and storage nodes participated?**
3. **How many bytes were read from storage, through caches, and over the network at each layer?**

This lesson belongs to the **Performance and Benchmarking** chapter of **NoSQL Databases**. We will build a unified measurement model, compute amplification factors, examine instrumentation in MongoDB, Cassandra, DynamoDB, Redis, and search engines, and design evidence-backed benchmarks and schema/index optimizations.

> **Key message:** Do not measure only `latency` and `results.size()`. Measure the **work required to produce the result**; always state the **unit, measurement scope, layer, and precision** of every number.

---

## 1. Every Query Has Two Sides: Output and Internal Work

Suppose an API:

```http
GET /api/orders?tenantId=t1&status=PAID&limit=20
```

Response:

```json
{
  "items": [
    {"orderId": "o-1001", "status": "PAID"},
    {"orderId": "o-1002", "status": "PAID"}
  ],
  "nextPageToken": "..."
}
```

The API returns exactly 20 records. Underneath, many steps occur:

```text
Client request
      |
      v
Query router / coordinator
      |
      +----> Shard A -> index entries -> documents / SSTables
      |
      +----> Shard B -> index entries -> documents / SSTables
      |
      +----> Shard C -> index entries -> documents / SSTables
      |
      v
Filter -> sort -> merge -> project -> serialize
      |
      v
20 results
```

Every read path has its own costs: scanning indexes, fetching source documents, reading multiple SSTables or pages, filtering predicates, merging cross-shard results, decoding, and transmitting the response.

### 1.1. Measure Output

- Number of returned records.
- Response payload bytes.
- Client-observed response latency.
- Status code and pagination token.
- Number of calls needed to fetch the full list.

### 1.2. Measure Work

- Index entries or documents examined.
- Logical partitions / physical shards accessed.
- Storage blocks/pages/SSTables read.
- Logical bytes and physical bytes read.
- Inter-node network bytes and client wire bytes.
- CPU, heap, disk I/O, and cache misses.
- Rows discarded by filters or pagination.

**Identical outputs do not mean identical costs.**

---

## 2. First Define “Records Read”

Different engines use different units:

| Term | Common Meaning | Do Not Assume That |
| --- | --- | --- |
| Returned row/document/item | Record returned to caller post-filter | It equals all records examined |
| Examined document | Document inspected by executor at a step | It always maps 1:1 to a physical disk read |
| Index entry/key examined | Index entry inspected | The base document always had to be fetched |
| Scanned item | Item evaluated by DB per API semantics | It is always returned |
| Live row | Active row after deletion/TTL resolution | It equals all cells/tombstones read |
| Cell/column value | Data component in a wide-column store | It equals one business record |
| Search document candidate | Candidate scored/filtered by engine | It equals final search hits |
| Physical storage block | Engine I/O and cache unit | It equals document size |
| Page of query results | One API/driver response batch | It equals one database partition |

**Never collapse semantically different counts into one `rowsRead` column to compare across engines.**

### 2.1. One CQL Statement Can Read Many Cells

A single wide-column row may span many columns, tombstones, and storage versions. Reading one logical row does not mean reading one physical record.

### 2.2. Covered Queries May Skip Fetching Source Documents

With a suitable index, MongoDB can serve queries directly from the index. `totalDocsExamined` can be 0 while `totalKeysExamined` is positive. Looking only at document count can falsely make the query look free.

### 2.3. `COUNT` Is a Special Case

A query returning **one count result** may read index metadata, ranges, or full record sets depending on engine and query shape. `nReturned=1` does not measure data inspected.

---

## 3. Distinguish Partition Key, Logical Partition, and Physical Shard

In NoSQL, the word *partition* refers to multiple things.

- **Logical partition:** Data group defined by the partition key, e.g., all orders for `customer-42`.
- **Physical shard/tablet/token range:** Cluster data-distribution unit, which can hold many logical partitions.
- **Replica:** A copy of partitioned data on another node per replication protocol.
- **Coordinator/router:** Node receiving the request and routing to data owners.
- **Broker partition:** Event-log partition in Kafka or similar brokers—**not** a database partition.

### 3.1. Example

```text
Logical partitions
  tenant=t1, customer=c1
  tenant=t1, customer=c2
  tenant=t1, customer=c3
                   |
                hash/range
                   |
           Physical shards
          /       |       \
       Shard 1  Shard 2  Shard 3
          |        |       |
       replicas  replicas replicas
```

A query can:

- Touch **1 logical partition** on **1 shard**, reading from **1 replica**.
- Touch **100 logical partitions** residing on **3 shards**.
- Scan **1 huge logical partition** across many SSTables at very high cost.
- Send **1 scatter-gather request to 20 shards** even if each shard returns almost nothing.

### 3.2. Why Count Multiple Levels?

Saying only “read 1 partition” misses when that single partition is huge. Saying only “read 20 shards” hides how many records each shard examined.

**Best practice is reporting separately:** `logicalPartitionsTouched`, `shardsTargeted`, `replicasContacted`, `rowsOrEntriesExamined`.

---

## 4. “Bytes Read” Also Has Multiple Definitions

A query can involve at least five byte counts:

1. **Logical data bytes:** Total size of data/cells/fields processed by the query engine in its internal representation.
2. **Storage/cache bytes:** Bytes fetched from buffer caches or data blocks.
3. **Physical disk bytes:** Actual device I/O; may include compressed pages or read-ahead.
4. **Inter-node network bytes:** Traffic across coordinators, shards, replicas, and search nodes.
5. **Response wire bytes:** Bytes actually received by the application over network/protocol, possibly compressed.

Illustrative example:

```text
Disk:                40 MiB compressed blocks
Buffer/page cache:   12 MiB hits
Logical decoded:     90 MiB data examined
Inter-node traffic:   8 MiB
Client response:     24 KiB JSON
```

These numbers **do not necessarily add up** because they measure different layers, and cache/disk bytes both serve logical records.

### 4.1. Caching Does Not Shrink Records Examined

The same query may examine 20,000 records whether cold or warm. A warm query reduces **physical disk reads**, not necessarily scan work or CPU.

### 4.2. Compression Skews Byte Counts

An uncompressed 100 KiB document may occupy far less than 100 KiB on disk, yet still gets decompressed and parsed before filtering/projection.

### 4.3. Measuring Only Response Size Is Insufficient

If the client receives 5 KiB while storage reads 100 MiB, the endpoint has massive amplification. A small response never proves small database cost.

### 4.4. Do Not Blindly Estimate Storage Bytes as `nReturned × recordSize`

Queries may use index-only access, fetch discarded records, read multi-item pages, or re-read blocks on cache misses. Use telemetry or models with explicitly documented assumptions.

---

## 5. Data Path of a Query and Measurement Points

```mermaid
flowchart TD
    A[Java API request] --> B[Driver / coordinator]
    B --> C{Query routing}
    C --> D[Shard / partition owners]
    D --> E[Index scan / key lookup]
    E --> F[Record fetch / SSTable/page reads]
    F --> G[Filter / aggregate / sort]
    G --> H[Merge across shards]
    H --> I[Projection / serialization]
    I --> J[Java client response]
    A -.-> K[Client latency and wire bytes]
    C -.-> L[Shards/replicas contacted]
    E -.-> M[Keys/index entries examined]
    F -.-> N[Docs/items/rows and storage bytes]
    J -.-> O[Records and payload returned]
```

### 5.1. Separate Direct Measurements from Estimates

- `totalDocsExamined` reported by the engine: **direct measurement per engine definition**.
- `partitionKeysTouched` counted from query planning: may be an **estimate**.
- `networkBytes` measured via APM or NIC counters: may **aggregate other requests**, not strictly per-query.
- `responseBody.length`: **response bytes in a specific representation**, not disk bytes.

Tag each metric with `source`, `scope`, and `estimated=true/false` where supported.

### 5.2. There Is No Universal Driver API Across All NoSQL Stores

Do not expect a generic `query.getBytesRead()` method with identical semantics across MongoDB, Cassandra, DynamoDB, and Redis. Build **engine-specific measurement adapters**.

---

# Part I — Core Measurements and Formulas

## 6. Record-Level Read Amplification Factor

When a query returns at least one record, define conceptually:

\[
A_{\mathrm{records}}
=
\frac{N_{\mathrm{examined}}}{N_{\mathrm{returned}}}.
\]

Example:

```text
Examined: 20,000
Returned: 20
A_records = 1,000
```

The database examined an average of 1,000 records to return one record.

### 6.1. Zero-Result Queries

If `N_returned = 0`, the ratio above is **undefined**. Do not replace 0 with 1 and claim “amplification=20,000” without noting that heuristic.

Report:

```text
examined = 20,000
returned = 0
emptyResult = true
recordAmplification = N/A
```

A query returning zero results after scanning 20,000 records still warrants investigation.

### 6.2. Multiple Amplification Factors May Be Needed

For indexed engines:

\[
A_{\mathrm{index}}=
\frac{N_{\mathrm{indexEntriesExamined}}}{N_{\mathrm{returned}}}.
\]

\[
A_{\mathrm{document}}=
\frac{N_{\mathrm{docsExamined}}}{N_{\mathrm{returned}}}.
\]

An index-covered query can have `A_document=0` yet `A_index>0`; never call it a “free query”.

### 6.3. Do Not Compare Raw Ratios Across Engines Ignoring Semantics

DynamoDB `ScannedCount` and MongoDB `totalDocsExamined` do not necessarily count the same unit of work. Comparing **trends within the same API, engine, and query shape** is far more reliable.

---

## 7. Byte-Level Amplification Factor

Defined when the response is non-empty:

\[
A_{\mathrm{byte,storage}}
=
\frac{B_{\mathrm{storageRead}}}{B_{\mathrm{response}}}.
\]

Example:

```text
Storage bytes read:     48 MiB
Response wire payload:   8 KiB
```

With \(1\ \mathrm{MiB}=1024\ \mathrm{KiB}\):

\[
A_{\mathrm{byte,storage}}
=
\frac{48\times1024}{8}=6144.
\]

This ratio is **meaningful only** if you state where storage read bytes and response bytes were measured; it is not an automatic cross-database standard metric.

### 7.1. Apples-to-Oranges Warnings

- Storage bytes may be compressed.
- Responses may be gzip-compressed.
- Data may come from cache rather than disk.
- Aggregations may scan large bytes to return one number.
- Storage counters may include background activity.

Thus the ratio is useful when **measured consistently with the same methodology**, not as an absolute universal constant across workloads.

### 7.2. Watch Out for Tiny Responses

Empty responses make the ratio infinite/undefined. Keep **absolute `bytesRead`** and `resultCount=0` alongside the ratio.

---

## 8. Partition / Shard Fan-Out Factor

Suppose an `orderId` lookup ideally touches one logical partition, yet actually fans out to 16 shards.

Record:

```text
targetShards = 16
idealTargetShards = 1
shardFanoutRatio = 16
```

Notation:

\[
A_{\mathrm{fanout}}
=
\frac{S_{\mathrm{targeted}}}{S_{\mathrm{necessary}}}.
\]

However, `necessary` is a **schema- and question-dependent assumption**. A “company-wide top products” query may legitimately need many shards; do not label high fan-out wrong based solely on a large ratio.

### 8.1. Logical Partitions Can Differ from Physical Shards

```text
Logical partitions touched: 250
Physical shards contacted: 8
Replica nodes contacted: 8 or more
```

A report showing only `partitions=8` easily misleads readers about actual work.

### 8.2. Work Distribution Matters as Much as Totals

Two queries both touching 8 shards:

- Query A: each shard reads 100 records.
- Query B: one shard reads 1,000,000 records; seven others read 100.

Total shard count is identical, yet B suffers severe **skew** and tail latency. Capture **per-shard examined/bytes/latency** whenever possible.

---

## 9. Reading Few Records Does Not Mean Reading Few Bytes

Hypothetical examples:

| Query | Docs Examined | Returned | Storage Data Read | Response Bytes |
| --- | ---: | ---: | ---: | ---: |
| A: point lookup | 1 | 1 | 8 KiB | 1 KiB |
| B: index-covered list | 0 docs, 30 keys | 20 | 12 KiB | 3 KiB |
| C: large document | 1 | 1 | 18 MiB | 18 MiB |
| D: broad scan | 100,000 | 20 | 160 MiB | 4 KiB |

This table is **illustrative**, not measurement output from a specific engine.

### 9.1. Query C

No record-count amplification, yet massive **payload size**. If the response needs only `title`, use projection to cut wire bytes; whether storage bytes drop depends on engine, index, and column layout.

### 9.2. Query D

Tiny output yet massive internal work. Inspect predicates, indexes, sorts, and access patterns.

### 9.3. Query B

`docsExamined=0` does not mean zero index reads or zero CPU/I/O. Inspect `keysExamined` and storage/CPU metrics.

---

## 10. `LIMIT`, `pageSize`, and `returned` Are Not Read Budgets

Clauses like:

```sql
SELECT ... LIMIT 20;
```

or:

```javascript
db.orders.find(filter).limit(20);
```

cap the **output count returned in a query operation** per engine semantics. They do not guarantee the engine **examined only 20 records**.

Reasons:

- Low predicate selectivity.
- Sorting requires inspecting many candidates.
- Missing index.
- Post-read predicate filtering.
- Tombstones / expired cells.
- Multi-shard scatter-gather.
- Byte-based page limits in addition to record counts.
- Aggregation steps scanning a large input set.

### 10.1. Example

A filter matches 1% of data. To return 20 results, the engine may inspect roughly 2,000 candidates under a uniform model. This is an **estimate**, not a bound.

### 10.2. Pagination Multiplies Total Read Work Beyond One Call

One user action may load 10 pages. At 20 items per page, measuring only a single page ignores 200 total items, repeated scans, and round-trip overhead.

### 10.3. Deep `skip/offset`

In some engines, `skip(100000)` traverses huge numbers of index entries before returning 20 results. Keyset/cursor pagination is usually far more efficient with a matching access path.

---

## 11. Predicate Selectivity

*Selectivity* describes the fraction of candidate records matching a predicate.

One definition:

\[
s = \frac{N_{\mathrm{matched}}}{N_{\mathrm{candidate}}}.
\]

Example:

```text
status = PAID:         80% orders
customerId = c42:       0.01% orders
tenantId = tenant-a:     5% orders
```

`status=PAID` alone has low selectivity; `tenantId + customerId` is far more selective if indexes or partition layouts exploit it.

### 11.1. Selectivity Alone Does Not Determine Performance

Even a highly selective predicate is slow **without a matching index**, forcing a large scan. Conversely, returning many rows sequentially within a contiguous range can be efficient.

### 11.2. Cardinality Differs from Frequency Skew

A `tenantId` with 1 million distinct values can still have one giant tenant. Benchmarks need skewed datasets, not only uniform random keys.

### 11.3. Identify Which Layer Discards Rows

Reading 100,000 records from storage and discarding 99,900 differs vastly from using an index to fetch only 100 matches. Separate **filter pushdown**, **index lookup**, and **application-side filtering**.

---

# Part II — Practical Measurement Workflow

## 12. Standardize a “Query Measurement Record”

Log a query execution as:

```json
{
  "queryName": "orders-by-customer",
  "queryShapeId": "q-orders-customer-v3",
  "engine": "MongoDB",
  "dataset": "loadtest-2026-11",
  "tenantTier": "large",
  "readMode": "configured-policy",
  "limit": 20,
  "pagesFetched": 1,
  "returnedRecords": 20,
  "indexKeysExamined": 24,
  "documentsExamined": 20,
  "logicalPartitionsTouched": null,
  "shardsTargeted": 1,
  "storageBytesRead": null,
  "responseBytes": 5480,
  "clientLatencyMs": 15,
  "serverElapsedMs": 9,
  "measuredAt": "2026-11-14T08:00:00Z"
}
```

Values are **illustrative**. A `null` field means **no reliable measurement source exists**—never silently fill in 0.

### 12.1. What Is a Query Shape?

Two queries:

```text
tenant=t1 AND customer=c1
tenant=t2 AND customer=c5
```

share the same *shape*—identical fields, operators, sort, and limit, differing only in literal values. Grouping by shape exposes expensive patterns without leaking sensitive IDs into metrics.

### 12.2. Group by Workload Segment Too

The same shape can be cheap for a small tenant and expensive for a large tenant. Segment by `tenantTier`, `partitionSizeBucket`, `payloadSizeBucket`, or `hot/cold` instead of averaging across all traffic.

### 12.3. Never Put Raw Keys in Metric Labels

Attaching `orderId` or `customerId` to every time series causes **cardinality explosion** and leaks PII. Use controlled sampling, heavy-hitter Top-K, or governed hashing/tokenization.

---

## 13. Measure per Page or per Business Operation?

Separate two scopes:

**Single database request/page:**

```text
Query page 1
Count=20, ScannedCount=500, latency=30 ms
```

**Complete user business operation:**

```text
API fetch 5 DB pages
Returned total = 100
Scanned total = 2,500
Client latency total = 180 ms
```

### 13.1. Summation Rules

For additive counts across pages:

\[
N_{\mathrm{examined,total}}
=
\sum_{p=1}^{P}N_{\mathrm{examined},p}.
\]

\[
B_{\mathrm{read,total}}
=
\sum_{p=1}^{P}B_{\mathrm{read},p}.
\]

Latencies sum for sequential calls, whereas for parallel calls wall-clock elapsed does not equal the sum of call durations.

### 13.2. Do Not Mis-Sum Distinct Partitions

Summing per-page `partitionsTouched` can **double-count the same partition** across pages. For distinct partitions across a full request, track distinct IDs or merge sketches with proper semantics.

### 13.3. Separate Retries

If the driver retries a query twice after timeouts, both attempts do server work. Client-side APM recording only the final successful call **underestimates backend work**. Track attempts and replays where supported.

---

## 14. Observability Stack: From Application to Engine

Complementary sources:

1. **Java client instrumentation:** duration, returned record count, page count, payload size by representation, retries.
2. **Database query plan / profiler:** indexes, scanned/examined counts, scan/filter/sort stages, per-shard work where available.
3. **Storage / node telemetry:** disk bytes, cache hits/misses, SSTables/pages, IOPS, networking.
4. **Tracing:** which coordinators, replicas, and shards handled the request and how long each step took.
5. **Load-test harness:** query-shape mix, key skew, concurrency, cold/warm runs, p95/p99.
6. **Measurement reconciliation:** align request IDs, query shapes, and time windows to avoid mismatched comparisons.

### 14.1. Instrumentation Has Overhead

`explain`, full tracing, profilers, and verbose logging add load or alter execution behavior. Never enable **full tracing on every production query** without understanding its cost.

### 14.2. Metrics Lacking Per-Query APIs

If an engine exposes only node-level bytes read per minute, never divide evenly across all queries and claim “every query read exactly X bytes”. Report **estimates** only under isolated lab workloads.

---

# Part III — MongoDB

## 15. `explain("executionStats")`: Measuring Docs and Keys Examined

MongoDB exposes execution plans and key operational counters.

Example in `mongosh`, against a lab database:

```javascript
const lab = db.getSiblingDB("performance_lab");

lab.orders.find({
  tenantId: "tenant-a",
  customerId: "customer-42",
  status: "PAID"
})
.sort({ createdAt: -1, _id: 1 })
.limit(20)
.explain("executionStats");
```

Fields to inspect depending on query, topology, and version:

```text
queryPlanner.winningPlan
executionStats.nReturned
executionStats.totalKeysExamined
executionStats.totalDocsExamined
executionStats.executionTimeMillis
executionStats.executionStages
```

### 15.1. `nReturned`

Documents returned by the query executor within the reported scope. In pipelines or sharded clusters, read the **right stage and result structure** rather than grabbing any arbitrary `nReturned` field.

### 15.2. `totalKeysExamined`

Index keys inspected in execution stats. Not identical to **distinct documents**: one document can have multiple index entries in a multikey index.

### 15.3. `totalDocsExamined`

Document inspections per engine definition. Can differ from distinct documents and from physical disk reads.

### 15.4. `executionTimeMillis`

Useful for inspecting a single execution, yet never treat it as a standalone benchmark latency: caching, explain overhead, node load, and network/client overhead differ from production traffic.

### 15.5. Queries Returning Few Docs Yet Examining Many

If:

```text
nReturned = 20
totalKeysExamined = 80,000
totalDocsExamined = 20,000
```

inspect index prefixes, post-fetch filters, and sorts even though the endpoint returns only 20 records.

---

## 16. A Targeted Index Shrinks Examination Work

Suppose the access pattern is:

```text
tenantId = ?
customerId = ?
status = ?
SORT BY createdAt DESC, _id ASC
LIMIT 20
```

A compound index to evaluate:

```javascript
db.orders.createIndex({
  tenantId: 1,
  customerId: 1,
  status: 1,
  createdAt: -1,
  _id: 1
});
```

Evaluation workflow:

1. Run the query on representative data.
2. Record `nReturned`, `keysExamined`, `docsExamined`, plan, and p95/p99.
3. Create/update the index in a test environment.
4. Re-run under identical workload and cache states.
5. Compare query work and **write/storage overhead** of the new index.

### 16.1. Look Beyond Elapsed Time Alone

If latency drops from 15 ms to 12 ms while `docsExamined` drops from 100,000 to 20, that represents a huge capacity gain as traffic scales.

### 16.2. Never Assume an Index Is Automatically “Covered”

An index covers a query only when all required fields are served from the index under planner and projection rules. `SELECT *` / full-document reads typically force fetches. Confirm via `explain()`.

### 16.3. Indexes Are Not Free

Extra indexes increase storage and write amplification, potentially slowing bulk writes. Balance read gains against total workload cost.

### 16.4. Index Field Order Depends on Access Patterns

Putting equality fields before range/sort fields is a common starting point, never a substitute for testing plans on real data and engine versions.

---

## 17. Collection Scans, Index Scans, and Sorts

An explain plan may contain stages like:

- `COLLSCAN`: collection scan.
- `IXSCAN`: index scan.
- `FETCH`: retrieving documents via index keys.
- `SORT`: sorting when index order does not satisfy the sort.
- `LIMIT`: bounding output at the applicable stage.
- `SHARD_MERGE` or other distributed stages depending on topology/version.

### 17.1. `COLLSCAN` Is Not Always a Bug

Scanning a 50-document collection can be simpler than index lookups. Scanning a 100-million-document collection for an interactive point-read endpoint is a severe risk.

### 17.2. `IXSCAN` Can Still Be Expensive

An index scan inspecting 1 million entries to return 10 documents still drives heavy read amplification. Never see `IXSCAN` and stop analyzing.

### 17.3. In-Memory Sorts

Sorts may buffer many candidates in RAM or spill to disk per engine limits and configs. `LIMIT 20` will not shrink source scanning if the sort must inspect a large set first.

---

## 18. MongoDB Sharding: Measuring Fan-Out and Per-Shard Work

A query carrying the full shard key can be routed to one targeted shard; a query lacking routing info can fan out across many shards.

Logical example:

```text
Shard key = { tenantId: 1, orderId: 1 }

Query A:
  tenantId=t1, orderId=o1001 -> targeted route per metadata

Query B:
  status=PAID -> potential scatter-gather across shards
```

Actual routing depends on shard-key type, chunk distribution, planner, and cluster version; **never conclude from field names alone**.

### 18.1. What to Measure

- Targeted shard count.
- Per-shard execution stats if exposed by explain/profiler.
- Docs/keys examined per shard.
- Wait time on the slowest shard.
- Inter-shard/merger traffic where telemetry exists.
- Query router overhead.

### 18.2. Fan-Out Does Not Equal Total Read Amplification

A query touching 10 shards where each reads 1 index key does tiny total work. A query hitting 1 shard that scans 10 million documents is still hugely expensive.

### 18.3. Shard Skew

If one shard holds a massive tenant, the exact same query shape costs far more there than on other shards. Inspect per-shard/partition distributions, not just overall p50.

---

## 19. MongoDB: Does `explain` Directly Measure Physical Bytes Read per Query?

**Never assume** `explain("executionStats")` reports a single standardized field equivalent to “physical bytes read from disk” across all queries, storage engines, and versions.

Complementary sources:

- `explain` plans and examined counters.
- Database profiler / diagnostic slow-query logs for supported fields.
- WiredTiger / buffer-cache / I/O metrics at the **process/node level**.
- OS disk I/O counters.
- Driver/server APM correlated by request IDs.
- Serialized response size in the application.

### 19.1. `bytesRead` Must Have a Clear Scope

A node-level storage engine byte counter over 1 minute includes other queries, background compaction/checkpoints, and replication. Never assign it to a single query unless workload is isolated.

### 19.2. Isolated Lab Experiments

In a lab, you can compare delta physical disk bytes across a window running one isolated query shape, controlling for:

- Background writes/replication.
- Page cache / warm-up.
- Concurrent readers.
- Compression and read-ahead.
- Sampling intervals.

Results remain **empirical estimates**, not automatically exact per-query physical bytes.

### 19.3. Response Size Can Be Measured Separately

If the API serializes 20 records into 6,200 UTF-8 JSON bytes, that is **API JSON bytes**, not server BSON wire bytes or storage bytes.

---

## 20. MongoDB Aggregations: One Result Can Hide Massive Reads

Revenue total example:

```javascript
db.orders.aggregate([
  {
    $match: {
      tenantId: "tenant-a",
      status: "PAID"
    }
  },
  {
    $group: {
      _id: "$currency",
      total: { $sum: "$totalMinorUnits" }
    }
  }
]);
```

This may return a few rows while scanning tens of thousands of orders.

### 20.1. Read `explain` Stage by Stage

In aggregations, execution stats may sit under `$cursor`/`stages` or other structures depending on version/optimizer. Never mistake final stage output count for `documentsExamined`.

### 20.2. Materialized Aggregates as an Optimization

If an endpoint runs every second and needs daily totals, build `daily_sales_by_tenant` from events with explicit idempotency/lag contracts. Then read one compact summary instead of scanning millions of orders repeatedly.

### 20.3. Summaries Require Freshness Guarantees

Read models can lag; never rely on stale revenue totals for transaction-critical decisions without defined authority and freshness rules.

---

# Part IV — DynamoDB

## 21. DynamoDB: `Count`, `ScannedCount`, `ConsumedCapacity`

DynamoDB returns critical metrics on Query/Scan responses:

- `Count`: items returned in the response after filtering for **that call/page**.
- `ScannedCount`: items evaluated before filtering per operation semantics for **that call/page**.
- `ConsumedCapacity`: read capacity consumed when `ReturnConsumedCapacity` is enabled, optionally broken down by table/index.
- `LastEvaluatedKey`: indicator that more data remains per pagination contract.
- `Items`: returned items.

### 21.1. Example

```text
Count = 20
ScannedCount = 2,000
ConsumedCapacity = 150 capacity units
LastEvaluatedKey != null
```

Numbers are **hypothetical**, with no fixed default capacity mapping. This shows 20 returned items can correspond to 2,000 evaluated items.

### 21.2. `ScannedCount/Count`

When `Count>0`, an approximate ratio for that API call:

\[
A_{\mathrm{items}}=
\frac{\mathrm{ScannedCount}}{\mathrm{Count}}.
\]

For the example above:

\[
A_{\mathrm{items}}=100.
\]

Never equate `ScannedCount` with disk records or treat capacity units as bytes.

---

## 22. `FilterExpression` Does Not Replace Key Design

Compare two queries:

**Key-routed pattern:**

```text
PK = TENANT#t1
SK BETWEEN ORDER#2026-11-01 AND ORDER#2026-11-30
```

**Post-read filter pattern:**

```text
KeyConditionExpression: PK = :pk
FilterExpression: status = :paid
```

By DynamoDB semantics, `FilterExpression` applies after reading/evaluating Query items. It **does not reduce** how many items are read/evaluated within the key range, nor does it lower read capacity consumption.

### 22.1. `Limit` Bounds Evaluated Items

In a DynamoDB `Query`, `Limit` caps **items evaluated** in one request/page before filtering—not a guarantee to return `Limit` items after filtering.

If `Limit=100` and only one item passes the filter, the response returns:

```text
ScannedCount = 100
Count = 1
```

### 22.2. Query Pages Also Have a Data Size Limit

DynamoDB `Query` enforces a per-page processed-data cap (commonly documented as 1 MiB before filtering). Always check `LastEvaluatedKey` even when `Count` is tiny or 0.

### 22.3. Projection Does Not Automatically Lower Read Capacity

DynamoDB read capacity depends on the size of items read per service rules, not solely the attributes returned after projection. Never assume `ProjectionExpression` cuts RCUs proportionally to omitted fields. It shrinks **response bytes**, while read billing follows service semantics.

---

## 23. Java AWS SDK v2: Aggregating Metrics Across All Pages

The example below demonstrates a **partition-key Query** summing `Count`, `ScannedCount`, and `ConsumedCapacity` across pages. This is a lab measurement helper; the table must have string partition key `PK` and a matching access pattern.

```java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.*;

import java.util.Map;

public final class DynamoQueryMeasurement {

    record Totals(
        long returnedItems,
        long scannedItems,
        double consumedCapacityUnits,
        int pages
    ) {}

    static Totals measure(
        DynamoDbClient client,
        String tableName,
        String tenantId
    ) {
        long totalCount = 0;
        long totalScanned = 0;
        double totalCapacity = 0.0;
        int pages = 0;

        Map<String, AttributeValue> nextKey = null;

        do {
            QueryRequest.Builder builder = QueryRequest.builder()
                .tableName(tableName)
                .keyConditionExpression("#pk = :pk")
                .expressionAttributeNames(
                    Map.of("#pk", "PK")
                )
                .expressionAttributeValues(Map.of(
                    ":pk", AttributeValue.builder()
                        .s("TENANT#" + tenantId)
                        .build()
                ))
                .returnConsumedCapacity(
                    ReturnConsumedCapacity.TOTAL
                )
                .limit(100);

            if (nextKey != null && !nextKey.isEmpty()) {
                builder.exclusiveStartKey(nextKey);
            }

            QueryResponse response =
                client.query(builder.build());

            totalCount += response.count();
            totalScanned += response.scannedCount();

            if (response.consumedCapacity() != null
                    && response.consumedCapacity()
                               .capacityUnits() != null) {
                totalCapacity += response
                    .consumedCapacity().capacityUnits();
            }

            pages++;
            nextKey = response.lastEvaluatedKey();

        } while (nextKey != null && !nextKey.isEmpty());

        return new Totals(
            totalCount,
            totalScanned,
            totalCapacity,
            pages
        );
    }
}
```

### 23.1. Exhaustive Loop Only When Intended

This method drains all pages for a partition key. **Never run it unboundedly on large tenants in production APIs.** To measure one page, execute once; to measure one logical query, enforce explicit max-page and deadline bounds.

### 23.2. `Count` Can Be Zero While More Pages Exist

If `FilterExpression` discards an entire page, `Count=0` does not mean you reached the end. Only `LastEvaluatedKey` indicates whether to continue.

### 23.3. Capacity Units Are Not Bytes

`ConsumedCapacity` is DynamoDB's capacity/billing unit depending on operation type, item size, consistent/eventual reads, and API. Never use “bytesRead = consumedCapacity × 4 KiB” as a universal exact rule.

### 23.4. `ScannedCount` Is Not Always a Full-Table Scan

In a `Query` with a key condition, `ScannedCount` reflects items evaluated within the **targeted key range**, unlike a full-table `Scan`.

### 23.5. Measuring Network Bytes Requires Another Source

The SDK response holds parsed items; `Items().toString().getBytes()` is **not** exact wire bytes. To measure wire size, use HTTP instrumentation accounting for compression/encoding and redaction.

---

## 24. Query vs Scan: The Cost-Defining Difference

**Query** requires a partition-key condition matching the table/index key schema.

**Scan** sweeps across items in a table/index per API semantics; parallel segments speed up wall-clock time without making massive data reads cheap.

Example:

```text
Query by PK:
  1 tenant partition
  1..P pages
  Count = 20, ScannedCount = 22

Scan all items + Filter:
  many partitions
  many pages
  Count = 20, ScannedCount = 2,000,000
```

Values are **illustrative**.

### 24.1. Parallel Scans

Running multiple segments cuts wall-clock duration when capacity permits, yet total work, throttling risk, and cost remain high and can starve other workloads.

### 24.2. GSIs Have Their Own Cost and Consistency

Querying by `status` via a GSI requires designing GSI partition/sort keys and watching selectivity, hot keys, and write amplification. Global secondary index reads have distinct consistency/visibility semantics—not automatically identical to strongly consistent base-table reads.

### 24.3. Match Pattern to Use Case

A `Scan` may be valid for bounded offline backfills/reporting, but never belongs inside a `GET /orders/{id}` endpoint needing tens-of-milliseconds p99.

---

## 25. DynamoDB Bytes: Item Size vs Capacity Relationship

DynamoDB bills read capacity by data accessed and read mode, using service-defined size increments. Check current documentation for your exact operation (`Query`, `GetItem`, `Scan`, transactions, indexes) when estimating.

### 25.1. Three Numbers Are Not Interchangeable

```text
ScannedCount        = items evaluated
ConsumedCapacity    = capacity units
ResponseBytes       = HTTP/SDK bytes
```

Two calls with `ScannedCount=100` consume different capacity if item sizes differ.

### 25.2. One Large Item Can Be Costly

Reading 20 items of a few KiB each costs far less than reading 20 huge items. Splitting rarely needed attributes into separate items or changing access patterns reduces work when supported by the schema/API.

### 25.3. Projection Does Not Shrink the Stored Item

Hiding attributes in responses saves bandwidth and parsing overhead, yet does not automatically shrink read charges proportionally. Optimize keys, indexes, and read models at the right layer.

---

# Part V — Cassandra and Wide-Column NoSQL

## 26. Cassandra: Partition-Key Queries vs Multi-Partition Scans

A customer-oriented table design:

```sql
CREATE TABLE commerce.orders_by_customer (
    tenant_id text,
    customer_id text,
    created_at timestamp,
    order_id uuid,
    status text,
    total_minor_units bigint,
    PRIMARY KEY (
      (tenant_id, customer_id),
      created_at,
      order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id ASC
);
```

This is an **illustrative schema** in an existing keyspace. `CLUSTERING ORDER BY` declarations and query sorts must match your CQL version.

Query specifying the full partition key:

```sql
SELECT created_at, order_id, status, total_minor_units
FROM commerce.orders_by_customer
WHERE tenant_id = 'tenant-a'
  AND customer_id = 'customer-42'
LIMIT 20;
```

This targets one logical partition, yet read cost still depends on partition size, tombstones, SSTables, caches, and clustering ranges.

### 26.1. A Partition Is Not a Fixed-Size Page

A single partition can hold millions of clustering rows. Reading `LIMIT 20` on a partition full of tombstones or spanning many SSTables can inspect many storage fragments to find 20 live rows.

### 26.2. Consistency Controls Replica Contacts

The same CQL query can run at `ONE`, `LOCAL_QUORUM`, or other levels depending on requirements, changing how the coordinator contacts replicas plus latency/capacity. **Never lower consistency just to cut replica reads** if business guarantees demand higher levels.

### 26.3. Design Data Models Around Access Patterns

If you routinely fetch a customer's newest orders, keying `(tenantId, customerId)` clustered by `createdAt` outperforms cluster-wide `status` queries—though a giant customer creates a wide/hot partition needing bucketing.

---

## 27. `TRACING ON` and Query Tracing in Cassandra

In `cqlsh`, tracing can be toggled:

```sql
TRACING ON;

SELECT created_at, order_id, status
FROM commerce.orders_by_customer
WHERE tenant_id = 'tenant-a'
  AND customer_id = 'customer-42'
LIMIT 20;

TRACING OFF;
```

Tracing reveals internal events such as coordinator actions and replica interactions per version/config capabilities.

### 27.1. Tracing Is Not a Perfect Per-Query Byte Counter

Traces do not universally provide “read exactly X bytes from disk” or “exactly Y rows examined” across all queries and engine versions.

### 27.2. Read the Full Trace Context

A request trace can span read/replica tasks, network hops, retries, and speculative executions. Counting only one `Read` event misses the remaining work.

### 27.3. Trace Sampling

Tracing many production queries adds overhead and log volume. Rely on sampled diagnostics, load-test environments, and metric dashboards.

### 27.4. Replica Contact Count

Traces and driver metrics help analyze coordinator/replica fan-out, yet keep **replicas contacted** distinct from **logical partitions touched**. They measure different units.

---

## 28. SSTables, Tombstones, and Read Amplification

Cassandra and many LSM-based NoSQL engines do not necessarily store all versions of a logical row in a single file.

A read may combine:

```text
Memtable
  + SSTable A
  + SSTable B
  + SSTable C
      |
      v
Merge versions, process tombstones, return live rows
```

### 28.1. Read Amplification from Multiple SSTables

If a key spans multiple uncompacted SSTables, reads consult multiple structures to resolve the current state, mitigated by Bloom filters, index summaries, caches, and compaction strategies.

### 28.2. Tombstones Make `LIMIT` Expensive

When 10,000 rows were deleted or expired by TTL, queries must skip tombstones to locate 20 live rows. True cost can dwarf `nReturned=20`.

### 28.3. Measure via Engine Metrics

Metrics/histograms for tombstones scanned, live cells, SSTables per read, partition size, read latency, and disk bytes are informative depending on Cassandra version and monitoring stack.

**Never treat a table-wide histogram** as the exact count for the single request you just ran.

### 28.4. Compaction Does Not Fix Data Models

Compaction reduces storage-layout read amplification, yet an oversized partition or a query scanning excessive clustering rows remains expensive.

---

## 29. Pagination in Cassandra and the Java Driver

The Cassandra Java Driver supports paging; a single query can stream results across multiple pages through the driver.

Distinguish:

- **CQL LIMIT:** query-level row cap per CQL semantics.
- **Fetch size / page size:** rows the driver attempts to retrieve per page.
- **Actual pages fetched:** can exceed one as the iterator is consumed.
- **Logical partitions touched:** governed by query and routing, not page count.
- **Bytes read per page:** depends on row/cell sizes and storage layout.

### 29.1. Lazy Fetching

Java code iterating through a `ResultSet` automatically fetches subsequent pages lazily. Timing only `session.execute` while omitting the iteration loop understates total latency and work.

### 29.2. Do Not Load Everything with `.all()` Assuming It Is Cheap

If the API needs only 20 rows, materializing all rows into RAM forfeits streaming/pagination benefits and inflates bytes, network, and heap usage.

### 29.3. Paging State

Bind paging state to query shape, tenant, and authorization; never trust client-modified paging tokens or reuse them across different queries.

### 29.4. Counting Logical Partitions

When querying one exact partition key, you can **infer** `logicalPartitionsTargeted=1` from the schema. For token-range scans or multi-partition keys, track query scope and actual routing—never assume `pageSize=100` equals 100 partitions.

---

## 30. An Oversized Partition: The “How Many Bytes Read?” Problem

Suppose partition `tenant-a|customer-42` holds 2 million orders with large blob fields, while requests need only the 20 latest orders.

With proper clustering and column projection, reads touch a narrow slice; without aligned clustering access or when tombstones pile up, reads expand dramatically.

### 30.1. Time Bucketing

```text
PK = (tenantId, customerId, yyyyMM)
CK = (createdAt DESC, orderId)
```

Pros: prevents unbounded partition growth; single-month queries stay tightly bounded.

Cost: multi-month history queries must read multiple partitions and merge/sort in the app or read model, raising fan-out.

### 30.2. Balancing Reads and Writes

Buckets too small cause a “last 90 days” query to hit dozens of partitions. Buckets too large create wide partitions. Size buckets from **representative queries and actual data distributions**.

### 30.3. Payload Optimization

If `notesBlob` is huge and unused by list endpoints, splitting a summary table/document from detail blobs cuts bytes read. Avoid defaulting to `SELECT *` on every read path.

---

# Part VI — Redis, Search, and Other Layers

## 31. Redis: No `rowsExamined` for `GET` Like a Query Engine

Command:

```redis
GET catalog:product:sku-001
```

touches one key, yet byte cost depends on value size, encoding, network, server CPU, and client serialization.

### 31.1. Useful Tools

- `INFO commandstats`: server-wide call counts and CPU time by command type.
- `SLOWLOG GET`: commands exceeding configured slow thresholds, not all commands.
- `LATENCY` tools: Redis latency monitoring events.
- `MEMORY USAGE key`: estimated server RAM used by a key—**not disk bytes read or network bytes transferred**.
- Client APM: request duration, command type, response size.
- Network counters: server-level ingress/egress.

### 31.2. `MEMORY USAGE` Is Not Response Size

A Redis hash carries internal memory overhead distinct from a serialized JSON response. `GET` on a string and `HGETALL` on a hash also have different output costs.

### 31.3. Avoid `KEYS *` in Production

Full-keyspace scans block or stall the server and disrupt other traffic. `SCAN` iterates incrementally with a cursor, yet **does not eliminate total scan work** and still needs rate limiting.

### 31.4. `MONITOR` Is Sensitive

Streaming every command adds heavy overhead and exposes sensitive keys/values; never enable it unconditionally just to count hot keys.

---

## 32. Redis Cluster: Keys ≠ Slots ≠ Primaries

Each key hashes to one slot; slots map to primaries. A `GET` typically routes to the current slot owner.

Example:

```text
1 key touched
1 hash slot
1 primary
```

If reading from Redis replicas where configured and supported by the client, replica contacts and freshness differ.

### 32.1. `MGET` and Multi-Key Commands

Multiple keys can hash to multiple slots. Redis Cluster restricts multi-key commands across slots depending on version/client; never assume cross-slot `MGET` runs atomically.

### 32.2. One Hot Key Still Has One Owner

Even with dozens of primaries, one hot key can saturate a single primary. L1 caches, read replicas, or logical read copies spread read load where freshness permits.

### 32.3. Counting Bytes

Measure **serialized value size** and network egress, never treating `MEMORY USAGE` as physical bytes read per GET. Especially for in-memory Redis, “disk bytes read” per GET does not apply like in LSM stores.

---

## 33. Search Engines: `size=20` Does Not Mean Inspecting 20 Documents

A full-text/ANN query in Elasticsearch/OpenSearch can:

1. Scatter requests across multiple shards.
2. Read postings/inverted indexes or vector graphs.
3. Collect candidates.
4. Score and filter candidates.
5. Merge top results.
6. Fetch source fields and serialize hits.

### 33.1. Metrics to Separate

- Returned `hits`.
- `total hits` per API calculation/estimation rules.
- Targeted, successful, and failed shards.
- Query phase vs fetch phase elapsed time.
- Candidates/documents visited where profiling exposes them.
- Disk/index segment reads or cache metrics.
- Bytes of fetched source fields.

### 33.2. Profile API

Search engines provide profiling/query-plan tools on supported versions. They clarify execution phases, yet **carry overhead** and do not always yield a single `documentsExamined` total like MongoDB.

### 33.3. `track_total_hits` Is Not Rows Examined

Total hits reflects match counting per API parameters, not how many postings, vector nodes, or candidates were visited.

### 33.4. ANN Needs Different Metrics

For kNN/ANN:

- Candidate pool size.
- Visited graph nodes/segments where telemetry exists.
- `k`, `numCandidates` / search breadth.
- Recall@K relative to exact search.
- Query/fetch bytes and p99.

Widening candidate breadth improves recall while multiplying work; never tune solely for p50 latency.

---

## 34. Materialized Views / Read Models: Small Output Does Not Mean Small Processing

A reporting API:

```text
GET /analytics/sales/daily?date=2026-11-14
```

may return one record:

```json
{"date":"2026-11-14","total":125000000}
```

If served from a pre-aggregated read model, the query is a point lookup.

If computed on the fly over millions of orders, the output is still one record while the backend scans a massive set.

### 34.1. Measure Read-Model Build Cost Too

Materialized views shift work from **read time** to **event-processing / update time**. Total system cost does not vanish; measure:

- Writes/events consumed.
- Update fan-out.
- Aggregation latency.
- Read-model storage.
- Source-to-visible lag.
- Reconciliation/rebuild cost.

### 34.2. Never Use Stale Read Models for Invariants

For example, `availableSeats` on a dashboard is a projection; reserving the last seat must hit the authoritative store with a conditional write, never trusting the dashboard view.

---

# Part VII — Measuring from Java Applications and Benchmarks

## 35. Java Instrumentation: Separate Time, Result Count, and Response Bytes

Illustrative example once the app receives a DTO list and serializes JSON. Note `responseBytes` here is **API DTO UTF-8 JSON bytes**, not storage or database wire bytes.

```java
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.Objects;
import java.util.function.Function;
import java.util.function.Supplier;

public final class QueryInstrumentation {

    record Sample(
        String queryName,
        long elapsedNanos,
        int returnedRecords,
        int responseJsonBytes
    ) {
        double elapsedMillis() {
            return elapsedNanos / 1_000_000.0;
        }
    }

    static <T> Sample measure(
            String queryName,
            Supplier<List<T>> queryOperation,
            Function<List<T>, String> toJson
    ) {
        Objects.requireNonNull(queryOperation);
        Objects.requireNonNull(toJson);

        long start = System.nanoTime();
        List<T> results = queryOperation.get();

        // This section also measures serialization.
        String json = toJson.apply(results);
        long elapsed = System.nanoTime() - start;

        return new Sample(
            queryName,
            elapsed,
            results.size(),
            json.getBytes(StandardCharsets.UTF_8).length
        );
    }
}
```

### 35.1. Define the Measurement Boundary Clearly

In this example, `elapsed` covers **`queryOperation` + serialization**, not solely the database round trip. Record separate timestamps if splitting the two phases.

### 35.2. Never Serialize Twice Just to Measure in Production

In real endpoints, capture byte counts from the **actual response serialization pipeline** or HTTP instrumentation rather than re-serializing every response and burning extra CPU/heap.

### 35.3. HTTP Compression

When responses use gzip/br compression, `json.getBytes(UTF_8).length` is the **pre-compression** size; wire bytes can be much smaller. Always state the representation.

### 35.4. Sensitive Data

Never log entire responses just to count bytes. Record counters and authorized trace IDs.

---

## 36. Java: Per-Query Measurement Interface Without Fabricated Metrics

An application interface can collect counters by **supported source**:

```java
public record QueryWorkSample(
    String queryShape,
    long returnedRows,
    Long indexEntriesExamined,
    Long recordsExamined,
    Long logicalPartitionsTargeted,
    Integer physicalShardsTargeted,
    Long logicalBytesRead,
    Long physicalDiskBytesRead,
    Long responseBytes,
    long elapsedNanos,
    String measurementSource
) {}
```

### 36.1. Why Nullable `Long`?

If an engine lacks per-query disk bytes, record `null`, never 0.

### 36.2. Do Not Blindly Sum Counters of Different Scopes

If 2 pages hit the same shard, summing `physicalShardsTargeted=2` measures **shard contacts**, not **distinct shards**. Name fields and aggregation logic accurately.

### 36.3. MeasurementSource

Examples:

```text
mongodb-explain-executionStats
dynamodb-query-response
cassandra-sampled-trace
redis-client-payload-estimate
node-io-delta-isolated-lab
```

This prevents dashboards from equating estimated bytes with exact bytes or engine-scanned items with returned rows.

### 36.4. Sampling

Run heavy explain/tracing only on an approved sample to avoid overhead, while lightweight client metrics observe 100% of traffic.

---

## 37. Benchmarking: Both Workload and Dataset Must Be Representative

A useful benchmark is far more than running one query 100 times and taking the mean.

### 37.1. Dimensions to Control

- Dataset size: 10 thousand, 1 million, 100 million records.
- Record sizes: small / medium / very large.
- Partition width: from a few rows to giant partitions.
- Predicate cardinality and selectivity.
- Distributions: uniform, skewed, Zipf-like.
- Read/write mix.
- Cold cache vs warm cache.
- Query shape and projection.
- Page size and total pages consumed.
- Concurrency, open-loop arrival rates, retries.
- Replica lag / consistency settings.
- Network/AZ placement.
- Background compaction, backups, and index builds.

### 37.2. Open-Loop vs Closed-Loop

**Closed-loop**: clients issue a new request after the previous completes; when the server slows, send rate drops automatically, masking overload.

**Open-loop**: emits arrivals on a latency-independent schedule/rate to reveal queue buildup and saturation, bounded by safe load-test guardrails.

### 37.3. Coordinated Omission

If a generator times requests only when able to send, delays/queues go unrecorded. Benchmarks need p99 methods that do not hide latency under overload.

### 37.4. Never Use Uniform Data When Production Is Skewed

If 5% of customers hold 80% of orders, uniform random keys make tests look “blazing fast” while production hot partitions choke.

---

## 38. Benchmark Scenario with Hypothetical Numbers

Consider four query shapes across NoSQL patterns. Numbers below are **illustrative data for reading metrics**, not real measurements.

| Query Shape | Returned | Examined | Logical Partitions | Shards | Storage Bytes Read | API Response |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A — Lookup order by ID | 1 | 1 | 1 | 1 | 8 KiB | 1 KiB |
| B — List orders missing index | 20 | 4,000 | 120 | 8 | 17 MiB | 5 KiB |
| C — Find nonexistent SKU via broad scan | 0 | 1,000,000 | 12,000 | 16 | 640 MiB | 0.5 KiB |
| D — Read one large document | 1 | 1 | 1 | 1 | 20 MiB | 19 MiB |

### 38.1. Interpreting Query A

Few examined, few partitions, tiny bytes. Looks like a well-targeted point lookup.

### 38.2. Interpreting Query B

\[
A_{\mathrm{records}}=4000/20=200.
\]

High scanned/returned ratio. Inspect partition keys, indexes, and sorts before adding caches or nodes.

### 38.3. Interpreting Query C

Zero results yet massive scan. Critical case for miss queries. `A_records` is undefined because `returned=0`; still report absolute work.

### 38.4. Interpreting Query D

Zero record amplification yet huge payload. Consider projections, splitting blobs, or object storage depending on endpoint.

### 38.5. Do Not Rank by a Single Column

B is a scan/fan-out problem; D is byte-heavy; C is a miss-scan problem; A can still become a hot-key bottleneck at extreme QPS. Optimize per bottleneck and business need.

---

## 39. Connecting Read Work to p99 Latency

When a query touches multiple shards and waits for all replies, latency can be governed by the slowest shard:

\[
T_{\mathrm{query}}
\approx
T_{\mathrm{route}}
+
\max(T_1,T_2,\ldots,T_S)
+
T_{\mathrm{merge}}.
\]

This models parallel fan-out conceptually, not every query or consistency protocol exactly.

### 39.1. More Shards Increase the Odds of Hitting a Slow Shard

When a query depends on many shards, a tail event on any single shard delays the entire query. Reducing fan-out often improves p99 even when each shard reads little.

### 39.2. Fewer Shards Are Not Automatically Faster

One shard examining 10 million records can be slower than fanning out across 10 shards reading 100 records each. Always compare **work per shard**.

### 39.3. Storage Bytes and Latency Are Non-Linear

Reading 100 MiB sequentially from cache can beat many tiny random disk reads. I/O patterns, compression, cache hits, CPU, and network all matter.

### 39.4. Little's Law

In steady state:

\[
L=\lambda W
\]

with \(L\) average in-flight requests, \(\lambda\) throughput, and \(W\) average latency. If latency climbs due to scans, in-flight counts and queues surge under high arrival rates.

---

## 40. Finding the Saturation Point of a Query Shape

A load test should step up offered load gradually:

```text
200 QPS -> 400 QPS -> 800 QPS -> 1,200 QPS
```

At each tier, record:

- Achieved throughput.
- p50/p95/p99 client latency.
- Examined count distribution.
- Shards/partitions touched.
- Storage bytes/s, disk IOPS, CPU.
- Retry/throttle/error rates.
- Queue / connection pool wait.
- Per-shard skew.
- Output bytes.

### 40.1. Where Performance “Breaks”

If p99 jumps sharply from 40 ms to 600 ms at 900 QPS while throughput plateaus, saturation has hit. Queries with high read amplification hit this breaking point early.

### 40.2. Average QPS Is Insufficient

A 10-second 10× burst can trigger disk/replica cache misses and queue explosions. Test both bursts and sustained load.

### 40.3. Tie Results to Hardware and Configuration

Document topology, node/shard counts, storage class, replica count, engine version, cache warm state, and consistency; never publish “this query sustains 1,000 QPS” as an immutable property.

---

## 41. From Measurements to Query Budgets and SLOs

An API needs a **work budget** alongside its latency SLO.

Illustrative policy example:

```yaml
queryShape: orders-by-customer-v3
tenantScope: required
maxPageSize: 50
maxQueryPages: 4
maxTimeRangeDays: 90
requirePartitionKey: true
latencySloP99Millis: 200
maxDocsExaminedPerPage: 5000
maxShardsTargeted: 4
maxEstimatedStorageReadMiB: 64
```

**This is a conceptual specification, not an official configuration file for any NoSQL driver.**

### 41.1. One Option Cannot Enforce Every Budget

`maxTimeMS`, page size, and request timeouts do not directly cap storage bytes read. Some metrics can only be measured post-hoc for alerting and query governance.

### 41.2. Avoid Overly Rigid Hard-Coded Budgets

Legitimate offline analytics may need broad scans. Separate:

- Interactive point reads.
- Paginated lists.
- Searches.
- Aggregations/reporting.
- Backfill/admin jobs.

Each tier has its own latency and work budget.

### 41.3. Separate App and Engine Guards

- Application: bound time ranges, top-K, `pageSize`, tenant scope.
- Database: indexes/partition keys, timeouts, capacity caps, transaction conditions.
- Infrastructure: rate limits, worker pools, concurrency/bulkheads.
- Monitoring: detect read-amplification regressions.

---

# Part VIII — Evidence-Based Optimization

## 42. When Examined Record Counts Are High

Causes to examine:

1. Missing index or index not supporting predicates.
2. Mismatched index prefix or sort order.
3. Application-side filtering instead of pushdown.
4. Querying non-partition-key attributes in a wide-column DB.
5. Low selectivity from overly broad predicates.
6. `COUNT`/aggregations recomputing over all data.
7. Tombstone/TTL-heavy storage.
8. Deep offset pagination.
9. Overly large search candidate pools.
10. Querying a read model misaligned with the access pattern.

### 42.1. Interventions

- Optimize indexes and selective query predicates.
- Build read tables/materialized views aligned with access patterns.
- Switch to keyset pagination.
- Bound query ranges and time-partition data.
- Clean up tombstones/compaction per engine mechanics.
- Replace live recalculations with pre-aggregation where lag is acceptable.

### 42.2. Re-Measure After Every Change

An index can cut examined reads while slowing writes. A read model cuts source reads while adding CDC lag. Never optimize one number while ignoring total cost.

---

## 43. When Partition / Shard Counts Are High

Causes:

- Missing shard/partition key in queries.
- Partition key placed on a low-cardinality field.
- Secondary-index query fan-out.
- Historical queries spanning too many time buckets.
- Cross-tenant analytics on shared tables.
- Query planner unable to route due to filter syntax.
- Wide `IN` lists across many keys.

### 43.1. Optimization Directions

- Require tenant/customer/routing keys in API/query contracts.
- Choose partition keys around frequent queries.
- Build read tables keyed by customer/status/date buckets.
- Cap partitions an interactive request may touch.
- Isolate analytics fan-outs from critical interactive traffic.
- Balance shard distribution and capacity around hot keys.

### 43.2. Fan-Out Can Be an Inevitable Cost

Computing company-wide total revenue may legitimately require fan-out. For frequently repeated queries, pre-aggregated read models shift where that cost is paid.

### 43.3. Do Not Just Add Shards

Adding shards shrinks data per shard yet increases coordinator fan-out for unrouted queries. Measure the full topology after scaling out.

---

## 44. When Bytes Read Are High

Possible causes:

- Documents/items carrying blobs unneeded by list endpoints.
- Missing projections or covering indexes.
- Wide rows/partitions.
- Many storage blocks fetched during range scans.
- Poor locality / random I/O.
- Suboptimal compression or encoding.
- Scanning across many versions/tombstones.
- Huge network payloads even at low examined counts.
- Repeatedly reading identical data without caching.

### 44.1. Optimize Data Layout

- Split summaries from details.
- Move large images/videos/blobs to object storage with proper URLs/authorization.
- Project only fields required by the response contract.
- Evaluate covering indexes, column families, or read models per engine.
- Tune compression balancing CPU and I/O.
- Cache frequently read, slowly changing data within freshness bounds.

### 44.2. Never Assume Projections Always Cut Physical Reads

In document stores, projecting a few fields often still loads the full document storage page even though the wire response shrinks. In some columnar layouts, projections cut storage bytes substantially. **Measure on your real engine.**

### 44.3. Caching Does Not Make the Source Query Cheap

A cache hit avoids origin work completely, yet on cache misses or evictions the origin query remains expensive. Cut amplification at the source in addition to caching.

---

## 45. When Work Counts Look “Good” Yet p99 Is Still Bad

Possible reasons:

- Query examines 1 record yet hits a hot key overloading one node.
- Client connection pool queueing.
- Replica quorum/lag waits.
- Heavy Java GC or serialization.
- Slow cross-region networking.
- Cold-cache random storage I/O.
- Lock/conditional-write contention.
- Load generator suffering coordinated omission.
- Retry storms amplifying traffic.
- Slow search-engine merge/fetch phases.
- Backend failover/compaction tail spikes.

### 45.1. Method

Pair per-query work with:

```text
client p99
server p99
pool wait
IOPS / disk wait
CPU / GC
network RTT/bytes
retries
shard max latency
```

A single isolated metric rarely explains tail latency completely.

### 45.2. One Row Can Still Take Hundreds of Milliseconds

If every row triggers another network call or massive blob decoding, `recordsExamined=1` does not guarantee a fast endpoint.

---

## 46. Avoid Misleading Warm/Cold Cache Benchmarks

Warm vs cold example:

```text
Run 1 (cold):  320 ms, 80 MiB physical read
Run 2 (warm):   25 ms, near 0 disk read
```

With the exact same query shape, records examined may be identical.

### 46.1. Report Both

- Cold-start / cache-miss p95/p99.
- Warm steady-state p95/p99.
- Cache eviction / failover scenarios.

### 46.2. Never Flush Production Caches Just to Test

Flushing caches can trigger outages. Use dedicated benchmark environments or approved isolation strategies.

### 46.3. Watch OS Caches Too

Clearing an application cache does not clear the OS page cache or database buffer cache. State exactly which cache tier was cold.

### 46.4. Compression Skews Byte Comparisons

Compressed on-disk vs decoded representations differ widely. Compare physical bytes under identical configurations to avoid flawed conclusions.

---

## 47. Regression Guards in CI and Load Tests

When changing queries, indexes, or schemas, save a baseline:

```text
Query shape: orders-by-customer-v3
Dataset: skewed-1m
Baseline:
  returned: 20
  keysExamined: 22
  docsExamined: 20
  shardsTargeted: 1
  p99: 80 ms under 500 QPS
```

Test goals:

- Query shape does not lose its tenant/partition key.
- Query plan does not regress from targeted to full scan.
- Examined counts do not jump 100x.
- p99 stays within SLO under representative load.
- Network response bytes do not bloat from unneeded new fields.

### 47.1. Do Not Write Brittle Tests Against Exact Plan Strings

Optimizers rename stages/plans across engine upgrades, index stats, and data shifts. Assert **work/correctness properties and budgets**, not fragile explain-plan strings.

### 47.2. Baselines Need Provenance

Record database version, schemas/indexes, dataset hash, load profile, consistency, and warm state. Otherwise metric shifts may come from environment drift.

### 47.3. Never Pass/Fail p99 from a Single Run

Latency varies. Run sufficient samples, report variance/confidence, and avoid false alarms from tiny sample counts.

---

# Part IX — Security, Accuracy, and Operations

## 48. Measuring Query Work in Multi-Tenant Systems

One tenant might own 90% of the data. An endpoint with a tenant filter that still performs a full scan can degrade every other tenant.

### 48.1. Enforce Tenant Scope

Derive tenant scope from the authenticated context, never trusting client-supplied `tenantId`. Enforce at repository/service layers and database permission layers where supported.

### 48.2. Per-Tenant Work Budgets

Set rate limits, concurrency budgets, and workload isolation by tenant tier or API priority. Never let one tenant's broad query monopolize the cluster.

### 48.3. Metrics Must Not Leak Identities

Expose top hot tenants only to authorized ops tools, avoiding raw customer IDs in logs/metrics. Use tiers, groups, or governed hashed labels.

### 48.4. Indexed Queries Can Still Leak Data

A blazing-fast query missing a tenant predicate can expose another tenant's records. **Performance correctness never replaces security correctness.**

---

## 49. SLOs: Speed, Cost, and Data Read Volume

A balanced target set includes:

| Category | Example Metric | Must Specify |
| --- | --- | --- |
| Experience | End-to-end p99 latency | Endpoint, concurrency, traffic mix |
| Scalability | QPS at p99 SLO | Topology, payload, errors |
| Work | Docs/items examined per request | Engine semantics, sampling |
| Routing | Distinct shards/partitions touched | Logical vs physical |
| I/O | Read bytes/request and bytes/s | Logical/disk/network scope |
| Cost | DynamoDB consumed capacity/read | Consistency, size, API |
| Data | Returned count and payload bytes | Page vs full logical query |
| Stability | Retry/error/throttle rates | Timeouts, overload |
| Fairness | Cost per tenant/query class | Cardinality and limits |
| Freshness | Read version / replica lag | Business consistency contract |

### 49.1. Catch Expensive Queries Despite Small Responses

Alert on high examined/returned ratios, and also set absolute alerts for `returned=0` with massive examined counts.

### 49.2. Do Not Mask Bugs Behind Cache Hits

Monitor and periodically test source fallback paths; otherwise a single cache eviction wave can overwhelm the database.

---

## 50. Runbook: Investigating a Slow NoSQL Query

### Step 1 — Confirm Scope

1. Which query shape saw p95/p99 jump?
2. Is it isolated to one tenant or system-wide?
3. Did concurrency, retries, or page size change?
4. Did indexes, schemas, deployments, or read consistency change?
5. Is there a cold cache, compaction, failover, or hot partition?

### Step 2 — Collect Work Measurements

6. Returned count per page and per full logical request?
7. Examined counts / index keys / scanned counts?
8. Logical partitions / physical shards / replicas targeted?
9. Are per-shard skew and tombstone/SSTable metrics available?
10. Where are storage logical/physical bytes measured?
11. Are response bytes wire bytes or pre-compression bytes?
12. Query plans, client/server latency, network/pool waits?

### Step 3 — Pinpoint the Bottleneck

13. High examined → index/filter/access path.
14. High shards → routing/partition key/fan-out.
15. High bytes → payload/layout/projection/caching.
16. Low work yet slow → hot key, queues, network, GC, replica lag.
17. Empty response yet huge scan → missing/negative query path.
18. Many retries → driver/timeout/backpressure.

### Step 4 — Test Optimizations

19. Prototype index, schema, or materialized read-model changes in a lab.
20. Test against skewed data and hot partitions.
21. Run both cold/warm workloads and check p99 at representative arrival rates.
22. Compare per-query work before/after, not elapsed time alone.
23. Verify write amplification and consistency impact.
24. Canary and prepare rollback for risky changes.
25. Monitor query-work regressions post-rollout.

---

## 51. Common Misconceptions to Avoid

### 51.1. “Returning 20 records means the database read only 20”

No. Filtering, sorting, scanning, tombstones, and fan-out can inspect far more.

### 51.2. “`LIMIT 20` guarantees bounded I/O”

No. Where and how limits apply depends on engine and query plan.

### 51.3. “`nReturned` equals `rowsExamined`”

No. It measures executor output in scope, not input work.

### 51.4. “`docsExamined=0` means the query costs zero resources”

No. Covered index queries still scan index keys/blocks and consume CPU/network.

### 51.5. “DynamoDB `ScannedCount` is a disk read count”

No. It counts items evaluated per API semantics.

### 51.6. “DynamoDB `ConsumedCapacity` equals bytes read”

No. It represents capacity units governed by item size, mode, and operation rules.

### 51.7. “`FilterExpression` cuts read charges proportionally to discarded records”

No. Filters apply post-read per Query semantics.

### 51.8. “Projection always reduces physical bytes”

Not always. It shrinks response bytes, while storage access depends on data layout.

### 51.9. “Partition count equals page count”

No. One logical partition can span many pages; one page can touch many partitions.

### 51.10. “One shard means one replica”

No. Each shard can have multiple replicas, and consistency protocols may contact several nodes.

### 51.11. “More shards are always slower than one shard”

No. Total work, parallelism, stragglers, skew, and I/O patterns govern latency.

### 51.12. “One partition is always cheap”

No. A wide partition with tombstones and many SSTables can be very expensive.

### 51.13. “Seeing `IXSCAN` means the query is optimal”

No. An index scan can inspect millions of entries.

### 51.14. “Any query with `COLLSCAN` is broken”

Not necessarily for tiny collections or offline jobs, though scale and SLOs must be checked.

### 51.15. “A 5 KiB response means only 5 KiB was read”

No. The engine may have scanned hundreds of MiB to return a few KiB.

### 51.16. “Cache hits reduce how many logical records the source query examines”

When cache serves the hit, the origin skips work; **when the origin query runs**, warm caches do not reduce logical records examined.

### 51.17. “`explain` accurately measures disk bytes for every MongoDB query”

No. `explain` is not a universal per-query physical disk-byte report.

### 51.18. “All engines count `rowsRead` identically”

No. MongoDB docs/keys, DynamoDB items, Cassandra rows/cells/SSTables, and search candidates follow distinct semantics.

### 51.19. “One warm-cache measurement suffices for capacity planning”

No. Cold caches, failovers, and bursts completely change physical I/O.

### 51.20. “If average latency is fine, p99 is fine”

No. Scatter-gather, stragglers, and hot partitions drive p99 sharply upward.

### 51.21. “Retries do not add database work”

Retries repeat queries—sometimes while the earlier attempt is still running.

### 51.22. “`Count=0` means a DynamoDB Query has no more data”

False if `LastEvaluatedKey` is non-empty, especially when filters discard a whole page.

### 51.23. “Partition count from a query plan always equals partitions actually read”

Plans may only estimate or list targets; actual contacts vary with routing, retries, and speculative reads.

### 51.24. “Putting every customer ID in metric labels is necessary”

No. It explodes cardinality and leaks PII.

### 51.25. “Query optimization only needs shrinking response bytes”

No. Backend I/O, CPU, and shard fan-out can still remain huge.

### 51.26. “Adding indexes has no write cost”

Indexes must be updated, consuming storage and CPU; measure the total workload.

### 51.27. “With a cache in front, optimizing the source query is unnecessary”

A cache flush sends full traffic to the origin and exposes heavy scans.

### 51.28. “Using a read replica still gives strong consistency”

Depends on engine and read policy; replica lag can serve stale data.

---

## 52. Practice Exercises

### Exercise 1 — Computing Amplification

A query returns 40 documents after examining 8,000 documents. Compute record amplification.

**Hint:** \(8000/40=200\).

### Exercise 2 — Empty Result

A query returns 0 while `docsExamined=500000`. Should you report the ratio as 500,000?

**Hint:** Report ratio as N/A and absolute scanned count 500,000; state any heuristic explicitly.

### Exercise 3 — Index-Covered

A MongoDB query shows `totalDocsExamined=0`, `totalKeysExamined=100`, `nReturned=20`.

**Question:** Does it cost zero work?

**Hint:** It still scans 100 index entries and incurs CPU/cache/network cost.

### Exercise 4 — Byte Amplification

Storage reads 32 MiB; API response is 8 KiB. Compute the byte ratio in MiB/KiB.

**Hint:** \(32×1024/8=4096\).

### Exercise 5 — Logical vs Physical

A CQL query touches 200 logical partitions across 8 physical shards/nodes.

**Question:** Why not report `partitions=8`?

**Hint:** Because logical partitions and physical shards are different units.

### Exercise 6 — Replica Count

A logical partition has 3 replicas, and a read consistency policy contacts 2 replicas.

**Question:** Are logical partitions touched 1 or 2?

**Hint:** Still 1; replica contacts are 2 under that assumption.

### Exercise 7 — Page Count

A DynamoDB Query returns 5 pages with `ScannedCount` values 100, 200, 50, 90, and 60.

**Question:** What is total items evaluated?

**Hint:** 500.

### Exercise 8 — Zero-Result Page

A DynamoDB page returns `Count=0` with a non-empty `LastEvaluatedKey`. Should you stop?

**Hint:** No if continuing to read per pagination contract.

### Exercise 9 — `FilterExpression`

A Query reads/evaluates 5,000 items to return 10. If you alter `FilterExpression` while keeping the key condition fixed, can you expect read capacity to drop proportionally?

**Hint:** No; filters apply post-read per Query semantics.

### Exercise 10 — DynamoDB Projection

An item holds 100 KiB of data; the response projects only 2 attributes totaling 1 KiB.

**Question:** Why does RCU consumption not drop 100x?

**Hint:** Read capacity depends on read item/index size and mode, not response projection alone.

### Exercise 11 — MongoDB Explain

`nReturned=20`, `keysExamined=100000`, `docsExamined=5000`.

**Question:** What are the three key signals?

**Hint:** Wide index range scan, large document fetches, high amplification; inspect winning plan, predicates, and sort.

### Exercise 12 — MongoDB Covered Query

When can replacing `find({tenantId,orderId}).project({status:1})` with a suitable index eliminate document fetches?

**Hint:** When all filtered and projected fields can be served from the index and the plan confirms covered execution.

### Exercise 13 — Sort

A query has `LIMIT 20` yet must sort one million candidates due to no supporting index.

**Question:** Does `LIMIT` guarantee reading only 20?

**Hint:** No. Inspect the sort plan and indexes.

### Exercise 14 — Sharding

A query lacks the shard key, returns 1 document, yet fans out to 24 shards.

**Question:** What should be investigated?

**Hint:** Scatter-gather and routing fan-out; check how much each shard examined.

### Exercise 15 — Wide Partition

A Cassandra partition holds 1 million rows with `LIMIT 20` over a clustering range.

**Question:** Why can it still be slow despite “only one partition”?

**Hint:** Tombstones, SSTables, clustering access, payloads, and cache misses.

### Exercise 16 — Tombstones

A query searches for 10 live rows past 50,000 deleted rows.

**Question:** Does returned record count show total work?

**Hint:** No; inspect tombstone scans and I/O metrics.

### Exercise 17 — Consistency

Switching `LOCAL_QUORUM` to `ONE` reduces replica contacts, yet introduces what risk?

**Hint:** Freshness/consistency and business semantics change; evaluate trade-offs explicitly.

### Exercise 18 — Response Bytes

Java computes `toJson(dto).getBytes(UTF_8).length=2048`.

**Question:** Are these server disk bytes or response representation bytes?

**Hint:** Pre-compression UTF-8 JSON bytes at the API layer.

### Exercise 19 — Redis Memory

`MEMORY USAGE` returns 4000. Does a `GET` read 4000 disk bytes?

**Hint:** No. That is server RAM used by Redis for the key.

### Exercise 20 — Search Top-K

A search request with `size=10` hits 8 shards and inspects thousands of candidates.

**Question:** Is that necessarily wrong, and what should you measure?

**Hint:** Not necessarily; measure scoring/filtering work, per-shard latency, recall@K, and index/cache bytes.

### Exercise 21 — Cache

Warm run takes 10 ms; cold run takes 300 ms; docs examined stay identical.

**Question:** Why can physical bytes read differ?

**Hint:** Buffer/OS cache hits replace disk reads while logical query work stays unchanged.

### Exercise 22 — Hot Key

A point lookup reads 1 item on 1 partition, yet 60,000 QPS saturates the node.

**Question:** Where can you optimize?

**Hint:** L1/L2 caches, read replicas/read copies, routing/capacity—not just indexes.

### Exercise 23 — Query Budget

An interactive endpoint allows `pageSize=50000`, a 5-year `timeRange`, and an optional tenant key.

**Question:** Which guards are needed?

**Hint:** Authenticated tenant scope, bounded page/range, routing key, deadline, and rate/IO budgets.

### Exercise 24 — Per-Page vs Logical Request

A client fetches 10 pages of 20 records each. Why is reporting only page-1 metrics misleading?

**Hint:** It hides total scans, bytes, page count, and retries of the full user operation.

### Exercise 25 — Load Skew

Uniform tests show 30 ms p99; a production hot tenant hits 900 ms p99.

**Question:** What must the dataset/test add?

**Hint:** Skew/Zipf distributions, hot partitions, varied sizes, bursts, and replica/cache states.

### Exercise 26 — Before/After Comparison

Before adding an index: `docsExamined=50000`, p99=400 ms. After: `docsExamined=25`, p99=80 ms, yet write p99 rises.

**Question:** How do you evaluate this?

**Hint:** Major read gain, yet balance index write/storage overhead across the total workload.

### Exercise 27 — Estimated Metrics

A node records 100 GiB of disk reads over 10 minutes alongside 1 million queries and background compaction.

**Question:** Can you declare each query read exactly 100 KiB?

**Hint:** No. Other workloads, compression/cache, and background I/O overlap; that is just rough division needing isolation and provenance.

### Exercise 28 — Comprehensive Experiment Design

A Java service uses MongoDB as the orders source, DynamoDB for `orders_by_customer`, Redis cache, and OpenSearch for full-text search. Users report slow lookups at 10 million orders.

Design an experiment covering:

1. Query shapes and tenant authorization.
2. Dataset size, skew, and record sizes.
3. Page size and page count per logical request.
4. MongoDB `nReturned`, `keysExamined`, `docsExamined`.
5. DynamoDB `Count`, `ScannedCount`, `ConsumedCapacity`.
6. Redis response size and cache hit/miss.
7. OpenSearch shards, query/fetch phases, and ANN/keyword candidates if any.
8. Logical partitions, physical shards, and replicas.
9. Storage logical/disk/network bytes and measurement sources.
10. Cold/warm caches, p95/p99, and retries.
11. Read amplification and zero-result queries.
12. Index/schema/read-model experiments.
13. Work budgets and load tests up to saturation.
14. Security and consistency validation.
15. Canary, rollback, and regression monitoring plans.

**Hint:** Optimizing only “response size” or “adding Redis” is insufficient. Determine whether the bottleneck is **examination, fan-out, bytes/I/O, contention, or network**.

---

## 53. Checklist for Measuring NoSQL Read Work

### A. Define Scope

1. Define the endpoint and query shape.
2. Separate one page, one DB call, and one logical user request.
3. Document engine, version, topology, dataset, and consistency.
4. Specify tenant/partition keys and workload distributions.
5. Track retries, page counts, and concurrent operations.

### B. Count Records

6. Measure returned records.
7. Measure examined documents/items/index entries where supported.
8. Distinguish rows, cells, tombstones, SSTables, and candidates.
9. Compute amplification when denominator > 0; report N/A for `returned=0`.
10. Inspect query plans and filter/sort stages.
11. Never assume `LIMIT` bounds absolute work.

### C. Count Partitions

12. Distinguish logical partitions, physical shards, and replica contacts.
13. Measure or infer routing from queries/schemas, labeling estimated vs measured.
14. Track fan-out and max per-shard work.
15. Watch skew/hot partitions, not just total shard counts.
16. Handle distinct partitions carefully when summing across pages.

### D. Count Bytes

17. Distinguish logical bytes, storage blocks, physical disk, inter-node, and response bytes.
18. State compression and cache scope.
19. Never attribute node-wide multi-workload counters to individual queries.
20. Match payload size and I/O telemetry to proper sources.
21. Test cold/warm caches and large-document workloads.
22. Tie byte budgets to latency and cost targets.

### E. Engine-Specific Measurement

23. MongoDB: `explain("executionStats")`, profiler, per-shard plans, and node telemetry.
24. Cassandra: partition-key queries, tracing, tombstone/SSTable/IO metrics.
25. DynamoDB: `Count`, `ScannedCount`, `ConsumedCapacity`, `LastEvaluatedKey`.
26. Redis: client payload sizes, `commandstats`, `slowlog`, server network; never call `MEMORY USAGE` disk bytes.
27. Search: shards, profile query/fetch phases, candidate costs, and recall for ANN.
28. Never mix counters with incompatible cross-engine semantics.

### F. Optimization and Operations

29. Cut examined work via indexes, filters, and access patterns.
30. Cut fan-out via partition/shard keys and read models.
31. Cut bytes via projections, schema layouts, summaries, and targeted caching.
32. Balance read gains against write amplification and consistency.
33. Benchmark with skew, bursts, cold caches, and realistic concurrency.
34. Measure p95/p99, saturation, retries, and pool wait.
35. Enforce work budgets and query-regression alerts.
36. Protect tenant scope, authorization, and metric cardinality.
37. Never treat cache hits or small responses as proof of cheap source queries.
38. Re-measure before/after changes with identical measurement provenance.

### Final Decision Table

| Observation | Likely Cause | Investigate and Optimize |
| --- | --- | --- |
| Low returned, very high examined | Missing index/pushdown, broad scan | Explain/query plan, index/read model |
| Low docsExamined, very high keysExamined | Wide index range scan | Index prefix/order/selectivity |
| Returned=0, huge scanned | Expensive miss path | Indexes, negative caching, budgets |
| Single logical partition yet high p99 | Wide partition, tombstones, hot key | Clustering, SSTables, read cache, bucketing |
| High shards targeted | Missing routing key, scatter-gather | Shard key, query rewrite, projection |
| One shard slower than others | Skew / hot partition | Per-shard metrics, rebalance/data model |
| Few records, huge bytes | Large documents/blobs | Projections, split summary/detail |
| Fast warm, slow cold | Cache/I/O bottleneck | Read-ahead, caching, storage profile |
| High DynamoDB ScannedCount/Count | Filter drops many items post-read | `KeyCondition`/index design |
| High DynamoDB capacity, tiny Count | Large items, read mode, wide Query | Item/index size, key access |
| Small Cassandra LIMIT yet slow | Tombstones, many SSTables, wide partition | Trace/table metrics, data modeling |
| Search `size=10` yet high p99 | Candidate exploration, shards, fetch | Profile, canary tuning, topology |
| Redis GET point read yet node choked | Hot key / network / CPU | L1/read copies/replicas/rate limits |
| Low query work yet client slow | Pool / network / GC / retries | APM, driver metrics, end-to-end traces |
| Faster reads post-index, slower writes | Write amplification | Rebalance index cost vs workload |
| Cache fine yet outage floods DB | Expensive source query | Optimize fallback query, bulkheads/prewarm |

**Conclusion:** Evaluating a NoSQL query requires knowing **how many records/index entries the database actually examined, how many logical partitions/physical shards it touched, and how many bytes it read at each layer**. `LIMIT`, response size, and single-run timing cannot replace those metrics. Combine **query plans/profilers, driver metrics, tracing, storage/network telemetry, and load tests**; explicitly state whether metrics are direct or estimated, per-page or full-request, and cold or warm cache. Break problems down into **read amplification, fan-out, payload/I/O, and contention** before selecting indexes, partition keys, read models, projections, or caches. A well-optimized query is not merely fast today—it enforces **clear work budgets and scales cleanly as data, tenants, and traffic grow**.
