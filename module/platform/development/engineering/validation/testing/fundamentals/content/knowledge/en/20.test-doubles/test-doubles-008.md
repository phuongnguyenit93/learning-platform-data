# Risks of Simulating Differently From Real Contracts or Coupling Too Tightly to Implementation

## Learning Objectives

Test doubles replace a dependency during testing to control data, responses, errors, and timing. As a result, tests can run fast, stably, and stay focused on the behavior of the component under test. However, a double is only a model of a dependency. If that model differs from the real system's contract or behavior, tests can pass while real integration fails. Another issue arises when tests verify too many internal details: changing implementation details while keeping behavior right still causes tests to fail.

After this lesson, learners will be able to:

- Distinguish dummy, stub, fake, spy, and mock, and choose the right type for a testing objective.
- Recognize risks when a double's responses, state, errors, timing, or protocol differ from the real dependency.
- Distinguish testing observable behavior from testing implementation details.
- Design tests grounded in contracts, integration tests, and real dependencies at an appropriate scope.
- Reduce test dependence on method names, internal call ordering, or class structure.
- Identify when to verify outcomes, when to verify interactions, and when to verify both.
- Maintain test doubles, fixtures, and contracts as the system evolves.

## 1. What Problems Do Test Doubles Solve?

A component rarely operates alone. An order service may call inventory, payment, shipping, and notification systems. When testing ordering logic, calling every real system every time would make tests slow, hard to repeat, and dependent on external service state.

A **test double** is a replacement object or component used in testing to simulate a dependency. Doubles can provide data, record calls, maintain simple state, or simulate errors.

For example, when testing order creation rules, a test can replace Payment Gateway with a stub returning a successful payment result. The team focuses on verifying that orders transition to paid status only after receiving an appropriate response.

Common benefits:

- Isolate the component under test from unstable dependencies.
- Reproduce rare conditions like timeouts, rejections, or network failures.
- Control input data and state.
- Lower test execution time and cost.
- Verify that an important interaction occurred.

Yet doubles do not by themselves prove real-system integration works properly. A test's value depends on the model's fidelity and the types of conclusions the test is used to support.

## 2. Types of Test Doubles

The names below describe common roles. Across different tools and frameworks, naming may not be completely uniform.

| Type | Role | Example |
| --- | --- | --- |
| Dummy | Passed in to satisfy a signature yet unused in the test | Empty context object |
| Stub | Returns predefined responses when called | Payment stub returning APPROVED |
| Fake | Simple working implementation without using the real system | In-memory repository |
| Spy | Records calls or arguments for later inspection | Spy recording requested email notifications |
| Mock | Defines interaction expectations and verifies those expectations | Mock requiring gateway to be called once |

### 2.1. Dummy

A dummy is typically used when a function requires a parameter that the test does not care about. Dummies should be simple and produce no side effects. If a dummy starts containing logic or affecting results, it may have turned into a different kind of double.

### 2.2. Stub

A stub provides predefined responses. For example, an exchange-rate service stub returns a fixed rate to test total calculation. Stubs are useful when testing execution branches based on dependency outcomes.

The risk is that stubs return overly predictable responses. They can omit state, errors, timeouts, or validation rules enforced by the real service.

### 2.3. Fake

A fake is a working replacement implementation that is simpler. For example, a fake repository stores records in memory instead of a database. Fakes can support basic queries and updates, yet may fail to simulate transactions, constraints, isolation, or durability of a real database.

### 2.4. Spy

A spy records how a component is used. It can help verify a required event such as sending a notification or publishing a message. However, checking too many internal calls can couple tests tightly to the current structure.

### 2.5. Mock

Mocks are typically configured with interaction expectations: which function is called, how many times, with what arguments, and in what order. This is useful when interaction itself is part of the contract, such as never sending two debit commands for the same transaction.

If a mock asserts that a private helper is called exactly three times, tests can fail when the team consolidates helpers into one call even though external behavior stays identical. Expectations should center on interactions meaningful to users or dependencies.

## 3. Two Main Risk Groups

### 3.1. Doubles differing from real contracts or behavior

Tests using doubles can pass because doubles return overly favorable data or skip rules enforced by real dependencies. Once deployed, the real system might:

- Reject payloads due to invalid schemas or permissions.
- Return different errors than simulated ones.
- Exhibit latency, timeouts, or retries.
- Maintain state across multiple requests.
- Handle duplicate requests per idempotency rules.
- Enforce transactions, constraints, or event ordering.
- Normalize data under different rules.

