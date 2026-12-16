# Setting Up Sharding and Aggregating Reports Without Missing Tests

When a test suite grows large, running all tests on a single worker can lengthen the pipeline and slow feedback. Splitting the suite into multiple shards enables parallel execution, but introduces new risks: a test assigned to two shards, a shard failing to launch, reports not uploaded, or an aggregator double-counting retries. The total testcase count in a report can still look plausible even when part of the mandatory tests never ran.

**Setting up sharding and aggregating reports without missing tests** is the process of defining the mandatory test scope, partitioning tests into verifiable shard assignments, executing each shard, collecting reports, and merging results by stable test identifier. The process must prove that every expected test was handled according to policy, every retry was recorded separately, and every missing/duplicate/unexpected result was explained before the pipeline passes.

This lesson guides practice from expected manifest to CI gate: defining counting units, generating shard manifests, selecting partitioning strategies, managing matrices and retries, normalizing framework reports, reconciling ID sets, handling missing shards or corrupt reports, and saving traceable evidence. The final output is an aggregated report capable of answering which tests were expected, which shard owned each test, which attempts ran, and which tests are missing.

After this lesson, learners will be able to:

- Define the expected logical test set independently of execution results.
- Distinguish test definition, invocation, logical test ID, attempt, shard, and matrix.
- Choose a sharding strategy suited to suite size and test duration.
- Create stable, non-overlapping, gap-free assignments.
- Record shard manifests to track which test belongs to which shard.
- Execute tests in parallel and manage timeouts, cancellations, and retries.
- Normalize JUnit XML and reports from other frameworks into a common schema.
- Merge reports by logical test ID without counting retries as new tests.
- Detect missing, duplicate, unexpected, and incomplete tests.
- Handle empty shards, missing shards, missing reports, and artifact upload failures.
- Integrate reconciliation into the CI/CD gate and preserve evidence when the pipeline fails.
- Track shard balance, completion, retry amplification, and execution coverage.

## 1. Why Are Sharding and Reconciliation Needed?

Sharding divides a test set into smaller parts to run concurrently. If there are four shards and each runs a quarter of the suite, overall time can drop substantially when resources suffice. However, parallel execution splits a single test run into multiple independent jobs, processes, and artifacts.

### 1.1. Benefits of Sharding

- Reduces wall-clock time for large suites.
- Increases runner pool utilization.
- Separates unit, integration, or browser tests by load.
- Narrows investigation scope when one shard encounters an incident.
- Enables more balanced distribution of slow and fast tests.

### 1.2. Risks of Merely Summing Test Counts

Suppose the expected suite has 400 tests. Four shards report 100, 100, 100, and 100 testcase records respectively. The total count is 400, yet shard 2 might have duplicated 10 tests from shard 1 and skipped 10 other tests. The count matches while actual scope is incomplete.

In another case, a test fails and then passes on retry. If the report records both attempts, summing testcase records can make the actual count exceed expected. That does not mean the suite verified an additional independent test.

### 1.3. Reconciliation Is Required to Trust Aggregated Reports

Reconciliation compares the expected set against assignments, discovery, started events, and terminal outcomes. It must detect:

- Expected tests not assigned to any shard.
- Assigned tests not discovered.
- Discovered tests not started.
- Started tests with no terminal result.
- A logical test appearing in multiple shards outside policy.
- Reports lost or uploaded twice.
- Tests running outside the expected scope.
- Retries counted as new logical tests.

### 1.4. The Goal Is Not Just Equal Total Counts

The key condition is that the set of IDs and statuses must match policy. Two sets with identical counts but different test IDs are still an error. The pipeline should only pass when it can fully account for the expected scope and every execution result.

## 2. Standardizing the Counting Unit

Before sharding, the team must agree on how a test is identified and counted.

### 2.1. Test Definition

A test definition is a declaration in source code, such as a method or scenario. One definition can spawn multiple runs when using parameterized tests, data providers, or matrices.

### 2.2. Invocation

An invocation is one execution of a test definition with a specific parameter set. For example, a date test method running with locales vi-VN and en-US creates two invocations if both locales are distinct requirements.

### 2.3. Logical Test

A logical test is the stable testing unit reconciled between expected and actual. A logical test ID must represent a behavior with a defined input/matrix dimension.

Example:

`checkout/OrderApiTest/createOrder/currency-VND`

Do not include attempt number or shard number in the logical test ID because they describe how it ran, not the identity of the behavior.

### 2.4. Attempt

An attempt is one execution start of a logical test. If a test fails and retries, one logical test can have multiple attempts.

| Logical Test ID | Attempt | Outcome |
|---|---:|---|
| `checkout/create-order/currency-VND` | 1 | FAILED |
| `checkout/create-order/currency-VND` | 2 | PASSED |

This is one logical test and two attempts. Final outcome is determined by retry policy; attempt history must be retained.

### 2.5. Shard

A shard is a partition of the expected logical test set within a specific execution context. Each shard has its own ID, assignment manifest, runner/job, and report.

### 2.6. Matrix Dimension

