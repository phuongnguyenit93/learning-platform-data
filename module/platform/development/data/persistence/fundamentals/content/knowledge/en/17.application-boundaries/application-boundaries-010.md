# Distinguishing Helpful Abstractions from Hidden Query Costs

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the role of repositories/DAOs, ORMs, and data access interfaces in separating business logic from storage details.
2. Spot when a "simple" API generates **multiple SQL statements, excessive rows/columns, hidden queries, or prolonged transactions**.
3. Analyze **N+1 queries**, lazy/eager loading, row-multiplying joins, pagination, streaming, caching, and abstraction limits.
4. Design persistence methods that explicitly expose result shapes, row limits, transaction scope, and cost expectations.
5. Inspect actual SQL, use `EXPLAIN (ANALYZE, BUFFERS)`, metrics, and integration tests to choose approaches suited to the workload.
6. Preserve correctness and security while optimizing: tenant constraints, consistency across multiple reads, transactions, retries, and limiting sensitive data.

This lesson belongs to the **Application Boundaries** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module studies durable storage from data models, schemas, queries, and indexes to transactions, isolation, and concurrency control. In Java, learners must design persistence boundaries so business code stays readable **while** operators still retain visibility into costs, connection errors, schema evolution, security, backups, and performance.

## 1. What Is a Helpful Abstraction?

A good abstraction lets callers focus on what the business wants to accomplish rather than every JDBC and SQL detail. For example, a service simply asks:

~~~java
List<OrderSummary> recentOrders(long tenantId, int limit);
~~~

Instead of opening connections, binding parameters, managing `ResultSet`, and mapping rows to DTOs in multiple places across code. This interface hides **execution mechanics**, while clearly stating:

- Returned data type: `OrderSummary`, not an entire entity tree.
- Scope: orders belonging to a tenant whose access has been verified.
- Bound: maximum row count dictated by `limit` and enforced server-side.
- Semantics: "recent" requires deterministic ordering, such as `created_at DESC, id DESC`.

The repository may use JDBC, JPA/Hibernate, or another technology. If multiple parts of the system must know how to close statements, handle `SQLException`, or map schema columns, the abstraction is not isolating infrastructure well.

By contrast, **hiding query costs** happens when a seemingly cheap call secretly triggers hundreds of queries, loads millions of records, or holds connections open while processing data in application memory.

| Helpful Abstraction | Abstraction Hiding Costs |
| --- | --- |
| `findRecentSummaries(tenantId, limit)` returns bounded DTOs | `findAll()` followed by Java filtering, sorting, and taking 20 items |
| `countPending(tenantId)` returns a single aggregate value | Loads all orders, constructs entities, and counts in heap |
| `loadOrderDetails(orderId)` explicitly requests details | `getOrder()` returns entity and serialization traverses lazy relations |
| `reserveStock(id, quantity)` uses conditional `UPDATE` | `getStock()`, mutates object, and implicitly hopes no lost update occurs |
| Methods clarify transaction boundary or leave ownership to service | Repository silently opens/commits sub-transactions inside a bigger flow |
| SQL and row/column counts are measurable and explainable | Costs spike unpredictably as items grow, serializers change, or cache warms/cools |

**The goal is not writing as much raw SQL as possible.** The goal is an API delivering accurate business behavior while keeping round trips, transferred data, and SQL database impact observable.

## 2. What Makes Up the Cost of a Query?

Data-read latency is rarely just "the time the DB runs `SELECT`." An intuitive breakdown:

~~~text
Persistence call duration
    = waiting to borrow a connection
    + network request / response transfer
    + DB SQL parse / plan / execute
    + CPU, I/O, sort, join, lock waits
    + transferring result rows
    + mapping data into objects / DTOs
    + connection hold time and related processing
~~~

These components can overlap in practice; this is a checklist of things to watch, not an exact additive formula for every driver. When an operation issues sequential SQL statements, **round-trip latency** repeats on every call even if each individual query is fast.

Costs also span multiple dimensions:

| Cost Dimension | Question to Ask |
| --- | --- |
| SQL count | How many statements does one API call trigger on each path, cold cache vs. warm cache? |
| Rows read/processed by DB | How many rows does SQL scan, join, and sort before `LIMIT` applies? |
| Rows/columns transferred | Is the DB returning more data than the screen/API needs? |
| I/O and buffer cache | Are suitable indexes used, and what are buffer hits vs. reads? |
| Latency distribution | Do p95/p99 degrade for large tenants or under high concurrency? |
| Write overhead | Does the ORM emit extra `INSERT`/`UPDATE`s, needless flushes, or maintain excessive indexes? |
| Connection/transaction resources | Are connections held long enough to exhaust pools or increase lock contention? |
| Correctness | Must two reads share one snapshot? Are tenant security filters still applied? |

One repository call does not equal one query. Conversely, **a single SQL query is not guaranteed to be cheap**: it can multiply rows across joins, sort huge sets, evaluate expensive functions, or ship oversized payloads.

## 3. Running Example: An Order List API

Suppose a Java system has a simple PostgreSQL schema:

~~~sql
CREATE TABLE orders (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id    BIGINT NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status       TEXT NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL CHECK (total_amount >= 0)
);

CREATE TABLE order_items (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id   BIGINT NOT NULL REFERENCES orders(id),
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(14, 2) NOT NULL CHECK (unit_price >= 0)
);
~~~

The API must return the **20 most recent orders for a tenant**, each showing ID, timestamp, total amount, and line-item count. The screen **does not need** individual `OrderItem` rows.

An efficient query expresses the exact need: limit to 20 orders first, count items for those orders, and return only the four required fields. Let us compare abstractions that can implement this.

### 3.1. Easy to Write, Yet Potentially Over-Fetching

~~~java
// Java pseudocode; findAll() here assumes loading all entities.
return orderRepository.findAll().stream()
        .filter(order -> order.getTenantId() == tenantId)
        .sorted(comparingCreatedAtAndIdDescending())
        .limit(20)
        .map(this::toSummary)
        .toList();
~~~

Despite being only a few lines of code, it can:

- Pull every order across all tenants from the DB into Java, wasting memory and bandwidth.
- Filter, sort, and limit **after** data has already been transferred.
- Create authorization risks if another code path accidentally returns entities before tenant filtering.
- Trigger extra queries inside `toSummary()` when calling `order.getItems()` on a lazy association.
- Hold transactions/connections longer, lowering concurrent request throughput.

Lines of Java code do not represent the amount of work the database must perform. Push `WHERE tenant_id = ?`, `ORDER BY`, and `LIMIT` down to the DB query whenever semantics allow.

## 4. N+1 Queries: One Abstraction Triggering Many Follow-Up Queries

Suppose JPA has `OrderEntity` with a lazily mapped `items` collection. Code like this appears easily:

~~~java
List<OrderEntity> orders = entityManager.createQuery(
        """
        SELECT o
        FROM OrderEntity o
        WHERE o.tenantId = :tenantId
        ORDER BY o.createdAt DESC, o.id DESC
        """,
        OrderEntity.class)
    .setParameter("tenantId", tenantId)
    .setMaxResults(20)
    .getResultList();

for (OrderEntity order : orders) {
    int count = order.getItems().size();
    // Populate count and order fields into DTO...
}
~~~

If collections are uninitialized and default fetch settings issue separate queries, this can generate:

~~~text
1  SELECT fetching 20 newest orders
20 SELECTs fetching items per order_id
--------------------------------------
21 SQL round trips for one API request
~~~

This is an **N+1 query**: one query for the parent list plus N queries for each parent's related rows. When a screen fetches 50 orders, round trips can jump to 51. Actual counts depend on mapping, fetch strategy, caching, batch size, and provider implementation; **it is not always literally N+1**. Always observe real emitted SQL rather than guessing from `@Lazy` annotations alone.

If each DB round trip takes 3 ms, 21 sequential round trips add substantial network latency compared to one or two queries. These numbers are **illustrative**, not benchmark measurements, and exclude CPU, joins, payload transfer, or cache state.

### 4.1. Why Is Lazy Loading Still Useful?

