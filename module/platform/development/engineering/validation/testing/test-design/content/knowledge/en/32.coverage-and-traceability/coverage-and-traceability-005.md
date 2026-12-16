# Distinguishing Adequately Designed Tests from Executed Tests

## Objectives and Scope

A test suite can be thoroughly designed: requirements are decomposed, test conditions identified, test cases include inputs and expected results, major risks are covered, and every test traces back to a requirement. However, if tests have not been executed, the team lacks evidence on whether the actual system meets those requirements. Conversely, a report showing thousands of runs still fails to prove adequate test scope if tests merely repeat a few easy cases or miss high-risk conditions.

Therefore, two questions must be clearly separated:

- **Is the design adequate?** This assesses completeness, correctness, feasibility, and traceability of test design relative to requirements, rules, risks, and system scope.
- **Have tests been executed, and what were the results?** This assesses which tests actually ran against a specific build, environment, and dataset; what evidence backs the results; and what status the remaining cases hold.

These two questions are related yet non-interchangeable. Written or reviewed test cases do not mean tests have run. A passing test run does not automatically prove the suite is thoroughly designed. Coverage reports must present design coverage, execution coverage, run outcomes, and remaining gaps separately.

Within **VALIDATION_TESTING_TEST_DESIGN**, this lesson focuses on translating requirements and business rules into test cases with clear inputs, expected results, and traceability. Content covers assessing test design adequacy, tracking execution status, computing coverage with transparent denominators, building bidirectional traceability, and evaluating gaps by risk. Equivalence partitioning, boundary value analysis, decision tables, state transitions, combinatorial parameters, and risk-based testing are used to evaluate whether the design covers necessary conditions.

After this lesson, learners will be able to:

- Distinguish requirement coverage, test design coverage, execution coverage, and pass rate.
- Define criteria for a test case to be considered completely designed and ready to run.
- Distinguish test case, test procedure, test run, test result, and test evidence.
- Manage test statuses from proposal through execution.
- Build traceability matrices from requirements to tests and from tests back to requirements.
- Define valid denominators before computing coverage percentages.
- Assess coverage across requirements, conditions, boundaries, states, risks, and platforms.
- Identify missing tests, orphan tests, untested requirements, and unexecuted tests.
- Distinguish PASS, FAIL, BLOCKED, SKIPPED, NOT RUN, and INCONCLUSIVE.
- Evaluate suite completeness without concealing gaps.
- Prioritize execution by risk and requirement criticality.
- Produce auditable reports from test design to actual results.

## 1. Two layers of evidence: design and execution

### 1.1. Design evidence

Design evidence demonstrates the team has defined how to verify requirements. A well-designed test case typically has:
- Stable Test ID.
- Requirement ID or rule source.
- Objective and scope.
- Preconditions.
- Input data.
- Steps or actions.
- Observable expected result.
- Postconditions and side effects to verify.
- Needed environment or dependencies.
- Priority or risk level.
- Links to test data, fixtures, or supporting docs.

For example, an invalid-password login test may fully specify data, actions, expected response, remaining attempts, and account lock state. This proves the scenario is designed. It does not yet prove the current software build handles that scenario properly.

### 1.2. Execution evidence

Execution evidence shows a test actually ran during a specific testing event. A reliable test result must link to:
- Test ID and test case version.
- Run ID or execution ID.
- Tested build, commit, or release.
- Environment and configuration.
- Test data or fixture version.
- Executing person or automation runner.
- Execution timestamp.
- Actual result.
- PASS/FAIL status or exception state.
- Supporting logs, screenshots, traces, reports, or artifacts.

Without knowing which build a test ran on, a PASS result may no longer hold for the build under evaluation. Without actual results or evidence, reviewers struggle to verify why a test was marked PASS.

### 1.3. Comparison table

| Aspect | Test design | Test execution |
|---|---|---|
| Question | Which conditions need testing and how? | Under which conditions did the test run and what was observed? |
| Inputs | Requirements, rules, risks, models, design data | Ready test cases, build, environment, runtime data |
| Outputs | Test conditions, test cases, procedures, expected results | Actual results, statuses, execution logs, evidence |
| Coverage | Scope of conditions with designed tests | Scope of tests actually executed |
| Risk | Missing critical requirements or conditions | Unrun tests, wrong environment, or missing evidence |
| Valid conclusion | Design covers the defined scope | Executed tests passed/failed within run scope |

### 1.4. Why the two coverage types must not be merged

Suppose a requirement has 10 designed and reviewed test cases. All 10 have clear expected results, yet only 4 have run:
- Test design coverage may be 100% for the identified test conditions.
- Execution coverage is only 40% by test case count.
- Results of the 4 runs might be 3 PASS and 1 FAIL.
- One cannot claim the requirement is fully verified from just 3 PASS tests.

If all 10 tests ran but checked only one condition branch, execution coverage by test count might be 100% while condition coverage remains low. Thus, report multiple dimensions instead of a single percentage.

### 1.5. One test can have multiple executions

A test case is a reusable definition. A test run is a single execution of that test case on a specific build and environment. One test case can:
- Run across multiple builds.
- Re-run after defect fixes.
- Run across multiple browsers or OSes.
- Run with multiple datasets.
- Run in smoke, regression, or release verification suites.

Do not count each rerun as a new test case when computing design coverage. Conversely, when computing execution coverage for a build, state clearly whether the counting unit is unique test cases or environment-specific execution instances.

