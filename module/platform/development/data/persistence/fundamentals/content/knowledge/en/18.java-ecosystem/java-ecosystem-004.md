# Distinguishing Direct SQL, SQL Mappers, and ORMs

The same Java feature — fetching a list of orders and updating their status — can be implemented using JDBC, a SQL mapper, or an ORM. All three can access **the exact same relational database**, share a connection pool, and obey the same data constraints, transactions, isolation levels, and locking mechanisms. What differs primarily is **who writes the SQL, who transforms result rows into Java objects, and who tracks object state to generate write operations**.

In the **Java Ecosystem** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, understanding these three approaches helps you choose proper persistence boundaries, handle connection errors, optimize queries, manage schemas, and avoid mistaking a mapping framework for database data-integrity guarantees.

## 1. Concept Map

**Direct SQL** (*hand-written SQL*) is where the application explicitly writes and sends SQL statements over **JDBC**, potentially using `Connection`, `PreparedStatement`, and `ResultSet`. Spring's `JdbcTemplate` reduces resource-management and row-mapping boilerplate, yet developers still explicitly author the SQL.

**SQL mappers** assist with mapping SQL queries and results to Java types. **MyBatis** binds SQL (via annotations/XML) to mapper methods; **jOOQ** provides a strongly typed SQL DSL, can generate table/column code from the schema, and converts results into records/DTOs. Both tools take different styles, yet both keep developer-defined queries at the center.

**ORM** (*Object–Relational Mapping*) maps entities and relationships to tables/rows, and can track **managed entities** inside a *persistence context* to emit SQL on **flush**. In Java, **Jakarta Persistence (JPA)** is the specification/API, **Hibernate ORM** is an implementation, and **Spring Data JPA** is a repository convenience layer built atop JPA. They are not the same thing.

```text
                 Application / business logic
                             |
                    Persistence boundary
                       /      |       \
                      v       v        v
                 JDBC SQL  SQL mapper   ORM
                          MyBatis/jOOQ  JPA/Hibernate
                      \       |        /
                       \      |       /
                        JDBC / DB driver
                               |
                         Database server
```

| Question | Direct SQL | SQL Mapper | ORM |
| --- | --- | --- | --- |
| Who writes the queries? | Developer writes SQL | Developer writes SQL or DSL | ORM generates SQL from entity ops/JPQL; native SQL still available |
| Who maps the data? | Java code or `RowMapper` | Mapper mapping / DSL projection | ORM maps entities and supports projections |
| Who tracks edits to loaded objects? | Not automatic | Generally no ORM-style dirty checking | Persistence context tracks managed entities |
| Table relationships | Explicit JOINs and mapping | JOINs, result mapping, DSL | Entity associations, fetch plans, cascades |
| SQL control | Very direct | Very high | Controllable, though generated SQL must be observed |
| Transactions | JDBC or transaction manager | Still requires transaction management | Still requires transaction manager and DB commit |
| Common trade-offs | Repetitive bind/map/resource code | Learning mapper DSL, config/codegen | Learning entity lifecycle, flush, lazy loading, N+1 |

**Key distinction:** merely converting a row into an object does not make a library an ORM. What sets a full ORM apart is **managed state**, relationship mapping, and change synchronization within a unit of work — not simply "less SQL code".

## 2. One Problem for a Fair Comparison

Suppose a Java application manages orders in PostgreSQL:

```sql
CREATE TABLE shop_orders (
    order_id      BIGINT PRIMARY KEY,
    customer_id   BIGINT NOT NULL,
    status        VARCHAR(20) NOT NULL
                  CHECK (status IN ('PENDING', 'PAID', 'CANCELLED')),
    total_amount  NUMERIC(18, 2) NOT NULL CHECK (total_amount >= 0),
    version       BIGINT NOT NULL DEFAULT 0,
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_shop_orders_customer_recent
ON shop_orders (customer_id, updated_at DESC, order_id DESC);
```

Two operations to implement:

1. **Query:** retrieve up to the 50 most recent orders for a customer, returning only `order_id`, `status`, `total_amount`, and `version` for the UI.
2. **Command:** transition an order from `PENDING` to `PAID`, only if the customer matches and `version` has not changed since the request began.

