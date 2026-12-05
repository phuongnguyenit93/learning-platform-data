# Designing Scenarios Without Arbitrary Delays

## 1. Goal: Wait on Conditions, Not on the Clock

In the **SPRING_MODULITH_VERIFICATION_TESTING** module, we use `ApplicationModules` and dependency rules to verify Spring Modulith **architectural boundaries**, and `@ApplicationModuleTest`, `Scenario`, event tests, database tests, and integration tests to protect **behavior** against regressions in CI.

In the **Scenario** chapter, a very common mistake is writing:

```java
publisher.publishEvent(new OrderPaid(orderId));
Thread.sleep(2_000);
assertThat(shipments.findStatus(orderId)).contains("READY");
```

The test is assuming: **"After 2 seconds, the system must have finished processing."** Yet no causal link guarantees that:

- If the handler finishes in 20 ms, the test wastes nearly 2 seconds.
- If CI, the DB, or the executor is busier than expected, 2 seconds may still be **too short**.
- If the listener throws an exception, waiting 20 seconds still won't move the data to `READY`.
- If `@ApplicationModuleListener` requires the source transaction to commit while the test publishes outside a transaction, the listener may **never run**, no matter how long you wait.
- If a `PENDING` record already exists and the test only checks "record exists", the test can **falsely pass**.

**Core principle:**

> End the wait only when **the completion condition is observed**; use timeouts as an **upper bound** to report failure, never elapsed time as business proof.

Spring Modulith offers two primary paths:

- **Event-based:** `andWaitForEventOfType(...)` waits for a matching Spring application event.
- **State-based:** `andWaitForStateChange(...)` re-evaluates the supplier's result until the predicate is satisfied.

This lesson guides you through choosing conditions, applying the DSL, and designing tests that remain stable both locally and in CI—without "patching" with arbitrary delays.

## 2. Distinguishing Three Time Concepts

| Concept | Definition | Right / Wrong Example |
| --- | --- | --- |
| **Fixed delay** | Sleep for a duration before checking. | `Thread.sleep(2000)`: *wrong* when you just want to wait for a handler to finish. |
| **Condition-based polling** | Re-read event/state until the criterion succeeds. | `andWaitForStateChange(() -> repo.find(...), predicate)`. |
| **Deadline / timeout** | Maximum duration allowed while waiting for the outcome. | `andWaitAtMost(Duration.ofSeconds(5))`. |

Polling and timeouts work together: if the system **completes early, the test finishes early**; if not yet complete, checking continues within bounds. Timeouts prevent the suite from hanging forever; they **do not replace** success criteria.

```mermaid
sequenceDiagram
    participant T as Test / Scenario
    participant P as Publisher
    participant L as Async listener
    participant D as Database
    T->>P: Given + publish OrderPaid(orderId)
    P-->>T: Source transaction commits
    Note over T: Start bounded wait condition
    T->>D: poll status(orderId)
    D-->>T: PENDING
    L->>D: update status = READY
    T->>D: poll status(orderId)
    D-->>T: PENDING / commit not visible yet
    Note over L,D: Listener transaction commits
    T->>D: poll status(orderId)
    D-->>T: READY
    Note over T: Predicate met: verify immediately, no extra sleep
```

Conditions must describe **something observable through a stable API**, such as the `ShipmentRequested(orderId)` event or a database returning status `READY`. Never treat "the listener started" as equivalent to "the business step completed".

## 3. Given – When – Wait – Then Without Sleep

Designing a Scenario covers four questions:

1. **Given:** is the necessary data present and valid for the module to process?
2. **When:** which specific stimulus triggers the business flow?
3. **Wait:** **which** signal proves the step under test completed?
4. **Then:** does the event payload or final state satisfy **business rules**?

Example:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentRequested.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArriveAndVerify(event ->
                assertThat(event.carrier()).isEqualTo("STANDARD"));
```

No `Thread.sleep`. `Scenario` waits for **the right event and right ID**, then asserts the payload.

With a database:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(
                () -> shipments.findStatus(orderId),
                status -> status.filter("READY"::equals).isPresent())
        .andVerify(status ->
                assertThat(status).contains("READY"));
```

Here, the supplier `shipments.findStatus(orderId)` is called repeatedly to observe state. The predicate accepts only `Optional.of("READY")`, rejecting `Optional.empty()` and `Optional.of("PENDING")`.

**Important:** you must include a terminal operation `toArrive...()` or `andVerify(...)` to execute and verify the scenario. Merely declaring `andWaitForEventOfType(...)` without a terminal operation leaves the test incomplete.

## 4. Choosing the Completion Signal According to the Contract

Not every application should wait on the same kind of signal:

