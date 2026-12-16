# Presenting Coverage Gaps and Residual Risk

A test report may show hundreds of tests executed and mostly PASS, yet decision-makers still lack visibility into what risks remain in the product. A critical payment workflow might be untested, a supported browser might lack a verification environment, a requirement might have no corresponding test, or a severe defect might still be open. Reporting only test counts and PASS rates easily obscures those gaps.

A **coverage gap** is a portion of in-scope testing that lacks adequate test evidence under defined criteria. Gaps can exist in requirements, business rules, states, data, parameter combinations, paths, platforms, quality attributes, or risks. **Residual risk** is the risk that remains after existing controls and testing have been applied.

Presenting gaps and residual risk is an integral part of test design and reporting. Testers must clearly communicate the evaluated scope, how coverage is calculated, collected evidence, what remains untested, why, potential impact, and next actions. Good reporting empowers product, engineering, and operations owners to decide whether to release, add testing, or formally accept conditional risk.

This lesson explains how to distinguish coverage types, define valid denominators, establish bidirectional traceability, categorize gaps, evaluate residual risk, and report results honestly. Examples throughout use a learning platform featuring login, course search, enrollment, payment, assignment submission, and grade viewing.

## Learning Objectives

After this lesson, learners will be able to:

- Explain coverage gaps and residual risk.
- Distinguish coverage across requirements, test design, execution, code structure, data, and environments.
- Define clear scope, denominators, and coverage calculation rules.
- Distinguish untested, unexecuted, blocked, non-applicable, and failed tests.
- Build a traceability matrix connecting requirements, risks, tests, and evidence.
- Spot tests that exist by name yet fail to provide strong evidence.
- Assess gaps by impact, likelihood, and detectability.
- Record assumptions, exclusions, and unverified scope.
- Present residual risk alongside mitigations, owners, and decisions.
- Avoid relying on a single coverage percentage to conclude quality.
- Write coverage gap reports supporting release decisions.
- Maintain traceability as requirements, tests, and support scopes evolve.

## 1. What does coverage tell us?

Coverage is the extent to which a scope has been verified according to a defined criterion. Before reading a coverage figure, clarify what unit it measures, what the denominator is, and what qualifies as covered.

For example, "90% coverage" says very little without specifying:

- 90% of which requirements?
- Are unapproved requirements included?
- Does a requirement count as covered when a test is designed or when it passes?
- Are blocked tests counted?
- Do all requirements carry equal weight?
- Which release version, browsers, and environments apply?

### 1.1. Common coverage types

| Coverage type | Measured unit | Question |
|---|---|---|
| Requirements coverage | Requirements or acceptance criteria | Does each requirement have linked tests? |
| Test design coverage | Rules, partitions, boundaries, states, combinations | Were necessary test scenarios designed? |
| Test execution coverage | Tests executed in scope | How many tests ran? |
| Pass coverage | Tests with passing outcomes | How many tests ran and PASSED? |
| Code coverage | Statements, branches, conditions, paths, or functions | Which code was executed? |
| Risk coverage | Risks with controls and evidence | Which major risks were tested? |
| Data coverage | Data domains, equivalence classes, and boundaries | Were key data categories tried? |
| Configuration coverage | Browsers, devices, OSes, versions, settings | Which supported environments were verified? |
| Interface coverage | APIs, events, messages, and integrations | Were contracts and boundaries checked? |
| Non-functional coverage | Performance, security, reliability, resilience | Do quality goals have evidence? |

Different coverage types answer different questions. Do not sum or substitute them for one another without an agreed model.

### 1.2. Having tests does not equal having evidence

A requirement may have written test cases yet:

- Tests have not executed.
- Tests are blocked due to unavailable environments.
- Tests ran and failed.
- Tests check only part of the acceptance criteria.
- Tests use unrepresentative data.
- Tests verify response codes only while ignoring side effects.
- Tests are stale relative to the current requirement version.

Therefore, reports must distinguish **designed**, **executed**, **PASSED**, and **backed by strong evidence**.

### 1.3. High coverage does not prove high quality

A suite with 100% statement coverage can still lack:

- Accurate assertions for business outcomes.
- Boundary condition tests.
- Access control checks.
- Integration tests with real databases or providers.
- Error and recovery checks.
- Tests on supported platforms.

