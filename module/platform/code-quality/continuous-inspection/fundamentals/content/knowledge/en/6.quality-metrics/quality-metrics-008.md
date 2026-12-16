# Zero Values, Missing Data, and Not-Applicable Metrics

In the **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS** module, teams integrate code quality evaluation into commits, pull requests (PRs), and CI using rules, quality profiles, quality gates, and coverage, duplication, and complexity metrics. When reading reports, a frequent source of confusion is three states that may appear similar: **zero value**, **no data**, and **not applicable**.

These three states carry distinct meanings. A zero value is a valid measurement result. No data means the system lacks sufficient evidence to produce a result. Not applicable means the metric makes no sense for the scope under evaluation. Treating all three as zero can lead a team to falsely conclude code is issue-free or passes a quality gate.

This lesson explains how to tell these states apart, interpret denominators and scope, investigate missing data, and design quality gates that make decisions only when backed by proper evidence.

## 1. Three States to Distinguish

### 1.1. Zero Value (Zero)

A value of 0 indicates that measurement actually ran and yielded zero within the defined scope.

Examples:

- There are 250 lines eligible for duplication analysis and none are flagged as duplicated: duplicated lines equal 0.
- The scanner completed, applied active rules, and detected no Blocker issues: Blocker issue count equals 0.
- There are 120 executable lines and tests executed 0 lines: line coverage equals 0%.

Crucially, a zero result requires evidence that the measurement succeeded, the scope was valid, and inputs were present. A bare 0 without analysis status, denominator, or data source can mislead readers.

### 1.2. No Data (Missing)

No data means the system cannot supply a value for the metric at the requested time or scope.

Common causes include:

- The pipeline did not run the analysis step.
- The scanner failed or did not finish.
- The coverage report was not generated.
- A report was generated but not imported due to a wrong path or format.
- The analysis job lacked permissions to access required data.
- Data came from a different revision and was rejected or could not be linked.
- The platform has not received metrics for that branch or PR yet.
- A new analysis run is still being processed asynchronously.

No data says nothing about whether quality is good or bad. It only indicates there is no reliable result yet. For instance, coverage showing a dash because no report arrived does not mean coverage is 0%.

### 1.3. Not Applicable (N/A)

N/A means the metric has no meaning for the target object or scope under inspection.

Examples:

- Coverage does not apply to a project containing only documentation or configuration files with no executable code.
- A language-specific metric does not apply to components written in a different language.
- Duplication lacks a valid denominator because the analyzed scope has no eligible files or blocks under tool rules.
- A New-Code-only metric does not apply when viewing a scope with no corresponding New Code definition.

N/A is a conclusion about measurement applicability, not a good score. Document the reason and scope that make the metric inapplicable. Never use N/A to mask a failed analysis step or an expected report that was never produced.

### 1.4. Quick Comparison

| State | Meaning | Can You Conclude Quality? | Example |
|---|---|---|---|
| 0 | Measured and result is genuinely zero | Yes, within the limits of the metric and scope | 0 Blocker issues after successful analysis |
| No data | No reliable measurement available | No | Coverage report failed to import |
| N/A | Metric does not fit the scope | Do not use this metric to judge that scope | Documentation-only project with no executable code |

Remember three questions:

1. Did the measurement actually run and complete?
2. If it ran, is the numerical result truly 0?
3. Does the metric make sense for the code type and scope being viewed?

Only after answering these questions clearly should a team interpret the numbers in a report.

## 2. Why Zero, No Data, and N/A Often Get Confused

Some dashboards render missing values as dashes, blank cells, nulls, or "N/A". Some exports serialize missing values as empty strings. Without clear UI distinction, readers may interpret blank cells as 0.

Confusion also happens when pipelines bundle multiple steps into one combined status. For example, a test job fails to emit a coverage report yet the scanner step still finishes. The dashboard may populate other static metrics while coverage has no data. Viewers must distinguish scanner completion from successful coverage report ingestion.

Common underlying causes:

- **Zero denominator:** division is undefined; the result is not automatically 0%.
- **Empty report:** the file exists but contains no valid records.
- **Excluded scope:** the scanner skipped target files or directories.
- **Unsupported:** the tool does not compute that metric for the language or construct used.
- **Pending:** analysis is still queued or processing asynchronously.
- **Import error:** the report exists but the parser could not read it.
- **Genuine zero:** measurement completed over a valid scope and detected zero matching elements.

Do not infer meaning from formatting alone. Check the run status, data sources, scope, and denominator when the metric is a ratio.

