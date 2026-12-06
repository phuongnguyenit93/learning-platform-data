# Choosing Implementation Technologies Based on Requirements Rather Than Automation Level

In the **Java Ecosystem** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, the key question is not "which framework needs the fewest lines of code?" but **which technology helps the system store data accurately, stay controllable, and remain operable under real requirements?**

Java offers many ways to work with databases: plain JDBC, Spring JDBC, ORMs like JPA/Hibernate, Spring Data JPA, type-safe SQL tools like jOOQ, SQL mappers like MyBatis, and async APIs like R2DBC. These options **do not sit on a linear scale from worst to best ordered by how many steps are automated**. Each choice shifts responsibilities among application code, libraries, the database, and operations.

A solid persistence foundation must fit the data model, queries, transactions, isolation and concurrency control, connection management, error handling, schema evolution, security, backups, and performance observability. This lesson builds a technology-selection method anchored in **evidence and constraints** rather than framework convenience or hype.

## 1. Start from Requirements, Not from Annotations

Suppose a team is picking persistence tech for an order service. Two proposals emerge:

- **Option A:** Spring Data JPA, just a few repository interfaces, auto-generating many queries.
- **Option B:** Spring JDBC or jOOQ, explicit SQL visible, more mapping and query code to write.

You cannot declare Option A better for having less code, nor Option B better for direct SQL control. The answer depends on questions like:

1. Is the data model mostly simple aggregates, or heavy analytical aggregations and complex joins?
2. Which atomic operations does business logic need: entity saves, `UPDATE ... WHERE ...`, row locking, dynamic queries, or batch imports?
3. What must happen **within the same transaction**, and what happens in external systems?
4. Do invariants span single rows or multiple rows? Are there lost-update, write-skew, or deadlock-retry risks?
5. What are the throughput and latency SLOs? How large is the data, how many connections exist, and when do slow queries arise?
6. How often does the schema change? Does the team manage migrations and zero-downtime multi-version rollouts?
7. How deeply does the team understand SQL, ORMs, connection pools, and observability tooling?
8. During production incidents, can you pinpoint **the SQL statement, wait time, transaction, and root cause**?

**Principle:** automation level is merely one variable in development cost; it never substitutes for correctness, controllability, or workload fit.

## 2. Separate the Layers of a Technology Choice

Before comparing libraries, untangle components often lumped together under "picking an ORM."

```text
API / Message Consumer / Batch Job
               |
               v
Application Service ─────── Domain Policy
     (transaction boundary, use case)
               |
               v
       Repository Port
               |
               v
  Persistence Adapter (JDBC / Spring JDBC /
       JPA / jOOQ / MyBatis / R2DBC)
               |
               v
   Driver / Connection Pool / Transaction Manager
               |
               v
  Database (schema, index, MVCC, WAL, constraints)
```

There are at least five distinct decisions:

| Decision | Examples | What It Does Not Solve Alone |
|---|---|---|
| **Database/engine** | PostgreSQL, MySQL/InnoDB | Application transaction design. |
| **Data-access API** | JDBC, R2DBC | Choosing entity mapping vs. SQL queries. |
| **Mapping & query abstraction** | JPA/Hibernate, jOOQ, MyBatis, Spring JDBC | Business invariants and durability guarantees. |
| **Transaction management** | Manual JDBC, Spring `@Transactional`, reactive transaction operator | Automatically choosing right isolation for every use case. |
| **Connectivity & operations** | HikariCP, metrics, migrations, backups | Automatically tuning queries or preventing all contention errors. |

For instance, **Spring Data JPA** usually runs atop a JPA provider like Hibernate over JDBC and a connection pool. **Spring JDBC** also uses JDBC while cutting statement/mapping boilerplate. **R2DBC** is an async access model built on dedicated drivers — not a toggle switch on existing JDBC connections.

Picking a library never lets you ignore the remaining layers.

## 3. Landscape of Options in the Java Ecosystem

