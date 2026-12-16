# One Verification Objective with an Appropriate Number of Assertions

An order creation test might need to check the response code, order status, total amount, payment transaction, and emitted event. If it only checks HTTP 201, the test can PASS even when the order is saved with the wrong total or payment is created twice. Yet if every behavior of the entire system is crammed into one test, when that test FAILS it is hard to tell which condition failed, where the root cause lies, and what requirement the test is protecting.

Test design therefore balances two things: **one clear verification objective** and **enough assertions to prove that objective**. A test may contain multiple assertions if they jointly verify necessary aspects of one behavior or one invariant. Conversely, tests should be split when assertions represent different objectives, rules, states, risks, or failure causes to the point that combining them reduces understandability and diagnosability.

This principle is not a mechanical formula that every test may have only one assertion. It requires the designer to answer: what is the test proving, which assertions are necessary to prove it, which assertions are irrelevant details, and when one assertion fails, how are the results of the remaining assertions interpreted?

This lesson belongs to the **Test Structure** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds testing foundations from distinguishing error, defect, and failure to verification, validation, test levels, and test types; learners design test cases, prepare data and environments, choose between manual and automated testing, log defects, and assess risk-based coverage. This lesson helps turn a business objective into a well-scoped test with clear expected results, linked assertions, and an explainable verdict.

## Learning Objectives

After this lesson, you can:

1. Express a test's verification objective as one concrete behavior, rule, or invariant.
2. Distinguish test objective, test condition, expected result, assertion, and test case.
3. Explain why a test may need multiple related assertions while retaining one logical objective.
4. Choose minimal yet sufficient assertions to detect significant discrepancies.
5. Identify when to split tests due to differing objectives, states, permissions, risks, or evidence sources.
6. Design assertions for primary outcomes, post-states, and side effects within the same operation.
7. Avoid redundant, mutually dependent, or repetitive assertions checking the exact same information.
8. Use hard assertions, grouped/soft assertions, and assertion helpers properly.
9. Write test names, data, and failure messages so others understand what the test proves.
10. Evaluate test structure for isolation, reproducibility, maintainability, and diagnosability.

## 1. Concepts to Distinguish

### 1.1. Test Objective

A test objective describes what the test needs to verify. It typically maps to a requirement, risk, business rule, or specific behavior.

Example:

> When payment is approved, a valid order transitions to CONFIRMED and is linked to the right payment transaction.

This is one logical objective. Proving it may require checking multiple facts: order status, transaction reference, total amount, and the absence of duplicate transactions. These facts together serve one business conclusion.

Objectives should not be written too broadly like "verify ordering works properly" because that gives no scope. Nor should they be written as implementation details like "call method updateStatus exactly once" when requirements specify verifying external behavior.

### 1.2. Test Condition

A test condition is an aspect or situation that can be tested. One objective may have several conditions.

For example, the objective "when payment is approved, the order is confirmed" may include:

- Payment provider returns APPROVED.
- Order is in awaiting payment state.
- Total amount and currency are valid.
- Transaction is linked to the right order.
- No extra confirmation transaction or event is created outside rules.

Conditions help break an objective down into parts that can be designed, executed, and traced.

### 1.3. Expected Result

An expected result describes the state or behavior that must occur if the software works properly under defined conditions. Expected results may include:

- Response or displayed output.
- Persisted state.
- Relationships between records.
- Side effects such as events, emails, or transactions.
- What must not happen.
- Time or resource thresholds.

Expected results must have an oracle from requirements, contracts, rules, or independent reference data.

### 1.4. Assertion

An assertion is an expression or check verifying one property of the actual result. Examples:

- Response status equals 201.
- Order status equals CONFIRMED.
- Transaction reference matches the returned transaction.
- Total amount equals an independently calculated value.
- Number of orders created equals one.

One expected result may need several assertions to verify different aspects. Conversely, one assertion can check a composite invariant if the expression is clear and the failure message is good enough.

### 1.5. Test Case