## 2. Test case lifecycle

### 2.1. Design statuses

A workflow may use these statuses:

| Status | Meaning | Transition criteria |
|---|---|---|
| PROPOSED | New scenario proposed | Has objective and requirement source |
| DRAFT | Drafting test case | Adding data, steps, and expected results |
| IN_REVIEW | Awaiting review | Content complete enough for peer evaluation |
| NEEDS_UPDATE | Review found gaps or ambiguities | Has feedback to address |
| APPROVED | Design accepted | Meets test design quality criteria |
| READY | Needed environment and data prepared | Ready to enter execution |
| RETIRED | Test no longer applicable or replaced | Has rationale and replacement link if any |

Status names may vary by tool or process. What matters is distinguishing drafted, approved, and ready-to-run states.

### 2.2. Execution statuses

Execution statuses must be tied to a specific run:

| Status | Meaning | Counts as executed? |
|---|---|---|
| NOT RUN | No execution result for the target run | No |
| QUEUED | Scheduled or waiting for a worker | Not yet |
| RUNNING | Currently executing | In progress, no final result |
| PASS | Actual result satisfies expected result | Yes |
| FAIL | Actual result violates expected result | Yes |
| BLOCKED | Cannot proceed due to dependency, environment, or prerequisite | Attempted, outcome unverified |
| SKIPPED | Intentionally omitted per recorded decision or condition | Behavior unverified |
| INCONCLUSIVE | Executed but evidence insufficient to decide | Attempted, no firm verdict |
| ABORTED | Stopped prior to completion | Attempted, incomplete |

Avoid using a generic `DONE` status for everything. `DONE` could mean written, reviewed, or run; without clear definition, reports mislead readers.

### 2.3. APPROVED does not mean PASS

An `APPROVED` test case proves the design passed review. It does not prove the software achieves expected results. `PASS` is recorded only after a valid execution backed by proper evidence.

### 2.4. FAIL does not reduce design coverage

If a properly designed test executes and returns `FAIL`, the design still exists and was executed. A `FAIL` result is evidence of a product issue or an oracle needing review. Never drop `FAIL` tests from the execution coverage denominator to inflate percentages.

### 2.5. BLOCKED and SKIPPED require rationale

`BLOCKED` may occur because:
- Environment is unavailable.
- Out-of-scope dependency is disrupted.
- Test data cannot be created.
- Credentials or permissions are missing.
- Another defect prevents the test from proceeding.

`SKIPPED` may occur because:
- Feature is disabled in the release configuration.
- Test does not apply to the target platform.
- Risk was accepted with approval.
- Test was superseded by another test providing equivalent evidence.

Each status needs a reason, owner, or linked decision. Never treat `BLOCKED`/`SKIPPED` as `PASS`.

## 3. Test design adequacy: what constitutes adequate design?

### 3.1. Adequacy relative to requirement scope

Adequate design does not mean writing the maximum number of test cases. It means critical conditions within scope are converted into executable, evaluable tests. Before assessing, determine:
- Which requirements are in scope.
- Requirement versions and statuses.
- Business rules and constraints.
- Conditions, exceptions, and negative paths.
- Risks and impact severity.
- Supported platforms, roles, tenants, or configurations.
- Excluded parts and rationale.

Without defined scope, there is no stable denominator to conclude design adequacy.

### 3.2. Quality criteria for a test case

A test case generally needs to satisfy:

1. **Traceable:** links to a requirement, rule, risk, or testing rationale.
2. **Specific:** objective and conditions are clearly described.
3. **Executable:** others can prepare data and follow instructions.
4. **Deterministic enough:** expected outcome is determinable; randomness or async steps have suitable observation mechanisms.
5. **Observable:** expected results can be verified via response, state, event, record, or metric.
6. **Independent where practical:** does not implicitly depend on other test ordering unless sequence is part of the scenario.
7. **Maintainable:** requirement changes allow identifying affected tests.
8. **Risk-aware:** detail and priority align with consequences of failure.

### 3.3. Expected results must be evaluable

Expected results like "system works normally" or "displays appropriate message" are usually inadequate. Specify:
- Status code or response schema for APIs.
- Key field values.
- Before and after states.
- Records or events to be created.
- Records or side effects prohibited from occurring.
- Messages or errors per contract.
- Deadlines if outcomes are asynchronous.
- Invariants to preserve.

For example: after entering the fifth wrong password per policy, the system returns an auth error per contract, transitions the account to `LOCKED`, creates no new session, and writes the corresponding audit event. This expected result allows verifying multiple boundaries.

### 3.4. Test condition and test case are distinct

A test condition is an aspect or rule to verify, e.g., "account locks after wrong login threshold". A test case is a concrete realization with data, steps, and expected result. One condition may require multiple test cases:
- Wrong attempt just before threshold.
- Wrong attempt right at threshold.
- Attempt exceeding threshold.
- Valid login after locking.
- Lockout duration expiration.
- Counter reset per policy.

Counting conditions and counting test cases convey different information. Do not use test case count as the sole proxy for requirement coverage.

### 3.5. Adequate testing does not mean listing every combination

A requirement with many parameters can yield thousands of combinations. Adequate design chooses appropriate methods:
- Equivalence partitioning to represent input groups with similar behavior.
- Boundary value analysis to test error-prone edges.
- Decision tables to cover condition-action combinations.
- State transitions to cover states and events.
- Pairwise or combinatorial testing to reduce combinations while checking key parameter interactions.
- Risk-based testing to prioritize high-consequence failure modes.

