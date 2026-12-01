# Verifying Indexes With Latency, Records Examined, and Bytes Read

A NoSQL query returning 20 orders does not mean it only read 20 records. If the system scans hundreds of thousands of orders, filters by store and status, sorts everything, and only then keeps the first 20 rows, the query remains slow and heavy on CPU, memory, and I/O. On tiny dev datasets, it looks instant; once volume and concurrency climb, latency breaks down.

Therefore, never declare **"optimized with an index"** merely because `createIndex` succeeded or `IXSCAN` appeared in an execution plan. Every index must be **verified with before-and-after metrics**:

- **Latency:** How long do callers wait, especially p95/p99 under concurrent load?
- **Records and keys examined:** How many documents, rows, items, or index entries did the engine inspect to assemble the output?
- **Bytes read/transferred:** How many logical, disk, cache, network, and response bytes were generated?
- **Correctness:** Does the query return complete results matching filters, ordering, and authorization?
- **Maintenance cost:** How much extra storage, write overhead, RAM, compaction, or build time does the index add?

This lesson presents an evaluation methodology applicable across **MongoDB, Cassandra/ScyllaDB, DynamoDB, Redis, Elasticsearch/OpenSearch, Neo4j**, and vector indexes. Engines do not expose identical counter names or semantics; understand **what each counter measures** before comparing.

## 1. Running Scenario: 20 Newest Orders Ready to Ship

Suppose a multi-tenant sales platform stores:

~~~json
{
  "tenantId": "merchant-a",
  "orderId": "O900",
  "shopId": "shop-12",
  "status": "READY_TO_SHIP",
  "createdAt": "2026-11-14T09:30:00.000Z",
  "customerId": "U42",
  "totalVnd": 1000000
}
~~~

A dispatch screen requires:

> **Q1:** Fetch up to 20 `READY_TO_SHIP` orders belonging to `merchant-a` and `shop-12`, created within the last seven days, ordered by `createdAt DESC`; break timestamp ties by `orderId ASC`.

Query contract:

| Attribute | Illustrative specification |
| --- | --- |
| Tenant and shop | Derived from authenticated context; authorization enforced |
| Predicates | `tenantId`, `shopId`, `status`, `createdAt` range |
| Time window | `[now - 7 days, now)`, using UTC instants |
| Sort | `createdAt DESC, orderId ASC` |
| Page | 20 orders, stable cursor |
| Target | API p95 ≤ 150 ms at expected load |
| Freshness | Per product-accepted consistency/freshness contract |

SLAs and figures in this lesson are **hypothetical learning assumptions**, not executed benchmarks or product guarantees.

### 1.1. Correct Answer Before Measuring Performance

| ID | shop | status | createdAt UTC | Belongs to Q1? |
| --- | --- | --- | --- | --- |
| O900 | shop-12 | READY_TO_SHIP | 11/14 09:30 | Yes |
| O899 | shop-12 | SHIPPED | 11/14 09:29 | No |
| O898 | shop-21 | READY_TO_SHIP | 11/14 09:28 | No |
| O897 | shop-12 | READY_TO_SHIP | 11/14 09:27 | Yes |
| O896 | shop-12 | READY_TO_SHIP | 11/01 10:00 | No, out of range |

An index that returns fast yet misses O897 or returns O899 is still a **broken access path**. When comparing before and after, verify identical IDs and order on the same dataset/snapshot—never drop hard predicates to fake speedups.

### 1.2. Assumed Scale

~~~text
System total:                     10,000,000 orders
Tenant merchant-a:                   800,000 orders
Shop shop-12:                        120,000 orders
Shop-12 READY within 7 days:           3,500 orders
Q1 needs to return:                       20 orders
~~~

Examining 800,000 orders to return 20 yields huge read amplification. With an index on `tenantId, shopId, status, createdAt` providing the needed ordering, the engine may inspect only a small candidate slice and stop. **Whether it actually does so must be verified via query plans and counters.**

## 2. An Index Is an Access Path, Not a Guarantee

An **index** maintains a structure locating data by keys or attributes without scanning every record. Across NoSQL systems, access paths take many forms:

| Structure | Example | Best fit |
| --- | --- | --- |
| Primary key | `(tenantId, orderId)` | Exact single-order lookup |
| Compound secondary index | `(tenantId, shopId, status, createdAt)` | Multi-field filtering, index-order sorting |
| Partition + clustering | `(shopId, dayBucket)`, `createdAt DESC` | Ordered row reads within a partition |
| GSI / alternate key | DynamoDB GSI by shop/status | Accessing items via alternate keys |
| Inverted index | Term → document IDs | Keyword search, filters |
| Graph property index | Nodes by ID/property | Anchoring start nodes before edge traversal |
| Vector ANN index | HNSW/IVF/PQ | Approximate nearest vectors |
| Sorted set | Redis ZSET by timestamp | Members by score/rank |

Indexes can help **filter early**, **skip re-sorting**, **read only needed fields** (*covering index*), or **touch fewer partitions**. Yet an index can also:

- Be ignored by the query planner.
- Filter only partially, still fetching thousands of documents.
- Fail to satisfy sorting because key order mismatches.
- Scan huge numbers of index entries for few results.
- Exceed RAM and raise cache misses.
- Add heavy write cost on inserts, updates, and deletes.

~~~mermaid
flowchart TD
    Q["Q1: 20 newest READY orders"] --> A["A. Scan -> filter -> sort -> limit"]
    Q --> B["B. Partial index -> fetch -> sort -> limit"]
    Q --> C["C. Aligned filter + order index -> fetch top 20"]
    A --> X["Measure rows, bytes, and latency"]
    B --> X
    C --> X
~~~

Path C looks most promising for Q1, yet **must never be declared best without measuring**.

## 3. Distinguishing Measurement Layers

### 3.1. Database, Driver, and API Latency

A request traverses:

~~~text
HTTP request
  -> authentication / authorization
  -> connection pool
  -> network to database
  -> planner / index / data fetch / sort
  -> network and driver decoding
  -> application processing / serialization
  -> HTTP response
~~~

Distinguish:

- **Database execution time:** time spent inside the engine per its instrumentation.
- **Driver latency:** time the client/driver waits to receive and decode results.
- **API end-to-end latency:** full HTTP request-to-response time including auth and app logic.

Seeing `executionTimeMillis = 8` in one `explain` **does not prove** the API has an 8 ms p95. If the API fires 30 extra follow-up queries (*N+1 reads*), Q1's index is not the only bottleneck.

### 3.2. p50, p95, and p99

