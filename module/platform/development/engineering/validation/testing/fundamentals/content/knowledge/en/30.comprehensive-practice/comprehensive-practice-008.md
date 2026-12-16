# Creating False Failures or Missed Defects to Review Assertions

**Chapter:** Comprehensive Practice  
**Module:** VALIDATION_TESTING_FUNDAMENTALS

## Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish tests that report false failures despite compliant behavior from tests that pass while missing defects.
2. Explain the role of assertions and test oracles in evaluating test outcomes.
3. Spot weak assertions, overly specific assertions, and wrong oracles.
4. Design negative checks verifying prohibited behaviors and side effects that must not happen.
5. Write exception assertions checking exact error types, error codes, and post-error state.
6. Assess test sensitivity using mutation testing and intentional behavior alterations.
7. Diagnose a failing test by examining expected, actual, fixtures, contracts, and environment.
8. Improve tests to check observable behavior instead of unstable implementation details.
9. Turn false-failure or missed-defect scenarios into valuable assertion suites.

## 1. When tests falsely fail or miss defects

A valuable test does not merely run; it distinguishes compliant behavior from defective behavior per requirements.

Two opposite failures can happen:

- **False failure:** a test reports FAIL even though product behavior satisfies the specification. Causes may lie in stale expected values, wrong oracles, bad fixtures, or assertions locked to non-contract details.
- **Missed defect:** the product has a defect yet the test passes. Causes usually include weak assertions, missing negative checks, an oracle sharing the implementation's flaw, or uninspected critical side effects.

For example, an order cancellation API returns an accepted-cancellation status and creates a pending refund request. A test might fail simply because the message changed from “Order cancelled successfully” to “Cancellation request received”, even though the result code and business state are right. That is a false failure caused by an overly specific assertion.

Conversely, a test checks only that HTTP status is in the 2xx range. The API returns 202 without creating a refund request. The test still passes despite a mandatory side effect missing. That is a missed defect caused by a weak assertion.

### 1.1. Two questions to answer

When a test FAILS:

1. Does expected match current requirements/contracts?
2. Does actual truly violate that expectation?

When a test PASSES:

1. Has the test checked every critical postcondition?
2. If you intentionally remove a mandatory behavior, will the assertion make the test FAIL?

These two questions evaluate both test correctness and test sensitivity.

## 2. Assertions, expected, actual, and test oracles

### 2.1. What is an assertion?

An assertion checks a condition on an outcome, state, or interaction. It compares what was observed against what the test expected.

An assertion can verify:

- Function return values.
- HTTP statuses, response codes, or response schemas.
- Data state after an operation.
- Presence or absence of a record.
- Whether a side effect happened the expected number of times.
- Whether an exception has the right type and conditions.
- Whether an invariant still holds after an operation.

Example:

~~~typescript
expect(shippingFee(500000, false)).toBe(0);
~~~

An assertion is meaningful only when the expected value is right and the inputs trigger the condition under test.

### 2.2. Expected and actual

- **Expected:** outcome derived from confirmed requirements, acceptance criteria, contracts, or business rules.
- **Actual:** real outcome observed during test execution.

A test fails when actual fails to satisfy expected. Yet if expected is wrong, a test can fail falsely even when actual is valid.

### 2.3. What is a test oracle?

A test oracle is the source or method used to decide which outcome counts as right. An oracle can be:

- Confirmed acceptance criteria.
- API/schema contracts.
- Business decision tables.
- Independent formulas derived from rules.
- Invariants or general properties.
- Standard results verified by domain experts.

Weak or wrong oracles cause false failures or missed defects. An expected value copied from the implementation under test is not a trustworthy independent oracle.

### 2.4. Assertions do not replace requirements

Writing an assertion line does not make an expected value valid. Before adding assertions, clarify:

1. Which rule is being tested?
2. Which source confirms that rule?
3. Which values or states are observable?
4. What must not happen?
5. Which boundary conditions can change the outcome?

## 3. Running scenario: order cancellation and refund

Suppose the confirmed specification states:

- The order owner may request cancellation before the order transitions to `SHIPPED`.
- If paid, the system creates a refund request.
- While the refund awaits provider confirmation, order status is `CANCELLED_REFUND_PENDING`.
- Re-sending the same cancellation request with the same idempotency key does not create a second refund.
- `SHIPPED` orders cannot be cancelled and generate no refund from this action.
- Responses return a stable result code; user-facing message wording may be localized or adjusted.

