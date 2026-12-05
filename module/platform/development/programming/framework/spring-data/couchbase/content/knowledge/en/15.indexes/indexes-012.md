# Write Cost, Storage, and Maintenance Overhead When Adding Multiple Indexes in Spring Data Couchbase

In Couchbase, a secondary index can make SQL++ queries dramatically faster: instead of scanning an entire collection, the Query Service uses the index to select matching documents. However, **each index is a data structure that must be stored and maintained**. When an application writes documents, Couchbase must process the related changes so indexes continue to reflect new data. Adding many indexes is therefore never a free optimization.

An ordering system typically has two competing demands:

- **Reads:** find the 20 newest orders per tenant, look up by customer, filter by SKU and status, return fast reports.
- **Writes:** create orders, add line items, update payment status, change addresses, soft-delete, or let documents expire via TTL.

Good index design balances both sides. Optimizing solely around `EXPLAIN` for a `SELECT` statement may speed up a list API while overloading the Index Service, inflating storage, or lengthening the time needed to catch up with mutations.

This lesson belongs to the **Indexes** chapter of the **SPRING_DATA_COUCHBASE** module. It connects bucket/scope/collection design, document mapping, repositories, `CouchbaseTemplate`, SQL++, TTL, CAS, transactions, and reactive APIs, focusing specifically on **the write cost, storage footprint, and maintenance work of your index set**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the cost layers of a Global Secondary Index (GSI): creation/build, storage, mutation updates, querying, and operations.
2. Distinguish the costs of single-field indexes, composite indexes, partial indexes, covering indexes, expression indexes, and array indexes.
3. Estimate using a **relative model** instead of applying a fixed byte formula that is wrong across Couchbase engines/versions.
4. Identify redundant indexes, rarely used indexes, and the trade-offs when merging or splitting composite indexes.
5. Measure read gains alongside write impacts using `EXPLAIN`, Query Profile, Index Service metrics, KV metrics, and representative workloads.
6. Establish a workflow for adding, building, monitoring, tuning, and retiring indexes with production risk controls.

## 2. Business Model: One Collection, Many Questions

Suppose bucket `commerce`, scope `sales`, and collection `orders` contain documents like:

```json
{
  "_class": "salesOrder",
  "tenantId": "TENANT-A",
  "customerId": "C-42",
  "status": "PAID",
  "createdAt": "2026-11-20T08:15:00Z",
  "updatedAt": "2026-11-20T08:17:00Z",
  "total": 1500000,
  "currency": "VND",
  "deleted": false,
  "tags": ["priority", "gift"],
  "shipping": {
    "city": "Ha Noi",
    "district": "Ba Dinh"
  },
  "items": [
    { "sku": "SKU-42", "quantity": 2, "price": 350000 },
    { "sku": "SKU-18", "quantity": 1, "price": 800000 }
  ]
}
```

Document IDs take the form `order::1001`. Field `_class` is the Spring Data Couchbase discriminator in this illustrative model; actual values depend on mapping configuration or `@TypeAlias`. `createdAt` and `updatedAt` here are normalized UTC ISO-8601 timestamp strings. If the application stores `Instant` differently, verify the real JSON when designing timestamp indexes.

The application has these endpoints:

| Feature | Query or Operation Pattern | Workload Characteristics |
| --- | --- | --- |
| List page | `tenantId = ? AND status = ? ORDER BY createdAt DESC LIMIT 20` | Frequently read, needs low latency |
| Customer history | `tenantId = ? AND customerId = ? ORDER BY createdAt DESC` | Moderate read rate |
| SKU search | `ANY i IN items SATISFIES i.sku = ? END` | Array element query |
| Revenue report | Filter by date, status; aggregate `total` | Infrequent queries, may scan widely |
| Payment | Update `status` and `updatedAt`, possibly `total` | Frequent writes |
| Cart/order edit | Add, update, remove `items` elements | Triggers array index updates |
| Detail view by ID | `findById("order::1001")` | Usually uses KV, needs no GSI |

**Design question:** If you create a separate index for every screen and every field, what happens to total cost? To answer, examine **when each index is read** and **when it must be maintained**.

## 3. What Cost Layers Does an Index Create?

### 3.1. Creation and Initial Build Cost

`CREATE INDEX` defines the index structure on the target collection. On a collection that already holds many documents, the Index Service must build index data from existing documents. This process can consume CPU, memory, I/O, and network bandwidth while continuing to process incoming mutations.

```sql
CREATE INDEX ix_orders_tenant_status_created
ON `commerce`.`sales`.`orders`(
    `tenantId`, `status`, `createdAt` DESC
);
```

An accepted DDL command **does not guarantee the index is ready**. Check `system:indexes` and wait for the appropriate state (typically `online`) before enabling dependent queries.

### 3.2. Storage and Memory Cost

An index stores index keys, document identification info, and auxiliary structures required by the version/engine. Indexes with many keys, long string keys, multiple entries per document, replicas, or partitions typically require more resources than small single-field indexes.

