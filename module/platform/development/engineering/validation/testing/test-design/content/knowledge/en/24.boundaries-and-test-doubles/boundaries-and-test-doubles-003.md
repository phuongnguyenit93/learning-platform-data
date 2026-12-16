# Designing State Observation vs. Interaction Verification

In **VALIDATION_TESTING_TEST_DESIGN**, a test case must prove that the system performs the required behavior accurately. When testing a component that collaborates with services, repositories, queues, or integration gateways, the designer must choose an appropriate observation strategy. You can inspect state or results after an action executes, or verify that the component called its collaborators properly.

**State verification** verifies observable outcomes after an operation, such as return values, saved records, order status, or balances. **Interaction verification** verifies calls made to collaborators, such as sending a message with the right content, calling a payment gateway with the exact amount, or avoiding a service call when preconditions are unmet.

Both approaches answer different questions. An operation may produce the right final state while calling an external service the wrong number of times; conversely, a collaborator may be invoked with the right arguments while the final business outcome is still wrong. Good test design identifies which contract needs protection and places assertions at meaningful boundaries.

After this lesson, learners will be able to:

- Distinguish state verification from interaction verification.
- Identify behaviors to verify at boundaries between a component and its collaborators.
- Choose state assertions, interaction assertions, or a combination of both.
- Use stubs, mocks, spies, and fakes for their intended roles.
- Determine when to verify call counts, arguments, order, or non-invocation.
- Avoid tests coupled to internal implementation details.
- Design tests for side effects, asynchronous processing, and integration errors.
- Combine unit tests with integration or contract tests to verify test double fidelity.

## 1. Two Ways of Asking Questions When Testing

When an action is executed, a tester can ask:

- **What outcome occurred?** This is the focus of state verification.
- **How did the component collaborate externally?** This is the focus of interaction verification.

For example, when confirming an order:

- State observation: the order transitions to CONFIRMED, the total is saved properly, and inventory is reserved per rules.
- Interaction verification: the payment gateway receives the exact amount, inventory receives the reservation request, and a confirmation notification is sent to the right address.

If a test checks only the CONFIRMED status, it might miss the system sending two payment requests. If it checks only that the payment gateway was called, it might miss that the order was never saved or was saved in the wrong state.

### State Verification

State verification checks observable state after executing an action:

- Return value.
- Saved records or data.
- Object state.
- Balances, totals, or quantities.
- Emitted or displayed content when that is the component's output.

Example:

~~~text
act: orderService.confirm(orderId)

assert:
    order.status == CONFIRMED
    order.confirmedAt is present
    order.total == expectedTotal
~~~

### Interaction Verification

Interaction verification checks how a component calls a collaborator:

- Whether it was called or not.
- Which method or port was called.
- Whether arguments are right.
- How many times it was called.
- Whether call order is right when order is part of the contract.
- Whether calling was avoided when conditions were unmet.

Example:

~~~text
act: orderService.confirm(orderId)

verify:
    paymentGateway.capture(orderId, expectedAmount)
    called exactly once
~~~

Here, the test verifies an interaction at the payment gateway boundary. It does not by itself prove the provider actually captured funds; that requires integration tests or other evidence.

## 2. State and Interaction Are Two Distinct Types of Evidence

State verification generally focuses on postconditions. Interaction verification focuses on collaboration contracts. One does not automatically replace the other.

| Aspect | State verification | Interaction verification |
|---|---|---|
| Question | Is the final outcome right? | Was the collaborator called properly? |
| Evidence | Values, records, state, outputs | Calls, arguments, counts, ordering |
| Typical assertion | status equals CONFIRMED | capture called once with exact amount |
| Common tools | Assertions on objects, repositories, or responses | Mocks/spies and verify |
| Risk when overused | Can miss required side effects | Tests easily couple to implementation structure |
| Best suited for | Observable business outcomes | Collaboration contracts or external effects needing control |

### Right State but Wrong Interaction

