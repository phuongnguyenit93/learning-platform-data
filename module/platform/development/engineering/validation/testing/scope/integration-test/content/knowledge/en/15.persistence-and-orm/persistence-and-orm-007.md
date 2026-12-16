# Flush, Clear, and the Risk of Only Checking Persistence Context Data

> **Chapter:** Persistence and ORM  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learn how to design integration tests verifying real interactions among APIs, services, databases, messaging, and external dependencies. This lesson combines JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable test suites in CI.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish the **persistence context (first-level cache)**, Hibernate/JPA **flush**, `clear`, **database transaction**, and **commit**.
2. Recognize scenarios where a test calls `persist/save` and then `find`, receiving **the very same managed object** without proving data reached PostgreSQL.
3. Use `flush()` to force the ORM to synchronize SQL and `clear()` to evict managed entities from the persistence context, then verify mappings, DB-generated columns, and database constraints.
4. Understand why **`flush` is not `commit`**; even a test that flushes, clears, and reads back successfully can still roll back when `@DataJpaTest` ends.
5. Choose the right evidence: JPA assertions, `JdbcTemplate` within the same transaction, post-commit queries from an independent transaction, or `RANDOM_PORT` HTTP integration tests.
6. Write JUnit/Spring Boot/JPA/PostgreSQL Testcontainers examples with real migrations, DB-generated fields, and `CHECK` constraints, plus committed-result verification over HTTP.
7. Avoid pitfalls around `saveAndFlush`, query auto-flush, `@Version`, lazy loading, L2 caching, test transactions, and CI cleanup.

## 1. Scenario: The Test Passes, Yet Data Was Never Persisted Durably

Suppose an application creates an order using Spring Data JPA:

```java
OrderEntity order = new OrderEntity(
        orderId, requestId, "BOOK-1", 2, 3000L, OrderStatus.CREATED);

entityManager.persist(order);

OrderEntity found = entityManager.find(OrderEntity.class, orderId);
assertThat(found.getTotalMinor()).isEqualTo(3000L);
```

This assertion can pass because `found` is **the exact `order` object sitting inside the persistence context**. When an entity receives an application-assigned UUID before `persist`, Hibernate may not even need to emit `INSERT` yet.

Thus, the test proved that **EntityManager's RAM cache** holds `3000`, yet it has not proven that:

- The `INSERT` executed on PostgreSQL.
- Column mappings match the schema/migrations.
- Database `CHECK`, `UNIQUE`, foreign keys, or triggers accept the data.
- Database-generated defaults populated accurately.
- The transaction **committed**, rather than sitting uncommitted inside a test transaction.
- Another transaction or HTTP client can read the order.
- Side effects like outbox events or Kafka messages completed.

**Core risk:** reusing an object already sitting in the first-level cache and mistaking that for proof of real persistence. The test may be verifying the **identity map and in-memory state** rather than the database contract.

## 2. Three State Layers: JPA Memory, Transaction Data, and Committed Data

### 2.1. What Is the Persistence Context?

Every JPA `EntityManager` manages a **persistence context**. In Hibernate, it tracks managed entity instances keyed by identity (`entity type` + `primary key`), handling dirty checking, snapshots, and pending synchronization.

For example, inside the same persistence context:

```java
OrderEntity first = entityManager.find(OrderEntity.class, orderId);
OrderEntity second = entityManager.find(OrderEntity.class, orderId);

assertThat(second).isSameAs(first);
```

Once `first` is in the context, the second `find` typically avoids issuing an SQL `SELECT` and returns the exact same Java object. This is helpful for unit-of-work consistency, **yet it easily causes integration tests to merely confirm values they just assigned in memory**.

### 2.2. Entity State Does Not Equal Database State

Suppose `OrderEntity` is managed:

```java
OrderEntity order = entityManager.find(OrderEntity.class, orderId);
order.setQuantity(5); // Dirty checking tracks the change.

assertThat(entityManager.find(OrderEntity.class, orderId)
        .getQuantity()).isEqualTo(5);
```

This assertion passes even before PostgreSQL receives `UPDATE orders SET quantity=5...`, because `find` returns the managed object mutated in RAM.

Only when the transaction flushes does the ORM emit SQL according to the provider's rules and schedule. Only when the transaction commits do valid changes become durable and visible to other transactions per database isolation rules.

### 2.3. Timeline of a JPA Operation

```mermaid
sequenceDiagram
    participant Test as JUnit / EntityManager
    participant PC as Persistence context
    participant DB as PostgreSQL
    participant Other as Independent transaction
    Test->>PC: persist(order)
    Note over PC: Entity managed; INSERT may be deferred
    Test->>PC: find(orderId)
    PC-->>Test: Same managed object
    Test->>PC: flush()
    PC->>DB: INSERT / UPDATE / DELETE
    DB-->>PC: SQL executes or fails
    Test->>PC: clear()
    Note over PC: Detaches all managed entities
    Test->>PC: find(orderId)
    PC->>DB: Queries DB unless hit in another cache
    DB-->>Test: Row within current transaction
    Note over DB: Not necessarily COMMITTED yet
    Test->>DB: COMMIT transaction
    Other->>DB: SELECT under matching isolation
    DB-->>Other: Committed data
```

The diagram depicts the typical flow with PostgreSQL and JPA. Depending on ID strategy, flush mode, queries, second-level cache, and transaction lifecycle, SQL can fire **before** an explicit `flush`; never infer "not flushed = definitely no SQL ran yet".

### 2.4. Concept Comparison Table

