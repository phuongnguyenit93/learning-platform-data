# Outputs: Results, Evidence, Defects, and Next Decisions

A test cycle only holds operational value when readers can answer six questions: what was tested, on which version and environment, what was the result of each case, where is the evidence located, what defects or risks remain, and what decision or action is needed next. A single line reading "test pass" is not enough to answer those questions.

Test outputs must connect execution results with evidence, defects, and decisions. This linkage helps developers reproduce bugs, testers re-evaluate after fixes, release owners understand risk levels, and operations teams trace what happened in a specific pipeline run.

## 1. Objectives and Principles of Test Outputs

The output of a test run typically comprises a summary report, detailed per-test-case results, evidence files, a list of defects or issues to track, root-cause analysis, and next decisions. These parts may live in one test management system or across multiple tools, but they must be linkable via stable identifiers.

Usable outputs must meet the following principles:

- **Complete:** shows planned scope, executed scope, results, blocked cases, unrun cases, and exceptions.
- **Traceable:** every result links to its corresponding test case, requirement or risk, run, build, and evidence.
- **Reproducible:** records sufficient source code, environment, data, configuration, and execution method details so another team can investigate or rerun.
- **Honest:** retains failed runs and retries; never turns an unstable result into a PASS simply because a subsequent attempt succeeded.
- **Actionable:** bugs have assignees, impact levels, statuses, and next steps; decisions have explicit conditions and accountable owners.

Three concepts must be separated. **Execution results** describe what happened to test cases. **Quality evaluation** interprets those results in the context of scope and exit criteria. **Decisions** determine whether the team can proceed, needs to accept risk, must fix bugs, or needs to rerun. The three concepts are related but cannot substitute for one another.

## 2. Structure of an Output Package

| Component | Required Content | Question Answered |
|---|---|---|
| Run information | Run ID, timestamps, build, commit, environment, test suite, and configuration | Which run produced these results? |
| Summary report | Planned, executed, PASS, FAIL, FLAKY, BLOCKED, NOT RUN, and INCONCLUSIVE counts | How much of the scope was executed? |
| Detailed results | Per-test-case status, duration, attempt, error message | Which cases passed or failed? |
| Evidence | Logs, screenshots, videos, traces, relevant input and output data | What data proves the result? |
| Defects and issues | Defect ID, severity, priority, preliminary cause, assignee | What needs to be fixed or investigated? |
| Analysis and decision | Exit criteria assessment, residual risks, GO/NO-GO or equivalent status | Can we move to the next step? |
| Next actions | Tasks, owners, due dates, closing conditions | Who will do what after this run? |

The summary report helps decision-makers grasp the situation quickly. Detailed results and evidence serve investigation. The defect and action list ensures issues do not disappear once the report is published. Never save only a dashboard screenshot, as an image typically lacks sufficient data to trace individual cases.

## 3. Recording Execution Context for Reproducibility

Test results are only meaningful when the conditions under which they were created are known. Each run should have a unique Run ID and record at least the following details:

| Info Group | Fields to Store |
|---|---|
| Identification | Run ID, suite name, test suite version, triggering person or pipeline |
| Source code | Build number, commit SHA, branch, application or deployment package version |
| Environment | Environment name, dependent service versions, OS, runtime, browser, or device |
| Data | Dataset or fixture version, test data ID, data cleanup state |
| Configuration | Config file or version, feature flags, non-sensitive environment variables |
| Execution method | Command or job, runner, worker count, parallel mode, timeouts, retry policy |
| Timing | Start and end timestamps, time zone, duration |
| Randomness | Random seed or randomly generated input parameters, if any |

Do not log passwords, tokens, secret keys, or unnecessary personal data in reports and logs. If referencing sensitive configuration is needed, store the secret name or version in the secret management system rather than storing its value.

This information is especially important when comparing results between two runs. If the build is identical but data, feature flags, or dependent service versions differ, one cannot conclude that the two runs occurred under the same conditions.

## 4. Result Classification and Metric Aggregation

Each test case needs a clear final status. The following status set can be used, provided the team agrees on definitions and applies them consistently:

| Status | Meaning | Handling |
|---|---|---|
| PASS | Execution steps completed and actual results meet expected criteria | Save evidence and record successful run |
| FAIL | Actual results do not meet expected criteria | Collect evidence, classify cause, and create or link defect |
| BLOCKED | Cannot execute or conclude because prerequisites are not ready | Clearly record missing condition and owner to resolve |
| NOT RUN | Within planned scope but not yet executed | Record reason, e.g., time constraints or excluded from run schedule |
| FLAKY | Results fluctuate across attempts under supposedly equivalent conditions | Preserve history of every attempt and open stability investigation |
| INCONCLUSIVE | Executed, but data or evidence is insufficient to conclude PASS or FAIL | Gather additional evidence or redesign verification steps |

