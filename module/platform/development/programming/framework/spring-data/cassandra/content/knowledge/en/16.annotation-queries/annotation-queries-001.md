# Declaring Explicit CQL on Repository Methods

**Spring Data Cassandra** lets you write repository methods using derived method names, such as `findByCustomerIdAndOrderMonth(...)`. However, not every business query can be clearly expressed through a method name: some queries restrict a time range, select a specific list of columns, follow a clustering order, or need to optimize CQL for a designed access pattern.

The **`@Query`** annotation in the `org.springframework.data.cassandra.repository` package lets you place **explicit CQL directly on a repository method**, so Spring Data binds parameters from the Java method and maps the returned results. This is a direct query declaration mechanism; **it is not JPQL/JPA Query**, does not use an entity name as a table name if that table does not exist in CQL, and does not automatically create indexes or alter Apache Cassandra's query rules.

Within the **SPRING_DATA_CASSANDRA** module, this topic bridges entity mapping, repositories, `CassandraTemplate`, bind parameters, and query-driven table design. A good `@Query` must solve two concerns at once: **correct Java/Spring Data API usage** and **correct CQL/partition keys on a distributed data store**.

> The examples follow Spring Data Cassandra **4.5.x**, an Apache Cassandra version supporting the corresponding standard CQL, and Java 17+. If your project uses different versions, verify the actual APIs and dependencies.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Choose the right **`@Query`** from **Spring Data Cassandra** and distinguish it from JPA's `@Query`.
2. Write explicit CQL `SELECT` statements on repository methods and bind parameters with `?0`, `?1`.
3. Design methods returning `List<T>`, `Optional<T>`, or `Slice<T>` according to the expected result cardinality.
4. Write queries that read within a single **partition** and filter on **clustering columns**, without misusing `ALLOW FILTERING`.
5. Distinguish between explicit queries, derived queries, `CassandraTemplate`, and `CqlSession`.
6. Understand how to use `@Consistency`, `QueryOptions`, and `@Query(idempotent = ...)` when appropriate.
7. Verify CQL queries via `cqlsh` and integration tests, handling column name, marker, mapping, and performance issues.
8. Explain why `@Query` does not replace partition-aware data modeling, consistency, or paging.

## 2. Context: An Application Reading Orders by Customer and Month

Suppose an e-commerce application needs two APIs:

- **List:** fetch up to the 20 most recent orders for a customer in a given month.
- **Time range:** fetch orders for the same customer/month within a specific time interval.

Both queries know `customer_id` and `order_month`. Because Cassandra routes data by partition key, we intentionally choose a composite partition key `(customer_id, order_month)` and clustering columns `created_at`, `order_id`.

### 2.1. CQL Schema

Run this in `cqlsh` in your **dedicated practice environment**:

```sql
CREATE KEYSPACE IF NOT EXISTS sdc_query_lab
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS sdc_query_lab.orders_by_customer_month (
    customer_id uuid,
    order_month text,
    created_at timestamp,
    order_id uuid,
    status text,
    total decimal,
    PRIMARY KEY (
        (customer_id, order_month),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

`SimpleStrategy` with RF=1 is only for a single-node lab; multi-datacenter production clusters typically require `NetworkTopologyStrategy` along with a separately evaluated replication/consistency strategy.

Inspect the table structure:

```sql
DESCRIBE TABLE sdc_query_lab.orders_by_customer_month;
```

| Column | CQL Type | Role |
|---|---|---|
| `customer_id` | `uuid` | Partition key, part 1 |
| `order_month` | `text` | Partition key, part 2 |
| `created_at` | `timestamp` | First clustering column, descending |
| `order_id` | `uuid` | Second clustering column, ascending |
| `status` | `text` | Regular column |
| `total` | `decimal` | Regular column |

The **full primary key** is `((customer_id, order_month), created_at, order_id)`. A customer's orders across multiple months belong to different partitions. Two orders with the same `created_at` are still distinct as long as `order_id` differs.

### 2.2. Sample Data to Verify Queries

```sql
INSERT INTO sdc_query_lab.orders_by_customer_month
(customer_id, order_month, created_at, order_id, status, total)
VALUES (
  11111111-1111-1111-1111-111111111111,
  '2026-11',
  '2026-11-25T09:30:00Z',
  00000000-0000-0000-0000-000000000001,
  'PAID',
  150000.00
);

INSERT INTO sdc_query_lab.orders_by_customer_month
(customer_id, order_month, created_at, order_id, status, total)
VALUES (
  11111111-1111-1111-1111-111111111111,
  '2026-11',
  '2026-11-24T07:15:00Z',
  00000000-0000-0000-0000-000000000002,
  'CREATED',
  99000.00
);

INSERT INTO sdc_query_lab.orders_by_customer_month
(customer_id, order_month, created_at, order_id, status, total)
VALUES (
  11111111-1111-1111-1111-111111111111,
  '2026-11',
  '2026-11-12T12:00:00Z',
  00000000-0000-0000-0000-000000000003,
  'SHIPPED',
  350000.00
);

INSERT INTO sdc_query_lab.orders_by_customer_month
(customer_id, order_month, created_at, order_id, status, total)
VALUES (
  11111111-1111-1111-1111-111111111111,
  '2026-10',
  '2026-10-28T09:00:00Z',
  00000000-0000-0000-0000-000000000004,
  'PAID',
  250000.00
);

