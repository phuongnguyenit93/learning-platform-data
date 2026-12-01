# Index Write, Storage, and Rebuild Costs

## 1. Why Do Indexes Speed Up Reads Yet Never Come Free?

A NoSQL system can serve primary-key lookups very efficiently. However, when a product adds requirements to read by status, creation date, name, tags, or other attributes, developers typically add **indexes** to avoid scanning too many records.

For example, a sales application needs:

> Fetch the 20 newest `PAID` orders for customer C42 in tenant T7.

Without a matching access path, the system may have to inspect a huge set of orders, filter, and sort. A compound index or query-driven read table narrows reads down to a tiny key range. In return, whenever new orders are created, statuses mutate, or records are deleted, the system must **update both the primary data and all affected index structures**.

An index also consumes storage. During crash recovery, adding an index over existing data, changing schemas, or replacing an outdated index, the system may have to **re-scan many millions of records to build the index**. That work competes for CPU, I/O, RAM, and write throughput against live traffic.

Therefore, the design question is never merely:

- "Which index makes this query fastest?"

It must also be:

- "Which indexes must every write maintain?"
- "How many bytes, I/O ops, memory, and write capacity does the index consume?"
- "If data grows 10x, will this index still hold up?"
- "How will creating or rebuilding the index affect the live system?"
- "If a build fails or drifts out of sync with the source, how do we recover?"
- "When retiring an index, how can we be sure no read path still relies on it?"

This lesson situates indexing across the full **CRUD, operations, and schema evolution** lifecycle, rather than treating it purely as a read-side optimization for `SELECT` or `find()`.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **write-time index maintenance costs**, **long-term storage costs**, and **build/rebuild costs**.
2. Explain write amplification at both the data-model layer and storage-engine layer.
3. Compare compound, partial, multikey, secondary, GSI, SAI, inverted indexes, and query-driven read models.
4. Interpret signals from MongoDB, DynamoDB, and Cassandra to weigh index benefits against costs.
5. Build an index rollout/replacement plan with backfill, verification, cutover, and rollback phases.
6. Identify invariants around uniqueness, concurrent mutations, authorization, and consistency.
7. Build measurement matrices, estimate storage footprints, and practice keep/drop decisions.

---

## 2. Visualizing an Index: A Secondary Access Path to Data

Suppose the `orders` collection stores:

~~~json
{
  "_id": "order-1001",
  "tenantId": "tenant-7",
  "customerId": "customer-42",
  "status": "PAID",
  "createdAt": "2026-11-14T08:15:27Z",
  "totalVnd": 1050000
}
~~~

To query by `customerId` and time, a logical index can be visualized as:

~~~text
Index key                               Pointer / reference
------------------------------------------------------------------
(tenant-7, customer-42, 2026-11-14) -> order-1001
(tenant-7, customer-42, 2026-11-13) -> order-0999
(tenant-7, customer-88, 2026-11-12) -> order-0990
...
~~~

The DBMS can seek an index range and read only matching documents instead of scanning the whole collection.

However, **an index is a maintained structure**, not a free lookup table appearing out of thin air:

~~~mermaid
flowchart LR
    App["App writes Order"] --> Source["Source data"]
    App --> I1["Index customer + date"]
    App --> I2["Index status + date"]
    App --> I3["Index search / tags"]
    Source --> Storage["Data, logs, replicas"]
    I1 --> Cost["CPU, I/O, RAM, storage"]
    I2 --> Cost
    I3 --> Cost
~~~

This diagram shows logical impact. In many DBMSs, the application issues **one** write command and the engine updates internal indexes automatically, rather than the application sending three separate writes.

### 2.1. Primary Keys vs Secondary Access Paths

Distinguish:

- **Primary key / source identifier:** typically used for direct record lookups.
- **Secondary index:** an alternate read path built from one or more attributes.
- **Composite/compound index:** an ordered index across multiple fields.
- **Materialized view or read model:** a separately structured copy, sometimes with its own indexes and sync pipeline.
- **Search / inverted index:** structure for full-text search or value-to-document-set lookups.

Not every DBMS organizes primary keys and secondary indexes identically. Some co-locate secondary indexes on each data node; others distribute global secondary indexes as independent structures. Thus **two indexes with the same generic name can carry vastly different cost profiles**.

### 2.2. An Index Does Not Alter Source Data Semantics

An index `(tenantId, customerId, createdAt)` does not:

- Replace tenant authorization checks.
- Automatically make data consistent across collections.
- Guarantee a record still exists if the source was deleted.
- Force queries to pick that index.
- Solve every filter, sort, or pagination variant.

Indexes create an **access path**; business correctness must still be engineered explicitly.

## 3. Three Cost Categories of an Index

| Cost category | What incurs work? | How to measure? |
|---|---|---|
| **Steady-state writes** | Inserts, updates, deletes must maintain index entries | Write latency p95/p99, throughput, write capacity, compaction |
| **Long-term storage** | Keys, pointers, metadata, replicas, backups, and related logs | Index bytes, disk utilization, storage growth |
| **Creation / rebuilds** | Source scans, sort/build, backfill, change catch-up, verification | Build duration, scan bytes, CPU/I/O, lag, errors |

These costs also introduce **operational complexity**: monitoring unused indexes, schema migrations, handling uniqueness conflicts, recovering out-of-sync indexes, and deciding when old indexes can safely be dropped.

### 3.1. Read Benefits Should Also Be Quantified

An index is worth keeping only if it speeds up high-value queries sufficiently or enforces a mandatory constraint.

Document it concretely:

~~~text
Q2: Customer's 20 newest orders
Filter: tenantId, customerId, status
Sort: createdAt DESC, _id DESC
Request share: 35% of read traffic
Target: p95 under 120 ms
Before/after results: must be measured
~~~

Never simply write "index improves read performance": the payoff of an index on 100,000 records differs radically from 100 million records, and depends heavily on hot vs cold customer distributions.

---

## 4. Write Cost: Inserts, Updates, and Deletes Impact Differently

### 4.1. Insert

Suppose a collection has three secondary indexes. Inserting an Order involves:

~~~text
1. Write the Order document.
2. Maintain index A on customerId + createdAt.
3. Maintain index B on tenantId + status.
4. Maintain index C on a search attribute.
5. Perform engine logging/replication/compaction.
~~~

This represents internal work, not application call count. An index may skip adding an entry if a partial index filter fails or the document omits the indexed attribute under engine rules.

### 4.2. Updating an Unindexed Field

Suppose you update only `internalNote`, and no index includes it. The engine still updates the base document and storage structures, yet **may not need to modify secondary index keys** if indexed values remain unchanged.

Still, never assume zero overhead: document rewrites, write-ahead logs, versioning, or storage layouts can still incur I/O.

### 4.3. Updating an Indexed Field

Transitioning:

~~~text
status: PENDING -> PAID
~~~

If `status` sits inside a compound index, the old index entry must be removed or invalidated and a new entry inserted/updated per engine mechanics. In a status-keyed projection, the record may even move between key groups.

In LSM-tree engines, mutations typically write new entries and tombstones processed later during compaction. In B-tree-like structures, the engine modifies index pages/trees. Physical details depend on the product.

### 4.4. Delete

When deleting a document, secondary indexes must stop returning it as live data. The engine must remove or tombstone matching index entries.

A bulk delete can trigger:

- Massive index entry mutations.
- Heavy tombstone creation and future cleanup work.
- Replication and log pressure.
- I/O contention against live read/write traffic.
- Cost to locate records matching the delete filter.

**Adding indexes does not always make DELETEs faster**: an index helps locate target records, yet every deleted record requires maintaining more structures.

