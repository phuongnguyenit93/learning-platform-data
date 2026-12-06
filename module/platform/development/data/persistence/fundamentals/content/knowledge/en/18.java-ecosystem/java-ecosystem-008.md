# The Role of Spring JDBC and Spring Data in Data Access

> **Chapter:** Java Ecosystem  
> **Scope:** `DATA_PERSISTENCE_FUNDAMENTALS` — understanding data models, schemas, queries, indexes, transactions, and concurrency control; designing Java persistence boundaries, handling connection errors, schema changes, security, backups, and performance.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **standard Java JDBC**, **Spring JDBC**, **Spring Data JDBC**, and **Spring Data JPA** by responsibility, abstraction level, and SQL execution model.
2. Use `JdbcTemplate` or `NamedParameterJdbcTemplate` to write parameterized queries, read `ResultSet`, check updated row counts, and handle exceptions.
3. Understand the role of `Repository` in Spring Data, JPA persistence contexts/dirty checking, and how Spring Data JDBC persists aggregates without JPA.
4. Place transaction boundaries at the business layer with `@Transactional`, protect data under concurrent requests, and classify errors for safe retries.
5. Select the right data access tool for queries, domain models, schema constraints, performance requirements, and maintainability.

## 1. What Problems Do Spring JDBC and Spring Data Solve?

Java applications routinely execute a sequence of steps: acquire a connection, prepare SQL, bind parameters, execute, map results into objects, manage transactions, close resources, and handle errors. Doing all of this in plain JDBC provides full control yet breeds boilerplate; introducing an abstraction layer cuts repetition and standardizes persistence boundaries.

**Spring JDBC** focuses on **executing developer-authored SQL**: Spring handles most low-level JDBC plumbing while the application retains ownership of SQL statements and result mapping. **Spring Data** is a **family of projects** providing a repository model and data-access components across many storage engines. For relational databases, the two key choices are **Spring Data JDBC** and **Spring Data JPA**; they manage objects very differently.

```mermaid
flowchart TD
    API["Controller / API / Job"] --> UC["Application Service / Use case"]
    UC --> R["Repository / persistence boundary"]
    R --> JDBC["Spring JDBC<br/>JdbcTemplate / Explicit SQL"]
    R --> SDJ["Spring Data JDBC<br/>Aggregate Repository"]
    R --> JPA["Spring Data JPA<br/>Repository + JPA Provider"]
    JDBC --> DRIVER["JDBC Driver / Connection"]
    SDJ --> DRIVER
    JPA --> EM["EntityManager / ORM Provider"]
    EM --> DRIVER
    DRIVER --> DB[("Database")]
```

The diagram depicts **access-path options**, not a mandate to use all three simultaneously. A system may use JPA for domain updates and Spring JDBC for complex SQL reporting, provided transaction boundaries and connection management are wired cleanly.

| Technology | Primary Abstraction | Who Writes SQL? | Object State After Reading |
| --- | --- | --- | --- |
| **Standard JDBC** | `Connection`, `PreparedStatement`, `ResultSet` | Application | Manually mapped objects, no automatic tracking. |
| **Spring JDBC** | `JdbcTemplate`, `NamedParameterJdbcTemplate`, mappers | Application | Plain Java objects; no JPA persistence context. |
| **Spring Data JDBC** | Aggregate root, `CrudRepository`, relational mapping | Framework generates CRUD SQL from mappings; app can write custom queries | Aggregates loaded/saved as data state; **no JPA dirty checking**. |
| **Spring Data JPA** | Entities, `JpaRepository`, `EntityManager`, JPA provider | Provider generates much SQL; app writes JPQL/native SQL as needed | Entities can be **managed** in persistence context; dirty checking on flush. |

Never say "Spring Data is Hibernate." Hibernate is a popular **JPA provider/ORM**, whereas Spring Data JPA builds a repository layer atop JPA; Spring Data JDBC is a separate branch needing neither JPA nor Hibernate to map aggregates.

## 2. Three Conceptual Layers: JDBC, Spring JDBC, and Spring Data

