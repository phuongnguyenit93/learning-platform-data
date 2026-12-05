# AndWaitForEvent to Wait for Published Events

## 1. Purpose of Waiting for Events in Scenario

The **SPRING_MODULITH_VERIFICATION_TESTING** module builds skills for verifying architectural boundaries and behavior in Spring Modulith: using `ApplicationModules.verify()` to enforce inter-module dependencies, `@ApplicationModuleTest` to test a module in an appropriate Spring context, and `Scenario` to verify events, database changes, and integrations do not regress in CI.

In the **Scenario** chapter, the topic "AndWaitForEvent to wait for published events" refers to the step of **observing an outcome that is an application event**. The exact Spring Modulith Java API is **`andWaitForEventOfType(Class<E>)`** on `Scenario.When<T>`, not a standalone method named `andWaitForEvent(...)`.

Business example:

> **Given:** Order `orderId` has been validly paid.
>
> **When:** The shipping module receives `OrderPaid(orderId)`.
>
> **Then:** The shipping module publishes `ShipmentRequested(orderId, "STANDARD")`.

If the listener is annotated with `@ApplicationModuleListener`, its work may start **after commit** and execute **asynchronously** in a separate transaction. Assertions run immediately after publishing the event might execute before the listener runs. `Scenario.andWaitForEventOfType(...)` lets the test **wait within bounds** until an event of the right type and matching business data is observed.

```mermaid
sequenceDiagram
    participant T as JUnit / @ApplicationModuleTest
    participant S as Scenario
    participant P as ApplicationEventPublisher
    participant L as Shipping @ApplicationModuleListener
    participant C as Event capture

    T->>S: publish(new OrderPaid(orderId))
    T->>S: andWaitForEventOfType(ShipmentRequested.class)
    T->>S: matching(event -> matching orderId)
    T->>S: toArriveAndVerify(...)
    Note over S: Terminal operation executes the scenario
    S->>P: publish OrderPaid inside a transaction
    P-->>L: Deliver event after commit
    L->>P: publish ShipmentRequested
    P-->>C: Capture ShipmentRequested
    S->>C: Wait for event matching type and filter
    C-->>S: Matching event found
    S-->>T: Run assertions on payload
```

**Important limitation:** The DSL monitors **Spring application events inside the test context**. Observing an event does not automatically prove that Kafka/RabbitMQ received a message, that a consumer in another module finished processing, or that data in an external system committed. Those contracts require separate tests and completion signals.

## 2. Syntax and Meaning of Each Step in the Chain

A Scenario waiting for an event typically looks like this:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentRequested.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArriveAndVerify(event ->
                assertThat(event.serviceLevel()).isEqualTo("STANDARD"));
