# Distinguishing Pass, Fail, Blocked, and Not Run

During manual test execution, each test case needs a status that accurately reflects what happened during the run. The four common statuses are **Pass**, **Fail**, **Blocked**, and **Not Run**. They answer different questions: did the check meet expectations, was a deviation observed, did a condition prevent checking, or has the test not been executed yet?

Assigning the right status helps the team evaluate tested coverage, identify defects, recognize obstructing dependencies, and decide next steps. If an unexecuted test is marked Pass, the report exaggerates verification coverage. If a test blocked by the environment is marked Fail, the team may mistakenly investigate the product. If an observed deviation is marked Blocked, a defect may be obscured.

Status must be based on what the tester actually did and the evidence collected. It is not a subjective assessment of product quality, nor does it unilaterally decide release readiness.

## Learning Outcomes

After this lesson, learners can:

- Explain the meaning and conditions for assigning Pass, Fail, Blocked, and Not Run.
- Distinguish an executed test that did not meet expectations from a test that could not be executed.
- Record status based on test steps, expected results, and actual results.
- Handle situations dependent on environment, data, access permissions, or devices.
- Record reasons, evidence, and next actions for each status.
- Aggregate results without skewing pass rates or test coverage.

## 1. Test Case Statuses in a Test Cycle

A test case describes initial conditions, execution steps, and expected results to verify a specific behavior. Within a test cycle, a test case is selected into the planned scope and may subsequently be executed, obstructed, or remain unexecuted.

The four basic statuses:

| Status | Meaning | What Happened |
|---|---|---|
| **Pass** | Actual result meets all criteria to be verified | Test was executed with sufficient evidence showing behavior meets expectations |
| **Fail** | Actual result fails to meet one or more mandatory criteria | Test was executed far enough to observe a deviation |
| **Blocked** | Cannot proceed or complete checking because a dependent condition is not ready | Tester identified an obstacle preventing a conclusion |
| **Not Run** | Test was not executed in this run | No execution result exists to evaluate |

Quick check questions:

- Were the steps executed and did the results match expectations? If yes, **Pass**.
- Was it executed and was a result differing from expectations observed? If yes, **Fail**.
- Intended to execute, but prevented by an external or prerequisite condition? **Blocked**.
- Not yet started in this run? **Not Run**.

Do not assign status solely based on whether the test was opened in the management tool. Testers need to examine which verification step the test actually reached, whether conditions were valid, and what the evidence allows concluding.

## 2. Pass: Verification Meets Expectations

Pass means the test was executed under appropriate conditions and all mandatory criteria of the test case were met. Actual results must match expected results on the points the test was designed to verify.

For example, a test checking that a valid user can log in:

1. Open the login page in the designated environment.
2. Enter an active test account and valid password.
3. Submit the login request.
4. Verify the user is redirected to the appropriate page and session information is properly established.

If all steps and criteria succeed, the test can be recorded as Pass.

### 2.1. Conditions for Assigning Pass

Before selecting Pass, confirm:

- The right test case, version, and scope are being executed.
- Environment, build, configuration, and initial data are appropriate.
- Mandatory steps were executed completely.
- Actual results match expected results.
- No mandatory step was skipped without being handled per rules.
- Sufficient evidence exists for others to understand and re-verify the conclusion.

If a test has multiple assertions or mandatory steps, all must pass. Partial success is insufficient to mark the entire test case as Pass.

### 2.2. Pass Does Not Mean the Product Has No Bugs

Pass only proves the tested behavior succeeded under specific conditions. It does not prove:

- Flows outside the test case also work properly.
- All data types, users, devices, or browsers have been tested.
- Performance, security, and resilience meet requirements if those attributes were not tested.
- No defects remain in other areas of the product.

Therefore, reports must place Pass counts alongside scope, build, environment, and unexecuted tests. Avoid saying "the product has no bugs" merely because one group of tests passed.

### 2.3. Evidence for Pass

Evidence can be screenshots, logs, response data, state records, approved query results, or procedural sign-offs. Not every test requires a screenshot; save evidence appropriate to the behavior under test.

For example, an authorization test may require recording the account role, accessed resource, and response code. A UI test may require a screenshot of the post-action state. Evidence must link to the run and avoid containing passwords, tokens, or unnecessary personal data.

## 3. Fail: Executed and Deviation Observed

Fail means the test was executed far enough to evaluate one or more criteria, but actual results do not match expected results. Deviations can be content, state, response codes, calculations, access permissions, messages, or timing behavior.