| Technology | Core Mindset | Strengths | What You Still Own Yourself |
| --- | --- | --- | --- |
| **Plain JDBC** | Write SQL and drive `Connection`/`Statement`/`ResultSet` directly. | Clear control over SQL, transactions, and wire protocol; minimal abstraction. | Boilerplate, parameter binding, mapping, resource closing, error classification. |
| **Spring JDBC / JdbcTemplate** | Explicit SQL; framework helps with connections, callbacks, exception translation. | Fits clear CRUD and explicit queries; easy SQL visibility. | Mapping and repository contracts still require design. |
| **JPA/Hibernate** | Manage entities and mutations inside a persistence context. | Fits relational entity domains, lifecycles, optimistic locking, dirty checking. | Fetch plans, N+1, lazy loading, flushing, auto-generated queries, entity state. |
| **Spring Data JPA** | Repository abstraction over a JPA provider. | Cuts CRUD boilerplate and offers convenient repository query definitions. | Must understand JPA/Hibernate underneath; method names don't replace SQL analysis. |
| **jOOQ** | Build SQL queries via a typed DSL and schema metadata. | Complex SQL, joins/CTEs/window functions, query control; supports code generation. | Dialect coupling, schema codegen workflows, domain mapping still yours. |
| **MyBatis** | Declare explicit SQL and map results to objects. | Full query ownership; suits SQL-first apps or heavy stored procedures. | SQL/mappings can spread out; must keep synced with schemas and tests. |
| **R2DBC** | Async data access with reactive APIs. | Fits end-to-end non-blocking I/O pipelines with supported drivers. | Reactive transaction/context handling, driver support, debugging; no blocking JDBC inside reactive chains. |

This table summarizes **general characteristics**, not a ranking. Features, dialects, APIs, and licensing terms vary by library version; always verify compatibility with your JDK, Spring, driver, database, and licensing requirements.

A system can also **combine approaches**: JPA for straightforward aggregates, jOOQ or Spring JDBC for reports, specialized queries, or conditional updates. Combining tools works well when transaction boundaries, connection management, and update ownership are clear — not when every developer picks a different library ad hoc.

## 4. Use a Concrete Problem to Test Choices

Consider a stock reservation API for active products. Required invariant:

> Requests may only reserve a positive quantity; the product must be active; post-update stock cannot be negative; each request ID may apply at most once.

Minimal PostgreSQL schema:

```sql
CREATE TABLE inventory (
    sku       TEXT PRIMARY KEY,
    status    TEXT NOT NULL
              CHECK (status IN ('ACTIVE', 'INACTIVE')),
    available INTEGER NOT NULL CHECK (available >= 0),
    version   BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE reservations (
    request_id UUID PRIMARY KEY,
    sku        TEXT NOT NULL REFERENCES inventory(sku),
    quantity   INTEGER NOT NULL CHECK (quantity > 0)
);

INSERT INTO inventory(sku, status, available, version)
VALUES ('BOOK-1', 'ACTIVE', 5, 0);
```

If two requests simultaneously reserve 4 units, a naive "`SELECT available`, check in Java, then unconditional `UPDATE`" flow lets both believe enough stock exists. Regardless of JDBC or ORM, **the first question is whether the write protocol protects the precondition under concurrency**.

Conditional SQL update:

```sql
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE sku = :sku
  AND status = 'ACTIVE'
  AND available >= :quantity;
```

In PostgreSQL under `READ COMMITTED`, when two transactions contend on the same row, the second waits and re-evaluates the predicate against the updated state. After the first reserves 4, stock drops to 1; the second cannot deduct 4 more. The app must check **updated row count = 1**; returning 0 is not success.

If the operation also inserts a `reservations` row, both steps belong in the **same transaction**. If commit confirmation is lost, reconcile via `request_id` on the authoritative source; checking inventory alone cannot prevent a duplicate request from applying twice.

That is the **business and persistence contract**, independent of framework choice. The following sections illustrate how each technology expresses it.

## 5. Plain JDBC: When You Need Visibility Into Every Step

JDBC exposes `Connection`, `PreparedStatement`, and `ResultSet` directly. It fits when SQL statement count is modest, tight control is required, or teams want direct visibility into connections and transactions before adding abstractions.

Example conditional update plus reservation insert in one transaction:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

public final class JdbcReservationWriter {
    private final DataSource dataSource;