Never subtract a few fields from **JSON size** and treat the remainder as index size. Actual footprint depends on key encoding, storage engine, data distribution, compression, fragmentation, replicas, partitioning, configuration, and document ID length.

### 3.3. Write Maintenance Cost

When the application inserts, updates, deletes, or a document expires, affected indexes must be brought into sync with source data. Couchbase GSIs are maintained **asynchronously via the mutation stream**; in many deployments, the Index Service receives mutations over DCP (*Database Change Protocol*) to update index structures.

Operationally:

- Adding an index adds work that must be **evaluated or updated** whenever documents change.
- Updating an indexed key field can modify that index's entry.
- Adding/removing array elements can affect multiple entries in an array index.
- A partial index may need to insert/remove entries as documents enter or leave its predicate.
- Actual cost is not always "every mutation rewrites every index in full"—it depends on which data changed and engine optimizations. Measure on your deployed version.

### 3.4. Read Cost

An index can save Query Service `Fetch`, `Filter`, or `Order` steps and reduce scanned documents. That is the **benefit** offsetting write/storage costs. Yet an index the optimizer never selects, or one scanning just as broadly as an existing index, delivers little value while still imposing maintenance cost.

### 3.5. Operational and Lifecycle Cost

An index is not "create once and forget":

- You must monitor builds, readiness states, and maintenance errors.
- You may need to evaluate replicas, partitioning, Index Service configuration, and capacity reserves.
- You must coordinate adding, changing, testing, and retiring indexes across application releases.
- You must verify indexes on the exact bucket/scope/collection to avoid duplicates on unused keyspaces.
- On large collections or write-heavy systems, builds, rebalances, and index maintenance must be planned alongside cluster capacity.

## 4. "Write Amplification" as Index Count Grows

### 4.1. Thinking About How Many Structures Need Updating

If a collection has **one** index on `tenantId`, document updates touch a relatively small index footprint. If you add indexes on `status`, `createdAt`, `customerId`, `total`, multiple composite indexes, array indexes, and covering indexes, the system gains many more structures to maintain.

You can visualize this as:

```mermaid
flowchart LR
    A["KV mutation: update order"] --> B["Data Service / mutation stream"]
    B --> C["Index Service"]
    C --> D["Index on tenant/status"]
    C --> E["Index on customer"]
    C --> F["Index on item SKU"]
    C --> G["Covering index for dashboard"]
```

This diagram illustrates **potential work triggered**, not a claim that every mutation rewrites every index completely. Actual work depends on which keys/predicates are indexed and what mutated.

### 4.2. Example of Two Different Write Operations

**Operation A — update payment status:**

```json
{
  "status": "SHIPPED",
  "updatedAt": "2026-11-20T11:00:00Z"
}
```

If there are indexes on `status`, `(tenantId,status,createdAt)`, or a partial index `WHERE status = "PAID"`, those structures may need to reflect the new value and the document leaving the predicate.

**Operation B — add a line item:**

```json
{
  "items": [
    { "sku": "SKU-42", "quantity": 2 },
    { "sku": "SKU-18", "quantity": 1 },
    { "sku": "SKU-99", "quantity": 1 }
  ]
}
```

An array index on `items[*].sku` may need to add or adjust corresponding entries. If there are also separate indexes on `items[*].price`, `quantity`, tags, categories, or combinations, maintenance work multiplies. Indexing large arrays can cost far more than indexing a small scalar field.

### 4.3. KV Latency and SQL++ Visibility Latency Are Two Different Things

When `repository.save(order)` finishes, the KV operation has succeeded, yet GSI may not reflect the mutation when a SQL++ query runs under speed-prioritizing scan consistency.

Consequently, adding indexes can affect **how fast the Index Service catches up with mutations** and query latency when queries wait for fresher index state. Never attribute every latency jump directly to the KV write path; measure **write latency, index lag, and query latency** separately.

## 5. Comparing Costs Across Index Types

| Index Type | Read Strength | Write / Storage Considerations |
| --- | --- | --- |
| Single-field index | Compact and helpful when filtering that field | One structure to maintain; many single indexes can overlap |
| Composite index | Filters by prefix and can assist sorting | Entries hold more keys; updates to any key may trigger maintenance |
| Covering index | Can skip `Fetch` for specific projections | Stores extra fields; wide indexes with frequently updated fields raise cost |
| Partial index | Stores only predicate-matching documents; can be smaller | Predicate transitions add/remove entries; queries must imply predicate |
| Array index | Speeds up array element lookups | One document can emit many entries; cost depends on cardinality and duplicates |
| Expression index | Speeds up conditions on specific expressions | Must evaluate/maintain expression; usefulness depends on query match |
| Index replicas/partitions | Improves availability and load distribution per config | Increases storage/resource demand; exact sizing depends on version and topology |

A **covering** or **partial** index can still be a composite index; these concepts are not mutually exclusive. For instance, a partial composite index appending projection fields can both cover queries and remain bounded by a predicate.

## 6. Single-Field vs. Composite Indexes: Should You Keep All of Them?

Suppose you have three candidates:

```sql
CREATE INDEX ix_orders_tenant
ON `commerce`.`sales`.`orders`(
    `tenantId`
);

CREATE INDEX ix_orders_tenant_status
ON `commerce`.`sales`.`orders`(
    `tenantId`, `status`
);

CREATE INDEX ix_orders_tenant_status_created
ON `commerce`.`sales`.`orders`(
    `tenantId`, `status`, `createdAt` DESC
);
```

The longer composite index shares the **key prefixes** `tenantId` and `(tenantId,status)`. It can therefore be a candidate for some queries served by the shorter indexes. Yet never automatically assume shorter indexes are redundant:

1. A shorter index may take fewer resources and stay efficient for prefix-only queries.
2. A longer composite index may scan larger index entries or carry higher maintenance overhead.
3. Queries filtering only by tenant with `ORDER BY createdAt DESC` do not get whole-tenant ordering from `(tenantId,status,createdAt DESC)` the way `(tenantId,createdAt DESC)` provides, because `status` sits in the middle.
4. Queries with different projections or partial predicates may select different indexes.
5. Net benefit depends on tenant distribution and status cardinality, not prefix relationships alone.

### 6.1. Checks Before Dropping a Shorter Index

In a test environment:

```sql
EXPLAIN
SELECT META(o).id AS orderId
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A";
```

Next, check the query that also filters by status:

```sql
EXPLAIN
SELECT META(o).id AS orderId, o.createdAt
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

Compare chosen indexes, `spans`, `Fetch`, `Order`, and Query Profile. Before concluding a shorter index can be removed, inspect **the entire workload**, including batch jobs, reports, and queries outside Spring repositories.

### 6.2. Do Not Create Indexes for Every Key Permutation

With three fields `tenantId`, `status`, and `createdAt`, permutations multiply rapidly if you create one index per order. Every permutation is a separate structure to maintain and monitor.

Instead, pick **genuinely important query patterns**:

- `tenantId = ? AND status = ? ORDER BY createdAt DESC`.
- `tenantId = ? ORDER BY createdAt DESC`.
- `tenantId = ? AND customerId = ? ORDER BY createdAt DESC`.

You may need only a few specialized indexes or well-chosen shared indexes; decide from real measurements. If a query pattern runs once a quarter, accepting higher scan/fetch cost or offloading to a reporting pipeline may beat maintaining a hot index year-round.

## 7. Cost of Covering Indexes: Reducing `Fetch` Does Not Mean Lower Total Cost

### 7.1. From Filtering Index to Covering Index

Baseline index:

```sql
CREATE INDEX ix_orders_list_basic
ON `commerce`.`sales`.`orders`(
    `tenantId`, `status`, `createdAt` DESC
);
```

Query:

```sql
SELECT META(o).id AS orderId,
       o.createdAt, o.total, o.currency
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

The baseline index filters and sorts well, yet lacks `total` and `currency`. The Query Service may have to `Fetch` original documents to return those two values.

Candidate covering index:

```sql
CREATE INDEX ix_orders_list_cover
ON `commerce`.`sales`.`orders`(
    `tenantId`, `status`, `createdAt` DESC,
    `total`, `currency`
);
```

With the same SQL++, the new index **may** supply all needed fields, eliminating `Fetch`. Weigh read savings against:

- Larger index size from the two extra keys.
- Updates to `total` or `currency` and associated maintenance overhead.
- Build speed, memory/disk usage, and Index Service impact.
- Risk that future query changes request a field outside the index, breaking covering.

### 7.2. When Not to Force Covering

A detail page needing `items`, `shipping`, and `audit` can read by document ID via KV. Stuffing large objects and arrays into an index just to skip `Fetch` on a rarely called endpoint rarely justifies the storage and update cost.

Distinguish these cases:

| Endpoint | Starting Approach |
| --- | --- |
| Order list called thousands of times/minute, small projection | Benchmark a covering index |
| Detail page where ID is already known | Consider KV `findById` |
| Report run once per day | Compare scan/fetch cost against maintaining an index year-round |
| Complex search across multiple objects/arrays | Consider specialized indexes or adjusting the read model |

Covering is **a query-level optimization**, not a mandatory goal for every repository method.

## 8. Partial Indexes: Saving Space at the Cost of Stricter Predicates

Suppose 90% of orders are completed, while a dashboard only needs non-soft-deleted `OPEN` orders. An index across all statuses stores many documents that never appear on that dashboard.

Candidate partial index:

```sql
CREATE INDEX ix_open_orders_tenant_created
ON `commerce`.`sales`.`orders`(
    `tenantId`, `createdAt` DESC
)
WHERE `_class` = "salesOrder"
  AND `status` = "OPEN"
  AND `deleted` = FALSE;
```

Matching query:

```sql
SELECT META(o).id AS orderId, o.createdAt
FROM `commerce`.`sales`.`orders` AS o
WHERE o._class = "salesOrder"
  AND o.status = "OPEN"
  AND o.deleted = FALSE
  AND o.tenantId = "TENANT-A"
ORDER BY o.createdAt DESC
LIMIT 20;
```

