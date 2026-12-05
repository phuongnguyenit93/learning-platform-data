# FluentCassandraOperations and Choosing Operations by Entity Type

## Learning Objectives

When working with **Spring Data Cassandra**, developers often start with `CassandraRepository` or direct `CassandraTemplate` methods such as `select`, `insert`, `update`, and `delete`. In addition, Spring Data provides a **fluent operations** style: starting from the **entity type**, then adding conditions, payloads, or options for the operation.

This lesson belongs to the **CassandraTemplate** chapter of the `SPRING_DATA_CASSANDRA` module. The focus is not merely method chaining syntax, but answering a key question: **when an application has multiple entities and multiple query-driven tables, which type should a fluent operation start with, and what are the consequences of that choice?**

After this lesson, you will be able to:

- Explain the role of `FluentCassandraOperations` and its relationship with `CassandraTemplate`.
- Understand how `query(Entity.class)`, `insert(Entity.class)`, `update(Entity.class)`, or `delete(Entity.class)` establishes the **mapping context** for an operation.
- Distinguish **domain/entity type**, **result or projection type**, **CQL table**, and **parameter value type**.
- Write fluent queries with explicit partition key conditions; recognize when different entity types must map to different tables.
- Evaluate inserts, updates, deletes, paging, consistency, and mapping when using the fluent API instead of repositories.
- Avoid picking the wrong entity, missing keys, confusing partial updates with full-entity saves, or expecting the fluent API to support relational queries.

## 1. What Is FluentCassandraOperations?

`FluentCassandraOperations` is a **Spring Data Cassandra** API interface describing how to build a data access operation step by step. Usage typically begins with an operation and a Java type:

```text
FluentCassandraOperations
    .query(Entity.class)
       -> declare conditions -> execute read

    .insert(Entity.class)
       -> supply entity -> execute write

    .update(Entity.class)
       -> select data / conditions -> execute update

    .delete(Entity.class)
       -> declare conditions -> execute delete
```

**`CassandraTemplate`** provides data operations in Spring Data Cassandra applications and, in versions supporting the fluent API, can be used via the `FluentCassandraOperations` interface. In practice, fluent APIs work alongside Spring Data's mapping metadata, conversions, and CQL execution engine.

Unlike concatenating CQL strings manually, the fluent API clarifies **the target type being accessed** and the query-building steps. However, it **does not change Apache Cassandra's constraints**: `WHERE` must still align with partition keys and clustering columns, there are no automatic `JOIN`s, and unpartitioned queries are never distributed for free.

### Comparing the Styles

| Access Style | Example Intent | Characteristics |
| --- | --- | --- |
| **Repository** | `repository.findById(id)` | Minimal boilerplate; suited for common access paths encapsulated in an interface. |
| **Direct CassandraTemplate** | `template.select(query, Entity.class)` | Expresses operation and query in one explicit call. |
| **FluentCassandraOperations** | `template.query(Entity.class).matching(query).all()` | Reads like a chain of steps; starts with the entity type and refines before execution. |
| **Direct Java Driver / CQL** | `session.execute(boundStatement)` | Finer control over CQL/driver, at the cost of managing statements and mapping manually outside Spring Data. |

No option is **always faster** than the others. Performance depends primarily on the actual CQL, table, partition key, row count, payload size, consistency level, driver settings, and workload.

## 2. Why Must You Choose the Entity Type at the Start of an Operation?

In a Cassandra application, a single business concept may appear in **multiple CQL tables**, each serving a different read pattern:

- `orders_by_id` to look up an order by `order_id`.
- `orders_by_customer_month` to list orders by `customer_id` and month.
- `order_lines_by_order` to fetch line items by `order_id`.

Even though all relate to "orders," the three tables have **different partition keys, clustering columns, and row structures**. Never create a single entity and expect Spring Data Cassandra to `JOIN` across them automatically.

When calling:

```java
template.query(OrderByCustomerMonth.class)
```

you are telling Spring Data: **use the mapping metadata of `OrderByCustomerMonth` as the context for this query**. That includes:

1. The table name from `@Table` or naming conventions.
2. Which columns map to Java properties.
3. How the primary key is mapped.
4. Which converters/custom conversions apply when materializing results.

Picking a different class can cause the query to target **a different table, different columns, and a different result type**. That is why choosing the entity type is not a decorative parameter.

### Distinguishing Four Kinds of "Type"

| Kind | Example | Responsibility |
| --- | --- | --- |
| **Entity/domain type** | `OrderByCustomerMonth.class` | Identifies table metadata and mapping for the manipulated object. |
| **ID type** | `OrderSummaryKey` | Represents the entity's primary key, commonly used with repositories. |
| **Result/projection type** | `OrderCard` | Shape the application wants to receive for display; may include only a few columns. |
| **Parameter value type** | `UUID`, `LocalDate`, `String` | Java types bound into CQL conditions. |

**Choosing a display type is not the same as choosing a table.** A DTO lacking table mapping cannot substitute for the entity at the start of a fluent query. If your API version supports result projection/mapping, that is a separate step and must be verified against the exact API in use.

## 3. Running Example: Customer Orders by Month

Suppose a tenant has many customers, and each customer has many orders. The API must show **the 20 most recent orders for a customer in a given month**, then inspect details of a specific order.

To illustrate entity selection, use two independent tables:

```sql
CREATE TABLE orders_by_id (
    tenant_id uuid,
    order_id uuid,
    customer_id uuid,
    placed_at timestamp,
    order_status text,
    total_cents bigint,
    PRIMARY KEY ((tenant_id, order_id))
);

CREATE TABLE orders_by_customer_month (
    tenant_id uuid,
    customer_id uuid,
    order_month text,
    placed_at timestamp,
    order_id uuid,
    order_status text,
    total_cents bigint,
    PRIMARY KEY ((tenant_id, customer_id, order_month), placed_at, order_id)
) WITH CLUSTERING ORDER BY (placed_at DESC, order_id ASC);
```

These key choices are **an illustrative design**:

- `orders_by_id` serves lookups by tenant and order ID, each pair identifying one partition.
- `orders_by_customer_month` groups lists by `(tenant_id, customer_id, order_month)` and orders rows by `placed_at DESC` within the partition.
- `order_id` is the second clustering column in the list table to distinguish orders with identical timestamps.
- Duplicating fields such as `order_status` and `total_cents` is **query-driven denormalization**; the application must synchronize data across both tables.

### Two Query Patterns with Different Access Paths

Fetch order details:

```sql
SELECT *
FROM orders_by_id
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND order_id = 22222222-2222-4222-8222-222222222222;
```

Fetch monthly list:

```sql
SELECT placed_at, order_id, order_status, total_cents
FROM orders_by_customer_month
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND customer_id = 33333333-3333-4333-8333-333333333333
  AND order_month = '2026-11'
LIMIT 20;
```

Because the two requests know different keys, **do not reuse a single entity type for both just because both represent orders**. Map each table to its own entity, then pick the matching entity when calling fluent operations.

## 4. Mapping Entities per Table

### 4.1. Entity for Lookup by ID

`orders_by_id` has a composite partition key consisting of `tenant_id` and `order_id`. Spring Data can model this with a key class:

```java
import java.io.Serializable;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class OrderByIdKey implements Serializable {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "order_id", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private UUID orderId;

    // Constructor, getters/setters, equals/hashCode.
}
```

Entity:

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderById {

    @PrimaryKey
    private OrderByIdKey key;

    @Column("customer_id")
    private UUID customerId;

    @Column("placed_at")
    private Instant placedAt;

    @Column("order_status")
    private String status;

    @Column("total_cents")
    private Long totalCents;

    // Constructor, getters/setters.
}
```

### 4.2. Entity for Customer/Month Listing

The list table has **three partition key components** and **two clustering columns**:

```java
import java.io.Serializable;
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class OrderByCustomerMonthKey implements Serializable {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "customer_id", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private UUID customerId;

    @PrimaryKeyColumn(name = "order_month", ordinal = 2,
            type = PrimaryKeyType.PARTITIONED)
    private String orderMonth;

    @PrimaryKeyColumn(name = "placed_at", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.DESCENDING)
    private Instant placedAt;

    @PrimaryKeyColumn(name = "order_id", ordinal = 4,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.ASCENDING)
    private UUID orderId;

    // Constructor, getters/setters, equals/hashCode.
}
```

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_customer_month")
public class OrderByCustomerMonth {

    @PrimaryKey
    private OrderByCustomerMonthKey key;

    @Column("order_status")
    private String status;

    @Column("total_cents")
    private Long totalCents;

    // Constructor, getters/setters.
}
```

