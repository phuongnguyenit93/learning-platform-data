# Keeping the Rationale Clear for Why Each Test Must Exist

A test suite can run reliably and achieve high coverage metrics yet remain hard to evaluate if no one can explain why each test was included. When requirements change, the team does not know which tests to update; when a test fails, readers do not know which rule is being protected; when pruning duplicate tests, the team does not know whether a test makes a unique contribution.

Every test case needs a clear reason to exist. That reason must link to a requirement, business rule, logical condition, risk, or known defect. It explains what will be detected if behavior is wrong and why the chosen data can verify that behavior.

This lesson focuses on explainability and traceability of test cases in logical-condition test design. The content helps testers decompose conditional expressions, select targeted cases, explain each test's role, identify duplicate tests, and maintain testing rationale when requirements or source code evolve.

## 1. Every Test Must Answer the Question "Why?"

A test case is not merely input data and execution steps. Readers need to understand the test objective, the rule being protected, and the evidence proving correct behavior.

For example, a test named `test_discount_01` with cart data `600,000 VND` does not explain what it exists to check. The test might be checking the discount threshold, account status, code validity, or price calculation. Without recording the objective clearly, others cannot tell whether the test can be replaced or must be kept separate.

A test can be explained using these questions:

- **Which rule?** Which requirement or logical condition is protected?
- **Why this data?** Which equivalence partition, boundary value, state, or condition combination does it represent?
- **What must happen?** Which expected outcome is verified?
- **Which defect will be caught?** If a condition, operator, or action is changed, will the test fail?
- **What does the test contribute?** Which condition, branch, rule, transition, or risk does it cover?
- **Why is a separate test needed?** Does its objective differ from existing tests?

A good rationale can be brief, but must be specific. For example: "Verify active account status is a mandatory condition to apply a discount code; the test must reject when the account is locked even though all remaining conditions are met."

## 2. Starting from Requirements and Logical Expressions

A business requirement often contains multiple conditions. Before writing tests, translate the requirement into evaluable conditions.

Suppose the system applies a discount code only when:

1. The account is active.
2. Item total reaches at least 500,000 VND.
3. The discount code is valid.
4. The customer has not used the code yet.

Define Boolean variables:

- A: Account is active.
- B: Item total meets threshold.
- C: Code is valid.
- D: Customer has not used the code.

The code-application decision can be expressed as:

\[
Decision = A \land B \land C \land D
\]

When all conditions are true, the decision is true and the system applies the code. If one condition is false, the overall decision is false. However, a logical expression alone does not fully describe how the system responds when multiple conditions are false simultaneously. If message priority order matters, model it separately.

### 2.1. Separating Independent Conditions

A condition should have clear meaning and be independently changeable within the business scope. Avoid merging "valid account" into one variable if it actually comprises active status, coupon eligibility, and verification status while those components can lead to different outcomes.

Example:

| Condition | Question to Determine | Data Source |
|---|---|---|
| A – Account active | Is the account in a state allowing transactions? | Account profile |
| B – Meets threshold | Is total item value at least 500,000 VND? | Cart after pricing rules |
| C – Code valid | Is the code activated and within validity window? | Promotion campaign data |
| D – Unused | Has the customer already used the code within its usage scope? | Code redemption history |

If one condition depends on another, document that relationship. For example, code redemption history cannot be checked if the code does not exist. This affects data setup and combination feasibility.

### 2.2. Distinguishing Condition, Decision, and Action

These three concepts must be recorded separately:

- **Condition:** a fact or attribute evaluated, such as account being active.
- **Decision:** the outcome of the logical expression, such as allowing code application.
- **Action:** the effect the system performs, such as computing the discount and updating the payment total.

A test checking only the overall decision may miss the price calculation action. A test checking only the action on the happy path may fail to prove rejection conditions are enforced properly. Specify which part the test protects.

## 3. Creating Test Rationales for Each Condition Combination

When an expression has multiple conditions, do not pick data at random. Each chosen combination must answer a specific question about conditions or the decision.

For \(A \land B\), the truth table is:

| A | B | Decision A AND B |
|---|---|---|
| True | True | True |
| True | False | False |
| False | True | False |
| False | False | False |

