# Failure Rate, Flaky Rate, and Post-Retry Pass Rate

In test operations, a green run alone is not enough to conclude that a test suite is reliable. A test may fail on the first attempt and then pass on retry; the pipeline might succeed, yet the initial signal still indicates instability that needs investigation. Conversely, a test that fails consistently is usually a sign of a product bug, a test bug, or a misconfiguration.

This lesson belongs to **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**: organizing reproducible test runs, recording results and evidence, analyzing failures, managing defects, maintaining the test suite, and integrating metrics into CI/CD. The three core metrics that must be read together are failure rate, flaky rate, and post-retry pass rate.

After this lesson, practitioners will be able to:

- Distinguish consistent failures, execution errors, and unstable tests (flaky tests).
- Define the numerator, denominator, and observation scope for each metric.
- Read pre-retry and post-retry results without losing track of the first failure.
- Use metric trends to prioritize investigation, defect resolution, and pipeline improvements.

## 1. Three Metrics Answering Three Different Questions

### Failure rate

Failure rate indicates how many tests did not pass within a defined run scope. However, the word "failure" can refer to an assertion failure in the product or test, or it can include environment errors that prevented the test from reaching the verification step. Therefore, operational reporting should separate at least two outcomes:

- **FAIL**: the test executed and the verification condition was not met, such as an actual value differing from expected.
- **ERROR**: the test could not complete due to an execution error, such as a runner disconnecting, the environment not being ready, or a dependent service failing to start.

Both `FAIL` and `ERROR` are non-passing outcomes of a run, but they require different handling. `FAIL` usually calls for checking the product, test, or test data. `ERROR` usually calls for checking the environment, configuration, runner, and dependent services. Some systems combine them into a failed status; if so, reports should still capture the detailed reason so it can be analyzed.

### Flaky rate

A **flaky test** is a test that produces inconsistent outcomes across executions under comparable conditions, even though product code, test version, configuration, and input data did not change in a way that explains the difference. The same test sometimes producing PASS and sometimes FAIL or ERROR without relevant changes is a signal requiring investigation.

Flaky rate measures how prevalent unstable tests are in the test suite. It helps answer the question: *How many tests in the observed scope are producing inconsistent results?*

A single FAIL followed by a PASS on retry is a **suspected flaky signal**, not yet sufficient proof. The retry may have run on a different runner, used different data, encountered a different environment state, or happened to execute after a service recovered. Equivalent runs and accompanying evidence must be checked before labeling a test flaky.

### Post-retry pass rate

Post-retry pass rate measures how often tests that did not pass on the first attempt pass on retry under the chosen retry policy. This metric shows how many cases retries are recovering, but it does not prove the initial failure was harmless.

If post-retry pass rate is high while flaky rate is also high, the pipeline may routinely be masking unstable tests. If post-retry pass rate is low, the failure may be consistently reproducible or retries are not addressing the underlying cause. Read these metrics alongside failure types and test criticality.

## 2. Standardizing Data Before Calculation

To compare metrics across runs, the system must store results per **test case and per attempt**. Do not overwrite the first-attempt result with the retry result. Each attempt must remain linked to the same test case and the same CI run.

A result record should include at least the following fields:

| Field | Meaning |
| --- | --- |
| `run_id` | Identifier of the pipeline or test suite run. |
| `test_case_id` | Stable identifier of the test case across runs. |
| `attempt_no` | Execution attempt sequence number, starting at 1. |
| `outcome` | `PASS`, `FAIL`, `ERROR`, `SKIP`, or `CANCELLED`. |
| `failure_type` | Cause classification, e.g., assertion, timeout, network, runner, or test data. |
| `commit_sha` | Source revision under test. |
| `environment` | Environment, service versions, configuration, and relevant platform. |
| `runner_id` | Machine or worker executing the test. |
| `started_at`, `duration` | Start timestamp and attempt duration. |
| `artifact_refs` | Links to logs, screenshots, traces, reports, and diagnostic data. |
| `retry_reason`, `retry_policy` | Reason for retry and version of the retry policy. |

Status conventions must be consistent. `SKIP` indicates a test intentionally bypassed; `CANCELLED` indicates a run aborted before reaching a final outcome. These two statuses are typically excluded from pass/fail rate denominators, but they must be counted and reported separately to catch excessive suite skipping. Do not automatically convert `ERROR` into `FAIL` or vice versa without explicit classification rules.

Before comparing, define the scope clearly: a pipeline, a commit, a branch, an environment, a platform, or a time window. Do not mix results from different suites or environments into one rate unless the differences are accounted for.

## 3. Formulas and Denominators

