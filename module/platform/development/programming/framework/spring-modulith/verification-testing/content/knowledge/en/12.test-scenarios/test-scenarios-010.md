# Timeouts and Causes of Scenario Failures

## 1. What Does a Timeout in `Scenario` Actually Tell Us?

The **SPRING_MODULITH_VERIFICATION_TESTING** module builds skills for verifying architectural boundaries with `ApplicationModules`, inter-module dependency rules, and behavioral testing with `@ApplicationModuleTest`. In the **Scenario** chapter, a key task is distinguishing **wrong application behavior** from **tests observing the wrong thing or observing too early**, especially when asynchronous events and databases are involved.

For example, a test waits 3 seconds for `ShipmentBooked(orderId)` and never receives it. That outcome tells us only one thing:

> **Within the observation window, the test did not find an event matching all declared conditions.**

It **does not by itself prove** the application never published the event. Several other possibilities lead to the exact same symptom:

- The listener was not bootstrapped in the `@ApplicationModuleTest` Spring context.
- The listener only runs after commit, yet the event-publishing transaction never committed or did not exist.
- The listener ran and published a **different event class** from the one awaited.
- The event had the right type, yet `matching(...)` filtered on the wrong `orderId` or payload field.
- The listener threw an exception on an asynchronous thread, so the scenario received no outcome.
- The event truly occurred, but arrived **after the deadline** due to slow database/executor execution.
- The test used an event arrival to infer committed DB state while the transaction had not yet finished.

Diagnosing timeouts must move from **stimulus → transaction → listener → event/state → matcher → assertion**, never starting by blindly bumping the timeout.

```mermaid
flowchart TD
    A["Scenario timeout / failure"] --> B{"Did stimulus run successfully?"}
    B -->|"No"| C["Fix Given data, bean call, exceptions"]
    B -->|"Yes"| D{"Is listener present in test context?"}
    D -->|"No"| E["Check @ApplicationModuleTest and bootstrap mode"]
    D -->|"Yes"| F{"Proper transaction / commit?"}
    F -->|"No"| G["Prepare committed Given; check event listener phase"]
    F -->|"Yes"| H{"Raw event or state present?"}
    H -->|"No"| I["Handler logs, async errors, DB, executor, external API"]
    H -->|"Yes"| J{"Matcher / predicate correct?"}
    J -->|"No"| K["Check event type, orderId, status, payload"]
    J -->|"Yes"| L["Check deadline, polling, CI latency"]
```

## 2. Identifying Which Phase Failed

A `Scenario` test typically passes through these phases:

1. **Given:** create input data or initial state.
2. **When / stimulus:** `scenario.publish(...)` or `scenario.stimulate(...)`.
3. **Wait:** wait for an event via `andWaitForEventOfType(...)` or wait for state via `andWaitForStateChange(...)`.
4. **Then / verify:** execute a terminal operation such as `toArriveAndVerify(...)` or `andVerify(...)`.
5. **Cleanup:** delete test data and side effects.

| Failure Phase | Typical Symptoms | Meaning |
| --- | --- | --- |
| **Given** | SQL errors, missing foreign keys, duplicate fixtures, bean setup errors. | Valid preconditions were never established. |
| **Stimulus** | `IllegalArgumentException`, `DataIntegrityViolationException`, service exceptions. | Initial action failed; not necessarily a timeout. |
| **Wait for event** | Deadline expires with no event matching **both type and matcher**. | Could be event emission, listener registration, transaction, matcher, or deadline. |
| **Wait for state** | Supplier never returns a value satisfying the predicate. | Could be missing DB write, uncommitted transaction, stale snapshot, or wrong predicate. |
| **Verify** | AssertJ/JUnit reports actual value differs from expectation. | Completion signal was observed, but business content was wrong. |
| **Cleanup** | Delete errors, foreign keys, late writes, wrong cleanup transaction. | The scenario may have behaved properly, yet cleanup fails or destabilizes subsequent tests. |

Exact exception types depend on Spring Modulith, Awaitility, Spring Framework versions, and how the framework wraps errors. When waiting times out, the stack trace may show an Awaitility timeout error; **do not rely solely on the exact exception class name** to deduce the cause. Look for the root cause in stack traces and handler logs.

## 3. Configuring Timeouts with the Right API and Intent

Spring Modulith supports customizing wait durations on `Scenario.When<T>`. Two common forms:

### 3.1. `andWaitAtMost(Duration)`

