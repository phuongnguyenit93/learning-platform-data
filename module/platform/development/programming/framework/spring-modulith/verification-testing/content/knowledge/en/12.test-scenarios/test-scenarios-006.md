# Synchronous Event Publication in Scenario

## 1. What Is Synchronous Event Publication?

In the **SPRING_MODULITH_VERIFICATION_TESTING** module, we verify Spring Modulith **architectural boundaries** using `ApplicationModules` and inter-module dependency rules, while using `@ApplicationModuleTest`, `Scenario`, event tests, and database tests to catch regressions before passing the CI quality gate.

In the **Scenario** chapter, *synchronous event publication* must be understood accurately according to the **Spring application events** mechanism:

- A component calls `ApplicationEventPublisher.publishEvent(event)` to publish an event into the `ApplicationContext`.
- Under the default multicaster configuration, standard `@EventListener` listeners are invoked **on the thread publishing the event**. The `publishEvent(...)` call only returns after those synchronous listeners finish running.
- When you write `Scenario.publish(event)` or `Scenario.stimulate(...)`, Spring Modulith triggers business execution **inside a dedicated transaction**; it does not by default convert all listeners into synchronous or asynchronous ones.
- `@ApplicationModuleListener` is a declaration for a **transactional, asynchronous, after-commit** listener. Therefore, `publishEvent(...)` returning does not mean this kind of listener has finished.

Key takeaway: **"synchronous event publication", "listener completion", and "transaction commit" are three distinct conditions**. To test accurately, you must know the listener's annotation, event publication configuration, and the business outcome that must be proved.

> **There is no API named `Scenario.publishSynchronously(...)`**. This lesson explains the synchronous behavior of Spring event publication when using `Scenario.publish(...)` / `Scenario.stimulate(...)`, how to verify it, and how to distinguish it from asynchronous processing.

Example: the `shipping` module receives `ShipmentRequested(orderId)`; a synchronous listener creates the `READY` state and publishes `ShipmentPrepared(orderId)`. When the publisher returns, the synchronous listener has finished processing. If the listener switches to `@ApplicationModuleListener`, processing may happen **later**, on a different thread.

## 2. Distinguishing Four Common Listener Types

| Mechanism | Execution Timing | Necessarily on the Same Thread as Publisher? | What Must the Test Watch Out For? |
| --- | --- | --- | --- |
| Standard `@EventListener`, default multicaster | When `publishEvent(...)` dispatches the event | **Yes**, under the default mechanism | The listener can affect results or throw exceptions directly inside the publish call. |
| `@TransactionalEventListener` (default `AFTER_COMMIT`), no `@Async` | After the publishing transaction commits successfully | Usually invoked during commit processing, **not at publish time** | Requires a transaction; without one, the listener does not run by default. |
| `@EventListener` + `@Async` | Scheduled via an executor | **No** | `publishEvent(...)` may return before results exist; async errors do not propagate directly to the publisher. |
| `@ApplicationModuleListener` | After commit, asynchronously, and in a dedicated transaction | **No** | Use `Scenario` to wait for events or state; actively clean up committed data. |

