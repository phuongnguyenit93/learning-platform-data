# Invalid Queries Due to Keys, Indexes, or Data Types

In **Spring Data Cassandra**, a repository method may compile cleanly yet still have its CQL query rejected by Apache Cassandra at runtime. The root causes typically fall into three groups: `WHERE` conditions incompatible with the **partition key / clustering key**, filtering or sorting on a column **without an appropriate data access path**, and **CQL data type mismatches** against Java values or the actual schema. Understanding these errors accurately helps fix the data model or query at its root, rather than adding `ALLOW FILTERING` to temporarily bypass the error.

## 1. Why Can a Syntactically Valid Query Still Fail?

Cassandra distributes data by **partition key**; within each partition, data is ordered by **clustering columns**. Unlike relational databases that typically rely on a query optimizer to perform arbitrary scans or joins, an efficient Cassandra query needs a clear path to the partitions and rows it needs to read. A `SELECT` that is valid in SQL-like syntax is not automatically an allowed CQL query.

For example, a system stores orders by customer and timestamp:

```sql
CREATE TABLE IF NOT EXISTS shop.orders_by_customer (
    customer_id uuid,
    placed_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    PRIMARY KEY ((customer_id), placed_at, order_id)
) WITH CLUSTERING ORDER BY (placed_at DESC, order_id ASC);
```

In this table:

| Component | Role | Consequence for Queries |
| --- | --- | --- |
| `customer_id` | Partition key | Identifies the partition holding a customer's orders. |
| `placed_at` | First clustering column | Enables bounding a time range once the partition is identified. |
| `order_id` | Second clustering column | Distinguishes orders at the same timestamp; filtering on clustering keys must respect key order. |
| `status`, `total_amount` | Regular columns | Do not automatically provide an access path for arbitrary filtering/sorting. |

The following query is an access pattern suited to the table structure:

```sql
SELECT *
FROM shop.orders_by_customer
WHERE customer_id = ?
  AND placed_at >= ?
  AND placed_at < ?;
```

The `?` is a **bind marker** for parameterized queries in the application or driver; when testing directly in `cqlsh`, replace it with valid CQL literals. The condition includes the exact partition key and a range on the leading clustering column.

> **Principle:** Design Cassandra tables around the query patterns to be served. The existence of a column in a table does not mean it can be used for arbitrary filtering or sorting.

## 2. Partition Key and Clustering Key Errors

### 2.1. Missing Partition Key

```sql
-- Does not specify which customer's partition
SELECT * FROM shop.orders_by_customer
WHERE placed_at >= ?;
```

This requests a time-based lookup across multiple partitions. Cassandra typically rejects the query because there is no suitable access path, or requires filtering when no other access mechanism exists. Adding `LIMIT` does not fix the routing issue: limiting the number of returned rows does not guarantee limiting the amount of data scanned.

**How to handle:** If the feature needs to view orders for a customer, add `customer_id` in `WHERE`. If it needs to view all orders across a time range, design a **dedicated query table** using time buckets or a partition model suited to actual traffic; clearly determine how many partitions must be read.

### 2.2. Skipping a Preceding Clustering Column

```sql
-- Has customer_id but skips placed_at, filtering directly on order_id
SELECT * FROM shop.orders_by_customer
WHERE customer_id = ? AND order_id = ?;
```

Because `order_id` comes after `placed_at` in the clustering key, the query cannot arbitrarily skip the preceding column and treat `order_id` as an independent lookup key. Likewise, placing equality/range conditions on clustering columns must obey the ordering rules and comparison operators supported by your Cassandra version.

**How to handle:** If the timestamp is known, query using `customer_id` along with valid clustering columns. If the business frequently looks up orders solely by `order_id`, create a table such as `orders_by_id` with `order_id` as the partition key, and write corresponding data to both tables under a controlled update workflow.

### 2.3. Sorting by the Wrong Column or Scope

```sql
-- status is not a clustering column of the table
SELECT * FROM shop.orders_by_customer
WHERE customer_id = ?
ORDER BY status ASC;
```

In CQL, `ORDER BY` is primarily based on the **clustering columns** of the queried partition; even a secondary index on `status` does not turn that column into a table sort key. To display by status or a new ordering at scale, consider a table serving that exact access order, or sort in the application **only when the result set is already tightly bounded and small**.

### 2.4. Multi-Component Partition Keys

With `PRIMARY KEY ((tenant_id, customer_id), placed_at)`, `tenant_id` and `customer_id` **together form the partition key**, unlike a column that is merely a clustering key. Omitting one component of the partition key in a standard lookup query can make the query invalid. Do not confuse the nested parentheses `((...))` of a composite partition key with the ordering of clustering columns outside them.

