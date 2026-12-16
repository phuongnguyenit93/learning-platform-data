# Distinguishing Pass, Fail, Blocked, and Not Run

## Learning Objectives

After this lesson, learners can:

1. Explain the meaning of the four test result statuses: PASS, FAIL, BLOCKED, and NOT RUN.
2. Select a status based on evidence and execution conditions, rather than relying solely on colors or tool messages.
3. Distinguish a test result from a defect status, a work item status, and a release conclusion.
4. Aggregate results at the test case, test suite, and test cycle levels without losing important information.
5. Handle interrupted tests, flaky tests, reruns, retests, and regression tests.
6. Log defects with clear steps to reproduce, expected result, actual result, environment, and evidence.
7. Report progress, tested scope, and remaining risks honestly.

## 1. Why Is It Necessary to Distinguish Result Statuses?

When running a test suite, a team often sees indicators such as green, red, warning icons, or summary numbers. However, a test that could not run because the environment lost connectivity is different from a test that executed and detected incorrect behavior. A test that has not yet been scheduled for execution is also different from a test blocked by missing data.

If every non-green case is grouped under FAIL, the report exaggerates the defect count and fails to show whether the team needs to fix the product or restore the environment. Conversely, if every transient error is marked PASS after a retry, the report hides instability and actual risk.

The four basic statuses help answer four questions:

- **PASS:** the test executed validly and the result meets the expected criteria.
- **FAIL:** the test executed enough to evaluate and the actual result violates the expected result or defined criteria.
- **BLOCKED:** the test cannot start or complete evaluation because an essential condition is not ready.
- **NOT RUN:** the test has not been executed within the cycle or reporting scope.

The status must reflect what actually happened. A test can be BLOCKED even when no product defect has been proven. A test can be NOT RUN because it is not yet in the plan. A test can FAIL even when the environment is completely healthy. Accurate classification helps select the appropriate next action.

## 2. PASS

A test is marked PASS when:

1. The test executed according to the defined scope and conditions.
2. Required data, environment, and preconditions are valid.
3. The actual result is observed from an appropriate source.
4. All required assertions or evaluation criteria pass.
5. There is no evidence that a critical part of the test was skipped or distorted.

For example, a test creates an order for an active product with sufficient inventory. The API returns a success response, the order is saved with the correct customer, quantity, and total amount, and inventory changes according to the rules. If all test criteria pass, the result is PASS.

### 2.1. PASS Only Applies Within the Tested Scope

PASS does not mean:

- The entire product has no remaining defects.
- Every input combination has been tested.
- Every environment and configuration is correct.
- Requirements outside the test scope have been verified.
- A single successful run proves the test is always stable.

For example, a passing login test with an ACTIVE account does not prove that a locked account will be rejected. The test only provides evidence for that specific scenario.

### 2.2. PASS Requires Evidence

Depending on the test type, evidence may include:

- Test ID, run ID, and build under test.
- Input and initial state.
- Actual response or return value.
- Assertion results.
- Record ID or correlation ID.
- Required logs, traces, or screenshots.

Do not mark PASS just because the test did not throw an exception. If the objective is to verify the total amount, assert on the total amount; if the objective is to verify that no duplicate order is created, check the order count or corresponding status.

## 3. FAIL

A test is marked FAIL when the test check executed under conditions valid enough to evaluate, but the actual result does not meet the expected result or defined criteria.

Examples:

- The API returns HTTP 200, whereas the contract requires 201 for a create operation.
- An unauthorized user can still access an administrative report.
- The actual total is 220,000 VND, while the valid rules and data yield 200,000 VND.
- The system creates two orders for a request with the same idempotency key.
- A login session remains valid after the confirmed expiration time.

### 3.1. FAIL Does Not Mean the Root Cause Is Already Known

FAIL is the outcome of a test check. It does not by itself prove which line of code or component contains the root cause.

For example, a test API returning 503 may be related to:

- A gateway routing error.
- Application unavailability.
- Unresponsive database or dependent service.
- Incorrect endpoint configuration.
- Product error-handling policy violating requirements.

