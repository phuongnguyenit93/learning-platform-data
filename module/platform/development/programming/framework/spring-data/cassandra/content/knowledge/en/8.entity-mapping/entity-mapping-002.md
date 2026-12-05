# `@PrimaryKey` for Simple Identifiers or Key Objects

## 1. What Problem Does `@PrimaryKey` Solve?

In **Spring Data Cassandra**, a Java entity represents a row in an Apache Cassandra table. Spring Data needs to know **which property identifies the row** in order to convert objects to CQL data and perform operations such as `save`, `findById`, or `deleteById`. The `@PrimaryKey` annotation marks the property holding the **primary key of the entity**.

A property annotated with `@PrimaryKey` can be:

1. **A simple value**, such as `UUID orderId`, when the CQL table has a single-column primary key.
2. **A key object**, such as `OrderByCustomerKey`, when CQL has a multi-column primary key and needs to distinguish the **partition key** from **clustering columns**.

Example of two access paths in an order management application:

```text
GET /orders/{orderId}
    -> orders_by_id
    -> PRIMARY KEY (order_id)
    -> @PrimaryKey private UUID orderId

GET /customers/{customerId}/orders?month=2026-11
    -> orders_by_customer_month
    -> PRIMARY KEY ((customer_id, month_bucket), created_at, order_id)
    -> @PrimaryKey private OrderByCustomerKey key
```

The two tables may store some of the same order details to serve two different queries. This fits Cassandra's **query-driven table design** model, though it brings the responsibility of updating the duplicated data according to business requirements.

**Core point:** `@PrimaryKey` is a mapping instruction for Spring Data; it **does not enforce system-wide uniqueness** beyond what the CQL schema already defines, does not auto-generate key values, and does not turn Cassandra into a relational database with `JOIN`s and foreign keys.

## 2. Case A: `@PrimaryKey` for a Single Identifier Value

An order-by-ID lookup API can use this table:

```sql
CREATE KEYSPACE IF NOT EXISTS shop_app
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS shop_app.orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    created_at timestamp,
    status text,
    total_amount decimal
);
```

`SimpleStrategy` with a replication factor of 1 here is **only for a single-node lab environment**. On a real cluster, you must configure datacenters and replication using `NetworkTopologyStrategy` based on your topology and fault-tolerance requirements.

In the `orders_by_id` table, `order_id` is both the **partition key** and the entire **primary key**. Each `order_id` value identifies a logical partition containing at most one row in this table.

### 2.1. Entity with `@PrimaryKey` on `UUID`

```java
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

    protected OrderById() {
        // For Spring Data materialization/mapping.
    }

    public OrderById(
            UUID orderId,
            UUID customerId,
            Instant createdAt,
            String status,
            BigDecimal totalAmount) {
        this.orderId = orderId;
        this.customerId = customerId;
        this.createdAt = createdAt;
        this.status = status;
        this.totalAmount = totalAmount;
    }

    public UUID getOrderId() {
        return orderId;
    }

    public UUID getCustomerId() {
        return customerId;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public String getStatus() {
        return status;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }
}
```

Here:

| Component | Meaning |
| --- | --- |
| `@Table("orders_by_id")` | Links the entity to the CQL table `orders_by_id` |
| `@PrimaryKey("order_id")` | Marks `orderId` as the key and maps it to column `order_id` |
| `UUID` | Java type corresponding to Cassandra's `uuid` |
| `@Column("customer_id")` | Maps a regular data column, not part of the key |
| `Instant` / `BigDecimal` | Examples of Java types commonly used for `timestamp` / `decimal` |

Explicitly specifying column names makes the code easy to compare with CQL and avoids relying on the project's `camelCase`-to-`snake_case` conversion convention. With this schema, placing `@PrimaryKey` **on a single field** is enough: there is no need to create a `@PrimaryKeyClass` just to hold a single UUID.

### 2.2. Repository Using the Matching ID Type