```java
import java.time.Duration;

scenario.publish(new OrderPaid(orderId))
        .andWaitAtMost(Duration.ofSeconds(5))
        .forEventOfType(ShipmentBooked.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArriveAndVerify(event ->
                assertThat(event.carrier()).isEqualTo("STANDARD"));
```

`andWaitAtMost(...)` sets the maximum wait window for **observing the outcome**. `forEventOfType(...)` specifies the event type after the timeout step. This chain needs a terminal operation such as `toArriveAndVerify(...)` to execute.

### 3.2. `customize(...)`

```java
scenario.publish(new OrderPaid(orderId))
        .customize(wait -> wait.atMost(Duration.ofSeconds(5)))
        .andWaitForEventOfType(ShipmentBooked.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArrive();
```

`customize(...)` accepts a configuration function for `org.awaitility.core.ConditionFactory` and is useful when tuning multiple wait options. When you only need to set a max wait time, `andWaitAtMost(...)` is easier to read.

**Principle:** a timeout is a **verification bound**, not a guarantee that the event will arrive within that window and not a production SLA. A broken listener will not be fixed by `Duration.ofSeconds(30)`.

### 3.3. For State Tests

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitAtMost(Duration.ofSeconds(5))
        .forStateChange(
                () -> shipmentQuery.statusOf(orderId),
                state -> state.filter("READY"::equals).isPresent())
        .andVerify(state ->
                assertThat(state).contains("READY"));
```

`shipmentQuery.statusOf(...)` here is an illustrative query bean returning `Optional<String>`. If no record exists yet, it returns `Optional.empty()`; if it exists as `PENDING`, the predicate is not satisfied so Scenario continues polling. Use `andWaitForStateChange(...)` directly when you do not need to configure `andWaitAtMost(...)`.

## 4. Complete Example: One Input Event, One Outcome Event

We use a two-module system:

- `order` publishes `OrderPaid` when payment completes.
- `shipping` receives `OrderPaid`, writes a shipment record, and publishes `ShipmentBooked`.

These code snippets form a **learning model ready to adapt to a project**; running them for real requires a Spring Boot application, Spring Modulith test starter, datasource, migrations, and transaction manager.

### 4.1. Event from the Order Module

`com/acme/order/OrderPaid.java`:

```java
package com.acme.order;

import java.util.UUID;

public record OrderPaid(UUID orderId) {}
```

`OrderPaid` in the root package is a public contract under the default module model. If placed in a subpackage, expose it via a public API or `@NamedInterface`; do not import internal packages of another module.

### 4.2. Outcome Event from Shipping

`com/acme/shipping/ShipmentBooked.java`:

```java
package com.acme.shipping;

import java.util.UUID;

public record ShipmentBooked(UUID orderId, String carrier) {}
```

### 4.3. Repository Saving Data

Illustrative schema:

```sql
CREATE TABLE shipments (
    order_id VARCHAR(36) PRIMARY KEY,
    status   VARCHAR(32) NOT NULL
);
```

Simple repository using Spring JDBC:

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

    void insertReady(UUID orderId) {
        jdbc.update(
                "INSERT INTO shipments(order_id, status) VALUES (?, ?)",
                orderId.toString(), "READY");
    }

    Optional<String> findStatus(UUID orderId) {
        List<String> rows = jdbc.query(
                "SELECT status FROM shipments WHERE order_id = ?",
                (rs, index) -> rs.getString("status"),
                orderId.toString());

        return rows.stream().findFirst();
    }

    void delete(UUID orderId) {
        jdbc.update(
                "DELETE FROM shipments WHERE order_id = ?",
                orderId.toString());
    }
}
```

`findStatus` returns `Optional.empty()` when no row exists yet, avoiding throwing `EmptyResultDataAccessException` on every poll.

### 4.4. Listener Processing After Commit

`com/acme/shipping/ShippingListener.java`:

```java
package com.acme.shipping;

import com.acme.order.OrderPaid;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ShippingListener {

    private final ShipmentRepository shipments;
    private final ApplicationEventPublisher events;

    ShippingListener(ShipmentRepository shipments,
                     ApplicationEventPublisher events) {
        this.shipments = shipments;
        this.events = events;
    }

    @ApplicationModuleListener
    public void on(OrderPaid paid) {
        shipments.insertReady(paid.orderId());
        events.publishEvent(
                new ShipmentBooked(paid.orderId(), "STANDARD"));
    }
}
```

`@ApplicationModuleListener` is shorthand for **asynchronous, transactional, after-commit processing in a dedicated transaction**. With Spring's event publisher, `ShipmentBooked` may be emitted **before the shipment-writing transaction commits**. That is why you must clearly distinguish whether a test waits for **an event** or **committed state**.

