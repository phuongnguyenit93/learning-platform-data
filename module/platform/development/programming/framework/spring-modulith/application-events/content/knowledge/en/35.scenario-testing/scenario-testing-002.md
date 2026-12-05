# Given event

In scenario testing, a **Given event** is an input event prepared to simulate a business situation. It establishes what has already happened before the part of the system under test reacts. From this event, the test observes what action the listener, module, or process manager performs and what outcome it produces.

For example, when testing how the Inventory module reacts to **OrderPlaced**, the Given event is a valid OrderPlaced event. The test sets up initial inventory, publishes the event, waits for **InventoryReserved** or **InventoryRejected**, and then verifies both the resulting event and the reservation state.

In Spring Modulith, application events form the communication boundary between modules. Scenario testing verifies the actual chain of reactions, including asynchronous listeners. A Given event needs clear data, stable identifiers, and an appropriate background state so that test results accurately reflect business behavior.

## 1. Given event in the Given–When–Then structure

A scenario is typically organized into three parts:

- **Given:** prepare data, initial state, and input event.
- **When:** trigger an action or publish an event to start the scenario.
- **Then:** wait for and verify the outgoing event, state change, or expected side effects.

Example with an order placement flow:

~~~text
GIVEN:
  Inventory has 5 units of SKU-42
  Order ORD-100 requests 2 units
  OrderPlaced event has a defined eventId and orderId

WHEN:
  The OrderPlaced event is published

THEN:
  InventoryReserved is published for ORD-100
  The reservation contains 2 units
  Available quantity decreases from 5 to 3
~~~

The Given event describes the scenario's input, not the outcome the test is waiting for. Distinguish the initiating event from the resulting event so the test does not accidentally verify the very data it just sent.

A good test reads like a business story. Reviewers should be able to see the initial state, the triggering event, and the expected outcome without tracing through excessive mock details.

## 2. Choosing an input event matching the behavior under test

The event chosen as Given must be a signal that the module is genuinely responsible for handling. Do not publish an arbitrary event just to trigger internal code.

For example:

| Module under test | Given event | Behavior to observe |
|---|---|---|
| Inventory | OrderPlaced | Reserve stock or reject due to insufficient inventory |
| Payment | InventoryReserved | Authorize payment |
| Shipping | PaymentAuthorized | Create shipment request |
| Notification | OrderConfirmed | Create customer notification |
| Process manager | PaymentDeclined | Start cancellation and compensation branch |

The event must match the schema and carry the fields needed by the listener. If the listener uses orderId, sagaId, occurredAt, or version to make decisions, the fixture must supply meaningful values for those fields.

Avoid using a dummy event with missing fields and patching things up with mocks deep inside the listener. Such tests do not reflect the real event contract and can miss mapping or validation bugs.

## 3. Preparing background state before the Given event

An event often makes sense only within a specific business state. Before publishing the event, prepare the background data so processing conditions are explicit.

For example, with OrderPlaced, the Inventory module needs the product and appropriate stock levels. With PaymentAuthorized, the Shipping module may require the order to be in a paid state with a valid shipping address.

Preparation guidelines:

- Create the minimum data required by the listener.
- Use deterministic IDs in each test to link events with data.
- Explicitly set the initial state instead of relying on data left over from a previous test.
- Intentionally construct edge cases such as zero stock, cancelled orders, or stale event versions.
- Commit background data before triggering the listener if the listener runs in a separate transaction.

A fixture builder can help make event creation readable:

~~~java
final class OrderEvents {

    static OrderPlaced orderPlaced(
            UUID orderId,
            int quantity) {
        return new OrderPlaced(
            UUID.randomUUID(),
            orderId,
            "SKU-42",
            quantity,
            Instant.parse("2026-11-25T10:15:30Z")
        );
    }
}
~~~

In a test, you can use the builder with deterministic values:

~~~java
UUID orderId = UUID.fromString(
    "8a4d3e2f-5b6c-4d7e-9f10-123456789abc"
);

inventoryRepository.save(
    InventoryItem.available("SKU-42", 5)
);

OrderPlaced givenEvent =
    OrderEvents.orderPlaced(orderId, 2);
~~~

The event ID can be freshly generated per test if exact comparison is not needed, but orderId and correlated values should remain stable for readable assertions. When testing retries or idempotency, fix the event ID as well to accurately simulate duplicate delivery.

## 4. Distinguishing Given state and Given event

Not every scenario starts with an event. Some tests need a Given state and then invoke a command or application service; others use a Given event to simulate a signal published by another module.

| Preparation style | When appropriate | Example |
|---|---|---|
| Given state | Testing a command or service that mutates state | Order is in PENDING state |
| Given event | Testing a listener reacting to an event from another module | OrderPlaced is published to the Inventory module |
| Given event history | Testing a process manager mid-workflow | InventoryReserved already received, waiting for payment |
| Given external message | Testing a consumer adapter or deserialization | JSON message is converted into an event |

If you want to test a listener, publish the event through Spring's application event mechanism or the Scenario API instead of calling the listener method directly. Calling the method directly bypasses the event multicaster, transaction phase, async executor, and parts of the configuration used at runtime.

If you want to test pure service logic, calling the service directly is appropriate. Set the right scope for each test so it is clear which boundary is being protected.

## 5. Using the Spring Modulith Scenario API

Spring Modulith provides Scenario in its test support for writing scenarios based on application events. This API can publish an input event, wait for a resulting event, or wait for a state change without manually managing threads and sleeps.

An example testing the Inventory module:

~~~java
@ApplicationModuleTest
class InventoryScenarioTests {

    @Autowired
    Scenario scenario;

    @Autowired
    InventoryRepository inventoryRepository;

    @Test
    void reservesInventory_whenOrderPlacedEventArrives() {
        UUID orderId = UUID.fromString(
            "8a4d3e2f-5b6c-4d7e-9f10-123456789abc"
        );

        inventoryRepository.save(
            InventoryItem.available("SKU-42", 5)
        );

        OrderPlaced givenEvent = new OrderPlaced(
            UUID.randomUUID(),
            orderId,
            "SKU-42",
            2,
            Instant.parse("2026-11-25T10:15:30Z")
        );

        scenario.publish(givenEvent)
            .andWaitForEventOfType(InventoryReserved.class)
            .toArrive()
            .matchingMappedValue(
                InventoryReserved::orderId,
                orderId
            );
    }
}
~~~

This scenario prepares inventory state, publishes the Given event, and waits for an InventoryReserved event with the matching orderId. The Scenario API is helpful when listeners are asynchronous because the test waits conditionally instead of guessing processing time.

Specific method names and overloads must match the Spring Modulith version in use. Use the API from the project's test dependency and keep assertions focused on the event contract. Do not spin up a custom executor or thread solely to replace Scenario's waiting mechanism.

## 6. Given event and resulting event

A scenario typically has at least one input event and one resulting event. Assertions should verify the event type, correlation identifiers, and key fields.

Example InventoryReserved:

~~~java
public record InventoryReserved(
    UUID eventId,
    UUID orderId,
    String sku,
    int quantity,
    UUID reservationId
) {}
~~~

Things to verify:

- The resulting event has the exact type specified by the contract.
- orderId matches the Given event.
- SKU and quantity accurately reflect the original request.
- reservationId is generated and non-empty.
- No success event is published if business conditions are not met.

Do not merely assert that an event of the same type exists. Another listener might publish the same event type for different data. Always filter by the scenario's business ID or correlation ID.

If the event has many fields, prioritize asserting contract fields that carry business meaning. You do not need to lock down every technical detail such as JSON property ordering if it is not part of the contract.

## 7. Testing rejection branches with Given events

