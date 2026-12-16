# Test Reports and Failed Test Case Details

Continuous Inspection needs evidence to evaluate whether a change meets quality standards. Test reports show which cases ran and which passed, failed, or were skipped. When a case fails, detailed information helps developers identify the failing condition, reproduce the issue, and verify the fix.

A single message like “tests failed” only indicates that the pipeline has a problem. To take action, the team needs to trace results back to the exact commit and run, know which test case failed, understand expected versus actual results, and have sufficient logs or traces to investigate.

## 1. What Evidence Does a Test Report Provide?

A test report is a structured record of a test suite execution. Reports typically contain information at two levels:

- **Run summary:** total number of tests, count of passed, failed, skipped, or errored cases; total duration; overall status.
- **Per-case details:** test name, suite or class containing the test, duration, status, error message, and supporting failure data.

A useful report must answer:

1. Which test suite ran and on which code version did it run?
2. How many cases were executed, passed, failed, or skipped?
3. Which specific case failed and at which step did it fail?
4. How did the actual result differ from expectations?
5. Which logs, stack traces, or artifacts can be viewed to reproduce and investigate?
6. Which environment and configuration do the results belong to?

Reports should be generated automatically by the test runner or testing framework. Manual aggregation easily misses failing cases, distorts metrics, or loses the link to the tested commit.

## 2. Distinguishing Test Case Statuses

Tools may use slightly different status names, but common categories include:

| Status | Meaning | Next action |
|---|---|---|
| Passed | Test case completed and all verification conditions passed | Keep result as evidence for the run |
| Failed | Case ran, but result did not match expectations or assertion failed | Read error details, reproduce, and fix root cause |
| Error | Case did not complete properly due to an exception, setup/teardown error, or other execution error | Check stack trace and the phase where the error occurred |
| Skipped / Ignored | Case was not executed due to skip condition or configuration | Check reason and ensure critical tests are not accidentally skipped |
| Aborted / Canceled | Run was stopped before the case completed | Identify who or what stopped the job |
| Timed out | Case exceeded time limit | Check deadlocks, resource waits, dependent services, or timeout thresholds |

Some formats merge the Error status into Failed. Therefore, when integrating reports, understand how the test runner defines each status instead of relying solely on field names.

It is also necessary to distinguish **failing tests** from **jobs unable to execute tests**. For instance, a runner failing to download dependencies or losing connection to a test service is an infrastructure failure. That situation should not be interpreted as evidence that application functionality is broken.

## 3. Information to Store for a Failed Test Case

A failed case should have enough data so others can understand and reproduce it without asking the author for basic details.

| Information group | Data to record | Purpose |
|---|---|---|
| Identification | Test name, stable test ID, test suite, class/method, or source file | Identify the exact failing case |
| Source code link | Repository, branch, commit SHA, pull request, build/run ID | Know which code was tested |
| Result | Status, assertion message, expected, actual | Understand the unmet condition |
| Failure location | File, line, stack trace, exception name | Narrow down where the error originated |
| Timing | Execution timestamp, duration, wait time, or timeout | Analyze time-dependent errors and performance |
| Environment | OS, runtime, compiler version, dependencies, test configuration | Recreate execution conditions |
| Execution trace | Logs, stdout/stderr, sanitized request/response, correlation ID | Trace processing flow and correlate events |
| Supporting artifacts | Screenshots, video, traces, data files, or dumps when appropriate | Supplement evidence for UI, integration, or hard-to-reproduce bugs |

Not every case needs every type of data. Simple unit tests typically only need a test ID, assertion message, and stack trace. UI or end-to-end tests may need screenshots, browser traces, and dependent service logs.

### Expected and actual need to be specific enough

A message like “expected true but was false” is sometimes insufficient to understand a bug. Where possible, tests should express business values or context:

- Expected: an eligible order has the discount code applied.
- Actual: the system rejects the discount code.
- Context: the code is still valid, order value meets the minimum threshold, and the customer belongs to an eligible group.

Test data should be sanitized before entering reports. Do not put tokens, passwords, personal information, or real customer data into assertion messages and logs.

## 4. Example of a Structured Test Report

Many test runners support exporting results in a machine-readable format. JUnit XML is a common format; other ecosystems may use TRX or proprietary formats. CI can store raw reports or convert them into a format supported by the result management system.

Illustrative example of a simplified JUnit XML report:

```xml
<testsuite name="DiscountServiceTests"
           tests="3"
           failures="1"
           errors="0"
           skipped="1"
           time="0.842">
  <testcase classname="DiscountServiceTests"
            name="AppliesDiscountForEligibleOrder"
            time="0.120" />

  <testcase classname="DiscountServiceTests"
            name="RejectsExpiredCoupon"
            time="0.315">
    <failure type="AssertionError"
             message="Expected rejection for expired coupon">
      Expected: REJECTED
      Actual:   APPLIED
      at DiscountServiceTests.RejectsExpiredCoupon
    </failure>
  </testcase>

  <testcase classname="DiscountServiceTests"
            name="HandlesLegacyCoupon"
            time="0.000">
    <skipped message="Legacy scenario disabled" />
  </testcase>
</testsuite>
```