A test case organizes the objective, preconditions, data, action, expected result, and evidence collection method. Assertions are one part of a test case, not the entire test case.

| Component | Question |
| --- | --- |
| Objective | What does the test need to prove? |
| Preconditions | What initial state is needed? |
| Input/data | What data and roles are used? |
| Action | What does the user or system perform? |
| Expected | What must happen? |
| Assertions | Which conditions will be checked? |
| Evidence | From which source is actual obtained? |
| Verdict | Do conditions pass or fail? |

## 2. The One Logical Objective Principle

An easy-to-understand test usually has one main objective. That helps readers know what the test exists to protect and helps the team select the right assertions.

### 2.1. One Objective Does Not Mean One Assertion

Example objective:

> A student can only view submissions belonging to classes they are permitted to access.

To prove this completely, a test may need:

1. Assigned student calls the API.
2. Response returns submission content per contract.
3. Submission ID and owner are correct.
4. No data from other submissions appears in the response.
5. No unauthorized side effects are created.

These assertions relate directly to one authorization objective. Only asserting status 200 fails to prove the returned data belongs to the right person. Adding an unrelated UI detail assertion makes the test harder to understand.

### 2.2. One Objective Can Have Multiple Conditions

A business objective often consists of a primary result and necessary post-conditions. For example, "cancel order successfully" may require:

- Order transitions to CANCELLED.
- Reserved items are restored per policy.
- Refund is requested or not requested depending on payment state.
- Cancellation event is recorded.
- Cannot cancel a second time in a way that creates duplicate side effects.

If post-conditions belong to the same transaction or same business operation, verifying them in one integration test can make sense. However, if each condition has a distinct state machine, risk, and setup, separate complementary tests should exist.

### 2.3. A Test Should Have One Main Reason to Fail

A useful test typically fails because one behavior or one related group of conditions is not met. If a test checks login, class enrollment, email sending, grading, and report export all at once, any error turns the whole test red. Investigators have to analyze a long chain before knowing which objective broke.

Keep each test within a scope explainable in one sentence. If you cannot describe the objective without a long list of independent features, consider splitting.

## 3. Choosing the Number of Assertions: Sufficient, Clear, and Justified

### 3.1. Minimal Yet Sufficient Assertions

"Minimal" does not mean smallest in absolute count. It means no assertion is redundant relative to the objective, while all critical conditions are checked.

For example, an order total calculation test:

- Assert subtotal.
- Assert discount.
- Assert shipping.
- Assert total.

If the objective is verifying the full calculation per rules, four assertions may be needed to pinpoint discrepancies. Only asserting total detects a wrong final result but makes it hard to know which component caused the bug. Also asserting button color and footer text adds irrelevant assertions.

### 3.2. Every Assertion Must Answer a Question

Before adding an assertion, ask:

- Which requirement or invariant does it verify?
- If omitted, what defect could slip through?
- Does it check information already proven by another assertion?
- Does it depend on implementation?
- If it FAILS, will readers know where to investigate?

If you cannot state an answer, the assertion may be unnecessary or the test objective is unclear.

### 3.3. Meaningfully Independent Assertions

Assertions in one test may use the same actual result but should verify distinct meaningful properties. For example:

- Status is CONFIRMED.
- Total is 245,000 VND.
- Order ID links to the right transaction.

These are three distinct properties of the same ordering behavior. If status is wrong, later assertions can still provide useful information if the framework supports collecting multiple failures.

### 3.4. Avoid Duplicate Assertions

Do not verify the same property multiple times across equivalent representations without reason. For example:

- Assert `response.status == CONFIRMED`.
- Assert response JSON string contains exact string `CONFIRMED`.
- Assert parsed `response.status == CONFIRMED`.

These three assertions may just verify the same piece of information. If the objective is verifying serialization, a string assertion might have distinct meaning; otherwise, it just makes the test longer and more brittle.

### 3.5. Assertions on Post-States and Side Effects

