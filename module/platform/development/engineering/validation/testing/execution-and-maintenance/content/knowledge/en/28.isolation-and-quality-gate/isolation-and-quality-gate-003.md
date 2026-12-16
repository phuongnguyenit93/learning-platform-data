# Separating Quarantined Results from the Release-Blocking Suite

An unstable test can cause a pipeline to fail even when product changes are not the root cause. If the team immediately removes that test from all testing activities, the risk shifts in the opposite direction: a real regression may slip through and the team loses signal on suite health. The proper approach is to manage quarantined tests in a separate lane, continue executing and investigating them, while clearly defining which tests belong to the release-blocking suite.

It is critical to separate **test management state**, **per-execution outcome**, and **quality gate decision**. A test in the quarantined state can still Pass, Fail, Timeout, or fail to run. That outcome must be stored and reported separately; it must not be counted as Pass, must not be erased from history, and must not automatically turn the release-blocking suite green. The release gate is evaluated based on the mandatory test set together with published release criteria, while the quarantine lane provides signal on flakiness, defects, and test suite health.

This article explains how to design the two lanes, criteria for entering and exiting quarantine, preserving evidence, CI/CD organization, reporting, ownership, quarantine timeframes, and rules for handling situations where a quarantined test detects a severe risk.

## 1. Why separate quarantine from the release gate?

The release-blocking suite is responsible for providing a reliable signal on whether a change satisfies release conditions. Each test in this suite needs sufficiently stable results, meaningful assertions, and a controlled execution environment.

Some tests may temporarily fail to meet those criteria because:

- Timing or race conditions cause results to vary between runs.
- Shared fixtures or data cause conflicts.
- External dependencies are unstable.
- Runners, browsers, or environments have issues.
- The test harness, synchronization, or cleanup is faulty.
- A product defect only manifests under certain conditions and needs further investigation.

If these tests remain in the main gate, they can generate false failures and erode team trust in the pipeline. If disabled completely, the team loses the ability to detect regressions in that exact area of behavior.

Quarantine creates a dedicated tracking lane: tests continue executing under an appropriate execution policy, results are stored separately, and an owner works on resolution. The main gate retains tests confirmed to be reliable enough to govern release decisions.

### 1.1. Goals of quarantine

- Reduce false failures in the release gate.
- Continue observing the behavior covered by the test.
- Preserve Pass/Fail history and evidence.
- Establish deadlines and accountability for fixing the test or product.
- Track when the test is stable enough to return to the gate.
- Maintain transparency on coverage and residual risk.

### 1.2. Quarantine is not deleting a test

A quarantined test remains part of the test assets. It needs an ID, owner, reason, linked issue, start date, review date, and re-entry criteria. A test should not vanish from the inventory or reports just because it no longer blocks releases.

### 1.3. Quarantine is not a conclusion that the test is at fault

A flaky test may be exposing a real race condition or defect in the product. Quarantine describes how results are managed during investigation; it does not conclude whether the root cause belongs to the test or infrastructure.

## 2. Distinguishing test state, execution outcome, and gate decision

These three dimensions must be stored independently. Merging them into a single status makes reports easy to misinterpret.

| Dimension | Question | Examples |
|---|---|---|
| Test management state | Which lane does the test belong to? | ACTIVE, QUARANTINED, DISABLED, RETIRED. |
| Execution outcome | How did this run finish? | PASSED, FAILED, TIMEOUT, SKIPPED, NOT_RUN. |
| Gate decision | Does the run meet release policy? | PASS, FAIL, BLOCKED, INCOMPLETE. |

For example, a test may have management state QUARANTINED while its execution outcome is PASSED on the current attempt. That does not automatically return the test to ACTIVE. Conversely, an ACTIVE test may Fail and cause the release gate to fail.

### 2.1. Test state does not change per run

QUARANTINED is a management state effective over a defined period. It only changes upon a review decision and policy update. A single Pass is not enough to automatically move a test back into the release gate.

### 2.2. Outcomes must preserve every attempt

If a test Fails on the first attempt and Passes on retry, store both attempts. They may be summarized as FLAKY_PASSED or PASSED_AFTER_RETRY per taxonomy, but do not overwrite the initial failure.

