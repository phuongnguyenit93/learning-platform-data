# Summarizing What Was Tested, What Was Not Run, and Evidence Limitations

A manual test cycle should not merely record which tests PASSED or FAILED. Reports must tell readers what scope was tested, what was not run, why it was not run, what evidence exists, and what the limitations of that evidence are. Reporting only total PASS/FAIL counts without stating unexecuted parts can mislead decision-makers into thinking the entire scope has been verified.

Summarizing testing turns execution results into information usable for risk assessment, defect filing, deciding follow-up testing, or release review. Reports must be honest about completion levels, link to test cases and evidence, separate direct observations from inferences, and highlight conditions preventing conclusive outcomes.

In test operations, summarization must tie to the test plan, requirements, risks, build, environment, data, and Run ID. A good report lets others answer: what was tested, under what conditions, what were the results, what remains open, and how much the evidence actually proves.

## 1. Objectives of the Summary Report

A summary report must serve four purposes:

- **Confirm actual scope:** compare planned scope against what was actually executed.
- **Communicate results:** state which tests passed, failed, were blocked, or were not run.
- **Explain limitations:** identify unverified conditions and reliability boundaries of the evidence.
- **Support decisions:** inform follow-up testing, defect handling, risk acceptance, or release decisions.

Reports must not turn partial results into conclusions about the entire product. If only major flows were tested, explicitly state that as the executed scope. If a test was blocked because the environment was unavailable, do not infer that the corresponding feature works or fails.

A summary can be brief or detailed depending on cycle scale, but at minimum must contain:

1. Objective and scope.
2. Build, environment, data, and execution timeframe.
3. Total planned tests and status distribution.
4. List of unrun or blocked items with reasons.
5. Open defects and residual risks.
6. Evidence, traceability links, and evidence limitations.
7. Conditional conclusion and recommended next steps.

## 2. Defining Scope Before Summarizing

To assess completion, you must know the report's denominator. Scope must come from the test plan or recorded decisions, not merely the list of tests a tester happened to open.

Scope information typically includes:

- Requirements, user stories, or change requests to verify.
- Features, modules, APIs, or business flows in scope.
- Test case IDs and test case versions.
- Test types: functional, integration, regression, usability, compatibility, or exploratory.
- Environments, devices, browsers, operating systems, and configurations.
- User roles, permissions, tenants, or data groups.
- Constraints such as time, accounts, external services, or permitted data.
- Items excluded from scope and who approved the exclusions.

Distinguish three concepts:

| Concept | Meaning |
|---|---|
| Planned scope | Scope planned or approved |
| Actual scope | Portion actually executed |
| Excluded scope | Portion removed from scope per a recorded decision |

Actual scope cannot replace planned scope. If a report lists only tests that ran, readers cannot tell how many tests remain unexecuted.

When scope changes during execution, record the change, timestamp, reason, and approver. Never silently delete test cases from the denominator to inflate completion rates.

## 3. Distinguishing PASS, FAIL, BLOCKED, NOT RUN, and NOT APPLICABLE

Each test case needs a clear final status with consistent usage rules.

| Status | When Used | How to Report |
|---|---|---|
| PASS | Executed relevant steps completely and observed results match expected results | Record confirming evidence |
| FAIL | Executed far enough to determine results do not match expectations | Record actual result, evidence, and related defect |
| BLOCKED | Unable to complete due to prerequisites, environment, access, or other dependencies | Record cause, last step, and missing portion |
| NOT RUN | Test case execution was not started | Record reason not run and handling decision |
| NOT APPLICABLE | Test case no longer applies to the defined configuration or scope | Record basis and exclusion approver |

Distinguish BLOCKED from NOT RUN. BLOCKED typically reflects a test intended to run that could not proceed or complete due to a concrete obstacle. NOT RUN indicates no execution actions started—for example, due to running out of time, priority changes, or scope narrowing.

A test that ran partially and then got blocked must still record the last completed step, data used, and execution state. Never convert it to PASS simply because the steps executed so far passed. If a clear wrong result was observed before hitting the block, FAIL can be recorded while describing the untested portion; classification rules must stay consistent with the test management process.

