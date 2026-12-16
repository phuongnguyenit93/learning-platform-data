# Using Survived Mutants to Improve Data or Assertions

Mutation testing evaluates a test suite's fault-detection capability by making small, intentional source code changes—called mutants—and running tests to see whether those changes are detected. A **survived mutant** indicates that the test suite still passed even though the code was modified in a way observable to the mutation testing tool.

A survived mutant is a signal to investigate, not an automatic instruction to add an assertion. Tests might lack the right data to reach the modified code; tests might traverse the code without checking the output; expected results might be insufficiently precise; or the mutant might not alter observable behavior within the tested domain. Each root cause requires a different remedy.

This lesson focuses on reading survived mutants and turning mutation testing results into concrete test-case improvements. The emphasis is on deciding whether a test needs better data or stronger assertions, verifying the oracle before editing, handling equivalent mutants, and maintaining traceability across requirements, mutants, tests, and risks.

## 1. What Does a Survived Mutant Tell Us?

Mutation testing produces a modified code version. That change typically simulates a small programming mistake, such as altering an operator, removing a condition, changing a constant, or flipping a return value.

For example, a discount function:

~~~python
def discount(amount):
    if amount >= 500000:
        return amount * 0.10
    return 0
~~~

A mutant may change greater-than-or-equal to strictly greater-than. If the test suite uses only 600,000 and 400,000, both original code and mutant can return identical results. The mutant survives because the data does not distinguish the two implementations.

Adding a test at exactly 500,000 expecting a 50,000 discount catches the mutant. The new test does not merely increase test count; it directly verifies the "500,000 or more" rule.

A survived mutant can point to:

- Data not triggering the modified condition.
- Tests executing the code snippet without verifying its effect.
- Assertions checking overly generic outcomes.
- Expected results failing to reflect the actual business rule.
- Missing required state, permission, or precondition setup.
- Tests not running in the evaluated mutation suite.
- Mutants not altering observable behavior within the valid scope.
- A mutation operator generating a change unsuitable for the code or config.

Therefore, the first question is not "what test should I add?" but "what did the mutant change, and how far did the current test suite observe it?".

## 2. Distinguishing Mutation Testing Outcomes

Mutation testing tools typically classify each mutant's outcome. Status names vary across tools, yet common concepts include:

| Result | General meaning | How to handle |
|---|---|---|
| Killed | At least one test failed due to the mutant | Inspect which test detected it and whether evidence matches target |
| Survived | Tests completed without detecting the mutant | Investigate data, assertions, and oracle |
| No coverage / Not reached | Tests never executed the modified code | Review preconditions, data, or test scope |
| Timeout | Mutant caused test or program to exceed time limit | Reproduce and analyze separately; do not treat as killed automatically |
| Compile error / Invalid mutant | Mutant version failed to compile or could not run | Inspect operator and source code |
| Equivalent | Change does not alter observable behavior in the considered domain | Document rationale and handle per policy |

Not every tool reports No coverage or Equivalent automatically. Some tools report a mutant as Survived even when no test reached the modified line. In that case, read detailed coverage or traces before concluding.

### 2.1. Survived Is Not Synonymous with Unexecuted

A mutant can survive in two distinct situations:

1. No test reached the modified code.
2. Tests reached the code, yet wrong output went undetected by assertions.

Both cases require different fixes. The first usually calls for reviewing data, preconditions, fixtures, or suite scope. The second usually calls for reviewing oracles and assertions.

### 2.2. Killed Does Not Automatically Prove Good Tests

A mutant can be killed because a test failed due to setup errors, timeouts, or an unrelated assertion. That does not prove tests caught the altered behavior.

Check:

- Which assertion failed?
- Does that assertion relate to the line or condition altered by the mutant?
- Does the test run stably on original code?
- Did the test fail due to an environment-dependent cause?
- Is the result reproducible?

A mutant is meaningfully detected only when a test fails because target behavior differed from well-grounded expectations.

