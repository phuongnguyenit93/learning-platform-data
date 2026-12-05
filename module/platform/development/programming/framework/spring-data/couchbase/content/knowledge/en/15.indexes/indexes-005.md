# Array Indexes and Querying Nested Data in Spring Data Couchbase

A Couchbase document often holds lots of related information inside a single JSON structure. For example, an order has an `items` list, a `tags` list, a shipping address `shipping.address`, and multiple `packages`. Storing data this way makes reading an entire order convenient, but raises a question: **How do you quickly find all orders containing a specific SKU inside an array, or filter by a property of an array element?**

An **array index** is a type of Couchbase secondary index designed to index array elements. It differs from an index on a standard nested JSON path: the query condition must explicitly express element matching, and the index expression must be compatible with the query expression. In **Spring Data Couchbase**, such queries are typically written in SQL++ via `@Query` or the appropriate `CouchbaseTemplate` query API.

This lesson belongs to the **Indexes** chapter of the **SPRING_DATA_COUCHBASE** module. Alongside array indexes, the content connects to document mapping, repositories, buckets/scopes/collections, reactive API choices, operational costs, TTL, CAS, transactions, and SQL++ consistency.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish between an index on a **nested object field** and an index on **elements of an array**.
2. Write SQL++ using `ANY ... IN ... SATISFIES ... END` and `UNNEST` to query array data, understanding the difference in returned row counts.
3. Create array indexes using `DISTINCT ARRAY` and `ALL ARRAY`, and know when composite array indexes or additional keys are needed.
4. Understand the **same element satisfying multiple predicates** condition, multi-level nested arrays, and the effects of `NULL`/`MISSING`/empty arrays.
5. Connect array queries with `@Query`/`CouchbaseTemplate`, verify plans using `EXPLAIN`, and choose indexes based on workload.

## 2. Illustrative Data Model

Suppose an e-commerce system stores orders in bucket `commerce`, scope `sales`, collection `orders`. Document ID `order::1001` has the structure:

```json
{
  "_class": "salesOrder",
  "tenantId": "TENANT-A",
  "customerId": "C-42",
  "status": "PAID",
  "createdAt": "2026-11-20T08:00:00Z",
  "deleted": false,
  "tags": ["priority", "gift"],
  "shipping": {
    "address": {
      "city": "Ha Noi",
      "district": "Ba Dinh"
    },
    "method": "EXPRESS"
  },
  "items": [
    { "sku": "SKU-42", "quantity": 2, "price": 350000 },
    { "sku": "SKU-18", "quantity": 1, "price": 800000 }
  ],
  "packages": [
    {
      "packageId": "PKG-1",
      "lines": [
        { "sku": "SKU-42", "quantity": 1 },
        { "sku": "SKU-18", "quantity": 1 }
      ]
    }
  ]
}
```

In this example, `_class` illustrates a discriminator for entity mapping; the actual value may be a full class name, a `@TypeAlias`, or another type field depending on configuration. `createdAt` is a consistently formatted UTC ISO-8601 timestamp string so it can be compared as a string; with `Instant` in Java, always verify the format actually persisted by the converter.

There are three forms of data to query:

| JSON Shape | Example | Typical Query Pattern |
| --- | --- | --- |
| Nested object property | `shipping.address.city` | Direct access via field path |
| Scalar array | `tags: ["priority", "gift"]` | `ANY tag IN ... SATISFIES ... END` |
| Object array | `items: [{sku, quantity}, ...]` | `ANY item IN ... SATISFIES item.sku = ... END` |
| Multi-level array | `packages[*].lines[*].sku` | Nested `ANY` or multi-stage `UNNEST`, appropriate index design |

## 3. Nested Objects: Standard Secondary Indexes Can Be Used

Finding orders by shipping city does not need an array index if `shipping.address` is an **object**, not an array:

```sql
SELECT META(o).id AS orderId, o.customerId, o.shipping.address.city AS city
FROM `commerce`.`sales`.`orders` AS o
WHERE o.shipping.address.city = "Ha Noi";
```

Corresponding secondary index:

```sql
CREATE INDEX ix_orders_shipping_city
ON `commerce`.`sales`.`orders`(
    `shipping`.`address`.`city`
);
```