A matrix dimension is a required execution configuration such as browser, OS, runtime, or database version. If Chromium and Firefox are two mandatory test conditions, the matrix dimension must be included in the logical test identity or execution scope key.

Do not put the shard ID into the logical ID merely because a test ran on a different shard. If a matrix dimension does not alter behavior and is purely infrastructure distribution, record it in execution metadata.

## 3. Defining the Expected Test Set

The expected set is the primary reference for detecting missing tests. Do not construct expected by counting reports after execution.

### 3.1. Expected Sources

Expected IDs can come from:

- Versioned test inventory.
- Test management system.
- Reviewed suite manifest in the repository.
- Mandatory tags/categories per quality policy.
- Versioned test selection/impact analysis.
- Invocation list expanded from parameter data.
- Required workflow matrix dimensions.

### 3.2. Distinguishing Inventory and Selection

The inventory may have 2,000 tests, while a pull request selects only 250 tests via impact analysis. The run's expected set is the 250 tests after applying the approved selection policy.

Record separately:

- Inventory count: total managed tests.
- Eligible count: qualifying tests.
- Selected count: chosen tests.
- Expected invocation count: logical invocations after parameter and matrix expansion.

### 3.3. Do Not Let Runtime Filters Shrink Expected

If the same buggy filter is used to build both expected and discovery, both sets can become empty and reconciliation falsely passes. Expected must come from an independent source or a reviewed baseline.

### 3.4. Documenting Exclusion Reasons

Tests excluded from the expected set need a rule and reason:

- Tag or marker exclusion.
- Platform outside the support matrix.
- Approved quarantined test.
- Test running only on nightly/release.
- Impact analysis determined unrelated.

Record test ID/pattern, policy version, owner, and expiry if the exclusion is temporary.

### 3.5. Minimal Expected Manifest

The manifest should contain:

- Run ID, commit, branch, and workflow.
- Suite/module.
- Test framework and version.
- Selection policy and filters.
- Expected logical test IDs or reference file.
- Matrix dimensions.
- Dataset/parameter version.
- Expected shard count.
- Generation timestamp.
- Checksum of the ID list.

If the list is large, save IDs in a separate artifact and record the URI/checksum in the manifest.

## 4. Normalizing Logical Test IDs

Unstable IDs will cause reconciliation to report false missing or false duplicate tests.

### 4.1. ID Components

A logical test ID can consist of:

`<module>/<suite>/<test-case>/<invocation>/<required-matrix>`

Example:

`checkout/api/create-order/currency-vnd/browser-chromium`

Only add a dimension when it creates a distinct test case per policy.

### 4.2. Do Not Rely Solely on Display Name

Display names can collide across classes, modules, or parameter cases. Use namespaces or stable case keys.

### 4.3. Parameterized Tests

Each parameter case needs a stable key:

- `tax/country-vn`
- `tax/country-sg`
- `tax/country-us`

Avoid using only indices if dataset order can change. Do not put sensitive data directly into IDs.

### 4.4. Dynamic Tests

Dynamic children need identity derived from parent ID and a stable key. If children only have display names based on timestamps or random values, cross-run comparisons will be unreliable.

### 4.5. Renames and Aliases

When renaming a test, expected/actual may show one missing ID and one unexpected ID. If this is an intentional rename, a reviewed alias mapping can be kept to preserve history; do not auto-fuzzy-match similar names and treat them as the same test.

### 4.6. Canonicalization

Standardize one canonical form:

- Unicode normalization if names contain multilingual characters.
- Case-sensitivity rules.
- Separators.
- Escaping special characters.
- ID schema version.

Do not change canonicalization across runs without versioning it.

## 5. Designing the Shard Manifest

The shard manifest describes assignments before tests start. It is the evidence showing which test must run on which worker.

### 5.1. Data Fields

Each shard record should include:

- Run ID.
- Shard ID and shard count.
- Commit.
- Matrix key.
- Assignment algorithm/version.
- Expected test IDs.
- Expected count.
- Assignment checksum.
- Runner label or execution pool.
- Timeout/resource class if needed.

### 5.2. Example Manifest

~~~yaml
run_id: CI-1842
commit: 7f3a2c1
suite: checkout-regression
assignment_version: hash-v2
matrix:
  browser: chromium
shards:
  - shard_id: shard-1
    expected_count: 3
    test_ids:
      - checkout/api/create-order/currency-vnd
      - checkout/api/cancel-order/valid
      - checkout/ui/apply-coupon/expired
  - shard_id: shard-2
    expected_count: 2
    test_ids:
      - checkout/api/create-order/currency-usd
      - checkout/ui/payment/declined
~~~

This example illustrates the structure with five logical tests. Real manifests must be generated from the expected IDs of the commit being run.

### 5.3. Assignments Must Be Disjoint

Unless intentionally duplicated by matrix or rerun, each logical test ID must be assigned to exactly one shard:

\[
S_i \cap S_j = \varnothing \quad (i \ne j)
\]

### 5.4. Union Must Equal the Expected Set

The union of shard assignments must cover the entire expected set:

\[
\bigcup_{i=1}^{n} S_i = E
\]

