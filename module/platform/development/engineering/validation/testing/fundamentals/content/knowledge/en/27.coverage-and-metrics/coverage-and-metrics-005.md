# Pass Rate and Limitations When Interpreting Results

> **Chapter: Coverage and Metrics** · Module **VALIDATION_TESTING_FUNDAMENTALS**  
> Test pass rate is commonly used to track regression, evaluate builds, and support release decisions. However, a number like “95% pass” is meaningful only when you know what is in the denominator, which tests actually executed, which tests were blocked, how retries were handled, and what risk scope was checked. A high rate does not prove the product has few defects; a low rate does not always mean the product is poor if most tests could not run due to the environment. This lesson explains how to calculate and present pass rates properly, distinguish result statuses, interpret trends, and recognize metric limitations to avoid wrong conclusions.

## 1. Learning Objectives

After this lesson, learners can:

1. Define pass rate and identify the correct numerator and denominator.
2. Distinguish pass rate, execution rate, completion rate, failure rate, and flaky rate.
3. Handle pass, fail, blocked, not run, skipped, and inconclusive statuses separately.
4. Explain the impact of retries, reruns, duplicate tests, and parameterized cases on metrics.
5. Calculate rates by test case, test execution, build, suite, and risk group.
6. Read results alongside test scope, coverage, severity, environment, and timing.
7. Recognize limitations such as small samples, sampling bias, weak tests, wrong oracles, and untested risks.
8. Present metrics honestly, with context and traceability.
9. Use pass rate as a quality-management signal rather than turning it into sole proof for release.

## 2. What Is Pass Rate?

**Pass rate** is the proportion of test cases evaluated as passing within a defined execution set.

A common calculation considering only cases with a pass or fail outcome:

\[
\text{Pass Rate} =
\frac{\text{Passed}}{\text{Passed}+\text{Failed}}\times 100\%
\]

The denominator here is the number of cases with a conclusive result. `blocked`, `not run`, or `inconclusive` cases are reported separately and not automatically counted as pass or fail.

Example: out of 100 executed cases with conclusive verdicts, 92 pass and 8 fail:

\[
\text{Pass Rate} = \frac{92}{92+8}\times 100\%=92\%
\]

The accurate conclusion is: “92% of the 100 executed, conclusive cases passed.” Do not phrase it as “92% of the whole product works properly” or “92% of requirements are satisfied.”

### 2.1. Why Must the Denominator Be Published?

Two teams can report the same 90% pass while having very different completion levels:

- Team A: 90 pass, 10 fail, 0 blocked, 0 not run.
- Team B: 9 pass, 1 fail, 70 blocked, 20 not run.

Both have a 90% pass rate on conclusive cases, yet Team B has executed only 10% of its plan. Looking only at pass rate obscures the bulk of untested scope.

Therefore, when reporting pass rate, always include counts of pass, fail, blocked, not run, and the total planned scope.

## 3. Distinguishing Result Statuses

Before calculating metrics, the team must agree on how results are categorized.

| Status | Meaning | How to handle in reports |
| --- | --- | --- |
| **Pass** | Actual result meets expected result within test scope | Pass rate numerator |
| **Fail** | Verified deviation from oracle/criteria | Failure rate numerator; needs triage |
| **Blocked** | Cannot execute or conclude because precondition/dependency is unavailable | Report separately; do not count as pass |
| **Not run** | Not yet executed in current run/scope | Report separately; do not count as pass |
| **Skipped** | Intentionally omitted by rule/configuration | State reason and scope; do not fold silently into pass |
| **Inconclusive** | Executed, but evidence/oracle is insufficient to conclude | Report separately and state what needs clarification |
| **Aborted** | Stopped mid-way, e.g., run cancelled or runner disconnected | Report separately or classify per agreed convention |

Never alter statuses to make metrics look better. For instance, a test failing due to a product defect must not be marked blocked simply because the bug is hard to fix; a test blocked by a down sandbox should not be counted as a product failure.

### 3.1. Distinguishing Test Case and Test Execution

- **Test case:** a test design with objective, conditions, data, and expected result.
- **Test execution:** a single run of a test case on a specific build/environment/data set.