**Potential benefit:** fewer indexed documents, reducing storage and scanned entries for matching queries. **Trade-off:** extra work when documents transition from `OPEN` to `PAID` or `deleted` changes from `FALSE` to `TRUE`, since documents enter or leave the predicate set.

### 8.1. Do Not Turn Dynamic Conditions into Incomplete Indexes

If an API accepts arbitrary `status` values, a partial index holding only `OPEN` cannot serve `PAID` or `SHIPPED`. Moreover, in prepared SQL++ with `status = $status`, the optimizer cannot necessarily prove the parameter is always `OPEN` to choose the partial index.

Hence, partial indexes reduce cost when **query patterns are genuinely static**, but cannot replace general secondary indexes.

### 8.2. Watch the Real Discriminator

The `_class` value written by Spring Data may be a full Java class name or an alias depending on configuration. If using `@TypeAlias("salesOrder")`, verify persisted JSON documents and repository-generated SQL++. A partial index with a mismatched predicate value may be ignored by the optimizer or exclude needed data.

## 9. Array Indexes and Cardinality: One Document Can Emit Many Entries

An order holds an `items` list. To search orders by SKU, you can create:

```sql
CREATE INDEX ix_orders_item_sku
ON `commerce`.`sales`.`orders`(
    DISTINCT ARRAY item.sku FOR item IN items END
);
```

Query:

```sql
SELECT META(o).id AS orderId
FROM `commerce`.`sales`.`orders` AS o
WHERE ANY item IN o.items
      SATISFIES item.sku = "SKU-42"
      END;
```

Unlike a single scalar index, each document does not produce just **one** entry. Entry count depends on the number of values extracted from the array, `DISTINCT ARRAY` vs. `ALL ARRAY`, and array structure.

### 9.1. Element Count vs. Distinct SKUs

Example of three documents:

| Document | `items` | Distinct SKU Count | Notes |
| --- | --- | ---: | --- |
| A | 1 item | 1 | Small |
| B | 20 items, 20 distinct SKUs | 20 | Many index values |
| C | 20 items, same 1 SKU repeated | 1 | `DISTINCT ARRAY` can avoid duplicate entries per value within the document |

With `ALL ARRAY`, repeated values may be retained to support matching query forms; in workloads with many repeated items, entry counts differ from `DISTINCT ARRAY`. Do not claim exact physical entry counts from this table alone, as they also depend on version, index expression, and storage engine.

### 9.2. Array Mutations Can Cost More Than Scalar Fields

When adding, removing, or editing `items` elements, the Index Service must adjust values extracted from the array. If a document contains hundreds of items and multiple indexes extract `sku`, `quantity`, and `price`, update overhead can grow substantially.

Therefore:

1. Create array indexes only for queries that truly need them.
2. Choose matching expressions and `ANY`/`UNNEST` forms so the optimizer can use them.
3. Choose `DISTINCT` or `ALL` by semantics, not `ALL` simply because it "keeps more data."
4. Measure array length distributions (p50/p95/max) and distinct value counts.
5. For massive arrays or multi-dimensional hot queries, consider a separate read model if index cost becomes unsuitable.

## 10. Estimating Storage Using a Relative Model

### 10.1. Mental Formula, Not an Exact Sizing Algorithm

For initial planning, you can estimate relatively:

\[
\text{Index size} \approx
\sum_{\text{index } j}
\left(
\text{entry count}_j
\times
\text{average size per entry}_j
\right)
\times
\text{storage/replica factor}
\]

Where:

- **Entry count** depends on documents matching predicates and values generated by arrays/expressions.
- **Size per entry** depends on index keys, document ID, encoding, metadata overhead, and storage engine.
- **Storage/replica factor** is a mental placeholder for replicas and overhead; never treat it as a fixed constant valid across all versions and topologies.

This is **not a replacement for Couchbase sizing tools**. You cannot simply multiply document count × key count × a byte constant and expect accuracy; observe real post-build index sizes and follow sizing guidance for your deployed version and engine.

### 10.2. A *Hypothetical* Quantitative Scenario

Suppose there are **1 million documents**, each averaging 6 items with 5 distinct SKUs. Consider three indexes:

| Hypothetical Index | Pre-Overhead Entry Scaling Logic | What to Measure in Practice |
| --- | --- | --- |
| Single `tenantId` | Roughly scales with qualifying documents | Key/ID lengths and entry policy |
| Partial `status = OPEN`, say 10% of documents | Scales with roughly 100,000 matching documents | Real match ratio and status churn |
| `DISTINCT ARRAY item.sku` | Can scale with roughly 5 million distinct per-document SKU values | Array lengths, value repetition, expression/engine |

The numbers in this table are **hypothetical scenario figures for reasoning**, not real capacity forecasts or exact internal entry guarantees. Even within a 1-million-order dataset, arrays of 1–2 items versus 50–100 items have vastly different impacts on array indexes.

### 10.3. Inputs to Collect for Sizing

- Current and projected document counts in 6–12 months **per collection**.
- Percentage of documents matching partial predicates.
- Lengths, distinct value counts, and distributions of indexed arrays.
- Average length of string keys and document IDs.
- Index count, replica/partition count, and Index Service options.
- Mutation rates and proportions of inserts, updates, deletes, and TTL expirations.
- Concurrent Query/Index Service load, HA requirements, and growth headroom.
- Real post-build disk, memory, fragmentation/compaction, and write throughput metrics.

