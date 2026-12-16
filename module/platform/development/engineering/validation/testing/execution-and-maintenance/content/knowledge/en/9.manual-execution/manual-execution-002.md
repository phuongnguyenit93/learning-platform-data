# Recording Executed Steps with Actual Results

During manual test execution, the tester needs to record what was done and what was actually observed at each step. A generic conclusion such as "payment test failed" is insufficient for others to reproduce the bug, identify where the deviation occurred, or retest after a fix. A good record tells what test case ran, on which build and environment, what data was used, how each step was performed, where expected results differed from actual results, and what evidence supports the conclusion.

Step-by-step recording creates an auditable and traceable execution history. Testers can pause mid-run, hand over to a teammate, or re-run after the environment is restored without relying on memory. Analysts can also distinguish product defects from wrong data, unready environments, or execution actions that did not follow instructions.

## 1. Purpose of a Manual Execution Record

An execution record is the log of one run of a test case within a test run. It connects the test plan to actual observations. The record must answer:

- **Who ran it?** The executor, witness, or verifier if any.
- **Which test ran?** Test Case ID, test case version, and Test Run ID.
- **What target was tested?** Actual build, artifact, environment, configuration, and platform.
- **What was done?** Steps executed, data used, and key actions taken.
- **What was observed?** Actual results at each step, including error messages or intermediate states.
- **What was the conclusion?** Pass, fail, blocked, skipped, not run, or other status per convention.
- **What evidence exists?** Screenshots, logs, response codes, exported files, videos, or defect links.

The goal is not to write as many words as possible. Record enough detail so another qualified person understands exactly what happened and can repeat it under equivalent conditions.

## 2. Distinguishing Test Case, Test Run, and Step Result

These concepts must be kept distinct to avoid confusion when a test is run multiple times or a single run has multiple steps.

| Entity | Meaning | Example |
|---|---|---|
| Test Case | Pre-designed test scenario containing objective, preconditions, data, steps, and expected results | `TC-PROMO-014` – apply valid promo code |
| Test Run | An execution campaign or orchestration on a specific build/environment | `TR-QA-2026-041` |
| Test Execution | A specific execution of a test case within a test run | `EX-00037` |
| Step Result | Observed result of one step within an execution | Step 3: discounted total displays correctly |
| Attempt | A single execution try, which may increment on retry | Attempt 1 blocked, Attempt 2 passed |
| Evidence | Proof attached to a step, execution, or entire test run | Screenshot, log, HAR, or output file |

A test case describes what to test. An execution records what happened in one run. Step results record each concrete step. If a test case is re-run after a defect fix, create a new execution or attempt per tool convention, keep the link to the previous run, and do not overwrite historical records.

## 3. Preparing Before Recording

Before executing the first step, verify the test case and input conditions. Starting on the wrong build, wrong data, or unready environment can invalidate results even if steps are executed accurately.

### 3.1. Confirming the Test Case and Version

Check the Test Case ID, title, objective, version or revision, preconditions, input data, and expected results. Ensure the test case is the approved version for the test cycle. If instructions are ambiguous, missing data, or contradictory, ask the test case owner and record the clarification before proceeding.

Do not arbitrarily modify approved test case content during execution to match observed behavior. If a step is found to be outdated, record the discrepancy, propose an update, or link a change request per process.

### 3.2. Recording Build and Environment

At start time, record at minimum:

- Test Run ID and Test Execution ID.
- Test Case ID and revision.
- Release version, Build ID, source revision, or artifact digest when available.
- Environment: local, test, integration, staging, or project-defined environment name.
- Browser, operating system, device, runtime, or JDK if relevant.
- Database/schema revision and versions of critical supporting services when test-dependent.
- Profiles, feature flags, locale, timezone, or settings affecting behavior.
- Start time, executor, and recording timezone.

Do not simply write `staging` or `Chrome`. Record the actual resolved version if it can change. Do not include passwords, tokens, cookies, private keys, or secrets in execution records.

### 3.3. Verifying Data and Preconditions

Check accounts, roles, business data, record states, access permissions, and dependent services. If the test requires a `PENDING` order, verify the order is in that exact state before starting. If the test requires a user with a specific role, verify the account has that role assigned.

Record data reference IDs or fixture versions rather than copying sensitive data into reports. If preconditions are not met and cannot be safely restored, mark the test blocked per convention; do not continue by manually altering data without recording it.

### 3.4. Preparing Evidence Collection