### 4.5. Updates Changing Projected Fields Without Changing Keys

A global secondary index or read model may store `totalVnd` as a projected attribute to avoid source fetches. Even when the index key stays identical, mutating `totalVnd` still triggers index projection updates.

Distinguish:

- **Key attributes:** determine index placement and sort order.
- **Projected/included attributes:** stored alongside keys so queries skip base fetches.
- **Unindexed attributes:** absent from the index under consideration.

Projection choices affect write cost and storage, not merely response payloads.

---

## 5. Write Amplification: Extra Work Per Business Mutation

**Write amplification** has two layers that must be separated.

### 5.1. Data-Model-Level Write Amplification

A single "create order" call may trigger:

~~~text
1 source document
1 item in orders_by_customer
1 item in orders_by_status
1 audit record
1 event/outbox row
~~~

These are multiple **logical writes** produced by application logic or projection pipelines.

If updating an Order changes its status, it may require:

~~~text
Update source
Delete item from old status group
Insert item into new status group
Update customer projection
Emit event
~~~

This cost exists even if none of the tables carry secondary indexes.

### 5.2. Storage-Engine-Level Write Amplification

A single logical DBMS write can trigger:

- Write-ahead / commit log appends.
- Primary and secondary index maintenance.
- Replication.
- Flushing memtables into SSTables.
- Compaction or page/index merges.
- Periodic snapshots and backups.

Never use a rigid rule like "3 indexes means exactly 4x I/O." Indexes differ in size, storage layout, compression, key cardinality, and update frequency; engines also differ in compaction and write optimizations.

### 5.3. Application-Layer Estimation Formula

Let:

- \(N_i\): business inserts per period.
- \(N_u\): business updates.
- \(N_d\): business deletes.
- \(a_i, a_u, a_d\): average logical writes generated per operation, including read models.

A rough model:

\[
W_{\mathrm{logical}}
= N_i a_i + N_u a_u + N_d a_d.
\]

Hypothetical example:

~~~text
Per day:
  100,000 inserts
   50,000 status updates
   10,000 deletes

Average logical writes:
  insert -> 3 logical writes
  update -> 4 logical writes
  delete -> 3 logical writes
~~~

Total:

\[
100000\times 3 + 50000\times 4 + 10000\times 3
= 530000\ \text{logical writes/day}.
\]

This is not a billed write-capacity unit or raw disk-byte figure. It highlights **model-driven synchronization overhead**, which must then be measured on the actual DBMS.

### 5.4. Tail Latency Matters More Than Averages

An index might add negligible average insert latency yet under peak load cause:

- Rising p99 write latency.
- Timeouts from disk pressure.
- Throttling when a GSI lacks write capacity.
- Replication or compaction lag.
- Contention on hot keys or hot index partitions.

Always compare read **and** write p95/p99 under the same workload, data distribution, and configuration.

---

## 6. Storage Cost: An Index Is More Than Field Length

An index can contain:

- Encoded or ordered key values.
- Identifiers/pointers to source documents.
- Tree, posting list, SSTable, or structural metadata.
- Multiple copies via replication.
- Transient data during builds and compaction.
- Version metadata or tombstones.
- Projected/included attributes.
- Copies inside snapshots, backups, and staging storage.

Thus, index size **is never simply the sum of indexed field string lengths**.

### 6.1. Rough Estimation Formula

Let:

- \(N\): indexed document count.
- \(e\): average entries per document.
- \(s_e\): average logical bytes per entry (estimated key + pointer + metadata).
- \(r\): logical replica multiplier for rough sizing.

\[
S_{\text{index, logical}} \approx N \times e \times s_e.
\]

\[
S_{\text{copies, rough}} \approx r \times S_{\text{index, logical}}.
\]

This is strictly an initial estimate. Storage engines compress differently; page/SSTable layouts vary; backups, caches, and compaction overhead are not fully captured.

### 6.2. Quantitative Example

Suppose:

~~~text
20 million orders.
Each index entry averages an assumed 90 logical bytes.
Each document contributes one entry per index.
There are 2 secondary indexes.
~~~

Logical index size before physical engine overhead:

\[
20\,000\,000 \times 90 \times 2
= 3\,600\,000\,000\ \text{bytes}
\approx 3.6\ \text{GB}.
\]

If the system maintains three logical replicas of similar size, multiplying gives roughly **10.8 GB** before other factors.

**Never treat this number as an exact storage billing forecast.** Real indexes may take more or less space depending on compression, key encoding, entry fan-out, and engine structure.

### 6.3. Arrays and Multikey Indexes Multiply Entries

Example document:

~~~json
{
  "_id": "product-8",
  "tags": ["wireless", "mouse", "electronics", "sale"]
}
~~~

An index on `tags` can generate multiple index keys corresponding to array elements under MongoDB multikey semantics. A document with 40 tags consumes far more index resources than one with 2 tags.

Never assume "one document = one index entry" always holds. With array indexes, text/inverted indexes, or nested attribute sets, entry counts can be dramatically higher.

### 6.4. Projecting Many Fields Makes Indexes "Heavy"

In systems supporting covering/projections, extra fields can be stored inside an index to skip base-record lookups. That saves some read steps, while making:

- Entries larger.
- Indexes consume more storage and cache memory.
- Updates to projected fields trigger index writes.
- Backfills read and write more data.

A "covering index" that speeds up reads is not necessarily optimal overall when 90% of traffic is writes.

### 6.5. Costs Do Not Scale Strictly Linearly

Once indexes exceed available RAM, cache miss rates climb and latency degrades non-linearly relative to size. When workloads approach hardware or managed-service throughput ceilings, adding even one modest index can spike tail latency sharply.

Measure across multiple scales and load levels rather than extrapolating linearly from a tiny dataset.

---

## 7. Costs by Index Type

| Index type | Primary read benefit | Characteristic costs and risks |
|---|---|---|
| **Primary key** | Point lookup by ID | Baseline identity/key maintenance |
| **Compound index** | Filter + sort for specific query patterns | Longer keys; overlapping structures if APIs vary widely |
| **Partial/sparse index** | Indexes only conditional subset | Smaller, yet queries must align; updates add/remove entries on state flips |
| **Unique index** | Enforces uniqueness constraints | Build fails on existing duplicates; writes check conflicts |
| **Multikey/array index** | Element membership lookups | Multiple entries/doc; higher array-update overhead |
| **TTL index** | Time-based data expiration | Heavy delete volume; cleanup is asynchronous |
| **Global secondary index** | Alternate-key queries, independently partitioned | Backfill, eventual consistency, write capacity, projected storage |
| **Storage-attached secondary index** | Filtering non-primary columns per engine support | Maintenance, compaction, query/selectivity limits |
| **Inverted/text/search index** | Token/term search, full-text ranking | Large posting lists, mappings/analyzers, source sync |
| **Dedicated read model** | Deep optimization per access pattern | Write amplification, lag, backfill, pipeline operations |

**Two features both called "secondary index" can differ radically in guarantees, distribution, and transaction scope across DBMSs.** Never use a single summary table to declare one product "always faster."

## 8. MongoDB: Compound Indexes Impact Both Reads and Writes

Suppose `orders` stores timestamps as BSON Dates.

Application query:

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

Candidate index:

~~~javascript
db.orders.createIndex(
  {
    tenantId: 1,
    customerId: 1,
    status: 1,
    createdAt: -1,
    _id: -1
  },
  {
    name: "orders_tenant_customer_status_recent"
  }
);
~~~

### 8.1. How Does the Index Help Reads?

Equality predicates on `tenantId`, `customerId`, and `status` locate a relatively narrow range; `createdAt DESC, _id DESC` supplies ordering. If the planner selects this index and data distribution cooperates, scans shrink and in-memory sorting disappears.