Lazy loading defers loading related data until actually accessed. For a page showing order header fields **without reading items**, it effectively avoids over-fetching. The trouble is that **where and how often** lazy loading triggers can be invisible to callers.

For instance, JSON serialization calling `order.getItems()` can fire unexpected queries, or throw errors once the persistence context closes. Enabling Open Session in View to avoid lazy-loading errors shifts DB access into controller/serializer response rendering, making query boundaries and session hold times hard to observe.

Never switch all associations to `EAGER` as a default. Doing so can over-fetch massively, generate wide joins, or trigger extra secondary queries depending on mappings and providers.

### 4.2. Ways to Fix N+1

| Option | Meaning | What to Evaluate |
| --- | --- | --- |
| Query-specific DTO/projection | Fetch only fields and aggregates needed by screen | More tailored SQL; DTO mapping must be maintained |
| Fetch join / entity graph | Preload required associations | On collections can multiply rows and duplicate parent data; paging needs extra care |
| Batch fetching | Group lazy loads into fewer `SELECT`s by ID batches | Depends on provider, configuration, and batch size |
| Two-step: fetch paged IDs, then load relations with `IN (...)` | Separates parent pagination from loading children | Two SQL round trips; must handle sorting and snapshots |
| Keyed cache | Cut repeated reads for slowly changing data | Invalidation, TTL, consistency, and memory pressure |

Multi-table `JOIN`s are not always fastest. A `JOIN FETCH` over a collection returns one SQL row per item, repeating parent order columns. Across multiple collections, join fan-out explodes; paging directly over a collection fetch join in JPA/Hibernate can trigger warnings or fall back to in-memory pagination depending on configuration. **Never assume `setMaxResults(20)` fetches only 20 orders in the DB when a collection fetch join is present.**

## 5. A SQL Design Tailored to the Screen's Needs

To fetch only the **item count** per order, constructing `OrderItem` objects is unnecessary. In PostgreSQL, limit orders first and then aggregate:

~~~sql
SELECT o.id,
       o.created_at,
       o.total_amount,
       COUNT(oi.id) AS item_count
FROM (
    SELECT id, created_at, total_amount
    FROM orders
    WHERE tenant_id = ?
    ORDER BY created_at DESC, id DESC
    LIMIT ?
) AS o
LEFT JOIN order_items AS oi ON oi.order_id = o.id
GROUP BY o.id, o.created_at, o.total_amount
ORDER BY o.created_at DESC, o.id DESC;
~~~

Advantages:

- `tenant_id` filters in the DB.
- Picks the 20 newest orders **before** joining `order_items`.
- Does not ship all `order_items` fields to Java.
- Returns only fields required by the response; `COUNT(oi.id)` yields 0 for empty orders thanks to `LEFT JOIN`.

Candidate indexes worth measuring:

~~~sql
CREATE INDEX idx_orders_recent_per_tenant
ON orders (tenant_id, created_at DESC, id DESC);

CREATE INDEX idx_order_items_by_order
ON order_items (order_id);
~~~

`orders.id` is already indexed as primary key in PostgreSQL. An index on `order_items.order_id` helps look up items by order ID; PostgreSQL **does not automatically create an index on foreign-key columns**. Indexes still increase write overhead and storage, so measure real workloads before adding them.

The SQL above is **one option**. If those 20 orders each have hundreds of thousands of items, counting directly from `order_items` can still incur heavy reads; when data and requirements warrant it, consider controlled maintained counters, materialized views, or dedicated aggregation strategies. Each trades read cost against write cost and consistency complexity.

### 5.1. A Java/JDBC Repository with Explicit Costs