These are **learning-oriented mapping skeletons**; add constructors and accessors needed to compile/instantiate entities in a real project. Table names and primary keys must match the live CQL schema.

Crucially, `OrderById` and `OrderByCustomerMonth` differ in more than class names: they have **different identities and data access paths**.

## 5. Fluent Query: Pick the Entity First, Add Conditions Second

In APIs supporting fluent queries, a common pattern is:

```java
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.core.FluentCassandraOperations;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

public final class OrderListReader {

    private final FluentCassandraOperations fluent;

    public OrderListReader(FluentCassandraOperations fluent) {
        this.fluent = fluent;
    }

    public List<OrderByCustomerMonth> latestInMonth(
            UUID tenantId, UUID customerId, String orderMonth) {

        Query query = Query.query(
                Criteria.where("tenant_id").is(tenantId))
            .and(Criteria.where("customer_id").is(customerId))
            .and(Criteria.where("order_month").is(orderMonth))
            .limit(20);

        return fluent.query(OrderByCustomerMonth.class)
                .matching(query)
                .all();
    }
}
```

**Execution path of the query**:

1. `OrderByCustomerMonth.class` identifies the queried entity/table.
2. `Query` holds the criteria locating the `(tenant_id, customer_id, order_month)` partition.
3. `limit(20)` caps the requested row count.
4. `matching(query)` supplies the conditions to the fluent chain.
5. `all()` is the terminal operation, executing the query and returning the entity list.

Note: the classes and method signatures in this example illustrate **a common API style**; when implementing, verify your specific Spring Data Cassandra module and version to adjust imports, return types, and query options. Do not assume every version exposes identical overloads.

### Why Does This Query Fit Cassandra?

Before reading the Java code, check the alignment:

```text
Partition key in schema:
  (tenant_id, customer_id, order_month)

API conditions:
  tenant_id      = ?
  customer_id    = ?
  order_month    = ?

=> Complete partition key provided.
=> Returns rows within one partition in clustering order.
=> LIMIT 20 caps the desired result set.
```

The fluent API does not fill in missing keys automatically. If `order_month` is omitted, the application cannot assume the query will read across all months or stitch results chronologically. To display cross-month history, query multiple buckets or design another query-specific table.

### Equivalent Direct Query via CassandraTemplate

Keeping the `Query` from above, you can call the template method that accepts the query and entity class directly:

```java
List<OrderByCustomerMonth> rows =
        cassandraTemplate.select(query, OrderByCustomerMonth.class);
```

From a Cassandra access perspective, choosing fluent versus direct methods only changes **the Java expression style**. The critical questions remain: **right table? complete partition key? appropriate limits and load?**

## 6. What Goes Wrong When You Pick the Wrong Entity Type?

Suppose a developer writes:

```java
// Wrong intent: we need the customer/month order list.
fluent.query(OrderById.class).matching(monthQuery).all();
```

In this example, `OrderById.class` maps to `orders_by_id` with partition key `(tenant_id, order_id)`. Meanwhile, `monthQuery` contains `customer_id` and `order_month` meant for `orders_by_customer_month`.

Consequences can include:

- Generated CQL targets a table lacking columns used in the predicates, causing an "unknown column" error.
- Conditions fail to specify the chosen table's partition key, making the CQL invalid for that model.
- Even if column names happen to overlap, the query does not express the intended business flow.
- Materializing into the wrong entity type can cause mapping errors or partially populated objects.

**Replacing `OrderByCustomerMonth.class` with `OrderById.class` is not a way to project results into a DTO.** It switches the target table context entirely.