### 4.5. Event-Waiting Test

`src/test/java/com/acme/shipping/ShippingScenarioTests.java`:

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
import org.springframework.transaction.support.TransactionTemplate;

@ApplicationModuleTest
class ShippingScenarioTests {

    @Autowired ShipmentRepository shipments;
    @Autowired TransactionTemplate transactions;

    @Test
    void publishesBookedEvent(Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        scenario.publish(new OrderPaid(orderId))
                .andCleanup(() -> transactions.executeWithoutResult(tx ->
                        shipments.delete(orderId)))
                .andWaitAtMost(Duration.ofSeconds(5))
                .forEventOfType(ShipmentBooked.class)
                .matchingMappedValue(ShipmentBooked::orderId, orderId)
                .toArriveAndVerify(event ->
                        assertThat(event.carrier()).isEqualTo("STANDARD"));
    }
}
```

**Verified:** the shipping module receives the input event and emits `ShipmentBooked` with the right `orderId` and `carrier` within the wait limit.

**Not yet verified:** that the DB definitely committed at the moment of `toArriveAndVerify`. In this example, the listener publishes the event inside its transaction; the test may observe the event while the transaction is still open. Thus, if the contract requires committed data, use a dedicated state test.

**Cleanup note:** if the listener's transaction has not committed when the test sees the event, the deletion callback may race with the running transaction. In real projects, use a stronger completion signal (see section 5) or an isolated test-database strategy when you must guarantee cleanup does not run ahead of the listener.

## 5. State-Waiting Test: Avoiding Timeouts Caused by Wrong Conditions

Using the repository from section 4, a test can wait for the `READY` state:

```java
@Test
void persistsReadyShipment(Scenario scenario) {
    UUID orderId = UUID.randomUUID();

    scenario.publish(new OrderPaid(orderId))
            .andCleanup(() -> transactions.executeWithoutResult(tx ->
                    shipments.delete(orderId)))
            .andWaitForStateChange(
                    () -> shipments.findStatus(orderId),
                    status -> status.filter("READY"::equals).isPresent())
            .andVerify(status ->
                    assertThat(status).contains("READY"));
}
```

Benefits of this approach:

- Independent of whether `ShipmentBooked` was published before or after commit.
- The supplier queries repeatedly and succeeds only when `READY` is visible.
- `andVerify(...)` checks the exact value that satisfied the wait condition.
- Can be extended with assertions on `orderId` and other DB columns.

**Why use a predicate?** If the repository already holds a `PENDING` row, `andWaitForStateChange(() -> shipments.findStatus(orderId))` stops waiting as soon as it sees `Optional.of("PENDING")`. When the test then asserts `READY`, an assertion failure happens immediately rather than a timeout. A concrete predicate waits for the actual target business state.

When the supplier returns `String`, `Integer`, `List`, or a DTO, never assume the framework knows which state means "complete". Any non-`null` object satisfies the default check even before business completion.

## 6. First Failure Category: Mismatched Event Type and Matcher

### 6.1. Waiting for the Wrong Output Event

Wrong target:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(OrderPaid.class)
        .toArrive();
```

The test only needs to see **the event it published itself**, without proving `ShippingListener` handled anything. This can be a **false pass**, not a timeout.

Another mistake:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentDispatched.class)
        .toArrive();
```

In the example from section 4, the listener only publishes `ShipmentBooked` and never publishes `ShipmentDispatched`. This waits on the wrong contract and times out; `ShipmentDispatched` is an illustrative type **not yet implemented**.

Correct:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentBooked.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArrive();
```

### 6.2. Event Arrives, but Matcher Is Wrong

Suppose the listener publishes `ShipmentBooked(UUID_A, "STANDARD")` while the test filters for `UUID_B`:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentBooked.class)
        .matching(event -> event.orderId().equals(otherOrderId))
        .toArrive();
```

The scenario can time out **even though the listener published the event**, because the event does not satisfy the filter.

**How to diagnose:**

1. Check the ID fed into the stimulus.
2. Check the ID received by the listener and the ID emitted in the output event.
3. Check that the matcher uses the right variable, not a hardcoded ID from another fixture.
4. When needed, separate **matching by ID** from **asserting payload** so failure messages stay clear.

Good example:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentBooked.class)
        .matchingMappedValue(ShipmentBooked::orderId, orderId)
        .toArriveAndVerify(event ->
                assertThat(event.carrier()).isEqualTo("STANDARD"));
```