Identify the tools and storage locations for screenshots, logs, videos, exported files, or query outputs. Check write permissions and naming conventions so evidence links to the Test Run ID, Execution ID, Test Case ID, and step number. If logs are collected automatically, confirm they can be queried by run.

## 4. Recording Results at Each Step

Each step in a test case has an action and an expected result. During execution, the tester should record the actual result immediately after that step, before moving to the next one. Immediate recording reduces mistakes from misremembering or interference from later states.

### 4.1. Preserving Actions and Expected Results

Read the exact approved step content. Do not abbreviate in ways that drop critical conditions. If a step requires logging in with a `CUSTOMER` role account, record the exact account type used. If a step requires entering a specific value, record the value or data reference ID used.

The expected result is the comparison criterion. Do not edit expected results after observing a different actual result. If requirements changed, update the test case through the change management process and identify which version applies to the run.

### 4.2. Describing Verifiable Actual Results

Actual results must describe what was observed, not generic remarks like "OK," "error," or "incorrect." State:

- Status or content returned by the system.
- Actual values and units if applicable.
- Displayed messages, HTTP codes, error codes, or transaction statuses.
- Observed timestamp or duration when meaningful.
- Input data or related resource IDs.
- Specific difference from the expected result.

For example, instead of writing "Total is wrong," write "After applying code `PROMO10`, checkout page displays total 900,000 VND; expected result is 850,000 VND per order data `ORD-QA-041`." This provides the actual value, the benchmark value, and the data needed to reproduce.

### 4.3. Recording Passed Steps Before a Failed Step

If steps 1 and 2 pass and step 3 fails, keep the results of all three steps. Do not change all steps to fail simply because the final execution failed. Subsequent unexecuted steps must be marked `Not Run`, `Blocked`, or the status corresponding to the reason.

This is especially important when a test involves multiple data creation or state-changing actions. Step-by-step records show how far the system progressed and save investigators from repeating actions that already succeeded.

### 4.4. Recording Conditional or Not Applicable Steps

If a test case has conditional branches, record the observed condition and the branch taken. For non-applicable steps, clearly state the reason and the basis for the decision. Do not leave steps blank, as readers will not know whether they were forgotten, skipped, or unnecessary.

## 5. Status Conventions for Steps and Overall Tests

Status names may differ across tools, but meanings must be consistent. Steps and the overall test can also have different statuses: a test can contain several passed steps, one failed step, and remaining steps not run.

| Status | Step-Level Meaning | Test-Execution-Level Meaning |
|---|---|---|
| Passed | Action executed and actual result meets expectation | All mandatory steps completed and meet criteria |
| Failed | Observed result violates expectation or assertion | At least one mandatory step failed per aggregation rules |
| Blocked | Cannot execute or continue due to missing prerequisite | Cannot conclude because environment, data, permissions, or dependencies are unready |
| Not Run | Step has not been executed | Test has not started or was not included in execution |
| Skipped | Step intentionally bypassed per branch or recorded decision | Test excluded from the run per approved rules |
| Inconclusive | Observed, but evidence is insufficient to conclude | Execution lacks sufficient basis to conclude pass or fail |
| Aborted | Step stopped due to execution cancellation or orchestration failure | Entire execution halted mid-run |

Do not use `Blocked` instead of `Failed` when clearly wrong behavior has been observed. Do not use `Skipped` to hide forgotten steps. If a test is interrupted after a failed step, keep the fail result of that step and mark subsequent steps as not run or aborted per convention.

### 5.1. Test Status Aggregation Rules

The team must agree on aggregation rules before a campaign starts. A common rule set is:

- If a mandatory step fails, the test execution is concluded as `Failed`.
- If no step failed, but a mandatory condition is blocked and cannot continue, the execution is concluded as `Blocked`.
- If all mandatory steps pass and conditional branches are handled properly, the execution is `Passed`.
- If the test is bypassed per an approved decision, record `Skipped` with the reason.
- If evidence is insufficient to determine the outcome, record `Inconclusive` and describe what is missing.

Some tools have different rules, such as prioritizing aborted status or having a dedicated status for setup failure. Use project conventions and do not alter aggregation logic across reports.

## 6. Step-by-Step Recording Table Template

A minimal execution table can use the following columns:

| Step | Action Executed | Expected Result | Actual Result | Status | Evidence/Notes |
|---:|---|---|---|---|---|
| 1 | Log in with valid customer account | User enters account page | Account page displays customer name `QA Customer 041` | Passed | `step-01-login.png` |
| 2 | Add product `SKU-001` to cart | Cart has one product, quantity 1 | Cart shows `SKU-001`, quantity 1 | Passed | `step-02-cart.png` |
| 3 | Enter code `PROMO10` and apply | 50,000 VND discount, total becomes 850,000 VND | Total displays 900,000 VND; message shows promo code applied successfully | Failed | `step-03-promo.png`, defect `BUG-241` |
| 4 | Proceed to checkout | Checkout page shows discounted total | Not executed because step 3 failed and procedure requires stopping | Not Run | None |

The example table only illustrates the recording format. Values, test IDs, and evidence must be replaced with actual project data. If the test management tool has dedicated fields per step, enter them directly into those fields instead of writing only in a general comment.

### 6.1. When Are Additional Columns Needed?

For high-risk or multi-action tests, you can add:

- Start and end timestamps for each step.
- Input data or created resource IDs.
- Executor if there is a handover between steps.
- Response codes, response times, or measured values.
- Defect ID, incident ID, or blocker ID.
- Attempt number and link to previous execution.

There is no need to repeat all metadata on every row if the tool already attaches metadata at the execution level. However, each step must have a linking key so that when data is exported separately, it remains traceable to its test run and test case.

## 7. Execution and Recording Workflow

A controlled manual workflow can be implemented with these steps:

1. **Open execution.** Select the right Test Run ID and Test Case ID; create an execution record or attempt per convention.
2. **Verify baseline.** Check build, environment, browser/OS/runtime, configuration, and data.
3. **Confirm preconditions.** Record initial state and required data references.
4. **Execute each step.** Perform the exact described action; do not skip steps or alter data without recording it.
5. **Record actual result immediately.** Compare against expected result and select the status for each step.
6. **Collect evidence.** Take screenshots, save logs, or record response codes as soon as a deviation is observed.
7. **Handle deviations.** Stop, continue, or mark blocked according to test rules and the safety of subsequent steps.
8. **Aggregate status.** Apply pass/fail/blocked rules and record reasons for unexecuted steps.
9. **Link defect or blocker.** Create or link a ticket when issues occur; retain reproduction details and evidence.
10. **Finalize execution.** Record end time, conclusion, executor, and any deviations from the plan.

If a test is interrupted, record the status at the stopping point, the last completed step, and conditions required to resume. Do not automatically resume from an intermediate step if prior steps had side effects or system state changed; re-verify preconditions before resuming.

## 8. Collecting and Linking Evidence

Evidence allows others to verify results without having to take the executor's word for it. Evidence must match what is being verified and have a clear link to the step or execution.

### 8.1. Types of Evidence

| Type | Used to Prove | Notes |
|---|---|---|
| Screenshot | UI content or state at observation time | Capture enough context; do not expose sensitive data |
| Video | Action sequence and state transitions | Record timestamp, app version, and restrict access permissions |
| Application log | Application-side processing behavior | Filter by time, request ID, or Test Run ID |
| Browser console/network log | JavaScript errors, requests/responses, and HTTP codes | Mask tokens, cookies, and personal data |
| API response | Response body, status code, and relevant headers | Save sanitized payload and correlation ID |
| Database query/result | Data state requiring verification | Record query, timestamp, and environment; avoid exporting sensitive data |
| File export/report | Downloaded output or generated report | Keep filename, checksum, and timestamp when needed |
| Manual observation | Behavior hard to automate or requiring human judgment | Describe concrete observation criteria and verifier |

### 8.2. Naming and Linking Artifacts

Filenames or metadata should contain necessary identifiers, for example:

```text
TR-QA-2026-041/
  EX-00037/
    TC-PROMO-014/
      step-01-login.png
      step-02-cart.png
      step-03-promo.png
      execution-notes.md
```

This is a reference structure. If the tool stores artifacts in an object store, use the URI or Artifact ID and record the link in the step record. Do not simply write "screenshot attached" without indicating which file supports which step.

### 8.3. Preserving Integrity and Context

Do not edit images or logs in ways that alter the meaning of the evidence. If sensitive data must be masked, retain the original in a policy-controlled location and save the redacted version for reports. Record the timestamp, source, collector, and checksum when high traceability is required.

A single screenshot may not prove a sequence of behaviors. For timing-dependent bugs or state transitions, combine screenshots with videos, logs, or request traces. Evidence should answer a specific question; do not collect data more broadly than necessary.

## 9. Recording Deviations and Opening Defects