NOT APPLICABLE requires a verifiable reason. Missing data or a missing environment does not automatically make a test NOT APPLICABLE; those cases are usually BLOCKED or NOT RUN.

## 4. Recording Progress at Test Case and Test Step Levels

Test case status gives the overall outcome, while detailed reports must show which steps ran and which did not.

Each test case should store:

- Test Case ID and title.
- Related requirement or risk.
- Tester and execution timestamp.
- Preconditions and input data.
- List of executed steps.
- Expected result and actual result.
- Final status.
- Linked evidence.
- Defect ID if any.
- Reason and stopping point if incomplete.

Example step recording table:

| Step | Action | Expected Result | Actual Result | Status |
|---|---|---|---|---|
| 1 | Log in with valid account | User enters the system | Logged in successfully | PASS |
| 2 | Open orders page | Order list displays | List displayed | PASS |
| 3 | Open details of an order | Details and total are accurate | Total does not match | FAIL |
| 4 | Check payment history | Full history displays | Not executed because stopped to log defect | NOT RUN |

When a FAIL step renders subsequent steps meaningless or risks creating unsafe data, stop the test and record the reason. If subsequent steps are independent and can proceed, the tester may execute them per test design; the report must indicate that decision.

Never write just "partially tested." Specify the last step executed, the next unrun step, and the condition needed to continue.

## 5. Classifying Reasons for Not Run or Blocked

Reasons for not running must be categorized so the team can address the right root cause. A generic note like "not enough time" is insufficient for risk assessment or follow-up planning.

Common reason categories:

| Category | Example | Handling Approach |
|---|---|---|
| Time or priority | Test window ended, release schedule shifted | Schedule follow-up run or approve remaining scope |
| Environment | Service unavailable, misconfigured, seed data broken | Restore environment then re-run |
| Access | Missing account, role, or sandbox permission | Provision access per process and record owner |
| Dependency | External API, device, or integrated system down | Wait for dependency or use an approved alternative environment |
| Data | Missing fixture, wrong dataset version, or invalid data | Prepare data and verify before running |
| Scope change | Feature pulled from release or requirement changed | Update test scope and record decision |
| Test setup error | Wrong script instructions, ambiguous test case, or locked account | Fix test asset or clarify test procedure |
| Safety risk | Test could affect live data or out-of-scope services | Stop and identify a safe environment |
| Duplicate or redundant | Test superseded by another case with traceability | Record mapping and approve removal |

Reasons should cite evidence if possible, such as an environment incident ticket, access request, maintenance notice, or scope-change decision. If the cause is only the tester's assessment, label it as an assessment and name who needs to verify it.

## 6. Aggregating Execution Metrics Without Misleading Readers

Total test counts and percentages must be clearly defined. Never use a single "coverage" number to stand in for every dimension.

You can track these metrics:

- **Planned cases:** total test cases in approved scope before subtracting validly excluded cases.
- **In-scope cases:** planned cases minus approved NOT APPLICABLE cases.
- **Started cases:** cases where execution actions started.
- **Completed cases:** cases ending in PASS or FAIL.
- **Blocked cases:** cases unable to complete due to obstacles.
- **Not-run cases:** cases not yet started.
- **Pass rate:** PASS count divided by completed PASS or FAIL cases.

Formulas must accompany definitions:

\[
\text{Execution start rate} =
\frac{\text{Started cases}}{\text{In-scope cases}}\times 100\%
\]

\[
\text{Completion rate} =
\frac{\text{PASS}+\text{FAIL}}{\text{In-scope cases}}\times 100\%
\]

\[
\text{Pass rate} =
\frac{\text{PASS}}{\text{PASS}+\text{FAIL}}\times 100\%
\]

BLOCKED must be counted separately. If a test started and then hit a block, it can count toward Started cases but not toward Completed cases. Reports should retain a started flag or step statuses so calculations are unambiguous.