If `carrier` is wrong, the test fails on an explicit assertion. If you fold `carrier == "STANDARD"` into the matcher, the test may only report a timeout and hide payload details.

### 6.3. Waiting for an Event from an Unbootstrapped Module

`@ApplicationModuleTest` defaults to booting the module containing the test class in `STANDALONE` mode. If the test lives in `order` while the output event is produced only by a listener in `shipping`, the current Spring context may **not contain the shipping listener**.

Check:

- Which module package does the test reside in?
- Which module's bean publishes the output event?
- Is the bootstrap mode `STANDALONE`, `DIRECT_DEPENDENCIES`, or `ALL_DEPENDENCIES`?
- Is the event-consuming module actually enabled in the context?

`ALL_DEPENDENCIES` only expands the tree of **modules that the module under test depends on**; it does not automatically boot every downstream event-consuming module in the reverse direction. Place reaction tests in **the receiving module** with `Scenario.publish(inputEvent)`, or choose a broad enough integration scope if a multi-module workflow is required.

## 7. Second Failure Category: Transactions and After-Commit Listeners

A classic timeout:

```java
@Test
void fragileTest() {
    publisher.publishEvent(new OrderPaid(orderId));
    // @ApplicationModuleListener handler may not be invoked at all.
}
```

`@ApplicationModuleListener` acts as a transactional listener running asynchronously after commit in its own transaction. If test code publishes `OrderPaid` **outside a transaction**, default `@TransactionalEventListener` listeners may never be triggered.

**`Scenario.publish(...)` solves this** by running the stimulus in a new transaction so transactional callbacks get a proper commit point. However, it cannot fix on its own:

- The source transaction rolling back because the service threw an exception.
- A misconfigured listener or unregistered bean.
- The listener throwing an exception inside its own transaction.
- Unavailable datasource or transaction manager infrastructure.

### 7.1. Uncommitted Given

Suppose a test prepares data like this:

```java
@Transactional
@Test
void canTimeoutIfGivenIsInvisible(Scenario scenario) {
    orders.insertPaidOrder(orderId); // Inside JUnit's transaction, uncommitted.

    scenario.publish(new OrderPaid(orderId))
            .andWaitForEventOfType(ShipmentBooked.class)
            .toArrive();
}
```

This snippet illustrates a bug: a listener in another transaction may **not see the order** sitting inside JUnit's uncommitted transaction. The test can time out or the handler may fail depending on application logic.

Cleaner fixture preparation:

```java
transactions.executeWithoutResult(tx ->
        orders.insertPaidOrder(orderId));

scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentBooked.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArrive();
```

`orders` is a project-defined test repository. Assuming `executeWithoutResult` runs **outside an enclosing transaction**, `TransactionTemplate`'s new transaction commits when the callback returns. If the test itself carries `@Transactional` and `TransactionTemplate` uses default `REQUIRED` propagation, it may **join the uncommitted transaction**. When isolation is needed, use `PROPAGATION_REQUIRES_NEW` or structure setup without an enclosing transaction.

**Distinction:** **committed** Given data is required when async listeners need to read it; not every test needs SQL seeding. For `ShippingListener` relying solely on `OrderPaid.orderId`, you do not need to populate an `orders` table beforehand.

### 7.2. Event Appears Before DB Commit

Inside the listener:

```java
shipments.insertReady(paid.orderId());
events.publishEvent(new ShipmentBooked(paid.orderId(), "STANDARD"));
```

The `publishEvent` call may occur **inside an open transaction**. Consequently:

- `andWaitForEventOfType(ShipmentBooked.class)` can succeed.
- A DB query from another transaction might not see `READY` yet.
- If the listener's transaction rolls back after publishing the event, the event was observed yet the DB lacks the final state.

If the contract is "committed data", verify with `andWaitForStateChange(...)` instead of substituting event arrival.

## 8. Third Failure Category: Suppliers and Predicates When Waiting for State

Not every "state-wait timeout" is caused by a slow listener.

### 8.1. Query Never Reads Fresh Data

The supplier must **read fresh state** on every poll:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(
                () -> shipments.findStatus(orderId),
                value -> value.filter("READY"::equals).isPresent())
        .andVerify(value -> assertThat(value).contains("READY"));
```

Wrong example:

```java
Optional<String> captured = shipments.findStatus(orderId);

scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(
                () -> captured,
                value -> value.filter("READY"::equals).isPresent())
        .andVerify(value -> assertThat(value).contains("READY"));
