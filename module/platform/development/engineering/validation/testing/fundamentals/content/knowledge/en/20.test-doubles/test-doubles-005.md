# Spy and Mock: Observing or Verifying Interactions

> **Test Doubles** — Lesson in module **VALIDATION_TESTING_FUNDAMENTALS**. When testing a component, what matters is sometimes not only the return value, but also how the component communicates with its dependencies: whether it calls the right service, passes the right data, calls the right number of times, and follows the required order. A spy helps observe interactions that occurred, while a mock allows configuring simulated behavior alongside interaction expectations to be verified. This lesson presents how to choose and use these two types of test doubles to verify interaction contracts without coupling tests too tightly to implementation details.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the roles of spy and mock when testing components with dependencies.
2. Distinguish state verification from behavior/interaction verification.
3. Describe how a spy records calls and how a mock sets up behavior and expectations.
4. Distinguish spy, mock, stub, and fake in the test double context.
5. Identify which interactions are part of the contract that needs verification.
6. Verify the call target, method, arguments, call count, and call order when justified.
7. Use a spy to observe without accidentally triggering unintended side effects.
8. Use a mock to isolate external dependencies and verify the behavior of the component under test.
9. Design interaction checks for success, failure, retry, and asynchronous flows.
10. Recognize brittle tests caused by verifying internal details too deeply and choose an appropriate verification level.

## 1. Opening Scenario: Right Output, Yet Wrong Interactions

A retail application has an order placement feature. When an order is created successfully, the system must send a confirmation notification to the customer.

One test checks only the API response:

> The API returns a success code and the response contains the order ID.

This test is useful, yet leaves several questions unanswered:

- Was the notification service called?
- Was the notification sent to the right recipient?
- Did the content include the right order ID?
- If the user resends the request due to a timeout, did the system send two notifications?
- If saving the order failed, was a notification mistakenly sent?

Those interactions can be checked with a **spy** or a **mock**.

- Use a spy to observe calls to the notification gateway and inspect the actual arguments passed.
- Use a mock to replace the notification gateway with a controllable object, configure its behavior, and verify it was called exactly once with data matching the contract.

Both techniques verify interactions, though their usage and goals differ. If every internal call is verified without reason, tests can become brittle: merely reorganizing code causes tests to fail even when external behavior remains right.

This lesson centers on the question: **when should you observe interactions, when should you control and verify interactions, and how far should checks go so tests stay valuable?**

## 2. Test Doubles and Interaction Testing

### 2.1. What is a test double?

A **test double** is an object or component used in place of a real dependency in a test. It helps isolate the object under test, create controllable conditions, and observe how components collaborate.

For example, an ordering service depends on:

- Payment gateway.
- Email sender.
- Inventory service.
- Clock.
- Message publisher.

In tests, there is no need to call the real payment system or send real emails. Those dependencies can be replaced with test doubles tailored to the objective.

Common types of test doubles:

| Type | Primary Role | Example |
| --- | --- | --- |
| Dummy | Passed in to satisfy a signature but unused in the test | A context object that does not need to be read |
| Stub | Returns predefined data or results | A repository returning a sample order |
| Fake | Simple implementation with limited realistic behavior | In-memory repository |
| Spy | Records calls and arguments to check after execution | Spy recording that email sender was called |
| Mock | Defines interaction expectations and often provides simulated behavior | Mock requiring payment gateway to be called once |

Names and APIs vary across frameworks. One library may label any call-recording object a mock, while another distinguishes spy and mock more strictly. Understand the tool's actual behavior rather than relying solely on labels.

### 2.2. State verification and behavior verification

There are two common verification approaches:

**State verification:** confirming the outcome or state after an action.

Examples:
- Order transitions to PAID.
- Total amount is calculated properly.
- Repository stores a record with the expected state.

**Behavior/interaction verification:** confirming the component interacted with dependencies per contract.

Examples:
- Payment gateway receives a request for the exact amount.
- Notification publisher is called once.
- Shipping service is not called if the address is invalid.

The two approaches complement each other. State verification usually reveals the final outcome; interaction verification confirms that a meaningful action or call took place. Do not replace all state assertions with interaction assertions.

### 2.3. When is interaction verification needed?

Interaction verification is useful when:

- An external effect is important yet cannot or should not execute for real in tests.
- You need to guarantee a command was sent to a dependency.
- You need to check call counts to prevent duplicate side effects.
- You need to confirm data passed across a component boundary.
- You need to ensure an action does not occur under certain conditions.
- You need to verify ordering among causally related interactions.
- Final state alone cannot prove compliance with the contract.

For example, if a function calculates a total and returns the exact value, checking the return value is usually sufficient. There is no need to mock every internal helper it calls. However, if a payment service must send the exact amount and idempotency key to a gateway, that interaction carries business meaning and may require verification.

## 3. What Is a Spy?

A **spy** is a test double that records interactions occurring with an object or function. A spy can observe a real object, often by wrapping that object and recording calls before or after forwarding to the real implementation.

A spy usually allows post-execution inspection of:

- Which methods were called.
- How many times they were called.
- Which arguments were passed.
- Call order.
- Return values or exceptions if supported by the tool.
- Which object performed the interaction.

### 3.1. A spy can forward to a real object

A spy wrapping a real collaborator can operate like this:

~~~text
Component under test
        |
        v
       Spy  ---- records calls
        |
        v
Real object ---- executes behavior
~~~

For example, a real formatter produces a message string. The spy records that the formatter received the right data while still letting the real formatter execute.

Caveat: because calls may be forwarded, a spy can trigger real side effects. If the observed object is an email sender, payment client, or file writer, using a spy does not automatically make those effects safe.

### 3.2. A spy can observe without calling the real implementation

Some frameworks let you override the behavior of a specific method on a spy. The test can then record calls while returning a simulated value instead of running the original method.

This usage approaches a partial mock or stub on a spy. Read the framework's call-through modes carefully:

- Call-through: record and then invoke the real implementation.
- Replace/stub: record while using replacement behavior.
- Partial: some methods call the real object, while some are replaced.

Do not assume every spy automatically calls through or always intercepts real calls.

### 3.3. Example: spy observing notifications

Suppose OrderService calls NotificationSender.send() after creating an order. We want to observe calls in a safe test environment.

~~~text
sender_spy = Spy.wrap(sandbox_notification_sender)

service = OrderService(
    repository = test_repository,
    notification_sender = sender_spy
)

result = service.place_order(valid_order_request)

assert result.status == "CREATED"
assert sender_spy.call_count("send") == 1
assert sender_spy.last_call("send").recipient == expected_email
assert sender_spy.last_call("send").payload.order_id == result.order_id
~~~

This is illustrative pseudocode, not the syntax of a specific framework.

The spy reveals that send was called, its count, and the passed data. The wrapped object remains a sandbox sender, so the test does not send real emails.

### 3.4. When is a spy appropriate?

- Wanting to observe a real collaborator or a safe fake.
- Wanting to confirm actual arguments without replacing all behavior.
- Wanting to verify an event or callback was emitted.
- Wanting to measure call counts to detect duplicate operations.
- Wanting to inspect interactions in a multi-step flow.

Spies are especially useful when the real object already has suitable test behavior and simply needs added observability.

## 4. What Is a Mock?

A **mock** is a test double configured to supply simulated behavior and/or set expectations about how the object under test interacts with it. After execution, the test verifies that those expectations were met.

A mock can define:

- Which methods are permitted to be called.
- Which values methods return.
- Which exceptions methods raise.
- Which arguments must be passed.
- Expected call counts.
- Call ordering when meaningful.
- Which interactions must not happen.

In some frameworks, expectations are declared before execution and checked automatically at the end of the test. Other frameworks let you create a mock, run the action, and call separate assertions afterward.

### 4.1. A mock controls the dependency

~~~text
Component under test
        |
        v
       Mock
        |
        +-- returns configured response
        |
        +-- records calls
        |
        +-- verifies expectations
~~~

For example, a mock payment gateway can return a successful payment outcome without calling the real provider. Simultaneously, the test verifies the amount and idempotency key.

### 4.2. Example: mocking a payment gateway

~~~text
gateway_mock = Mock()
gateway_mock.expect(
    method = "charge",
    times = 1,
    arguments = {
        amount: 250000,
        currency: "VND",
        idempotency_key: "PAY-TEST-001"
    },
    returns = PaymentResult(status = "AUTHORIZED")
)

service = PaymentService(gateway = gateway_mock)

result = service.pay(order_with_total_250000)

assert result.status == "PAID"
gateway_mock.verify_expectations()
~~~

