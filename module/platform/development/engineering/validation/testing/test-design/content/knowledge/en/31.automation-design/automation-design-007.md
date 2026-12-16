# Specific Assertions with Diagnostic Failure Messages

In **VALIDATION_TESTING_TEST_DESIGN**, a test case produces evidence only when it verifies the exact condition requiring protection. An overly broad assertion may fail without pinpointing what went wrong; an assertion checking internal details may fail even when user behavior remains correct. When automated tests run in CI, failure messages must help readers quickly identify the expected result, actual result, and operational context.

A good assertion has three traits: it checks a meaningful behavior or invariant; it compares the actual outcome against an explicit expected result; and it supplies enough information to reproduce and localize the defect. Messages do not replace assertions. A readable message paired with the wrong condition still yields an untrustworthy test.

This lesson explains how to design specific assertions, actionable diagnostic messages, assertions for scalars/objects/collections/APIs/databases/UIs and asynchronous behavior, custom matchers, and common mistakes that make tests hard to read or brittle.

## 1. What Does an Assertion Do?

An assertion is the point in a test that confirms whether an observable condition holds true. When the condition fails, the test must stop or record a failure per the framework's mechanism.

A test typically has three parts:

1. **Arrange:** prepare initial data and state.
2. **Act:** perform the action under test.
3. **Assert:** verify outcomes and related invariants.

Example:

~~~ts
const order = await createOrder({ quantity: 2 });
await capturePayment(order.id);
const savedOrder = await orderRepository.findById(order.id);

assert.equal(
  savedOrder.status,
  "PAID",
  "Order " + order.id + " should be PAID after payment capture"
);
~~~

The assertion checks order status after payment capture. The message supplies the order ID and expected condition. If the test fails, readers know which entity and business transition are being verified.

## 2. Start from Expected Results

Before picking an assert function, write the expected result in business language:

- After payment confirmation, the order transitions to PAID.
- An invalid request creates no records.
- A duplicate event creates no additional transaction.
- An unauthorized user cannot view the resource.
- Line item totals equal the order total per pricing rules.

Then identify the right observation point and express the expected result via assertions.

Do not write tests merely because the framework provides a convenient matcher. For instance, verifying that an internal method was called may not prove the expected user behavior. Derive assertions from requirements, business rules, and component contracts.

## 3. Check Observable Behavior

Assertions should focus on outcomes observable by callers, users, or dependent components:

- Return values or responses.
- Persisted state.
- Committed side effects.
- Emitted events.
- Enforced access permissions.
- Final workflow state.

Avoid depending on:
- Internal variable names.
- Call counts of non-contractual helpers.
- Call order of internal functions without business significance.
- Private implementation object structures if unpublished.
- Volatile log text or exception wording.

If an interaction is contractual—such as sending exactly one capture command to the payment provider—asserting the interaction is appropriate. If it is merely an implementation detail, prefer checking final outcomes.

## 4. One Assertion Should Clearly State One Thing

Specific assertions pinpoint the exact violated condition. Avoid bundling unrelated conditions into one hard-to-read boolean expression.

~~~ts
// Hard to diagnose: only tells you one of several conditions failed.
assert(
  order.status === "PAID" &&
  order.paymentId !== null &&
  order.total === 25000 &&
  order.lines.length === 2
);
~~~

Split them up:

~~~ts
assert.equal(order.status, "PAID", "Order should be PAID after capture");
assert.ok(order.paymentId, "A captured order should reference its payment");
assert.equal(order.total, 25000, "Order total should match the two priced lines");
assert.equal(order.lines.length, 2, "Both requested order lines should be saved");
~~~

When the framework halts at the first assertion, that first failure points to the specific condition. If you want to collect multiple failures in one run, use soft assertions intentionally and ensure subsequent checks remain meaningful after earlier conditions fail.

There is no need to write a separate assertion for every trivial field. Check only conditions tied to requirements or likely to expose significant bugs.

## 5. Choosing the Right Comparison Type

| Assertion | What is checked | Example |
|---|---|---|
| Strict equality | Value and type per language/framework semantics | status equals PAID |
| Deep equality | Structure and values of objects/arrays | response contains expected fields |
| Identity/reference | Both variables reference the exact same object | cache returns exact instance when required by contract |
| Containment | Contains required element or substring | response includes error code |
| Membership | Value belongs to allowed set | status lies within enum |
| Numeric tolerance | Error falls within threshold | calculated result is close to expected |
| Predicate | A specific domain condition | expiration time is after creation time |