Example: a plan has 100 test cases, of which 4 are approved NOT APPLICABLE. That leaves 96 in-scope cases. The run started 88 cases: 74 PASS, 8 FAIL, and 6 BLOCKED; 14 cases are NOT RUN. Thus:

- Execution start rate = 88/96 = 91.7%.
- Completion rate = (74+8)/96 = 85.4%.
- Pass rate among completed cases = 74/82 = 90.2%.
- The 6 BLOCKED and 14 NOT RUN remain incomplete without full conclusions.

These metrics do not prove 90.2% of the entire product works properly. Pass rate applies only to completed cases within the stated scope and conditions.

Do not mix test cases and test steps in the same denominator. A 10-step case is still one test case; if reporting step completion, present it as a separate metric.

## 7. Summarizing by Requirement, Feature, and Risk

Suite-level totals can mask an important requirement that went untested. Therefore, summarize across business and risk dimensions.

Example:

| Requirement / Risk | Related Test Cases | Result | Remaining Gaps |
|---|---|---|---|
| REQ-LOGIN-01: Valid login | AUTH-001, AUTH-002 | PASS | Account lockout not tested yet |
| REQ-ORDER-04: Create order | ORD-001, ORD-002, ORD-003 | 2 PASS, 1 FAIL | Inventory error flow has an open defect |
| RISK-PAY-02: Duplicate payment | PAY-010, PAY-011 | 1 PASS, 1 BLOCKED | Sandbox unresponsive |
| REQ-REPORT-03: Export report | REP-001, REP-002 | NOT RUN | Sample data not ready |

A high execution rate does not mean every key requirement has evidence. A requirement might be only partially verified, or covered only by happy-path tests while lacking error and boundary cases.

Prioritize reporting by risk:

- Critical risks tested and having results.
- Critical risks not run or blocked.
- Requirements without linked test cases.
- Requirements tested on only one environment or role.
- Missing error, recovery, or security scenarios.

If a requirement went untested, record the impact severity and who is responsible for deciding the next step.

## 8. Collecting and Linking Evidence

Evidence is data supporting verification of actual results. Depending on the test, evidence can be:

- Screenshots or screen recordings.
- Application logs, audit logs, or test runner logs.
- API requests/responses stripped of sensitive data.
- Database queries or records permitted for sharing.
- Exported files, reports, or generated artifacts.
- Traces, correlation IDs, or event timelines.
- Build, configuration, device, and environment details.
- Tester observation notes.

Each piece of evidence needs an identifier and link to the test case or step. Avoid dumping screenshots and logs into an unstructured folder and simply writing "see attached files."

An ID convention could be:

~~~text
RUN-2026-042/AUTH-001/STEP-03/EV-01
RUN-2026-042/ORD-003/STEP-04/EV-02
~~~

This format is an example only. You can use a test management system or artifact repository to generate IDs automatically. Reports should store paths, access permissions, creation timestamps, and checksums if integrity assurance is required.

## 9. Evaluating Evidence Quality

Evidence cannot merely exist; it must be relevant and strong enough to support conclusions.

Evaluate against six criteria:

1. **Relevant:** directly supports the test's expected or actual result.
2. **Complete:** includes enough context to understand conditions, actions, and results.
3. **Traceable:** links to Run ID, Test Case ID, step, build, and environment.
4. **Intact:** source is identifiable and unauthorized tampering is detectable.
5. **Reproducible:** provides enough info for others to repeat the action or query.
6. **Secure:** does not expose credentials, personal data, or unnecessary info.

For example, a screenshot displaying "Order created" proves the UI message appeared. It is insufficient to prove the record was durably persisted, an event reached the accounting system, or payment was recorded. Proving those outcomes requires additional evidence from the API, database, or appropriate dependent systems.

Similarly, a log line saying "request successful" does not prove all business rules worked. Cross-check against concrete expected results.

## 10. Evidence Limitations and Conclusion Boundaries

All evidence has boundaries. Reports must state what can be concluded and what cannot be inferred from the collected data.