The API might return a response like:

~~~json
{
  "code": "CANCELLATION_ACCEPTED",
  "orderStatus": "CANCELLED_REFUND_PENDING",
  "refundStatus": "PENDING",
  "message": "Cancellation request received"
}
~~~

In this example, `code` and statuses are contracted fields. `message` may vary by language or phrasing if the spec does not promise an exact string.

This scenario illustrates:

- False-failing tests comparing verbatim messages.
- False-passing tests checking only that a response exists.
- Wrong-oracle tests calling production's own calculation helper for expected values.
- Tests missing negative checks for unpaid or shipped orders.
- Tests failing to verify exceptions and postconditions on rejection.

## 4. Weak assertions: tests pass without protecting behavior

Weak assertions accept too many outcomes. They can pass while critical behavior is broken or missing.

### 4.1. Checking only that a response exists

~~~typescript
const response = await cancelOrder(orderId);
expect(response).toBeTruthy();
~~~

This test only proves the function returns a truthy value. It fails to prove:

- Whether the request was accepted or rejected.
- Which state the order transitioned to.
- Whether a refund request was created.
- Whether duplicate refunds were prevented.
- Whether unauthorized callers were rejected.

### 4.2. Checking only a generic success status range

~~~typescript
const response = await api.cancelOrder(orderId);
expect(response.status).toBeGreaterThanOrEqual(200);
expect(response.status).toBeLessThan(300);
~~~

Both 200 and 202 satisfy this assertion without verifying outcome semantics. If the contract specifies 202 for async handling, assert the exact status and stable contract fields.

### 4.3. Checking only count greater than zero

~~~typescript
expect(await refundRepository.count()).toBeGreaterThan(0);
~~~

If the database retains a refund from a prior test, this passes even if the current cancellation creates none. If the system mistakenly creates two refunds, this passes too.

Isolate data and assert the exact refund linked to the order, its status, and exact count.

### 4.4. Checking only that no error is thrown

~~~typescript
await expect(cancelOrder(orderId)).resolves.not.toThrow();
~~~

For an async function returning a response, this checks neither status, state, nor side effects. Moreover, some matchers target Promise rejections vs. synchronous throws; use matchers fitting your test framework's API.

### 4.5. Signs of weak assertions

- Checking only object existence.
- Checking only a generic status like 2xx.
- Checking only non-empty arrays.
- Checking count > 0 without data isolation.
- Checking one field when requirements specify multiple postconditions.
- Omitting final state checks.
- Omitting mandatory side-effect checks.
- Omitting checks on what must not happen.

## 5. Overly specific assertions: failing on uncontracted details

Overly specific assertions tie tests to implementation or presentation details not promised by requirements. When those details change while business behavior remains valid, tests fail falsely.

### 5.1. Comparing verbatim message text

~~~typescript
expect(response.body.message).toBe("Order cancelled successfully");
~~~

If the message changes to “Cancellation request received” to reflect async refunds, the test fails even though code and business state are right.

If the contract only promises code and state, assert those fields:

~~~typescript
expect(response.body).toMatchObject({
  code: "CANCELLATION_ACCEPTED",
  orderStatus: "CANCELLED_REFUND_PENDING",
  refundStatus: "PENDING"
});
~~~

If exact wording is a legal requirement or explicit acceptance criterion, assert that wording. Specificity must come from the contract, not author preference.

### 5.2. Comparing auto-generated IDs

~~~typescript
expect(response.body.refundId).toBe("refund-1001");
~~~

If IDs are generated randomly or sequentially, hardcoding them makes tests fragile. Instead, verify the ID has a valid format, is returned, and links to the right order/refund record.

### 5.3. Comparing exact timestamps

~~~typescript
expect(response.body.createdAt).toBe("2026-12-14T00:00:00.000Z");
~~~

Without clock injection, this assertion depends on system time, timezone, and precision. Check that the timestamp parses, falls within an allowed window, or matches an injected fixed test clock.

### 5.4. Checking meaningless internal call order

A test might demand that the logger runs before the repository or a private helper runs a set number of times. Unless that order is public contracted behavior, refactoring breaks the test without altering functionality.

Verify interaction order only when order is part of the contract, e.g.:

- Permissions must be checked before performing side effects.
- Inventory must be reserved before confirming an order.
- Payment must not be captured before verifying mandatory conditions.

### 5.5. When are exact assertions necessary?