### Rule for Choosing the Entity per Request

| Request | Keys Known by Request | Entity to Use | CQL Table |
| --- | --- | --- | --- |
| View order by ID | `tenant_id` + `order_id` | `OrderById` | `orders_by_id` |
| Customer's 20 orders in a month | `tenant_id` + `customer_id` + `order_month` | `OrderByCustomerMonth` | `orders_by_customer_month` |
| All line items of an order | `tenant_id` + `order_id` | Separate entity for line items | `order_lines_by_order` if designed |
| Find orders by status across tenant | `tenant_id` + `status` | Needs a dedicated view/table or different design | Cannot be inferred from the two existing tables |

Class selection starts from **the query pattern and schema**, not just the domain name.

## 7. Entity Type and Result Type Are Not the Same

An order list UI often only needs `order_id`, `placed_at`, `order_status`, and `total_cents`. It does not need full entity metadata or line items.

A DTO can be defined as:

```java
import java.time.Instant;
import java.util.UUID;

public record OrderCard(
        UUID orderId,
        Instant placedAt,
        String status,
        Long totalCents) {
}
```

Distinguish clearly:

- **Source entity** tells the query which table to target.
- **Projection/result type** dictates what shape the application receives data in, if supported by your API version.
- **`SELECT` column list** governs how much data is requested from Cassandra and can reduce payload size.

Some Spring Data versions offer fluent options to shape the result type or projected fields, such as `as(...)` or corresponding projections. **Do not assume `query(OrderCard.class)` queries `orders_by_customer_month`**, because `OrderCard` here is not declared as a persistent entity with CQL mapping.

If your version lacks the desired projection support, you can:

1. Query the table's entity and map to a DTO in the service.
2. Run a CQL query selecting the exact columns and map results via the appropriate API.
3. Define a dedicated entity matching the table layout when it is a primary read path.

**Read cost:** converting an entity into a DTO *after loading every column* does not save network bandwidth. When optimization is needed, select only the required columns in CQL or configure query-level projection.

## 8. Fluent Insert: Choosing the Target Entity Type to Write

On the write side, the fluent concept is similar:

```text
insert(OrderByCustomerMonth.class)
    -> using(orderSummary)
    -> execute
```

Depending on the version, terminal step names and overloads vary. Illustrative call pattern:

```java
// Illustrative fluent insert pattern; verify your actual version's API.
fluent.insert(OrderByCustomerMonth.class)
        .using(orderSummary)
        .execute();
```

Here `orderSummary` is an `OrderByCustomerMonth` instance holding **all primary key values**, including `tenant_id`, `customer_id`, `order_month`, `placed_at`, and `order_id`.

At the CQL level, a list-table insert looks like:

```sql
INSERT INTO orders_by_customer_month (
    tenant_id, customer_id, order_month,
    placed_at, order_id, order_status, total_cents
) VALUES (
    11111111-1111-4111-8111-111111111111,
    33333333-3333-4333-8333-333333333333,
    '2026-11',
    '2026-11-25T10:00:00Z',
    22222222-2222-4222-8222-222222222222,
    'CREATED',
    149900
);
```

Remember:

- Choosing `OrderByCustomerMonth.class` targets the **list** table.
- Writing to the list table **does not automatically create** a row in `orders_by_id`.
- You need an application write flow to keep both views consistent according to product goals.
- CQL `INSERT` has upsert semantics by primary key; do not assume calling insert rejects an existing key.
- TTL or timestamp options, when needed, must match your API/driver version capabilities and account for their impact on stored data.

### Do Not Pass the Wrong Class When Writing the Same Order to Two Tables

Order creation may require:

```text
Create order
    |
    +--> OrderById            -> orders_by_id
    |
    +--> OrderByCustomerMonth -> orders_by_customer_month
```

The two entities have **different types and different primary keys**, even though they share `order_id`. Some fields overlap, yet you should not expect passing an `OrderById` instance to `insert(OrderByCustomerMonth.class)` to reshape the entity automatically.