If the goal is merely checking that the decision can return true and false, fewer than four combinations may suffice. If the goal is proving each condition independently affects the decision, tests must be selected more deliberately.

For example, three tests:

| Test | A | B | Decision | Why It Is Needed |
|---|---|---|---|---|
| TC-AND-01 | True | True | True | Verify allowed flow when all conditions pass |
| TC-AND-02 | False | True | False | Independently verify A is a mandatory condition |
| TC-AND-03 | True | False | False | Independently verify B is a mandatory condition |

In this set, each condition is toggled independently relative to the baseline `A=True, B=True`. This gives an intuitive explanation of the MC/DC goal for two independent conditions in a simple example.

The case `A=False, B=False` may still be needed if business rules specify a response when both are false, or if error-priority risks exist. However, it is not automatically needed simply because a row remains in the truth table.

## 4. Explaining Tests Using Condition Coverage and MC/DC

Condition coverage and Modified Condition/Decision Coverage (MC/DC) are different criteria. They can help explain why a test was selected, provided accurate definitions are used.

### 4.1. Condition Coverage

Condition coverage requires each individual Boolean condition to take both true and false at least once across the test set.

For \(A \land B\), the following two tests are insufficient:

| Test | A | B | Outcome |
|---|---|---|---|
| TC-COND-01 | True | True | True |
| TC-COND-02 | False | False | False |

A has both true and false; B also has both true and false. Thus, condition coverage may be met. Yet both conditions always change together, so the independent impact of each condition on the decision has not been proven.

This shows that merely writing "condition coverage met" does not fully explain whether the test suite checks condition independence.

### 4.2. MC/DC in a Two-Condition Example

MC/DC requires proving each sub-condition can alter the decision outcome while remaining conditions are appropriately held constant and unchanged.

For \(Decision = A \land B\), an illustrative test set is:

| Test | A | B | Decision | Purpose |
|---|---|---|---|---|
| TC-MCDC-01 | True | True | True | Baseline case |
| TC-MCDC-02 | False | True | False | Change only A, prove A has effect |
| TC-MCDC-03 | True | False | False | Change only B, prove B has effect |

Comparing TC-MCDC-01 with TC-MCDC-02 shows changing A flips the decision from true to false while B stays unchanged. Comparing TC-MCDC-01 with TC-MCDC-03 shows changing B also flips the decision.

In complex expressions, MC/DC standards may specify concrete rules for independent conditions, masking, and handling short-circuiting expressions. Follow the standard or tool adopted by the project; the table above illustrates only the simple case.

### 4.3. Do Not Add Tests Simply Because a Boolean Combination Remains

Testing objectives must determine which combinations are necessary. An additional combination may be worth keeping if:

- It tests a different message or action.
- It triggers a priority rule when multiple conditions are false.
- It represents a data partition or state with distinct risk.
- It checks a boundary value or a defect that previously occurred.
- It is required under a committed coverage standard.

If a combination adds no meaningful evidence, record that it was not selected and why. There is no need to turn every truth-table row into a test case just to increase counts.

## 5. Complete Example: Explaining a Discount Code Test Suite

Using the four conditions A, B, C, and D defined earlier:

\[
Decision = A \land B \land C \land D
\]

Suppose the confirmed rule is: the code applies only when all four conditions pass. If multiple conditions fail, the system returns the first reason in the order A, B, C, D.

### 5.1. Baseline Test Set

| Test ID | A | B | C | D | Expected Result | Why the Test Is Needed |
|---|---|---|---|---|---|---|
| TC-DISC-01 | True | True | True | True | Apply discount | Verify case where all conditions pass |
| TC-DISC-02 | False | True | True | True | Reject due to account | Prove A is a mandatory condition |
| TC-DISC-03 | True | False | True | True | Reject due to threshold | Prove B is a mandatory condition |
| TC-DISC-04 | True | True | False | True | Reject due to expired code | Prove C is a mandatory condition |
| TC-DISC-05 | True | True | True | False | Reject due to already used | Prove D is a mandatory condition |

This five-test suite has one baseline case and four cases toggling one condition each. Every test has a clear contribution: TC-DISC-01 verifies the accept decision; each remaining test verifies one mandatory condition.

### 5.2. Concrete Data and Assertions