For example, a test requires that a non-admin user cannot delete an account. The tester logs in with a regular account, calls the delete action, and receives a success response; the account is deleted. This result contradicts expectations, so the test is Fail and must be recorded for analysis.

### 3.1. Conditions for Assigning Fail

Assign Fail when:

- The test reached a step where the target behavior could be observed.
- Actual results differ from a mandatory criterion.
- The deviation can be specifically described and tied to an execution step.
- Sufficient information exists to distinguish what was observed from hypotheses about the cause.

You do not need to know the root cause immediately to record Fail. Test status describes execution outcome; determining whether the fault lies in the product, data, configuration, or environment is the next analysis step.

### 3.2. Fail Does Not Automatically Mean Product Defect

A failed test can stem from multiple causes:

- A defect in product code or configuration.
- Wrong input data or incorrect initial state.
- Outdated test case or expected result.
- Environment issue that still returns an observable result.
- Test execution actions not following instructions.

If the tester sent a request and received a result contradicting expectations, record Fail first, then analyze the cause. If it is discovered the test could not be executed under valid conditions—for instance, the application failed to start so the feature could not be reached—the appropriate status may be Blocked instead of Fail. Describe the exact point where execution stopped.

### 3.3. Recording Actionable Failures

A Fail record should include:

- Test ID, test name, and test case version.
- Build, revision, environment, and configuration.
- Account or test data type needed to reproduce.
- Specific step where the deviation occurred.
- Expected result and actual result.
- Evidence such as sanitized screenshots, logs, requests/responses, or traces.
- Reproduction frequency, if checked.
- Linked defect ID or pending-analysis status.

A description like "doesn't work" is insufficient for the development team to start investigating. A description like "account with viewer role received HTTP 200 when calling delete report API; report was deleted instead of returning 403" provides clear behavior, conditions, and deviation.

## 4. Blocked: Intended to Test but Prevented

Blocked means the tester cannot execute or complete the test because a prerequisite condition or dependency is unavailable. The test has not produced sufficient results to conclude Pass or Fail for the target behavior.

Common causes:

- Test environment is unreachable or the right build is not deployed.
- Dependent service, partner API, or simulator system is unavailable.
- Required account has not been provisioned or lacks permissions.
- Mandatory input data has not been created or cannot be restored.
- Required device, browser, or hardware is unavailable.
- Configuration or infrastructure error prevents reaching the execution step.
- A prerequisite test failed and prevents dependent flows from continuing.

For example, a test verifying payment via a simulator gateway requires a sandbox endpoint. The endpoint is under maintenance, so the tester cannot submit transactions. The test is Blocked because payment processing behavior has not yet been observed.

### 4.1. Information to Record for Blocked

Blocked requires a specific reason and next action:

- Which condition is missing or non-functional?
- At which step did the test stop?
- Which steps could not be executed?
- Does the obstacle belong to environment, data, permissions, device, or dependency?
- Who or which team can resolve it?
- Is there an approved workaround?
- When should it be retried or re-evaluated?

Example record:

> **Blocked:** Cannot execute step 3 because the payment simulator service returned a connection error. Could not send the create transaction request, so business results could not be evaluated. Environment team is restoring the endpoint; need to re-run test after health check passes.

This record helps recipients understand the test has no conclusion yet and know the condition required to resume.

### 4.2. Blocked vs. Fail

The distinction is whether or not there is an observable result for the criterion under test.

- If the application receives a valid request and returns behavior contradicting expectations, that is Fail.
- If the tester cannot send the request because the endpoint is unavailable, that is Blocked.
- If the application returns an error for the exact error-handling behavior under test and the result differs from expectations, that can be Fail.
- If an error occurs before the test can reach the behavior under test, that is usually Blocked.

For example, a test needs to verify the application displays a friendly message when the payment service declines a transaction. If the service returns a decline code per scenario and the application displays the wrong message, the test is Fail. If the simulator service fails to start so no decline response can be generated, the test is Blocked.

### 4.3. Managing Blocked Tests

Blocked should not remain a final status indefinitely. Each blocked test must be reviewed:

1. Identify the owner of the obstacle.
2. Record the condition needed to resume.
3. Set a re-evaluation time or trigger event.
4. Restore the required environment, data, or permissions.
5. Re-run the test and update the status based on the new result.

If the obstacle cannot be resolved within the test cycle, the responsible person must assess impact on scope and residual risk. Do not change Blocked to Pass simply because time ran out or the team needs to close the test cycle.

## 5. Not Run: Not Executed in This Run

