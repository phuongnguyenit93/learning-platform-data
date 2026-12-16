# Distinguishing Build-Time Checks from Post-Build Aggregation

A continuous inspection pipeline typically consists of two consecutive groups of work: **inspection checks executed during the build** and **post-build result aggregation after checks complete**. The first group actively compiles code, runs tests, analyzes source, or generates reports. The second group collects the generated results, verifies they belong to the same revision, normalizes data, updates the quality platform, and evaluates the quality gate.

Separating these two groups makes the pipeline easier to operate and diagnose. When a unit test fails, the team needs to fix code or tests. When tests pass but the coverage report fails to aggregate, the team needs to inspect artifacts, paths, or report ingestion. If the two types of work are mixed together, CI may emit a confusing generic status, overlook missing data, or unnecessarily rerun expensive steps.

## 1. Two Groups of Work in a Pipeline

### Checks Executed During the Build

These are jobs or steps that actively run tools against the source code and build environment of a specific revision. They may include:

- Checking out source code and identifying commit SHA, branch, PR, and target branch.
- Restoring dependencies and setting up the runtime, compiler, SDK, or toolchain.
- Compiling or packaging the application.
- Running unit tests, integration tests, or other automated tests.
- Running formatters in check mode, linters, type checkers, and code check rules.
- Running scanners/analyzers or security, dependency, and configuration checks.
- Collecting execution data and generating coverage reports.
- Generating test, lint, static analysis, or component check reports.

These steps produce direct outputs: job exit codes, logs, test results, coverage data, findings, artifacts, and metadata. They can run sequentially or in parallel depending on dependency relationships.

### Post-Build Aggregation

This is the step or group of services that receives outputs from upstream jobs, checks completeness, and combines data into a unified result. Typical tasks include:

- Collecting artifacts and reports from build, test, scanner, and auxiliary check jobs.
- Verifying reports match the right project, commit SHA, branch, and PR.
- Checking report formats, schemas, tool versions, and generation statuses.
- Normalizing file paths, finding severities, and disparate data fields.
- Merging or correlating test results, coverage, findings, and CI metadata.
- Sending data to the quality platform or updating PR reports.
- Waiting for server-side analysis completion if processing is asynchronous.
- Evaluating the quality gate and returning the aggregated status to the pipeline.

This stage generally does not recompile the application or rerun the entire test suite. It uses existing outputs to aggregate, validate, and decide according to policy. Some products embed upload into the scanner or run a server-side collector; implementation boundaries vary, but logical responsibilities still need to be separated.

## 2. Comparing Purpose and Outputs

| Criterion | Build-Time Execution Checks | Post-Build Aggregation |
|---|---|---|
| Purpose | Produce evidence by running tools on code | Combine and evaluate produced evidence |
| Inputs | Source code, dependencies, configuration, build environment | Artifacts, reports, CI metadata, and job statuses |
| Main Activities | Compile, test, lint, scan, instrument, and measure | Collect, validate, normalize, correlate, publish, and evaluate |
| Outputs | Job status, logs, test results, coverage reports, findings | Aggregated report, quality gate status, and PR links |
| Common Failures | Build fail, test fail, analyzer crash, missing runtime | Missing artifact, invalid schema, revision mismatch, ingestion fail |
| Resolution | Fix code, tests, build config, or execution environment | Fix paths, artifact transfer, metadata, or platform integration |
| Key Question | Did the tool run successfully and what results did it produce? | Are results complete, matching the revision, and compliant with policy? |

Both stages depend on each other. Aggregation cannot accurately evaluate coverage if the test job failed to produce a report. Conversely, all build jobs passing does not mean the quality gate has passed if findings or metrics have not yet been aggregated.

## 3. Data Flow from Checkout to Quality Gate Result

A reference pipeline can be structured into the following layers:

```mermaid
flowchart TD
    A[Checkout revision and PR metadata] --> B[Build / Compile]
    B --> C[Unit and Integration Tests]
    B --> D[Lint / Type Check]
    B --> E[Static Analysis / Security Scan]
    C --> F[Test result and coverage report]
    D --> G[Lint report]
    E --> H[Findings and analysis report]
    F --> I[Artifact collection]
    G --> I
    H --> I
    I --> J[Validate revision, schema, and completeness]
    J --> K[Normalize and correlate reports]
    K --> L[Publish / Ingest to platform]
    L --> M[Evaluate Quality Gate]
    M --> N[Aggregated status for CI / PR]
```

Build, test, lint, and scan can run in parallel once required dependencies are ready. Reports are then saved as artifacts for the collector or aggregation job to read. If a job fails to produce a mandatory report, the aggregation step must recognize missing data rather than assuming zero findings or 0% coverage.

## 4. Designing Build-Time Execution Checks

### 4.1. Checking Out the Exact Revision

All evidence must tie to the exact same revision. The pipeline must identify:

- Project/repository and root path.
- Actual commit SHA being built.
- Source branch and target branch if it is a PR.
- Merge base or baseline used to identify new code.
- Metadata needed for the analyzer to recognize SCM and PR context.

If tests run on commit `A` while the scanner analyzes commit `B`, coverage reports and findings will not align. Pass the commit SHA throughout the pipeline and store it alongside artifacts.

### 4.2. Build and Tests

Building confirms code can be compiled or packaged under project configuration. Tests exercise behavioral checks. For coverage, the test runner or measurement tool must be configured to instrument code and emit reports in a format the aggregation step can read.

Do not treat a successful build as proof that tests ran. The pipeline must distinguish build jobs, skipped test jobs, test jobs with zero test cases, and failing test jobs. If tests are mandatory, a skipped status or missing report must never silently pass.

### 4.3. Lint, Type Check, and Static Analysis

Formatter checks, linters, type checkers, and static analyzers typically run as separate steps. Some analyzers need bytecode or metadata generated by the build; in that case, the analysis job depends on the build job. Other tools can run directly on source code in parallel with the build.

Record:

- Exit code and logs of each tool.
- Finding reports with rule ID, severity, file path, and location.
- Scanner, analyzer, plugin, and quality profile versions.
- Analyzed source scope and exclusions.
- Commit SHA and branch/PR metadata.

### 4.4. Creating Transferable Artifacts

When jobs run on separate runners or containers, files in one job's workspace may not exist in another's. The pipeline needs a proper artifact or cache mechanism to pass reports into the aggregation stage.

Artifacts should have stable names and paths, appropriate retention periods, and provenance metadata. Avoid using caches to store mandatory reports if cache mechanisms can evict or reuse stale data. Reports must be linked to the run ID or commit SHA to prevent cross-run confusion.

## 5. Designing the Post-Build Aggregation Step

### 5.1. Collecting Results from All Required Jobs

The collector needs to know which jobs are mandatory, which are optional, and which artifacts must appear. For example:

| Source | Artifact or Status to Collect | Mandatory? |
|---|---|---|
| Build | Build status, compiler logs, or package metadata | Depends on project type |
| Unit tests | Test results and coverage report | Per project policy |
| Integration tests | Test results or integration test report | Per inspection scope |
| Linter/type checker | Check results and report if applicable | Per quality policy |
| Static analyzer | Findings and analysis metadata | When static analysis is a required check |
| Security/dependency scan | Findings and scanner status | Per project risk level |

A missing artifact can happen because the job never ran, failed before creating the file, used the wrong path, or encountered a transfer error. The collector must report exactly which source is missing.

### 5.2. Validating Reports

Before ingesting, verify:

- Does the file exist, is it non-empty, and is its format valid?
- Is the report schema or version supported?
- Are the project key and repository accurate?
- Do commit SHA, branch, and PR match the current run?
- Do file paths map properly to the source root?
- Was the report submitted multiple times or from an old run?
- Are tool version and configuration recorded?

If a report belongs to the wrong revision, do not merge it with other reports. If the schema is invalid, raise an actionable ingestion error so the team can fix the exporter or format.

### 5.3. Normalizing and Correlating Data