The example uses pseudocode. In a real application, the order state might be PAYMENT_PENDING until confirmed through the proper workflow. Expected results must be based on the approved contract.

### 4.3. Mock expecting an interaction not to occur

A mock can also help verify that a dependency is not called.

Example: if the cart is invalid, the service must not request payment.

~~~text
gateway_mock.expect_never("charge")

result = service.pay(invalid_order)

assert result.status == "REJECTED"
gateway_mock.verify_expectations()
~~~

Verifying non-invocation is useful when the call causes side effects or has permission, cost, or state implications. Do not assert that every unrelated method was never called.

### 4.4. A mock is not the real system

A mock reflects the contract configured by the test; it does not guarantee the real service behaves identically. If a mock returns a response impossible in reality, the test can pass without reflecting real integration.

Therefore:
- Mocks must be grounded in API contracts or confirmed behavior.
- Use contract tests or integration tests to check compatibility with real services.
- Do not let mocks become the sole definition of expected behavior.
- Update mocks when contracts change.

## 5. Comparing Spy and Mock

| Criterion | Spy | Mock |
| --- | --- | --- |
| Primary goal | Observe interactions that occurred | Set up behavior and interaction expectations |
| Default behavior | Often can forward to a real object, depending on tool | Usually uses configured behavior instead of real dependency |
| Verification style | Inspect call history after execution | Verify pre-declared expectations or assert post-execution |
| Real dependency | Can wrap a real object or fake | Usually replaces dependency with a simulated object |
| Response control | Possible, depending on framework | Common primary usage |
| Risks | Accidentally triggering real side effects | Modeling contract inaccurately, coupling tests to call details |
| Example | Observing what payload a sandbox sender receives | Replacing gateway with a mock and requiring one charge call |

Naming is not completely uniform across frameworks. One library may have a Mock that records calls and allows spy-like inspection; another separates Spy and Mock. When using one, understand three things: whether behavior forwards to a real object, where responses are configured, and how expectations are verified.

### 5.1. Choosing by the question to answer

- "Did the real call happen, and with what data?" — A spy may fit.
- "I want to replace the dependency with controlled behavior and confirm the interaction contract." — A mock fits.
- "I only need to return fixed data to test logic." — A stub is usually simpler.
- "I need a simple implementation with realistic behavior." — A fake may fit.
- "I only need an unused parameter." — A dummy suffices.

Do not pick a mock merely because the framework makes it easy. Choose the minimal test double capable of proving the objective.

## 6. Defining the Interaction Contract to Test

Before creating a spy or mock, identify which interactions belong to the component's responsibilities.

### 6.1. Call recipient

Determine which collaborator the call must reach. Examples:

- PaymentService calls PaymentGateway.
- OrderService calls OrderRepository.
- AccessService calls AuditPublisher.
- ReportService calls StorageClient.

If a test only cares about OrderService's behavior, there is no need to verify every internal method used inside OrderService.

### 6.2. Method or message

Method names may not be a stable contract. What matters is the semantic meaning of the action.

Examples:
- charge creates a payment request.
- publish emits an order event.
- send delivers a notification.
- reserve holds inventory.

If the team renames a method without changing the interaction contract, tests should not fail solely because internal names changed—unless that name is part of the public API under test.

### 6.3. Arguments and payload data

Verify critical data:

- Amount and currency.
- Object identifiers.
- Recipient.
- Permissions or tenant.
- Correlation ID.
- Idempotency key.
- Event type.
- Schema version.

Do not compare entire objects if many fields are random or irrelevant metadata. Use matchers to check a meaningful subset of fields.

### 6.4. Call count (cardinality)

Common expectations:

- Exactly once.
- At least once.
- At most once.
- Never.
- Between a defined range of counts.

Choose cardinality according to the contract. For instance, sending a confirmation notification may require one logical event per order, yet a message broker may deliver at least once and the consumer must be idempotent. Do not confuse API call count with the number of actually committed side effects.

### 6.5. Interaction ordering

Only verify order when there is a causal relationship or explicit requirement.

Example:
1. Save the order successfully.
2. Then emit the OrderCreated event.

If an event is emitted before saving and the save fails, consumers could receive an event not reflecting committed data.

However, do not verify order among independent calls when order is not part of the contract. Doing so ties tests to implementation details and hinders architectural changes.

### 6.6. Dependency outcomes or failures

A mock can return:

- Success results.
- Business rejections.
- Timeouts.
- Connection errors.
- Exceptions.
- Incomplete or invalid responses.

