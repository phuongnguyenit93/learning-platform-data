# When: Triggering the action

In a scenario test, the **When** phase describes the action that mutates system state or initiates a processing flow. With Spring Modulith, `Scenario` provides a way to express this action using `stimulate(...)`. After the action is executed, the test can wait for an application event to be published and verify the outcome in the subsequent steps of the scenario.

The When phase should represent the exact behavior that a user or another module can request: invoking a use case via the application API, executing a command, or publishing an input event when the goal is to test a listener. Choosing the right kind of action ensures the test exercises the proper boundary and avoids skipping code that needs verification.

## 1. Where does When fit in Given-When-Then?

Given-When-Then organizes a test into three parts:

- **Given:** prepare the initial state, data, and required dependencies.
- **When:** execute a specific action that triggers the behavior under test.
- **Then:** wait for the outcome and verify the expected event, state, or side effects.

Example with an orders module:

| Phase | Content |
| --- | --- |
| Given | Customer exists and is eligible to place an order; product data is valid. |
| When | Call `OrderManagement.placeOrder(command)`. |
| Then | `OrderPlaced` arrives with the expected order ID and business data. |

In `Scenario`, the When phase is typically expressed with `scenario.stimulate(() -> ...)`. `stimulate` accepts the action to trigger; the test then chains the step that waits for the expected event or state.

```java
scenario.stimulate(() -> orderManagement.placeOrder(command))
        .andWaitForEventOfType(OrderPlaced.class)
        .toArriveAndVerify(event ->
                assertThat(event.orderId()).isNotNull());
```

This snippet shows that the action runs first, and then the test waits for the event. There is no need to invoke listeners manually or call internal publish methods in the source module when the goal is verifying whether the use case publishes the right event.

## 2. Setting up Scenario in a module test

`Scenario` is part of Spring Modulith's test support. It can be injected into a test class annotated with `@ApplicationModuleTest`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class OrderScenarioTests {

    @Autowired
    OrderManagement orderManagement;

    @Autowired
    Scenario scenario;

    @Test
    void publishesOrderPlacedWhenOrderIsCreated() {
        // Given: input data has been prepared.
        PlaceOrder command = TestOrders.validCommand();

        // When and Then are described using Scenario.
        scenario.stimulate(() -> orderManagement.placeOrder(command))
                .andWaitForEventOfType(OrderPlaced.class)
                .toArriveAndVerify(event ->
                        assertThat(event.orderId()).isNotNull());
    }
}
```

`OrderManagement` and `TestOrders` are illustrative application APIs/factories. Tests should use valid data matching the real domain model and place the class in the package of the module under test so Spring Modulith resolves the module properly.

The test support dependency must match the Spring Modulith version line used by the application. In a Spring Modulith project, test support is typically provided through the corresponding test starter. Do not add a test artifact whose version differs from the runtime version just to get `Scenario`.

## 3. Using `stimulate` to test a use case

`stimulate(...)` is appropriate when a test needs to start from a business action exposed by the module. For example:

- Placing an order.
- Confirming a payment.
- Cancelling a subscription.
- Completing a workflow.
- Updating customer details.

The action should invoke the application API or business service used by real callers. This ensures the test covers validation, transactions, data persistence, and event publication of the use case.

```java
@Test
void publishesOrderPlacedAfterSuccessfulPlacement() {
    PlaceOrder command = TestOrders.validCommand();

    scenario.stimulate(() -> orderManagement.placeOrder(command))
            .andWaitForEventOfType(OrderPlaced.class)
            .toArriveAndVerify(event -> {
                assertThat(event.orderId()).isNotNull();
                assertThat(event.occurredAt()).isNotNull();
            });
}
```

Do not call the business method beforehand and then pass an empty lambda to `stimulate`. In that case, the action already happened outside the scenario and the test no longer reflects the proper Given-When-Then order.

```java
// Avoid: the action happens before Scenario begins observing.
orderManagement.placeOrder(command);
scenario.stimulate(() -> { })
        .andWaitForEventOfType(OrderPlaced.class)
        .toArriveAndVerify(event -> assertThat(event.orderId()).isNotNull());