This does not guarantee every query will always stay fast or that the planner will always choose this index: benchmark on representative datasets.

### 8.2. How Do Writes Pay for It?

Inserting a new Order updates the compound index. Changing `status` from `PENDING` to `PAID` changes the index key containing `status`. Deleting an Order removes or marks its corresponding index entry.

Conversely, updating an unindexed field like `internalComment` may avoid changing keys in this index, though rewriting the source document and logging still incur write costs.

### 8.3. One Index Does Not Serve Every Variant

Second query:

~~~javascript
db.orders.find({
  tenantId: "tenant-7",
  customerId: "customer-42"
})
.sort({ createdAt: -1, _id: -1 })
.limit(20);
~~~

Because the index above places `status` before `createdAt`, omitting the `status` filter breaks contiguous chronological ordering across statuses. You might need another index—only after weighing query frequency against extra write cost:

~~~javascript
db.orders.createIndex(
  {
    tenantId: 1,
    customerId: 1,
    createdAt: -1,
    _id: -1
  },
  {
    name: "orders_tenant_customer_recent"
  }
);
~~~

If both indexes remain, every insert maintains both. **Not every new query variant added to a product automatically deserves its own index.**

### 8.4. Measuring Benefit With `explain`

~~~javascript
db.orders.find(
  {
    tenantId: "tenant-7",
    customerId: "customer-42",
    status: "PAID"
  }
)
.sort({ createdAt: -1, _id: -1 })
.limit(20)
.explain("executionStats");
~~~

Inspect:

- `COLLSCAN` vs `IXSCAN`.
- Which index appears in `winningPlan`.
- `totalKeysExamined` and `totalDocsExamined`.
- Returned item count.
- Any expensive `SORT` stage or large document fetches.
- Latency and contention when testing "hot" customer distributions.

An `IXSCAN` scanning millions of keys can still be inadequate; merely seeing an index name in the plan is not proof of efficiency.

### 8.5. Checking Size and Usage

`mongosh` examples:

~~~javascript
db.orders.getIndexes();
db.orders.totalIndexSize();

db.orders.aggregate([
  { $indexStats: {} }
]);
~~~

`getIndexes()` lists declared indexes; `totalIndexSize()` reports total index size per engine metrics; `$indexStats` provides usage statistics.

Notes:

- Usage stats have their own scope and lifecycle, and reset across restarts or topology changes.
- "Zero observed usage" in a short window does not prove an index is useless: it may serve a month-end job, migration, or uniqueness enforcement.
- Size figures must be interpreted alongside compression, replicas, backups, and engine version.

---

## 9. MongoDB: Reducing Costs With Partial Indexes and Careful Array Design

### 9.1. Partial Index for a Heavily Read Subset

Suppose an API mostly queries recent `OPEN` orders, while the vast majority of orders are `CLOSED`.

~~~javascript
db.orders.createIndex(
  { tenantId: 1, createdAt: -1, _id: -1 },
  {
    name: "open_orders_recent",
    partialFilterExpression: { status: "OPEN" }
  }
);
~~~

A matching query:

~~~javascript
db.orders.find({
  tenantId: "tenant-7",
  status: "OPEN"
})
.sort({ createdAt: -1, _id: -1 })
.limit(50);
~~~

The index stores only documents matching the partial filter, shrinking entries compared to a full-collection index when `OPEN` is a small fraction.

Keep in mind:

- Queries must include predicates proving they lie inside the partial filter for safe planner use.
- Transitioning `OPEN -> CLOSED` removes the document from the index.
- Transitioning `CLOSED -> OPEN` inserts the document into the index.
- If the share of `OPEN` orders surges, the index grows too.
- A partial index cannot serve queries requesting all statuses.

**Storage savings can turn into extra write maintenance whenever documents enter or exit the indexed subset.**

### 9.2. Unique Indexes and Duplicate Data

For example, one normalized email per account **within a tenant**:

~~~javascript
db.users.createIndex(
  { tenantId: 1, normalizedEmail: 1 },
  {
    unique: true,
    name: "uniq_email_per_tenant"
  }
);
~~~

This index enforces pair uniqueness across the collection per MongoDB semantics. It does not validate that the email exists or that the user has tenant access.

If existing data already contains two documents sharing `(tenantId, normalizedEmail)`, creating the unique index fails. Never resolve this by blindly "deleting one to make the build pass" before understanding domain impact.

For fields that may be missing or `null`, inspect how unique indexes handle missing/`null` values and whether a partial unique index is warranted. A mis-scoped `unique` index can block valid writes while failing to enforce true domain rules.

### 9.3. Multikey Indexes on Array Fields

~~~json
{
  "_id": "product-8",
  "tags": ["wireless", "mouse", "sale"]
}
~~~

~~~javascript
db.products.createIndex({ tags: 1 });
~~~

When arrays grow long, one document generates many multikey entries. Updating large arrays or bulk-adding/removing tags increases index maintenance cost.

MongoDB also enforces rules on compound multikey indexes, particularly when multiple array fields appear in one document. Never create a compound index over two array fields without checking version constraints.

### 9.4. TTL Indexes Generate Delete Volume Too

~~~javascript
db.sessions.createIndex(
  { expiresAt: 1 },
  { expireAfterSeconds: 0 }
);
~~~

TTLs clean up expired sessions, yet deletions happen asynchronously. If 20 million sessions expire simultaneously after a campaign, background deletes and index maintenance can create heavy load.

TTLs are not a complete substitute for personal data erasure or backup policies. When adding a TTL index onto a collection already full of expired rows, anticipate a large initial wave of deletions.

---

## 10. DynamoDB: GSIs Make Write and Storage Costs Explicit

In DynamoDB, a table's primary key provides one primary lookup layout. **Global Secondary Indexes (GSIs)** enable querying by alternate keys.

Suppose table `Orders` has primary key `orderId`, while APIs frequently read orders by tenant, status, and time.

You can store attributes:

~~~json
{
  "orderId": "order-1001",
  "tenantStatus": "tenant-7#PAID",
  "createdAtOrder": "2026-11-14T08:15:27Z#order-1001",
  "totalVnd": 1050000
}
~~~

And define a logical GSI:

~~~text
GSI_TenantStatusCreatedAt

Partition key: tenantStatus
Sort key:      createdAtOrder
Projection:    attributes the API actually needs
~~~

### 10.1. Querying a GSI

AWS SDK for JavaScript v3 example:

~~~javascript
import { QueryCommand } from "@aws-sdk/lib-dynamodb";

const page = await client.send(new QueryCommand({
  TableName: "Orders",
  IndexName: "GSI_TenantStatusCreatedAt",
  KeyConditionExpression: "tenantStatus = :key",
  ExpressionAttributeValues: {
    ":key": "tenant-7#PAID"
  },
  ScanIndexForward: false,
  Limit: 20
}));

console.log(page.Items);
~~~

This snippet assumes `client` is a configured `DynamoDBDocumentClient`, the GSI is `ACTIVE`, and the projection includes required attributes. If an attribute is unprojected, a GSI query will not fetch it from the base table automatically.

### 10.2. Write Cost of GSIs

When an Order is inserted, matching GSI entries are maintained. When status transitions:

~~~text
tenant-7#PENDING -> tenant-7#PAID
~~~

the GSI partition key changes. Synchronizing the GSI can involve deleting the old entry and writing the new entry per service mechanics.

Metrics to track:

- Base-table write traffic.
- GSI write capacity / consumption.
- Size of projected GSI items.
- Update frequency on key or projected attributes.
- Table and GSI throttling.
- Query visibility lag after updates.