## 3. Read the Mutant Before Changing Tests

Before adding data or editing assertions, understand exactly what the mutation operator did.

A useful mutation report typically provides:

- File and location of modified code.
- Operator type.
- Original code and mutant code.
- Tests executed.
- Which tests killed the mutant or let it survive.
- Coverage at the modified location if supported by the tool.
- Logs or stack traces.
- Source code version and run config.

Examples:

| Original code | Mutant | Meaning of change |
|---|---|---|
| amount >= limit | amount > limit | Excludes exact-threshold case |
| is_active AND has_role | is_active OR has_role | Replaces required condition with alternative condition |
| return total minus discount | return total plus discount | Alters total calculation |
| if count equals 0 | if count differs from 0 | Inverts emptiness check |
| return true | return false | Inverts Boolean result |
| items.length | items.length minus 1 | Shifts element count bound |

Do not read operator names and guess impact. Compare original code with the mutant in the context of the function, data types, call flow, and related requirements.

### 3.1. Identify Affected Behavior

For each mutant, note:

- Which condition or calculation changed?
- Which data makes original and mutant yield different outputs?
- What state is required for the code snippet to execute?
- Which outputs or effects are observable?
- Which requirement or risk defines correct behavior?

For instance, a mutant changing `amount >= 500,000` to `amount > 500,000` creates a difference only right at the threshold. If test data cannot equal the threshold due to how fixtures are built, adding another random value will not detect the mutant.

## 4. Diagnosis: Data Does Not Trigger the Mutant

Test data determines which branch the program follows. If data never alters the condition, the mutant may not affect the outcome.

### 4.1. Boundary-Value Example

Original code:

~~~python
def can_register(available_slots):
    return available_slots > 0
~~~

Mutant:

~~~python
def can_register(available_slots):
    return available_slots >= 0
~~~

If tests use only 5 slots and -1 slots, both versions return the same result:

| Input | Original code | Mutant |
|---:|---|---|
| 5 | True | True |
| -1 | False | False |

The mutant survives because data does not sit at the distinguishing point. Only a test with 0 slots catches it:

| Input | Original code | Mutant |
|---:|---|---|
| 0 | False | True |

The added data has a clear rationale: it tests the boundary between available slots and full capacity.

### 4.2. Equivalence-Class Example

Suppose access requires the user to have the admin role. Current tests use only a valid admin account and an unauthenticated account. A mutant removing the role check can survive if unauthenticated requests are blocked at the authentication layer before ever reaching authorization.

Create data for an authenticated user without the admin role. That case isolates the authorization rule and reaches the modified condition.

### 4.3. State Example

A function allows cancelling an order only while in Pending state. Current tests create only Pending orders. A mutant removing the state check makes no difference on that data.

Add orders in Paid, Cancelled, or other states where the contract forbids cancellation. Each chosen state needs a reason, particularly if rejection or refund behaviors differ.

### 4.4. Signs of Insufficient Data

- Tests use only typical values, omitting boundaries.
- No tests for invalid partitions or rejected states.
- Multiple conditions change together, obscuring which condition decides the outcome.
- Fixtures always create the exact same state.
- Data cannot reach the mutant code snippet.
- Tests lack data representing cases where the mutant changes the result.

The fix is choosing data capable of distinguishing original code from the mutant while representing a real rule or risk.

## 5. Diagnosis: Assertions Are Not Strong Enough

If tests executed the modified code yet still passed, tests may not observe or verify the affected property.

### 5.1. Assertion Checks Only an Overly Generic Outcome

Original code:

~~~python
def calculate_discount(amount):
    if amount >= 500000:
        return amount * 0.10
    return 0
~~~

Mutant:

~~~python
def calculate_discount(amount):
    if amount >= 500000:
        return amount * 0.20
    return 0
~~~

Weak test:

~~~python
def test_discount_is_calculated():
    result = calculate_discount(600000)
    assert result >= 0
