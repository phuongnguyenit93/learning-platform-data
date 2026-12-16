# Arrange, Act, Assert and Separating Each Section's Purpose

In **VALIDATION_TESTING_TEST_DESIGN**, a good test case should tell the reader what the initial state is, which action is being tested, and what evidence proves the result is correct. The **Arrange, Act, Assert (AAA)** pattern divides a test into three sections with distinct purposes: preparing conditions, executing the action, and verifying the outcome. This organization makes tests easier to read, easier to diagnose when failing, and less dependent on implementation details.

AAA is not just three labels placed in a test. Each section needs clear boundaries:

- **Arrange:** create data, state, dependencies, and initial conditions.
- **Act:** execute the action belonging to the behavior under test.
- **Assert:** verify results, state, and meaningful interactions.

When these three purposes are mixed together, tests easily end up with multiple unfocused actions, assertions checking unprepared state, or data modified during verification. Separating sections helps readers trace the relationship between conditions, actions, and expected results.

After this lesson, learners can:

- Explain the purpose of Arrange, Act, and Assert.
- Separate setup, action, and verification within a test case.
- Identify a single primary action and avoid multiple unrelated Acts.
- Prepare fixtures and dependencies without hiding critical conditions.
- Write assertions tied to requirements and observable outcomes.
- Handle exceptions, async operations, and side effects within the AAA structure.
- Spot overly complex setup, weak assertions, and order-dependent tests.
- Organize helpers, fixtures, and parameterized tests while preserving AAA clarity.
- Maintain traceability from requirements to tests and evidence.

## 1. What Is AAA and Why Separate It?

AAA is a common structure for organizing tests:

1. **Arrange:** bring the system to the required input state.
2. **Act:** invoke the behavior to be tested.
3. **Assert:** compare the actual outcome against the expected outcome.

Example testing shipping fee calculation:

~~~text
test calculates shipping fee for a standard order:
    // Arrange
    order = an order with subtotal 500000
    shippingPolicy = standard delivery fee 30000
    service = ShippingService(shippingPolicy)

    // Act
    fee = service.calculate(order)

    // Assert
    assert fee == 30000
~~~

The reader can immediately see:

- The input is an order with subtotal 500,000.
- The action is calculating the shipping fee.
- The expected result is 30,000.

### Separating Purposes Helps Diagnose Failures

When a test fails, a clear structure helps identify which category the problem belongs to:

- Wrong Arrange: the fixture failed to create the right state or a dependency was misconfigured.
- Wrong Act: the wrong action was invoked or wrong data was passed.
- Wrong Assert: the expectation does not match requirements or the assertion observed the wrong outcome.
- Wrong product behavior: the implementation failed to meet the contract.

Not every test has exactly one line per section. Arrange may consist of multiple steps and Assert may check multiple related postconditions. What matters is that each step serves the right purpose.

### AAA Is Not a Framework

AAA is a convention for structuring tests that applies across many languages, frameworks, and test types. Frameworks may provide setup/teardown hooks, fixtures, matchers, or assertion libraries, but the author still needs to keep the three purposes distinct.

## 2. Arrange: Preparing Initial State

Arrange sets up all conditions required so the action can be tested deterministically.

### Input Data

Prepare:

- Valid or invalid inputs per scenario.
- Required entities, objects, or records.
- Relationships between objects.
- Boundary values or special states.
- Meaningful IDs, versions, or timestamps.

Fixtures should be minimal yet sufficient to express the requirement's conditions. If a test checks a paid order, only create fields relevant to payment status and the required total; avoid constructing a huge unrelated data graph.

### Dependencies and Test Doubles

Arrange can also configure:

- Stubs returning success or error outcomes.
- Mocks expecting interactions.
- Fake repositories or clocks.
- Spies recording messages or calls.
- Time-simulating schedulers.

Example:

~~~text
// Arrange
paymentGateway = stub returning CAPTURED
orderRepository = fake containing a pending order
service = OrderService(orderRepository, paymentGateway)
~~~

Configuring dependencies belongs in Arrange. Verifying mock calls belongs in Assert because that is evidence after the action runs.