| Milestone or Operation | What Is Guaranteed | What Is **Not** Yet Proven |
| --- | --- | --- |
| `persist(entity)` | Entity becomes managed (when valid) | Row committed |
| `repository.save(entity)` | Repository returns entity per `persist`/`merge` semantics | SQL flushed or committed; input reference itself is managed |
| `find` returns same Java instance | First-level cache / identity map works | A `SELECT` hit the DB |
| `flush()` succeeds | Pending operations synchronized to DB within flush scope | Transaction committed or visible to other transactions |
| `clear()` | `EntityManager` stops managing detached entities | DB rolled back, committed, or L2 cache cleared |
| `find` after `flush + clear` | Opportunity to inspect synchronized state, typically from DB | Data definitely committed; guaranteed `SELECT` if L2 cache is on |
| `JdbcTemplate` read in same tx | Database holds the row **inside that transaction** | Another transaction can see it |
| Commit succeeds | DB transaction committed | Kafka consumers or external payments finished |
| HTTP returns 201 after service commit | Response and commit per implementation contract | Downstream events all arrived |

**Formula to remember:** `flush != commit`; `clear != rollback`; `find != SELECT`; `saveAndFlush != commit`.

## 3. What Does `flush()` Do in JPA/Hibernate?

`EntityManager.flush()` tells the JPA provider to **synchronize pending persistence context changes to the database** within the active transaction. Hibernate emits `INSERT`, `UPDATE`, or `DELETE` statements on flush.

For example:

```java
entityManager.persist(order);
entityManager.flush(); // SQL is sent and DB errors can surface here.
```

### 3.1. Flush Does Not Keep Data Around After Rollback

```text
BEGIN;
INSERT INTO orders (...);  -- flush already sent SQL
SELECT ... FROM orders;    -- current transaction sees the row
ROLLBACK;                  -- test framework rolls back at test end
```

After rollback, the order does not exist to other transactions. Asserting right after `flush` inside `@DataJpaTest` proves **SQL execution inside the test transaction**, not a durable commit.

### 3.2. SQL Is Not Only Sent When Calling `flush`

Hibernate may flush:

- Before transaction commit.
- Before certain queries to keep query results consistent with pending changes, depending on flush mode.
- When code calls `flush()`/`saveAndFlush()`.
- At other moments depending on ID generation strategy and JPA provider.

For example, `GenerationType.IDENTITY` often requires an immediate `INSERT` to obtain the DB-generated identity. Conversely, an entity with an application-assigned UUID can defer `INSERT` until flush. Tests should not depend on exact SQL timing unless ID strategy and provider behavior are explicitly controlled.

### 3.3. Flush Modes and Query-Triggered Flushes

`FlushModeType.AUTO` is common: the provider may flush prior to queries so results reflect pending mutations, depending on query type and provider. `FlushModeType.COMMIT` differs; visibility of pending changes to pre-commit queries is not guaranteed as in AUTO.

For example:

```java
entityManager.persist(newOrder);

// Query may trigger ORM auto-flush before executing SQL.
Long count = entityManager.createQuery(
        "select count(o) from OrderEntity o", Long.class)
    .getSingleResult();
```

Observing `count` increase **does not** prove `persist` itself emitted SQL earlier; the query itself may have flushed. Even JPA queries are not fully independent of the persistence context.

**To verify database impact:** flush explicitly, manage context state, and when needed read via `JdbcTemplate` or a separate transaction outside the ORM path.

### 3.4. Flush Exposes DB Errors Earlier

A constraint violation often surfaces only when the ORM sends SQL:

```java
entityManager.persist(invalidOrder);
entityManager.flush(); // DB CHECK/UNIQUE/FK can throw here.
```

However, **deferrable** constraints (if configured) may be checked only at commit; triggers or transaction-end logic can also delay errors. **A successful flush does not guarantee commit will succeed.**

After an SQL/constraint exception in a transaction, the transaction is typically marked rollback-only or the connection is in an error state. Never keep querying or try to "repair" the context in the same test; let the transaction roll back and isolate failure scenarios into separate tests.

## 4. What Does `clear()` Do and Why Do Tests Need It?

`EntityManager.clear()` **detaches all managed entities** from the persistence context. Any **unflushed** changes can be discarded when detaching.

### 4.1. Flush Then Clear to Avoid Reading Stale In-Memory Objects

```java
entityManager.persist(order);
entityManager.flush();
entityManager.clear();

OrderEntity fromPersistence =
        entityManager.find(OrderEntity.class, order.getId());

assertThat(fromPersistence).isNotSameAs(order);
```

After `clear`, the old object is detached. The next `find` fetches or instantiates a fresh copy from the persistence layer. This catches mismatches between in-memory Java state and what the ORM actually synchronized to the database.

**Remember:** JPA/Hibernate may enable a **second-level (L2) cache**. `clear` only clears the first-level persistence context—**it does not evict the L2 cache**. Therefore, `find` after `clear` does not strictly guarantee a SQL `SELECT` hit the database if L2 caching is active. To prove real DB reads, disable L2 cache in tests, inspect SQL, or query directly via JDBC.

### 4.2. Clearing Before Flushing Drops Pending Changes

```java
entityManager.persist(order);
entityManager.clear(); // Not flushed yet: pending INSERT may be lost!
```

With an assigned UUID and deferred `INSERT`, this can leave the order **absent from the DB** even though `persist` ran. That is why persistence verification follows this sequence:

```text
persist / mutate
    -> flush
    -> clear
    -> load again
    -> assert
```

Never treat `clear()` as a "mini rollback". SQL already flushed remains in the transaction; `clear` does not undo it.

### 4.3. `clear` vs. `detach` and `refresh`

| API | Effect | When to Use |
| --- | --- | --- |
| `clear()` | Detaches **all** managed entities | Force test to bypass entire context's L1 cache |
| `detach(entity)` | Detaches **one** specific entity | Bypass state/cache of a single object |
| `refresh(entity)` | Reloads **managed entity** state from DB per provider semantics | Inspect DB-updated/default/trigger values while entity stays managed |
| `flush()` | Synchronizes pending SQL | Surface mappings/constraints/SQL prior to commit |
| `close()` | Closes `EntityManager`; not transaction cleanup | Lifecycle is Spring-managed; never manually close injected `EntityManager` |
| `EntityManagerFactory.getCache().evict(...)` | Evicts L2 cache per scope | Only when verifying L2 cache or forcing independent DB reads |