This is the **fidelity gap**: the degree of divergence between the double and the real dependency in aspects critical to the test.

### 3.2. Tests coupled too tightly to implementation

Tests might assert internal method names, helper call ordering, how many times a private function ran, or internal object structures. Those details can change during refactoring while public behavior remains intact.

Tests then become brittle: harmless implementation changes break them. The team spends time fixing tests rather than catching meaningful regressions.

Both risks can appear together. A test can simultaneously use an unfaithful mock and check too many internal details: it fails to catch real integration defects while breaking constantly during refactors.

## 4. How Do Doubles Diverge From Real Contracts?

A dependency's contract is not merely function signatures. It can encompass:

- Request and response structures.
- Data types, required fields, and nullability rules.
- Status codes and error structures.
- Access permissions and authentication.
- State rules and state transitions.
- Idempotency, retries, and event ordering.
- Timeouts, rate limits, and overload behavior.
- Consistency, transactions, and side effects.
- API or schema versions.

A double only simulates what is written in the test. If the rest of the contract goes unverified elsewhere, the team may develop a false sense of security.

### 4.1. Example: overly simplistic response

A payment stub always returns:

~~~json
{
  "status": "APPROVED"
}
~~~

Yet the real service may also return transaction ID, currency, amount, authentication state, and error details. If production code depends on those fields without the stub checking them, tests can miss mapping or payment-verification bugs.

### 4.2. Example: unrealistic errors

A stub may throw one generic exception for every failure scenario. The real service may distinguish:

- Invalid request: do not retry.
- Unauthorized: handle authentication.
- Rate limited: retry after the specified interval.
- Timeout: transaction state may be unknown.
- Service unavailable: may retry per policy.

If all of these are modeled as one generic error, tests can verify faulty retry logic or create duplicate transactions.

### 4.3. Example: unmodeled state

A fake repository may always return newly written data immediately. A real database may apply transactions, unique constraints, isolation, or eventual consistency. Tests relying on fakes may miss race conditions or constraint violations.

## 5. Where Should Contracts Be Verified?

We do not need to abandon test doubles. We need complementary evidence at the right boundaries so doubles never become the sole source of truth.

### 5.1. Contract tests

Contract tests verify that a consumer and a provider agree on committed interfaces and behavioral contracts. For APIs, they can check:

- Method, path, and schemas.
- Required fields, nullability, and data types.
- Status codes and error structures.
- Headers, authentication, and versioning.
- Key request/response examples.

Contract tests can use examples or recorded interactions, yet must be verified against the real provider or an appropriate provider environment. A schema self-checked by consumer and mocks alone without ever checking the provider can still become outdated.

### 5.2. Consumer-driven contracts

In a consumer-driven contract model, the consumer specifies the interactions it needs; the provider verifies that its current version satisfies those interactions. This catches breaking API changes before integration deployment.

Contracts should capture the consumer's genuine needs rather than locking down every internal detail of the provider. If the consumer only needs status and transactionId, do not bind to meaningless internal fields.

### 5.3. Integration tests

Integration tests verify two or more real components exchanging messages with each other. They can catch:

- Faulty serialization or deserialization.
- Misconfigured endpoints or authentication.
- Incompatible schemas.
- Transactions and constraints differing from fakes.
- Incorrect data mapping.

Integration tests are usually slower and require more environment setup than unit tests, so pick high-risk flows rather than duplicating the entire suite.

### 5.4. Testing with real dependencies

Some behaviors can only be verified with the real service or official sandbox, such as authentication flows, webhooks, payments, quota limits, or provider retry behavior.

Record environment and limitations clearly: a sandbox might not fully simulate production load, data, or operations. Do not claim sandbox tests as complete proof of all production behavior.

## 6. Fidelity: Choosing What Must Be Accurately Simulated

Doubles do not need to simulate every detail. The goal is preserving the properties that affect test conclusions.

### 6.1. Dimensions of fidelity

| Dimension | Questions to Ask |
| --- | --- |
| Schema | Does the double accept/return the right types and fields per contract? |
| Semantics | Do states and business meanings match reality? |
| State | Do calls affect subsequent state like the real dependency? |
| Errors | Do errors, status codes, and retry conditions correspond? |
| Timing | Are latency, timeouts, and response order modeled where relevant? |
| Concurrency | Are conflicts and concurrent requests tested where appropriate? |
| Side effects | Are messages, transactions, or notifications created the right number of times? |
| Security | Are authentication, permissions, and tenant boundaries preserved accurately? |

