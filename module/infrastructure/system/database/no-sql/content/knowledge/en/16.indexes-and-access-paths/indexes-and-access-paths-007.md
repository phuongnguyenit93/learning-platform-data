# Covering/Projection Indexes and Reducing Base Data Access

## 1. Why Can an Indexed Query Still Be Slow?

In NoSQL applications, many list queries need only a few tiny fields, yet the database still has to access each full document or item to assemble the result.

Suppose the `orders` collection stores documents with 40–60 fields: customer info, addresses, line items, status history, promotions, shipping details, and metadata. A **recent orders** screen only needs:

- `orderId`;
- `createdAt`;
- `totalMinor`;
- `currency`.

The query filters orders by tenant and `PAID` status, sorted newest-first, returning 20 items.

If the index holds only `tenantId`, `status`, and `createdAt`, the database can quickly find **the IDs of 20 orders**, yet still must open all 20 source documents to read the order total and currency. When datasets are large or documents sit scattered across many pages/disks, this extra fetch step can dominate latency.

A **covering index** solves one specific piece of that problem: designing index contents so **every field required by a given query can be served directly from the index**, eliminating the source record read (*base-record fetch*, *document fetch*, or *table lookup*) under an appropriate execution plan.

Crucially, **"covering" describes a relationship between an index and a query**, not a permanent label on an index. An index can cover a list screen while not covering a detail screen.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish an **index-assisted query** from a **query covered by an index**.
2. Distinguish **query projection**, **index projection**, and **read models / denormalized projections**.
3. Identify the fields an index needs for filtering, sorting, cursor pagination, and returned output.
4. Recognize the two-step **index scan → base fetch** flow and how to reduce source reads.
5. Understand practical examples in MongoDB, DynamoDB, and Couchbase, along with comparison limits against Cassandra and other stores.
6. Estimate trade-offs between reducing read amplification and increasing storage/write amplification.
7. Verify execution plans and benchmark with representative data.
8. Design indexes properly under multi-tenancy, pagination, authorization, TTLs, and continuous mutations.

## 2. Three "Projection" Concepts That Are Easily Confused

### 2.1. Query Projection: Fields Returned to the Client

MongoDB example:

```javascript
db.orders.find(
  { tenantId: "t17", status: "PAID" },
  {
    _id: 1,
    createdAt: 1,
    totalMinor: 1,
    currency: 1
  }
);
```

Projection here specifies **which fields appear in the response**.

It **does not automatically prove** the database read only those fields from storage. If those fields are absent from the chosen index, the query may still fetch the full base document and discard unrequested fields afterward.

**Shrinking network payloads** and **avoiding base document fetches** are two distinct benefits.

### 2.2. Index Projection: Attributes Stored in the Index

Some products let you explicitly declare which attributes are stored in an index alongside its key. For instance, DynamoDB provides projection modes for secondary indexes:

- `KEYS_ONLY`;
- `INCLUDE`;
- `ALL`.

An `INCLUDE` index can store `totalMinor` and `currency` so queries return those values without touching the base record.

In other products without a separate `INCLUDE` syntax, you can append extra fields to a **compound index key**; the index then also contains enough values to serve a specific query.

### 2.3. Projection / Read Model: A Query-Serving Data Representation

In query-driven NoSQL designs, you might maintain:

```text
orders_by_id
  -> Full order document

paid_orders_by_tenant_day
  -> Summary fields organized for list reads
```

The `paid_orders_by_tenant_day` table/collection is an **application data copy serving a query path** (*read model*), updated via transactions, event sync, or a dedicated pipeline. It is not necessarily a database-managed "secondary index."

### 2.4. Quick Comparison

| Concept | Configured unit | Benefit | Question to watch |
|---|---|---|---|
| **Query projection** | Individual query | Smaller response payload | Must the database still read the base document? |
| **Index projection / included fields** | Index definition | Index carries extra attributes for results | How much extra storage and update cost does it add? |
| **Covering query** | Relationship between query and index/plan | Avoids base-record fetches under a matching plan | Are all filters, sorts, and returns truly satisfied from the index? |
| **Read model / denormalized table** | Application storage design | Dedicated read path avoiding joins/source reads | How are sync and consistency handled across copies? |

Never look only at the word "projection" in an API and assume the engine performed an index-only read.

## 3. Two-Stage Model: Locate First, Fetch Document Second

Suppose a compact index exists:

```text
Index ix_orders_status_time

(tenantId, status, createdAt, orderId)
             |
             v
       document identifier
             |
             v
     Full document
     { totalMinor, currency, lines, address, ... }
```

Query:

```text
WHERE tenantId = t17
  AND status = PAID
ORDER BY createdAt DESC
LIMIT 20

RETURN orderId, createdAt, totalMinor, currency
```

### 3.1. Index Scan + Base Fetch

Conceptual plan:

```mermaid
flowchart TD
    A["Filter tenant + status, sort createdAt"] --> B["Index scan / seek"]
    B --> C["Retrieve 20 document IDs"]
    C --> D["Fetch 20 source documents"]
    D --> E["Extract totalMinor, currency"]
    E --> F["Return 20 summary rows"]
```

The index narrows the search scope, yet the return attributes are absent from the index. The database may have to perform extra random lookups or read full records from the base table/document store.

Depending on the product and cache warmth, this cost may involve disk I/O, page-cache reads, cross-node hops, or internal storage lookups. Never assume "20 fetches = exactly 20 physical disk reads"; caching and storage layouts can coalesce or reduce I/O.

### 3.2. Covering Index

Wider index:

```text
Index ix_orders_list_cover

(tenantId, status, createdAt, orderId, totalMinor, currency)
```

Conceptual plan:

```mermaid
flowchart TD
    A["Filter tenant + status, sort createdAt"] --> B["Index seek / scan"]
    B --> C["Read 20 index entries"]
    C --> D["Read orderId, createdAt, totalMinor, currency directly from index"]
    D --> E["Return 20 summary rows"]
```

When the index holds all required fields and the query planner chooses a covered plan, the **base document fetch** step can be eliminated.

Not every field added to an index is equally worthwhile. A large, volatile, or rarely returned JSON field can bloat the index without commensurate read savings.

## 4. Intuitive Read Cost Formula

A simple model:

\[
L_{\text{query with fetch}}
\approx
L_{\text{index seek}}
+
L_{\text{scan}}
+
L_{\text{base fetch}}
+
L_{\text{compute}}
\]

When the query is covered:

\[
L_{\text{covered query}}
\approx
L_{\text{index seek}}
+
L_{\text{scan}}
+
L_{\text{compute}}
\]

Where:

- \(L_{\text{index seek}}\): cost to locate the initial index region;
- \(L_{\text{scan}}\): cost to read index entries and evaluate index-compatible filters;
- \(L_{\text{base fetch}}\): cost to retrieve source records;
- \(L_{\text{compute}}\): result assembly, residual sorting, serialization, and networking.

This is solely a **mental model**, not a universal latency equation. Stages may overlap, caches can make fetches very cheap, or a bloated index can make index scans and index caching less efficient.

### 4.1. Hypothetical Numerical Example

Suppose an order document averages **4 KB** logically, while a covering index entry is about **200 bytes**. A page returns 20 orders.

An illustrative byte comparison:

| Component | Calculation | Theoretical size |
|---|---|---:|
| Payload of 20 full documents | \(20 \times 4{,}096\) B | 81,920 B |
| Payload of 20 index entries | \(20 \times 200\) B | 4,000 B |
| Illustrative size ratio | \(81{,}920 / 4{,}000\) | ~20.5x |

**Never read this table as "a covering index is 20.5x faster."** Entry sizes, page layouts, compression, caching, I/O, query planners, selectivity, and response sizes all vary. An index-only query might still scan many entries to filter candidates, and base records might already sit hot in RAM.

The table simply illustrates why avoiding full reads of large documents **can** pay off significantly when a read path only needs a few fields.

### 4.2. The Right Measurements Are Execution Plans and Real Latency

Measure:

- Index keys/entries examined.
- Source documents or base rows fetched.
- Records returned.
- Bytes read at storage layers where metrics exist.
- CPU, memory, network, and p50/p95/p99 latency.
- Pagination depth.
- Warm/cold cache behavior and concurrent write load.

Seeing "the query uses an index" is not enough to prove the expected speedup occurred.

## 5. Conditions for an Index to Cover a Query

A query can involve several categories of fields:

1. **Locating:** equality/range filters, e.g., `tenantId`, `status`, time range.
2. **Ordering:** sort and tie-breaker fields, e.g., `createdAt DESC, orderId DESC`.
3. **Pagination boundaries:** last key / continuation tokens, typically matching sort fields.
4. **Returned fields:** `orderId`, `createdAt`, `totalMinor`, `currency`.
5. **Additional filters:** extra predicates the planner may need to evaluate.
6. **Implicit mandatory fields:** document ID, shard/partition key, or product-specific metadata.
7. **Computed expressions:** can they be evaluated from indexed values, or must the base document be read?

To **truly avoid fetching base records**, the planner must have all needed information available from the index within supported feature limits.

### 5.1. "Having All Fields" Is Necessary, Not Always Sufficient

Several cases can prevent an index-only plan:

- The query uses transformations or expressions unsupported for index-only evaluation.
- Incompatible collation, type comparisons, or null/missing semantics.
- Multikey/array index covering restrictions.
- Filters referencing an unindexed attribute.
- Queries requesting the whole base document even if the app trims it later.
- The planner picking another plan due to statistics or selectivity.
- Sharded environments requiring shard keys or special routing metadata.
- Specific query, transaction, or read-concern semantics.

Always inspect the actual execution plan rather than guessing from field names alone.

### 5.2. Covering Is Always Relative to a Query

Consider one index:

```text
(tenantId, status, createdAt, orderId, totalMinor, currency)
```

It can cover:

```text
WHERE tenantId = t17 AND status = PAID
ORDER BY createdAt DESC, orderId DESC
RETURN orderId, createdAt, totalMinor, currency
```

Yet it does not cover:

```text
WHERE tenantId = t17 AND status = PAID
RETURN orderId, shippingAddress
```

because `shippingAddress` is absent from the index. An index covering the list screen does not need to cover the detail screen; detail views normally accept reading the base document by ID.

## 6. Choosing Compound Index Field Order

A compound index is not an unordered bag of fields. **Field order controls seeking, prefix filtering, and sort support**.

Example workload:

```text
GET /orders?tenant=t17&status=PAID&sort=createdAt_desc
```

Candidate index:

```text
(tenantId ASC, status ASC, createdAt DESC, orderId DESC,
 totalMinor ASC, currency ASC)
```

Properties:

- `tenantId` and `status` are equality predicates.
- `createdAt DESC`, `orderId DESC` match the requested result ordering.
- `orderId` acts as a tie-breaker for pagination when timestamps collide.
- `totalMinor` and `currency` are stored as trailing fields to serve projection.
- Trailing fields increase index size even though they do not narrow scan bounds.

### 6.1. Equality, Sort, Range Is a Starting Point

A common heuristic puts equality fields first, then sort fields, then range fields depending on query and index access patterns. Yet **never apply one rigid rule to every database**:

- Sorting on a field that also has a range condition can still use the index.
- A range predicate on an earlier field can limit how subsequent fields narrow scans.
- Query planners and index implementations differ across engines.
- Some systems only support sorting via a sort/clustering key inside a partition.
- Highly selective filters may make a different index order more efficient.

Start from the **concrete query**, inspect `explain`/plans, and benchmark.

### 6.2. An Index With Extra Fields Is Not Always Better

If a list page returns only 20 records, base documents are tiny, and data stays hot in cache, a wide covering index may offer minimal gain. Meanwhile, every mutation to `totalMinor` must update a wider index.

So the goal is not "stuff every field in just in case," but **include precisely the fields frequently needed to eliminate expensive fetches**.

## 7. MongoDB: Building a Verifiable Covered Query

MongoDB clearly illustrates when a query is considered covered: all needed fields are satisfied by the index and the planner does not need to inspect base documents under the applicable rules.

### 7.1. Sample Data

```javascript
db.orders.insertMany([
  {
    _id: "O101",
    tenantId: "t17",
    status: "PAID",
    createdAt: ISODate("2026-11-14T09:30:00Z"),
    totalMinor: 250000,
    currency: "VND",
    shippingAddress: { city: "Hanoi" },
    items: [
      { sku: "BK-01", quantity: 2 }
    ]
  },
  {
    _id: "O102",
    tenantId: "t17",
    status: "PAID",
    createdAt: ISODate("2026-11-14T09:20:00Z"),
    totalMinor: 160000,
    currency: "VND",
    shippingAddress: { city: "Da Nang" },
    items: [
      { sku: "PN-03", quantity: 1 }
    ]
  }
]);
```

The list screen only needs ID, timestamp, total amount, and currency. `items` and `shippingAddress` are not needed in this response.

### 7.2. Filter/Sort-Only Index

```javascript
db.orders.createIndex(
  {
    tenantId: 1,
    status: 1,
    createdAt: -1,
    _id: -1
  },
  { name: "ix_orders_filter_sort" }
);
```

Query:

```javascript
db.orders.find(
  { tenantId: "t17", status: "PAID" },
  { _id: 1, createdAt: 1, totalMinor: 1, currency: 1 }
)
.sort({ createdAt: -1, _id: -1 })
.limit(20);
```

This index locates and sorts as requested, yet **lacks `totalMinor` and `currency`**, so when using this index the database must fetch base documents to return all fields.

### 7.3. Covering Index for the Same Query

Create an index containing the returned fields too:

```javascript
db.orders.createIndex(
  {
    tenantId: 1,
    status: 1,
    createdAt: -1,
    _id: -1,
    totalMinor: 1,
    currency: 1
  },
  { name: "ix_orders_list_cover_v1" }
);
```

Query:

```javascript
db.orders.find(
  {
    tenantId: "t17",
    status: "PAID"
  },
  {
    _id: 1,
    createdAt: 1,
    totalMinor: 1,
    currency: 1
  }
)
.sort({ createdAt: -1, _id: -1 })
.limit(20);
```

Subject to MongoDB's query/index constraints, the planner can retrieve all required fields from the index without fetching base documents.

**MongoDB note:** This is not an `INCLUDE` clause on a secondary index as in some RDBMSs. You are **adding fields into the compound index key**, which affects index size and key ordering.

### 7.4. Verifying With `explain("executionStats")`

