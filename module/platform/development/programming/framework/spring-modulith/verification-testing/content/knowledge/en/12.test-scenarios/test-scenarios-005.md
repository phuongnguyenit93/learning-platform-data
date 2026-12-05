# AndWaitForStateChange to Wait for State Changes

## 1. When Should You Wait for State Instead of Events?

In the **SPRING_MODULITH_VERIFICATION_TESTING** module, the goal is to verify a Spring Modulith application's architectural boundaries using `ApplicationModules` and inter-module dependency rules, while practicing `@ApplicationModuleTest`, event testing, database testing, and integration testing to place these checks into the CI quality gate.

In the **Scenario** chapter, the topic **"AndWaitForStateChange to wait for state changes"** focuses on an outcome observable **from data or a module's query API**. For instance, after the `shipping` module receives the `OrderPaid` event, the system must persist a shipment record with `status = READY`. A test that only waits for the `ShipmentRequested` event does not necessarily prove the final record exists or that the writing transaction has committed.

Spring Modulith provides:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(() -> shipmentRepository.findByOrderId(orderId))
        .andVerify(result -> {
            // Inspect the observed value once the wait condition succeeds.
        });
```

**`andWaitForStateChange(...)`** belongs to `org.springframework.modulith.test.Scenario.When<T>`. It takes a state-reading supplier, repeatedly evaluates it via polling, and forwards the result to `andVerify(...)` once the completion criterion is satisfied. That is how you verify **final state** in flows involving post-commit work, asynchronous listeners, or cross-module data updates.

> **Important distinction:** `Scenario` does not compare before/after values on its own to infer "changed". It considers the state reached when **the supplier's return value satisfies the acceptance criteria**. The default criteria follow specific rules; whenever you need to wait for `READY`, `PAID`, or a quantitative value, you must declare an explicit `Predicate`.

```mermaid
sequenceDiagram
    participant T as JUnit / @ApplicationModuleTest
    participant S as Scenario
    participant E as Module listener
    participant DB as Database

    T->>T: Given: initial data committed
    T->>S: publish(OrderPaid(orderId))
    T->>S: andWaitForStateChange(supplier, predicate)
    T->>S: andVerify(assertion)
    Note over S: Start executing scenario
    S->>E: Trigger event inside transaction
    E->>DB: Write record / update status
    loop Poll until predicate matches or timeout
        S->>DB: Supplier re-reads state
        DB-->>S: Optional.empty / PENDING / READY
    end
    S-->>T: READY value meets requirement
    T->>T: Run assertion on returned result
```

## 2. Core APIs and Execution Order

Two important overloads:

```java
<S> Scenario.When<T>.StateChangeResult<S>
    andWaitForStateChange(Supplier<S> supplier);

<S> Scenario.When<T>.StateChangeResult<S>
    andWaitForStateChange(
        Supplier<S> supplier,
        Predicate<? super S> acceptanceCriteria);
```

These are **abbreviated signatures to explain the generics**; they are not methods to copy into your test class. In them:

| Component | Role |
| --- | --- |
| `T` | Return type of the preceding **stimulus**, such as `UUID` when calling `stimulate(Supplier<UUID>)`. |
| `S` | Type returned by the **state-reading function**, such as `Boolean`, `Optional<ShipmentView>`, or `String`. |
| `Supplier<S>` | Means of observing the module's current state, invoked repeatedly during waiting. |
| `Predicate<? super S>` | Decides which value proves the target state has been reached. |
| `StateChangeResult<S>` | Next step in the DSL, allowing state verification via `andVerify(...)`. |

Typical flow:

```java
scenario.publish(event)                   // WHEN: trigger business logic
        .andWaitForStateChange(            // WAIT: observe state
                () -> query.read(id),
                value -> matches(value))
        .andVerify(value -> assertResult(value)); // THEN: verify