### 2.3. The gate evaluates only the policy-defined set

The main gate evaluates the release-blocking suite along with global conditions such as environment health, mandatory artifacts, and security policy. The quarantine report is a separate input for risk assessment, not a Pass result substituting for the gate.

## 3. Designing the two testing lanes

Separate the two lanes at selection, execution, reporting, and gate evaluation levels. Both still share test identity, run metadata, and the evidence store to preserve traceability.

### 3.1. Release-blocking lane

This lane includes:

- Mandatory smoke and critical workflow tests.
- ACTIVE tests required by policy.
- Contract, integration, security, and regression tests mandatory per policy.
- Regression tests verified after defect fixes.
- Tests matching target configurations in the support matrix.

Failures in this lane are evaluated against the release gate policy. A valid failure can block the release.

### 3.2. Quarantine lane

This lane includes tests in the QUARANTINED state. They still execute in a separate job or stage with controlled timeout, retry, and resource policies.

The quarantine lane needs to:

- Run all scheduled tests.
- Record the outcome of every attempt.
- Save logs, traces, screenshots, and environment metadata.
- Track failure signatures and first-attempt failure rate.
- Output a separate report with owner and issue references.
- Never merge results into the Pass count of the release-blocking suite.

### 3.3. Both lanes can run in parallel

The quarantine lane can run within the same pipeline or on a separate schedule. If run in parallel, resource isolation is needed so quarantined tests do not exhaust database, browser, or worker capacity for the main gate.

If the quarantine lane suffers an infrastructure failure, record the lane status as BLOCKED/INCOMPLETE. Do not mark tests as Pass or omit them from reports.

### 3.4. Do not let the quarantine lane disrupt the main gate

Use explicit test tags, manifests, or suite memberships. Do not rely on test names, packages, or ambiguous regexes to route lanes. Each execution unit must have one policy state at planning time.

## 4. Determining which tests qualify for quarantine

Quarantine should be a justified decision, not a default reflex whenever a test turns a pipeline red.

### 4.1. Common qualifying conditions

- Test exhibits unstable failures on the same commit, input, and controlled environment.
- Evidence shows the test depends on timing, execution order, or shared state.
- A test dependency or environment outside control is unstable.
- The test harness has an identified defect that takes time to fix.
- The test can cause repeated false failures and is severely impacting release gate usability.
- A tracking issue, owner, and remediation plan exist.

### 4.2. Do not quarantine just because a test Failed once

A consistent failure may be a product defect. Before quarantining, inspect preconditions, expected/actual values, fixtures, environment, and evidence. If the product violates a requirement under valid conditions, file a defect and keep the test in the gate if it is mandatory and reliable.

### 4.3. Do not use quarantine to bypass release policy

Do not place a test into quarantine solely because:

- The test detects a severe regression.
- The team wants to meet a release deadline.
- The test takes a long time to run but is stable.
- The failure has no owner yet.
- There is reluctance to resolve a security or data integrity issue.
- A mandatory test has no replacement yet.

If a release exception is required, a risk acceptance must go through the approval workflow; quarantine itself is not a waiver.

### 4.4. Verify impact scope before moving

Identify which requirement and workflow the test protects and whether another test covers that coverage. If this is the sole test protecting a critical behavior, removing it from the gate can compromise release control. Add a stable blocking test or apply another gate protecting the same invariant.

## 5. Controlled quarantine workflow

A consistent workflow makes quarantine decisions reviewable and auditable.

1. Record the failure along with run, test, attempt, and evidence.
2. Verify test reproducibility and perform preliminary root-cause triage.
3. Identify the requirement/behavior the test protects.
4. Evaluate whether the test belongs to the mandatory release gate.
5. Check whether a sufficiently reliable replacement test exists.
6. Create a defect/maintenance issue and assign an owner.
7. Record reason, start date, review deadline, and re-entry criteria.
8. Move the test to QUARANTINED in the manifest/policy.
9. Place the test into the quarantine lane and confirm it continues executing.
10. Track results, update the issue, and conduct periodic reviews.

### 5.1. Decisions require accountable owners

