# When to Use JPA, JDBC, or Combine Multiple Access Approaches

In a Java application working with a relational database, **JPA** and **JDBC** address different parts of the data access problem. The right choice depends on whether the application needs to manage business object lifecycles, execute specialized SQL, process large volumes, or combine those needs.

This lesson in the **ORM Fundamentals** topic helps you understand trade-offs, choose tools per processing flow, and combine JPA with JDBC while maintaining control over transactions, data state, and performance.

## 1. Understanding the Roles of JPA and JDBC Accurately

### JDBC: Direct Communication via SQL

JDBC (Java Database Connectivity) is the standard Java API for connecting and sending statements to a database. Developers explicitly write SQL, bind parameters, read a `ResultSet`, map rows into Java objects, and manage resources.

A JDBC-only example:

```java
record CustomerRow(long id, String email) {}

Optional<CustomerRow> findCustomer(DataSource dataSource, long id)
        throws SQLException {
    String sql = "SELECT id, email FROM customers WHERE id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {

        statement.setLong(1, id);

        try (ResultSet rs = statement.executeQuery()) {
            if (!rs.next()) {
                return Optional.empty();
            }
            return Optional.of(
                    new CustomerRow(rs.getLong("id"), rs.getString("email"))
            );
        }
    }
}
```

`PreparedStatement` separates parameters from SQL structure and helps prevent SQL injection for bound **values**. `try-with-resources` closes `ResultSet`, `PreparedStatement`, and `Connection` properly. The snippet works independently of Spring; in an application with Spring-managed transactions, use tools that participate in Spring's transaction rather than opening raw connections directly inside business flows.

The **Spring JDBC** library (`JdbcTemplate`, `NamedParameterJdbcTemplate`) still uses JDBC underneath while removing boilerplate for closing resources, binding parameters, and exception translation. In practice, when saying "choose JDBC" in a Spring application, `JdbcTemplate` is often preferred before writing raw JDBC.

### JPA: Working with Entities and Their State

JPA (Jakarta Persistence) is the Object–Relational Mapping (ORM) **specification**. Hibernate is a popular provider implementing JPA; Spring Data JPA builds a repository layer, pagination, and declarative queries on top of JPA. These three names are related but not synonymous.

With JPA, we model records as `@Entity`, define relationships between entities, and let `EntityManager` / the provider track changes inside a *persistence context*:

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private Status status;

    @Column(name = "total_amount", nullable = false)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Version
    private long version;

    protected PurchaseOrder() { } // JPA requires a no-arg constructor.

    public void markPaid() {
        if (status != Status.PENDING) {
            throw new IllegalStateException("Order is not pending");
        }
        status = Status.PAID;
    }
}

enum Status {
    PENDING, PAID, CANCELLED, EXPIRED
}
```

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {
}
```

Inside a `@Transactional` method, when the repository returns a managed entity, calling `order.markPaid()` mutates Java state. The provider can detect the change (*dirty checking*) and emit an `UPDATE` statement at `flush`. `@Version` enables concurrency control via *optimistic locking* when updating through JPA.

This saves most CRUD boilerplate, while also introducing concepts you must understand: managed/detached entities, lazy loading, flushing, relationships, generated queries, and persistence context memory usage.

## 2. Comparing Trade-Offs

| Criterion | JPA / ORM | JDBC / Spring JDBC |
|---|---|---|
| Primary paradigm | Entities, relationships, state transitions | SQL and row/column result sets |
| CRUD and business flows | Convenient when many related entities have state-transition rules | Requires explicit SQL and data mapping |
| Complex reporting and aggregations | Has JPQL, Criteria, projections, and native queries, though some queries are awkward | Expresses SQL, CTEs, window functions, and DB-specific queries directly |
| SQL control | Configurable and tunable, yet generated SQL must be monitored | Full direct control over the SQL written |
| Object state management | Persistence context, dirty checking, cascade, optimistic locking | No automatic entity tracking or change updates |
| Mapping cost | Reduces manual code yet incurs ORM overhead and over-fetching risk | Usually manual DTO mapping; easy to select exact columns |
| Maintainability | Suitable when the domain model is stable and logic is object-oriented | Suitable when data contracts are defined primarily in SQL |
| Performance optimization | Offers batching, projections, fetch strategies; requires tuning and measurement | Easy to craft optimal SQL per case; still depends on DB, indexes, network |
| Cross-DB portability | Relatively uniform access API, still has dialect differences | DB-specific SQL can create vendor lock-in |

