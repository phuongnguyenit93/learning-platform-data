# Cleaning Up the Database After a Scenario

The `InventoryReservations.reserve()` test passes, yet `reserveWhenInsufficientStock()` then fails saying the SKU already exists. The team adds `@AfterEach` with `DELETE FROM inventory_stock` to wipe it clean; when CI runs two tests concurrently, cleanup deletes another test's fixtures. In another case, the producer test returns while an `@ApplicationModuleListener` is still writing `picking_task`, causing rows **to reappear after cleanup**.

**Cleaning up the database after a scenario** is not as simple as running one `DELETE`. You must identify: **which rows the scenario owns, which transactions committed, which tasks still touch the data, what foreign-key deletion order applies, and how to prove cleanup never deletes another scenario's rows.**

This is an advanced lesson in the **Database testing** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. It focuses closely on verifying architectural boundaries with `ApplicationModules`, module dependency rules, `@ApplicationModuleTest`, event/database/integration testing, and CI quality gates. Examples zero in directly on **teardown after a real scenario** rather than repeating introductory material on repositories or fixture creation.

> **Principle:** Only clean up data **owned by the scenario**, **after every participating transaction and consumer has finished**, in a **safe dependency order**. Whenever you cannot guarantee those first two conditions, isolate the database/schema and discard the whole test environment rather than deleting shared rows while workers are still active.

## 1. When Has a Scenario Truly Ended?

In a flow where Inventory emits `StockReserved`, a JUnit method returning **does not mean** all side effects have finished:

```mermaid
sequenceDiagram
    participant T as JUnit scenario
    participant I as Inventory service
    participant DB as PostgreSQL
    participant F as Fulfillment listener
    T->>I: reserve(command)
    I->>DB: UPDATE stock + INSERT reservation
    I->>DB: COMMIT
    I-->>T: ReservationReceipt
    Note over T,F: Consumer may still be running
    F->>DB: INSERT picking_task
    F->>DB: COMMIT
    T->>DB: DELETE picking_task (matching reservationId)
    T->>DB: DELETE reservation then stock (matching SKU)
    Note over T,DB: Clean up only once zero related writers remain
```

Distinguish four milestones:

| Milestone | What is known | What is **not** guaranteed yet |
| --- | --- | --- |
| Test finishes calling service | Call returned or threw | Under an enclosing test transaction, producer may not have committed |
| Producer transaction ends | Producer data committed/rolled back | Async listeners may not have finished |
| Consumer confirms completion | Consumer side effects committed per verification mechanism | Retries, schedulers, or downstream workflows may still run |
| Teardown may begin | Zero scenario writers remain; cleanup targets identified | Not every `DELETE` succeeds automatically unless constraint dependencies are respected |

In a simple test calling a repository inside a test-managed transaction that rolls back, with zero consumer/external side effects, completion is straightforward. For event/integration tests, you must **await completion conditions** or use an **exclusive disposable database** when workers cannot be drained deterministically.

### 1.1. A Very Concrete Race

```text
Test A:
  t0: producer commits reservation R-A
  t1: @AfterEach deletes reservation R-A
  t2: async listener receives StockReserved(R-A)
  t3: listener runs INSERT picking_task(R-A)

Test B:
  t4: observes picking_task(R-A) from scenario A
```

Having `@AfterEach` execute does not prove the database is clean at `t4`. If `picking_task` carries an FK to reservation, the listener may fail instead of re-inserting the row; that is still a **test lifecycle/synchronization bug**, not good cleanup.

### 1.2. Completion Criteria

Trustworthy teardown should demonstrate:

1. The scenario carries a **correlation ID** or business key identifying its own rows.
2. Transactions under verification have **finished**, not merely `flush()`ed.
3. No consumer, scheduler, or retry can continue writing to targeted rows—**or** rows live in an isolated environment about to be destroyed.
4. Child/parent rows delete in FK order, honoring domain ownership and retention rules.
5. After teardown, scenario rows are gone; other scenarios' rows remain **untouched**.

## 2. Choose Cleanup Mechanisms by State Source, Not Annotations

Base decisions on **where data commits**, not on a vague sense that a test “has a transaction.”

| State / operation | Suitable cleanup | Frequently misunderstood boundary |
| --- | --- | --- |
| Repository inserts in **test-managed transaction** that rolls back | Default Spring Test rollback | Applies strictly to operations joining that exact transaction |
| `@Transactional(REQUIRED)` service called **with no outer test tx** | Clean up committed rows by scenario, or dedicated DB/schema | Service already committed when the transactional proxy returned |
| `@Transactional(REQUIRES_NEW)` commits audit rows | Delete audit rows by ID in another tx, or discard dedicated DB | Outer rollback **does not** undo audit commits |
| `@Sql` seed using `ISOLATED` | Dedicated cleanup because seed committed | Test `@Rollback` does not remove it |
| `RANDOM_PORT` HTTP test | Clean up rows committed by server threads | JUnit-thread transaction does not wrap server threads |
| `@ApplicationModuleListener` or `@Async` listener | Await completion; clean consumer rows and publication state per policy | Test method ending is not consumer completion |
| Migrations/DDL creating tables, indexes | Fresh DB/schema/container, environment-level reset | Test rollback does not revert schema versions |
| External brokers/caches/APIs | Isolated namespaces/sandboxes with dedicated cleanup | SQL `DELETE` never undoes out-of-DB side effects |

One suite can combine **rollback for small repository tests**, **ID-scoped cleanup for integration tests**, and **dropping databases/schemas** for migrations or workflows with complex async retries.

### 2.1. Scenario Ownership Map

Example:

```text
ScenarioId (in test infrastructure)
  |
  +-- Inventory [owner: inventory]
  |      inventory_stock(sku = IT-<id>)
  |      stock_reservation(request_id = R, reservation_id = X)
  |
  +-- Fulfillment [owner: fulfillment]
  |      picking_task(reservation_id = X)
  |
  +-- Event infrastructure
         publication(s) tied to StockReserved(X), if persistence is enabled
```

**Production Inventory code must never delete Fulfillment tables itself.** Yet an **integration test harness** orchestrating the end-to-end workflow may tear down participating modules' rows when it owns that exclusive test database and introduces no production dependency. When modules use separate datasources/services, cross-module cleanup requires per-owner test adapters or tearing down the ephemeral environment—one `JdbcTemplate` cannot reach everywhere.

## 3. Strategy A: Test-Managed Transaction Rollback

When a test verifies only repositories or synchronous state inside **the same transaction**, rollback avoids error-prone SQL cleanup:

```java
package com.example.shop.inventory;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.transaction.annotation.Transactional;

@ApplicationModuleTest
@Transactional
class InventoryPersistenceTests {

    @Autowired StockJpaRepository stocks;

    @Test
    void storesRowWithinRollbackOnlyTest() {
        var row = stocks.save(new StockRow(
            "IT-ROLLBACK-" + java.util.UUID.randomUUID(), 5
        ));

        assertThat(stocks.findById(row.getSku())).isPresent();
        // Spring Test rolls back changes joining this transaction.
    }
}
```

This assumes `StockRow` and `StockJpaRepository` sit in Inventory's internal persistence package with matching constructors/getters. In JPA, `findById` inside the same persistence context can return an uncommitted managed object, so this test **does not prove** production commits work; it suits persistence logic inside the test transaction.

### 3.1. What Rollback Does **Not** Clean Up

- Committed `REQUIRES_NEW` work.
- Separate threads or listeners opening their own transactions.
- Committed `@SqlConfig(transactionMode = ISOLATED)` seeds.
- Messages/events delivered to external systems or cache updates.
- Writes through another datasource/transaction manager outside the test transaction.
- PostgreSQL sequence increments via `nextval()`; sequences never roll back like table rows.

When testing `AFTER_COMMIT` events, wrapping the method in default-rollback `@Transactional` stops the listener from firing. **Never force every integration test into rollback just for cleanup.**

### 3.2. `TestTransaction` and Committed Data

```java
// Use only inside tests with an active test-managed transaction.
TestTransaction.flagForCommit();
TestTransaction.end();  // Commits the test transaction here.

// From this point on, clean up committed data explicitly.
```

Once committed via `TestTransaction.end()`, end-of-test rollback cannot remove those rows. The same holds for `@Commit` or `@Rollback(false)` whenever the test transaction finishes with a commit.

### 3.3. Signs You Should Switch from Rollback to Explicit Isolation/Cleanup

Whenever a test verifies post-commit listeners, server-thread HTTP requests, version conflicts across two transactions, the Event Publication Registry, or `REQUIRES_NEW` behavior, **deliberately adopt** committed-data cleanup or dedicated databases/schemas. Never combine `@Transactional` and sleeps trying to make a non-committing test look like production.

## 4. Strategy B: Deleting by Scenario Key and FK Order

For committed integration databases, sound cleanup must be **properly scoped** and **repeatable**. Assume an illustrative schema:

```sql
CREATE TABLE inventory_stock (
    sku VARCHAR(80) PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE stock_reservation (
    reservation_id UUID PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE,
    sku VARCHAR(80) NOT NULL
        REFERENCES inventory_stock(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);

CREATE TABLE picking_task (
    task_id UUID PRIMARY KEY,
    reservation_id UUID NOT NULL UNIQUE
        REFERENCES stock_reservation(reservation_id),
    sku VARCHAR(80) NOT NULL
);
```

This schema is **illustrative**. Real projects must run production Flyway/Liquibase migrations. The foreign key from Fulfillment to Inventory represents database coupling requiring an explicit architectural decision; here it illustrates deletion ordering.

### 4.1. Proper Deletion Sequence

Given a scenario with `sku = "IT-" + UUID` and **no other scenario sharing that SKU**, cleanup runs in order:

```sql
-- 1. Fulfillment's child.
DELETE FROM picking_task
WHERE reservation_id IN (
    SELECT reservation_id
    FROM stock_reservation
    WHERE sku = :scenarioSku
);

-- 2. Inventory's child.
DELETE FROM stock_reservation
WHERE sku = :scenarioSku;

-- 3. Inventory parent.
DELETE FROM inventory_stock
WHERE sku = :scenarioSku;
```

**Never** run:

```sql
TRUNCATE picking_task, stock_reservation, inventory_stock CASCADE;
```

on a shared database running tests in parallel. `CASCADE` wipes rows/relationships outside scenario scope, masking bugs and destabilizing other tests.

### 4.2. Cleanup Code in Its Own Transaction

Place this in the integration harness's **test source set**, never in Ordering's production code:

```java
package com.example.shop.testsupport;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

public final class ScenarioDbCleanup {

    private final JdbcTemplate jdbc;
    private final TransactionTemplate transaction;

    public ScenarioDbCleanup(
        JdbcTemplate jdbc,
        PlatformTransactionManager transactionManager
    ) {
        this.jdbc = jdbc;
        this.transaction = new TransactionTemplate(transactionManager);
    }

    public void cleanInventoryScenario(String sku) {
        if (sku == null || !sku.startsWith("IT-")) {
            throw new IllegalArgumentException(
                "Refusing to clean up non-test SKU"
            );
        }
        transaction.executeWithoutResult(status -> {
            jdbc.update("""
                DELETE FROM picking_task
                 WHERE reservation_id IN (
                     SELECT reservation_id
                       FROM stock_reservation
                      WHERE sku = ?
                 )
                """, sku);

            jdbc.update(
                "DELETE FROM stock_reservation WHERE sku = ?", sku
            );
            jdbc.update(
                "DELETE FROM inventory_stock WHERE sku = ?", sku
            );
        });
    }
}
```