### State and Preconditions

Explicitly state the condition before Act:

- Whether the account is active or locked.
- Whether the order is PENDING or CONFIRMED.
- Balance before the transaction.
- Which tenant the user belongs to.
- Whether cache contains data or not.
- Whether a message has already been processed.

A test becomes hard to read when initial state is hidden inside generically named helpers. Helpers should express business conditions or let the reader inspect the created fixtures.

### Arrange Should Not Perform the Behavior Under Test

If the goal is to test an order confirmation service, Arrange should not call that service to create the CONFIRMED state. Create the initial state directly through fixtures or test repository setup. If setup already performs the behavior under test, the test may no longer verify what it intended to test.

### Avoiding Redundant Setup

Do not create data, mocks, or configurations that do not affect Act and Assert. Excess setup increases complexity and makes it harder to identify which conditions actually matter.

## 3. Act: Executing the Behavior Under Test

Act is the trigger point for the behavior the test aims to evaluate. There should usually be one primary action so cause and effect remain clear.

### One Primary Action

Example:

~~~text
// Act
result = refundService.requestRefund(orderId, amount)
~~~

Act can be:

- Calling a method.
- Sending an API request.
- Publishing a message.
- Running a job.
- Sending a command to the system.
- Triggering an event or UI interaction.

### Why Keep Act Focused?

If a test invokes multiple business actions before Assert, it is hard to tell which action produced a wrong result. A test that creates an order, pays, cancels, and refunds before checking may be testing multiple behaviors at once.

Splitting into separate tests helps ensure:

- Each test has one clear objective.
- On failure, the relevant action is easy to pinpoint.
- Expected results are not muddled across multiple states.
- Tests can reuse fixtures without order dependencies.

### Act Can Include Technical Steps

Not every Act is a single statement. An API request may need to send a request and await a response; an async test may trigger a job and wait for completion status. Those steps together serve one primary business action.

Example:

~~~text
// Act
operationId = api.startExport(request)
result = await exportMonitor.waitForCompletion(operationId)
~~~

What to avoid is bundling multiple independent business behaviors into the same Act without a shared goal.

### Capturing the Result from Act

Store return values in meaningfully named variables:

~~~text
result = service.calculate(...)
response = client.post(...)
operationId = scheduler.enqueue(...)
~~~

This keeps Assert focused on the outcome rather than calling the action again just to retrieve inspection data.

## 4. Assert: Verifying Expected Results

Assert verifies that actual behavior satisfies requirements. Assertions must be specific, meaningful, and independent of non-contract implementation details.

### Checking Return Values

~~~text
assert result.total == 195000
assert result.status == "APPROVED"
~~~

### Checking Post-Action State

~~~text
savedOrder = repository.findById(orderId)
assert savedOrder.status == "CONFIRMED"
~~~

If the goal is to verify committed data, read through an appropriate new context or read path. Do not merely re-read an object mutated in the same memory space.

### Checking Interactions

~~~text
verify paymentGateway.capture(
    orderId,
    expectedAmount,
    idempotencyKey
).once()
~~~

Only verify interactions that are meaningful to the contract or risk. Do not verify every internal helper just because the mocking framework allows it.

### Checking That Nothing Happened

Assertions can verify forbidden behavior:

~~~text
assert shipmentRepository.findByOrder(orderId) is empty
verify shipmentGateway.create(any()).never()
~~~

For example, if payment is declined, no shipment may be created.

### Assertions Must Have Clear Expectations

Avoid:

~~~text
assert result is not null
assert response is successful
~~~

if requirements call for checking specific amounts, statuses, or data. Overly weak assertions can pass even when behavior is wrong.

### Not Checking Volatile Details

Do not compare entire objects if fields like `generatedAt`, `internalId`, or `debugMetadata` are outside requirements. Check only meaningful fields, or use purposeful matchers.

## 5. Keeping Boundaries Between Arrange, Act, and Assert

A practical way to keep AAA clear is to classify each line by purpose.