If the test is checking the normal order creation flow and an out-of-scope dependency goes down before the test starts, BLOCKED may be more appropriate. If the test intentionally simulates a dependency timeout and requires the product to handle it safely, an incorrect product reaction can be FAIL.

### 3.2. When Should a Defect Be Created?

When FAIL has evidence of a product discrepancy, the team usually creates or updates a defect. A defect record should link to:

- Test case and test run.
- Build, environment, and configuration.
- Data and steps to reproduce.
- Expected result and actual result.
- Logs, traces, screenshots, or responses.
- Impact and risk level.

If the cause is not yet clear, a failure requiring investigation can still be logged. Do not assert a root cause when the evidence does not yet support that conclusion.

### 3.3. A Test Can FAIL Because the Test Code Is Wrong

Incorrect assertions, outdated expected results, or improper setup can make a test red even when the product meets requirements. Once it is verified that the test basis or test code is wrong, classify it as a test issue and fix the test. Do not create a product defect solely based on a red pipeline.

## 4. BLOCKED

BLOCKED means the test cannot be executed or cannot complete evaluation because an essential condition is not ready. The test has not yet produced enough evidence to conclude whether the product behavior is PASS or FAIL for that objective.

Examples:

- The test runner cannot connect to the environment before sending a request.
- The required test account has not been granted permissions.
- A mandatory fixture cannot be created.
- A sandbox service outside the test scope is down.
- The build has not been deployed to the target environment.
- Mandatory data or certificates are missing.

### 4.1. How Does BLOCKED Differ from FAIL?

The difference lies in the ability to evaluate:

- With FAIL, the test executed enough to compare actual with expected and detect a discrepancy.
- With BLOCKED, the test cannot produce a reliable comparison because a prerequisite condition is not met.

Do not automatically turn BLOCKED into FAIL just because the test runner displays red. Likewise, do not turn FAIL into BLOCKED just because the team does not yet know the cause.

### 4.2. Specify the Cause and Unblocking Condition

A useful BLOCKED status should state:

- Which condition is not met.
- Evidence showing that condition is not met.
- The affected test scope.
- The person or team responsible for resolving it.
- What must be completed before rerunning.

Example:

**TC-ORDER-08 — BLOCKED**

- Objective: create an order when inventory is sufficient.
- Blocking condition: Inventory Service is not ready in the integration environment.
- Evidence: health check failed and the request never reached Order Service.
- Impact: order creation flow has not been evaluated.
- Next action: restore Inventory Service, verify readiness, and rerun the test.

Do not use vague notes such as "environment issue" when the specific service or condition can be named.

### 4.3. When Does BLOCKED Become FAIL?

If the primary test objective is to verify resilience when a dependency goes down, dependency unavailability is an intentional test condition. In that case, if the product reacts incorrectly according to the oracle, the test must FAIL.

Scope and test basis determine the conclusion. The same infrastructure incident can be a cause for BLOCKED in a normal functional test, yet a valid input condition in a resilience test.

## 5. NOT RUN

NOT RUN means the test has not been executed in the current cycle, build, or reporting scope.

Examples:

- The test was not included in the sprint plan.
- The test belongs to a platform not included in the current build.
- The team has not started running the test yet.
- The test is scheduled for a later phase.
- Testing scope was limited per a documented decision.

NOT RUN does not state that the test cannot run. It only describes that no execution has occurred within the scope being reported.

### 5.1. NOT RUN vs. BLOCKED

| Situation | Appropriate Status |
| --- | --- |
| Test has not been scheduled for execution | NOT RUN |
| Test is in the plan but its turn has not come yet | NOT RUN |
| Test is requested to run but lacks a required account | BLOCKED |
| Test starts but the runner cannot connect before execution | BLOCKED |
| Test executed and actual violates expected | FAIL |
| Test executed and all criteria pass | PASS |

If a test is marked skipped by a framework, determine whether the skip is a planned decision or due to an environmental condition. Reports may use SKIPPED as a separate technical label, but it must map clearly to NOT RUN or an equivalent status per team convention.