| Contract to Prove | Appropriate Signal | What Is Not Guaranteed |
| --- | --- | --- |
| "The shipping module published a shipment creation request." | `ShipmentRequested` with matching `orderId`. | That the shipping DB committed, or an external broker received the message. |
| "The shipment is in READY status and queryable." | `shipments.findStatus(orderId) == READY`. | That an external carrier generated a tracking number. |
| "The request succeeded through the service API." | `stimulate(() -> service.action(...))` and wait for output event/state. | Steps outside the service's contract. |
| "Order was rejected with an explanation." | `ShipmentRejected` with matching ID, asserting `reason`. | That no late event arrives in the future. |
| "`ShipmentRequested` must not be published within the wait window." | `notToArrive()` with a bounded window, if supported. | Permanent absence of the event. |
| "Broker received the message and consumer processed it." | Broker/consumer integration test with proper ack/effect. | Cannot be inferred solely from Spring application events. |

**Never use the input event type as the completion condition for the receiving module.** If a test calls `publish(new OrderPaid(...))` and waits for `OrderPaid.class`, it can pass immediately from the event the test itself published, even if the shipping listener did nothing. Always wait for **a business-meaningful output event**.

**Never use an arbitrary wall-clock moment ("after 500 ms") as a signal:** runtime duration is not a business value. If a true requirement specifies a 500 ms processing SLA, measure latency with dedicated performance tests in a controlled environment and defined thresholds, instead of mixing it into every unit/integration test.

## 5. Example A: Waiting for an Asynchronous Output Event

Suppose there are two application modules: `com.acme.order` publishes an event upon payment, and `com.acme.shipping` receives it and emits a shipment request.

### 5.1. Events in the Public API

`com/acme/order/OrderPaid.java`:

```java
package com.acme.order;

import java.util.UUID;

public record OrderPaid(UUID orderId) {}
```

`com/acme/shipping/ShipmentRequested.java`:

```java
package com.acme.shipping;

import java.util.UUID;

public record ShipmentRequested(UUID orderId, String carrier) {}
```

`OrderPaid` in the root package of module `order` is a public API under the default package model. If placing event contracts in a subpackage, expose them via an appropriate named interface rather than letting the receiving module import `internal` classes from the publisher.

### 5.2. Asynchronous Listener

`com/acme/shipping/ShippingEventHandler.java`:

```java
package com.acme.shipping;

import com.acme.order.OrderPaid;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ShippingEventHandler {

    private final ApplicationEventPublisher publisher;

    ShippingEventHandler(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    @ApplicationModuleListener
    public void on(OrderPaid paid) {
        // Event-only example: no DB writes or external service calls yet.
        publisher.publishEvent(
                new ShipmentRequested(paid.orderId(), "STANDARD"));
    }
}
```

`@ApplicationModuleListener` is a transactional listener running **after commit**, **asynchronously**, and in a dedicated transaction (`REQUIRES_NEW`). `Scenario.publish(...)` creates an appropriate transaction for the stimulus. Even when the handler runs quickly, the test must not assume `publisher.publishEvent(...)` returning means the final outcome has arrived.

### 5.3. Test Without Fixed Delays

`src/test/java/com/acme/shipping/ShippingEventScenarioTests.java`:

```java
package com.acme.shipping;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.UUID;

import com.acme.order.OrderPaid;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class ShippingEventScenarioTests {

    @Test
    void publishesShipmentRequestEventually(Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        scenario.publish(new OrderPaid(orderId))
                .andWaitAtMost(Duration.ofSeconds(5))
                .forEventOfType(ShipmentRequested.class)
                .matchingMappedValue(
                        ShipmentRequested::orderId, orderId)
                .toArriveAndVerify(event -> {
                    assertThat(event.orderId()).isEqualTo(orderId);
                    assertThat(event.carrier()).isEqualTo("STANDARD");
                });
    }
}
```

**How to read the test:**

- `@ApplicationModuleTest` boots the module containing the test, here `shipping`.
- `Scenario.publish` issues the `OrderPaid` stimulus **once**.
- `andWaitAtMost(...)` sets the **deadline**.
- `forEventOfType(...)` specifies the output event type.
- `matchingMappedValue(...)` selects only the event for the current `orderId`, avoiding accidental matches from other tests.
- `toArriveAndVerify(...)` executes the chain and asserts the event payload.

There is no sleep even though the listener executes on another thread. When the event arrives early, the test finishes early. When the event fails to arrive before the deadline, the test fails so we can investigate why.

**Limitation:** this example listener only emits a Spring event within the context. This test does not prove Kafka/RabbitMQ received a message or the DB was updated. If a handler has durable side effects, you need a cleanup strategy and/or post-commit state waiting as in example B.

## 6. Example B: Waiting for DB State to Reach Final Condition

A real application may need to verify:

> When `OrderPaid(orderId)` is received, the shipment projection transitions from `PENDING` to `READY` and the listener transaction has committed.

