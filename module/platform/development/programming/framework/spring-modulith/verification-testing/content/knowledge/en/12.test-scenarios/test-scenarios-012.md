# Reading Scenario Results to Write Assertions

## 1. What Is the Result of a Scenario?

In the **SPRING_MODULITH_VERIFICATION_TESTING** module, we build skills for verifying Spring Modulith **architectural boundaries** using `ApplicationModules` and module dependency rules, while verifying **behavior** through `@ApplicationModuleTest`, events, databases, integrations, and the CI quality gate.

In the **Scenario** chapter, the topic **"Reading scenario results to write assertions"** requires knowing accurately **which value is passed into the final callback** of a test:

- **Event result (`E`):** an observed Spring application event, such as `ShipmentPrepared`.
- **State result (`S`):** the state value read when the wait condition succeeds, such as `Optional<ShipmentView>`.
- **Stimulus result (`T`):** the business method return value from `Scenario.stimulate(Supplier<T>)`, such as `UUID requestId`.

`Scenario` is not merely a waiting utility. It connects **triggering business logic → observing outcomes → asserting on the right data**. Misunderstanding value types, parameter order, or when results are read causes tests to fail compilation, falsely pass, or time out even when production code works properly.

Simple example:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentPrepared.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArriveAndVerify(event -> {
            assertThat(event.orderId()).isEqualTo(orderId);
            assertThat(event.serviceLevel()).isEqualTo("STANDARD");
        });
```

In the final callback, `event` is **the observed `ShipmentPrepared` object**, not the `OrderPaid` event published by the test, not `Scenario`, and not a wrapper needing casting.

> **Important point:** terminal operations like `toArrive()`, `toArriveAndVerify(...)`, and `andVerify(...)` return `void`. To inspect values, write assertions **inside the callback** provided by the API; never try assigning the entire DSL chain to a variable.

## 2. Map of the Three Data Streams: `T`, `E`, and `S`

```mermaid
flowchart TD
    A["Given: fixtures & business ID"] --> B{"When: stimulus"}
    B -->|"publish(event) / stimulate(Runnable)"| C["T = Void"]
    B -->|"stimulate(Supplier<T>)"| D["T = service return value"]
    C --> E{"Choose observation target"}
    D --> E
    E -->|"Spring event"| F["EventResult<E>: filter type + matcher"]
    E -->|"Read model / DB"| G["StateChangeResult<S>: supplier + predicate"]
    F --> H["toArriveAndVerify(event: E)"]
    F --> I["toArriveAndVerify(event: E, result: T)"]
    G --> J["andVerify(state: S)"]
    G --> K["andVerify(state: S, result: T)"]
```

| Value | Where Does It Come From? | Java Type | Where Does the Callback Read It? |
| --- | --- | --- | --- |
| `T` — stimulus result | `stimulate(Supplier<T>)` or value-returning overload | `UUID`, `OrderReceipt`, `String`... | **Second** argument of `toArriveAndVerify((event, result) -> ...)` or `andVerify((state, result) -> ...)`. |
| `E` — event result | Spring event observed matching `andWaitForEventOfType(Class<E>)` and matcher | `ShipmentPrepared` | **First** argument of `toArriveAndVerify(...)`. |
| `S` — state result | `Supplier<S>` polled until it satisfies the acceptance predicate | `Optional<ShipmentView>`, `Boolean`, DTO, enum... | **First** argument of `andVerify(...)`. |

**When `publish(Object)` or `stimulate(Runnable)` is used**, `T` is `Void`: there is no business return value from the stimulus to compare against. Typically, choose the **single-argument** callback.

**When `stimulate(Supplier<T>)` is used**, you can choose the **two-argument** callback to compare the service return value against the observed event/state.

## 3. Terminal Operations to Remember

These are abbreviated signatures from Spring Modulith's `Scenario.When<T>.EventResult<E>` and `StateChangeResult<S>`. They clarify callback types, not methods to redeclare in test classes.

| Terminal Operation | What Does the Callback Receive? | When to Use? |
| --- | --- | --- |
| `EventResult<E>.toArrive()` | No callback | Only need to verify at least one matching event arrived within the deadline. |
| `EventResult<E>.toArriveAndVerify(Consumer<E>)` | `event: E` | Need to assert the payload of the captured event. |
| `EventResult<E>.toArriveAndVerify(BiConsumer<E,T>)` | `event: E`, `stimulusResult: T` | Need to compare the event with the value returned by the service. |
| `EventResult<E>.toArriveAndAssert(Consumer<PublishedEventAssert<? super E>>)` | An AssertJ assertion wrapper for the event | Want Spring Modulith's fluent event assertion API; verify your API version. |
| `StateChangeResult<S>.andVerify(Consumer<S>)` | `state: S` | Need to assert the state observed by the supplier. |
| `StateChangeResult<S>.andVerify(BiConsumer<S,T>)` | `state: S`, `stimulusResult: T` | Need to cross-check final state with the service result. |
| `StateChangeResult<S>.andVerifyEvents(Consumer<AssertablePublishedEvents>)` | A collection of recorded Spring events | After state is reached, need to inspect events published along the way. |

`toArriveAndAssert(...)` also has a two-argument overload taking the stimulus result, similar to `toArriveAndVerify(...)`. **Do not confuse `PublishedEventAssert` with the domain event**: that callback receives an assertion object, not `ShipmentPrepared` directly.

**Default rule of choice:** when learning `Scenario`, usually start with `toArriveAndVerify` (events) or `andVerify` (state) to inspect actual values directly; use `toArriveAndAssert` once comfortable with the fluent API.

## 4. The DSL Chain Is Not a Method Returning the Event

The following is **invalid by return type**:

```java
// WRONG: toArriveAndVerify returns void.
ShipmentPrepared prepared = scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentPrepared.class)
        .toArriveAndVerify(event -> assertThat(event).isNotNull());
