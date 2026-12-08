# Identifying Unexecuted Regression Scope and Release Residual Risk

## 1. Why Publicly Disclose Unexecuted Regression Scope?

Regression testing confirms that new changes do not break previously working behavior. In practice, not every test case can run for every release. Regression suites can be large, certain environments or devices unavailable, external dependencies constrained, release windows tight, or some checks suited only to periodic schedules. Thus, a report listing only passed test counts and pass rates can obscure unverified areas.

**Unexecuted regression scope** is the set of conditions, test cases, or risk areas within scope that lack valid execution results for the candidate build being released. These items may be unselected, deferred, blocked, unrunnable due to environment issues, or excluded from scope by a justified decision. Those statuses are not identical and must never be lumped into "passed".

**Residual risk** is the risk remaining after controls and testing activities have been performed. Risk may remain because part of regression did not run, tests lack detection power, evidence is incomplete, environments differ from production, known defects remain unfixed, or an exception was approved.

Within **VALIDATION_TESTING_STRATEGY**, the goal is not forcing every test to run in every release. The goal is enabling decision-makers to know precisely what was verified, what was not verified, potential consequences, which mitigations remain active, and who holds authority to accept risk. A release may still be considered with some tests unexecuted, provided the decision rests on transparent information and agreed acceptance thresholds.

## 2. Distinguishing Test Statuses

Before quantifying unexecuted scope, standardize statuses for every test case and regression condition. If teams use differing statuses, aggregated reports lose trustworthiness.

| Status | Meaning | Interpretation during release evaluation |
|---|---|---|
| Passed | Test ran on specified version and conditions; output matched expected result | Provides verification evidence within test scope |
| Failed | Test ran and output failed to match expected result | Needs investigation, impact assessment, and risk-based resolution |
| Blocked | Unable to execute or conclude due to obstacles like environment, permissions, data, or dependencies | No evidence yet; must state cause and action |
| Not run | Planned or in-scope yet not yet executed | Unverified; must never count as passed |
| Deferred | Intentionally postponed to another time or test cycle | Needs rationale, owner, due date, and interim risk |
| Not applicable | Does not apply to this version or change, with clear justification | Exclude from denominator only after confirming scope and rationale |
| Skipped | Runner or executor bypassed test per condition or directive | Must record cause; not equivalent to not applicable by default |
| Inconclusive | Executed yet evidence is insufficient to conclude, e.g., erratic output or invalid data | Cannot count as passed; must re-run or add evidence |
| Quarantined | Temporarily isolated due to instability or known issue | Coverage risk reduced; must have owner and restoration plan |

A test blocked by environment issues differs from one unselected due to time. A not-applicable test differs from one skipped by pipeline config. Reports must preserve these distinctions so teams address root causes properly.

### 2.1. Never Use Pass Rate to Mask Unexecuted Scope

Suppose 200 tests are in regression scope: 170 passed, 5 failed, 10 blocked, and 15 not run. Calculating only across the 175 tests with passed/failed results yields a 97.1% pass rate. That figure does not mean 97.1% of total scope was verified. Out of 200 tests, only 85% produced passing outcomes; 12.5% were unexecuted or blocked, and 2.5% failed.

Reports must present counts by status, applicable scope, and test criticality together. One unexecuted security or payment test can matter far more than dozens of passing low-risk UI tests.

## 3. Determining the Regression Scope Under Review

### 3.1. Starting from Release Changes

Collect all changes in the release candidate: source code, libraries, configuration, schemas, data, infrastructure, feature flags, permissions, endpoints, and dependencies. Do not inspect only modified filenames. A change in a shared library or gateway config can affect multiple services even if business code stayed untouched.

Inputs should include:

- Commit, build ID, tag, or release candidate version.
- List of pull requests, issues, and configuration changes.
- Upgraded dependencies and container images.
- Data migrations and schema changes.
- Toggled or modified feature flags.
- API, event, contract, and integration changes.
- Fixed bugs, open bugs, and approved exceptions.
- Environmental or infrastructure changes that could alter behavior.