### 5.2. NOT RUN Requires a Reason

A list of NOT RUN tests without reasons leaves readers unaware whether tests were intentionally omitted or forgotten.

Record:

- Reason for not executing.
- Excluded scope.
- Person or role who made the decision.
- Condition or milestone for later execution.
- Remaining risk due to lack of evidence.

Do not count NOT RUN as PASS in the pass rate. Do not silently remove important tests from the denominator to make reports look better.

## 6. Comparing the Four Statuses

| Status | Executed? | Can Conclude Correct/Incorrect? | Next Action |
| --- | --- | --- | --- |
| PASS | Yes | Yes, within test scope | Store evidence and continue with remaining scope. |
| FAIL | Enough to evaluate | Discrepancy found requiring investigation | Log defect/failure, assess risk, and retest after fix. |
| BLOCKED | Incomplete or unable to evaluate | Cannot conclude behavior yet | Remove blocking condition and rerun. |
| NOT RUN | No | No evidence yet | Schedule, confirm exclusion, or document risk. |

~~~mermaid
flowchart TD
    A["A test is included in the reporting scope"] --> B{"Executed enough to evaluate?"}
    B -->|"No"| C{"Is an essential condition blocking?"}
    C -->|"Yes"| D["BLOCKED"]
    C -->|"No"| E["NOT RUN"]
    B -->|"Yes"| F{"Does actual meet expected and criteria?"}
    F -->|"Yes"| G["PASS"]
    F -->|"No"| H["FAIL"]
    D --> I["Record reason and next condition"]
    E --> I
    H --> J["Record evidence and defect/failure"]
    G --> K["Store PASS evidence"]
~~~

The diagram is a basic classification model. For tests interrupted mid-execution or lacking evidence, the team may need an additional technical status such as INCONCLUSIVE. If the tool supports this status, define it clearly and do not arbitrarily merge it into PASS or FAIL.

## 7. Distinguishing Test Result from Defect Status and Work Status

A test case can FAIL in one run, then PASS when rerun after a fix. The related defect has its own lifecycle: Open, In Progress, Fixed, Ready for Retest, Closed, or Reopened depending on the team's workflow.

These status types answer different questions:

| Status Type | Question |
| --- | --- |
| Test result | Did the test check pass in this execution? |
| Defect status | What stage of resolution is the logged issue currently in? |
| Work item status | How is the development or testing work progressing? |
| Release decision | Does the build meet release criteria and an acceptable level of risk? |

Do not automatically close a defect just because a single rerun is PASS. Verify the fix, check the original reproduction conditions, and run appropriate regression tests. Similarly, an Open defect does not mean every related test in every build will FAIL.

## 8. Results at the Test Case, Test Suite, and Cycle Levels

### 8.1. Test Case Level

Each test case needs a status for each execution or test run. Do not overwrite old results on rerun; keep history to see that the first run was FAIL, the next run was PASS, or another run was BLOCKED.

Example:

| Test ID | Objective | Run 1 | Run 2 |
| --- | --- | --- | --- |
| AUTH-01 | Valid login | PASS | PASS |
| AUTH-02 | Wrong password rejected | FAIL | PASS after fix |
| AUTH-03 | Locked account | BLOCKED | PASS after fixture provisioned |
| AUTH-04 | Login on supported device | NOT RUN | NOT RUN |

Run 2 does not erase the historical meaning of Run 1. The first run detected the discrepancy, and the subsequent run provided new evidence after the fix.

### 8.2. Test Suite Level

A test suite aggregates the statuses of multiple test cases. Example:

| Status | Count |
| --- | ---: |
| PASS | 72 |
| FAIL | 8 |
| BLOCKED | 5 |
| NOT RUN | 15 |
| Total scope | 100 |

Looking at the table, the team knows 72 tests passed, 8 tests detected discrepancies, 5 tests were blocked, and 15 tests have not been executed.

Do not report only "72% PASS" without stating the denominator. Readers need to know whether the percentage is calculated over the total scope or over executed tests.