Exact assertions are not inherently bad. They are needed when specs promise:

- Specific error codes.
- Specific precedence order.
- Data formats or schemas.
- Maximum deadlines.
- Exact side-effect counts.
- Mandatory message text.

The principle is matching the specificity the contract promises.

## 6. Wrong oracle: expected values computed erroneously

Wrong oracles happen when tests use an incorrect, dependent, or outdated source of expected values.

### 6.1. Reusing the production function for expected values

~~~typescript
const expected = calculateRefundAmount(order);
const actual = await refundService.createRefund(order);
expect(actual.amount).toBe(expected);
~~~

If `calculateRefundAmount` has a defect, the test repeats the same bug and passes. Expected and actual are not independent.

### 6.2. Changing the oracle to match actual just to turn tests green

An anti-pattern is seeing a test fail and immediately setting expected to actual without checking requirements. This blesses defects on paper.

Before changing expected values, verify:

- Did requirements change?
- Is the test setup right?
- Does actual conform to the contract?
- Is there independent evidence confirming the outcome?

### 6.3. Creating an independent oracle

You can use:

- Decision tables confirmed by the Product Owner.
- Independent calculations derived from requirements.
- Reviewed fixtures.
- Hand-calculated small examples.
- A simple, independent reference implementation.
- Invariants independent of code details.

Example:

~~~typescript
// Confirmed rule: refund equals total captured amount.
// Fixture uses small numbers so expected is independently verifiable.
const expectedRefundAmount = 125000;

const result = await refundService.createRefund(paidOrderFixture);

expect(result.amount).toBe(expectedRefundAmount);
~~~

### 6.4. Oracles based on reference data

For complex calculations, use business-confirmed example tables. Version reference data and cite provenance. If expected tables are generated by the code under test, independence is lost.

## 7. Missing negative checks: failing to verify what must not happen

Many tests verify only successful actions. Yet a vital part of correct behavior is rejecting invalid conditions or creating no side effects.

### 7.1. What is a negative check?

A negative check verifies an action does not happen or a condition is rejected:

- Unauthorized users cannot read data.
- Shipped orders are not cancelled.
- Unpaid orders get no refund created.
- Retries create no second transaction.
- Invalid requests persist no records.
- Dependency errors do not transition state to success.

### 7.2. Verifying state stays unchanged

~~~typescript
const before = await orderRepository.findById(shippedOrder.id);

await expect(
  cancelService.cancel(shippedOrder.id, ownerId)
).rejects.toBeInstanceOf(OrderNotCancellableError);

const after = await orderRepository.findById(shippedOrder.id);
expect(after.status).toBe(before.status);
~~~

Checking only the exception is insufficient if the system mutates data before throwing. Postconditions must verify state was not unintentionally altered.

### 7.3. Verifying no side effects occurred

~~~typescript
const refundCountBefore = await refundRepository.countForOrder(unpaidOrder.id);

await cancelService.cancel(unpaidOrder.id, ownerId);

const refundCountAfter = await refundRepository.countForOrder(unpaidOrder.id);
expect(refundCountAfter).toBe(refundCountBefore);
~~~

If the contract prohibits creating a refund for unpaid orders, this assertion directly tests that postcondition.

### 7.4. Checking repeated requests

~~~typescript
await cancelService.cancel(paidOrder.id, ownerId, idempotencyKey);
await cancelService.cancel(paidOrder.id, ownerId, idempotencyKey);

expect(await refundRepository.countForOrder(paidOrder.id)).toBe(1);
~~~

In real tests, isolate data per order and verify both responses conform to contract. Do not rely solely on counting calls to a private method.

### 7.5. Negative checks need proper scope

Do not assert that every internal method was never called. Verify user- or contract-meaningful side effects, such as no refund created, order unchanged, and no payment-success event emitted.

## 8. Exception assertions: checking errors accurately

Good exception assertions prove the system rejects the right invalid actions, returns contracted errors, and preserves safe state.

### 8.1. Checking exception type

For synchronous functions:

~~~typescript
expect(() => parseOrderId("")).toThrow(InvalidOrderIdError);
~~~

For asynchronous functions:

~~~typescript
await expect(
  cancelService.cancel(shippedOrder.id, ownerId)
).rejects.toBeInstanceOf(OrderNotCancellableError);
~~~

Always `await` Promise assertions. Omitting `await` lets the test runner finish before the rejection is checked.

