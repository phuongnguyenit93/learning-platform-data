# Reviewing Tests for Clear Objectives, Sufficient Data, and Reliable Oracles

In **VALIDATION_TESTING_TEST_DESIGN**, a test is only valuable when it targets the exact behavior that needs protection, prepares enough data to trigger that behavior, and has a way to determine the correct outcome based on a trustworthy source. A test may pass repeatedly yet remain useless if it cannot fail when the behavior is broken. Conversely, a test may fail frequently merely because data is missing, the environment is unstable, or assertions depend on details outside the contract.

Reviewing a test requires examining three components together:

1. **Objective:** which requirement, rule, or risk is the test proving?
2. **Data:** are the initial state and inputs sufficient, valid, representative, and isolated?
3. **Oracle:** what basis tells us whether the observed result is right or wrong?

This lesson guides you through reviewing test case quality, checking traceability, evaluating fixtures and test data, verifying oracles, identifying false positives/false negatives, simplifying tests while preserving defect-detection capability, and organizing evidence-based reviews.

## 1. Three Pillars of a Reliable Test

A good test must simultaneously have a clear objective, appropriate data, and a reliable oracle.

| Pillar | Review question | Signs of adequacy |
|---|---|---|
| Objective | What is the test protecting? | Has a specific requirement, business rule, invariant, or risk |
| Data | Do the input and initial state trigger the exact condition? | Has preconditions, required data, and suitable variants |
| Oracle | How do we know the result is correct? | Expected result has an independent source of truth, observable assertions |

Missing one pillar diminishes the value of the entire test:
- Having an objective without sufficient data: the test does not reach the branch to be checked.
- Having data with a vague objective: the test only verifies an incidental state.
- Having an objective and data with a wrong oracle: the test may mistakenly confirm a broken result as correct.

## 2. Writing the Test Objective as a Verifiable Sentence

The objective should state the condition, action, and result to be protected. The test name can follow the structure:

~~~text
<initial condition> + <action> + <expected result>
~~~

Examples:
- When an order is already delivered, a cancellation request is rejected and the status remains DELIVERED.
- When quantity equals 0, the API returns an INVALID_QUANTITY error and does not create an order.
- When PaymentCaptured is redelivered, only one payment record exists.
- When a user does not belong to the tenant owning the invoice, the response does not contain invoice data.

Names like `should work`, `test order`, or `handles error` do not describe the objective clearly enough. A reviewer cannot tell which rule the test protects just by looking at the name.

## 3. Objectives Must Link to a Requirement or Risk

Each test should link to at least one basis:
- Requirement ID.
- Business rule.
- API/event contract.
- State invariant.
- Known risk or defect.
- Non-functional criteria.

This link answers why the test exists and helps detect gaps when requirements change.

Examples:

| Test ID | Basis | Protected behavior |
|---|---|---|
| ORD-CANCEL-004 | BR-ORDER-12 | Do not cancel a delivered order |
| PAY-DUP-002 | EVT-PAYMENT-07 | Duplicate payment event does not create a second charge |
| AUTH-TENANT-003 | SEC-DATA-04 | Do not read another tenant's data |
| INV-BOUNDARY-005 | REQ-INVENTORY-09 | Do not allow negative inventory |

If a test cannot be linked to a requirement, invariant, or risk, ask whether it is testing an unnecessary implementation detail. Useful technical tests may be kept, provided their technical objective is explicitly documented.

## 4. Distinguishing Test Objective from Execution Steps

Test steps describe how to set up and drive the scenario; the objective describes what needs to be proven.

Example steps:
1. Create an order.
2. Call the payment API.
3. Publish an event to the broker.
4. Read back from the database.

These steps do not yet tell us what the test is verifying. The objective could be "duplicate PaymentCaptured does not increase the number of payment records." Once the objective is clear, a reviewer can evaluate whether each step is necessary.

A test with many steps does not necessarily have a broad objective. If the steps verify multiple independent rules, consider splitting the test so each failure points to a single behavior.

## 5. Defining the Right Test Scope and Level

The objective must also match the test level:

| Level | What should be proven | Typical observation points |
|---|---|---|
| Unit | A single rule or unit of logic | Return value, object state |
| Component/service | Contracts between components within a boundary | Response, repository, event recorder |
| Integration | Real interaction between components | Database, broker, HTTP dependency |
| Contract | Provider and consumer follow schema/semantics | Request/response or event contract |
| End-to-end | Critical user flows work across the system | UI, API, final state, and side effects |