Where E is the expected logical test ID set. Together, disjointness and complete union prove the partition has no overlap and no omissions before execution starts.

### 5.5. Validating the Manifest Before Dispatch

Before launching workers, validate:

- No duplicate shard IDs.
- No duplicate logical IDs across shards.
- No unassigned expected IDs.
- No IDs outside expected.
- Total expected count matches manifest.
- Each shard has a checksum and matrix context.
- Shard count is valid for the workflow configuration.

If validation fails, stop before execution and emit an assignment error.

## 6. Choosing a Sharding Strategy

No single algorithm is best for every suite. Choose based on test count, duration stability, and reproducibility requirements.

### 6.1. Count-Based Splitting

Distribute roughly equal numbers of tests:

- Simple.
- Easy to explain.
- Easy to reproduce.

Drawback: tests with widely varying durations can make one shard much slower.

### 6.2. Historical Duration Splitting

Use average or percentile historical durations to balance total estimated load evenly.

Pros: reduces shard tail. Cons: duration varies by commit, environment, and test data; requires a fallback for new tests.

### 6.3. Hash-Based Assignment

Compute a stable hash from the logical test ID and assign to a shard:

In implementation, use a deterministic hash like SHA-256 or a versioned algorithm; do not use default hash functions whose seed can change across processes/runs. Canonicalize the input ID before hashing and record the algorithm version in the manifest.

`shard = hash(test_id) mod shard_count`

Pros:

- Reproducible assignment for the same ID and shard count.
- Requires no historical durations.
- New test IDs distribute automatically.

Cons: changing shard count can shift many tests; duration balance is not guaranteed.

### 6.4. Greedy Duration Balancing

Sort tests by estimated duration descending, then assign each next test to the shard with the lowest current total duration.

This generally balances better when duration history is reliable. Record the algorithm version and duration snapshot so the assignment can be recreated.

### 6.5. Group-Aware Assignment

Some tests should run in the same shard because they share expensive fixtures or setup. Group them into one assignment unit before partitioning. Do not use groups to hide unsafe shared mutable state.

### 6.6. Strategy Selection

| Condition | Suggested Strategy |
|---|---|
| Tests have similar durations | Round-robin or count-based |
| Large duration variance, history available | Greedy duration balancing |
| Need stable assignment across runs | Hash-based |
| Fixtures/setup require grouping | Group-aware then balance |
| New tests lack history | Fallback via hash or median |

## 7. Partitioning Algorithm Examples

### 7.1. Count-Based Round-Robin

With expected IDs stably sorted, distribute sequentially:

~~~text
for index, test_id in enumerate(sorted(expected_ids)):
    shard_index = index mod shard_count
    shards[shard_index].append(test_id)
~~~

This is easy to verify but does not balance durations.

### 7.2. Greedy Duration Balancing

~~~text
sort tests by estimated_duration descending
initialize each shard load = 0

for test in tests:
    shard = shard with the smallest current load
    assign test to shard
    shard.load += test.estimated_duration
~~~

If duration is unavailable, use a versioned default estimate and clearly mark new tests. Do not assume missing duration equals 0, as many new tests could pile onto the same shard.

### 7.3. Deterministic Tie-Break

When two shards have equal load, pick the shard by fixed ID order. When two tests have equal duration, tie-break by logical test ID. This makes assignments repeatable.

### 7.4. Post-Partition Checks

Compute:

- Expected count per shard.
- Estimated duration per shard.
- Min/max load.
- Imbalance ratio.
- Duplicate ID count.
- Missing ID count.

Example imbalance ratio:

\[
Imbalance = \frac{\max(Load_i)}{\operatorname{mean}(Load_i)}
\]

This metric is 1 when estimated load is perfectly balanced. Use it to monitor partition quality, not as a guarantee of actual runtime.

## 8. Managing Shard Count and Resources

Increasing shard count does not always speed up the pipeline.

### 8.1. Sizing Shard Count

Consider:

- Total expected test count.
- Total estimated duration.
- Actual runner concurrency.
- Queue wait times.
- Container startup overhead.
- Database/API sandbox limits.
- Artifact upload and merge overhead.
- Tests requiring exclusive resources.

If shard count exceeds concurrency capacity, jobs will queue and wall-clock time will not drop as hoped.

### 8.2. Overly Small Shards

Shards with few tests can spend nearly as much time in setup/upload as in execution. Excessive sharding also increases the number of reports to merge and orchestration failure points.

### 8.3. Overly Large Shards

Large shards increase tail duration and blast radius when a runner is lost. One incomplete shard can omit a huge portion of the suite.

### 8.4. Resource-Aware Sharding

If certain tests require large databases or high browser memory, add resource classes/constraints to assignments. Do not pack many heavy tests onto one worker merely because their estimated durations are short.

### 8.5. Recording Actual Configuration

Save both requested shard count and actually dispatched shard count. If matrix expansion or CI limits alter the job count, the manifest must reflect that.

## 9. Execution Flow from Manifest to Report

A standard workflow can be described as follows:

~~~mermaid
flowchart TD
    A[Generate expected test manifest] --> B[Normalize logical test IDs]
    B --> C[Partition into shard manifests]
    C --> D{Validate partition}
    D -->|Invalid| E[Fail assignment gate]
    D -->|Valid| F[Dispatch shard jobs]
    F --> G[Run tests and record attempts]
    G --> H[Upload raw reports and artifacts]
    H --> I[Normalize framework reports]
    I --> J[Merge by logical test ID]
    J --> K[Reconcile expected vs actual]
    K --> L{Complete and consistent?}
    L -->|No| M[Fail gate and publish mismatch evidence]
    L -->|Yes| N[Evaluate test quality result]
    N --> O[Publish final run summary]
~~~

### 9.1. Generating Expected Before Execution

The expected manifest must be frozen prior to dispatch. Bind it to commit, suite, filters, data version, and matrix.

### 9.2. Generating Shard Manifests

Partition expected IDs, validate disjoint/union, and upload the manifest as a run artifact.

### 9.3. Dispatching Shard Jobs

Each job receives its shard ID and manifest reference. Jobs must not re-select the test set using a different unrecorded filter.

### 9.4. Running and Recording Attempts

Each attempt must log logical test ID, shard ID, attempt number, start/finish time, and outcome.

### 9.5. Uploading Reports Even When Tests Fail

Use an always/finally path to upload raw reports and logs while the runner is still active. Test failures should not prevent evidence collection.

### 9.6. Aggregating After All Jobs Finish

The aggregator must run even when shards fail, cancel, or skip in order to produce a mismatch report. It must distinguish test failures from infrastructure/report failures.

## 10. Canonical Execution Record

Do not couple the aggregator directly to field names of individual frameworks. Normalize into an internal schema.

### 10.1. Record Fields

An execution event/record can include:

- run_id
- commit
- suite_id
- logical_test_id
- shard_id
- matrix_key
- attempt
- event/status
- started_at
- finished_at
- duration_ms
- failure_category
- report_reference
- framework/version

### 10.2. Example Record

~~~json
{
  "run_id": "CI-1842",
  "commit": "7f3a2c1",
  "suite_id": "checkout-regression",
  "logical_test_id": "checkout/api/create-order/currency-vnd",
  "shard_id": "shard-2",
  "matrix_key": "browser-chromium",
  "attempt": 1,
  "status": "FAILED",
  "duration_ms": 842,
  "failure_category": "assertion",
  "report_reference": "artifacts/shard-2/junit.xml",
  "framework": "JUnit Platform"
}
~~~

### 10.3. Event Model and Terminal Summary

If the framework provides started/finished events, store the event stream and generate a final summary. If only an XML report is available, the adapter can infer terminal records but must note the lack of independent start events.

### 10.4. Do Not Overwrite Raw Reports

Keep raw XML/JSON and the adapter version. Normalized records are a convenience layer for aggregation; raw reports are the source of truth for investigating parser mismatches.

## 11. Normalizing Statuses and Retries

Frameworks classify outcomes differently. Normalize before merging.

### 11.1. Attempt Statuses

You can use:

- PASSED
- FAILED
- SKIPPED
- ABORTED
- TIMED_OUT
- CANCELED
- INFRA_ERROR
- INCOMPLETE

### 11.2. Final Status of a Logical Test

A logical test can have multiple attempts. Final status must follow the retry policy:

- Passed on first attempt: PASSED.
- Failed then passed on retry: PASSED_AFTER_RETRY or FLAKY_RECOVERED.
- All attempts failed: FAILED.
- No attempt started and validly skipped: SKIPPED.
- Started but missing terminal event: INCOMPLETE.
- Shard did not run and no events: NOT_EXECUTED/SHARD_MISSING.

Retain attempt history even when final status is pass.

### 11.3. Retries Do Not Increase Expected Count

If a test has three attempts, it is still one logical test. Total attempt count and unique started count must be reported separately.

### 11.4. Retry Policy Must Be Explicit

Document:

- Maximum retry count.
- Failure types eligible for retry.
- Whether retries run on the same shard/worker.
- Whether fixtures/data are reset.
- Stop conditions.
- How final status is calculated.
- How flaky recovered is identified.

Do not retry assertion failures unconditionally if doing so masks real defects.

## 12. Collecting Reports from Multiple Frameworks

Adapters must understand framework semantics rather than just reading a summary counter.

### 12.1. JUnit Platform/JUnit Jupiter

TestExecutionSummary includes counters like tests found, started, skipped, succeeded, failed, and aborted; container counts must be separated from test counts. Parameterized/dynamic tests can create separate invocations.

JUnit XML has many variants. Adapters should read testcase records, classname/name/unique ID if present, and child nodes failure/error/skipped. Do not assume all reporters share identical semantics for started.

### 12.2. Maven Surefire/Failsafe

XML reports typically have tests, failures, errors, skipped. Read individual testcases and distinguish aggregated reports from sub-reports to avoid double-counting.

### 12.3. Gradle Test

Gradle can produce XML and binary test results per task/subproject. Aggregate only the mandatory test tasks and avoid reading both raw reports and merged reports as two independent executions.

