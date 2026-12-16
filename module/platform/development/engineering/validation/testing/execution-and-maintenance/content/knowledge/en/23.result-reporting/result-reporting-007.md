# Reconciling Expected Test Counts with Actually Executed Tests

A test suite can report "PASS" even when part of the expected tests were never discovered, were skipped, or never ran because the runner stopped mid-way. Conversely, the test count in a report may exceed the plan due to retries, duplicate execution across shards, or parameterized tests creating multiple invocations. Looking solely at total passed/failed numbers is insufficient to verify whether the suite ran completely.

**Reconciling expected test counts with actually executed tests** is the process of comparing the pre-execution selected test scope against tests discovered by the framework, tests that actually started, final outcomes, and generated attempts. The objective is to detect missing tests, unplanned executions, unexpected skips, duplicates, abnormal retries, and incomplete reports.

This lesson explains how to establish the right expected denominator, separate test cases from invocations and attempts, normalize statuses across frameworks, reconcile by shard/matrix, handle dynamic/parameterized tests, and integrate reconciliation into CI gates. Reconciliation outputs must clearly identify which tests were expected, which ran, which did not run, and why.

After this lesson, learners can:

- Determine the expected test set from inventory, filters, tags, suites, and matrices.
- Distinguish test definitions, test invocations, unique test executions, and retry attempts.
- Distinguish discovered, started, passed, failed, aborted, skipped, canceled, and unreported tests.
- Compute execution coverage, discovery coverage, pass rate, and retry amplification with clear denominators.
- Reconcile test counts across JUnit, Maven Surefire/Failsafe, Gradle, pytest, and CI reports.
- Detect missing tests, unplanned executions, and duplicate runs across shards.
- Handle parameterized, dynamic, generated, and flaky tests.
- Aggregate results across multiple browsers/OSes/shards without miscounting.
- Configure reconciliation gates and alerts when counts diverge.
- Store manifests, reports, and evidence to trace every run.

## 1. Why Is Reconciling Test Counts Necessary?

Test reports typically show passed, failed, skipped, and duration counts. Those numbers carry meaning only when you know the scope over which they were calculated.

For example, the plan has 500 tests, yet the report lists only 420 tests. The pipeline may still appear green if the remaining 80 tests were dropped by a misconfigured selection filter. In another scenario, the report shows 520 tests because 20 tests were retried; that does not mean the suite verified 20 extra independent tests.

Reconciliation answers:

- How many tests were expected to run?
- How many tests did the framework discover?
- How many tests actually started?
- How many tests finished with a final outcome?
- How many tests were skipped, canceled, or went unreported?
- How many attempts came from retries or reruns?
- Did any tests run outside selection or execute twice?
- Did all shards and jobs contribute complete results?

### 1.1. Miscounting Skews Quality Conclusions

A pipeline can encounter situations such as:

- Tests dropped due to an incorrect tag expression.
- Newly added tests missing from the CI suite.
- Disabled tests still counted in inventory.
- Tests skipped due to unmet preconditions.
- Runner killed before flushing reports.
- Retries inflating total testcase records.
- Shard overlap causing the same test to appear in multiple reports.
- Parameterized tests counted as one method or many invocations depending on the tool.

Without separating these cases, teams risk reporting inaccurate coverage or pass rates.

### 1.2. Test Counts Are Evidence of Execution Scope

Test counts do not replace test outcomes, yet they confirm whether outcomes represent the committed scope. A suite with 100% pass across 70% of expected tests has still fallen short of its verification goal.

### 1.3. Reconciliation Must Bind to the Same Version and Selection

Never compare the expected count of the current commit against actual counts from another commit, branch, or filter set. Every reconciliation must bind to a specific run ID, commit, suite, filter, matrix, and discovery configuration.

## 2. Distinguishing Counting Units

Before calculating, agree on what "one test" means.

### 2.1. Test Definition

A test definition is a test declared in source code or a test inventory. For example, one method `shouldCreateOrder()` is one definition.

One definition can generate multiple invocations when using parameterized tests, data providers, or running across multiple browsers/OSes.

### 2.2. Test Invocation

An invocation is one application of a test definition with a specific parameter set or dimension.

Examples:

- Method `shouldFormatDate()` run with locale `vi-VN`.
- The same method run with locale `en-US`.
- The same method run on Chromium and Firefox.

Depending on testing goals, each combination may count as a separate invocation.

### 2.3. Unique Logical Test

A unique logical test is an invocation identified by a stable ID within a run's scope. This is the right unit for comparing expected vs. actual without retries inflating counts.

A test ID can be composed from:

- Stable test case ID.
- Parameter/invocation ID.
- Browser/OS/device dimension if the matrix is part of test scope.
- Feature/configuration dimension if it defines a distinct test case.

Never include the attempt number in a logical test ID, because retries belong to the same test.

### 2.4. Execution Attempt

An attempt is one start of execution for a logical test. If a test fails and retries, one logical test has two attempts.

Example:

| Logical Test | Attempt | Result |
|---|---:|---|
| `orders.create.valid` | 1 | FAILED |
| `orders.create.valid` | 2 | PASSED |

This represents one logical test and two attempts. Summing both records as two independent tests inflates reported test scope.

### 2.5. Run, Shard, and Matrix

