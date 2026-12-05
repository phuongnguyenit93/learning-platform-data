# Scenario API

*Scenario-based application event flow testing with Spring Modulith*

In a Spring Modulith application, a single business operation can publish application events, trigger multiple listeners, and mutate data in other modules. Testing individual methods in isolation is not enough to prove that the entire collaborative flow works properly. The **Scenario API** provides a way to describe a scenario in terms of a triggering action and an expected outcome to wait for, making it possible to test event flows within the Spring context without manually managing threads, latches, or `Thread.sleep`.

A scenario typically starts by publishing an event or invoking a business action, then waiting for another event to arrive or a read model to transition to an expected state. This style makes cause-and-effect clear: when `OrderCompleted` occurs, the billing module must publish `InvoiceCreated` or update the invoice status.

## 1. What problem does the Scenario API solve?

Asynchronous listeners typically run after the publisher's transaction commits. A test that calls `publishEvent()` and immediately reads the database may execute before the listener runs. If `Thread.sleep` is used, the test only guesses that the listener had enough time to run; on slow machines or under heavy CI load, results easily become flaky.

The Scenario API helps tests clearly express:

- **Stimulus:** the action that starts the scenario, such as publishing `OrderPlaced` or invoking the complete-order use case.
- **Expected event:** the event type expected to appear after the stimulus.
- **Expected state:** the read model or aggregate state that must be reached.
- **Verification:** the assertion conditions on the event or state once the wait condition is satisfied.

Instead of waiting for a fixed duration, the test waits for a meaningful condition. If the condition does not occur within the allowed time, the test fails with clearer context.

## 2. Preparing the Spring Modulith test context

The Scenario API is provided in Spring Modulith's test support. Module tests typically use `@ApplicationModuleTest` to bootstrap the Spring context scoped to the module and inject `Scenario`.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class BillingScenarioTests {

    @Autowired
    Scenario scenario;
}
```

`@ApplicationModuleTest` scopes the context to the module under test and its configured test dependencies. Depending on the bootstrap mode, the context can include only the current module, its direct dependencies, or the entire application. The Scenario API does not replace choosing the right context scope; the test still needs the required beans, repositories, and adapters.

Ensure the project has a test support dependency compatible with the version of Spring Modulith in use. Do not mix different versions of the test API and the runtime.

## 3. Triggering a scenario by publishing an event

If the goal is to verify how a listener reacts to a specific application event, you can use `scenario.publish(...)` to publish the event as the stimulus.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class InventoryScenarioTests {

    @Autowired
    Scenario scenario;

    @Test
    void publishesInventoryReservedAfterOrderPlaced() {
        UUID orderId = UUID.randomUUID();
        UUID productId = UUID.randomUUID();
        var event = new OrderPlaced(
            UUID.randomUUID(), orderId, productId, 2, Instant.now()
        );

        scenario.publish(event)
            .andWaitForEventOfType(InventoryReserved.class)
            .toArriveAndVerify(reserved -> {
                assertThat(reserved.orderId()).isEqualTo(orderId);
                assertThat(reserved.productId()).isEqualTo(productId);
                assertThat(reserved.quantity()).isEqualTo(2);
            });
    }
}
```

The example illustrates a module receiving `OrderPlaced`, processing inventory, and publishing `InventoryReserved`. The event records and listeners are part of the application. Scenario waits for the outgoing event and runs the assertion block only when that event arrives.

The expected event type should be specific and meaningful. If an event type is published by multiple flows, assertions should check the event ID, aggregate ID, or correlation ID to confirm the right scenario and prevent the test from accidentally picking up events created by other data.

## 4. Triggering a real use case with stimulus

When you want to test starting from business behavior rather than publishing an event directly, use `scenario.stimulate(...)` to execute the application action, then wait for the resulting event.

```java
@ApplicationModuleTest
class OrderCompletionScenarioTests {

    @Autowired
    Scenario scenario;

    @Autowired
    CompleteOrder completeOrder;

    @Test
    void completingOrderPublishesOrderCompleted() {
        UUID orderId = createOpenOrder();

        scenario.stimulate(() -> completeOrder.complete(orderId))
            .andWaitForEventOfType(OrderCompleted.class)
            .toArriveAndVerify(event -> {
                assertThat(event.orderId()).isEqualTo(orderId);
                assertThat(event.eventId()).isNotNull();
            });
    }
}
```

`stimulate` preserves the full path of the use case: validation, transaction, aggregate changes, and event publication are all executed through Spring beans. This approach is appropriate when verifying that a business action actually produces an event conforming to the contract.

If a test only needs to verify how a listener handles an existing event, `publish` is more concise. If you need to test the producer, transaction, and listener in the same scenario, triggering the use case is closer to real application behavior.

## 5. Waiting for read model changes

Not every listener publishes an outgoing event. Many listeners simply update a projection or read model. Scenario can wait for a supplier to return a new state and then verify that value:

```java
@ApplicationModuleTest
class BillingProjectionScenarioTests {

    @Autowired
    Scenario scenario;

    @Autowired
    InvoiceRepository invoices;

    @Test
    void createsInvoiceWhenOrderIsCompleted() {
        UUID orderId = UUID.randomUUID();
        var event = new OrderCompleted(
            UUID.randomUUID(), orderId, Instant.now()
        );

        scenario.publish(event)
            .andWaitForStateChange(() -> invoices.findByOrderId(orderId))
            .andVerify(invoice -> {
                assertThat(invoice).isPresent();
                assertThat(invoice.orElseThrow().getOrderId()).isEqualTo(orderId);
            });
    }
}
```

`andWaitForStateChange` is suitable when the test has an observable state that changes after the listener runs. The supplier should read state from the appropriate data source and produce no side effects. The verification block checks the final result once Scenario observes the change.

If the initial state already satisfies the condition or the test uses leftover data from a previous run, the scenario may fail to reflect the true cause. Generate dedicated IDs per test, establish a clear initial state, and verify that the data does not yet exist before the stimulus when that matters.

## 6. Waiting for outgoing events and verifying contracts

An outgoing event does not just need to appear; its payload must accurately reflect the source event. Assertions should check the contract fields:

- ID of the aggregate or business entity.
- Event ID and correlation ID if specified by the contract.
- Transformed values, quantities, or statuses.
- Timestamp and schema version according to convention.
- No internal data or sensitive information leaked outside the contract.

Avoid assertions that only check whether the event is non-`null`. An event with the wrong order ID can still arrive on time while causing a business bug. Likewise, avoid comparing the entire object if it contains unstable timestamps or metadata; verify the meaningful properties instead.

## 7. Testing asynchronous listeners and after-commit processing

`@ApplicationModuleListener` is commonly used for asynchronous listeners running in a separate transaction after the publisher's transaction commits. Therefore, tests need to wait for the final outcome rather than assuming the listener runs immediately on the publishing thread.

The Scenario API helps wait for outgoing events or read model state changes. This is especially useful when a listener calls a repository, updates a projection, or publishes a follow-up event. Tests still need to configure executors, transaction managers, and persistence close to the real application if those components affect the outcome.

When testing after-commit behavior, avoid wrapping the test in an auto-rolling-back transaction if that prevents the publisher's transaction from actually committing. Call the use case through a Spring bean so the transaction proxy takes effect. If a test needs to verify rollback behavior, create a separate scenario confirming that the event is not published from an uncommitted transaction.

## 8. Choosing wait durations and handling timeouts

The Scenario API waits for asynchronous conditions within a finite duration. The wait time must be sufficient for the test environment without being so long that it masks a hung listener.

When a scenario times out, investigate in order:

1. Was the stimulus actually invoked?
2. Did the publisher transaction commit?
3. Was the event published and was the listener registered in the context?
4. Did the listener fail, get rejected by the executor, or block waiting on a dependency?
5. Is the state-observing supplier reading from the right database or projection?
6. Is the test using the right module bootstrap mode and dependencies?

Do not increase timeouts indefinitely just to make a test green. Long timeouts can hide deadlocks, misconfigurations, or unavailable dependencies. If the CI environment is slower than a developer machine, pick a reasonable limit and document the real cause.

## 9. Isolating data between scenarios

Scenario tests often execute asynchronously, so shared data can cause a test to pick up an event or state from another scenario. You should:

- Generate unique UUIDs for aggregates, events, and correlations per test.
- Prepare initial data in a clear fixture.
- Avoid depending on test execution order.
- Clean up data using transactions or cleanup mechanisms suited to the test context.
- Avoid sharing queues/topics across parallel tests if leftover messages may remain.
- If tests use a real database, clearly define how data is reset without affecting other tests.

When multiple tests share a Spring context, singleton beans and executors persist across test methods. Do not store scenario state in static variables or shared mutable singletons without an isolation mechanism.

## 10. Testing multi-step event flows

A business operation can trigger a chain of events across multiple modules. For example:

```mermaid
flowchart TD
    A[CompleteOrder use case] --> B[OrderCompleted]
    B --> C[Billing listener]
    C --> D[InvoiceCreated]
    B --> E[Inventory listener]
    E --> F[InventoryReleased]
    D --> G[Reporting projection]
    F --> G
```

A scenario can verify a downstream event or the final state of a projection. You should not force every test to wait on the entire system if the goal is only to test a single module boundary. Splitting scenarios by meaningful behavior keeps tests fast and localizes failures to the right module.

With multiple independent listeners, keep separate tests for each important outcome and a few high-level integration tests for collaborative flows. Avoid a single giant test that depends on every module, since a failure in one consumer can cause all other assertions to fail at once.

## 11. Combining Scenario with event recording and publication registry

Scenario focuses on the stimulus and the outcome to wait for. When you need to inspect the list of events published during a test segment, you can combine it with Spring Test's application event recording mechanism, such as `@RecordApplicationEvents` and `ApplicationEvents`, depending on the type of assertion required.

