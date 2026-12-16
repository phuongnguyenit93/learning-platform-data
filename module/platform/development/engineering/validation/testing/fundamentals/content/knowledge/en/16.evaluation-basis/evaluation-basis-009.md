# False Error Signals and Real Defects Missed by Test Suites

> **Chapter: Evaluation Basis** · Module **VALIDATION_TESTING_FUNDAMENTALS**  
> A test suite can produce two kinds of wrong conclusions. A **false positive** occurs when a test reports failure even though actual behavior satisfies requirements; a **false negative** occurs when a test reports pass even though the product contains a defect or violates requirements. False positives waste team time investigating non-existent bugs and can delay good builds. False negatives create a false sense of security and let bugs escape to users. This lesson helps recognize signals, analyze root causes, triage outcomes, and strengthen oracles, data, assertions, environments, and coverage strategies.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish false positive, false negative, true positive, and true negative in test evaluation.
2. Explain why a failing test does not automatically prove a product defect, and a passing test does not prove absence of defects.
3. Identify root causes from flawed oracles, weak assertions, test data, environments, dependencies, timing, and test scope.
4. Classify a failing run as a product defect, test bug, environment issue, or inconclusive finding.
5. Investigate passing tests that may still miss defects by reviewing assertions, coverage, risks, and postconditions.
6. Use independent tests, boundary analysis, negative testing, mutation testing, and exploratory testing to uncover gaps.
7. Evaluate precision, recall, and false positive rate in context without treating metrics as absolute proof of quality.
8. Record results, causes, and corrective actions to increase test suite trustworthiness.

## 2. Two Kinds of Wrong Conclusions

A test run outputs results like pass or fail. To know whether that result accurately reflects product quality, compare against **ground truth**: active requirements, approved behavior, or verified defects.

- **False positive:** a test or tool flags an error/violation when the product actually satisfies requirements under test conditions.
- **False negative:** a test or tool reports no error/pass when the product actually has a defect or violates requirements.

These concepts describe conclusion quality against ground truth. They are not strictly synonymous with "test fail" and "test pass" in every situation:

- A test failing due to an unavailable environment may be **blocked**, lacking basis to be called a false positive.
- A passing test may verify only a small sliver of a requirement; untested aspects represent **missing evidence**, not automatically confirmed false negatives.
- Only with independent evidence showing the test's conclusion is wrong can you confidently classify a false positive or false negative.

### 2.1. Result Matrix

Suppose we evaluate a test or defect-detection tool across cases with known ground truth:

| Actual Ground Truth | Test Reports Defect / Fail | Test Reports No Defect / Pass |
| --- | --- | --- |
| Defect exists | **True positive (TP):** correctly detected | **False negative (FN):** missed defect |
| No defect exists | **False positive (FP):** false alarm | **True negative (TN):** rightly finds no defect in scope |

Examples:

- An access-control defect exists, and a security test catches it: TP.
- A defect exists yet the test checks only HTTP 200 without checking leaked data: FN.
- Product returns the right value yet the test uses a wrong expected result and fails: FP.
- Product satisfies requirements and the test properly verifies conditions in scope: TN.

In real software testing, ground truth is not always known upfront. A passing test counts as TN only for scenarios independently verified; you cannot generalize TN to the whole product.

### 2.2. Simple Example

Approved requirement: domestic orders with post-discount merchandise subtotal of 500,000 VND or more receive free standard shipping.

| Scenario | Product Behavior | Test Conclusion | Classification |
| --- | --- | --- | --- |
| Post-discount subtotal 500,000 VND, actual fee 0 VND | Meets requirement | Test fails because expected used 600,000 VND threshold | FP |
| Post-discount subtotal 500,000 VND, actual fee 30,000 VND | Violates requirement | Test checks only API returns 200 and passes | FN |
| Post-discount subtotal 500,000 VND, actual fee 30,000 VND | Violates requirement | Test verifies fee and fails | TP |
| Post-discount subtotal 450,000 VND, actual fee 30,000 VND | Meets requirement | Test properly verifies fee and passes | TN |

These classifications hold only once shipping zone, shipping method, order type, and exceptions are confirmed. If those conditions are unclear, clarify the oracle before labeling FP/FN.

