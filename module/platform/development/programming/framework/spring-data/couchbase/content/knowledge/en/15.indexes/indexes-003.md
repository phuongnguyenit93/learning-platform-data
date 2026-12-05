# Composite Indexes and Field Ordering in Spring Data Couchbase

When a SQL++ query filters by customer, status, and timestamp while also sorting and paginating, single-field indexes on each field are often not efficient enough. A **composite index** lets Couchbase organize index entries by multiple keys sorted in a defined order. That order determines which queries can narrow the scan range, leverage index ordering, and avoid unnecessary document fetches.

This lesson belongs to the **Indexes** chapter of the **SPRING_DATA_COUCHBASE** module. Its content aligns closely with building the data access layer in Spring Data Couchbase: document mapping across bucket/scope/collection, repositories, `CouchbaseTemplate`, and SQL++; it also connects to write performance, TTL, CAS, transactions, scan consistency, and reactive APIs in real-world operations.

## 1. Objectives

After this lesson, you will be able to:

1. Explain how a composite index is ordered by its keys and why two indexes containing the same fields in different orders are not equivalent.
2. Analyze the **leading key**, **leftmost prefix**, equality conditions, range conditions, `IN`, and `ORDER BY`.
3. Propose indexes for multi-condition repository/SQL++ queries, distinguishing the impact of filter key order from `ASC`/`DESC` direction.
4. Use `EXPLAIN`, Query Profile, and query statistics to verify index scanning, `Fetch`, and sorting.
5. Balance read benefits against storage overhead, index update costs, pagination, and application consistency levels.

## 2. Context: Query Patterns Determine Index Structure

Suppose a multi-tenant order management system stores documents in:

| Component | Illustrative Name |
| --- | --- |
| Bucket | `commerce` |
| Scope | `sales` |
| Collection | `orders` |
| Document ID | `order::1001` |

Document `order::1001`:

```json
{
  "_class": "com.example.sales.SalesOrder",
  "tenantId": "T-A",
  "customerId": "C-42",
  "status": "PAID",
  "createdAt": "2026-11-20T08:15:00Z",
  "total": 1500000,
  "currency": "VND"
}
```

In this example, `createdAt` is a UTC ISO-8601 string in a consistent format so that string comparison and sorting match chronological order. When using `Instant` or Spring Data converters, confirm the **actual value stored in Couchbase** before creating indexes; the representation may depend on mapping/conversion.

Consider two business requirements:

- **Tenant order list:** `WHERE tenantId = ? AND status = ? ORDER BY createdAt DESC LIMIT 20`.
- **System-wide report:** `WHERE status = ? AND createdAt >= ? ORDER BY createdAt DESC`.

Both queries use `status` and `createdAt`, but the first filters by `tenantId` while the second does not. An index well designed for the first query is not necessarily good for the second. This is why you should **never choose key order solely from the field list in an entity**.

## 3. What Is a Composite Index?

A composite secondary index includes multiple keys, typically paths/expressions on a document. For example:

```sql
CREATE INDEX ix_orders_tenant_status_created
ON `commerce`.`sales`.`orders`(
    `tenantId`,
    `status`,
    `createdAt` DESC
);
```

Conceptually, index entries are ordered by the **key tuple**:

```text
(tenantId, status, createdAt DESC) -> document

("T-A", "CANCELLED", "2026-11-23T07:00:00Z") -> order::...
("T-A", "PAID",      "2026-11-25T09:00:00Z") -> order::...
("T-A", "PAID",      "2026-11-20T08:15:00Z") -> order::1001
("T-A", "SHIPPED",   "2026-11-24T10:00:00Z") -> order::...
("T-B", "PAID",      "2026-11-25T11:00:00Z") -> order::...
```

The table above only illustrates logical ordering; it is not the exact physical storage layout or query return format of Couchbase. Within each group sharing `tenantId`, `status` values are grouped together; within each group sharing the first two keys, `createdAt` is sorted descending.

Therefore, when both `tenantId = "T-A"` and `status = "PAID"` are known, the Query Service can locate a very narrow range containing paid orders for tenant A and read them newest-first.

If you swap the order:

```sql
CREATE INDEX ix_orders_status_tenant_created
ON `commerce`.`sales`.`orders`(
    `status`,
    `tenantId`,
    `createdAt` DESC
);
```

The field set is the same, but the index is organized first by `status` and then by `tenantId`. Both can generally satisfy queries that **fix both keys with `=` conditions**; they differ sharply for queries filtering on only one of the two fields and for other workload variations.

> **Foundational rule:** Choose key order based on the *set of query patterns you need to serve*, not based on the order of properties in a Java class or the order conditions are written in `WHERE`.

## 4. Leading Key and the Leftmost Prefix Rule

### 4.1. Why Does the Leading Key Matter?

Given the index:

```sql
CREATE INDEX ix_orders_tenant_status_created
ON `commerce`.`sales`.`orders`(
    `tenantId`, `status`, `createdAt` DESC
);
```

Consider the following queries:

| Query Condition | Ability to Leverage Index | Explanation |
| --- | --- | --- |
| `tenantId = ?` | Usually good | Narrows by the leading key |
| `tenantId = ? AND status = ?` | Usually very good | Consecutively narrows by the first two keys |
| `tenantId = ? AND status = ? AND createdAt >= ?` | Usually good | Two equality keys before the range key |
| `tenantId = ? AND createdAt >= ?` | Can leverage tenant part, but not optimal for the time range | Does not fix `status` in the middle |
| `status = ?` | Usually inefficient with this index | Missing condition on the leading key `tenantId` |
| `createdAt >= ?` | Usually inefficient with this index | Both leading keys are unconstrained |

These are **common design principles**, not a promise that the optimizer will always pick or skip a given index. Couchbase may use an index for a broad scan or push some conditions into filtering, but trailing fields should not be treated as an efficient standalone lookup path when leading keys are missing.

An easy mental model:

```text
Index: (tenantId, status, createdAt DESC)

Good:    tenantId = ?  ->  status = ?  ->  createdAt range
Fair:    tenantId = ?  ->  [missing status]  ->  filter createdAt
Poor:    [missing tenantId]  ->  status = ?
```

### 4.2. Does the Order of Conditions Written in `WHERE` Matter?

The following two queries are equivalent in filtering logic:

```sql
-- Query 1
SELECT META(o).id
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "T-A" AND o.status = "PAID";

-- Query 2
SELECT META(o).id
FROM `commerce`.`sales`.`orders` AS o
WHERE o.status = "PAID" AND o.tenantId = "T-A";
```

The optimizer parses query expressions; you do not need to reorder `AND` clauses in `WHERE` to "match" index order. What matters is the **key order in the index definition** and the **type of condition applied to each key**.

### 4.3. How Far Can an Index Be Shared?

An index `(tenantId, status, createdAt DESC)` can serve multiple queries using the `tenantId` prefix, or `tenantId + status`. However, do not assume it completely replaces `(tenantId, createdAt DESC)`: a query `WHERE tenantId = ? ORDER BY createdAt DESC` generally does not share the same `createdAt` order across **the whole tenant**, because entries in the first index are partitioned into `status` groups.

If both patterns are important, measure and evaluate whether two indexes are needed. A composite index with more keys is not always better than a shorter index.

## 5. Ordering Equality, Range, and Sort Keys

### 5.1. Place Equality Filters Before Range Keys in the Primary Pattern

For example, an API needs orders with:

```sql
SELECT META(o).id AS id, o.tenantId, o.status, o.createdAt
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "T-A"
  AND o.status = "PAID"
  AND o.createdAt >= "2026-11-01T00:00:00Z"
ORDER BY o.createdAt DESC
LIMIT 20;
```

Reasonable candidate:

```sql
CREATE INDEX ix_orders_tenant_status_created
ON `commerce`.`sales`.`orders`(
    `tenantId`,
    `status`,
    `createdAt` DESC
);
```

First, the index can narrow the `tenantId`, `status` groups via equality conditions. Then the Query Service scans the matching time range, potentially reusing `createdAt DESC` order from the index.

