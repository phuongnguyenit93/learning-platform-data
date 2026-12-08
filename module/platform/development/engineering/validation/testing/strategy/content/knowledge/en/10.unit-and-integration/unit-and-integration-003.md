# Choosing State or Interaction Verification Based on Risk

In the validation testing strategy (**VALIDATION_TESTING_STRATEGY**), a unit or integration test case needs to prove meaningful system behavior. There are two common approaches: **state verification** and **interaction verification**. The first observes the result or state after execution; the second verifies that a component communicated with its dependencies in the required manner.

Neither approach is always right for every situation. When the goal is correctness of an outcome, state verification usually yields direct evidence that is less coupled to internal structure. When the goal is an independently meaningful interaction—such as sending a message exactly once, calling a payment gateway with an idempotency key, or not calling a service when input data is invalid—interaction verification may be more appropriate.

This lesson explains both approaches, how to choose based on risk, how to use mocks and test doubles, and practical examples for designing clear and stable test suites.

## 1. What Are State Verification and Interaction Verification?

### 1.1. State Verification

State verification focuses on what can be observed after an action is performed. The test case sets up initial state, invokes the behavior under test, and asserts the resulting state.

Observed state can be:

- The return value from a function or API.
- Properties of an object after processing.
- A record saved in a database.
- A business state such as an order transitioning from PENDING to PAID.
- An event or message appearing in a test queue.
- Displayed content or outcomes observable by a user.

For example, when testing discount code application, the goal is to confirm that the new total equals the expected value and the discount code state is updated properly. The test case does not necessarily need to know which internal classes the service calls to compute the result.

### 1.2. Interaction Verification

Interaction verification focuses on how a component collaborates with its dependencies. The test case verifies that a call occurred, did not occur, occurred the expected number of times, with the right arguments, or in the required order.

Checkable characteristics include:

- A dependency method was called with the right arguments.
- An operation was executed only once even when the request was retried.
- A message was published after a transaction succeeded.
- A payment service was not called when input data was invalid.
- A compensating action was called when a subsequent step failed.
- Communication steps occurred in a mandatory order.

For example, when a user pays for an order, the team may need to verify that the payment gateway receives the exact amount, currency, and idempotency key. These parameters are part of the communication contract; checking only the final order status may not prove they were sent accurately.

### 1.3. Comparing the Two Approaches

| Aspect | State Verification | Interaction Verification |
|---|---|---|
| Core question | After the action, is the outcome or state correct? | Did the component collaborate with its dependencies as required? |
| Evidence | Return values, objects, records, business states, or observable outputs. | Calls, arguments, call counts, order, or absence of calls. |
| Appropriate when | The outcome is what matters most and can be observed directly. | Communication behavior or side effects are part of the requirements. |
| Strengths | Usually less coupled to internal structure and better reflects external behavior. | Explicitly verifies contracts between a component and its dependencies. |
| Risks | May miss improper collaboration if the final state happens to be right by coincidence. | Can tightly couple tests to implementation and fail on refactoring even when behavior remains right. |
| Example | The order is persisted in the PAID state. | The payment gateway is called exactly once with the exact amount and idempotency key. |

Both approaches can be combined in the same test case if each assertion answers a distinct meaningful question. Avoid adding interaction assertions just to verify every internal call.

## 2. Choosing Verification Style by Goal and Risk

The decision should start from what needs to be guaranteed and the consequences if the behavior is wrong. Do not start with "should we use a mock?"; first define what needs to be proven.

### 2.1. When to Prefer State Verification

State verification is usually the better choice when:

- Business outcomes can be observed directly.
- Outcomes can be confirmed via return values or persisted data.
- Internal structure can change without changing the external contract.
- The goal is verifying calculations, rules, state transitions, or data consistency.
- There are no critical requirements on call counts or communication ordering.