This is an index on a **JSON field path**, not an index of array elements. If requirements always scope by tenant, you can consider:

```sql
CREATE INDEX ix_orders_tenant_shipping_city
ON `commerce`.`sales`.`orders`(
    `tenantId`,
    `shipping`.`address`.`city`
);
```

Choose key order from the actual query pattern: `tenantId = ? AND shipping.address.city = ?` usually leverages both leading keys. For a system-wide city-only filter query, an index leading with `tenantId` may not be as efficient as an index leading with city.

**Key distinction:** A path like `items.sku` does not automatically mean "SKU of any element" when `items` is an array. To express searching across elements, you need array SQL++ syntax and should consider an array index.

## 4. Querying Arrays with `ANY ... SATISFIES`

### 4.1. Scalar Array: Searching for a Label in `tags`

Requirement: find orders that have the `priority` tag.

```sql
SELECT META(o).id AS orderId, o.tags
FROM `commerce`.`sales`.`orders` AS o
WHERE ANY tag IN o.tags
      SATISFIES tag = "priority"
      END;
```

`ANY` expresses: **there exists at least one element** in the array making the condition true. For `tags = ["priority", "gift"]`, the result is true; for `["gift"]`, no element matches.

### 4.2. Object Array: Finding Orders Containing a SKU

Requirement: find orders that have at least one line item with SKU `SKU-42`.

```sql
SELECT META(o).id AS orderId, o.tenantId, o.status
FROM `commerce`.`sales`.`orders` AS o
WHERE ANY item IN o.items
      SATISFIES item.sku = "SKU-42"
      END;
```

This queries a property of **individual array elements**, so an array index on `items[*].sku` is a natural candidate. The Query Service decides whether to use the index based on the expression, predicates, and plan.

### 4.3. Multiple Conditions Must Hold on the **Same Element**

Requirement: an order has **a single line item** that both has SKU `SKU-42` and has `quantity >= 2`. Put both conditions inside the **same `SATISFIES`**:

```sql
SELECT META(o).id AS orderId
FROM `commerce`.`sales`.`orders` AS o
WHERE ANY item IN o.items
      SATISFIES item.sku = "SKU-42"
            AND item.quantity >= 2
      END;
```

Compare with the following condition:

```sql
WHERE ANY item IN o.items SATISFIES item.sku = "SKU-42" END
  AND ANY item IN o.items SATISFIES item.quantity >= 2 END
```

Two separate `ANY` expressions **can be satisfied by two different elements**. For instance, one item is `SKU-42` with `quantity = 1`, while another item has `quantity = 5`: the split condition evaluates to true, yet it does not meet the "same line item" requirement. This is an easy logic bug when translating Java conditions into SQL++.

### 4.4. `EVERY` and `ANY AND EVERY`

SQL++ also provides other quantifiers:

- `EVERY item IN o.items SATISFIES item.quantity > 0 END`: every element satisfies the condition. For an **empty** array, `EVERY` evaluates to true by vacuous truth ("every element of the empty set").
- `ANY AND EVERY item IN o.items SATISFIES item.quantity > 0 END`: the array must have at least one element and every element must satisfy the condition; for an empty array, it does not evaluate to true.
- `ANY`: requires at least one matching element, so it cannot be true when the array is empty.

Cases where the `items` field is missing, `NULL`, or contains elements of an unexpected type must be evaluated separately because SQL++ distinguishes `MISSING`, `NULL`, and Boolean. Never assume every condition on a non-existent array returns `FALSE` in every expression and context.

## 5. Creating Array Indexes on Scalar and Object Arrays

### 5.1. `DISTINCT ARRAY` Syntax

Index on order tags:

```sql
CREATE INDEX ix_orders_tags
ON `commerce`.`sales`.`orders`(
    DISTINCT ARRAY tag FOR tag IN tags END
);
```

Index on the SKU of each line item:

```sql
CREATE INDEX ix_orders_items_sku
ON `commerce`.`sales`.`orders`(
    DISTINCT ARRAY item.sku FOR item IN items END
);
```

Match against the queries:

```sql
-- tags index
SELECT META(o).id AS orderId
FROM `commerce`.`sales`.`orders` AS o
WHERE ANY tag IN o.tags SATISFIES tag = "priority" END;

-- items.sku index
SELECT META(o).id AS orderId
FROM `commerce`.`sales`.`orders` AS o
WHERE ANY item IN o.items SATISFIES item.sku = "SKU-42" END;
```

The `ARRAY ... FOR ... IN ... END` part of the index definition describes the **expression extracted from array elements**. The query predicate needs a compatible structure and expression so the optimizer has grounds to turn the `ANY` condition into an efficient index scan.

`DISTINCT` deduplicates repeated values extracted from **the same document** when building array key entries. For example, if an order has SKU `SKU-42` on two lines, a `DISTINCT ARRAY item.sku` index does not need to store two identical entries for that same document. This fits queries like "which orders contain this SKU?" where the desired result is one order document.

> **Important:** `DISTINCT` in an array index differs from `SELECT DISTINCT`. One determines how array elements are indexed, while the other removes duplicate rows in query output.

### 5.2. `ALL ARRAY` and Retaining Repeated Elements

Another form:

```sql
CREATE INDEX ix_orders_items_sku_all
ON `commerce`.`sales`.`orders`(
    ALL ARRAY item.sku FOR item IN items END
);
```

`ALL` retains information about each occurrence of indexed elements, whereas `DISTINCT` deduplicates values within a document. `ALL` can serve queries that need to iterate through **every individual element**, especially compatible `UNNEST` patterns; in return, the index may store more entries when arrays contain repeated values.

Do not create both indexes just because the syntax exists. Determine whether the application needs to find documents by an existence condition (`ANY`) or needs element-level rows (`UNNEST`), then use `EXPLAIN` and metrics to pick the right structure.

### 5.3. Why Index Only SKU Instead of the Whole Item JSON?

An item element has multiple fields: `sku`, `quantity`, `price`, or even extra metadata. When queries mainly filter by `sku`, indexing `item.sku` keeps entries smaller and focused on the predicate. Indexing the entire object or every field can inflate storage without proportional benefit.

If you need to filter on `quantity`, `price`, or a combination of conditions, see the composite array index section next, while also measuring each property's selectivity.

## 6. Composite Array Indexes: Filtering by Tenant and Array Element

Multi-tenant systems often have this query pattern:

```sql
SELECT META(o).id AS orderId, o.tenantId
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND ANY item IN o.items
      SATISFIES item.sku = "SKU-42"
      END;
```

Instead of indexing `sku` across all orders, you can combine a **leading scalar key** with an array key:

```sql
CREATE INDEX ix_orders_tenant_item_sku
ON `commerce`.`sales`.`orders`(
    `tenantId`,
    DISTINCT ARRAY item.sku FOR item IN items END
);
```

Conceptually, the system can narrow by tenant first, then by the SKU values inside each document. Key-order rules still matter: if the index puts `tenantId` first, queries that do not filter by tenant may struggle to use this structure efficiently.

### 6.1. Multiple Field Conditions on the Same Element

If there are two conditions on an item:

```sql
SELECT META(o).id AS orderId
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND ANY item IN o.items
      SATISFIES item.sku = "SKU-42"
            AND item.quantity >= 2
      END;
```

An index extracting only `item.sku` can still narrow the candidate documents by SKU; the Query Service may then have to fetch documents and check `quantity`. If querying on both properties is very frequent, Couchbase versions supporting **flattened array indexes** can use `FLATTEN_KEYS` to index multiple fields of the same element:

```sql
CREATE INDEX ix_orders_tenant_sku_qty
ON `commerce`.`sales`.`orders`(
    `tenantId`,
    ALL ARRAY FLATTEN_KEYS(item.sku, item.quantity)
        FOR item IN items END
);
```

With this form, the keys are extracted from the same item, giving the optimizer a better chance to apply `sku` and `quantity` conditions together. This is a specialized technique: confirm feature/syntax support on **your deployed Couchbase version**, verify with `EXPLAIN`, and monitor index cost before adopting it.

Never replace two same-element conditions with two separate indexes and assume joining the conditions preserves "same item" semantics. `ANY` semantics must be correct before optimizing with indexes.

### 6.2. Combining Entity Type or Status Conditions

