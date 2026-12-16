# Measuring Failure Rates by Test and Execution Condition

A test that passes sometimes and fails other times cannot be evaluated solely by the status of its most recent run. To identify flaky tests, a team must measure failure frequency across multiple executions and see which test, runner, environment, or condition concentrates the failures. Looking only at the overall suite pass rate lets stable tests mask a frequently failing one; conversely, a misbehaving runner can cause multiple tests to be misattributed to product bugs.

In test operations, failure rate is a metric requiring clear counting units, denominators, time windows, and classification rules. This lesson presents how to collect data, calculate rates by test and execution condition, interpret statistical uncertainty, identify likely causes, and turn metrics into test-suite maintenance actions.

## 1. Distinguishing Failing Tests from Flaky Tests

A single test failure is not enough to conclude a test is flaky. It might be a consistently reproducible product defect, invalid input data, an unready environment, or a runner infrastructure error. A flaky test is a test whose results vary across executions under conditions considered equivalent, or whose failure probability is unstable due to a varying factor.

Distinguishing concepts:

| Concept | Meaning | Example |
|---|---|---|
| Test failure | An execution does not meet an expected assertion or condition | API returns 500 instead of 200 |
| Flaky test | Same test yields inconsistent outcomes across equivalent runs | Same commit and data, test sometimes passes and sometimes times out |
| Infrastructure failure | Runner or infrastructure cannot complete the test in a way that evaluates the product | Runner machine disconnects before test starts |
| Product defect | Incorrect product behavior reproducible under defined conditions | A valid payload consistently causes the API to return wrong results |
| Test environment issue | Incorrect or unstable environment conditions skew results | Test database is not ready when the suite begins |

A test can simultaneously be flaky and expose a timing-dependent product defect. Therefore, do not label a failure as flaky simply to exclude it from reports. Store evidence and conditions for each run to distinguish test, product, and environment instability.

## 2. Defining Counting Units Before Calculating Rates

Before calculating, distinguish **execution** from **attempt**:

- **Execution:** A test instance executed in a specific context, such as test ID, test run, commit, environment, and dataset.
- **Attempt:** An actual try by the runner for that execution. Retries or reruns can create additional attempts.

For example, a test runs once and fails, then automatically retries and passes. That is one execution with two attempts. Treating two attempts as two independent executions inflates test counts and distorts the denominator.

Common metrics must be named accurately:

| Metric | Formula | Question Answered |
|---|---|---|
| First-attempt failure rate | Executions whose first attempt failed / Executions with a completed first attempt | How often does the test fail on the very first try? |
| Attempt failure rate | Failed attempts / Total attempts with pass or fail outcome | What percentage of tries did not succeed? |
| Final execution failure rate | Executions with final status failed / Executions with final status pass or fail | After policy retries, how many executions still fail? |
| Retry rate | Executions needing at least one retry / Executions with a completed first attempt | How many executions needed to run again? |
| Flaky-test prevalence | Test IDs confirmed with inconsistent results / Evaluated test IDs | How many tests in the suite show flaky behavior? |

These metrics do not substitute for one another. The final execution failure rate can be low despite a high first-attempt failure rate if retries routinely turn failures into passes. Reporting only the final status causes the team to miss crucial flakiness signals.

### Choosing the Right Denominator

An attempt belongs in the pass/fail denominator only when the runner actually executes the test and yields an evaluable outcome. Categorize separately:

- `passed`: Attempt completed and passed.
- `failed`: Attempt completed, yet assertion or behavior failed.
- `infra_error`: Runner or infrastructure prevented evaluating the attempt.
- `cancelled`: Cancelled before reaching a final result.
- `skipped` or `not_run`: Not executed.
- `timed_out`: Timed out during execution; distinguish product/test timeouts from runner unresponsiveness timeouts.

Do not silently fold skipped, cancelled, or not-run items into passes. Do not lump infra errors into test failures if the goal is measuring product test stability; report infrastructure error rates separately. If a timeout reflects product behavior under test, keep it as a test failure and document the timeout criterion.