```

`captured` was read **once before the stimulus**; every poll receives the exact same value. Waiting longer will never observe the new row.

### 8.2. Predicate Too Strict or Wrong Data Type

```java
// DB stores READY, but predicate waits for SHIPPED.
.andWaitForStateChange(
        () -> shipments.findStatus(orderId),
        value -> value.filter("SHIPPED"::equals).isPresent())
```

If the handler only transitions state to `READY`, the scenario times out faithfully per the predicate because **the test expectation mismatches the contract**.

Similarly, checking `count == 2` when the listener only creates one row, or querying an ID different from `orderId`, causes timeouts even when the system works correctly.

### 8.3. Predicate Too Loose Causing False Passes

```java
// Only checks record existence; PENDING also completes the scenario.
scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(
                () -> shipments.findStatus(orderId))
        .andVerify(status -> assertThat(status).isPresent());
```

If the target is `READY`, provide a predicate waiting for `READY`. `Optional.of("PENDING")` is non-empty and satisfies the default completion check.

### 8.4. Supplier Has Side Effects

Never let the supplier **emit events, insert entities, or re-invoke business logic** on each poll. It can inadvertently create multiple orders, multiple shipments, mutate the DB, and cause duplicate key errors itself.

Good:

```java
() -> shipments.findStatus(orderId)
```

Bad:

```java
() -> {
    shippingService.requestShipment(orderId); // Repeats business action on every poll!
    return shipments.findStatus(orderId);
}
```

The supplier should be a fast, side-effect-free observation with appropriate transaction/DB isolation to see committed results.

## 9. Fourth Failure Category: Asynchronous Listener Exceptions

With `@ApplicationModuleListener`, errors inside the handler can happen **on another thread**, after the source transaction has committed. When that happens:

- The test may report only a **timeout** because the outcome event was never emitted.
- JUnit's stack trace may not directly contain the exception thrown inside the handler.
- Logs from the executor, transaction manager, or event publication registry may hold the root cause.
- Events emitted before the handler failed might still appear, while the final outcome is missing.

Example:

```java
@ApplicationModuleListener
public void on(OrderPaid paid) {
    carrierGateway.reserve(paid.orderId()); // External API fails.
    events.publishEvent(
            new ShipmentBooked(paid.orderId(), "STANDARD"));
}
```

If `carrierGateway.reserve` throws, execution never reaches `ShipmentBooked`. Raising the timeout from 5 to 30 seconds cannot fix an external API error.

**Investigation steps:**

1. Log with `orderId` at the start and end of the listener.
2. Find the root exception rather than stopping at Scenario's timeout message.
3. Distinguish a timeout where the listener never ran from one where the listener ran and threw.
4. If using the Event Publication Registry, check whether the listener's publication is pending/failed or completed according to your version.
5. Check the contract: when external integration fails, should the system retry, emit a rejection event, or roll back? Write tests for that branch.

The Event Publication Registry helps track and recover delivery to transactional listeners when **persistence is configured**. It does not by itself guarantee external APIs succeeded or side effects are exactly-once. If retries/resubmissions exist, handlers need idempotency keyed by business identifier.

## 10. Fifth Failure Category: Real Timeouts Caused by the CI Environment

Some logically sound tests only time out when running in CI:

| Infrastructure Cause | Indicative Symptom | Resolution |
| --- | --- | --- |
| Event executor congested | Events arrive very late when running the full suite, fast in isolation. | Check thread pool, queue, scheduling, and parallel tests. |
| DB connection pool exhausted | Threads wait for connections; datasource timeout logs. | Check pool size, locks, hanging transactions, and isolation. |
| Slow database/container startup | Failures cluster at suite start or context bootstrap. | Wait for infrastructure readiness, migrations, and test datasource. |
| Shared fixtures | Test for order A is polluted by order B. | Use unique IDs, cleanup, and isolate data in parallel runs. |
| Flaky mocked external service | Some requests hang or fail intermittently. | Use deterministic test doubles in module tests; separate integration tests. |
| Overly aggressive polling / expensive query | CPU/DB spikes during suite execution. | Use lightweight suppliers and purposeful timeout/poll intervals. |
| CPU/I/O-constrained CI runner | Significantly higher latency than local machines. | Measure real durations, optimize fixtures, pick realistic deadlines. |

**Never default to "changing 3 seconds to 60 seconds"**. Measure latency, check whether real events/state exist and why they are slow, and only then choose a timeout with reasonable headroom.

### Deliberately Customizing Polling

```java
scenario.publish(new OrderPaid(orderId))
        .customize(wait -> wait
                .atMost(Duration.ofSeconds(8))
                .pollInterval(Duration.ofMillis(150)))
        .andWaitForStateChange(
                () -> shipments.findStatus(orderId),
                value -> value.filter("READY"::equals).isPresent())
        .andVerify(value -> assertThat(value).contains("READY"));