A valid Given event does not necessarily lead to success. Tests should also cover rejection or business failure branches.

For example, inventory has only one unit left while the order requests two. The Given event is still OrderPlaced; the expected result is InventoryRejected.

~~~java
@Test
void rejectsOrder_whenInventoryIsInsufficient() {
    UUID orderId = UUID.randomUUID();

    inventoryRepository.save(
        InventoryItem.available("SKU-42", 1)
    );

    OrderPlaced givenEvent = new OrderPlaced(
        UUID.randomUUID(),
        orderId,
        "SKU-42",
        2,
        Instant.now()
    );

    scenario.publish(givenEvent)
        .andWaitForEventOfType(InventoryRejected.class)
        .toArrive()
        .matchingMappedValue(
            InventoryRejected::orderId,
            orderId
        );

    assertThat(
        inventoryRepository.availableQuantity("SKU-42")
    ).isEqualTo(1);
}
~~~

The test verifies both the resulting event and that stock was not deducted. This catches bugs where a listener emits a rejection event while still mutating data incorrectly, or updates data before checking preconditions.

Common branches to include:

| Given event / background state | Expected outcome |
|---|---|
| OrderPlaced, sufficient stock | InventoryReserved |
| OrderPlaced, insufficient stock | InventoryRejected |
| OrderPlaced, non-existent SKU | Rejected per contract |
| OrderPlaced, duplicate event | No second reservation created |
| OrderPlaced, cancelled order | Ignored or stale result emitted per rules |

## 8. Given events in multi-step workflows

For a process manager or saga, a Given event can represent a midpoint in the workflow. The test needs to initialize the corresponding saga state and then publish the event to verify the next step.

For example, a process manager is awaiting payment results after reserving inventory. The Given event is InventoryReserved; the expected outcome is a payment authorization command.

~~~java
@Test
void requestsPayment_whenInventoryWasReserved() {
    UUID sagaId = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();

    sagaRepository.save(
        OrderSaga.waitingForInventory(sagaId, orderId)
    );

    InventoryReserved givenEvent =
        new InventoryReserved(
            UUID.randomUUID(),
            sagaId,
            orderId,
            UUID.randomUUID()
        );

    scenario.publish(givenEvent)
        .andWaitForStateChange(
            () -> sagaRepository.findById(sagaId)
        )
        .andVerify(state ->
            assertThat(state)
                .get()
                .extracting(OrderSaga::state)
                .isEqualTo(SagaState.PAYMENT_PENDING)
        );
}
~~~

The example illustrates using saga state to verify the reaction. The `andWaitForStateChange` API must be used with the exact return type and overload of the available Scenario version. If the next command is sent via an outbox, you can verify the outbox record instead of calling another participant directly.

When testing a saga, create the state prior to the Given event and verify the exact state transition. Do not initialize the saga in `PAYMENT_PENDING` and then expect `InventoryReserved` to trigger the same transition; the fixture must reflect the state before the event arrives.

## 9. Asynchronous events and waiting for outcomes

Asynchronous listeners may run after the publisher has already returned. Tests should not use `Thread.sleep()` to wait an arbitrary duration because slow machines make tests flaky, while fast machines waste time.

Use conditional waiting mechanisms instead:

- Spring Modulith Scenario to wait for events or state changes.
- Awaitility when a test needs to wait for a condition outside the Scenario API.
- Explicit test synchronization when testing a custom executor or worker.

Example using Awaitility to wait for state:

~~~java
await()
    .atMost(Duration.ofSeconds(5))
    .untilAsserted(() ->
        assertThat(inventoryRepository.findReservation(orderId))
            .isPresent()
    );
~~~

The timeout must be sufficient for the CI environment without being long enough to mask deadlocks or hung listeners. On timeout, assertions should display the event ID, module, and condition being waited on to simplify investigation.