For instance, an order ends up in CONFIRMED status, yet the service sent two capture requests. If the test checks only state, the duplicate-charge defect can slip through.

### Right Interaction but Wrong State

For instance, the payment gateway was called exactly once with the right amount, yet the repository failed to save the CONFIRMED status. If the test only verifies the call, it passes even though the business outcome was never completed.

### When Both Are Needed

For operations with critical financial or data consequences, it is often necessary to check both:

- Collaboration behavior at the boundary.
- Resulting state and post-operation invariants.

There is no need to verify every internal call. Only verify interactions that matter to the contract or risk.

## 3. Identifying Boundaries to Observe

A boundary is where the component under test exchanges data or control with another component. Examples:

- Service calling a repository.
- Application calling a payment gateway.
- Consumer processing a message from a queue.
- Processor calling an email service.
- API calling an identity provider.
- Component passing data to an external adapter or client.

### Starting from Business Behavior

Before writing verifications, determine:

1. What is the component under test responsible for?
2. Which components fall outside that responsibility?
3. Which interactions are mandatory per the contract?
4. Which outcomes must be observable after the action?
5. Which effects must not occur if conditions fail?

For example, OrderService is responsible for checking confirmation preconditions and orchestrating steps. PaymentGateway is responsible for communicating with the payment provider. Testing OrderService can verify the gateway is called according to contract while checking that order state updates based on the simulated gateway outcome.

### Not Confusing Business Boundaries with Internal Details

Calling a private helper, invoking an internal method, or checking the order of small helper functions is not necessarily a contract. If the structure is refactored without changing external behavior, tests should continue passing.

Prioritize meaningful boundaries:

- Payment gateways.
- Repositories or transaction boundaries when verifying persistence.
- Message publishers/consumers.
- Authentication or authorization services.
- Adapters to external systems.

### Boundaries Can Have Multiple Layers

An order-creation API may pass through controller, application service, domain service, repository, and message publisher. Unit tests usually isolate one layer; integration tests check a group of real components. Pick the layer according to the question to answer rather than trying to check everything in a single test.

## 4. Test Doubles and Their Roles

A test double is an object substituting for a real collaborator in a test. Each type serves a different purpose.

| Type | Primary role | Example |
|---|---|---|
| Dummy | Passed in but never used | A required parameter in a constructor |
| Stub | Returns configured data | Gateway returning CAPTURED |
| Fake | Simple implementation with real behavior | In-memory data repository |
| Spy | Records calls for later inspection | Publisher recording sent messages |
| Mock | Configured with interaction expectations and verified | Gateway must receive capture with exact arguments |

A library might use the word "mock" for several kinds of test doubles. What matters is distinguishing roles in test design.

### Stub

A stub supplies predefined responses to steer execution paths:

~~~text
paymentGateway.capture(...)
    returns CAPTURED
~~~

A test can use a stub to check how OrderService handles a success outcome. A stub does not necessarily verify whether the call occurred the right number of times.

### Mock

A mock allows declaring expectations:

~~~text
expect paymentGateway.capture(
    orderId = "ORD-100",
    amount = 195000
).once()
~~~

When expectations are unmet, the test fails. A mock fits when the call itself is what must be verified.

### Spy

A spy records calls while potentially delegating to real or configured behavior:

~~~text
publisherSpy.publish(message)

assert publisherSpy.messages.count == 1
~~~

A spy is helpful when inspecting emitted messages without turning every interaction into a rigid upfront expectation.

### Fake

A fake has simple yet genuinely working behavior, such as an in-memory repository. Fakes help tests read and write data through an interface resembling the real component, though they do not necessarily simulate full database transactions, locking, or constraints.

Fakes fit fast tests, yet properties relying on a real database still require integration tests.

### Dummy

A dummy is provided solely to satisfy a call signature. If a test starts needing to inspect a dummy's behavior, that object is probably no longer a dummy.

## 5. Choosing State Verification or Interaction Verification

