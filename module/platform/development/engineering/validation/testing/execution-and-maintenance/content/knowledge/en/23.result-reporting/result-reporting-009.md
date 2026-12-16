# Writing Summaries of Tested Scope, Unexecuted Parts, and Residual Risks

A test summary is the document enabling readers to decide whether to proceed with a release, integration, or deployment, or demand further evidence. A trustworthy report must state what scope was tested, the outcomes for each part, which parts did not run or were interrupted, and which risks remain after the test cycle concludes.

A report stating merely "passed" or "failed" is rarely sufficient for decision-making. A run may have many passing tests, several failing tests, a blocked group, and critical scenarios never selected to run. Displaying only the pass rate of executed tests can mislead readers into believing the entire scope was verified. Conversely, lumping all unexecuted tests into failed misrepresents the nature of incidents.

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** service, summaries must connect test plans, execution records, artifacts, defects, and risk assessments. This lesson shows how to write traceable reports, distinguish outcomes from unexecuted states, articulate residual risks, and issue evidence-bounded conclusions.

## 1. Purpose of a Test Summary

A summary answers the questions decision-makers need resolved:

- Which requirements or changes was this test cycle verifying?
- Which build, commit, configuration, and environment were tested?
- Which scope executed and what were the results?
- Which scope was unexecuted, blocked, canceled, or lacked final verdicts?
- Which defects were discovered and what is their impact?
- Which risks remain, who owns them, and what actions are needed?
- Were entry/exit criteria satisfied?
- Is there enough evidence to recommend proceeding, holding, or stopping release?

The report is a structured synthesis, not a dump of full logs. Detailed logs, traces, screenshots, and test reports reside in artifacts linked from the summary. The summary states what occurred, where evidence lives, and what conclusions are warranted.

## 2. Distinguishing Test Results and Execution Statuses

A test case has a test outcome; a job or logical execution has an operational execution status. These two concepts relate closely yet are not synonymous.

| Value | Meaning | How to Report |
|---|---|---|
| Passed | Test executed and assertions met | Record pass with evidence |
| Failed | Test executed with assertion or functional failure | Record failure, classification, and defect if appropriate |
| Passed after retry | First attempt failed; a later attempt passed | Keep both attempts; do not count as a stable pass |
| Flaky candidate | Unstable results with unconfirmed root cause | Record history and investigation status |
| Blocked | Could not start or continue due to dependencies, permissions, data, or environment | State blocking condition and impacted scope |
| Not run | Test not scheduled into execution | State selection or exclusion reason |
| Skipped | Framework or runtime condition intentionally bypassed test | Record skip condition |
| Cancelled | Operator or CI halted execution | Record actor/reason and which tests completed |
| Interrupted | Running test cut off before reaching a final result | Record checkpoint and undetermined outcome |
| Inconclusive | Insufficient evidence to conclude pass or fail | State which parts could not be verified |

Never assign `Passed` to tests lacking execution records. Never count `Blocked` or `Not run` as `Failed` when tests never executed. If a test ran partway before cancellation, record `Interrupted` and completed steps rather than fabricating an unsupported final outcome.

## 3. Identifying the Test Cycle Identity

Every report must clearly identify the run and revision under test. Reporting only a branch name or build label is often insufficient to reproduce precisely.

Include:

- Run ID or execution ID.
- Repository/project and workflow/pipeline.
- Commit SHA or immutable revision.
- Build number, package version, or image digest.
- Test suite revision and test data version.
- Environment, region, topology, and relevant configuration.
- Start/end timestamps and timezone.
- Runners/workers, concurrency settings, and test shards.
- Requesting person or system and report owner.

If tests run on a merge commit, clarify whether that is the merge revision or the pull request's head commit. When rerunning the same commit, assign each run a distinct ID to keep evidence and configuration separate.

## 4. Freezing Expected Scope Before Execution

To report tested vs. unexecuted scope accurately, establish an expected scope list as the denominator. Sources include a test plan, test selection manifest, requirement mapping, or pipeline configuration locked prior to execution.

Expected scope should specify:

- Requirements, features, risks, or change requests under test.
- Test suites, test cases, scenarios, and test data.
- Platforms/browsers/devices/API versions if applicable.
- Configurations, roles, tenants, and data conditions.
- Test types: unit, integration, contract, system, regression, performance, security, or reliability.
- Exclusions and reasons for exclusion.
- Exit criteria and exception approvers.

Never construct the expected list after seeing results and then treat it as the denominator. Doing so can cause omitted tests to vanish from reports. If scope shifts mid-cycle, retain before/after plan versions alongside reasons for the change.

## 5. Describing Tested Scope

Tested scope must be concrete enough for readers to understand what actually ran. Avoid vague statements like "tested API" without endpoints, methods, roles, scenarios, or conditions.

A useful description covers:

- Component or business flow.
- Test case/scenario IDs.
- Input conditions and key data.
- Actual environment and configuration.
- Actions performed.
- Expected result and observed result.
- Final outcome per test.
- Referenced artifacts.

Example:

~~~text
Scope: Order creation API
Revision: commit 8f31a2c, build 4.8.0-rc2
Environment: integration, PostgreSQL 16, test broker cluster
Executed:
- TC-ORDER-001: create valid order with active customer
- TC-ORDER-004: reject order when shipping address is missing
- TC-ORDER-011: retry request with identical idempotency key
Results:
- 3 tests completed, 2 passed, 1 failed
Evidence:
- run-18420/order-api/attempt-1/test-report.xml
- run-18420/order-api/attempt-1/application.log
~~~

When verifying only part of a flow, mark the boundary clearly. For instance, verified the API returns 202 and writes an operation record, while asynchronous worker completion remains unverified.

## 6. Describing Unexecuted Parts and Reasons

Unexecuted scope can arise for many reasons. Reports should categorize them so readers know what action is required.

| Reason | Meaning | Details to Record |
|---|---|---|
| Out of scope | Outside approved scope | Reason and approver |
| Not selected | Excluded by test selection | Selection rule and impacted area |
| Blocked by dependency | Dependency unavailable | Dependency, timing, and blocked scope |
| Environment unavailable | Environment could not provision or failed | Environment, ticket, and impact |
| Missing test data | Required data absent | Dataset, owner, and remediation step |
| Access denied | Missing permissions or credentials | Resource/role and granting owner |
| Cancelled by supersession | Newer commit superseded job | Old commit/run, new commit, and saved results |
| Interrupted by timeout | Deadline expired mid-test | Phase, checkpoint, and undetermined outcome |
| Deferred by decision | Authorized person postponed test | Decision owner, reason, and reschedule time |

Record test IDs or groups, counts, reasons, timestamps, and impact on requirements/risks. Avoid a generic line like "some tests did not run" when exact counts and scope are knowable.

If a test was scoped out prior to execution, do not call it `blocked`. If a test was selected yet could not execute due to environment issues, mark it `blocked`. If a job was canceled mid-run, separate completed, in-flight, and unstarted tests.

## 7. Distinguishing Excluded, Skipped, Blocked, and Interrupted

These terms are frequently used interchangeably despite distinct meanings:

- **Excluded:** removed from scope upfront or via a documented decision.
- **Not selected:** belongs to runnable inventory, yet selection algorithms omitted it from this run.
- **Skipped:** test framework bypassed execution due to condition, assumption, or annotation.
- **Blocked:** intended to run, but lacked necessary prerequisites.
- **Interrupted:** execution started, then stopped before reaching a final outcome.
- **Cancelled:** intentional stop signal issued; some in-flight tests may become interrupted.
- **Inconclusive:** outcome cannot be determined from available data.

One test run can simultaneously have a `Cancelled` job event, `Passed` outcomes on finished tests, and `Interrupted` on an active test. Reports must preserve both levels rather than forcing every test into one status.

## 8. Calculating Metrics with Explicit Denominators

Percentages are meaningful only when denominators are stated. Specifically, the pass rate of executed tests does not show how much of the planned scope was verified.

Baseline definitions:

- Planned = total test cases in the locked scope.
- Completed = logical tests executed with terminal verdicts: passed on first attempt, passed after retry, or final failed.
- Passed on first attempt = tests passing on attempt 1 without needing retries.
- Passed after retry = tests failing attempt 1 yet passing a later attempt.
- Failed = tests ending in failure after applying retry policy.
- Blocked = tests selected to run that could not start due to prerequisites, permissions, data, or environment.
- Not run = tests within planned scope never scheduled/selected into the run or deferred by decision.
- Interrupted = tests that started without reaching a final result.
- Inconclusive = tests executed where evidence is insufficient to conclude; tracked separately from interrupted.

Two distinct rates can be reported:

~~~text
First-run pass rate = Passed on first attempt / Tests with a completed first attempt

Execution completion rate = Tests with terminal test result / Planned tests
~~~

When retries occur, report passed-after-retry separately. Never sum all attempts into test case counts, as one logical test can generate multiple attempts. State explicitly whether skipped counts toward completed; keeping skipped in its own group is recommended so unexecuted tests are never masked.

## 9. Verifying Metric Consistency

Before publishing a report, reconcile totals. For a fixed test selection, verify:

~~~text
Planned =
    Passed on first attempt
  + Passed after retry
  + Failed
  + Blocked
  + Not run
  + Skipped
  + Interrupted
  + Inconclusive
~~~

Buckets must be mutually exclusive at the same reporting tier. If a test failed attempt 1 and passed on retry, it belongs to `Passed after retry`—not simultaneously `Passed on first attempt` or final `Failed`. It remains one logical test execution; attempt counts are reported separately. `Skipped` denotes tests unexecuted due to framework conditions and belongs in its own bucket.

If tests are removed from the plan or scope shifts after locking, include a reconciliation note: initial count, additions, removals, approver, and reason. Tests removed before locking the planned inventory sit outside the denominator; tests removed after locking must appear as an explicit scope change. Never massage statuses just to make totals balance.

## 10. Reporting Retries and Flaky Tests

Retries help isolate transient glitches, but never erase the initial failure. Reports must display first attempt, subsequent retries, and aggregated outcome.

Example:

| Test | Attempt 1 | Attempt 2 | Aggregate | Notes |
|---|---|---|---|---|
| TC-LOGIN-001 | Passed | — | Stable pass | No retry |
| TC-ORDER-014 | Timed out | Passed | Passed after retry | Investigate dependency timeout |
| TC-PAYMENT-006 | Failed | Failed | Failed | Open defect |
| TC-ASYNC-009 | Interrupted | — | Inconclusive | Runner lost |

Do not auto-label every test passing after retry as confirmed flaky. Use `passed-after-retry` or `flaky-candidate` until sufficient history and root-cause analysis exist. Keep attempt IDs, failure categories, seeds, workers, and artifacts for every try.

If a retry used different data, builds, or configurations, note the difference explicitly. That run is not an equivalent replay of attempt 1.

## 11. Reporting Tested Scope by Requirement and Risk

Test case counts cannot replace requirement coverage. One requirement may span multiple tests, and one test can verify multiple requirements.

Maintain mappings:

~~~text
REQ-ORDER-01
  -> TC-ORDER-001 (Passed)
  -> TC-ORDER-004 (Failed)
  -> TC-ORDER-011 (Not run: test data unavailable)

RISK-PAYMENT-02
  -> TC-PAYMENT-006 (Failed)
  -> TC-PAYMENT-009 (Blocked)
~~~

Reports must highlight which requirements have evidence, which are only partially verified, and which remain untested. If a requirement spans multiple scenarios and only one passed, never mark the requirement fully verified when criteria demand all scenarios.

Add risk-based coverage to show how far high-risk areas were exercised. This proves especially helpful when time or resource constraints force scope prioritization.

## 12. Recording Configuration and Environment Deviations

Test outcomes hold meaning only within a specific configuration context. Reports should capture factors influencing behavior:

- OS, runtime, browser, and driver versions.
- Database, broker, cache, and service dependency versions.
- Feature flags, config profiles, and sanitized environment variables.
- Region, topology, node counts, and resource limits.
- Test data version, fixture seed, and namespace.
- Network conditions or fault profiles.
- Timezone, locale, and clock synchronization if relevant.

When the actual environment diverges from the test plan, document the deviation and evaluate its impact. For example, the plan called for three workers, yet the run used only one worker due to runner limits. Outcomes still verify sequential functionality, without proving concurrency behavior under target topology.

Never record secrets or credential values in reports. Use config fingerprints, secret versions, or approved aliases.

## 13. Classifying Failures and Linking Defects

A failing test does not automatically imply a product defect. Causes may reside in application code, test code, data, environment, dependencies, or runners.

Common categories:

- Product defect: application behavior violates requirements.
- Test defect: wrong assertion, fixture, or automation script.
- Environment failure: faulty config, capacity, or environment service.
- Dependency failure: external system unavailable.
- Data issue: missing, duplicate, or invalid-state fixtures.
- Infrastructure/runner failure: lost process, full disk, network, or CI agent failure.
- Unknown: insufficient evidence to classify.

Each failure needs a test ID, attempt ID, timestamp, failure category, summary, artifacts, and defect ID if created. When root cause is undetermined, record `unknown` or `under investigation`; never assign `product defect` from stack trace alone.

Link defects to specific executions. When a defect already exists, append new run evidence to the existing defect instead of filing duplicate tickets.

## 14. Writing Actionable Defect Summaries

A useful defect summary specifies:

1. Conditions and revision where the failure occurred.
2. Actions/test steps executed.
3. Expected result.
4. Actual result.
5. Frequency and reproducibility.
6. Business or technical impact.
7. Related artifacts and logs.
8. Confirmed workaround if any.
9. Owner, status, and next step.

Example:

~~~text
Defect: DEF-4821
Test: TC-ORDER-014
Revision: 8f31a2c
Environment: integration, worker-02
Expected: retry with same idempotency key returns original order
Actual: retry created a duplicate order record
Reproduction: 3/3 runs with identical fixture
Impact: risk of duplicate orders when clients retry after timeouts
Evidence: run-18420/TC-ORDER-014/attempt-1/
Next action: inspect transaction boundary and unique constraint
~~~

Never put sensitive customer data or secrets into defects. Use sanitized test data and access-controlled artifacts.

## 15. Assessing Severity and Priority

Severity reflects the defect's impact; priority reflects the urgency to fix. They relate, yet are not identical.

When assessing, evaluate:

- Impact on users or business operations.
- Breadth of affected components and flows.
- Exploitability or potential for data loss.
- Frequency and reproducibility.
- Availability of a safe workaround.
- Impact on release criteria.
- Risk of propagating to other environments.

Never auto-assign severity solely by exception type. A timeout might be minor in an auxiliary test or catastrophic in a payment checkout flow. Record classification rationale and reviewer if severity is disputed.

## 16. Articulating Residual Risks

Residual risk is the risk remaining after controls and testing have been performed. Risks may arise from failing tests, unexecuted scope, environment limitations, missing data, or scenarios outside test coverage.

Structure a risk statement clearly:

~~~text
Because [condition or cause],
[potential event may occur],
leading to [concrete consequence].
~~~

Example:

~~~text
Because the failover scenario under peak load has not executed,
the database may fail to elect a new leader within RTO at peak traffic,
leading to order-write API downtime exceeding targets.
~~~

A statement like "performance risk remains" is too vague. Spell out the unverified condition, potential event, and consequence so owners know what action to take.

## 17. Assessing Likelihood, Impact, and Risk Level

Use a qualitative scale or quantitative matrix per organizational convention. Example 1–5 scale:

| Level | Likelihood | Impact |
|---|---|---|
| 1 | Rare | Negligible impact |
| 2 | Unlikely | Minor impact, workaround exists |
| 3 | Possible | Impacts one flow or user group |
| 4 | Likely | Major impact or significant disruption |
| 5 | Almost certain | Severe impact, data loss, or compliance breach |