Do not use E2E tests to check hundreds of simple variants of a calculation function if unit tests can do so more clearly and quickly. Conversely, a unit test does not prove that a real database engine executes transactions correctly.

## 6. Checking Preconditions and Initial State

A test case needs to specify the conditions before the action:
- Whether the entity already exists.
- Current status.
- Related data relationships.
- User/role/tenant.
- Configuration or feature flags.
- Time, timezone, or deadline.
- State of dependencies.
- Event history already applied.

For example, a test for "cannot cancel a delivered order" must create an order that is genuinely in the DELIVERED state. If the fixture creates the order in PENDING_PAYMENT, the test might still receive an error, yet be checking a different rule.

Review initial data by asking: if a field is omitted or a relationship is changed, does the test still trigger the same rule? If not, that data is part of the precondition and must be made explicit.

## 7. Sufficient Data Means Enough to Trigger the Behavior

Sufficient data does not mean generating huge amounts of data. It means having all the information needed to:
- Pass unrelated setup and validation.
- Reach the target branch or state.
- Distinguish the expected result from plausible wrong results.
- Observe invariants and side effects.

For example, testing an order quantity limit requires an active/sellable product, an authorized user, a valid price, and suitable inventory quantity. If the product is discontinued, the test will fail at an earlier step before checking the quantity limit.

## 8. Using Minimal Yet Meaningful Data

Minimal data makes tests easier to understand and reduces unrelated failure causes.

For example, to test that an order has exactly one payment record:
- One valid customer.
- One order with a defined total.
- One payment event.
- One required consumer and repository.

There is no need to create a history of dozens of orders, multiple products, or extra users if they do not affect the objective.

However, minimal does not mean unrealistic synthetic data. If the rule depends on tenant, currency, reservation status, or multi-line relationships, all of those attributes must be retained.

## 9. Representative Data for Equivalence Classes and Boundaries

When reviewing test data, identify which class the data represents:
- Normal valid.
- Invalid.
- Lower/upper boundary values.
- Empty/null/missing values.
- Specially formatted values.
- Combinations of related fields.

Example quantity limit from 1 to 20:

| Value | Meaning |
|---:|---|
| -1 | Below valid domain |
| 0 | Just below lower boundary |
| 1 | Valid lower boundary |
| 2 | Normal valid value |
| 20 | Valid upper boundary |
| 21 | Just above upper boundary |

Do not just pick an arbitrary value inside the range. A test with quantity = 5 does not prove that boundary 1 or 20 is handled properly.

## 10. Checking Relational Data and Consistency

Many rules depend on relationships between records:
- An order must belong to a customer.
- A payment must reference the right order.
- An item must belong to a product and warehouse.
- An invoice must belong to a tenant.
- A child record must reference an existing parent.

Test data must reflect those relationships. A fixture with a syntactically valid ID that references the wrong parent can trigger a foreign key or authorization error before reaching the target.

For security tests, create at least two tenants or two principals to prove data isolation. Creating only one tenant and asserting "does not see other data" does not prove tenant isolation.

## 11. Checking Stateful and Historical Data

For state transitions, current data alone may not suffice. Prior history or state is needed:
- Order has already been delivered.
- Payment has already been captured.
- Event ID has already been processed.
- Reservation has expired.
- User has been locked after a number of failed logins.

The test should make clear whether the state is constructed directly or formed via preceding actions. If history is part of the contract, build history through the appropriate API/service. If the objective is to test a unit branch, state may be constructed directly, provided it is valid according to the model.

## 12. Fixtures, Builders, and Factories

A fixture is the prepared data for a test. Builders/factories help create data consistently and reduce duplication.

A good builder:
- Has valid defaults.
- Allows overriding relevant fields.
- Does not create unexpected side effects.
- Generates stable or per-test unique IDs.
- Expresses relationships clearly.
- Does not hide important state.

Example:

~~~ts
const order = orderBuilder()
  .forCustomer(customerId)
  .withStatus("DELIVERED")
  .withTotalMinor(125000)
  .build();
~~~

When reading a test, a reviewer must be able to see important conditions. If the DELIVERED status is buried deep in a factory's default, the test name and arrange section can become misleading.

## 13. Do Not Let Fixture Defaults Decide an Implicit Objective

