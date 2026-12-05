# Specifying the Target Table and Mapped Result Type

## Learning Objectives

After this lesson, you will be able to:

- Distinguish the **actual Cassandra table being queried** from the **Java type used to map results**, even though both are often derived from the same entity.
- Use `@Table`, `@Column`, `@PrimaryKey`, and `CassandraTemplate.select(…)` to read the right table and type in standard cases.
- Use the fluent API `query(DomainType.class).inTable("...").as(ResultType.class).matching(query).all()` when you need to specify the table and result type explicitly.
- Choose between **full entities**, **interface projections**, **DTOs**, or raw row/statement handling depending on your needs.
- Understand how `select(String cql, Class<T>)` reads the table specified by the CQL query while `Class<T>` primarily governs result mapping.
- Write CQL queries with valid partition/clustering keys, restrict columns, control paging, and diagnose schema, alias, and column-name mismatches.
- Avoid confusing changing the target table, result mapping, and consistency boundaries across multiple denormalized query tables.

This lesson belongs to the **CassandraTemplate** chapter of **SPRING_DATA_CASSANDRA**: using Spring Data Cassandra to interact with Apache Cassandra via entity mapping, repositories, `CassandraTemplate`, and CQL. In Cassandra, designing tables around **query paths**, partition keys, consistency levels, paging, and partition size are decisive factors. The template helps express those operations in Java, yet cannot turn a query violating key structure into an efficient one.

## 1. Target Table and Result Type Are Two Independent Decisions

Imagine an order service with two screens:

1. View order details by `order_id`.
2. View a customer's 20 most recent orders in a month.

To serve both read paths, the application may maintain two physical tables:

~~~sql
CREATE TABLE orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    created_at timestamp,
    status text,
    total_amount decimal
);

