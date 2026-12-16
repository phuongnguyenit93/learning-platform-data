# Monitoring, Assessing Progress, and Controlling Testing Activities

> **Chapter:** Testing Process  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — software testing fundamentals from distinguishing error, defect, and failure to verification, validation, test levels and types; test case design, data and environment preparation, choosing manual or automated testing, defect logging, and risk-based coverage evaluation.

## 1. Why Monitor and Control Testing Activities?

A team is preparing to release a movie ticket booking feature. The plan has 120 test cases. After two days, the dashboard shows 76 tests entered execution: 60 pass, 12 fail, and 4 blocked; 44 tests remain not run. Among the not-run tests are duplicate payment scenarios and concurrent seat reservations. One severe defect related to seat holding remains open, while the payment sandbox environment frequently disconnects.

Looking only at the pass rate of completed tests might make the team think work is nearly done. Yet that percentage does not reveal whether critical scenarios were tested, when blocked tests can be re-run, or whether severe defects have been resolved.

Test monitoring shows where actual work stands relative to the plan, surfaces blockers, and evaluates evidence quality. Assessment identifies deviations and root causes. Control adjusts order, scope, resources, or methods to focus on the most critical risks.

All three activities must work together:

1. **Monitoring:** collecting execution status, coverage, defects, environments, data, and resource availability.
2. **Assessment:** comparing results against the baseline, objectives, exit criteria, and risks.
3. **Control:** deciding next actions, assigning owners, and tracking effectiveness.

### Learning Objectives

After this lesson, learners can:

- Establish a baseline and track test progress across scope, time, status, and risk level.
- Distinguish counts of designed, executed, pass, fail, blocked, and not-run tests.
- Properly interpret execution progress, pass rate, requirement/risk coverage, and defect trends.
- Identify schedule slippage, missing evidence, unstable environments, unsuitable data, and flaky tests.
- Adjust priority order, scope, methods, environments, and resources based on risk.
- Write test reports clearly stating deviations, causes, limitations, and needed decisions.

## 2. How Do Monitoring, Assessment, and Control Differ?

| Activity | Question | Example |
|---|---|---|
| **Monitoring** | What is happening right now? | Today 18 tests ran: 14 pass, 2 fail, 2 blocked. |
| **Assessment** | Do results align with the plan and risks? | Two failing tests belong to payment flow; six high-risk tests remain unrun. |
| **Control** | What needs to happen next, and who does it? | Prioritize fixing payment defects, restore sandbox, and shift resources to retry testing. |

Monitoring is more than updating a dashboard. A drop in daily test runs could stem from broken environments, longer tests, unready data, or the team investigating a major defect. Never conclude low productivity from a single number.

~~~mermaid
flowchart TD
    A["Plan, baseline, and exit criteria"] --> B["Collect status, results, and evidence"]
    B --> C["Compare progress, coverage, defects, and risks"]
    C --> D{"Deviations or new risks?"}
    D -->|No| E["Continue monitoring"]
    E --> B
    D -->|Yes| F["Analyze root cause and impact"]
    F --> G["Select action, owner, and deadline"]
    G --> H["Execute adjustment"]
    H --> I["Re-measure and verify effectiveness"]
    I --> B
~~~

If control adjustments change scope or deadlines, update the baseline and notify stakeholders. Never quietly change targets just to turn a dashboard green.

## 3. Start from a Measurable Plan and Baseline

A **test baseline** is an agreed reference point for comparing progress and results. A baseline is not just start and end dates; it must specify scope, criteria, assumptions, and execution conditions.

### 3.1. What a Plan Needs

| Component | Content to Specify |
|---|---|
| Scope | Features, requirements, objects, systems, versions, and out-of-scope items. |
| Risks | Potential failures, impact, exposure, and test priorities. |
| Basis | Requirements, acceptance criteria, API contracts, state models, and quality standards. |
| Activities | Reviews, test design, data setup, environments, execution, retesting, regression, and UAT. |
| Estimates | Effort, duration, assignees, dependencies, and buffers. |
| Milestones | Build ready, test cycles, triage, regression, and release decision. |
| Entry/exit criteria | Starting conditions, completion conditions, and escalation thresholds. |
| Reporting | Metrics, data sources, update cadence, recipients, and decision-makers. |

