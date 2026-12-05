# Distinguishing Test Transactions from Production Transactions

An `@ApplicationModuleTest` annotated with `@Transactional` typically rolls back data when the test ends. While convenient for keeping the database clean, this can mislead a team into believing it has verified **how application transactions behave in production**. For instance, an order-placement method in production opens its own transaction and commits before returning; inside a `@Transactional` test, that very method may simply **join the transaction opened by Spring Test**, so a real commit never occurs. An `AFTER_COMMIT` listener will not run in a default-rollback test, even though the event was published inside the transaction.

Conversely, a test without an enclosing transaction can leave committed data behind; without resetting fixtures, subsequent tests can fail intermittently. Understanding both transaction types helps pick the right **observation point**: when data should clean itself up, when real commits must be verified, when error-triggered rollbacks must be tested, and when a cross-module integration test is required.

The lesson **“Distinguishing Test Transactions from Production Transactions”** belongs to the **Database testing** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. We will combine `@ApplicationModuleTest`, `ApplicationModules.verify()`, event testing, and real databases, then design CI quality gates to catch transaction regressions and invalid dependencies between modules.

> **Core message:** A **Spring Test-managed** transaction serves the test lifecycle; an **application-managed** transaction protects a business unit of work. They may share the same physical transaction during a test, yet that **does not mean** commit/rollback boundaries match production.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **test-managed transactions**, **Spring-managed transactions of application services**, and programmatic transactions managed at the JDBC/JPA level.
2. Explain the effect of `@Transactional` on a **test class** over a `@Transactional(propagation = REQUIRED)` service.
3. Recognize a passing test that **never actually verified a real commit**, a real flush, or an `AFTER_COMMIT` callback.
4. Write two complementary test styles: **rollback for test cleanup** and **service committing/rolling back along production boundaries**.
5. Evaluate `REQUIRES_NEW`, `NOT_SUPPORTED`, `NESTED`, self-invocation, checked/unchecked exceptions, and cross-thread calls.
6. Choose fixtures, transaction managers, and production-type databases suited to Spring Modulith tests.
7. Verify aggregate saves and post-commit event consumers without conflating publication with delivery.
8. Wire architecture tests, module tests, database/concurrency tests, and integration tests into CI.

## 2. Three Transaction Management Layers

The same `@Transactional` annotation can appear in multiple places with different purposes:

| Layer | Who starts/ends it? | Typical scope | Purpose |
| --- | --- | --- | --- |
| **Test-managed** | Spring Test `TransactionalTestExecutionListener` | Test method and matching per-test callbacks | Isolate fixtures, roll back after tests, or explicitly commit |
| **Spring-managed production** | Transaction interceptor/proxy on Spring bean calls | A use case/service/repository annotated `@Transactional` | Guarantee atomicity of business work |
| **Programmatic/application-managed** | Code using `TransactionTemplate`, `PlatformTransactionManager`, `EntityTransaction`, or JDBC APIs | Developer-defined unit of work | Explicitly control transactions and completion timing |

**Terminology note:** “Spring-managed” and “test-managed” are not infrastructure opposites: Spring Test also uses `PlatformTransactionManager` to drive transactions. The distinction is **who decides the boundary and completion point**.

### 2.1. Test-Managed Transaction

Example:

```java
@ApplicationModuleTest
@Transactional
class InventoryTests {

    @Test
    void reserveStock() {
        // Test code and calls joining the current transaction.
        // Spring Test rolls back the transaction by default after the test.
    }
}
```

If Spring Test finds a matching transaction manager, it starts a transaction before running the scoped test phase and rolls back upon completion unless configured otherwise. This is a **test-harness policy**, not proof that the production use case commits on its own.

### 2.2. Spring-Managed Production Transaction

Service example:

```java
@Service
class StockReservationService {

    @Transactional
    public ReservationReceipt reserve(ReserveStock command) {
        // Update stock and write reservation within one unit of work.
        return doReserve(command);
    }
}
```

When a call passes through an active Spring transactional proxy, the interceptor joins or starts a transaction per `Propagation`, then commits or rolls back when the method returns per policy. When the caller has **no** active transaction, default `REQUIRED` typically opens a new transaction; when the caller **already** has a compatible transaction, the method typically joins it.

### 2.3. Programmatic Transaction

A service may use:

```java
TransactionTemplate template = new TransactionTemplate(transactionManager);

var result = template.execute(status -> {
    // Operations joining the transaction controlled by template.
    return performBusinessWork();
});
```

`TransactionTemplate` can be used in **production code** or **test infrastructure**, but tests must understand which transaction manager is wired and whether operations actually enlist with that resource. `TransactionTemplate.execute(...)` concludes its own scoped transaction; if it actually **joined an outer transaction** per propagation rules, the physical commit boundary still sits with the caller.

## 3. Same Service, Two Different Timelines

Suppose `InventoryReservations.reserve(...)` has default `@Transactional`.

### 3.1. Production Call Without an Outer Transaction

```mermaid
sequenceDiagram
    participant C as HTTP/API caller
    participant P as Spring transaction proxy
    participant S as Inventory service
    participant D as PostgreSQL
    C->>P: reserve(command)
    P->>D: BEGIN
    P->>S: invoke method
    S->>D: UPDATE stock
    S->>D: INSERT reservation
    S-->>P: receipt
    P->>D: COMMIT
    P-->>C: receipt
```

With a synchronous call and valid transaction manager, returning to the caller happens **after the proxy completes the commit**. If an error occurs at commit time, the caller receives an exception rather than a receipt.

### 3.2. Calling the Same Service from a Test with an Enclosing Transaction

```mermaid
sequenceDiagram
    participant J as Spring Test/JUnit
    participant P as Service proxy
    participant S as Inventory service
    participant D as PostgreSQL
    J->>D: BEGIN test transaction
    J->>P: reserve(command)
    P->>S: join existing transaction (REQUIRED)
    S->>D: UPDATE + INSERT
    S-->>J: receipt
    J->>D: SELECT inside transaction
    Note over J,D: Test can observe uncommitted data
    J->>D: ROLLBACK after test
```

The decisive difference: **the service method has returned, yet the physical transaction has not committed**. If an assertion simply queries inside the same transaction and lets the test roll back at the end, it proves **logic and uncommitted state**, not that production commits or post-commit events ran.

### 3.3. A Helpful Comparison Table

| Characteristic | `@Transactional` on test | No `@Transactional` on test, service manages itself |
| --- | --- | --- |
| Who opens the outermost transaction? | Spring Test | Service proxy (when no caller transaction exists) |
| What does a `REQUIRED` service do? | Typically joins the test transaction | Typically starts a transaction at the service |
| Has it committed when the service returns? | **Not guaranteed; usually no** | **Normally yes**, service transaction has finished |
| Default test termination | Rollback | No test-level rollback for cleanup |
| Can assertions see uncommitted data? | Yes | No, once transaction finished and read on another connection |
| Do service `AFTER_COMMIT` listeners run? | No if test transaction rolls back | Yes when service transaction commits cleanly |
| Must committed fixtures be cleaned up? | Mainly data outside the test transaction | **Yes**, via deliberate cleanup/isolation |

## 4. Why `@ApplicationModuleTest` Does Not Replace Transaction Tests

`@ApplicationModuleTest` controls the **scope of Spring beans/application modules** in a test; it does not decide when every transaction starts or ends.

| Annotation / mechanism | Question it answers |
| --- | --- |
| `@ApplicationModuleTest` | Which modules' beans boot for the test? |
| `BootstrapMode.STANDALONE` | Test only the current module or include external collaborators? |
| `BootstrapMode.DIRECT_DEPENDENCIES` | Should direct dependency modules be loaded? |
| `@Transactional` on test | Does Spring Test wrap the test in a transaction? |
| `@Transactional` on service | What transaction policy applies when called through Spring? |
| `@Rollback`/`@Commit` | Should the test transaction end in rollback or commit? |
| `ApplicationModules.verify()` | Is the dependency graph between modules valid? |

In Spring Modulith, Inventory can be tested alone (`STANDALONE`) against real PostgreSQL, while Ordering can be tested with Inventory (`DIRECT_DEPENDENCIES`). **Both** must still choose between test-managed transactions and production-style transactions depending on what needs proving.

### 4.1. A Common Misconception

> “The test uses `@ApplicationModuleTest` and `@Transactional`, so it verifies both module boundaries and production transactions.”

That claim goes **too far**. `@ApplicationModuleTest` does not verify app-wide dependencies in place of `ApplicationModules.verify()`, and test-level transactions can mask the service's real commit point. **Different tests** are needed for architecture, module behavior, and production transactions.