## 3. Why Are False Positives Harmful?

False positives are often dismissed as "just false alarms," yet repeated occurrences cause major damage:

- Developers and testers waste time investigating non-existent bugs.
- Constantly red pipelines desensitize teams to alerts or lead them to disable tests.
- Good builds get delayed by a flawed oracle or test script.
- Feature owners lose trust in automated reports.
- When real bugs appear, teams struggle to spot genuine signals amid noise.
- Retrying flaky tests repeatedly can mask real stability issues.

For example, a test compares an entire JSON response assuming exact key ordering while the contract specifies no order. A valid response with reordered keys fails the test. If teams keep tweaking production code to "make tests green," they add unnecessary coupling to non-contractual details.

## 4. Why Are False Negatives Harmful?

False negatives are harder to spot because the test suite stays green:

- Defects escape to staging or production.
- Release decisions rely on pass reports lacking evidence for high risks.
- Assertions check too little—only status codes or surface messages.
- Test data never triggers faulty branches.
- Test doubles mask real dependency behavior.
- Measured coverage looks high without reflecting oracle or assertion quality.
- Tests lacking independence from implementation repeat shared wrong assumptions.

For instance, an order-creation test asserts only HTTP 201. The API might return 201 while saving a wrong total, skipping stock reservation, or creating duplicate payment records. Without verifying requirement postconditions, the test passes despite active defects.

False negatives are especially dangerous when consequences affect money, access control, personal data, safety, data integrity, or core operations. Severity depends on risk, not whether the test suite is green.

## 5. Common Causes of False Positives

### 5.1. Wrong Oracle or Expected Result

A very common cause:

- Test uses old requirements after policy changed.
- Test author assumes an unapproved business rule.
- Expected result uses wrong units, time zones, thresholds, or rounding rules.
- Reference data (golden data) is outdated.
- Test compares against a reference implementation carrying its own defect.

**Example:** policy sets free shipping at 500,000 VND after discount, yet the test still checks the 600,000 VND threshold from a prior version. The product works right at 500,000 VND yet the test fails.

### 5.2. Overly Strict or Non-Contractual Assertions

- Checking uncommitted JSON property ordering.
- Comparing timestamps down to milliseconds when system guarantees only second-level precision.
- Comparing exact message strings, punctuation, or whitespace when requirements specify only meaning.
- Asserting unspecified internal event ordering.
- Inspecting private implementation details rather than observable behavior.

When a contract does not require a detail, tests should not turn that detail into a pass/fail gate.

### 5.3. Incorrect Test Data or Preconditions

- Unreset fixtures feed stale data to subsequent tests.
- Test accounts expired or lack permissions.
- Test runner time zone differs from application environment.
- Parallel tests mutate shared test data.
- Seed data is incompatible with new schemas.

Here, tests fail due to invalid execution conditions. Check preconditions before blaming the product.

### 5.4. Timing, Synchronization, and Environment Dependencies

- Test sleeps a fixed short duration for asynchronous processing.
- Network or sandbox is temporarily unavailable.
- Test relies on real system clocks, schedulers, or external services.
- Data is eventually consistent within a valid window, yet the test asserts immediately.
- Runner load slows operations past assumed test timeouts.

A failure caused by an unavailable dependency should not be automatically labeled FP. First verify actual dependency status and committed SLAs.

### 5.5. Defects in Test Scripts or Frameworks

- UI locator selects the wrong element.
- Helper converts units inaccurately.
- Mock returns responses violating real contracts.
- Cleanup deletes data needed by another test.
- Assertion reads the wrong field or compares incompatible types.

Test code is software too and must be reviewed, tested, and maintained.

## 6. Common Causes of False Negatives

### 6.1. Weak Assertions or Checking the Wrong Observation Point

Example:

```python
# Weak assertion: only verifies request was accepted
assert response.status_code == 201
```

If requirements also stipulate the order must be persisted, stock reserved, and totals calculated accurately, this assertion is insufficient. The test passes even if business postconditions fail.

### 6.2. Missing Boundary Values and Negative Cases

Tests using only "clean" happy-path data commonly miss:

- Exact threshold values.
- Values immediately below and above thresholds.
- Empty, null, wrong-type, or out-of-range inputs.
- Unauthorized, locked, or expired accounts.
- Intermediate states, retries, and repeated operations.
- Large, duplicate, missing, or oddly ordered data.

If a bug exists only at a boundary never supplied by tests, passing tests provide little evidence for that branch.

### 6.3. Test Doubles Masking Integration Bugs

Mocks may return tidy responses real external systems never emit, or use outdated schemas. Unit/component tests pass while integration against real dependencies fails.

For example, a mocked Payment Gateway always returns SUCCESS, whereas the real gateway can return PENDING, duplicate callbacks, or timeouts. Without testing those states, payment-handling defects escape.

### 6.4. Missing Postconditions and Side Effects

Tests check only the response without verifying:

- Was the record persisted accurately?
- Were duplicate transactions created?
- Do balances/inventory hold invariants?
- Were events or notifications emitted properly?
- Are permissions and audit logs accurate?
- Is final state consistent across components?

This is a frequent source of false negatives in APIs and distributed systems.

### 6.5. Coverage Does Not Guarantee Quality

A suite with high line coverage can still miss defects if:

- Assertions fail to verify meaningful values.
- Expected results derive from the same flawed production logic.
- Only happy paths execute.
- Errors, permissions, states, and boundaries go untested.
- Tests omit component interactions or realistic configurations.

Coverage measures only the code elements defined by the tool. It says nothing on its own about oracle correctness or defect sensitivity.

### 6.6. Disabled or Unexecuted Tests

Tests skipped, quarantined, excluded from pipelines, or disabled due to wrong conditions generate zero pass evidence. If reports aggregate only executed tests while hiding unexecuted counts, readers overestimate tested scope.

## 7. Distinguishing False Positives from Test Bugs, Environment Issues, and Product Defects

Not every failing test is a false positive. Classify using evidence:

| Observation | Likely Cause to Investigate | Verification Method |
| --- | --- | --- |
| Actual violates clear requirement and reproduces reliably | Product defect (true positive) | Re-run with defined data/environment; inspect logs and postconditions |
| Actual meets requirement yet test fails | False positive | Check oracle, expected result, assertions, and contract |
| Test fails because runner cannot reach DB or sandbox | Blocked / environment issue | Check health, connectivity, credentials, and dependencies |
| Test script crashes before sending request | Test automation bug | Inspect stack trace, helpers, dependencies, and framework version |
| Same build/conditions yield pass sometimes and fail others | Flaky test or race condition | Log every run; inspect timing, shared data, and concurrency |
| Test passes yet defect reproduces independently | False negative | Identify which assertion, coverage, or fixture missed the defect |

### 7.1. Triage Workflow for a Failing Test

1. **Verify run identity:** build, commit, environment, test suite, and timestamp.
2. **Check expected and oracle:** which requirement source, version, and conditions apply?
3. **Verify preconditions:** are data, permissions, feature flags, config, and dependencies right?
4. **Inspect actual and evidence:** request/response, logs, traces, DB state, screenshots, or video.
5. **Reproduce under control:** isolated data, identical build, identical conditions.
6. **Inspect test code:** locators, fixtures, mocks, timeouts, cleanup, and assertions.
7. **Classify:** product defect, false positive, test bug, environment error, flaky, or inconclusive.
8. **Record decision:** owner, impact, next steps, and re-verification criteria.

Never modify production code just to turn tests green before confirming the test enforces a valid rule. Likewise, never change expected results to match actual without an authorized requirement update.

### 7.2. When Root Cause Cannot Yet Be Classified

If cause remains unclear:

- Keep status **investigating/blocked** per convention.
- Preserve evidence and attempted conditions.
- Do not label FP merely because it did not reproduce once.
- Do not close a defect solely because one retry passed.
- Continue unaffected independent tests if environment permits.

## 8. False Positive Example: Outdated Oracle Triggers False Alarm

Approved requirement: eligible orders get free standard shipping when post-discount subtotal is 500,000 VND or more.

Implementation:

```python
def shipping_fee(total_after_discount: int) -> int:
    if total_after_discount >= 500_000:
        return 0
    return 30_000
```

Old test:

```python
def test_free_shipping_threshold():
    # Wrong: test uses old 600,000 VND threshold
    assert shipping_fee(500_000) == 30_000
```