Base SQL read query:

```sql
SELECT order_id, status, total_amount, version
FROM shop_orders
WHERE customer_id = ?
ORDER BY updated_at DESC, order_id DESC
LIMIT ?;
```

Conditional SQL write:

```sql
UPDATE shop_orders
SET status = 'PAID',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE order_id = ?
  AND customer_id = ?
  AND status = 'PENDING'
  AND version = ?;
```

If the write affects **1 row**, the update satisfied all conditions. If it affects **0 rows**, the order may not exist, belong to another customer, no longer be `PENDING`, or have changed version. When returning API errors, avoid distinguishing these cases in ways that leak other customers' orders. `version` is an **optimistic concurrency control** tool — it does not replace locks, transactions, and authorization checks.

## 3. Direct SQL: JDBC and JdbcTemplate

JDBC gives explicit control, though developers must manage multiple steps: borrowing a connection, binding parameters, reading result sets, committing/rolling back when needed, and closing resources. Java 17+ example manually mapping read results into an immutable record:

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

public final class JdbcOrderReader {
    public record OrderSummary(
            long orderId, String status, BigDecimal totalAmount, long version) {}

    private final DataSource dataSource;

    public JdbcOrderReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<OrderSummary> recentOrders(long customerId, int limit)
            throws SQLException {
        if (limit < 1 || limit > 50) {
            throw new IllegalArgumentException("limit must be within 1..50");
        }

        String sql = """
            SELECT order_id, status, total_amount, version
            FROM shop_orders WHERE customer_id = ?
            ORDER BY updated_at DESC, order_id DESC LIMIT ?
            """;
        List<OrderSummary> result = new ArrayList<>();

        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, customerId);
            ps.setInt(2, limit);
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    result.add(new OrderSummary(
                        rs.getLong("order_id"),
                        rs.getString("status"),
                        rs.getBigDecimal("total_amount"),
                        rs.getLong("version")));
                }
            }
        }
        return result;
    }
}
```

A standalone write command (shown as a method in a service/repository holding a `DataSource`):

```java
public int markPaid(DataSource dataSource, long orderId,
                    long customerId, long expectedVersion) throws SQLException {
    String sql = """
        UPDATE shop_orders
        SET status = 'PAID', version = version + 1,
            updated_at = CURRENT_TIMESTAMP
        WHERE order_id = ? AND customer_id = ?
          AND status = 'PENDING' AND version = ?
        """;
    try (Connection c = dataSource.getConnection();
         PreparedStatement ps = c.prepareStatement(sql)) {
        ps.setLong(1, orderId);
        ps.setLong(2, customerId);
        ps.setLong(3, expectedVersion);
        return ps.executeUpdate();
    }
}
```

This write example assumes `autoCommit=true` on the connection for a **single standalone update**. If the business flow must also update inventory, a ledger, or an outbox, do not call methods that each grab their own connection and expect them to roll back together. The service must **own a shared transaction**, running operations on the same connection or within a shared transaction manager, and commit only when all required steps succeed.

**Benefits:** SQL is plainly visible, convenient for `EXPLAIN` and tuning; no hidden flushing or dirty checking. **Costs:** verbose bind/map/close code; easy to forget `NULL` handling, temporal types, exceptions, or closing `ResultSet`. `try-with-resources` is especially critical with pools because `close()` returns the connection to the pool.

### JdbcTemplate Is Still the Direct SQL Path

Spring's `JdbcTemplate` eliminates `Connection`, statement, and `SQLException` plumbing; the SQL statement and row mapping remain developer-specified:

```java
// jdbcTemplate, customerId, and limit are already defined by the application.
var summaries = jdbcTemplate.query(
    """
    SELECT order_id, status, total_amount, version
    FROM shop_orders WHERE customer_id = ?
    ORDER BY updated_at DESC, order_id DESC LIMIT ?
    """,
    (rs, rowNum) -> new JdbcOrderReader.OrderSummary(
        rs.getLong("order_id"),
        rs.getString("status"),
        rs.getBigDecimal("total_amount"),
        rs.getLong("version")),
    customerId, limit
);
```

This snippet illustrates API usage, not a standalone runnable class. JdbcTemplate's handling of routine JDBC plumbing **does not automatically create multi-step transactions**: an appropriate transaction manager must still be configured and applied.

## 4. SQL Mappers: MyBatis and jOOQ

### 4.1. MyBatis Binds SQL to Mapper Methods

MyBatis lets you declare SQL via annotations or XML, bind parameters, and map results to JavaBeans or configured types. Java methods produce explicit SQL; however, **modifying an object returned by MyBatis does not automatically emit an UPDATE**.

```java
import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

