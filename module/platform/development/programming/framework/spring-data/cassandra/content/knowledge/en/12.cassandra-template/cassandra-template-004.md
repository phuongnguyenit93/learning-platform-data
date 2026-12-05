# Query, Criteria, and Building Key-Based Conditions with CassandraTemplate

In **Spring Data Cassandra**, `CassandraTemplate` provides an Apache Cassandra access API at a lower level than repositories while still supporting entity mapping and type conversion. The two most common objects when building queries are **`Query`** and **`Criteria`**: `Criteria` describes column conditions; `Query` groups conditions together with limits or execution options; and `CassandraTemplate` executes the query and maps results back to Java.

The critical point is that **Query/Criteria does not turn Cassandra into a SQL database allowing arbitrary filtering**. Conditions constructed in Java must obey the **partition key** structure, **clustering columns**, CQL rules, and practical constraints of a distributed system. Even with syntactically valid API usage, omitting key components can still cause Cassandra to reject the query or incur prohibitive costs.

This lesson belongs to the **CassandraTemplate** chapter of the **SPRING_DATA_CASSANDRA** module. We will use a running example to learn how to design tables around queries, build static and dynamic conditions, read single or multiple rows, handle timestamps, manage paging, consider consistency, and control performance.

## 1. Roles of Query, Criteria, and CassandraTemplate

| Component | Role | Example |
|---|---|---|
| `Criteria` | Represents a comparison on a column | `Criteria.where("tenant_id").is(tenantId)` |
| `Query` | Aggregates conditions, limits, and query presentation | `Query.query(criteria).limit(20)` |
| `CassandraOperations` | Interface for entity and query operations | `operations.select(query, OrderRow.class)` |
| `CassandraTemplate` | Common implementation of `CassandraOperations` | Bean injected into a service |
| `CqlSession` | Java Driver API for running CQL directly | Prepared `SELECT ... WHERE ...` |

Data flow:

~~~text
HTTP / business layer
    |
    v
Service resolves tenant, customer, month, limit
    |
    v
Query + Criteria  ---> Spring Data Cassandra Mapping
    |                       |
    +-----------+-----------+
                v
         CassandraTemplate
                |
                v
          Java Driver / CQL
                |
                v
          Cassandra replicas
                |
                v
          Row -> Java entity
~~~

`CassandraTemplate` is useful when a service needs conditions built dynamically in Java code instead of declaring a separate repository method for every filter combination. However, **every allowed combination of conditions** must still have a valid access path under the schema; do not let clients supply arbitrary column names and operators directly into `Criteria`.

## 2. Starting from Business Queries and Table Design

Suppose an API requires:

~~~text
GET /tenants/{tenantId}/customers/{customerId}/orders
    ?month=2026-11
    &limit=20

Result: the customer's most recent orders in that month.
~~~

A CQL table serving this directly:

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

`tenant_id`, `customer_id`, and `month_bucket` form the three-part **composite partition key**. `created_at` and `order_id` are **clustering columns**, enabling chronological ordering and distinguishing orders created at the same timestamp, respectively.

| Key Component | Illustrative Value | Effect |
|---|---|---|
| `tenant_id` | Tenant A | Isolates customers across tenants |
| `customer_id` | Customer C1 | Scopes to a single customer |
| `month_bucket` | First day of Nov 2026 | Bounds partition size by month |
| `created_at` | `2026-11-25T09:10:00Z` | Reads newer orders first |
| `order_id` | Order UUID | Uniquely identifies a row when timestamps collide |

CQL matching the API contract:

~~~sql
SELECT tenant_id, customer_id, month_bucket,
       created_at, order_id, status, total_amount
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?
LIMIT 20;
~~~

The query supplies the **complete partition key** so Cassandra can locate the partition, then reads the leading rows in clustering order. If you want history across both October and November, you must handle **two partitions** (and merge results) rather than expecting a November paging state to work for October.

**Choose keys around queries first; write `Criteria` afterward.** This workflow avoids designing APIs that look flexible on paper but fail against Cassandra in practice.

## 3. Entity Mapping for a Composite-Key Table

For the template to convert a `Row` into an object, an entity needs metadata matching the schema. Composite key model:

~~~java
package example.orders;

