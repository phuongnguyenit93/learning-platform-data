# Skipped or Aborted Tests Do Not Provide the Same Evidence as Passed Cases

## Learning Objectives

A test report may display multiple statuses: PASS, FAIL, SKIPPED, ABORTED, BLOCKED, or NOT RUN. These statuses describe different facts about whether a test ran and how much evidence the team gathered. If a skipped or interrupted case is counted like a passed case, the report exaggerates verification coverage. Conversely, if every non-passing status is lumped into FAIL, the team may blame the product even though the test never actually checked the required behavior.

A PASS case provides evidence that mandatory steps and oracles were executed under recorded conditions and that the result matched the expected result. SKIPPED or ABORTED does not provide equivalent evidence. They may leave behind some useful observations, but they do not prove that the full objective of the case passed.

After this lesson, learners can:

- Distinguish PASS, FAIL, SKIPPED, ABORTED, BLOCKED, and NOT RUN.
- Distinguish execution state from conclusions about product behavior.
- Identify what evidence was collected before a case was skipped or interrupted.
- Record the reason, scope, and last completed step.
- Assess the impact of skipped/aborted cases on coverage and release decisions.
- Handle stopped suites, timeouts, manual cancellations, or environment loss.
- Report retries and per-attempt results without hiding the initial run.
- Link execution status to defects, risks, and make-up execution plans.

## 1. A Test Result Is an Evidence-Based Claim

A test case typically has an objective, preconditions, execution steps, an expected result, and a way to collect the actual result. A PASS conclusion is meaningful only when the mandatory parts of the case have been executed and sufficient evidence exists for comparison.

For example, a test verifies that a customer can cancel an order in PENDING status:

1. Create a PENDING order belonging to the customer.
2. Log in as that same customer.
3. Send an order cancellation request.
4. Read back the order status.
5. Verify the status is CANCELLED and no shipment was created.

If the test only creates the order and the runner stops before sending the request, the team only has evidence of setup. There is no evidence yet of cancellation behavior. If the test sends the request but is interrupted before reading the status, there is evidence that the request was sent, but not enough to conclude that the final state is correct.

### 1.1. PASS Does Not Mean Partially Executed

PASS means all steps and decisive conditions within the test scope were executed, mandatory assertions were evaluated, and the actual result meets the expected result. If a critical assertion did not run, the whole case cannot be concluded as PASS.

Some tests may have optional steps or non-applicable branches. In that case, rules must be defined upfront: which branches are mandatory conditions, which may be skipped, and how to record them. Do not treat unrun steps as passed just because earlier steps succeeded.

### 1.2. Evidence Is Scoped

Evidence is always tied to:

- Test ID and objective.
- Build, environment, and configuration.
- Data and preconditions.
- Steps that actually ran.
- Oracles or assertions that were evaluated.
- Timestamp and execution ID.

An HTTP 200 log may prove that a request received a successful HTTP-level response. It does not by itself prove that data was saved properly or that all business rules were met.

## 2. Distinguishing Commonly Used Statuses

Status names may differ across test management tools, frameworks, and pipelines. The team needs to define a consistent mapping. The table below describes common meanings:

| Status | Meaning | Evidence About Test Objective |
| --- | --- | --- |
| PASS | Case completed mandatory steps and actual result matched expected result | Evidence of passing within tested scope |
| FAIL | Case executed to an evaluable point and observed a deviation from the oracle | Evidence of failure requiring investigation |
| SKIPPED | Case was intentionally bypassed or a skip condition applied before executing the objective | No evidence that the objective passed |
| ABORTED | Case started but was interrupted before completion or before sufficient conclusion | May have partial evidence; does not prove full objective |
| BLOCKED | Cannot execute because mandatory preconditions or dependencies are not ready | No evidence gathered on target behavior |
| NOT RUN | Case is in planned scope but has not been started | No execution evidence |

Projects may use additional statuses such as IN PROGRESS, INCONCLUSIVE, or PARTIALLY EXECUTED. What matters is not merging inconclusive statuses into PASS.