### 12.4. pytest

pytest provides collected counts and passed/failed/skipped/xfailed/xpassed outcomes. With xdist, worker reports are aggregated; preserve worker metadata if investigating shard/worker issues.

### 12.5. Playwright/Cypress/Jest

UI/JS frameworks have distinct reporters and retry semantics. Use stable test IDs or canonicalized title paths; distinguish retry results from new test cases.

### 12.6. Cucumber/BDD

Scenario Outlines can generate multiple example invocations. Do not add step counts into scenario counts. Define whether the expected unit is scenario, example, or feature per inventory.

### 12.7. Adapter Versioning

Each adapter should have a version and fixture test reports. When upgrading frameworks, run adapters against old/new sample reports to detect semantic changes.

## 13. Merging Reports by Logical Test ID

The aggregator should not simply sum testcase records.

### 13.1. Collecting by Run/Shard

Select only reports belonging to the same:

- Run ID.
- Commit.
- Suite.
- Matrix context.
- Shard ID.
- Attempt.

Reject or quarantine artifacts mismatched on run/commit to avoid merging stale reports.

### 13.2. Deduplicating Artifact Uploads

Artifacts may be re-uploaded or downloaded twice. Use artifact IDs/checksums and report references to distinguish duplicate uploads from duplicate executions.

### 13.3. Grouping Attempts by Logical ID

Group records by:

`(run_id, matrix_key, logical_test_id)`

Then sort by attempt and timestamp. Do not put shard ID in the grouping key if policy allows retries across shards; if retries must stay on the same shard, keep shard as metadata to validate.

### 13.4. Computing Final Outcomes

Apply the retry policy deterministically. Do not use "last record wins" if reports arrive out of order or an attempt is missing. Record a reconciliation status when attempt history is incomplete.

### 13.5. Separating Raw and Normalized Counts

Summaries should separate:

- Raw testcase records.
- Unique logical tests.
- Unique started logical tests.
- Total attempts.
- Final outcomes.

These figures answer different questions.

## 14. Reconciling Expected, Assigned, and Actual

This is the core step proving no tests were missed.

### 14.1. Comparing Expected vs. Assigned

- Missing assignment: expected ID belongs to no shard.
- Unexpected assignment: shard contains an ID outside expected.
- Duplicate assignment: one ID belongs to multiple shards in the same matrix.
- Assignment count mismatch: total count does not match union of ID set.

### 14.2. Comparing Assigned vs. Discovered

- Missing discovery: test was assigned but framework did not find it.
- Unexpected discovery: framework ran a test outside shard assignment.
- Duplicate discovery: same ID discovered across multiple shards outside policy.

### 14.3. Comparing Assigned vs. Started

- Missing start: test was assigned but has no start event.
- Unexpected start: test started outside assignment.
- Duplicate start: same logical ID has multiple executions outside retry policy.

### 14.4. Comparing Started vs. Terminal Results

- Missing terminal: started but no final outcome.
- Conflicting terminal: one attempt has multiple incompatible terminal events.
- Unknown status: adapter does not recognize status.
- Duplicate terminal: report record was duplicated.

### 14.5. Comparing Reports vs. Shard State

A shard may succeed with no report; or a report may contain partial tests before the runner was killed. Check job result, process exit code, artifact upload, and report parse status separately.

## 15. Reconciliation Invariants and Formulas

Let:

- \(E\): set of expected logical test IDs.
- \(A_i\): set of IDs assigned to shard i.
- \(D\): set of expected IDs discovered.
- \(X\): set of expected IDs with at least one start event.
- \(T\): set of expected IDs with a terminal event after starting; pre-start skips are recorded separately in S.
- \(P, F, S, B, I, N\): sets of final PASSED, FAILED, pre-start SKIPPED, post-start ABORTED, INCOMPLETE (started without terminal event), and NOT_EXECUTED (before start due to missing discovery/shard/cancellation).

### 15.1. Assignment Coverage

\[
\bigcup_i A_i = E
\]

Every expected ID must be assigned.

### 15.2. Disjoint Assignment

\[
A_i \cap A_j = \varnothing \quad \text{for } i \ne j
\]

This applies within the same matrix/run when policy requires one owner shard per logical test.

### 15.3. Discovery Coverage

\[
D \subseteq E
\]

\[
MissingDiscovery = E - D
\]

### 15.4. Execution Coverage

\[
X \subseteq E
\]

\[
MissingStart = E - X
\]

### 15.5. Terminal Coverage

\[
T \subseteq X
\]

Every terminal result must belong to a started test, except statuses defined by the framework as pre-start skips.

### 15.6. Final Outcome Partition

If each expected logical test is assigned exactly one final status:

\[
E = P \cup F \cup S \cup B \cup I \cup N
\]

Sets must be disjoint and cover all of E. If policy separates CANCELED_BEFORE_START or UNCLASSIFIED as distinct statuses, replace N with the corresponding subsets; never drop them from the denominator.

### 15.7. Attempts

\[
TotalAttempts \geq |X|
\]

Retries increase attempts without increasing the number of unique logical tests.

