# Cardinality, Value Distribution, and Filtering Efficiency

## 1. Why Is the Same Index Very Fast Sometimes and Nearly Useless Other Times?

Suppose an e-commerce application stores 10 million orders in a NoSQL database. Two query requests:

**Query A:** Find the order with `orderId = O1001`.

**Query B:** Find all orders with `status = PAID`.

If `orderId` is a unique identifier, Query A typically locates a single record. Yet if 75% of orders have `status = PAID`, Query B may have to process 7.5 million records even with an index on `status`.

Thus, **having an index** is not enough. The efficiency of an access path also depends on:

- **Cardinality (number of distinct values):** How many distinct values does a field have?
- **Value distribution:** Do values appear uniformly, or do a few values dominate?
- **Predicate selectivity:** What fraction of records does a predicate retain?
- **Access pattern:** Which keys are used for filtering, sorting, limiting, and pagination?
- **NoSQL architecture:** Which fields serve as partition keys, sort/clustering keys, or secondary indexes, and at which layer are filters applied?

This lesson covers **cardinality, value distribution, and filtering efficiency** in the **Indexes and Access Paths** chapter of the **NoSQL Databases** module.

**Goal:** Estimate selectivity from data, recognize skewed distributions and field correlations, design read paths in MongoDB/DynamoDB/Cassandra/search engines, interpret execution metrics, and explain when to add or avoid an index.

## 2. Three Quantities That Must Never Be Confused

### 2.1. Record Count N

Suppose an `Orders` collection has:

\[
N = 10{,}000{,}000\ \text{orders}.
\]

`N` is the number of records considered within the **analysis scope**. That scope may be an entire collection, one tenant, one partition, or a time window.

For instance, if tenant `T17` has 200,000 orders in November, then for a query pinning tenant and month, the candidate scope is vastly smaller than 10 million system-wide records.

### 2.2. Distinct Cardinality D (NDV)

NDV = *number of distinct values*, the count of different values of a field within the scope considered.

Example:

| Field | Estimated distinct values | Notes |
|---|---:|---|
| orderId | 10,000,000 | Nearly unique under identity constraint |
| status | 4 | Few distinct values |
| country | 50 | Number of countries in sample data |
| customerId | 700,000 | Many customers place more than one order |
| tenantId | 5,000 | Set of organizational customers |

**High cardinality** usually means an equality predicate on one value can narrow results well. Yet that is only a hint until distribution is known.

In particular, **NDV is not the number of rows returned**, nor does it guarantee uniqueness. A field can have many distinct values while one hyper-popular value still filters poorly.

### 2.3. Predicate Selectivity p

In this lesson, we define:

\[
p = \frac{\text{records matching the condition}}{\text{records in the scope considered}}.
\]

When `p` is small, the filter eliminates most records and is called **highly selective** in practical terms.

Examples:

- `p = 0.0001` (0.01% match): very selective filter.
- `p = 0.02` (2% match): moderately selective filter.
- `p = 0.75` (75% match): low-selectivity filter.

Some texts use *selectivity* for the inverse ratio or for `NDV / N`; when reading product docs, always verify the definition. Here, **p is always the fraction of records surviving the filter**.

Given `N` and `p`:

\[
\text{ExpectedMatches} \approx N \times p.
\]

With `N = 10 million` and `p = 0.1%`:

\[
10{,}000{,}000 \times 0.001 = 10{,}000\ \text{records}.
\]

That is still 10,000 records, not 1 record, even though 0.1% sounds tiny.

## 3. High Cardinality Does Not Guarantee High Selectivity for Every Value

### 3.1. Estimating Under Uniform Distribution

If `D` values appear **roughly equally often**, an equality predicate on one value has:

\[
p \approx \frac{1}{D},\qquad
\text{ExpectedMatches} \approx \frac{N}{D}.
\]

For example, 10 million orders across 100,000 `customerId` values: **if customers place equal numbers of orders**, each averages 100 orders.

However, the **uniformity assumption** rarely holds in practice.

### 3.2. Skewed Distribution

Suppose `status` across 10 million orders is distributed as:

| status | Orders | Share |
|---|---:|---:|
| PAID | 7,500,000 | 75% |
| PENDING | 1,800,000 | 18% |
| SHIPPED | 600,000 | 6% |
| FRAUD_REVIEW | 100,000 | 1% |
| **Total** | **10,000,000** | **100%** |

`status` has `NDV = 4`. Yet the conditions:

~~~text
status = PAID         -> retains 75% of data.
status = FRAUD_REVIEW -> retains 1% of data.
~~~

**On the exact same field and index, two values differ in selectivity by 75x.**

Therefore, stating "low-cardinality fields should never be indexed" is overly simplistic. A rare value in a low-cardinality field can still be highly selective.

### 3.3. High-Cardinality Fields Can Still Have Heavy Hitters

Suppose `tenantId` has 5,000 distinct values, yet one giant tenant accounts for 40% of all orders. Querying the giant tenant touches millions of records, while querying a small tenant returns a few hundred.

~~~text
tenantId has 5,000 values, yet:

T_BIG -> 4,000,000 orders
T17   -> 200,000 orders
T88   -> 80 orders
...
~~~

Dividing uniformly from NDV (`10 million / 5,000 = 2,000 orders/tenant`) misestimates `T_BIG` enormously.

**Design consequence:** In partitioned NoSQL systems, heavy hitters also cause **hot partitions**, not merely low index selectivity.

### 3.4. Long Tails and Zipf-Like Distributions

Many real-world datasets exhibit a **long tail**:

- A few articles get millions of views; most articles get only a handful.
- A few products sell massively; most products sell rarely.
- A few tenants carry huge volume; most tenants are small.
- A few tags appear very frequently; many tags are very rare.

Visualization:

~~~text
Occurrence count
^
|█
|██
|███
|████
|█████...
+------------------------> Values ordered by popularity
  a few huge values        long tail of rare values
~~~

Under this distribution, NDV-based averages mask the huge gap between popular and rare values.

## 4. Analysis Scope Determines What Selectivity Means