### 2.1. SKIPPED

SKIPPED usually means the case was not executed due to an intentional decision or an applicability condition:

- The test applies only to another platform.
- A feature flag is disabled in the configuration under test.
- The test was temporarily excluded from the suite by a decision with an owner.
- A prerequisite condition was confirmed not applicable.
- The team chose to skip around a known incident.

The skip reason must be recorded. "Skipped" alone does not explain why the case was bypassed, who decided, what risk is accepted, or when it needs to run again.

### 2.2. ABORTED

ABORTED means the case started but stopped before finishing. Causes may include:

- An operator cancelled the run.
- The runner or process was killed.
- Connectivity was lost or the environment stopped.
- Timeout at the suite or job level.
- A severe incident made continuing unsafe.
- A setup step or action invalidated the conditions needed to execute remaining steps.

An ABORTED case may have logs, requests, responses, or assertions that already ran. Such evidence remains valuable for what executed, but must not be stretched into a PASS conclusion for the whole case.

### 2.3. BLOCKED and NOT RUN

BLOCKED is typically used when a specific reason prevents execution, such as a payment sandbox being down or a test account lacking permissions. NOT RUN typically refers to cases within planned scope that were never started, such as a pipeline stopping before reaching that suite.

Some teams use BLOCKED both when a test cannot start and when a running test is halted by a dependency. If so, also record the execution phase so readers know how far the test got.

### 2.4. FAIL Is Not Equivalent to ABORTED

If a test executed an assertion and detected an incorrect actual result, that is FAIL evidence. If the suite is later cancelled, the suite status may be ABORTED while that specific test case remains FAIL.

Do not erase an observed failure just because the overall run was stopped. Record each test's status separately from the suite/job status.

## 3. Two Axes: Execution State and Verdict

One way to reduce confusion is to separate:

1. **Execution state:** whether the test has not started, is running, completed, or was interrupted.
2. **Test verdict:** whether the evaluated behavioral outcome passed, failed, or lacks sufficient evidence.

Examples:

| Execution State | Verdict | Example |
| --- | --- | --- |
| Completed | PASS | All mandatory assertions passed |
| Completed | FAIL | Assertion detected wrong amount |
| Not started | No verdict yet | Case skipped or not yet scheduled |
| Started, incomplete | No full-case verdict | Runner killed before final assertion |
| Started, failure observed | FAIL observed; run may abort afterward | Early assertion caught error, job stopped |

Not every tool stores two separate axes. If the tool only has a single status field, team conventions must preserve equivalent information in the reason, event, or report metadata.

### 3.1. Example: Suite Aborted After a Failure

Suppose a suite has 20 tests. Test T-04 detects an incorrect total amount and is marked FAIL. Afterward, the test database disconnects, making T-05 through T-20 unable to run.

Appropriate results could be:

- T-01 to T-03: PASS.
- T-04: FAIL.
- T-05 to T-20: BLOCKED or NOT RUN depending on whether each test started.
- Suite: ABORTED.

Do not mark all 20 tests ABORTED and lose the T-04 failure. Also do not mark the whole suite FAIL if the report needs to distinguish the stop cause from already-obtained test results.

## 4. How PASS Evidence Differs from SKIPPED or ABORTED Evidence

### 4.1. PASS Evidence

A PASS case typically requires:

- Verified preconditions.
- Actual inputs and data recorded.
- Mandatory steps executed.
- Expected result or oracle with a clear source.
- Actual result observed at the appropriate point.
- Mandatory assertions evaluated.
- No important unrun steps.
- Execution metadata enabling traceability.

Not every test requires screenshots, logs, and traces. The type of evidence depends on the objective. However, there must be enough evidence for others to understand why the PASS conclusion is valid.

### 4.2. SKIPPED Evidence

For SKIPPED, record:

- Test ID and untested objective.
- Specific skip reason.
- Condition or decision leading to the skip.
- Decision maker or governing policy.
- Timestamp and affected scope.
- Requirements/risks lacking evidence.
- Condition or planned time to rerun.