Without pinpointing the exact version under evaluation, regression results may belong to a different build and fail to support the current release decision.

### 3.2. Linking Changes to Components and Journeys

For each change, identify directly impacted components, indirect dependencies, and business journeys that could be affected. Use architecture diagrams, dependency graphs, code ownership, API catalogs, contracts, usage logs, and incident records.

For example, changing an authentication library can impact login, token refresh, API authorization, background jobs, and partner integrations. Running only login-screen tests leaves other consumers uncovered.

### 3.3. Selecting Tests by Impact and Risk

From the impact map, list relevant tests and prioritize by:

- Severity if behavior breaks.
- Likelihood the change impacts the behavior.
- Dependency depth and consumer count.
- Usage frequency and business value.
- Defect history in that area.
- Post-release defect detectability.
- Rollback or recovery capability.
- Security, legal, safety, or contractual obligations.

Risk-based regression testing can reduce tests run per commit, yet must never drop critical tests solely because of long runtimes. Long tests can sit in pre-release pipelines, run on schedule, or use dedicated environments; their status must still appear in the release decision.

### 3.4. Distinguishing Mandatory Scope from Extended Scope

Teams should pre-define:

- **Mandatory:** failing or missing tests block release per policy.
- **Conditional:** acceptable to skip if substitute evidence, owner, and proper approval exist.
- **Extended:** raises confidence or checks rare risks; run cadence may differ yet still requires tracking.
- **Not applicable:** grounded evidence shows conditions do not exist or changes do not affect that scope.

Never demote a mandatory test to extended solely because pipelines are slow. Reclassification must be reviewed against risk and quality policy.

## 4. Finding and Recording Unexecuted Regression Scope

### 4.1. Reconciling the Test Catalog Against Run Results

Reconcile the in-scope release test catalog against execution reports for the exact build. Every test needs a stable ID and clear status. Tests absent from reports must never be assumed passed.

Verification workflow:

1. Lock the build or release candidate under evaluation.
2. Identify the baseline regression suite and mandatory tests.
3. Update the test list per changes and impact analysis.
4. Gather results from all relevant pipelines, environments, and manual runs.
5. Match results by test ID, version, environment, and timestamp.
6. List tests lacking valid outcomes, blocked, inconclusive, quarantined, and excluded tests.
7. Check for duplicates, tests executed on old builds, or expired results.

If a test ran on a build before the final change, that result does not automatically apply to the new release candidate. Evaluate whether subsequent changes affect the test or its dependencies.

### 4.2. Categorizing Reasons for Non-Execution

| Cause category | Examples | Required details |
|---|---|---|
| Time constraints | Release window too short for long suites | Missing duration, priority, and next run time |
| Environment | Staging unavailable or device unreachable | Environment ID, incident, owner, and recovery plan |
| Data | Unable to generate representative data or data locked | Missing data conditions and supplementation plan |
| External dependencies | Partner sandbox down or rate-limited | Dependency scope, substitute evidence, and limits |
| Infrastructure/runner | CI agent out of resources or pipeline canceled | Run ID, logs, cause, and rerun feasibility |
| Unstable tests | Quarantined due to flakiness | Failure history, lost risk coverage, and owner |
| Scope change | Excluded because feature left release | Justification, reviewer, and change link |
| Missing permissions or hardware | Lacking required role, certificate, or device | Unverified scope and alternative plan |
| Deferral decision | Deliberately moved to next cycle | Rationale, approver, deadline, and mitigations |

A technical cause is not itself a reason to accept risk. For example, "sandbox down" explains why a test did not run, not whether releasing is safe. Assess impact and substitute evidence.

### 4.3. Distinguishing Unexecuted from Not Applicable

Mark `not applicable` only when evidence proves conditions do not exist in the release or requirements are no longer active. For example, tests for an officially deprecated device may be not applicable once product scope and compatibility policies confirm it.