### 4.1. System-Wide vs Within One Tenant

Suppose `status = PENDING` is 18% system-wide. Yet tenant `T17` just imported orders and 90% of `T17`'s orders are `PENDING`.

When querying:

~~~text
tenantId = T17 AND status = PENDING
~~~

you must evaluate:

\[
P(\text{PENDING}\mid \text{tenantId=T17})
\]

rather than using the global `PENDING` ratio.

If tenant `T17` has 200,000 orders and 90% are `PENDING`, expected matches are:

\[
200{,}000 \times 0.9 = 180{,}000\ \text{orders}.
\]

That is a huge match set despite having two equality predicates.

### 4.2. Partition-Level Selectivity

In DynamoDB/Cassandra, a query can locate **a single partition** via the primary key. Operationally meaningful selectivity is then **the filtering ratio inside the partition read**, not just across the entire table.

~~~text
Full table has 10 million orders.
Partition tenant T17 has 200,000 orders.
Filter status=PENDING retains 180,000 orders.
~~~

Scanning 10 million orders was avoided, yet inside partition `T17` a huge set still remains. That is why partition keys and clustering/sort keys matter more than arbitrary predicates.

### 4.3. Distribution Over Time

Selectivity shifts by hour, day, and month:

- On normal days, only 2% of orders are `PENDING`.
- Right after a flash sale, 60% of recent orders are `PENDING`.
- Orders older than a year may be almost entirely `PAID` or `CLOSED`.

Relying only on all-time historical stats can misjudge filters over **hot recent data**. Inspect distributions across the time windows APIs actually query.

## 5. Correlation Between Filter Predicates

### 5.1. Never Multiply Ratios Blindly

Suppose in the dataset:

\[
P(\text{country=VN}) = 40\%.
\]

\[
P(\text{city=HCM}) = 10\%.
\]

If you **assume independence**, you estimate:

\[
P(\text{country=VN AND city=HCM})
\approx 0.4 \times 0.1 = 4\%.
\]

Yet if every record with `city=HCM` also has `country=VN`, the true intersection is **10%**.

That is a 2.5x error even though each individual percentage was accurate.

### 5.2. Mutually Determining Conditions

Commonly correlated field pairs:

- `country` and `city`.
- `tenantId` and `region`.
- `productCategory` and `brand`.
- `orderStatus` and `paidAt`.
- `accountType` and `permissions`.
- `eventType` and payload fields.

If `country` is determined by `city`, adding `country` to predicates can help partitioning or authorization, yet **does not reduce the match count any further**.

### 5.3. Negative Correlation and Mutually Exclusive Predicates

Suppose `orderStatus = PENDING` always implies `paidAt` does not exist. The condition:

~~~text
status = PENDING AND paidAt exists
~~~

returns **0 records**, even though multiplying independent probabilities predicts many matches.

Analyzing combined predicates requires understanding business invariants, not just single-field statistics.

### 5.4. Computing p Over the Real Candidate Set

For predicates `A` and `B`:

\[
P(A\cap B) = P(A)\times P(B\mid A).
\]

If a partition already pins `tenantId`, measure the fraction of `PENDING` orders **within that tenant**. That conditional probability directly governs downstream filtering cost.

## 6. Filtering Has Three Very Different Cost Profiles

### 6.1. Filtering by Access Key

For example, looking up `orderId` by primary key:

~~~text
GetByKey(orderId=O1001)
~~~

The system routes directly to the item/partition or a tiny range. This access path generally has predictable cost when keys and topology are well designed.

### 6.2. Filtering by Secondary Index

For example, a B-tree/multikey/inverted index locating document IDs from a field value:

~~~text
Index(status) -> set of documents with status=PENDING
              -> fetch documents or return from index.
~~~

Costs typically include:

- Traversing the index structure.
- Scanning matching index entries.
- Fetching base documents if the index lacks required fields.
- Evaluating remaining predicates.
- Sorting and paginating if order is not provided by the index.

Thus, an index on an ultra-common value can trigger far more work than expected.

### 6.3. Post-Read Filtering

Some systems such as DynamoDB separate **KeyConditionExpression** and **FilterExpression**. When a filter runs **after items have already been read**, it shrinks the returned payload yet **does not proportionally reduce the number of items read and evaluated**.

Similarly in Cassandra, predicates outside the key/index path can force the system to read and scan substantial data before discarding non-matches.

This distinction is critical:

> **A filter that is highly selective on output is not necessarily efficient on the read path if the engine applies it only after reading a large dataset.**

## 7. Cost Example: Fewer Results Does Not Mean Fewer Records Read

Suppose tenant `T17` has 200,000 orders, and only 200 are in `FRAUD_REVIEW`.

The filter yields:

\[
p = \frac{200}{200{,}000}=0.001=0.1\%.
\]

Compare two read paths:

**A. Query the entire tenant partition then filter by status:**

~~~text
Candidate items read: 200,000
Items returned:       200
Filter ratio:         0.1%
~~~

**B. Index/read model keyed by `(tenantId, status)`:**

~~~text
Candidate items accessed: ~200
Items returned:           ~200
~~~

Option B can save tremendous read work depending on the engine, index coverage, paging, and query shape.

You cannot conclude from **a small result ratio** alone that Query A is optimal. Measure **how much data is read before filtering**.

## 8. Should You Index Low-Cardinality Fields?

### 8.1. Very Common Values

If `status=PAID` covers 75% of a collection, a standalone index on `status` offers little help for:

~~~text
Find all PAID orders.
~~~

When returning a massive share of records, traversing the index and fetching documents incurs substantial overhead. In engines with cost-based optimizers, a sequential scan or another access path can outperform it. In many NoSQL stores, online APIs should not scan/return all such records in one request anyway.

### 8.2. Rare Values

If `status=FRAUD_REVIEW` is only 1%, the exact same index on `status` narrows candidates substantially.

Yet 1% of 10 million is still 100,000 orders. If the API only needs the 20 newest orders, add **time ordering and limits** rather than reading 100,000 and sorting in the application.

### 8.3. Selective Combined Indexes