Example using Java 17, `DataSource`, and a query containing filtering, sorting, and limits:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class OrderSummaryRepository {
    public record OrderSummary(
            long id,
            Instant createdAt,
            BigDecimal totalAmount,
            long itemCount) {}

    private final DataSource dataSource;

    public OrderSummaryRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<OrderSummary> recent(long tenantId, int requestedLimit)
            throws SQLException {
        int limit = Math.max(1, Math.min(requestedLimit, 100));

        String sql = """
            SELECT o.id, o.created_at, o.total_amount,
                   COUNT(oi.id) AS item_count
            FROM (
                SELECT id, created_at, total_amount
                FROM orders
                WHERE tenant_id = ?
                ORDER BY created_at DESC, id DESC
                LIMIT ?
            ) AS o
            LEFT JOIN order_items AS oi ON oi.order_id = o.id
            GROUP BY o.id, o.created_at, o.total_amount
            ORDER BY o.created_at DESC, o.id DESC
            """;

        List<OrderSummary> result = new ArrayList<>();

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setLong(1, tenantId);
            statement.setInt(2, limit);

            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    result.add(new OrderSummary(
                            rows.getLong("id"),
                            rows.getTimestamp("created_at").toInstant(),
                            rows.getBigDecimal("total_amount"),
                            rows.getLong("item_count")));
                }
            }
        }
        return result;
    }
}
~~~

This repository makes clear that the API returns **at most 100 summaries**, without creating entity collections prone to later lazy loading. `try-with-resources` releases `ResultSet`, statement, and connection once data is materialized. Never return a `ResultSet` or connection-backed stream to controllers without an explicitly designed resource lifecycle.

This snippet omits authorization code: the service layer must verify the caller may access that tenant, or enforce DB-level access policies. SQL parameter binding prevents injection, **not unauthorized tenant access**.

### 5.2. Even Single SQL Statements Must Be Verified

You can inspect with:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT o.id, o.created_at, o.total_amount,
       COUNT(oi.id) AS item_count
FROM (
    SELECT id, created_at, total_amount
    FROM orders
    WHERE tenant_id = 42
    ORDER BY created_at DESC, id DESC
    LIMIT 20
) AS o
LEFT JOIN order_items AS oi ON oi.order_id = o.id
GROUP BY o.id, o.created_at, o.total_amount
ORDER BY o.created_at DESC, o.id DESC;
~~~

Reading the plan reveals `Index Scan`, `Nested Loop`, `Hash Join`, `Aggregate`, and `Sort` nodes; never assume in advance which plan the engine picks. Inspect `actual rows`, `Buffers: shared hit/read`, `Execution Time`, row estimates, and table scans. `EXPLAIN ANALYZE` **actually executes the query**; even for `SELECT`, it consumes resources and must be used carefully on loaded systems.

Measure total **API** cost—including connection borrowing, statement prep, network, and object mapping—not just DB execution time of a single query.

## 6. Abstractions That Hide Pagination Visibility

A hazardous pattern:

~~~java
List<OrderEntity> orders = repository.findAll();
return orders.stream()
        .filter(o -> o.getTenantId() == tenantId)
        .limit(20)
        .toList();
~~~

`limit(20)` in Java runs only after `findAll()` returns everything. It does not restrict how many rows the database reads and transfers. On large datasets, it spikes heap usage, GC pressure, and connection hold times.

Push `WHERE`, `ORDER BY`, and `LIMIT`/paging into the DB. Ensure deterministic tie-breaking when timestamps collide, e.g.:

~~~sql
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = ?
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 1000;
~~~

High `OFFSET` forces the DB to scan/discard many rows before returning results, and inserts/deletes between page requests can cause duplicates or skipped rows. For "most recent" lists, **keyset pagination** works well:

~~~sql
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = ?
  AND (created_at, id) < (?, ?)
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

In PostgreSQL, row comparison `(created_at, id) < (?, ?)` matches the descending sort when comparison keys are non-NULL; parameters represent the **cursor** from the last row of the prior page. Page 1 omits the cursor condition. If business rules require a frozen snapshot across pages, keyset pagination **does not create a cross-request snapshot** on its own; define behavior explicitly when rows are inserted or edited mid-pagination.

A helpful repository can expose `findRecentAfter(tenantId, cursor, pageSize)` rather than offering only `findAll()` and forcing callers to paginate over objects.

## 7. A Short Abstraction Can Cause Repeated Data Loads

### 7.1. ORM Dirty Checking and Flush

Inside a JPA-managed transaction, field mutations on managed entities are tracked and synced to the DB at flush. This reduces boilerplate `UPDATE` code and makes domain models feel natural. However:

- `persist()` does not mean SQL was already sent or the transaction committed.
- `flush()` can emit many `INSERT`/`UPDATE` statements depending on persistence context and mappings.
- `flush()` is not `COMMIT` and does not guarantee crash durability.
- An operation with cascades and large associations can emit far more SQL than callers expect.
- With SQL logging enabled, **count actual emitted statements** rather than counting mutated Java entities.

For example, an "update order" request might alter one row's status, yet if code replaces an entire item collection and calls `save()`, the ORM may emit many SQL statements on child tables depending on mapping/cascade/orphan removal. Inspect actual emitted SQL and what data truly changed.

### 7.2. `save()` Is Not a Contract for "One `UPDATE`"

Depending on ORM/provider, `save(entity)` can involve state lookups, entity-graph merging, version checks, flushes, and extra SQL. Never claim `save()` always issues a single `INSERT` or `UPDATE`. For conditional increments or status transitions, an **atomic conditional SQL update** makes logic explicit and cuts round trips:

~~~sql
UPDATE products
SET stock = stock - ?
WHERE id = ?
  AND stock >= ?;
~~~

The repository returns updated row counts so the service knows whether the update succeeded. When an operation spans multiple tables, place the statements inside the same transaction. Deducting stock by loading an entity, computing a new number in Java, and calling `save()` invites lost updates without proper concurrency controls.

## 8. Transactions Are Business Boundaries, Not Invisible Details

A common design:

~~~text
HTTP request
    -> Business service
        -> Repository reads state
        -> Repository updates inventory
        -> Repository creates order
        -> COMMIT
    -> HTTP response
~~~

If each repository opens its own connection and auto-commits, inventory deduction can commit before order creation. A failure creating the order leaves inconsistent state. **Helpful abstractions** let the service own the transaction across the whole business flow while repositories participate in the caller-managed transaction/connection.

Conceptual Spring example:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CheckoutService {
    private final InventoryRepository inventory;
    private final OrderRepository orders;

    public CheckoutService(
            InventoryRepository inventory,
            OrderRepository orders) {
        this.inventory = inventory;
        this.orders = orders;
    }

    @Transactional
    public void checkout(CheckoutCommand command) {
        boolean reserved = inventory.reserve(command);
        if (!reserved) {
            throw new IllegalStateException("Insufficient stock");
        }
        orders.create(command);
    }
}
~~~

`InventoryRepository`, `OrderRepository`, and `CheckoutCommand` are hypothetical application types. The snippet illustrates where transactions are declared and **is not a standalone compilable program**. Verify all repositories share the same transaction manager/datasource; self-invocation in common proxy mode can skip `@Transactional`, and checked-exception rollback rules require explicit configuration.

`checkout()` can return from its method body before the transaction interceptor completes commit. Never emit events or send emails inside the transaction as if commit already succeeded; use after-commit synchronization, outbox, or an appropriate coordination mechanism.

### 8.1. One vs. Multiple `SELECT`s: Consistency Differs

Solving N+1 using **two SQL queries** (querying order IDs then querying items for those IDs) cuts round trips, yet under PostgreSQL `READ COMMITTED`, two ordinary `SELECT`s can observe **two different snapshots** if another transaction commits in between.

If a screen tolerates point-in-time approximate consistency, that trade-off may be fine. If a report must observe one consistent state, consider a single SQL statement, suitable snapshot isolation such as `REPEATABLE READ`, or a different aggregation design. Never assume multiple SQL queries inside a `READ COMMITTED` transaction share one snapshot.

## 9. Caching Speeds Up APIs Yet Changes Data Semantics

A `getById()` method may skip sending SQL on a second call due to ORM first-level cache, second-level cache, or application caching. This helps when aligned with freshness requirements, but introduces consequences:

- Running tests with warm caches can mask N+1 queries or skew query-count estimates.
- Caches can serve stale data after another instance commits a transaction.
- Tenant data must be partitioned and permission-checked properly inside cache keys/policies.
- Invalidation can be harder to maintain than querying the database.
- A cache-miss stampede can cause many concurrent requests to reload data simultaneously, spiking SQL load.