- **Run:** the entire CI execution.
- **Shard:** a subset of tests assigned to one worker/job.
- **Matrix:** an execution dimension such as browser, OS, runtime, or database version.
- **Attempt:** one try of a logical test within a run/shard/matrix.

When a browser matrix is required scope, Chromium and Firefox are two distinct invocations. When Chromium retries, attempts increase while logical invocations stay constant.

## 3. Determining the Expected Test Set

Expected count should not come from counting every test method in the repository. Determine the exact scope intended to run in that pipeline execution.

### 3.1. Expected Sources

An expected test set can be derived from:

- Test inventory or test management system.
- Test suite configured for the pipeline.
- Tag/marker expressions.
- Package/module/path selection.
- Test impact analysis.
- Browser/OS/runtime matrix.
- Defined parameterized datasets.
- Test list remaining after policy application.

Whichever source serves as baseline must be recorded in the manifest.

### 3.2. Order of Generating the Expected Set

A reference workflow:

1. Select modules/suites to run.
2. Apply include/exclude patterns.
3. Apply tags/markers and test categories.
4. Apply branch- or change-based selection if used.
5. Expand parameterized/data-driven invocations.
6. Expand matrix dimensions.
7. Normalize logical test IDs.
8. Deduplicate within the expected inventory.
9. Write the expected manifest before execution starts.

### 3.3. Distinguishing Inventory from Selection

An inventory might hold 1,000 tests while a pull request selects only 120 tests. The expected count for that pull request run is 120, not 1,000.

Record separately:

- Inventory count: tests managed in the source repository/catalog.
- Eligible count: tests qualifying under policy.
- Selected count: tests chosen for the run.
- Expected invocation count: logical invocations after parameter/matrix expansion.

Use only `expected invocation count` as the primary denominator during execution reconciliation.

### 3.4. Excluded Tests Must Have Reasons

Tests dropped via tags, platforms, or policies sit outside the expected set, yet deserve an exclusion summary:

- Test ID or group.
- Exclusion rule.
- Reason.
- Applicable branch/environment.
- Policy owner if needed.

This separates "omitted by design" from "lost due to misconfiguration."

## 4. Discovery, Selection, and Execution Are Three Separate Steps

A test may sit in the expected set yet go undiscovered; be discovered yet never start; or start yet lack a final outcome.

### 4.1. Expected

The list of logical test invocations the run commits to executing.

### 4.2. Discovered

Tests found and registered by the framework during the run. Total discovered may include IDs outside expected; compare ID sets rather than comparing totals alone.

### 4.3. Selected

Tests chosen by the scheduler to run after the framework applies filters, ordering, and execution conditions. Some frameworks combine selection with discovery, so adapters must state definitions clearly.

### 4.4. Started

Tests with at least one start event. This is the right milestone to confirm a test actually began executing.

### 4.5. Completed

Tests holding a terminal status such as pass, fail, or aborted. A test that started before the runner vanished lacks a terminal event and is incomplete—never count it as passing.

### 4.6. Distinction Table

| Stage | Question | Example Issue |
|---|---|---|
| Expected | Which tests must the run execute? | Wrong selection manifest |
| Discovered | Did the framework find the test? | Missing plugin or naming rule |
| Selected | Did the scheduler queue the test for execution? | Filter or condition excluded test |
| Started | Did the test begin? | Runner crash, queue/capacity issue |
| Completed | Did the test reach a final outcome? | Process killed, report truncated |
| Reported | Did the result appear in the report? | Reporter/listener failed to flush |

Never equate `discovered` with `started`, or `started` with `completed`.

## 5. Normalizing Test Statuses

Frameworks use differing status names and counting rules. Normalize to a common model before aggregating.

### 5.1. Final Status of a Logical Test

A model can use:

| Normalized Status | Meaning |
|---|---|
| PASSED | Test finished and assertions passed |
| FAILED | Assertion or execution error caused test failure |
| ABORTED | Test started but aborted/failed assumption/canceled mid-run |
| SKIPPED | Test was recognized but did not start due to runtime condition or assumption |
| CANCELED_BEFORE_START | Run/shard was canceled before the test started |
| INCOMPLETE | Test started but has no terminal result |
| UNCLASSIFIED_BEFORE_START | Test was in expected set but lacks an explainable start, skip, or cancel event |
| NOT_DISCOVERED | Expected test was not found by the framework |
| UNEXPECTED | Framework executed a test outside the expected set |

These statuses must be mutually exclusive when producing the final outcome per logical test. If a framework emits multiple events, adapters apply precedence rules to pick the final status while keeping original events in raw reports.

### 5.2. Attempt Statuses

Individual attempts can carry distinct statuses:

- PASSED.
- FAILED.
- ABORTED.
- TIMED_OUT.
- CANCELED.
- INFRA_ERROR.
- INCOMPLETE.

A logical test may have multiple attempts, but only one final status per retry policy.

### 5.3. Disabled and Filtered Differ from Skipped

Tests disabled or filtered out before the run usually sit outside that execution's expected set. Tests that were selected but marked skipped by the framework due to assumptions or runtime conditions should be reported separately.

Do not add every disabled test in the repository into a pipeline's skipped count if they were never in its expected selection.

