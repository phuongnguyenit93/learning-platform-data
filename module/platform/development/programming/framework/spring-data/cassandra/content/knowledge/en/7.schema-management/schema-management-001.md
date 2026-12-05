# Keyspace, Tables, Columns, and Primary Key Constraints

## 1. Understanding the Scope of Schema Management in Cassandra

**Apache Cassandra** organizes data by **keyspace → table → partition → row → column**. When using **Spring Data Cassandra**, developers declare entity mappings, repositories, `CassandraTemplate`, and CQL queries to work with those objects. However, Java mapping does not change the distributed structure of the data: CQL schema design must still be driven by **the queries the application actually needs to run**.

```mermaid
flowchart TD
    K["Keyspace: shop_app<br/>replication strategy"] --> T["Table: orders_by_customer_day<br/>column types + PRIMARY KEY"]
    T --> P1["Partition: (customer_id=A, day_bucket=2026-11-25)"]
    T --> P2["Partition: (customer_id=B, day_bucket=2026-11-25)"]
    P1 --> R1["Row: (created_at=t3, order_id=O3)"]
    P1 --> R2["Row: (created_at=t2, order_id=O2)"]
    P2 --> R3["Row: (created_at=t1, order_id=O1)"]
```

| Object | Responsibility | Key Distinction |
| --- | --- | --- |
| **Keyspace** | Groups tables within a namespace and declares the data replication policy | Not equivalent to a relational database with cross-table transactions |
| **Table** | Defines columns, data types, primary key, and storage options | Usually designed to serve a specific query or set of queries |
| **Partition** | Groups rows sharing the same **partition key**, serving as the basis for data placement and distribution | Can contain one or very many rows |
| **Row** | Uniquely identified by the **entire primary key** in the table | Clustering columns distinguish rows within a partition |
| **Column** | Holds a value of the corresponding CQL type | Regular columns can be absent; primary key columns have different requirements |

In particular, **`PRIMARY KEY` in Cassandra carries access and ordering semantics**, in addition to identifying rows. Key choices affect the number of partitions read, the size of each partition, filtering capabilities in `WHERE`, result ordering, and API performance.

## 2. Keyspace: Namespace and Replication Configuration

A keyspace contains tables and describes how Cassandra stores data **replicas**. Each keyspace has a name and a replication strategy; all tables inside share that keyspace's replication policy.

### 2.1. Creating a Keyspace for a Single-Node Local Environment

```sql
CREATE KEYSPACE IF NOT EXISTS shop_app
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
}
AND durable_writes = true;
```

- `SimpleStrategy` places replicas using a simple rule, suitable for single-datacenter, single-node exercises or learning environments.
- `replication_factor: 1` means there is only one replica of the data; do not carry this configuration into production and expect fault tolerance like a multi-replica cluster.
- `durable_writes = true` is the standard choice to write through the commit log; do not disable it arbitrarily without understanding the potential data loss.
- `IF NOT EXISTS` only prevents an error when the keyspace **already exists**. It **does not verify** whether the actual replication matches the proposed definition.

Production example with two independent datacenters, each having enough nodes:

```sql
CREATE KEYSPACE IF NOT EXISTS shop_app
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3,
    'dc2': 3
}
AND durable_writes = true;
```

The names `dc1` and `dc2` must match the actual Cassandra topology. Each DC in the example needs enough nodes to place the desired number of replicas. If the system only has **one** datacenter, do not declare a dummy datacenter; use `NetworkTopologyStrategy` with the exact DC name and an appropriate replication factor.

**Replication factor is not the same as consistency level.** Replication describes how many copies of data are maintained; consistency level (`LOCAL_ONE`, `LOCAL_QUORUM`, etc.) determines how many replicas must participate for a read/write operation to satisfy the required consistency. Choosing a consistency value requires considering replication and available nodes.

### 2.2. Inspecting and Altering a Keyspace

In `cqlsh`, you can inspect schema details:

```sql
DESCRIBE KEYSPACE shop_app;

SELECT keyspace_name, replication, durable_writes
FROM system_schema.keyspaces
WHERE keyspace_name = 'shop_app';
```

`DESCRIBE` is a `cqlsh` utility command, **not a standard CQL query** to send through the Java Driver. The system table `system_schema.keyspaces` is useful for checking values stored in the schema.

Example of altering a keyspace's replication:

```sql
ALTER KEYSPACE shop_app
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};
```