Convenient defaults can make a test depend on unseen values:
- Default currency.
- Default timezone.
- Default tenant.
- Default feature flag.
- Default status.
- Default permission.

If a default affects the behavior under test, declare it explicitly in the test or use a descriptively named builder. Reviewers should not have to open multiple helpers just to know what configuration the test runs with.

## 14. Isolating Data Between Tests

Tests must be independent so they can run individually, in parallel, or in any order.

Common techniques:
- Dedicated database/schema per test run.
- Transaction rollback when appropriate.
- Fixture IDs namespaced per test.
- In-memory fakes with explicit lifecycles.
- Cleanup by owner/test ID.
- Resetting queues/caches between tests.

Do not share a mutable record across multiple tests if they can overwrite each other's state. Do not rely on test execution order to create data for subsequent tests.

A test that only passes when run after another test is a sign of hidden dependency. Run the test in isolation and shuffle execution order to detect this.

## 15. Cleanup and Data Lifecycle Management

Cleanup must remove or isolate test data without breaking other data.

Review:
- Does cleanup run even when assertions fail?
- Does it delete only records belonging to the current test?
- Does it clean up message queues, caches, and object storage?
- Does it wait for background tasks to finish before deleting fixtures?
- Does it leave behind data that causes subsequent tests to fail?

Do not truncate entire shared tables or wipe shared buckets unless running in an isolated environment. Cleanup should be scoped by namespace or specific IDs.

## 16. Valid Data and Invalid Data Must Be Distinguished

Invalid input tests must be valid enough in all other dimensions so that the target error is the first cause.

Example testing a malformed email:
- Customer exists.
- Tenant is valid.
- Request has all other required fields.
- Only the email is invalid.

If a request simultaneously lacks a customer ID, has an invalid currency, and has a malformed email, the result may be whichever error fires first in validation order. The test no longer isolates the email rule.

You may have a test with multiple simultaneous errors to check error precedence or validation error aggregation, but that objective must be explicitly stated.

## 17. What Is an Oracle?

A test oracle is the basis or mechanism that determines whether the actual output is correct. An oracle can come from:
- Requirements or business rules.
- API/event contracts.
- Decision tables or state models.
- An independently specified formula.
- Verified reference data.
- An independent reference implementation.
- Invariants or invariant relationships.
- Output from an already-trusted independent system.

An oracle does not have to be a hardcoded value. For automatically generated inputs, the oracle can be a property that must always hold.

## 18. Oracles Must Have an Independent Basis

A major risk is computing expected values using the exact logic under test. If both production code and the test helper share a bug, the test still passes.

Unreliable example:

~~~ts
const expected = productionPricing.calculateTotal(cart);
const actual = productionPricing.calculateTotal(cart);
assert.equal(actual, expected);
~~~

Both sides use the same implementation, so the comparison cannot detect a pricing calculation bug.

A more reliable oracle computes the expected result from business-verified examples or an independent formula:

~~~ts
const expectedMinor = 2 * 12500 + 3000 - 2000;
const actualMinor = productionPricing.calculateTotalMinor(cart);

assert.equal(
  actualMinor,
  expectedMinor,
  "Two item lines plus shipping minus discount should total 26000 minor units"
);
~~~

The numerical example is illustrative; actual expected values must follow the product's pricing, tax, and rounding rules.

## 19. Avoiding Oracles That Duplicate Implementation Bugs

Warning signs of an oracle sharing bugs with the implementation:
- Calling the same production function to compute the expected value.
- Copying the exact algorithm into a test helper.
- Using the same mapping or lookup table from production.
- Generating expected output using the same serializer/deserializer under test.
- Comparing two results from the same dependency.

If a reference implementation is needed, choose an independent, verified source implemented differently. For complex formulas, use independently calculated and reviewed examples or additional invariant checks.

## 20. Oracles from Approved Examples

Example-based oracles use confirmed inputs and outputs.

Example fee calculation table:

| Quantity | Unit price | Shipping fee | Discount | Expected total |
|---:|---:|---:|---:|---:|
| 2 | 12,500 | 3,000 | 2,000 | 26,000 |
| 1 | 50,000 | 0 | 0 | 50,000 |
| 3 | 10,000 | 5,000 | 5,000 | 30,000 |

Tests should trace these rows back to approved rules or business documents. Do not treat examples invented by the test author as authoritative if the business rule is unclear.

## 21. Invariant-Based Oracles