If calculating `Risk Score = Likelihood × Impact`, publish thresholds for low/medium/high/critical. This serves as a prioritization tool, not exact statistical probability. Assessments must draw on system knowledge, incident history, and exposure.

When data is lacking to estimate likelihood, note uncertainty or low confidence explicitly. Never invent artificial precision just to fill table cells.

## 18. Separating Risk, Issue, and Defect

These three terms can link together yet should not be used interchangeably:

- **Defect:** an observed deviation from requirements or expected behavior.
- **Issue:** an active impediment blocking work or execution—for example, an unprovisionable environment.
- **Risk:** an uncertain future event that could cause harm if realized.

For example, a test failing because the API returns duplicate orders is a defect. An unreachable test environment is an issue. Unverified idempotency across multiple instances is a risk.

A risk may be uncovered by an issue or defect. Link their IDs rather than duplicating prose and losing traceability.

## 19. Recording Untested Scope as a Risk

Every unexecuted area must be evaluated to determine whether it leaves a meaningful gap.

Example:

| Unexecuted Part | Reason | Potential Residual Risk | Action |
|---|---|---|---|
| Failover under peak load | Insufficient runner capacity | Actual RTO may exceed target | Schedule performance/reliability run |
| Safari browser | Device farm unavailable | Undetected Safari compatibility bugs | Run on device farm before release |
| Migration from legacy schema | Missing representative data snapshot | Existing customer upgrades may fail | Build upgrade fixture and run migration tests |
| Broker reconnect retries | Dependency sandbox down | Duplicate or lost messages unverified | Rerun contract/integration tests |

Not every unexecuted test creates high risk. Evaluate based on requirement criticality, available workarounds, and compensating evidence. If a section is excluded with approval, record the approver and acceptance scope.

## 20. Stating Conclusion Limits and Confidence Levels

Reports must state explicitly what the results do not prove.

Example limitations:

- Executed in one region only; multi-region failover unverified.
- Test dataset smaller than production data volume.
- Executed with a single worker; high-concurrency race conditions unverified.
- Mock provider substituted for live partner system.
- Covered happy paths only; boundary cases unexecuted.
- Performance tests ran outside peak load hours.
- Artifacts missing due to runner disconnection.
- Tests ran against a build differing from the release candidate.

Confidence can be expressed qualitatively—high, medium, low—with supporting rationale. Confidence does not replace pass/fail outcomes; it expresses how representative and complete the evidence is.

Never conclude "the system is safe" or "zero bugs remain" from a finite test cycle. Use bounded phrasing such as "scenarios listed in this scope passed on the documented build and environment."

## 21. Defining Exit Criteria and Decisions

Exit criteria must be defined upfront or amended through approved changes. Example:

- All critical in-scope tests have terminal verdicts.
- Zero unaccepted blocker/critical defects remain open.
- High-risk requirements hold passing evidence.
- Execution completion rate meets target threshold.
- Blocked/not-run tests have assigned owners and remediation plans.
- Required artifacts are persisted and accessible.
- Residual risks are accepted by owners and authorized signers.

Common decisions:

| Decision | Reference Condition |
|---|---|
| Go | Exit criteria met, no risks above acceptance threshold |
| Go with conditions | Time-bounded accepted risks or test gaps with owner and mitigation |
| Hold | Missing critical evidence or unresolved blockers |
| No-go | Defects/risks exceed threshold or mandatory criteria failed |
| Inconclusive | Execution data insufficient to make a call |

Report authors can issue recommendations grounded in evidence, yet authority to accept residual risk belongs to designated organizational roles. Record the decision-maker, timestamp, and attached conditions.

## 22. Tracking Risk Owners and Follow-Up Actions

A risk lacking an owner or deadline is easily forgotten once the pipeline finishes.

Each risk/action should capture:

- Risk ID and description.
- Likelihood, impact, score, or rating.
- Related requirement/feature.
- Existing evidence and remaining gap.
- Assigned owner.
- Mitigation or follow-up testing.
- Due date or review trigger.
- Acceptance authority if risk is accepted.
- Status: open, mitigated, accepted, transferred, or closed.

