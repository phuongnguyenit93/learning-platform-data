# Repository Fragments Using Template or Driver

In **Spring Data Cassandra**, `CassandraRepository` provides common repository operations such as save, find by primary key, and delete. When an application needs a custom CQL query, requires control over driver options, or wants to package data-access logic into a reusable API, it can extend the repository using a **repository fragment**. A fragment is a small application-defined interface with its own implementation class that is composed into an existing repository.

This lesson focuses on two ways to implement fragments:

- **`CassandraOperations` / `CassandraTemplate`**: leverages Spring Data Cassandra's entity mapping and query API.
- **Java Driver `CqlSession`**: executes CQL directly, with explicit control over statements, parameters, consistency, and `Row` handling.

Both approaches must follow the Cassandra model: **query-driven table design**, filtering with proper partition keys, managing partition sizes, bounding read volume, and using paging for large results.

## 1. What Problem Do Fragments Solve?

Suppose an order management system needs up to 50 recent orders for a tenant in a specific status since a given timestamp. Operations like `save`, `findById`, and `deleteById` still belong on `CassandraRepository`. Meanwhile, `findRecentByTenantAndStatus(...)` needs tight control over CQL and performance.

You can write derived query methods, declare `@Query`, or create a fragment. A fragment fits better when:

1. The query combines multiple conditions, result mapping, or parameter validation rules.
2. You want an explicit `CassandraTemplate` or `CqlSession` implementation instead of relying on Spring Data query derivation.
3. You want to share behavior across repositories or swap data-access implementations easily.
4. You want to test custom query logic independently without extending the entire base repository.

Component composition diagram:

```text
OrderService
    |
    v
OrderRepository
    |-- CassandraRepository<OrderByStatus, OrderKey>
    |       |-- save / findById / deleteById / ...
    |
    |-- OrderSearchFragment
            |
            v
      OrderSearchFragmentImpl
            |-- Option A: CassandraOperations
            |-- Option B: CqlSession (Java Driver)
```

**One repository can compose multiple fragments.** Each fragment should represent a small, clearly named group of behaviors. The implementation class does not need to extend `SimpleCassandraRepository`.

## 2. Start from the Cassandra Query Model

Do not design the fragment first and then try to force Cassandra to execute the query. Define the access pattern and query-serving table first.

**Access pattern:** given known `tenant_id` and `status`, retrieve orders with `created_at >= since`, newest first, up to `limit` records.

A suitable table is:

```sql
CREATE TABLE orders_by_tenant_status (
    tenant_id  uuid,
    status     text,
    created_at timestamp,
    order_id   uuid,
    amount     decimal,
    PRIMARY KEY ((tenant_id, status), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Component meanings:

| Component | Role |
| --- | --- |
| `(tenant_id, status)` | **Composite partition key**; same tenant and status land in the same logical partition. |
| `created_at` | Clustering column for time-range queries and descending sort order. |
| `order_id` | Additional clustering column to disambiguate orders with identical timestamps. |
| `amount` | Returned payload column, not used in filter predicates. |

Expected CQL query:

```sql
SELECT order_id, created_at, amount
FROM orders_by_tenant_status
WHERE tenant_id = ?
  AND status = ?
  AND created_at >= ?
LIMIT ?;
```

All partition key components have equality predicates; the range on the clustering column aligns with key ordering. No `ALLOW FILTERING` is required. If a new requirement shifts to "filter all tenants by status," that is a **different access pattern** and usually warrants a dedicated read table rather than appending `ALLOW FILTERING`.

**Large partition warning:** if one tenant accumulates millions of orders in a single status, the `(tenant_id, status)` partition can grow too large. Consider adding a time bucket (e.g., `yyyymm`) to the partition key and updating query logic to read the needed buckets. Bucket sizing depends on write rate, data retention, and actual query patterns; no single partition size fits every system.

## 3. Defining the Entity and Primary Key

To use Template and `CassandraRepository`, the entity must accurately map the table's key. For composite keys, use `@PrimaryKeyClass` and `@PrimaryKey`.

Condensed example assuming Java 17+, Spring Data Cassandra 4.x, and configured Cassandra connectivity:

```java
// OrderKey.java (imports omitted)
@PrimaryKeyClass
public class OrderKey implements java.io.Serializable {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "status", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private String status;

    @PrimaryKeyColumn(name = "created_at", ordinal = 0,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.DESCENDING)
    private Instant createdAt;

    @PrimaryKeyColumn(name = "order_id", ordinal = 1,
            type = PrimaryKeyType.CLUSTERED)
    private UUID orderId;