Choose based on the meaning of the behavior being protected.

### Prefer State Verification When

- The business outcome is directly observable.
- A fake or test repository can inspect persisted data.
- Collaboration details do not matter as long as the outcome is right.
- You want tests resilient to refactoring.
- Behavior can be verified via postconditions or invariants.

Example: after applying a promo code, the order total and promo status must be right. There is no need to verify each internal helper was called.

### Prefer Interaction Verification When

- The interaction is part of the contract.
- Side effects must be guaranteed to occur or not occur.
- Arguments sent to external systems must be verified.
- Real outcomes cannot be observed directly inside a unit test.
- Idempotency, call count, or ordering at a boundary must be verified.

Example: if payment is declined, do not send another capture request or emit a shipping message.

### Use Both When

- One action updates state and calls an external service.
- A side effect carries major consequences.
- State could end up right by coincidence even though the interaction was wrong.
- A right interaction does not guarantee data was saved properly.

Example: verify that a refund record is created accurately and the payment gateway receives only one refund command with the calculated amount.

### When Not to Verify Interactions

Do not verify a call simply because it is easy to mock. If that call is an internal detail with no impact on the contract, verifying it couples the test to the implementation.

For example, if OrderService is refactored from calling two helpers to calling one helper while final state and external interactions stay right, tests should not fail just because internal helper call counts changed.

## 6. Verifying Call Counts, Arguments, and Call Order

Interaction verification can check multiple dimensions. Every assertion needs justification from requirements or integration contracts.

### Invocation vs. Non-Invocation

Verifying a mandatory call:

~~~text
verify notificationPublisher.publish(confirmation).once()
~~~

Verifying a forbidden call:

~~~text
verify shipmentGateway.create(any()).never()
~~~

Example: an order with failed payment must not create a shipment. This is a meaningful interaction check because it guards against an external side effect.

### Arguments

Argument checks should reflect business data:

- Exact order ID.
- Exact amount and currency unit.
- Exact customer identifier.
- Preserved idempotency key.
- Message containing matching version and correlation ID.

Do not merely verify "capture was called." If the amount is wrong, the call still happened yet the business operation is broken.

### Call Counts

Verify call counts when specified by the contract:

- Only one capture command per operation.
- No duplicate messages under the same idempotency key.
- Retry up to the maximum allowed attempts.
- Do not call the gateway when validation fails.

Do not assume every method is called strictly once. An adapter may retry per policy. If retry count is an internal detail outside the contract, check the final idempotent effect rather than transport call count.

### Call Order

Verify order when order affects correctness:

- Authenticate/authorize permissions before reading sensitive data.
- Check stock before reserving items.
- Confirm payment before handing off to fulfillment.
- Persist outcome before emitting events if the contract requires a transactional outbox.

If two independent calls can execute concurrently, tests should not enforce an unguaranteed order.

### Do Not Enforce Order Just Because Code Currently Runs That Way

A test may observe A called before B in a run, even though the architecture makes no guarantee of that order. Overly tight assertions create flaky tests or block valid optimizations.

## 7. Example: Order Confirmation with a Payment Gateway

Suppose the rules are:

- The order must be valid before payment.
- The gateway is called with the exact order ID, amount, and idempotency key.
- When the gateway returns CAPTURED, the order moves to CONFIRMED.
- When the gateway declines, the order does not move to CONFIRMED and no shipment is created.

### State Verification for the Success Branch

~~~text
given:
    order.status = PENDING_PAYMENT
    order.total = 195000
    paymentGateway returns CAPTURED

when:
    orderService.confirm(order.id)

then:
    order.status == CONFIRMED
    order.paymentStatus == CAPTURED
~~~

### Interaction Verification for the Same Branch

~~~text
verify paymentGateway.capture(
    order.id,
    195000,
    order.idempotencyKey
).once()
~~~

### State Verification for the Declined Branch

