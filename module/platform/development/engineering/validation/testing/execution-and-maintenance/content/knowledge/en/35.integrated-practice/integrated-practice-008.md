# Managing Flaky Tests from Detection and Quarantine to Restoration

A flaky test is a test that can produce different results when rerun under supposedly equivalent conditions, even though source code and product behavior have not changed. A single pass on retry does not prove the prior failure disappeared. If a team merely retries until the pipeline turns green, first-attempt failures are masked, defects can slip through, and developers gradually lose trust in the quality gate.

Managing flaky tests is a lifecycle process: detecting via data, preserving evidence, triaging and finding trigger conditions, isolating with proper scope when needed, fixing the root cause, verifying via repeated execution, and then restoring the test to the normal gate. Every step needs an owner, status, timestamp, and evidence so others can trace it.

This practice uses a continuous scenario: a checkout UI test occasionally times out when running in parallel on CI. Learners will build a failure record, create a reproduction plan, decide on quarantine, fix fixtures and synchronization, verify the fix, and re-enable the gate.

## 1. Objectives and Expected Outcomes

After this practice, learners will be able to:
- Distinguish flaky tests from deterministic regressions, infrastructure errors, and invalid test data.
- Recognize signals from first-attempt failures, retries, test history, and environments.
- Collect sufficient metadata to reproduce and compare individual attempts.
- Design experiments varying single variables such as seed, ordering, concurrency, or process mode.
- Create quarantines with narrow scope, owner, expiry, and compensating controls.
- Choose appropriate fixes for race conditions, shared fixtures, timing, dependencies, or resource leaks.
- Set acceptance criteria and verify fixes via a repeated execution protocol.
- Restore tests to the quality gate and monitor for recurrence.
- Measure effectiveness using failure rate, quarantine age, repair cycle time, and reopen rate.

Deliverables include: failure record, experiment plan, triage decision, quarantine record if needed, remediation plan, before/after evidence, and restoration decision.

## 2. Practice Scenario

A team maintains a checkout service. The pull request pipeline runs unit, API integration, and UI journey tests. Recently, a checkout journey test timed out several times waiting for the order summary to appear. When the pipeline retries automatically, the subsequent run usually passes.

Initial information:

| Attribute | Illustrative Value |
|---|---|
| Test ID | UI-CHK-142 |
| Test selector | CheckoutJourneyTest.confirmsOrderSummary |
| Suite | checkout-ui |
| Branch | pull request into main |
| Environment | CI staging |
| Runner | Linux container, headless browser |
| Failure signature | order-summary-visible timeout |
| First-attempt history | 5 failures in the last 80 executions |
| Retry behavior | Several failures pass on the next attempt |
| Impact | Slower PR feedback and reduced trust in UI gate |
| Suspected area | Shared browser session and customer fixture |

Numbers are for illustration only. In a real project, replace them with actual Test Run IDs, commits, logs, traces, and statistics.

### 2.1. What Is Known and Unknown?

**Known:**
- Failures occur on the same test ID.
- First-attempt failures exist.
- Some retries pass.
- Failures are observed on CI staging.

**Unknown:**
- Whether the test is genuinely flaky or hitting a data-specific regression.
- Whether the failure depends on concurrency, test order, or runner load.
- Whether the browser session or customer fixture is shared across workers.
- Whether the checkout dependency is returning slow responses.
- Whether the test waits on the wrong condition or uses a fixed sleep.

Do not turn hypotheses into root causes without evidence. The next step is preserving failures and collecting metadata.

## 3. Detecting Flaky Tests from CI Signals

Detection sources can include:
- Inconsistent pass/fail across executions.
- First-attempt failure with passing retries.
- Increasing retry counts by test ID or suite.
- Tests quarantined or marked allow-failure for extended periods.
- Failures concentrated on a single runner, browser, OS, or dependency.
- Tests passing standalone but failing in suites or parallel execution.
- Unusual P95 duration spikes or scattered timeouts.
- Post-release defects discovered despite the corresponding test passing previously.

### 3.1. Do Not Treat Every Fail-Then-Pass as Flaky