To distinguish **event emitted** from **DB ready**, use a predicate reading the repository.

This is an **alternative variant** to the event-only listener in section 5. Do not register both beans listening to the same `OrderPaid` in one demo unless explicitly required by the business design.

### 6.1. Illustrative Schema

```sql
CREATE TABLE shipment_projection (
    order_id VARCHAR(36) PRIMARY KEY,
    status   VARCHAR(32) NOT NULL
);
```

Schema is created by migrations/test database setup. `PENDING` and `READY` are two illustrative application statuses.

### 6.2. JDBC Repository

`com/acme/shipping/ShipmentProjectionRepository.java`:

```java
package com.acme.shipping;

import java.util.List;
import java.util.Optional;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
class ShipmentProjectionRepository {

    private final JdbcTemplate jdbc;

    ShipmentProjectionRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    void insertPending(UUID orderId) {
        jdbc.update(
                "INSERT INTO shipment_projection(order_id, status) "
                + "VALUES (?, ?)",
                orderId.toString(), "PENDING");
    }

    void markReady(UUID orderId) {
        int updated = jdbc.update(
                "UPDATE shipment_projection SET status = ? "
                + "WHERE order_id = ?",
                "READY", orderId.toString());

        if (updated != 1) {
            throw new IllegalStateException(
                    "Missing shipment for order " + orderId);
        }
    }

    Optional<String> findStatus(UUID orderId) {
        List<String> rows = jdbc.query(
                "SELECT status FROM shipment_projection "
                + "WHERE order_id = ?",
                (rs, rowNum) -> rs.getString("status"),
                orderId.toString());

        return rows.stream().findFirst();
    }

    void delete(UUID orderId) {
        jdbc.update(
                "DELETE FROM shipment_projection WHERE order_id = ?",
                orderId.toString());
    }
}
```

`findStatus` returns `Optional.empty()` if no record exists yet. On each poll, the query reads current state instead of reusing a pre-stimulus snapshot.

### 6.3. State-Writing Listener

`com/acme/shipping/ShippingStateHandler.java`:

```java
package com.acme.shipping;

import com.acme.order.OrderPaid;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ShippingStateHandler {

    private final ShipmentProjectionRepository projections;

    ShippingStateHandler(ShipmentProjectionRepository projections) {
        this.projections = projections;
    }

    @ApplicationModuleListener
    public void on(OrderPaid paid) {
        projections.markReady(paid.orderId());
    }
}
```

When executed via `@ApplicationModuleListener`, the update occurs in the listener's transaction. **The expected observation milestone** is not "the listener started" but that the test's query can read `READY` after commit.

### 6.4. Given–When–Wait–Then Test

`src/test/java/com/acme/shipping/ShippingStateScenarioTests.java`:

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
class ShippingStateScenarioTests {

    @Autowired ShipmentProjectionRepository projections;
    @Autowired TransactionTemplate transactions;

    @Test
    void waitsForReadyStateInsteadOfSleeping(Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        // GIVEN: committed fixture so the listener can read it.
        transactions.executeWithoutResult(tx ->
                projections.insertPending(orderId));

        // WHEN / WAIT / THEN:
        scenario.publish(new OrderPaid(orderId))
                .andCleanup(() ->
                        transactions.executeWithoutResult(tx ->
                                projections.delete(orderId)))
                .andWaitAtMost(Duration.ofSeconds(5))
                .forStateChange(
                        () -> projections.findStatus(orderId),
                        status -> status.filter("READY"::equals)
                                .isPresent())
                .andVerify(status ->
                        assertThat(status).contains("READY"));
    }
}
```

This test fully demonstrates eliminating arbitrary delays:

1. **Given:** creates `PENDING` in a transaction committed before the stimulus.
2. **When:** `Scenario.publish` publishes `OrderPaid` in a new transaction.
3. **Wait:** the supplier queries the DB on each poll; the predicate only passes on `READY`.
4. **Then:** asserts the exact value that satisfied the predicate.
5. **Cleanup:** deletes the projection **for that specific `orderId`** in a dedicated transaction.

**Transaction note:** this example assumes the test **does not have an enclosing `@Transactional`**. `TransactionTemplate` with default `REQUIRED` propagation commits when the callback finishes in that case. If the test has an outer transaction, ensure Given runs in a genuinely committed transaction (or deliberately use `REQUIRES_NEW`) so listeners in other transactions can see the row.

The test requires `JdbcTemplate`, a datasource, and the application's transaction manager; migrations must exist in the test environment. It will not run simply by copying Java classes without Spring Boot configuration.

## 7. Why Is "Waiting for Record Existence" Not Enough?

Suppose the database already contains:

```text
order_id = A, status = PENDING
```

If you write:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(
                () -> projections.findStatus(orderId))
        .andVerify(status ->
                assertThat(status).isPresent());
```