An invariant is a condition that must always hold true regardless of the specific input within the valid domain.

Examples:
- Account balance cannot be negative if the account does not support overdraft.
- Total allocation cannot exceed the limit.
- An event ID is applied at most once.
- Every payment record must reference exactly one order.
- Reserved quantity cannot exceed available reservable inventory.
- The sum of split parts must equal the original total according to rounding rules.

Invariants can check across more inputs and states than a single specific expected value. However, scope and exceptions must be clearly stated. For instance, a negative balance may be valid for an account with an overdraft limit.

## 22. Metamorphic Relation Oracles

When knowing the exact output for every input is difficult, check relationships across runs:
- Increasing quantity by one unit increases the total by exactly the unit price when there is no tiered discount.
- Reordering inputs does not change the result if the operation is defined as order-independent.
- Encoding then decoding valid data must restore the original value.
- Splitting a batch into two batches must preserve the aggregate result if the contract permits.
- Applying the same idempotent operation twice yields the same business outcome as applying it once.

Metamorphic relations must also have a valid basis. If tiered discounts apply, increasing quantity may change the effective unit price; do not apply linear relations outside their valid scope.

## 23. Oracles from Differential Testing

Differential testing compares multiple independent implementations on the same input:
- Two different parsers.
- Two supported database engines.
- A new version and a reference version.
- A new implementation against a verified reference implementation.

A difference does not automatically mean one side is wrong. Common semantics must be defined and outputs normalized before comparison. For example, databases may return rows in different orders if a query has no ORDER BY; the test must compare result sets rather than incidental ordering.

## 24. Oracles for State and Side Effects

For workflows, checking only the returned output may be insufficient. The oracle needs to check:
- Final aggregate state.
- Committed records.
- Created events/outbox entries.
- Side effect count.
- Absence of forbidden side effects.
- Relationships across records.

Example payment capture:
- Expected: order is PAID.
- Expected: exactly one payment record.
- Expected: one OrderPaid event.
- Expected: no refund request.

A 200 response alone does not prove all four conditions. Choose an appropriate observation point for each invariant.

## 25. Checking Whether an Oracle Can Detect Defects

Ask a counterfactual question:

**If the implementation has a specific bug, will this assertion fail?**

Example pricing total test:
- If production omits the shipping fee, the oracle must detect it.
- If production applies the discount twice, the oracle must detect it.
- If production rounds incorrectly by one minor unit, the oracle must detect it.

If a test only asserts `total > 0`, many severe bugs will still pass. Assertions must be strong enough to distinguish the expected result from plausible wrong results.

Mutation testing can help evaluate detection strength: intentionally alter operators, remove conditions, or change values in the code to see if tests fail. Mutation score is a signal, not the sole goal; review surviving mutants to see what assertions are missing.

## 26. False Positives and False Negatives in Tests

In test reviews:

- **False positive:** a test passes even though the behavior is wrong.
- **False negative:** a test fails even though the behavior meets requirements.

Causes of false positives:
- Oracle uses the same implementation.
- Assertions are too weak.
- The test does not reach the target branch.
- Checking only the response while ignoring state/side effects.
- Mocks replace the entire behavior under test.

Causes of false negatives:
- Asserting details not belonging to the contract.
- Unstable data or environment.
- Wait timeouts that are too short.
- Relying on unguaranteed ordering.
- Shared or leaked fixtures across tests.

The review goal is to reduce both. Loosening assertions merely to avoid flaky tests can turn false negatives into false positives.

## 27. Checking Determinism

With the same code, inputs, and controlled environment, a test should produce consistent results.

Sources of non-determinism:
- System clock.
- Unsaved random seeds.
- Network or external services.
- Concurrency and race conditions.
- Shared data.
- Unstable collection ordering.
- Uncontrolled retries and timeouts.

Solutions:
- Inject a clock.
- Fix or log the random seed.
- Use fake dependencies for unit tests.
- Use barriers/latches for concurrency.
- Use isolated data.
- Poll with a deadline instead of fixed sleeps.
- Record the environment fingerprint.

A deterministic test does not mean mocking everything. Integration tests can use real dependencies in a managed environment with explicit synchronization mechanisms.

## 28. Checking Test Independence and Repeatability

A test must be able to run:
- By itself.
- Within the full suite.
- In a different order.
- In parallel if the framework supports it.
- Repeatedly after a failure.

If the outcome depends on a preceding test, look for shared state, leaked data, caches, queues, or static variables.