A failure followed by a passing retry is a signal to investigate, not sufficient to conclude. It could be:
- **Flaky test:** identical behavior and equivalent conditions yet unstable results.
- **Data-dependent regression:** only a specific input causes failure; retry happened to use different state.
- **Infrastructure failure:** runner, network, browser service, or dependency disruption.
- **Test setup defect:** fixture not reset, shared data, or unready environment.
- **Product race/defect:** product exhibits non-deterministic behavior under concurrency.
- **Test discovery/reporting issue:** first attempt did not actually run the right test or report was incomplete.

Classification must rely on failure signature, inputs, environment, and logs, not solely on final job status.

### 3.2. Initial Detection Metrics

With 5 first-attempt failures in 80 executions:

```text
observed_first_attempt_failure_rate = 5 / 80 = 6.25%
```

This is an observed sample rate, not a fixed probability of the test. Record both numerator and denominator, time window, branch/run count, and how executions are counted. If multiple attempts within one pipeline are correlated, do not treat them as independent samples.

Signals that can be used:
- First-attempt failure rate by test ID.
- Flaky test count by suite.
- Retry amplification.
- Quarantine age.
- Percentage of skipped/disabled tests.
- Failure rate by runner/browser/concurrency.
- Number of defects linked to the test or the behavior it protects.

## 4. Preserving Evidence Before Retrying

When a failure is detected, first save evidence from the first attempt. Do not let retries overwrite reports or logs.

Minimum evidence:
- Test Run ID, execution ID, and Attempt ID.
- Test ID, class/method, and suite.
- Commit SHA, branch, and related diff.
- Command, selector, profile, and build tool version.
- JDK, OS, browser, and driver version.
- Runner image/digest, worker, shard, and concurrency.
- Data seed, order seed, fixture revision, and namespace.
- Start/end time, duration, and exit code.
- Assertion, exception, stack trace, and failure signature.
- Application/service logs, browser console, and network traces.
- Screenshots/videos/traces if it is a UI test.
- Dependency health, latency, and resource metrics.
- Result of each attempt, including fail, pass, aborted, and skipped.

### 4.1. Sample Failure Record

```yaml
failure:
  id: FAIL-CHK-2026-051
  test_id: UI-CHK-142
  test_run_id: run-2026-12011
  attempt_id: attempt-01
  commit: 7ac91e2
  branch: pull/482
  environment: ci-staging
  runner_image: "ui-runner@sha256:..."
  browser: "Chromium 132"
  worker_count: 4
  data_seed: 1042
  order_seed: 8831
  fixture_revision: checkout-fixtures-18
  result: FAILED
  failure_signature: order-summary-visible-timeout
  evidence:
    - console.log
    - browser-trace.zip
    - screenshot.png
    - junit-report.xml
```

This is an illustrative record. Real values must come from CI and artifacts. Do not record secrets, tokens, cookies, or sensitive personal data in manifests; store secure references to access-controlled locations if needed.

### 4.2. Separating Run, Execution, and Attempt

- **Test Run:** an overall pipeline/build.
- **Execution:** a test or suite run within the run.
- **Attempt:** a specific execution try, including retries.

One test can have multiple attempts within the same run. Keep the raw result of each attempt and the final job status. Fail-then-pass must still reflect a first-attempt failure.

## 5. Triage and Root-Cause Classification

Triage is complete when there is a preliminary classification, severity/priority, owner, evidence, and next action. It does not need to wait for the final root cause.

An initial decision tree:

```mermaid
flowchart TD
    F[First-attempt failure] --> E{Evidence complete?}
    E -->|No| C[Collect logs, trace and metadata]
    C --> E
    E -->|Yes| R{Same failure signature?}
    R -->|No| M[Compare failure categories]
    R -->|Yes| D{Reproduces deterministically?}
    D -->|Yes| P[Check product regression or input]
    D -->|No| V{Depends on runner or dependency?}
    V -->|Yes| I[Investigate infrastructure/dependency]
    V -->|No| T[Investigate test timing, order and isolation]
    P --> O[Assign owner and next action]
    I --> O
    T --> O
    M --> O
```

### 5.1. Classification Table

| Symptom | Causes to Check | Useful Evidence |
|---|---|---|
| Same assertion fails with same input | Deterministic regression | Request/response, state, commit diff |
| Fails sporadically with same seed | Timing, race, or resource contention | Traces, workers, locks, latency |
| Fails only with certain seeds | Data boundary or generator | Seed, generated input, counterexample |
| Fails only when running in parallel | Shared state or race | Worker mapping, namespaces, database records |
| Fails only after another test | Order dependency or missing cleanup | Test order, fixture state |
| Fails only on specific runner/browser | Environment or driver | Image digest, browser logs, resource metrics |
| Timeouts across multiple tests simultaneously | Shared dependency or infrastructure | Service health, queues, network |
| Missing report or undiscovered test | Harness/configuration | Discovery count, raw report, command |