### 8.2. Checking error codes over unstable messages

~~~typescript
await expect(
  cancelService.cancel(shippedOrder.id, ownerId)
).rejects.toMatchObject({
  code: "ORDER_NOT_CANCELLABLE"
});
~~~

If the contract specifies an exact message, check it. If messages can be localized or reworded, favor error codes, types, and meaningful metadata.

### 8.3. Avoid try/catch blocks that swallow missing exceptions

This test passes falsely if no exception is thrown:

~~~typescript
try {
  await cancelService.cancel(shippedOrder.id, ownerId);
} catch (error) {
  expect(error).toBeInstanceOf(OrderNotCancellableError);
}
~~~

If the call does not throw, `catch` is skipped and the test exits with zero assertions executed. If you must use `try/catch`, fail explicitly when no error occurs:

~~~typescript
let caught: unknown;
try {
  await cancelService.cancel(shippedOrder.id, ownerId);
} catch (error) {
  caught = error;
}

expect(caught).toBeInstanceOf(OrderNotCancellableError);
~~~

Prefer framework `rejects` matchers where supported, as they express intent cleanly.

### 8.4. Verify state after exceptions too

For operations with side effects, verify:

- Order remains in its prior state if rejected.
- No new refund record exists.
- No success events were emitted.
- No unauthorized inventory adjustments occurred.
- Audit log records the rejected action if required by spec.

### 8.5. Do not accept any arbitrary exception

~~~typescript
await expect(action()).rejects.toThrow();
~~~

This checks only that *some* error occurred. It can pass on a `NullReferenceError`, timeout, or configuration bug when the test intended `ForbiddenError`. Check specific error types or codes per contract.

## 9. Before/after: false failure from overly tight assertions

### 9.1. Initial test

~~~typescript
test("cancel paid order", async () => {
  const response = await api.cancelOrder(paidOrder.id);

  expect(response.status).toBe(202);
  expect(response.body.message).toBe("Order cancelled successfully");
  expect(response.body.refundId).toBe("refund-1001");
});
~~~

The test fails after the product team updates the message to “Cancellation request received” and IDs are generated on a new sequence. Yet:

- Status is still 202.
- Code is still `CANCELLATION_ACCEPTED`.
- Order is still `CANCELLED_REFUND_PENDING`.
- Refund request was still created once.

If message and ID format are not fixed by contract, this is a false failure.

### 9.2. Improved test

~~~typescript
test("accepts cancellation of paid order and creates pending refund", async () => {
  const response = await api.cancelOrder(paidOrder.id);

  expect(response.status).toBe(202);
  expect(response.body).toMatchObject({
    code: "CANCELLATION_ACCEPTED",
    orderStatus: "CANCELLED_REFUND_PENDING",
    refundStatus: "PENDING"
  });

  const refunds = await refundRepository.findByOrderId(paidOrder.id);
  expect(refunds).toHaveLength(1);
  expect(refunds[0].amount).toBe(125000);
  expect(refunds[0].status).toBe("PENDING");
});
~~~

The improved test verifies the response contract and real refund state. It no longer breaks on uncontracted messages or generated IDs. Fixtures and repositories must be test-isolated so refund counts are unaffected by prior runs.

## 10. Before/after: missed defect from weak assertions

### 10.1. Hypothetical defect

A service change updates the order to `CANCELLED_REFUND_PENDING` yet forgets to create the refund request. The API still returns 202 and `CANCELLATION_ACCEPTED`.

### 10.2. Initial test

~~~typescript
test("cancel paid order", async () => {
  const response = await api.cancelOrder(paidOrder.id);

  expect(response.status).toBeGreaterThanOrEqual(200);
  expect(response.status).toBeLessThan(300);
  expect(response.body).toBeTruthy();
});
~~~

The test passes despite the missing refund. Assertions failed to check the core postcondition.

### 10.3. Improved test

~~~typescript
test("cancelling a paid order must create exactly one refund request", async () => {
  const response = await api.cancelOrder(paidOrder.id);

  expect(response.status).toBe(202);
  expect(response.body.code).toBe("CANCELLATION_ACCEPTED");

  const updatedOrder = await orderRepository.findById(paidOrder.id);
  expect(updatedOrder.status).toBe("CANCELLED_REFUND_PENDING");

  const refunds = await refundRepository.findByOrderId(paidOrder.id);
  expect(refunds).toHaveLength(1);
  expect(refunds[0]).toMatchObject({
    orderId: paidOrder.id,
    amount: 125000,
    status: "PENDING"
  });
});
~~~