### 6.2. Fidelity by test objective

If a test only checks how a label displays for a returned status, a simple stub may suffice. If a test checks retries and idempotency, the double must model state and duplicate requests, or integration tests with the provider are required.

State explicitly what the double simulates and what it does not simulate. A small, clearly scoped test is more trustworthy than a complex fake whose boundaries nobody understands.

### 6.3. Do not build a clone of the real system

If a fake replicates too much provider business logic, it can carry the same defects or diverge in hard-to-spot ways. Model only behavior needed for tests. Critical logic should be verified by contract or integration tests.

## 7. Coupling Too Tightly to Implementation

Tests should verify what the system promises, not every internal step the current code performs.

### 7.1. Testing observable outcomes

Example order creation feature:

- Input: valid shopping cart.
- Result: order created with right total amount.
- State: order in awaiting-payment state.
- Effect: a payment request emitted per contract.

These are meaningful behaviors. Tests do not necessarily need to know whether the service calls private helper A before helper B or uses three mapper classes.

### 7.2. Signs tests are verifying implementation details

- Asserting call counts on private methods.
- Asserting order of internal helpers outside the contract.
- Inspecting internal object structure instead of external results.
- Mocking every class within the same module.
- Using reflection to inspect private variables or methods.
- Tests failing after refactoring even when API and behavior are unchanged.

These signs do not automatically prove a test is wrong. Sometimes the call count to a payment gateway or event-emission ordering is a crucial requirement. Ask: is this detail something users, consumers, or dependent systems need guaranteed?

### 7.3. When is verifying interactions appropriate?

Verifying interactions makes sense when the action is part of the contract:

- Never debit twice.
- Must emit an event after an order is confirmed.
- Do not send emails when the user disabled notifications.
- Do not call external services when inputs are invalid.
- Must record an audit event for a sensitive operation.

In such cases, tests may assert counts, arguments, or order at dependency boundaries. Avoid verifying internal calls that carry no business meaning.

## 8. End-to-End Example: Ordering and Payment

Suppose Order Service receives a cart, calculates totals, creates an order, and asks Payment Gateway to process payment.

### 8.1. An over-mocked test

A test might:

1. Mock calculateTotal.
2. Mock repository.save.
3. Mock paymentClient.charge.
4. Assert calculateTotal was called once.
5. Assert repository.save was called before paymentClient.charge.
6. Assert a private helper was called exactly twice.

This test can pass even if the total is calculated wrong in real code, the payload sent to the gateway lacks currency, or the database fails to save the order. It can also fail after refactoring even while public behavior remains correct.

### 8.2. Designing around behavior

A service-level test can:

- Provide a cart with known prices and discounts.
- Stub the gateway to return APPROVED status with a transaction ID.
- Invoke the ordering behavior via its public interface.
- Verify the returned result has the right total and status.
- Verify one payment request was sent with the right amount, currency, and order reference.
- Verify order state was saved per rules.

The test still uses doubles, yet only checks necessary boundary interactions and outcomes observed by consumers.

### 8.3. Adding contract and integration tests

Add further checks:

- Contract tests verifying Payment Gateway requests/responses.
- Integration tests verifying mapping and persistence against a test database.
- Sandbox tests verifying a representative payment flow.
- Error tests verifying declined, timeout, unauthorized, and retry paths.

No single test must prove everything. Evidence is distributed across objectives and layers.

## 9. Verifying State and Interaction Sequences

A stub returning only static responses may fall short for stateful dependencies.

### 9.1. Stateful fake

For example, a fake inventory service can:

- Initialize inventory at 5.
- When reserving 2 items, remaining stock becomes 3.
- When releasing 1 item, stock becomes 4.
- Reject reservation if requested quantity exceeds stock.

The fake must model the rules the test relies on. If the fake does not enforce stock limits, tests might accept behavior the real service would reject.

### 9.2. Event sequence

For a payment flow:

1. Send create-payment request.
2. Receive pending status.
3. Receive approved webhook.
4. Verify order transitions to paid.

Doubles must reflect the relevant event sequence if tests verify state after webhooks. A stub returning approved immediately on the first call cannot verify pending and callback flows.

### 9.3. Retries and idempotency

If the real dependency supports idempotency keys, tests should verify:

- Retrying with the same key does not produce duplicate side effects.
- Same key with different payload is handled per contract.
- Timeouts can occur before or after commit.
- First attempt's result can be returned on retry.

If mocks always return instant success, these critical branches go untested.