`refresh` is also **not a commit** and can overwrite unflushed edits on the entity. `detach` does not delete rows. In Spring tests, never call `close()` manually on a Spring-managed `EntityManager`.

## 5. False-Positive Risks in JPA Tests

### 5.1. Anti-Pattern A: Checking Only the Managed Object

```java
@Test
void falsePositiveWhenOnlyCheckingContext() {
    OrderEntity order = sampleOrder();

    entityManager.persist(order);

    // EntityManager can return the EXACT managed order.
    OrderEntity found =
            entityManager.find(OrderEntity.class, order.getId());

    assertThat(found).isSameAs(order);
    assertThat(found.getStatus()).isEqualTo(OrderStatus.CREATED);
}
```

This assertion checks identity map behavior, yet it is insufficient for a JPA↔PostgreSQL integration test. The app might fail at flush due to a missing column or `CHECK` constraint while this test stays green and rolls back without ever emitting SQL.

### 5.2. Anti-Pattern B: `saveAndFlush` Then Asserting the Returned Object

```java
OrderEntity saved = orderRepository.saveAndFlush(order);
assertThat(saved.getStatus()).isEqualTo(OrderStatus.CREATED);
```

`saveAndFlush` requests a flush, surfacing SQL errors sooner than `save`. Yet `saved` is still a **managed entity**; asserting its fields only reads in-memory state. It fails to verify DB-generated columns, guarantees no committed state, and misses round-trip mismatches if entity and SQL write wrong values consistently.

To test mappings, call `entityManager.clear()` and reload; to test commits, use **an independent transaction after commit**.

### 5.3. Anti-Pattern C: `@DataJpaTest` Auto-Rolls Back While Claiming Data "Persisted Durably"

Spring Boot `@DataJpaTest` configures a test transaction and rolls back after every test method by default:

```java
@DataJpaTest
class OrderRepositoryIT {
    @Autowired OrderRepository repository;

    @Test
    void insertOrder() {
        repository.save(sampleOrder());
        assertThat(repository.count()).isEqualTo(1);
    }
}
```

`count()` may trigger a flush or read the row within the current transaction. The test checks part of the repository/SQL, yet the row rolls back when the method exits. When verifying an **HTTP transaction commits**, this test is insufficient.

### 5.4. Anti-Pattern D: Treating Same-Transaction `JdbcTemplate` as External Observation

Inside `@DataJpaTest`, a Spring-managed `JdbcTemplate` connection normally participates in **the exact same transaction** as JPA. JDBC queries see **uncommitted** rows from that transaction.

Thus:

```java
entityManager.flush();
Integer count = jdbc.queryForObject(
        "SELECT COUNT(*) FROM orders WHERE id = ?",
        Integer.class, orderId);
assertThat(count).isEqualTo(1);
```

raises confidence compared to reading a managed entity: the real database processed the SQL. Yet it **still is not** proof of committed visibility to another transaction.

## 6. Schema Setup Example: PostgreSQL Migration and Entity Mapping

To avoid relying on pre-existing tables on a developer's machine, integration tests should apply migrations to fresh PostgreSQL. Suppose Flyway defines:

```sql
-- db/migration/V1__create_orders.sql
CREATE TABLE orders (
    id          UUID PRIMARY KEY,
    request_id  UUID NOT NULL UNIQUE,
    sku         VARCHAR(80) NOT NULL,
    quantity    INTEGER NOT NULL,
    total_minor BIGINT NOT NULL,
    status      VARCHAR(30) NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_orders_quantity_positive CHECK (quantity > 0),
    CONSTRAINT ck_orders_total_nonnegative CHECK (total_minor >= 0)
);
```

This migration assumes **a single `orders` table** to keep focus on JPA semantics. Production schemas with items, inventory, audits, or outbox tables require full schemas and matching transaction/cleanup handling.

### 6.1. Minimal Illustrative Entity

```java
import java.time.OffsetDateTime;
import java.util.UUID;
import jakarta.persistence.*;

enum OrderStatus {
    CREATED, REJECTED
}

@Entity
@Table(name = "orders")
class OrderEntity {

    @Id
    private UUID id;

    @Column(name = "request_id", nullable = false)
    private UUID requestId;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    @Column(name = "total_minor", nullable = false)
    private long totalMinor;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    // DB populates DEFAULT on INSERT; ORM never writes this column.
    @Column(name = "created_at", insertable = false, updatable = false)
    private OffsetDateTime createdAt;

    protected OrderEntity() {} // JPA requires no-arg constructor.

    OrderEntity(UUID id, UUID requestId, String sku,
                int quantity, long totalMinor, OrderStatus status) {
        this.id = id;
        this.requestId = requestId;
        this.sku = sku;
        this.quantity = quantity;
        this.totalMinor = totalMinor;
        this.status = status;
    }

    UUID getId() { return id; }
    UUID getRequestId() { return requestId; }
    String getSku() { return sku; }
    int getQuantity() { return quantity; }
    long getTotalMinor() { return totalMinor; }
    OrderStatus getStatus() { return status; }
    OffsetDateTime getCreatedAt() { return createdAt; }

    void changeQuantity(int nextQuantity) {
        this.quantity = nextQuantity;
    }
}
```

`createdAt` is populated by the database via `DEFAULT CURRENT_TIMESTAMP` and marked `insertable=false, updatable=false` so JPA excludes it from `INSERT`. Immediately after `persist`, the Java field remains `null`; after flushing and reloading from the DB, it holds a value.

**Version/provider note:** examples use Jakarta Persistence (Spring Boot 3.x) and PostgreSQL. Generated-column behavior, Hibernate annotations like `@Generated`, and refresh behavior vary by version; here we use the straightforward **flush + clear + reload** strategy.