| Evidence Type | Can Support Concluding | Does Not Independently Prove |
|---|---|---|
| UI screenshot | Rendered elements at capture time | Backend state or committed data |
| Action video | Action sequence and visible responses | All internal processing branches in the system |
| API response | Endpoint response for a specific request | Correctness of all downstream services |
| Application log | Events logged by the application | Unlogged or dropped log events |
| Database query | Data state at query time | Complete history without an audit trail |
| Tester observation | Behavior observed under stated conditions | Behavior across all devices, accounts, and times |
| Summary report | Status distribution of recorded cases | Unrun tests or out-of-scope areas |

Common limitations:

- **Time limits:** tests ran only in a short window, without testing sustained load or time-dependent behavior.
- **Environment limits:** ran on only one browser, device, OS, or configuration.
- **Data limits:** small dataset or not representative of all boundary cases.
- **Permission limits:** used only a subset of roles or tenants, without testing the full authorization matrix.
- **Observability limits:** lacked logs, traces, or query access needed to verify backend state.
- **Sampling limits:** tested only a subset of data or flows.
- **Manual execution limits:** potential variance between testers, incomplete notes, or slight execution inconsistencies.
- **External dependency limits:** sandboxes, email gateways, payment providers, or integrated systems may behave differently from production.

Avoid absolute phrasing like "proved the system is bug-free" or "all features work properly" when scope and evidence do not support such claims. Write instead: "Listed in-scope test cases passed on the recorded build and environment; unexecuted items are listed separately."

## 11. Distinguishing Observations, Inferences, and Assumptions

Good reports distinguish three layers of information:

- **Observation:** what the tester directly saw or the system recorded—e.g., API returned HTTP 500, screen displayed error code.
- **Inference:** explanation grounded in one or more observations—e.g., error likely relates to the payment service because the trace stopped at that call.
- **Assumption:** unverified condition—e.g., sandbox may have been under maintenance or input data may have been invalid.

Example record:

| Type | Content |
|---|---|
| Observation | When submitting an order creation request with a valid promo code, API returns 500 and no order ID in the response. |
| Evidence | Request/response ID EV-ORD-04, trace ID TRACE-9281, logs with matching timestamps. |
| Inference | Failure may occur in the discount application step; need to verify pricing service. |
| Assumption to verify | Campaign data was seeded at the right version. |

Do not state inferences as confirmed facts. When root cause is unclear, log defects by observed behavior and reproduction conditions; root cause is updated after investigation.

## 12. Logging Defects and Linking to Untested Areas

When a test FAILS, file or link a defect with the test case and evidence. When a test is BLOCKED or NOT RUN, separate issues may be needed for environment, data, or access causes even if no product defect exists yet.

Minimum defect details:

- Defect ID and title.
- Build, environment, and configuration.
- Test Case ID, step, and input data.
- Expected result and actual result.
- Reproduction steps.
- Reproduction frequency if checked.
- Evidence ID, logs, or traces.
- Impact severity and priority per process.
- Investigation status and owner.

Do not file a product defect simply because a test was blocked by an unready environment. Classify issue types accurately. A test may FAIL due to the product, be BLOCKED by a dependency, or be NOT RUN due to time constraints; the three require different handling workflows.

If one defect prevents multiple tests from proceeding, record the relationship between the defect and affected tests. Avoid creating duplicate defects for the same known cause, while preserving individual test case results to report impact scope.

## 13. Summarizing Limitations by Environment and Configuration

Manual results are always tied to the conditions used. Reports should state:

- Environment ID and URL or environment name.
- Build number, commit, or release candidate.
- Browser and version, device, operating system.
- Locale, timezone, and language settings.
- Accounts, roles, and tenants used.
- Dataset ID, version, and seed revision.
- Critical feature flags or configurations.
- External dependencies and sandbox status.
- Execution date/time and timezone.
- Executor and reviewer if applicable.

If tested only on desktop Chrome, do not conclude the UI behaves identically on Safari or mobile devices. If tested only with an Admin role, do not infer Viewer roles have proper permissions. If tested with a small synthetic dataset, do not infer the system handles production volume.