    public JdbcReservationWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean reserve(UUID requestId, String sku, int quantity)
            throws SQLException {
        if (requestId == null || sku == null || sku.isBlank()
                || quantity <= 0) {
            throw new IllegalArgumentException("Invalid reservation");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                int updated;
                try (PreparedStatement statement = connection.prepareStatement(
                        "UPDATE inventory " +
                        "SET available = available - ?, version = version + 1 " +
                        "WHERE sku = ? AND status = 'ACTIVE' AND available >= ?")) {
                    statement.setInt(1, quantity);
                    statement.setString(2, sku);
                    statement.setInt(3, quantity);
                    updated = statement.executeUpdate();
                }

                if (updated != 1) {
                    connection.rollback();
                    return false;
                }

                try (PreparedStatement statement = connection.prepareStatement(
                        "INSERT INTO reservations(request_id, sku, quantity) " +
                        "VALUES (?, ?, ?)")) {
                    statement.setObject(1, requestId);
                    statement.setString(2, sku);
                    statement.setInt(3, quantity);
                    if (statement.executeUpdate() != 1) {
                        throw new SQLException("Reservation not inserted");
                    }
                }

                connection.commit();
                return true;
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        }
    }
}
```

The strength here is that every statement and transaction boundary is **explicit**. However, this example is **not yet a full idempotent API**: on duplicate `requestId` causing a unique violation, roll back, look up the committed record, compare payloads, and return the prior result. If `commit()` loses its response, calling `rollback()` does not prove commit failed; still reconcile before reissuing work.

Easy mistakes in plain JDBC:

- Forgetting `close()` and leaking pool connections.
- Forgetting `autoCommit=false` across multi-statement atomic writes.
- Ignoring row counts returned by `executeUpdate()`.
- Concatenating SQL strings instead of binding via `PreparedStatement`.
- Failing to distinguish constraint, deadlock, serialization, and disconnect errors.
- Holding connections across HTTP calls or non-DB work.

**When to consider it:** small services, highly specialized SQL, constrained footprints, or modules benefiting from direct transaction control. As query and mapping count grows, an abstraction like Spring JDBC cuts repetition.

## 6. Spring JDBC: Explicit SQL with Less Infrastructure Plumbing

`JdbcTemplate` handles SQL execution, parameter binding, row mapping, and Spring transaction integration. It works well when a team wants **SQL ownership** without writing `try-with-resources` around every query.

Short adapter for reserving stock:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public final class StockJdbcRepository {
    private final JdbcTemplate jdbc;

    public StockJdbcRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public boolean decrementIfAvailable(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        int changed = jdbc.update(
            "UPDATE inventory " +
            "SET available = available - ?, version = version + 1 " +
            "WHERE sku = ? AND status = 'ACTIVE' AND available >= ?",
            quantity, sku, quantity
        );
        return changed == 1;
    }
}
```

When the same use case also runs `INSERT reservations`, the application service wraps both with `@Transactional`, **provided repositories share the same transaction manager and connection source**.

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.UUID;

@Service
public class ReserveStockService {
    private final StockJdbcRepository stock;
    private final ReservationJdbcRepository reservations;

    public ReserveStockService(
            StockJdbcRepository stock,
            ReservationJdbcRepository reservations) {
        this.stock = stock;
        this.reservations = reservations;
    }

    @Transactional
    public void reserve(UUID requestId, String sku, int quantity) {
        if (!stock.decrementIfAvailable(sku, quantity)) {
            throw new IllegalStateException("Cannot reserve stock");
        }
        reservations.insert(requestId, sku, quantity);
        // Only succeeds after the transaction commits.
    }
}
```

Here `ReservationJdbcRepository` is an assumed adapter with an `insert(...)` method; implement it and the idempotency flow before production use. Do not treat these two snippets as a standalone compilable application.

**Spring JDBC's value lies in reducing boilerplate**, not "simple SQL automatically runs fast." You still choose indexes, write sound `WHERE` predicates, inspect execution plans, define transactions, and guard concurrency.

## 7. JPA/Hibernate: Entity Management and Persistence Context

JPA fits domains working with **entities that have rich lifecycles**, relationships, lazy/eager loading, and state changes inside a unit of work. Hibernate implements JPA with a persistence context and dirty checking: edits to managed entities sync to SQL on flush.

Versioned entity example:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "inventory")
public class InventoryItem {
    public enum Status { ACTIVE, INACTIVE }

    @Id
    private String sku;

    @Enumerated(EnumType.STRING)
    private Status status;

    @Column(nullable = false)
    private int available;

    @Version
    private long version;

    protected InventoryItem() {}

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Invalid quantity");
        }
        if (status != Status.ACTIVE || available < quantity) {
            throw new IllegalStateException("Not reservable");
        }
        available -= quantity;
    }
}
```

