# The Role of Indexes for Repository and SQL++ Queries in Spring Data Couchbase

In Couchbase, a conditional query may return the correct data yet still be very slow if the system has to scan too many documents. An **index** helps the Query Service locate documents that match the conditions without scanning the entire collection. With **Spring Data Couchbase**, understanding indexes is especially important because seemingly simple repository methods like `findByCustomerIdAndStatus(...)` are often translated into **SQL++** queries.

This lesson belongs to the **Indexes** chapter of the **SPRING_DATA_COUCHBASE** module. The focus is on the relationship between document mapping, repositories, `CouchbaseTemplate`, SQL++, index selection, and their impact on performance, consistency, and operational cost. The examples use the bucket `commerce`, scope `sales`, and collection `orders`; adjust these names to match your actual environment.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish between **key-value (KV)** operations by document ID and **SQL++** queries that require an index.
- Explain why repository queries can fail or run slowly when a suitable index is missing.
- Design secondary indexes, composite indexes, and conditional indexes based on `WHERE`, `ORDER BY`, and `SELECT` patterns.
- Use `EXPLAIN` to verify which index Couchbase selects, and whether original document fetches or extra sorting are needed.
- Identify the impact of document updates, TTL, query consistency, and reactive APIs on indexing strategy.

## 2. Where Do Indexes Fit in the Data Access Flow?

Couchbase organizes data as **bucket → scope → collection → document**. Each document has a **unique ID within its collection** and JSON fields. There are two access paths to distinguish:

| Access Method | Spring Data Example | How Couchbase Finds Data | Needs SQL++ Index? |
| --- | --- | --- | --- |
| KV by ID | `repository.findById("order::1001")`, `save(...)`, `deleteById(...)` | Look up by document key via the Data Service | **No** |
| Repository query by property | `findByCustomerIdAndStatus(...)` | Generate and execute SQL++ through the Query Service | **Usually yes** |
| `@Query` / `CouchbaseTemplate` running SQL++ | `WHERE customerId = $1` | Query Service plans execution based on available indexes | **Usually yes** |
| SQL++ with `USE KEYS` | `SELECT ... USE KEYS "order::1001"` | Query Service accesses known keys | Does not need a GSI for the key condition, though SQL++ overhead still applies |

> **Remember:** Fast `findById` does not mean `findByStatus` will be fast. The two calls may go through completely different lookup mechanisms.

Overview of the processing flow:

```mermaid
flowchart TD
    A["Spring Data Call"] --> B{"Document ID known?"}
    B -->|"Yes: findById / save / deleteById"| C["Data Service: KV access"]
    B -->|"No: derived query / @Query / Template SQL++"| D["Query Service: parse SQL++"]
    D --> E["Optimizer inspects indexes and statistics"]
    E --> F["Scan matching index"]
    F --> G["Fetch original documents when needed, filter, sort, return results"]
```

### Primary index and secondary index

- **Primary index** lists document keys to support general SQL++ queries. It is often useful for data exploration or development environments, but it can lead to scanning a very large number of records; it should not be treated as the default solution for production queries.
- **Secondary index / Global Secondary Index (GSI)** organizes JSON field values to locate documents by conditions such as `customerId`, `status`, or `createdAt`. This is the main tool for optimizing most property-based repository queries.
- **Composite index** is a secondary index consisting of multiple keys in a specified order. The key order determines which filter and sort patterns can effectively leverage the index.

Example of creating a primary index for a collection (for illustration only):

```sql
CREATE PRIMARY INDEX ix_orders_primary
ON `commerce`.`sales`.`orders`;
```

For real systems, start from the **query patterns you need to serve** and then create specific secondary indexes.

## 3. From Documents and Repositories to Actual Queries

Suppose the `commerce.sales.orders` collection contains a document like this (with ID `order::1001`):

```json
{
  "_class": "com.example.sales.Order",
  "customerId": "C-42",
  "status": "PAID",
  "createdAt": "2026-11-01T09:00:00Z",
  "total": 950000,
  "items": [
    { "sku": "SKU-9", "quantity": 2 }
  ]
}
```