**There is no rule that "JDBC is always faster than JPA"**: JPA can perform efficiently with well-designed queries; JDBC can still be slow if SQL, indexes, or DB call patterns are poor. Comparisons are meaningful only under the same data, load, and business requirements.

## 3. When Should You Prefer JPA?

### 3.1. Business Logic Working with Stateful Lifecycles

Example: an order transitions from `PENDING` to `PAID` and then `SHIPPED`; the order has order lines, a customer, and status history. JPA fits well when logic repeatedly reads an entity, checks invariants, mutates state, and persists it.

Main benefits:

- Java model stays close to domain language: `Order`, `OrderItem`, `Customer`.
- Repositories and mappings eliminate repetitive CRUD SQL.
- Persistence context tracks changes on managed entities within a transaction.
- `@Version`, lifecycle callbacks, and cascades can be used where genuinely appropriate.
- Integrates cleanly with service-level transactions for consistent multi-step operations.

Example state-controlling service:

```java
@Service
public class PaymentService {
    private final PurchaseOrderRepository orders;

    public PaymentService(PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void markPaid(long orderId) {
        PurchaseOrder order = orders.findById(orderId)
                .orElseThrow(() -> new IllegalArgumentException(
                        "Order not found: " + orderId));

        order.markPaid();
        // No manual UPDATE needed:
        // provider flushes changes on the managed entity.
    }
}
```

This snippet illustrates Spring Data JPA, Spring transactions, and the entity/repository classes from earlier; Spring imports are omitted to focus on the mechanism.

### 3.2. Applications with Rich CRUD and Clear Relational Models

Screens managing catalogs, customers, orders, order details, or settings typically have relatively stable data structures. JPA with repositories, pagination, and projections lowers development effort.

However, **using entities for updates** does not mean every read query must load full entities. For large lists, select only needed columns via DTO projections; use pagination; design association loading deliberately via `JOIN FETCH` / `@EntityGraph` when appropriate.

### 3.3. Situations Requiring Caution with JPA

- **N+1 queries:** fetching a list and accidentally triggering an extra query per element when accessing lazy associations.
- **Loading overly large object graphs:** multiple eager associations or uncontrolled fetch joins can multiply rows and inflate memory.
- **Bloated persistence context:** processing hundreds of thousands of entities in one transaction keeps many managed objects in memory.
- **Unexpected generated SQL:** enable SQL logging in development, monitor query counts, and inspect execution plans when tuning.
- **Bulk update/delete:** JPQL bulk operations or direct SQL typically bypass normal entity tracking and lifecycle callbacks.

JPA does not replace SQL knowledge; understanding executed SQL, indexes, and transactions remains essential.

## 4. When Should You Prefer JDBC?

### 4.1. SQL Is the Centerpiece of the Requirement

Revenue reports, multi-level analytics, recursive CTEs, window functions, features specific to PostgreSQL/Oracle/SQL Server, or DBA-tuned queries are often easiest to express directly in SQL.

Example daily report query on **PostgreSQL**:

```sql
SELECT CAST(created_at AS date) AS sales_day,
       COUNT(*)                 AS order_count,
       SUM(total_amount)        AS revenue
FROM purchase_orders
WHERE status = 'PAID'
  AND created_at >= ?
  AND created_at < ?
GROUP BY CAST(created_at AS date)
ORDER BY sales_day;
```

We can map results into a DTO instead of turning each aggregated row into an entity:

```java
public record DailySales(
        LocalDate date,
        long orderCount,
        BigDecimal revenue
) {}

@Repository
public class SalesReportQuery {
    private final JdbcTemplate jdbc;

    public SalesReportQuery(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<DailySales> byDay(Instant from, Instant to) {
        String sql = """
                SELECT CAST(created_at AS date) AS sales_day,
                       COUNT(*) AS order_count,
                       SUM(total_amount) AS revenue
                FROM purchase_orders
                WHERE status = ?
                  AND created_at >= ?
                  AND created_at < ?
                GROUP BY CAST(created_at AS date)
                ORDER BY sales_day
                """;

        return jdbc.query(sql,
                (rs, index) -> new DailySales(
                        rs.getObject("sales_day", LocalDate.class),
                        rs.getLong("order_count"),
                        rs.getBigDecimal("revenue")),
                "PAID", Timestamp.from(from), Timestamp.from(to));
    }
}
```

