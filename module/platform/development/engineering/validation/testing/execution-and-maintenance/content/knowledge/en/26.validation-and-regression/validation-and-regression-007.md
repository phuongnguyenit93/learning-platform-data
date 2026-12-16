# Comparing pre-fix and post-fix results

After fixing a defect, the team needs to verify that the target bug has been resolved and that the change has not introduced new bugs. Comparing pre-fix and post-fix results helps answer both questions with traceable data.

A comparison is valid when both runs share sufficiently comparable scope and conditions. The baseline is the pre-fix result; the candidate is the post-fix result. The team must preserve test identities, commits, configurations, data, environments, and attempt histories to explain every change. Conclusions must rest on per-test-case status transitions, not solely on total pass counts or an aggregate percentage.

## 1. Goals of comparison

Pre/post-fix comparison serves four goals:

- Confirm the target defect: tests reproducing the pre-fix bug must check the fixed behavior and yield the expected outcome post-fix.
- Detect regressions: tests that previously passed but fail or error post-fix must be investigated.
- Evaluate stability: distinguish real changes from flaky tests, environment errors, or inconsistent data.
- Preserve evidence: link results to commits, builds, test versions, configurations, and artifacts for reproducibility.

A fix is considered verified only when evidence matches the risk scope. A passing target test is a necessary signal, yet insufficient to conclude the entire change is safe.

## 2. Terminology and roles

| Term | Meaning |
| --- | --- |
| Baseline | Test results on the version before applying the fix |
| Candidate | Test results on the version containing the fix under evaluation |
| Targeted verification | Focused tests confirming the specific defect is fixed |
| Regression suite | Group of tests checking whether existing behaviors remain intact after the change |
| Test identity | Stable identifier of a test case used to match results between two runs |
| Attempt | A single execution of a test case; multiple attempts may exist due to retries |
| Environment fingerprint | Environment signature containing versions and configs affecting outcomes |
| Outcome transition | Status change of the same test from baseline to candidate |

Baseline and candidate are two separate runs. Never pull an arbitrary old report as a baseline without knowing which commit, test selection, and environment produced it.

## 3. Conditions for a fair comparison

Before executing, identify conditions that must stay identical. Ideally, only the code containing the fix changes; all other factors must stay stable or be documented as intentional differences.

| Factor | What to reconcile | Risk if different |
| --- | --- | --- |
| Test selection | Same test IDs and mandatory scope | Differing denominators skew rates |
| Test version | Same test definitions, assertions, and fixtures | Modified tests can alter outcomes even if the product is unchanged |
| Commit/build | Record base commit and candidate commit | Unable to identify which change is being evaluated |
| Environment | OS, runtime, container image, browser, driver, database | Underlying differences can trigger or mask bugs |
| Configuration | Feature flags, locale, timezone, endpoints, timeouts | Behavior can shift due to configuration |
| Test data | Dataset, seed, tenant, records, and initial state | Tests read different data |
| Dependencies | Service versions, mocks, queues, and API contracts | Results influenced outside the fix |
| Execution policy | Parallelism, timeouts, retries, and ordering | Schedule shifts can expose or hide race conditions |

If a factor cannot be kept identical, record both baseline and candidate values, the reason for the change, and expected impact. Do not treat two runs as a direct comparison when test scope or baseline conditions differ without accounting for those differences.

## 4. Establishing the pre-fix baseline

A solid baseline should be captured before applying the fix or taken from a stored run with full metadata. Reference workflow:

1. Lock the base commit and test suite version.
2. Select defect reproduction tests and related regression groups.
3. Prepare deterministic environment, data, and configuration.
4. Run tests and save raw results alongside artifacts.
5. Confirm the target test actually reproduces the bug.
6. Record passed, failed, errored, skipped, and unexecuted tests.
7. Save environment fingerprint, timestamps, and run ID.

If the target test fails to reproduce the bug on the baseline, there is no strong basis for using that test to prove the fix. Investigate reproduction conditions: data, timing, feature flags, dependencies, operation order, or environment. Do not manually assign baseline as `FAIL` merely because a defect is logged in the tracker.

If taking a baseline from CI history, inspect the original report and corresponding commit. A dashboard screenshot showing only pass/fail totals is rarely enough to match test cases or evaluate attempts.

## 5. Selecting post-fix test scope

Scope should include both target tests and tests at risk of impact:

- Tests directly reproducing the defect and error input variants.
- Tests for normal behavior of the same feature.
- Boundary, empty data, limit, invalid value, and error condition tests.
- Tests for shared modules or components altered by the fix.
- Tests for business flows traversing the modified component.
- Integration tests with APIs, databases, queues, or dependent services if touched by the change.
- Smoke/regression suites matching impact level and release risk.

Use dependency graphs, changed file lists, call paths, contracts, and defect history to define the impact area. If a fix modifies a shared function, do not run tests for only one caller; inspect other callers too.

Clearly record which tests are mandatory scope, supplemental runs, and unexecuted. Never expand or shrink the denominator after seeing results just to improve pass rates.

## 6. Pre-fix and post-fix comparison workflow

A workflow can follow these steps:

1. Generate the baseline on the pre-fix commit and store raw reports.
2. Confirm the baseline reproduces the target defect.
3. Apply the fix and record candidate commit/build.
4. Run targeted verification on the candidate.
5. Run the regression suite per impact scope.
6. Collect outcomes and artifacts for every test/attempt.
7. Match baseline to candidate using stable test identities.
8. Classify every outcome transition.
9. Investigate newly failed, errored, flaky, or missing-data tests.
10. Issue a `PASS`, `FAIL`, `INCOMPLETE`, or `NEEDS_REVIEW` conclusion per policy.

If targeted verification fails, do not interpret regression results as proof the fix is complete. You can still inspect the regression report to uncover additional issues, but the target defect is not yet confirmed resolved.

## 7. Matching results by test identity

Comparisons must pair the exact same test case across both runs. Prefer stable test IDs managed in the test framework or test catalog. Display names, execution order, or report positions can shift and are unreliable matching keys.

When a test is renamed or moved:

- Keep the test ID if its intent and verification scope remain identical.
- Record old/new mappings if the system forces an ID change.
- Flag newly added tests and removed tests separately.
- Do not pair two tests merely because of similar names if assertions or goals changed.
- If one test is split into multiple tests, represent a one-to-many relationship instead of fabricating a transition.

A comparison can only be calculated over comparable tests. Newly added and removed tests must be reported separately so readers understand scope changes.

## 8. Outcome transition matrix

| Baseline | Candidate | Interpretation | Action |
| --- | --- | --- | --- |
| FAILED | PASSED | Signal that the defect may be fixed | Verify assertions and evidence |
| FAILED | FAILED | Bug still reproduces | Investigate the fix or test conditions |
| FAILED | ERROR | Test did not reach final assertion | Investigate harness/environment; do not conclude fixed |
| PASSED | PASSED | Behavior remains stable | Record unchanged outcome |
| PASSED | FAILED | Potential regression | Prioritize investigation and link to diff |
| PASSED | ERROR | New execution or infra error | Determine code vs environment fault |
| ERROR | PASSED | Prior execution error no longer occurs | Do not automatically treat as defect fixed |
| ERROR | ERROR | Still lacks reliable outcome | Investigate error cause |
| SKIPPED | PASSED/FAILED | Execution conditions or policy changed | Check comparability |
| NOT_RUN | PASSED/FAILED | Only candidate has results | Report newly executed test; do not count full transition |

`FAILED` to `PASSED` is a positive signal, yet requires verifying the test still checks the right defect. `PASSED` to `FAILED` is a regression signal requiring investigation. `ERROR` is not equivalent to `FAILED` because the test may never have reached its assertion. `SKIPPED` or `NOT_RUN` provide no pass/fail proof.

## 9. Confirming the target defect

For defect confirmation tests, check:

- Baseline reproduced the exact faulty behavior described in the defect.
- Candidate ran the same test ID, same data, and same required conditions.
- Assertions check the expected business or technical outcome, not merely that a code path ran.
- The test can catch the defect again if the old bug returns.
- Related boundary cases are checked.
- No mock or fixture accidentally strips out the bug-inducing cause.
- Candidate evidence traces back to the commit containing the fix.

If a test only passes because assertions were deleted, relaxed, or skipped, that is not proof the defect is fixed. When tests change, review both product code and test code to confirm sufficient verification depth.

## 10. Detecting new regressions

A regression is previously working behavior broken by a new change. When seeing `PASSED` in baseline turn into `FAILED` or `ERROR` in candidate, investigate in order:

1. Verify both reports matched the same test ID and test definition.
2. Check commits, environment fingerprints, configs, and test data.
3. Read candidate assertion failures, stack traces, logs, and artifacts.
4. Check whether the failing test falls inside changed code or dependencies.
5. Run the test in isolation to determine reproducibility.
6. Re-run the related group under controlled conditions if flakiness or infra error is suspected.
7. Log a new regression or classify another cause based on evidence.

Do not automatically blame the fix for every newly failing test. Conversely, never dismiss a failure just because it passes on retry. Save the transition and final reason for each case.

## 11. Reconciling aggregate metrics

Aggregate metrics help spot trends but never replace per-test comparison.

Recommended metrics to report: planned tests, comparable tests, added/removed tests, per-run passed/failed/error/skipped/not run counts, fixed transitions, regressions, unresolved, incomplete, and retries/flakiness.

Pass rates require explicit denominators. They may use `PASSED + FAILED` or include `ERROR` per team policy. Whichever formula is chosen, use the exact same formula and comparable test set for both baseline and candidate. Report execution coverage separately so high pass rates do not conceal unexecuted tests.

~~~text
Execution coverage = tests with final outcome / planned in-scope tests * 100

Pass rate = passed / (passed + failed) * 100

Fixed count = count of comparable tests with FAILED -> PASSED

Regression count = count of comparable tests with PASSED -> FAILED
~~~

If test selection or test definitions changed, report the two groups separately and explain why direct comparison is invalid. Never take the difference in total pass counts as the number of defects fixed.

## 12. Example comparison of a fix

Suppose two runs share the exact same 50 test IDs and definitions. Aggregate summary:

| Transition | Test count | Meaning |
| --- | ---: | --- |
| PASSED -> PASSED | 43 | Stable behavior |
| PASSED -> FAILED | 1 | Regression needing investigation |
| FAILED -> PASSED | 3 | Three pre-fix failing tests now pass |
| FAILED -> FAILED | 1 | One failure still persists |
| ERROR -> PASSED | 1 | Prior execution error no longer appears |
| ERROR -> ERROR | 1 | Still lacks a reliable outcome |
| **Total** | **50** | |

Baseline had 44 `PASSED`, 4 `FAILED`, and 2 `ERROR`. Candidate has 47 `PASSED`, 2 `FAILED`, and 1 `ERROR`. Although total passes rose from 44 to 47, the conclusion cannot simply be that the fix succeeded: three tests moved `FAILED` to `PASSED`, one `FAILED` persists, one `PASSED` turned `FAILED`, and one `ERROR` remains unresolved.

Verify whether the target tests sit within the `FAILED` to `PASSED` group. The `PASSED` to `FAILED` test is a priority regression. `ERROR` to `PASSED` only shows the new run produced a passing outcome; inspect the old error cause before attributing it to the fix.

## 13. Handling flaky tests during comparison

A flaky test can pass on one attempt and fail on another even when code and conditions do not change. A single post-fix pass does not prove the bug is resolved if baseline or candidate was unstable.

When flakiness is suspected:

- Keep all attempts and timestamps, not just the final outcome.
- Compare logs, workers, threads, test order, seeds, and environments across attempts.
- Perform controlled repetitions on baseline and candidate if needed to establish stability.
- Separate retries after infrastructure errors from retries after assertion failures.
- Never delete initial failures when a retry passes.
- Mark `NEEDS_REVIEW` or `FLAKY` per policy if evidence is insufficient.
- Separate flaky rates from regression counts to avoid misattribution.

Do not use infinite retries to turn pipelines green. Retries are diagnostic data; they do not replace finding the root cause of instability.

## 14. Controlling data and environment

Pre/post comparisons frequently drift due to differing data or environments. To reduce risk:

- Restore databases from the same snapshot or seed version.
- Create isolated namespaces per run and test, avoiding shared records.
- Reset caches, queues, and test account states per policy.
- Record runtime, OS/container, browser/driver, and database versions.
- Record feature flags, locales, timezones, timeouts, and endpoints.
- Use deterministic mocks/fakes for external dependencies when test goals permit.
- For integration tests needing real services, check versions and health before both runs.
- Never let one run mutate underlying data for the other run.

If the candidate requires a migration or data structure change, baseline and candidate may need snapshots matching their respective schema versions. Reports must document this difference and explain how comparison validity is maintained.

## 15. Evidence to preserve

