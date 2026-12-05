# Waiting for Multiple Events in the Same Flow

## 1. The Problem: One Stimulus, Multiple Event Outcomes

In the **SPRING_MODULITH_VERIFICATION_TESTING** module, Spring Modulith verification consists of two complementary layers:

- **Architecture:** `ApplicationModules.verify()` detects invalid dependencies, accesses to internal packages of other modules, or dependency rule violations.
- **Behavior:** `@ApplicationModuleTest` and `Scenario` confirm that events, database state, and integration interactions actually satisfy the contract.

In the **Scenario** chapter, the requirement **"Waiting for multiple events in the same flow"** arises when a single business action produces **two or more output events**.

For example, the `fulfillment` module receives `OrderPlaced(orderId)` and publishes both:

1. `StockReserved(orderId, sku, quantity)` — inventory reserved stock for the order.
2. `ShipmentRequested(orderId, carrier)` — a shipping request was created.

A test that only waits for `StockReserved` **does not prove** `ShipmentRequested` appeared. Conversely, a test that only waits for `ShipmentRequested` does not by itself verify a stock reservation event existed, unless the design contract guarantees the final event is emitted only after all prior steps complete.

The goal is **a single `OrderPlaced` stimulus**, followed by waiting for and verifying **the set of outcomes** sharing the same `orderId`, rather than re-triggering the business flow for each event type.

```mermaid
flowchart TD
    A["Given: fresh orderId, ready data"] --> B["When: publish OrderPlaced(orderId)"]
    B --> C["Fulfillment listener processes"]
    C --> D["StockReserved(orderId)"]
    C --> E["ShipmentRequested(orderId)"]
    D --> F["Event observer"]
    E --> F
    F --> G{"Both events seen with right ID?"}
    G -->|"Not yet"| H["Continue waiting / polling, with timeout"]
    H --> G
    G -->|"Yes"| I["Verify payload, count, contract"]
```

**Three distinct levels of requirement to distinguish:**

| Verification Level | Question |
| --- | --- |
| **Co-occurrence** | Were both event A **and** event B observed for the exact `orderId`? |
| **Cardinality** | Did each event type appear **exactly once** within the observation scope? |
| **Order and causality** | Did A truly complete before B started or was published? |

Verifying the first level **does not automatically imply** the remaining two. With independent asynchronous listeners, observing both events does not guarantee processing order.

## 2. Practical Limits of the `Scenario` DSL

Typical standard API:

```java
scenario.publish(new OrderPlaced(orderId, "SKU-42", 2))
        .andWaitForEventOfType(StockReserved.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArriveAndVerify(event ->
                assertThat(event.quantity()).isEqualTo(2));
```

`Scenario.When<T>.andWaitForEventOfType(Class<E>)` picks **one event type** as the completion condition. Its return type is `Scenario.When<T>.EventResult<E>`, offering `matching(...)`, `matchingMapped(...)`, `toArrive()`, and `toArriveAndVerify(...)`.

**`EventResult` does not have a second `andWaitForEventOfType(...)` method to chain immediately.** Therefore, never guess that an API like this exists:

```text
// Pseudocode, NOT Spring Modulith Java API:
scenario.publish(input)
        .andWaitForEventOfType(EventA.class)
        .andWaitForEventOfType(EventB.class)
        .toArrive();
```

You should also avoid writing `scenario.publish(input)` twice just to wait for two types:

```java
// WRONG INTENT: two independent stimuli, not a single flow.
scenario.publish(new OrderPlaced(orderId, "SKU-42", 2))
        .andWaitForEventOfType(StockReserved.class)
        .toArrive();

scenario.publish(new OrderPlaced(orderId, "SKU-42", 2))
        .andWaitForEventOfType(ShipmentRequested.class)
        .toArrive();
```

That can create **two orders, two stock deductions, retry/idempotency issues, or two different event sets**. It does not prove both outcomes came from **the same execution**.

Instead, there are three appropriate strategies:

| Strategy | When to Use |
| --- | --- |
| **Wait on a composite condition** via `andWaitForStateChange(...)` reading `PublishedEvents` | You want both events to appear, regardless of which arrives first. |
| **Wait for a terminal completion milestone event** then inspect earlier events | There is a meaningful completion event guaranteed to be published **after** all steps under test. |
| **Wait for durable state** then call `andVerifyEvents(...)` | There is a DB/read model reflecting flow completion, and you also want to assert emitted events. |