### 8.3. Test Cycle Level

A cycle report should state:

- Build and environment tested.
- Planned test scope.
- Counts by each status.
- Important defects.
- Blocked tests and causes.
- Unexecuted tests and reasons.
- Remaining risks.
- Recommendations or decisions required from an authorized person.

A good report helps readers understand what has been verified and what still lacks evidence.

## 9. Calculating and Interpreting Percentages

Percentages must be accompanied by the denominator and calculation rule.

Suppose we have:

- PASS = 72
- FAIL = 8
- BLOCKED = 5
- NOT RUN = 15
- Total scope = 100

**Execution rate** can be calculated as:

\[
\text{Execution rate} =
\frac{PASS + FAIL}{Total\ scope} \times 100\%
\]

In the example:

\[
\frac{72 + 8}{100} \times 100\% = 80\%
\]

**Pass rate over executed tests**:

\[
\text{Pass rate} =
\frac{PASS}{PASS + FAIL} \times 100\%
\]

In the example:

\[
\frac{72}{72 + 8} \times 100\% = 90\%
\]

The two percentages answer two different questions:

- Execution rate indicates how much of the scope has been evaluated.
- Pass rate indicates how many tests passed among those executed and classified as PASS/FAIL.

Do not use a 90% pass rate to claim that 90% of the entire scope passed. There are still 20 BLOCKED or NOT RUN tests that have not provided result evidence.

### 9.1. Do Not Merge BLOCKED and NOT RUN Without Losing Reasons

They can be grouped as "no execution result yet" in some reports, but the detailed table must still keep the two statuses separate:

- BLOCKED requires unblocking action.
- NOT RUN requires a scheduling decision or exclusion rationale.

The two statuses carry different risks and action owners.

### 9.2. Do Not Average Percentages with Different Denominators

If multiple test groups have different sizes, do not take a simple average of their pass rates to produce an overall percentage. Sum the PASS counts and the executed test counts, then recalculate using a unified denominator.

### 9.3. Percentages Do Not Replace Risk Analysis

One FAIL test in payment or authorization may matter more than many PASS tests in a low-risk UI area. Reports must combine counts, severity, impact scope, and untested areas.

## 10. Rerun, Retest, and Regression Testing

Rerunning activities serve different purposes.

### 10.1. Rerun

A rerun executes a test again, which may be used to verify stability or recheck an execution affected by a temporary condition.

When rerunning:

- Keep the first run's result.
- Record the build, environment, and data of each run.
- Record the retry count and reason.
- Do not keep only the final green result.
- Analyze if the result changes under the same conditions.

If the first run is FAIL and the second is PASS, the test may be flaky or the environment may have changed. Investigate rather than automatically deleting the FAIL run.

### 10.2. Retest

Retest verifies whether a defect has been fixed by rerunning the test or scenario associated with the logged defect.

Retest requires:

1. Identifying the defect and reproduction conditions.
2. Identifying the build containing the fix.
3. Re-preparing appropriate data and environment.
4. Rerunning the exact reproduction steps.
5. Comparing actual against the original expected result.
6. Updating the test result and defect status according to workflow.

If the defect no longer reproduces and evidence is sufficient, propose closing the defect per workflow. If it still reproduces, keep or reopen the defect.

### 10.3. Regression Test

Regression testing looks for unintended side effects caused by changes to code, configuration, or data. Regression scope may include:

- Tests directly related to the fixed area.
- Tests for dependent features.
- Tests for critical business flows.
- Tests with high regression risk.

Retest answers "Is the bug fixed?". Regression answers "Did the change break other behavior?". One test may serve both purposes, but reports should distinguish them clearly.

## 11. Flaky Tests and Unstable Results

A flaky test is a test that can produce different results across runs under seemingly equivalent conditions. Common causes:

- Race conditions or non-deterministic execution schedules.
- Shared data or test order dependency.
- Fixed waits instead of conditional waits.
- Unstable network or external services.
- Uncontrolled clocks, timezones, or randomness.
- Missing cleanup or leftover test state.
- Assertions too strict on order or varying values.