This is a **syntax template**, not an operation to run verbatim on an unassessed production keyspace. Changing replication is an operational change that affects data distribution: you must check topology, capacity, node status, repair/replica synchronization procedures, and upgrade documentation matching your Cassandra version.

## 3. Creating Tables and Fully Understanding `PRIMARY KEY`

Consider an API that needs to return the latest orders of **one customer on a single day**, and support reading over a time range. We can design:

```sql
CREATE TABLE IF NOT EXISTS shop_app.orders_by_customer_day (
    customer_id uuid,
    day_bucket date,
    created_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    note text,
    PRIMARY KEY ((customer_id, day_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

The statement above defines:

1. A **composite partition key** `(customer_id, day_bucket)` with two columns; orders for the same customer on the same day reside in one *logical partition*.
2. **Clustering columns** `created_at`, `order_id`; rows within a partition are organized in clustering order. Declaring `created_at DESC` serves reading recent events first.
3. The **full primary key** `(customer_id, day_bucket, created_at, order_id)` identifies a row; `status`, `total_amount`, `note` are regular columns and do not participate in locating the partition.

### 3.1. Three Common Primary Key Forms

| Syntax | Partition key | Clustering columns | Scenario |
| --- | --- | --- | --- |
| `PRIMARY KEY (order_id)` | `order_id` | None | Direct order lookup by ID; one row per partition key |
| `PRIMARY KEY (customer_id, created_at, order_id)` | `customer_id` | `created_at`, `order_id` | List customer orders over time |
| `PRIMARY KEY ((customer_id, day_bucket), created_at, order_id)` | `customer_id`, `day_bucket` | `created_at`, `order_id` | Bound data per customer and day |

**Nested parentheses around a composite partition key are significant.** In `PRIMARY KEY (customer_id, created_at, order_id)`, only `customer_id` is the partition key; the remaining two columns are clustering columns. In `PRIMARY KEY ((customer_id, day_bucket), created_at, order_id)`, both `customer_id` and `day_bucket` belong to the partition key.

### 3.2. Important Primary Key Constraints

- Each table has **one primary key definition**, consisting of one or more partition key columns and optional clustering columns.
- Values for primary key components must be provided when writing a row and **cannot be `null`**. Do not place the primary key on a field that may be missing according to business logic.
- **Primary key values cannot be modified with `UPDATE`**. Moving a record to another partition or changing a clustering key usually requires writing a row with the new key, then handling the old row according to application workflow.
- A normal `INSERT` statement with an identical full primary key behaves as an **upsert**: it writes the values for that key without creating a second row with the same key. Cassandra does not provide the common auto-increment mechanism found in many SQL databases.
- Cassandra does not automatically enforce **foreign keys**, `JOIN` constraints, or cross-table uniqueness. Primary key uniqueness applies only **within a single table and across the entire key**.
- If two orders share the same `created_at`, the `order_id` column distinguishes the rows. Choose clustering keys to avoid accidentally overwriting data due to key collisions.

A classic design mistake is using:

```sql
PRIMARY KEY ((customer_id), created_at)
```

if the system can record **multiple orders from the same customer at the exact same timestamp**. Two orders with the same `customer_id` and `created_at` would then share the same primary key and could overwrite each other's values. Add a distinguishing ID to uniquely identify each order:

```sql
PRIMARY KEY ((customer_id), created_at, order_id)
```

However, adding `order_id` **does not make `WHERE order_id = ?` an efficient query** on that table, because the partition key is still `customer_id`. If you need to look up an order solely by `order_id`, consider a separate `order_by_id` table.

## 4. Schema Determines Which CQL Queries Are Feasible

With `shop_app.orders_by_customer_day`, queries that follow the key path:

```sql
-- Read recent orders within a partition with all key components known.
SELECT order_id, created_at, status, total_amount
FROM shop_app.orders_by_customer_day
WHERE customer_id = 11111111-1111-1111-1111-111111111111
  AND day_bucket = '2026-11-25'
LIMIT 20;

-- Read orders within a time range in the same partition.
SELECT order_id, created_at, status, total_amount
FROM shop_app.orders_by_customer_day
WHERE customer_id = 11111111-1111-1111-1111-111111111111
  AND day_bucket = '2026-11-25'
  AND created_at >= '2026-11-25T00:00:00Z'
  AND created_at < '2026-11-26T00:00:00Z'