~~~

Both 60,000 and 120,000 satisfy the non-negative check, so the mutant survives.

Stronger test:

~~~python
def test_discount_is_ten_percent_at_eligible_amount():
    assert calculate_discount(600000) == 60000
~~~

The assertion verifies the exact 10% rate rule. If the system uses rounding, use expected values and comparison methods matching the currency contract.

### 5.2. Checking Response While Ignoring Effects

An enrollment creation API can return HTTP 200 yet insert two records or assign the wrong learner. If tests check only the response code, a mutant omitting duplicate checks can survive.

Verify as needed:

- Response code and schema.
- Returned enrollment ID.
- Record saved with the right learner and class.
- Enrollment count increases only once.
- Class status and remaining seats stay consistent.
- No out-of-rule events or side effects created.

Not every assertion belongs in every test. Pick properties directly aligned with the test's objective.

### 5.3. Checking Only Pre-Operation State

A test might verify that a fixture created the right initial state without checking state after the action. A mutant altering the data update can survive.

Clearly specify:

- Pre-operation state.
- Action performed.
- Post-operation state.
- Invariants that must hold.
- Permitted or forbidden side effects.

### 5.4. Assertion Does Not Distinguish Original and Mutant Outcomes

A useful assertion must distinguish expected behavior from mutant behavior. Ask:

"If the same data runs on original code and the mutant, which assertion produces a different result?"

If no specific assertion can be named, the test may be too weak or the mutant may produce no observable difference.

## 6. Distinguishing Data Gaps from Assertion Gaps

Use this matrix to choose the investigation path:

| Was mutant code executed? | Was mutant output observed? | Investigation direction |
|---|---|---|
| No | No | Preconditions, data, fixtures, routing, or suite scope |
| Yes | No | Test does not read output or observe effects |
| Yes | Yes, yet compared weakly | Weak assertion or incomplete oracle |
| Yes | Yes, yet expectation unclear | Clarify requirement or rule before editing tests |
| Yes | Yes, yet difference is contractually meaningless | Evaluate equivalent or out-of-domain mutant |
| Unclear | Unclear | Collect coverage/traces and re-run mutant under control |

Verify data and assertions in logical order. If mutant code never executed, editing assertions will not fix the root cause. If code ran yet tests did not observe the result, changing data may complicate tests without boosting fault detection.

## 7. Using Data to Distinguish Mutants

A good test data set does more than traverse a branch—it forces correct behavior and mutated behavior to produce different outputs.

### 7.1. Selecting Distinguishing Data

Workflow:

1. Read original code and mutant.
2. Find the condition where both versions behave differently.
3. Identify the input domain creating the difference.
4. Confirm the data is valid and represents the rule.
5. Keep non-target conditions stable.
6. Create a test with a grounded expected result.
7. Run on original code and confirm Pass.
8. Run on mutant and confirm the test catches the difference.

For example, for `amount >= 500,000` versus `amount > 500,000`, the distinguishing domain is exactly 500,000. Choosing 600,000 or 499,999 will not distinguish the two expressions.

### 7.2. Do Not Use Invalid Data Just to Kill a Mutant

If a mutant omits an authorization check while the test uses a malformed token, the request may be blocked before reaching authorization. If the target is authorization, the token must be valid and the user authenticated without the required permission.

Data must activate the exact rule under test. Using unrelated invalid data can fail at another layer and mask target behavior.

### 7.3. Keep Data Reproducible

Document data clearly:

- Input values.
- Data types.
- Initial state.
- Relationships across records.
- Permissions and roles.
- Time or timezone if applicable.
- Config affecting output.
- Random seed if applicable.

Avoid depending on mutable live data, wall-clock time, or test execution order unless the objective specifically requires them.

## 8. Using Assertions to Distinguish Mutants

Once the code executes, examine assertions against the component's public behavior or contract.

### 8.1. Value Assertions