### 5.4. Aborted Differs from Failed

A test may abort due to an unmet assumption or unsuitable environment condition. Some frameworks categorize aborts separately. Never auto-treat aborts as passes; nor lump aborts into failures without preserving the reason.

### 5.5. Canceled Differs from Skipped

Canceled usually reflects a stopped run or job. Skipped usually reflects an unmet test condition or disabled test. Separating both distinguishes test-policy decisions from orchestration interrupts.

If a test started and then got canceled, map it to terminal status `ABORTED` when the framework records termination; if no terminal event exists, keep `INCOMPLETE` and record the cancellation source in attempt metadata.

## 6. Count Reconciliation Formulas

Using consistent notation keeps reports and dashboards unambiguous.

### 6.1. Key Variables

- \(E\): number of expected logical test invocations.
- \(D\): number of expected logical test IDs appearing in discovery (intersection of expected and discovered sets).
- \(D_{all}\): total logical test IDs discovered, including IDs outside the expected set.
- \(X\): number of logical test invocations with at least one start event.
- \(A\): total execution attempts of expected logical tests, including retries.
- \(P\): number of logical tests finally `PASSED`.
- \(F\): number of logical tests finally `FAILED`.
- \(B\): number of logical tests that started and ended `ABORTED`.
- \(I\): number of logical tests that started without a terminal result.
- \(S\): number of logical tests `SKIPPED` before start.
- \(C\): number of logical tests `CANCELED` before start.
- \(N\): number of expected logical tests `NOT_DISCOVERED`.
- \(U\): number of expected logical tests discovered with no explainable start, skip, or cancel event.

### 6.2. Reconciliation by Final Outcome

When every expected logical test receives exactly one final status:

\[
E = P + F + B + I + S + C + N + U
\]

These buckets must not overlap. If a test retried, count the logical test only once in final outcomes.

### 6.3. Started Tests

\[
X = P + F + B + I
\]

This is the count of unique logical tests with at least one start event.

### 6.4. Total Attempts

\[
A \geq X
\]

When retries or reruns occur, \(A\) exceeds \(X\). Without retries, each started logical test typically has one attempt. Verify whether adapters count attempts whose reports were lost or whose processes restarted.

### 6.5. Gap Between Expected and Started

\[
Gap_{not\_started} = E - X
\]

This gap must decompose into skipped, canceled before start, not discovered, and unclassified-before-start. If any portion remains unexplained, reconciliation is incomplete.

\[
Gap_{not\_started} = S + C + N + U
\]

### 6.6. Discovery Mismatch

\[
D = |ExpectedIDs \cap DiscoveredIDs|
\]

\[
MissingDiscovery = |ExpectedIDs - DiscoveredIDs| = E - D
\]

\[
UnexpectedDiscovery = |DiscoveredIDs - ExpectedIDs|
\]

Compare by ID set, not merely by total count. Two sets of equal size but different test IDs are still a mismatch.

## 7. Example Reconciliation of a Test Run

Suppose a pipeline expects to run 120 logical test invocations. After aggregating reports:

- Expected: 120.
- Discovered expected IDs: 119; unexpected discovered IDs: 0.
- Started unique: 116.
- Total attempts: 121.
- Passed: 108.
- Failed: 5.
- Aborted after start: 1.
- Incomplete after start: 2.
- Skipped before start: 2.
- Canceled before start: 1.
- Not discovered: 1.
- Unclassified before start: 0.

Check:

\[
X = 108 + 5 + 1 + 2 = 116
\]

\[
E = 108 + 5 + 1 + 2 + 2 + 1 + 1 = 120
\]

\[
Gap_{not\_started} = 120 - 116 = 4
\]

The four unstarted tests are accounted for by two skipped, one canceled, and one not discovered; zero tests remain unclassified-before-start. There are five extra attempts beyond the 116 started logical tests:

\[
RetryAttempts = 121 - 116 = 5
\]

This is the count of additional attempts, not necessarily five distinct logical tests.

### 7.1. Rates in the Example

- Discovery coverage: \(D/E = 119/120 = 99.17\%\), where \(D\) counts only expected IDs that were discovered.
- Execution coverage: \(116/120 = 96.67\%\).
- Terminal outcome coverage: \((108+5+1)/120 = 95\%\).
- Pass rate over tests with pass/fail verdicts: \(108/(108+5) = 95.58\%\).
- Attempt amplification: \(121/116 = 1.043\).

Pass rate here excludes aborted and incomplete tests from the denominator. Reports must document this convention explicitly. If an organization treats aborted as failures, state that policy explicitly without silently altering formulas.

### 7.2. Operational Conclusion

The pipeline cannot be considered fully complete merely because 108 passing and 5 failing tests were reported. Investigate the one undiscovered test, two incomplete tests, and one canceled test. Also analyze the five retry attempts to identify flaky tests or transient infrastructure failures.

## 8. Building the Expected Manifest

The expected manifest captures test scope before execution starts. It provides a verifiable baseline for reconciliation.

### 8.1. Manifest Contents

Store:

- Run ID and commit.
- Suite/module.
- Include/exclude filters.
- Tag/marker expressions.
- Test runner and version.
- Test discovery plugin/engine.
- Matrix dimensions.
- Shard counts and assignments.
- Expected logical test IDs or a reproducible list.
- Parameter/dataset version.
- Generation timestamp.
- Reasons tests were excluded from inventory if needed.