Here, `createdAt` is an ISO-8601 timestamp string normalized to UTC; if using strings for comparison/sorting, you must keep the format and time zone consistent. The `_class` field name and value are examples of type metadata that Spring Data Couchbase may store for entity mapping; the actual value depends on configuration and `@TypeAlias`.

Illustrative entity and repository (constructors, getters/setters omitted):

```java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

@Document
@Scope("sales")
@Collection("orders")
public class Order {
    @Id
    private String id;
    private String customerId;
    private String status;
    private Instant createdAt;
    private long total;
}

public interface OrderRepository extends CouchbaseRepository<Order, String> {
    List<Order> findByCustomerIdAndStatusOrderByCreatedAtDesc(
        String customerId, String status
    );
}
```

The example also needs `import java.util.List;`; the corresponding bucket is configured in the application. Field names and timestamp storage format must be consistent between the entity and the actual data.

When calling:

```java
repository.findById("order::1001");
repository.findByCustomerIdAndStatusOrderByCreatedAtDesc("C-42", "PAID");
```

The first call looks up by ID using KV. The second call is a **derived query**: Spring Data generates a SQL++ statement from the method name, uses the Query Service, and needs an execution plan that can utilize an index. The actual SQL++ form may contain an entity type discriminator condition (such as `_class`) and metadata fields for mapping; to see the exact query, enable query logging and inspect the generated statement.

A functionally equivalent SQL++ query:

```sql
SELECT META(o).id AS orderId,
       o.customerId, o.status, o.createdAt, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = "C-42"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

Suppose the order list feature always filters by customer, then by status, and then retrieves the most recent orders. A reasonable starting index is:

```sql
CREATE INDEX ix_orders_customer_status_created
ON `commerce`.`sales`.`orders`(
    `customerId`,
    `status`,
    `createdAt` DESC
);
```

Couchbase can locate the key range for customer `C-42`, narrow it further by status `PAID`, and leverage the `createdAt` order if the plan meets the conditions for using index order. The final decision is made by the optimizer: **creating an index does not guarantee every query will choose it**.

## 4. Designing Indexes from Query Patterns

### 4.1. Prioritizing Filter Conditions and Key Order

To choose keys for a composite index, consider:

1. **Equality conditions (`=`)**: the set of fields frequently filtered together. In the example above, `customerId` is usually more selective than `status`, making it a good candidate for the leading key.
2. **Range conditions** such as `createdAt >= ...`, `< ...` and `ORDER BY` requirements: consider placing the timestamp field after equality conditions to narrow the scan range and support return ordering.
3. **Other queries sharing the index**: an index `(customerId, status, createdAt)` is useful for filtering by `customerId` or `customerId + status`, but that does not mean it is optimal for a query **filtering only by `status`**.
4. **Selectivity, data distribution, and write volume**: low-cardinality fields like `status` are typically less selective on their own; every additional index must also be maintained whenever a document changes.

A way to map requirements to an initial design:

| Common Query Pattern | Candidate Index | Notes |
| --- | --- | --- |
| `customerId = ?` | `(customerId)` | Use a single-field index if no other filtering/sorting is needed |
| `customerId = ? AND status = ? ORDER BY createdAt DESC` | `(customerId, status, createdAt DESC)` | Fits the customer order list pattern |
| `status = ? AND createdAt >= ?` | `(status, createdAt)` | Consider separately if an admin page filters all orders by status |
| `status = "OPEN" AND customerId = ?` | Partial index with condition `status = "OPEN"` | Useful when queries target a fixed subset of open orders |
| `ANY i IN items SATISFIES i.sku = ? END` | Array index on `items[*].sku` | A regular index on the array field does not replace a properly patterned array index |

These are **design candidates**, not rigid rules. If the application has two screens with different query conditions, two separate indexes may be required. Before creating them, check data volume, call frequency, and `EXPLAIN` for each query pattern.

### 4.2. Partial Indexes for Frequently Queried Document Subsets

If nearly every operational query targets `OPEN` orders, you can create an index containing only this subset:

```sql
CREATE INDEX ix_orders_open_customer_created
ON `commerce`.`sales`.`orders`(`customerId`, `createdAt` DESC)
WHERE `status` = "OPEN";
```

A query with a matching fixed condition:

```sql
SELECT META(o).id, o.customerId, o.createdAt
FROM `commerce`.`sales`.`orders` AS o
WHERE o.status = "OPEN"
  AND o.customerId = "C-42"