For example, with a shipping fee calculation function, the team needs to verify the fee returned for weight, region, and delivery method. Checking that a specific service was called three times does not prove the formula is right and can couple the test to code organization.

### 2.2. When to Prefer Interaction Verification

Interaction verification is valuable when the communication itself is part of the required behavior:

- Sending notifications or events after a transaction is confirmed.
- Not sending a payment request if data validation fails.
- Calling a service exactly once to avoid duplicate transactions.
- Passing the right identifier, permissions, amount, or idempotency key to a dependency.
- Executing a compensating action when a step in a distributed workflow fails.
- Enforcing mandatory ordering among operations with side effects.
- Not accessing a sensitive dependency when authorization is denied.

For example, an email service might return success even if it sends to the wrong recipient. Interaction verification helps confirm that the recipient address and content are passed accurately to the email gateway.

### 2.3. Using Risk Levels to Decide Depth

You can evaluate a goal using these questions:

1. If wrong, how severe are the consequences for users, data, or business operations?
2. Can the final outcome be observed directly?
3. Is the interaction with the dependency part of a contract or business constraint?
4. Is there risk of bugs from missing calls, extra calls, wrong arguments, or wrong ordering?
5. Can the interaction be checked in a real integration environment, or are test doubles needed?
6. Will the assertion remain stable across reasonable implementation changes?

A low-risk rule with clear outputs usually needs only state verification. A high-consequence payment, write, or event-publishing operation may need state verification plus a few critical interaction checks.

You do not need to duplicate every check as risk increases. Add specifically the missing evidence: for example, verify data state and assert one call to the provider with meaningful arguments.

## 3. State Verification in Unit Tests and Integration Tests

### 3.1. Unit Tests: Verifying Local Rule Outcomes

Unit tests are generally suited for checking:

- Return values of calculations.
- Object state after calling a method.
- Data validation rules.
- Conditional state transitions.
- Edge-case or error handling results.

The following example checks order state after applying a discount:

~~~java
@Test
void appliesValidDiscountToOrderTotal() {
    Order order = new Order("ORD-101", 100_000);
    Discount discount = new Discount("SAVE10", 10);

    order.apply(discount);

    assertEquals(90_000, order.getTotal());
    assertEquals("SAVE10", order.getAppliedDiscountCode());
}
~~~

The goal of this test case is to verify that the total and discount code are applied accurately. The test does not need to know which internal helpers the Order object calls.

### 3.2. Integration Tests: Verifying State Persisted Across Boundaries

When an operation interacts with a database or real component, integration tests can check state after the transaction completes.

For example, when creating an order, the team can verify:

- The order record is saved with the right total.
- Order lines link properly to the order.
- Transaction status is persisted consistently.
- The transaction rolls back when a mandatory operation fails.
- Data can be read back through the repository or API.

A test that only checks that a repository method returns a mocked object does not prove that SQL statements, mappings, or database constraints work properly. If the risk lies in persistence, use a test database or suitable integration environment.

### 3.3. Verifying Final State Does Not Mean Ignoring Intermediate States

A workflow can reach a valid final state while passing through an invalid transition. For systems with auditing, permission, or integrity requirements, meaningful intermediate states must be checked.

For example, a payment transaction may transition through AUTHORIZED, CAPTURED, and SETTLED. If rules forbid transitioning directly from FAILED to SETTLED, test cases must verify that transition constraint. This can be tested with unit tests for the state machine and integration tests for persisted data.

Select intermediate states based on risk. There is no need to verify every internal step if it makes no difference in behavior or consequences.

## 4. Interaction Verification in Unit Tests and Integration Tests

### 4.1. Unit Tests: Replacing Dependencies to Verify Collaboration Contracts

In unit tests, mocks or fakes can help isolate the component under test. When the goal is verifying calls to a dependency, mocks allow observing arguments and call counts.

For example, a notification service must send a confirmation email after an order is created:

~~~java
@Test
void sendsConfirmationToTheOrderCustomer() {
    EmailGateway emailGateway = mock(EmailGateway.class);
    OrderService service = new OrderService(emailGateway);
    Order order = new Order("ORD-102", "buyer@example.test");

    service.confirm(order);

    verify(emailGateway).send(
        eq("buyer@example.test"),
        contains("ORD-102")
    );
}
~~~

This test case has a specific goal: verify that the service sends the notification to the right recipient with content containing the order ID. Checking only that the confirm method returns success does not prove the recipient is right.

However, this test does not yet prove that the email is actually delivered by the provider. It only proves that OrderService called the email gateway according to the contract the test observes.

### 4.2. Verifying Non-Invocation Can Also Be Important

Some requirements explicitly specify that a dependency must not be called under certain conditions.

For example, when a discount code is invalid, the system must not call the payment gateway:

~~~java
@Test
void doesNotChargeWhenOrderValidationFails() {
    PaymentGateway gateway = mock(PaymentGateway.class);
    CheckoutService service = new CheckoutService(gateway);

    CheckoutResult result = service.checkout(invalidOrder());

    assertEquals("INVALID_ORDER", result.getCode());
    verifyNoInteractions(gateway);
}
~~~

Here there are two distinct pieces of evidence:

- The result state indicates the request was rejected.
- The interaction assertion confirms no payment request was sent.

If only the rejection result were checked, a bug that calls the gateway before validating data could go undetected.

### 4.3. Verifying Call Counts and Ordering When Real Constraints Exist

Call counts or ordering should only be verified when they affect correctness, safety, or cost.

For example, with payments, retrying the same request can lead to duplicate transactions. The team can verify that the payment gateway receives only one request with the same idempotency key. For a workflow with compensating actions, the team can verify that the undo action is triggered when the next step fails.

Do not verify the order of every internal call. If two independent calls can swap order without affecting behavior, an ordering assertion makes the test brittle during refactoring.

### 4.4. Integration Tests: Verifying Interactions with Real Dependencies

When risk lies in real communication, integration tests should use real components or a compatible environment instead of merely verifying a mock was called.

For example:

- Send queries to a test database and verify the written data.
- Publish messages to a test message broker and verify consumer processing.
- Call APIs of internal services in an integration environment.
- Test serialization/deserialization between producer and consumer.
- Verify transaction rollback when a write step fails.

Mocks can prove that a component calls the right interface, but cannot prove network configuration, real schemas, permissions, transactions, or real service compatibility.

## 5. Avoiding Overuse of Mocks and Interaction Assertions

Interaction verification can be very useful, but over-mocking makes tests verify how code was written rather than the behavior to guarantee.

### 5.1. Signs a Test Is Overly Coupled to Implementation

A test case may be too brittle when it:

- Verifies every internal call even without requirements about them.
- Checks ordering of calls that have no business dependency.
- Mocks so many layers that no real behavior is executed.
- Fails when renaming or splitting a class even though external behavior is unchanged.
- Uses call-count verification instead of checking real outcomes.
- Duplicates implementation details in test setup and assertions.

For example, if a fee calculation method is refactored from two helper calls into one, the test should fail only if the pricing rule or communication contract changed. If the test fails solely because the helper call count changed, that assertion may be checking internal details.

### 5.2. Using the Right Type of Test Double

| Test Double | Purpose | When Appropriate |
|---|---|---|
| Dummy | Passed in but does not participate in the behavior under test. | Needed to satisfy a method signature while the value is unused. |
| Stub | Returns predefined data. | Need to control dependency responses to test component outcomes. |
| Fake | Simple implementation with limited real behavior. | Need a lightweight dependency, such as an in-memory repository. |
| Mock | Allows verifying calls, arguments, and call counts. | Interaction is part of a critical requirement or constraint. |
| Spy | Wraps a real object and records selected interactions. | Need to observe calls while still running real behavior selectively. |