The service should build each entity from a shared domain model using consistent rules for month bucketing, creation timestamp, and status. Retries must use **stable identifiers** and a mechanism to detect/recover partial writes between the two tables.

## 9. Fluent Update: Whole Entity or Targeted Columns?

When transitioning status from `CREATED` to `SHIPPED`, only specific columns need to change. Distinguish:

- **Saving an entity** via repository/template: the framework may generate a write statement based on entity state and mapping settings.
- **Updating specific columns via query + update definition**: specifies only the modified fields and the key locating the row.

Conceptual fluent update flow:

```text
update(OrderByCustomerMonth.class)
    -> matching(query with required keys)
    -> apply(order_status change)
    -> execute
```

A pattern found in compatible fluent APIs:

```java
// Illustrates conditional update concept; check version signatures.
fluent.update(OrderByCustomerMonth.class)
        .matching(fullPrimaryKeyQuery)
        .apply(Update.update("order_status", "SHIPPED"))
        .all();
```

Corresponding CQL example:

```sql
UPDATE orders_by_customer_month
SET order_status = 'SHIPPED'
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND customer_id = 33333333-3333-4333-8333-333333333333
  AND order_month = '2026-11'
  AND placed_at = '2026-11-25T10:00:00Z'
  AND order_id = 22222222-2222-4222-8222-222222222222;
```

To update **exactly one row** in this table, we specified:

1. The full partition key: `tenant_id`, `customer_id`, `order_month`.
2. The full clustering key: `placed_at`, `order_id`.
3. The regular column to modify: `order_status`.

Never put primary key columns in `SET` to "change a row's key." In Cassandra, changing a partition key or clustering key requires **inserting under the new key and deleting under the old key**.

### Why Can Entity-Based Updates Be Dangerous When a DTO Omits Fields?

If an API sends only `orderId` and a new status, and you construct an entity with other regular columns left as `null` and call `save()`, writing `null` columns may conflict with the intent of "change only the status." In Cassandra, writing `null` to a regular column can act as a deletion/tombstone depending on the operation.

Therefore, when the application only intends to edit one column:

- Use a targeted update statement or an explicit update API with conditions.
- Supply the complete key so you do not accidentally create or delete the wrong data scope.
- Verify `null`, unset, and TTL behaviors in your specific version.
- Do not equate "having an entity class" with "rewriting every entity field every time."

## 10. Fluent Delete: Which Key Identifies the Deleted Record?

With fluent delete, the idea is similar:

```text
delete(OrderByCustomerMonth.class)
    -> matching(fullPrimaryKeyQuery)
    -> execute delete
```

Illustrative snippet:

```java
// Illustrates fluent delete; exact API may vary by version.
fluent.delete(OrderByCustomerMonth.class)
        .matching(fullPrimaryKeyQuery)
        .all();
```

Corresponding CQL to delete a single list row:

```sql
DELETE FROM orders_by_customer_month
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND customer_id = 33333333-3333-4333-8333-333333333333
  AND order_month = '2026-11'
  AND placed_at = '2026-11-25T10:00:00Z'
  AND order_id = 22222222-2222-4222-8222-222222222222;
```

If a CQL delete specifies **only the partition key**, its blast radius can be the **entire partition**, not a single row. Verify this carefully when writing a fluent delete with `Query`.

### No Cross-Table Cascades

Deleting from `orders_by_customer_month` does not automatically delete from `orders_by_id`, and vice versa. When business logic cancels or deletes an order:

1. Identify all views that must be updated or deleted.
2. Determine the complete key for each table.
3. Coordinate mutations and handle partial failures.
4. Consider **soft deletes** or business status flags before physical deletion.

Cassandra writes deletion markers (*tombstones*) to coordinate distributed deletes. Heavy deletes on large partitions impact read queries and compaction. The fluent API **does not turn DELETE into a free cleanup operation**.

## 11. Cases Where the Fluent API Should Not Mask CQL Realities

The fluent API offers readable syntax, yet it does not make the following operations valid or efficient:

```sql
-- orders_by_customer_month routes by
-- (tenant_id, customer_id, order_month).

-- Do not assume this is a valid query just because order_id has a value:
-- SELECT * FROM orders_by_customer_month WHERE order_id = ...;

-- Do not delete by an arbitrary regular column:
-- DELETE FROM orders_by_customer_month WHERE order_status = 'CANCELLED';

-- Do not expect global sorting across all months
-- via an ORDER BY across the entire table.
```

**Java `Criteria` is not a SQL query planner.** A syntactically valid Java condition can still emit CQL rejected by Cassandra due to a missing partition key, out-of-order clustering conditions, or invalid range predicates.

When building queries:

| Question | How to Self-Check |
| --- | --- |
| Did you choose the right `Entity.class`? | Cross-check `@Table` with the schema and request. |
| Do the conditions cover the **complete partition key**? | Inspect `PRIMARY KEY ((...))` on the CQL table. |
| Are clustering columns needed to pinpoint one row? | Especially critical for updates and deletes. |
| Are you trying to filter by a regular column? | Consider a query-specific table/view or appropriate indexing. |
| Could the result set be very large? | Design limits, page size, paging state, and response APIs. |
| Is data needed from two tables? | Coordinate in the service; do not expect the fluent API to JOIN. |

## 12. Paging and LIMIT in Fluent Queries

Fetching 20 orders in one partition is simple. When the UI scrolls across many pages of history, the application must distinguish:

- **CQL `LIMIT`:** caps total rows returned by a single query within its conditions.
- **Driver page size:** controls how the driver fetches result chunks from Cassandra.
- **Paging state / cursor:** token used to resume reading pages in the same query.
- **OFFSET:** a common SQL concept, not Cassandra's solution for jumping to page 1,000.

Depending on version, the fluent API may accept paging options via `Query` or execution configuration. Still, **paging capability does not stem from starting with `query(Entity.class)`**.

If orders are bucketed by `order_month`, a November paging state **does not automatically continue** into October. To display cross-month history, the service must know which bucket to query next, maintain ordering, and manage cursors accordingly.

### API Design Tip for List Screens

Instead of exposing `page=1000&size=20` like a traditional SQL API, design around cursors and keys:

```text
GET /tenants/{tenantId}/customers/{customerId}/orders
    ?month=2026-11
    &pageSize=20
    &cursor=<opaque-token>
```

The cursor should be an opaque token to clients, built and validated by the server against allowed structures. Never let clients tamper with paging state or inject arbitrary strings into CQL. When data changes between pages, define how duplicates or shifts are handled for UX; paging does not create an immutable snapshot.

## 13. Consistency Level, Timeouts, and Prepared Queries

In Cassandra, a request's consistency level determines how many replicas must respond given replication and topology. For example, `LOCAL_QUORUM` has different semantics than `ONE`, trading off latency versus availability.

Key rules for fluent operations:

1. **Never infer consistency from method names.** `query(...).all()` or `delete(...).all()` says nothing about the active consistency level.
2. Inspect driver/session configuration and query/statement options supported by your Spring Data version.
3. Set sensible timeouts; distinguish query timeouts, driver timeouts, and HTTP request timeouts.
4. For hot paths, verify how prepared statements and parameter binding are used.
5. When designing retries, separate safely repeatable idempotent writes from counters, conditional updates, or side-effecting workflows.

For example, when both `orders_by_id` and `orders_by_customer_month` are updated for an order, **raising the consistency level does not turn two writes into an isolated cross-partition ACID transaction**. The write path still needs idempotency, mid-flight error handling, and reconciliation.

### When Do You Need Direct CqlSession?

If you need a CQL/driver capability not clearly exposed by your version's fluent API, consider:

- Using a `CassandraTemplate` overload that supports the option.
- Using prepared CQL with `CqlSession` for specialized queries.
- Keeping raw CQL inside small, tested adapters with proper parameter binding instead of scattering raw CQL across services.

Dropping to a lower layer does not remove partition key design requirements; it simply gives you explicit control over the execution path.

## 14. Fluent API and Custom Conversions

Suppose an entity holds a `Price` value object while CQL `total_cents` is stored as `bigint`. When using custom conversions, mapping metadata and converters must match actual column types.

