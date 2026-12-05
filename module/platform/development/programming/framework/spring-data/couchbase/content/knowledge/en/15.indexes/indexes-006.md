# Covering Indexes and Reducing Document Fetches in Spring Data Couchbase

A good secondary index helps Couchbase locate the right documents without scanning an entire collection. However, after finding the document keys, the Query Service may still have to retrieve **the full JSON content from the Data Service** just to read a few extra fields. This fetch step typically appears as **`Fetch`** in the SQL++ execution plan. For a list endpoint called thousands of times per minute, those extra fetches can become a significant cost.

A **covering index** is an index that provides enough information for a query to complete without fetching the original document for that access path. In **Spring Data Couchbase**, understanding covering indexes helps you choose wisely between queries returning **full entities** and queries returning **projections** containing only the fields actually needed by a screen or API.

This lesson belongs to the **Indexes** chapter of the **SPRING_DATA_COUCHBASE** module: building the data layer with document mapping, repositories, `CouchbaseTemplate`, and SQL++; designing buckets/scopes/collections; and optimizing performance, consistency, and operations. Examples also highlight connections with TTL, CAS, transactions, and reactive APIs, with the central focus on **reducing document fetches via indexes**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **index scan**, **document fetch**, and **covering index** in the Query Service.
2. Identify the requirements for an index to cover a query: fields in `WHERE`, `SELECT`, `ORDER BY`, and other expressions must have their required data available from the index or from proven conditions.
3. Design composite indexes that append projection fields, while recognizing when adding too many fields becomes counterproductive.
4. Explain why `findById`, derived repository queries, `@Query`, `CouchbaseTemplate`, and column-selective SQL++ queries follow different access paths.
5. Use `EXPLAIN` and Query Profile to confirm whether `Fetch` was truly eliminated, and weigh the gains against index maintenance costs.

## 2. Sample Document and Query

Suppose an e-commerce system uses bucket `commerce`, scope `sales`, and collection `orders`. Document ID `order::1001`:

```json
{
  "_class": "salesOrder",
  "tenantId": "TENANT-A",
  "customerId": "C-42",
  "status": "PAID",
  "createdAt": "2026-11-20T08:15:00Z",
  "total": 1500000,
  "currency": "VND",
  "shippingAddress": {
    "city": "Ha Noi",
    "district": "Ba Dinh",
    "line1": "12 Example Street"
  },
  "items": [
    { "sku": "SKU-42", "quantity": 2, "unitPrice": 350000 },
    { "sku": "SKU-18", "quantity": 1, "unitPrice": 800000 }
  ],
  "audit": {
    "createdBy": "checkout-service",
    "lastUpdatedBy": "payment-service"
  }
}
```

In this example, `_class` is a discriminator for entity mapping, which may be a `@TypeAlias` or a Java class name depending on configuration. `createdAt` is a UTC-normalized ISO-8601 string; always inspect the exact format stored by Spring Data converters when designing filters/sorts.

Suppose the order list screen only needs:

- Tenant, status, creation timestamp.
- Total amount and currency.
- Order ID (document ID) to open the detail page.

This screen **does not need** `shippingAddress`, `items`, or `audit`. Query:

```sql
SELECT META(o).id AS orderId,
       o.tenantId,
       o.status,
       o.createdAt,
       o.total,
       o.currency
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

This is a strong candidate for evaluating a covering index: the returned data is very small compared to the complete document.

## 3. Execution Flow: Index Scan and Document Fetch

### 3.1. When the Index Only Helps Locate Documents

Suppose you initially have the secondary index:

```sql
CREATE INDEX ix_orders_tenant_status_created
ON `commerce`.`sales`.`orders`(
    `tenantId`,
    `status`,
    `createdAt` DESC
);
```

This index serves `WHERE tenantId = ? AND status = ?` well and can assist `ORDER BY createdAt DESC`. However, `total` and `currency` are not in the index keys.

For the list query above, the plan may look like:

```mermaid
flowchart LR
    A["IndexScan on tenantId, status, createdAt"] --> B["Obtain document ID"]
    B --> C["Fetch JSON from Data Service"]
    C --> D["Read total, currency, and required expressions"]
    D --> E["Project, Limit, and return results"]