Use when outputs can be determined precisely:

~~~python
assert calculate_discount(600000) == 60000
~~~

For monetary amounts, define minor units, rounding rules, and representation types. Avoid exact floating-point equality when algorithms or contracts permit tolerances.

### 8.2. State Assertions

Use when actions change state:

~~~python
assert order.status == "Cancelled"
assert order.cancelled_at is not None
~~~

Check state fields only when part of the contract or verified responsibility. If timestamps are generated dynamically, check ranges or relations instead of a fixed timestamp.

### 8.3. Side-Effect Assertions

Use when verifying transactions, events, or dependency calls:

- Number of records created.
- Number of events emitted.
- A payment recorded exactly once.
- A notification sent per rule.
- Zero data mutations when a request is rejected.

Do not merely assert a mock was called if the true objective is verifying that the effect occurred in the system. Pick the right test layer and evidence source.

### 8.4. Negative Assertions

Many critical rules require proving what must *not* happen:

- No record created.
- No seat deducted.
- No payment recorded.
- No notification sent.
- No data leaked.
- No state change when permission is denied.

Negative assertions must inspect authoritative data stores or effects. Checking only an error response may fall short if the system persisted data before returning the error.

### 8.5. Avoid Assertions Tied Too Closely to Implementation

Do not add assertions merely checking internal implementation unless the contract commits to it. Examples:

- Call count of a private helper that does not affect behavior.
- Variable names or internal call order.
- Exact SQL query strings when requirements only commit to data outcomes.
- Logs containing unstable timestamps or random IDs.

A survived mutant is no reason to lock down implementation internals. Verify meaningful behavior via APIs, states, outputs, and contracts.

## 9. Complete Example: Improving Data at Boundary Values

Suppose the rule states learners may enroll if the class has at least one remaining slot.

Original code:

~~~python
def can_register(available_slots):
    return available_slots > 0
~~~

Mutant:

~~~python
def can_register(available_slots):
    return available_slots >= 0
~~~

Current test suite:

| Test ID | Input | Expected | Result |
|---|---:|---|---|
| TC-REG-01 | 5 | Allow | Pass |
| TC-REG-02 | -1 | Deny | Pass |

The mutant survives because both inputs yield identical outcomes to original code.

**Analysis:** The mutant changes behavior at exactly 0 slots. The test suite lacks boundary data representing full capacity.

Added test:

| Field | Content |
|---|---|
| Test ID | TC-REG-03 |
| Requirement | REQ-REG-CAPACITY-01 |
| Objective | Reject enrollment when remaining slots equal 0 |
| Preconditions | Class at full capacity; learner eligible; not yet enrolled |
| Input | available_slots = 0 |
| Expected | Disallow enrollment |
| Assertion | No enrollment created; slots non-negative; response indicates full capacity |
| Target mutant to detect | M1: change > 0 to >= 0 |

This test adds a justified boundary value. It does not merely kill a mutant—it protects the capacity rule.

## 10. Complete Example: Improving Assertions for a Calculation

Suppose the discount rule is 10% when cart reaches at least 500,000 VND.

Original code:

~~~python
def calculate_discount(amount):
    if amount >= 500000:
        return amount * 0.10
    return 0
~~~

Mutant changes 10% rate to 20%.

Current test:

~~~python
def test_discount():
    result = calculate_discount(600000)
    assert result > 0
~~~

The test enters the discount branch and observes the return value, yet asserts only that it is positive. Original code returns 60,000 and mutant returns 120,000; both Pass.

**Improvement:** Replace the weak assertion with a specific expectation per rule:

~~~python
def test_discount_is_ten_percent():
    assert calculate_discount(600000) == 60000
~~~

If money is represented as integers in minor units or follows rounding rules, tests must apply that policy.

| Aspect | Before | After |
|---|---|---|
| Data | 600,000 | 600,000 |
| Executed code | Discount branch | Discount branch |
| Assertion | Result greater than 0 | Result equals exactly 60,000 |
| Mutant | Survived | Detected |
| Meaning | Verifies only positive output | Verifies exact discount rate |