## 10. Errors and Timing in Test Doubles

Doubles are commonly used to simulate hard-to-produce error scenarios. Yet error models must match real semantics.

### 10.1. Simulating the right error types

Do not collapse all errors into one exception. Model error classes with distinct handling:

- Authentication or authorization errors.
- Data/validation errors.
- Rate limits.
- Timeouts.
- Service unavailable.
- Conflicts or duplicates.
- Unknown errors.

Expected outcomes must align with the contract: which errors retry, which do not retry, which require rollback/compensation, and which leave transaction state indeterminate.

### 10.2. Timing and timeouts

Stubs returning instantaneously can miss buggy timeout-handling code. Use simulated clocks or schedulers when possible to check:

- Timeout before receiving response.
- Response arriving right near deadline.
- Retry delays and retry counts.
- Cancellation.
- Deadlines propagated across services.

Avoid unstable long sleeps when time can be controlled via fake clocks or test synchronization mechanisms.

### 10.3. Do not simulate errors in ways that destabilize tests

A fake might throw random exceptions over time, making outcomes hard to reproduce. Configure explicit error-triggering conditions, log inputs and run IDs, and verify each branch separately.

## 11. How to Reduce Brittle Tests

### 11.1. Prefer public behavior

Call APIs or public interfaces used by consumers. Assert meaningful outcomes, state, and side effects. Avoid checking private methods unless they form part of a contract.

### 11.2. Keep mocks at boundaries

Usually only external module dependencies or uncontrolled systems need replacement. Mocking every class inside the same module can result in tests only verifying how mocks are wired together.

### 11.3. Use clear test data

Data names should describe intent:

- cartEligibleForFreeShipping.
- paymentDeclined.
- inventoryAtZero.

Avoid arbitrary data without explaining why it was picked. Clear fixtures help readers grasp which rule the test proves.

### 11.4. Do not assert unnecessary ordering

If a contract only requires two events to be emitted without prescribing order, tests should not enforce internal ordering. If order carries meaning—such as saving the order before emitting the event—verify it at an observable boundary.

### 11.5. Use meaningful assertions

Prefer:

- Order created with expected status.
- One payment request sent with the right amount.
- User receives no notifications when disabled.

Minimize:

- Specific helper called an exact number of times.
- Private variable holding a particular value.
- Mapper class instantiated in a specific order.

### 11.6. When refactoring, ask what the test protects

If a test fails after refactoring, check:

- Did public behavior change?
- Did the dependency contract change?
- Did only internal structure change?
- Is the double simulating the contract inaccurately?

Do not delete tests just because they feel inconvenient. Update assertions to verify real commitments, or update the contract if behavior genuinely changed.

## 12. Choosing Between Doubles and Real Dependencies

| Situation | Usually Suitable Choice | Complementary Evidence |
| --- | --- | --- |
| Pure logic, external dependencies unrelated | No double needed or tiny dummy | Unit tests |
| Testing branches by response | Stub | Contract/integration for responses |
| Testing important interactions | Spy or mock at boundary | Behavior and side-effect tests |
| Need fast repository with simple state | Fake | Integration with real database |
| Testing API schemas and mappings | Contract tests, provider verification | Integration tests |
| Testing transactions, isolation, or constraints | Real database tests or container tests | Regression on target schema |
| Testing sandbox/partners | Real sandbox when appropriate | Document sandbox limits |
| Testing rare timeouts/rate limits | Controlled stubs or fault-injecting proxies | Representative integration tests |

No single choice fits every project. Decisions depend on risk, cost, stability, and what evidence must be collected.

## 13. Managing the Test Double Lifecycle

Doubles are also test code and can grow stale.

### 13.1. Tie doubles to contracts

Every significant double should document:

- Which dependency it simulates.
- Relevant contract or schema.
- Simulated behaviors.
- Unsimulated behaviors.
- Tests using the double.
- How compatibility of the double is verified.

### 13.2. Update when contracts change

When an API or provider changes:

1. Review consumers and contracts.
2. Update necessary schemas/fixtures.
3. Update doubles and related tests.
4. Run contract verification.
5. Run representative integration tests.
6. Record changes and compatible versions.

Never tweak mocks merely to keep tests green without knowing how the real provider actually changed.

### 13.3. Test the doubles themselves

Complex fakes may require their own tests verifying the rules they claim to simulate. For example, a fake repository needs tests for saving, reading, unique keys, and simulated transactions if the suite relies on those properties.

However, testing a fake does not replace testing the real implementation. It only proves the fake behaves per the fake's own design.