The patterns in the next sections focus on a single stimulus and do not invent nonexistent DSL methods.

## 3. Example Contract: One Order Emits Two Events

Suppose a Spring Boot application is split into modules `order` and `fulfillment`.

**Input event** — `com/acme/order/OrderPlaced.java`:

```java
package com.acme.order;

import java.util.UUID;

public record OrderPlaced(UUID orderId, String sku, int quantity) {}
```

**First output event** — `com/acme/fulfillment/StockReserved.java`:

```java
package com.acme.fulfillment;

import java.util.UUID;

public record StockReserved(UUID orderId, String sku, int quantity) {}
```

**Second output event** — `com/acme/fulfillment/ShipmentRequested.java`:

```java
package com.acme.fulfillment;

import java.util.UUID;

public record ShipmentRequested(UUID orderId, String carrier) {}
```

We place `OrderPlaced` in **the root package** of module `order`, which is the public API under the default package model. If the contract is placed in a subpackage `com.acme.order.api`, use `@NamedInterface` to declare access scope explicitly; other modules must not import event types from `com.acme.order.internal`.

**Listener in the `fulfillment` module**:

```java
package com.acme.fulfillment;

import com.acme.order.OrderPlaced;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class FulfillmentHandler {

    private final ApplicationEventPublisher publisher;

    FulfillmentHandler(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    @ApplicationModuleListener
    public void on(OrderPlaced order) {
        if (order.quantity() <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        publisher.publishEvent(
                new StockReserved(
                        order.orderId(), order.sku(), order.quantity()));
        publisher.publishEvent(
                new ShipmentRequested(order.orderId(), "STANDARD"));
    }
}
```

In this demo version, **the same listener publishes two events sequentially**, illustrating a single action producing multiple outputs. `@ApplicationModuleListener` handles events after commit and asynchronously in a dedicated transaction. When a real application has a DB and independent listeners, completion/commit order may differ; never assume this simple sequence applies universally.

The test must prove that **both `StockReserved` and `ShipmentRequested`** share the same `orderId` and valid payloads. Checking only class names without filtering IDs lets events from other orders cause false passes.

## 4. Approach 1: Wait for Both Events Using `PublishedEvents` and a Composite State Predicate

Spring Modulith provides `PublishedEvents`, which records **Spring application events occurring during the test**. Its API includes:

```java
events.ofType(StockReserved.class)
        .matching(e -> e.orderId().equals(orderId));
```

The result is `PublishedEvents.TypedPublishedEvents<StockReserved>`, which implements `Iterable<StockReserved>`. We can check whether the result set already has elements via `iterator().hasNext()`.

Combined with `Scenario.andWaitForStateChange(Supplier<S>, Predicate<S>)`, the test **re-reads** recorded events and finishes only when **both** types appear.

### 4.1. Complete Test

```java
package com.acme.fulfillment;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.UUID;

import com.acme.order.OrderPlaced;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class FulfillmentMultipleEventsTests {

    private record Seen(boolean stock, boolean shipment) {
        boolean complete() {
            return stock && shipment;
        }
    }

    @Test
    void observesBothEventsForTheSameOrder(
            Scenario scenario, PublishedEvents events) {

        UUID orderId = UUID.randomUUID();

        scenario.publish(new OrderPlaced(orderId, "SKU-42", 2))
                .andWaitAtMost(Duration.ofSeconds(5))
                .forStateChange(
                        () -> new Seen(
                                events.ofType(StockReserved.class)
                                        .matching(e -> e.orderId().equals(orderId))
                                        .iterator().hasNext(),
                                events.ofType(ShipmentRequested.class)
                                        .matching(e -> e.orderId().equals(orderId))
                                        .iterator().hasNext()),
                        Seen::complete)
                .andVerify(seen -> {
                    assertThat(seen.complete()).isTrue();

                    assertThat(events.ofType(StockReserved.class)
                            .matching(e -> e.orderId().equals(orderId)))
                            .hasSize(1);

                    assertThat(events.ofType(ShipmentRequested.class)
                            .matching(e -> e.orderId().equals(orderId)))
                            .hasSize(1);
                });
    }
}
```

**Explanation:**