```

`andWaitForStateChange(...)` configures the observation. **`andVerify(...)` is the terminal operation**: it causes the scenario to execute and passes the satisfied value into assertions. Never end a test right at `andWaitForStateChange(...)` without a verification step.

## 3. Default Criteria: Know Them to Avoid False Passes

The overload accepting only `Supplier<S>` uses default criteria defined by Spring Modulith:

| Value Returned by Supplier | Considered Complete? | Example |
| --- | --- | --- |
| Non-`null` Object or `String` | **Yes** | `"PENDING"` is enough to finish, even if not yet `"READY"`. |
| `null` | **Not yet** | No query result yet. |
| `Optional.empty()` | **Not yet** | Record not found yet. |
| `Optional.of(value)` | **Yes** | Record found, regardless of record content. |
| `Boolean.TRUE` / `true` | **Yes** | `repository.existsById(id)` returns true. |
| `Boolean.FALSE` / `false` | **Not yet** | Boolean condition not met yet. |
| `Integer.valueOf(0)` | **Yes** | Zero is still a non-`null` object. |
| `List.of()` (empty list) | **Yes** | An empty list is a non-`null` object; does not mean it has elements. |

Thus, the snippet below **only** asserts "the record was found":

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(() -> repository.findByOrderId(orderId))
        .andVerify(found -> assertThat(found).isPresent());
```

If the record may already exist with status `PENDING`, the test above will complete **as soon as it sees `Optional.of(PENDING)`**. It does not automatically wait for `READY`.

To check a specific business condition, use the `Supplier + Predicate` overload:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(
                () -> repository.findByOrderId(orderId),
                found -> found.isPresent()
                        && "READY".equals(found.orElseThrow().status()))
        .andVerify(found ->
                assertThat(found.orElseThrow().status()).isEqualTo("READY"));
```

**Rule of thumb:** whenever a non-`null` value **is not enough to prove success** (enums, status strings, balances, quantities, lists, intermediate states), supply a `Predicate` to `andWaitForStateChange`.

## 4. Given, When, Wait, Then in a Scenario

A module test case can read as follows:

| Phase | Example with the Shipping Module | Implementation |
| --- | --- | --- |
| **Given** | Valid `orderId`, no shipment record exists yet. | Generate unique ID; prepare fixtures, DB/migrations; seed and commit needed data. |
| **When** | Publish `OrderPaid(orderId)` or call the module's real service API. | `scenario.publish(...)` or `scenario.stimulate(...)`. |
| **Wait** | Wait for shipping data to appear with `status = READY`. | `andWaitForStateChange(supplier, predicate)`. |
| **Then** | Check `orderId`, `status`, and business attributes. | `andVerify(result -> ...)`. |
| **Cleanup** | Delete the shipment and committed fixtures. | `andCleanup(...)` and/or an appropriate test database mechanism. |

This is a Given–When–Then organizational pattern; there is **no** `scenario.given(...)` method in the `Scenario` API. Preparing input data with JUnit setup, repositories, SQL fixtures, `TransactionTemplate`, or test doubles is the test's responsibility.

## 5. End-to-End Example: Listener Writes READY Status to the DB

Suppose the application has two modules:

- **`order`** publishes the `OrderPaid(UUID orderId)` event in its public API.
- **`shipping`** listens for `OrderPaid`, then creates a shipment with status `READY`.

This example uses Spring Boot, Spring Modulith, JUnit 5, and Spring JDBC. The snippets below illustrate a minimal conceptually complete model; a real project needs appropriate dependencies, datasource, and migrations.

### 5.1. Data and Events

Illustrative schema:

```sql
CREATE TABLE shipments (
    order_id VARCHAR(36) PRIMARY KEY,
    status   VARCHAR(32) NOT NULL
);
```

Public event in the root package of the `order` module, `com/acme/order/OrderPaid.java`:

```java
package com.acme.order;

import java.util.UUID;

public record OrderPaid(UUID orderId) {}
```

State returned by the `shipping` module, `com/acme/shipping/ShipmentView.java`:

```java
package com.acme.shipping;

import java.util.UUID;

public record ShipmentView(UUID orderId, String status) {}
```

### 5.2. Repository with Safe Querying Before a Record Exists

```java
package com.acme.shipping;

import java.util.List;
import java.util.Optional;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
class ShipmentRepository {

    private final JdbcTemplate jdbc;

    ShipmentRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    void insert(UUID orderId, String status) {
        jdbc.update(
            "INSERT INTO shipments (order_id, status) VALUES (?, ?)",
            orderId.toString(), status);
    }