ORDER BY o.createdAt DESC;
```

For the optimizer to choose a partial index, the query condition must **imply the index predicate**. With a dynamic condition such as `status = $status`, especially when planning a prepared statement, do not assume the partial index can be used for every value; inspect the plan on the actual query. A partial index reduces the scope of indexed documents, but it will not serve queries that do not satisfy the predicate.

### 4.3. Array Indexes for Nested Data

When searching for orders by a SKU inside the `items` array, consider an array index:

```sql
CREATE INDEX ix_orders_item_sku
ON `commerce`.`sales`.`orders`(
    DISTINCT ARRAY item.sku FOR item IN items END
);

SELECT META(o).id AS orderId
FROM `commerce`.`sales`.`orders` AS o
WHERE ANY item IN o.items SATISFIES item.sku = "SKU-9" END;
```

The array index expression and the `ANY ... SATISFIES ... END` expression must be compatible so the optimizer can utilize the index. For complex arrays or combinations with `status`, verify with `EXPLAIN` instead of assuming the index will match.

### 4.4. Covering Indexes: Reducing Original Document Fetches

An index can include all fields that a query needs to return, allowing the plan to avoid fetching JSON from the Data Service (**covering index**). For example, for a screen that only needs `customerId`, `status`, `createdAt`, `total`:

```sql
CREATE INDEX ix_orders_list_cover
ON `commerce`.`sales`.`orders`(
    `customerId`, `status`, `createdAt` DESC, `total`
);

SELECT o.customerId, o.status, o.createdAt, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = "C-42" AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

Only call it *covering* after inspecting the plan and confirming that all required fields are served from the index with no unnecessary `Fetch` step. A repository returning a **full entity** usually needs additional fields/metadata for mapping, so an index does not automatically cover a repository query. Adding too many fields to an index increases its size and maintenance cost; prioritize read-heavy screens that only need a small projection.

## 5. Do `@Query` and `CouchbaseTemplate` Change Index Requirements?

No. **The query mechanism depends on the SQL++ sent to Couchbase**, not on whether the statement comes from a derived repository method, `@Query`, or `CouchbaseTemplate`.

Example repository using `@Query` to control conditions and result limits:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.Query;

public interface OrderRepository extends CouchbaseRepository<Order, String> {
    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
           "AND customerId = $1 AND status = $2 " +
           "ORDER BY createdAt DESC LIMIT 20")
    List<Order> findLatestOrders(String customerId, String status);
}
```

Here, `#{#n1ql.selectEntity}` and `#{#n1ql.filter}` are Spring Data Couchbase mapping helper expressions: they help generate the `SELECT`/`FROM` clause and entity filter appropriate for the context. They do **not** create indexes automatically. Use parameters `$1`, `$2` to pass values instead of directly concatenating user input strings into SQL++.

Similarly, if you use `CouchbaseTemplate` to execute SQL++ via the query API of your Spring Data version, that command still goes through the Query Service and optimizer. Separate application API decisions from GSI design decisions; use `EXPLAIN` on the actual SQL++ to evaluate.

### The `_class` Condition in Spring Data

Spring Data Couchbase may store entity type information in `_class`, and repository-generated SQL++ queries may add a filter on this type. That raises two questions when designing indexes:

- Does the collection hold **one document type or multiple types**? If there are multiple types, the `_class` filter can change the number of documents scanned.
- Should the plan rely solely on indexes of business fields, or would it benefit from adding `_class` to a composite index? Only include `_class` when the generated query, data, and `EXPLAIN` show it helps; do not lock into a key order just because of a code example.