Tools may use different field names and classifications. The collector or platform needs to normalize severities, categories, file paths, and metadata so dashboards can compare them. When combining data, retain provenance to trace back to the original report.

For example, a coverage report may use paths like `/workspace/app/src/Order.ts`, while the analyzer sees source root `D:\agent\_work\1\s\src`. Without path mapping, the platform may fail to link coverage to the right file or miscalculate new-code coverage.

### 5.4. Publishing and Evaluating the Quality Gate

Once data is validated and normalized, the collector sends it to the platform or updates existing results. If the platform processes asynchronously, the pipeline must wait for the final analysis status via official APIs, webhooks, or supported mechanisms.

The quality gate can evaluate:

- New findings by type and severity.
- Coverage on new code.
- Duplication on new code.
- Configured maintainability or security metrics.
- Completeness of mandatory reports if supported by the platform.

Aggregated results must be tied to the exact commit SHA and reported back to CI/PR. Never use the passed status of an older commit to represent the new HEAD.

## 6. Distinguishing Execution Errors from Aggregation Errors

This distinction is vital when diagnosing pipeline failures.

| Scenario | Stage | Symptom | Resolution |
|---|---|---|---|
| Compiler reports errors | Build execution | Build job fails, no package created | Fix code or build configuration |
| Unit test fails | Build execution | Test report has failing tests or job exits non-zero | Investigate assertions, regressions, and test environment |
| Linter finds violations | Build execution | Linter completes, but rule check fails | Fix code or handle rule per workflow |
| Analyzer fails to start | Build execution | Scanner/analyzer crashes or lacks runtime | Fix version, dependencies, config, or runner |
| Coverage report not generated | Build execution | Test job completes, but artifact is missing | Check test command and coverage configuration |
| Artifact not transferred | Post-build aggregation | File exists in source job, missing in aggregation job | Fix artifact path, dependency, or retention |
| Invalid report schema | Post-build aggregation | Collector rejects format or version | Update exporter/parser compatibility |
| Report commit mismatch | Post-build aggregation | SHA in metadata differs from pipeline revision | Regenerate report on the exact revision |
| Upload/ingestion failed | Post-build aggregation | Scanner fails to send, platform does not receive data | Check permissions, network, endpoint, and service status |
| Quality gate failed | Gate evaluation | Analysis completes, but metrics/findings violate thresholds | Address failing quality conditions |

Do not lump all of these scenarios into "quality failed." One job may fail because code violates a rule; another may fail because infrastructure failed to produce a report. Statuses and messages must pinpoint the exact stage, error source, and next action.

### Distinguishing Three High-Level Outcomes

- **Execution failure:** a build-time tool failed to run or an execution check failed.
- **Aggregation/ingestion failure:** result-generating steps may have finished, but data was not collected, validated, or ingested successfully.
- **Quality gate failure:** data was processed and the gate computed, but one or more quality conditions failed.

Pending or in-progress is an unresolved state, not a pass. Analysis errors must also be distinguished from gate failures because the system cannot confirm reliable results.

## 7. Example Pipeline with Separated Jobs

The YAML snippet below illustrates a declarative job-based pipeline structure. Field names and syntax must be adapted to the specific CI platform:

```yaml
stages:
  - build
  - verify
  - analyze
  - aggregate

build:
  stage: build
  script:
    - ./build-command
  artifacts:
    paths:
      - build/output/

unit_tests:
  stage: verify
  script:
    - ./test-command-with-coverage
  artifacts:
    when: always
    paths:
      - build/test-results/
      - build/reports/coverage.xml

lint:
  stage: verify
  script:
    - ./lint-check-command
  artifacts:
    when: always
    paths:
      - build/reports/lint.json

static_analysis:
  stage: analyze
  needs:
    - build
  script:
    - ./quality-scanner
  artifacts:
    when: always
    paths:
      - build/reports/analysis.json

aggregate_quality:
  stage: aggregate
  needs:
    - unit_tests
    - lint
    - static_analysis
  script:
    - ./collect-validate-and-publish-reports
    - ./wait-for-quality-gate
```