INSERT INTO sdc_query_lab.orders_by_customer_month
(customer_id, order_month, created_at, order_id, status, total)
VALUES (
  22222222-2222-2222-2222-222222222222,
  '2026-11',
  '2026-11-25T11:00:00Z',
  00000000-0000-0000-0000-000000000005,
  'PAID',
  75000.00
);
```

When querying with `customer_id = 1111...` and `order_month = '2026-11'`, you expect to read **3 rows**, ordered by `created_at` from newest to oldest. An `INSERT` in Cassandra behaves as an upsert; re-running with the same primary key does not create a duplicate row.

### 2.3. Test the Raw Query Before Writing Java

```sql
SELECT customer_id, order_month, created_at, order_id, status, total
FROM sdc_query_lab.orders_by_customer_month
WHERE customer_id = 11111111-1111-1111-1111-111111111111
  AND order_month = '2026-11'
LIMIT 20;
```

Within a partition, results follow the declared clustering order (newest to oldest). There is no need to sort the entire dataset in Java before applying `limit(20)`.

Example fetching only orders from November 20 onward:

```sql
SELECT customer_id, order_month, created_at, order_id, status, total
FROM sdc_query_lab.orders_by_customer_month
WHERE customer_id = 11111111-1111-1111-1111-111111111111
  AND order_month = '2026-11'
  AND created_at >= '2026-11-20T00:00:00Z'
  AND created_at <  '2026-12-01T00:00:00Z'
LIMIT 50;
```

Expected result: 2 rows from November 24 and November 25. This query is valid because `created_at` is the first clustering column and both partition key components are specified.

## 3. Mapping the Entity to Match the Schema

`@Query` returns CQL rows; Spring Data needs metadata to convert each row into an entity. Because the primary key has multiple components, we use `@PrimaryKeyClass` and `@PrimaryKeyColumn`.

### 3.1. OrderKey.java

```java
import java.io.Serializable;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class OrderKey implements Serializable {

    @PrimaryKeyColumn(
        name = "customer_id",
        ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private UUID customerId;

    @PrimaryKeyColumn(
        name = "order_month",
        ordinal = 1,
        type = PrimaryKeyType.PARTITIONED
    )
    private String orderMonth;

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

    public OrderKey() {}

    public OrderKey(
        UUID customerId, String orderMonth,
        Instant createdAt, UUID orderId
    ) {
        this.customerId = customerId;
        this.orderMonth = orderMonth;
        this.createdAt = createdAt;
        this.orderId = orderId;
    }

    public UUID getCustomerId() { return customerId; }
    public void setCustomerId(UUID value) { this.customerId = value; }

    public String getOrderMonth() { return orderMonth; }
    public void setOrderMonth(String value) { this.orderMonth = value; }

    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant value) { this.createdAt = value; }

    public UUID getOrderId() { return orderId; }
    public void setOrderId(UUID value) { this.orderId = value; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof OrderKey key)) return false;

        return Objects.equals(customerId, key.customerId)
            && Objects.equals(orderMonth, key.orderMonth)
            && Objects.equals(createdAt, key.createdAt)
            && Objects.equals(orderId, key.orderId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(customerId, orderMonth, createdAt, orderId);
    }
}
```

Using both `ordinal` and `type` defines each key component, its position, and its role in the primary key. `Instant` maps to CQL `timestamp`; `UUID` maps to `uuid`.

### 3.2. OrderByCustomerMonth.java

```java
import java.math.BigDecimal;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_customer_month")
public class OrderByCustomerMonth {

    @PrimaryKey
    private OrderKey key;

    @Column("status")
    private String status;

    @Column("total")
    private BigDecimal total;

    public OrderByCustomerMonth() {}

    public OrderKey getKey() { return key; }
    public void setKey(OrderKey value) { this.key = value; }

    public String getStatus() { return status; }
    public void setStatus(String value) { this.status = value; }

    public BigDecimal getTotal() { return total; }
    public void setTotal(BigDecimal value) { this.total = value; }
}
```

The examples assume `CqlSession` uses `sdc_query_lab` as the default keyspace. When using Spring Boot 3.x with corresponding configuration:

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: datacenter1
    keyspace-name: sdc_query_lab
```

`datacenter1` is only an example for a lab cluster. Check the actual datacenter name using `SELECT data_center FROM system.local;` and update accordingly.

**Scope of mapping:** `@PrimaryKey` in Java does not automatically turn a query without a `WHERE` clause into a partition-aware query. Spring Data only maps the result structure and assists in building statements; access patterns are still governed by CQL.

## 4. Writing Your First @Query Method

Create the repository interface:

```java
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface OrderRepository
        extends CassandraRepository<OrderByCustomerMonth, OrderKey> {

    @Query("""
        SELECT customer_id, order_month, created_at, order_id, status, total
        FROM orders_by_customer_month
        WHERE customer_id = ?0
          AND order_month = ?1
        LIMIT 20
        """)
    List<OrderByCustomerMonth> latestInMonth(
        UUID customerId,
        String orderMonth
    );
}
```

Explanation of each part:

- `@Query` is `org.springframework.data.cassandra.repository.Query`.
- The annotation value is **valid CQL3**, not JPQL/HQL; `FROM orders_by_customer_month` is the actual table name.
- `?0` references the **first parameter of the repository method** (`customerId`), indexed from **0**.
- `?1` references the second parameter (`orderMonth`).
- `List<OrderByCustomerMonth>` instructs Spring Data to convert the returned rows into entities via its mapping metadata.
- `LIMIT 20` caps the result count according to the UI requirement; it does not establish a global ordering across partitions.
- The query specifies the **complete composite partition key**, so it reads only one logical partition; this is the main reason it fits Cassandra well.

**Important:** Java text blocks `""" ... """` are supported since Java 15 and are valid constant strings for annotation values. If your project uses an older Java version, write the string on one line or concatenate compile-time string **constants**; never concatenate request values into the annotation.