Document selection criteria and combinations excluded or untested.

## 4. Coverage dimensions to track separately

### 4.1. Requirement coverage

Shows how many requirements in scope have at least one linked test.

Simple formula:

~~~text
Requirement coverage =
  Requirements in scope with at least one linked test
  / Total requirements in scope
  x 100%
~~~

This metric does not say whether linked tests are good, executed, or cover all sub-rules.

### 4.2. Test design coverage

Shows how many test conditions or coverage objectives have been turned into adequate test cases meeting agreed criteria.

~~~text
Test design coverage =
  Coverage objectives with approved test cases
  / Total coverage objectives in scope
  x 100%
~~~

Counting units can be requirements, conditions, decision rules, transitions, equivalence classes, or risk scenarios. Specify the chosen unit and how objectives are defined.

### 4.3. Execution coverage

Shows how many required test cases received a valid execution attempt or final verdict, depending on reporting definition.

~~~text
Execution coverage =
  Test cases with valid execution results in run
  / Total test cases selected for run
  x 100%
~~~

Clarify whether "valid execution result" includes `FAIL`. Usually both `PASS` and `FAIL` are valid final verdicts; `BLOCKED`, `ABORTED`, or `INCONCLUSIVE` should be reported separately rather than silently counted as verified.

A useful variant is completion rate:

~~~text
Execution completion rate =
  Test cases with final PASS or FAIL verdict
  / Total test cases selected for run
  x 100%
~~~

Both formulas must be clearly labeled; never swap them within one report.

### 4.4. Pass rate

Pass rate shows the proportion of `PASS` among tests with `PASS` or `FAIL` verdicts:

~~~text
Pass rate =
  PASS test cases
  / (PASS count + FAIL count)
  x 100%
~~~

Pass rate does not measure coverage. Running just 2 easy tests and passing both yields a 100% pass rate while execution coverage may be very low.

### 4.5. Risk-weighted coverage

When requirements carry different risk levels, compute the share of risk weight designed or executed:

~~~text
Risk-weighted coverage =
  Sum of risk weights of covered objectives
  / Sum of risk weights of objectives in scope
  x 100%
~~~

Weights must follow consistent rules, e.g., based on impact, likelihood, and exposure. Do not alter weights after viewing results to boost coverage. Report both raw and risk-weighted metrics.

### 4.6. Additional coverage dimensions

| Coverage dimension | Unit to track | Question |
|---|---|---|
| Requirement | Requirement ID | Does each requirement have linked tests? |
| Condition/rule | Condition or business rule | Are rule branches verified? |
| Equivalence class | Valid/invalid partition | Does each key partition have a representative? |
| Boundary | Lower/upper bounds and neighbors | Are points near edges checked? |
| Decision | Rule/decision-table row | Were necessary condition combinations examined? |
| State transition | State-event pair or transition | Are valid and invalid transitions tested? |
| Parameter combination | Pair or combination objective | Are critical parameter interactions covered? |
| Risk | Failure scenario/risk ID | Do high risks have tests and execution evidence? |
| Platform/configuration | Browser, OS, role, tenant, feature flag | Are supported environments verified? |
| Execution | Test ID and run ID | Which tests actually produced results in the run? |

Do not sum dimensions into one composite percentage without a documented model and weighting scheme. Each dimension answers a distinct question.

## 5. Defining the denominator before computing coverage

### 5.1. Denominator must be scoped

Before computing percentages, specify:
- Which requirement baseline or version.
- Test scope of which release/build.
- Which test suite or selection.
- Which platforms/environments.
- Excluded tests and rationale.
- How duplicate or retired test cases are handled.
- Report snapshot timestamp.

If requirements are added after the test plan freezes, decide whether they enter the current denominator or the next change scope.

### 5.2. Do not mix out-of-scope requirements

For instance, a release supports only browsers A and B. Do not include unsupported browser C in that release's coverage denominator. However, state explicitly that browser C is outside support scope; never omit it silently to hide a gap.

### 5.3. Requirement changes require versioning

When a requirement changes:
- Increment version or record revision.
- Identify affected tests.
- Check whether old expected results still hold.
- Add or revise coverage objectives.
- Evaluate whether old execution evidence still applies.

A `PASS` test on an old requirement revision does not automatically prove the new revision.

### 5.4. Retired tests

Retired tests need:
- Retirement rationale.
- Linked requirement or risk.
- Replacement test if any.
- Effective version.
- Impact on coverage objectives.

Do not delete execution history of retired tests. Historical reports and current reports must use their proper baselines.

### 5.5. Orphan tests and orphan requirements

- **Orphan test:** a test lacking any recorded requirement, risk, rule, or testing rationale.
- **Untested requirement:** an in-scope requirement lacking linked tests.
- **Uncovered objective:** a requirement with linked tests where important conditions/rules remain missing.
- **Unexecuted test:** an approved test lacking execution results in the run.

Separate these gap categories to know whether to fix design, add traceability, or schedule execution.

## 6. Bidirectional traceability from requirements to tests

### 6.1. Forward traceability

Forward traceability answers: which tests verify each requirement?