1. `OrderPlaced` is published **exactly once** using `scenario.publish(...)`.
2. `PublishedEvents` records events published in the test context, including events arriving later from async listeners.
3. The supplier in `forStateChange(...)` returns a `Seen(stock, shipment)` record capturing **current observation status**.
4. `Seen::complete` is the predicate, returning true only when **both** flags are `true`. If only `StockReserved` arrived, the test keeps waiting for `ShipmentRequested`.
5. `andVerify(...)` is the terminal operation executing the Scenario, then asserting occurrence counts for each type with matching `orderId`.

There is no need to guess which event arrives first. `andWaitAtMost(Duration.ofSeconds(5))` is a wait limit, not a fixed `Thread.sleep`.

### 4.2. Why Is a Predicate Needed?

If you only write:

```java
scenario.publish(new OrderPlaced(orderId, "SKU-42", 2))
        .andWaitForStateChange(() -> new Seen(
                hasStockEvent(), hasShipmentEvent()))
        .andVerify(seen -> assertThat(seen.complete()).isTrue());
```

then the **wait condition is wrong**: an instance `Seen(false, false)` is still a **non-`null` object**, causing the default overload to consider the condition met prematurely. `hasStockEvent()` and `hasShipmentEvent()` in this snippet are just illustrative helpers showing the bug.

With a record/DTO return type, always provide a predicate expressing **"all required events are present"**, such as `Seen::complete`. Alternatively, have the supplier return `boolean` directly:

```java
scenario.publish(new OrderPlaced(orderId, "SKU-42", 2))
        .andWaitForStateChange(
                () -> events.ofType(StockReserved.class)
                            .matching(e -> e.orderId().equals(orderId))
                            .iterator().hasNext()
                   && events.ofType(ShipmentRequested.class)
                            .matching(e -> e.orderId().equals(orderId))
                            .iterator().hasNext())
        .andVerify(completed -> assertThat(completed).isTrue());
```

This snippet uses the predicate-less overload because the supplier returns `boolean`; Spring Modulith only treats `true` as complete. On each poll, both event sets are **re-queried** from `PublishedEvents` (injected into the test), rather than reusing booleans captured once before listeners run.

### 4.3. Limitation of Counting Events at Observation Time

`hasSize(1)` in the test means: **at assertion time, the recorder held exactly one matching event**. It does not prove a subsequent retry won't emit another event. If business rules require idempotency or an exactly-once *effect*, verify DB constraints and actual retry lifecycles.

Moreover, counting does not assert the relative arrival order of the two events. This test intentionally verifies only **the set of events**.

## 5. Approach 2: Wait for a Final Completion Event, Then Check Prior Events

If the module defines a **final business milestone**—for example `FulfillmentCompleted(orderId)`—and guarantees it is published only **after** the two prior events, you can choose it as the `Scenario` completion condition.

Add the event:

```java
package com.acme.fulfillment;

import java.util.UUID;

public record FulfillmentCompleted(UUID orderId) {}
```

After the two `publisher.publishEvent(...)` calls in `FulfillmentHandler.on(...)`, append:

```java
publisher.publishEvent(new FulfillmentCompleted(order.orderId()));
```

This is an **extended variant** of the handler in section 3, not a separate listener. In this single-callback example emitting three events sequentially, `FulfillmentCompleted` is the final milestone **after** `StockReserved` and `ShipmentRequested`.

Test:

```java
@Test
void observesRequiredEventsBeforeCompletion(
        Scenario scenario, PublishedEvents events) {

    UUID orderId = UUID.randomUUID();

    scenario.publish(new OrderPlaced(orderId, "SKU-42", 2))
            .andWaitAtMost(Duration.ofSeconds(5))
            .forEventOfType(FulfillmentCompleted.class)
            .matching(e -> e.orderId().equals(orderId))
            .toArriveAndVerify(done -> {
                assertThat(done.orderId()).isEqualTo(orderId);

                assertThat(events.ofType(StockReserved.class)
                        .matching(e -> e.orderId().equals(orderId)))
                        .hasSize(1);

                assertThat(events.ofType(ShipmentRequested.class)
                        .matching(e -> e.orderId().equals(orderId)))
                        .hasSize(1);
            });
}
```

**When is this pattern trustworthy?** When `FulfillmentCompleted` is a **genuine completion contract**, not an arbitrary event emitted concurrently with unfinished work. In the sequential single-callback example, both events are published via `ApplicationEventPublisher` before the final event.