import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class CustomerMonthOrderKey implements Serializable {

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
            type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private Instant createdAt;

    @PrimaryKeyColumn(name = "order_id", ordinal = 4,
            type = PrimaryKeyType.CLUSTERED, ordering = Ordering.ASCENDING)
    private UUID orderId;

    public CustomerMonthOrderKey() {}

    // Add constructor, getters/setters, and equals/hashCode across all five fields
    // before using this key class in a real application.
}
~~~

Here, ordinals **0, 1, 2, 3, 4** define the order of the entire primary key. `PrimaryKeyType.PARTITIONED` or `CLUSTERED` specifies which part of the key each column belongs to. `PrimaryKeyType` is imported from `org.springframework.data.cassandra.core.cql`.

Entity:

~~~java
package example.orders;

import java.math.BigDecimal;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_customer_month")
public class CustomerMonthOrder {

    @PrimaryKey
    private CustomerMonthOrderKey id;

    @Column("status")
    private String status;

    @Column("total_amount")
    private BigDecimal totalAmount;

    public CustomerMonthOrder() {}

    public CustomerMonthOrderKey getId() { return id; }
    public void setId(CustomerMonthOrderKey id) { this.id = id; }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public BigDecimal getTotalAmount() { return totalAmount; }
    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
~~~

The mapping snippets above present the essential structure; the key class must be completed (accessors, equality, stable ID generation) before running in a live example. `Instant` maps to CQL `timestamp` with millisecond precision; if using values with nanoseconds, apply a clear normalization/validation policy.

`@Table` and `@PrimaryKeyClass` do not guarantee the schema already exists. In production, keyspaces and tables are usually created via controlled CQL migrations; the template only uses the mapping for querying and data conversion.

## 4. Injecting CassandraOperations into a Service

Typically Spring Boot configures `CqlSession`, Spring Data Cassandra components, and the template bean when appropriate dependencies and configuration are present. Services should depend on the **`CassandraOperations` interface**:

~~~java
import org.springframework.data.cassandra.core.CassandraOperations;
import org.springframework.stereotype.Service;

@Service
public class OrderQueryService {
    private final CassandraOperations operations;

    public OrderQueryService(CassandraOperations operations) {
        this.operations = operations;
    }