### 4.1. Calling the Repository from a Service

```java
import java.util.List;
import java.util.UUID;

import org.springframework.stereotype.Service;

@Service
public class OrderHistoryService {

    private final OrderRepository repository;

    public OrderHistoryService(OrderRepository repository) {
        this.repository = repository;
    }

    public List<OrderByCustomerMonth> latestInMonth(
        UUID customerId, String orderMonth
    ) {
        return repository.latestInMonth(customerId, orderMonth);
    }
}
```

Here, Spring Data generates the repository implementation, handles parameter binding, executes the CQL, and maps the rows. You do not need to write a custom implementation class just to run this `SELECT` statement.

### 4.2. How Does @Query Differ from Method Name Derivation?

The same requirement can be expressed with a derived method name such as:

```java
List<OrderByCustomerMonth>
    findByKeyCustomerIdAndKeyOrderMonth(UUID customerId, String orderMonth);
```

However, with a composite key nested inside `OrderKey`, the method name can become long and does not clearly show `LIMIT` or the selected column list. Use `@Query` when you want to **see the exact CQL** the application sends.

Comparison table:

| Aspect | Derived Method | Explicit CQL `@Query` |
|---|---|---|
| Simple query by entity property | Concise | Can be more verbose than necessary |
| Specifying returned columns | Depends on mapping/projection | Written directly in `SELECT` |
| Multiple clustering conditions | Method name can grow long | CQL is easy to read and inspect |
| Specific CQL/index/ANN syntax | May not be expressible | Explicit control, subject to repository and server support |
| Performance | Depends on generated CQL | Also depends on the written CQL, not automatically faster |
| Schema refactoring | Can rely on property names | Must audit hardcoded CQL strings |
| Partition key constraint | Still required | Still required |

Do not write `@Query` solely under the assumption that "raw queries are always faster." First evaluate the **access pattern** and the actual CQL statement.

## 5. Parameter Binding: ?0, ?1 vs. Java Driver's ?

### 5.1. Positional Parameter Binding

In Spring Data Cassandra `@Query`, placeholders use the form **`?0`, `?1`, `?2`...**:

```java
@Query("""
    SELECT *
    FROM orders_by_customer_month
    WHERE customer_id = ?0
      AND order_month = ?1
      AND created_at >= ?2
      AND created_at < ?3
    LIMIT 50
    """)
List<OrderByCustomerMonth> findWithinTimeRange(
    UUID customerId,
    String orderMonth,
    Instant fromInclusive,
    Instant toExclusive
);
```

You need to import `java.time.Instant` and `java.util.UUID`/`List` as in the earlier example. The indices map as follows:

| Spring Data Marker | Java Parameter | CQL Data Type |
|---|---|---|
| `?0` | `customerId` | `uuid` |
| `?1` | `orderMonth` | `text` |
| `?2` | `fromInclusive` | `timestamp` |
| `?3` | `toExclusive` | `timestamp` |

**Order matters:** If you swap two `Instant` parameters of the same type without updating the markers, the CQL remains type-valid but returns wrong results. Write an integration test with distinct boundary timestamps to catch this.

### 5.2. Distinguishing Three Familiar Marker Types

| Context | Example | Handled By |
|---|---|---|
| Repository `@Query` | `?0`, `?1` | Spring Data maps to method arguments |
| Java driver prepared statement | `?` or `:customer_id` | Java driver binds values into the CQL statement |
| CQL with literals in `cqlsh` | `customer_id = 1111...` | Cassandra parser reads the written literal |

Do not copy `?0` directly into `cqlsh` expecting Cassandra to treat it as a UUID. `?0` is **Spring Data-layer syntax**, not a CQL literal for `cqlsh`.

### 5.3. Parameter Binding Prevents Dangerous String Concatenation

Do not write code like:

```java
// DO NOT DO THIS: user-supplied data directly alters the CQL query.
String unsafe = "SELECT * FROM orders_by_customer_month " +
    "WHERE customer_id = " + customerId +
    " AND order_month = '" + orderMonth + "'";
```

With `@Query("... WHERE customer_id = ?0 AND order_month = ?1")`, values are bound safely without manual quote escaping and cannot be interpreted as column names or CQL syntax.

Bind markers **cannot replace identifiers**. The following example is invalid:

```sql
SELECT * FROM ? WHERE customer_id = ?;
```

If you need to select different tables or query shapes dynamically by business logic, use a predefined **query-shape allowlist**—never let clients pass arbitrary table/column names or raw CQL.

### 5.4. What About Named Arguments?

The Java driver supports named bind markers (`:name`), whereas Spring Data repository `@Query` is explicitly documented in Cassandra 4.5 JavaDoc with **`?0`, `?1`...**. Parameter naming mechanisms and `@Param` can differ across Spring Data modules/versions and should not be copied verbatim from Spring Data JPA examples without verification.

**Safe practice within this lesson's scope:** use the explicitly supported `?0`, `?1` placeholders and verify indices whenever you refactor a method signature.

## 6. Querying with Clustering Column Conditions

Time-range queries are common for order histories, logs, or IoT data. Since `created_at` is the first clustering column, you can add range conditions:

```java
@Query("""
    SELECT customer_id, order_month, created_at, order_id, status, total
    FROM orders_by_customer_month
    WHERE customer_id = ?0
      AND order_month = ?1
      AND created_at >= ?2
      AND created_at < ?3
    LIMIT 50
    """)
List<OrderByCustomerMonth> inInterval(
    UUID customerId,
    String month,
    Instant start,
    Instant endExclusive
);
```

Key rules to remember:

1. Provide the complete **partition key** so Cassandra can route the read.
2. Clustering restrictions must follow the order and syntax supported by Cassandra.
3. `LIMIT 50` caps the number of returned rows; it does not impose a fixed bound on total read cost in every scenario.
4. `created_at` should use `Instant` in Java to avoid time-zone ambiguity; `order_month` must be computed consistently according to the application's bucketing rules.
5. If a query spans multiple months, read multiple partitions/buckets and merge results in a controlled manner; do not assume a cluster-wide `ORDER BY`.

**Validation at the service layer:**

```java
public List<OrderByCustomerMonth> loadInterval(
    UUID customerId, String month, Instant start, Instant endExclusive
) {
    if (customerId == null || month == null ||
        start == null || endExclusive == null) {
        throw new IllegalArgumentException("Missing query parameters");
    }
    if (!start.isBefore(endExclusive)) {
        throw new IllegalArgumentException("Invalid time range");
    }
    return repository.inInterval(customerId, month, start, endExclusive);
}
```

Note: this is a method fragment placed in a service with `repository` injected as in section 4.1; the example focuses on validation rather than repeating a full service class.

## 7. Choosing a Return Type: List, Optional, and Slice

The return type tells Spring Data how to process results, but **it cannot fix a query that violates the data model**.

### 7.1. List<T> for a Clearly Bounded Set of Rows

```java
@Query("""
    SELECT customer_id, order_month, created_at, order_id, status, total
    FROM orders_by_customer_month
    WHERE customer_id = ?0 AND order_month = ?1
    LIMIT 20
    """)
List<OrderByCustomerMonth> recent(UUID customerId, String month);
```

Suitable when the screen only needs a small list. Without a limit on a very large partition, `List` can cause the application to materialize many entities onto the heap, even though the driver fetches results in pages.

### 7.2. Optional<T> for Queries Guaranteed to Return at Most One Row

For a detail table keyed by ID:

```sql
CREATE TABLE IF NOT EXISTS sdc_query_lab.orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    status text,
    total decimal
);
```

The entity for `orders_by_id` will have `@PrimaryKey("order_id")` and `@Column` fields for the remaining columns. If the entity is named `OrderById`, its repository can declare:

```java
@Query("""
    SELECT order_id, customer_id, status, total
    FROM orders_by_id
    WHERE order_id = ?0
    """)
Optional<OrderById> lookup(UUID orderId);
```

This is an example of a **method in a separate repository for the `OrderById` entity**, not placed in `OrderRepository` for `orders_by_customer_month`. `Optional.empty()` represents no matching row found.

If a query can return multiple rows, declaring `Optional<T>` is not a safe guarantee of "take the first row." The framework may throw a non-unique result error; fix the CQL/bounds and ensure an appropriate key rather than arbitrarily narrowing the return type.

For direct lookups by `PRIMARY KEY`, `repository.findById(orderId)` is usually simpler and requires no `@Query`.

### 7.3. Slice<T> and CassandraPageRequest When Paging Is Needed

Spring Data Cassandra allows repository query methods to accept a `Pageable` and return a `Slice<T>`. Cassandra uses a **paging state** to move forward rather than providing random offsets like relational SQL.

Example in `OrderRepository`:

```java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

@Query("""
    SELECT customer_id, order_month, created_at, order_id, status, total
    FROM orders_by_customer_month
    WHERE customer_id = ?0 AND order_month = ?1
    """)
Slice<OrderByCustomerMonth> pageInMonth(
    UUID customerId, String month, Pageable pageable
);
```

The imports above illustrate the return type; place them at the top of the actual Java repository file.

Calling from a service:

```java
import org.springframework.data.cassandra.core.query.CassandraPageRequest;

Slice<OrderByCustomerMonth> first = repository.pageInMonth(
    customerId, "2026-11", CassandraPageRequest.first(20)
);

if (first.hasNext()) {
    Slice<OrderByCustomerMonth> second = repository.pageInMonth(
        customerId, "2026-11", first.nextPageable()
    );
}
```

- `Slice` provides the current page's data and whether a next page exists, **without needing a total row count to calculate "total pages."**
- `CassandraPageRequest` carries the paging state needed to advance.
- `PageRequest.of(100, 20)` does not behave like "jump directly to page 101" in Cassandra.
- Do not change `customerId` or `month` while reusing the paging state of the same query series.
- Paging a query **scoped to a single partition** is very different from paginating to scan `SELECT * FROM table` across the entire cluster.

**Note:** if you need a fixed top 20, `LIMIT 20` with `List` is sufficient. If clients need to browse multiple pages, use `Slice`/paging state and avoid mixing incompatible limits without verifying framework behavior.

## 8. SELECT * or an Explicit Column List?

`@Query` lets you control the list of returned columns. Writing it explicitly:

```sql
SELECT customer_id, order_month, created_at, order_id, status, total
FROM orders_by_customer_month
WHERE customer_id = ?0 AND order_month = ?1;
```

makes the schema contract clear. Still, pay attention to **entity mapping**:

- `OrderByCustomerMonth` has an `OrderKey` with four key columns. If you want to map into a full entity, return all required key columns and properties.
- When selecting only a subset of columns, unreturned properties may remain `null` or default values in the Java object depending on mapping and constructors.
- A partially loaded entity **should not be blindly saved back** if there is a risk of writing missing columns or turning null fields into unintended mutations.
- If the UI only needs IDs and timestamps, consider a **projection/DTO** compatible with your Spring Data Cassandra version, or use `CassandraTemplate`/`CqlSession` to read a specific projection.

Example query selecting only keys:

```sql
SELECT customer_id, order_month, created_at, order_id
FROM orders_by_customer_month
WHERE customer_id = ?0 AND order_month = ?1
LIMIT 20;
```