The test fails because its expected result is no longer right. This is a false positive if other requirement conditions hold.

**How to handle:**

1. Locate active policy source and version.
2. Confirm the 500,000 VND threshold, post-discount calculation basis, and delivery scope.
3. Update test basis and expected results per authorized decision.
4. Add boundary checks for 499,999, 500,000, and 500,001 VND.
5. Review other tests still using the old threshold.

Updated tests must reflect policy, not merely force green outcomes.

## 9. False Negative Example: Assertions Miss Postconditions

Requirement: upon successful order creation, the system must persist the order with accurate total and reserve stock before transitioning to CONFIRMED.

Weak test:

```python
def test_create_order(client):
    response = client.post(
        "/orders",
        json={"product_id": "P-100", "quantity": 2},
    )
    assert response.status_code == 201
```

This test can pass even if:

- Total amount is miscalculated.
- Order is never saved.
- No inventory reservation occurs.
- Status becomes CONFIRMED before reserving stock.
- Retrying the request creates duplicate orders.

Stronger test (illustrative; repositories and fixtures are hypothetical):

```python
def test_create_order_persists_consistent_order(
    client, order_repository, inventory_repository
):
    response = client.post(
        "/orders",
        json={"product_id": "P-100", "quantity": 2},
        headers={"Idempotency-Key": "smoke-order-001"},
    )

    assert response.status_code == 201
    payload = response.json()
    order_id = payload["order_id"]

    saved_order = order_repository.get(order_id)
    assert saved_order is not None
    assert saved_order.total_amount == 200_000
    assert saved_order.status == "CONFIRMED"
    assert inventory_repository.reserved_quantity("P-100") == 2
```

These assertions supply deeper evidence for several postconditions. Still, the test needs:

- Independent oracle for the 100,000 VND unit price and 200,000 VND total.
- Explicit initial stock, states, and reservation policy.
- Verification that retries create no duplicate orders if required.
- Appropriate integration or system tests checking transactions and real interactions.

Never mistake a stronger test for an exhaustive test. Tie each assertion to a specific claim.

## 10. Flaky Tests: Unstable Signals Needing Separate Analysis

A **flaky test** yields different outcomes across runs despite unchanged product code and supposedly identical conditions. Flakiness can trigger false positives (spurious fails) or mask real defects, depending on cause and team response.

Common causes:

- Time dependencies or fixed sleeps.
- Parallel tests sharing mutable data.
- Race conditions in test runners or product code.
- Uncontrolled execution order.
- Unstable networks, sandboxes, or external services.
- Unseeded or unlogged random data.
- Incomplete cleanup.

### 10.1. Distinguishing Flaky Tests from Intermittent Product Defects

A product bug may appear only under load, contention, or rare event interleaving. Failure to reproduce every time does not prove a test is merely flaky.

To distinguish:

1. Save seed, timestamp, request ID, trace, and data.
2. Re-run with identical build and conditions without changing multiple variables at once.
3. Inspect test runner, shared data, and dependencies.
4. Vary concurrency or freeze clocks where appropriate.
5. Determine whether failure violates a requirement under valid conditions.

If a product race condition is a real risk, never "fix" it merely by serializing tests. Verify whether the product preserves invariants under concurrent requests as required.

### 10.2. Managing Retries

Retries help isolate transient glitches, provided:

- Retries are bounded, never infinite.
- Passing retries never erase logs of initial failures.
- Retry counts, timestamps, and causes are recorded.
- Flaky rates are tracked per suite/test.
- Sources of instability are investigated and fixed.

A test passing on retry still requires reporting if the initial failure was meaningful. If failure stems from an out-of-scope dependency, log blocked/environment issue per convention instead of calling the product fully passing.

## 11. How to Reduce False Positives

### 11.1. Strengthen Oracles

- Use active requirement sources with clear IDs and versions.
- Confirm rules with authorized owners.
- Clarify units, boundaries, timing, rounding, and exceptions.
- Never use actual behavior or production code as the sole oracle.
- Review independent reference data.

### 11.2. Right-Size Assertions

- Verify contracts and committed behaviors.
- Avoid asserting non-contractual internal details.
- Apply tolerances for variable metrics when criteria permit.
- Handle async flows with SLA-based polling/timeouts rather than arbitrary sleeps.
- Verify preconditions before evaluating actuals.