then `Optional.of("PENDING")` counts as a state change **sufficient under default criteria**, even though the listener has not updated it to `READY` yet.

Therefore, **choose the predicate based on the business contract**:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(
                () -> projections.findStatus(orderId),
                value -> value.filter("READY"::equals).isPresent())
        .andVerify(value -> assertThat(value).contains("READY"));
```

### Data Types Prone to False Passes

| Supplier Returns | Default Wait Criterion | Criterion Business Rules May Actually Need |
| --- | --- | --- |
| `Optional<String>` | Optional is present | Present **and** equal to `READY`. |
| `String` / enum | Non-`null` | Exact `READY` or `COMPLETED`. |
| `Integer` | Non-`null`, including `0` | `count >= expected`. |
| `List<Shipment>` | Non-`null`, including empty list | Contains the right shipment or enough elements. |
| `Boolean` / `boolean` | `true` | Usually appropriate if the boolean semantics are clear. |
| DTO / record | Non-`null` | Has matching aggregate ID and final status. |

With a record:

```java
record ShipmentSnapshot(UUID orderId, String status) {}

scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(
                () -> projectionQuery.snapshot(orderId),
                value -> value != null
                        && value.orderId().equals(orderId)
                        && "READY".equals(value.status()))
        .andVerify(value ->
                assertThat(value.status()).isEqualTo("READY"));
```

`projectionQuery.snapshot(...)` is an application-provided bean/query, not a built-in Spring Modulith API. The supplier must **read fresh** on every poll and avoid side effects.

## 8. Two More Anti-Patterns: Stale Snapshots and Polling with Side Effects

### 8.1. Snapshot Read Only Once

Wrong:

```java
Optional<String> captured = projections.findStatus(orderId);

scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(
                () -> captured,
                status -> status.filter("READY"::equals).isPresent())
        .andVerify(status ->
                assertThat(status).contains("READY"));
```

Even though the DB gets updated, the supplier always returns **the same `captured` variable**. Polling can never see the new state and eventually times out.

Right:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(
                () -> projections.findStatus(orderId),
                status -> status.filter("READY"::equals).isPresent())
        .andVerify(status ->
                assertThat(status).contains("READY"));
```

### 8.2. Re-Triggering Business Logic on Every Poll

Wrong:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(() -> {
            shippingService.requestShipment(orderId); // Repeated multiple times!
            return projections.findStatus(orderId);
        })
        .andVerify(status -> assertThat(status).isPresent());
```

`shippingService` is a hypothetical application port. This code can create multiple shipments, emit multiple events, and cause unique constraint errors because the supplier runs **many times**.

**The supplier must be purely observational**: fast queries, low resource cost, and zero business side effects. The stimulus is triggered **once** via `publish(...)` or `stimulate(...)`; never hide that trigger inside the wait condition.

### 8.3. Busy Loops Instead of Sleep Are Also Bad

```java
// Avoid: active loop, no deadline, burns CPU.
while (!"READY".equals(projections.findStatus(orderId)
        .orElse(null))) {
    // spin
}
```

Even without `Thread.sleep`, this loop is still wrong: it has no deadline, pegs CPU, hammers the DB, and provides no helpful diagnostic signal.

**`Scenario` already provides condition-based polling and timeouts**—there is no need to write manual wait loops.

## 9. Purposefully Customizing Timeouts and Polling Intervals

### 9.1. `andWaitAtMost(...)`

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitAtMost(Duration.ofSeconds(5))
        .forStateChange(
                () -> projections.findStatus(orderId),
                value -> value.filter("READY"::equals).isPresent())
        .andVerify(value -> assertThat(value).contains("READY"));
```

`andWaitAtMost` sets a cap; it does not force the test to sleep for a full 5 seconds. If state arrives sooner, waiting finishes early.

### 9.2. `customize(...)` with Awaitility

```java
scenario.publish(new OrderPaid(orderId))
        .customize(wait -> wait
                .atMost(Duration.ofSeconds(6))
                .pollInterval(Duration.ofMillis(150)))
        .andWaitForStateChange(
                () -> projections.findStatus(orderId),
                value -> value.filter("READY"::equals).isPresent())
        .andVerify(value -> assertThat(value).contains("READY"));
```

`customize(Function<ConditionFactory, ConditionFactory>)` lets you configure the Awaitility `ConditionFactory` of a specific Scenario.

**Notes:**

- `pollInterval` sets **the interval between checks**, not a fixed delay **before the test asserts**.
- Polling too frequently with heavy SQL queries increases DB load and makes tests unpredictable.
- Polling too infrequently increases latency before detecting ready state.
- Without a clear reason, prefer the framework's defaults and adjust only the deadline.
- Tuning timeouts or poll intervals cannot fix wrong matchers, unregistered listeners, or missing commits.