```

Similarly:

```java
// WRONG: andVerify does not return Optional<ShipmentView>.
Optional<ShipmentView> result =
        scenario.publish(new OrderPaid(orderId))
                .andWaitForStateChange(
                        () -> shipments.findByOrderId(orderId))
                .andVerify(state -> assertThat(state).isPresent());
```

Correct form:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentPrepared.class)
        .matchingMappedValue(ShipmentPrepared::orderId, orderId)
        .toArriveAndVerify(prepared -> {
            assertThat(prepared.orderId()).isEqualTo(orderId);
            assertThat(prepared.serviceLevel()).isEqualTo("STANDARD");
        });
```

If you need to inspect the event across extra assertions, put those assertions inside the same callback. Never store the event into a `static AtomicReference` just to read it in another test; that breaks isolation and invites race conditions in parallel runs.

## 5. End-to-End Example: Order and Shipping

Suppose the Spring Boot application is divided into two application modules:

- `order` publishes `OrderPaid` in its module API.
- `shipping` receives `OrderPaid` and publishes `ShipmentPrepared` containing `orderId`, `shipmentId`, and `serviceLevel`.

The Java snippets below illustrate a learning example. Real projects require a Spring Boot application, Spring Modulith dependencies, a transaction manager, and appropriate beans.

### 5.1. Input Event

File `com/acme/order/OrderPaid.java`:

```java
package com.acme.order;

import java.util.UUID;

public record OrderPaid(UUID orderId) {}
```

`OrderPaid` in the root package of `order` is treated as public API under default module organization. If published in a subpackage, use `@NamedInterface` or an appropriate public module contract; never let shipping depend directly on `com.acme.order.internal.*`.

### 5.2. Output Event

File `com/acme/shipping/ShipmentPrepared.java`:

```java
package com.acme.shipping;

import java.util.UUID;

public record ShipmentPrepared(
        UUID orderId, UUID shipmentId, String serviceLevel) {}
```

### 5.3. Listener Receiving Event and Publishing Outcome

File `com/acme/shipping/ShippingHandler.java`:

```java
package com.acme.shipping;

import java.util.UUID;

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
        UUID shipmentId = UUID.randomUUID();

        events.publishEvent(new ShipmentPrepared(
                paid.orderId(), shipmentId, "STANDARD"));
    }
}
```

In this example, the listener only creates an outcome event and **does not write to a DB**; therefore, the event test has no DB side effects needing cleanup. `@ApplicationModuleListener` processes after commit, asynchronously, and in its own transaction.

### 5.4. Test Reading the Event Result and Asserting

File `src/test/java/com/acme/shipping/ShippingScenarioTests.java`:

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
class ShippingScenarioTests {

    @Test
    void receivesPreparedEventWithCorrectPayload(Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        scenario.publish(new OrderPaid(orderId))
                .andWaitAtMost(Duration.ofSeconds(5))
                .forEventOfType(ShipmentPrepared.class)
                .matchingMappedValue(ShipmentPrepared::orderId, orderId)
                .toArriveAndVerify(prepared -> {
                    assertThat(prepared.orderId()).isEqualTo(orderId);
                    assertThat(prepared.shipmentId()).isNotNull();
                    assertThat(prepared.serviceLevel()).isEqualTo("STANDARD");
                });
    }
}
```

Inside the callback:

- `prepared` has **static type `ShipmentPrepared`**, determined by `forEventOfType(ShipmentPrepared.class)`.
- `orderId` is held in a local test variable for comparison.
- `matchingMappedValue(...)` waits for the exact event belonging to the current order, avoiding events from other tests.
- `shipmentId()` is asserted to be non-null rather than **compared against a test-generated ID**, because the handler allocates that ID.
- `serviceLevel()` is checked against the business contract.

This test proves **the output event arrived with the right payload**. It does not prove a message reached Kafka/RabbitMQ or that a shipment was persisted to the DB.

## 6. Filtering Events vs. Asserting Payloads: Two Different Jobs

`matching(...)` is the **selection condition for the outcome**, whereas `toArriveAndVerify(...)` is **the assertion after the outcome has been selected**.

### Hard-to-Diagnose Style

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentPrepared.class)
        .matching(e -> e.orderId().equals(orderId)
                && "STANDARD".equals(e.serviceLevel()))
        .toArrive();
```