If changed to `(tenantId, createdAt DESC, status)`, the system can still narrow by tenant and time, but once inside the `createdAt` range, the trailing `status` condition generally cannot form a single tight contiguous scan range as with `status` before `createdAt`. As a result, it may have to inspect more entries with non-matching statuses.

**Practical rule of thumb:** For the `equality + equality + range + ORDER BY range-key` pattern, try placing equality conditions first, followed by the range/sort key. Always verify in `EXPLAIN` and on real data because the optimizer has other options.

### 5.2. Multiple Equality Conditions: Which Field Goes First?

Compare:

```sql
CREATE INDEX ix_a ON `commerce`.`sales`.`orders`(
    `tenantId`, `status`, `createdAt` DESC
);

CREATE INDEX ix_b ON `commerce`.`sales`.`orders`(
    `status`, `tenantId`, `createdAt` DESC
);
```

For `tenantId = ? AND status = ?`, both indexes can apply equality conditions to their first two keys. Deciding the order should consider:

- **Prefix reusability:** If many endpoints filter only by tenant, leading with `tenantId` is often beneficial; if many reports filter by status across the entire system, leading with `status` may be beneficial.
- **Selectivity and data distribution:** One tenant may have few orders while another is huge; `PAID` status may dominate. Actual distribution impacts scanned entries and index selection.
- **Business query guarantees:** If every query must bind tenant for logical data isolation, putting tenant first reflects that access pattern.
- **Impact on subsequent conditions:** When range or sort conditions follow, check whether preceding keys are fixed by equality conditions.

There is no absolute rule to **"always put the highest-selectivity field first"** for every composite index. If queries always include equality conditions on both leading keys, the main difference may lie in other queries that reuse the prefix. Choose based on the **entire workload**.

### 5.3. `IN` Differs from a Single Equality Condition

Suppose you want orders in two statuses:

```sql
SELECT META(o).id, o.status, o.createdAt
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "T-A"
  AND o.status IN ["PAID", "SHIPPED"]
ORDER BY o.createdAt DESC
LIMIT 20;
```

The index `(tenantId, status, createdAt DESC)` organizes entries **per status group**. Each group may be sorted by `createdAt DESC`, but combining the two groups **does not automatically produce descending chronological order across the whole result set**. Therefore, the plan may require an extra `Order` operator or a sorted merge step, depending on version capabilities and how the optimizer plans the query.

Do not assume that having `createdAt DESC` in the index eliminates sorting for `ORDER BY createdAt DESC`. Check `EXPLAIN` with the exact `IN` condition and actual value count.

## 6. Key Direction `ASC`/`DESC` and `ORDER BY` Compatibility

When defining an index, each key can specify a sort direction:

```sql
CREATE INDEX ix_orders_tenant_created_desc
ON `commerce`.`sales`.`orders`(
    `tenantId` ASC,
    `createdAt` DESC
);
```

With the query:

```sql
SELECT META(o).id AS id, o.createdAt
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "T-A"
ORDER BY o.createdAt DESC
LIMIT 20;
```

Because `tenantId` is fixed with `=`, `createdAt DESC` gives the order within the selected tenant's slice. If the query/index satisfies other pushdown conditions, the Query Service can skip an extra sort step and apply early limit termination.

Conversely:

```sql
SELECT META(o).id AS id, o.status, o.createdAt
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "T-A"
ORDER BY o.createdAt DESC
LIMIT 20;
```

This query **does not fix `status`**. If only `(tenantId, status, createdAt DESC)` exists, entries are grouped by `status` first; thus that index does not already provide `createdAt` order across the whole tenant.

Points to distinguish:

- `ORDER BY` must be compatible with the order of the varying index keys after the fixed equality keys.
- Specifying `DESC` is helpful when the query pattern wants newest first, but it **does not mean** every `DESC` query forces creating a separate index; reverse scanning and pushdown capability depend on the plan, key directions, and version.
- For `ORDER BY createdAt DESC, orderNumber DESC`, if both fields need optimization, consider placing the sort keys in the index in matching order after equality keys.
- Documents with identical `createdAt` values may not have a stable order across queries if sorted only by timestamp. For stable pagination, add a deterministic secondary tie-breaker key with uniqueness, and verify the index covers that full `ORDER BY`.