Do not use deep equality on every object. It can tie tests to timestamps, metadata, key ordering, or non-contractual internal fields.

## 6. Comparing Floating-Point Numbers and Tolerant Values

Floating-point numbers may not represent decimal numbers exactly. For computed results, choose one of these approaches:

- Compare within an absolute tolerance.
- Compare by relative tolerance when magnitudes vary widely.
- Use decimal or integer minor units for money when exact precision is required.
- Specify rounding rules and compare post-rounding values.

Example:

~~~ts
const actual = calculateRatio(1, 3);
const expected = 1 / 3;
const tolerance = 1e-10;
const difference = Math.abs(actual - expected);

assert.ok(
  difference <= tolerance,
  "Ratio difference should be <= " + tolerance +
    "; expected=" + expected + ", actual=" + actual + ", difference=" + difference
);
~~~

Do not pick a wide tolerance just to make tests pass. Thresholds must stem from required precision and calculation characteristics. For money, never use arbitrary tolerances to mask a one-minor-unit discrepancy.

## 7. Comparing Timestamps and Durations

Time assertions need to specify:
- Clock/timezone used.
- Expected precision.
- Inclusive vs. exclusive boundary.
- Whether async processing tolerance is permitted.
- Whether the timestamp originates on client, server, or database.

Instead of comparing against an uncontrolled system clock, inject a clock or use fixed timestamps.

~~~ts
assert.equal(
  reservation.expiresAt.toISOString(),
  "2026-12-10T10:15:00.000Z",
  "Reservation " + reservation.id + " should expire at the configured UTC deadline"
);
~~~

If the requirement is simply "expires after 15 minutes," the test can check the difference between two instants under a fixed clock. Do not use a wide window that lets timezone or rounding errors slip past.

## 8. Structure of a Good Failure Message

A helpful failure message typically answers:

1. **Which subject?** Order ID, synthetic user ID, event ID, test case ID.
2. **What was expected?** Expected value or invariant.
3. **What actually happened?** Actual value.
4. **In what context?** Action, prior state, relevant version, or configuration.
5. **Where to investigate next?** Correlation ID, request ID, fixture key, or log reference.

Template:

~~~text
<subject>:
  expected <expected condition>
  but observed <actual condition>
  after <action/context>
  correlation=<safe identifier>
~~~

Not every framework accepts custom messages on every matcher. Where unsupported, use clear test names, helpers with messages, or assertions at appropriate boundaries. Do not wrap an entire test in a try/catch just to emit one generic message.

## 9. Expected and Actual Must Be Distinguishable

A message reading "Assertion failed" carries almost zero diagnostic value. "Expected true but got false" likewise lacks context.

Compare:

~~~text
Poor:
  Expected true, got false.

Better:
  Order ord-104 should transition to PAID after PaymentCaptured.
  Expected status: PAID
  Actual status:   PENDING_PAYMENT
  Payment ID:      pay-test-18
  Event ID:        evt-test-42
~~~

For large objects, display the diff rather than dumping the entire object. For collections, state missing, extra, or duplicate elements. For sensitive data, print only synthetic IDs or masked values.

## 10. Messages Must Identify the Action and Observation Point

A good message describes why the assertion was performed:

- "Order must be PAID after receiving PaymentCaptured" is more useful than "status mismatch."
- "No reservation may be created when stock is 0" is more useful than "expected count 0."
- "User without billing role must not read invoice" is more useful than "response was not 403."

If the action involves multiple steps, state the crucial step. Avoid generic messages like "workflow failed" when the test can state "inventory reservation remained HELD after payment was declined."

## 11. Adding Context Without Bloating Messages

Context should help locate the exact run and data:
- Test ID or requirement ID.
- Entity ID.
- Event/request/correlation ID.
- Before and after state.
- Critical configuration names.
- Environment version when failures are platform-dependent.

No need to stuff entire fixtures, responses, or stack traces into the message. Frameworks normally supply stack traces and diffs. Messages should add domain context that stack traces cannot show.

An overly long message buries what matters. Put key fields first and format multi-line messages for complex comparisons.

## 12. Collection Assertions: Count, Membership, and Order