### 2.1. Plain JDBC

JDBC is Java's standard API for talking to databases through a driver. Typical read snippet:

```java
String sql = "SELECT product_id, available FROM stock_item WHERE product_id = ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, productId);
    try (ResultSet rs = statement.executeQuery()) {
        if (rs.next()) {
            long id = rs.getLong("product_id");
            int available = rs.getInt("available");
            // Construct and return application object from read data.
        }
    }
}
```

JDBC offers clear control over SQL, transactions, cursors, and batching. However, repeating statement opening/closing, result mapping, and `SQLException` handling across every repository hurts maintainability. Opening `Connection`s ad hoc inside repositories can also cause operations intended for one workflow to run on separate transactions.

### 2.2. Spring JDBC

`JdbcTemplate` executes SQL, binds parameters, releases JDBC resources, and translates many `SQLException`s into Spring's data-access exception hierarchy. `NamedParameterJdbcTemplate` supports named parameters, making long multi-predicate SQL easier to read.

Common components:

| Component | Purpose |
| --- | --- |
| `JdbcTemplate` | `query`, `queryForObject`, `update`, `batchUpdate`, and common JDBC execution helpers. |
| `NamedParameterJdbcTemplate` | Binds named parameters like `:productId`, improving readability on complex SQL. |
| `RowMapper<T>` | Maps **one row** of a `ResultSet` into an object. |
| `ResultSetExtractor<T>` | Processes the **entire ResultSet**, useful when aggregating multiple rows into nested structures. |
| `DataSource` | Supplies connections, typically backed by a connection pool. |
| `DataAccessException` | Spring's unchecked data-access exception hierarchy; subtypes categorize distinct error classes. |

Spring JDBC **does not** provide an entity manager, JPA-style association cascades, or dirty checking. Modifying a Java record/POJO read by `JdbcTemplate` requires calling an explicit `UPDATE`.

### 2.3. Spring Data

Spring Data establishes shared concepts such as repositories, derived query methods (in supporting modules), pagination, and sorting. Yet **each module adapts to its underlying storage technology**:

- **Spring Data JPA**: builds repositories atop JPA/`EntityManager`, commonly with Hibernate; suitable when you want JPA relationship mappings, associations, persistence contexts, and optimistic locking.
- **Spring Data JDBC**: models aggregates over relational tables more simply; saves whole aggregates by mapping rules without JPA-style lazy loading or dirty checking.
- Other Spring Data modules target MongoDB, Redis, Cassandra, etc.; never assume their transaction or query semantics mirror JPA.

When saying "we use Spring Data," always specify the **exact module** and its mapping/transaction rules.

## 3. Running Example: Reserving Stock While Creating a Reservation

Suppose a store has `product_id = 88` with `available = 5`. A user reserves `3` units via a reservation request. Two concurrent requests must never drive `available` negative.

Illustrative PostgreSQL schema:

```sql
CREATE TABLE stock_item (
    product_id BIGINT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE stock_reservation (
    request_id UUID PRIMARY KEY,
    product_id BIGINT NOT NULL REFERENCES stock_item(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO stock_item(product_id, available, version)
VALUES (88, 5, 0);
```

**Data invariants:** stock available must never be negative; one request ID must never create two separate reservations. Stock count can be guarded via a conditional `UPDATE` or version checks in JPA. Both deducting stock and inserting the reservation must belong to **one transaction**.

Key `request_id` is necessary for idempotency yet **not sufficient on its own for APIs to return prior results automatically**: retry handling must look up the existing key, compare payloads, and return the stored outcome rather than repeating the side effect.

## 4. Spring JDBC: Explicit SQL and Conditional Updates

### 4.1. Reading and Mapping One Row

Spring JDBC repository example using `NamedParameterJdbcTemplate`:

```java
import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

record StockView(long productId, int available) {}

@Repository
public class StockJdbcRepository {
    private final NamedParameterJdbcTemplate sql;

    public StockJdbcRepository(NamedParameterJdbcTemplate sql) {
        this.sql = sql;
    }

    public Optional<StockView> find(long productId) {
        List<StockView> rows = sql.query(
            """
            SELECT product_id, available
            FROM stock_item
            WHERE product_id = :productId
            """,
            Map.of("productId", productId),
            (rs, rowNum) -> new StockView(
                rs.getLong("product_id"),
                rs.getInt("available")
            )
        );
        return rows.stream().findFirst();
    }

    public boolean reserve(long productId, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        int updated = sql.update(
            """
            UPDATE stock_item
            SET available = available - :quantity
            WHERE product_id = :productId
              AND available >= :quantity
            """,
            Map.of("productId", productId, "quantity", quantity)
        );
        return updated == 1;
    }
}
```

Putting the condition directly in the single-row `UPDATE` avoids the classic bug "read 5, both requests compute 5 - 3 and write 2". Under PostgreSQL `READ COMMITTED`, two `UPDATE`s hitting the same row serialize via row locks; `available >= :quantity` is evaluated against the latest committed row version once the lock clears. Only one request succeeds in reserving 3 out of 5.

Here `find` returns `Optional` instead of calling `queryForObject` because absence is a normal case. `queryForObject` throws `EmptyResultDataAccessException` on zero rows and fails on unexpected row counts. Choose the API matching desired semantics.

### 4.2. Placing Transactions at the Business Layer

Continuing with a service using `JdbcTemplate`:

```java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ReservationJdbcService {
    private final StockJdbcRepository stock;
    private final JdbcTemplate jdbc;

    public ReservationJdbcService(
            StockJdbcRepository stock, JdbcTemplate jdbc) {
        this.stock = stock;
        this.jdbc = jdbc;
    }

    @Transactional
    public void reserve(UUID requestId, long productId, int quantity) {
        if (requestId == null || quantity <= 0) {
            throw new IllegalArgumentException("Invalid reservation");
        }

        if (!stock.reserve(productId, quantity)) {
            throw new IllegalStateException("Insufficient stock");
        }

        jdbc.update(
            """
            INSERT INTO stock_reservation (request_id, product_id, quantity)
            VALUES (?, ?, ?)
            """,
            requestId, productId, quantity
        );
    }
}
```

**A matching Spring transaction manager for the `DataSource` is required**, and both repositories must use the same managed resource. If `INSERT` fails (e.g., duplicate `request_id`), the unchecked exception propagating out triggers Spring to roll back the earlier stock deduction under default rules.

This service intentionally focuses on **atomicity and conditional updates** and omits idempotent replay responses. In a real API, when an earlier request may have committed while the client lost its reply, look up `request_id` on a fresh connection/transaction or handle **same-key retries** with payload verification. Never mint a new `UUID` and rerun the operation.

### 4.3. When Is Spring JDBC Especially Suitable?

Spring JDBC works well when:

- SQL is carefully designed and tuned, using CTEs, window functions, `RETURNING`, bulk operations, or PostgreSQL-specific syntax.
- You need the exact **number of updated rows** to drive business decisions.
- Functionality primarily reads DTOs, reports, aggregations, or specialized queries.
- You want explicit control over reads, locks, batching, and update predicates, and domain objects/associations are straightforward to map manually.

The trade-off is maintaining SQL, mappings, column/schema changes, and custom queries yourself. Spring JDBC does not "auto-generate repositories" from domain models and does not replace migrations or index design.

## 5. Spring Data JPA: Repositories Combined with EntityManager

With Spring Data JPA, repositories like `JpaRepository<StockItem, Long>` expose entity operations while the JPA provider generates SQL. Entities read within a persistence context become **managed**, so state mutations are synced on `flush`/`commit`.

### 5.1. Entity and Optimistic Locking

Entity model mapping the `stock_item` table from section 3:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "stock_item")
public class StockItem {
    @Id
    @Column(name = "product_id")
    private Long productId;