The plan should be detailed enough to manage without creating false precision. Initial estimates are assumptions that may change when the team finds hard-to-reproduce tests, unstable environments, or growing requirement scope.

### 3.2. Illustrative Baseline for Ticket Booking

| Work Group | Initial Plan | Completion Condition |
|---|---|---|
| Requirement review | 15 requirements and criteria | Seat holding, payment, and expiration rules clarified. |
| Test design | 120 test cases | Tests linked to requirements/risks; expected results have oracles. |
| Environment prep | Staging, database, payment sandbox | Environment smoke test passes; test data reproducible. |
| Execution | Unit, integration, system, security, performance, and UAT in scope | Results and limits recorded; key release criteria reviewed. |
| Bug fixes and verification | Retest, regression | High-priority defects resolved or have approved risk decisions. |

Baselines can be broken down by sprint, build, or test cycle. When changes occur, keep the **original baseline**, the **newly approved baseline**, and the rationale so readers understand the change.

### 3.3. Entry and Exit Criteria

**Entry criteria** describe conditions to begin an activity: build ready, environment accessible, test basis clear enough, data creatable, and dependencies met.

**Exit criteria** describe conditions to conclude an activity or phase: critical tests run, results logged, defects triaged, residual risks evaluated, and report approved.

Example entry criteria for system testing:

- Build has clear version/commit identifier.
- Dependent services and test database are operational.
- Role-based data and accounts are prepared.
- Smoke test passes.
- Booking flow requirements and acceptance criteria are agreed.

Example exit criteria:

- In-scope high-risk scenarios executed or documented with approved exceptions.
- No unresolved blocker defects lack a handling decision.
- Required retesting and regression completed.
- Blocked/not-run tests and environment differences reported.
- Risk owner reviews evidence before the release decision.

Exit criteria do not necessarily require every test in every project to pass. If exceptions exist, document **who accepted them, on what basis, and under what conditions**.

## 4. Tracking Test Execution Status

Every test case or test run needs consistent statuses. Exact labels depend on the tool, but distinguish:

| Status | Meaning | How to Handle |
|---|---|---|
| **Not run** | Not yet executed. | Identify reason, priority, and planned execution time. |
| **In progress** | Currently executing, no conclusion yet. | Track owner and blockers. |
| **Pass** | Executed; actual meets expected under recorded conditions. | Save evidence, build, and environment. |
| **Fail** | Executed; actual does not meet expected. | Log failure, analyze, and link defect. |
| **Blocked** | Cannot conclude due to obstructing conditions. | Record cause, impact, and unblocking conditions. |
| **Skipped / Deferred** | Intentionally not run or postponed to another phase. | Record reason and approver; do not count as pass. |

Do not lump blocked, skipped, and not run into an unexplained bucket. Blocked usually reflects an external impediment; skipped/deferred is a scope or priority decision; not run merely describes unexecuted work.

### 4.1. What a Test Run Must Record

- Test ID, requirement/risk ID, and test suite.
- Build/commit, configuration, and execution timestamp.
- Environment, real/mock/sandbox dependencies, and data.
- Executing person or tool.
- Expected result, actual result, and status.
- Logs, traces, screenshots, or reconciliation results as appropriate.
- Defect ID if failed; blocker/owner if unable to run.

A test passing on an old build is not automatic evidence for a new build. When the build changes, determine which tests must re-run based on impact and risk.

### 4.2. Avoid Double Counting

A test case may run multiple times across builds. Reports must distinguish:

- **Designed test cases:** unique test identifiers in scope.
- **Test cases executed at least once:** tests with a run in the cycle.
- **Test runs:** total execution attempts, which may exceed test case counts.
- **Current build/cycle result:** status of the selected run used as reporting basis.

If a test fails on an earlier build and passes on a new build, do not add both as two separate test cases. Report run history and current status separately.

## 5. Properly Interpreting Progress Metrics

