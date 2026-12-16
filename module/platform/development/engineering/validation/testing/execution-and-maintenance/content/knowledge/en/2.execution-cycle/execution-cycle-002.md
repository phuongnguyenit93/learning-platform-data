# Criteria for Starting, Pausing, Resuming, and Ending a Test Cycle

A test cycle only yields reliable conclusions when the team knows clearly when conditions are sufficient to start, when to stop to protect result validity, what must be restored before resuming, and what evidence permits declaring completion. These decisions must rely on agreed criteria, the actual state of the environment and data, and traceable evidence.

In this lesson, a **test cycle** is a body of work with a defined scope, objectives, software version, configuration, environment, data, resources, and exit criteria. A cycle may include multiple test runs, multiple test groups, and retest rounds after bug fixes. Therefore, a single run ending does not necessarily mean the test cycle has ended.

## 1. Four Lifecycle Control Decisions

The testing team needs to make four distinct decisions:

| Decision | Question to answer | Output to record |
|---|---|---|
| Start | Are minimum conditions for meaningful testing ready? | Go or No-go, permitted execution scope, and approver |
| Pause | Is there an incident causing continued execution to add risk or unreliable results? | Paused scope, reason, timestamp, state, and recovery criteria |
| Resume | Has the pause cause been resolved and is the test state reproducible? | Resumed scope, re-verification steps, and approver |
| End | Have objectives and exit criteria been met, or have remaining risks been explicitly decided? | Conclusion, exceptions, residual risks, evidence, and approver |

These decisions must not be inferred solely from a feeling of "being ready," the count of executed test cases, or a single pass rate. They must reference the test plan, acceptance criteria, risk thresholds, and evidence from the test cycle itself.

## 2. Establishing Criteria Before Execution

Start and end criteria must be agreed upon in the test plan or cycle coordination document prior to execution. Waiting until results arrive to set thresholds can cause the team to inadvertently shift evaluation standards to rationalize an underperforming outcome.

Each criterion should have four attributes:

- **Measurable condition:** describes the required state, avoiding vague words like "stable" without specifying how to verify it.
- **Evidence source:** e.g., build version, smoke test results, service status, data report, or traceability matrix.
- **Decision maker:** the person responsible for confirming the condition or approving exceptions.
- **Impact scope:** whether the criterion applies to the entire cycle, an environment, a test group, or a test run.

Not all criteria carry the same level of enforcement. The team can classify them as:

- **Hard gate:** if unmet, execution cannot start, resume, or be declared complete. Examples: unidentifiable build, unsafe environment, severely corrupted test data.
- **Waivable condition:** can proceed if an authorized person accepts the risk, documenting reason, scope, and deadline. Example: a secondary integration is not ready yet, but an alternative testing approach is deemed sufficient.
- **Monitoring item:** does not directly block decisions but must be observed throughout the cycle, such as background load, latency, or error rates of a secondary service.

Classification must be based on impact on result validity, data safety, and release risk. Waivers must never be used to bypass legal, security, or mandatory safety controls.

## 3. Criteria for Starting a Test Cycle

The start decision is often called an **entry gate** or **go/no-go**. Its goal is to confirm the team can execute the right scope and interpret results with justification.

### 3.1. Scope and Test Basis Are Clear

- Objectives, features, business flows, platforms, and test types in scope are confirmed.
- Relevant requirements, acceptance criteria, or design documents have a clear version/baseline.
- Test cases, test charters, or exploratory scripts are reviewed enough to start; critical cases are linked to corresponding requirements or risks.
- Out-of-scope items, assumptions, dependencies, and limitations are documented to avoid misunderstandings during reporting.

If requirements keep changing continuously, the team must freeze a baseline for the current cycle or assess change impact before running. Results from different requirement versions should not be merged without distinguishing traces.

### 3.2. Build and Configuration Are Identifiable

- The build is deployed to the right environment and has an identifier such as version, commit, or build number.
- Required services and dependent components are operational.
- Feature flags, configuration variables, endpoints, access permissions, and integration settings match the cycle's objectives.
- It is possible to determine the exact running configuration when a bug is detected.

A "latest" build without an identifier is not an adequate baseline. When build or configuration changes mid-cycle, the team must record the change and re-evaluate the scope to execute.