### 15.8. Counts Do Not Replace Set Comparison

For example, expected IDs are A, B, C, D; actual IDs are A, B, C, X. Both have count 4, yet D is missing and X ran unplanned. Reconciliation must fail.

## 16. Handling Missing, Failed, or Cancelled Shards

Not every shard finishes successfully. The aggregator still needs to produce a complete summary.

### 16.1. Shard Not Dispatched

Compare the expected shard list with actual jobs. If a required shard was not created due to matrix/rules/config, record SHARD_NOT_DISPATCHED and fail the gate.

### 16.2. Cancelled Shard

If a job is cancelled mid-execution:

- Preserve job state as canceled.
- Collect any remaining retrievable reports/artifacts.
- Mark unstarted tests as not executed.
- Mark started tests missing terminal events as incomplete.
- Do not automatically treat remaining tests as validly skipped.

### 16.3. Shard Process Crash

If a runner crashes, attempts may lack terminal events. Record an infrastructure error and keep raw logs. The shard may be retried per policy, while keeping the prior attempt.

### 16.4. Missing Shard Report

Absence of a report does not mean the shard ran zero tests. Use runner events, job metadata, and manifests to classify; if evidence is insufficient, record incomplete.

### 16.5. Full-Shard Retries

If retrying an entire shard, logical IDs can appear across two different shard attempts. Attach a shard execution attempt ID or rerun ID to distinguish intentional reruns from unintended duplicate assignments.

### 16.6. Never Omit the Remainder from the Summary

Even if a shard is lost, the aggregator must list that shard's expected IDs and missing status. Never aggregate only successful shards and declare the suite passed.

## 17. Matrix and Shard Are Two Distinct Dimensions

Matrices generate execution configurations; shards split tests within one configuration. Order and identity must be defined properly.

### 17.1. Matrix First, Shard Second

For example, a browser matrix has Chromium and Firefox; each browser runs 4 shards. Each browser has its own expected set if browser is a required dimension.

Logical identity can be:

`checkout/create-order/currency-vnd/browser-chromium`

and

`checkout/create-order/currency-vnd/browser-firefox`

### 17.2. Do Not Offset a Missing Matrix with Extra Tests in Another

If Firefox misses shard 4 while Chromium runs extra tests, total counts might look sufficient. The gate must reconcile each matrix dimension separately.

### 17.3. Matrix Key in Reports

Every report record must have a matrix key or be tagged from verifiable job metadata. Do not infer matrix solely from artifact names if names are unversioned.

### 17.4. Optional Matrices

If a matrix dimension runs only nightly or only on release branches, selection policy must state so clearly. Non-required jobs must not be mixed with required matrices.

## 18. Parameterized, Dynamic, and Generated Tests

One test definition can produce many logical invocations. If identity does not reflect invocations, the aggregator can collapse results.

### 18.1. Parameterized Tests

Expand the expected set by stable parameter keys. Record dataset version or checksum if test data changes over time.

### 18.2. Dynamic Tests

If tests are generated at runtime, save parent ID, child key, generation input, and discovery manifest. If child IDs cannot be known before execution, separate static expected scope from dynamic discovery output; set rules checking count/range and required parent IDs.

### 18.3. Generated Test Data

Record generator version, seed, and dataset snapshot. Do not use non-reproducible random IDs as logical test identities.

### 18.4. Data-Driven Test Count

Distinguish definition count from data row count. If a data row goes missing, total count can drop; compare expected data manifest against actual invocation IDs.

## 19. CI Integration and Artifact Layout

Design the pipeline so reports can be aggregated even when test jobs fail.

### 19.1. Reference Artifact Layout

~~~text
artifacts/
  CI-1842/
    expected/
      expected-tests.json
      expected-tests.sha256
      shard-manifest.json
    shards/
      shard-1/
        job-metadata.json
        raw/
          junit.xml
        normalized/
          executions.jsonl
        logs/
          runner.log
      shard-2/
        job-metadata.json
        raw/
          junit.xml
        normalized/
          executions.jsonl
        logs/
          runner.log
    aggregate/
      merged-executions.jsonl
      reconciliation.json
      summary.md
~~~

File and folder names are suggestions. Each artifact must carry run ID, commit, suite, and shard metadata.

### 19.2. Illustrative GitHub Actions

~~~yaml
jobs:
  plan:
    runs-on: ubuntu-latest
    outputs:
      shard_matrix: MATRIX_OUTPUT_FROM_PLAN_STEP
    steps:
      - uses: actions/checkout@v4
      - id: plan
        run: node scripts/create-shard-manifest.mjs

  tests:
    needs: plan
    strategy:
      fail-fast: false
      matrix:
        shard: MATRIX_VALUES_FROM_PLAN_JOB
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Run assigned shard
        run: node scripts/run-shard.mjs MATRIX_SHARD
      - name: Upload raw report
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: report-SHARD_ID
          path: artifacts/SHARD_ID/
          if-no-files-found: error

  aggregate:
    needs: [plan, tests]
    if: always()
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/download-artifact@v4
        with:
          pattern: report-*
          path: collected/
          merge-multiple: false
      - name: Reconcile all shards
        run: node scripts/reconcile-shards.mjs