```

This is a conceptual diagram, **not an actual `EXPLAIN` plan captured from a live Couchbase cluster**. The optimizer may arrange operators differently and push `LIMIT`/`ORDER BY` down to the index when eligible.

Scanning an index and fetching documents are **two separate pieces of work**. If `WHERE` is highly selective, the number of `Fetch` operations may be small and acceptable. If the API frequently reads lists with many results, repeated `Fetch` operations can add traffic and latency between the Query Service and the Data Service.

### 3.2. When the Index Has Enough Information to Return Results

Try an index that also includes the display fields:

```sql
CREATE INDEX ix_orders_list_cover
ON `commerce`.`sales`.`orders`(
    `tenantId`,
    `status`,
    `createdAt` DESC,
    `total`,
    `currency`
);
```

With a `SELECT` containing only `tenantId`, `status`, `createdAt`, `total`, `currency`, and `META(o).id`, the Query Service **can** retrieve all needed information from the index without reading the original document JSON. The document key is attached to the index entry and can be used in a qualifying covering plan.

```mermaid
flowchart LR
    A["IndexScan on covering index"] --> B["Read values directly from index entry"]
    B --> C["Project, Limit, and return results"]
```

If `EXPLAIN` confirms the plan includes matching `covers` and **no `Fetch`** for collection `orders`, that is evidence the query is covered on this access path.

> **Core note:** An index does not carry a universal "covering" label for all cases. **An index covers a specific query**, depending on `SELECT`, `WHERE`, `ORDER BY`, join types, expressions, and actual predicates.

## 4. What an Index Must Provide to Cover a Query

For the Query Service to avoid reading original documents, the expressions computed from documents must be available in the index or validly inferred from the index condition. Check each part:

| SQL++ Part | Example | Impact on Covering |
| --- | --- | --- |
| `WHERE` | `tenantId = "TENANT-A" AND status = "PAID"` | Index must support evaluating conditions; can leverage index keys or `filter_covers` from a partial index |
| `SELECT` | `total, currency` | If the index lacks returned data, `Fetch` is usually required |
| `ORDER BY` | `createdAt DESC` | Needs values for sorting; matching index order can also reduce sort overhead |
| `GROUP BY` / aggregation | `GROUP BY status`, `SUM(total)` | Needs data for grouping and computation; may require indexes supporting suitable aggregation/pushdown |
| Expressions | `LOWER(customerId)` | Must have the required values/expressions; an expression index only helps if the expression matches |
| Metadata | `META(o).id` | ID is normally in the index entry; other metadata must be checked per projection and version |
| Entity filter | `_class = "salesOrder"` | Spring Data may add this condition; index keys or partial predicate must suffice to evaluate it |

For example, `(tenantId, status, createdAt DESC, total, currency)` can cover:

```sql
SELECT o.tenantId, o.status, o.createdAt, o.total, o.currency
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

However, if changed to:

```sql
SELECT o.*
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

then the example index lacks `shippingAddress`, `items`, `audit`, and other fields. The Query Service usually must fetch the entire document. `SELECT o.*` or full-entity mapping queries are common reasons covering is not achieved.

### 4.1. Covering Does Not Simply Mean "Having an Index"

There are three distinct optimization levels:

1. **Usable index exists:** the Query Service can plan without a broad primary index scan.
2. **Selective index scan:** `spans` or ranges leverage conditions, reducing examined entries.
3. **Covering index for the query:** required fields live in the index, reducing or eliminating original document `Fetch`.

An index can **cover** a query yet still scan huge numbers of entries if its leading key is unselective. Conversely, a very narrow index scan that must `Fetch` a few documents can still beat scanning an overly broad covering index. Always measure **both scanned entries and fetched documents**.

### 4.2. Mind `MISSING` and Data Types

With standard GSIs, documents whose leading index key evaluates to `MISSING` may be omitted from the index. Therefore, you cannot simply look at the index field list and claim it can return **every** document for an unconstrained query.

In the example with `tenantId = "TENANT-A"` and `status = "PAID"`, the equality conditions exclude documents missing those fields. If the application needs a report of documents **missing `tenantId`** or having `total = NULL`, examine SQL++ semantics, index design, and plans separately; `NULL` differs from `MISSING`.

If `createdAt` is stored with mixed types across documents (numeric timestamps in new data, ISO-8601 strings in legacy data), an index with all the right keys will still fail to filter/sort chronologically as business logic expects. Before optimizing `Fetch`, ensure consistent mapping and data types.

## 5. Designing Key Order to Filter, Sort, and Cover Simultaneously

Query example:

```sql
SELECT META(o).id AS orderId, o.createdAt, o.total, o.currency
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

Candidate:

```sql
CREATE INDEX ix_orders_tenant_status_created_total_currency
ON `commerce`.`sales`.`orders`(
    `tenantId`,
    `status`,
    `createdAt` DESC,
    `total`,
    `currency`
);
```

Role of each key group:

- `tenantId` and `status`: two equality conditions, typically narrowing the index scan range.
- `createdAt DESC`: supports time bounds and provides newest-first order within the group fixed by the first two keys.
- `total` and `currency`: provide display data. They sit after the sort key so they do not disrupt the desired `createdAt` ordering for this query.

### 5.1. Why Not Put Display Fields First?

Consider the index:

```sql
CREATE INDEX ix_orders_bad_for_listing
ON `commerce`.`sales`.`orders`(
    `total`, `currency`, `tenantId`, `status`, `createdAt` DESC
);
```

It contains enough fields to *potentially* cover a query selecting those fields, but leading with `total` and `currency` does not fit queries filtering only by `tenantId` and `status`. The result can be an overly wide scan.

**Covering and selectivity must be designed together.** A large index holding every field in the wrong order can lose to a smaller, well-filtering index that accepts a few `Fetch` operations.

### 5.2. When Should You Append Projection Fields to an Index?

Appending display fields at the end is usually worth trying when:

- The endpoint is called frequently and returns only a small, stable projection.
- Many documents satisfy the predicate or request volume makes `Fetch` a measurable cost.
- The added fields are small, relatively stable, and rarely mutated.
- Query Profile shows eliminating `Fetch` yields substantial gains without excessively slowing writes.

Conversely, consider **not** adding:

- Long text fields, large arrays, nested objects, or display data rarely requested.
- Frequently updated fields not needed by most queries.
- Fields used only on a detail page already accessed by document ID via KV.
- So many fields that a specialized index becomes a bloated copy of most of the document.

### 5.3. `ORDER BY` and `LIMIT` Pushdown

Even when an index covers `SELECT`, the plan may still need extra sorting if key order is incompatible with `ORDER BY`.

Example:

```sql
SELECT o.createdAt, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
ORDER BY o.createdAt DESC
LIMIT 20;
```

If only `(tenantId, status, createdAt DESC, total)` exists, entries within a tenant are grouped by `status` before `createdAt`. Because the query does not fix `status`, the index does not provide `createdAt DESC` order across **the entire tenant**. If this endpoint is important, `(tenantId, createdAt DESC, total)` may be a better candidate.

With `status IN ["PAID", "SHIPPED"]`, each status group can be descending by timestamp, yet combining groups does not automatically preserve global chronological order. `EXPLAIN` will reveal whether an `Order` step or another merge strategy is required.

**Do not equate "no `Fetch`" with "no `Order`."** These are two separate optimization goals to verify in the same plan.

## 6. `EXPLAIN`: Confirming Document Fetches Were Actually Reduced

Run:

```sql
EXPLAIN
SELECT META(o).id AS orderId,
       o.tenantId, o.status, o.createdAt, o.total, o.currency
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

Inspect the JSON plan and look for these indicators (operator names may vary across Couchbase versions):

| Plan Indicator | How to Interpret |
| --- | --- |
| `IndexScan`, `IndexScan3`, or equivalent index operator | Which index did the query choose, and which index keys are scanned? |
| `covers` | Which expressions/fields are served directly from the index? |
| `filter_covers` | Were any conditions inferred from a partial index predicate without reading JSON? |
| `Fetch` | Does it need to fetch original documents from the Data Service? |
| `Filter` | Which conditions still need checking after the scan? Filter does not necessarily imply `Fetch` |
| `Order` | Do results require extra sorting? |
| `Limit` / `LIMIT` pushdown | Are results limited early, or must many rows be processed first? |
| `spans` / ranges | Did the index narrow well on `tenantId` and `status`? |

An **illustrative** representation, not actual `EXPLAIN` JSON:

```text
Not covered:
  IndexScan(ix_orders_tenant_status_created)
    -> Fetch(orders)
    -> Project(orderId, tenantId, status, createdAt, total, currency)
    -> ...

Potentially covered:
  IndexScan(ix_orders_list_cover, covers=[tenantId,status,createdAt,total,currency,id])
    -> Project(orderId, tenantId, status, createdAt, total, currency)
    -> ...