### 3.3. Environment and Data Are Ready

- The test environment is provisioned, has appropriate access permissions, and meets capacity, connectivity, service, and tooling requirements.
- Smoke tests or health checks confirm foundational flows operate at a minimum level.
- Test data is created, loaded, or cleaned per scenarios; input data and initial state are identifiable.
- Sensitive data is handled per regulations; test data does not cause effects outside permitted boundaries.
- Reset, snapshot, or data restoration procedures exist when test cases mutate shared state.

For tests depending on time, queues, email, simulated payments, or external services, check both simulation mechanisms and dependency conditions. A homepage loading does not prove the entire environment is ready.

### 3.4. Resources, Tools, and Evidence Collection Are Ready

- Executors know the scope, schedule, bug reporting process, and escalation contacts for blockers.
- Accounts, roles, certificates, secrets, and required permissions are granted under least privilege.
- Test runners, test case management, defect tracking, logs, traces, metrics, and artifact storage are operational.
- Naming conventions, timestamps, timezones, and links across test runs, test cases, builds, environments, data, and defects are clear.
- The team knows how to distinguish product bugs, environment bugs, data issues, and bugs in the tests themselves.

### 3.5. Risk Assessment and Go/No-go Decision

Before starting, the coordinator consolidates the above conditions and records the decision. If a hard gate is unmet, the result is **No-go** for the affected scope. The team may continue preparation or execute a confirmed independent scope, but must explicitly state what is not yet permitted to run.

Example decision record:

| Item | Evidence | Result |
|---|---|---|
| Build | `build-2026.12.11.3`, commit `a1b2c3d` | Pass |
| Environment | API and database health checks | Pass |
| Data | Dataset `checkout-cycle-04`, reset | Pass |
| Scope | 42 test cases linked to requirements | Pass |
| Shipping integration | Sandbox is currently disrupted | Fail; blocks shipping integration test group |
| Decision | Run only mock payment and internal order groups | Conditional Go |

This is an illustrative example of constraining scope; actual thresholds and decisions must follow the product's plan and risk level.

## 4. Criteria for Pausing a Test Cycle

Pausing is a quality control decision when continuing execution could produce invalid data, waste resources, mask root causes, or cause unintended side effects. Pausing does not equate to product failure or cycle cancellation.

### 4.1. Situations Typically Requiring a Pause

| Situation | Why stop | Scope to consider |
|---|---|---|
| Wrong build, missing components, or unplanned change | Results no longer represent the agreed baseline | Tests depending on that build/component |
| Unstable environment or essential service down | Cannot distinguish product defects from environment failures | Test groups depending on the environment; possibly entire cycle |
| Incorrect, polluted, or unresettable data | Results may be non-reproducible and corrupt shared state | Tests sharing related data or resources |
| Critical bug detected risking data loss, data exposure, or cross-system impact | Continuing could escalate damage | Stop affected scope immediately and trigger appropriate incident process |
| External integration or service disrupted | Dependent results are no longer valid | Related integration tests |
| Test suite produces mass failures or abnormal flakiness | Test signal is insufficiently reliable to evaluate the product | Affected suite, test group, or pipeline |
| Requirement or acceptance criteria change invalidating scenarios | Test cases may be testing obsolete behavior | Tests affected by the change |
| Missing personnel with operational permissions or safety monitoring | Cannot handle emerging situations properly | Scope requiring that role |

Not every failed test case forces stopping the whole cycle. If an isolated test fails and the environment remains valid, the team can log the defect and continue the rest. The pause decision must be proportional to impact scope and risk.

### 4.2. Distinguishing Full Pause vs. Scoped Pause

- **Full pause:** applies when the baseline, shared environment, foundational data, or safety conditions of the entire cycle are no longer trustworthy.
- **Partial pause:** applies when an issue affects only a specific platform, integration, test group, dataset, or test run. Independent parts may continue if doing so does not skew results and is confirmed by the coordinator.
- **Single test case block:** applies when only one test case cannot execute due to a specific missing precondition. Record status as Blocked and the reason; do not count that test as Pass.

### 4.3. How to Execute a Pause

When deciding to pause, executors and coordinators should:

1. Stop launching new tests in the affected scope; safely handle tests currently in flight.
2. Record timestamp, decision maker, reason, scope, impact level, and criteria to consider resuming.
3. Save current state: build, commit, configuration, environment, data, test run, executed test cases, results, logs, traces, screenshots, and related artifacts.
4. Create or link a defect/incident if the issue belongs to product, environment, or data; specify severity, priority, and owner.
5. Protect data and resources: finish simulated transactions, stop potentially impactful jobs, lock shared data, or restore snapshots as needed.
6. Communicate status to stakeholders, clarifying which parts are paused, which may continue, and when re-evaluation will occur.

Do not delete logs, failed results, or intermediate data merely to tidy up reports. If the environment needs cleanup, save evidence first and log the reset operation.

## 5. Criteria for Resuming After a Pause

The resume decision confirms that the cause of the pause has been addressed sufficiently for new results to be meaningful. A ticket transitioning to Fixed or a service returning HTTP 200 does not automatically prove the test cycle can resume.

### 5.1. Verify the Cause Has Been Resolved

- The root cause of the pause is identified, or an evaluated and approved mitigation is in place.
- The fix is deployed to the right environment; new build, commit, and configuration are recorded.
- Environment, dependent services, access permissions, and evidence collection tools are operational again.
- Data is restored, recreated, or reset to the defined state; impacted data is isolated.
- Changes made during the pause are reviewed to determine impact on test cases and scope.

### 5.2. Run Verification Before Reopening Scope

Before resuming, the team should run a small targeted verification set:

- Health checks and smoke tests to confirm the environment operates.
- Check configuration, feature flags, endpoints, permissions, and service versions.
- Check input data and initial states of affected flows.
- Rerun failed or interrupted test cases to verify the fix; maintain links to the original defect.
- Run selective regression on flows at risk of being affected by the change.

Verification scope must be based on impact analysis. A fix in a shared component may require broader regression than a fix affecting only a UI label.

### 5.3. Restore Reproducibility

Before resuming, confirm the team can answer: which build tests are continuing on; which configurations changed; which data is used; which test cases ran before the pause; which tests need rerunning; and which old results remain valid. If before-and-after results cannot be distinguished, create a new test run or a new baseline to avoid mixing non-equivalent outcomes.

The coordinator records the resume decision, reopened scope, verification evidence, remaining risks, and approver. If a hard gate remains unmet, the corresponding scope remains paused.

## 6. Criteria for Ending a Test Cycle

Exit criteria determine when the team has enough evidence to draw a conclusion on quality within the committed scope. A cycle may end in two distinct states:

- **Completed per criteria:** mandatory objectives and thresholds are met.
- **Closed with exception:** the cycle is closed by governance decision despite unmet criteria; exceptions, residual risks, approver, and follow-up actions must be explicitly documented. This status must not be reported as if all criteria were met.

### 6.1. Scope and Coverage

- In-scope test groups are executed, or have approved reasons for non-execution.
- Requirement, risk, platform, browser, configuration, or business flow coverage meets the agreed threshold.
- Every test case has a clear final status: Pass, Fail, Blocked, Not Run, or tool equivalent.
- Skipped, blocked, or out-of-scoped test cases have reasons and approvers.

Do not use the number of executed test cases as the sole proxy for coverage. One hundred low-risk test cases cannot compensate for one critical untested payment flow.

### 6.2. Results and Defects

- Critical test cases have corresponding results and evidence.
- Defects are triaged, linked to test run/build/environment, with severity, priority, owner, and current status.
- Blocking or critical bugs meet agreed resolution thresholds; open bugs have impact assessments and risk acceptance decisions.
- Fixes are retested; necessary regression has executed and yielded results.
- Flaky failures are analyzed, documented, and handled per policy; a single successful retry must not be treated as sufficient evidence to ignore the initial failure.

**Severity** describes the impact level of a bug; **priority** describes the order of handling. A high-severity bug usually warrants high priority, but the two concepts do not replace each other. Closing a cycle requires examining both impact level and approved business/risk decisions.

### 6.3. Evidence and Traceability

The final report must allow others to trace the path from requirements to results:

`Requirement/risk → test case → test run → build/config/environment/data → result and artifact → defect (if any) → retest/regression → conclusion`

Evidence should include, where appropriate:

- Requirement version and tested scope.
- Build, commit, configuration, feature flags, and environment information.
- Test suite version, data, or seed used for execution.
- Per-test-case results, logs, traces, screenshots, automated reports, and CI artifacts.
- Defect list, fix links, retest and regression results.
- Pause/resume events, scope changes, exceptions, and approval decisions.

Artifacts must be stored in an appropriately permissioned location with naming conventions and retention periods following team policy. Do not place secrets, tokens, or unnecessary personal data in logs or reports.

### 6.4. Conclusion and Handover

The closing report should clearly state:

1. Objectives, scope, timeframe, and cycle baseline.
2. Total tests by status and coverage by requirement/risk.
3. Results by functional group or platform; notable defect trends.
4. Open defects, impact, risk level, and handling decisions.
5. Blocked, unexecuted, flaky tests, or environment/data limitations.
6. Build/configuration changes and rerun portions.
7. Conclusion strictly within tested scope, recommendations, and approver.

After closing, the team archives artifacts, updates test cycle status, hands over open defects, and logs operational lessons. If additional testing is needed after a new change, open a new test cycle or test run linked to the previous cycle rather than retroactively altering result history.

## 7. Interpreting Metrics Properly for End Decisions

Metrics help the team spot trends and gaps, but must be interpreted alongside scope and risk.

| Metric | Interpretation | Caveats to note |
|---|---|---|
| Execution coverage | Ratio of test cases with results to total planned test cases | Does not reflect the importance of individual test cases |
| Requirement/risk coverage | Ratio of requirements or risks with linked tests and execution evidence | Existence of a link does not prove test quality |
| Pass rate | Ratio of Pass over the test set calculated per published convention | Must disclose how Blocked, Not Run, and retries are treated; should not hide initial Fails |
| Defect distribution | Defect counts by severity, priority, status, and area | Low numbers may result from insufficient testing or poor detection capability |
| Blocked rate | Ratio of tests unable to execute due to unready dependencies or conditions | High rate often indicates environment, data, or coordination issues |
| Flaky rate | Ratio of tests with unstable results under equivalent conditions | Must define measurement window and separate environment causes from test/product bugs |

For example, a high pass rate where all high-risk tests are Blocked is not sufficient basis to conclude good quality. Conversely, a few minor low-importance failures with identified root causes and acceptance may not block closing the cycle, if criteria allow and risks are clearly documented.

## 8. Handling Flaky Tests in Lifecycle Decisions

A flaky test is a test whose results change across runs under supposedly equivalent conditions without an explanatory product change. Causes may lie in unstable synchronization, shared data, time dependencies, execution order, environment resources, or intermittent product bugs themselves.

When detecting a flaky test:

1. Preserve the initial failure result along with logs, traces, timestamp, build, and related data.
2. Rerun according to defined policy to gather more evidence; log each attempt and do not overwrite old results.
3. Analyze root cause by category: product, test code, data, environment, or external dependency.
4. If quarantining the test is necessary, record reason, owner, impact scope, fix ticket, and review deadline.
5. Return the test to the main suite only after evidence of stability and appropriate verification results.

Retries help distinguish transient failures, but do not make a test reliable. A pipeline should not turn green solely because a rerun succeeded if the initial failure is stripped from reports. If flaky tests affect critical flows or undermine quality assessment, the team needs to pause the affected scope or close the cycle with explicitly disclosed limitations.

## 9. End-to-End Example: Testing an Order Placement Flow

A team prepares to test an order placement flow comprising cart creation, discount code application, mock payment, and order confirmation. The team agreed on 30 test cases, including 8 high-risk test cases concerning pricing accuracy and order state.

**Before starting:** the build is identified, API and database pass health checks, the dataset can be reset, buyer and operator accounts work, and test cases are linked to requirements. The shipping sandbox is disrupted, so the team does not run the shipping integration group; the coordinator records a Conditional Go scope and its reason.

**During execution:** a test detects duplicate orders created when the payment callback is sent repeatedly. Because this is a serious data and business risk, the team pauses tests that could create similar transactions, saves requests/responses, logs, traces, order data, and build info, and logs a defect linked to the test run. Independent product catalog read tests can still continue if the coordinator confirms they do not share affected data.