The samples using `record` and text blocks assume Java 17+; Spring Boot 3 applications use `jakarta.persistence.*` packages. With time-zone-aware timestamp columns, standardize how "report day" and DB time zones are defined to avoid day-grouping discrepancies.

### 4.2. Reading Tabular Data or DTOs Without Entity Lifecycles

Examples: CSV exports, multi-table searches, dashboards, reconciliation, simple status checks. When only a few columns across multiple tables are needed, JDBC lets you specify exact data and column counts cleanly. A DTO-returning query can also be done via JPA projections; choose based on readability and SQL control.

### 4.3. Set-Based or Batch Operations Benefiting from Specialized SQL

Conditional bulk updates, `INSERT ... ON CONFLICT`, batch inserts, staging-table operations, or calling stored procedures can fit JDBC well when vendor-specific SQL brings concrete benefits.

Example updating expired orders directly:

```sql
UPDATE purchase_orders
SET status = 'EXPIRED'
WHERE status = 'PENDING'
  AND created_at < ?;
```

A set-based `UPDATE` avoids loading each entity to modify it in Java. In return, it **bypasses** dirty checking, callbacks, cascades, and validation logic inside entity methods; if a `version` column exists, you must explicitly design the corresponding update/concurrency strategy.

### 4.4. Situations Requiring Caution with JDBC

JDBC does not automatically enforce business rules living inside entities. Developers must actively organize SQL, mappings, error handling, concurrency checks, and transactions. As queries grow, group SQL into purpose-built repositories/query objects, use parameter binding, and write integration tests for critical SQL statements.

Never concatenate user data directly into SQL:

```java
// Wrong: email value is interpolated into the SQL structure.
String unsafe = "SELECT * FROM customers WHERE email = '" + email + "'";

// Right: parameter binding.
List<CustomerRow> rows = jdbc.query(
        "SELECT id, email FROM customers WHERE email = ?",
        (rs, i) -> new CustomerRow(rs.getLong("id"), rs.getString("email")),
        email
);
```

Placeholders apply only to **values**; dynamic table names, column names, and sort directions must be validated against an allowlist, never taken straight from input.

## 5. When Should You Combine JPA and JDBC?

Many applications have both kinds of workloads at the same time:

1. **Transactional business writes:** creating/updating orders, controlling state → JPA fits well.
2. **Reads or updates needing specialized SQL:** reports, analytics, bulk updates → JDBC or native SQL fits well.

You do not have to impose one tool across the entire application. You can structure the **write model** with JPA and the **read model** with JDBC against the same database; that is read/write separation at the design level without requiring complex CQRS infrastructure or separate databases.

Example package layout:

```text
order/
  domain/
    PurchaseOrder.java
  persistence/
    PurchaseOrderRepository.java   # JPA: entities and lifecycle
    SalesReportQuery.java          # JDBC: analytical SQL
  application/
    OrderService.java              # Transactions and business rules
```

### 5.1. Combining Within the Same Transaction

Example: change an order's status using JPA, then run a JDBC SQL query counting paid orders:

```java
@Service
public class OrderService {
    private final PurchaseOrderRepository orders;
    private final JdbcTemplate jdbc;
    private final EntityManager entityManager;

    public OrderService(
            PurchaseOrderRepository orders,
            JdbcTemplate jdbc,
            EntityManager entityManager) {
        this.orders = orders;
        this.jdbc = jdbc;
        this.entityManager = entityManager;
    }

    @Transactional
    public long markPaidAndCountPaid(long orderId) {
        PurchaseOrder order = orders.findById(orderId)
                .orElseThrow(() -> new IllegalArgumentException(
                        "Order not found: " + orderId));

        order.markPaid();

        // Push pending JPA changes to DB before JDBC reads.
        entityManager.flush();

        Long count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM purchase_orders WHERE status = ?",
                Long.class,
                "PAID");

        return count;
    }
}
```

This snippet assumes JPA and `JdbcTemplate` are configured with the same `DataSource` and participate in the same Spring-managed transaction (usually via `JpaTransactionManager` in JPA applications). When configured properly, both access paths share the same database transaction. `@Transactional` sits on the service so the transaction spans the entire operation; JDBC code does not call `commit()` or `rollback()` itself.