Coverage is a signal of testing scope, not standalone proof the system is bug-free.

## 2. Defining scope before computing coverage

Meaningful coverage requires defined scope. The denominator needs a clear source list and a version snapshot.

### 2.1. Defining the baseline

A baseline may include:

- Approved requirements for the release.
- User story acceptance criteria.
- Confirmed business rules.
- Supported API or event contracts.
- Risks in the risk register.
- Platforms and configurations within support policy.
- Owner-confirmed non-functional requirements.

State the baseline version ID, date, or commit. If requirements shift mid-cycle, clarify which baseline the report reflects.

### 2.2. Distinguishing in-scope and out-of-scope

An item leaves the denominator only with documented rationale:

- Feature excluded from the release.
- Unsupported platform.
- Requirement superseded or cancelled with approval.
- Behavior confirmed non-applicable for this configuration.

Never remove an item merely because tests are missing, hard to check, or environments are unready. That is a gap or blocker requiring visibility.

### 2.3. Avoiding silent denominator shifts

If one report shows 90/100 requirements covered and another shows 90/95, one cannot conclude coverage rose without knowing why five requirements vanished.

Every denominator change should record:

- Added or removed items.
- Rationale.
- Approver.
- Effective timestamp.
- Impact on before/after figures.

### 2.4. Scope example

A learning platform release has this baseline:

- 20 functional requirements.
- 5 non-functional requirements.
- 8 assessed risks.
- 3 supported browsers and 2 viewport sizes.

Each group keeps its own denominator. Do not add `20 + 5 + 8 + 6` into a denominator of 39 to report one blended percentage without approved weighting rules and clear meaning.

## 3. Distinguishing coverage statuses

A good report never collapses all statuses into two buckets: PASS and FAIL.

| Status | Meaning | How to report |
|---|---|---|
| Covered and passed | Suitable test exists, ran, and passed | Backed by PASS evidence |
| Covered and failed | Suitable test exists, ran, and failed | Defect or investigation open |
| Designed, not run | Test exists yet unexecuted | Execution gap |
| Blocked | Unable to run due to dependency, environment, or permission | State blocker and impact |
| Not designed | No suitable test exists yet | Design gap |
| Partially covered | Only part of criteria or branches verified | State covered and missing parts |
| Not applicable | Excluded under approved scope | Record rationale and confirmer |
| Deferred | Postponed to another time by decision | State deadline and interim risk |
| Accepted risk | Authorized owner accepts the risk | Record decision maker, rationale, and conditions |

### 3.1. Never count blocked as passed

A blocked test supplies zero evidence of behavior. If a security test is blocked due to missing low-privilege accounts, do not report authorization requirements as verified.

### 3.2. Not applicable requires justification

Not applicable is not a label for hard tests or tight schedules. Specify:

- Which condition makes the item non-applicable.
- Scope-defining source.
- Authorized confirmer.
- Applicable version or configuration.

### 3.3. Partially covered must state what is missing

For example, login tests verified valid and wrong passwords yet did not test account lockout after repeated failures. Reporting "login covered" conceals the lockout policy gap.

Describe verified and unverified portions at the acceptance criterion or concrete condition level.

## 4. Calculating coverage with clear denominators

A percentage is meaningful only when numerator, denominator, and calculation rules are published.

### 4.1. Requirements coverage

Common calculation:

\[
Requirements\ Coverage =
\frac{\text{Requirements with at least one suitable test}}
{\text{Total requirements in baseline}}
\times 100\%
\]

This measures test link existence, not whether tests ran or PASSED.

### 4.2. Executed coverage

\[
Executed\ Coverage =
\frac{\text{Executed tests}}
{\text{Total planned tests in scope}}
\times 100\%
\]

Blocked or unrun tests stay out of the numerator. Define explicitly whether configuration-skipped tests stay in the denominator.

### 4.3. Pass rate

\[
Pass\ Rate =
\frac{\text{PASS tests}}
{\text{Executed tests}}
\times 100\%
\]

Pass rate does not measure requirement coverage. A suite with 10 tests for 100 requirements can hit a 100% pass rate with very low coverage.

### 4.4. Risk coverage

You can report how many high-priority risks have test measures and evidence:

\[
High\ Risk\ Coverage =
\frac{\text{High risks with suitable executed tests}}
{\text{Total high risks in baseline}}
\times 100\%
\]