The event publication registry answers whether a publication to a listener has completed or remains incomplete. When testing failures and recovery, verify registry state using the API supported by your Spring Modulith version rather than inferring it solely from the appearance of an outgoing event.

The three tools serve different purposes:

| Tool | Focus |
|---|---|
| Scenario API | Triggering an action and waiting for resulting events/state |
| Event recording | Observing application events published during a test |
| Event Publication Registry | Tracking delivery status of publications to transactional listeners or externalization targets |

Do not use event recording as a substitute for verifying side effects in the database. Likewise, do not treat a completed publication registry entry as proof that an external consumer has finished processing the business logic; the registry typically tracks delivery to the adapter/target on the producer side.

## 12. Distinguishing Scenario API from broker end-to-end tests

The Scenario API tests application event flows inside the Spring application context. It is suited for verifying use cases, listeners, outgoing events, and read models within application boundaries. It does not start RabbitMQ/Kafka on its own, nor does it verify exchanges/queues/topics/bindings, publisher confirms, consumer groups, or network failures.

If an event is annotated with `@Externalized`, Scenario can be used to confirm that the stimulus produces the event/publication matching the contract within the context. To prove that the message actually reaches the broker and is received by an independent consumer, a separate broker integration test is required, usually using Testcontainers or a compatible broker environment.

The two test layers complement each other:

- Scenario tests verify module behavior and internal event chains.
- Broker integration tests verify serialization, target mapping, routing, durability, acknowledgement, retries, and real consumers.

Maintaining this boundary prevents tests from drawing conclusions beyond what they actually verify.

## 13. Testing errors and non-publishing branches

Beyond happy paths, you should test conditions where no event must be published or where a listener cannot complete:

- Invalid commands must fail before any business event is published.
- Transaction rollbacks must not leave behind events representing uncommitted changes.
- Failing listeners must not leave a read model in a half-baked state if data and transactions are meant to be atomic.
- Duplicate events must not duplicate side effects thanks to idempotency.
- Out-of-order events must be handled according to sequence/version or projection policy.
- Unavailable dependencies must produce an observable and recoverable error state.

The Scenario API is suited for waiting on positive outcomes such as outgoing events or state changes. When expecting "no event", use an appropriate observation mechanism and time window, while avoiding a wait so short that the test draws a negative conclusion before the listener could actually run. Event recording or publication registry assertions can be added depending on the behavior under verification.

## 14. Organizing tests and naming scenarios

Test names should describe the business behavior and outcome, such as `publishesInvoiceCreatedWhenOrderCompletes` or `updatesInventoryProjectionAfterOrderPlaced`. Avoid generic names like `scenarioWorks` or `testEvent`.

A readable test structure:

1. Prepare the aggregate, fixture, and initial state.
2. Define the stimulus: `publish(event)` or `stimulate(() -> useCase.execute(...))`.
3. Wait for the event or state to verify.
4. Assert contract fields and business state.
5. Clean up data if persistence is not automatically reset.

Keep a single scenario focused on one primary behavior. When testing multiple independent listeners, split tests per listener so failures are easy to pinpoint; use higher-level tests for a few key cross-module flows.

## 15. Common pitfalls when using the Scenario API

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Scenario times out even though event is published | Listener missing from context, executor not running, or wrong expected event type | Check module bootstrap, listener registration, and event contract |
| Test reads state too early | Asserting immediately after stimulus instead of waiting for state change | Use `andWaitForStateChange` with an appropriate supplier |
| Test receives event from another scenario | Fixed IDs or shared data/queues | Use unique UUIDs and isolate fixtures |
| Test passes with mocks but fails with broker | Actual routing, serialization, or acknowledgement not tested | Add broker integration tests |
| After-commit test does not trigger | Test transaction auto-rolls back or call bypasses proxy | Use real transaction boundaries and Spring-managed beans |
| Increasing timeout still fails | Listener fails or dependency unavailable | Inspect logs, publication state, and traces instead of just increasing timeout |

## 16. Key takeaways

- The Scenario API describes a stimulus and the expected event/state outcome to wait for in a Spring Modulith test context.
- `scenario.publish(event)` fits testing how listeners react to an event; `scenario.stimulate(...)` fits invoking a real use case.
- `andWaitForEventOfType(...).toArriveAndVerify(...)` waits for an outgoing event and verifies its payload.
- `andWaitForStateChange(...).andVerify(...)` waits for a read model or observable state to change.
- Use `@ApplicationModuleTest` to control context scope and maintain proper transaction boundaries.
- Scenario does not replace broker end-to-end tests; RabbitMQ/Kafka routing and transport require separate integration tests.
- Combine Scenario with event recording and the publication registry when different aspects need verification.
- Use isolated data, finite timeouts, and meaningful wait conditions to avoid flaky tests.

When scenarios are written around business behavior, wait for the right event or final state, and keep an appropriate test scope, development teams can test application event flows clearly without relying on fixed sleep durations. Combining the Scenario API with broker integration tests and the Event Publication Registry validates both module collaboration and reliable event delivery.
