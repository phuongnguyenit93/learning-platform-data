# Verifying Input Data Completeness Before Gate Evaluation

In the **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS** module, teams integrate code quality evaluation into commits, pull requests (PRs), and CI using rules, quality profiles, quality gates, and metrics such as coverage, duplication, and complexity. A Quality Gate can only make a reliable decision when the data used for evaluation has been fully generated, belongs to the exact project and revision, has a well-defined scope, and has completed processing.

An analysis result can appear valid even when input data is incomplete. For example, the scanner finishes without finding a coverage report; a module lacks test data; an empty report is interpreted as 0% coverage; or the current analysis accidentally reads metrics from a previous commit. If the pipeline still evaluates the gate as though all data were ready, either Passed or Failed results can be misleading.

Therefore, before evaluating the gate, there must be a step that verifies data readiness. This step checks the presence, completeness, validity, consistency, freshness, and provenance of each required input. It must also distinguish a valid zero measurement from unmeasured data, and distinguish non-applicable metrics from missing reports.

This lesson explains how to design a data contract for a Quality Gate, identify required inputs, inspect reports and metrics, verify project/branch/commit/baseline, handle missing or skewed data, and proceed to gate decisions only when sufficient evidence exists.

## 1. Why Must Data Be Verified Before the Quality Gate?

A Quality Gate is a set of conditions evaluated against metrics from an analysis run. The gate can check issues, coverage, duplication, complexity, or other quality conditions. However, the gate cannot guarantee on its own that all required data sources were generated properly.

There are two distinct questions:

- **Is the data ready?** Do required reports and metrics exist, and are they valid, within the right scope, and for the right revision?
- **Does quality pass?** Do the measured values meet thresholds and policies?

The first question must be answered before the second.

For example, policy requires at least 80% New Code coverage. If a valid report shows 65% coverage, that is a failing result. If the report does not exist, the pipeline has no data to evaluate. These two cases cannot share the same status.

### 1.1. Missing Data Is Not Zero Quality

Suppose a module has 100 eligible lines to measure and none are executed by tests. If a valid report records 0 covered lines out of 100 lines to cover, coverage equals 0%, and that is a genuine measurement.

If there is no report, it is unknown how many eligible lines exist or whether tests ran. In that case, coverage is Missing or Unknown, not 0%.

Similarly:
- Zero issues in a complete analysis can be a genuine issue count of 0.
- No issue report because the scanner did not run is missing data.
- Zero duplicated lines in a valid measurement can be 0.
- No duplication metric because the source scope was empty or the analyzer errored does not automatically mean duplication is 0.

### 1.2. A Green Gate with Missing Data Creates False Safety

Some scripts or integrations ignore a report when the file does not exist and still exit with code 0. Some pipelines mark unpopulated metrics as N/A without checking why. Some systems retain values from the previous analysis if the new run has not published metrics yet.

These situations can cause a Quality Gate to return Passed even though mandatory conditions were never checked. This is a data pipeline failure, not proof that the source code meets quality standards.

### 1.3. Complete Data Failing Thresholds Is Still a Valid Result

Do not use completeness checks to hide a low metric. If a valid report shows:
- Coverage below threshold.
- Duplication above threshold.
- New severe issues.
- Complexity violations exceeding policy.

Then the data is ready, and the Quality Gate must return Failed per policy. Completeness checks only confirm the data is sufficient to make a decision; they do not alter the quality outcome.

## 2. Dimensions of Input Data to Verify

An input cannot be considered valid just because a file exists. Multiple dimensions must be examined.

| Check dimension | Question | Example evidence |
|---|---|---|
| Presence | Does the input exist? | Coverage XML is published |
| Completeness | Are all required components present? | All required modules and test suites included |
| Format validity | Can it be parsed in the expected format? | XML parses cleanly and matches expected schema |
| Semantic validity | Are the values meaningful? | Denominator greater than 0 when computing a ratio |
| Scope validity | Does it match the project, module, branch, and source scope? | Module list and exclusions |
| Revision integrity | Does it belong to the exact commit? | Commit SHA in pipeline manifest |
| Freshness | Is it data from the current run? | Pipeline run ID and timestamp |
| Consistency | Do all inputs match each other? | Source, class files, and reports share the same revision |
| Provenance | Do we know who/what tool generated the data? | Scanner version, task ID, build ID |
| Policy compatibility | Was the data produced under the right policy? | Quality profile and baseline version |