Never mark `not applicable` simply because a test is hard to run, rarely used, or lacks an owner. Those cases remain gaps or exclusion decisions requiring documentation.

### 4.4. Recording Lost Coverage

For each unexecuted test group, specify:

- Related requirements, risks, and components.
- Unverified behaviors or conditions.
- Priority level and consequences if bugs exist.
- Reason tests did not run.
- Substitute evidence if available.
- Interim mitigation measures.
- Owner and next resolution milestone.

Do not merely list test IDs. Decision-makers must understand what those tests protect and which product parts lack evidence.

## 5. Assessing Release Residual Risk

### 5.1. From Test Gaps to Risk Statements

Not every unexecuted test creates equal risk. Specify the potential failure event, cause, consequence, and detectability. Example:

> Because migration tests did not run against data with long history, the migration could corrupt certain legacy records, causing inaccurate balance reports post-release.

This statement is clearer than "missing migration tests" because it states what remains unverified and the potential consequence.

### 5.2. Assessment Dimensions

Evaluate residual risk across appropriate dimensions:

- **Impact:** effect on users, money, data, security, operations, and compliance.
- **Likelihood:** probability of defect occurrence given change, complexity, history, and operating conditions.
- **Exposure:** count of users, tenants, transactions, services, or regions potentially affected.
- **Detectability:** will metrics, alerts, reconciliations, or user feedback catch the bug early?
- **Recoverability:** can you roll back, disable features, repair data, or compensate transactions safely?
- **Duration of exposure:** how long could a bug persist before detection and remediation?
- **Uncertainty:** how much evidence is missing and which assumptions remain unverified?

No single arithmetic formula fits every product. If using probability/impact matrices, define scales and interpretation rules. For security, safety, data, or legal risks, apply domain thresholds and mandatory organizational policies.

### 5.3. Inherent Risk vs. Residual Risk

**Inherent risk** is the risk level before accounting for controls. **Residual risk** is the risk remaining after considering tests, controls, monitoring, and mitigations.

For example, a change in refund flows carries high inherent risk of mis-refunds. Contract tests, API tests, data reconciliation, amount caps, and post-release monitoring reduce risk. Yet if concurrent load tests did not run and balance-contention evidence is missing, residual risk must still be recorded.

Never treat a designed-yet-unexecuted control as effective. A test case sitting in a repository unrun does not reduce release candidate risk.

### 5.4. Assessing Evidence Reliability

Residual risk depends on evidence quality. Check:

- Did tests run on the exact build and configuration?
- Is data representative of critical conditions?
- Is the environment faithful to the target environment?
- Do tests have accurate, deep-enough assertions?
- Are results stable across runs?
- Are artifacts traceable and supportive of investigation?
- Are any dependencies or gaps unrecorded?

If tests passed in an environment missing a critical dependency, bound conclusions to what was verified. Never use a `passed` label to imply all production conditions were checked.

## 6. Mitigations When Regression Cannot Run

When part of regression did not run, teams may consider alternatives or mitigations. Measures must suit the risk and document limits clearly.

### 6.1. Verification at Another Layer

If E2E tests are blocked, API, component, or contract tests may verify part of the behavior. However, lower-layer tests do not automatically substitute for full end-to-end evidence. Clearly state remaining risks like networking, configuration, browsers, or multi-service coordination.

### 6.2. Code and Configuration Reviews

Code reviews, static analysis, schema diffs, dependency scans, or migration inspections add supplemental evidence. These activities catch certain flaws yet do not prove runtime behavior without execution.

### 6.3. Canaries, Feature Flags, and Scope Limits

Deploy to a small cohort, internal tenants, or capped traffic percentage; roll out feature flags gradually; cap transaction counts or data scope. Define clear indicators and automatic or authorized halt criteria.

Canaries do not replace pre-release testing for severe-consequence risks. They limit exposure and collect operational evidence.

### 6.4. Enhanced Monitoring and Reconciliation

