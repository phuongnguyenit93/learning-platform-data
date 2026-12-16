# Execution Data and Coverage Reports

Continuous code quality assessment requires evidence showing how software has been tested. Two key sources of evidence are **execution data** collected while running the program and **coverage reports** generated from that data. They help the team know which parts of the code were executed during testing, which control branches have not been traversed, and whether new changes are sufficiently tested.

In the **Continuous Inspection Fundamentals** module, coverage is one of the metrics tracked alongside duplication, complexity, and rule issues. Coverage reports are typically generated in the build/CI environment and then imported by the scanner into the corresponding analysis run. For metrics to be meaningful, the team must ensure tests actually run, the tool collects the right code, the report is produced in the proper format, and the scanner reads the report from the same revision being analyzed.

## 1. What Is Execution Data?

Execution data records which parts of a program were executed during a run or a set of runs. This data is usually collected by instrumenting the code, using supporting agents/runtimes, or running tests with a coverage tool. Depending on the language and tool, data can be written as binary files, intermediate files, or in-memory counters flushed to disk.

For example, when running tests for an order classification function, the tool may record:

- Whether the `calculateDiscount` function was called.
- Which lines of statements inside the function were executed.
- Whether the `if` branch for eligible customers was traversed.
- Whether the `else` branch for ineligible customers was traversed.
- Which sub-conditions in a logical expression evaluated to true or false, if the tool supports measuring at this level.

Execution data is evidence of **the paths the program actually executed**. It does not by itself prove calculation results are correct, business requirements are satisfied, or all risky scenarios are tested. To evaluate behavior, tests need clear assertions and expectations.

## 2. Coverage and Coverage Types

Coverage is a measurement of how much code was executed across a set of runs. Tools typically express the number of executed elements over total elements within the measured scope. The denominator and counting rules depend on coverage type, language, and tool.

### 2.1. Line coverage

Line coverage measures how many executable lines of code were run at least once. If a report states 80 out of 100 lines were executed, line coverage is 80%.

Line coverage is easy to understand and useful for finding code regions that have not been run. However, a single line may contain multiple expressions or conditions. A line being executed does not mean every logical branch on that line has been checked.

### 2.2. Statement coverage

Statement coverage measures how many executable statements were run. One line may contain multiple statements, and one statement may span multiple lines. Therefore, statement coverage can differ from line coverage.

Exact naming and calculation vary by language and tool. When comparing projects or reports, check which coverage type the system displays instead of assuming every percentage represents the same measurement.

### 2.3. Branch coverage

Branch coverage measures possible outgoing branches from branching points, such as the two directions of an `if` statement, `switch` cases, or outcomes of conditional expressions as defined by the tool.

Example:

```javascript
function canReceiveDiscount(customer) {
  if (customer.isActive && customer.totalSpent >= 1000) {
    return true;
  }
  return false;
}
```

If tests only create an active customer with sufficiently high total spending, the branch returning `true` is executed. The branch returning `false` may not have been tested yet. To traverse the remaining branch, tests can be added for an inactive customer or one whose total spending is below the threshold.

Branch coverage generally provides deeper insight than line coverage for branching logic, yet still does not prove every input combination or every business condition has been tested.

### 2.4. Function/method coverage

Function coverage measures how many functions or methods were called in the test suite. This metric helps locate unexecuted components, though a function can contain many internal branches. Calling a function once does not mean all of its behaviors have been checked.

### 2.5. Condition coverage and advanced levels

Condition coverage examines each sub-condition within a logical expression, such as `customer.isActive` and `customer.totalSpent >= 1000`. Some tools or testing standards also support criteria like Modified Condition/Decision Coverage (MC/DC), requiring proof that each sub-condition can independently affect the decision outcome.

These levels are useful in safety-critical or high-risk systems, though test design and maintenance costs are typically higher. Teams should select criteria based on system requirements, applicable regulations, and tool support.

### 2.6. Do not compare percentages across different measurement types

85% line coverage and 85% branch coverage do not mean the same thing. Likewise, two tools may use different exclusions, generated code handling, or definitions of executable elements. Before comparing, verify:

- The type of coverage being measured.
- Source scope and excluded files.
- Tool version and instrumentation method.
- The test suite executed and the revision measured.
- How data from multiple jobs or runs is merged.

## 3. What Does a Coverage Report Contain?

A coverage report is a presentation or exchange artifact generated from execution data. Reports can provide aggregated figures by project, package, directory, file, class, function, or code line. Detailed reports typically indicate which elements were executed and which were not.

Common fields include:

| Field | Meaning |
|---|---|
| Covered elements | Number of lines, statements, branches, or elements executed |
| Total elements | Total measurable elements in scope |
| Coverage percentage | Ratio of executed elements to total elements |
| Uncovered lines/branches | Locations not yet executed |
| File/package/class | Code unit for metric aggregation |
| Source path | Path used to map results back to source code |
| Session/build metadata | Run information or environment generating the report, if supported by the format |

Example of an illustrative result table:

| Component | Line coverage | Branch coverage |
|---|---:|---:|
| `DiscountService` | 92% | 75% |
| `OrderValidator` | 80% | 60% |
| `PaymentPolicy` | 100% | 100% |
| Overall scope | 88% | 70% |

The numbers only illustrate how to read a report. Aggregated numbers are not necessarily the simple average of per-file percentages; many tools compute from total covered elements divided by total coverable elements.

### 3.1. Summary reports and detailed reports

Summary reports help track trends and compare runs. Detailed reports help developers find untested locations and identify tests to add. When a quality gate fails due to low coverage on new code, developers need to inspect down to the file or line level to understand areas lacking evidence.

### 3.2. Coverage reports differ from test result reports

Test reports show which tests ran, which passed/failed, durations, and failure details. Coverage reports show which code was executed during that run. Both reports complement each other:

- Test reports answer: did test cases complete and meet expectations?
- Coverage reports answer: which parts of the code were traversed during execution?

A test suite can pass yet have low coverage because much of the code was never called. Coverage can be high yet tests still fail because assertions detected wrong results. Never substitute one report type for the other.

## 4. Sources Generating Execution Data and Coverage Reports

The data source is typically a test runner combined with a coverage tool or runtime agent. Suitable tools depend on language, framework, and build approach.

### 4.1. Instrumentation during test execution

Instrumentation is the technique of injecting or enabling a recording mechanism to track which code ran. Tools may modify bytecode, insert probes into compiled code, transform source code, or use runtime instrumentation features.

Common workflow:

1. Prepare source code and dependencies.
2. Compile or instrument code if required by the tool.
3. Run tests with the coverage agent or runtime enabled.
4. Collect execution data.
5. Export data into a coverage report.
6. Pass the report to the scanner or save it as an artifact.

Instrumentation can increase runtime or alter execution characteristics. If performance measurement is needed, do not assume results from an instrumented run represent production performance.

### 4.2. Tool examples by ecosystem

| Ecosystem | Common tool | Usable output |
|---|---|---|
| Java/JVM | JaCoCo | Execution data and XML/HTML reports |
| JavaScript/TypeScript | Istanbul/nyc, V8 coverage | LCOV, JSON, or HTML depending on configuration |
| Python | coverage.py | `.coverage`, XML, JSON, or HTML |
| .NET | Coverlet or equivalent tools | Cobertura, OpenCover, or other supported formats |
| C/C++ | gcov/lcov or equivalent tools | gcov data, LCOV, or tool-specific reports |

These are common examples, not an exhaustive list or a guarantee that every version is compatible with every analyzer. Verify the formats supported by the code quality tool in use.

### 4.3. Examples of generating coverage reports

Example with Python and `coverage.py`:

```bash
python -m pip install coverage
coverage run -m pytest
coverage report
coverage xml -o coverage.xml
```

The first command installs the tool, the next runs pytest under coverage collection, then displays the report and exports XML. In real projects, pin dependency versions and use a declared virtual environment or build environment.

Example with JavaScript, where a project can configure the test runner to generate LCOV:

```bash
npm ci
npm test -- --coverage
```

