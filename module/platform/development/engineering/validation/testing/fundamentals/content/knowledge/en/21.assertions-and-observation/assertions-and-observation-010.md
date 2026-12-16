# Avoiding Inconclusive or Always-Passing Tests

A test can run to completion without throwing errors while proving nothing about software behavior. For example, a test calls a function and ends without checking the outcome; checks only that a variable exists; catches all exceptions and ignores them; or checks only that a mock was invoked without verifying business state. Such tests paint reports green yet stay green even when features break.

A valuable test requires **conditions to verify, a way to observe outcomes, and a verdict capable of distinguishing right from wrong**. Assertions express conditions that must hold; test oracles supply the basis for expected results; observations gather actual outcomes. Missing any link leaves a test inconclusive or wrong.

This lesson belongs to the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds testing foundations from distinguishing error, defect, and failure through verification, validation, test levels, and test types. Learners practice test case design, data and environment setup, choosing manual vs. automated testing, defect logging, and risk-based coverage evaluation. This lesson focuses on designing assertions and observations so tests do not become ceremonial checks that always pass or fail to detect wrong behavior.

After this lesson, learners will be able to:

- Explain the roles of assertion, oracle, and observation in a conclusive test.
- Identify tests with no assertions, weak assertions, tautologies, and swallowed errors.
- Design assertions checking outcomes, states, invariants, and side effects per requirements.
- Distinguish checking business outcomes from checking implementation details.
- Verify success cases, failure cases, boundary data, and prohibited behaviors.
- Observe synchronous behavior, asynchronous behavior, and side effects accurately.
- Use negative controls, mutation testing, and test reviews to assess fault-detection capability.
- Record Pass, Fail, Error, Skipped, or Inconclusive results accurately according to evidence.

## 1. What Does a Conclusive Test Need?

A conclusive test does more than run actions. It proves a specific claim by comparing observed outcomes against expected outcomes.

A basic structure typically includes:

1. **Arrange:** set up required data, state, and dependencies.
2. **Act:** perform the action or invoke the feature under test.
3. **Observe:** gather results from authoritative sources.
4. **Assert:** compare results against expected conditions.
5. **Report:** record the verdict and evidence when the test finishes.

For example, when testing course enrollment:

- Arrange: create an eligible student and a course with open seats.
- Act: submit an enrollment request.
- Observe: read the response and saved enrollment state.
- Assert: response indicates success, enrollment is `CONFIRMED`, and seat count is reserved exactly once.
- Report: test Passes when all mandatory conditions hold.

If the test only sends the request without checking the response or saved state, it has not proven enrollment succeeded. If it checks only the success response without verifying saved data, it can miss persistence bugs.

### 1.1. Assertion

An **assertion** is a claim evaluable as true or false at a point in a test. Examples:

- Order total equals the sum of line items, taxes, and fees per rules.
- Unauthorized users receive a rejection response.
- Confirmed enrollments do not exceed capacity.
- When payment is declined, the order does not enter paid state.
- Resending a logical request creates no duplicate transactions.

Assertions must tie to requirements or risks. A syntactically valid expression holds no testing value if it does not verify behavior needing protection.

### 1.2. Test Oracle

A **test oracle** is the basis used to decide which outcome counts as right. Oracles may come from:

- Approved acceptance criteria or business rules.
- Independent formulas or technical specifications.
- A reference model.
- An invariant that must always hold.
- A relation across multiple executions.
- Benchmark outputs confirmed by a domain expert.

Never use the output of the function under test as its own expected result. If both implementation and oracle share the same buggy logic, the test can pass while the product is wrong.

### 1.3. Observation

**Observation** is how actual outcomes are collected. Sources may include:

- Return values.
- HTTP status, response body, and headers.
- Object state after the action.
- Database records.
- Events or messages.
- Logs, traces, and audit records.
- UI content or accessibility state.
- Effects on external resources.

Match observation sources to the claim. To prove data committed, observing only a UI toast is insufficient. To prove an API returned the right error, querying only the database is insufficient.

### 1.4. Test Verdict

A test should conclude with a meaningful status:

- **Pass:** all required assertions evaluated and succeeded.
- **Fail:** one or more assertions revealed behavior differing from expectations.
- **Error:** the test failed to complete properly due to harness, environment, or unhandled errors outside business outcomes.
- **Skipped:** the test was intentionally bypassed due to known conditions or configuration.
- **Inconclusive:** evidence is insufficient to conclude, e.g., unavailable dependencies or unobservable state.

Never convert Error, Skipped, or Inconclusive into Pass just to make reports green. An unexecuted test is not evidence of working behavior.

## 2. Identifying Inconclusive Tests

A test can run and be marked Pass by a framework without verifying anything meaningful. Watch for the following signs during code reviews.

### 2.1. No Assertions

~~~python
def test_create_order():
    order_service.create_order(valid_request())
~~~

This test proves only that the call did not end with an unhandled exception. It does not prove:

- An order was created.
- Order status is right.
- Total amount is right.
- Data was persisted.
- Confirmation events were emitted.

If the goal is verifying a function throws no exception, state that explicitly as the claim and justify why no-exception suffices. For most business tests, add assertions on outcomes.

### 2.2. Overly Weak Assertions

~~~python
result = calculate_total(items)
assert result is not None
~~~

The assertion only confirms `result` is not `None`. If the function returns `0`, a negative number, or a wrong total, the test still passes.

If the requirement says total equals `150,000`, assert against `150,000` per rounding rules and currency units. If values vary with data, compute expected values from an independent oracle.

### 2.3. Always-True Assertions

~~~python
assert True
assert 1 == 1
assert result == result
~~~

These expressions are inherently true or compare a value to itself. They do not depend on product behavior and cannot catch defects.

A subtler form is:

~~~python
expected = service.calculate_total(items)
actual = service.calculate_total(items)
assert actual == expected
~~~

Two calls to the same implementation can return the exact same wrong result. Oracles must be independent or grounded in verified rules.

### 2.4. Checking Only Type or Existence

~~~python
assert isinstance(response, dict)
assert response
assert len(response) > 0
~~~

These assertions can work as secondary checks, yet are rarely enough. A dictionary response can carry the wrong status code, miss required fields, or contain bad data.

Verify core contract properties:

- Result code or status.
- Required fields.
- Types and value ranges.
- Cross-field relationships.
- Required or prohibited data and side effects.

### 2.5. Catching and Ignoring Exceptions

~~~python
try:
    service.confirm_order(order_id)
except Exception:
    pass
~~~

This test passes even if the feature always throws an error. Swallowing exceptions without checking error type and consequences destroys vital signals.

If an operation is required to fail, verify the exact specified exception or error response, then verify state was not improperly altered. If an operation is required to succeed, exceptions must fail the test.

## 3. Assertions Always Passing Due to Broken Test Conditions

Not every meaningless assertion is as obvious as `assert True`. Some stem from how conditions, test data, or configurations are written.

### 3.1. Assertions Living Inside Unexecuted Branches

~~~python
if response.status_code == 500:
    assert response.json()["error"] == "INTERNAL_ERROR"
~~~

If `response` is `200`, the assertion block never runs and the test still passes. When the goal is verifying a 500 error response, assert status code first:

~~~python
assert response.status_code == 500
assert response.json()["error"] == "INTERNAL_ERROR"
~~~

### 3.2. Assertions Unconnected to Actual Data

~~~python
assert expected_total >= 0
~~~

This checks only the `expected` variable, not product output. Compare actual against expected:

~~~python
assert response["total"] == expected_total
~~~

Ensure `expected_total` is computed independently and grounded.

### 3.3. Bad Comparisons from Type Coercion or Rounding

For example, converting everything to strings before comparing can hide type or formatting bugs. Comparing floats with overly wide tolerances can accept wrong outputs.

For currency:

- Identify smallest units and numeric types used.
- Apply exact rounding rules.
- Compare at specified precision.
- Never apply large tolerances just to make tests pass.

For scientific or measurement floats, use tolerances grounded in value domains and allowed errors.

### 3.4. Test Data Failing to Trigger the Target Branch

A test may be named "reject enrollment when course is full" while its data creates a course with open seats. If assertions only verify a response exists, the test passes without ever testing full-course logic.

To avoid this mistake:

- Assert initial fixture state.
- Confirm test data genuinely satisfies preconditions.
- Execute the action.
- Assert outcomes and final state.
- Where needed, confirm the branch ran via observable behavior rather than coupling to internal details.

