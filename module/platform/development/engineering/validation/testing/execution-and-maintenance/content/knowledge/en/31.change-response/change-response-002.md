# Distinguishing Fixing Broken Tests from Weakening Assertions to Turn the Pipeline Green

A red pipeline does not automatically mean the product is broken. A test may be using an outdated fixture, comparing formatting that is not part of the contract, relying on JSON property ordering, or checking an implementation detail that was refactored. However, a green pipeline achieved after removing assertions, widening tolerances, or changing expected values also does not prove the product is right. Both situations require investigation grounded in requirements, contracts, and execution evidence.

The distinction lies in the question: **is the test checking the wrong thing, or is the product failing to do what was committed?** Fixing a broken test makes the test accurately reflect the current contract and properly catch incorrect behavior. Weakening an assertion merely to turn the pipeline green reduces defect-detection capability without evidence that the contract changed or that the original assertion was invalid.

## 1. Two Types of Changes That Can Turn a Pipeline Green

When a test fails, there are two common directions of change:

- **Fixing a test defect:** the test setup, fixture, selector, parser, or assertion misrepresents the contract; it is corrected so the test verifies what it is supposed to verify.
- **Weakening the test:** deleting assertions, changing expected values to match actuals, arbitrarily widening tolerances, excluding tests from selection, or downgrading failures to warnings without justification.

A modified assertion can still be valid if the contract underwent an approved change. Conversely, an assertion whose syntax remains unchanged can still become weaker if input data is altered to dodge an error branch or if an important condition is dropped from setup.

| Change | Valid When | Warning Signs |
|---|---|---|
| Updating expected value | The requirement/API contract changed with a confirmed source. | Merely changing expected to match the actual output of a failing build. |
| Replacing assertion | The old assertion checked a non-contract detail or caused false positives. | Turning a precise check into a generic `not null`/`true`. |
| Increasing tolerance | Units, measurement error, and SLOs justify the new level with evidence. | Increasing it until the test passes without analyzing the distribution. |
| Removing assertion | That condition is no longer the test's responsibility or is verified at another appropriate gate. | Removing it because the assertion is catching a regression. |
| Changing fixture | The old fixture is no longer valid or fails to reproduce the intended precondition. | Changing inputs so they no longer trigger the error. |
| Skipping/quarantining test | There is a tracked defect, owner, scope, and expiry per policy. | Dropping the test from the pipeline to reduce failure counts. |

Do not judge a diff solely by an increase in passing tests. Evaluate whether the test still detects important incorrect behavior.

## 2. Classifying Failures Before Fixing

Before adjusting an assertion, determine which category the failure belongs to. A single failure may stem from multiple layers at once.

| Category | Symptoms | Evidence to Check |
|---|---|---|
| Product regression | Actual output violates the current requirement/contract. | Expected from spec, actual response/state, logs/traces, and source revision. |
| Test defect | Wrong setup, wrong assertion, wrong selector, or test does not check the intended contract. | Test design, fixtures, test history, and contract. |
| Contract change | Expected behavior changed intentionally. | Requirement/change request, API schema version, decision/approval. |
| Environment/infra failure | Test never reached the assertion or a dependency was unavailable. | Runner logs, environment health, timeout phase, deployment metadata. |
| Flaky behavior | Same conditions yield different outcomes across attempts. | Attempt history, seed, worker, concurrency, and traces. |
| Artifact/config mismatch | Test ran against the wrong build or a different config than expected. | Commit, build ID, image digest, config/feature flag revision. |

Do not modify an assertion before knowing which artifact and conditions the test ran under. If the environment ran stale code or the wrong fixture, changing the assertion will not solve the real problem.

### 2.1. Reproducing the Failure with the Same Version and Data

Record the test ID, run ID, attempt ID, source revision, artifact digest, environment, fixture/seed, and run command. Reproduce the test in isolation and then within the suite to determine whether the failure depends on ordering or concurrency.

If it cannot be reproduced, preserve the evidence and classify it as inconclusive; do not modify assertions based on a single passing rerun.

### 2.2. Identifying Which Assertion Actually Failed

Read the stack trace and report to pinpoint the failing assertion line, expected/actual values, parameters, and phase. If the failure occurred during setup or teardown, changing the expected value of a business assertion is the wrong direction.