One test case can run multiple times:

- Failing first, passing on a retry.
- Running across multiple browsers or configurations.
- Running across multiple builds.
- Running across multiple data rows in a parameterized test.

Counting every execution as an independent test case skews metrics. Reports must specify whether they count unique test cases or executions.

## 4. Common Ratios and Formulas

No single ratio answers every question. Pick metrics matching the management question.

### 4.1. Pass Rate on Conclusive Cases

\[
\text{Pass Rate} =
\frac{P}{P+F}\times 100\%
\]

Where P is passed cases and F is failed cases. This metric shows the pass ratio among executed cases with a pass/fail verdict; it does not reflect unexecuted items.

### 4.2. Failure Rate on Conclusive Cases

\[
\text{Failure Rate} =
\frac{F}{P+F}\times 100\%
\]

With only pass/fail outcomes and the same denominator, pass rate plus failure rate equals 100%. Failure rate is a signal requiring triage, not automatically meaning all failures are product defects. There may be test bugs or config issues, which must be classified using evidence.

### 4.3. Execution Rate

One useful definition:

\[
\text{Execution Rate} =
\frac{\text{Number of tests started execution}}{\text{Total planned tests}}\times 100\%
\]

This metric indicates how far the plan has entered execution. The team must define whether tests skipped before starting count as started.

### 4.4. Completion Rate

Completion can be defined as the proportion of planned tests that reached a conclusive verdict:

\[
\text{Completion Rate} =
\frac{P+F}{N_{\text{planned}}}\times 100\%
\]

Another definition may be used per organizational process, such as treating blocked as handled. If so, state it explicitly. Never use the same name for two different formulas without explanation.

### 4.5. Planned Pass Share

Sometimes teams want to know how much of the entire plan passed:

\[
\text{Planned Pass Share} =
\frac{P}{N_{\text{planned}}}\times 100\%
\]

This is not the pass rate on conclusive cases. It drops when many tests are not run or blocked. Name it clearly so readers are not misled.

### 4.6. Combined Example

A plan has 120 test cases:

| Status | Count |
| --- | ---: |
| Pass | 90 |
| Fail | 10 |
| Blocked | 8 |
| Not run | 12 |
| **Total planned** | **120** |

From this:

- Pass rate on conclusive results: \(90/(90+10)=90\%\).
- Failure rate on conclusive results: \(10/(90+10)=10\%\).
- Completion rate per P+F: \(100/120\approx83.3\%\).
- Planned pass share: \(90/120=75\%\).
- Blocked share: \(8/120\approx6.7\%\).
- Not-run share: \(12/120=10\%\).

A good report presents the full distribution, not only the 90% figure.

## 5. Choosing Counting Units and Measurement Scope

Metrics are meaningful only when measurement scope is clear.

### 5.1. By Unique Test Case

Each test case counts once within a scope, regardless of retries. Define how the final result is determined:

- First-attempt result: outcome of the initial run.
- Final result: outcome after the defined retry policy.
- Latest result: outcome of the most recent run.

Do not mix these three rules in the same dashboard.

### 5.2. By Test Execution

Each run counts as one execution. This helps track stability across runs, retry impact, flaky behavior, and comparisons across environments or browsers.

A test case run 10 times must not be interpreted as 10 independent test cases when reporting requirement scope.

### 5.3. By Build, Suite, or Release

Record clearly:

- Build/commit or release.
- Test suite and version.
- Environment.
- Browser/device if applicable.
- Execution time window.
- Trigger used to select the test set.

Do not compare two builds if suites, environments, or test-selection criteria changed without noting adjustments.

### 5.4. Parameterized and Data-Driven Tests

One test function can run across multiple datasets. For instance, one test checks shipping fees for three values: below, at, and above threshold.

The team must decide how to report:

- Count one test definition.
- Count three test instances/executions.
- Report both: one definition, three data cases.

For risk-based coverage, three data cases may yield distinct evidence and should not be collapsed into one number that hides details.

## 6. How Do Retries, Reruns, and Flaky Tests Affect Results?

Retries can make final outcomes look better without improving product or test stability.