This assumes `JdbcTemplate` and `TransactionTemplate` share **the same datasource/transaction manager** and migrations created all tables. Checking the `IT-` prefix is an **extra safeguard**, **not a substitute** for exclusive test DB permissions, verifying JDBC URLs/schemas, and preventing cross-scenario SKU collisions. For multi-tenant models, include the tenant ID in **every** query involved.

Wrapping all three `DELETE`s in one transaction ensures cleanup either commits atomically or rolls back on SQL errors. If cleanup fails, let the test/job **fail**—never swallow exceptions pretending the environment is clean.

### 4.3. Cleanup Should Be Idempotent

Assuming no worker is still writing rows, calling `cleanInventoryScenario(sku)` a second time must:

- Not throw because rows are already absent.
- Not delete rows belonging to any other SKU.
- Not trigger new domain events or side effects.
- Not alter schemas or reference data.

**Idempotent cleanup** does not mean early cleanup is safe. If a listener still holds an event for that SKU, rows can reappear **after** both delete passes.

### 4.4. Never Clean Up via Business Services That Emit Side Effects

A noisy anti-pattern:

```java
// Risk: calling service to "cancel" may publish new events.
inventory.cancelReservation(reservationId);
```

When testing cancellation behavior, calling the service belongs in **When**. For teardown, however, business services can trigger listeners, audits, emails, or transactional outbox rows. On an **owned test database**, infrastructure cleanup or environment resets create fewer side effects while removing only scenario rows.

## 5. `@AfterEach` and `@Sql`: Right Hook Does Not Always Mean Right Transaction

Spring Test and JUnit offer multiple teardown hooks. Align your hook choice with transaction mode and **data-scope control**.

### 5.1. `@AfterEach` Scoped by Per-Test Dynamic IDs

When each test generates its own `sku`/`requestId`, `@AfterEach` cleanly invokes Section 4's helper:

```java
@ApplicationModuleTest
class InventoryCommittedScenarioTests {

    @Autowired JdbcTemplate jdbc;
    @Autowired PlatformTransactionManager txManager;

    private String scenarioSku;

    @Test
    void reservesStock() {
        scenarioSku = "IT-" + UUID.randomUUID();
        jdbc.update(
            "INSERT INTO inventory_stock(sku, available) VALUES (?, 5)",
            scenarioSku
        );
        // Call Inventory API via Spring bean without wrapping test transaction.
        // Assert DB outcomes after service commits.
    }

    @AfterEach
    void tearDown() {
        if (scenarioSku != null) {
            new ScenarioDbCleanup(jdbc, txManager)
                .cleanInventoryScenario(scenarioSku);
        }
    }
}
```

Add matching JUnit/Spring imports along with `ScenarioDbCleanup` from Section 4. **Critical assumption:** this test database contains `picking_task` as well as Inventory tables; if bootstrapping only Inventory and migrations exclude Fulfillment tables, adapt the helper so it touches only tables present in the scenario. Never make a standalone Inventory test depend on Fulfillment services just to share one cleanup helper.

JUnit invokes `@AfterEach` even when tests throw ordinary exceptions, yet cleanup itself can fail from lost connections, deadlocks, or lingering async writers. **Never swallow cleanup exceptions**: a suite with a dirty environment cannot be trusted to pass.

### 5.2. `@Sql(AFTER_TEST_METHOD)` for Fixed Fixtures

With a **class-dedicated database/schema** and fixed-key fixtures:

```java
@Sql(
    scripts = "/fixtures/inventory/cleanup.sql",
    executionPhase = Sql.ExecutionPhase.AFTER_TEST_METHOD,
    config = @SqlConfig(
        transactionMode = SqlConfig.TransactionMode.ISOLATED
    )
)
```

Example `cleanup.sql` for a class **exclusively** using `IT-CASE-001`:

```sql
DELETE FROM picking_task
WHERE reservation_id IN (
    SELECT reservation_id FROM stock_reservation
    WHERE sku = 'IT-CASE-001'
);

DELETE FROM stock_reservation WHERE sku = 'IT-CASE-001';
DELETE FROM inventory_stock WHERE sku = 'IT-CASE-001';
```

`ISOLATED` runs the script in its own transaction and commits per Spring Test/transaction manager configuration. Thus it cleans **committed data** from the scenario, unlike cleanup joining a rolling-back test-managed transaction.

Still:

- A static `@Sql` file **cannot know** random IDs generated dynamically in a test.
- If two tests share a SKU or a script deletes whole tables, `AFTER_TEST_METHOD` can wipe another running test's rows.
- When a test has `@Transactional`, script participation depends on `@SqlConfig`/manager; default cleanup can roll back with the test and **fail** to remove side effects committed elsewhere.
- If async listeners are still running, post-method scripts still fire too early.

**Recommendation:** Use `@Sql` for fixtures/resets on exclusive databases or genuinely static per-test records. For parallel-capable scenarios with dynamic IDs, correlation-key cleanup via JDBC/test helpers keeps scope explicit.

### 5.3. Spring Test Transaction Callbacks

| Hook | Position relative to test-managed transaction | When to use |
| --- | --- | --- |
| `@BeforeEach` | Normally inside test tx when `@Transactional` active | Seed data meant to roll back with the test |
| `@AfterEach` | Normally still inside test tx when `@Transactional` active | In-transaction cleanup/assertions |
| `@BeforeTransaction` | Before test transaction starts | Seed **committed** baseline for rollback tests |
| `@AfterTransaction` | After test transaction ends | Assert rollback/commit postconditions in a fresh scope |
| `@Sql` `AFTER_TEST_METHOD` | After test method phase; transaction mode sets scope | Controlled teardown scripts |