If a collection holds multiple entities or uses soft deletes, a partial array index can focus on valid orders:

```sql
CREATE INDEX ix_live_orders_tenant_item_sku
ON `commerce`.`sales`.`orders`(
    `tenantId`,
    DISTINCT ARRAY item.sku FOR item IN items END
)
WHERE `_class` = "salesOrder"
  AND `deleted` = FALSE;
```

A query wishing to use this index must have conditions that **imply** the predicate:

```sql
SELECT META(o).id AS orderId
FROM `commerce`.`sales`.`orders` AS o
WHERE o._class = "salesOrder"
  AND o.deleted = FALSE
  AND o.tenantId = "TENANT-A"
  AND ANY item IN o.items
      SATISFIES item.sku = "SKU-42"
      END;
```

If a query omits `deleted = FALSE` because it needs soft-deleted orders too, this index **does not contain enough data**. If Spring Data adds a `_class` condition with a value other than `"salesOrder"` due to mapping config, the optimizer may not pick the expected index. Always verify against actual documents and generated queries.

## 7. `UNNEST`: One Document Can Produce Multiple Result Rows

`ANY` checks "does a document contain an element matching the condition?". If the application needs to **return the line items themselves**, `UNNEST` is usually more suitable.

Example:

```sql
SELECT META(o).id AS orderId,
       i.sku AS sku,
       i.quantity AS quantity
FROM `commerce`.`sales`.`orders` AS o
UNNEST o.items AS i
WHERE o.tenantId = "TENANT-A"
  AND i.sku = "SKU-42";
```

Suppose an order has **two lines with the same SKU**: the `UNNEST` result can have **two rows** carrying the same `orderId`, one per element of `items`. By contrast, a `WHERE ANY ... END` query selecting the order document **does not duplicate the document** just because multiple items match.

| Characteristic | `ANY` | `UNNEST` |
| --- | --- | --- |
| Purpose | Check if an element satisfies a condition | Produce a query row context for each element |
| Row count when one document has two matching items | Typically one document row if `SELECT` is on parent | Can produce two rows |
| Typical use cases | Find orders containing a SKU | List line items, reports, or per-item aggregations |
| Complexity | Simple when only parent documents are needed | Must handle row multiplication, `DISTINCT`/`GROUP BY` when needed |
| Array index eligibility | Needs an `ANY` expression compatible with the index | Needs a suitable index and plan; often consider `ALL ARRAY` |

In Couchbase, `UNNEST` can utilize array indexes in qualifying cases, but **not every `DISTINCT ARRAY` index optimizes every `UNNEST` query**. Run `EXPLAIN` on the actual SQL++, especially if the query uses multiple `UNNEST` clauses, aggregations, or joins.

### 7.1. `UNNEST` and Empty Arrays

With a standard `UNNEST`, a document with `items = []` produces no result rows from that array. When you want to keep documents that have no items, SQL++ offers an outer unnest variant:

```sql
SELECT META(o).id AS orderId, i.sku AS sku
FROM `commerce`.`sales`.`orders` AS o
LEFT OUTER UNNEST o.items AS i
WHERE o.tenantId = "TENANT-A";
```

Conditions placed after `UNNEST` can alter the effect of the outer join; adding `WHERE i.sku = ...` can filter out rows that have no items. Write the exact intended semantics, not just for index optimization.

### 7.2. Paginating Line Items Differs from Paginating Orders

`LIMIT 20` after `UNNEST` typically limits **20 unnested rows**, not necessarily 20 orders. If the product asks for "the 20 newest orders containing this SKU," find the matching orders with `ANY` and paginate at the order level. If the product asks for "20 line items," `UNNEST` and item-level pagination make sense.

For stable pagination, use a deterministic `ORDER BY` (often adding a tie-breaker key when timestamps collide) and pick a compatible index; large `OFFSET` values can be costly, so consider keyset pagination when the workload fits.

## 8. Multi-Level Nested Arrays: Nested `ANY` and Multiple `UNNEST`s

In the illustrative document, `packages` is an array of packages and each package contains a `lines` array. Problem: find orders having SKU `SKU-42` in any package.

### 8.1. Two-Level Existence Query