When a risk is accepted, record the scope of acceptance and expiration date or review trigger. Never treat `accepted` as `closed` when acceptance is time-bounded.

## 23. Linking Artifacts and Ensuring Traceability

Every key conclusion should link to concrete evidence. An artifact manifest can contain:

~~~yaml
run_id: RUN-18420
commit_sha: 8f31a2c
test_suite_revision: qa-suite-2026.12
artifacts:
  - id: ART-001
    type: junit-report
    path: reports/integration/test-report.xml
    test_scope: TC-ORDER-*
    captured_at: 2026-12-11T09:20:00Z
    status: uploaded
  - id: ART-002
    type: application-log
    path: logs/application.log
    test_scope: TC-ORDER-014
    captured_at: 2026-12-11T09:20:05Z
    status: uploaded
~~~

Reports should reference artifact IDs or access-controlled storage paths. Never embed short-lived signed URLs or credentials inside long-retention documents.

If an artifact is missing, expired, or failed upload, state its status explicitly. Never link to a file merely assuming it was created.

## 24. Preserving Evidence per Attempt

When tests retry, each attempt needs isolated artifacts. Summary reports may spotlight first and final attempts while preserving raw reports, logs, screenshots, and diagnostics across all tries.

Example:

~~~text
RUN-18420/
  TC-ORDER-014/
    attempt-01/
      result.json
      test-report.xml
      application.log
      request-trace.json
    attempt-02/
      result.json
      test-report.xml
      application.log
    execution-summary.json
~~~

Aggregated outcomes must state `passed after retry` when the first try failed. Never merge artifacts into a new file while discarding individual attempt provenance. That history separates product failures, flaky behavior, and infrastructure glitches.

## 25. Reporting Trends Against Previous Runs

A single run captures status at one point in time. Comparing runs reveals trends:

- Is first-attempt pass rate rising or falling?
- Are blocked/not-run test counts climbing?
- New defects vs. reopened defects.
- Retry rate and retry exhaustion.
- Execution duration by suite/shard.
- Failure category shifts across builds.
- Coverage of high-risk requirements.
- Artifact completeness and cleanup failures.

When comparing, ensure identical metric definitions and denominators. If test plans, suites, or selection rules change, record the version so readers do not compare mismatched datasets as equivalent.

Never use overall pass rate to hide degrading trends in a critical subset. Reports should support filtering by component, requirement, platform, and risk.

## 26. Structuring Reports for Different Readers

A summary can feature two tiers:

**Executive summary:** one page or screen covering objective, revision, scope, key outcomes, unexecuted tests, major defects/risks, and recommendation.

**Technical details:** test inventory, per-suite results, attempt history, defect list, artifact manifest, environment, deviations, and risk register.

Managers need decision context and risks. QA leads need coverage, test statuses, and blockers. Developers need test IDs, failure details, and artifacts. A strong report serves all three via a concise summary linked to traceable details.

Never paste full stack traces into the executive summary. Store stack traces in artifacts and show concise failure summaries with links.

## 27. Reusable Test Summary Template

The following template provides a skeleton for a test execution report:

~~~markdown
# Test Execution Summary

## 1. Overview
- Report ID:
- Run ID:
- Test cycle:
- Build / commit SHA:
- Environment:
- Execution window:
- Report owner:

## 2. Objective and scope
- Objective:
- Requirements / risks:
- Planned suites:
- Platforms / configurations:
- Exclusions and approvals:

## 3. Result summary
- Planned tests:
- Passed:
- Failed:
- Passed after retry:
- Blocked:
- Not run:
- Skipped:
- Interrupted:
- Inconclusive:
- First-attempt pass rate:
- Execution completion rate:

## 4. Executed scope
| Suite / requirement | Test IDs | Result | Evidence |
|---|---|---|---|

## 5. Not executed or incomplete
| Test IDs / scope | Status | Reason | Impact | Next action / owner |
|---|---|---|---|---|

## 6. Defects
| Defect ID | Severity | Summary | Status | Owner |
|---|---|---|---|---|