If a test ran and failed, the risk was tested yet not successfully controlled. Therefore also report counts of high risks with PASS, FAIL, BLOCKED, and no tests.

### 4.5. Do not combine non-equivalent ratios

Requirements coverage, executed coverage, pass rate, and code coverage use different denominators. On dashboards, label each metric in full with a brief definition.

## 5. Coverage by requirement and acceptance criteria

A requirement typically spans multiple criteria. One test linked to a requirement does not mean every criterion is covered.

### 5.1. Decomposing requirements

Example requirement ENR-01:

"An eligible learner can enroll in an open course with available seats."

Criteria:

- AC-01: account is active.
- AC-02: role is learner.
- AC-03: enrolling in an open course.
- AC-04: course has at least one remaining seat.
- AC-05: enrollment persists with the right state.
- AC-06: no duplicate enrollment created.
- AC-07: confirmation event fires only upon successful enrollment.

If tests check only API status 200, criteria for state, duplicates, and events remain unverified.

### 5.2. Traceability matrix

| Requirement / AC | Test ID | Technique | Status | Evidence |
|---|---|---|---|---|
| AC-01 | ENR-001, ENR-002 | Equivalence | PASS | Report run 42 |
| AC-02 | ENR-003 | Decision table | PASS | Report run 42 |
| AC-03 | ENR-004, ENR-005 | State/negative | PASS | Report run 42 |
| AC-04 | ENR-006, ENR-007 | Boundary | PASS | Report run 42 |
| AC-05 | ENR-008 | State verification | PASS | DB assertion |
| AC-06 | ENR-009 | Duplicate request | BLOCKED | DB test environment unavailable |
| AC-07 | ENR-010 | Event assertion | Not designed | Event test harness lacking |

The matrix shows considerable evidence while highlighting AC-06 and AC-07 as open gaps. Never report ENR-01 overall as "covered" without annotation.

### 5.3. Bidirectional traceability

Forward traceability:

- Requirements lead to acceptance criteria.
- Criteria lead to tests.
- Tests lead to runs and evidence.

Backward traceability:

- Tests must have an origin or rationale for existing.
- Evidence must specify test and version.
- Defects must link to related tests, requirements, or risks.

Bidirectional traceability reveals untested requirements and tests lacking clear origins or goals.

## 6. Coverage by test design technique

A requirement can be tested via multiple techniques. Review which data classes and rules are covered.

### 6.1. Equivalence partitioning

List equivalence partitions and identify which have test representatives:

- Valid partitions.
- Invalid partitions.
- Special partitions like empty, null, or undefined.

Gaps can be an unrepresented partition or a representative that fails to distinguish behavior.

### 6.2. Boundary value analysis

For a 20 MB file size limit, check:

- Below limit.
- At limit.
- Above limit.
- Minimum or zero value if meaningful.

A test using a 10 MB file does not prove the 20 MB boundary was tested.

### 6.3. Decision tables

Enumerate conditions and outcomes. Gaps can lie in an untested combination rule, such as a locked account holding an otherwise valid token.

### 6.4. State transitions

Verify states, trigger events, valid transitions, and forbidden transitions. Gaps can be an untried transition, terminal state, or repeated-event behavior.

### 6.5. Risk-based testing

Coverage by risk goes beyond counting tests. Determine:

- Which risks have tests.
- Whether tests establish the actual risky condition.
- Whether oracles detect the consequence.
- Whether tests ran in a representative environment.
- Whether evidence remains valid for the current version.

### 6.6. No single technique replaces all others

A boundary test may miss state transitions. A state transition test may miss data partitions. Reports should reveal gaps by technique whenever those techniques belong to the agreed strategy.

## 7. Coverage by code structure

Code coverage helps detect unexecuted code, provided its scope is interpreted accurately.

### 7.1. Common levels

- Statement coverage: statements executed.
- Branch coverage: decision branches traversed.
- Condition coverage: sub-conditions evaluated to true and false per tool definition.
- Function coverage: functions invoked.
- Path coverage: paths executed; path counts can explode or become infinite with loops.

### 7.2. Code coverage gaps

Examples:

- An unexecuted timeout handler branch.
- An unreached fallback branch for unknown enums.
- A handler triggered only on queue failure.
- Cleanup logic executed only on cancellation.