~~~

MATRIX_* values are placeholders to be replaced with actual workflow expressions/outputs. The plan script must generate the manifest prior to dispatch; the run-shard script runs only assigned IDs; the aggregator must verify job results and the expected shard list. In real workflows, handle missing artifacts or failed downloads so a mismatch summary is still produced.

### 19.3. GitLab CI/Jenkins

Use artifacts/reports and always/finally post-steps to retain reports after failure. The aggregation gate must run after all shard jobs and receive both job states and artifact references.

### 19.4. Gate Checks More Than Exit Code

The gate must verify:

- Assignment manifest is valid.
- Required shards were dispatched.
- All expected IDs were assigned.
- All assigned IDs have discovery/start/terminal status per policy.
- No duplicates/unexpected tests.
- Reports are parseable and belong to the right run.
- Test quality outcomes pass.

### 19.5. Keeping the Gate Independent

If a shard fails, the aggregator must still run to report missing IDs. However, the final gate must fail if test quality or reconciliation fails. Do not let `always` turn failure into success.

## 20. Aggregator Design and Pseudocode

The aggregator should be broken into small steps for easy verification.

### 20.1. Processing Pipeline

~~~text
load run metadata
load expected manifest
load shard assignment manifests
load shard job results
load raw reports

validate run/commit/suite/matrix identity
validate shard assignment:
    missing assigned IDs
    unexpected assigned IDs
    duplicate assignments

for each raw report:
    parse with framework adapter
    validate report metadata
    normalize test records
    preserve raw artifact reference

merge normalized records by:
    run_id + matrix_key + logical_test_id

group attempts and calculate final status

reconcile:
    expected vs assigned
    assigned vs discovered
    assigned vs started
    started vs terminal
    terminal vs final outcome

write reconciliation report and evidence links
return non-zero when any required invariant fails
~~~

### 20.2. Never Just Sum Tests Once

Report test totals can contain duplicates, retries, containers, or distinct test invocations. Merge by stable logical ID before computing unique counts.

### 20.3. Handling Report Parser Failures

If a report fails to parse:

- Record the report reference and parser error.
- Preserve the raw artifact.
- Mark the shard/report incomplete.
- Do not skip the report and pass the aggregation.
- Continue parsing other shards to generate a complete mismatch list.

### 20.4. Deterministic Final Status Calculation

Final status must be computed using the versioned retry policy. If two conflicting terminal events occur in the same attempt, do not pick arbitrarily; log conflicting events and fail reconciliation.

### 20.5. Outputting a Readable Summary

The summary needs expected/assigned/discovered/started/attempts/final outcomes, shard states, mismatch IDs, and links to raw evidence.

## 21. Example Run Aggregation

Suppose the expected suite has 12 logical tests divided into three shards of four tests each.

### 21.1. Expected Assignment

| Shard | Expected IDs |
|---|---:|
| shard-1 | 4 |
| shard-2 | 4 |
| shard-3 | 4 |
| Total | 12 |

Assignments are checked to be disjoint and their union equals the expected set.

### 21.2. Shard Results

- Shard 1: four tests started; three passed, one failed.
- Shard 2: four tests started; four passed.
- Shard 3: only two tests started; one passed, one failed; remaining two did not start because the runner was killed.

One test in shard 1 was retried and passed on the second attempt.

### 21.3. Logical Test Summary

| Metric | Value |
|---|---:|
| Expected logical tests | 12 |
| Assigned unique IDs | 12 |
| Started unique IDs | 10 |
| Total attempts | 11 |
| Final passed | 9 |
| Final failed | 1 |
| Not started / not executed | 2 |

The 11 attempts consist of 10 started logical tests plus one retry. The test that failed on attempt one and passed on attempt two counts as one PASSED logical test in the final outcome; thus final outcomes total nine passed, one failed, and two not started. Retries do not increase expected or started unique counts.

### 21.4. Conclusion

Reconciliation must fail because two expected IDs in shard 3 never started and the shard did not complete. Even with nine final passes and one failure, the suite did not execute all 12 logical tests.

### 21.5. Evidence to Retain

- Expected manifest and checksum.
- Shard assignment manifest.
- Job state and runner logs for shard 3.
- Raw reports of all three shards.
- Attempt history for the retried test.
- List of the two missing IDs.
- Reconciliation summary.

## 22. Troubleshooting by Mismatch Type

| Symptom | Causes to Check | Action |
|---|---|---|
| Expected IDs unassigned | Partition algorithm or filter | Rebuild manifest, check union |
| Duplicate assignment | Shard overlap or retry treated as new shard | Check assignment keys and run metadata |
| Assigned but not discovered | Wrong filter/framework engine | Compare effective command and discovery log |
| Discovered but not started | Scheduler, conditions, or cancellation | Inspect skip/abort/start events |
| Started but missing terminal | Runner crash or reporter lost event | Check process/timeout and raw logs |
| Report parse error | Truncated XML/new schema | Keep raw, update adapter and fixtures |
| Shard missing | CI rules, matrix, or runner outage | Check expected jobs and job states |
| Count matches but IDs differ | Duplicates masking missing tests | Compare sets, not just counts |
| Unusually high attempts | Retry storm or full-shard rerun | Analyze retry policy and failure category |
| Large duration skew | Unbalanced count-based partition | Use duration history and greedy balancing |