## 7. Residual risks
| Risk ID | Condition / event / impact | Rating | Mitigation | Owner | Due date |
|---|---|---|---|---|---|

## 8. Environment and deviations
- Actual configuration:
- Deviations from plan:
- Impact on confidence:

## 9. Evidence
- Test reports:
- Logs / traces:
- Screenshots:
- Artifact manifest:

## 10. Exit criteria and recommendation
- Criteria met:
- Criteria not met:
- Recommendation: Go / Go with conditions / Hold / No-go / Inconclusive
- Risk acceptance:
- Decision owner:
- Decision date:
~~~

Tailor the template to your organization's tools and workflows. Keep essential fields; where a field does not apply, write `N/A` with a brief reason instead of leaving readers guessing.

## 28. Example Summary of a Test Cycle

The example below uses hypothetical figures to illustrate presenting both executed and unexecuted scope together.

~~~text
Test cycle: REL-2026-120
Build: 4.8.0-rc2
Commit: 8f31a2c
Environment: integration, 2 application workers
Planned: 120 logical test cases

Results:
- Passed on first attempt: 96
- Passed after retry: 4
- Failed: 5
- Blocked: 6
- Not run: 4
- Skipped by condition: 2
- Interrupted: 3

Reconciliation:
120 = 96 + 4 + 5 + 6 + 4 + 2 + 3

Executed with terminal results:
105 tests
First-attempt pass rate:
96 / 105 first attempts with terminal result = 91.4%
Execution completion rate:
105 / 120 planned tests = 87.5%

Notable findings:
- DEF-4821: duplicate order on retry, severity High, open.
- Six payment integration tests blocked by unavailable sandbox.
- Four browser compatibility tests not selected in this cycle.
- Three reliability tests interrupted when runner capacity was reclaimed.

Residual risks:
- Payment provider contract behavior remains unverified in this run.
- Browser compatibility on Safari remains unverified.
- Recovery behavior under full concurrency remains unverified.

Recommendation:
HOLD until the duplicate-order defect is resolved or formally accepted,
and the payment integration gap has an approved mitigation and owner.
~~~

In this example, 105 tests completed their first attempt with terminal outcomes: 96 passed on first try, 4 failed first try then passed on retry, and 5 failed. Thus, first-attempt pass rate is `96 / 105 = 91.4%`. Three interrupted tests lack final results; blocked, not run, and skipped are tracked separately. Illustrative numbers exist only to show grouping; in practice, pull metrics directly from the execution store.

## 29. Automating Report Generation

Reports can be assembled from test runners, CI, defect trackers, artifact stores, and test management systems. Use a stable schema to minimize manual entry and transcription errors.

A report-generation pipeline can follow:

1. Read run metadata and test plan revision.
2. Gather test results per logical execution and attempt.
3. Reconcile planned test inventory against execution records.
4. Compute metrics using versioned definitions.
5. Fetch linked defect IDs and current statuses.
6. Gather artifact manifests and upload statuses.
7. Load risk registers or raise risks from test gaps per workflow.
8. Validate consistency of metrics and links.
9. Generate report draft.
10. Have responsible owners review and approve recommendations.

Never let scripts auto-decide Go/No-go based solely on pass rates when critical criteria, risk acceptance, or exceptions require authorized sign-off.

## 30. Pre-Release Report Quality Checks

Before distributing a report, verify:

- Revision and environment match the actual run.
- Test plan revision is recorded and expected scope has a clear source.
- Total test counts reconcile cleanly.
- Retries are not counted as new test cases.
- Unexecuted tests carry reasons and owners/next actions.
- Interrupted tests are never converted to passes or unsupported failures.
- Defect IDs, severities, and statuses are up to date.
- Residual risks state condition, event, consequence, and owner.
- All key conclusions link to artifact references.
- Artifact links are accessible under appropriate permissions.
- Secrets and sensitive data are redacted.
- Exit criteria and recommendations align consistently.
- Risk-acceptance decision owners are identified.
- Report generation timestamp and data version are recorded.