Examples:
- REQ-AUTH-01 → TC-AUTH-001, TC-AUTH-002.
- REQ-AUTH-02 → TC-AUTH-003, TC-AUTH-004, TC-AUTH-005.
- REQ-LOCK-01 → TC-LOCK-001 to TC-LOCK-004.

One requirement may link to multiple tests to cover positive, negative, boundary, and state transition cases.

### 6.2. Backward traceability

Backward traceability answers: which requirement, risk, or rule does each test exist to verify?

This catches orphan tests, duplicate tests, and obsolete tests. If a test lacks a requirement source, record clear rationale such as exploratory test, regression test for a known defect, security control, or compatibility requirement.

### 6.3. Traceability matrix

| Requirement | Coverage objective | Test ID | Design status | Execution status | Evidence |
|---|---|---|---|---|---|
| REQ-LOGIN-01 | Valid credentials | TC-LOGIN-001 | APPROVED | PASS | RUN-2026-01 |
| REQ-LOGIN-01 | Wrong password | TC-LOGIN-002 | APPROVED | FAIL | RUN-2026-01 |
| REQ-LOCK-01 | Wrong attempt at lock threshold | TC-LOCK-001 | APPROVED | NOT RUN | — |
| REQ-LOCK-01 | Login while locked | TC-LOCK-002 | READY | BLOCKED | RUN-2026-01 |
| REQ-RESET-01 | Expired token | — | GAP | NOT RUN | — |

The matrix shows LOGIN has tests and executed, with one `FAIL`. LOCK has tests still `NOT RUN`/`BLOCKED`. RESET lacks tests altogether. Looking only at total test count or pass rate easily misses these gaps.

### 6.4. Many-to-many relationships

One requirement can be verified by multiple tests. One test can verify multiple requirements if expected results are independent and clearly traceable. However, avoid linking one test to too many requirements just to boost coverage. Each link needs concrete assertions proving the test checks that requirement.

### 6.5. Tracing through risks and defects

A traceability chain can follow:

~~~text
Requirement
   |
   v
Business rule / risk
   |
   v
Coverage objective
   |
   v
Test condition
   |
   v
Test case
   |
   v
Test run
   |
   v
Actual result + evidence
   |
   v
Defect / release decision
~~~

Defects can link back to test runs, test cases, requirements, and risks. Once a defect is fixed, regression tests should keep links to the defect to prove the fix was re-verified.

## 7. Evaluating coverage with test design techniques

### 7.1. Equivalence partitioning

Equivalence partitioning divides an input domain into groups expected to behave similarly. To evaluate design coverage:
1. Identify input domain.
2. Separate valid and invalid partitions.
3. State assumptions explaining why values in a partition behave identically.
4. Select a representative per key partition.
5. Link each partition to test cases.
6. Document untested partitions and rationale.

Example valid registration age from 18 to 65:
- Below 18: invalid partition.
- 18 to 65: valid partition.
- Above 65: invalid partition.
- Non-numeric or missing value: separate invalid partition if contract distinguishes it.

A test for age 30 does not automatically cover partitions below 18 or above 65.

### 7.2. Boundary values

For the 18 to 65 domain, values to examine:
- 17, 18, 19.
- 64, 65, 66.

Coverage must specify which boundaries have tests. One test at 30 does not prove boundary coverage. If limits involve time, file size, retry count, or currency, specify units and rounding before picking boundary values.

### 7.3. Decision tables

For multi-condition rules, list conditions and actions to identify rules needing tests. For instance, report access depends on role, tenant match, and account status. Design reviews should check:
- Every rule has a clear outcome.
- Impossible combinations are flagged.
- Precedence or conflict rules are described.
- Test cases link to each rule requiring coverage.
- Untested rules are explicitly stated.

Test case count does not substitute for rule coverage count.

### 7.4. State transitions

For state machines, coverage can be measured via:
- State coverage: was every required state reached?
- Transition coverage: does every valid transition have a test?
- Invalid transition coverage: do critical forbidden transitions have tests?
- Event coverage: were trigger events tested?
- Transition pair/path coverage: do critical transition sequences have tests?

A test going only `CREATED → PAID` does not prove `CANCELLED`, `REFUNDED`, or invalid transitions are covered.

### 7.5. Parameter combinations

When multiple parameters yield many combinations, use:
- Pairwise testing so every pair of values combines at least once.
- t-way testing for critical multi-parameter interactions.
- Orthogonal arrays or covering arrays where appropriate.
- Risk-based selection to add special combinations.

Reports must state chosen combination strength, value sets, and exclusion constraints. Pairwise does not prove all combinations were checked; high-risk interactions still need dedicated tests.

### 7.6. Risk-based testing

For each risk scenario, record:
- Failure mode.
- Cause or trigger condition.
- Impact.
- Likelihood or exposure.
- Existing controls.
- Test objective.
- Test ID.
- Execution evidence.
- Residual risk.

High risks may require multiple tests across multiple levels and multiple runs. A test designed for a high risk that has not executed is not proof the risk is controlled.

## 8. Evaluating readiness before execution

### 8.1. Readiness criteria

A test case should move to `READY` only when:
- Design has been reviewed or approved per process.
- Requirements and expected results have no material ambiguity.
- Preconditions can be established.
- Test data can be created or restored.
- Environment and dependencies are ready.
- Steps are executable.
- Expected results are observable.
- Automation or manual procedure is ready.
- Executors know how to collect evidence.
- No known blockers prevent running the test.

