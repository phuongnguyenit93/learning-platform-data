# Asynchronous Event Publication and Observation Timing

## 1. Problem Statement: When Is an Event "Published"?

In the **SPRING_MODULITH_VERIFICATION_TESTING** module, learners verify two dimensions of a Spring Modulith application: **architectural boundaries** via `ApplicationModules` and module dependency rules; and **integration behavior** via `@ApplicationModuleTest`, events, databases, and the CI quality gate. The **Scenario** chapter focuses on describing inputs, waiting for observable outcomes, and confirming that the system satisfies its contract.

With asynchronous communication, the statement "the event has been published" can refer to very different milestones:

1. The publisher called `ApplicationEventPublisher.publishEvent(event)`.
2. The source transaction **committed** successfully.
3. The event was **dispatched to the executor** of an asynchronous listener.
4. The listener **started** executing.
5. The listener **published an outcome event** such as `ShipmentRequested`.
6. The listener's transaction **committed the resulting data**.
7. Another module, an external broker, or an integrating system **processed** the outcome.

**Never conflate these milestones.** A test observing `ShipmentRequested` does not automatically prove the shipment record committed, and a successful `publishEvent` call does not automatically prove the asynchronous listener has run.

> In Spring Framework, `ApplicationEventPublisher.publishEvent(...)` is dispatched **synchronously by default**. The phrase "asynchronous event publication" in this article primarily refers to **asynchronous delivery and handling of events** after publication, such as with `@Async` or `@ApplicationModuleListener`; there is no required method named `publishAsync(...)`.

A business scenario:

> **Given:** Order `orderId` is paid, and the shipping module is ready to process.
>
> **When:** The order module publishes `OrderPaid(orderId)`.
>
> **Then:** The shipping module processes after commit, publishes `ShipmentRequested(orderId)`, and finally writes shipment status `READY`.

In a test, **Then** must answer concretely: are we verifying **an event**, **durable state**, or both through two clearly scoped checks?

## 2. Timeline Diagram: Who Does What and When?

Suppose the `order` module uses transaction A for payment. The `shipping` module runs an `@ApplicationModuleListener` in transaction B.

```mermaid
sequenceDiagram
    participant T as JUnit / Scenario
    participant O as Order transaction A
    participant Q as After-commit / Executor
    participant S as Shipping listener
    participant D as Shipping database
    participant C as Scenario event capture

    T->>O: publish(OrderPaid(orderId))
    Note over O: Publisher emits Spring event
    O->>O: Commit transaction A
    O->>Q: After commit, schedule listener
    Note over Q,S: Asynchronous execution path
    Q-->>S: Invoke @ApplicationModuleListener
    Note over S: Open transaction B
    S->>D: INSERT shipment READY (uncommitted)
    S->>C: publish ShipmentRequested(orderId)
    Note over C: Event test may observe it right here
    S->>D: Commit transaction B
    Note over D: State test should only treat data as ready now
    C-->>T: Event predicate matches
    D-->>T: State query observes READY
```

This is **one possible ordering** to clarify observation boundaries: a listener can publish an outcome event while transaction B is still open; transaction B commits only afterward. Actual thread scheduling varies by executor and system. Both checks must choose the right kind of completion signal.

| Milestone | What Happened? | What **Cannot Yet Be Concluded** |
| --- | --- | --- |
| `publishEvent(OrderPaid)` called | The event was handed to Spring's event dispatch mechanism. | That the async listener started or completed. |
| Transaction A commits | Source data committed; `AFTER_COMMIT` callbacks are eligible to run. | That transaction B started or committed. |
| Listener begins | The shipping module is processing. | That outcome events were published or DB writes committed. |
| `ShipmentRequested` observed | A matching event existed in the test Spring context. | That the shipping DB definitely committed. |
| DB query reads `READY` | State was seen under the query's isolation/transaction rules. | That an external broker or carrier system processed it. |
| Publication registry marks "completed" | The registry-tracked listener finished according to its completion rules. | That every external task, separate retry, or system-wide eventual consistency is done. |

## 3. Synchronous vs. Asynchronous in Spring Modulith

Annotations carry distinct semantics:

| Listener | When It Runs | Transaction | Observation to Choose |
| --- | --- | --- | --- |
| Default `@EventListener` | When Spring multicaster dispatches the event, usually on publisher's thread. | Can join the current transaction. | Call service and assert immediately **if** the contract requires synchronicity. |
| `@EventListener` combined with `@Async` | When the executor picks up and runs the task. | Does not carry the publishing thread's transaction automatically. | Wait for events/state or async results. |
| `@TransactionalEventListener` (default `AFTER_COMMIT`) | After the publishing transaction commits. | Runs inside the transactional callback context; does not open a new write transaction automatically. | Wait for outcomes; consider a new transaction if the listener must write DB. |
| `@ApplicationModuleListener` | After commit and asynchronously. | Runs with a `REQUIRES_NEW` transaction. | `Scenario` waits for events or committed state. |

`@ApplicationModuleListener` is functionally equivalent to combining `@Async`, `@TransactionalEventListener`, and `@Transactional(propagation = REQUIRES_NEW)`. It fits **inter-module event integration**, preventing secondary reactions from prolonging the main transaction.

### Listener Declaration Example

```java
@Component
class ShippingEventHandler {

    private final ShippingOperations shipping;

    ShippingEventHandler(ShippingOperations shipping) {
        this.shipping = shipping;
    }

    @ApplicationModuleListener
    public void on(OrderPaid event) {
        shipping.requestShipment(event.orderId());
    }
}
```

`ShippingOperations` is a project-defined business port. In real environments, proper Spring async and executor configuration must be enabled so `@Async` methods actually execute asynchronously. Never guess from local runtime timings that an annotation is active; ensure the test context configuration reflects the intended setup.

**What to avoid:** assuming a plain `publishEvent` call is "system-wide synchronous". When async listeners exist, post-commit outcomes have no timing guarantee relative to the line immediately following the publisher call.

## 4. How Does `Scenario` Handle Waiting?

Spring Modulith provides `org.springframework.modulith.test.Scenario` as a JUnit parameter in `@ApplicationModuleTest`.

Scenarios are typically written as a chain:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentRequested.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArriveAndVerify(event ->
                assertThat(event.serviceLevel()).isEqualTo("STANDARD"));
```

- `scenario.publish(...)`: creates the **stimulus**, publishing an event inside a transaction managed by `Scenario`.
- `andWaitForEventOfType(...)`: declares the outcome event type to wait for.
- `matching(...)`: requires the event to belong to **the test transaction under test**.
- `toArriveAndVerify(...)`: **terminal operation** executing the scenario, waiting for the matching event, and running payload assertions.

Another option is stimulating via a service:

```java
scenario.stimulate(() -> orderService.markPaid(orderId))
        .andWaitForEventOfType(OrderPaid.class)
        .matchingMappedValue(OrderPaid::orderId, orderId)
        .toArrive();
```

`stimulate` also tests **the source module's entry point**; `publish` suits testing the reaction of **a receiving module** to an event defined by another module. Do not use `publish` if the real requirement is confirming that `markPaid` actually emits the event.

`Scenario` uses waiting/polling to avoid asynchronous timing bugs. However, **without a terminal operation** (`toArrive...` or `andVerify(...)`), the chain is only configured and never completes test execution.

## 5. Primary Example: Async Listener Emitting an Outcome Event

To focus on **outcome event publication timing**, the first example does not touch a DB. Module `order` exposes public event contract `OrderPaid`, while module `shipping` emits `ShipmentRequested`.

### 5.1. Source Event

`com/acme/order/OrderPaid.java`, placed in the default public root package of module `order`:

```java
package com.acme.order;

import java.util.UUID;

public record OrderPaid(UUID orderId) {}
```

If you place the event in a subpackage of another module, expose that API via the corresponding package/module interface mechanism (`@NamedInterface`) when enforcing Spring Modulith boundary rules.

### 5.2. Output Event

`com/acme/shipping/ShipmentRequested.java`:

```java
package com.acme.shipping;

import java.util.UUID;

public record ShipmentRequested(UUID orderId, String serviceLevel) {}
```

### 5.3. `@ApplicationModuleListener` Listener

`com/acme/shipping/ShippingListener.java`:

```java
package com.acme.shipping;

