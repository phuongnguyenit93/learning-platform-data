# Stimulate to Trigger Behavior

## 1. Why Use `stimulate` in Module Tests?

The **SPRING_MODULITH_VERIFICATION_TESTING** module focuses on verifying architectural boundaries with `ApplicationModules`, inter-module dependency rules, and testing behavior with `@ApplicationModuleTest`. Beyond confirming a module has no invalid dependencies, we also need to know whether a **call into the module** actually produces the expected outcome: persisting data, changing state, publishing events, and triggering integration flows.

In the **Scenario** chapter, **`Scenario.stimulate(...)`** expresses **When**: performing an action on the system—typically invoking a Spring bean or module API—and letting `Scenario` observe the outcome. For example:

> **Given:** The order ID does not exist yet and the ordered quantity is 2 items.
>
> **When (stimulate):** Call `orderingService.placeOrder(...)`.
>
> **Then:** The order is written to the database and an `OrderPlaced` event arrives containing the matching `orderId`.

Instead of calling the bean yourself and immediately checking asynchronous events, you pass the call into `Scenario` so the framework establishes the transaction, observes events or state, waits within bounds, and executes assertions.

```mermaid
sequenceDiagram
    participant T as JUnit / @ApplicationModuleTest
    participant S as Scenario
    participant B as Module bean
    participant DB as Database
    participant E as Event listener

    T->>T: Given: prepare committed fixture
    T->>S: stimulate(() -> bean.action(...))
    T->>S: andWaitForEventOfType(...) / andWaitForStateChange(...)
    T->>S: toArriveAndVerify(...) / andVerify(...)
    Note over S: Terminal operation starts executing the scenario
    S->>B: Invoke behavior inside a transaction
    B->>DB: Write changes
    B-->>S: Return value (if any)
    S-->>E: Event published / listener processes
    S->>S: Wait for matching event or state
    S-->>T: Pass outcome to assertion
    S->>S: Run registered cleanup
```

**Distinction:** `stimulate` is not a mock or a command that "forces" a given event to appear. It **invokes real behavior** within the bootstrapped Spring context; if a required bean, data row, or listener is absent, the test may fail. To confirm which module owns a behavior, choose the right entry point and `@ApplicationModuleTest` scope.

## 2. How Does `stimulate` Differ from `publish`?

`Scenario` has two commonly used starting points:

| API | Test Input | Best Suited Goal | Important Note |
| --- | --- | --- | --- |
| `scenario.publish(event)` | A pre-constructed **event**. | Testing how a module reacts when receiving an event from another module. | Skips the logic that creates the event on the publisher side; does not prove the source module works properly. |
| `scenario.stimulate(() -> service.method())` | A **method invocation** on a bean or module entry point. | Testing flows starting from a business API, including persisting data, publishing events, and returning results. | Requires the right beans and related components to be bootstrapped. |

Example with the `order` module:

```java
// Only test the receiving module's reaction to an already-created event.
scenario.publish(new OrderPlaced(orderId, "SKU-42", 2))
        .andWaitForEventOfType(ReservationRequested.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArrive();

// Test the behavior of the service creating the order.
scenario.stimulate(() -> {
            orderingService.placeOrder(orderId, "SKU-42", 2);
        })
        .andWaitForEventOfType(OrderPlaced.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArrive();
```

These are two distinct testing goals. `publish` fits tests for an **event-consuming** module; `stimulate` fits tests for the **business-owning module calling a service**. If a downstream module is not bootstrapped in a `STANDALONE` test, an event published by the current module will not automatically trigger listeners in that other module.

## 3. Overloads of `Scenario.stimulate(...)`

The Spring Modulith API provides several stimulus forms. The first two are the most fundamental:

| Signature | When to Use? | Keeps Return Value for Assertions? |
| --- | --- | --- |
| `stimulate(Runnable)` | The call only matters for side effects; no return value is needed. | No, the stimulus result type is `Void`. |
| `stimulate(Supplier<S>)` | The call returns an `S` such as `UUID`, DTO, or transaction code that must be compared with the event/state. | Yes, the result is retained for use in the terminal operation. |
| `stimulate(Function<TransactionOperations, S>)` | You want to actively use the transaction API inside the callback. | Yes. |
| `stimulate(BiConsumer<TransactionOperations, ApplicationEventPublisher>)` | You need both transaction operations and an event publisher inside the stimulus, with no return value. | No. |
| `stimulate(BiFunction<TransactionOperations, ApplicationEventPublisher, S>)` | You need both components above and return a result `S`. | Yes. |

### The `Runnable` Form

```java
scenario.stimulate(() -> {
            orderingService.confirmOrder(orderId);
        })
        .andWaitForEventOfType(OrderConfirmed.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArriveAndVerify(event ->
                assertThat(event.orderId()).isEqualTo(orderId));
```

The curly braces make it clear the lambda **does not return a value**, selecting the `Runnable` overload. `confirmOrder` is an illustrative application API. After invoking it, the test waits for the business event; methods that return `void` themselves also match this form.

### The `Supplier<S>` Form

```java
scenario.stimulate(() -> {
            return orderingService.placeOrder(orderId, "SKU-42", 2);
        })
        .andWaitForEventOfType(OrderPlaced.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArriveAndVerify((event, returnedOrderId) -> {
            assertThat(returnedOrderId).isEqualTo(orderId);
            assertThat(event.orderId()).isEqualTo(returnedOrderId);
        });
```

Here assume `placeOrder(...)` returns a `UUID`. Writing `return` inside the lambda clearly selects `Supplier<UUID>`. `toArriveAndVerify((event, returnedOrderId) -> ...)` receives **the observed event as its first argument** and **the stimulus result as its second argument**. As a result, the test can cross-check **the service's synchronous output** against **the event output** of the same execution.

> In Java, certain method call expressions can fit both value-returning lambdas and `void` lambdas when overloaded. To keep test code unambiguous, use a block with `return` for `Supplier` and a block without `return` for `Runnable`, or explicitly type the `Supplier<T>` / `Runnable`.

### Advanced Overload with `TransactionOperations`

If you need explicit transaction control during stimulation:

```java
scenario.stimulate(transactionOperations ->
            transactionOperations.execute(status ->
                    orderingService.placeOrder(orderId, "SKU-42", 2)))
        .andWaitForEventOfType(OrderPlaced.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArriveAndVerify((event, id) ->
                assertThat(event.orderId()).isEqualTo(id));
```

`transactionOperations` is passed into the callback by the framework. This example illustrates the `Function<TransactionOperations, UUID>` form; for straightforward use cases, `stimulate(Supplier)` is usually easier to read because `Scenario` already supplies the necessary transaction. Overloads including `ApplicationEventPublisher` are meant for cases requiring explicit coordination between transactional operations and event publishing inside a single stimulus.

## 4. End-to-End Example: Calling a Service to Create an Order and Verifying the Event

Suppose the application has the `com.acme.order` module. The service provides the `placeOrder` business entry point:

1. Validate that the ordered quantity is valid.
2. Save an order with status `SUBMITTED` through the module's repository.
3. Publish the public event `OrderPlaced`.
4. Return the order `UUID`.

**Event contract** (for example, in `com/acme/order/api/OrderPlaced.java`):

```java
package com.acme.order.api;

import java.util.UUID;

public record OrderPlaced(UUID orderId, String sku, int quantity) {}
```

**Application service** (illustrating the relevant logic):

```java
package com.acme.order;

import java.util.UUID;
import com.acme.order.api.OrderPlaced;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderingService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public OrderingService(OrderRepository orders,
                           ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public UUID placeOrder(UUID orderId, String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        orders.save(new OrderEntity(orderId, sku, quantity, "SUBMITTED"));
        events.publishEvent(new OrderPlaced(orderId, sku, quantity));

        return orderId;
    }
}
```

`OrderRepository` and `OrderEntity` in this example are project-defined module components, such as a JPA repository and entity with fields `orderId`, `sku`, `quantity`, and `status`. To run this example in a real project, implement them along with the corresponding DB schema and migrations. Illustrative snippets do not replace a complete Spring Boot project.