## 7. Connecting to Repositories and `CouchbaseTemplate`

### 7.1. Document Mapping and Derived Queries

Illustrative entity:

```java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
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

    // Constructors, getters and setters omitted.
}
```

Repository:

```java
import java.time.Instant;
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface SalesOrderRepository
        extends CouchbaseRepository<SalesOrder, String> {

    List<SalesOrder> findByTenantIdAndStatusOrderByCreatedAtDesc(
        String tenantId, String status
    );

    List<SalesOrder> findByTenantIdAndStatusAndCreatedAtGreaterThanEqualOrderByCreatedAtDesc(
        String tenantId, String status, Instant from
    );
}
```

Example call:

```java
var orders = repository.findByTenantIdAndStatusOrderByCreatedAtDesc(
    "T-A", "PAID"
);
```

Spring Data constructs the SQL++ query from the method name's properties and filters (depending on version and mapping configuration). The composite index `(tenantId, status, createdAt DESC)` is a **candidate**, though you need to know whether the actual query adds `_class`, projections, or other conditions.

> **Attention:** A method returning `List<SalesOrder>` like above can return a huge number of documents if unbounded. In real APIs, apply appropriate limits/pagination and consider projections when only a few fields are needed.

### 7.2. `@Query` Illustrating Explicit Limits and Filters

```java
import java.util.List;
import org.springframework.data.couchbase.repository.Query;

public interface SalesOrderRepository
        extends CouchbaseRepository<SalesOrder, String> {

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
           "AND tenantId = $1 AND status = $2 " +
           "ORDER BY createdAt DESC LIMIT 20")
    List<SalesOrder> findLatestPaidOrders(String tenantId, String status);
}
```

`#{#n1ql.selectEntity}` and `#{#n1ql.filter}` are helper expressions that generate a query matching entity mapping. The example uses `$1` and `$2` to pass query values instead of concatenating input directly into strings.

In Spring Data Couchbase, an entity query may need a `_class` type filter or a configured alias. If the Query Service must also filter by `_class`, key order and covering eligibility can differ from hand-written SQL++. Only evaluate indexes based on the SQL++ **actually sent by the application**.

### 7.3. `CouchbaseTemplate` and Reactive APIs

`CouchbaseTemplate` lets you write flexible queries instead of relying on repository method names; when commands execute via SQL++, the same rules for leading keys, ranges, and index ordering still apply.

Similarly, `ReactiveCouchbaseRepository` or reactive templates change how the application handles I/O and streams results, **not the reality** of how many entries the Query/Index Service must scan. A query performing extra sorting or over-scanning can still be slow even when the API returns `Flux`. Optimize the right indexes first before testing reactive concurrency benefits under high load.

## 8. `EXPLAIN`: Verifying Composite Indexes and Key Order

### 8.1. Checking Whether the Query Uses the Expected Index

```sql
EXPLAIN
SELECT META(o).id AS id, o.tenantId, o.status, o.createdAt
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "T-A"
  AND o.status = "PAID"
  AND o.createdAt >= "2026-11-01T00:00:00Z"
ORDER BY o.createdAt DESC
LIMIT 20;
```

In the plan, check:

| Component | Question to Answer |
| --- | --- |
| `IndexScan` / `IndexScan3` | Which composite index did the optimizer choose? Is it `ix_orders_tenant_status_created`? |
| `spans` or index range | Are `tenantId` and `status` used to narrow the scan range? Is a range applied to `createdAt`? |
| `index_key` / `index_order` | Are the index key order and direction compatible with `ORDER BY`? |
| `Filter` | Are any conditions applied only after the scan, increasing the data examined? |
| `Fetch` | Does the Query Service have to read original documents because the index lacks some returned fields? |
| `Order` | Is there an extra sort step, or can index order be reused? |
| `Limit` | Is the result limit enforced efficiently in the plan? |

Operator names and JSON fields vary across Couchbase versions; instead of relying on exact fixed names, read their **function** within the specific plan.

### 8.2. Comparing Two Queries Differing Only by `status`

Query A:

```sql
EXPLAIN
SELECT META(o).id, o.createdAt
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "T-A" AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

Query B:

```sql
EXPLAIN
SELECT META(o).id, o.createdAt
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "T-A"
ORDER BY o.createdAt DESC
LIMIT 20;
```

For the index `(tenantId, status, createdAt DESC)`, A fixes the first two keys, whereas B only fixes `tenantId`. Thus B may need extra sorting or pick a different index. B is a candidate for `(tenantId, createdAt DESC)` if this is an important endpoint.

This is a practical experiment to see how **omitting a single filter field can alter the entire sorting plan**.

### 8.3. Checking Index Status

```sql
SELECT name, state, index_key, condition
FROM system:indexes
WHERE bucket_id = "commerce"
  AND scope_id = "sales"
  AND keyspace_id = "orders";
```

An index must be created and finish building, typically reaching the `online` state, before the optimizer can use it. To evaluate real-world timing, inspect Query Profile/metrics on data with representative distribution: scanned entries, fetched documents, sort time, p95/p99 latency, and Index Service resources.

You can use the `USE INDEX` hint to **diagnose** two indexes while studying plans:

```sql
EXPLAIN
SELECT META(o).id, o.status, o.createdAt
FROM `commerce`.`sales`.`orders` AS o
USE INDEX (ix_orders_tenant_status_created USING GSI)
WHERE o.tenantId = "T-A" AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

Hints let you test an access path, but **you should not force indexes by default in production queries**: a hint can become suboptimal as data, cardinality, or available indexes evolve. Compare plans with and without hints alongside metrics before deciding.

## 9. Extensions: Covering Indexes, Expressions, and Partial Indexes

### 9.1. Key Order and Covering Are Two Separate Goals

Suppose a list table only needs `tenantId`, `status`, `createdAt`, and `total`:

```sql
CREATE INDEX ix_orders_list_cover
ON `commerce`.`sales`.`orders`(
    `tenantId`, `status`, `createdAt` DESC, `total`
);

SELECT o.tenantId, o.status, o.createdAt, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "T-A" AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

The first three keys serve filtering and sorting; `total` at the end gives the query a chance to retrieve everything from the index without having to `Fetch` original JSON. An index is called **covering** for a *specific query*, not for every query that uses that index.

If a repository returns the full entity, including fields outside the index and mapping metadata, the plan may still have to `Fetch`. Expanding an index to cover whole entities is rarely economical; measure the benefit on small, read-heavy projections.

### 9.2. When a Filter Field Is an Expression

Query:

```sql
SELECT META(o).id, o.customerId
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "T-A"
  AND LOWER(o.customerId) = "c-42";