    @Column(name = "available", nullable = false)
    private int available;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    protected StockItem() {
        // Constructor for JPA.
    }

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (available < quantity) {
            throw new IllegalStateException("Insufficient stock");
        }
        available -= quantity;
    }
}
```

`@Version` enables **optimistic locking**. When two transactions read `stock_item.version = 0` and both mutate it, the JPA provider can emit a version-checked update such as:

```sql
-- Illustrative SQL; the actual provider determines the final statement.
UPDATE stock_item
SET available = 2, version = 1
WHERE product_id = 88 AND version = 0;
```

Once one transaction commits and increments `version`, the second attempting to update against the stale version receives an optimistic locking failure at flush/commit; it must roll back and consider retrying in a fresh transaction. This differs from Spring JDBC's `UPDATE ... WHERE available >= ?`. Both still require checking business invariants and handling contention errors.

### 5.2. Repository and Service

```java
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

public interface StockItemRepository
        extends JpaRepository<StockItem, Long> {}

@Service
public class JpaStockService {
    private final StockItemRepository stockItems;
    private final ReservationJpaRepository reservations;

    public JpaStockService(
            StockItemRepository stockItems,
            ReservationJpaRepository reservations) {
        this.stockItems = stockItems;
        this.reservations = reservations;
    }

    @Transactional
    public void reserve(UUID requestId, long productId, int quantity) {
        StockItem stock = stockItems.findById(productId)
            .orElseThrow(() -> new IllegalArgumentException("Unknown product"));

        stock.reserve(quantity); // Managed entity inside transaction.
        reservations.save(new Reservation(requestId, productId, quantity));
        // Dirty checking and flush occur at the transaction boundary.
    }
}
```

`ReservationJpaRepository` and the `Reservation` entity above represent JPA components mapped to `stock_reservation` with `request_id` as primary key; they would be defined in a full project. Key point: **the service coordinates the business workflow**, repositories handle loading/saving entities, and `@Transactional` binds stock deduction and reservation persistence together.

Never assume `save()` always issues SQL or commits immediately: SQL can wait until flush and the transaction manager decides commit. Furthermore, modifying a managed entity normally **does not even require calling `save()`** for JPA to persist the change.

### 5.3. Value and Cost of JPA

Spring Data JPA shines when a domain has rich aggregates/entities with associations needing navigation, entity lifecycles, dirty checking, and optimistic locking. Repositories eliminate CRUD boilerplate, supporting derived query methods and `@Query` with JPQL or native SQL.

Still, JPA does not remove the need to understand SQL:

- **N+1 queries** arise when loading a list of entities and traversing lazy associations per row.
- `JOIN FETCH` or `EntityGraph` must be chosen carefully; over-fetching bloats read payloads and complicates pagination.
- Bulk JPQL `UPDATE`/`DELETE` statements go straight to the DB, leaving managed entities in the context **stale**; never expect them to follow normal dirty checking.
- Auto-generated queries may not align well with indexes or predicates; inspect actual SQL, round trips, and execution plans.
- `@Version` does not protect external JDBC/native SQL writes that skip version predicates.

If an API only needs three columns from a large result set, DTO projections or Spring JDBC can be simpler and leaner than hydrating full entity graphs.

## 6. Spring Data JDBC: Repositories for Relational Aggregates

**Spring Data JDBC is different from Spring Data JPA.** It maps objects to relational tables along aggregate boundaries with similar-looking repository interfaces, yet **has no JPA persistence context, dirty checking, lazy loading, or `EntityManager`**.

Example single-row aggregate `stock_item`:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.relational.core.mapping.Column;
import org.springframework.data.relational.core.mapping.Table;
import org.springframework.data.repository.CrudRepository;

@Table("stock_item")
public class StockAggregate {
    @Id
    @Column("product_id")
    private Long productId;

    @Version
    private Long version;

    private int available;

    public void reserve(int quantity) {
        if (quantity <= 0 || quantity > available) {
            throw new IllegalStateException("Cannot reserve stock");
        }
        available -= quantity;
    }
}

interface StockAggregateRepository
        extends CrudRepository<StockAggregate, Long> {}
```

