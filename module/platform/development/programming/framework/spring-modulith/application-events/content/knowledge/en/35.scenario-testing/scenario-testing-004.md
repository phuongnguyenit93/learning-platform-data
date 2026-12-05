# Expect event

In a Spring Modulith application, a single business operation can publish an application event and trigger synchronous or asynchronous listeners in other modules. When testing this flow, simply calling a service and immediately querying a repository is often insufficient: the listener may not have finished running, the event may only be published after the transaction commits, or another event may be the actual signal that the workflow has completed.

Spring Modulith provides the Scenario API to declare a stimulus and an expected outcome. With an event expectation, the test triggers the system by publishing an event or invoking a component, waits for an event of the expected type to appear, filters for the right event, and then verifies its payload. This API enables event-driven integration testing without manually managing latches, polling loops, or sleeps.

This article focuses on using Expect event in Scenario: choosing a stimulus, waiting for events, matching, verifying payloads, asserting that events are not published, managing timeouts and cleanup, while clarifying what is proven and what still requires separate tests.

## 1. What is Expect event?

Expect event is an expectation that after a test triggers an action, the application will publish an application event satisfying the declared criteria.

A Scenario has four parts:

1. **Stimulus:** the starting action, such as publishing OrderPlaced or calling OrderManagement.placeOrder.
2. **Execution customization:** options for configuring wait durations or execution behavior.
3. **Expected outcome:** the event type expected to appear and a predicate to select the matching event.
4. **Verification:** assertions on the received event or the stimulus result.

High-level flow:

~~~text
Test
  |
  | stimulus: invoke service or publish event
  v
Application module
  |
  | commit transaction
  v
Transactional event listeners
  |
  | publish resulting event
  v
Scenario observes event
  |
  | matching predicate succeeds
  v
Assertions on event
~~~

Scenario waits for the event to appear until the predicate matches or the timeout expires. As a result, the test can coordinate with asynchronous listeners without guessing when they finish.

Expect event verifies that an application event is published inside the Spring ApplicationContext. It does not by itself prove that a message was acknowledged by a broker or successfully processed by an external consumer.

## 2. Preparing tests with Spring Modulith

To use Scenario in module integration tests, add the Spring Modulith test starter with test scope and place the test class in the module's package or a subpackage.

~~~xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

Manage dependency versions through the Spring Modulith BOM or your project's version management so that artifacts stay compatible.

The test class uses `@ApplicationModuleTest`:

~~~java
package example.order;

import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderScenarioTests {
    // Scenario test cases
}
~~~

Scenario is supplied by Spring Modulith as a JUnit test method parameter:

~~~java
@Test
void publishesOrderPlaced(Scenario scenario) {
    // Declare stimulus and event expectation
}
~~~

Place the test in the proper module package so the bootstrap scope reflects the boundary under test. If the module needs beans from dependent modules, pick the appropriate bootstrap mode or replace external module dependencies with test doubles when the goal is testing only the current module.

Package names, dependencies, and bootstrap modes in the examples should be adapted to your actual application structure.

## 3. Choosing the right stimulus

Scenario supports two common ways to start: publishing an application event directly or stimulating a module component.

### 3.1. Publishing an event directly

Use `scenario.publish` when the goal is testing how a listener reacts to an input event:

~~~java
scenario.publish(new OrderPlaced(
        eventId,
        orderId,
        customerId
))
.andWaitForEventOfType(InventoryReserved.class)
.matching(event -> event.orderId().equals(orderId))
.toArriveAndVerify(event -> {
    assertThat(event.orderId()).isEqualTo(orderId);
});
~~~

This approach fits when the test focuses on downstream handling: listeners, process managers, or event-receiving modules.

### 3.2. Calling a component with stimulate

Use `scenario.stimulate` when testing the path from an application service to a published event:

~~~java
scenario.stimulate(() -> orderManagement.placeOrder(command))
.andWaitForEventOfType(OrderPlaced.class)
.matching(event -> event.orderId().equals(expectedOrderId))
.toArriveAndVerify(event -> {
    assertThat(event.customerId()).isEqualTo(command.customerId());
});
~~~

The stimulus can be a `Runnable` or a `Supplier`. Use a `Supplier` when you need to capture the return value of the call to verify alongside the event:

~~~java
scenario.stimulate(() -> orderManagement.placeOrder(command))
.andWaitForEventOfType(OrderPlaced.class)
.matching(event -> event.orderId().equals(expectedOrderId))
.toArriveAndVerify((event, orderId) -> {
    assertThat(event.orderId()).isEqualTo(orderId);
});
~~~

In this example, the callback receives both the matched event and the return value from the stimulus. This is a clean way to prove the event carries the exact identifier newly created by the service.

### 3.3. Which one should you choose?

| Test objective | Appropriate stimulus |
|---|---|
| Verify a service emits an event after a business operation | stimulate |
| Verify a listener reacts to an input event | publish |
| Verify the resulting event carries exact data returned by the service | stimulate with Supplier |
| Test an event chain starting from an application event | publish |
| Test a public component of a module | stimulate |

Do not use direct `publish` as a substitute for publisher tests if the goal is proving the application service actually emits the event. Conversely, avoid invoking an entire complex use case when the test only needs to isolate listener behavior.

## 4. Waiting for an event by type

`andWaitForEventOfType` declares the event type to wait for:

~~~java
scenario.publish(new OrderPlaced(eventId, orderId, customerId))
    .andWaitForEventOfType(InventoryReserved.class)
    .toArrive();
~~~

Scenario completes only when an event of the requested type is observed or the wait timeout expires. When payload verification is unnecessary in that test, `toArrive` serves as a simple terminal operation.

Waiting by type alone works when only one event of that type can occur within the stimulus scope. In systems with multiple orders or parallel tests, pair it with a predicate to avoid matching an event from another flow.

The event type should be the actual event class published in the application context. If a listener sends an integration DTO to a broker without publishing a corresponding application event, Scenario cannot automatically treat a broker message as an application event.

## 5. Filtering events with matching

An event type may be published multiple times. `matching` accepts a `Predicate` to select only the event that meets the condition.

~~~java
scenario.publish(new OrderPlaced(eventId, orderId, customerId))
    .andWaitForEventOfType(InventoryReserved.class)
    .matching(event ->
            event.orderId().equals(orderId)
            && event.reservationId() != null
    )
    .toArriveAndVerify(event -> {
        assertThat(event.reservationId()).isNotNull();
    });
~~~

The predicate should use stable identifiers such as `orderId`, `aggregateId`, `eventId`, or `correlationId`. Avoid filtering solely on timestamps or a field that could collide across tests.

`matching` does not replace the final assertion. The predicate answers which event counts as the expected result; `toArriveAndVerify` validates the event's contents once a matching event is found.

A clean separation of responsibilities:

- matching: select the right event.
- toArriveAndVerify: check payload and invariants.
- timeout: bound the waiting duration.
- cleanup: remove data created by the stimulus.

If the predicate is too broad, Scenario may complete on an event belonging to a different test. If the predicate is too narrow, a valid event may be published yet never matched, causing the test to time out.

## 6. Verifying the received event

`toArriveAndVerify` accepts a `Consumer` of the event. This is where assertions on data and business rules belong.

~~~java
scenario.stimulate(() -> orderManagement.placeOrder(command))
    .andWaitForEventOfType(OrderPlaced.class)
    .matching(event -> event.orderId().equals(expectedOrderId))
    .toArriveAndVerify(event -> {
        assertThat(event.orderId()).isEqualTo(expectedOrderId);
        assertThat(event.customerId()).isEqualTo(command.customerId());
        assertThat(event.lines()).hasSize(2);
        assertThat(event.total()).isEqualByComparingTo("125.00");
    });
~~~