**Testing with `@ApplicationModuleTest`** (test class in package `com.acme.order`):

```java
package com.acme.order;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.UUID;

import com.acme.order.api.OrderPlaced;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class OrderingServiceScenarioTests {

    @Autowired OrderingService orderingService;
    @Autowired OrderRepository orders;

    @Test
    void createsOrderAndPublishesMatchingEvent(Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        // GIVEN: unique order ID, repository in a clean state.
        assertThat(orders.existsById(orderId)).isFalse();

        // WHEN: invoke the module's actual API, keeping the returned UUID.
        scenario.stimulate(() -> {
                    return orderingService.placeOrder(orderId, "SKU-42", 2);
                })
                .andCleanup(createdId -> orders.deleteById(createdId))
                .andWaitAtMost(Duration.ofSeconds(3))
                .forEventOfType(OrderPlaced.class)
                .matchingMappedValue(OrderPlaced::orderId, orderId)
                .toArriveAndVerify((event, returnedId) -> {
                    assertThat(returnedId).isEqualTo(orderId);
                    assertThat(event.sku()).isEqualTo("SKU-42");
                    assertThat(event.quantity()).isEqualTo(2);
                });
    }
}
```

Meaning of each part:

| Step | Specific Code | Purpose |
| --- | --- | --- |
| **Given** | `UUID.randomUUID()`; check order does not exist yet. | Keeps each test independent and avoids duplicate-ID events. |
| **Stimulate** | `() -> { return orderingService.placeOrder(...); }` | Triggers the module's real business entry point. |
| **Transaction** | Coordinated by `Scenario` and `@Transactional` on the service. | Ensures transactional events have an appropriate transaction. |
| **Cleanup** | `andCleanup(createdId -> orders.deleteById(createdId))` | Deletes the record created by the stimulus after the scenario finishes. |
| **Wait** | `andWaitAtMost(...).forEventOfType(...)` | Waits up to the configured timeout to receive an event of the right type. |
| **Filter** | `matchingMappedValue(OrderPlaced::orderId, orderId)` | Avoids mistakenly asserting on an `OrderPlaced` from another transaction. |
| **Assert** | `toArriveAndVerify((event, returnedId) -> ...)` | Cross-checks the event against the service return value. |

**Guarantee scope:** this test proves the service returned the right UUID and published an `OrderPlaced` event with matching payload. It **does not by itself prove** that another module consumed the event, or that every listener side effect committed. If the contract must guarantee final DB state, add state verification or another test waiting on data.

### Why Is There a Terminal Operation at the End?

`stimulate(...)` constructs a `Scenario.When<T>`, while methods like `andWaitForEventOfType(...)` or `andWaitForStateChange(...)` define completion criteria. The chain is **executed when the terminal operation is called**:

- For events: `toArrive()`, `toArriveAndVerify(...)`.
- For state: `andVerify(...)`.
- For forbidden events (when applicable): `notToArrive()`.

Do not write an incomplete chain such as:

```java
// WRONG: scenario configured, missing terminal operation.
scenario.stimulate(() -> {
            orderingService.confirmOrder(orderId);
        })
        .andWaitForEventOfType(OrderConfirmed.class);
```

Every test must end with a concrete check so the stimulus and observation criteria actually execute.

## 5. When You Need to Wait for State Changes Instead of Events

An event is not always the business contract you need to confirm. For instance, an operation sends an order to an asynchronous processor that transitions its status from `SUBMITTED` to `READY`. The module provides `orderQuery.findStatus(orderId)` returning `Optional<String>`. Assume the module's listener handles the request and updates the DB.

```java
@Test
void eventuallyMarksOrderReady(Scenario scenario) {
    UUID orderId = UUID.randomUUID();

    scenario.stimulate(() -> {
                return orderingService.placeOrder(orderId, "SKU-42", 2);
            })
            .andCleanup(createdId -> orders.deleteById(createdId))
            .andWaitForStateChange(
                    () -> orderQuery.findStatus(orderId),
                    status -> status.filter("READY"::equals).isPresent())
            .andVerify((status, returnedId) -> {
                assertThat(returnedId).isEqualTo(orderId);
                assertThat(status).contains("READY");
            });
}
```