```java
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderByIdRepository
        extends CassandraRepository<OrderById, UUID> {
}
```

The second generic parameter, `UUID`, **must match the type of the property annotated with `@PrimaryKey`**. Usage example:

```java
UUID id = UUID.randomUUID();

OrderById order = new OrderById(
    id,
    UUID.fromString("11111111-1111-1111-1111-111111111111"),
    Instant.parse("2026-11-25T03:00:00Z"),
    "PENDING",
    new BigDecimal("199000.00")
);

repository.save(order);

OrderById loaded = repository.findById(id)
    .orElseThrow(() -> new IllegalStateException("Order not found"));
```

This snippet assumes `repository` is a Spring-injected dependency. The application must provide a valid `orderId` before calling `save`. `@PrimaryKey` **does not generate a UUID**, does not populate a value on insert, and does not prevent the business logic from generating two IDs for the same order.

In particular, `save` in Cassandra fundamentally uses **upsert** write semantics keyed by the primary key. If a row with the same primary key already exists, the write may update that row's data. To enforce "create only if it does not exist", you need an **LWT operation with `IF NOT EXISTS`** suited to the use case; simply adding `@PrimaryKey` does not create that condition.

## 3. Case B: `@PrimaryKey` for a Composite Key Object

Suppose an API frequently displays the latest orders for **a customer within a month**. We choose the following table:

```sql
CREATE TABLE IF NOT EXISTS shop_app.orders_by_customer_month (
    customer_id uuid,
    month_bucket text,
    created_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    PRIMARY KEY (
        (customer_id, month_bucket),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

In the syntax `PRIMARY KEY ((customer_id, month_bucket), created_at, order_id)`:

- `(customer_id, month_bucket)` is a **composite partition key**: the two columns **together** determine the partition.
- `created_at` is the first **clustering column**, sorted in descending order within the partition.
- `order_id` is the second **clustering column**, sorted ascending, which distinguishes multiple orders with the same timestamp.
- The four values `customer_id`, `month_bucket`, `created_at`, `order_id` form the **full primary key** of each row.

```mermaid
flowchart TD
    A["Full primary key"] --> B["Partition key<br/>(customer_id, month_bucket)"]
    A --> C["Clustering columns<br/>(created_at DESC, order_id ASC)"]
    B --> D["Selects partition distributed across the cluster"]
    C --> E["Distinguishes and orders rows within the partition"]
```

Instead of putting `@PrimaryKey` on each column—a common beginner mistake—we declare **a key object** containing all the components, then place `@PrimaryKey` on that object field in the entity.

### 3.1. Key Class with `@PrimaryKeyClass` and `@PrimaryKeyColumn`

```java
import java.io.Serializable;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class OrderByCustomerKey implements Serializable {

    private static final long serialVersionUID = 1L;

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

    protected OrderByCustomerKey() {
    }

    public OrderByCustomerKey(
            UUID customerId,
            String monthBucket,
            Instant createdAt,
            UUID orderId) {
        this.customerId = customerId;
        this.monthBucket = monthBucket;
        this.createdAt = createdAt;
        this.orderId = orderId;
    }

    public UUID getCustomerId() {
        return customerId;
    }

    public String getMonthBucket() {
        return monthBucket;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public UUID getOrderId() {
        return orderId;
    }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) {
            return true;
        }
        if (!(obj instanceof OrderByCustomerKey other)) {
            return false;
        }
        return Objects.equals(customerId, other.customerId)
            && Objects.equals(monthBucket, other.monthBucket)
            && Objects.equals(createdAt, other.createdAt)
            && Objects.equals(orderId, other.orderId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(customerId, monthBucket, createdAt, orderId);
    }
}
```

**Explanation of annotations in the key class:**

| Annotation/attribute | Responsibility |
| --- | --- |
| `@PrimaryKeyClass` | Marks the Java type representing a composite primary key of an entity |
| `@PrimaryKeyColumn(name = ...)` | Pairs a Java field with the exact key column in the table |
| `type = PrimaryKeyType.PARTITIONED` | Column belongs to the partition key |
| `type = PrimaryKeyType.CLUSTERED` | Column belongs to the clustering key |
| `ordinal` | Position of the column in the order of key components |
| `ordering = Ordering.DESCENDING/ASCENDING` | Declares the clustering order matching the CQL schema |

`ordinal` and `type` must **match the CQL schema**. You must not mark `month_bucket` as `CLUSTERED` in Java when the DDL places it in the partition key. Notably, `ordering` only applies to **clustering columns**; do not use this attribute assuming Cassandra can globally sort by partition key.

The key class in the example has a no-arg constructor, getters, and `equals`/`hashCode` based on **all key components**. This is an explicit style compatible with many mapping configurations. Some versions of Spring Data also support an immutable or constructor-based materialization style; when using those, follow the mapping rules of that specific version.

**Recommendation:** treat the key as a stable identifier once saved. Do not mutate `customerId`, `monthBucket`, `createdAt`, or `orderId` on a key object representing an existing row; changing a key is effectively **a new row at a new location**, along with deleting the old row if needed.

### 3.2. Entity Using `@PrimaryKey` on the Key Object

```java
import java.math.BigDecimal;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_customer_month")
public class OrderByCustomerMonth {