For write operations, a successful response does not prove data was persisted properly. Depending on the objective, verify:

- The record in the authoritative data source.
- Relationships between entities.
- Events or messages created.
- Notification or payment side effects.
- No duplicate records created.

Not every test has to check every side effect. Choose those belonging to the test's objective or risk; the rest can be verified in dedicated tests.

## 4. When to Split into Multiple Tests?

Split tests when checks no longer share the same logical objective or when combining them reduces diagnosability and reusability.

### 4.1. Different Behaviors or Rules

For example, the same class registration screen has:

- ACTIVE student enrolls when seats remain.
- SUSPENDED student is rejected.
- Instructor views assigned class list.
- Administrator closes class.

These are different behaviors and permissions. Do not lump them into one test just because they appear on the same screen.

### 4.2. Different States or Decision Branches

If one test verifies an APPROVED payment and another verifies DECLINED, those are two conditions with different expected results and post-states. Split them so each verdict points to the right branch.

They can share helpers or fixtures, but each test should have a name and data reflecting the branch under test.

### 4.3. Different Risks or Importance Levels

Cross-tenant access checks may be high risk; UI label checks are lower risk. Splitting helps:

- Run high-risk tests as a release gate.
- Assign different severities/priorities.
- Investigate and report independently.
- Prevent a UI bug from masking a security result.

### 4.4. Different Evidence Sources or Levels

API tests can verify backend contracts and data. UI tests can verify display behavior and navigation. If combined into one long E2E test, on failure it is hard to tell if the bug is in the API or UI. Split tests at appropriate layers, then keep a few key E2E journeys to test full-flow integration.

### 4.5. Different Setup or Cleanup

If two conditions require very different initial states, different accounts, or separate cleanup, splitting tests usually clarifies fixtures. Avoid a test mutating multiple states and then reusing those mutated states to test subsequent behavior unless that chaining is the objective.

### 4.6. Different Independent Execution Needs

A test should not rely on a previous test having run or created data. If sequential execution is required, determine whether it is an intentional scenario sequence or an accidental dependency.

If testing a multi-step workflow is the objective, keeping the sequence in one scenario can make sense. However, tests for each key state should still be able to initialize fixtures directly to run independently.

## 5. When to Keep Multiple Assertions in One Test?

### 5.1. Assertions Jointly Proving One Business Operation

For example, the objective "create order successfully" may include:

- Response contains order ID.
- Order is saved in CONFIRMED state.
- Total conforms to rules.
- Payment reference is linked.
- `OrderConfirmed` event is recorded exactly once.

These are post-conditions of the same operation. If the test is designed at the integration level to verify the transaction and side effects, this assertion group can make sense.

### 5.2. Assertions Forming a Composite Invariant

For example, after canceling an order:

- Returned item quantity is accurate.
- Refund amount does not exceed amount paid.
- Order is no longer in a shippable state.

These conditions can jointly verify the invariant "canceling an order does not corrupt data or financial obligations." Keeping them in the same test helps prove a consistent state after the operation.

### 5.3. Assertions Requiring the Same Execution Run

Some defects are only visible when checking multiple sources within the same run:

- Response returns an order ID.
- Database contains that exact order ID.
- Event carries the same correlation ID.

Running three independent tests with three different fixtures may fail to prove the three facts belong to the same operation. An integration test with multiple assertions linked by ID may be more suitable.

### 5.4. Using Labeled Assertion Groups

When the framework supports soft assertions or assertion grouping, related post-conditions can be grouped to report all failures in a single run.

Example groups:

- Response contract.
- Persisted order state.
- Payment linkage.
- Event side effect.

These groups must still serve one objective. If a group fails, the report needs to show which group and which field failed.

## 6. Hard Assertions, Soft Assertions, and Check Order

### 6.1. Hard Assertions

Hard assertions stop the test immediately when a condition fails. Suitable when:

- Subsequent conditions depend on the preceding one.
- Continuing is unsafe.
- Data or state is no longer trustworthy.
- Continuing would create unwanted side effects.