Add metrics, logs, traces, alerts, and data reconciliations for untested areas. For example, if payment regression was incomplete, heighten monitoring of failed transactions, duplicate transactions, amount mismatches, and confirmation latency. Assign on-call responders or response runbooks when metrics breach thresholds.

### 6.5. Preserving Rollback or Forward-Fix Capability

Establish rollback triggers, kill-switch feature flags, version compatibility, and data recovery procedures. If migrations are irreversible, prepare forward-fix plans, backups, reconciliations, or compensating actions. Test recovery plans appropriately before relying on them.

### 6.6. Delaying Release or Reducing Scope

If residual risk exceeds thresholds, appropriate choices include waiting for environments, re-running tests, disabling features, deferring part of functionality, or splitting releases into batches. Never use post-release monitoring to legitimize a risk the organization cannot detect or recover from.

## 7. Workflow for Assessing Unexecuted Scope and Release Risk

### Step 1: Lock the Release Candidate

Record build ID, commit, configuration, schema, and accompanying components. If the build changes after aggregating results, re-evaluate evidence validity.

### Step 2: Define Baseline and Regression Scope

Select standard suites, mandatory tests, risk-based tests, and additions from impact analysis. Document inclusion and exclusion criteria.

### Step 3: Collect Results

Aggregate automated and manual reports from the exact build. Standardize test IDs, environments, statuses, and artifacts. Never merge results across versions without equivalence justification.

### Step 4: Compile Gap List

List `not run`, `blocked`, `deferred`, `inconclusive`, `quarantined`, and `skipped` tests. Determine reasons, scope, and lost coverage. Review tests marked `not applicable`.

### Step 5: Link to Risks

For each gap, record requirements, components, journeys, risks, impact, and detectability. Group tests protecting a common risk when helpful while retaining links to individual tests.

### Step 6: Evaluate Substitute Evidence and Mitigations

Determine whether tests at other layers, reviews, config checks, canaries, monitoring, or recovery plans reduce risk. Distinguish executed measures from proposed ones.

### Step 7: Determine Residual Risk Level

Assess impact, likelihood, exposure, detectability, recoverability, and uncertainty. Identify risks exceeding thresholds or needing exception approval.

### Step 8: Decide and Record

Authorized decision-makers choose release, conditional release, scope reduction, or delay. Record rationale, accepted risks, owners, post-release actions, and deadlines. Never leave decisions solely in untraceable meetings or chat messages.

### Step 9: Post-Release Follow-Up

Monitor defined indicators, execute missing tests once conditions permit, close exceptions, and update risk records. If abnormal signals emerge, trigger incident workflows and execute agreed measures.

## 8. Release Decision Matrix

This matrix is an example for organizations to tailor to quality policies:

| Evidence / risk state | Typically suitable decision | Conditions |
|---|---|---|
| Mandatory tests pass, no open severe bugs, residual risk within threshold | Can release | Evidence belongs to exact build with needed monitoring |
| Some extended tests unrun, unrelated to changes per impact assessment | Can release per policy | Rationale and limits documented; mandatory requirements unaffected |
| Critical test blocked yet strong substitute evidence exists | Consider conditional release | Owners and authorized approver confirm residual risk |
| Mandatory test unrun with no substitute evidence | Typically delay release | Run the test or reduce functional scope |
| Critical test failed or unresolved severe bug found | Block release per policy | Reconsider only after full remediation and verification |
| Security, data, safety, or compliance risk exceeds threshold | Do not release without valid decision | Follow domain processes and mandatory authority |
| Inconclusive results or build changed post-test | Insufficient evidence | Re-run or reassess evidence applicability |

The matrix does not supersede release policies. Mandatory contractual, legal, safety, or security requirements may not be waivable by standard management decisions.

## 9. Risk Acceptance and Exception Management

### 9.1. Contents of an Exception

A release exception requires:

- Exception ID and related release candidate.
- Unexecuted tests or conditions.
- Rationale and evidence confirming the cause.
- Affected requirements, components, users, and risks.
- Residual risk level and unverified assumptions.
- Mitigations before, during, and after release.
- Risk owner and authorized approver.
- Expiration date, invalidation conditions, and mandatory post-release actions.
- Criteria triggering halt, rollback, or incident.

### 9.2. Who Holds Approval Authority?

Technical owners can explain scope and evidence; product owners can assess business impact; security, privacy, compliance, or safety owners may hold domain decision authority per policy. Release authority or the ultimate accountable person decides within their mandate.

Test executors should not unilaterally accept risks beyond their authority. Development teams likewise cannot self-waive mandatory requirements owned by other departments.

### 9.3. Exceptions Must Have Expiration Dates

Never allow exceptions to persist indefinitely. Record an expiration date or invalidating event—such as a new build, scope change, related defect discovery, or end of support window. If tests are deferred to the next cycle, create a work item with an owner and firm due date.

### 9.4. Never Turn Approval into Passing Evidence

Risk acceptance merely records that an authorized person agreed to release under stated conditions. It does not turn unrun tests into passed, erase coverage gaps, or prove risk has been eliminated.

## 10. Regression and Residual Risk Reporting

### 10.1. Minimum Report Contents

A release-decision report should contain:

| Information group | Content |
|---|---|
| Release identity | Release candidate, build ID, commit, timestamp, and configuration |
| Scope | Regression suite, changes, and evaluated components |
| Execution summary | Test counts by passed, failed, blocked, not run, deferred, inconclusive, skipped, and not applicable |
| Mandatory checks | Status of each mandatory check and blocking criteria |
| Untested areas | Unverified areas, requirements, journeys, or risks |
| Reasons | Causes of non-execution and related evidence |
| Residual risks | Risk description, impact, likelihood, exposure, and detectability |
| Mitigations | Substitute evidence, monitoring, canary, rollback, or scope limits |
| Exceptions | Exception IDs, approvers, deadlines, and conditions |
| Decision | Release, conditional release, scope reduction, or delay |
| Follow-up | Owners, actions, due dates, and closure criteria |

### 10.2. Presenting Numbers Properly

Report both absolute counts and percentages. Specify which test set forms the denominator, how `not applicable` tests are handled, and the data cutoff timestamp. Separate:

- Execution rate: tests with valid run outcomes over total applicable tests.
- Pass rate: passed tests over executed tests with conclusive outcomes, alongside failed and inconclusive counts.
- Unrun/blocked rate: `not run`, `deferred`, or `blocked` tests over total applicable tests.
- Risk coverage: high risks with current evidence vs. unverified risks.

Never collapse distinct statuses into one "coverage" percentage if it loses information. Never leave `not applicable` tests in the denominator as if unrun; simultaneously retain exclusion rationale for review.

### 10.3. Decision-Maker Summary

The summary must briefly answer:

1. Which build is under evaluation?
2. Which mandatory checks passed, failed, or lack outcomes?
3. Which risk areas remain unverified?
4. Which mitigations have supporting evidence?
5. Which residual risks require acceptance?
6. Is the recommendation release, conditional release, scope reduction, or delay?

Never output just green/yellow/red without rationale. Decision-makers must see the basis and limits of conclusions.

## 11. Practical Examples

### Example A: Releasing a Payment Service Without Load Tests

A release candidate modifies fee calculation and updates the transaction-processing library. Unit, API, and contract tests pass. Concurrent load testing did not run because the performance cluster is under maintenance.

Impact analysis shows the change sits on the concurrent transaction path. Residual risk is update contention or degradation under high concurrency. The team logs load tests as `blocked`, not `not applicable`. Substitute evidence includes limited-thread component tests and concurrency code reviews; these do not prove peak load.

Release authority considers throttling initial traffic, enabling a canary on a fraction of transactions, tracking error rates, latency, and duplicate transactions, while enforcing clear halt thresholds. If payment risk exceeds thresholds or policy mandates load tests, release must wait until testing completes.