This can reduce network payload when `status` and `total` are unnecessary. However, never map a partial entity by default and call `save()` without evaluating the impact.

**Note on schema migration:** if a column is renamed in Cassandra, the CQL string in `@Query` must be updated and integration-tested alongside the mapping. `@Query` does not automatically translate property names like `createdAt` into `created_at` inside literal query strings.

## 9. Controlling Consistency and QueryOptions

### 9.1. @Consistency on Repository Methods

Spring Data Cassandra provides the `@Consistency` annotation to specify a static consistency level for a query method:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import org.springframework.data.cassandra.repository.Consistency;
import org.springframework.data.cassandra.repository.Query;

@Consistency(DefaultConsistencyLevel.LOCAL_QUORUM)
@Query("""
    SELECT customer_id, order_month, created_at, order_id, status, total
    FROM orders_by_customer_month
    WHERE customer_id = ?0 AND order_month = ?1
    LIMIT 20
    """)
List<OrderByCustomerMonth> recentAtLocalQuorum(
    UUID customerId, String month
);
```

**Warning:** `LOCAL_QUORUM` is only meaningful when the replication strategy and number of replicas in the datacenter match it. With a lab RF=1 setup, you cannot infer that this configuration is right for production. Choose a consistency level based on data requirements, availability goals, and cluster topology.

Consistency level **does not reduce the number of partitions read** and does not replace table design. It governs how replicas acknowledge the request, not "enabling an index" or "creating a transaction" for a `SELECT`.

### 9.2. QueryOptions Is a Control Parameter, Not a Bind Value

Spring Data Cassandra 4.5 documentation allows passing a `QueryOptions` parameter to a repository query method. The framework treats it as a **special parameter** applied to the statement rather than `?2` in CQL.

Example declaration:

```java
import org.springframework.data.cassandra.core.cql.QueryOptions;

@Query("""
    SELECT customer_id, order_month, created_at, order_id, status, total
    FROM orders_by_customer_month
    WHERE customer_id = ?0 AND order_month = ?1
    LIMIT 20
    """)
List<OrderByCustomerMonth> recentWithOptions(
    UUID customerId, String month, QueryOptions options
);
```

`QueryOptions` can supply options such as consistency or fetch size depending on version capabilities. **Do not pass `options` as a CQL bind variable**, and do not add a `?2` placeholder for it.

Options passed into the method must be controlled by the application. Allowing unvalidated consistency levels, timeouts, or page sizes straight from an HTTP request can let callers trigger heavy load or unpredictable API behavior.

### 9.3. Idempotence of @Query

The JavaDoc for `org.springframework.data.cassandra.repository.Query` includes an `idempotent` attribute. Example on a read query:

```java
@Query(
    value = """
        SELECT customer_id, order_month, created_at, order_id, status, total
        FROM orders_by_customer_month
        WHERE customer_id = ?0 AND order_month = ?1
        LIMIT 20
        """,
    idempotent = Query.Idempotency.IDEMPOTENT
)
List<OrderByCustomerMonth> recentIdempotent(
    UUID customerId, String month
);
```

This simply **declares the statement's idempotence** so the driver/retry policy can act on it. For `SELECT`, Spring Data already treats queries as idempotent by default; the attribute in the example is illustrative rather than mandatory.

Never mark mutations such as counter increments as idempotent just to let the driver retry more aggressively. Idempotence also does not guarantee identical read results across different timestamps or consistency levels.

## 10. @Query and COUNT/EXISTS: Don't Accidentally Scan the Whole Table

Spring Data Cassandra's `@Query` also supports `count` and `exists` attributes for suitable projections. However, **having an API that returns a count does not mean counting is cheap** in Cassandra.

Example CQL:

```sql
SELECT COUNT(*)
FROM sdc_query_lab.orders_by_customer_month
WHERE customer_id = 11111111-1111-1111-1111-111111111111
  AND order_month = '2026-11';
```

This counts rows within **one partition**. When a partition grows large, it still has to read substantial data to count.

In contrast:

```sql
SELECT COUNT(*) FROM sdc_query_lab.orders_by_customer_month;
```

can scan the entire table. Do not put a table-wide `count()` on every dashboard request just because it is a one-line method.

If you only need to know **whether an order exists by its full key**, use `existsById(...)`/`findById(...)` on a repository with the right key, or a targeted query; there is no need to scan or count every row.

If you want to create a count or existence method using `@Query(count = true)`/`@Query(exists = true)`, consult the exact JavaDoc for your version and verify the generated CQL with tests. Never assume Spring Data will supply a missing partition key.

## 11. Invalid Queries: @Query Cannot Rescue a Bad Access Pattern

The following examples show the boundary between the Java API and CQL rules.

### 11.1. Missing Part of a Composite Partition Key

```java
@Query("""
    SELECT * FROM orders_by_customer_month
    WHERE customer_id = ?0
    """)
List<OrderByCustomerMonth> byCustomerAcrossMonths(UUID customerId);
```

With the schema in section 2, this query **does not specify the full composite partition key**. Cassandra normally rejects it unless an appropriate access path or index exists. Do not add `ALLOW FILTERING` as a default way to build a multi-month customer history API.

Instead:

- Require the client to pass the **month**, or
- Query known monthly buckets sequentially and combine results within bounds, or
- Design an additional read table tailored to the multi-month access pattern.

### 11.2. Filtering on Regular Column status

```java
@Query("""
    SELECT * FROM orders_by_customer_month
    WHERE status = ?0
    """)