    public OrderKey() {}

    // Add constructor, getters/setters, equals, and hashCode.
}
```

These annotations come from `org.springframework.data.cassandra.core.mapping`; `Ordering` comes from `org.springframework.data.cassandra.core.cql`. In production code, **never omit** `equals`/`hashCode` on key classes and ensure getters/setters or mapping accessors work properly.

```java
// OrderByStatus.java (imports omitted)
@Table("orders_by_tenant_status")
public class OrderByStatus {

    @PrimaryKey
    private OrderKey key;

    @Column("amount")
    private BigDecimal amount;

    public OrderByStatus() {}

    public OrderKey getKey() { return key; }
    public void setKey(OrderKey key) { this.key = key; }

    public BigDecimal getAmount() { return amount; }
    public void setAmount(BigDecimal amount) { this.amount = amount; }
}
```

When data comes from a table optimized for a read view, `OrderByStatus` can be treated as a **read model**. One order may be written to multiple tables for different access patterns; the application must explicitly define how consistency across them is maintained.

## 4. Creating the Fragment Contract and Composing the Repository

The fragment returns a DTO so the service layer does not need to know Cassandra key-mapping details.

```java
// OrderSummary.java
public record OrderSummary(
        UUID orderId,
        Instant createdAt,
        BigDecimal amount
) {}
```

```java
// OrderSearchFragment.java
public interface OrderSearchFragment {

    List<OrderSummary> findRecent(
            UUID tenantId,
            String status,
            Instant since,
            int limit
    );
}
```

```java
// OrderRepository.java
public interface OrderRepository
        extends CassandraRepository<OrderByStatus, OrderKey>,
                OrderSearchFragment {
}
```

When Spring Data builds `OrderRepository`, methods from `CassandraRepository` are backed by the base repository; `findRecent` delegates to the fragment implementation.

**Discovery convention:** an interface named `OrderSearchFragment` pairs with `OrderSearchFragmentImpl` (default `Impl` suffix). Place the implementation in a package scanned by Spring Data repositories, typically the same package or an appropriate subpackage. If you customize the implementation suffix in repository configuration, apply it consistently. Keep **only one** of the two implementations below active at a time.

## 5. Option A — Fragment Using CassandraOperations / CassandraTemplate

`CassandraTemplate` implements `CassandraOperations`. Injecting `CassandraOperations` via constructor makes code easier to test and less coupled to a concrete class.

```java
// OrderSearchFragmentImpl.java (imports omitted)
public class OrderSearchFragmentImpl implements OrderSearchFragment {

    private final CassandraOperations cassandra;

    public OrderSearchFragmentImpl(CassandraOperations cassandra) {
        this.cassandra = cassandra;
    }

    @Override
    public List<OrderSummary> findRecent(
            UUID tenantId, String status, Instant since, int limit) {

        validate(tenantId, status, since, limit);

        Query query = Query
                .query(Criteria.where("tenant_id").is(tenantId))
                .and(Criteria.where("status").is(status))
                .and(Criteria.where("created_at").gte(since))
                .limit(limit);

        return cassandra.select(query, OrderByStatus.class)
                .stream()
                .map(row -> new OrderSummary(
                        row.getKey().getOrderId(),
                        row.getKey().getCreatedAt(),
                        row.getAmount()))
                .toList();
    }

    private static void validate(
            UUID tenantId, String status, Instant since, int limit) {

        if (tenantId == null || since == null ||
                status == null || status.isBlank()) {
            throw new IllegalArgumentException("Missing query parameters");
        }
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be within [1, 100]");
        }
    }
}
```

To run this example, add the required Java/Spring imports and accessors on `OrderKey`: `getOrderId()`, `getCreatedAt()`. `CassandraOperations.select(query, OrderByStatus.class)` uses mapping metadata to convert results into entities; code does not manually read `Row`.

**Benefits of Template:**

- Reuses `@Table`, `@PrimaryKey`, converters, and type-mapping rules.
- Query API integrates cleanly with DTO/domain code and supports unit testing by mocking `CassandraOperations`.
- Avoids writing full CQL and manual row mapping for relatively straightforward queries.

**Limitations to understand:** the Query API does not alter how Cassandra processes data. Expressing a query with `Criteria` does not prove the emitted CQL is optimal. Inspect actual generated CQL, partition keys, paging plans, and load tests with realistic data volumes. Nor should Template be treated as the sole option when queries need specialized driver options.

## 6. Option B — Fragment Using CqlSession Directly

When you need full control over CQL and per-statement options, replace `OrderSearchFragmentImpl` above with an implementation using DataStax Java Driver 4 (`com.datastax.oss.driver.api.core.CqlSession`).

```java
// OrderSearchFragmentImpl.java — alternative (imports omitted)
public class OrderSearchFragmentImpl implements OrderSearchFragment {