Never confuse **after method ends** with **after transaction commits**. If a test uses `@Transactional` with default rollback, application `AFTER_COMMIT` callbacks will not run as they do during production commits.

### 5.4. Can You Clean Up Using `TRUNCATE`?

Yes, **only when** you provisioned a dedicated database/schema and every listed table belongs to that resettable environment. For example, performance/migration tests on a disposable DB can truncate to restore baselines quickly. On shared databases, `TRUNCATE ... CASCADE` or unfiltered `DELETE`s risk wiping other tests' rows.

For identity/sequence columns, `TRUNCATE ... RESTART IDENTITY` also alters sequence state; use it only when sequence resets are test-owned. Never assume `id=1` after resets in suites running multiple independent scenarios.

## 6. Async Listeners and Event Publication Registry: Wait Until Done Before Cleaning

Suppose Inventory calls:

```java
events.publishEvent(new StockReserved(
    reservationId, sku, quantity
));
```

and Fulfillment listens:

```java
@ApplicationModuleListener
void on(StockReserved event) {
    // Write picking_task inside the event-handling transaction.
}
```

`@ApplicationModuleListener` in Spring Modulith setups supports transactional listeners and asynchronous execution. Therefore, when `InventoryReservations.reserve(...)` returns, **you cannot assume** the consumer already persisted `picking_task`.

### 6.1. Awaiting a Committed DB Condition

A full integration test can use Awaitility (when included in test scope):

```java
await()
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() -> {
        Integer rows = jdbc.queryForObject("""
            SELECT count(*) FROM picking_task
             WHERE reservation_id = ?
            """, Integer.class, receipt.reservationId());
        assertThat(rows).isEqualTo(1);
    });
```

Key requirements:

1. Query using a fresh connection/transaction outside any long-lived test transaction so consumer commits are visible.
2. Filter by the **exact `reservationId`**, never counting all picking tasks.
3. Enforce a finite timeout: if the consumer fails or wasn't bootstrapped, the test **must fail**.
4. Never use `Thread.sleep(1000)` as a proxy for completion timing.
5. Wait for **all** related post-processing before cleanup, not just the first step in a multi-step workflow.

### 6.2. One Row Appearing Does Not Guarantee All Retries Are Done

With the Event Publication Registry enabled, publications awaiting retry/resubmission can persist even after a side effect appears. For example:

```text
Listener runs INSERT picking_task and commits
Process fails before marking publication complete
→ publication remains eligible for resubmission
→ listener is invoked again after test cleanup ran
```

When consumers are idempotent (e.g., `picking_task.reservation_id UNIQUE`), a replay while the row still exists creates no duplicate. **Yet if cleanup deletes the row before retries finish, replay recreates the row.** Adopt one of these policies:

- **Drain/quiescence:** Coordinate listeners, retry schedulers, and the registry to confirm zero pending publications remain for the scenario before deleting rows.
- **Resource isolation:** Run the workflow in an isolated database/broker namespace and destroy the resource after the test instead of relying on row deletes alone.
- **Test-specific coordination:** Per-event/per-consumer completion probes with timeouts rather than waiting on a single `INSERT`.

Never hardcode registry table/column names—they vary by Spring Modulith persistence module and version; inspect via configured infrastructure/APIs. A probe reporting only “listener started” is **insufficient**: confirm consumer transactions committed/rolled back and no retries remain.

### 6.3. When a Consumer Fails to Finish Before Timeout

**Never blindly wipe shared tables right after a timeout.** A slow worker could still `INSERT` after deletion, leaving orphan rows or breaking the next test.

Safer procedure:

1. Fail the test explicitly while preserving correlation IDs and error logs.
2. Stop/drain the consumer via supported harness hooks if controllable.
3. Clean up by ID only once sure zero writers remain.
4. Whenever unsure, **discard the scenario's dedicated database/container/sandbox** rather than returning a tainted environment to other tests.

“Waiting until done” must match the real scope: if a producer emits multiple events or a listener spawns secondary tasks, one picking task existing does not prove the workflow is quiescent. Each test must define its **completion contract**.

### 6.4. Non-DB Side Effects Cannot Roll Back via SQL

If Fulfillment calls an email provider or queue, deleting `picking_task` does not erase sent emails. Integration tests should use provider sandboxes, resettable fake transports, or isolated test queues/brokers. Treat **data cleanup and external side-effect cleanup** as separate tasks.

## 7. Strategy C: Dropping the Entire Schema/Database/Container Instead of Individual Rows

In the following situations, **destroying the environment** is safer and simpler than per-row cleanup:

- Tests running old → new schema migrations modifying DDL, indexes, or schema history.
- Event tests involving multiple consumers, retries, registries, and async jobs hard to prove quiescent.
- Tests touching hundreds of tables/FKs needing a full state reset.
- Transaction/concurrency or fault-injection tests where workers might outlive the test method.
- CI running multiple shards/forks needing separate databases so one job's `TRUNCATE` never wipes another's fixtures.

### 7.1. Isolation Scopes and Costs

| Strategy | State ownership | Where it shines | Limitations |
| --- | --- | --- | --- |
| **Key-scoped cleanup** | Rows carrying correlation/tenant/test key | Fast, no fresh DB needed; parallel-safe with strict namespaces | Does not reset DDL, sequences, or untracked retries |
| **Dedicated schema** | Tables/indexes/history in assigned schema | Isolates fresh schemas, migrations, and most fixtures | JDBC `search_path`, JPA schemas, Flyway, and hardcoded SQL must align |
| **Dedicated database** | Full DB state, history, constraints | Easy to discard on failure; fits integration tests | Provision/teardown and privilege management |
| **Dedicated container** | Engine/DB test process | Strongest isolation, near-production | Startup/RAM cost; align context cache/lifecycles |