List<OrderByCustomerMonth> findAllByStatus(String status);
```

`status` is not part of the primary key and has no index. Using `?0` has completely valid **bind syntax**, yet **does not make the CQL valid** against the schema.

If the business requires "all paid orders across the system," consider a dedicated read model keyed by status and day/tenant bucket, or a properly workload-evaluated index. Avoid wide scan queries in online APIs.

### 11.3. ORDER BY on a Regular Column

```java
@Query("""
    SELECT * FROM orders_by_customer_month
    WHERE customer_id = ?0 AND order_month = ?1
    ORDER BY total DESC
    """)
List<OrderByCustomerMonth> mostExpensiveInMonth(
    UUID customerId, String month
);
```

This is **not a valid ORDER BY** in Cassandra for the current table: `total` is a regular column, not a clustering column. Cassandra does not support arbitrary sorting like relational SQL.

The solution is to design a table specifically for "most expensive orders in a month" with an appropriate clustering/key definition, or sort in the application **after fetching a small, clearly bounded subset** if the business requirements allow it.

### 11.4. Full-Table Query with LIMIT

```sql
SELECT * FROM orders_by_customer_month LIMIT 20;
```

This query may execute, but it does **not return the 20 newest orders across the whole system**. Without a specified partition, Cassandra makes no guarantee of global ordering by `created_at`. `@Query` does not add ordering guarantees that CQL lacks.

## 12. Can @Query Be Used for INSERT/UPDATE/DELETE?

The JavaDoc for `@Query` in Spring Data Cassandra 4.5 describes it as an annotation for **declaring finder queries**. Its clearly supported focus is **SELECT** and count/exists query projections; you should not assume JPA's `@Modifying` patterns apply directly to Cassandra.

For conditional writes, TTLs, batches, LWTs, or complex mutations, use APIs with explicit write semantics:

| Requirement | Suitable API to Start With |
|---|---|
| CRUD by primary key | `CassandraRepository.save/deleteById` |
| Insert/upsert with write options | `CassandraTemplate.insert(entity, InsertOptions)` |
| Update by criteria or entity | `CassandraTemplate.update(...)` |
| Delete by key and options | `CassandraTemplate.delete(...)` |
| Checking `IF NOT EXISTS` or `IF version = ...` | Methods with `InsertOptions`/`UpdateOptions`, or prepared CQL via `CqlSession` |
| Driver-specific CQL hard to express with entity mapping | `CqlSession.prepare(...)` and `BoundStatement` |

**CQL example of a conditional update:**

```sql
UPDATE sdc_query_lab.orders_by_id
SET status = 'PAID'
WHERE order_id = 00000000-0000-0000-0000-000000000001
IF status = 'CREATED';
```

To use this from Java, the `orders_by_id` table must exist with the right key and be executed through an appropriate write API. For conditional mutations, check `wasApplied()`; **false** means the condition was not met, not a timeout. Finder `@Query` does not automatically provide multi-table optimistic locking.

Do not bring `@Modifying` from Spring Data JPA into a Cassandra repository assuming the same execution semantics. Each Spring Data module has its own API and constraints.

## 13. Performance and Consistency Implications

An explicitly written query can be very readable and still perform poorly if it:

- Lacks a partition key and falls back to an unsuitable scan/index path.
- Reads an oversized partition or encounters many tombstones.
- Omits `LIMIT` when the request only needs a few dozen rows.
- Returns full entities when only a couple of small fields are required.
- Uses wide `COUNT(*)` queries to display totals.
- Repeats the same query excessively against a hot key.
- Applies a consistency level or page size unsuitable for the workload.
- Queries across many buckets and collects everything in the JVM before paginating.

You can visualize the flow as follows:

```mermaid
flowchart TD
    A["Repository @Query method"] --> B["Bind parameters + build statement"]
    B --> C{"Does CQL include the full partition key?"}
    C -->|"Yes"| D["Read target partition"]
    C -->|"No"| E["Cassandra rejects or scans broadly<br/>depending on query/index"]
    D --> F["Clustering range + LIMIT"]
    F --> G["Driver returns rows, Spring Data maps entities"]
    E --> H["Review schema/access pattern"]
```

**The first optimization** is not converting every method to `@Query`, but proving that the CQL follows the designed read path.

### 13.1. Verify Consistency Against Reality

If you use `@Consistency(LOCAL_QUORUM)`, evaluate the replica count and replication factor. Consistency does not make `@Query` create an index, nor does it guarantee atomic updates across multiple denormalized tables.

### 13.2. Measure Latency Instead of Guessing

Monitor:

- Latency and timeouts per repository method type.
- Concurrent queries, queries per request, and response sizes.
- Cases of full-table scans or very large partitions.
- Driver metrics: request latency, in-flight requests, paging.
- Cassandra metrics: tombstone reads, SSTables, CPU/disk/network.
- Consistency level, coordinator/replica behavior, and topology changes.

Enable query tracing selectively only in appropriate environments and queries; tracing adds overhead. Never log sensitive raw bind values when debugging.

## 14. Testing @Query Repositories

### 14.1. Separating Syntax Checks from Mapping Checks

A reproducible workflow:

1. **CQL schema:** create the exact keyspace and table as shown in section 2.
2. **Seed:** insert sample rows across multiple partitions/months.
3. **Run `cqlsh`:** verify results with literal UUID, text, and timestamp values.
4. **Run repository:** invoke `latestInMonth` and `inInterval` against the same data.
5. **Compare:** row counts, clustering order, and mapped fields.
6. **Test failures:** omit part of the partition key or swap markers; identify the resulting error type.
7. **Load test:** populate many rows and measure the difference between partition-scoped queries and wide scans.

Note: `cqlsh` requires literals instead of `?0`; do not copy an annotation query directly into `cqlsh` without replacing the placeholders.

### 14.2. A Minimal Integration Test

JUnit 5 and Spring Boot example against a separately prepared Cassandra test instance/schema:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class OrderRepositoryIT {

    @Autowired
    OrderRepository repository;

    @Test
    void shouldReadThreeRowsFromOneMonth() {
        UUID customerId = UUID.fromString(
            "11111111-1111-1111-1111-111111111111"
        );

        var orders = repository.latestInMonth(customerId, "2026-11");

        assertThat(orders).hasSize(3);
        assertThat(orders.get(0).getKey().getCreatedAt())
            .isAfter(orders.get(1).getKey().getCreatedAt());
    }
}
```