**When is it insufficient?** If `StockReserved` and `ShipmentRequested` are produced by **two independent async branches**, a `FulfillmentCompleted` event emitted by branch A does not prove branch B finished. In that case, design a **barrier/aggregator** based on both outcomes or durable state, rather than relying solely on the name "Completed".

**Transactional note:** if the final event is published *inside* a listener's transaction, observing it does not automatically prove every DB write in that transaction has committed. To prove durable state, choose the third approach.

## 6. Approach 3: Wait for Final State, Then Use `andVerifyEvents`

In some flows, the primary goal is **completed data state**, while you also want to verify events published along the way.

Suppose the module exposes `FulfillmentQuery.findPhase(orderId)` returning `Optional<FulfillmentPhase>`, with enum `FulfillmentPhase.COMPLETED`. **The application contract must ensure** `COMPLETED` is written only after processing both required steps, and data is readable from another transaction after commit.

`Scenario.When.StateChangeResult<S>` provides the terminal operation:

```java
andVerifyEvents(Consumer<AssertablePublishedEvents> events)
```

Example:

```java
@Test
void verifiesEventsOnceDurableStateIsComplete(Scenario scenario) {
    UUID orderId = UUID.randomUUID();

    scenario.publish(new OrderPlaced(orderId, "SKU-42", 2))
            .andWaitForStateChange(
                    () -> fulfillmentQuery.findPhase(orderId),
                    phase -> phase.filter(
                            value -> value == FulfillmentPhase.COMPLETED)
                            .isPresent())
            .andVerifyEvents(events -> {
                assertThat(events.ofType(StockReserved.class)
                        .matching(e -> e.orderId().equals(orderId)))
                        .hasSize(1);

                assertThat(events.ofType(ShipmentRequested.class)
                        .matching(e -> e.orderId().equals(orderId)))
                        .hasSize(1);
            });
}
```

This is a pattern **for projects that already have** `fulfillmentQuery` and repositories/transactions writing `COMPLETED`. `FulfillmentHandler` in section 3 does not implement DB persistence yet, so this test cannot run verbatim without adding persistence. You must inject `FulfillmentQuery`, migrations, and real application components.

The advantage of `andVerifyEvents` is avoiding an extra `FulfillmentCompleted` event purely as a test signal. Scenario waits for **DB state** first, then verifies **both event types were observed in the test**.

### Comparing the Three Approaches

| Pattern | Termination Condition | Strength | Limitation |
| --- | --- | --- | --- |
| `PublishedEvents` + composite predicate | Both A and B have been recorded. | Order-independent, great for two events of different types. | Does not prove DB commit or absence of later retries. |
| Wait for `FulfillmentCompleted` | Final milestone appears. | Expresses flow contract clearly if milestone is reliable. | Can pass early if the "completed" event does not actually wait for all branches. |
| State `COMPLETED` + `andVerifyEvents` | Durable state meets criteria. | Verifies DB/state and related events together. | Requires read model, transactions, and proper fixture data. |

## 7. Can `andExpect(Class<E>)` Be Used to Wait for Two Events?

Javadoc for `Scenario.When.StateChangeResult<S>` includes an additional method:

```java
<E> Scenario.When<T>.EventResult<E> andExpect(Class<E> eventType)
```

It allows, **after a state expectation**, chaining an expectation for **one event type**. For example, on a module with phase `COMPLETED` and event `FulfillmentCompleted`:

```java
scenario.publish(new OrderPlaced(orderId, "SKU-42", 2))
        .andWaitForStateChange(
                () -> fulfillmentQuery.findPhase(orderId),
                phase -> phase.filter(
                        value -> value == FulfillmentPhase.COMPLETED)
                        .isPresent())
        .andExpect(FulfillmentCompleted.class)
        .matching(e -> e.orderId().equals(orderId))
        .toArrive();
```

This is a **state → event** chain, **not** a way to append event B after `EventResult<EventA>`; `EventResult` has no corresponding `andExpect(...)`.

If you need to verify **A and B** without a suitable business state, prefer **approach 1**. If a completion state already exists, `andVerifyEvents` can inspect both events in a single terminal operation.

Always check the Javadoc matching your project's exact Spring Modulith version before relying on advanced overloads.