### 2.3. Checking the Contract Before Concluding Expected Is Wrong

Expected values must come from an authoritative source: requirements, acceptance criteria, API schemas, domain rules, compatibility promises, or approved change decisions. The product's actual value is not a source from which to derive a new expectation.

## 3. Contract-Based Decision Workflow

A practical workflow can be executed in the following order:

1. Lock down the code version, artifact, and environment that produced the failure.
2. Reproduce the test with the same input/fixture and save expected/actual values.
3. Locate the contract the test protects, including version and confirmation source.
4. Check whether the test setup/assertion accurately expresses that contract.
5. If actual violates the contract, create/keep a product defect and fix the code.
6. If the test misrepresents the contract, fix the test with concrete rationale and evidence.
7. If the contract changed, update requirements/schemas/tests in a single traceable change.
8. Run the test on both the buggy and fixed versions if possible, then run the relevant regression scope.
9. Review the diff to confirm the test has not lost its ability to detect important defects.

```text
Test failure
     |
     v
Verify exact artifact, fixture, and environment
     |
     v
Read current contract/requirement
     |
     v
Does the test accurately represent the contract?
     |                         |
    Yes                        No
     |                         |
     v                         v
Does actual violate it?   Fix test defect with justification
  |          |                  |
 Yes         No                 v
  |          |             Verify new test
  v          v                  |
Fix product  Check infra,       |
& keep test  artifact, flaky,   |
  |          or contract        |
  +------------+----------------+
               |
               v
       Regression + review
               |
               v
       Evidence and gate result
```

This diagram guides investigation and does not replace expert review. If a contract is ambiguous, clarify it with the product/architecture owner before changing expected values.

## 4. Determining Whether an Assertion Checks Contract or Implementation Detail

A test can be overly strict if it checks how code operates rather than the committed result. During internal refactoring, such tests fail even when behavior does not change.

Example of checking JSON:

```java
assertEquals(
    "{\"id\":\"ord-1\",\"status\":\"CONFIRMED\"}",
    responseBody
);
```

If property ordering is not part of the API contract, verbatim string comparison couples the test to the serializer. You can parse the JSON and assert fields instead:

```java
JsonNode body = objectMapper.readTree(responseBody);

assertEquals("ord-1", body.path("id").asText());
assertEquals("CONFIRMED", body.path("status").asText());
```

This is a valid test fix when the contract requires those two fields and does not guarantee serialization order. If the contract requires canonical JSON or byte-for-byte signatures, verbatim comparison may be necessary; understand the contract before relaxing it.

### 4.1. Details Usually Not Part of the Contract

- JSON property ordering if the schema does not guarantee order.
- Private variable names or internal method decomposition.
- Collaborator call order when it is not observable behavior.
- Millisecond-exact timestamps when the contract only specifies a time window.
- Random IDs when only verifying that an ID is generated and unique.
- Collection element ordering if the API does not guarantee order.

### 4.2. Things Usually Part of the Contract to Preserve

- HTTP status, error codes, and published schema fields.
- Permission/authentication outcomes.
- Monetary amounts, currency, rounding rules, and financial invariants.
- Committed state transitions and side effects.
- Idempotency, retry semantics, and event ordering when specified.
- Approved SLO/latency thresholds.
- Backward compatibility with supported clients/versions.

Do not use the phrase "implementation detail" to ignore an actual system commitment.

## 5. Fixing Test Defects While Preserving Sensitivity

A genuine test defect must be fixed, but afterward the test must still fail when the protected behavior is broken.

### 5.1. Fixing Faulty Fixtures Instead of Arbitrarily Changing Expected Results

For example, a test checks an expired voucher, but the fixture accidentally creates a still-valid voucher because the test clock uses a different timezone. The right fix is to pin the clock or create an explicit expiry; do not change expected from `REJECTED` to `ACCEPTED` just to match the outcome.

### 5.2. Fixing Weak or Wrong-Type Assertions

If a test compares a string against a serialized enum with different casing per contract, parse the proper type/representation and assert the contract. Do not switch to `assertNotNull(result)` because the test would no longer confirm the state.

### 5.3. Fixing Selectors/Locators