### 9.3. Using `ScenarioCustomizer` Across a Suite When Consistency Is Needed

If many tests share the same environment characteristics, Spring Modulith supports `ScenarioCustomizer` (a JUnit extension) to set waiting policies per test class or method. This is cleaner than copying the same duration across the suite.

However, **a global policy should not blur differences between contracts**. For example, containerized DB tests may need longer deadlines than event-only tests; an overly broad global config delays detecting regressions.

## 10. A Deadline Is a Budget, Not a Speed Guarantee

When deciding between `Duration.ofSeconds(5)` and `Duration.ofSeconds(10)`, answer:

1. **Which steps does the completion condition include?** Source transaction commit, executor queue, listener execution, DB transaction, query snapshot...
2. **How long does processing normally take in CI?** Do you have measured latencies or real timestamp logs?
3. **Is this slowness legitimate or a sign of a bug?** A slow external API is not always appropriate inside a standalone application module test.
4. **If the deadline expires, does the test provide enough diagnostic info?** Correlation ID, handler root cause, DB status, and transaction errors.
5. **Will the suite multiply waiting times?** Many tests each waiting a full 10 seconds when failing slows down pipelines; choosing strong signals and sensible deadlines speeds up debugging.

A practical rule of thumb (not a Spring Modulith standard) is: derive deadlines from **observed latency and CI variance**, add reasonable headroom, and revisit as the environment changes. **No single value like 1 s, 5 s, or 30 s fits every project.**

Distinguish **correctness testing** from **performance testing**:

- A Scenario with a timeout checks "does the event/state satisfy the contract within a bounded window?".
- Benchmarks use controlled environments to measure latency/SLAs separately. Never judge absolute performance from a shared CI runner.

## 11. DB State, Transactions, and "Event Seen" Are Not Synonymous

In Spring Modulith:

- `Scenario.publish(...)` and `stimulate(...)` run the stimulus inside a new transaction to support transactional event listeners.
- `@ApplicationModuleListener` executes after commit and asynchronously in its own transaction.
- A listener may **emit an output event before its DB-updating transaction commits**.

Therefore:

```java
// Listener is inside its own transaction:
projectionRepository.markReady(orderId);
publisher.publishEvent(new ShipmentRequested(orderId, "STANDARD"));
// Listener transaction may not have committed at publish time.
```

If a test waits for `ShipmentRequested` and **immediately** queries the DB inside `toArriveAndVerify(...)`, it may see the event while the DB still shows `PENDING` because transaction B hasn't committed yet. That is not a polling bug; **the test signal does not yet represent the desired state**.

To test:

- **Event contract:** `andWaitForEventOfType(ShipmentRequested.class)`.
- **Database readiness:** `andWaitForStateChange(() -> findStatus(...), predicate READY)`.
- **Broker integration:** verify broker/consumer through dedicated test infrastructure if required.

### Given Must Commit Before Listeners Read It

Never build fixtures inside an `@Transactional` test assuming async listeners in another transaction will see uncommitted rows.

```java
// GIVEN in a transaction completed before the stimulus:
transactions.executeWithoutResult(tx ->
        projections.insertPending(orderId));

// WHEN / WAIT managed by Scenario:
scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(
                () -> projections.findStatus(orderId),
                status -> status.filter("READY"::equals).isPresent())
        .andVerify(status -> assertThat(status).contains("READY"));
```

`TransactionTemplate` in this example must run outside an enclosing transaction, as in section 6. When the test already has an open transaction, `REQUIRED` propagation joins it instead of committing immediately. When isolation is needed, configure a dedicated transaction appropriately.

**Cleanup is mandatory once fixtures and side effects commit.** An `@Transactional` test method normally rolls back the framework-managed test transaction, not the new transactions opened by `Scenario` or listeners.

## 12. Cleaning Up at the Right Time Without Creating New Race Conditions

An event-waiting test may finish before the listener commits to the DB. If cleanup runs as soon as the event arrives, deleting the record can race with the listener's transaction.

Decision table:

| Situation | Appropriate Milestone to Start Cleanup |
| --- | --- |
| Handler only emits Spring events, no DB writes | After the matching event is asserted. |
| Handler writes DB and emits event inside an uncommitted transaction | After **DB state has been observed** or a reliable post-commit signal completes. |
| Handler spawns secondary async tasks | After all tasks needing cleanup finish, or use isolated test DBs/resources. |
| Handler writes multiple FK-dependent tables | After all relevant transactions commit, deleting in FK order. |
| System uses retries / event registry | Account for idempotency, redelivery, and appropriately scoped cleanup. |

Example:

```java
scenario.publish(new OrderPaid(orderId))
        .andCleanup(() -> transactions.executeWithoutResult(tx ->
                projections.delete(orderId)))
        .andWaitForStateChange(
                () -> projections.findStatus(orderId),
                status -> status.filter("READY"::equals).isPresent())
        .andVerify(status ->
                assertThat(status).contains("READY"));
```