Do not blame all timeouts on flaky UI. A slow service or product race can be a real defect and must preserve the quality gate.

## 6. Designing Reproduction Experiments

Before repeating runs, write hypotheses and identify which variables are held constant or changed.

Example hypotheses:
- H1: two workers share the same browser session.
- H2: two tests share the same customer ID and overwrite state.
- H3: the test waits using a fixed sleep instead of an actual condition.
- H4: the checkout service has high tail latency when the runner is under load.
- H5: the test fails only after another test due to incomplete cleanup.

### 6.1. Baseline

Hold constant:
- Source commit.
- Test selector.
- JDK, browser, driver, and runner image.
- Fixture revision and data seed.
- Dependency versions.
- Timeouts and configuration.
- Test order if testing the same sequence.

Run the test standalone and record all attempts. Then run the suite in the exact original order to compare. The same seed does not guarantee identical clock, scheduling, network, or service state; note uncontrolled variables explicitly.

### 6.2. Changing One Variable at a Time

| Experiment | Variable Changed | Held Constant |
|---|---|---|
| E0 baseline | None | All pinned metadata |
| E1 concurrency | Worker 1 → 4 | Commit, seed, fixture, runner |
| E2 test order | Test ordering | Commit, data, worker count |
| E3 process mode | Fresh process vs. reused process | Test, seed, runtime |
| E4 fixture isolation | Shared fixture vs. dedicated namespace | Test, runner, concurrency |
| E5 runner | Image/browser version | Commit, selector, data |
| E6 dependency | Sandbox/service version | Commit, test, fixture |

Do not change concurrency, seed, and browser version simultaneously. If results change, you need to know which variable was responsible.

### 6.3. Choosing Run Counts

If each independent execution has failure probability p, the probability of observing at least one failure after n runs is:

```text
P(detect >= 1 failure) = 1 - (1 - p)^n
```

To achieve a target detection probability C:

```text
n >= ln(1 - C) / ln(1 - p)
```

For example, assuming p = 5% and target C = 95%, about 59 runs are needed. This calculation assumes independence and constant p. In real CI, runs may be correlated; use the result as planning guidance, not a guarantee.

If no failure is observed in n independent runs, the rule of three (3/n) gives an approximate 95% upper bound on failure probability. For instance, 30 consecutive passes only give an upper bound of roughly 10%, not proof that the failure rate is below 1%.

## 7. Deep-Dive Analysis by Common Root Causes

### 7.1. Shared Browser Session or Fixture

Symptoms:
- Failures increase as worker count increases.
- Two tests write to the same account/session.
- Test passes when run alone.
- Logs show session modified or logged out mid-run.

How to check:
1. Log anonymized session IDs or namespaces, never cookies/secrets.
2. Map workers to fixture owners.
3. Run sequentially and in parallel with the same seed.
4. Check whether setup/teardown uses shared resources.
5. Check whether a test closes a browser/session owned by another test.

How to fix:
- Create a dedicated browser session per test/worker according to lifecycle.
- Create a dedicated customer/order namespace per run or attempt.
- Teardown deletes only resources owned by the test.
- Avoid static mutable state or singletons holding sessions.
- Ensure cleanup runs even when assertions fail.

### 7.2. Fixed Sleeps and Timing Races

A test like this is easily flaky:

```java
clickSubmit();
Thread.sleep(1000);
assertTrue(orderSummary.isDisplayed());
```

One second may suffice on an idle runner but fail under high CI load; it also slows tests down when responses arrive early.

Wait for a condition with an explicit deadline. Example using Awaitility:

```java
clickSubmit();

await()
    .atMost(Duration.ofSeconds(10))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() ->
        assertTrue(orderSummary.isDisplayed())
    );
```

The example requires the Awaitility dependency and element access matching your UI framework. Wait conditions must not ignore real errors or wait forever. Timeouts must reflect the behavior's SLA and preserve screenshots/traces on expiration.

### 7.3. Test Order Dependency