## 3. Index and Filtering Errors

### 3.1. Filtering on Regular Columns Without an Appropriate Access Path

```sql
-- status is a regular column without a suitable index/access table
SELECT * FROM shop.orders_by_customer
WHERE status = ?;
```

The server message typically mentions that the query **may require filtering** or lacks sufficient key conditions. This differs from a syntax error: Cassandra understands the statement but has no acceptable access strategy given the current schema and predicates.

Fix options should be evaluated in the context of the query pattern:

1. **Query-driven table**: if frequently looking up orders by status within a tenant/time range, design a table such as `orders_by_tenant_status_day`, with partition and clustering keys allowing bounded reads. Avoid oversized partitions or a single partition for all records sharing a status.
2. **Secondary index / Storage-Attached Index (SAI)**: consider when supported by your Cassandra version, configuration, and query type; evaluate selectivity, data scale, number of partitions touched, and real-world performance. SAI is not present in every version/deployment.
3. **In-application filtering**: only appropriate after reading a small set via partition key with clear bounds, while accepting the data transfer cost.

Example syntax for creating a **traditional secondary index** (evaluate thoroughly before using in production):

```sql
CREATE INDEX IF NOT EXISTS orders_by_customer_status_idx
ON shop.orders_by_customer (status);
```

Creating an index does not guarantee every query on `status` will perform well, especially when values have low selectivity and data is scattered across many partitions. Test with realistic data and load.

### 3.2. Why You Should Not Fix Errors with `ALLOW FILTERING`

```sql
-- Can force Cassandra to filter large amounts of data; not a default solution
SELECT * FROM shop.orders_by_customer
WHERE status = ? ALLOW FILTERING;
```

`ALLOW FILTERING` is an acknowledgment permitting the server to perform filtering work that a normal query would reject. It **does not create an index**, does not turn a filter predicate into partition-key access, and can cause very high latency and I/O cost as data grows. Certain other CQL constraints can still cause the query to be rejected even with this clause. Only consider it after benchmarking, knowing the exact data scope, and accepting the cost.

## 4. Data Type, Entity Mapping, and Schema Mismatch Errors

### 4.1. Query Values Not Matching CQL Types

The example schema declares:

| CQL Column | Cassandra Type | Common Java Type |
| --- | --- | --- |
| `customer_id`, `order_id` | `uuid` | `java.util.UUID` |
| `placed_at` | `timestamp` | `java.time.Instant` |
| `status` | `text` | `String` |
| `total_amount` | `decimal` | `java.math.BigDecimal` |

Example type mismatch:

```sql
-- customer_id is uuid, not an arbitrary string
SELECT * FROM shop.orders_by_customer
WHERE customer_id = 'customer-A';
```

In the application, you also should not pass an arbitrary `String` into a parameter defined as `UUID`. Validate/parse the input at the API layer before calling the repository:

```java
UUID customerId;
try {
    customerId = UUID.fromString(rawCustomerId);
} catch (IllegalArgumentException ex) {
    throw new IllegalArgumentException("customerId must be a valid UUID", ex);
}
```

Other errors can surface **before** the request reaches the server if the driver cannot find a codec to convert a Java value to a CQL type, or when Spring Data cannot map a property. Do not assume every data type error is an `InvalidQueryException` from Cassandra.

### 4.2. Entity Keys Must Match Table Keys

One way to map the schema above (imports, constructors, and accessors omitted to focus on the key):

```java
@PrimaryKeyClass
public class OrderKey implements java.io.Serializable {
    @PrimaryKeyColumn(
        name = "customer_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private UUID customerId;

    @PrimaryKeyColumn(
        name = "placed_at", ordinal = 1,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING
    )
    private Instant placedAt;

    @PrimaryKeyColumn(
        name = "order_id", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.ASCENDING
    )
    private UUID orderId;

    // Appropriate constructor, getters/setters, equals, and hashCode.
}

@Table("orders_by_customer")
public class OrderByCustomer {
    @PrimaryKey
    private OrderKey key;

    @Column("status")
    private String status;

    @Column("total_amount")
    private BigDecimal totalAmount;

    // Constructor and getters/setters.
}
```

Notice that `@PrimaryKeyColumn` distinguishes `PARTITIONED` and `CLUSTERED`, and `ordinal` reflects the order of each key component. The Java type of each field must be compatible with the CQL schema. Changing the schema without updating the corresponding entity, repository, and queries can produce errors at startup, during value binding, or at execution time.

