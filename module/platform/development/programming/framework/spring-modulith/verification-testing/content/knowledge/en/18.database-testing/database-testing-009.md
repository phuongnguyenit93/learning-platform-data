# Creating Order-Independent Test Data

A `reserveStock()` test passes when run alone, yet fails when run after `releaseStock()` because stock counts changed. Another test passes only after `createOrder()` runs first, because it implicitly relies on an order created by that earlier test. Some teams add `@TestMethodOrder` to “stabilize” the suite, or execute `DELETE FROM ...` before each test, yet still encounter random failures once CI distributes tests across multiple workers.

These symptoms show that a test **does not own its own preconditions**. Results depend on leftover state, execution order, wall-clock time, or unfinished background work. Adding `@ApplicationModuleTest` and real PostgreSQL does not automatically solve this: Spring Modulith selects application module scope, whereas data and transactions must still be designed intentionally.

The lesson **“Creating Order-Independent Test Data”** belongs to the **Database testing** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. We will design deterministic fixtures independent across test methods, enforce per-module table ownership, exercise both rollbacks and real commits, and isolate event listeners, post-migration data, and parallel side effects. Results connect with `ApplicationModules.verify()`, module/integration testing, and CI quality gates to prevent invalid dependencies and regressions.

> **Principle:** Every test must create or receive **the exact initial state it needs**, mutate only data within its own scope, and never require another test to run before or after it.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Spot order dependencies in fixtures, `@BeforeAll`, shared static state, auto-generated IDs, timestamps, and background listeners.
2. Design **Given–When–Then** scenarios whose preconditions are reconstructed independently for every test, including invalid cases.
3. Separate scenario business data from migrations/schemas, reference data, and infrastructure data.
4. Build fixtures via `@Sql`, `JdbcTemplate`, repositories, or test-data builders without introducing dependencies on other tests.
5. Select rollback/cleanup policies across test-managed transactions, production transactions, `REQUIRES_NEW`, and `AFTER_COMMIT`.
6. Use intentional IDs and `Clock` injection so tests repeat cleanly without relying on sequences or the system clock.
7. Test Spring Modulith modules through their **public APIs**, combining `@ApplicationModuleTest`, PostgreSQL/Testcontainers, and architecture verification.
8. Configure CI to run tests in randomized orders, repeatedly, and in parallel without masking flaws via `@TestMethodOrder`.

## 2. What Does “Order-Independent” Mean?

Consider two tests `A` and `B`. A sound design allows **both** to pass cleanly when executed as:

```text
A
B

B
A

A, B on different test workers

A runs repeatedly after itself
```

The goal is not infinite parallelism for every system; some integration tests require exclusive resources. The goal is: **test outcomes are never decided by data accidentally left behind by another test**. If a test must run sequentially due to a shared database, that must be an **explicit infrastructure constraint**, not a business dependency on an earlier test.

### 2.1. A Mental Model

Any test can be framed as:

```text
Given:  S0 = controlled initial state
When:   f(input) = behavior actually under test
Then:   assert(output, S1)
Finish: clean up S1 or tear down isolated environment
```

If `S0` implicitly includes “the record created yesterday by test X,” the test is not independent. If an assertion counts rows across the **entire database** while another test can insert rows, the result is not independent either.

### 2.2. Three Criteria to Keep Separate

| Criterion | Verification question | Does not automatically mean |
| --- | --- | --- |
| **Deterministic** | Do identical inputs and state yield the same contract outcome? | Not necessarily identical generated IDs on every run |
| **Order-independent** | Does running before/after other tests preserve the outcome? | Does not automatically guarantee parallel safety |
| **Parallel-safe** | When running concurrently, do fixtures/cleanups collide? | Does not mean business race conditions were tested |

For instance, generating `UUID.randomUUID()` for a test request ID is fine **if assertions compare against that generated ID** rather than a hardcoded UUID. Conversely, calling `LocalDateTime.now()` and asserting an absolute timestamp is usually non-deterministic.

## 3. Four Sources of State That Leak Between Tests

In a Spring Modulith application, state does not live exclusively in the database:

| State source | Examples | Why it affects the next test |
| --- | --- | --- |
| **Business database** | `inventory_stock`, `stock_reservation`, `sales_order` | Committed rows or incomplete cleanup |
| **Spring context / JVM** | Static lists, bean caches, mutable fake clocks, in-memory event probes | `ApplicationContext` is cached and reused |
| **Asynchronous work** | `@ApplicationModuleListener`, `@Async`, schedulers | Workers can execute after the test method returns |
| **External resources** | Brokers, Redis, HTTP sandboxes, files | DB rollback does not undo external side effects |

In this chapter we focus on the database, yet **proper fixture design accounts for all related state**. For example, a test creates a reservation and emits `StockReserved`; Fulfillment may insert a `picking_task` in its own transaction. Cleaning up two Inventory tables is insufficient if `picking_task` remains behind and a consumer later reuses an ID.

### 3.1. State Can Hide Inside Assertions

```java
// Anti-pattern: failing to scope the counted rows.
assertThat(
    jdbc.queryForObject(
        "SELECT count(*) FROM stock_reservation",
        Integer.class
    )
).isEqualTo(1);
```

When another test has its own reservation in the same schema, a table-wide count exceeds `1` even when the use case under test worked properly.

Assert on **records owned by the scenario**:

```java
Integer rows = jdbc.queryForObject(
    "SELECT count(*) FROM stock_reservation WHERE request_id = ?",
    Integer.class, requestId
);
assertThat(rows).isEqualTo(1);
```

Filtering by `requestId` is part of isolation, not merely an SQL syntax detail.

## 4. Classic Order-Dependent Anti-Patterns

### 4.1. Test B Consumes Data Created by Test A

```java
// ANTI-PATTERN: two test methods implicitly depend on order.
@Test
void createStock() {
    jdbc.update(
        "INSERT INTO inventory_stock(sku, available) VALUES (?, ?)",
        "SKU-1", 5
    );
}

@Test
void reserveStock() {
    inventory.reserve(new ReserveStock(
        "SKU-1", 2, UUID.randomUUID()
    ));
    // This test never creates SKU-1 itself.
}
```

JUnit does not guarantee `createStock()` runs before `reserveStock()`. Even if forced into order, both tests have lost independence.

**Fix:** `reserveStock()` seeds its own stock of `5` in `Given` before invoking the API. `createStock()` can exist as a standalone test for SKU creation, never as hidden setup for another test.

### 4.2. Using `@TestMethodOrder` to Mask State Leaks

```java
@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
class OrderWorkflowTests {

    @Test
    @Order(1)
    void create() {}

    @Test
    @Order(2)
    void pay() {}

    @Test
    @Order(3)
    void cancel() {}
}
```

If this represents **one single workflow**, write **one test** running create → pay → cancel and asserting each milestone. If these are three independent business commands, give each test its own `Given`.

`@TestMethodOrder` has deliberate uses, yet should never serve as the default crutch to keep a CRUD suite green.

### 4.3. Data Seeded in `@BeforeAll`

```java
@BeforeAll
static void seedOnce() {
    // Create one record shared across all test methods.
}
```

If the first test updates or deletes the record, the second test observes altered state. Furthermore, `@BeforeAll` does not execute inside each test method's test-managed transaction.

If genuinely immutable shared reference data exists, enforce that **no test ever mutates it** and isolate schemas/databases appropriately. Mutable scenario records belong in `@BeforeEach`, per-test fixtures, or dedicated databases.

### 4.4. Asserting Auto-Increment / Sequence IDs

```java
// Anti-pattern.
assertThat(order.getId()).isEqualTo(1L);
```

In PostgreSQL, `nextval()` does not roll back when rows roll back. A rolled-back insert test still advances the sequence. Asserting `id=1` easily breaks when run after another test.

Assert that an ID **is present, well-formed, and linked to the right business data**, or pass explicit IDs when the domain contract allows:

```java
assertThat(order.getId()).isNotNull();
assertThat(order.getRequestId()).isEqualTo(requestId);
```

### 4.5. Reading the System Clock Uncontrolled

```java
// Anti-pattern when exact timestamp matters.
assertThat(reservation.getExpiresAt())
    .isEqualTo(Instant.now().plusSeconds(900));
```

Two `Instant.now()` calls never read the exact same instant; timezones, CI load, and scheduler jitter cause flaky failures. Inject `Clock` and fix time whenever testing expirations, deadlines, or schedules.