The quarantine requester provides evidence and scope. The test owner or test platform owner assesses the cause and fix plan. The release owner or security owner participates when the test protects critical requirements or carries compliance risk.

### 5.2. Record state changes

Log actor, timestamp, reason, issue ID, policy revision, and before/after states. Do not edit tags manually without preserving an audit trail.

### 5.3. Emergency quarantine

If a test causes a widespread false blocker, emergency quarantine may be applied per policy. Record the approver, short deadline, risk assessment, and plan for immediate follow-up review. Never allow an emergency exception to become permanent.

## 6. Mandatory metadata for a quarantine entry

Each quarantined test needs a record sufficient for lifecycle management.

| Field | Meaning |
|---|---|
| testId | Stable identity of the test or execution family. |
| owner | Person/team accountable for remediation. |
| reasonCode | Flaky, test-harness, environment, dependency, or under investigation. |
| issueId | Defect or maintenance ticket. |
| quarantinedAt | Timestamp when quarantine started. |
| reviewAt | Date when re-review is required. |
| expiresAt | Timestamp when state expires if policy uses expiry. |
| affectedRequirement | Behavior or invariant protected by the test. |
| replacementTest | Alternative test if applicable. |
| entryPolicyVersion | Policy version creating the quarantine. |
| approval | Approver/scope of approval when required. |

Never just attach a `quarantine=true` flag. Missing owner, issue, or deadline leads to forgotten tests.

### 6.1. Structured reason codes

Use stable reason codes for analytics, for example:

- FLAKY_TIMING.
- SHARED_STATE.
- TEST_HARNESS_DEFECT.
- EXTERNAL_DEPENDENCY.
- ENVIRONMENT_UNSTABLE.
- DATA_ISOLATION.
- INVESTIGATION_PENDING.

The reason code describes the current management classification; the root cause may still update as investigation progresses.

### 6.2. Example record

~~~yaml
testId: checkout.payment.submit
state: QUARANTINED
reasonCode: FLAKY_TIMING
owner: checkout-test-team
issueId: QA-1842
quarantinedAt: 2026-12-10
reviewAt: 2026-12-17
expiresAt: 2026-12-24
affectedRequirement: payment-submit-once
replacementTest: checkout.payment.api-contract
policyVersion: 3
~~~

This is an illustrative example. Actual schemas must conform to your organization's test management tool; dates and owners must come from actual issues.

## 7. Execution policy in the quarantine lane

The goal is to continue collecting useful signals without letting an unstable test distort the main gate's decision.

### 7.1. Choosing an execution schedule

Depending on duration and risk, quarantined tests can run:

- On every pull request without blocking merge.
- After the release-blocking lane finishes.
- On a nightly schedule.
- When related components or dependencies change.
- When the owner triggers an investigation run.

Critical tests or tests showing signs of a product defect should run more frequently than tests with only reporting or UI selector issues.

### 7.2. Limiting retries

Retries can help measure flakiness but must not be infinite. Set attempt limits, total timeouts, and resource budgets. Store every attempt and outcome; do not log only the final outcome.

If retries mutate state or cause side effects, use isolated fixture namespaces and idempotency to avoid overlapping attempts.

### 7.3. Preserving reproduction conditions

Record commit, build, runner image, browser/runtime, seed, fixture version, and concurrency. When comparing across runs, you can tell which factors changed.

### 7.4. Preventing the quarantine lane from impacting the main suite

Consider separate worker pools, database namespaces, browser capacities, rate limits, and external test accounts. If quarantined tests require unstable environments or special resources, route them to an appropriately isolated environment.

### 7.5. Running quarantined tests does not imply accepting risk

Quarantine results show whether a test passes or fails, but release decisions must rely on requirement coverage, defect severity, and policy. If a quarantined test detects a severe product defect, escalate per process.

## 8. Separating reporting and metrics for both lanes

Dashboards must present both lanes so readers do not mistakenly assume a green release gate means the entire suite is green.

### 8.1. Release-blocking lane report

Display:

- Expected and executed test counts.
- Pass, fail, skipped, blocked, and missing results.
- Mandatory suite completion.
- Gate decision.
- Failures and evidence for release-blocking tests.
- Commit/build/environment/manifest identity.