### 11.1. Do Not Automatically Ignore the First FAIL

A retry policy can temporarily reduce noise, but it can also mask defects. If a test FAILS and then PASSES on rerun:

- Keep both results.
- Compare timestamp, build, runner, data, and dependencies.
- Determine whether any condition changed.
- Check for races, timeouts, and side effects.
- Log a flaky test if not yet explained.

If the workflow has a separate FLAKY status, use it as an additional label or classification with history. Do not merge flaky into PASS without showing the failed run.

### 11.2. Flaky Tests Are Still Risks

A test that occasionally FAILS may reflect:

- A rare concurrency defect.
- A timeout bug that only surfaces under increased load.
- Shared data being overwritten.
- Improperly handled dependency failures.

Do not quarantine a test and forget about it. If temporarily excluding a test from a release gate, record the reason, owner, review deadline, and alternative verification method.

## 12. Handling Interrupted or Partially Executed Tests

A test may start, but the runner stops, the job times out, or connectivity drops before the final assertions complete.

Do not automatically mark PASS just because some initial steps ran. Also do not mark FAIL if there is no actual result violating the oracle.

Depending on tool convention:

- BLOCKED if external conditions prevented the test from completing evaluation.
- INCONCLUSIVE if observations exist but evidence is insufficient to conclude.
- NOT RUN if the test never actually started.

If the test completed its main assertions and then cleanup failed, record the functional result separately from the cleanup result. Do not let a cleanup error obscure the PASS/FAIL evidence of the main behavior.

### 12.1. Recording What Was Executed

For long tests, save checkpoints or step results:

| Step | Status | Evidence |
| --- | --- | --- |
| Data setup | PASS | Customer ID, product ID |
| Send request | PASS | Request ID, response |
| Verify order | Incomplete | Runner interrupted before query |
| Cleanup | NOT RUN | Resources still tagged with run ID |

The overall test status cannot be PASS because a key assertion did not complete. Record which parts ran and the conditions to continue.

## 13. Writing Useful Defect Reports

A defect report should help others understand the issue, reproduce it, assess its impact, and verify the fix.

### 13.1. Core Fields

| Field | Information to Record |
| --- | --- |
| Title | Brief description of the incorrect behavior and conditions under which it occurs. |
| ID | Unique defect identifier. |
| Environment | Relevant environment, device, browser, or configuration. |
| Build/version | Version where the bug can be reproduced. |
| Preconditions | Initial data and state. |
| Steps to reproduce | Specific, repeatable steps. |
| Expected result | Correct result per requirements or contract. |
| Actual result | What was actually observed. |
| Evidence | Logs, traces, request/response, screenshots, video, or data. |
| Reproducibility | Always occurs, intermittent, or occurred once. |
| Impact | Affected users, data, business flows, or systems. |
| Severity | Seriousness of the impact. |
| Priority | Handling priority based on product needs and schedule. |
| Workaround | Way to avoid or reduce impact if available. |
| Related tests | Related test cases, test runs, and regressions. |

### 13.2. Expected and Actual Must Be Specific

Do not write:

- Expected: works properly.
- Actual: does not work.

Instead write:

- Expected: for a VIEWER account, the admin report API returns 403 and no report content.
- Actual: the API returns 200 and the response contains report data.

Specific descriptions help readers understand the discrepancy without guessing.

### 13.3. Steps to Reproduce

Steps to reproduce should:

- Be numbered in sequence.
- State the required data.
- State the pre-action state.
- Not omit actions that determine the outcome.
- Be repeatable in the corresponding environment.

If the bug only occurs under load or timing conditions, clearly specify the load, worker count, time window, seed, or synchronization conditions required.

## 14. Severity and Priority

Severity and Priority are related but answer two different questions.

- **Severity:** how serious the impact is when the defect occurs.
- **Priority:** how urgently it should be addressed given product needs, timing, release scope, and resources.

Examples:

| Situation | Possible Severity | Possible Priority |
| --- | --- | --- |
| Users can view another user's sensitive data | Critical/High | Usually very high |
| A rarely used secondary feature displays the wrong icon | Low | May be low |
| An important report shows wrong figures on period-close day | High | May be very high due to timing |
| A rare bug on an unreleased experimental screen | Low/Medium | May be low if scope is limited |

Specific levels must follow the organization's scale and policy. Do not assign severity solely by reproduction frequency; a rare bug that causes data loss can be very severe.

## 15. Complete Defect Report Example

**Title:** VIEWER user can access the admin report API and receive report data.

**Environment:** Integration test, API build 245, permissions configured per role matrix version 3.

**Preconditions:**

- Account USER-VIEW-01 exists with role VIEWER.
- The account is logged in and its token is valid.
- An administrative report exists containing test data.

**Steps to reproduce:**

1. Log in as USER-VIEW-01.
2. Retrieve the session access token.
3. Send a GET request to the admin report endpoint.
4. Observe the HTTP status and response body.

**Expected result:**

- The API returns HTTP 403 per contract.
- The response does not contain administrative report data.
- No successful access is recorded.

**Actual result:**

- The API returns HTTP 200.
- The response body contains report data.

**Evidence:**

- Test ID: AUTHZ-REPORT-04.
- Run ID: RUN-4821.
- Request ID: REQ-4821-009.
- Request/response saved with token and sensitive data redacted.
- Trace ID linked to API logs.

**Reproducibility:** Reproduced 5/5 times on the same build and environment.

**Impact:** Users without administrative privileges can read report data.

**Severity/Priority:** High recommended per the team's authorization policy and security handling process.

**Related tests:** AUTHZ-REPORT-04; regression for ADMIN, EDITOR, and VIEWER roles.

This example states observations and recommended ratings. Final severity, priority, and root cause must be confirmed per team workflow.

## 16. Aggregating Results and Reporting Risk

A good test results report does not merely count PASS and FAIL. It must highlight unevaluated scope and key risks.

Example report:

| Metric | Count |
| --- | ---: |
| Total tests in scope | 100 |
| PASS | 72 |
| FAIL | 8 |
| BLOCKED | 5 |
| NOT RUN | 15 |
| Tests executed with PASS/FAIL conclusion | 80 |

Interpretation:

- 80/100 tests were executed and classified as PASS/FAIL.
- 72/80 executed tests passed, corresponding to a 90% pass rate.
- 5 tests were blocked due to environmental dependencies.
- 15 tests were not executed per cycle scope.
- 8 FAIL tests need defect and risk evaluation.

The report should also address:

- Are there any unresolved Critical/High defects?
- Which FAIL tests affect critical business flows?
- Are BLOCKED tests concentrated on one dependency or environment?
- Does NOT RUN include mandatory or high-risk tests?
- Did flaky tests or reruns alter results?
- What risks must be accepted or mitigated before release?

Do not make a release decision based solely on pass rate. Decisions must consider scope, severity, release criteria, remaining risk, and approval authority.

## 17. Anti-Patterns in Reporting Results

| Anti-Pattern | Consequence | Improvement |
| --- | --- | --- |
| Calling every red test a product defect | Confuses environment/test errors with behavioral bugs | Classify by execution conditions and oracle. |
| Calling unrunnable tests FAIL | Exaggerates defects, hides blocking conditions | Use BLOCKED and record the cause. |
| Calling unscheduled tests BLOCKED | Confuses planning with incidents | Use NOT RUN and record the reason. |
| Rerun PASS then deleting FAIL | Hides flaky tests or rare defects | Keep history of all runs. |
| Counting NOT RUN as PASS | Distorts pass rate | Keep denominator and statuses clear. |
| Reporting pass rate without denominator | Readers misinterpret completion level | State formula and counts. |
| Writing vague expected/actual | Hard to reproduce and verify | Use specific values, error codes, and states. |
| Assigning severity by gut feeling | Wrong remediation priority | Use agreed scales and impact criteria. |
| Closing a defect on a single green rerun | Fix and regression not verified | Retest, run regression, and update status per workflow. |
| Omitting build/environment | Cannot compare or reproduce | Attach version, config, and run ID. |
| Hiding blocked tests in summary reports | Conceals areas without evidence | Report BLOCKED separately with unblocking owner. |