```

`Project`, `Order`, and `Limit` operators may appear in different positions, and some steps are merged or pushed down by the optimizer. What matters is **whether the plan chooses the intended index and avoids `Fetch` on the access path under test**.

### 6.1. Checking Index Readiness

```sql
SELECT name, state, index_key, condition, is_primary
FROM system:indexes
WHERE bucket_id = "commerce"
  AND scope_id = "sales"
  AND keyspace_id = "orders";
```

A newly created index must finish building, typically reaching the `online` state, before the Query Service can use it. Finishing the `CREATE INDEX` command does not mean the index is immediately ready to serve queries at that moment.

### 6.2. Do Not Stop at `EXPLAIN`

`EXPLAIN` shows the intended plan, which is not enough to judge real-world performance. Use Query Profile or matching monitoring to measure:

- Scanned index entries versus returned result rows.
- Documents and data fetched; time spent in each operator.
- Overall latency and endpoint percentiles such as p95/p99.
- CPU, I/O, and Index Service storage; load under concurrent queries and writes.
- Sort duration, if `ORDER BY` could not reuse index order.

In environments with few documents, the difference between having and not having a covering index can be tiny. With large datasets and heavy read traffic, avoided `Fetch` operations show clear benefits. Never quote a fixed speedup factor without measuring your workload.

## 7. Spring Data Couchbase: Why Full-Entity Repositories Are Harder to Cover

### 7.1. Entities and Derived Repository Queries

Illustrative entity:

```java
import java.time.Instant;
import java.util.List;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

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
    private long total;
    private String currency;
    private ShippingAddress shippingAddress;
    private List<OrderItem> items;
    // Constructors, getters and setters omitted.
}
```

Types `ShippingAddress` and `OrderItem` are project value classes, not shown in full in the snippet. Bucket `commerce` is configured in the application; scope and collection are determined by the corresponding mapping.

Repository:

```java
import java.util.List;
import java.util.Optional;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface SalesOrderRepository
        extends CouchbaseRepository<SalesOrder, String> {

    Optional<SalesOrder> findById(String id);

    List<SalesOrder> findByTenantIdAndStatusOrderByCreatedAtDesc(
        String tenantId, String status
    );
}
```

`findById` with a known document ID usually takes the **KV** path and needs no SQL++ index. The method filtering by `tenantId`/`status` is a **derived query**; Spring Data can generate SQL++ and map the full `SalesOrder`, including `items` and `shippingAddress`.

Even if an index contains `tenantId`, `status`, `createdAt`, `total`, and `currency`, it still **does not contain the full entity data**. The Query Service may need `Fetch` to populate the entity.

A common optimization mistake is creating a covering index for a **hand-written `SELECT` choosing only a few fields**, then testing a Spring Data endpoint that actually executes a `SELECT` returning the full entity. Those two queries have different covering requirements.

### 7.2. `@Query` Selecting Full Entities

Example:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.Query;

public interface SalesOrderRepository
        extends CouchbaseRepository<SalesOrder, String> {

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
           "AND tenantId = $1 AND status = $2 " +
           "ORDER BY createdAt DESC LIMIT 20")
    List<SalesOrder> findLatestOrders(String tenantId, String status);
}
```

`#{#n1ql.selectEntity}` and `#{#n1ql.filter}` help construct entity-mapped queries in Spring Data Couchbase. They do **not** mean the query fetches a minimal projection: `selectEntity` usually retrieves all data required for entity mapping.

Additionally, `filter` may add a discriminator condition such as `_class`. To cover a repository query, you must account for both the type condition and the projection actually requested by the SQL++. **Never draw conclusions solely from method names or index definitions.**

### 7.3. Projections and Queries Selecting Only Needed Fields

If an API only renders a list, distinguish two data contracts:

| Contract | Data Needed | Characteristics |
| --- | --- | --- |
| `SalesOrder` entity | Full order and mapping properties | Usually requires `Fetch` if the index contains only a few fields |
| `OrderListRow` projection | ID, tenant, status, timestamp, total, currency | Can be served from a covering index |

Example of a simple DTO:

```java
public record OrderListRow(
    String orderId,
    String tenantId,
    String status,
    String createdAt,
    long total,
    String currency
) {}
```

`OrderListRow` is a data transfer contract for the screen, not a persisted entity. Across different Java/Spring Data versions, support for mapping `record`, interface projections, or DTOs via repository queries can vary; inspect the generated query. **Simply creating a Java projection type does not guarantee Spring Data automatically generates covering SQL++.**

To verify reliably, execute SQL++ with `SELECT` containing only the needed fields through the appropriate `CouchbaseTemplate` or SDK query API, then inspect its execution plan:

```sql
SELECT META(o).id AS orderId,
       o.tenantId, o.status, o.createdAt, o.total, o.currency
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.status = $status
ORDER BY o.createdAt DESC
LIMIT 20;
```

If using `CouchbaseTemplate` to execute and map results from a SQL++ query, ensure the API, projection, and metadata mapping match your Spring Data version. When you need full control over SQL++ and result types, the underlying Couchbase Java SDK also provides a Query API.

An example with the Java SDK, assuming the application already has a configured `Cluster`:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;
import java.util.List;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

public class OrderListQuery {
    private final Cluster cluster;

    public OrderListQuery(Cluster cluster) {
        this.cluster = cluster;
    }

    public List<JsonObject> findLatest(String tenantId, String status) {
        String sql = """
            SELECT META(o).id AS orderId,
                   o.tenantId, o.status, o.createdAt, o.total, o.currency
            FROM `commerce`.`sales`.`orders` AS o
            WHERE o.tenantId = $tenantId AND o.status = $status
            ORDER BY o.createdAt DESC
            LIMIT 20
            """;

        QueryResult result = cluster.query(
            sql,
            queryOptions().parameters(
                JsonObject.create()
                    .put("tenantId", tenantId)
                    .put("status", status)
            )
        );
        return result.rowsAsObject();
    }
}
```

This example uses Java text blocks (Java 15+) and the Couchbase Java SDK; SDK `JsonObject` is not automatically mapped to `OrderListRow`. You can convert results in the service layer or use an appropriate DTO/projection mechanism. The key takeaway is **a SQL++ query returning just a few fields**, making covering possible; actual covering is still decided by the optimizer.

### 7.4. Reactive Does Not Replace Covering Indexes

`ReactiveCouchbaseRepository` or reactive template/SDK APIs allow asynchronous I/O and result streaming. However, if the query still has to `Fetch` tens of thousands of documents, Couchbase services still perform that work. A covering index can lower query cost regardless of whether the Java API is synchronous or reactive.

With reactive flows, do not measure only concurrent request count; also measure query latency, scanned entries, fetched document counts, memory, and Query/Index Service load.

## 8. `_class` Conditions, Partial Indexes, and Covering Eligibility

### 8.1. Entity Filters Can Change the Plan

Suppose Spring Data stores the discriminator:

```json
{
  "_class": "salesOrder",
  "tenantId": "TENANT-A",
  "status": "PAID"
}
```

The repository may execute SQL++ with `_class = "salesOrder"` or another alias. `(tenantId,status,createdAt,total,currency)` does not automatically include `_class` in its key list. Depending on predicate inference and required fields, the Query Service may need to fetch documents if it cannot evaluate the type condition from the index.

One approach is a **partial index** containing only order entities:

```sql
CREATE INDEX ix_orders_sales_list_cover
ON `commerce`.`sales`.`orders`(
    `tenantId`, `status`, `createdAt` DESC, `total`, `currency`
)
WHERE `_class` = "salesOrder";
```

Corresponding query:

```sql
SELECT META(o).id AS orderId,
       o.tenantId, o.status, o.createdAt, o.total, o.currency
FROM `commerce`.`sales`.`orders` AS o
WHERE o._class = "salesOrder"
  AND o.tenantId = "TENANT-A"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

The index with `WHERE _class = "salesOrder"` already restricts documents by type. The optimizer **may** infer the type filter is satisfied and use `filter_covers` without placing `_class` in index keys, though you must confirm via `EXPLAIN`. This predicate will not help SQL++ queries seeking other entity types; those need a separate access path.

Specifically, if the repository actually uses `_class = "com.example.sales.SalesOrder"`, a partial index for `"salesOrder"` will not match. Discriminator values must come from **actual documents and SQL++**, not inferred from examples.

### 8.2. Partial Indexes by Business Condition

A dashboard always displaying non-soft-deleted open orders:

```sql
CREATE INDEX ix_open_orders_list_cover
ON `commerce`.`sales`.`orders`(
    `tenantId`,
    `createdAt` DESC,
    `total`,
    `currency`
)
WHERE `_class` = "salesOrder"
  AND `status` = "OPEN"
  AND `deleted` = FALSE;
```

Query:

```sql
SELECT META(o).id AS orderId, o.tenantId, o.createdAt, o.total, o.currency
FROM `commerce`.`sales`.`orders` AS o
WHERE o._class = "salesOrder"
  AND o.status = "OPEN"
  AND o.deleted = FALSE
  AND o.tenantId = "TENANT-A"
ORDER BY o.createdAt DESC
LIMIT 20;
```