### 3.5. Skipped Tests Reported as Passing

Tests may not run due to tags, filters, environment conditions, or annotations. Reports must separate executed tests from skipped tests.

If a release-critical test is skipped, assess the gap and reason. Never add skipped tests into passing counts.

## 4. Designing Assertions from Requirements

Good assertions start from a specific claim, not from whatever is easiest in the framework.

### 4.1. Translating Requirements into Observable Conditions

Suppose the requirement states: "Ineligible users cannot enroll in a course that is at capacity."

Break into conditions:

1. Request is rejected per contract.
2. No `CONFIRMED` enrollment is created.
3. Remaining seats do not decrease.
4. No enrollment-success event is emitted.
5. Rejection reason is returned or recorded per policy.

Each condition maps to an assertion and observation source.

### 4.2. Verifying Business Outcomes

Prioritize outcomes callers or users care about:

- Order status.
- Final amount.
- Access permissions.
- Resource counts.
- Enrollment status.
- Request processing results.

Do not verify only that a private method ran or an internal variable was assigned.

### 4.3. Verifying Invariants

An invariant is a rule that must always hold within a defined scope. Examples:

- Balance is non-negative unless overdraft is permitted.
- Confirmed enrollments do not exceed capacity.
- Refunded amount does not exceed collected amount.
- Each student-course pair has at most one active enrollment.
- Retrying one logical request creates no duplicate side effects.

Tests can verify invariants after individual operations or at workflow completion.

### 4.4. Checking Both What Must Happen and What Must Not Happen

A test often needs two assertion groups:

- **Positive assertions:** verify what must occur.
- **Negative assertions:** verify what must not occur.

For example, when payment is declined:

- Order moves to `PAYMENT_FAILED` or specified state.
- `OrderConfirmed` is not emitted.
- No shipping reservation is created.
- Payment amount is not recorded as a successful transaction.

Asserting only `PAYMENT_FAILED` can be insufficient if an erroneous side effect still slips through.

### 4.5. Avoid Checking Too Many Unrelated Things

A test should have one clear primary objective. Multiple assertions are fine when they jointly verify a single rule or state transition. If a test checks too many independent behaviors, failures become hard to localize and tests turn brittle.

Split tests when:

- Assertions belong to independent requirements.
- Preconditions differ.
- One behavior can be verified cheaply on its own.
- Failure in one area should not obscure results in another.

Keep assertions together when they jointly protect an invariant or an atomic transaction.

## 5. Choosing the Right Observation Sources

Assertions are trustworthy only when observing the right target at the right time.

### 5.1. Return Values

Fits when claims relate directly to function or API output—for example, a tax function returning the amount per a defined formula.

Limitation: return values can be right while storage or event-emission side effects are wrong.

### 5.2. Persisted State

Fits when claims involve persistence, workflows, or post-action data. Read from authoritative sources and ensure observation queries do not read from the same cache or mock under test when the target is a real database.

Limitation: properly saved data does not prove notifications, events, or external integrations succeeded.

### 5.3. Events, Messages, and Side Effects

When verifying events:

- Verify the event matches the schema.
- Verify aggregate ID and correlation ID match.
- Verify events emit only on success conditions.
- Verify no duplicate events emit outside contract.
- If proving broker receipt or consumer processing, observe at the broker or consumer.

A publisher spy proves only a call to the spy; it does not prove a real broker received the message.

### 5.4. User Interface

UI observations can verify:

- Displayed text.
- Button or field state.
- Validation messages.
- Post-action navigation.
- Accessibility and focus state.

UI observations do not replace server-side data verification when claims involve persistence or security.

### 5.5. Logs and Traces

Logs help with diagnostics and certain audit requirements. Avoid asserting raw full log strings when wording changes do not alter behavior. Prefer meaningful structured fields like event type, entity ID, severity, or correlation ID.

Never record or display secrets, tokens, personal data, or sensitive payment info in test evidence.

## 6. Verifying Exceptions and Errors per Contract

Negative tests must check the exact error type, error location, and post-error state.

### 6.1. Checking That an Exception Occurred Is Not Enough

~~~python
with pytest.raises(Exception):
    service.register(student_id, course_id)
~~~

This test can pass on any exception, including unexpected database errors or programming bugs. When contracts define specific business errors, verify the exact type and details.