In this example, `orderQuery` is an illustrative query bean of the module; it can be injected into the test just like `orderingService`. The two arguments of `andVerify((state, stimulusResult) -> ...)` are **the observed state** and **the stimulus result**, respectively. By passing a predicate, the test waits **specifically for the READY status**, rather than stopping as soon as any non-matching `Optional` appears.

`Scenario` uses polling to repeatedly evaluate the state supplier. Choose a query that reflects **committed** state (for example, querying each time via an appropriate transaction mechanism), avoiding caches or transactions holding a stale snapshot that would make the test wait forever. If you only need a record to be present, the default `andWaitForStateChange(Supplier)` treats a non-`null` value, a present `Optional`, or `true` `boolean` as the completion condition.

When you need to verify that an event **does not arrive** after a stimulus, you can use a bounded wait window:

```java
scenario.stimulate(() -> {
            orderingService.rejectOrder(orderId);
        })
        .andWaitAtMost(Duration.ofSeconds(1))
        .forEventOfType(OrderShipped.class)
        .matching(event -> event.orderId().equals(orderId))
        .notToArrive();
```

This example assumes the `rejectOrder` and `OrderShipped` contracts exist. `notToArrive()` only proves **no matching event was published within the wait window**, not that the event will never appear afterward.

## 6. Transactions When Using `stimulate`

`@ApplicationModuleListener` typically runs through a transactional listener, which may execute asynchronously and in its own transaction. Calling a service from JUnit outside a transaction and asserting immediately makes it easy to miss outcomes or fail to trigger after-commit listeners properly.

Spring Modulith executes stimuli defined via `scenario.stimulate(...)` inside a **new transaction**, even when the test itself has an outer transaction. That ensures events published by beans reach transactional event listeners at the right commit point. However, this introduces an important consequence:

> **Database writes committed by the stimulus will not automatically roll back when the test ends.** You must actively clean up fixtures and side effects.

Bad example:

```java
@Test
void fragileTest() {
    orderingService.placeOrder(orderId, "SKU-42", 2);
    assertThat(orderReadModel.findStatus(orderId))
            .contains("READY"); // May still be processing asynchronously.
}
```

Expressing the intent clearly with `Scenario`:

```java
@Test
void robustTest(Scenario scenario) {
    scenario.stimulate(() -> {
                orderingService.placeOrder(orderId, "SKU-42", 2);
            })
            .andWaitForStateChange(
                    () -> orderReadModel.findStatus(orderId),
                    state -> state.filter("READY"::equals).isPresent())
            .andVerify(state -> assertThat(state).contains("READY"));
}
```

In real tests, add cleanup for generated records. In particular, **Given** data (such as creating customers, products, balances, or permissions) must be committed **before the stimulus** if listeners will read it from a separate transaction. If `@Transactional` is used on the JUnit method, understand propagation and commit timing clearly; default test rollback will not erase results already committed by `stimulate`.

## 7. Registering Cleanup Based on the Stimulus Result

When the `Supplier<S>` overload returns an ID, `andCleanup(Consumer<S>)` receives that exact value. This is helpful because you do not need to manage an external variable and hope every path uses the same ID.

```java
scenario.stimulate(() -> {
            return orderingService.placeOrder(
                    UUID.randomUUID(), "SKU-42", 2);
        })
        .andCleanup(createdId -> {
            orderTestCleaner.deleteOrderAndProjections(createdId);
        })
        .andWaitForEventOfType(OrderPlaced.class)
        .toArriveAndVerify((event, createdId) ->
                assertThat(event.orderId()).isEqualTo(createdId));
```

`orderTestCleaner` is a **project-provided** test helper. Since the UUID is generated directly inside the `Supplier`, the entire flow shares a single return value. `andCleanup(...)` is designed to run once the Scenario completes, regardless of whether verification passes or fails.

If the stimulus has no return value (`Runnable`), use `andCleanup(Runnable)` and capture the previously created ID:

```java
UUID orderId = UUID.randomUUID();

scenario.stimulate(() -> {
            orderingService.confirmOrder(orderId);
        })
        .andCleanup(() -> orderTestCleaner.deleteOrderAndProjections(orderId))
        .andWaitForEventOfType(OrderConfirmed.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArrive();
```

Practical considerations you must manage yourself:

- Delete both **Given** data and records created during the stimulus or listener; delete in proper foreign-key order.
- Run cleanup inside an appropriate transaction if writing/deleting in the DB.
- If a handler continues background work after Scenario's completion signal, cleanup may race with the handler. Choose a strong enough completion signal or isolate test data.
- If an error occurs **before** Scenario is built/executed (such as fixture creation failing), Scenario's cleanup callback may not be enough; you need fallback cleanup like `@AfterEach`, DB reset, or a test container.
- Do not reuse fixed IDs across parallel tests sharing a single DB.

## 8. Choosing the Right `@ApplicationModuleTest` Scope

`@ApplicationModuleTest` defaults to booting the module containing the test class in `STANDALONE` mode. `Scenario.stimulate(...)` can only invoke beans present in that Spring context.

| Need | Suggested Test Organization | Meaning |
| --- | --- | --- |
| Service in `order` module publishes `OrderPlaced`. | Place test in `order`, use `STANDALONE` and `stimulate(orderService)`. | Verifies behavior and events of the source module. |
| Listener in `inventory` module receives `OrderPlaced`. | Place test in `inventory`, and `publish(OrderPlaced)` into the inventory-only context. | Verifies reaction of the receiving module in isolation. |
| Real flow spanning multiple modules and DB. | Choose an integration scope booting enough beans; consider dependency modes or broader application tests. | Confirms multi-module flow at the cost of heavier execution. |
| Bean in current module references an out-of-scope bean. | Use `@MockitoBean` for outbound ports or deliberately expand the bootstrap mode. | Avoids missing bean errors when building the context. |

`STANDALONE`, `DIRECT_DEPENDENCIES`, and `ALL_DEPENDENCIES` follow **module-declared dependency relationships**. `ALL_DEPENDENCIES` does not automatically enable every downstream module consuming events in the reverse direction. Therefore, when testing a full flow, verify that target module listeners are actually present in the context. The number of beans booted is not a measure of test quality; start from the contract that needs guaranteeing.

## 9. Common Mistakes When Using `stimulate`

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| Test does not run logic as expected. | `Scenario` chain is missing `toArrive...()` or `andVerify(...)`. | Add a terminal operation. |
| Test waits for event until timeout. | Service does not publish the event, listener is missing from context, predicate is wrong, or processing is slow. | Check event contract, bootstrap scope, correlation ID, and timeout. |
| Test passes alone, fails in the full suite. | Same event type from another flow or shared DB records. | Attach a unique `orderId`, use `matching(...)`, and clean up. |
| State query returns stale data. | Query runs inside a transaction/snapshot that cannot see the new commit. | Observe state via a query with proper transaction boundaries. |
| Test passes even though the business API under test wasn't called. | Used `publish` to replace the service call completely. | Choose `stimulate` if the requirement needs to prove the service processes correctly. |
| Return value is unavailable in assertion. | Selected `Runnable`, which discards the result. | Use `Supplier<S>` and the `toArriveAndVerify((event, result) -> ...)` overload. |
| Data remains after the test. | Assumed `@Transactional` on the test would roll back the stimulus. | Register `andCleanup` and delete committed data. |
| Event check passes but DB side effect is wrong. | Only asserted on the event without verifying DB state. | Add a Scenario waiting on state or a separate state-verifying test. |

A mistake in test intent to avoid:

```java
UUID id = orderingService.placeOrder(orderId, "SKU-42", 2);

// WRONG INTENT: the action already ran outside Scenario.
// This Scenario only publishes a brand-new event and does not test the service above.
scenario.publish(new OrderPlaced(id, "SKU-42", 2))
        .andWaitForEventOfType(ReservationRequested.class)
        .toArrive();
```

If the goal is to test that `placeOrder` triggers the full expected reaction, place **the service call itself** inside `stimulate`, then observe the corresponding output.