**Conditions:** this test produces expected results only when the sample data has been seeded properly and no competing writes/TTLs are interfering. Never point seeded tests at a production Cassandra cluster. In CI, use Testcontainers or a dedicated test cluster and create the schema before invoking the repository.

This test alone does not prove the query is optimal: inspect the CQL, partition key, and metrics under realistic load.

### 14.3. Testing Empty Results

```java
var orders = repository.latestInMonth(
    UUID.fromString("33333333-3333-3333-3333-333333333333"),
    "2026-11"
);

assertThat(orders).isEmpty();
```

An empty list is not proof that the CQL is correct and routed to a single partition; still verify the query sent to the server.

### 14.4. Testing Time Ranges

```java
var selected = repository.inInterval(
    UUID.fromString("11111111-1111-1111-1111-111111111111"),
    "2026-11",
    Instant.parse("2026-11-20T00:00:00Z"),
    Instant.parse("2026-12-01T00:00:00Z")
);

assertThat(selected).hasSize(2);
```

By picking test data on both sides of a boundary, you quickly catch swapped `?2`/`?3` markers or using `<=` instead of `<`.

## 15. Common Errors and How to Investigate

| Symptom | Common Cause | How to Fix |
|---|---|---|
| `Unconfigured table` | Wrong table/keyspace in `FROM` or schema not created | Check `DESCRIBE TABLE` and the session's keyspace |
| CQL fails even though derived query worked | Literal string in `@Query` uses Java property names instead of CQL column names | Cross-check `@Column`, `@PrimaryKeyColumn`, and schema |
| Query returns 0 rows unexpectedly | Wrong `?0`/`?1` index binding or wrong month bucket | Verify inputs and CQL data by partition |
| `CodecNotFoundException` | Java type incompatible with the bind marker's CQL type | Check `UUID`, `Instant`, `BigDecimal`, and converters |
| Cassandra rejects `WHERE` | Missing partition key, invalid clustering restriction, or unindexed regular column | Fix the access pattern, schema, or query |
| `ALLOW FILTERING` causes high latency | Broad filtering without a suitable access path | Create a dedicated read model or verified index |
| `ORDER BY total` rejected | `total` is not a clustering column | Design a read model matching the required sort order |
| Returns `Optional<T>` when multiple rows exist | Method signature incompatible with cardinality | Use `List`/`Slice` or tighten key constraints |
| Mapped entity has missing values | `SELECT` omits columns needed by constructor/entity | Select all needed columns or use a projection/DTO |
| `PageRequest.of(100, 20)` does not work like RDBMS | Cassandra paginates via cursor | Use `CassandraPageRequest` and paging state |
| JPA `@Query(nativeQuery = true)` fails to compile | Wrong annotation imported | Import `org.springframework.data.cassandra.repository.Query` |
| Expecting `@Consistency` to speed up queries | Consistency does not change partition routing | Measure and optimize CQL/replication as needed |
| Method returns unexpectedly many results | CQL missing conditions or `LIMIT` | Test the query in `cqlsh` and add key/limit constraints |
| Logs leak user data | Logging raw queries with concatenated literals | Bind parameters; log sanitized metadata only |

Priority investigation steps:

1. **Read the actual schema** and identify partition/clustering columns.
2. **Read `@Query`**, checking that it is valid CQL using real table/column names rather than Java properties.
3. **Match markers** `?0`/`?1` against method signature, types, and runtime values.
4. **Run equivalent CQL in `cqlsh`** with valid test literals.
5. **Inspect mapping** of returned columns, primary keys, and value converters.
6. **Measure latency/tracing/driver metrics** if the issue is performance rather than syntax.
7. **Run regression tests** after every CQL change or schema migration.

## 16. Hands-on Exercises

### Exercise 1 — Convert a Derived Query to @Query

Given the method:

```java
List<OrderByCustomerMonth> findByKeyCustomerIdAndKeyOrderMonth(
    UUID customerId, String month
);
```

Write an explicit `@Query` filtering on both `customer_id` and `order_month`, specifying the column list and `LIMIT 20`.

**Reference answer:** use `WHERE customer_id = ?0 AND order_month = ?1`; no `ORDER BY` is needed beyond the declared clustering order.

### Exercise 2 — Spot the Marker Mistake

```java
@Query("""
    SELECT *
    FROM orders_by_customer_month
    WHERE customer_id = ?1 AND order_month = ?0
    """)
List<OrderByCustomerMonth> mixedUp(UUID customerId, String month);
```

**Question:** What is wrong?

**Answer:** `?1` binds `String month` to `uuid customer_id`, and `?0` binds `UUID` to `text order_month`. This can cause codec/type errors. Fix it to `?0` for customer and `?1` for month.

### Exercise 3 — Choose the Return Type

A method querying a **single partition** may return 200 orders. Why is `Optional<OrderByCustomerMonth>` unsuitable? Choose `List<T>` for a small `LIMIT`-bounded set or `Slice<T>` with a cursor when reading multiple pages.