`READY` means ready to run, not already executed.

### 8.2. Test data readiness

Check:
- Data types and distribution are accurate.
- IDs or keys do not collide.
- Access permissions suffice.
- Data can be reset or regenerated.
- Fixture version is recorded.
- Sensitive data follows policy.
- Tests do not depend on data implicitly created by other tests.

### 8.3. Environment readiness

Check:
- Correct build.
- Correct feature flags.
- Services/dependencies operational.
- Network and credentials ready.
- Clock/timezone appropriate.
- Queues or databases in expected initial state.
- Monitoring and logs accessible.
- Environment free from interference by other tests.

If readiness fails, record `BLOCKED` and the root cause. Never mark a test `PASS` just because it cannot run yet.

### 8.4. Automation readiness

An automated test may be designed yet unexecutable because:
- Script is incomplete.
- Locators or API clients are unstable.
- Fixtures are missing.
- Secrets/configs are not provisioned.
- Test runner lacks environment support.
- Assertions are unreliable.

Track automation implementation separately from test design status and execution status. Manual test cases can still be `READY` if execution procedures are clear.

## 9. Evaluating execution evidence

### 9.1. Minimum evidence

An execution result should include:
- Test ID and version.
- Run ID.
- Build/commit.
- Environment.
- Timestamp.
- Actor or automation runner.
- Input/test data reference.
- Actual result.
- Expected result or assertion outcome.
- Status.
- Artifacts/logs where needed.

### 9.2. PASS requires actual results

Never mark `PASS` simply because:
- Script exited with code 0 while assertions did not run.
- Test runner reported "completed" without recording assertions.
- No exception occurred yet expected state was unverified.
- Test was skipped conditionally.
- Test found no data and had no assertion guarding against empty datasets.
- Report shows only total test count without test-level results.

`PASS` must carry evidence supporting the test case's expected result.

### 9.3. FAIL must be categorized

`FAIL` can result from:
- Product defect.
- Wrong test data.
- Test script defect.
- Environment failure.
- Incorrect requirement/expected result.
- Timing or synchronization issue.

Do not edit a test to turn `FAIL` into `PASS` without determining the root cause. If expected results were wrong due to a requirement change, update the design with proper versioning and review.

### 9.4. BLOCKED, SKIPPED, and INCONCLUSIVE

| Status | Required record |
|---|---|
| BLOCKED | Blocker, owner, dependency, and unblock condition |
| SKIPPED | Reason, approver, impact scope |
| INCONCLUSIVE | Missing evidence, cause, and follow-up verification step |
| ABORTED | Stop point, reason, data state after stopping |
| NOT RUN | Reason not run, priority, and schedule |

These statuses are not `PASS`. If included in execution coverage calculations, specify the rule and report counts separately.

### 9.5. Reruns and retests

When rerunning:
- Preserve old execution history.
- Create a new execution ID.
- Record new build and environment.
- Link defects if any.
- Distinguish retest verifying a fix from regression testing checking side effects.
- Never overwrite old `FAIL` results with a new `PASS` without preserving history.

One test case may have many execution results. Release reports must specify which run counts—for instance, the latest run on the candidate build or the run in the target environment.

## 10. Example: coverage for an account lockout feature

Suppose the requirement states:
- Account locks after 5 consecutive wrong login attempts.
- Successful login before the fifth wrong attempt resets the counter.
- While locked, login creates no session.
- After 15 minutes, the account unlocks automatically per policy.

### 10.1. Coverage objectives

| Objective | Technique | Test ID |
|---|---|---|
| Valid login | Positive partition | TC-LOCK-001 |
| 4 wrong attempts, not yet locked | Boundary below threshold | TC-LOCK-002 |
| 5th wrong attempt | Boundary at threshold | TC-LOCK-003 |
| 6th wrong attempt after lock | Negative/state | TC-LOCK-004 |
| Valid login before threshold resets counter | State transition | TC-LOCK-005 |
| Login while locked | Invalid transition | TC-LOCK-006 |
| Unlock after 15 minutes | Time boundary | TC-LOCK-007 |
| Valid login after unlock | Recovery/positive | TC-LOCK-008 |

If lockout rules also cover tenant, IP, or MFA, add separate objectives. The list above covers only the stated rules.

### 10.2. Design status

Suppose all 8 test cases are written and reviewed:
- 8/8 objectives have approved tests.
- Design coverage for this objective set is 100%.
- Test data and environment are ready for 6 tests.
- Two tests are waiting on clock control and an account reset fixture.

One cannot declare all 8 tests `READY` simply because design coverage reached 100%.

### 10.3. Execution status

In one run:
- TC-LOCK-001: PASS.
- TC-LOCK-002: PASS.
- TC-LOCK-003: FAIL.
- TC-LOCK-004: NOT RUN.
- TC-LOCK-005: PASS.
- TC-LOCK-006: BLOCKED.
- TC-LOCK-007: NOT RUN.
- TC-LOCK-008: NOT RUN.

Then:
- 8 test cases designed.
- 8 test cases approved.
- 5 tests have execution attempts if counting `BLOCKED`.
- 4 tests have final `PASS`/`FAIL` verdicts.
- 3 `PASS` and 1 `FAIL`.
- 3 `NOT RUN`.
- 1 `BLOCKED`.