### 2.1. Presence: Having a File Is Not Enough

A report file might:
- Not exist.
- Exist with a size of 0 bytes.
- Contain only a header.
- Be structurally valid but have no test cases.
- Be downloaded from a different pipeline run.
- Have been overwritten by a stale artifact.

Thus, presence is only the first step. After confirming the file is present, parse it and validate its contents against the contract.

### 2.2. Completeness: All Required Components Included

A multi-module project may require coverage reports from multiple modules. If three out of four modules have reports, the combined data is incomplete even if an aggregate report was still generated.

Maintain a list of required modules or components and cross-check each one. Do not just check one aggregate file without verifying that all source modules were included.

### 2.3. Semantic Validity: Is the Data Meaningful?

A report can parse successfully and still be unusable:
- A test report has 0 tests discovered even though the project requires unit tests.
- A coverage report has a denominator of 0 while the module contains eligible source code.
- A metric returns null or lacks required counters.
- A report contains only generated code data.
- Source mappings point to files outside the project.

Semantic validation requires understanding the project's purpose and type, not just syntactic validation.

### 2.4. Freshness and Provenance

A valid report from last week is still not evidence for today's commit. Verify creation time, pipeline run, revision, and analysis task.

Clear data provenance allows tracing:
- Who or which tool generated it?
- From which project and commit?
- Under which configuration and version?
- In which pipeline run?
- Was it altered after creation?

## 3. Defining the Required Input List

Before implementing a Quality Gate, teams need a data contract: the list of data the gate requires and the acceptance criteria for each source.

### 3.1. Inputs Identifying Project and Revision

At a minimum, specify:
- Project/repository key.
- Branch or PR identifier.
- Head commit SHA.
- Target branch and merge base when evaluating a PR.
- Pipeline run ID.
- Analysis task ID.
- Source scope and module list.
- Baseline/New Code definition.

If the project key or commit SHA is missing, the pipeline cannot prove metrics belong to the target. Do not infer revision solely from an artifact name.

### 3.2. Inputs for Coverage

Coverage typically requires:
- Test execution report or summary per policy.
- Coverage XML report.
- Source files.
- Corresponding class files.
- Module and source set list.
- Execution data produced by the test run.
- Metadata on exclusions and test suites.

If the tool only ingests coverage XML, the report still needs its origin and scope verified before the scanner uses it.

### 3.3. Inputs for Duplication

Duplication is typically computed from source analysis rather than a separate test report. Verify:
- The scanner analyzed the proper source scope.
- Languages and file extensions were recognized.
- Exclusions took effect as mandated by policy.
- Analysis completed.
- The duplication metric was published for the evaluated scope.

If the metric is not supported by the platform for a project type or scope, mark it N/A per policy; do not fill in 0.

### 3.4. Inputs for Complexity

Verify:
- The analyzer ran for the corresponding language.
- The expected rule/profile version was applied.
- Whether the metric is defined at function, class, or module level.
- The analysis contains data for all mandatory modules.
- No parser errors or unexpected skipped files occurred.

Do not compare complexity if two analyses used different metrics or analyzer versions without noting it.

### 3.5. Inputs for Issues and Security Findings

If the gate checks issues:
- The scanner must have completed.
- The issue set must belong to the exact analysis.
- Severity and category must be classified.
- Finding IDs and statuses must be traceable.
- Exceptions or accepted risks must have clear statuses and scopes.
- Do not pull issue lists from an older analysis.

### 3.6. Example Input Matrix