```sql
SELECT META(o).id AS orderId
FROM `commerce`.`sales`.`orders` AS o
WHERE ANY pkg IN o.packages
      SATISFIES ANY line IN pkg.lines
                SATISFIES line.sku = "SKU-42"
                END
      END;
```

Each `ANY ... END` has its own **variable scope**. `pkg` is an element of `packages`; `line` is an element of `pkg.lines`. Missing a level or referencing the wrong variable can completely change the query's meaning.

If you only need to search by top-level `items[*].sku`, query `items` directly; there is no reason to go through `packages` unless business logic requires it.

### 8.2. Two-Level Row-Returning Query

```sql
SELECT META(o).id AS orderId,
       pkg.packageId AS packageId,
       line.sku AS sku,
       line.quantity AS quantity
FROM `commerce`.`sales`.`orders` AS o
UNNEST o.packages AS pkg
UNNEST pkg.lines AS line
WHERE o.tenantId = "TENANT-A"
  AND line.sku = "SKU-42";
```

An order can have many packages, and each package many lines, so row counts can multiply rapidly. This is **cardinality expansion**; without proper predicates, the Query Service has to process many elements and consume significant memory/CPU.

### 8.3. Multi-Level Index Design

A single-level array index like `DISTINCT ARRAY item.sku FOR item IN items END` **does not automatically apply** to `packages[*].lines[*].sku`. For two array levels, Couchbase offers nested array expressions and specialized indexing capabilities; exact syntax and optimizer eligibility depend on data structure, version, and `ANY`/`UNNEST` form.

A safe workflow is:

1. Write the correct SQL++ query first; verify results with documents having empty arrays, missing arrays, and multiple matching elements.
2. Identify which field needs indexing and which array level contains it.
3. Create a nested array index appropriate for your Couchbase version; **do not** mechanically apply a plain object path index like `packages.lines.sku`.
4. Use `EXPLAIN` to confirm whether the scan uses the index and which conditions are pushed down.
5. If a multi-level query is extremely hot, consider redesigning the document, adding a normalized search field, or separating a read collection, while ensuring data stays consistent with business logic.

An auxiliary normalized field such as `allSkus` holding all SKUs extracted from `packages[*].lines[*]` can simplify existence queries:

```json
{
  "packages": [
    {
      "lines": [
        { "sku": "SKU-42", "quantity": 1 },
        { "sku": "SKU-18", "quantity": 1 }
      ]
    }
  ],
  "allSkus": ["SKU-42", "SKU-18"]
}
```

You can then use an array index on `allSkus` and a matching `ANY`. **In return**, the application must update `allSkus` synchronously whenever `packages` changes so stale search data never appears; consider atomic writes, CAS, or transactions depending on the update scope.

## 9. Spring Data Couchbase: Mapping and Array Queries

### 9.1. Mapping a Document with an Object Array

Illustrative entities, constructors, getters, and setters omitted:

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
    private boolean deleted;
    private List<String> tags;
    private List<OrderItem> items;

    // Constructors, getters and setters omitted.
}

public class OrderItem {
    private String sku;
    private int quantity;
    private long price;

    // Constructors, getters and setters omitted.
}
```

If placing both classes in a real Java file, adjust `public`/file structure according to Java rules; the classes above are snippets illustrating mapping. Bucket `commerce` is configured in the application; annotations determine the scope/collection according to the active mapping.

You do not declare an "array index" annotation on `List<OrderItem>` to automatically create the desired GSI. Indexes serving SQL++ should be created and managed in Couchbase according to environment policies.

### 9.2. Using `@Query` for `ANY`

Example repository finding orders belonging to a tenant and containing a SKU in the array:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;

public interface SalesOrderRepository
        extends CouchbaseRepository<SalesOrder, String> {

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
           "AND tenantId = $1 " +
           "AND ANY item IN items SATISFIES item.sku = $2 END")
    List<SalesOrder> findContainingSku(String tenantId, String sku);
}
```

`#{#n1ql.selectEntity}` and `#{#n1ql.filter}` are Spring Data Couchbase entity-mapping helper expressions. The filter expression may add an entity type condition, such as `_class`, and thereby affect whether a partial index is compatible. `$1` and `$2` are parameters; do not concatenate SKU values directly from requests into SQL++.