Relate these gaps to requirements and risks. Unexecuted lines may be dead code, or they may be critical recovery paths.

### 7.3. Code coverage does not prove accurate assertions

A test can traverse an erroneous branch without checking the result. For instance, calling a billing calculation and checking only that no exception occurred achieves statement coverage while missing wrong totals.

Pair code coverage with oracle quality checks, mutation testing, or assertion reviews as needed.

### 7.4. Reading code coverage by module and risk

Look beyond one project-wide percentage. Inspect:

- Payment processing modules.
- Authorization and authentication.
- Enrollment and seat management.
- Submission processing.
- Retries, timeouts, and cleanup.

A small high-impact area with low coverage outweighs many low-coverage utility lines.

## 8. Coverage by data, configuration, and environment

Tests may cover a feature yet run on only one dataset or one environment.

### 8.1. Data coverage

Check key data groups:

- Normal and boundary data.
- Empty, null, or missing fields.
- Large payloads and high record counts.
- Unicode, special characters, and regional formats.
- Legacy data from older versions.
- Inconsistent or malformed data if the system must handle it.

### 8.2. Configuration coverage

Document configurations:

- Feature flags enabled/disabled.
- Roles and permissions.
- Tenants or user cohorts.
- Regions and timezones.
- Cache settings.
- Rate limits and timeouts.
- API or schema versions.

A feature may work with a flag on yet break when off. If both settings are supported, verify both or record exclusion rationale.

### 8.3. Platform coverage

Matrix example:

| Platform | Login | Enroll | Submit | Status |
|---|---|---|---|---|
| Supported Browser A | PASS | PASS | PASS | Verified |
| Supported Browser B | PASS | BLOCKED | Not run | Missing upload environment |
| Supported Browser C | Not run | Not run | Not run | Test agent unavailable |
| Mobile viewport | PASS | PASS | Partial | Large files untested |

Never roll an unexecuted platform into PASS merely because another platform passed.

### 8.4. Unrepresentative test environments

If tests run against fake services or scaled-down settings, reports must note limits. Tests may evidence application logic while failing to prove:

- Performance under production load.
- Real database transactions.
- Real TLS or authentication.
- Resilience during zone outages.
- External provider behavior.

## 9. Identifying and categorizing coverage gaps

Gaps should be described concretely rather than writing "insufficient coverage".

### 9.1. Gap categories

| Category | Example |
|---|---|
| Requirement gap | Requirement lacks linked tests |
| Acceptance gap | Requirement has tests yet misses one criterion |
| Design gap | Missing tests for data partitions or state transitions |
| Execution gap | Test designed yet unexecuted |
| Environment gap | Needed environment or device unavailable |
| Evidence gap | Test ran yet reliable outcomes were not captured |
| Oracle gap | Missing expected results or strong assertions |
| Integration gap | Real dependencies or boundaries unverified |
| Data gap | Legacy, large, empty, or malformed data untried |
| Configuration gap | Supported settings untested |
| Non-functional gap | Missing performance, security, or resilience testing |
| Traceability gap | Tests or defects unlinked to origins |

### 9.2. Writing actionable gaps

A good description covers:

- Requirement or risk ID.
- Concrete untested condition.
- Existing evidence.
- Cause of omission.
- Potential consequence.
- Proposed action.
- Owner and due date.

Example:

"ENR-AC-06 lacks evidence preventing duplicate enrollment under concurrent requests. Single-threaded tests PASSED; concurrency tests are BLOCKED because the database environment lacks production-equivalent transaction isolation. Risk is creating two enrollments for the same learner. Must run integration tests against an equivalent database before releasing the enrollment flow; owner: Enrollment team."

### 9.3. Distinguishing gap and defect

- Gap: insufficient testing or evidence.
- Defect: observed behavior failing to meet requirements.
- Risk: probability and consequence of an unwanted event.

A gap can exist with no defect found yet. A defect can emerge inside already covered tests. Never interchange these terms.

## 10. Assessing residual risk

Residual risk is the risk remaining after applied measures. Testing reduces uncertainty but cannot eliminate all risk.

### 10.1. Describing risks

A useful risk description includes:

- Affected asset or objective.
- Possible event.
- Cause or condition.
- Consequence.
- Existing controls.
- Collected evidence.
- Remaining risk.

Example:

"If the database fails mid-enrollment, enrollment and reservation states may diverge, because dual-resource updates have not been tested under failover. Consequence is wrong seat holds or learners blocked from re-enrolling."

### 10.2. Assessing likelihood and impact

Use a qualitative matrix:

| Likelihood | Suggested description |
|---|---|
| Low | Rare under expected operating conditions |
| Medium | Possible under certain real-world conditions |
| High | Likely to occur frequently or easily triggered |

| Impact | Suggested description |
|---|---|
| Low | Minor impact, easy recovery, few users |
| Medium | Disrupts a functional area or needs manual intervention |
| High | Data loss, billing error, permission breach, or widespread outage |

Teams may use numeric scales if policy requires, provided levels are defined without creating false precision.

### 10.3. Detectability

Detectability evaluates whether faults are spotted before harm spreads:

- Are metrics or alerts in place?
- Is there an audit trail?
- Can data be reconciled?
- Is there a rollback or kill switch?
- Will users notice and report errors before major damage?

A high-impact defect that is easily detected and recovered carries a different risk profile from a silent bug corrupting data over months.

### 10.4. Inherent risk and residual risk

- Inherent risk: risk before controls are applied.
- Residual risk: risk remaining after controls and effectiveness evaluation.

Do not automatically lower risk levels simply because more tests were written. Verify whether tests are executable, hold sound oracles, run in representative environments, and yield credible evidence.

### 10.5. Assessment examples

| Risk | Controls/evidence | Remaining gap | Residual risk level |
|---|---|---|---|
| Duplicate enrollment on concurrent requests | Unit tests and single-thread tests PASS | Missing concurrency integration test on real DB | High until verified |
| Slow search under high load | Load test at 100 users | Release target is 300 users | Medium/High depending on expected load |
| Learners reading others' submissions | API authorization tests PASS | Not all file-download endpoints checked | High if endpoints unverified |
| Lost submission after failover | Latest backup and restore test | Failure scenario right after save confirmation untested | Assess against RPO |

Risk ratings need owner confirmation per organizational policy. This table shows presentation format, not default quantitative judgments.

## 11. Addressing gaps and risks

Not every gap needs the same response. Pick actions based on cause and consequence.

### 11.1. Adding tests

Appropriate when:

- Tests can be built using available data and environments.
- Partitions, boundaries, states, or combinations are missing.
- Side-effect assertions are missing.
- Regression checks are missing.

### 11.2. Adding environments or tooling

Appropriate when:

- Real database or broker is needed.
- Supported devices or browsers are needed.
- Load generators or representative datasets are needed.
- Instrumentation is needed for traces and metrics.

### 11.3. Reducing scope or delaying release

Appropriate when:

- High risks remain uncontrolled.
- Feature can be decoupled from the release.
- Needed evidence cannot be gathered before deadline.
- Disablement or user-gating options exist.

Decisions require product owner and authorized sign-off.

### 11.4. Accepting risk

Risk acceptance does not erase risk. Records must capture:

- Risk description and level.
- Rationale for acceptance.
- Authorized acceptor.
- Scope and expiration.
- Monitoring conditions.
- Re-evaluation triggers.
- Response or rollback plan.

Testers supply evidence and evaluation; risk acceptance authority rests with designated owners per governance process.

### 11.5. Post-release monitoring

When releasing with residual risk:

- Define metrics or alerts to watch.
- Set action thresholds.
- Assign owners and timelines.
- Prepare rollback or feature-kill plans.
- Define when tests must rerun.

Never write "monitor in production" generically without naming signals and responders.

## 12. Traceability matrix from risk to evidence

This matrix links goals, risks, and test outcomes.

| Risk ID | Requirement | Risk scenario | Test ID | Result | Residual risk |
|---|---|---|---|---|---|
| R-ENR-01 | ENR-AC-06 | Concurrent requests create duplicate enrollment | ENR-CONC-01 | BLOCKED | High |
| R-PAY-02 | PAY-AC-04 | Retry after timeout double-charges | PAY-IDEM-03 | PASS | Low, provider-dependent |
| R-SEC-03 | SEC-AC-02 | Learner reads another's submission | SEC-DOC-05 | PASS | Low on tested endpoints |
| R-SUB-04 | SUB-AC-08 | Submission lost after failover | SUB-REC-02 | Not run | Insufficiently evaluated |