| Input | When required? | Validity condition |
|---|---|---|
| Project and commit metadata | Every analysis | Matches PR head or merge candidate |
| Source scope | Every analysis | Includes include/exclude lists and modules |
| Test result | When policy requires tests | Report parses cleanly, required suites executed |
| Coverage XML | When gate has coverage condition | Valid report, matching revision and scope |
| Static analysis result | When gate checks issues | Analysis completed, current issue set |
| Duplication metric | When gate has duplication condition | Metric computed over valid source scope |
| Complexity metric | When gate has complexity condition | Analyzer completed and metric is defined |
| Baseline | When evaluating New Code | Valid reference matching branch/PR policy |
| Quality profile version | Every policy-based analysis | Applied rule set is known |
| Analysis task status | When scanner processes asynchronously | Final completed state |

Not every project requires every input. Requirement levels should be defined by project type and policy. However, once a gate condition is enabled, the inputs needed to evaluate that condition become mandatory.

## 4. Data State Model

A data contract should have explicit states. Do not rely on a single boolean such as valid/invalid, as it makes root causes hard to distinguish.

| State | Meaning | Can gate be evaluated? |
|---|---|---|
| Measured | Data is complete, valid, and has a measured value | Yes |
| Measured zero | Valid measurement with a value of 0 | Yes |
| Missing | Required input is absent | No |
| Invalid | Data exists but has invalid format or content | No |
| Partial | Only a subset of required modules/suites/scope is present | No, unless policy permits |
| Pending | Analysis or report generation has not finished | Not yet |
| Stale | Data belongs to an old run or revision | No |
| Inconsistent | Sources conflict or do not share the same revision | No |
| Not applicable | Metric genuinely does not apply per policy | Conditionally |
| Error | Unable to fetch or process data due to tool/infra error | No |

### 4.1. Measured Zero

Measured zero is a result with value 0 backed by valid evidence.

Examples:
- 0 new issues in a completed analysis.
- 0 duplicated lines in a source scope containing data.
- 0 covered lines over a valid denominator greater than 0.
- 0 complexity violations in a completed analysis.

Measured zero may pass or fail depending on the metric and threshold. For example, 0 new issues is usually good; 0% coverage usually fails.

### 4.2. Missing

Missing means required input was not generated, published, downloaded, or found. Never replace Missing with 0.

Examples:
- No coverage XML.
- No test report.
- No analysis task ID.
- Required metric absent in response.
- No data for a required module.

### 4.3. Partial

Partial is especially critical in multi-module projects. Some modules have reports while others do not. If policy evaluates the entire project, partial is insufficient for an overall decision.

If policy allows certain modules to be N/A, maintain an explicit list and rationale. Never treat a module missing a report as not applicable automatically.

### 4.4. Not Applicable

N/A must be verified via metadata or project rules. For example, a documentation-only repository may not have applicable coverage. However, a Java service with source code but no coverage report cannot automatically be treated as N/A.

Each N/A entry should record:
- Which metric is not applicable.
- Which scope.
- Rationale.
- Policy or approver.
- Review date if context may change.

## 5. Checking Reports by Structure and Content

### 5.1. Existence and Size Checks

For required artifacts:
- Confirm the path is correct.
- Confirm the file exists.
- Confirm the file is non-empty.
- Confirm the artifact belongs to the exact pipeline run.
- Confirm the file was downloaded from the right job.

Size greater than 0 is still not enough; parse the content.

### 5.2. Syntax Checks

Depending on format:
- XML must be parseable.
- JSON must be parseable.
- CSV must have headers and consistent column counts.
- HTML reports need key elements if used for verification.
- Manifests must contain required fields.

If a report is truncated mid-stream or malformed, the state is Invalid.

### 5.3. Semantic Checks

For JUnit XML:
- Are expected test suites present?
- Are there test cases?
- Is the number of discovered tests abnormal?
- Were tests skipped outside policy?
- Does the test report match the coverage report's commit?

For JaCoCo XML:
- Are expected packages/classes present?
- Are required counters present?
- Do covered and missed totals make sense?
- Is source/class mapping accurate?
- Was the report generated from the current run's execution data?

### 5.4. Expected Count Checks

Expectations can be defined by project type:
- A backend service needs at least one test suite or specific modules.
- A multi-module project needs reports for all modules with eligible source.
- A module without tests may require a dedicated rationale and policy.
- The scanner must create an analysis task for the right project.