For array queries with complex conditions, `@Query` lets you express `ANY` or `UNNEST` accurately. Do not assume that derived query method names like `findByItemsSku(...)` always produce the desired syntax and semantics across every Spring Data version.

### 9.3. `CouchbaseTemplate`

`CouchbaseTemplate` is useful when the data access layer needs dynamic conditions, projections, or pagination that fixed repository methods do not cover. When a template runs a SQL++ query containing `ANY`, the optimizer still relies on the same Query Service array indexes.

A SQL++ statement you can use as a verification benchmark:

```sql
SELECT META(o).id AS orderId, o.tenantId, o.status
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND ANY item IN o.items
      SATISFIES item.sku = $sku
      END;
```

This is a query template for inspecting index behavior. Exact `CouchbaseTemplate` API calls and projection mapping depend on the Spring Data Couchbase version; do not treat this illustrative `SELECT` as a complete Java method.

### 9.4. Reactive APIs Do Not Change Index Requirements

`ReactiveCouchbaseRepository` and reactive APIs can return `Flux`/`Mono`, helping the application handle asynchronous I/O and backpressure. However, if the Query Service has to scan too many documents or expand arrays with `UNNEST` and filter afterward, reactive execution **does not eliminate** that work.

Optimize predicates, array indexes, `SELECT`, `LIMIT`, and pagination strategy first; only then measure reactive effectiveness under high-concurrency scenarios.

## 10. Using `EXPLAIN` to Confirm the Array Index Is Actually Chosen

For the query finding orders by SKU and tenant:

```sql
EXPLAIN
SELECT META(o).id AS orderId, o.tenantId
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND ANY item IN o.items
      SATISFIES item.sku = "SKU-42"
      END;
```

If you created `ix_orders_tenant_item_sku`, look for the following in the plan:

| Indicator | Question |
| --- | --- |
| `IndexScan` or `IndexScan3` | Is `ix_orders_tenant_item_sku` selected? |
| `spans`/scan conditions | Is the index narrowed by `tenantId` and the `item.sku` value? |
| `Filter` | How many predicates remain to be checked after the scan? |
| `Fetch` | Does it need to read the original JSON to verify conditions or return all fields? |
| `Order` | Does the query have to perform extra sorting? |
| `Distinct`/`Group` | With `UNNEST` or repeated items, do results require deduplication/aggregation? |
| `Limit` | Is pagination applied at the document level or at the post-`UNNEST` row level? |

Operator names depend on the Couchbase version. Never conclude "the array index works great" just because you see `IndexScan`; also inspect **scan ranges, entry counts read, and `Fetch` cost**.

Check index metadata:

```sql
SELECT name, state, index_key, condition
FROM system:indexes
WHERE bucket_id = "commerce"
  AND scope_id = "sales"
  AND keyspace_id = "orders";
```

The index must be built and in a usable state (typically `online`) before expecting the optimizer to pick it. After `CREATE INDEX`, wait for builds and updates to finish according to deployment procedures.

### 10.1. When the Index Is Not Selected

Check sequentially:

1. Does the actual SQL++ from the application use the **exact same path and array expression** as the index? For example, `items`, `item.sku`, and `ANY` syntax.
2. Is the query finding documents with `ANY` or generating rows with `UNNEST`? Is the current index `DISTINCT ARRAY` or `ALL ARRAY`?
3. Did the query omit a leading key of a composite index such as `tenantId`?
4. Does a partial array index have `_class`, `deleted`, or `status` conditions? Does the query imply all of those predicates?
5. Are actual data types consistent? Is `item.sku` a string in every document, or do `NULL`/`MISSING` exist?
6. Is the index `online`? Did the optimizer choose another index it estimated as cheaper?

Measure Query Profile and metrics on representative data: scanned index entries, fetched documents, execution duration, Index Service resources, and response latency. A dataset of just a few documents can hide array expansion problems on large collections.

## 11. `NULL`, `MISSING`, Empty Arrays, and Heterogeneous Data

Real JSON data may contain:

```json
{ "items": [] }
```

```json
{ "items": null }
```

```json
{ "items": [{ "quantity": 2 }] }
```

