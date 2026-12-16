# Coverage on New Code and on the Overall Project

Test coverage is a metric that shows which parts of the source code were executed during a test run. In continuous inspection, teams typically track both **new-code coverage** and **overall project coverage**. The two figures answer two different questions: how thoroughly the current change has been tested, and what level of coverage the codebase has overall.

Distinguishing these two scopes helps teams improve quality pull request (PR) by pull request without requiring every change to immediately resolve all historical testing gaps. However, coverage is only evidence that code ran under a specific measurement criterion. It does not prove assertions check the right outcomes, does not confirm business requirements are complete, and does not guarantee the program has no remaining bugs.

## 1. What does coverage measure?

**Test coverage** is the proportion of measurable code elements that were executed while running a test suite. Tools typically use instrumentation or execution data analysis to identify which lines, statements, branches, or functions ran.

Depending on the tool and language, reports may include:

- **Line coverage:** proportion of measurable lines of code executed at least once.
- **Statement coverage:** proportion of measurable statements executed.
- **Branch coverage:** proportion of measurable decision branches executed, such as both true and false branches of a condition.
- **Condition coverage:** proportion of sub-condition expressions that received the required values as defined by the tool.
- **Function/method coverage:** proportion of measurable functions or methods called.

Tools do not necessarily support all coverage types or define them identically. When reading a report, inspect the specific metric, language type, and instrumentation rules of the tool.

### Basic formula

For a specific coverage type, the ratio is typically calculated as:

\[
\text{Coverage} = \frac{\text{Number of executed elements}}{\text{Total number of measurable elements}} \times 100\%
\]

For example, if there are 80 measurable lines of code and 68 lines were executed, line coverage is:

\[
\frac{68}{80} \times 100\% = 85\%
\]

The denominator depends on the tool and exclusion settings. Comment lines, blank lines, auto-generated code, or certain special constructs may lie outside the measurement scope. Therefore, two reports can be compared directly only when scope and measurement method are equivalent.

## 2. Overall project coverage

**Overall/project coverage** reflects the coverage ratio of all code within the project's configured analysis scope at a specific revision or run.

This metric is useful for:

- Observing overall testing levels across the codebase.
- Identifying modules or areas with substantial unexecuted code.
- Tracking coverage trends across releases.
- Assessing the cumulative impact of adding and improving tests.
- Planning improvements for critical areas with low coverage.

Overall project coverage can be influenced by codebase history. A long-lived system may contain lightly tested legacy modules, external system integration code, or paths hard to reproduce. Thus, overall coverage usually changes slowly and does not necessarily reflect the specific quality of the latest PR.

### Example of overall project coverage

Suppose a service has 10,000 measurable lines of code, of which 7,200 lines were executed in the current test suite:

\[
\text{Overall line coverage} = \frac{7,200}{10,000} \times 100\% = 72\%
\]

A 72% result indicates a notable portion of code was not executed. To decide where to improve, the team needs to inspect coverage by package/module, business criticality, change frequency, and risky handling branches. A payment-processing module with low coverage may take priority over an infrequently changed adapter module.

## 3. New-code coverage

**New-code coverage** measures the extent to which lines, statements, or branches within the new-code scope were executed in the corresponding test suite. New-code scope may be determined by PR diff, merge base with the target branch, project baseline, or new-code rules supported by the quality platform.

This metric is useful because it focuses on the current change. Teams can require authors to add tests for new logic without forcing every PR to raise coverage of the entire legacy codebase.

For example, a PR adds 100 measurable lines of code, of which 92 lines are executed:

\[
\text{New-code line coverage} = \frac{92}{100} \times 100\% = 92\%
\]

A 92% result shows most new lines ran. The team still needs to inspect whether unexecuted lines belong to error cases, boundary branches, or unreachable code, while checking whether assertions verify expected behavior.

### New-code scope depends on the baseline

To compute new-code coverage, the platform must determine what counts as new code. Common approaches include:

- Comparing the source branch with the target branch merge base in a PR.
- Comparing against a chosen revision or tag.
- Using a timestamp marking the start of new-code tracking.
- Using a previous analysis or a managed baseline for the branch.

