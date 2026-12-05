# Given in Scenario for Preparing Data or State

## 1. What Is Given in Spring Modulith Testing?

In the **SPRING_MODULITH_VERIFICATION_TESTING** module, a valuable test must prove two aspects: that the **module architecture** complies with dependency rules and that **module behavior** is correct when receiving calls, events, or working with a database. `ApplicationModules.verify()` serves structural verification; `@ApplicationModuleTest` and `Scenario` serve module-scoped integration testing. Preparing input data determines whether these behavioral tests are reliable.

In the **Scenario** chapter, **Given** means **putting the system into a known initial state before triggering the behavior under test**. For example, in an inventory management module, Given is "item `SKU-42` currently has 10 units in stock"; When is "the system receives an event ordering 3 units"; Then is "stock remaining is 7 and a reservation record exists".

> **API note:** `org.springframework.modulith.test.Scenario` **does not have a dedicated `scenario.given(...)` step**. The official DSL starts with `scenario.publish(...)` or `scenario.stimulate(...)`. **Given is the JUnit and Spring Test data/fixture arrangement phase before that call**, such as `@BeforeEach`, a test helper, `JdbcTemplate`, a repository, `@Sql`, or mocks/stubs.

This separation helps the test clearly express *initial conditions*, *triggering stimulus*, and *expected outcome*, instead of mixing every operation into an unreadable block.

```mermaid
flowchart TD
    A["Given: create unique IDs, seed DB, configure stubs"] --> B["Initial data must be visible from other transactions"]
    B --> C["When: scenario.publish(...) or stimulate(...)"]
    C --> D["Module processes, possibly asynchronously / after commit"]
    D --> E["Then: wait for event or state with Scenario"]
    E --> F["Assert: outcome matches business contract"]
    F --> G["Cleanup: delete fixture data + side effects"]
```

## 2. What Does Given Need to Prepare?

Depending on the module's contract, Given may include:

| Element | Example in the Inventory Module | Why Is It Important? |
| --- | --- | --- |
| **Baseline data** | Create item `SKU-42` with quantity 10. | The listener processing orders needs to find an existing product. |
| **Business state** | Product is active, stock is unlocked, no reservation exists yet for the current order ID. | Keeps the preconditions of the business branch controllable. |
| **Correlation identifier** | Each test run has an independent `orderId` and `sku`. | Prevents accidentally matching events or records from another test. |
| **External module dependencies** | Stub an external warehouse check client or mock a port in another module. | Tests only the behavior belonging to the module under test. |
| **Test infrastructure** | A test database with compatible schema/migrations. | Code can actually read and write data just like at runtime. |
| **Cleanup prerequisites** | Know which fixture and reservation records must be deleted after the scenario. | Avoids depending on test execution order and previous CI runs. |

**A good Given** must be specific, minimal, repeatable, and independent: if you delete data from the previous test and run it again, the result must not change. Only create data needed for the behavior branch under test; baseline data should not trigger the entire flow the test intends to verify on its own.

## 3. Distinguishing Given from the Scenario Stimulus

Suppose the `inventory` module listens to public events from the `ordering` module:

- `OrderPlaced(orderId, sku, quantity)`: a new order has been placed.
- `StockReserved(orderId, sku, quantity)`: stock has been reserved successfully.

Initial stock is the **Given** data. The `OrderPlaced` event is **When**. The `StockReserved` event or the remaining stock count is **Then**.

```java
// GIVEN: prepare pre-existing state
insertStock("SKU-42", 10);

// WHEN + THEN: trigger the event and wait for the module's reaction
scenario.publish(new OrderPlaced(orderId, "SKU-42", 3))
        .andWaitForEventOfType(StockReserved.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArriveAndVerify(event ->
                assertThat(event.quantity()).isEqualTo(3));
```

`insertStock(...)` in the example above is a **project-defined** helper, not a Spring Modulith API. Placing the triggering event in the Given phase could start business execution before expectations are registered, making asynchronous behavior unpredictable. Therefore, prepare baseline state first, then let `Scenario` manage triggering and observing outcomes.

A stimulus can be a service call:

```java
// GIVEN: customer has permission to place orders and stock has 10 units
prepareCustomerWithPermission(customerId);
prepareStock("SKU-42", 10);

// WHEN + THEN: go through the module's business API
scenario.stimulate(() -> orderingService.place(customerId, "SKU-42", 3))
        .andWaitForEventOfType(OrderPlaced.class)
        .matching(event -> event.customerId().equals(customerId))
        .toArrive();
```