### 8.2. Example Expected Manifest

~~~json
{
  "run_id": "CI-1842",
  "commit": "7f3a2c1",
  "suite": "checkout-regression",
  "selection": {
    "include_tags": ["regression", "checkout"],
    "exclude_tags": ["manual", "quarantined"],
    "matrix": {
      "browser": ["chromium", "firefox"]
    }
  },
  "expected": {
    "logical_invocations": 120,
    "unique_test_ids": 120,
    "source": "test-selection-manifest-v3"
  },
  "runner": {
    "framework": "JUnit Platform",
    "framework_version": "recorded-by-build"
  },
  "generated_at": "2026-12-11T04:30:00Z"
}
~~~

This is an illustrative example. Counts and IDs must come from actual test selection. Never hardcode historical counts if test sets change per commit.

### 8.3. Storing the ID List When Possible

Storing only `expected_count: 120` is not enough to identify which tests went missing. Store the list of stable IDs or a reproducible selection manifest file.

If the list is large, store a separate file with a checksum referenced in the manifest.

### 8.4. Generating Expected Before Running

Do not build the expected list by reading post-execution reports, because missing tests may already be absent from those reports. Expected scope must freeze before the scheduler starts or before runtime discovery can shift.

If tests are generated purely dynamically at runtime, store the static expected scope alongside a post-discovery manifest, and report both stages explicitly.

## 9. Normalizing Test IDs for Comparison

Comparing by display names easily produces false duplicates or false missing tests. Define stable IDs.

### 9.1. ID Components

A logical test ID can follow:

~~~text
<module>/<class-or-feature>/<test-case>/<invocation>/<matrix>
~~~

Example:

~~~text
checkout/OrderApiTest/createOrder/locale-vi-VN/browser-chromium
~~~

Exclude attempt numbers, timestamps, or shard IDs from logical IDs; those belong to execution metadata.

### 9.2. Parameterized Tests

For parameterized tests, include a parameter case ID or normalized parameter value in the ID. Avoid dumping full object `toString()` outputs if they contain unstable or sensitive data.

Examples:

- `price-rounding/currency-VND`
- `price-rounding/currency-USD`

### 9.3. Dynamic Tests

Dynamic tests may be generated at runtime. Build IDs from the parent test ID plus a stable child display name or key. If child IDs shift with generation order, cross-run comparisons will break.

### 9.4. Matrix Tests

If a test runs across multiple browsers or runtimes and each dimension is an explicit requirement, include that dimension in the logical ID. If a matrix is purely infrastructure distribution that does not alter the test case, omit that dimension from identity.

Identity rules must match across the expected generator, test framework adapters, and report aggregator.

## 10. Reconciling Parameterized and Data-Driven Tests

Parameterized tests produce multiple invocations from one definition. Counting methods understates executed cases.

### 10.1. Count Definitions or Invocations?

For example, one method verifying 8 currencies:

- Definition count: 1.
- Invocation count: 8.
- Attempt count: potentially higher than 8 if retried.

If the test requirement is verifying all 8 currencies, the expected count must be 8 invocations.

### 10.2. Data Providers Varying by Environment

When test data comes from a database or API, invocation counts can fluctuate. Store a dataset snapshot/reference, or at minimum record:

- Dataset version.
- Number of selected records.
- Filter query/version.
- Checksum or data batch ID.
- Snapshot timestamp.

If a dataset yields 9 records instead of 10, reports must expose the gap between expected data volume and actual invocations.

### 10.3. Do Not Collapse Test IDs Across Parameters

If every invocation shares only the method name, aggregators may collapse 8 invocations into one. Use a parameter index or stable case key to differentiate them, avoiding raw indices if dataset order is unstable.

## 11. Reconciling Retries and Flaky Tests

Retries increase execution tries, not expected logical tests.

### 11.1. Store Attempts Separately

Each attempt needs:

- Logical test ID.
- Attempt number.
- Start/end timestamps.
- Worker/shard.
- Outcome.
- Failure category.
- Log/artifact reference.

Never overwrite the initial attempt with a retry report.

### 11.2. Final Status vs. Attempt Status

Example:

| Test ID | Attempt 1 | Attempt 2 | Final Status |
|---|---|---|---|
| `checkout.submit` | FAILED | PASSED | PASSED/RECOVERED per policy |
| `orders.cancel` | FAILED | FAILED | FAILED |
| `profile.load` | PASSED | - | PASSED |

Logical test count is 3; attempt count is 5. Final status holds exactly one status per logical test.

### 11.3. Retries Must Not Mask Missing Tests

If a test went undiscovered or never started, retrying other tests cannot compensate for the missing test. Reconciliation must inspect ID sets and attempt histories.

### 11.4. Retry Metrics

Track:

\[
RetryRate = \frac{UniqueTestsWithRetry}{UniqueTestsStarted}
\]

\[
AttemptAmplification = \frac{TotalAttempts}{UniqueTestsStarted}
\]

Define clearly whether retries cover automatic reruns, manual reruns, or framework retries only. Do not blend them without distinction.

## 12. Reconciling Parallel and Multi-Shard Tests

