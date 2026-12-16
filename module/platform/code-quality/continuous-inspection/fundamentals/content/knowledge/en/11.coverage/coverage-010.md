# Distinguishing Unexecuted Tests, Unimported Reports, and Low Coverage

When a dashboard displays 0% coverage, no coverage data, or a Quality Gate reports missing coverage, the team must identify the cause before modifying code. Three very different situations are frequently confused: tests did not run, tests ran yet the report was not created or imported, and a valid report reveals genuinely low coverage.

Without distinguishing them, a team might ask developers to write more tests while CI is not running tests, adjust gate thresholds while the scanner reads the wrong path, or conclude code has no tests merely because the report was not passed across jobs. Accurate diagnosis relies on step-by-step evidence: test status, report generation logs, artifacts, report import logs, measured file scope, and the metric's denominator.

## Three states that must not be conflated

| Situation | What actually happened | Evidence to check | Initial conclusion |
|---|---|---|---|
| **Tests not executed** | Test step was skipped, never scheduled, found no tests, or aborted before running. | CI job/step status, test runner logs, discovered and executed test counts. | No coverage evidence exists from this run. |
| **Report not created or not imported** | Tests may have run, yet the coverage report was not exported, not at the expected path, not transferred to the analysis job, or unreadable. | Artifact files, paths, format, export/import logs, and source file mapping. | Cannot conclude whether coverage is high or low. |
| **Low coverage** | Report is valid, matches commit and scope; executable code exists in denominator, yet executed percentage is lower than expected. | Imported coverage report, numerator/denominator, unexecuted files and branches. | Testing gaps exist that require analysis and additions. |

The core rule is **no data does not equate to 0% coverage**. 0% coverage is meaningful only when the tool identified a measurable set of code and a valid report shows zero lines or branches in that set ran. If a report does not exist, cannot be parsed, or cannot map to source code, the metric has missing data.

## How coverage data is produced

Coverage is typically produced across a chain of steps. The test runner executes tests; the coverage tool is loaded or configured to record executed lines and branches; then the tool exports a report in a format supported by the analysis system. The report is passed to the scanner job, which imports data and links it to source files of the exact commit.

```text
Checkout exact commit
        |
        v
Build and prepare test environment
        |
        v
Run tests with coverage tool
        |
        v
Generate coverage report
        |
        v
Save / transfer artifact to analysis job
        |
        v
Scanner locates and imports report
        |
        v
Map data to source files
        |
        v
Evaluate metrics and Quality Gate
```

Each step can fail independently. The test runner may finish while the coverage tool was never activated. The report may be created while the scanner job never downloads the artifact. The scanner may locate the report yet fail to parse its format or match file paths. Only when the entire chain works can the metric be interpreted.

Besides coverage reports, some systems import **test execution reports** to know which tests ran, passed, or failed. These two reports serve different purposes:

- A test execution report shows test run outcomes and pass/fail/skip statuses.
- A coverage report shows which parts of code ran during testing.

Having a test execution report does not prove the coverage report was imported. Conversely, a coverage report does not necessarily supply pass/fail status for each individual test. If the workflow requires both, verify each independently.

## Case 1: tests did not actually run

Do not rely on a single summary line like "CI failed" to assume tests ran. Open the exact testing job and step, then inspect logs and execution status.

### Common signs

- Test step skipped due to workflow conditions, branch filters, or change type.
- Build failed before reaching the test step.
- Test command was never invoked or the script exited early.
- Test runner reported no tests found, no suites discovered, or zero tests selected.
- Job was cancelled, timed out, or runner disconnected before tests completed.
- Only one test subset ran instead of expected groups, e.g., running unit tests without integration tests.
- Pipeline reported success yet the test step was absent from that run's execution path.

### Evidence to inspect

1. Step status: success, failure, skipped, cancelled, or not scheduled.
2. Actual test command and working directory at execution time.
3. Counts of discovered, started, completed, failed, and skipped tests in runner logs.
4. Whether workflow conditions exclude the current PR, branch, or file types.
5. Whether the build succeeded and created all binaries/artifacts needed for tests.
6. Whether the runner timed out, ran out of resources, or lost connectivity.