If the query includes all index predicates and its projection is covered, this is a compact, efficient index candidate. Conversely, a query fetching **all** statuses or including soft-deleted documents cannot rely solely on this index as a complete data source.

### 8.3. Beware of Dynamic Parameters

An application might call a derived repository method with `status = $status`, while the partial index only contains `status = "OPEN"`. The Query Service must build a valid plan for all parameter values; in prepared queries, the optimizer does not necessarily deduce that the parameter will always be `"OPEN"`. An endpoint serving only `OPEN` can use an explicit literal predicate and bind `tenantId`; still verify the plan on your deployed Couchbase version.

Do not use a `WHERE status = "OPEN"` partial index as a replacement for an index serving dynamic-status queries.

## 9. Why Do `SELECT META().id` and Projections Differ from `SELECT *`?

A common misconception: must a query returning document IDs always `Fetch`? In eligible GSI plans, index entries contain the document key or information needed to identify documents; the optimizer can return `META(o).id` directly from the index without reading the original JSON.

Example:

```sql
SELECT META(o).id AS orderId
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND o.status = "PAID";
```

Index `(tenantId,status)` can supply sufficient data. However:

```sql
SELECT META(o).id AS orderId, o.items
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND o.status = "PAID";
```

typically needs to fetch `items` because the index lacks that array. Trying to stuff the entire `items` array into an index just to skip `Fetch` can cause unjustified size and maintenance overhead.

Other metadata such as CAS or expiration values must be evaluated per query, Couchbase version, and index expressibility; never assume every `META()` value is covered just because document IDs can be covered.

## 10. Covering Indexes with Expressions, Nested Objects, and Arrays

### 10.1. Computed Expressions in Queries

A query using an expression:

```sql
SELECT LOWER(o.customerId) AS customerKey
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND LOWER(o.customerId) = "c-42";
```

An index on `customerId` can supply the value for computation, yet pushdown capability and optimal planning are not necessarily identical to an index on `LOWER(customerId)`.

You can try:

```sql
CREATE INDEX ix_orders_tenant_customer_lower
ON `commerce`.`sales`.`orders`(
    `tenantId`,
    LOWER(`customerId`)
);
```

When the index expression matches the predicate and projection precisely, the optimizer has a better chance to use the expression value directly. Confirm `covers` and presence/absence of `Fetch` with `EXPLAIN`; do not rely merely on field-name similarity.

### 10.2. Nested Objects

A screen showing only the shipping city:

```sql
SELECT o.shippingAddress.city AS city, o.tenantId
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND o.shippingAddress.city = "Ha Noi";
```

An index on the JSON path can fit:

```sql
CREATE INDEX ix_orders_tenant_shipping_city
ON `commerce`.`sales`.`orders`(
    `tenantId`,
    `shippingAddress`.`city`
);
```

You do not need the entire `shippingAddress` object when the query only selects `city`. If the query selects the full address, the remaining fields can trigger `Fetch`.

### 10.3. Arrays and Array Indexes

An array index:

```sql
CREATE INDEX ix_orders_tenant_sku
ON `commerce`.`sales`.`orders`(
    `tenantId`,
    DISTINCT ARRAY i.sku FOR i IN items END
);
```

can assist the query:

```sql
SELECT META(o).id AS orderId, o.tenantId
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND ANY i IN o.items SATISFIES i.sku = "SKU-42" END;
```

However, from the fact that an index supports an `ANY` condition, you **cannot conclude** it covers a query returning the entire `items` array or aggregating per-item `quantity`. For `UNNEST`, `ALL ARRAY`, `FLATTEN_KEYS`, or aggregations on array elements, design and test separately; the index may narrow candidates while still needing `Fetch` or additional operators.

## 11. Impact on Write Costs, TTL, CAS, and Consistency

### 11.1. Covering Indexes Are Not Free

To eliminate `Fetch`, we often append projection fields to an index. Consequences can include:

- **Larger index footprint:** each entry stores extra field values, increasing memory and disk requirements.
- **Higher update cost:** changing `total` or `currency` can affect indexes containing those fields; extra indexes also increase maintenance work.
- **Longer build and operational overhead:** must monitor `online` state, deployment overhead, replicas, and impact on active load.
- **Reduced flexibility:** a small projection change can stop an endpoint from being covered if a new field is needed.