| Test ID | Key Data | Critical Assertions |
|---|---|---|
| TC-DISC-01 | Active account; cart 600,000 VND; valid code; unused | Code accepted; discount exactly 60,000 VND; shipping fee not discounted if rules specify |
| TC-DISC-02 | Locked account; other conditions met | Code rejected; account reason; total amount unchanged |
| TC-DISC-03 | Cart 499,999 VND; other conditions met | Code rejected for not meeting threshold |
| TC-DISC-04 | Expired code; other conditions met | Code rejected for expiration |
| TC-DISC-05 | History shows customer used code; other conditions met | Code rejected as already used; no new usage recorded |

If the threshold is "500,000 VND or above", TC-DISC-03 checks only below the threshold. Add a case at exactly `500,000 VND` if no test yet verifies the boundary. The rationale for adding it must be explicit: protecting the inclusive boundary operator, not merely increasing coverage.

### 5.3. When Multiple Conditions Are False Together

Suppose the account is locked and the code is also expired. Under priority order A before C, the system must return the account reason. A separate test can be added:

| Test ID | A | B | C | D | Expected Result | Rationale |
|---|---|---|---|---|---|---|
| TC-DISC-06 | False | True | False | True | Reject due to account | Verify priority order when multiple conditions fail simultaneously |

TC-DISC-06 is not meant to prove A is mandatory; TC-DISC-02 already did that. The new test checks the message-priority rule. If the system does not guarantee a priority order, do not assert this specific reason.

## 6. Writing the "Test Rationale" Section in Test Cases

A test rationale section should explain the objective, justification, and contribution of the test. It does not need to repeat all execution steps.

Content template:

| Field | Question to Answer |
|---|---|
| Requirement / Rule ID | Which requirement or rule does the test originate from? |
| Logical condition | Which condition or decision is being tested? |
| Objective | What must the test prove? |
| Data selection | Why was this value or state chosen? |
| Distinguishable outcome | How does correct behavior differ from incorrect behavior? |
| Related risk / defect | Which defect will be detected or prevented? |
| Coverage contribution | Which condition, branch, combination, or transition is covered? |
| Relation to other tests | What does this test add that existing tests do not yet prove? |

Concise writing example:

**TC-DISC-03 — Reject code when cart is below threshold**

- **Requirement ID:** REQ-DISC-02.
- **Condition:** B – Total item value reaches at least 500,000 VND.
- **Test rationale:** Verify the threshold condition is mandatory and failing B makes the code-application decision false when all other conditions pass.
- **Data:** 499,999 VND; active account; valid code; customer has not used the code.
- **Expected result:** Code rejected for not meeting threshold; total amount is not discounted.
- **Contribution:** B-false branch in the code-application decision; below-threshold data partition.
- **Detectable defects:** Threshold operator changed or condition B skipped.

This rationale lets readers understand why the test must exist and what would be lost if it were deleted.

## 7. Distinguishing Test Objective from Test Name and Execution Steps

A good test name helps identify behavior, but does not replace the rationale section. Likewise, execution steps describe how to run the test rather than explaining why the test needs to exist.

Example:

- Weak name: `test_discount_03`.
- Behavior-describing name: `test_rejects_discount_when_cart_is_below_minimum`.
- Rationale: "Verify condition B is mandatory by holding A, C, and D true and making only B false."
- Execution steps: "Create a 499,999 VND cart, log in with an active account, enter a valid code, and submit an apply request."

A complete test case needs all three: an understandable name, a testing rationale, and reproducible execution steps.

## 8. Choosing Minimal Yet Explainable Tests

When there are many conditions, combinations grow exponentially. Testing every combination is not always necessary. A test set can be chosen based on coverage criteria and risk, provided every retained test makes a clear contribution.

Common selection techniques:

- **Baseline case:** all conditions pass to verify acceptance behavior.
- **Varying one condition at a time:** hold other conditions stable and vary one condition to prove its effect.
- **Boundary values:** test immediately below, exactly at, and immediately above thresholds.
- **Decision tables:** cover every rule that produces a distinct action.
- **Pairwise or t-way:** cover interactions among parameters when justified.
- **Risk-based testing:** add cases for interactions with major consequences.
- **Bug regression:** retain tests reproducing past defects.