If the handler emits `ShipmentPrepared(orderId, shipmentId, "EXPRESS")`, the matcher fails to match so Scenario **times out**. The test does not directly tell you what actual service level arrived.

### Easy-to-Diagnose Style

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentPrepared.class)
        .matchingMappedValue(ShipmentPrepared::orderId, orderId)
        .toArriveAndVerify(e -> {
            assertThat(e.shipmentId()).isNotNull();
            assertThat(e.serviceLevel()).isEqualTo("STANDARD");
        });
```

If an event with the same `orderId` arrives with a wrong `serviceLevel`, the test fails on the **value assertion**, giving a much more helpful message. Separating matchers and assertions is especially valuable in CI when you only have logs and stack traces to investigate.

**Never drop the ID matcher**: waiting only on `ShipmentPrepared.class` allows another order's event to trigger a false pass during parallel runs.

## 7. `stimulate(Supplier<T>)`: Comparing the Event Against the Service Result

A stronger test starts from the module's **business entry point**, rather than publishing a synthetic input event.

Suppose `ShippingRequestService.createRequest(UUID orderId)` generates a `requestId`, publishes `ShipmentRequested(orderId, requestId)`, and returns that exact ID.

### 7.1. Service and Event

File `com/acme/shipping/ShipmentRequested.java`:

```java
package com.acme.shipping;

import java.util.UUID;

public record ShipmentRequested(UUID orderId, UUID requestId) {}
```

File `com/acme/shipping/ShippingRequestService.java`:

```java
package com.acme.shipping;