If tests did not run, coverage from that analysis cannot be used to evaluate coverage. Restore the test flow or explicitly identify which tests are exempted by policy. Do not fabricate empty reports to silence scanner warnings; an empty report may be misinterpreted as measured with zero lines run.

### Example: test step skipped

A workflow runs tests only when the `RUN_TESTS` variable is enabled. In the current PR, that variable is not passed, so the test step gets `skipped` status. The scanner job still runs and the dashboard has no coverage. The fix is checking workflow conditions and ensuring PRs requiring tests set the variable properly. Once the pipeline re-runs, verify logs show executed test counts and a fresh coverage report.

If tests are intentionally skipped for a certain change type, teams must define corresponding gate behavior. Non-applicability must be explicitly represented as `not applicable` or an equivalent status with justification and scope; never disguise it as passing coverage.

## Case 2: tests ran yet no report was generated

Tests can pass without producing a coverage report because the measurement tool was not activated or export configuration is wrong.

Common causes:

- Tests ran without loading the coverage tool's agent, plugin, or instrumentation.
- Build and tests used different configurations; tested code was not instrumented.
- Script exported only a test execution report, not a coverage report.
- Report was written to a directory other than the configured path.
- File write permissions or disk space caused export failure.
- Job ended early or was cancelled before the report export/finalize step.
- Tests ran in child processes or separate containers whose measurement data was not collected/merged properly.

Check directly inside the test job's workspace whether the report file exists after tests finish. Inspect coverage tool logs to confirm instrumentation activated, data was recorded, and export finished. If a report exists yet has zero bytes or no source files, investigate how the tool collects data.

### Example: test report exists without coverage report

A job runs 420 unit tests and outputs `test-results.xml`. The scanner imports the test execution report, so the dashboard shows test counts and pass results. However, the pipeline has not configured exporting `coverage.xml`; coverage has no data.

In this case, tests ran yet no coverage measurement evidence exists. The team needs to configure the coverage tool, export reports in the right format, and confirm file creation. One cannot infer 0% coverage from the scanner not receiving `coverage.xml`.

## Case 3: report exists yet the scanner cannot import it

This is common in multi-job pipelines. The test job generates a report, yet the analysis job runs in a separate workspace or fails to download the right artifact.

### Checking paths and artifacts

- Compare the actual file path against the path the scanner searches.
- Verify working directories in both the report-generating job and scanner job. Relative paths resolve from the current working directory, not necessarily repository root.
- Across multiple jobs/containers, verify artifact upload and download steps.
- Check artifact name, build version, creation time, and associated commit.
- Verify the artifact was not deleted, expired, or overwritten by another run.
- Check file read permissions for the user running the scanner.

For example, the test job writes the report to `artifacts/coverage/coverage.xml`, whereas the analysis job searches only `reports/coverage/coverage.xml`. The paths do not match, so the scanner skips importing the file even though tests ran and the report existed in the prior job.

### Checking format and version

The scanner must receive a supported format. A file ending in `.xml` is not guaranteed to be the coverage XML format the scanner expects. It could be a test execution report or another tool's report. Check:

- Whether the report's format and schema are supported by the scanner.
- Whether the coverage tool version is compatible with the parser or analyzer plugin.
- Whether the file is valid, complete, and closed/finalized before the scanner reads it.
- Whether scanner logs report parse errors, missing fields, empty files, or skipped reports.
- Whether the report was produced by the right job and same commit under analysis.

Do not rename files to force scanner recognition when content does not match the format. Use an appropriate exporter or converter, then check import logs.

### Checking source path mapping

Reports may contain absolute paths from a build container or agent while the scanner runs in a different workspace. In that case, the scanner locates the report yet cannot match coverage data to source files.

For example, the report records `/build/agent/work/project/src/OrderService.java`, while the scanner runs at `D:/agent/work/project/src/OrderService.java`. Without appropriate path mapping configuration, files in the report may not match files analyzed by the scanner.

Check logs for counts of mapped and skipped files. Confirm source roots, base directory, relative paths, and handling of symbolic links or generated directories. A report imported successfully at the file level does not mean every source file matched properly.