### 8.2. Quarantine lane report

Display:

- Number of tests currently quarantined.
- Results per test and per attempt.
- First-attempt failure rate.
- Pass-after-retry rate.
- Failure signatures and trends.
- Owner, issue, review date, and expiry.
- Unexecuted tests or missing artifacts.
- Tests showing signs of stabilizing.

### 8.3. Summary report

A unified dashboard may be used, provided data sections are separated. For example:

| Metric | Release-blocking | Quarantine |
|---|---:|---:|
| Expected tests | 240 | 12 |
| Passed | 236 | 7 |
| Failed | 2 | 4 |
| Skipped/blocked | 2 | 1 |
| Gate effect | Yes | Not directly |
| Follow-up | Release triage | Owner/expiry review |

These numbers are examples only. Never combine the two columns into a single Pass rate because they carry different policies and meanings.

### 8.4. Do not hide the quarantine count

Dashboards must show the number of quarantined tests and their trend over time. Showing only the release gate result allows an organization to gradually lose suite quality while seeing green pipelines.

### 8.5. Report missing results separately

Tests scheduled without an outcome must be marked NOT_RUN, LOST, or INCOMPLETE. Never count them toward Passed in either lane.

## 9. Release gate evaluation rules

The release gate needs explicit policy on the release-blocking set and global conditions.

### 9.1. Blocking set

The blocking set is typically the union of:

- Mandatory tests.
- ACTIVE tests required by policy.
- Mandatory contract/security/migration/compatibility gates.
- Regression tests needed based on change risk.
- Replacement tests for behaviors no longer protected by a critical quarantined test.

Quarantined tests are tracked separately and do not automatically belong to the blocking set.

### 9.2. Gate pass criteria

The gate Passes only when all mandatory tests have acceptable outcomes, there are no blocking failures, and global conditions such as artifacts, environment, security, and approvals are satisfied.

Do not treat skipped or missing as Pass. If a mandatory test is skipped or the run is incomplete, the gate may be BLOCKED/INCOMPLETE.

### 9.3. Quarantine cannot disable escalation

If the quarantine lane discovers a confirmed defect with severe impact, release policy may require a block or risk review. For example, a security test quarantined for flakiness detects unauthorized access with credible evidence in the current run; immediate escalation is required.

This decision is driven by defect/risk policy, not because every quarantine-lane failure automatically turns the gate red.

### 9.4. Time-bound risk acceptance

If a critical behavior has no replacement test yet, the release owner may need to approve a risk acceptance via process. The record must include scope, risk, mitigation, approver, expiry, and a plan to restore coverage. Quarantine does not grant an automatic waiver.

### 9.5. Do not count quarantine as achieved coverage

In coverage reports, separately note behaviors protected only by quarantined tests. If no replacement exists, mark a coverage gap or accepted risk; do not add it to verified blocking coverage.

## 10. Criteria for returning a test to the release-blocking suite

A test should only leave quarantine when evidence proves the root cause has been addressed and the test is sufficiently stable.

### 10.1. Technical conditions

- Root cause has been identified or the cause of instability fixed.
- Assertions check the right requirements.
- Test data and fixtures are deterministic with proper namespacing.
- Synchronization uses conditions/deadlines instead of arbitrary timing.
- Cleanup and isolation work both within the suite and during parallel execution.
- Environment dependencies have clear readiness checks and timeouts.
- Artifacts and reports are fully collected.

### 10.2. Stability verification runs

Predefine the required run count and target environments. For instance, policy may require a number of consecutive runs across multiple workers or nightly runs over a set period. Exact thresholds depend on criticality and test history; no single run count fits all tests.

Examine first-attempt outcomes, not only post-retry results.

### 10.3. Verify under the original failing conditions

If the test failed when run in parallel, verify parallel runs. If it failed on a specific browser, run on that supported browser/version. A single local Pass does not prove the flakiness condition has been resolved.

### 10.4. Review and policy update

The owner proposes re-entry, a reviewer verifies evidence, and then test state and manifest revision are updated. Record return date, build, run IDs, and approver.

### 10.5. Post-return monitoring