    @PrimaryKey
    private OrderByCustomerKey key;

    @Column("status")
    private String status;

    @Column("total_amount")
    private BigDecimal totalAmount;

    protected OrderByCustomerMonth() {
    }

    public OrderByCustomerMonth(
            OrderByCustomerKey key,
            String status,
            BigDecimal totalAmount) {
        this.key = key;
        this.status = status;
        this.totalAmount = totalAmount;
    }

    public OrderByCustomerKey getKey() {
        return key;
    }

    public String getStatus() {
        return status;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }
}
```

Here, **only `key` carries `@PrimaryKey`**. The fields `customerId`, `monthBucket`, `createdAt`, and `orderId` belong to `OrderByCustomerKey` and are not redeclared in the entity.

This keeps a single source of truth for the primary key in Java. If a developer declares an additional `@PrimaryKey` on `orderId` inside the entity, the mapping model conflicts with the schema, because an entity cannot have two independent primary keys.

### 3.3. Repository Using the Key Object as the ID

```java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderByCustomerMonthRepository
        extends CassandraRepository<OrderByCustomerMonth, OrderByCustomerKey> {
}
```

`findById` requires the **entire key**, not just the partition key:

```java
OrderByCustomerKey id = new OrderByCustomerKey(
    UUID.fromString("11111111-1111-1111-1111-111111111111"),
    "2026-11",
    Instant.parse("2026-11-25T03:00:00Z"),
    UUID.fromString("22222222-2222-2222-2222-222222222222")
);

OrderByCustomerMonth order = repository.findById(id)
    .orElseThrow(() -> new IllegalStateException("Row not found"));