A UI test might pick the wrong button when a page has two "Save" buttons. Use role/name and scope to the specific dialog/form. Do not change the assertion from "saved successfully" to "button is still visible" just to avoid failure.

### 5.4. Fixing Test Data and Setup

If a test depends on old records or shared IDs, create isolated per-invocation fixtures. Keep the business condition being tested intact; only remove non-deterministic dependencies.

### 5.5. Fixing Synchronization

If a test reads state before an async job finishes, wait for the terminal state using a condition wait with a deadline. Do not increase `sleep` or remove the assertion on the terminal state.

## 6. Relaxing Assertions: When Is It Valid vs. Weakening the Test?

Not every wider tolerance is wrong. An assertion might be using precision inappropriate for the contract or an uncommitted fixed value. However, any change that reduces sensitivity needs measurable justification and explicit review.

| Assertion Type | Valid Change | Concerning Change |
|---|---|---|
| Numeric tolerance | Derive tolerance from algorithm/unit precision and business requirements. | Increasing tolerance until the current actual value slips through. |
| Date/time | Compare within a defined window or use a fake clock. | Allowing wide deviations not grounded in requirements. |
| Collection | Stop checking order if the contract does not guarantee it. | Only checking non-empty when specific items are required. |
| JSON/API | Assert committed fields/schemas, drop formatting dependency. | Only asserting HTTP 200 or non-null body. |
| Performance | Use thresholds per SLO and controlled baselines. | Raising thresholds to hide latency regressions. |
| Exception | Assert error code/type per stable contract. | Catching generic `Exception` or dropping error category checks. |

### 6.1. Tolerances Must Have a Source

For floating-point or real numbers, tolerance must be based on:

- Value units and scale.
- Known numerical/measurement error.
- Precision promised by the contract.
- Production calculation and rounding behavior.
- Approved SLO/thresholds if it is a performance metric.

For example, `assertEquals(expected, actual, 0.01)` only makes sense if `0.01` is an acceptable domain error. Do not use the deviation observed in a single CI failure as the sole justification.

### 6.2. Do Not Replace Exact Assertions with Arbitrary Wide Ranges

If a fee must be 25.00, changing it to "greater than 0" is not fixing a test. If response time must be under 300 ms, changing it to under 2 seconds will hide regressions even if the pipeline turns green.

### 6.3. Do Not Turn Business Assertions into Existence Assertions

The following changes usually weaken a test severely:

```java
// Before: checks exact status
assertEquals(OrderStatus.CONFIRMED, order.status());

// After: only confirms object exists
assertNotNull(order);
```

```java
// Before: checks exact error code
assertEquals("INSUFFICIENT_FUNDS", response.errorCode());

// After: accepts any non-empty response
assertFalse(response.body().isBlank());
```

If an old assertion is wrong, replace it with another assertion that has equivalent or better contract coverage, and explain why.

## 7. Updating Expected Values When Requirements Truly Change

There are cases where the product changes behavior according to new requirements. In those cases, old tests must be updated; this is not weakening tests if the change is approved and the new test confirms the new contract.

For example, free shipping previously applied to orders from 500,000 VND; a new requirement lowers the threshold to 400,000 VND. A test at 450,000 VND needs its expected value updated from `PAID` to `FREE`, but the change must link to the requirement/change request and check the new boundary.

Required steps:

1. Identify the requirement/change request and approving owner.
2. Identify the version/effective date of the new contract.
3. Update expected values and test data per the new contract.
4. Add boundary cases just before and after the new threshold.
5. Check compatibility with old data/clients if still supported.
6. Update documentation/API schemas if needed.
7. Store links between the test, requirement, and change.

Do not use "business changed" as an explanation without an ID, owner, or evidence.

## 8. Verifying Whether the Test Still Catches Bugs

After fixing a test, confirm it remains sensitive to the bugs it was created to catch. Seeing the test pass on current code is not enough.

### 8.1. Reproducing Before and After

When possible, run the test on the defective version and the fixed version:

| Version | Expected Regression Test Result | Meaning |
|---|---|---|
| Defective version | FAIL on the exact assertion/contract | Test can detect the defect. |
| Fixed version | PASS | Fix resolves the reproduced scenario. |
| Fixed version, but fixture/assertion weakened | May falsely PASS | Need to check sensitivity and test mutation. |

