# @PrimaryKeyColumn: Key Type, Order, and Sort Direction

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **partition keys**, **clustering columns**, and the remaining components of a primary key in Apache Cassandra.
- Use `@PrimaryKeyColumn` with `type = PrimaryKeyType.PARTITIONED` or `PrimaryKeyType.CLUSTERED`, and understand `ordinal` and `ordering` properly.
- Map a composite primary key with `@PrimaryKeyClass` and `@PrimaryKey` in Spring Data Cassandra, as well as recognize how to declare `@PrimaryKeyColumn` directly on an entity.
- Cross-check Java mapping against CQL `PRIMARY KEY (...)` and `WITH CLUSTERING ORDER BY (...)` to prevent schema drift.
- Write queries with a complete partition key, read in clustering order, handle timestamp collisions, paginate, and bound partition size.
- Diagnose real-world bugs: swapped `ordinal`s, wrong key type assignment, assuming `DESC` sorts the entire table, and mutating primary key values when updating entities.

This lesson belongs to the **Entity Mapping** chapter of **SPRING_DATA_CASSANDRA**: using Spring Data Cassandra to access Apache Cassandra via entity mapping, repositories, `CassandraTemplate`, and CQL. Cassandra data models are **query-driven**; therefore `@PrimaryKeyColumn` does more than map a Java property to a column. Key components determine **how partitions are routed**, **how rows are ordered inside a partition**, and **which queries execute efficiently**.

## 1. Cassandra's Primary Key Is Not Just a JPA ID

In a relational database, a primary key mainly serves to uniquely identify a record. Other filter and sort queries can be supported by indexes and `JOIN`s. Because Cassandra is a distributed wide-column database, the primary key structure also dictates the data access path.

Consider a table storing orders to satisfy the requirement:

> "Fetch the 20 most recent orders for a customer in a given month."

If all orders are stored solely by `order_id` without a customer-facing table, a history query would have to search across many partitions. Instead, create a dedicated table for that read path:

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

The key of this table has two groups:

~~~text
PRIMARY KEY ((customer_id, month_bucket), created_at, order_id)
             └───────────┬─────────────┘  └────────┬─────────┘
                  Partition key               Clustering columns
                  (2 components)               (2 components)

Partition: (customer_id, month_bucket)
  ├── Latest created_at row, lower order_id if same timestamp
  ├── Next created_at row
  └── ...
~~~

| Component | Key Type | Role |
| --- | --- | --- |
| `customer_id` | Partition key, part 1 | Scopes history to a single customer |
| `month_bucket` | Partition key, part 2 | Splits history by month to prevent unbounded partition growth |
| `created_at` | Clustering column, position 1 | Sorts orders in the same partition by descending timestamp |
| `order_id` | Clustering column, position 2 | Distinguishes orders with the same timestamp and provides a deterministic tie-breaker |
| `status`, `total_amount` | Regular data columns | Read/written with the row, not part of key identity |

Cassandra feeds **all partition key components** into its token distribution mechanism; partition replicas are chosen according to the token and the keyspace replication policy. Clustering columns define row identity **within that partition** and logical storage order. Two orders with the same `customer_id`, `month_bucket`, and `created_at` but different `order_id` values are two distinct rows.

This is why you must clearly distinguish the two `@PrimaryKeyColumn` types.

## 2. Syntax and Semantics of @PrimaryKeyColumn

The `@PrimaryKeyColumn` annotation belongs to these packages:

~~~java
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;
import org.springframework.data.cassandra.core.cql.Ordering;
~~~

Illustrative example:

~~~java
@PrimaryKeyColumn(
    name = "created_at",
    ordinal = 2,
    type = PrimaryKeyType.CLUSTERED,
    ordering = Ordering.DESCENDING
)
private Instant createdAt;
~~~

Key attributes:

| Attribute | Meaning | Usage |
| --- | --- | --- |
| `name` | Mapped CQL column name | Set explicitly when Java uses `createdAt` and CQL uses `created_at` |
| `ordinal` | Position of the component in the key order mapped by Spring Data | Conventionally starts at `0`, unique and contiguous for each key component |
| `type` | Distinguishes partition key vs. clustering column | `PrimaryKeyType.PARTITIONED` or `PrimaryKeyType.CLUSTERED` |
| `ordering` | Sort direction of a clustering column | `Ordering.ASCENDING` or `Ordering.DESCENDING`; only meaningful for sorting clustering columns |