```json
{ "items": [{ "sku": null, "quantity": 2 }] }
```

And documents completely **missing the `items` field**. These cases differ semantically; an array index on `item.sku` should also not be treated as a general index for finding all documents missing `items`, missing `sku`, or having wrong data types.

A query selecting documents with at least one specific SKU:

```sql
WHERE ANY item IN o.items SATISFIES item.sku = "SKU-42" END
```

is not equivalent to a query finding documents without an array, with an empty array, or missing `sku`. If the product needs a data-quality report for "orders with no items," design a dedicated query and index for **that anomaly report group**, rather than expecting the SKU search array index to optimize those cases too.

**Mapping recommendation:** Normalize the `items` list to a consistent structure (an array of objects with typed `sku` and `quantity`); explicitly define whether `items = []` is valid in business logic. Application-layer validation prevents queries with excessive branches handling malformed data.

## 12. Update Cost, TTL, CAS, Transactions, and Scan Consistency

### 12.1. Each Element Can Create Additional Index Entries

With an array index, a document with 50 line items can require many more entries than a document with one line. When array element counts are large, total index entries and maintenance costs can rise substantially. The difference between `DISTINCT` and `ALL` also becomes pronounced when many elements in the same document repeat values.

When the application adds, modifies, or removes `items` elements, Couchbase must update affected index entries. Do not create numerous indexes on every element property just because fields exist in JSON. Prioritize hot query patterns and measure cost/benefit on real workloads.

### 12.2. Updating Arrays: Risk of Concurrent Overwrites

Suppose two requests read the same order concurrently and both edit `items`. Without concurrency control, one write can overwrite the other's changes. **CAS** is a document version checking mechanism to detect conflicts and support controlled retries. If changes span multiple documents/collections, evaluate appropriate transactions instead of relying on array indexes.

Indexes help **reading/searching**, not resolving array write conflicts. If the application maintains an auxiliary field like `allSkus`, it must be kept synchronized with the source array to ensure consistent search data.

### 12.3. TTL and Indexes

Documents that expire via TTL are no longer valid records for queries; affected indexes need to reflect that removal. However, TTL is not an array index and does not make `ANY` queries faster on its own. If business rules require retaining data over time, combine TTL with appropriate time conditions/indexes.

### 12.4. SQL++ May Not Immediately See New Mutations

GSIs are maintained asynchronously relative to KV operations. After `save(...)` finishes, an `ANY` query via an array index using speed-oriented consistency may temporarily not reflect the just-written change.

| Scan Consistency | What to Understand |
| --- | --- |
| `NOT_BOUNDED` | Does not wait for the index to catch up with mutations before executing; lower latency in many cases, though results may be temporarily stale |
| `REQUEST_PLUS` | Waits for the index to catch up with relevant mutations before querying; fresher data, though wait time may increase |

If you already know the ID of the modified order and only need to read back that single order, KV `findById` is the direct option. If you need to search **a set of orders** by SKU right after a mutation, choose scan consistency based on business requirements, your Spring Data/SDK version's API, and latency measurements. An optimal array index does not automatically guarantee read-your-writes for every SQL++ query.

## 13. Common Mistakes

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `ANY` query is very slow despite having a primary index | Primary index does not organize entries by array SKU | Create an array secondary index compatible with the `ANY` expression |
| Created index on `items.sku` but it is ineffective | `items` is an object array; a field-path index does not match element lookup | Review `DISTINCT ARRAY item.sku FOR item IN items END` definition |
| Query by SKU and quantity returns invalid orders | Two conditions written in two separate `ANY` expressions | Put both predicates inside the same `SATISFIES` |
| `UNNEST` returns duplicate `orderId`s | One order has multiple matching elements | Decide whether you want orders or line items; consider `ANY` or proper `DISTINCT` handling |
| `ORDER BY` and `LIMIT` give strange pagination results | Paginating at item level instead of order level; missing stable ordering | Explicitly define pagination level, sort keys, and matching index |
| SKU-only index is not chosen when tenant is added | Missing composite index or optimizer chooses another plan | Try `(tenantId, DISTINCT ARRAY ... END)` and inspect `EXPLAIN` |
| Partial array index is not used | Query lacks entity type or soft-delete predicates | Compare actual SQL++, `_class`, `deleted`, and index condition |
| Recently updated data is missing in SKU search results | Asynchronous GSI updates | Review scan consistency; for a known ID, use KV lookup |
| Index is huge and write throughput drops | Arrays have many elements, using `ALL`, or redundant indexes | Measure entry counts, drop unused indexes, consider `DISTINCT` when semantics allow |