### 13.4. Avoid overly broad shared doubles

A global mock or fake shared across many suites can let edits in one place break other tests. Prefer per-test explicit configuration, state resets, and avoiding mutable global state.

## 14. Example: Multi-Layered Test Design

Requirement: when payment is confirmed successful, the order transitions to PAID and emits an OrderPaid event. If payment is declined, the order must not transition to PAID.

### 14.1. Unit/service tests

Use a stub for Payment Gateway:

~~~text
Test: payment approved
Given:
- Order ORD-101 is in PENDING_PAYMENT state
- Gateway stub returns APPROVED with transaction ID TX-101
When:
- Call public operation confirmPayment
Then:
- Return result confirms success
- Order status is PAID
- One OrderPaid event with exact order ID
~~~

This test focuses on service logic. Mocks/spies only need to check the boundary event if emitting the event is a commitment.

### 14.2. Declined branch test

~~~text
Test: payment declined
Given:
- Order ORD-102 is in PENDING_PAYMENT state
- Gateway stub returns DECLINED
When:
- Call confirmPayment
Then:
- Order does not transition to PAID
- OrderPaid event is not emitted
- Result indicates payment declined per contract
~~~

### 14.3. Contract test

Verify requests sent to the gateway have the right amount, currency, merchant reference, and idempotency key. Verify APPROVED/DECLINED responses match the provider's schema and required fields.

### 14.4. Integration test

Run the service with a test database and appropriate gateway adapter to verify transactions, mapping, and state persistence. If checking webhooks, send callbacks matching the real schema and verify state updates properly.

### 14.5. Scoped conclusions

Passing unit/service tests prove logic works with stub-supplied responses. Passing contract tests provide evidence of contract conformance. Passing integration tests provide evidence of interactions among the executed components. Do not merge these into a claim that the entire payment system passes if branches or environments remain untested.

## 15. Review Checklist for Tests Using Doubles

1. **Objective:** Which behavior is the test verifying?
2. **Boundary:** Which dependency does the double replace and why?
3. **Double type:** Is dummy, stub, fake, spy, or mock appropriate?
4. **Contract:** Which schemas, semantics, errors, and states must hold?
5. **Fidelity:** What does the double simulate and what does it omit?
6. **State:** Do consecutive calls behave appropriately?
7. **Timing:** Are timeouts, retries, or event ordering relevant?
8. **Interactions:** Do assertions verify an external commitment or internal details?
9. **Brittleness:** Will a behavior-preserving refactor break the test?
10. **Complementary evidence:** Are there contract or integration tests for key boundaries?
11. **Maintenance:** Who updates the double when contracts change?
12. **Limitations:** Does the report state clearly what this test does not prove?

## 16. Self-Check Exercise

An Order Service uses a mock for Inventory Service. The mock always returns available = true and stores no state. Two consecutive test orders are created, each ordering 4 items. Initial real stock is only 5 items. Both tests pass.

Additionally, the test asserts that a private method checkInventory was called exactly twice. The team refactors to consolidate inventory-checking logic without changing APIs or business behavior, and the test begins failing.

Identify both issues and propose appropriate test doubles and complementary tests.

<details>
<summary>Suggested Answer</summary>

- **Fidelity gap:** the mock always returns available = true and holds no state, so it fails to simulate stock decreasing after the first order. Tests fail to catch total ordered quantity exceeding stock.
- **Implementation coupling:** asserting a private method was called exactly twice checks internal details. Valid refactors break the test despite unchanged external contracts.
- **Redesign:** use a stateful fake inventory to test the service flow and verify the second order is accepted only if sufficient stock remains. The fake must simulate reserve/release rules required by the test.
- **Integration evidence:** add integration tests with a database or inventory service tests to verify inventory updates, transactions, and concurrency constraints.
- **Assertions:** check order outcomes, reserved quantities, and order states. Only verify a boundary interaction if it is a commitment—such as one reserve request with exact order ID and quantity.
- **Contract:** verify inventory requests/responses against real schemas and semantics, including insufficient-stock states.

</details>

## Remember

Test doubles help isolate dependencies yet simulate only part of real system behavior. If schemas, states, errors, timing, or side effects diverge from contracts, tests can falsely pass. If assertions attach to private methods, helper ordering, or internal structure, tests can fail on harmless refactors. Choose doubles by objective, preserve key semantics, verify boundaries with contract and integration tests, and favor observable behavior. Reports must explicitly state what doubles simulated and what evidence remains missing.