`@PrimaryKeyColumn` is not a JPA annotation. It describes key metadata for Spring Data Cassandra. The annotation **does not automatically alter an existing Cassandra table**. When the schema is managed by migrations/CQL and Spring Boot sets `spring.cassandra.schema-action: none`, the actual CQL remains the source of truth for table structure.

### 2.1. type = PARTITIONED

Use `PrimaryKeyType.PARTITIONED` for every component of the partition key:

~~~java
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
~~~

These two annotations correspond to the `(customer_id, month_bucket)` portion in CQL.

Key points to remember:

- **Both columns together form a composite partition key**, not two independent partition keys that can be queried arbitrarily on their own.
- To query a partition in this table accurately, you generally must provide both `customer_id` and `month_bucket`.
- The order of partition key components is part of the schema definition, but **it does not create any sort order across partitions**.
- `ordering = DESCENDING` cannot turn a partition key into a descending list of data. Internal ordering belongs to clustering columns.

Example of two independent partitions:

~~~text
(customer_id = A, month_bucket = "2026-10")
(customer_id = A, month_bucket = "2026-11")
~~~

Orders for the same customer across two months are **not** stored in a single global sorted sequence provided by Cassandra. The application must know which buckets to read and merge the results if the UI needs a continuous multi-month view.

### 2.2. type = CLUSTERED

Use `PrimaryKeyType.CLUSTERED` for columns that determine the order and identity of rows within a partition:

~~~java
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
~~~

`created_at` is the first clustering column, so it sets the primary sort priority. `order_id` is the second clustering column, which only distinguishes/sorts rows when `created_at` values are equal. This structure satisfies "newest orders first, with a deterministic tie-breaker for identical timestamps".

Without `order_id` in the key, two orders with the same timestamp in the same partition would have the **same primary key**. The subsequent INSERT/UPDATE would hit the same row, losing the ability to store two separate orders. Because timestamps can collide, a stable tie-breaking key component is essential.

### 2.3. ordinal Is Key Metadata Order, Not Java Field Order

Two classes can declare fields in different Java source order and still map accurately as long as `ordinal` and `type` are consistent. Java reflection and source field declaration order should not be relied upon to infer primary key order.

For our example table, the clear convention is:

| `ordinal` | Column | `type` | `ordering` |
| ---: | --- | --- | --- |
| 0 | `customer_id` | `PARTITIONED` | Not used for sorting |
| 1 | `month_bucket` | `PARTITIONED` | Not used for sorting |
| 2 | `created_at` | `CLUSTERED` | `DESCENDING` |
| 3 | `order_id` | `CLUSTERED` | `ASCENDING` |

Avoid duplicate `ordinal` values or mappings where a clustering column is placed before partition key components. In CQL, partition key components always belong in the leading parenthesized section of `PRIMARY KEY` before clustering columns.

If you swap the `ordinal` of `created_at` and `order_id`, the meaning of the key changes: sorting first by ID and then by time, which breaks the "latest orders" query. Changing Java annotations **does not** rewrite existing data or CQL schemas.

## 3. Complete Example: Composite Key with @PrimaryKeyClass

Spring Data Cassandra supports declaring a class to hold a composite primary key and embedding it in an entity. This is easier to manage when repositories use multi-component keys.

### 3.1. Creating the Key Class

Illustrative Java file `OrderByCustomerMonthKey.java`:

~~~java
import java.io.Serializable;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class OrderByCustomerMonthKey implements Serializable {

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

    public OrderByCustomerMonthKey() {
    }

    public OrderByCustomerMonthKey(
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

    public void setCustomerId(UUID customerId) {
        this.customerId = customerId;
    }

    public String getMonthBucket() {
        return monthBucket;
    }

    public void setMonthBucket(String monthBucket) {
        this.monthBucket = monthBucket;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public void setCreatedAt(Instant createdAt) {
        this.createdAt = createdAt;
    }

    public UUID getOrderId() {
        return orderId;
    }

    public void setOrderId(UUID orderId) {
        this.orderId = orderId;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof OrderByCustomerMonthKey)) {
            return false;
        }
        OrderByCustomerMonthKey that = (OrderByCustomerMonthKey) other;
        return Objects.equals(customerId, that.customerId)
            && Objects.equals(monthBucket, that.monthBucket)
            && Objects.equals(createdAt, that.createdAt)
            && Objects.equals(orderId, that.orderId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(customerId, monthBucket, createdAt, orderId);
    }
}
~~~

Points to verify:

- `@PrimaryKeyClass` marks the type containing the composite key components.
- Each field with `@PrimaryKeyColumn` has a column name and `ordinal` matching the CQL in Section 1.
- `customerId` and `monthBucket` are the two parts of the partition key; `createdAt` and `orderId` belong to the clustering key.
- Key fields have **non-null** values before insert/save; a null primary key component does not produce a valid row in Cassandra.
- `equals()`/`hashCode()` are based on **all key components**, ensuring key objects compare properly. Do not include `status` or `totalAmount` as key components.
- Once a key is used to store a row, **treat its values as business-immutable**. If a key needs to change, that is a different row in Cassandra, and the old record must be handled explicitly.

In modern Java applications, you may consider immutable mapping/constructor binding if your Spring Data Cassandra version supports it cleanly. The example above uses a no-arg constructor and setters so the mapping is easy to follow without requiring Lombok.

### 3.2. Creating the Entity Using the Composite Key

Illustrative file `OrderByCustomerMonth.java`:

~~~java
import java.math.BigDecimal;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_customer_month")
public class OrderByCustomerMonth {

    @PrimaryKey
    private OrderByCustomerMonthKey key;

    @Column("status")
    private String status;

    @Column("total_amount")
    private BigDecimal totalAmount;

    public OrderByCustomerMonth() {
    }

    public OrderByCustomerMonth(
            OrderByCustomerMonthKey key,
            String status,
            BigDecimal totalAmount) {
        this.key = key;
        this.status = status;
        this.totalAmount = totalAmount;
    }

    public OrderByCustomerMonthKey getKey() {
        return key;
    }

    public void setKey(OrderByCustomerMonthKey key) {
        this.key = key;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
~~~

Here, `@PrimaryKey` points to the **entire key object**, while `@PrimaryKeyColumn` lives inside `OrderByCustomerMonthKey`. There is no need to declare a separate `@PrimaryKey` on `customerId` or `orderId` in this entity.

CQL `timestamp` aligns with `Instant`, `uuid` with `UUID`, and `decimal` with `BigDecimal`. `month_bucket` uses `text` such as `"2026-11"` for operational simplicity; the application must ensure buckets are computed using a consistent time zone/business rule.

### 3.3. Repository Using the Composite Key Type

~~~java
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;
import java.util.List;
import java.util.UUID;

public interface OrderByCustomerMonthRepository
        extends CassandraRepository<
            OrderByCustomerMonth,
            OrderByCustomerMonthKey> {

    @Query(
        "SELECT * FROM orders_by_customer_month "
      + "WHERE customer_id = ?0 AND month_bucket = ?1 LIMIT 20"
    )
    List<OrderByCustomerMonth> findLatestTwenty(
        UUID customerId,
        String monthBucket);
}
~~~

The second type argument in `CassandraRepository<Entity, ID>` must be `OrderByCustomerMonthKey`, not `UUID`. One ID identifies **a single row** including all partition and clustering parts, not just `order_id`.

Example:

~~~java
OrderByCustomerMonthKey key = new OrderByCustomerMonthKey(
    customerId,
    "2026-11",
    createdAt,
    orderId
);

repository.findById(key)
    .ifPresent(row -> System.out.println(row.getStatus()));
~~~

`findById(key)` supplies all four key components to look up a single row. Conversely, `findLatestTwenty(customerId, "2026-11")` supplies the full partition key to fetch **multiple rows within the same partition** and leverage the declared descending clustering order.

## 4. Can @PrimaryKeyColumn Be Used Directly on an Entity?

Yes. For concise keys, you can annotate each component directly on the entity instead of creating a separate `@PrimaryKeyClass`.

Suppose the CQL table is:

~~~sql
CREATE TABLE events_by_device (
    device_id uuid,
    event_at timestamp,
    event_id uuid,
    payload text,
    PRIMARY KEY ((device_id), event_at, event_id)
) WITH CLUSTERING ORDER BY (
    event_at DESC,
    event_id ASC
);
~~~

Mapping:

~~~java
@Table("events_by_device")
public class EventByDevice {

    @PrimaryKeyColumn(
        name = "device_id",
        ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private UUID deviceId;

    @PrimaryKeyColumn(
        name = "event_at",
        ordinal = 1,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING
    )
    private Instant eventAt;

    @PrimaryKeyColumn(
        name = "event_id",
        ordinal = 2,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.ASCENDING
    )
    private UUID eventId;

    @Column("payload")
    private String payload;

    // Constructor, getters, and setters...
}
~~~

This example omits standard Java boilerplate to focus on mapping; import `@Table`, `@Column`, `@PrimaryKeyColumn`, `PrimaryKeyType`, `Ordering`, `UUID`, and `Instant`.

Both approaches share the goal of mapping the primary key, but whichever you choose should be applied consistently:

| Declaration Style | Pros | Things to Watch Out For |
| --- | --- | --- |
| `@PrimaryKeyClass` + entity with `@PrimaryKey` | ID is an explicit, meaningful object; convenient to pass/compare composite keys in repositories | Extra class, requires proper `equals()`/`hashCode()` and constructors |
| Multiple `@PrimaryKeyColumn` directly on entity | Simpler for concise tables and keys | Requires understanding how Spring Data represents composite IDs in repositories; do not assume the ID is a single `UUID` field |

Do not mix both approaches for **the same key** in a way that creates conflicting metadata sources. In particular, never place `@PrimaryKey` on `orderId` if the table has a composite primary key already described by other `@PrimaryKeyColumn` fields.

## 5. Cross-Checking Java Mapping Against CQL Schema

Always verify that these three sources **match**:

1. The actual CQL `CREATE TABLE` deployed on the cluster.
2. Java `@PrimaryKeyColumn` annotations (`name`, `ordinal`, `type`, `ordering`).
3. Actual query paths in repositories, `CassandraTemplate`, or CQL.

Comparison table:

| CQL | Java Mapping | Meaning |
| --- | --- | --- |
| `PRIMARY KEY ((customer_id, month_bucket), created_at, order_id)` | `customerId: PARTITIONED 0`, `monthBucket: PARTITIONED 1`, `createdAt: CLUSTERED 2`, `orderId: CLUSTERED 3` | Partition routing and precedence order of key components |
| `CLUSTERING ORDER BY (created_at DESC, order_id ASC)` | `createdAt: DESCENDING`, `orderId: ASCENDING` | Declared clustering directions must align |
| `created_at timestamp` | `Instant createdAt` | CQL timestamp and Java type |
| `order_id uuid` | `UUID orderId` | CQL UUID and Java type |
| `month_bucket text` | `String monthBucket` | Consistent bucket type |

### 5.1. Annotations Do Not Modify Existing Schemas

If a developer changes the annotation:

~~~java
@PrimaryKeyColumn(
    name = "created_at",
    ordinal = 2,
    type = PrimaryKeyType.CLUSTERED,
    ordering = Ordering.ASCENDING  // Previously DESCENDING
)
private Instant createdAt;
~~~

While the CQL remains:

~~~sql
WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC)
~~~

you must **not** assume Cassandra changed its storage order just because the Java build succeeded. When schemas are managed via migrations or `schema-action: none`, annotations are purely application-side metadata. Keep the definitions in sync.

Changing the primary key structure of a table that already contains data is usually not a simple `ALTER TABLE` operation. The practical approach is typically creating a new query-aligned table, backfilling/syncing data, verifying, and cutting over the read path under control.

### 5.2. Inspecting the Live Schema in cqlsh

~~~sql
-- cqlsh utility command, not a standard CQL query:
DESCRIBE TABLE order_service.orders_by_customer_month;
~~~

And querying system metadata:

~~~sql
SELECT column_name, kind, position, clustering_order, type
FROM system_schema.columns
WHERE keyspace_name = 'order_service'
  AND table_name = 'orders_by_customer_month';
~~~

The `kind` column shows `partition_key`, `clustering`, or `regular`; `position` represents the index **within each key group in Cassandra's schema**, while `clustering_order` indicates the sort direction of clustering columns. Do not mechanically compare `position` in `system_schema.columns` against the full `ordinal` sequence in Java: `position` resets to 0 for the partition key group and again for the clustering group, whereas the Java example numbers sequentially from 0 across all key components.

If metadata differs from the Java classes, audit your migrations and mapping setup before running in production. Never enable automatic schema generation in production to fix key mismatches without a data migration plan.

## 6. Query-Driven Design Dictates Key Selection

For `orders_by_customer_month`, the primary query must supply the **full partition key**:

~~~sql
SELECT order_id, created_at, status, total_amount
FROM orders_by_customer_month
WHERE customer_id = ?
  AND month_bucket = ?
LIMIT 20;
~~~

Because `created_at DESC` and `order_id ASC` are declared in the schema, reading from the start of the partition in default clustering order naturally yields the newest orders first.

For a time range within the same bucket:

~~~sql
SELECT order_id, created_at, status
FROM orders_by_customer_month
WHERE customer_id = ?
  AND month_bucket = ?
  AND created_at >= ?
  AND created_at < ?;
~~~

Cassandra can perform a range scan on the first clustering column once the partition is identified. Rules for filtering clustering columns depend on their order in the primary key: filtering directly on a later clustering column usually requires valid constraints on preceding columns.

### 6.1. Unsuitable Queries

~~~sql
-- Missing month_bucket, does not specify the full composite partition key:
SELECT * FROM orders_by_customer_month
WHERE customer_id = ?;

-- Missing partition key:
SELECT * FROM orders_by_customer_month
WHERE status = 'PAID';

-- Attempting ORDER BY across all customers/months:
SELECT * FROM orders_by_customer_month
ORDER BY created_at DESC;
~~~

These queries do not match the access pattern the table was designed to serve. Depending on the statement and existing indexes, Cassandra may reject them or require another filtering/search mechanism, and `ALLOW FILTERING` should **never** be treated as a routine fix: it can force scanning huge amounts of data and cause unpredictable latency.

Solutions depending on requirements:

- If you need detail lookup by `order_id`, create an `orders_by_id` table partitioned by `order_id`.
- If you need orders by status for a store on a given day, design an additional table keyed by `(store_id, status, day_bucket)` with suitable clustering.
- If you need long history across multiple months, let the application determine the buckets to read, bound concurrency, and merge results under a pagination contract.
- If you genuinely need flexible search/filtering, evaluate an indexing/search mechanism suited to your Cassandra version and workload, and benchmark before deciding.

Cassandra embraces **intentional denormalization** to serve multiple read paths. When storing an order across multiple tables, the application must ensure business replicas stay updated; the keyspace replication factor does not synchronize data across distinct tables.

### 6.2. Does CassandraTemplate Change CQL Rules?

No. `CassandraTemplate` helps construct queries and map results:

~~~java
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

// cassandraTemplate is injected via constructor.
Query query = Query.query(
        Criteria.where("customer_id").is(customerId))
    .and(Criteria.where("month_bucket").is("2026-11"))
    .limit(20);

List<OrderByCustomerMonth> latest =
    cassandraTemplate.select(query, OrderByCustomerMonth.class);
~~~

This query provides the full partition key; the mapper reconstructs `OrderByCustomerMonthKey` from the key columns. No feature in repositories or templates turns a query omitting `month_bucket` into an efficient partition lookup.

Nor should you force arbitrary `ORDER BY` clauses in Java if the table's default storage order already serves "newest first". If you need the reverse order, check the CQL `ORDER BY` rules on clustering columns; it only applies within valid partition scopes and is never a cluster-wide sort.

## 7. Sort Direction: ASCENDING, DESCENDING, and Limits

### 7.1. Sort Direction Determines Order Within *One Partition*

Suppose a customer has three orders in the same month:

| `created_at` (UTC) | Short `order_id` | `status` |
| --- | --- | --- |
| 2026-11-20 10:00:00 | A | PAID |
| 2026-11-20 10:00:00 | B | NEW |
| 2026-11-19 18:30:00 | C | SHIPPED |

With `created_at DESC` and `order_id ASC`, Cassandra returns the two rows from the 20th before the row from the 19th; within the same timestamp, ordering follows the **actual UUID value** (compared according to UUID type rules), not the illustrative A/B labels. If a specific business order is required for timestamp ties, choose a clustering column aligned with that rule.

> **Note:** `Ordering.DESCENDING` does not create a "table globally sorted descending by time across the entire cluster". Ordering is only meaningful **between rows within the same partition**. Any paginated query spanning multiple partitions needs its own merge/coordination logic.

### 7.2. ORDER BY in CQL Has Rules

On an identified partition, a query can request an eligible clustering order:

~~~sql
SELECT order_id, created_at, status
FROM orders_by_customer_month
WHERE customer_id = ?
  AND month_bucket = ?
ORDER BY created_at DESC
LIMIT 20;
~~~

Depending on the schema, Cassandra can read in the declared order or its exact inverse; you cannot arbitrarily flip individual clustering columns in any combination without observing CQL `ORDER BY` rules. In particular, you cannot run `ORDER BY status` when `status` is a regular column and expect Cassandra to sort unboundedly across the table.

The default schema clustering order and query style must be chosen **before** creating the table, based on the most frequent UI/processing flow. Reverse reads may be supported, though clustering order choices still need validation against performance and Cassandra version constraints.

### 7.3. Ordinals and Sort Direction Do Not Replace Filter Order

With clustering key `(created_at, order_id)`, a query using:

~~~sql
WHERE customer_id = ?
  AND month_bucket = ?
  AND order_id = ?
~~~

cannot be assumed to be a clean direct lookup just because `order_id` is a clustering column. It comes **after** `created_at`, so omitting a constraint on the preceding clustering column may be rejected or require another filtering mechanism. To look up by `order_id`, use `orders_by_id` or a dedicated access path.

## 8. Adding Buckets and Clustering to Keep Partitions Bounded

Why does the example include `month_bucket` in the partition key instead of just `customer_id`?

If a customer accumulates huge numbers of orders over several years, a `customer_id`-only partition can grow large enough that reads, compaction, and repair become resource-intensive. Monthly bucketing splits data into multiple relatively bounded partitions:

~~~text
(customer=A, month=2026-09) -> September list
(customer=A, month=2026-10) -> October list
(customer=A, month=2026-11) -> November list
~~~

Bucket selection should be based on data growth rate and read patterns:

| Bucket | Pros | Trade-offs |
| --- | --- | --- |
| Monthly | Easy to operate for moderate histories | Very high-volume customers can still create hot partitions |
| Daily | Tighter bound on rows per partition | Multi-day queries must read many partitions |
| Monthly + shard | Spreads high write/read load within a month | More complex to read, sort, and paginate across shards |

There is no universally optimal partition size for all systems. Measure partition sizes, p95/p99 latency, hot keys, tombstones, compaction, and query patterns. Adding shards reduces hotspots but increases the number of partitions an API must read, so weigh both sides.

### 8.1. Paging Is Not OFFSET

Query:

~~~sql
SELECT * FROM orders_by_customer_month
WHERE customer_id = ?
  AND month_bucket = ?
LIMIT 100;
~~~

`LIMIT 100` caps the total rows returned in CQL semantics. In the Java Driver, **page size** controls the target number of rows per page fetch, while **paging state** is used to resume the query. Do not treat paging state as a page number or arbitrarily edit it into an offset.

When a list spans multiple buckets, the application needs a cursor contract carrying sufficient bucket/order context and read state; you cannot add SQL offsets and expect stable global ordering. If new data is continuously arriving, define snapshot/cutoff-time policies and handle duplicates/gaps across pages according to product requirements.

`DESCENDING` ordering lets you fetch the newest records in a partition without scanning and reversing a large list in the application; that is a direct benefit of query-driven clustering design.

## 9. Updating Entities: Keys Are Row Addresses

In Cassandra, a primary key is not merely an ID used to locate a row; **it defines the logical address of the row**. Two different keys are two different rows.

Suppose an order was saved with the key:

~~~text
customer_id = A
month_bucket = 2026-11
created_at = 2026-11-20T10:00:00Z
order_id = O
~~~

And then you modify `createdAt` to another day and call `save()`:

~~~java
OrderByCustomerMonth row = repository.findById(oldKey)
    .orElseThrow();

OrderByCustomerMonthKey newKey = new OrderByCustomerMonthKey(
    oldKey.getCustomerId(),
    oldKey.getMonthBucket(),
    correctedTimestamp,
    oldKey.getOrderId()
);

row.setKey(newKey);
repository.save(row);
~~~

Cassandra writes/creates a row at the **new key**. The old row is **not automatically deleted**, because Spring Data Cassandra has no persistence context/dirty checking or primary-key-migration mechanism like a relational ORM.

If business logic genuinely needs to change a key, a dedicated workflow is required, for example:

1. Identify the old key and the new key; verify whether key mutation is truly necessary.
2. Write or confirm the record at the new key following idempotency rules.
3. Delete/invalidate the old row in a controlled manner, accounting for partial failure if the first operation succeeds and the second fails.
4. Sync other read tables holding the order and reconcile any missed records.
5. Monitor tombstones and compaction overhead caused by deletes in Cassandra.

Do not assume two `save`/`delete` calls across two partitions form a multi-table ACID transaction with rollback like JPA. If strong business invariants are required, consider an appropriate write model, LWT where supported, and partial-failure recovery workflows.

In practice, `created_at` should remain immutable after order creation; `status` and `total_amount` are mutable attributes and belong in regular columns. If you must re-sort data by a frequently changing status, consider another read-model table and an explicit key-move workflow.

## 10. Comparing with JPA and Avoiding Annotation Confusion

| Aspect | Spring Data JPA/RDBMS | Spring Data Cassandra |
| --- | --- | --- |
| Key declaration | `@Id`, `@EmbeddedId`, `@IdClass` | `@PrimaryKey`, `@PrimaryKeyClass`, `@PrimaryKeyColumn` |
| Multiple key components | Composite PK identifies a row | Composite PK also dictates partitioning and clustering |
| Query ordering | SQL `ORDER BY`, indexes, and execution plans | Clustering order within each partition; CQL has access constraints |
| Relationships | Foreign keys, `JOIN`s, and JPA associations | No JPA-style foreign keys/JOINs; typically denormalized |
| Entity updates | Managed entities can be flushed/dirty-checked | Explicit `save`/CQL calls; no JPA persistence context |
| Changing primary key | Depends on ORM/schema/transaction | Creates a different row address; must handle old row and read models |
| Consistency guarantees | RDBMS transactions by isolation level | Consistency levels across replicas, LWT when needed; does not replace app-level multi-table sync |

Calling a Java class an "entity" in both technologies does not mean they share the same lifecycle or state management. In particular, `@PrimaryKeyColumn(ordering = DESCENDING)` does not mean "every `SELECT` on the table automatically performs a global `ORDER BY`".

## 11. Common Errors and How to Fix Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Customer history query rejected when only `customer_id` is passed | Partition key also includes `month_bucket` | Pass the full partition key or design another table for that query path |
| List order does not match expectations | Swapped clustering `ordinal`s or CQL schema mismatches `ordering` | Inspect `DESCRIBE TABLE`, compare CQL and annotations; migrate if needed |
| Two orders with same timestamp overwrite each other | Clustering key lacks a stable tie-breaker component | Include `order_id`/appropriate key in a new table design |
| `repository.findById(orderId)` does not fit | Entity ID is a composite key | Use `OrderByCustomerMonthKey` or an `orders_by_id` table |
| Changing `ordering` in Java does not change results | Existing CQL schema retains original clustering order | Check the schema and execute a planned table/migration change |
| Reading `WHERE status = ?` is slow or fails | `status` is not an access key of the table | Design a status-based read model or an index suited to the workload |
| Two rows appear after editing `created_at` | Primary key changed; `save` wrote to the new address | Keep keys immutable; if change is required, move and clean up old row |
| Increasing page size still leaves API slow | Query hits an oversized partition, hotspot, or too many buckets | Measure rows/partition, latency, payload, and refine bucketing |
| `ALLOW FILTERING` passes tests but times out in production | Scans/filters large volumes of data, cost scales with data size | Remove scan path; switch to a query-specific table |
| Code maps cleanly, yet clustering order disagrees with CQL | Mapping metadata diverges from actual schema | Inspect `system_schema.columns` and table DDL |

## 12. Hands-On Exercise: Designing Keys from Read Requirements

A notification service must support three scenarios:

1. Display the **30 most recent notifications** for a user on a given day.
2. View one exact notification by `notification_id`.
3. Mark a notification as read without changing its position in the list.

### Step 1. Define the List Table

Proposal:

~~~sql
CREATE TABLE notifications_by_user_day (
    user_id uuid,
    day_bucket date,
    created_at timestamp,
    notification_id uuid,
    title text,
    is_read boolean,
    PRIMARY KEY ((user_id, day_bucket), created_at, notification_id)
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    notification_id ASC
);
~~~

In Spring Data Cassandra:

~~~java
@PrimaryKeyClass
public class NotificationByUserDayKey implements Serializable {

    @PrimaryKeyColumn(
        name = "user_id",
        ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID userId;

    @PrimaryKeyColumn(
        name = "day_bucket",
        ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate dayBucket;

    @PrimaryKeyColumn(
        name = "created_at",
        ordinal = 2,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private Instant createdAt;

    @PrimaryKeyColumn(
        name = "notification_id",
        ordinal = 3,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.ASCENDING)
    private UUID notificationId;

    // Constructor, getters, setters, equals(), and hashCode()
    // based on all four key fields...
}
~~~

This Java snippet omits boilerplate; import the corresponding Java/Spring types. `LocalDate` maps to CQL `date`. Ensure `day_bucket` is derived from `created_at` using a consistent time-zone rule.

### Step 2. Separate Lookup by ID if Needed

Direct lookup by `notification_id` cannot be served efficiently from `notifications_by_user_day` alone. A `notifications_by_id` table partitioned by `notification_id` can serve detail lookups. The system needs a sync strategy when `is_read` changes; there are no automatic foreign keys/cascades between the two tables.

### Step 3. Control Updates and Ordering

`is_read` is a regular column; changing it does not affect clustering order. Keep `created_at` and `notification_id` immutable. When displaying multiple days, the API selects the day buckets to read and coordinates ordering/next cursors.

### Step 4. Verify in CQL

~~~sql
SELECT notification_id, title, is_read, created_at
FROM notifications_by_user_day
WHERE user_id = ?
  AND day_bucket = ?
LIMIT 30;
~~~

This query aligns with the composite partition key and uses clustering order. Test inserting multiple notifications with identical `created_at` but different `notification_id` values to verify they remain distinct rows.

### Step 5. Self-Check

**Question 1.** Why should `day_bucket` be `PARTITIONED` instead of `CLUSTERED` if you want to avoid unbounded per-user partitions?

*Hint:* When it is in the partition key, each day for a user lives in a different partition; as a clustering column, all days remain inside a single user partition.

**Question 2.** If you change `notification_id` from `CLUSTERED ordinal=3` to `PARTITIONED ordinal=3` in Java, does the existing CQL schema automatically switch to the new partitioning layout?

*Hint:* No. You must update the schema design and migrate data via a controlled workflow; annotations do not alter existing tables.

**Question 3.** What sorting does `Ordering.DESCENDING` on `created_at` guarantee?

*Hint:* It sorts rows **within the same partition**, not across the whole cluster or across multiple buckets.

**Question 4.** Without `notification_id` as a clustering column, what happens to two notifications sharing the same `user_id`, `day_bucket`, and `created_at`?

*Hint:* They have the same primary key and therefore will not be stored as two distinct rows.

**Question 5.** Why isn't `findById(notificationId)` a valid ID lookup for the `NotificationByUserDay` entity with a composite key?

*Hint:* A row's key comprises `user_id`, `day_bucket`, `created_at`, and `notification_id`; a single UUID is insufficient to identify a row in this table.

**Question 6.** When changing `is_read`, should you update `created_at` to "bump the row to the top"?

*Hint:* No, if the requirement is to sort by creation time. Changing `created_at` also changes the key, potentially creating a new row and leaving the old row behind.

## 13. Pre-Production Checklist for @PrimaryKeyColumn

- **Clear queries:** List the critical queries and `WHERE`/`ORDER BY` conditions for each table before choosing keys.
- **Complete partition key:** All `PARTITIONED` components produce evenly distributed partitions that do not grow unboundedly.
- **Query-aligned ordering:** `CLUSTERED` `ordinal` values follow filter/range/sort order, and `ordering` matches CQL.
- **Uniquely identifying key:** Clustering columns are sufficient to prevent overwrites on identical timestamps.
- **Java and CQL aligned:** Column names, types, partition/clustering roles, positions, and sort directions are verified against the live schema.
- **Accurate repository ID:** If using `@PrimaryKeyClass`, the repository declares the composite key type and implements `equals/hashCode`.
- **Immutable keys:** Avoid placing frequently changing business attributes in the primary key.
- **Appropriate pagination:** Do not assume OFFSET/global sorting; manage paging state and multi-bucket queries explicitly.
- **Performance monitoring:** Track partition size, hotspots, tombstones, timeouts, consistency, and real traffic.
- **Planned schema changes:** Never edit annotations expecting old partitions to migrate automatically; use migrations, backfills, and reconciliation as needed.

## Conclusion

`@PrimaryKeyColumn` is the central annotation for mapping a **composite primary key** in Spring Data Cassandra. `type` specifies whether a column belongs to the **partition key** or **clustering key**, `ordinal` defines the key component's position, and `ordering` describes the sort direction of a clustering column. All three attributes must match `PRIMARY KEY` and `CLUSTERING ORDER BY` in CQL.

In a distributed system, key design is inseparable from the query path. The partition key dictates where rows are grouped and routed; clustering columns enable ordered reads within a partition; repositories and `CassandraTemplate` simply provide a mapping and execution layer on top of that structure. Always start from the queries you need to serve, bound partition sizes, keep key components stable, and verify against the live schema before deploying to production.