## 11. Index Service, Replicas, Partitions, and Long-Term Maintenance

### 11.1. Indexes Do Not Use Disk Alone

Indexes need resources to serve scans, process mutations, and maintain state. Depending on configuration and engine, the Index Service uses memory and storage differently. If adding indexes pushes demand past allocated capacity, index scan latency or mutation catch-up lag can climb.

Do not rely on a single memory/disk threshold across every Couchbase version. Monitor metrics exposed by your live cluster, identify CPU, memory, disk I/O, or network bottlenecks, and plan capacity headroom.

### 11.2. Replicas Improve Availability at Additional Resource Cost

Secondary index replicas can improve availability/failover according to deployment features and topology. In return, each copy must be stored and maintained. Never size total index storage from **one** copy when replicas are enabled.

Index replicas do not replace backups/recovery and do not fix broken SQL++ logic.

### 11.3. Partitions Do Not Make Costs Vanish

Partitioning can distribute index structures or load as supported by Couchbase, yet total index data must still be stored and maintained. Distributing load only helps when topology/config and workload match. Account for operational complexity, distribution, and node-failure recovery.

### 11.4. Fragmentation, Compaction, and Maintenance Time

As documents change continuously, index storage engines perform space management, compaction, or structural maintenance according to version mechanics. Those background operations can affect disk I/O or latency if a cluster runs near capacity.

Specifically, adding a large index lengthens build/rebalance times and increases data moved during operational tasks. Include index creation in capacity planning, not just in code release schedules.

## 12. Measuring Impact: You Need Both Read and Write Measurements

Never judge an index by saying "the new query is 2x faster" without knowing how write throughput and resource usage changed.

### 12.1. Metrics to Watch

| Category | What to Measure | Question to Answer |
| --- | --- | --- |
| SQL++ reads | Latency p50/p95/p99, timeouts, error rate | Did the new index improve the critical endpoint? |
| Execution plan | `IndexScan`, `spans`, `Fetch`, `Order`, `covers` | Does the query actually use the index and reduce work? |
| Index scans | Entries scanned / rows returned, scan time | Is it scanning excessive entries to return few rows? |
| KV writes | Mutations/s, write latency, error/conflict rate | Was the write path degraded or did conflicts rise? |
| Index Service | CPU, memory, disk usage/I/O, queue/lag via supported metrics | Is the index keeping up with mutations with sufficient capacity? |
| Storage | Sizes of indexes, replicas, growth over time | Does footprint match projections? |
| Operations | Build duration, `online` state, DDL/rebalance errors | Did deployment and recovery risk increase? |
| Consistency | Wait time at required consistency level | Are queries waiting too long for index catch-up? |

Exact metric names differ across Couchbase versions, observability tools, and deployments. Do not invent endpoint names or metric APIs; use your available dashboards/telemetry and verify what each metric measures.

### 12.2. Verify Indexes Exist on the Exact Keyspace

```sql
SELECT name, state, is_primary, index_key, condition,
       bucket_id, scope_id, keyspace_id
FROM system:indexes
WHERE bucket_id = "commerce"
  AND scope_id = "sales"
  AND keyspace_id = "orders";
```

The catalog provides a **structural inventory**, not an automatic list of redundant indexes. An index present in the catalog may go unselected by the optimizer; a frequently selected index may serve a low-value query relative to its maintenance cost.

### 12.3. Run `EXPLAIN` on the Real SQL++

```sql
EXPLAIN
SELECT META(o).id AS orderId, o.createdAt, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

Record the selected index, tightness of `spans`, presence of `Fetch` and `Order`, and where `LIMIT` is applied. If the new index does not appear in the plan, never mark the effort successful just because the index is `online`.

### 12.4. Query Profile Provides Real Execution Numbers

`EXPLAIN` is the expected plan, not a complete count of entries read in an execution. Query Profile or equivalent profiling tools reveal actual work and per-operator timings.

In particular, when comparing two indexes, never change parameters, projection, consistency, and dataset simultaneously and credit the difference to the index. Keep a clean baseline and run controlled comparisons.

## 13. Spring Data Couchbase: How Do Indexes Affect Repositories?

### 13.1. Entity Mapping

Example:

```java
import java.time.Instant;
import java.util.List;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@TypeAlias("salesOrder")
@Scope("sales")
@Collection("orders")
public class SalesOrder {
    @Id
    private String id;
    private String tenantId;
    private String customerId;
    private String status;
    private Instant createdAt;
    private Instant updatedAt;
    private long total;
    private boolean deleted;
    private List<OrderItem> items;