Not Run means the test case has not been executed. No behavioral result was observed in the current run. This status typically occurs when:

- The test is in the plan, but its turn has not arrived.
- Time or resources for the test cycle are insufficient.
- The team prioritized other tests based on risk assessment.
- Scope was adjusted before the test started.
- The build or test cycle ended before the test was executed.
- The test is scheduled for a different phase or environment.

For example, a compatibility test on a specific device is in the plan, but the device has not been brought into the test session. If the tester has not started the test and no obstacle arose during execution, the status is Not Run.

### 5.1. Recording the Reason for Not Run

Not Run should not be a blank cell with no explanation. Record the reason and impact:

- Why was the test not executed?
- Is the test still in scope?
- Can it be moved to the next cycle?
- Does not running it affect the release decision?
- Who decided to defer or exclude the test from the run?

Example:

> **Not Run:** Compatibility testing on the older browser version was not executed because the test device was not in this cycle's allocation schedule. The test remains within the supported scope and is deferred to the pre-release regression cycle.

If a test was excluded from scope by formal decision, record the decision or corresponding link. If the management tool has a dedicated status such as Out of Scope or Deferred, follow project conventions instead of lumping everything into Not Run.

### 5.2. Not Run vs. Blocked

- **Not Run:** the test has not been started.
- **Blocked:** the test was intended for execution, but a condition prevents continuing or completing.

For example, if the team has not scheduled running tests on an iOS device, the test is Not Run. If the device was allocated, but fails to boot or connect during execution, the test is Blocked.

This distinction helps the team know whether to add scheduling and resources or to resolve a concrete obstacle.

## 6. Quick Comparison of the Four Statuses

| Question | Pass | Fail | Blocked | Not Run |
|---|---|---|---|---|
| Has the test started? | Yes | Yes | Intended to execute; setup may have started | No |
| Was the target behavior tested? | Yes | Far enough to observe a deviation | Could not test or complete | No |
| Is there an actual result to compare? | Yes, matches expectation | Yes, differs from expectation | Insufficient to conclude target behavior | No |
| Is a defect confirmed? | Not from this test result | Possibly; needs triage | Cannot conclude from this test | No result yet |
| Next action | Save evidence, continue scope | Analyze, file/link defect, verify fix | Clear obstacle and re-run | Schedule, exclude with approval, or record risk |

A brief way to remember:

- Pass: tested and met expectations.
- Fail: tested and wrong.
- Blocked: wanted to test but obstructed.
- Not Run: not tested yet.

## 7. Handling Multi-Step Tests or Partial Results

A test case can contain multiple steps. Sometimes early steps pass while a later step is blocked; other times a deviation is observed before a subsequent step becomes unexecutable.

Record status at the step level if the tool supports it, then determine the overall status per project rules.

### 7.1. Mandatory Deviation Already Observed

If a mandatory criterion has failed with sufficient evidence, the overall test is usually Fail, even if later steps cannot proceed. Clearly note which step Failed and which steps are unexecuted or blocked. Do not erase an observed deviation by changing the whole test to Blocked.

### 7.2. No Deviation, but Blocked Before Completion

If executed steps all passed, but a dependent condition prevents checking the final criteria, the overall test cannot yet be Pass. Typically it should be marked Blocked, describing the completed portion and the portion that could not be verified.

### 7.3. Only Partial Scope Executed

If a test case bundles multiple independent behaviors, consider splitting it into smaller test cases. For example, "account management" might include updating profile, changing password, and locking account. An overly broad composite test makes status hard to interpret when only one behavior hits an obstacle.

If splitting immediately is not possible, record step-level statuses, criterion-level outcomes, and the rule determining the overall status. Readers must know which part was verified and which part lacks evidence.

## 8. Test Status and Defect Status Are Two Different Things

Test case status describes execution outcome. Defect status describes the lifecycle of a logged issue. The two statuses are related, but should not be used interchangeably.

For example:

- A Failed test may generate a new defect in Open status.
- The defect moves to In Progress when a developer investigates or fixes it.
- The defect moves to Fixed when the fix is ready for verification.
- The tester re-runs the test on the new build; if it passes, the new test run is Pass and the defect can move to Closed per workflow.
- If the test is still wrong, the new test run is Fail and the defect can be reopened.

Do not change the status of the old run from Fail to Pass after the fix is integrated. Preserve history: the prior run Failed on the old build, the later verification Passed on the new build. This history enables tracing versions, timestamps, and evidence.