If the defective version cannot be built/run, state the reason clearly and use other evidence such as recorded responses, fixture snapshots, or test contract review. Do not claim fail-before-fix was proven without running it.

### 8.2. Targeted Mutation Testing or Fault Injection

Mutation testing intentionally alters a piece of logic to see whether tests catch it. For example, changing `amount >= minimum` to `amount > minimum`, or removing the expired-voucher rejection branch. If the test still passes, the assertion/fixture may not cover that behavior.

It is not necessary to run full-repository mutation testing for every minor edit. You can use a representative mutation in critical logic or verify using a faulty fake implementation in a test fixture. The goal is to prove the test fails when the contract is violated.

### 8.3. Negative Controls

A negative control is an input or implementation known to require rejection. For example, an expired voucher must yield `VOUCHER_EXPIRED`; if a test accepts both valid and expired vouchers, it lacks sensitivity.

### 8.4. Do Not Rely Only on Line Coverage

Line coverage shows that code was executed, not that assertions verified the right result. A test may pass through an error branch without asserting the state or error code. Use branch/condition coverage and review assertions against the contract; mutation scores can supplement evidence of defect-detection ability.

## 9. Example: Overly Tight JSON Assertion vs. Weakened Assertion

An API contract promises to return `id`, `status`, and `total`. The contract does not specify JSON property order.

The original test compared the entire string:

```java
assertEquals(
    "{\"id\":\"ord-1\",\"status\":\"CONFIRMED\",\"total\":125.00}",
    responseBody
);
```

The serializer changed the order to `total`, `id`, `status`. The test fails even though the contract is still satisfied. A valid fix parses the JSON and checks each field:

```java
JsonNode body = objectMapper.readTree(responseBody);

assertAll(
    () -> assertEquals("ord-1", body.path("id").asText()),
    () -> assertEquals("CONFIRMED", body.path("status").asText()),
    () -> assertEquals(new BigDecimal("125.00"),
        body.path("total").decimalValue())
);
```

An invalid fix would be:

```java
assertNotNull(responseBody);
assertTrue(responseBody.contains("ord-1"));
```

The latter two assertions do not confirm `status` or `total`; an incorrect response could still pass.

## 10. Example: Performance Assertions and Tolerance

Suppose an endpoint's SLO is p95 not exceeding 300 ms under a specified workload. The test asserts 300 ms, but occasionally fails at 305 ms.

Do not immediately raise the threshold to 500 ms. First check:

- Is the test running the right workload/concurrency and warm-up?
- Is p95 computed from enough samples, or by averaging worker percentiles?
- Does the environment have noisy neighbors or resource throttling?
- Is the metric client end-to-end or server processing duration?
- Does the baseline share the same artifact, data shape, and environment class?
- Has the SLO undergone an approved change?

If the contract remains p95 less than or equal to 300 ms, an actual of 305 ms is a signal to investigate. If the test measurement is flawed (for instance, averaging per-shard p95s), fix the measurement to reflect the true aggregate p95. If the SLO was intentionally changed, update the threshold with the policy version and approval.

## 11. Example: Fixing Exception Assertions Without Masking Bugs

An old test checked:

```java
assertThrows(Exception.class,
    () -> paymentService.capture(paymentId));
```

This test could pass due to a `NullPointerException`, database error, or any business error. If the contract specifies that an already-captured payment cannot be captured again and must throw `PaymentAlreadyCapturedException`, the assertion should be specific:

```java
PaymentAlreadyCapturedException error = assertThrows(
    PaymentAlreadyCapturedException.class,
    () -> paymentService.capture(paymentId)
);

assertEquals("PAYMENT_ALREADY_CAPTURED", error.code());
```

This increases precision rather than weakening the test. If exception classes change across API versions while error codes are the stable contract, assert the error code/type at the appropriate boundary; ensure expected errors remain distinguishable from unexpected errors.

## 12. Reviewing Diffs: Look at Sensitivity, Not Just Line Counts

When reviewing a pull request that modifies tests, watch for changes that reduce detection capability:

- Assertions deleted or commented out.
- `assertEquals` changed to `assertTrue`, `assertNotNull`, or generic string checks.
- Expected values changed without a requirement/change reference.
- Numeric tolerances or timeouts increased significantly.
- Tests given `@Disabled`, skip tags, or excluded from suites.
- Fixtures changed to easier-to-pass data or data that no longer triggers error branches.
- Mocks/stubs added so faulty code is no longer called.
- Specific exceptions replaced with generic `Exception`/`Throwable`.
- Retries/quarantines making failures disappear from gates without owner/expiry.
- Test selection or CI commands changed so tests no longer run.

Not every diff in this list is wrong. They are signals requiring the author to explain the contract, evidence, and how sensitivity was verified afterward.

### 12.1. Requiring Rationale for Assertion Changes

Pull requests should state:

- What the old assertion checked.
- Why the old assertion was wrong or no longer suitable.
- What the new/current contract is and where its source is.
- What the new assertion checks.
- What negative controls prove invalid behavior is still caught.
- Which suites/gates were executed.

### 12.2. Separating Code Fixes and Test Expectation Changes When Needed

If both code and expected results change together, reviewers may struggle to distinguish a bug fix from adjusting criteria. When risk is high, split commits or PRs: one part clarifies the contract/tests, the other fixes the implementation. For small, low-risk changes, one PR is fine if the diff and rationale are clear.

## 13. Managing Skipped, Quarantined, or Retried Tests

When a test causes repeated pipeline failures, skipping or quarantining can be a temporary operational measure, but must not be treated as fixing an assertion.

A quarantine entry needs:

- Exact test ID/scope.
- Linked defect/issue and reason.
- Responsible owner.
- Start date and expiry/review date.
- Affected lanes/gates.
- How the test continues to be executed/observed if possible.
- Exit criteria to return to the blocking suite.

Reports must distinguish `FAILED`, `SKIPPED`, `NOT_RUN`, `QUARANTINED`, and `PASSED_AFTER_RETRY`. Do not count excluded tests as passing. Do not erase the first failing attempt when a retry passes.

### 13.1. Retries Do Not Fix Test Defects

Retries can provide evidence about flakiness or infrastructure errors, but do not turn a wrong assertion into a right one. Preserve first-attempt results and final resolution; track flaky rates with an explicit denominator.

### 13.2. Quarantine Is Not a Place for Weak Assertions

If an assertion is outdated due to a contract change, update the test per the approved change. If a test is flaky due to setup, fix the root cause or quarantine temporarily with an owner. Do not use quarantine to dodge a product regression that the assertion is catching.

## 14. Evidence to Store When Fixing Tests

An assertion change should have enough evidence for reviewers to reconstruct the decision:

- Test ID, run ID, attempt ID, and command/test selection.
- Source revision, build ID, artifact digest.
- Environment, runtime, configuration/feature flag revision.
- Requirement/API contract version and change reference.
- Expected/actual values before the fix.
- Assertion/fixture diff and rationale.
- Results on the defective baseline if available.
- Results on the fixed version and regression scope.
- Mutation/negative-control results if applicable.
- Failure/skip/retry history and evidence links.

Do not store secrets, tokens, or personal data in test reports. Use synthetic fixtures and traceable IDs per environment policy.

### 14.1. Validation Record Example

```yaml
change_id: TEST-1842
test_case_id: checkout.voucher.expired
source_revision: 8f1a2d7c4e...
artifact_digest: sha256:<full-digest>
contract:
  reference: checkout-voucher-rules-v4
  change_request: CR-921
assertion_change:
  before: compares serialized JSON string
  after: asserts status, error_code and amount fields
  reason: property ordering is not part of the API contract
verification:
  baseline_result: FAILS_ON_PROPERTY_ORDER_ONLY
  fixed_test_result: PASS
  negative_control: FAILS_WHEN_ERROR_CODE_IS_CHANGED
  regression_suite: PASS
review:
  owner: team-checkout
  approved_by: qa-reviewer
```

Values are illustrative. `baseline_result` must reflect what actually ran; if the baseline was not run, record `NOT_RUN` or `UNAVAILABLE` instead of guessing.