    // Constructors, getters, setters omitted.
}
```

`OrderItem` is an illustrative value object type. Bucket `commerce` is determined by the application's Couchbase configuration, not inferred solely from `@Scope`/`@Collection`.

If a repository updates `status` continuously, every index keyed or predicated on `status` must be maintained. Having a dozen overlapping indexes on that field can raise update cost while not every index delivers proportional read value.

### 13.2. Derived Repository Queries

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface SalesOrderRepository
        extends CouchbaseRepository<SalesOrder, String> {

    List<SalesOrder> findByTenantIdAndStatusOrderByCreatedAtDesc(
        String tenantId, String status
    );

    List<SalesOrder> findByTenantIdAndCustomerId(
        String tenantId, String customerId
    );
}
```

Both methods can generate property-based SQL++ and leverage different indexes. Indexes created by annotations or manual DDL are treated identically by the Query Service as structures on the target collection. The framework does not automatically make **every** derived query cheap merely because the model uses `@QueryIndexed`.

### 13.3. `@Query` and Entity Filters

```java
import java.util.List;
import org.springframework.data.couchbase.repository.Query;

public interface SalesOrderRepository
        extends CouchbaseRepository<SalesOrder, String> {

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
           "AND tenantId = $1 AND status = $2 " +
           "ORDER BY createdAt DESC LIMIT 20")
    List<SalesOrder> findRecent(String tenantId, String status);
}
```

`#{#n1ql.selectEntity}` selects fields for mapping, while `#{#n1ql.filter}` can inject an entity type condition. A `_class` filter in the real query can affect partial index eligibility; selecting full entities can prevent an index from covering the projection even if it holds all filter keys.

To decide which indexes to add or drop, capture the **actual SQL++**, not just method names or Java fields.

### 13.4. `CouchbaseTemplate` and Reactive APIs

`CouchbaseTemplate` fits flexible queries or projections. When a template sends SQL++ through the Query Service, indexes still must properly support `WHERE`, `ORDER BY`, and `SELECT`. Using templates does not bypass index maintenance costs.

`ReactiveCouchbaseRepository` or reactive APIs help handle asynchronous I/O, yet do not shrink indexes or give the Index Service extra capacity. Under high concurrency, simultaneous query and mutation workloads can expose Index Service bottlenecks; measure on the Couchbase side, not only reactive stream throughput in Java.

## 14. KV Writes, CAS, Transactions, and TTL: Impact on the Index Set

### 14.1. KV Reads by ID Do Not Need a GSI

If a request only needs:

```java
repository.findById("order::1001");
```

the access path is normally a KV lookup by document ID, requiring no SQL++ secondary index. Therefore, avoid adding GSIs solely to serve `findById` operations where the key is already known.

### 14.2. CAS: Handles Conflicts, Does Not Reduce Index Count

Suppose two requests update status and cart items on the same document. **CAS** detects version changes so the application can retry or report a conflict. CAS does not eliminate index maintenance after a mutation succeeds.

If an update is rejected due to a CAS mismatch, it is not a committed data change that GSIs must reflect. Once a retry succeeds and the document changes, affected indexes must update to reflect the new value via Couchbase's update mechanism.

### 14.3. Transactions: Atomicity Does Not Mean "Free" Index Queries

Transactions are used when a group of operations requires atomicity within Couchbase-supported scopes. When a transaction modifies documents, data must still be indexed accordingly once committed. Indexes do not replace transactions; conversely, using transactions does not remove the maintenance cost of having many GSIs.

When using SQL++ inside or after transactions, check exact API and version consistency semantics. Never assume every SQL++ query gets read-your-writes automatically just because GSIs exist.

### 14.4. TTL and Deletions

Documents expired by TTL or explicitly deleted cease to be valid collection records. Indexes must reflect that via maintenance. In collections with high TTL churn, keeping many indexes on very short-lived documents can consume substantial resources.

The fix is not necessarily dropping TTL: evaluate query needs during the document's short lifespan, storing historical data in another collection, and keeping only truly needed indexes per collection.

### 14.5. Scan Consistency and Index Lag

Because GSIs update asynchronously, after `save`, the Query Service may temporarily read stale data under speed-prioritizing consistency:

| Scan Consistency | Impact |
| --- | --- |
| `NOT_BOUNDED` | Does not wait for indexes to catch up with new mutations at query time; faster, though results may be temporarily stale |
| `REQUEST_PLUS` | Waits for indexes to catch up with relevant mutations before running; fresher, though latency may increase |

When adding many indexes or increasing mutation load, watch catch-up behavior and wait times for queries requiring stronger consistency. **Do not** claim adding indexes always makes `REQUEST_PLUS` slow; real impact depends on available resources and actual backlog.

## 15. Workflow for Auditing Redundant and Low-Value Indexes

An audit can follow these steps:

### Step 1 — Inventory by Exact Keyspace

From `system:indexes`, list indexes per bucket/scope/collection with name, keys, predicate, and state. If the same bucket holds `sales.orders` and `archive.orders`, never merge them—both collections have independent workloads and indexes.

### Step 2 — Map Queries ↔ Indexes

For each endpoint/job/report, record:

- Actual SQL++ with parameters, entity type filter, and projection.
- Frequency, payload size, latency, and SLA.
- Actual index selected per `EXPLAIN`.
- Scanned entries, `Fetch`, `Order`, and query rate/share.
- Candidate indexes a query could switch to if DDL changed.