```

| Chain Step | Role | Notes |
| --- | --- | --- |
| `scenario.publish(...)` | **Stimulus:** publishes an input event and triggers business logic. | `scenario.stimulate(() -> service.action())` also works if the test must start from a service API. |
| `andWaitForEventOfType(ShipmentRequested.class)` | Declares the **output event type** to wait for. | Specifying the class alone is not enough to distinguish two different orders. |
| `matching(...)` | Filters events by business conditions. | Use correlation IDs such as `orderId`, `paymentId`, `aggregateId`, etc. |
| `toArriveAndVerify(...)` | **Executes** the scenario, waits for the event, and then verifies the payload. | If no matching event arrives before timeout, the test fails. |

`andWaitForEventOfType(...)` **returns `Scenario.When<T>.EventResult<E>`** so you can continue filtering and terminate the scenario. It is an expectation configuration step, **not a terminal operation**.

Common terminal operations:

- `toArrive()`: only confirms that a matching event appeared.
- `toArriveAndVerify(Consumer<E>)`: confirms the event arrived and then runs assertions on it.
- `toArriveAndVerify(BiConsumer<E,T>)`: cross-checks the event against the **stimulus return value** when using `stimulate(Supplier<T>)`.
- `toArriveAndAssert(...)`: works with AssertJ-style event assertions if the Spring Modulith version in use provides this overload.

To genuinely catch payload bugs, tests should prefer **`toArriveAndVerify(...)`** or `toArriveAndAssert(...)` rather than merely asserting that an event "exists".

## 3. Project Configuration for Module Testing

Add the Spring Modulith test starter (for example, in Maven):

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

Create a JUnit Jupiter class in the package of the module under test and annotate it with `@ApplicationModuleTest`. `Scenario` is supported as a test method parameter:

```java
package com.acme.shipping;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class ShippingScenarioTests {

    @Test
    void observesShipmentEvent(Scenario scenario) {
        // Full scenario is in section 4.
    }
}
```

`@ApplicationModuleTest` defaults to running the current module in `STANDALONE` mode. When testing **the shipping module's reaction** to an event from order, you can publish the publicly exposed event directly without booting beans from the order module. Conversely, if you want to verify that the order service produces the right event, write the test in the order module or choose an appropriate bootstrap scope.

## 4. Complete Example: OrderPaid Leads to ShipmentRequested

Suppose the system is split into two application modules:

1. **order** publishes the business message `OrderPaid` via its public API.
2. **shipping** receives `OrderPaid` using `@ApplicationModuleListener` and then publishes `ShipmentRequested`.

Place `OrderPaid` in **the root package of module `com.acme.order`**, which Spring Modulith exposes publicly by default. If you want to place events in a subpackage like `com.acme.order.api`, the project must declare a public interface for that subpackage via `@NamedInterface` or the corresponding module configuration; never silently assume every subpackage is accessible.

**Input event** — `com/acme/order/OrderPaid.java`:

```java
package com.acme.order;

import java.util.UUID;

public record OrderPaid(UUID orderId) {}
```

**Output event** — `com/acme/shipping/ShipmentRequested.java`:

```java
package com.acme.shipping;

import java.util.UUID;

public record ShipmentRequested(UUID orderId, String serviceLevel) {}
```

**Shipping listener** — `com/acme/shipping/ShippingHandler.java`:

```java
package com.acme.shipping;

import com.acme.order.OrderPaid;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ShippingHandler {

    private final ApplicationEventPublisher publisher;

    ShippingHandler(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    @ApplicationModuleListener
    public void on(OrderPaid paid) {
        // Minimal production code: decide shipping tier.
        publisher.publishEvent(
                new ShipmentRequested(paid.orderId(), "STANDARD"));
    }
}
```

`@ApplicationModuleListener` is a shortcut for the asynchronous transactional listener pattern: receiving events after commit and processing in a dedicated transaction. In a real application, the listener might also persist a shipment, check stock, or call a carrier service. This example deliberately keeps components minimal to focus on **waiting for events**.

**Shipping module test** — `src/test/java/com/acme/shipping/ShippingScenarioTests.java`:

```java
package com.acme.shipping;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import com.acme.order.OrderPaid;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class ShippingScenarioTests {

    @Test
    void emitsShipmentRequestedForPaidOrder(Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        scenario.publish(new OrderPaid(orderId))
                .andWaitForEventOfType(ShipmentRequested.class)
                .matching(event -> event.orderId().equals(orderId))
                .toArriveAndVerify(event -> {
                    assertThat(event.orderId()).isEqualTo(orderId);
                    assertThat(event.serviceLevel()).isEqualTo("STANDARD");
                });
    }
}
```

### Why Is This Test Meaningful?

- `UUID.randomUUID()` creates a unique ID, reducing event collisions across tests.
- `publish(new OrderPaid(orderId))` delivers the input event into the context **inside a transaction** suitable for transactional listeners.
- `andWaitForEventOfType(ShipmentRequested.class)` waits for the exact output event type published by shipping.
- `matching(...)` accepts only the shipment for **the exact order under test**.
- `toArriveAndVerify(...)` waits for the event and inspects the payload. If the handler publishes the wrong service level, the test still fails even though the event arrived.

**Verified:** the shipping module reacts properly to `OrderPaid` and emits the corresponding `ShipmentRequested` event. **Not yet verified:** whether the order module processed payment properly, whether the shipping database committed a record, or whether an external carrier accepted the request.

## 5. Filtering Events: Type, Correlation ID, and Payload

### Filtering by Type Alone Can Catch the Wrong Event

```java
// Too weak if multiple transactions publish ShipmentRequested simultaneously.
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentRequested.class)
        .toArrive();