Real query:

~~~text
tenantId = T17
status = FRAUD_REVIEW
createdAt >= start of month
ORDER BY createdAt DESC
LIMIT 20
~~~

A compound index or read model on **tenant + status + time** fits far better than an index on `status` alone.

**Conclusion:** Never decide solely from "high or low D"; look at match ratios for the queried values, sorting, limits, skew, and supported engine access paths.

## 9. Compound Indexes: Field Order Matters

### 9.1. Index Prefixes

A compound index:

~~~text
(tenantId, status, createdAt DESC)
~~~

puts `tenantId` before `status` and then time. It fits queries pinning tenant and status and reading orders chronologically.

In engines with ordered B-tree indexes, the **leftmost prefix** bounds ranges efficiently. Never assume `(tenantId, status, createdAt)` automatically serves queries filtering only `createdAt` or only `status`.

### 9.2. Equality, Sort, and Range

A common guideline in MongoDB compound index design considers:

- **Equality** predicates.
- **Sort** fields.
- **Range** predicates.

Actual optimal order depends on the query. Example:

~~~text
Filter:
  tenantId = T17
  status = PENDING
  createdAt >= 2026-11-01

Sort:
  createdAt DESC
  _id DESC

Limit: 20
~~~

Candidate index:

~~~text
(tenantId ASC, status ASC, createdAt DESC, _id DESC)
~~~

Equality predicates fix the prefix; records in that slice are already ordered by `createdAt` then `_id`.

### 9.3. Equality Order Is Sometimes Flexible, Not Always

If queries always filter both `tenantId` and `status` by equality, either order of those two leading fields may perform similarly. Yet if **other queries filter only `tenantId`**, putting `tenantId` before `status` increases prefix reuse.

Design indexes for **the workload as a whole**, not a single query in isolation.

### 9.4. Range Before or After Sort?

When a query has two range fields, or a range on one field and a sort on another, filtering and sorting compete:

~~~text
price BETWEEN 100 AND 200
ORDER BY createdAt DESC
LIMIT 20
~~~

Putting `price` first narrows candidates early but requires sorting. Putting `createdAt` first avoids sorting yet may scan many entries outside the price interval before collecting 20 matches.

No single fixed order wins across every distribution and `LIMIT`. Measure **keys/documents examined and sort stages** on real distributions.

## 10. MongoDB: Indexes and Selectivity in a Collection

### 10.1. Sample Data

An `Orders` document:

~~~javascript
{
  _id: "O1001",
  tenantId: "T17",
  customerId: "C001",
  status: "PENDING",
  createdAt: ISODate("2026-11-14T09:00:00Z"),
  totalMinor: 1590000,
  country: "VN"
}
~~~

Query:

~~~javascript
db.orders.find(
  {
    tenantId: "T17",
    status: "PENDING",
    createdAt: {
      $gte: ISODate("2026-11-01T00:00:00Z")
    }
  },
  {
    _id: 1,
    createdAt: 1,
    status: 1,
    totalMinor: 1
  }
).sort({ createdAt: -1, _id: -1 }).limit(20);
~~~

### 10.2. Query-Aligned Compound Index

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
});
~~~

This index uses the `tenantId/status` prefix to locate matching records and supports sorting by `createdAt` and `_id` within those equality conditions.

However, if the application also has an endpoint querying solely by `customerId`, this `tenant/status/time` index does not solve it. Another index or customer-keyed read model may be needed.

### 10.3. Measuring With `explain`

~~~javascript
db.orders.find({
  tenantId: "T17",
  status: "PENDING"
}).sort({
  createdAt: -1,
  _id: -1
}).limit(20).explain("executionStats");
~~~

Key fields to inspect:

| Field | Question to answer |
|---|---|
| `winningPlan` | Which access path did the engine choose? |
| `IXSCAN` / `COLLSCAN` | Did it use an index or scan the collection? |
| `totalKeysExamined` | How many index entries were inspected? |
| `totalDocsExamined` | How many documents were read? |
| `nReturned` | How many results were returned? |
| `SORT` stage | Was an external/in-memory sort required beyond the index? |
| `executionTimeMillis` | Observed runtime under current test conditions |

**A single `explain` is not a universal performance verdict.** Timing depends on caches, load, sample data, engine version, and test conditions. Use `explain` to inspect the access path, then measure p95/p99 under realistic workloads.

### 10.4. Examined/Returned Ratio

If a query returns 20 documents after reading 500,000 documents:

\[
\frac{500{,}000}{20}=25{,}000
\]

that averages **25,000 documents examined per returned result** in that run—a clear signal to revisit the index and query shape.

Conversely, if `totalDocsExamined` is low while `totalKeysExamined` is huge, the query is still scanning a broad index range before locating matches.

### 10.5. Covered Queries

If the index holds all fields needed for filtering and output, certain queries can run purely from the index without loading base documents per engine rules—a **covered query**.

Yet stuffing every returned field into compound indexes inflates index size, slows writes, and consumes RAM and disk. Balance:

- Query frequency.
- Documents returned.
- Extra index bytes added.
- Update frequency on projected fields.
- Reuse across other queries.

Do not try to "cover every query" with massively wide indexes.

## 11. MongoDB: Partial Indexes, Sparse Indexes, and Rare Values

### 11.1. Partial Index for a Frequently Queried Subset

Suppose an operations UI queries only **PENDING orders**, while `PAID` dominates the collection and is rarely queried on that screen.

~~~javascript
db.orders.createIndex(
  {
    tenantId: 1,
    createdAt: -1,
    _id: -1
  },
  {
    partialFilterExpression: {
      status: "PENDING"
    }
  }
);
~~~

The index holds only documents matching the partial filter. For queries specifying `status=PENDING` in a way the planner can prove is covered by the filter, the index is much smaller than a full-collection index.

However, queries omitting `status=PENDING` cannot use this partial index to return complete results, because non-matching documents **are absent from the index**.

### 11.2. Partial Indexes vs Sparse Indexes