Do not apply one global test count threshold to every repository. Define expectations based on project structure and history.

## 6. Verifying Metrics and Denominators

A ratio metric needs both a numerator and a denominator. A percentage alone without scope and denominator can conceal problems.

### 6.1. Coverage

Coverage can be computed from covered items and total eligible items:

\[
\text{Coverage} =
\frac{\text{Covered items}}
{\text{Eligible items}}
\times 100\%
\]

If eligible items equal 0, division is undefined. Do not assign 0% or 100% automatically. Determine whether it is a valid N/A or misconfigured scope data.

Examples:
- Covered = 0, eligible = 100 → Measured 0%.
- Covered = 80, eligible = 100 → Measured 80%.
- Covered = 0, eligible = 0 → no meaningful ratio; check N/A or Invalid.
- No report → Missing.

### 6.2. Duplication

Duplication density typically depends on duplicated lines and eligible lines:

\[
\text{Duplication density} =
\frac{\text{Duplicated lines}}
{\text{Eligible lines}}
\times 100\%
\]

If eligible lines equal 0, you cannot conclude density is 0. Check whether the source scope genuinely lacks eligible code or the scanner skipped sources.

### 6.3. Complexity

Complexity is not always a ratio. It can be:
- Count of functions exceeding a threshold.
- Complexity per function.
- Total or distribution of complexity per module.
- Finding counts from rules.

Verify units, scope, and definitions. If the metric is missing from the analysis response, its state is Missing/Not supported per contract; never fill in 0.

### 6.4. Issue Count

An issue count of 0 is only meaningful if:
- The scanner completed.
- The rule profile was applied.
- Source scope is valid.
- No parser errors or unexpected skipped files occurred.
- The issue query belongs to the current analysis.

If the scanner did not run, the issue count is not 0; it is Missing.

## 7. Verifying Scope and Source Exclusions

A report can be syntactically valid yet cover the wrong portion of code.

Check:
- Source include patterns.
- Exclusions.
- Test source scope.
- Generated code.
- Vendor or third-party code.
- Module list.
- Languages recognized by the scanner.
- Files skipped due to parser or configuration issues.

### 7.1. Empty Scope

If the scanner reports 0 source files, verify:
- Does the repository genuinely contain no source?
- Did checkout target the right directory?
- Are include patterns wrong?
- Are exclusions overly broad?
- Does the scanner recognize the language?
- Were submodules or generated sources checked out?

Only when project type and policy confirm there is no applicable code can an empty scope be N/A.

### 7.2. Exclusions Changing the Denominator

If coverage rises from 65% to 90% after excluding a package from scope, that may reflect a measurement change rather than improved testing.

Reports should record:
- Scope before and after.
- Exclusion patterns.
- Number of lines excluded.
- Rationale.
- Approver.
- Effective date.

Do not compare trends across differing scopes without annotation.

### 7.3. Omitted Modules

In multi-module builds, compare the expected module list against modules actually present in reports. If a module is missing, check:
- Did the build run that module?
- Was the test task invoked?
- Were artifacts published?
- Did the scanner analyze the module?
- Was the module validly marked N/A?

Do not use an aggregate report missing modules to evaluate a project-wide gate.

## 8. Checking Revision Consistency and Provenance

Input data must bind to the same analysis target.

### 8.1. Identifiers to Cross-Check

A manifest can store:

~~~yaml
analysis_input:
  project_key: checkout-service
  branch: feature/refund
  commit_sha: "a81f2c7"
  target_branch: main
  pipeline_run_id: "ci-4821"
  analysis_task_id: "analysis-913"
  source_scope_version: "scope-v4"
  quality_profile_version: "backend-profile-12"
  baseline: "main-merge-base"
  artifacts:
    test_report:
      path: reports/tests.xml
      run_id: "ci-4821"
      state: valid
    coverage_report:
      path: reports/jacoco.xml
      run_id: "ci-4821"
      commit_sha: "a81f2c7"
      state: valid
~~~

This is a conceptual sample. Field names and storage locations depend on the CI platform. Do not store tokens or secrets in manifests.

### 8.2. Source, Class Files, and Coverage Reports Must Share the Same Revision

