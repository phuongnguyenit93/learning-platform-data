# Restoring a Test to the Required Suite After Verification

A flaky or unreliable test is sometimes temporarily removed from the quality gate to avoid blocking pipelines with unclassifiable results. Quarantine helps teams continue receiving signals from stable tests, yet it also narrows protection. Excluded tests may cover critical business flows; if left outside the required suite for too long, new regressions can pass through CI undetected.

Restoring a test to the required suite must rely on evidence that the root cause of instability has been fixed and that the test runs stably under representative conditions. Never merely remove a quarantine label after a single pass. Re-verify data, execution order, parallelism, environment, retries, cleanup, and artifacts; then return the test to the quality gate via a process with ownership, criteria, and observability.

## 1. Quarantine is a temporary measure

Quarantine is a management state for tests not yet reliable enough for mandatory gates. Tests may still execute standalone, nightly, or in non-blocking jobs to continue gathering data.

Quarantine may be appropriate when:

- A test exhibits unstable results and is under investigation.
- An environment or dependency temporarily fails execution prerequisites.
- A test is being rewritten due to major product changes.
- A harness defect prevents the test from yielding reliable results.

Quarantine must not become the default home for hard-to-fix or frequently failing tests. Every quarantined test needs a reason, accountable owner, start date, review deadline, and restoration plan. If the test covers a critical feature, the team must record reduced protection risk and establish interim controls.

Clearly distinguish three concepts:

- **Quarantine:** test still exists and may keep running in a separate lane, without blocking the main quality gate.
- **Skip:** test is not executed during a run or under configuration conditions.
- **Delete:** test is removed from the codebase or registry. This is a test-scope change requiring its own justification and review.

Never delete tests just to turn a pipeline green. If a test became obsolete because the feature no longer exists, handle it as a test-scope change and record that decision; if the test still protects needed behavior, the goal is to fix and restore it.

## 2. Lifecycle from quarantine to required

A typical workflow includes these states:

```mermaid
flowchart TD
    A[Required test exhibits unstable failures] --> B[Time-bound quarantine]
    B --> C[Investigate and fix root cause]
    C --> D[Controlled verification run]
    D --> E{Meets stability criteria?}
    E -->|Not yet| C
    E -->|Yes| F[Candidate: run alongside gate]
    F --> G{Candidate results pass?}
    G -->|No| C
    G -->|Yes| H[Return to required suite]
    H --> I[Post-restoration monitoring]
    I --> J{Relapse occurs?}
    J -->|Yes| B
    J -->|No| K[Continue periodic monitoring]
```

| State | Meaning | Transition condition |
|---|---|---|
| `required` | Test is part of the mandatory gate | Active gate criteria and configuration apply |
| `quarantined` | Test temporarily does not block the main gate | Reason, owner, start date, and review deadline exist |
| `investigating` | Identifying root cause or fixing test/product | Investigation hypothesis and evidence exist |
| `verification` | Running post-fix verification campaign | Plan covers seed, order, workers, and environment |
| `candidate` | Test runs in the pipeline without yet blocking merge | Passed initial verification; under live CI observation |
| `restored` | Test returned to mandatory gate | Approval, gate config, and linked evidence exist |

State names may differ in your test management system. What matters is preserving transition history and evidence for every decision.

## 3. Confirming the quarantine reason has been resolved

Before running verification, revisit the original defect or quarantine ticket. Confirm whether the root cause was proven or remained only a hypothesis.

Check common cause categories:

- **Timing:** fixed sleeps, overly tight timeouts, faulty polling, or incomplete asynchronous work.
- **Order dependency:** test relies on data, sessions, configs, or global state left behind by another test.
- **Concurrency:** multiple workers mutating the same data or sharing ports, queues, accounts, files, or connection pools.
- **Environment:** mismatched browser/runtime versions, locale/timezone, feature flags, network, resource limits, or sandbox services.
- **Test design:** ambiguous selectors, assertions checking intermediate states, unstable fixtures, or incomplete teardown.
- **Product defect:** actual product behavior exhibits races, timeouts, data loss, or inconsistent responses.