### 12.1. One risk can have multiple tests

A concurrency risk may need:

- Logic unit tests.
- Real database integration tests.
- Stress tests.
- Post-burst invariant checks.
- Retry and recovery tests.

Never mark a risk "covered" simply because one test links to it if that test fails to reproduce the risky condition.

### 12.2. One test can mitigate multiple risks

A recovery test can verify data integrity, idempotency, and availability. Link each objective and assertion individually to avoid overstating coverage.

### 12.3. Evidence must carry identifiers

Record:

- Test run ID.
- Application version.
- Requirement baseline.
- Environment and configuration.
- Execution timestamp.
- Outcomes and artifacts.
- Linked defects or waivers.

A dashboard screenshot lacking timestamp, version, or metric source may fail to prove results belong to the evaluated release.

## 13. Presenting gaps via dashboards and reports

Dashboards should guide readers toward decisions required. Avoid showing only a green percentage ring.

### 13.1. Overview section

Include:

- Requirements in baseline.
- Requirements with linked tests.
- Requirements with executed tests.
- Requirements with PASS evidence.
- Requirements with incomplete coverage.
- Count of FAIL, BLOCKED, and NOT RUN tests.
- High risks lacking strong evidence.

### 13.2. Breakdown by risk level

Example:

| Risk level | Total | With PASS evidence | FAIL | BLOCKED/Not run |
|---|---:|---:|---:|---:|
| High | 8 | 5 | 1 | 2 |
| Medium | 12 | 9 | 1 | 2 |
| Low | 20 | 16 | 0 | 4 |

This table reveals vital gaps far better than an overall pass rate. Figures must come from real cycle data; never treat illustrative numbers as live reporting.

### 13.3. Actionable gap list

Each gap should specify:

| Field | Content |
|---|---|
| Gap ID | Unique code |
| Requirement/Risk ID | Linked source |
| Gap description | Unverified condition |
| Evidence | Current tests and results |
| Reason | Why untested |
| Impact | Consequence if buggy |
| Likelihood | Assessed occurrence likelihood |
| Residual level | Residual risk rating |
| Action | Add test, provision environment, reduce scope, or accept |
| Owner | Accountable person/team |
| Due date | Target date |
| Decision | Decision status |

### 13.4. Never use colors in place of explanations

Green, yellow, or red aid quick scanning yet require labels and definitions. Readers must understand why an item is red and what action is required.

## 14. Example coverage report for a learning platform release

Suppose the release baseline holds:

- 20 functional requirements.
- 5 non-functional requirements.
- 8 high-priority risks.

Illustrative outcomes:

| Group | Total | With tests | Executed | PASS | Main gap |
|---|---:|---:|---:|---:|---|
| Functional | 20 | 19 | 18 | 17 | One requirement lacks tests; one test unrun |
| Non-functional | 5 | 4 | 3 | 2 | Missing recovery and peak-load testing |
| High risk | 8 | 7 | 6 | 5 | One concurrency risk blocked; one risk lacks tests |

Do not sum rows into one aggregate percentage because requirements and risks overlap. One functional requirement can link to multiple risks.

### 14.1. Executive summary

"Most core functional flows have tests and executed. However, two notable gaps remain in this release: concurrency atomicity for enrollment is unverified on a real database; submission recovery after failover lacks results on the current version. Single-threaded enrollment and submission tests PASSED, yet do not replace evidence for those two scenarios. Recommend completing concurrency integration and recovery tests before broader rollout. If unachievable, owners must decide on scoped rollout, monitoring controls, and written risk acceptance."

### 14.2. Detailed gaps

**GAP-ENR-01 — Concurrent enrollment**

- Source: ENR-AC-06, R-ENR-01.
- Covered: unit tests and single-thread tests PASS.
- Missing: two concurrent requests competing for seats on a real database.
- Reason: current integration environment lacks matching transaction settings.
- Impact: potential capacity overflow or duplicate enrollments.
- Action: provision equivalent test database and execute concurrency tests.
- Owner: Enrollment team.

**GAP-SUB-02 — Submission recovery**

- Source: SUB-AC-08, R-SUB-04.
- Covered: normal-operation upload and readback tests PASS.
- Missing: failover test right after storage confirmation.
- Reason: representative recovery environment unavailable.
- Impact: potential loss of confirmed submissions or inconsistent state.
- Action: run recovery test, reconcile hashes and audit trails.
- Owner: Storage/Operations team.