| Metric | Interpretation | Use |
| --- | --- | --- |
| Mean | Arithmetic average | Summary, easily hides extreme slow requests |
| p50 | Median latency | Typical request |
| p95 | 95% of sampled requests fall below this mark | Common API SLO metric |
| p99 | Slow tail, top 1% slowest | Reveals cache misses, I/O stalls, contention |
| Errors/timeouts | Unfinished requests | Must never be excluded from analysis |
| QPS | Successful queries per second | Must be viewed alongside latency and concurrency |

If an index improves p50 while doubling p99 under concurrency, you cannot declare the new design strictly better. Never exclude timed-out requests just to make p95 look pretty.

### 3.3. Records Examined Differ From Results Returned

Example:

~~~text
documentsExamined = 320000
nReturned         = 20
~~~

The engine examined 320,000 documents to return 20. Ratio:

\[
A_{\mathrm{docs}}=\frac{\mathrm{documentsExamined}}{\mathrm{nReturned}}
\]

Here, `A_docs = 16000`: 16,000 documents examined per returned result.

This ratio is not uniform across all systems. When `nReturned = 0`, **never divide by zero**; report examined candidates separately. When a query is **covered by an index**, fetched documents can be 0 while the engine still scans index entries.

### 3.4. Keys Examined Is a Distinct Metric

A plan can report:

~~~text
keysExamined = 50000
docsExamined = 20
nReturned    = 20
~~~

This shows the index spared extra base document fetches while still examining **50,000 index entries**—perhaps from partial filtering, wide ranges, multikey expansion, or unindexed residual predicates.

Seeing low `docsExamined` alone is insufficient proof of low work. Inspect **keys examined, index bounds, sorts, fetches, and returned counts** together.

### 3.5. Bytes Read Differ From Bytes Returned

| Quantity | Meaning |
| --- | --- |
| Logical bytes examined | Logical data volume inspected by the query |
| Physical disk bytes read | Actual bytes read from storage during the window |
| Cache/buffer pages | Data served from RAM/page cache |
| Index bytes touched | Index data accessed |
| Database network bytes | Bytes transferred between DB and app |
| API response bytes | Bytes sent to end clients |

Scanning 100,000 documents **warm in cache** may show near-zero physical disk reads while burning CPU and memory bandwidth. Returning 20 documents of 1 MiB each burns heavy network bytes even with `docsExamined = 20`.

**Never multiply `docsExamined × documentSize` and claim it equals physical SSD bytes read.** That is only a rough logical estimate; engines also apply compression, page I/O, index lookups, caching, and custom execution mechanics.

## 4. Read Amplification, Selectivity, and Cost per Result

For non-empty results:

\[
\text{Document amplification}
=\frac{\text{documents examined}}{\text{documents returned}}
\]

\[
\text{Index-key amplification}
=\frac{\text{index entries examined}}{\text{results returned}}
\]

When byte counters exist at the same layer:

\[
\text{Byte amplification}
=\frac{\text{bytes read at a defined layer}}{\text{bytes returned at that layer}}
\]

Suppose a query reads 40 MiB of logical data and returns 8 KiB:

\[
\text{logical-byte amplification}
=\frac{40\times1024}{8}=5120
\]

This is a **logical-byte ratio**, not a physical disk I/O ratio.

### 4.1. Selectivity

Suppose a tenant has 500,000 orders and 5,000 match a predicate:

\[
\text{selectivity}=5000/500000=1\%
\]

Indexing a two-value Boolean flag alone may barely shrink scans. A compound index on `tenant/shop/status/time` fits Q1 far better.

However, selectivity varies across tenants, shops, and time windows. An index that shines for a tiny shop may struggle on a shop with millions of orders.

### 4.2. Aggregations Are an Exception Requiring Context

An exact `COUNT(*)` returns **one number** yet may scan millions of rows. A huge `examined/returned` ratio there **does not automatically prove poor indexing**; check whether the engine has summary/count indexes or whether pre-aggregation is warranted.

Similarly, full dataset exports target bytes/second throughput rather than single-page latency.

## 5. Before-and-After Measurement Process

A controlled experiment:

~~~mermaid
flowchart TD
    A["Lock query contract and dataset"] --> B["Measure baseline without matching index"]
    B --> C["Record plan, counters, latency"]
    C --> D["Create index or change access path"]
    D --> E["Confirm index is ready"]
    E --> F["Re-run identical query / load / dataset"]
    F --> G["Compare results and costs"]
    G --> H{"Meets SLA, accurate data, acceptable cost?"}
    H -->|Yes| I["Canary and monitor"]
    H -->|No| J["Adjust and re-measure"]
~~~

Execution steps:

1. **Lock the query contract:** filters, sort, projection, limit, timezone, consistency, authorization.
2. **Select representative data:** small/large tenants, peak days, rare/common statuses, tied timestamps.
3. **Measure baseline:** explain/tracing, p50/p95/p99, key/row/byte counters, throughput, error rates.
4. **Change one primary variable:** add the index or access path; record environment and schema state.
5. **Wait for index build completion:** never measure an unready plan as steady state.
6. **Re-run equivalent workload:** same dataset/snapshot, query, documented cache state, and concurrency.
7. **Verify result correctness:** identical IDs, ordering, pagination, authorization, and freshness.
8. **Measure write and storage costs:** index size, RAM, build duration, write amplification.
9. **Decide against SLOs:** never pick based on one fast single run.

### 5.1. Why Changing Multiple Variables Ruins Conclusions

If you simultaneously add RAM, resize connection pools, warm caches, upgrade the DB, and add an index, you cannot tell what caused the speedup. When multiple changes are needed, measure in stages and log **exact configuration state**.

### 5.2. Small Datasets Do Not Represent Large Datasets

With 500 documents, a collection scan can beat an index because everything sits in RAM. With 50 million documents, that same plan stalls. **The goal is not forcing the planner to always pick an index; the goal is meeting SLAs at real scale.**

## 6. MongoDB: Verifying With `explain` and `executionStats`

MongoDB provides `explain("executionStats")` to inspect:

- `nReturned`: documents returned under that plan.
- `totalKeysExamined`: index keys examined.
- `totalDocsExamined`: documents examined.
- `executionTimeMillis`: runtime recorded for that explain execution, **not API p95**.
- `queryPlanner.winningPlan`: chosen plan, showing stages like `COLLSCAN`, `IXSCAN`, `FETCH`, `SORT`, or version/engine equivalents.

Exact JSON paths of stages vary across MongoDB versions and execution engines; **never draw conclusions solely by grepping for one stage string**.

### 6.1. Initial Query

Sample MongoDB document:

~~~javascript
{
  tenantId: "merchant-a",
  shopId: "shop-12",
  status: "READY_TO_SHIP",
  createdAt: ISODate("2026-11-14T09:30:00Z"),
  orderId: "O900",
  customerId: "U42",
  totalVnd: NumberLong("1000000")
}
~~~

Query Q1 in `mongosh`:

~~~javascript
const from = ISODate("2026-11-07T12:00:00.000Z");
const to = ISODate("2026-11-14T12:00:00.000Z");

const filter = {
  tenantId: "merchant-a",
  shopId: "shop-12",
  status: "READY_TO_SHIP",
  createdAt: { $gte: from, $lt: to }
};

const projection = {
  _id: 0,
  orderId: 1,
  createdAt: 1,
  customerId: 1,
  totalVnd: 1
};

db.orders.find(filter, projection)
  .sort({ createdAt: -1, orderId: 1 })
  .limit(20)
  .explain("executionStats");
~~~

Before adding a suitable index, the planner may perform a broad scan or use an unselective index plus a sort. A **hypothetical** baseline:

~~~text
nReturned           = 20
totalKeysExamined   = 0
totalDocsExamined   = 800000
plan                = COLLSCAN + SORT/LIMIT
executionTimeMillis = 640
~~~

These numbers are **not real measurements** and do not imply MongoDB always picks `COLLSCAN` in that scenario.

### 6.2. Creating a Matching Compound Index

~~~javascript
db.orders.createIndex(
  {
    tenantId: 1,
    shopId: 1,
    status: 1,
    createdAt: -1,
    orderId: 1
  },
  { name: "idx_shop_ready_time" }
);
~~~

Rationale:

- `tenantId`, `shopId`, `status`: equality filters.
- `createdAt`: both range filter and descending sort.
- `orderId`: ascending tie-breaker for equal timestamps.

With equality fields forming the prefix, the suffix supports reading directly in Q1's order. **Optimal order still depends on the full workload**, especially if other queries share the index.

Re-run the exact same `explain`. A **hypothetical** result once the index is used properly:

~~~text
nReturned           = 20
totalKeysExamined   = 23
totalDocsExamined   = 20
plan                = IXSCAN -> FETCH -> LIMIT
executionTimeMillis = 8
~~~

Comparing document examination ratio:

~~~text
Before = 800000 / 20 = 40000
After  =     20 / 20 =     1
~~~

Examined documents dropped dramatically, yet never deduce **API p95 = 8 ms** from one `explain` run.

### 6.3. Seeing `IXSCAN` Alone Is Still Not Enough

Suppose the index is only:

~~~javascript
{ tenantId: 1, status: 1 }
~~~

It locates `READY` orders in a tenant, yet fails to narrow `shopId`, `createdAt`, or satisfy the sort:

~~~text
totalKeysExamined = 100000
totalDocsExamined = 100000
nReturned         = 20
~~~

A plan showing `IXSCAN` while inspecting 100,000 keys/documents is still inadequate. Inspect **index bounds**, residual filters, `FETCH`, and `SORT` stages.

### 6.4. Sorting and Limiting

If the index fails to provide the right order, the query examines many records, sorts them, and only then applies `LIMIT 20`. **A post-sort `LIMIT` does not cap how many records are examined before sorting.**

A compound index fails to satisfy sorting when:

- Prefix fields before the sort are not pinned by equality predicates.
- Sort directions or field orders are incompatible.
- Range or multikey predicates produce a different plan.
- The planner chooses another strategy based on estimated cost.

When comparing before/after, verify whether memory-intensive or spilling sorts disappeared and how many inputs were processed.

### 6.5. Covered Queries

If the projection requests only compatible fields present in the index, MongoDB can return results directly from the index without fetching base documents. `totalDocsExamined` drops to 0 while `totalKeysExamined` stays positive.

Because Q1 also requests `customerId` and `totalVnd`, the query fetches documents unless those two fields are added to the index. Adding them enables covering and saves I/O, yet **increases index size and write amplification**.

Expand the index only after measuring gains on p95, cache pressure, and write cost.

### 6.6. Index Size and Usage

In `mongosh`:

~~~javascript
db.orders.getIndexes();
db.orders.stats().indexSizes;
db.orders.aggregate([{ $indexStats: {} }]);
~~~

`getIndexes()` lists definitions; `indexSizes` reports engine size stats; `$indexStats` tracks usage over the observation window. Never declare a low-usage index redundant if the observation window or workload wasn't representative.

Also measure **insert/update/delete latency**, storage, and cache pressure after creating the index; speeding up a rarely called API may not justify taxing every write.

## 7. Measuring Client-Side Latency With Python/PyMongo

`explain` reveals **what the engine does**; benchmarks measure **how long clients wait to fetch and decode results**.

~~~bash
python -m pip install pymongo
~~~

Example `bench_orders.py`:

~~~python
import os
import time
import statistics
from datetime import datetime, timezone
from pymongo import MongoClient, ASCENDING, DESCENDING