If the stimulus returns a value, the `BiConsumer` overload lets you assert against both the event and that result:

~~~java
scenario.stimulate(() -> orderManagement.placeOrder(command))
    .andWaitForEventOfType(OrderPlaced.class)
    .matching(event -> event.orderId().equals(expectedOrderId))
    .toArriveAndVerify((event, result) -> {
        assertThat(event.orderId()).isEqualTo(result);
    });
~~~

If you only need to confirm the event arrived, use `toArrive`. For deeper assertions, use `toArriveAndVerify` or the `toArriveAndAssert` variants when you want the `PublishedEventsAssert` assertion API.

Do not cram business assertions into the predicate. Predicates should stay readable, stable, and narrow enough just to select the right event; detailed assertions belong inside the verification callback.

## 7. Setting timeouts for event expectations

Asynchronous listeners may finish after a short delay. Scenario waits using the default timeout or a customized one.

You can configure a timeout for an individual test:

~~~java
scenario.stimulate(() -> orderManagement.placeOrder(command))
    .customize(conditionFactory ->
            conditionFactory.atMost(Duration.ofSeconds(3)))
    .andWaitForEventOfType(OrderPlaced.class)
    .matching(event -> event.orderId().equals(expectedOrderId))
    .toArriveAndVerify(event -> {
        assertThat(event.orderId()).isEqualTo(expectedOrderId);
    });
~~~

The timeout must be sufficient for normal async processing in the test environment while remaining finite so failing tests report back within a diagnosable timeframe.

Do not set massive timeouts to mask a hung listener or a saturated executor. When a test times out, inspect publisher/listener logs, exceptions, transactions, and publication registry state before loosening the wait window.

If multiple tests share the same default timeout, you can register a `ScenarioCustomizer` to standardize wait conditions across the test class. Change the global timeout only for shared reasons; special flows should set timeouts on their respective tests.

## 8. Expecting an event not to arrive

Some business rules require that an event must not appear. For instance, an order rejected due to insufficient stock must not publish `PaymentRequested`.

You can use `notToArrive`:

~~~java
scenario.publish(new OrderPlaced(eventId, orderId, customerId))
    .andWaitAtMost(Duration.ofMillis(500))
    .forEventOfType(PaymentRequested.class)
    .matching(event -> event.orderId().equals(orderId))
    .notToArrive();
~~~

Because absence cannot be proven instantaneously, Scenario must wait for the entire configured duration. If a matching event appears during that window, the test fails immediately.

Use `notToArrive` for meaningful negative rules. Do not overuse it for every secondary event since each such test must wait out the full timeout. If the final state is directly observable and expresses the invariant better, use `andWaitForStateChange`.

For example, when a payment is declined, you can verify that `PaymentRequested` never arrives and that the order state transitions to `PAYMENT_REJECTED`. The two assertions verify different aspects; choose based on the test's requirements.

## 9. Waiting for a state change instead of an event

Not every listener emits a resulting event. Some listeners only update a projection or internal state. In such cases, Scenario can wait for a state change by invoking a state-reading component.

~~~java
scenario.publish(new OrderPlaced(eventId, orderId, customerId))
    .andWaitForStateChange(() -> inventory.findReservation(orderId))
    .andVerify(reservation -> {
        assertThat(reservation).isPresent();
        assertThat(reservation.get().orderId()).isEqualTo(orderId);
    });
~~~

By default, Scenario treats a non-null value, a present `Optional`, or boolean `true` as a signal of a state change. If the state requires a more specific condition, use the overload taking a `Predicate`:

~~~java
scenario.publish(new OrderPlaced(eventId, orderId, customerId))
    .andWaitForStateChange(
            () -> orderQueries.findStatus(orderId),
            status -> status.filter(value -> value == OrderStatus.CONFIRMED)
                            .isPresent()
    )
    .andVerify(status -> {
        assertThat(status).contains(OrderStatus.CONFIRMED);
    });
~~~