## 3. Reading Zero Across Quality Metrics

### 3.1. Issue Counts

Issue count is a counting metric. A value of 0 is valid when the scanner finished, the proper profile applied, and no findings occurred in the viewed category.

Examples:

| Result | Interpretation |
|---|---|
| 0 Blocker issues | No Blocker issues detected within analyzed scope and run |
| 0 new vulnerabilities | No new vulnerabilities recorded in configured New Code |
| 0 overall issues | No issues recorded across the entire analyzed scope |
| Blank or null | No reliable result or metric not yet reported |

Even when issue count is 0, verify:

- Did the scanner point to the right source paths?
- Did the Quality Profile enable the needed rules?
- Are the languages and file types supported?
- Were files accidentally excluded?
- Did the analysis complete?
- Are you viewing the right project, branch, commit, and New Code scope?

If the profile lacks relevant rules or the scanner skipped all source files, 0 issues does not prove the code is bug-free. It only reflects zero issues recorded by that run.

### 3.2. Coverage

Coverage is the ratio of eligible code executed during tests. For line coverage, the illustrative formula is:

\[
\text{Line Coverage} =
\frac{\text{Executed executable lines}}
{\text{Total executable lines}}
\times 100\%
\]

Suppose a scope has 120 executable lines:

| Executed Lines | Total Executable Lines | Coverage | Meaning |
|---:|---:|---:|---|
| 120 | 120 | 100% | All eligible lines were executed |
| 60 | 120 | 50% | Half of eligible lines were executed |
| 0 | 120 | 0% | Valid measurement, yet tests executed no lines |
| No report | 120 expected | No data | Cannot draw any coverage conclusion |
| No eligible lines | 0 | N/A or undefined | No denominator to compute a ratio |

The `0/120` case is fundamentally different from a missing report. The `0/0` case also cannot be read as 0%; division is undefined. Platforms may display N/A, a dash, or omit the metric.

When coverage is 0%, confirm tests actually ran and the report matches the exact revision. If no tests ran, that reflects actual test coverage; if the report was missing, that is a pipeline issue.

High coverage also does not prove assertions are sound. A test can execute lines without checking expected outcomes.

### 3.3. Duplication

Duplication measures repetition across eligible blocks as defined by the tool. An illustrative formula:

\[
\text{Duplication Density} =
\frac{\text{Lines counted as duplicated}}
{\text{Total eligible lines}}
\times 100\%
\]

For example, a scope with 500 eligible lines and 25 duplicated lines yields 5% duplication density.

| Duplicated Lines | Total Eligible Lines | Duplication Density | Meaning |
|---:|---:|---:|---|
| 0 | 500 | 0% | Measured and no duplicated lines found per tool criteria |
| 25 | 500 | 5% | Some lines counted as duplicated |
| No result | 500 expected | No data | No valid measurement yet |
| No eligible lines | 0 | N/A or undefined | No denominator to calculate |

A 0% duplication density does not mean all code is well designed. It only indicates the tool detected no repeated blocks under its rules. Code can still contain duplicated business logic written with different syntax, or design flaws uncaptured by duplication metrics.

### 3.4. Complexity

Complexity may be measured by independent paths, function complexity, or readability difficulty as computed by the tool. Check whether the reported figure is a sum, mean, percentile, or maximum.

Cyclomatic complexity of a function normally has a minimum value of 1 for a simple linear flow. Therefore, complexity of 0 should not broadly be read as "code has zero complexity." It may indicate:

- No eligible functions or elements in scope.
- Metric not computed or not provided.
- Empty analysis scope.
- A platform- or report-specific convention.

For complexity metrics, check the measurement type, unit, counted element count, and scope. If zero functions exist in scope, the mean may be undefined; never default it to 0.

## 4. Denominators and Scope Determine Interpretation

Many metrics are ratios, so the numerator alone is insufficient for conclusions. You must know the denominator, unit, scope, and exclusion rules.

For example, 80% coverage could cover 10 lines or 10,000 lines. Identical percentages represent vastly different absolute coverage. Similarly, 0% duplication density on a single small file does not equate to 0% across an entire repository.

When reading ratio metrics, ask:

- What does the numerator count?
- Which elements form the denominator?
- Which files or lines are excluded?
- Is the metric computed on the whole project, branch, PR, or New Code?
- Does data come from the same commit and run?
- Did calculation rules change across tool versions?

### 4.1. Example: Same Coverage Percentage, Different Scope