Useful review experiments:
1. Run the test alone.
2. Run the test twice consecutively.
3. Reverse its order relative to related tests.
4. Run in parallel if the environment allows.
5. Re-run in a clean environment.

Do not use CI retries to hide flaky tests. Retries can help collect evidence, but unstable tests still need investigation.

## 29. Checking Whether the Test Actually Reaches the Target

A test can pass because the branch to be checked was never executed.

Examples:
- Testing an authorization error, but the request is rejected earlier by validation.
- Testing a timeout, but the mock dependency returns an error immediately.
- Testing duplicates, but the two events have different IDs.
- Testing rollback, but the transaction never started.
- Testing a boundary, but the input sits in the middle of the valid domain.

Review Arrange/Act steps and observations to prove the target branch occurred. Event recorders, contract-boundary spies, state transitions, or test coverage can assist; do not rely solely on line coverage.

## 30. Coverage Does Not Replace Oracle Quality

Line/branch coverage shows which code executed; it does not prove tests have strong enough assertions.

For example, a pricing line executes, yet the test only asserts that the result is greater than 0. High coverage can still miss calculation errors.

Combine:
- Requirement coverage.
- Branch/condition coverage where appropriate.
- Boundary coverage.
- State/transition coverage.
- Mutation testing or fault injection.
- Review of expected result and assertion quality.

Do not use a single coverage percentage as proof that a test suite is reliable.

## 31. Simplifying Tests While Preserving Defect Detection

Simplification removes unnecessary parts so tests are easier to understand, faster to run, and easier to diagnose, while preserving the objective and detection capability.

What can be simplified:
- Remove unrelated data.
- Remove unnecessary setup steps.
- Reduce the number of mocks and helper layers.
- Split multiple independent objectives.
- Replace sleeps with synchronization signals.
- Replace full-object assertions with assertions on key invariants.
- Use clear fixture builders.

Do not simplify by removing necessary preconditions, removing critical assertions, or mocking out the dependency under test.

## 32. Finding a Minimal Scenario to Reproduce a Failure

When a test fails, reduce inputs and execution steps incrementally to find the smallest cause:

1. Keep the input that triggers the failure.
2. Remove fields with no effect.
3. Reduce the number of records.
4. Shorten the sequence of events or operations.
5. Reduce the number of mocked/simulated dependencies.
6. Preserve the ordering or timing needed to reproduce.

This is the minimization/shrinking process. In property-based testing, the framework can shrink automatically; in integration tests, fixtures can be reduced manually.

Do not remove conditions that cause the bug to vanish. If the bug only occurs with two competing events, the minimal scenario must retain that concurrency.

## 33. Keeping Tests Single-Objective Without Over-Fragmenting

A good test usually has one primary objective, though it may need multiple assertions to prove related invariants.

Example duplicate payment:
- Order remains PAID.
- Only one payment record exists.
- Only one OrderPaid event is emitted.

These three assertions all serve the objective "duplicate event does not repeat business effects." It is not strictly necessary to split them into three tests if they require the same scenario and failure reporting remains clear.

Conversely, adding checks for email templates, admin permissions, and performance into the same test creates multiple independent objectives. Split those objectives.

## 34. Reviewing Mocks and Test Doubles

Mocks/fakes/stubs must accurately reflect the boundary the test aims to isolate.

Review:
- Which dependency is being replaced?
- Does the mock's behavior match the contract?
- Does the mock return overly convenient results?
- Is the component under test itself being mocked?
- Are interactions belonging to the contract being asserted?
- Is there an integration test verifying real semantics?

A mock that returns 200 for every request can let a test pass even with a malformed request body. Mocks should check important inputs or be paired with contract tests verifying the adapter.

Do not mock the repository in a test aimed at proving persistence committed. Do not mock the entire consumer when the objective is to verify ACK, transactions, or redelivery.

## 35. Reviewing Assertions with Three Questions

For each assertion, ask:

1. Which requirement/invariant does this assertion tie to?
2. Can the observation point prove that condition?
3. What realistic bug would make this assertion fail?

Example:

~~~ts
assert.ok(order.total > 0);
~~~

This assertion proves the total is positive, not that it is calculated correctly. If the objective is to test pricing, an independent expected total is required.

Better example:

~~~ts
assert.equal(
  order.totalMinor,
  26000,
  "Order total should equal item subtotal plus shipping minus discount"
);
~~~