import com.acme.order.OrderPaid;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ShippingListener {

    private final ApplicationEventPublisher events;

    ShippingListener(ApplicationEventPublisher events) {
        this.events = events;
    }

    @ApplicationModuleListener
    public void on(OrderPaid paid) {
        // Illustrative logic: a real system also checks business rules.
        events.publishEvent(
                new ShipmentRequested(paid.orderId(), "STANDARD"));
    }
}
```

**What happens:** `Scenario.publish(OrderPaid)` runs in transaction A; the listener is scheduled after commit, in transaction B and an async thread, and publishes `ShipmentRequested`. How long it takes from publishing `OrderPaid` to observing `ShipmentRequested` depends on the executor.

### 5.4. Event-Observing Test

`src/test/java/com/acme/shipping/ShippingAsyncScenarioTests.java`:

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
class ShippingAsyncScenarioTests {

    @Test
    void eventuallyPublishesShipmentRequest(Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        scenario.publish(new OrderPaid(orderId))
                .andWaitAtMost(Duration.ofSeconds(5))
                .forEventOfType(ShipmentRequested.class)
                .matchingMappedValue(ShipmentRequested::orderId, orderId)
                .toArriveAndVerify(event ->
                        assertThat(event.serviceLevel()).isEqualTo("STANDARD"));
    }
}
```

Key points:

1. `@ApplicationModuleTest` defaults to booting the module containing the test class: `shipping`. Module `order` only provides the public API event; the test does not need to start `order`'s beans.
2. `UUID.randomUUID()` isolates the test so it does not catch events from other orders.
3. `Scenario.publish(...)` ensures the stimulus runs in a transaction eligible to trigger transactional listeners after commit.
4. `andWaitAtMost(Duration.ofSeconds(5)).forEventOfType(...)` configures the wait limit and event type.
5. `matchingMappedValue(...)` requires the matching ID, while `toArriveAndVerify(...)` verifies the payload.
6. This example listener **creates no data**, so DB cleanup is unnecessary; if you add DB writes or external calls, manage fixtures and side effects.

The test fails if no matching event arrives before the deadline, yet it **does not by itself prove the listener committed DB data** or that a message reached an external shipping system.

### What This Test Proves and Does Not Prove

| Proved | Not Yet Proved |
| --- | --- |
| Given `OrderPaid(orderId)`, the shipping module context publishes `ShipmentRequested` with the same ID within the wait window. | The exact number of milliseconds the listener must take. |
| Payload `serviceLevel` is `STANDARD`. | That there was only a single event if retries or multiple listeners emit. |
| The listener is bootstrapped by the test's Spring context and satisfies the event contract. | That the shipping DB committed or an external broker accepted the event. |
| `Scenario` bridges the gap between publish time and observation time via polling. | That events cannot be lost on process crash or always succeed in production. |

## 6. Which Signal Does "Observation Timing" Depend On?

Suppose you replace the listener above with a handler that **both writes to the DB and emits an outcome event**:

```java
@ApplicationModuleListener
public void on(OrderPaid paid) {
    shipmentRepository.insertReady(paid.orderId());
    events.publishEvent(
            new ShipmentRequested(paid.orderId(), "STANDARD"));
}
```

This snippet is a **variant** of the listener in section 5; do not register both listeners simultaneously handling `OrderPaid` in one demo. Inside transaction B, `insertReady(...)` may execute SQL before the transaction commits. Calling `publishEvent(ShipmentRequested)` happens **while transaction B is still open**.

Consequence:

- **Event test:** can observe `ShipmentRequested` **before transaction B commits**.
- **State test:** must query from an appropriate transaction and wait until the committed `READY` row is visible.
- **Broker test:** needs signals from the broker/consumer if the contract requires confirming handoff to external infrastructure.

Therefore, a test like the following can be **unstable**:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentRequested.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArriveAndVerify(event -> {
            assertThat(repository.findStatus(orderId))
                    .contains("READY"); // May read too early!
        });
