# Comparing Coverage with Actual Defect Detection Capability

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** module, coverage tells us what scope has been inspected or executed, whereas defect detection capability tells us whether the test suite actually recognizes meaningful faulty behaviors. The two concepts are related, not synonymous. A test suite can achieve very high line coverage and still miss business bugs due to weak assertions; conversely, a small set of tests can effectively catch critical bugs if focused on the right risks and checking the right outcomes.

Therefore, evaluating testing quality requires placing coverage alongside confirmed defect data, defects escaped across phases, defect replay, mutation testing, and severity breakdowns. The goal is not to produce a single composite score, but to determine what has been covered, what actually detects bugs, what classes of bugs still escape, and where tests should be improved.

## 1. What Question Does Coverage Answer?

Coverage is a family of metrics, not a single number. Each coverage type describes a different dimension of test scope.

| Coverage type | Question answered | What it cannot prove on its own |
|---|---|---|
| Line coverage | How many executable lines of code ran? | Whether those lines were verified for right vs. wrong outcomes |
| Branch coverage | How many control branches were traversed? | Whether combined conditions were tested thoroughly |
| Condition/decision coverage | Did logic conditions evaluate to both true and false per measurement criteria? | Whether all input combinations and business bugs were tested |
| Requirement coverage | How many in-scope requirements have valid linked test cases? | Whether tests ran and passed on the target release build |
| Risk coverage | How many critical risks have verification measures? | Whether tests are sensitive enough to catch realistic bug variants |
| API/contract coverage | How many endpoints, operations, or contracts have tests? | Whether values, errors, permissions, and consumer interactions are fully verified |
| Environment coverage | How many required environment combinations were tested? | Whether all platform or configuration differences that could trigger bugs were explored |

Coverage requires a clear denominator and scope. For instance, 90% branch coverage of the Payments module does not carry the same meaning as 90% requirement coverage across the entire product. Do not merge these two rates into one figure without a predefined model and weighting.

## 2. What Question Does Defect Detection Capability Answer?

Defect detection effectiveness reflects how well tests recognize faulty behavior within the scope that can be observed and evaluated. A test detects a defect only when:

1. The bug-triggering condition is supplied in the run.
2. The test traverses the execution path or interaction containing the bug.
3. The test observes the affected output or state.
4. The oracle/assertion distinguishes correct from incorrect results.
5. The failure is recorded, classified, and traceable clearly enough to investigate.

If any link in this chain is missing, bugs can escape even while coverage rises. For example, a test traverses the refund branch but only asserts HTTP status `200`; if the system creates two refund transactions, the test may still pass because it did not check database side effects.

Detection capability should be evaluated using multiple data sources:

- Actual defects caught by tests before release.
- Defects that escaped tests and were found in later stages.
- Whether regression tests reproduce historical defects.
- Whether meaningful mutations are caught by tests.
- Whether fault injection exposes dependency-handling or recovery bugs.
- False alarm rates, retries, and time from bug introduction to detection.

No single source represents all possible bugs. Real defect data reflects problems previously encountered; mutation and fault injection expand controlled fault scenarios; coverage shows execution or mapping reach.

## 3. Why High Coverage Can Still Miss Bugs

Common situations include:

- **Weak assertions:** tests execute code but only verify a response exists, without checking business values.
- **Missing boundary cases:** tests use normal data without testing zero, null, limits, overflow, or state transitions.
- **Missing side-effect checks:** response is right, but persisted data, events, audit logs, or transactions are wrong.
- **Mocks not reflecting contracts:** tests replace real dependencies with overly permissive mocks and miss integration mismatches.
- **Missing negative paths:** tests verify permitted actions while failing to verify forbidden actions such as unauthorized access.
- **Unrepresentative data:** fixtures lack states, sizes, or structures that caused bugs in practice.
- **Unsuitable environment:** tests run on only one runtime or configuration while bugs appear only in another environment.
- **Ignored concurrency:** sequential tests miss race conditions or resource contention.
- **Quarantined/skipped tests:** code may still be covered by other runs, yet a critical check is no longer enforced in the active gate.
- **Results masked by retries:** the first attempt fails and a retry passes; reporting only the final outcome makes the suite look stabler than it is.

Coverage is a signal of reach, not proof of oracle quality. When coverage increases yet defects still escape, look for the missing link in the detection chain rather than merely adding tests to inflate percentages.

## 4. Building a Defect Dataset for Comparison