### Example B: Unexecuted Browser Tests

A UI release modifies a shared component. Chromium tests pass, yet Safari tests are blocked due to unavailable CI devices. The team identifies flows using newer browser APIs and pages with significant Safari traffic.

Safari tests are logged `blocked` and linked to impacted journeys. The team can run manual checks on approved devices or verify API compatibility at another layer, while documenting limits. For conditional release, limit rollout, monitor client errors by browser, and prepare a toggle to disable the change.

### Example C: Migration Untested on Large Historical Data

A release alters column types and customer-ID normalization. The migration ran on small fixtures but not on a synthetic snapshot matching realistic scale and distribution.

Residual risks include excessive migration duration, table locks, data truncation, or stripping leading zeros. The team explicitly notes small fixtures do not represent large historical datasets. Mitigations include dry runs on an approved data copy, timing measurement, checksum/aggregate comparisons, backups, and forward-fix plans.

If data could be lost or unrecoverable, complete verification at appropriate scale before releasing.

### Example D: Test Quarantined Due to Flakiness

An API authorization regression test was quarantined due to intermittent failures. The team does not remove it from reports. They record flaky history, reproduction conditions, unauthorized-access risk, and existing substitute checks.

If another test verifies the same permission at service level yet omits the gateway or token scope, a gap remains. Authorized decision-makers must choose between releasing with mitigations or fixing and re-running the test. Quarantined tests must have an owner and restoration deadline.

### Example E: Test Results from an Old Build

The regression pipeline passed on build A. Later, a commit modifying cache config produced build B, yet the release report still attached build A results. Because cache changes can affect data and state, the team does not treat build A results as automatic evidence for build B.

The team identifies cache-dependent tests, re-runs the relevant set on build B, and records the justification for tests deemed unaffected. Release reports must point to build B.

## 12. Report Template for Unexecuted Regression and Residual Risk

Use this template in release reviews:

~~~yaml
release_assessment:
  release_candidate: "release-4.8.0-rc2"
  build_id: "build-1842"
  commit: "a81f2d"
  assessed_at: "2027-01-18T09:30:00Z"

regression_summary:
  in_scope: 200
  passed: 170
  failed: 5
  blocked: 10
  not_run: 15
  deferred: 0
  inconclusive: 0
  not_applicable: 0

untested_items:
  - test_id: "PERF-PAY-014"
    status: blocked
    reason: "Performance environment unavailable"
    affected_area: "Concurrent payment processing"
    risk_id: "RISK-PAY-008"
    owner: "Payment test lead"
    next_action: "Run load test when dedicated environment is restored"
    due: "2027-01-19"

residual_risks:
  - id: "RR-REL-003"
    statement: "Concurrent requests may expose a race condition."
    impact: high
    likelihood: unknown
    exposure: "Initial rollout traffic"
    detection: "Duplicate-transaction alert and reconciliation"
    mitigation: "Canary rollout with transaction limits"
    owner: "Payment service owner"

decision:
  status: conditional
  approver: "Release authority"
  conditions:
    - "Keep rollout at the agreed traffic limit"
    - "Monitor duplicate transaction and error metrics"
    - "Stop rollout if the agreed threshold is exceeded"
  expiry: "2027-01-19T18:00:00Z"
~~~

This template is illustrative. Metrics and decisions must come from actual results of the exact release candidate. Never use example content as default thresholds or real release approvals.

## 13. Post-Release Monitoring and Closing Gaps

Unexecuted regression scope must convert into trackable work. After release:

- Re-run `blocked` or `deferred` tests once environments and dependencies are ready.
- Confirm quarantined tests have repair plans and restoration into suites.
- Monitor metrics and alerts serving as mitigations.
- Check canary or staged rollouts before expanding traffic.
- Reconcile data, transactions, or states if integrity risks exist.
- Update exception statuses and close them when completion criteria are met.
- Link arising incidents to testing gaps to improve regression suites.