### 6.2. Repository

```java
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

interface OrderRepository extends JpaRepository<OrderEntity, UUID> {
}
```

With an **assigned UUID** (no `@GeneratedValue`) and an entity not implementing `Persistable`, Spring Data JPA `save` may treat the entity as "not new" because ID is non-null and call `merge`. Then **the returned object from `save`** is the managed instance, while the passed-in argument may remain unmanaged/detached.

To demonstrate the first-level cache reliably in the next section, the test uses `TestEntityManager.persist(...)` on a new entity. When calling repository `save` in production code, never assume `saved == input`; understand your project's new-entity detection strategy (ID/version/`Persistable`).

## 7. Integration Testing with `@DataJpaTest`: Flush and Clear to Verify Mappings

### 7.1. Configuring the Test Slice Against a Real Database

`@DataJpaTest` loads the JPA slice and **rolls back every test** by default. Spring Boot commonly replaces datasources with embedded databases if present on the classpath; therefore, explicitly wire PostgreSQL Testcontainers when verifying PostgreSQL:

```java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.test.autoconfigure.orm.jpa.TestEntityManager;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderJpaPersistenceIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired TestEntityManager testEntityManager;
    @Autowired JdbcTemplate jdbc;

    @Test
    void flushAndClearRevealDatabaseGeneratedTimestamp() {
        UUID id = UUID.randomUUID();
        UUID requestId = UUID.randomUUID();

        OrderEntity order = new OrderEntity(
                id, requestId, "BOOK-1", 2, 3000L,
                OrderStatus.CREATED);

        testEntityManager.persist(order);

        // A. Inside persistence context: same managed instance returned.
        OrderEntity sameObject = testEntityManager.find(
                OrderEntity.class, id);
        assertThat(sameObject).isSameAs(order);

        // B. Flush synchronizes SQL to PostgreSQL inside test transaction.
        testEntityManager.flush();

        // C. Clear evicts managed objects from first-level cache.
        testEntityManager.clear();

        // D. Reload DB-generated values from schema/migration.
        OrderEntity reloaded = testEntityManager.find(
                OrderEntity.class, id);
        assertThat(reloaded).isNotSameAs(order);
        assertThat(reloaded.getId()).isEqualTo(id);
        assertThat(reloaded.getQuantity()).isEqualTo(2);
        assertThat(reloaded.getTotalMinor()).isEqualTo(3000L);
        assertThat(reloaded.getCreatedAt()).isNotNull();

        // E. Direct JDBC read: row really exists in current transaction,
        // does NOT prove commit.
        Long rows = jdbc.queryForObject("""
                SELECT COUNT(*) FROM orders
                WHERE id = ? AND request_id = ?
                  AND quantity = 2 AND total_minor = 3000
                """, Long.class, id, requestId);
        assertThat(rows).isEqualTo(1L);
    }

    @Test
    void databaseCheckConstraintIsEnforcedAtFlush() {
        OrderEntity invalid = new OrderEntity(
                UUID.randomUUID(), UUID.randomUUID(),
                "BOOK-2", 0, 0L, OrderStatus.CREATED);

        testEntityManager.persist(invalid);

        // With non-DEFERRABLE CHECK in illustrative migration,
        // PostgreSQL rejects INSERT when ORM emits SQL.
        assertThatThrownBy(testEntityManager::flush)
                .hasRootCauseInstanceOf(
                        org.postgresql.util.PSQLException.class);

        // Do not query further inside the failed transaction:
        // Spring test framework rolls back when method completes.
    }
}
```

**Run prerequisites:** `OrderEntity`/`OrderStatus`, matching Flyway migration, Spring Data JPA, and PostgreSQL JDBC driver. The test uses Spring Boot 3.1+ `@ServiceConnection`; if your project uses another connection mechanism, switch to `@DynamicPropertySource`. When verifying only SQL and mappings, `@DataJpaTest` is faster than booting an HTTP server.

### 7.2. Why Is Checking `createdAt` Useful?

- Immediately after instantiation, `createdAt` is `null` because the database generates it.
- `persist` + reading the managed instance does not populate database defaults.
- `flush` emits `INSERT` (omitting the defaulted column from SQL).
- `clear` removes the stale Java reference.
- `find` reloads the representation materialized by the persistence layer from the DB, including `created_at`.

This is a concrete demonstration **measuring the gap between RAM objects and actual DB rows**. It does not prove commit because `@DataJpaTest` rolls back by default.

### 7.3. Why Test Constraints in Separate Methods?

When `persist` + `flush` fails on invalid data, the transaction/connection becomes unusable for subsequent queries. Each test asserts the proper PostgreSQL root cause and exits so Spring rolls back cleanly.

Across different drivers/providers, exception chains differ; assert SQLSTATE or constraint names when proving **specifically** that `ck_orders_quantity_positive` fired. `PSQLException` alone does not distinguish which constraint failed if a table defines multiple rules.

### 7.4. `clear` Is Not Proof Against an L2 Cache

This example assumes second-level caching is disabled for `OrderEntity`. If L2 caching is enabled, `clear` drops only the first-level cache; the subsequent `find` may still hit L2. To guarantee PostgreSQL was queried:

- Query via `JdbcTemplate` or an independent SQL read path.
- Disable L2 caching on the entity/test when DB verification is the goal.
- Inspect SQL logs for diagnosis, without turning raw log text into brittle primary assertions.

**Evidence ladder:** `flush + clear + JPA find` beats `persist + find` on the same instance; `JDBC query` confirms DB SQL execution inside the test transaction; **commit + independent query** verifies durable/committed visibility.

## 8. Data Flushed but Uncommitted: How Do You Verify Real Commits?

### 8.1. Reading Within the Same Transaction Is Insufficient

Consider:

```text
JUnit @DataJpaTest transaction T1
  persist()
  flush()        -> INSERT inside T1
  clear()
  find()         -> sees row inside T1
  JdbcTemplate   -> same T1 sees row
  ROLLBACK       -> data vanishes
```

This verifies mappings, SQL constraints, dirty checking, and persistence context behavior. It cannot prove **a production HTTP request committed**.

### 8.2. Verifying via `@SpringBootTest(RANDOM_PORT)`

The integration test below uses a real HTTP client sending requests to the Spring Boot server. Assumed application setup:

- `POST /orders` accepts JSON `requestId`, `sku`, `quantity`.
- Service saves the entity and commits the PostgreSQL transaction before returning `201 Created`.
- Response returns `requestId`/`status` per contract.
- Schema matches `V1__create_orders.sql`; application computes `total_minor` from controlled business pricing.
- If related/outbox tables exist, extend cleanup accordingly.

```java
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderCommittedPersistenceIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @Test
    void createdOrderIsVisibleAfterHttpTransactionCommits() {
        UUID requestId = UUID.randomUUID();
        String sku = "SKU-IT-" + UUID.randomUUID();

        try {
            var response = http.postForEntity(
                    "/orders",
                    Map.of("requestId", requestId.toString(),
                           "sku", sku,
                           "quantity", 2),
                    Map.class);

            assertThat(response.getStatusCode())
                    .isEqualTo(HttpStatus.CREATED);
            assertThat(response.getBody()).isNotNull();
            assertThat(response.getBody().get("requestId"))
                    .isEqualTo(requestId.toString());
            assertThat(response.getBody().get("status"))
                    .isEqualTo("CREATED");

            // JUnit method does NOT run inside @Transactional.
            // JDBC reads from an independent transaction/connection after HTTP.
            Map<String, Object> stored = jdbc.queryForMap("""
                    SELECT id, quantity, total_minor, status, created_at
                    FROM orders
                    WHERE request_id = ? AND sku = ?
                    """, requestId, sku);

            assertThat(((Number) stored.get("quantity")).intValue())
                    .isEqualTo(2);
            assertThat(stored.get("status")).isEqualTo("CREATED");
            assertThat(stored.get("created_at")).isNotNull();

            // If contract prices SKU at 1500 minor units/unit,
            // also assert total_minor = 3000 from fixture oracle.
        } finally {
            jdbc.update(
                    "DELETE FROM orders WHERE request_id = ?",
                    requestId);
        }
    }
}
```

**Key differences:**

- `RANDOM_PORT` starts a real HTTP server. `TestRestTemplate` sends requests over HTTP rather than invoking the service directly.
- Server requests execute on server threads inside separate application transactions.
- The test method has no `@Transactional`; `JdbcTemplate` `SELECT` runs **after the response** on a connection/transaction independent of the server transaction.
- Under a **synchronous contract** ("201 only returns after commit"), observing the row proves committed visibility.
- If an endpoint returns `202 Accepted` or writes in a background worker, do not assert synchronously immediately; poll by business key with a deadline and note you verified **eventual completion**, not synchronous commit.

### 8.3. Why Not Put `@Transactional` on HTTP Tests?

With `RANDOM_PORT`, a transaction on the test thread **does not cover** the transaction used by the HTTP server thread. Annotating the JUnit method with `@Transactional` expecting server writes to roll back afterward is wrong.

Worse, if the test seeds fixtures inside an **uncommitted** test transaction, HTTP requests on server threads cannot see them under default isolation, triggering unexpected 404/409 errors or lock waits.

Instead:

1. Seed fixtures and **commit before calling HTTP**.
2. Use distinct business IDs (`requestId`/SKU) per invocation.
3. Call the real API; verify status/body per contract.
4. Inspect the database via an independent post-commit read path.
5. Clean up test-owned rows in foreign-key order.

### 8.4. Committing Explicitly Inside `@DataJpaTest` for Specialized Tests

Spring TestContext provides `TestTransaction` to complete a test-managed transaction and flag commit or rollback deliberately. When you need to verify commits inside a repository test, look into `TestTransaction.flagForCommit()` and `TestTransaction.end()`, then open a new transaction to read back.

This is an **advanced** tool requiring explicit cleanup so other tests are unaffected; never sprinkle `@Rollback(false)` carelessly across tests. For full business flows through a real API, `RANDOM_PORT` plus post-response SQL reads keep boundaries much clearer.

## 9. `save`, `saveAndFlush`, `persist`, and `merge` Are Not Synonymous

### 9.1. `save` Does Not Guarantee Flush or Commit

Spring Data JPA `save` delegates to `EntityManager.persist` or `merge` depending on new-entity detection. It runs within repository/service transaction boundaries without guaranteeing SQL ran at return time if an outer transaction stays open.

Inside a transactional service:

```java
OrderEntity saved = orderRepository.save(order);
// Cannot claim DB committed solely from having `saved`.
```

### 9.2. `saveAndFlush` Still Does Not Commit

```java
OrderEntity saved = orderRepository.saveAndFlush(order);
// ORM was asked to flush; the transaction can still roll back.
```

If `saveAndFlush` is called **inside a larger outer transaction**, all changes remain part of that transaction. If the repository method itself starts a transaction with no outer transaction, commit occurs when its proxy interceptor finishes—yet tests must never treat the name `saveAndFlush` as an independent commit command disconnected from real transaction boundaries.

### 9.3. `merge` and Object Identity

`EntityManager.merge(detached)` returns a **managed copy** of the state; the passed-in `detached` object does not itself become managed:

```java
OrderEntity detached = ...; // Already detached or from a request mapper.
OrderEntity managed = entityManager.merge(detached);

assertThat(entityManager.contains(managed)).isTrue();
// Do not assume entityManager.contains(detached) == true.
```