Here `prepareCustomerWithPermission`, `prepareStock`, `orderingService`, and the `OrderPlaced` event are illustrative contracts. Prefer `stimulate` when the goal is to test **behavior starting from the module's API**; prefer `publish` when the goal is to test **the receiving module's reaction to an incoming event**. A test using `publish` does not prove that the service in the publishing module worked properly.

## 4. Practical Example: Given Creating Stock in a Committed Transaction

Suppose the application uses Spring JDBC with two minimal tables:

```sql
CREATE TABLE inventory_stock (
    sku VARCHAR(80) PRIMARY KEY,
    available INTEGER NOT NULL
);

CREATE TABLE stock_reservation (
    order_id VARCHAR(36) PRIMARY KEY,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL,
    FOREIGN KEY (sku) REFERENCES inventory_stock(sku)
);
```

The `inventory` module has an `@ApplicationModuleListener` that receives `OrderPlaced`, checks `available >= quantity`, updates stock, writes a reservation, and publishes `StockReserved`. The listener itself is the **production code** under test, not mocked in this test. The events below are illustrative records for the public contract and module output:

```java
// Placed in the API package published by the ordering module
public record OrderPlaced(java.util.UUID orderId, String sku, int quantity) {}

// Placed in the inventory module
public record StockReserved(java.util.UUID orderId, String sku, int quantity) {}
```

The test class lives in the `inventory` module package so `@ApplicationModuleTest` detects the right module. This example assumes the schema and listener already exist, and the project has the Spring Modulith test starter and Spring JDBC dependencies; replace table names, events, and packages to match your actual application.

```java
package com.acme.inventory;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import com.acme.ordering.api.OrderPlaced;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;
import org.springframework.transaction.support.TransactionTemplate;

@ApplicationModuleTest
class InventoryGivenTests {

    @Autowired JdbcTemplate jdbc;
    @Autowired TransactionTemplate transactions;

    @Test
    void reservesThreeItemsFromExistingStock(Scenario scenario) {
        UUID orderId = UUID.randomUUID();
        String sku = "SKU-" + UUID.randomUUID();

        // GIVEN: 10 items are available; the setup transaction COMMITs
        // before Scenario triggers the listener.
        transactions.executeWithoutResult(tx -> jdbc.update(
                "INSERT INTO inventory_stock(sku, available) VALUES (?, ?)",
                sku, 10));

        // WHEN + THEN: the listener must deduct exactly 3 items.
        scenario.publish(new OrderPlaced(orderId, sku, 3))
                .andCleanup(() -> transactions.executeWithoutResult(tx -> {
                    jdbc.update(
                            "DELETE FROM stock_reservation WHERE order_id = ?",
                            orderId.toString());
                    jdbc.update(
                            "DELETE FROM inventory_stock WHERE sku = ?",
                            sku);
                }))
                .andWaitForStateChange(
                        () -> jdbc.queryForObject(
                                "SELECT available FROM inventory_stock WHERE sku = ?",
                                Integer.class, sku),
                        available -> available != null && available == 7)
                .andVerify(available ->
                        assertThat(available).isEqualTo(7));
    }
}
```

**Reading the Given phase closely:**

1. `UUID.randomUUID()` creates fresh identifiers for each run; a unique `sku` prevents tests from stepping on each other's data.
2. `transactions.executeWithoutResult(...)` writes the "10 items available" state into the DB. The example does not annotate the test class or method with `@Transactional`, so `TransactionTemplate` opens and commits the transaction as soon as the callback finishes.
3. Next, `scenario.publish(...)` runs its stimulus inside a transaction managed by `Scenario`; `@ApplicationModuleListener` may process asynchronously in another transaction.
4. `andWaitForStateChange(...)` polls the DB until stock equals 7, or the wait limit expires. The assertion only runs once the matching result has been observed.
5. `andCleanup(...)` registers deletion of both the newly created reservation and the Given record so the state does not linger after the test.

Because the goal of the example is **Given DB data**, the test waits on stock state instead of only checking the event. Having an event published **does not always mean** the DB data you intend to verify has committed.

### A Then Variant Checking the Event

Using the same Given preparation above, if the business requirement is "successful order placement publishes `StockReserved`", the Scenario part can be written as:

```java
scenario.publish(new OrderPlaced(orderId, sku, 3))
        .andCleanup(() -> cleanupInventoryFixture(orderId, sku))
        .andWaitForEventOfType(StockReserved.class)
        .matching(event -> event.orderId().equals(orderId)
                && event.sku().equals(sku))
        .toArriveAndVerify(event ->
                assertThat(event.quantity()).isEqualTo(3));
```

`cleanupInventoryFixture(...)` is a project-specific helper that should run in an active transaction. Match by both `orderId` and `sku` to minimize accidental matches with other events. Do not conclude that stock has finished updating simply because `StockReserved` arrived; to guarantee DB state as well, add a state-waiting test or verify state after an appropriate commit signal.

## 5. Multiple Ways to Implement Given

There is no single standard tool for every module. Choose based on the contract to verify and infrastructure cost:

| Preparation Approach | Example | Best Suited When | Watch Out For |
| --- | --- | --- | --- |
| **Test helper** | `givenStock(sku, 10)` calling a repository. | Many tests share the same data model. | The helper must stay separate from the business logic under test. |
| **`@BeforeEach`** | Seed common configurations for every test. | All tests in the class need the same kind of state. | Do not assume data is committed if the test runs inside a transaction. |
| **`JdbcTemplate` / repository + `TransactionTemplate`** | Insert fixtures into a real DB and commit. | Listeners read data in a separate transaction. | Prepare cleanup and manage foreign keys. |
| **`@Sql`** | Load SQL fixtures before the test, clean up after the test. | SQL data is relatively static and easy to inspect visually. | Fixed data can collide when tests run in parallel. |
| **`@MockitoBean` / test double** | Stub outbound ports calling external modules/systems. | Testing only the current module in `STANDALONE`. | Do not mock the exact logic or side effect you need to prove. |
| **Testcontainers / dedicated database** | Test PostgreSQL with migrations. | You need transaction and SQL behavior matching runtime. | Startup overhead; requires data reset/cleanup. |

### Given Using Clear Helpers

Instead of assembling long SQL in every test, you can extract a helper:

```java
private String givenStock(int quantity) {
    String sku = "SKU-" + UUID.randomUUID();

    transactions.executeWithoutResult(tx -> jdbc.update(
            "INSERT INTO inventory_stock(sku, available) VALUES (?, ?)",
            sku, quantity));

    return sku;
}
```

The test then reads naturally:

```java
String sku = givenStock(10); // GIVEN: stock currently has 10
UUID orderId = UUID.randomUUID();

scenario.publish(new OrderPlaced(orderId, sku, 3))
        .andCleanup(() -> cleanupInventoryFixture(orderId, sku))
        .andWaitForEventOfType(StockReserved.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArriveAndVerify(event ->
                assertThat(event.quantity()).isEqualTo(3));
```

A helper **must not** call the very handler under test to pre-build a reservation; if the Given state is already the expected Then outcome, the test can produce a **false pass**.

### Given Using `@Sql`

Another strategy is declaring static datasets, especially suited for catalog configurations and reference tables:

```java
@Sql(
    scripts = "/sql/inventory-before.sql",
    config = @SqlConfig(
        transactionMode = SqlConfig.TransactionMode.ISOLATED
    )
)
@Sql(
    scripts = "/sql/inventory-after.sql",
    executionPhase = Sql.ExecutionPhase.AFTER_TEST_METHOD,
    config = @SqlConfig(
        transactionMode = SqlConfig.TransactionMode.ISOLATED
    )
)
@ApplicationModuleTest
class InventorySqlGivenTests {
    // Scenario tests ...
}
```

This example assumes the project **already has** the two specified scripts. `ISOLATED` requests executing the script in a separate transaction so setup data is committed; the teardown script must delete data in foreign-key order. With parallel tests, fixed IDs inside scripts may conflict; fixtures using unique IDs as shown earlier are usually easier to isolate.

### Given Using Stubs for Cross-Module Dependencies

`@ApplicationModuleTest` defaults to `STANDALONE` mode, starting only the module under test. If a current bean directly depends on a bean in another module, you can mock the required **outbound port**, for example:

```java
@ApplicationModuleTest
class InventoryExternalPortTests {

    @MockitoBean
    ExternalWarehouseClient warehouseClient;

    @BeforeEach
    void givenExternalWarehouseAvailable() {
        when(warehouseClient.isAvailable("MAIN"))
                .thenReturn(true);
    }

    // Scenario tests for the inventory module's reaction...
}
```