Pass rate among final verdicts is `3/(3+1) = 75%`. Completion rate by final verdicts is `4/8 = 50%`. If execution attempt coverage includes `BLOCKED`, it is `5/8 = 62.5%`. Reports must state formulas; never call all three metrics by one label "coverage".

### 10.4. Accurate conclusions

We can conclude:
- Design for the 8 in-scope objectives is approved.
- Only part of the tests have verdicts.
- One failure needs investigation.
- Several tests remain unexecuted and one is blocked.
- Evidence is insufficient to confirm the full account lockout rules work properly.

Never conclude the requirement PASSED merely because design coverage is 100%.

## 11. Example: traceability of an authorization API

Suppose a profile-reading API has requirements:
- Users read only profiles in their own tenant.
- Admins can read profiles within their granted scope.
- Locked users cannot access profiles.
- Responses do not expose sensitive fields.

Matrix:

| Requirement | Test case | Expected assertion | Execution |
|---|---|---|---|
| AUTH-TENANT-01 | TC-AUTH-001 | Tenant A reads profile A successfully | PASS |
| AUTH-TENANT-01 | TC-AUTH-002 | Tenant A reading profile B is rejected | PASS |
| AUTH-ADMIN-02 | TC-AUTH-003 | In-scope admin can read | NOT RUN |
| AUTH-ADMIN-02 | TC-AUTH-004 | Out-of-scope admin is rejected | NOT RUN |
| AUTH-USER-03 | TC-AUTH-005 | Locked user cannot access | BLOCKED |
| DATA-MASK-04 | TC-DATA-001 | Sensitive fields absent | FAIL |

Requirement `DATA-MASK-04` has a test that ran and `FAIL`ed. `AUTH-ADMIN-02` has test designs not yet run. `AUTH-USER-03` had an execution attempt that was `BLOCKED`. Reports must highlight these distinct situations so the team knows whether to fix the product, remove blockers, or schedule execution.

## 12. Risk-based coverage and execution prioritization

### 12.1. Not all tests carry the same priority

Priorities can rely on:
- Impact if a defect occurs.
- Likelihood.
- Exposure or affected user count.
- Defect detectability.
- Recovery difficulty.
- Regulatory rules or customer commitments.
- Component churn.
- Defect history.

A simple risk rating scale can be used, provided rules are documented. Never let aggregate scores hide a severe failure mode.

### 12.2. Prioritizing execution by risk

A reasonable order could be:
1. High-impact safety/security/financial/data integrity scenarios.
2. Business-critical workflows.
3. Major changes or components with defect history.
4. Boundaries and negative paths with substantial consequences.
5. Supported compatibility/platform variants.
6. Lower-risk or rarely used scenarios.

Actual ordering depends on release objectives and schedules. If high-risk tests are `BLOCKED` or `NOT RUN`, raise them as residual risks in the release decision.

### 12.3. Risk coverage and execution coverage are distinct metrics

A risk may have designed tests that have not run yet. Then:
- Risk design coverage: testing plan exists.
- Risk execution coverage: tests ran with evidence.
- Risk outcome: results and residual risk.

Do not mark a risk mitigated solely because test cases were written.

### 12.4. Accepting residual risk

If a test cannot run before release:
- Document the risk and impact.
- Document why it did not run.
- Document workarounds or compensating controls.
- Record the authorized risk acceptor.
- Record deadline or follow-up trigger.
- Specify which tests run post-release if permitted.

Accepting risk is a governance decision with an accountable owner; testers never unilaterally convert `NOT RUN` to `PASS`.

## 13. Coverage by level and environment

### 13.1. Unit, integration, system, and acceptance

One requirement can be verified across multiple levels:
- Unit tests verify local logic.
- Integration tests verify coordination across components.
- System tests verify behavior across boundaries.
- Acceptance tests verify business goals with stakeholders.

A requirement with passing unit tests does not automatically prove integration or end-to-end works. Matrices must record which level provides evidence for each part of the requirement.

### 13.2. Platform and configuration coverage

If the product supports multiple browsers, OSes, roles, tenants, or feature flags:
- Define the supported configuration matrix.
- Select combinations by usage and risk.
- Link tests to each combination.
- Record executed configurations.
- Record unexecuted ones.

A test passing on Chrome does not prove Firefox or Safari meets requirements if those browsers are in support scope.

### 13.3. Environment coverage

Environments may include:
- Local.
- CI.
- Test integration.
- Staging.
- Production-like.
- Production synthetic/monitoring.

Not every test needs to run in every environment. Choose by risk and objective. Evidence must specify the environment, avoiding using local results to represent production when conditions differ significantly.

## 14. Managing test suites when requirements change

### 14.1. Impact analysis

When a requirement or business rule changes:
1. Identify requirement ID and revision.
2. Locate directly linked tests.
3. Locate tests linked via rules, states, data models, or dependencies.
4. Review expected results and test data.
5. Review automation and fixtures.
6. Determine whether past execution evidence remains valid.
7. Update coverage objectives and reports.

### 14.2. Preventing old tests from creating phantom coverage

An old test may continue passing while no longer testing the current requirement. For example, lockout threshold changes from 5 to 3 attempts while the old test still tests the fifth attempt. The test passes, yet it is outdated relative to the requirement.

Version requirements and test designs, flagging tests for review whenever sources change.

### 14.3. Regression selection