A service loads the entity inside a transaction and calls a domain method; the JPA provider detects changes and emits SQL at flush/commit.

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class JpaInventoryService {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void reserve(String sku, int quantity) {
        InventoryItem item = entityManager.find(InventoryItem.class, sku);
        if (item == null) {
            throw new IllegalArgumentException("Unknown SKU");
        }
        item.reserve(quantity);
        // @Version helps detect certain concurrent updates
        // on the same entity when provider flushes/commits.
    }
}
```

When two transactions load version 0 and mutate the same row, `@Version` causes one transaction to hit an optimistic locking conflict and roll back. Still:

- `@Version` **does not prevent write skew** if two transactions edit **different rows** while breaking a cross-row invariant.
- Reading only the in-memory version of a managed entity **does not check a version the client read on an earlier HTTP request**; for multi-request edits, carry `expectedVersion` and compare explicitly.
- Bulk JPQL/SQL updates or non-ORM write paths can **bypass** automatic version increments; enforce consistent write protocols.
- SQL shape and execution timing can differ from setter line order; errors can surface at `flush()` or `commit()`.
- Careless lazy loading and fetch plans can trigger **N+1 queries** or keep transactions open too long.

**JPA does not make the database vanish from design.** Teams still need to understand transactions, isolation, indexes, constraints, generated SQL, and session/persistence context behavior.

### What Does Spring Data JPA Add?

Spring Data JPA adds a repository abstraction, common entity operations, and convenient query declarations. That reduces repetitive classes, yet **never removes JPA/Hibernate behavior underneath**. A one-line repository method can still fire dozens of SQL statements or load excessive data.

Before relying on `save(entity)` everywhere, ask whether it enforces the **business concurrency invariant** or merely persists an object conveniently. For stock reservation, explicit conditional updates or optimistic/pessimistic locking strategies must be chosen deliberately rather than letting `save` replace transaction design.

## 8. jOOQ and MyBatis: When SQL Is a First-Class Part of Design

Many applications run heavy SQL workloads: multi-table joins, CTEs, aggregations, window functions, analytics, or bulk updates. Treating SQL as a first-class artifact is often cleaner than forcing every query through an entity graph.

### jOOQ: Structured, Typed SQL Construction

jOOQ builds queries with a Java DSL and can generate schema metadata/types. Example assuming generated `INVENTORY` table metadata:

```java
// Illustrative jOOQ example; INVENTORY is code-generated from schema.
int changed = dsl.update(INVENTORY)
    .set(INVENTORY.AVAILABLE, INVENTORY.AVAILABLE.minus(quantity))
    .set(INVENTORY.VERSION, INVENTORY.VERSION.plus(1L))
    .where(INVENTORY.SKU.eq(sku))
    .and(INVENTORY.STATUS.eq("ACTIVE"))
    .and(INVENTORY.AVAILABLE.ge(quantity))
    .execute();

if (changed != 1) {
    throw new IllegalStateException("Cannot reserve stock");
}
```

Here `dsl` is a preconfigured `DSLContext`, and the snippet shows query shape rather than a standalone program. Exact APIs and generated types depend on dialect, codegen setup, and jOOQ version. Transactions are managed separately via Spring or jOOQ; **`execute()` returning 1 does not mean the whole use case committed**.

Worthwhile gains are tight schema-to-query alignment, expressive complex SQL, and full statement control. The trade-off is maintaining code generation alongside migrations, understanding dialects, and mapping into domain types. For an app with only basic CRUD, that pipeline overhead may not pay off.

### MyBatis: Active SQL Authoring, Mapper-Based Mapping

A mapper declares SQL directly:

```java
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Update;

public interface InventoryMapper {
    @Update("""
        UPDATE inventory
        SET available = available - #{quantity},
            version = version + 1
        WHERE sku = #{sku}
          AND status = 'ACTIVE'
          AND available >= #{quantity}
        """)
    int reserve(
        @Param("sku") String sku,
        @Param("quantity") int quantity
    );
}
```

MyBatis supports annotations or XML mappers, fitting teams wanting transparent SQL with convenient mapping. Avoid scattering business logic across conditional XML branches; application services should still own use cases and transactions.

**Comparison:** jOOQ emphasizes building SQL via a typed DSL and schema metadata, while MyBatis emphasizes explicit SQL authoring and result mapping. Both demand solid SQL execution awareness and transaction design.

## 9. R2DBC: Reactive Does Not Mean a Faster Database

R2DBC provides async relational database access with its own drivers and ecosystem. It fits when an application is already end-to-end reactive, spends heavy time awaiting I/O, and needs to avoid tying up threads while waiting.

Yet distinguish clearly:

- **Non-blocking I/O** avoids blocking a thread on I/O; it **does not add CPU cores, speed up WAL, or raise physical DB throughput**.
- **Backpressure** in streams does not prevent DB overload if the app launches too many concurrent queries; enforce concurrency and pool limits.
- **R2DBC transactions** rely on reactive contexts/scopes; never assume imperative `@Transactional` and `ThreadLocal` work identically across reactive chains.
- Mixing a blocking JDBC call onto an event loop stalls dispatch threads and destroys non-blocking benefits.
- Driver capabilities, dialects, batching, types, error mapping, and monitoring must be verified on your actual stack versions.

Draft sketch with Spring R2DBC:

```java
import org.springframework.r2dbc.core.DatabaseClient;
import reactor.core.publisher.Mono;