Evaluating detection capability requires a consistently defined defect set. You cannot simply pull every ticket created in a period, because tickets can be duplicates, non-defects, or outside the scope of the evaluated tests.

Each defect should record:

| Field | Meaning |
|---|---|
| `defect_id` | Unique identifier |
| `module/component` | Affected component |
| `defect_type` | Logic, data, contract, security, performance, concurrency, environment, etc. |
| `severity` | Impact level per the organization's taxonomy |
| `introduced_in` | First commit/version identified as containing the defect, if known |
| `detected_in_phase` | Unit, integration, system, UAT, staging, or production |
| `detected_by` | Test ID, monitoring, user, or other mechanism |
| `escape_status` | Whether it escaped an earlier gate |
| `reproduction` | Conditions, data, seed, environment, and reproduction steps |
| `regression_test` | Linked regression test preventing recurrence |
| `root_cause_status` | Verified, hypothesized, or unknown |

Distinguish confirmed defects from incidents, support tickets, duplicates, change requests, and false alarms. When a single ticket contains multiple independent bugs, split or link them per defect management rules so denominators stay accurate.

## 5. Selecting Appropriate Cohorts and Observation Windows

A cohort is a set of defects or releases compared under identical rules. For example, evaluating detection capability of the Payments test suite across the last six releases, counting Payments module defects confirmed within 30 days after each release.

When defining a cohort, lock down:

- Modules or products in scope.
- Selected time window or release set.
- Versions/builds tested.
- Severities included, e.g., all defects or only High/Critical defects.
- Handling of duplicates and reopened defects.
- Post-release observation period for catching escaped defects.
- Detection sources counted: automated tests, manual tests, monitoring, customers, or audits.

Do not compare a freshly deployed release against an old release that has had months for defects to surface. A new release may simply lack observation maturity. Use a fixed post-release window, such as 30 days, or explicitly display observation age and normalize per organizational methodology.

## 6. Linking Defects to Coverage and Tests

To learn which coverage is meaningful, connect defects to related paths and tests. A useful mapping answers:

1. Which requirement, API, component, data, or business flow does the defect affect?
2. Which code path/branch is affected?
3. Which test case was designed to verify that behavior?
4. Which tests ran on the build prior to defect discovery?
5. Did the test pass, fail, skip, block, or go unselected?
6. If the test passed, which assertion observed the wrong outcome or why did it fail to observe it?
7. After fixing, which regression test was added or updated?

Do not attribute a defect to a test merely because they live in the same folder or module. Links must rest on behavior, dependencies, requirements, and evidence. One defect may relate to multiple tests; one test may catch multiple defect classes.

## 7. Key Comparison Metrics

### 7.1. Requirement traceability coverage

Measures the proportion of baseline requirements with at least one valid mapping to a test case:

\[
\text{Traceability coverage} =
\frac{\text{Requirements with valid test mapping}}{\text{Applicable requirements in baseline}} \times 100\%
\]

This metric shows whether requirements are linked to tests. It does not prove the tests ran or can catch defects.

### 7.2. Execution coverage

Measures the proportion of required planned test execution slots that yielded valid results:

\[
\text{Execution coverage} =
\frac{\text{Required execution slots with valid results}}{\text{Required execution slots per test plan}} \times 100\%
\]

Skipped, not-run, or infra-error tests should not automatically count as completed. If tests apply only to certain environments, the denominator must reflect the applicable scope.

### 7.3. Defect Detection Effectiveness by phase

One way to measure phase-level detection (sometimes called phase containment effectiveness) is:

\[
\text{DDE}_{phase} =
\frac{D_{phase}}{D_{phase} + D_{later}} \times 100\%
\]

Where:

- `D_phase`: cohort defects detected in the evaluated phase.
- `D_later`: defects from the same cohort detected only in later phases.

For example, out of a cohort of 40 confirmed defects, 28 are detected pre-release during testing and 12 only post-release. The test phase DDE is `28 / (28 + 12) = 70%`.

This metric evaluates the ability to contain defects in earlier phases, not the probability that a test suite catches every bug. Clearly define phases, cohorts, observation windows, and handling of defects found through multiple channels.

### 7.4. Escaped defect rate

\[
\text{Escaped defect rate} =
\frac{D_{escaped}}{D_{confirmed}} \times 100\%
\]

