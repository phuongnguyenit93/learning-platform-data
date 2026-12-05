# Transaction Rollback Between Tests

An Inventory test runs successfully, decrementing stock from `5` to `3`, and then the next test sees stock at `3` even though the fixture expects `5`. Another team solves this by adding `@Transactional` to every test class and sees the suite go green. Yet in production, an event expected to run **after commit** fails to fire as anticipated, or a `REQUIRES_NEW` transaction leaves rows behind after the test rolls back. Both situations stem from failing to distinguish **the test's transaction** from **transactions managed by the application**.

**Transaction rollback between tests** is a technique for keeping data state deterministic during testing, not a universal isolation mechanism. In the **Database testing** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**, we choose when to use transactions to clean up data, when real commits are required, and how to verify that Spring Modulith modules still protect their data, interactions, and events properly. The hands-on guidance combines `@ApplicationModuleTest`, `ApplicationModules.verify()`, database/integration tests, and CI quality gates to catch invalid dependencies and regressions.

> **Key takeaway:** `@Rollback` controls Spring Test's **test-managed transaction**. It does not “turn back time” for every transaction, thread, database, message broker, or side effect created by the application.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the lifecycle of a **test-managed transaction** in Spring Test and the default rollback behavior of `@Transactional` tests.
2. Distinguish `@Rollback`, `@Commit`, `TestTransaction`, `@BeforeTransaction`, and `@AfterTransaction`.
3. Design fixtures so each `@ApplicationModuleTest` starts with deterministic input and does not leak data to the next test.
4. Recognize why `REQUIRES_NEW`, asynchronous tasks, separate threads, and `AFTER_COMMIT` listeners can fall outside test rollback.
5. Choose between tests that **roll back for data cleanup** and tests that **truly commit to verify transaction behavior**.
6. Combine transaction rollback with schema migrations, PostgreSQL/Testcontainers, concurrency testing, and event testing.
7. Run `ApplicationModules.verify()` alongside data tests to block internal access and invalid dependencies.

## 2. Two Different Goals Behind “Rollback”

The word “rollback” shows up in two distinct questions:

| Question | Goal | Appropriate testing approach |
| --- | --- | --- |
| **After the test runs, is the database clean?** | Isolation: later tests are unaffected by earlier ones | Test-managed transaction rolling back by default; or explicit cleanup/separate schemas |
| **When a real use case fails, does data roll back properly?** | Correctness: the application leaves no half-written state | Call real beans/services with production transaction boundaries, intentionally trigger a failure, then read DB after the transaction ends |

A test annotated with `@Transactional` at the test level can **undermine production transaction testing** if it accidentally wraps service calls in one large transaction and rolls everything back at the end. To prove whether a post-commit listener executes, for instance, the transaction under test must **genuinely commit**.

### 2.1. Why Does Rollback Help Isolation?

Suppose a test creates an order, updates stock, and inserts a reservation record. If all changes execute inside **the same uncommitted database transaction**, rolling back at the end restores transactional data to its pre-test state, provided the resources participate in that transaction.

As a result:

- Tests do not need to manually delete rows inserted inside the transaction.
- The same fixture can be retried without primary-key collisions from previous tests.
- Tests depend less on execution order.

However, rollback does not undo **everything**: PostgreSQL sequences can still advance despite a rollback; an already-sent email, published message, external cache update, or committed `REQUIRES_NEW` transaction will not be automatically reversed.

### 2.2. Test Boundaries and Module Boundaries Are Not the Same

`@ApplicationModuleTest` selects the application module scope in the Spring context. `@Transactional` on a test selects the transaction Spring Test manages around the test method. These two mechanisms are **independent**.

```text
@ApplicationModuleTest   → Which modules/beans start up?
@Transactional (test)    → Does the test method have a test-managed transaction?
@Rollback / @Commit      → How does the test transaction conclude?
@Transactional (service) → Which transaction does the app method join/create?
```

There is no rule saying “using `@ApplicationModuleTest` makes every test roll back automatically.” If a test relies on automatic rollback, inspect the actual transaction configuration and place `@Transactional` at the appropriate test level.

## 3. Test-Managed Transaction Lifecycle in Spring Test

When a test class or method is annotated with `@Transactional` and Spring Test finds a suitable `PlatformTransactionManager`, `TransactionalTestExecutionListener` can open a **test-managed transaction** before running the test. For ordinary transactional tests, after the test completes, Spring Test **rolls back by default** unless configured to commit.

```mermaid
sequenceDiagram
    participant J as JUnit / Spring Test
    participant DB as Database
    participant S as Spring Service
    J->>DB: Start test-managed transaction
    J->>DB: Seed fixture inside transaction (if any)
    J->>S: Invoke use case
    S->>DB: Write data via same transaction (REQUIRED)
    DB-->>J: Uncommitted state, readable inside transaction
    J->>DB: Default rollback when test ends
    Note over DB: Changes in the transaction are undone
```

This is the **normal case when the service uses `Propagation.REQUIRED` and the same transaction manager**. If the service opens `REQUIRES_NEW`, runs on another thread, or touches a non-transactional resource, the diagram no longer captures all side effects.

### 3.1. Minimal Example

```java
package com.example.shop.inventory;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.transaction.annotation.Transactional;

@ApplicationModuleTest
@Transactional
class InventoryRollbackTests {

    @Test
    void changesAreRolledBackAfterTheTest() {
        // Call the service and assert data inside the transaction.
        // Spring Test rolls back this transaction by default when the test ends.
    }
}
```

**Remember:** A method containing only comments is not a behavioral test. This is an annotation skeleton; real fixtures, actions, and assertions are required. Placing `@Transactional` on a test **does not prove** the service establishes transactions properly in production.

### 3.2. Are `@BeforeEach` and `@AfterEach` Inside the Transaction?

With JUnit Jupiter and properly configured Spring Test transaction management, per-test callbacks such as `@BeforeEach` and `@AfterEach` typically run **inside the test-managed transaction**. Therefore, SQL seeded in `@BeforeEach` is rolled back along with the test's operations.