For example, if the response lacks an order ID, the test cannot query the order record by that ID. It should fail immediately with a clear message.

### 6.2. Soft Assertions

Soft assertions record failures while letting subsequent assertions run, then summarize the results. Suitable when:

- Assertions are observationally independent.
- Continuing is safe.
- The tester wants to see multiple discrepancies on the same response or entity.

For example, checking multiple fields of a profile can simultaneously report a wrong display name and wrong locale.

### 6.3. Do Not Continue When Prerequisites Are Broken

Do not use soft assertions to continue operations when state is invalid. Examples:

- Login failed yet test still submits the form.
- Failed to obtain an order ID yet test still calls the refund API.
- User lacks permission yet test still executes write actions.

Subsequent steps can generate noise or side effects. Use hard assertions for prerequisites, then soft assertions for independent properties once state is valid.

### 6.4. Assertion Groups Do Not Change the Objective

Soft assertions are not an excuse to combine multiple independent tests. If a test checks login, permission changes, file upload, and email sending, putting them in an assertion group does not turn them into one logical objective.

## 7. Structuring Tests with Arrange – Act – Assert

A common structure is:

1. **Arrange:** prepare state, data, dependencies, and environment.
2. **Act:** perform one action or sequence of actions belonging to the objective.
3. **Assert:** check actual against expected.

### 7.1. Arrange Must Serve the Objective

Setup should not do excessive work outside the objective. For example, a test confirming an order after payment only needs:

- An ACTIVE user.
- A valid cart.
- A payment stub returning APPROVED.
- A repository or database fixture.

No need to also create courses, email templates, dashboards, and reports if unrelated.

### 7.2. Act Should Be Clear

A test usually has one main action. Multiple steps may be needed to perform that action, such as logging in then sending a request, but avoid interleaving multiple independent operations outside the objective.

### 7.3. Assert Must Verify Post-Conditions

After the action, verify necessary post-conditions. Do not only assert the return value if the objective covers persisted state or side effects.

### 7.4. Structural Example

~~~python
def test_approved_payment_confirms_order():
    # Arrange
    payment = PaymentStub.approved(
        transaction_id="TX-TEST-01",
        amount=245000,
        currency="VND",
    )
    repository = InMemoryOrderRepository()
    service = OrderService(payment, repository)
    order = valid_order(total=245000)

    # Act
    result = service.place_order(order)

    # Assert: conditions jointly prove order confirmation
    assert result.status == "CONFIRMED"
    assert result.order_id is not None
    saved = repository.get(result.order_id)
    assert saved.status == "CONFIRMED"
    assert saved.total == 245000
    assert saved.payment_reference == "TX-TEST-01"
~~~

This example has multiple assertions yet one objective: a valid order is confirmed with the right payment reference and total. If the objective is testing event publishing, there can be a separate test, or an added assertion when the event is a mandatory post-condition of the same operation.

## 8. Test Names and Readability

Test names should express the condition and main expected result. A useful pattern:

~~~text
test_<behavior>_when_<condition>_then_<expected>
~~~

Examples:

- `test_order_is_confirmed_when_payment_is_approved`
- `test_duplicate_registration_is_rejected_for_same_student_and_class`
- `test_submission_is_not_created_when_assignment_is_closed`

Avoid generic names like `test_order_works` or `test_all`. Good names help readers understand the objective before looking at the code.

### 8.1. One Test Should Not Have Multiple Business Headlines

If a test name has to list "login, create order, pay, send email, and export report," that is a signal the test may be too broad.

### 8.2. Name Data by Purpose

Fixtures should describe the situation:

- `active_student_with_open_class`
- `order_with_approved_payment`
- `expired_session`
- `class_with_one_seat_left`

Clear data names avoid having to infer meaning from random IDs.

## 9. Example: One Objective with Multiple Appropriate Assertions

### 9.1. Objective

