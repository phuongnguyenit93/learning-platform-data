# Determining the Event Type to Wait For

## 1. Why Is Choosing the Right Event Type the Decisive Step?

In the **SPRING_MODULITH_VERIFICATION_TESTING** module, we verify Spring Modulith **architectural boundaries** using `ApplicationModules` and inter-module dependency rules, while testing **integration behavior** with `@ApplicationModuleTest`, events, databases, and the CI quality gate.

In the **Scenario** chapter, the question "Determining the event type to wait for" means:

> **After triggering a module behavior, which output event is the most direct evidence that the business contract under test actually happened?**

For example, the `shipping` module receives `OrderPaid` and publishes `ShipmentRequested`. If a test publishes `OrderPaid` itself and also waits for `OrderPaid.class`, the test can succeed solely because of **the input event sent by the test itself**, while `shipping` logic never executed at all. The right type must be `ShipmentRequested.class`, and the received event must also match `orderId`.

Picking the wrong event type causes three kinds of bugs:

- **False pass:** waiting for an event that always appears whenever the stimulus executes, without proving the target module processed successfully.
- **Confusing timeouts:** the handler emits a valid event, yet the test waits for the wrong class or a step outside the bootstrapped module scope.
- **Skewed test scope:** observing an intermediate event and wrongly concluding that DB state, external systems, or the whole workflow finished.

The goal of this lesson is to establish a method for **deriving the event type from the business contract**, using `Scenario.andWaitForEventOfType(...)` properly, and distinguishing between **event type**, **event content**, and **final state**.

## 2. Which API Represents the Event Type to Wait For?

Core Spring Modulith API:

```java
scenario.publish(new InputEvent(...))
        .andWaitForEventOfType(ExpectedOutputEvent.class)
        .matching(event -> /* event condition */)
        .toArriveAndVerify(event -> /* assertion */);
```

`andWaitForEventOfType(Class<E>)` takes a `Class<E>` describing **the Spring application event type to observe** and returns `Scenario.When<T>.EventResult<E>`. After this step, Java knows that `event` inside `matching` and `toArriveAndVerify` callbacks has type `E`.

Here are the distinct components:

| Component | Answers the Question | Example |
| --- | --- | --- |
| **Stimulus**: `publish(...)` or `stimulate(...)` | What triggered the system? | `OrderPaid(orderId)`. |
| **Event type**: `andWaitForEventOfType(...)` | Which outcome event type are we waiting for? | `ShipmentRequested.class`. |
| **Matcher**: `matching(...)` | Which event belongs to the exact scenario under test? | `event.orderId().equals(orderId)`. |
| **Assertion**: `toArriveAndVerify(...)` | Are the business properties of the outcome correct? | `event.carrier().equals("STANDARD")`. |
| **Terminal operation** | When does the scenario run and verify outcomes? | `toArrive()` / `toArriveAndVerify(...)`. |

Example with timeout:

```java
scenario.publish(new OrderPaid(orderId, "SKU-42", 2))
        .andWaitAtMost(Duration.ofSeconds(5))
        .forEventOfType(ShipmentRequested.class)
        .matchingMappedValue(ShipmentRequested::orderId, orderId)
        .toArriveAndVerify(event ->
                assertThat(event.carrier()).isEqualTo("STANDARD"));
```

`forEventOfType(Class<E>)` is the alternative to `andWaitForEventOfType(Class<E>)` for chains that previously configured `andWaitAtMost(...)` or `customize(...)`. Both specify **the exact same event type to wait for**.

**Important:** `andWaitForEventOfType(...)` only establishes the expectation; it does not complete the Scenario. You need a terminal operation like `toArrive()`, `toArriveAndVerify(...)`, or a corresponding terminal API to execute the scenario.

## 3. A Process for Picking the Right Event Type

When preparing a test, answer in order:

1. **Identify the module under test:** e.g. `shipping`, not the entire system.
2. **Choose the entry point (stimulus):** an `OrderPaid` event from another module, or a method on `ShippingService`?
3. **Read the output contract:** does shipping promise to publish `ShipmentRequested`, `ShipmentRejected`, save a `Shipment`, or all of them on different branches?
4. **Pick one piece of evidence matching the goal:** if the goal is "shipment creation request emitted", pick `ShipmentRequested.class`; if the goal is "DB transitioned to READY", pick a state query.
5. **Choose a correlation ID:** `orderId`, `paymentId`, or aggregate ID so you do not capture events of the same type from elsewhere.
6. **Check context scope:** is the listener producing the outcome actually bootstrapped by `@ApplicationModuleTest`?
7. **End with assertions:** verify the payload and, if needed, add a separate test for durable state.

```mermaid
flowchart TD
    A["Identify business behavior under test"] --> B["Stimulus: event or service?"]
    B --> C{"What is the expected outcome?"}
    C -->|"Spring application event"| D["Choose output event Class"]
    C -->|"DB / final state"| E["Choose andWaitForStateChange"]
    C -->|"Broker / external system"| F["Choose integration test at proper boundary"]
    D --> G["Check listener exists in module context"]
    G --> H["Filter by correlation ID"]
    H --> I["toArriveAndVerify: assert payload"]
    E --> J["Predicate + andVerify: assert state"]
```

**Key takeaway:** the chosen event must be **a meaningful business outcome**, not simply the easiest class to import or the event the test itself published.

## 4. A Flow Can Have Multiple Event Types

Suppose module `order` publishes `OrderPaid`. Module `shipping` processes two branches:

| Given / When | Output Event per Contract | Type to Wait For | Why |
| --- | --- | --- | --- |
| Order paid, valid quantity 2 | Shipping requests shipment creation. | `ShipmentRequested.class` | Proves the success branch. |
| Order paid, quantity 9 exceeds test policy limit | Shipping rejects the request. | `ShipmentRejected.class` | Proves the rejection branch. |
| Service creates order successfully | The order module announces order placement. | `OrderPlaced.class` | Proves **the order module** emitted its own event. |
| Handler writes shipment status `READY` | DB has a row with the right status. | **Do not wait on an event as a DB substitute** | Use `andWaitForStateChange(...)` with a predicate. |
| Message reached Kafka or RabbitMQ | Broker received or consumer completed it. | **Do not infer from internal Spring events** | Use broker/consumer integration tests and boundary signals. |

If a workflow emits multiple events `OrderValidated` → `ShipmentRequested` → `ShipmentCreated`, the type to wait for depends on the test's question:

- **"Was the order validated?"** Wait for `OrderValidated.class`.
- **"Was shipping requested?"** Wait for `ShipmentRequested.class`.
- **"Was the shipment created successfully?"** Wait for `ShipmentCreated.class` or the corresponding repository state.

Waiting for `OrderValidated` and concluding that a shipment was created **goes beyond the evidence the test provides**.

## 5. End-to-End Example: Picking the Right Event Type for the Shipping Module

Suppose the application has two application modules: `com.acme.order` and `com.acme.shipping`. The Java examples below focus on the testing API; running in a real project requires a Spring Boot application, the Spring Modulith test starter, and transaction infrastructure.

### 5.1. Public Event Contract of the Order Module

File `com/acme/order/OrderPaid.java`:

```java
package com.acme.order;

import java.util.UUID;

public record OrderPaid(UUID orderId, String sku, int quantity) {}
```

The event lives in the root package of `order`, which is the module's public API under default package partitioning. If placed in a subpackage `com.acme.order.api`, the project should declare `@NamedInterface` to expose the needed API. Never import internal classes of another module just to make a test compile.

### 5.2. Two Output Events of the Shipping Module

File `com/acme/shipping/ShipmentRequested.java`:

```java
package com.acme.shipping;

import java.util.UUID;

public record ShipmentRequested(
        UUID orderId, String sku, int quantity, String carrier) {}
```

File `com/acme/shipping/ShipmentRejected.java`:

```java
package com.acme.shipping;

import java.util.UUID;

public record ShipmentRejected(UUID orderId, String reason) {}
```

These two classes are **two distinct business event types**. Never use an overly broad `Object.class` or `ApplicationEvent.class` just to "catch any event".

### 5.3. Listener Publishing the Right Branch

File `com/acme/shipping/ShippingHandler.java`:

```java
package com.acme.shipping;

import com.acme.order.OrderPaid;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ShippingHandler {

    private final ApplicationEventPublisher events;

    ShippingHandler(ApplicationEventPublisher events) {
        this.events = events;
    }

    @ApplicationModuleListener
    public void on(OrderPaid paid) {
        // Illustrative policy to highlight the two test branches.
        if (paid.quantity() <= 0 || paid.quantity() > 5) {
            events.publishEvent(
                    new ShipmentRejected(paid.orderId(), "INVALID_QUANTITY"));
            return;
        }

        events.publishEvent(new ShipmentRequested(
                paid.orderId(), paid.sku(), paid.quantity(), "STANDARD"));
    }
}
```

`@ApplicationModuleListener` runs after commit and asynchronously in its own transaction. A test **cannot** rely on calling `publishEvent(OrderPaid)` and asserting immediately on the handler. `Scenario` creates a transaction for the stimulus and waits for the matching outcome event.

This is a simplified example. Inventory rules, SKU existence, and real integrations should be implemented separately if part of the application's contract.

### 5.4. Testing the Success Branch: Waiting for `ShipmentRequested.class`

File `src/test/java/com/acme/shipping/ShippingEventTypeTests.java`:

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
class ShippingEventTypeTests {

    @Test
    void requestsShipmentWhenQuantityIsValid(Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        scenario.publish(new OrderPaid(orderId, "SKU-42", 2))
                .andWaitAtMost(Duration.ofSeconds(5))
                .forEventOfType(ShipmentRequested.class)
                .matchingMappedValue(ShipmentRequested::orderId, orderId)
                .toArriveAndVerify(event -> {
                    assertThat(event.sku()).isEqualTo("SKU-42");
                    assertThat(event.quantity()).isEqualTo(2);
                    assertThat(event.carrier()).isEqualTo("STANDARD");
                });
    }
}
```

In this test:

- `OrderPaid` is the **input type**, actively published by the test.
- `ShipmentRequested` is the **expected output type**, emitted by shipping's handler.
- `matchingMappedValue(ShipmentRequested::orderId, orderId)` **selects the specific instance** among events of the same class.
- `toArriveAndVerify(...)` asserts the payload. A matching type with a wrong `carrier` still fails the test.
- The test **only** requires the event to be published within 5 seconds; it does not yet prove an external carrier system received the order.

`@ApplicationModuleTest` defaults to `STANDALONE` and boots `shipping` because the test is placed in this package. `OrderPaid` is on the classpath via `order`'s public API; the test does not need to boot `order`'s business services to publish a sample event.

### 5.5. Testing the Rejection Branch: Waiting for `ShipmentRejected.class`

In the same class:

```java
@Test
void rejectsShipmentWhenQuantityExceedsPolicy(Scenario scenario) {
    UUID orderId = UUID.randomUUID();

    scenario.publish(new OrderPaid(orderId, "SKU-42", 9))
            .andWaitForEventOfType(ShipmentRejected.class)
            .matching(event -> event.orderId().equals(orderId))
            .toArriveAndVerify(event ->
                    assertThat(event.reason()).isEqualTo("INVALID_QUANTITY"));
}
```

Even though the input is still `OrderPaid`, the output type for the failure branch is **`ShipmentRejected`**. If the test waits for `ShipmentRequested.class`, it will time out when the code properly follows the rejection branch. This shows that **the event type to wait for is determined by the scenario's contract and Given data**, not merely the handler method name.

When multiple valid outcome types exist depending on context, write tests with dedicated Given setups so each test expresses a single clear branch.

## 6. Why Is Waiting for the Input Type Wrong?

The following snippet compiles if the classes exist, yet offers almost no verification value for shipping:

```java
UUID orderId = UUID.randomUUID();

