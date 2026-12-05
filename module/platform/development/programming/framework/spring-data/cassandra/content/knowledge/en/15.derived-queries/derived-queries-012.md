# Verifying Actual CQL and Handling Queries Invalid Under the Key Model

**Derived queries** in **Spring Data Cassandra** let you declare repository methods like `findByKeyTenantIdAndKeyCustomerIdAndKeyMonthBucket(...)` so Spring Data parses the method name, maps Java properties to Cassandra column names, and generates a CQL query. This notation is concise, yet **a parseable method name does not mean Cassandra accepts the CQL**, much less guarantee the query follows an efficient read path.

This lesson belongs to the **Derived Queries** chapter of the **SPRING_DATA_CASSANDRA** module. The focus is on **verifying actual CQL and handling queries invalid under the key model**, with essential links to entity mapping, `CassandraRepository`, `CassandraTemplate`, parameterized CQL, partition keys, clustering columns, consistency, paging, and distributed scalability.

By the end of this lesson, you should be able to:

1. From business requirements and schemas, predict permitted `WHERE` clauses before writing repository methods.
2. Distinguish **property-name parsing errors**, **entity mapping errors**, **CQL rejected by Cassandra**, and queries that **run with poor cost**.
3. Observe statements actually sent by the application, compare against explicit CQL, and write integration tests against real Cassandra.
4. Fix queries by **completing key conditions**, using `@Query`/`CassandraTemplate` properly, or **designing a different access table**, instead of reflexively reaching for `ALLOW FILTERING`.

> **Core message:** Repository methods are the Java interface. **Primary keys, schemas, and CQL rules** decide which queries Cassandra can handle. Method names do not replace query-driven table design.

## 1. How Are Derived Queries Formed?

A repository may declare:

~~~java
public interface CustomerRepository
        extends CassandraRepository<Customer, UUID> {

    Optional<Customer> findByCustomerId(UUID customerId);
}
~~~

If the `Customer` entity maps `customerId` to CQL column `customer_id`, Spring Data can parse `findByCustomerId` into `customer_id = ?`. Yet two distinct questions arise:

- **Can Spring Data resolve the property name and build CQL?**
- **Does Cassandra allow `WHERE customer_id = ?` on the target table?**

This example works if `customer_id` is a single partition key or has a compatible configured access path; if `customer_id` is merely a regular column in another table, the method name still parses, yet the query **lacks a natural read path**.

~~~mermaid
flowchart TD
    A[API requirement] --> B[Query-driven table design]
    B --> C[Entity mapping and primary key]
    C --> D[Repository method name]
    D --> E{Spring Data resolves properties?}
    E -->|No| F[Config/query creation error]
    E -->|Yes| G[Generate CQL + bind parameters]
    G --> H{CQL valid for schema/indexes?}
    H -->|No| I[Invalid query / query rejected]
    H -->|Yes| J[Execute on Cassandra]
    J --> K{Meets SLA and consistency?}
    K -->|No| L[Optimize access table, paging, load, and retries]
    K -->|Yes| M[Keep integration tests and monitoring]
~~~

Some errors surface when Spring creates the repository bean, while others appear **only when the real statement reaches the cluster**. Depending on your Spring Data Cassandra version, repository initialization strategy, and query type, never assume successful application startup means every derived method is valid.

## 2. Example Table Design and Query Contract

An order management application needs **the 20 newest orders for a customer in a given month**, across tenant, customer, and time-bucket dimensions. Table:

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

| Column | Key Group | Position | Meaning |
|---|---|---:|---|
| `tenant_id` | Partition | 0 | Isolates access paths per tenant |
| `customer_id` | Partition | 1 | Orders belonging to one customer |
| `month_bucket` | Partition | 2 | Caps partition size by month |
| `created_at` | Clustering | 0 | Newer orders first |
| `order_id` | Clustering | 1 | Disambiguates orders sharing a timestamp |
| `status` | Regular | — | Order status |
| `total_amount` | Regular | — | Amount as `decimal` |

**Dual key structure to remember:**

~~~text
Partition key = (tenant_id, customer_id, month_bucket)
Clustering    = (created_at DESC, order_id ASC)
Full row key  = (tenant_id, customer_id, month_bucket, created_at, order_id)
~~~

Suitable query:

~~~sql
SELECT *
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?
LIMIT 20;
~~~

The query provides **all three partition key components**, enabling Cassandra to locate one partition. `ORDER BY` is optional because the table already declares clustering order. If the API needs multi-month history, it must query **multiple partitions**, then merge and paginate under an explicit contract.

### 2.1. Another Table for Exact Order ID Lookups

The API `GET /tenants/{tenantId}/orders/{orderId}` has a different read path. Design:

~~~sql
CREATE TABLE orders_by_id (
    tenant_id uuid,
    order_id uuid,
    customer_id uuid,
    status text,
    total_amount decimal,
    created_at timestamp,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

`(tenant_id, order_id)` is a **composite partition key** and also the entire primary key of this table. Valid query:

~~~sql
SELECT *
FROM orders_by_id
WHERE tenant_id = ? AND order_id = ?;
~~~

**Never force one table to serve every `findBy...` method**. Cassandra routinely uses multiple read models / access tables aligned with critical queries; the application takes responsibility for data synchronization, idempotency, and partial write failure handling across tables.

## 3. Mapping Entities and Composite Key Classes for Derived Queries

Suppose `OrderByCustomerMonth` has a `key` field of type `OrderMonthKey`. We intentionally name the field `key` to show clearly how the parser traverses nested properties.

### 3.1. Key Class with @PrimaryKeyClass

~~~java
package example.orders;

import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class OrderMonthKey implements Serializable {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "customer_id", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private UUID customerId;

    @PrimaryKeyColumn(name = "month_bucket", ordinal = 2,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate monthBucket;

    @PrimaryKeyColumn(name = "created_at", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.DESCENDING)
    private Instant createdAt;

    @PrimaryKeyColumn(name = "order_id", ordinal = 4,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.ASCENDING)
    private UUID orderId;

    public OrderMonthKey() {}

    public OrderMonthKey(UUID tenantId, UUID customerId,
            LocalDate monthBucket, Instant createdAt, UUID orderId) {
        this.tenantId = tenantId;
        this.customerId = customerId;
        this.monthBucket = monthBucket;
        this.createdAt = createdAt;
        this.orderId = orderId;
    }

    public UUID getTenantId() { return tenantId; }
    public void setTenantId(UUID value) { tenantId = value; }
    public UUID getCustomerId() { return customerId; }
    public void setCustomerId(UUID value) { customerId = value; }
    public LocalDate getMonthBucket() { return monthBucket; }
    public void setMonthBucket(LocalDate value) { monthBucket = value; }
    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant value) { createdAt = value; }
    public UUID getOrderId() { return orderId; }
    public void setOrderId(UUID value) { orderId = value; }

    @Override
    public boolean equals(Object value) {
        if (this == value) return true;
        if (!(value instanceof OrderMonthKey)) return false;
        OrderMonthKey other = (OrderMonthKey) value;
        return Objects.equals(tenantId, other.tenantId)
                && Objects.equals(customerId, other.customerId)
                && Objects.equals(monthBucket, other.monthBucket)
                && Objects.equals(createdAt, other.createdAt)
                && Objects.equals(orderId, other.orderId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, customerId, monthBucket,
                createdAt, orderId);
    }
}
~~~

`ordinal` spans the **entire primary key**: the three partition fields get 0–2, and the two clustering fields get 3–4. `PrimaryKeyType` belongs to package `org.springframework.data.cassandra.core.cql`; do not confuse it with `core.mapping`.

When constructing keys, use `LocalDate.of(year, month, 1)` for `monthBucket` and keep `createdAt` at precision compatible with CQL `timestamp` (milliseconds). Retrying the same command must reuse the same ID and key; generating a fresh `Instant.now()` or UUID per retry would insert a new row.

### 3.2. Main Entity

~~~java
package example.orders;

import java.math.BigDecimal;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_customer_month")
public class OrderByCustomerMonth {

    @PrimaryKey
    private OrderMonthKey key;

    @Column("status")
    private String status;

    @Column("total_amount")
    private BigDecimal totalAmount;

    public OrderByCustomerMonth() {}
    public OrderByCustomerMonth(OrderMonthKey key, String status,
            BigDecimal totalAmount) {
        this.key = key;
        this.status = status;
        this.totalAmount = totalAmount;
    }

    public OrderMonthKey getKey() { return key; }
    public void setKey(OrderMonthKey value) { key = value; }
    public String getStatus() { return status; }
    public void setStatus(String value) { status = value; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public void setTotalAmount(BigDecimal value) { totalAmount = value; }
}
~~~

In Java, the property path for `tenantId` is `key.tenantId`, and for `monthBucket` is `key.monthBucket`. In CQL, the corresponding column names are `tenant_id` and `month_bucket`. Repository derivation operates through **Java metadata and mappings**; the Cassandra server sees only **CQL column names**.

## 4. Declaring Valid Derived Queries and Predicting CQL

Repository:

~~~java
package example.orders;

import java.time.LocalDate;
import java.util.List;
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderByCustomerMonthRepository
        extends CassandraRepository<OrderByCustomerMonth, OrderMonthKey> {

    List<OrderByCustomerMonth>
    findByKeyTenantIdAndKeyCustomerIdAndKeyMonthBucket(
            UUID tenantId, UUID customerId, LocalDate monthBucket);
}
~~~

`findByKeyTenantIdAndKeyCustomerIdAndKeyMonthBucket` describes three nested property paths corresponding to `key.tenantId`, `key.customerId`, and `key.monthBucket`. Depending on your Spring Data Cassandra version and property naming, confirm the parser resolves nested paths cleanly. If property names are ambiguous, the method can delimit nested paths with underscores like `findByKey_TenantIdAndKey_CustomerIdAndKey_MonthBucket`; `_` is **Spring Data's property path delimiter**, not an underscore in Cassandra column names.

**Semantically expected CQL** (not guaranteeing byte-for-byte text emitted by the framework):

~~~sql
SELECT *
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?;
~~~

The framework may vary column projections, identifier quoting, predicate ordering, or prepared statement details by version. What matters is the **final key conditions**: all three partition key components, exact column names, and matching parameter types.

### 4.1. Querying by Full Primary Key

For one specific row, inherited repository CRUD suffices:

~~~java
OrderMonthKey key = new OrderMonthKey(
        tenantId, customerId, monthBucket, createdAt, orderId);

Optional<OrderByCustomerMonth> order = repository.findById(key);
~~~

`findById` accepts the **entire composite key class**, not `orderId` alone. This is the safe route when the service already holds all five components and wants one exact row. Never try writing `findByKeyOrderId` on this table expecting Cassandra to locate the partition automatically.

### 4.2. When Row Limits Are Needed

`List<T>` on a partition holding thousands of orders does not cap results by default. If the API only wants **the 20 newest orders**, an explicit `@Query` method states the contract clearly:

~~~java
import org.springframework.data.cassandra.repository.Query;

@Query("SELECT * FROM orders_by_customer_month " +
       "WHERE tenant_id = ?0 AND customer_id = ?1 " +
       "AND month_bucket = ?2 LIMIT 20")
List<OrderByCustomerMonth> findLatestTwenty(
        UUID tenantId, UUID customerId, LocalDate monthBucket);
~~~

This snippet is a **method placed inside the declared repository**, not a standalone Java file. `@Query` does not exempt you from key rules: the query must still supply the full partition key and bound along a valid read path.

For multi-page APIs, use `Slice`/`CassandraPageRequest` matching your Spring Data version and Cassandra's paging state instead of loading a full `List` and calling `subList`.

## 5. Methods That Parse Cleanly Yet Lack Valid Read Paths

Still assuming `orders_by_customer_month`, the following examples **must not go into production repositories** just to experiment:

~~~java
// Intentionally wrong or missing read paths under the current schema:
List<OrderByCustomerMonth> findByStatus(String status);

List<OrderByCustomerMonth> findByKeyCustomerId(UUID customerId);

List<OrderByCustomerMonth> findByKeyOrderId(UUID orderId);

List<OrderByCustomerMonth>
findByKeyTenantIdAndKeyCustomerIdAndKeyMonthBucketAndStatus(
        UUID tenantId, UUID customerId, LocalDate monthBucket,
        String status);
~~~

Why?

| Intended Query / Condition | Issue | Likely Outcome |
|---|---|---|
| `WHERE status = ?` | `status` is a regular column with no index | Rejected by Cassandra or needs an index / other read path |
| `WHERE customer_id = ?` | Missing `tenant_id` and `month_bucket` | Fails to identify full partition |
| `WHERE order_id = ?` | `order_id` is the second clustering column, not a partition key | No read path by ID alone |
| `WHERE tenant_id=? AND customer_id=? AND month_bucket=? AND status=?` | Valid partition, yet adds regular-column filter | Likely rejected without supporting index |
| `ORDER BY total_amount DESC` | Sorting by regular column | Not a supported `ORDER BY` along clustering keys |

The Java method **may be valid syntactically**, yet CQL gets checked and rejected by Cassandra at runtime. If your Spring Data version validates extra restrictions during repository creation, errors can trigger **right at bean initialization**. So never assume a fixed point in the lifecycle where errors appear.

### 5.1. Easy to Confuse Property Errors with Primary Key Errors

For instance, declaring `findByCustomerCode` when the entity lacks a `customerCode` property is a **property-path parsing error**. The repository may fail to initialize, typically wrapped in a bean or query creation exception; fix the property name or mapping.

Conversely, `findByStatus` references a Java property **that exists**, so the parser can build CQL. Yet `status` is outside the partition/clustering key: that is a **schema read-path error** without a supporting index. Changing `Status` to `STATUS` in the method name fixes nothing.

## 6. WHERE Rules to Self-Check Before Running

With the table:

~~~sql
PRIMARY KEY (
    (tenant_id, customer_id, month_bucket),
    created_at, order_id
)
~~~

Check in order:

1. **Is the full partition key known?** Standard single-partition reads use equality (`=`) across all three: `tenant_id`, `customer_id`, `month_bucket`.
2. **Do clustering conditions follow key order?** Filtering `order_id` on the standard path usually requires constraining `created_at` ahead of it.
3. **Any filters/sorts on regular columns?** `status` and `total_amount` do not gain query paths merely from `@Column`.
4. **Is an index or access table genuinely supporting it?** Even if present, benchmark selectivity, result size, and distributed cost.
5. **Are row limits and paging right?** `LIMIT` differs from page size and paging state.
6. **Are tenant isolation and consistency appropriate?** Valid CQL alone does not enforce authorization or business consistency.

### 6.1. Valid Queries When Clustering Conditions Follow Key Order

Reading orders inside a time window for one partition:

~~~sql
SELECT *
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?
  AND created_at >= ?
  AND created_at < ?
LIMIT 100;
~~~

This is a **half-open interval** `[fromInclusive, toExclusive)` on the first clustering column. Instead of guessing whether the parser supports every variant of `Between`, `GreaterThanEqual`, and `LessThan` for nested key paths on your version, you can write explicit CQL with `@Query`:

~~~java
import java.time.Instant;
import org.springframework.data.cassandra.repository.Query;

@Query("SELECT * FROM orders_by_customer_month " +
       "WHERE tenant_id = ?0 AND customer_id = ?1 " +
       "AND month_bucket = ?2 AND created_at >= ?3 " +
       "AND created_at < ?4 LIMIT 100")
List<OrderByCustomerMonth> findInWindow(
        UUID tenantId, UUID customerId, LocalDate monthBucket,
        Instant fromInclusive, Instant toExclusive);
~~~

This code is also a **method inside the repository**. Services must validate `fromInclusive < toExclusive` and normalize `Instant` precision: CQL `timestamp` is millisecond-granular and does not preserve all Java nanoseconds.

### 6.2. Clustering Order Differs from Table-Wide Sorting

`WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC)` sorts rows **within each partition**. There is no global order across all tenants, customers, and months. Calling `Sort.by("totalAmount").descending()` does not turn `total_amount` into a clustering column; in Cassandra, `ORDER BY` is supported only on clustering columns under applicable CQL rules.

If the product wants "the 10 largest orders across all customers", design another read path, index/search system, or analytics pipeline. Never fetch every row and sort in the JVM when data is unbounded.

## 7. How to See the Actual CQL Sent?

**Illustrative CQL in documentation does not count as proof of the statements Spring Data generates.** Observation must happen in a **test/staging environment with proper permissions**, without logging real customer data.

### 7.1. Observing from the Java Driver Layer

Java Driver 4 provides **request tracking / request logging** capable of logging statements and execution outcomes as configured. Depending on driver version, you can configure `RequestLogger` in `application.conf`:

~~~hocon
datastax-java-driver {
  advanced.request-tracker.classes = [RequestLogger]
  advanced.request-tracker.logs {
    success.enabled = true
    error.enabled = true
    slow.enabled = true
  }
}
~~~

**Warning:** this is a suggested test configuration; exact config keys and parameter value visibility must be checked against your real Java Driver version. Enable appropriate logging only in test environments or during controlled diagnostics. Avoid logging sensitive bind values, credentials, tenant/customer details, or business payloads; turn off verbose diagnostics afterward.

You can selectively raise Spring Data Cassandra log levels in tests:

~~~yaml
# application-test.yml — diagnostics only.
logging:
  level:
    org.springframework.data.cassandra: DEBUG
~~~

Spring Data logs help clarify repositories, mappings, or lifecycles, yet **are not guaranteed to print full CQL verbatim in every version**. Driver-layer request tracking and CQL verification tests are more trustworthy evidence of executed statements.

### 7.2. What to Inspect from a Request

For `findByKeyTenantIdAndKeyCustomerIdAndKeyMonthBucket`, record in a test environment:

| What to Observe | Expected Example | Why It Matters |
|---|---|---|
| Keyspace and table | `orders_by_customer_month` | Prevents hitting the wrong schema or tenant |
| Column list | `SELECT ...` | Does the mapper receive all needed columns? |
| `WHERE` predicates | Three partition key columns | Matches query-driven design? |
| Bind markers and types | UUID, UUID, date | No swapped arguments or wrong types |
| `ORDER BY`, `LIMIT` | Matches clustering and chosen cap | Results in right order and size |
| Consistency / timeout | Matches actual statement / profile | Avoid confusing availability errors with query bugs |
| Driver outcome / error | Query succeeds or server rejects | Pinpoints which layer failed |

Bind values may be **redacted** in logs; you can still check marker counts, data types, parameter declaration order in code, and integration test results. Never enable sensitive-value logging just to inspect a specific UUID.

### 7.3. Using Independent CQL for Behavioral Verification

In tests, execute the equivalent CQL via `CqlSession` or `cqlsh` against the **same fixture data**:

~~~sql
SELECT created_at, order_id, status, total_amount
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?;
~~~

In `cqlsh`, substitute bind markers with valid literals; in Java Driver, prepare the statement and bind parameters. Never treat `cqlsh` succeeding on an admin machine as proof that an app in a container/Kubernetes shares the same network, keyspace, credentials, or consistency.

**Explicit queries only cross-check semantics.** If the derived method actually sends different CQL, return to logs/tracker inspection and check parser/metadata rather than assuming two queries match because they happened to return the same rows on a tiny fixture.

## 8. Inspecting the Real Schema Before Blaming the Repository

In Cassandra, a schema may have changed via migrations, or a new Java entity may not match the physical table yet. Inspect via CQL:

~~~sql
SELECT table_name
FROM system_schema.tables
WHERE keyspace_name = 'app_data';

SELECT column_name, kind, position, type
FROM system_schema.columns
WHERE keyspace_name = 'app_data'
  AND table_name = 'orders_by_customer_month';
~~~

Replace `app_data` with your environment's active keyspace. For the example table, confirm:

| `column_name` | `kind` | `position` | Type |
|---|---|---:|---|
| `tenant_id` | `partition_key` | 0 | `uuid` |
| `customer_id` | `partition_key` | 1 | `uuid` |
| `month_bucket` | `partition_key` | 2 | `date` |
| `created_at` | `clustering` | 0 | `timestamp` |
| `order_id` | `clustering` | 1 | `uuid` |
| `status` | `regular` | — | `text` |
| `total_amount` | `regular` | — | `decimal` |

You can run `DESCRIBE TABLE orders_by_customer_month;` in **cqlsh** to inspect the actual DDL; `DESCRIBE` is a cqlsh utility command, not standard prepared CQL sent through the Java Driver.

`@Table`, `@PrimaryKeyClass`, and `@PrimaryKeyColumn` describe **Java mapping**. Editing annotations never alters the partition key of an existing table with data. `CREATE_IF_NOT_EXISTS` only creates absent tables; **it is not schema migration**.

## 9. Classifying Errors to Fix the Root Cause

| Stage | Possible Symptom | Typical Cause | How to Check |
|---|---|---|---|
| **Method-name parsing** | Repository/query creation error, `PropertyReferenceException` | Method cites nonexistent property or bad nested path | Compare entity `key.customerId` and method name |
| **Mapping** | Missing field or conversion failure | Wrong `@Column`, Java type mismatches CQL | Inspect metadata, schema, and converters |
| **CQL sent to server** | Driver `InvalidQueryException` or Spring translation error | Missing partition key, regular-column filter, bad sort | Log actual CQL, run equivalent query in test |
| **Schema** | Table/column/keyspace missing | Migration hasn't run or wrong keyspace | `system_schema`, `DESCRIBE` |
| **Authorization** | `Unauthorized` | Role lacks read/write permissions | Check grants without over-permissive roles |
| **Connectivity** | Bootstrap failure / no nodes found | Contact points, DC, TLS, DNS | Check networking and driver config |
| **Performance** | Query succeeds yet p99 spikes / times out | Hot partition, tombstones, paging, query fan-out | Profile query/cluster, review access pattern |
| **Business consistency** | Tables disagree | Projection lag, partial writes, retries | Inspect mutation flow, idempotency, consistency |

When Spring wraps driver exceptions into `DataAccessException`, inspect the **root cause** to see whether the failure originated in Cassandra or in parser/mapping code. Never rely solely on outer wrapper messages like `BeanCreationException` or `DataAccessException`.

### 9.1. Example: Searching by Status Without an Index

Suppose a developer writes:

~~~java
List<OrderByCustomerMonth> findByStatus(String status);
~~~

When `status` is merely a regular column, the intended query:

~~~sql
SELECT * FROM orders_by_customer_month WHERE status = 'PAID';
~~~

lacks a partition-key access path. Depending on CQL/indexes/config, Cassandra may reject it or fail performance expectations. **Do not fix this by raising timeouts, slapping on `ALLOW FILTERING` everywhere, or renaming the method.** If the product frequently queries `PAID` orders by customer/month, design a dedicated read table:

~~~sql
CREATE TABLE orders_by_customer_status_month (
    tenant_id uuid,
    customer_id uuid,
    status text,
    month_bucket date,
    created_at timestamp,
    order_id uuid,
    total_amount decimal,
    PRIMARY KEY (
        (tenant_id, customer_id, status, month_bucket),
        created_at, order_id
    )
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
~~~

Query against the new table:

~~~sql
SELECT *
FROM orders_by_customer_status_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND status = ?
  AND month_bucket = ?
LIMIT 20;
~~~

Here `status` is a **partition key component**, no longer a regular column. Trade-off: when an order changes status, the application must delete/insert corresponding projection rows and keep data reconciled across tables. **Higher consistency on individual mutations does not merge multiple tables into one atomic ACID transaction.**

### 9.2. Example: Knowing Only orderId

If an API receives only `orderId`, it cannot use `orders_by_customer_month`'s repository as a global lookup. Use `orders_by_id` with `tenant_id` from the authenticated context and `order_id` from the request:

~~~sql
SELECT *
FROM orders_by_id
WHERE tenant_id = ? AND order_id = ?;
~~~

This design both gives a partition-key access path and enforces tenant isolation. Never trust an arbitrary client-supplied `tenant_id` without checking authorization.

### 9.3. When to Use Indexes?

Secondary indexes or Storage-Attached Indexing (SAI, depending on Cassandra version/provider) can serve certain non-primary-key filters. Yet suitability depends on **selectivity, dataset size, load, consistency, and cluster version**. Never assume "just add an index" replaces all read models.

If a critical query needs stable latency at scale, test the index on real data, compare against a dedicated access table, and factor in operational, write amplification, and recovery costs.

## 10. Fixing Queries Properly with @Query or CassandraTemplate

Replacing a derived method with `@Query` helps when you want **clear, predictable CQL**, provided that CQL **matches the schema**.

### 10.1. Using @Query with Complete Key Conditions

~~~java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;
import org.springframework.data.cassandra.repository.Query;

// Place method inside OrderByCustomerMonthRepository:
@Query("SELECT * FROM orders_by_customer_month " +
       "WHERE tenant_id = ?0 AND customer_id = ?1 " +
       "AND month_bucket = ?2 LIMIT 20")
List<OrderByCustomerMonth> findRecent(
        UUID tenantId, UUID customerId, LocalDate monthBucket);
~~~

The CQL is controlled by the author and easy to cross-check with `system_schema`. Still, **never write `WHERE status = ?` violating key rules** and expect `@Query` to bypass Cassandra's constraints.

### 10.2. Using CassandraTemplate and Query/Criteria

~~~java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.core.CassandraOperations;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

// Method inside a service holding CassandraOperations operations:
public List<OrderByCustomerMonth> findRecentViaTemplate(
        UUID tenantId, UUID customerId, LocalDate monthBucket,
        CassandraOperations operations) {

    Query query = Query.query(Criteria.where("tenant_id").is(tenantId))
            .and(Criteria.where("customer_id").is(customerId))
            .and(Criteria.where("month_bucket").is(monthBucket))
            .limit(20);

    return operations.select(query, OrderByCustomerMonth.class);
}
~~~

`CassandraTemplate` provides a DSL for conditions and entity mapping; it **still produces CQL bound by the exact same Cassandra rules**. For an API with an optional time window, the service can append `Criteria.where("created_at").gte(...)` once the full partition key is present and bounds are validated. Yet an invalid `status` filter on the current table still requires an index or another read model.

### 10.3. When Direct CQL Is Needed

`CqlTemplate`/`CqlOperations` or Java Driver's `CqlSession` fit when you need exact control over statements, bind values, or driver execution profiles. Java Driver example:

~~~java
import java.time.LocalDate;
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

public ResultSet selectPartition(
        CqlSession session, UUID tenantId, UUID customerId,
        LocalDate monthBucket) {

    PreparedStatement ps = session.prepare(
            "SELECT order_id, created_at, status, total_amount " +
            "FROM orders_by_customer_month " +
            "WHERE tenant_id = ? AND customer_id = ? AND month_bucket = ?");

    return session.execute(
            ps.bind(tenantId, customerId, monthBucket));
}
~~~

This is an **illustrative method**; in a real DAO, cache and reuse `PreparedStatement` instead of re-preparing on every request. Always use bind markers `?` rather than concatenating user data into CQL.

## 11. Writing Integration Tests to Verify Derived Queries and CQL

A valid test must verify **two distinct things**: the repository returns accurate data and Cassandra actually executes the key-based query. Use an isolated Cassandra test instance in CI or Testcontainers with the keyspace and tables provisioned beforehand. Never use production to test intentionally invalid queries.

### 11.1. Fixture Checking Partitions and Ordering

Create at minimum these records:

| Record | Tenant | Customer | Bucket | Created at | Role |
|---|---|---|---|---|---|
| A | T1 | C1 | 2026-11-01 | 2026-11-25 10:00Z | Newer order in target partition |
| B | T1 | C1 | 2026-11-01 | 2026-11-25 09:00Z | Older order in same partition |
| C | T1 | C1 | 2026-10-01 | 2026-10-30 20:00Z | Different month partition |
| D | T1 | C2 | 2026-11-01 | 2026-11-25 11:00Z | Different customer |
| E | T2 | C1 | 2026-11-01 | 2026-11-25 12:00Z | Different tenant |

With `tenantId=T1`, `customerId=C1`, `monthBucket=2026-11-01`, the valid derived method must return **A and B**, in newest-first clustering order; C, D, and E must never leak into the result.

### 11.2. Comparing Against Parameterized CQL

An integration test skeleton assuming `CqlSession`, repository, schema, and fixtures are ready:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class DerivedQueryIntegrationTest {

    @Autowired OrderByCustomerMonthRepository repository;
    @Autowired CqlSession session;

    @Test
    void derivedQueryMatchesExplicitCqlForOnePartition() {
        UUID tenantId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();
        UUID otherTenant = UUID.randomUUID();
        UUID otherCustomer = UUID.randomUUID();
        LocalDate month = LocalDate.of(2026, 11, 1);
        LocalDate otherMonth = LocalDate.of(2026, 10, 1);
        Instant recent = Instant.parse("2026-11-25T10:00:00Z");
        Instant older = Instant.parse("2026-11-25T09:00:00Z");
        UUID a = UUID.randomUUID();
        UUID b = UUID.randomUUID();

        PreparedStatement insert = session.prepare(
                "INSERT INTO orders_by_customer_month " +
                "(tenant_id, customer_id, month_bucket, created_at, " +
                "order_id, status, total_amount) VALUES (?, ?, ?, ?, ?, ?, ?)");

        // Two rows inside target partition; three rows outside partition.
        session.execute(insert.bind(
                tenantId, customerId, month, recent, a,
                "PAID", new BigDecimal("100.00")));
        session.execute(insert.bind(
                tenantId, customerId, month, older, b,
                "NEW", new BigDecimal("50.00")));
        session.execute(insert.bind(
                tenantId, customerId, otherMonth, older, UUID.randomUUID(),
                "PAID", new BigDecimal("20.00")));
        session.execute(insert.bind(
                tenantId, otherCustomer, month, recent, UUID.randomUUID(),
                "PAID", new BigDecimal("30.00")));
        session.execute(insert.bind(
                otherTenant, customerId, month, recent, UUID.randomUUID(),
                "PAID", new BigDecimal("40.00")));

        List<OrderByCustomerMonth> derived =
                repository.findByKeyTenantIdAndKeyCustomerIdAndKeyMonthBucket(
                        tenantId, customerId, month);

        PreparedStatement ps = session.prepare(
                "SELECT order_id FROM orders_by_customer_month " +
                "WHERE tenant_id = ? AND customer_id = ? " +
                "AND month_bucket = ?");

        List<UUID> explicitIds = session.execute(
                ps.bind(tenantId, customerId, month))
                .all().stream()
                .map(row -> row.getUuid("order_id"))
                .toList();

        List<UUID> derivedIds = derived.stream()
                .map(row -> row.getKey().getOrderId())
                .toList();

        assertEquals(List.of(a, b), derivedIds);
        assertEquals(explicitIds, derivedIds);
    }
}
~~~

**Note:** This test uses a schema pre-created in a Cassandra test instance with Spring-injected `CqlSession` and repository. It generates fresh UUIDs per test run to avoid collisions; real-world setups need fixture migrations, cleanup policies, and appropriate test consistency/coordination. The example uses Java 16+ `Stream.toList()`.

The purpose of the comparison is verifying that the **derived path** and **explicit CQL path** yield identical results on a known partition. It does not replace inspecting the CQL sent by the driver (Section 7), since two different statements can occasionally return identical outputs on tiny fixtures.

### 11.3. Negative Tests for Invalid-Key Queries

You can test **CQL intentionally missing a partition key** directly via the driver in a test keyspace **lacking supporting indexes**:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import com.datastax.oss.driver.api.core.servererrors.InvalidQueryException;

@Test
void rejectsQueryWithoutPartitionKeyOrIndex() {
    UUID customerId = UUID.randomUUID();
    assertThrows(InvalidQueryException.class, () ->
            session.execute(SimpleStatement.newInstance(
                    "SELECT * FROM orders_by_customer_month " +
                    "WHERE customer_id = ?",
                    customerId)));
}
~~~

This snippet is an **illustrative method for a test class with an injected `session`**. Whether Cassandra rejects it or serves it via an index depends on the actual schema and version; the test must run against a schema verified to **have no auxiliary access path**. Never declare intentionally broken derived methods inside a repository scanned by Spring at bootstrap, or the entire application context could fail to start before the test reaches its assertion.

In security-hardened environments, `InvalidQueryException` may also be wrapped at the Spring layer or differ under altered index configurations. Assert the **key-path invariant**, not brittle version-specific error message strings.

## 12. Paging: A Valid Method Name Can Still Return Too Many Rows

A valid derived finder:

~~~java
List<OrderByCustomerMonth>
findByKeyTenantIdAndKeyCustomerIdAndKeyMonthBucket(
        UUID tenantId, UUID customerId, LocalDate monthBucket);
~~~

can still return tens of thousands of rows inside a single partition; `List` forces the application to materialize the entire result. For multi-page APIs, use `Slice` and `Pageable` per your Spring Data Cassandra version's capabilities:

~~~java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

// Declared inside repository:
Slice<OrderByCustomerMonth>
findByKeyTenantIdAndKeyCustomerIdAndKeyMonthBucket(
        UUID tenantId, UUID customerId, LocalDate monthBucket,
        Pageable pageable);
~~~

Illustrative call:

~~~java
import org.springframework.data.cassandra.core.query.CassandraPageRequest;

Slice<OrderByCustomerMonth> first =
        repository.findByKeyTenantIdAndKeyCustomerIdAndKeyMonthBucket(
                tenantId, customerId, monthBucket,
                CassandraPageRequest.first(50));

if (first.hasNext()) {
    Slice<OrderByCustomerMonth> second =
            repository.findByKeyTenantIdAndKeyCustomerIdAndKeyMonthBucket(
                    tenantId, customerId, monthBucket,
                    first.nextPageable());
}
~~~

The two same-named methods with different parameters are shown as **design alternatives**; in real repositories, keep only the overloads actually needed and test the generated query. Cassandra pagination relies on **paging state**, without arbitrary SQL-like `OFFSET` support.

**Page size is not `LIMIT`.** `CassandraPageRequest.first(50)` serves page-by-page reading; if the API should never return more than the 20 newest orders, express that total/response cap in the contract and implementation.

Paging state is tied to **identical CQL, bind values, and compatible configuration**. Never take state from `tenant T1/customer C1/month 11` and reuse it for `month 10`. When merging across partitions, the application must manage per-query cursors and merge results according to a defined ordering policy.

## 13. Consistency and Retries Cannot Fix a Wrong-Key Query

`LOCAL_ONE`, `LOCAL_QUORUM`, and other consistency levels govern replica response rules for an operation on a keyspace with a given replication setup. With RF=3 in the local datacenter, `LOCAL_QUORUM` typically requires two replicas to respond. Yet:

- Switching from `LOCAL_ONE` to `LOCAL_QUORUM` **never** makes `WHERE status=?` a valid read path.
- Raising timeouts or retries **never** reduces how many partitions a bad model scans.
- With data denormalized across `orders_by_id` and `orders_by_customer_month`, per-statement consistency **never creates** an atomic transaction across both tables.
- A key-valid derived query can still be slow under hot partitions, heavy tombstones, or oversized partitions.

To operate reliably in a distributed system, measure:

| Metric | What Question Does It Answer? |
|---|---|
| p50/p95/p99 latency | Does the query meet SLOs under real load? |
| Timeouts and retries | Infrastructure errors, oversized queries, or retry storms? |
| Partition size / hot keys | Does one customer/month accumulate abnormal order counts? |
| Tombstones | Heavy deletes/TTLs or status moves inside projections? |
| Pages and bytes read | Does one request consume excessive data? |
| CQL and touched partitions | Do all queries follow valid key paths? |
| Projection lag | Are both access tables fresh enough for business needs? |

There is no universal page-size or partition-size threshold for every application. Benchmarks must use representative data distributions, concurrency, and replication matching production.

## 14. Workflow When a Derived Query Is Rejected

Suppose a developer adds `findByStatus("PAID")` and hits an error. Follow this sequence:

1. **Restate the business requirement:** search by status system-wide, or only within tenant/customer/month? Should results sort chronologically, and how many rows/pages are needed?
2. **Check entity and property paths:** does `status` exist? If using nested keys, did the parser resolve `key.tenantId` accurately?
3. **Inspect physical schema:** confirm partition/clustering columns and indexes; never infer from annotations alone.
4. **Observe real CQL in tests:** which table, `WHERE` columns, bind order, and `ORDER BY`?
5. **Check against Cassandra rules:** full partition key present, clustering in order, or regular column backed by a suitable index?
6. **Choose a fix:** supply full key arguments, write clear `@Query`/template logic, or design a new access table. Never convert schema errors into uncontrolled `ALLOW FILTERING`.
7. **Test correctness and performance:** test multiple tenants, multiple partitions, time buckets, paging, and boundary data; measure latency and load.
8. **Monitor post-deploy:** log selectively, protect PII, and track retries, tombstones, projections, and authorization.

~~~text
findByStatus("PAID")
    |
    +-- Property missing?
    |      → Fix method name / entity mapping.
    |
    +-- Property exists, yet CQL violates key path?
    |      → Supply full partition key
    |         or design orders_by_customer_status_month.
    |
    +-- Suitable index exists and CQL executes?
    |      → Benchmark; verify selectivity and consistency.
    |
    +-- Query is valid yet times out?
           → Check partition size, hot keys, tombstones,
              paging, concurrency, and availability.
~~~

## 15. Hands-On Exercises

A package-tracking system has the schema:

~~~sql
CREATE TABLE scans_by_package_day (
    package_id uuid,
    scan_day date,
    scanned_at timestamp,
    scan_id uuid,
    hub_id uuid,
    result text,
    PRIMARY KEY ((package_id, scan_day), scanned_at, scan_id)
) WITH CLUSTERING ORDER BY (scanned_at DESC, scan_id ASC);
~~~

API requirements:

~~~text
GET /packages/{packageId}/scans?day=2026-11-25&limit=50
GET /hubs/{hubId}/scans?day=2026-11-25&limit=50
GET /scans/{scanId}
~~~

**Exercise A — Classify the three queries**

| API | Directly Servable from `scans_by_package_day`? | Solution Direction |
|---|---|---|
| Daily scan history of one package | **Yes** | `WHERE package_id=? AND scan_day=?` |
| Daily scan history of one hub | **No via primary-key path** | `scans_by_hub_day` table or benchmarked index |
| Lookup by scanId alone | **No** | `scans_by_id` table or ID locator |

**Exercise B — Write the repository**

Create a `@PrimaryKeyClass` with `package_id` and `scan_day` partitioned, and `scanned_at` and `scan_id` clustered. Entity `PackageScan` has field `key`; declare a derived finder traversing `key.packageId` and `key.scanDay`. Predict the CQL, then **verify the actual CQL** in an integration test.

An explicit query for cross-checking:

~~~sql
SELECT scanned_at, scan_id, hub_id, result
FROM scans_by_package_day
WHERE package_id = ? AND scan_day = ?
LIMIT 50;
~~~

**Exercise C — Safely trigger the error**

On a **test cluster with no index on `hub_id`**, execute:

~~~sql
SELECT * FROM scans_by_package_day
WHERE hub_id = ?;
~~~

Record the server error and explain why `hub_id` is not part of the partition key. Do not add `ALLOW FILTERING` as the solution; propose the schema for `scans_by_hub_day` with `(hub_id, scan_day)` as partition key while considering that a busy hub can become a hot partition. If lookup by `scan_id` is required, design `scans_by_id` and discuss keeping data synchronized.

### Self-Check Questions

1. Why can a properly named derived repository method still be rejected by Cassandra?
2. At which detection stage do a wrong Java property and a missing partition key differ?
3. With `PRIMARY KEY ((tenant_id, customer_id, month_bucket), created_at, order_id)`, is `WHERE customer_id=?` a complete query path?
4. Can `@Query` turn a filter on a regular column into an efficient query without changing the schema?
5. Does using `CassandraTemplate` bypass CQL `WHERE` restrictions?
6. Why should you compare a derived query against parameterized CQL across **multiple partitions** instead of just a single row?
7. Should request logging containing sensitive bind values be enabled in production for debugging?
8. Does `CassandraPageRequest.first(50)` mean the same as `LIMIT 50` total rows?
9. Can raising consistency or timeouts fix a CQL query missing a partition key?
10. When shifting from lookup by ID to lookup by status, why might you need another access table?

**Suggested answers:** (1) Java parser does not fully validate access paths; (2) wrong property paths can fail at query creation, wrong-key CQL can be rejected at execution time; (3) no; (4) no; (5) no; (6) catches cross-tenant/cross-month leaks and wrong ordering; (7) no; (8) no; (9) no; (10) status is a different access dimension requiring an index or aligned partitioning.

## 16. Pre-Release Verification Checklist

- [ ] Defined the query contract and access patterns before writing `findBy...`.
- [ ] Entity `@Table`, `@Column`, and primary key metadata match the physical schema.
- [ ] Nested property paths in method names verified on your active Spring Data version.
- [ ] Verified full partition keys, clustering order, and filter/sort conditions.
- [ ] Observed **actual CQL** from Java Driver in a test/staging environment.
- [ ] Bound values match CQL types and order; never concatenate user input directly.
- [ ] Distinguished parser/property, mapping, server CQL, schema, authorization, and timeout errors.
- [ ] No arbitrary `ALLOW FILTERING` added to bypass a mismatched schema.
- [ ] When using `@Query` or `CassandraTemplate`, queries still obey the primary key.
- [ ] Integration tests cover multiple tenants, customers, months, clustering order, and empty cases.
- [ ] `Slice`/paging state used for multi-row queries instead of loading everything and slicing.
- [ ] Evaluated consistency, retries, hot partitions, tombstones, and projection lag.
- [ ] Request logs expose no secrets/PII; diagnostics enabled only under control.
- [ ] Schema migrations/backfills managed separately; changing methods or annotations never migrates data automatically.
- [ ] Benchmarked p95/p99 and performance with representative data.

## References

- [Spring Data Cassandra — Repository Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html).
- [Spring Data Cassandra — Defining Query Methods](https://docs.spring.io/spring-data/cassandra/reference/repositories/query-methods-details.html).
- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/cassandra/object-mapping.html).
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html).
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/index.html).
- [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/dml.html).
- [Apache Cassandra Java Driver — Request Tracking](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/request_tracker/).