Select regression tests based on:
- Changed components.
- Dependencies and integration boundaries.
- Related requirements.
- Risk and defect history.
- Affected coverage objectives.
- Tests likely to catch regressions.

Do not select tests merely because they run fast or passed before.

## 15. Clear coverage reporting

### 15.1. Reports should include multiple metrics

A useful report can include:

| Metric | Example value | Interpretation |
|---|---:|---|
| Requirements in scope | 20 | Requirement denominator |
| Requirements linked to tests | 18 | 2 requirements lack tests |
| Coverage objectives | 50 | Conditions/rules/boundaries identified |
| Objectives with approved tests | 45 | 5 objectives still have gaps |
| Approved test cases | 62 | Test designs approved |
| Ready test cases | 55 | Executable |
| Selected for run | 50 | Subset chosen for run |
| PASS | 35 | Passing verdicts |
| FAIL | 5 | Failing verdicts |
| BLOCKED | 4 | Blocked attempts |
| NOT RUN | 6 | Not yet attempted |
| Pass rate | 87.5% | `35/(35+5)` |
| Execution completion | 80% | `(35+5)/50` |
| Design objective coverage | 90% | `45/50` |

Figures are illustrative. Always display numerators/denominators, definitions, and snapshot timestamps. Never divide 35 PASS by 62 approved tests and label it run pass rate when only 50 tests were selected.

### 15.2. Separating design dashboards and execution dashboards

Design dashboards can show:
- Requirements with linked tests.
- Objectives with tests.
- Tests in DRAFT/IN_REVIEW/APPROVED/READY.
- Orphan tests.
- Coverage gaps.
- Risks lacking tests.

Execution dashboards can show:
- Selected tests.
- PASS/FAIL.
- BLOCKED/SKIPPED/INCONCLUSIVE/NOT RUN.
- Completion rate.
- Pass rate.
- Defects and reruns.
- Build/environment/run ID.

Do not mix statuses into one chart if viewers cannot distinguish design status from execution status.

### 15.3. Highlighting gaps rather than hiding them

Reports should explicitly display:
- Requirements without tests.
- Objectives without tests.
- Unapproved tests.
- Unready tests.
- NOT RUN tests.
- BLOCKED tests.
- INCONCLUSIVE tests.
- FAIL tests.
- Risks without execution evidence.
- Untested platforms.

A good report helps readers see what is proven and what remains unknown.

## 16. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating written tests as run tests | Execution coverage exaggerated | Separate design status and execution status |
| Treating APPROVED as PASS | Confuses design quality with product outcome | Record PASS only after valid execution |
| Counting only test cases | Misses uncovered conditions or rules | Track coverage objectives |
| Not defining denominators | Coverage percentages meaningless | Lock scope and snapshot |
| Dropping FAIL tests from execution denominator | Cosmetics over truth | Both PASS and FAIL are verdicts |
| Treating BLOCKED/SKIPPED as PASS | Masks unverified risks | Report separately with rationale |
| One-way traceability only | Orphan tests or untested requirements | Use forward/backward traceability |
| Linking one test to many requirements without assertions | Phantom coverage | Each link needs specific assertions |
| Testing only one representative value | Misses boundaries and invalid partitions | Use EP and boundary analysis |
| Checking only final state | Misses invalid transitions or events | Design state/transition coverage |
| Using pairwise for every risk | Misses multi-way interactions | Add t-way/risk-specific cases |
| Using risk scores to drop high-impact tests | Conceals severe risks | Review risks individually with approvals |
| Overwriting FAIL with PASS on rerun | Loses defect history | Store separate execution instances |
| Not versioning requirements/tests | Old tests may no longer apply | Version and run impact analysis |
| Using unit PASS as E2E proof | Misses integration failures | Track coverage by test level |
| Not recording environment | Unreproducible results | Link build/config/environment |
| Not saving actual results | PASS cannot be verified | Save evidence and assertion outcomes |
| Collapsing all statuses to DONE | Unclear whether designed or run | Use distinct lifecycle statuses |

## 17. Design and execution evaluation workflow

1. **Lock requirement baseline:** confirm requirements, revisions, business rules, and scope.
2. **Decompose coverage objectives:** conditions, decisions, equivalence partitions, boundaries, transitions, parameters, and risks.
3. **Define test conditions:** describe conditions needing verification.
4. **Write test cases:** inputs, preconditions, actions, expected results, and post-checks.
5. **Establish traceability links:** requirement/risk/rule ↔ objective ↔ test ID.
6. **Review design adequacy:** check correctness, completeness, clarity, and feasibility.
7. **Set design status:** DRAFT, IN_REVIEW, APPROVED, READY, or workflow status.
8. **Prepare execution:** build, environment, test data, credentials, and automation.
9. **Select test run:** pick suites, platforms, and risk priorities.
10. **Execute:** create separate execution records per test/run.
11. **Collect evidence:** actual results, logs, traces, screenshots, and artifacts.
12. **Classify results:** PASS, FAIL, BLOCKED, SKIPPED, INCONCLUSIVE, or ABORTED.
13. **Calculate coverage:** state numerators, denominators, scope, and formulas clearly.
14. **Analyze gaps:** requirements/objectives lacking tests, unrun tests, and risks lacking evidence.
15. **Decide next steps:** add designs, clear blockers, run tests, fix defects, or accept residual risks with approval.
16. **Update traceability:** link defects, retests, releases, and requirement revisions.

## 18. Practical templates