If the baseline or target branch is wrong, new lines in scope may be missed or overcounted. For instance, if CI analyzes a PR targeting `release/2.x` while the scanner compares against `main`, the lines treated as new may not match the actual PR diff.

When viewing new-code coverage, verify:

1. Correct source branch and target branch.
2. Exact commit SHA being built and analyzed.
3. Sufficient Git history to resolve merge base if the method requires it.
4. Consistent baseline configuration between scanner and platform.
5. Coverage report generated from the same revision as the code under analysis.

## 4. Comparing new-code coverage and overall project coverage

| Criterion | New-code coverage | Overall project coverage |
|---|---|---|
| Scope | Lines/statements/branches belonging to changes relative to baseline | All code within the configured project scope |
| Main question | How thoroughly has the current change been tested? | How thoroughly is the codebase tested overall? |
| Feedback cadence | Typically changes per PR or commit | Changes cumulatively over many development cycles |
| Value in CI | Helps prevent test quality regression on new code | Tracks overall testing health and testing debt |
| Watchouts | Depends on diff, merge base, and new-code definition | Can be skewed by large amounts of untested legacy code |
| How to improve | Add tests for new logic and boundary cases | Plan by module, risk, and change frequency |

The two metrics complement each other. Tracking only overall project coverage can let a new PR go unnoticed if the overall ratio barely moves. Tracking only new-code coverage can cause the team to overlook an important legacy module with very low coverage. A quality dashboard should display both scopes and explain their respective baselines.

### Example: new code is better than overall level

Suppose before merging a PR, the project has these metrics:

| Scope | Measurable lines | Executed lines | Coverage |
|---|---:|---:|---:|
| Overall project before PR | 10,000 | 7,200 | 72% |
| New code in PR | 100 | 92 | 92% |

The PR has 92% new-code coverage, whereas overall project coverage is 72%. This shows the author tested the changed part better than the current overall coverage level. However, you cannot infer that the whole project has achieved high test quality; legacy code still needs a separate improvement plan.

If 100 new lines are added and 92 lines execute, overall coverage after the PR depends on total measurable lines and executed legacy lines. The overall figure may rise slightly, stay flat, or even drop if the added code scope outweighs the current coverage ratio. Hence, do not evaluate a PR using overall coverage fluctuation alone.

## 5. Reading coverage types in reports

Line coverage is easy to understand, yet it does not tell whether all logical paths were checked. Example:

```javascript
function canWithdraw(balance, amount) {
  if (amount > 0 && amount <= balance) {
    return true;
  }
  return false;
}
```

A test calling only `canWithdraw(500, 100)` may execute lines in the function and produce high line coverage. Yet cases where `amount` is 0, negative, or exceeds balance may remain untested.

Branch coverage examines decision branch outcomes. For the example above, both true and false condition outcomes must be checked. Condition coverage may require separately testing sub-conditions `amount > 0` and `amount <= balance` per the tool's definition.

### Metric comparison table

| Metric | Measures | Strength | Limitation |
|---|---|---|---|
| Line coverage | Executed code lines | Easy to read and broadly supported | Does not prove all branches ran |
| Statement coverage | Executed statements | Reflects statement execution | A statement can run while conditional logic is not fully tested |
| Branch coverage | Executed decision branches | Useful for conditional logic | Does not necessarily check all condition combinations |
| Condition coverage | Values of each sub-condition | Useful for compound expressions | Can differ by tool and does not replace combinatorial testing |
| Function coverage | Called functions/methods | Shows behavioral units were reached | A called function does not mean outcomes were verified |

When a project uses coverage as a quality gate condition, agree on which metric is used. A line coverage threshold is not equivalent to the same numeric branch coverage threshold.

## 6. Coverage does not equate to test quality

Coverage answers "which code was executed?", not directly "did the test catch bugs?". A test can call a function and increase coverage without checking outcomes.

Example:

```javascript
test("can withdraw", () => {
  canWithdraw(500, 100);
});
```

The test above invokes the function without assertions. If the function always returns `false`, the test can still pass and coverage still goes up.