### 4.6. `DELETE FROM table` on a Shared Database

```sql
DELETE FROM stock_reservation;
DELETE FROM inventory_stock;
```

This script is safe only on a **dedicated test database/schema or an exclusively locked sequential suite**. If another test uses the same tables concurrently, the script wipes its fixtures. Having cleanup does not equal having isolation.

## 5. Designing Fixtures as a Given–When–Then Contract

A solid fixture answers:

1. **Which data must exist?** E.g., `SKU-A` has `5` available.
2. **Who owns the data?** `inventory` owns stock; `ordering` owns orders.
3. **Which data must deliberately be absent?** No reservation exists yet for the tested `requestId`.
4. **What does the test change?** Reserves `2`, or tries to reserve `6` when only `5` exist.
5. **Where are outcomes measured?** Post-commit DB state, event publication, or API responses.
6. **Who cleans up?** Test rollback, ID-scoped cleanup, dedicated schema/DB, or environment teardown.

Example **scenario table**:

| Test case | Given | When | Then |
| --- | --- | --- | --- |
| Successful reservation | `SKU-X` has `available=5`, no request `R` | `reserve(X,2,R)` | Stock `3`, exactly 1 reservation `R` |
| Insufficient stock | `SKU-Y` has `available=1` | `reserve(Y,2,R)` | Business error; stock remains `1`, no reservation `R` |
| Duplicate request | `R` already processed inside **this test's own fixture** | Resend `R` | Per idempotency contract, never deduct stock twice |
| DB failure after decrement | Stock `5`, controlled insert fault | Reserve fails | Stock rolls back to `5` |
| Contention for last unit | One SKU with committed `available=1` | Two threads reserve `1` | At most one succeeds, no oversell |

The “duplicate request” test **must create the already-processed state for `R` inside its own `Given`**, never relying on a prior happy-path ordering test to have run first.

### 5.1. A Test Data Builder Is Not a Pre-Populated Database

An `InventoryFixture` or `OrderBuilder` should express data cleanly:

```java
fixture.stockAvailable(5);
fixture.activeReservation("SKU-A", requestId);
fixture.orderPendingPayment(customerId);
```

Method names must reflect **the actual rows created** and invariants preserved. Never write “magic” helpers that silently populate 15 tables or emit events so test readers cannot tell what `Given` actually contains.

### 5.2. Reference Data Differs from Scenario Data

There are two classes of data:

- **Nearly immutable reference data:** country catalogs, currency codes, standard status tables, system settings. Can be seeded via migrations or shared setup under a strict policy.
- **Scenario data:** orders, reservations, stock, payment requests, test customers. Should be created per test because use cases mutate or delete them.

Never turn a mutable order or reservation into “shared reference data.”

## 6. Running Example: Inventory Reserving Stock for Ordering

The Spring Modulith application has structure:

```text
com/example/shop/
├── ShopApplication.java
├── inventory/
│   ├── reservations/
│   │   ├── package-info.java
│   │   ├── InventoryReservations.java
│   │   ├── ReserveStock.java
│   │   └── ReservationReceipt.java
│   ├── events/
│   │   ├── package-info.java
│   │   └── StockReserved.java
│   └── internal/
│       ├── StockReservationService.java
│       └── persistence/
│           ├── StockRow.java
│           ├── StockJpaRepository.java
│           ├── ReservationRow.java
│           └── ReservationRepository.java
├── ordering/
│   ├── package-info.java
│   └── internal/PlaceOrderService.java
└── fulfillment/
    ├── package-info.java
    └── internal/StockReservedListener.java
```

`inventory` is the **owner** of stock and reservations. `ordering` only invokes Inventory's public API and never updates `inventory_stock` directly. `fulfillment` listens to published events and owns its picking data.

```mermaid
flowchart LR
    O["ordering"] -->|"reserve(command)"| A["inventory::reservations"]
    A --> I["Inventory internal<br/>service + repository"]
    I --> DB[("inventory_stock<br/>stock_reservation")]
    I -.->|"publish"| E["inventory::events<br/>StockReserved"]
    F["fulfillment listener"] -->|"event DTO"| E
```

### 6.1. Schema from Migrations

PostgreSQL example:

```sql
CREATE TABLE inventory_stock (
    sku VARCHAR(80) PRIMARY KEY,
    available INTEGER NOT NULL,
    CONSTRAINT ck_stock_nonnegative CHECK (available >= 0)
);

CREATE TABLE stock_reservation (
    reservation_id UUID PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE,
    sku VARCHAR(80) NOT NULL
        REFERENCES inventory_stock(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
```

This is a **minimal schema for teaching fixtures**; production may require statuses, expirations, warehouses/tenants, a ledger, and release logic. In tests, construct schemas from **production migrations** (Flyway/Liquibase), never letting Hibernate `create-drop` build a divergent schema that keeps tests green despite broken migrations.

### 6.2. Module API Contract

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
            throw new IllegalArgumentException("Invalid reservation command");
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

Our tests will invoke `InventoryReservations` rather than calling `ReservationRepository` directly as the use case path. `JdbcTemplate` in **the owning module's test code** seeds/inspects postconditions—it does not authorize production Ordering to write to Inventory tables.

### 6.3. Implementation Assumptions

Assume the service:

1. Executes an `UPDATE inventory_stock ... WHERE available >= :quantity`.
2. Throws `InsufficientStock` if fewer than one row updated.
3. Creates a reservation linked to `requestId`.
4. Saves the reservation in **the same transaction** as the stock decrement.
5. On success, can emit `StockReserved` per contract.

Lot-level inventory or durable event publication lies outside this fixture example and needs dedicated tests. What matters here is that each test **constructs its own preconditions** before calling the API.

## 7. An Understandable, Reproducible SQL Fixture

For a **database/schema dedicated to one sequential test class**, you can use:

```sql
-- src/test/resources/fixtures/inventory/stock-five.sql
-- Use only in an isolated test schema; do not use on a shared DB running in parallel.
DELETE FROM stock_reservation;
DELETE FROM inventory_stock;

INSERT INTO inventory_stock(sku, available)
VALUES ('SKU-FIVE', 5);
```

Strengths:

- Explicit column list, independent of physical column order.
- Meaningful domain value (`available=5`).
- Deletes child table before parent table to respect foreign keys.
- Gives the test clear preconditions on **every single run**.

Yet there is a **strict prerequisite**: no other test is touching those tables in that schema. Whole-table `DELETE` is **unsafe** when two `@ApplicationModuleTest` classes share a datasource/schema concurrently.

### 7.1. Using `@Sql` Per Test Method

```java
@ApplicationModuleTest
@Sql(
    scripts = "/fixtures/inventory/stock-five.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
class InventoryWithSqlTests {

    @Test
    void reservesTwoUnits() {
        // Fixture runs for this test before the method executes.
    }

    @Test
    void rejectsTooLargeRequest() {
        // Fixture runs again for this test.
    }
}
```

Imports: `org.springframework.modulith.test.ApplicationModuleTest`, `org.springframework.test.context.jdbc.Sql`, `org.junit.jupiter.api.Test`.

`BEFORE_TEST_METHOD` runs the seed before every test method, not once for the whole class. Still, **true isolation** requires verifying transaction modes and side effects/commits from prior tests. If `@Sql` joins an active transaction, it can roll back with it; if the test has no outer transaction, the script commits per configuration.

### 7.2. Should You Use `@Sql AFTER_TEST_METHOD`?

You can declare a post-test cleanup script:

```java
@Sql(
    scripts = "/fixtures/inventory/cleanup.sql",
    executionPhase = Sql.ExecutionPhase.AFTER_TEST_METHOD
)
```

Two caveats apply:

1. Inside a test-managed transaction, which transaction cleanup joins depends on config; the cleanup might roll back along with the test transaction.
2. With asynchronous event listeners, post-method cleanup **does not mean consumers have finished**.

To clean up **committed data** (including `REQUIRES_NEW`), use a cleanup mechanism with its own committing transaction and wait for related async tasks to finish. Never assume `AFTER_TEST_METHOD` fixes all state leaks automatically.

### 7.3. Never Hide Fixture Collisions with `ON CONFLICT DO NOTHING`

```sql
-- Can mask collision errors if used carelessly.
INSERT INTO inventory_stock(sku, available)
VALUES ('SKU-FIVE', 5)
ON CONFLICT (sku) DO NOTHING;
```