If a test fails only after a specific test:
- Record order seed and the list of tests preceding it.
- Run the failing test standalone.
- Run the suspect sequence in exact order.
- Reverse the order in a controlled manner.
- Narrow down the test list to find the state-leaking test.
- Inspect static fields, caches, databases, queues, and cleanup.

Fix via independent fixtures, ownership-scoped teardown, and not relying on state from prior tests. If an intentional ordering dependency exists, declare it explicitly in the suite and verify its lifecycle.

### 7.4. External Dependencies or Runner Load

If multiple tests fail together or latency climbs:
- Compare service latency against timeouts.
- Check queue depth, connection pools, and retries.
- Check runner CPU/memory and network.
- Verify service deployments/versions.
- Use sandboxes or stubs for checks that do not require real dependencies.
- Keep real integration tests in an appropriate lane.

Do not blindly raise timeouts. Longer timeouts may cut false failures, yet also mask service degradation and slow the pipeline.

## 8. Controlled Quarantine Decisions

Quarantine is a temporary way to isolate a test with proven instability so it does not skew main gate decisions while being fixed. Quarantine is not a pass, does not erase failures, and does not exempt an entire suite.

Quarantine only when:
- Test ID and failure signature are identified.
- Evidence and first-attempt failure history exist.
- Triaged and assigned an owner.
- An issue/remediation ticket exists.
- An expiry and review date are set.
- Compensating controls exist.
- The rule does not belong to a non-waivable category per organizational policy.

Do not quarantine because a test is hard to fix, the pipeline is urgent, or the failure source is unknown.

### 8.1. Scope Must Be Narrow

Restrict by:
- Specific test ID.
- Specific suite/job.
- Specific branch or trigger.
- Specific environment.
- Specific failure signature if supported by tooling.
- Effective time window.

Avoid broad rules like "ignore all UI tests" or "allow failure on any timeout." If tooling only supports broad patterns, review the matched test list before enabling.

### 8.2. Quarantine Record

```yaml
quarantine:
  id: Q-CHK-014
  test_id: UI-CHK-142
  suite: checkout-ui
  pipeline: pull-request
  environment: ci-staging
  failure_signature: order-summary-visible-timeout
  owner: team-checkout
  ticket: QA-8421
  starts_at: "2026-12-11T00:00:00Z"
  expires_at: "2026-12-18T00:00:00Z"
  observation_lane: checkout-ui-quarantine
  mitigation:
    - checkout-api-contract
    - checkout-critical-smoke
  status: active
```

This is a sample record. The pipeline must preserve the raw result as FAILED or FLAKY and record the decision as QUARANTINED/WAIVED. Do not alter raw test results to PASSED.

### 8.3. Compensating Controls

During quarantine, you can:
- Continue running the test in a non-blocking observation lane.
- Run API contract tests for the related behavior.
- Run critical journey smoke tests.
- Add monitoring or assertions at another layer.
- Limit feature/release rollout if risk requires.
- Monitor failure signatures and dependency health.

Clearly document which behaviors compensating checks cover and which remain unverified. A contract test does not necessarily replace browser interaction or an end-to-end flow.

### 8.4. Expiration and Revocation

When expiry arrives:
- The gate reverts to default policy.
- If unfixed, the owner must request a new review/extension with evidence.
- Do not auto-renew merely because the ticket is still open.
- If mitigations stop running or risk grows, revoke early.
- Every scope/expiry modification must have an audit trail.

If exception metadata is invalid or the policy service is unavailable, mandatory gates should fail-closed per organizational policy.

## 9. Creating a Remediation Plan

Once root cause or a strong enough hypothesis is established, create a reviewable remediation plan.

| Field | Example |
|---|---|
| Debt/issue ID | TD-CHK-014 |
| Test ID | UI-CHK-142 |
| Root cause | Shared customer fixture across workers |
| Evidence | 5/80 first-attempt failures, worker traces |
| Action | Namespace customer/session per worker |
| Owner | Checkout QA |
| Dependency | Test data factory |
| Target | Sprint 12 |
| Acceptance | No shared session; repeated run passes at target concurrency |
| Restore condition | Normal quality gate passes and quarantine is removed |

If root cause is unconfirmed, record the hypothesis and next experiment. Do not write a hypothesis down as a concluded root cause.

### 9.1. Splitting Work into Small Changes