### 6.1. First Attempt and Final Outcome

Example:

- 100 test cases run on the first attempt.
- 95 pass, 5 fail.
- All 5 failing tests pass after retry.

Reporting only final outcomes allows claiming 100/100 pass; yet the first attempt achieved only 95/100. Two metrics answer two different questions:

- First-attempt pass rate: initial stability/outcome.
- Final pass rate after retry: final outcome after retry policy.

Report both whenever retries could influence decisions.

### 6.2. Flaky Rate

One test-case-level definition:

\[
\text{Flaky Test Rate} =
\frac{\text{Number of tests with inconsistent results across runs}}
{\text{Number of eligible repeated tests}}\times100\%
\]

Example: among 40 tests repeated under the same procedure, 3 tests alternate between pass and fail. The flaky test rate in this sample is \(3/40=7.5\%\).

This is a test-case-level definition over repeated tests, not the ratio of all failed executions. Record repetition counts, environment, and the criterion for inconsistency.

### 6.3. Why Retries Are Not a Root Fix

Retries can mask race conditions, broken shared state and cleanup, SLA-violating timeouts, unstable dependencies, test data collisions, faulty wait conditions, or intermittent product defects.

If retries are used:

- Retain first-attempt results.
- Record all retry attempts.
- Log retry reasons and enforce retry limits.
- Distinguish test-runner retries from application retries.
- Never treat a post-retry pass as proof the prior failure did not matter.

### 6.4. Classifying Flakiness

A flaky test is a symptom of instability; the cause may lie in the test, product, or environment. Do not assume all flakiness is an automation bug.

| Source | Example |
| --- | --- |
| Test design | Assertions relying on timing or unguaranteed ordering |
| Test data | Shared data without cleanup |
| Test harness | Fixture race, unstable selectors |
| Product | Race condition or async state bug |
| Environment | Fluctuating CPU/network/load |
| External dependency | Sandbox rate limit or provider outage |

## 7. Interpreting Pass Rate by Risk

An aggregate rate can hide a high-risk group currently failing or unexecuted.

### 7.1. Not Every Test Carries Equal Weight

Suppose a suite has:

- 80 low-risk UI tests.
- 15 order-flow tests.
- 5 high-risk payment and authorization tests.

If 80 UI tests pass and the other 20 fail, overall pass rate is 80%. Yet if all 5 payment tests fail, release risk is far more severe than the overall number suggests.

### 7.2. Stratifying by Risk Group

Report separately for critical business flows, payment/financial correctness, authentication/authorization, data integrity and recovery, integration contracts, performance/security, and UI/usability. Within each group, display planned, pass, fail, blocked, and not run.

Never fold critical groups into a large total that dilutes the visibility of failures.

### 7.3. Risk-Weighted Pass Score

A weighted composite score can support tracking:

\[
\text{Weighted Pass Score} =
\frac{\sum_i w_i \cdot p_i}{\sum_i w_i}\times100\%
\]

Where \(w_i\) is the risk weight of test/claim; \(p_i=1\) if passed and \(p_i=0\) if failed under the chosen definition.

For blocked/not run items, do not silently assign 0 or 1. Separately report the checked weight share, executed/concluded weight share, and weight still lacking evidence. Weights must have a rationale agreed upon before inspecting results.

Weighted scores do not replace analyzing every critical failure.

### 7.4. Do Not Let Overall Scores Hide Critical Failures

A policy may state that any failing critical test blocks release, regardless of a high weighted score. This is a risk-acceptance decision, not a pass-rate formula. Gate rules must be defined beforehand and have an owner.

## 8. Pass Rate Is Not Coverage

The two metrics answer different questions:

- **Pass rate:** among conclusive tests, how many passed?
- **Coverage:** which requirements, risks, code elements, branches, states, or workflows were checked?

For instance, 100 tests all checking the happy path can pass 100% yet fail to cover access control, boundary values, timeouts, retries, transaction rollbacks, concurrency, or invalid data.

### 8.1. High Coverage Can Still Have Weak Tests

Line/branch coverage can grow even when assertions miss critical outcomes. Executing a code line does not mean behavior was verified accurately.