```javascript
db.orders.find(
  { tenantId: "t17", status: "PAID" },
  { _id: 1, createdAt: 1, totalMinor: 1, currency: 1 }
)
.sort({ createdAt: -1, _id: -1 })
.limit(20)
.explain("executionStats");
```

Fields to inspect:

- `executionStats.nReturned`: documents returned.
- `executionStats.totalKeysExamined`: index key entries traversed.
- `executionStats.totalDocsExamined`: source documents read/examined per execution stats.
- `winningPlan` and stages: selected execution plan; stage names can vary by engine/version.

In a genuinely covered MongoDB query, `totalDocsExamined` is typically **0**. Never see `IXSCAN` alone and assume it is covered: the plan can still include a `FETCH` or a stage requiring base documents.

Different MongoDB versions/engines may represent projections or index scans with slightly different stage names. Rely on **the metrics and explain structure of your running MongoDB version**, not a single stage label alone.

### 7.5. Why Does `_id` Matter?

MongoDB returns `_id` by default unless explicitly excluded in projection. If a secondary index omits `_id` while the query still requests `_id`, coverage is prevented.

Two options depending on use case:

- Include `_id` in the index when the API needs IDs.
- Exclude `_id` with projection `{ _id: 0, ... }` when truly unneeded.

In our example, `_id` is explicitly in the index to return `orderId`. Never assume every MongoDB secondary index automatically carries `_id` in a way that satisfies covering projections.

### 7.6. Complex Conditions Can Break Coverage

Notable cases:

- **Multikey** indexes (arrays): covering array fields and certain operators carry specific restrictions.
- `$elemMatch` queries or projections returning arrays may be ineligible for covering in corresponding scenarios.
- Predicates comparing `null` or missing fields have limits around index-only semantics.
- Computed fields or projection expressions may require operations unsupported directly from index keys.
- In sharded environments, covered query eligibility can interact with the **shard key** and routing path.

This does not mean "any array in a collection makes covered queries impossible." Check **indexed fields, projected fields, and operators** against documentation for your exact MongoDB version.

### 7.7. Are Index Hints the Answer?

You can use `hint` during experiments to compare indexes:

```javascript
db.orders.find(
  { tenantId: "t17", status: "PAID" },
  { _id: 1, createdAt: 1, totalMinor: 1, currency: 1 }
)
.sort({ createdAt: -1, _id: -1 })
.hint("ix_orders_list_cover_v1")
.explain("executionStats");
```

Never hardcode `hint` in production solely off a tiny benchmark. Statistics, data distributions, query shapes, or versions evolve, and the optimizer may later find a better plan. Use hints only with proven benefit, understood risk, and monitoring.

## 8. DynamoDB: Secondary Index Projection Has Direct Consequences

DynamoDB is another clear example: **index projection** is an explicit part of secondary index definition. Access to unprojected attributes differs between **Global Secondary Indexes (GSIs)** and **Local Secondary Indexes (LSIs)**.

### 8.1. Orders Table and Query Path

Suppose table `Orders`:

```text
Partition key: PK
Sort key:      SK

PK = TENANT#t17
SK = ORDER#O101

Attributes:
  status = PAID
  createdAt = 2026-11-14T09:30:00Z
  totalMinor = 250000
  currency = VND
  shippingAddress = ...
  items = ...
```

The screen needs a tenant's newest paid orders:

```text
tenantId = t17
status = PAID
ORDER BY createdAt DESC
RETURN order ID, createdAt, totalMinor, currency
```

A GSI might use:

```text
GSI1PK = TENANT#t17#STATUS#PAID
GSI1SK = 2026-11-14T09:30:00.000Z#O101
```

**GSI keys are part of the read model.** They group orders by tenant/status into a single query scope, and the sort key provides ordering when encoded consistently.

### 8.2. `KEYS_ONLY`, `INCLUDE`, and `ALL`

| Projection mode | Conceptual index contents | Consequence |
|---|---|---|
| `KEYS_ONLY` | Required base-table and index keys | Smallest entries; fits when only keys/IDs are needed |
| `INCLUDE` | Required keys + specified non-key attributes | Can return summary fields directly from the index |
| `ALL` | All item attributes per contract | Index queries carry full data; larger index and higher maintenance cost |

With a GSI, **you cannot query the GSI and ask for base-table attributes that were not projected into the GSI**. If unprojected attributes are needed, the application must issue additional `GetItem`/`BatchGetItem` calls against the base table using the returned keys, or redesign the index projection.

With an LSI, DynamoDB can automatically fetch unprojected attributes from the parent table when requested by a query, incurring extra read capacity cost. Always review API and capacity semantics for the specific path.

**Do not conflate GSIs and LSIs**: this is a critical distinction when discussing "reducing base data access."

### 8.3. `INCLUDE` for a List Screen

Conceptual GSI definition:

```yaml
IndexName: OrdersByTenantStatusTime
KeySchema:
  - AttributeName: GSI1PK
    KeyType: HASH
  - AttributeName: GSI1SK
    KeyType: RANGE
Projection:
  ProjectionType: INCLUDE
  NonKeyAttributes:
    - totalMinor
    - currency
```

This is a **descriptive structural snippet**, not a complete standalone CloudFormation template or CLI command. Required keys are projected per DynamoDB's contract; the added non-key attributes are `totalMinor` and `currency`.

If the sort key encodes timestamp and order ID, the query returns all four designed list-screen fields without touching the base item.

### 8.4. Illustrative GSI Query

```json
{
  "TableName": "Orders",
  "IndexName": "OrdersByTenantStatusTime",
  "KeyConditionExpression": "GSI1PK = :pk",
  "ExpressionAttributeValues": {
    ":pk": {
      "S": "TENANT#t17#STATUS#PAID"
    }
  },
  "ScanIndexForward": false,
  "Limit": 20,
  "ProjectionExpression": "PK, SK, GSI1SK, totalMinor, currency"
}
```

Every requested attribute must actually be present in the index projection. Keys are present per index spec; non-key attributes are included via `INCLUDE`.

Remember:

- `ProjectionExpression` selects response attributes **from what the index holds**; when querying a GSI, it is not an instruction to "go fetch arbitrary fields from the base table."
- `FilterExpression` does not replace index key selection; filters run after items are read/evaluated by the query and do not eliminate consumed read capacity.
- `LastEvaluatedKey` drives pagination; a page returning fewer items due to filtering does not mean there are no more pages.
- DynamoDB Query/Scan imposes page-size limits and capacity accounting rules; rely on product metrics.

### 8.5. Index Projection Affects Consistency

DynamoDB GSIs are maintained via **eventual consistency**. A GSI query may not reflect a base-item update immediately.

For example:

1. Order O101 transitions from `PENDING` to `PAID`.
2. The base table accepts the new status.
3. During a propagation delay, the status GSI may not reflect the change yet.
4. List queries via the GSI may temporarily omit the newly paid order.

**A covering GSI eliminates base-item reads, yet does not provide strong consistency.** If the UI needs to see a just-written state immediately, consider another read path, temporary confirmation UX, or a consistency design matching requirements.

### 8.6. Sparse Indexes and Missing Values

A GSI only indexes items that contain the required index key attributes. If an item lacks `GSI1PK` or `GSI1SK`, it will not appear in GSI queries.