Organizations may choose different definitions. What matters is naming metrics clearly, publishing the numerator and denominator, and keeping definitions consistent over time. The formulas below are calculated per **test case**, not by counting each attempt as an independent test.

| Metric | Formula | How to read |
| --- | --- | --- |
| First-attempt assertion fail rate | `Tests with attempt 1 = FAIL / Tests with attempt 1 = PASS or FAIL × 100%` | Measures assertion failure rate among tests that produced an assertion outcome. `ERROR` is tracked separately. |
| First-attempt execution error rate | `Tests with attempt 1 = ERROR / Tests with attempt 1 = PASS, FAIL, or ERROR × 100%` | Measures the share of tests unable to complete due to execution errors out of all tests with outcomes. |
| First-attempt non-pass rate | `Tests with attempt 1 = FAIL or ERROR / Tests with attempt 1 = PASS, FAIL, or ERROR × 100%` | Shows the broader non-passing rate, combining both assertion failures and execution errors. |
| Flaky test prevalence | `Confirmed flaky test cases / Eligible observed test cases × 100%` | Measures the proportion of unstable tests within the set of tests having enough comparable runs. |
| Post-retry pass rate | `First-attempt non-pass tests with final outcome after retry = PASS / First-attempt non-pass tests that were retried × 100%` | Measures recovery rate specifically among the tests that were actually retried. |
| Final suite pass rate | `Tests with final outcome = PASS / Tests with final outcome = PASS, FAIL, or ERROR × 100%` | Shows the final status of the suite after applying the retry policy. |

For flaky test prevalence, confirmation criteria must be defined. For instance, a team may require a test to be observed at least 5 times on the same commit or across commits without relevant changes, under comparable configuration and environment. The number 5 is merely a sampling policy example, not a universal threshold. Tests with insufficient observations should be marked **insufficient data**, not assumed stable by default.

Post-retry pass rate uses retried first-attempt non-pass tests as its denominator. Therefore, also report retry coverage: eligible non-pass tests that were retried divided by total eligible non-pass tests. If only a small selective subset is retried, post-retry pass rate can look better than reality.

When more than one retry occurs, define "final outcome" as the outcome of the final attempt allowed by policy. If the team wants to track "passed on any retry", give it a distinct name such as `recovered_at_any_retry` and do not mix it with final pass rate.

## 4. Calculation Example

Suppose a CI run has 1,000 test cases and the first attempt yields:

| First-attempt outcome | Test count |
| --- | ---: |
| PASS | 950 |
| FAIL | 40 |
| ERROR | 10 |
| **Total** | **1,000** |

Policy allows retrying the 40 `FAIL` tests. After retry, 26 tests reach `PASS` and 14 remain `FAIL`. The ten `ERROR` tests are not retried in this run.

From the data above:

- First-attempt assertion fail rate = `40 / (950 + 40) × 100%` = **4.04%**.
- First-attempt execution error rate = `10 / 1,000 × 100%` = **1.00%**.
- First-attempt non-pass rate = `(40 + 10) / 1,000 × 100%` = **5.00%**.
- Post-retry pass rate = `26 / 40 × 100%` = **65.00%**.
- Final suite pass rate = `(950 + 26) / 1,000 × 100%` = **97.60%**.

Twenty-six recovered tests raise the final suite status to 97.60%, yet the first run still had 5.00% non-passing tests. A report showing only the final status misses this signal. Keep both perspectives: first-attempt result quality and post-retry recovery.

Flaky test prevalence is calculated over a different observation set. For example, out of 200 test cases with at least 5 comparable runs over a 7-day window, the team confirms 8 tests alternating between PASS and FAIL without relevant changes. Flaky test prevalence is `8 / 200 × 100%` = **4.00%**. Do not take the 26 tests that passed on retry in the example above as the numerator for flaky rate: those are retried and recovered tests, not yet confirmed flaky tests.

## 5. Interpreting Metrics to Identify Root Causes

No single metric fully explains test suite health. Read trends and segment by cause:

| Signal | Possibilities to check | Investigation direction |
| --- | --- | --- |
| Assertion failures rise, flaky prevalence low | Product regression, faulty test expectations, or changed test data | Compare commits, check assertions, business requirements, and test data; file a defect if a product bug is confirmed. |
| Flaky prevalence rises, post-retry pass high | Race conditions, timing dependencies, test ordering, shared state, or unstable resources | Compare logs and traces across attempts; inspect synchronization, isolation, seeds, data, and external dependencies. |
| Execution errors rise | Runner, network, environment, configuration, or dependent service issues | Correlate runners, environment deployment times, health checks, quotas, and infrastructure logs. |
| Final pass rate high while first-attempt non-pass also high | Retries are masking instability signals | Review retry coverage, the list of retried tests, and flaky trends; do not rely solely on a final green pipeline. |
| Retry pass low, same tests keep failing | Reproducible bug or retry does not address the cause | Focus on the first failure, reproduce on the same commit and data, and fix either the product or the test. |