## 15. Diagnosing Why a Pipeline Remains Red After Fixing Tests

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Test still fails on the same assertion | Contract is still violated or expected value is still wrong. | Compare spec, actual output, fixtures, and artifact. |
| Test passes locally, fails in CI | Environment/config/concurrency differs. | Compare runtime, seed, dependencies, and resource metrics. |
| Test passes but no longer catches defects | Assertion was weakened or mocks bypass real code. | Negative control, mutation, or running on the defective version. |
| Many tests fail after serializer change | Tests rely on non-contract formatting. | Check schemas and field-level assertions. |
| Test disappears from report | Filter/tag/selection or manifest is wrong. | Reconcile planned and executed test lists. |
| Failure disappears after retry | Flaky test or infra instability. | Inspect first attempt, retry reason, and worker logs. |
| Expected changes repeatedly in a PR | Contract is not agreed upon or lacks an owner. | Request authoritative requirement and explicit decision. |
| Performance threshold raised but latency still degrades | Threshold was relaxed to mask a regression. | Compare SLO, baseline, and workload conditions. |
| Generic exception assertion still passes | Test catches an unrelated error. | Assert specific exception/error code. |

## 16. Anti-Patterns to Avoid

| Anti-Pattern | Consequence | Appropriate Practice |
|---|---|---|
| Changing expected to match actual just to pass | Legitimizes regressions. | Verify expected values from the contract. |
| Deleting assertions causing red builds | Loses defect-detection capability. | Fix setup/assertions to verify the intended behavior. |
| Replacing exact values with very wide ranges | Lets wrong results slip through. | Use domain/SLO-grounded tolerances. |
| Asserting only non-null response | Fails to verify content/contract. | Assert specific fields, states, and invariants. |
| Catching all exceptions | Hides unexpected errors. | Assert exception types/error codes. |
| Mocking away the logic under test | Test passes without running real code. | Mock out-of-scope boundaries, keep target logic real. |
| Skipping/quarantining without owner/expiry | Tests are forgotten and failures vanish from gates. | Registry with issue, owner, expiry, and health gate. |
| Increasing timeouts to dodge races | Slow tests that remain flaky. | Synchronize on conditions/events. |
| Retrying until pass and deleting history | Hides first failures. | Preserve attempt history and flaky signals. |
| Updating tests from verbal requirements | Lacks traceability. | Link change requests and approvals. |

## 17. Checklist: Fix the Test vs. Fix the Product

### Before Changing Assertions

- [ ] Source revision, artifact digest, and environment are confirmed.
- [ ] Failure is reproduced, or why it could not be reproduced is documented.
- [ ] The exact failing assertion/phase is identified.
- [ ] An authoritative contract/requirement is located.
- [ ] Classified as product regression, test defect, contract change, infra, or flaky.

### While Fixing Tests

- [ ] Fixture/setup triggers the exact scenario to verify.
- [ ] New assertion still verifies important behavior/errors/states.
- [ ] Tolerances/thresholds have measurement or SLO justification.
- [ ] Test is not dropped from selection and attempt history is preserved.
- [ ] Appropriate negative control/mutation/baseline evidence exists.
- [ ] Expected changes link to a change request/contract version.

### After Fixing

- [ ] Test ran on the right artifact.
- [ ] Appropriate regression scope ran.
- [ ] Failure reports show expected/actual values and test identity.
- [ ] Skips/quarantines/retries are reported separately.
- [ ] Reviewers understand why the change does not weaken the test.
- [ ] Evidence and decisions are stored and traceable.

## 18. Sustaining Assertion Quality in CI/CD

Put contracts and test expectations under version control; requirement changes must have a change reference and accountable reviewer. In pull requests, require rationale when deleting assertions, changing expected values, raising tolerances/timeouts, adding skips/quarantines, or altering test selection. For tests guarding high risk, consider negative controls or mutation tests on representative logic.

CI should display first-attempt and final results, skipped/not-run tests, retry counts, artifact identity, and contract/test revisions. Track metrics such as test reopen rate, flaky rate, number of deleted/modified assertions, overdue quarantined tests, and escaped defects. Metrics should be used to identify areas needing review, not turned into targets that push teams to dodge failures.

When a test fails, the team must be able to trace from the assertion to the contract, from the contract to input/fixtures, and from the test report to the exact artifact. If an assertion is wrong, fix it to measure the right behavior; if the product is wrong, fix the product and keep the assertion as a guardrail. A green pipeline only matters when evidence trustworthiness is preserved or improved.