Metrics are only useful with a stated **definition, denominator, time period, and scope**. Publish the formula rather than displaying bare percentages.

### 5.1. Execution Progress

A simple calculation:

$$
\text{Execution progress} =
\frac{\text{Test cases with execution outcome}}{\text{Total test cases in scope}} \times 100\%
$$

In this formula, "with execution outcome" may count pass + fail; organizations can report blocked separately to track started but inconclusive tests. State the convention clearly.

Example: 120 tests planned, 72 completed with outcomes (60 pass + 12 fail), 4 blocked, and 44 not run. Counting only pass + fail, execution progress is **72/120 = 60%**. Four blocked tests represent 3.3% of total scope and must be reported separately—not added to completed tests.

### 5.2. Pass Rate

A common calculation:

$$
\text{Pass rate} =
\frac{\text{Pass}}{\text{Pass} + \text{Fail}} \times 100\%
$$

With 60 pass and 12 fail: **60/72 = 83.3%** among tests with pass/fail outcomes. The formula excludes blocked, not run, and skipped tests. Therefore, report those counts alongside it; never call 83.3% "83.3% product quality."

With flaky tests or multiple retries, specify whether pass rate is computed per **current test case status**, **test run**, or latest run; the three methods can yield different results.

### 5.3. Requirement and Risk Coverage

**Requirement coverage** may be defined as the ratio of in-scope requirements linked to at least one suitable test; however, "has designed tests," "executed," and "passed" are three distinct states.

Example:

- 15 requirements in scope.
- 13 requirements have linked tests.
- 10 requirements have at least one executed test.
- 8 requirements have passing evidence for mandatory criteria.

You cannot collapse all of this into "87% requirement coverage" without specifying what is being counted.

**Risk coverage** examines identified risk scenarios:

- Which high risks have tests?
- In which environments were tests run?
- Is the evidence reliable and representative enough?
- Which risks lack verification methods or remain uncontrolled?

A test suite with 100% test cases run but missing duplicate payment callback scenarios still has poor risk coverage.

### 5.4. Defect Trends

Track across dimensions:

- New, open, fixed, verified, and closed defects.
- Severity/priority and defect age.
- Reopened defects after verification.
- Defects escaping to post-test environments if data exists.
- Time from discovery to triage, fix, and verification.

Rising defects can indicate better testing, broader scope, or declining quality. Falling defects can mean many fixes landed, or that the team hasn't run tests likely to uncover bugs. Always interpret trends alongside **test execution, scope, build changes, and exposure**.

### 5.5. Additional Signals

| Signal | Question to Answer |
|---|---|
| Environment availability | How much test time was lost due to environments or dependencies? |
| Data readiness | Does data have correct states, permissions, and reproducibility? |
| Flaky tests | Which tests yield inconsistent results without product changes? |
| Execution throughput | Which tests take too long, require manual steps, or external waits? |
| Retest / regression | After fixes, have confirmation and related tests been re-run? |
| Platform coverage | Which browsers, devices, configs, or versions were verified? |

## 6. Comparing Plan Against Reality

A progress report must answer three questions:

1. **Where are we compared to the baseline?**
2. **What caused the deviation?**
3. **How does it impact quality objectives and decision timing?**

### 6.1. Comparing by Scope and Time

| Item | Baseline | Actual on Report Date | Variance / Comment |
|---|---|---|---|
| Designed test cases | 120 | 120 | Design target met. |
| Completed pass/fail tests | 80 expected | 72 | 8 behind baseline. |
| Blocked tests | 0 expected | 4 | Sandbox environment causing delays. |
| Open high-severity defects | 0 at release gate | 1 | Risks impacting release decision. |
| High-risk scenarios run | 100% in scope | 7/10 | Three scenarios lack execution evidence. |

Table figures are examples. Never use one overall percentage chart to mask unequal importance across items.

### 6.2. Comparing by Risk

| Scenario | Priority | Status | Missing Evidence / Next Work |
|---|---|---|---|
| Two users hold the same last seat | Very high | Fail | Both holds succeeded; needs fix and concurrency retest. |
| Duplicate payment callback | Very high | Not run | Sandbox lacks duplicate callback test data. |
| Status message on small screen | Medium | Pass | Checked on devices in current matrix. |