Conversely, `@BeforeAll` and `@AfterAll` **do not** run inside each test's test-managed transaction. Do not seed in `@BeforeAll` expecting per-method default rollback to clean up that data.

When operations must execute **outside** the test transaction, Spring Test provides `@BeforeTransaction` and `@AfterTransaction`, illustrated in later sections.

## 4. `@Rollback`, `@Commit`, and Defaults

These annotations control **how a test-managed transaction concludes**:

```java
@ApplicationModuleTest
@Transactional
class InventoryTests {

    @Test
    void defaultRollback() {
        // Rolls back by default.
    }

    @Test
    @Rollback
    void explicitRollback() {
        // Equivalent to @Rollback(true).
    }

    @Test
    @Commit
    void commitAfterTest() {
        // Test transaction is instructed to commit after test.
    }

    @Test
    @Rollback(false)
    void alsoCommitAfterTest() {
        // Also configures no rollback at the end of the test.
    }
}
```

Omitted imports: `org.springframework.test.annotation.Rollback`, `org.springframework.test.annotation.Commit`, `org.springframework.transaction.annotation.Transactional`, `org.junit.jupiter.api.Test`, `org.springframework.modulith.test.ApplicationModuleTest`.

**Warning:** `@Commit` or `@Rollback(false)` leaves committed database changes behind. Tests must provide their own cleanup/isolation to remain repeatable. Never add `@Commit` merely to “fix” a post-commit test while leaving dirty data that breaks subsequent tests.

### 4.1. What If There Is No Test Transaction?

If a test is **not** executed inside a test-managed transaction, `@Rollback` alone does not magically create a transaction; it cannot roll back transactions already committed independently by a service.

Example:

```java
@ApplicationModuleTest
class InventoryCommitBehaviorTests {

    @Test
    void serviceCanCommitNormally() {
        // Test has no @Transactional at the test level.
        // A @Transactional(REQUIRED) service typically opens its own transaction
        // when called through the Spring proxy.
    }
}
```

This snippet verifies nothing until it invokes a service and queries the DB; its purpose is clarifying configuration. When testing **post-commit** state, this is usually a better starting point than a test wrapped in an enclosing transaction.

## 5. The Inventory Scenario: Who Owns the Data to Roll Back?

Suppose a modular monolith has:

```text
com/example/shop/
├── ShopApplication.java
├── inventory/
│   ├── reservations/
│   │   ├── package-info.java
│   │   ├── InventoryReservations.java
│   │   ├── ReserveStock.java
│   │   └── ReservationReceipt.java
│   └── internal/
│       ├── StockReservationService.java
│       └── persistence/
│           ├── StockEntity.java
│           └── StockRepository.java
└── ordering/
    ├── package-info.java
    └── internal/PlaceOrderService.java
```

`inventory` owns the invariant **never reserve more than available stock**; `ordering` may only invoke the published `InventoryReservations` API and must never update Inventory tables itself. Inventory's transaction tests should verify changes **belonging to that module**, while integration tests verify Ordering coordinating with Inventory.

### 5.1. Sample Schema Used in Tests

Illustrative PostgreSQL migration:

```sql
CREATE TABLE inventory_stock (
    sku VARCHAR(80) PRIMARY KEY,
    available INTEGER NOT NULL,
    CONSTRAINT ck_inventory_nonnegative CHECK (available >= 0)
);

CREATE TABLE inventory_reservation (
    reservation_id UUID PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE,
    sku VARCHAR(80) NOT NULL
        REFERENCES inventory_stock(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
```

To keep the example focused, this is a **minimal schema**; a real application may need expiration timestamps, release/refund states, and a ledger, along with appropriate idempotency, constraint, and race-condition strategies. DDL must come from the project's actual migrations/schema—**do not** expect `@ApplicationModuleTest` to generate tables automatically.

### 5.2. Public API

```java
// inventory/reservations/package-info.java
@org.springframework.modulith.NamedInterface("reservations")
package com.example.shop.inventory.reservations;
```

```java
// inventory/reservations/ReserveStock.java
package com.example.shop.inventory.reservations;

import java.util.UUID;

public record ReserveStock(
    String sku,
    int quantity,
    UUID requestId
) {
    public ReserveStock {
        if (sku == null || sku.isBlank() ||
            quantity <= 0 || requestId == null) {
            throw new IllegalArgumentException("Invalid reservation request");
        }
    }
}
```

```java
// inventory/reservations/ReservationReceipt.java
package com.example.shop.inventory.reservations;

import java.util.UUID;

public record ReservationReceipt(UUID reservationId) {}
```

```java
// inventory/reservations/InventoryReservations.java
package com.example.shop.inventory.reservations;

public interface InventoryReservations {
    ReservationReceipt reserve(ReserveStock command);
}
```

This code defines the **contract under test**, without an implementation yet. Assume that when a reservation succeeds, Inventory writes a reservation row and decrements stock within **the same transaction**. If an error occurs between those two steps, no partial state may remain.

### 5.3. Why Test the Exact Transaction Boundary?

Intended implementation:

```text
InventoryReservations.reserve(command)
    │
    ├── check requestId/idempotency
    ├── decrement stock safely
    ├── insert inventory_reservation
    └── commit transaction
```

If the database fails to insert the reservation after decrementing stock, the transaction must roll back both steps. A test with `@Transactional` at the test level can mask the service's commit/rollback boundary; therefore, keep **dedicated tests outside any test-managed transaction** to prove the operation actually rolls back on failure.

## 6. Practicing Default Rollback with `@ApplicationModuleTest`

Goal of the following test: prepare a **committed** record with stock `5`, execute a command deducting `2` inside the test transaction, then verify **after rollback** that stock remains `5` and no new reservation exists.

### 6.1. `@BeforeTransaction` and `@AfterTransaction`