`D_escaped` is the number of defects that slipped past the evaluated quality gate and were found only later; `D_confirmed` is total confirmed defects in the same cohort and observation window. Report absolute counts alongside rates, broken down by severity and module. Do not include unrelated incidents or unconfirmed tickets in the denominator.

### 7.5. Historical defect replay rate

\[
\text{Replay detection rate} =
\frac{\text{Representative defects re-detected by tests}}{\text{Reproducible representative defects selected}} \times 100\%
\]

This metric measures the selected representative regression set. It does not represent all real defects; selection quality, environment reconstruction fidelity, and data conditions directly affect the outcome.

### 7.6. Mutation score

\[
\text{Mutation score} =
\frac{\text{Valid mutants detected by tests}}{\text{Valid mutants evaluated}} \times 100\%
\]

Invalid mutants, reviewed equivalent mutants, and inconclusive runs must be classified separately. Mutation score reflects sensitivity to a synthetic set of variants produced by chosen operators; it must not be interpreted as real-defect detection probability.

### 7.7. First-pass and retry-pass rates

Track first-attempt pass rate and tests that only pass on retry. Retry-passes can indicate flakiness or unstable dependencies; do not fold them into clean passes. State clearly whether the denominator is execution slots or attempts so retries are not counted as new tests.

### 7.8. Time to detect

Measures time from defect introduction—or from the first build containing the defect—until detection. This metric needs a reliable `introduced_at` milestone; if unknown precisely, record an estimated interval or explicitly use release time as a proxy.

## 8. Example: High Coverage While Bugs Still Escape

Suppose the Orders module yields these figures in a release:

| Metric | Result |
|---|---:|
| Line coverage | 94% |
| Branch coverage | 88% |
| Requirement traceability coverage | 96% |
| Execution coverage of required tests | 100% |
| Defects detected pre-release | 18 |
| Same-cohort defects detected only post-release | 7 |
| High/Critical escaped defects | 2 |
| Mutation score in order-payment module | 52% |

These figures show fairly high execution and mapping reach, yet seven defects escaped, two of them severe. Low mutation score in a critical area hints that tests may lack assertions or edge cases. One cannot conclude that low mutation score directly caused the seven defects; trace each defect to see which tests ran and why they missed it.

One example defect: the system received two concurrent webhooks and created two status updates. Coverage remained high because both webhook handling branches executed in sequential tests. Tests never simulated concurrency and did not check side-effect uniqueness. The improvement is to add concurrent tests with deterministic synchronization, verify transaction counts in the database, and replay the defect against the buggy revision.

## 9. Example: Low Coverage While Catching Critical Bugs

A fee-calculation library has 55% line coverage. However, existing tests focus on fee rules, currency boundaries, exemptions, rounding, and refund cases that previously caused bugs. In the latest cohort, every severe defect in fee logic was caught pre-release.

This does not mean 55% coverage is sufficient. Uncovered code may still lurk in error branches, validation, or logging. Yet the example illustrates that low coverage does not automatically imply low detection power; check whether uncovered areas hold critical risks and what real defect data shows.

Do not use this example to justify ignoring coverage. Use defect mapping and risk analysis to decide where to add tests first.

## 10. Comparing Coverage and Defect Detection by Module

A module-level table highlights areas with high coverage but low detection effectiveness:

| Module | Branch coverage | Requirement coverage | Pre-release defects detected | Escaped defects | Mutation score | Initial assessment |
|---|---:|---:|---:|---:|---:|---|
| Accounts | 91% | 98% | 14 | 1 | 82% | Relatively healthy signal; review the escaped defect |
| Orders | 88% | 95% | 18 | 7 | 52% | Investigate assertions, concurrency, and side effects |
| Payments | 93% | 99% | 22 | 2 | 79% | Solid coverage and mutation; prioritize severe escaped defects |
| Reporting | 76% | 84% | 5 | 4 | 48% | Likely missing mappings, boundary data, and aggregate checks |

These are hypothetical numbers for illustration, not universal benchmarks. Do not rank modules simply by summing or averaging columns. Consider defect counts, severity, cohort age, module size, churn rate, and risk types.

## 11. Heatmap Comparing Coverage Against Real Defects

Modules can be grouped by coverage and defect detection to guide investigation:

| Coverage | Defect detection | Interpretation | Suggested action |
|---|---|---|---|
| High | High | Broad check reach with strong detection evidence in cohort | Maintain; inspect severe escapes and stability |
| High | Low | Code/tests execute, but oracles or data may be weak | Review assertions, side effects, test data, contracts, and mutation survivors |
| Low | High | Focused tests are catching known critical bugs well | Retain high-value tests; analyze uncovered areas by risk |
| Low | Low | Potentially lacking both reach and detection capability | Prioritize risk mapping, add tests, and improve data/automation |