Collections have several verifiable properties:
- Element count.
- Presence/absence of an element.
- Set of elements.
- Element ordering.
- Absence of duplicates.
- Every element satisfies a predicate.

Determine whether ordering belongs to the contract. If an API returns an unordered result set, positional array comparison produces brittle tests.

~~~ts
const actualIds = results.map(item => item.id).sort();
const expectedIds = ["item-a", "item-b"].sort();

assert.deepEqual(
  actualIds,
  expectedIds,
  "Search should return exactly item-a and item-b; actual IDs: " + actualIds.join(", ")
);
~~~

If ordering is part of the contract, assert the order and explain the criterion:

~~~ts
assert.deepEqual(
  results.map(item => item.id),
  ["item-b", "item-a"],
  "Search results should be ordered by newest creation time first"
);
~~~

Never sort a collection before asserting when order itself is what needs verification.

## 13. Reporting Missing, Extra, and Duplicate Elements

For collections, a useful message can show:

~~~text
Expected IDs: [A, B, C]
Actual IDs:   [A, C, D]
Missing:      [B]
Unexpected:   [D]
Duplicates:   []
~~~

This is far faster to read than a long deep-equality diff. Build a helper that compares ID sets and returns a structured diff.

For large collections, print only the first few elements and total count. Keep full data in artifacts/reports if needed for investigation rather than printing thousands of records to CI logs.

## 14. Assertions for Objects and Responses

When checking objects, clarify:
- Required fields.
- Nullable fields.
- Defaulted fields.
- Optional/ignorable fields.
- Fields that are non-contractual metadata.
- Fields whose semantics matter more than representation.

Example:

~~~ts
assert.equal(response.status, 201, "Create order should return HTTP 201");
assert.equal(response.body.status, "PENDING_PAYMENT", "New order should await payment");
assert.ok(response.body.id, "Create order response should include an order ID");
assert.equal(response.body.currency, "VND", "Order currency should match the request");
~~~

If an API adds a telemetry or internal metadata field without affecting the contract, tests should not fail just because that field appeared. Use partial or object-specific assertions when only part of the structure is contractual.

## 15. Assertions for API Responses

An API test can check multiple layers:

1. HTTP status.
2. Content type and key headers.
3. Error/success codes.
4. Body schema and field semantics.
5. Persistence or side effects promised by the endpoint.
6. Authorization and data isolation.

Validation error example:

~~~ts
assert.equal(response.status, 422, "Invalid order input should be rejected");
assert.equal(response.body.error.code, "INVALID_QUANTITY", "API should identify the quantity rule");
assert.equal(response.body.error.field, "quantity", "Validation error should point to quantity");
assert.equal(await orderRepository.count(), 0, "Invalid input must not create an order");
~~~

A status code alone does not prove API contract compliance. Conversely, there is no need to assert every header if irrelevant to requirements.

## 16. Assertions for Databases and Persistence

Persistence tests should verify saved data at the right observation point:
- Re-read over a new connection or transaction when testing commits.
- Compare critical fields.
- Check relationships and foreign keys.
- Check record counts and uniqueness.
- Check invariants across multiple rows.
- Check that unrelated data remains untouched.

Example:

~~~ts
const saved = await repository.findById(orderId);

assert.equal(saved.status, "PAID", "Order " + orderId + " should be persisted as PAID");
assert.equal(saved.paymentId, paymentId, "Order " + orderId + " should reference payment " + paymentId);

const paymentCount = await paymentRepository.countByOrderId(orderId);
assert.equal(
  paymentCount,
  1,
  "Order " + orderId + " should have exactly one payment record; actual count=" + paymentCount
);
~~~

Do not assert only the in-memory object after calling a service. That object may have mutated even if the transaction rolled back or persistence failed.

## 17. Assertions for UI

UI tests should verify what users can see and interact with:
- Elements have the right roles and accessible names.
- Displayed content or status is accurate.
- Buttons are disabled when conditions disallow action.
- Validation messages are associated with their corresponding fields.
- Navigation leads users to the right screen.
- Sensitive data is hidden from unauthorized users.

Prefer locators by role, label, or accessible name when supported by the framework. Internal CSS class locators break easily when UI is refactored.

Error messages should state the screen, action, and expected visible content:

~~~text
Checkout page should show an error associated with the quantity field
after submitting quantity 0; no order confirmation should be visible.
~~~