### 11.3. Improve Test Stability

- Isolate data per test or test run.
- Ensure safe cleanup even when tests fail.
- Isolate dependencies unrelated to the test objective.
- Control clocks, random seeds, and fixtures where suitable.
- Preserve logs and traces for investigation.
- Review helpers, mocks, and test frameworks like production code.

## 12. How to Reduce False Negatives

### 12.1. Raise Assertion Quality

Instead of checking only "request succeeded," verify key postconditions:

- Data persisted accurately.
- Final state is right.
- Side effects stay within policy.
- Access controls are enforced.
- No duplicate records or transactions exist.
- Events/notifications fire properly when required.

Not every test must inspect every DB column. Pick reliable observation points matched to each risk.

### 12.2. Expand High-Risk Data and Paths

- Boundary value analysis: below, at, and above thresholds.
- Equivalence partitioning: representative valid/invalid classes.
- Negative testing: missing permissions, bad data, disallowed states.
- State transition testing: valid states and forbidden transitions.
- Concurrency testing: simultaneous requests hitting shared resources.
- Retry/idempotency testing: repeated requests or callbacks.
- Exploratory testing: uncover unmodeled assumptions and flows.

### 12.3. Use Multiple Independent Evidence Sources

- Unit tests for logic.
- Integration/contract tests for boundaries.
- System tests for cross-application flows.
- Acceptance tests for user goals.
- Static analysis, security scans, and reviews where fitting.
- Post-release monitoring/telemetry to catch behaviors outside test environments.

Independent sources reduce the chance all tests repeat one shared flawed assumption. However, multiple tests sharing identical fixtures, oracles, or reference implementations are not truly independent.

## 13. Mutation Testing and Measuring Test Sensitivity

**Mutation testing** introduces intentional small code modifications (mutants)—such as flipping operators, dropping conditions, or altering return values—and checks whether the test suite detects them.

Example implementation:

```python
def is_free_shipping(total: int) -> bool:
    return total >= 500_000
```

A mutant might change greater-than-or-equal to strictly greater-than:

```python
def is_free_shipping_mutant(total: int) -> bool:
    return total > 500_000
```

If tests include exact 500,000 VND with a proper expected result, the mutant should be caught. If every test still passes, the suite likely misses a critical boundary.

### 13.1. Mutation Score

A common metric:

\[
\text{Mutation Score} =
\frac{\text{Killed Mutants}}{\text{Evaluable Mutants}}
\times 100\%
\]

A mutant is **killed** when tests detect differing behavior; a mutant **survived** when the suite misses it. **Equivalent mutants** (changes leaving observable behavior identical) or unrunnable mutants may occur; classify them separately rather than counting them naively as missed defects.

Mutation testing evaluates test sensitivity to simulated bugs. It does not prove all defects are found and never replaces requirement reviews, integration testing, or risk analysis.

## 14. Measuring False Positives and False Negatives

Given an independently ground-truth-labeled benchmark set, several metrics can be computed:

| Metric | Formula | Meaning |
| --- | --- | --- |
| **Precision** | TP / (TP + FP) | Proportion of alerts that are true defects |
| **Recall / Sensitivity** | TP / (TP + FN) | Proportion of known defects detected |
| **False positive rate (FPR)** | FP / (FP + TN) | Proportion of defect-free cases falsely flagged |
| **False negative rate (FNR)** | FN / (TP + FN) | Proportion of known defects missed |

Example: a scanning tool yields TP=72, FP=18, FN=8, TN=102:

- Precision = 72 / (72 + 18) = 80%.
- Recall = 72 / (72 + 8) = 90%.
- FPR = 18 / (18 + 102) = 15%.
- FNR = 8 / (72 + 8) = 10%.

Numbers are meaningful only when datasets and reference labels are trustworthy. In real projects, total hidden defects are unknown, making absolute recall hard to compute. Confirmed defects, benchmarks, or mutation testing can inform evaluation, provided limits are stated.

### 14.1. Why Accuracy Can Mislead

When most cases are defect-free, a tool always reporting "no defects" achieves high accuracy yet zero recall. In 1,000 cases with 10 defects, missing all 10 still scores 990 right out of 1,000.