```

The second assertion runs right after observing the event, while transaction B may not have committed yet. **Do not use "event received" as a substitute proof for "DB committed".**

## 7. Waiting for Committed DB State with `andWaitForStateChange`

When the contract is "shipment must be in `READY` status", wait for that exact state.

Illustrative test schema:

```sql
CREATE TABLE shipments (
    order_id VARCHAR(36) PRIMARY KEY,
    status   VARCHAR(32) NOT NULL
);
```

A minimal JDBC repository (implemented by the project) has these methods:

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
                (rs, n) -> rs.getString("status"),
                orderId.toString());
        return rows.stream().findFirst();
    }

    void delete(UUID orderId) {
        jdbc.update("DELETE FROM shipments WHERE order_id = ?",
                orderId.toString());
    }
}
```

The query returns `Optional.empty()` when no row exists yet, preventing query exceptions during polling just because data has not committed.

**State-waiting Scenario test:**

```java
@Test
void eventuallyPersistsReadyShipment(Scenario scenario) {
    UUID orderId = UUID.randomUUID();

    scenario.publish(new OrderPaid(orderId))
            .andCleanup(() -> transactions.executeWithoutResult(tx ->
                    repository.delete(orderId)))
            .andWaitForStateChange(
                    () -> repository.findStatus(orderId),
                    status -> status.filter("READY"::equals).isPresent())
            .andVerify(status ->
                    assertThat(status).contains("READY"));
}
```

This snippet is a method added to an `@ApplicationModuleTest` injecting `ShipmentRepository repository` and `TransactionTemplate transactions`. The listener uses **the variant containing `repository.insertReady(...)`** from section 6. The wait condition requires `Optional` to **be present and equal `READY`**; if uncommitted or `PENDING`, waiting continues.

- `andWaitForStateChange(Supplier, Predicate)` calls the supplier repeatedly.
- `andVerify(...)` is the terminal operation, receiving the state that satisfied the condition.
- `andCleanup(...)` deletes data committed by the listener; cleanup transactions should be explicit.
- For DB/integration tests, ensure compatible datasource, transaction manager, schema, and migrations.

Another option is:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitAtMost(Duration.ofSeconds(5))
        .forStateChange(
                () -> repository.findStatus(orderId),
                status -> status.filter("READY"::equals).isPresent())
        .andVerify(status -> assertThat(status).contains("READY"));