Here, data already sufficed to distinguish both versions. The gap lay in the assertion.

## 11. Example: Mutant Removing an Authorization Check

Original code:

~~~python
def can_edit_fee(user, course):
    return user.active and user.has_role("admin") and course.is_open
~~~

Mutant:

~~~python
def can_edit_fee(user, course):
    return user.active and course.is_open
~~~

Current test suite has:

- Active admin, open course: allowed to edit.
- Unauthenticated user: denied.

The mutant can survive because unauthenticated users are blocked before can_edit_fee is called. Tests never reach the role check with an authenticated user.

Test to add:

- Authenticated, active user.
- User lacks admin role.
- Course is open.
- Attempt fee edit operation.

Expected result:

- Reject operation.
- Fee remains unchanged.
- No successful audit event created.
- Response matches authorization contract.

This test proves the role condition is mandatory. It also verifies data stays unchanged when the user lacks permission.

## 12. When a Mutant Survives Because the Oracle Is Unclear

Tests cannot always be improved immediately. A mutant may alter behavior where requirements do not specify which behavior is right.

For example, a mutant changes the ordering of two items with equal scores in search results. If the specification requires sorting only by score with no tie-breaker, both orders may be valid.

In that situation:

1. Record the difference between original code and mutant.
2. Identify which properties the requirement actually commits to.
3. Check whether APIs or contracts specify secondary ordering.
4. If unspecified, clarify with the requirement owner.
5. Do not add assertions for uncommitted ordering.
6. Classify the mutant per project policy if the edit produces no contractually observable difference in the valid domain.

Never invent expected results merely to kill a mutant. Groundless assertions can cause tests to reject valid behavior and make the suite brittle.

### 12.1. Separating Assumptions from Requirements

During investigation, document:

- **Confirmed requirement:** results are sorted by descending score.
- **Unconfirmed assumption:** tied items must sort by ascending ID.
- **Mutant:** alters order of tied items.
- **Question to clarify:** is a tie-breaker committed?
- **Interim decision:** do not use ID order as an oracle until confirmed.

Recording assumptions prevents others from mistaking test-design choices for product rules.

## 13. Equivalent Mutants and Indistinguishable Mutants

An equivalent mutant does not change observable behavior within the considered input domain and environment. Some mutants are equivalent only within the analyzed test scope or domain; never conclude global equivalence merely because distinguishing data was not found.

Example:

~~~python
def is_valid_age(age):
    if age < 0:
        return False
    return True
~~~

A mutant may replace `return True` with `return age >= 0`. If this branch is called only after guaranteeing age is non-negative, both versions may be equivalent within that caller's valid domain. Yet if the function can receive negative numbers directly, they are not equivalent.

### 13.1. How to Evaluate Equivalent Mutants

- Define the component's input domain.
- Check preconditions and calling layers.
- Identify all observable outputs and effects.
- Search for distinguishing cases if any exist.
- Check whether the mutant alters exceptions, performance, or out-of-scope state.
- Record rationale and scope of conclusion.
- Request review per process if project requires exclusion approval.

If equivalence cannot be proven, mark unresolved or equivalent status accordingly instead of excluding arbitrarily. Tools often cannot automatically identify all equivalent mutants.

### 13.2. Do Not Use Equivalent as a Label for Weak Tests

A mutant undetected by tests is not necessarily equivalent. Without reviewing data, assertions, and input domains, labeling it equivalent hides real gaps.

## 14. Using Survived Mutants to Spot Missing Tests

A mutant can reveal an unrepresented equivalence class, boundary value, condition, or state.