When comparing a hand-written query in Query Workbench with a repository query, remember to check **the type condition, projection, and pagination** so you do not draw false conclusions about performance.

## 6. Using `EXPLAIN` to Check Whether an Index Is Used

Example of inspecting the plan for the order list query:

```sql
EXPLAIN
SELECT META(o).id AS orderId,
       o.customerId, o.status, o.createdAt, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = "C-42"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

In the plan JSON, look for the following indicators (operator names may vary across Couchbase versions):

| Plan Indicator | What to Check |
| --- | --- |
| `IndexScan` / `IndexScan3` | Which index is being scanned, and is it the designed index? |
| `PrimaryScan` or primary index scan | The query is examining a broad set of documents; consider a pattern-matched secondary index |
| `spans` / index scan ranges | Is the index narrowed by `customerId` and `status`, or scanning nearly everything? |
| `Fetch` | Does it have to read the original JSON because the index does not cover all needed fields? |
| `Order` / sort step | Does it have to perform extra result sorting even though the index contains `createdAt`? |
| `Filter`, `Limit` | Where are remaining conditions applied after the scan and where is the row limit applied? |

In addition to `EXPLAIN`, use **Query Workbench/Query Profile** or available metrics collection to inspect the number of index items scanned, documents fetched, execution time, wait time, and resource usage. Run with representative data: with only 10 documents, a full scan may look fast but will degrade as the count grows large.

A metadata query helps check index names and states:

```sql
SELECT name, state, index_key, condition
FROM system:indexes
WHERE bucket_id = "commerce"
  AND scope_id = "sales"
  AND keyspace_id = "orders";
