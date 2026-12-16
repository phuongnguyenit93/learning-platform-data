# Skipped, Blocked, and Long-Quarantined Test Rates

A testing dashboard can show a very high pass rate while a substantial portion of tests are not actually running. Tests bypassed by conditions, blocked by dependencies, never scheduled, or sitting in quarantine too long all erode protection coverage. If these states are lumped into a single number or hidden from reports, the team can mistakenly assume the suite verified everything thoroughly.

In test suite operations, **skipped**, **blocked**, **not run**, and **aging quarantine** must be measured separately. The first three states describe what happens to a planned execution; quarantine is a governance state of a test that can persist across multiple runs. This lesson explains how to define them, calculate rates with clear denominators, track quarantine age, analyze causes, and turn metrics into action.

## 1. Distinguishing Execution States

Before calculating rates, the team must agree on the states of an execution. Every planned execution should have exactly one final outcome in the report, even if the test never began running.

| Status | Meaning | Example |
| --- | --- | --- |
| Passed | Test executed and met expected conditions | Assertion succeeded |
| Failed | Test executed but assertion or behavior did not pass | API returned 500 instead of 200 |
| Skipped | Runner intentionally bypassed the test based on declared conditions or policy | Test only applies to another browser or an unenabled feature |
| Blocked | Test is in scope to run but cannot start/continue due to unmet preconditions or unavailable dependencies | Dependent service failed health check or prerequisite data does not exist |
| Not run | Execution was planned but never ran because the job, shard, or pipeline never reached execution | Workflow was cancelled before tests were dispatched |
| Infra error | Runner or infrastructure failed, preventing evaluation of the test result | Agent disconnected, container was terminated |
| Cancelled | Execution was initiated but aborted by request or policy | Operator cancelled the run to free resources |

Teams may use different status names depending on their framework, but they must map them to a unified reporting model. Specifically:

- **Skipped** means the runner decided to bypass the test and must record a reason.
- **Blocked** means the test needed to run, but a prerequisite prevented execution.
- **Not run** means the planned execution was never dispatched or did not reach execution.
- **Infra error** describes a runner/infrastructure failure and does not automatically prove either the test or the product is broken.

If a test was excluded from test selection by a filter, record it as excluded from scope or not selected—do not silently count it as skipped. If a test was selected but a decorator/condition caused the runner to skip it, that is skipped. This distinction shows whether test scope was selected properly.

## 2. Quarantine Is a Governance State, Not a Test Outcome

A quarantined test may continue running in a separate monitoring lane. In each execution, it can still be passed, failed, skipped, blocked, or hit an infra error. Quarantine only dictates how failures affect quality gates and how the team tracks that test.

Example:

| Test | Governance state | Latest execution outcome | Meaning |
| --- | --- | --- | --- |
| AUTH-014 | Active quarantine | Failed | Test still runs; failure is stored and tracked, without blocking the main gate per policy |
| ORDER-022 | Active quarantine | Passed | One pass observed; not yet enough for automatic reinstatement |
| SEARCH-009 | Required | Blocked | Required test could not run due to a dependency |
| PROFILE-031 | Required | Skipped | Skip condition triggered; verify whether scope is appropriate |

Do not add quarantined tests into the skipped count. If a quarantined test still executes in a monitoring lane, that execution must be counted under its actual outcome. At the same time, dashboards must display the number of currently quarantined tests as a separate governance metric.

## 3. Defining the Denominator Before Calculating Rates

The denominator must reflect the executions truly expected within the report's scope. A straightforward model:

- **Planned executions:** expected executions once test selection and parameter expansion are determined.
- **Started executions:** executions dispatched/started by a runner.
- **Completed executions:** executions ending with a pass or fail result.
- **Skipped executions:** executions intentionally bypassed by the runner.
- **Blocked executions:** executions unable to start or continue due to prerequisites/dependencies.
- **Not-run executions:** planned executions never dispatched.
- **Infra-error executions:** executions failing due to infrastructure, preventing test evaluation.

In quality reporting, each planned execution should be assigned exactly one final state. Do not double-count an execution as both blocked and not run; if a job is blocked before tests are dispatched, classify it as not run or workflow blocked according to published convention. State explicitly whether the measurement unit is test instance, execution, job, or pipeline.