## 5. Running Example: Reserving Stock in Inventory

An e-commerce application contains:

```text
com/example/shop/
├── ShopApplication.java
├── inventory/
│   ├── reservations/
│   │   ├── package-info.java
│   │   ├── ReserveStock.java
│   │   ├── ReservationReceipt.java
│   │   └── InventoryReservations.java
│   └── internal/
│       ├── StockReservationService.java
│       └── persistence/
│           ├── StockRow.java
│           ├── StockJpaRepository.java
│           ├── ReservationRow.java
│           └── ReservationJpaRepository.java
├── ordering/
│   ├── package-info.java
│   └── internal/PlaceOrderService.java
└── billing/
    ├── package-info.java
    └── internal/OrderPlacedListener.java
```

`inventory` owns the invariant: **never deduct more than available stock**, and if the reservation record fails to persist, the stock deduction must roll back. `ordering` may only invoke Inventory's public API.

```mermaid
flowchart LR
    O["ordering"] -->|"reserve(command)"| A["inventory::reservations"]
    A --> S["StockReservationService"]
    S --> R["StockJpaRepository + ReservationJpaRepository"]
    R --> DB[("PostgreSQL<br/>inventory_stock / inventory_reservation")]
    O -.->|"does not access directly"| R
```

### 5.1. PostgreSQL Schema

Example migration in `src/main/resources/db/migration`:

```sql
CREATE TABLE inventory_stock (
    sku VARCHAR(80) PRIMARY KEY,
    available INTEGER NOT NULL,
    CONSTRAINT ck_stock_nonnegative CHECK (available >= 0)
);

CREATE TABLE inventory_reservation (
    reservation_id UUID PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE,
    sku VARCHAR(80) NOT NULL REFERENCES inventory_stock(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
```

This is a trimmed schema for teaching transactions. Production may need `status`, `expires_at`, release commands, a ledger, locking/idempotency, and concurrency handling. `request_id UNIQUE` prevents inserting two reservations with the same ID, **without defining** what the application returns when a request is retried.

### 5.2. Public API

In `inventory/reservations/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("reservations")
package com.example.shop.inventory.reservations;
```

```java
// inventory/reservations/ReserveStock.java
package com.example.shop.inventory.reservations;

import java.util.UUID;

public record ReserveStock(String sku, int quantity, UUID requestId) {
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

Consumers need only these types, with zero knowledge of Inventory's entities, repositories, or migrations.

## 6. A Production Service with Clear Transaction Boundaries

Repository using a conditional update:

```java
// inventory/internal/persistence/StockJpaRepository.java
package com.example.shop.inventory.internal.persistence;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface StockJpaRepository extends JpaRepository<StockRow, String> {

    @Modifying
    @Query(value = """
        UPDATE inventory_stock
        SET available = available - :qty
        WHERE sku = :sku AND available >= :qty
        """, nativeQuery = true)
    int decrementIfAvailable(
        @Param("sku") String sku,
        @Param("qty") int quantity
    );
}
```

`StockRow` is an internal JPA entity with key `sku` and field `available` mapped to `inventory_stock`; implement it when putting this code into a project.

A minimal reservation entity:

```java
// inventory/internal/persistence/ReservationRow.java
package com.example.shop.inventory.internal.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.util.UUID;

@Entity
@Table(name = "inventory_reservation")
public class ReservationRow {

    @Id
    @Column(name = "reservation_id")
    private UUID id;

    @Column(name = "request_id", nullable = false, unique = true)
    private UUID requestId;

    @Column(name = "sku", nullable = false)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected ReservationRow() {}

    public ReservationRow(
        UUID id, UUID requestId, String sku, int quantity
    ) {
        this.id = id;
        this.requestId = requestId;
        this.sku = sku;
        this.quantity = quantity;
    }

    public UUID getId() { return id; }
}
```

```java
// inventory/internal/persistence/ReservationJpaRepository.java
package com.example.shop.inventory.internal.persistence;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface ReservationJpaRepository
        extends JpaRepository<ReservationRow, UUID> {}
```

Service:

```java
// inventory/internal/StockReservationService.java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.internal.persistence.ReservationJpaRepository;
import com.example.shop.inventory.internal.persistence.ReservationRow;
import com.example.shop.inventory.internal.persistence.StockJpaRepository;
import com.example.shop.inventory.reservations.InventoryReservations;
import com.example.shop.inventory.reservations.ReservationReceipt;
import com.example.shop.inventory.reservations.ReserveStock;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class StockReservationService implements InventoryReservations {

    private final StockJpaRepository stocks;
    private final ReservationJpaRepository reservations;

    StockReservationService(
        StockJpaRepository stocks,
        ReservationJpaRepository reservations
    ) {
        this.stocks = stocks;
        this.reservations = reservations;
    }

    @Override
    @Transactional
    public ReservationReceipt reserve(ReserveStock command) {
        int affected = stocks.decrementIfAvailable(
            command.sku(), command.quantity()
        );

        if (affected != 1) {
            throw new IllegalStateException("Insufficient stock or SKU does not exist");
        }

        UUID id = UUID.randomUUID();
        reservations.saveAndFlush(
            new ReservationRow(
                id, command.requestId(),
                command.sku(), command.quantity()
            )
        );

        return new ReservationReceipt(id);
    }
}
```

In this example:

- `@Transactional` sits on the **service method of the module owning the data**.
- The conditional `UPDATE` avoids naive unsafe read-then-write patterns.
- `saveAndFlush` dispatches the INSERT early so certain constraint errors surface inside the method, yet **is not a commit**.
- If the INSERT fails with a rollback-triggering exception, the stock decrement rolls back too when sharing the same transaction.
- When the service is called via the Spring proxy from a caller **without a transaction**, commit typically happens before the proxy returns to the caller.

This illustrative code does not implement idempotent retries, expiring holds, event publication, or full business error differentiation. Even so, it suffices to show how **a test-managed transaction changes the observed boundary**.

## 7. Approach A: Tests Using Transactions to Isolate Fixtures

The test below **deliberately** places `@Transactional` on the test class:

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
import org.springframework.test.context.jdbc.Sql;
import org.springframework.transaction.annotation.Transactional;

@ApplicationModuleTest
@Transactional
@Sql(
    scripts = "/fixtures/inventory/stock-five.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
class InventoryTransactionalFixtureTests {

    @Autowired InventoryReservations inventory;
    @Autowired JdbcTemplate jdbc;

    @Test
    void reservesStockInsideTestTransaction() {
        inventory.reserve(
            new ReserveStock("SKU-TEST", 2, UUID.randomUUID())
        );

        Integer available = jdbc.queryForObject(
            "SELECT available FROM inventory_stock WHERE sku = ?",
            Integer.class, "SKU-TEST"
        );
        assertThat(available).isEqualTo(3);
    }
}
```

Assumed SQL fixture:

```sql
-- src/test/resources/fixtures/inventory/stock-five.sql
INSERT INTO inventory_stock(sku, available)
VALUES ('SKU-TEST', 5);
```

**Preconditions:** The test database has migrations applied and no existing `SKU-TEST` row; the `@Sql` script joins the test transaction under default configuration. When the test finishes, Spring Test **typically rolls back both the fixture and the service changes**.

### 7.1. What Does This Test Prove?

It gives signal that:

1. The `InventoryReservations` bean wires properly inside module-test scope.
2. Inside a transaction with valid input data, `reserve` updates stock as expected.
3. Changes inside the transaction are visible via queries after the call.
4. A test-managed transaction can clean up changes at the end.

### 7.2. What Does This Test **Not** Prove?

It does not prove:

- That the service opens its own transaction properly when **no outer transaction exists**.
- That committing actually succeeds on PostgreSQL.
- That a `@TransactionalEventListener(AFTER_COMMIT)` listener executed.
- That errors occurring at commit time are handled properly.
- That other transactions/threads see the committed data properly.
- That an inner `REQUIRES_NEW` or external side effect was rolled back.

**Never rename this test to `productionTransactionCommitsCorrectly`** merely because it talked to a real database.

### 7.3. Default `@Rollback` Does Not Create a Transaction

Spring Test rolls back **test-managed transactions** by default. `@Rollback` or `@Rollback(true)` states the policy explicitly; `@Commit` or `@Rollback(false)` requests committing at the end of the test. However, those annotations **do not create** a test-managed transaction on their own if the test lacks `@Transactional` or equivalent configuration.

## 8. Approach B: Testing That Production Transactions Actually Commit