> When an ACTIVE student submits work on time, the system creates one submission for the right student and assignment, saves the content, transitions state to SUBMITTED, and returns a queryable ID.

### 9.2. Preconditions

- Student A is ACTIVE and belongs to class L1.
- Assignment AS-10 is OPEN.
- Deadline has not passed.
- PDF file F-01 is valid.
- No existing submission for A and AS-10.

### 9.3. Action

Student sends file F-01 to the submission endpoint.

### 9.4. Assertions

| Assertion | Expected | Why part of the same objective |
| --- | --- | --- |
| Response status | Per contract, e.g. 201 | Confirms request accepted |
| Submission ID | Non-empty and valid format | Identifies created entity |
| Owner | `student_id` is A | Ensures link to right student |
| Assignment | `assignment_id` is AS-10 | Ensures link to right assignment |
| State | SUBMITTED | Confirms state transition |
| File metadata | Name/size/checksum per fixture | Confirms content recorded |
| Uniqueness | Exactly one submission for A and AS-10 | Prevents duplicate records |

These assertions jointly prove a successful submission behavior. If the test also checks instructor grading, email sending, report export, and dashboard viewing permissions, those are different objectives that should be split or tested in another suite.

### 9.5. Evidence

- Response and request ID.
- Submission record.
- File metadata/checksum.
- Correlation ID or event if needed.
- Build and environment.

Assertions on file metadata do not necessarily need to re-download the entire file if a checksum from the authoritative storage source suffices for the objective. Select evidence by risk and contract.

## 10. Example: When to Split Tests

For the same submission flow, the following tests should be separated:

| Test | Objective | Reason to split |
| --- | --- | --- |
| SUB-01 | Valid on-time submission | Happy path |
| SUB-02 | Reject when assignment is CLOSED | Different business rule branch |
| SUB-03 | Reject user outside class | Different authorization |
| SUB-04 | Retry creates no duplicate submission | Idempotency and failure recovery |
| SUB-05 | Oversized file is rejected | Validation and resource boundary |
| SUB-06 | Assigned instructor views submission | Different read permission and actor |

Tests can share helpers, fixture builders, and test data factories. Splitting objectives does not mean duplicating setup or writing redundant code.

## 11. Assertions for Response, Persisted State, and Side Effects

### 11.1. Response

Check response per contract:

- Status.
- Schema.
- Required fields.
- Business values.
- Error code and message if within objective.

### 11.2. Persisted State

For write operations, verify data in the authoritative source:

- Record created/updated properly.
- Relationships and owner correct.
- Final state accurate.
- No extra or duplicate data.

### 11.3. Side Effects

Side effects may include:

- Events or messages.
- Notifications.
- Payments/refunds.
- Audit records.
- Background jobs.

Only assert side effects belonging to the objective or risk. If an event is processed asynchronously, use a defined wait condition and timeout; do not use a fixed sleep and assume completion.

### 11.4. Do Not Let One Assertion Substitute for All Evidence

HTTP 201 does not prove the database is right. A database record does not prove the user sees the right view. A published event does not prove the consumer processed it successfully. Choose actual sources according to what needs proving.

## 12. Oversized Tests, Undersized Tests, and Test Levels

### 12.1. Oversized Tests

Signs:

- Multiple independent actors and objectives.
- Too many steps across multiple modules.
- One failure halts the whole scenario with an unclear cause.
- Complex fixtures and difficult cleanup.
- Long execution time, dependent on many services.
- Frequently fails due to factors outside the objective.

Solution: split tests by behavior or risk, keeping a few representative end-to-end journeys for critical flows.

### 12.2. Undersized Tests

Signs:

- Every field of the same object becomes a separate test despite identical setup.
- Tests lack clear business names.
- Too many duplicated fixtures.
- Failure points to one detail without showing overall behavior.
- Test suite grows in count without increasing risk coverage.

Solution: group related assertions into one test with a clear objective, or use helpers to reduce setup duplication.

### 12.3. How Test Level Affects Assertion Grouping