LIMIT 20;
```

These two queries pinpoint the partition using `customer_id` **and** `day_bucket`, then leverage clustering order/range. When an API needs to read across multiple days, the backend must enumerate the relevant buckets, query the necessary partitions, and merge the results; Cassandra does not guarantee global ordering across partitions.

Conversely, the following requirements do not directly match the schema:

| API or Condition | Why It Doesn't Match | Design Direction |
| --- | --- | --- |
| `WHERE customer_id = ?` | Missing `day_bucket`, a partition key component | Compute buckets from a time range or use another table for dateless queries |
| `WHERE order_id = ?` | Partition key is unknown | An `order_by_id` table with `order_id` as the partition key |
| `WHERE customer_id = ? AND day_bucket = ? AND status = 'PAID'` | `status` is a regular column, not part of the key path | A table keyed by `(customer_id, status, day_bucket)` if status filtering is frequent |
| Global sorting by `total_amount` | `total_amount` is not a clustering column | Design a dedicated table, limit scope, or handle via an appropriate read model |

**Practical rule:** queries generally need all partition key components for narrowly scoped access, and then use clustering columns with CQL-supported predicates. For clustering columns, conditions on trailing columns must obey key-order constraints; do not treat Cassandra as a SQL database that allows arbitrary `WHERE` and `ORDER BY` combinations.

Avoid using `ALLOW FILTERING` to patch a schema that does not support the primary query. This directive does not bound the number of partitions or rows actually read. Secondary indexes/Storage-Attached Indexes can be useful for certain workloads and Cassandra versions, but selectivity, data distribution, and load must be measured; they do not replace query-driven table design.

## 5. Choosing Columns and CQL Data Types

Cassandra stores data according to CQL types. When designing a table, consider how each type maps to Java and what the application will write and read.

| CQL Type | Meaning | Common Java Type Example |
| --- | --- | --- |
| `uuid` | UUID identifier | `java.util.UUID` |
| `timeuuid` | Version 1 UUID with time information | `java.util.UUID` |
| `text`, `varchar` | String | `String` |
| `timestamp` | Point in time | `java.time.Instant` |
| `date` | Calendar date without time | `java.time.LocalDate` |
| `boolean` | True/false | `Boolean` |
| `int`, `bigint` | Integer | `Integer`, `Long` |
| `decimal` | Exact decimal number | `java.math.BigDecimal` |
| `double` | Floating-point number | `Double` |
| `list<text>`, `set<text>`, `map<text,text>` | CQL collections | Corresponding `List`, `Set`, `Map` |

Key points to note:

- Choose `decimal` for monetary values when exact decimal precision is needed, rather than using `double` and comparing directly.
- Choose `timestamp` and a consistent UTC convention for timestamps. If `day_bucket` is used, the application must **compute and write the bucket accurately**; Cassandra does not automatically sync it with `created_at`.
- A regular column that is not written or has no stored value is read by the application according to the corresponding mapping. Distinguish between an absent column, `null` at the Java layer, and a delete/tombstone operation in Cassandra.
- Collections have limits and update overhead; avoid using an unbounded collection to store the entire history of a customer or device. A row-based table with clustering keys is usually more suitable for continuously growing data.
- User-defined types (UDTs), `frozen`, counters, and advanced types have their own update/mapping rules. Only introduce them into the schema after understanding CQL requirements and the Cassandra/driver version in use.

### Regular Columns and `STATIC` Columns

A table with clustering columns can declare a **static column**, which is a value associated with the partition rather than a specific row:

```sql
CREATE TABLE readings_by_device_day (
    device_id uuid,
    day_bucket date,
    captured_at timestamp,
    event_id uuid,
    firmware_version text STATIC,
    reading_value double,
    PRIMARY KEY ((device_id, day_bucket), captured_at, event_id)
) WITH CLUSTERING ORDER BY (captured_at DESC, event_id ASC);
```

`firmware_version` in this example is shared across the `(device_id, day_bucket)` partition; updating it changes the static value seen by rows in the same partition, **without recording an independent version per row**. If firmware actually changes multiple times in a day and an accurate history is required, this static representation is not appropriate. A static column also cannot be part of the primary key.

## 6. Writing Data and Checking Key Uniqueness

With the `orders_by_customer_day` schema, the following two statements create two distinct rows when `order_id` differs:

```sql
INSERT INTO shop_app.orders_by_customer_day
    (customer_id, day_bucket, created_at, order_id, status, total_amount)