| Action | Appropriate section | Reason |
|---|---|---|
| Create customer fixture | Arrange | Prepare state |
| Configure gateway to return DECLINED | Arrange | Set dependency response |
| Call order confirmation service | Act | Trigger behavior |
| Read order after operation | Assert | Gather state for verification |
| Check order is CONFIRMED | Assert | Compare against expected |
| Verify gateway called once | Assert | Check interaction after Act |
| Delete test-created fixtures | Teardown/cleanup | Reclaim resources after test |

### Reading a Test in Three Blocks

A reviewer should be able to look at a test and answer:

1. Before the action, what state is the system in?
2. What is the single action being tested?
3. What proves the result is right or wrong?

If these cannot be answered quickly, setup may be hidden, Act may be too broad, or Assert may lack specificity.

### Arrange and Assert Should Not Be Mixed

Hard-to-read example:

~~~text
order = repository.find(orderId)
assert order.status == "PENDING"
order.status = "CONFIRMED"
service.save(order)
assert repository.find(orderId).status == "CONFIRMED"
~~~

This snippet prepares, verifies, and performs a save behavior in one unbounded sequence. If the goal is to test save, separate initial fixture setup, the save call, and post-save state verification.

## 6. Complete Example: Confirming an Order

Requirement: a `PENDING_PAYMENT` order is confirmed when the payment gateway returns `CAPTURED`. The gateway is called only once with the right amount and key.

~~~text
test confirms order after successful capture:
    // Arrange
    order = Order(
        id = "ORD-100",
        status = PENDING_PAYMENT,
        total = 195000,
        idempotencyKey = "PAY-ORD-100"
    )
    repository = fakeRepository(order)
    gateway = mockGateway(returning = CAPTURED)
    service = OrderService(repository, gateway)

    // Act
    result = service.confirm(order.id)

    // Assert
    assert result.status == CONFIRMED
    assert repository.find(order.id).status == CONFIRMED
    verify gateway.capture(
        order.id,
        195000,
        "PAY-ORD-100"
    ).once()
~~~

### Why Is This Test Clear?

- Arrange creates the order in a specific state and configures the gateway.
- Act calls only one business action: `confirm`.
- Assert checks the result, state, and key interaction.

If proving an actual database commit is required, replace the fake repository in an integration test with a test database and re-read through a fresh context. The unit test above only verifies logic with a fake.

## 7. Failure Branch Example: Payment Declined

Requirement: when the gateway returns `DECLINED`, the order is not confirmed and no shipment is created.

~~~text
test does not ship an order when payment is declined:
    // Arrange
    order = pendingPaymentOrder()
    repository = fakeRepository(order)
    gateway = stub returning DECLINED
    shipmentGateway = mock()
    service = OrderService(repository, gateway, shipmentGateway)

    // Act
    result = service.confirm(order.id)

    // Assert
    assert result.status == PAYMENT_DECLINED
    assert repository.find(order.id).status == PENDING_PAYMENT
    verify shipmentGateway.create(any()).never()
~~~

The test checks both the rejection outcome and forbidden side effects. If policy requires recording the payment attempt, add an assertion for that record; do not claim zero changes occurred if the contract allows storing failure history.

## 8. API Test Example Following AAA

AAA applies to API tests even when Act is an HTTP request.

~~~text
test customer cannot read another customer's order:
    // Arrange
    customerA = createCustomer()
    customerB = createCustomer()
    orderB = createOrder(owner = customerB)
    tokenA = issueToken(customerA)

    // Act
    response = api.get(
        "/orders/" + orderB.id,
        authorization = tokenA
    )

    // Assert
    assert response.status == 403
    assert response.body does not contain orderB.privateData
    assert orderB is unchanged
~~~

In some APIs, the contract may use 404 to hide resource existence. Expected status must come from the actual contract. What matters is verifying no data leakage and no side effects.

## 9. Exception Tests Still Follow AAA

When testing exceptions, Arrange prepares the failure condition, Act triggers the behavior, and Assert verifies the exception along with post-error state.

~~~text
test rejects a negative refund amount:
    // Arrange
    order = paidOrder()
    refundService = RefundService(repository)
    invalidAmount = -1000

    // Act
    error = captureException(
        () => refundService.requestRefund(order.id, invalidAmount)
    )

    // Assert
    assert error.type == ValidationError
    assert repository.findRefunds(order.id).isEmpty()