### 18.1. Coverage objective template

| Field | Content |
|---|---|
| Objective ID | COV-LOGIN-001 |
| Requirement ID | REQ-LOGIN-01 |
| Rule/condition | Wrong password at lockout threshold |
| Technique | Boundary value / state transition |
| Expected behavior | Account moves to LOCKED, no session created |
| Risk | High |
| Required platform | API / Web |
| Test IDs | TC-LOCK-003, TC-LOCK-006 |
| Design status | APPROVED |
| Execution status | Partially executed |

### 18.2. Test case template

| Field | Content |
|---|---|
| Test ID | TC-LOCK-003 |
| Requirement ID | REQ-LOCK-01 |
| Objective ID | COV-LOGIN-001 |
| Title | Lock account on fifth wrong login attempt |
| Preconditions | Active account, counter = 4 |
| Input | Invalid credentials |
| Steps | Submit login request |
| Expected response | Authentication rejected per contract |
| Expected state | Account = LOCKED |
| Negative assertion | No session created |
| Evidence | API response, account state, audit event |
| Design status | APPROVED |
| Execution status | NOT RUN |

### 18.3. Execution record template

| Field | Content |
|---|---|
| Execution ID | EX-2026-001 |
| Test ID/version | TC-LOCK-003/v2 |
| Run ID | RUN-2026-01 |
| Build | Commit/build identifier |
| Environment | Staging |
| Test data | Fixture version/reference |
| Executor | Tester/automation runner |
| Start/end | Timestamp |
| Actual result | Observed description |
| Status | PASS / FAIL / BLOCKED / ... |
| Evidence | Log, trace, screenshot, report |
| Defect ID | If FAIL due to product defect |

### 18.4. Traceability matrix template

| Requirement | Objective | Test IDs | Design state | Run state | Gap/defect |
|---|---|---|---|---|---|
| REQ-01 | OBJ-01 | TC-001, TC-002 | APPROVED | PASS, FAIL | DEF-101 |
| REQ-02 | OBJ-02 | TC-003 | READY | NOT RUN | Awaiting execution |
| REQ-03 | OBJ-03 | — | GAP | NOT RUN | Missing test design |

### 18.5. Coverage summary template

| Coverage dimension | Numerator | Denominator | Result |
|---|---:|---:|---:|
| Requirement linked | 18 | 20 | 90% |
| Objective designed | 45 | 50 | 90% |
| Test approved | 62 | 70 | 88.6% |
| Execution verdict | 40 | 50 | 80% |
| PASS among verdicts | 35 | 40 | 87.5% |
| High-risk objectives executed | 8 | 10 | 80% |

Always accompany with column definitions and exclusion rationale. Numbers here illustrate reporting structure only.

## 19. Pre-handover checklist

### Design

- [ ] Requirement baseline and scope defined.
- [ ] Each requirement has appropriate coverage objectives.
- [ ] Key conditions, rules, and exceptions decomposed.
- [ ] Equivalence partitions include valid and invalid classes.
- [ ] Boundaries include near-edge test points.
- [ ] Decision tables cover critical rules.
- [ ] State transitions include state and transition objectives.
- [ ] Parameter combinations have clear selection methods and constraints.
- [ ] High risks have test objectives.
- [ ] Test cases include inputs, preconditions, steps, and expected results.
- [ ] Expected results are observable and evaluable.
- [ ] Tests link to requirements/rules/risks.
- [ ] Orphan tests and orphan requirements reviewed.
- [ ] Design status and readiness status separated.

### Execution

- [ ] Build, environment, and test data recorded.
- [ ] Test run has ID and timestamp.
- [ ] Each test has its own execution record.
- [ ] PASS has actual results and evidence.
- [ ] FAIL categorized and linked to defects where appropriate.
- [ ] BLOCKED/SKIPPED/INCONCLUSIVE have reasons.
- [ ] NOT RUN kept visible in reports.
- [ ] Reruns do not overwrite history.
- [ ] Requirement revisions reconciled with test versions.
- [ ] Tests ran on required platforms/configurations.

### Coverage and reporting

- [ ] Denominator and snapshot scope defined.
- [ ] Requirement coverage separated from execution coverage.
- [ ] Design coverage separated from pass rate.
- [ ] PASS and FAIL counted as verdicts in completion calculation.
- [ ] BLOCKED and SKIPPED reported separately.
- [ ] Coverage by condition, boundary, transition, and risk reviewed.
- [ ] Risk-weighted coverage has documented weighting rules.
- [ ] Forward and backward traceability both verifiable.
- [ ] Gaps and residual risks displayed.
- [ ] Conclusions do not equate designed tests with run tests.

## Conclusion

Adequate test design and test execution are two distinct layers of evidence. Design shows the team has defined how to check requirements, rules, boundaries, states, and risks. Execution shows how the actual system responded on a concrete build, environment, and dataset. An approved test is not a PASS; a fully executed test suite does not guarantee the right conditions were covered.

Define baselines and coverage objectives before calculating percentages. Track requirement coverage, test design coverage, execution coverage, completion rate, and pass rate separately; publish numerators, denominators, and BLOCKED/SKIPPED/NOT RUN counts. Maintain bidirectional traceability from requirements to objectives, test cases, execution records, and evidence. When changes, defects, or unrun tests arise, update links and residual risks so reports accurately reflect what was designed, what was verified, and what remains unknown.