If only one day remains, do not pick tests by ease of execution. Prioritize double-seat-booking and duplicate callback defects over low-impact color or layout checks.

### 6.3. Analyzing Variance Causes

Categorizing root causes helps select the right remedy:

- **Scope growth:** new requirements, changed acceptance criteria, added browsers/devices.
- **Unready builds:** integration errors, unstable migrations, or misconfigurations.
- **Environment / dependencies:** broken sandbox, slow queues, missing permissions, or lack of resources.
- **Data:** wrong fixtures, leftover stale state, restricted sensitive data.
- **Test design:** unclear expected results, missing oracles, or tests needing rewrites.
- **Defects:** failures requiring investigation, fixes, and regression.
- **Resources / dependencies:** specialized staff unavailable, waiting on business/partners.
- **Inaccurate estimates:** tests harder than expected; investigation and retest time omitted.

Never conclude "QA is slow" before knowing where most of the time is actually going.

## 7. Forecasting Progress and Completion

Forecasting helps teams spot milestone slippage early, but must state **assumptions and uncertainty**.

### 7.1. Simple Execution-Rate Forecasting

Suppose 48 tests remain without outcomes and the team averaged 12 tests/day over the past three days. Simple division yields 4 working days.

This is only a rough estimate. It assumes:

- Remaining tests have similar complexity to completed ones.
- Builds, environments, and data remain available.
- No wave of defects triggers heavy investigation, retesting, or regression.
- Staffing and dependencies stay unchanged.

If the remaining 12 tests involve tricky security/performance or concurrency checks, a 4-day forecast may be overly optimistic. Forecast by **work group and complexity**, not count alone.

### 7.2. Separating Time by Work Type

| Remaining Work Group | Illustrative Estimate | Dependencies / Risks |
|---|---:|---|
| Run remaining functional tests | 1 day | Build and data ready. |
| Fix concurrent seat-hold bug | 1–2 days | Investigation, code review, and new build. |
| Retest and regression | 1 day | Depends on fix. |
| Restore sandbox, run duplicate callbacks | 0.5–1 day | Depends on partner environment. |
| Consolidate evidence and release review | 0.5 day | Needs results and decision-makers available. |

Do not mechanically add durations if work can run in parallel; equally, do not ignore dependencies. State the earliest milestone and factors that could shift the forecast.

### 7.3. Burndown and Burnup

- **Burndown:** remaining work over time.
- **Burnup:** completed work relative to total scope; useful when scope can grow.

If remaining tests drop because total tests were cut, burndown looks healthier even though risks remain unaddressed. Burnup reveals scope changes, yet still requires breaking tests down by risk and evidence status.

## 8. Adjusting Testing Activities Based on Risk

When deviations appear, the team must choose **concrete adjustments**, not just update dashboard colors.

### 8.1. Adjustment Levers

| Lever | When to Consider | Example |
|---|---|---|
| **Priority order** | High risks untested; severe failures present. | Move concurrency and payment retries ahead of low-risk UI tests. |
| **Scope** | Insufficient time to verify every configuration. | Narrow rollout or drop one platform from release with proper approval. |
| **Approach** | Repetitive manual tests need faster feedback, or automation fails to fit. | Automate stable regression; keep exploratory testing for new behavior. |
| **Environment** | Sandbox or staging fails to mirror needed conditions. | Restore sandbox, set up fault injection or a representative environment. |
| **Data** | Rare states, boundary data, or isolated data missing. | Create fixtures for duplicate callbacks, expired seats, and concurrent users. |
| **Resources** | Specialist bottleneck or dependency exists. | Engage database engineer for transaction testing; ask business to clarify oracle. |
| **Release criteria** | New risk emerges or scope changes. | Update exit criteria, require extra evidence, and approve exceptions. |
| **Timeline** | Original estimate is no longer realistic. | Adjust release milestone and communicate data-backed impact. |

### 8.2. Do Not Cut Corners Arbitrarily

When short on time, you can:

- Reduce redundant low-information tests.
- Use risk-based testing to focus on high-impact scenarios.
- Run independent tests in parallel if environments and data permit.
- Automate repetitive, stable tests with clear oracles.
- Narrow release scope where risks can be isolated and authorized stakeholders approve.

Do not:

- Skip critical security or data-integrity tests just to hit a release date.
- Mark blocked/not-run tests as pass.
- Delete failing tests or alter expected results without basis.
- Treat shrinking the denominator as real progress when risks aren't reviewed.
- Accept severe defects without recording the authorized acceptor and remediation terms.

### 8.3. Action Selection Workflow

1. Describe the deviation against the baseline.
2. Identify root cause or evidence-backed hypothesis.
3. Estimate impact on risk, timeline, and scope.
4. Present viable options, including benefits and trade-offs.
5. Assign owner, deadline, and completion criteria.
6. Re-measure after action; update plan and communicate.

## 9. Managing Defects as Part of Progress Tracking

Defects are more than ticket counts. Examine severity, priority, defect age, status, affected areas, and impact on remaining tests.

### 9.1. Triage and Categorization

| Attribute | Question |
|---|---|
| **Severity** | If the failure happens, how severe is the consequence? |
| **Priority** | How soon must it be fixed compared to other work? |
| **Status** | New, triaged, in progress, fixed, ready for retest, verified, closed, reopened? |
| **Age** | How long has the defect been open? |
| **Reproducibility** | Is it consistently reproducible, and on which build/environment? |
| **Risk / requirement link** | Which requirements and risk scenarios are affected? |
| **Owner / next action** | Who is responsible and what is the next step? |

Severity and priority are distinct. A minor display bug may carry high priority before a major event; a severe bug in an unreleased component still requires impact and scope assessment rather than being ignored.

### 9.2. Reading Defect Trends

Example:

| Period | New Defects | Closed After Verification | Open at Period End | Open High-Severity Defects |
|---|---:|---:|---:|---:|
| Day 1 | 10 | 3 | 7 | 1 |
| Day 2 | 8 | 4 | 11 | 2 |
| Day 3 | 4 | 7 | 8 | 1 |

Illustrative numbers. Open defects at period end equal opening backlog + new − closed in the period (ignoring other adjustments in this example). On Day 2, fewer new defects arrived than Day 1, yet open backlog rose due to low closures; on Day 3, backlog dropped. Even so, one severe defect remains open, so risks cannot yet be declared controlled.

### 9.3. Linking Defects to Retest and Regression

When a defect is marked fixed:

- Run **confirmation testing / retest** to verify the specific failure is gone.
- Run **regression testing** in impacted areas.
- If retest fails, reopen the defect or link a new one per workflow.
- Record build, test ID, expected/actual results, and evidence.

Closing a defect in a tracker does not automatically mean the test was verified. Reports must distinguish "developer fixed" from "QA verified."

## 10. Monitoring Environments, Data, and Test Stability

Many projects slip not from lack of testers, but from **inability to establish reliable test conditions**.

### 10.1. Environments

Monitor:

- Availability of staging, databases, queues, sandboxes, and dependent services.
- Configuration drift between test and production.
- Deployed build/version in each environment.
- Network errors, timeouts, resources, certificates, and access permissions.
- Downtime duration and impacted test work.

If an environment is unstable, separate **environment failures** from **product failures** when evidence supports it. Never blame every failure on the environment simply because it ran on staging.

### 10.2. Data

Monitor:

- Can fixtures be recreated, reset, and isolated?
- Is there enough valid, boundary, negative, historical, and rare-state data?
- Do tests depend on run order or another test's data?
- Does data comply with data protection policies?
- Can results be reconciled via transaction ID or correlation ID?

Data must be managed for reproducibility and cleanup. For concurrent or asynchronous cases, record correlation IDs, timestamps, and retry counts. For payment checks, prefer authorized synthetic accounts and data; never expose card details, tokens, or personal data in shared logs.

### 10.3. Flaky Tests

A **flaky test** yields different outcomes even when the product and relevant conditions have not materially changed. Causes include race conditions, fixed sleeps, external dependencies, shared data, or unstable environments.