```

`forStateChange(...)` lets the fluent chain read naturally after `andWaitAtMost(...)`. This abbreviated snippet omits cleanup; if real records are created in a test, add cleanup as shown above.

### Why Not Just Use the Overload Without a Predicate?

`andWaitForStateChange(() -> repository.findStatus(orderId))` treats `Optional.of("PENDING")` as complete, even though business rules require `READY`. The predicate `status.filter("READY"::equals).isPresent()` prevents false passes on intermediate states. Similarly, a non-`null` `Integer` or an empty list does not prove business completion.

## 8. Controlling Timeouts Without Using `Thread.sleep`

A flaky way to write it:

```java
events.publishEvent(new OrderPaid(orderId));
Thread.sleep(1000);
assertThat(repository.findStatus(orderId)).contains("READY");
```

There are three problems: the test publishes the event itself without ensuring a transaction for `@TransactionalEventListener`, waits a **fixed duration**, and depends on CI machine speed. One second can be too short on a busy machine or wasteful when the handler runs fast.

Use `Scenario` with a wait bound:

```java
scenario.publish(new OrderPaid(orderId))
        .customize(wait -> wait.atMost(Duration.ofSeconds(5)))
        .andWaitForEventOfType(ShipmentRequested.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArriveAndVerify(event ->
                assertThat(event.serviceLevel()).isEqualTo("STANDARD"));
```

`customize(...)` uses Awaitility-based wait configuration. When you only need a max wait time, `andWaitAtMost(...)` is more concise.

**Timeout principles:**

1. Allow enough room for acceptable latency of transactions, executors, and DB in CI.
2. Keep a finite bound to detect hung listeners, wrong matchers, or listeners that never ran.
3. Track and investigate recurring timeouts; never raise deadlines indefinitely to mask business bugs.
4. Do not treat "event arrives within X milliseconds" as part of the contract unless the application has an explicit timing SLA.

## 9. Comparing `PublishedEvents` and `Scenario`

Spring Modulith allows injecting `PublishedEvents` into `@ApplicationModuleTest` methods to query events recorded during the test:

```java
@Test
void publishesExpectedEvent(PublishedEvents events) {
    shippingService.requestShipment(orderId);

    assertThat(events.ofType(ShipmentRequested.class)
            .matching(ShipmentRequested::orderId, orderId))
            .hasSize(1);
}
```

This is an illustrative snippet assuming `shippingService` and `orderId` exist in the test. It fits when both service and listeners are **synchronous**, and events are published before the call returns.

With async listeners, an assertion right after `shippingService.requestShipment(...)` may run before the handler. Thus, **`PublishedEvents` does not automatically wait** for events from asynchronous listeners, leading to timing-dependent pass/fail behavior. `Scenario` solves waiting:

```java
scenario.stimulate(() -> shippingService.requestShipment(orderId))
        .andWaitForEventOfType(ShipmentRequested.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArrive();
```

| Criterion | `PublishedEvents` | `Scenario` |
| --- | --- | --- |
| Goal | Query Spring events recorded during the test. | Express stimulus, wait for outcome, and assert. |
| Automatic async waiting? | No, only reads events recorded at query time. | Yes, via terminal operations waiting on events/state. |
| Runs stimulus in a new transaction? | Does not handle this for code under test. | Yes, via `publish`/`stimulate`. |
| Checks duplicate event counts? | Can assert the size of the matching event set. | `toArrive()` only requires at least one matching event. |
| Reads committed DB state? | Requires separate query/assertion code. | Uses `andWaitForStateChange(...)`. |

**Note:** `Scenario.toArrive()` does not verify that an event was published **exactly once**. If business rules require idempotency, verify durable state or use a concurrency-safe event collection/counting check.

## 10. Given Transactions and Committed Data

`Scenario.publish(...)`/`stimulate(...)` runs the stimulus inside a **new transaction**. If `@ApplicationModuleListener` processes in its own transaction, committed changes on both sides **do not automatically roll back** when the JUnit method finishes.

Therefore, clean up:

- **Given**: records created before the stimulus, such as test orders, test customers, or test inventory items.
- **Side effects**: shipments, outbox rows, processing schedules, or projections created by listeners.
- **Non-DB state**: mocked resources, stub states, or test messages if applicable.

If Given must be read by an async listener, it must **be committed before the listener starts**. Example:

```java
// GIVEN: create source state in a committed transaction.
transactions.executeWithoutResult(tx ->
        orders.insertPaidOrder(orderId));

// WHEN: publish event in a transaction managed by Scenario.
scenario.publish(new OrderPaid(orderId))
        .andCleanup(() -> transactions.executeWithoutResult(tx -> {
            shipments.delete(orderId);
            orders.delete(orderId);
        }))
        .andWaitForStateChange(
                () -> shipments.findStatus(orderId),
                status -> status.filter("READY"::equals).isPresent())
        .andVerify(status -> assertThat(status).contains("READY"));
```

`orders` and `shipments` are illustrative repositories; implement the corresponding methods matching your real schema. Where foreign keys exist, delete child rows before parent rows.

**Do not rely on `@Transactional` on the test** to roll everything back: the new transactions of the stimulus and listener may have committed independently. If the test wraps an uncommitted outer transaction, a listener in another transaction may also **fail to see Given data**.

## 11. Asynchronous Failures: What Does the Event Registry Solve?

Asynchrony introduces a gap between **the source transaction committing** and **the listener succeeding**. If the process stops, the executor fails, or the listener throws an exception in that window, the event risks not being processed as expected.

Spring Modulith provides the **Event Publication Registry** to track event delivery to **transactional event listeners** when suitable persistence is configured (such as JDBC/JPA or a supported datastore). Publication entries are written in the same source transaction; the framework tracks listener success to mark completion. If a listener fails, the publication remains incomplete or failed depending on version/configuration and can be reprocessed via resubmission mechanisms.

```mermaid
flowchart TD
    A["OrderPaid published in transaction A"] --> B["Registry records publication for listener"]
    B --> C{"Transaction A commits?"}
    C -->|No| X["Roll back publication and source business work"]
    C -->|Yes| D["Listener dispatched asynchronously"]
    D --> E{"Listener succeeds?"}
    E -->|Yes| F["Mark publication completed"]
    E -->|Error| G["Publication incomplete / failed"]
    G --> H["Investigate, resubmit per policy"]
```

Key distinctions:

- **Without a configured registry**: `@ApplicationModuleListener` can still run, but there is no default durable publication log for recovery.
- **With a registry**: publications are tracked per configured listener; this does not turn a Java method into a message broker and cannot roll back external side effects outside the transaction.
- **Spring Modulith 2.0+** has a more explicit publication lifecycle, such as `PUBLISHED`, `PROCESSING`, `COMPLETED`, `FAILED`, `RESUBMITTED`. Do not apply 2.x status names to a 1.x project without checking your version.
- **Resubmit/retry** can invoke a listener again. Thus, idempotency keyed by `orderId` or a business key is an essential design requirement.
- `spring.modulith.events.republish-outstanding-events-on-restart` exists, but should not be turned on carelessly across multiple instances without designing coordination and publication handling.

### Does the Event Registry Replace Scenario Tests?

No. The registry tracks **the lifecycle of delivering events to listeners**, whereas `Scenario` verifies **behavior observed in tests**. A `COMPLETED` publication does not necessarily prove an external partner received goods or that work handed off to another queue completed. When external outcomes must be guaranteed, write corresponding integration tests.

In CI, you can add tests covering retries/idempotency and the event registry if the module actually uses it; never implicitly assume every Modulith application has enabled the Event Publication Registry.

## 12. Typical Flaky Issues and How to Handle Them

| Symptom | Common Cause | How to Check and Fix |
| --- | --- | --- |
| Passes locally, times out in CI. | Slower executor/DB, timeout too tight. | Wait via `Scenario`, pick reasoned deadlines, check listener logs. |
| Test sees event but DB lacks record. | Outcome event published before listener commit. | Wait for post-commit state with `andWaitForStateChange`. |
| Calling `publishEvent` does not run `@TransactionalEventListener`. | No active transaction during publish; no fallback by default. | Use `Scenario.publish` or a properly configured transaction. |
| Test occasionally passes with another order's event. | Filtered only by type, missing correlation ID. | Use `matchingMappedValue` or a predicate by `orderId`. |
| Test fails before handler finishes running. | Asserting right after publisher for an async listener. | Use terminal operations waiting for outcomes. |
| Handler occasionally updates DB twice. | Retry/resubmit, duplicate event, missing idempotency. | Use unique business keys, deduplication, test final state. |
| Leftover data remains after suite. | Stimulus/listener transactions committed independently. | `andCleanup`, isolated seeding, clean up both fixtures and side effects. |
| Listener missing from test context. | `@ApplicationModuleTest` runs `STANDALONE` while listener lives in another module. | Place test in receiving module or widen bootstrap scope as needed. |
| Event test passes while business logic is wrong. | Only asserted "event exists", skipped payload or state checks. | Assert IDs, business fields, and critical DB state. |
| Events lost upon process restart. | No publication tracking or unsuitable recovery policy. | Review Event Publication Registry, idempotency, monitoring, and resubmission. |

### Anti-Pattern: Using Threads or Sleep to Force Ordering

```java
// Avoid: fixed delays do not guarantee the listener has completed.
publisher.publishEvent(new OrderPaid(orderId));
Thread.sleep(500);
assertThat(repository.findStatus(orderId)).contains("READY");
```

Better: rewrite with `Scenario.publish(...)` combined with `andWaitForStateChange(...)` using a business-accurate predicate. If you want to verify a listener **truly runs asynchronously**, do not conclude solely from thread names in a single test run: verify `@Async`/executor configuration and execution-order contracts explicitly.

## 13. Designing the CI Quality Gate for Asynchronous Flows

A Spring Modulith application needs **both** groups of checks.

### A. Architectural Boundaries

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void modulesRespectBoundaries() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

`Application.class` is the actual Spring Boot application class. `ApplicationModules.verify()` verifies module dependencies, public/internal package boundaries, and declared dependency rules. It does not prove async listeners succeed.

### B. Integration Behavior

Use `@ApplicationModuleTest` and `Scenario` to verify:

- Matching outcome events: `andWaitForEventOfType(...)`, ID matchers, and payload assertions.
- Post-commit DB state: `andWaitForStateChange(supplier, predicate)`.
- Bounded timeouts reflecting realistic CI latency; no fixed `Thread.sleep`.
- Independent input data and cleanup for committed side effects.
- If an event registry is enabled: consider adding failure/retry/idempotency tests at the right integration scope.

The pipeline can run tests via `./mvnw test` or `./gradlew test` depending on the project's build tool and fail whenever architectural or behavioral tests fail. Test DBs should be built from standard migrations; Testcontainers is helpful when transaction, locking, or SQL dialect semantics must match production.

### Checklist for Checking Observation Timing

- [ ] Identified **source event**, **listener**, **outcome event**, and **final state**.
- [ ] Know whether the listener is `@EventListener`, `@Async`, `@TransactionalEventListener`, or `@ApplicationModuleListener`.
- [ ] Know when the source transaction commits; Given is committed before listeners need to read it.
- [ ] Chose an event test if the contract is **event arrival**; a state test if the contract is **data readiness**.
- [ ] Event matcher filters by unique `orderId` or correlation ID.
- [ ] Included terminal operations `toArrive...` / `andVerify(...)`.
- [ ] Timeout is finite and reasoned for CI.
- [ ] Not using `Thread.sleep` to mask race conditions.
- [ ] Cleanup handles both Given data and side effects; watch out for listeners continuing after the event.
- [ ] When retries exist, verified idempotency and never claimed "exactly once" solely via `toArrive()`.
- [ ] Independent `ApplicationModules.verify()` test protects architectural boundaries.

## 14. Practice Exercises

Based on `OrderPaid` and `ShipmentRequested` in this lesson:

1. **Draw the timeline:** Mark when transaction A commits, the async thread starts, the listener publishes `ShipmentRequested`, and transaction B commits. Explain where an event test can pass.
2. **Event test:** Write `Scenario.publish(new OrderPaid(orderId))` waiting for `ShipmentRequested` with the matching `orderId`. Add a 3-second timeout and check `serviceLevel`.
3. **State test:** Modify the listener to write `shipments(order_id, status)`. Write `andWaitForStateChange` waiting for `READY` and clean up.
4. **Race condition:** Have the listener call `insertReady` then `publishEvent(ShipmentRequested)` while transaction B has not yet committed. Why might asserting DB state inside `toArriveAndVerify` fail?
5. **API comparison:** When should you use `scenario.stimulate(() -> service.markPaid(id))` instead of `scenario.publish(new OrderPaid(id))`?
6. **Retries:** Suppose the event registry retries the same `OrderPaid`. Design data constraints so two shipments are never created for one `orderId`.
7. **Module scope:** A test lives in the `order` module under `STANDALONE` and wants to wait for an event emitted by `shipping`. Why might it time out even when production works fine?
8. **Architecture:** Module `shipping` imports `com.acme.order.internal.OrderEntity`. Which test catches this violation even when all event tests pass?

**Answer hints:** (1) the event can arrive before B commits; (2) `andWaitAtMost(...).forEventOfType(...).matchingMappedValue(...).toArriveAndVerify(...)`; (3) DB supplier + `READY` predicate; (4) event published inside transaction B before data is durable; (5) `stimulate` tests the source service too; (6) idempotency by ID and unique constraints; (7) shipping listener is not booted in context; (8) `ApplicationModules.verify()`.

## References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `Scenario.publish`, `stimulate`, stimulus transactions, event/state polling, timeouts, and cleanup.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): event publication, `@ApplicationModuleListener`, event registry, and publication completion.
- [Spring Modulith — ApplicationModuleListener Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/ApplicationModuleListener.html): relationship to `@Async`, `@TransactionalEventListener`, and `REQUIRES_NEW`.
- [Spring Modulith — Scenario Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html): `publish`/`stimulate` stimuli.
- [Spring Modulith — Scenario.When Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.html): `andWaitForEventOfType`, `andWaitForStateChange`, timeouts, and cleanup.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener` timing relative to commit.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `@Async`, task executors, and async exception handling.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` enforcing module boundaries.