    Optional<ShipmentView> findByOrderId(UUID orderId) {
        List<ShipmentView> found = jdbc.query(
            "SELECT order_id, status FROM shipments WHERE order_id = ?",
            (rs, rowNum) -> new ShipmentView(
                UUID.fromString(rs.getString("order_id")),
                rs.getString("status")),
            orderId.toString());

        return found.stream().findFirst();
    }

    void deleteByOrderId(UUID orderId) {
        jdbc.update("DELETE FROM shipments WHERE order_id = ?",
                orderId.toString());
    }
}
```

The repository returns `Optional.empty()` when the row does not exist yet. This avoids **throwing an exception on every poll** like `queryForObject` on a query returning zero rows. That way, while the listener has not yet created the shipment, the supplier simply returns a "not ready yet" value.

### 5.3. Module Listener

```java
package com.acme.shipping;

import com.acme.order.OrderPaid;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ShippingHandler {

    private final ShipmentRepository shipments;

    ShippingHandler(ShipmentRepository shipments) {
        this.shipments = shipments;
    }

    @ApplicationModuleListener
    public void on(OrderPaid event) {
        shipments.insert(event.orderId(), "READY");
    }
}
```

`@ApplicationModuleListener` is Spring Modulith's declaration for an asynchronous transactional listener: it handles events at the right transactional boundary, typically after the publishing transaction commits. The shipment data is written inside the listener's transaction. The moment JUnit calls `scenario.publish(...)` is not the moment the record has committed.

### 5.4. Test Waiting for Committed State

```java
package com.acme.shipping;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.UUID;

import com.acme.order.OrderPaid;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class ShippingStateScenarioTests {

    @Autowired ShipmentRepository shipments;

    @Test
    void createsReadyShipmentAfterOrderPaid(Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        // GIVEN: unique ID, no shipment yet.
        assertThat(shipments.findByOrderId(orderId)).isEmpty();

        // WHEN + WAIT + THEN.
        scenario.publish(new OrderPaid(orderId))
                .andCleanup(() -> shipments.deleteByOrderId(orderId))
                .andWaitAtMost(Duration.ofSeconds(5))
                .forStateChange(
                        () -> shipments.findByOrderId(orderId),
                        found -> found.isPresent()
                                && "READY".equals(
                                        found.orElseThrow().status()))
                .andVerify(found -> {
                    ShipmentView shipment = found.orElseThrow();
                    assertThat(shipment.orderId()).isEqualTo(orderId);
                    assertThat(shipment.status()).isEqualTo("READY");
                });
    }
}
```

Key takeaways from this test:

1. **`@ApplicationModuleTest`** builds a Spring context for the module containing the test (`shipping`). In the default `STANDALONE` scope, the `shipping` module and listener under test must be present; there is no need to initialize services from `order` if the test only publishes `OrderPaid`.
2. **`UUID.randomUUID()`** gives each test run isolated data, avoiding mistakenly asserting on shipments from another flow.
3. **`publish(new OrderPaid(orderId))`** sends the stimulus inside a transaction managed by `Scenario` so transactional listeners run at the right time.
4. **`forStateChange(...)`** is the readable variant after `andWaitAtMost(...)`; it has the exact same state-waiting semantics as `andWaitForStateChange(...)`.
5. **`Predicate`** requires `Optional` to be present and the status to actually equal `READY`. If the record is missing or still `PENDING`, polling keeps trying.
6. **`andVerify(...)`** receives the exact `Optional<ShipmentView>` that satisfied the predicate to assert both ID and status.
7. **`andCleanup(...)`** deletes the shipment created by the listener. When stimuli or handlers have committed side effects, do not rely on automatic rollback of an enclosing test transaction.

**Requirements to run this example:** the project must include the Spring Modulith test starter, `JdbcTemplate`, a test datasource/schema, and proper configuration for `@ApplicationModuleListener`. Never assume pre-existing data on a developer's machine.

## 6. Waiting for a Specific State When a Record Already Exists

Another scenario: a shipment already exists with `status = PENDING`, and only transitions to `READY` after a confirmation signal.

Using the default overload:

```java
// SEMANTICALLY WRONG: finding PENDING also ends the wait.
scenario.publish(new ShipmentApproved(orderId))
        .andWaitForStateChange(() -> repository.findByOrderId(orderId))
        .andVerify(found -> assertThat(found).isPresent());