One PR can focus on:
1. Adding metadata/namespaces to fixtures.
2. Fixing browser session lifecycle.
3. Replacing fixed sleeps with wait conditions.
4. Adding artifacts on timeout.
5. Updating CI quarantine/observation lanes.

Changing multiple factors at once can still obscure which fix resolved the issue. Split changes based on coupling and reviewability while keeping the verification protocol consistent.

## 10. Verifying the Fix via Repeated Execution

A single pass is insufficient to unquarantine a formerly flaky test. Verification must test the exact conditions that caused the test to fail.

The protocol may include:
- Same post-fix commit and test selector.
- Same fixture/data seed that caused the failure.
- Same test order or order seed.
- Same target worker count/concurrency.
- Same runner/browser class.
- Same dependency version or sandbox.
- Saving raw results for every attempt.
- Tracking duration and failure signatures.

### 10.1. Example Verification Matrix

| Condition | Attempts | First-Attempt Failures | Purpose |
|---|---:|---:|---|
| Standalone test, 1 worker | 30 | 0 | Sequential baseline |
| Suite, 4 workers | 60 | 0 | Verify target concurrency |
| Seed that caused prior failure | 20 | 0 | Replay old condition |
| Test after suspect test group | 30 | 0 | Check order dependency |

Numbers are examples. Choose repetition counts based on failure history, criticality, required detection probability, and budget. Runs on the same runner or dependency can be correlated; if so, add another runner/time window or state the limitation explicitly.

### 10.2. Restoration Criteria

Quarantine can be removed when:
- Root cause is fixed or residual risk is re-evaluated.
- Test passes under target conditions.
- Repeated execution meets the agreed protocol.
- No first-attempt failures exceed defined thresholds.
- Test discovery and reporting are complete.
- Assertions still check the exact behavior.
- Fixture cleanup and isolation are verified.
- Owner and QA/test lead review evidence.
- Normal quality gate is re-enabled.

Do not set a criterion of just "passes once." For critical tests, additional coverage or manual/contract checks may be required per release policy.

## 11. Restoring the Test to the Quality Gate

Restoration is a controlled operational change:
1. Confirm acceptance criteria are met.
2. Save before/after evidence and PR links.
3. Remove the quarantine rule or mark its status resolved.
4. Re-enable the gate for the right branch/job/environment.
5. Confirm the test is discovered and executed.
6. Run the standard pipeline on the verified commit.
7. Confirm raw results and gate decisions appear separately.
8. Close the issue/quarantine record once evidence is stored.

If the pipeline caches policies, confirm the new run uses the updated policy version. Do not declare restoration complete merely from removing a label or editing YAML; verify gate behavior on an actual run.

### 11.1. Post-Restore Monitoring

Within an appropriate monitoring window, track:
- First-attempt failure rate.
- Retry count.
- New failure signatures.
- P50/P90 durations.
- Related runners/browsers/dependencies.
- Reopens or re-quarantines.
- Escaped defects in the behavior protected by the test.

If the test regresses, create a new incident/debt item or reopen the old one per policy; retain prior restoration history. Do not delete old data to make trends look better.

## 12. CI Configuration and Honest Status Reporting

A pipeline must distinguish:
- PASSED: test executed and passed on the first attempt per policy.
- FAILED: test failed and gate blocked.
- FLAKY: had a first-attempt failure, then a later attempt passed.
- QUARANTINED: test isolated under an active exception.
- SKIPPED: test did not execute.
- ABORTED: run cancelled before obtaining a valid result.
- NOT_DISCOVERED: test not found in selection.

Do not merge FLAKY, QUARANTINED, or SKIPPED into PASSED. Dashboards may show the pipeline continuing under an exception, but raw test status must remain intact.

Conceptual policy example:

```yaml
quality_gate:
  required_suites:
    - checkout-api
    - checkout-critical-ui

  quarantine:
    - test_id: UI-CHK-142
      branch_scope: pull-request
      environment: ci-staging
      expires_at: "2026-12-18T00:00:00Z"
      owner: team-checkout
      observation_lane: checkout-ui-quarantine

  reporting:
    preserve_first_attempt: true
    upload_all_attempts: true
    distinguish_waived_from_passed: true
```

This is a conceptual policy example, not a drop-in config for every CI provider. Verify schema, permissions, expiry, and how test IDs are matched before use.