### 8.1. Every Test Should Have an Identifiable Contribution

A matrix can be built:

| Test ID | Requirement | Condition / Combination | Data Partition | Risk | Unique Contribution |
|---|---|---|---|---|---|
| TC-DISC-01 | REQ-DISC-01 | A,B,C,D all true | Valid domain | High | Proves application flow |
| TC-DISC-02 | REQ-ACC-01 | A false, B,C,D true | Locked account | High | Proves blocking by account status |
| TC-DISC-03 | REQ-DISC-02 | B false, A,C,D true | Below threshold | Medium | Proves cart value condition |
| TC-DISC-04 | REQ-DISC-03 | C false, A,B,D true | Expired code | High | Proves validity check |
| TC-DISC-05 | REQ-DISC-04 | D false, A,B,C true | Used code | High | Proves usage limit |

During review, point out which test proves which condition or rule. If two tests share the same logical inputs and same assertions, check whether they differ in channel, state, risk, or integration requirements.

### 8.2. Do Not Delete Tests Solely Due to Overlapping Coverage

Two tests can cover the same branch while still having reasons to stay separate:

- One test checks the API; the other checks the UI.
- One test verifies calculation results; the other verifies persisted state.
- One test uses ordinary valid data; the other reproduces a regression bug.
- One test verifies user permissions; the other verifies a business rule.
- One test runs at unit level; the other tests integration across a dependent service.

Partial coverage overlap does not mean duplicate objectives. Merge or delete only when tests genuinely offer no distinct contribution and removal does not lose needed evidence.

## 9. Using Traceability Matrices to Explain the Whole Test Suite

Explainability does not reside only inside individual tests. Teams must be able to see relationships from requirements to conditions, test cases, and execution evidence.

A traceability matrix may include:

| Requirement ID | Rule / Condition ID | Test Case | Outcome to Verify | Status |
|---|---|---|---|---|
| REQ-DISC-01 | RULE-DISC-01 | TC-DISC-01 | Discount applied accurately | Designed |
| REQ-ACC-01 | COND-A | TC-DISC-02 | Locked account rejected | Designed |
| REQ-DISC-02 | COND-B | TC-DISC-03 | Below threshold rejected | Designed |
| REQ-DISC-03 | COND-C | TC-DISC-04 | Expired code rejected | Designed |
| REQ-DISC-04 | COND-D | TC-DISC-05 | Already-used code rejected | Designed |
| REQ-DISC-05 | RULE-PRIORITY-01 | TC-DISC-06 | Correct priority reason returned | Designed |

In real projects, use existing requirement and rule IDs. Do not invent fake IDs and treat them as official links. One test can link to multiple requirements, but specify which assertion verifies each requirement.

### 9.1. Bidirectional Traceability

Bidirectional traceability means:

- From a requirement, you can locate the tests protecting that requirement.
- From a test, you can locate the requirement or risk explaining why it exists.

If a requirement has no tests, that is a gap needing evaluation. If a test has no recorded requirement, risk, regression defect, or technical objective, evaluate whether the test is truly needed.

Not every unit test has to map directly to a product requirement. A test may protect an internal invariant, component contract, or known technical defect. In such cases, record the appropriate justification type rather than leaving the rationale blank.

## 10. Identifying Duplicate Tests and Unjustified Tests

Duplicate tests are tests that contribute no additional required evidence for the chosen scope. Identification must rely on objectives, data, assertions, and execution context—not solely on names or line counts.

Warning signs to review:

- Two tests use the same data, same steps, and same assertions.
- Two tests have different names yet verify the exact same condition.
- A test has no associated Requirement ID, Rule ID, risk, or regression bug.
- Assertions check overly generic conditions without verifying behavior.
- The test always passes even when business results change.
- The test cannot construct the state or data it describes.
- No one can explain why the test is kept after requirements changed.

### 10.1. Questions Before Merging or Deleting a Test

Before removing a test, ask:

1. Does the test check a different channel or integration layer?
2. Does the test guard a specific regression bug?
3. Does the test check a different boundary value or state?
4. Do assertions verify a distinct side effect?
5. Is the test required for a coverage criterion or compliance requirement?
6. Would deleting the test lose easy-to-diagnose evidence?
7. Can the objective be preserved by another clearer, more stable test?