This can be intentional for sparse indexes, yet can also cause **missing data** if a writer forgets to populate an index key attribute.

If a non-key field like `currency` is unset, projection cannot invent a valid value. Account for missing/`null` semantics, data normalization, and migrations.

### 8.7. Estimating Index Storage and Write Cost

For each GSI, account for:

- Number of indexed items.
- Size of index keys and projected attributes.
- Frequency of item inserts/updates/deletes that mutate GSI entries.
- Dedicated index storage and capacity/cost.
- Partition key distribution and hot-key risk.
- Replication, retention, and backups per service configuration.

Never pick `ALL` just to avoid analyzing what the response needs: it can turn the index into a bulky near-full copy of the base data.

## 9. Couchbase: Covered Queries in SQL++ and Global Secondary Indexes

Couchbase is another NoSQL database with an explicit **covering index** concept in its query planner.

Suppose documents in collection `orders` have `tenantId`, `status`, `createdAt`, `totalMinor`, and `currency`.

Illustrative SQL++ index:

```sql
CREATE INDEX ix_orders_list_cover
ON shop.sales.orders(
    tenantId,
    status,
    createdAt DESC,
    totalMinor,
    currency
);
```

Corresponding query:

```sql
SELECT META(o).id AS orderId,
       o.createdAt,
       o.totalMinor,
       o.currency
FROM shop.sales.orders AS o
WHERE o.tenantId = "t17"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

This illustrative code targets a Couchbase SQL++ environment with an appropriate bucket/scope/collection. Verify collection naming, features, syntax, and index planner behavior against your version.

### 9.1. Checking `EXPLAIN`

```sql
EXPLAIN
SELECT META(o).id AS orderId,
       o.createdAt,
       o.totalMinor,
       o.currency
FROM shop.sales.orders AS o
WHERE o.tenantId = "t17"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

In the plan, verify indicators that the planner reads fields via **index covers** and avoids a document **Fetch** operator along that query path.

Seeing `IndexScan` alone does not guarantee index-only execution. A query may scan an index for document IDs and still perform a Fetch, particularly when requested fields or predicates are not covered.

### 9.2. Distinguishing Coverage from Scan Consistency

A covering GSI avoids base document fetches, while result freshness still depends on index consistency and query/SDK options. Check scan consistency modes such as `not_bounded` or `request_plus` per version and API.

Never assume "covered query means results act like a transactional snapshot of the document store." **Access mechanism and consistency are two separate dimensions.**

### 9.3. Extra Indexed Fields Increase Update Cost

If `totalMinor` changes frequently and sits in the index, the index must track every change. Large or volatile fields raise update overhead significantly.

Before adding a new projected field, measure which specific screen benefits and which write paths slow down.

## 10. Cassandra and Wide-Column Stores: No Single Generic "Covering Index"

Do not take the index-only scan terminology from MongoDB or Couchbase and apply it directly to every wide-column database.

### 10.1. Query-Driven Table Design

In Apache Cassandra, tables are typically modeled around access patterns:

```sql
CREATE TABLE paid_orders_by_tenant_day (
    tenant_id    text,
    bucket_day   date,
    created_at   timestamp,
    order_id     text,
    total_minor  bigint,
    currency     text,
    PRIMARY KEY (
        (tenant_id, bucket_day),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id DESC
);
```

This table **directly holds the summary columns needed** by tenant/day, so the list query does not need to look up `orders_by_id` to retrieve `total_minor` or `currency`.

Crucial distinction: this is a **query table / denormalized read model**, not an automatically synchronized MongoDB-style secondary covering index. The application is responsible for maintaining it under the chosen consistency model.

Example query:

```sql
SELECT created_at, order_id, total_minor, currency
FROM paid_orders_by_tenant_day
WHERE tenant_id = 't17'
  AND bucket_day = '2026-11-14'
LIMIT 20;
```

CQL queries matching partition and clustering keys serve a single read path very efficiently. However, reading across many days requires the client to merge multiple partitions; when status changes to `REFUNDED`, query-based copies must be updated or deleted per policy.

### 10.2. Materialized Views and Secondary Indexes Have Their Own Limits

Cassandra provides secondary indexes and materialized views depending on version and configuration. Never assume:

- Adding a secondary index makes queries index-only.
- Selecting fewer columns automatically avoids reading base rows.
- Materialized views share the consistency/atomicity of a multi-table RDBMS transaction.
- A query-driven replica table stays consistent automatically if maintained by application writes.

When using Storage-Attached Indexing (SAI) or MVs, review version-specific documentation on **read execution paths, consistency, schema constraints, and write overhead**. An index that locates rows is distinct from a summary table holding all required columns.

### 10.3. Redundant Copies Are a Deliberate Trade-Off

If an order appears in:

```text
orders_by_id
orders_by_customer
paid_orders_by_tenant_day
orders_by_status
```

an order update may need to modify multiple representations. In exchange for fast reads, the system takes on:

- Write amplification.
- Extra storage footprint.
- Synchronization lag.
- Retries and idempotency.
- Risk of stale copies.
- Coordinated deletions and TTLs.

This is an architectural trade-off, not a free optimization.

## 11. Bigtable/HBase, Search Engines, and Other Meanings of Projection

### 11.1. Bigtable/HBase

In wide-column stores organized by row key and column family, queries can request specific column families or qualifiers instead of reading the entire row.

This **shrinks data returned or processed** per storage layout and API. Still, you cannot call that a secondary covering index: the primary access path still relies on **row keys / range scans** and cell storage layout.

If queries need rows by an attribute outside the row key, designs often build an **application-maintained inverted index or auxiliary table**, carrying the same consistency and update costs as any read model.

### 11.2. Elasticsearch/OpenSearch

Search indexes already maintain specialized structures for filtering, sorting, aggregations, and full-text search. Mechanisms like source filtering, stored fields, doc values, and PIT serve distinct roles.

Example:

```json
{
  "_source": [
    "createdAt",
    "totalMinor",
    "currency"
  ],
  "query": {
    "term": {
      "tenantId": "t17"
    }
  }
}
```

`_source` filtering limits **returned fields** from `_source`, yet **does not automatically prevent** reading and decompressing `_source` internally. To avoid `_source` fetches, inspect retrieving fields via doc values or stored fields and profile execution for your version.

Likewise, a "covered" read in a search index does not prove synchronization with the NoSQL source of truth. Search projections have their own update lifecycle.

### 11.3. Redis and Key–Value Stores

A KV store can maintain:

```text
order:O101           -> full document
order-summary:O101   -> {createdAt, totalMinor, currency}
paid-orders:t17      -> ordered ID index structure
```

A list screen can read summaries instead of full documents. Yet this is an **application-managed projection/cache**, not an automatic covering secondary index. Define TTLs, update paths, cache invalidation, and duplicate-request handling.

## 12. Choosing Projections From Real API Requirements

An API typically serves multiple screen types:

| API | Fields needed | Suitable read path |
|---|---|---|
| `GET /orders/:id` | Nearly the entire document | Base record by ID |
| `GET /orders?tenant=t17&status=PAID` | ID, date, total, currency | Covering index or query table |
| `GET /orders?customer=C42` | ID, status, date | Separate index by customer |
| `GET /orders/summary?month=...` | Monthly revenue | Pre-aggregated / analytics model |
| `GET /orders/search?q=...` | Search hits | Search index, verifying permissions and sync lag |