client = MongoClient(os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017"))
collection = client["nosql_lab"]["orders"]

condition = {
    "tenantId": "merchant-a",
    "shopId": "shop-12",
    "status": "READY_TO_SHIP",
    "createdAt": {
        "$gte": datetime(2026, 11, 7, 12, tzinfo=timezone.utc),
        "$lt": datetime(2026, 11, 14, 12, tzinfo=timezone.utc),
    },
}
projection = {
    "_id": 0, "orderId": 1, "createdAt": 1,
    "customerId": 1, "totalVnd": 1,
}


def fetch_page():
    cursor = (
        collection.find(condition, projection)
        .sort([("createdAt", DESCENDING), ("orderId", ASCENDING)])
        .limit(20)
    )
    return list(cursor)  # Force reading the full page, not just creating a cursor.


def nearest_rank(values_sorted, percentile):
    import math
    rank = math.ceil(percentile / 100.0 * len(values_sorted))
    return values_sorted[max(0, rank - 1)]


for _ in range(30):
    fetch_page()  # Warm up: connection, cache, libraries.

durations_ms = []
returned_counts = []
for _ in range(300):
    start = time.perf_counter_ns()
    result = fetch_page()
    durations_ms.append((time.perf_counter_ns() - start) / 1_000_000)
    returned_counts.append(len(result))

ordered = sorted(durations_ms)
print("samples:", len(ordered))
print("returned min/max:", min(returned_counts), max(returned_counts))
print("mean ms:", round(statistics.mean(ordered), 3))
print("p50 ms:", round(nearest_rank(ordered, 50), 3))
print("p95 ms:", round(nearest_rank(ordered, 95), 3))
print("p99 ms:", round(nearest_rank(ordered, 99), 3))
~~~

To compare before/after, run the exact same script on the same data and query, logging environment, index setup, and concurrency. Never run `explain` inside benchmark loops. This snippet **does not seed data** and simulates **one sequential client**, without measuring HTTP API or raw network bytes separately; production decisions require longer runs, concurrent clients, and tracking timeouts under load.

Always use `time.perf_counter_ns()` for **elapsed durations**, rather than subtracting `datetime.now()` timestamps subject to wall-clock adjustments.

## 8. Cassandra/ScyllaDB: Partitions, Rows, and Tombstones

Wide-column stores perform best when queries supply the **partition key** and traverse **clustering order**. There is no universal `totalDocsExamined` counter like MongoDB across every read path.

### 8.1. A Table Keyed by `orderId` Does Not Serve Q1

~~~sql
CREATE TABLE orders_by_id (
    tenant_id text,
    order_id text,
    shop_id text,
    status text,
    created_at timestamp,
    total_vnd bigint,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

Q1 does not know `order_id` upfront. `shop_id` and `status` cannot route via this primary key. Adding `ALLOW FILTERING` does not build an index and can trigger massive scans.

### 8.2. A Query-Aligned Table

~~~sql
CREATE TABLE orders_by_shop_status_day (
    tenant_id text,
    shop_id text,
    status text,
    day_utc date,
    created_at timestamp,
    order_id text,
    customer_id text,
    total_vnd bigint,
    PRIMARY KEY (
        (tenant_id, shop_id, status, day_utc),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id ASC
);
~~~

Query:

~~~sql
SELECT created_at, order_id, customer_id, total_vnd
FROM orders_by_shop_status_day
WHERE tenant_id = 'merchant-a'
  AND shop_id = 'shop-12'
  AND status = 'READY_TO_SHIP'
  AND day_utc = '2026-11-14'
LIMIT 20;
~~~

This targets **one partition** already ordered as needed. Compared to scanning a whole tenant, it fits Q1 well. However, **one daily partition is not the full seven-day window**.

### 8.3. Querying Across Multiple Days

The API must:

1. Compute the UTC calendar dates intersecting the 7-day window.
2. Query the newest day's partition first, or fan out in a controlled manner.
3. At boundary days, filter strictly to `[from, to)`.
4. Merge by `createdAt DESC, orderId ASC`.
5. Stop once 20 valid results are collected or buckets are exhausted.

Seven 24-hour periods can intersect **eight UTC calendar days**. Fast single-partition reads do not guarantee fast overall API latency after multiple round trips.

### 8.4. Observing Cassandra

In `cqlsh`, depending on version:

~~~sql
TRACING ON;

SELECT created_at, order_id
FROM orders_by_shop_status_day
WHERE tenant_id = 'merchant-a'
  AND shop_id = 'shop-12'
  AND status = 'READY_TO_SHIP'
  AND day_utc = '2026-11-14'
LIMIT 20;

TRACING OFF;
~~~

Observe via tracing, driver telemetry, and engine metrics:

| Signal | Question |
| --- | --- |
| Partitions per read | Is fan-out excessive? |
| Live rows read/returned | Are too many live rows scanned? |
| Tombstones scanned | Is it wading through many deletion markers? |
| SSTables per read | How many SSTable files does a read touch? |
| Read latency p95/p99 | Does tail latency sit in coordinator, replica, or driver? |
| Disk I/O / cache / network | Which layer consumes bytes? |
| Compaction/repair | Does background work contend with reads? |

Counter names, aggregation, and granularity **vary between Cassandra and ScyllaDB and across versions**. Without explicit byte counters, never extrapolate physical bytes from returned row counts.

### 8.5. Tombstones Can Make `LIMIT 20` Slow

When an order transitions `READY_TO_SHIP -> SHIPPED`, it may be deleted from the status read table. In Cassandra, deletes create **tombstones**. If orders transition rapidly, a `LIMIT 20` query may scan thousands of tombstones before finding 20 live rows.

Measure tombstones, partition sizes, SSTables, and read latency; tune bucketing, compaction, and data modeling. Never shorten `gc_grace_seconds` recklessly or disable repairs just for speed, as doing so risks resurrecting deleted data across replicas.

### 8.6. Secondary Indexes / SAI Are Not Automatically Equal to Primary-Key Lookups

Supporting versions offer secondary indexes or **Storage-Attached Indexes (SAI)**. Verify:

- Supported fields and operators.
- Selectivity, key skew, and partitions touched.
- Whether rows must be fetched after index matching.
- Whether global ordering for Q1 is preserved or requires sorting/merging.
- Update/build cost and latency under heavy writes.

Never see "the query runs" and assume a secondary index matches reading a pre-sorted single partition.

## 9. DynamoDB: `Count`, `ScannedCount`, `ConsumedCapacity`, and Pagination

DynamoDB exposes counters distinct from MongoDB:

- **`ScannedCount`**: items evaluated before `FilterExpression` within that response page.
- **`Count`**: items returned after filtering within that response page.
- **`ConsumedCapacity`**: capacity units consumed when `ReturnConsumedCapacity` is requested; not raw SSD bytes.
- **`LastEvaluatedKey`**: cursor token indicating more data to fetch via `ExclusiveStartKey`.

### 9.1. Keyed Read Path

Design:

~~~text
PK = TENANT#merchant-a#SHOP#shop-12#READY#2026-11-14
SK = 2026-11-14T09:30:00.000Z#O900
~~~

When only `READY` orders live in this path, querying by `PK` reads matching items directly. `ScanIndexForward=False` scans `SK` descending. **Caution:** reversing the entire composite key `createdAt#orderId` also reverses `orderId` on equal timestamps; it **does not automatically satisfy `orderId ASC`**. Design appropriate encoding/merging or adjust the contract if valid.

### 9.2. `boto3` Example

~~~python
import boto3
from boto3.dynamodb.conditions import Key

table = boto3.resource("dynamodb").Table("OrdersReadModel")
pk = "TENANT#merchant-a#SHOP#shop-12#READY#2026-11-14"

response = table.query(
    KeyConditionExpression=Key("PK").eq(pk),
    ScanIndexForward=False,
    Limit=20,
    ReturnConsumedCapacity="TOTAL",
)

print(response["Count"])
print(response["ScannedCount"])
print(response.get("ConsumedCapacity"))
print("More pages:", "LastEvaluatedKey" in response)
~~~

Running this requires valid AWS credentials, region, and matching key schema. Querying **one daily partition** does not yet solve Q1 across seven days.

### 9.3. Key Conditions Differ From Filter Expressions

If `status` is not in the key, a query might use:

~~~python
from boto3.dynamodb.conditions import Key, Attr

response = table.query(
    KeyConditionExpression=Key("PK").eq(
        "TENANT#merchant-a#SHOP#shop-12#2026-11-14"
    ),
    FilterExpression=Attr("status").eq("READY_TO_SHIP"),
    Limit=20,
    ReturnConsumedCapacity="TOTAL",
)
~~~

`FilterExpression` runs **after reading/evaluating items matching `KeyCondition`**. `Limit=20` caps **items evaluated** in the request per API rules, not items remaining after filtering.

Illustrative example:

~~~text
ScannedCount = 20
Count = 2
LastEvaluatedKey = present
~~~

The application may have to page multiple times to collect 20 `READY` orders, incurring extra RCUs, network traffic, and round trips. Each Query request also hits a per-page data evaluation cap (typically **up to 1 MB** before pagination), so one response never guarantees the entire match set.

### 9.4. Sum Across All Pages

To measure total work **to return 20 valid orders**, track:

~~~text
TotalCount = SUM(Count across pages)
TotalScannedCount = SUM(ScannedCount across pages)
TotalConsumedCapacity = SUM(ConsumedCapacity across pages)
RoundTrips = number of Query requests issued
EndToEndLatency = full read-path duration
~~~

Whenever `LastEvaluatedKey` is present, pass it as `ExclusiveStartKey`. Never compare just the first page of a filtered DynamoDB Query against a complete MongoDB query.

### 9.5. RCUs Are Not Physical Disk Bytes

DynamoDB capacity depends on item size, operation type, and consistency mode. Eventually consistent, strongly consistent, and transactional reads follow distinct capacity accounting; GSIs account separately using projected item size. `FilterExpression` never refunds capacity for items read and discarded.

**Never convert `ConsumedCapacity` into physical SSD bytes**, because DynamoDB does not expose it as a raw physical I/O counter. Measure network bytes for payload size, and use DynamoDB's native capacity units for billing/throttling.

`ProjectionExpression` shrinks returned response payloads, yet **does not automatically lower RCUs** when the engine still reads full base items to evaluate them.

### 9.6. GSIs Locate Items; They Do Not Make Every Query Free

A GSI on `shop/status/time` reduces `ScannedCount` by putting `status` into the key rather than post-filtering. Yet a GSI adds storage/write costs, eventual consistency, and projection sizing. If Q1 is frequent, benchmark **query latency, capacity, and write amplification together**.

## 10. Redis: Command Latency, Key Size, and Element Counts

Core Redis accesses data by key and data structure (String, Hash, Sorted Set, etc.), without a MongoDB-style query planner for arbitrary predicates.

If the application maintains a sorted set:

~~~text
ZADD ready:merchant-a:shop-12 1794623400123 O900
ZADD ready:merchant-a:shop-12 1794623340000 O897
ZRANGE ready:merchant-a:shop-12 0 19 REV WITHSCORES
~~~

reads by score are very cheap, yet:

- The set must be updated whenever orders leave `READY`; otherwise it is fast **and wrong**.
- Redis scores are IEEE 754 doubles; large nanosecond epochs lose unit precision.
- On tied timestamps, Redis lexicographical member ordering does not automatically match arbitrary business tie-breakers.
- Fetching full order details may require follow-up `MGET`, `HGETALL`, or DB calls, adding round trips.

### 10.1. What Should You Measure?

~~~text
SLOWLOG GET 20
INFO commandstats
INFO stats
MEMORY USAGE ready:merchant-a:shop-12
ZCARD ready:merchant-a:shop-12
~~~

| Counter/command | What it tells you | What it does NOT tell you |
| --- | --- | --- |
| `SLOWLOG` | Server execution time exceeding configured threshold | Network RTT or full API latency |
| `INFO commandstats` | Aggregate per-command call counts and CPU time | Elements scanned per individual call |
| `MEMORY USAGE` | Estimated memory footprint of one key | Disk bytes or response payload bytes |
| `ZCARD` | Element count in the sorted set | How many elements remain valid in business state |
| Driver timings | RTT and command/pipeline counts | Whether the index/read model matches the source |

Never run `KEYS order:*` on a large keyspace and `GET` everything as a fake "index." `SCAN` supports incremental background sweeps, yet **is not a selective secondary index** and can yield duplicates or drift while keys mutate.

## 11. Elasticsearch/OpenSearch: Profiles and Shard Cost

Search engines use inverted indexes, doc values, and specialized filter/sort structures. A query returning few hits can still evaluate many candidates or fan out across shards.

DSL example:

~~~json
{
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantId": "merchant-a" } },
        { "term": { "shopId": "shop-12" } },
        { "term": { "status": "READY_TO_SHIP" } },
        {
          "range": {
            "createdAt": {
              "gte": "2026-11-07T12:00:00Z",
              "lt": "2026-11-14T12:00:00Z"
            }
          }
        }
      ]
    }
  },
  "sort": [
    { "createdAt": { "order": "desc" } },
    { "orderId": { "order": "asc" } }
  ],
  "track_total_hits": true
}
~~~