When actual results differ from expected results, first confirm the test ran on the right version and data. Then clearly record the deviation and evidence before opening a defect.

A defect report may include:

- Title stating the wrong behavior and reproduction conditions.
- Test Case ID, Test Run ID, Execution ID, and Step ID.
- Relevant build, environment, configuration, browser/OS/runtime.
- Preconditions and reference data.
- Ordered reproduction steps.
- Expected result and actual result.
- Reproduction frequency or number of attempts, if checked.
- Screenshots, logs, requests/responses, or related artifacts.
- Severity/impact and affected business flows.

Do not open multiple duplicate defects just because the same bug appears across multiple test cases. Link multiple executions to one defect if they share a verified root cause. If the root cause is unclear, record the symptom and let the triage process classify it.

### 9.1. Distinguishing Defects from Blockers

If the test executed the step and observed incorrect product behavior under valid conditions, record `Failed` and link a defect. If the step could not be executed due to unready environment, permissions, or data, record `Blocked` and link a blocker. If the test harness or user action was erroneous, record an execution error or procedural deviation per convention; do not immediately blame the product.

### 9.2. Recording Deviations from the Test Case

Sometimes testers must alter actions because the UI or data differs from instructions. Clearly record the original step, actual action used, reason for the change, and approver if needed. The result of a run with such a deviation may need to be marked inconclusive or re-run using an updated test case.

## 10. Handling Skipped, Blocked, or Interrupted Steps

Not every test runs to the final step. The record must accurately reflect the part executed and why the rest has no result.

- **Blocked before starting:** record missing conditions, readiness evidence, and affected dependent tests.
- **Blocked mid-run:** record the last completed step, the step encountering the blocker, data state after that step, and unexecuted steps.
- **Intentionally skipped:** record the reason, approval basis, and excluded scope.
- **Aborted:** record who or what mechanism stopped it, timestamp, and last observed state.
- **Inconclusive:** describe missing or conflicting evidence preventing a conclusion.

If a test stops after creating data or sending requests with side effects, record resource IDs and states that may persist. This helps the person taking over avoid resending unsafe actions or mistakenly using mutated data.

## 11. Re-Running and Preserving Execution History

Re-running may aim to verify bug reproducibility, retest after a defect fix, or resume a blocked test. Each run must have its own record linked to the previous one.

Before re-running:

1. Identify the reason for re-running: confirm bug, retest after fix, resume after blocker, or recheck due to procedural deviation.
2. Confirm whether the build is new or old, artifact digest, and actual configuration.
3. Identify data to create fresh, reset, or retain; do not reuse mutated data if the test requires an initial state.
4. Create a new Execution ID or Attempt ID per convention.
5. Link the new execution to the defect, blocker, and previous execution.
6. Record the new result without editing old results.

If a defect is fixed in a new build, the retest must indicate the build containing the fix. Related regression tests should also be selected via impact analysis. A pass on an old build does not prove a fix is verified; a fail on an old build must not be overwritten by a new result.

## 12. Example Execution Record in YAML

A structured record helps tools aggregate results and query by Test Run ID. The example below illustrates a test with one failed step and a subsequent unexecuted step:

```yaml
test_execution:
  test_run_id: "TR-QA-2026-041"
  execution_id: "EX-00037"
  attempt: 1
  test_case:
    id: "TC-PROMO-014"
    revision: 3
    title: "Apply valid promo code"
  tester: "qa.operator-02"
  started_at: "2026-12-11T09:15:00+07:00"
  finished_at: "2026-12-11T09:18:42+07:00"
  target:
    build_id: "build-1842"
    environment: "staging"
    browser: "Chromium <resolved-version>"
  data:
    order_ref: "ORD-QA-041"
    promo_ref: "PROMO10"
  steps:
    - step: 1
      action: "Log in with customer account"
      expected: "Account page displays"
      actual: "Account page displays QA Customer 041"
      status: "PASSED"
      evidence: ["step-01-login.png"]
    - step: 2
      action: "Apply code PROMO10"
      expected: "Total becomes 850000 VND"
      actual: "Total displays 900000 VND"
      status: "FAILED"
      evidence: ["step-02-promo.png"]
      defect_id: "BUG-241"
    - step: 3
      action: "Proceed to checkout"
      expected: "Checkout page displays discounted total"
      actual: "Not executed because step 2 failed"
      status: "NOT_RUN"
  final_status: "FAILED"
```