One PostgreSQL container shared across test classes provides **zero** per-class isolation if all classes connect to the same database and schema.

### 7.2. Testcontainers and Spring Context Lifecycles

Simple example:

```java
@SpringBootTest
@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class FullWorkflowIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    // One complete scenario; container is scoped to this class.
}
```

This requires Spring Boot Testcontainers, JUnit Jupiter/Testcontainers, PostgreSQL driver, and a container runtime. `@DirtiesContext` evicts Spring's cached context per lifecycle; **it does not delete PostgreSQL rows**. Discarding state here depends on **the dedicated container stopping and being removed** without unintended reuse/shared DB settings.

A common pitfall is a cached context keeping a datasource pointing to **a stopped container** that another class reuses. With per-class containers, manage context cache scopes cleanly; with suite-wide singletons, keep the container alive throughout and partition schemas/namespaces for parallel tests.

### 7.3. Flyway/Liquibase Are Not Per-Test Cleanup

To test upgrading from an old schema, build an **ephemeral schema/database at the old version**, seed data, and migrate forward; test rollback never downgrades schema versions. Restrict `Flyway.clean()` strictly to dedicated test environments because it drops objects across configured schemas. Never run `clean()` or `DROP SCHEMA ... CASCADE` on shared databases “to save time.”

With schema-per-job, teardown drops **only the job's assigned schema identifier** after all connections and workers stop. Verify JDBC URL, database name, schema, and privileges before destructive commands.

### 7.4. Why `@DirtiesContext` or Singleton Resets Are Insufficient

A fresh `ApplicationContext` does not delete committed rows in an external database. Overusing `@DirtiesContext` slows builds down reloading Spring contexts while still leaking data. **Reset state on the right resource**: databases via DB/schema/container lifecycles, caches via context lifecycles, and brokers via namespace/consumer lifecycles.

## 8. Java/JUnit Integration Example: Commit → Observe → Teardown

Let's verify the flow **Inventory holds stock → emits `StockReserved` post-commit → Fulfillment creates picking task**, then delete scenario rows. To isolate async listener risk from other tests cleanly, this example uses **a dedicated PostgreSQL container for a single-scenario test class**.

### 8.1. Contracts and Preconditions

Assume Inventory's public API:

```java
// Types reside in com.example.shop.inventory.reservations
public record ReserveStock(
    String sku,
    int quantity,
    UUID requestId
) {}

public record ReservationReceipt(UUID reservationId) {}

public interface InventoryReservations {
    ReservationReceipt reserve(ReserveStock command);
}
```

The example assumes a `@Transactional` Spring `reserve` service: decrementing stock + saving `stock_reservation` in one transaction and publishing `StockReserved` carrying `reservationId`. Fulfillment has an `@ApplicationModuleListener` inserting one `picking_task` (with `reservation_id UNIQUE`). The PostgreSQL schema comes from real migrations, not Hibernate `create-drop`.

Keep these two test kinds distinct:

| Kind | Bootstrap | Goal |
| --- | --- | --- |
| `@ApplicationModuleTest` in Inventory | Owning module per bootstrap mode | Verify reservations, event contracts, and Inventory DB without assuming Fulfillment loaded |
| Full `@SpringBootTest` integration | Inventory **and** Fulfillment plus event infrastructure | Verify real listener completion, consumer transactions, and cross-module teardown |

In the second case, `@SpringBootTest` is intentional: **Fulfillment must be bootstrapped**. Using `@ApplicationModuleTest(STANDALONE)` in Inventory and polling Fulfillment's table will always time out because the listener isn't running.

### 8.2. A Scenario with Explicit Cleanup

```java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import com.example.shop.inventory.reservations.InventoryReservations;
import com.example.shop.inventory.reservations.ReserveStock;
import com.example.shop.testsupport.ScenarioDbCleanup;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.transaction.PlatformTransactionManager;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class StockReservationCleanupIT {

    // Class contains a single scenario and an unshared container.
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired InventoryReservations inventory;
    @Autowired JdbcTemplate jdbc;
    @Autowired PlatformTransactionManager transactionManager;

    private String sku;
    private UUID reservationId;
    private boolean consumerCompleted;

    @Test
    void cleansOnlyAfterFulfillmentHasPersistedItsTask() {
        // GIVEN: committed fixture belonging exclusively to this scenario.
        sku = "IT-" + UUID.randomUUID();
        UUID requestId = UUID.randomUUID();
        jdbc.update(
            "INSERT INTO inventory_stock(sku, available) VALUES (?, 5)",
            sku
        );

        // WHEN: producer transaction commits through Spring proxy.
        var receipt = inventory.reserve(
            new ReserveStock(sku, 2, requestId)
        );
        reservationId = receipt.reservationId();

        Integer producerRows = jdbc.queryForObject("""
            SELECT count(*) FROM stock_reservation
             WHERE reservation_id = ?
            """, Integer.class, reservationId);
        assertThat(producerRows).isEqualTo(1);

        // THEN: await consumer commit via an independent query.
        await()
            .atMost(Duration.ofSeconds(10))
            .untilAsserted(() -> {
                Integer tasks = jdbc.queryForObject("""
                    SELECT count(*) FROM picking_task
                     WHERE reservation_id = ?
                    """, Integer.class, reservationId);
                assertThat(tasks).isEqualTo(1);
            });

        // Assumes a steady consumer with zero pending retries.
        consumerCompleted = true;
    }

    @AfterEach
    void tearDownAfterScenario() {
        if (sku == null) {
            return;
        }

        if (!consumerCompleted) {
            // Test failed or consumer did not finish.
            // DO NOT delete rows while an async writer may still run.
            // The class-dedicated container will be discarded after the class.
            return;
        }

        new ScenarioDbCleanup(jdbc, transactionManager)
            .cleanInventoryScenario(sku);

        // Assert teardown rather than merely hoping DELETE worked.
        Integer stockRows = jdbc.queryForObject("""
            SELECT count(*) FROM inventory_stock WHERE sku = ?
            """, Integer.class, sku);
        Integer reservationRows = jdbc.queryForObject("""
            SELECT count(*) FROM stock_reservation WHERE sku = ?
            """, Integer.class, sku);
        Integer taskRows = jdbc.queryForObject("""
            SELECT count(*) FROM picking_task
             WHERE reservation_id = ?
            """, Integer.class, reservationId);

        assertThat(stockRows).isZero();
        assertThat(reservationRows).isZero();
        assertThat(taskRows).isZero();
    }
}
```