```

If an API wants to list all orders for a customer in a given month, that is a **query by partition key**, not `findById`:

```java
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface OrderByCustomerMonthRepository
        extends CassandraRepository<OrderByCustomerMonth, OrderByCustomerKey> {

    @Query("""
        SELECT * FROM orders_by_customer_month
        WHERE customer_id = ?0 AND month_bucket = ?1
        LIMIT ?2
        """)
    List<OrderByCustomerMonth> findLatestInMonth(
            UUID customerId, String monthBucket, int limit);
}
```

This is an **extended version of the same repository interface** to illustrate another method. In a real project, define only **one** `OrderByCustomerMonthRepository` interface containing all the methods you need.

With `monthBucket = "2026-11"`, Cassandra locates the `(customer_id, month_bucket)` partition and reads according to the defined clustering order. `LIMIT 20` caps the number of rows returned; in a production system, design a cursor/paging state when users need to paginate across multiple pages or multiple months.

## 4. `@PrimaryKey`, `@PrimaryKeyClass`, and `@PrimaryKeyColumn`: Avoiding Role Confusion

These three annotations often appear together in composite key examples, yet they serve distinct functions:

| Case | Annotation Location | Java Data | CQL Example |
| --- | --- | --- | --- |
| Simple key | `@PrimaryKey` on an entity field | `UUID orderId` | `PRIMARY KEY (order_id)` |
| Composite key | `@PrimaryKey` on an entity field | `OrderByCustomerKey key` | `PRIMARY KEY ((customer_id, month_bucket), created_at, order_id)` |
| Defining the composite key type | `@PrimaryKeyClass` on the key class | `OrderByCustomerKey` | Entire primary key |
| Each part of a composite key | `@PrimaryKeyColumn` on key class fields | `customerId`, `monthBucket`, ... | Partition/clustering columns |
| Regular data column | `@Column` in the entity | `status`, `totalAmount` | Columns not in the primary key |

Do not equate these with JPA:

- Spring Data Cassandra's `@PrimaryKey` is **different** from `@Id`, `@EmbeddedId`, and `@GeneratedValue` in Jakarta Persistence/JPA. When using Cassandra, import `org.springframework.data.cassandra.core.mapping.*`.
- `@PrimaryKeyClass` is not a separate entity or table; it only represents the **entity's ID**.
- There is no automatic foreign key between `orders_by_id` and `orders_by_customer_month`. The two tables are independent read paths and need a synchronization/reconciliation strategy if both describe the same order.

### 4.1. When to Use a Simple Key vs. a Composite Key?

**Use a simple key** if the primary query is an exact lookup by a single identifier, such as `orderId`, `userId`, or `deviceId`. The mapping is simple, and the repository ID is also a simple value.

**Use a composite key** if you need to store multiple rows within a partition and read them in a predictable order, such as order history by customer and month, or events by device and day. The partition key determines where data is distributed; clustering columns distinguish and sort rows inside the partition.

In both cases, the CQL design must be driven by queries/APIs. Allowing a repository method in Spring Data does not mean Cassandra will support it efficiently if the `WHERE` clause does not match the key.

## 5. Primary Key Rules in Cassandra

### 5.1. Keys Cannot Be Missing or Null

When writing a row, Cassandra requires a value for **every primary key component**. For example, in `orders_by_customer_month`, omitting `month_bucket` or `order_id` cannot produce a valid row.

```java
// Invalid for saving as a complete row:
new OrderByCustomerKey(
    customerId,
    null,                // Missing partition key component.
    createdAt,
    orderId
);
```

Validate inputs at the service/constructor layer before calling the repository. Some errors only surface during mapping or CQL execution; failing fast prevents pointless retries.

### 5.2. The Entire Primary Key Defines Row Uniqueness

Consider two rows:

| customer_id | month_bucket | created_at | order_id |
| --- | --- | --- | --- |
| A | `2026-11` | `10:00:00Z` | O1 |
| A | `2026-11` | `10:00:00Z` | O2 |

Both rows share the same partition key and timestamp, yet have **different `order_id` values**, so they do not collide on the primary key. If `order_id` were omitted from the primary key, two writes with the same timestamp for the same customer/month would become an upsert onto the **same row**, losing the distinction between the orders.

Unlike unique indexes in SQL, Cassandra only guarantees uniqueness based on the **full primary key of a single table**; it does not automatically ensure `order_id` is unique across all partitions or tables. Guaranteeing at the business level that an order is created only once per `order_id` requires an appropriate write flow and conditions (potentially using LWT on an ID lookup table).

### 5.3. Primary Keys Cannot Be Changed via `UPDATE`

Suppose an order changes months because its creation time needs to be corrected: an `UPDATE ... SET month_bucket = '2026-12'` statement is invalid if `month_bucket` is a primary key component. The application must insert a row under the new key and clean up the old row, while also accounting for any other denormalized tables.

Likewise, changing an annotation from `PARTITIONED` to `CLUSTERED` in Java **does not alter an existing Cassandra schema**. Changing the partition key or clustering layout is a data migration, typically requiring a new table, backfill, and a controlled read-path cutover.

### 5.4. Choosing Keys to Avoid Oversized Partitions or Fan-Out

If you use `PRIMARY KEY ((customer_id), created_at, order_id)`, a customer's entire order history sits in a single logical partition, which can grow very large over time.

If you use `PRIMARY KEY ((customer_id, month_bucket), created_at, order_id)`, each customer has multiple partitions by month; querying a single month is compact, but an API spanning multiple months must query multiple partitions and merge/sort in the service layer.

`@PrimaryKey` merely reflects that decision in Java. No annotation automatically balances partition sizes, optimizes fan-out, sets consistency levels, or provides a valid cursor across multiple partitions.

## 6. Extending Access with `CassandraTemplate` and CQL

You can use entity mapping with either a repository or `CassandraTemplate`. Both rely on the **CQL key structure**.

For the ID lookup table:

```sql
SELECT order_id, customer_id, created_at, status, total_amount
FROM shop_app.orders_by_id
WHERE order_id = ?;
```

For the history table:

```sql
SELECT customer_id, month_bucket, created_at, order_id, status, total_amount
FROM shop_app.orders_by_customer_month
WHERE customer_id = ?
  AND month_bucket = ?
  AND created_at >= ?