Building one giant index to cover all five paths is rarely wise. Each path differs in filters, sort order, response size, and consistency requirements.

### 12.1. Trim the Response Schema Before Choosing Indexes

If the UI displays only:

```json
{
  "orderId": "O101",
  "createdAt": "2026-11-14T09:30:00Z",
  "totalMinor": 250000,
  "currency": "VND"
}
```

do not return `shippingAddress`, `items`, or `paymentDetails` by default. Narrowing the response:

1. Reduces bandwidth and serialization CPU.
2. Reduces accidental exposure of sensitive data.
3. Opens the door to compact covering indexes.
4. Stabilizes the API contract and bounds accessible fields.

Still, trimming the response does not automatically mean the execution plan skips base records. Verify coverage explicitly.

### 12.2. Do You Need Details for Every Row?

If a list page displays 20 items and users typically click into only 1–2 items for details, a strong pattern is:

- Serve the list query from a covering index.
- When a user opens an order, call `GetById` to fetch the full document.

This optimizes the high-frequency access path without bloating the index with every field.

## 13. Choosing Included Fields: Small, Stable, and Frequently Read

A field belongs in an index projection when:

- The list API needs it on almost every request.
- Its value is small and bounded in size.
- It does not mutate excessively often.
- Including it eliminates a substantial number of base fetches.
- Index growth stays within capacity targets.
- Reading from the index satisfies the required consistency model.
- Security and multi-copy retention risks are controlled.

### 13.1. Which Fields Usually Do Not Belong?

Think carefully before including:

- Long `items` arrays, large nested JSON, or binary blobs.
- Sensitive addresses/PII unnecessary on list views.
- Values mutating multiple times per second.
- Rarely used debug metadata.
- New fields used only by an infrequent screen.
- Data subject to a different retention policy than the index.
- High-variance values that make index size unpredictable.

Adding 20 fields just to cover one rare query turns the index into a heavy burden across millions of updates.

### 13.2. Do Not Merge Every Query Into One Wide Index

Suppose:

```text
Query A: tenant + status, sort createdAt DESC
Query B: customerId, sort createdAt DESC
Query C: sku, sort salesCount DESC
```

An index starting with `tenantId` will not serve Query B efficiently if B omits tenant from the filter prefix. In NoSQL, access control, partition keys, and index prefixes dictate whether a narrow range can be scanned.

Choosing **a few purposeful indexes** for critical access patterns usually beats one massive index stuffed with dozens of fields hoping to cover everything.

## 14. Measuring Benefits vs Costs: Read Amplification vs Write Amplification

### 14.1. Read Amplification

When a query returns 20 items yet must read 20 large full documents, storage bytes and operations read far exceed returned data.

A covering index can reduce:

- Base document accesses.
- Random I/O or internal lookups.
- Bytes read and decompressed.
- CPU spent deserializing and inspecting documents.
- Latency on high-traffic list requests.

Yet **covering indexes do not solve every form of read amplification**. If a query scans 500,000 index entries to return 20 rows because filters lack selectivity, huge work still occurs.

### 14.2. Write Amplification

Adding fields to an index forces mutations on those fields to update index entries. Costs include:

- Inserting entries on record creation.
- Updating entries whenever an indexed field changes.
- Deleting or tombstoning entries on record deletion.
- Additional storage and replication traffic.
- Compaction/merging and index maintenance overhead.
- Initial index builds and backfills.

In LSM-based engines, index mutations generate extra I/O through writes and compaction. In managed services, the cost may appear in provisioned capacity, billing, or index storage rather than raw disk IOPS.

### 14.3. Illustrative Arithmetic Example

Suppose a table holds **5 million** orders. Adding two included fields adds **48 logical bytes per index entry** in a sample measurement.

Theoretical size increase before overhead:

\[
5{,}000{,}000 \times 48
=
240{,}000{,}000\ \text{bytes}
\]

That is roughly **240 MB** decimal, excluding:

- Key metadata and index tree structures.
- Compression and block padding.
- Replication.
- Multi-region index copies.
- Logs, backups, and snapshots.
- Temporary versions during compaction or index builds.

If 500,000 updates per hour touch those two fields, factor in **500,000 logical index maintenance operations per hour** per engine mechanics (not necessarily 500,000 raw disk writes).

The decision question: is that extra write/storage cost worth saving millions of base fetches per day?

### 14.4. A Rough Evaluation Heuristic

An intuitive framing:

\[
Benefit_{\text{read/day}}
\approx
Q_{\text{list/day}}
\times
C_{\text{base fetch saved/query}}
\]

\[
Cost_{\text{write/day}}
\approx
W_{\text{index-affecting/day}}
\times
C_{\text{index maintenance/write}}
\]

Add storage and operational complexity, then **measure** against real workloads.

Do not force everything into a dollar formula if you lack real unit costs/metrics from your system. What matters most may be p99 latency, throughput, memory footprint, or stability under peak load.

## 15. Index Selectivity and Filter Ordering

Suppose there are 10 million orders:

- 9.5 million have `status = PAID`.
- 500,000 have `status = PENDING`.
- One large tenant owns 50% of the data.
- Thousands of smaller tenants share the rest.

If an index is keyed only by `status`, `status = PAID` has low selectivity. Fetching tenant T17's 20 newest orders may inspect and discard huge numbers of entries unless the index supports tenant and ordering properly.

A compound index starting with `tenantId`, `status`, and `createdAt` narrows directly when the tenant is known.

However:

- If one tenant is massive, long-history scans can still cover huge ranges.
- If sort order disagrees with index order, the planner may perform an in-memory sort.
- If a filter field is missing from the index, covering breaks.
- If deep pagination is needed, design seek/cursor mechanics.
- If tenant sizes are heavily skewed, watch for hot partitions or hot shards.

**Covering eliminates extra base-record fetches**, while **selectivity** and **index ordering** minimize **how many entries must be scanned**. Optimize both.

## 16. Covering Indexes and Stable Pagination

List screens typically paginate chronologically:

```text
ORDER BY createdAt DESC, orderId DESC
LIMIT 20
```

To avoid skipping records with identical timestamps, include a unique tie-breaker `orderId`. With keyset pagination, the cursor stores:

```json
{
  "createdAt": "2026-11-14T09:30:00.000Z",
  "orderId": "O101"
}
```

Logical next-page condition:

```text
WHERE tenantId = t17
  AND status = PAID
  AND (
       createdAt < cursor.createdAt
       OR (
            createdAt = cursor.createdAt
            AND orderId < cursor.orderId
          )
      )
ORDER BY createdAt DESC, orderId DESC
LIMIT 20
```

A covering index should support **seek conditions, sort order, and projection together**. Covering only the returned fields while missing cursor keys or core filters forces extra work.

### 16.1. Covering Does Not Make Mutable Pagination Consistent

If an order changes `status` from `PAID` to `REFUNDED` between two pages, the result set shifts. If sorted by `updatedAt`, an item can jump past the cursor.

A covering index **does not freeze a snapshot** or automatically guarantee each item appears exactly once when filter/sort attributes mutate. Choose an appropriate pagination contract: live, keyset on immutable sort keys, high-water marks, or snapshot/materialized results.

### 16.2. Indexes Grow When Adding Tie-Breakers and Included Fields

If one list uses only:

```text
tenantId, createdAt, orderId
```

while another also needs `status`, `currency`, `sellerId`, and `shippingCity`, combining everything into one index is not always optimal. Balance query frequency, index size, and total index count.

## 17. Consistency: Index Reads Can Be Fresher or Staler Than Base Records

A covering index skips the base-record fetch—yet sometimes that fetch was previously reading **newer** data from the primary record. The exact behavior depends on database architecture.

### 17.1. Indexes Maintained Transactionally or Synchronously in the Engine

In some engines, indexes and base records are updated consistently under engine transaction/index guarantees. A covered query then reflects the corresponding snapshot or read concern.

Yet **never assume every index in every NoSQL database shares these semantics**.

### 17.2. Asynchronously Updated Indexes

In GSIs or eventually consistent projection services:

```text
t0: Base item status=PENDING
t1: Base item updated to PAID
t2: Index query still sees old value or missing entry
t3: Index catches up; query sees PAID
```

When the UI expects immediate confirmation after writing, plan how to handle transient states:

- Read the base item by ID with appropriate consistency.
- Display optimistic UI with a confirming state.
- Avoid relying on eventually consistent indexes for strict invariants.
- Use workflows showing pending state until projections catch up.
- Redesign read paths if read-your-writes SLAs are mandatory.

### 17.3. Never Use Summary Indexes Blindly for Critical Business Decisions

Order fulfillment example:

> "Allow warehouse release if an index entry shows `available > 0`."

If the index is a lagging projection, it can show stale inventory. Inventory invariants must be enforced via conditional writes or transactions at the **authoritative data source**, never solely from a covered list view.

A covering index optimizes reads; **it does not replace invariant enforcement**.

## 18. Sensitive Data and Access Control When Adding Fields to Indexes

Adding `email`, `phoneNumber`, or `shippingAddress` to an index creates extra copies of sensitive data across storage, logs/backups, or separately operated index systems.

Ask:

- Does the UI genuinely need that field on the list view?
- Can a masked or tokenized value be stored instead?
- Does the index share proper encryption, access controls, and backup hygiene?
- When records are deleted or anonymized, how does index lifecycle track it?
- How long do index snapshots/backups retain old values?
- Could a list API inadvertently expose more fields than a user is authorized to view?
- If search/read models live in another service, who enforces authorization?

**Query projection is not an authorization mechanism.** A developer can modify a query projection or hit another read path; enforce authorization explicitly and scope queries by tenant/role.

### 18.1. Index-Only Reads vs Authorization Based on Base Document Fields

If access permissions depend on a field or relationship **absent from the index**, the query may have to fetch base records or evaluate policy via another service.

Never skip permission checks just to preserve `totalDocsExamined = 0`. To optimize safely, you can either include **safe authorization attributes** in the index or design a dedicated authorization check; when roles change while an index lags, assess data exposure risks carefully.

### 18.2. Indexes Can Have Different Retention From Source Data

After a source document is deleted, indexes, search copies, or backups may retain older values temporarily depending on engine and settings. Database-managed secondary indexes normally track deletes per engine contract; application-managed projections require explicit delete events, retries, and reconciliation.

Before putting sensitive data into an index, verify **the lifecycle of the index itself**, not only the base table.

## 19. Deletions, TTLs, and Schema Evolution

### 19.1. TTL

In TTL-enabled systems, expired records disappear from primary reads per product semantics. Related indexes are cleaned logically/physically via engine mechanisms.

If an application maintains a separate read-model table, base-record TTL **does not automatically expire entries across every derived copy**. Design:

- Consistent expiration timestamps.
- Delete propagation events or background cleanup jobs.
- Tombstone records to prevent late events from resurrecting expired data.
- Reconciliation between source and projections.
- Aligned backup/retention policies for indexes and snapshots.

### 19.2. Schema Evolution

Changing `totalMinor` from string to number, or changing monetary units, may require rebuilding indexes and migrating data. A covering index holding all fields with mismatched types or semantics is dangerous.

When introducing a new index version:

1. Define exact field schema and semantics (e.g., money in minor units plus separate currency).
2. Create and backfill the new index or read model.
3. Update writers for both source and projections per contract.
4. Verify legacy records are interpreted safely.
5. Switch readers to the new path.
6. Monitor errors, retain a rollback plan, and drop the old index once unused.

Never merely rename an index when field semantics change.

### 19.3. Adding One Small Field to an Index on a Large Table Is Not a "Minor" Operational Change

On collections with billions of records, building a new index consumes substantial time, I/O, disk, and can cause contention. Plan temporary storage, backfill throttling, cluster headroom, and phased rollout.

Never drop the old index the instant a DDL command returns; verify build completion, query plans, and active reader dependencies first.

## 20. Hybrid Read Path: Cover the List, Fetch Details on Demand

A common architecture:

```mermaid
flowchart TD
    UI["Orders Screen"] --> LIST["API /orders?status=PAID"]
    LIST --> COVER["Covering index / projection table"]
    COVER --> CARDS["Return 20 order summaries"]
    CARDS --> CLICK{"User opens details?"}
    CLICK -->|No| DONE["No base document fetch needed"]
    CLICK -->|Yes| GET["GET /orders/:id"]
    GET --> BASE["Read full source document"]
    BASE --> DETAIL["Return authorized details"]
```

This split gives two advantages:

- High-frequency list queries stay compact and fast.
- Completeness, strict authorization, and rare fields are served on the ID-based detail path.

Still, define a clear contract for the list API: how stale status can be, what happens if detail amounts differ from list summaries, and whether a "syncing" indicator is warranted.

### 20.1. Application Summary Tables Differ From Automatic Covering Indexes

With a query table:

```json
{
  "tenantId": "t17",
  "bucketDay": "2026-11-14",
  "orderId": "O101",
  "createdAt": "2026-11-14T09:30:00Z",
  "status": "PAID",
  "totalMinor": 250000,
  "currency": "VND"
}
```

updates to `status`, `totalMinor`, and order deletions must synchronize across tables via the chosen mechanism.

Engine-managed indexes and application-managed summary tables both **hold enough data to satisfy reads**, yet differ sharply in **ownership of update logic, consistency, migrations, and recovery**.

## 21. Benchmarking: Never Compare Only a Single Isolated Query Run

A credible evaluation compares at least two configurations:

- **A:** filter/sort index requiring base-record fetches for returned fields.
- **B:** covering index for the same query.

### 21.1. Keep Experimental Conditions Controlled

- Identical dataset, tenant distribution, and status mix.
- Identical query shape, filters, sort, page size, and consistency level.
- Identical network/client path, returning the exact same response fields.
- Measure both warm and cold caches where possible.
- Include concurrent write/update traffic matching production workloads.
- Mix large and small documents rather than testing on a few hundred tiny records.
- Capture latency percentiles plus total CPU, I/O, and storage.
- Inspect execution plans: did base-document fetches truly disappear?

### 21.2. Illustrative Measurement Table

| Metric | Option A | Option B | Interpretation |
|---|---:|---:|---|
| `nReturned` | 20 | 20 | Identical result count |
| Keys examined | 21 | 21 | Similar index scan in example |
| Docs examined | 20 | 0 | B can run as a covered query |
| Query p95 | Measure | Measure | Never guess from `docsExamined` alone |
| Index size | Measure | Measure | B is typically larger |
| Write p95 | Measure | Measure | B may raise maintenance cost |
| CPU / index build | Measure | Measure | Factor rollout cost for B |
| Replica / index lag | Per product | Per product | Consistency trade-off if access paths differ |