Evaluate both **cache hits** and **cache misses**, especially on service restarts or simultaneous expirations. Low cost on a cache hit does not prove the underlying persistence structure is healthy.

## 10. What Should a Persistence Interface Expose?

You do not need SQL details in every method name. Still, a good API lets callers and reviewers see important constraints.

| Contract Aspect | Clear Expression | Risk When Hidden |
| --- | --- | --- |
| Result type | Small DTO/projection; entities only when mutating graphs | Unexpected lazy loading or serialization leaks |
| Result size | `limit`, page size, cursor, server-enforced caps | Unbounded scans and memory pressure |
| Tenant/auth scope | `tenantId` or verified policy within transaction | Over-broad queries or cross-tenant data leaks |
| Transaction boundary | Service owns atomic business unit; repositories join same manager | One operation split into multiple commits |
| Data freshness | Explicit snapshot/cache/staleness contract | Inconsistent numbers across reads |
| Write outcomes | Return affected row counts, versions, or conflict results | Hidden lost updates/invariant violations |
| Errors and retries | Error classification, idempotency keys, indeterminate outcomes | Retries duplicating rows or masking schema bugs |
| Expected cost | Observable query count, rows/bytes, p95 per operation | Adding an API field multiplies DB load unexpectedly |

**Naming by intent**, not by table:

~~~java
public interface OrdersReadPort {
    List<OrderSummary> recentSummaries(
            long tenantId, int limit);

    Optional<OrderDetails> loadDetails(
            long tenantId, long orderId);
}

public interface InventoryWritePort {
    boolean reserveIfAvailable(
            long tenantId, long productId, int quantity);
}
~~~

These interfaces state contracts only, without implementations. Not every domain needs CQRS or split interfaces; in small modules, a single unified repository can suffice. Still, separating **DTO-optimized read paths** from **invariant-enforcing write paths** helps avoid reusing one entity graph for every use case.

## 11. Measuring and Verifying Abstractions with Evidence

### 11.1. Inspect the SQL Actually Emitted

When using JPA/Hibernate, enable SQL logging/tracing in an appropriate test environment and count statements for **a real request**, rather than looking only at JPQL. Watch for SQL emitted when accessing lazy properties, serializing JSON, or calling repositories inside loops.

In PostgreSQL, use `pg_stat_statements` if enabled and properly configured, paired with `EXPLAIN (ANALYZE, BUFFERS)` on key queries. On the Java side, track connection acquisition latency, connection hold time, query counts, rows read, and endpoint p95/p99.

Logging caution: SQL can contain PII, identifiers, or sensitive parameters. Enable detailed logging only where needed, mask or scrub sensitive values, and follow retention policies.

### 11.2. Designing a Meaningful N+1 Test

In an integration test with a test database:

1. Seed **20 orders**, each with at least one item, including one large tenant and one small tenant.
2. Clear or disable caches per test config to observe real DB paths cold.
3. Call the order-summary API; count SQL statements at the DB access layer or ORM metrics.
4. Compare an implementation iterating lazy collections against a projection/aggregate or batch-fetch implementation.
5. Verify **DTO correctness**, not just query counts: orders with zero items return count 0, sorting is deterministic, and no other tenant's data leaks.
6. Test multiple list sizes such as 1, 20, and 100; confirm SQL counts and latency do not scale unexpectedly.
7. Also measure p95/p99 and transferred bytes/rows under larger datasets; one heavy SQL query is not automatically better than a few moderate ones.

An inflexible rule like "every request may run only one SQL statement" can distort designs unnecessarily. The goal is catching **unintended cost growth**, preventing regressions, and meeting SLA/SLO targets rather than minimizing statement count absolutely.

### 11.3. Account for Skewed Data Distributions

In multi-tenant systems, one tenant might have 50 orders while another has millions. An API can look fast on a small tenant and crawl on a large tenant running the exact same SQL. Inspect statistics, indexes, selectivity, key ordering, and execution plans across varied distributions.

When adding indexes, measure `INSERT`/`UPDATE` overhead and storage size. When adding caching, evaluate freshness and invalidation. When switching to bulk queries, check transaction isolation. **Every performance optimization must preserve promised business semantics.**