Parallel execution generates multiple reports. Merge carefully to avoid omissions or double counting.

### 12.1. Expected Assignment per Shard

The expected manifest can partition test IDs across non-overlapping shards:

- Shard 1: 40 IDs.
- Shard 2: 40 IDs.
- Shard 3: 40 IDs.

Total expected is 120 when assignments are disjoint.

### 12.2. Checking Shard Overlap and Missing Tests

For each shard, compare:

- Shard's expected IDs.
- Discovered IDs.
- Started IDs.
- Reported IDs.
- Shard completion state.

Then merge using set union:

\[
ActualUnique = |S_1 \cup S_2 \cup \dots \cup S_n|
\]

Never simply sum testcase records across shard reports when the same ID can appear in multiple shards.

### 12.3. Distinguishing Intentional Duplicates

You may intentionally run the same test across multiple browsers, OSes, or runtimes. When doing so, that dimension must be part of the logical ID. If two shards execute the exact same ID and matrix dimension unintentionally, record it as a duplicate execution.

### 12.4. Missing Shards

If a shard fails to upload its report or a runner disappears:

- Keep shard state as missing/incomplete.
- Do not infer the shard contained zero tests.
- Do not treat that shard's tests as intentionally skipped.
- Compare expected assignments against manifests and runner heartbeats.
- Retry the shard if safe, while preserving old attempts.

### 12.5. Rebalancing Shards Does Not Change Expected Count

Moving tests from shard 1 to shard 2 leaves total expected logical tests unchanged. Still, version assignments so each run's results remain explainable.

## 13. Dynamic Tests and Runtime Discovery

Some frameworks generate tests from runtime data, system state, or discovery-time code. Expected counts may not be fully known before launch.

### 13.1. Separating Static Expected from Runtime Discovered

Store both figures:

- Static expected: committed scope per suite/config.
- Runtime discovered: logical invocations generated by the framework after discovery.

If dynamic children are generated only after calling an API or reading a fixture, store discovery outputs and input references.

### 13.2. Defining Variance Thresholds

Enforce rules such as:

- Discovered count equals expected count.
- Or discovered count falls within an acceptable range.
- Or all mandatory test IDs are present while dynamic IDs follow validation rules.

Never use a percentage tolerance to hide the disappearance of a critical test. Critical tests should be reconciled by mandatory ID.

### 13.3. Runtime-Generated Data

When invocation counts depend on runtime data, store the data snapshot ID, record count, and selection query. If exact reproduction is impossible, document the bounds of the expected count in the report.

### 13.4. Discovery Errors

If the test engine errors during discovery, never report `expected=0, actual=0, pass`. The right status is discovery error or run incomplete; pipeline gates must block a pass verdict.

## 14. Reconciling Skipped, Disabled, and Unexecuted Tests

Every unexecuted count needs a concrete reason.

### 14.1. Categories of Unexecuted Tests

- Excluded prior to selection.
- Disabled/ignored via annotation or marker.
- Skipped due to assumption/precondition.
- Canceled before start.
- Not discovered.
- Runner lost or incomplete report.
- Dependency/environment setup failed.
- Shard never started.

### 14.2. Excluded Tests Sit Outside Expected

When tests are scoped out by policy, keep them out of expected count. Still emit an exclusion summary for scope reviews.

### 14.3. Skipped Tests Inside the Expected Set

If a test was selected and a runtime condition caused a skip, it remains in the expected set and counts under skipped. Policy may permit reasoned skips, yet should not auto-accept every skip blindly.

### 14.4. Skips Without Reasons

If a report shows skipped without a reason, record `SKIPPED_UNKNOWN_REASON` or equivalent in normalized reports. Investigate filters, assumptions, environment conditions, or framework listeners.

### 14.5. Canceled and Incomplete

Canceled due to a stopped pipeline differs from a designed skip. Incomplete typically indicates a test started without emitting a terminal event. Both must surface separately in reports.

## 15. Reading Test Counts from Frameworks

Frameworks and reporters name fields differently. Build normalization adapters instead of summing similarly named fields directly.

### 15.1. JUnit Platform / JUnit Jupiter

JUnit Platform's `TestExecutionSummary` provides counters such as:

- Tests found.
- Tests started.
- Tests skipped.
- Tests succeeded.
- Tests failed.
- Tests aborted.
- Separate container counts.

Never add container counts into test counts. Containers such as test classes or suites are not test invocations. Check the semantics and version of your engine/listener, especially for dynamic and parameterized tests.

### 15.2. Maven Surefire and Failsafe

Surefire/Failsafe typically emit XML reports with attributes like `tests`, `failures`, `errors`, `skipped`, and duration. These attributes help summarize, yet may not distinguish logical tests from attempts or cross-shard duplicates.

Parse testcase records and needed metadata to reconcile by ID. Never sum both aggregated reports and sub-reports describing the same tests.

### 15.3. Gradle Test

Gradle stores binary test results and XML/HTML reports depending on configuration. XML reports usually live under `build/test-results/`. With multiple test tasks, forks, or subprojects, collect each task's output cleanly and avoid double-reading merged reports alongside raw reports.

### 15.4. pytest