If skipped as not applicable, record the rationale for non-applicability. If skipped due to lack of time or environment, the requirement remains unverified in that run.

### 4.3. ABORTED Evidence

For ABORTED, record:

- Last completed step.
- Step executing when interrupted.
- Reason and timestamp of abort.
- Which assertions were evaluated.
- Requests/responses or side effects that occurred.
- Data state before and after, if observable.
- Artifacts missing due to run stop.
- How to recover and rerun safely.

If the test has side effects, determine whether the operation committed. Do not assume killing the runner means the transaction rolled back.

## 5. Do Not Turn Executed Parts into Evidence for Unexecuted Parts

A case may consist of multiple steps with varying levels of evidence. Reports must maintain that boundary.

Example account registration test:

1. Send registration request.
2. Receive 201 response.
3. Read back account.
4. Verify email verification is in PENDING status.
5. Send verification code.
6. Verify account transitions to ACTIVE.

If the runner stops after step 2:

- There is evidence the endpoint returned 201.
- There is no evidence the account was saved properly.
- There is no evidence of verification status.
- There is no evidence of account activation.

Steps 1–2 may be recorded as completed, but the whole test case does not PASS. If needed, split the test into smaller cases with independent objectives so per-part results remain clear.

### 5.1. Partial Evidence

Partial evidence can support investigation or prove an individual assertion. Explicitly state:

- Which parts were executed.
- Which parts were not executed.
- Which assertions passed or failed.
- Which objectives remain inconclusive.

Do not use wording like "partial PASS" if the reporting system could interpret it as a full PASS. Use PARTIAL/INCOMPLETE in notes while keeping the primary status as ABORTED.

### 5.2. Assertion Failed Before Abort

If a mandatory assertion already failed, keep the FAIL verdict for the case or log a traceable failure event. The suite subsequently aborting does not erase this result.

If an assertion did not run, do not infer whether it would PASS or FAIL.

## 6. Impact on Coverage and Pass Rate

SKIPPED and ABORTED directly affect how a report is read. If counted as PASS, the pass rate is inflated. If excluded from all reporting, the team may fail to notice untested requirements.

### 6.1. Separate Counts by Status

A report should display separately:

- Planned: total tests within run scope.
- PASS: tests completed and passing.
- FAIL: tests completed or with a confirmed failure.
- SKIPPED: tests intentionally bypassed.
- ABORTED: tests started but interrupted before completion.
- BLOCKED: unable to execute due to blocking conditions.
- NOT RUN: not yet started.

Statuses must be mutually exclusive by reporting convention. If the tool allows multiple events or attempts, define how to roll up a test's final status.

### 6.2. Calculating Pass Rate with an Explicit Denominator

A common calculation is:

\[
\text{Pass rate} =
\frac{\text{PASS}}{\text{PASS}+\text{FAIL}}
\times 100\%
\]

This metric describes the pass proportion among cases with a completed verdict. It does not indicate how many planned tests were executed. Therefore, report it alongside execution coverage and the counts of skipped/aborted/blocked cases.

Example with 100 planned tests:

- 70 PASS.
- 5 FAIL.
- 10 SKIPPED.
- 5 ABORTED.
- 5 BLOCKED.
- 5 NOT RUN.

The pass rate among cases with a completed verdict is 70 / (70 + 5) = 93.3%. However, only 75/100 cases have a completed verdict; 25 cases have not provided a full conclusion. Reporting only 93.3% without mentioning the remainder creates a false impression of coverage.

### 6.3. Calculating Completion Rate and Start Rate

The team can additionally report:

\[
\text{Completion rate} =
\frac{\text{PASS}+\text{FAIL}}{\text{Planned}}
\times 100\%
\]

\[
\text{Start rate} =
\frac{\text{PASS}+\text{FAIL}+\text{ABORTED}}{\text{Planned}}
\times 100\%
\]

These formulas only apply if BLOCKED, SKIPPED, and NOT RUN have not begun executing the test objective per team convention. If a test is BLOCKED after partial execution, clearly define how to count it or add phase-based metrics.