VALUES (
    11111111-1111-1111-1111-111111111111,
    '2026-11-25',
    '2026-11-25T08:10:00Z',
    22222222-2222-2222-2222-222222222222,
    'PENDING',
    150000.00
);

INSERT INTO shop_app.orders_by_customer_day
    (customer_id, day_bucket, created_at, order_id, status, total_amount)
VALUES (
    11111111-1111-1111-1111-111111111111,
    '2026-11-25',
    '2026-11-25T08:10:00Z',
    33333333-3333-3333-3333-333333333333,
    'PAID',
    200000.00
);
```

A regular column can be updated when the **full primary key** is known:

```sql
UPDATE shop_app.orders_by_customer_day
SET status = 'PAID'
WHERE customer_id = 11111111-1111-1111-1111-111111111111
  AND day_bucket = '2026-11-25'
  AND created_at = '2026-11-25T08:10:00Z'
  AND order_id = 22222222-2222-2222-2222-222222222222;
```

A normal `UPDATE` can also behave as an **upsert** if the corresponding row does not yet exist. When a use case strictly requires "create once only if absent," Cassandra supports conditional operations such as:

```sql
INSERT INTO shop_app.orders_by_customer_day
    (customer_id, day_bucket, created_at, order_id, status)
VALUES (
    11111111-1111-1111-1111-111111111111,
    '2026-11-25',
    '2026-11-25T09:00:00Z',
    44444444-4444-4444-4444-444444444444,
    'PENDING'
)
IF NOT EXISTS;
```

`IF NOT EXISTS` uses the **lightweight transaction (LWT)** mechanism to enforce the condition on the row being written, which has different cost and latency compared to normal writes. It does not turn multiple denormalized tables into cross-table ACID transactions. Do not overuse LWT merely out of habit with SQL uniqueness constraints.

## 7. Changing Schema: Which Operations Are Simple, and Which Require Data Migration?

Cassandra supports several DDL statements such as `CREATE`, `ALTER`, and `DROP`; however, these changes must fit the nature of a **schema shared across multiple nodes** and the key constraints of already stored data.

### 7.1. Adding a Regular Column

```sql
ALTER TABLE shop_app.orders_by_customer_day
ADD payment_method text;
```

Existing rows are not automatically populated with a `payment_method` value; the application must handle cases where the column has no data yet. Deploy the DDL first, then release application code that reads/writes the new column following a backward-compatible plan.

### 7.2. Changing or Dropping a Column: Assess Impact Carefully

Dropping a regular column can use the syntax:

```sql
ALTER TABLE shop_app.orders_by_customer_day
DROP note;
```

This is a **data-altering operation with long-lasting impact**; before running it on real data, check your Cassandra version, impact on existing data, tombstone lifecycle, snapshots/backups, and any applications still reading that column. Do not execute this example command as a mandatory step in an exercise.

Do not assume every data type can be changed via a single `ALTER TABLE ... ALTER ... TYPE` statement: support for changing column types is limited and version-dependent. For complex type changes, creating a new column/table and backfilling is usually easier to control.

### 7.3. Changing the Partition Key or Clustering Columns

**You cannot change the primary key of an existing table by editing Java annotations.** If an application needs to switch from partitioning by `customer_id` to `(customer_id, day_bucket)`, data must be written to a **new table with the different key**.

A migration plan typically consists of:

1. Create the new table with the key structure serving the new query.
2. Deploy the write path to the new table, computing key components accurately and normalizing timestamps.
3. Backfill historical data from an appropriate source, throttling throughput to avoid overloading Cassandra.
4. Reconcile row counts and verify query correctness on sample queries, including pagination and large partitions.
5. Gradually shift the application's read path to the new table, keeping a rollback mechanism during the transition period.
6. Stop reading from or drop the old table only after confirming data migration is complete and the compatibility window has ended.

Such changes also affect the API: endpoints must know the bucket, query range limits, and may need a different cursor. Therefore, **schema migration and API contract migration** should be designed together.

### 7.4. `IF NOT EXISTS` Is Not a Complete Schema Management Tool

For example:

```sql
CREATE TABLE IF NOT EXISTS shop_app.orders_by_customer_day (
    customer_id uuid PRIMARY KEY,
    status text
);
```

If the table **already exists with a different structure**, `IF NOT EXISTS` does not compare and automatically add or alter columns or keys. Therefore, running a `CREATE ... IF NOT EXISTS` script on every application startup **does not replace** a versioned migration process with drift checks.

In a Cassandra cluster, schema changes must propagate across nodes; after DDL execution, verify **schema agreement** and queryability from nodes before starting deployment steps that depend on the new schema. Avoid having dozens of application instances run DDL concurrently during scale-up.

## 8. How Does Spring Data Cassandra Map Tables and Primary Keys?

For the `orders_by_customer_day` schema, use `@PrimaryKeyClass` along with `@PrimaryKeyColumn` to declare the partition/clustering key components:

```java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class OrderByCustomerDayKey implements Serializable {

    @PrimaryKeyColumn(
        name = "customer_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private UUID customerId;

    @PrimaryKeyColumn(
        name = "day_bucket", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED
    )
    private LocalDate dayBucket;

    @PrimaryKeyColumn(
        name = "created_at", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING
    )
    private Instant createdAt;

    @PrimaryKeyColumn(
        name = "order_id", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.ASCENDING
    )
    private UUID orderId;

    // Add a no-arg constructor, getters/setters,
    // and consistent equals() and hashCode() over the key fields.
}
```

```java
import java.math.BigDecimal;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_customer_day")
public class OrderByCustomerDay {

    @PrimaryKey
    private OrderByCustomerDayKey key;

    @Column("status")
    private String status;

    @Column("total_amount")
    private BigDecimal totalAmount;

    @Column("note")
    private String note;

    // Add constructors and accessors matching the project's mapping conventions.
}
```

Key takeaways:

- `@Table` maps the entity to a table; the table name must match the actual schema and the keyspace used by the session.
- `@PrimaryKey` points to the object holding the composite key; `PrimaryKeyType.PARTITIONED`/`CLUSTERED` must reflect **the exact CQL DDL** and must not be changed arbitrarily.
- `ordinal` defines the position of key columns. Two Java keys containing the same values must compare consistently via `equals()`/`hashCode()` to avoid application-layer errors.
- `@Column` is used for regular columns. When a Java field name does not match the CQL column name, explicit mapping avoids relying on an implicit naming strategy.
- Entity mapping only describes how Java reads/writes; **annotations do not automatically alter the primary key of an existing table**.

A repository can use the composite key as its ID:

```java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface OrderByCustomerDayRepository
        extends CassandraRepository<OrderByCustomerDay, OrderByCustomerDayKey> {

    @Query("""
        SELECT * FROM orders_by_customer_day
        WHERE customer_id = ?0 AND day_bucket = ?1
        LIMIT ?2
        """)
    List<OrderByCustomerDay> findRecentInDay(
            UUID customerId,
            LocalDate dayBucket,
            int limit);
}
```

Here, the query explicitly provides the **full partition key**. For large datasets or APIs needing multiple pages, the bounded `List` result above is only a minimal example; use the appropriate paging/cursor capabilities of Spring Data Cassandra or the Java Driver. Whether a query is declared via a repository, `CassandraTemplate`, or `CqlSession`, Cassandra enforces the exact same `PRIMARY KEY` constraints.

### Who Should Be Responsible for Creating the Schema?

Spring Data Cassandra provides startup schema action options, but production applications should usually manage DDL in a controlled manner and configure:

```yaml
spring:
  cassandra:
    keyspace-name: shop_app
    schema-action: none
```

`schema-action: none` prevents the application from automatically creating or altering tables based on entities during startup. DDL for keyspaces/tables should be deployed using a dedicated migration tool or process; upgrades must be recorded, tested, and clearly ordered. This does not mean Spring Data Cassandra cannot use entity mapping or repositories.

## 9. Designing Keys to Avoid Overly Wide Partitions or Fan-Out Queries

In the example, adding `day_bucket` bounds each customer's partition size per day. However, it also forces the API to read multiple partitions when multi-day history is needed:

| Key Design | Partitions Read to Fetch 7 Days of Orders for One Customer | Main Risk |
| --- | --- | --- |
| `PRIMARY KEY ((customer_id), created_at, order_id)` | Can use a single partition | Customer partition can grow large, concentrating load |
| `PRIMARY KEY ((customer_id, day_bucket), created_at, order_id)` | Up to 7 daily partitions in a full 7-day window | Must iterate over buckets, merge/paginate results |
| `PRIMARY KEY ((customer_id, day_bucket, shard), created_at, order_id)` with 4 shards | Up to 28 partitions for 7 days | Must read multiple shards, merge ordering, and manage complex cursors |

These numbers assume one customer, a query range strictly within seven UTC days, and **evaluating all buckets/shards**. A query fetching the 20 most recent orders may stop early once enough results are collected; it does not necessarily touch every partition.

There is no single ideal partition size threshold for every workload. Measure row counts, partition sizes, p95/p99 latency, hot keys, tombstones, partitions per request, load distribution across nodes, and retention duration. **Good schema design must align with the read path and the API's query budget.**

## 10. Common Mistakes in Schema Management

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Using a single normalized table for every API | Requires excessive filtering/scanning or results in invalid queries | Design tables around each critical access path |
| Confusing the partition key with the full primary key | Not understanding why `WHERE order_id = ?` fails | Distinguish what is inside `((...))` from clustering columns |
| Omitting `order_id` when `created_at` can collide | Two records overwrite the same primary key | Add a stable tie-breaker key |
| Editing `@PrimaryKey` annotations and expecting the database to update | Entity mismatches schema; reads/writes fail | Create a new table and migrate data |
| Using `CREATE ... IF NOT EXISTS` to "fix" schema | Schema drift persists without warning | Use versioned migrations, schema diffing, and schema agreement checks |
| Using `SimpleStrategy`, RF=1 in production | Inadequate fault tolerance/replication | Design `NetworkTopologyStrategy` and RF for the real cluster |
| Adding `ALLOW FILTERING` when key columns are missing | Unpredictable latency and load | Redesign the read path or an appropriate read model |
| Dropping/altering a column while old apps still use it | Read/write errors and historical data impact | Roll out backward-compatible changes with backups and a clear timeline |
| Letting multiple app instances run DDL concurrently | Race conditions, unsynchronized schema | Separate the migration step and verify cluster state |

## 11. Verification Lab

**Context:** An ordering application needs the following APIs:

1. `GET /customers/{customerId}/orders?date=2026-11-25&limit=20`: list of a customer's orders on a single day.
2. `GET /orders/{orderId}`: order details by ID.
3. `GET /customers/{customerId}/orders?status=PAID`: list of paid orders.

Complete the following steps in order:

1. Create the local keyspace using `SimpleStrategy` with RF=1 and the `orders_by_customer_day` table as shown in this lesson; use `DESCRIBE` or `system_schema` to verify the created schema.
2. Insert two orders for the same customer at the same timestamp but with different `order_id` values; confirm they exist as **two distinct rows**.
3. Query the list using the full `(customer_id, day_bucket)`; explain why `customer_id` alone is insufficient for an exact partition query.
4. Design `order_by_id` to serve the second endpoint and `orders_by_customer_status_day` to serve the third endpoint. Identify the partition key, clustering columns, and data synchronization cost when order status changes.
5. Create the composite key entity in Spring Data Cassandra, invoke the repository with both partition key parameters, and inspect the result.
6. Propose a migration to add a `payment_method` field without breaking the running application, and explain why adding a column is easier than changing the primary key.

### Self-Check Questions

1. Why does partition key selection determine query cost in Cassandra?
2. How does `PRIMARY KEY (a, b)` differ from `PRIMARY KEY ((a, b))`?
3. At what scope is a `STATIC` column stored, and when should it not be used?
4. When can an `INSERT` overwrite an existing row? How does `IF NOT EXISTS` change that behavior?
5. Does `CREATE TABLE ... IF NOT EXISTS` verify that the schema matches the entity?
6. Why does changing a partition key require a new table and data backfill?
7. How do `@PrimaryKeyColumn(type=PARTITIONED)` and `@PrimaryKeyColumn(type=CLUSTERED)` relate to `PRIMARY KEY` syntax in CQL?

## Conclusion

In **Spring Data Cassandra**, the keyspace determines namespace and replication; the table defines columns, data types, and row storage; and the **primary key** dictates where data is distributed, how rows are ordered, and which CQL queries are feasible. You must accurately understand the partition key, clustering columns, and uniqueness of the **entire** primary key before creating repositories or APIs. Minor changes like adding a column can usually be rolled out compatibly; changing a primary key or read path typically requires a new table and a data migration plan. Schema design and management should be guided by actual queries, cluster fault tolerance, pagination needs, and performance measurements.