### 8.2. High Pass Rate Can Still Miss Requirements

If a requirement has no test, it never enters the pass-rate denominator. Therefore, combine requirement/risk traceability, test design coverage, test execution status, defect severity, and oracle/assertion quality.

## 9. Effects of Small Samples and Sampling Bias

### 9.1. Small Samples Fluctuate Easily

90% of 10 tests is 9 passing tests; 90% of 1,000 tests is 900 passing tests. The percentage is identical, while estimate stability and scope of evidence differ greatly.

Do not interpret percentages on small samples as confident estimates of whole-system quality.

### 9.2. Unrepresentative Test Selection

If a pipeline runs only fast/happy-path tests, slow and critical tests may be omitted, integrations may not run, or failure-prone areas may be skipped. Pass rate then reflects only the selected subset, not full product risk.

### 9.3. Survivorship Bias in Test Suites

If a team continually deletes or quarantines flaky tests without tracking lost risk, the remaining suite looks more stable while coverage erodes.

Track skipped/quarantined tests with reason, start date, owner and review deadline, uncovered requirements/risks, and re-entry criteria.

## 10. Comparing Trends Over Time

Trends reveal changes, but are meaningful only when scope and calculations remain consistent.

### 10.1. Conditions for Comparison

When comparing builds A and B, verify: same suite/version or documented changes, same status and denominator definitions, equivalent environments, same retry policy, same test case/execution counting rule, and test selection changes.

If one build runs 500 tests and the next runs 300 because 200 were skipped, pass rate may climb without reflecting better quality.

### 10.2. Analyzing Over Time

Track first-attempt pass rate, failure rate and root-cause breakdown, completion/execution rate, blocked/not-run share, flaky rate, open critical defects, risk coverage, and execution duration.

Look beyond single data points. Inspect trends across builds alongside scope shifts.

### 10.3. Avoiding Simpson's Paradox

An overall rate can rise even while every subgroup declines, or vice versa, when group proportions shift. For example, a new build runs many simple tests and fewer critical tests; overall pass rate rises even though the critical group did not improve.

Inspect overall rates alongside breakdowns by risk group, suite, environment, and test level.

## 11. Python Metric Calculation Example

The example below illustrates reporting multiple statuses separately. This is a calculation over aggregated data, not a replacement for a test management system.

```python
results = {
    "passed": 90,
    "failed": 10,
    "blocked": 8,
    "not_run": 12,
}

planned = sum(results.values())
conclusive = results["passed"] + results["failed"]

pass_rate = (
    results["passed"] / conclusive * 100
    if conclusive else None
)
failure_rate = (
    results["failed"] / conclusive * 100
    if conclusive else None
)
completion_rate = (
    conclusive / planned * 100
    if planned else None
)
planned_pass_share = (
    results["passed"] / planned * 100
    if planned else None
)

print({
    "planned": planned,
    "conclusive": conclusive,
    "pass_rate": pass_rate,
    "failure_rate": failure_rate,
    "completion_rate": completion_rate,
    "planned_pass_share": planned_pass_share,
})
```

Corresponding output: planned 120, conclusive 100, pass rate 90%, failure rate 10%, completion rate ~83.3%, and planned pass share 75%.

When counts are 0, never divide by zero or display 0% as if tests ran. Display N/A or “no data yet” alongside execution count = 0.

## 12. Responsible Dashboard and Report Presentation

A helpful dashboard should display:

| Information group | Metrics |
| --- | --- |
| Scope | Planned, selected, unique test cases, executions |
| Outcomes | Pass, fail, blocked, not run, skipped, inconclusive |
| Ratios | First-attempt pass, final pass, completion, failure |
| Stability | Flaky tests/rate, rerun count |
| Risk | Critical failures, open high-severity defects, untested risks |
| Coverage | Requirement/risk coverage, branch/line coverage if applicable |
| Operations | Duration, environment health, dependency failures |

### 12.1. Example of a Good Report Statement