### 4.3. Repository Queries Using Bind Parameters

```java
public interface OrderByCustomerRepository
        extends CassandraRepository<OrderByCustomer, OrderKey> {

    @Query("SELECT * FROM orders_by_customer " +
           "WHERE customer_id = ?0 AND placed_at >= ?1 AND placed_at < ?2")
    List<OrderByCustomer> findInRange(
        UUID customerId, Instant fromInclusive, Instant toExclusive
    );
}
```

This example assumes the application is configured with the `shop` keyspace. Spring Data Cassandra binds parameters and converts compatible types; the existence of a Java method does not mean Cassandra will accept a `WHERE` clause with invalid keys. For queries derived from repository method names, still verify the actual generated CQL and schema rather than inferring behavior solely from the method name.

When composing business criteria dynamically, `CassandraTemplate` also provides the `Query`/`Criteria` API:

```java
Query query = Query.query(Criteria.where("customer_id").is(customerId))
    .and(Criteria.where("placed_at").gte(fromInclusive))
    .and(Criteria.where("placed_at").lt(toExclusive));

List<OrderByCustomer> rows = cassandraTemplate.select(
    query, OrderByCustomer.class
);
```

The query builder API helps avoid manual CQL string concatenation and handles column mapping; it **does not automatically fix** conditions that violate Cassandra's key design. For user-supplied input, always validate types, nulls, and time ranges (`fromInclusive < toExclusive`) before building the query.

### 4.4. Actual Schema Differs from Application Expectations

Easily overlooked cases:

- The entity declares `@Column("order_status")` while the table only has `status`.
- One environment uses `customer_id uuid`, while another environment previously created the column as `text`.
- Keyspace configuration points to the wrong environment or the table has not been deployed yet.
- Clustering key order in migrations differs from `@PrimaryKeyColumn` definitions.
- Collection, UDT, or `frozen` fields lack corresponding mapping/codec configuration.

Inspect the actual active schema with `cqlsh`:

```sql
DESCRIBE TABLE shop.orders_by_customer;
```

Compare the output against migrations and entities, then fix the **exact source of discrepancy**. Do not alter a key column's type on a system with existing data without planning migration and query compatibility.

## 5. Reading Errors at the Right Layer

A failing query can pass through multiple layers of the system:

```mermaid
flowchart TD
    A[API / Service] --> B[Spring Data Repository / CassandraTemplate]
    B --> C[Mapping and Java type conversion]
    C --> D[DataStax Java Driver]
    D --> E[Cassandra: CQL and schema validation]
    E --> F{Valid query?}
    F -->|Yes| G[Execute and return results]
    F -->|No| H[Error from Cassandra]
    C --> I[Application-side mapping or codec error]
    H --> J[Driver exception / Spring exception translation]
    I --> K[Root cause analysis]
    J --> K
```

| Symptom / Typical Exception | Clue to Inspect | Handling Direction |
| --- | --- | --- |
| Driver reports `InvalidQueryException`, or message states filtering is required | `WHERE` conditions, partition/clustering keys, indexes | Rewrite the query or redesign the table for the access pattern. |
| CQL syntax error (`SyntaxError` on the driver side) | Statement, column names, punctuation, keywords | Fix the syntax and verify with equivalent CQL. |
| `CodecNotFoundException` or conversion error | Bound Java types and CQL types/codecs | Use compatible types; add converters/codecs only when truly needed. |
| Mapping error or missing property | `@Table`, `@Column`, `@PrimaryKey`, field names | Synchronize entity with schema and repository. |
| `unconfigured table` or column not found | Deployed keyspace/table/schema | Check connection configuration and migrations in the right environment. |
| Timeout or unavailable | Load, connectivity, consistency, cluster health | Investigate operations separately; do not conclude the CQL is wrong. |

The outer wrapper exception name may vary by **Spring Data Cassandra version, driver version, and API invoked**. Going through Spring Data, errors are typically wrapped/translated into `DataAccessException` subclasses; using the driver directly may surface raw driver exceptions. Therefore, read the **`cause` chain**, server message, and query context—not just the outermost exception class name.

Example handling at the service boundary:

```java
try {
    return repository.findInRange(customerId, fromInclusive, toExclusive);
} catch (DataAccessException ex) {
    Throwable rootCause = ex.getMostSpecificCause();
    log.error("Cassandra query failed; operation=findInRange, cause={}",
              rootCause.toString(), ex);
    throw ex;
}
```