Do not merely assert that text exists somewhere on the page. Confirm it is bound to the right control and form state.

## 18. Assertions for Asynchrony and Eventual Consistency

For asynchronous tasks, results may not appear immediately after triggering. Tests must define:
- Final target condition.
- Maximum allowed duration.
- Polling frequency or event-waiting mechanism.
- Whether intermediate states are valid.
- What happens upon deadline expiration.

Example:

~~~ts
await expect.poll(
  () => readOrderStatus(orderId),
  {
    message: "Order " + orderId + " should become PAID after capture event",
    timeout: 5000,
    intervals: [100, 250, 500]
  }
).toBe("PAID");
~~~

This example follows the Playwright Test API style. In other frameworks, use equivalent eventual-assertion mechanisms.

Do not use a fixed sleep followed by a single read. Sleeps can be too short on slow CI and too long on fast machines. Polling requires an explicit deadline and an expiration message.

## 19. Distinguishing Valid Intermediate States from Final States

A workflow may pass through `PENDING`, `PROCESSING`, then `SUCCEEDED`. If the requirement is eventual success, do not assert `SUCCEEDED` immediately after enqueuing.

Tests must specify:
- Which states are allowed while processing.
- Which states are terminal.
- Completion deadline.
- Error or timeout states.
- Permitted side effects in each state.

If the deadline expires while status remains `PROCESSING`, the message should state the last observed status, wait duration, and workflow ID. This helps distinguish a slow consumer from a stopped consumer.

## 20. Assertions for Exceptions and Errors

When testing errors, check:
- Error type or stable error code.
- Category/domain code.
- Associated field/resource.
- Retryability if part of the contract.
- Data state after the error.
- Forbidden side effects did not happen.

Do not merely assert "an exception was thrown." Any arbitrary exception could make the test pass for the wrong reason.

~~~ts
let caughtError;
try {
  await cancelOrder(deliveredOrder.id);
} catch (error) {
  caughtError = error;
}

assert.ok(caughtError, "Cancelling a delivered order should be rejected");
assert.equal(caughtError.code, "ORDER_ALREADY_DELIVERED", "Cancellation should return the delivered-order error");

const savedOrder = await orderRepository.findById(deliveredOrder.id);
assert.equal(savedOrder.status, "DELIVERED", "Rejected cancellation must preserve the delivered state");
~~~

If the framework provides dedicated exception matchers, use them to verify type and code. Never catch all exceptions and ignore them so tests pass.

## 21. Assertions for Side Effects and Interactions

Some contracts mandate specific side effects:
- Sending exactly one email.
- Emitting an event.
- Calling the payment provider with exact amount/currency.
- Releasing a reservation.
- Not calling a dependency on validation failure.

In those cases, spies/mocks help verify interactions. Keep assertions focused on meaningful payloads and required call counts.

~~~ts
assert.equal(
  paymentGateway.captureCalls.length,
  1,
  "Order " + orderId + " should trigger exactly one payment capture"
);

assert.deepEqual(
  paymentGateway.captureCalls[0],
  { orderId, amountMinor: 250000, currency: "VND" },
  "Payment capture for order " + orderId + " should use the approved amount and currency"
);
~~~

Do not assert the call order of every helper or call counts of internal methods outside the contract. If a request can retry, clarify which interactions may repeat and which must be idempotent.

## 22. Soft Assertions and Collecting Multiple Failures

Soft assertions let a test continue past certain failures to report multiple discrepancies in one pass. Use when conditions are independent and continuing remains safe.

Appropriate when:
- Checking multiple independent fields in a response.
- Checking multiple columns of a successfully fetched record.
- Checking multiple independent UI elements on a page.

Inappropriate when:
- Continuing after invalid fixtures or initial state.
- Passing values from a failed assertion into later steps.
- Continuing to trigger side effects after a guard condition failed.

Each soft assertion's message still needs its own context. A report listing ten lines of "expected true" is no easier to diagnose than the first assertion alone.

## 23. Custom Matchers for Business Language

Custom matchers can make tests more readable when expressing recurring domain concepts.

Examples:

~~~ts
expect(order).toBePaid();
expect(reservation).toBeReleased();
expect(account).toHaveNonNegativeBalance();
~~~