After loading an aggregate via `findById`, the app modifies it and must explicitly call `save`; mutating the object **without calling `save`** emits no `UPDATE` via dirty checking. Spring Data JDBC's `@Version` detects optimistic locking conflicts on mapped aggregate saves.

For aggregates with child collections, Spring Data JDBC follows rules that persist the **entire aggregate**, which may delete and re-insert dependent rows on save depending on mapping and state. Understand ownership, child lifecycles, foreign keys, triggers, and SQL cost before applying it to large graphs. Never view Spring Data JDBC as "JPA without Hibernate."

Service example:

```java
@Transactional
public void reserveUsingSpringDataJdbc(long productId, int quantity) {
    StockAggregate stock = repository.findById(productId)
        .orElseThrow(() -> new IllegalArgumentException("Unknown product"));

    stock.reserve(quantity);
    repository.save(stock); // Explicitly persist the aggregate.
}
```

Here `repository` is an injected `StockAggregateRepository` inside a Spring service. This example saves **only the inventory aggregate** without creating the reservation row; if business rules need both, perform both in the same transaction alongside proper idempotency/request-key handling.

Spring Data JDBC fits best when you want relational mapping and repositories for clean aggregates without complex lazy loading, avoiding persistence context side effects. The trade-off is careful aggregate design: cross-aggregate references should typically be plain IDs rather than mimicking JPA entity graphs everywhere.

## 7. What Is the Responsibility of the Repository Layer?

A repository is a **data-access gateway shaped for domain/use-case needs**, not the coordinator of multi-step business transactions.

One clean separation of concerns:

| Layer | Primary Responsibility | Example |
| --- | --- | --- |
| Controller / API | Parse requests, basic format validation, auth, HTTP mapping | `POST /reservations` with `request_id` |
| Application service | Check authorization, coordinate invariants, set transactions, handle business cases | Deduct stock and insert reservation atomically |
| Repository / adapter | Run queries, map data, lock/update, return access outcomes | `reserveIfAvailable`, `findById` |
| Database | Persist data durably, enforce locks, constraints, and transactions | `CHECK`, `UNIQUE`, `FK`, WAL |

A **Spring Data repository** may be a framework-implemented interface; a **Spring JDBC repository** is normally a hand-written class. Both can satisfy a domain port interface when isolating business rules from persistence library choices.

Application-side port contract example:

```java
public interface StockPort {
    boolean reserveIfAvailable(long productId, int quantity);
}
```

A Spring JDBC adapter can implement this via `UPDATE ... WHERE available >= ?`. Another adapter might use JPA/optimistic locking, provided it preserves the same success/failure semantics without swallowing transaction errors. Never invent elaborate abstractions merely to disguise one SQL statement; interfaces pay off when aiding business testing or swapping implementations without changing rules.

## 8. Transaction Boundaries Are a Shared Responsibility

**`@Transactional` is not exclusive to JPA.** Spring manages transactions across multiple data access tools via the appropriate transaction manager:

- Plain Spring JDBC normally uses `JdbcTransactionManager`/`DataSourceTransactionManager` for a `DataSource`.
- JPA normally uses `JpaTransactionManager` to coordinate the JPA `EntityManager`; mixing JDBC on the same datasource requires proper integration config rather than assuming unpooled/external JDBC connections join automatically.
- Spring Data JDBC builds on Spring's transaction infrastructure and JDBC resources; repositories follow module/config transaction semantics.

Boundaries belong at the **application service/use case**: one transaction wraps stock deduction + reservation insert rather than committing each independently.

### 8.1. Common Pitfalls

1. Under typical Spring proxy setups, calling `this.reserve()` inside the same class **bypasses the `@Transactional` interceptor**. Route calls through bean proxies and verify AOP configuration.
2. When an operation touches two independent `DataSource`s/databases, a single `@Transactional` **does not create a distributed transaction** across both. Use coordination, outbox, or compensating workflows.
3. `readOnly = true` is an optimization hint, not a substitute for DB authorization or an absolute guarantee against writes in every setup.
4. Spring rolls back on `RuntimeException`/`Error` by default; checked exceptions may require `rollbackFor` or explicit configuration. Catching exceptions and returning normally can allow commit.
5. In JPA, `flush` sends SQL yet **does not commit**; a subsequent rollback still undoes transaction work.
6. Never hold transactions open across HTTP calls, email sending, or user waits. DB transactions cannot roll back side effects completed in external services.