~~~python
with pytest.raises(RegistrationClosedError):
    service.register(student_id, course_id)
~~~

If the API returns an error response instead of throwing an exception, verify status, error code, and error structure per contract.

### 6.2. Verifying State After Errors

For example, when enrollment is rejected because the course is closed:

- No confirmed enrollment created.
- Capacity not reduced.
- No payment record created.
- No enrollment-success event emitted.

Errors must be handled safely without leaving partial data behind.

### 6.3. Distinguishing Business Errors from System Errors

Business errors include full capacity, unmet prerequisites, or missing permissions. System errors include database unavailability, timeouts, or serialization failures. Tests must identify error types per requirements rather than catching generic exceptions and treating all failures as expected.

## 7. Assertions in Asynchronous Processing

A common cause of inconclusive tests is observing too early or failing to wait on the right condition.

For example, a service emits an event and a worker updates status later. A test calls the API and reads final state immediately. Without waiting for the worker, the test can false-fail. Conversely, merely sleeping long and asserting a response exists may fail to prove the worker ever ran.

### 7.1. Wait on Conditions, Not Fixed Durations

Prefer polling or bounded wait helpers:

~~~python
eventually(
    lambda: repository.get(order_id).status == "CONFIRMED",
    timeout_seconds=5
)
~~~

This is illustrative pseudocode. Wait helpers must:

- Check real conditions.
- Have finite timeouts.
- Report the final observed value on expiration.
- Not swallow unexpected exceptions.
- Use sensible intervals to avoid unnecessary load.

Fixed sleeps risk being too short (flaky) or too long (slow suites).

### 7.2. Distinguishing Eventual Consistency from Failures

When a system guarantees eventual consistency, tests must define convergence conditions and acceptable timeframes. Do not demand instant updates if the contract makes no such promise.

Still, wait-helper timeouts must fail the test or mark it Inconclusive as supported by the framework. Never let timeouts pass silently.

### 7.3. Waiting for the Right Event

When testing message processing:

- Subscribe or prepare observers before emitting events.
- Use correlation IDs or message keys to isolate the test's messages.
- Wait for the target message or target state.
- Assert payload and side effects.
- Clean up subscriptions and data.

Do not accept any random message on a shared queue as evidence.

### 7.4. Avoiding Races Inside the Test Itself

Tests can introduce races by:

- Sharing mutable objects across threads.
- Reading state before workers commit.
- Failing to await async tasks.
- Using unsynchronized flag variables.
- Sharing queues or data across concurrent tests.

Design observers with explicit synchronization and isolated data.

## 8. Testing Behaviors That Must Not Happen

Negative assertions are often harder than positive ones because "seeing nothing" during an observation window does not prove something will not happen later.

### 8.1. Define Scope and Observation Window

For instance, "do not send email when payment is declined" requires clarifying:

- Which emails must not be sent?
- Over what timeframe?
- Could any event trigger a delayed email?
- Are there retries or async workers?
- Which observation source is trustworthy?

A test can verify no email event was created in the flow and no email delivery was recorded within the contracted window.

### 8.2. Checking Side-Effect Counts

When an operation must happen only once, observe counts at meaningful boundaries. For example, a charge command must not be sent twice with the same idempotency key.

Verifying a mock was called once helps test service logic. If claims involve real transactions, add integration tests or sandbox reconciliation.

### 8.3. Checking Unchanged State

For rejected operations, snapshot initial state and compare relevant fields afterward. Not every timestamp or audit record must stay unchanged; policy may require logging denied attempts. Distinguish business data that must stay intact from allowed audit trails.

## 9. Evaluating Assertion Strength

A strong assertion distinguishes right behavior from major deviations. Evaluate it by asking: if the implementation contained a concrete defect, would this assertion fail?

### 9.1. Comparing Weak and Targeted Assertions

| Objective | Weak Assertion | Targeted Assertion |
| --- | --- | --- |
| API rejects invalid request | Response exists | Right status and error code; no data created |
| Calculate order total | Result not null | Total matches independent oracle per tax and rounding rules |
| Course enrollment | Response returned | Status confirmed, one seat reserved, no duplicate enrollment |
| Payment failed | No exception | Right failed status; no charge transaction or fulfillment event |
| Authorization | Response is JSON | Request rejected and no out-of-scope data leaked |
| Event processing | Publisher called | Valid payload recorded per contract and consumer produces expected side effects |