| Scope | Executed Lines | Eligible Lines | Coverage |
|---|---:|---:|---:|
| Component A | 8 | 10 | 80% |
| Component B | 800 | 1,000 | 80% |

Both scopes show 80% coverage, yet Component B is much larger. To prioritize improvements, inspect uncovered line counts, branch risks, and business importance.

### 4.2. Excluded Scope

Certain directories may be excluded from analysis—such as generated code, third-party libraries, build outputs, or out-of-scope files. Exclusions can be valid, provided they are configured and documented clearly.

Accidentally excluding source or test directories shrinks eligible line counts or hides vital code. Whenever scope changes, compare carefully against prior runs.

### 4.3. New Code vs. Overall Code

Metrics on New Code and the overall codebase answer two distinct questions. 90% new-code coverage does not mean overall project coverage is 90%. Likewise, 0% duplication on a PR does not prove the full repository has zero duplication.

Reports should state the scope clearly in labels or metadata. When comparing two measurements, verify they share the same scope or explain the differences explicitly.

## 5. Common Missing-Data States

Not all missing data shares the same root cause. Classify it before investigating or making decisions.

| State | Description | Example | Handling |
|---|---|---|---|
| Not run | Measurement step never executed | Pipeline skipped coverage job | Run the missing step or document skip reason |
| Running / Pending | Analysis in progress | Server processing report asynchronously | Wait for terminal status per platform flow |
| Missing input | Input artifact absent | Coverage report missing | Check tests and report-generation step |
| Import error | Data present but unreadable | Malformed XML or wrong path | Fix format, path, and permissions |
| Unsupported | Tool lacks metric for code type | Metric unavailable for this language | Confirm support and pick an alternate measure |
| Excluded | Scope omitted from analysis | Source folder matched exclusion pattern | Inspect and fix scope if misconfigured |
| Empty scope | No measurable elements | Zero executable lines or functions in scope | Treat as N/A/undefined per metric definition |
| Stale | Data older than viewed revision | Coverage report from earlier commit | Regenerate report on the exact commit |
| Permission error | Unable to read data | CI cannot access artifact | Fix permissions or storage settings |
| Analysis failed | Run did not finish | Scanner or server errored | Inspect logs and re-run |

These labels serve as an investigation taxonomy; actual state names vary by tool. Avoid converting all cases into N/A, which obscures pipeline failures.

## 6. Representing Data Without Losing Meaning

When storing or exchanging metrics across systems, keep values, states, units, and scopes separate. Storing only a bare number merges distinct states together.

A conceptual structure:

~~~yaml
metric:
  name: line_coverage
  value: 0
  state: measured
  unit: percent
  numerator: 0
  denominator: 120
  scope: new_code
  project_key: payment-platform
  branch: feature/refund-flow
  commit_sha: a81f2c7
  analysis_status: completed
  source: reports/coverage.xml
~~~

In this example, `value: 0` is a valid measurement because `state` is `measured` and the denominator is 120.

Example of missing data:

~~~yaml
metric:
  name: line_coverage
  value: null
  state: missing
  reason: coverage_report_not_found
  scope: new_code
  commit_sha: a81f2c7
  analysis_status: completed
~~~

Example of not applicable:

~~~yaml
metric:
  name: line_coverage
  value: null
  state: not_applicable
  reason: no_executable_source_in_scope
  scope: documentation_project
~~~

This is an illustrative structure, not a mandatory schema. Some APIs represent missing values via `null`, omitted fields, or dedicated status fields. Read your platform's data contract and never assume `null`, empty strings, or missing keys always mean the same thing.

### 6.1. Why Not Replace Null with Zero?

Converting missing values to 0 causes interpretation errors:

- Coverage missing a report looks like 0%, making a PR appear worse than reality.
- Uncomputed issue counts look like 0 issues, creating false confidence.
- Unsupported duplication looks like 0%, making metrics appear flawless.
- Uncomputed complexity looks like 0, skewing aggregate reports.

Conversely, converting a measured 0 into `null` erases proof that the check ran and found zero items.

Preserving explicit states keeps dashboards, APIs, reports, and quality gates consistent.

## 7. How Quality Gates Handle Missing Data

Quality gates apply conditions to metrics or issue counts. To evaluate accurately, each condition needs to know the metric's data state.

For example, a gate requiring new-code coverage of at least 80%:

| Value and State | Evaluable? | Interpretation |
|---|---|---|
| 85%, measured | Yes | Condition passed |
| 60%, measured | Yes | Condition failed |
| 0%, measured with denominator > 0 | Yes | Condition failed |
| null, missing | No | Insufficient evidence |
| null, not_applicable | Policy-dependent | Metric does not fit scope |
| null, pending | Not yet | Wait for analysis completion |

Depending on the platform, a gate may report Passed, Failed, Error, or Pending. Distinguish "condition evaluated and failed" from "unable to evaluate due to missing data."

### 7.1. Never Treat Missing Data as Passing

If coverage is required yet the report failed to import, letting the gate pass creates a control gap. Teams need an explicit policy:

- **Required data:** missing metrics fail the check or hold it non-passing until data arrives.
- **Conditional N/A:** skip the condition only with a verified N/A reason permitted by policy.
- **Pending:** keep status pending while analysis finishes.
- **Optional:** allow omitting the metric if not part of policy for that project type.

Fail-closed works well for critical conditions, though not every metric needs identical strictness. Policy should reflect risk, tool support, and infrastructure failure handling.

### 7.2. Distinguishing Gate Failed from Analysis Failed

- **Gate Failed:** analysis completed, sufficient data existed, and at least one condition failed.
- **Analysis Failed:** tool or pipeline failed to produce reliable analysis results.
- **Pending:** system has not finished processing.
- **N/A:** condition does not apply per verified scope or configuration.

Never report a scanner crash as if code violated the quality gate. Nor should you report Passed if a mandatory condition was never evaluated.

### 7.3. Example Policy

~~~yaml
quality_gate:
  conditions:
    - metric: new_blocker_issues
      required_state: measured
      operator: equals
      value: 0
    - metric: new_coverage
      required_state: measured
      operator: greater_than_or_equal
      value: 80
  missing_data:
    action: fail_or_pending
  not_applicable:
    action: require_documented_approval
~~~

This is a conceptual configuration illustrating data-state policy. Exact field names and capabilities vary by platform. Do not copy this template directly into a pipeline without checking tool documentation.

## 8. Investigating Missing Data in CI

When a metric appears blank, trace the generation and ingestion flow.

### 8.1. Verify the Exact Revision

Confirm build, test, coverage, and scanner steps all run on the same commit SHA. A report from an older revision may mismatch analyzed code and be ignored or produce wrong figures.

### 8.2. Verify Tests Actually Ran

Inspect logs to confirm:

- Did the test job actually run?
- Did tests execute against the intended source path?
- Were tests skipped by conditions or configuration?
- Did the test command emit a coverage report?
- Did the job succeed?

A green test job does not guarantee a coverage file was created. Check output files and coverage tool logs.

### 8.3. Check Report Format and Path

Verify the scanner supports the report format, the path matches the working directory, and the file exists before the scanner starts. Some tools require absolute paths or language-specific properties.

If reports live in temporary workspaces, the scanner job must retrieve artifacts from the test job. Never assume separate CI jobs share a filesystem automatically.

### 8.4. Check Source Scope and Exclusions

If source paths are wrong or exclusions are too broad, the scanner may skip expected code. Inspect the analyzed file list, detected languages, and exclusion patterns.

If the project truly lacks eligible code, N/A makes sense. If code was accidentally excluded, fix the configuration error.

### 8.5. Check Server Processing Status

Some platforms accept reports and process them asynchronously. The scanner may report upload completion before the analysis server finishes. Pipelines must poll or wait for terminal status before reading metrics or gates.

If the server rejects data, check task logs, credentials, and error messages. Never reuse a prior analysis result as if it belonged to the current run.

## 9. Comparing Metrics Across Runs

Metrics are comparable only when measurement conditions are sufficiently alike.

Before concluding a metric rose or fell, check:

- Same project and same branch or PR scope.
- Same New Code or baseline definition.
- Same metric type and unit.
- Same source scope and exclusions.
- Same coverage measurement method.
- No major changes in tool version or calculation rules.
- Same completed status and reliable input sources.

Example:

| Analysis Run | Coverage | State | Scope |
|---|---:|---|---|
| A | 82% | Measured | New Code, 100 lines |
| B | — | Missing | Report not imported |
| C | 0% | Measured | New Code, 120 lines |
| D | N/A | Not applicable | No executable lines in scope |

You cannot claim coverage dropped from 82% to 0% solely because runs B and C sit adjacent. Verify whether run C actually measured a valid scope and whether its New Code scope matches run A. Run B has no trend value.

### 9.1. Do Not Average Invalid Values