### 6.4. Requirement Coverage

A requirement is only considered to have passing evidence when related tests have verified the corresponding behavior. SKIPPED or ABORTED tests do not contribute PASS evidence for that requirement. Partial evidence may still exist, but its scope must be stated clearly.

For example, a profile-viewing authorization test is skipped because tenant B's account has not been created yet. The requirement preventing cross-tenant access remains unverified in that run, even if other login tests PASS.

## 7. SKIPPED Reasons Need Justification and Deadlines

Skipping can be a reasonable decision, but it must not become a way to hide difficult tests or unresolved defects.

### 7.1. Potentially Valid Skip Reasons

- Feature is not included in the run's configuration or platform.
- Test applies only to a different device or version.
- Test was replaced by a new linked case.
- Temporary risk management decision exists with an owner and deadline.
- Inapplicable prerequisite condition has been verified.

### 7.2. Insufficiently Clear Skip Reasons

- Flaky test.
- Out of time.
- No need to run.
- Currently broken.
- Temporarily disabled.

These descriptions do not state scope, rationale, responsible owner, or recovery plan. If a test must be temporarily excluded due to flakiness, record the issue, owner, coverage impact, and review deadline.

### 7.3. Conditional Skipping

If a test applies only when a feature flag is enabled, the framework may skip it when the flag is off. Still, the report must record the flag value and reason. If the run's objective is to verify the flag-off configuration, skipping may be reasonable; if the objective is to test the flag-on flow, the requirement remains unverified.

## 8. Causes of ABORTED and How to Handle Them

### 8.1. Intentional Cancellation

An operator may stop a suite upon noticing a dangerous impact or because an earlier test left the environment unsafe. Record who requested it, timestamp, reason, and unexecuted tests.

### 8.2. Runner or Infrastructure Termination

Killed processes, out-of-resource runners, or lost machine connectivity can cause tests to stop abruptly. Save runner logs, last timestamp, job status, and any uploaded artifacts.

### 8.3. Timeout

Timeouts can occur at the request, test case, suite, or pipeline level. Specify the timeout layer and actual duration. Do not conflate environmental timeouts with business timeouts if they carry different meanings.

### 8.4. Stopping for Data Safety

If a test accidentally creates real transactions, accesses the wrong environment, or risks destroying data, stopping the test may be the right action. However, preserve evidence and determine what side effects occurred so consequences can be handled safely.

### 8.5. Recovering After an Abort

Before rerunning:

1. Determine which step the test reached.
2. Check whether the request or transaction committed.
3. Verify leftover data and resources.
4. Clean up or restore by namespace.
5. Create a new execution ID or attempt ID.
6. Rerun under the same logical conditions and link to the prior run.

Do not blindly rerun operations that create transactions or send notifications if the previous attempt may have succeeded server-side.

## 9. Retries Do Not Erase Initial SKIPPED or ABORTED Statuses

A retry is a new attempt or a separately logged continuation, not a history-rewriting operation.

### 9.1. Recording Each Attempt

Example:

| Attempt | Status | Notes |
| --- | --- | --- |
| 1 | ABORTED | Runner lost connectivity after sending request |
| 2 | PASS | Rerun with new fixture, all assertions passed |

The summary must retain both events. If attempt 1 may have created side effects, attempt 2 must check or use idempotency to avoid duplicate data.

### 9.2. Do Not Turn Skip into Pass by Running Another Test

If test A is skipped and test B checks part of a similar behavior, do not automatically roll B's result into a PASS for A. Substituting another test is only valid when requirement mapping, scope, and oracle have been confirmed, and the report clearly links them.

### 9.3. Flaky Tests and Retry Results

If the first attempt FAILS and a subsequent attempt PASSES, store both and classify as flaky/retried per convention. If the first attempt ABORTS and a subsequent attempt PASSES, the later run provides new evidence but does not turn the first run into PASS.

## 10. CI and Test Management Reporting

Reports should help readers understand what was verified, what was not, and why.