public interface OrderMapper {
    @Select("""
        SELECT order_id, status, total_amount, version
        FROM shop_orders
        WHERE customer_id = #{customerId}
        ORDER BY updated_at DESC, order_id DESC
        LIMIT #{limit}
        """)
    @Results({
        @Result(property = "orderId", column = "order_id"),
        @Result(property = "status", column = "status"),
        @Result(property = "totalAmount", column = "total_amount"),
        @Result(property = "version", column = "version")
    })
    List<OrderRow> recentOrders(@Param("customerId") long customerId,
                                @Param("limit") int limit);

    @Update("""
        UPDATE shop_orders
        SET status = 'PAID', version = version + 1,
            updated_at = CURRENT_TIMESTAMP
        WHERE order_id = #{orderId}
          AND customer_id = #{customerId}
          AND status = 'PENDING'
          AND version = #{expectedVersion}
        """)
    int markPaid(@Param("orderId") long orderId,
                 @Param("customerId") long customerId,
                 @Param("expectedVersion") long expectedVersion);
}
```

To make the mapping example clear, `OrderRow` is a JavaBean with a no-arg constructor and setters:

```java
import java.math.BigDecimal;

public class OrderRow {
    private long orderId;
    private String status;
    private BigDecimal totalAmount;
    private long version;

    public OrderRow() {}
    public long getOrderId() { return orderId; }
    public void setOrderId(long value) { orderId = value; }
    public String getStatus() { return status; }
    public void setStatus(String value) { status = value; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public void setTotalAmount(BigDecimal value) { totalAmount = value; }
    public long getVersion() { return version; }
    public void setVersion(long value) { version = value; }
}
```

MyBatis's `#{customerId}` and `#{limit}` syntax denotes binding **parameter values**, not concatenating user data into SQL strings. MyBatis also supports raw text SQL substitution; injecting untrusted input directly into column names, `ORDER BY`, or dynamic SQL fragments still creates SQL injection risks. For column names/sort directions, use an **allowlist** in code.

Mappers are obtained from `SqlSession` or injected via Spring integration. Session/transaction management is still required; MyBatis **does not automatically combine** two mapper calls across separate transactions into one atomic write. The `int markPaid(...)` return value is the updated row count — the application must still check it to detect conflicts.

### 4.2. jOOQ Uses a SQL DSL and Schema Code Generation

jOOQ expresses SQL through a typed API. With code generation from the schema, table and column names become Java fields, catching many naming/type mismatches at compile time.

```java
// Illustrative: SHOP_ORDERS is a table object generated by jOOQ codegen.
var rows = dsl.select(
        SHOP_ORDERS.ORDER_ID,
        SHOP_ORDERS.STATUS,
        SHOP_ORDERS.TOTAL_AMOUNT)
    .from(SHOP_ORDERS)
    .where(SHOP_ORDERS.CUSTOMER_ID.eq(customerId))
    .orderBy(SHOP_ORDERS.UPDATED_AT.desc(),
             SHOP_ORDERS.ORDER_ID.desc())
    .limit(limit)
    .fetch();
```

This is an API usage snippet assuming `DSLContext dsl`, generated table `SHOP_ORDERS`, and existing input variables. It is not a standalone class. When the schema changes, migrations and code regeneration must be kept in sync; dialect configuration affects the emitted SQL syntax.

**MyBatis and jOOQ are not identical:** MyBatis typically organizes around SQL statements inside mappers, whereas jOOQ organizes around a SQL-describing DSL and generated types. Both, however, excel when actively tuning JOINs, CTEs, window functions, pagination, or specialized reporting queries — without forcing an entity relationship graph just to populate a DTO.

## 5. ORM JPA/Hibernate: Managing the Entity Lifecycle

ORMs represent data rows as entities and maintain state-management mechanisms. A simplified lifecycle:

```text
New entity (transient)
         | persist()
         v
Managed entity <-- find()/query() -- Database
         |
         +-- call state-mutating methods
         |   ORM records dirty checking
         |
         +-- flush() -> emits SQL to sync with DB
         +-- commit transaction
         |
         v
Detached (when context closes)
```

**Flush is not commit.** Flushing sends SQL within an open transaction that can still roll back. Mutating a DTO or detached entity does not emit SQL; only changes to **managed entities** inside an active context are tracked automatically by the ORM.

Entity mapping the `shop_orders` table:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.PreUpdate;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.math.BigDecimal;
import java.time.OffsetDateTime;

@Entity
@Table(name = "shop_orders")
public class OrderEntity {
    @Id
    @Column(name = "order_id")
    private Long id;