~~~

Do not just check that an exception occurred. Verify the right error type or error code per the contract and ensure no unexpected data or side effects exist.

### Asserting Exceptions at the Exact Call Site

Wrap only the exact call expected to throw. Wrapping both Arrange and Assert in the same capture block could let the test pass due to an error in setup or another assertion.

## 10. AAA with Asynchronous Operations

Act may launch an asynchronous task. Assert needs to wait for a bounded condition and verify the final result per the contract.

~~~text
test processes an order confirmation event:
    // Arrange
    order = pendingOrder()
    event = OrderConfirmed(order.id)
    consumer = configuredConsumer(orderRepository)

    // Act
    consumer.handleAsync(event)

    // Assert
    await waitUntil(
        () => repository.find(order.id).status == CONFIRMED,
        timeout = 3 seconds
    )
    assert repository.find(order.id).status == CONFIRMED
~~~

### Wait in Assert or Act?

The boundary depends on how the action is modeled:

- If an API returns an operation ID and the test awaits operation completion, waiting can belong to Act because it is part of the invoked operation.
- If Act only dispatches a message, Assert can await the state created by the consumer.

Regardless of placement, keep the intent clear: do not let waiting or polling obscure the primary action.

### Avoid Fixed Sleeps

Waiting on a condition with an explicit timeout makes tests faster and less flaky. On timeout, the assertion should provide the last observed state to aid investigation.

## 11. AAA and Parameterized Test Data

Parameterized tests run the same behavior across multiple input sets. AAA still holds: each case has its own Arrange, the same Act, and corresponding expectations.

Example checking discount tiers:

~~~text
cases = [
    (subtotal = 0, expected = 0),
    (subtotal = 100000, expected = 0),
    (subtotal = 200000, expected = 10000),
    (subtotal = 500000, expected = 25000)
]

for each case:
    // Arrange
    order = orderWithSubtotal(case.subtotal)
    service = DiscountService()

    // Act
    discount = service.calculate(order)

    // Assert
    assert discount == case.expected
~~~

### Test Names Must Indicate Data and Expectations

Display names or parameters so when a row fails you can tell:

- Which input was used.
- What was expected.
- Which dataset reproduces the bug.

Do not bundle multiple cases with different expectations into one test whose error fails to identify the specific case.

### Boundary Data

For a range of 100,000 to 500,000, choose values below, exactly at, and above the boundary. Arrange creates each value; Act calls the same behavior; Assert verifies the corresponding result. AAA makes every boundary case readable and traceable.

## 12. Helpers, Fixtures, and Setup Hooks Without Obscuring AAA

Helpers reduce duplication but can hide behavior if overly generic or doing too much.

### Good Helpers

Names express business state:

~~~text
pendingPaymentOrder()
activeCustomerInTenant(tenantId)
gatewayReturningDeclined()
~~~

Readers can understand the fixture without immediately opening the helper.

### Confusing Helpers

Names like `setupData()`, `prepare()`, or `init()` do not reveal what data or state is created. If a helper modifies multiple tables, calls real services, or emits events, it can obscure Act.

### Setup Hooks

`beforeEach` can prepare shared fixtures for a group of tests. However, tests still need to make critical conditions explicit:

~~~text
beforeEach:
    customer = activeCustomer()

test rejects a locked customer:
    // Arrange
    customer.status = LOCKED

    // Act
    result = service.access(customer.id)

    // Assert
    assert result == ACCESS_DENIED
~~~

If a setup hook alters state unmentioned by the test, readers may not understand why the outcome occurs. Consider state-named helpers to reduce hidden mutations.

### Teardown Is Not Assert

Teardown reclaims resources after a test. It should not contain primary business assertions. If you need to verify cleanup or absence of leftover resources, write explicit assertions beforehand or in a dedicated test for the cleanup mechanism.

## 13. Multiple Assertions and One Test Goal

A test can have multiple assertions if they jointly verify a single behavior or invariant.

For example, after a refund:

- Refund record has status `SUCCEEDED`.
- Refund amount is correct.
- Total refunded does not exceed captured amount.
- `RefundCompleted` event is emitted once.

These assertions all belong to the refund behavior. However, if the test simultaneously checks email sending, profile updates, loyalty points calculation, and report generation, its scope may have grown too wide.

### Related Assertions

Group assertions around one postcondition:

~~~text
assert refund.status == SUCCEEDED
assert refund.amount == expectedAmount
assert order.refundedTotal == expectedRefundedTotal
~~~

### Unrelated Assertions

If an assertion fails because of the email gateway, readers cannot easily tell whether the refund logic itself is still correct. Separate email sending tests or test integration workflows when the goal is the end-to-end process.

### Independent Assertions and Error Messages

Messages should state the field, expected, and actual values. Avoid generic assertions like "result is valid" that do not say which condition was checked.

## 14. Anti-Patterns That Erode AAA Boundaries

### Arrange with Hard-to-Spot Side Effects

A fixture helper actually calls real APIs, sends emails, or publishes messages. When the test fails, it is unclear whether the side effect came from setup or Act.

**Improvement:** use factory/repository fixtures or name setup explicitly if it must go through an API; track created resources for cleanup.

### Multiple Acts in One Test

A test executes multiple independent business actions and only asserts at the end.

**Improvement:** split tests or frame each sequence as a scenario with a shared goal and check necessary intermediate states.

### Assert That Mutates the System

An assertion helper calls an update API, acknowledges a message, or refreshes state with side effects. Verification is then no longer pure observation.

**Improvement:** use read paths or non-mutating probes; if observation inherently has side effects, document and isolate them.

### Re-Calling Act to Get the Result

A test calls a service once to execute and calls it again inside an assertion. This can create duplicate side effects.

**Improvement:** save Act's result or read state via an independent observation path.

### Expected Computed Using the Same Implementation Logic

A test uses the same function to compute both expected and actual. If the function has a bug, both are wrong and the test still passes.

**Improvement:** derive expectations from requirement examples, predetermined data, or simple independent calculations.

### Overly Weak Assertions

Checking only non-null response or status 200 when requirements also specify state, data, and side effects.

**Improvement:** define meaningful observable results and invariants.

## 15. AAA for State and Interaction Tests

AAA combines smoothly with state verification and interaction verification.

### State-Based

~~~text
// Arrange
account = accountWithBalance(500000)
repository = fakeRepository(account)
service = TransferService(repository)

// Act
service.withdraw(account.id, 100000)

// Assert
assert repository.find(account.id).balance == 400000
~~~

### Interaction-Based

~~~text
// Arrange
gateway = mockPaymentGateway()
service = PaymentService(gateway)

// Act
service.capture(orderId, 195000)

// Assert
verify gateway.capture(orderId, 195000).once()
~~~

### Combined

~~~text
// Arrange
order = pendingOrder(total = 195000)
repository = fakeRepository(order)
gateway = mockReturning(CAPTURED)
service = OrderService(repository, gateway)

// Act
service.confirm(order.id)

// Assert
assert repository.find(order.id).status == CONFIRMED
verify gateway.capture(order.id, 195000).once()
~~~

Combine them when both outcome and interaction belong to the contract. Do not verify every internal call.

## 16. From AAA to Traceable Test Cases

A test case should link each section back to source requirements.

### Mapping

| AAA Section | Information to record |
|---|---|
| Arrange | Preconditions, data, roles, state, and dependencies |
| Act | Triggering action or request |
| Assert | Expected output, state, interactions, and forbidden effects |
| Metadata | Test ID, Requirement ID, Rule ID, and Risk ID |

### Test Case Template

~~~text
Test ID:
Name:
Requirement / Rule / Risk ID:

Arrange:
- Preconditions:
- Fixture:
- Input:
- Dependency configuration:

Act:
- Primary action:
- Parameters:

Assert:
- Expected response/result:
- Expected state:
- Expected interactions:
- Forbidden side effects:
- Invariants:

Evidence:
Cleanup:
~~~

### Example Traceability Matrix