## 12. Common Misconceptions

**"Fewer lines of Java means fewer database operations."** One getter on a lazy entity or `findAll()` can trigger dozens of SQL statements or massive data transfers.

**"One repository call always equals one SQL statement."** ORMs can emit multiple SQL statements due to relationships, flushes, merges, cascades, or fetch strategies.

**"Lazy loading is always slow."** When related data is unneeded, lazy loading saves work. The problem is hidden queries inside loops and unmonitored access points.

**"Changing every association to EAGER fixes N+1."** It can cause massive over-fetching, join fan-outs, or extra secondary queries. Choose fetch strategies per use case.

**"Collection JOIN FETCH plus LIMIT always returns 20 orders."** Paginating over one-to-many associations causes issues; inspect emitted SQL and provider warnings.

**"One SQL query is always faster than two."** One query may perform heavy joins/sorts; two queries may observe inconsistent snapshots under `READ COMMITTED`. Compare total cost and consistency requirements.

**"Inside a transaction, every SELECT shares the same snapshot."** In PostgreSQL `READ COMMITTED`, ordinary `SELECT`s use per-statement snapshots. When consistency across multiple queries is needed, review isolation levels.

**"Caching eliminates the need to optimize queries."** Cache misses, cold starts, evictions, and thundering herds still hit query paths; caching also demands freshness policies.

**"Adding an index fixes every slow abstraction."** Indexes do not fix N+1 network round trips, over-fetched rows/columns, or long-held transactions.

**"DAOs should hide every detail so callers never have to think."** DAOs should hide JDBC and physical schemas, while surfacing business-relevant constraints affecting results, costs, and consistency.

## 13. Practice Exercises

**Exercise 1 — Analyze a repository method.** A `findAllOrders()` method returns all `OrderEntity` instances; the controller filters by tenant, calls `order.getItems().size()`, and takes the newest 20. List the query, memory, authorization, and consistency costs that can arise. Redesign the API pushing projection, filtering, and limit to the database.

**Exercise 2 — Propose two N+1 fixes.** With 20 orders averaging 10 items each, compare an aggregate SQL query returning counts against loading 20 orders and batch-loading items. If the screen needs only `itemCount`, which is simpler on payload and why? If the screen must display every item, does the choice change?

**Exercise 3 — Pagination.** Given `ORDER BY created_at DESC LIMIT 20 OFFSET 100000`, explain why high `OFFSET` is costly. Rewrite using a `(created_at, id)` cursor and analyze behavior when new orders insert between requests.

**Exercise 4 — Transaction boundaries.** A service calls `reserveStock()` then `createOrder()`; each repository opens its own connection and auto-commits. If order creation fails, what state can persist? Design a service-owned transaction handling rollback and uncertain commit responses.

**Exercise 5 — Reading `EXPLAIN`.** For the SQL in Section 5, run `EXPLAIN (ANALYZE, BUFFERS)` on a test PostgreSQL instance before and after creating the suggested indexes. Record row counts, buffer pages read, duration, chosen join type, and which queries benefit. Also measure write throughput to observe index maintenance cost.

**Exercise 6 — Query budget.** Pick a real endpoint in a Java application: list cache hit/miss paths, SQL counts, rows transferred, p95 query time, p95 API time, and active connections. Set cost alert thresholds per SLO; explain why a single fixed query-count limit shouldn't apply blindly to every endpoint.

## Takeaways

**Helpful abstractions hide implementation mechanics while keeping semantics, data bounds, transaction boundaries, and major costs transparent.** Repositories, ORMs, DTOs, caches, and Java interfaces keep code maintainable; yet when an abstraction makes N+1 queries, over-fetching, unexpected lazy loading, in-memory pagination, or split commits invisible, it is hiding costs and risks.

When designing persistence, start from the data and invariants a use case genuinely needs, push filtering/limiting/aggregation to the database where fitting, inspect real SQL and execution plans, and verify correctness in Java. Good APIs let you swap storage implementations without forcing application users to pay unexpected costs.