```

Place the entire call under test inside the `stimulate` callback. If the action involves multiple mandatory business steps, consider grouping them into a clearly named coordinating use case rather than putting several disjoint operations inside the test lambda.

## 4. Distinguishing `stimulate` and `publish`

`Scenario` has two common ways to start a scenario:

| Starting method | Meaning | When to use |
| --- | --- | --- |
| `scenario.stimulate(() -> ...)` | Executes an action inside the application. | You want to verify that a use case publishes an event or causes a business change. |
| `scenario.publish(event)` | Directly publishes an event as input to the scenario. | You want to verify how a listener reacts to an existing event. |

Example using `stimulate` to test a publisher:

```java
scenario.stimulate(() -> orderManagement.placeOrder(command))
        .andWaitForEventOfType(OrderPlaced.class)
        .toArriveAndVerify(event ->
                assertThat(event.orderId()).isEqualTo(expectedOrderId));
```

Example using `publish` to test a consumer/listener:

```java
scenario.publish(new OrderPlaced(eventId, orderId, occurredAt))
        .andWaitForEventOfType(InventoryReserved.class)
        .toArriveAndVerify(event ->
                assertThat(event.orderId()).isEqualTo(orderId));
```

If a test uses `publish` to emit `OrderPlaced`, it is testing how the receiving module handles that event. It does not prove that the `orders` module's use case publishes `OrderPlaced` properly. To verify the publisher, invoke the use case with `stimulate`.

Conversely, if the goal is solely to verify a listener in the `inventory` module, there is no need to bootstrap the entire `orders` module or run the full order-creation use case. You can use `publish` with a valid event fixture to isolate consumer behavior.

## 5. Preparing Given state before triggering the action

Given should establish the required initial state and make clear the preconditions for the action to succeed. Setup data can be created via fixtures, repositories, or setup APIs suited to the test's goal.

For example, confirming an order requires an existing customer:

```java
@Test
void confirmsAnExistingOrder() {
    Customer customer = customers.save(TestCustomers.activeCustomer());
    Order order = orders.save(TestOrders.awaitingConfirmation(customer));

    scenario.stimulate(() -> orderManagement.confirm(order.getId()))
            .andWaitForEventOfType(OrderConfirmed.class)
            .toArriveAndVerify(event ->
                    assertThat(event.orderId()).isEqualTo(order.getId()));
}
```

This is an illustrative example; repository and API setup should respect module data ownership. When testing public API behavior, prefer creating data through module APIs or test-specific fixtures. Avoid directly modifying multiple internal tables belonging to another module just to set up a state.

Given should be isolated between tests. Each test must create the data it needs without relying on execution order or leftover data from previous tests. For entities with IDs, use dedicated IDs per test to prevent collisions when tests run in parallel.

## 6. When the action requires a transaction commit

For application events processed after commit, the action inside `stimulate` must produce a source transaction that actually commits before after-commit listeners execute.

`@ApplicationModuleListener` is commonly used for asynchronous after-commit listeners running in their own transaction. If a test method is wrapped in `@Transactional` and the framework rolls back the transaction at the end of the test, the source transaction never commits; listeners may not trigger as expected.

When testing after-commit flows:

- Let the use case run through Spring's real transaction boundary.
- Avoid an outer test transaction that always rolls back when verifying after-commit behavior.
- Invoke the action inside `stimulate`.
- Wait for the event or listener outcome using Scenario with an appropriate timeout.
- Read data created by the listener only after receiving a signal that the listener has finished.

If explicit transaction control is needed, `TransactionTemplate` can be used to create a committed transaction during the When phase. However, pair it with an asynchronous wait step; transaction commit alone does not mean the listener has finished.

## 7. When the action does not publish an event

Not every action must publish an event. A use case may simply update internal state or return a business error. When a test expects no event, focus on verifying the action's outcome via exceptions, return values, or exposed state.

Example of an action rejected due to invalid input:

```java
@Test
void rejectsAnOrderWithoutItems() {
    PlaceOrder invalidCommand = TestOrders.withoutItems();

    assertThatThrownBy(() -> orderManagement.placeOrder(invalidCommand))
            .isInstanceOf(InvalidOrderException.class);
}
```

The test above verifies synchronous use case behavior. If you need to prove that an event was not published, use the event-absence verification mechanism supported by your Scenario version or an appropriate test listener/probe. Do not infer "no event" merely because another listener was not loaded under the current bootstrap mode.

For actions that fail before commit, verify that the transaction rolled back and left no committed publication for an event representing an uncommitted business change. That is a separate transaction/publication check, not just an exception assertion.

## 8. Triggering a chain of actions and events

An action can trigger an event, which a listener processes and responds to by publishing a follow-up event. When testing this chain, clearly define the input event, the initiating action, and the resulting event the test must observe.

Example order flow:

```mermaid
sequenceDiagram
    participant T as Test / Scenario
    participant O as OrderManagement
    participant E as Application event
    participant I as Inventory listener
    participant R as InventoryReserved

    T->>O: stimulate(placeOrder)
    O->>E: publish OrderPlaced
    E-->>I: dispatch after commit
    I->>I: reserve inventory
    I->>R: publish InventoryReserved
    R-->>T: Scenario observes event