### 8.3. Why Is This Not a Universal Cleanup Template for Every Suite?

This example relies on **explicit assumptions**:

1. **One scenario per test class with a dedicated container**. If the test fails before `consumerCompleted = true`, data stays inside the disposable container rather than risking a shared DB for the next test.
2. `@ServiceConnection` requires compatible Spring Boot/Testcontainers integration. The PostgreSQL image is illustrative; match your production engine.
3. `@DirtiesContext` keeps this class's context from being reused after its container stops; it **does not** clean the database.
4. New data uses unique `sku`/`reservationId` values, and `jdbc` uses the container's configured datasource.
5. Fulfillment's consumer is active in the full context, writes to the same PostgreSQL datasource, and migrations ran.
6. No `@Transactional` sits on the test class or method; the producer commits itself.
7. `consumerCompleted` here proves only that **the task appeared in the DB**. If the Event Publication Registry has pending retries or multiple consumers exist, **never treat this flag as proof of quiescence**; in those cases, discard the container without manual row cleanup or build a harness that drains and verifies every publication.

Because of point 7, this example explains **teardown under a narrow completion contract** in a disposable DB. **Never copy this `@AfterEach` verbatim onto a shared database** without controlling retries; seeing one row appear does not prevent another listener from writing after cleanup.

### 8.4. What If You Do Not Spin Up a Container Per Class?

When an entire suite shares one PostgreSQL server to save startup time, allocate:

- **Dedicated schemas/databases per suite/job**, or
- **Per-test-case namespaces** paired with cleanup that genuinely verifies workers finished.

Never run whole-table `DELETE FROM picking_task`, never hardcode `IT-001` across workers, and never rely on JUnit `@ResourceLock` to coordinate across **JVM forks or CI jobs**. It applies strictly inside a single execution engine.

## 9. Verifying Teardown with Assumption-Breaking Cases

Do not only test “after deleting, zero rows remain.” Also test **deletion scope**, **repeatability**, and **failure behavior**.

### 9.1. Cleaning A Must Never Delete B

A standalone test using `ScenarioDbCleanup` creates **two independent scenarios inside the same test method**:

```java
@Test
void cleanupIsScopedAndIdempotent() {
    String skuA = "IT-" + UUID.randomUUID();
    String skuB = "IT-" + UUID.randomUUID();
    var cleanup = new ScenarioDbCleanup(jdbc, transactionManager);

    jdbc.update(
        "INSERT INTO inventory_stock(sku, available) VALUES (?, 2)",
        skuA
    );
    jdbc.update(
        "INSERT INTO inventory_stock(sku, available) VALUES (?, 4)",
        skuB
    );

    try {
        cleanup.cleanInventoryScenario(skuA);
        cleanup.cleanInventoryScenario(skuA); // Second call must be safe.

        Integer remainingA = jdbc.queryForObject(
            "SELECT count(*) FROM inventory_stock WHERE sku = ?",
            Integer.class, skuA
        );
        Integer remainingB = jdbc.queryForObject(
            "SELECT available FROM inventory_stock WHERE sku = ?",
            Integer.class, skuB
        );

        assertThat(remainingA).isZero();
        assertThat(remainingB).isEqualTo(4);
    } finally {
        cleanup.cleanInventoryScenario(skuB);
    }
}
```

Place this in a test class with `JdbcTemplate jdbc`, `PlatformTransactionManager transactionManager`, and full migrations for tables touched by the helper. Since it emits no events, it isolates **cleanup scoping** from async concerns.

This test is crucial when CI runs in parallel: an unfiltered `DELETE FROM inventory_stock` immediately breaks the assertion on `skuB`. Still, it **does not** prove freedom from async listener/transaction races; test async infrastructure separately.

### 9.2. Guarding Cleanup When `When` Throws an Exception

Negative scenarios must clean up fixtures too:

```java
@Test
void cleanupRunsEvenWhenScenarioThrows() {
    String sku = "IT-" + UUID.randomUUID();
    var cleanup = new ScenarioDbCleanup(jdbc, transactionManager);

    assertThatThrownBy(() -> {
        try {
            jdbc.update(
                "INSERT INTO inventory_stock(sku, available) VALUES (?, 5)",
                sku
            );
            throw new IllegalStateException("Simulated scenario failure");
        } finally {
            cleanup.cleanInventoryScenario(sku);
        }
    }).isInstanceOf(IllegalStateException.class);

    Integer rows = jdbc.queryForObject(
        "SELECT count(*) FROM inventory_stock WHERE sku = ?",
        Integer.class, sku
    );
    assertThat(rows).isZero();
}
```