"High" and "low" must be calibrated against product baselines, control requirements, and historical trends rather than a single threshold across all modules. Heatmaps are screening tools; conclusions require returning to specific defects and run evidence.

## 12. Analyzing Escaped Defects by Root Cause

When a defect is found post-release or in a later phase, do not merely tally counts. Classify why tests missed it:

| Escape cause | Signal | Applicable improvement |
|---|---|---|
| Requirement not translated into tests | Missing mapping or overlooked criterion | Clarify requirements and add tests at the right layer |
| Test did not run on release build | Results came from a different build/commit | Tie runs to artifact digests and verify the right release baseline |
| Code path not executed | Coverage gap around the defect area | Add inputs/conditions to traverse the branch |
| Assertion did not distinguish right/wrong | Test passed even with faulty behavior | Write oracles verifying outputs and side effects |
| Unrepresentative data | Missing bug-triggering state or value | Add fixtures, boundary values, or representative synthetic data |
| Missing environment | Bug occurs only on another OS/runtime/browser | Expand execution matrix or compatibility tests |
| Missing concurrency/fault scenario | Sequential tests or always-healthy dependencies | Add concurrency tests, fault injection, or resilience tests |
| Test skipped/quarantined | No corresponding execution gate | Reinstate test or apply approved mitigation |
| Result masked by retry | First attempt failed, report kept only final pass | Retain attempt history and track retry-passes |
| Defect outside test scope | Bug in a component/flow not yet in cohort | Update risk model and evaluation scope |

One defect can have multiple contributing causes. Separate verified causes from hypotheses; do not blame every escaped defect on "lack of coverage."

## 13. Using Defect Replay to Verify Detection Capability

Defect replay uses a known bug to confirm whether the test suite can catch it again. It bridges defect history and the current test suite.

Workflow:

1. Select a confirmed defect with clear severity and reproduction conditions.
2. Identify the buggy commit/build and the fixed build.
3. Restore appropriate data, configuration, dependencies, and environment.
4. Run the regression test on the buggy build; expect the test to fail on the relevant behavior.
5. Run the same test on the fixed build; expect a pass.
6. Store reports, logs, seeds, artifacts, and requirement mappings.
7. If the test fails to detect it, analyze gaps in coverage, oracle, data, or environment.

If an older build cannot be rebuilt safely, build a harness or fixture simulating the defect condition. Document clearly what was simulated and what was not verified. Never alter tests to fit the buggy build.

The replay set should represent modules, severities, defect classes, and test layers. Selecting only easy-to-reproduce defects or ones already well-tested introduces positive bias into the replay rate.

## 14. Using Mutation Testing Properly

Mutation testing introduces small intentional variants such as flipping comparison operators, altering conditionals, removing calls, or changing return values. If tests still pass, surviving mutants may reveal weak discrimination.

When pairing with real defects:

- Choose operators relevant to historically observed defect types.
- Prioritize changed code regions, boundary conditions, and high-risk logic.
- Maintain lists of killed, survived, no-coverage, invalid, equivalent, and inconclusive mutants.
- Never count build failures or infrastructure errors as killed mutants.
- Review equivalent mutants before excluding them from the denominator.
- For surviving mutants, identify the violated requirement/invariant and add tests with appropriate oracles.

Mutation score is a proxy for test sensitivity against the generated variant set. A killed mutant does not necessarily represent a real defect; a surviving mutant is not always a severe bug. Cross-reference mutants against defect history and product risk.

## 15. Evaluating by Severity and Defect Class

Counting all defects equally distorts priorities. A minor cosmetic glitch is not equivalent to data loss or an authorization bypass.

Analyze at minimum by:

- Severity/impact: Critical, High, Medium, Low per organizational convention.
- Defect class: logic, data integrity, security, contract, performance, concurrency, compatibility, resilience.
- Discovery phase: unit, integration, system, UAT, staging, production.
- Module/component and business flow.
- Environment, release, build, and change type.
- Test layer that caught it or should have caught it.

Escaped defect rates can be reported per severity separately. If using weighted scores for aggregation, publish the weights and always preserve absolute counts. A composite score must never hide an escaped Critical defect.

## 16. Avoiding Causal Conclusions from Correlation