    private static final String FIND_RECENT_CQL = """
            SELECT order_id, created_at, amount
            FROM orders_by_tenant_status
            WHERE tenant_id = ?
              AND status = ?
              AND created_at >= ?
            LIMIT ?
            """;

    private final CqlSession session;
    private final PreparedStatement findRecentStatement;

    public OrderSearchFragmentImpl(CqlSession session) {
        this.session = session;
        this.findRecentStatement = session.prepare(FIND_RECENT_CQL);
    }

    @Override
    public List<OrderSummary> findRecent(
            UUID tenantId, String status, Instant since, int limit) {

        validate(tenantId, status, since, limit);

        BoundStatement bound = findRecentStatement
                .bind(tenantId, status, since, limit)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

        ResultSet resultSet = session.execute(bound);
        List<OrderSummary> result = new ArrayList<>();

        for (Row row : resultSet) {
            result.add(new OrderSummary(
                    row.getUuid("order_id"),
                    row.getInstant("created_at"),
                    row.getBigDecimal("amount")));
        }
        return result;
    }

    private static void validate(
            UUID tenantId, String status, Instant since, int limit) {

        if (tenantId == null || since == null ||
                status == null || status.isBlank()) {
            throw new IllegalArgumentException("Missing query parameters");
        }
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be within [1, 100]");
        }
    }
}
```

Driver classes to import include `CqlSession`, `PreparedStatement`, `BoundStatement`, `ResultSet`, `Row`, and `DefaultConsistencyLevel` from `com.datastax.oss.driver.api.core` / `...cql`. In a properly configured Spring Boot app, `CqlSession` can be injected into the fragment.

Key points to note:

- `session.prepare(...)` creates a **prepared statement** once when constructing the fragment; filter values are passed via `bind(...)`, separating parameters from CQL strings.
- `LOCAL_QUORUM` is an **example consistency level for one request**, not a blind universal default. Choose consistency based on per-DC replication factor, freshness requirements, latency, and availability.
- `session.execute(...)` is a **blocking** API. In reactive applications, use the corresponding async/reactive access mechanisms instead of blocking event loops.
- When mapping `Row` manually, the author must keep column names, types, nullability, and schema evolution in sync.

**Avoid string-concatenated CQL** from inputs, such as `"WHERE status = '" + status + "'"`. Prepared statements with bind markers ensure type safety and prevent injection from filter values. Table/column names cannot use ordinary bind markers; if dynamic identifiers are truly required, enforce a strict allowlist.

## 7. Choosing Template or Driver?

| Criterion | `CassandraOperations` / `CassandraTemplate` | `CqlSession` |
| --- | --- | --- |
| Data mapping | Uses Spring Data entity mapping/converters. | Manual `Row` mapping or explicit converter usage. |
| Query expression | `Query`, `Criteria`, and Template APIs. | Explicit CQL with full control over driver-supported statements. |
| Per-statement configuration | Depends on Spring Data APIs and configuration in use. | Directly set consistency, page size, timeout, idempotence, etc. on the statement as needed. |
| Schema maintenance | Convenient once entity mapping is accurate. | Requires updating CQL, column names, and manual mapping on schema changes. |
| Unit testing | Convenient to mock `CassandraOperations`. | Driver can be mocked, though integration tests matter more. |
| Typical choice | Custom queries still largely entity-based. | Specialized CQL queries, fine-grained driver options, or optimized DTO mapping. |

Architecturally, the two approaches are not opposites: a fragment is the **contract and extension point**; Template/Driver is the **implementation choice**. A single repository can compose multiple fragments, each picking the most suitable tool.

## 8. Consistency, Paging, and Performance in Fragments

### 8.1. Consistency Does Not Mean Relational Transactions

Cassandra is a distributed system. Each read/write's consistency level specifies how many replicas must respond for that operation. For example, `LOCAL_QUORUM` requires a quorum in the local datacenter; latency and availability trade-offs differ from `LOCAL_ONE`. Observing the latest write also depends on the consistency of both write and read paths, replication factors, and failure scenarios.

Never assume all business logic inside a fragment is wrapped in a multi-row ACID transaction. For flows needing conditional updates, evaluate lightweight transactions (`IF` / Paxos) and their overhead separately; fragments do not automatically grant such atomicity.

### 8.2. Distinguishing LIMIT from Page Size

- `LIMIT 50` (or `Query.limit(50)`) caps **total maximum rows** returned by the CQL query.
- Driver page size controls **how many rows are fetched per network round-trip**; it does not mean the whole query returns only one page. Synchronous `ResultSet` iteration automatically fetches subsequent pages as you consume rows.
- For "load more" APIs, use Cassandra's paging state/cursor and bind the cursor to the exact same query and parameters. Do not fake deep pagination with SQL-style `OFFSET`; CQL does not support general offsets that way.
- When using Spring Data APIs, consider `Slice`/Cassandra-native paging instead of `Page` when total row counting is expensive or unnecessary.

Driver-level chunked reads can call `bound.setPageSize(50)` and manage paging state explicitly. That is distinct from `LIMIT`; design the response contract and cursor clearly before implementation. **Never pass another customer's or another query's paging state directly without validation.**

### 8.3. Controlling the Read Path

- Filter conditions must align with partition keys; verify emitted CQL does not trigger `ALLOW FILTERING`.
- Enforce input bounds: reasonable `limit`, bounded time windows, valid `status` format.
- Monitor partition size distribution, tombstones, read latency, and timeouts under load.
- Plan table evolution when new access patterns emerge; Cassandra routinely uses denormalization.
- Only rely on ordering supported by clustering keys; never expect arbitrary sorting across partitions.

## 9. Testing and Debugging

A fragment should be tested at **two levels**:

**Unit tests** focus on implementation logic: validating `limit`, null/blank arguments, DTO mapping, and proper calls to `CassandraOperations` or the driver. For instance, mock `CassandraOperations.select(...)` to verify the fragment returns expected `OrderSummary` objects from stub entities.

**Integration tests** run against real Cassandra (e.g., via Testcontainers), creating matching schemas and representative data. At minimum verify:

1. Two tenants sharing the same `status` never see each other's data.
2. The `created_at >= since` boundary works accurately and respects clustering order.
3. `limit` caps row counts properly; rows sharing identical timestamps are still disambiguated by `order_id`.
4. CQL runs without `ALLOW FILTERING` and without key-restriction errors.
5. Selected consistency levels work against the test environment's replication factor.
6. If paging is used, cursor continuation neither drops nor duplicates rows on stable test data. Under concurrent updates, document the consistency guarantees promised by the API.

Common errors:

| Symptom | Cause to Check | Resolution |
| --- | --- | --- |
| `No property ... found` on repository startup | Spring Data tried deriving a query because it didn't detect the fragment implementation. | Check `extends OrderSearchFragment`, class name `OrderSearchFragmentImpl`, package scanning, and bean registration. |
| `InvalidQueryException` on partition/clustering keys | Query lacks full partition key or uses conditions incompatible with clustering order. | Compare CQL against DDL; add/adjust read table if access pattern differs. |
| Driver reads succeed but Template mapping fails | Entity/key mapping has mismatched names, column types, or converters. | Inspect `@Table`, `@PrimaryKeyClass`, `@PrimaryKeyColumn`, getters, and constructors. |
| High latency or timeouts despite `LIMIT` | Large partitions, heavy tombstones, mismatched consistency, or multi-page scans. | Measure partition sizes, inspect traces/metrics, tune data model, and bound query scope. |
| Missing or unexpected results | Wrong timestamp boundary, read/write consistency mismatch, or read-table sync lag. | Inspect write path, denormalization rules, timezones, and consistency levels. |
| Duplicate bean or undefined behavior | Two implementations of the same fragment/method exist simultaneously. | Keep only one active `OrderSearchFragmentImpl`, configuring beans explicitly if needed. |

## 10. Practice Exercises

1. Implement `findRecent` using `CassandraOperations`, using the example table and entity. Test with data across multiple tenants and statuses.
2. Swap the implementation to `CqlSession` with a prepared statement and compare generated CQL, row counts, ordering, and DTO results.
3. Add `bucket_yyyymm` to the partition key to avoid oversized partitions. Describe how an API fetches recent orders across multiple buckets while keeping request counts and row counts bounded.
4. Design an endpoint returning 50 results per call and a cursor for subsequent calls. Explain why paging state fits better than a "page 1000" API with arbitrary offsets.

## 11. Key Takeaways

**Repository fragments** let you extend `CassandraRepository` by cohesive behavior groups without bloating repository interfaces or leaking CQL details into services. Choose `CassandraOperations` when leveraging entity mapping and the Query API; choose `CqlSession` when fine-grained CQL or driver options are required. Either way, query correctness and performance are primarily governed by **partition keys, clustering keys, consistency, paging, and query-driven data modeling**.