If an index shows no frequent queries, **that alone is not enough to delete it immediately**: it may serve rare batch jobs, incident fallback, or an app version outside the observation window.

### Step 3 — Find Overlapping Relationships

For example, `(tenantId)`, `(tenantId,status)`, and `(tenantId,status,createdAt)`. Analyze whether a longer index can replace shorter ones for critical patterns. Check `ORDER BY` cases missing a middle key and `Fetch`/projection effects.

### Step 4 — Evaluate Benefit vs. Cost

A decision matrix:

| Index | Primary Query Pattern | Read Benefit | Cost / What to Watch | Tentative Decision |
| --- | --- | --- | --- | --- |
| `(tenantId,status,createdAt DESC)` | Order list | Good filter/sort | Status changes and entry cost | Keep if query is hot |
| `(tenantId)` | Tenant-only filter | Light scan possible | May overlap | Compare before dropping |
| `(tenantId,status,createdAt DESC,total,currency)` | List with total | Reduces `Fetch` | Wide, `total` can change | Benchmark |
| `DISTINCT ARRAY item.sku` | Find orders by SKU | Array filtering | Many entries when items are large | Keep if feature is critical |
| Partial `OPEN` | Open orders dashboard | Smaller if `OPEN` is rare | Enters/leaves predicate on status change | Keep when predicate is static |

### Step 5 — Test Changes Under Control

Never delete an index before identifying dependent queries. First build the replacement design on staging, verify plans and workload; if introducing a new index in production, use a controlled rollout.

### Step 6 — Retire and Monitor

Once confirmed zero dependencies remain and a recovery plan exists, drop the index via an approved DDL workflow. Afterward, monitor query timeouts, latency, scans, Index Service metrics, and the write path for regressions.

## 16. Adding Indexes Under Control in Production

### 16.1. Design and Estimate Before Creating

An index creation request should state:

1. Exact keyspace and business owner.
2. Actual SQL++ to optimize; specifically `WHERE`, `ORDER BY`, `SELECT`, and consistency level.
3. Proposed index: key order, partial predicate, array expression, and projection.
4. Expected impact on storage, mutations, write throughput, and Index Service.
5. Acceptance criteria: query latency, scanned entries, write p95, resources.
6. Deployment plan, readiness gate, rollback, and criteria for dropping old indexes.

Never substitute "adding an index is always faster" for measurable acceptance criteria.

### 16.2. Proactively Orchestrate Builds

On supporting clusters and versions, separate declaration from building:

```sql
CREATE INDEX ix_orders_tenant_status_created_v2
ON `commerce`.`sales`.`orders`(
    `tenantId`, `status`, `createdAt` DESC
)
WITH {"defer_build": true};
```

At the approved window:

```sql
BUILD INDEX ON `commerce`.`sales`.`orders`(
    `ix_orders_tenant_status_created_v2`
);
```

Wait for the index to become usable via `system:indexes` with a deadline and error handling. Never simply `sleep` a fixed interval and enable the endpoint.

### 16.3. Expand → Verify → Switch → Observe → Contract

```mermaid
flowchart LR
    A["Keep old index"] --> B["Create/build new index"]
    B --> C["Online + EXPLAIN + measure load"]
    C --> D["Canary / enable new query"]
    D --> E["Monitor reads and writes"]
    E --> F["Drop old index when no dependencies remain"]
```

**Expand:** keep the old access path while the new index builds. **Verify:** check `index_key`/`condition`, `online`, `EXPLAIN`, and test data. **Switch:** enable the new query via feature flag/canary if appropriate. **Observe:** measure both reads and writes, lag, and resources. **Contract:** drop the old index only after auditing all dependencies.

### 16.4. DDL Privileges

Index management is a data infrastructure operation. In production, use a scoped DDL deployment account/pipeline separate from runtime accounts needing only KV/Query. Spring Data Couchbase offers `@QueryIndexed`/`@CompositeQueryIndex` and `autoIndexCreation()` in supported versions, yet you should not rely on every application replica starting up to auto-create large indexes without control.

Multiple app instances bootstrapping simultaneously can trigger duplicate creation requests or make build timing hard to control. Never treat annotations as a migration system replacing your entire index deployment process.

## 17. Practice Exercise: How Much Faster Are Reads, How Much Costlier Are Writes?

Goal: experiment on one collection with at least three index types to observe how **total cost** shifts. Never execute DDL on a production cluster without authorization and change approval.

### 17.1. Prepare Dataset

Create data in `commerce.sales.orders` with:

- Multiple tenants of varying sizes.
- Uneven `status` distribution across `OPEN`, `PAID`, and `SHIPPED`.
- 1–50 `items` elements per document, with some repeated SKUs.
- A steady rate of documents updating `status`/`total`.

Ensure enough data so Query Profile and Index Service metrics reflect real differences rather than a few dozen cached documents.

### 17.2. Baseline Without New Covering/Array Indexes

Keep an index suited to the list query:

```sql
CREATE INDEX ix_lab_orders_list_basic
ON `commerce`.`sales`.`orders`(
    `tenantId`, `status`, `createdAt` DESC
);
```