```java
package com.example.shop.inventory;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.inventory.reservations.InventoryReservations;
import com.example.shop.inventory.reservations.ReserveStock;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.transaction.AfterTransaction;
import org.springframework.test.context.transaction.BeforeTransaction;
import org.springframework.transaction.annotation.Transactional;

@ApplicationModuleTest
@Transactional
class InventoryRollbackModuleTests {

    private static final String SKU = "SKU-ROLLBACK-CASE";
    private static final UUID REQUEST_ID = UUID.fromString(
        "00000000-0000-0000-0000-000000000321"
    );

    @Autowired InventoryReservations reservations;
    @Autowired JdbcTemplate jdbc;

    @BeforeTransaction
    void seedCommittedBaseline() {
        jdbc.update("DELETE FROM inventory_reservation WHERE sku = ?", SKU);
        jdbc.update("DELETE FROM inventory_stock WHERE sku = ?", SKU);
        jdbc.update(
            "INSERT INTO inventory_stock(sku, available) VALUES (?, ?)",
            SKU, 5
        );
    }

    @Test
    void reservationChangesAreVisibleInsideTransaction() {
        reservations.reserve(new ReserveStock(SKU, 2, REQUEST_ID));

        assertThat(available()).isEqualTo(3);
        assertThat(countReservations()).isEqualTo(1);
    }

    @AfterTransaction
    void verifyRollbackAndCleanup() {
        try {
            assertThat(available()).isEqualTo(5);
            assertThat(countReservations()).isZero();
        } finally {
            jdbc.update(
                "DELETE FROM inventory_reservation WHERE sku = ?", SKU
            );
            jdbc.update("DELETE FROM inventory_stock WHERE sku = ?", SKU);
        }
    }

    private int available() {
        return jdbc.queryForObject(
            "SELECT available FROM inventory_stock WHERE sku = ?",
            Integer.class, SKU
        );
    }

    private int countReservations() {
        return jdbc.queryForObject(
            "SELECT count(*) FROM inventory_reservation WHERE sku = ?",
            Integer.class, SKU
        );
    }
}
```

**Conditions for this example to hold:**

- `StockReservationService` is Spring-managed, uses a transaction manager for the same datasource, and uses `Propagation.REQUIRED` or equivalent; changes join the test transaction.
- Migrations created both tables and constraints beforehand.
- No other test touches `SKU-ROLLBACK-CASE` on the same database/schema concurrently.
- `seedCommittedBaseline()` runs **outside** the test transaction; JDBC statements typically auto-commit when no enclosing transaction is active.
- `verifyRollbackAndCleanup()` runs **after** Spring Test rolls back; it reads data via a fresh connection/transaction per datasource configuration.

Inside `@Test`, observing `3` only shows **changes visible inside the uncommitted transaction**. `@AfterTransaction` seeing stock back at `5` verifies isolation via rollback. If the service opens `REQUIRES_NEW` or writes on another thread, this assumption no longer holds.

### 6.2. Why Not Seed in `@BeforeEach` for This Example?

If `@BeforeEach` seeded stock `5` **inside the test transaction**, rollback would delete the seeded row too. `@AfterTransaction` could not then expect to find stock `5`. Using `@BeforeTransaction` establishes a **committed baseline** to observe the effect of rollback.

Depending on the goal, seeding in `@BeforeEach` is completely reasonable for tests that do not inspect post-rollback state: the test creates fixtures, runs the use case, and both fixtures and results roll back together at the end. Just avoid mixing the two objectives when writing assertions.

### 6.3. `@AfterTransaction` Can Assert, Not Only Clean Up

Most tests assert only inside `@Test`; for transaction behavior, post-transaction checks are sometimes the strongest evidence. `@AfterTransaction` lets you read state **after the test rolls back or commits**. If a class has multiple test methods covering different scenarios, avoid writing a single unconditional `@AfterTransaction` assertion that assumes every method behaves identically.

## 7. Seeding Fixtures with `@Sql` and Understanding Transaction Modes

`@Sql` is convenient for declaring initial state, yet **when data is loaded** and **which transaction executes the script** determine whether fixtures roll back.

### 7.1. Seeding Inside the Test-Managed Transaction

```java
@ApplicationModuleTest
@Transactional
@Sql(
    scripts = "/fixtures/inventory/stock-five.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
class InventoryWithSqlFixtureTests {
    // Data is seeded before the test; when the script joins
    // the test transaction, both seed and service changes roll back.
}
```

Example test resource file:

```sql
-- src/test/resources/fixtures/inventory/stock-five.sql
INSERT INTO inventory_stock(sku, available)
VALUES ('SKU-SQL-TEST', 5);
```

Required imports: `org.springframework.test.context.jdbc.Sql`, `org.springframework.transaction.annotation.Transactional`, and `org.springframework.modulith.test.ApplicationModuleTest`. The test requires the proper schema and no duplicate SKU row prior to seeding.

When Spring Test has an active transaction manager, SQL scripts can participate in the active transaction. Verify your project's actual configuration; never assume `@Sql` always commits independently.

### 7.2. `@SqlConfig(transactionMode = ISOLATED)` for Independent Seeding

Another configuration:

```java
@Sql(
    scripts = "/fixtures/inventory/stock-five.sql",
    config = @SqlConfig(transactionMode = SqlConfig.TransactionMode.ISOLATED),
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
```

With an appropriate transaction manager, `ISOLATED` executes the script in a **separate transaction that commits immediately**, rather than joining the test transaction. This helps when other threads must see committed fixtures, though **default post-test rollback will not delete the committed seed**. You must clean it up after the test or use an isolated database/schema.

### 7.3. Does `AFTER_TEST_METHOD` Cleanup Always Clean Everything?

Not necessarily. If a cleanup script joins an active test-managed transaction, the deletes themselves may be rolled back at the end of the test, while an earlier committed `REQUIRES_NEW` transaction still leaves data behind. When you truly need to remove **independently committed data**, use an appropriate transaction mode (`ISOLATED`) or `@AfterTransaction`, carefully controlling ordering and write permissions.

**Parallel-execution warning:** `DELETE FROM inventory_stock` or `TRUNCATE` across an entire table can wipe another test's fixtures. Namespace using distinct SKUs/request IDs, separate schemas/databases, or force tests sharing a table to run sequentially.