This example assumes `ExternalWarehouseClient` is a port used by the module; it requires JUnit/Mockito imports and `org.springframework.test.context.bean.override.mockito.MockitoBean` in Spring versions supporting this annotation. This keeps Given deterministic without calling real services outside the test scope. If you need to verify real integration with other modules, consider `@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)` or `ALL_DEPENDENCIES` instead of mocking, depending on your test goal.

## 6. Transactions Are the Crucial Factor in Given

This is the hardest source of bugs to spot in DB-backed `Scenario` tests.

### Common Pitfall

```java
@Transactional
@Test
void naiveTest(Scenario scenario) {
    jdbc.update(
            "INSERT INTO inventory_stock(sku, available) VALUES (?, ?)",
            "SKU-42", 10);

    scenario.publish(new OrderPlaced(orderId, "SKU-42", 3))
            .andWaitForEventOfType(StockReserved.class)
            .toArrive();
}
```

If the test holds an uncommitted transaction, a listener executing in another transaction **may not see** the `SKU-42` record. Result: timeouts, empty queries, occasional DB locks, or tests passing individually but failing in CI.

Principles:

1. **Given data must be committed before a listener in another transaction reads it.** For tests without an outer transaction, `TransactionTemplate` is a clear way to achieve this.
2. If you must put `@Transactional` on a test, `TransactionTemplate` with its default `PROPAGATION_REQUIRED` will join the existing transaction instead of committing independently. In that case, you must configure a separate preparation transaction (for example `PROPAGATION_REQUIRES_NEW`), or more simply, move fixtures to a committed setup step and avoid this annotation on Scenario tests when unnecessary.
3. `Scenario.publish(...)` and `Scenario.stimulate(...)` use a transaction so transactional listeners can be invoked at the right time. Changes committed by the stimulus **do not automatically roll back** with a test transaction rollback.
4. When results execute asynchronously, `Thread.sleep(...)` does not guarantee data is ready; use `andWaitForEventOfType(...)` or `andWaitForStateChange(...)` according to your test goal.

**Do not** rely on JUnit execution order, pre-existing data on a developer's machine, or a prior test's transaction. Given must establish the input state autonomously.

## 7. Cleanup Must Be Designed Together with Given

If Given inserts an `inventory_stock` row and When creates a `stock_reservation` row, you must clean up **both datasets**. Deleting only the Given row may fail due to foreign key constraints; deleting only the reservation leaves leftover stock rows.

`Scenario.When.andCleanup(Runnable)` registers a callback to run after the Scenario completes, even if assertions inside the Scenario fail. A safe way to organize it is:

```java
UUID orderId = UUID.randomUUID();
String sku = givenStock(10);

scenario.publish(new OrderPlaced(orderId, sku, 3))
        .andCleanup(() -> transactions.executeWithoutResult(tx -> {
            jdbc.update("DELETE FROM stock_reservation WHERE order_id = ?",
                    orderId.toString());
            jdbc.update("DELETE FROM inventory_stock WHERE sku = ?", sku);
        }))
        .andWaitForEventOfType(StockReserved.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArrive();
```

**Important limitation:** if setup fails *before* `Scenario` is launched, the cleanup callback may not have been registered or executed yet. For systems with critical data or large fixtures, you can combine `@AfterEach` cleanup, a database reset mechanism, or dedicated test containers. Avoid deleting data belonging to other tests. If a timeout occurs while a listener is still running in the background, consider waiting for a completion signal, isolating the DB/test, and designing cleanup to tolerate delayed processing.

## 8. Given for Different Branches of the Same Business Flow

A well-designed scenario can vary **just one Given state** to test multiple branches:

| Test | Given | When | Then |
| --- | --- | --- | --- |
| Successful reservation | `available = 10` | `OrderPlaced(..., 3)` | `StockReserved` with same `orderId`, stock remaining is 7. |
| Insufficient stock | `available = 2` | `OrderPlaced(..., 3)` | Does not publish `StockReserved` or publishes `StockRejected` if that is the formal contract. |
| Locked product | `active = false` | `OrderPlaced(..., 1)` | Rejected according to business rules. |
| Duplicate event delivery | Reservation already exists for that `orderId`. | Re-send `OrderPlaced` | Does not deduct stock a second time if the module guarantees idempotency. |

Example of the **insufficient stock** branch, with the contract "do not publish `StockReserved`":