If there is no unique contribution, merge or remove according to test management processes. Update the traceability matrix and document the change rationale so others understand the decision.

### 10.2. An Unlinked Test Is Not Necessarily Useless

An exploratory test, technical test, or bug-reproduction test may lack a formal Requirement ID. That does not automatically mean the test should be deleted. Record the technical objective, risk, or defect ID and assign an owner. The issue is lack of explainability, not lacking one specific type of ID.

## 11. Explaining Tests During Requirement Changes

When requirements change, the test rationale helps determine which tests remain valid, which need updating, and which are no longer needed.

For example, the discount threshold changes from `500,000` to `600,000 VND`. Tests tied to condition B must be reviewed:

- The test at `499,999 VND` still tests below the threshold.
- The test at `500,000 VND` no longer tests the new boundary.
- A test at `600,000 VND` becomes the exact-boundary test.
- A test at `600,001 VND` checks above the threshold.
- The locked-account test can stay unchanged if objective A did not change.

If a test records only data without a rationale, someone editing it might mechanically shift all amounts and lose the original objective. Rationale enables accurate updates to impacted cases.

### 11.1. Reviewing When Logical Conditions Change

When an expression changes from:

\[
A \land B \land C
\]

to:

\[
A \land (B \lor C)
\]

test meanings also change. Previously, `B` false always made the decision false; after the change, `C` true can make the decision true even when `B` is false.

Review:

- Which tests checked `B` as mandatory under the old logic?
- Which tests check `C`?
- Are new combinations now permitted?
- Do old permitted combinations become rejected?
- Do messages or actions change?
- Which boundary and regression tests need updating?

Do not merely update the expected result of an old test without verifying whether its objective still fits.

## 12. Using Test Rationale to Assist Defect Analysis

When a test fails, rationale helps bound the investigation scope. If a test was written to prove "condition C false must block the decision", the defect may lie in code data, timing, validity evaluation, or check ordering.

A defect report can record:

- Test ID and Requirement ID.
- Condition or rule under test.
- Actual value of each condition.
- Expected decision and action.
- Actual decision and action.
- Evidence such as responses, states, or logs.
- Related tests sharing the same condition.
- Impact and risk level.

For example, TC-DISC-04 fails because an expired code is still applied. Rationale states the goal is verifying condition C. The team can focus on the time source, time zone, evaluation timestamp, and code-status data rather than investigating the entire discount calculation.

## 13. Choosing Appropriate Detail Level for Rationale

Test rationale must be sufficient for others to understand and maintain, without repeating the entire specification.

Three levels can be used:

| Level | When Appropriate | Content |
|---|---|---|
| Brief | Simple tests with obvious objectives | One sentence stating requirement and behavior |
| Medium | Multiple conditions or boundary values | Isolated condition, representative data, and detectable defects |
| Detailed | High risk, complex logic, or compliance testing | Rules, assumptions, coverage criteria, constraints, evidence, and links |

Brief rationale example: "Verify rejection when account is locked per REQ-ACC-01."

Medium rationale example: "Hold cart value, code, and usage history valid; only lock the account to prove condition A independently blocks code application."

Detailed rationale example may include priority order, fixture data, evaluation timestamps, and links to a financial risk.

## 14. Evaluating Rationale Quality

Each test can be reviewed with the following checklist:

- Does the rationale link to a requirement, rule, risk, or known defect?
- Is the logical condition under test explicitly named?
- Is it clear why the data was chosen?
- Are non-target conditions held stable?
- Does the expected result distinguish right behavior from wrong behavior?
- Can assertions catch the defects mentioned in the rationale?
- Does the test make a unique contribution compared to existing tests?
- If requirements change, can impacted tests be identified?
- Can someone else execute the test without asking the author its purpose?

A test has a clear rationale only when the rationale and actual content align. If the rationale says it checks condition B while the data makes both B and C false, the test fails to isolate the objective as described.

## 15. Process for Building an Explainable Test Suite

The following workflow can be applied:

1. **Read requirements:** identify behaviors, limits, and source rules.
2. **Decompose logic:** name conditions and decision expressions.
3. **Define criteria:** choose branch, condition, MC/DC, decision table, pairwise, or another appropriate level.
4. **Select baseline case:** verify flow when all required conditions pass.
5. **Vary deliberately:** isolate individual conditions or risky combinations.
6. **Choose data:** use equivalence classes, boundary values, and reproducible states.
7. **Write rationale:** state rule, objective, data rationale, and detectable defects.
8. **Write assertions:** verify decisions, actions, data, and needed responses.
9. **Trace:** link tests with requirements, conditions, rules, and risks.
10. **Review duplicates:** verify unique contributions before merging or removing.
11. **Execute:** record results and evidence.
12. **Maintain:** update rationale and links when requirements or logical expressions change.

### 15.1. Test Case Template with Rationale

| Field | Content |
|---|---|
| Test case ID | Unique identifier |
| Requirement ID | Source requirement |
| Rule / Condition ID | Business rule or logical condition |
| Objective | Behavior to verify |
| Test rationale | Why the test must exist |
| Preconditions | Initial states and permissions |
| Data | Concrete values and equivalence partition |
| Execution steps | Ordered actions |
| Expected result | Decision, actions, and states |
| Assertions | Properties verified |
| Coverage contribution | Branch, condition, combination, or boundary |
| Related risk / defect | Impact if behavior is wrong |
| Related tests | Complementary cases or shared rule |
| Evidence | Responses, records, logs, or execution results |

### 15.2. Complete Example

**TC-DISC-04 — Reject expired discount code**

- **Requirement ID:** REQ-DISC-03.
- **Condition ID:** COND-C.
- **Objective:** Verify expired codes are not applied.
- **Test rationale:** Validity condition C is mandatory. Hold account, cart value, and usage history passing to isolate C's effect.
- **Preconditions:** Active account; customer has not used the code; code-application API or UI is ready.
- **Data:** Cart 600,000 VND; code whose expiration time has passed according to the specified time source.
- **Execution steps:** Log in, create cart, enter code, and request application.
- **Expected result:** Code rejected as expired; no discount created; payment total unchanged.
- **Assertions:** Response indicates expired code; discount value equals 0; code status is not changed to used.
- **Coverage contribution:** Condition C false in decision `A AND B AND C AND D`.
- **Detectable defects:** Skipping expiration check, using wrong timestamp reference, or wrong comparison operator at expiration boundary.
- **Evidence:** Code expiration time, check timestamp, response, and payment total details.

## 16. Common Pitfalls

**Writing only test names without explaining objectives:** Readable names do not show which rule a test protects. Add a rationale tied to requirements or risks.

**Using "to increase coverage" as the sole reason:** Coverage is a technical contribution, not a business objective. Explain the behavior or condition the test needs to verify.

**Changing multiple conditions simultaneously while claiming to isolate one condition:** The test fails to prove the target condition is the cause. Hold other conditions stable or explicitly document an interaction-testing objective.

**Equating condition coverage with MC/DC:** The two criteria have different requirements. State the exact criterion and test pairs proving condition independence.

**Writing rationales that mismatch data:** The explanation claims to test one condition while the fixture makes multiple conditions false. Review consistency between objective and data.

**Deleting a test because it overlaps a branch:** The test might protect a different channel, assertion, state, or regression bug. Compare contributions before removing.

**Keeping outdated tests:** Requirements changed while rationale and data still reflect old rules. Review tests via traceability links.

**Writing assertions that cannot catch stated defects:** Rationale says it checks discount amount while the assertion checks only non-null response. Make assertions strong enough to distinguish right from wrong.

**Omitting assumptions and constraints:** A combination might be mistaken as infeasible or a priority order might be imposed beyond requirements. Record justifications and clarify ambiguities.

**Failing to update links when changing tests:** Tests are merged or deleted while matrices still reference old IDs. Maintain bidirectional traceability and accurate statuses.

## Conclusion

Explainability gives every test case a verifiable reason to exist. Designers need to link tests to requirements, logical conditions, representative data, expected results, and risks; pick combinations deliberately to prove conditions or decisions; and retain tests only when they contribute necessary evidence. When rationales align with data and assertions, teams can understand why tests exist, spot gaps, eliminate duplicates with justification, and update test suites accurately when business rules change.