Basic formulas:

~~~text
Skipped rate = skipped executions / planned executions x 100%

Blocked rate = blocked executions / planned executions x 100%

Not-run rate = not-run executions / planned executions x 100%

Infrastructure-error rate = infra-error executions / planned executions x 100%

Execution coverage = started executions / planned executions x 100%

Completion rate = completed executions / planned executions x 100%
~~~

If the goal is to measure the skip rate among tests discovered by the runner, a different denominator can be used, such as collected test instances. In that case, label it clearly as *skip rate among collected tests* and do not compare it directly against rates based on planned executions.

Do not use total test case definitions as the denominator for execution counts when tests are parameterized or run across multiple environments. One definition can expand into many test instances and generate many executions. Standardize the counting unit before aggregating.

### Rule for zero denominators

If there are zero planned executions within a filtered scope, the rate is not 0%; it is **undefined/no data**. Display N/A and explain why there is no sample. Showing 0% when the denominator is zero can mislead readers into thinking tests ran with zero skips or blocks.

## 4. Calculating Skipped Rate and Reviewing Reasons

Skipped rate shows the fraction of planned executions bypassed by the runner due to conditions or policy. This metric must be analyzed alongside skip reasons, test IDs, environments, and code revisions.

Common reasons:

- Test conditions do not match the current browser, OS, or runtime.
- A feature flag or capability is disabled in the environment.
- The test applies only to a specific account type or dataset.
- The test was temporarily marked skip while fixing a defect.
- The test was skipped due to dependency or fixture conditions.
- The test was skipped manually or via suite configuration.

Not every skip is bad. A test can legitimately be skipped when a capability is unsupported in an environment. What needs control is ensuring skips have valid reasons, scopes, and owners; long-skipped tests need review to check whether the condition remains valid or has quietly become a way to bypass the gate.

### Categorizing skips

| Category | Example | Action |
| --- | --- | --- |
| Expected/conditional | Test only runs on browsers supporting WebAuthn | Document condition and ensure that browser is tested in another lane |
| Temporary | Skipped while a defect is being fixed | Link ticket, owner, and expiration date |
| Configuration-driven | Marker or filter excludes tests from the run | Review test selection and report excluded scope |
| Data-dependent | Fixture lacks data needed to run the test | Fix data preparation or specify valid conditions |
| Unknown/manual | Operator skipped a test without a reason | Investigate, require an owner, and remove unexplained skips |

Track skip counts by reason code rather than reading free-text messages alone. Free text can change or be phrased inconsistently; reason codes make dashboard aggregation reliable.

## 5. Calculating Blocked Rate and Analyzing Dependencies

Blocked rate measures executions that could not proceed because prerequisites or dependencies were unmet. This metric reveals where environments, data, dependent services, or preparation workflows are shrinking test coverage.

Common blocked causes:

- Service or database not ready.
- Test data, accounts, tenants, or fixtures not created.
- Required credentials, permissions, or secrets unavailable.
- External dependency rate-limited or unresponsive.
- Migrations or seed data incomplete.
- Test depends on another execution whose result is not yet available.
- Environment locked by another run or lacking resources.

Distinguish product-caused blocks from infrastructure-caused blocks. For instance, if the product rejects an action due to invalid permissions, that may be a failed outcome for a permissions test. If the runner cannot obtain a token to even start the test, that is usually blocked or infra error depending on timing and classification rules.

### Classifying by blocking point

| Blocking point | Evidence to retain | Typical owner |
| --- | --- | --- |
| Environment readiness | Health checks, service status, deployment ID | Environment/platform |
| Test data/fixture | Dataset revision, fixture logs, data creation errors | Test automation/data |
| Authentication/authorization setup | Credential reference, role setup outcome, sanitized permission error | Identity/platform or service owner |
| Dependency/service | Request ID, dependency status, trace, and duration | Service/component owner |
| Resource/runner | Queue, CPU/RAM, disk, agent status | CI/platform |
| Upstream job/gate | Pipeline graph, job outcome, trigger condition | CI/CD owner |

Do not assign every blocked test to test automation. Route the blocking point to the right owner and preserve the link from the execution to its evidence.

## 6. Tracking Long-Quarantined Tests