## 8. `TestTransaction`: Explicitly Ending and Starting Transactions

Some cases need to start inside a Spring Test-managed transaction and then **commit mid-test** to observe post-commit effects. Spring Test provides `TestTransaction`:

```java
package com.example.shop.inventory;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.inventory.reservations.InventoryReservations;
import com.example.shop.inventory.reservations.ReserveStock;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.transaction.TestTransaction;
import org.springframework.transaction.annotation.Transactional;

@ApplicationModuleTest
@Transactional
class InventoryManualCommitTests {

    @Autowired InventoryReservations inventory;
    @Autowired JdbcTemplate jdbc;

    @Test
    void committedResultIsVisibleAfterTransactionEnds() {
        // Assumes SKU was created by an isolated fixture,
        // or already exists in a clean test database.
        inventory.reserve(new ReserveStock(
            "SKU-COMMIT-CASE", 2,
            UUID.fromString("00000000-0000-0000-0000-000000000456")
        ));

        TestTransaction.flagForCommit();
        TestTransaction.end();  // Ends and commits the test transaction.

        Integer remaining = jdbc.queryForObject(
            "SELECT available FROM inventory_stock WHERE sku = ?",
            Integer.class, "SKU-COMMIT-CASE"
        );
        assertThat(remaining).isNotNull();

        // From here on, clean up using a separate committing mechanism.
        // Do not rely on end-of-test rollback to undo the commit above.
    }
}
```

This is **API-illustration code**, not a finished test, since it needs an initial stock fixture and a concrete value assertion. In a real suite, replace `isNotNull()` with a specific value such as `isEqualTo(3)` when starting from `5`, and clean up committed data via `@AfterTransaction` or a dedicated database. The snippet shows that **`TestTransaction.end()` terminates the current transaction**; afterward that transaction no longer exists to roll back at the end of the test.

### 8.1. `TestTransaction.start()` and `isActive()`

When a test-managed transaction is configured:

- `TestTransaction.isActive()` indicates whether a test transaction is currently active.
- `TestTransaction.flagForCommit()` marks the current transaction to commit when ended.
- `TestTransaction.flagForRollback()` marks it for rollback.
- `TestTransaction.end()` terminates the current transaction according to its flag.
- `TestTransaction.start()` begins **a new test-managed transaction** after the previous one ended.

Two-phase check example:

```java
assertThat(TestTransaction.isActive()).isTrue();
TestTransaction.flagForCommit();
TestTransaction.end();
assertThat(TestTransaction.isActive()).isFalse();

// Query the DB outside a transaction to observe committed data.

TestTransaction.start();
// The new transaction rolls back by default unless flagged otherwise.
```

Do not use `TestTransaction` just to make tests “more sophisticated.” When the goal is testing **the service committing/rolling back on its own like production**, a test **without** `@Transactional` at the test level is usually clearer to reason about.

### 8.2. `@Commit` vs. `TestTransaction.flagForCommit()`

`@Commit` generally instructs **committing when the test method finishes**. Combining `TestTransaction.flagForCommit()` with `TestTransaction.end()` ends the transaction **inside the test body**, letting you inspect state outside the transaction immediately. Both require cleaning up committed data.

## 9. Situations Test Rollback Does Not Cover

### 9.1. `Propagation.REQUIRES_NEW`

```java
@Service
class AuditWriter {

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void writeAudit(AuditRecord record) {
        // Write audit in an independent transaction.
    }
}
```

If another service calls `AuditWriter` **through the Spring proxy** while a test-managed transaction is active, `REQUIRES_NEW` suspends the outer transaction and starts a new physical transaction. Once that inner transaction commits, its rows **persist even after the outer test transaction rolls back**.

This is not necessarily a bug: audit records might be designed to survive even when the use case fails. However, for test isolation, tests must clean up those audit rows or use a separate datasource/schema. Do not rely on test `@Rollback` to erase an independently committed transaction.

### 9.2. `Propagation.NOT_SUPPORTED`

A method invoked via proxy with `Propagation.NOT_SUPPORTED` executes **outside any active transaction**. Database writes then depend on connection auto-commit settings and implementation details. It can make changes outside test rollback control. Avoid using `NOT_SUPPORTED` in write paths merely to work around transaction limits without explicitly designing semantics.

### 9.3. `Propagation.NESTED` Is Not `REQUIRES_NEW`

`NESTED` typically uses savepoints within the **same physical transaction** when supported by the transaction manager/resource. Rolling back a nested scope reverts only to the savepoint while the outer transaction continues; rolling back the outer transaction still undoes all changes in that physical transaction. Exact support depends on JDBC/JPA/transaction manager—never assume every project supports true nested transactions.

### 9.4. Other Threads and `@Async`

A test-managed transaction is normally bound to the **current thread** via Spring's transaction context. If a test submits work to an `ExecutorService`, uses `@Async`, schedulers, or asynchronous listeners, that worker thread **does not automatically inherit** the test thread's transaction.

```java
@Test
void asynchronousSideEffectMayEscapeTestRollback() {
    // An @Async method or ExecutorService task may open and
    // commit its own transaction on another thread.
    // An outer @Transactional test cannot roll back that commit.
}
```

Tests using `assertTimeoutPreemptively(...)` also need care: preemptive timeout mechanisms run the test block on **a different thread**, which can prevent operations inside from participating in the test-managed transaction prepared on the original thread. When testing rollback/transactions, do not assume preemptive timeouts behave identically to direct execution.

### 9.5. Message Brokers, Email, HTTP, Caches, and Files

Database transaction rollback does not automatically “recall” sent emails, broker-acknowledged messages, external HTTP calls, written files, or out-of-transaction cache entries. Use test doubles at boundaries when real side effects are unwanted, or isolated integration environments with explicit cleanup/compensation.

### 9.6. Sequences and Non-Transactional Values

In PostgreSQL, sequence `nextval()` calls **are not rolled back** the way data rows are. A test that inserts and rolls back can still advance the next ID value. Therefore, never assert that “after rollback, the next generated ID equals the previous one.” Assert on business identifiers or observable outcomes instead of sequential IDs.