If a test asserts fields on `detached` after `save`/`merge`, it can miss generated fields or side effects applied to the managed copy. This matters especially when testing DTO ↔ entity mappings and optimistic locking.

## 10. Dirty Checking and Mapping Bugs Easily Masked by Cache

### 10.1. Mutating a Field When SQL Fails to Update It

Suppose a mapping has a bug:

```java
@Column(name = "quantity", updatable = false)
private int quantity;
```

Inside a transaction:

```java
OrderEntity order = entityManager.find(OrderEntity.class, id);
order.changeQuantity(5);

assertThat(order.getQuantity()).isEqualTo(5); // Passes in RAM.
```

Because `updatable=false` excludes the column from ORM-generated SQL `UPDATE` statements, checking `order.getQuantity()` passes even though the database still holds the old value.

Fix the test:

```java
entityManager.flush();
entityManager.clear();

OrderEntity reloaded = entityManager.find(OrderEntity.class, id);
assertThat(reloaded.getQuantity()).isEqualTo(5); // Properly FAILS.
```

If L2 caching is active, read directly via JDBC to avoid stale cache hits. This illustrates why `flush + clear` improves not just mechanics, but **assertion quality**.

### 10.2. ORM Field Pitfalls

- `@Column(name=...)` pointing to the wrong column name.
- Misplaced `insertable=false`/`updatable=false`.
- `@Enumerated(EnumType.ORDINAL)` persisting ordinals that break when constants reorder; `STRING` is easier to audit, though renaming still requires migrations.
- `@Convert` / attribute converters corrupting money units, timezones, or status codes.
- `@Version` optimistic locking omitted or unexercised in concurrent scenarios.
- `@ManyToOne` / `@OneToMany` associations with incorrect cascades or `orphanRemoval`.
- Database defaults/triggers diverging from managed objects.
- `@DynamicInsert`, custom SQL, or JPQL bulk updates desynchronizing the first-level cache from DB rows.

### 10.3. Bulk JPQL Updates and Stale Persistence Contexts

A particularly hazardous trap:

```java
OrderEntity managed = entityManager.find(OrderEntity.class, id);

entityManager.createQuery("""
        UPDATE OrderEntity o
        SET o.status = :newStatus
        WHERE o.id = :id
        """)
    .setParameter("newStatus", OrderStatus.REJECTED)
    .setParameter("id", id)
    .executeUpdate();

// Bulk JPQL update can bypass state of managed entities.
assertThat(managed.getStatus()).isEqualTo(OrderStatus.CREATED);
```

After bulk update, the database holds `REJECTED` while the managed entity still says `CREATED`. Depending on assertion direction, the cache causes both **false positives and false negatives**.

To observe real DB state:

```java
entityManager.clear();
OrderEntity fromDatabase =
        entityManager.find(OrderEntity.class, id);
assertThat(fromDatabase.getStatus())
        .isEqualTo(OrderStatus.REJECTED);
```

Spring Data JPA `@Modifying(clearAutomatically = true, flushAutomatically = true)` helps on intentional bulk update methods, though auto-clearing can discard unflushed pending edits unless transaction flow is controlled. Never add it mechanically to every repository method.

## 11. Lazy Loading and Transaction Boundaries

`clear` detaches entities. If a lazy association was not fetched, accessing it after detach throws `LazyInitializationException`:

```java
entityManager.clear();
OrderEntity detachedOrder = ...; // Entity no longer attached to session.
detachedOrder.getLines().size(); // May fail if collection wasn't loaded.
```

That is not a reason to turn every relationship into `FetchType.EAGER`. Define clear repository/service contracts instead:

- When lines are needed, use `JOIN FETCH`, `@EntityGraph`, or DTO/projection queries.
- In tests, load the intended graph and then `flush/clear` in the right order.
- For API tests, assert controller/service JSON responses and DB rows rather than accidentally leaning on an open JUnit session.
- Never let web `Open Session in View` mask N+1 or lazy loading beyond the transaction boundary the service should own.

A repository test with an open persistence context across the entire method accesses lazy relationships effortlessly, whereas production accessing detached entities across another boundary fails. That is why **real service/API boundary tests** are essential.

## 12. Dirty Checking, Constraints, and Transactions: Where to Test What?

| Risk | Suitable Test | Strong Enough Assertion |
| --- | --- | --- |
| Field mutated in Java but not written via SQL | `@DataJpaTest` + flush/clear/JDBC | DB holds updated value after flush |
| Wrong column name, enum converter, `created_at` DB default | JPA slice + PostgreSQL Testcontainers | Reload/DB read reflects accurate mapping |
| `CHECK`, `UNIQUE`, FK not enforced by DB | PostgreSQL test + flush/constraint test | DB rejects input with expected constraint |
| Service writes two tables but commits only one | `@SpringBootTest`/service transaction test | Failure/rollback test verifying both tables |
| HTTP 201 returns before order commits | Live HTTP `RANDOM_PORT` + independent query | Row visible after response per contract |
| Order + outbox in same transaction | Real DB integration test | Both rows coexist or both roll back |
| Outbox Kafka event consumed downstream | Dedicated broker/consumer integration test | Event and downstream state converge |
| N+1, excessive SQL | JPA query/perf test with SQL stats | Statement count/bounds per policy |
| Race updating version or stock | Concurrent integration test | No lost updates/oversell; `@Version` or locks work |
| Incompatible schema migration | Fresh/upgrade database test | Flyway/Liquibase applies cleanly |
| Test sees only uncommitted data | Commit test or HTTP integration test | Read from independent post-commit transaction |

Every test should state clearly **what it verifies**. You do not need an HTTP server for a simple `@Column` typo; equally, never substitute a rolling-back repository test for commit proof across an entire API workflow.

## 13. Spring TestContext, Transactions, and Testcontainers in CI

### 13.1. Illustrative Build Dependencies