Quarantine temporarily shields the main gate from unreliable tests, but it creates a risk debt that must be managed. The longer a test stays outside the gate, the higher the chance a related regression slips through unnoticed.

For each quarantined item, store:

- Test ID or list of test IDs.
- Reason and known failure signature.
- Related ticket/defect and original evidence.
- Owner responsible for remediation.
- Quarantine start timestamp.
- Expiration date or mandatory review date.
- Scope of branch, environment, runner, or pipeline.
- Monitoring lane and schedule where execution continues.
- Criteria to reinstate to the required gate.
- Residual risk and compensating controls.

Quarantine should never be indefinite. If it cannot be fixed before the review date, the owner must reassess the cause, risk, progress, and run schedule; any extension requires justification and a new review milestone.

### Quarantine age metrics

For each active quarantine:

~~~text
Quarantine age = current date/time - quarantine created_at
~~~

For closed quarantines:

~~~text
Quarantine duration = restored_at or retired_at - created_at
~~~

Dashboards should display:

- Active quarantine count: number of currently quarantined tests.
- Median/P90 quarantine age: median and 90th percentile age of active items.
- Age buckets: item counts across brackets, e.g., 0–7, 8–14, 15–30, and over 30 days.
- Expired quarantine count: items past their review deadline.
- Ownerless quarantine count: items lacking an assigned owner.
- Time to restore: time from quarantine entry until reinstatement to the gate.
- Quarantine recurrence: number of tests re-quarantined after being restored.

Do not display average age alone. A few very old items can be hidden by many newer items; P90 and age buckets expose the aging tail.

Age thresholds should match release cadence and test risk. Milestones of 7/14/30 days work as a starting reporting breakdown, not a mandatory rule for every organization.

## 7. Measuring Whether Quarantined Tests Still Execute

A test marked quarantined that no longer executes has lost its ability to provide fresh signal. Therefore, measure execution coverage of the monitoring lane.

~~~text
Quarantine execution coverage =
  actual quarantine executions / planned quarantine executions x 100%
~~~

For example, 12 actively quarantined tests scheduled daily across 5 workdays create 60 planned executions. If only 51 valid execution records exist, coverage is 85%. Investigate the 9 missing runs—whether the schedule failed to trigger, filters were wrong, runners were unavailable, or reports were lost.

The definition of a "valid execution" must require records containing test ID, execution ID, timestamp, commit/artifact, and status. A job created without dispatching tests does not count as tests executed. If tests ran but evidence upload failed, the execution still has a result while evidence completeness reflects the gap.

For the quarantine lane, continue tracking:

- First-attempt failure rate.
- Retry rate and count of executions passing after retry.
- Final failure rate.
- Evidence completeness.
- Days since last execution.
- Count of missed lane runs or missing reports.

A single pass does not automatically qualify a test for reinstatement. Multiple runs under representative conditions and confirmation that the root cause is fixed are required.

## 8. Example Rate Calculations for a Test Run

Suppose a test campaign plans 1,000 test executions after parameter expansion and environment selection. The final report shows:

| Status | Executions |
| --- | ---: |
| Passed | 840 |
| Failed | 40 |
| Skipped | 60 |
| Blocked | 30 |
| Not run | 20 |
| Infra error | 10 |
| **Total planned executions** | **1,000** |

From this:

- Skipped rate = 60 / 1,000 = **6%**.
- Blocked rate = 30 / 1,000 = **3%**.
- Not-run rate = 20 / 1,000 = **2%**.
- Infra-error rate = 10 / 1,000 = **1%**.
- Execution coverage by started executions = started count / 1,000; clarify whether blocked counts as started depending on when blocking occurred.
- Completion rate defined as pass or fail = (840 + 40) / 1,000 = **88%**.

If calculating failure rate among executions that produced pass/fail results, the rate is 40 / (840 + 40), approximately **4.55%**. Do not take 40 / 1,000 and call it failure rate over completed executions; that is failed rate over planned executions.

The example shows that 88% completion does not mean 88% pass across the whole suite. Twelve percent of planned executions did not complete with pass/fail outcomes, comprising skipped, blocked, not run, and infra errors. Reports must display these components separately so the team knows which areas to address.

## 9. Example Quarantine Age Tracking

Suppose a dashboard shows 24 tests in active quarantine:

| Quarantine age | Test count | Interpretation |
| --- | ---: | --- |
| 0–7 days | 8 | Newly quarantined; confirm owner and monitoring schedule |
| 8–14 days | 6 | Review fix progress and execution trend |
| 15–30 days | 5 | Reassess risk and target restoration date |
| Over 30 days | 5 | Long-standing backlog; escalate or make a time-bound risk-acceptance decision |

Suppose out of the 24 entries, 2 lack owners, 3 are expired, and 18/24 have valid executions within the tracking window. The dashboard should show:

- Active quarantine: 24.
- Over 30 days: 5.
- Ownerless: 2.
- Expired: 3.
- Execution coverage: 75%.

These numbers must be read alongside test criticality. A payment-protecting test quarantined for 10 days may pose higher risk than a low-importance internal test quarantined for 40 days. Age is a governance signal, not a substitute for risk assessment.

## 10. Segmenting Data to Find Root Causes

Aggregate skipped or blocked rates can mask an issue occurring in just one group. Segment by:

- Test ID, test suite, test layer, and component.
- Branch, commit, release, or pipeline trigger.
- Environment, region, browser, and runtime.
- Runner image, shard, and concurrency level.
- Skip/block reason code.
- Owner, ticket, and quarantine status.
- Quarantine age and time since last run.

For example, the overall suite blocked rate might be 2% while staging is at 12% and local/integration environments are near 0%. That points to staging readiness or dependency issues. If skipped rate rises after adding a path filter, verify whether selection rules are dropping important tests.

Do not infer causation from correlation alone. A test group with a high blocked rate may simply run on an environment with more dependencies; cross-check configuration, run history, and evidence to confirm.

## 11. Data Needed for Accurate Calculation

An execution record should contain core fields:

~~~json
{
  "test_id": "CHECKOUT-042",
  "test_run_id": "run-8421",
  "execution_id": "exec-8421-017",
  "attempt_id": "attempt-1",
  "commit_sha": "a1b2c3d4e5f6",
  "environment": "staging",
  "runner_id": "linux-medium-03",
  "status": "blocked",
  "reason_code": "dependency-not-ready",
  "started_at": null,
  "finished_at": "2026-12-11T02:15:00Z",
  "quarantine_record_id": null,
  "evidence_ref": "artifact://run-8421/exec-017"
}
~~~

The record above illustrates the structure. For items blocked before the test starts, `started_at` may be null; store the timestamp when blocking was determined and when handling finished. Never store secrets or sensitive payloads in metadata.

Quarantine records should additionally capture:

~~~yaml
test_id: CHECKOUT-042
status: ACTIVE
reason_code: flaky-timeout
issue_id: QA-1842
owner: checkout-test-team
created_at: 2026-11-28T09:00:00Z
expires_at: 2026-12-12T09:00:00Z
scope:
  environment: staging
execution_policy:
  lane: quarantine-monitor
  schedule: nightly
exit_criteria:
  - root_cause_fixed
  - stable_executions_verified
  - owner_approval
~~~

This is an example of metadata, not a mandatory schema. Use UTC or explicit timezones for timestamps so age calculations do not break due to timezones or daylight saving time. Preserve state, extension, and restoration history; never overwrite `created_at` when a quarantine is extended.

## 12. Operational Dashboards and Presentation

Dashboards should answer three questions: how many tests did not execute as planned, why did they not run, and how is quarantine debt aging?

A useful layout:

**Run overview**

- Planned executions.
- Passed, failed, skipped, blocked, not run, and infra error.
- Skipped rate, blocked rate, completion rate, and execution coverage.
- Changes relative to baseline or prior period.

**Root-cause analysis**

- Skips/blocks by reason code.
- Breakdown by environment, runner, component, and pipeline stage.
- Top tests or dependencies with high blocked counts.
- History of unexecuted jobs and missing reports.

**Quarantine health**

- Active count, age buckets, median/P90 age.
- Expired, ownerless, and recurrence counts.
- Execution coverage and last executed timestamp.
- Per-test failure/retry trends.
- Owner, ticket, expiry, and next action.

Display both counts and rates along with time window, filters, and denominators. If rates shift because selection scope changed, annotate it to avoid invalid period-over-period comparisons.

## 13. Setting Alert Thresholds and Actions