import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class ShippingRequestService {

    private final ApplicationEventPublisher publisher;

    public ShippingRequestService(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    public UUID createRequest(UUID orderId) {
        UUID requestId = UUID.randomUUID();

        publisher.publishEvent(
                new ShipmentRequested(orderId, requestId));

        return requestId;
    }
}
```

`publishEvent(...)` dispatches a Spring application event within the context; it is not an external broker message send. Here the service generates a UUID and publishes the event synchronously under default Spring settings.

### 7.2. Reading Both Results in the Event Callback

In a test inside package `com.acme.shipping`:

```java
@Autowired ShippingRequestService shippingRequests;

@Test
void returnedRequestIdMatchesPublishedEvent(Scenario scenario) {
    UUID orderId = UUID.randomUUID();

    scenario.stimulate(() -> shippingRequests.createRequest(orderId))
            .andWaitForEventOfType(ShipmentRequested.class)
            .matchingMappedValue(ShipmentRequested::orderId, orderId)
            .toArriveAndVerify((event, returnedRequestId) -> {
                assertThat(returnedRequestId).isNotNull();
                assertThat(event.orderId()).isEqualTo(orderId);
                assertThat(event.requestId()).isEqualTo(returnedRequestId);
            });
}
```

**Callback argument order is `(event: E, stimulusResult: T)`.**

- First argument `event` has type `ShipmentRequested`.
- Second argument `returnedRequestId` has type `UUID`, returned by `createRequest(...)`.
- `Scenario.stimulate(Supplier<UUID>)` **retains the return value** so the callback can compare it with the published event.

If the service returns `requestIdA` while the event contains `requestIdB`, the test fails directly, even though the event arrived with the right type.

### 7.3. When the Service Returns Nothing

`stimulate(Runnable)` fits `void` methods:

```java
scenario.stimulate(() -> shippingRequestsVoid.request(orderId))
        .andWaitForEventOfType(ShipmentRequested.class)
        .matchingMappedValue(ShipmentRequested::orderId, orderId)
        .toArriveAndVerify(event -> {
            assertThat(event.requestId()).isNotNull();
        });
```

`shippingRequestsVoid` is a **hypothetical** business port in the application with method `void request(UUID)`. With `Runnable`, `T = Void`; a two-argument callback has no useful business return value to inspect.

**Do not distort test intent** by replacing `stimulate(() -> service.createRequest(...))` with `publish(new ShipmentRequested(...))`: the latter emits the outcome event directly and never verifies whether the service actually published it.

## 8. `andWaitForStateChange(...)`: Reading State Values to Assert

A state scenario's result differs from an event scenario's: it is **the value returned by the supplier during a polling observation that satisfied the condition**, not an event itself.

Suppose shipping has a read model storing `ShipmentView(orderId, status, carrier)`:

```java
package com.acme.shipping;

import java.util.UUID;

public record ShipmentView(
        UUID orderId, String status, String carrier) {}
```

A repository returns `Optional<ShipmentView>`:

```java
Optional<ShipmentView> findByOrderId(UUID orderId);
```

That is a repository signature **implemented by the application**, not a built-in Spring Modulith API. In a test with an injected `shipments` repository:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(
                () -> shipments.findByOrderId(orderId),
                found -> found.filter(
                        view -> "READY".equals(view.status()))
                        .isPresent())
        .andVerify(found -> {
            ShipmentView ready = found.orElseThrow();

            assertThat(ready.orderId()).isEqualTo(orderId);
            assertThat(ready.status()).isEqualTo("READY");
            assertThat(ready.carrier()).isEqualTo("STANDARD");
        });
```

**What the callback receives:** `found` is an `Optional<ShipmentView>` that already passed the predicate `isPresent && status == READY`.

Because of that, `found.orElseThrow()` is safe once the wait succeeds. While still `Optional.empty()`, Scenario must keep waiting and will not invoke `andVerify(...)` with an unsatisfied value.

### 8.1. State Type `S` Can Be Boolean, Optional, Enum, or DTO

| Supplier Returns `S` | Default Completion Criterion | Suitable Assertion |
| --- | --- | --- |
| `Boolean` / `boolean` | `true` | `assertThat(ready).isTrue()` |
| `Optional<ShipmentView>` | Optional is present | `assertThat(found).isPresent()`, then assert fields |
| `String` / enum | non-`null` | Add predicate `status == READY` if intermediate statuses exist |
| `Integer` | non-`null`, including 0 | Add predicate `count >= expected` or exact comparison |
| `List<ShipmentView>` | non-`null`, including empty list | Add predicate checking expected elements/count |
| `ShipmentView` (DTO) | non-`null` | Add predicate on status/ID if non-null DTO alone is insufficient |

**Common pitfall:** `andWaitForStateChange(() -> repository.findByOrderId(id))` completes by default when **any record** is found. If the row has `status=PENDING`, the test will not wait for `READY`. Use the overload accepting `Predicate<? super S>` to define the **final state**.

### 8.2. Must Read Fresh State on Every Poll

Right:

```java
.andWaitForStateChange(
        () -> shipments.findByOrderId(orderId),
        found -> found.filter(v -> "READY".equals(v.status()))
                .isPresent())
```

Wrong:

```java
Optional<ShipmentView> captured = shipments.findByOrderId(orderId);

scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(
                () -> captured, // Always returns the same stale snapshot!
                found -> found.filter(v -> "READY".equals(v.status()))
                        .isPresent())
        .andVerify(found -> assertThat(found).isPresent());
```

The supplier must be safe to call **multiple times** and observe fresh data. Never execute business inserts or emit events inside the supplier, because each poll would trigger side effects and skew results.

## 9. `andVerify((state, stimulusResult) -> ...)`: Both Results of a State Scenario

Suppose `ShippingReservationService.reserve(orderId)` returns `UUID reservationId` and a listener updates a read model `ReservationView(orderId, reservationId, status)`.

Illustrative type:

```java
package com.acme.shipping;

import java.util.UUID;

public record ReservationView(
        UUID orderId, UUID reservationId, String status) {}
```

In a test with beans `reservationService` and `reservationQuery`:

```java
UUID orderId = UUID.randomUUID();

scenario.stimulate(() -> reservationService.reserve(orderId))
        .andWaitForStateChange(
                () -> reservationQuery.findByOrderId(orderId),
                found -> found.filter(
                        view -> "READY".equals(view.status()))
                        .isPresent())
        .andVerify((found, returnedReservationId) -> {
            ReservationView ready = found.orElseThrow();

            assertThat(ready.orderId()).isEqualTo(orderId);
            assertThat(ready.reservationId())
                    .isEqualTo(returnedReservationId);
            assertThat(ready.status()).isEqualTo("READY");
        });
```

**Callback argument order is `(state: S, stimulusResult: T)`.**

Here:

- `S = Optional<ReservationView>`: the value returned by `reservationQuery.findByOrderId(...)` when the predicate succeeded.
- `T = UUID`: the value returned by `reservationService.reserve(orderId)`.
- `returnedReservationId` is the ID created by the service at the start of the flow, **not an ID extracted from an event**.
- `found` is the final state read from the repository.

**Important difference:** the first parameter in an event callback has type `E`, whereas in a state callback it has type `S`. Variable names should reflect meaning, such as `(preparedEvent, returnedId)` or `(readyState, returnedId)`, avoiding vague names like `(a, b)`.

Because this example uses a DB and async transactional listener, you need a datasource, migrations, and cleanup for committed side effects. Section 15 describes how to handle that.

## 10. `andVerifyEvents(...)`: Asserting Events After State Is Reached

Some flows require both conditions:

> The shipment is saved in `READY` status **and** the module published `ShipmentPrepared`.

Waiting only for the event might observe it before the DB transaction commits. Waiting only for state does not confirm the module published the event needed by another module.

Spring Modulith provides `StateChangeResult<S>.andVerifyEvents(Consumer<AssertablePublishedEvents>)`, letting you inspect recorded Spring events **after waiting for state**.

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(
                () -> shipments.findByOrderId(orderId),
                found -> found.filter(
                        view -> "READY".equals(view.status()))
                        .isPresent())
        .andVerifyEvents(events -> {
            assertThat(events.ofType(ShipmentPrepared.class)
                    .matching(ShipmentPrepared::orderId, orderId))
                    .hasSize(1);
        });
```

Inside the `andVerifyEvents` callback:

- `events` has type **`AssertablePublishedEvents`**, not `ShipmentPrepared` and not `Optional<ShipmentView>`.
- `events.ofType(...).matching(...)` produces the collection of recorded events matching the type and `orderId`.
- `assertThat(...).hasSize(1)` verifies the matching event count **at assertion time**.

**Requires a proper completion contract:** `READY` state must represent a milestone reflecting all necessary actions have finished. If an event is published *after* the DB reaches READY in an independent task, state arriving first does not guarantee the event is already present at `andVerifyEvents` time; you may need a clearer completion barrier or a separate `Scenario` event check.

**Do not confuse scope:** `AssertablePublishedEvents` records Spring application events in tests; it does not prove Kafka/RabbitMQ received a message or an external consumer processed it.

## 11. `andExpect(Class<E>)`: From State to an Event Result

Besides `andVerifyEvents(...)`, `StateChangeResult<S>` also offers `andExpect(Class<E>)` to chain waiting for **one event type**:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(
                () -> shipments.findByOrderId(orderId),
                found -> found.filter(
                        view -> "READY".equals(view.status()))
                        .isPresent())
        .andExpect(ShipmentPrepared.class)
        .matchingMappedValue(ShipmentPrepared::orderId, orderId)
        .toArriveAndVerify(prepared -> {
            assertThat(prepared.serviceLevel())
                    .isEqualTo("STANDARD");
        });
```

This snippet illustrates **state → event**, without issuing another `Scenario.publish(...)`.

Unlike `andVerifyEvents(...)`, `andExpect(...)` returns `EventResult<E>`, so it must end with a terminal operation like `toArrive()` or `toArriveAndVerify(...)`.

Watch timing relationships:

- Whether the event is emitted before or after the state change, Scenario's event capture can observe it within the wait window.
- With two independent asynchronous branches, race conditions or timeouts can occur if the contract does not guarantee the expected causal link.
- Choose a final state/result reflecting real business logic, rather than using `andExpect` as a "band-aid" on a workflow lacking causality.

## 12. `toArriveAndAssert(...)` and Spring Modulith's Fluent Assertions

Alongside receiving the domain event directly via `toArriveAndVerify(...)`, `EventResult<E>` also provides `toArriveAndAssert(...)`.

The difference lies in **the callback parameter type**:

```java
// Callback receives domain event E.
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentPrepared.class)
        .matchingMappedValue(ShipmentPrepared::orderId, orderId)
        .toArriveAndVerify(prepared ->
                assertThat(prepared.serviceLevel()).isEqualTo("STANDARD"));
```

Whereas with `toArriveAndAssert`:

```java
// Callback receives PublishedEventAssert<? super ShipmentPrepared>.
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentPrepared.class)
        .matchingMappedValue(ShipmentPrepared::orderId, orderId)
        .toArriveAndAssert(assertion ->
                assertion.matching(event ->
                        event instanceof ShipmentPrepared prepared
                                && "STANDARD".equals(
                                        prepared.serviceLevel())));
```

This shows using a predicate compatible with a callback receiving **an assertion wrapper**, not the domain event. In modern Spring Modulith, `PublishedEventAssert` provides `matching(Predicate)` and `matchingValue(Function, value)`. Some overloads named `matching(Function, value)` are deprecated in newer versions; check the Javadoc for your project's version before using them.

**Which API should you choose?**

| Preference | Recommendation |
| --- | --- |
| Want to read the event record directly and call `event.orderId()`, `event.status()` | `toArriveAndVerify(event -> ...)` |
| Want to combine the event with the service return value | `toArriveAndVerify((event, result) -> ...)` |
| Want Spring Modulith's assertion DSL | `toArriveAndAssert(assertion -> ...)` |
| Want to assert event sets and counts in tests | `PublishedEvents` / `AssertablePublishedEvents` or `andVerifyEvents(...)` after state |

**More assertion DSLs are not always better.** Prefer readable assertions and clear error messages when CI fails.

## 13. Matchers Are Filters; Assertions Are Proof

A test can "pass the wait condition" without proving the business contract.

Overly weak example:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentPrepared.class)
        .toArrive();