```

`customize` exposes Awaitility configuration. Avoid poll intervals that are too small if the supplier executes a heavy DB query, and avoid intervals too large that delay detecting ready results.

When many tests share wait preferences, you can use `ScenarioCustomizer` per Spring Modulith's guide for consistent defaults. Even then, every test must still specify accurate business conditions; a customizer cannot fix a wrong matcher or missing listener.

## 11. Distinguishing Timeouts, Assertion Failures, and Cleanup Failures

These three cases **are not equivalent**:

### A. No Matching Event Arrived

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentBooked.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArrive();
```

If no event meeting the conditions arrives within the allowed window, the Scenario fails in **the wait phase**.

### B. Event Arrived, Wrong Payload

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentBooked.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArriveAndVerify(event ->
                assertThat(event.carrier()).isEqualTo("EXPRESS"));
```

If the handler emits `STANDARD` as in section 4, the event arrives and the matcher passes, yet the assertion fails. This is an **expected-content failure**, not a timeout.

### C. Outcome Correct, Cleanup Failed

```java
scenario.publish(new OrderPaid(orderId))
        .andCleanup(() -> {
            // Example: deleting a shipment blocked by an uncleaned foreign key.
            shipments.delete(orderId);
        })
        .andWaitForEventOfType(ShipmentBooked.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArrive();
```

If cleanup throws an SQL error, the test can be marked failed **after the wait condition already succeeded**. Inspect the stack trace, cleanup transaction, and foreign key relationships; do not tweak the event matcher to fix this error.

Spring Modulith registers cleanup to run after the scenario completes, even on failure. However, do not rely on Scenario's cleanup to remove data created **before Scenario starts** if the Given block itself throws an exception; for that, use `@AfterEach` or a separate test database reset mechanism.

## 12. Logging and Observing the Right Points Without Masking Bugs

When investigating a failing Scenario, log the same **correlation ID** end to end:

```java
@ApplicationModuleListener
public void on(OrderPaid paid) {
    log.info("shipping listener started: orderId={}", paid.orderId());

    shipments.insertReady(paid.orderId());

    events.publishEvent(
            new ShipmentBooked(paid.orderId(), "STANDARD"));

    log.info("shipping listener returned: orderId={}", paid.orderId());
}
```

This illustrates logging; the class needs a project-appropriate `Logger` or logging annotation. Both "started" and "returned" logs prove **the method was called and returned**, but the log at the end of the method **does not necessarily mean the transaction committed**, because the transaction interceptor commits after the callback returns.

Observe purposefully:

| Data to Collect | Helps Answer |
| --- | --- |
| `orderId` in stimulus and handler | Was the right record processed? |
| Actual event class/payload | Which type or field is the test mismatching? |
| Listener / executor thread error logs | Did the handler throw or get delayed? |
| Transaction commit/rollback | Why did an after-commit listener not run or DB not show state? |
| DB query after waiting | Does the row exist, what status does it have, and under which transaction? |
| Event publication registry (if enabled) | Did the tracked listener succeed, fail, or remain pending? |
| Duration from stimulus to event/state | Is the timeout unreasonable or is infrastructure truly slow? |

**Avoid** turning on system-wide DEBUG logging indefinitely in CI. Target relevant loggers/packages, mask sensitive data, and include correlation IDs in key diagnostic messages.

### When Using `PublishedEvents`

`PublishedEvents` helps inspect Spring events recorded during the test:

```java
@Test
void inspectEvents(PublishedEvents events) {
    // Trigger synchronous module behavior within test scope.
    var booked = events.ofType(ShipmentBooked.class)
            .matching(e -> e.orderId().equals(orderId));

    assertThat(booked).hasSize(1);
}
```

This snippet is **illustrative**; `orderId`, stimulus, and beans must be provided in the test class. `PublishedEvents` only shows events recorded **at the moment of query**; with async listeners, immediate assertions may read too early. Use `Scenario` to wait for async outcomes and `PublishedEvents` as an aid when inspecting event sets or differentiating matchers.

## 13. Runbook Table: From Symptom to Root Cause

| Observed Symptom | First Check | Common Cause | How to Fix |
| --- | --- | --- | --- |
| Timeout waiting for `ShipmentBooked` with no handler logs | Test Spring context | Listener out of scope, wrong component scan/module bootstrap | Place test in receiving module or deliberately expand context |
| Handler start log exists, no completion log | Handler exceptions | DB error, external client failure, logic exception | Inspect root cause, mock outbound ports within scope, fix business logic |
| Handler finishes, yet matcher still times out | Payload, `orderId` | Wrong correlation ID, different type, overly strict matcher | Filter by exact ID, assert payload fields separately |
| Event test passes, state test times out | Commit timing | Event published in uncommitted/rolled-back transaction | Wait on DB state, inspect listener transactions |
| State test passes immediately while data is `PENDING` | Default state criterion | Checked only non-null/present Optional | Add `READY` predicate |
| Test keeps timing out even though DB has `READY` | Supplier/read transaction | Cached value, snapshot-pinned query, wrong ID | Query fresh on each poll, check isolation and datasource |
| Timeouts happen only when running many tests | Infrastructure and fixtures | Congested executor, exhausted pool, shared IDs | Optimize suite, isolate fixtures, inspect threads/pools |
| Test fails after valid event arrives | Cleanup stack trace | FK constraint or cleanup running before listener commits | Delete in order, wait for stronger signal, transactional cleanup |
| Test hangs forever by design | Missing finite timeout or wrong polling | Using sleep alone without terminal condition | Use Scenario with deadlines and predicates |
| Test breaks suddenly on build/version upgrade | API or config differences | Spring Modulith/Spring Boot or test context changes | Check version-matched Javadoc and configuration |

This is a list of **prioritized hypotheses**, not an automated diagnostic engine. Actual observations from a given test determine the root cause.

## 14. Designing a Test That Diagnoses Failures Clearly

A good test does not only pass when everything works; it also **pinpoints what went wrong**.

### 14.1. Choose One Business Outcome as the Primary Criterion

If the test verifies "the shipping module publishes `ShipmentBooked`", use event type + ID and then assert payload:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentBooked.class)
        .matchingMappedValue(ShipmentBooked::orderId, orderId)
        .toArriveAndVerify(event ->
                assertThat(event.carrier()).isEqualTo("STANDARD"));
```

If the test verifies "shipment `READY` committed to the DB", use a state query:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(
                () -> shipments.findStatus(orderId),
                status -> status.filter("READY"::equals).isPresent())
        .andVerify(status ->
                assertThat(status).contains("READY"));
```

**Do not use an event as proof of a DB commit** if the listener emits the event before its transaction completes.

### 14.2. Separate Positive Tests and Negative Tests

Success branch: wait for `ShipmentBooked`.

Business failure branch: wait for `ShipmentRejected` if that is the real contract, instead of waiting for `ShipmentBooked` and treating a timeout as "rejection succeeded". A timeout cannot explain the rejection reason.

In Spring Modulith versions providing `EventResult.notToArrive()`, you can verify **no event arrives** within a bounded time window:

```java
scenario.publish(new OrderRejected(orderId))
        .andWaitAtMost(Duration.ofSeconds(1))
        .forEventOfType(ShipmentBooked.class)
        .matching(event -> event.orderId().equals(orderId))
        .notToArrive();
```

`OrderRejected` in this example is an illustrative application event. `notToArrive()` only proves **no matching event arrived within the wait window**, never that a delayed event can never arrive. Check the API of your Spring Modulith version.

### 14.3. If the System Supports Retries

When the event registry or async workers retry, the same `orderId` may be processed again. `toArrive()` typically verifies **at least one** event arrived, not exactly once or in exact order.

If the contract requires no duplicate shipments:

- Add a unique constraint on `order_id` or the corresponding business key.
- Design idempotent handlers.
- Write integration tests verifying the DB holds a single final effect upon redelivery.
- Analyze retries in a dedicated context rather than merely increasing timeouts.

## 15. CI Quality Gate: Blocking Regressions Instead of Hiding Timeouts

In Spring Modulith, behavioral tests must accompany architectural tests:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void noInvalidModuleDependencies() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

`Application.class` is the project's actual Spring Boot application class. `ApplicationModules.verify()` checks module boundaries and dependency rules; it does **not** detect event timeouts. Conversely, `Scenario` does not automatically detect one module importing an internal package of another. The two test suites complement each other.

### Conditions to Enforce in the Pipeline

- Both architectural tests and `@ApplicationModuleTest` run, e.g., via `./mvnw test` or `./gradlew test` per project.
- Test DBs have reproducible migrations and fixtures; use Testcontainers when database engine semantics must match production.
- Event/state wait timeouts have explicit bounds and correlation ID matchers.
- No fixed `Thread.sleep` calls used to "patch" race conditions.
- No tests depend on suite execution order or leftover DB data.
- When a test times out, CI retains necessary logs and stack traces for root-cause analysis.
- Never auto-retry tests indefinitely to force a green pipeline; CI retries should only assist diagnosis, never hide bugs.
- When tests involve external brokers, test at the broker/consumer boundary separately; Spring application event tests are insufficient to prove external message processing.

### Checklist Before Concluding "This Is a Real Timeout Bug"

- [ ] Identified the failing phase: Given, stimulus, wait, verify, or cleanup.
- [ ] Output event and `Class<E>` match the contract.
- [ ] Matcher/predicate uses the right `orderId` and target state.
- [ ] Listener is present in the test's Spring context.
- [ ] Source transaction committed at the right time; required Given data committed.
- [ ] Listener logs show no overlooked root exceptions on async threads.
- [ ] State supplier reads **fresh data**, not a previously captured value.
- [ ] Distinguished event arrival from DB commit.
- [ ] Timeout chosen from real latency, not raised arbitrarily.
- [ ] Cleanup does not error or race with still-running handlers.
- [ ] CI runs `ApplicationModules.verify()` alongside behavioral tests.

## 16. Practice Exercises and Failure Analysis

Based on `OrderPaid`, `ShippingListener`, and `ShipmentBooked`:

1. **Wrong matcher:** The listener emits `ShipmentBooked(orderIdA, "STANDARD")`, while the test filters `orderIdB`. Predict the symptom and fix.
2. **Wrong event type:** The test waits for `ShipmentDispatched.class` while the handler only publishes `ShipmentBooked`. Is this a handler bug or a test expectation bug? When should the handler change?
3. **Uncommitted Given:** Create `OrderEntity` inside a JUnit transaction and have an `@ApplicationModuleListener` read it. Explain why the listener may not see the data and how to seed independently.
4. **Event arrived but DB uncommitted:** The listener inserts a shipment and then emits `ShipmentBooked` in the same transaction. Write an `andWaitForStateChange(...)` test waiting for `READY` instead of asserting DB state inside the event callback.
5. **Wrong predicate:** Database has `PENDING`, and the test calls `andWaitForStateChange(() -> repository.findStatus(id))`. Why might the test exit early? How must the predicate be fixed?
6. **Captured snapshot:** The supplier always returns a `captured` variable read before the stimulus. Even when the handler writes to the DB, the test times out. Fix the supplier to read fresh on every poll.
7. **Async exception:** `carrierGateway.reserve` throws an exception so the listener never publishes the outcome event. Why does raising the timeout not help? Name three places to inspect.
8. **CI only:** Passes locally in 0.2 seconds, sometimes takes 4 seconds in CI. Which timings/bottlenecks would you measure before changing the deadline?
9. **Cleanup:** The shipment deletion callback fails due to a foreign key. Why is this not evidence that `andWaitForEventOfType` failed?
10. **Architectural boundary:** Module `shipping` accesses `com.acme.order.internal.OrderRepositoryImpl` yet Scenarios still pass. Which check catches the bug?
11. **Negative test:** When `OrderRejected` occurs, no shipment may be booked. Should you wait for a rejection event or use `notToArrive()`? State the limitations of each approach.
12. **Idempotency:** `OrderPaid` is processed again. Write a DB check confirming only one shipment exists per `orderId` even when the listener runs multiple times.

**Answer hints:** (1) timeout due to mismatched ID; (2) check against the contract; (3) commit Given before a listener in another transaction reads it; (4) state supplier + `READY` predicate; (5) `Optional.of(PENDING)` satisfies the default check; (6) re-query DB on every poll; (7) handler logs, executor, registry if enabled; (8) executor, DB pool, fixtures, latency; (9) failure occurred after wait; (10) `ApplicationModules.verify()`; (11) rejection events give stronger evidence, negative waits cover a finite window; (12) unique keys and idempotent handling.

## References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `Scenario`, stimulus transactions, event/state conditions, timeouts, and customizers.
- [Spring Modulith — Scenario.When API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.html): `andWaitAtMost`, `customize`, `andWaitForEventOfType`, `andWaitForStateChange`, and `andCleanup`.
- [Spring Modulith — Scenario.When.EventResult API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.EventResult.html): matchers, `toArrive`, `toArriveAndVerify`.
- [Spring Modulith — Scenario.When.StateChangeResult API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.StateChangeResult.html): state predicates and `andVerify`.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener`, transactions, Event Publication Registry, and listener errors.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener` and commit timing.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` protecting architectural boundaries.
