# How Does Scenario Represent a Module Testing Flow?

## 1. The Role of Scenario in Spring Modulith Testing

In the **SPRING_MODULITH_VERIFICATION_TESTING** module, the goal is to verify both the **architectural boundaries** and the **integration behavior** of a Spring Modulith application: using `ApplicationModules` and dependency rules to detect structural violations, using `@ApplicationModuleTest` to bootstrap a module in a controlled manner, and then checking events, database state, and cross-module interactions before bringing those checks into the CI quality gate.

In the **Scenario** chapter, the central question is: *how does an actor trigger a module, how does the module process asynchronously, and how does the test know when the result has appeared?*

**`org.springframework.modulith.test.Scenario`** is a DSL (testing domain-specific language) to express that flow in order:

> **Stimulus → wait for an observable outcome → match the right outcome → assert → clean up test data.**

`Scenario` fits integration tests best, especially when modules communicate via **Spring application events**, `@TransactionalEventListener`, or `@ApplicationModuleListener`. It bundles publishing an event or executing a call within a transaction, waiting via polling, and verifying the outcome into a chain of calls that reads like a business scenario.

`Scenario` **does not check dependency rules between modules on its own**. Checking whether module A imports into an internal package of module B, has cyclic dependencies, or violates `allowedDependencies` is the job of `ApplicationModules.verify()`. The two layers of verification complement each other: **valid structure** and **correct runtime behavior**.

## 2. What Phases Does a Scenario Have?

| Phase | Meaning | Commonly Used API |
| --- | --- | --- |
| **1. Given** | Prepare initial state, fixtures, external system mocks, and DB data. This phase is usually written with JUnit setup or repositories. | `@BeforeEach`, repository, `@MockitoBean` |
| **2. When / stimulus** | Feed a signal into the system: publish an event or invoke a module bean. | `scenario.publish(event)`, `scenario.stimulate(() -> service.action())` |
| **3. Wait / observe** | Specify the completion signal to wait for, since listeners may run after commit and asynchronously. | `andWaitForEventOfType(...)`, `andWaitForStateChange(...)` |
| **4. Match / assert** | Filter the event belonging to the right transaction and verify business data. | `matching(...)`, `matchingMappedValue(...)`, `toArriveAndVerify(...)`, `andVerify(...)` |
| **5. Cleanup** | Remove data produced by a committed stimulus, even when assertions fail. | `andCleanup(...)` or an independent data cleanup mechanism |

`Given` is how the test is structured, not a method named `given(...)` in the `Scenario` DSL.

```mermaid
flowchart LR
    A["JUnit / @ApplicationModuleTest"] --> B["Given: seed & configuration"]
    B --> C["When: publish / stimulate"]
    C --> D["Transaction completes"]
    D --> E["Module listener processes"]
    E --> F{"Expected outcome?"}
    F -->|Event| G["Filter event by type and ID"]
    F -->|State| H["Read state via bean/repository"]
    G --> I["Wait + Assert"]
    H --> I
    I --> J["Cleanup"]
```

There are **two key ways to observe output**:

1. **Event-driven:** "After the `OrderPaid` event, the shipping module must publish `ShipmentRequested` for the same `orderId`". In that case, the test waits for an **event**.
2. **State-driven:** "After the `OrderPaid` event, a shipment record must reach the `REQUESTED` status". In that case, the test waits for **state queried** from the module or DB.

Both use a stimulus; the choice depends on **the output contract that the test needs to guarantee**.

## 3. Setting Up the Test Environment

Add the Spring Modulith test dependency (for example, in Maven):

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

Place the JUnit 5 class in the package of the module under test, such as `com.acme.shipping`, and use `@ApplicationModuleTest`. Spring Modulith can inject `Scenario` directly into the test method parameter:

```java
package com.acme.shipping;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest // Defaults to BootstrapMode.STANDALONE
class ShippingScenarioTests {

    @Test
    void someBusinessFlow(Scenario scenario) {
        // Describe a trigger -> wait -> verify flow here
    }
}
```

The bootstrap modes:

| Mode | Bootstrapped Modules | Use When |
| --- | --- | --- |
| `STANDALONE` (default) | Only the module under test. | You want to isolate the module and mock external beans. |
| `DIRECT_DEPENDENCIES` | The current module and its direct dependencies. | You want to verify direct integration without starting the entire dependency tree. |
| `ALL_DEPENDENCIES` | The current module and its entire dependency tree. | You genuinely need a flow spanning multiple dependencies. |

If running in `STANDALONE` and a module bean needs to call a bean in another module directly, consider mocking it via `@MockitoBean` or choosing an appropriate bootstrap mode. An **event DTO belonging to the public API** of another module can be on the classpath without requiring the beans of the publishing module to be initialized.

## 4. End-to-End Example: Payment Succeeded → Shipment Requested

Suppose the application has two modules:

- **`order`** publishes the public event `OrderPaid(orderId)`.
- **`shipping`** listens for `OrderPaid`, then publishes `ShipmentRequested(orderId, carrier)`.

This is a minimal example of event-based coordination; actual carrier booking logic and warehouse operations are simplified to focus on the `Scenario` DSL.

**Event contract published by the `order` module** — `com/acme/order/api/OrderPaid.java`:

```java
package com.acme.order.api;

import java.util.UUID;

public record OrderPaid(UUID orderId) {}
```

**Output event from `shipping`** — `com/acme/shipping/ShipmentRequested.java`:

```java
package com.acme.shipping;

import java.util.UUID;

public record ShipmentRequested(UUID orderId, String carrier) {}
```

**Listener of the `shipping` module** — `com/acme/shipping/ShippingEventHandler.java`:

```java
package com.acme.shipping;

import com.acme.order.api.OrderPaid;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ShippingEventHandler {

    private final ApplicationEventPublisher events;

    ShippingEventHandler(ApplicationEventPublisher events) {
        this.events = events;
    }

    @ApplicationModuleListener
    public void on(OrderPaid event) {
        // Simplified example: a real system would run business checks before this step.
        events.publishEvent(new ShipmentRequested(event.orderId(), "STANDARD"));
    }
}
```

`@ApplicationModuleListener` is a shorthand for a transactional listener that processes asynchronously and runs in its own transaction. Therefore, you **should not** call `events.publishEvent(...)` and immediately assert on the result in the test thread as if the listener always ran synchronously.

**Integration scenario** — `src/test/java/com/acme/shipping/ShippingScenarioTests.java`:

```java
package com.acme.shipping;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.UUID;

import com.acme.order.api.OrderPaid;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class ShippingScenarioTests {

    @Test
    void requestsShipmentAfterOrderIsPaid(Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        scenario.publish(new OrderPaid(orderId))
                .andWaitAtMost(Duration.ofSeconds(3))
                .forEventOfType(ShipmentRequested.class)
                .matchingMappedValue(ShipmentRequested::orderId, orderId)
                .toArriveAndVerify(event ->
                        assertThat(event.carrier()).isEqualTo("STANDARD"));
    }
}
```

Reading from left to right:

1. `publish(new OrderPaid(orderId))`: triggers the flow just as if the `order` module had just announced a successful payment.
2. `andWaitAtMost(3s)`: sets the timeout limit for waiting on the outcome; if expectations are not met within that time, the test fails.
3. `forEventOfType(ShipmentRequested.class)`: observes only the requested event type.
4. `matchingMappedValue(ShipmentRequested::orderId, orderId)`: captures only the event carrying the **same correlation ID**; prevents false positives from another test or transaction.
5. `toArriveAndVerify(...)`: executes the scenario, waits for the matching event, and asserts the `carrier` content.