**Before resuming:** the team verifies the fix is deployed, checks the idempotency mechanism, resets data, runs smoke tests, and retests the duplicate callback scenario. Then the team runs regression for order creation, payment status updates, and order queries. A new test run is created to distinguish results before and after the fix.

**At closure:** the team reconciles all 30 test cases with final statuses, confirms sufficient evidence for the 8 high-risk tests, explicitly notes that the shipping group was untested due to sandbox disruption, summarizes open defects, and seeks risk acceptance decisions if needed. The report concludes whether the order placement flow within the executed scope met criteria; the report does not extrapolate conclusions to the untested shipping integration.

This example shows how scope, build, data, results, and decisions must connect. When a condition changes, the team must determine which existing results remain valid and which must be rerun.

## 10. Decision Record Template

The following short template can be used for each start, pause, resume, or end event. Teams should adapt fields to existing management tools while preserving decision history and evidence.

```yaml
test_cycle: "checkout-regression-2026-12"
decision: "START | PAUSE | RESUME | END"
timestamp: "2026-12-11T09:00:00+07:00"
owner: "test-lead"
scope: "checkout-api, order-state"
baseline:
  build: "build-2026.12.11.3"
  commit: "a1b2c3d"
  environment: "staging-02"
  configuration: "checkout-staging-v4"
  test_suite: "checkout-suite-12"
  test_data: "checkout-cycle-04"
criteria:
  - name: "API health check"
    result: "PASS"
    evidence: "artifact://health-check-001"
  - name: "Critical defect gate"
    result: "PASS"
    evidence: "defect-query://cycle-2026-12"
decision_result: "GO | NO_GO | PAUSED | RESUMED | COMPLETED | CLOSED_WITH_EXCEPTION"
affected_scope: []
reason: ""
risks_and_exceptions: []
required_actions: []
approver: ""
related_test_runs: []
related_defects: []
evidence_index: ""
```

Values in the template only illustrate structure. Timestamps, build IDs, owners, thresholds, and evidence links must come from the actual test cycle's systems.

## 11. Quick Checklist

**Before Starting**

- [ ] Scope, requirement baseline, and acceptance criteria are clear.
- [ ] Build, commit, and configuration are identifiable.
- [ ] Environment, dependent services, and tools have passed necessary checks.
- [ ] Data is reproducible/resettable and compliant with regulations.
- [ ] Test cases, executors, access permissions, and evidence storage are ready.
- [ ] Risks, hard gates, exceptions, and approvers are documented.

**When Pausing**

- [ ] Paused scope and reason are clearly described.
- [ ] Build, configuration, environment, data, and test run state are saved.
- [ ] Logs, traces, artifacts, and failed results are preserved.
- [ ] Defect/incident and owner are linked.
- [ ] Resume conditions and decision authority are clear.

**Before Resuming**

- [ ] Pause cause is resolved or an approved mitigation is in place.
- [ ] Build, configuration, environment, data, and access permissions are re-verified.
- [ ] Smoke tests, retests, and impact-based regression have results.
- [ ] New test run and baseline are recorded when needed to preserve traceability.

**Before Ending**

- [ ] Scope and coverage are reconciled with the plan.
- [ ] All tests have final statuses; blocked/unrun tests have reasons.
- [ ] Defects, retests, regression, and flaky tests are summarized honestly.
- [ ] Evidence is sufficient to trace from requirements to results.
- [ ] Residual risks, exceptions, conclusion, and approver are recorded.
- [ ] Artifacts are archived and open work is handed over.

## 12. Operational Principles to Maintain

- **Evidence-based decisions:** every state transition must have a reason, an accountable person, and supporting data.
- **Preserve history:** never overwrite old results when rerunning, changing builds, or fixing data; create links to the new run.
- **Reasonable scope isolation:** pause only the affected part when remaining parts can be proven independent and safe.
- **Disclose limitations:** reports conclude strictly within the actually tested scope; exceptions and unexecuted tests must remain visible.
- **Reproducibility:** others can identify the build, configuration, environment, data, and suite version that produced the result.
- **Do not hide flaky tests:** retries, quarantine, and returning tests to the suite must have policies, owners, and evidence.

By maintaining these principles, the team can coordinate test cycles consistently across multiple people, environments, and runs, while preserving a reliable basis for failure analysis, defect management, and pre-release quality decisions.