A good matcher needs:
- A name describing the business condition.
- Verification of one clear concept.
- Failure message showing expected, actual, and subject.
- No hidden assertions buried inside.
- No dependence on hard-to-reproduce global state.
- Unit tests for the matcher itself.

Message example:

~~~text
Expected reservation res-17 to be RELEASED after payment rejection.
Actual status: HELD.
Order: ord-104.
~~~

Avoid overly generic matchers like `toBeCorrect` or `toWork`. Vague names strip away the information tests should communicate.

## 24. Assertion Helpers and the Risk of Hiding Stack Traces

Shared helpers can standardize messages and reduce repetition:

~~~ts
function assertOrderStatus(order, expectedStatus, context) {
  assert.equal(
    order.status,
    expectedStatus,
    "Order " + order.id + ": expected " + expectedStatus +
      ", got " + order.status + ". Context: " + context
  );
}
~~~

Helpers should preserve stack traces pointing back to the calling test when supported by the framework. Avoid catching assertion errors and throwing a generic error that loses the failing test line.

Extract only repeated, stable rules into helpers. Do not create abstractions merely to shorten a single simple assertion.

## 25. Using Test Names and Test IDs as Part of Diagnostics

Failure messages are not the only place carrying context. Test names should describe condition and outcome:

~~~text
Poor:
  should work
  test order

Good:
  rejects cancellation when the order is already delivered
  keeps one payment record when the capture event is redelivered
  returns validation details when quantity is outside the allowed range
~~~

If the project uses requirement IDs or test case IDs, include them in test names or report metadata. When CI runs in parallel, IDs link failures directly to requirements and test data.

Do not cram the entire expected result into the test name. Keep names short enough to scan in reports; messages supply actual values and context.

## 26. Parameterized Tests Need Messages Identifying Each Case

When running one test across many inputs, every case must have a clear label. Otherwise CI may report only that the test template failed without showing which dataset broke.

~~~ts
const cases = [
  { label: "zero quantity", quantity: 0, expected: "INVALID_QUANTITY" },
  { label: "negative quantity", quantity: -1, expected: "INVALID_QUANTITY" },
  { label: "valid quantity", quantity: 2, expected: null }
];

for (const testCase of cases) {
  test("create order: " + testCase.label, async () => {
    const result = await tryCreateOrder({ quantity: testCase.quantity });
    assert.equal(
      result.errorCode ?? null,
      testCase.expected,
      "Case " + testCase.label + ": quantity=" + testCase.quantity
    );
  });
}
~~~

Labels should state the equivalence class or boundary under test. Avoid bare indices like 0, 1, 2 that omit meaning.

## 27. Property-Based Tests and Reproduction Messages

Property-based testing generates many inputs. When a property fails, reports must retain:
- Seed or reproduction info.
- Shrunk minimal failing input.
- Violated property.
- Generator/configuration version if relevant.

For example, property: sum of allocations does not exceed total limit. On failure, the message should display the minimal shrunk list of values and the actual sum.

Never print just "property failed." Save the seed and re-run instructions so developers can reproduce the exact case.

## 28. Snapshot Assertions and When to Avoid Them

Snapshots help when large structures undergo intentional changes needing review. However, snapshots can obscure expected outcomes if reviewers blindly update snapshots to make tests green.

Use snapshots when:
- Output structure is stable.
- Diffs are easy to read.
- Snapshots are reviewed like product changes.
- Separate assertions verify critical invariants.

Avoid snapshots when:
- Objects hold timestamps, random IDs, or volatile metadata.
- Output is huge and hard to review.
- Only a few fields carry business meaning.
- Snapshots risk mechanical updates after regressions.

For large responses, assert key fields with specific matchers and snapshot only the remaining structure if truly necessary.

## 29. Avoiding Brittle Assertions and Over-Specification

Brittle tests commonly fail due to non-contractual details:
- Asserting entire objects packed with metadata.
- Asserting unpromised collection order.
- Asserting localized UI wording.
- Asserting exact timestamps from system clocks.
- Asserting internal helper call counts.
- Asserting unstable CSS classes or DOM structure.
- Asserting log messages instead of error codes.

Ask: if the implementation is refactored while users still receive the exact right behavior, should the test keep passing? If yes, the assertion is inspecting too deeply into internals.

Do not loosen assertions to the point of missing bugs. The goal is verifying everything in the contract while ignoring meaningless details.