`andCleanup(...)` registers a callback to run when the Scenario finishes (even on failure). It **does not guarantee** deleting data created outside Scenario. If Given is created beforehand and setup throws before registering cleanup, you need fallback mechanisms like `@AfterEach`/test database reset.

Never use `deleteAll()` on a shared database when tests run in parallel. Delete by exact `orderId` or give each test suite its own database/schema.

## 13. Independent of Execution Order and Other Tests

A Scenario without sleep can still be flaky if observation criteria are not isolated.

For example, tests A and B both publish `ShipmentRequested`, yet B waits only by type:

```java
scenario.publish(new OrderPaid(orderIdB))
        .andWaitForEventOfType(ShipmentRequested.class)
        .toArrive();
```

If A's event arrives late, B can pass before B has even finished processing.

Fix:

```java
scenario.publish(new OrderPaid(orderIdB))
        .andWaitForEventOfType(ShipmentRequested.class)
        .matchingMappedValue(ShipmentRequested::orderId, orderIdB)
        .toArrive();
```

**Inputs must be independent** (`UUID.randomUUID()`, fixtures per unique business key), **wait conditions must filter the exact instance**, and **cleanup must not touch other tests' data**.

`@ApplicationModuleTest` uses Spring TestContext, so contexts can be cached. Singletons/caches, DBs, and executors are not necessarily recreated per method. Never store mutable test state in `static` fields or in a singleton lacking a reset strategy.

If the application sets `spring.modulith.test.thread-bound-published-events` to scope captured events by thread, keep in mind executors may reuse thread pools; that property **does not replace** correlation IDs and fixture isolation.

## 14. Flaky Symptoms and Root Causes

| Symptom | How Delays Mislead | Condition-Based Fix |
| --- | --- | --- |
| Passes locally, fails in CI when DB is slow | `sleep(500)` was too short in CI. | Wait on query returning final state with suitable timeout. |
| Every test is slow despite fast handlers | `sleep(3000)` always wastes 3 seconds. | Wait on event/state; exit as soon as condition is met. |
| Listener never runs due to missing transaction | Increasing sleep is futile. | Use `Scenario.publish`/`stimulate` and valid transactions. |
| Right event type, wrong ID | Longer sleep still waits for a non-matching outcome. | Filter by correlation ID and assert payload. |
| Test waits for record existence, passes on `PENDING` | Sleep may mask the transition window. | Predicate waiting for `READY`. |
| DB committed yet test times out | Supplier holds stale snapshot or read transaction hides new commit. | Re-query on every poll; check transaction/isolation. |
| Event wait passes yet DB assertion fails | Event arrived before commit. | Wait on DB state as completion criterion. |
| Parallel runs produce false passes | Another test's event arrives during the sleep window. | Match by unique ID, clean up safely. |
| Listener throws on async thread | Sleep hides root cause and lengthens timeouts. | Inspect logs/executor/registry and fix handler. |
| Test never returns | Busy loop with no timeout. | Scenario polling with bounded deadline. |
| Mocked external API has random latency | Timing depends on external behavior. | Controlled boundary mocks, separate integration tests. |
| Cleanup hits FK errors or races | Waiting an arbitrary delay that ignores commit timing. | Wait for true completion signal, clean up inside transaction. |

### Investigation Procedure on Timeout

1. **Was the stimulus actually executed?** Did a terminal operation trigger `publish` or `stimulate`?
2. **Is the listener in the Spring context?** `@ApplicationModuleTest` boots the module containing the test by default.
3. **Did the source transaction commit?** Default `@TransactionalEventListener` runs only after commit when a transaction exists.
4. **Did the listener throw an exception?** Check async thread logs, DB errors, and the event registry if enabled.
5. **Is the awaited signal right?** Output event type, `orderId`, status predicate.
6. **Does the supplier re-read state?** No captured snapshots, no stale caches.
7. **Is the deadline reasonable?** Based on measured latency, never bumped before fixing the issues above.
8. **Did cleanup cover all side effects?** Do not let late tasks pollute the next test.

## 15. Negative Tests: Exceptions Need a Bounded Wait Window

Not every requirement has a positive event or state. For example:

> When an order is rejected, **`ShipmentRequested` must not be published** within the defined processing window.

Spring Modulith offers `EventResult.notToArrive()` to check **the absence of a matching event within a bounded period**:

```java
scenario.publish(new OrderRejected(orderId))
        .andWaitAtMost(Duration.ofSeconds(1))
        .forEventOfType(ShipmentRequested.class)
        .matchingMappedValue(ShipmentRequested::orderId, orderId)
        .notToArrive();
```

`OrderRejected` is another hypothetical application event; the test only makes sense when it is a real contract stimulus.