## 13. Flaky Test Lifecycle Metrics

| Metric | Measurement | Purpose |
|---|---|---|
| First-attempt failure rate | Failed first attempts / total first attempts | Initial reliability |
| Flaky test rate | Tests with varying outcomes in window / tracked tests | Scope of flakiness |
| Retry amplification | Total attempts / first attempts | Cost of retries |
| Time to triage | Failure detected → triage completed | Classification speed |
| Repair cycle time | Ready for work → fix verified | Debt resolution time |
| Quarantine age | Now or resolved_at − quarantined_at | Prolonged isolated debt |
| Restore success rate | Tests not recurring in monitor window / restored tests | Fix durability |
| Reopen rate | Reopened items / closed items | Verification quality |
| Evidence completeness | Runs with full artifacts / runs needing investigation | Traceability |

Report numerator, denominator, time window, and sample count. Do not compare teams solely by an aggregate rate if test mix, runners, or criticality differ.

### 13.1. Status Dashboard

The dashboard should show:
- Newly detected flaky tests.
- Tests under triage and age.
- Quarantined tests, owners, and expiries.
- Tests under repair and blocked dependencies.
- Tests pending verification.
- Restored tests and monitoring windows.
- Recurring or re-quarantined tests.

Each row should link to test ID, failure record, issue, CI run, and evidence. A dashboard showing only counts without drill-down to raw runs will hamper investigation.

## 14. CI On-Duty Runbook

When receiving a flaky test alert:

1. Open the Test Run and identify the first-attempt failure.
2. Save reports/logs/traces before rerunning.
3. Inspect retries and subsequent attempts.
4. Compare commit, seed, worker, runner, and dependencies.
5. Check whether the test has failure history or an active quarantine.
6. Perform preliminary classification and assign an owner.
7. If quarantine is needed, confirm scope, expiry, mitigation, and approver.
8. Create an experiment plan varying one variable at a time.
9. Track remediation and verification.
10. Restore only after acceptance criteria are met.

### 14.1. Information That Must Not Be Omitted

- Test ID and selector.
- First-attempt result.
- Run/attempt ID.
- Commit SHA.
- Failure signature.
- Runner/browser/dependency.
- Seed/order/concurrency.
- Evidence paths.
- Owner and next action.
- Quarantine ID/expiry if applicable.

Do not post tokens, cookies, credentials, or personal data into public tickets/logs. Redact before uploading artifacts.

## 15. Practice Exercise: Resolving UI-CHK-142

Follow the phases below. Use the sample data in the article or substitute a flaky test authorized for investigation in your team's environment.

### Phase A — Detection and Recording

1. Create a failure record for UI-CHK-142.
2. Log the first-attempt failure and every retry separately.
3. Link Test Run ID, commit, runner, browser, and fixture revision.
4. Compute the observed rate from the history of 80 executions.
5. Clearly document what is known and unknown.

**Deliverable:** failure record and evidence bundle.

### Phase B — Triage

1. Preliminary classification: product, test, environment, data, or unknown.
2. Choose severity and owner.
3. Document next action.
4. Do not conclude root cause without evidence.
5. Record time from detection to triage completion.

**Deliverable:** triage record with classification, owner, and timestamp.

### Phase C — Experiment

1. Run baseline with same commit, selector, seed, and runner.
2. Run standalone and then within the suite.
3. Test worker counts 1 and 4.
4. Compare shared fixture vs. dedicated namespace.
5. Save every attempt and failure signature.
6. Record which hypotheses were supported or refuted.

**Deliverable:** experiment matrix and result table.

### Phase D — Quarantine if Needed

1. Identify test ID and failure signature.
2. Limit branch, job, and environment.
3. Assign owner, ticket, and approver.
4. Set a short justified expiry.
5. Choose contract/smoke tests as mitigation.
6. Keep test in observation lane.
7. Verify reports still display raw failures.

**Deliverable:** quarantine record and mitigation evidence.

### Phase E — Remediation

1. Fix shared session or fixture per evidence.
2. Replace fixed sleeps with deadline-bounded wait conditions if appropriate.
3. Add artifacts on timeout.
4. Verify cleanup and cross-worker isolation.
5. Review diff and acceptance criteria.

**Deliverable:** PR/remediation record and test report.

### Phase F — Verification and Restoration