## 30. Testing Localization and Error Messages

If the product supports multiple languages, displayed copy may vary while error codes or semantics remain constant.

API tests should prioritize stable error codes and field paths. UI localization tests can check copy per specific locale, provided the locale appears in the test name and context.

Example:
- API returns code `INVALID_QUANTITY` in all locales.
- Vietnamese UI displays the approved Vietnamese message.
- English UI displays the corresponding English message.

Do not assert a Vietnamese phrase in a test running under an English locale. Avoid overly broad substrings that might accidentally match another message.

## 31. Security and Authorization Assertions

Authorization tests must check both allowed and forbidden outcomes:
- Authorized users can read resources.
- Unauthorized users receive the appropriate error.
- Responses expose no forbidden data.
- No side effects occur when requests are denied.
- Other tenants' resources are not leaked via error messages.

Example:

~~~ts
assert.equal(response.status, 403, "User without billing permission must be denied");
assert.equal(response.body.invoice, undefined, "Denied response must not expose invoice data");

const exportCount = await auditRepository.countByAction("INVOICE_EXPORTED");
assert.equal(exportCount, 0, "Denied export must not create an export audit event");
~~~

CI diagnostics can use synthetic fixture IDs. Never place real personal data or live tokens into messages.

## 32. Diagnosing Asynchronous Tests and Race Conditions

When assertions fail in async workflows, important context includes:
- Entity ID.
- Event/request ID.
- Sequence/version or offset.
- Before and after state.
- Awaited deadline.
- Polling/retry attempts.
- Involved consumer or worker.

Example:

~~~text
Order ord-test-8 did not reach PAID before the 5s deadline.
Last observed status: PAYMENT_PENDING
Expected status:      PAID
Payment event:        evt-test-19
Last poll:            20
~~~

Do not log sensitive payloads or tokens. If extra data is required, store controlled traces/artifacts and include a reference in the failure report.

## 33. Separating Assertion Failures from Setup Failures

An assertion is meaningful only when Arrange and Act succeeded. If fixtures fail to create, the database fails to connect, or the test user cannot log in, do not turn setup errors into business failures.

Categories:
- Setup failure: environment or fixture not ready.
- Action failure: operation failed to complete per contract.
- Assertion failure: actual outcome differs from expected.
- Teardown failure: cleanup failed to complete.

Reports must preserve failure categories and matching stack traces. Do not catch setup errors and continue asserting on null values, which generates noisy secondary failures.

## 34. Message Guidelines for Common Situations

| Situation | Required message contents |
|---|---|
| Scalar mismatch | Subject, expected, actual |
| Object mismatch | Differing fields and both values |
| Collection mismatch | Missing, unexpected, duplicate, count |
| API error | Method/path, status, error code, request ID |
| Database state | Entity ID, expected state, actual state, transaction context |
| UI mismatch | Page/role/label, action, expected visible state |
| Async timeout | Entity/event ID, deadline, last observed state, attempt count |
| Permission failure | Synthetic role/context, expected access, actual response |
| Compatibility failure | Combination ID, version/config fingerprint |

Messages should use consistent domain terminology matching test reports. Avoid generic words like "wrong," "bad," or "failed" without specific conditions.

## 35. Comprehensive Example: Order Payment Test

Requirement: upon successful payment capture, the order transitions to `PAID`, has exactly one payment record, and emits one `OrderPaid` event. When the same event is redelivered, state and side effects do not change further.

~~~ts
test("redelivered capture event does not duplicate payment effects", async () => {
  const order = await createPendingOrder({ totalMinor: 250000 });
  const event = paymentCapturedEvent({
    eventId: "evt-test-42",
    orderId: order.id,
    paymentId: "pay-test-18",
    amountMinor: 250000
  });

  await consumer.handle(event);
  await consumer.handle(event);

  const savedOrder = await orderRepository.findById(order.id);
  const payments = await paymentRepository.findByOrderId(order.id);
  const paidEvents = await eventRecorder.findByTypeAndAggregate("OrderPaid", order.id);

  assert.equal(
    savedOrder.status,
    "PAID",
    "Order " + order.id + " should remain PAID after duplicate PaymentCaptured delivery"
  );
  assert.equal(
    payments.length,
    1,
    "Order " + order.id + " should have one payment record; actual count=" + payments.length
  );
  assert.equal(
    paidEvents.length,
    1,
    "Order " + order.id + " should emit OrderPaid once; actual count=" + paidEvents.length
  );
});
~~~