```text
OrderByCustomerMonth (Java entity)
        |
        v
CassandraMappingContext
        |  resolves @Table, @PrimaryKey, @Column
        v
MappingCassandraConverter (+ CassandraCustomConversions)
        |  converts Java value object to bindable type
        v
CassandraTemplate / FluentCassandraOperations
        |
        v
CqlSession -> Cassandra
```

Picking `OrderByCustomerMonth.class` ensures the right **metadata context**, yet does not automatically guarantee:

- A converter for `Price` is registered.
- Values do not lose scale or overflow when converted to `long`.
- Key fields always hold stable values.
- Legacy data remains compatible with a new converter.

When using a DTO as the result type, verify the actual projection/mapping mechanism can instantiate the DTO from fetched columns. Some properties may be null because historical rows lack columns; do not mask missing data with defaults when business rules distinguish absence.

## 15. Diagnosing Entity Selection and Operation Errors

| Symptom | Common Cause | How to Verify |
| --- | --- | --- |
| Query reports table not found | Picked an entity with a different `@Table` or wrong keyspace | Inspect mapping and actual schema |
| CQL reports unknown column | Conditions written for another table or wrong column mapping | Compare generated query against CQL schema |
| Query missing partition key | API knows only partial keys or selected the wrong table | Read the full `PRIMARY KEY` of the table |
| Returned entity missing fields | Selected only a subset of columns while materializing full entity | Check projection and required fields |
| `insert` wrote to unexpected table | Used a class with different mapping or unintended table context | Verify `@Table` and passed entity |
| `update`/`delete` affected many rows | Query specified partition without identifying the target row | Verify clustering keys and CQL scope |
| Type conversion error or unexpected `null` | Missing converter or Java/CQL type mismatch | Inspect `CassandraCustomConversions` and round-trip tests |
| Paginated results missing or duplicated | Cursor mismatched query/bucket or data mutated between pages | Inspect paging state, sort order, and data source |
| Slow query despite short fluent chain | Large/hot partition, tombstones, heavy payload, fan-out | Measure p95/p99 latency, rows scanned, and load skew |

### Systematic Debugging Steps

1. **Write the expected CQL first:** which table, which columns, does `WHERE` cover the full partition key?
2. **Inspect the entity:** are `@Table`, primary key, and read/write columns accurate?
3. **Inspect the fluent chain:** which class starts the chain? What are the predicates and bound values?
4. **Inspect mapping/conversions:** are Java properties read and written with matching types?
5. **Inspect execution path:** which keyspace, timeout, consistency, and page size are active?
6. **Inspect workload:** is the partition oversized, heavily contended concurrently, or full of tombstones?

Never fix a missing-partition-key CQL error by randomly swapping `Entity.class` or adding `ALLOW FILTERING`. Return to query-driven table design.

## 16. Testing Entity-Typed Operations

When two entities serve two tables for one business domain, tests should validate **access paths and actual results**, not merely valid Java syntax.

### Minimum Test Cases

| Test Case | What to Verify |
| --- | --- |
| Fluent query with `OrderByCustomerMonth.class` | Returns rows for the right tenant/customer/month in expected order |
| Same conditions using `OrderById.class` | Not mistaken for a list query; error clearly reflects the mismatch |
| Insert summary | Writes to `orders_by_customer_month` with complete keys and values |
| Insert detail | Writes to `orders_by_id` independently of whether summary exists |
| Update status of a list row | Updates only the row matching the full primary key without altering keys |
| Delete one summary row | Does not delete the entire customer/month partition |
| Read projection/DTO | Display fields map accurately without loading excess columns if optimized |
| Pagination | Cursor resumes matching conditions, page size, and ordering |
| Custom type conversion | Round-trip read/write preserves values and handles nulls properly |
| Partial failure across two tables | Retry/reconciliation mechanisms preserve business experience |

### Unit Tests or Integration Tests?

Unit tests can verify `Query` construction and entity selection in services. However, you need **integration tests against real Cassandra or an equivalent test environment** to verify:

- Whether Spring Data generates valid CQL.
- Whether class and key mappings match the actual schema.
- Whether converters run properly on reads and writes.
- Whether update/delete operations target the intended scope.
- How pagination behaves with realistic data volumes.

Sample data with just a few rows in one partition cannot substitute for load testing across many customers, multiple months, or hot partitions.

## 17. API Selection Guide in Real Applications

When designing a Spring Data Cassandra access layer, use this decision table:

| Need | Approach | Reason |
| --- | --- | --- |
| Single-table CRUD with stable primary key | Repository | Concise, clear domain-specific interface |
| Flexible queries cleanly targeting one entity/table | FluentCassandraOperations | Readable class selection, matching, and execution chain |
| Similar operations preferring a concise single call | Direct CassandraTemplate | Straightforward when `Query` and entity class are ready |
| Specialized CQL/driver options | CassandraTemplate overloads or CqlSession | Finer control when needed and supported by version |
| Writing multiple tables for one business flow | Service coordinating repositories/templates | Each table has its own key; needs idempotency and partial-failure handling |
| Listing by keys unsupported by current table | Design a new query-driven table | Not solvable by picking fluent vs. repository |

**Short rule:** before picking a method, pick the **query pattern**; before picking an entity type, pick the **CQL table** serving that query pattern; only then choose fluent, direct template, or repository.

## 18. Practice Exercises

**Exercise 1 — Choosing the right entity.** An app has `OrderById` mapped to `orders_by_id` and `OrderByCustomerMonth` mapped to `orders_by_customer_month`. The API has `tenantId`, `customerId`, and `orderMonth` and needs the 20 newest orders. Which class should start the fluent query?

**Hint:** `OrderByCustomerMonth.class`, because that table's partition key matches the three values known by the API. Do not choose `OrderById.class` just because both represent orders.

**Exercise 2 — Querying with the wrong key.** A developer uses `fluent.query(OrderByCustomerMonth.class)` filtering only on `order_id`. Why can't this query be efficient?

**Hint:** `order_id` is a clustering column, not the full partition key; Cassandra needs `tenant_id`, `customer_id`, and `order_month` to locate the partition.

**Exercise 3 — DTO vs. entity.** The UI wants `OrderCard` returned, while the table is mapped by `OrderByCustomerMonth`. Should you start with `query(OrderCard.class)`?

**Hint:** No, if `OrderCard` is only a DTO. Keep selecting the source entity matching the table, then use result projection/mapping supported by your version.

**Exercise 4 — Updating status.** Why is a query knowing only `tenant_id`, `customer_id`, and `order_month` insufficient to "update a single order" in the list table?

**Hint:** Those three values identify only the partition, which can hold many orders distinguished by `placed_at` and `order_id`. You need the full key of the target row and an update conforming to CQL rules.

**Exercise 5 — Writing two views.** A fluent insert into `OrderById` succeeded. Can you assume the customer order list will automatically show that order?

**Hint:** No. The list table is a separate view that must be written and kept in sync by the business write path.

**Exercise 6 — Paging.** A user views November orders and scrolls down to October. Does the November query's paging state automatically continue into October?

**Hint:** No. Monthly buckets are separate partitions; the application must coordinate separate queries and manage cursors accordingly.

**Exercise 7 — Performance.** Does replacing `repository.findBy...` with `fluent.query(...).matching(...).all()` automatically fix a hot partition?

**Hint:** No. Both hit the same CQL table with the same partition model; you must adjust key design, bucketing/sharding, query windows, or read/write patterns when workload demands it.

## Summary

`FluentCassandraOperations` lets you express Cassandra access as a chain of steps, usually starting with the **entity type**: query, insert, update, or delete. The chosen entity type determines the **mapping context** and, via `@Table`, which CQL table the operation targets. `Query` conditions, result projections, and parameter values are separate concepts and must not be conflated with selecting the source entity.

In Spring Data Cassandra systems, always choose the table around the query first, verify exact partition keys and clustering columns, and use the fluent API when it makes code clearer. Whether invoked via `CassandraTemplate`, repositories, or direct CQL, the application must still govern **consistency, paging, denormalization, keyed writes/deletes, and distributed data model performance**.