LIMIT 20;
```

In Java, `CassandraTemplate` is an option when you need more flexible control over queries and mapping than a repository provides. When using CQL directly through the driver, use **prepared statements/bound parameters** rather than concatenating user input into CQL strings.

Regarding performance:

- `WHERE order_id = ?` matches the partition key of `orders_by_id`.
- The history query provides the full `(customer_id, month_bucket)` and then uses the `created_at` clustering column.
- `WHERE order_id = ?` is **not inherently efficient** on `orders_by_customer_month`, even though `order_id` is part of the full primary key, because the partition key is unknown.
- `ALLOW FILTERING` is not a substitute for designing tables around access paths.
- `LIMIT` and paging state cannot fix a query that scans the whole cluster; limit partition counts, set page sizes, and measure p95/p99 on realistic data.

Additionally, the consistency level set on the driver or request affects when newly written data becomes visible; it does not guarantee that two denormalized tables are always in the exact same state if the write flow updates them at different times.

## 7. Common Mapping Errors

| Error | Symptom | How to Fix |
| --- | --- | --- |
| Declaring `@PrimaryKey private UUID id` when CQL key is `(customer_id, created_at)` | Mapping/read/write failure or invalid query | Design a `@PrimaryKeyClass` matching the full key |
| Confusing `PrimaryKeyType.PARTITIONED` with `CLUSTERED` | Java and CQL schemas mismatch | Compare directly against `PRIMARY KEY ((...), ...)` |
| Wrong column name or mixing up snake_case and camelCase | Column not found, wrong mapping | Declare `@PrimaryKey("order_id")`, `@PrimaryKeyColumn(name=...)` |
| Repository uses `UUID` generic ID while `@PrimaryKey` field is an object | `findById` expects the wrong ID type | Change the generic ID to the full key class |
| A key component is `null` | Invalid insert/update | Validate all components before writing |
| Using only `created_at` as clustering key when timestamps can collide | Orders at the same timestamp overwrite each other | Add a distinguishing component such as `order_id` |
| Calling `findById` with only part of the partition key | Does not uniquely identify a row | Write a partition-key CQL query for lists; use `findById` for full keys |
| Modifying a key field on a saved object | May create data under a new key and leave old row behind | Keep keys immutable; use a move/delete workflow when changing |
| Assuming `save` is an `INSERT` that always fails on duplicate ID | Existing data gets overwritten | Distinguish upsert from LWT `IF NOT EXISTS` |
| Using JPA annotations in Cassandra entities | Mapper does not recognize Cassandra metadata | Import annotations from `org.springframework.data.cassandra.core.mapping` |
| Treating `@PrimaryKey` as schema migration | App and CQL drift after deployment | Manage DDL/migrations separately and verify schema agreement |

### Step-by-Step Debugging Workflow

1. Read the actual table DDL and identify the **partition key, clustering column order, column names, and types**.
2. Compare against `@Table`, `@PrimaryKey`, `@PrimaryKeyClass`, and every `@PrimaryKeyColumn`.
3. Verify the repository's generic ID type against the `@PrimaryKey` field type on the entity.
4. Log key values safely on the application side (avoiding sensitive data) to confirm all components are present and the bucket is correct.
5. Run a minimal CQL query by key first; then test via the repository and `CassandraTemplate`.
6. If the query is valid but slow, measure partition size, hot partitions, actual data read, tombstones, paging, node load, and consistency; do not just raise timeouts.

## 8. Hands-On Exercises

**Exercise 1 – Simple Key:** Create table `device_by_id(device_id uuid PRIMARY KEY, name text)`. Write a Java entity using `@PrimaryKey("device_id")` and a repository with the corresponding generic ID. Explain whether calling `save` twice with the same `deviceId` creates two rows.

**Exercise 2 – Composite Key:** Design a sensor reading history table:

```sql
CREATE TABLE readings_by_device_day (
    device_id uuid,
    day_bucket date,
    captured_at timestamp,
    reading_id uuid,
    value double,
    PRIMARY KEY ((device_id, day_bucket), captured_at, reading_id)
) WITH CLUSTERING ORDER BY (captured_at DESC, reading_id ASC);
```

Create `ReadingKey` with `@PrimaryKeyClass` and all four `@PrimaryKeyColumn` fields, then create `Reading` with **one** `@PrimaryKey` field. Determine the generic ID type for `CassandraRepository` and write a CQL query to fetch the 50 latest readings for a device on a given day.

**Exercise 3 – Distinguishing IDs from Filter Criteria:** For `readings_by_device_day`, why does `repository.findById(...)` require `device_id`, `day_bucket`, `captured_at`, and `reading_id`, while a list API only needs `device_id` and `day_bucket` with `LIMIT`? How could you serve an endpoint that looks up solely by `reading_id`?

**Exercise 4 – Changing Keys:** If sensor history grows to millions of records per day and the team decides to add `hour_bucket` to the partition key, what needs to change in CQL, the key class, the repository, and the data migration flow? Why is changing annotations alone not enough?

### Self-Check Questions

1. Where is `@PrimaryKey` placed in an entity with a simple key versus an entity with a key object?
2. How does `@PrimaryKeyClass` differ from `@PrimaryKeyColumn` in scope?
3. For `PRIMARY KEY ((tenant_id, bucket), ts, id)`, which columns are the partition key and which are the clustering columns?
4. Why doesn't `@PrimaryKey` auto-generate UUIDs or enforce uniqueness across multiple tables?
5. When can two events with the same timestamp overwrite a single row?
6. When reading an entire partition, should you call `findById` with an ID missing the clustering columns?
7. Why can modifying a field inside the key effectively be a row-move operation?

## Conclusion

**`@PrimaryKey`** bridges the **Java entity identifier** and the **Cassandra table's primary key**. When the key is a single column like `order_id`, place `@PrimaryKey` on a `UUID` and declare the repository with `UUID` as its ID type. When the key has multiple components, create a `@PrimaryKeyClass` with `@PrimaryKeyColumn` fields accurately describing partitioning/clustering, then place `@PrimaryKey` on the **key object** in the entity and use that key class as the repository's generic ID. Choose keys around queries, keep keys stable, verify directly against the CQL DDL, and test with real queries to prevent both mapping bugs and uncontrolled distributed data access costs.