## 8. Multiple Events of the Same Type with Different Elements

Not all multi-event flows involve **distinct classes**.

For instance, one order requires shipping two separate packages:

- `PackageLabeled(orderId, packageId = "P1")`.
- `PackageLabeled(orderId, packageId = "P2")`.

Both share type `PackageLabeled.class` but differ in `packageId`. `andWaitForEventOfType(PackageLabeled.class).toArrive()` **only guarantees at least one** matching event, not both P1 and P2.

When using `PublishedEvents`, inspect **the set of business keys** that arrived:

```java
scenario.publish(new PackingStarted(orderId))
        .andWaitForStateChange(
                () -> {
                    var labels = events.ofType(PackageLabeled.class)
                            .matching(e -> e.orderId().equals(orderId));

                    java.util.Set<String> ids = new java.util.HashSet<>();
                    labels.forEach(e -> ids.add(e.packageId()));

                    return ids;
                },
                ids -> ids.containsAll(java.util.Set.of("P1", "P2")))
        .andVerify(ids ->
                assertThat(ids).contains("P1", "P2"));
```

In this snippet, `PackingStarted` and `PackageLabeled` are **illustrative records** defined by the project; `events` is `PublishedEvents` injected into the test. Using a `Set` confirms **both distinct IDs arrived** but does not detect duplicate emissions of the same ID. If exactly two publications are required, assert event counts and idempotency constraints too.

**Concurrency note:** never keep and reuse an `Iterator` across polling cycles while the event collection is still changing. Each supplier call should compute a **fresh snapshot result** from the observed events.

## 9. Must Event A Appear Before Event B?

**No**, unless the architecture and business contract explicitly mandate it.

In the single-listener example in section 3, code emits `StockReserved` before `ShipmentRequested`. Yet in a broader application, the two events might come from **two separate async listeners**, so observation order can invert.

A test that only verifies:

```text
{StockReserved(orderId), ShipmentRequested(orderId)} both appeared
```

does not prove:

```text
StockReserved finished its transaction before ShipmentRequested began
```

If ordering is a **business rule**, design causal enforcement, such as:

1. Emitting `ShipmentRequested` only from the handler processing `StockReserved` after verifying reservation succeeded.
2. Persisting step state `RESERVED` before allowing `SHIPMENT_REQUESTED`, enforced with explicit transactions/constraints.
3. Carrying `sequence`/`version` per aggregate when consumers must process exact versions.
4. Verifying **durable outcomes** of each phase instead of comparing wall-clock timestamps or callback order across two threads.

**Avoid** calling `Thread.sleep(...)` and asserting event A "arrived first". Timestamps across two threads are also insufficient to prove transactional commit or happens-before guarantees under the contract.

When tests only require **both outcomes** to appear within a timeframe, an order-independent composite predicate is the right level of verification.

## 10. Time Limits and Transactions

`Scenario` uses Awaitility-based waiting. With `@ApplicationModuleListener`, processing can occur **after commit** on another thread. Thus:

```java
scenario.publish(new OrderPlaced(orderId, "SKU-42", 2))
        .andWaitAtMost(Duration.ofSeconds(5))
        .forStateChange(
                () -> events.ofType(StockReserved.class)
                            .matching(e -> e.orderId().equals(orderId))
                            .iterator().hasNext()
                   && events.ofType(ShipmentRequested.class)
                            .matching(e -> e.orderId().equals(orderId))
                            .iterator().hasNext())
        .andVerify(complete -> assertThat(complete).isTrue());
```

Here `events` is the `PublishedEvents` test parameter from section 4; both checks are re-evaluated on every poll.

**Timeouts must be bounded**, wide enough for typical CI latency without hiding listener bugs:

- `StockReserved` present but `ShipmentRequested` missing → predicate stays false, test times out.
- `ShipmentRequested` arrives before `StockReserved` → predicate stays false until the remaining event arrives.
- Both arrive with matching IDs → test finishes without sleeping for a fixed duration.
- Events with a different `orderId` → ignored by the test.

### Source Transaction vs. Listener Transaction

`Scenario.publish(...)` / `stimulate(...)` runs the stimulus in a new transaction to support transactional event listeners. `@ApplicationModuleListener` processes after commit, asynchronously, and in its own transaction.