If data changes after publication, issue a new report revision or correction note. Never silently edit a report already used as a decision record.

## 31. Common Mistakes

**Reporting only pass rate:** obscures unexecuted tests. Always pair with planned count, completion, and per-group breakdown.

**Using planned count as denominator while dropping excluded tests:** breaks consistency. Lock plan revisions and log all changes.

**Merging blocked with failed:** misrepresents failure nature. Separate unexecuted tests from tests that ran and failed.

**Merging skipped with passed:** creates artificial coverage. Keep skipped isolated.

**Writing "API tested" vaguely:** hides which endpoints or scenarios ran. List test IDs and boundaries.

**Keeping only final retry results:** loses the original failure. Preserve attempt histories and separate artifacts.

**Calling every pass-after-retry confirmed flaky:** overstates certainty. Use `passed-after-retry` or `flaky-candidate` until investigated.

**Stating vague risks:** hides condition and consequence. Write risk statements by cause, event, and impact.

**Leaving risks unowned:** guarantees neglected tracking. Assign owner, due date, and triggers.

**Claiming zero bugs remain:** exceeds what finite tests prove. Bound conclusions to revision, environment, and scope.

**Linking non-existent artifacts:** blocks verification. Check manifests and upload statuses before publishing.

**Letting reports auto-approve releases:** bypasses exceptions and risk acceptance. Offer recommendations while leaving sign-off to designated authorities.

## 32. Summary Writing Checklist

**Before aggregating**

- [ ] Lock test plan revision and planned inventory.
- [ ] Identify run ID, commit/build, and environment.
- [ ] Collect outcomes by logical execution and attempt.
- [ ] Identify exit criteria and risk-acceptance authority.

**Tested scope**

- [ ] List suites, test IDs, requirements, and scenarios.
- [ ] Record expected/observed results for notable findings.
- [ ] Document actual configuration and deviations.
- [ ] Link accessible artifacts.
- [ ] Separate stable passes, failures, and passed-after-retry.

**Unexecuted parts**

- [ ] List blocked, not run, skipped, and interrupted tests separately.
- [ ] Record reasons, counts, and affected requirements.
- [ ] Evaluate whether gaps create residual risks.
- [ ] Assign next actions, owners, and due dates.

**Risks and decisions**

- [ ] Write concrete risk statements.
- [ ] Assess likelihood, impact, and uncertainty.
- [ ] Link defect/issue/risk IDs.
- [ ] Document mitigation, owner, and acceptance authority.
- [ ] Check against exit criteria.
- [ ] Provide an evidence-bounded recommendation.

**Before publishing**

- [ ] Reconcile all counts and denominators.
- [ ] Verify artifact manifests and links.
- [ ] Redact sensitive data.
- [ ] Record report version, timestamp, and reviewer.
- [ ] Archive decisions and approved exceptions.

## 33. Operational Principles

Writing summaries of tested scope, unexecuted parts, and residual risks requires following these principles:

1. **Identify revision:** reports must specify exact build, commit, suite, and environment tested.
2. **Preserve expected scope:** use the locked test plan as denominator and log every modification.
3. **Detail executed scope:** state test IDs, requirements, conditions, and observed results.
4. **Classify unexecuted parts:** separate excluded, not selected, skipped, blocked, cancelled, and interrupted.
5. **Compute metrics transparently:** define denominators, logical executions, and attempts.
6. **Preserve retry history:** never delete initial failures or artifacts from prior attempts.
7. **Connect defects to evidence:** retain IDs, severities, owners, and investigation states.
8. **Articulate residual risks concretely:** specify condition, potential event, consequence, and action.
9. **Bound conclusions:** assert only what tested scope and evidence actually substantiate.
10. **Govern decisions:** record exit criteria, recommendations, risk accepters, and timestamps.

A thorough summary reveals both what has been verified in the system and where gaps remain. When metrics carry clear denominators, attempt histories stay intact, artifacts remain accessible, and risks have owners, subsequent decisions rest on solid evidence rather than the illusion that a green pipeline guarantees everything is safe.