This test has three independent assertions: order status, payment record count, and event count. If one fails, the message pinpoints the specific invariant. The test also reads state after consumer processing rather than checking only a return value.

## 36. Common Assertion Design Mistakes

1. **Message only says assertion failed.** Lacks expected/actual/context.
2. **Asserting one huge boolean expression.** Cannot tell which sub-condition failed.
3. **Asserting internal details.** Tests break on refactoring despite intact behavior.
4. **Deep equality on whole objects.** Non-contractual metadata causes false failures.
5. **Ignoring meaningful order.** Sorting collections even though ordering is required.
6. **Asserting unpromised order.** Tests turn brittle across runs.
7. **Arbitrary tolerances.** Masks discrepancies exceeding allowed limits.
8. **Direct system clock usage.** Tests depend on real wall-clock time.
9. **Checking only that an exception occurred.** Misses error type and post-error state.
10. **Checking only HTTP status.** Misses error codes, fields, and side effects.
11. **Checking only in-memory objects.** Fails to prove data committed.
12. **Using sleeps for eventual assertions.** Non-deterministic and hard to diagnose.
13. **Soft asserting after broken setup.** Generates cascades of secondary errors.
14. **Helpers swallowing stack traces.** Reports fail to point to the real test.
15. **Messages containing secrets or sensitive data.** CI logs become leakage vectors.
16. **Parameterized tests lacking case labels.** Hard to identify failing inputs.
17. **Huge unreviewed snapshots.** Regressions get casually rubber-stamped.
18. **Not saving property test seeds.** Failing inputs cannot be reproduced.

## 37. Checklist for Specific Assertions and Diagnostic Messages

- [ ] Expected results derive from requirements or business rules.
- [ ] Assertions verify observable behavior.
- [ ] Each assertion describes one meaningful condition.
- [ ] Comparison operators match data types.
- [ ] Numeric tolerances and time boundaries are justified.
- [ ] Failure messages include subject, expected, and actual.
- [ ] Context includes IDs or actions needed for reproduction.
- [ ] Collection diffs pinpoint missing/extra/duplicate items.
- [ ] Object assertions check only contractual fields.
- [ ] API assertions check status, error code, and required semantics.
- [ ] Database assertions read persisted data at the right boundary.
- [ ] UI assertions use user-observable states.
- [ ] Async assertions specify deadlines and last observed state.
- [ ] Exception assertions check error type/code and post-error state.
- [ ] Side effects are checked when part of the contract.
- [ ] Soft assertions are used only when conditions are independent.
- [ ] Custom matchers have clear messages and dedicated tests.
- [ ] Parameterized/property tests preserve labels and reproducible seeds.
- [ ] Messages contain no secrets or sensitive data.
- [ ] Setup, action, assertion, and teardown failures are distinguished.

## 38. Practice Exercise

An order creation service has the following requirements:
- Valid requests create an order in `PENDING_PAYMENT` status.
- Quantity must be greater than 0.
- Total equals sum of line items plus shipping fee minus discount.
- `PaymentCaptured` transitions the order to `PAID`.
- Duplicate events do not create a second payment record or `OrderPaid` event.
- Unauthorized users cannot view invoices.

Design assertions for the following cases:

1. Quantity equals 0.
2. Request missing customer ID.
3. Successful order creation with two line items.
4. Total miscalculated by one minor currency unit.
5. Payment capture succeeds.
6. `PaymentCaptured` is redelivered.
7. Consumer fails to finish before deadline.
8. User lacks permission to read invoice.

For each test, record:
- Requirement/test ID.
- Expected result.
- Observation point.
- Specific assertions.
- Failure message with expected, actual, and context.
- Data permitted to appear in CI reports.

**Self-assessment criteria:** Assertions verify the exact contract; messages state subject and discrepancy; tests do not depend on unstable implementation details; async tests enforce deadlines; side effects and persisted state are verified; failures are traceable and reproducible.

Assertions form the conclusion of a test case. When verified conditions are specific, observation points are well chosen, and failure messages clearly state expected, actual, and context, CI results do more than flag red tests—they supply evidence showing which behavior broke and where to begin investigating.