public final class ReactiveStockRepository {
    private final DatabaseClient client;

    public ReactiveStockRepository(DatabaseClient client) {
        this.client = client;
    }

    public Mono<Boolean> reserve(String sku, int quantity) {
        if (quantity <= 0) {
            return Mono.error(new IllegalArgumentException("Invalid quantity"));
        }
        return client.sql("""
                UPDATE inventory
                SET available = available - :qty,
                    version = version + 1
                WHERE sku = :sku
                  AND status = 'ACTIVE'
                  AND available >= :qty
                """)
            .bind("qty", quantity)
            .bind("sku", sku)
            .fetch()
            .rowsUpdated()
            .map(rows -> rows == 1L);
    }
}
```

Binding style, return types, and APIs may differ across Spring/R2DBC versions; this snippet shows only the update step. If the use case also inserts a reservation, wrap both in the **same reactive transaction** via supported operators and publish success only after commit. Never call `subscribe()` manually to fire an independent statement expecting it to join the caller's transaction.

**Choose R2DBC** when reactive requirements and operational expertise clearly warrant it — never simply because "non-blocking" sounds more modern than JDBC.

## 10. Requirements Matrix: Which Tool Fits Which Workload?

Instead of ranking tools with a fixed score, identify **strong starting candidates** per workload and validate through testing:

| Dominant Requirement | Candidates to Evaluate First | What to Verify |
| --- | --- | --- |
| Entity CRUD with lifecycles, rich relations, object mutations | JPA/Hibernate, Spring Data JPA | Fetch plans, N+1, flushing, versions, migrations. |
| Small transactions with explicit conditional updates | Spring JDBC, JDBC, jOOQ, MyBatis | Updated row counts, isolation, retries, error mapping. |
| Analytical SQL, joins/CTEs/window functions, complex dynamic queries | jOOQ, Spring JDBC, MyBatis; or JPA native SQL | Transparent SQL and plans, typing/mapping, real-DB testability. |
| High-volume batch data imports | JDBC batching, Spring JDBC, jOOQ, MyBatis, or DB bulk tools | Memory, transaction size, throughput, idempotency, recovery. |
| Existing JPA app with occasional hot-path tuning | JPA for core domain + SQL-focused adapter for hot queries | Transaction/persistence context consistency and update ownership. |
| End-to-end reactive pipeline with heavy I/O and compatible drivers | R2DBC and reactive transaction stack | Zero blocking calls, concurrency caps, driver features, debugging. |
| Very simple domain, small team, few queries | JDBC or Spring JDBC, or JPA if team already masters it | Total operational and learning cost, not just line count. |
| Workflows with cross-row or cross-service invariants | Any option **with sound transactions/protocols** | SERIALIZABLE/locking, outbox/saga, idempotency; ORMs don't decide for you. |

Individual queries can move from JPA to explicit SQL without rewriting the whole domain. Still, running parallel adapters **must not** create multiple update paths mutating the same entity under conflicting concurrency rules.

## 11. Choosing by Transactions and Data Correctness

One criterion invisible in framework demos is **where transactions end and how conflicts are caught**.

### 11.1. Every Write Operation Needs One Clear Boundary

Stock deduction and reservation insert must commit or roll back together across JDBC, Spring JDBC, JPA, jOOQ, MyBatis, and R2DBC. If a repository opens a connection outside the transaction manager, partial updates can commit independently and leave skewed data.

With JPA, errors may surface only at flush/commit rather than on setters. With explicit SQL, a succeeding `UPDATE` can still roll back if a later step fails. **Never report "durably saved" from one statement's success before transaction commit.**

### 11.2. Optimistic and Pessimistic Locking Are Independent of Framework Name

For single-row updates, options include:

- `UPDATE ... WHERE version = ?` incrementing version in the same command.
- JPA `@Version` on managed entities, followed consistently by every write path.
- `SELECT ... FOR UPDATE` or DB locks to protect a read–decide–write sequence.
- `UPDATE ... WHERE available >= ?` enforcing a single-row invariant directly.

For multi-row invariants — such as ensuring at least one doctor remains on call — two transactions can update two separate rows and break the invariant (*write skew*). That demands `SERIALIZABLE`, locking a shared guard row, or a conditional counter model. **Neither ORMs, query builders, nor mappers replace transaction-schedule analysis.**

### 11.3. Retries Must Attach to Business Boundaries

Deadlocks, serialization failures, query timeouts, and disconnects around commit are distinct events. PostgreSQL `40001` normally requires retrying the **entire aborted transaction**; losing a `COMMIT` ACK leaves outcome unknown and requires `request_id` reconciliation.

A library can translate exceptions cleanly yet **cannot know** whether retrying will double-charge a customer. Idempotency keys, unique constraints, outboxes, and outcome queries belong to use-case and architecture design, not annotation counts.

## 12. Auto-Generated SQL Still Needs Inspection

Auto-generating SQL cuts code lines, yet guarantees neither good execution plans nor single execution.

### N+1 Queries

Suppose a query fetches 100 orders and a loop reads each order's line items:

```text
SELECT orders ...                      -- 1 query
SELECT order_lines WHERE order_id = 1  -- query 2
SELECT order_lines WHERE order_id = 2  -- query 3
...
SELECT order_lines WHERE order_id = 100