## 14. Practice Exercise: Designing Indexes for Three Screens

Suppose a sales API has three screens:

1. **A — Order lookup by SKU:** takes `tenantId` and `sku`; returns a list of orders, each appearing once.
2. **B — Line-item report:** takes `tenantId` and `sku`; returns individual line items with `quantity` for totaling.
3. **C — Shipping statistics:** takes `tenantId` and `city`; filters on `shipping.address.city`.

### Step 1 — Write Queries with Exact Semantics

Screen A:

```sql
SELECT META(o).id AS orderId, o.status
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND ANY i IN o.items SATISFIES i.sku = "SKU-42" END;
```

Screen B:

```sql
SELECT META(o).id AS orderId, i.sku, i.quantity
FROM `commerce`.`sales`.`orders` AS o
UNNEST o.items AS i
WHERE o.tenantId = "TENANT-A"
  AND i.sku = "SKU-42";
```

Screen C:

```sql
SELECT META(o).id AS orderId, o.shipping.address.city AS city
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND o.shipping.address.city = "Ha Noi";
```

### Step 2 — Propose Indexes

For A, try:

```sql
CREATE INDEX ix_practice_tenant_sku
ON `commerce`.`sales`.`orders`(
    `tenantId`,
    DISTINCT ARRAY i.sku FOR i IN items END
);
```

For B, try an `ALL ARRAY` index suited for `UNNEST` and compare scan/`Fetch` costs against A's index. Do not assume B must share A's index just because both filter by SKU.

For C, try:

```sql
CREATE INDEX ix_practice_tenant_city
ON `commerce`.`sales`.`orders`(
    `tenantId`, `shipping`.`address`.`city`
);
```

Pattern C has no array along the filtered path, so a regular secondary index is a sensible starting point.

### Step 3 — Check `EXPLAIN` for Each Query

Run `EXPLAIN` on A, B, and C using the exact SQL++ and parameters used by the application. Record the selected index name, estimated/actual scanned entries, `Fetch` operator, whether results are at the document or item level, and latency. Also test orders with multiple `SKU-42` lines, orders missing `items`, and orders with `items = []`.

### Step 4 — Evaluate Impact on Writes and Concurrency

Generate data with varying item counts—for instance 1, 5, and 50 elements per document. Compare index cost between `DISTINCT` and `ALL` based on actual repeated SKU counts. Test updating an array and immediately querying by SKU, observing the difference between default consistency and a mode requiring fresher index updates. Ensure the application layer handles update conflicts via CAS/transactions when business logic requires it.

### Self-Check Questions

1. Why does `shipping.address.city` typically use a field-path index, whereas `items[*].sku` usually needs an array index?
2. How do `DISTINCT ARRAY` and `ALL ARRAY` differ when a document has three lines with the same SKU?
3. Write SQL++ to find orders containing an item with `sku = "SKU-42"` and `quantity >= 2` **on the same item**.
4. Why can `UNNEST` return multiple rows with the same `orderId` while `ANY` does not?
5. Why doesn't a single-level array index on `items` automatically optimize a two-level query on `packages[*].lines[*]`?
6. When a repository returns an entity with `@TypeAlias` and an index has a `_class` predicate, what must you check before concluding the index can be used?
7. Why might a SQL++ query through an array index temporarily return stale results right after updating an item via KV?

**Conclusion:** With Couchbase, **nested object paths** and **array elements** require different indexing strategies. Use `ANY` when checking whether a document contains a matching element, use `UNNEST` when accessing individual elements, and design `DISTINCT ARRAY`/`ALL ARRAY` according to semantics and workload. In **Spring Data Couchbase**, array queries must be logically accurate, compatible with mapping and array indexes; verify with `EXPLAIN`, measure read/write costs, and choose a consistency level that meets business requirements before deploying.