If a row remains from an earlier test with `available=2`, `DO NOTHING` leaves `2` intact; the test thinks it seeded `5` when it did not. Use upserts only when **intended semantics are explicit**, and assert state after seeding.

## 8. Per-Test Fixture Builders Without Whole-Table Deletes

A flexible solution for tests that may run in parallel is **allocating scenario-specific identifiers**. Instead of wiping every row, each test creates a fresh SKU and cleans up only that SKU.

### 8.1. Simple Helper Using `JdbcTemplate`

```java
// src/test/java/com/example/shop/inventory/InventoryFixture.java
package com.example.shop.inventory;

import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;

final class InventoryFixture {

    private final JdbcTemplate jdbc;
    private final List<String> ownedSkus = new ArrayList<>();

    InventoryFixture(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    String stockWithAvailable(int available) {
        if (available < 0) {
            throw new IllegalArgumentException("available < 0");
        }
        String sku = "IT-" + UUID.randomUUID();
        jdbc.update(
            "INSERT INTO inventory_stock(sku, available) VALUES (?, ?)",
            sku, available
        );
        ownedSkus.add(sku);
        return sku;
    }

    int available(String sku) {
        Integer value = jdbc.queryForObject(
            "SELECT available FROM inventory_stock WHERE sku = ?",
            Integer.class, sku
        );
        return value;
    }

    int reservationCount(UUID requestId) {
        Integer value = jdbc.queryForObject(
            "SELECT count(*) FROM stock_reservation WHERE request_id = ?",
            Integer.class, requestId
        );
        return value;
    }

    void cleanup() {
        for (String sku : ownedSkus) {
            jdbc.update(
                "DELETE FROM stock_reservation WHERE sku = ?", sku
            );
            jdbc.update(
                "DELETE FROM inventory_stock WHERE sku = ?", sku
            );
        }
        ownedSkus.clear();
    }
}
```

Each helper instance tracks only SKUs created by **that test**. Never use a `static List<String> ownedSkus` across concurrent tests, or one test can delete another test's IDs.

**Helper limitations:** It does not yet account for event consumers writing dependent tables, independent transactions, or killed test processes. For those integration tests, add cleanup by `reservationId` or assign dedicated databases/schemas per workflow.

### 8.2. Practical Order-Independent Tests

```java
// src/test/java/com/example/shop/inventory/InventoryOrderIndependentTests.java
package com.example.shop.inventory;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.example.shop.inventory.reservations.InventoryReservations;
import com.example.shop.inventory.reservations.ReserveStock;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class InventoryOrderIndependentTests {

    @Autowired InventoryReservations inventory;
    @Autowired JdbcTemplate jdbc;

    private InventoryFixture fixture;

    @BeforeEach
    void createFixtureOwner() {
        fixture = new InventoryFixture(jdbc);
    }

    @AfterEach
    void cleanupFixtureOwner() {
        fixture.cleanup();
    }

    @Test
    void reservesTwoUnits() {
        String sku = fixture.stockWithAvailable(5);
        UUID requestId = UUID.randomUUID();

        var receipt = inventory.reserve(
            new ReserveStock(sku, 2, requestId)
        );

        assertThat(receipt.reservationId()).isNotNull();
        assertThat(fixture.available(sku)).isEqualTo(3);
        assertThat(fixture.reservationCount(requestId)).isEqualTo(1);
    }

    @Test
    void rejectsInsufficientStockWithoutChangingDatabase() {
        String sku = fixture.stockWithAvailable(1);
        UUID requestId = UUID.randomUUID();

        assertThatThrownBy(() -> inventory.reserve(
            new ReserveStock(sku, 2, requestId)
        )).isInstanceOf(IllegalStateException.class);

        assertThat(fixture.available(sku)).isEqualTo(1);
        assertThat(fixture.reservationCount(requestId)).isZero();
    }
}
```

Conditions for these two tests to be meaningful:

- Migrations created the schema and `InventoryReservations` has a real transactional implementation.
- Shortage error in the implementation is `IllegalStateException` or a subtype; production should define a public domain exception and test that exact type.
- No `@Transactional` on the test class, because these methods observe committed or rolled-back state **managed by the service** once the call returns.
- `@BeforeEach` creates a fresh helper per test; JUnit Jupiter's default test instance lifecycle is also per-method unless altered.
- `@AfterEach` cleans up only the created SKU, deleting child rows before parent rows.
- No consumer/scheduler continues writing for that SKU after cleanup; otherwise tighten isolation or await completion.

These two tests can run in any order and avoid **data-key collisions**, though full parallel safety still depends on overall infrastructure and lifecycle configuration rather than the helper alone.

### 8.3. Why Is Reading the DB with JDBC Acceptable in Tests?

In production, Ordering must not touch Inventory tables; it calls only the public API. Yet in **the owning module Inventory's tests**, `JdbcTemplate` is test infrastructure for seeding and reading postconditions—not a cross-module business dependency.

If a test merely called `ReservationRepository.save(...)`, it would skip `InventoryReservations.reserve(...)` logic. Calling the public API and verifying postconditions via SQL directly serves module-boundary testing.

## 9. Generating Test IDs: Stable Expectations Without Hardcoding Every Value

Two seemingly conflicting goals arise:

- When inspecting logs/failures, IDs should trace cleanly back to a scenario.
- When running repeatedly and in parallel against a shared DB, two tests must never collide on primary keys.

The solution is **decoupling generated test identifiers from expected invariants**.

### 9.1. UUIDs for Scenario Data

```java
UUID requestId = UUID.randomUUID();
String sku = "IT-" + UUID.randomUUID();
```

Actual ID values vary per run while assertions remain deterministic:

```java
assertThat(fixture.reservationCount(requestId)).isEqualTo(1);
```

There is no need to know the UUID value before the test starts.

### 9.2. Fixed UUIDs When a Test Verifies Specific Values

A serialization or migration test may need:

```java
UUID requestId = UUID.fromString(
    "00000000-0000-0000-0000-000000000123"
);
```

Fixed IDs work cleanly **in dedicated databases/schemas**, yet collide if two jobs share a DB. Never pick fixed IDs for “determinism” while forgetting data exclusivity.

### 9.3. Sequences and `IDENTITY`

Never assert that auto-increment IDs start at `1` or increment contiguously. In PostgreSQL, `nextval()` does not roll back like data rows. After a rolled-back test or failed insert, sequences still advance. Assert that IDs are non-null, unique where required, and linked to the request/business key.

### 9.4. Seeded Randomness for Large Datasets

For property-based tests or generators creating 1,000 rows, log the `seed` in failure messages so datasets reproduce:

```java
long seed = 20261126L;
Random random = new Random(seed);
```

**Never** use randomness to decide assertion outcomes and leave tests “to luck.” When tests run in parallel, give each test its own generator instance rather than sharing a mutable `Random` whose call sequence varies with scheduling.

## 10. Time Is Part of the Fixture

For reservation expirations, payment deadlines, or delivery schedules, input data includes **current time**. Injecting `Clock` keeps tests independent of execution order and CI speed.

### 10.1. Production Service Accepting `Clock`

```java
@Service
class ReservationExpiryPolicy {

    private final Clock clock;

    ReservationExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    Instant expiresAt() {
        return clock.instant().plus(Duration.ofMinutes(15));
    }
}
```

Imports: `java.time.Clock`, `java.time.Instant`, `java.time.Duration`, `org.springframework.stereotype.Service`. Production configuration must expose an explicit `Clock` bean, e.g., `Clock.systemUTC()`, in the proper infrastructure module/config.

### 10.2. Tests Using a Fixed Time

```java
@TestConfiguration
static class FixedClockTestConfig {

    @Bean
    @Primary
    Clock fixedClock() {
        return Clock.fixed(
            Instant.parse("2026-01-15T10:00:00Z"),
            ZoneOffset.UTC
        );
    }
}
```

Register `@Import(FixedClockTestConfig.class)` on the test class needing it. Required imports: `org.springframework.boot.test.context.TestConfiguration`, `org.springframework.context.annotation.Bean`, `org.springframework.context.annotation.Primary`, `org.springframework.context.annotation.Import`, `java.time.Clock`, `java.time.Instant`, `java.time.ZoneOffset`.

An assertion:

```java
assertThat(policy.expiresAt()).isEqualTo(
    Instant.parse("2026-01-15T10:15:00Z")
);
```