This snippet only covers errors translated by Spring Data into `DataAccessException`; check direct driver call paths as well if the application uses both APIs. Do not log sensitive data values, tokens, or full payloads. At the HTTP layer, **malformed API input** can return `400`, whereas **invalid CQL/schema caused by programming errors** is a server-side bug to fix and should not routinely be blamed on user input.

## 6. Practical Debugging Procedure

When a repository method or `CassandraTemplate` query fails, follow these steps in order:

1. **Capture the executed query:** record the CQL (without exposing sensitive bound values), operation type, keyspace, table name, parameter Java types, and message/root cause. Distinguish errors during binding, sending, and server execution.
2. **Compare against actual schema:** run `DESCRIBE TABLE`, verify columns, data types, partition key, clustering key order, and indexes in the failing environment.
3. **Check the access path:** does `WHERE` supply a valid partition key? Is a clustering column skipped, a range out of order, or `ORDER BY` used on a regular column?
4. **Check types and values:** do `UUID`/`Instant`/`BigDecimal` match `uuid`/`timestamp`/`decimal`? Are there nulls, collection/UDT types, or mismatched converters?
5. **Choose a query-pattern-aligned fix:** add valid key predicates; or create a query table/index after evaluating the workload. Avoid patching with `ALLOW FILTERING` without bounds and benchmarks.
6. **Verify again:** run equivalent CQL with safe test values, then test the repository/template against a schema close to production. Measure latency, number of partitions read, page size, and impact at higher data volumes.

A quick decision table:

| Requirement | Why It Fails on `orders_by_customer` | Design / Query Approach to Consider |
| --- | --- | --- |
| List of a customer's orders in a date range | Valid if `customer_id` and appropriate `placed_at` predicates are provided | Keep current table; use bind parameters and paging. |
| Look up a single order by `order_id` only | `order_id` is not the partition key and follows `placed_at` | `orders_by_id` table or a dedicated lookup path. |
| Aggregate all orders in `PAID` status | `status` is a regular column; may require scanning many partitions | Aggregation/lookup table by tenant, status, and time; evaluate indexes where appropriate. |
| Sort orders across all customers by `total_amount` | No matching clustering order, cross-partition scope | Reporting-oriented data model/pre-aggregation or a separate analytics engine. |

## 7. Paging, Performance, and Consistency After the Fix

Making a query **run** is only the first step. For large lists, continue checking:

- **Paging:** Cassandra uses paging state and fetch size; do not assume relational-style `OFFSET` pagination is supported. Keep query conditions and ordering identical across page requests.
- **Partition size:** a partition with too many rows can still cause slow queries even with the right partition key. Consider time bucketing and bounding partition size.
- **Index selectivity:** evaluate how many partitions/rows must be read at realistic scale. An index can make a query valid yet still yield unacceptable latency.
- **Consistency:** consistency level choices affect latency/availability and read/write consistency guarantees. Changing consistency does not fix `WHERE` structure or data type errors.
- **Multi-table updates:** if maintaining separate tables per lookup path, design the write flow, idempotency, and handling for cross-table divergence. Cassandra does not automatically provide joins across tables to serve such queries.

## 8. Practice Scenario

An API receives `GET /orders?customerId=...&status=PAID&from=...&to=...` and a developer adds `AND status = ?` to the query on `orders_by_customer`. The API starts throwing filtering-required errors in production.

**Analysis:** `customer_id` together with the `placed_at` range targets the right partition and clustering key slice, but `status` remains a regular column. Adding it to `WHERE` does not guarantee the server can filter efficiently under the current table structure.

**Handling options:** If each customer has only a few orders in the date range, you can query by `customer_id` + `placed_at`, then filter `status` in the application with measured and controlled data bounds. If data volume is large or status filtering is frequent, design an access table such as `orders_by_customer_status_day`, balancing partitioning, read count, and write amplification to maintain copies. An index should only be chosen after verifying version support and testing under realistic load.

**Verification criteria:** The API returns the expected orders; no CQL/mapping errors occur; performance stays stable as data grows; pagination does not drop or duplicate records due to how filtering and paging interact; verify status updates do not cause the two lookup paths to return inconsistent data beyond what the application tolerates.

## Takeaways

Invalid Cassandra query errors usually expose a mismatch among **access pattern, table design, and data types**. In Spring Data Cassandra, start from the actual CQL, actual schema, and root cause; then fix key predicates, mappings, or the table model. `Repository`, `CassandraTemplate`, and indexes help implement access paths, but they do not override Cassandra's partitioning, ordering, and distributed rules.