Sliced analysis is usually more informative than a single overall number. Break down by test suite, test case, functional group, branch, commit, OS, browser, runner, environment, failure type, and owner. If failures occur only on one runner or platform, aggregate numbers can dilute the signal.

When run counts are small, display both counts and percentages. For example, 1 flaky test out of 10 is 10%, and 100 flaky tests out of 1,000 is also 10%; the scale and impact differ. Rolling time windows can help observe trends, but keep traceability back to individual runs. When the number of tests changes substantially, note the denominator shift before concluding whether rates improved or worsened.

Do not apply the same flaky rate or failure rate threshold across every project. Establish a baseline from historical data, define acceptable levels based on suite criticality and release risk, and then set alert thresholds, owners, and resolution SLAs. For tests protecting payment, authorization, or critical data flows, a single unstable failure may warrant high priority even if the overall rate is low.

## 6. Retries in CI/CD Workflows

Retries are a mechanism to aid diagnosis and mitigate transient disruptions. If retries are unbounded or do not preserve per-attempt results, they lengthen pipelines and cause the team to lose sight of initial failures.

An operationally sound retry policy needs the following principles:

1. **Classify before retrying.** Only retry cases permitted by policy, such as transient infrastructure errors or tests flagged for stability monitoring. Critical, reproducible assertion failures must be investigated immediately; do not retry every test by default.
2. **Cap retry counts.** Set explicit maximum retry counts and wait intervals. Do not allow unlimited retries or loops that lengthen pipelines uncontrollably.
3. **Preserve evidence.** Store outcomes, logs, traces, screenshots, seeds, configuration, and runner info for every attempt. Retry results must never overwrite the first attempt.
4. **Keep conditions comparable.** Record commit, test version, configuration, data, and environment. If a retry switches runners or restarts services, log that change to avoid misinterpreting causes.
5. **Route unstable tests into an owned workflow.** A test may be temporarily quarantined if it causes severe noise, provided the reason, owner, review deadline, and reinstatement criteria are recorded. Do not delete critical tests just to keep pipelines green.
6. **Define transparent pipeline states.** Report `passed on first attempt`, `passed after retry`, `failed`, and `execution error` separately. Release-blocking rules must weigh criticality and project quality policies; passing on retry does not automatically turn an initially failing run into a clean run.

For example, a pipeline may allow one retry for transient network errors while tagging successful retries as `passed after retry`. For assertion failures in critical business flows, the pipeline retains an investigate-required status or blocks release per team rules. Regardless of policy, reports must show which tests retried and why.

## 7. Workflow for Handling Flaky Tests and Defects

When an unstable test is detected, handle it through a traceable workflow:

1. **Confirm the signal.** Check the test case, observation count, commit, environment, and per-attempt statuses. Rule out code or data changes between runs.
2. **Collect evidence.** Save logs, stack traces, screenshots, videos or traces, relevant requests/responses, random seeds, timestamps, runner details, and configuration.
3. **Reproduce under control.** Rerun the same commit with the same configuration and data. If possible, repeat in a clean environment and vary one factor at a time to isolate the source of noise.
4. **Classify the cause.** Determine whether it is a product defect, test defect, data issue, environment issue, or infrastructure issue. A timeout can be either a product bug or a runner issue; evidence is needed before classifying.
5. **Create and link a defect.** Document reproduction conditions, expected vs. actual results, impact scope, evidence, severity, and related tests. Link the defect to the run ID and commit for traceability.
6. **Fix and verify.** Address the root cause, run targeted tests, run related regressions, and observe multiple executions under comparable conditions. Do not verify with a single PASS alone.
7. **Close on evidence.** Update defect status, lift quarantine when exit criteria are met, and monitor flaky prevalence and retry rate post-fix to confirm sustained improvement.

Common root causes include fixed sleeps instead of conditional waits, race conditions, shared data, test ordering dependencies, incomplete cleanup, external service dependencies, resource limits, system clock behavior, and unrecorded random seeds. Fixes should target the cause: conditional waits, data isolation, state cleanup, appropriate dependency mocks, and seed logging for reproduction.

## 8. Integrating Metrics into Dashboards and Operational Cadence

Dashboards should help on-call staff or owners quickly answer: what changed, when did it start, which tests are affected, and who is handling it? A useful tracking view typically includes:

- First-attempt assertion fail, execution error, and non-pass rates per pipeline run.
- Flaky test prevalence over a time window, alongside the number of eligible observed tests.
- Post-retry pass rate, retry coverage, and attempts generated.
- Final suite pass rate alongside counts of PASS, FAIL, ERROR, SKIP, and CANCELLED.
- List of flaky or repeatedly failing tests, links to logs and defects, owners, and issue age.
- Filters by commit, branch, suite, platform, runner, and environment.

In each operational review, compare against baseline, inspect sudden spikes, identify the top contributing tests or environments, and assign owners and due dates. Whenever retry policies, runners, suite structure, or denominator calculations change, annotate the change timestamp so readers understand discontinuities in the charts.

Do not game metrics by removing hard tests, increasing retries indefinitely, or changing formulas mid-period. The goal is to increase the trustworthiness of test signals and shorten root-cause analysis time while preserving regression-detection capability. A fast, green pipeline that hides bugs fails that goal.

## 9. Example Aggregation Query by Test Case

The illustrative SQL below assumes a `test_attempts` table with one row per attempt and fields `run_id`, `test_case_id`, `attempt_no`, and `outcome`. Table names, syntax, and filter rules should be adapted to your actual system. The query keeps the first and final results separate for each test in a run:

```sql
WITH ranked_attempts AS (
    SELECT
        run_id,
        test_case_id,
        attempt_no,
        outcome,
        ROW_NUMBER() OVER (
            PARTITION BY run_id, test_case_id
            ORDER BY attempt_no ASC
        ) AS first_rank,
        ROW_NUMBER() OVER (
            PARTITION BY run_id, test_case_id
            ORDER BY attempt_no DESC
        ) AS last_rank
    FROM test_attempts
    WHERE run_id = :run_id
),
per_test AS (
    SELECT
        test_case_id,
        MAX(CASE WHEN first_rank = 1 THEN outcome END) AS first_outcome,
        MAX(CASE WHEN last_rank = 1 THEN outcome END) AS final_outcome,
        MAX(attempt_no) AS attempt_count
    FROM ranked_attempts
    GROUP BY test_case_id
)
SELECT
    COUNT(*) AS tests_with_result,
    SUM(CASE WHEN first_outcome = 'FAIL' THEN 1 ELSE 0 END)
        AS first_attempt_failures,
    SUM(CASE WHEN first_outcome = 'ERROR' THEN 1 ELSE 0 END)
        AS first_attempt_errors,
    SUM(CASE
        WHEN first_outcome IN ('FAIL', 'ERROR') AND attempt_count > 1
        THEN 1 ELSE 0
    END) AS retried_non_pass_tests,
    SUM(CASE
        WHEN first_outcome IN ('FAIL', 'ERROR')
         AND attempt_count > 1
         AND final_outcome = 'PASS'
        THEN 1 ELSE 0
    END) AS passed_after_retry,
    SUM(CASE WHEN final_outcome = 'PASS' THEN 1 ELSE 0 END)
        AS final_passes
FROM per_test
WHERE first_outcome IN ('PASS', 'FAIL', 'ERROR');
```

The aggregated output provides the base counts to calculate rates using the formulas above. Before using it for official reporting, check whether the data contains duplicate attempt sequence numbers, how cancelled tests are handled, and whether `ERROR` is eligible for retry under policy. Flaky test prevalence requires multi-run history and flaky confirmation rules; it cannot be derived completely from a single `run_id`.

## 10. Operational Checklist

- [ ] Definitions of PASS, FAIL, ERROR, SKIP, and CANCELLED are agreed upon.
- [ ] Each attempt has an identifier and is stored independently; the first attempt is never overwritten.
- [ ] Dashboards display first-attempt results, post-retry results, and final results separately.
- [ ] Numerators, denominators, time windows, and suite scopes are explicitly published.
- [ ] Flaky tests are confirmed only after sufficient observations under comparable conditions.
- [ ] Retries have clear eligibility criteria, retry caps, reasons, and owners.
- [ ] Logs, traces, seeds, configurations, runners, and defect links are retrievable.
- [ ] Quarantined tests have an owner, review deadline, and reinstatement criteria.
- [ ] Trends are analyzed by suite, commit, environment, and platform; policy changes are recorded.

When metrics are consistently defined and linked to per-attempt evidence, teams can distinguish product regressions from test or environment instability, evaluate the true effect of retries, and prioritize maintenance where it matters. What needs monitoring is not just whether the final pipeline turns green, but the reliability and reproducibility of the entire testing process.