With Spring Boot 3.x and Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")
    implementation("org.flywaydb:flyway-core")
    // Depending on Flyway version, PostgreSQL module may be separate:
    implementation("org.flywaydb:flyway-database-postgresql")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-testcontainers")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

These are **illustrative dependencies**; HTTP tests also require Spring MVC/web starters and endpoints. Align versions via a compatible Spring Boot BOM/dependency management. Never assume schemas are migrated merely because the container started.

### 13.2. Configuring Migrations as the Source of Truth

Example integration profile:

```yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
  flyway:
    enabled: true
    locations: classpath:db/migration
```

`ddl-auto=validate` lets Hibernate verify basic entity/schema alignment without generating migrations or checking every constraint/index. Avoid `create`/`update` masking broken migrations when testing real application persistence.

### 13.3. Container Lifecycle and Spring Context Cache

Testcontainers `static @Container` fields are typically scoped to a class by the JUnit extension. Spring TestContext caches application contexts across test classes. If the earlier class finishes and stops its container, the cached context retains a `DataSource` pointing at a dead port, causing later classes to fail with `Connection refused`.

You can use `@DirtiesContext(AFTER_CLASS)` as in the examples to evict the context at class end, or adopt a suite-wide shared container strategy with explicit ownership and cleanup. Either way, manage dependency readiness, migrations, and data isolation.

### 13.4. Never Share Fixtures Ambiguously

- Generate unique `requestId`/`sku` per test method.
- Never `TRUNCATE` whole tables if a database is shared across workers.
- For live HTTP server tests, clean up by business key inside `finally` or `@AfterEach`, respecting foreign keys and outbox tables.
- `@DataJpaTest` auto-rollback is helpful, yet never confuse it with a commit test.
- Under parallel execution, never share mutable static entities/IDs or fixed DB rows.
- When a transaction aborts on a constraint error, let the test framework roll back rather than reusing the broken connection.

### 13.5. Logs and Diagnostics

Enable SQL logging/statement statistics in tests when investigating whether `find` emitted `SELECT`, how many `UPDATE`s flush sent, or whether Hibernate triggered N+1. Because SQL logs often contain query parameters or sensitive values, ensure credentials, tokens, and PII never leak into CI artifacts.

Never treat "saw INSERT in the logs" as proof of commit. **Transactions can still roll back after logging INSERT.**

## 14. Common Mistakes and How to Spot Them

| Mistake | Why Dangerous | How to Fix |
| --- | --- | --- |
| `persist` then `find` then assert fields | Identity map returns same RAM object | Flush, clear, reload/SQL assertions |
| `clear` before `flush` drops pending edits | Detached entities lose unsynchronized changes | Use `flush → clear` order before reloading |
| Treating `flush` as `commit` | SQL not durable or visible to other transactions | Commit and read from independent connection/tx |
| Assuming `saveAndFlush` always persists durably | Outer transaction can still roll back | Inspect actual transaction boundary |
| `@DataJpaTest` rollback logged as "committed successfully" | Test may only read uncommitted data | Report exact evidence level or add commit test |
| Same-tx `JdbcTemplate` read treated as external | Connection usually shares test transaction | Read post-commit via independent transaction |
| Using `repository.findById` as independent DB probe | L1 cache / auto-flush interference | Clear / use JDBC and account for L2 cache |
| Assuming `clear` wipes all caches | Only clears first-level context | Account for or disable L2 cache in tests |
| Asserting passed-in object after `merge` | `merge` returns a different managed copy | Assert returned copy and DB state |
| Testing constraints without flushing | DB error never triggers | Explicit flush or commit in separate test |
| Querying after constraint violation | Transaction/connection may be aborted | Separate methods, roll back cleanly |
| Using JUnit `@Transactional` to roll back `RANDOM_PORT` HTTP | Server threads commit independently | Explicit cleanup / isolated DB |
| Accessing lazy relations post-`clear` outside session | Triggers `LazyInitializationException` | Fetch graph/DTO at right boundary |
| Bulk update then reading stale managed entity | Context holds stale state | Clear/reload or use JDBC |
| Ignoring deferrable constraints | Errors surface only at commit | Test real transaction commit where relevant |
| Assuming row creation = Kafka published | Outbox/relay/consumer is a separate boundary | Dedicated broker/consumer tests |
| Running H2 when production uses PostgreSQL | Dialects/constraints/generators differ | PostgreSQL Testcontainers for critical SQL/mappings |

## 15. Hands-On Exercise: Enrollments and Database-Generated Columns

**Context:** `POST /enrollments` persists course enrollments to PostgreSQL and prevents duplicate `(learner_id, course_id)` pairs. Table `enrollments`:

```sql
CREATE TABLE enrollments (
    id          UUID PRIMARY KEY,
    learner_id  UUID NOT NULL,
    course_id   UUID NOT NULL,
    state       VARCHAR(30) NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uk_enrollment_learner_course
        UNIQUE (learner_id, course_id)
);
```

The JPA entity maps `created_at` with `insertable=false, updatable=false`. The API returns `201` with `enrollmentId`; an `EnrollmentCreated` outbox event is recorded in the same transaction when required.

### 15.1. Requirements

1. Write a `@DataJpaTest` with PostgreSQL Testcontainers ensuring embedded DB replacement is disabled.
2. Create an enrollment with an app-assigned UUID, `persist` it, and assert the identity map returns the exact same instance.
3. `flush`, `clear`, and reload; assert `createdAt` holds the database-generated timestamp.
4. Create an independent test attempting a duplicate `(learnerId, courseId)` insert and assert the database rejects it **at the corresponding flush or commit**.
5. Add a live HTTP `@SpringBootTest(RANDOM_PORT)` test: POST succeeds, and post-response independent JDBC/transaction read confirms the row; clean up by business key.
6. For duplicate enrollments, verify **no** second enrollment or outbox row is written; do not only assert HTTP `409`.
7. Explain why `flush+clear` inside `@DataJpaTest` still does not prove the API server committed.