## 10. Testing Rollback Caused by Real Business/Runtime Failures

This differs from **isolation testing in Section 6**. Goal: a module command decrements stock and then inserts a reservation; if inserting the reservation fails, all changes must roll back.

### 10.1. Designing a Deliberate Failure Scenario

Assume:

```text
inventory_stock: SKU-ROLLBACK-ERROR, available = 5
inventory_reservation: no row yet for requestId = R

Service.reserve(...)
    ├── updates available to 3
    └── INSERT reservation triggers UNIQUE/constraint error or injected failure

Expected after service transaction ends:
    inventory_stock.available = 5
    no invalid new reservation exists
```

One repeatable way to trigger an error is seeding another row with the same `request_id` so the insert violates a unique constraint; however, if the service **properly implements idempotency**, it may detect the duplicate request and return the previous result instead of attempting an insert. When testing mid-operation rollback, pick a failure point **matching the real implementation and contract**, such as a controlled reservation-writer port throwing an exception after the stock update, or another constraint triggered during insert.

### 10.2. Test Skeleton Without Wrapping Test Transaction

```java
@ApplicationModuleTest
class InventoryTransactionBoundaryTests {

    @Autowired InventoryReservations inventory;
    @Autowired JdbcTemplate jdbc;

    @Test
    void failureAfterDecrementRollsBackWholeUseCase() {
        // Arrange: seed a committed SKU with stock 5,
        // configure a failure between update and insert.

        // Act: call inventory.reserve(...) via the real Spring bean
        // and assert the exception per module contract.

        // Assert: read via a fresh connection/transaction after the
        // service transaction fails; stock remains 5,
        // no invalid reservation exists.
    }
}
```

This is a **descriptive skeleton**, not a runnable test yet. To make it meaningful, supply fixtures, the fault-injection point, exception assertions, and real DB queries. Do not add `@Transactional` to this test class out of habit: if the service uses normal `REQUIRED` transactions, it should **create and finish its own transaction** via the Spring proxy.

### 10.3. Why Can an Enclosing Test Transaction Distort Conclusions?

If the test opens a transaction and calls a `@Transactional(REQUIRED)` service, the service joins the test transaction. It may return after updating rows **without committing yet**. When the test rolls back, data reverts even though in production the service could fail at commit time or trigger other side effects. The test then proves **end-of-test rollback**, not necessarily **proper service rollback on failure**.

Verify both flush-time errors and commit-time errors when schemas or drivers are involved. `EntityManager.flush()` catches some constraints early, yet **is not equivalent to `commit()`**.

## 11. Transaction Rollback and Post-Commit Events

A common surprise: a test has `@Transactional`, the service publishes `OrderPlaced`, the test asserts the event was published, yet a `@TransactionalEventListener(phase = AFTER_COMMIT)` listener never runs. That can be completely expected: **the test transaction rolled back, so no commit occurred** to trigger post-commit listeners.

### 11.1. Distinguishing Publishing from Handling

```java
@Component
class PaymentRequestListener {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderPlaced event) {
        // React after the event-publishing transaction commits.
    }
}
```

This snippet requires importing `org.springframework.transaction.event.TransactionalEventListener`, `org.springframework.transaction.event.TransactionPhase`, `org.springframework.stereotype.Component`, and the appropriate public event type. Calling `ApplicationEventPublisher.publishEvent(...)` **does not mean** an `AFTER_COMMIT` listener executed. A test recording event publications proves only one layer of the contract.

### 11.2. Proper Tests for `AFTER_COMMIT`

One option:

1. **Do not put `@Transactional` on the test**.
2. Invoke the production service through the Spring proxy so it commits on its own.
3. Verify the post-commit listener via an observable side effect (e.g., a record in the Payment module).
4. If the listener is asynchronous, await **the condition** with an explicit timeout; do not rely solely on `Thread.sleep()`.
5. Clean up committed data via an isolated test database/schema or controlled cleanup operations.

Another option is `TestTransaction.flagForCommit()` combined with `TestTransaction.end()` to commit the test-managed transaction before asserting listener effects. This helps when you must explicitly control transactions inside the test.

**Deeper note:** Inside an `AFTER_COMMIT` callback, the prior transaction resource may still be temporarily bound to the thread during completion. If the listener must **write to the database** after commit, design an explicit new transaction (commonly `REQUIRES_NEW`) or durable event publication mechanism; never assume DB writes inside the callback automatically commit just because the method ran.

### 11.3. `@ApplicationModuleListener` and Separate Transactions

Spring Modulith provides `@ApplicationModuleListener` to support module listeners with transactional/asynchronous semantics depending on the framework version. When using it, verify the project's actual configuration (event publication registry, executor, transaction manager, retries). **A rollback test in the publishing module does not prove consumers handle events properly.** Maintain separate integration tests for payloads, duplicate delivery, and committed side effects.

### 11.4. Event Tests Also Need Rollback Scenarios

| Scenario | What to prove |
| --- | --- |
| Use case commits successfully | Event accurately describes the accepted state |
| Use case rolls back | No invalid post-commit side effects occur |
| Consumer fails after commit | Recording/retry/recovery behaves per policy |
| Event processed twice | Does not create two charges or duplicate unwanted notifications |
| Listener uses `REQUIRES_NEW` | Test cleanup covers independently committed rows as well |

Never use a pure rollback test to draw conclusions about the full semantics of an event-driven workflow.

## 12. Database Engines, Schemas, and Transaction Constraints

H2 can help test basic transactions, but must not be used to assert PostgreSQL/MySQL behavior regarding isolation, locking, deadlocks, DDL, or constraint errors.

### 12.1. PostgreSQL via Testcontainers

A practical test class can be configured as:

```java
package com.example.shop.inventory;

import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@ApplicationModuleTest
class InventoryPostgresTransactionTests {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    // Add @Test methods with fixtures and assertions.
}
```