### 9.2. Assertions Must Be Sensitive to Defects

Consider potential faults:

- Off-by-one boundary operators.
- Inverted true/false conditions.
- Skipped validation.
- Wrong ID used.
- Duplicated side effects.
- Missing rollbacks.
- Accepting unauthorized users.
- Processing stale states.

If tests still pass when an important fault occurs, assertions or data are not strong enough.

### 9.3. Avoid Checking Implementation Details

More assertions are not automatically better. Asserting private helper call order, internal variables, or non-contract call counts breaks tests during refactoring.

Check public contracts and meaningful outcomes. Assert internal interactions only when they express an actual requirement—such as never calling a payment gateway when validation fails.

## 10. Negative Controls and Mutation Testing

One way to verify tests genuinely catch defects is injecting controlled faulty changes and checking whether tests detect them.

### 10.1. Negative Controls

A negative control is designed to prove a measurement or assertion can detect failure conditions.

For example, when testing capacity-full rejection, verify the fixture truly has capacity equal to current enrollments before sending a new request. Pair a control case with available seats (confirming the valid path) with a full-capacity case (confirming the rejection path).

If both pass when initial states are identical, the test is not verifying the intended condition.

### 10.2. Mutation Testing

Mutation testing introduces small deliberate code changes—mutations—to verify whether the suite catches them. Examples:

- Changing `>` to `>=`.
- Removing a validation condition.
- Changing `PAYMENT_FAILED` to `PAID`.
- Removing a rollback step.
- Replacing actual amount with `0`.

If tests still pass after a mutation, tests may lack assertions, test data may miss the branch, or the oracle may be weak.

### 10.3. Mutation Score and Limits

Mutation score typically reflects detected mutations over evaluable mutations per tool rules. A high mutation score does not prove zero defects remain; it signals how well the suite catches one class of synthetic faults.

Some mutations may be behaviorally equivalent within test scope or unreachable. Classify survived, killed, equivalent, and timeout mutants per tool rules.

### 10.4. Using Mutations to Improve Assertions

When a mutant survives:

1. Identify what behavior the mutation altered.
2. Identify which test should have failed.
3. Check whether test data traversed the mutated branch.
4. Check whether the oracle is independent and right.
5. Add assertions or test cases tied to requirements.
6. Rerun tests to confirm the mutant is killed.

Never add assertions solely to kill mutants if they check details outside the contract.

## 11. Test Isolation, Setup, and Cleanup

Tests can produce false passes when leftover data from earlier tests eases conditions or hides defects.

### 11.1. Fixtures Must Be Verified

Before Act, verify fixtures hold expected state. Examples:

- Course truly has 0 open seats in full-capacity tests.
- Account holds the exact role under test.
- Order starts in `NEW` state.
- No duplicate records exist beforehand.

Never infer actual data solely from fixture names or test names.

### 11.2. Cleanup Must Not Hide Failures

Cleanup can wipe data before assertions or logs are collected. Capture required evidence before cleanup, or use transaction rollbacks in test environments where appropriate.

If cleanup fails, report cleanup failures separately. Do not mark a test Pass merely because main assertions ran when leftover state corrupts subsequent tests.

### 11.3. Avoid Uncontrolled Shared State

Parallel tests require:

- Dedicated IDs and data.
- Isolated queues or topics where possible.
- Suitable database schemas or namespaces.
- Avoiding shared users or resources mutated by other tests.
- Safe, repeatable cleanup.

## 12. Assertions for Data and APIs

For APIs, conclusive assertions should check the contract across dimensions matching the claim.

### 12.1. Status and Response Body

~~~python
response = client.post("/registrations", json=payload)

assert response.status_code == 201
body = response.json()
assert body["status"] == "CONFIRMED"
assert body["studentId"] == payload["studentId"]
assert body["courseId"] == payload["courseId"]
~~~

This checks status and core fields. Tests may also need assertions on IDs, timestamps, links, or schemas per contract.

### 12.2. Validation Errors

~~~python
response = client.post("/bookings", json=invalid_payload)

assert response.status_code == 422
assert response.json()["errorCode"] == "INVALID_DATE_RANGE"
assert repository.count_bookings() == 0
~~~