```

An index containing plain `customerId` does not necessarily match `LOWER(customerId)` directly. You can design an **expression index** following the actual usage pattern:

```sql
CREATE INDEX ix_orders_tenant_customer_lower
ON `commerce`.`sales`.`orders`(
    `tenantId`,
    LOWER(`customerId`)
);
```

The expression in the query must be compatible with the index expression for the optimizer to use it. If you can normalize data on write, consider doing so to avoid applying functions on every query; choose based on data requirements and measurements.

### 9.3. When Querying Only a Fixed-Condition Document Subset

If a dashboard always filters `status = "OPEN"` and `tenantId = ?`, a partial index can be used:

```sql
CREATE INDEX ix_orders_open_tenant_created
ON `commerce`.`sales`.`orders`(
    `tenantId`,
    `createdAt` DESC
)
WHERE `status` = "OPEN";
```

This index includes entries satisfying the predicate `status = "OPEN"`. It can be smaller than an index covering all statuses; however, it only applies when the query **implies the partial index condition**. If `status` is a dynamic parameter, verify prepared queries and actual plans rather than assuming the index is chosen for every value.

## 10. Operational Notes: More Indexes Are Not Always Better

Composite indexes often reduce scanned entries, yet each index is a structure that must be maintained whenever documents change. Adding many similar indexes can:

- Increase index storage, Index Service resources, and build time.
- Increase update work on inserts, updates, deletes, or TTL expirations.
- Complicate optimizer choices and deployment, tuning, and retirement workflows.

Therefore, when two endpoints can share an index, measure whether sharing delivers sufficient performance before creating another index. When query patterns require **different leading keys** or incompatible sort orders, multiple specialized indexes are sometimes necessary.

**Consistency is not determined by index key order.** GSIs update asynchronously relative to KV writes; SQL++ queries using `NOT_BOUNDED` may temporarily read stale data after `save(...)`. `REQUEST_PLUS` waits for the index to catch up with relevant updates, providing fresher results at the potential cost of higher latency. Reading back a single document with a known ID via KV is a different case from filtering document sets via SQL++.

CAS supports conditional updates by document version, transactions provide atomicity across an operation scope, and TTL governs document lifetime. None of those three can fix a query doing a wide index scan due to poorly ordered keys. Conversely, a well-ordered index does not on its own resolve write conflicts or business consistency requirements.

## 11. Practice Exercise: Designing Key Order from Workload

Suppose four endpoints share `commerce.sales.orders`:

| API | Core SQL++ | Worthy Starting Index Candidate |
| --- | --- | --- |
| A. List by tenant and status | `tenantId = ? AND status = ? ORDER BY createdAt DESC` | `(tenantId, status, createdAt DESC)` |
| B. Tenant's recent orders, all statuses | `tenantId = ? ORDER BY createdAt DESC` | `(tenantId, createdAt DESC)` |
| C. System-wide paid order report | `status = ? AND createdAt >= ?` | `(status, createdAt DESC)` |
| D. History of a customer within a tenant | `tenantId = ? AND customerId = ? ORDER BY createdAt DESC` | `(tenantId, customerId, createdAt DESC)` |

The indexes in the table are **candidates** to validate, not a mandatory list to create blindly. If B is rarely called and higher latency is acceptable, the team might defer creating a dedicated index. If C scans a large share of orders across the whole system, measure `status` selectivity and date bounds before expecting one index to solve all query cost.

### Step-by-Step Execution

**Step 1 — Record the actual SQL++.** Inspect the statement generated by repositories, `@Query`, or `CouchbaseTemplate`, including `_class`, `ORDER BY`, `LIMIT`, range filters, and projections.

**Step 2 — Group keys by role.** Mark equality-compared fields, range-compared fields, sort fields, and fields appearing only in `SELECT`. In particular, never place a display-only field before filter fields just because it appears first in the entity class.

**Step 3 — Propose at least two orderings when multiple query patterns exist.** For instance, compare `(tenantId, status, createdAt DESC)` with `(status, tenantId, createdAt DESC)`. Compare how many endpoints can reuse each prefix.

**Step 4 — Check execution plans.** Run `EXPLAIN` for A, B, C, and D with each index. Inspect `IndexScan`, spans, `Order`, `Fetch`, and conditions not pushed down to the scan.

**Step 5 — Measure on representative data.** Use Query Profile/metrics on a sufficiently large dataset featuring large/small tenants and common/rare statuses. Measure both response time and insert/update cost when adding indexes.

**Step 6 — Keep only truly necessary indexes.** Document which endpoints use each index, name them clearly, and verify endpoint plans before dropping old indexes.

### Self-Check Questions

1. With index `(tenantId, status, createdAt DESC)`, why does `WHERE tenantId = ? AND status = ?` benefit more than `WHERE status = ?`?
2. Why might `WHERE tenantId = ? ORDER BY createdAt DESC` need another index if the existing index places `status` between `tenantId` and `createdAt`?
3. When both `tenantId` and `status` have equality conditions, which field should come first? What additional query patterns should be reviewed before deciding?
4. Why might `status IN ["PAID", "SHIPPED"]` require extra sorting even though `createdAt DESC` is in the index?
5. What is the difference between "the index contains the `total` field" and "the index covers the query"?
6. Why is it necessary to analyze the SQL++ actually emitted by Spring Data instead of looking solely at repository method names?

**Conclusion:** Composite indexes shine when **key order reflects how queries narrow data and order results**. In Spring Data Couchbase, start from the real SQL++ generated by repositories/templates, place frequently co-filtered equality keys before range or sort keys, evaluate prefix reuse, and check `EXPLAIN`. A strong design always balances query performance with index maintenance costs and system consistency requirements.