## 18. Classification and Reporting Checklist

### Before Concluding a Status

- [ ] Test ID, run ID, build, and environment are identified.
- [ ] Test basis and expected result are clear.
- [ ] Verified whether the test executed enough to evaluate.
- [ ] Actual result and observation source are recorded.
- [ ] Environment conditions, data, and dependencies are checked.
- [ ] PASS, FAIL, BLOCKED, or NOT RUN is selected accurately according to definition.

### When Logging FAIL or a Defect

- [ ] Steps to reproduce are specific and repeatable.
- [ ] Expected and actual contain clear values or behaviors.
- [ ] Evidence includes appropriate request ID, trace, logs, or screenshots.
- [ ] Build, environment, and data are recorded.
- [ ] Impact, severity, and priority are assessed according to rules.
- [ ] Root cause is not asserted without evidence.

### When Reporting a Suite

- [ ] Total scope and counts per status are stated.
- [ ] Pass rate/execution rate formulas and denominators are explicit.
- [ ] BLOCKED and NOT RUN have separate reasons.
- [ ] Reruns and flaky tests are not concealed.
- [ ] Important defects and remaining risks are stated.
- [ ] Release decisions belong to the appropriate authorized role.

## 19. Practice Exercises

### Exercise 1 — Choosing the Right Status

A valid-login test was not included in the execution plan for this cycle. Should it be recorded as PASS, FAIL, BLOCKED, or NOT RUN? Why?

**Self-check hint:** NOT RUN because the test has not been executed and no blocking condition arose from a run. Record the reason for exclusion from scope and the remaining risk.

### Exercise 2 — Distinguishing BLOCKED and FAIL

An order-total calculation test cannot send a request because the database environment is not ready. How should this be concluded? What if the test is checking recovery capability when a database replica is intentionally stopped?

**Self-check hint:** For the normal total calculation test, BLOCKED because the entry condition is not met. For the resilience test, stopping the replica is a scenario condition; the product's reaction is compared against the oracle and may FAIL if it does not meet requirements.

### Exercise 3 — Interpreting Percentages

A suite has 40 PASS, 5 FAIL, 3 BLOCKED, and 2 NOT RUN. Calculate the execution rate and the pass rate over executed tests.

**Self-check hint:** Total scope is 50. Tests executed and classified as PASS/FAIL are 45. Execution rate = 45/50 = 90%. Pass rate = 40/45, approximately 88.89%. The three BLOCKED and two NOT RUN tests still lack a PASS/FAIL conclusion.

### Exercise 4 — Handling Reruns

A test FAILS on the first run due to a timeout and PASSES on the second run. Should the issue be closed and reported as a single PASS?

**Self-check hint:** No. Keep both results, compare environment, load, data, logs, and traces. Determine whether the timeout is flaky, infrastructure-related, or a product failure; if unclear, log the risk and assign an investigation owner.

### Exercise 5 — Writing a Defect Report

A VIEWER user calls the admin report API and receives HTTP 200 along with data. List the main fields of the defect report.

**Self-check hint:** Title describing the role and endpoint; build/environment; test account and redacted token; login and request steps; expected 403 with no data; actual 200 with data; request ID, trace/logs; authorization impact; reproducibility; severity/priority per policy; related tests.

## Takeaways to Apply

PASS, FAIL, BLOCKED, and NOT RUN describe different states of test evidence. PASS confirms tested criteria are met; FAIL confirms a discrepancy; BLOCKED indicates an essential condition prevented evaluation; NOT RUN indicates no execution occurred within the reporting scope.

Preserve per-run history, record build and environment explicitly, use grounded expected results, and store specific enough actual results. A trustworthy report must show what passed, what failed, what was blocked, and what was not executed. Only then can the team prioritize bug fixes, unblock dependencies, schedule testing, and evaluate release risk based on evidence.