Every behavior must be grounded in the contract or test objective. Do not invent arbitrary responses that cause tests to verify impossible situations.

## 7. Workflow for Using Spies and Mocks in Tests

A test with interaction verification typically follows an Arrange–Act–Assert structure.

~~~mermaid
flowchart TD
    A["Arrange<br/>Create test subject and spy/mock"] --> B["Configure<br/>Define behavior or expectations"]
    B --> C["Act<br/>Execute action under test"]
    C --> D["Assert state<br/>Check business outcomes"]
    D --> E["Verify interaction<br/>Check calls and arguments"]
    E --> F["Cleanup<br/>Restore test resources"]
~~~

### 7.1. Arrange — prepare

- Identify the object under test.
- Select collaborators to observe or replace.
- Create spies/mocks at the right boundaries.
- Prepare test data and preconditions.
- Configure responses or expectations.
- Ensure no unintended real services are called.

### 7.2. Act — execute

Invoke the public action of the object under test, such as placeOrder or pay. Avoid calling internal methods directly merely to trigger expectations if the goal is verifying component behavior via its public interface.

### 7.3. Assert — check state

Verify primary business outcomes:
- Order was created or rejected.
- Final state is accurate.
- Response is appropriate.
- Saved data is accurate.

### 7.4. Verify — check interactions

Verify:
- The right collaborator was called.
- The right method was called.
- Important arguments are right.
- Call count is right.
- Ordering if required.
- No prohibited interactions occurred.

Depending on the framework, verification may sit inside the assert phase or run automatically when the test concludes.

### 7.5. Cleanup — clean up

- Reset spies/mocks if reused.
- Reclaim data and sessions.
- Clean up sandbox resources.
- Wait for or stop callbacks/background work.
- Retain necessary evidence.

Do not reuse mocks carrying history or expectations from earlier tests unless the framework resets them reliably.

## 8. Example: Verifying Notification Dispatch After Order Creation

### 8.1. Contract to verify

Assume confirmed requirements:

- Valid orders are saved successfully.
- After saving, the system emits an OrderCreated notification.
- The notification contains the exact order ID and customer ID.
- If saving fails, OrderCreated must not be emitted.

### 8.2. Success test with a mock

~~~text
repository = FakeOrderRepository()
publisher = Mock()

publisher.expect(
    method = "publish",
    times = 1,
    arguments_match = event.type == "OrderCreated"
                     and event.order_id == expected_order_id
                     and event.customer_id == expected_customer_id
)

service = OrderService(repository, publisher)

result = service.place_order(valid_request)

assert result.status == "CREATED"
assert repository.contains(result.order_id)
publisher.verify_expectations()
~~~

This test verifies both order state and event-publishing interaction. The mock replaces the publisher so no messages are sent to a real broker.

### 8.3. Test when saving fails

~~~text
repository = StubOrderRepository(save_raises = StorageUnavailable)
publisher = Mock()
publisher.expect_never("publish")

result = OrderService(repository, publisher).place_order(valid_request)

assert result.status == "ERROR"
publisher.verify_expectations()
~~~

Expecting no event emission ensures the system does not announce an order was created when persistence failed.

### 8.4. Using a spy when observing a safe publisher

If there is a test publisher or in-memory publisher writing events to memory, you can wrap it with a spy:

~~~text
event_sink_spy = Spy.wrap(in_memory_event_sink)

service = OrderService(repository, event_sink_spy)
result = service.place_order(valid_request)

assert result.status == "CREATED"
assert event_sink_spy.call_count("publish") == 1
assert event_sink_spy.calls[0].event.type == "OrderCreated"
~~~

Here the spy observes a safe collaborator. Do not wrap a production publisher connected to a live broker in tests unless you intend to produce live messages.

## 9. Verifying Arguments Sustainably

### 9.1. Exact matching when every field matters

If the contract mandates a fixed payload across all fields, exact comparison may fit.

Examples:
- event type.
- order ID.
- customer ID.
- currency.
- amount.

### 9.2. Use matchers for dynamic data

Some values are generated at runtime:
- Timestamps.
- UUIDs.
- Trace IDs.
- Nonces.
- Diagnostic metadata.

Do not hard-code random values. Use matchers or check properties:
- Timestamp falls within a reasonable range.
- ID is non-empty and validly formatted.
- Amount and currency match.
- Event carries the correlation ID matching the test run.