### 8.2. Read-Then-Write Under Concurrency

Reading `available = 5`, computing `5 - 3` in Java, and running `UPDATE stock_item SET available = 2` risks lost updates when two transactions read concurrently. For single-row stock, prefer:

```sql
UPDATE stock_item
SET available = available - :quantity
WHERE product_id = :productId
  AND available >= :quantity;
```

Or use JPA `@Version` to detect concurrent edits and roll back/retry conditionally. When invariants span **multiple rows**, extend either approach with guard-row locks, suitable constraints, or `SERIALIZABLE` plus designed retries. Choosing a data-access library **never replaces concurrency control**.

## 9. Queries, Pagination, and Performance

### 9.1. Measure with Real SQL

To tune data access, inspect:

- **Round trips** from Java to DB, payload size, and loaded row counts.
- **Queries and execution plans**: index coverage for `WHERE`, `JOIN`, `ORDER BY`, selectivity, and table size.
- **Write overhead**: number of indexes updated, row locks, transaction duration, contention, and retries.
- **Mapping/ORM overhead**: entity graph size, dirty checking, traversed collections, and batch sizes.

With PostgreSQL, inspect in an appropriate environment:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT product_id, available
FROM stock_item
WHERE product_id = 88;
```

`ANALYZE` inside `EXPLAIN` **actually executes the statement**, so use caution with data-modifying queries. Microbenchmarks do not prove one tool is universally faster: Spring JDBC has less mapping overhead for simple DTO queries, while well-tuned JPA with batching/fetching suits complex domains and cuts boilerplate. Measure against expected workloads.

### 9.2. Pagination and N+1

Spring Data JPA supports `Pageable`, `Page<T>`, and `Slice<T>` (per API), though `Page` runs an extra total count query; on huge datasets, counting and high offsets become expensive. "Load more" endpoints can consider keyset/seek pagination with deterministic sort keys when requirements allow.

When JPA loads 100 orders and a loop calls `order.getCustomer()`, lazy associations can emit extra `SELECT`s unless fetched properly. Prevent this with DTO projections, selective fetch joins/`EntityGraph`, or batched lookups. Spring JDBC can equally suffer N+1 if repositories query inside loops — N+1 is a **query-organization problem**, not exclusive to JPA.

### 9.3. Batching and Resources

`JdbcTemplate.batchUpdate` groups parameter sets over the JDBC protocol. Batching helps bulk inserts/updates, though it must be measured against your actual driver, DB, batch size, and transaction.

JPA supports JDBC batching via provider config; understand when `flush` fires and how identity generators affect batching eligibility. When Spring Data JDBC saves aggregates with large collections, measure generated SQL counts too.

For large query results, never hold `ResultSet`/streams or persistence contexts open longer than needed; use chunking, driver/DB-appropriate fetch sizes/cursors, and ensure resources close. Connection pools reuse sockets, yet **pooling never removes DB connection limits**. Long transactions monopolize connections and locks, stalling all access paths.

## 10. Error Handling, Retries, and Recoverability

Spring JDBC and Spring Data wrap failures into `DataAccessException` or compatible types. Still, applications must classify by **error semantics**, not merely class name:

| Error Category | Examples | Strategy |
| --- | --- | --- |
| Data integrity violation | Unique key, FK, `CHECK` | Roll back; map to domain invariant error; never retry blindly. |
| Record not found | Empty `findById`, zero-row query | Return not-found or domain branch; do not turn into an infrastructure fault. |
| Optimistic locking | `@Version`/version check failure | Must roll back; reload and decide whether to retry or report conflict. |
| Deadlock / serialization failure | PostgreSQL SQLSTATE `40P01`, `40001` | Retry **entire transaction** in a fresh transaction, bounded with backoff. |
| Timeout or connection lost before commit outcome known | JDBC/driver drop around `COMMIT` | **Outcome may be indeterminate**; reconcile by durable key, never generate new request key. |
| Connection unavailable | DB/pool exhausted, network fault | Record incident; bounded retry if safe and non-duplicating. |

When **connection drops right at commit**, Java receives an exception even though the DB may have committed cleanly. Never assume every `SQLException` or `DataAccessException` means rollback. Reservation or payment APIs need a unique `request_id`, durable outcome records, and same-key retry protocols.

**Neither Spring Data JPA `save` nor Spring JDBC `update` solves business-level idempotency.** That belongs to schema and use-case design.

In production, log error codes, SQLSTATE, constraint names, or operation IDs for investigation without printing DB passwords, tokens, account numbers, or unnecessary PII. Spring's exception translation should never excuse skipping DBMS diagnostics.

## 11. Security, Schema Evolution, and Operations

### 11.1. Parameterized Queries

`JdbcTemplate`, `NamedParameterJdbcTemplate`, and parameterized `@Query` separate input values from SQL syntax. **Never concatenate** client input into SQL strings:

```java
// Wrong: client data concatenated straight into SQL.
String unsafeSql =
    "SELECT * FROM stock_item WHERE product_id = " + userInput;