## 3. Measuring Rates per Test

For each test ID, aggregate executions, first-attempt failures, retries, final failures, and observation window. Maintain stable identifiers across test renames so history is not fragmented into separate series.

Example data for one test over a time period:

| Metric | Value |
|---|---:|
| Executions with completed first attempt | 200 |
| First attempt passed | 194 |
| First attempt failed | 6 |
| Executions needing retry | 5 |
| Retry attempts | 5 |
| Retry passes | 5 |
| Final failed executions | 1 |
| Total attempts | 205 |

From this data:

\[
FirstAttemptFailureRate = \frac{6}{200} \times 100\% = 3\%
\]

\[
AttemptFailureRate = \frac{6}{205} \times 100\% \approx 2.93\%
\]

\[
FinalExecutionFailureRate = \frac{1}{200} \times 100\% = 0.5\%
\]

\[
RetryRate = \frac{5}{200} \times 100\% = 2.5\%
\]

If a dashboard shows only the 0.5% final execution failure rate, it misses that 3% of executions failed on the first try. For flaky-test detection, first-attempt failure rate and retry rate are stronger signals.

### Do Not Rank by Rate Alone

A test run once and failing has a 100% rate, yet lacks sufficient data to be deemed flaky. A test run 2,000 times and failing 20 times has a 1% rate, yet can disrupt CI much more often. When prioritizing tests, look at:

- Failure rate.
- Absolute number of executions and failures.
- Observation days or duration.
- Impact on pipelines, releases, and investigation time.
- Concentration across environments, runners, shards, or datasets.

A useful dashboard supports sorting by failure count, failure rate, and CI time lost rather than a single ranking.

## 4. Measuring Rates by Execution Condition

Rates by test ID show which test has a problem; segmenting by condition helps identify associated factors. Each run should store fields capable of explaining outcomes:

| Condition Group | Metadata to Record |
|---|---|
| Source and artifact | Repository, commit SHA, branch, artifact digest, test suite version |
| Runner | Runner ID/class, CPU/RAM, image, OS, agent version |
| Runtime and client | Runtime, browser, browser driver, framework, and dependency versions |
| Environment | Dev/staging/pre-production, region, service configuration, and revision |
| Load and parallelism | Shard ID, worker count, concurrency, queue wait, resource pressure |
| Data | Dataset/snapshot revision, fixture ID, tenant, random seed |
| Time | Timestamp, timezone, duration, run date/time window |
| Dependencies | Service version, internal endpoint, health check status, and correlation ID |
| Retry | Attempt number, retry policy, auto/manual trigger, and rerun reason |

Not every field is needed for every test type. Pick metadata likely to affect the test and log it consistently. Do not store tokens, passwords, personal data, or sensitive payloads for rate analysis.

### Example: Segmenting by Runner

Suppose the same test ID runs across two runner groups:

| Runner Group | Executions | First-attempt Failures | Rate |
|---|---:|---:|---:|
| Runner A | 80 | 5 | 6.25% |
| Runner B | 120 | 1 | 0.83% |
| Total | 200 | 6 | 3.00% |

The 3% overall rate masks a large gap between the two groups. This signals a need to investigate Runner A: image, CPU/RAM, load, clock, network, or dependencies. However, the difference does not yet prove Runner A is the cause. Runner A might have been used during peak-load hours or executed a different dataset. Check these confounding factors before concluding.

### Multi-Dimensional Segmentation

You can compare the same test across:

- Runner image or OS.
- Browser/runtime version.
- Environment or region.
- Sequential vs. parallel execution.
- Shard, worker count, or load level.
- Dataset, seed, or account type.
- Time window and dependency version.

Avoid slicing into too many tiny buckets where each bucket has only a few runs. Choose dimensions based on technical hypotheses and sufficient data for comparison. If multiple conditions change together, design controlled runs to separate their effects.