```

It only verifies **at least one event of that type appeared** during the wait window, without ensuring matching `orderId`, checking `serviceLevel`, or checking for duplicate emissions.

Stronger example:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentPrepared.class)
        .matchingMappedValue(ShipmentPrepared::orderId, orderId)
        .toArriveAndVerify(prepared -> {
            assertThat(prepared.shipmentId()).isNotNull();
            assertThat(prepared.serviceLevel()).isEqualTo("STANDARD");
        });
```

### Draw Boundaries Deliberately

| Put in Matcher / Predicate | Put in Final Assertion |
| --- | --- |
| Correlation ID to identify the test's event | Full payload, enums, amounts, service level |
| **Minimum** state condition showing completion | IDs, data properties, business invariants |
| Selecting the record for the right aggregate | Comparing service return value against event/state |
| Avoiding events from parallel tests | Checking business rules and catching payload bugs |

If a matcher includes every event attribute, a payload bug turns into a **timeout**, obscuring the actual value. If a matcher is too loose, the test may grab the wrong event and falsely pass.

## 14. When Do You Need Event Count Assertions?

`EventResult<E>.toArrive()` and `toArriveAndVerify(...)` guarantee **one matching event was observed**, not that no duplicate events exist.

If the contract is "publish **only one** `ShipmentPrepared` per order", you can use `PublishedEvents` or `AssertablePublishedEvents`:

```java
@Test
void emitsOnePreparedEvent(Scenario scenario, PublishedEvents events) {
    UUID orderId = UUID.randomUUID();

    scenario.publish(new OrderPaid(orderId))
            .andWaitForEventOfType(ShipmentPrepared.class)
            .matchingMappedValue(ShipmentPrepared::orderId, orderId)
            .toArrive();

    assertThat(events.ofType(ShipmentPrepared.class)
            .matching(ShipmentPrepared::orderId, orderId))
            .hasSize(1);
}
```

This asserts **count at read time**. If a listener retries later and emits a duplicate event, the test above can still pass before the retry occurs. Add idempotency tests, data constraints, and recovery tests when the contract requires an exactly-once *effect*.

With `@ApplicationModuleTest`, `PublishedEvents` is injected as a test parameter. If a test uses `PublishedEvents` alone with no waiting mechanism, asserting right after a stimulus with `@ApplicationModuleListener` can read **too early**. Let `Scenario` wait for a meaningful signal first.

## 15. Asserting on Databases and Committed Transactions

If the business outcome to prove is **committed data**, use a state query instead of inferring solely from events.

Suppose the test schema is:

```sql
CREATE TABLE shipments (
    order_id VARCHAR(36) PRIMARY KEY,
    status VARCHAR(32) NOT NULL,
    carrier VARCHAR(32) NOT NULL
);
```