The output path might be `coverage/lcov.info`, but verify the actual test runner configuration. Directory or file names must not be assumed if the project customized the reporter.

## 5. Integrating Execution Data into CI

In CI, execution data is typically created during the test job. The scanner can run in the same job or in another job after receiving the coverage report as an artifact. What matters is that the report belongs to the exact source revision and is delivered to the right analysis step.

### 5.1. Single-job pipeline

A simple pipeline can run sequentially:

```yaml
steps:
  - checkout_source
  - setup_runtime
  - install_dependencies
  - build_project
  - run_tests_with_coverage
  - verify_coverage_report_exists
  - run_code_quality_scanner
  - publish_analysis_result
```

This is pseudocode describing the flow, not concrete configuration for GitHub Actions, GitLab CI, Jenkins, or another platform. When implementing, use the syntax and actions/plugins supported by the platform.

### 5.2. Multi-job or multi-shard pipelines

For large projects, tests may run in parallel across multiple jobs or shards. Each job creates partial execution data. To get overall coverage, the team needs to:

1. Attach metadata so it is clear each report belongs to the same commit and test configuration.
2. Save each data/report file as an artifact.
3. Collect artifacts into an aggregation step.
4. Merge execution data according to the coverage tool's documentation.
5. Produce a single aggregated report or configure the analyzer to accept multiple reports if supported.
6. Run the scanner after the aggregated report is ready.

Do not directly average percentages from individual shards. One shard might run fewer tests or cover fewer lines than another; total coverage must be computed from covered element data and total elements across the merged scope. Also avoid merging reports belonging to different commits.

### 5.3. Report paths and scanner configuration

Scanners typically provide a property to specify coverage report paths. Property names depend on the tool and language. Conceptual configuration:

```yaml
analysis:
  source_paths:
    - src/main
  test_paths:
    - src/test
  coverage_reports:
    - coverage/coverage.xml
```

This is only an illustrative structure, not specific scanner syntax. Use the exact property and format supported by the analyzer. Inspect logs to confirm the scanner found and imported the report; merely setting a path does not guarantee the report was read.

### 5.4. Maintaining revision consistency and source mapping

Coverage reports usually reference file names or source paths. If tests run in one directory, reports are generated in a different container, and the scanner runs from another workspace, paths may not match. This commonly happens when:

- The test job and scanner job use different workspaces or containers.
- Source is checked out into different subdirectories.
- The build generates or compiles code into a separate directory.
- Absolute paths inside the report do not exist on the scanner runner.
- The report was generated from a previous commit while the scanner analyzes a new commit.

Ensure source and reports are passed together for the same revision, use compatible paths, or configure source mapping per tool instructions. If passing artifacts across jobs, verify both the report and the source revision that the artifact represents.

## 6. Ensuring Quality of Coverage Evidence

A report can exist yet remain unreliable if tests are missing, scope is wrong, or it is tied to a different revision. Before using figures as a quality gate condition, the team needs to verify evidence quality.

### 6.1. Completeness

The test suite must cover modules within scope. If a test job is skipped or a shard fails to upload its artifact, the merged report will miss data. Check:

- All required test jobs completed.
- No critical test suites were unexpectedly skipped.
- All required artifacts were downloaded and merged.
- The report contains a reasonable count of source files and elements.
- There are no parser warnings or ignored report files.

### 6.2. Correctness and mappability

The report must correspond to the analyzed source. Check file names, paths, modules, code version, and format. If the scanner reports missing reports or unmappable files, resolve the cause before interpreting coverage percentages.

### 6.3. Freshness and traceability

Each report should be tied to a commit SHA, branch, build ID, or equivalent identifier. This helps confirm the data belongs to the current run. Do not use leftover reports from workspace/cache of previous builds.

In CI, a clean workspace or a step removing old outputs helps avoid reading stale files. If using caches, do not cache coverage files as input data for new commits unless the process has a clear reason and guarantees correspondence.

### 6.4. Stability and repeatability

Flaky tests or tests dependent on time, network, shared data, or execution order can produce different execution data across runs. Isolate data, control external dependencies, and prevent tests from being randomly skipped. When comparing coverage, use the same test configuration and sufficiently equivalent environments.