After re-entry, continue monitoring failure rates in the release-blocking lane. If flakiness recurs, open a new issue or re-quarantine per policy, preserving history before and after the change.

## 11. Managing deadlines and preventing permanent quarantine

Quarantine without an expiry or review date often becomes a storage bin for broken tests.

### 11.1. Review date and expiry

Every entry needs a review date. Expiry may require the test to re-enter, receive an approved extension, or move to retired if the behavior is no longer supported.

Do not automatically return a test to the gate merely because expiry arrived; stability verification is required. If not yet fixed, the state must be reviewed and the risk documented.

### 11.2. Extensions require justification

Extensions must include owner, issue progress, reason for delay, risk impact, approver, and a new review date. Never extend indefinitely without changes or decisions.

### 11.3. Escalation when overdue

If an entry is overdue:

- Notify the owner and test platform owner.
- Raise in quality review.
- Assess coverage gap and release risk.
- Require a remediation plan or replacement test.
- Escalate if the test protects a critical behavior.

### 11.4. Retire when a test is no longer relevant

If a requirement has been removed or a scenario is no longer supported, retire the test via policy change and retain history. Do not use quarantine as a substitute for test lifecycle management.

## 12. Handling quarantined tests that detect real defects

A quarantined test can uncover a product defect. That result must be handled according to evidence credibility and impact.

### 12.1. Verify the failure

Check:

- Are inputs and preconditions valid?
- Is the failure reproducible or supported by traces?
- Do assertions match requirements?
- Did an infrastructure or data error distort the result?
- Do other attempts share the same failure signature?

### 12.2. File a dedicated defect

If behavior violates requirements, file a product defect and link it to the quarantine entry. Do not overwrite the original reason code if the root cause changed; preserve history.

### 12.3. Escalate by severity

Security issues, data corruption, duplicate financial operations, or critical workflow failures must go straight to release risk review. If evidence is credible, release policy may block even though the test resides in the quarantine lane.

### 12.4. Do not ignore failures just because a test is quarantined

Quarantine changes gate membership, not the validity of an evidenced failure. Owners must review every new failure and triage it under the same process as active tests.

## 13. Distinguishing quarantine, disable, skip, and retry

These states carry different meanings and must be presented separately in reports.

| Concept | Does it execute? | Meaning |
|---|---|---|
| Quarantined | Yes, in a separate lane per policy. | Test is monitored but does not directly block the main gate. |
| Disabled | No. | Test is disabled via code or config. |
| Skipped | Execution not completed. | Runner skips due to runtime condition or assumption. |
| Retry | Next attempt occurs. | Re-executes the same execution unit per retry policy. |
| Rerun | New run/attempt occurs. | Rerun by explicit request; must link to original run. |
| Retired | No longer scheduled. | Test removed from inventory per lifecycle policy. |

### 13.1. Quarantine does not mean disabled

If a test is disabled, the team receives no new signal about behavior. The quarantine lane keeps the test running to continue observing and measuring stability.

### 13.2. Retry does not automatically alter membership

An ACTIVE test can retry while remaining in the blocking lane. A QUARANTINED test can retry inside the quarantine lane. Retry policy and membership policy are two distinct configurations.

### 13.3. Skips must have a reason

A quarantined test that did not run because the lane was blocked must be recorded as NOT_RUN/BLOCKED. Never record the execution outcome as QUARANTINED, since that is a management state, not an execution outcome.

## 14. Data and resource isolation between the two lanes

Separating reports is not enough if the two lanes interfere with each other when running in parallel.

### 14.1. Namespace by run and attempt

Separate database schemas/tenants, object prefixes, queues, accounts, file paths, and browser profiles per run/execution/attempt. Quarantined tests must never overwrite data belonging to blocking tests.

### 14.2. Separate worker pools when needed

If quarantined tests are long-running or consume many browser/database connections, use a separate worker pool or concurrency cap. The release-blocking lane needs predictable capacity.

### 14.3. Shared dependencies can introduce noise

Two lanes sharing one staging service or external sandbox can cause rate limits, queue backlogs, or data collisions. Use dedicated test tenants, separate quotas, or sequential schedules for resources that cannot be isolated.