Equivalent syntax when you do not need to configure the timeout inline at that step:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentRequested.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArrive();
```

`toArrive()` only requires the matching event to appear; `toArriveAndVerify(...)` also lets you inspect the properties of the received event. If the stimulus is a call that returns data, an overload of `toArriveAndVerify` can inspect both the **event** and the **stimulus return value**.

## 5. Variant: Calling a Bean Instead of Publishing an Event Directly

When the goal is to test a module's public entry point (API/service), choose `stimulate`:

```java
@Test
void publishesEventWhenServiceAcceptsOrder(Scenario scenario) {
    UUID orderId = UUID.randomUUID();

    scenario.stimulate(() -> orderService.accept(orderId))
            .andWaitForEventOfType(OrderAccepted.class)
            .matching(event -> event.orderId().equals(orderId))
            .toArriveAndVerify(event ->
                    assertThat(event.orderId()).isEqualTo(orderId));
}
```

In this example, assume `orderService` is an injected bean, `accept` is a business API, and `OrderAccepted` is the event that API publishes. `stimulate(Runnable)` suits calls where you do not need to keep a result; `stimulate(Supplier<T>)` suits cases where you want to capture and inspect the return value.

Note the difference in scope: `publish(...)` may **bypass the source module's processing step**. If you want to verify both that "the service successfully processes the order and then publishes the event", start from the appropriate service call or write a higher-level test; a test that only publishes the event proves only **the receiving module's reaction**.

## 6. Variant: Waiting for Database State

Sometimes the most important contract is not the event emitted, but a durable state that has been persisted. Suppose the `shipping` module has a query bean `shipmentQuery.findByOrderId(UUID)` returning `Optional<ShipmentView>`, and the listener saves a record after handling `OrderPaid`.

```java
@Test
void persistsShipmentRequest(Scenario scenario) {
    UUID orderId = UUID.randomUUID();

    scenario.publish(new OrderPaid(orderId))
            .andWaitForStateChange(() -> shipmentQuery.findByOrderId(orderId))
            .andVerify(result -> {
                assertThat(result).isPresent();
                assertThat(result.orElseThrow().status()).isEqualTo("REQUESTED");
            });
}
```

`andWaitForStateChange(...)` repeatedly invokes the supplier via polling rather than a fixed-duration `Thread.sleep(...)`. By default, a **non-`null`** value is treated as the completion signal; for `Optional` it must be present, and for `boolean` it must be `true`. You can provide a custom predicate when you want to wait for a stricter condition:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(
                () -> shipmentQuery.findByOrderId(orderId),
                found -> found.isPresent()
                        && found.orElseThrow().status().equals("REQUESTED"))
        .andVerify(found -> assertThat(found).isPresent());
```

When using a real DB, you must prepare initial data, configure a suitable datasource (such as a test database/Testcontainers), ensure the listener's transaction has committed before treating the state as complete, and clean up data after the test. **Observing an event does not necessarily mean all post-processing writes have committed**; if the contract is DB state, use the state-waiting branch.

## 7. Variant: Proving an Event Does *Not* Arrive

A common rule: a rejected payment **must not** request shipment creation. In that case, wait for a bounded duration and fail immediately if the forbidden event appears:

```java
scenario.publish(new PaymentRejected(orderId))
        .andWaitAtMost(Duration.ofSeconds(1))
        .forEventOfType(ShipmentRequested.class)
        .matching(event -> event.orderId().equals(orderId))
        .notToArrive();
```

`PaymentRejected` is an illustrative event; this test assumes the system can receive it. `notToArrive()` succeeds after the **waiting window expires** without seeing a matching event; it does not prove that the event will never appear later. Choose the timeout based on SLA and processing characteristics, avoiding timeouts that are too short and misleading.

## 8. Transactions and Data Cleanup: The Most Common Misconception

Signals from `Scenario.publish(...)` or `Scenario.stimulate(...)` execute inside a **new transaction** so that `@TransactionalEventListener` instances receive the event at the right time. Because of this, DB changes made by the stimulus **do not automatically roll back** just because the JUnit test method ends or the test has an outer transaction. Asynchronous listeners may also open their own separate transactions.

If the stimulus creates data, register cleanup for that exact scenario instance. For example, suppose `orderService.submit(...)` returns a `UUID`, and `testDataCleaner.removeOrderAndShipments(...)` deletes the related test data:

```java
scenario.stimulate(() -> orderService.submit("SKU-42", 2))
        .andCleanup(orderId ->
                testDataCleaner.removeOrderAndShipments(orderId))
        .andWaitForEventOfType(ShipmentRequested.class)
        .toArriveAndVerify((event, orderId) ->
                assertThat(event.orderId()).isEqualTo(orderId));
```

`andCleanup(...)` is registered to run after the scenario **both on success and on failure**. Inside cleanup, use an appropriate transaction and delete data in foreign-key dependency order. If a handler continues background work after the target event appears, choose a strong enough completion signal before cleanup so you do not introduce a race condition. Avoid relying on test execution order or sharing a fixed `orderId`.

Things to distinguish:

| Mechanism | What Does It Guarantee? | What Does It Not Guarantee? |
| --- | --- | --- |
| `ApplicationModules.verify()` | The architecture has no cyclic dependencies, no unauthorized access to internal packages, and respects declared dependency restrictions. | That an event arrives on time or a repository saves the right data. |
| `@ApplicationModuleTest` | Creates a Spring context for the selected module/group of modules. | Automatically verifying the business logic of every flow. |
| `Scenario` + event | Sees an event of the right type and matching correlation ID within the wait window. | That all side effects or external systems finished unless asserted separately. |
| `Scenario` + state | Observes a final state satisfying the predicate. | The full ordering of all events or that architectural boundaries were not violated. |

## 9. Adding Scenario to the CI Quality Gate

A module test suite can have two independent tests:

```java
// Architectural boundary test (placed in the appropriate test source)
@Test
void moduleDependenciesAreValid() {
    ApplicationModules.of(Application.class).verify();
}

// Integration behavior test (placed in the shipping module package)
@ApplicationModuleTest
class ShippingScenarioTests {
    @Test
    void requestsShipmentAfterOrderIsPaid(Scenario scenario) {
        // Scenario from section 4
    }
}
```

Here `Application.class` is the project's actual Spring Boot application class; replace this name with the one in your application source code. Run the tests with your project's appropriate command, such as `./mvnw test` or `./gradlew test`, and require CI to **fail** if any architectural or integration test fails. If using a DB, configure the datasource and migrations to match the CI test environment; do not depend on a personal local DB.

To keep tests stable, pay attention to:

- **Event correlation:** always filter by `orderId` or a unique business key; checking only the event type can accidentally catch events from another flow.
- **Wait durations:** use `andWaitAtMost(...)` or deliberate wait settings; do not sleep for fixed durations with `Thread.sleep`.
- **Contract reliability:** verify both the payload and required business state, instead of only checking that "an event exists".
- **Isolation:** create dedicated fixtures, clean up committed data, mock external integrations, or use a controlled test environment.
- **Module scope:** run `STANDALONE` when testing the current module's reaction; widen the scope with clear justification when real dependencies are needed.
- **Layered verification:** keep both structural `verify()` tests and behavioral `Scenario` tests; each catches a different class of defects.

### Practice Exercise

With the **`OrderPaid` → `ShipmentRequested`** flow, try modifying the listener to (a) publish the event with a wrong `orderId`, (b) publish no event, and (c) publish the right event without saving state to the repository. Answer for yourself:

1. Which bugs does the event test in section 4 catch, and thanks to which assertion/matcher?
2. Which additional bug does the state test in section 6 catch?
3. If the `shipping` module imports a class from the `order.internal` package, which test is best suited to catch it?
4. If tests pass individually but occasionally fail when running the full suite, how should you check correlation IDs, timeouts, transactions, and cleanup?

**Guiding answers:** (a) and (b) are caught by the event test; (c) is only caught by the state test if the event itself remains valid; accessing `order.internal` is the responsibility of `ApplicationModules.verify()`; flaky failures usually relate to accidentally matched events, overly short timeouts, or data/transactions shared across tests.

## References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `Scenario`, stimulus, event/state waiting, and cleanup.
- [Spring Modulith — Scenario API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html): `publish` and `stimulate` overloads.
- [Spring Modulith — Scenario.When API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.html): timeouts, matchers, and the outcome-waiting workflow.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): verifying module dependencies with `ApplicationModules.verify()`.