### 6.5. Handling generated code and test helpers

Generated code, test fixtures, mocks, or helpers can affect the denominator and coverage figures. The team must define which parts belong to production code, which belong to tests, and how the analyzer treats each type. If excluding items, document the rationale and apply rules consistently. Do not exclude code solely to inflate coverage percentages.

## 7. Interpreting Coverage Properly

Coverage is a signal of how broadly tests execute code. It does not directly measure assertion quality, design correctness, security level, or ability to handle every scenario.

### 7.1. High coverage does not equal good tests

A test can invoke a function and execute all lines without checking outcomes. For example:

```javascript
test("calculates discount", () => {
  calculateDiscount({ isActive: true, totalSpent: 1500 });
});
```

That test may raise coverage, yet it does not verify the return value is correct. A useful test needs assertions:

```javascript
test("applies discount to eligible customer", () => {
  const result = calculateDiscount({ isActive: true, totalSpent: 1500 });
  expect(result).toBe(true);
});
```

Even assertions must verify the right business conditions. A test checking only a predictable happy-path value may miss edge cases or logic flaws.

### 7.2. Low coverage is a signal to investigate

Low coverage can indicate missing tests, but it can also stem from misconfiguration, unimported reports, code outside the test suite, or inappropriate file types included in the denominator. Before requesting more tests, verify the report was generated properly and the measurement scope is accurate.

### 7.3. Focus on new code and risky areas

For older repositories, teams can set coverage targets on new code to prevent quality from degrading further while improving legacy code according to plan. Conditions on new code must use the right baseline and be calculated from the same revision as the PR.

Do not chase a single global percentage threshold. Consider module criticality, complexity, churn rate, failure risk, and edge cases. A function calculating payments or checking permissions may need deeper testing than a simple display formatter, even if overall coverage of both areas looks identical.

### 7.4. Combine with other evidence

Coverage should be read alongside:

- Test reports and assertions to see whether tests pass and check expectations.
- Code reviews to evaluate design, readability, and unmodeled scenarios.
- Static analysis issues to catch potential bugs or rule violations.
- Duplication and complexity to identify hard-to-maintain or hard-to-test areas.
- Integration/E2E testing to assess interactions across components.
- Production bug data or past incidents to pinpoint risky areas needing extra tests.

Supplementary evidence helps explain the meaning of coverage and decide where improvements are needed.

## 8. Using Coverage in Quality Gates

Quality gates may include conditions on overall coverage or coverage on new code. Configuration must align with the project's baseline, coverage type, and exclusion rules.

### 8.1. Overall coverage and new code coverage

Overall coverage reflects measured code across the entire project. New code coverage focuses on added or modified parts according to the tool's baseline definition. The two figures can differ significantly.

For example, a project might have 62% overall coverage while new code in a PR reaches 90%. This may indicate the team is steadily improving new code while test debt remains in older sections. Conversely, 95% overall coverage does not guarantee a new PR is well tested if the changed code remains untested.

### 8.2. Setting well-grounded thresholds

Coverage thresholds should be set based on baseline figures, risk levels, and practical improvement capacity. You can start by measuring the current state, setting targets for new code, monitoring critical modules, and gradually raising requirements as the test suite stabilizes.

An overly high threshold without assertion quality can encourage writing tests just to execute lines. An overly low threshold provides insufficient incentive to improve. Teams should look at coverage, branch coverage in critical areas, and test quality during reviews.

### 8.3. When reports are missing

A missing coverage report is an evidence or pipeline issue, different from low coverage. Depending on policy, teams can configure CI to fail when a required report is missing, or report an unknown status for owners to investigate. Do not automatically convert missing data into 0% coverage without clarifying the cause, nor silently ignore missing reports.

## 9. Common Errors and How to Fix Them