Run a list query:

```sql
EXPLAIN
SELECT META(o).id AS id, o.createdAt, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

Record the plan, Query Profile, and write measurements under constant load: write p95, mutation throughput, Index Service CPU/I/O, and index size.

### 17.3. Add a Covering Index

```sql
CREATE INDEX ix_lab_orders_list_cover
ON `commerce`.`sales`.`orders`(
    `tenantId`, `status`, `createdAt` DESC, `total`
);
```

Once built and online, rerun the query. Check `Fetch`, `covers`, and latency. Simultaneously repeat the write workload—especially updating `status` or `total`—to observe Index Service and write-path effects. Never draw conclusions if pre/post workloads differ in data distribution or request volume.

### 17.4. Add an Array Index

```sql
CREATE INDEX ix_lab_orders_items_sku
ON `commerce`.`sales`.`orders`(
    DISTINCT ARRAY i.sku FOR i IN items END
);
```

Measure:

```sql
EXPLAIN
SELECT META(o).id AS id
FROM `commerce`.`sales`.`orders` AS o
WHERE ANY i IN o.items
      SATISFIES i.sku = "SKU-42"
      END;
```

Compare entry count and index size for documents with 1, 10, and 50 items; test array updates. Note that `EXPLAIN` may select another existing index; verify the actual `IndexScan` and use Query Profile.

### 17.5. Test a Partial Index

```sql
CREATE INDEX ix_lab_orders_open_tenant_created
ON `commerce`.`sales`.`orders`(
    `tenantId`, `createdAt` DESC
)
WHERE `status` = "OPEN"
  AND `deleted` = FALSE;
```

Run a query matching the predicate and inspect index size when `OPEN` is a small fraction of all documents. Update many orders `OPEN → PAID` to observe entry and resource changes. Remember that dynamic-status queries will not automatically use this partial index.

### 17.6. Results Table to Fill After Running

| Configuration | Chosen Index | Query p95 | KV Write p95 | Index Size | Index Service CPU/I/O | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| Baseline | Not measured | Not measured | Not measured | Not measured | Not measured | Existing single/composite index |
| + Covering | Not measured | Not measured | Not measured | Not measured | Not measured | Test reducing `Fetch` |
| + Array | Not measured | Not measured | Not measured | Not measured | Not measured | Evaluate many items |
| + Partial | Not measured | Not measured | Not measured | Not measured | Not measured | Test `OPEN` status |

**Never enter fabricated numbers as experimental results.** "Not measured" cells distinguish data to be collected from theoretical examples.

### 17.7. Discussion and Decision

Suppose lab data shows the covering index noticeably speeds up the list query, yet the improvement is modest compared to the extra resource use while writes are already near capacity. Should you keep the index? The answer depends on SLAs, real read/write load, and capacity headroom—not on a single `EXPLAIN` result.

Conversely, a small partial index serving a very hot dashboard can yield an excellent cost/benefit ratio even with entry maintenance on status changes. Weigh **status transition frequency**, the fraction of matching documents, and query latency.

## 18. Self-Check Questions

1. Why can adding more secondary indexes improve SQL++ queries while increasing write-time pressure on the Index Service?
2. How does "GSIs are updated asynchronously" differ from `save(...)` succeeding at the KV layer?
3. Why can't you claim every mutation rewrites every index in full?
4. Does a longer composite index always effectively replace an index containing only its prefix? Give an `ORDER BY` counterexample.
5. Covering indexes reduce `Fetch`, yet what additional costs do they introduce?
6. When does a partial index reduce index size? What happens when a document leaves the predicate?
7. Why can an array index on a 50-item array cost more than a scalar index on `tenantId`?
8. Why must you measure both element counts and distinct values in arrays when sizing an array index?
9. How do index replicas and partitions affect sizing and operations?
10. When an index does not appear in `EXPLAIN`, is that enough evidence to drop it immediately?
11. Why should you measure read p95, write p95, index disk/CPU, and scan consistency wait together?
12. When can KV `findById` avoid the need to create an index just for reading a detail page?
13. During a rolling deployment, why should you keep the old index for a period after creating the new index?
14. Do TTL, CAS, and transactions eliminate index maintenance overhead after a committed mutation?

## 19. Conclusion

**Adding an index is a trade-off decision, not a cost-free optimization.** A secondary index must be built, stored, updated on mutations, monitored, and lifecycle-managed. Composite indexes can overlap in functionality, covering indexes reduce `Fetch` at the expense of width, partial indexes shrink the indexed set yet require matching predicates, and array indexes can produce multiple entries per document.

In **Spring Data Couchbase**, start from the real SQL++ of repositories, `@Query`, and `CouchbaseTemplate`, identify which index the Query Service uses with `EXPLAIN`, and measure read queries, KV writes, Index Service resources, and data freshness together. Retain only indexes delivering clear value for your workload, manage every change via controlled rollouts, and retire redundant indexes only after auditing dependencies. That is the foundation for a system that achieves both **fast reads** and **stable writes** with predictable storage and operational costs.