**Write pressure on a GSI can backpressure base-table writes** if GSI capacity cannot keep pace with mutations, depending on provisioned/on-demand capacity configuration.

### 10.3. GSIs Have Separate Read Consistency

DynamoDB GSIs support only **eventually consistent reads**, not strongly consistent reads like base-table reads. Right after a status change, querying the GSI may not show the Order in the new status group immediately.

For screens needing read-your-writes right after an update, read the base table by `orderId` or design UX acknowledging brief GSI lag.

This is a **correctness and UX cost**, not merely a few extra milliseconds.

### 10.4. Projection and Index Size

If the GSI only needs to display:

~~~text
orderId
createdAtOrder
status
totalVnd
~~~

there is no need to project full shipping addresses, line-item lists, and bulky metadata. Wide projections save follow-up source reads, yet bloat GSI storage and increase attribute maintenance.

Updating an attribute that lives only on the base table and is unprojected has a different GSI impact from mutating a GSI key attribute. Verify real metrics and service semantics.

### 10.5. Sparse GSIs

In DynamoDB, items missing the GSI's key attributes are omitted from the GSI. You can leverage this to index only items relevant to a particular read model.

However, adding or removing key attributes to move items into or out of a GSI still incurs update costs. Sparse GSIs pay off when the indexed subset is small, not as a free filter for arbitrary predicates.

### 10.6. GSIs and LSIs Are Not the Same

A **Local Secondary Index (LSI)** shares the base table's partition key with an alternate sort key, carries distinct limits, and must be declared at table creation time per DynamoDB rules. You cannot add an LSI later the way you add a GSI.

GSIs can be added to existing tables, yet creating one triggers an **initial backfill of existing data** consuming resources. Design upfront knowing which queries require LSIs and their item-collection size limits.

Never lump "secondary indexes" into one bucket assuming all options can be swapped freely in production later.

---

## 11. Cassandra: Primary Keys, Secondary Indexes, and LSM/Compaction Costs

Cassandra is engineered for fast reads by **partition key** and intra-partition clustering order. Choosing the right primary key for access patterns usually matters far more than slapping on indexes to patch unkeyed queries.

Sample table:

~~~sql
CREATE TABLE orders_by_tenant_month (
  tenant_id text,
  order_month text,
  order_id timeuuid,
  status text,
  total_vnd bigint,
  PRIMARY KEY ((tenant_id, order_month), order_id)
);
~~~

A favorable query:

~~~sql
SELECT order_id, status, total_vnd
FROM orders_by_tenant_month
WHERE tenant_id = 'tenant-7'
  AND order_month = '2026-11'
LIMIT 50;
~~~

If frequent filtering by `status` is needed, evaluate Cassandra secondary indexing per version capabilities or a dedicated query table.

### 11.1. Secondary Indexes Do Not Replace Partition Design

A cluster-wide query for all `PAID` orders without tenant/time scope can be very expensive even with a secondary index on `status`. Low selectivity, huge result sets, and distributed fan-out all weigh against it.

Frequent status queries often fit a dedicated read model:

~~~sql
CREATE TABLE orders_by_tenant_status_month (
  tenant_id text,
  status text,
  order_month text,
  created_at timestamp,
  order_id timeuuid,
  total_vnd bigint,
  PRIMARY KEY (
    (tenant_id, status, order_month),
    created_at,
    order_id
  )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id DESC
);
~~~

This table trades fast keyed reads for **duplicating data and maintaining an extra table** whenever orders are created or change status.

### 11.2. Storage-Attached Index (SAI)

In Cassandra versions/distributions supporting SAI, you can index non-primary-key columns. Illustrative SAI-compatible syntax:

~~~sql
CREATE CUSTOM INDEX IF NOT EXISTS
ON orders_by_tenant_month (status)
USING 'StorageAttachedIndex';
~~~

Verify SAI syntax and support against your exact Cassandra version and distribution; not all clusters share identical support.

SAI supports certain predicate filters without manually building a separate read table for every field. Still:

- Indexes consume storage.
- Writes and compaction incur index maintenance work.
- Efficiency depends on selectivity, partitioning, and query shape.
- It does not replace sound partition-key design for high-volume workloads.
- Building an index on existing data incurs backfill/build cost.

A query being syntactically permitted does not mean it executes efficiently across every data distribution.

### 11.3. LSM-Tree and Tombstone Costs

Cassandra appends writes to in-memory/on-disk structures and merges SSTables via compaction. Obsolete data and tombstones persist temporarily until physical compaction reclaims them.

Secondary indexes in this architecture tie into flushes, compaction, and data layout; never judge cost solely by counting CQL statements sent by the app.

If an indexed attribute mutates constantly, old and new index entries add storage and compaction pressure. On TTL-heavy or delete-heavy tables, monitor tombstones and read latency closely.

### 11.4. Query-Driven Read Tables Have Their Own Price

With `orders_by_tenant_status_month`, every `PENDING -> PAID` transition may require:

1. Updating status in the authoritative source.
2. Deleting the row from the `PENDING` partition in the read table.
3. Inserting the row into the `PAID` partition.
4. Handling retries and reconciliation if a step fails.

Never assume a multi-partition CQL batch behaves like a strongly isolated SQL transaction. **Read gains are bought with write amplification and consistency management.**

---

## 12. Inverted Indexes and Search Engines: Token Counts Are Costs Too

A search index typically maps **token/term → document list**.

Example:

~~~text
Term "nosql"       -> doc-1, doc-4, doc-9
Term "database"    -> doc-1, doc-2
Term "distributed" -> doc-2, doc-9
~~~

When documents are long or many fields are indexed, one document generates huge numbers of postings. Full-text indexes can grow large, and their update costs differ sharply from standard B-tree compound indexes.

### 12.1. When Documents Mutate

If an article updates its title or body:

- New text must be tokenized by the analyzer.
- Old posting entries must be invalidated/removed per engine mechanics.
- Segments may require refreshes and merges.
- Updates may not appear immediately in search results due to refresh intervals or async sync.

Clarify whether the search index is the **source of truth** or merely a read model derived from a document DBMS.

### 12.2. Expanding Mappings Is Also a Storage Decision

Indexing every field for full-text search increases:

- Posting and dictionary storage.
- Text-analysis CPU.
- Refresh and merge overhead.
- Rebuild duration.
- Field counts and mapping complexity.

Classify fields into full-text searchable, exact keyword filterable, sortable, aggregatable, or stored-only. Not every field needs the same index treatment.

### 12.3. Synchronizing Source DBMS and Search

If an Order is deleted from the source while search still returns the stale document, decide:

- Are stale hits tolerable briefly?
- Must search hits re-verify permissions/status at the source before returning?
- How are delete events retried and ordered?
- During rebuilds, which source snapshot anchors backfill?
- Is there drift detection for missing or extra documents?

These are operational and correctness costs of **external indexes**, beyond mere disk bytes.

## 13. Self-Managed Indexes in Key-Value Stores: Fast Reads, Extra Write Duty

A simple key-value store might key Orders by ID:

~~~text
order:order-1001 -> {customerId, status, totalVnd, ...}
~~~

To retrieve IDs by status, the application can maintain secondary key sets:

~~~text
idx:orders:status:PAID -> {order-1001, order-1009, ...}
~~~

Illustrative Redis commands:

~~~text
HSET order:order-1001 status PAID customerId customer-42
SADD idx:orders:status:PAID order-1001
~~~

When status moves to `REFUNDED`:

~~~text
HSET order:order-1001 status REFUNDED
SREM idx:orders:status:PAID order-1001
SADD idx:orders:status:REFUNDED order-1001
~~~