When the environment changes mid-run, split results by configuration or build. Never merge tests from two different builds into one result without explicitly noting it.

## 14. Assessing Untested Areas and Residual Risks

The unexecuted list drives next-step decisions. For each item, record:

- Related Test Case ID or requirement.
- BLOCKED or NOT RUN status.
- Concrete reason.
- Risk level or impact if left untested.
- Condition needed to run.
- Owner and target date.
- Interim decision: run follow-up, accept risk, exclude from scope, or wait for dependency.

Items can be grouped by priority:

| Priority | Example | Handling |
|---|---|---|
| High | Critical payment or authorization flow not yet run | Must resolve before making a release decision |
| Medium | Certain data variants or browsers not yet tested | Schedule follow-up run and log risk |
| Low | Low-usage case with an approved substitute test | Record rationale and monitor in next cycle |

Priority must reflect project risk assessment, not merely test count. A single critical payment flow test can carry greater impact than many low-risk UI tests.

If an authorized person accepts an untested risk, store the approver, timestamp, scope, rationale, and review condition. Accepting risk does not turn a NOT RUN test into PASS.

## 15. Example Report for an Incomplete Test Cycle

Suppose a manual regression cycle plans 100 test cases. Four cases are approved as out of scope because the feature is not in the release. Of the remaining 96 cases, 88 started; among them 82 completed with 74 PASS and 8 FAIL, while 6 are BLOCKED. 14 cases are NOT RUN.

Summary table:

| Metric | Count |
|---|---:|
| Planned cases | 100 |
| Approved NOT APPLICABLE | 4 |
| In-scope cases | 96 |
| PASS | 74 |
| FAIL | 8 |
| BLOCKED | 6 |
| NOT RUN | 14 |
| Started cases | 88 |
| Completed cases | 82 |

In this example, the 6 BLOCKED cases started execution but could not complete; the 14 NOT RUN cases never started. Therefore:

- Execution start rate = 88/96 = 91.7%.
- Completion rate = 82/96 = 85.4%.
- Pass rate among completed cases = 74/82 = 90.2%.

Example appropriate conclusion:

> The manual regression cycle completed 82/96 in-scope test cases. There were 74 PASS and 8 FAIL; 6 cases were BLOCKED due to an unstable payment sandbox, and 14 cases were not started due to time limits. Order creation and discount application bugs are linked to corresponding defects. Available evidence consists of UI screenshots, redacted requests/responses, and traces of failing flows. The run used only build RC-12 on the integration environment, Chrome browser, and dataset orders-v4.2. No evidence exists yet for blocked payment flows, other browsers, or the full role matrix. High-severity defects must be resolved and payment tests completed before concluding release readiness.

This conclusion clearly states what is known and what is unknown. It does not use pass rate to represent overall product quality.

## 16. Manual Execution Summary Report Template

Use the template below to standardize reports:

~~~markdown
# Manual test execution summary

## 1. Run information
- Run ID:
- Test cycle:
- Tester / reviewer:
- Start time:
- End time:
- Build / commit:
- Environment ID:
- Dataset ID / version:

## 2. Scope
- Requirements / features:
- Test suites:
- Planned test cases:
- Approved exclusions:
- In-scope test cases:
- Devices / browsers / roles:
- Scope changes and approvals:

## 3. Execution summary
| Status | Count | Notes |
|---|---:|---|
| PASS | | |
| FAIL | | |
| BLOCKED | | |
| NOT RUN | | |
| NOT APPLICABLE | | |

- Started cases:
- Completed cases:
- Execution start rate:
- Completion rate:
- Pass rate among completed cases:

## 4. Not run / blocked
| Test Case ID | Status | Reason | Last completed step | Owner / next action |
|---|---|---|---|---|

## 5. Defects
| Defect ID | Test Case ID | Severity / priority | Status | Evidence |
|---|---|---|---|---|

## 6. Evidence
| Evidence ID | Test Case / Step | Type | Location | Limitation |
|---|---|---|---|---|