**Configuration exception:** if the application replaces `applicationEventMulticaster` with a multicaster backed by a custom executor, even `@EventListener` methods without `@Async` can be dispatched to an executor (depending on the listener's async behavior). Thus, every "synchronous" claim carries the assumption of **default event publication configuration**.

```mermaid
flowchart TD
    A["Publisher calls publishEvent(event)"] --> B{"Listener type"}
    B -->|"Default @EventListener"| C["Invoke handler on same thread"]
    C --> D["Handler completes"]
    D --> E["publishEvent returns"]
    B -->|"@TransactionalEventListener AFTER_COMMIT"| F["Register transactional callback"]
    F --> G["Transaction commits"]
    G --> H["Handler invoked after commit"]
    B -->|"@Async or @ApplicationModuleListener"| I["Schedule asynchronous processing"]
    I --> J["Handler runs on another thread"]
    J --> K["Result arrives later; must wait"]
```

The diagram depicts only **logical ordering**. When transactional callbacks and subsequent events appear depends on the actual transaction manager, thread executor, and event configuration.

## 3. Role of `Scenario` in Synchronous Flows

`org.springframework.modulith.test.Scenario` is a DSL for module integration testing. It typically follows this order:

1. **Given**: set up initial data or state (fixtures), ensuring required data is committed.
2. **When**: `scenario.publish(event)` or `scenario.stimulate(() -> service.action())`.
3. **Wait/expect**: `andWaitForEventOfType(...)` or `andWaitForStateChange(...)`.
4. **Verify**: `toArriveAndVerify(...)` or `andVerify(...)`.
5. **Cleanup**: delete data created by the stimulus/listener when side effects occur.

Basic example:

```java
scenario.publish(new ShipmentRequested(orderId))
        .andWaitForEventOfType(ShipmentPrepared.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArriveAndVerify(event ->
                assertThat(event.serviceLevel()).isEqualTo("STANDARD"));
```

If `ShipmentRequested` is handled by a synchronous `@EventListener`, the `ShipmentPrepared` event can be published **within the same call** as the stimulus. `Scenario` still observes that event and verifies its payload.

**However, the test above does not prove the listener is synchronous.** An asynchronous listener publishing the same event before timeout would also make the test pass. `Scenario` verifies **the observed outcome**; proving that **it finished before `publishEvent(...)` returned** requires a separate execution-order assertion.

This is the most important distinction in this topic.

## 4. Preparing the Project to Run `Scenario`

Add the Spring Modulith test dependency, for example with Maven:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

Create a JUnit 5 class in the package of the module under test and annotate it with `@ApplicationModuleTest`. Spring Modulith supports injecting `Scenario` directly as a `@Test` method parameter.

```java
package com.acme.shipping;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class ShippingScenarioTests {

    @Test
    void verifiesPublication(Scenario scenario) {
        // Examples below.
    }
}
```

`Scenario` examples require a Spring test context with transaction infrastructure, because `Scenario` executes stimuli in a new transaction. Depending on the project, this infrastructure is provided by a JPA/JDBC datasource and `PlatformTransactionManager` or suitable transaction setup. Code in the following sections illustrates **module logic**; running it requires a valid Spring Boot application, dependencies, and test configuration.

### Module Scope

`@ApplicationModuleTest` defaults to running in `STANDALONE` mode, booting only the module containing the test. If an event is published by `order` while the listener lives in `shipping`, a test in `shipping` can **publish the input event directly** via `Scenario.publish(...)` to test shipping's reaction. That test does not by itself prove the order service publishes the event properly.

When you need to test a real flow across multiple modules, choose an appropriate bootstrap mode or integration test scope, ensuring the necessary listener beans are actually present in the context. `ALL_DEPENDENCIES` only includes the tree of **modules the current module depends on**, which does not automatically enable every event-consuming module.

## 5. End-to-End Example: Synchronous Listener in Shipping

Suppose module `com.acme.shipping` has these responsibilities:

- API `ShippingService.requestShipment(orderId)` publishes `ShipmentRequested`.
- An `@EventListener` handles it immediately, updates the `READY` read model, and publishes `ShipmentPrepared`.
- The test verifies both **business behavior** and **synchronous ordering**.

To make observation straightforward, the example uses an in-memory `ConcurrentHashMap` as a read model, **not representing durable production storage**. When using a real DB, replace it with an appropriate repository, migrations, and transactions.

### 5.1. Input Event

File `com/acme/shipping/ShipmentRequested.java`:

```java
package com.acme.shipping;

import java.util.UUID;

public record ShipmentRequested(UUID orderId) {}
```

File `com/acme/shipping/ShipmentPrepared.java`:

```java
package com.acme.shipping;

import java.util.UUID;

public record ShipmentPrepared(UUID orderId, String serviceLevel) {}
```

Both records sit in **the root package of the same module**, so they can serve as contracts exposed externally by the module if needed. In multi-module applications, events placed in another module's internal subpackage must be published via the corresponding API/`@NamedInterface` mechanism before other modules are allowed to use them.

### 5.2. Event-Publishing Service

File `com/acme/shipping/ShippingService.java`:

```java
package com.acme.shipping;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class ShippingService {

    private final ApplicationEventPublisher publisher;

    public ShippingService(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    public void requestShipment(UUID orderId) {
        publisher.publishEvent(new ShipmentRequested(orderId));
    }
}
```

`ApplicationEventPublisher` is the API for **publishing Spring application events within the context**, not a Kafka/RabbitMQ producer. This method does not need `@Async`; with the default multicaster, the corresponding `@EventListener` runs synchronously.

### 5.3. Illustrative Read Model

File `com/acme/shipping/ShipmentReadModel.java`:

```java
package com.acme.shipping;

import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

import org.springframework.stereotype.Component;

@Component
class ShipmentReadModel {

    private final ConcurrentMap<UUID, String> statuses =
            new ConcurrentHashMap<>();

    void markReady(UUID orderId) {
        statuses.put(orderId, "READY");
    }

    Optional<String> status(UUID orderId) {
        return Optional.ofNullable(statuses.get(orderId));
    }

    void clear(UUID orderId) {
        statuses.remove(orderId);
    }
}
```

Each test uses `UUID.randomUUID()` so it does not collide with another test's data. `clear(orderId)` handles cleanup. An in-memory model lets us observe processing order without mixing in DB commit issues; DB transaction behavior is analyzed separately in section 9.

### 5.4. Synchronous Listener

File `com/acme/shipping/ShippingPreparationListener.java`:

```java
package com.acme.shipping;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class ShippingPreparationListener {

    private final ShipmentReadModel readModel;
    private final ApplicationEventPublisher publisher;

    ShippingPreparationListener(ShipmentReadModel readModel,
                                ApplicationEventPublisher publisher) {
        this.readModel = readModel;
        this.publisher = publisher;
    }

    @EventListener
    public void on(ShipmentRequested event) {
        readModel.markReady(event.orderId());
        publisher.publishEvent(
                new ShipmentPrepared(event.orderId(), "STANDARD"));
    }
}
```

Under default configuration, when `ShippingService.requestShipment(orderId)` calls `publishEvent(new ShipmentRequested(...))`:

1. Spring invokes `ShippingPreparationListener.on(...)` on the current thread.
2. The listener writes `READY` to the read model.
3. The listener publishes `ShipmentPrepared`, which is also published within the context.
4. The listener finishes; only then does `ShippingService.requestShipment(...)` return.

If `@EventListener` is replaced with `@ApplicationModuleListener`, **the sequence above is no longer guaranteed**: the callback switches to post-commit asynchronous processing.

### 5.5. Testing with `Scenario.stimulate(...)`

File `src/test/java/com/acme/shipping/ShippingSynchronousScenarioTests.java`:

```java
package com.acme.shipping;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class ShippingSynchronousScenarioTests {

    @Autowired ShippingService shippingService;
    @Autowired ShipmentReadModel readModel;

    @Test
    void publishesPreparedEventWhenRequestingShipment(Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        scenario.stimulate(() -> {
                    shippingService.requestShipment(orderId);
                })
                .andCleanup(() -> readModel.clear(orderId))
                .andWaitForEventOfType(ShipmentPrepared.class)
                .matching(event -> event.orderId().equals(orderId))
                .toArriveAndVerify(event -> {
                    assertThat(event.serviceLevel()).isEqualTo("STANDARD");
                    assertThat(readModel.status(orderId)).contains("READY");
                });
    }
}
```

Reading the test:

- **Given:** fresh `orderId`, no prior corresponding status.
- **When:** `stimulate(Runnable)` invokes **the real service**, which publishes the input event.
- **Observe:** `andWaitForEventOfType(ShipmentPrepared.class)` waits for the output event.
- **Match:** filters by matching `orderId`; the test will not falsely pass from another shipment.
- **Verify:** asserts the service level and that the read model recorded `READY`.
- **Cleanup:** removes the created state. The callback is registered before the terminal operation to clean up once the scenario finishes.

This proves **module behavior**, but if you want to prove **synchronicity in the sense of `publishEvent` return timing**, an additional test below is needed.

## 6. Verifying Synchronicity Separately

A `toArriveAndVerify(...)` test can pass for both synchronous and asynchronous listeners. To confirm **the listener finishes before the service returns**, invoke the service and read the result **immediately after the call**:

```java
@Test
void synchronouslyPreparesShipmentBeforeRequestReturns() {
    UUID orderId = UUID.randomUUID();

    try {
        shippingService.requestShipment(orderId);

        // No Awaitility, no sleep or polling.
        assertThat(readModel.status(orderId)).contains("READY");
    } finally {
        readModel.clear(orderId);
    }
}
```

This test has clear meaning with `@EventListener` and the default multicaster: right after `requestShipment`, the state has already been updated by the listener. If the handler switches to `@Async` or `@ApplicationModuleListener`, the test can fail because completion before the service returns is no longer guaranteed.

**Methodological note:** a fast test may occasionally still pass even if an async handler happens to finish before the assertion reads. Thus, direct testing helps detect timing regressions but **is not a formal proof of the threading model**. If synchronicity is a strict requirement, verify both annotations/event multicaster configuration, or instrument threads and entry/exit ordering in a controlled way.

A cleaner way to test system contracts is **not forcing listeners to be synchronous unless business rules require it**. For after-commit flows, test outcomes using `Scenario` and suitable wait conditions.

## 7. Using `Scenario.publish(...)` to Test a Listener in Isolation

When the goal is testing that `ShippingPreparationListener` receives an event and reacts properly, you do not need to include `ShippingService` in the stimulus:

```java
@Test
void reactsToShipmentRequested(Scenario scenario) {
    UUID orderId = UUID.randomUUID();

    scenario.publish(new ShipmentRequested(orderId))
            .andCleanup(() -> readModel.clear(orderId))
            .andWaitForEventOfType(ShipmentPrepared.class)
            .matchingMappedValue(ShipmentPrepared::orderId, orderId)
            .toArriveAndVerify(event ->
                    assertThat(event.serviceLevel()).isEqualTo("STANDARD"));
}
```

`Scenario.publish(Object)` directly publishes the input event inside a transaction. With the default `@EventListener`, the listener still runs synchronously during the publish callback. With `@ApplicationModuleListener`, Scenario continues waiting on the condition while processing occurs asynchronously.

Table for choosing the starting point:

| Goal | Suitable API | What Is Proved |
| --- | --- | --- |
| "Listener processes properly upon receiving `ShipmentRequested`." | `scenario.publish(new ShipmentRequested(id))` | The module's **event reaction capability**. |
| "`shippingService.requestShipment` actually produces the right outcome." | `scenario.stimulate(() -> shippingService.requestShipment(id))` | The flow starting from **the service's business entry point**. |
| "Listener completes before `publishEvent` returns." | Call service then assert immediately, also inspect listener/multicaster config | **Synchronous execution ordering** under the configured setup. |
| "Exactly one event is published." | `PublishedEvents` / `AssertablePublishedEvents` with count assertion | **Cardinality** of observed events. |

If a test uses `publish`, it **skips the source service's event-creation logic**. If a change to the service forgets to publish the event, a `publish`-only test can still pass; choose the API matching the contract under test.

## 8. Directly Checking Synchronous Events with `PublishedEvents`

With `@ApplicationModuleTest`, Spring Modulith also injects `PublishedEvents` or `AssertablePublishedEvents` as a test parameter. These are useful when processing is synchronous and you need to verify the exact **number of published events** without building an entire asynchronous-wait Scenario.

Example testing the same service from section 5:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.PublishedEvents;

@Test
void emitsExactlyOnePreparedEvent(PublishedEvents events) {
    UUID orderId = UUID.randomUUID();

    try {
        shippingService.requestShipment(orderId);

        var matching = events.ofType(ShipmentPrepared.class)
                .matching(ShipmentPrepared::orderId, orderId);

        assertThat(matching).hasSize(1);
    } finally {
        readModel.clear(orderId);
    }
}
```

This snippet is a method placed **inside the `@ApplicationModuleTest` class** that has the two injected fields `shippingService` and `readModel` from section 5. `PublishedEvents` collects Spring events during the test run; matching by `orderId` prevents cross-test confusion.

`Scenario.andWaitForEventOfType(...).toArrive()` typically verifies only that **at least one matching event appeared** within the wait window. If the business requirement is **exactly once**, add a count assertion, idempotency check, or durable state assertion. An "event exists" test alone cannot verify there were no duplicate publications.

**When to choose which?**

- For **simple synchronous** processing, `PublishedEvents` keeps tests short and clear.
- For **`@ApplicationModuleListener`**, after-commit processing, or asynchronous state changes, `Scenario` provides transactions, waiting, and cleanup in one DSL.
- When needing to verify both events and DB data, combine appropriate checks; never assume "an event appeared" means every side effect committed.

## 9. Transactions: Synchronous Does Not Necessarily Mean Committed

This is a critical point in integration testing:

**A synchronous listener running in the publisher's call chain** can often join the publisher's transaction. However, while the handler is executing, that transaction may **not have committed yet**. A result read from memory or the current transaction does not prove data is durably persisted in the DB.

Suppose the ordering service has `@Transactional`:

```java
@Service
class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;

    OrderService(OrderRepository orders,
                 ApplicationEventPublisher publisher) {
        this.orders = orders;
        this.publisher = publisher;
    }

    @Transactional
    public void submit(UUID orderId) {
        orders.save(new OrderEntity(orderId, "SUBMITTED"));
        publisher.publishEvent(new OrderSubmitted(orderId));
    }
}
```

Assume `OrderRepository`, `OrderEntity`, and `OrderSubmitted` are project-defined application types with a configured datasource/transaction manager and schema.

If a synchronous `@EventListener` uses the same transaction manager to write a projection:

- It may run **before `submit`'s transaction commits**.
- If the listener throws an unchecked exception that propagates back to the publisher, the transaction may be marked for rollback.
- Writing the projection is not a durable data commitment until the transaction commits successfully.

Conversely, `@TransactionalEventListener(phase = AFTER_COMMIT)` is only invoked after commit (by default, without `@Async`). When a listener must write to the DB in a new transaction after commit, configure an explicit **separate** transaction, such as a service called via proxy with `@Transactional(propagation = REQUIRES_NEW)`; avoid assuming an after-commit callback still has an active writable transaction like the original one.

### How Does `Scenario` Start Transactions?

Spring Modulith documentation states clearly that `Scenario.publish(...)` and `Scenario.stimulate(...)` execute the stimulus inside a **new transaction**, even if the JUnit test itself is already in another transaction. The goal is for `@TransactionalEventListener` listeners to see a valid transaction and receive the event at the proper phase.

Consequence:

> Data writes executed and committed by the stimulus **are not automatically rolled back by the test method's outer transaction**.

When the test uses a DB, use `andCleanup(...)` or a post-test fixture deletion strategy. For example:

```java
scenario.stimulate(() -> {
            orderService.submit(orderId);
        })
        .andCleanup(() -> testDataCleaner.deleteOrderAndProjections(orderId))
        .andWaitForEventOfType(OrderSubmitted.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArrive();
```

`testDataCleaner` is a project-defined test helper; it must delete data inside a valid transaction and in foreign-key dependency order. If a listener continues background work after the wait condition, premature cleanup can cause a race condition. Pick a completion signal reflecting the data needing cleanup, or isolate the DB per test.

### Transactional Listeners Without a Transaction

By default, `@TransactionalEventListener` **does not run** if there is no active transaction. Fallback execution can be enabled via `fallbackExecution = true`, but that is a business decision and should not be added merely to make a test pass. When testing transactional events, use a real transaction or let `Scenario` manage the stimulus as designed.

## 10. Comparing Synchronous and After-Commit Event Chains

Both listeners below can publish `ShipmentPrepared`, yet their execution ordering and impact differ:

**Option A: Default synchronous**

```java
@Component
class ImmediateShipmentListener {

    private final ApplicationEventPublisher events;

    ImmediateShipmentListener(ApplicationEventPublisher events) {
        this.events = events;
    }

    @EventListener
    public void on(ShipmentRequested event) {
        events.publishEvent(
                new ShipmentPrepared(event.orderId(), "STANDARD"));
    }
}
```

**Option B: After commit, asynchronous**

```java
@Component
class AsyncShipmentListener {

    private final ApplicationEventPublisher events;

    AsyncShipmentListener(ApplicationEventPublisher events) {
        this.events = events;
    }

    @ApplicationModuleListener
    public void on(ShipmentRequested event) {
        events.publishEvent(
                new ShipmentPrepared(event.orderId(), "STANDARD"));
    }
}
```

These two snippets are **mutually exclusive alternatives**; do not register both as beans handling the same `ShipmentRequested` in one demo, or each request would publish duplicate `ShipmentPrepared` events.

| Behavior | A: `@EventListener` | B: `@ApplicationModuleListener` |
| --- | --- | --- |
| Invocation timing | Upon event publication, under default multicaster config | After commit |
| Processing thread | Publisher's thread | Separate executor thread |
| Transaction | Usually joins publisher's transaction if present | New transaction for the listener |
| Does `publishEvent` wait for completion? | Yes, for synchronous listeners | No, for asynchronous processing |
| Suitable test approach | `PublishedEvents` or `Scenario`; ordering test if needed | `Scenario` + timeout, waiting for event/state |
| Error handling | Synchronous errors can propagate to caller | Asynchronous errors must be observed via tests, logs, retry/event registry |

**Note:** synchronicity is a property of *delivery to a listener*, not merely of the event class or calling `Scenario.publish(...)`. One publisher can dispatch synchronously to one listener while triggering asynchronous processing in another listener simultaneously.

## 11. Event Results and DB Changes Are Two Different Contracts

If a listener emits `ShipmentPrepared` while writing the shipment occurs in another process, an event-waiting test can pass even though the DB is not ready yet. When the contract must guarantee final state, use `andWaitForStateChange(...)`:

```java
scenario.publish(new ShipmentRequested(orderId))
        .andWaitForStateChange(
                () -> shipmentQuery.findByOrderId(orderId),
                found -> found.isPresent()
                        && "READY".equals(found.orElseThrow().status()))
        .andVerify(found -> {
            assertThat(found).isPresent();
            assertThat(found.orElseThrow().orderId()).isEqualTo(orderId);
        });
```

This example assumes `shipmentQuery.findByOrderId(...)` returns `Optional<ShipmentView>` and a listener writes to the DB. It illustrates waiting on state **observed via a repository**; concrete code must map to your real application.

`andWaitForStateChange` invokes the supplier via polling. The `Predicate` requires `READY`, avoiding premature passes when an `Optional` already holds `PENDING`. Queries should run in an appropriate read transaction to see fresh commits; do not use a fixed `Thread.sleep(...)` as a synchronization mechanism.

**Use event assertions when the contract is "this event is published". Use state assertions when the contract is "this state is reached".** Both complement architectural verification rather than replacing each other.

## 12. Common Mistakes When Testing Synchronous Event Publication

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `toArrive()` passes even though the listener runs asynchronously. | `Scenario` waits for the outcome; it does not measure synchronicity. | Inspect annotations/multicaster and assert completion timing when needed. |
| `publishEvent` returns but after-commit handler hasn't run. | Handler uses `@TransactionalEventListener` or `@ApplicationModuleListener`. | Wait for outcome with `Scenario`; do not assert immediately. |
| Synchronous handler runs yet DB shows no data. | Writes have not committed yet, or transaction/snapshot isolation hides them. | Test transaction commits and query state properly. |
| Test sees event but misses the real listener. | Test directly calls `publish` for the output event or mocks the handler under test. | Trigger from the right entry point and include the listener under test in the module context. |
| Test sees two identical events yet still passes. | `toArrive()` only requires at least one event. | Use `PublishedEvents` to assert count or verify idempotency. |
| `@TransactionalEventListener` never fires on direct publish. | Published outside a transaction; listener is skipped by default. | Use `Scenario.publish` or a properly configured transaction. |
| Suite fails flakily. | Fixed IDs, shared fixtures, parallel test execution. | Generate unique IDs, filter by correlation ID, clean up thoroughly. |
| Test times out when CI is busy. | Event actually runs asynchronously or timeout is unsuitable. | Use bounded `andWaitAtMost(...)` and analyze root cause. |
| Service rolls back due to listener failure. | Synchronous `@EventListener` throws inside publisher transaction. | Review transaction boundaries, error handling, and listener type per contract. |
| Importing internal packages from another module still runs. | Behavioral tests do not check package dependency rules. | Add `ApplicationModules.verify()`. |

### Timeouts When Using the Same DSL for Synchronous and Asynchronous Flows

`Scenario` lets you cap the wait duration:

```java
scenario.publish(new ShipmentRequested(orderId))
        .andWaitAtMost(Duration.ofSeconds(3))
        .forEventOfType(ShipmentPrepared.class)
        .matchingMappedValue(ShipmentPrepared::orderId, orderId)
        .toArriveAndVerify(event ->
                assertThat(event.serviceLevel()).isEqualTo("STANDARD"));
```

With synchronous listeners, the event may be ready almost immediately. With async listeners, `Scenario` keeps waiting until a matching event arrives or time runs out. **Timeout is a verification bound for outcomes**, not a way to force synchronous execution. Pick durations matching CI and processing SLAs instead of raising them indefinitely to mask bugs.

## 13. Integrating into the CI Quality Gate and Module Boundary Verification

A reliable Spring Modulith test suite needs at least two groups of checks:

**A. Architectural verification**

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void respectsModuleBoundaries() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

`Application.class` is the project's Spring Boot application class and must be replaced with your actual class. `ApplicationModules.verify()` catches cyclic dependencies, accesses into internal packages of other modules, and violations of declared module rules. A synchronous event test can pass even when architecture is broken, so structural checks cannot be skipped.

**B. Event and state behavioral verification**

Use `@ApplicationModuleTest`, `Scenario.publish(...)`/`stimulate(...)`, correlation ID matchers, payload assertions, and cleanup. For simple synchronous flows, `PublishedEvents` helps verify event counts; for after-commit callbacks, use `Scenario` to wait for events/state. With a real DB, build reproducible fixtures and use migrations matching the CI environment.

Example CI test execution, depending on the build tool:

```bash
./mvnw test
```

or:

```bash
./gradlew test
```

The pipeline should fail whenever architectural tests or integration tests fail. Avoid depending on local DB state, JUnit execution order, or an async listener "usually finishing in time" before assertions.

### Checklist Before Completing a Synchronous Event Scenario

- [ ] Identified **input event**, **listener**, **output event/state**, and module scope.
- [ ] Distinguished `@EventListener`, `@TransactionalEventListener`, `@Async`, and `@ApplicationModuleListener`.
- [ ] If **strict synchronicity** is required, verified execution order/timing and multicaster config, not just `toArrive()`.
- [ ] Used `publish` to test listener reaction or `stimulate` to test the service's business entry point.
- [ ] `@ApplicationModuleTest` bootstraps all beans needed for the test.
- [ ] Event matcher filters by the exact `orderId`/correlation ID.
- [ ] Included a terminal operation such as `toArriveAndVerify(...)` to execute the Scenario.
- [ ] Know which transactions committed; cleanup covers fixtures and side effects.
- [ ] DB contracts are verified with `andWaitForStateChange(...)` when required.
- [ ] Event emission count is asserted separately if the contract requires "exactly once".
- [ ] Have an independent `ApplicationModules.verify()` test protecting architectural boundaries and CI.

## 14. Practice Exercises

Using `ShippingService`, `ShippingPreparationListener`, and `ShipmentPrepared` from section 5:

1. **Synchronous or asynchronous?** Run `synchronouslyPreparesShipmentBeforeRequestReturns` when the listener uses `@EventListener`. Then replace it with `@ApplicationModuleListener`. Explain why asserting right after the service call may no longer be reliable, and how to use `Scenario` to wait.
2. **Contract distinction:** Compare `scenario.publish(new ShipmentRequested(id))` and `scenario.stimulate(() -> shippingService.requestShipment(id))`. Which one still detects a bug if the service forgets to call `publisher.publishEvent(...)`?
3. **Duplicate events:** Intentionally modify the handler to publish `ShipmentPrepared` twice. Why might `toArrive()` still pass? Write a `PublishedEvents` assertion to detect an event count other than 1.
4. **Transactions:** Change the listener to a default `@TransactionalEventListener`, and call `shippingService.requestShipment(id)` directly outside any transaction. What happens to the listener? Use `Scenario.publish(...)` to test inside a transaction.
5. **Synchronous errors:** Have the `@EventListener` throw `IllegalStateException`. What happens to `publishEvent(...)` and the publisher's transaction if the exception is uncaught? Contrast this with an `@Async` listener.
6. **Data verification:** Suppose `ShipmentPrepared` is published before another task writes to the DB. Write an `andWaitForStateChange(...)` test requiring `status = READY`, instead of relying on the event.
7. **Architectural boundary:** If `shipping` imports `com.acme.order.internal.OrderRepositoryImpl`, which test catches the violation even if synchronous event tests still pass?
8. **CI:** Analyze why sharing a `UUID` across tests or skipping cleanup causes flaky pipeline failures, even when listeners are completely synchronous.

**Hints:** (1) `@ApplicationModuleListener` runs after commit and asynchronously; (2) `stimulate` tests the service too, whereas `publish` bypasses it; (3) `PublishedEvents.ofType(...).matching(...)` then assert `hasSize(1)`; (4) default transactional listeners do not run without a transaction unless `fallbackExecution` is enabled; (5) synchronous exceptions propagate and can roll back transactions, whereas async errors follow executor handling; (6) state query + predicate; (7) `ApplicationModules.verify()`; (8) correlation IDs and cleanup.

## References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `Scenario.publish`, `stimulate`, new transactions, event/state completion, and cleanup.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): default synchronicity, `@ApplicationModuleListener`, transactional event mechanics, and `PublishedEvents`.
- [Spring Modulith — Scenario Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html): overloads of `publish` and `stimulate`.
- [Spring Modulith — Scenario.When Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.html): `andWaitForEventOfType`, `andWaitForStateChange`, `andCleanup`, and timeouts.
- [Spring Framework — ApplicationContext Events](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html): event multicaster and default synchronous listeners.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener` transaction phases, `AFTER_COMMIT`, and `fallbackExecution`.
- [Spring Framework — Async Scheduling and Execution](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `@Async`, task executors, and asynchronous exception handling.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): verifying module dependencies with `ApplicationModules.verify()`.