> In build 2.8.1 on QA-2, the checkout suite planned 120 test cases. Results: 90 pass, 10 fail, 8 blocked, and 12 not run. Pass rate across the 100 conclusive cases is 90%; completion rate (P+F over planned) is 83.3%. Two critical payment tests are failing; 8 tests are blocked by the sandbox. Results are insufficient to conclude the entire payment flow passes. Failures and blocked cases are under triage with assigned owners.

### 12.2. Example of a Misleading Report Statement

> Build achieved 90%, quality is good and ready to release.

This omits denominator, unrun statuses, test scope, severity, open defects, and release criteria. Pass rate alone cannot justify that conclusion.

## 13. Using Pass Rate in Release Decisions

Pass rate can be one signal in release readiness, but decisions must also check:

- Have critical tests executed and passed?
- Are any high-severity defects still open?
- Which risks remain untested?
- Do blocked/not run items impact release scope?
- Is the test environment sufficiently representative?
- Are there major changes missing regression testing?
- Are workarounds, rollbacks, or monitoring approved?
- Who approves release criteria and risk acceptance?

A release gate might require zero critical test failures, zero defects above allowed severity, completion of mandatory tests, explicit evaluation and acceptance of blocked/not run items, and owners plus controls for residual risks. Specific thresholds must be defined by the organization/project. Never impose one generic pass percentage across all products.

## 14. Limitations and Misinterpretation Risks

| Misinterpretation | Why it is wrong | Accurate interpretation |
| --- | --- | --- |
| 100% pass means zero defects remain | Only tests within scope passed | State scope, coverage, and untested risks |
| 90% pass means 90% of requirements work | Tests do not equal requirements; may overlap | Use traceability and risk coverage |
| Blocked counts as pass since it didn't fail | Lacks passing evidence | Report blocked separately |
| Passing on retry invalidates initial failure | Masks flakiness or intermittent defects | Report first-attempt and final outcome |
| More tests is always better | May be duplicate or weak tests | Assess detection power and risk relevance |
| High branch coverage means good tests | May lack assertions/oracles | Review expected results and mutation/detection |
| Rising pass rate means better build | Scope/denominator/environment may have changed | Compare with consistent definitions and breakdown |
| Every failure is a product defect | May be test bugs, setup, or environment issues | Triage every failure using evidence |
| All flaky tests are automation bugs | May be product races/defects | Classify flakiness source |
| One aggregate rate suffices for release | Hides critical failures and untested risks | Combine gates, severity, coverage, and risk acceptance |

## 15. Common Calculation and Reporting Mistakes

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| Omitting the denominator | Cannot interpret percentages | Include P/F and total planned |
| Folding blocked/not run into pass | Inflates outcomes | Report each status separately |
| Mixing test cases with executions | Inconsistent double counting | State measurement unit |
| Reporting only final pass after retry | Hides first-attempt failures | Report first-attempt and retry outcomes |
| Changing suites unrecorded | Skewed trend comparisons | Version test selection |
| Mixing critical tests with low-risk ones | Hides major failures | Break down by risk category |
| Removing flaky tests from metrics | Creates survivorship bias | Track quarantine and risk coverage |
| Using pass rate as sole release gate | Groundless decisions | Combine severity, coverage, open risks, and criteria |
| Rounding too early | Aggregation discrepancies | Compute from raw counts; round only for display |
| Showing 0% when no tests ran | Misleads readers into thinking all failed | Show N/A and count = 0 |

## 16. Practice Exercises and Reference Answers

### Exercise 1 — Calculate Pass Rate and Completion Rate

A suite has 200 planned tests: 150 pass, 20 fail, 10 blocked, 20 not run.

**Question:** Calculate pass rate on conclusive cases, completion rate per P+F, and planned pass share.

**Suggested Answer:**

- Conclusive = 150 + 20 = 170.
- Pass rate = 150/170 ≈ 88.2%.
- Completion = 170/200 = 85%.
- Planned pass share = 150/200 = 75%.
- Report 10 blocked and 20 not run separately.

### Exercise 2 — Retries Changing Conclusions

100 tests run first attempt: 94 pass, 6 fail. After retry, 5 failing tests pass and 1 still fails.

**Question:** Which rates should be reported?