The example shows tests and linting running in parallel; static analysis depends on build if compiled artifacts are needed; aggregation depends on the report-producing jobs. `when: always` expresses collecting diagnostic artifacts even when a job fails, though exact behavior depends on the CI system. The aggregation step must still check job statuses and decide which reports are valid; an artifact existing does not mean the job passed.

If the aggregation step must run to collect diagnostics even when an upstream job fails, use the CI platform's `always` or `finally` mechanism. This step must read both job statuses and reports; after aggregating, the pipeline must still fail if a required check failed or required data is missing. Always-run mechanisms only guarantee collection; they must never bypass quality conditions.

If the scanner uploads reports and awaits the gate itself, part of publishing may be integrated into the scanner. Even then, keep responsibilities clear: running the analyzer produces findings; the collector checks and correlates reports; the gate evaluates conditions.

## 8. Designing Dependencies and Parallel Execution

A pipeline should run independent checks in parallel to reduce wait times without breaking dependency relationships.

Examples:

- Formatters and linters can run in parallel if they do not need build artifacts.
- Unit tests require build outputs or corresponding runtimes.
- Analyzers for compiled languages may require bytecode/class files.
- Integration tests may require databases or auxiliary services.
- Aggregation must wait for all required jobs to complete or explicitly report which data sources are not ready.

Use a dependency graph to express execution conditions. Avoid configuring the aggregation step to start as soon as any single job finishes if it requires reports from all mandatory jobs.

### Collecting Artifacts Even on Job Failure

Some CI systems allow saving artifacts when jobs fail. This is helpful for retrieving test reports or diagnostic logs. However, the aggregation step must distinguish:

- Job passed and report is valid.
- Job failed but produced a partial report.
- Job failed before creating a report.
- Job was skipped or cancelled.

Do not treat a partial report from a failing job as a complete result. It can be included for diagnostics, but its source status must be clearly marked.

## 9. Identifiers, Artifacts, and Data Consistency

For accurate aggregation, each run needs an end-to-end identifier. Combine the CI run ID with project ID, commit SHA, branch, and PR ID.

Recommended metadata:

| Field | Purpose |
|---|---|
| Project/repository ID | Identify codebase |
| Pipeline/run ID | Identify a single CI run |
| Commit SHA | Bind all results to the same revision |
| Source/target branch | Identify PR context |
| PR/MR ID | Link reports to the change under review |
| Tool and version | Know which tool generated the result |
| Report type/schema | Determine parser and ingestion rules |
| Artifact path/checksum | Trace collected files and detect tampering/corruption |
| Timestamp | Know creation and aggregation times |

If a pipeline reruns on the same commit, distinguish whether it is a new run or a retry of the same run. The collector should avoid creating duplicate findings by ingesting the same report multiple times. If using idempotency keys or run identifiers, follow the platform's supported mechanisms.

Artifacts must be protected per organizational policy. Reports may contain internal paths, usernames, test data, or code snippets. Restrict access permissions, retention periods, and log content; never place tokens or secrets into artifacts.

## 10. Managing Errors, Timeouts, and Retries

### Timeouts in Execution Steps

Builds, tests, and analyzers need timeouts suited to project size. On timeout, the pipeline must specify which job was stopped and optionally preserve partial logs/artifacts for diagnosis.

### Timeouts in Aggregation Steps

Quality platforms may process reports asynchronously. The aggregation step must await final status within configured limits. On timeout, the outcome is indeterminate or analysis error per policy—never automatically converted to passed.

### Controlled Retries

- Transient network errors can be retried with limits and backoff.
- Expired tokens or missing permissions require configuration fixes before retrying.
- Malformed report schemas require fixing the exporter or parser rather than resubmitting unchanged data indefinitely.
- Missing artifacts require rerunning the artifact-producing job.
- Quality gate failed is not a transient error to retry; address quality conditions or review configuration through an approved process.

Retries must avoid duplicating data. If an upload was received by the platform but the response was lost, the pipeline should check status via run ID or analysis ID before resending if supported by the API.