### 14.4. Exclusive tests

Tests performing migrations, resetting shared schemas, or altering global configuration require exclusive locks or dedicated environments. Never grant quarantined tests permission to reset resources currently used by the release gate.

### 14.5. Observe resource contention

Monitor CPU, memory, connection pools, queue lag, and API rate limits per lane. If the quarantine lane slows down or destabilizes the main gate, adjust isolation/concurrency.

## 15. CI/CD organization and selection manifests

CI needs to know clearly which test belongs to which lane at planning time.

### 15.1. Separate manifest per lane

The manifest should record:

- Run ID and commit/build.
- Test ID and execution ID.
- Management state and policy revision.
- Lane name.
- Target configuration.
- Owner/issue for quarantined tests.
- Expected count.
- Retry/timeout policy.
- Shard/worker assignment.
- Evidence destination.

Never let individual workers decide mid-run whether a test is quarantined by reading mutable tags.

### 15.2. Reference CI workflow

~~~text
Discover test inventory
        |
        v
Load versioned quarantine policy
        |
        v
Build immutable lane manifests
        |
        +-----------------------------+
        |                             |
        v                             v
Release-blocking lane            Quarantine lane
        |                             |
        v                             v
Execute mandatory/active        Execute quarantined tests
        |                             |
        v                             v
Blocking result aggregation     Quarantine result aggregation
        |                             |
        v                             v
Evaluate release gate           Update owner/issues/metrics
        |                             |
        +-------------+---------------+
                      |
                      v
             Publish split reports
~~~

Both lanes can run in parallel or sequentially depending on resources. The main gate does not wait for the quarantine lane to finish unless policy specifies an escalation condition.

### 15.3. Policy snapshot

Record the quarantine policy revision in the manifest. If a test re-enters while a run is in progress, the active run continues using its initial snapshot; membership changes take effect on the next run.

### 15.4. Reconciliation

Reconcile expected, assigned, started, completed, skipped, cancelled, and missing counts for each lane. Do not merge results from both lanes prior to evaluating their separate policies.

### 15.5. Pipeline failures must not lose the quarantine report

If the release gate Fails early, the quarantine job should still run or be scheduled separately per policy. If the pipeline is cancelled, mark the lane as not executed and schedule follow-up.

## 16. Metrics and quality dashboard

A sound quarantine system should reduce quarantined test counts over time and improve release gate reliability.

### 16.1. Quarantine metrics

- Total quarantined tests.
- New entries in the period.
- Overdue entries.
- Average and percentile quarantine age.
- Percentage with valid owner and issue.
- On-time review rate.
- First-attempt failure rate.
- Pass-after-retry rate.
- Successful re-entry rate.
- Tests retired per policy.

### 16.2. Release gate metrics

- Blocking tests expected/executed.
- Gate pass/fail/blocked rate.
- Mandatory test completion.
- Failure rate by component.
- Escaped defects post-release.
- Feedback time and failure resolution time.
- Count of waivers/risk acceptances.

### 16.3. Do not optimize quarantine counts by disabling tests

A decreasing quarantined count is good when tests are fixed and re-entered. However, if tests are disabled or deleted, quality does not improve. Track disabled/retired tests and coverage gaps as well.

### 16.4. Dashboards must display coverage gaps

If a requirement is protected only by a quarantined test, display the gap or accepted risk. Never let a Passing release gate create the illusion that all behaviors are stably verified.

### 16.5. Trend-based review

During quality reviews, inspect the longest-quarantined tests, components with many entries, common reason codes, overdue owners, and tests regressing after re-entry. Turn metrics into actions with owners and deadlines.

## 17. End-to-end operational example from quarantine to re-entry

Suppose `checkout.payment.submit` fails randomly when run in parallel. It protects the invariant "one submit creates only one payment."

### 17.1. Initial triage

- Save run, attempt, worker, trace, and screenshot.
- Run isolated and in parallel to identify conditions.
- Check fixtures, payment accounts, and idempotency keys.
- Verify whether the failure is an actual duplicate payment or only a UI timeout.

If a duplicate payment is confirmed, file a product defect and escalate. Never quarantine to ignore this risk.

### 17.2. Quarantine decision