Status and error codes must match actual contracts. The last assertion checks no booking was persisted when full-request rejection is required.

### 12.3. Do Not Check Only Field Presence

A response may contain all fields yet carry wrong values. Verify:

- IDs match the right entities.
- Enums lie in allowed sets and match expected states.
- Amounts, quantities, and dates are right.
- Cross-field relationships hold.
- Sensitive data is not returned beyond permissions.
- Non-public internal fields are absent when required for security.

## 13. Assertions for UI and User Experience

UI tests also require meaningful assertions. Locating an element does not prove users can complete a task.

Example for a registration form:

- Required fields are marked properly.
- When email is missing, the error links to the right field.
- After fixing email, the error clears.
- On successful submit, UI shows confirmed status and registration ID.
- When the API rejects, entered data is not lost against rules.

### 13.1. Avoid Selectors That Match the Wrong Element

Overly broad selectors can match hidden elements, stale modal elements, or another data row. Scope by region, accessibility role, accessible name, and element state.

### 13.2. Assert User-Perceivable State

Prefer text, roles, accessible names, enabled/disabled state, navigation, and actual content. Check CSS classes or DOM structure only when those are explicit technical requirements.

### 13.3. Wait for UI Stability

Wait for elements to appear or states to change conditionally. Avoid long fixed sleeps and avoid asserting before requests settle. Timeouts must produce clear failures.

## 14. Assertions for Numbers, Time, and Random Data

### 14.1. Floating-Point Numbers

Float comparisons need justified tolerances. For example, if allowable error is `0.001`, do not use a tolerance of `1.0` just to avoid failures.

### 14.2. Time

Time tests should control clocks or use fixed instants where possible. Clarify timezones, precision, inclusive/exclusive boundaries, and daylight saving handling where applicable.

Do not compare timestamps down to milliseconds if the contract guarantees only second-level precision.

### 14.3. Random Data

When tests generate random data:

- Save the seed on failure.
- Assert evaluable properties.
- Ensure generators produce meaningful domains.
- Shrink inputs when tools support it.
- Avoid unreproducible randomness without saved evidence.

### 14.4. Structural Comparisons

When comparing objects or JSON, separate meaningful fields from volatile fields like timestamps or generated IDs. Do not exclude so many fields that assertions miss defects; equally, do not assert unstable technical fields outside the contract.

## 15. Review Process for Always-Passing Risk Tests

Use this workflow during code reviews or when investigating suspect tests.

### Step 1: Restate the Claim

Specify what behavior the test intends to prove and under what conditions.

### Step 2: Locate Observations

Identify which product data is observed and which source supplies it.

### Step 3: Locate Assertions

Identify which conditions can make the test fail. If no condition depends on product outcomes, the test is inconclusive.

### Step 4: Check Oracle Independence

Did expectations come from requirements or an independent model? Is the function under test being reused to compute expectations?

### Step 5: Test a Failure Scenario

Modify data to inject a deliberate failure or apply an appropriate mutation. Does the test fail as expected?

### Step 6: Check Post-Action State

Do assertions verify needed side effects, persistence, events, or invariants?

### Step 7: Check Asynchrony and Isolation

Does the test wait on the right condition with a timeout, use isolated data, and clean up safely?

### Step 8: Record Limitations

State what the test proves, what it does not prove, and what complementary tests are needed.

## 16. Synthesis Example: Course Enrollment Test

Requirement: a student may enroll only if the account is active, prerequisites are met, and seats remain open. On success, the system creates one confirmed enrollment and reserves one seat.

### 16.1. Inconclusive Test

~~~python
def test_register():
    service.register(student_id, course_id)
~~~

No assertions. The test proves nothing about input conditions, results, or side effects.

### 16.2. Test with Weak Assertion

~~~python
def test_register():
    result = service.register(student_id, course_id)
    assert result is not None
~~~

The result could be an object in the wrong state or carrying wrong data while the test still passes.

### 16.3. Test with Clear Conclusions

~~~python
def test_eligible_student_is_confirmed():
    student = given_active_student_with_prerequisites()
    course = given_course_with_one_available_seat()

    result = service.register(student.id, course.id)

    assert result.status == "CONFIRMED"
    assert result.student_id == student.id
    assert result.course_id == course.id
    assert repository.count_active(student.id, course.id) == 1
    assert course_repository.available_seats(course.id) == 0