### 9.3. Check semantics instead of internal representation

If a payload can serialize to JSON with varying key order, do not compare raw JSON strings when key order carries no meaning.

Parse and inspect fields belonging to the contract. Similarly, avoid comparing an entire internal object if only a subset of fields crosses the boundary.

### 9.4. Avoid overly broad matchers

Matchers like "any object" can let tests miss data bugs. Check at least the fields governing behavior and risk.

For example, in a payment command, checking amount and currency is critical. Checking only that charge was called could miss sending the wrong amount.

## 10. Cardinality and Repeated Interactions

### 10.1. Exactly once

Use when the contract requires a single logical action.

Examples:
- One valid order creation emits one OrderCreated event.
- One accepted refund request creates one refund command per business ID.

Distinguish "one method call" from "one logical side effect recorded once." If the system retries, a method may be called multiple times while idempotency ensures only one logical side effect.

### 10.2. Never

Use when an action is forbidden:

- Do not call the payment gateway when the cart is invalid.
- Do not send confirmation email when the order was not created.
- Do not call the data service when authorization was denied earlier.

Do not set never expectations on every unrelated collaborator. Only check interactions meaningful for business rules, security, cost, or side effects.

### 10.3. At least once and retries

For message delivery or retry systems, the contract may be at-least-once. In that case, asserting exactly-once at the publish layer could be wrong if retries are designed in.

Instead, verify:
- At least one successful send occurred.
- Retries share the same idempotency/correlation identity per contract.
- Consumers produce only one business side effect.
- Retries stop within configured limits.
- Final state converges accurately.

### 10.4. Avoid checking call counts caused by implementation details

An implementation might invoke two internal helpers yet produce one external interaction. If helpers are outside the contract, do not lock tests to their call counts.

Place expectations at meaningful boundaries: gateways, repositories, event publishers, or public collaborators.

## 11. Verifying Order and Interaction Sequences

### 11.1. When order is meaningful

Ordering needs checking when it affects correctness:

- Check permissions before reading protected data.
- Persist data before emitting events per contract.
- Confirm inventory before accepting orders.
- Verify signatures before processing callbacks.
- Complete transaction before sending success notifications.

Example payment flow:

~~~text
validate_order()
    -> reserve_inventory()
    -> request_payment()
    -> confirm_order()
    -> publish_order_created()
~~~

Actual order must match design and contract. A system using a transactional outbox might save the order and event in the same transaction and have a publisher relay the event after commit—not necessarily calling the broker within the same call stack.

### 11.2. When order should not be verified

If two independent interactions can occur in any order, ordering assertions make tests brittle.

Examples include emitting two independent metrics or reading two configurations with no causal dependency. If business outcomes do not depend on order, verify that both interactions occurred rather than enforcing order.

### 11.3. Keep sequence checks readable

A test that verifies ordering should express the sequence at the contract level, not check every internal call. Record an event list or call log and compare key milestones.

## 12. Spies and Mocks in Asynchronous Processing

Asynchronous interactions arise when components enqueue messages, register callbacks, launch background jobs, or await external services.

### 12.1. Do not verify too early

If a call runs in the background, asserting immediately after invoking the action may run before the interaction occurs.

You need to:
- Wait for a completion condition with a timeout.
- Await the future/promise if provided by the API.
- Drain the test queue or run a controlled test worker.
- Use synchronization points rather than fixed sleeps.
- Set explicit timeouts to prevent hung tests.

### 12.2. Verifying callbacks

Examples:
- Callback registered successfully.
- Callback receives the right transaction ID.
- Callback is processed only once under idempotency policy.
- Callback errors are logged and retried per rules.

A spy can record that the callback was invoked. A mock can simulate successful, failed, or delayed callbacks. Also inspect business state after the callback runs.

### 12.3. Controlling time and retries

Mock clocks or test schedulers can help test retries without waiting in real time. Verify:
- Number of retries.
- Wait intervals per policy.
- Stopping upon success.
- Not retrying unrecoverable errors if specified by contract.
- No duplicate side effects created.

Avoid long sleeps or relying on real schedules, as tests become slow and flaky.

## 13. Spies/Mocks for Error and Security Flows

### 13.1. Failures from dependencies

A mock can simulate:
- Timeouts.
- Connection refused.
- Rate limits.
- Invalid responses.
- Authentication errors.
- Exceptions.
- Service temporarily unavailable.