A minimal JDBC repository:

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
        jdbc.update("""
                INSERT INTO shipments(order_id, status, carrier)
                VALUES (?, ?, ?)
                """, orderId.toString(), "READY", "STANDARD");
    }

    Optional<ShipmentView> findByOrderId(UUID orderId) {
        List<ShipmentView> rows = jdbc.query("""
                SELECT order_id, status, carrier
                FROM shipments WHERE order_id = ?
                """,
                (rs, n) -> new ShipmentView(
                        UUID.fromString(rs.getString("order_id")),
                        rs.getString("status"),
                        rs.getString("carrier")),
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

Testing a **listener that implements DB writes** (a variant of the event-only example in section 5):

```java
@ApplicationModuleTest
class ShippingPersistenceScenarioTests {

    @Autowired ShipmentRepository shipments;
    @Autowired TransactionTemplate transactions;

    @Test
    void readsCommittedStateAndVerifiesIt(Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        scenario.publish(new OrderPaid(orderId))
                .andCleanup(() -> transactions.executeWithoutResult(tx ->
                        shipments.delete(orderId)))
                .andWaitAtMost(Duration.ofSeconds(5))
                .forStateChange(
                        () -> shipments.findByOrderId(orderId),
                        found -> found.filter(
                                view -> "READY".equals(view.status()))
                                .isPresent())
                .andVerify(found -> {
                    ShipmentView ready = found.orElseThrow();

                    assertThat(ready.orderId()).isEqualTo(orderId);
                    assertThat(ready.status()).isEqualTo("READY");
                    assertThat(ready.carrier()).isEqualTo("STANDARD");
                });
    }
}
```

This test requires imports for `UUID`, `Duration`, `@Autowired`, `@Test`, `@ApplicationModuleTest`, `Scenario`, `TransactionTemplate`, and AssertJ as in previous examples. `ShipmentView` here is the three-field record from section 8; `ShipmentRepository` uses the JDBC/schema shown above.

**Execution prerequisites:** the real application must have a listener receiving `OrderPaid` and calling `shipments.insertReady(...)`, plus a test datasource and transaction manager. `ShippingHandler` in section 5 only publishes events and **does not write to the DB**; do not assume it performs the insert automatically.

### Why Is Cleanup Important?

`Scenario.publish(...)` runs the stimulus in a new transaction so transactional listeners trigger; `@ApplicationModuleListener` runs in its own transaction. Committed records **do not automatically roll back** with the JUnit method's transaction. `andCleanup(...)` deletes the record by `orderId` after the scenario.

With multiple tables/foreign keys, cleanup must remove all side effects appropriately. If a listener keeps running after the wait condition succeeds, cleanup risks running prematurely. In that case, choose a stronger completion signal or isolate test databases.

## 16. Where the Exception Happened: Distinguishing Wait vs. Verify

| Symptom | Failing Phase | Example |
| --- | --- | --- |
| Timeout waiting for event | No event with right type and matcher before deadline | Listener never ran, wrong event class, wrong `orderId` |
| Timeout waiting for state | Supplier never satisfies predicate | DB still has `PENDING` or query reads stale snapshot |
| Assertion failure inside callback | Event/state **satisfied wait condition**, yet payload is wrong | `serviceLevel = EXPRESS` instead of `STANDARD` |
| Exception in stimulus | Initial service call threw error | Invalid input, duplicate key, rule violation |
| Exception in cleanup | Business data succeeded, yet cleanup failed | FK constraint, wrong cleanup transaction |

To keep failure messages clear, do not cram every condition into the matcher:

```java
// Hard to diagnose: wrong serviceLevel turns into a timeout.
.matching(e -> e.orderId().equals(orderId)
        && e.serviceLevel().equals("STANDARD"))
.toArrive();
```

Better:

```java
.matchingMappedValue(ShipmentPrepared::orderId, orderId)
.toArriveAndVerify(e -> {
    assertThat(e.serviceLevel())
            .as("Shipment service level for order %s", orderId)
            .isEqualTo("STANDARD");
});
```

AssertJ's `as(...)` adds context to the failure message. Wrong-ID events remain matcher/timeout failures, aligned with selecting only outcomes belonging to this test.

**Never use `Thread.sleep(...)` to "wait before asserting".** `Scenario` already provides terminal operations with proper wait conditions. For CI environments, tune `andWaitAtMost(Duration)` after measuring and analyzing actual latency.

## 17. Avoiding Assertions Dependent on Timing, Other Tests, or Brokers

### 17.1. Correlation ID

If multiple tests publish `ShipmentPrepared` concurrently, use a unique `orderId` and matcher. `@ApplicationModuleTest` does not mean all async tasks from test A finished before test B started.

### 17.2. Uncommitted DB State

A listener might do:

```java
shipments.insertReady(orderId);
events.publishEvent(new ShipmentPrepared(orderId, shipmentId, "STANDARD"));
// Listener's transaction has not necessarily committed at this line.
```

A test waiting for `ShipmentPrepared` can observe the event **before the DB commits**. If the event callback immediately queries from another transaction and asserts on the DB, the test can be flaky. Choose `andWaitForStateChange(...)` to wait for DB-observable data when that is the requirement.

### 17.3. External Messages and Consumers

`ShipmentPrepared.class` in `Scenario` is a **Spring application event**. If the application externalizes events to Kafka/RabbitMQ, event assertions **do not prove** the broker received the message or an external consumer processed it. Write integration tests at the broker/consumer boundary if that is the contract.

### 17.4. Assertions Do Not Automatically Protect Architecture

A `Scenario` test can pass even when `shipping` imports `com.acme.order.internal.OrderRepositoryImpl`. Maintain an independent `ApplicationModules.verify()` test to block boundary violations.

## 18. CI Quality Gate: Assertions Must Align with Contracts

A trustworthy Spring Modulith verification suite should contain **at least two test groups**.

**Architecture:**

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void modulesRespectDependencies() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

`Application.class` is your project's real Spring Boot application class. `ApplicationModules.verify()` catches cyclic dependencies, invalid module API accesses, and broken dependency rules; it does not know whether `ShipmentPrepared`'s payload is right.

**Behavior:**

- `@ApplicationModuleTest` with `Scenario.publish` or `Scenario.stimulate`.
- Event result `E`: filter by type and `orderId`; assert payload inside `toArriveAndVerify`.
- State result `S`: supplier reads fresh data, predicate reaches target state; assert inside `andVerify`.
- Stimulus result `T`: compare against event/state when a service returns an ID or DTO.
- Reproducible Given data, properly committed transactions, and cleanup of side effects.
- Bounded timeouts for async listeners; no fixed `Thread.sleep`.
- When contracts require idempotency, also test DB constraints and retries.

CI can run via `./mvnw test` or `./gradlew test` depending on your build tool. Run tests against a database prepared via migrations, using Testcontainers if a production-like engine is needed.

### Checklist Before Finalizing a Scenario Assertion

- [ ] Clearly identified whether the target outcome is **event (`E`)**, **state (`S`)**, or both.
- [ ] When using `stimulate(Supplier<T>)`, know that **`T` is the service's return value**.
- [ ] Used the right parameter order `(event, result)` or `(state, result)`.
- [ ] Never tried assigning a value from a `void` terminal operation.
- [ ] Event matcher filters by exact correlation ID; does not rely on type alone.
- [ ] State supplier reads fresh on every poll and uses a business-accurate predicate.
- [ ] Payload assertions check specific expected values, not just `isNotNull()` when insufficient.
- [ ] Distinguished timeout waiting for an outcome from assertion failure after observing the outcome.
- [ ] Never inferred DB commit or broker delivery solely from Spring event arrival.
- [ ] Included cleanup for committed data and test isolation.
- [ ] Included `ApplicationModules.verify()` in the CI quality gate.

## 19. Practice Exercises

1. **Reading event results:** Write a `scenario.publish(new OrderPaid(orderId))` test waiting for `ShipmentPrepared.class` and asserting `serviceLevel = STANDARD`.
2. **Filtering vs. asserting:** The handler emits `serviceLevel = EXPRESS`. How does putting `STANDARD` inside the matcher fail differently from asserting it inside `toArriveAndVerify`?
3. **Stimulus result:** `ShippingRequestService.createRequest` returns `UUID`. Use `stimulate(Supplier<UUID>)` and `toArriveAndVerify((event, result) -> ...)` to prove the event ID matches the service return value.
4. **Parameter order:** In `andVerify((state, result) -> ...)`, which variable is the supplier's result and which is the service's? Rename variables to be self-documenting.
5. **Void terminal:** Why won't `ShipmentPrepared e = ...toArriveAndVerify(...)` compile? What is the valid way to assert event fields?
6. **Optional state:** The repository returns `Optional.of(ShipmentView(orderId, "PENDING", "STANDARD"))` before the listener updates it to `READY`. Why is a predicate needed in `andWaitForStateChange`?
7. **Fresh state reads:** If the supplier always returns an `Optional` captured before the stimulus, what happens even when the listener writes to the DB properly?
8. **State and events:** A listener emits `ShipmentPrepared` before the DB transaction commits. If the contract is DB `READY`, which condition should you wait for?
9. **AssertablePublishedEvents:** Once the DB reaches `READY`, use `andVerifyEvents(...)` to confirm there is exactly one `ShipmentPrepared` with the same `orderId`.
10. **Counts and retries:** Why is `toArrive()` insufficient to prove "the event was published once" when retries exist? Design an additional check.
11. **Module boundaries:** An event is placed in `com.acme.order.internal` and `shipping` imports it directly. Which check catches the architectural violation even when event assertions pass?
12. **CI:** A test passes locally but times out in CI because an async listener arrives late. What should you inspect before increasing `andWaitAtMost`?

**Answer hints:** (1) `toArriveAndVerify(event -> ...)`; (2) wrong matcher tends to time out, assertion reports actual value; (3) `(event, returnedId)`; (4) `S` first, `T` second; (5) terminal returns `void`; (6) `Optional.of(PENDING)` satisfies the default check; (7) supplier never sees new state; (8) post-commit state predicate; (9) `events.ofType(...).matching(...)` and `hasSize(1)`; (10) verify durable idempotency; (11) `ApplicationModules.verify()`; (12) matcher, context, transactions, handler exceptions, executor, and DB latency.

## References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `Scenario`, terminal operations, event/state assertions, transactions, and timeouts.
- [Spring Modulith — Scenario Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html): `publish`, `stimulate(Runnable)`, `stimulate(Supplier<T>)`, and stimulus result types.
- [Spring Modulith — Scenario.When Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.html): `andWaitForEventOfType`, `andWaitForStateChange`, matchers, and customizers.
- [Spring Modulith — Scenario.When.EventResult Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.EventResult.html): `toArrive`, `toArriveAndVerify`, `toArriveAndAssert`.
- [Spring Modulith — Scenario.When.StateChangeResult Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.StateChangeResult.html): `andVerify`, `andVerifyEvents`, and `andExpect`.
- [Spring Modulith — PublishedEvents Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.html): querying recorded Spring events.
- [Spring Modulith — PublishedEventsAssert.PublishedEventAssert Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEventsAssert.PublishedEventAssert.html): fluent assertions and `matchingValue`.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener` and event observation in module tests.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` protecting architectural boundaries.