This illustrates **`try/finally` always running cleanup** barring fatal JVM crashes. In real JUnit tests, `@AfterEach` works similarly; just keep out-of-tx side effects and async states from Section 6 in mind.

### 9.3. When Cleanup Fails, Should Subsequent Tests Keep Using the Same DB?

Never assume **yes**. For instance, cleanup hits an FK error due to an unaccounted-for child table. Swallowing the exception leaves a dirty DB that poisons subsequent tests.

Policy:

- Log scenario ID, schema, table/constraint, and exception (never secrets).
- Fail the test/job rather than “quick-fixing” with `TRUNCATE CASCADE` on a shared DB.
- On dedicated DBs, discard the whole DB/container once workers stop.
- On shared DBs, quarantine the affected shard/group and fix cleanup queries or fixture ownership before rerunning.

### 9.4. Cleanup Does Not Mean Production Logic Worked

If a test asserts only that tables are empty afterward, it passes even if `InventoryReservations.reserve()` wrote the wrong reservation. **Proper order:** assert the use case first, await consumers per contract, run cleanup next, and then assert scenario rows vanished. Never run cleanup before inspecting business state.

### 9.5. Independent Tests Do Not Rely on Another Test to Clean Up

Never split into:

```text
Test A: create reservation
Test B: assert reservation
Test C: delete reservation
```

That is **one workflow** broken into three order-dependent methods. To test create–assert–cleanup, keep those steps in **one scenario**, or give each test its own fixture and lifecycle teardown. Never use `@TestMethodOrder` to prop up leaky state.

## 10. CI Quality Gates and Module Boundaries After Cleanup

Proper database cleanup is **evidence of isolation**, not a substitute for business and architectural testing. In Spring Modulith, distinct defects need distinct gates.

### 10.1. Verifying Allowed Dependencies

Example where Inventory exposes its API and events:

```java
// inventory/reservations/package-info.java
@org.springframework.modulith.NamedInterface("reservations")
package com.example.shop.inventory.reservations;
```

```java
// inventory/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.inventory.events;
```

```java
// ordering/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::reservations"
)
package com.example.shop.ordering;
```

```java
// fulfillment/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::events"
)
package com.example.shop.fulfillment;
```

Verification:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void dependenciesStayWithinPublishedInterfaces() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks rules such as acyclicity and honoring declared APIs/named interfaces. However, it **does not** detect a `JdbcTemplate` in production code running SQL against another module's table.

**Boundary distinction:** Test helper `ScenarioDbCleanup` may delete rows across multiple modules inside **test infrastructure** when it owns that workflow/integration database. Conversely, production Ordering must never expose `clearInventoryTestData()` or import Fulfillment's internal repository. Never bring test cleanup helpers into runtime dependencies to bypass module boundaries.

### 10.2. CI Must Verify Both Functional Behavior and Isolation

```text
Pull request
  |
  +-- Architecture gate
  |     ApplicationModules.verify()
  |     → Block internal imports, cycles, disallowed dependencies
  |
  +-- Module DB gate
  |     @ApplicationModuleTest, rollback/transaction behavior
  |     → Fixtures and repositories of the owning module
  |
  +-- Full integration gate (PostgreSQL)
  |     Service commit + event consumer + teardown
  |     → Consumer rows committed before cleanup runs
  |
  +-- Isolation gate
  |     A and B coexist; cleaning A leaves B untouched
  |     → Zero accidental key/schema deletions
  |
  +-- Parallel/repeatability gate
  |     Re-run tests, randomize order, split across classes/shards
  |     → Zero reliance on leftover state
  |
  +-- All required gates pass
```

When CI spawns Maven/Gradle forks or shards, JUnit's `@ResourceLock` **does not** lock other JVMs/processes. If jobs share a PostgreSQL instance, allocate dedicated databases/schemas per `runId/shardId` or another properly scoped isolation mechanism. Putting `@Execution(SAME_THREAD)` on one test class also never prevents another class from wiping the same table.

### 10.3. Minimum Log Evidence When Teardown Fails

| Record | Why needed |
| --- | --- |
| Test class / scenario ID | Tie failure to exact flow |
| JDBC database/schema (no credentials) | Confirm no wrong-DB connection |
| SKU / request ID / reservation ID | Identify rows owned by the scenario |
| Consumer completion / retry state | Spot active background writers |
| Deletion order and affected row counts per table | Catch missing child/FK cleanup steps |
| Transaction manager / exception | Distinguish rollback vs. cleanup commit errors |
| Container/schema teardown timestamp | Confirm tainted DBs are never reused |

Never log sensitive production data or connection secrets. If cleanup times out, retain correlation-ID logs for investigation; **never** auto-retry a whole-table wipe just to turn CI green.

### 10.4. Three Bugs Creating “False-Green” Quality Gates

1. **Undiscovered tests:** `StockReservationCleanupIT` uses the `IT` suffix; configure Surefire/Failsafe or Gradle test tasks so it **actually runs**.
2. **Skipping when containers are unavailable:** For gates requiring PostgreSQL, missing Docker/container runtimes must fail loudly rather than silently falling back to H2 as equivalent for locking/DDL.
3. **Swallowed cleanup errors:** `try { cleanup(); } catch (Exception ignored) {}` passes the gate while leaving a dirty environment. Fail loudly and discard untrusted environments.

## 11. Hands-On Exercise and Acceptance Checklist

### 11.1. Booking–SeatAllocation–Payment Scenario

A modular monolith has:

- `seatallocation` owning `seat_hold(hold_id, show_id, seat_code, status)`.
- `booking` owning `booking(booking_id, hold_id, status)`, calling `SeatHolds.hold(...)`.
- `payment` owning `payment_request(payment_id, booking_id, status)`, listening to `BookingPlaced` via `@ApplicationModuleListener`.
- Event Publication Registry enabled with persistence; consumers can retry.