pytest displays collected counts and outcomes like passed, failed, skipped, xfailed, xpassed, and errors. Under xdist, final reports aggregate across workers; preserve worker/attempt context when investigating distributed failures.

`xfailed` differs from normal passes; `xpassed` means a test marked expected-failure unexpectedly passed. Policy must define how they map to final statuses.

### 15.5. Cucumber/BDD

Cucumber may report features, rules, scenarios, examples, and steps. Never add step counts into scenario counts. A Scenario Outline can generate multiple example invocations. Pick the unit matching requirements and keep scenario- and step-level summaries separate if needed.

### 15.6. Normalizing Before Aggregating

A normalized record should contain:

~~~json
{
  "logical_test_id": "checkout.OrderTest.createOrder.locale-vi",
  "run_id": "CI-1842",
  "shard_id": "shard-02",
  "attempt": 1,
  "framework": "JUnit Platform",
  "event": "terminal",
  "status": "FAILED",
  "duration_ms": 842,
  "failure_category": "assertion"
}
~~~

This is an illustrative internal structure. Adapters must keep raw report references to audit discrepancies when normalized counts mismatch.

## 16. Example: Reading JUnit XML

JUnit XML is not a single rigid specification implemented identically everywhere, yet its common `testsuite/testcase` structure works well as adapter input.

### 16.1. Sample Report

~~~xml
<testsuite name="OrderServiceTest"
           tests="4"
           failures="1"
           errors="0"
           skipped="1"
           time="2.41">
  <testcase classname="com.example.OrderServiceTest"
            name="createsOrder"
            time="0.42" />
  <testcase classname="com.example.OrderServiceTest"
            name="rejectsInvalidAddress"
            time="0.18">
    <failure message="Expected 400 but was 500">
      Assertion details and stack trace
    </failure>
  </testcase>
  <testcase classname="com.example.OrderServiceTest"
            name="requiresExternalGateway"
            time="0">
    <skipped message="Gateway unavailable" />
  </testcase>
  <testcase classname="com.example.OrderServiceTest"
            name="calculatesTax"
            time="0.31" />
</testsuite>
~~~

This example has four testcase records: two passed, one failed, and one skipped. Total test records equal 4; how many actually started depends on reporter semantics and how skips were emitted. Never read `tests` alone and conclude all four actually executed.

### 16.2. Illustrative Parser

Use an XML parser to inspect each `<testcase>`, classify child nodes, and emit normalized records. The following Python snippet illustrates a simple report only:

~~~python
from pathlib import Path
import xml.etree.ElementTree as ET

def read_junit_report(report_path):
    root = ET.parse(report_path).getroot()
    records = []

    for case in root.iter("testcase"):
        status = "PASSED"
        failure = case.find("failure")
        error = case.find("error")
        skipped = case.find("skipped")

        if failure is not None:
            status = "FAILED"
        elif error is not None:
            status = "ERROR"
        elif skipped is not None:
            status = "SKIPPED"

        logical_id = "{}::{}".format(
            case.get("classname", ""),
            case.get("name", "")
        )

        records.append({
            "logical_test_id": logical_id,
            "status": status,
            "duration_seconds": float(case.get("time", "0"))
        })

    return records

all_records = []
for report in Path("target").rglob("TEST-*.xml"):
    all_records.extend(read_junit_report(report))

print("testcase_records:", len(all_records))
~~~

This parser counts testcase records found across matched files. It does not deduplicate retries, separate attempts, or handle custom adapters for parameterized tests, nested suites, duplicate reports, or extended formats. Never use `classname::name` as a stable ID if the reporter omits parameter values from names.

### 16.3. Do Not Double-Count Summaries and Testcase Records

Some reports use a root `<testsuites>` element containing multiple `<testsuite>` elements. Use `root.iter("testcase")` to traverse testcase records; never sum `tests` attributes across root and child suites simultaneously.

### 16.4. Checking for Missing or Empty Reports

If the expected set has 200 tests and zero XML files exist, the status is not "0 failed." Report `REPORT_MISSING` or `REPORT_EMPTY` and classify the execution as incomplete.

## 17. Aggregating and Reconciling Results

Reconciliation needs two layers: aggregate count comparison and identity set comparison.

### 17.1. Count Reconciliation

Verify equations:

- Expected equals the sum of final outcome buckets.
- Started equals unique logical tests that began.
- Attempts are at least as large as started unique tests.
- Discovered count aligns with expected per policy.
- Every shard has a report or an explicit missing status.

### 17.2. ID Reconciliation

Compute sets:

- Missing discovery: expected IDs absent from discovery.
- Unexpected discovery: discovered IDs outside expected.
- Missing execution: expected IDs lacking start events.
- Unexpected execution: started IDs outside expected.
- Duplicate execution: one logical ID having multiple executions outside retry/matrix policy.
- Missing terminal: started IDs lacking terminal outcomes.

ID reconciliation matters more than total counts. Expected `{A, B, C}` vs. actual `{A, B, X}` matches count 3, yet test `C` is missing and `X` ran unexpectedly.

### 17.3. Checking Duplicates

Duplicates can stem from:

- Shard assignment overlap.
- Jobs running the same suite twice.
- Retries counted as new tests.
- Reports uploaded twice.
- Matrix dimensions omitted or misapplied in logical IDs.
- Test discovery plugins emitting duplicate records.