The expected 26000 must come from a confirmed example or formula.

## 36. Step-by-Step Test Review Process

A review can follow this sequence:

1. Read the test name and identify the objective.
2. Locate the related requirement/risk.
3. Read preconditions and test data.
4. Verify the data actually triggers the target branch.
5. Read the action and verify there are no redundant steps.
6. Identify the oracle and the source of the expected result.
7. Check whether assertions can detect related bugs.
8. Check independence, determinism, and cleanup.
9. Assess complexity and readability.
10. Propose the smallest change that makes the test clearer and more reliable.

Reviews should cite concrete evidence: "the test creates the order in PENDING_PAYMENT, whereas the objective is cancelling a delivered order" is more helpful than "test setup is not good."

## 37. Classifying Review Findings

The following severity levels can be used:

| Level | Meaning | Example |
|---|---|---|
| Blocker | Test fails to verify its objective or has a severely wrong oracle | Expected value computed by the production function itself |
| High | Likely to miss an important bug or produce wrong results | Payment side effects not checked |
| Medium | Hard to diagnose, depends on data or execution order | Shared fixture, vague test name |
| Low | Readability/maintenance improvements | Failure message missing entity ID |

Severity must be based on risk and impact. Do not mark every formatting issue as a blocker.

## 38. Actionable Review Comment Template

A good review comment includes:
- Location or test ID.
- Observed issue.
- Why it affects the objective/oracle/data.
- Suggested change.

Example:

~~~text
Test PAY-DUP-002 sends two events with different eventIds, so it does not test redelivery
of the same event. Please resend the same eventId and same payload, then verify
that the payment record and OrderPaid event still remain at count one.
~~~

Comments should point out how to fix the issue or what question needs clarification. Avoid generic remarks like "weak test" or "needs more coverage" without naming the missed behavior.

## 39. Complete Example: Reviewing a Pricing Test

Requirement: order total equals subtotal plus shipping fee minus discount. All amounts use currency minor units; discount cannot make the total negative.

### Initial test version

~~~ts
test("calculates total", () => {
  const cart = makeCart();
  const total = calculateTotal(cart);
  assert.ok(total > 0);
});
~~~

Issues:
- The objective does not state the rule.
- Unknown what lines the cart data contains.
- Unknown shipping fee and discount.
- Oracle only checks positive total, so calculation errors still pass.
- No test for the non-negative total limit.

### Clearer test version

~~~ts
test("subtracts discount after adding item subtotal and shipping", () => {
  const cart = {
    lines: [
      { quantity: 2, unitPriceMinor: 12500 }
    ],
    shippingMinor: 3000,
    discountMinor: 2000
  };

  const actual = calculateTotalMinor(cart);
  const expected = 26000;

  assert.equal(
    actual,
    expected,
    "Two items (25000) plus shipping (3000) minus discount (2000) should total 26000"
  );
});
~~~

Add a separate test for discount greater than subtotal + shipping, with expected outcome per policy to reject or clamp to zero. Do not merge both rules into one test if they have different outcomes and objectives.

## 40. Complete Example: Reviewing an Access Control Test

Requirement: a user may only read invoices belonging to their own tenant.

A targeted test needs:
- Tenant A and Tenant B.
- User A authorized to read Tenant A's invoices.
- Invoice B belonging to Tenant B.
- Request using User A's credentials to read Invoice B.
- Oracle verifying the response is rejected and does not leak invoice data.

It is insufficient if the test creates one invoice and calls the endpoint unauthenticated. That case might test authentication, but it does not test tenant isolation.

Assertions should verify the status/error contract, absence of invoice data fields, and absence of export side effects. Fixtures must establish clear tenant/user/invoice relationships.

## 41. Complete Example: Reviewing an Asynchronous Test

Requirement: after receiving an OrderPaid event, the read model transitions to PAID within at most 5 seconds.

The test needs:
- Initial order in PENDING_PAYMENT.
- Event with explicit ID and aggregate ID.
- Consumer actually receiving the event.
- Controlled clock/deadline or polling with timeout.
- Oracle reading the read model from the appropriate observation point.
- Failure message including event ID, order ID, and final observed state.

If the test merely calls the handler synchronously directly, it does not prove broker delivery or eventual consistency. A separate integration test is needed if those semantics are part of the objective.

## 42. Signs a Test Should Be Simplified