Do not choose a mock just because a framework supports it. Choose a test double based on the question to answer. If the goal is checking a calculation outcome, direct inputs usually suffice. If the goal is reacting to a payment service timeout, a stub can simulate the error; if the goal is verifying the payment gateway is called once, a mock may fit.

### 5.3. Avoid Mocking the Object Under Test

Mocking the object under test can cause a test to verify only mock configuration without executing the logic to verify. Instantiate a real object of the unit under test and replace external dependencies with test doubles when needed.

For example, when testing CheckoutService, create a real CheckoutService with a mocked PaymentGateway. Then CheckoutService's orchestration logic actually runs, and the test can observe the interaction contract.

### 5.4. Do Not Use Interaction Assertions as a Substitute for Integration Evidence

If the goal is ensuring data is durably persisted, verifying that repository.save was called is insufficient. You must verify that the data actually exists after the operation. If the goal is ensuring a message consumer processes an event, verifying that the publisher was called does not prove the consumer received and processed the message.

Place assertions at the boundary that proves the risk: state assertions for persisted data; integration tests for communication; contract tests for schemas; end-to-end tests for user journeys.

## 6. Workflow for Choosing Verification Style

You can apply the following workflow for each testing goal.

### Step 1: Write the Goal as Behavior to Guarantee

Example: "When payment is confirmed, the order transitions to PAID and the system emits a PaymentCompleted event."

This goal contains both a state outcome and a communication side effect.

### Step 2: Identify Observable Evidence

List what needs to be checked:

- Order status after the operation.
- Stored transaction details.
- Event emitted with the right order ID and transaction ID.
- Event not emitted if the transaction fails.

### Step 3: Assess Risk If Behavior Is Wrong

If order status is wrong, users may not receive goods or may be overcharged. If an event is emitted twice, downstream services may send duplicate notifications or process the order twice. These are risks with different consequences and may require different assertions.

### Step 4: Choose Primary Level and Verification Style

- Unit tests verify state transitions and event-emission decision logic.
- Unit tests with mocks verify the event is emitted once when that is the component's contract.
- Integration tests verify state is saved and events flow through real messaging mechanisms.
- Representative end-to-end tests verify the user sees the paid order.

### Step 5: Check Stability and Diagnosability

Do assertions depend on internal details? When they fail, can the team pinpoint the root cause? Can state be checked directly instead of tracking many calls? Is an integration test needed to verify real dependency behavior?

### Step 6: Document the Rationale for Key Assertions

For interaction checks regarding call counts, ordering, or non-invocation, briefly document the constraint or risk the assertion protects. This helps maintainers understand why the check must exist.

## 7. Combined Example: Order Processing and Payment

Suppose CheckoutService performs these steps:

1. Validate cart and purchase eligibility.
2. Calculate total amount.
3. Send payment request to PaymentGateway.
4. Save transaction result.
5. Transition order to appropriate status.
6. Emit event for downstream services.

You should not use a single assertion style for every behavior. The following matrix illustrates how to choose:

| Goal | Appropriate Verification Style | Reason |
|---|---|---|
| Total matches discount rules | State verification in unit tests | Calculation result is directly observable. |
| Invalid orders are not charged | State assertion and interaction verification | Must confirm rejection outcome and ensure gateway is not called. |
| Gateway receives right amount and idempotency key | Interaction verification in unit tests | Communication parameters are part of the contract. |
| Transaction and order are persisted consistently | State verification in integration tests | Requires evidence from real database and transactions. |
| Duplicate callbacks do not create duplicate payments | State verification with selective interaction checks | Must confirm final state and duplicate-handling constraint. |
| PaymentCompleted event is emitted after success | Interaction verification in unit tests; integration tests for messaging | Event emission is a critical side effect and requires testing the real delivery pipeline. |
| User sees accurate payment status | End-to-end state verification | This is the final outcome the user experiences. |

A unit test might look like this:

~~~java
@Test
void chargesOnceAndPublishesPaymentEventAfterSuccessfulValidation() {
    PaymentGateway gateway = mock(PaymentGateway.class);
    EventPublisher publisher = mock(EventPublisher.class);
    CheckoutService service = new CheckoutService(gateway, publisher);

    when(gateway.charge(any()))
        .thenReturn(PaymentResult.approved("TX-901"));

    CheckoutResult result = service.checkout(validOrder());

    assertEquals("PAID", result.getOrderStatus());
    verify(gateway, times(1)).charge(argThat(request ->
        request.amount().equals(new Money(120_000, "VND"))
            && request.idempotencyKey().equals("ORD-901")
    ));
    verify(publisher, times(1)).publish(argThat(event ->
        event.type().equals("PaymentCompleted")
            && event.orderId().equals("ORD-901")
    ));
}
~~~

This example illustrates combining state and interaction assertions in a single case with a clear goal. In a real system, verifying durable state persistence and message delivery to consumers still requires appropriate integration tests.

## 8. Quick Decision Matrix

| Situation | Primary Choice | Can Be Supplemented By |
|---|---|---|
| Pure calculation function | State / return value | Interaction check only when a dependency call contract exists. |
| State transition rule | Object state | Event-emission call check if events are required. |
| Data persistence | State read back from data store | Transaction or repository call checks when needed for diagnostics. |
| Calling payment service | Interaction and outgoing arguments | Saved transaction state via integration tests. |
| Sending notifications | Interaction on recipient and content | Send request status or adapter result if applicable. |
| Rejecting invalid inputs | Error outcome | Verifying no dangerous side effects occurred. |
| Message broker communication | Interaction in unit tests; processing state in integration tests | Contract tests for schemas and compatibility. |
| User journey | Displayed state or outcome | Selected interaction checks at high-risk boundaries. |

This matrix is a guide, not a mandatory rule. One situation may require both verification styles if they protect two different aspects.

## 9. Common Mistakes

- **Checking only final state:** can miss that a sensitive service was called wrongly or an unwanted side effect occurred.
- **Checking only mock calls:** proves calls were made but does not prove business outcomes or accurate data persistence.
- **Mocking every dependency:** tests become overly isolated and stop testing critical integration boundaries.
- **Verifying every internal call:** tests depend on implementation structure and break easily on refactoring.
- **Checking unnecessary call ordering:** reduces flexibility even when ordering does not affect outcomes.
- **Failing to verify non-invocation:** can miss dangerous side effects when inputs are invalid or access is denied.
- **Confusing mocks with real integration:** mocks do not verify networking, configuration, real schemas, or provider behavior.
- **Using the same assertion style for every risk:** each goal needs evidence suited to the consequences of failure.

## 10. Pre-Completion Review Checklist

- [ ] Test goal is stated as a specific behavior or constraint.
- [ ] The team has identified observable state or outcomes.
- [ ] Critical interactions are identified based on contracts and risks.
- [ ] State assertions are preferred when outcomes provide direct evidence.
- [ ] Interaction assertions check only meaningful calls, arguments, counts, or ordering.
- [ ] Necessary cases verify that dependencies are not called.
- [ ] Mocks, stubs, fakes, and spies are chosen for the right purpose.
- [ ] Integration tests verify boundaries that unit tests cannot prove.
- [ ] No over-mocking or checking implementation details outside the contract.
- [ ] Each critical assertion has a rationale tied to a requirement or risk.
- [ ] Tests are stable, diagnosable, and avoid redundant evidence.

## Conclusion

State verification answers whether the outcome after an action is correct; interaction verification answers whether a component collaborated with its dependencies according to contract. Prefer state when outcomes can be observed directly, and use interaction verification when calls, arguments, counts, ordering, or non-invocation matter for risk. When combining both approaches deliberately across unit and integration tests, the team can produce strong evidence while keeping test suites stable, maintainable, and focused on behaviors that truly matter.