## 5. Uncertainty and Sample Size

An observed rate is an estimate from run counts, not an exactly known true probability. With `k` failures out of `n` valid tries:

\[
\hat{p} = \frac{k}{n}
\]

When `n` is small, a single failure swings the rate dramatically. Therefore, display the raw count `k/n`, the percentage, and a confidence interval whenever numbers drive comparisons or decisions.

For binomial data, the 95% Wilson score interval is a practical choice, especially when rates are near 0 or 1. Setting `z = 1.96`, the center and half-width of the interval are:

\[
Center = \frac{\hat{p}+\frac{z^2}{2n}}{1+\frac{z^2}{n}}
\]

\[
HalfWidth = \frac{z\sqrt{\frac{\hat{p}(1-\hat{p})}{n}+\frac{z^2}{4n^2}}}{1+\frac{z^2}{n}}
\]

The confidence interval is `Center ± HalfWidth`, clamped between 0 and 1. You do not need to compute it manually in dashboards if a validated statistical library is available; what matters is applying the same method across compared groups. Wilson assumes roughly independent observations with relatively stable failure probability. If runs cluster by pipeline, runner, or time window, they may be correlated; in that case, analyze by cluster or compare matched pairs instead of treating every run as independent.

If 0 failures are observed in `n` runs, you cannot conclude the failure probability is 0. The approximate "3/n" rule for a 95% upper bound aids interpretation: with 0 failures in 100 runs, the true failure frequency could still be roughly up to 3% at the upper bound. Thus, display `0/100` rather than asserting `0% flaky` with certainty.

Do not set one universal run-count threshold for every test. Critical tests or those with a history of rare failures need more observations. When data is sparse, display "insufficient sample" rather than ranking rates as if they had equal precision.

## 6. Comparing Conditions Fairly

When one condition shows a higher failure rate, verify whether the two groups are truly comparable:

- Same test ID and test version.
- Same commit or artifact if the goal is comparing runners.
- Same dataset/seed or matched equivalent data.
- Same retry policy and timeout criteria.
- Same status definitions and infra-error exclusion rules.
- Sample size large enough to detect meaningful differences.

If Runner A runs only the new browser while Runner B runs only the old browser, overall rates cannot separate runner effects from browser effects. Run a controlled matrix where the same test, browser, commit, and data execute on both runners.

### Beware of Pooled Rates

The suite-wide rate is:

\[
PooledRate = \frac{\sum_i Failures_i}{\sum_i Executions_i}
\]

This is an execution-weighted rate driven by how often each test runs. The unweighted mean of individual test rates answers a different question. Do not mix both calculations under the same "failure rate" label.