- A single test has multiple unrelated objectives.
- Setup is significantly longer than the behavior under test.
- A helper hides critical preconditions.
- Assertions repeat the same invariant.
- Multiple mocks simulate the same dependency.
- Understanding the test inputs requires reading many files.
- One failure triggers dozens of secondary failures.
- The test only runs after another test.

Simplify by exposing the objective and necessary data. Do not optimize line count by hiding all logic inside hard-to-read builders or assertion helpers.

## 43. Signs a Test Needs Additional Evidence

- No link to a requirement or risk.
- Inputs only cover the happy path even though the objective is a boundary.
- No assertion on post-operation state.
- Oracle only checks truthy/non-empty values.
- Expected values are computed from production code.
- The test does not prove the target branch was reached.
- Important side effects go unobserved.
- Missing data for negative/unauthorized/duplicate cases.
- The test depends on the system clock or shared data.

When evidence is missing, pinpoint the exact primary gap and add the corresponding test or assertion. Do not add lots of random inputs without reason.

## 44. Test Objective Review Checklist

- [ ] Test name describes condition, action, and result.
- [ ] Objective links to a requirement, business rule, invariant, or risk.
- [ ] Test level fits what needs to be proven.
- [ ] Preconditions are explicitly stated.
- [ ] Test reaches the target branch or state.
- [ ] One test has one primary objective.
- [ ] Assertions tie directly to the objective.

## 45. Data Review Checklist

- [ ] Inputs are sufficient to trigger the target behavior.
- [ ] Data is valid across dimensions not under test.
- [ ] Values accurately represent the equivalence class or boundary.
- [ ] Parent/child, tenant, and ownership relationships are correct.
- [ ] Initial state/history is valid.
- [ ] Important fixture defaults are visible.
- [ ] Data is minimal yet still representative.
- [ ] Tests do not unintentionally share mutable data.
- [ ] Cleanup is safe and runs even when tests fail.
- [ ] Test runs independently and is repeatable.

## 46. Oracle Review Checklist

- [ ] Expected result has a clear basis.
- [ ] Oracle is independent of the production logic under test.
- [ ] Assertions check semantics, not just form.
- [ ] Observation point suffices to prove the result was committed.
- [ ] Key invariants and side effects are verified.
- [ ] Assertions are strong enough to detect related defects.
- [ ] No dependency on ordering or timing outside the contract.
- [ ] Numeric/time tolerances have a sound basis.
- [ ] Failure messages contain expected, actual, and context.
- [ ] Sensitive data is not printed in reports.

## 47. Simplicity and Stability Review Checklist

- [ ] Setup contains only necessary steps.
- [ ] Mocks only isolate out-of-scope dependencies.
- [ ] No duplicate or unrelated assertions.
- [ ] Test does not depend on execution order.
- [ ] Randomness, clock, and concurrency are controlled.
- [ ] Test can run standalone, repeatedly, and in parallel as appropriate.
- [ ] Failure pinpoints the root cause without causing secondary errors.
- [ ] Test name and ID aid traceability.
- [ ] Review comments state evidence and suggested fixes.

## 48. Practice Exercise

An ordering system has the following rules:
- Quantity must be from 1 to 20.
- Orders may only be cancelled before delivery.
- PaymentCaptured may only be applied once per payment operation.
- Users may only view orders belonging to their own tenant.
- The read model must reflect the new state within at most 3 seconds.

Review the following hypothetical tests:

1. Quantity test only sends value 5 and asserts a 200 response.
2. Cancellation test creates an order using a default factory without specifying status.
3. Payment test computes expected using the payment record creation function itself.
4. Tenant test creates only one tenant.
5. Read model test sleeps for 1 second then reads once.
6. Duplicate test sends two different event IDs.

For each test:
- Rewrite the specific objective.
- Identify missing preconditions and test data.
- Choose an independent oracle.
- State an assertion capable of detecting defects.

- Propose a way to simplify without losing coverage.
- Rank the issue severity by impact.

**Self-assessment criteria:** The reviewer can explain why the test exists, which data triggers the behavior, where the expected result comes from, which defects the assertions can detect, and whether the test can run independently.

Reviewing tests is not just checking whether code is readable. It is confirming that tests prove the right requirements using appropriate data and a well-grounded oracle. When these three elements are clear, the test suite produces trustworthy evidence, reduces false greens, cuts noisy failures, and helps the team focus on fixing truly broken behavior.