The values 20/21/0 are **illustrative plan assumptions**, not real benchmark results.

### 21.3. Covered Queries That Still Scan Far Too Many Entries

If a plan reports:

```text
nReturned = 20
totalKeysExamined = 500000
totalDocsExamined = 0
```

the query skips document fetches yet still scans a huge slice of the index. You may need:

- Better key design for filter selectivity.
- Aligned index sort ordering.
- Moving post-scan filters into key/partition/compound prefixes.
- Time-range limits or time bucketing.
- A read model tailored to a different access pattern.
- Keyset pagination so pages do not re-scan from the start.

**Zero base fetches is not the sole measure of a good index.**

### 21.4. Queries Already Hot in Cache

If most base documents reside in memory and the list runs 10 times a day, a covering index may offer negligible savings while taxing millions of writes. Always evaluate across **the whole system workload**, not one sample query.

## 22. Index Design Decision Process

Start from actual queries, not a list of every schema field.

```mermaid
flowchart TD
    A["Pick critical API/list query"] --> B["Specify filter + sort + projection"]
    B --> C["Identify unique tie-breaker / partition key"]
    C --> D["Inspect current indexes and execution plan"]
    D --> E{"Are base fetches expensive?"}
    E -->|No| F["Keep current index and monitor"]
    E -->|Yes| G["Propose index containing only needed fields"]
    G --> H["Estimate storage + update cost + consistency"]
    H --> I["Create in test / canary environment"]
    I --> J["Measure docs fetched, index scan, p95/p99, writes"]
    J --> K{"Do trade-offs meet targets?"}
    K -->|Yes| L["Roll out with monitoring"]
    K -->|No| M["Choose another index or read model"]
```

### Step 1 — Write the Query as a Contract

Example:

```yaml
api: GET /orders
filters:
  tenantId: required
  status: PAID
sort:
  - createdAt: DESC
  - orderId: DESC
projection:
  - orderId
  - createdAt
  - totalMinor
  - currency
pagination:
  method: keyset
page_size: 20
consistency:
  list: eventual_is_acceptable
  details: verify_against_authoritative_record
```

This is an application contract template, not a database config. Consistency rules must come from domain requirements.

### Step 2 — Define Candidate Indexes

Specify:

- Equality and partition-scoping fields.
- Sort fields and directions.
- Unique tie-breaker key for pagination.
- Fields included **solely for output projection**.
- Any sensitive, large, or volatile fields.
- Whether the index can execute the query without base fetches.

### Step 3 — Diagnose Operational Bottlenecks First

If a query is slow because of:

- Unselective filters → fix key/filter design.
- Sort mismatch → align index order.
- Expensive base fetches → evaluate covering.
- Oversized responses → trim projection or page size.
- Replica/index lag → review consistency path.
- Hot partitions → review key distribution.
- Multi-table backend joins → consider a read model.
- Real-time UI needs → eventual indexes may be unsuitable regardless of speed.

Target the true root cause before adding indexes.

### Step 4 — Roll Out With Rollback Readiness

- Inventory queries using existing indexes.
- Build the new index and monitor build progress.
- Run `explain` and benchmarks.
- Add query-shape monitoring.
- Canary traffic if supported by the architecture.
- Switch readers to the new path.
- Keep the old index during a planned rollback window.
- Drop the old index only after confirming zero remaining dependencies.

## 23. Common Mistakes

| Mistake | Consequence | Proper approach |
|---|---|---|
| "Having an index makes it a covered query" | Base documents are still fetched | Inspect execution plans and docs examined |
| "Query projection returns 4 fields so DB reads only 4 fields" | Confuses network payload with storage reads | Distinguish query projection from index projection |
| Forgetting implicit `_id` or system keys | Breaks index coverage | Account for every required field |
| Including return fields while omitting filters/sorts | Forces extra scans, fetches, or sorts | Design around the complete query shape |
| Indexing low-selectivity `status` alone | Traverses huge entry ranges | Include tenant and aligned sort keys |
| Adding every large field into an index | Index bloat and slow writes | Include only small, frequent fields |
| Assuming MongoDB has RDBMS-style `INCLUDE` | Wrong syntax or key-size assumptions | Understand MongoDB compound index keys |
| Assuming a DynamoDB GSI fetches unprojected attributes | API rejects or omits attributes | Choose proper projection or follow-up `GetItem` |
| Confusing GSI and LSI behavior | Misunderstands non-projected fetches and consistency | Read each index type's contract |
| "Covering = strong consistency" | Stale projections drive business decisions | Define consistency and authoritative read paths |
| Maintaining denormalized tables without sync discipline | Drifting summary copies | Use transactions/events/idempotency/reconciliation |
| Using summary indexes for inventory decisions | Races or overselling from stale data | Conditional writes on the authoritative source |
| Optimizing only `docsExamined`, ignoring `keysExamined` | Wide index scans remain slow | Measure selectivity and full plan metrics |
| Creating large indexes before measuring workloads | Wastes storage and write capacity | Benchmark/canary and monitor writes |
| Ignoring index security | Duplicates sensitive fields unchecked | Data minimization and access controls |
| Neglecting TTL/deletion sync | Stale data lingers in index/projection copies | Align lifecycle, retention, and repair jobs |
| Dropping old indexes immediately after creating new ones | Breaks legacy readers or rare queries | Controlled expand–migrate–contract rollout |
| Using covering indexes to "fix" mutable pagination | Duplicates/skips persist when sort/filter fields change | Use keyset/snapshots per contract |
| Skipping peak-write benchmarks | Index builds/updates cause write contention | Benchmark under realistic write concurrency |

## 24. Practice Exercises

### Exercise 1 — Distinguishing Index Scans From Covered Queries

Given document:

```json
{
  "_id": "O101",
  "tenantId": "t17",
  "status": "PAID",
  "createdAt": "2026-11-14T09:30:00Z",
  "totalMinor": 250000,
  "currency": "VND",
  "shippingAddress": { "city": "Hanoi" }
}
```

Index:

```text
(tenantId, status, createdAt)
```

Query:

```text
WHERE tenantId=t17 AND status=PAID
ORDER BY createdAt DESC
RETURN _id, createdAt, totalMinor, currency
```

**Tasks:**

1. Which fields can the current index locate or sort on?
2. Why is the query not covered yet?
3. Which fields should be considered for adding to the index?
4. If the response drops `currency`, how does that change covering requirements?

**Hint:** Missing `_id` per MongoDB secondary index contract, plus `totalMinor` and `currency`. Adding needed query fields can enable coverage, though you must still verify index size and semantics rather than guessing from field sets alone.

### Exercise 2 — MongoDB `explain`

Suppose two plans for the same query report:

```text
Plan A:
  nReturned = 20
  totalKeysExamined = 21
  totalDocsExamined = 20

Plan B:
  nReturned = 20
  totalKeysExamined = 21
  totalDocsExamined = 0
```

**Task:** Explain why B is a covered-query candidate and list three reasons you still cannot conclude B is always faster than A.