Observing coverage rise while escaped defects fall in a module does not prove higher coverage directly caused the drop. The module may simply have changed less, had fewer users, seen fewer bugs introduced, or undergone different review rigor.

When evaluating the impact of a test suite change:

1. Define a baseline and before/after periods.
2. Compare cohorts of similar size and observation maturity.
3. Account for product changes, release frequency, traffic, and detection workflows.
4. Separate severity, defect type, and module.
5. Verify whether new tests catch a reproduced defect or intentional variant.
6. Document confounders and data limitations.

When possible, use comparable modules or flows as references, ensuring similar risk levels and churn. Never claim causation from a before/after chart alone.

## 17. Common Biases in Defect Data

Detection evaluations can mislead when input data is biased:

- **Reporting bias:** users report only a subset of bugs; subtle or hard-to-report errors may stay absent from data.
- **Detection bias:** new monitoring increases logged defects even when product quality has not declined.
- **Age bias:** older releases have had more time for defects to surface than newer ones.
- **Selection bias:** the defect replay set includes only bugs that already have tests.
- **Severity bias:** ticket severities are classified inconsistently across teams.
- **Duplicate bias:** one root cause spawns multiple tickets, or one ticket bundles multiple defects.
- **Scope bias:** comparing modules with vastly different size, churn, and usage volume.
- **Survivorship bias:** inspecting only existing tests while ignoring deleted/quarantined tests and gaps left by past decisions.

Mitigate bias by standardizing taxonomy, recording cohorts and observation windows, reviewing duplicates, preserving history of retired tests, and logging defect discovery sources.

## 18. Process for Comparing Coverage Against Real Defects

An evaluation cycle can proceed as follows:

1. **Lock scope:** module, release/build, coverage types, severities, and observation window.
2. **Collect coverage:** line/branch, requirement, risk, environment, and execution coverage with clear denominators.
3. **Normalize defects:** remove duplicates, confirm defects, classify severity/type and discovery phase.
4. **Join data:** link defects to requirements, components, test cases, runs, and builds.
5. **Compute detection metrics:** phase DDE, escaped rate, replay rate, mutation score, and retry-passes.
6. **Stratify results:** module, severity, defect type, environment, and test layer.
7. **Investigate gaps:** high coverage with low detection, or low coverage with strong defect detection.
8. **Choose actions:** strengthen assertions, boundary tests, contracts, concurrency, environments, or test selection.
9. **Verify:** run defect replay, targeted mutation, and regressions after changes.
10. **Monitor:** compare the next cohort and update risk/test maps.

```mermaid
flowchart TD
    A[Lock release, module, and cohort] --> B[Collect coverage types]
    A --> C[Normalize confirmed defects]
    B --> D[Link coverage to requirements/tests]
    C --> E[Link defects to components/tests/runs]
    D --> F[Compare detection metrics]
    E --> F
    F --> G{Gaps or escaped defects?}
    G -->|Yes| H[Analyze root causes and risks]
    H --> I[Add tests/oracles/fixtures/environments]
    I --> J[Defect replay and mutation/fault tests]
    J --> K[Regression and quality gate]
    G -->|No| L[Monitor next cohort]
    K --> L
```

## 19. What Should Dashboards Display?

A useful dashboard lets readers move from overview indicators to concrete evidence.

**Release overview:**

- Release/build/commit and observation window.
- Line/branch coverage and requirement/risk coverage.
- Execution coverage of required tests.
- Pre-release detected defects and escaped defects.
- High/Critical escaped defects.
- Phase DDE, mutation score, and replay rate.
- Retry-passes, flakiness, and quarantined tests.

**Module drill-down:**

- Coverage by type and trend.
- Defects by severity/type/discovery phase.
- Related test cases and execution statuses.
- Surviving mutants and uncovered tests.
- Defects lacking regression tests.

**Defect drill-down:**

- Affected requirements and acceptance criteria.
- Introducing build/commit and detecting build.
- Tests that ran before the defect escaped.
- Logs, traces, data, environment, and evidence.
- Added regression test and replay outcome.

Every rate must show its numerator, denominator, observation window, and scope. Do not rely solely on red/green indicators or an untraceable composite score.

## 20. Sample Comparison Report