To verify the service commits on its own as in production, **do not** wrap the test method in `@Transactional`.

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
import org.springframework.test.context.jdbc.Sql;

@ApplicationModuleTest
@Sql(
    scripts = "/fixtures/inventory/reset-and-seed.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
class InventoryProductionTransactionTests {

    @Autowired InventoryReservations inventory;
    @Autowired JdbcTemplate jdbc;

    @Test
    void successfulReserveCommitsBeforeTheCallerObservesState() {
        UUID requestId = UUID.randomUUID();

        var receipt = inventory.reserve(
            new ReserveStock("SKU-TEST", 2, requestId)
        );

        assertThat(available("SKU-TEST")).isEqualTo(3);
        assertThat(reservationCount(requestId)).isEqualTo(1);
        assertThat(receipt.reservationId()).isNotNull();
    }

    private int available(String sku) {
        return jdbc.queryForObject(
            "SELECT available FROM inventory_stock WHERE sku = ?",
            Integer.class, sku
        );
    }

    private int reservationCount(UUID requestId) {
        return jdbc.queryForObject(
            "SELECT count(*) FROM inventory_reservation WHERE request_id = ?",
            Integer.class, requestId
        );
    }
}
```

Example fixture:

```sql
-- src/test/resources/fixtures/inventory/reset-and-seed.sql
-- Use only on an isolated test database/schema and when tests do not run in parallel.
DELETE FROM inventory_reservation;
DELETE FROM inventory_stock;
INSERT INTO inventory_stock(sku, available)
VALUES ('SKU-TEST', 5);
```

In this example, with no enclosing test transaction and a properly proxied Spring bean, calling `inventory.reserve(...)` runs a production-style transaction. Once it returns, `JdbcTemplate` queries data from a fresh scope. This yields **stronger evidence** that state truly committed rather than merely reading uncommitted changes inside a test transaction.

### 8.1. Do Not Accidentally Create a False Positive

Verify these assumptions:

- `InventoryReservations` is injected from the Spring context, not instantiated via `new StockReservationService(...)`.
- The real bean carries transactional advice rather than being replaced by a mock or test double.
- The service's `@Transactional` applies through the active call path.
- No `@Transactional` on the test class or outer scope causes the service to join an existing transaction.
- `JdbcTemplate` queries the **same database** outside the finished transaction.
- Fixtures are seeded before the action, never pre-seeding the reservation the test intends to prove.

### 8.2. Cleanup Becomes the Test's Responsibility

Without automatic rollback, stock changes and reservations **commit**. Pick a reset strategy:

| Strategy | When suitable | Things to control |
| --- | --- | --- |
| `@Sql` reset before each test | Sequential suites, isolated test DB | Must not wipe rows of parallel tests |
| `@Sql` cleanup after each test | Wanting DB clean after test | FK order and transaction mode |
| Fresh schema/DB per suite | Testing commits and migrations | Startup/resource cost |
| Dedicated SKU/request ID namespaces | Shared database suite | Prevent collisions, clean up by specific keys |
| Dedicated container per test group | Heavy integration/concurrency | Container lifecycle, migrations, CI quotas |

`@DirtiesContext` **is not a table-cleanup command**: it resets Spring's context cache and does not automatically erase committed rows in an existing database.

## 9. Testing **Service** Rollback, Not **Test** Rollback

A `@Transactional` test that rolls back at the end can pass even when the production service fails to roll back properly on errors. To test the service's transaction responsibility, inject a failure **after decrementing stock and before completing the reservation write**, then read state outside the transaction.

### 9.1. Preconditions and Expected Outcome

```text
Before use case:
    inventory_stock('SKU-TEST').available = 5
    no reservation for request R

Inside Inventory.reserve(R, qty=2):
    UPDATE stock: 5 → 3
    INSERT reservation: deliberate error
    → Transaction must roll back

After failed use case:
    inventory_stock.available = 5
    no invalid new reservation exists
```

With a `request_id UNIQUE` schema, a test can deliberately trigger a unique conflict. Yet if the production implementation is already **properly idempotent** on duplicate requests, no unique violation occurs; in that case choose an appropriate failure point instead of weakening the business contract just to make testing easier.

### 9.2. Test Skeleton with Failure After Update

```java
@ApplicationModuleTest
class InventoryFailureTransactionTests {

    @Autowired InventoryReservations inventory;
    @Autowired JdbcTemplate jdbc;

    @Test
    void failureDuringReservationInsertRollsBackStockDecrement() {
        // Arrange: committed fixture, stock 5, set up a scenario
        // causing INSERT reservation to fail after UPDATE.

        // Act: call the real service via the Spring bean interface.
        // assertThatThrownBy(() -> inventory.reserve(command))
        //     .isInstanceOf(...);

        // Assert: after the service transaction concludes,
        // SELECT from database sees available=5 and no new row.
    }
}
```

This is a **guiding skeleton**, not a runnable test yet: the project must supply consistent fault setup, expected exception types, and query assertions. Clearly distinguish failing **before** decrementing stock (trivially keeps state untouched) from failing **after** decrementing stock (actually proves multi-step rollback).

### 9.3. Using a Constraint for a Repeatable Failure

In a simple scenario without idempotent replay support yet, you can:

1. Seed an old reservation with `request_id=R` and `sku='SKU-OTHER'`.
2. Seed `SKU-TEST` with stock `5`.
3. Call `reserve("SKU-TEST", 2, R)`.
4. Code runs `UPDATE` to `3`, then `INSERT` reservation with `request_id=R` is rejected by the database.
5. Assert transaction rollback, `SKU-TEST` back at `5`, and old reservation unchanged.

This scenario verifies transactions against the **illustrative implementation** and should not be applied blindly if the service policy returns prior results for duplicate requests. With deferred constraints evaluated at commit, exceptions may only surface when the proxy concludes the transaction—another reason tests must let the service genuinely commit/roll back.

## 10. How `save`, `flush`, and `commit` Differ

In Spring Data JPA, three operations are frequently conflated:

| Operation | Meaning | Guarantees commit? |
| --- | --- | --- |
| `repository.save(entity)` | Tells persistence context to manage/persist entity | **No** |
| `entityManager.flush()` or `saveAndFlush(...)` | Pushes pending SQL changes to DB inside the transaction | **No** |
| Transaction commit | Successfully completes transaction, making changes durable in DB | **Yes**, if commit genuinely succeeds |

### 10.1. Inspecting Only Managed Entities Is Insufficient

```java
reservation.setQuantity(2);
repository.save(reservation);

assertThat(reservation.getQuantity()).isEqualTo(2);
```

This assertion is very weak: it can pass simply because the Java object was mutated in memory. Even querying via the repository in the same persistence context can return the cached managed entity instead of reading durable database state.

To verify durable state:

1. Call the use case from a test without an enclosing transaction.
2. Wait for the transactional call to finish and the proxy to return.
3. Query using `JdbcTemplate`, a fresh connection, or a fresh persistence context.
4. Assert actual database rows and constraints.

### 10.2. Flush Errors Differ from Commit Errors

An ordinary PostgreSQL constraint can fail immediately on `INSERT`/`UPDATE` or flush. A **deferrable** constraint checked at commit fails at commit time. Some flushes trigger automatically before queries or at transaction end.

Hence, a test calling `saveAndFlush()` and asserting inside the same test transaction **still does not prove production commits**, especially for constraints or triggers evaluated at completion.

### 10.3. PostgreSQL Exceptions Put Transactions in an Aborted State

When an SQL statement fails inside a PostgreSQL transaction, the active transaction becomes unusable until rolled back. Tests must not do:

```java
// Anti-pattern: after SQL failure in the same transaction,
// running SELECT inside the aborted transaction.
assertThatThrownBy(() -> jdbc.update("... failing SQL ..."));
assertThat(jdbc.queryForObject("SELECT ...", Integer.class)).isEqualTo(5);
```

Let the failed transaction **finish/roll back**, then query in a fresh transaction. That also distinguishes “an exception was thrown” from “data remained intact after rollback.”

## 11. Spring AOP: `@Transactional` Methods Are Not Always Intercepted

Under standard proxy-based transaction management, `@Transactional` applies only when calls **pass through the appropriate Spring proxy**. Several bugs are easily masked by test-managed transactions:

### 11.1. Self-Invocation

```java
@Service
class ReservationWorkflow {

    public void reserve() {
        this.saveReservation(); // Direct call within the same object.
    }

    @Transactional
    public void saveReservation() {
        // May NOT be intercepted by the proxy when called via this.
    }
}
```

If the test carries `@Transactional`, `saveReservation()` still executes **inside the test transaction** and the test passes. Yet in production when `reserve()` is called externally, `this.saveReservation()` bypasses the proxy and the expected transaction on the helper method may never open.

**Design fix:** place transaction boundaries on public methods genuinely invoked through the proxy, or extract the transactional piece into a separate injected bean. Never let a test transaction mask a bypassed proxy boundary.

### 11.2. Private/Final Methods and Proxy Modes

Do not assume every annotated method is intercepted. Interception depends on proxy mode, visibility, `final` classes/methods, JDK vs. CGLIB proxies, and configuration. In real projects, prefer **public service APIs called via Spring beans**, and verify explicit configuration for any exceptions.

### 11.3. Manually Instantiating with `new`

```java
// Does not go through a Spring bean/proxy.
var service = new StockReservationService(stocks, reservations);
service.reserve(command);
```

This tests pure logic when collaborators are test doubles, yet **provides zero evidence** that transaction annotations work. To test transactions, inject the bean from the Spring context.

### 11.4. Warning Signs

- `@Transactional` placed on a method invoked via `this.method()`.
- Using `new` to instantiate services in integration tests.
- Annotating a `private` helper expecting a separate transaction.
- Test-class `@Transactional` hiding an unproxied service.
- Asserting only inside the same transaction with zero production-style tests.

## 12. `Propagation`: One Annotation, Many Behaviors

Spring `@Transactional` defaults to `Propagation.REQUIRED`, though policies vary:

| Propagation | When an outer transaction exists | Effect with test-managed transactions |
| --- | --- | --- |
| `REQUIRED` | Joins the current transaction | Service joins test transaction and does not commit on its own |
| `REQUIRES_NEW` | Suspends outer transaction and opens a new one | Commits independently; rows remain after test rollback |
| `SUPPORTS` | Joins if present; runs non-transactionally otherwise | Transactional test can hide non-transactional production execution |
| `MANDATORY` | Requires an active transaction | Transactional test succeeds even if production callers lack one |
| `NOT_SUPPORTED` | Suspends outer transaction, runs without transaction | Operations can escape test rollback |
| `NEVER` | Fails if a transaction is active | `@Transactional` test fails even though non-transactional production calls work |
| `NESTED` | Uses nested scope/savepoint if supported | Not equivalent to an independent physical transaction like `REQUIRES_NEW` |

### 12.1. A `@Transactional` Test Can Hide `MANDATORY` Errors

```java
@Transactional(propagation = Propagation.MANDATORY)
public void finalizeReservation() {
    // Requires caller to already have an active transaction.
}
```

If the test has an outer transaction, the method succeeds. Yet a production caller lacking a transaction fails. Therefore, test the **caller contract** as well: does the system truly guarantee `finalizeReservation()` is always called inside a transaction?

### 12.2. `SUPPORTS` Also Creates False Confidence

A `SUPPORTS` method runs inside the transaction opened by a test, yet opens no transaction when called standalone in production. If the use case requires atomic multi-row updates, reconsider propagation and write production-style tests.

### 12.3. Do Not Use Test Propagation to Simulate Production

Spring Test supports only a subset of `@Transactional` semantics at the test level; for instance, `NOT_SUPPORTED` and `NEVER` can cause a test **not** to run inside a test-managed transaction. Attributes like timeouts, isolation, or advanced propagation **should not be expected to behave identically to service annotations** just by placing them on a test.

To verify `REQUIRES_NEW` or `NESTED`, configure the policy on the **production Spring bean** and invoke it along the actual execution path.

## 13. `REQUIRES_NEW`: Test Rollback Can Leave Data Behind

Suppose the system records audit logs in an independent transaction:

```java
@Service
class AuditService {

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordAttempt(UUID requestId, String outcome) {
        // Write to audit_entry using repository owned by this module.
    }
}
```

If a `@Transactional` test invokes a workflow calling `AuditService.recordAttempt(...)` through a proxy, the audit transaction can **commit before the test transaction rolls back**.

```text
Test transaction T0 starts
    Inventory workflow invokes audit
        T0 is suspended
        Audit opens T1 (REQUIRES_NEW)
        INSERT audit_entry
        COMMIT T1
        resume T0
    Test finishes and ROLLBACK T0

Outcome:
    changes in T0 are rolled back
    audit rows from T1 may persist
```

### 13.1. When Is This Intended Behavior?

An audit log meaning “an attempt happened even though it ultimately failed” may **intentionally** persist independently. Conversely, stock reservations must roll back alongside stock decrements; accidentally placing `REQUIRES_NEW` inside part of the reservation flow can leave orphaned holds behind.

**Ask from a business standpoint:** which data must survive when the use case fails? That answer governs whether `REQUIRES_NEW` is right or wrong—not test-cleanup convenience.

### 13.2. Notes When Testing with PostgreSQL

- `REQUIRES_NEW` may require a **second connection** while the outer transaction still holds one.
- The connection pool must be large enough; if multiple threads hold `T0` and open `T1`, pool exhaustion can cause timeouts.
- If the outer transaction holds row locks needed by the inner transaction, both transactions can block each other.
- Fixtures inserted but uncommitted in `T0` are **invisible** to `T1`.
- Rolling back `T0` does not erase rows committed by `T1`.

A good test seeds **committed** baseline data before a `REQUIRES_NEW` scenario, inspects remaining data after outer rollback, and cleans up in a separate transaction.

### 13.3. `NESTED` Differs from `REQUIRES_NEW`

When supported by the transaction manager/resource, `NESTED` enables partial rollback to a savepoint while remaining in the **same physical transaction** as the outer transaction. If the outer transaction rolls back, nested changes are not durably committed either. Never assume JPA transaction managers and every driver support nested semantics like JDBC savepoints; verify your actual configuration.

## 14. Exceptions and Production Rollback Rules

By default, Spring transaction management rolls back on **unchecked exceptions (`RuntimeException`) or `Error`**, while checked exceptions do not automatically trigger rollback unless configured.

### 14.1. Example Where a Checked Exception May Still Commit

```java
class ReservationReviewRequired extends Exception {
    ReservationReviewRequired(String message) {
        super(message);
    }
}

@Transactional
public void reserveWithReview() throws ReservationReviewRequired {
    repository.updateSomething();
    throw new ReservationReviewRequired("Human review required");
}
```

Without an explicit rollback rule, the transaction can **commit the update** even though the method throws a checked exception. If business rules require full rollback, declare:

```java
@Transactional(rollbackFor = ReservationReviewRequired.class)
public void reserveWithReview() throws ReservationReviewRequired {
    repository.updateSomething();
    throw new ReservationReviewRequired("Human review required");
}
```

This is a **method excerpt**, not a full class; `repository` represents an injected collaborator. When using custom transaction configurations with different default rollback policies, check your project's actual rules.

### 14.2. Catching Exceptions Can Alter Transaction Outcomes

```java
@Transactional
public ReservationReceipt reserve(ReserveStock command) {
    try {
        repository.doWork();
    } catch (BusinessException ex) {
        return fallbackReceipt();
    }
    return normalReceipt();
}
```

If an exception is caught and the method returns normally, the transaction interceptor attempts to commit unless the transaction was already marked rollback-only by an inner layer or explicitly flagged. With JPA/database exceptions, the transaction may already be marked rollback-only, causing `UnexpectedRollbackException` when the interceptor tries to commit.

Never write a test asserting only `fallbackReceipt()` and assume the database rolled back. Query the DB **after the transaction boundary** and verify the intended outcome.

### 14.3. Cases Tests Should Distinguish

| Scenario | Expected policy | Test |
| --- | --- | --- |
| `RuntimeException` escapes service | Normally rolls back | Assert DB unchanged after failing call |
| Checked exception without rollback rule | May commit by default | Assert state per policy, do not guess |
| `rollbackFor` declared | Rolls back per rule | Trigger checked exception, read DB after completion |
| Exception caught inside service | May commit or become rollback-only | Assert both service return value and DB state |
| Constraint violation at commit | Proxy throws before returning to caller | Invoke service production-style, not just flush in test tx |

## 15. `@BeforeTransaction`, `@AfterTransaction`, and `@Sql`

When using test-managed transactions, **when fixtures are created** determines which rows roll back.

### 15.1. Per-Test Callbacks vs. Out-of-Transaction Callbacks

With JUnit Jupiter + Spring Test:

- `@BeforeEach` and `@AfterEach` in a transactional test normally run **inside** the test-managed transaction.
- `@BeforeAll`/`@AfterAll` do not automatically belong to per-method transactions.
- `@BeforeTransaction` runs **before** the test-managed transaction begins.
- `@AfterTransaction` runs **after** the test-managed transaction finishes.

Skeleton example:

```java
@ApplicationModuleTest
@Transactional
class InventoryTransactionLifecycleTests {

    @BeforeTransaction
    void seedCommittedBaseline() {
        // Committed seed so it remains observable after rollback.
    }

    @Test
    void workInsideTestTransaction() {
        // Can observe uncommitted changes.
    }

    @AfterTransaction
    void checkRollbackThenCleanup() {
        // Read state after rollback, then clean up committed fixtures.
    }
}
```

If you seed inside `@BeforeEach` and roll back, the fixture rolls back too. In that case `@AfterTransaction` should not expect seeded rows to remain. That is the difference between **committed fixtures outside the transaction** and **temporary fixtures inside the test transaction**.

### 15.2. `@Sql` and Transaction Modes

```java
@Sql(
    scripts = "/fixtures/inventory/stock-five.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
```

When Spring Test has a transaction manager and the test is transactional, the script joins the active transaction. With `ISOLATED`:

```java
@Sql(
    scripts = "/fixtures/inventory/stock-five.sql",
    config = @SqlConfig(
        transactionMode = SqlConfig.TransactionMode.ISOLATED
    ),
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
```

The script runs in an **independent transaction and commits immediately**, useful when other threads must see the fixture. However, subsequent test rollback **will not** delete committed fixtures. Provide post-test cleanup or an isolated database/schema.

### 15.3. Never Unconditionally Wipe Databases with `TRUNCATE`

If CI runs tests in parallel, `DELETE FROM inventory_stock` or `TRUNCATE ... CASCADE` can destroy another test's data. Choose:

- Separate databases/schemas for suites needing real commits.
- Unique SKUs/request IDs per test with key-scoped cleanup.
- Whole-table `@Sql` resets **only** when the suite uses a dedicated database sequentially and respects FK order.
- Immutable, deterministic fixtures independent of prior runs.

## 16. `TestTransaction`: Controlling Test Transactions When Needed

Spring Test provides `TestTransaction` to explicitly end and start **test-managed transactions** inside a transactional test.

### 16.1. Committing Mid-Test

```java
@ApplicationModuleTest
@Transactional
class ExplicitCommitTests {

    @Test
    void canObserveAfterCommit() {
        // Arrange/Act inside the test-managed transaction.
        inventory.reserve(command);

        TestTransaction.flagForCommit();
        TestTransaction.end();  // Commit the current test transaction.

        // Inspect DB outside the finished transaction.
        assertThat(readCommittedState()).isEqualTo(expectedState);

        // Already committed; must clean up with a separate strategy.
    }
}
```

`inventory`, `command`, `expectedState`, and helpers are **placeholders** for a full test; import `org.springframework.test.context.transaction.TestTransaction` and enable Spring Test transaction management. `TestTransaction.end()` concludes the transaction per its flag. End-of-test rollback cannot undo what was already committed.

### 16.2. Starting a Fresh Test Transaction

```java
assertThat(TestTransaction.isActive()).isTrue();

TestTransaction.flagForCommit();
TestTransaction.end();
assertThat(TestTransaction.isActive()).isFalse();

// Read post-commit results.

TestTransaction.start();
// New test transaction rolls back by default when ended.
```

`flagForRollback()` explicitly marks the active transaction for rollback. Still, **do not force `TestTransaction` into every test**: tests verifying production boundaries are usually simpler and clearer **without `@Transactional` on the test**.

### 16.3. `@Commit` Also Differs from Production Boundaries

`@Commit` on a test instructs Spring Test to commit the test-managed transaction at the end of the test. That verifies written data, yet **production callers** may still have different transaction boundaries. If your goal is verifying that the service manages transactions on its own during normal calls, write a test without an enclosing test transaction and observe via the bean interface.

## 17. `AFTER_COMMIT` Events: Where Differences Stand Out Most

An Inventory module may publish `StockReserved` after saving an aggregate. Fulfillment consumes the event to create a picking task.

```java
package com.example.shop.inventory.events;

import java.util.UUID;

public record StockReserved(
    UUID reservationId, String sku, int quantity
) {}
```

```java
// fulfillment/internal/StockReservedListener.java
@Component
class StockReservedListener {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(StockReserved event) {
        // React after the producer transaction commits.
    }
}
```

This is a **listener excerpt**; import the appropriate Spring annotations and event type. `@TransactionalEventListener(phase = AFTER_COMMIT)` reacts to the **successful commit** of the event-publishing transaction. If a test-managed transaction rolls back by default, this callback **will not fire for a commit that never happened**.

### 17.1. Do Not Equate `PublishedEvents` with `AFTER_COMMIT`

Spring Modulith provides `PublishedEvents` to inspect application events published during a module test. When an event is published **inside a transaction**, `PublishedEvents` can observe it prior to commit, even if the transaction later rolls back.

| Claim to prove | Right evidence |
| --- | --- |
| Aggregate registered event properly | Unit/domain test or Spring Data publication path |
| Event was published | `PublishedEvents` / publisher spy |
| Producer state committed | DB read after transaction concludes |
| `AFTER_COMMIT` listener ran | Observable side effect / probe after real commit |
| Async consumer finished and is idempotent | Integration test, consumer DB, retry/replay |

An `@ApplicationModuleTest @Transactional` test can assert an event in `PublishedEvents` while rolling back everything. Never label that “event committed and consumed.”

### 17.2. Testing Real Commits

A sound scenario:

1. Test has **no** `@Transactional` on the test class.
2. Seed the database independently and commit it.
3. Call the Inventory service via its Spring proxy; the service commits on success.
4. Observe the `AFTER_COMMIT` event via a probe or real consumer.
5. Assert both producer DB state and consumer side effects.
6. If the consumer is async, await conditions with a timeout—never fixed `Thread.sleep`.
7. Clean up committed rows and probe state.

### 17.3. Testing Rollback

1. Open a transaction via `TransactionTemplate` or a proper production-transaction service.
2. Perform business work, publishing the event inside the transaction.
3. Deliberately throw an error **after publication but before commit**.
4. Transaction rolls back; re-read DB in a fresh transaction.
5. Assert **zero post-commit listener side effects** for the rolled-back event.

In this scenario, do not assert `PublishedEvents` must be empty: publication may already have occurred **before rollback**.

### 17.4. Writing to the Database from an `AFTER_COMMIT` Callback

When `@TransactionalEventListener(AFTER_COMMIT)` must write to consumer tables, verify the transaction semantics of that write. Producer transaction resources may still be bound to the thread during the callback phase; if an independent write transaction is needed, consumers typically require a fresh transaction (e.g., a `REQUIRES_NEW` service called through a proxy) or Spring Modulith's `@ApplicationModuleListener` per configuration.

Never assume a `repository.save(...)` inside an `AFTER_COMMIT` callback automatically commits durably just because the callback ran.

## 18. `@ApplicationModuleListener` and the Event Publication Registry

Spring Modulith provides `@ApplicationModuleListener` to handle cross-module application events with transactional/asynchronous semantics depending on framework version and configuration. In a system using the **Event Publication Registry**, persisting publications and marking consumer completion enables re-submitting incomplete publications.

Key checks when testing:

- Has the producer transaction **genuinely committed**?
- Is the listener **bootstrapped** inside the test context or outside module scope?
- Does the listener execute synchronously or asynchronously?
- Is persistence for the event publication registry configured and its schema migrated?
- When the consumer fails after commit, does the publication remain incomplete in the registry?
- Is an appropriate retry/republication mechanism enabled for recovery?
- Is the consumer idempotent if the same event is redelivered?

**Never assume a listener annotation guarantees exactly-once execution.** In retryable workflows, the realistic target is **at-least-once delivery + idempotent business effects**.

### 18.1. Events Have a Distinct Source-Dependency Direction

Example:

```java
// inventory/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.inventory.events;
```

```java
// fulfillment/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::events"
)
package com.example.shop.fulfillment;
```

Fulfillment imports the **event type** from Inventory, so the source-code dependency is `fulfillment → inventory::events`. At runtime, events flow from Inventory to Fulfillment. These are **two distinct directions**. Never let Inventory import `fulfillment.internal.PickingTaskRepository` for a “quick direct call,” which invites cycles and breaks ownership.

### 18.2. When a Module Test Does Not See a Listener

A `STANDALONE` test of Inventory intentionally does not boot all of Fulfillment. `PublishedEvents` sees the event, yet the consumer does not run because it is **outside the test's scope**. To test the Inventory → Fulfillment path, write an integration test booting **the participating modules and event infrastructure** rather than switching every module test to `ALL_DEPENDENCIES` unnecessarily.

## 19. Web Transactions and Threads in Integration Tests

A crucial pitfall when moving from module tests to HTTP integration tests:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Transactional
class OrderHttpTests {
    // Send real requests to the application's HTTP port.
}
```

Spring Boot runs the server on a **different thread/execution context** from the JUnit thread sending the request. A test-managed transaction bound to the test thread **does not wrap the HTTP request's transaction** handled on the server side. Consequently:

- The HTTP handler service commits its own transaction.
- Test-thread rollback **does not clean up** rows committed by the server request.
- Uncommitted fixtures on the test thread can be **invisible** to the HTTP request.
- `@Transactional` on an HTTP test class is **not** a reliable cleanup mechanism.

### 19.1. Proper Scenario Example

1. Seed and commit database baselines before sending the HTTP request.
2. Send a real `POST` to the ordering endpoint.
3. Check status/body; never treat HTTP 200 as sole proof of DB state.
4. Re-query the database after the request to verify commits and side effects.
5. Verify event consumers if the use case emits events.
6. Clean up via an isolated test DB/schema, unique fixture keys, or explicit cleanup of committed state.

### 19.2. Why Can `MockMvc` Behave Differently?

In many `MockMvc` configurations, requests execute on the test thread and can join a test-managed transaction depending on setup. However, **never assume** `MockMvc`'s transaction behavior matches real HTTP requests over `RANDOM_PORT`.

When a bug depends on threads, filters/interceptors, commits, or async mechanisms, test at the **right integration level** instead of relying solely on a mocked web layer.

### 19.3. `@Async` and Preemptive Timeouts

Transaction contexts are normally thread-bound. `@Async`, `ExecutorService`, or scheduler invocations on other threads do not automatically share the test's transaction. Similarly, preemptive timeout assertions run test lambdas on a separate thread, pulling operations out of the test-managed transaction prepared on the main thread.

When tests depend on rollback, check **which thread** runs the SQL and **which transaction manager** governs it. Never use `Thread.sleep(...)` to try synchronizing transactions.

## 20. Concurrency: Realistic Contention Needs Independent Transactions

Suppose stock has only one unit of `SKU-ONE`. Two concurrent requests each try to reserve `1` unit.

### 20.1. Business Expectations

- At most one request is accepted.
- Under immediate-rejection semantics, exactly one succeeds and one receives an out-of-stock error.
- Final stock equals `0`, never negative.
- If reservations are recorded, only one valid reservation exists.

### 20.2. Proper Test Setup

```text
Main test thread:
    seed SKU-ONE.available = 1
    COMMIT fixture
    prepare synchronization latches

Worker A:
    call InventoryReservations.reserve(...)
    independent transaction A

Worker B:
    call InventoryReservations.reserve(...)
    independent transaction B

Main test thread:
    wait for both with timeout
    read DB after transactions A/B finish
    assert invariant + cleanup
```

If the fixture sits inside an uncommitted test-managed transaction, worker threads cannot see `SKU-ONE`. Such a test fails due to **broken transaction setup**, not necessarily a service race condition.

### 20.3. Two-Request Contention Test Skeleton

Example using `ExecutorService`, `CountDownLatch`, and `Future`:

```java
@Test
void twoRequestsCannotReserveTheLastUnit() throws Exception {
    // Fixture SKU-ONE.available = 1 is already committed.
    var pool = Executors.newFixedThreadPool(2);
    var ready = new CountDownLatch(2);
    var start = new CountDownLatch(1);

    try {
        Callable<Boolean> attempt = () -> {
            ready.countDown();
            if (!start.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Worker was not started");
            }
            try {
                inventory.reserve(new ReserveStock(
                    "SKU-ONE", 1, UUID.randomUUID()
                ));
                return true;
            } catch (IllegalStateException expectedInsufficientStock) {
                return false;
            }
        };

        Future<Boolean> first = pool.submit(attempt);
        Future<Boolean> second = pool.submit(attempt);
        assertThat(ready.await(5, TimeUnit.SECONDS)).isTrue();
        start.countDown();

        long accepted = Stream.of(
            first.get(10, TimeUnit.SECONDS),
            second.get(10, TimeUnit.SECONDS)
        ).filter(Boolean::booleanValue).count();

        assertThat(accepted).isEqualTo(1);
        assertThat(available("SKU-ONE")).isZero();
    } finally {
        start.countDown();
        pool.shutdownNow();
    }
}
```

Required imports: `java.util.UUID`, `java.util.concurrent.*`, `java.util.stream.Stream`, and AssertJ APIs; `inventory` and `available(...)` are dependencies/helpers of the enclosing test class. The test **must not** carry `@Transactional` at the test level, fixtures must be committed beforehand, and the connection pool needs enough connections.

A single two-thread run **does not prove every interleaving is safe**. Combine atomic SQL/locking, constraints, a production-type database engine, and multiple isolation scenarios; avoid “fixing” races with sleeps.

## 21. H2, PostgreSQL, and Testcontainers: The Engine Shapes Conclusions

Transaction tests on H2 have value, yet do not prove PostgreSQL/MySQL/Oracle semantics around locking, isolation, SQL dialects, and constraints.

| Testing need | Mock/fake | H2 | Production-type PostgreSQL |
| --- | --- | --- | --- |
| Simple orchestration decisions | Suitable | Possible | Possible, often heavier |
| Basic entity mapping and CRUD | Insufficient | Useful | Useful and closer to production |
| Commit/rollback with PostgreSQL constraints | No | Not equivalent | **Preferred** |
| Native SQL, `RETURNING`, partial indexes | No | Limited | **Preferred** |
| Locks, isolation, deadlocks/races | No | Different semantics | **Strongly preferred** |
| Post-commit events tied to real DB | Insufficient | Partial | **Recommended** |
| Production migrations | No | May be incompatible | **Must run on exact engine** |

### 21.1. Connecting `@ApplicationModuleTest` to PostgreSQL

When using Spring Boot 3.1+ with matching Testcontainers integration:

```java
package com.example.shop.inventory;

import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@ApplicationModuleTest
class InventoryPostgresBoundaryTests {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    // Add @Test methods for service commit/rollback, fixtures, and assertions.
}
```

This is a **configuration skeleton**, not a full test. It needs Spring Boot Testcontainers, Testcontainers PostgreSQL/JUnit Jupiter, JDBC drivers, Spring Modulith test starter, migrations, and a container runtime. `postgres:16-alpine` is an illustrative major version; match engine/version/extensions to production.

### 21.2. Migrations Are Part of the Test

You can configure:

```properties
spring.flyway.enabled=true
spring.jpa.hibernate.ddl-auto=validate
```

When using Flyway and JPA, migrations must actually build the schema; `validate` catches certain mapping drifts without checking all indexes, triggers, check constraints, or transaction policies.

Testcontainers **does not generate** schemas or fixtures itself. If CI lacks a container runtime, tests must fail explicitly rather than silently falling back to H2 and pretending verification is equivalent.

## 22. Multiple Datasources, Brokers, and Non-DB Side Effects

A single production transaction boundary does not automatically extend across every system:

| Resource | Automatically joins the same JPA manager's `@Transactional`? | What else is needed? |
| --- | --- | --- |
| Same datasource, same transaction manager | Yes, if code participates properly | Verify propagation and rollback |
| Second datasource | **Not automatically** | Separate transaction manager, consistency workflow, or deliberate distributed tx |
| Kafka/RabbitMQ | **Not by default** | Publish/consume policies, outbox, registry/retries |
| HTTP to payment provider | **No** | Idempotency keys, intermediate states, compensation |
| Email/SMS | **No** | Queues/retries, send post-commit, deduplication |
| External cache/Redis | **Not automatically** | Invalidations, TTL, retries, eventual consistency |
| File/object storage | **No** | Cleanup/compensation workflows and clear boundaries |

### 22.1. Two Modules Sharing a Datasource

In a modular monolith, `ordering` can call `inventory.reserve(...)` within one request. If both use the same datasource and transaction manager, an outer transaction can span both **under suitable propagation settings**. Still, ownership holds: Ordering must request stock holds through Inventory's API rather than editing Inventory tables just because both share a transaction.

### 22.2. Two Independent Datasources

When Inventory stores in DB A and Ordering stores in DB B, `@Transactional` tied to transaction manager A **does not guarantee** DB B rolls back when A fails. Cross-resource atomicity requires explicit, costly mechanisms; most applications choose intermediate workflow states, compensation, and eventual consistency rather than assuming one `@Transactional` suffices.

### 22.3. Event Publication Is Not Consumer Commit

A producer can commit and publish/record an event. A consumer failing afterward **does not undo** the producer's commit. Tests must check delivery/retries/idempotency and consumer data, not merely assert producer entities.

## 23. Spring Modulith Architecture: Transaction Tests Do Not Block Bad Imports

Inventory module boundary:

```java
// inventory/reservations/package-info.java
@org.springframework.modulith.NamedInterface("reservations")
package com.example.shop.inventory.reservations;
```

```java
// ordering/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::reservations"
)
package com.example.shop.ordering;
```

And verification:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void dependenciesRespectModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` catches dependency cycles, access to closed-module internals, and disallowed dependencies. It **does not inspect** transaction propagation, rollbacks, commits, raw SQL strings mutating another module's tables, or consumer idempotency.

### 23.1. Two Independent Faults Need Two Kinds of Tests

| Fault | Which test should catch it? |
| --- | --- |
| `ordering` imports `inventory.internal.StockJpaRepository` | `ApplicationModules.verify()` |
| Service fails to roll back stock update when INSERT errors | Module test with real DB, no enclosing test transaction |
| `ordering` uses `JdbcTemplate` to edit Inventory tables | SQL/DB privilege reviews and extra integration checks |
| Event published yet listener never runs due to test rollback | Commit/event integration tests |
| Two requests reserving the last unit both succeed | Concurrency test with independent transactions |

Never treat a passing architecture test as proof of transaction correctness, and never treat a passing transaction test as license for cross-module repository imports.

### 23.2. `BootstrapMode` Must Match What You Are Proving

| Mode | Example usage |
| --- | --- |
| `STANDALONE` | Testing Inventory and its owned transactions/persistence |
| `DIRECT_DEPENDENCIES` | Testing Ordering with real Inventory once dependencies are published |
| `ALL_DEPENDENCIES` | Testing use cases intentionally needing transitive dependencies |

When choosing `DIRECT_DEPENDENCIES` or `ALL_DEPENDENCIES`, tests may need schemas/fixtures for loaded modules, yet **do not automatically create a single transaction across all datasources**. Pick modes by goal rather than picking the broadest mode to silence missing-bean errors.

## 24. Transaction Testing Matrix: Avoid Over-Claiming

Protecting production transactions requires multiple test layers:

| ID | Scenario | Test transaction? | Key evidence |
| --- | --- | --- | --- |
| T1 | Use case saves cleanly in one scope | Optional, rolls back | In-transaction state and contract |
| T2 | Service commits on its own | **No** | DB read after service proxy returns |
| T3 | Service fails mid-write | **No** | DB returns to baseline after service rollback |
| T4 | Checked exceptions and rollback rules | **No** | Commits/rolls back per published rule |
| T5 | `REQUIRES_NEW` inside workflow | Per scenario | Inner transaction rows persist independently |
| T6 | `AFTER_COMMIT` listener | **No**, or explicit `TestTransaction` commit | Side effects occur only after commit |
| T7 | Rollback before commit after event publish | Explicitly controlled transaction | Zero `AFTER_COMMIT` side effects |
| T8 | Two requests compete for last stock | **No** on test thread | Two independent transactions, DB invariant |
| T9 | `RANDOM_PORT` HTTP | Do not rely on test rollback | Server commits independently; explicit cleanup |
| T10 | Module architecture | No DB needed | `ApplicationModules.verify()` |
| T11 | Consumer handles duplicate events | **No** if asserting committed side effect | Idempotent DB consumer |
| T12 | Schema upgrade migrations | Fresh/prior DB as targeted | DDL/constraints run on real engine |

**Never slap `@Transactional` onto every test** just to patch data leaks. Every test must make clear whether it intends to **roll back fixtures**, **verify production transactions**, or **verify post-commit events**.

## 25. Diagnosing Misleading Test Outcomes

| Symptom | Likely root cause | How to verify |
| --- | --- | --- |
| `@Transactional` test passes yet production fails to roll back | Service lacks proxy or proper rollback rule | Test without enclosing transaction, inject failure after update |
| `PublishedEvents` sees event yet no consumer side effect | Test transaction rolled back or consumer out of scope | Commit genuinely, boot consumer, inspect post-commit |
| Service method returns yet DB lacks rows | Test read uncommitted state or wrong DB | Read from a fresh connection after transaction |
| `@Rollback` does not remove audit rows | `REQUIRES_NEW` audit committed independently | Test/clean up independent transaction |
| `@Sql` fixture invisible to worker threads | Seed not yet committed | Seed in an isolated committed transaction |
| HTTP test leaves DB state behind | Server thread committed independently | Explicit cleanup for `RANDOM_PORT` tests |
| `@Transactional` annotation has no effect | Self-invocation or unproxied bean | Call through Spring bean properly |
| Service still commits after exception | Checked exception, caught exception, or rollback rule | Check policy and DB state after call |
| `SELECT` after failed SQL also fails in PostgreSQL | Same transaction marked aborted | Roll back first, query in a fresh transaction |
| `@DirtiesContext` leaves rows behind | Spring context differs from DB storage | Reset DB/schema/fixtures |
| Concurrency test passes yet lacks coverage | Missing two real transactions or insufficient interleaving | Committed seeds, worker threads, real engine |
| H2 passes, PostgreSQL fails | Dialect/isolation/constraint differences | Production-type Testcontainers |
| `verify()` passes yet cross-table SQL exists | Dependency hidden in SQL string | Review DB ownership, privileges, integration tests |

### 25.1. Ordered Transaction Debugging Sequence

1. **Who is the caller?** JUnit test, another service, HTTP request, or event listener?
2. **Which thread executes?** JUnit thread or server/async thread?
3. **Is an outer transaction active?** Test-managed, caller-managed, or none?
4. **What is the method's propagation?** `REQUIRED`, `REQUIRES_NEW`, `SUPPORTS`, `MANDATORY`, etc.
5. **Does the call cross a Spring proxy?** Or `this.method()`/`new`?
6. **Which transaction manager and datasource apply?** Are resources shared?
7. **When did the error occur?** Before query, on flush, at commit, or after commit?
8. **What kind of exception occurred?** Any `rollbackFor`/`noRollbackFor`, caught, or flagged rollback-only?
9. **Where is the result read?** Same persistence context or fresh transaction?
10. **Are there non-transactional side effects?** Broker, email, HTTP, `REQUIRES_NEW` audit.
11. **Did fixtures commit?** Could another test's data interfere?
12. **What is the test proving?** Isolation, transaction correctness, or event delivery?

Following this sequence prevents “fixing” failures by adding annotations to tests and accidentally masking production bugs.

## 26. Hands-On Exercise: Booking–SeatAllocation–Payment

A ticketing system includes:

- `booking`: creates booking requests, `PENDING_PAYMENT` state, and `BookingPlaced` events.
- `seatallocation`: holds seats, ensuring no two active holds exist for the same seat/show.
- `payment`: receives `BookingPlaced`, creates payment requests by `bookingId`, and prevents duplicate processing.

The application is a single-JVM modular monolith. `booking` and `seatallocation` share PostgreSQL; `payment` may use a separate database or the same database depending on configuration. The team currently has an `@ApplicationModuleTest @Transactional` class that only asserts `BookingPlaced` is in `PublishedEvents` and the hold exists inside the transaction.

### 26.1. Tasks

1. Identify **who opens transactions** when Booking calls SeatAllocation in production vs. in the current test.
2. State which conclusions the current test has **not** yet proven.
3. Design a `SeatHolds.hold(...)` test without an enclosing test transaction to prove **real commit**.
4. Design a failure test **after persisting the hold but before saving the booking**, then verify rollback/compensation per chosen architecture.
5. Test `BookingPlaced` and an `AFTER_COMMIT` listener so no payment request is created when the Booking transaction rolls back.
6. Test the consumer running after commit and handling duplicate deliveries without creating two payment requests.
7. If Payment uses `REQUIRES_NEW`, identify which rows can survive outer transaction rollback.
8. Write a concurrency test with two requests holding the same seat, specifying how fixtures commit beforehand.
9. Write `ApplicationModules.verify()` blocking Booking from importing `seatallocation.internal.SeatHoldRepository`.
10. Propose CI quality gates running architecture, transaction, concurrency, and event integration tests.

### 26.2. Analysis Hints

A differentiating table:

| Scenario | Transaction boundary to test | Success criterion |
| --- | --- | --- |
| SeatAllocation holds seat | Service transaction or valid workflow transaction | Hold record and seat state commit atomically |
| Booking calls SeatAllocation, same datasource | Clarify outer tx in Booking and SeatAllocation propagation | No confirmed booking created if holding seat fails |
| Booking rolls back after holding seat | If same physical tx: both roll back; if separate resources: compensation | No orphaned seat holds left behind |
| `BookingPlaced` event | Publication can precede commit; consumer follows phase | Never treat “booked” as committed on rollback |
| Payment processes event | Independent consumer transaction after producer commit | One payment request per booking ID |
| HTTP booking endpoint | Server-executed transaction | Tests do not rely on JUnit-thread rollback |
| Concurrency test | Two distinct transactions | Never double-hold the same seat |

### 26.3. Example Dependency Policy

In `seatallocation/holds/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("holds")
package com.example.tickets.seatallocation.holds;
```

In `booking/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "seatallocation::holds"
)
package com.example.tickets.booking;
```

In `booking/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.example.tickets.booking.events;
```

In `payment/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "booking::events"
)
package com.example.tickets.payment;
```

Verification:

```java
package com.example.tickets;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void boundariesStayValid() {
        ApplicationModules.of(TicketsApplication.class).verify();
    }
}
```

The source-code dependency graph is `booking → seatallocation::holds` and `payment → booking::events`, acyclic by design. Even when `verify()` passes, tests must still prove **transaction and event behavior**. If Booking later needs payment outcomes, design contracts/workflows without introducing module cycles.

### 26.4. Suggested Test Plan

**SeatAllocation module tests:**

- Use PostgreSQL Testcontainers and Flyway.
- Seed a committed available seat.
- Call `SeatHolds.hold(...)` on the real bean **without** `@Transactional` on the test.
- Query the database after returning; assert one valid hold.
- Inject an error between update and insert; assert the transaction rolls back to baseline.

**Booking module tests:**

- Test orchestration logic with a SeatAllocation test double when testing error reactions alone.
- When testing joint commits, use `DIRECT_DEPENDENCIES` or an integration test booting participating modules and real transaction managers.
- Assert the booking is never treated as placed when holding the seat fails.

**Event integration tests:**

- Producer genuinely commits and consumer boots in test scope.
- Assert Payment creates one payment request after the listener completes.
- On producer rollback, verify zero `AFTER_COMMIT` side effects.
- Replay duplicate events and assert business effects stay idempotent.

**Architecture gate:** Run `ApplicationModules.verify()` in CI and review SQL strings writing to tables owned by other modules, since type checks do not catch all raw SQL paths.

### 26.5. Review Questions

- **Why can a default-rollback test see the seat hold existing?** Because the test queries inside its own uncommitted transaction.
- **If `@Commit` is added to the test, does it match production completely?** Not yet; you must still examine caller/proxy/propagation and commit timing.
- **If Payment's listener uses `REQUIRES_NEW`, will rolling back Booking's transaction delete an independently committed payment request?** No; however, post-commit listeners only trigger on a successful producer commit. Test each relationship accurately.
- **If two modules share a datasource, may they access each other's repositories?** Not by default; ownership and contracts are independent concerns.
- **If an HTTP test carries `@Transactional`, does the server request join the test transaction?** Never assume so; server-thread requests normally open separate transactions.

## 27. CI Quality Gates: Layered Instead of “One Test to Rule Them All”

A pipeline can be structured as:

```text
Pull request
   |
   +-- Unit tests
   |      → Domain rules, service orchestration, test doubles
   |
   +-- Architecture gate
   |      → ApplicationModules.verify()
   |      → No cycles, no internal imports, valid allowedDependencies
   |
   +-- @ApplicationModuleTest with test-managed rollback
   |      → Fast behavioral checks and fixture isolation
   |
   +-- @ApplicationModuleTest on PostgreSQL/Testcontainers
   |      → Real service commits/rollbacks, JPA/constraints/isolation
   |
   +-- Event/integration tests
   |      → AFTER_COMMIT, retries/idempotency, HTTP/async where needed
   |
   +-- Required gates pass → eligible for merge review