**Why call `flush()`?** JPA can buffer changes in the persistence context without issuing the SQL `UPDATE` right away. A subsequent JDBC query sees only data already sent to the database within its transaction context. Calling `flush()` before the JDBC query ensures pending JPA changes are synchronized to the database; `flush` is **not synonymous** with `commit`. If the transaction rolls back, flushed SQL still rolls back with the transaction.

Do not assume two access paths automatically share a transaction if they use different `DataSource`s, different transaction managers, or open separate `Connection`s not participating in Spring's transaction. Verify actual configuration.

### 5.2. JDBC Updating a Table Managed by JPA

The reverse scenario easily creates stale in-memory data: `PurchaseOrder` was already loaded via JPA, and then JDBC executes a direct `UPDATE` on the same row. The persistence context may still hold the pre-update entity version because JPA has no automatic knowledge of DB modifications made by JDBC SQL.

One way to perform a deliberate bulk update:

```java
@Transactional
public int expirePendingOrders(Instant cutoff) {
    // Prevent pending JPA changes from being processed out of order.
    entityManager.flush();

    int updated = jdbc.update(
            """
            UPDATE purchase_orders
            SET status = ?
            WHERE status = ? AND created_at < ?
            """,
            "EXPIRED",
            "PENDING",
            Timestamp.from(cutoff));

    // Managed entities may be stale after direct SQL.
    entityManager.clear();
    return updated;
}
```

`clear()` detaches **all** managed entities in the persistence context; it does not affect only the updated orders. Therefore, consider method/transaction scope carefully and do not call it blindly when other code still expects entities to remain managed. If only a single entity is affected, you can call `refresh(entity)` on it; for large bulk flows, a simpler pattern is isolating a separate transaction without holding related managed entities.

Note: direct SQL in this example **does not increment `@Version`** and does not run JPA callbacks. If business logic relies on optimistic locking, audit history, or invariants, put the corresponding logic into SQL, use appropriate JPA bulk handling, or update through entities. Do not mix update paths on the same record without clear ownership rules.

### 5.3. When Is Separate JDBC Not Needed Yet?

Before adding a JDBC repository, check whether the requirement can be solved more simply with:

- JPA projections (DTO/interface projections) for queries reading a few columns.
- JPQL for standard joins/filters/grouping.
- JPA native queries for specialized SQL while keeping the query inside a JPA repository.
- JPA batching or `@Modifying` for controlled bulk updates.

Add a JDBC layer only when benefits in SQL, mapping, performance, or operations clearly outweigh maintaining two mechanisms.

## 6. Points to Align When Combining Approaches

| Concern | Risk | Mitigation |
|---|---|---|
| Transaction boundaries | JPA writes and JDBC reads/writes in separate transactions | Place transactions at the service layer; share the same data source and suitable transaction manager |
| Synchronization order | JDBC misses JPA changes awaiting flush | Call `entityManager.flush()` before JDBC SQL that depends on those changes |
| Stale entities after JDBC | JPA still holds pre-SQL state | `refresh()` relevant entities or `clear()` when truly appropriate |
| Locks and write contention | Lost updates, uncoordinated changes on the same row | Use transactions, locks, `WHERE` guards, and consistent `@Version` / version columns |
| Bypassed business logic | Bulk SQL skips ORM validation, callbacks, auditing | Define invariants at service/DB level; explicitly verify what bulk SQL must uphold |
| SQL/ORM sharing tables | Unclear which path owns which state transitions | Establish clear ownership conventions per repository and operation |
| Performance | N+1 in JPA; full scans in JDBC; long lock-holding transactions | Monitor actual SQL, add proper indexes, inspect `EXPLAIN`, measure under realistic load |
| Security | SQL injection or over-exposure of data | Bind parameters; select minimal columns; allowlist dynamic columns/orderings |
| Multiple databases | A standard `@Transactional` does not provide atomicity across independent DBs | Consider distributed transactions only when truly needed, or saga/outbox and eventual consistency |

**Key rule:** transactions guarantee consistency boundaries at the database; the persistence context maintains entity state inside JPA. The two concepts are related, not interchangeable.

## 7. Process for Choosing a Tool for a Requirement

Instead of picking JPA or JDBC by personal preference, walk through these questions:

1. **Do we need entity management and state-transition rules?** If yes, prefer JPA for that business slice.
2. **Is the output primarily DTOs, aggregated tables, or specialized SQL?** Consider JDBC, JPA projections, or native queries.
3. **Are there bulk, high-volume, or custom-tuned query requirements?** Compare JPA batching against SQL/JDBC via measurement.
4. **Do both paths touch the same tables/transactions?** If yes, design flush ordering, entity refreshing, and update ownership.
5. **What must stay consistent in the database?** Use constraints, locks, conditional updates, transactions, and matching concurrency control.
6. **What is the maintenance cost?** Prefer fewer mechanisms when two approaches perform comparably and keep code clear.

Suggested scenario table:

| Scenario | Reasonable Starting Point | Why |
|---|---|---|
| API creating/updating orders with multiple states and relationships | JPA | Operates via entities and state transitions in transactions |
| Catalog CRUD screens with pagination | JPA + projections | Cuts CRUD boilerplate, limits read payload |
| Daily revenue dashboard with many joins/CTEs | JDBC or JPA native query | SQL and DTOs are the focus |
| Exporting millions of rows under memory limits | JDBC streaming/fetch size or properly configured JPA stream | Needs control over reading and resource release |
| Bulk updates with clear SQL predicates | JDBC or JPA bulk query | Single set-based statement, avoids loading each entity |
| Updating an entity then immediately reading stats in one transaction | JPA + JDBC | Each part uses the right tool, with deliberate `flush` |
| Small app with simple CRUD and no special queries | JPA **or** JDBC based on existing stack | Avoids two stacks for an unneeded capability |

## 8. Measure Performance Before Switching Stacks

If an endpoint is slow, do not immediately rewrite from JPA to JDBC. Identify the actual bottleneck:

- **How many** SQL statements does the endpoint run? Is there N+1 or repeated DB round trips?
- Does the SQL use proper indexes and filter early? `EXPLAIN` reveals the execution plan.
- Is it loading too many columns/rows or fetching unnecessary associations?
- Is the cost in the query, Java mapping, serialization, network, or lock contention?
- Are transactions held open too long; are batch size, fetch size, and connection pool tuned properly?
- When comparing two options, how do p95 latency, throughput, CPU, memory, and stability change under identical data and load?

JPA can solve many issues through fetch strategies, projections, query tuning, deliberate caching, or batching. JDBC fits better when the entity abstraction itself gets in the way and specialized SQL delivers measurable gains.

## 9. Common Misconceptions

**"Using JPA means no need to learn SQL."** False. ORM issues SQL on your behalf, and the DB still executes that SQL. Knowing indexes, joins, transactions, and execution plans is essential.

**"Using JDBC is automatically fast."** False. SQL without indexes, repeated queries, or loading excessive records will still be slow.

**"Calling `save()` commits all SQL immediately."** Not always true. JPA can defer SQL until flush; commit is what ends the transaction. Neither `saveAndFlush()` nor `flush()` replaces commit.

**"After a JDBC update, JPA entities auto-refresh."** False. The persistence context may hold stale state; a refresh/clear strategy or clean transaction boundary is required.

**"`@Transactional` is enough to roll back two databases together."** False. A typical transaction manager manages only the single resource it is configured for. Multiple independent data sources require dedicated design.

**"You must choose JPA or JDBC for the entire project."** Unnecessary. Choose per business flow, while clearly specifying ownership and data consistency rules for each access path.

## 10. Applied Exercise

Consider a sales system with these requirements:

- **A.** Create orders, verify payment status, and update individual orders per business rules.
- **B.** Monthly revenue report grouped by sales channel and ranking top products.
- **C.** Nightly job transitioning hundreds of thousands of expired `PENDING` orders to `EXPIRED`.
- **D.** After changing an order's status, the service must immediately read the count of `PAID` orders within the same transaction.

Appropriate directions:

- **A → JPA:** entities and transactions express state-transition rules clearly; `@Version` can guard concurrent updates.
- **B → JDBC or native query:** aggregate SQL and direct DTOs are easier to control than loading an entity graph and computing in Java.
- **C → Set-based SQL via JDBC/JPQL bulk:** avoids looping over and updating each entity; check bypassed effects such as callbacks/version/auditing.
- **D → JPA combined with JDBC:** flush JPA changes before JDBC reads, ensuring shared transaction configuration and data source.

The key takeaway is that **JPA is optimized for operating on stateful object models; JDBC is optimized for direct control over SQL**. When an application has both needs, combining them makes sense as long as the access paths are designed together for transactions, concurrency, and data consistency.