| Mutant form | Question to ask | Technique to apply |
|---|---|---|
| Change >= to > | Is there a test right at the threshold? | Boundary Value Analysis |
| Change AND to OR | Is each mandatory condition isolated? | Decision Table, MC/DC |
| Remove state check | Is there a test in a disallowed state? | State Transition Testing |
| Remove permission check | Is there an authenticated user lacking permission? | Role/Permission Matrix |
| Change loop bound | Are there tests for 0, 1, limit, and over-limit elements? | Boundary and Equivalence Partitioning |
| Remove record filter | Is there data both matching and failing the filter? | Equivalence Partitioning |
| Change money calculation | Are exact values and rounding asserted? | Calculation test, Boundary Analysis |
| Remove duplicate check | Are there duplicate-submission or duplicate-data tests? | State, Idempotency, Data Combination |

This table guides investigation rather than acting as a rigid mapping. One mutant may involve multiple techniques; select based on real rules and data.

### 14.1. Logical Conditions and MC/DC

For the expression:

\[
Decision = A \land B \land C
\]

a mutant changing AND to OR can survive if tests only use all-true and all-false cases. Consider cases holding two conditions constant while varying the remaining one to demonstrate independent effect when criteria require.

| Test | A | B | C | Original decision |
|---|---|---|---|---|
| TC-01 | True | True | True | True |
| TC-02 | False | True | True | False |
| TC-03 | True | False | True | False |
| TC-04 | True | True | False | False |

This test set illustrates isolating each condition relative to a baseline case. In complex expressions, follow the MC/DC definition adopted by the project, especially with short-circuiting, masking, or coupled conditions.

## 15. Using Survived Mutants to Improve Assertions by Layer

Assertions can be reviewed across outcome layers:

1. **Response:** status code, schema, and message.
2. **Value:** computed results or returned data.
3. **State:** before and after action.
4. **Side effects:** records, events, transactions, or notifications.
5. **Invariants:** rules that must always hold, like non-negative seats.
6. **Permissions and data:** users access only permitted scope.
7. **Consistency:** multiple data sources reflect the same result.

Not every test needs assertions at every layer. Pick layers directly relevant to the mutant and business objective.

### 15.1. Avoid Assertions Verifying Only "No Error"

A test checking only that a function throws no exception can be useful when testing resilience to a specific input. Yet it does not prove calculations or state are correct.

If a mutant alters a return value without raising an exception, that test can let it survive. Add assertions on properties needing protection when an oracle exists.

### 15.2. Invariant-Based Assertions

When exact expected output is hard to compute, grounded invariants can be used:

- Remaining seats are non-negative.
- No duplicate enrollments under business key.
- Sum of allocations equals source total within defined scope.
- No second charge for the same idempotent transaction.
- Rejected records do not mutate state.
- All returned IDs fall within what the user is permitted to view.

Invariants must be strong enough and faithful to the contract. An overly loose invariant like "total >= 0" can miss many mutants.

## 16. Survived-Mutant Investigation Workflow

Apply this workflow per mutant:

1. **Confirm original code:** run test suite on original code and ensure baseline Passes.
2. **Read mutation diff:** identify the exact change and location.
3. **Define scope:** find related requirements, rules, conditions, or risks.
4. **Check reachability:** verify whether tests execute the modified code.
5. **Check data:** determine whether current inputs force original and mutant to differ.
6. **Check observation:** determine whether tests read the altered output or effect.
7. **Check assertions:** see whether assertions distinguish right from wrong.
8. **Check oracle:** confirm expected result is grounded.
9. **Choose action:** improve data, assertions, preconditions, harness, or classify mutant.
10. **Create or update test:** document objective and rationale.
11. **Run on original code:** confirm the new test Passes stably.
12. **Run on mutant:** confirm the test catches the exact change.
13. **Run regression suite:** verify impact on related tests.
14. **Update traceability:** link mutant, test, requirement, and risk.

### 16.1. Quick Diagnostic Questions