```

`ShipmentApproved` is an illustrative event, and `repository` is the corresponding query bean in the test. The test above can pass **before the status transition even executes**.

The right way to wait for `READY`:

```java
scenario.publish(new ShipmentApproved(orderId))
        .andWaitForStateChange(
                () -> repository.findByOrderId(orderId),
                found -> found.filter(
                        view -> "READY".equals(view.status()))
                        .isPresent())
        .andVerify(found ->
                assertThat(found.orElseThrow().status()).isEqualTo("READY"));
```

With a real DB, the `PENDING` record must be **committed in the Given phase** before publishing the event. If the test holds an uncommitted transaction while the listener runs in another transaction, the listener might not see the prepared row. Example using `TransactionTemplate` to seed:

```java
UUID orderId = UUID.randomUUID();

// GIVEN: commit the PENDING record.
transactions.executeWithoutResult(tx ->
        repository.insert(orderId, "PENDING"));

scenario.publish(new ShipmentApproved(orderId))
        .andCleanup(() -> transactions.executeWithoutResult(tx ->
                repository.deleteByOrderId(orderId)))
        .andWaitForStateChange(
                () -> repository.findByOrderId(orderId),
                found -> found.filter(
                        view -> "READY".equals(view.status()))
                        .isPresent())
        .andVerify(found ->
                assertThat(found.orElseThrow().status()).isEqualTo("READY"));
```

In this extended example, a listener handling `ShipmentApproved` must exist to update the row; `transactions` is an injected `TransactionTemplate`; and repository code must provide an appropriate update method. The snippet focuses on **how to prepare and wait for state**, without implying the entire listener was already defined above.

## 7. Common Supplier Shapes

### 7.1. `Optional<T>`: Waiting for an Entity to Appear

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(() -> shipments.findByOrderId(orderId))
        .andVerify(found -> assertThat(found).isPresent());
```

Appropriate when the requirement is simply **a record exists**, regardless of attributes. If status matters, use a `Predicate`.

### 7.2. `Boolean`: Waiting for a Condition to Become True

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(() -> shipments.findByOrderId(orderId).isPresent())
        .andVerify(exists -> assertThat(exists).isTrue());
```

Because `Boolean.FALSE` is not a default completion value, the test waits until the supplier returns `true`.

### 7.3. `String` or Enum: Must Compare Against Target State

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(
                () -> shipmentQuery.statusOf(orderId),
                status -> status == ShipmentStatus.READY)
        .andVerify(status ->
                assertThat(status).isEqualTo(ShipmentStatus.READY));
```

`ShipmentStatus` and `shipmentQuery` are illustrative project types/beans used to demonstrate reading an enum that may return `null` before a record exists. Comparing with `==` is valid for enums.

Without a predicate, `ShipmentStatus.PENDING` is also **non-`null`** and would prematurely terminate the wait.

### 7.4. Quantities / Numeric Values: Quantitative Criteria

```java
scenario.publish(new StockReserved(orderId, "SKU-42", 3))
        .andWaitForStateChange(
                () -> stockQuery.availableUnits("SKU-42"),
                available -> available != null && available == 7)
        .andVerify(available -> assertThat(available).isEqualTo(7));
```

`StockReserved` and `stockQuery` are illustrative contracts. If `available` returns `Integer.valueOf(10)` before processing, the default criteria would finish **too early**; only `available == 7` describes the final state.

### 7.5. Collections: Waiting for the Necessary Element

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(
                () -> shipmentQuery.findAllByOrderId(orderId),
                rows -> rows.stream().anyMatch(
                        row -> "READY".equals(row.status())))
        .andVerify(rows -> assertThat(rows)
                .anySatisfy(row ->
                        assertThat(row.status()).isEqualTo("READY")));