Assume tenant/shop/status/orderId are mapped for **exact matching and sorting** (typically `keyword`), and `createdAt` is `date`.

### 11.1. Which Counters Should You Inspect?

- Query `took` and client/API latency.
- Shards queried, failed shards, and per-shard load.
- `hits.total` under `track_total_hits` semantics.
- Search profiling across operators, collectors, and sorts.
- Cache hits/misses, segment activity, and I/O.
- Response payload bytes and network overhead.
- Indexing lag if the search index mirrors a primary database.

`profile: true` helps break down phases yet **adds overhead**; never use profiled runtimes as your production p95 metric. `hits.total` reports matched results per config, **not total postings/documents inspected**.

### 11.2. Fast Yet Stale Data Is Still Wrong

If O900 transitioned to `SHIPPED` in the source while the search index lags, queries still return O900. Monitor **indexing lag**, authorization policies, and reconciliation alongside query speed.

## 12. Neo4j: DB Hits and Rows in Graph Traversals

Graph queries can start at an indexed node and traverse millions of edges.

~~~cypher
PROFILE
MATCH (shop:Shop {id: 'shop-12'})<-[:BELONGS_TO]-(o:Order)
WHERE o.tenantId = 'merchant-a'
  AND o.status = 'READY_TO_SHIP'
RETURN o.id AS orderId,
       o.createdAt AS createdAt