```

If another order also emits `ShipmentRequested` around the same time, the test can falsely pass. Always use an ID matcher.

### `matching(Predicate<E>)`: Filtering Across Multiple Fields

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentRequested.class)
        .matching(event -> event.orderId().equals(orderId)
                && "STANDARD".equals(event.serviceLevel()))
        .toArrive();
```

This snippet waits until both `orderId` and `serviceLevel` match. When clearer failure messages are needed, you can filter by ID alone and then use AssertJ on the remaining fields to see the exact mismatched value:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentRequested.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArriveAndVerify(event ->
                assertThat(event.serviceLevel()).isEqualTo("STANDARD"));
```

If `serviceLevel` has a bug, the first approach typically waits until timeout; the second approach locates the event and **fails immediately at the assertion with a detailed diff**. Choose based on the contract: whether you want to "wait for an event with all properties matching" or "capture the right event and then verify its properties".

### `matchingMappedValue(Function<E,S>, S)`: Comparing a Single Value

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentRequested.class)
        .matchingMappedValue(ShipmentRequested::orderId, orderId)
        .toArriveAndVerify(event ->
                assertThat(event.serviceLevel()).isEqualTo("STANDARD"));
```

It extracts `orderId` from each `ShipmentRequested` and accepts only events whose extracted value equals the expected ID.

### `matchingMapped(Function<E,S>, Predicate<S>)`: Filtering After Extraction

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentRequested.class)
        .matchingMapped(
                ShipmentRequested::orderId,
                observedId -> observedId.equals(orderId))
        .toArrive();
```

For simple equality checks, `matchingMappedValue` is shorter and easier to read. For complex conditions on the extracted value, `matchingMapped` expresses intent clearly.

| Method | Question Answered |
| --- | --- |
| `andWaitForEventOfType(E.class)` | Is there an event of type `E`? |
| `matching(e -> ...)` | Does event `E` satisfy a multi-field condition? |
| `matchingMapped(E::property, predicate)` | Does a property extracted from `E` satisfy the predicate? |
| `matchingMappedValue(E::property, expected)` | Does that property equal the expected value? |

## 6. Timeout: How Long Is Long Enough?

For asynchronous listeners, latency depends on commit timing, thread scheduling, DB performance, and CI resources. Avoid testing with `Thread.sleep(1000)` because one second may be **unnecessarily long** on a fast machine yet still **too short** on a slow machine.

Spring Modulith offers two ways to customize wait durations per scenario.

**Dedicated form: `andWaitAtMost(Duration)`**

```java
import java.time.Duration;

scenario.publish(new OrderPaid(orderId))
        .andWaitAtMost(Duration.ofSeconds(5))
        .forEventOfType(ShipmentRequested.class)
        .matchingMappedValue(ShipmentRequested::orderId, orderId)
        .toArriveAndVerify(event ->
                assertThat(event.serviceLevel()).isEqualTo("STANDARD"));