Nearly 101 round trips instead of a few well-planned data-loading queries.
```

This commonly happens when ORMs lazy-load associations in loops; explicit SQL can make the exact same mistake by calling a repository method per row. Mitigate via fetch joins, entity graphs, batch fetching, projections, batched ID queries, or API redesign.

### Measure, Don't Guess

Across every choice, observe:

1. SQL statements per request; any unintended round trips?
2. Real execution time, lock/I/O wait times, and p95/p99 latency.
3. Rows read, bytes transferred, mapping cost, and memory footprint.
4. Are indexes used or are queries scanning large tables?
5. Connection and transaction hold times; are pools queuing or is the DB saturated?
6. Retried transactions, constraint errors, and ambiguous commit outcomes.

On PostgreSQL, inspect queries with `EXPLAIN (ANALYZE, BUFFERS)` **in an appropriate environment**. Remember `ANALYZE` actually executes the statement; for DML with side effects, use controlled test/rollback procedures and never run carelessly in production.

**Hand-written SQL is not automatically faster than an ORM.** Given identical queries and execution plans, performance is comparable; differences usually stem from query counts, fetch/flush behavior, mapping overhead, and resource hold times.

## 13. Data Models, Migrations, and Technology Lock-In

Your persistence library shapes how schemas evolve:

- **JPA entities:** mappings clarify relationships and constraints at the app layer, yet auto-DDL updates are never a safe production migration strategy.
- **jOOQ codegen:** Java schema types must regenerate in lockstep with migrations; without pipeline discipline, schema drift surfaces late.
- **MyBatis / explicit SQL:** queries and mappings must update when columns/types change; run real-DB query tests.
- **JDBC / Spring JDBC:** direct control, yet easy to miss a SQL string during schema changes; contract and integration tests are vital.
- **R2DBC:** verify data-type, driver, and transaction support on your deployment platform.

Controlled migrations typically use Flyway or Liquibase with **expand → backfill → switch code → contract** steps as required. Renaming a column during rolling deployments requires both old and new app versions to run smoothly across the transition.

**Principle:** the database schema is a shared system asset, not an automatic mirror of Java classes. Constraints like `CHECK`, `UNIQUE`, `FOREIGN KEY`, and indexes must be designed, version-controlled, tested, and rolled out deliberately.

### How Worried Should You Be About Lock-In?

More convenient tools often encourage heavier reliance on proprietary lifecycles and extensions. Yet **avoiding framework lock-in by hand-rolling your own mini-ORM is rarely worthwhile**.

When assessing portability, evaluate:

- Does the domain model depend directly on persistence APIs?
- Can repository interfaces express business contracts without leaking `EntityManager` or `ResultSet`?
- Is dialect-specific SQL isolated in adapters rather than scattered across services?
- How essential are proprietary features, what do tests cost, and what value do they return?
- Is there any realistic business or operational need to swap databases mid-product lifecycle?

Not every system needs an abstraction layer promising "swap databases in one day." Deliberately using key PostgreSQL or MySQL features is often worthwhile when the team accepts and manages that dependency.

## 14. Operations, Security, and Connectivity Are Mandatory Criteria

Data frameworks are only part of the write path. An app with a cutting-edge ORM still fails if pools exhaust, queries lack timeouts, DB privileges are overly broad, or backups have never been restore-tested.

### Connections and Resources

When picking a stack, determine:

- Are driver and pool compatible with the database version?
- What is the max connections **per instance**, and total connections at peak or during rolling deploys?
- How long does the app hold connections, and are transactions ever open across external API calls?
- Are pool acquisition, statement, lock, and transaction timeouts configured appropriately?
- How are primary/read replicas used, and where could stale reads break invariants?
- On broken connections or proxy failovers, what exceptions surface and how does recovery work?

On JDBC stacks, HikariCP is a common pool; on R2DBC, use reactive-compatible pooling. **Never copy JDBC pool settings verbatim onto R2DBC** without checking semantics and metrics.

### Security

Every adapter must use **parameter binding**, never concatenating user values into SQL; grant least-privilege DB permissions; manage credentials securely; enforce API/domain authorization and tenant scoping.

ORMs do not block SQL injection when dynamic queries are misused. SQL mappers are equally vulnerable if string interpolation replaces parameter binding. Audit batch jobs and higher-privilege stored procedures for privilege-escalation paths.

### Durability and Recoverability

Deciding crash/failover survival and RPO/RTO targets is an architectural duty. Database WAL, flush policies, replication, backups/PITR, and restore drills cannot be replaced by `@Transactional` or mapper libraries. Integration-test commit boundaries and idempotency explicitly.

## 15. Deciding with a Small Measured Spike

Rather than debating "Hibernate is easier" vs. "plain SQL is always faster," pick **two or three realistic candidates** and build a spike against identical business requirements.

### Step 1: Write the Functional Contract

Example:

> API accepts `request_id`, `sku`, and `quantity`; reserves only active items; never drives stock negative; applies each request at most once; creates the reservation in the same transaction; and supports outcome reconciliation after timeouts.

Functional tests and seed datasets must stay identical across candidates.

### Step 2: Pick a Representative Workload

A useful spike covers at least:

- Simple CRUD across related tables.
- A conditional update under two-transaction contention.
- A multi-join query or wide projection.
- A batch or bulk write if present in real traffic.
- A simulated commit/connection failure verifying reconciliation.

Never benchmark `SELECT 1` and extrapolate to an order-processing system.

### Step 3: Set Verification Criteria

| Category | Evaluation Questions |
|---|---|
| **Correctness** | Do invariants hold under contending transactions? Are timeouts/ambiguous commits handled? |
| **Performance** | Throughput, p95/p99 latency, SQL/request count, CPU, memory, connection hold time? |
| **Querying** | Can the hardest SQL be expressed while controlling its execution plan? |
| **Productivity** | Boilerplate level, testability, onboarding and code-review cost? |
| **Schema** | Migrations, code generation, rollout compatibility, preventing schema drift? |
| **Operations** | Metrics, SQL logging/tracing, errors, timeouts, pooling, recovery? |
| **Evolvability** | Do policy or query changes ripple across multiple layers? |
| **Dependency risk** | Provider-only features, licensing, compatibility, maintenance cost? |

### Step 4: Measure Under Fair Conditions

Keep the database, schema, indexes, dataset, instance sizes, JDK, pool/connection budgets, client concurrency, and request mix equal. Warm up to steady state before comparing. Measure at moderate load, near saturation, and under bursts.

If Candidate A emits 1 SQL query while B emits 101 due to N+1, record **why** the gap appeared, tune B's fetch plan properly, and re-measure. Good results pair clean code review, concurrency tests, and clear root-cause observability — not just one throughput number.

### Step 5: Make a Conditional Decision

A well-reasoned conclusion reads like:

> "Use Spring Data JPA for straightforward aggregates to reduce mapping code; use jOOQ for multi-CTE reporting and dynamic queries; keep transactions in application services; enforce stock updates via conditional SQL; share one migration pipeline and integration test suite."

This is a **use-case-driven decision**, not "framework A beats framework B everywhere."

## 16. Three Architectural Scenarios and How to Choose

### Scenario A: Steady Internal CRUD System

A records-management app with relatively simple relational entities, few analytical queries, moderate load, and a team experienced in Spring. **JPA/Hibernate with Spring Data JPA** cuts boilerplate substantially, provided fetch strategies, transaction boundaries, constraints, migrations, and SQL tests are in place. Do not add jOOQ merely to replace clear `findById` calls.

### Scenario B: High-Load Order-Processing Platform

Workloads involve inventory, quotas, state transitions, retries, idempotency, and concurrent updates. **Spring JDBC or jOOQ for conditional updates** expresses SQL contracts cleanly, while JPA can still serve other aggregates. Success hinges on transaction boundaries, 0-row update handling, unique request IDs, version checks, and benchmarking lock/commit latency — never on repository line count.

### Scenario C: Complex Reporting Query Service

Requirements include CTEs, window functions, multi-table joins, pagination, and wide projections. **jOOQ or explicit SQL via Spring JDBC/MyBatis** are strong candidates. JPA can still manage entity writes, yet never force huge object graphs to hydrate just to render a report table. Measure payload sizes, indexes, and query plans.

Across all three scenarios, a library that is **fit for purpose, familiar, and cleanly verifiable** outperforms a newer choice picked purely for promised automation.

## 17. Misconceptions to Avoid

| Claim | What to Understand Instead |
| --- | --- |
| "Fewest repository lines equals the best system." | Productivity is one factor; correctness and operability often outweigh it. |
| "JPA prevents all race conditions automatically." | ORMs do not guard every invariant, especially multi-row invariants. |
| "Hand-written SQL is always faster than Hibernate." | Compare query counts, execution plans, fetch behavior, and real load. |
| "With `@Transactional`, data can never be lost on crashes." | Durability depends on DB/WAL/flush/replication and infrastructure. |
| "R2DBC is reactive so the database handles more queries." | Non-blocking does not add DB CPU, I/O, or WAL throughput. |
| "Enlarging the connection pool solves a slow DB." | It may simply lengthen queues and worsen server contention. |
| "Spring Data repositories eliminate inspecting generated SQL." | Watch for N+1, query plans, and round trips. |
| "With `@Version`, direct batch jobs don't need to touch version." | Non-ORM writes can break optimistic locking guarantees. |
| "The latest library is automatically production-ready." | Compatibility, support, drivers, migrations, and ops must be verified. |
| "ORMs let you swap databases effortlessly anytime." | Dialects, schemas, transaction semantics, and custom SQL still create coupling. |
| "Framework exception handling makes retries always safe." | Retries after ambiguous commits require request IDs and reconciliation; exceptions alone don't tell. |

## 18. Self-Check Questions

**Question 1.** An app has many related entities and fairly simple CRUD APIs. Should you reject JPA solely because hand-written SQL seems to offer tighter control?

**Not by default.** Weigh development cost, actual queries, testability, and control needs. JPA can fit well when mappings, fetching, and transactions are managed properly.

**Question 2.** An API using Spring Data JPA reads stock = 5 while two requests simultaneously buy 4. Does a concise `save(entity)` repository call ensure stock never goes negative?

**Insufficient to conclude.** You must understand versioning, locking, transactions, and DB constraints. Use atomic conditional updates or an appropriate concurrency protocol.

**Question 3.** A reporting query uses multiple CTEs and window functions. What criteria favor jOOQ or explicit SQL?

**Expressiveness, reviewability, testability, and tuning of actual SQL**, along with typing/mapping and maintenance cost — not because jOOQ is magically faster than every JPA query.

**Question 4.** If an R2DBC pipeline invokes a blocking JDBC call on the event loop, what is the risk?

The **blocking** JDBC call stalls the reactive thread, raising latency and hurting throughput. Re-evaluate the architecture or isolate blocking work properly.

**Question 5.** Why must two contending transactions be tested on a real DB instead of mocking repositories?

Because mocks fail to simulate real row locks, snapshots, isolation levels, unique constraints, serialization failures, and commit schedules.

**Question 6.** An order-creation request times out around `COMMIT`. Can a generic retry library safely resend it with a new ID?

**No.** Commit may already have succeeded. Reuse the same request ID, idempotency checks, and authoritative reconciliation before retrying.

**Question 7.** Can a team use both JPA and Spring JDBC in the same application?

**Yes**, provided responsibilities are separated cleanly and transactions stay aligned. Avoid native SQL updating rows while a JPA persistence context holds stale entities without proper synchronization/refreshing.

## Conclusion

**Choosing persistence technology means deciding how responsibility is distributed, not maximizing automation.** JDBC, Spring JDBC, JPA/Hibernate, Spring Data JPA, jOOQ, MyBatis, and R2DBC each bring distinct strengths, limits, and costs. Sound decisions start from business invariants, query shapes, transaction boundaries, workloads, diagnosability, and risk tolerance.

In Java applications, keep domains and use cases clear, let the database enforce critical constraints, measure real SQL, test concurrency, and design error handling/retries/idempotency from day one. The best technology is the one enabling your team to **prove data is correct, meet requirements, and operate and evolve the system safely** — whether part of the code is generated automatically or written explicitly.