- Which operator, condition, constant, or effect did the mutant change?
- Does any test call that function or line?
- Does current data lie in the domain creating a difference?
- Are other conditions blocking execution before reaching that code?
- Does the test inspect the altered result?
- Is the assertion specific enough?
- Is the expected result confirmed by requirements?
- Could the mutant be equivalent within the valid domain?
- Does another test already guard the same behavior at an appropriate layer?

## 17. Avoid Editing Tests Solely to Hit a Mutation Score

Mutation score measures detection of changes generated by a mutation tool. It helps spot weaknesses, yet is not an independent goal of test design.

Do not:

- Add assertions on non-contractual implementation details.
- Write tests with invalid data just to fail mutants at another layer.
- Exclude hard mutants without justification.
- Count timeouts or compile errors as killed unless defined so by the tool.
- Degrade test stability to raise score.
- Add redundant tests that add no new evidence.
- Change expected results to match mutant output instead of requirements.

View mutation score alongside traced requirements, assertion quality, data scope, risk, and maintenance cost.

### 17.1. Prioritize by Risk

Not all mutants carry equal importance. Prioritize:

- Mutants affecting payments, balances, or transactions.
- Mutants removing authorization or data-scope checks.
- Mutants altering critical business states.
- Mutants affecting data integrity or causing data loss.
- Mutants in defect-prone logic.
- Mutants at boundaries or rare high-impact conditions.

Mutants in secondary display code or out-of-scope branches can carry lower priority. Still, skipping them must be documented and justified.

## 18. Organizing Results and Traceability

A mutant tracking table shows how each mutant was handled and which test protects the corresponding behavior.

| Mutant ID | Location / operator | Survival cause | Action | Related test | Status |
|---|---|---|---|---|---|
| M-001 | Condition >= to > | Missing exact-threshold data | Add boundary test | TC-REG-03 | Killed |
| M-002 | 10% to 20% | Assertion checked positive only | Check exact value | TC-DISC-04 | Killed |
| M-003 | Removed role check | No authenticated user lacking permission | Add permission data class | TC-SEC-08 | Killed |
| M-004 | Changed tie-breaker order | Contract specifies no secondary sort | Clarify oracle | Undetermined | Unresolved |
| M-005 | Equivalent expression in valid domain | No observable difference found | Review equivalence scope | — | Equivalent candidate |

Codes in the table are illustrative. Real projects must use actual mutant and test IDs from tooling.

### 18.1. Bidirectional Traceability

From requirements, teams should be able to find:

- Condition or rule.
- Verifying test case.
- Related mutants.
- Mutation results.
- Evidence and resolution status.

From mutants, teams should be able to trace back to:

- Code line or operator.
- Affected behavior.
- Requirement or risk.
- Added or updated test.
- Rationale for retaining, excluding, or clarifying.

Traceability prevents marking a mutant resolved without anyone knowing which test guards the behavior later.

## 19. Template for Recording Mutant-Driven Improvements

Use this template in tickets or mutation review reports:

| Field | Content |
|---|---|
| Mutant ID | Tool mutant identifier |
| Mutation diff | Original and modified code |
| Requirement / Rule ID | Related rule |
| Risk | Impact if defect escapes |
| Existing tests | Existing tests executed |
| Reachability | Whether the code snippet was executed |
| Distinguishing input | Data making original and mutant differ |
| Observed output | Results on original code and mutant |
| Missing assertion | Property not yet verified |
| Oracle source | Grounding for expected result |
| Proposed change | Add data, fix assertion, setup, or classify |
| New / updated test ID | Guarding test after improvement |
| Validation | Results on baseline and mutant |
| Decision | Killed, equivalent, unresolved, or tool status |

Short record example:

**M-001 — Remaining slots condition**

- **Mutation diff:** condition `available_slots > 0` changed to `available_slots >= 0`.
- **Requirement:** REQ-REG-CAPACITY-01.
- **Reachability:** Yes, existing test called the function.
- **Current data:** 5 and -1; do not distinguish the two versions.
- **Added data:** 0.
- **Expected:** reject enrollment.
- **Assertion:** no record created and slots not decremented.
- **Result:** new test Passes on original code and Kills M-001.
- **Rationale:** checks exact full-capacity boundary.