If the service omits refund creation, the refund count or record assertion fails. The test is now sensitive to real defects.

## 11. Negative check suite for order cancellation

Happy paths test only part of the behavior. Supplement with rejected cases and no-side-effect checks.

| Scenario | Expected response/error | Order status | Refund side effect |
|---|---|---|---|
| Owner cancels paid, unshipped order | Accepted | `CANCELLED_REFUND_PENDING` | Creates exactly one refund request |
| Owner cancels unpaid order | Accepted per contract | `CANCELLED` | No refund created |
| Owner cancels `SHIPPED` order | `ORDER_NOT_CANCELLABLE` | Remains `SHIPPED` | No refund created |
| Another user cancels order | `FORBIDDEN` | Unchanged | No refund created |
| Resent with same idempotency key | Consistent response | No duplicate transition | Still only one refund |
| Provider errors after refund request | Error/pending state per contract | Never pretends refund succeeded | Record kept for retry/reconciliation if specified |

Every expected value must be confirmed from the specification. This table structures checks and does not replace business decisions.

## 12. Mutation testing and test sensitivity

Mutation testing evaluates a test suite's ability to catch small, intentional source code alterations. Tools generate modified versions (mutants), run tests, and check whether tests detect those changes.

### 12.1. What is a mutation?

Example code:

~~~typescript
function canCancel(order: Order): boolean {
  return order.status !== "SHIPPED";
}
~~~

A mutant flips the operator:

~~~typescript
function canCancel(order: Order): boolean {
  return order.status === "SHIPPED";
}
~~~

The mutant inverted the condition. If tests for `SHIPPED` still pass, the suite may lack assertions or negative cases.

### 12.2. Killed and survived mutants

- **Killed mutant:** tests FAIL against the mutated code. The suite detected the change.
- **Survived mutant:** tests still PASS. Causes include missing assertions, missing inputs, or changes outside observed behavior.
- **Equivalent mutant:** code alteration producing no observable behavioral difference in the relevant domain. Valid tests cannot distinguish it.
- **Invalid mutant:** mutated version fails to build or run for reasons unrelated to behavior under test.

Do not treat every survived mutant as proof of weak tests before verifying whether the mutation is meaningful or equivalent.

### 12.3. Mutation score

A common formula:

\[
\text{Mutation Score} =
\frac{\text{Killed Mutants}}
{\text{Valid Mutants} - \text{Equivalent Mutants}}
\times 100\%
\]

Exact definitions vary by tool, particularly regarding timeouts, uncovered lines, and invalid mutants. Follow your tool's conventions when reading reports.

### 12.4. Mutation testing exposes weak assertions

If deleting refund creation leaves tests passing, possible reasons include:

- Tests never assert refund records.
- Tests read stale fixture data.
- Tests do not isolate the database.
- Assertions check only a generic response.

Mutations highlight gaps in fault detection. Improve tests based on the contract rather than writing meaningless assertions solely to kill a specific mutant.

### 12.5. Mutation testing does not prove zero defects remain

A high mutation score shows tests detect many tool-generated mutations. It does not prove requirements are complete, oracles are correct, or every real bug type is modeled. Combine specification reviews, test design, coverage, and real defect analysis.

## 13. Assessing assertion sensitivity

Assertions have appropriate sensitivity when they:

- FAIL if mandatory behavior is removed or broken.
- PASS when internal implementation changes while preserving the contract.
- Check all key postconditions.
- Do not depend on other tests' data or state.
- Produce diagnostic failure messages.

### 13.1. Sensitivity questions

For each test, ask:

1. If the primary behavior is deleted, does the test FAIL?
2. If a condition is inverted, does the test FAIL?
3. If a side effect occurs twice, does the test FAIL?
4. If an error returns instead of success, does the test FAIL?
5. If a private method changes while keeping the contract, does the test still PASS?
6. If a non-contract message changes, does the test falsely FAIL?

### 13.2. Sensitivity check matrix

| Intentional change | Expected assertion behavior | If test still PASSES |
|---|---|---|
| Omit refund creation | Refund count/record assertion FAILS | Missing side-effect check |
| Allow cancelling `SHIPPED` order | Negative state assertion FAILS | Missing negative test |
| Create duplicate refund | Exact count assertion FAILS | Idempotency untested |
| Change message while keeping code/state | Test stays PASSING if message uncontracted | Assertion may be overly specific |
| Return wrong error code | Error code assertion FAILS | Exception assertion too broad |
| Change private helper keeping outcome | Test stays PASSING | Correct if helper is not contracted |