## 7. Limitations and residual risks
- Environment / configuration limits:
- Data and role coverage limits:
- Dependencies unavailable:
- Observability or evidence gaps:
- Time and sampling limits:
- Risks requiring acceptance:

## 8. Conclusion
- What was verified:
- What was not verified:
- Release or follow-up recommendation:
- Decision owner:
- Approval / risk acceptance reference:
~~~

Adjust the template to fit your team's test management system. If the system already stores results and evidence, reports can link to records instead of copying data. What matters is that links exist, are accessible, and preserve history.

## 17. Reviewing Reports Before Release

Before sending a report to decision-makers, reviewers must verify:

- Total test counts match the in-scope list.
- Statuses are mutually exclusive and consistently defined.
- NOT APPLICABLE items have rationale and approval.
- BLOCKED and NOT RUN items have causes, owners, and next steps.
- Defects are linked to the right test cases and evidence.
- Evidence opens cleanly, has context, and contains no sensitive data.
- Build, environment, dataset, and timestamps are recorded accurately.
- Rates have clear denominators and definitions.
- Conclusions do not exceed evidence boundaries.
- Residual risks have decision-makers and target resolution dates.

If discrepancies exist between the test management tool and the summary report, reconcile data sources and document how it was handled. Never manually tweak numbers to match expectations; update the source of truth or explain the discrepancy.

## 18. Traceability and Historical Archiving

Reports must be retrievable when investigating defects, comparing builds, or evaluating quality trends. Store:

- Run ID and test cycle.
- Test plan and test case versions.
- Build, commit, and release candidate.
- Environment ID and configuration.
- Dataset ID, version, and seed revision.
- Status of each test case and test step.
- Evidence IDs, locations, and checksums when needed.
- Defect IDs and handling status.
- Executor, reviewer, and risk acceptance decisions.
- Timestamps and timezone.

When re-running a test after a defect fix, create a new attempt or Run ID and link it to the previous run. Never overwrite an old FAIL to PASS; history must show that the initial run failed and whether subsequent verification passed.

If test cases or requirements change after the run, preserve the versions used at execution time. This helps readers understand which expected results historical outcomes were measured against.

## 19. Principles for Drawing Conclusions

Conclusions should answer three questions:

1. What was tested and what were the results?
2. What was not tested or remains inconclusive?
3. How do limitations and residual risks affect the next decision?

Use qualified phrasing:

- "Listed test cases PASSED on the recorded build and environment."
- "Payment flows are inconclusive because the sandbox was BLOCKED."
- "Screenshot evidence confirms UI state at execution time; backend data durability has not yet been verified."
- "Permission matrix was tested with Admin and Operator roles; Viewer role has not been run."
- "Current results support continuing testing, but lack sufficient evidence to conclude on the entire release scope."

Avoid using "complete" if in-scope tests remain unexecuted, unless the report explicitly notes which parts have approved exclusions and exit criteria allow it. Completion status of a test cycle must rely on agreed exit criteria, not PASS counts alone.

## 20. Maintaining Report Quality Across Test Cycles

Teams should use consistent status definitions, rate calculation rules, and evidence structures across test cycles so history remains comparable.

Useful metrics:

- Test start rate and completion rate.
- PASS rate among completed tests.
- Count and percentage of BLOCKED by cause.
- Count of NOT RUN by reason and risk level.
- Percentage of tests with valid linked evidence.
- Percentage of defects with complete reproduction steps and evidence.
- Number of times reports required correction due to wrong scope or wrong metrics.
- Time from detecting a blocker until testing resumes.
- Number of accepted untested risks and remaining validity windows.

Periodically review recurring BLOCKED and NOT RUN reasons. If many tests are blocked by the same environment or missing data, address operational root causes. If reports routinely lack backend evidence, add appropriate access permissions or logging during preparation.

A quality report is not the report with the highest PASS rate; it is the report that truthfully reflects what was done and equips the team to make grounded decisions. Maintain a clear traceability chain from **planned scope → test case/step → execution status → evidence → defect or blocker → untested scope → residual risk → next decision**. When this chain is clear, manual execution results can be audited, compared, and used reliably.