| Level | Typically suitable organization |
| --- | --- |
| Unit | One behavior of a function/class, multiple assertions for its output and invariants |
| Component | One component contract, may check response and internal state within boundary |
| Integration | One interaction between components, may verify both sides and related side effects |
| System/E2E | One purposeful user journey, avoid combining unrelated journeys |
| Acceptance | One acceptance criterion or user task, with suitable evidence |

These are guidelines, not rigid limits. Choose scope based on objective, risk, feedback speed, and diagnosability.

## 13. Assertions in Data and Invariant Testing

### 13.1. One Objective May Require Checking Multiple Relationships

For example, the objective "canceling an order does not cause financial discrepancy" may require:

- Order status is CANCELLED.
- Refund amount complies with policy.
- Total refund does not exceed payment amount.
- Inventory is restored by the reserved quantity.
- Two refunds are not issued for the same request.

These are multiple assertions yet serve one broad business invariant. If the refund workflow has its own state machine and risks, dedicated tests for refunds should also exist.

### 13.2. Property-Based Assertions

For many inputs, check a property rather than listing a separate assertion per example:

~~~python
for quantity in generated_positive_quantities:
    order = create_order(quantity=quantity)
    assert order.total >= 0
    assert order.item_count == quantity
~~~

Properties must have business justification. Save the seed and input on failure to reproduce. A property test can cover many values yet still have one logical objective, e.g., non-negative total for all valid quantities.

### 13.3. Metamorphic Assertions

If the absolute result is not known beforehand, check relationships across executions:

- Same request and same idempotency key do not create a second result.
- Changing item order does not change total if order is meaningless.
- Unauthorized user does not alter resource state.

Relationships must be defined from independent rules, not arbitrary assumptions.

## 14. Failure Diagnostics and Reporting

### 14.1. When an Assertion FAILS

Failure messages should state:

- Objective/test ID.
- Failed assertion or condition.
- Expected and actual.
- Field/path or entity ID.
- Fixture and initial state.
- Build/environment.
- Evidence reference or correlation ID.

Example:

~~~text
Test: SUB-01 - Valid on-time submission
Failed condition: persisted submission state
Expected: SUBMITTED
Actual: PENDING
Submission ID: SUB-TEST-104
Request ID: REQ-TEST-77
Environment: integration-qa-01
~~~

### 14.2. Multiple Failing Assertions May Share One Root Cause

If response status is wrong, submission ID is missing, and the record does not exist, three failures may be consequences of the same submission creation bug. Reports should group symptoms by objective and evidence, rather than filing three independent defects without proof of three distinct causes.

Conversely, if status is right but owner is wrong, that may be a separate defect in data linkage or authorization.

### 14.3. Do Not Conclude Root Cause from Assertions Alone

Assertions show that expected and actual differ. They do not automatically prove root cause. Testers need to collect traces, logs, records, and environment conditions to investigate. Preserve the original failure; do not alter expected results just to turn the test green.

## 15. Common Anti-Patterns

| Anti-pattern | Problem | Remedy |
| --- | --- | --- |
| One assertion for every test | Can miss critical post-conditions | Add assertions necessary for objective |
| Too many objectives in one test | Hard to diagnose failures, long test dependencies | Split by behavior/risk |
| Assert every field of an object | Test breaks on non-contract changes | Assert meaningful fields and appropriate schema |
| Only assert status code | Misses wrong data and side effects | Check response, state, and relevant invariants |
| Duplicate assertions on same info | Increases noise and maintenance | Remove redundant assertions |
| Soft assert after prerequisite fails | Continues with untrustworthy state | Use hard assertions for prerequisites |
| Test depends on execution order | Flaky and hard to run standalone | Independent fixtures or clear scenario sequence |
| Tests share mutable data | Results interfere with each other | Separate namespaces and cleanup |
| Generic test names | Unclear objective | Name by behavior and condition |
| Assertions depend on private implementation | Refactoring causes false failures | Prefer contracts or appropriate boundaries |
| Ignore critical side effects | False PASS | Verify event/payment/notification when in objective |