If post-release runs catch defects, immediately assess impact on the live version and decide on rollback, forward-fix, feature kill-switch, or compensation. Never merely update the regression report and consider the issue resolved.

When a test is replaced by another control, formally review and update links. Never leave stale mandatory test lists unexecuted or silently remove tests from suites.

## 14. Common Mistakes

- **Reporting only pass rates:** hides unrun tests, blocked checks, and major risks.
- **Treating not run as not applicable:** turns gaps into seemingly valid exclusions.
- **Lumping blocked, skipped, and deferred together:** loses root-cause and next-action clarity.
- **Using old-build results:** evidence no longer reliably applies to the release candidate.
- **Counting only test totals:** fails to show which requirements and risks are protected.
- **Dropping tests for time without analysis:** risks missing severe-consequence behaviors.
- **Treating existing test code as verified behavior:** unexecuted tests do not lower risk.
- **Using lower-layer tests as complete substitutes:** ignores remaining integration risks.
- **Not assessing environment quality:** passing outcomes may not represent target conditions.
- **Accepting risk without owner or deadline:** exceptions become permanent gaps.
- **Reporting unimplemented mitigations as complete:** creates false confidence.
- **Lacking halt/rollback criteria:** canaries and monitoring cannot contain impact in time.
- **Skipping post-release catch-up runs:** temporary risks never close and evidence stays missing.
- **Marking flaky tests quarantined without tracking:** gradually erodes coverage with no accountability.

## 15. Checklist for Assessing Unexecuted Regression Scope and Release Risk

### Before Aggregating

- [ ] Release candidate, build ID, commit, and configuration are locked.
- [ ] Baseline regression suite and mandatory tests are defined.
- [ ] Code, dependency, schema, data, configuration, and infrastructure changes are reviewed.
- [ ] Impact analysis links changes to components, journeys, and risks.
- [ ] In-scope tests are selected by risk level and policy.

### When Identifying Unexecuted Scope

- [ ] Results are reconciled by exact test ID and build.
- [ ] Passed, failed, blocked, not run, deferred, skipped, inconclusive, quarantined, and not applicable are distinguished.
- [ ] Every unexecuted test has a reason and owner.
- [ ] Not-applicable tests have justification and a reviewer.
- [ ] Lost coverage is linked to requirements, components, and risks.
- [ ] Results from old builds or different environments are evaluated for applicability.

### When Assessing Residual Risk

- [ ] Impact, likelihood, exposure, and detectability are reviewed.
- [ ] Recoverability and uncertainty levels are documented.
- [ ] Substitute evidence is distinguished from unexecuted tests.
- [ ] Implemented mitigations are distinguished from proposals.
- [ ] Threshold-exceeding risks and mandatory requirements are clearly identified.

### Before Release Decision

- [ ] Mandatory tests pass or hold valid policy-compliant exception decisions.
- [ ] Report includes counts by status and clear denominators.
- [ ] Residual risks have owners and appropriately authorized approvers.
- [ ] Exceptions list rationale, conditions, expiration, and next actions.
- [ ] Canary, monitoring, halt, rollback, or forward-fix plans exist where needed.
- [ ] Release, conditional release, scope reduction, or delay recommendation is justified.

### Post-Release

- [ ] Blocked/deferred tests are executed by due dates.
- [ ] Mitigation metrics and alerts are monitored.
- [ ] Exceptions are reviewed and closed once criteria are met.
- [ ] Arising defects are linked to regression gaps.
- [ ] Regression suites and impact mappings are updated.

## Conclusion

Assessing unexecuted regression scope and residual risk is part of the release decision, not merely test statistics. Teams must lock the exact release candidate, reconcile all execution statuses, identify lost coverage, link gaps to risks, and evaluate evidence quality. Substitutes, canaries, monitoring, or rollbacks can reduce risk yet never turn unexecuted tests into passing tests. When exceptions carry clear owners, authority, conditions, and deadlines, decision-makers can release responsibly or delay when evidence is insufficient.