| Requirement / Rule | Arrange | Act | Assert | Test ID |
|---|---|---|---|---|
| RULE-ORDER-01: Order confirms after capture | PENDING order, CAPTURED gateway | confirm(orderId) | Order CONFIRMED, captured exactly once | TC-AAA-ORDER-01 |
| RULE-ORDER-02: Do not ship when payment declined | PENDING order, DECLINED gateway | confirm(orderId) | Not CONFIRMED, no shipment created | TC-AAA-ORDER-02 |
| RULE-REFUND-01: Reject negative refund amount | Paid order, negative amount | requestRefund | ValidationError, no refund record | TC-AAA-REFUND-01 |
| RULE-AUTH-01: Do not read out-of-scope orders | User A, B's order | GET order B | Denied per contract, no data leaked | TC-AAA-AUTH-01 |

These IDs are illustrative examples. In real projects, use managed requirement and test identifiers.

## 17. AAA Structure Review Process

1. **Read the test name:** identify the behavior or rule under test.
2. **Check Arrange:** are initial state, fixtures, and dependencies clear, minimal, and deterministic?
3. **Locate Act:** is the primary action easy to identify?
4. **Check Assert:** are expectations specific and tied to requirements?
5. **Look for side effects:** does setup or assertion inadvertently mutate the system?
6. **Check independence:** can the test run alone, re-run, and avoid order dependence?
7. **Check asynchrony:** are conditions awaited with bounds and proper state observation?
8. **Check test doubles:** are stubs/mocks/fakes used in their proper roles?
9. **Check traceability:** are Requirement ID, Rule ID, Risk ID, and Test ID present?
10. **Evaluate maintainability:** do helpers and fixtures obscure AAA purposes?

## 18. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Not separating Arrange, Act, Assert | Hard to tell what is preparing, executing, or verifying | Use three blocks with clear purposes |
| Arrange calls the behavior under test | Test may fail to test the intended behavior | Prepare state directly or via fixtures |
| Multiple independent Acts | Failures are hard to localize and test is too broad | Split tests by behavior |
| Assert only checks not null | Test passes despite wrong results | Check specific expected values |
| Assert re-calls the service | May create duplicate side effects | Save Act's result or read state |
| Helpers hide many operations | Readers cannot tell where fixtures come from | Use state-named helpers and keep them small |
| Expected uses same logic as actual | Bugs can be duplicated on both sides | Derive expectations independently |
| Verifying every internal method | Tests break easily on refactoring | Only verify contract boundaries |
| Waiting on async with fixed sleeps | Slow and flaky | Wait on conditions with explicit timeouts |
| Teardown contains business assertions | Errors surface late and are hard to diagnose | Place assertions in Assert |
| Omitting Test ID/Requirement ID | Loss of traceability | Link metadata to tests |

## 19. Checklist Before Completing an AAA Test

- [ ] Test name describes the behavior under test.
- [ ] Arrange creates a clear initial state.
- [ ] Fixtures contain only necessary data.
- [ ] Dependencies are configured before Act.
- [ ] Arrange does not perform the behavior under test.
- [ ] Act has one easily identifiable primary business action.
- [ ] Act result is stored to avoid unintended re-invocation.
- [ ] Assert checks specific expectations.
- [ ] State and interaction assertions include only contractual evidence.
- [ ] Forbidden side effects are checked where relevant.
- [ ] Exceptions are captured at the exact call site.
- [ ] Async operations are awaited via bounded conditions.
- [ ] Helpers do not hide side effects or critical state.
- [ ] Cleanup is separated from business assertions.
- [ ] Test runs independently without order dependence.
- [ ] Test includes Requirement ID, Rule ID, Risk ID, and Test ID.

## Conclusion

Arrange, Act, Assert helps tests clearly communicate initial state, the tested action, and evidence of the result. Arrange prepares fixtures and dependencies; Act triggers one primary behavior; Assert verifies outputs, state, interactions, and side effects against requirements. When boundaries between the three parts are kept clear, meaningful helpers are used, and weak or side-effecting assertions are avoided, test cases become more readable, easier to diagnose, and resilient to implementation changes.