For JaCoCo, execution data, class files, and source files must correspond. If tests ran on commit A while the report used class files from commit B, coverage may be incorrect or ignored.

Similarly, the scanner must analyze source from the same commit the report represents. In multi-job CI, pass artifacts by pipeline run ID and commit SHA rather than downloading the latest report on a branch.

### 8.3. Analysis Task Must Belong to the Right Project and Commit

The scanner may return a task ID after submission. The pipeline must save the task ID and wait for that exact task to complete. Never read gate status from an old task or a different project key.

When retrieving results:
- Project key must match.
- Branch/PR must match.
- Commit SHA must match.
- Analysis task ID must match.
- Analysis timestamp must belong to the current run.
- Gate result must belong to that analysis.

### 8.4. Policy Version Is Also Part of Provenance

The same source revision can yield different gate outcomes if quality profiles, rule parameters, exclusions, or gate conditions change.

Record or reference:
- Scanner version.
- Analyzer/plugin versions.
- Quality profile.
- Quality gate configuration.
- Baseline definition.
- Source exclusions.
- Build tool and JDK.

You do not necessarily need to snapshot every configuration in one file, but there must be a way to trace the applied versions.

## 9. Checking Freshness and Stale Data

Stale data is valid data that is outdated relative to the revision or run being evaluated.

### 9.1. Signs of Stale Data

- Report timestamp predates the current commit.
- Artifact downloaded from an older pipeline run.
- Analysis task ID belongs to a prior run.
- Check status attached to an old commit.
- Branch received additional commits after analysis.
- Quality profile changed after the report was generated.
- Baseline changed without re-running the report.

### 9.2. Using a Freshness Policy

Policies can specify:
- Artifacts must be created within the same pipeline run.
- Reports must bind to the current commit SHA.
- Analysis must start after checking out the revision.
- Gate results must be returned after the revision's task finishes.
- If the branch head moves, prior results are considered stale.

Do not rely solely on the most recent timestamp to pick a report. Commit SHA and run ID are stronger identifiers than time.

### 9.3. When Can Artifacts Be Reused?

Build artifacts or dependency caches can be reused if:
- Content is keyed by commit and input hash.
- Cache keys cover all affecting factors.
- Artifact provenance is verified.
- Reuse does not alter measurement results.

Coverage reports typically bind to specific test executions and class files; do not reuse them from another revision simply because the branch name matches.

## 10. Designing a Data Readiness Step Before the Gate

There should be an explicit step prior to the Quality Gate, called data readiness or evidence validation. This step does not evaluate whether metrics meet thresholds; it confirms inputs qualify to enter the gate.

### 10.1. Verification Sequence

1. Read pipeline context: project, branch, commit, run ID.
2. Confirm source scope and module list.
3. Check whether required artifacts were published.
4. Parse reports and perform semantic checks.
5. Cross-check revision, run ID, and provenance.
6. Confirm the analysis task completed.
7. Verify required metrics are present and in valid states.
8. Confirm baseline and policy versions.
9. Produce a readiness result.
10. Invoke the Quality Gate evaluation step only when readiness is Passed.

~~~mermaid
flowchart TD
    A["Build / test / scan complete"] --> B["Collect pipeline metadata"]
    B --> C["Check required artifacts"]
    C --> D{"All files and reports present?"}
    D -->|No| M["Missing / Partial"]
    D -->|Yes| E["Parse and run semantic checks"]
    E --> F{"Data valid?"}
    F -->|No| N["Invalid / Inconsistent"]
    F -->|Yes| G["Match project, commit, scope, and baseline"]
    G --> H{"Matching revision and scope?"}
    H -->|No| N
    H -->|Yes| I["Wait for analysis completion"]
    I --> J{"Required metrics ready?"}
    J -->|Not yet| K["Pending / Error"]
    J -->|Yes| L["Data Readiness Passed"]
    L --> O["Evaluate Quality Gate"]
~~~

### 10.2. Readiness Result and Quality Gate Result Should Be Separate

Publish two distinct results:
- Data Readiness: Passed, Missing, Invalid, Pending, or Error.
- Quality Gate: Passed or Failed once data is ready.