This is a **connection skeleton**, not a complete test. `@ServiceConnection` is supported in Spring Boot 3.1+ with the appropriate `spring-boot-testcontainers` integration. Tests require Testcontainers PostgreSQL/JUnit Jupiter, JDBC drivers, a container runtime, and real migrations; choose an image version matching production rather than assuming `postgres:16` suits every project.

Without `@ServiceConnection`, datasource properties can be supplied from `PostgreSQLContainer` via `@DynamicPropertySource` and `DynamicPropertyRegistry`.

### 12.2. Migrations and DDL Rollback

Schemas should be initialized by Flyway/Liquibase just as in deployment when testing migrations/constraints:

```properties
spring.flyway.enabled=true
spring.jpa.hibernate.ddl-auto=validate
```

This is a configuration example effective when the project uses Flyway/JPA and corresponding dependencies. `ddl-auto=validate` does not automatically verify all unique constraints/indexes/triggers; migration and constraint tests are still necessary.

Do not treat `@Transactional` test rollback as a “schema reset” mechanism: DDL does not share identical rollback semantics across engines. On many databases, DDL triggers implicit commits or faces restrictions inside transactions. Creating schemas in fresh migrations/test databases and resetting data via an explicit strategy is far more reliable.

### 12.3. Reading After Rollback and JPA Persistence Context

With JPA, managed entities in the persistence context can retain modified values even when SQL has not committed. To verify durable state:

- Let the transaction under test **finish** (roll back or commit) first.
- Use `JdbcTemplate` or a new persistence context/transaction to read.
- If testing constraints triggered on flush, invoke `EntityManager.flush()` deliberately.
- Never assume `flush()` means the transaction committed.

Re-reading the same managed entity inside the test transaction is not proof of a commit.

## 13. Parallel Tests and Multiple Transactions

### 13.1. Rollback Does Not Resolve All Fixture Collisions

Two tests both seeding `SKU-1` can collide on primary keys or see each other's rows, especially when seeds commit outside test transactions. Even if each test rolls back its own actions, committed baseline rows or table-wide cleanups can still conflict.

Better strategies:

- Generate **distinct per-test** `sku`, `orderId`, and `requestId` values when parallel execution is possible.
- Use separate schemas/databases for heavy concurrency or commit tests.
- If full-table cleanup is unavoidable, run tests sequentially against a dedicated test database.
- Avoid running `TRUNCATE ... CASCADE` tests on an uncontrolled shared schema.

### 13.2. Concurrency Tests Need Real Transactions, Not an Enclosing Rollback

To prove two requests reserving `1` unit out of `1` available cannot both succeed:

1. Seed stock `1` and **commit the fixture** before the two worker threads start.
2. Each worker calls the Spring service via its proxy using its own transaction.
3. Use a latch/barrier to increase the likelihood that both requests genuinely contend.
4. Assert **at most one request is accepted**, final stock equals `0`, and no duplicate reservation exists.
5. Clean up after both transactions finish.

An `@Transactional` test on the JUnit thread can leave uncommitted fixtures **invisible** to worker threads and produce misleading failures. In concurrency tests, avoid wrapping the test in a test-managed transaction.

### 13.3. Rollback and Isolation Levels

`READ_COMMITTED`, `REPEATABLE_READ`, and `SERIALIZABLE` have database-specific semantics. A single test does not prove every interleaving is safe just because two threads passed once. Combine database constraints, atomic SQL updates/locking, tests on a production-type engine, and controlled repeated runs.

## 14. `@Sql`, Cleanup, and Testcontainers: Pick One Explicit Policy

| Approach | When to use | Pitfalls to avoid |
| --- | --- | --- |
| Test-managed `@Transactional` rollback | Testing simple persistence logic in one transaction | Assuming real commits or `AFTER_COMMIT` were tested |
| Fixture inside same test transaction | Seeding and changes should roll back together | Expecting other threads to see the uncommitted fixture |
| `@SqlConfig(ISOLATED)` seed | Need committed baseline data before test | Forgetting to clean up baseline data |
| `@BeforeTransaction` / `@AfterTransaction` | Asserting before and after rollback | Reusing one hardcoded SKU during parallel tests |
| Non-`@Transactional` test, service commits | Testing production-like transactions/consumers | Forgetting to clean up committed rows |
| Fresh database/schema in Testcontainers | Testing migrations, commits, strong isolation | Resource cost; managing runtime/images |
| `@DirtiesContext` | Refreshing the Spring ApplicationContext | **Never** assume it wipes the database or rolls back rows |

### 14.1. `@DirtiesContext` Is Not Database Cleanup

`@DirtiesContext` tells Spring Test to discard or rebuild the cached context for its scope. It may reinitialize datasources/pools/contexts, but does not automatically delete rows from an existing database. If a database container is reused, committed data remains intact.

### 14.2. Cleanup Order with Foreign Keys

Suppose `inventory_reservation.sku` references `inventory_stock.sku`; cleanup must delete reservations before stock:

```sql
DELETE FROM inventory_reservation WHERE sku = 'SKU-ROLLBACK-CASE';
DELETE FROM inventory_stock WHERE sku = 'SKU-ROLLBACK-CASE';
```

In a dedicated test database, a fresh schema or full-table cleanup may work, but avoid broad `DELETE` statements when tests might run in parallel. Fixtures with scoped identifiers and clear boundaries reduce flakiness.

## 15. `@ApplicationModuleTest` and Inter-Module Dependencies

| Bootstrap mode | Test scope | Impact on database/rollback |
| --- | --- | --- |
| `STANDALONE` | Current module | Suitable for testing Inventory's own persistence; test transactions still follow Spring Test |
| `DIRECT_DEPENDENCIES` | Module and direct dependencies | Pulls in beans from Ordering/Catalog/Inventory depending on source module, yet **does not split datasources** |
| `ALL_DEPENDENCIES` | Includes transitive dependencies | Larger scope; test transactions do not automatically roll back resources outside the same transaction manager |

An Ordering test with real Inventory can use:

```java
@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderingInventoryIntegrationTests {
    // Requires fixtures for bootstrapped modules and an explicit transaction policy.
}
```