Hence there is no rule "the more covering indexes, the better." Prioritize screens with heavy read traffic, small payloads, strict latency goals, and stable projection fields.

### 11.2. TTL Changes Indexed Entries, Not Covering Semantics

Documents with TTL expire according to their configured lifecycle. Related indexes must reflect that documents are no longer valid; however, a covering index **does not** make TTL take effect faster or replace business expiration checks. When TTL or document deletion affects SQL++ query results, you still need to account for index update mechanisms and consistency requirements.

### 11.3. CAS and Transactions Handle Writes; Indexes Handle Reads

**CAS** detects concurrent updates on a document; **transactions** ensure atomicity across an operation scope. A covering index does not resolve write conflicts, automatically enforce atomicity, or turn a SQL++ query into a KV read.

If an order updates from `OPEN` to `PAID` in an operation, indexes with `status` keys or status-dependent predicates must reflect that change. GSI updates can occur asynchronously after KV writes.

### 11.4. Scan Consistency Is a Separate Decision

For example, a service saves an order and immediately queries a list:

```text
save(order) completes
   -> SQL++ query WHERE status = "PAID"
   -> results may temporarily omit the new mutation
      if the index has not caught up and scan consistency does not wait
```

| Scan Consistency | Meaning |
| --- | --- |
| `NOT_BOUNDED` | Does not wait for the index to catch up with mutations before running; can reduce latency, though data may be temporarily stale |
| `REQUEST_PLUS` | Waits for the index to catch up with relevant mutations at query time; fresher results, typically at the trade-off of extra wait time |

Covering a query does not change this principle: **covering optimizes document fetches, while scan consistency controls how synchronized the index data is**. If you only need to read back a single order by known document ID, `findById` via KV is usually better than a property-based SQL++ query.

With reactive APIs, ensure the write stream finishes before measuring read-after-write, yet even after waiting for the write, SQL++ remains subject to GSI scan consistency semantics.

## 12. Index Selection Methodology: Measuring Total Cost

Suppose an order list endpoint routinely runs by `tenantId`/`status` and needs only five fields. There are three options:

| Option | Index / Access Approach | Advantages | Trade-offs |
| --- | --- | --- | --- |
| A | Short index `(tenantId,status,createdAt DESC)`, reading `total/currency` via `Fetch` | Small index, lower maintenance cost | Each query may need to fetch original JSON |
| B | Covering index `(tenantId,status,createdAt DESC,total,currency)` | Can skip `Fetch` when projection stays unchanged | Larger index, more fields trigger updates |
| C | Use KV for detail pages after listing IDs | Detail page has clear keys, needs no dedicated SQL++ index for IDs | If the list itself still needs many attributes, may trigger multiple KV reads |

Evaluate sequentially:

1. Collect the **actual** SQL++ sent by repositories or templates, including `_class` filters, parameters, projections, and `ORDER BY`.
2. Run `EXPLAIN` with current indexes; inspect `spans`, `Fetch`, `Order`, and `covers`.
3. Pinpoint the bottleneck: is the query slow because of scanning too many entries, `Fetch`, sorting, or result size?
4. Create **one** candidate index to test in an appropriate environment, wait for build completion, and confirm usable state.
5. Compare Query Profile/metrics, read/write load, and index footprint before and after.
6. Keep the index if gains on the critical endpoint justify the cost; confirm no regressions on other queries before dropping old indexes.

### Beware of "Faster" Benchmarks on Small Datasets

Do not compare only a single `SELECT ... LIMIT 20` run on a few dozen documents. Caches, cluster load, match ratios, and scanned entry counts can make tiny benchmarks misleading. Test large/small tenants, common/rare statuses, result sizes, and production-like concurrency.

Under heavy writes, a covering index adding `total` and `currency` can increase update cost. If an API is called only a few times a day, skipping `Fetch` may not justify maintaining a dedicated index.

## 13. Diagnosing Common Mistakes