Track flaky tests separately:

1. Record run history and environment.
2. Identify which tests flake and their pipeline impact.
3. Investigate root causes instead of rerunning until green.
4. Fix synchronization, data, dependencies, or wait logic.
5. If quarantined, document the reason, owner, and resolution deadline; quarantined tests do not count as passing evidence.

## 11. Organizing Reporting Cadence and Communication

Reporting cadence depends on project duration and risk. What matters is that recipients get information early enough to act.

| Cadence | Content | Audience |
|---|---|---|
| **Intraday** | Newly run tests, fails/blockers, build/environment status, help needed. | Testers, developers, test lead. |
| **Daily sync** | Yesterday's variance, today's priorities, active blockers. | Delivery team. |
| **Scheduled triage** | Defects by severity/priority, reopen/close decisions, owners. | QA, developers, product/engineering. |
| **Test cycle report** | Execution, pass/fail/blocked/not run, coverage, defect trends, risks. | Test lead, product owner, project manager. |
| **Release readiness** | Exit criteria, key evidence, exceptions, residual risks, recommendation. | Authorized release authority. |

Not everyone needs raw logs. Management reports need **impact, trends, and required decisions**; technical reports need **test IDs, builds, logs, reproduction steps, and data**.

### 11.1. Short Status Report Template

~~~text
TEST STATUS — [Feature / Build / Timestamp]

SCOPE AND BASELINE
- Scope: [...]
- Total test cases in scope: [...]
- Planned baseline / milestone: [...]

EXECUTION PROGRESS
- Pass: [...]
- Fail: [...]
- Blocked: [...]
- Not run / deferred: [...]
- Execution progress (definition / denominator): [...]
- Pass rate (definition / denominator): [...]

COVERAGE AND EVIDENCE QUALITY
- High-priority requirements / risks with results: [...]
- Unrun scenarios or environment differences: [...]
- Remaining retests / regression: [...]

DEFECTS AND BLOCKERS
- Open severe defects: [...]
- Blockers / environment / data issues: [...]
- Cause and impact: [...]

FORECAST AND ADJUSTMENTS
- Projected completion milestone + assumptions: [...]
- Next priority tasks: [...]
- Owner / deadline / needed support: [...]

RECOMMENDATION / DECISIONS NEEDED
- Release / delay / limited rollout / additional evidence: [...]
- Residual risks and acceptor: [...]
~~~

Adapt this template to your team's workflow. Pull numbers from a single source of truth; never guess pass or coverage counts without data.

## 12. Comprehensive Example: Adjusting a Ticket Booking Test Plan

Suppose at the end of Day 2, the team has this report. **All numbers in this example are hypothetical to illustrate analysis.**

### 12.1. Progress Snapshot

| Status | Test Count | Interpretation |
|---|---:|---|
| Total in scope | 120 | Current baseline. |
| Pass | 60 | Passing outcomes. |
| Fail | 12 | Failing outcomes. |
| Blocked | 4 | Inconclusive due to impediments. |
| Not run | 44 | Not yet executed. |
| With pass/fail outcome | 72 | 60 + 12. |
| Execution progress (pass + fail definition) | 72/120 = **60%** | Excludes blocked/not run. |
| Pass rate on pass/fail outcomes | 60/72 = **83.3%** | Not a percentage of product quality. |

The team also knows 10 high-risk scenarios exist: 7 executed with outcomes (5 pass, 2 fail), 1 blocked, and 2 not run. Thus, despite an 83.3% pass rate, **evidence is insufficient** for critical risks.

### 12.2. Root Cause Analysis

- Two failing tests belong to concurrent seat holds and duplicate payment callbacks.
- All four blocked tests require the payment sandbox; the environment dropped connections.
- The 44 not-run tests include notification regression, browser compatibility, and three high-risk scenarios.
- One high-severity defect remains open; a fix requires a new build and retest.

### 12.3. Adjustment Plan