Suppose investigation determines the test harness shares a browser session and assertion timing is unstable, while a stable API contract test protects the payment-submit invariant. The team can quarantine the UI test with an owner, issue, review date, and linked replacement test.

The UI test continues running in the quarantine lane and collecting video/DOM evidence.

### 17.3. Fixing the cause

- Isolate browser contexts per execution.
- Register observers before triggering actions.
- Wait for the enabled condition using a deadline.
- Isolate payment fixtures per attempt.
- Clean up context and data after every execution.

### 17.4. Re-entry verification

Run the test on the same browser/runner that previously failed, both sequentially and in parallel. Evaluate first-attempt results over the specified run count. A reviewer inspects evidence and updates state back to ACTIVE.

### 17.5. Post-re-entry monitoring

Across subsequent runs, monitor first-attempt failures and duplicate side effects. If flakiness recurs, open a new issue and consider re-quarantine per policy, preserving previous history.

## 18. Checklists and decision matrix

### 18.1. When proposing quarantine

- [ ] Run/test/attempt identity and evidence exist.
- [ ] Failure has undergone preliminary triage.
- [ ] Product defect, data, and infrastructure possibilities reviewed.
- [ ] Requirement/behavior protected by the test is identified.
- [ ] Evaluated whether the test is a mandatory gate.
- [ ] Replacement coverage identified if behavior is critical.
- [ ] Reason code, owner, and issue ID present.
- [ ] `quarantinedAt`, `reviewAt`, and expiry present.
- [ ] Approver recorded when required by policy.
- [ ] Lane and versioned manifest updated.

### 18.2. Decision matrix

| Situation | Action |
|---|---|
| Test Fails consistently; evidence shows product behavior violates contract | Hold or file a blocking defect per policy; do not quarantine just to turn the gate green. |
| Test is flaky, root cause is harness, replacement exists for critical behavior | Time-bound quarantine, run in a separate lane. |
| Test is flaky but is sole coverage for security/data-critical invariant | Escalate and add a blocking replacement or approved risk acceptance. |
| Test disabled, no new executions | Record coverage gap; do not treat as monitored quarantine. |
| Quarantined test Passes once | Keep state QUARANTINED until re-entry criteria are satisfied. |
| Quarantined test uncovers a severe defect | File defect and escalate per release risk policy. |
| Entry overdue without owner or issue | Escalate to quality review; never auto-extend. |
| Quarantine lane blocked by infrastructure | Record BLOCKED/INCOMPLETE and schedule makeup run. |

### 18.3. During CI execution

- [ ] Release-blocking and quarantine manifests are separated.
- [ ] Membership uses a policy snapshot.
- [ ] Both lanes have adequate resource isolation.
- [ ] Each attempt has separate outcome and artifacts.
- [ ] Retries do not overwrite the first failure.
- [ ] Missing results are explicitly surfaced.
- [ ] Release gate uses only the blocking set and policy conditions.
- [ ] Severe quarantine failures have an escalation path.

### 18.4. During review and re-entry

- [ ] Every entry has a valid owner and issue.
- [ ] Review/expiry is not overdue.
- [ ] Root cause or mitigation has been verified.
- [ ] Test runs stably under the conditions that originally failed.
- [ ] First-attempt outcomes meet policy threshold.
- [ ] Replacement coverage is evaluated.
- [ ] Re-entry has a reviewer and new policy revision.
- [ ] Dashboard updates coverage and history.

## Conclusion

Separating quarantined results from the release-blocking suite helps pipelines maintain a stable release signal while continuing to monitor unreliable tests. Management state, execution outcome, and gate decision must be kept distinct; quarantined tests must still execute, retaining attempt history, evidence, owner, issue, and review deadlines.

Quarantine is only a temporary management measure. It does not prove the product is safe, does not convert failures into Passes, and does not replace mandatory coverage. When a test protects critical behavior, a replacement test or approved risk acceptance is required. Once the root cause is fixed and the test is stable under the original failing conditions, return it to the release gate in a controlled manner. Separate lane dashboards, complete reconciliation, and overdue-entry reviews help the team maintain trustworthy release decisions while continuously improving test suite quality.