When test distribution differs across conditions, a pooled rate can hide or reverse trends within subgroups (Simpson's paradox). For example, Runner A may receive inherently harder tests, giving it a higher pooled rate even though for the same test under equal conditions Runner A is no worse. Always inspect per-test and per-condition data before blaming a group.

## 7. Categorizing Failure Causes Before Acting

Rates tell you frequency. To know what to fix, classify failures based on evidence:

| Category | Common Symptoms | Investigation Direction |
|---|---|---|
| Product defect | Same input and version produce the same wrong behavior | Reproduce, minimize input, verify logic, and add regression test |
| Test defect | Wrong locator, bad assertion, missing setup/teardown, or order dependency | Review test code, fixtures, oracle, and inter-test dependencies |
| Timing/race | Failure depends on load, order, overlap, or delay | Collect timing traces, inspect synchronization and shared state |
| Test data | Data collision, uncontrolled seed, leftover data, or wrong snapshot | Check fixtures, namespace, dataset revision, and cleanup |
| Environment/runner | Failures cluster on specific image, host, region, or config | Compare runners, resource pressure, network, clock, and health checks |
| External dependency | Timeouts, rate limits, or third-party service errors | Cross-check telemetry, dependency health, and retry policy |
| Unknown | Insufficient evidence or competing hypotheses remain tied | Gather more logs/traces and design discriminating tests |

Do not force every failure into a category without sufficient evidence. Keep `unknown` as a valid state and track time spent classifying. Infrastructure errors, test defects, and product defects should be reported separately when measurement objectives differ.

## 8. Periodic Measurement and Analysis Workflow

An operational process can follow these steps:

1. **Define scope:** Select test suites, time window, commits/branches, and environments to monitor.
2. **Standardize identifiers:** Maintain stable test ID, execution ID, attempt ID, run ID, and shard ID.
3. **Collect results:** Store each attempt's status, duration, retries, and condition metadata.
4. **Clean data:** Deduplicate repeated uploads; classify cancelled, skipped, not-run, and infra errors per published rules.
5. **Compute metrics:** Calculate first-attempt, attempt, final execution, and retry rates per test.
6. **Segment:** Compare by runner, environment, browser, concurrency, seed, dataset, and time when guided by hypotheses.
7. **Assess confidence:** Display `k/n`, confidence intervals, or insufficient-sample indicators.
8. **Investigate and act:** Classify causes, store evidence, assign an owner, and verify fixes.
9. **Monitor post-fix:** Compare against baseline under equivalent conditions to ensure sustained reduction.

Retain raw data so metrics can be recomputed when reporting rules evolve. Do not store only pre-aggregated rates, as you would lose the ability to slice by condition or audit counting logic.

## 9. Data Model and Aggregation Example

An attempt record can contain:

```json
{
  "test_id": "PAYMENT-042",
  "test_run_id": "run-8421",
  "execution_id": "exec-8421-017",
  "attempt_id": "attempt-1",
  "attempt_number": 1,
  "commit_sha": "a1b2c3d4e5f6",
  "environment": "staging",
  "runner_class": "linux-medium",
  "runner_image": "ci-runner-2026.12",
  "browser": "chromium-132",
  "shard_id": "shard-02",
  "concurrency": 4,
  "dataset_revision": "checkout-fixtures-v8",
  "seed": 271828,
  "duration_ms": 18432,
  "status": "failed",
  "failure_category": "timeout"
}
```

This structure is illustrative. Do not store secrets or personal payloads in the record. `failure_category` should be assigned via consistent rules and updated as investigation yields further evidence.

### Example Report by Test and Condition

| Test ID | Condition | Executions | First-attempt Failures | Rate |
|---|---|---:|---:|---:|
| PAYMENT-042 | Runner A, concurrency 4 | 80 | 5 | 6.25% |
| PAYMENT-042 | Runner B, concurrency 4 | 120 | 1 | 0.83% |
| LOGIN-011 | All runners, concurrency 1 | 300 | 0 | 0% (0/300) |
| SEARCH-008 | All runners, concurrency 8 | 150 | 9 | 6.00% |

From this table, `PAYMENT-042` needs investigation by runner; `SEARCH-008` requires checking concurrency and dependency effects; `LOGIN-011` had no errors in 300 executions yet zero risk cannot be asserted. Before concluding, inspect time windows, commits, data, and how tests were distributed across runners.

## 10. Designing Dashboards for Operational Needs

Dashboards should support three levels:

**Suite level:**

- First-attempt failure rate and final execution failure rate.
- Retry rate, infra error rate, and count of insufficient-sample tests.
- Trends by day, week, release, and branch.
- CI time extended due to retries or failed tests.

**Test level:**

- Test ID, execution count, first-attempt failures, retries, and final failures.
- `k/n` ratio, confidence interval, or small-sample flag.
- Most recent failure, failure category, owner, and defect status.
- Condition segments showing significant divergence.

**Condition level:**

- Runner image/class, OS, browser/runtime, and environment.
- Concurrency, shard, dataset, seed, and dependencies.
- Execution counts and failure rates within each segment.
- List of tests commonly affected by a given condition.

Always display the time window, filters, calculation rules, and denominators alongside rates. When users filter by runner or environment, totals and test lists must reflect the exact same scope. Never display `0%` without the `0/n` count, as readers need to know the sample size.

## 11. Setting Alert Thresholds and Deciding Actions

No single failure-rate threshold suits all tests. Thresholds should reflect baselines, test criticality, CI cost, and the cost of false alarms. Useful starting signals include:

- First-attempt failure rate rises noticeably above recent baseline.
- Retry rate increases even while final execution failure rate stays low.
- A test begins failing disproportionately on one runner image or environment.
- Multiple independent tests fail together on a shard, region, or dependency.
- A test has a low failure rate yet high absolute failure count or high release impact.
- Infra error rates rise or missing reports exceed acceptable bounds.

When alerted, check sample size, time window, commit changes, and execution conditions before opening a defect. A test blocking pipelines may be temporarily quarantined under clear policy with an owner and remediation deadline; keep running or tracking it in a separate job so quality signals are not lost. Never remove a test from the denominator without documenting scope and reason.

Retries can keep pipelines moving, but they must be bounded. Store every attempt, flag pass-after-retry executions, and monitor trends. Storing only the final status strips out crucial data needed to detect flaky tests.

## 12. Verifying Effectiveness After Fixing a Flaky Test

After modifying tests, fixtures, runners, or environments, compare before and after under equivalent conditions:

1. Keep the same test ID and failure oracle definition.
2. Choose a sufficiently large window and execution count comparable to baseline.
3. Keep or document commit, runner, browser, dataset, concurrency, and retry policy.
4. Compare first-attempt failure rate, retry rate, and final execution failure rate.
5. Check whether failures shifted to another condition or were merely hidden by retries/quarantine.
6. Verify regression coverage remains intact and the test still validates intended business behavior.

Passing in a few runs right after a fix does not prove stability. Monitor over enough representative CI cycles and note limits if data remains sparse. If runner or environment changes were made alongside the test fix, do not credit the entire improvement solely to the test fix.

## 13. Common Mistakes in Measuring Failure Rates

| Mistake | Consequence | Remedy |
|---|---|---|
| Counting attempts as executions | Retries distort denominators and inflate test counts | Store execution ID and attempt ID separately |
| Looking only at final status | Flaky tests pass on retry and vanish from reports | Report first-attempt failure and retry rates |
| Comparing groups under different conditions | Misattributes cause to runner or environment | Match test, commit, data, and execution policy |
| Showing percentages only | Small samples create false certainty | Display `k/n`, confidence intervals, and small-sample warnings |
| Folding infra errors into test failures | Misjudges product/test quality | Classify separately and publish denominator rules |
| Deleting flaky tests from dashboards | Loses signal and hides risk | Quarantine with owner, deadline, and separate tracking job |
| Concluding from one pass or fail | Fails to separate steady defects from variance | Collect multiple runs and maintain comparable conditions |

## 14. Completion Criteria

An operational failure-rate measurement process is ready when:

- Test ID, execution ID, and attempt ID are distinct and stable.
- First-attempt failure, attempt failure, final execution failure, and retry rates have separate definitions.
- Skipped, cancelled, not-run, timeout, and infra errors are clearly classified; denominators are published.
- Metadata suffices to slice by runner, environment, runtime, concurrency, data, and time.
- Dashboards display counts, rates, uncertainty intervals, or small-sample warnings.
- Condition comparisons hold key factors equal and avoid inferring causation from simple correlation.
- Failures are classified by evidence, with assigned owners and follow-up actions.
- Post-fix effectiveness is re-measured under representative conditions while preserving retry history and test scope.

Pick a test with a history of retries, calculate its first-attempt failure rate and final execution failure rate separately, and segment it by runner or concurrency. Double-check raw counts to verify no attempts were counted as new executions. When metrics have clear denominators, comparable conditions, and honest uncertainty reporting, teams spot flaky tests earlier and focus investigations on the true drivers of failure.