| Action | Rationale | Assumed Owner | Completion Criteria |
|---|---|---|---|
| Prioritize investigating two failures | Risk of double-selling and duplicate transaction processing. | Developer + QA | Root cause/solution, new build, and confirmation tests. |
| Restore sandbox or build representative fault injection | Four tests blocked and callback lacks evidence. | DevOps / integration owner | Environment operational; tests runnable and reconcilable. |
| Run the three unexecuted high-risk scenarios | High-impact coverage gaps. | QA | Results recorded or approved exception. |
| Defer low-risk UI tests | Focus resources on critical risks. | Test lead | Document deferred scope and release impact. |
| Re-baseline forecast after new build | Retest/regression depend on fixes. | Test lead + PM | Updated estimate with clear dependencies. |

### 12.4. Appropriate Conclusion

> "The test cycle has 72/120 tests with pass/fail outcomes; pass rate on this group is 83.3%. However, 4 tests are blocked, 44 are not run, and two failures directly affect seat-hold uniqueness and callback handling. Out of 10 high-risk scenarios, one is blocked and two are not run. Recommend holding wide release; prioritize fixing the two failures, restoring the payment environment, and running remaining high-risk scenarios before re-evaluation."

This conclusion clearly states **the denominator, gaps, failures, and actions**. It does not turn a pass percentage into a release-ready claim.

## 13. Conditions to Continue, Expand, or Narrow Testing

### 13.1. Continue as Planned

Appropriate when:

- Variances are small and explained.
- Builds, environments, and data are ready.
- High-priority risks are progressing on schedule.
- No new defects alter the decision.

### 13.2. Expand Testing

Consider when:

- Code/config changes affect a wider area than anticipated.
- New failures reveal a risk class missing from the test basis.
- Production dependencies or environments differ significantly from staging.
- User/UAT feedback uncovers new requirements or scenarios.
- Current tests have weak oracles or cannot support conclusions.

### 13.3. Narrow Scope or Defer

Can be considered when:

- Time or environments cannot cover the full scope.
- Part of a feature/user segment can be isolated without creating uncontrolled risk.
- Authorized stakeholders approve the scope, conditions, risks, and monitoring plan.

Narrowing scope does not mean erasing unrun tests from history. Record deferred tests, reasons, and resumption conditions.

### 13.4. Suspend a Testing Activity

A test cycle can be temporarily suspended if builds are unstable, environments unusable, data invalid, or a higher-priority incident occurs. Document the reason, impacted scope, and resumption conditions. Never use "suspending tests" to hide failures.

## 14. Roles and Responsibilities

| Role | Typical Responsibility in Monitoring / Control |
|---|---|
| **Tester / QA engineer** | Update test runs, save evidence, report blockers/failures, and propose next checks. |
| **Test lead / QA lead** | Consolidate progress, coverage, risks, forecasts, priorities, and reports. |
| **Developer** | Investigate/fix defects, provide builds and logs, support impact analysis, retests. |
| **DevOps / platform owner** | Maintain environments, pipelines, permissions, data, and operational observability. |
| **Product owner / business** | Clarify requirements, acceptance criteria, and decide business priorities. |
| **Project / release manager** | Coordinate dependencies, milestones, resources, and communicate variances. |
| **Release authority** | Review evidence, exceptions, and accept residual risks. |

One person may cover multiple roles in small teams. Regardless of assignment, **the person recording results is not automatically authorized to accept release risks**.

## 15. Common Pitfalls

| Pitfall | Consequence | Better Practice |
|---|---|---|
| Reporting only pass percentage | Hides unrun tests, blocked tests, and severe bugs. | Report pass/fail/blocked/not run, denominator, and risk coverage. |
| Counting test runs instead of test cases | Rerunning one test inflates progress. | Separate test cases, test runs, and current status by build. |
| Treating blocked as pass or omitting it | Creates an illusion of evidence. | Report blockers and impacts separately. |
| Tracking only defect counts | Misses severity, age, reopens, and escapes. | Pair trends with impact and scope. |
| Rerunning flaky tests until green | Masks failures and erodes trust. | Investigate root causes; track quarantine and owners. |
| Changing baselines to hide delays | Loses comparability and accountability. | Keep old baseline, approve new baseline, and explain. |
| Cutting tests without risk basis | Misses critical scenarios. | Prioritize by consequence, exposure, and evidence value. |
| Forecasting with a single average rate | Ignores complexity, dependencies, and retesting. | Group work, state assumptions, and update with actual data. |
| Dashboards without actions | Team sees problems but doesn't resolve them. | Assign owner, deadline, and completion criteria for every variance. |
| Sending every detail to everyone | Recipients struggle to find needed decisions. | Tailor detail level to the reader's role. |