### 10.1. Fields to Include

- Run ID, attempt ID, and test ID.
- Build, commit, and environment profile.
- Dataset/fixture version.
- Execution state and verdict if separated.
- SKIPPED/BLOCKED/ABORTED reason.
- Last completed step.
- Executed assertions and their results.
- Timestamp, timeout, and executing person/runner.
- Artifact reference.
- Owner, defect ID, and rerun plan if needed.

### 10.2. Suite Summary

The summary should show:

- Total planned.
- PASS and FAIL.
- SKIPPED, ABORTED, BLOCKED, and NOT RUN.
- Pass rate with denominator.
- Completion rate.
- Requirements/risks lacking evidence.
- Reason the suite stopped, if applicable.

Do not display only a green indicator or a single percentage if many tests did not run.

### 10.3. Evidence in Bug Reports

If a test FAILED before the suite ABORTED, the defect report must preserve actual/expected, steps to reproduce, data, build, environment, and artifacts. If a test ABORTED before assertions, create an incident or test execution issue rather than a product defect when there is no evidence of discrepancy.

An ABORTED report should explicitly state "target behavior inconclusive" and note which parts were observed. This avoids creating bug reports that falsely claim the product failed.

## 11. End-to-End Example: Pipeline Stops Mid-Payment Flow

A suite has three tests:

- PAY-01: create a valid payment request.
- PAY-02: process APPROVED callback.
- PAY-03: process DECLINED callback.

PAY-01 PASSES. PAY-02 sends the request and receives the callback, but the runner is killed before reading the order status. PAY-03 is not scheduled because the pipeline stopped.

### 11.1. Appropriate Statuses

| Test | Status | Evidence |
| --- | --- | --- |
| PAY-01 | PASS | Request, response, and required assertions passed |
| PAY-02 | ABORTED | Request and callback recorded; final status not yet verified |
| PAY-03 | NOT RUN | Not yet started |
| Suite | ABORTED | Pipeline stopped before completion |

Do not mark PAY-02 PASS just because the callback was received. Receiving a callback does not prove Order Service updated the order properly. Do not mark PAY-03 FAIL because the test did not run.

### 11.2. Collecting Missing Evidence

For PAY-02:

- Keep the payment request ID and callback ID.
- Check whether the callback was processed or remains in the queue.
- Read order status via an allowed API or test database.
- Verify side effects and transaction count.
- Record build, timestamp, and correlation ID.

If the final status can be verified after the runner died, log a separate investigation/recovery step. Do not edit the original attempt's history.

### 11.3. Continuing Execution

After verifying the environment and data:

- Create a new attempt for PAY-02 or a linked recovery test.
- Ensure no duplicate payment is created.
- Run PAY-03 with a separate fixture.
- Update the suite summary and requirement coverage.

## 12. Result Classification Workflow

When a case lacks a clear PASS status, walk through these questions:

1. Was the case scheduled?
2. Did the test body or target action start?
3. Were mandatory steps completed?
4. Was any assertion evaluated that detected a discrepancy?
5. If incomplete, was the cause an intentional skip, a blocking condition, or an interruption?
6. What partial evidence should be preserved?
7. Which requirements remain inconclusive?
8. Can it be safely rerun and under what conditions?

~~~mermaid
flowchart TD
    A[Test in plan] --> B{Started?}
    B -->|No| C{Decision to skip?}
    C -->|Yes| D[SKIPPED: record reason and risk]
    C -->|No| E[NOT RUN: no execution yet]
    B -->|Yes| F{Completed mandatory steps?}
    F -->|No| G{Any assertion failed?}
    G -->|Yes| H[Keep observed FAIL and record interruption]
    G -->|No| I[ABORTED or BLOCKED per cause]
    F -->|Yes| J{Actual matches expected?}
    J -->|Yes| K[PASS]
    J -->|No| L[FAIL]
    D --> M[Assess coverage and make-up run plan]
    E --> M
    H --> M
    I --> M
    K --> M
    L --> M
~~~