```text
Module: Orders
Release cohort: 3 releases, each observed for 30 days
Build scope: production release artifacts and pre-release CI runs

Coverage
- Line coverage: 92%
- Branch coverage: 86%
- Requirement traceability: 97% (65/67)
- Required execution coverage: 100% (120/120 slots)

Defect outcomes
- Confirmed defects: 25
- Detected before release: 18
- Escaped after release: 7
- High/Critical escaped: 2
- Phase DDE: 72% (18 / 25)

Effectiveness signals
- Historical defect replay: 14/16 detected (87.5%)
- Targeted mutation score: 61% (scope: order state transitions)
- Retry-pass slots: 3
- Quarantined critical tests: 0

Actions
- Add concurrent webhook regression for duplicate state update
- Strengthen assertion on persisted order state and emitted event
- Add test for partial cancellation and delayed payment callback
- Review the two escaped High/Critical defects in the next release cohort
```

This is a hypothetical report. Figures must be computed from the same cohort with links to source data. Phase DDE in this example uses 18 pre-release defects and 7 post-release-only defects; if defects are detected across multiple channels or phases, apply a single-phase attribution rule to avoid double-counting.

## 21. Turning Evaluation Findings into Test Suite Improvements

Once gaps are found, select actions by cause:

| Finding | Priority action | Post-improvement verification evidence |
|---|---|---|
| Covered branch with weak assertions | Check expected values and side effects | Faulty mutants killed; original tests pass |
| Uncovered requirement | Add test case and mapping | Requirement has valid test and execution in baseline |
| Defect only occurs on another environment | Expand environment matrix | Test executes on the defect-triggering environment |
| Concurrency defect escaped | Add concurrent test with deterministic sync | Defect replay and repeated runs under concurrency configuration |
| Mocks mask wrong contract | Add boundary contract/integration tests | Consumer/producer contracts verified |
| Data defect missed | Add historical fixtures, migrations, and invariants | Before/after data and rollback verified |
| Retries mask failures | Retain attempt history, fix flakiness causes | First-pass rate and retry-passes tracked |
| Long-quarantined test | Assign owner, deadline, mitigation, and exit criteria | Test reinstated or risk explicitly approved |

Do not add tests merely to boost coverage or mutation scores. Every new test must tie to a meaningful requirement, risk, or defect; assert clear expected outcomes; and produce reliable signals in its target environment.

## 22. Mistakes When Evaluating Coverage and Detection

- Treating high line coverage as proof of high test quality.
- Merging requirement coverage, branch coverage, and environment coverage into one rate.
- Counting mapped tests as executed tests.
- Counting retry-passes as first-attempt passes.
- Failing to distinguish confirmed defects from uncategorized tickets or incidents.
- Comparing cohorts with different observation durations.
- Counting duplicates or multiple tickets for the same root cause as separate defects.
- Treating mutation score as real-bug detection probability.
- Ignoring severity and weighting all defects equally.
- Concluding higher coverage caused fewer escaped defects from correlation alone.
- Selecting only replay defects the current suite already knows how to catch.
- Losing links from defects back to builds, tests, runs, and evidence.

## 23. Checklist for Comparing Coverage Against Defect Detection

- [ ] Clearly define each coverage type, denominator, and scope.
- [ ] Define cohort, release/build, and defect observation window.
- [ ] Confirm defects, remove duplicates, and classify severity/type.
- [ ] Link defects to requirements, components, test cases, and relevant executions.
- [ ] Separate pre-release detected defects from gate-escaped defects.
- [ ] DDE, escaped rate, and replay rate have clear definitions and denominators.
- [ ] Mutation score separates invalid, equivalent, and inconclusive mutants.
- [ ] Retry-passes, skips, quarantines, and infra errors are reported separately.
- [ ] Results are analyzed by module, severity, defect type, and environment.
- [ ] Modules with high coverage but low detection are investigated.
- [ ] Low-coverage regions are reviewed based on risk and defect history.
- [ ] Causation is not inferred solely from trends or correlation.
- [ ] Improvement actions tie to specific causes with verification tests.
- [ ] Reports retain absolute counts, rates, cohorts, time windows, and evidence links.
- [ ] Results are re-compared on the next cohort to evaluate impact.

Comparing coverage against actual defect detection capability reveals both what scope has been tested and the quality of the signals tests produce. Coverage tells you where tests reached; defect replay, escaped defects, mutation, and fault testing tell you how well tests distinguish right from wrong behavior in evaluated scenarios. When data is normalized by cohort, severity, module, and revision, teams can improve the right assertions, data, environments, and test selection instead of optimizing a single coverage percentage.