## 16. Practice Exercise

### Scenario

A team is testing a medical appointment booking app. Baseline has 80 test cases:

- 30 pass.
- 6 fail.
- 4 blocked because the SMS delivery environment is unavailable.
- 40 not run.

Among 8 high-risk scenarios, 5 have outcomes (3 pass, 2 fail), 1 is blocked, and 2 are not run. One failure can create two appointments for the same patient when retrying a request after a timeout. Another test finds users cannot tell whether an appointment is pending clinic confirmation or already confirmed.

**Tasks:**

1. Calculate execution progress using the pass + fail definition and pass rate on tests with outcomes.
2. Explain why the system cannot yet be declared release-ready.
3. Propose at least four prioritized control actions.
4. State metrics/evidence to monitor in the next cycle.
5. Write a brief status report for the release decision-maker.

### Suggested Solution

- Execution progress = (30 + 6) / 80 = **45%**.
- Pass rate = 30 / (30 + 6) = **83.3%**.
- Among high-risk items, 2/5 completed tests failed; 1 is blocked and 2 are not run. Therefore, the overall pass rate does not adequately reflect critical risks.

Proposed actions:

1. Prioritize the duplicate-appointment defect: investigate idempotency, retest retry requests, and run regression on normal booking flows.
2. Clarify "pending" vs. "confirmed" states; update criteria, test UI, and run user task checks.
3. Restore the SMS environment or set up an appropriate stub dependency; run send, retry, and notification status tests.
4. Execute the two remaining not-run high-risk scenarios; record evidence and limitations.
5. Update forecast after fix duration, new build, and regression scope are known.

Sample status report:

> "36/80 tests have pass/fail outcomes, representing 45% execution progress; pass rate on executed tests is 83.3%. Among 8 high-risk scenarios, two failed, one is blocked, and two are not run. There is a risk of duplicate appointments on retry and a validation issue regarding pending-confirmation status. Recommend holding wide release; prioritize fixing idempotency, clarifying status display for users, restoring SMS testing, and completing high-risk scenarios before the next assessment."

## 17. Monitoring and Control Checklist

### Baseline and Plan

- [ ] Scope, build, requirements, and risks defined?
- [ ] Baseline, milestones, owners, and dependencies clear?
- [ ] Entry/exit criteria agreed?
- [ ] Metrics have definitions, denominators, and data sources?

### Monitoring and Assessment

- [ ] Pass, fail, blocked, not run, and skipped separated clearly?
- [ ] Test cases, test runs, and status per build free of double counting?
- [ ] Requirement/risk coverage distinguishes designed, executed, and passed?
- [ ] Defects classified by severity, priority, age, and status?
- [ ] Environments, data, dependencies, and flaky tests tracked?
- [ ] Forecasts state assumptions and dependencies?

### Control and Reporting

- [ ] Variance causes and impacts analyzed?
- [ ] Next priorities driven by risk?
- [ ] Scope/baseline changes documented and approved?
- [ ] Every action has an owner, deadline, and completion criteria?
- [ ] Residual risks and unexecuted tests clearly communicated?
- [ ] Authorized stakeholder reviewed evidence before the release decision?

## 18. Key Takeaways

**Monitoring shows how testing is progressing; assessment shows whether results meet the plan and risk goals; control turns that insight into action.** Progress is not merely test count or pass rate. It also depends on risk coverage, evidence quality, defects, environments, data, and readiness to meet decision criteria.

A good report always states **where we stand, why variances exist, what remains unknown, what needs to happen next, and who is accountable**. When this information is updated regularly, teams can adjust plans on solid evidence and make transparent release decisions.