ORDER BY createdAt DESC, orderId ASC
LIMIT 20;
~~~

`EXPLAIN` shows estimated plans; `PROFILE` executes and reports per-operator stats depending on Neo4j version.

Inspect:

- **`NodeIndexSeek`** vs label scans.
- **`Rows`** flowing through each operator.
- **`DB Hits`** representing storage access units per engine.
- **`Expand`** edge/path counts generated.
- Sort/Top operators, memory, and page cache hits.
- Query latency under concurrent load.

Example:

~~~text
NodeIndexSeek shop-12: 1 node
Expand BELONGS_TO: 1,000,000 relationships
Filter READY: 10,000 orders
Sort + LIMIT: 20 results
~~~

Looking only at `NodeIndexSeek` at the start hides **the cost of expanding 1 million edges**. In variable-length traversals, intermediate rows can represent multiple paths to the same node; check rows/`DB Hits` per operator and `DISTINCT` when counting entities.

## 13. Vector ANN: Measure Candidates and `Recall@k` Alongside Latency

ANN indexes such as HNSW/IVF reduce vector comparisons while returning **approximate** results. You must measure retrieval quality too.

~~~text
Exact top-10: A, B, C, D, E, F, G, H, I, J
ANN top-10:   A, B, C, D, E, F, G, H, X, Y
~~~

\[
\operatorname{Recall@10} = 8/10 = 0.8
\]

`Recall@k` compares ANN against exact kNN under the same metric, dataset, and filters; **it is not the rate of factually right business answers**.

Metrics to combine:

| Metric | What to inspect |
| --- | --- |
| `Recall@k` | Share of exact top-k recovered |
| Search p95/p99 | Latency under realistic load |
| Candidates / graph nodes visited | Search breadth per algorithm if exposed |
| Distance calculations | Scoring comparisons if exposed |
| Index bytes / RAM | HNSW/IVF/PQ footprint |
| I/O / cache | SSD vs RAM accesses |
| Build/update costs | Index build duration and mutation overhead |
| Filter efficiency | Impact of narrow metadata filters |

A super-fast ANN index yielding `Recall@10 = 0.3` on a high-recall workload **fails requirements**. "Visited nodes" also lacks a standardized definition across engines, so never compare raw visit counts across different algorithms blindly.

## 14. Hypothetical Before/After Comparison Table

Illustrative measurement (not an executed benchmark):

| Metric | Baseline | After compound index |
| --- | ---: | ---: |
| Valid results | 20 | 20 |
| Documents examined | 800,000 | 20 |
| Keys examined | 0 | 23 |
| Document examination ratio | 40,000x | 1x |
| Driver p50 | 410 ms | 11 ms |
| Driver p95 | 920 ms | 28 ms |
| API p95 | 1,050 ms | 65 ms |
| Added index footprint | None | Must measure |
| New write cost | None | Must measure |

If measured genuinely under matched conditions, you can conclude **documents examined dropped sharply and p95 latency improved for that workload**. Still verify:

- Cold/mixed caches and other query shapes.
- p99 under concurrency.
- Write throughput and update/delete cost.
- Index size, RAM fit, and rebuild duration.
- Freshness and authorization correctness.

### 14.1. Examined Docs Dropped Yet Latency Barely Budged

Example:

~~~text
docsExamined dropped 1,000x
API p95 dropped only 5%
~~~

Possible causes:

- Latency sits mostly in app code or network, not this query.
- API still runs N+1 reads or heavy serialization.
- Connection pool waits dominate.
- Baseline already ran hot in cache, so cutting scans barely changed wall time.
- Explain/test query did not represent live traffic.

Use **end-to-end tracing and latency breakdown**, rather than blindly adding more indexes.

### 14.2. p50 Improved While p99 Worsened

Possible causes:

- The new index exceeds RAM, causing tail disk I/O.
- Giant tenants exhibit heavy data skew.
- Concurrent index updates contend for resources.
- Background compaction or index builds create spikes.
- Many concurrent requests hammer a hot partition/key.

Never look only at medians; measure p95/p99 **segmented by tenant, query shape, and concurrency**.

## 15. Controlling Confounding Variables

### 15.1. Warm vs Cold Cache

Initial queries pull index/data pages from SSD, while subsequent runs hit cache. Test:

- **Warm steady-state** after warm-up.
- **Mixed working sets** across many tenants/shops.
- **Cold-ish starts** in isolated test environments where feasible.

Never restart production databases or flush production caches just to take a "cold" measurement.

### 15.2. Skewed Data and Zero-Result Queries

Test shops with 100, 10,000, and 1,000,000 orders. Test statuses at 0.1% and 70% selectivity. Test queries returning zero matches: **a good index proves zero matches without scanning an entire tenant**.

### 15.3. Concurrency and Saturation

At concurrency 1, a query might take 10 ms. At hundreds of concurrent clients, p99 spikes from CPU, I/O, connection pools, hot keys, or throttling.

Record on every run:

~~~text
client count / concurrency
offered QPS / completed QPS
p50/p95/p99
errors / timeouts / throttling
CPU / RAM / disk / network
cache hit rate
~~~

Never strip timed-out requests out of latency numbers.

### 15.4. Hold Consistency Level Constant

Reading from an eventually consistent replica can beat strongly consistent reads, yet that **is not purely an index gain**. Compare under matching consistency contracts, and measure **index/read-model lag** for asynchronous views.

### 15.5. Measure Builds Separately From Steady State

Building indexes on large collections consumes CPU, I/O, and time. Measure:

- Build duration and impact on live traffic during build.
- Temporary and steady-state storage footprints.
- Rebuild/restore durations.
- Write latency once the index is active.

Do not fold one-time build time into per-query latency, yet never ignore deployment/operational costs in your decision.

## 16. Picking the Right Metric for Each Query Type

| Query | Goal | Key metrics |
| --- | --- | --- |
| Point lookup by ID | One record | Keys/rows examined, latency |
| Sorted top-20 | 20 ordered records | Keys/docs/rows examined, blocking sort, p95 |
| Exact `COUNT` | Single number | Dataset scanned, latency, pre-aggregation |
| Group by day/shop | Many groups | Input rows, group memory, shard merges |
| Full-text search | Relevance | Candidates, latency, index/search cost |
| Vector ANN top-k | Approximate neighbors | `Recall@k`, candidates, latency, RAM |
| Large export | Full dataset | Throughput bytes/s, cost per batch |

A `COLLSCAN` is not inherently wrong when exporting every record. An `IXSCAN` is not inherently good if it scans nearly the entire index and performs heavy sorting/fetching afterward.