If readiness has not Passed, the Quality Gate should remain Not evaluated or Pending, and must never automatically Pass.

### 10.3. Fail Closed for Mandatory Inputs

Fail closed means that when a required input cannot be verified, the pipeline does not pass as if the control succeeded. This is appropriate for required checks, mandatory coverage, or mandatory security analysis.

However, distinguish between:
- Missing data due to a pipeline failure.
- Data not yet ready because analysis is Pending.
- Metrics genuinely not applicable.
- Valid metrics failing thresholds.

Notifications and next actions must differ for each case.

## 11. Handling Missing, Invalid, and Incomplete Data

### 11.1. Missing Report

For example, coverage XML does not exist:
1. Check whether the test task ran.
2. Check whether the JaCoCo agent was attached.
3. Check whether the report task is in the Gradle task graph or Maven lifecycle.
4. Check the output path.
5. Check artifact publish/download steps.
6. Re-run the exact revision after fixing.

Do not convert Missing into 0% or N/A to push the gate forward.

### 11.2. Empty Report

A 0-byte report or one with no packages/classes:
- Check whether tests were discovered.
- Check source scope.
- Check execution data.
- Check class files.
- Check filters or exclusions.
- Check whether the module genuinely contains eligible code.

If the project contains code yet the report is empty, treat it as Invalid or Partial until explained.

### 11.3. Parseable Report Missing a Module

Compare the expected module list against the report. If a mandatory module is absent:
- Check the build graph.
- Check whether the module has its own test task.
- Check report aggregation.
- Check scanner source scope.
- Check exclusions.

Do not evaluate a project-wide gate on a partial report if policy requires all modules.

### 11.4. Analysis Pending

If the server is still processing:
- Save the analysis task ID.
- Wait per timeout and polling policy.
- Do not read metrics from an old analysis.
- When the task reaches Completed, verify project and commit before reading metrics.
- If timed out or Error, report the corresponding state.

### 11.5. Null or Absent Metric in Response

Null may indicate:
- The metric was not computed.
- The metric is not applicable.
- Data has not been generated yet.
- The API does not return that field.
- Analysis error.

Rely on the platform contract and project metadata. Never convert null into 0 automatically. If a metric is required without an N/A justification, readiness must be Missing or Invalid.

### 11.6. Anomalous Values

A metric may fall outside expectations due to:
- A zero denominator.
- Overly broad exclusions.
- Changed source scope.
- Mixed-revision reports.
- Analyzer upgrade.
- Duplicate or missing data.
- Report import failure.

Sanity checks can be added—for instance, ratios within valid bounds, covered lines not exceeding eligible lines, duplicated lines non-negative, analyzed module count matching the manifest. Sanity checks do not replace domain understanding, but they catch obvious errors.

## 12. Example Data Contract and Readiness Validation

A data contract describes required inputs, acceptance criteria, and handling when missing.

~~~yaml
quality_gate_input_contract:
  project: checkout-service
  revision:
    commit_sha: required
    branch: required
    pipeline_run_id: required
  scope:
    source_modules:
      required:
        - checkout-domain
        - checkout-application
        - checkout-api
    exclusions_version: required
  baseline:
    new_code_reference: required
  evidence:
    test_report:
      required: true
      validation:
        - parseable
        - expected_suites_present
        - revision_matches
    coverage_xml:
      required: true
      validation:
        - parseable
        - counters_present
        - class_and_source_scope_matches
        - revision_matches
    analysis:
      required: true
      validation:
        - task_completed
        - project_matches
        - commit_matches
        - metrics_published
  policy:
    quality_profile_version: required
    quality_gate_version: required
~~~

This is a conceptual example, not a fixed schema for any specific CI platform. Tailor it to the metrics actually used by your gate.

### 12.1. Illustrative Readiness Result

~~~json
{
  "project": "checkout-service",
  "commit_sha": "a81f2c7",
  "pipeline_run_id": "ci-4821",
  "readiness": "passed",
  "inputs": {
    "test_report": "measured",
    "coverage_xml": "measured",
    "analysis_task": "completed",
    "baseline": "valid",
    "source_scope": "complete"
  },
  "quality_gate": "ready_for_evaluation"
}
~~~