## 10. Test Quality and the CI Quality Gate

A strong Spring Modulith test suite needs to combine **structural verification** and **behavioral verification**.

**Architectural verification** (for example, JUnit):

```java
@Test
void respectsApplicationModuleBoundaries() {
    ApplicationModules.of(Application.class).verify();
}
```

This is a separate test from `Scenario`; `Application.class` should be replaced with the project's real Spring Boot application class. `ApplicationModules.verify()` catches inter-module dependency problems, internal package access, and declared architectural rules. `stimulate` cannot replace this check.

**Behavioral verification**: use `@ApplicationModuleTest` and `Scenario.stimulate(...)` with controlled Given state, events filtered by correlation ID, bounded timeouts, assertions on payload or DB state, and cleanup after commit.

In the CI pipeline (for example `./mvnw test` or `./gradlew test` depending on the project's build tool), require the build to fail whenever architectural or integration tests fail. With a real DB, use consistent migrations and test datasources without relying on leftover data; if needed, use Testcontainers to reproduce the test environment.

### Checklist Before Accepting a `stimulate` Test

- [ ] `stimulate` starts from **the bean/API under test**, not from a call executed beforehand.
- [ ] Decided clearly between **Runnable or Supplier** and whether the return value needs to be retained.
- [ ] Created **Given** before the stimulus, with required data committed if listeners use another transaction.
- [ ] The chain ends with a **terminal operation** so the Scenario runs.
- [ ] Expectations match the contract: **event with exact payload**, **final state**, or both across appropriate tests.
- [ ] Matchers scope down by transaction ID or specific entity identifier.
- [ ] Timeout fits listener latency and CI environment conditions.
- [ ] Cleanup handles stimulus-committed data and side effects; every test is independent.
- [ ] Selected the right `@ApplicationModuleTest` scope and mocked out-of-scope dependencies if needed.
- [ ] Have an independent `ApplicationModules.verify()` test verifying architectural boundaries.

## 11. Practice Exercises

Using the `placeOrder(orderId, sku, quantity)` and `OrderPlaced` contracts from section 4:

1. Write `Scenario.stimulate(Runnable)` to verify that `confirmOrder(orderId)` publishes `OrderConfirmed`. Explain why no stimulus return value is available in the assertion.
2. Rewrite using `stimulate(Supplier<UUID>)` to check that both `returnedOrderId` and `event.orderId()` share the same ID.
3. Create a test where `events.publishEvent(...)` is intentionally disabled in the service. Point out which check times out and how it differs from checking the return value.
4. Suppose a listener transitions status from `SUBMITTED` to `READY` in a separate transaction. Write `andWaitForStateChange(...)` with a predicate waiting specifically for `READY`, instead of `Thread.sleep(...)`.
5. Remove `andCleanup(...)` and run the test multiple times. Analyze the risk of leftover data and why test rollback does not automatically undo a stimulus's committed transaction.
6. Introduce a dependency from `order` to an internal package of `inventory`. Which check detects that architectural issue, and why might the `stimulate` test still pass?

**Hints:** (1) use a block lambda without `return`; (2) use a block with `return` and `toArriveAndVerify((event, result) -> ...)`; (3) omitting event publishing causes the event wait test to fail even though the service may still return a UUID; (4) use `andWaitForStateChange(supplier, predicate)`; (5) active cleanup; (6) use `ApplicationModules.verify()`.

## References

- [Spring Modulith – Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `Scenario`, stimulate, transactions, and outcome waiting steps.
- [Spring Modulith – Scenario API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html): overloads of `stimulate`.
- [Spring Modulith – Scenario.When API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.html): `andCleanup`, `andWaitAtMost`, `andWaitForEventOfType`, and `andWaitForStateChange`.
- [Spring Modulith – Scenario.When.EventResult API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.EventResult.html): filtering events and verifying events together with stimulus results.
- [Spring Modulith – Scenario.When.StateChangeResult API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.StateChangeResult.html): verifying state together with return values.
- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): verifying dependency boundaries with `ApplicationModules.verify()`.