For negative tests, **waiting through the entire window is intentional**: you cannot assert "did not appear within 1 second" before 1 second elapses. Yet this is **not** `Thread.sleep(1000)` hoping business work finished—it is a negative condition observed by the framework over a defined window.

Limitations of negative tests:

- Passing means **no matching event appeared in the window**, not that an event will never arrive later.
- If the business contract defines a rejection event `ShipmentRejected` or state `REJECTED`, verifying that positive outcome usually provides stronger evidence.
- With retries/asynchronous backlogs, choose the negative wait window from contracts and processing design, not arbitrarily picking one second.

## 16. Verifying Both Events and DB State Without Hardcoding Order

Suppose a handler creates a record and then emits `ShipmentRequested`. If the contract requires **committed state and published event**, you can:

1. **Wait for DB state `READY`** to confirm durable data;
2. **Then verify the recorded event** using `StateChangeResult.andVerifyEvents(...)`, when business ordering guarantees the event is published before/at completion.

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(
                () -> projections.findStatus(orderId),
                status -> status.filter("READY"::equals).isPresent())
        .andVerifyEvents(events -> {
            assertThat(events.ofType(ShipmentRequested.class)
                    .matching(ShipmentRequested::orderId, orderId))
                    .hasSize(1);
        });
```

This snippet requires **the listener variant that both emits `ShipmentRequested` and updates the DB**. The state-only listener in section 6 updates the DB **without** publishing an event, so you cannot use the snippet verbatim against that implementation without adding the contract.

Understand the limitation: if the event is published by **an independent async branch after state is reached**, `andVerifyEvents` may run too early. Design a completion event or composite predicate observing both state and events, or split into appropriate integration tests. Never use `sleep` as a substitute for designing completion boundaries.

With a retrying event registry, `hasSize(1)` reflects the event count observed **at assertion time**, not that no retries happen afterward. An exactly-once *effect* contract requires idempotency constraints and dedicated durability tests.

## 17. Recipe for Refactoring a `Thread.sleep` Test

Suppose the old code is:

```java
@Test
void shipmentTest() throws Exception {
    UUID orderId = UUID.randomUUID();

    publisher.publishEvent(new OrderPaid(orderId));
    Thread.sleep(2_000);
    assertThat(projections.findStatus(orderId))
            .contains("READY");
}
```

Refactor in six steps:

**Step 1 — State the contract clearly:** "`OrderPaid(id)` leads to projection `READY` after commit", not "the handler takes 2 seconds".

**Step 2 — Identify setup:** if the handler requires a `PENDING` record, create and commit the fixture before the stimulus.

**Step 3 — Move the stimulus to `Scenario`:** `scenario.publish(new OrderPaid(id))` instead of publishing outside a transaction yourself.

**Step 4 — Turn timed assertions into predicates:** query `findStatus(id)` on each poll, checking specifically for `READY`.

**Step 5 — Set a deadline and cleanup:** delete only the test ID's record, without relying on outer rollback.

**Step 6 — Test hard cases:** slow listener, event with wrong ID, state stuck at `PENDING`, handler throwing exceptions. Tests must fail **for the right reason**, never falsely pass.

Refactored version:

```java
@Test
void shipmentReachesReadyState(Scenario scenario) {
    UUID orderId = UUID.randomUUID();

    transactions.executeWithoutResult(tx ->
            projections.insertPending(orderId));

    scenario.publish(new OrderPaid(orderId))
            .andCleanup(() -> transactions.executeWithoutResult(tx ->
                    projections.delete(orderId)))
            .andWaitAtMost(Duration.ofSeconds(5))
            .forStateChange(
                    () -> projections.findStatus(orderId),
                    s -> s.filter("READY"::equals).isPresent())
            .andVerify(s -> assertThat(s).contains("READY"));
}
```

The new test still has a **maximum time limit**, yet does not depend on an arbitrary sleep interval. When the handler runs fast, the test runs fast. When the handler cannot complete, the timeout points to an unmet business condition and enables diagnosis.

## 18. CI Quality Gate: Measuring Stability with Meaningful Outcomes

In Spring Modulith, behavioral tests must sit alongside **architectural boundary** tests:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

`Application.class` is the project's actual Spring Boot application class and must be replaced with your class. `ApplicationModules.verify()` checks module dependencies, public/internal packages, and architectural rules; it does not know whether a `ShipmentRequested` arrived by a deadline.

Conversely, `Scenario` tests behavior but does not automatically detect `shipping` importing `com.acme.order.internal.*` across boundaries.

### Checklist for Applying in CI

- [ ] No `Thread.sleep`/`TimeUnit.sleep` used as "wait for business logic to finish".
- [ ] Have an appropriate final signal: **specific event** or **state predicate**.
- [ ] Never wait for the test's own input event and conclude the receiving module processed it.
- [ ] Matcher filters by exact correlation ID (`orderId`/`requestId`).
- [ ] State supplier reads fresh state without re-invoking business logic on every poll.
- [ ] Predicate reflects **the exact target value**, not merely "record exists".
- [ ] Timeouts are finite and grounded in test system latency.
- [ ] Polling does not overload databases or external resources.
- [ ] Given data needed by async listeners commits before listeners read it.
- [ ] Cleanup covers committed data without affecting parallel tests.
- [ ] Logs and listener root errors are visible to distinguish timeouts from exceptions.
- [ ] Verified both early-arriving events and cases where events/state never complete.
- [ ] `ApplicationModules.verify()` runs in the quality gate alongside `@ApplicationModuleTest`.

Tests can run via `./mvnw test` or `./gradlew test` depending on your build tool. When behavior depends on a real DB, migrations and test databases should stay consistent; Testcontainers is a strong option to match production engines when testing transactions, isolation, or SQL dialects.

**Never hide flaky tests behind infinite build retries.** Re-running tests can help **diagnose**, yet the ultimate goal is eliminating shared state, wrong matchers, missing completion signals, and uncontrolled dependencies.

## 19. Practice Exercises

Based on `OrderPaid` → `ShipmentRequested` and the `PENDING → READY` projection in this lesson:

1. **Spotting the anti-pattern:** A test calls `Thread.sleep(3000)` after publishing `OrderPaid`. Give three reasons why it is both slow and flaky, and how to replace it.
2. **Event-based:** Write `Scenario.publish` waiting for `ShipmentRequested` with matching `orderId`, asserting `carrier = STANDARD`, without sleep.
3. **State-based:** Write `andWaitForStateChange(...)` with a DB-querying supplier and `status = READY` predicate. Explain why the test finishes early once the DB reaches that state.
4. **Given commit:** An `@Transactional` test creates a `PENDING` record, yet the async listener cannot see it. Propose how to set up a committed fixture.
5. **Wrong predicate:** Repository returns `Optional.of("PENDING")`. Why can the predicate-less overload finish early? Fix it.
6. **Captured snapshot:** Supplier returns a `captured` variable read before the stimulus. Why can it time out forever even after the DB turns READY?
7. **Supplier side effects:** A test calls `shippingService.requestShipment(id)` inside the polling supplier. What problems can occur when the handler is slow?
8. **Distinguishing event and DB commit:** The listener inserts/updates the DB and emits `ShipmentRequested` before the transaction commits. Which signal must the test pick if the contract is "DB is ready"?
9. **Poll interval:** With an expensive SQL query, what is the risk of setting `pollInterval(Duration.ofMillis(1))`? When should you stick to defaults?
10. **Flaky CI:** Completes locally in 50 ms, sometimes takes 2 s in CI. Describe how to measure and analyze before changing timeouts.
11. **Negative:** If business rules forbid emitting `ShipmentRequested` when `OrderRejected` occurs, what does `notToArrive()` prove and not prove?
12. **Isolation:** Two tests emit the same event type, and test A finishes late. How do you ensure B never mistakenly accepts A's event?
13. **Cleanup:** A test waits on a pre-commit event and immediately deletes the row, causing a race. How do you change the milestone and cleanup to be safe?
14. **Architecture:** Module `shipping` imports an `internal` class from `order`, yet all Scenarios still pass. Which check must be added to CI?

**Hints:** (1) wasteful/insufficient/masks errors; (2) `andWaitForEventOfType` or `forEventOfType` + matcher; (3) predicate waiting for READY; (4) `TransactionTemplate` or committed transaction setup; (5) present Optional does not mean READY; (6) never re-queries; (7) sends multiple events/creates DB duplicates; (8) post-commit state query; (9) increases DB load; (10) log latency, executor, DB, transactions, matcher; (11) finite window only; (12) correlation ID; (13) wait for durable state; (14) `ApplicationModules.verify()`.

## References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `Scenario`, event/state waits, transactions, timeouts, and customization.
- [Spring Modulith — Scenario Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html): `publish`/`stimulate` stimuli.
- [Spring Modulith — Scenario.When Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.html): `andWaitForEventOfType`, `andWaitForStateChange`, `andWaitAtMost`, `customize`, and `andCleanup`.
- [Spring Modulith — Scenario.When.EventResult Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.EventResult.html): matchers, `toArrive`, `toArriveAndVerify`, and `notToArrive`.
- [Spring Modulith — Scenario.When.StateChangeResult Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.StateChangeResult.html): `andVerify` and `andVerifyEvents`.
- [Spring Modulith — ApplicationModuleListener Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/ApplicationModuleListener.html): `@Async`, transactional listeners, and `REQUIRES_NEW`.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): event handling, commits, publication registry, and retries.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): protecting module boundaries with `ApplicationModules.verify()`.