Separate duplicate report records from genuine duplicate executions using run ID, shard, attempt, and timestamp.

### 17.4. Checking Terminal Results

A test can have a start event without a final result because:

- Process crashed.
- Runner was killed.
- Reporter failed to flush.
- Test timed out and the listener missed emitting a terminal event.
- Artifacts were truncated.

Never assign pass to tests missing terminal results. Mark them incomplete and investigate.

## 18. Integrating Reconciliation into CI/CD Gates

Count reconciliation should run as an explicit step after all test jobs/shards finish and upload reports.

### 18.1. Pipeline Flow

~~~mermaid
flowchart TD
    A[Generate expected manifest] --> B[Run test shards]
    B --> C[Upload raw reports]
    C --> D[Normalize test events]
    D --> E[Merge by logical test ID]
    E --> F[Reconcile expected vs actual]
    F --> G{Counts and IDs consistent?}
    G -->|Yes| H[Publish summary]
    G -->|No| I[Fail reconciliation gate]
    H --> J[Evaluate quality gate]
    I --> K[Publish mismatch evidence]
    J --> L[Continue release decision]
    K --> M[Block release]
~~~

Report uploads and reconciliation must run even when test jobs fail. Reconciliation may conclude `INCOMPLETE` while still publishing the report so investigators see which tests are missing.

### 18.2. Gate Conditions

A gate can require:

- Expected manifest exists and matches the right commit/run.
- All mandatory shards reported status.
- No expected IDs missing from discovery outside policy.
- No unexpected IDs.
- No duplicate executions outside retry/matrix policy.
- Every started test has a terminal result or is classified incomplete.
- Missing/incomplete counts remain within allowed thresholds.
- Required test results pass quality gates.

### 18.3. Do Not Gate on Total Count Alone

Do not check only `expected_count == actual_count`. Compare ID sets, attempts, shards, and statuses. Two different sets can share the exact same count.

### 18.4. GitHub Actions Example

~~~yaml
jobs:
  reconcile:
    needs: [unit-tests, integration-tests]
    if: always()
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Download test reports
        uses: actions/download-artifact@v4
        with:
          pattern: test-report-*
          path: collected-reports/
          merge-multiple: true

      - name: Reconcile expected and actual tests
        run: node scripts/reconcile-tests.mjs
        env:
          EXPECTED_MANIFEST: reports/expected-tests.json
          REPORT_DIR: collected-reports/

      - name: Upload reconciliation summary
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: test-reconciliation
          path: reports/reconciliation/
          if-no-files-found: ignore
~~~

This is an illustrative structure. The reconciliation script must exit non-zero when gates fail while writing its summary prior to exiting. If a test job was canceled or failed to upload reports, reconciliation must surface the missing shard/report; `always()` cannot recover artifacts never created.

### 18.5. Separating Reconciliation Gates from Test Quality Gates

- Reconciliation gate answers: was the expected scope fully discovered, executed, and reported?
- Test quality gate answers: did the executed tests pass per policy?

Reconciliation can pass while the test quality gate fails due to assertion failures. Conversely, executed tests may pass while reconciliation fails because a subset of tests went missing. Report both gates separately.

## 19. Designing Readable Reconciliation Reports

Reports should lead with a summary, then provide ID lists and reasons.

### 19.1. Sample Summary

~~~text
Run: CI-1842
Commit: 7f3a2c1
Suite: checkout-regression

Expected logical tests : 120
Discovered expected IDs: 119
Unexpected discovered  : 0
Started unique         : 116
Total attempts         : 121

Final outcomes:
  Passed               : 108
  Failed               : 5
  Aborted after start   : 1
  Incomplete            : 2
  Skipped before start  : 2
  Canceled before start : 1
  Not discovered        : 1
  Unclassified before start: 0

Reconciliation: INCOMPLETE
Reasons:
  - 1 expected test not discovered
  - 2 started tests have no terminal result
  - 1 test canceled before start
  - 2 tests skipped before start
~~~

This summary lets reviewers spot gaps and statuses immediately. Follow-up sections should list missing test IDs rather than showing totals alone.

### 19.2. Mismatch Lists

Include tables for:

- Missing discovery IDs.
- Unexpected discovery IDs.
- Missing start IDs.
- Incomplete IDs.
- Duplicate IDs and report locations.
- Skipped IDs and skip reasons.
- Canceled IDs and cancellation sources.
- Shards missing reports.

### 19.3. Links to Raw Evidence

Every mismatch should link to:

- Raw XML/JSON reports.
- Job/shard logs.
- Framework discovery outputs.
- Test selection manifests.
- Attempt reports.
- Runner diagnostics if available.

Do not save merely a screenshot of the summary; investigators need direct access to source data.

## 20. Handling Special Cases

### 20.1. Tests Added or Deleted in the Same Commit

The expected manifest must be generated from the commit being tested. When comparing against a baseline, classify tests as added/removed/renamed. Never treat a new test as unexpected if it belongs to that commit's source and selection policy.

### 20.2. Renaming Test IDs

Renaming a class/method can trigger one missing ID and one unexpected ID in ID set diffs. Use stable test management IDs or mapping aliases to separate renames from scope changes.