### 15.2. JPA Solution Sketch

```java
@Test
void reloadEnrollmentAfterFlushAndClear() {
    EnrollmentEntity enrollment = new EnrollmentEntity(
            UUID.randomUUID(), UUID.randomUUID(),
            UUID.randomUUID(), EnrollmentState.ENROLLED);

    entityManager.persist(enrollment);

    assertThat(entityManager.find(
            EnrollmentEntity.class, enrollment.getId()))
            .isSameAs(enrollment);

    entityManager.flush();
    entityManager.clear();

    EnrollmentEntity fromDatabase =
            entityManager.find(
                    EnrollmentEntity.class, enrollment.getId());

    assertThat(fromDatabase).isNotSameAs(enrollment);
    assertThat(fromDatabase.getState())
            .isEqualTo(EnrollmentState.ENROLLED);
    assertThat(fromDatabase.getCreatedAt()).isNotNull();
}
```

This is a **method sketch**: `EnrollmentEntity`/`EnrollmentState` and an injected `EntityManager` must exist in the project. The test requires the migration and mappings described above and rolls back by default under `@DataJpaTest`. If L2 caching is enabled, verify directly with JDBC.

### 15.3. Analysis Table

| Test / Observation | What It Proves | What Remains Unproven |
| --- | --- | --- |
| `persist + find` | Managed identity state works | SQL insert, constraints, commit |
| `flush` succeeds | SQL synchronized cleanly | Commit and cross-transaction visibility |
| `flush + clear + reload` | Mapping/reload works beyond L1 cache | L2 cache/commit; visibility to other transactions |
| JDBC query in same test transaction | Row exists in DB within that transaction | Durability past rollback |
| HTTP 201 + post-response SQL query in non-transactional test | Committed persistence per synchronous contract | Consumer/Kafka processing |
| HTTP 409 + no new row/outbox | Error contract + zero DB side effects | External provider calls if unchecked |
| Kafka event received by consumer | Part of messaging integration | Downstream convergence unless asserted |

### Self-Assessment Questions

1. **Does `find` returning the same object after `persist` prove an SQL `SELECT` ran?** Not necessarily; the identity map can return the entity directly from the persistence context.
2. **Does a successful `flush` mean the transaction committed?** No.
3. **Why call `clear` after `flush`?** To avoid reading back the stale managed instance when testing mappings/reloads from the persistence layer.
4. **Does `clear` evict the L2 cache?** No; it clears only the first-level context.
5. **Why can `JdbcTemplate` inside `@DataJpaTest` see uncommitted rows?** Because it typically participates in the same test transaction.
6. **Does `saveAndFlush` commit if a service holds an outer transaction?** No.
7. **Why must unique constraint violations be asserted at flush/commit?** Because DB checks run only when SQL is sent, or at commit for deferred constraints.
8. **Why doesn't `@Transactional` on JUnit roll back server HTTP requests?** Because server requests execute on separate threads/transactions.
9. **When are Kafka tests needed beyond JPA tests?** When proving relay, publishing, or consumption, not merely DB outbox writes.
10. **How do you avoid false positives on DB-generated columns?** Flush, clear, reload/SQL query, and assert the database-generated values.

## 16. Checklist Before Finishing Persistence Integration Tests

- [ ] I know whether each test verifies a **managed entity**, flushed SQL, or committed data.
- [ ] I never treat `persist/save` as proof of `INSERT` or `find` as an independent `SELECT`.
- [ ] I know the entity identity strategy and whether `save` calls `persist` or `merge`.
- [ ] When checking mappings/constraints, I explicitly `flush` and check SQL errors at the right boundary.
- [ ] When reloading, I follow `flush → clear → find` and never accidentally `clear` before `flush`.
- [ ] I understand `clear` neither clears the second-level cache nor rolls back transactions.
- [ ] I verify DB-generated values like `created_at` via real reloads/queries, not just RAM objects.
- [ ] I use PostgreSQL Testcontainers and real migrations when proving PostgreSQL/JPA mappings.
- [ ] I do not substitute H2 or ad-hoc schemas for production migrations without stating limits.
- [ ] I know `@DataJpaTest` rolls back by default and same-transaction `JdbcTemplate` reads see uncommitted rows.
- [ ] When testing commit, I read from an independent post-commit transaction or a properly bounded HTTP integration test.
- [ ] I do not rely on JUnit `@Transactional` to roll back server-committed rows over `RANDOM_PORT`.
- [ ] Tests use distinct fixture IDs, owner-scoped cleanup, and account for FKs/outbox/background workers.
- [ ] Constraint tests are isolated and never reuse a transaction after a failed flush.
- [ ] I verify dirty checking, bulk updates, lazy loading, and optimistic locking where business risks apply.
- [ ] I never infer from an order/outbox row in the DB that a Kafka consumer processed it.
- [ ] Spring context cache and Testcontainers lifecycles do not leave cached datasources pointing at stopped containers.
- [ ] CI reports clearly state evidence scope: in-memory, flushed, committed, or downstream completed.
- [ ] No secrets, access tokens, PII, or sensitive SQL bind parameters leak into logs.

## Takeaway

In JPA/Hibernate, **the persistence context retains managed entities and dirty state**, so a `persist → find` test may inspect nothing more than **EntityManager memory**. `flush()` synchronizes SQL to the database without **committing**; `clear()` detaches managed entities to escape first-level cache illusions without **rolling back or clearing L2 caches**. Therefore, `flush → clear → reload` is crucial for verifying mappings and DB-generated values, yet still does not prove visibility to other transactions after commit. Combine `@DataJpaTest`, PostgreSQL Testcontainers, real migrations, and real database assertions; when verifying post-commit state behind an API, use independent transactions or live HTTP integration tests with clear fixtures and cleanup. That prevents false positives and keeps persistence testing rock-solid in CI.