### Exercise 4 — Verify CQL in cqlsh

Using the data from section 2, fetch orders for customer `1111...` in month `2026-11`, then query the interval starting `2026-11-20T00:00:00Z`. Expect 3 and 2 rows respectively. Explain why "all months for a customer" can no longer be routed to a **single partition**.

### Exercise 5 — Detect a Wide Scan

```java
@Query("SELECT * FROM orders_by_customer_month LIMIT 20")
List<OrderByCustomerMonth> latestGlobal();
```

Is this guaranteed to return the 20 newest orders across the entire system? If not, design a time-bucketed read table to serve this query without creating a hot partition.

### Exercise 6 — QueryOptions and Consistency

Write a repository `@Query` method returning `List` with a special `QueryOptions` parameter. Explain why `QueryOptions` does not need a `?2` CQL marker and why consistency level does not create an index.

### Exercise 7 — Fix an Invalid ORDER BY

With the current schema, why is `ORDER BY total DESC` invalid even when the full partition key is provided? Propose a read-model design if you truly need the highest-value orders first.

### Exercise 8 — Projections and Updates

A `@Query` only does `SELECT order_id, status` while returning an entity that has a composite key and other fields. What risk arises if the application immediately calls `save` on that object?

**Hint:** The entity is mapped with missing keys/values. Use a projection/DTO or query all required columns; never treat a partial entity as a complete record.

### Exercise 9 — Semantics of @Query

A teammate copies:

```java
@org.springframework.data.jpa.repository.Query(
    value = "SELECT * FROM orders_by_customer_month",
    nativeQuery = true
)
```

Why is this inappropriate? Fix the import and explain that Cassandra's `@Query` takes explicit CQL and does not use JPA's `nativeQuery = true`.

## 17. Self-Check Questions

1. **Which package contains Cassandra's `@Query`?** `org.springframework.data.cassandra.repository`.
2. **What does `?0` represent?** The first parameter of the repository method, zero-indexed.
3. **Is the CQL inside `@Query` JPQL?** No. It is direct CQL referencing Cassandra tables and columns.
4. **Does writing `@Query` remove partition key constraints?** No.
5. **How does `List` differ from `Slice`?** `List` materializes the full result set; `Slice` supports state-based paging without needing a total page count.
6. **What does `@Consistency` do?** Sets the consistency level for the statement when appropriate; it does not change partition routing.
7. **Is `QueryOptions` bound to `?2`?** No. It is a special parameter that configures query execution.
8. **Does `SELECT * FROM table LIMIT 20` mean the 20 newest rows cluster-wide?** No.
9. **When should you use `CassandraTemplate`/`CqlSession` instead of `@Query`?** When you need control over write options, LWTs, specialized statements, or mapping beyond repository abstractions.
10. **Does `@Query` make queries faster than derived queries?** Not by default. Performance depends on schema/CQL, partitions, indexes, and workload.
11. **What should you do when renaming the `created_at` column?** Update the schema/migration, entity mapping, and `@Query` strings, then run integration tests.
12. **Why should you never concatenate user input into raw CQL?** Risk of injection, escaping/type bugs, and losing safe parameter binding.

## 18. Summary

- **`@Query`** lets you declare **explicit CQL on repository methods**; use it when derived queries become unwieldy or specific CQL is required.
- Use **`?0`, `?1`...** to bind parameters; never concatenate request values into query strings.
- CQL must reflect the actual **partition key and clustering columns**. `@Query` does not "unlock" queries on unindexed regular columns.
- Choose `List`, `Optional`, or `Slice` based on row cardinality and paging needs; use `CassandraPageRequest` to iterate via paging state.
- Companion attributes and annotations such as **`@Consistency`**, **`QueryOptions`**, and **idempotent** tune execution, without replacing proper data modeling.
- For **complex mutations, LWTs, TTLs, batches**, or specialized CQL, use **`CassandraTemplate`/`CqlSession`** where write semantics and metadata are explicit.
- Verify with **`cqlsh` + integration tests + latency measurements**, rather than relying solely on compilation.

## References

1. [Spring Data Cassandra 4.5 — Query annotation JavaDoc](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/repository/Query.html): `value`, positional placeholders `?0`, `allowFiltering`, `count`, `exists`, and `idempotent`.
2. [Spring Data Cassandra 4.5 — Cassandra-specific Query Methods](https://docs.spring.io/spring-data/cassandra/reference/4.5/cassandra/repositories/query-methods.html): method derivation, `Slice`, `QueryOptions`, `@Consistency`, and delete queries.
3. [Spring Data Cassandra 4.5 — Consistency annotation JavaDoc](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/repository/Consistency.html): declaring consistency for repository query methods.
4. [Spring Data Cassandra — Repositories](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/repositories.html): creating repositories and query methods.
5. [Spring Data Cassandra 4.5 — CassandraRepository JavaDoc](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/repository/CassandraRepository.html): repository types, `Slice`, and paging.
6. [Spring Data Cassandra 4.5 — CassandraPageRequest JavaDoc](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/query/CassandraPageRequest.html): paging state and `nextPageable()`.
7. [Spring Data Cassandra 4.5 — CassandraOperations JavaDoc](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/CassandraOperations.html): when to use `CassandraTemplate` for queries/writes.
8. [Apache Cassandra — CQL Data Definition](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/ddl.html): `PRIMARY KEY`, clustering order, and schema.
9. [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html): `SELECT`, `WHERE`, `LIMIT`, `ORDER BY`, and `ALLOW FILTERING`.
10. [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/): designing tables around access patterns and partition keys.