```

An index needs to be in a usable state, typically `online`, before expecting queries to use it. Issuing `CREATE INDEX` does not mean building and synchronization complete instantaneously.

## 7. Performance, Consistency, and Index Operations

### 7.1. Indexes Speed Up Reads but Incur Write Costs

When inserting, updating, or deleting documents, Couchbase must update the corresponding index entries. Creating many overlapping indexes can increase storage, memory, Index Service resources, and update latency. One well-designed composite index can sometimes replace several single-field indexes, though there is no rule that the fewest indexes is always optimal: you must balance **read latency, write throughput, storage, and real query patterns**.

TTL is also directly related: expired documents are no longer valid records for queries; expiration processing and index updates happen via internal mechanisms. Do not design business logic that expects expirations to be immediately visible in every SQL++ query without accounting for index update lag and consistency levels.

### 7.2. Scan Consistency Is Distinct from Having an Index

A SQL++ query running at the default consistency level usually prioritizes speed and may **not immediately see** a just-completed mutation because indexes update asynchronously. Two common levels:

- `NOT_BOUNDED`: does not wait for the index to catch up with mutations; latency is typically lower, but results may be temporarily stale.
- `REQUEST_PLUS`: waits for the index to catch up with relevant mutations before executing the query; ensures fresher reads, though wait time can increase.

For example, if a service calls `save(order)` and then queries `findByStatus(...)`: the query might not immediately reflect the new document under the default consistency setting. If you only need to read back **the exact document just written**, consider KV `findById` using the known key. If you need a query filtering across multiple documents and require fresh data, configure the corresponding scan consistency in your Spring Data/Couchbase SDK API and measure the latency impact.

**CAS**, transactions, and scan consistency solve different problems: CAS protects concurrent updates on a single document; transactions handle a scope of operations needing atomicity; scan consistency determines how up-to-date the data is when the Query Service reads from an index. Having the right index does not automatically make queries immediately consistent.

### 7.3. Reactive APIs Do Not Replace Indexes

`ReactiveCouchbaseRepository` and reactive APIs help the application manage I/O and backpressure more effectively under high concurrency. However, a SQL++ query that scans too many index entries still puts heavy load on the Query/Index Service even when results are emitted via `Flux` or `Mono`. Optimize **predicates, indexes, projections, limits, and pagination** before expecting reactive APIs to improve the processing time of an expensive query.

### 7.4. Index Lifecycle Governance

For production, you should:

1. Identify queries by screen/API, frequency, filters, and latency requirements; prioritize hot queries.
2. Create and manage indexes through a controlled, environment-specific change process rather than relying on the application to auto-create primary indexes on every startup.
3. Monitor index builds, `online` state, index size, and Index Service resources; consider replicas/partitioning based on version and cluster scale.
4. Measure before and after changes using query profiles/metrics on sufficiently large data, while also monitoring write impact.
5. Only drop old indexes after verifying that no query or service still uses them.

## 8. Common Errors and How to Fix Them

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `findById` is fast, `findByStatus` is slow or reports no index | KV does not use GSI, whereas property queries require an index | Inspect generated SQL++, create a secondary index matching the predicate, run `EXPLAIN` |
| Primary index exists, yet queries get slower over time | Queries are still scanning most of the collection | Create a composite index matching the `WHERE` + `ORDER BY` pattern |
| Index created, but the plan does not choose it | Key order mismatch, incompatible predicate, index not `online`, or optimizer estimates another plan is better | Check `system:indexes`, `spans`, actual predicates, and statistics/metrics |
| Query Workbench is faster than the repository | The repository may add `_class`, fetch the full entity, or use different pagination | Compare the **exact SQL++**, parameters, and projection sent by the application |
| Query returns stale data right after `save` | Asynchronous index updates and scan consistency level | Evaluate `REQUEST_PLUS` or KV lookup by ID depending on requirements |
| Adding many indexes reduces write throughput | Each index adds maintenance work | Consolidate/avoid duplicate indexes after measuring the workload |
| Index contains `createdAt`, yet sorting still happens | Key order, range conditions, or `ORDER BY` are incompatible with the scan order | Inspect the `Order` operator in `EXPLAIN`; redesign key order to match the query |

## 9. Practice Exercise: Choosing Indexes for Three Endpoints

Suppose a sales API has three endpoints:

- `GET /orders/{id}`: read one order by ID.
- `GET /customers/{customerId}/orders?status=PAID`: view paid orders for a customer ordered by most recent.
- `GET /admin/orders?status=OPEN&from=...`: view all open orders starting from a specified timestamp.

**Step 1 — Identify the access path.** The first endpoint uses KV and does not need a GSI. The other two endpoints use SQL++ because they filter on business fields.

**Step 2 — Propose indexes.** For the second endpoint, try `(customerId, status, createdAt DESC)`. For the third endpoint, try `(status, createdAt)` or a partial index if the `OPEN` status is fixed, common, and proven suitable by the plan. Do not assume the second endpoint's index will optimize the third endpoint because its leading key is `customerId`.

**Step 3 — Verify the queries.** Run `EXPLAIN` for each SQL++ query with realistic data, observing the selected index, scan ranges, `Fetch`, sorting, and number of records processed. Compare latency before and after creating the index. If Spring Data adds a `_class` filter, rerun `EXPLAIN` on that corresponding statement.

**Step 4 — Review operational aspects.** If the system writes orders frequently, also measure index maintenance overhead. If an endpoint writes and immediately queries a list, choose scan consistency according to business needs; if you only need to read back a single order with a known ID, using KV is more appropriate.

### Self-Check Questions

1. Why does `repository.findById(id)` not need a secondary index, whereas `findByCustomerId(id)` usually does?
2. When a query filters by `customerId` and `status`, and then sorts by `createdAt DESC`, what is the index `(status, createdAt)` missing compared to `(customerId, status, createdAt DESC)`?
3. Why might an index containing all fields in `WHERE` still show a `Fetch` or `Order` step in the execution plan?
4. Why can `REQUEST_PLUS` affect response time even when the index is well designed?
5. When should you consider an array index or partial index instead of adding another standard single-field secondary index?

**Conclusion:** In Spring Data Couchbase, repository query performance is largely determined by the actual SQL++, index design, and how the Query Service plans execution. Choose KV when the document ID is already known; for property-based queries, go from `WHERE`/`ORDER BY`/`SELECT` patterns to indexes, then verify with `EXPLAIN` and metrics under representative data conditions.