    // Query/Criteria methods in the next sections
    // belong in this service.
}
~~~

`CassandraTemplate` is the common implementation of `CassandraOperations`. **Do not create a new `CqlSession` per HTTP request**: the session manages metadata, connections, and driver resources; use a lifecycle-managed bean.

If the application has multiple templates/sessions for multiple keyspaces, configure beans explicitly and avoid injecting a template wired to the wrong keyspace.

## 5. Creating a Query with the Complete Partition Key

Required imports:

~~~java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;
~~~

Method in `OrderQueryService`:

~~~java
public List<CustomerMonthOrder> findRecent(
        UUID tenantId, UUID customerId, LocalDate monthBucket) {

    Query query = Query.query(Criteria.where("tenant_id").is(tenantId))
            .and(Criteria.where("customer_id").is(customerId))
            .and(Criteria.where("month_bucket").is(monthBucket))
            .limit(20);

    return operations.select(query, CustomerMonthOrder.class);
}
~~~

Mapping each part:

| Java API | Corresponding CQL Part | Meaning |
|---|---|---|
| `Criteria.where("tenant_id").is(tenantId)` | `tenant_id = ?` | Partition key component 1 |
| `.and(Criteria.where("customer_id").is(customerId))` | `AND customer_id = ?` | Component 2 |
| `.and(Criteria.where("month_bucket").is(monthBucket))` | `AND month_bucket = ?` | Component 3 |
| `.limit(20)` | `LIMIT 20` | Caps the number of rows in the result |
| `operations.select(...)` | Executes the query and maps rows | `List<CustomerMonthOrder>` |

`Criteria` uses the **CQL column name** matching the schema/mapping; do not arbitrarily pass the Java field name `monthBucket` when the table column is `month_bucket`. Avoid constructing column names from user-supplied strings.

In this example, `LocalDate.of(2026, 11, 1)` represents November. Both writers and readers must follow the same bucketing rule (e.g., always the 1st of the month), rather than passing an arbitrary current date and expecting the query to find data.

### 5.1. How Do Single-Row and Multi-Row Queries Differ?

`select(query, Entity.class)` returns a list of rows. `selectOne(query, Entity.class)` is only appropriate when **the query is designed to return at most one row**. For instance, when all five primary key components are known:

~~~java
public CustomerMonthOrder findExact(
        UUID tenantId, UUID customerId, LocalDate monthBucket,
        Instant createdAt, UUID orderId) {

    Query query = Query.query(Criteria.where("tenant_id").is(tenantId))
            .and(Criteria.where("customer_id").is(customerId))
            .and(Criteria.where("month_bucket").is(monthBucket))
            .and(Criteria.where("created_at").is(createdAt))
            .and(Criteria.where("order_id").is(orderId));

    return operations.selectOne(query, CustomerMonthOrder.class);
}
~~~

Import `java.time.Instant` for this example. When no row exists, `selectOne` may return `null`, so the service should convert it to `Optional` or a 404/not-found policy at the appropriate layer instead of assuming the object always exists.

**Mistake to avoid:** do not use `selectOne` merely because the UI "displays one order" when the query lacks clustering keys. If a query can return multiple rows, decide the ordering, `LIMIT`, and row-selection rules upfront.

## 6. Building Conditions on Clustering Columns

Because `created_at` is the first clustering column, the application can filter a time range **within a known partition**. For example, fetching orders from 09:00 to before 12:00 UTC on Nov 25:

~~~sql
SELECT *
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?
  AND created_at >= '2026-11-25T09:00:00+00:00'
  AND created_at <  '2026-11-25T12:00:00+00:00'
LIMIT 100;
~~~

Use `gte` (*greater than or equal*) and `lt` (*less than*) in the `Criteria` API:

~~~java
public List<CustomerMonthOrder> findInWindow(
        UUID tenantId, UUID customerId, LocalDate monthBucket,
        Instant fromInclusive, Instant toExclusive) {

    if (fromInclusive == null || toExclusive == null
            || !fromInclusive.isBefore(toExclusive)) {
        throw new IllegalArgumentException("Invalid time window");
    }

    Query query = Query.query(Criteria.where("tenant_id").is(tenantId))
            .and(Criteria.where("customer_id").is(customerId))
            .and(Criteria.where("month_bucket").is(monthBucket))
            .and(Criteria.where("created_at").gte(fromInclusive))
            .and(Criteria.where("created_at").lt(toExclusive))
            .limit(100);

    return operations.select(query, CustomerMonthOrder.class);
}
~~~

This snippet demonstrates `Query/Criteria` syntax with two boundary conditions on one column. In real deployments, verify statement generation behavior in your Spring Data Cassandra version; you can use parameterized CQL via the driver when exact control over statement structure is needed.

Why use a **half-open interval** `[from, to)`? Because consecutive intervals such as `[09:00, 10:00)` and `[10:00, 11:00)` do not overlap at 10:00. However, Cassandra `timestamp` precision is milliseconds; standardize rounding/normalization of `Instant` across writes and filters.

### 6.1. Valid Conditions by Key Order

With the illustrative schema:

~~~text
Partition key:  tenant_id, customer_id, month_bucket
Clustering:     created_at, order_id
~~~

Typical cases:

| `WHERE` Condition | Matches Primary-Key Path? | Explanation |
|---|---|---|
| All three partition key components | **Yes** | Locates the exact partition |
| Partition key + `created_at >= ?` | **Yes** | Range on the first clustering column |
| Partition key + `created_at = ? AND order_id = ?` | **Yes** | Complete key of a single row |
| Only `customer_id = ?` | **No** | Missing `tenant_id` and `month_bucket` |
| Partition key + `order_id = ?`, omitting `created_at` | **Not standard path** | Skips the preceding clustering column |
| Partition key + `status = 'PAID'` | **Not standard path** | `status` is a regular column without a supporting index |
| Partition key + `ORDER BY total_amount DESC` | **No** | `total_amount` is not a clustering column |

Not every query outside the primary-key path is **rejected in every configuration**: indexes or version-specific features may expand filtering options. Still, when aiming for high-throughput queries with predictable latency, prefer pre-designed partition/clustering access paths.

## 7. Dynamic Conditions: What Can Be Optional and What Must Be Mandatory?

An API may accept an optional time window, yet **must never** accidentally allow omitting part of the partition key. Separate two groups:

- **Mandatory:** `tenantId`, `customerId`, `monthBucket`; if any is missing, reject the request before building `Query`.
- **Controlled optional:** a `created_at` timestamp to fetch orders from that point onward; the value must fall within the month/bucket per the contract.

Example:

~~~java
import java.util.Objects;

public List<CustomerMonthOrder> search(
        UUID tenantId, UUID customerId, LocalDate monthBucket,
        Instant createdFrom, int requestedLimit) {

    Objects.requireNonNull(tenantId, "tenantId");
    Objects.requireNonNull(customerId, "customerId");
    Objects.requireNonNull(monthBucket, "monthBucket");

    int safeLimit = Math.max(1, Math.min(requestedLimit, 100));

    Query query = Query.query(Criteria.where("tenant_id").is(tenantId))
            .and(Criteria.where("customer_id").is(customerId))
            .and(Criteria.where("month_bucket").is(monthBucket));

    if (createdFrom != null) {
        query.and(Criteria.where("created_at").gte(createdFrom));
    }

    query.limit(safeLimit);
    return operations.select(query, CustomerMonthOrder.class);
}
~~~

This is an example of **dynamic conditions with a fixed read path**: the partition is always known, and only valid clustering filters are added. Clamping `limit` illustrates bounding row counts; in real APIs you may prefer **rejecting** invalid values instead of silently adjusting them, depending on your product contract.

### 7.1. What When the Client Wants to Filter by `status`?

Do not blindly write:

~~~java
// Error-prone approach with the current schema:
query.and(Criteria.where("status").is("PAID"));
~~~

`status` is not part of the primary key, has no index, and provides no status-based read path. If "the 20 newest `PAID` orders for a customer in a month" is a frequent requirement, a dedicated read table is more appropriate:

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

Query:

~~~sql
SELECT * FROM orders_by_customer_status_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND status = ?
  AND month_bucket = ?
LIMIT 20;
~~~

In the new design, `status` **is part of the partition key**, so the access path fits. Trade-off: status transitions on an order must be reflected in the projection table, potentially deleting the row from the old status partition and inserting into the new partition. You need idempotency, reconciliation, tombstone management, and consistency policies; Java `Query` objects do not automatically keep two tables in sync.

If status filtering is rare and data is strictly bounded within a small partition, you can evaluate application-level filtering or a compatible index, but measure the cost and verify correctness with `LIMIT`. **Do not use `ALLOW FILTERING` as a default workaround** for an unsuitable key design.

## 8. How Does Template Differ from Repository and Direct CQL?

All three access the same CQL data, with different strengths:

| Approach | Best Suited When | What to Control |
|---|---|---|
| `CassandraRepository` | ID-based CRUD, stable query methods | Do not invent arbitrary method names beyond what the schema supports |
| `CassandraTemplate` + `Query/Criteria` | Building valid filters, mapping multiple entities, using a DSL | Ensure every dynamic branch supplies full keys and limits |
| `CqlSession` + prepared CQL | Need exact control over statements, driver options, or special CQL | Bind proper types; map manually or via a converter |

Equivalent repository example for the partition query:

~~~java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface CustomerMonthOrderRepository
        extends CassandraRepository<CustomerMonthOrder, CustomerMonthOrderKey> {

    @Query("SELECT * FROM orders_by_customer_month "
         + "WHERE tenant_id = ?0 AND customer_id = ?1 "
         + "AND month_bucket = ?2 LIMIT 20")
    List<CustomerMonthOrder> findRecent(
            UUID tenantId, UUID customerId, LocalDate monthBucket);
}
~~~

If only that query is needed, a repository may be the simplest option. The template becomes useful when adding **controlled optional clustering filters** while preserving entity mapping.

Direct CQL example:

~~~java
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

public ResultSet findRaw(
        CqlSession session, UUID tenantId, UUID customerId,
        LocalDate monthBucket) {

    PreparedStatement statement = session.prepare(
            "SELECT * FROM orders_by_customer_month "
          + "WHERE tenant_id = ? AND customer_id = ? "
          + "AND month_bucket = ? LIMIT 20");

    return session.execute(
            statement.bind(tenantId, customerId, monthBucket));
}
~~~

This is a **method illustration**, not a standalone Java class. In production, prepared statements should usually be prepared once and reused over the session lifecycle rather than re-prepared on every request. The driver binds UUID/date parameters safely; never concatenate untrusted values into CQL strings.

A driver `ResultSet` does not automatically convert into `CustomerMonthOrder` like `CassandraTemplate`; when using raw CQL, the application must define how to decode `Row` objects or invoke an appropriate mapper.

## 9. Query/Criteria and Paging: Two Distinct Responsibilities

Even a valid query can return very many rows within a single partition. In Cassandra, pagination follows **paging state** rather than arbitrary `OFFSET`. `LIMIT` caps the total rows returned by a query, while paging controls reading results across pages.

Repository example returning `Slice<T>`:

~~~java
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.query.CassandraPageRequest;
import org.springframework.data.cassandra.repository.Query;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

// Method in CustomerMonthOrderRepository:
@Query("SELECT * FROM orders_by_customer_month "
     + "WHERE tenant_id = ?0 AND customer_id = ?1 AND month_bucket = ?2")
Slice<CustomerMonthOrder> findInMonth(
        UUID tenantId, UUID customerId, LocalDate monthBucket,
        Pageable pageable);

// Call site in service:
Slice<CustomerMonthOrder> first =
        repository.findInMonth(
                tenantId, customerId, monthBucket,
                CassandraPageRequest.first(20));

if (first.hasNext()) {
    Slice<CustomerMonthOrder> second =
            repository.findInMonth(
                    tenantId, customerId, monthBucket,
                    first.nextPageable());
}
~~~

The example intentionally shows **the repository signature and service call in one block** for readability; in real code, place them in their respective classes. Verify template/repository paging APIs against your Spring Data Cassandra version.

Key principles:

- **Paging state belongs to a specific query**, including keyspace, table, conditions, parameter values, and compatible execution settings; never reuse it for another customer or month.
- When using `Query/Criteria` with the template, use the paging API provided by your library version to fetch subsequent pages. **Do not** fetch everything via `select(...)` and call `subList` to fake pagination.
- When listing across multiple partitions/months, the application must manage its own state and merge results per ordering rules; there is no automatic global cursor.
- Page size does not fix a hot partition; measure partition sizes, data volume per query, and concurrent request rates.

## 10. Consistency, Timeouts, and Distributed Queries

`CassandraTemplate` operates over the Java Driver, yet does not dictate business consistency levels on its own. Levels such as `LOCAL_ONE` and `LOCAL_QUORUM` define how many replica responses are required per read/write policy and keyspace replication factor. They are independent of choosing `Query`, `Criteria`, or a repository.

Suppose a keyspace has replication factor 3 in the local DC. `LOCAL_QUORUM` typically requires **two replicas in the local DC** to respond, trading slightly higher coordination cost compared to `LOCAL_ONE`. This is just an illustration: actual choices must balance consistency needs, node failure tolerance, and latency.

When you need per-statement consistency, timeouts, or fetch sizes, check configuration options in your Spring Data layer or use the Java Driver directly for specialized operations. Do not assign mismatched consistency levels arbitrarily across two steps of the same business flow and assume data is always simultaneously visible across multiple tables.

### 10.1. Performance Metrics to Monitor

- p50/p95/p99 latency for single-partition reads versus multi-partition reads.
- In-flight requests, timeouts, retries, and ambiguous timeouts where execution status is unknown.
- Partition size percentiles, hot keys/hot partitions, and tombstones.
- Returned row counts, pages read, fetch size, payload/network traffic, and heap/GC pressure.
- Frequency of off-key queries, queries requiring `ALLOW FILTERING`, or application filters scanning excessive rows.
- Replication lag between projection tables when an order is stored under multiple access patterns.

Do not raise timeouts indefinitely or add threads to mask a query missing its partition key. Measure data and schema behavior first, then tune concurrency/driver settings if warranted.

## 11. Common Mistakes When Building Query and Criteria

| Mistake | Symptom | Fix |
|---|---|---|
| Missing one component of a composite partition key | Query does not follow the primary-key path | Validate all of `tenantId`/`customerId`/`monthBucket` |
| Using Java field names instead of CQL column names | Unknown column or unintended mapping | Use exact schema column names; check `@Column` |
| Building `Criteria` from arbitrary client filters | Filtering on regular columns, unbounded scans | Whitelist query patterns; design access tables/indexes |
| Filtering `order_id` while omitting `created_at` | Does not follow clustering order | Supply full key or query an ID-indexed table |
| Using `ORDER BY total_amount` | CQL does not support sorting by non-clustering columns | Build a read table ordered by amount or an appropriate solution |
| Calling `selectOne` on a multi-row query | Results do not reflect the contract | Specify full key or explicit ordering and limit |
| Believing `LIMIT 20` always reads only 20 rows on the server | Post-read filtering can scan far more rows | Avoid unkeyed filters; measure scanned row counts |
| Using `ALLOW FILTERING` to patch every error | Unstable latency, risk of large scans | Design tables around queries or benchmarked indexes |
| Fetching a large `List` then calling `subList` | High memory usage, no Cassandra paging | Use paging state / `Slice` |
| Creating a new `CqlSession` on every call | Excessive connections and resource exhaustion | Reuse shared session/template beans |
| Retrying writes with newly generated IDs | Creates duplicate business records | Keep IDs and payloads stable; ensure idempotency |

### 11.1. Distinguishing CQL Filtering from Java Filtering

Suppose an application writes:

~~~java
List<CustomerMonthOrder> orders = operations.select(query, CustomerMonthOrder.class);
List<CustomerMonthOrder> paid = orders.stream()
        .filter(order -> "PAID".equals(order.getStatus()))
        .toList();
~~~

This is **filtering in Java** after Cassandra has already returned rows. If `query.limit(20)` was set, `paid` may contain anywhere from 0 to 20 `PAID` orders, **not the 20 newest `PAID` orders** of the month. Application-side filtering is appropriate only when the entire input set is small, tightly bounded, and the API contract allows it. To reliably return the 20 most recent paid orders, use a status-keyed access table or a read strategy proven equivalent.

## 12. Testing Queries and Verifying Real CQL

Writing syntactically valid `Criteria` in Java does not prove Cassandra supports the query. A testing workflow should cover:

1. **Verify schema**: table, keyspace, partition key, and clustering order.
2. **Check query contract**: mandatory key components are always present; limits are bounded.
3. **Test realistic data**: multiple orders in the same month, two orders sharing `created_at`, multiple customers, and multiple tenants.
4. **Compare template output with parameterized CQL**: same tenant/customer/month yields matching results and valid ordering.
5. **Test boundary cases**: start/end of month, `Instant` in UTC, empty months, non-existent UUIDs.
6. **Load test**: p95/p99 latency, paging, hot partitions, timeouts, and concurrent queries.

Inspect schema structure in `cqlsh`:

~~~text
-- DESCRIBE is a cqlsh command, not a CQL prepared statement.
DESCRIBE TABLE orders_by_customer_month;
~~~

Or query system schema:

~~~sql
SELECT column_name, kind, position, type
FROM system_schema.columns
WHERE keyspace_name = 'app_data'
  AND table_name = 'orders_by_customer_month';
~~~

Replace `app_data` with your active keyspace. The output should show three `partition_key` columns and two `clustering` columns in the designed positions. Defining `@PrimaryKeyClass` in Java does not automatically alter the primary key of an existing Cassandra table.

### 12.1. Integration Test Skeleton

When a project has a test Cassandra instance and schema fixtures, you can write:

~~~java
@Test
void findRecentUsesTheExpectedPartitionAndOrder() {
    // Given: fixture inserted three orders for the same tenant/customer/month,
    // two orders in a different month, and one order for a different tenant.
    List<CustomerMonthOrder> result =
            service.findRecent(tenantId, customerId, monthBucket);

    assertEquals(3, result.size());
    // Verify all results share the same partition key.
    // Verify descending created_at ordering,
    // and order_id as tie-breaker per CQL.
}
~~~

This is a **test skeleton**: you must populate fixtures, run against a real Cassandra instance, and add concrete assertions in your project—do not treat it as a test that has already run. Unit tests mocking `CassandraOperations` help verify query-building branches, but do not replace integration tests because mocks do not validate CQL rules.

## 13. Hands-On Exercise

A logistics system exposes the API:

~~~text
GET /packages/{packageId}/events?day=2026-11-25&limit=50
~~~

Schema:

~~~sql
CREATE TABLE package_events_by_day (
    package_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    hub_id uuid,
    event_type text,
    PRIMARY KEY ((package_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
~~~

**Requirements:**

1. Write `Query.query(Criteria.where("package_id").is(packageId))`, add the `event_day` condition, limit to 50, and call `operations.select(query, PackageEvent.class)`.
2. Add an optional `occurred_at >= fromInclusive` filter while always supplying the **complete partition key**.
3. Explain why querying solely with `hub_id = ?` does not fit this table.
4. Design an `events_by_hub_day` table if you need to read the 50 newest events for a warehouse on a given day; consider bucketing/sharding if a warehouse becomes hot.
5. Describe how to paginate 500 events, and why fetching 500 rows and splitting them into ten `List`s in the service should be avoided.

A skeleton solution for (1)–(2):

~~~java
Query query = Query.query(Criteria.where("package_id").is(packageId))
        .and(Criteria.where("event_day").is(day));

if (fromInclusive != null) {
    query.and(Criteria.where("occurred_at").gte(fromInclusive));
}

query.limit(50);
List<PackageEvent> events = operations.select(query, PackageEvent.class);
~~~

For (3), `hub_id` is only a regular column: it cannot locate a partition. For (4), you need a read path with `hub_id` and day/bucket in the partition key, clustered by event timestamp. For (5), paging must happen in Cassandra using paging state and a compatible query.

### Self-Check Questions

1. How do `Criteria` and `Query` differ in responsibility?
2. Why is `Query.query(Criteria.where("customer_id").is(id))` insufficient for partition key `(tenant_id, customer_id, month_bucket)`?
3. When should you use `selectOne` instead of `select`?
4. Should `created_at >= ?` be applied without first identifying the partition key?
5. Why does a `Criteria` on `status` not automatically create an index?
6. Why does `LIMIT 20` followed by filtering `status == PAID` in Java fail to return the 20 newest `PAID` orders?
7. Can paging state be reused for a different customer or month?
8. Does switching from `CassandraTemplate` to `ReactiveCassandraTemplate` fix a query with an invalid primary key?

**Suggested answers:** (1) `Criteria` expresses conditions, while `Query` combines conditions and limits; (2) partition key components are missing; (3) when the query is designed to return at most one row; (4) restrict to a partition first; (5) the DSL does not alter the schema; (6) the filter runs after fetching 20 arbitrary rows; (7) no; (8) no, it only changes the I/O execution model.

## 14. Checklist When Building Key-Based Queries

- [ ] Define the query contract before writing `Criteria`.
- [ ] Understand the **complete partition key** and clustering order of the table.
- [ ] Validate all partition key components across every dynamic query branch.
- [ ] Use exact CQL/mapped column names; never accept arbitrary column names from clients.
- [ ] Only add range filters on clustering columns within the schema's CQL capabilities.
- [ ] Do not treat `status` or `total_amount` as filter/sort columns without a supporting access path.
- [ ] Enforce explicit row limits, partition sizes, request concurrency, and paging.
- [ ] Distinguish `select` (many rows) from `selectOne` (at most one row).
- [ ] When new requirements do not fit the table, evaluate a new access table/index instead of adding `ALLOW FILTERING`.
- [ ] Verify readbacks via CQL/test instances, checking ordering and edge cases.
- [ ] Measure p95/p99 latency, timeouts, tombstones, hot partitions, and consistency effects.
- [ ] Never treat an article or example as certification of production QA/benchmark readiness.

## References

- [Spring Data Cassandra — Cassandra Template](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html).
- [Spring Data Cassandra — Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html).
- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/cassandra/object-mapping.html).
- [Spring Data Cassandra — Cassandra Configuration](https://docs.spring.io/spring-data/cassandra/reference/cassandra/configuration.html).
- [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/dml.html).
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/index.html).