| Symptom | Cause to Check | Resolution |
| --- | --- | --- |
| Index has all `WHERE` fields yet `Fetch` still appears | `SELECT` uses `total`, `currency`, or other fields absent from the index | Check projection; consider adding fields to the index if the endpoint is critical enough |
| Added all projection fields yet `Fetch` still appears | Repository returns full entity; `_class` or another expression needs data outside the index | Inspect real SQL++ and `covers`; try a slim projection or matching partial index |
| No `Fetch`, yet query is still slow | Index scan is too wide or heavy sorting/aggregation occurs | Check `spans`, `Order`, scanned entry counts, and Query Profile |
| `ORDER BY createdAt DESC` still sorts | An intermediate `status` key is unconstrained or index order is incompatible | Redesign key order to match actual predicates |
| Multi-field index is skipped by the optimizer | Leading key mismatch, index not `online`, or another plan is cheaper | Check `EXPLAIN`, index status, and data distribution |
| Query Workbench is covered, Spring Data endpoint is not | Workbench used a small projection, while repository `selectEntity` needs more fields/metadata | Compare the actual SQL++ sent by the application, not just business predicates |
| After index change, write throughput drops | Index is wider and maintained on updates to more fields | Measure write impact, consider keeping a shorter index |
| API still sees old status after `save` | Asynchronous GSI updates; scan consistency does not require catching up | Choose appropriate consistency or KV lookup by ID |
| Query needing `items`/large objects triggers `Fetch` | Index stores only small scalar fields | Assess whether to accept `Fetch` for detail views instead of indexing large objects |

## 14. Practice Exercise: From `Fetch` to a Covering Index

Suppose the system has three endpoints:

- **A. `GET /orders/{id}`:** returns the full order by document ID.
- **B. `GET /tenants/{id}/orders?status=PAID`:** returns the 20 latest orders, containing only ID, status, timestamp, total, and currency.
- **C. `GET /tenants/{id}/orders/{orderId}/detail`:** returns `shippingAddress`, `items`, and business history for viewing a single order's details.

### Step 1 — Identify Access Paths

A and C know the document ID and can read via KV. B filters across many documents by properties, so it needs SQL++ and an appropriate index.

### Step 2 — Test a Short Index

```sql
CREATE INDEX ix_lab_orders_short
ON `commerce`.`sales`.`orders`(
    `tenantId`, `status`, `createdAt` DESC
);
```

Run:

```sql
EXPLAIN
SELECT META(o).id AS orderId, o.status, o.createdAt, o.total, o.currency
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

Record: the chosen index, whether `Fetch` appears, scan range, and runtime on a sufficiently large sample dataset.

### Step 3 — Test a Covering Index

```sql
CREATE INDEX ix_lab_orders_cover
ON `commerce`.`sales`.`orders`(
    `tenantId`, `status`, `createdAt` DESC, `total`, `currency`
);
```

Once the index is `online`, rerun `EXPLAIN`. Confirm `covers` and the absence of `Fetch`; if the optimizer picks another index, inspect the plans and test environment before drawing conclusions. Use Query Profile to measure the real difference.

### Step 4 — Intentionally Add a Field Outside the Index

```sql
EXPLAIN
SELECT META(o).id AS orderId, o.status, o.createdAt,
       o.total, o.currency, o.shippingAddress
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

Compare with query B. Notice how adding `shippingAddress` means the tested index no longer covers the projection, so `Fetch` can reappear. Try `SELECT o.*` next to observe the difference between a list view and a detail view.

### Step 5 — Test Under a Write Workload

Create/update many orders, especially changing `total` or `currency`. Monitor index size, update cost, and query latency; decide whether the covering index is worth keeping for endpoint B.

### Self-Check Questions

1. How does a covering index differ from an index that only narrows `WHERE`?
2. With index `(tenantId, status, createdAt DESC)`, why might a query also selecting `total` and `currency` need `Fetch`?
3. Why can putting `total` and `currency` at the beginning of an index yield inefficient scans even though the index contains all display fields?
4. Why is `SELECT o.*` in a repository usually harder to cover than `SELECT META(o).id, o.createdAt, o.total`?
5. When `EXPLAIN` shows no `Fetch` yet still shows `Order`, what should you inspect?
6. How can a partial index on `_class` or `status` help cover a query? What is required for the optimizer to use it?
7. Why doesn't a covering index automatically fix a SQL++ query not seeing new mutations right after `save(...)`?
8. When should you keep an index short and accept some `Fetch` operations instead of widening the index?

**Conclusion:** A great SQL++ query not only locates documents via an index, but also avoids reading original JSON when the index already contains all needed data. To achieve a **covering index** in Spring Data Couchbase, start from the real SQL++ and API projection, design key order for efficient filtering and sorting, append only truly necessary display fields, and use `EXPLAIN` to verify `covers` and the presence or absence of `Fetch`. Every gain must be balanced against index size, update costs, consistency needs, and how repositories or `CouchbaseTemplate` map data.