    @Column(name = "customer_id", nullable = false)
    private long customerId;

    @Column(nullable = false)
    private String status;

    @Column(name = "total_amount", nullable = false)
    private BigDecimal totalAmount;

    @Version
    @Column(nullable = false)
    private long version;

    @Column(name = "updated_at", nullable = false)
    private OffsetDateTime updatedAt;

    protected OrderEntity() {} // constructor for JPA

    public Long getId() { return id; }
    public long getCustomerId() { return customerId; }
    public String getStatus() { return status; }
    public long getVersion() { return version; }

    @PreUpdate
    protected void touchUpdatedAt() {
        updatedAt = OffsetDateTime.now();
    }

    public boolean markPaid() {
        if (!"PENDING".equals(status)) {
            return false;
        }
        status = "PAID";
        return true;
    }
}
```

Application service using Spring transactions and `EntityManager`:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class JpaOrderService {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public boolean markPaid(long orderId, long customerId,
                            long expectedVersion) {
        OrderEntity order = entityManager.find(OrderEntity.class, orderId);
        if (order == null || order.getCustomerId() != customerId
                || order.getVersion() != expectedVersion) {
            return false;
        }
        return order.markPaid();
    }
}
```

At flush/commit, Hibernate detects the modified entity and generates update SQL. The `@Version` field enables **optimistic locking**: if another transaction already updated the row and version, the ORM can throw `OptimisticLockException` (or a Spring-translated exception). The failed transaction must roll back, after which the caller decides whether to report conflict or retry the **entire business unit** if safe.

**Subtle difference:** the JDBC/MyBatis queries above check `status='PENDING'` and `version` **inside the same SQL UPDATE**. The ORM snippet checks `status` in Java against the loaded value and relies on `@Version` to detect concurrent writes. Do not assume Hibernate's generated SQL matches the earlier UPDATE statement identically. If DB-level condition checking inside one atomic command is required, a conditional update query or appropriate DB locks/constraints can still be used.

JPA also supports JPQL queries referencing **entity/field** names:

```java
var orders = entityManager.createQuery(
        """
        SELECT o FROM OrderEntity o
        WHERE o.customerId = :customerId
        ORDER BY o.updatedAt DESC, o.id DESC
        """,
        OrderEntity.class)
    .setParameter("customerId", customerId)
    .setMaxResults(50)
    .getResultList();
```

This JPQL illustrates the API; sorting by `updatedAt DESC, id DESC` mirrors the SQL query from the JDBC section. Note that `@PreUpdate` uses the application clock while direct SQL uses the DB's `CURRENT_TIMESTAMP`. When multiple write paths update `updated_at`, standardize the time source and update rule (e.g., via DB trigger or configured ORM strategy) to avoid unintended ordering discrepancies.

## 6. ORMs Still Require SQL and Transaction Knowledge

**Dirty checking and persistence context.** ORMs retain identity-mapped managed entities in the context. This is handy for use cases modifying multiple fields under domain rules, yet long batches holding thousands of managed entities can consume significant memory. Consider batching, `flush()/clear()`, or bulk SQL where appropriate.

**Lazy loading and N+1.** Reading 100 orders and iterating `order.getItems()` can trigger one SELECT for the list plus one SELECT per order. Inspect real SQL and use fetch joins, entity graphs, batch fetching, or DTO projections. Never blindly flip everything to `EAGER`, which risks huge queries and unwanted JOINs.

**Flush timing.** Calling a setter does not necessarily run SQL immediately; the ORM may flush before a query, on explicit flush, or at commit. Consequently, foreign-key or optimistic-locking errors sometimes surface only at flush/commit, not on the line mutating the field.

**Bulk updates, native queries, and stale data.** Bulk JPQL/native SQL UPDATEs can bypass entity dirty checking and do not automatically refresh instances inside the persistence context. Apply `clear()/refresh()` rules when needed and maintain `version` consistency.

**Cascades and association lifecycles.** One entity change can trigger multiple INSERT/UPDATE/DELETE statements, holding unexpected locks or extending transaction duration. Actual SQL logs and metrics matter more than "just calling one Java method".

**JPA does not solve external transactions.** Emails, HTTP calls, payments, and message brokers do not roll back alongside a JDBC/JPA transaction; use transactional outbox, idempotency, or compensating workflows for external side effects.

## 7. Comparing Concurrent Conflict Handling

Suppose two requests both read an order at `version=5` and try to transition it to `PAID`:

| Tool | Typical Application Mechanism | Signal to Handle |
| --- | --- | --- |
| JDBC | `UPDATE ... WHERE status='PENDING' AND version=5` | Check whether `executeUpdate()` returns 1 or 0 |
| MyBatis | SQL `@Update` with same predicates | Mapper returns updated row count |
| jOOQ | DSL expressing UPDATE with status/version predicates | Updated row count, actual SQL, and transaction |
| JPA/Hibernate | Managed entity + `@Version`, domain/service precondition checks | Optimistic locking exception at flush/commit on conflict |

This **prevents lost updates in a specific use case**; it does not automatically protect multi-row invariants. If a transfer must adjust two accounts and write a ledger entry, operations must share a transaction and use an appropriate locking/isolation strategy regardless of tool.

When **combining JDBC/MyBatis with JPA** in one application, note that ORM-held entities become stale if direct SQL updates the same rows. Direct SQL can also bypass `@Version` checks unless it explicitly increments and checks the version column. Define clear transaction boundaries, write ordering, and context `refresh/clear` policies as needed.

## 8. Performance and Operations: Measure Real SQL, Not Framework Reputation

You cannot conclude "JDBC is always faster than Hibernate" or "ORM always causes N+1". Cost usually stems from SQL statement counts, round-trips, fetched row counts, query plans, fetch strategies, lock waits, and connection hold duration.

| Workload | What to Evaluate |
| --- | --- |
| Multi-order list page | Select only needed columns, DTOs, pagination, indexes; avoid loading full entity graphs |
| Aggregate operations with rich rules | ORM can help organize entity lifecycle; watch fetch/cascade/SQL |
| CTE, window function, multi-JOIN reports | Direct SQL, MyBatis, jOOQ, or ORM native SQL; inspect `EXPLAIN` |
| Large batch writes | Driver batching, flush/clear, transaction size, WAL, and round-trips |
| Timed-out transactions | SQL duration, lock wait, transaction duration, pool acquire/hold time |
| Schema changes | Migrations, mapper SQL, jOOQ generated code, and entity mappings must keep pace |

Useful metrics: SQL queries per request, p95/p99 latency, bytes/rows returned, lock waits, transaction errors, connection hold time, cache hits, and N+1 counts. Avoid logging sensitive parameter values indiscriminately in production.

**Schema migration is a separate concern.** Hibernate can generate/validate schemas via configuration, but implicit schema modification on startup is not a safe production strategy. Use Flyway, Liquibase, or controlled migrations, and update SQL, generated schema code, DTOs, and entities in sync. Manage backward compatibility while multiple application versions run concurrently.

## 9. Evidence-Based Selection Rules

| Need | Typically Reasonable Choice | Why |
| --- | --- | --- |
| Small service, few queries, transparent SQL | JDBC / `JdbcTemplate` | Minimal abstraction, direct and easy to observe |
| Many hand-written SQL queries, diverse reports | MyBatis | Structured SQL mapping, less bind/map boilerplate |
| Feature-rich SQL, typed DSL/dialect support | jOOQ | Query-centric, schema-generated fields |
| Aggregates with complex lifecycles and relations | JPA/Hibernate | Entity mapping, persistence context, dirty checking |
| Both domain transactions and heavy reporting | Intentional combination | ORM for domain, SQL mapper/JDBC for tuned queries |

An application can stop at JDBC/JdbcTemplate and still keep a clean architecture; an ORM application may still need hand-written SQL in hotspots. Neither build thick repository abstractions just to hide plain SELECT/UPDATEs, nor abuse direct SQL by piecing together concurrency rules in controllers.

When selecting a tool, ask: Is the workload mostly analytical/reporting queries or aggregate manipulation? How proficient is the team at debugging SQL and transactions? Are dialect-specific features needed? How will schema evolution and external integrations work? How testable are mappings, contention, and recovery?

## 10. Practice Exercises

### Exercise 1 — Identify the Mechanism

A uses `PreparedStatement` and reads `ResultSet` to build a DTO. B declares `@Select` with `#{customerId}` and a mapper returning a JavaBean. C loads an entity via `EntityManager.find()` and the ORM emits `UPDATE` on flush.

**Answer:** A is JDBC/direct SQL, B is MyBatis/SQL mapper, C is JPA/Hibernate/ORM.

### Exercise 2 — Does a Setter Write to the Database?

Code fetches an `OrderRow` from MyBatis, calls `row.setStatus("PAID")`, and returns without invoking a write mapper method. Does the database change?

**Answer:** Not from the setter alone; standard MyBatis does not track dirty state like JPA. An explicit UPDATE must be called. With JPA, mutating a **managed entity** can be persisted on flush within an active transaction.

### Exercise 3 — Two Concurrent Write Requests

Two requests both pass `expectedVersion=7`. With JDBC/MyBatis, what predicate should the SQL include? With JPA/Hibernate, which mechanism typically detects the conflict?

**Answer:** SQL needs `WHERE ... AND status='PENDING' AND version=7` along with `SET version=version+1` and checking the affected row count. JPA uses `@Version` to detect concurrent updates at flush/commit, after which errors must be handled at the transaction boundary.

### Exercise 4 — Must One Tool Handle Every Query?

A system has a revenue report with multiple CTEs/window functions and an order-processing aggregate with complex state transitions. Must both use the same tool?

**Answer:** No. You can use MyBatis/jOOQ or JDBC for reports and ORM for aggregates, provided transactions, authorization, and update rules remain consistent; handle stale persistence contexts if both paths touch the same entity.

### Checklist Before Selecting or Integrating a Tool

- Have you separated **who writes SQL**, **who maps results**, **who tracks entities**, and **who owns transactions**?
- Do read paths use appropriate DTOs/projections, pagination, indexes, and authorization checks?
- Do write paths enforce status/version checks or DB constraints, locking/isolation, and affected row verification?
- Do you observe actual generated SQL, N+1, flushes, cascades, and connection hold times?
- On SQL/commit errors, does the app roll back, classify errors, retry within proper scope, and handle ambiguous outcomes?
- If combining ORM with a SQL mapper/JDBC, are stale managed entities and version bypasses controlled?
- Are schema migrations, mapper SQL, jOOQ generated code, and entity mappings updated compatibly?

**Conclusion:** **Direct SQL** offers explicit query control, **SQL mappers** keep SQL central while cutting mapping chores, and **ORMs** add managed entity mapping and dirty checking. All three still demand understanding transactions, indexes, locks, connections, and database durability. Choose based on the problem and operational capability — never simply to avoid learning SQL.