```

Do not confuse `List.of()` (which is non-`null`) with a collection that actually contains records. In this case, the predicate must specify the required element or structure.

## 8. Starting with `stimulate` and Checking the Return Value Too

`publish(...)` fits testing reactions of an **event-consuming module**. When you want to test from the source module's service entry point, use `stimulate(...)` and wait for state:

```java
UUID orderId = UUID.randomUUID();

scenario.stimulate(() -> {
            return shippingService.requestShipment(orderId);
        })
        .andCleanup(createdOrderId ->
                shipmentTestCleaner.deleteByOrderId(createdOrderId))
        .andWaitForStateChange(
                () -> shipmentQuery.findByOrderId(orderId),
                result -> result.filter(
                        view -> "READY".equals(view.status()))
                        .isPresent())
        .andVerify((state, createdOrderId) -> {
            assertThat(createdOrderId).isEqualTo(orderId);
            assertThat(state.orElseThrow().orderId()).isEqualTo(createdOrderId);
            assertThat(state.orElseThrow().status()).isEqualTo("READY");
        });
```

Example assumptions:

- `shippingService.requestShipment(UUID)` is a real API of the module under test and returns `UUID`.
- `shipmentQuery.findByOrderId(...)` returns `Optional<ShipmentView>`.
- A transactional or asynchronous process brings the shipment to `READY`.
- `shipmentTestCleaner` cleans up committed data inside an appropriate transaction.

Here **`andVerify((state, stimulusResult) -> ...)`** receives **observed state first**, and **stimulus result second**. This is the `BiConsumer<S,T>` overload of `Scenario.When.StateChangeResult<S>`. It lets you match final state against the ID returned by the service call.

If the service does not return a value, use `stimulate(Runnable)` and `andVerify(Consumer<S>)`; do not attempt to inspect a "returned result" in that overload.

## 9. Timeouts and Polling: Stable Locally and in CI

In a system with asynchronous listeners, an insert/update may take milliseconds or several seconds depending on the environment. Writing `Thread.sleep(1000)` forces the test to always wait a fixed duration yet can still be too short when CI is busy. `Scenario` uses Awaitility-based polling to wait until the supplier meets the criteria.

You can configure the wait duration per scenario:

```java
import java.time.Duration;

scenario.publish(new OrderPaid(orderId))
        .andWaitAtMost(Duration.ofSeconds(5))
        .forStateChange(
                () -> shipments.findByOrderId(orderId),
                found -> found.filter(
                        view -> "READY".equals(view.status()))
                        .isPresent())
        .andVerify(found ->
                assertThat(found).isPresent());
```

`forStateChange(...)` is equivalent in purpose to `andWaitForStateChange(...)`, provided so the chain reads more naturally after the timeout customization step.

When you need to tune multiple waiting properties, `Scenario.When.customize(...)` accepts Awaitility configuration:

```java
scenario.publish(new OrderPaid(orderId))
        .customize(wait -> wait.atMost(Duration.ofSeconds(5)))
        .andWaitForStateChange(
                () -> shipments.findByOrderId(orderId),
                found -> found.filter(
                        view -> "READY".equals(view.status()))
                        .isPresent())
        .andVerify(found -> assertThat(found).isPresent());