A **sparse index** indexes only documents containing the indexed field under MongoDB rules, whereas a **partial index** uses a richer filter expression to select indexed documents.

For `null`/missing values, query operators and indexes follow specific semantics. Never treat **missing field, `null` field, and empty-string field** as identical.

### 11.3. Why Rare Values Are Worth Considering

If 1% of orders are flagged for fraud review while 99% never enter that state, a partial index tailored to that read path saves huge index space compared to indexing millions of irrelevant orders.

In return, whenever `status` enters or leaves `FRAUD_REVIEW`, the engine updates index membership. Measure write overhead against real query shapes.

## 12. MongoDB: Arrays, Multikey Indexes, and Same-Element Predicates

### 12.1. Array Fields Have Different Distributions From Scalars

A product:

~~~json
{
  "_id": "P101",
  "tags": ["nosql", "backend", "database"]
}
~~~

One document can match **multiple tag values**, so total tag occurrences exceed document count. When analyzing NDV and selectivity, distinguish:

- Distinct tags across the dataset.
- Products containing each tag.
- Total tag occurrences across array elements.
- Average array length per product.

If `tags` averages 20 elements/document, a multikey index generates proportionally many entries, raising storage and update costs.

### 12.2. Creating a Multikey Index

~~~javascript
db.products.createIndex({ tags: 1 });
~~~

Query:

~~~javascript
db.products.find({ tags: "nosql" });
~~~

The index locates documents containing `"nosql"`, with effectiveness depending on how rare or common the tag is and how many matches exist.

### 12.3. Predicates Must Match the Same Element

Consider:

~~~json
{
  "variants": [
    {"color": "red", "size": "M"},
    {"color": "blue", "size": "L"}
  ]
}
~~~

A query wants a variant that is **both red and size L in the same variant**. Two separate dot-path predicates can match across **two different elements**.

In MongoDB, use:

~~~javascript
db.products.find({
  variants: {
    $elemMatch: {
      color: "red",
      size: "L"
    }
  }
});
~~~

The example document does not match, because no single element is both `red` and `L`.

**Filtering speed is meaningless if filter semantics are wrong.** Index design and `explain` analysis must begin from semantically correct queries.

### 12.4. Compound Multikey Limits

MongoDB restricts compound multikey indexes involving multiple array fields. Never assume arbitrary combinations of array fields can be placed into a single compound index cheaply. Verify against real data types and engine limits.

## 13. DynamoDB: Partition Keys, Sort Keys, and `FilterExpression`

### 13.1. Key-Based Access Paths Are Central

DynamoDB optimizes access via primary keys, consisting of a partition key and optional sort key. In `Query`, **KeyConditionExpression** fixes the partition key by equality and optionally bounds the sort key with supported operators.

Example table:

~~~text
PK                    SK
-----------------------------------------------
TENANT#T17            ORDER#2026-11-14T09:00:00Z#O1001
TENANT#T17            ORDER#2026-11-14T08:50:00Z#O1002
TENANT#T88            ORDER#2026-11-14T08:00:00Z#O2001
~~~

Querying tenant `T17` reads only items under that partition key rather than scanning the entire table.

### 13.2. `FilterExpression` Runs After Key Access

AWS SDK for JavaScript v3 example with DocumentClient:

~~~javascript
import { DynamoDBClient } from "@aws-sdk/client-dynamodb";
import {
  DynamoDBDocumentClient,
  QueryCommand
} from "@aws-sdk/lib-dynamodb";

const client = DynamoDBDocumentClient.from(
  new DynamoDBClient({ region: "ap-southeast-1" })
);

const result = await client.send(new QueryCommand({
  TableName: "Orders",
  KeyConditionExpression: "PK = :pk AND begins_with(SK, :prefix)",
  FilterExpression: "#s = :status",
  ExpressionAttributeNames: {
    "#s": "status"
  },
  ExpressionAttributeValues: {
    ":pk": "TENANT#T17",
    ":prefix": "ORDER#",
    ":status": "FRAUD_REVIEW"
  },
  Limit: 100
}));
~~~

**Key point:** `Limit` and Query page limits apply to **items evaluated before `FilterExpression`**, not a guarantee of returning 100 matching-status results. `FilterExpression` strips non-matching items from the response after reading by key; read consumption does not shrink just because few items are returned.

If the first 100 items contain zero `FRAUD_REVIEW` orders, the response can have an empty `Items` array **while still returning `LastEvaluatedKey`** to continue paging.

### 13.3. Why Can a Selective Filter Still Be Expensive?

Suppose:

~~~text
Partition TENANT#T17:
  200,000 Orders
  200 Fraud reviews (0.1%)
~~~

To collect 20 chronological `FRAUD_REVIEW` orders, a `Query` using only the tenant PK plus a status filter may read huge numbers of candidate items. That is a **highly selective predicate on a poorly matched access path**.

### 13.4. Moving Status Into the Key Path

A GSI can be designed as:

~~~text
GSI1PK = TENANT#T17#STATUS#FRAUD_REVIEW
GSI1SK = 2026-11-14T09:00:00Z#O1001
~~~

Querying `GSI1` by `GSI1PK` directly targets items for that tenant and status in `GSI1SK` chronological order.

~~~javascript
const result = await client.send(new QueryCommand({
  TableName: "Orders",
  IndexName: "GSI1",
  KeyConditionExpression: "GSI1PK = :pk",
  ExpressionAttributeValues: {
    ":pk": "TENANT#T17#STATUS#FRAUD_REVIEW"
  },
  ScanIndexForward: false,
  Limit: 20
}));
~~~

**Guarantee scope:** DynamoDB GSIs are updated asynchronously and support only eventually consistent reads. A GSI fits a read model when update lag is acceptable; when transactional or authorization decisions require the latest state, read from the authoritative source.

### 13.5. GSIs Increase Write and Storage Costs

Suppose an `Orders` item changes status from `PENDING` to `PAID`. If status sits in the GSI partition key, the GSI entry moves from the `PENDING` partition to the `PAID` partition—incurring write amplification and index capacity usage.

When status transitions rapidly, weigh GSI maintenance cost against the benefit of selective Query paths.