```

### 27.1. Gate Design Criteria

- Real-commit tests must run **without an enclosing test-managed transaction**, unless deliberately using `TestTransaction` to commit and inspect.
- DB tests must use official migrations and production-type engines for high-risk semantics.
- Tests must keep fixtures/cleanup independent of run order and safe from wiping parallel tests.
- Post-commit event tests must ensure the producer genuinely commits and consumers are bootstrapped properly.
- Async tests must await conditions with timeouts rather than fixed sleeps.
- `REQUIRES_NEW`/audit tests must also clean up independently committed rows.
- The architecture gate must actually execute `ApplicationModules.verify()`, not sit skipped on disk.
- Migration/container runtime/assertion failures must fail CI, never silently fall back to H2 as equivalent.

### 27.2. Changes That Should Alter Your Test Choice

| Code change | Tests to run or add |
| --- | --- |
| Adding `@Transactional` to a service | Production-style commit + rollback tests |
| Switching a method to `REQUIRES_NEW` | Independent-transaction and cleanup tests |
| Moving a transactional method to a same-class helper | Proxy/self-invocation tests |
| Catching an exception instead of rethrowing | Rollback-rule and post-commit state tests |
| Switching listener sync → async | Event integration tests with condition waiting |
| Adding a new datasource | Cross-resource consistency/compensation tests |
| Changing `@Sql` from default tx to `ISOLATED` | Fixture visibility and cleanup tests |
| Switching `MockMvc` to `RANDOM_PORT` HTTP | Thread/server boundary and DB-reset checks |
| Changing stock queries/locking | PostgreSQL concurrency tests |
| Adding an inter-module dependency | `ApplicationModules.verify()` and contract tests |

With Maven, `./mvnw -B test` can run JUnit tests when Surefire is configured appropriately; some projects use Failsafe/separate integration stages. Gradle uses corresponding test/integration tasks. Check test discovery, tags, and CI settings rather than assuming container or integration tests run automatically.

## 28. Checklist for Distinguishing Test and Production Transactions

- [ ] Identify the **test objective**: isolating fixtures, testing commits, rollbacks, events, or concurrency.
- [ ] Know which transaction is opened by Spring Test and which by the application service/workflow.
- [ ] Never assume `@ApplicationModuleTest` implies every test runs in a rolling-back transaction.
- [ ] Never annotate every test with `@Transactional` when verifying real service commits.
- [ ] When a test has `@Transactional`, understand that `REQUIRED` services normally join the test transaction.
- [ ] Real-commit tests read the database **after the proxy method finishes** via an appropriate transaction/connection.
- [ ] Distinguish `save`, `flush`, and `commit`; never inspect managed entities alone.
- [ ] Multi-step write failures are asserted **after the service transaction rolls back**.
- [ ] Cover checked exceptions, caught exceptions, and rollback rules where business rules require them.
- [ ] Transactional methods are invoked via Spring proxies; avoid bypassed self-invocations.
- [ ] Account for `REQUIRES_NEW`, `SUPPORTS`, `MANDATORY`, `NOT_SUPPORTED`, and `NESTED` according to risk.
- [ ] Fixtures outside test transactions have dedicated cleanup; in-transaction fixtures can roll back.
- [ ] `@BeforeTransaction`, `@AfterTransaction`, `@Sql`, and `ISOLATED` are used at the right boundaries.
- [ ] When using `TestTransaction`, understand what already committed and cannot roll back at test end.
- [ ] Never assume `@DirtiesContext` wipes databases or rolls back non-DB side effects.
- [ ] HTTP/server/async tests do not rely on transactions bound to the JUnit thread.
- [ ] Concurrency tests commit seed fixtures first and use multiple transactions on an appropriate database engine.
- [ ] Event publication is kept distinct from commit and `AFTER_COMMIT` consumer execution.
- [ ] Production-type databases/Testcontainers verify migrations, constraints, and locking where needed.
- [ ] `ApplicationModules.verify()` runs in CI to block invalid module dependencies.
- [ ] Event/integration tests cover retries, idempotency, and external side effects.
- [ ] CI runs mandatory gates; failing tests block merges.

**Takeaway:** **A test-managed transaction answers “can data be isolated during this test?”; a production transaction answers “does a business action commit or roll back at the right boundary?”** They share similar Spring infrastructure, yet differ in caller, thread, propagation, commit timing, and cleanup. To prevent false-green suites, use both rollback tests for fixture isolation **and** non-transactional production-style tests reading data after commit/rollback; combine them with event, concurrency, and `ApplicationModules.verify()` checks in CI to safeguard both data and module boundaries.