```

**Timeout principle:** choose a bound wide enough for normal CI latency, yet bounded so hanging or broken handlers are caught. Any timed-out test must be investigated: wrong predicate condition, listener not running, database not ready, uncommitted Given data, stale transaction snapshot, or unsuitable timeout. Continually raising timeouts can mask real root causes.

**The supplier must be safe to call repeatedly.** It should be a side-effect-free read, such as a repository query or a method returning stored state. Never use the supplier to **emit new events, deduct stock, create entities, or re-invoke main business logic** on every poll; otherwise waiting itself mutates the system and produces wrong results.

## 10. Transactions and State Observability

To wait reliably on DB data, distinguish **when the event was published**, **when the handler finished**, and **when the data transaction committed**.

### 10.1. Why Might a Test Fail to See New State?

- Given inserts data inside an uncommitted JUnit transaction; a listener in another transaction cannot read the record.
- The listener is still running and its transaction has not committed yet.
- The supplier reads the DB through a long-lived transaction or cache holding stale state.
- The supplier calls a service returning a cached DTO that does not reflect the current DB state.
- The handler threw an exception or was not bootstrapped inside `@ApplicationModuleTest`.

With tests annotated `@Transactional`, **never assume** a Given data write will be visible to an after-commit listener in another transaction. If needed, prepare data in an independent committed transaction or design the test without an enclosing `@Transactional`.

### 10.2. Why You Should Not Rely on Automatic Rollback

`Scenario.publish(...)` and `Scenario.stimulate(...)` use a transaction for the stimulus. A transactional listener can continue writing and committing results in its own transaction. Committed results **are not automatically rolled back** just because the test method exits.

In the shipping test, `andCleanup(() -> shipments.deleteByOrderId(orderId))` removes the final record. If Given data was also committed, clean up both Given and generated records. With foreign keys, clean up child records before parent records.

### 10.3. Using a New Transaction to Observe Outcomes?

Simply slapping `@Transactional` on a supplier method is not always beneficial. If the supplier joins a long-lived transaction or fixed snapshot, repeated reads may observe the exact same stale data. With Spring JDBC and typical repositories, designing a short query executed on each poll to read committed outcomes is straightforward. Choose isolation levels and propagation according to your database and application.

## 11. Combining State Checks and Event Checks

Spring Modulith supports two primary observation approaches in `Scenario`:

| What Needs Proving | What to Observe With? | Example |
| --- | --- | --- |
| Module publishes an event of the right type and payload. | `andWaitForEventOfType(...)` | `OrderPaid` leads to `ShipmentRequested` with the same `orderId`. |
| DB or module API reaches the final value. | `andWaitForStateChange(...)` | Shipment record has `status = READY`. |
| Service returns the right ID and final data matches that ID. | `stimulate(Supplier<T>)` + state + `andVerify((state, result) -> ...)` | Returned `UUID` matches `ShipmentView.orderId()`. |
| Inter-module dependencies do not violate architecture. | `ApplicationModules.verify()` | No imports from internal packages of other modules. |
| Message reached the broker/was processed by external consumer. | Broker integration test or observing external side effects. | Verify queue, consumer, or real external effect. |

`Scenario.When.StateChangeResult<S>` also provides methods like `andVerifyEvents(...)` and `andExpect(Class<E>)` in the API to combine event expectations with state waiting. However, a single large integration test can be hard to diagnose when it fails. When contracts differ, consider **separating event tests and state tests**, each verifying one specific behavior with independent fixtures.

If `ShipmentRequested` appears while the `shipments` table is still wrong, the event test can still pass. Conversely, a state test can pass even if the module forgot to publish an event needed by another module. Choose both verification types according to published contracts.

## 12. Common Mistakes and How to Fix Them

| Symptom | Typical Cause | How to Fix |
| --- | --- | --- |
| Test passes immediately while DB still has `PENDING`. | Used default overload with a non-`null` string/enum. | Add predicate `status == READY`. |
| Test passes even with an empty list. | `List.of()` is non-`null`. | Predicate checks that an element meets the condition. |
| Test passes when quantity is still 10 instead of 7. | `Integer(10)` satisfies the non-null default check. | Predicate `available == 7`. |
| Test times out even though write ran. | Listener has not committed yet, or supplier reads stale snapshot/cache. | Check propagation, isolation, commit timing, and supplier query. |
| Test fails with `EmptyResultDataAccessException` before record exists. | `queryForObject` requires the row to exist immediately. | Return `Optional.empty()` from queries that may find no rows. |
| Repeated suite runs cause duplicate key errors. | Records from previous scenario were not cleaned up. | Unique IDs, `andCleanup`, isolated test DB. |
| Test passes only on local machine. | Relies on pre-existing data/migrations not reproducible in CI. | Seed Given, consistent migrations, and test datasource. |
| Listener never updates the DB. | `@ApplicationModuleTest` scope lacks beans, or listener was mocked. | Check module package, bootstrap mode, listener, and dependencies. |
| Test runs very slowly. | `Thread.sleep` or heavy polling, overly wide timeout. | Use Scenario with lightweight query supplier and reasoned timeout. |
| Cleanup deletes data while processing is still running. | Predicate only proved an intermediate state. | Wait for a stronger completion signal and design safe cleanup. |

### Checklist for Writing `andWaitForStateChange`

- [ ] Supplier **only observes**, without re-triggering business logic.
- [ ] Clearly determined whether `S` is `Optional`, boolean, enum, DTO, number, or collection.
- [ ] Predicate describes the **target business state**, not merely non-`null` when that is insufficient.
- [ ] Given data is committed when listeners in another transaction must read it.
- [ ] When no record exists yet, the supplier returns a sensible state without throwing unexpected exceptions.
- [ ] Ends with terminal operation `andVerify(...)` to execute the scenario and assert results.
- [ ] Timeout is finite and sufficient for normal CI latency.
- [ ] Data and events use unique IDs per run; committed side effects have cleanup.
- [ ] Appropriate `@ApplicationModuleTest` scope and datasource selected.
- [ ] Independent `ApplicationModules.verify()` test exists to verify architecture.

## 13. Bringing State Tests into the CI Quality Gate

**Structural testing** and **state testing** catch two different classes of defects.

For module boundaries, you can use the following test (replace `Application` with the real Spring Boot application class):

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void verifiesDependencies() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

It guards against cyclic dependencies, internal package access, and declared module dependency rules. It does not know whether a shipment was written as `READY`.

For behavior, `@ApplicationModuleTest` + `Scenario.andWaitForStateChange` proves final state through a real query. In CI, run the appropriate tests via `./mvnw test` or `./gradlew test` and block merges/deploys on failure. With a DB, ensure automated migrations, a test datasource, reproducible fixtures, and cleanup. Use Testcontainers when transaction/SQL behavior must match the production engine.

A test **passing in CI** should rely on explicit conditions, not machine speed, stale records, or test execution order. Timeouts are not "wait until something happens"; they are bounds to detect regressions in reaching business state.

## 14. Practice Exercises

Suppose `shipping` receives `OrderPaid(orderId)` and processes the shipment.

1. **Detecting false passes:** a query always returns `"PENDING"`. Explain why `andWaitForStateChange(() -> statusQuery.read(id))` can succeed and fix it with a predicate waiting for `"READY"`.
2. **Optional:** a listener creates the shipment asynchronously. Write a supplier returning `Optional<ShipmentView>` and have the test finish when the record exists. Then update the test to wait for `status = READY`.
3. **Boolean:** use `repository.existsById(orderId)` as the supplier. Compare the behavior of `false` vs. `true` with the overload without a predicate.
4. **Stock quantity:** input `available = 10`, event orders 3 units. Write a test that only passes when available equals 7; explain why a non-null `Integer` is too weak a criterion.
5. **Given transaction:** create a `PENDING` shipment via repository inside a `@Transactional` test. The listener updates it in a separate transaction. Predict the likely failure and propose how to commit the fixture before the stimulus.
6. **Return value:** `shippingService.requestShipment` returns `UUID`. Use `stimulate(Supplier<UUID>)` and `andVerify((state, result) -> ...)` to assert the DB row has the same ID.
7. **Regression:** modify the handler to only publish `ShipmentRequested` without writing to the DB. How do the event test and state test react?
8. **Architectural boundary:** the shipping module accesses `com.acme.order.internal`. Which check detects this violation and why might the state test still pass?

**Answer hints:** (1) the string `PENDING` is non-null; (2) `Optional` proves presence, but status needs a predicate; (3) only boolean `true` completes; (4) `10` is also non-null so you must check equality to `7`; (5) check commit boundaries and transaction propagation; (6) two-arg callback receives state first, stimulus result second; (7) the DB test catches a bug a pure event test can miss; (8) use `ApplicationModules.verify()`.

## References

- [Spring Modulith – Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): test scenarios and state-change waiting examples.
- [Spring Modulith – Scenario.When API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.html): the two `andWaitForStateChange` overloads, `forStateChange`, timeout, and cleanup.
- [Spring Modulith – Scenario.When.StateChangeResult API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.StateChangeResult.html): overloads of `andVerify`, `andVerifyEvents`, and `andExpect`.
- [Spring Modulith – Scenario API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html): `publish` and `stimulate`.
- [Spring Modulith – Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener` and event-based inter-module communication.
- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): verifying dependency boundaries with `ApplicationModules.verify()`.