Current test:

```java
@Test
void bookingCreatesPaymentRequest() {
    booking.placeOrder("SHOW-1", "A-01");
    Thread.sleep(1000);
    assertThat(paymentRequestCount()).isEqualTo(1);
}

@AfterEach
void cleanup() {
    jdbc.execute("DELETE FROM seat_hold");
}
```

**Problems:** Hardcoded keys, `sleep` never proves consumer completion, deleting only `seat_hold` ignores `booking`/`payment_request` and the registry, and it can wipe another test's data.

### 11.2. Practice Tasks

1. Generate per-test `scenarioId`, `showId`, `seatCode`, and `bookingId`.
2. Allocate a dedicated database/schema or partition fixtures per scenario for parallel runs.
3. Call the real `Booking` API and let the producer transaction commit; omit wrapping test rollback when verifying `AFTER_COMMIT` events.
4. Use Awaitility to await `payment_request` matching `bookingId` with a timeout.
5. Verify **the consumer finished and zero retryable publications remain** per active infrastructure before deleting rows; otherwise discard the disposable environment.
6. Derive deletion order from actual FKs—e.g., `payment_request → booking → seat_hold → seat`, deleting children before parents. **Never** guess FK order from source-module ordering.
7. Scope cleanup with `WHERE booking_id = ?`, `WHERE hold_id = ?`, or `WHERE show_id = ?` per owner; never run whole-table `DELETE` on shared DBs.
8. Run cleanup twice to verify it neither throws nor touches unrelated data.
9. Seed scenario B alongside A, clean up A, and assert B remains intact.
10. Simulate a consumer timeout: the test must fail and **never reuse a database with live writers**.
11. Run `ApplicationModules.verify()` proving `booking` does not inject `seatallocation.internal.SeatHoldRepository` and `payment` imports only the published event API.
12. Wire these cases into CI so they execute under randomized ordering and multiple workers.

### 11.3. Acceptance Matrix

| Case | Input | Expected result |
| --- | --- | --- |
| C1 — Rollback scope | Insert inside pure test transaction | Zero rows remain after rollback |
| C2 — Service commit | Committed producer data | Teardown deletes only scenario rows |
| C3 — `REQUIRES_NEW` | Independently committed audit/side effect | Outer rollback does not mask leak; scoped cleanup removes it |
| C4 — Async consumer | Post-commit event creates payment/picking task | Awaits completion before deleting |
| C5 — Async timeout | Listener fails to finish | Fails loudly; preserves/discards dedicated DB instead of wiping shared DB blindly |
| C6 — Idempotent cleanup | Clean same scenario twice | Zero rows; second pass affects nothing else |
| C7 — Scope isolation | Scenarios A and B share DB | Cleaning A leaves B intact |
| C8 — FK order | Committed parent and multiple children | Deletes children before parent in one transaction |
| C9 — Registry retry | Incomplete publication remains | Never tears down shared state while replay is possible |
| C10 — CI + architecture | Multiple tests/forks and dependency rules | Zero state leaks, `verify()` passes |

### 11.4. Pre-Approval Teardown Checklist

- [ ] Know the exact **scenario key** separating this test's rows from all others.
- [ ] Know which transaction owns inserted rows: test `@Transactional` or independent service commit?
- [ ] Never expect test rollback to erase `REQUIRES_NEW`, HTTP threads, listeners, or `@Sql(ISOLATED)`.
- [ ] Assert business outcomes **before** cleanup deletes postconditions.
- [ ] Wait for producer commits and all required consumers to finish.
- [ ] With registries/retries, enforce a quiescence policy or use disposable DBs/containers.
- [ ] Never substitute “sleep long enough” for a bounded completion condition.
- [ ] Never treat a single immediate `0` query as proof no async writer remains alive.
- [ ] Every `DELETE` filters by key/tenant/scenario **or** runs on an exclusive DB/schema.
- [ ] Verify actual FK ordering and all child/association tables.
- [ ] Cleanup never emits unintended business events, emails, or audits.
- [ ] Clean up committed data in an appropriate transaction, failing tests/jobs if cleanup errors.
- [ ] Cleanup is idempotent and never touches rows belonging to scenario B.
- [ ] On failures/timeouts, never reuse a database still holding live scenario workers.
- [ ] External non-DB resources (brokers, caches, sandboxes) have dedicated cleanup strategies.
- [ ] Schema/database/container lifecycles align with Spring context caching.
- [ ] Never use `@DirtiesContext` as a substitute for database cleanup.
- [ ] Never run Flyway `clean()` or `DROP SCHEMA CASCADE` outside exclusively provisioned environments.
- [ ] `@ApplicationModuleTest` matches module scope; full integration tests bootstrap required listeners.
- [ ] `ApplicationModules.verify()` runs to guard Java boundaries and named interfaces.
- [ ] Cross-module cleanup helpers live strictly in **test infrastructure**, never as runtime dependencies.
- [ ] CI runs success, failure, parallel/repeat, and cleanup-scope verification cases.

**Conclusion:** Cleaning up the database after a scenario is a **contract over data ownership and completion timing**, not a bare `DELETE` in `@AfterEach`. Rollback fits changes inside one test transaction; correlation-key cleanup fits committed rows **once workers have stopped**; disposable schemas, databases, or containers fit migrations, listeners, and hard-to-drain retries. Combining those guarantees with `@ApplicationModuleTest`, PostgreSQL integration tests, and `ApplicationModules.verify()` builds a quality gate that catches business regressions without introducing cross-test state leaks.