~~~text
given:
    order.status = PENDING_PAYMENT
    paymentGateway returns DECLINED

when:
    orderService.confirm(order.id)

then:
    order.paymentStatus == DECLINED
    order.status != CONFIRMED
    shipmentRepository contains no shipment for order.id
~~~

### Interaction Verification for the Declined Branch

~~~text
verify paymentGateway.capture(...).once()
verify shipmentGateway.create(any()).never()
~~~

Combined tests show:

- The gateway was called with the right data.
- The gateway result was handled properly.
- Order state reflects the outcome.
- No shipping side effect was created when payment failed.

If the test uses a mock for the repository, it does not yet prove real database transactions and constraints. Integration tests at the persistence layer are still needed.

## 8. Example: Sending Notifications and Checking Messages

Suppose when an order is confirmed, the system emits an OrderConfirmed event, and a notification consumer subsequently sends an email.

### Two Different Boundaries

- OrderService is responsible for emitting the confirmation event.
- NotificationService is responsible for turning the event into an email.

An OrderService test can check:

~~~text
verify eventPublisher.publish(
    OrderConfirmed(orderId, customerId, total)
).once()
~~~

A NotificationService test can supply a sample event and verify state or the email gateway call:

~~~text
given:
    event = OrderConfirmed(...)

when:
    notificationService.handle(event)

then:
    verify emailGateway.send(
        expectedRecipient,
        expectedTemplate,
        expectedVariables
    ).once()
~~~

If the email gateway can be swapped for a fake, the test can inspect the email written to a simulated outbox. To ensure real protocol or template compatibility, add integration or contract tests.

### Do Not Check Non-Contract Internal Fields

If the event contract guarantees only orderId, customerId, and total, do not assert on debug fields or unpublished internal property ordering. Verify only the schema and required business data.

## 9. Side Effects, Transactions, and Atomicity

An action may update data and invoke multiple collaborators. When a step fails, the system must guarantee the outcome per policy: rollback, retry, compensation, or transitioning to a pending state.

### State Verification

Check state after both success and failure:

- Data is committed completely.
- No partial records violate the contract.
- Balances or stock are not altered unexpectedly.
- State reflects the accurate integration outcome.

### Interaction Verification

Check:

- Which commands external ports received.
- Whether subsequent steps were called after an error.
- Whether events were emitted before commit in violation of the contract.
- Whether retry or compensation was triggered when needed.

### Real Transactions Cannot Be Proven by Mocks Alone

A unit test can verify that a service asks a repository to save data and skips subsequent steps when the repository returns an error. However, it does not prove the database rolls back properly when a real transaction fails across multiple statements.

To test atomicity, you need integration tests with a real transaction manager and data store, or a boundary test capable of observing real commit/rollback state.

### Outbox and Message Delivery

With a transactional outbox, what usually needs protection is:

- Business changes and outbox records commit in the same transaction.
- The publisher only sends events from committed outbox entries.
- Retries do not drop events.
- Consumers handle duplicates according to idempotency policy.

Unit tests can verify calls and model state. Integration tests must verify real transactions and database behavior.

## 10. Handling Asynchronous Behavior and Retries

With queues, callbacks, and background jobs, interactions can happen late or repeatedly. Simple synchronous assertions should not be applied to eventual behavior.

### State Verification After Convergence

Instead of sleeping a fixed duration and reading state, wait for a bounded condition:

~~~text
wait until:
    order.status == CONFIRMED

assert:
    order.paymentStatus == CAPTURED
~~~

The wait limit must suit the test environment and contract. If it times out, fail with diagnostics showing the observed state.

### Interaction Verification for Retries

If policy permits at most three send attempts:

~~~text
verify outboundClient.send(...)
    called at most 3 times
~~~

If retries are an internal detail and the contract only demands one ultimate business effect, prefer verifying the idempotent outcome rather than transport call counts.

### Duplicate Events and Ordering

Tests should determine:

- Does a consumer receiving the same message twice produce duplicate effects?
- Are out-of-order messages rejected, buffered, or reprocessed?
- Do retries preserve correlation IDs and idempotency keys?
- Once processing finishes, is the final state right?

Interaction verification inspects messages and boundary calls; state verification inspects post-processing effects.

## 11. Avoiding Over-Mocking and Brittle Tests

Over-mocking happens when a test replaces too many collaborators or verifies too many internal calls. Tests can pass even when real behavior is broken, or fail solely due to a contract-preserving refactor.

### Signs of Over-Mocking

- Every class is mocked, even simple domain logic.
- Tests declare a long chain of internal expectations.
- Merely renaming a helper or reordering calls breaks tests.
- Tests verify private methods or internal function call counts.
- No tests run through a real adapter or repository.
- Outcomes are checked mainly through mock expectations without business postconditions.

### How to Reduce It

- Keep domain logic real in unit tests when it is lightweight and deterministic.
- Use fakes for repositories or clocks where appropriate.
- Mock at boundaries with external systems or side effects requiring control.
- Assert business outcomes first; verify only essential interactions.
- Add integration tests for boundaries that fakes cannot simulate.
- Do not verify call order or counts unless mandated by the contract.

### Tests Must Survive Refactoring

If an implementation changes from two repository reads to one cached read while outcomes and integration contracts remain unchanged, state-based tests should keep passing. Test repository interaction counts only if read frequency or consistency guarantees are actual requirements.

## 12. Verifying Test Double Fidelity

Test doubles enable isolation, yet they can misrepresent the real component.

### Risks of Stubs

A stub might always return success even though the real service can error, time out, or return malformed payloads. Tests need failure branches and integration tests.

### Risks of Fakes

A fake repository may fail to enforce:

- Unique constraints.
- Foreign keys.
- Transaction isolation.
- Locking and concurrency.
- Database collation rules or data types.

Do not use fakes to conclude these behaviors have been verified.

### Risks of Mocks

Mocks check calls as configured by the test. They may confirm code passes expected arguments without proving the external system understands that payload.

### Contract Tests

Contract tests verify that consumer and provider agree on the interface:

- Field names and types.
- Enum values.
- Required/optional rules.
- Error codes and response structures.
- Idempotency or versioning semantics if part of the contract.

Contract tests complement interaction verification, especially when an adapter communicates with a service owned by another team.

### Test Selection Matrix

| Question | Appropriate test |
|---|---|
| Does the service update state accurately? | Unit test with state assertions |
| Does the service call the gateway with exact arguments? | Unit test with mock/spy |
| Does the real repository roll back transactions? | Integration test |
| Is the payload compatible with the provider? | Contract test |
| How does the queue handle duplicate messages? | Integration or stateful test with an appropriate queue |
| Does the system converge properly after async events? | Integration test with state assertions and wait conditions |

## 13. Process for Designing Assertions at Boundaries

1. **Identify business behavior:** write preconditions, action, and postconditions.
2. **Draw the boundary:** identify the component under test and its collaborators.
3. **Classify evidence:** state, output, calls, counts, arguments, or order.
4. **Choose test doubles:** stub, fake, spy, or mock by goal.
5. **Write state assertions:** check meaningful outcomes and invariants.
6. **Write interaction assertions:** verify only calls tied to the contract or risk.
7. **Cover error branches:** verify side effects do not occur when preconditions fail.
8. **Review async and transactions:** define observation timing, retries, and rollbacks.
9. **Add integration/contract tests:** verify fidelity of critical boundaries.
10. **Review maintainability:** ensure tests do not depend on unnecessary internal details.

## 14. Test Case Templates for State and Interaction

### Behavior Specification Template

| Field | Content |
|---|---|
| Requirement / Rule ID | Source requirement or rule |
| Component under test | Component being tested |
| Boundary | Collaborator or integration port |
| Preconditions | Initial state and data |
| Action | Triggering action |
| State assertions | State or outcomes that must hold |
| Interaction assertions | Calls, arguments, counts, or order |
| Forbidden effects | Effects that must not occur |
| Test double | Stub, fake, spy, or mock |
| Evidence | Response, record, call, or event |