```

Here `forEventOfType(...)` is the alternative to `andWaitForEventOfType(...)` so the fluent chain reads naturally after configuring the timeout. Both return `EventResult<E>`.

**Flexible form: `customize(...)`**

```java
scenario.publish(new OrderPaid(orderId))
        .customize(wait -> wait.atMost(Duration.ofSeconds(5)))
        .andWaitForEventOfType(ShipmentRequested.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArrive();
```

`customize(...)` exposes the Awaitility configuration hook for extra waiting options when needed. When you only need to set a time limit, `andWaitAtMost(...)` is usually sufficient.

**Guidelines for choosing timeouts:**

1. Estimate business and test-infrastructure latency, including post-commit listener execution time.
2. Pick a bound with headroom for CI while still catching regressions within a reasonable timeframe.
3. Monitor timeout rates and root causes; never blindly increase timeouts to mask functional bugs.
4. Share a consistent timeout convention across a test class or via `ScenarioCustomizer` if a group of tests shares similar timing needs.

**On timeout:** if no event matching both the type *and* the matcher arrives, the test fails. Timeouts may happen because the listener did not run, the listener threw an error, the event had the wrong ID or type, the context lacked a bean, the DB was not ready, or the wait duration was inappropriate.

## 7. Starting from a Service Call and Comparing with the Event

`publish(...)` verifies how the **receiving module** handles an event. Sometimes you need to verify that the **publishing module's API** produces the right corresponding event. In that case, use `stimulate(...)` and wait for the event the same way.

Suppose `shippingService.request(orderId)` is a bean in the shipping module: it returns a `UUID` and publishes `ShipmentRequested`. The snippet below is an illustrative variant; the bean/service must be implemented by the project and injected into the test class.

```java
scenario.stimulate(() -> {
            return shippingService.request(orderId);
        })
        .andWaitForEventOfType(ShipmentRequested.class)
        .matchingMappedValue(ShipmentRequested::orderId, orderId)
        .toArriveAndVerify((event, returnedOrderId) -> {
            assertThat(returnedOrderId).isEqualTo(orderId);
            assertThat(event.orderId()).isEqualTo(returnedOrderId);
        });
```

When using `stimulate(Supplier<T>)`:

- `T` is **the stimulus result type**, here `UUID`.
- `E` is **the awaited event type**, here `ShipmentRequested`.
- `toArriveAndVerify((event, result) -> ...)` receives **the event first**, and **the stimulus result second**.

This catches bugs such as a service returning ID A while emitting an event for ID B.

If the service method returns `void`, use `stimulate(Runnable)` and assert only on the event:

```java
scenario.stimulate(() -> {
            shippingService.requestWithoutResult(orderId);
        })
        .andWaitForEventOfType(ShipmentRequested.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArriveAndVerify(event ->
                assertThat(event.serviceLevel()).isEqualTo("STANDARD"));
```

**Do not call the service before Scenario** and then construct a separate fake event via `publish` to "test the service"; doing so only proves the system reacts to the event published by the test itself.

## 8. Testing That an Event Must Not Arrive

A business rule might require: "An order with failed payment **must not** request shipping."

In Spring Modulith **2.2 and later**, `EventResult` provides `notToArrive()` and `notToArriveAndVerify(...)` to verify the absence of an event within a **bounded wait window**:

```java
scenario.publish(new PaymentFailed(orderId))
        .andWaitAtMost(Duration.ofSeconds(2))
        .forEventOfType(ShipmentRequested.class)
        .matching(event -> event.orderId().equals(orderId))
        .notToArrive();
```

In this example, `PaymentFailed` is an illustrative system-defined event type. The test **fails immediately** if `ShipmentRequested` with the matching `orderId` is published, and only succeeds after the wait duration elapses with no matching event.

**Version note:** `notToArrive()` and `notToArriveAndVerify(...)` are documented starting from Spring Modulith 2.2 in the current Javadoc. If your project uses an older version, check your actual API before applying this snippet.

**Limitation of negative tests:** you cannot conclude "this event will never appear". You only know it **did not appear within the 2-second observation window**. For behaviors that may run with high delay or retries, combine durable business state, rejection events, or appropriate idempotency constraints.

## 9. Distinguishing Published Events from Committed State

For example, a listener publishes `ShipmentRequested` and another process later writes `Shipment` to the DB. An event-waiting test might succeed **before** the final data appears. To prove a record has reached `READY` status, use `andWaitForStateChange(...)` in a separate test or choose a post-commit completion signal:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(
                () -> shipmentQuery.findByOrderId(orderId),
                found -> found.isPresent()
                        && found.orElseThrow().status().equals("READY"))
        .andVerify(found ->
                assertThat(found.orElseThrow().status()).isEqualTo("READY"));
```

In this example, `shipmentQuery` is an illustrative query bean of the module returning `Optional<ShipmentView>`; the test must inject the bean and prepare an appropriate database. `andWaitForStateChange(...)` polls until the predicate holds true; it does not require an event to be published.

| Test Expectation | Recommended Mechanism |
| --- | --- |
| After `OrderPaid`, `ShipmentRequested` arrives with the right ID. | `andWaitForEventOfType(...)` + matcher. |
| After `OrderPaid`, the shipment record reaches `READY`. | `andWaitForStateChange(...)` + DB-reading predicate. |
| No event is published within a time window. | `notToArrive()` if supported by your version. |
| No imports from internal packages of other modules. | `ApplicationModules.verify()`. |
| External broker receives message and consumer completes. | Broker/consumer integration tests or outcomes observed at the external system boundary. |

Specifically, Spring application events and external message brokers are **two different communication layers**. Testing Spring events does not verify broker message delivery unless the corresponding integration component is active.

## 10. Transactions, Cleanup, and Preventing Flaky Tests

### Stimulus Transactions

`Scenario.publish(...)` and `Scenario.stimulate(...)` execute the stimulus in a new transaction to support `@TransactionalEventListener` and `@ApplicationModuleListener`. Therefore, if the stimulus updates the DB, committed data **does not automatically roll back** with an outer JUnit test transaction.

The `ShippingHandler` example does not write to the DB, so the test in section 4 does not strictly require cleanup. However, if the listener also creates a `ShipmentEntity`, register cleanup for that specific ID:

```java
scenario.publish(new OrderPaid(orderId))
        .andCleanup(() ->
                shipmentTestDataCleaner.deleteShipmentByOrderId(orderId))
        .andWaitForEventOfType(ShipmentRequested.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArrive();
```

`shipmentTestDataCleaner` is a project-provided helper that must delete data within a valid transaction. `andCleanup(...)` is registered to run after the scenario even if the wait condition or assertions fail. If the listener continues writing data *after* `ShipmentRequested` is observed, cleanup might happen too early; wait for a stronger completion signal or isolate data/tests.

### Common Causes of Flaky Tests

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Intermittent timeout even though listener runs. | Busy listener, timeout too short, constrained CI resources. | Measure real latency, set purposeful timeouts. |
| Event appears but test still times out. | `matching(...)` filters the wrong `orderId` or received values differ from expectations. | Log correlation IDs and payloads per test. |
| Test passes even with listener disabled. | Accidentally matched an event of the same type from another flow. | Use unique IDs and appropriate matchers. |
| Test passes alone, fails in the full suite. | Shared DB fixtures, fixed IDs, parallel contexts. | Isolate data and clean up after every scenario. |
| Listener is never invoked. | Missing bean in `@ApplicationModuleTest`, wrong annotation, event published without a transaction. | Check bootstrap mode, listener registration, and transactions. |
| Event is seen but DB state is wrong. | Event published before side effects committed. | Wait for DB state or a stronger completion signal. |
| Cleanup fails due to foreign keys. | Deleting parent records before child records. | Clean up in dependency order or use an isolated test database. |

**Handling duplicate events:** especially with retries, **multiple** identical events may appear. `toArrive()` only proves **at least one** matching event was observed; it does not automatically verify "exactly once". If the requirement is "no duplicate processing", add assertions on state/idempotency or an event-counting mechanism matching the contract.

## 11. Connecting to Architectural Verification and the CI Quality Gate

A Spring Modulith test suite should contain both **structural checks** and **event/state checks**.

**Structural check:**

```java
@Test
void verifiesModuleBoundaries() {
    ApplicationModules.of(Application.class).verify();
}
```

Here `Application.class` is the project's actual Spring Boot application class; import `ApplicationModules` and the corresponding `Application` class. `verify()` checks boundaries and dependencies between modules and does not require `Scenario`.

**Behavioral check:** the `ShippingScenarioTests` class in section 4 uses `@ApplicationModuleTest`, `publish`, `andWaitForEventOfType`, a matcher, assertions, and timeouts when needed. It protects the "receive `OrderPaid`, publish `ShipmentRequested`" contract from regressions.

The CI quality gate can run tests via `./mvnw test` or `./gradlew test` according to your build tool. The pipeline should mark the build failed if module dependency tests or integration tests fail. When DBs, brokers, or external system simulations are required, the test environment must generate independent data, run proper migrations, and clean up so tests do not depend on local machines. Avoid raising timeouts indefinitely just to make CI "green", as that hides unemitted event bugs.

### Checklist for Designing an Event-Waiting Test

- [ ] Test resides in the right module package and uses the appropriate `@ApplicationModuleTest`.
- [ ] **Given** creates complete input data and commits it if listeners in another transaction need to read it.
- [ ] **When** triggers the right business behavior via `publish(...)` or `stimulate(...)`.
- [ ] `andWaitForEventOfType(...)` specifies the exact **output event type**.
- [ ] Matcher uses the correlation ID of the **current test transaction**.
- [ ] Terminal operation is `toArrive()` or `toArriveAndVerify(...)`; includes payload assertions where needed.
- [ ] Timeout is chosen based on real latency, without using `Thread.sleep(...)`.
- [ ] Cleanup covers committed data as well as records produced by listeners if any.
- [ ] Contracts requiring DB or broker state are verified with appropriate mechanisms.
- [ ] An independent `ApplicationModules.verify()` test exists for module boundaries.

## 12. Practice Exercises

Using `OrderPaid`, `ShipmentRequested`, and `ShippingHandler` from section 4:

1. Create two distinct `orderId` values and send `OrderPaid` for each in sequence. Write a matcher so the scenario accepts only the `ShipmentRequested` corresponding to the ID under test.
2. Change `serviceLevel` in the handler from `STANDARD` to `EXPRESS`. Compare two tests: (a) calling only `toArrive()`, and (b) calling `toArriveAndVerify(...)` asserting `STANDARD`. Which test catches the change?
3. Remove `publisher.publishEvent(...)` in the handler. Explain why the scenario fails to receive the event, how the test terminates, and what role the timeout plays.
4. Use `andWaitAtMost(Duration.ofSeconds(5)).forEventOfType(...)` instead of `andWaitForEventOfType(...)`. Explain how the two API names differ.
5. If shipping writes a row to the `shipment` table after publishing the event, add an `andWaitForStateChange(...)` test proving the record committed. Explain why observing the event alone is insufficient.
6. With Spring Modulith 2.2+, write a test verifying that `PaymentFailed(orderId)` does not publish `ShipmentRequested` within a 2-second wait window.
7. Suppose the shipping module directly imports `com.acme.order.internal.OrderRepositoryImpl`. Which test is best suited to catch this architectural boundary violation?

**Guiding answers:** (1) use `matchingMappedValue(ShipmentRequested::orderId, orderId)`; (2) only (b) reliably catches the property change; (3) timeout due to missing expected outcome; (4) `forEventOfType` is the fluent variant read naturally after timeout configuration; (5) wait on a state predicate; (6) use `notToArrive()` subject to version support; (7) use `ApplicationModules.verify()`, since event tests do not detect invalid internal dependencies on their own.

## References

- [Spring Modulith – Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): Scenario model, stimulus, expected events, matchers, timeouts, and cleanup.
- [Spring Modulith – Scenario.When API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.html): `andWaitForEventOfType`, `forEventOfType`, `andWaitAtMost`, and `customize`.
- [Spring Modulith – Scenario.When.EventResult API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.EventResult.html): overloads of `matching`, `matchingMapped`, `matchingMappedValue`, and terminal operations.
- [Spring Modulith – Scenario API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html): `publish` and `stimulate`.
- [Spring Modulith – Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener`, transactions, and event-driven module integration.
- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): verifying module dependencies with `ApplicationModules.verify()`.