Each baseline and candidate should store run ID, build ID, commit SHA, branch, test suite version, test IDs, test selection manifest, environment fingerprint, actual configuration, dataset/seed/snapshot version, namespace, timestamps, worker ID, attempt ID, outcome, failure message, stack trace, raw report, logs, relevant screenshots/traces, retry history, and links to defect/change records.

Evidence must bind to the exact test and attempt. A screenshot lacking test ID, timestamp, or run reference makes it hard to verify whether it came from baseline or candidate.

## 16. Comparison report structure

Reports should contain both a summary and per-test details. Illustrative YAML example:

~~~yaml
comparison_id: defect-4821-fix-check
baseline:
  run_id: regression-before-4821
  commit: base-commit-sha
  environment_fingerprint: env-linux-jdk21-db16
  suite_version: suite-v12
candidate:
  run_id: regression-after-4821
  commit: fix-commit-sha
  environment_fingerprint: env-linux-jdk21-db16
  suite_version: suite-v12
scope:
  planned_tests: 50
  comparable_tests: 50
  added_tests: 0
  removed_tests: 0
transitions:
  passed_to_passed: 43
  passed_to_failed: 1
  failed_to_passed: 3
  failed_to_failed: 1
  error_to_passed: 1
  error_to_error: 1
assessment:
  targeted_defect: NEEDS_CONFIRMATION
  regression_detected: true
  comparison_status: NEEDS_REVIEW
~~~

The values above are illustrative examples only. Actual reports must point to existing raw reports and artifacts; never copy placeholder values into real data.

## 17. CI gate decisions

| Condition | Reference conclusion |
| --- | --- |
| Target tests pass, regression scope complete, no new regressions | PASS |
| Target tests still fail | FAIL |
| Baseline passing test turns failing in candidate | FAIL or NEEDS_REVIEW per severity and policy |
| Tests error/time out or critical coverage missing | INCOMPLETE |
| Outcomes oscillate across attempts with undetermined cause | NEEDS_REVIEW |
| Baseline and candidate differ in test scope or uncontrolled environment | NOT_COMPARABLE |

Gates must reflect both the target defect and regressions. If a new regression is found, do not let passing target tests overshadow the new bug. If data is insufficient for comparison, use `INCOMPLETE`/`NOT_COMPARABLE` instead of `PASS`.

## 18. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Comparing only total pass counts | Misses previously passing tests that now fail | Reconcile by test ID |
| Using a baseline with unknown commit | Unknown which change is being compared | Record run ID and commit SHA |
| Changing test selection between runs | Incomparable denominators | Record test manifests and group added/removed |
| Treating ERROR as FAILED | Confuses infra errors with product bugs | Separate execution status from outcome |
| Deleting failed attempts after retry passes | Masks flaky tests | Retain full attempt history |
| Relaxing assertions to make tests pass | Loses defect detection capability | Review assertion intent and sensitivity |
| Ignoring PASSED -> FAILED tests | Lets regressions slip through | Investigate every negative transition |
| Running on different data | Results not directly comparable | Restore seeds/snapshots and record fingerprints |
| Reporting pass rates without denominators | Creates misleading quality impressions | Publish formulas and coverage |

## 19. Pre-fix and post-fix comparison checklist

- [ ] Baseline linked to defined commit, build, and test suite version.
- [ ] Baseline reproduces the target defect or documents why it could not.
- [ ] Candidate contains the exact fix commit under evaluation.
- [ ] Test selection and test identities reconciled.
- [ ] Environment, configuration, and data are identical or differences clearly documented.
- [ ] Target test verifies the right behavior and assertions were not relaxed.
- [ ] Regression suite covers components and flows at risk of impact.
- [ ] Every `PASSED -> FAILED/ERROR` transition investigated.
- [ ] Every `FAILED -> PASSED` transition has evidence confirming the defect is fixed.
- [ ] `ERROR`, `SKIPPED`, `NOT_RUN`, and flakiness distinguished.
- [ ] Retry histories and raw artifacts preserved.
- [ ] Coverage, pass rates, and denominators published.
- [ ] Added, removed, and non-comparable tests reported separately.
- [ ] CI gates reflect target defect, regressions, and data completeness.

Pre/post-fix comparison is reliable only when baseline and candidate have explainable test identities, scopes, and execution conditions. Confirm defects using tests with suitable assertions, investigate every pass-to-fail transition, retain retry histories, and publish coverage alongside denominators. When data or environments are non-comparable, reports must state limitations clearly and avoid reporting `PASS` for unverified areas.