## Case 4: valid data yet genuinely low coverage

Conclude coverage is low only after confirming:

1. Tests ran on the exact commit and required test suites.
2. Coverage tool was activated and generated a valid report.
3. Scanner imported the report, mapped source files, and reported no unresolved import errors.
4. Measured file scope matches expectations, without missing critical directories or languages.
5. Denominator is greater than zero with measurable lines/branches.
6. Numerator and denominator reflect the same snapshot and metric definition.

Line coverage is typically calculated as:

\[
Coverage_{line}=\frac{CoveredLines}{ExecutableLines}\times100\%
\]

Branch coverage divides executed branches by total measurable branches. These two metrics cannot replace each other. A function may reach high line coverage while an error branch or access-denial branch remains untested.

When a valid report shows a low rate, inspect details by file, function, and branch to find meaningful gaps. Prioritize critical business flows, boundary data, errors, and security conditions. Do not add tests merely to inflate percentages; tests must verify expected outcomes with clear assertions.

## Distinguishing special values

Several results are easily misread:

| Display | Possible interpretation | Action needed |
|---|---|---|
| `No data`, `N/A`, blank | Missing report, unmapped data, or metric not applicable. | Check import logs and scope; do not automatically interpret as 0%. |
| `0%` | Valid denominator exists yet zero lines/branches recorded as executed; or tool normalized another state specifically. | Check numerator, denominator, and tool rules. |
| `100%` | All measured units in scope ran. | Check scope and assertion quality; do not infer tests cover all requirements. |
| Denominator is 0 | No executable lines/branches measured in scope. | Treat as not applicable or undefined per tool, not as 0% coverage. |
| Report present yet 0 mapped files | Report was found, yet paths or source mapping mismatched, or files are outside scanner scope. | Check source roots, base directory, and file list. |
| Tests pass yet coverage blank | Test execution report exists, coverage report is missing or failed to import. | Check coverage instrumentation, export, and import separately. |

Exact label meanings depend on the tool. Use numerators, denominators, logs, and scanner documentation to verify rather than relying solely on dashboard colors or labels.

## Step-by-step diagnostic workflow

When coverage is missing or abnormally low, proceed in sequence:

1. **Confirm commit and job:** note source SHA, PR, branch, and CI run ID. Ensure you are viewing the latest result.
2. **Check test step:** did the step run, how many tests did the runner discover, and how many finished, failed, or skipped?
3. **Check instrumentation:** was the coverage tool loaded into the right process and configured properly for the test type?
4. **Check report at source:** was the file created, where is it, what size, what format, and does it have file/line data?
5. **Check artifact transfer:** if jobs are separate, was the report uploaded and downloaded for the exact same run?
6. **Check scanner import:** do logs confirm finding and reading the report? Are there parse errors or skipped-report warnings?
7. **Check source mapping:** how many files mapped, which files were skipped, and do report paths match workspace?
8. **Check scope and denominator:** are source/test files, languages, executable lines, and metric type as expected?
9. **Only then evaluate percentages:** if data is valid, review unexecuted files and branches and add tests with proper assertions.
10. **Re-run and confirm:** generate a fresh report on the same commit or new fix commit, verifying test logs, report, and imported metrics.

Do not alter multiple configurations simultaneously. Find the first broken link in the data chain, fix the root cause, and re-run. This avoids wrongly adjusting Quality Gate thresholds or adding tests when the real error is an artifact path.

## Example diagnosis in a multi-job CI pipeline

A pipeline has three jobs: `build`, `test`, and `analyze`. The `test` job passes 300 tests and generates a report at `artifacts/coverage/report.xml`. The `analyze` job reports no coverage and the gate fails.

The team checks logs and sees `analyze` runs in another container, downloading only the `test-results` artifact without downloading the `coverage` artifact. The scanner cannot find the report. This is an artifact transfer error, not low coverage.

After adding the coverage artifact upload/download step, the pipeline re-runs. Scanner logs confirm the report was read, yet only 42 of 50 source files mapped. The team finds the report holds paths from the test container's workspace while the scanner uses a different source root. After fixing path mapping, all in-scope files match properly.