## 16. Practice Exercise: Choosing the Right Number of Assertions

An API confirms class registration. Rules:

- Only ACTIVE students may register.
- Class must be OPEN and have seats available.
- Each student has at most one CONFIRMED registration per class.
- On successful registration, API returns registration ID.
- Database stores the right student ID, class ID, and CONFIRMED status.
- `RegistrationConfirmed` event is emitted once.

### Questions

1. Write a test objective for the successful registration flow.
2. Propose necessary assertions to prove the objective.
3. Which assertions might be considered redundant given others?
4. Should the test rejecting a SUSPENDED student be in the same test or a separate test?
5. How should the test verifying the event is emitted once be organized?
6. If the API returns 201 but the database has no registration, what is the verdict?

### Guided Solution

**1. Objective:** when an ACTIVE student registers for an OPEN class with seats available, the system creates one CONFIRMED registration for the right student/class and emits one confirmation event per contract.

**2. Necessary assertions:**

- Response status per contract.
- Registration ID is non-empty.
- Record exists in the authoritative data source.
- Student ID and class ID are correct.
- Status is CONFIRMED.
- No duplicate CONFIRMED registration for the same student/class.
- Exactly one `RegistrationConfirmed` event linked to the registration.

These assertions jointly prove one successful registration operation and its post-conditions.

**3. Potentially redundant assertions:** checking status CONFIRMED multiple times across the response, log, and parsed object if those checks merely repeat the same source and prove nothing extra. However, checking response status and persisted status checks two different sources, so both may be needed.

**4. SUSPENDED test:** separate it because it is a rejection branch with a different expected result and an eligibility verification objective. It can share the fixture builder.

**5. Event:** if emitting the event exactly once is a mandatory post-condition of registration, it can be asserted in the integration test under the same objective; additionally, a dedicated test can cover event delivery/retry if that is a separate risk.

**6. Verdict:** FAIL. A 201 response alone does not prove the operation completed; mandatory persisted state was not achieved. Collect request ID, trace, and database evidence to investigate.

## 17. Test Structure and Assertion Checklist

### Objective and Scope

- [ ] Can the objective be expressed as one behavior, rule, or invariant?
- [ ] Are test basis and risks identified?
- [ ] Do preconditions and data serve only the objective?
- [ ] Are independent behaviors kept separate instead of grouped merely for sharing a screen/API?

### Assertions

- [ ] Does every assertion answer a meaningful question?
- [ ] Is the total assertion set sufficient to check primary results and key post-conditions?
- [ ] Are there no redundant or unnecessarily implementation-dependent assertions?
- [ ] Do expected results have an independent oracle?
- [ ] Do assertions check the right actual source?
- [ ] Are hard/soft assertions chosen based on dependencies and safe continuation?

### Structure and Diagnostics

- [ ] Are Arrange, Act, and Assert easy to recognize?
- [ ] Does the test name describe behavior and condition?
- [ ] Are fixtures and cleanup independent?
- [ ] Do failure messages include expected, actual, path, and run context?
- [ ] Are failures likely sharing one root cause grouped and investigated together?
- [ ] Can the test run independently when the objective is not a sequence?

### Coverage and Maintenance

- [ ] Are requirements/risks traced to tests?
- [ ] Are critical side effects checked at least at one appropriate level?
- [ ] Are there dedicated tests for other branches and risks?
- [ ] Is the test suite neither bloated nor needlessly fragmented?
- [ ] Are evidence limitations and untested scopes clearly documented?

**Key takeaway:** a test should have one clear logical objective, yet that objective may require multiple assertions to verify response, persisted state, data relationships, and side effects. Select assertions by requirement and risk; split tests when behaviors, branches, permissions, evidence sources, or failure causes differ. Use hard assertions for prerequisites, soft assertions for independent conditions safe to continue on, and always keep tests small enough that readers understand what they prove.