scenario.publish(new OrderPaid(orderId, "SKU-42", 2))
        .andWaitForEventOfType(OrderPaid.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArrive();
```

**Logical error:** `Scenario.publish` already published the exact `OrderPaid` event the test is waiting for. `ShippingHandler` might be completely dead, yet the `OrderPaid` expectation can still pass.

Correct form:

```java
scenario.publish(new OrderPaid(orderId, "SKU-42", 2))
        .andWaitForEventOfType(ShipmentRequested.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArriveAndVerify(event ->
                assertThat(event.quantity()).isEqualTo(2));
```

Some **valid** scenarios for waiting on the same event type can exist (for example, a service receives a request and intentionally emits **a new instance of the same class**), but in those cases a matcher must distinguish ID, phase, or attributes to prove it is **new output**, rather than the stimulus event. For most cross-module reaction tests, prefer an output event class distinct from the input class.

## 7. Class Picks the Type, Matcher Picks the Instance

`andWaitForEventOfType(ShipmentRequested.class)` only narrows **the event type**. When the system handles many orders, filter further by business data.

### 7.1. `matching(Predicate<E>)`

```java
scenario.publish(new OrderPaid(orderId, "SKU-42", 2))
        .andWaitForEventOfType(ShipmentRequested.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArriveAndVerify(event ->
                assertThat(event.sku()).isEqualTo("SKU-42"));
```

The event type is filtered first; then the predicate isolates the event belonging to the test's `orderId`.

### 7.2. `matchingMappedValue(Function<E, S>, S)`

```java
scenario.publish(new OrderPaid(orderId, "SKU-42", 2))
        .andWaitForEventOfType(ShipmentRequested.class)
        .matchingMappedValue(ShipmentRequested::orderId, orderId)
        .toArrive();
```

Concise syntax when you only need equality on a correlation key.

### 7.3. `matchingMapped(Function<E, S>, Predicate<S>)`

```java
scenario.publish(new OrderPaid(orderId, "SKU-42", 2))
        .andWaitForEventOfType(ShipmentRequested.class)
        .matchingMapped(
                ShipmentRequested::orderId,
                observed -> observed.equals(orderId))
        .toArrive();
```

Useful when extracting a field and applying custom logic. For simple equality, `matchingMappedValue` is easier to read.

### 7.4. Separating Filtering and Assertion

Instead of waiting for an event that simultaneously has the exact `orderId`, `sku`, and `carrier`, it is usually better to:

1. **Filter** by `orderId` to grab the right event.
2. **Assert** `sku`, `quantity`, and `carrier` inside `toArriveAndVerify`.

Example:

```java
scenario.publish(new OrderPaid(orderId, "SKU-42", 2))
        .andWaitForEventOfType(ShipmentRequested.class)
        .matchingMappedValue(ShipmentRequested::orderId, orderId)
        .toArriveAndVerify(event -> {
            assertThat(event.sku()).isEqualTo("SKU-42");
            assertThat(event.carrier()).isEqualTo("STANDARD");
        });
```

If `carrier` is wrong, the assertion immediately reports the **actual value** differing from `STANDARD`. If you put `carrier == "STANDARD"` inside the matcher itself, the test simply waits until timeout, making it hard to distinguish "no event" from "event arrived with wrong payload".

## 8. Waiting for an Event Type After Triggering a Service with `stimulate`

If the goal is testing **the source service creating the event**, start from the service using `Scenario.stimulate(...)`.

Suppose `ShippingRequestService.requestShipment(orderId)` is an API in the shipping module returning `UUID` and publishing `ShipmentRequested`. A test can look like:

```java
@Test
void servicePublishesShipmentRequested(Scenario scenario) {
    UUID orderId = UUID.randomUUID();

    scenario.stimulate(() -> {
                return shippingRequestService.requestShipment(orderId);
            })
            .andWaitForEventOfType(ShipmentRequested.class)
            .matchingMappedValue(ShipmentRequested::orderId, orderId)
            .toArriveAndVerify((event, returnedId) -> {
                assertThat(returnedId).isEqualTo(orderId);
                assertThat(event.orderId()).isEqualTo(returnedId);
            });
}
```

This example assumes `shippingRequestService` is an injected bean with a real implementation. `stimulate(Supplier<UUID>)` keeps the return value; `toArriveAndVerify((event, returnedId) -> ...)` receives **event first, stimulus result second**.

Comparison:

| Starting Point | What the Test Proves |
| --- | --- |
| `publish(new OrderPaid(...))` in the shipping module | Shipping **reacts** properly to the event from order. |
| `stimulate(() -> shippingRequestService.requestShipment(...))` | The shipping API **executes business logic and publishes** the right event. |

Do not replace the service under test with `publish` of the output event. If the service forgets to publish the event, a test using synthetic events can still pass.

## 9. Multiple Consecutive Event Types: Which Step to Wait For?

In a real workflow:

```mermaid
flowchart LR
    A["OrderPaid"] --> B["PaymentRecorded"]
    B --> C["InventoryReserved"]
    C --> D["ShipmentRequested"]
    D --> E["ShipmentDispatched"]
```

A test starting from `OrderPaid` that waits for `InventoryReserved.class` only verifies up to the stock reservation step. It does not prove shipment was requested.

**Pick the type based on the question:**

| What Needs Proving | Event to Wait For | What Not to Over-Conclude |
| --- | --- | --- |
| Payment was recorded in the flow. | `PaymentRecorded.class` | That stock was reserved. |
| Stock was reserved beforehand. | `InventoryReserved.class` | That it was handed off to the carrier. |
| Shipment creation request was emitted. | `ShipmentRequested.class` | That goods were delivered. |
| Order was handed to the carrier per event contract. | `ShipmentDispatched.class` | That the customer received the package without further proof. |

**Note on `@ApplicationModuleTest`:** intermediate events may be produced by listeners in other modules. If a test only boots one module, a multi-module chain may stop at the context boundary. Place tests in the module owning the outcome or widen the test scope intentionally. `DIRECT_DEPENDENCIES` and `ALL_DEPENDENCIES` add **modules that the module under test depends on**; they do not automatically boot every downstream event-consuming module.

For end-to-end flows requiring many real modules, a broader application-level integration test may be necessary.

## 10. Event Types in Java and Common Confusions

### 10.1. Domain Events Can Be Plain Java Records

Spring application events do not have to extend `ApplicationEvent`. A plain record like:

```java
public record ShipmentRequested(UUID orderId, String carrier) {}
```

can be sent via `ApplicationEventPublisher.publishEvent(...)` and received by an `@EventListener`. `Scenario.andWaitForEventOfType(ShipmentRequested.class)` clearly expresses the test's payload type.

Avoid `ApplicationEvent.class` or `Object.class` when a concrete event is expected: overly broad types weaken test intent and make failures hard to diagnose.

### 10.2. Picking Overly Broad Interfaces or Superclasses

If an application has a marker interface `ShippingEvent` with two implementations `ShipmentRequested` and `ShipmentRejected`, waiting only for `ShippingEvent.class` is ambiguous in business terms. Choose **the concrete event class** tied to the branch under test.

If the system uses generic wrappers or complex type hierarchies, check your Spring Modulith version and how events are captured/filtered. `Class<E>` describes the runtime class; **generic type parameters like `Envelope<ShipmentRequested>` cannot be distinguished simply via `Envelope.class`** due to Java type erasure. In those cases, design explicit event DTOs or match against the inner payload.

### 10.3. Spring Events Differ from Broker Messages

`ShipmentRequested.class` in `Scenario` is a **Spring application event type**. If the application externalizes events to Kafka/RabbitMQ, broker messages may be serialized to JSON with topics/routing keys and separate consumers. Waiting for an event in the Spring context does not by itself prove the broker received the message.

If the goal is **broker integration**, the test must observe the broker or consumer effects using suitable test infrastructure.

### 10.4. Events Inside Another Module's Internal Package

Never import `com.acme.order.internal.OrderEntityChanged` as an event contract just because you see it in source code. Under standard module conventions, the root package is the public API; subpackages underneath are internal by default unless exposed via a named interface. `ApplicationModules.verify()` catches invalid dependencies.

Events for inter-module communication should live in **the published API**, stay stable, and carry business semantics such as `OrderPaid`; avoid leaking entities or internal implementation classes in public event payloads.

## 11. When No Suitable Event Type Exists, Wait for State

Some requirements state that **the key outcome lives in the DB**, not an event:

> "After `OrderPaid`, the shipment record must have `status = READY`."

If a listener emits `ShipmentRequested` before the DB-updating transaction commits, an event-waiting test can pass before the DB reaches the desired state.

Suppose `shipmentQuery.findByOrderId(orderId)` returns `Optional<ShipmentView>`. Choose `andWaitForStateChange(...)`:

```java
scenario.publish(new OrderPaid(orderId, "SKU-42", 2))
        .andWaitForStateChange(
                () -> shipmentQuery.findByOrderId(orderId),
                result -> result.isPresent()
                        && "READY".equals(result.orElseThrow().status()))
        .andVerify(result ->
                assertThat(result.orElseThrow().status()).isEqualTo("READY"));
```

This example applies to a system **whose listener actually writes to the DB**; `ShippingHandler` in section 5 only illustrates event publication and did not implement shipment persistence. The repository/query must be provided by the application.

`andWaitForStateChange` polls with a predicate to wait for state **observed through a query**. With a DB, ensure the query reads committed data and fixtures are cleaned up. Never infer DB state solely from an event's presence.

## 12. Timeouts and Diagnosing Missing Selected Events

When `Scenario` waits for the wrong type, the test can time out just as if the listener never ran. Analyze in order:

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Times out yet input event was published. | Waited for the wrong type among `OrderPaid` / `ShipmentRequested` / `ShipmentRejected`. | Cross-check the business branch contract; pick the right output type. |
| Right class yet still times out. | Matcher filtered the wrong `orderId`, null field, or event from another transaction. | Inspect input correlation ID and output payload. |
| Listener never runs. | `@ApplicationModuleTest` lacks module or listener bean. | Check bootstrap scope and test class package location. |
| Transactional listener does not run. | No active transaction or stimulus did not commit. | Use `Scenario.publish`/`stimulate` and check transactions. |
| Event arrives very late. | `@ApplicationModuleListener` runs asynchronously, busy CI. | Choose realistic timeouts and inspect handler/executor errors. |
| Right type, wrong payload. | Business code emitted unexpected values. | Filter by ID first, then assert individual fields. |
| Event exists but final DB state is wrong. | Event emitted before listener committed. | Add an `andWaitForStateChange` test. |
| Broker event never appears in test. | Test observes Spring context, not the broker. | Set up tests at the broker/integration boundary. |

Example setting a bounded wait time:

```java
scenario.publish(new OrderPaid(orderId, "SKU-42", 2))
        .andWaitAtMost(Duration.ofSeconds(5))
        .forEventOfType(ShipmentRequested.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArriveAndVerify(event ->
                assertThat(event.carrier()).isEqualTo("STANDARD"));
```

Do not replace `Scenario` with a fixed `Thread.sleep(...)`: `sleep` does not know whether the right event type arrived and makes tests slow and flaky in CI.

### Diagnosing with `PublishedEvents` When Appropriate

`PublishedEvents` lets you query events recorded inside `@ApplicationModuleTest`:

```java
@Test
void recordsShipmentEvent(PublishedEvents events) {
    // Setup and synchronous module business call.
    var matching = events.ofType(ShipmentRequested.class)
            .matching(ShipmentRequested::orderId, orderId);

    assertThat(matching).hasSize(1);
}
```

This is a **short illustrative snippet**: `orderId` and the actual stimulus must be declared in the test. `PublishedEvents` fits inspecting emitted events, especially in synchronous flows. With async listeners, immediate assertions may read too early; `Scenario` provides clearer waiting mechanics.

Also, `toArrive()` only requires **at least one matching event**, not that the event was published exactly once. If the contract requires an exactly-once effect, verify idempotency/durable state or assert event counts using a dedicated check.

## 13. Negative Tests and Rejection Events

Some business rules are phrased as **the absence** of an event type:

> "If the quantity is invalid, `ShipmentRequested` must not be emitted."

A test waiting for `ShipmentRejected` is often more useful if **the contract defines a rejection event**, because it verifies the reason as well:

```java
scenario.publish(new OrderPaid(orderId, "SKU-42", 9))
        .andWaitForEventOfType(ShipmentRejected.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArriveAndVerify(event ->
                assertThat(event.reason()).isEqualTo("INVALID_QUANTITY"));
```

If the true requirement is "do not publish event X", Spring Modulith **in versions supporting `EventResult.notToArrive()`** supports verifying absence within a **bounded wait window**:

```java
scenario.publish(new OrderPaid(orderId, "SKU-42", 9))
        .andWaitAtMost(Duration.ofSeconds(1))
        .forEventOfType(ShipmentRequested.class)
        .matching(event -> event.orderId().equals(orderId))
        .notToArrive();
```

Check whether your Spring Modulith version supports `notToArrive()`. Passing only means **no matching event appeared within the wait window**, not that a delayed event can never arrive. For explicit rejection contracts, you can combine a rejection-event test with checking the DB created no unintended shipment.

## 14. Bringing Event Type Selection into the CI Quality Gate

A test waiting for the right event type is a **behavioral** check. It cannot verify module package boundaries or dependencies on its own. Keep an independent architectural test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleDependencies() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

Replace `Application.class` with your project's Spring Boot application class. `ApplicationModules.verify()` detects cyclic dependencies, invalid internal accesses, and broken module dependency rules.

For behavioral tests, use `@ApplicationModuleTest` + `Scenario` with:

- **Concrete event types** belonging to the output contract.
- **Correlation ID matchers** and payload assertions.
- **Bounded timeouts** suitable for synchronous/asynchronous listeners.
- **Independent fixtures**, proper transactions, and cleanup for DB writes.
- **Module scope sufficient to boot listeners**, without accidentally mocking the component under test.
- **Dedicated state tests** whenever outcomes must be confirmed via the database.

Tests can be run with `./mvnw test` or `./gradlew test`, depending on your build tool. The CI quality gate must fail if architectural or behavioral tests fail; never "fix" a test by switching to wait for an easier-to-observe event that no longer represents the contract.

## 15. Practice Exercises

Based on `OrderPaid`, `ShipmentRequested`, and `ShipmentRejected` in section 5:

1. **Choose the event type:** Given `quantity = 2`, When `OrderPaid` is published, Then a shipment request is created. Explain why `ShipmentRequested.class` is right and `OrderPaid.class` is wrong.
2. **Rejection branch:** Given `quantity = 9`, choose the type to wait for. Write a matcher by `orderId` and assert the rejection reason.
3. **Wrong payload:** Change `carrier = "STANDARD"` in the listener to `"EXPRESS"`. Would a test using only `toArrive()` catch it? What assertion should be added?
4. **Two concurrent orders:** `orderId` A and B both emit `ShipmentRequested`. Write `matchingMappedValue(...)` so test A does not accidentally accept B's event.
5. **Changing the entry point:** Switch from `scenario.publish(new OrderPaid(...))` to `scenario.stimulate(() -> service.markPaid(...))`. What extra behavior is tested, and in which module scope must the test reside?
6. **Intermediate event:** A workflow emits `InventoryReserved` before `ShipmentCreated`. If the goal is "the shipment has been created", which type carries the right meaning?
7. **DB state:** The listener emits `ShipmentRequested` before writing `READY` to the DB. Why is waiting for the event insufficient? Write an `andWaitForStateChange(...)` test.
8. **Module API:** An event contract is placed in `com.acme.order.internal` and `shipping` imports it directly. Which check catches the boundary violation? How should public events be organized?
9. **CI:** Disable the shipping listener while keeping the `OrderPaid` stimulus. Compare a test waiting for `OrderPaid.class` vs. a test waiting for `ShipmentRequested.class`.
10. **External broker:** If `ShipmentRequested` is forwarded to Kafka, what kind of test should be added to verify consumer processing?

**Hints:** (1) output events provide evidence of the module's reaction; (2) `ShipmentRejected.class`; (3) `toArriveAndVerify` checking `carrier`; (4) matcher on `orderId`; (5) `stimulate` tests the source service too; (6) `ShipmentCreated` or the corresponding state; (7) state query + predicate; (8) `ApplicationModules.verify()` and API/named interfaces; (9) waiting for the input event can falsely pass; (10) integration tests at the broker/consumer boundary.

## References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `Scenario`, `andWaitForEventOfType`, matchers, timeouts, and state testing.
- [Spring Modulith — Scenario.When API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.html): signatures for `andWaitForEventOfType(Class<E>)` and `forEventOfType(Class<E>)`.
- [Spring Modulith — Scenario.When.EventResult API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.EventResult.html): `matching`, `matchingMapped`, `matchingMappedValue`, and terminal operations.
- [Spring Modulith — Scenario API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html): `publish`, `stimulate`, and usage inside `@ApplicationModuleTest`.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): inter-module events, `@ApplicationModuleListener`, and `PublishedEvents`.
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): module API packages, internal package boundaries, and `@NamedInterface`.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): verifying architectural dependencies with `ApplicationModules.verify()`.