## 11. Pipeline Status Decision Policy

A clear pipeline should maintain separate statuses for each layer:

| Layer | Example Statuses | Meaning |
|---|---|---|
| Build/test/lint/scan | Passed / Failed / Skipped / Canceled | Whether execution tools ran and passed |
| Artifact collection | Complete / Missing / Invalid | Whether reports were fully collected and valid |
| Ingestion/analysis | Pending / Completed / Error | Whether the platform finished processing |
| Quality gate | Passed / Failed / Not computed | Whether quality conditions were met |
| Overall pipeline | Success / Failed / Unresolved | Final decision per required-check policy |

Principles:

- If a required job fails, the pipeline must reflect failure per policy.
- If a required report is missing or malformed, it must not be treated as having zero findings.
- Pending, skipped, canceled, or not computed must never automatically count as pass.
- Quality gate is computed only after mandatory data has been processed.
- Gate passed does not replace build, test, review, or other required checks.
- If an organization permits fail-open in emergencies, it requires an approver, reason, scope, expiration, and follow-up plan.

## 12. Diagnostic Examples for Easily Confused Scenarios

### Scenario A: Tests Pass, Coverage Missing

The unit test job has a pass status. Yet the dashboard shows no coverage. The team should check in order:

1. Did the test command enable instrumentation or coverage collection?
2. Was the report file generated at the expected path?
3. Was the artifact saved and passed to the aggregation job?
4. Did the scanner declare the right path and format?
5. Do file paths in the report match the source root?
6. Does the report belong to the exact commit SHA?

This may be a report-generation or aggregation error, not necessarily a test failure. The pipeline should display tests passed alongside coverage report missing so the team knows exactly what to fix.

### Scenario B: Analyzer Passes, Quality Gate Failed

The scanner and analyzer ran cleanly, reports were ingested, and the platform computed the gate. The gate returned failed due to a new vulnerability or coverage below threshold. This is a failed quality outcome, not an analysis error.

The team should inspect the failing gate condition, verify findings/metrics, and fix code or tests. There is no need to rerun the scanner repeatedly on the same revision if data and configs haven't changed; create a new revision after fixing and re-analyze.

## 13. Pipeline Design Checklist

- [ ] Build-time execution jobs are clearly separated from post-build collection and aggregation steps.
- [ ] Checkout, build, tests, and scanner operate on the exact same commit SHA.
- [ ] Source branch, target branch, and baseline are passed accurately during PR analysis.
- [ ] Dependencies between build, test, scan, and aggregation are explicitly declared.
- [ ] Independent jobs can run in parallel without losing artifacts.
- [ ] Reports have stable paths, supported formats, and provenance metadata.
- [ ] Artifacts are transferred across jobs/runners with appropriate retention.
- [ ] Collector validates schema, project, revision, paths, and completeness.
- [ ] Missing reports are distinguished from valid reports with zero findings/coverage.
- [ ] Asynchronous ingestion includes wait mechanisms, timeouts, and bounded retries.
- [ ] Execution failures, aggregation failures, and quality gate failures have distinct messages.
- [ ] Pending, skipped, canceled, or not computed statuses are never treated as passed.
- [ ] Quality gate is computed on data belonging to the exact revision.
- [ ] Logs and artifacts do not leak tokens, secrets, or sensitive data.
- [ ] Pipeline links to reports and diagnostic info for reviewers to act on.

## Conclusion

Build-time execution checks generate evidence by compiling, running tests, linting, scanning, and measuring coverage on a specific revision. Post-build aggregation collects, validates, normalizes, and links those reports to the project, commit, branch, and PR, then publishes results and evaluates the quality gate. Separating these two responsibilities helps pipelines distinguish code defects from artifact/ingestion errors and unmet gate outcomes—while enabling parallel execution, data traceability, and accurate incident troubleshooting. When all reports belong to the same revision and missing data is surfaced clearly, the quality gate becomes a trustworthy part of the commit, PR, and CI workflow.
