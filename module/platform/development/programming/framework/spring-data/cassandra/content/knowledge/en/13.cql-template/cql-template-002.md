# Key-Based SELECT, INSERT, UPDATE, and DELETE with CQL and CqlTemplate

In **Spring Data Cassandra**, `CqlTemplate` is the class that supports executing **CQL directly** on Apache Cassandra. It provides methods for reading rows, mapping results, executing `INSERT`, `UPDATE`, and `DELETE`, and translating Java Driver exceptions into Spring's data access exception hierarchy. In return, developers must write the CQL statements themselves and specify how to transform data rows into Java objects.

This lesson belongs to the **CQL and CqlTemplate** chapter of the **SPRING_DATA_CASSANDRA** module. The goal is to perform the four basic data operations **using the proper primary key**, not just memorize syntax. Because Cassandra stores data by partition key and clustering columns, a `SELECT` or `UPDATE` that is valid in relational SQL may not be supported by Cassandra or may not have stable performance. The examples also connect with entity mapping, repositories, `CassandraTemplate`, consistency, paging, and proper patterns for working with a distributed model.

## 1. Where Does CqlTemplate Fit in the Spring Data Cassandra Ecosystem?

| API | Primary Programming Unit | When to Choose? |
|---|---|---|
| `CqlTemplate` / `CqlOperations` | CQL strings, bind parameters, `RowMapper` | Need explicit control over CQL statements and results |
| `CassandraTemplate` / `CassandraOperations` | Entities, `Query`, `Criteria`, mapping metadata | Key-based queries where you want the framework to map entities |
| `CassandraRepository` | CRUD interfaces and query methods | Stable, simple key-based operations |
| Java Driver `CqlSession` | `PreparedStatement`, `BoundStatement`, `Row` | Need fine-grained control over statement options, paging, or special CQL |

`CqlTemplate` is the CQL-level foundation of Spring Data; it is not equivalent to an ORM that automatically infers key structures. With `CqlTemplate`, you typically write `SELECT` and map `Row` manually; with `CassandraTemplate`, a `@Table` entity can be mapped by the framework based on metadata.

~~~text
Service / DAO
    |
    +-- CqlOperations (CqlTemplate)
    |        |
    |        +-- CQL + bound parameters
    |        +-- RowMapper / ResultSetExtractor
    |
    +-- CassandraOperations (CassandraTemplate)
    |        |
    |        +-- Entity mapping + Query / Criteria
    |
    v
Java Driver / CqlSession
    |
    v
Cassandra cluster → replicas by partition key
~~~

Both templates access the same Cassandra cluster. Switching from `CassandraRepository` to `CqlTemplate` does **not** create indexes, fix partition keys, or enable arbitrary `WHERE` clauses.

## 2. Designing a Table Around the Four Operations

Suppose an order management application needs to:

1. `SELECT` the 20 most recent orders of **a customer in a given month**.
2. `INSERT` a new order with a stable ID across retries.
3. `UPDATE` the status or total amount of **an identified row**.
4. `DELETE` an order by its exact row key when business workflows allow.

Query-driven table:

~~~sql
CREATE TABLE orders_by_customer_month (
    tenant_id uuid,
    customer_id uuid,
    month_bucket date,
    created_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    PRIMARY KEY (
        (tenant_id, customer_id, month_bucket),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
~~~

Primary key breakdown:

| Column | Role | Why Chosen? |
|---|---|---|
| `tenant_id` | Partition key, component 1 | Isolates query paths by tenant |
| `customer_id` | Partition key, component 2 | Scopes customer data |
| `month_bucket` | Partition key, component 3 | Prevents a single customer's history from growing unboundedly in one partition |
| `created_at` | Clustering column 1, descending | Reads the newest records first |
| `order_id` | Clustering column 2 | Disambiguates two orders with the same timestamp |
| `status`, `total_amount` | Regular columns | Updatable business attributes |

With this table, the **full partition key** is `(tenant_id, customer_id, month_bucket)`; the **full primary key of a row** must **also** include `created_at` and `order_id`.

~~~text
Partition (tenant A, customer C, month 11)
   created_at DESC            order_id     status
   2026-11-25T09:30:00Z       id-003       PAID
   2026-11-25T09:10:00Z       id-002       NEW
   2026-11-24T15:00:00Z       id-001       PAID

Partition (tenant A, customer C, month 10)
   ... another set of rows ...
~~~

`id-001` is only an illustrative label. In the actual table, `order_id` is a UUID. If the system needs to **look up an order solely by `order_id`**, this table does not directly satisfy that because `order_id` is insufficient to locate the partition; there must be an ID lookup table or another suitably designed access path.

## 3. Preparing CqlTemplate and CQL Data

Once Spring Boot has configured `CqlSession` with contact points, local datacenter, keyspace, and credentials, `CqlTemplate` can be declared once in the application context:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.core.cql.CqlOperations;
import org.springframework.data.cassandra.core.cql.CqlTemplate;

@Configuration(proxyBeanMethods = false)
public class CqlAccessConfiguration {

    @Bean
    CqlOperations orderCqlOperations(CqlSession session) {
        return new CqlTemplate(session);
    }
}
~~~

If the application already has a suitable `CqlOperations` bean, **do not create another bean for the same purpose** without controlling how it is injected. `CqlSession` should be a shared bean, not created and closed on every request.

Spring Boot 3.x connection configuration example:

~~~yaml
spring:
  cassandra:
    contact-points:
      - cass-1.internal:9042
      - cass-2.internal:9042
    local-datacenter: dc1
    keyspace-name: app_data
    username: ${CASSANDRA_USERNAME}
    password: ${CASSANDRA_PASSWORD}
    schema-action: NONE
~~~

Hosts, DC, and keyspace are examples and must be replaced with the actual cluster values. The keyspace **must be created beforehand**; `schema-action: NONE` prevents the application from automatically creating or dropping production tables. Do not commit real credentials into the repository. If using TLS or managed Cassandra, connection configuration must follow that environment's guidelines.

### 3.1. Defining RowMapper Before Reading

`CqlTemplate` does not automatically instantiate a `@Table` entity from a `Row` in every call; you typically use a `RowMapper<T>` to specify which columns map to a Java object. A projection for a list view:

~~~java
package example.orders;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderSummary(
        UUID orderId,
        Instant createdAt,
        String status,
        BigDecimal totalAmount) {
}
~~~

`RowMapper` is a functional interface receiving a `Row` and the row number:

~~~java
import org.springframework.data.cassandra.core.cql.RowMapper;

RowMapper<OrderSummary> orderMapper = (row, rowNum) ->
        new OrderSummary(
                row.getUuid("order_id"),
                row.getInstant("created_at"),
                row.getString("status"),
                row.getBigDecimal("total_amount"));
~~~

The CQL `timestamp` type is typically decoded as `Instant`; `decimal` as `BigDecimal`. If nullable, getters may return `null`. You must define a policy for validating missing data and avoid converting `null` into default values that lose information.

## 4. SELECT: Reading by Partition Key and Clustering Columns

### 4.1. Reading the Latest List in a Partition

CQL:

~~~sql
SELECT order_id, created_at, status, total_amount
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?
LIMIT 20;
~~~

Method in a DAO using `CqlOperations`:

~~~java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.CqlOperations;
import org.springframework.data.cassandra.core.cql.RowMapper;

public class OrderCqlReader {
    private static final RowMapper<OrderSummary> ORDER_MAPPER =
            (row, rowNum) -> new OrderSummary(
                    row.getUuid("order_id"),
                    row.getInstant("created_at"),
                    row.getString("status"),
                    row.getBigDecimal("total_amount"));

    private final CqlOperations cql;

    public OrderCqlReader(CqlOperations cql) {
        this.cql = cql;
    }

    public List<OrderSummary> latestInMonth(
            UUID tenantId, UUID customerId, LocalDate monthBucket) {

        String statement = """
                SELECT order_id, created_at, status, total_amount
                FROM orders_by_customer_month
                WHERE tenant_id = ? AND customer_id = ?
                  AND month_bucket = ?
                LIMIT 20
                """;

        return cql.query(
                statement, ORDER_MAPPER,
                tenantId, customerId, monthBucket);
    }
}
~~~

This snippet uses a **Java text block** (Java 15+). On older Java versions, standard string concatenation can be used. Passing `tenantId`, `customerId`, and `monthBucket` as arguments to `query(String, RowMapper<T>, Object...)` uses the template's **prepared/bound** path; do not concatenate user values into CQL strings.

Cassandra locates the partition using all three partition key columns, then reads in `created_at DESC` and `order_id ASC` order. `LIMIT 20` caps the number of rows returned **by a properly keyed query**, not a cost-limiting mechanism when deliberately scanning data with `ALLOW FILTERING`.

### 4.2. Reading Exactly One Row

When the entire primary key is known:

~~~sql
SELECT order_id, created_at, status, total_amount
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?
  AND created_at = ?
  AND order_id = ?;
~~~

In a service:

~~~java
public Optional<OrderSummary> findExact(
        UUID tenantId, UUID customerId, LocalDate monthBucket,
        Instant createdAt, UUID orderId) {

    String cql = """
            SELECT order_id, created_at, status, total_amount
            FROM orders_by_customer_month
            WHERE tenant_id = ? AND customer_id = ?
              AND month_bucket = ? AND created_at = ? AND order_id = ?
            """;

    List<OrderSummary> found = this.cql.query(
            cql, ORDER_MAPPER,
            tenantId, customerId, monthBucket, createdAt, orderId);

    return found.stream().findFirst();
}
~~~

`this.cql` and `ORDER_MAPPER` are members of the `OrderCqlReader` class from the previous example; `Optional` and `Instant` must be imported. Because the query specifies the **exact full primary key**, a valid result has at most one row.

You can use `queryForObject(cql, mapper, args...)` if the contract requires **exactly one row**. However, keep in mind that this API can throw `IncorrectResultSizeDataAccessException` if there are zero rows or a different number of rows than expected; `query(...).stream().findFirst()` expresses the not-found case more clearly. Do not use `findFirst()` to mask a query that could unexpectedly return multiple rows.

### 4.3. Filtering by Time Range

When `created_at` is the first clustering column, a range query within **a single partition** can use:

~~~sql
SELECT order_id, created_at, status
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?
  AND created_at >= ?
  AND created_at < ?
LIMIT 100;
~~~

Binding example:

~~~java
List<OrderSummary> window = cql.query(
        """
        SELECT order_id, created_at, status, total_amount
        FROM orders_by_customer_month
        WHERE tenant_id = ? AND customer_id = ?
          AND month_bucket = ?
          AND created_at >= ? AND created_at < ?
        LIMIT 100
        """,
        ORDER_MAPPER,
        tenantId, customerId, monthBucket,
        Instant.parse("2026-11-25T09:00:00Z"),
        Instant.parse("2026-11-25T12:00:00Z"));
~~~

The half-open interval `[09:00, 12:00)` avoids boundary duplicates when splitting time into consecutive intervals. CQL `timestamp` has millisecond precision, so timestamps placed into partition/clustering keys must follow a consistent normalization rule during both writes and queries.

### 4.4. SELECT Queries That Do Not Fit This Table

| Desired Query | Problem | Resolution |
|---|---|---|
| Only `WHERE customer_id = ?` | Missing `tenant_id`, `month_bucket` in partition key | Supply full key in API or design another table |
| System-wide `WHERE status = 'PAID'` | `status` is a regular column | Status-keyed access table, or a proven suitable index |
| `WHERE order_id = ?` | `order_id` cannot locate the partition | Use `orders_by_id` or an ID lookup table |
| `ORDER BY total_amount DESC` | `total_amount` is not a clustering column | Dedicated access/ranking table |
| Only `WHERE tenant_id = ?` | Composite partition key is incomplete | Do not treat as a default efficient scan |

**`CqlTemplate` does not automatically add `ALLOW FILTERING`.** Do not add this option just to make a query run when the filter lacks a key path; filtering can scan huge amounts of data and miss SLAs.

## 5. INSERT: Creating a Row Using the Full Primary Key

In Cassandra, `INSERT` requires supplying the **entire primary key** to identify the row. Example:

~~~sql
INSERT INTO orders_by_customer_month (
    tenant_id, customer_id, month_bucket,
    created_at, order_id, status, total_amount
) VALUES (?, ?, ?, ?, ?, ?, ?);
~~~

Executing with `CqlTemplate`:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

public boolean insertOrder(
        UUID tenantId, UUID customerId, LocalDate monthBucket,
        Instant createdAt, UUID orderId,
        String status, BigDecimal totalAmount) {

    return cql.execute(
            """
            INSERT INTO orders_by_customer_month (
                tenant_id, customer_id, month_bucket,
                created_at, order_id, status, total_amount
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            tenantId, customerId, monthBucket, createdAt, orderId,
            status, totalAmount);
}
~~~

`execute(String, Object...)` uses a prepared statement and binds values. The method returns a `boolean` representing the **applied** result under CQL/driver semantics, **not the number of rows inserted**. For an unconditional write, success does not mean no row existed at that key beforehand.

### 5.1. Cassandra INSERT Is an Upsert

If two `INSERT` statements use the **exact same full primary key**, Cassandra does not add two distinct rows; it writes to the same row location and reconciles column values using Cassandra's timestamp mechanism. Therefore:

- `INSERT` **does not by default raise a duplicate-key error** like some relational databases.
- Re-writing the same key with the same payload is generally retry-friendly, though you must consider write timestamps, TTLs, and the impact of concurrent mutations.
- If each retry generates a new `UUID.randomUUID()` or `Instant.now()` as part of the primary key, **the new key differs from the old key** and two rows can appear for the same business order.
- If you must guarantee a business identifier is created only once, design a dedicated uniqueness mechanism; do not infer system-wide uniqueness from a UUID or a customer-scoped access table.

Example of generating a proper ID:

~~~java
UUID orderId = UUID.randomUUID();
Instant createdAt = Instant.parse("2026-11-25T09:30:00.123Z");
LocalDate monthBucket = LocalDate.of(2026, 11, 1);

// Generate once when receiving the command, store in the business record/message.
// When retrying the same command: reuse orderId, createdAt, monthBucket.
~~~

### 5.2. IF NOT EXISTS Has Different Semantics

When business logic requires **inserting only if the row key does not yet exist**, CQL supports lightweight transactions (LWT):

~~~sql
INSERT INTO orders_by_customer_month (
    tenant_id, customer_id, month_bucket,
    created_at, order_id, status, total_amount
) VALUES (?, ?, ?, ?, ?, ?, ?)
IF NOT EXISTS;
~~~

With a conditional statement, an applied result of **false** means the condition was not satisfied (for example, the row already existed). This case is distinct from a network error, timeout, or exception. LWTs are more expensive than regular operations and **do not automatically create multi-table transactions**; use them only when the business contract genuinely requires them.

~~~java
boolean inserted = cql.execute(
        """
        INSERT INTO orders_by_customer_month (
            tenant_id, customer_id, month_bucket,
            created_at, order_id, status, total_amount
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        IF NOT EXISTS
        """,
        tenantId, customerId, monthBucket,
        createdAt, orderId, status, totalAmount);

if (!inserted) {
    // Row key already exists; handle according to business contract.
}
~~~

If a timeout occurs while executing an LWT, **do not automatically assume the condition failed or the operation was not applied**. An appropriate retry/idempotency verification strategy is needed.

## 6. UPDATE: Modifying Regular Columns, Not Primary Key Columns

To change an order's status, you must know the **full row key**:

~~~sql
UPDATE orders_by_customer_month
SET status = ?
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?
  AND created_at = ?
  AND order_id = ?;
~~~

`CqlTemplate`:

~~~java
public boolean updateStatus(
        UUID tenantId, UUID customerId, LocalDate monthBucket,
        Instant createdAt, UUID orderId, String status) {

    return cql.execute(
            """
            UPDATE orders_by_customer_month SET status = ?
            WHERE tenant_id = ? AND customer_id = ?
              AND month_bucket = ? AND created_at = ? AND order_id = ?
            """,
            status, tenantId, customerId, monthBucket, createdAt, orderId);
}
~~~

The order of bind arguments must match the **order of `?` placeholders** in the CQL. In the `UPDATE` example, `status` is the first parameter, whereas in `INSERT` it comes after the key columns. Changing the order can cause type errors or write wrong data that happens to be type-compatible.

### 6.1. UPDATE Also Has Upsert Semantics

An unconditional CQL `UPDATE` can **create a new row** when no row exists at that primary key. Thus, a `true` boolean returned from `execute` **does not mean** “updated an existing row.”

If you need “update status only if the row exists,” you can use:

~~~sql
UPDATE orders_by_customer_month
SET status = ?
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?
  AND created_at = ?
  AND order_id = ?
IF EXISTS;
~~~

`IF EXISTS` is an LWT condition, increasing cost. Performing a `SELECT` before a regular `UPDATE` **does not replace** it, because another writer can modify data between the two operations.

### 6.2. Conditions on Current Values: Compare-and-Set

If business rules only permit `NEW → PAID`:

~~~sql
UPDATE orders_by_customer_month
SET status = 'PAID'
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?
  AND created_at = ?
  AND order_id = ?
IF status = 'NEW';
~~~

LWT compares the existing status before applying the mutation. If the condition is false, the operation is **not applied**. The application must distinguish `false` from an exception; if the current status is needed, conditional results can be inspected via the driver/CQL using the appropriate API.

Note: the condition on `status` here is an **LWT condition when the entire primary key is already known**, not a `SELECT WHERE status = ...` scanning the whole table.

### 6.3. Do Not Modify Key Components with UPDATE

You cannot use:

~~~sql
-- Wrong idea: created_at is a clustering column belonging to the primary key.
UPDATE orders_by_customer_month
SET created_at = ?
WHERE tenant_id = ? AND customer_id = ?
  AND month_bucket = ? AND created_at = ? AND order_id = ?;
~~~

Changing `created_at`, `order_id`, or `month_bucket` means **changing the primary key**. You must write the row at the new key and then handle the row at the old key, with synchronization, retry, and reconciliation policies. If you frequently need to sort by a changing “updated at” timestamp, consider **another access table** instead of constantly moving rows.

## 7. DELETE: Deleting the Exact Row, Column, or Partition

To delete **one row**:

~~~sql
DELETE FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?
  AND created_at = ?
  AND order_id = ?;
~~~

`CqlTemplate`:

~~~java
public boolean deleteExact(
        UUID tenantId, UUID customerId, LocalDate monthBucket,
        Instant createdAt, UUID orderId) {

    return cql.execute(
            """
            DELETE FROM orders_by_customer_month
            WHERE tenant_id = ? AND customer_id = ?
              AND month_bucket = ? AND created_at = ? AND order_id = ?
            """,
            tenantId, customerId, monthBucket, createdAt, orderId);
}
~~~

Cassandra writes a **tombstone** to represent deletion, because data can exist across multiple replicas and SSTables. A successful `DELETE` does not mean “physical disk space was immediately freed.”

### 7.1. Deleting a Regular Column

~~~sql
DELETE total_amount FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?
  AND created_at = ?
  AND order_id = ?;
~~~

This operation only deletes the `total_amount` column value of the identified row; other regular columns like `status` are not deleted by that statement. On the read path, `total_amount` can become `null`, so DTOs and business logic must properly handle missing data.

### 7.2. Deleting an Entire Partition Is a Different Operation

~~~sql
-- WARNING: deletes all rows for a customer in the month.
DELETE FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?;
~~~

Because only the **partition key** is supplied, this statement does not delete just one order—it marks **the entire corresponding partition** for deletion. This may fit retention cleanup workflows, but is especially dangerous if the API was intended to delete a single order.

To prevent mistakes, give DAO methods clear names like `deleteExactOrder(...)` and do not use an ambiguous `deleteByCustomer(...)` for both intentions.

### 7.3. DELETE Does Not Default to Counting Deleted Rows

A successful unconditional `execute("DELETE ...", args)` **does not confirm** that a row previously existed. If business logic needs “delete if present” with applied semantics, use LWT `DELETE ... IF EXISTS` with the full key, weighing the cost.

Deletes leave tombstones until compaction and garbage collection rules apply; repeated deletes/updates can increase read overhead. Exercise care with TTLs, temporarily inconsistent replica data, and retention policies.

## 8. Summary: Same Key Across SELECT, INSERT, UPDATE, and DELETE

| Statement | Minimum Key Condition for the Lesson Scenario | Meaning |
|---|---|---|
| `SELECT` order list | Full `tenant_id, customer_id, month_bucket` | Reads multiple rows within a partition |
| `SELECT` single order | All five primary key columns | Finds an exact single row |
| `INSERT` single order | Values for all five key columns | Identifies the row to write |
| `UPDATE` single order status | `WHERE` with all five key columns | Modifies regular columns of an identified row |
| `DELETE` single order | `WHERE` with all five key columns | Deletes an exact single row |
| `DELETE` entire customer month | Only the three partition key columns | Deletes the entire partition, **not** just one order |

The difference between a list `SELECT` and a single-row `UPDATE`/`DELETE` is a core point: **multi-row read paths need the partition**, whereas **single-row mutations need the entire primary key**. Do not mechanically assume “knowing the customer ID is enough” when the actual primary key also includes tenant, month, timestamp, and order ID.

### 8.1. Why Might an orderId Alone Not Be Enough?

Suppose the client only sends:

~~~text
PATCH /orders/{orderId}/status
~~~

With `orders_by_customer_month`, having only `orderId` does not identify the partition. A dedicated lookup path could be:

~~~sql
CREATE TABLE order_locator_by_id (
    order_id uuid PRIMARY KEY,
    tenant_id uuid,
    customer_id uuid,
    month_bucket date,
    created_at timestamp
);
~~~

The application queries `order_locator_by_id` to find the **full key**, and then updates `orders_by_customer_month`. However, this is an **additional projection table**: data must be maintained across two tables, handling late events, partial write failures, and tenant authorization; multiple tables do not form an automatic ACID transaction.

If `order_id` is only unique within each tenant, design the locator keyed by `(tenant_id, order_id)` instead of assuming globally unique IDs. The goal is not to create extra tables out of habit, but to serve a product query with defined frequency and SLAs.

## 9. Prepared Statements and Safe Binding

With `CqlTemplate`:

~~~java
cql.execute(
        "UPDATE orders_by_customer_month SET status = ? " +
        "WHERE tenant_id = ? AND customer_id = ? " +
        "AND month_bucket = ? AND created_at = ? AND order_id = ?",
        status, tenantId, customerId, monthBucket, createdAt, orderId);
~~~

`execute(String, Object...)` prepares the statement and binds the values. Similarly, `query(String, RowMapper<T>, Object...)` executes with bound parameters. This avoids concatenating user-supplied values directly into CQL strings.

**You cannot bind table names or column names in place of regular CQL identifiers.** Do not expose an API allowing clients to pass `tableName`, `columnName`, or `ORDER BY` and interpolate them directly into statements. Structural parts must be resolved via a **trusted allowlist** in the application, while data values in `WHERE`/`SET` must be bound.

When a query is invoked very frequently and you want fine-grained control over prepared statement lifecycle or detailed settings, you can use the driver:

~~~java
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class OrderStatusStatement {
    private final CqlSession session;
    private final PreparedStatement update;

    public OrderStatusStatement(CqlSession session) {
        this.session = session;
        this.update = session.prepare(
                "UPDATE orders_by_customer_month SET status = ? " +
                "WHERE tenant_id = ? AND customer_id = ? " +
                "AND month_bucket = ? AND created_at = ? AND order_id = ?");
    }

    // Create and reuse PreparedStatement, binding on each invocation.
}
~~~

In the example, the `update` and `session` fields are intended for subsequent DAO methods; the snippet highlights **prepare once, bind many times**. `CqlTemplate` is well suited when you want Spring to manage execution, mapping, and exception translation, whereas `CqlSession` allows configuring a `BoundStatement` in detail.

## 10. Consistency, Retries, and TTL for Write/Delete Operations

### 10.1. Consistency Level Is Not Determined by SELECT/UPDATE Syntax

`LOCAL_ONE`, `LOCAL_QUORUM`, and other levels specify replica acknowledgment requirements based on keyspace replication and topology. With RF=3 in the local datacenter, `LOCAL_QUORUM` typically requires two replicas to respond. However:

- `LOCAL_QUORUM` cannot fix a `WHERE` clause missing the partition key.
- `LOCAL_QUORUM` on a single mutation does not turn two projection tables into an ACID transaction.
- Consistency levels should be chosen according to SLAs, fault tolerance, business requirements, and actual cluster configuration.

`CqlTemplate` can use appropriate defaults or driver-supplied statements with explicit consistency. When you need statement-specific timeouts, fetch size, or idempotency flags, check the Spring Data / Java Driver API for your version.

### 10.2. Retries Must Preserve Keys and Semantics

After a timeout, the client may not know whether the mutation was applied. With an `INSERT`/upsert sharing the exact same full primary key and data, retries are usually easier to handle than operations generating new IDs each time. Still, retries must consider:

- **Idempotency** of the operation (e.g., counter increments or list appends behave differently from setting a value).
- **Update ordering**: a late-arriving operation must not revert business state to an older value if monotonic progression is required.
- **LWT**: a timeout can leave the outcome unknown, requiring verification or reapplication via an idempotency key/workflow.
- **Cluster load**: simultaneous retries can trigger request storms; use backoff, concurrency limits, and observability.

### 10.3. TTL on Data That Should Self-Expire

CQL allows TTL on write operations:

~~~sql
INSERT INTO orders_by_customer_month (
    tenant_id, customer_id, month_bucket,
    created_at, order_id, status, total_amount
) VALUES (?, ?, ?, ?, ?, ?, ?)
USING TTL 86400;
~~~

The 86,400-second example is only appropriate when business rules **genuinely want data written by this statement to expire after one day**. Do not set arbitrary TTLs on orders meant for long-term retention. TTL applies per Cassandra's cell/mutation rules; upon expiration, tombstones may be produced. Updating one column at a different time with a different TTL can give columns different lifecycles.

## 11. Paging and LIMIT: Avoiding Unbounded Reads

`CqlTemplate.query(...)` is convenient for mapping a **small bounded** set of rows. If the application needs to read many orders in a partition, do not use:

~~~java
// Unsuitable if the query can return a very large dataset.
List<OrderSummary> all =
        cql.query("SELECT * FROM orders_by_customer_month", ORDER_MAPPER);
~~~

Besides lacking a partition key, this query forces the application to process an unbounded dataset. Instead:

1. Lock down the `WHERE` clause with the **full partition key**.
2. Use `LIMIT` for APIs needing only the first few rows.
3. For long lists with a “load more” button, use Cassandra/driver **paging state** or Spring Data's appropriate paging API.
4. Do not use an `OFFSET 100000` pattern or load all rows and paginate in memory.

Example controlling `page size` at the Java Driver level:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

PreparedStatement ps = session.prepare(
        "SELECT order_id, created_at, status, total_amount " +
        "FROM orders_by_customer_month " +
        "WHERE tenant_id = ? AND customer_id = ? AND month_bucket = ?");

BoundStatement bs = ps.bind(tenantId, customerId, monthBucket)
        .setPageSize(20);

ResultSet rs = session.execute(bs);
// The driver can automatically fetch more pages when iterating ResultSet.
// To build a page-by-page cursor API, manage paging state properly
// instead of iterating the entire ResultSet and assuming there are only 20 rows.
~~~

`setPageSize(20)` controls the number of rows per **individual fetch**, **not `LIMIT 20`** total rows. When iterating `ResultSet` synchronously, the driver can automatically fetch subsequent pages. To build an API where “each request returns one page,” use the paging/driver API according to its exact semantics and manage the cursor after the consumed page; do not just set page size and `forEach` over the entire `ResultSet`.

Paging state is tied to a compatible statement, condition, and parameters. Do not reuse customer C / month 11's paging state for another customer or month. If multi-month history is needed, the application must manage cursors/result sets across **multiple partitions** and merge ordering, rather than getting a free global cursor.

## 12. Testing CRUD and Verifying Results

Once you have a test Cassandra instance, keyspace, and fixture tables, test with real data:

| Scenario | Result to Verify |
|---|---|
| `INSERT` a new row | `SELECT` with the exact full primary key returns the written data |
| Re-write the same key/payload | Does not generate a second row with a different key |
| Retry that deliberately changes `order_id` | Demonstrates the risk of creating duplicate business rows |
| `UPDATE status` with full key | Only the target row changes status |
| `UPDATE` with non-existent key, without `IF EXISTS` | Understand upsert risk; do not misinterpret the boolean |
| `UPDATE ... IF status = 'NEW'` | Applied when status matches; false when it does not |
| `DELETE` with full key | Target row is gone; other orders in the same partition remain |
| `DELETE` with only partition key | Can delete the **entire partition**; test only on isolated test data |
| `SELECT` multiple rows | Clustering order is correct; `LIMIT` and paging behave as expected |
| `null`, TTL, tombstones | Read results reflect data lifecycle, not mistaken for mapping bugs |

### 12.1. Illustrative Integration Test Skeleton

~~~java
@Test
void insertUpdateDeleteOneOrderByFullPrimaryKey() {
    // Given: create tenantId, customerId, monthBucket, createdAt,
    // orderId once; keyspace/test table already exist.

    boolean inserted = writer.insertOrder(
            tenantId, customerId, monthBucket,
            createdAt, orderId, "NEW", new BigDecimal("125000.00"));
    assertTrue(inserted);

    OrderSummary found = reader.findExact(
            tenantId, customerId, monthBucket,
            createdAt, orderId).orElseThrow();
    assertEquals("NEW", found.status());

    assertTrue(writer.updateStatus(
            tenantId, customerId, monthBucket,
            createdAt, orderId, "PAID"));
    assertEquals(
            "PAID",
            reader.findExact(tenantId, customerId, monthBucket,
                    createdAt, orderId).orElseThrow().status());

    assertTrue(writer.deleteExact(
            tenantId, customerId, monthBucket, createdAt, orderId));
    assertTrue(reader.findExact(
            tenantId, customerId, monthBucket,
            createdAt, orderId).isEmpty());
}
~~~

This is a **test skeleton**, not runnable code as-is. To compile, place the methods in the corresponding DAO/service, declare `writer`/`reader`, add JUnit imports, and prepare fixtures in a test environment. It illustrates verifying **post-write values** with `SELECT`, rather than only checking the boolean returned by `execute`.

### 12.2. Cross-Checking Data Directly with CQL

After `INSERT`, you can read via CQL without a mapper:

~~~sql
SELECT tenant_id, customer_id, month_bucket,
       created_at, order_id, status, total_amount
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?
  AND created_at = ?
  AND order_id = ?;
~~~

This helps catch wrong column mapping, `BigDecimal` converted to an approximate type, sub-millisecond `Instant` discrepancies, or mismatches between Java entities and actual CQL data.

In integration tests, avoid using `COUNT(*)` scanning an entire large table as a way to verify a single-row operation. Verify the exact target key and adjacent rows that must be preserved.

## 13. Common Errors and How to Isolate Them

| Symptom | Cause | Resolution |
|---|---|---|
| `SELECT` missing partition key condition | Cannot locate partition on standard path | Supply full key or use a different access table |
| `INSERT` reports missing primary key | A partition/clustering key component is `null` or omitted | Validate all five key fields |
| `INSERT` succeeds without error but replaces data | Cassandra has upsert semantics | Review keys and use `IF NOT EXISTS` when needed |
| `UPDATE` runs even though row did not exist before | Upsert behavior of unconditional `UPDATE` | Use `IF EXISTS` if the requirement is strictly updating existing rows |
| `DELETE` removes multiple orders | Only partition key supplied | Specify full clustering key for single-row deletion |
| `total_amount` column reads back as `null` | Never written, deleted, or TTL expired | Verify data lifecycle and nullable policy |
| `execute` returns `true` but affected row count is unknown | API does not return relational SQL affected-row-count | Read back data or use LWT for specific conditions |
| Type error binding `UUID/LocalDate/Instant` | Wrong parameter order or incompatible Java/CQL type | Match every `?` against the schema |
| `queryForObject` throws error when no row exists | API expects strictly one row | Choose `query` + `Optional` for not-found cases |
| Query is slow despite `LIMIT` | Hot/large partition or filtering outside key path | Measure partitions/tombstones, consider bucketing and read models |
| Rows “disappear” after some time | TTL or deletes creating tombstones | Check TTL/schema/policy rather than blaming RowMapper |

If the driver cannot reach contact points, has the wrong local datacenter, or the keyspace does not exist yet, fixing `SELECT`/DAO code will not help. Separate **connection**, **schema**, **keyed CQL**, and **mapping** issues to diagnose accurately.

## 14. Practice Exercise

A delivery system has the following API:

~~~text
GET    /packages/{packageId}/events?day=2026-11-25&limit=50
POST   /packages/{packageId}/events
PATCH  /packages/{packageId}/events/{eventId}
DELETE /packages/{packageId}/events/{eventId}
~~~

Table:

~~~sql
CREATE TABLE package_events_by_day (
    package_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    notes text,
    PRIMARY KEY ((package_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
~~~

**Requirements:**

1. Write a `SELECT` returning the 50 newest events of the day using the full partition key.
2. Write an `INSERT` with full `package_id, event_day, occurred_at, event_id`; ensure `event_id` and `occurred_at` remain unchanged across retries.
3. Write an `UPDATE` modifying only `notes` for one event, requiring the full primary key.
4. Write a `DELETE` for one specific event, avoiding deleting the entire partition.
5. Explain why `eventId` in the `PATCH/DELETE` route is not enough to find the row when `event_day` and `occurred_at` are missing.
6. Add a locator table by event ID if lookup by ID is common, describing the projection maintenance cost and access permission checks.

**Reference CQL Solution:**

~~~sql
-- 1. SELECT list within one partition.
SELECT occurred_at, event_id, event_type, notes
FROM package_events_by_day
WHERE package_id = ? AND event_day = ?
LIMIT 50;

-- 2. INSERT an event with the full primary key.
INSERT INTO package_events_by_day (
    package_id, event_day, occurred_at, event_id, event_type, notes
) VALUES (?, ?, ?, ?, ?, ?);

-- 3. UPDATE a regular column of a single event.
UPDATE package_events_by_day SET notes = ?
WHERE package_id = ? AND event_day = ?
  AND occurred_at = ? AND event_id = ?;

-- 4. DELETE exactly one row.
DELETE FROM package_events_by_day
WHERE package_id = ? AND event_day = ?
  AND occurred_at = ? AND event_id = ?;
~~~

### Self-Check Questions

1. How does `CqlTemplate` differ from `CassandraTemplate` in abstraction level and mapping?
2. Why does a list `SELECT` only need the partition key while a single-row `UPDATE` requires all clustering columns?
3. Does `INSERT` with the same full primary key report a duplicate error by default?
4. Is the `boolean` return value of `execute` equivalent to relational SQL's affected-row-count?
5. When is `UPDATE ... IF EXISTS` used, and what is its main cost?
6. What does a `DELETE` containing only `package_id` and `event_day` in the example table delete?
7. Why must values be bound with `?` instead of concatenating `customerId` directly into the CQL string?
8. Does `setPageSize(20)` force the driver to return only 20 rows across the entire ResultSet?
9. Does choosing `LOCAL_QUORUM` automatically guarantee atomic updates across two projection tables?

**Short Answers:** (1) CqlTemplate executes and maps CQL directly, while CassandraTemplate relies on entity mapping; (2) reading a partition differs from mutating a single exact row; (3) no, upsert; (4) no; (5) when you want to update only an existing row, using LWT; (6) the entire day's partition for that package; (7) safety and type-safe binding; (8) no, the driver can fetch additional pages; (9) no.

## 15. Checklist Before Implementing CQL CRUD

- [ ] Clearly understand the table's **partition key** and **clustering columns**, without guessing from column names like `id`.
- [ ] List `SELECT` provides the full partition key and bounds row count.
- [ ] Single-row `SELECT`, single-row `UPDATE`, and single-row `DELETE` use the full primary key.
- [ ] `INSERT` includes all key fields, with business IDs and timestamps stable across retries.
- [ ] Understand unconditional `INSERT`/`UPDATE` are upserts; do not assume duplicate checking by default.
- [ ] Use `IF NOT EXISTS`/`IF EXISTS`/CAS deliberately and evaluate LWT costs.
- [ ] Do not confuse `execute`'s boolean return with affected row count.
- [ ] Bind values using `?` parameters, and allowlist table/column names if structural selection exists.
- [ ] Do not use `ALLOW FILTERING` to mask queries with missing partition keys.
- [ ] Check for accidental whole-partition deletion and tombstone risk when running `DELETE`.
- [ ] Use paging state for long lists; do not confuse fetch size with total limit.
- [ ] Choose consistency, TTL, retry, and timeout settings based on replication and business constraints.
- [ ] Verify results by reading back with CQL and integration tests, including race condition tests.
- [ ] Measure p95/p99 latency, hot partitions, tombstones, page counts, and write amplification on representative data.

## References

- [Spring Data Cassandra — CQL Template API](https://docs.spring.io/spring-data/cassandra/reference/cassandra/cql-template.html).
- [Spring Data Cassandra — Prepared Statements](https://docs.spring.io/spring-data/cassandra/reference/cassandra/prepared-statements.html).
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html).
- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/cassandra/object-mapping.html).
- [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/dml.html).
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/index.html).