In this example:

- The suite has three test cases.
- One passed, one failed, and one was skipped.
- The failed case has a name, failure type, message, expected result, and actual result.
- The report can be read by the CI system to aggregate status and display links to details.

This is a simplified example to explain structure. Actual formats may add attributes, elements, stack traces, and metadata depending on the test runner.

## 5. Generating Reports in a CI Pipeline

Reports are only useful when generated from the exact code version and retained even when tests fail. A pipeline can be organized as follows:

1. Check out the commit to inspect and record its SHA.
2. Restore dependencies, prepare runtime and test configuration.
3. Run the test runner with structured report output enabled.
4. Collect summary and per-case detail reports.
5. Store logs, stack traces, and related artifacts.
6. Report test status back to the pull request or CI system.
7. Run required quality analysis steps and evaluate the Quality Gate.
8. Retain artifacts according to the project's retention policy.

Illustrative command example:

```bash
# Run tests and output JUnit XML report
./scripts/run-tests.sh --report junit --output reports/junit.xml

# Output additional detailed logs if supported by the project
./scripts/collect-test-logs.sh --output reports/test-logs/
```

The script names and parameters above are illustrative only. Replace them with actual framework and build tool commands. Check the test runner's exit code, verify the report exists, and ensure the publish step still runs when tests fail.

### Why store reports even when a job fails?

If the artifact upload step only runs when the entire job succeeds, the most important reports can vanish right when investigation is needed. The pipeline should have a result collection step configured to always execute or use the CI system's equivalent mechanism.

However, the report publish step must not mask the test outcome. If tests fail, the corresponding job or check status must still reflect failure per project policy. A successful artifact upload only confirms that evidence has been saved.

### Linking reports to commits and pull requests

Each report should be tied to at least:

- Repository and branch.
- Tested commit SHA.
- Associated pull request or merge request.
- Pipeline run ID and job ID.
- Execution timestamp and configuration version.

If a pull request has multiple commits or the pipeline re-runs, reviewers must be able to distinguish results of each run. Do not display an older report as the latest result if the commit has changed.

## 6. Reading and Investigating a Failed Case

When notified of a failed test, work from traceable information toward the specific cause:

### Step 1: Confirm the right run

Check repository, commit SHA, branch, pull request, pipeline run ID, and environment. This prevents mistakenly investigating results from an old commit.

### Step 2: Identify the case and failure type

Read the test name, suite, status, duration, and assertion message. Distinguish assertion failures from exceptions, timeouts, setup/teardown errors, or infrastructure errors.

### Step 3: Read expected, actual, and stack trace

Identify the test condition being verified, the actual outcome, and where the error occurred. A stack trace usually points to where the exception was thrown, though the root cause may lie in input data or a previously invoked component.

### Step 4: Cross-reference logs and artifacts

Find logs around the same timestamp, correlation ID, request ID, or related trace. For UI tests, inspect screenshots and browser traces. For integration tests, check dependent service state and test data.

### Step 5: Reproduce under equivalent conditions

Re-run the exact test on the same commit, runtime, dependencies, and configuration. If the test depends on ordering or random data, record the seed, input data, and execution order if supported by the tool.

### Step 6: Verify the fix

After fixing, re-run the failed case, related test group, and required test suite. Then re-run inspection on the new commit to ensure reports, coverage, and the Quality Gate reflect the same code version.

## 7. Distinguishing Product Bugs, Test Bugs, and Environment Errors

Not every failed test case proves there is a bug in the application. Classify the cause before assigning work or modifying the Quality Gate.

| Issue type | Common symptoms | Investigation direction |
|---|---|---|
| Product bug | Actual outcome violates requirements or functional contract | Reproduce, find cause in code, and add regression tests |
| Bug in test | Wrong assertion, improper fixture, wrong prepared data, or flawed test assumptions | Review test intent, setup, and data; fix the test when evidence shows the test is wrong |
| Flaky test | Same commit and similar conditions produce passing results sometimes and failing results other times | Check race conditions, time dependencies, execution order, shared resources, and external data |
| Environment/infra error | Cannot connect to service, runner out of resources, dependency download fails | Check runner, network, services, registry, and CI configuration |
| Timeout or performance | Case exceeds limit or execution time spikes abnormally | Inspect traces, wait times, locks, queries, and system load |

### Handling flaky tests

Flaky tests erode trust in the pipeline because the same change can yield different results. When encountering this phenomenon:

- Save both the initial run result and retry attempts.
- Record commit, environment, seed, timestamp, and execution order.
- Find causes such as time dependency, race conditions, shared state, or unstable external service calls.
- Create work to fix the test and assign an owner.
- If temporary quarantine is necessary, record the reason, scope, owner, and review deadline.

Retries can help detect instability, but should not erase traces of the first failure or treat a passing retry as proof that the issue is resolved. Merge policy should state clearly how flaky tests and quarantined cases are handled.

## 8. Relationship Among Test Reports, Coverage Reports, and Code Analysis Reports

These reports provide different types of evidence:

| Evidence source | Question answered | Cannot prove on its own |
|---|---|---|
| Test report | Which cases ran and what were their outcomes? | That all business requirements have been tested |
| Failure details and logs | Which case failed, where did it fail, and what traces exist? | That the root cause always lies at the line named in the stack trace |
| Coverage report | Which parts of the code were executed by tests? | That assertions are correct or all critical cases were verified |
| Static analysis report | Are there code patterns or issues violating rules? | That functionality works properly in every scenario |
| Quality Gate | Do configured quality conditions pass? | That the software has zero defects or zero operational risk |

In Continuous Inspection, these sources complement one another. Test reports demonstrate correctness for executed scenarios; coverage indicates unexecuted code; static analysis detects risky code patterns; the Quality Gate aggregates specific conditions into an acceptance decision.

A pull request can have passing coverage yet failing tests. It can also have all tests passing yet fail the Quality Gate due to code smells or duplication. The team needs to review all relevant results before deciding to merge.

## 9. Storing and Sharing Evidence Safely

Test reports may contain internal paths, input data, payloads, application logs, or user-identifying information. Define who may view them, how long artifacts are kept, and how expired data is deleted.

Principles to apply:

- Store reports by repository, commit SHA, and pipeline run ID.
- Keep machine-readable reports alongside summary views for reviewers.
- Set retention periods aligned with investigation lifecycles and organizational policy.
- Restrict access to logs, screenshots, traces, and dumps that may hold sensitive data.
- Mask or strip tokens, passwords, cookies, personal information, and customer data.
- Do not store full environment variables or request payloads unnecessarily.
- Check artifact sizes; avoid attaching huge dump files that have no diagnostic value.
- Keep links from pull requests to raw reports so reviewers can retrieve evidence.

If test data capable of identifying real individuals must be stored, use synthetic or anonymized data per policy. Attaching screenshots or logs must follow the same data protection requirements as project source code and artifacts.

## 10. Monitoring Test Suite Quality

Beyond pass/fail counts, teams can track several metrics to improve reliability:

| Metric | Meaning | How to use |
|---|---|---|
| Failure rate | Percentage of failed cases across runs | Identify error trends, while separating product bugs from infra failures |
| Flaky rate | Percentage of cases yielding inconsistent outcomes across equivalent runs | Identify test suites needing investigation and stabilization |
| Test duration | Execution time per case or suite | Find slow tests, timeouts, and bottlenecks |
| Time to diagnose | Time from failure occurrence to root cause identification | Evaluate quality of logs, reports, and traceability |
| Retry rate | Frequency of needing to re-run tests | Identify instability; do not use retries to hide failures |
| Skipped test count | Number of skipped cases | Check functional areas lacking verification |

Do not rely on a single pass rate to conclude a test suite is good. The rate can be high because critical tests are skipped or the suite fails to cover risky scenarios. Review trends alongside test scope, stability, execution time, and assertion quality.

## 11. Checklist for Actionable Test Reports

- [ ] Reports are generated automatically by the test runner.
- [ ] Results include summary status and per-case details.
- [ ] Failed cases include test ID, message, expected/actual, and appropriate stack trace.
- [ ] Reports are linked to repository, commit SHA, pull request, and run ID.
- [ ] Environment, tool versions, and required configurations are traceable.
- [ ] Logs and artifacts are collected even when tests fail.
- [ ] Test failures are distinguished from runner, dependency, or environment errors.
- [ ] Retries and flaky tests retain initial run history.
- [ ] Reports and logs are scrubbed of sensitive data, with proper access control and retention periods.
- [ ] After fixing, tests are re-run and results are confirmed on the new commit.

## Conclusion

Test reports are evidence of what was executed and the outcome of each case. When a case fails, the test ID, expected/actual, stack trace, logs, environment, and commit link help the team reproduce and pinpoint the cause. CI must retain reports even when jobs fail, attach results to the exact code version, and protect data in artifacts.

Combining test reports with coverage, static analysis, and the Quality Gate enables Continuous Inspection to make evidence-backed assessments. Teams can identify product bugs, fix inaccurate tests, stabilize flaky cases, and improve code quality based on traceable evidence.