A trustworthy fix must resolve the confirmed root cause. For instance, if a test failed because two workers mutated the same account, merely increasing timeouts will not resolve data collisions. If a test failed due to asynchronous backend updates, wait on the business state or completion event per contract rather than waiting an arbitrary fixed duration.

If a test was quarantined due to environment unavailability, verify health checks, dependencies, and deployment prerequisites prior to returning it. If product behavior changed and the test became inaccurate, update the test to match new requirements or propose a replacement; never mark an outdated scenario as stable.

## 4. Verifying the test standalone before re-entering the suite

First, run the test standalone with clean fixtures against the build containing the fix. The goal is confirming the test prepares its own data, validates outcomes independently, and cleans up its resources.

Verify:

- Test runs standalone from a defined initial state.
- Fixtures use unique IDs or per-run/per-test namespaces.
- Test does not depend on execution order relative to other tests.
- Assertions check meaningful final states rather than unstable intermediate content.
- Promises, listeners, timers, browser contexts, and background processes are properly managed.
- Teardown runs even when assertions fail and is safe to invoke repeatedly.
- Timeouts allow realistic CI variance without masking hung operations.
- Pass/fail results emit messages and artifacts sufficient for investigation.

Run standalone multiple times under identical conditions to test baseline repeatability. Then run with the previously failing data seed and boundary seeds. If a test passes only inside a suite or relies on data created by another test, it is not ready for restoration.

## 5. Verifying execution order and seeds

A test returning to the gate must not depend on a lucky ordering. Verification campaigns should include:

1. Default runner order.
2. Exact order that previously triggered the failure.
3. Reversed order or placing the test right before/after previously interfering tests.
4. Several randomized orders with recorded seeds.
5. Previous failing data seeds.
6. Baseline and boundary data seeds matching the behavior under test.

Keep `data_seed` and `order_seed` separate. Data seed governs fixtures; order seed governs test scheduling. If both share one random stream, changing order alters data too, obscuring root cause analysis.

Save the actual executed test list alongside seeds. Never rely solely on seed values, since runner versions or shuffle algorithms can vary across releases.

## 6. Verifying across multiple parallelism levels

Sequential execution checks order dependencies; parallel execution exposes shared state and race conditions. Select worker counts aligned with real CI configuration and dependency capacity.

| Level | Verification target | Evidence to inspect |
|---|---|---|
| 1 worker | Test is stable without concurrent contention | Per-run outcomes, fixture state, and cleanup |
| 2 workers | Surface basic inter-test conflicts | Worker IDs, shared resources, requests, and write timestamps |
| Standard CI level | Verify the exact configuration used in quality gates | Duration, retries, timeouts, CPU/RAM, and dependency latency |
| Controlled high load | Check resource limits and concurrency | OOM, throttling, connection pools, queue depth, and race errors |

You do not need to force every test to run at maximum load if that is not a supported configuration. However, tests previously quarantined due to races must be verified at concurrency levels relevant to the original bug. Passing on one worker while failing under expected CI parallelism blocks restoration.

If a shared resource cannot be isolated, document the limitation and configure narrowly scoped serialization. Sequential execution can be valid when it reflects a well-understood architectural constraint, provided pipeline duration impact is accounted for and approved.

## 7. Verifying in a realistic CI environment

A test may pass on developer machines yet fail in CI due to differences in browsers, OSes, containers, CPU quotas, networks, or dependencies. Prior to restoration, run on runner types and environments closely matching the real gate.

Information to pin or record:

- Commit SHA, build ID, and artifact/image digest.
- Runtime, browser, and driver versions.
- OS or container image.
- Locale, timezone, encoding, and feature flags.
- Workers, shards, job concurrency, and timeouts.
- Fixture data, seeds, and namespaces.
- Dependent service versions, health checks, and quotas.

If a test applies only to a single browser or environment, document that scope. Never generalize results from Chromium to WebKit or from staging to production without valid evidence.

## 8. Setting acceptance criteria before verification

Criteria must be agreed upon prior to the campaign to avoid lowering standards after seeing results. Reference criteria set:

- Original quarantine cause identified and resolved or replaced via reviewed decision.
- Test passes with the previously failing seed and order.
- Test passes across representative execution orders and selected data seeds.
- Test passes at expected CI parallelism.
- Zero passes rely solely on retries during critical verification campaigns; all attempts preserved.
- No unplanned skips, blocks, or aborts without documented resolution.
- Zero fixture leaks, duplicate data, cleanup errors, or dangling background tasks.
- Duration and resource consumption remain within operational thresholds.
- Logs, reports, and artifacts suffice to reproduce any failure.
- Owner, QA, and quality gate owner reviewed results.

No single fixed run count fits every test. Choose counts based on prior failure frequency, criticality, reproduction difficulty, cost, and condition coverage. Critical tests or rare concurrency bugs demand broader campaigns and longer observation. Record run counts, tested conditions, and conclusion boundaries.

## 9. Promoting the test to candidate state

After passing initial verification, promote the test to candidate status to run alongside real pipelines without blocking merges yet. This stage tests conditions hard to simulate in isolated campaigns: real load, concurrent jobs, staging data, CI scheduling, and interactions with other tests.

During candidate stage:

- Run the test inside the intended target job or suite.
- Record outcomes like a normal test, including first attempts and retries.
- Never ignore failures; triage fail, error, blocked, or aborted by root cause.
- Monitor run counts, first-attempt pass rate, duration, and resource metrics.
- Compare against other stable tests in the same job to spot shared environment issues.
- Set a candidate deadline and restoration decision-maker.

Candidate status must not drag on indefinitely. If the test keeps failing, return to investigation or revise the plan; if criteria are met with sufficient observation, proceed with restoring to the mandatory gate.

## 10. Restoring to the mandatory quality gate

Once sufficient evidence exists, update the registry or CI configuration so the test re-enters the mandatory set. Make changes through review and confirm pipelines genuinely execute the test.

Steps:

1. Verify test ID and display name match the verified test.
2. Remove the quarantine status or gate-exclusion tag.
3. Ensure the test is selected in mandatory pull-request or release jobs.
4. Confirm the test is not dropped by `grep`, filters, path patterns, tags, allowlists, or environment conditions.
5. Confirm reports contain a record for the test and its status is not unexpectedly skipped/blocked.
6. Confirm branch protection or required checks wait on the exact job running the test.
7. Run a live pipeline to prove configuration changes took effect.
8. Archive the gate config commit, run ID, and first post-restoration outcome.

Removing a quarantine tag in code alone is insufficient. The test might still not run due to job filters, test selection, sharding, or branch protection settings. Conversely, the test might run while its job is absent from required checks. Verify both sides: runner executes the test, and the CI platform enforces its outcome in the gate.

## 11. Example state management in a registry

A simple registry can store gate status and quarantine metadata:

```yaml
tests:
  - id: profile.save.unicode-name
    gate: required
    owner: profile-team
    tags:
      - regression
      - profile

  - id: checkout.concurrent-reservation
    gate: quarantined
    owner: checkout-team
    quarantine:
      reason: shared-inventory-race
      defect: QA-1842
      started_at: 2026-11-20
      review_by: 2026-12-18
      verification_run: null
```

This is an illustrative structure, not a standard schema of Jest, Playwright, or any CI platform. If your test management tool provides dedicated quarantine fields, prefer the authoritative source rather than duplicating registries. Upon restoration, update `gate` to `required`, record restoration date, and link the verification run per your project's schema.

## 12. Verifying pipelines do not report false greens

A restored test that does not actually run creates the illusion of restored protection. After updating the gate, verify:

- The test appears in the scheduled test list.
- The test has `test_execution_id`, status, and duration in the report.
- It is not skipped by annotations or runtime conditions.
- It is not filtered out by `grep`, `testPathIgnorePatterns`, tags, or shard selection.
- The job containing the test is a required check, and job failure fails the gate.
- Missing or empty reports are treated as configuration errors, not passes.
- Retries do not erase the initial failed attempt.

Minimum test count assertions or critical test lists can be added in CI. If a required test vanishes from reports, the pipeline must fail with a configuration error instead of completing green.

## 13. Post-restoration monitoring