A Failed test does not necessarily create a product defect either. If triage determines the cause is an outdated test case, wrong data, or invalid environment, record the conclusion and link the task to fix the test or environment accordingly. Do not create a product defect just to have a place to log every failure.

## 9. Status Assignment Workflow in Manual Execution

Testers can apply the following workflow to each test case:

1. **Confirm scope:** check test ID, version, build, environment, and prerequisite conditions.
2. **Check executability:** if unable to start because dependencies are unready, record Blocked and describe the obstacle.
3. **Execute steps:** follow the test case without arbitrarily skipping mandatory steps.
4. **Compare results:** record actual results against expectations at each checkpoint.
5. **Assign status:** Pass if all criteria succeed; Fail if there is a mandatory deviation; Blocked if unable to complete due to an obstacle; Not Run if not executed.
6. **Save evidence:** link screenshots, logs, data, or necessary notes.
7. **Record next action:** continue, file defect, clear blocker, reschedule, or escalate risk.
8. **Review before closing cycle:** check remaining Not Run or Blocked tests and their impact.

~~~mermaid
flowchart TD
    A["Select test case in scope"] --> B{"Execution started?"}
    B -->|No| C["Not Run and record reason"]
    B -->|Yes| D{"Prerequisites ready?"}
    D -->|No| E["Blocked and record obstacle"]
    D -->|Yes| F["Execute test steps"]
    F --> G{"Mandatory deviation?"}
    G -->|Yes| H["Fail and save evidence"]
    G -->|No| I{"All criteria completed?"}
    I -->|Yes| J["Pass and save evidence"]
    I -->|No, obstructed| E
    C --> K["Update report and next action"]
    E --> K
    H --> K
    J --> K
~~~

The diagram is a general decision guide. If a test observed a deviation before hitting a block at a later step, keep Fail at the test level or clearly record step-by-step results per project conventions.

## 10. Practical Example in a Test Cycle

Suppose a team is manually testing a release of a sales system. Scope covers login, product search, payment, refunds, and browser compatibility checks.

| Test Case | Situation | Observed Result | Status | Next Action |
|---|---|---|---|---|
| TC-LOGIN-01 | Log in with valid account | Login succeeds and right homepage displays | Pass | Save login session evidence |
| TC-ORDER-07 | Customer lacks permission to cancel another's order | API still cancels order successfully | Fail | File security defect, save sanitized request/response |
| TC-PAY-04 | Payment via sandbox | Sandbox endpoint unreachable before sending transaction | Blocked | Notify environment team, re-run when service is ready |
| TC-BROWSER-09 | Check on older browser | Not scheduled in the current test session | Not Run | Record in unexecuted scope and schedule follow-up |

The four statuses provide four distinct kinds of information. TC-LOGIN-01 has evidence of passing behavior. TC-ORDER-07 has an observed deviation requiring triage. TC-PAY-04 cannot conclude on payment processing because a dependency is unready. TC-BROWSER-09 has had no execution yet.

When aggregating reports, the team should not lump Blocked and Not Run into Pass or omit them from scope. They represent evidence gaps that must be reviewed before deciding on release.

## 11. Reporting Results and Calculating Metrics

Reports should show counts for each status separately. For example:

| Metric | Count |
|---|---:|
| Total tests selected into scope | 40 |
| Pass | 28 |
| Fail | 4 |
| Blocked | 5 |
| Not Run | 3 |

In this example, all 40 tests are fully categorized: 28 + 4 + 5 + 3 = 40.

Several metrics can be calculated, provided the denominator is clearly stated:

- **Pass rate among tests with results:** Pass / (Pass + Fail). In the example above, 28 / 32 = 87.5%.
- **Execution rate with results:** (Pass + Fail) / Total tests in scope. In the example above, 32 / 40 = 80%.
- **Blocked rate:** Blocked / Total tests in scope. In the example above, 5 / 40 = 12.5%.
- **Not Run rate:** Not Run / Total tests in scope. In the example above, 3 / 40 = 7.5%.

Tools or organizations may define execution rate differently, such as counting tests that started but became Blocked in the attempted execution group. If using that formula, publish the rule and retain individual status counts so readers can cross-check. Never change denominators across reports without explanation.

A high Pass rate does not automatically prove sufficient test coverage. A cycle with 100% Pass but many Not Run or Blocked tests still has significant gaps. Read rates alongside raw counts, test criticality, open defects, and reasons for unexecuted tests.

## 12. When Should Tests Be Re-Run?

Tests need to be re-run when initial conditions are restored or relevant changes occur:

- **After a defect fix:** re-run the test that found the bug on the build containing the fix.
- **After resolving a blocker:** run Blocked tests once the environment, permissions, data, or services are ready.
- **After adding resources:** schedule Not Run tests if they remain in scope.
- **After configuration or data changes:** evaluate affected tests and re-run as appropriate.
- **When results are non-reproducible:** preserve the initial result, investigate conditions, and re-run under controlled conditions.

Each re-run must create a new execution record or history entry per the tool used. Record the build, timestamp, environment, and evidence of the new run. Do not overwrite history to turn an old Fail into a Pass.

For flaky tests, keep both the first run and the re-run. If the first run Fails and the next Passes under the same conditions, the test does not automatically become a stable Pass; the team must investigate the inconsistency and record the risk.

## 13. Situations Prone to Misassigning Status

### 13.1. Page Fails to Load

If the test aims to verify the page displays a message when a business API returns an error and the API returned the right error, but the page displayed it wrongly, that is Fail. If the test machine cannot connect to the environment so the page never loads, the functional test may be Blocked.

### 13.2. Missing Input Data

If the test has not started because prerequisite fixtures or data have not been provided, Blocked may be recorded when the team attempted to execute but was prevented. If the test was simply not scheduled or its turn has not come, record Not Run. If data was created but the product mishandles valid data, record Fail.

### 13.3. Tester Makes an Execution Mistake

If the tester enters wrong data or skips a mandatory step, the result is not valid evidence about the product. Record the invalid run per tool conventions, execute again following the procedure, and do not assign Pass. If the tool only has four statuses, clearly explain the reason in the notes and agree on classification with the test lead.

### 13.4. Outdated Test Case

If requirements changed but the test case has not been updated, do not immediately treat the product as Fail against old expectations. Note that the test case needs review; execution status must reflect whether the test was validly executed. If evaluation is impossible due to conflicting specifications, Blocked can be used while awaiting clarification, alongside creating a task to update the test case.

### 13.5. An Irrelevant Step Was Skipped

If that step is no longer mandatory under the current test case version, update the test case per process and record the version. If the step remains mandatory but the tester intentionally skipped it, the test does not qualify for Pass. Depending on the situation, the outcome may be Blocked or Not Run for the unexecuted part; clearly record the reason and missing scope.

## 14. Common Mistakes

- **Marking Pass when only partially tested:** creates a false impression that scope is fully verified.
- **Marking Fail when the environment is unavailable:** mixes infrastructure errors with product deviations.
- **Using Blocked for all unexecuted tests:** blurs the distinction between encountered obstacles and unstarted tests.
- **Leaving Not Run without a reason:** recipients do not know whether the test was forgotten, deferred, or removed from scope.
- **Changing old status after a bug fix:** loses history and breaks build traceability.
- **Not saving evidence:** other teams cannot confirm or reproduce results.
- **Including Blocked and Not Run in the Pass denominator:** distorts metrics.
- **Retrying until passing and deleting the initial Fail:** hides flaky tests or unstable environment conditions.
- **Filing defects for every Fail without triage:** can produce misassigned or duplicate defects.
- **No owner for blockers:** blocked tests linger without anyone responsible for resolving them.

A good report always shows what was observed, what could not be verified, and what action comes next. When information is lacking, clearly state what is unknown rather than guessing causes.

## Status Assignment and Handover Checklist

- [ ] Right test case, version, build, and environment confirmed.
- [ ] Prerequisite conditions and initial data checked.
- [ ] Pass assigned only when all mandatory criteria succeed.
- [ ] Fail includes clear step of deviation, expected result, and actual result.
- [ ] Blocked includes concrete obstacle, owner, and re-run condition.
- [ ] Not Run includes reason and decision or follow-up plan.
- [ ] Multi-step tests have step-level statuses when needed.
- [ ] Evidence linked to test ID and run.
- [ ] Defects managed separately from test status.
- [ ] Old run history preserved when re-running.
- [ ] Report separates Pass, Fail, Blocked, and Not Run.
- [ ] Denominators for rates are explicitly published.
- [ ] Critical tests that are Blocked or Not Run are included in risk assessment.
- [ ] Someone is assigned responsibility for next actions.

## Conclusion

Pass confirms test criteria succeeded; Fail records an observed deviation; Blocked indicates an obstacle prevented testing or completion; Not Run indicates the test was not executed in the run. Recording accurate statuses ensures reports truthfully reflect evidence and testing gaps. When each status has a reason, evidence, and next action, the team can analyze defects, restore conditions, schedule re-runs, and make decisions based on the scope actually verified.