**Observed events do not necessarily equal committed DB data.** A listener may publish `ShipmentRequested` before the listener's transaction commits shipment data. If the final requirement is a DB row, choose verification based on `andWaitForStateChange(...)` with a DB query reading committed state.

Because stimuli and listeners can commit independently, tests must not rely on an enclosing JUnit `@Transactional` rollback to wipe all data.

## 11. Fixtures and Cleanup When Multiple Events Occur

Test data must be independent and reproducible:

- Generate a unique `orderId` per test via `UUID.randomUUID()`.
- If orders/products/customers must be seeded, commit fixtures before listeners in other transactions read them.
- If listeners write to `stock_reservations` and `shipments`, clean up **both** side effects and Given data.
- If a transaction or retry might finish **after** the observation condition, pick a stronger completion signal or isolate test databases.
- Never delete data belonging to another parallel test; filter by unique IDs.

Example in a real module with repositories and `TransactionTemplate`:

```java
scenario.publish(new OrderPlaced(orderId, "SKU-42", 2))
        .andCleanup(() -> transactions.executeWithoutResult(tx -> {
            shipments.deleteByOrderId(orderId);
            stockReservations.deleteByOrderId(orderId);
            orders.deleteById(orderId);
        }))
        .andWaitForStateChange(
                () -> fulfillmentQuery.isCompleted(orderId),
                Boolean.TRUE::equals)
        .andVerify(done -> assertThat(done).isTrue());
```

Beans `shipments`, `stockReservations`, `orders`, `fulfillmentQuery`, and `transactions` in this example are **project-provided components**, not built-in Spring Modulith APIs. Deletion order depends on foreign keys in the real schema.

If you also want to verify both events after state completes, replace `andVerify(...)` with `andVerifyEvents(...)` as in section 6.

**Warning:** `andCleanup(...)` is registered to run after the scenario even on failure. If an error happens **before** Scenario starts or a fixture is created before Scenario registers cleanup, add fallback cleanup such as `@AfterEach` or DB reset.

## 12. Common Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Test passes even when only one of two events arrived. | Used `andWaitForEventOfType(A.class).toArrive()` alone. | Wait for a composite condition requiring A **and** B. |
| Test creates two records for the same order. | Called `scenario.publish(input)` twice to wait for two different events. | Publish input once; use a multi-event observer. |
| Code fails to compile when chaining two `andWaitForEventOfType` calls. | `EventResult` has no overload to add a second event expectation. | Use `PublishedEvents` + `andWaitForStateChange`, or state + `andVerifyEvents`. |
| Test picks up an event from another order. | Did not filter by `orderId` on every event type. | Apply correlation ID matchers to **every** event type. |
| Test completes before both events arrive. | Supplier returns a non-`null` DTO without a predicate. | Add `Seen::complete` or a boolean predicate. |
| Final event arrives while another branch is still unfinished. | "Completed" milestone emitted before all branches finished. | Design a true barrier or aggregate completion state. |
| Test waits for both events yet assumes ordering. | Predicate only checks set membership. | Verify causality and business state separately. |
| Count assertion passes yet extra events arrive later. | Retries or async publications keep running. | Verify durable idempotency and add retry tests. |
| Passes locally, times out in CI. | Differences in executor, DB, or listener latency; timeout too short. | Pick reasoned timeouts; investigate handler errors. |
| Test receives event yet DB lacks row. | Event emitted before listener commit. | Poll DB query after commit. |
| Listener never runs in test. | `@ApplicationModuleTest` boots only the current module. | Place test in receiving module or widen bootstrap properly. |

## 13. Architectural Verification and the CI Quality Gate

A good Spring Modulith test suite must include **structural checks** alongside event-flow tests.

Example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesDependencies() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

Replace `Application.class` with your project's Spring Boot application class. `ApplicationModules.verify()` checks cyclic dependencies, non-public package accesses, and declared module rules. It does not verify that `StockReserved` or `ShipmentRequested` were published.

Conversely, `FulfillmentMultipleEventsTests` only verifies **event publication behavior**. It does not protect the architecture against `fulfillment` importing internal class `com.acme.order.internal.*`.

### What the CI Quality Gate Should Require