This is an **excerpt**; applying it requires production beans, a test class, and proper `@Autowired` wiring.

### 10.3. Avoid Shared Mutable Clock Beans

If a `MutableClock` sits in a Spring singleton and Test A sets `10:00` while Test B sets `11:00`, both tests collide even if they never touch the same DB table. Prefer:

- Immutable `Clock.fixed` within a stable test context.
- Pure Java policy/service instances with per-test `Clock` in unit tests.
- Context or resource isolation when different tests must mutate clocks.
- Serializing/restoring state when necessary, without abusing global mutable context state.

Never share one global fake clock and expect DB `@Rollback` to reset JVM state.

## 11. Test Lifecycle: `@BeforeEach`, `@AfterEach`, and Spring Callbacks

With JUnit Jupiter, structure each test as:

```java
@BeforeEach
void setUp() {
    // Create a fresh fixture owner and seed required preconditions.
}

@Test
void scenario() {
    // When the test begins, Given is already established.
}

@AfterEach
void tearDown() {
    // Clean up resources owned by this scenario.
}
```

When Spring Test manages a transaction:

- `@BeforeEach` and `@AfterEach` typically run **inside the test transaction**.
- `@BeforeTransaction` runs **before** the test transaction opens.
- `@AfterTransaction` runs **after** the test transaction finishes.
- `@BeforeAll` does not belong to individual test transactions.

### 11.1. When Is Rollback Sufficient Cleanup?

```java
@ApplicationModuleTest
@Transactional
class InventoryTransactionalTests {

    @Test
    void storesReservationThenRollsBack() {
        // Seed and reserve both join the test transaction.
    }
}
```

If **all** fixtures and mutations participate in the test-managed transaction, default rollback cleans them up. Yet if the service invokes `REQUIRES_NEW`, spawns another worker, or sends external messages, those side effects persist.

**Never conclude** this test proved production services commit/roll back cleanly on their own. A `REQUIRED` service may simply join the test transaction without committing before returning.

### 11.2. Using `@BeforeTransaction`/`@AfterTransaction` Intentionally

To verify rollback restores the DB to a **committed baseline**:

```java
@ApplicationModuleTest
@Transactional
class InventoryRollbackStateTests {

    @BeforeTransaction
    void seedCommittedBaseline() {
        // Seed data outside the test transaction.
    }

    @Test
    void performsWorkInsideTransaction() {
        // Mutate state without committing.
    }

    @AfterTransaction
    void verifiesAndCleansBaseline() {
        // Inspect post-rollback state, then clean up committed fixtures.
    }
}
```

This is a lifecycle skeleton; add concrete fixtures, API calls, and assertions. Never seed in `@BeforeEach` and expect `@AfterTransaction` to still see those rows: fixtures inside the test transaction normally roll back too.

### 11.3. `@TestInstance(PER_CLASS)` and Mutable Test Fields

JUnit Jupiter creates a fresh test instance per method by default. Switching to `@TestInstance(PER_CLASS)` shares mutable fields across methods, inviting races or order dependencies under parallel execution. Use `PER_CLASS` only with clear justification and strict state isolation/resets.

## 12. `@Sql` Modes, Rollback, and Committed Data

Spring Test `@Sql` can run scripts in different ways; never treat all of them as “temporary seeds that always roll back.”

| Seeding approach | Visibility | Cleaned by test rollback? |
| --- | --- | --- |
| `@Sql` joining test transaction | Same-transaction threads see data; other threads may not | Yes, unless committed elsewhere |
| `@SqlConfig(transactionMode=ISOLATED)` | Fixture commits independently per configuration | **No**, requires explicit cleanup |
| `JdbcTemplate` in non-transactional test | Usually auto-commits per statement | **No**, requires cleanup |
| `@BeforeTransaction` JDBC seed | Normally committed prior to test transaction | **No**, requires cleanup |
| `@Transactional(REQUIRES_NEW)` service | Inner transaction can commit independently | **No** via outer rollback |
| `RANDOM_PORT` HTTP request | Server thread manages its own transactions | **No** via JUnit-thread rollback |

### 12.1. Concurrency Fixtures Must Commit First

A concurrency test spawning two threads to reserve stock needs an `available=1` SKU that **both threads can see**. If seeded inside an uncommitted test-managed transaction, worker threads report SKU not found. The test then fails from fixture visibility rather than proving a concurrency bug.

### 12.2. Fixture Setup Should Not Trigger Unintended Business Events

If you need an existing reservation, calling `InventoryReservations.reserve(...)` to seed it can:

- Actually decrement stock.
- Publish `StockReserved`.
- Trigger Fulfillment listeners.
- Write to the event registry.

That may be **desirable** when testing a full workflow. Yet for a “request already exists and must retry” test, seeding state via test infrastructure (SQL or builders) avoids firing side effects outside `Given`.

State the intent explicitly: **API-based fixtures** to uphold cross-module invariants, or **SQL-based fixtures** to construct a known state without firing business side effects? Both are valid in the right context.

## 13. PostgreSQL/Testcontainers: Isolating Environments for Reliable Fixtures

Even a well-crafted fixture loses independence if every test runs on a long-lived database holding leftovers from prior runs. Therefore, high-risk database/module tests should run against a **lifecycle-controlled test database**.

### 13.1. `@ApplicationModuleTest` Skeleton with PostgreSQL

```java
package com.example.shop.inventory;

import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@ApplicationModuleTest
class InventoryPostgresFixtureTests {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    // Add @Test and @Autowired service, JdbcTemplate, fixtures.
}
```

This is a **connection skeleton** without assertions yet. `@ServiceConnection` requires Spring Boot Testcontainers integration (e.g., 3.1+) and compatible dependencies. Tests need the PostgreSQL JDBC driver, Testcontainers PostgreSQL/JUnit Jupiter, a container runtime, Spring Modulith test starter, and configured migrations.

`postgres:16-alpine` is an illustrative major version. If production uses another PostgreSQL version or extensions, match them in tests covering transactions, locking, indexes, and SQL dialects.

### 13.2. Testcontainers Does Not Create Business Schemas Automatically

A fresh database has neither `inventory_stock` nor `stock_reservation`. With Flyway/JPA, illustrative test configuration is:

```properties
spring.flyway.enabled=true
spring.flyway.locations=classpath:db/migration
spring.jpa.hibernate.ddl-auto=validate
```

When using Flyway, production migrations must build the schema before fixtures/tests run. Hibernate `validate` catches certain mapping drifts yet **does not verify all unique/check constraints or indexes**. Never use `ddl-auto=create-drop` to create a test-only schema differing from production just so CRUD tests pass.

### 13.3. One Container Does Not Equal One Database Per Test

`static @Container` is shared by methods within a test class. If methods execute concurrently, they still contend on the same tables and fixtures.

Strategies:

| Isolation level | Implementation | Caveats |
| --- | --- | --- |
| Container per class | Each class gets its own physical DB | Ensure Spring context cache does not retain datasources to stopped containers |
| Shared container, schema per class/suite | Cuts startup cost | Point Flyway, JPA, and native SQL to the exact same schema |
| Shared DB, SKU/request ID per method | Fast | Every query, cleanup, and listener must filter by namespace |
| Sequential suite on dedicated DB | Suits whole-table reset scripts | Never share with other forks/CI jobs |

Testcontainers reduces leftover state from prior builds, yet **only an explicit isolation policy** prevents test fixtures from colliding under parallel runs.

### 13.4. Watch Out for Spring Test Context Caching

Spring caches `ApplicationContext` across classes with matching configs. If Class A finishes and stops its static container while Class B reuses the cached context, the datasource points at a dead container.

Therefore:

- Align container lifecycle with context lifecycle.
- With a suite/JVM-wide singleton container, keep it alive throughout and isolate data state.
- With per-class containers, scope contexts/caches so dead connections are never reused.
- Never use `@DirtiesContext` as table cleanup: it resets contexts, **not database rows**.

That is why you must run **multi-class suites**, not just isolated single classes.

## 14. Testing Production Transactions Without Creating Order Dependencies

In `InventoryOrderIndependentTests`, the test class **omits** `@Transactional`. Calling `inventory.reserve(...)` through the Spring proxy lets the `@Transactional(REQUIRED)` service open/commit its own transaction, and subsequent JDBC queries observe committed state.

### 14.1. Why Do You Need Both Rollback Tests and Commit Tests?