When aggregating across projects or modules, never include missing or N/A entries as 0.

For pooled coverage, if covered lines and total eligible lines exist for each component, sum numerators and denominators then compute the ratio:

\[
\text{Overall Coverage} =
\frac{\sum \text{Covered Lines}}
{\sum \text{Executable Lines}}
\times 100\%
\]

This generally differs from the simple arithmetic mean of module coverages. Only sum scopes with valid measurements and compatible definitions.

If a module lacks a report, do not assign 0% coverage to compute totals. Report incomplete coverage clearly or follow organizational data policy.

### 9.2. Record Status Alongside Metrics

Dashboards or reports should display enough context for readers to understand values:

- Value and unit.
- State (`measured`, `missing`, `pending`, or `N/A`).
- Scope and measurement timestamp.
- Numerator/denominator for ratio metrics.
- Revision or analysis ID.
- Reason for missing or N/A status, if applicable.

An unexplained blank cell forces readers to guess and invites wrong decisions.

## 10. End-to-End Example: Reading a PR Report

Suppose a PR adds a refund flow. The report shows:

| Metric | Displayed Value | State |
|---|---:|---|
| New Blocker Issues | 0 | Measured |
| New Vulnerabilities | 0 | Measured |
| New Code Coverage | — | Missing |
| New Duplication Density | 0% | Measured |
| Complexity | N/A | Not applicable |

Interpretation:

- Zero new Blockers or Vulnerabilities were detected within the completed analysis scope.
- Coverage lacks data. The team must inspect the test job, coverage artifact, and import step.
- 0% duplication density is valid if the scanner analyzed a scope containing eligible lines.
- Complexity shows not applicable; inspect why—perhaps the scope lacked eligible elements for the metric.

If the quality gate requires at least 80% new-code coverage, the gate cannot conclude Pass from this report. The pipeline must generate and import the coverage report. If the metric is genuinely N/A by policy for that project, an authorized owner must approve an exception or apply an appropriate profile/gate.

After fixing the pipeline, tests emit a valid report showing 104 executed lines out of 120 eligible lines. New coverage is 86.7%. The scanner re-analyzes the exact commit, the gate evaluates conditions, and the PR receives its final status.

This example underscores that 0 can be a positive result for one metric, while a missing metric remains an evidence gap that must be resolved.

## 11. Designing Clear Dashboards and Reports

To avoid confusion, dashboards should use consistent display conventions:

| State | Suggested Display | Additional Information |
|---|---|---|
| Measured = 0 | 0 or 0% | Show scope and denominator |
| Measured > 0 | Actual value | Show unit and scope |
| Missing | No data | State reason if known |
| Pending | Processing | Show analysis run status |
| N/A | Not applicable | State reason and scope |
| Error | Collection or calculation error | Link to logs or error code |
| Stale | Outdated data | Show data revision/timestamp |

Never use the exact same symbol for 0, missing, and N/A. If an interface uses dashes, provide a label or tooltip explaining why. Color can aid recognition, but should never be the sole carrier of status.

Summary reports should state how many projects measured successfully, how many lack data, and how many are N/A. Showing only an average hides whether results cover the entire intended scope.

## 12. Checklist for Reading and Handling Metrics

When encountering a 0, blank cell, or N/A in a report, verify:

- [ ] Did the analysis run complete?
- [ ] Was the metric supplied and did measurement succeed?
- [ ] Does a 0 value have a valid denominator or clear counting evidence?
- [ ] For ratios, are both numerator and denominator known?
- [ ] Is the scope overall project, branch, PR, or New Code?
- [ ] Are source paths and exclusions accurate?
- [ ] Were test or coverage reports generated from the exact commit?
- [ ] Was data successfully imported into the analysis server?
- [ ] Does N/A have a valid reason matching the metric definition?
- [ ] Does the quality gate handle missing and N/A per agreed policy?
- [ ] When comparing trends, do runs share identical definitions and scopes?
- [ ] Do reports preserve data state alongside metric values?

## Conclusion

Zero values, missing data, and not-applicable metrics are three distinct states. Zero is an actual measurement when checks finish over a valid scope; No data means reliable evidence is absent; N/A means the metric does not apply to the examined scope. Teams must check analysis status, data sources, numerators, denominators, and scope before interpreting coverage, duplication, complexity, or issue counts. Quality gates can only render meaningful decisions when they know whether a metric was measured, missing, or policy-exempt. Preserving this distinction keeps dashboards honest, pipelines debuggable, and quality decisions grounded in evidence.