// Right: JDBC parameter binding for values.
jdbc.query(
    "SELECT product_id, available FROM stock_item WHERE product_id = ?",
    (rs, n) -> new StockView(
        rs.getLong("product_id"), rs.getInt("available")
    ),
    productId
);
```

**SQL identifiers** like table/column names or `ORDER BY` directions generally cannot be bound as `?` values. To support dynamic sorting, enforce an **allowlist** mapping valid tokens to fixed SQL expressions rather than interpolating client strings.

### 11.2. Tenant Isolation and Authorization

A repository can run valid SQL and still leak data if it omits `tenant_id` or ownership predicates. Verify permissions and tenant identity in the application service, scope queries/constraints accordingly, and consider DB Row-Level Security when suitable. Never trust client-supplied IDs to read arbitrary rows.

### 11.3. Schema Evolution

Tools like Flyway/Liquibase manage schema migrations, yet no data-access framework makes migrations automatically safe. When adding columns, altering types, adding unique indexes, or splitting tables, coordinate:

1. Running Java versions alongside each repository's mappings/SQL.
2. Backward-compatible schema expansion, data backfills, and constraint enforcement once data is clean.
3. Periods when old and new application versions run concurrently during rollout.
4. Index build timing, DDL locks, read/write impact, and rollback plans.

For JPA, never treat startup schema auto-generation as a production migration strategy. For Spring JDBC, hand-written SQL must evolve with DDL; for Spring Data JDBC/JPA, mapping annotations must stay consistent with DDL too.

### 11.4. Durability and Backups

Neither Spring JDBC nor Spring Data replaces WAL, backup/restore, DB privileges, or post-recovery integrity checks. Committed transactions rely on DB durability per operational settings; applications must still handle connection drops, failovers, replays, and **actual restore recovery points**. Idempotency records, outboxes, and business history must be included in backup/retention policies so retries after outages can reconcile safely.

## 12. Choosing Technology by Task

| Scenario | Starting Candidate | Rationale |
| --- | --- | --- |
| SQL reports with joins/CTEs/window functions returning DTOs | **Spring JDBC** | Transparent SQL and result mapping; straightforward plan tuning. |
| Conditional inventory deduction via `UPDATE ... WHERE available >= ?` | **Spring JDBC** or custom update query | Easy to check affected row counts and enforce atomic predicates. |
| CRUD and navigating rich domain relations with lifecycle/dirty checking | **Spring Data JPA** | Repositories + JPA entity mapping, persistence context, optimistic locking. |
| Relatively simple relational aggregates wanting clear mapping/repositories | **Spring Data JDBC** | Explicit aggregate persistence without JPA context side effects. |
| Reading large lists with few columns | **JDBC/DTO projection** or JPA query projection | Avoids loading unnecessary object graphs. |
| Existing JPA system with one query needing special tuning | **Keep JPA for domain flows, add controlled JDBC** | No need to rewrite the entire persistence layer for one SQL query. |

These are **design heuristics**, not speed rankings. Final decisions rest on business invariants, SQL observability, real load, domain complexity, team skills, and maintenance cost. Justify choices per use case rather than assuming "less code is better."

## 13. Hands-On Lab: Comparing Three Ways to Reserve Stock

**Problem:** database has `stock_item(product_id=88, available=5)`. Two requests each try to reserve `3` units. Each request carries a stable `request_id`; after both concurrent requests finish, at most one reservation succeeds, and remaining stock is non-negative.

**Tasks:**

1. Create the `stock_item` and `stock_reservation` schema from section 3 with all stated constraints.
2. **With Spring JDBC:** use `UPDATE ... WHERE available >= ?`, check updated row count, and insert reservation inside the same `@Transactional`.
3. **With Spring Data JPA:** map an entity with `@Version`; have two transactions read the same version, attempt reservation, and observe optimistic locking and rollback on the losing request.
4. **With Spring Data JDBC:** define an aggregate with `@Version`; call `save` after mutating and verify updates do not rely on dirty checking.
5. Inject an error when inserting `stock_reservation` after stock deduction; verify rollback restores prior inventory.
6. Resend the same `request_id` after the first request succeeds; add payload/result reconciliation so stock is not deducted twice.
7. Compare actual SQL statements, query counts, connections/transactions, lock waits, and outcomes under concurrency.
8. Simulate a commit-wait timeout; avoid treating the connection error as a guaranteed rollback and reconcile via `request_id`.

**Checks to Verify**

| Test Case | Expected Outcome |
| --- | --- |
| Two requests with distinct keys both reserve 3 out of 5 | Only one succeeds; `available = 2`. |
| Reservation insert fails | Stock deduction in the same transaction rolls back. |
| JPA two transactions edit same version | Version checked; both cannot commit against stale state. |
| Spring Data JDBC mutates object without `save` | Setter alone writes no changes. |
| Retry with same `request_id` and matching payload | Returns stored outcome without deducting stock again. |
| Retry with same key and different payload | Returns conflict error without applying new mutation. |
| Connection dropped at commit | State treated as indeterminate until reconciled by request key. |

**Self-Check Questions**

1. Which boilerplate of plain JDBC does Spring JDBC eliminate, and what must the application still design?
2. Why doesn't `JdbcTemplate` persist changes automatically when you mutate a fetched Java object?
3. How do Spring Data JPA and Spring Data JDBC differ regarding persistence context, dirty checking, and calling `save` on an aggregate?
4. When `@Transactional` sits on a method invoked via `this.method()`, what can happen in proxy mode?
5. Why can `UPDATE ... WHERE available >= ?` prevent two requests from over-deducting stock?
6. Does `@Version` automatically protect direct JDBC updates? What predicate must be added?
7. In Spring Data JPA, how do N+1 queries arise and what options mitigate them?
8. Why is a `DataAccessException` while awaiting commit insufficient to conclude the transaction rolled back?
9. For a 500,000-row report needing three columns, what factors should you weigh before picking JPA entities vs. DTO queries?
10. When evolving production schemas, how must JDBC repositories and JPA/Data JDBC mappings be coordinated?

## Remember

**Spring JDBC** makes writing and running explicit SQL cleaner with minimal JDBC boilerplate, fitting specialized queries and conditional updates. **Spring Data** provides a repository model; **Spring Data JPA** leverages a JPA provider and persistence context for entity management, whereas **Spring Data JDBC** persists relational aggregates more simply without JPA dirty checking.

Choosing a tool never replaces persistence design: transactions must wrap the right business operations, constraints and indexes must enforce invariants, concurrency errors must be classified, SQL must be measured against real data, and retries after connection drops require durable request keys. A clean service/repository boundary helps Java preserve correctness as data models and systems evolve.