Tests must verify the component:
- Returns an appropriate error.
- Does not leak sensitive data.
- Retries or does not retry per policy.
- Does not create incorrect side effects.
- Keeps state consistent.
- Records required telemetry.

### 13.2. Verifying non-invocation when unauthorized

A security example:

~~~text
data_service_mock.expect_never("read_sensitive_record")

result = controller.get_record(
    user = user_without_permission,
    record_id = protected_record_id
)

assert result.status == "FORBIDDEN"
data_service_mock.verify_expectations()
~~~

Expecting no call to the data service is valid if the architecture mandates checking permissions before accessing data. If the design lets the service enforce authorization itself, the test should verify that actual boundary rather than imposing an assumed architecture.

### 13.3. Do not replace real security testing with mocks

A mock can verify that a component passes identity or invokes an authorization collaborator, yet does not prove:
- Permission configuration in the real system is right.
- Tokens are validated properly.
- No alternate access paths exist.
- Data is protected at the storage layer.
- Identity provider integration works properly.

Combine unit/component tests with appropriate integration and security testing.

## 14. Choosing Spy, Mock, or Another Verification Style?

| Testing Question | Suitable Approach | Rationale |
| --- | --- | --- |
| Does a function return the right value for known inputs? | State assertion, no double needed if dependency-free | Output is direct evidence |
| With what arguments was a collaborator called? | Spy | Observes call history |
| Must an external dependency return controlled success/failure? | Mock or stub | Isolates and simulates behavior |
| Is an event emitted exactly once? | Mock or spy at event publisher | Verifies cardinality and payload |
| Need to test logic with a simple in-memory implementation? | Fake | Realistic enough behavior without external systems |
| Need to confirm real API and client compatibility? | Contract/integration test | Mocks do not prove real integration |
| Need to confirm user flows across multiple services? | System/end-to-end test | Evidence needed across integrated system |

A balanced common strategy:
- Unit tests focusing on logic using state assertions and stubs/fakes.
- Boundary interaction tests using mocks/spies when a contract requires verification.
- Integration tests checking compatibility with real services or representative environments.
- End-to-end tests confirming selected critical user journeys.

## 15. Common Mistakes

| Mistake | Consequence | How to Improve |
| --- | --- | --- |
| Mocking every collaborator | Tightly couples tests to internal structure with little real verification | Replace only dependencies needing control |
| Verifying every helper call | Small refactors break tests despite unchanged behavior | Verify contracts at meaningful boundaries |
| Spying on a production service with side effects | Sends emails, charges money, or writes unintended data | Use sandboxes/fakes or mocks at outer boundaries |
| Only checking that a method was called | Misses wrong arguments or wrong call counts | Check important data and cardinality |
| Overly broad matchers | Tests pass even when wrong data is sent | Check fields that govern behavior |
| Unfounded expectations | Locks tests to author assumptions | Ground in requirements and contracts |
| Unrealistic mock responses | Tests pass while real integration fails | Sync mocks with contracts and run contract tests |
| Unnecessary ordering checks | Brittle tests impeding refactoring | Verify order only when causally meaningful |
| Forgetting to verify expectations | Expected interactions may go unchecked | Use automatic verification or explicit assertions |
| Sharing mocks across multiple tests | History and expectations leak | Create fresh or reset explicitly per test |
| Ignoring async execution | Assertions run before interactions complete | Await or wait for condition with timeout |
| Retrying until pass | Masks flaky defects | Record each run and investigate root cause |
| Confusing call count with side-effect count | Wrong conclusions in retry systems | Verify both interactions and final business state |

## 16. Practice Exercise: Verifying Interactions on Order Cancellation

### Context

A system lets customers cancel orders before handover to the shipping carrier. On successful cancellation:

- OrderService updates order status to CANCELLED.
- InventoryService releases reserved quantities.
- NotificationPublisher emits an OrderCancelled event.
- If the order has already been delivered, direct cancellation is rejected.
- If updating status fails, the successful cancellation event must not be emitted.

### Tasks

1. Identify interactions belonging to the contract to verify.
2. Choose mock or spy for InventoryService and NotificationPublisher; explain why.
3. Write the successful cancellation test case, checking call counts and passed data.
4. Write the rejection test case for a delivered order, verifying forbidden interactions do not happen.
5. Write the test case when saving CANCELLED status fails.
6. List state assertions needed alongside interaction verification.
7. Point out assertions that would make tests brittle if verifying implementation too deeply.