Values are illustrative only. In a real system, the `actual` field must contain concrete observations, `evidence` must point to real artifacts, and sensitive information must be removed or masked per policy. If the tool already stores Test Case ID, Test Run ID, and build in top-level metadata, manual repetition is unnecessary, provided relationships are preserved when exporting reports.

## 13. Aggregating Results and Execution Reporting

Manual execution reports must reflect both individual test statuses and the completeness of scope. Do not report only pass/fail counts while omitting blocked, skipped, or not run tests.

Example of a campaign with 40 test cases:

| Final Status | Count | Meaning |
|---|---:|---|
| Passed | 29 | Completed and met expectations |
| Failed | 4 | Deviation observed |
| Blocked | 3 | Missing conditions to execute or continue |
| Skipped | 2 | Bypassed per recorded decision |
| Not Run | 2 | Not yet executed |
| **Total** | **40** | Entire planned scope |

Pass rate must explicitly state its denominator. If calculated over tests with a pass or fail conclusion, the formula is:

```text
Pass rate = Passed / (Passed + Failed) × 100%
           = 29 / (29 + 4) × 100%
           ≈ 87.9%
```

This rate describes the subset of tests with a pass/fail conclusion. It does not mean all 40 tests have been verified. Reports should simultaneously show completion rate, blocked/skipped/not run counts, high-risk tests lacking results, and open defects.

A good report should contain:

- Scope and objective of the test cycle.
- Test Run ID, build, environment, configuration, and execution timeframe.
- Test counts by status and denominators for all rates.
- Failed steps and associated defects.
- Blocked, skipped, and not run tests with reasons.
- Evidence and links to artifacts.
- Deviations from test cases or environmental conditions during the run.
- Residual risks and recommended next steps per project process.

## 14. Common Mistakes and How to Prevent Them

| Mistake | Consequence | Prevention |
|---|---|---|
| Recording only pass/fail at the test level | Unknown which step caused the deviation | Record actual results at each step |
| Writing "OK," "error," or "incorrect" | Insufficient information to reproduce or triage | State specific values, statuses, messages, and differences |
| Recording results only after finishing the run | Easy to forget details or misassign steps | Record immediately after each step |
| Editing expected result when actual differs | Hides deviations or changes criteria mid-run | Preserve test case revision and propose updates separately |
| Marking unexecuted steps as fail | Skews metrics and obscures execution scope | Use Not Run, Blocked, or Aborted based on the cause |
| Omitting build and environment | Impossible to identify what was tested | Save baseline metadata at the execution level |
| Attaching screenshots without step links | Viewers do not know what each image proves | Attach Artifact ID/URI to specific steps or executions |
| Retrying and overwriting the previous run | Loses history and prevents result comparison | Create a new execution/attempt and link the old one |
| Opening defects without actual results | Developers must ask follow-up questions or reproduce from scratch | Record expected, actual, data, environment, and evidence |
| Failing to record procedural deviations | Results may be mistaken for following the script | Record actual actions taken and reason for the change |
| Including secrets in screenshots or logs | Information leakage via artifacts | Mask sensitive data and control access permissions |

## 15. Checklist for Recording Steps and Actual Results

**Before Running**

- [ ] Selected the right Test Case ID and approved revision.
- [ ] Created or opened the right Test Run ID and Execution ID.
- [ ] Verified build, environment, configuration, and platform.
- [ ] Checked preconditions, data, and access permissions.
- [ ] Prepared evidence storage location and naming conventions.

**During Execution**

- [ ] Executed each step's exact action.
- [ ] Recorded actual results immediately after observing them.
- [ ] Compared actual against expected and assigned the right status.
- [ ] Saved evidence and linked it to the corresponding step.
- [ ] Clearly recorded blocked, skipped, aborted, or not run steps with reasons.
- [ ] Recorded any deviations from the test case and data used.

**Upon Completion**

- [ ] Aggregated execution status per project rules.
- [ ] Linked defects or blockers to relevant steps and evidence.
- [ ] Recorded end time and executor.
- [ ] Preserved history when re-running via new execution/attempt records.
- [ ] Verified artifacts are accessible and contain no secrets.
- [ ] Report completely shows pass, fail, blocked, skipped, and not run counts.

Recording executed steps alongside actual results turns manual testing into reviewable and reproducible evidence. When each step preserves its action, expected result, actual observation, status, and evidence links, the team can pinpoint exactly where deviations occur, manage defects better, and produce reports that accurately reflect the executed scope.