Use state change when the read state is the module's key contract. Use expect event when the published event itself is the outcome to verify or the communication contract between modules.

## 10. Transaction boundaries and AFTER_COMMIT

An important property of Scenario is that the stimulus executes inside a transaction callback to ensure events are published and transactional event listeners have an opportunity to run in the commit phase. Scenario opens a new transaction for the stimulus, even if the test method already has an active transaction.

This means data written by the stimulus does not automatically roll back with the test method's transaction. Data must be cleaned up after each scenario via a cleanup callback or an appropriate test fixture mechanism.

Example:

~~~java
scenario.stimulate(() -> orderManagement.placeOrder(command))
    .andCleanup(orderId -> orderRepository.deleteById(orderId))
    .andWaitForEventOfType(OrderPlaced.class)
    .matching(event -> event.orderId().equals(expectedOrderId))
    .toArrive();
~~~

`andCleanup` is invoked when the scenario finishes, regardless of whether the expectation succeeded or failed. If the stimulus returns an ID, the `Consumer` overload lets you use that ID to delete data. If you don't need the stimulus result, use a `Runnable` cleanup.

Cleanup must respect data dependency order and avoid deleting data shared across tests. For side effects outside the database such as a message broker or external mock service, clean up queues, mock servers, or dedicated test resources according to the test lifecycle.

Do not assume `@Transactional` on the test method will roll back every change created by Scenario. Understand the transaction boundary and clean up fixtures proactively.

## 11. Testing event chains across modules

An event can trigger a listener in another module, which in turn emits a subsequent event. Scenario is well-suited for verifying an outcome at the end of a chain.

Example:

~~~java
scenario.publish(new OrderPlaced(eventId, orderId, customerId))
    .andWaitForEventOfType(InventoryReserved.class)
    .matching(event -> event.orderId().equals(orderId))
    .toArriveAndVerify(event -> {
        assertThat(event.reservationId()).isNotNull();
    });
~~~

The test above proves that the input event led to `InventoryReserved` being published. If you also want to verify that the Payment module emits `PaymentRequested`, you can write a dedicated scenario with the appropriate stimulus and expectation, or use `PublishedEvents` assertions to inspect the set of recorded events.

A single Scenario expectation does not by itself prove the entire event chain has finished. `InventoryReserved` may be published before a downstream listener finishes processing. When the outcome under verification is the final state, wait for the final event or use a state change on the module owning that state.

When testing multiple modules, pick an `@ApplicationModuleTest` bootstrap mode that brings the relevant modules into the context. `STANDALONE` fits an isolated module; `DIRECT_DEPENDENCIES` or `ALL_DEPENDENCIES` fits tests requiring actual dependent modules. Avoid booting the whole application just to make a test pass if doing so hides unwanted coupling.

## 12. Event identity and avoiding false matches

Tests running in parallel may publish the same event type. Waiting solely by type can cause a test to pick up an event produced by another scenario.

Use unique IDs per test:

~~~java
UUID orderId = UUID.randomUUID();
UUID eventId = UUID.randomUUID();

scenario.publish(new OrderPlaced(eventId, orderId, customerId))
    .andWaitForEventOfType(InventoryReserved.class)
    .matching(event ->
            event.orderId().equals(orderId)
            && event.eventId() != null
    )
    .toArriveAndVerify(event -> {
        assertThat(event.orderId()).isEqualTo(orderId);
    });
~~~

If the event contract includes `correlationId`, you can filter all events belonging to the same flow by `correlationId`. An event ID identifies one event; a correlation ID links multiple events within a workflow. Never use timestamps as unique identifiers.

Do not use static mutable state to share IDs or results across test methods. Test data must stay isolated for parallel execution and easy reproduction on failure.

## 13. Expect event and verifying multiple events

Scenario focuses on a single expected outcome as its completion condition. When you need to check multiple events published during the same stimulus, combine it with the `PublishedEvents` assertion API provided by Spring Modulith for tests.

Conceptual example:

~~~java
scenario.stimulate(() -> orderManagement.placeOrder(command))
    .andWaitForEventOfType(OrderPlaced.class)
    .matching(event -> event.orderId().equals(orderId))
    .toArriveAndAssert(publishedEvent -> {
        // Verify properties of the recorded event
    });
~~~

`toArriveAndAssert` provides access to `PublishedEventsAssert` to verify published events. When you need to check multiple event types, counts, or relationships among events, use the appropriate assertion API and filter by the scenario's identifiers.

Do not infer a global ordering merely from multiple events appearing together. If ordering is a business contract, verify sequence/version fields or explicit transition states.

## 14. Distinguishing application events from broker messages

Scenario tracks application events inside the Spring ApplicationContext. It is well-suited for testing internal publishers/listeners and modules communicating through application events.

If an adapter translates an event to RabbitMQ, Kafka, or another message broker, expect event in Scenario does not prove:

- The broker received the message.
- Publisher confirms succeeded.
- Routing keys delivered the message to the right queue/partition.
- An external consumer processed and acknowledged it.
- Another service's side effects committed.

Those behaviors require adapter and broker integration tests, or consumer contract tests. You can unit-test the mapper from application event to integration message separately, then use broker tests to verify headers, routing, acknowledgements, and redelivery.

Preserving this boundary keeps test conclusions accurate: Scenario verifies application events; broker integration tests verify message delivery over transport.

## 15. Common pitfalls when using Expect event

**Waiting only by event type.** Multiple tests may emit the same type. Add a matching predicate on `orderId`, `eventId`, or `correlationId`.

**Putting too much logic into the predicate.** Tests become hard to read and valid events might fail to match. Use predicates to pick the event, and callbacks to assert payload.

**Not configuring a timeout.** Tests may wait too long or rely on unsuitable defaults. Set a finite timeout aligned with reasonable processing time.

**Using sleep to wait for listeners.** Sleeps do not prove a condition occurred and slow down tests. Use Scenario expectations.

**Forgetting transaction commits.** Transactional listeners will not run if the stimulus does not go through a committed transaction as expected. Use Scenario stimulus to exercise the right boundary.

**Assuming data rolls back with the test.** Scenario opens its own transaction for the stimulus. Use `andCleanup` or fixture cleanup.

**Using expect event to prove side effects completed.** A resulting event may be published before downstream listeners finish. Wait for the final event or required state change.

**Conflating application events and broker messages.** Scenario does not verify broker publisher confirms or consumer acknowledgements. Write separate broker integration tests.

**Using `notToArrive` with a long timeout.** Negative tests must wait out the full window. Use it only when absence is a contract requirement worth verifying.

**Failing to isolate test data.** Events from other tests may satisfy the predicate. Use unique IDs and independent cleanup.

## 16. Expect event test design checklist

Before finalizing a test, verify the following questions:

1. Should the stimulus be publishing an event directly or calling a public component?
2. Is the test verifying a publisher, a listener, or an inter-module event chain?
3. Is the waited-for event type the true outcome of the stimulus?
4. Does the predicate filter by a unique ID to avoid matching another test's event?
5. Do assertions check key fields and business invariants?
6. Is the timeout finite and appropriate for asynchronous processing?
7. Does the stimulus transaction commit so transactional listeners run?
8. Is data created in the separate transaction properly cleaned up?
9. If verifying final state, is state change a better fit than an intermediate event?
10. If the event crosses a broker, are there separate transport integration tests?

A good test reads like a sentence: trigger the action, wait for the event with the right identifier, and verify the published data. When Scenario is used as intended, Spring Modulith event-driven tests become deterministic, less timing-sensitive, and focused on inter-module contracts.

## 17. References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Scenario API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html)
- [Spring Modulith — Scenario.When API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.html)
- [Spring Modulith — Scenario.When.EventResult API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.EventResult.html)

APIs may change across Spring Modulith versions. Always follow the BOM and documentation matching the version managed by your project.