### 22.1. Prioritize Investigation by Evidence

Start from manifests and job metadata to locate where the test was assigned. Then inspect runner logs, discovery output, and raw reports. Do not start by rerunning the entire suite before knowing which shard is missing or which ID is absent.

### 22.2. Do Not Alter Manifests After Seeing Results

Do not strip missing IDs from the expected manifest to make reconciliation pass. If scope validly changed, create a new versioned manifest with a reason and link it to the run decision.

### 22.3. Reruns Must Create New Attempts

Shard or test reruns need separate attempt/rerun IDs. Keep old reports for failure investigation and result comparison.

## 23. Sharding Operational Metrics

Track sharding effectiveness with metrics that have clear denominators.

| Metric | Formula/Meaning | Usage |
|---|---|---|
| Assignment coverage | Assigned unique IDs / Expected IDs | Verify partitioning |
| Execution coverage | Started unique IDs / Expected IDs | Measure actually started scope |
| Terminal coverage | IDs with terminal result / Started unique IDs | Detect incomplete runs |
| Shard completion rate | Shards with valid state/report / Expected shards | Measure orchestration completeness |
| Duplicate assignment count | Logical IDs assigned to multiple shards | Detect overlap |
| Missing ID count | Expected IDs lacking valid terminal result | Detect omissions |
| Unexpected execution count | Started IDs outside expected/assignment | Detect scope drift |
| Attempt amplification | Total attempts / Started unique IDs | Track retry overhead |
| Shard imbalance | Max shard duration / Mean shard duration | Monitor balance |
| Aggregation duration | Time from shard finish to summary | Measure reporting bottleneck |
| Report availability | Valid reports / Expected reports | Monitor evidence availability |
| Reconciliation failure rate | Runs with mismatch / Required runs | Evaluate process stability |

Do not optimize shard imbalance by shrinking test scope. Read alongside execution coverage, failure rate, report completeness, and runner cost.

## 24. End-to-End Implementation Checklist

### Expected and Identity

- [ ] Expected test set is generated before execution.
- [ ] Expected source is independent of runtime filters.
- [ ] Logical test IDs are stable and versioned.
- [ ] Parameterized/dynamic/matrix invocations are handled explicitly.
- [ ] Exclusions have reasons and approvals.

### Shard Assignment

- [ ] Shard manifest is saved.
- [ ] Every expected ID is assigned.
- [ ] Assignments do not overlap outside policy.
- [ ] Algorithm/version and checksums are recorded.
- [ ] Shard count fits runner capacity.
- [ ] Estimated duration and resource constraints are considered.

### Execution and Evidence

- [ ] Each shard records run/shard/matrix/attempt metadata.
- [ ] Tests run only IDs belonging to the assignment.
- [ ] Retries are logged separately.
- [ ] Raw reports are uploaded after failure when possible.
- [ ] Job state, exit code, and artifact state are saved.
- [ ] Cancelled/crashed/missing shards are classified.

### Aggregation and Gate

- [ ] Reports are normalized using a versioned adapter.
- [ ] Merged by logical test ID.
- [ ] Raw records, unique tests, and attempt counts are separated.
- [ ] Missing/duplicate/unexpected are checked by ID set.
- [ ] Started tests missing terminal results are marked incomplete.
- [ ] All required shards/matrices have results.
- [ ] Reconciliation gate fails when invariants are not met.
- [ ] Summary includes mismatch IDs and evidence links.

### Operations

- [ ] Metrics exist for coverage, shard balance, and retries.
- [ ] Process exists for parser/framework upgrades.
- [ ] Negative tests exist for missing shards/reports and duplicates.
- [ ] Reruns preserve attempt history.
- [ ] Manifests/reports are retained per retention policy.

## 25. Operational Principles to Remember

- The expected manifest is the pre-execution reference.
- Logical test ID represents behavior; shard and attempt are execution metadata.
- Shard assignments must be both disjoint and cover the entire expected set.
- Choose partitioning algorithms based on duration, stability, and resource constraints.
- Save assignment manifests so distribution can be reproduced.
- Every shard must upload raw reports and job metadata.
- Normalize framework reports before merging.
- Merge by logical test ID while keeping attempt histories separate.
- Never substitute total testcase record counts for ID reconciliation.
- Missing shards, missing reports, and incomplete tests must fail the gate per policy.
- Required matrix dimensions must be reconciled separately.
- Retries do not compensate for other missing tests.
- Keep raw evidence, manifests, checksums, and mismatch summaries for traceability.

Sharding only accelerates testing when partitioning and aggregation are verifiable. When the expected set is frozen, assignments are validated, every attempt is recorded, and the aggregator reconciles full IDs and statuses, the team can run in parallel while proving no mandatory test was skipped.