1. Run repeated executions under prior failure conditions.
2. Run suite at target concurrency.
3. Confirm first-attempt results and all retries.
4. Review failure rate, duration, and evidence.
5. Remove quarantine and enable the normal gate.
6. Run the new pipeline to verify policy took effect.
7. Monitor post-restore.

**Deliverable:** restore decision and before/after evidence.

## 16. Investigation Closure Report Template

```yaml
flaky_test_case:
  test_id: UI-CHK-142
  status: restored
  classification: test_defect
  root_cause: shared_customer_fixture_between_workers

  detection:
    first_attempt_failures: 5
    first_attempt_executions: 80
    observed_failure_rate: "6.25%"
    retry_passes: 4

  quarantine:
    used: true
    id: Q-CHK-014
    scope: pull-request/ci-staging/checkout-ui
    owner: team-checkout
    expired_or_removed_at: "2026-12-16T10:00:00Z"

  remediation:
    change: unique_customer_namespace_per_worker
    pull_request: PR-482
    verified_at: "2026-12-16T09:30:00Z"

  verification:
    protocol: "same seed, 4 workers, repeated execution"
    attempts: 60
    first_attempt_failures: 0
    evidence:
      - verification-report.xml
      - browser-trace-summary.txt

  restore:
    gate_enabled: true
    restore_run: run-restore-482
    owner_approval: qa-lead
```

This is a report template, not actual results. Only mark restored once the test has rerun on the normal gate with evidence. If failures remain or verification is insufficient, status must be verification_pending or quarantined.

## 17. Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Retrying until pass | Masks first-attempt failures | Save raw results for every attempt |
| Calling every timeout flaky | Can miss product/infrastructure defects | Triage by signature and evidence |
| Quarantining an entire suite | Hides unrelated failures | Scope by test ID and condition |
| Quarantining without expiry | Test remains out of gate indefinitely | Owner, deadline, and review |
| Stopping test runs when quarantined | Loses recovery visibility | Observation lane |
| Unconditionally raising timeouts | Masks degradation and slows CI | Measure latency and set behavior-based deadlines |
| Changing multiple variables at once | Unable to pinpoint cause | One-variable experiments |
| Running only standalone test | Misses order/shared-state issues | Rerun suite/suspect sequence |
| Removing quarantine after one pass | Fix may not be durable | Repeated verification |
| Closing issue upon merge | Stability not yet proven | Close after restore evidence |
| Not saving first-attempt artifacts | Loses key evidence | Upload artifacts before retry |
| Merging waived into passed | Misreports quality | Keep raw result and decision separate |

## 18. Operational Checklist

**Detection and evidence**
- [ ] Have test ID, Test Run ID, and Attempt ID.
- [ ] First-attempt failure is preserved.
- [ ] Have commit, runner, browser, dependency, and fixture metadata.
- [ ] Have appropriate logs, reports, traces/screenshots.
- [ ] Secrets and sensitive data are redacted.

**Triage and experiments**
- [ ] Preliminary classification and owner assigned.
- [ ] Hypotheses recorded separately from root cause.
- [ ] Have baseline and control variables.
- [ ] Each experiment varies one primary variable.
- [ ] Have per-attempt results and sample counts.
- [ ] Documented statistical limits and uncontrolled variables.

**Quarantine and remediation**
- [ ] Quarantine matches only necessary test/conditions.
- [ ] Have ticket, owner, approver, and expiry.
- [ ] Have mitigations and observation lane.
- [ ] Raw failures remain visible.
- [ ] Fix addresses cause per evidence.
- [ ] Acceptance criteria are measurable.

**Verification and restoration**
- [ ] Repeated execution ran under failure-inducing conditions.
- [ ] Target concurrency and test ordering verified.
- [ ] Fixture cleanup and isolation verified.
- [ ] Before/after evidence saved.
- [ ] Normal gate re-enabled on new run.
- [ ] Quarantine removed and audit trail updated.
- [ ] Post-restore monitoring window active.

Flaky test management ends when the test has been restored to the quality gate with strong evidence, not when the pipeline happens to turn green on retry. Preserve first-attempt failures, pinpoint trigger conditions with controlled experiments, quarantine narrowly with an expiry, fix the root cause, and verify under the same conditions that previously broke the test. Monitor post-restore to catch recurrences and maintain full history for future investigations.