~~~

This illustrates outcome and state assertions. If repositories are fakes, real database persistence still requires separate integration tests.

### 16.4. Rejection-Path Test

~~~python
def test_course_without_seats_rejects_registration():
    student = given_eligible_student()
    course = given_course_with_zero_seats()

    result = service.register(student.id, course.id)

    assert result.status == "REJECTED"
    assert repository.count_active(student.id, course.id) == 0
    assert course_repository.available_seats(course.id) == 0
~~~

Ensure the fixture genuinely starts with 0 seats before calling the service. If the system uses exceptions or error responses, check the exact contract instead of forcing all implementations into one result shape.

### 16.5. Mutation Test

Suppose the implementation is broken by removing the capacity check. The rejection-path test must fail. If it still passes, inspect assertions or whether the fake course repository actually reflects seat counts.

## 17. Reporting Results and Evidence

A good report shows readers what the test verified and what the outcome means.

Recommended details:

- Test ID and claim.
- Preconditions and data.
- Executed action.
- Observation sources.
- Key assertions.
- Actual and expected results.
- Test level and real vs. substitute dependencies.
- Environment, build, and configuration.
- Status: Pass/Fail/Error/Skipped/Inconclusive.
- Additional evidence such as redacted responses, logs, traces, or records.
- Limitations and residual risks.

Never record Pass if assertions did not run, tests were skipped, or observations were never collected. If a test times out, report the wait condition and final observed value rather than treating timeout as success.

## 18. Common Mistakes

- **Calling functions without asserting:** test proves only that the call did not halt the process.
- **Always-true assertions:** expressions independent of actual outcomes.
- **Overly weak assertions:** checking only non-null, truthiness, or response presence.
- **Swallowing exceptions:** unexpected errors ignored.
- **Non-independent expectations:** oracle shares the same faulty logic as implementation.
- **Unexecuted conditions:** assertions sitting inside untriggered branches.
- **Wrong fixtures:** initial data violates preconditions described by the test name.
- **Omitting side-effect checks:** right response with wrong data or events.
- **Observing wrong sources:** using UI as proof of persistence or security.
- **Improper waiting:** fixed sleeps, ignored timeouts, or reading state too early.
- **Vague negative assertions:** missing observation scope and timeframe.
- **Over-mocking:** checking implementation details instead of contracts.
- **Skipping negative controls:** never verifying whether tests fail when behavior breaks.
- **Reporting skipped as pass:** inflated quality metrics.

## 19. Checklist for Designing Assertions and Observations

### Objectives and Oracles

- [ ] Does the test have a clear claim linked to a requirement or risk?
- [ ] Are expected results independently grounded?
- [ ] Are preconditions and test data verified before Act?
- [ ] Can assertions distinguish right behavior from significant discrepancies?

### Observations and Assertions

- [ ] Are observations drawn from sources matching the claim?
- [ ] Are business outcomes checked, not just function invocation?
- [ ] Are necessary side effects and invariants checked?
- [ ] Are prohibited behaviors checked when required?
- [ ] Are exceptions and errors verified by exact type and contract?
- [ ] Are assertions free from always-true logic, unexecuted branches, and swallowed errors?

### Stability and Evidence

- [ ] Do async tests wait on conditions with finite timeouts?
- [ ] Are tests isolated, and does cleanup preserve failure visibility?
- [ ] Are seeds, data, and environments saved when needed for reproduction?
- [ ] Are negative controls or mutation reviews applied commensurate with risk?
- [ ] Are Pass, Fail, Error, Skipped, and Inconclusive clearly distinguished?
- [ ] Are evidence limits and residual risks documented?

## Conclusion

A valuable test produces conclusions grounded in clear claims, evidenced oracles, appropriate observations, and assertions capable of detecting wrong behavior. Tests without assertions, always-true assertions, overly weak assertions, swallowed exceptions, or unexecuted conditions produce false Pass results. Check business outcomes, states, invariants, and needed side effects; wait on conditions with timeouts; isolate data; and apply negative controls or mutations where appropriate. Reports must distinguish Pass from Fail, Error, Skipped, and Inconclusive while stating evidence limits. That way, green results reflect verified behavior rather than merely finished test runs.