## 14. Diagnosing a failing test

When a test turns red, do not rush to change assertions or production code. Investigate in order:

1. **Read failure message:** which assertion failed, what were expected and actual?
2. **Check oracle:** is expected sourced from current requirements/contracts?
3. **Check fixture:** are data and preconditions right?
4. **Check assertion scope:** is the test checking the contract or implementation details?
5. **Reproduce:** rerun with identical build, inputs, clock, and dependencies if needed.
6. **Observe state:** inspect responses, database, and side effects.
7. **Compare against spec:** does actual violate confirmed rules?
8. **Classify:** product defect, test defect, oracle mismatch, environment/tool failure, or flaky.
9. **Fix the right layer:** update the test when the test is wrong; fix the product when behavior is wrong.
10. **Add regression:** ensure confirmed issues do not recur.

### 14.1. Never edit expected just to turn green before finding why

When actual differs from expected, changing expected immediately risks rubber-stamping a defect. Before editing:

- Trace the expected source.
- Check requirement version.
- Check input data.
- Check whether actual satisfies the contract.
- Document decisions if requirements changed.

### 14.2. Distinguishing test defects from product defects

| Symptom | Possibility to examine |
|---|---|
| Message differs while code/state match | Overly specific assertion |
| Expected computed by production function | Wrong oracle |
| Test passes even with mandatory side effect removed | Weak assertion |
| Test fails before action is invoked | Setup/environment/tool |
| Test fails only in parallel runs | Shared state, race, or test isolation |
| Any exception makes test pass | Exception assertion too broad |

### 14.3. Preserve evidence

Keep:

- Test ID and name.
- Build/commit.
- Expected and actual.
- Inputs and fixtures.
- Logs/traces or responses.
- Before/after data state.
- Seed if data was randomly generated.
- Run counts and retry conditions.

Do not record secrets or unnecessary personal data in reports.

## 15. Common assertion mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Using only truthy/falsy | Many wrong behaviors still pass | Check concrete values and postconditions |
| Checking only 2xx | Cannot distinguish business outcomes | Check status and contracted code |
| Unnecessary verbatim message checks | False failures when text updates | Check stable code/state |
| Hardcoding auto-generated IDs/times | Environment-dependent tests | Use fixed clocks or check format/relations |
| Expected reusing production helpers | Repeats the same defects | Build independent oracles |
| Testing only happy path | Misses rejection behaviors | Add negative checks |
| Checking only that an exception occurred | Wrong exception still passes | Check type/code and postconditions |
| Forgetting `await` on Promise assertions | Test exits before checking | `await` or return the Promise |
| Try/catch not failing when no error thrown | False-passing test | Use `rejects` matchers or explicit failure |
| Skipping side-effect checks | Data mutated erroneously undetected | Check related states and records |
| Over-asserting private calls/order | Tests break on refactoring | Check contracts and observable side effects |
| Unisolated fixtures | Results depend on other tests | Create dedicated data and scope cleanup |

## 16. Assertion review workflow before accepting a test

For each test case:

1. Record the requirement or contract the test protects.
2. Identify the test oracle and expected source.
3. Verify inputs establish the right preconditions.
4. Identify the primary behavior to observe.
5. List mandatory postconditions and side effects.
6. List what must not occur.
7. Choose contract-stable assertions.
8. Strip assertions tied to unnecessary implementation details.
9. Verify exception type/code and post-error state.
10. Test with intentional behavior edits or mutations where fitting.
11. Inspect failure output to verify others can diagnose it.
12. Link tests to requirements and defects if applicable.

### 16.1. Short review template

~~~text
TEST ASSERTION REVIEW

Test ID:
Requirement / Contract:
Test oracle and source:
Precondition / Fixture:
Action:

Positive assertions:
Negative assertions:
Exception assertions:
State and side-effect checks:

Potential over-specific assertions:
Potential weak assertions:
Mutation/sensitivity question:
Expected diagnostic evidence:
Review result: ACCEPT / UPDATE / BLOCKED
Reviewer:
~~~

## 17. Practice exercises

### Exercise 1 — Finding false-failure assertions