The Scenario API can wait for a specific event type; if multiple events of the same type exist, match by orderId or sagaId. Never use just any first matching event as proof that the scenario completed.

## 10. Given events and transaction boundaries

An event may be published inside a business transaction while the listener processes it after the transaction commits. When testing, distinguish between pre-commit state, post-commit state, and when the listener actually runs.

If the listener requires committed data, the test must create background data in a completed transaction before publishing the Given event. For listeners running in a separate transaction, changes from the listener may not be visible immediately within the publisher's test transaction.

Do not assume that `publishEvent()` returning means the listener has finished processing. For async listeners, wait for the resulting event or state change.

Key things to check:

- Events are not processed when the publishing transaction rolls back if the listener is configured to run after commit.
- Listeners observe committed data according to the proper transaction boundary.
- Exceptions in a listener do not mislead the test into thinking the publishing transaction rolled back.
- Incomplete publications retain the proper status if a listener fails.
- Test cleanup does not roll back or delete data before an async listener uses it.

For tests annotated with `@Transactional`, check how the test transaction commits or rolls back. A test transaction that rolls back by default upon completion may prevent after-commit listeners from triggering as expected. When testing after-commit behavior, control commits explicitly in a way suited to the test setup.

## 11. Duplicate Given events and idempotency

Events can be redelivered due to retries or recovery. The Given event in an idempotency scenario should keep the same event ID across both publications.

Example scenario:

~~~text
GIVEN:
  Inventory has 5 units of SKU-42
  OrderPlaced event has eventId = E-100, quantity = 2

WHEN:
  Publish OrderPlaced(E-100)
  Republish the exact same OrderPlaced(E-100)

THEN:
  Only one reservation exists for orderId
  Available quantity is 3
  No second reservation exists
~~~

The test should verify both side effects and inbox or idempotency store markers if that is part of the design. Do not just check whether the listener was called once or twice; the goal is ensuring business outcomes are not duplicated.

If two events have different event IDs yet represent the same business transaction, also verify unique constraints on a business key such as paymentTransactionId or orderId depending on the contract. Event ID only identifies a single event and cannot automatically eliminate all business-level duplicates.

## 12. Isolating scenarios and avoiding inter-test dependencies

Each scenario should be independent. A test must not depend on events or data produced by another test.

Helpful practices:

- Use distinct business IDs per test.
- Prepare data via repositories or fixture factories.
- Delete data or use an isolated test database.
- Do not share mutable event objects across parallel tests.
- Do not depend on test execution order.
- Wait for listeners to finish before cleaning up data that listeners depend on.
- Set explicit timeouts for async steps.

When tests run in parallel, random UUIDs or test-namespaced IDs help avoid collisions. If tests share a queue or broker, use dedicated routing keys/queues or a message cleanup mechanism after each scenario.

Do not mock the entire module under test. Mock external dependencies across boundaries where needed, while keeping real listeners, event publication, and business logic intact if the goal is testing how the scenario reacts to events.

## 13. Testing unexpected events

A scenario does not only need to verify that an expected event appears; it may also need to verify that an event is not published.

For instance, when stock is insufficient, the system must not publish InventoryReserved. If the test only waits for InventoryRejected, a bug that emits both events simultaneously could go undetected.

Negative conditions you can verify:

- No success event is published when validation fails.
- No second side effect is created when a Given event is duplicated.
- No follow-up command is issued when a saga has already been cancelled.
- No event is emitted from a module that does not own that behavior.
- No event is emitted before transaction commit if the contract requires after-commit.

How events are recorded depends on the test API and configuration. For synchronous events, Spring Test's application event recording tools can be used; for async, use Scenario or an appropriate waiting mechanism to observe over a defined window. Do not run an immediate negative assertion right after publish if an async listener might still execute afterward.

## 14. Testing invalid Given events

Invalid payloads need dedicated scenarios. Cases may include an event missing an ID, quantity equal to 0, an unsupported schema version, or an event referencing a non-existent entity.