If the coverage report is missing, readiness must be Missing. If the analysis task is still running, readiness is Pending. If a report belongs to another commit, readiness is Invalid or Inconsistent. Do not report readiness Passed while required inputs remain unverified.

## 13. End-to-End Example: Quality Gate for a Refund PR

A PR adds a refund flow to the checkout service. Policy requires:
- Successful build.
- Valid unit test report.
- Valid coverage XML.
- Completed static analysis.
- Minimum 80% New Code coverage.
- Zero new severe issues.

### 13.1. Case A: Complete Data and Passing Gate

The pipeline confirms:
- Project and commit match.
- All three required modules have source analysis.
- Test report parses cleanly and contains required suites.
- Coverage XML belongs to the exact run.
- Analysis task is Completed.
- New Code coverage measures 88%.
- New severe issues equal 0 in the completed analysis.

Data Readiness Passed. Quality Gate is evaluated and returns Passed.

### 13.2. Case B: Missing Coverage Report

Build and test jobs succeed, but coverage XML is not published. The scanner still analyzes source and may return analysis Completed, yet the coverage metric is absent.

Result:
- Test execution: Passed.
- Coverage input: Missing.
- Analysis: Completed but missing required metric.
- Data Readiness: Missing.
- Quality Gate: Not evaluated.

Action: investigate the JaCoCo task or artifact transfer, then re-run on the exact commit. Do not assign 0 coverage or reuse coverage from a previous commit.

### 13.3. Case C: Measured Coverage Equals 0%

Coverage XML is valid, source scope has 240 eligible lines, and 0 lines were executed by tests.

Result:
- Coverage: Measured 0%.
- Data Readiness: Passed.
- Quality Gate: Failed because 0% is below the 80% threshold.

This is a genuine measurement, and the gate must reflect the failing outcome.

### 13.4. Case D: One Module Missing a Report

Checkout service has three required modules. Two have coverage reports; the third lacks one. The aggregate report includes only two modules.

Result:
- Coverage: Partial.
- Data Readiness: Partial/Failed per policy.
- Overall project Quality Gate: Not evaluated.

Restore the missing module's report or verify it as N/A per policy. Do not use the two-module ratio to represent the entire project.

### 13.5. Case E: Report Belongs to an Old Commit

The coverage report is downloaded from a prior pipeline run's artifact. Its XML parses cleanly and has plausible numbers, but the commit SHA does not match the PR head.

Result:
- Report format: Valid.
- Revision integrity: Invalid.
- Data Readiness: Invalid/Stale.
- Quality Gate: Not evaluated.

Fetch the artifact from the right run or regenerate the report. Syntactic validity does not compensate for a revision mismatch.

## 14. Status Notifications and Next Actions

Developers need to know whether the pipeline is missing data or the code failed quality standards.

| Situation | Status to display | Action |
|---|---|---|
| Required report does not exist | Missing | Check report generation and publishing job |
| Malformed XML | Invalid | Fix report generation step |
| Report belongs to old commit | Stale/Invalid | Generate report for exact revision |
| One module missing report | Partial | Add module report or verify N/A |
| Analysis server processing | Pending | Wait for current task |
| Measured coverage below threshold | Quality Gate Failed | Add tests |
| Measured coverage 0 with valid denominator | Quality Gate Failed | Investigate test scope and add tests |
| Verified non-applicable metric | Not applicable | Record rationale and proceed per policy |
| Scanner or server error | Error | Bounded retry or investigate infrastructure |

Notifications should include:
- Project and commit.
- Pipeline run ID.
- Artifact or metric name.
- Readiness status.
- Specific root cause.
- Links to logs/reports.
- Next step to take.

Avoid generic messages like "Quality Gate failed" when in reality the gate was never evaluated due to a missing report.

## 15. Controlling Retries and Avoiding Stale Data

Retries can recover from transient errors, but they can also mix data if the pipeline lacks proper identification.

### 15.1. Retrying by Root Cause