The diagram is a general classification guide. Final status mapping must follow project conventions, especially when a case has multiple attempts or an assertion fails before interruption.

## 13. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Counting SKIPPED as PASS | Exaggerates coverage and quality | Report skipped separately |
| Counting ABORTED as PASS because a few steps ran | Conclusions exceed evidence | Record partial evidence and incomplete status |
| Lumping all statuses into FAIL | Misattributes blame to the product | Distinguish testware, environment, interruption, and product failure |
| Not recording skip reason | Unclear risk and rerun plan | Reason, owner, and deadline |
| Suite abort erases earlier FAIL test | Loss of defect evidence | Keep per-test verdict and suite status separate |
| Retry overwrites first attempt | Hides failures or side effects | Store attempts separately and link them |
| Immediately rerunning a test aborted after side effects | Creates duplicate transactions or data | Check commit and state before retry |
| Reporting only pass rate | Hides unexecuted tests | Report planned, completion, pass rate, and remaining statuses |
| Ignoring requirement because test was skipped | Coverage misjudged | Link unrun tests to requirements/risks |
| Relying solely on screenshots | Missing state and structured data | Collect appropriate requests, responses, logs, traces, and state |
| Marking FAIL when environment is unavailable | Creates false defects | BLOCKED if product behavior has not been tested |

## 14. Checklist for Reviewing SKIPPED or ABORTED Results

1. **Identification:** Are run ID, attempt ID, and test ID present?
2. **Status:** Is this SKIPPED, ABORTED, BLOCKED, or NOT RUN per project definitions?
3. **Reason:** Are the cause and decision maker/rule recorded?
4. **Scope:** How far did the test start and complete?
5. **Assertions:** Which assertions ran, passed, or failed?
6. **Partial evidence:** Which requests, responses, logs, traces, or states should be kept?
7. **Side effects:** Were any transactions or operations committed?
8. **Coverage:** Which requirements/risks lack evidence?
9. **Retry:** Can it rerun safely and what resets are needed?
10. **Attempt history:** Is the first run's result preserved intact?
11. **Owner:** Who is responsible for resolving and running make-up tests?
12. **Deadline:** When does it need review or completion?
13. **Reporting:** Do pass rate and completion rate have explicit denominators?

## 15. Self-Check Exercise

A release has 40 planned tests:

- 28 tests PASS.
- 3 tests FAIL.
- 4 tests SKIPPED because compatible devices were unavailable.
- 2 tests ABORTED due to runner disconnection.
- 1 test BLOCKED because the sandbox was down.
- 2 tests NOT RUN because the pipeline stopped before scheduling them.

Tasks:

1. Calculate the pass rate among tests with a completed verdict.
2. Calculate the completion rate.
3. State the number of tests that have not provided a completed conclusion.
4. Identify the evidence and actions needed before recommending a release.

<details>
<summary>Answer Hints</summary>

- Pass rate = 28 / (28 + 3) = 90.3%.
- Completion rate = (28 + 3) / 40 = 77.5%.
- There are 9 tests without a completed verdict: 4 SKIPPED + 2 ABORTED + 1 BLOCKED + 2 NOT RUN.
- Review the 3 FAIL defects by severity and risk; check whether the 4 device tests relate to release scope; restore the runner to rerun the 2 ABORTED tests after checking side effects; restore the sandbox for the BLOCKED test; schedule the 2 NOT RUN tests.
- Recommend release only when critical requirements have sufficient evidence or untested risks are explicitly accepted by an authorized person. Do not count the 9 incomplete tests as PASS.

</details>

## Key Takeaways

PASS concludes that mandatory steps and oracles were executed and passed. SKIPPED indicates the case was not executed due to a decision or condition; ABORTED indicates the case started but was interrupted; BLOCKED indicates it could not run due to an obstacle; NOT RUN indicates it was never started. These statuses do not provide evidence equivalent to PASS. Keep per-test and per-attempt statuses, record reasons alongside the last completed step, preserve observed failures, report pass rate and completion rate separately, and plan make-up runs for requirements still lacking evidence.