| Test style | Primary goal | Remaining state after test |
| --- | --- | --- |
| `@Transactional` on test | Test DB logic in-tx and roll back to clean up | Usually zero same-transaction changes remain |
| No `@Transactional` on test | Verify service commits/rolls back properly on its own | Committed changes may remain |
| `TestTransaction.end()` after `flagForCommit()` | Inspect state after intentional test-tx commit | Committed portion cannot roll back at test end |
| `RANDOM_PORT` HTTP integration | Verify real server-side transactions | Server-committed state may remain |

**Never** slap `@Transactional` onto every test merely to achieve order independence. Doing so hides `AFTER_COMMIT`, commit-time errors, and broken production transaction boundaries.

### 14.2. Testing Service Rollback on Mid-Operation Failures

Scenario:

```text
Given:
  SKU-X.available = 5
  requestId R does not exist yet

When:
  service decrements stock by 2
  INSERT stock_reservation intentionally throws
  service transaction finishes with rollback

Then:
  SKU-X.available = 5
  no invalid new reservation exists
```

Tests must:

1. Seed `SKU-X` using a **committed** fixture.
2. Induce the failure **after decrementing stock**, not before entering the service.
3. Call the real Spring bean through its proxy.
4. Let the failed transaction conclude.
5. Re-read the DB via a fresh connection/transaction.
6. Clean up `SKU-X` by namespace or destroy the dedicated schema.

On PostgreSQL SQL errors, the active transaction enters an aborted state until rolled back. Never keep `SELECT`ing inside the aborted transaction and conclude the database is broken.

### 14.3. When Request ID Already Exists

An idempotency test must **create its own already-processed request** inside `Given`:

```java
String sku = fixture.stockWithAvailable(5);
UUID requestId = UUID.randomUUID();

var first = inventory.reserve(
    new ReserveStock(sku, 2, requestId)
);

// The test's Act is the second call with the same requestId.
// The idempotency contract may return the prior receipt or a meaningful error;
// verify against the defined production semantics.
```

Never depend on `reservesTwoUnits()` to “prepare” a request for another test. If the service relies solely on `UNIQUE(request_id)` and rejects duplicates, test that exact policy rather than assuming idempotent replay is implemented.

## 15. Post-Migration Data: Schemas and Fixtures Have Two Lifecycles

A schema upgrade test may initialize an old version, seed legacy rows, and apply the new migration. That is **one self-contained scenario**, never a chain of three mutually dependent tests.

### 15.1. Anti-Pattern: Three Tests Sharing One Database Version

```text
Test A: migrate V1
Test B: seed legacy reservation
Test C: migrate V2 and assert
```

If the runner reorders tests, Test C runs without `V1` or Test B inserts into the new schema. Never use JUnit method ordering to stitch together steps of **a single upgrade workflow**.

### 15.2. Combine into One Controlled Upgrade Test

```text
Single upgrade test:
  1. Provision a fresh PostgreSQL database.
  2. Migrate up to V1.
  3. Seed valid data matching V1 schema, COMMIT.
  4. Apply remaining migrations through V2.
  5. Assert legacy data remains intact + new schema is valid.
  6. Tear down the provisioned database or schema.
```

All steps belong to **one test scenario**; no prior test needs to run first. With Flyway, set `target("1")` in an isolated harness, then run a second Flyway pass to latest on **the same temporary test database**.

### 15.3. Never Mix Reference Data and Migrations Carelessly

If migrations insert `currency_codes` or standard statuses as required reference data, fixtures must not wipe that table and expect modules to work. Conversely, migrations must not insert millions of orders or reservations purely as test data.

A clean separation:

```text
Migrations / reference seeds:
  schemas, constraints, required versioned reference codes.

Per-test fixtures:
  scenario-specific products/stock/orders/payments/reservations.

Integration environment:
  event registry, broker topics, and suite/job-scoped configuration.
```

### 15.4. Prefer Business-Realistic Data Over “Just Enough Stock”

When testing Orders with monetary totals, craft consistent currencies, quantities, price snapshots, payment statuses, and timestamps. Meaningless dummy values added just to appease constraints can mask real processing regressions.

Example preconditions:

```text
Product SKU-P:
  listedPrice = 250_000 VND
  available = 5
  status = ON_SALE

Order request:
  sku = SKU-P
  quantity = 2
  expectedSubtotal = 500_000 VND
```

If an Inventory test does not care about pricing, **do not** seed Payment/Price tables just to look “complete”; keep fixtures minimal while faithfully representing the invariant under test.

## 16. Designing Cross-Module Data Without Exposing Repositories

When Ordering needs to place an order and reserve stock, `ordering` must not inject `inventory.internal.StockJpaRepository` even for setup convenience. Module boundaries and test fixtures are separate concerns.

### 16.1. Publish Module Contracts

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

With this design, Ordering calls `InventoryReservations.reserve(...)` and never imports internal entities or repositories.

### 16.2. Verify Architecture

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void moduleDependenciesStayValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` detects dependency cycles, access to closed-module internals, and dependencies violating `allowedDependencies`. It **does not**:

- Create or reset fixtures.
- Inspect every cross-module SQL string.
- Prove transactions committed or rolled back properly.
- Guarantee event consumers finished.
- Catch order dependencies among test methods.

Therefore, run **architecture tests and data tests** together. Data tests can pass even while a module violates repository ownership.

### 16.3. `@ApplicationModuleTest` with Direct Dependencies

Example:

```java
package com.example.shop.ordering;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderingInventoryIntegrationTests {

    @Test
    void placingOrderUsesInventoryContract() {
        // Given: Inventory and Ordering fixtures for this scenario.
        // When: invoke Ordering's place-order API.
        // Then: order + reservation reach valid states, no oversell.
    }
}
```

This is a **design skeleton** without runnable assertions yet. `DIRECT_DEPENDENCIES` bootstraps the module and its declared direct dependencies without **automatically splitting databases**. `STANDALONE` suits testing Inventory alone; `ALL_DEPENDENCIES` is reserved for cases genuinely needing transitive dependencies.

### 16.4. Test Fixtures Are Not Production APIs

In an integration test, a test helper may seed Inventory tables to prepare an Ordering use case, provided **strict test scoping** keeps it out of production imports:

- Place helpers in the test source set; never publish them as module APIs.
- Respect owner invariants; never insert invalid `stock_reservation` rows.
- Invoke **Ordering's API** in the `When` step.
- Postcondition SQL queries are allowed if scoped to the scenario's request ID.

Never weaken production design by letting Ordering update `inventory_stock` directly just to simplify test setup.

## 17. Event Tests: Never Let an Earlier Test's Consumer Affect Later Tests

Suppose Inventory publishes `StockReserved` and Fulfillment creates a `picking_task` upon handling it.

```java
// inventory/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.inventory.events;
```

```java
// inventory/events/StockReserved.java
package com.example.shop.inventory.events;

import java.util.UUID;

public record StockReserved(
    UUID reservationId,
    String sku,
    int quantity
) {}
```

```java
// fulfillment/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::events"
)
package com.example.shop.fulfillment;
```

Fulfillment may use `@ApplicationModuleListener` with transactional/asynchronous semantics per Spring Modulith version and configuration. A producer test inspecting only `PublishedEvents` **does not prove** Fulfillment's listener processed the event successfully.

### 17.1. Publication, Commit, and Consumption Are Three Distinct Checkpoints

| Checkpoint | Appropriate assertion | Conclusion not yet proven |
| --- | --- | --- |
| Event published | `PublishedEvents` contains matching payload | DB committed |
| Producer tx committed | DB query after service call returns | Listener finished |
| Consumer finished | `picking_task` exists with matching reservation ID | All other consumers succeeded too |

When a test carries test-level `@Transactional` with default rollback, events publish yet `AFTER_COMMIT` callbacks never fire. When testing consumers, let the producer **truly commit** and arrange proper cleanup.

### 17.2. Using `PublishedEvents` in Module Tests

Excerpt example:

```java
@Autowired PublishedEvents events;