No single threshold fits all suites. Teams should establish baselines from historical data and risk levels, then define alert conditions paired with actions.

Example signals:

- Skipped rate jumps suddenly or a critical test is skipped without a reason code.
- Blocked rate exceeds baseline in a specific environment or dependency.
- Not-run rate rises because the pipeline fails to dispatch enough shards.
- Quarantine lane execution coverage drops below target.
- Any quarantine lacks an owner, is expired, or has not run for several days.
- P90 quarantine age grows across review cycles.
- A critical test stays quarantined past its allowed limit.

Corresponding actions:

| Signal | First action |
| --- | --- |
| Skips increase due to filters | Review test selection and compare expected inventory against collected tests |
| Skips increase due to feature conditions | Verify capability/feature flags and ensure coverage exists in an appropriate environment |
| Blocks increase due to service readiness | Check health checks, deployments, dependencies, and setup retry policies |
| Blocks increase due to data | Inspect fixtures, seeds, permissions, and cleanup |
| Not run increases | Check workflow triggers, job dependencies, cancellations, and shard dispatch |
| Quarantine expired | Assign owner, review risk, extend with justification, or plan restoration |
| Quarantine lane has no executions | Restore schedule, fix filters/runners, and alert on missing evidence |

If a test protects critical behavior, prolonged quarantine may require compensating controls or release restrictions. Never use quarantine age alone to automatically reinstate or delete tests.

## 14. Periodic Review Workflow

An operational review session can proceed in this order:

1. Confirm scope and denominators for the reporting period.
2. Compare skipped, blocked, not run, and infra error against baseline.
3. Review reason codes and groups with major changes.
4. Check critical tests that were skipped or blocked.
5. Review the quarantine list by age, owner, expiry, and last run time.
6. Verify the quarantine lane has full executions and evidence.
7. Assign actions to the right owners with deadlines and completion criteria.
8. Follow up on actions from the prior cycle and update risk decisions.

Aggregate metrics can be reviewed weekly while expired quarantine items are reviewed during triage. For suites with frequent releases or high risk, reviews should happen more often.

## 15. Common Pitfalls

| Pitfall | Consequence | Remedy |
| --- | --- | --- |
| Merging skipped, blocked, and not run | Impossible to tell whether tests were bypassed or unable to run | Use distinct statuses and reason codes |
| Using total test definitions as the execution denominator | Skewed when parameterized or run across environments | Count by planned test instances/executions |
| Treating quarantined as skipped | Loses actual results of tests still running in monitoring lanes | Separate quarantine governance from execution outcomes |
| Not storing reason codes | Dashboard shows rates without pointing to actions | Standardize reason codes and owners |
| Looking only at average quarantine age | A few long-aged items get masked | Inspect median, P90, and age buckets |
| Extending quarantines indefinitely | Testing debt persists forever | Enforce owner, expiry, and risk reviews |
| Counting unexecuted jobs as passed | Reports overstate test coverage | Record not run or missing evidence |
| Auto-reinstating after one pass | Unstable tests return to the gate | Use exit criteria based on root cause and representative conditions |

## 16. Completion Criteria

Measurement of skipped, blocked, and quarantine aging can be considered reliable when:

- Passed, failed, skipped, blocked, not run, infra error, and cancelled have clear definitions.
- Quarantine is modeled as a separate governance state, not mixed into execution outcomes.
- Planned executions and each rate's denominator are defined, published, and free of double-counting.
- Skips/blocks carry reason codes, evidence, scope, and owners.
- Dashboards show counts, rates, trends, and breakdowns by test/environment/pipeline.
- Every quarantine has `created_at`, owner, issue, expiry, execution policy, and exit criteria.
- Quarantine age, age buckets, expired/ownerless counts, and execution coverage are tracked.
- Unexecuted jobs or missing reports appear as observation gaps, never as passes.
- Remediation actions have owners, deadlines, and verification criteria; risks of prolonged quarantine are reviewed.

Take a recent test run and reconcile planned executions against all final outcomes; then pick one quarantined test to verify its owner, age, expiry, last run, and evidence. When rates have clear denominators, statuses do not overlap, and every quarantine entry has a tracking schedule and concrete exit path, the team can accurately gauge bypassed testing and proactively restore the suite's protective power.