### 13.6. Skew Causes Hot Partitions

`GSI1PK = TENANT#T_BIG#STATUS#PENDING` can accumulate massive volume if `T_BIG` creates millions of `PENDING` orders. Low-cardinality keys or skewed key combinations raise hot-key risk.

Adding day buckets or shards helps distribute load, at the cost of reading and merging multiple partitions when spanning days or shards. No design gives free distributed writes and single-partition reads simultaneously.

### 13.7. `Count` / `ScannedCount` and Paging

Query responses report:

- `Count`: items returned on that page after filtering.
- `ScannedCount`: items evaluated before `FilterExpression` in that page.
- `LastEvaluatedKey`: starting token for the next Query when more data remains.

When `Count` is tiny relative to `ScannedCount`, revisit key design or the query model. Note that `ScannedCount` is not a direct measure of all internal I/O bytes; account for item sizes, capacity units, GSI projections, and workload patterns too.

## 14. Cassandra/ScyllaDB: Partition Keys and Clustering Matter More Than Ad-Hoc Filters

### 14.1. Primary Model by Tenant and Day

~~~sql
CREATE TABLE orders_by_tenant_day (
    tenant_id text,
    order_day date,
    created_at timestamp,
    order_id text,
    status text,
    total_minor bigint,
    PRIMARY KEY (
        (tenant_id, order_day),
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
SELECT order_id, status, created_at
FROM orders_by_tenant_day
WHERE tenant_id = 'T17'
  AND order_day = '2026-11-14'
LIMIT 20;
~~~

This read path leverages the partition key and clustering order. "20 newest orders for the day" executes without scanning other tenants.

### 14.2. Filtering on `status` When Not Part of the Key

If you want:

~~~text
tenant = T17
day = 2026-11-14
status = FRAUD_REVIEW
ORDER BY createdAt DESC
LIMIT 20
~~~

`status` here **is not in the primary key**. Do not assume Cassandra filters/locates it as effortlessly as an SQL optimizer with full indexes. Such queries may require `ALLOW FILTERING` or specific secondary indexing features, and `ALLOW FILTERING` can scan huge amounts of data only to discard most of it.

### 14.3. Secondary Query Table

If the status endpoint is a frequent read path:

~~~sql
CREATE TABLE orders_by_tenant_status_day (
    tenant_id text,
    status text,
    order_day date,
    created_at timestamp,
    order_id text,
    total_minor bigint,
    PRIMARY KEY (
        (tenant_id, status, order_day),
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
SELECT order_id, created_at, total_minor
FROM orders_by_tenant_status_day
WHERE tenant_id = 'T17'
  AND status = 'FRAUD_REVIEW'
  AND order_day = '2026-11-14'
LIMIT 20;
~~~

This query supplies the full partition key, avoiding scanning all daily orders just to filter `status`.

### 14.4. Trade-Offs of Table Denormalization

When an order changes `status`:

- The primary table updates the source status.
- The status table must delete the old-status entry and insert the new-status entry because `status` sits in the primary key.
- Two independent writes across partitions are not automatically one cross-partition ACID transaction.
- Synchronization, retries, idempotency, and repair jobs are needed under an eventually consistent read-model contract.

That is the price of an efficient read path.

### 14.5. Secondary Indexes and SAI

Some Cassandra versions/distributions support **Storage-Attached Indexes (SAI)** or other secondary index mechanisms to assist non-primary-key predicates.

Always verify:

- Does your deployed system and version support it?
- Which predicate combinations are supported?
- Does it satisfy required sorting and `LIMIT`?
- Do partition sizes, skew, and cardinality fit?
- What is the actual read plan and fan-out cost?

Never assume "having a secondary index" makes arbitrary filters as fast as a partition-key lookup.

### 14.6. Low Cardinality Can Create Hot Partitions

If a partition key is solely `status`, all `PAID` orders funnel into a tiny keyset. Under millions of writes, that creates hot partitions and scaling limits.

In wide-column stores, partition keys need **enough cardinality and load distribution**, while keeping co-queried data together. Combining `tenant + time bucket` spreads load, while multi-period queries must read multiple partitions.

## 15. Search Engines: Inverted Indexes and Efficient Filtering

### 15.1. Mapping Values to Document Lists

Search engines such as Elasticsearch/OpenSearch use inverted indexes:

~~~text
status=PAID         -> doc1, doc2, doc3, ... very many
status=FRAUD_REVIEW -> doc105, doc900, ... far fewer
country=VN          -> many docs
~~~

Filters intersect ID lists/bitsets/postings to narrow candidates without loading every full source document in an application loop.

Still, popular values have huge posting lists, and predicates interact with ranges, sorting, aggregations, sharding, caching, and data skew.

### 15.2. Term Queries on Keyword Fields

Illustrative query:

~~~json
{
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        {"term": {"tenantId": "T17"}},
        {"term": {"status": "FRAUD_REVIEW"}},
        {
          "range": {
            "createdAt": {
              "gte": "2026-11-01T00:00:00Z"
            }
          }
        }
      ]
    }
  },
  "sort": [
    {"createdAt": {"order": "desc"}},
    {"orderId": {"order": "desc"}}
  ]
}
~~~

This assumes `tenantId`, `status`, and `orderId` are mapped appropriately for exact matching and sorting, and `createdAt` is a `date`. On analyzed `text` fields, `term` queries often fail to match as intended. Always distinguish **full-text search** from **exact keyword/ID filtering**.

### 15.3. Filter Context and Caching

In search engines supporting `bool.filter` context, filter clauses skip per-document relevance scoring used by full-text queries. Filters or intermediate bitsets may be cached by engine internals, though **never assume every filter is always cached**.

If 90% of documents match a filter, the engine still processes a huge candidate set, especially when computing cluster-wide aggregations or sorting across shards.

### 15.4. Nested Fields and Filtering Accuracy

Suppose a document contains:

~~~json
{
  "variants": [
    {"color": "red", "size": "M"},
    {"color": "blue", "size": "L"}
  ]
}
~~~

To filter **`color=red AND size=L` on the same variant**, never assume two predicates on standard object-array mappings preserve element boundaries. In Elasticsearch/OpenSearch, `nested` mapping and `nested` queries preserve sub-object correlation at the cost of extra indexing/query overhead.

Always verify **semantic correctness before optimizing performance**.

## 16. Text, Numeric, Geo, and Vector Indexes Have Different Selectivity Models

Never take one generic concept of "index" and apply the same cost model to every query type.

| Query type | Common access path | Notes |
|---|---|---|
| ID equality | Primary key, hash/B-tree, partition lookup | Typically highly selective when IDs are unique |
| Enum/status equality | B-tree/secondary index, posting list | Can be ultra-common or very rare |
| Time/price range | Sorted index / clustering / sort key | Ordering, bounds, and temporal skew matter |
| Full-text | Inverted index with analyzer | Term frequency and relevance differ from exact match |
| Geo radius / bounding box | Spatial/geospatial index | Geographic skew and exact geometry refinement needed |
| Vector nearest neighbors | ANN/vector index | Approximation, recall, and latency; not simple equality `p` |
| JSON nested arrays | Multikey/nested index | Element counts and same-element predicates matter |

For instance, finding 20 nearest vectors is not equivalent to "filtering 1% by status." ANN indexes are judged by **recall@k, latency, accuracy, and combined filter behavior**.

## 17. Partition Key Cardinality and Load Balancing

### 17.1. Too Few Key Values

If `PK = status` with 4 states, data and write traffic concentrate onto a tiny set of logical keys. Regardless of internal engine partitioning, hot keys can bottleneck throughput or make single-partition reads massive.

### 17.2. Too Many Values Is Not Automatically Good Either

If `PK = orderId` (unique), single-order lookups excel. Yet "T17's 20 newest orders" needs another access path. A partition key that is too fine-grained relative to queries causes **fan-out** when requests must touch many keys.

### 17.3. Good Keys Balance Three Goals

A partition key must:

1. Target the dataset slice needed by queries.
2. Avoid giant partitions or hot keys under real traffic.
3. Enable efficient sorting and pagination when paired with sort/clustering keys.

Example:

~~~text
PK = TENANT#T17#DAY#2026-11-14
SK = TIME#2026-11-14T09:00:00Z#ORDER#O1001
~~~

This layout works well for "orders by tenant and day," while a full-month query must read ~30 daily partitions. Adding `status` to `PK` speeds single-status reads, while queries omitting `status` must fan out across statuses.

**Every secondary index or lookup table optimizing one read path creates trade-offs for other paths.**

## 18. Null, Missing, and Sparse Distributions

### 18.1. A Field Can Be Missing or Empty

Three documents:

~~~json
{"orderId": "O1"}
~~~

~~~json
{"orderId": "O2", "fraudScore": null}
~~~

~~~json
{"orderId": "O3", "fraudScore": 0.97}
~~~

Never compute `D` or selectivity while ignoring:

- Missing fields.
- Explicit `null` values.
- Default placeholder values.
- Invalid values.

If only 0.5% of orders have a `fraudScore`, a sparse/partial index or dedicated read model for scored orders may outperform a full index depending on queries.

### 18.2. Missing and `null` Predicates Differ by System

MongoDB has specific query rules matching `null` and missing fields. DynamoDB provides `attribute_exists`/`attribute_not_exists`, though using them inside `FilterExpression` still does not reduce Query reads. Cassandra and Redis have their own models.

Never assume a query like:

~~~text
fraudScore = null
~~~

means "the `fraudScore` field does not exist" across every database.

### 18.3. Schema Evolution Shifts Selectivity

Once fraud detection rolls out to all new orders, `fraudScore` shifts from rare to ubiquitous in recent data. An index chosen under old distributions may stop being optimal. As schemas and workloads evolve, value distributions evolve too.

## 19. How Do You Measure Data Distributions?

### 19.1. Histograms and Value Frequencies

Useful statistics:

- Total record count.
- NDV per field.
- Top-K most frequent values.
- Missing/`null` rates.
- Percentiles of numeric and timestamp fields.
- Frequencies grouped by tenant, day, and region.
- Conditional distributions of one field after filtering another.

Never stop at averages; inspect distribution tails and heavy hitters.

### 19.2. Illustrative MongoDB Aggregation Statistics

~~~javascript
db.orders.aggregate([
  {
    $group: {
      _id: "$status",
      count: { $sum: 1 }
    }
  },
  { $sort: { count: -1 } }
]);
~~~

This query can be expensive on huge collections. Run it in an appropriate environment, off-peak window, or via pre-aggregated metrics.

For sampling:

~~~javascript
db.orders.aggregate([
  { $sample: { size: 100000 } },
  {
    $group: {
      _id: "$status",
      countInSample: { $sum: 1 }
    }
  },
  { $sort: { countInSample: -1 } }
]);
~~~

This yields **sample statistics**, not exact population counts. Sampling error depends on sampling method, sample size, and rare-value frequency.

### 19.3. Ultra-Rare Values Are Easily Missed

If only 0.001% of records have a status, a 10,000-record sample expects:

\[
10{,}000 \times 0.00001 = 0.1\ \text{records}.
\]

The sample may miss that value completely even when 100 rare records exist across 10 million orders. Evaluating rare-value queries with small random samples can mislead.

Use **stratified sampling**, business metrics, bounded exact counts, or pre-aggregated telemetry to inspect rare segments without blindly scanning production.

### 19.4. Approximate Distinct Counting

On massive datasets, algorithms like **HyperLogLog** estimate NDV with tiny memory overhead and bounded error. Yet estimated NDV **reveals nothing about value skew**, so you still need top-K frequencies, histograms, and conditional distributions.

## 20. Choosing Metrics to Measure Filtering Efficiency

### 20.1. Read Path

| Metric | Question to answer |
|---|---|
| Returned rows/items | How many records did the caller actually receive? |
| Examined keys/index entries | How many index entries were inspected? |
| Examined documents/items | How many base records were loaded? |
| Bytes read/transferred | Is network or disk I/O excessive? |
| Partitions/nodes touched | Did the query fan out? |
| p50/p95/p99 latency | Real latency under representative load |
| Throughput / RCU / IOPS | Operational resource cost |
| Sort/aggregation work | Was post-read sorting or computation needed? |
| Cache hit ratio | Is it fast only because of a warm cache? |

### 20.2. Write Path

Indexes carry costs:

- Storage capacity.
- Every `INSERT`/`UPDATE`/`DELETE` maintains affected indexes.
- Initial backfill duration.
- Potential contention or higher write latency.
- Index replication and recovery overhead.
- Hot keys under skewed data.

If an index only helps a rarely used screen while taxing writes system-wide, it may not be worth keeping.

### 20.3. Examined-to-Returned Ratio

A helpful indicator:

\[
\text{WorkPerResult}
= \frac{\text{records examined}}{\max(1,\text{records returned})}.
\]

If a query returns 20 items after examining 200,000, the ratio is 10,000. That signals an access path worth reviewing, though it is not a universal pass/fail threshold because:

- An index-only scan has a different cost than fetching 200,000 large documents.
- Analytical aggregation queries legitimately scan large sets.
- A `LIMIT 20` query behaves differently from an exact full count.

## 21. Optimizing Top-K, Sorting, and Pagination

### 21.1. Needing Only 20 Results Does Not Mean Reading Only 20

A query:

~~~text
status = FRAUD_REVIEW
ORDER BY createdAt DESC
LIMIT 20
~~~

may examine huge numbers of records if an index covers only `status` and sorting by `createdAt` runs afterward. An index on `(status, createdAt)` provides a much cleaner read path.

Likewise, a DynamoDB `Query` with `FilterExpression` on `status` and `Limit: 20` **does not guarantee returning 20 matching items**, because `Limit` applies before filtering.

### 21.2. Keyset/Cursor Pagination

When paginating by:

~~~text
createdAt DESC, orderId DESC
~~~

the cursor should capture a deterministic ordering tuple such as `(createdAt, orderId)`. When timestamps collide, `orderId` breaks ties and prevents skips or duplicates.

By technology:

- MongoDB uses compound range predicates on the key tuple.
- DynamoDB uses `LastEvaluatedKey`.
- Cassandra drivers expose paging state.
- Search engines offer `search_after`/PIT when needed.

Never assume an offset of 1 million rows is cheap, especially in engines that must walk and discard huge prefix sets to reach deep pages.

### 21.3. Paging Does Not Freeze a Snapshot

Between page 1 and page 2, records can be inserted, deleted, or change status. When the business requires a consistent point-in-time view across pages, use an engine-supported snapshot/PIT/version mechanism rather than cursors alone.

## 22. Selecting Access Paths by Workload

### 22.1. Document Real Queries

| Query | Filter | Sort | Limit | Frequency | Freshness requirement |
|---|---|---|---:|---|---|
| Q1 | `orderId` | None | 1 | Very high | Needs authoritative source |
| Q2 | `tenantId + status` | `createdAt DESC` | 20 | High | Short lag tolerable per domain |
| Q3 | `customerId` | `createdAt DESC` | 20 | High | Near-latest |
| Q4 | `tenantId + day` | None | Aggregate | Periodic | Can use pre-aggregates |
| Q5 | `country + category` | Price asc | 50 | Moderate | Eventual search tolerable |

No single index optimizes Q1–Q5 for free. You might use the primary key for Q1, a GSI/query table for Q2, a customer-keyed path for Q3, and a dedicated search/read model for Q5.

### 22.2. Prioritize by Value

A structured decision workflow:

1. Identify the slowest or highest-capacity queries.
2. Inspect returned counts, examined counts, and value distributions.
3. Check if N+1 calls, batching, caching, or smaller projections resolve bottlenecks first.
4. Design keys/indexes matching filter + sort + limit.
5. Quantify write amplification and extra storage.
6. Define consistency guarantees and backfill/repair plans.
7. Re-measure across both popular and rare values.

### 22.3. Avoid Tuning for One Single Value

Testing only small tenant `T88` with 80 orders and declaring an index fast is insufficient. Test:

- Largest tenant.
- Average tenant.
- Smallest tenant.
- Common and rare statuses.
- Recent hot data and historical data.
- Queries with and without sorts.
- Deep pagination.

An access path that shines for small tenants can still create a hot partition on a giant tenant.

## 23. Common Mistakes

| Mistake | Consequence | Proper handling |
|---|---|---|
| Assuming high cardinality always makes a great index | Ignores heavy hitters and query shapes | Measure per-value distribution |
| Assuming low cardinality is always useless | Misses rare selective values | Check predicate match ratio |
| Estimating combined filters by multiplying independent `p` | Wrong when fields correlate | Measure conditional distributions |
| Measuring only `nReturned` | Hides how many items were actually read | Measure examined/`ScannedCount`/bytes |
| Treating DynamoDB `FilterExpression` like an index | Reads huge sets yet returns little | Design `KeyCondition`/GSI |
| Using Cassandra `ALLOW FILTERING` blindly | Scans many partitions/rows | Use query tables or verified indexes |
| Setting `PK = status` | Funnels load onto a few keys | Include tenant/time/shards per workload |
| Using `orderId` as the sole partition key everywhere | Hard to list by tenant/time | Add query-aligned access paths |
| Ignoring sort/limit when designing indexes | Forces broad in-memory sorts | Use ordered compound indexes |
| Indexing every field | Inflates write load, disk, and backfills | Prioritize real read paths |
| Ignoring `null`/missing values | Skewed stats and wrong query semantics | Classify missing vs `null` explicitly |
| Using tiny samples for ultra-rare values | Misses critical rare segments | Use stratified sampling or exact counts |
| Assuming queries are index-only by default | Still fetches base documents | Verify covered queries and `docsExamined` |
| Ignoring per-tenant and temporal skew | Queries degrade unexpectedly at peak | Measure conditional distributions |
| Ignoring GSI eventual consistency | Decisions rely on stale data | Read authoritative source when needed |
| Using array predicates without same-element binding | False positive matches | Use `$elemMatch` / `nested` queries |
| Benchmarking only one warm-cache run | Misjudges p95/p99 | Test varied loads and cold/mixed states |

## 24. Practice Exercises

### Exercise 1. Computing NDV and Selectivity

A collection has 12 million orders:

| Field | Value | Orders |
|---|---|---:|
| status | PAID | 9,000,000 |
| status | PENDING | 2,400,000 |
| status | CANCELLED | 540,000 |
| status | FRAUD_REVIEW | 60,000 |

Tasks:

1. Compute the NDV of `status`.
2. Compute `p` for `PAID`, `PENDING`, and `FRAUD_REVIEW`.
3. Identify which value is most selective.
4. Explain why a `status` index helps `FRAUD_REVIEW` yet offers little benefit for returning all `PAID` orders.

**Hint:** `FRAUD_REVIEW` is \(60{,}000/12{,}000{,}000=0.5\%\), whereas `PAID` is 75%.

### Exercise 2. High Cardinality With Skew

A table has 10 million records across 5,000 tenants. Tenant `T_BIG` holds 4 million records, while `T_SMALL` holds only 100.

1. Assuming uniform distribution, what is the estimated records/tenant?
2. How far off is that estimate for `T_BIG`?
3. Why can `tenantId` alone as a partition key cause issues for `T_BIG`?
4. Propose a daily bucket or sharding scheme, and explain the trade-off when querying a full month.

### Exercise 3. Correlated Predicates

Among 1 million customers:

- 40% have `country=VN`.
- 10% have `city=HCM`.
- Every `city=HCM` record also has `country=VN`.

Calculate:

1. Expected matches under an independence assumption.
2. True matches given correlation.
3. Why can an index/query planner or stats model tracking only per-field NDV misestimate this?

**Hint:** Independence predicts 40,000, whereas true matches are 100,000.

### Exercise 4. MongoDB Compound Index

Query:

~~~javascript
db.orders.find({
  tenantId: "T17",
  status: "PENDING",
  createdAt: { $gte: ISODate("2026-11-01T00:00:00Z") }
}).sort({ createdAt: -1, _id: -1 }).limit(20);
~~~

Tasks:

1. Propose a compound index.
2. Explain the role of equality predicates and component order.
3. List the fields in `explain("executionStats")` to inspect.
4. Explain why this index does not optimize a query filtering solely by `customerId`.

### Exercise 5. DynamoDB `FilterExpression`

Partition `TENANT#T17` holds 200,000 items, only 0.1% of which are `FRAUD_REVIEW`.

A `Query` on the PK uses `FilterExpression` `status = FRAUD_REVIEW` and `Limit: 100`.

1. Is the Query guaranteed to return 100 `FRAUD_REVIEW` items?
2. Why can `Count` be 0 even when `LastEvaluatedKey` is non-empty?
3. How do `ScannedCount` and `Count` differ?
4. Propose a GSI key serving "20 newest fraud reviews."
5. State the eventual consistency risk of the GSI.

### Exercise 6. Cassandra Query Table

A table keys by `(tenantId, orderDay)` clustered by `createdAt DESC`. An API needs the 20 newest `PENDING` orders for a tenant on a given day.

Tasks:

1. Explain why omitting `status` from the key hurts this query.
2. Propose a second table with partition key `(tenantId, status, orderDay)`.
3. Describe how to handle a `PENDING → PAID` transition.
4. Explain why query-driven duplication increases write cost.
5. Analyze the hot-partition risk if one tenant creates millions of `PENDING` orders in one day.

### Exercise 7. Dedicated Index for Rare Values

In MongoDB, 1% of orders have `status=FRAUD_REVIEW`. A dashboard queries only that status, scoped by tenant and newest `createdAt`.

Propose a partial index and sufficient query predicates for the planner to use it. Why must a query that does not filter `FRAUD_REVIEW` never use this partial index to return complete results?

### Exercise 8. Array Predicates

Document:

~~~json
{
  "variants": [
    {"color": "red", "size": "M"},
    {"color": "blue", "size": "L"}
  ]
}
~~~

The app needs products with **one variant that is red and size L**.

1. Why do two separate dot-path predicates falsely match?
2. Write the MongoDB query using `$elemMatch`.
3. In Elasticsearch, why are `nested` mapping and `nested` queries needed?
4. State the extra indexing cost of multi-element arrays.

### Exercise 9. Designing a Selectivity Benchmark

Construct a test suite covering:

- A large tenant, medium tenant, and small tenant.
- A common status and a rare status.
- Queries with `LIMIT 20`, large result sets, and time sorting.
- Current hot data and historical data.

Record returned rows, examined keys/docs, bytes, partitions touched, p95/p99 latency, and write/index overhead. Based on results, explain when to choose a compound index, a partial index, or a dedicated query table.

## 25. Summary

**Cardinality, value distribution, and filtering efficiency** are three parts of a single access-path design decision:

1. **Cardinality/NDV** tells how many distinct values exist, not how heavily any single value dominates.
2. **Distribution** reveals heavy hitters, long tails, rare values, `null`/missing rates, and tenant/temporal skew.
3. **Selectivity** measures what fraction survives a predicate within the query scope, not how much data the engine read before filtering.
4. **Predicate correlation** makes naive multiplication of independent ratios dangerously wrong.
5. **Access paths determine real cost:** primary keys, compound indexes, GSIs, query tables, multikeys, and inverted indexes each carry distinct scopes and guarantees.
6. **Filtering and sorting must be designed together.** `LIMIT 20` does not make a query fast if hundreds of thousands of candidates must be read or sorted first.
7. **Indexes carry costs:** storage, write amplification, consistency lag, backfills, and hot-partition risks.
8. **Measuring on real distributions** always beats guessing from a single value or a warm-cache test query.

The right question is never just "does this field have many distinct values?" but rather: **"For the actual values and predicate combinations users query, how much data will the system read, across which partitions, in what order, and at what operational cost?"**