**Suggested Answer:** First-attempt pass rate = 94%; final pass rate after retry = 99% under the final-result convention; 1 test still fails. State the 5 tests passed only on retry and investigate flakiness/defects rather than reporting 99% alone.

### Exercise 3 — Critical Group

A suite has 500 tests with 98% overall pass rate. Out of 10 critical payment tests, 2 fail.

**Question:** Can you conclude payments pass?

**Suggested Answer:** No. Report the payment group separately: 8/10 pass, 2/10 fail; assess impact and release gate. Overall percentage is dominated by other tests and obscures critical failures.

### Exercise 4 — Blocked by Environment

40 integration tests are blocked because the test database is unavailable; 60 unit tests pass.

**Question:** If the pass rate on conclusive results is 100%, what must the report say?

**Suggested Answer:** 60/60 conclusive tests passed = 100%, yet only 60/100 planned tests are conclusive; completion is 60%, with 40 blocked. Integration cannot be concluded as verified.

### Exercise 5 — Counting Parameterized Tests

One test definition runs 12 data rows: 10 pass and 2 fail.

**Question:** Should you report 1 test or 12 tests?

**Suggested Answer:** Report both: 1 definition, 12 data instances/executions; instance-level pass rate is 10/12 ≈ 83.3%. Counting only the single definition loses information about failing boundary data.

### Exercise 6 — Flaky Rate

Among 30 tests executed repeatedly under identical procedures, 3 tests intermittently pass and fail.

**Question:** What is the test-case-level flaky rate? What else should be recorded?

**Suggested Answer:** 3/30 = 10%. Record repetition count per test, build, environment, seed, execution order, and all failure logs; investigate test harness, shared state, product races, and dependencies.

### Exercise 7 — Coverage and Pass Rate

100 tests all pass, yet trace to only 20% of critical requirements.

**Question:** How do you conclude quality?

**Suggested Answer:** Pass rate within executed scope is 100%, yet critical requirement/risk coverage is low. Identify the 80% of requirements lacking tests/evidence and prioritize filling gaps; do not claim the product is thoroughly tested.

### Exercise 8 — Comparing Two Builds

Build A has 100 tests, 90 passing. Build B has 60 tests, 58 passing because 40 slow tests were dropped from the pipeline.

**Question:** Can you say B is better because pass rate climbed from 90% to 96.7%?

**Suggested Answer:** Not without inspecting scope. B's ratio covers a smaller subset while 40 tests were excluded from comparison. Report test-selection changes, completion, and risk coverage; compare over the shared test set or stratify by group.

## 17. Checklist Before Publishing Pass Rates

### Scope and Definitions

- [ ] Build, suite, environment, and time window recorded.
- [ ] Counting unit stated: test case, data instance, or execution.
- [ ] Formulas and denominators published.
- [ ] First-attempt, final, and latest results distinguished.

### Status Distribution

- [ ] Pass and fail counts included.
- [ ] Blocked, not run, skipped, and inconclusive counts included.
- [ ] Status counts reconcile to planned/selected total per definition.
- [ ] Inconclusive statuses not counted as pass.

### Risk and Coverage

- [ ] Breakdown by critical risk groups provided.
- [ ] Critical failures and open defects highlighted.
- [ ] Requirements/risks lacking evidence listed.
- [ ] Line/branch coverage not substituted for risk coverage.

### Reliability and Interpretation

- [ ] Retries and flaky behavior reported separately.
- [ ] Suite/environment changes documented.
- [ ] Small samples and limitations noted.
- [ ] Whole-product quality not extrapolated from one percentage.
- [ ] Release decisions anchored in criteria and owned risk acceptance.

---

## Key Takeaways

Pass rate is meaningful only when denominator, counting unit, scope, and retry handling are explicitly published. Separate pass/fail from blocked/not run/inconclusive; include execution or completion rates so missing evidence is never hidden. Stratify by risk, inspect first-attempt alongside final outcomes, monitor flaky tests, and verify suite comparability across builds. Pass rate is not coverage, does not directly measure oracle quality, and does not prove zero remaining defects. **Use pass rate as one signal within a quality picture spanning coverage, severity, open risks, stability, and release criteria; always state what the numbers show and what they cannot prove.**