### Analysis Hints

**1. Interaction contract**

- On valid cancellation, release the exact line items and quantities.
- Emit one OrderCancelled event after cancellation status is confirmed.
- Do not release inventory or emit event if the order is ineligible.
- Do not emit success event if status update fails.

**2. Choosing test doubles**

- Mock InventoryService if simulating release responses and verifying issued commands.
- Mock NotificationPublisher to avoid publishing to a real broker and inspect payloads.
- A spy fits if using a safe in-memory collaborator and wanting to observe actual calls.

**3. Successful cancellation**

- Arrange: order in PROCESSING state not yet handed over; working repository; inventory and publisher replaced by mocks.
- Act: call cancel_order(order_id).
- Assert: success result; order becomes CANCELLED.
- Verify: right SKU/quantity released; publisher receives exact order ID and customer ID once.

**4. Delivered order**

- Arrange: DELIVERED order.
- Act: request cancellation.
- Assert: request rejected; status remains DELIVERED.
- Verify: inventory release not called and OrderCancelled not emitted.
- If business rules define a separate return flow, this test should not assume zero other actions occur; verify only interactions in the direct cancellation contract.

**5. Status update fails**

- Repository raises error.
- Result conveys appropriate error.
- Order is not reported as CANCELLED.
- OrderCancelled event is not emitted.
- Reservation handling depends on transaction/saga design; expected results must match the confirmed compensation contract.

**6. State assertions**

Check order state, inventory/reservation quantities, and business outcomes. Interaction assertions do not replace final-state checks.

**7. Brittle assertions**

Avoid checking call order of internal helpers like formatMessage, buildPayload, normalizeSku if they are not part of the contract. Focus on interactions with InventoryService and NotificationPublisher along with meaningful data.

## 17. Knowledge Self-Check

**Question 1.** What is a spy primarily used for?

**Answer:** Recording interactions with an object or function so methods, arguments, counts, and call order can be inspected after execution.

**Question 2.** How does a mock differ from a spy?

**Answer:** A mock is typically configured to replace dependency behavior and declare interaction expectations; a spy focuses on observing calls and may forward to a real object depending on the framework.

**Question 3.** How does state verification differ from interaction verification?

**Answer:** State verification checks state/outcomes after an action; interaction verification checks how the component communicated with collaborators.

**Question 4.** When should you verify a method was not called?

**Answer:** When non-invocation is part of the contract or required to prevent unwanted side effects, unauthorized data access, or unnecessary cost.

**Question 5.** Should you check the call order of every internal call?

**Answer:** No. Only verify order that carries business meaning or causal dependency. Unrelated internal ordering makes tests brittle.

**Question 6.** Can a spy send a real email?

**Answer:** Yes, if the spy forwards to the real implementation. Use a sandbox or safe object and understand the framework's call-through mode.

**Question 7.** Does a mock gateway returning success prove the real gateway works?

**Answer:** No. It only tests component logic against mock behavior. Contract/integration tests are needed to verify real integration.

**Question 8.** In asynchronous processing, why are await or synchronization points required?

**Answer:** To ensure interactions complete before verifying; checking too early can cause false failures or flaky tests.

## 18. Summary

Spies and mocks are two ways to verify interactions between the component under test and its dependencies:

- **Spies** record calls, arguments, counts, and order; depending on the framework, they can forward to a real object or override parts of behavior.
- **Mocks** normally replace dependencies with configured behavior and enable verifying interaction expectations.
- State verification confirms outcomes/state; interaction verification confirms communication contracts. Both complement each other.
- Check the right collaborator, method, arguments, cardinality, and order when those elements are meaningful.
- Mocks/spies must derive from requirements or contracts; mocks do not prove real services work.
- Be cautious with call-through spies as they can produce real side effects.
- With retries and async processing, distinguish call counts, message delivery counts, and business side-effect counts.
- Do not mock or verify internal details too deeply; prefer meaningful boundaries so tests survive refactoring.
- Always pair interaction verification with state assertions and appropriate integration testing.

**Practical rule:** before adding a spy or mock, state explicitly which interaction belongs to the contract and why it needs verification. If an assertion does not protect behavior meaningful to users, business rules, or system boundaries, consider dropping it to keep tests focused and maintainable.