`BootstrapMode` must be imported from `org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode`. This is a **skeleton**; it becomes an actual test only when `@Test` methods, fixtures, and assertions are added.

Select a mode for **test objectives**, not just to load every bean to silence startup errors. Including unnecessary dependencies slows tests down and obscures root-cause isolation even inside a rolling-back test.

### 15.1. Tests Must Not Violate Data Ownership

If `ordering` calls the `inventory::reservations` API, an integration test may seed Inventory data to set up the scenario. However, **production** code in `ordering` must not modify Inventory tables directly to bypass the API. When tests use `JdbcTemplate` for setup, mark it clearly as a test fixture and never promote it into production logic.

## 16. Verifying Architectural Boundaries Alongside Rollback

Passing rollback tests do not prove inter-module relationships are valid. Add a structural verification test:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void moduleBoundariesAreRespected() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

In `ordering/package-info.java`, declare:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::reservations"
)
package com.example.shop.ordering;
```

With Inventory modeled as a `CLOSED` module in this design, `verify()` blocks typical violations:

- Ordering importing `inventory.internal.StockRepository`.
- Depending on an unexposed subpackage lacking a named interface.
- Dependencies exceeding `allowedDependencies`.
- Cycles between application modules.

**Limitations:** `ApplicationModules.verify()` does not verify whether `@Transactional` commits or rolls back properly, does not analyze all SQL strings touching another module's tables, does not prove listeners avoid double charges, and does not exercise database concurrency. Multiple test layers are required.

### 16.1. Verification Matrix

| Risk | Architecture test | Module + DB test | Event/integration test |
| --- | :---: | :---: | :---: |
| `ordering` imports `inventory.internal.*` | **Yes** | Not automatic | Not automatic |
| Two modules form a dependency cycle | **Yes** | Not automatic | Not automatic |
| Service transaction fails to roll back on insert error | No | **Yes**, after service transaction ends | Possible |
| Test leaves fixtures behind after `REQUIRES_NEW` | No | **Yes**, cleanup/after-test read | Possible |
| `AFTER_COMMIT` listener never runs | No | Possible | **Recommended** |
| Two requests reserve the last unit together | No | **Yes**, needs real DB and concurrency | Possible |
| Duplicate event causes double payment | No | Consumer DB test | **Recommended** |
| SQL string writes to another module's table | Not guaranteed | Not automatic | SQL review/DB permissions and integration |

## 17. CI Quality Gate for Transaction Rollback

A quality gate should distinguish **fast logic-isolation tests**, **real DB tests catching commit/rollback**, and **integration tests catching side effects**:

```text
Pull request
  |
  +-- Unit tests
  |      -> Pure domain rules, fake/mock collaborators
  |
  +-- Architecture gate
  |      -> ApplicationModules.verify()
  |
  +-- @ApplicationModuleTest (test-managed rollback)
  |      -> Verify storage behavior and isolated fixtures
  |
  +-- PostgreSQL/Testcontainers, without wrapping test transaction when needed
  |      -> Real service commit/rollback, constraints, REQUIRES_NEW
  |
  +-- Event/integration tests
  |      -> AFTER_COMMIT, retries, idempotency, consumer outcomes
  |
  +-- Required gates pass -> eligible to merge