These are illustrative commands only; real applications need transactions/Lua scripts or explicit protocols, especially when keys sit across different cluster slots/nodes.

Risks:

- Partial failure between commands corrupts the index.
- Retries can produce duplicate side effects on non-idempotent counters.
- Order deletes or TTL expirations do not automatically purge index sets.
- Index sets for popular statuses can grow massive.
- Multi-attribute queries must intersect or combine multiple sets.
- Adding a new index requires manual backfill and reconciliation.

**A hand-maintained index is an application-owned read model**, unlike a DBMS-maintained secondary index covered by engine guarantees.

---

## 14. Trade-Offs Between Multiple Indexes and a Dedicated Read Model

Suppose APIs frequently read:

~~~text
Q1: Order by orderId
Q2: 20 newest Orders for customerId
Q3: 20 newest PAID Orders for customerId
Q4: Tenant's monthly total revenue
~~~

Options:

- Keep the source collection with compound indexes serving Q2/Q3.
- Create `orders_by_customer` or `orders_by_customer_status` tables/collections.
- Create an aggregated `monthly_revenue` table for Q4.
- Scan all Orders for Q4 if data is tiny and frequency is low.

### 14.1. One Compound Index Usually Beats Multiple Single-Field Indexes

If Q3 filters by customer and status and sorts by time, three separate single-field indexes are not automatically equivalent to one properly ordered compound index.

Conversely, a compound index tuned for one query shape may not serve queries lacking its leading prefix. Always compare across **all access patterns**, not one query.

### 14.2. Read Models Are Not Always Better Than Indexes

A dedicated Q3 read model can read very fast, yet adds:

- Data duplication.
- Write amplification whenever Order status changes.
- Event pipelines, retries, and reconciliation.
- Eventual consistency when updated asynchronously.
- Backfills/rebuilds on schema changes.

If a compound index on the source meets SLOs at acceptable write cost, a separate read model may not pay off.

### 14.3. Aggregated Reports Differ From Filtering Indexes

For Q4, an index can bound a time range, yet if an API constantly sums millions of orders, a monthly rollup table makes far more sense:

~~~json
{
  "tenantId": "tenant-7",
  "month": "2026-11",
  "paidOrderCount": 120344,
  "paidRevenueVnd": 93877120000,
  "sourceVersion": 5182
}
~~~

This is an aggregated read model requiring rules for status flips, refunds, duplicate events, and backfills. An index alone cannot turn a multi-million-row sum into an O(1) read.

---

## 15. When Must an Index Be Created or Rebuilt?

Common scenarios:

1. **Creating a new index** for a new API on existing data.
2. **Changing field order or sort directions** in a compound index.
3. **Adjusting partial/sparse filters** as workloads evolve.
4. **Adding a unique constraint** over existing records.
5. **Changing schema or field types** affecting index key generation.
6. **Recovering a corrupted index** per product procedures.
7. **Migrating DBMSs or re-sharding/re-partitioning**, building read paths on the new layout.
8. **Rebuilding a read model or search index** from source after pipeline bugs.
9. **Changing tokenizers/analyzers** on a full-text index.
10. **Retiring an old index** in favor of a more optimal one.

Distinguish:

- **DBMS internal index build:** the engine scans source data and constructs index structures under its own contract.
- **Application-managed read-model backfill:** workers scan source records, write into another table/collection/index, and must merge concurrent live changes.

Both are casually called "rebuilding an index," yet their reliability models and protocols differ completely.

## 16. Lifecycle of a Production Index

Moving from index A to index B should follow clear phases:

~~~mermaid
flowchart TD
    A["Propose index B"] --> B["Measure query and write baseline"]
    B --> C["Audit schema, uniqueness, source data"]
    C --> D["Create index B / start backfill"]
    D --> E["Build and catch up with changes"]
    E --> F["Verify index B is ready"]
    F --> G["Route queries to B, monitor canary"]
    G --> H{"Meets SLOs and correctness?"}
    H -->|"Yes"| I["Keep B; verify A is no longer needed"]
    I --> J["Drop A on schedule"]
    H -->|"No"| K["Roll back read path and investigate"]
~~~

Not every DBMS exposes explicit "catching up" states or index switching identically. This diagram is an **operational workflow** to prevent creating a new index and blindly dropping the old one before verification.

### 16.1. Preparation Phase

Document:

- Index name, fields, and filter options.
- Target access pattern.
- Current dataset size and growth rate.
- Insert/update/delete rates, especially mutations on indexed fields.
- Storage and compute headroom.
- Uniqueness, collation, and type constraints.
- Pre-change read and write SLOs.
- Rollback plan if the planner or application misbehaves.

### 16.2. Build Phase

Building a new index on a large collection involves:

- Scanning existing records.
- Generating and writing index entries.
- Sorting or structuring entries per engine design.
- Tracking and merging concurrent mutations during the build.
- Synchronizing metadata/index state across nodes or replicas.
- Validating constraints, especially for unique indexes.

Never assume an "online" index build has **zero latency impact**. Concurrent builds still consume CPU, RAM, and I/O, and may take locks or block certain operations depending on the engine.

### 16.3. Verification Phase

- Index status reports ready in the DBMS.
- Queries select the intended index or a sound plan.
- Query p95/p99 latency meets targets under representative traffic.
- Write latency and capacity remain within budget.
- Index size and headroom remain healthy.
- Unique/partial rules match real data expectations.
- For external read models, backfill and change catch-up are complete.
- Zero authorization leaks or unacceptable staleness.

### 16.4. Cutover and Cleanup Phase

Drop the old index only after confirming:

- Dependent queries migrated to the new path or were retired.
- Rare batch/scheduled jobs were inventoried.
- Uniqueness constraints are preserved.
- A rollback path exists if bad query plans appear.
- Post-rollout monitoring covered a representative traffic cycle.

**Dropping an old index prematurely can throw another endpoint straight into a full scan.**

---

## 17. Index Builds on Large Datasets: Estimate Resources and Duration Upfront

Suppose **200 million documents** need a new index. A small test shows throughput around **10,000 documents/second** under specific conditions.

Minimum baseline time estimate at that rate:

\[
T_{\mathrm{estimate}}
= \frac{200\,000\,000}{10\,000}
= 20\,000\ \text{seconds}
\approx 5.56\ \text{hours}.
\]

This is **not an accurate forecast**. Production build speed varies with:

- Cache warmth.
- Index size and type.
- Shard counts, key distribution, and replication.
- Concurrent write traffic.
- Available RAM for intermediate sort buffers.
- I/O saturation, compaction, and network limits.
- Final build validation/commit phases.
- Managed service resource throttles.

Moreover, if the dataset grows during the build, the engine or pipeline must process incoming writes too.

### 17.1. Provisioning Temporary Headroom

Suppose the new index will consume 30 GB logically. During transition you may concurrently need space for:

~~~text
Old index still present.
New index being built.
Temporary sort/build files.
Replication and backups per policy.
New data growth during the build window.
~~~

Never check only that 30 GB of free disk exists and start building. Reserve headroom appropriate for the engine, cluster topology, and rollback plan.

### 17.2. Limiting Build Concurrency

Running multiple index builds simultaneously can saturate disk and CPU. Before launching:

- Schedule during low-traffic windows.
- Cap concurrent index builds.
- Watch read/write p95/p99 and replication lag.
- Keep abort/cancel or rollback thresholds ready per product.
- Avoid running huge index builds alongside heavy migrations or compactions unless headroom allows.
- Roll out shard-by-shard or collection-by-collection when tooling permits.

**Build timing matters nearly as much as index definition** in 24/7 production systems.

---

## 18. Read-Model Backfills Differ From DBMS-Managed Index Builds