@Test
void publishesEventForCurrentRequestOnly() {
    String sku = fixture.stockWithAvailable(5);
    UUID requestId = UUID.randomUUID();

    var receipt = inventory.reserve(
        new ReserveStock(sku, 2, requestId)
    );

    var matches = events.ofType(StockReserved.class)
        .matching(event ->
            event.reservationId().equals(receipt.reservationId())
                && event.sku().equals(sku)
                && event.quantity() == 2
        );

    assertThat(matches).hasSize(1);
}
```

Import `org.springframework.modulith.test.PublishedEvents` along with matching event/AssertJ types inside a test class with `fixture` and `inventory` injected. Filtering APIs can vary across dependency versions; the goal is asserting **events belonging to the exact scenario** instead of counting every event across the entire context.

### 17.3. Consumer Integration Tests Must Await Conditions

When a listener runs asynchronously, tests should:

1. Create distinct stock and request IDs.
2. Invoke the producer service and let the transaction commit.
3. Wait until `picking_task` contains the matching `reservationId`.
4. Assert payload/quantity values.
5. Replay the event if testing idempotency.
6. Clean up only after all participating workers finish.

Awaitility skeleton example (if your project includes the dependency):

```java
await().atMost(Duration.ofSeconds(5)).untilAsserted(() -> {
    Integer count = jdbc.queryForObject(
        "SELECT count(*) FROM picking_task WHERE reservation_id = ?",
        Integer.class, receipt.reservationId()
    );
    assertThat(count).isEqualTo(1);
});
```

Import `org.awaitility.Awaitility.await` and `java.time.Duration`. This is an **excerpt**, not a runnable test without Fulfillment and consumer DB setup. Avoid fixed `Thread.sleep(1000)` calls, which fluctuate across fast and slow CI runners.

### 17.4. The Event Publication Registry Can Retain State Across Tests

When configuring persistence for Spring Modulith's Event Publication Registry:

- Tests intentionally failing consumers leave incomplete publications behind.
- Startup resubmission/retries in a later context may pick up old publications.
- Isolate registry data by database/schema or clean up by publication/scenario ID.
- Never hardcode registry table names blindly: they depend on persistence module and version.
- Make consumers idempotent so redeliveries never duplicate side effects.

**Never rely on producer rollback to erase all publications and consumer rows**, since exact behavior depends on how the registry and listeners commit.

## 18. Parallel Tests Differ from Concurrency Tests

An independent test must never collide with **another test**. A concurrency test **deliberately** races two workers on the same business key to verify race handling.

### 18.1. Two Axes of Isolation

```mermaid
flowchart TD
    S["Test scenario A<br/>dedicated database/namespace"] --> W1["Worker 1"]
    S --> W2["Worker 2"]
    W1 --> K["Same SKU-LAST-UNIT"]
    W2 --> K
    X["Test scenario B<br/>different database/namespace"] --> Y["B's own SKU"]
```

Between scenarios A and B, isolate strictly. **Inside scenario A**, both workers share the exact same SKU to test genuine contention.

### 18.2. A Concurrency Test with Its Own Given

```java
@Test
void onlyOneCallerReservesLastUnit() throws Exception {
    InventoryFixture fixture = new InventoryFixture(jdbc);
    String sku = fixture.stockWithAvailable(1); // Committed before workers start.

    var pool = Executors.newFixedThreadPool(2);
    var ready = new CountDownLatch(2);
    var start = new CountDownLatch(1);

    Callable<Boolean> attempt = () -> {
        ready.countDown();
        if (!start.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Worker did not start");
        }
        try {
            inventory.reserve(
                new ReserveStock(sku, 1, UUID.randomUUID())
            );
            return true;
        } catch (InsufficientStock expected) {
            return false;
        }
    };

    try {
        Future<Boolean> first = pool.submit(attempt);
        Future<Boolean> second = pool.submit(attempt);
        assertThat(ready.await(5, TimeUnit.SECONDS)).isTrue();
        start.countDown();

        long accepted = Stream.of(
            first.get(10, TimeUnit.SECONDS),
            second.get(10, TimeUnit.SECONDS)
        ).filter(Boolean::booleanValue).count();

        assertThat(accepted).isEqualTo(1);
        assertThat(fixture.available(sku)).isZero();
    } finally {
        start.countDown();
        pool.shutdownNow();
        pool.awaitTermination(5, TimeUnit.SECONDS);
        fixture.cleanup();
    }
}
```

Additional imports: `java.util.UUID`, `java.util.concurrent.*`, `java.util.stream.Stream`, and Inventory's public `InsufficientStock`. This is a **method excerpt inside a test class** providing `jdbc` and `inventory`, using an auto-commit datasource or independently committed seed and **no** test-level `@Transactional`.

**Practical caveat:** If a worker hangs past `awaitTermination`, do not run cleanup while that thread might still write. Fail loudly and rely on scenario-scoped databases/schemas for safe teardown. This snippet assumes both workers finish within timeout and needs extra handling if they stall.

### 18.3. Assertions Must Prove Invariants, Not Just That the Test Passed

To raise confidence:

- Assert exactly one request succeeds under fail-fast semantics.
- Assert final stock is `0`, never negative.
- Assert exactly **one reservation** exists for that SKU.
- Ensure exceptions other than `InsufficientStock` are never swallowed.
- If the DB uses retries/serialization failures, test according to actual policy rather than treating every error as “out of stock.”
- Use production-type PostgreSQL rather than mocked repositories alone.

One two-thread run does not prove every interleaving is safe; pair with atomic updates, constraints/locks, and controlled repeated scenarios.

## 19. Verifying Order Independence with JUnit and CI

You cannot prove tests are independent just by reading code. **Actively vary execution order and parallelism.**

### 19.1. Randomizing Test Method Order

JUnit Jupiter supports method ordering. Illustrative config in `junit-platform.properties`:

```properties
junit.jupiter.testmethod.order.default=org.junit.jupiter.api.MethodOrderer$Random
```

This exposes tests that implicitly rely on an earlier method. When a failure is hard to reproduce, record the random seed/config so you can replay the exact order. Individual classes should not need `@TestMethodOrder`: reliable tests keep `Given` independent regardless of runner ordering.

### 19.2. Controlled Parallel Execution Testing

```properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=concurrent
junit.jupiter.execution.parallel.mode.classes.default=concurrent
```

Enable only once DB/shared-resource tests are isolated or locked. This **surfaces shared-state races**, though it never replaces migration, fixture, and cleanup policies.

If an integration group must share a dedicated database with whole-table resets:

```java
@Execution(ExecutionMode.SAME_THREAD)
@ResourceLock("inventory-test-database")
class InventorySequentialIntegrationTests {
    // Test methods coordinate within the same JUnit engine.
}
```

Import types from `org.junit.jupiter.api.parallel`. `@ResourceLock` coordinates only tests sharing **the exact lock name** inside one JUnit engine; it **does not** lock other JVM forks or CI shards.

### 19.3. Re-Run the Suite, Not Just the Failing Test

Recommended workflow:

1. Run the newly written test alone to clear basic bugs.
2. Run **the whole test class** in randomized order.
3. Run alongside other classes sharing the datasource.
4. Run the suite repeatedly against freshly provisioned databases/schemas.
5. Run with parallelism matching CI settings.
6. On failure, record seeds, test class, DB/schema, request IDs, and transaction logs.

Whenever a suite fails only alongside another class, inspect fixtures, `@Sql`, static state, connection pools, async events, and container lifecycles **before** adding sleeps or `@TestMethodOrder`.

### 19.4. Method Ordering Alone Does Not Catch CI Job Sharing

Two CI jobs can both hit `jdbc:postgresql://shared-host/shop_test` even if JUnit runs sequentially inside each job. Random method ordering inside one JVM cannot isolate separate processes.

CI policy should allocate DBs/schemas by `runId/shardId` rather than letting every PR share one test database containing committed rows.

## 20. Layered CI Quality Gates

A pipeline can be structured in layers:

```text
Pull request
  |
  +-- Unit tests without DB
  |      -> Domain behavior, deterministic builders, Clock
  |
  +-- Architecture gate
  |      -> ApplicationModules.verify()
  |      -> No cycles, no internal imports, valid allowedDependencies
  |
  +-- Database/module tests
  |      -> @ApplicationModuleTest + PostgreSQL/Testcontainers
  |      -> Independent fixtures, commits/rollbacks, constraints
  |
  +-- Order-independence gate
  |      -> Random order, repeated runs, mixed class execution
  |
  +-- Parallel/integration gate
  |      -> Dedicated namespaces/schemas; transactions and async events
  |
  +-- Event/contract gate
  |      -> AFTER_COMMIT, retries, idempotency, consumer data
  |
  +-- Required gates pass -> eligible for merge review
```