Therefore:

- Use precision to assess alert quality.
- Use recall to assess detection across known defects.
- Weigh FPR/FNR alongside severity and investigation cost.
- Never optimize one metric if it inflates critical risk elsewhere.

### 14.2. Avoid Applying Classification Metrics Mechanically to All Tests

Ordinary test suites rarely have crisp TP/FP/TN/FN labels. Classification metrics fit scanners, classifiers, benchmarks, or independently verified case sets better. For product test suites, combine:

- Coverage across requirements, risks, and branches.
- Defect escape and defect detection by phase.
- Flaky and false-alarm rates.
- Mutation score where appropriate.
- Oracle and assertion quality via review.
- Unproven risks lacking evidence.

## 15. Process for Improving a Suite Plagued by False Alarms or Missed Bugs

### Step 1 — Gather Signals

Aggregate failing tests, flaky tests, production defects, user-reported bugs, skipped tests, and uncovered areas. Tie each signal to build, environment, requirement, and impact.

### Step 2 — Classify by Root Cause

Group issues into:

- Unclear or wrong-version oracle/requirement.
- Weak assertion/test design.
- Buggy test code/framework.
- Data/environment/dependency issues.
- Timing/concurrency/flakiness.
- Missing tests at appropriate level or type.
- Confirmed product defect.

### Step 3 — Prioritize by Risk

Prioritize fixing:

- High-consequence false negatives: security, money, data, permissions, and core states.
- False positives blocking pipelines or drowning critical alerts.
- Flaky tests on release paths.
- Gaps in high-frequency or high-impact flows.

### Step 4 — Fix Root Causes

Do not merely add retries or adjust expected results to go green. Fix the oracle, test data, assertions, fixtures, dependencies, or product matching the identified root cause.

### Step 5 — Add Purposeful Regression Tests

Once real defects are confirmed, add reproduction tests at the lowest level able to detect reliably, plus higher-level tests if bugs involve boundaries, integration, or user flows.

### Step 6 — Re-Evaluate

Run the suite on a defined build and environment; review false alarms, missed benchmark bugs, mutation survivors, flaky rates, and risk coverage. Document remaining limits.

## 16. Integrated Triage Example

A pipeline has three tests:

| Test | Outcome | Investigation Finding |
| --- | --- | --- |
| T-01: shipping fee at threshold | Fail | Expected used old policy; product matches new requirement — false positive |
| T-02: create order | Pass | Checked only HTTP 201; order wasn't actually persisted — false negative |
| T-03: confirmation email | Sometimes pass, sometimes fail | Test asserted immediately after emitting event; async delivery within SLA allowed — test must wait per oracle; currently flaky/false alarm |

Actions:

1. T-01: update test basis and expected after confirming policy version; add boundary tests.
2. T-02: add assertions for order record, total, state, and stock impact per requirements; add integration/system tests if needed.
3. T-03: confirm SLA, check emitted event and delivery state; use timeout polling; keep logs of every failure and investigate if SLA is breached.

Do not lump all three into "test automation is unstable." Each has a distinct cause and remedy.

## 17. Practice Exercises and Reference Answers

### Exercise 1 — Classifying FP vs. FN

Requirement: locked accounts cannot log in. Test fails when locked account receives HTTP 401 because the test expected HTTP 200.

**Question:** Is this FP or a defect?

**Suggested answer:** If requirements/contract confirm locked accounts must be rejected, the product works right; the test used a wrong expected result, making this a false positive. Verify contract and error message compliance before concluding.

### Exercise 2 — Passing Test Missing Postconditions

An order-creation test asserts only HTTP 201. Later, orders are found with wrong totals.

**Question:** Why did the test pass? Which oracles/assertions are needed?

**Suggested answer:** The test checked only status code, ignoring payload and persisted data. Add total formula oracle, independent expected values, response and persisted order checks, plus discount/tax/fee boundaries if applicable.

### Exercise 3 — Distinguishing Environment Errors

A login smoke test fails because the identity provider sandbox is unreachable.

**Question:** Should a defect be filed against login right away?