### Test Case Template

~~~text
Test ID:
Name:
Requirement / Rule / Risk ID:
Component under test:
Boundary:

Test double:
- Type:
- Response configuration:

Preconditions:
Input:
Action:
1.
2.

State verification:
- Return value:
- State:
- Data:
- Invariants:

Interaction verification:
- Collaborator:
- Method/port:
- Arguments:
- Call count:
- Order (if part of contract):
- Forbidden call:

Expected result:
Evidence:
~~~

### Traceability Matrix

| Requirement / Rule | State assertion | Interaction assertion | Test ID |
|---|---|---|---|
| RULE-ORDER-01: Order confirmed after payment | order.status = CONFIRMED | capture with exact order, amount, and key | TC-BOUND-ORDER-01 |
| RULE-ORDER-02: No shipment on payment failure | No shipment; order not CONFIRMED | shipmentGateway.create not called | TC-BOUND-ORDER-02 |
| RULE-EVENT-01: Emit confirmation event | Outbox has committed OrderConfirmed | publisher emits contract-compliant event | TC-BOUND-EVENT-01 |
| RULE-REFUND-01: Do not refund above captured total | refund total does not exceed captured amount | gateway receives exact refund amount | TC-BOUND-REFUND-01 |

A single requirement may need multiple tests for success, failure, and retry branches. Not every test must include both state and interaction assertions if one type of evidence is sufficient for the goal.

## 15. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Checking only final state | Misses duplicate side effects or wrong arguments | Add interaction assertions at critical boundaries |
| Verifying only mocks | Does not prove business outcome is right | Check state and invariants after the action |
| Mocking every class | Tests couple to structure and under-test integration | Keep domain logic real; substitute at necessary boundaries |
| Verifying internal methods | Refactors break tests despite unchanged behavior | Verify observable contracts |
| Checking unjustified call counts | Overly rigid tests block valid retries | Verify counts only when required |
| Enforcing unguaranteed call order | Flaky tests or constraints on valid implementations | Verify only business-meaningful ordering |
| Using fakes instead of real DBs for transactions | Misses constraint and rollback bugs | Add integration tests |
| Using stubs that only return success | Misses timeouts, errors, and declines | Configure multiple responses and failure branches |
| Treating mocks as proof of provider compatibility | Payloads may violate the real contract | Add contract tests |
| Not checking effects on rejection | May leave partial data | Assert no unexpected side effects |
| Waiting for async with fixed sleep | Slow and flaky tests | Wait on bounded conditions |

## 16. Pre-Completion Checklist

- [ ] Component under test and boundary are identified.
- [ ] Business behavior and postconditions are clearly described.
- [ ] State verification, interaction verification, or both are chosen per goal.
- [ ] State assertions verify outcomes meaningful to the user or contract.
- [ ] Interaction assertions check only collaborators and calls belonging to the contract.
- [ ] Test doubles are selected for their proper roles.
- [ ] Arguments, counts, and order are verified only with justification.
- [ ] Error branches check both state and forbidden side effects.
- [ ] Async behavior has explicit wait conditions and bounds.
- [ ] Transactions and database behavior are verified at the appropriate layer.
- [ ] Test doubles are not treated as replacements for integration/contract tests.
- [ ] Tests do not depend on unnecessary internal implementation details.
- [ ] Requirement ID, Rule ID, Risk ID, and Test ID are linked.

## Conclusion

State observation verifies the outcome of an action; interaction verification checks how a component collaborates across boundaries. Use state assertions when postconditions are observable, interaction assertions when calls or side effects are part of the contract, and both when full behavior protection is needed. Choose test doubles for their right roles, avoid over-mocking, and add integration or contract tests to verify what isolated tests cannot prove.