## 20. Post-Improvement Quality Review

After adding data or assertions, verify that new tests introduce no new issues.

### 20.1. Tests Must Pass on Original Code

If a new test fails on original code, possible causes include:

- Wrong expected result.
- Wrong fixture.
- Unstable environment or dependency.
- Unconfirmed rule.
- Test checking non-contractual details.

Never accept a test merely because it kills a mutant. Tests must reflect correct behavior of original code against a confirmed oracle.

### 20.2. Tests Must Kill the Mutant for the Right Reason

When a mutant is killed, verify that the test failed on the target assertion. If it failed due to timeout, setup error, or an unrelated test, analyze separately.

### 20.3. Tests Must Be Stable and Reproducible

Run the new test:

- Standalone.
- With its related test group.
- In the full suite if appropriate.
- Repeatedly when randomness or asynchronicity exists.

If flaky, fix the source of instability before using mutation results as evidence.

### 20.4. Assess Maintenance Cost

A new test should have a clear objective and minimal data. Avoid adding multiple tests differing only in values that trigger no distinct behavior. If a parameterized test clearly expresses boundary values and individual expected results, use it to reduce duplication.

## 21. Checklist Before Closing a Survived Mutant

- Was the mutation diff read and its impact understood?
- Were related requirements or risks identified?
- Was execution reachability of the code verified?
- Was data distinguishing original code from the mutant identified?
- Were assertions checked to observe the right properties?
- Does the expected result have a clear oracle?
- Were state, permissions, fixtures, and dependent data considered?
- Could the mutant be equivalent within the valid domain?
- Does the new test Pass on original code?
- Does the new test Kill the mutant via the target assertion?
- Is the test stable and reproducible?
- Were links among mutant, test, requirement, and risk updated?
- Are unresolved or excluded mutants clearly recorded with rationale?

## 22. Common Pitfalls

**Adding random tests to kill mutants:** Data unrelated to requirements creates confusing tests. Pick distinguishing inputs from mutation diffs and rules.

**Editing assertions before checking reachability:** If code never executed, new assertions will not fix the root cause. Verify flow and data first.

**Checking only status codes:** A success response does not prove data or effects are right. Check relevant business properties.

**Using overly generic assertions:** Checking positive values or non-null responses lets many mutants survive. Assert concrete oracle outcomes.

**Trying to kill equivalent mutants:** Assertions imposing uncommitted behavior make tests wrong. Verify domains and document equivalence rationale.

**Treating timeouts as killed:** Timeouts can come from environments or execution limits. Classify per results and tool policies.

**Equating survived mutants with production bugs:** Mutants are simulated edits. They show tests did not catch that change, yet validity and impact still need analysis.

**Equating killed with high quality:** Tests may fail for unrelated reasons. Verify which assertion caught the change.

**Skipping the baseline:** New tests might fail on original code. Confirm baseline Passes before evaluating mutants.

**Not recording exclusion reasons:** Excluding mutants from score without evidence undermines trust. Record status and rationale.

**Raising mutation score by locking implementation:** Internal assertions can break valid refactors. Verify contracts and public behavior.

**Failing to retain regression tests:** Once a mutant is caught, keep the new test in the suite to guard against regressions.

## Conclusion

A survived mutant is a clue pointing to gaps in data, preconditions, observability, or assertions. Designers must read the mutation diff, determine whether the code executed, find inputs distinguishing original code from the mutant, and check whether assertions verify the right property per oracle. If behavior is unspecified or the mutant is equivalent, clarify and document rationale instead of forcing tests to fail. When new tests Pass on original code, catch the mutant for the right reason, run stably, and trace to requirements, teams can use mutation testing to improve test quality meaningfully rather than chasing a bare score.