**Scenario:** An API returns status 202, code `CANCELLATION_ACCEPTED`, and status `CANCELLED_REFUND_PENDING`. Messages localize by locale, yet the test compares a fixed Vietnamese string.

Which assertions should stay and which need review?

**Suggested answer:**

Keep checks on status, code, and states per contract. Check exact message text only if wording is an acceptance criterion or contract. If messages are localized, verify translation keys/locales or fixed test-locale strings rather than hardcoding arbitrarily.

### Exercise 2 — Spotting weak assertions

**Scenario:** A cancellation test checks only that the response is non-null. Production is modified to skip refund creation, yet the test still passes.

Propose at least three additional assertions.

**Suggested answer:**

- Assert response code and order status.
- Assert exactly one refund record exists for the order.
- Assert refund amount and status.
- Assert retrying with the same idempotency key creates no second refund.

### Exercise 3 — Identifying a wrong oracle

**Scenario:** A test computes expected using production's `calculateDiscount`, then compares against an API output that also calls `calculateDiscount`.

Why might the test miss defects? Propose an alternative oracle.

**Suggested answer:**

If the production function is buggy, expected and actual share the error so the test passes. Use a confirmed decision table, independently hand-calculated examples, fixtures with reviewed expected values, or requirement-derived properties.

### Exercise 4 — Writing exception and negative checks

**Scenario:** `SHIPPED` orders cannot be cancelled. Write exception and postcondition checks.

**Suggested answer:**

~~~typescript
await expect(
  cancelService.cancel(shippedOrder.id, ownerId)
).rejects.toMatchObject({
  code: "ORDER_NOT_CANCELLABLE"
});

const after = await orderRepository.findById(shippedOrder.id);
expect(after.status).toBe("SHIPPED");
expect(await refundRepository.countForOrder(shippedOrder.id)).toBe(0);
~~~

Fixtures must be isolated and pre-operation state verified.

### Exercise 5 — Assessing sensitivity

**Scenario:** A test still passes after deleting the line creating the refund request.

State possible causes and investigation steps.

**Suggested answer:**

- Test lacks refund record assertions.
- Test reads stale fixtures or shared data.
- Assertions check only the response.
- Repository query filters on the wrong order ID.
- Test is not running against the newly modified build.

Add assertions on the exact refund linked to the order, verify database/fixture isolation, and rerun against the mutated build.

### Exercise 6 — Mutations and equivalent mutants

**Scenario:** A tool swaps the order of two internal log statements while all public behavior stays unchanged. Tests do not fail.

Is this a weak test?

**Suggested answer:**

Not necessarily. If log ordering is uncontracted and affects no observable side effect, the mutant may be equivalent within test scope. Do not add internal-detail assertions merely to kill mutants.

## 18. Self-check questions

**Question 1.** What is a false failure?  
**Answer:** A test reporting FAIL even though actual behavior satisfies the specification, typically due to unsuitable expected values, oracles, fixtures, or assertions.

**Question 2.** What is a missed defect?  
**Answer:** A product containing a defect while tests still PASS due to insufficient behavior checks or wrong oracles.

**Question 3.** Why are truthy assertions usually weak?  
**Answer:** They only verify existence/truthiness without verifying values, states, or critical side effects.

**Question 4.** When is comparing exact message text appropriate?  
**Answer:** When the specification commits to exact wording, such as legal text or explicit acceptance criteria.

**Question 5.** Why shouldn't expected values reuse the production function under test?  
**Answer:** The same defect can distort both expected and actual, causing false passes.

**Question 6.** What do negative checks verify?  
**Answer:** Prohibited behaviors or side effects that must not happen, such as not issuing refunds for ineligible orders.

**Question 7.** What does mutation testing help evaluate?  
**Answer:** A test suite's ability to catch intentional implementation alterations; it does not prove zero defects remain.

## Key Takeaways

Assertions are where tests turn requirements into executable checks. Weak assertions accept too many outcomes and miss defects; overly specific assertions fail despite compliant behavior; wrong oracles let expected and actual fail identically. A strong test checks the true contract, final state, mandatory side effects, negative behaviors, and meaningful exceptions.

When a test fails, verify expected, oracle, fixture, and actual before editing. When a test passes, ask whether dropping a critical behavior makes it fail. Mutation testing and intentional alterations gauge sensitivity, while assertion reviews prune unnecessary coupling to implementation details. The goal is a test suite that catches meaningful faulty changes without breaking on permitted internal refactors.