Tests should explicitly verify how the system handles them:

- Reject or dead-letter the message.
- Record a quarantine entry with the event ID and reason.
- Publish a rejection result event if required by the contract.
- Leave business data unchanged.
- Do not retry indefinitely on unrecoverable data errors.

Do not send an invalid Given event and merely assert that the listener throws an exception. Also verify the publication/message state or quarantine outcome if that is a responsibility of the system under test.

Distinguish transient technical errors like timeouts from payload errors. Transient errors may be retried; malformed payloads typically need isolation or manual intervention.

## 15. Data and time in Given events

Event fixtures should define deterministic time and identifier fields so results are reproducible.

- Use a fixed Instant instead of `Instant.now()` when time is not what is being tested.
- Use a fixed event ID when testing duplicates, retries, or correlation.
- Use distinct business IDs for each scenario.
- Specify an explicit schema version if the payload is versioned.
- Supply boundary numeric values such as quantity of 1, zero stock, or decimals with a specific scale.

If logic depends on the current time, inject a Clock into the service and use a fixed clock in tests. Never let tests depend on the default timezone of a developer machine or CI runner.

A Given event with stable data makes failures easy to reproduce and assertions easy to read. If random data is used, randomize only fields that do not affect test conditions and log them on failure.

## 16. Organizing scenario suites by behavior

Instead of writing one massive test covering every branch, split into small scenarios by business outcome:

| Scenario | Given | Then |
|---|---|---|
| Successful reservation | OrderPlaced, sufficient stock | InventoryReserved and stock decreased |
| Insufficient stock | OrderPlaced, insufficient stock | InventoryRejected, stock unchanged |
| Duplicate event | Same OrderPlaced twice | Only one reservation |
| Cancelled order | OrderPlaced for a CANCELLED order | No reservation made |
| Invalid payload | OrderPlaced missing quantity | Quarantined or rejected |
| Saga continues | InventoryReserved while saga awaits inventory | Payment command recorded |
| Late event | InventoryReserved after saga cancelled | Success flow does not restart |

Test names should describe the expected behavior, such as `reservesInventory_whenOrderPlacedEventArrives` or `doesNotReserveTwice_whenOrderPlacedIsDeliveredAgain`. Avoid generic names like `testEvent1`.

## 17. Common pitfalls when writing Given events

**Using the resulting event as the input event.** The test no longer describes the behavior under test. Clearly identify which event the module receives and which event is the outcome.

**Failing to prepare background state.** Results depend on stale data or other tests. Create a minimal fixture within each scenario.

**Calling the listener method directly.** The test bypasses event dispatch and transaction phases. Publish through `ApplicationEventPublisher` or the Scenario API when testing the event boundary.

**Using sleep to wait for listeners.** Tests become flaky and slow. Wait for events or state changes using Scenario or Awaitility.

**Checking only the event type.** Another event of the same type may belong to a different order. Match on business ID or correlation ID.

**Using uncontrolled random timestamps and IDs.** Tests become hard to reproduce. Use deterministic fixtures or a controllable Clock.

**Skipping rejection branches.** A listener might emit the wrong event or mutate data unexpectedly. Include scenarios for resource shortages, malformed data, and stale events.

**Treating successful publish as completed processing.** Async listeners may not have run yet. Wait for the actual outcome condition.

## Conclusion

A Given event is the input event that establishes the context for a test scenario. It requires a valid contract, clear identifiers, and appropriate background state. The test then triggers the event across the Spring boundary, waits for the listener or process manager to react, and verifies both the resulting event and business changes.

With Spring Modulith, the Scenario API lets you write tests for events and asynchronous listeners using conditional waits instead of sleeps. Combining stable fixtures, explicit transaction boundaries, business-ID assertions, and duplicate/error branch testing produces scenarios that are readable, reproducible, and accurately protect inter-module communication behavior.