### 20.3. Quarantined Tests

Quarantined tests may sit outside the required expected set, yet must appear in a dedicated quarantine inventory: ID, reason, owner, start date, and expiry/review date. Never erase them from reports entirely.

### 20.4. Rerunning Failed Tests Only

A rerun executes only failed tests from a prior run. The rerun's expected set is a distinct subset, linked to the parent run while preserving the original run's final outcomes. Never add rerun counts into the full suite's expected count.

### 20.5. Partial Reruns or Shard Resumes

When resuming an interrupted shard, separate tests completed in prior attempts from re-executed tests. Use logical IDs and attempt metadata to prevent double counting.

### 20.6. Test Selection via Impact Analysis

If a pipeline runs only tests impacted by changed files, store the rules and dependency graph/version from impact analysis. Expected counts will fluctuate per commit; comparing them against full suite counts triggers false alarms.

### 20.7. Tests Spawning Child Processes or Nested Suites

A test may launch child tests or an isolated harness. Decide whether children count as independent logical tests or merely internal steps. Avoid summing both parents and children into the same denominator when the test inventory manages only parents.

## 21. Metrics for Tracking Execution Completeness

| Metric | Formula / Meaning | Usage |
|---|---|---|
| Discovery coverage | `D / E`, where `D` is discovered expected IDs | Detecting tests missed by framework discovery |
| Execution coverage | `Started unique / Expected unique` | Measuring scope that actually started |
| Terminal outcome coverage | `Logical tests with terminal result / Expected unique` | Detecting incomplete runs/reports |
| Pass rate | `Passed / (Passed + Failed)` | Evaluating pass/fail with an explicit denominator |
| Skip rate | `Skipped / Expected unique` | Tracking selected tests that did not run |
| Not-discovered rate | `Not discovered / Expected unique` | Spotting discovery/filter issues |
| Incomplete rate | `Incomplete / Expected unique` | Detecting runner/report loss |
| Retry rate | `Unique tests with retry / Started unique` | Tracking flaky/transient failures |
| Attempt amplification | `Total attempts / Started unique` | Measuring retry overhead |
| Unexpected discovery rate | `Unexpected discovered / D_all` | Detecting selection drift |
| Unexpected execution rate | `Unexpected started / All started unique` | Detecting tests running outside selection |
| Unclassified-before-start rate | `U / E` | Spotting tests without explainable statuses |
| Duplicate execution count | Logical IDs executed multiple times outside policy | Detecting shard overlap |
| Shard completion rate | `Shards with valid reports / Expected shards` | Monitoring CI completeness |
| Report availability | `Valid reports / Expected reports` | Detecting artifact upload failures |

All metrics must share one identity policy and identical status definitions. Never compare dashboards across periods when denominators changed without annotation.

## 22. Checklist for Reconciling Expected and Actual Test Counts

### Expected Scope

- [ ] Expected set is generated before execution.
- [ ] Expected derives from the exact commit, suite, and filters.
- [ ] Parameterized invocations and matrices expand per policy.
- [ ] Excluded/disabled tests carry reasons.
- [ ] Expected IDs are stable and omit arbitrary attempt/shard fields.

### Discovery and Execution

- [ ] Discovered counts are captured separately from started counts.
- [ ] Every test carries a logical ID.
- [ ] Retries count as separate attempts.
- [ ] Skipped, aborted, canceled, incomplete, and unclassified-before-start are distinguished.
- [ ] Started tests lacking terminal results are marked incomplete.
- [ ] Undiscovered tests have an explicit ID list.

### Shards and Reports

- [ ] Expected assignments per shard are stored.
- [ ] Shard overlap and missing shards are checked.
- [ ] Matrix dimensions are included in IDs when required.
- [ ] Raw reports are not double-counted.
- [ ] Reporter/parser versions are recorded.
- [ ] Missing or empty reports are never treated as zero failures.

### Gates and Traceability

- [ ] Count reconciliation and quality gates are reported separately.
- [ ] ID sets are compared, not merely total counts.
- [ ] Mismatches carry reasons and evidence links.
- [ ] Run ID, commit, attempt, and environment are saved.
- [ ] CI gates fail when expected tests are missing outside policy.
- [ ] Summaries preserve results even when reconciliation fails.

## 23. Operational Principles to Remember

- Derive expected counts from the run's actual selection, not total inventory.
- Separate test definitions, invocations, logical tests, and attempts.
- Discovery, started, completed, and reported are distinct stages.
- Retries increase attempt counts, not unique logical test counts.
- Use stable test IDs to detect missing, unexpected, and duplicate tests.
- Expand parameterized/matrix dimensions to match testing objectives.
- Separate skipped, aborted, canceled, not discovered, and incomplete.
- Aggregate shards by logical ID set rather than summing testcase records.
- Inspect framework/reporter semantics before normalizing counters.
- Retain raw reports and manifests to audit aggregated results.
- Enforce reconciliation gates in CI separately from test quality gates.
- Never declare a suite passing when expected scope went unexecuted or reports are incomplete.

Reconciling expected against actual counts reveals accurately which parts of a suite were verified and which remain missing. When expected manifests are built before the run, test IDs are normalized, and retries and shards are cleanly separated, test reporting becomes reliable and traceable across every execution.