Suppose an application creates `orders_by_customer` to replace a legacy read path.

If a job simply scans 50 million existing Orders and writes them to the new collection, Orders inserted or updated **during the backfill** can be missed or overwritten by stale reads.

### 18.1. Source-of-Truth Backfill Workflow

One strategy:

~~~mermaid
sequenceDiagram
    participant Source as Source Orders
    participant Change as CDC / Outbox
    participant Worker as Backfill worker
    participant View as Read model

    Source->>Change: Capture changes from a known checkpoint
    Worker->>Source: Read snapshot or batches of base records
    Source-->>Worker: Order and version
    Worker->>View: Upsert by ID/version
    Change-->>Worker: Concurrent changes
    Worker->>View: Apply by version, ignore stale writes
    Worker->>View: Reconcile source and projection
~~~

Define explicitly:

1. Which source watermark serves as the snapshot boundary.
2. How change logs capture mutations occurring during the scan.
3. Record identity in the index/read model.
4. Ordering/version rules preventing older events from overwriting newer ones.
5. Delete/tombstone handling.
6. Criteria confirming the projection has **caught up**.
7. Reconciliation checks before switching traffic.

### 18.2. Idempotency

A key- and version-guarded upsert can be made safe under worker retries. By contrast, operations like:

~~~text
monthlyRevenue += order.total
activeOrderCount += 1
~~~

are not idempotent if an event executes twice. Use deduplication, conditional updates, ledgers, or recomputation from source records.

### 18.3. Checkpoints

Example:

~~~json
{
  "jobId": "rebuild-orders-by-customer-20261114",
  "segment": "tenant-7",
  "lastProcessedOrderId": "order-250000",
  "processedCount": 250000,
  "failedCount": 3,
  "sourceWatermark": "version-5182"
}
~~~

Checkpoints are safe only when scan order and scope are strictly defined. If a new Order receives an ID sorting before the current cursor, scanning by ID without snapshot/change capture can skip it.

### 18.4. Fault Handling and Recovery

If a worker crashes after writing to the view but before saving its checkpoint, the batch replays. Therefore **view writes must be idempotent**. If the source changed concurrently, subsequent updates must reconcile via authoritative versions.

To recover from total read-model loss, document:

- Authoritative source for rebuilding.
- Estimated duration and required capacity.
- Catch-up strategy.
- Readiness criteria before serving traffic.
- Fallback behavior while the view is out of sync.

---

## 19. Unique Indexes: Risks During Build and Rollout

A unique index is both an access path and a **correctness constraint**.

### 19.1. Legacy Data May Not Be Clean

Suppose two Users share `(tenantId, normalizedEmail)` from historical data imports.

Creating a unique index fails. Never fix it by "deleting one so the build succeeds" without understanding:

- Which User record is authoritative.
- Orders or relationships referencing each User.
- Access permissions and history to preserve.
- Whether account merging is allowed.
- Whether signup flows must be fixed first to block new duplicates during cleanup.

### 19.2. Coordinate Cleanup With Blocking New Duplicates

Workflow:

1. Define uniqueness scope.
2. Audit existing duplicates.
3. Fix duplicate creation bugs on the write path.
4. Clean up existing duplicates per business rules.
5. Create the unique index/constraint in the DBMS.
6. Test concurrent writes and retries.
7. Monitor duplicate-key errors post-rollout.

If you clean data first without closing race conditions on the write path, the build can still fail from a duplicate arriving mid-cleanup.

### 19.3. Unique Indexes Do Not Enforce Every Constraint

Uniqueness on `(tenantId, normalizedEmail)` does not guarantee:

- That the email truly belongs to the user.
- That the referenced tenant exists.
- That every user has a profile if required.
- Proper read/write authorization.
- Desired business handling for `null` or missing emails.

That is why unique index builds cannot be treated as pure performance operations.

---

## 20. Rebuild Consistency: DB-Managed Indexes vs External Views

| Property | DBMS-maintained index | External read model / search index |
|---|---|---|
| Definition location | Engine schema/index config | Separate collection, table, or service |
| Synchronization | Per DBMS guarantees; varies by index type | Managed by app, CDC, or streams |
| Rebuild method | DBMS build commands/mechanisms | Source backfill, event catch-up, reconciliation |
| Serving state | Follows engine lifecycle | Must define readiness and lag explicitly |
| Concurrent writes | Integrated per engine contract | Must design versioning and idempotency |
| Recovery | DBMS tools and replicas | Workers, checkpoints, replay, source DB |
| Operational cost | Resource pressure, index lifecycle | Extra pipelines and on-call ownership |

**Never attribute the atomic maintenance of an internal MongoDB index to a DynamoDB GSI or an application-built async read model.** Each product has its own contract.

### 20.1. Distinguish Three Meanings of "Done"

- **Build completed:** the build job reported completion.
- **Ready for query:** the index is active and queryable by the system.
- **Verified for workload:** queries run accurately, meet latency targets, and keep writes within budget.

Sometimes an index finishes building yet the planner ignores it, uses it poorly, or read gains fail to justify write costs.

### 20.2. Eventual Consistency and Read-After-Write

If a GSI, search index, or read model lags, an API creating an Order and immediately querying via that index may miss it.

Options:

- Return committed data directly from the write operation.
- Show a "syncing" state in UX.
- Use a stronger consistency read path where supported.
- Wait for the view to catch up to a version, with timeout and fallback.
- Design the API contract explicitly for eventual freshness.

Never see "index exists" and assume every read path is instantly consistent.

---

## 21. Adding a New Index Without Disrupting APIs

A phased rollout:

### Phase A — Baseline

Record:

~~~text
Q2 p50/p95/p99
Insert p50/p95/p99
Update-status p95/p99
Read/write throughput
CPU, RAM, disk I/O, free disk
Current index sizes
Keys/docs examined or equivalent read metrics
Hot tenants / hot partitions
~~~

### Phase B — Data Audit

Check field types, missing/`null` rates, oversized arrays, duplicates if unique, timestamp formats, and collations. Data anomalies often surface only when indexing large collections.

### Phase C — Build Index

Using appropriate DBMS mechanisms, monitor:

- Build throughput.
- CPU/I/O spikes.
- Live API latency.
- Replication/compaction lag.
- Temporary disk usage.
- Errors or stalled progress.

### Phase D — Canary Queries

Route a fraction of requests or representative benchmark queries through the new path. Compare results, latency, and impact on concurrent writes.

### Phase E — Cutover

Shift read traffic gradually once verified. For external read models, confirm backfill and change catch-up finished before serving primary reads.

### Phase F — Observe and Clean Up

Drop the old index only after confirming no critical query relies on it and rollback readiness is intact.

**Never drop the old index and build the new one in a single irreversible change**, unless risk and rollback plans explicitly allow it.

## 22. When Should You Drop an Index?

Signals:

- The corresponding query was removed from the product.
- Queries shifted to a better compound index.
- The index is huge and shows virtually zero usage over a representative window.
- The index bottlenecks writes while delivering negligible read savings.
- Indexed fields are deprecated or replaced by schema changes.
- The index is overly broad and replaceable by a partial index.

Yet a rarely read index may still enforce a **unique constraint** or serve a rare periodic job. Before dropping, audit APIs, batch jobs, reports, migrations, and business constraints.

### 22.1. Stopping New Writes to a Field Does Not Mean Dropping Old Indexes Immediately

When a product stops populating an attribute, legacy queries or compliance tools may still query historical records. Check retention policies and historical queries first.

### 22.2. Never Judge From One Day of Stats

An index used only during month-end reconciliation will look unused across a single week's metrics. Combine query logs, code paths, and operational schedules before dropping.