A test with clearer assertions:

```javascript
test("allows a valid withdrawal", () => {
  expect(canWithdraw(500, 100)).toBe(true);
});

test("rejects an amount greater than balance", () => {
  expect(canWithdraw(500, 700)).toBe(false);
});

test("rejects a non-positive amount", () => {
  expect(canWithdraw(500, 0)).toBe(false);
});
```

These tests check concrete outcomes and boundary cases. To assess test quality more deeply, teams can consider mutation testing, test data design, assertions, property-based testing, and integration testing.

### Limitations to keep in mind

- High coverage does not prove all business requirements were tested.
- High coverage does not ensure tests have sufficiently strong assertions.
- Low coverage does not automatically prove code has bugs; there may be special handling or hard-to-simulate paths.
- Coverage does not directly measure the defect-detection power of the test suite.
- Some branches may be difficult or impossible to reach in typical test environments; assess the reason and risk.
- Results depend on instrumentation, compiler, framework, exclusion rules, and tool version.

## 7. Generating and importing coverage reports in CI

Coverage is typically generated by a test tool or coverage tool, then imported into a quality platform by a scanner or report collector. An analyzer does not necessarily run tests or measure coverage itself.

A reference flow:

```mermaid
flowchart TD
    A[Checkout commit SHA] --> B[Build application]
    B --> C[Run unit/integration tests]
    C --> D[Coverage tool collects execution data]
    D --> E[Generate coverage report]
    E --> F[Scanner reads report and SCM metadata]
    F --> G[Platform links report to exact revision]
    G --> H[Compute overall and new-code coverage]
    H --> I[Evaluate quality gate]
    I --> J[Return status to CI/PR]
```

Steps need consistent configuration:

1. Check out the exact commit under inspection.
2. Build with configuration matching the source code.
3. Run test suites that produce coverage data.
4. Generate reports in a format supported by the platform.
5. Save reports as artifacts if tests and scanner run in separate jobs.
6. Configure the scanner or collector to read the right report path.
7. Confirm file paths in the report match the source root recognized by the analyzer.
8. Bind the coverage report to the same commit SHA, branch, and PR.
9. Check report import logs and metrics displayed on the platform.

### Conceptual pipeline example

```yaml
stages:
  - build
  - test
  - analyze

build:
  stage: build
  script:
    - ./build-command

test:
  stage: test
  script:
    - ./test-command-with-coverage
  artifacts:
    paths:
      - build/reports/coverage.xml

analyze:
  stage: analyze
  script:
    - ./quality-scanner
  needs:
    - test
```

This is an illustrative structure, not universal CI syntax. Replace test commands, report locations, and artifact passing with the project's actual tools. If tests and scanner run in the same job, a separate artifact-passing step may not be needed; if run in separate jobs, ensure the scanner receives the exact file generated from the same revision.

## 8. Common issues when collecting coverage

| Symptom | Possible cause | How to verify |
|---|---|---|
| Coverage is 0% | Report not generated, wrong path, or no execution data | Check test logs, report file, and scanner config |
| Coverage does not appear | Unsupported report format or import path not declared | Check schema, plugin version, and report import logs |
| Unusually low coverage | Missing test job, missing module, or mismatched source path | Check test scope, source root, and excluded files |
| New-code coverage is 0 while overall has numbers | Baseline/diff did not detect new code or report mismatched revision | Check target branch, merge base, commit SHA, and SCM metadata |
| Sudden spike in coverage | Change in scope, exclusions, tool, or baseline | Compare config and versions across runs |
| Some files have no coverage | Paths in report differ from analyzer paths or files not instrumented | Check path mapping, source root, and compiler config |
| Results differ between local machine and CI | Different runtime version, test command, or environment variables | Use identical lockfiles, test commands, and tool config |

A missing report must not be interpreted as 0% coverage or 100% coverage. Clearly distinguish: valid report with numbers; valid report with zero measured elements; report not generated; unreadable report; and report mismatched to revision.

## 9. Using coverage in a quality gate