```

### 17.1. Minimum Conditions

1. The project builds schemas from production migrations or an explicitly managed DDL source; never silently use an unrelated test schema.
2. PostgreSQL/Testcontainers or a production-type database is properly configured when testing isolation/locking/commits.
3. Tests use deterministic input data and cleanup that never destroys parallel test data.
4. “Real commit” tests are **not** masked by test-level `@Transactional`.
5. `ModularityTests` is genuinely discovered by the test runner, and `verify()` failures break CI.
6. Post-commit and listener tests await outcomes via explicit conditions/timeouts.
7. When containers or migrations fail, CI **fails loudly** instead of treating H2 as an equivalent substitute.

For instance, a Maven project may use `./mvnw -B test` for standard JUnit tests and a separate integration-test stage per Surefire/Failsafe configuration; Gradle uses its defined tasks. Verify tags, profiles, and test discovery to ensure every mandatory gate actually runs.

## 18. Common Mistakes

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| Test 1 passes, test 2 sees test 1's data | Missing rollback/cleanup or independent commit | Check transaction manager, `REQUIRES_NEW`, cleanup |
| Test passes with `@Transactional`, production fails after commit | Test prevented service from committing at real boundary | Write test without test-managed transaction |
| `AFTER_COMMIT` listener never fires in test | Test defaults to rollback | Use real commit or `TestTransaction.end()` |
| `@Sql` inserts data but another thread cannot see it | Seed lives inside uncommitted transaction | Seed with `ISOLATED` transaction or `@BeforeTransaction` |
| `@Sql` cleanup does not delete `REQUIRES_NEW` rows | Cleanup also rolled back with test transaction | Use committed cleanup outside the test transaction |
| Entity still shows new values after rollback | Reading cache/persistence context or transaction still open | Read from a new context/connection after transaction ends |
| `@DirtiesContext` leaves DB data behind | Context lifecycle differs from DB storage | Reset schema/rows rather than overusing context resets |
| IDs increase after rollback | Sequences are non-transactional | Do not assert consecutive IDs |
| `@Rollback` has no effect | Test lacks a properly configured test-managed transaction | Check `@Transactional`, transaction manager, and test listeners |
| Concurrency test is flaky | Uncommitted fixtures, shared threads/connections | Commit seed first, synchronize workers, avoid test-level transactions |
| H2 produces different results from PostgreSQL | Different transaction/locking semantics | Use a production-type engine for high-risk tests |
| Module runs SQL updating another module's table | Hidden dependency, broken ownership | Move behavior to owning module, review SQL/DB permissions |

### 18.1. Quick Debugging Workflow

When a rollback test behaves unexpectedly:

1. Verify whether the test **actually has** `@Transactional` at the test level.
2. Verify which transaction manager Spring Test resolves.
3. Verify whether the service uses `REQUIRED`, `REQUIRES_NEW`, `NOT_SUPPORTED`, or a different transaction manager.
4. Verify which thread executes the operation, and whether it runs through the Spring proxy or self-invocation.
5. Verify whether `@Sql`/fixtures committed or joined the test transaction.
6. Verify whether state was read inside the same persistence context or after the transaction ended.
7. Verify whether listeners require `AFTER_COMMIT`, run asynchronously, or use an external broker.
8. Verify which database/schema actually holds the data and whether other tests interfere.
9. Only after locating the **real transaction boundary** should you adjust annotations, fixtures, or implementation.

Never just slap `@Rollback` onto a failing test and assume all state is isolated.

## 19. Hands-On Exercise: Rollback for the Seat-Hold Module

A ticketing application has a `seatallocation` module:

- API `SeatHolds.hold(showId, seatId, requestId)`.
- Tables `seat` and `seat_hold`.
- Invariant: **no two active holds for the same seat in the same show**.
- `booking` may only call `seatallocation`'s public API and must not access `SeatHoldRepository`.

### 19.1. Requirements

1. Write an `@ApplicationModuleTest @Transactional` test that seeds an unheld seat and uses `@AfterTransaction` to verify the hold created in the test rolled back.
2. Write a test **without `@Transactional` at the test level**, calling the real service, inducing a failure during `seat_hold` insertion, and verifying the entire transaction rolls back.
3. Add a test using `@SqlConfig(transactionMode = ISOLATED)` to seed data visible to another worker thread; explain cleanup.
4. Simulate an audit service using `REQUIRES_NEW`; predict whether audit rows survive outer rollback and write an observational test.
5. Test a `@TransactionalEventListener(AFTER_COMMIT)` that only produces side effects after the service transaction commits.
6. Test two threads concurrently holding the same seat on PostgreSQL/Testcontainers with fixtures committed beforehand.
7. Write `ApplicationModules.verify()` blocking `booking` from importing `seatallocation.internal.SeatHoldRepository`.
8. Design CI quality gates covering rollback, events, concurrency, and dependencies.

### 19.2. Reference Comparison

| Case | Test transaction | What to verify |
| --- | --- | --- |
| Rollback for isolation | Yes, default rollback | Hold created in transaction disappears after test; committed baseline unchanged |
| Service rollback on insert error | **No** | Service rolls back on its own, leaving no partial hold |
| Seed for other threads | Seed via committed transaction | Worker threads see the prepared seat |
| `REQUIRES_NEW` audit | Test transaction active while audit commits separately | Audit rows may survive outer rollback; must clean up |
| `AFTER_COMMIT` listener | Let service truly commit | Consumer reacts after commit, no side effects on rollback |
| Concurrent seat holds | Do not wrap whole test in transaction | Only one hold succeeds, DB never holds two conflicting holds |
| Module verification | Database-independent | `verify()` catches internal access/cycles/invalid `allowedDependencies` |

### 19.3. Review Questions

- **If `@Rollback` is placed on a test without `@Transactional`, will it undo committed rows?** No; a properly configured test-managed transaction or explicit cleanup is required.
- **If a `@Transactional` test observes an event via `ApplicationEventPublisher`, can you conclude the post-commit listener ran?** No; publishing an event and completing a transaction are separate things.
- **If all tests run on H2 and pass, is that enough to prove PostgreSQL transactions behave properly?** No; test on a production-type engine for semantics tied to isolation, locking, and constraints.
- **If `@AfterTransaction` sees `REQUIRES_NEW` audit rows still present, is rollback broken?** Not necessarily; that may be the intended outcome of an independent transaction. Check business policy and cleanup.
- **If `ApplicationModules.verify()` passes, are you guaranteed data is clean after rollback?** No; it checks architecture, not transaction semantics.

## 20. Checklist Before Using Rollback as Test Cleanup

- [ ] The test actually has a **test-managed transaction** and an appropriate transaction manager.
- [ ] Understand default rollback for `@Transactional` tests, plus `@Rollback` and `@Commit`.
- [ ] Distinguish **post-test isolation** from **verifying service transaction correctness**.
- [ ] Know whether fixtures are seeded inside or outside the test transaction.
- [ ] Use `@BeforeTransaction`/`@AfterTransaction` when inspecting baselines before/after rollback.
- [ ] Use `@SqlConfig(ISOLATED)` only when independently committed seed/cleanup is needed with an explicit cleanup plan.
- [ ] Keep non-transactional tests for verifying real use-case commits and rollbacks.
- [ ] Account for `REQUIRES_NEW`, `NOT_SUPPORTED`, other transaction managers, and asynchronous threads.
- [ ] Never assume Spring rolls back emails, brokers, files, caches, or PostgreSQL sequences.
- [ ] Never use a rolling-back test transaction to conclude an `AFTER_COMMIT` listener works.
- [ ] For concurrency tests, commit seeds first and give each worker its own transaction/connection.
- [ ] Inspect state after the transaction concludes, not solely from a managed JPA persistence context.
- [ ] Clean up committed data with a strategy that avoids deleting rows from parallel tests.
- [ ] Run a production-type database engine for migrations, transactions, and high-risk invariants.
- [ ] Configure `@ApplicationModuleTest` with the right bootstrap mode; do not confuse module scope with transaction scope.
- [ ] Run `ApplicationModules.verify()` in CI to catch invalid dependencies and cycles.
- [ ] Include event/integration tests for after-commit behavior, retries, and idempotency.
- [ ] Ensure every critical test actually runs in CI and failures block merging.

**Takeaway:** Rollback between tests is a **conditional data-isolation tool**, not proof that production transactions are sound and not a cleanup cure-all for every side effect. To verify reliably, identify whether a transaction belongs to **Spring Test** or the **application service**, when a **real commit** happens, and which effects live outside that transaction. Combine `@ApplicationModuleTest`, PostgreSQL/Testcontainers, event testing, and `ApplicationModules.verify()` in CI to protect both **data correctness** and **boundaries between modules**.