## 17. When to Change Index, Read Model, or Cache?

| Symptom | Candidate change | Re-measure |
| --- | --- | --- |
| Full collection scan despite narrow filters | Compound index | Docs/keys examined, p95, index size |
| Index filters well, yet heavy sort occurs | Adjust key order or query | Blocking sort, p99, memory/spill |
| Fetches huge docs to return a few fields | Projection / covering index | `docsExamined`, network bytes, write cost |
| Query hits too many unaligned partitions | Read table with new key/bucket/shard | Fan-out, rows/tombstones, merge latency |
| DynamoDB filters drop most read items | Key/GSI matching needed predicate | `ScannedCount`/`Count`/RCU and page count |
| Identical hot query repeats constantly | Cache + invalidation | Hit ratio, staleness, API p95 |
| Frequent `COUNT`/`SUM` over millions of rows | Pre-aggregation / summary table | Read latency, write amp, reconciliation |
| Index footprint grows too large | Drop redundant indexes, tune read model | Cache hit, disk/RAM, write latency |
| Ad-hoc multi-dimensional filters/sorts | Search / OLAP store | Query cost, freshness, operations |

Choose based on workload and SLOs. Derived read models must never become independent sources of truth when mirroring primary records; design insert/update/delete synchronization explicitly.

## 18. One Index Does Not Serve Every Query Shape

The index for Q1:

~~~text
(tenantId, shopId, status, createdAt DESC, orderId ASC)
~~~

fits queries pinning all three equality fields. Yet another query:

~~~text
Fetch all statuses for shop-12,
sorted by createdAt DESC
~~~

does not pin `status` ahead of `createdAt`. Thus the index above **does not provide a global `createdAt DESC` order across all statuses**. Verify plans for every query shape.

A useful heuristic for compound indexes considers **equality, sort, range**, yet it **is not an absolute law**. Cardinality, index bounds, sort directions, and shared query reuse all matter.

### 18.1. Filtering After `LIMIT` Violates Q1

If you run:

~~~text
Fetch 20 newest orders for shop
-> app filters status = READY
~~~

only 2 orders may survive even though plenty of `READY` orders exist further down. Cutting examined items by **missing 18 valid results** is not a valid optimization.

### 18.2. Cursors and Tied Timestamps

Two orders can share identical `createdAt`. Paginating solely by `createdAt DESC` risks skipping or duplicating items across pages. Use a tie-breaker like `orderId ASC`, matching cursor predicates, and a snapshot policy when data mutates during pagination.

Access paths must serve **filter + sort + pagination together**, not just the first predicate.

## 19. Experiment Report Template

~~~yaml
experimentId: orders-ready-index-01
queryName: latestReadyOrdersByShop
dataset:
  documents: 10000000
  tenantSize: 800000
  shopSize: 120000
  snapshot: test-snapshot-2026-11-14
query:
  filter: tenantId + shopId + READY_TO_SHIP + createdAtRange
  sort: createdAt DESC, orderId ASC
  limit: 20
  projection: [orderId, createdAt, customerId, totalVnd]
environment:
  databaseVersion: "fill actual version"
  hardware: "fill CPU/RAM/storage"
  concurrency: 20
  cacheState: warm
results:
  before:
    p95Ms: "measure empirically"
    rowsOrDocumentsExamined: "measure per engine"
    keysExamined: "measure if counter exists"
    bytesRead: "record layer and counter name"
  after:
    p95Ms: "measure empirically"
    rowsOrDocumentsExamined: "measure per engine"
    keysExamined: "measure if counter exists"
    bytesRead: "record layer and counter name"
correctness:
  identicalIdsAndOrder: "verified on matching snapshot"
  authorization: "tenant and shop authenticated"
~~~

Strings like `"measure empirically"` are **placeholders**, not collected figures. Where an engine lacks a matching counter, record `N/A` alongside an alternate measurement rather than inventing numbers to compare in mismatched units.

### 19.1. Mandatory Test Cases

| Category | Case | Why needed |
| --- | --- | --- |
| Small data | Shop with 10–100 orders | Avoids unnecessary complex indexes |
| Large data | Shop with millions of orders | Exposes large scans |
| Rare status | `READY` at 0.1% | Evaluates filter selectivity |
| Common status | `READY` at 70% | Evaluates sort/range efficiency |
| Zero results | No matching orders | Tests cost of proving empty sets |
| Concurrency | Burst requests on one shop | Exposes hotspots and tail latency |
| Cold cache | Index/data not in RAM | Tests true storage I/O |
| Mutating data | `READY → SHIPPED` | Tests freshness |
| Pagination | Multiple IDs sharing timestamp | Prevents skips and duplicates |

A sound conclusion specifies **query, dataset, load, counter scope, and limitations**. Never claim "100x faster in all cases" from one test on one tenant.

## 20. Common Interpretation Errors

| Wrong claim | Why it is wrong | Better practice |
| --- | --- | --- |
| "Seeing `IXSCAN` means we're done." | Can still scan 100,000 keys | Inspect key/doc counters and full plan |
| "Returning 20 rows means reading 20 rows." | Pre-`LIMIT` filter/sort can be huge | Measure candidates/rows/partitions |
| "`executionTimeMillis` is API p95." | Explain differs from driver/end-to-end | Measure all three layers |
| "`docsExamined=0` means zero work." | Covered queries still read index entries | Check keys examined, cache, I/O |
| "`ConsumedCapacity` is SSD bytes." | RCUs follow service accounting rules | Never convert blindly to physical I/O |
| "DynamoDB `Limit=20` returns 20 after filtering." | `Limit` caps items before `FilterExpression` | Page properly via `LastEvaluatedKey` |
| "CQL `LIMIT 20` covers 7 days." | Daily tables span multiple partitions | Merge across all day buckets |
| "Tombstones don't matter with small `LIMIT`." | May scan many tombstones before 20 live rows | Monitor tombstones scanned |
| "`NodeIndexSeek` makes graph queries cheap." | `Expand` can traverse millions of edges | Inspect rows/`DB Hits` per operator |
| "Search `hits.total` equals docs examined." | Total hits differ from postings/segments scanned | Check Search Profile and engine metrics |
| "Fast ANN is always good." | May sacrifice recall severely | Measure `Recall@k` |
| "Good p50 is enough." | p99/timeouts can degrade under concurrency | Measure tail latency and errors under load |
| "More fields in an index is always better." | Bloats footprint and write amplification | Tailor to high-priority queries |
| "`documents × size = disk bytes`." | Caching, compression, and page I/O differ | Measure at the actual physical layer |
| "Just scan and filter after `LIMIT`." | Drops valid results and breaks ordering | Enforce the contract in the access path |
| "One run represents production." | Cache, concurrency, and data vary | Benchmark across tenants and loads |
| "Faster is fine even with stale data." | Causes wrong business behavior | Verify correctness and freshness |