The final result shows 58% coverage. Only now can data be concluded valid and the rate genuinely low. Inspecting details reveals untested branches handling rejected order states and empty data cases. The author adds tests with assertions checking response and storage state, after which CI generates a new report and confirms coverage changed.

This example shows a single PR can pass through multiple states: tests running, missing report in the analysis job, imported report with incomplete mapping, and finally confirmed low coverage. The final number becomes valid only once all data issues are resolved.

## Making pipelines easy to diagnose

Teams can add small verification checks to fail at the exact point of breakage:

```yaml
# Illustrative pseudocode; replace with actual runner and tool commands.
steps:
  - run: build
  - run: run-tests-with-coverage
  - run: verify-test-count-is-expected
  - run: verify-coverage-report-exists-and-is-nonempty
  - run: upload-coverage-artifact
  - run: download-coverage-artifact-in-analysis-job
  - run: verify-report-path-and-format
  - run: run-code-quality-scanner
  - run: verify-report-import-and-source-mapping
  - run: evaluate-quality-gate
```

The `verify-*` steps are conceptual checks, not directly executable CI syntax. Depending on the project, expected test counts can vary by module or PR type. Avoid rigid rules requiring every PR to have an identical test count; verify tests fit the change and reports exist whenever metrics are required.

Pipeline messages should distinguish error classes:

- `TESTS_NOT_EXECUTED`: test step skipped, not invoked, or zero tests ran per policy.
- `COVERAGE_REPORT_NOT_CREATED`: tests may have run yet report was not exported.
- `COVERAGE_REPORT_NOT_FOUND`: scanner could not locate file at configured path.
- `COVERAGE_REPORT_IMPORT_FAILED`: report exists yet is unreadable or incompatible.
- `COVERAGE_SOURCE_MAPPING_INCOMPLETE`: report imported yet failed to map all source files.
- `COVERAGE_BELOW_THRESHOLD`: data is valid and metric falls below threshold.

These are illustrative status names for team message alignment, not standard error codes of a specific tool. Separating failures by root cause tells authors whether to contact test owners, CI owners, or fix code and add tests.

## Impact on Quality Gates

A Quality Gate should not treat every missing-data state as passing. If coverage is a mandatory condition, teams must explicitly define how to handle unexecuted tests or invalid reports. Policy may block merging, keep a pending status, or apply an approved exception workflow. What matters is that reporting displays **insufficient data**, rather than turning it into 0% or 100% coverage.

When data is valid and coverage is below threshold, the gate can fail with a concrete reason, such as new-code coverage at 58% against an 80% requirement. When data is missing, messaging should clarify which test/report/import/mapping step failed. The two situations need different remedies.

Do not lower thresholds merely to work around report errors. Nor should missing reports be marked as false positives before identifying the cause. Exceptions must state which metric lacks data, the reason, approver, and how evidence will be supplied.

## Checklist before concluding coverage is low

- [ ] Correct repository, PR, branch, and source commit.
- [ ] Test step actually ran and logs show discovered/executed test counts.
- [ ] Test runner finished or failure statuses are clearly categorized.
- [ ] Coverage tool was activated in the right process.
- [ ] Coverage report was created, is non-empty, and uses the right format.
- [ ] Report was transferred to the analysis job of the same run.
- [ ] Scanner located and imported the report successfully.
- [ ] Source mapping matches analyzed source files.
- [ ] Include/exclude scope and languages match expectations.
- [ ] Numerator, denominator, and coverage type are confirmed.
- [ ] Missing data, not applicable, and 0% coverage are distinguished.
- [ ] Unexecuted files/branches were inspected before adding tests.

Distinguishing unexecuted tests, unimported reports, and low coverage helps teams address the true root cause. Confirm tests executed, reports were generated and transferred properly, and the scanner imported and mapped files accurately before judging percentages. When valid data reveals low coverage, add tests with assertions for critical branches and behaviors. When data is missing, fix the pipeline or report configuration first. A Quality Gate yields trustworthy decisions only when data status is represented honestly and every conclusion rests on evidence from the exact commit.