```java
String sku = givenStock(2);
UUID orderId = UUID.randomUUID();

scenario.publish(new OrderPlaced(orderId, sku, 3))
        .andCleanup(() -> cleanupInventoryFixture(orderId, sku))
        .andWaitAtMost(Duration.ofSeconds(1))
        .forEventOfType(StockReserved.class)
        .matching(event -> event.orderId().equals(orderId))
        .notToArrive();
```

`notToArrive()` must wait through the entire configured observation window; it proves **absence within that window**, not "never appears". This branch should also have a test verifying that stock remains 2 or that a rejection event is published if the contract requires it. Distinct tests need clear Given states so they are not misled by stale data.

## 9. Common Given Mistakes and How to Fix Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Listener reports SKU not found right after insert. | Fixture is uncommitted or listener reads through a different connection/transaction. | Commit Given data before the stimulus; check propagation. |
| Test passes alone, fails in the full suite. | Shared IDs, shared records, missing cleanup, or events not filtered by correlation ID. | Generate unique IDs, clean up both fixtures and side effects, match by order ID. |
| Test always passes even when listener is disabled. | Given already constructed the Then state; assertions read stale data. | Seed preconditions only; verify actual state transitions. |
| Test succeeds on an empty DB but fails in CI. | Relies on hidden local dev data or different migrations/schema. | Build reproducible Given in test setup; run consistent DB/migrations. |
| Test times out because an external service is unavailable. | Module calls an external dependency, Given has not stubbed it, or bootstrap scope is wrong. | Stub the external port or select the right integration scope. |
| Test is slow and flaky. | Fixed `Thread.sleep`, unrealistic timeouts. | Poll for outcomes with `Scenario` using reasoned timeouts. |
| Cleanup fails with foreign key errors. | Deleting parent records before child records. | Delete reservation first, stock second; wrap in a transaction. |

### Given Self-Check Checklist

- [ ] Given clearly describes business preconditions and does not execute the behavior under test itself.
- [ ] Input data is created from test code/scripts without relying on leftover data.
- [ ] IDs, fixtures, and events are distinguishable across test runs.
- [ ] Asynchronous listeners can read committed Given data.
- [ ] Mocks only shield out-of-scope dependencies, not the logic being verified.
- [ ] Cleanup accounts for both prepared fixtures and records produced after the stimulus.
- [ ] Then has specific matchers/assertions aligned with the contract, not just "no errors".

## 10. Relationship to Verification and the CI Quality Gate

Given provides reliable input for verifying **behavior**. When adding the test suite to CI, combine:

- **Structural verification:** `ApplicationModules.of(Application.class).verify()` to detect cyclic dependencies, internal module access, and boundary violations.
- **Module-level behavioral verification:** `@ApplicationModuleTest` with committed Given data and `Scenario` waiting for real events/state.
- **Data-backed integration verification:** consistent test DB, migrations, and test isolation between local machines and CI.
- **Quality gate:** fail the build when architectural violations, wrong event/state outcomes, or unstable fixtures cause tests to fail.

Both types of verification complement each other. **Given cannot replace architectural verification**, and `ApplicationModules.verify()` does not prove a listener will deduct the exact stock quantity. Reliable testing requires valid module boundaries, accurate preconditions, and observable outcomes.

### Practice Exercise

Keep the `OrderPlaced → StockReserved` flow and do the following:

1. Change `givenStock(10)` to `givenStock(2)`. Write a test for the insufficient stock branch; clearly choose the contract "do not publish `StockReserved`" or "publish `StockRejected`".
2. Put `@Transactional` on the test and seed via a repository. Explain why an asynchronous listener might not see the data and fix the setup so the data is committed.
3. Run two tests with the same fixed `sku`, then with two random `sku` values. Analyze data collisions and cleanup.
4. Modify the listener to publish `StockReserved` without updating `inventory_stock`. How do the event-checking test and state-checking test react differently?
5. Introduce a dependency accessing `ordering.internal` from `inventory`. Which check must be added to catch this design violation?

**Answer hints:** for (2), examine transaction propagation and commit boundaries; for (3), independent fixtures avoid contention; for (4), state tests catch bugs that a pure event test can miss; for (5), use `ApplicationModules.verify()`, because `Scenario` only observes runtime behavior.

## References

- [Spring Modulith – Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, bootstrap modes, `Scenario`, timeouts, events/state, and stimulus transactions.
- [Spring Modulith – Scenario API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html): API list for initiating stimuli.
- [Spring Modulith – Scenario.When API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.html): `andCleanup`, waiting for outcomes, and verification.
- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): using `ApplicationModules.verify()` for dependency boundaries.