A quality gate can place conditions on overall project coverage or new-code coverage. Many teams prioritize new-code coverage to keep changes from further increasing testing debt.

Illustrative threshold examples:

| Condition | Illustrative threshold | Meaning |
|---|---:|---|
| New-code line coverage | Minimum 80% | New code needs a baseline level of execution coverage |
| Overall line coverage | No decrease vs. baseline | Avoid degrading project-wide trend |
| New-code branch coverage | Minimum 70% | Encourage testing branch outcomes too |

These numbers are only examples, not universal standards. Thresholds should be based on current data, language, measurability, application type, and risk level. For legacy projects with low overall coverage, you can start by requiring no decline in overall coverage while setting a higher threshold for new code.

### Avoid optimizing coverage mechanically

If focusing solely on a percentage threshold, teams may add superficial tests that run through code without verifying behavior. For a meaningful gate, combine:

- New-code coverage.
- Assertions and test data quality.
- Testing conditional branches and boundary cases.
- Regression tests for critical behavior.
- Findings from static analysis and manual review.

The gate should reflect a meaningful minimum quality bar for the project. Do not lower thresholds just to let a PR pass; if a threshold is unsuitable, adjust it through an evidence-based governance process.

## 10. Handling legacy code with low coverage

Overall project coverage is often weighed down by legacy modules. Teams can improve incrementally:

1. Break down coverage by module/package to locate low areas.
2. Rank by business risk, data sensitivity, and change frequency.
3. When modifying a legacy module, add tests for the changed behavior and related critical paths.
4. Establish regression tests before refactoring complex parts.
5. Track coverage after each change and record baselines.
6. Prioritize tests for code with high complexity, heavy duplication, or frequent bugs.

It is not necessary to raise coverage of every module to the same level in a single pass. A rarely changed, low-risk module can have a different strategy than a module handling transactions or authorization. What matters is having clear prioritization rationale and not leaving critical code neglected.

## 11. Common mistakes when interpreting coverage

| Mistake | Why inaccurate | Appropriate understanding |
|---|---|---|
| 100% coverage means no bugs | Tests may run every line with wrong or missing assertions | Read alongside test results, assertions, and requirements |
| Overall project coverage suffices to evaluate a PR | Overall rate can mask untested new changes | Track new-code coverage separately |
| High new-code coverage means codebase is good | Legacy code may still contain many testing gaps | Inspect both scopes and trends |
| Line coverage replaces branch coverage | Lines can run while some branches remain untested | Choose metric suited to logic and risk |
| Missing report treated as 0% | May be due to pipeline or import error | Distinguish zero data from missing data |
| Comparing percentages across two tools is always valid | Scope and counting methods may differ | Compare using same tool, config, and revision |
| More tests always mean more meaningful coverage | Duplicate tests or assertionless tests do not raise quality proportionally | Assess test quality and the value of each case |

## 12. PR coverage review checklist

- [ ] Coverage report was generated from the exact commit SHA under analysis.
- [ ] CI ran all required test jobs and saved artifacts if needed.
- [ ] Scanner/collector reads the correct report format and path.
- [ ] Source root, test paths, and exclusion rules are configured consistently.
- [ ] New-code coverage uses the agreed target branch, merge base, or baseline.
- [ ] Report distinguishes line, statement, branch, or active metric.
- [ ] Unexecuted lines/branches were reviewed against logic and risk level.
- [ ] Tests have assertions verifying expected outcomes, not merely calling functions.
- [ ] Overall project coverage is tracked separately to manage legacy testing debt.
- [ ] Gate does not treat missing reports or import failures as passing.
- [ ] Quality gate thresholds are grounded in project data and managed deliberately.

## Conclusion

New-code coverage shows how far current changes are executed in tests; overall project coverage reflects codebase coverage within the analysis scope. The two metrics complement each other: one protects the quality of individual PRs, while the other supports managing testing debt and long-term trends. For reliable results, teams must understand the type of coverage being measured, keep baselines consistent, generate and import reports from the exact revision, and evaluate assertions and boundary cases. When combined with static analysis, reviews, and quality gates, coverage becomes useful evidence for improving testing based on real risk.