## 21. Practice Exercises

### Exercise 1 — Computing Read Amplification

Two plans both return 20 documents:

~~~text
Plan A: docsExamined=400000, keysExamined=0
Plan B: docsExamined=20, keysExamined=30
~~~

Compute the document examination ratio for each plan and the key ratio for Plan B. Explain why you cannot conclude exact **disk bytes** from these counters alone.

### Exercise 2 — Analyzing a Weak `IXSCAN`

MongoDB reports:

~~~text
nReturned=20
totalKeysExamined=180000
totalDocsExamined=170000
winningPlan has IXSCAN, FETCH, SORT
~~~

Propose a compound index for Q1, describe how to verify whether blocking sorting vanished, and list metrics to re-measure. Explain when a standalone `status` index has poor selectivity.

### Exercise 3 — Covering Index

An index contains `tenantId, shopId, status, createdAt, orderId`. The query also returns `customerId` and `totalVnd`.

- Why must it still fetch base documents?
- Which read cost drops if those two fields are added?
- Which write and cache costs rise?
- For a rarely called query, should you widen the index?

### Exercise 4 — Filtered DynamoDB Query

A Query returns:

~~~text
ScannedCount=40
Count=3
LastEvaluatedKey=present
ConsumedCapacity=10 (illustrative capacity units)
~~~

The API needs 20 results. Describe pagination, aggregating counters across requests, evaluating RCUs, and choosing a new key/GSI to cut filtered-out items.

### Exercise 5 — Cassandra and Tombstones

A `READY_TO_SHIP` table returns 20 live rows while tracing shows heavy tombstone scans. Explain why `READY → SHIPPED` generates deletes, how it impacts `LIMIT`, which metrics to watch, and why tuning tombstone safety/repairs recklessly is dangerous.

### Exercise 6 — Physical vs Logical Bytes

A team observes `docsExamined` drop from 100,000 to 20 with 1 KiB average document size, and claims "SSD reads dropped from 100 MiB to 20 KiB."

Explain why this claim lacks evidence: how do indexes, compression, page cache, disk reads, and network payloads complicate it? Propose better telemetry.

### Exercise 7 — Large Tenants and Skew

~~~text
Tenant A: 1,000 orders
Tenant B: 5,000,000 orders
Tenant C: 20,000 orders
~~~

Design a benchmark covering all three tenants, rare vs common statuses, narrow vs wide time windows, cold vs warm caches, and concurrency. Explain why testing only on Tenant A misleads.

### Exercise 8 — Sorting and Pagination

100 orders share identical `createdAt`. If the API sorts and paginates solely by timestamp, what happens? Propose tie-breakers, cursors, and rules for concurrent inserts/deletes between pages.

### Exercise 9 — `SUM` / `COUNT` Queries

A dashboard computes 90-day `SUM` and `COUNT` over tens of millions of orders. Compare:

- Direct query scan.
- Compound index.
- Materialized summary by shop/day.

For each option, discuss read latency, rows examined, write cost, freshness, and reconciliation. Why does an index not automatically turn `SUM` into an O(1) query?

### Exercise 10 — Designing a Rollout Experiment

Design an experiment for Q1 comparing baseline vs a new index: measure p50/p95/p99, errors, QPS, keys/rows examined, layered bytes, index footprint, write latency, and freshness. Propose acceptance thresholds and rules for reporting strictly what was observed.

## 22. Decision Workflow

~~~mermaid
flowchart TD
    A["Slow or high-capacity query"] --> B["Lock exact query contract"]
    B --> C["Measure latency + examined + bytes + errors"]
    C --> D{"Where is the bottleneck?"}
    D -->|Scan/filter/sort| E["Test index matching predicates/order"]
    D -->|Partition fan-out| F["Test new read model/bucketing"]
    D -->|Network/app/N+1| G["Optimize API, batching, payload"]
    D -->|Large aggregation| H["Test pre-aggregation/OLAP"]
    E --> I["Re-measure and verify correctness"]
    F --> I
    G --> I
    H --> I
    I --> J{"Meets SLA + accurate + acceptable cost?"}
    J -->|Yes| K["Controlled rollout"]
    J -->|No| L["Analyze bottleneck and iterate"]
    L --> C
~~~

Remember six principles:

1. **Correct query first:** preserve filters, sort, pagination, projection, consistency, and authorization.
2. **Measure the right scope:** database time differs from API time; rows/keys examined differ from SSD bytes; returning 20 does not mean reading 20.
3. **Inspect the full plan:** index scans, fetches, post-filters, sorts, partition fan-out, and merges all cost resources.
4. **Fair before/after comparison:** identical data, query, load config, and documented cache state.
5. **Never ignore write costs:** index size, builds, RAM, compaction, and update/delete latency belong in the decision.
6. **Conclude only from measurements:** an index is good when it returns accurate data, cuts work done, and meets SLOs within budget.

## Conclusion

**Verifying an index is never asking "does it use an index?", but "how much work does the index eliminate to return accurate results at target latency and acceptable cost?"** Across NoSQL engines, metrics vary by architecture:

- **MongoDB:** `totalKeysExamined`, `totalDocsExamined`, query plans, and driver/API latency.
- **Cassandra/ScyllaDB:** partitions, rows, tombstones, SSTables, tracing, and tail latency.
- **DynamoDB:** `ScannedCount`, `Count`, `ConsumedCapacity`, page counts, and round trips.
- **Redis:** command latency, key memory/size, command counts, and correctness of pre-maintained structures.
- **Elasticsearch/OpenSearch:** shard/query profiles, hits, caches, indexing lag, and latency.
- **Neo4j:** per-operator `Rows`/`DB Hits`, traversal expansion, and sorts.
- **ANN:** candidates, RAM/I/O, latency **paired with `Recall@k`**.

A trustworthy evaluation has **three layers**: **result correctness**, **examined data/key volume**, and **latency/cost under realistic load**. If examined counts drop while API p95 barely moves, hunt for bottlenecks in other layers. If the API gets faster while returning stale or incomplete data, the index fails correctness. If reads speed up while writes and RAM blow past budgets, the design still needs refinement.

By measuring all three layers, engineering teams distinguish **genuinely valuable indexes** from ones that merely shift costs elsewhere—and know when to redesign access paths or data models rather than piling on more indexes.