- Network error downloading artifacts: bounded retry on the download operation.
- Report generation failure: fix or re-run the report generation task.
- Analysis Pending: continue waiting on the current task.
- Analysis Error: address the root cause, then submit a new analysis.
- Report from wrong revision: regenerate the report from the exact commit.
- Low metric: do not retry hoping for a different outcome; change code or tests.

### 15.2. Every Run Needs Identity

Store pipeline run ID, attempt number, commit SHA, and analysis task ID. On retry:
- Specify which artifacts are reused.
- Specify which artifacts must be regenerated.
- Do not pick the `latest` artifact ambiguously.
- Do not let an old task overwrite new results.
- Evaluate the gate only on a dataset verified against the same revision.

### 15.3. Do Not Retry Indefinitely to Turn Failures Green

Retries help with transient errors, but must not be used to loop until a run randomly passes while ignoring failures. Record retry counts, reasons, and final outcomes. Flaky tests or unstable scanners must be addressed as separate reliability issues.

## 16. Common Anti-Patterns

1. **Treating missing reports as 0:** turning unmeasured data into a fake measurement.
2. **Treating null as N/A:** skipping verification of why a metric is absent.
3. **Checking only file existence:** without parsing or validating contents.
4. **Not checking denominators:** ratios can be meaningless when scope is empty.
5. **Evaluating the gate before analysis finishes:** risks reading stale or missing metrics.
6. **Using the branch's `latest` artifact:** risks pulling data from another commit.
7. **Not checking module completeness:** aggregate reports missing components.
8. **Not recording exclusions:** metrics change without explanation.
9. **Treating scanner exit code 0 as sufficient:** the scanner might have failed to import coverage reports.
10. **Combining partial reports:** producing totals that do not represent the whole project.
11. **Unlimited retries:** hiding data or infrastructure errors.
12. **Using a single boolean readiness flag:** failing to distinguish Missing, Invalid, Pending, and Error.
13. **Letting the gate Pass when required metrics are absent:** creating false confidence.
14. **Using old numbers when the new revision lacks results:** violating data integrity.
15. **Not saving provenance:** making decisions impossible to reproduce later.

## 17. Pre-Quality Gate Data Verification Checklist

Before evaluating the gate, check:

- [ ] Project/repository key is accurately identified.
- [ ] Branch, PR, and commit SHA match the revision under evaluation.
- [ ] Pipeline run ID and analysis task ID belong to the same run.
- [ ] Source scope, module list, and exclusions are recorded.
- [ ] Baseline/New Code definition is valid.
- [ ] Quality profile and gate configuration versions are identified.
- [ ] All required artifacts were published and downloaded from the exact run.
- [ ] Reports parse cleanly and have required structures.
- [ ] Required test suites were discovered and executed.
- [ ] Coverage XML has valid counters and source mappings.
- [ ] Denominators of ratio metrics are meaningful.
- [ ] All required modules have data or approved N/A status.
- [ ] Duplication and complexity metrics are present when required by the gate.
- [ ] Issue set belongs to the current analysis.
- [ ] No stale data or revision conflicts exist.
- [ ] Measured zero is distinguished from Missing.
- [ ] Null, Partial, Invalid, and N/A are handled separately.
- [ ] Analysis server has finished processing.
- [ ] Data Readiness Passed before evaluating Quality Gate.
- [ ] Quality Gate result is linked to the exact analysis and commit.
- [ ] Logs, artifacts, manifests, and decisions are traceable.

## Conclusion

A Quality Gate is only trustworthy when input data has been verified as complete, valid, consistent, and belonging to the exact revision. Pipelines must check presence, content, semantics, scope, denominators, module completeness, baseline, provenance, and freshness of reports and metrics. Measured zero is a valid measurement; Missing, Invalid, Partial, Pending, Stale, and N/A carry different meanings and require distinct handling. Place a Data Readiness step before the Quality Gate, separate data readiness status from quality results, and never use stale artifacts or missing data to produce a Passed conclusion. With a clear data contract, per-metric checks, and specific root-cause notifications, teams can trust gate decisions and investigate quickly when pipelines lack sufficient evidence.