### 14.3. Decisions

Gap statuses can be:

- Open: requires handling before decision milestone.
- Mitigated: risk mitigation applied, awaiting evidence.
- Accepted: owner accepts risk within defined scope and timeframe.
- Deferred: moved to later milestone with owner and deadline.
- Closed: criteria met with evidence or scope updated with approval.

Never move a gap to Closed simply because a ticket was filed or test written; require evidence satisfying exit criteria.

## 15. Expressing limits of evidence

Report language must separate what is known, what is unknown, and what is inferred.

### 15.1. Appropriate phrasing

- "Verified sequential enrollment flow across 500 datasets in staging."
- "No evidence exists yet for two concurrent requests competing for seats on a production-equivalent database."
- "API authorization tests PASSED for submission downloads; export endpoints remain untested."
- "Zero errors observed across 10,000 stress iterations under the recorded configuration."
- "Risk of submission loss after failover remains insufficiently evaluated."

### 15.2. Avoiding overstated conclusions

Avoid writing:

- "System is 100% secure."
- "Zero defects remain."
- "100% quality."
- "Data loss is impossible."
- "Concurrency fully tested" after running a single schedule.
- "Security PASSED" merely because scanners raised no alerts.

Instead, state scope, method, evidence, and limits.

### 15.3. Distinguishing "not detected" from "does not exist"

"No defects detected within test scope" is an evidence-based conclusion. "Zero defects exist" is an absolute claim generally unprovable via finite tests.

## 16. When to add tests vs. accept risk

Decisions depend on risk level, testing cost, and mitigation options.

### 16.1. Prioritize adding tests when

- Potential consequences are severe.
- Bugs can impact data, money, or access control.
- Representative test conditions can be built.
- New tests could alter release decisions.
- Gaps involve mandatory requirements or external commitments.

### 16.2. Consider accepting risk when

- Risk is well understood and clearly assessed.
- Mitigations or scope limits exist.
- Authorized owner signs off.
- Deadlines, monitoring, and response plans exist.
- No mandatory policy or non-waivable rule is violated.

### 16.3. Never relabel a blocker as risk acceptance

If tests cannot run due to missing environments, it remains a gap. Only when an authorized owner formally accepts the resulting risk does the record carry `accepted risk` status. Document decision and accountable owner.

## 17. Maintaining coverage and traceability across changes

Coverage is not a one-off pre-release report. It shifts as requirements, tests, code, data, or platforms evolve.

### 17.1. When requirements change

- Identify affected tests.
- Check whether expected results stay valid.
- Flag stale requirement links.
- Add or retire tests with rationale.
- Update baselines and coverage reports.

### 17.2. When tests are deleted or disabled

Record rationale:

- Proven duplicate.
- Behavior removed.
- Replaced by a stronger test.
- Unstable test needing repair.

Never delete failing or flaky tests merely to raise pass rates.

### 17.3. When supported environments change

When adding new browsers, devices, regions, or API versions, update configuration coverage matrices. When dropping support, record the decision and effective date.

### 17.4. Automated traceability checks

Tools can detect:

- Requirements without linked tests.
- Tests without origins.
- Defects unlinked to requirements or tests.
- Deleted tests still referenced.
- Tests unrun in current baseline.
- High risks lacking tests or controls.

Automation spots missing links, while accountable reviewers still verify link quality and meaning.

## 18. Coverage gap and residual risk report template

~~~text
RELEASE / BUILD:
BASELINE VERSION:
TEST ENVIRONMENT:
REPORT DATE:
SCOPE:
OUT OF SCOPE (with approval):

1. COVERAGE SUMMARY
- Requirements in baseline:
- Requirements with linked tests:
- Requirements with executed tests:
- Requirements with passing evidence:
- Tests passed / failed / blocked / not run:
- High risks with passing evidence:
- Coverage definitions and denominators:

2. IMPORTANT GAPS
- Gap ID:
- Requirement / Risk ID:
- Missing condition:
- Existing evidence:
- Reason:
- Potential impact:
- Proposed action:
- Owner:
- Due date:

3. RESIDUAL RISKS
- Risk ID:
- Scenario and cause:
- Existing controls:
- Evidence:
- Likelihood:
- Impact:
- Detectability:
- Residual level:
- Mitigation / monitoring:
- Decision owner:
- Acceptance expiry or review date:

4. RELEASE DECISION
- Open blockers:
- Accepted risks:
- Conditions for release:
- Rollback / containment:
- Decision and approver:

5. LIMITATIONS
- Unverified versions / platforms:
- Unrepresentative environments:
- Data or workload limitations:
- Tests not executed:
- Assumptions:
~~~

This is a reference layout. Adapt fields to organizational governance while keeping scope definitions, evidence, gaps, and decisions intact.

## 19. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Reporting a single coverage percentage | Masks denominators and coverage types | Separate requirements, execution, pass, risk, and code coverage |
| Treating linked tests as PASSED | Confuses design with execution evidence | Report designed, executed, and passed separately |
| Counting blocked as covered | Hides missing evidence | Keep blocked status and state cause |
| Dropping hard-to-test items from denominator | Inflates coverage | Exclude only with justified scope approvals |
| Skipping acceptance criteria breakdown | Superficial test masks whole requirement | Trace down to each criterion |
| Looking only at code coverage | Misses assertions and business behavior | Pair with requirement/risk coverage |
| Calling gaps defects | Confuses missing evidence with observed bugs | Separate gap, defect, and risk |
| Calling risks with tests resolved | Tests may be unrun or weak | Assess oracles, environments, and results |
| Accepting risk without owners | Nobody tracks follow-up | Record approver, owner, and expiration |
| Writing only "monitor after release" | No clear signals or actions | Define metrics, thresholds, and runbooks |
| Closing gaps upon ticket creation | No completion proof | Close only when criteria are met or scope approved |
| Not storing baselines and versions | Metrics become incomparable | Tie reports to releases and requirement baselines |

## 20. Workflow for presenting coverage gaps and residual risk

1. Lock baseline, release, and evaluation scope.
2. Define each coverage type and denominator.
3. Gather requirement, acceptance criteria, risk, test, and evidence links.
4. Classify statuses of every test and criterion.
5. Identify gaps across requirements, techniques, execution, environment, data, and oracles.
6. Verify evidence quality, not merely test existence.
7. Assess likelihood, impact, and detectability for residual risks.
8. Propose adding tests, environments, scope cuts, mitigations, or acceptance.
9. Assign owners, deadlines, and monitoring conditions.
10. Present overview alongside an actionable gap list.
11. State limits, assumptions, and unverified areas clearly.
12. Archive decisions and update as baselines or products change.

## 21. Report review checklist

- [ ] Report baseline and scope have clear versions.
- [ ] Denominators for every coverage percentage are defined.
- [ ] Requirements, execution, pass rate, and code coverage are separated.
- [ ] Requirements are decomposed to necessary acceptance criteria.
- [ ] PASS, FAIL, BLOCKED, NOT RUN, PARTIAL, and N/A are distinguished.
- [ ] N/A entries have rationale and proper confirmation.
- [ ] Tests have strong enough assertions and oracles for target behaviors.
- [ ] Key equivalence partitions, boundaries, states, and combinations were considered.
- [ ] Environments, data, and configurations are clearly recorded.
- [ ] High risks link to concrete tests and evidence.
- [ ] Gaps describe untested conditions, causes, and impacts.
- [ ] Defect, gap, and risk are never used interchangeably.
- [ ] Residual risks include likelihood, impact, and detectability per convention.
- [ ] Mitigations have owners and deadlines.
- [ ] Accepted risks have approvers, scope, and review dates.
- [ ] Post-release monitoring includes metrics and thresholds.
- [ ] Reports make no absolute claims exceeding evidence.
- [ ] Tests, requirements, risks, and evidence have bidirectional links.
- [ ] Baseline or denominator changes are recorded.
- [ ] Release decision and accompanying conditions/limits are present.

## Conclusion

Presenting coverage gaps and residual risk requires far more than one percentage. Define baselines, coverage types, and denominators; separate designed, executed, PASS, FAIL, and BLOCKED tests; and trace each requirement and risk to concrete evidence. Every gap must describe the untested condition, reason, impact, and action. Residual risk needs assessment, monitoring measures, an owner, and an authorized decision. Honest reporting on limits enables evidence-based release decisions while preventing "no defects found" from turning into an assertion that zero risks remain.