```

The test can start with the public action of the source module and then wait for the resulting event from the listener:

```java
@Test
void placesOrderAndReservesInventory() {
    PlaceOrder command = TestOrders.validCommand();

    scenario.stimulate(() -> orderManagement.placeOrder(command))
            .andWaitForEventOfType(InventoryReserved.class)
            .toArriveAndVerify(event ->
                    assertThat(event.orderId()).isNotNull());
}
```

This test verifies the observable end result of the event chain. If you specifically need to verify whether `OrderPlaced` itself was published with the right payload, write a separate test waiting for `OrderPlaced`. Each test should have one clear focus so failures pinpoint the broken step easily.

## 9. Avoiding too many actions in a single When

A single When phase should describe one primary business action. If the lambda executes multiple unrelated commands, the test struggles to tell which event resulted from which command.

Hard-to-read example:

```java
scenario.stimulate(() -> {
    orderManagement.placeOrder(firstCommand);
    paymentManagement.capture(secondPayment);
    customerManagement.updateProfile(profile);
})
.andWaitForEventOfType(OrderPlaced.class)
.toArriveAndVerify(event -> assertThat(event.orderId()).isNotNull());
```

Here there are three actions with different transactions and events. If the test fails, it is unclear which action is responsible. Split them into separate scenarios or introduce a coordinating use case with a clear name and contract if those three steps genuinely form a single business operation.

One action may call several internal methods if that is how the use case is implemented. The test does not need to mimic every private call; it needs to invoke the proper business entry point.

## 10. Action return values and Then data

In many tests, the action produces an identifier or result needed in the Then phase. You can capture that result in a shared variable outside the lambda:

```java
@Test
void emitsEventForCreatedOrder() {
    PlaceOrder command = TestOrders.validCommand();
    AtomicReference<UUID> createdOrderId = new AtomicReference<>();

    scenario.stimulate(() ->
                    createdOrderId.set(orderManagement.placeOrder(command)))
            .andWaitForEventOfType(OrderPlaced.class)
            .toArriveAndVerify(event ->
                    assertThat(event.orderId()).isEqualTo(createdOrderId.get()));
}
```

This illustrates a case where the action returns a value while Scenario's callback takes a `Runnable`. When a use case API returns an ID, capture it in an appropriate variable and ensure the action runs exactly once. Never invoke the use case a second time just to obtain an ID for assertions.

If your Scenario API version provides another way to pass or capture the return value, follow the API of your dependency. The goal remains avoiding duplicate business actions and unintended extra events.

## 11. Verifying the event resulted from the right action

Tests must avoid picking up events emitted by another test, a background job, or leftover data. Use scenario-specific identifiers and assert that the event matches them.

Fields to verify depending on the contract:

- Aggregate ID or business ID.
- Event ID if the event contract defines one.
- Business values modified by the action.
- Timestamp or version if part of business requirements.
- Correlation ID if the application propagates correlation context.

Example:

```java
scenario.stimulate(() -> orderManagement.placeOrder(command))
        .andWaitForEventOfType(OrderPlaced.class)
        .toArriveAndVerify(event -> {
            assertThat(event.orderId()).isEqualTo(expectedOrderId);
            assertThat(event.aggregateVersion()).isEqualTo(1L);
            assertThat(event.correlationId()).isEqualTo(correlationId);
        });