### 22.3. Dropping Indexes Needs a Plan Too

Dropping an index can alter query plans abruptly and incur metadata/resource work depending on the engine. If you later need to recreate it across hundreds of millions of documents, "rolling back" is not instant: it may require **a multi-hour rebuild**.

---

## 23. Security and Data Erasure Around Indexes

An index can store enough data or copies to expose sensitive information.

For instance, a search index holding emails, addresses, or notes containing PII. Deleting a source document without purging the search index leaves sensitive data exposed in search hits.

Design:

- Tenant scoping in index keys and queries.
- Access controls on indexes and read models.
- Encryption at rest and in transit across index stores.
- Strict minimization of projected fields.
- Delete propagation and state synchronization.
- Retention policies for backups/snapshots containing indexes or rebuild inputs.
- Guarantees that rebuilding from source never re-exposes previously deleted records.

### 23.1. Indexes Are Not an Authorization Layer

A compound index starting with `tenantId` helps queries scope data, yet the backend must still verify the caller is authorized for that tenant.

With asynchronous GSIs or read models, permission revocations can lag. Using stale index metadata to return data across authorization boundaries is a severe correctness/security flaw. Sensitive APIs must verify authoritative sources or enforce appropriate revocation mechanisms.

### 23.2. Rebuilding From Older Backups

If a source database restores from an older backup, rebuilding indexes can re-introduce records deleted after that backup timestamp. Re-apply deletion requests/tombstones and retention rules during recovery before serving live traffic.

Never let an index rebuild bypass deletion history.

---

## 24. What Should You Measure to Keep, Add, or Drop an Index?

| Goal | Metrics | Question |
|---|---|---|
| Read benefit | p50/p95/p99, timeouts | Do queries meet SLOs at peak load? |
| Read efficiency | keys/docs examined, rows/bytes read | Is scanning excessive relative to returned results? |
| Write cost | insert/update/delete p95/p99 | Does the new index slow the write path? |
| Write capacity | Units/ops, throttling, queue depth | Is capacity sufficient to maintain the index? |
| Storage | Index bytes, data bytes, replicas | What share of storage does it take, and how fast does it grow? |
| Cache | Cache hit/miss, memory pressure | Does the new index evict hot working sets? |
| Build | Duration, processed records, failures | Can it rebuild within operational maintenance windows? |
| Backfill | Lag, backlog, version gaps | Has the read model caught up to the source? |
| Correctness | Mismatches, missing, duplicates | Are results inaccurate or excessively stale? |
| Operations | Retries, compaction, replication lag | Does it degrade neighboring workloads? |
| Security | Unauthorized hits, stale entitlements | Could the index expose unauthorized data? |

### 24.1. Compare Under Identical Conditions

A valid experiment records:

- DBMS and version.
- Schema, index definitions, and dataset size.
- Read/write/delete mix.
- Tenant and status skew, including hot keys.
- Node counts, replicas, storage class, and warm/cold cache state.
- Concurrency, warm-up duration, and measurement window.
- Multiple runs if variance exists.
- Fidelity relative to production.

Avoid comparing an indexed query on a warm cache against an unindexed query on a cold cache and attributing the entire difference to the index.

### 24.2. Illustrative Hypothetical Figures

| Metric | Before index | After index | Interpretation |
|---|---:|---:|---|
| Q2 p95 | 420 ms | 32 ms | Reads improved in test |
| Q2 p99 | 900 ms | 75 ms | Better tail latency |
| Insert p95 | 15 ms | 23 ms | Writes pay extra maintenance |
| Update-status p95 | 19 ms | 31 ms | Indexed field mutates frequently |
| New index storage | 0 GB | 2.4 GB | Added storage to budget |
| Write throughput before throttle | 6,000/s | 4,900/s | Potential new write ceiling |

**All numbers in this table are hypothetical examples**, not real benchmarks of any specific product. Never claim an index "cuts latency by 90%" in production without matching measurements.

## 25. Workload-Based Decision Matrix

An order system has three options:

- **A:** Add no index; accept scans/filters on certain queries.
- **B:** Add a compound index on customer, status, and time.
- **C:** Maintain a dedicated `orders_by_customer_status` read model.

| Criterion | A — No added index | B — Compound index | C — Dedicated read model |
|---|---|---|---|
| Q2 reading 20 newest orders | Slow as dataset grows | Fast when index matches | Deeply optimized per query |
| Inserts | Fewer secondary indexes | Must maintain index | Write source + update view |
| Status updates | Less index work | Updates index entry | May move record across view groups |
| Storage | Lower index footprint | Grows with index entries | Grows with duplicated data/indexes |
| Consistency | Direct from source | Per internal index guarantees | Can lag if async |
| Build / rebuild | Minimal secondary index work | Build index from source | Backfill + CDC + reconciliation |
| Operations | Scans can bottleneck | Monitor planner and index lifecycle | Pipelines and replay/recovery |
| Best suited when | Small dataset, rare queries | Frequent reads with clear filter/sort | Specialized read paths or aggregations |

### 25.1. Decisions Are Not Driven by Read Speed Alone

If Q2 accounts for 40% of traffic and breaches SLOs, Option B is a strong first step if write budgets allow. If Q2 is a monthly report, Option A or an analytics job makes more sense.

Option C pays off when Option B cannot meet performance or query shape demands, provided you accept consistency and backfill complexity.

### 25.2. Hard Constraints Come First

Before scoring options, eliminate any choice that violates:

- Tenant authorization.
- Business uniqueness.
- Mandatory read-your-writes.
- Minimum write-throughput budgets.
- Acceptable index/read-model recovery time.
- Data retention and deletion rules.

A fast-reading design that leaks data or breaks uniqueness **cannot be chosen** merely for a pretty p95.

---

## 26. Common Operational Scenarios and Fixes

### 26.1. Too Many Indexes, Inserts Getting Slower

Symptoms: insert p99 climbs with index count; huge index footprint; many low-usage indexes.

Mitigation:

1. Inventory indexes and access patterns.
2. Measure usage over a representative window.
3. Spot redundant/subsumed indexes by checking prefixes and sorts.
4. Verify unique/TTL constraints before dropping.
5. Drop unneeded indexes carefully one at a time.
6. Re-measure write latency, read plans, and disk usage.

### 26.2. An Index Worked on Small Data, Now Queries Are Slow

Possible causes:

- Dataset grew and key distributions skewed.
- A hot tenant holds millions of documents.
- Filters lost selectivity.
- Query sort or projection changed.
- Insufficient cache memory.
- Index is used yet still examines huge document counts.
- Index or read model lags behind fresh data.

Inspect plans and metrics; never assume "just add another index" is the fix.

### 26.3. Unique Index Build Fails

Identify duplicates and fix the write-path bug generating them, clean duplicates per business rules, close concurrency races, and rebuild. Never delete records arbitrarily.

### 26.4. GSI Build Drags On

Inspect build/backfill status, table and index capacity, throttling, storage, incoming write rate, and service limits. Never route queries to the GSI before it is ready.

### 26.5. New Read Model Is Missing Data

Check snapshot watermarks, checkpoints, event ordering, delete propagation, worker retries, and version guards. Matching total row counts alone does not prove IDs and states match.

### 26.6. Index Build Degrades Production

Throttle build concurrency per engine capabilities, reschedule off-peak, add capacity if appropriate, monitor primary SLOs, and abort/roll back per runbook. **Never let a build keep running merely because it hit 90%** while it outages critical APIs.

---

## 27. Synthesis Exercise: Designing Indexes for an Order System

### 27.1. Context

A NoSQL service has:

~~~text
20 million existing orders.
100,000 new orders/day.
50,000 status updates/day.
Each order has tenantId, customerId, status, createdAt, totalVnd.
85% of traffic is reads, 15% writes.
The largest customer generates 20% of traffic.
List APIs return at most 50 orders/page.
~~~

Requirements:

| ID | Query | Target |
|---|---|---|
| Q1 | Fetch Order by `orderId` | Point lookup |
| Q2 | Customer's 20 newest orders in tenant | p95 under 120 ms |
| Q3 | Customer's 20 newest PAID orders | p95 under 120 ms |
| Q4 | Monthly tenant revenue report | Can be asynchronous |
| W1 | Create order | p95 under 50 ms |
| W2 | Change status | Must not update wrong Order/tenant |

### 27.2. Candidate Options

**Option A — Source Index:**

~~~javascript
db.orders.createIndex(
  {
    tenantId: 1,
    customerId: 1,
    createdAt: -1,
    _id: -1
  },
  { name: "orders_by_customer_recent" }
);
~~~

Serves Q2. Q3 may need an index including `status` if Q3 frequency is high and Index A does not suffice.

**Option B — Add Index for Q3:**

~~~javascript
db.orders.createIndex(
  {
    tenantId: 1,
    customerId: 1,
    status: 1,
    createdAt: -1,
    _id: -1
  },
  { name: "paid_and_other_status_by_customer" }
);
~~~

Serves the `status` filter under matching plans, while adding index maintenance whenever Order statuses change.

**Option C — Dedicated Read Model for Q3:**

~~~text
orders_by_customer_status
  PK = tenantId#customerId#status
  SK = createdAt#orderId
~~~

Must backfill 20 million Orders and sync W1/W2 mutations, including removing from old status groups and inserting into new ones.

### 27.3. Tasks

1. Identify which index serves Q2 and Q3, and why `status` affects sort order.
2. List the extra write steps when W1 creates an Order.
3. List index maintenance steps when W2 flips `PENDING -> PAID`.
4. To index only `OPEN` orders, propose a partial index and required query conditions.
5. Estimate logical storage of two indexes assuming 90 logical bytes per entry/document.
6. Plan building the index across 20 million Orders alongside live writes.
7. Identify read/write latencies and keys/docs examined to measure before and after.
8. If choosing a read model, design checkpoints and versioning to prevent stale overwrites.
9. Before dropping Index A, which queries and jobs must be audited?
10. Write a short ADR justifying your current choice and triggers for revisiting it.

### 27.4. Storage Estimation Hint

Assuming one entry per document at 90 logical bytes:

\[
20\,000\,000 \times 90 = 1.8\ \text{GB/index}.
\]

Two indexes roughly:

\[
2 \times 1.8 = 3.6\ \text{GB logical}.
\]

This is strictly a **rough estimate**, excluding index metadata, storage structures, replicas, compression, WAL, snapshots, backups, and build overhead.

### 27.5. Decision Guidance

Start with Index A if Q2 dominates, measure Q3 against real workloads, and consider Index B or Read Model C only when needed. Never build every structure upfront just because each speeds up one query.

When testing Index B, specifically benchmark **W2 status transitions**, because that directly mutates an indexed field. If W2 sits near write-capacity limits, weigh Q3's benefit carefully against update costs.

### 27.6. A Short ADR

~~~markdown
# ADR: Customer Order List Indexing

## Context
- Q2 and Q3 require chronological pagination.
- 20 million Orders, continuing to grow.
- W1/W2 occur continuously.
- Read SLO: p95 < 120 ms.
- Write SLO: p95 < 50 ms.

## Options
A. Single index on tenant/customer/time.
B. Additional index on tenant/customer/status/time.
C. Dedicated read model by customer/status.

## Metrics
- Q2/Q3 p95/p99 before and after.
- Insert/update p95/p99.
- Index bytes and growth rate.
- Keys/docs examined.
- Build duration and replication/compaction impact.

## Decision
Choose ... because ... (metrics).
Accept ... (costs).
Reject ... because ... (risks / not yet needed).

## Rollout and Rollback
- Audit existing data.
- Build index with active monitoring.
- Canary queries and re-measure write workload.
- Do not drop old indexes before verification.
- Keep rollback path ready if p99 or errors rise.

## Revisit When
- Queries change filters or sorts.
- Index storage exceeds budget.
- W2 write p99 breaches SLO.
- Dataset grows multiple-fold.
- A hot tenant causes contention.
~~~

## 28. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Indexes only speed up reads without affecting writes." | Inserts, updates, and deletes must maintain indexes. |
| "Each index adds exactly one physical write." | Write amplification depends on engine, keys, and storage structures. |
| "Index size equals the sum of indexed field bytes." | Also includes pointers, metadata, compression, replicas, and multi-entries. |
| "Every document has at most one entry per index." | Arrays, text tokens, and other index types generate multiple entries. |
| "An index on `status` is always good." | Low-cardinality statuses with weak selectivity offer limited help. |
| "Single-field indexes on every field replace a compound index." | Filter + sort queries often need an ordered compound structure. |
| "Covering indexes have zero cost." | Projected fields bloat the index and add update maintenance. |
| "Partial indexes are free on writes." | Documents entering or leaving the partial filter trigger index updates. |
| "Unique indexes are purely a performance feature." | They enforce constraints; builds can fail on duplicate data. |
| "Online index builds add zero load." | They still consume CPU/I/O/RAM and can affect p99. |
| "Once created, every query automatically uses the index." | Planners and access patterns determine actual execution. |
| "Dropping an old index can be undone instantly." | Rebuilding across huge datasets can take many hours. |
| "GSIs always read the latest state." | DynamoDB GSIs use eventually consistent reads. |
| "A GSI query automatically fetches any table attribute." | Depends on index projection and attributes stored in the index. |
| "SAI replaces Cassandra partition-key design." | Proper primary keys and query scopes remain essential. |
| "Read models stay accurate automatically with CDC." | Require versioning, idempotency, backfills, and reconciliation. |
| "Indexes hold no sensitive data." | Keys and projected fields can leak PII and must be protected. |
| "Checking read latency alone is enough." | Measure writes, storage, build/recovery, and correctness too. |
| "An index unused for a day can be deleted safely." | It may serve periodic batch jobs or enforce uniqueness. |
| "Re-running a backfill fixes everything." | Without snapshots, versions, and delete handling, backfills can reintroduce bugs. |

## 29. Summary

Indexes create **secondary access paths** letting applications locate records without scanning everything, yet read gains always carry costs:

- **Write costs:** engines or applications maintain indexes across inserts, indexed-field updates, deletes, and projections.
- **Storage costs:** index entries, keys/pointers, projected attributes, metadata, replicas, backups, and temporary build space.
- **Rebuild costs:** scanning source records, restructuring indexes, catching up with concurrent edits, consuming production resources, and verifying accuracy.
- **Complexity costs:** rollout, rollback, unique constraints, eventual consistency, monitoring, recovery, and security.

Before creating an index, make explicit **which queries it optimizes, its measured benefit, write-path impact, long-term storage growth, and rebuildability**.

A sound workflow:

1. Start from access patterns and SLOs.
2. Pick appropriate index types; avoid indexing every field blindly.
3. Measure read/write performance and estimate storage on representative data.
4. Plan builds/backfills with headroom and monitoring.
5. Verify new indexes before switching traffic.
6. Reconcile and verify consistency for external read models.
7. Drop legacy indexes only when zero queries or constraints depend on them.
8. Document triggers to revisit as workload, dataset size, or costs shift.

**A good index is not the one that makes one query fastest at any cost; it is the one delivering proven read benefits at write, storage, and rebuild costs the entire system can afford and operate safely.**