**Suggested answer:** Insufficient basis. Check sandbox health/connectivity, logs, and reproducibility once dependency recovers. Record blocked or environment issue per process; if failure persists with dependency healthy, investigate the product.

### Exercise 4 — Spotting Implementation-Dependent Oracles

A total-calculation test calls the production function to generate expected, then compares against actual.

**Question:** What is the risk?

**Suggested answer:** If production is buggy, expected repeats the same bug, causing false negatives. Use independent golden data, reviewed formulas, or a separate reference model.

### Exercise 5 — Selecting Boundary Data

Free shipping applies from 500,000 VND upward.

**Question:** Which inputs detect using strictly greater-than instead of greater-than-or-equal?

**Suggested answer:** 499,999, 500,000, and 500,001 VND. The exact threshold case is crucial to distinguish the two operators.

### Exercise 6 — Investigating Flaky Tests

A test verifying confirmation emails sometimes passes and sometimes fails on the same build. Emails usually arrive in 2–5 seconds.

**Question:** How should it be fixed?

**Suggested answer:** Confirm SLA and time oracle, observe events/queues, use SLA-bounded polling with timeout, check duplicates, and preserve traces. Avoid short fixed sleeps or infinite retries. If emails breach SLA, that may be a real defect.

### Exercise 7 — Evaluating Coverage

A test suite has 98% line coverage yet lacks tests for access permissions and duplicate payment callbacks.

**Question:** Can you conclude false negative risk is low?

**Suggested answer:** No. Line coverage does not verify permission enforcement or idempotency. Add risk-based tests, stronger assertions/postconditions, and appropriate integration/system tests.

### Exercise 8 — Reading a Confusion Matrix

A scanner on a benchmark scores TP=40, FP=10, FN=20, TN=130.

**Question:** Calculate precision, recall, and FNR.

**Suggested answer:**

- Precision = 40 / (40 + 10) = 80%.
- Recall = 40 / (40 + 20) ≈ 66.7%.
- FNR = 20 / (40 + 20) ≈ 33.3%.

The scanner has solid alert accuracy yet still misses roughly one-third of benchmark defects. Check severity of missed defects and benchmark representativeness.

## 18. Checklist for Assessing Test Suite Reliability

### Against False Positives

- [ ] Oracles have clear sources, versions, and approvers.
- [ ] Expected results match conditions, units, thresholds, timing, and exceptions.
- [ ] Assertions avoid checking non-contractual details.
- [ ] Data, permissions, environment, and dependencies are ready.
- [ ] Test scripts, fixtures, mocks, and cleanup are reviewed.
- [ ] Failing tests are reproduced under control before logging defects.

### Against False Negatives

- [ ] Assertions verify key behaviors and postconditions, not just status codes.
- [ ] Boundary data, negative cases, states, and permissions are included.
- [ ] Critical integration boundaries have suitable tests.
- [ ] Test doubles/mocks do not hide out-of-scope risks.
- [ ] Invariants, retries, idempotency, and concurrency are tested where relevant.
- [ ] Coverage is interpreted alongside oracle, assertion, and risk quality.
- [ ] Known defects are preserved as regression tests.
- [ ] Skipped/blocked/not-run tests are reported separately, not counted as passes.

### Across the Full Suite

- [ ] Every test has a clear purpose and rationale.
- [ ] Results are tied to build, environment, data, and timestamp.
- [ ] Flaky tests are tracked and root causes investigated.
- [ ] Mutation testing or sensitivity checks are applied where suitable.
- [ ] False alarms and escaped defects are reviewed periodically.
- [ ] Unproven risks lacking evidence are clearly disclosed in reports.

---

## Key Takeaways

**False positives** occur when tests report failure while the product meets requirements; **false negatives** occur when tests pass despite existing defects. False positives often stem from flawed oracles, overly strict assertions, wrong data or environments, buggy test code, and unstable timing. False negatives often stem from weak assertions, missing boundaries/negative cases, mocks hiding integration failures, omitted postconditions, or misreading coverage. Failing tests require triage before logging defects; passing tests prove only what their oracles and assertions actually verify. Rely on independent authoritative sources, test by risk, check postconditions, retain evidence, investigate flaky tests, and assess suite sensitivity. The goal is not piling up green tests, but **reducing false alarms and increasing detection of meaningful defects**.