| Symptom | Possible cause | How to check |
|---|---|---|
| No coverage report | Tests did not run with instrumentation or reporter was disabled | Check test command, plugin configuration, and report generation logs |
| Report exists but scanner does not read it | Wrong property, relative path issue, or unsupported format | Check scanner logs and paths relative to project base directory |
| Coverage is 0 or drops unexpectedly | Wrong source mapping, empty report, or report from another revision | Compare source files, timestamps, commit SHA, and element counts in report |
| Coverage misses some modules | Job/shard did not run or artifacts were not merged | Check matrix jobs, artifact upload/download, and merge step |
| Total coverage does not equal module average | Tool computes by total covered elements / total elements | Check numerator and denominator instead of averaging percentages |
| Low branch coverage despite high line coverage | Conditional branches remain untested | Inspect branch details and add tests for each direction |
| Coverage fluctuates across runs | Flaky tests, changing test data, or differing configurations | Re-run under controlled conditions and compare tests/configuration |
| High coverage yet bugs still slip through | Tests lack assertions or edge cases | Review test expectations and add risk-based tests |
| Coverage spikes unexpectedly after config change | Denominator or exclusions changed | Compare source scope, exclusions, and tool versions |

When troubleshooting, inspect in sequence: did tests run, was execution data generated, is the report valid, can the scanner import it, does source mapping match, and did the server store the right revision? This sequence separates evidence collection bugs from real quality issues.

## 10. Practical Workflow for a PR

Suppose a PR changes discount eligibility conditions. The team can proceed as follows:

1. Identify source and tests corresponding to discount logic.
2. Write tests for eligible customers, ineligible customers, and threshold boundary values.
3. Run tests with the appropriate coverage tool.
4. Verify test report and coverage report are generated in the right format.
5. Inspect uncovered lines/branches and add tests if those are business branches needing verification.
6. In CI, attach the report to the exact commit and pass it to the scanner step.
7. Check logs confirming the scanner read the coverage report.
8. Read new code coverage and quality gate conditions on the PR.
9. If the gate fails, determine whether tests are missing, report config is wrong, or baseline is incorrect before fixing.
10. After a new commit is pushed, confirm CI re-runs and new results are attached to the latest revision.

## 11. Checklist for Controlling Execution Data and Coverage

- [ ] Selected coverage type matches testing goals.
- [ ] Coverage tool is compatible with language, runtime, and test runner.
- [ ] Instrumentation/reporter is enabled in CI commands.
- [ ] Required test suites ran and statuses are stored in the test report.
- [ ] Execution data and coverage report are freshly generated for the exact revision.
- [ ] Report format is supported by the scanner.
- [ ] Report paths and source mapping are accurate in the scanner environment.
- [ ] Reports from jobs/shards are merged via the tool, not by averaging percentages.
- [ ] Generated code, test helpers, and vendor code are classified consistently.
- [ ] Scanner logs confirm reports were found and imported.
- [ ] Overall coverage and new code coverage are clearly distinguished.
- [ ] Quality gate handles missing or invalid reports transparently.
- [ ] Tests have meaningful assertions and cover edge cases according to risk.
- [ ] Coverage is read alongside test reports, reviews, and other quality metrics.

## 12. Key Terms to Remember

| Term | Meaning |
|---|---|
| Execution data | Data recording which parts of a program were executed |
| Instrumentation | Technique of attaching a recording mechanism to code execution |
| Coverage | Degree to which measurable code or elements were executed |
| Line coverage | Percentage of executable lines that ran |
| Statement coverage | Percentage of statements that ran |
| Branch coverage | Percentage of control branches traversed |
| Function coverage | Percentage of functions/methods called |
| Condition coverage | Degree to which sub-conditions were evaluated per tool criteria |
| Coverage report | Report generated from execution data |
| Test report | Report of test case statuses and outcomes |
| Source mapping | How report data maps back to the right source files |
| New code coverage | Coverage calculated for new code based on configured baseline |

Execution data shows which paths the code took; coverage reports turn that data into inspectable numbers and locations. When tests have strong assertions, reports match the right revision, scanners ingest data properly, and the team understands limits of each coverage type, this metric becomes useful evidence for tracking new code quality and improving the test suite. Coverage must be used with other evidence so quality gates reflect actual risk rather than chasing a single percentage.