Restoration is not the finish line. Over a defined observation window, watch the test across pull requests and scheduled runs.

Monitor:

- First-attempt pass rate.
- Counts of fail, error, timeout, abort, and retry.
- Duration p50/p95 distribution and shifts versus pre-quarantine.
- Outcomes by seed, order, worker, browser, and environment.
- Cleanup failure rates or leaked resources.
- Impact on pipeline duration and required-check failure rates.
- New defects or recurrence of old bugs.

If the test relapses, reopen investigation and re-quarantine if needed per workflow. Never erase previous restoration history; log the relapse to compare conditions and determine whether the old cause returned or a new issue emerged.

## 14. Re-quarantine rules

A restored test can turn flaky again due to product, dependency, or environment changes. Re-quarantine requires justification and boundaries:

- Log the new failure and compare against post-restoration history.
- Determine whether the test is creating gate noise or catching a real regression.
- If temporary removal from the gate is needed, record reason, owner, defect, and a new review deadline.
- Assess coverage loss risk; apply replacement tests or time-bound manual checks where appropriate.
- Create a new restoration plan and never auto-extend quarantine without review.

A single isolated failure does not necessarily warrant immediate re-quarantine. Classify states accurately: consistent assertion failures may be regressions that should block; environment outages may mark jobs blocked; tests cancelled after starting are aborted; inconsistent results under equivalent conditions signal flakiness. Base decisions on impact and evidence.

## 15. Roles and responsibilities

| Role | Responsibility |
|---|---|
| Test owner | Fix test, fixtures, data, assertions, and cleanup; prepare verification plan |
| Developer/component owner | Fix related product defects or dependencies |
| QA/verification owner | Review criteria, run retests/regressions, and verify evidence |
| CI/platform owner | Ensure test scheduling, artifact archival, and proper required-check config |
| Quality gate owner | Approve restoration or re-quarantine per policy |

In small teams, one person may cover multiple roles, yet final decision accountability must be explicit. Never leave a test in candidate or quarantined status without an owner.

## 16. Metrics for managing quarantine and restoration

Track metrics to see which tests remain excluded long, whether restorations succeed, and whether gates lose coverage.

| Metric | Meaning |
|---|---|
| Active quarantined tests | Size of coverage temporarily excluded from the gate |
| Quarantine age | Duration tests stay outside the gate; detects neglected tests |
| Overdue quarantines | Count of tests past review deadline or lacking owners |
| Time to restore | Duration from quarantine to returning to `required` |
| Post-restore first-attempt pass rate | Stability after restoration |
| Re-quarantine rate | Share of tests quarantined again after restoration |
| Required coverage | Share of critical tests executed in the mandatory gate |
| Gate duration impact | Pipeline runtime effect of restored tests |

Define denominators and time windows explicitly. For example, first-attempt pass rate should exclude retries from initial outcomes while reporting retry counts separately. Never count quarantined tests as passing; coverage reports must make excluded tests explicit.

## 17. Pre-restoration checklist

- [ ] Original quarantine reason identified with evidence.
- [ ] Root cause fixed or replacement decision reviewed.
- [ ] Test runs standalone with clean fixtures and self-cleanup.
- [ ] Failing data seeds and boundary seeds verified.
- [ ] Default, reversed, and seeded random orders verified.
- [ ] Sequential execution and expected CI parallelism verified.
- [ ] Test passes on target environments, browsers/runtimes, and dependencies.
- [ ] No passes rely solely on retries; first attempts retained.
- [ ] Artifacts and metadata suffice to reproduce any failure.
- [ ] Owner and quality gate approver confirmed.
- [ ] Quarantine tags/filters/registry entries removed within exact scope.
- [ ] Test actually appears in required jobs and branch protection.
- [ ] Post-change pipeline executed and report confirmed to contain the test.
- [ ] Post-restoration monitoring plan and re-quarantine criteria established.

Restoring a test to the required suite after verification brings coverage back while preserving CI signal quality. When quarantine is time-bound, root causes are fixed, tests are verified across seeds/orders/concurrency, and pipelines prove the test truly sits inside required checks, teams gain stronger confidence in quality gates and catch future regressions earlier.