**Hint:** B avoids base document fetches in the measured plan; however, the wider index may be larger, A's base docs may sit hot in cache, B increases write/storage overhead, and actual latency depends on resources and concurrent load.

### Exercise 3 — DynamoDB GSI Projection

A GSI is keyed to query orders by tenant and status with `KEYS_ONLY` projection. The UI needs `orderId`, `createdAt`, `totalMinor`, and `currency`.

**Tasks:**

1. If `createdAt` is in the sort key, which fields are already present as keys?
2. If `totalMinor` and `currency` are unprojected, can a GSI query fetch them automatically?
3. Should you choose `INCLUDE` or `ALL` if documents contain many fields unnecessary for lists?
4. Right after an order changes status, does the GSI guarantee reading the new status immediately?

**Hint:** GSI keys and base-table keys are present per projection contract; unprojected fields are not fetched automatically by a GSI query. `INCLUDE` is worth evaluating for a few small attributes. GSIs are eventually consistent.

### Exercise 4 — Designing Indexes for Three APIs

APIs:

```text
A: list PAID orders by tenant, newest first
B: list orders by customer, newest first
C: get full order by ID
```

**Task:** Propose a reasonable set of access paths and explain why a single index rarely optimizes all three.

**Hint:** A filters tenant/status and sorts by time; B needs customer key; C reads the full document directly by ID. C retrieves one record, so covering is usually unnecessary.

### Exercise 5 — Storage Overhead

An index has 8 million entries. Adding three included fields increases entry size by **64 logical bytes** on average.

**Task:** Estimate raw logical growth before overhead/replication and list additional factors that must be measured.

**Hint:**

\[
8{,}000{,}000 \times 64
=
512{,}000{,}000\ \text{bytes}
\]

Roughly **512 MB logical**. Physical disk usage depends on encoding, compression, metadata, replication, index layout, backups, and field mutations.

### Exercise 6 — Covered Query Still Slow

A query returns 20 rows with:

```text
totalDocsExamined = 0
totalKeysExamined = 700000
```

**Question:** What remains unoptimized? Which parts of the key/filter/sort should you inspect?

**Hint:** Base fetches are gone, yet index scanning is huge. Check selectivity, equality prefixes, ranges, sort alignment, tenant partitioning, sparse/partial indexes, or whether a different query table fits better.

### Exercise 7 — Correctness vs Speed

A screen displays `availableStock` from a GSI/projection. A customer purchases a product with only 1 unit left in stock.

**Task:** Explain why the order confirmation path must not rely solely on the index, and propose a write mechanism preventing overselling.

**Hint:** Projections can lag and two requests can read the same stale stock count. Use conditional atomic updates/transactions on the authoritative source plus order idempotency; use the index solely for display.

### Exercise 8 — Schema Changes and Data Deletion

A covering index stores `emailMasked` for buyers. The application changes its masking format and must honor personal data deletion requests.

**Task:** Propose a plan for index evolution and data lifecycle management.

**Hint:** Version the schema/projection, backfill, canary, verify masking policy, propagate deletes/TTLs, audit index snapshots/backups, retire the old index per policy, and prevent PII leaks on list endpoints.

## 25. Checklist Before Choosing a Covering/Projection Index

### Query

- [ ] Is there a **concrete access pattern** with clear filters, sort, limit, and projection?
- [ ] Is the query frequent enough, or are base fetches expensive enough, to justify it?
- [ ] Are tenant/authorization filters enforced on every read path?
- [ ] Does sorting include a unique tie-breaker when pagination is needed?
- [ ] Are query fields consistent in data types and units?

### Index

- [ ] Are equality prefixes, sorts, and ranges ordered properly for the engine?
- [ ] Are all returned, filtered, cursor, and key fields covered?
- [ ] Are there array, null, expression, or sharding limitations on coverage?
- [ ] Has the execution plan confirmed base-record fetches are eliminated?
- [ ] For GSI/LSI, are projection behavior and unprojected-field rules understood?

### Cost and Consistency

- [ ] Have index size and storage growth been estimated/measured?
- [ ] Have write latency, mutation rates, and index maintenance costs been measured?
- [ ] Are replication/index lag and scan consistency understood?
- [ ] Are eventually consistent list views separated from strongly consistent business decisions?
- [ ] Are deletion, TTL, and backup policies aligned across the index/projection?
- [ ] Are sensitive fields and index read permissions controlled?

### Rollout and Measurement

- [ ] Was it benchmarked with large datasets, tenant skew, and realistic traffic?
- [ ] Were keys examined, docs fetched, and p95/p99 latency measured?
- [ ] Are index builds/backfills monitored with a rollback plan?
- [ ] Were legacy read paths verified before dropping old indexes?
- [ ] Is there proof the new index improves **the full workload**, not just a single test query?

## 26. Official References

When applying these patterns to a specific product, consult documentation for your **exact version, index configuration, consistency mode, and query planner**:

- [MongoDB Query Optimization](https://www.mongodb.com/docs/manual/core/query-optimization/) — covered queries, index scans, compound indexes, projections, and query plans.
- [MongoDB Explain Results](https://www.mongodb.com/docs/manual/reference/explain-results/) — `totalKeysExamined`, `totalDocsExamined`, winning plans, and version-specific behavior.
- [MongoDB Compound Indexes](https://www.mongodb.com/docs/manual/core/indexes/index-types/index-compound/) — field ordering, index prefixes, and query patterns.
- [Amazon DynamoDB Secondary Indexes](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/SecondaryIndexes.html) — GSI/LSI, projected attributes, and query behavior.
- [DynamoDB GSI](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/GSI.html) — eventual consistency and index projection.
- [DynamoDB LSI](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/LSI.html) — projected/non-projected attributes and base-table fetches.
- [Couchbase SQL++ Indexes](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html) — GSIs, covering indexes, and SQL++.
- [Couchbase Query EXPLAIN](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/explain.html) — index scans, covers, Fetch, and plans.
- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — data modeling, materialized views, indexes, and CQL query semantics.
- [Google Cloud Bigtable Schema Design](https://cloud.google.com/bigtable/docs/schema-design) — row keys, column families, and read-path optimization.
- [Elasticsearch Search Fields](https://www.elastic.co/guide/en/elasticsearch/reference/current/search-fields.html) — source filtering, stored fields, and docvalue fields.
- [Redis Documentation](https://redis.io/docs/latest/) — application-built indexes/read models, sorted sets, and key–value access.

Documentation evolves across versions. Features sharing the name "covering index" across two products do not necessarily share **syntax, semantics, isolation, cost, or operational behavior**.

## 27. Conclusion

**A covering/projection index brings the values needed by a frequent query directly onto the query's access path.** When an index holds all filter predicates, sort keys, and returned fields, the engine can avoid a separate base-record/document fetch, cutting read work on large list screens.

Yet covering indexes are no silver bullet. Wider indexes consume more storage and amplify write maintenance; queries can still scan excessive index entries; projected data may lag behind source writes; and authorization, TTLs, schema migrations, pagination, and business invariants still demand dedicated mechanisms.

Good design does not begin by asking **"how many fields should I add to the index?"** It begins by asking **"which queries are performing unnecessary base-record reads, which exact fields are needed for output, and is avoiding those fetches worth the index maintenance cost?"** Only when answered with execution plans, realistic workloads, and empirical measurements does a covering/projection index decision become reliable.