- `ApplicationModules.verify()` test passes.
- `@ApplicationModuleTest` for multi-event branches passes using **one stimulus**.
- Every required event has a **matching correlation ID matcher** and contract payload assertions.
- Wait conditions have finite deadlines, with no fixed `Thread.sleep`.
- DB fixtures and cleanup are reliable when persistence is involved.
- If retries/idempotency exist, dedicated tests cover final state and duplicate constraints.
- For Kafka/RabbitMQ or external systems, integration tests run at the real boundary rather than inferring from internal Spring application events.

Run tests in the pipeline using your project's build tool (e.g. `./mvnw test` or `./gradlew test`). The build must fail if architectural checks or required scenarios fail.

### Checklist Before Accepting the Test

- [ ] Clearly listed all required events A, B, C and the business meaning of each type.
- [ ] Created **only one** stimulus for the flow under test.
- [ ] Used unique correlation IDs and matchers on **each** event type.
- [ ] Used a composite wait condition, a reliable terminal milestone, or completed durable state.
- [ ] If the supplier returns a DTO/record, provided an explicit completion predicate.
- [ ] Concluded only at the level actually verified: **co-occurrence**, **count**, or **ordering**.
- [ ] Accounted for transactions, async listeners, and commit timing.
- [ ] Configured timeouts, cleanup, and parallel-execution independence in CI.
- [ ] Maintained a separate `ApplicationModules.verify()` test.

## 14. Practice Exercises

Using `OrderPlaced` → `StockReserved` and `ShipmentRequested` from section 3:

1. **Wrong approach:** Write two tests calling `scenario.publish(new OrderPlaced(...))` separately to wait for A and B one after another. Explain why this does not prove both came from one flow, and the risks if the module is not idempotent.
2. **Waiting for an event set:** Create record `Seen(boolean stock, boolean shipment)`. Use `PublishedEvents` and `andWaitForStateChange(..., Seen::complete)` so the test passes only when both events share the right `orderId`.
3. **Events arriving out of order:** Modify the listener so `ShipmentRequested` is published before `StockReserved`. Should the set-waiting test fail if business rules do not require ordering?
4. **Wrong payload:** Change carrier from `STANDARD` to `EXPRESS`. Add assertions to catch the payload error instead of waiting only for the type.
5. **Final milestone:** Append `FulfillmentCompleted` after both events. Wait for the milestone, then assert the two prior events. If the two branches run on two independent threads, how must the milestone design change?
6. **Cardinality:** Have the handler publish `StockReserved` twice. Why does `hasNext()` still return true? Add a count check and explain the limitation of a point-in-time assertion.
7. **Two events of the same class:** One order generates two `PackageLabeled` events with `packageId = P1` and `P2`. Write a predicate waiting until the set of package IDs contains both.
8. **DB commit:** If the listener emits both events before committing `fulfillment_status = COMPLETED`, how do you verify the DB finished? Where does `andVerifyEvents` go?
9. **Module boundaries:** If `fulfillment` directly uses `com.acme.order.internal.OrderRepositoryImpl`, which test catches the violation even if both events appear properly?
10. **CI:** Tests frequently time out when run in parallel. Propose at least three diagnostic steps covering correlation IDs, executors, transactions, and fixtures.

**Guidance:** (1) single stimulus; (2) composite boolean with predicate; (3) should not fail if contract does not mandate order; (4) assert carrier on the matching-ID event; (5) completed must be emitted only after collecting all branch results; (6) assert size and idempotency; (7) set of IDs; (8) `andWaitForStateChange` + `andVerifyEvents`; (9) `ApplicationModules.verify()`; (10) isolate IDs/DB, inspect timeouts and listener errors.

## References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `Scenario`, stimuli, event/state waiting, and timeouts.
- [Spring Modulith — Scenario.When API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.html): `andWaitForEventOfType`, `andWaitForStateChange`, `andWaitAtMost`, and cleanup.
- [Spring Modulith — Scenario.When.EventResult API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.EventResult.html): matchers and terminal operations for waiting on events.
- [Spring Modulith — Scenario.When.StateChangeResult API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.StateChangeResult.html): `andVerify`, `andVerifyEvents`, and `andExpect`.
- [Spring Modulith — PublishedEvents API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.html): reading recorded events in tests.
- [Spring Modulith — PublishedEvents.TypedPublishedEvents API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.TypedPublishedEvents.html): `ofType`, `matching`, and `Iterable`.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): inter-module communication via events and `@ApplicationModuleListener`.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): verifying dependency boundaries with `ApplicationModules.verify()`.