BLOCKED and NOT RUN are not PASS. Nor do they automatically prove the product has a bug. Reports must keep these two statuses separate so readers see the unverified portion of scope.

If the system allows retries, save every attempt with timestamp, runner, logs, and result. For example, if the first attempt FAILS and the second PASSES, the final result must not be silently overwritten as PASS. That case should be marked FLAKY or an equivalent status per team convention, while retaining both attempts for investigation.

### 4.1. Basic Metrics

Assuming each test case in scope has exactly one final aggregated status:

- **Total planned:** all test cases within the run's scope, including unrun or blocked cases.
- **Executed:** PASS + FAIL + FLAKY + INCONCLUSIVE.
- **Execution coverage:** executed test cases divided by total planned test cases.
- **PASS rate:** PASS count divided by executed count.
- **FAIL rate:** FAIL count divided by executed count.
- **FLAKY rate:** FLAKY count divided by executed count.
- **BLOCKED rate:** BLOCKED count divided by total planned test cases.

When the denominator is 0, record N/A instead of displaying 0%. Every report must state the formulas and applicable scope clearly. If the team uses a different formula, publish that formula to prevent misleading comparisons across dashboards.

A high PASS rate is insufficient to conclude a test cycle succeeded. A single critical test case FAILING can fail release criteria even if most other cases PASS. Similarly, low coverage or many BLOCKED cases reduce confidence in the results.

## 5. Collecting and Managing Evidence

Evidence is data supporting verification of a result or reproduction of an issue. Depending on test type, evidence can include:

- Logs from the test runner, application, services, and pipeline.
- Screenshots or videos capturing UI behavior.
- Traces, stack traces, request/response details, and cross-service correlation IDs.
- Input data, output data, fixtures, or related data states.
- Performance reports, metrics, profiles, or resource check results.
- Query results or system state snapshots at test time, when storage is permitted.

An evidence file is only useful when others know which run and test case it belongs to. Each piece of evidence should have these attributes:

| Attribute | Purpose |
|---|---|
| Evidence ID | Unique identifier referenced in reports and defects |
| Run ID | Links to the run that generated the evidence |
| Test case ID and attempt | Identifies the corresponding case and attempt |
| Evidence type | Log, screenshot, trace, video, data, or report |
| Timestamp | Identifies collection time and correlates with system logs |
| Source | Runner, service, pipeline, or tool that generated the file |
| Path or URL | Access location with proper authorization |
| Brief description | Explains what the evidence proves |

Evidence should be organized by Run ID, test case ID, and attempt. For example:

~~~text
RUN-2026-0412/
  summary/
    execution-report.html
  TC-ORDER-014/
    attempt-1/
      runner.log
      request-response.json
      trace.zip
    attempt-2/
      runner.log
  TC-USER-008/
    attempt-1/
      screenshot.png
~~~

Directory names are examples only; what matters is that the convention is stable and applied automatically where possible. Reports should contain direct links to evidence rather than expecting readers to search large folders manually.

Before ending a run, verify that files exist, open cleanly, are not truncated, and have proper access permissions. For large logs or files, keep the raw file in storage and quote relevant excerpts in defects. Do not edit original evidence in ways that erase source provenance; if sensitive data masking is needed, save a processed copy per procedure while maintaining traceability to the protected source.

## 6. Logging, Analyzing, and Managing Defects

Not every FAIL is a product defect. Causes can come from application code, test scripts, environment, data, dependent services, configuration, or timing limits. Accurate classification before handoff reduces misrouted bugs and prevents wasted investigation time.

When a test case FAILS, proceed in order:

1. Confirm the test case, application version, data, and preconditions match the plan.
2. Inspect logs and evidence to find the first step that deviated.
3. Attempt to reproduce under the same conditions or an equivalent environment.
4. Compare with results from previous builds or runs to spot related changes.
5. Perform preliminary root-cause classification: product, test script, environment, data, configuration, dependent service, or timing/concurrency.
6. Create a new defect or link to an existing defect; avoid filing duplicate bugs for the same root cause.
7. Document uncertainties for the assignee to continue investigating, rather than asserting a cause without evidence.

A quality defect should contain:

- Defect ID and title describing the symptom.
- Impact severity and fix priority.
- Preconditions, environment, build, and related data.
- Concise, repeatable reproduction steps.
- Expected result and actual result.
- Reproduction frequency or instability notes.
- Test case ID, Run ID, attempt, and Evidence ID.
- Impact scope, risks, and workarounds if available.
- Assignee, status, and next step.

**Severity** describes the seriousness of the impact on the product or users. **Priority** reflects the order of resolution given release plans and context. A high-severity bug often needs high priority, but the two concepts must still be recorded separately. For example, a bug severely impacting a rarely used flow may have high severity; the release team still weighs user scope, mitigations, and operational commitments when deciding fix order.