### 20.1. Mandatory Gates

| Gate | Required evidence | Fake-gate anti-pattern |
| --- | --- | --- |
| Architecture | `ApplicationModules.verify()` actually executes and fails on violations | Test file exists yet is skipped |
| Fixtures | Every test constructs its own `Given` with cleanup/isolation | Test consumes rows from an earlier test |
| Database | Migrations + tests run on an appropriate engine | Hibernate `create-drop` hides broken migrations |
| Transactions | Dedicated tests for commits and rollbacks | Putting `@Transactional` everywhere and claiming services commit properly |
| Events | Consumers complete conditionally with duplicate protection | Asserting only that events were published |
| Parallelism | Zero PK/fixture/cleanup collisions across shards | Relying solely on `@ResourceLock` inside one JVM |
| Repeatability | Re-running on clean environments in varied orders passes | Retrying flaky failures until green |

CI must execute **all required tests** via JUnit/Maven Surefire/Failsafe or Gradle tasks. If container runtimes or migrations are unavailable, fail loudly rather than silently swapping PostgreSQL for H2 and calling it equivalent.

### 20.2. Use Only Test Data and Proper Privileges

Fixtures run `DELETE`, `TRUNCATE`, or migrations. Never give them production JDBC URLs or production credentials. On shared CI services:

- Provision per-job DBs/schemas before Spring contexts start.
- Use least-privilege users and resource quotas.
- Log DB/schema names at test startup (never secrets).
- Teardown **deletes only** resources allocated to that job.
- Provide operational reclamation for orphaned resources when jobs are aborted.

### 20.3. Flakiness Is a Signal, Not Minor Noise to Ignore

When a test passes 9/10 times and fails the tenth, the culprit is usually state leakage or a race condition. Never mark it non-blocking just because a rerun passed. Diagnose whether the test or production code harbors a concurrency bug.

## 21. Diagnosing Order-Dependent Tests by Symptom

| Symptom | Possible cause | How to check / fix |
| --- | --- | --- |
| Test B passes only after A | B relies on rows created by A | Seed dedicated fixtures in B's `Given` |
| Re-running same test hits duplicate key | Committed rows uncleaned or fixed IDs reused | Key-scoped cleanup, fresh schema/DB, per-scenario IDs |
| Passes with `@TestMethodOrder` | Hidden workflow split across tests | Merge into one workflow test or isolate each test's `Given` |
| Passes locally, fails in CI parallel | Shared SKU/DB or whole-table cleanup | Per-scenario namespaces/schemas, check forks/shards |
| Sees wrong stock right after seeding | `ON CONFLICT DO NOTHING` skipped stale row | Assert seed succeeded; never mask collisions |
| Invisible fixture from another thread | Fixture sits in uncommitted transaction | Commit before worker threads start |
| Sees event yet no picking task | Test rolled back or listener still running | Let producer commit; await consumer with timeout |
| One test finishes, next receives old event | Leftover rows in publication registry/queue | Isolate event state and clean up per scenario |
| Asserting ID `1` flakes | Auto-increment/sequence advanced by prior test | Assert by business key instead of sequential IDs |
| Timestamp assertion off by a few ms | Calling `Instant.now()` twice or mutable `Clock` | Inject `Clock.fixed` and verify time policy |
| `@BeforeAll` causes strange state | Shared record mutated across tests | Keep reference data immutable; scenario data per test |
| `@DirtiesContext` leaves rows behind | DB state lives outside Spring context | Reset DB/schema, not just context |
| Rollback test leaves audit rows | `REQUIRES_NEW` committed independently | Clean up audit rows separately or isolate schema |
| Fresh DB missing tables | Migrations skipped or wrong schema/search path | Check Flyway/Liquibase and datasource |
| JPA test passes, SQL test fails | Persistence context returned cached entity; mapping/schema drift | Read post-transaction via JDBC/fresh context |
| Early tests pass, late tests fail | Background listener/scheduler or singleton state | Await completion, reset state, isolate contexts |
| `verify()` passes yet modules edit each other's tables | SQL strings create no Java type dependency | Review SQL/ownership and add integration checks |

### 21.1. Ten-Question Debugging Checklist

When facing an order-dependent failure:

1. Does the failing test create **its entire `Given`** itself?
2. Does it query by its own `requestId`/business key rather than counting the whole table?
3. Did any `DELETE/TRUNCATE` from another test run beforehand?
4. Which transaction owns the fixture; did it commit before other readers queried?
5. Does the service open `REQUIRES_NEW` or use another executor/thread?
6. Do two tests share the same JDBC URL, schema, table names, and keys?
7. Does a Spring context/cache/static bean hold mutable state from an earlier test?
8. Are event listeners or schedulers still running when cleanup fires?
9. Do sequences, `Clock.systemUTC()`, or shared random generators affect assertions?
10. Whose data does the test touch, and did it go through the right API/ownership?

Answer with **evidence**: log test IDs, request IDs, schemas, transaction scopes, and SQL statements in the test environment. Never “fix” by bumping timeouts or forcing execution order before finding the leaking state.

### 21.2. A Fixture Self-Test Technique

In a disposable environment:

1. Run test A alone against an empty database.
2. Run test B alone against an empty database.
3. Run A→B with explicit reset between them.
4. Run B→A.
5. Run A twice back-to-back.
6. Run A and B in parallel if test policy allows.

If any pass depends on state remaining from a prior run, the tests are not yet independent. **Never** run this experiment against a shared database holding non-test data.

## 22. Designing Boundary Data for Independent Tests

Fixtures **do not need to be large**, yet must express exact conditions. Inventory examples:

| Case | Self-created `Given` | Expected outcome |
| --- | --- | --- |
| Valid quantity | Stock `5` | Reserves `2`, `3` left |
| Exact stock match | Stock `2` | Reserves `2`, `0` left |
| Insufficient stock | Stock `1` | Reserving `2` rejected; stock unchanged |
| Nonexistent SKU | Do not seed requested SKU | Explicit error, no reservation created |
| Quantity `0` | No DB seed required if validation precedes DB | `ReserveStock` rejects value |
| Duplicate request | Create first call/row inside **the same test** | Never reserves twice per policy |
| Insert constraint error | Seed failure condition post-update | Stock rolls back |
| Two concurrent requests | Committed stock `1` | At most one succeeds |
| Expired reservation | Fixed `Clock` + hold with expiry | Expiration policy triggers at exact boundary |

### 22.1. “Does Not Exist” Is Data Too

For a nonexistent-SKU case, `Given` is not “do nothing.” Verify that **the chosen test SKU is genuinely absent**:

```java
String missingSku = "IT-MISSING-" + UUID.randomUUID();

Integer count = jdbc.queryForObject(
    "SELECT count(*) FROM inventory_stock WHERE sku = ?",
    Integer.class, missingSku
);
assertThat(count).isZero();
```

If a test reuses a fixed `SKU-UNKNOWN` on a database shared by many tests, another test may have inserted it. Using a unique identifier makes the “absent” precondition trustworthy.

### 22.2. Do Not Overuse Giant Fixtures

A thousand-line SQL seed packed with dozens of customers, branches, and products obscures what each assertion depends on. Best practice is creating **one small business scenario** containing only necessary relationships rather than keeping extra rows just because a sample dump had them.

When testing performance or large datasets, build **a separate test category** with seeded generators, explicit scale, and defined distributions—never slow down every module test just to feel “production-like.”

## 23. Hands-On Exercise: Booking–Seating–Payment

A ticketing application contains:

- `seating`: owns `seat`, `seat_hold`, and the invariant prohibiting duplicate active holds per seat/show.
- `booking`: owns `booking`, calling only the public `SeatHolds.hold(...)` API.
- `payment`: owns `payment_request`, processing `BookingPlaced` after Booking commits.

Current test code:

```java
@ApplicationModuleTest
@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
class BookingTests {

    @Test
    @Order(1)
    void createShowAndSeat() {
        jdbc.update("INSERT INTO seat ...");
    }

    @Test
    @Order(2)
    void holdSeat() {
        booking.place("SHOW-1", "A-01");
    }

    @Test
    @Order(3)
    void createPaymentRequest() {
        // Assumes BookingPlaced was published by test 2.
    }
}
```

This is an **illustrative anti-pattern**, not runnable Java with complete schema/API. It carries three order dependencies: seat from test 1, booking from test 2, and event from test 2. With asynchronous listeners, even `@TestMethodOrder` cannot guarantee the listener finishes before test 3 runs.