```

Do not just verify that the event "arrived." Check the fields representing the business contract that consumers rely on. However, avoid asserting implementation details outside the contract, such as thread names, millisecond-exact timestamps, or relative ordering between independent listeners.

## 12. When an action publishes multiple events

A single use case can publish multiple events of the same type or different types. For example, goods receipt might emit `StockReceived` per product and `GoodsReceiptCompleted` once the whole receipt finishes.

The test must identify which event serves as the primary success condition. When an action publishes multiple events of the same type, identifying data such as aggregate ID, receipt ID, or event ID helps distinguish the exact event to verify.

Do not assume events are emitted synchronously in a global order if listeners are asynchronous or multiple publications run concurrently. If ordering is part of the business contract, express it via version/sequence numbers and test against that rule.

For complex scenarios, split tests by behavior:

- Test one input event leading to one resulting event.
- Test the use case emitting the primary event.
- Test a listener handling a specific event type.
- Write broader integration tests only for multi-module chains that genuinely need end-to-end verification.

## 13. When an action errors or times out

If the action in `stimulate` throws a synchronous exception, the test should verify the exception according to the use case contract. Do not keep waiting for a success event if the action already failed before transaction commit.

If the action completes but an asynchronous listener fails, that is a different situation: the source command may have committed while the publication to the listener remains incomplete. Tests must distinguish command failures from listener failures and can verify publication/recovery with a dedicated integration test.

When waiting for an event or listener outcome, use a finite timeout large enough for the test environment. Timeouts should fail fast with useful diagnostics rather than hanging indefinitely. Avoid cranking up huge timeouts to mask a hung listener or misconfigured executor.

If the test never sees the event:

1. Check whether the action inside `stimulate` was actually invoked.
2. Check whether the source transaction committed.
3. Check whether the bootstrap mode loaded the required publisher/listener.
4. Check whether business conditions allowed publishing the event.
5. Check whether the listener or executor errored, rejected the task, or is blocked waiting.
6. Check whether the test is waiting on the right event type and identifying data.

## 14. Avoiding `Thread.sleep` in the When phase

Do not use `Thread.sleep` to artificially introduce a delay between the action and the event. Listener timing depends on load, executors, and the environment; a short sleep makes tests flaky, while a long sleep slows down the suite.

`Scenario` provides wait and verification steps so the test synchronizes on the observable condition. Keep the When phase focused strictly on triggering the action, and place waiting and assertions in the Then phase of the scenario.

If you need to wait for a database state change without a resulting event, use the conditional wait mechanism supported by your test framework version or Awaitility with a finite timeout. Never read state immediately after `stimulate` and assume an asynchronous listener has finished.

## 15. Distinguishing publisher, listener, and full-flow tests

Three testing goals are frequently conflated:

| Goal | What should When do? | What should Then verify? |
| --- | --- | --- |
| Publisher | Invoke the use case via `stimulate`. | The right event is published with a valid payload. |
| Listener | Use `publish(event)` to feed the input event. | The listener produces the right outcome or state. |
| Cross-module flow | Invoke the source use case with `stimulate`. | Observable outcome in the target module or final event. |

Keeping publisher and listener tests separate helps pinpoint responsibility on failure. A few module-level end-to-end tests can verify cross-module flows, but they should not replace focused per-module tests.

## 16. Common mistakes

- Calling the use case before `scenario.stimulate`, leaving Scenario outside the action under test.
- Using `scenario.publish` yet concluding that the business publisher emits the event properly.
- Using `stimulate` to call a listener directly and bypass the module API.
- Placing multiple unrelated commands inside a single When phase.
- Waiting for after-commit listeners inside an always-rolling-back test transaction.
- Using `Thread.sleep` instead of waiting for events or state.
- Verifying an event by type alone without checking aggregate ID or key payload fields.
- Assuming an asynchronous listener finishes as soon as the action returns.
- Choosing an overly broad bootstrap mode that hides unintended dependencies.
- Failing to distinguish synchronous command errors from post-commit listener errors.

## Checklist for the When phase

- [ ] The action is invoked inside the `scenario.stimulate(...)` callback.
- [ ] The action goes through the business API used by real callers.
- [ ] Given data has been prepared independently from other tests.
- [ ] `stimulate` is chosen for use cases or `publish` for listener input events.
- [ ] The When phase contains one clear, primary business action.
- [ ] The source transaction actually commits when testing after-commit listeners.
- [ ] Verified events include identifiers tied to the scenario's data.
- [ ] The test does not assume async listeners complete the moment the action returns.
- [ ] The Then phase uses Scenario to wait for the event or outcome under verification.
- [ ] No `Thread.sleep` or repeated use case invocations just to obtain assertion data.

The When phase is the deliberate starting point of a scenario. When actions are triggered through the proper API, transaction boundaries are clear, and tests distinguish use cases from input events, `Scenario` verifies publishers, listeners, and cross-module flows reliably, readably, and faithfully to real behavior.