CREATE TABLE orders_by_customer_month (
    customer_id uuid,
    month_bucket text,
    created_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    PRIMARY KEY ((customer_id, month_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id ASC
);
~~~

The same order can appear in both tables because Cassandra commonly **duplicates data across read models**. If you only need the order list UI, the application does not necessarily have to load the full business object from the details table.

A request involves two independent questions:

| Question | Determined By | Example |
| --- | --- | --- |
| **Which table to read from?** | CQL `FROM`, `@Table` on the domain class, or fluent `inTable` | `orders_by_customer_month` |
| **Which Java type to map returned rows into?** | `Class<T>` on `select`, or fluent `as` | `OrderByCustomerMonth`, `OrderListItem` |

Conceptually, both questions often share an answer: we usually read `orders_by_id` and receive an `OrderById` entity. Yet when building dashboards, exports, or list endpoints, **the source table stays the same**, while the result type can be a narrower DTO.

### 1.1. Processing Flow

~~~mermaid
flowchart TD
    A["Service needs order list"] --> B["Choose table: orders_by_customer_month"]
    B --> C["Build conditions by partition key"]
    C --> D["CassandraTemplate / CQL"]
    D --> E["Cassandra Java Driver"]
    E --> F["Rows from physical table"]
    F --> G["MappingCassandraConverter"]
    G --> H["OrderByCustomerMonth"]
    G --> I["OrderListItem DTO"]
    G --> J["OrderListProjection interface"]
~~~

- **Source table** determines the CQL executed and which columns actually exist.
- **Domain type** tells Spring Data the table metadata, column names, primary key, and how to translate property names in query criteria.
- **Result type** guides the converter when constructing entities, DTOs, or projections from the returned columns.
- **Cassandra Java Driver** decodes CQL types and executes statements; it has no built-in relational ORM semantics like JPA.

Spring Data Cassandra uses `MappingCassandraConverter` by default to materialize rows into Java objects. Registering custom converters/type codecs is still required if specialized domain types lack default conversions.

## 2. The Simple Case: @Table Determines the Table

When a Java class directly represents a table:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderById {

    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("customer_id")
    private UUID customerId;

    @Column("created_at")
    private Instant createdAt;

    @Column("status")
    private String status;

    @Column("total_amount")
    private BigDecimal totalAmount;

    public OrderById() {
    }

    // Remaining constructors, getters, and setters...
}
~~~

`@Table("orders_by_id")` provides table metadata for operations using `OrderById.class`. When reading by ID:

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.core.CassandraTemplate;

public class OrderReader {

    private final CassandraTemplate template;

    public OrderReader(CassandraTemplate template) {
        this.template = template;
    }

    public OrderById findById(UUID orderId) {
        return template.selectOneById(orderId, OrderById.class);
    }
}
~~~

`CassandraTemplate` infers `orders_by_id` from `@Table`; `OrderById.class` also acts as the result type. `selectOneById` returns the object or `null` when no row exists, per the API/version contract. The service layer should translate that to `Optional`, an exception, or HTTP 404 as appropriate.

When conditions are needed instead of direct ID lookup:

~~~java
import static org.springframework.data.cassandra.core.query.Criteria.where;
import static org.springframework.data.cassandra.core.query.Query.query;

import org.springframework.data.cassandra.core.query.Query;

Query q = query(where("order_id").is(orderId));

OrderById order = template.selectOne(q, OrderById.class);
~~~

There are still two decisions: the table is `orders_by_id` via the entity, and the return type is `OrderById`. `@Column("order_id")` or `@PrimaryKey("order_id")` maps between the Java property `orderId` and the CQL column `order_id`.

### 2.1. getTableName to Inspect Metadata

When suspecting the wrong table is being targeted, inspect the metadata:

~~~java
import com.datastax.oss.driver.api.core.CqlIdentifier;

CqlIdentifier tableName = template.getTableName(OrderById.class);
System.out.println(tableName.asCql(true));
~~~

`getTableName(Class<?>)` returns a driver `CqlIdentifier` handling CQL identifier quoting rules properly. This verifies the mapped table name; it **does not verify that the table actually exists on the cluster**. Verify the schema separately in `cqlsh` or Cassandra system metadata.

### 2.2. @Table Does Not Create Tables on Reads

If `@Table("orders_by_id")` exists in Java while the CQL table has not been created or names mismatch, `select` calls will fail with a schema error. The annotation does not auto-create keyspaces or tables unless the application is configured with schema management actions. In production, schemas are typically managed through controlled migrations.

Changing `@Table` in Java from `orders_by_id` to `orders_archive` **does not migrate existing data** to the new table. Only the mapping-based read/write target changes; a dedicated data migration process is required if needed.

## 3. Composite-Key Tables: Domain Type Describes the Access Path

`orders_by_customer_month` has composite partition key `(customer_id, month_bucket)` and clustering columns `created_at, order_id`. To keep later DTO projection examples clean, this example declares key components **directly on the entity**, making `orderId` and `createdAt` top-level properties of the domain type.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_customer_month")
public class OrderByCustomerMonth {

    @PrimaryKeyColumn(
        name = "customer_id",
        ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private UUID customerId;

    @PrimaryKeyColumn(
        name = "month_bucket",
        ordinal = 1,
        type = PrimaryKeyType.PARTITIONED
    )
    private String monthBucket;

    @PrimaryKeyColumn(
        name = "created_at",
        ordinal = 2,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING
    )
    private Instant createdAt;

    @PrimaryKeyColumn(
        name = "order_id",
        ordinal = 3,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.ASCENDING
    )
    private UUID orderId;

    @Column("status")
    private String status;

    @Column("total_amount")
    private BigDecimal totalAmount;

    public OrderByCustomerMonth() {
    }

    // Remaining constructors, getters, and setters...
}
~~~

**Note:** Spring Data Cassandra also supports `@PrimaryKeyClass` and `@PrimaryKey` with embedded key objects, in which case key property names sit beneath an intermediate object. If combining embedded keys with projections/DTOs, verify how your framework version resolves property paths and selected columns. Here, the entity declares key fields directly so `as(OrderListItem.class)` below has straightforward matching properties. Getters/setters and mapping constructors are omitted to highlight key structure.

Querying "a customer's 20 newest orders in a month":

~~~java
Query q = query(where("customer_id").is(customerId))
    .and(where("month_bucket").is("2026-11"))
    .limit(20);

List<OrderByCustomerMonth> items =
    template.select(q, OrderByCustomerMonth.class);
~~~

Here:

- `OrderByCustomerMonth.class` specifies **the table via `@Table`** and **the result type**.
- `where("customer_id")` + `where("month_bucket")` supplies the complete partition key.
- `limit(20)` caps the rows returned by CQL; it is not an API page number.
- `WITH CLUSTERING ORDER BY (created_at DESC, ...)` returns the newest orders **within the partition** first per the schema ordering.
- To return a continuous list across two months, the application must query the corresponding buckets and merge results; Cassandra does not perform cluster-wide `ORDER BY`.

## 4. Choosing the Table Explicitly: Fluent inTable(…)

`CassandraTemplate` also provides a **fluent API** to decouple the queried table from the domain type.

Example:

~~~java
import java.util.List;
import org.springframework.data.cassandra.core.CassandraOperations;
import org.springframework.data.cassandra.core.query.Query;

public class CustomerOrderReader {

    private final CassandraOperations operations;

    public CustomerOrderReader(CassandraOperations operations) {
        this.operations = operations;
    }

    public List<OrderByCustomerMonth> list(
            UUID customerId, String bucket) {

        Query q = query(where("customer_id").is(customerId))
            .and(where("month_bucket").is(bucket))
            .limit(20);

        return operations.query(OrderByCustomerMonth.class)
            .inTable("orders_by_customer_month")
            .matching(q)
            .all();
    }
}
~~~

The `query(DomainType.class)` API starts with the **domain type**, then:

1. `inTable("orders_by_customer_month")` **overrides the physical table name** read by the operation.
2. `matching(q)` applies query criteria and options to the operation.
3. `all()` executes and returns a list of objects of the active result type.

In this example, `inTable` repeats the same name as `@Table` purely to demonstrate syntax. When the class already has the right annotation, calling `inTable` is **optional**.

### 4.1. When Is inTable Truly Useful?

Suppose the exact same data layout exists in two tables with compatible schemas:

~~~sql
CREATE TABLE orders_by_customer_month_archive (
    customer_id uuid,
    month_bucket text,
    created_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    PRIMARY KEY ((customer_id, month_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id ASC
);
~~~

They share **identical column names, types, and keys**, while differing in operational lifecycle or storage tier. When the service reads archived orders:

~~~java
List<OrderByCustomerMonth> archived =
    operations.query(OrderByCustomerMonth.class)
        .inTable("orders_by_customer_month_archive")
        .matching(q)
        .all();
~~~

`orders_by_customer_month_archive` is the **actual CQL target**, while `OrderByCustomerMonth.class` metadata still translates property names and decodes results. This works cleanly only when the two schemas are genuinely compatible. If the archive table differs in key structure, column names, or CQL types, define a separate domain mapping or adjust statements/projections accordingly.

Never use `inTable` to point at an arbitrary table and expect the converter to paper over schema mismatches.

### 4.2. inTable Accepts String or CqlIdentifier

The fluent API has overloads accepting `String` and `com.datastax.oss.driver.api.core.CqlIdentifier`:

~~~java
import com.datastax.oss.driver.api.core.CqlIdentifier;

CqlIdentifier table =
    CqlIdentifier.fromCql("orders_by_customer_month_archive");

List<OrderByCustomerMonth> archived =
    operations.query(OrderByCustomerMonth.class)
        .inTable(table)
        .matching(q)
        .all();
~~~

`CqlIdentifier` handles CQL identifier syntax properly, especially when schemas use uppercase or quoted identifiers. For instance, `"OrderArchive"` is **case-sensitive** and distinct from `orderarchive` because Cassandra lowercases unquoted identifiers.

Table names are not bind parameters like `?` values for `customer_id`. If a table is selected dynamically from configuration, use an **allowlist** of provisioned tables and enforce authorization rather than feeding user-supplied strings into CQL.

### 4.3. Limitations of Dynamic Table Selection

Cassandra models tables around access patterns. Creating a separate table per customer or picking tables via HTTP parameters commonly leads to:

- Schema proliferation, inflating metadata and operational overhead.
- Difficulty applying consistent migrations, repairs, backups, and retention.
- Difficulty verifying partition keys and paging across every table.
- Risk of cross-tenant data exposure if routing or authorization slips.

When tenants share **the same** access pattern, in most cases include `tenant_id` in the partition key or use an intentional tenant-isolation architecture rather than defaulting to "one table per tenant."

## 5. Result Type Differing from Domain Type: Fluent as(…)

A list screen might need only four fields:

- `order_id`
- `created_at`
- `status`
- `total_amount`

We do not need to return full entities carrying internal fields. The fluent template supports:

~~~java
List<OrderListItem> items =
    operations.query(OrderByCustomerMonth.class)
        .inTable("orders_by_customer_month")
        .as(OrderListItem.class)
        .matching(q)
        .all();
~~~

**Critical semantics:**

- `query(OrderByCustomerMonth.class)` sets the **domain type**, from which Spring Data reads table/property mappings to build CQL.
- `inTable(...)` selects the **physical table**.
- `as(OrderListItem.class)` selects the **Java result type**.
- `matching(q)` supplies query criteria.
- `all()` executes the query and returns `List<OrderListItem>`.

The call order above follows valid fluent API chaining. `inTable` can be omitted if `@Table` already points to the right table.

### 5.1. Record-Based DTOs

With Java/Spring Data versions supporting record projections, a DTO can be written as:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderListItem(
    UUID orderId,
    Instant createdAt,
    String status,
    BigDecimal totalAmount
) {
}
~~~

The goal is an object containing strictly the fields used by the UI. Component names must align with domain property names via the mapping mechanism—for example, `orderId` maps to column `order_id`, and `totalAmount` maps to `total_amount`.

For constructor-based DTOs, Spring Data relies on metadata/parameter names to identify which fields to read. Ensure your build retains parameter name metadata (when needed) or uses appropriate constructor annotations, and verify record projection support in your **Spring Data Cassandra version**.

For DTO classes with multiple constructors, help the framework select the right constructor with `@PersistenceCreator` where appropriate. If DTO construction involves complex transformation logic, keep a separate mapping step in the service for clarity.

### 5.2. Interface Projections

You can use a closed interface projection:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public interface OrderListView {
    UUID getOrderId();
    Instant getCreatedAt();
    String getStatus();
    BigDecimal getTotalAmount();
}
~~~

And query:

~~~java
List<OrderListView> views =
    operations.query(OrderByCustomerMonth.class)
        .as(OrderListView.class)
        .matching(q)
        .all();
~~~

Spring Data can create a projection proxy implementing the interface, mapping getters to supported domain properties. With **closed projections** (getters matching domain properties), the framework has metadata to optimize selected columns. With **open projections** using SpEL/`@Value`, the framework may need to fetch more columns because expressions can reference properties outside the getter list.

Do not treat projections as "automatic network payload reduction in all cases." Inspect the generated CQL and which columns are actually selected. Certain `Query` configurations, converters, or projection types can still cause all columns to be selected.

### 5.3. How Independent Are Source Table, Domain Type, and Result Type?

| Case | Configuration | Result |
| --- | --- | --- |
| Read entity via annotation | `operations.query(OrderById.class).all()` | Table from `@Table("orders_by_id")`, returns `OrderById` |
| Override with compatible table | `query(OrderByCustomerMonth.class).inTable("..._archive").all()` | Reads archive, returns `OrderByCustomerMonth` |
| Change only return type | `query(OrderByCustomerMonth.class).as(OrderListItem.class).all()` | Reads default table, returns DTO |
| Override both | `query(OrderByCustomerMonth.class).inTable("..._archive").as(OrderListItem.class).all()` | Reads archive, returns DTO |
| Explicit CQL | `select("SELECT ... FROM ...", OrderListItem.class)` | CQL `FROM` determines table; class determines mapping |

The last point is especially important: **`select(String cql, Class<T>)` does not take `@Table` from `T` to replace the `FROM` clause in your CQL string.** It executes the query you provide and maps returned rows into `T`.

## 6. How Do select(Query, Class<T>) and select(String CQL, Class<T>) Differ?

`CassandraTemplate` offers multiple overloads:

~~~java
List<OrderById> a =
    template.select(qById, OrderById.class);

OrderById b =
    template.selectOne(qById, OrderById.class);

List<OrderListItem> c =
    template.select(cqlString, OrderListItem.class);
~~~

**The overload taking `Query`** uses `entityClass` metadata to generate CQL and infer the table. If you pass `OrderListItem.class` solely wanting a DTO result when that DTO does not properly map the table, the framework may infer the wrong table or columns. That is why the fluent API `query(Domain.class).as(Dto.class)` exists when separating those two responsibilities.

**The overload taking `String cql`** already includes `SELECT ... FROM ...`. The physical table comes from the CQL string; `entityClass` specifies how to map rows to Java types. Never build CQL strings by concatenating user values, as that introduces syntax/injection risks and bypasses prepared statement reuse.

### 6.1. Using Bound Statements Instead of String Concatenation

~~~java
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

SimpleStatement stmt = SimpleStatement.builder(
        "SELECT order_id, created_at, status, total_amount "
      + "FROM orders_by_customer_month "
      + "WHERE customer_id = ? AND month_bucket = ? "
      + "LIMIT 20")
    .addPositionalValue(customerId)
    .addPositionalValue("2026-11")
    .build();

List<OrderListItem> items =
    template.select(stmt, OrderListItem.class);
~~~

This example uses a driver `SimpleStatement` with bound values; `OrderListItem` receives the selected CQL columns. Ensure the DTO supports matching column names/constructors in your Spring Data version.

For frequently repeated CQL queries, prepared/bound statements are standard. `CassandraTemplate` also supports prepared statements depending on API configuration; when direct control over execution profiles, consistency, and paging state is required, use `CqlSession` with prepared/bound statements.

### 6.2. Pitfalls When Using Explicit CQL

~~~java
// Avoid: CQL FROM targets the list table,
// yet the DTO expects columns that do not exist in this table.
template.select(
    "SELECT * FROM orders_by_customer_month WHERE ...",
    PaymentDetails.class
);
~~~

If `PaymentDetails` has a required `paymentProvider` field or constructor parameter absent from the source table, mapping may fail or leave fields missing depending on conversion rules. **A DTO cannot conjure columns that do not exist in Cassandra.**

Do not write `SELECT *` for a tiny DTO and assume network bandwidth is automatically saved. To control payload size, list only needed columns in CQL or verify column selection when using projections.

## 7. Column Name Mapping: @Column, camelCase, and Aliases

In our example, Java uses:

~~~text
orderId      createdAt      totalAmount
~~~

While CQL uses:

~~~text
order_id     created_at     total_amount
~~~

`@Column("...")` defines explicit mapping:

~~~java
@Column("order_id")
private UUID orderId;

@Column("created_at")
private Instant createdAt;

@Column("total_amount")
private BigDecimal totalAmount;
~~~

Without annotations, Spring Data applies naming conventions according to its naming strategy. In systems maintaining compatibility across migrations/schemas, explicit annotations reduce reliance on default naming rules.

### 7.1. CQL Aliases Must Match the Result Type

Consider a direct query:

~~~sql
SELECT
    order_id,
    created_at,
    status,
    total_amount
FROM orders_by_customer_month
WHERE customer_id = ?
  AND month_bucket = ?
LIMIT 20;
~~~

Returned columns use the schema names, so the converter maps them using property/column metadata. If a query uses custom aliases:

~~~sql
SELECT
    order_id AS id,
    status AS state
FROM orders_by_customer_month
WHERE customer_id = ?
  AND month_bucket = ?;
~~~

the DTO/projection must match `id` and `state` or have explicit mapping annotations. Do not assume `OrderListItem.orderId` will automatically read alias `id` if the converter has no rule for it.

In particular, CQL function calls or computations may return synthetic column names. When mapping into a DTO, **specify explicit aliases** and check the expression's CQL type—especially for aggregations, function results, or vector similarity queries.

### 7.2. Never Guess Case with Quoted Identifiers

Cassandra lowercases unquoted identifiers. Quoted names like `"OrderEvents"` or `"orderId"` are case-sensitive. When tables are created with quoted identifiers, `@Table`, `@Column`, `inTable(CqlIdentifier)`, and raw CQL must follow the exact same convention.

Avoid creating schemas with mixed-case quoted names unless required. When interacting with existing schemas, use `CqlIdentifier` instead of manually concatenating quotes incorrectly.

## 8. Which Result Type Should You Choose for Each Read Path?

### 8.1. Full Entity

Choose the entity when business logic needs all row fields or uniform entity mapping:

~~~java
OrderById order =
    template.selectOneById(orderId, OrderById.class);
~~~

Advantages: leverages full entity metadata and convenient key access. Drawbacks: if an endpoint needs only 2–3 fields, `SELECT *` fetches excess data.

### 8.2. Closed Interface Projection

Choose a projection when you only need a few getters:

~~~java
List<OrderListView> views =
    operations.query(OrderByCustomerMonth.class)
        .as(OrderListView.class)
        .matching(q)
        .all();
~~~

Advantages: concise read-model API with potential column optimization. Drawbacks: proxy and mapping behavior must be verified; nested/open projections carry different constraints than plain DTOs.

### 8.3. Class/Record DTO

Choose a DTO when you want a clear, easily serializable return contract:

~~~java
List<OrderListItem> items =
    operations.query(OrderByCustomerMonth.class)
        .as(OrderListItem.class)
        .matching(q)
        .all();
~~~

Advantages: explicit response contract without exposing internal entities. Drawbacks: constructors/property names/aliases must align, and complex types may need custom conversions.

### 8.4. Raw Row or CqlSession

When queries return complex expressions/aggregates or require exact driver control:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

SimpleStatement statement = SimpleStatement.builder(
        "SELECT status FROM orders_by_id WHERE order_id = ?")
    .addPositionalValue(orderId)
    .build();

Row row = session.execute(statement).one();

String status = row == null
    ? null
    : row.getString("status");
~~~

This gives direct control over driver results without needing full entity converters. However, manual type extraction, null handling, binding, paging, and error handling can scatter boilerplate. Keep these calls inside a dedicated adapter/repository and reuse the Spring-managed `CqlSession`.

| Result Type | When to Use | What to Verify |
| --- | --- | --- |
| Entity | Keyed CRUD/reads and clear domain model | `@Table`/`@PrimaryKey`/`@Column` match schema |
| Interface projection | Small view, domain-aligned getters | Getters, column selection, open vs. closed projection |
| DTO | API/reports with stable contracts | Constructors, aliases, converters, Spring Data version |
| Raw `Row` | Specialized queries and direct driver control | Nulls, CQL types, binding, and error handling |

## 9. selectOne, first, one, all, and Empty Results

Terminal query methods differ in intent:

| API | Expected Result | Keep in Mind |
| --- | --- | --- |
| `template.select(query, Entity.class)` | `List<Entity>` | May return many rows; never unbounded on large partitions |
| `template.selectOne(query, Entity.class)` | One object or null | Query should be constrained to match at most one row |
| `operations.query(Type.class).matching(q).all()` | List | Executes when `all()` is called |
| `...first()` | First row if present | Depends on the table's clustering order |
| `...one()` | Single result per API contract | Ensure the query actually returns at most one row |
| `...stream()` | Stream of mapped rows | Manage stream lifecycle and multi-page loading carefully |

The difference between `first()` and `one()` matters when a query matches multiple rows: `first()` fits taking the leading row in clustering order, whereas `one()` asserts expectation of a unique result. Never treat `one()` as an optimization for a query that matches thousands of rows.

### 9.1. selectOne Does Not Replace Key Conditions

To read order details by `order_id` from `orders_by_id`:

~~~sql
SELECT * FROM orders_by_id WHERE order_id = ?;
~~~

This supplies the partition key and returns at most one row by schema. By contrast:

~~~sql
SELECT * FROM orders_by_customer_month
WHERE customer_id = ? AND month_bucket = ?;
~~~

can return many rows. Calling `selectOne` without limiting or pinpointing a row is a query design bug. If you want the "newest order," use clustering order with `LIMIT 1` and fetch the first row explicitly.

## 10. Choosing the Right Table Must Go Hand-in-Hand with the Right Partition Key

Two tables exist for different queries:

~~~sql
-- Details by ID:
SELECT * FROM orders_by_id
WHERE order_id = ?;

-- List by customer/month:
SELECT * FROM orders_by_customer_month
WHERE customer_id = ?
  AND month_bucket = ?
LIMIT 20;
~~~

Common mistake with templates:

~~~java
// Valid Java syntax, yet generated CQL lacks the full partition key:
Query q = query(where("status").is("PAID"));

List<OrderByCustomerMonth> orders =
    template.select(q, OrderByCustomerMonth.class);
~~~

In our example schema, `status` is neither a partition key nor a clustering key of `orders_by_customer_month`. Cassandra may reject the query or require an index/filtering solution; do not default to `ALLOW FILTERING` to scan the table. Swapping `OrderByCustomerMonth.class` for a DTO also **cannot fix the access pattern**.

If the product needs "today's `PAID` orders in a store," design a table keyed by `(store_id, status, day_bucket)` clustered by time, along with synchronization for duplicated records. The template only targets and reads existing tables; key design remains your responsibility.

### 10.1. Different Tables May Hold Out-of-Sync Data

Suppose writing `PAID` succeeded in `orders_by_id`, while the projector has not yet updated `orders_by_customer_month`. Reading via `CassandraTemplate`:

~~~text
select(orders_by_id)              -> status = PAID
select(orders_by_customer_month)  -> status = CREATED
~~~

This is **projection lag between two tables**. Choosing `LOCAL_QUORUM` for both operations does not mean Cassandra automatically keeps them at the exact same business snapshot. Node replication is separate from application-level read-model synchronization.

The system must define:

- Which table is the source of truth for each field.
- Which synchronization pipeline updates query tables.
- What lag is acceptable on list screens.
- How to prevent out-of-order retries/events and run reconciliation.

`inTable` cannot resolve inconsistent state when two physical tables hold different data.

## 11. Column Projection Reduces Returned Data

Suppose a table has 25 columns while a list endpoint uses four. Switching the return type to a DTO **may** let Spring Data optimize column selection depending on the projection and converter; always inspect the actual CQL generated.

Explicit CQL is easiest to verify:

~~~sql
SELECT order_id, created_at, status, total_amount
FROM orders_by_customer_month
WHERE customer_id = ?
  AND month_bucket = ?
LIMIT 20;
~~~

Compared to `SELECT *`, this returns only the listed columns. For wide rows or large UDT/collection columns, narrowing selected columns saves network bandwidth, memory, and decoding cost.

In Spring Data Cassandra, `Query` supports configuring selected columns; newer versions also provide projection functions on `StatementFactory`. Illustrative placeholder to verify per version:

~~~java
// Concept: select only the columns needed by the API, and map to DTO.
// Syntax such as Query.select(Columns...) / Query.columns(...)
// depends on the Spring Data Cassandra version in use.
~~~

To avoid version-specific behavior, use `SimpleStatement` with explicit `SELECT` columns and `template.select(statement, OrderListItem.class)` as shown in Section 6.1.

**Never assume a DTO automatically makes Cassandra read fewer columns**, nor assume trimming fields in an HTTP response shrinks the CQL network payload. Verify optimizations by inspecting generated CQL, bytes returned, and latency.

## 12. Paging and Limits When Mapping Results

Cassandra is unsuitable for unbounded offset pagination like `OFFSET 100000 LIMIT 20`. The driver uses **paging state** to resume a valid query.

Distinguish:

- `LIMIT 20` in CQL: caps total rows returned by that query.
- Driver **page size**: target row count per network fetch.
- **Paging state**: token to resume the query in its original context.
- **API cursor**: application contract exposed to clients, which may wrap paging state and bucket details.

`CassandraTemplate` supports `slice(query, Entity.class)` and `CassandraPageRequest` for paging depending on the Spring Data version. Directional illustration:

~~~java
// Query q already contains partition key predicates.
// Configure CassandraPageRequest/paging state using the API
// of your running Spring Data Cassandra version, then:
Slice<OrderByCustomerMonth> page =
    template.slice(q, OrderByCustomerMonth.class);
~~~

This snippet highlights the `slice(Query, Class)` terminal call; creating the page request depends on your system contract and API version, so verify before implementing. Never pass an arbitrary `PageRequest` offset expecting Cassandra to jump directly to page 10,000.

### 12.1. When Results Are DTOs or Projections

For screens needing only `OrderListItem`, you can use fluent `as(OrderListItem.class)` for small list queries. For large paging/streaming, check which slice/stream APIs your Spring Data version supports for the chosen result type, and measure mapped row overhead and memory usage.

Do not load millions of rows into `List<OrderByCustomerMonth>` only to convert them to DTOs in a controller. Optimization starts with **query limits, partition keys, and projected columns**.

### 12.2. Paging Across Buckets

If a customer has orders in November, October, and September, Cassandra has no single paging state that sorts across all three partitions as one unified list. The application must walk buckets in order or merge multiple partitions under bounded concurrency, encoding context into the cursor.

When new writes continue during pagination, newly inserted rows may appear at the top of the list. Define an API contract for browse start timestamps, projection lag, and duplicate/gap handling when users page through results.

## 13. Controlling Type Mapping: UUID, Instant, BigDecimal, and UDTs

Matching column names is not enough; CQL and Java types must also be compatible.

| CQL | Common Java Type | Notes |
| --- | --- | --- |
| `uuid` | `UUID` | Do not confuse with `timeuuid` when schema requires UUIDv1 |
| `timestamp` | `Instant` | Cassandra stores milliseconds; sub-millisecond nanoseconds are lost |
| `decimal` | `BigDecimal` | Suitable for precise monetary amounts; domain must govern scale |
| `text` | `String` | UTF-8 string |
| `set<text>` | `Set<String>` | Bound collection size; never use as an unbounded event log |
| `frozen<shipping_address>` | `@UserDefinedType` class / `UdtValue` | Requires UDT metadata and matching converter |

If a DTO constructor requires `Instant createdAt` while CQL returns `created_at` under an unmapped alias, mapping may fail or produce nulls depending on the target type. If a DTO uses `Double totalAmount` for CQL `decimal`, monetary precision errors can occur. Never "fix" this with unchecked casts; pick the right domain types and converters.

### 13.1. Custom Converters

If the application defines value objects like `Money` or `OrderId`, register conversions to types supported by the Java Driver—for example, `OrderId` to `UUID` and `Money` to `BigDecimal` per contract.

`@Table` and `as(...)` do not automatically create new codecs. Converters/codecs must be registered in the proper scope and tested round-trip against the actual schema. Unlike JPA, Spring Data Cassandra does not manage foreign-key/cascade relationships across read tables.

## 14. Reusable Fluent Template Read Paths

A clean service design serving multiple endpoints:

~~~java
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.core.CassandraOperations;
import org.springframework.data.cassandra.core.query.Query;

import static org.springframework.data.cassandra.core.query.Criteria.where;
import static org.springframework.data.cassandra.core.query.Query.query;

public class CustomerOrderReadService {

    private final CassandraOperations ops;

    public CustomerOrderReadService(CassandraOperations ops) {
        this.ops = ops;
    }

    public List<OrderListItem> latest(
            UUID customerId,
            String monthBucket) {

        Query q = query(where("customer_id").is(customerId))
            .and(where("month_bucket").is(monthBucket))
            .limit(20);

        return ops.query(OrderByCustomerMonth.class)
            .inTable("orders_by_customer_month")
            .as(OrderListItem.class)
            .matching(q)
            .all();
    }

    public List<OrderListItem> archived(
            UUID customerId,
            String monthBucket) {

        Query q = query(where("customer_id").is(customerId))
            .and(where("month_bucket").is(monthBucket))
            .limit(20);

        return ops.query(OrderByCustomerMonth.class)
            .inTable("orders_by_customer_month_archive")
            .as(OrderListItem.class)
            .matching(q)
            .all();
    }
}
~~~

The difference lies in the **target table**. Both methods share the same domain metadata `OrderByCustomerMonth.class` and DTO `OrderListItem.class`. This works cleanly as long as the archive schema remains fully compatible with the queried and projected fields.

In production, reduce duplication with a private helper accepting an allowlisted table enum:

~~~java
enum OrderReadTable {
    CURRENT("orders_by_customer_month"),
    ARCHIVE("orders_by_customer_month_archive");

    final String table;

    OrderReadTable(String table) {
        this.table = table;
    }
}
~~~

Never accept arbitrary table names from HTTP headers and pass them to `inTable`. Routing to archive tables must also verify permissions and retention boundaries, especially in multi-tenant tables.

## 15. Common Errors and Diagnostics

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Query hits wrong table | `@Table` mismatch or forgot `inTable` | Check `getTableName(Domain.class)`, executed CQL, and real table names |
| Fluent query returns wrong type | Missing `as(...)` or incompatible DTO/projection | Separate `query(Domain)` from `as(Result)`; inspect fields/constructors |
| `select(Query, Dto.class)` queries wrong table | DTO class was used to infer CQL source | Use `query(Domain.class).as(Dto.class)` or explicit CQL |
| DTO has unexpected null fields | Missing column in SELECT, mismatched alias, unregistered converter | Inspect selected column list and mappings |
| Type conversion failure | CQL type and Java type incompatible | Verify schema, `@CassandraType`, and converters/codecs |
| Archive table unreadable with old domain | Archive schema changed primary key/columns/types | Create a separate domain class or fix query/migration; do not force mapping |
| Query missing partition key | Table is keyed differently | Design table for access pattern and pass complete keys |
| `ALLOW FILTERING` slows down at scale | Scanning/filtering across many partitions | Design a new read model, optimize CQL, benchmark load |
| `SELECT *` returns excessive data | Wide table payload and projection did not prune columns | Specify columns explicitly in CQL and verify projection behavior |
| `one()` on multi-row query | Uniqueness not guaranteed | Query by full key or use `first()`/`LIMIT 1` properly |
| Paginated pages drop or duplicate rows | Token/bucket misused or concurrent writes occurred | Tie cursors to queries, define snapshot rules, use stable keys |
| Two tables return conflicting states | Projection lag or unsynced write path | Check source of truth, revisions, retries, and reconciliation |
| Uppercase identifier causes errors | CQL quoted vs. unquoted naming differences | Use `CqlIdentifier` and consistent naming conventions |

### 15.1. Quick Layer-by-Layer Inspection

1. **Schema:** `DESCRIBE TABLE` or `system_schema.columns` to confirm table, primary key, column names/types.
2. **Mapping:** `getTableName(Domain.class)`, `@Table`, `@Column`, and DTO constructors/getters.
3. **CQL:** inspect actual template statements, partition key conditions, `SELECT` columns, and `LIMIT`.
4. **Driver:** check consistency, timeouts, page size, and server/driver errors.
5. **Business logic:** verify source-of-truth table, read-model sync lag, and concurrent writers.
6. **Performance:** measure p95/p99 latency, partition sizes, rows/page, payloads, tombstones, and hotspots.

## 16. Practice: One Table, Three Return Types

Context: a customer screen displays an order list; the same layout can be queried from either the current table or the archive. The API supports three modes:

- Admin mode: full entity for investigation.
- Customer mode: four-field DTO.
- Internal API mode: interface projection.

### 16.1. Preparing the Schema

~~~sql
CREATE TABLE orders_by_customer_month (
    customer_id uuid,
    month_bucket text,
    created_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    PRIMARY KEY ((customer_id, month_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id ASC
);
~~~

The application uses the `OrderByCustomerMonth` entity with key fields declared directly as in Section 3.

### 16.2. Three Ways to Read

~~~java
Query q = query(where("customer_id").is(customerId))
    .and(where("month_bucket").is("2026-11"))
    .limit(20);

// 1. Full entity:
List<OrderByCustomerMonth> fullRows =
    ops.query(OrderByCustomerMonth.class)
        .matching(q)
        .all();

// 2. DTO:
List<OrderListItem> cards =
    ops.query(OrderByCustomerMonth.class)
        .as(OrderListItem.class)
        .matching(q)
        .all();

// 3. Interface projection:
List<OrderListView> simpleViews =
    ops.query(OrderByCustomerMonth.class)
        .as(OrderListView.class)
        .matching(q)
        .all();
~~~

All three read paths target **one table** with the same partition key, differing only in the Java result type. If verification shows the DTO needs only a few columns, optimize selected columns via the projection/CQL mechanism supported by your Spring Data version.

### 16.3. Overriding with a Compatible Table

Assuming `orders_by_customer_month_archive` already exists with the same structure:

~~~java
List<OrderListItem> history =
    ops.query(OrderByCustomerMonth.class)
        .inTable("orders_by_customer_month_archive")
        .as(OrderListItem.class)
        .matching(q)
        .all();
~~~

Verify the actual CQL has `FROM orders_by_customer_month_archive`. If the archive table has no data for that month, an empty result is expected; projections do not fabricate data.

### 16.4. Testing Mapping and Queries

| Scenario | Expected Result |
| --- | --- |
| Domain has `@Table("orders_by_customer_month")` | `query(Domain).all()` reads the right table |
| Added `inTable("orders_by_customer_month_archive")` | CQL queries the archive table |
| Added `as(OrderListItem.class)` | Returns DTO while keeping domain for query building |
| Narrow DTO with a few fields | Only valid fields map; verify SELECT columns |
| DTO uses wrong alias | Errors/missing data caught; fix mapping |
| Missing `month_bucket` in conditions | Query violates composite partition key |
| Query returns multiple rows while calling `one()` | Must enforce result-count contract |
| Archive table renames `total_amount` | Old mapping no longer fits |
| Main/archive data diverges | Define sync rules; not an `as` bug |
| Reading across months with one paging state | Never assume valid ordering/paging across partitions |

### 16.5. Reasoning Questions

**Question 1.** Where does `template.select(query, OrderById.class)` get the table name if `query` has no `FROM` clause?

*Hint:* From the mapping of `OrderById.class`, typically `@Table("orders_by_id")`.

**Question 2.** Why is `query(OrderByCustomerMonth.class).as(OrderListItem.class)` safer than `select(query, OrderListItem.class)` when the DTO lacks `@Table`?

*Hint:* The fluent API preserves the domain type for CQL generation and uses the result type strictly for row mapping.

**Question 3.** Does `inTable("orders_archive")` cause the Java entity to migrate data from the active table to the archive?

*Hint:* No; it only switches the target table in the CQL operation, without modifying data or schema.

**Question 4.** A DTO has only two fields while the query runs `SELECT *`. Is network payload guaranteed to be smaller?

*Hint:* No; verify which columns are actually selected or specify columns explicitly.

**Question 5.** Why can't `as(AnotherDto.class)` make `WHERE status = ?` run efficiently on a table partitioned by `customer_id, month_bucket`?

*Hint:* Result mapping does not alter the schema or partition key.

**Question 6.** Does `LOCAL_QUORUM` when reading two tables guarantee both tables hold the same business revision?

*Hint:* No; replica consistency is independent of read-model synchronization lag.

**Question 7.** What risks arise when taking a dynamic table name from a client?

*Hint:* Non-allowlisted tables, schema mismatches, tenant authorization bypasses, data leaks, or schema proliferation.

**Question 8.** What should you watch out for when calling `inTable` with `CqlIdentifier`?

*Hint:* Quoted/unquoted rules and case sensitivity of CQL identifiers.

## 17. Pre-Production Checklist

- Identify the **source table** per access pattern: ID lookup, customer/month list, status/store view, or other.
- Ensure entity `@Table` and key annotations match the real CQL schema; never rely on annotations as migrations.
- When targeting a differently named table, use fluent `inTable` or explicit CQL `FROM` and confirm schema compatibility.
- When returning a different type than the entity, use fluent `as` with the proper domain type; align DTO/projection with returned columns.
- Pick matching Java types: UUID/timeuuid, timestamp/Instant, decimal/BigDecimal, UDTs/collections/converters.
- Avoid `SELECT *` on wide payloads; verify which columns are actually queried.
- Enforce complete partition keys; align clustering order with the list/page ordering required.
- Use `LIMIT`, page size, and paging state properly; never apply RDBMS-style offsets.
- Reuse Spring-managed `CassandraTemplate`/`CqlSession`; avoid creating new sessions per request.
- Never accept arbitrary external table names; enforce allowlists, access control, and schema versioning.
- Measure p95/p99 latency, timeouts, consistency, partition size, tombstones, page counts, and response sizes.
- Separate mapping bugs from multi-table sync lag; establish retry, revision, and read-model reconciliation processes.

## References

- [Spring Data Cassandra — Persisting Entities / CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html): `select` operations, fluent template, `inTable`, `as`, projections, and row mapping.
- [Spring Data Cassandra — CassandraOperations API](https://docs.spring.io/spring-data/cassandra/reference/api/java/org/springframework/data/cassandra/core/CassandraOperations.html): signatures for `select`/`selectOne`/`slice` overloads and `getTableName`.
- [Spring Data Cassandra — ExecutableSelectOperation API](https://docs.spring.io/spring-data/cassandra/reference/api/java/org/springframework/data/cassandra/core/ExecutableSelectOperation.html): contract for selecting domain type, table, and result type.
- [Spring Data Cassandra — Projections](https://docs.spring.io/spring-data/cassandra/reference/repositories/projections.html): interface projections, DTOs, constructors, and column optimization mechanics.
- [Apache Cassandra — CQL Reference](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/index.html): primary key structure, `WHERE`/`ORDER BY` constraints, and partition queries.

## Conclusion

In **CassandraTemplate**, **target table** and **mapped result type** are two separate decisions. The common path `select(Query, Entity.class)` uses entity metadata to infer both table and row conversion; for greater flexibility, the fluent API `query(Domain.class).inTable("...").as(Result.class).matching(query).all()` lets you state each explicitly. Direct CQL with `SELECT ... FROM ...` can also specify the table while `Class<T>` in `select(statement, Class<T>)` controls result mapping.

Picking the right table and DTO is only the starting point. Cassandra still requires queries aligned with partition/clustering keys, bounded pages and partitions, controlled consistency, and synchronization across denormalized tables. When you start from access patterns, pair appropriate entities/DTOs/projections, and inspect real CQL, `CassandraTemplate` enables clean, efficient, and maintainable read paths.