### 23.1. Learner Tasks

1. Refactor the **successful seat hold** test so it seeds its own show and seat.
2. Refactor the **already-held seat** test so it seeds/invokes the first hold inside its own `Given`, then attempts the second in `When`.
3. Generate per-scenario `showId`, `seatId`, `bookingId`, or request IDs rather than sharing `SHOW-1/A-01` across suites.
4. Design a fixture helper with seat seeding and show/seat-scoped cleanup.
5. If two tests run concurrently in the same PostgreSQL instance, identify which tables, FKs, and side effects require owner-scoped cleanup.
6. Write one **complete workflow test** Booking→SeatAllocation→Payment when verifying a single multi-step use case; do not split it into three ordered methods.
7. Write an independent event-consumer test: trigger `BookingPlaced` appropriately, commit the transaction so `AFTER_COMMIT` listeners run, await completion, and assert idempotency.
8. Write a concurrency test with two requests racing for **one seat in the same scenario**.
9. Use `ApplicationModules.verify()` to block Booking from importing `seating.internal.SeatHoldRepository`.
10. Configure CI to run tests in varied orders and across multiple classes on dedicated PostgreSQL/schemas.

### 23.2. Data Design Outline

```text
Scenario A — successful booking:
  Given:
    show A_ID created in fixture
    seat A_SEAT available
    unique bookingId/requestId
  When:
    Booking API places booking
  Then:
    Booking state valid
    one seat hold tied to requestId
  Cleanup:
    await side effects, delete only A's data or drop schema A

Scenario B — already-held seat:
  Given:
    show B_ID independent of A_ID
    seat B_SEAT
    initial seat hold created inside scenario B itself
  When:
    attempt second hold with different requestId
  Then:
    rejected per contract
    only one active seat hold remains
  Cleanup:
    B's data only, never touching A

Scenario C — event consumer:
  Given:
    isolated Payment data/consumer DB
    event carrying bookingId C_ID
  When:
    emit event under matching transaction/phase
  Then:
    one payment request for C_ID, even on replay
```

### 23.3. Properly Directed Module Verification

```java
// seatallocation/holds/package-info.java
@org.springframework.modulith.NamedInterface("holds")
package com.example.tickets.seatallocation.holds;
```

```java
// booking/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "seatallocation::holds"
)
package com.example.tickets.booking;
```

```java
// booking/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.tickets.booking.events;
```

```java
// payment/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "booking::events"
)
package com.example.tickets.payment;
```

With this design, Booking and Payment API tests still verify **accurate data and events**, while architectural verification ensures modules never depend on another module's internal repositories or aggregates.

### 23.4. Suggested Acceptance Tests

| ID | Acceptance case | How is it independent? |
| --- | --- | --- |
| B1 | Successful booking on available seat | Seeds its own show/seat/IDs |
| B2 | Duplicate seat hold | Seeds its own initial hold |
| B3 | Insufficient/invalid input | Seeds its own rejection preconditions |
| B4 | Producer rollback | Isolated fixture, transaction, and event scope |
| B5 | Payment event replay | Distinct booking/event ID; payment duplicate constraint |
| B6 | Two workers race for a seat | Same seat **inside** scenario, separate scenarios outside |
| B7 | `verify()` catches internal imports | Independent of DB/fixtures |
| B8 | Random order + parallel suite | Neither reads nor writes another test's state |

### 23.5. Review Questions

- **If `@BeforeEach` seeds the same `showId` for two tests, are they independent?** Only with an exclusive DB/schema or cleanup and zero concurrent contention; on a shared parallel DB they still risk collisions.
- **If every test is `@Transactional`, can we skip cleanup?** Not if listeners, `REQUIRES_NEW`, HTTP/server threads, or external resources commit independently.
- **If `@Sql` runs before every test using `ON CONFLICT DO NOTHING`, are preconditions guaranteed?** No; stale rows can retain prior values.
- **If test B reuses test A's ID with `@TestMethodOrder`, does it satisfy order independence?** No.
- **If `ApplicationModules.verify()` passes, does that prove test data is clean?** No; that checks Java architectural boundaries.

## 24. Checklist Before Calling Fixtures Independent

- [ ] Each test defines its full **Given** without depending on prior tests.
- [ ] When a multi-step workflow shares state, all steps live **in the same test scenario**.
- [ ] Never use `@TestMethodOrder` to hide test dependencies.
- [ ] Never store mutable scenario data in `@BeforeAll` or static singletons.
- [ ] Mutable records are created per test, distinct from immutable reference data.
- [ ] All fixture `INSERT`s specify explicit column lists and domain-valid values.
- [ ] Never use `ON CONFLICT DO NOTHING` to ignore collisions without verifying final values.
- [ ] Use distinct `requestId`/business keys and assert within **scenario scope**, not whole-table counts.
- [ ] Never assert hardcoded or contiguous sequence IDs after rollbacks.
- [ ] Use an injected `Clock` for business time rather than relying on CI wall-clock `Instant.now()`.
- [ ] Fixture builders clarify data setup without silently firing unrelated side effects.
- [ ] Understand the transaction scope in which `@BeforeEach`/`@AfterEach` and `@Sql` run.
- [ ] Distinguish in-transaction seeds from `ISOLATED`/committed seeds.
- [ ] Production commit/rollback tests are not masked by test-level `@Transactional`.
- [ ] `REQUIRES_NEW`, async listeners, and schedulers have dedicated cleanup/isolation where needed.
- [ ] On shared schemas, cleanup deletes only test-owned rows in FK order.
- [ ] Whole-table resets run only on exclusively owned databases/schemas.
- [ ] Production DB migrations run in tests; never mask errors with `create-drop`.
- [ ] Testcontainers lifecycles align with Spring context caching and CI parallelism.
- [ ] Event tests separate publication, commit, and consumer completion.
- [ ] Publication registries, brokers/caches, and retries do not leak state into the next test.
- [ ] Concurrency tests commit fixtures first and use independent worker transactions.
- [ ] `@ApplicationModuleTest` exercises module APIs without promoting internal repositories to production APIs.
- [ ] `ApplicationModules.verify()` runs in CI to block internal imports, cycles, and disallowed dependencies.
- [ ] Cross-module SQL is reviewed because not all data coupling creates Java dependencies.
- [ ] Suites are tested standalone, in random order, repeated, and in parallel per CI policy.
- [ ] All fixtures/teardown use only authorized test credentials and test databases.
- [ ] Order failures and flakiness are treated as defects to fix, never brushed aside with retries.

## 25. Decision Flowchart for Test Data Isolation

```mermaid
flowchart TD
    A["Start writing DB test"] --> B["Define Given and data owner"]
    B --> C{"Any commit or side effect<br/>outside test transaction?"}
    C -->|"No"| D["Per-test fixture + rollback where suitable"]
    C -->|"Yes"| E["Unique-key fixture + committed-state cleanup"]
    D --> F{"Can multiple tests share<br/>the same DB concurrently?"}
    E --> F
    F -->|"Yes"| G["Dedicated namespace/schema/database"]
    F -->|"No"| H["Exclusive test DB, controlled reset"]
    G --> I["Module + DB + event assertions"]
    H --> I
    I --> J["Random order + repeat + parallel CI"]
    J --> K["ApplicationModules.verify() + quality gates"]
```

## 26. Summary

**Order-independent test data does not mean every test reuses one fixed fixture.** On the contrary, each test needs **reproducible, owned, and well-scoped** preconditions: the rows it inserts, the IDs it generates, its business clock, its executing transactions, potential emitted events, and matching cleanup.

When verifying Spring Modulith, separate three kinds of evidence:

1. **Accurate, independent data:** `Given` is constructed for the test itself; assertions never lean on earlier tests, sequences, or arbitrary background state.
2. **Accurate module behavior:** `@ApplicationModuleTest` runs through public APIs on a production-type database when warranted; commits/rollbacks and events are observed at the right checkpoints.
3. **Accurate architecture:** `ApplicationModules.verify()` validates module dependencies; integration tests and SQL reviews protect repository and data ownership.

Combining per-test fixtures, controlled `Clock`, PostgreSQL/Testcontainers, transaction/event discipline, and randomized-order CI runs turns a suite that passes “with luck” into a **trustworthy quality gate** capable of catching business regressions and invalid module dependencies before changes ship.