The defect lifecycle usually moves through states such as New, Triaged, Assigned, In Progress, Fixed, Ready for Retest, Verified, and Closed. If retesting still fails, transition to an appropriate state like Reopened and attach new evidence. Only close a defect when the fix has been verified on a specific build, results meet criteria, and related regression tests find no side effects.

## 7. Handling Unstable Tests (Flaky Tests)

A flaky test is a test case that produces different results across runs under supposedly equivalent conditions, without an intentional change explaining the difference. Common causes include timing dependencies, race conditions, shared data, run order, external services, runner resources, or improper wait handling.

A successful retry only supplies extra diagnostic data; it does not prove the test is stable. When a flaky test is detected:

1. Save all attempts, including the initial failure and the retry.
2. Record build, runner, timestamp, data, configuration, and concurrency level.
3. Compare logs and traces across attempts to pinpoint differences.
4. Inspect data isolation, synchronization conditions, timeouts, and external dependencies.
5. File a test suite maintenance defect or infrastructure issue, linking a product defect only when evidence warrants it.
6. Assign an owner and resolution deadline; track recurrence frequency.

If a flaky test must be quarantined to keep the pipeline moving, record the reason, approver, impact scope, risk controls, and review deadline. Quarantined tests must continue to be tracked in reports so quality signals are not lost. Never retry indefinitely or silently ignore failures until the pipeline turns green, as doing so obscures the true state of the test suite.

Flaky rates can be tracked by test case, suite, runner, and time window. An upward trend usually signals a need to investigate shared data, CI resources, or test framework changes. Once fixed, rerun repeatedly under representative conditions and confirm stable results before removing quarantine.

## 8. Making Post-Testing Decisions

Decisions must rely on exit criteria agreed before running, flow criticality, evidence quality, and residual risks. Never decide solely based on green status or the PASS rate on a dashboard.

A commonly used decision set:

| Decision | Typical Conditions | Action |
|---|---|---|
| GO | Mandatory scope verified; exit criteria met; no release-blocking bugs remain; complete evidence | Proceed to next step per workflow |
| GO WITH RISK | No NO-GO conditions; remaining risks described, assessed, and accepted by authorized owner | Record approver, mitigations, and resolution deadline |
| NO-GO | Critical bugs present, mandatory flows failed, or exit criteria unmet | Halt release or return to bug-fixing step |
| BLOCKED | Cannot execute sufficiently because environment, data, permissions, or dependencies are unready | Assign blocker resolution and schedule rerun |
| INCONCLUSIVE | Conflicting evidence, overly incomplete scope, or insufficient basis to evaluate | Conduct additional testing or collect evidence before deciding |

Example exit criteria might include: all mandatory test cases executed; critical business flows pass; zero open critical-severity defects; remaining low-severity bugs have disposition plans; flaky rate within agreed team threshold; and evidence for failed cases accessible. Specific thresholds must derive from project quality policy, never invented after seeing results.

Every decision must record the decision-maker or approver, timestamp, evaluated version, rationale, accepted risks, and conditions to fulfill before the next milestone. If a decision changes after a fix or new data, create a new decision record linked to the new run; do not silently overwrite the history of the old decision.

## 9. End-to-End Output Generation Process

### Before Running

- Lock down scope, test suite, test suite version, and exit criteria.
- Confirm build, environment, data, configuration, and dependent services.
- Check runners, permissions, storage capacity, and clock sync.
- Generate Run ID; log baseline details for reproducibility.
- Confirm storage locations for reports, logs, and evidence; verify read access.

### During Running

- Record status and execution duration for every test case.
- Collect logs, traces, screenshots, or related data as events occur.
- Retain per-attempt history if retries occur.
- Clearly note BLOCKED, NOT RUN, or INCONCLUSIVE cases along with reasons.
- Classify and route failures per workflow; do not assert root causes when data is insufficient.

### After Running

- Reconcile planned test case count against total final statuses; verify counts are neither missing nor double-counted.
- Verify links across evidence, Run ID, test case ID, and defect ID.
- Aggregate results, execution coverage, PASS/FAIL/FLAKY rates, and unverified portions.
- Evaluate exit criteria and record decision along with accountable owner.
- Create a follow-up action list with owners and deadlines.
- Archive reports and evidence per project retention policy.

## 10. Integrating Outputs into CI/CD

In CI/CD, each pipeline run should produce a result bundle accessible directly from the executed job or build. Standard result formats like JUnit XML can be used for CI tools to parse test case statuses, combined with HTML reports, logs, and separate artifacts for evidence. Regardless of tooling, maintain links from the pipeline run to test cases, attempts, defects, and artifacts.

A pipeline can separate quality gates by risk level:

- **Smoke tests:** confirm the system boots and minimal flows work before running large suites.
- **Mandatory tests:** check critical flows and release-blocking conditions.
- **Regression tests:** evaluate whether existing features are affected by new changes.
- **Deep tests:** run extended checks like performance, compatibility, or endurance on schedules and by risk level.

Pipeline rules must specify which statuses fail a job, which block a job, and how quarantined tests are handled. For instance, FAIL on a mandatory test can halt the pipeline; BLOCKED due to environment should trigger an infrastructure alert; FLAKY must be logged and routed to the investigation workflow. Retries should be strictly capped with clear intent.

Artifacts require an appropriate retention policy. Evidence from failed runs or release-decision runs usually needs longer retention than ephemeral logs. If artifacts expire, reports should indicate archive status and alternate paths per policy. This helps the team still trace results when investigating post-release incidents.

## 11. Test Run Report Template

The template below can serve as a starting point. Adjust fields to match project test types and tools, while preserving identifier links.

~~~markdown
# Test Report

## 1. Run Information
- Run ID:
- Test suite / version:
- Build / commit:
- Environment:
- Dataset / configuration:
- Triggering pipeline or person:
- Start / end time:

## 2. Scope
- Planned scope:
- Excluded scope and reasons:
- Exit criteria:

## 3. Results Summary
- Total planned:
- PASS:
- FAIL:
- FLAKY:
- BLOCKED:
- NOT RUN:
- INCONCLUSIVE:
- Execution coverage:
- PASS rate:

## 4. Notable Results
| Test Case | Status | Attempt | Evidence ID | Defect ID | Notes |
|---|---|---|---|---|---|

## 5. Defects and Risks
| Defect ID | Severity | Priority | Status | Owner | Risk |
|---|---|---|---|---|---|

## 6. Evidence
| Evidence ID | Test Case / Attempt | Type | Link | Description |
|---|---|---|---|---|

## 7. Decision
- Decision: GO / GO WITH RISK / NO-GO / BLOCKED / INCONCLUSIVE
- Rationale:
- Accepted risks:
- Approver:
- Timestamp:

## 8. Next Actions
| Task | Owner | Due Date | Completion Criteria |
|---|---|---|---|
~~~

The report must be stored alongside or linked to detailed data. Non-applicable fields should be marked N/A with a reason when needed, rather than left blank so readers know whether data is missing or irrelevant.

## 12. Example: Reading and Interpreting Results

Suppose a regression suite has 120 test cases. After the run, the report records:

| Status | Count |
|---|---:|
| PASS | 111 |
| FAIL | 2 |
| FLAKY | 1 |
| INCONCLUSIVE | 2 |
| BLOCKED | 3 |
| NOT RUN | 1 |
| **Total planned** | **120** |

There were 116 executed test cases. Execution coverage is 116/120, approximately 96.7%. The PASS rate is 111/116, approximately 95.7%. Three BLOCKED test cases and one NOT RUN test case indicate four scenarios remain insufficiently verified.

One of the two FAIL test cases belongs to a mandatory business flow and has evidence showing the actual response differs from the defined API contract. The team files a defect, links request/response logs and traces to the Run ID, and confirms the bug reproduces on the same build. Even though the PASS rate exceeds 95%, the right decision remains NO-GO if exit criteria require mandatory flows to pass.

Next actions must be concrete: the development team investigates the linked defect; the testing team retains the dataset and reproduction steps; the environment owner resolves the three BLOCKED cases; the test suite owner investigates the FLAKY test. Once a fix is available and environment conditions are ready, rerun affected tests along with needed regression, generate a new Run ID, and make a decision based on fresh evidence. The old run is preserved for historical traceability.

This example shows a good report does not merely answer "how many tests passed." It explains what was verified, what was not, which bugs impact the decision, and who needs to act next.

## 13. Pre-Publication Quality Checklist for Reports

Before marking a run complete, the operator should verify:

- [ ] Run ID, build, commit, environment, data, and configuration are fully recorded.
- [ ] Total status counts match planned scope; exclusions have stated reasons.
- [ ] PASS, FAIL, FLAKY, BLOCKED, NOT RUN, and INCONCLUSIVE are consistently distinguished.
- [ ] Every significant FAIL has evidence and a corresponding defect or investigation note.
- [ ] Retry history is retained; initial failures are not overwritten.
- [ ] Evidence links open properly and recipients have access permissions.
- [ ] Defects include severity, owner, and next steps.
- [ ] Exit criteria are evaluated; the decision has rationale and an accountable owner.
- [ ] Accepted risks have mitigations and review deadlines.
- [ ] Post-testing actions have owners and due dates.

Complete test outputs form a traceable chain: **requirement or risk → test case → execution run → evidence → defect or result → retest and regression → decision**. When this chain is consistently maintained across runs and in CI/CD, teams can reproduce results, address bugs with facts, track test suite stability, and make data-driven release decisions.
