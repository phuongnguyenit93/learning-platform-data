# Advancing Steps Only When Required Evidence Has Been Produced

Within the **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS** module, teams integrate code quality evaluation into commits, pull requests (PRs), and CI using rules, quality profiles, quality gates, alongside coverage, duplication, and complexity metrics. A trustworthy inspection pipeline must substantiate every conclusion with data from that exact run. Accordingly, the pipeline must advance steps based on produced and verified evidence—not merely because a command or job returned a successful exit code.

For instance, a test job may finish cleanly without producing a coverage report. A scanner may submit an analysis request successfully while the server is still processing. A report file may exist yet be empty, malformed, or belong to a previous commit. If the pipeline proceeds to evaluate the quality gate anyway, it could return Passed even though critical conditions were never actually checked.

Evidence-driven design requires each step to specify inputs, outputs, validity conditions, and states when data is missing. Artifacts must bind to the project, branch, commit, and measurement scope. The next step executes only once mandatory evidence is present, verified, and in the required state. This lesson explains how to design step chains, manage artifacts, synchronize asynchronous analysis, handle errors, and feed traceable results into PR decisions.

## 1. What Is Evidence in an Inspection Pipeline?

Evidence is verifiable data or output demonstrating that a condition was executed and a conclusion was generated against the proper scope. Evidence is more than a log line saying a command ran. It must carry enough detail for others to verify the outcome, data provenance, and linkage to the revision under evaluation.

Common examples of evidence:

- Build artifacts proving code was compiled or packaged successfully.
- Test results proving the test suite ran and recorded outcomes.
- Coverage reports proving the measurement tool captured execution data.
- Static analysis reports proving the scanner analyzed the source scope and generated findings.
- Dependency or security scan reports recording checks on dependencies, secrets, or configurations.
- Analysis task status proving the analysis server finished processing submitted data.
- Quality gate results proving conditions were evaluated against metrics from the corresponding analysis.
- PR check statuses binding the final decision to a specific commit or head revision.

Good evidence should answer at least: where did the data come from, which revision does it belong to, what scope does it cover, which tool and version generated it, what is its completion state, and which step consumed it.

### 1.1. Logs Do Not Replace Artifacts

Logs are helpful for investigating how a job executed, but they are generally not structured enough to serve as evidence for the next step.

For example, a log line saying "Tests passed" does not tell you:

- How many tests were discovered and executed?
- Were any tests skipped or excluded?
- Were results exported to a machine-readable file?
- Was a coverage report generated?
- Which commit does the report belong to?
- Were any mandatory test suites left unexecuted?

Similarly, a line reading "Analysis submitted" only proves the scanner uploaded data or created a task. It does not prove server-side analysis has completed.

Pipelines should use exit codes to determine command execution status, artifacts and metadata to verify output evidence, and analysis status to confirm final results.

### 1.2. Separating Execution, Evidence, and Decision

Three layers of information should be kept distinct:

| Layer | Question | Example |
|---|---|---|
| Execution | Did the job or command run and finish properly? | Test command exit code 0 |
| Evidence | Do mandatory outputs exist, pass validation, and match the revision? | Test report and coverage report generated from current commit |
| Decision | Do the results comply with policy? | Quality gate Passed or Failed |

A job can execute cleanly without producing required evidence. Evidence can be valid yet fail to meet thresholds. A decision should only be made after verifying both execution and evidence.

## 2. Principles of Evidence-Driven Pipeline Design

### 2.1. Every Step Must Have an Input and Output Contract

Before adding a job to the pipeline, specify:

- Which artifacts or metadata does it need?
- What evidence does it produce?
- What criteria indicate valid output?
- Which downstream step consumes the output?
- What state does the pipeline transition to if the output is missing or invalid?
- How long are artifacts retained and who can access them?

For example, a test step might require source checked out at the exact commit, installed dependencies, and a valid test configuration. Outputs include test reports, coverage reports, and revision metadata. The subsequent scanner step must receive the exact reports and source from the same revision.

### 2.2. Evidence Must Bind to the Exact Revision

A pipeline is reliable only when all results link to the same code version or a clearly defined revision relationship.

Information to attach with artifacts:

- Project or repository key.
- Branch or pull request identifier.
- Commit SHA.
- Base or target revision when evaluating PRs.
- Build ID or pipeline run ID.
- Analysis ID or task ID if applicable.
- Start and completion timestamps.
- Tool and tool version.
- Source scope, test scope, and exclusions.

If a coverage report belongs to commit A while the scanner analyzes commit B, ingesting the report can yield incorrect results or be rejected by the platform. Do not rely solely on filenames or paths to assume two artifacts share the same revision.

### 2.3. Downstream Steps Must Consume Verified Evidence

Do not advance to the quality gate solely because the scanner step returned success. First verify:

1. The scanner analyzed the right project and revision.
2. The analysis task completed.
3. Metric results were published.
4. Coverage or mandatory reports were ingested.
5. Data scope and status comply with policy.
6. The quality gate result belongs to the exact completed analysis.

If any mandatory condition is missing, the pipeline must stay pending, report a data error, or require a rerun per policy.

### 2.4. Do Not Turn Missing Evidence into a Positive Result

A missing test report does not mean zero test failures. A missing coverage report does not mean 0% coverage or that thresholds passed. A scanner failing to run does not mean zero issues. An N/A metric also differs from a measured metric equal to 0.

The pipeline must maintain distinct states:

- **Measured:** measurement completed and holds a value.
- **Missing:** evidence was not created or cannot be accessed.
- **Invalid:** artifact exists, but has the wrong format, is inconsistent, or is unusable.
- **Pending:** processing step has not finished.
- **Not applicable:** metric is meaningless for the verified scope.
- **Failed:** execution or control condition failed.

Never automatically convert Missing or Invalid into Passed.

## 3. Evidence Chain in an Inspection Pipeline

A pipeline typically comprises multiple dependent steps. It can be organized into stages:

1. Identify revision and scope.
2. Build and prepare the environment.
3. Run tests and generate reports.
4. Validate artifact integrity.
5. Run scanner and ingest data.
6. Await analysis completion.
7. Read metrics and quality gate.
8. Publish status to PR or branch.
9. Archive evidence for traceability.

~~~mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Resolve project, branch, commit, and baseline"]
    B --> C["Checkout source and prepare dependencies"]
    C --> D["Build"]
    D --> E["Run tests"]
    E --> F["Test report and coverage report"]
    F --> G["Validate artifact and revision"]
    G --> H["Static analysis / security scan"]
    H --> I["Submit analysis task"]
    I --> J["Wait for analysis completion"]
    J --> K["Validate metrics and analysis identity"]
    K --> L["Evaluate Quality Gate"]
    L --> M["Publish PR status"]
    M --> N["Archive evidence and metadata"]
~~~

The diagram illustrates the fundamental dependency flow. Certain scanners can run in parallel with tests or security scans, provided the final aggregation step waits for all mandatory evidence. Avoid forcing independent jobs into serial execution; what matters is that the consuming step waits for complete outputs.

### 3.1. Resolving Revision and Baseline Before Running

At the start of the pipeline, record:

- Commit being built.
- PR source branch and target branch.
- Merge base or baseline used by tools.
- Project key.
- PR identifier.
- Source and test directories.
- Exclusion and quality profile configurations.

This information must flow across all jobs. If each job independently infers the branch or commit, results may diverge.

### 3.2. Build Must Produce Clear Inputs

The build may output binaries, packages, or artifacts used for testing and scanning. Clarify whether downstream steps need source code, binaries, a dependency graph, or build metadata.

If the scanner requires build context for accurate analysis, the pipeline must supply appropriate build outputs. If the build fails, dependent steps must not continue as if source outputs were ready.

### 3.3. Tests Must Produce Readable Reports

A test job should emit at least the reports required by policy:

- Test execution report.
- Coverage report if coverage is a mandatory metric.
- Test suite metadata or summary.
- Logs for troubleshooting failures.

Saving only test runner stdout may be insufficient for aggregation systems. Use formats supported by the scanner or CI system and verify file paths after the job concludes.

### 3.4. Scanner and Analysis Server Can Be Two Separate Steps

Many analysis systems operate asynchronously:

- Scanner reads source and reports.
- Scanner uploads data to the server.
- Server creates a task or analysis ID.
- Server processes data in the background.
- Server publishes metrics and quality gate.

Therefore, the scanner finishing upload cleanly does not mean analysis is complete. The pipeline must use the task ID or wait mechanism provided by the platform, then verify the final status before reading the gate.

## 4. Validating Artifacts Before Advancing Steps

An artifact existing does not guarantee it is valid. An artifact validation step must verify both presence and minimum contract compliance.

### 4.1. Existence Checks

Confirm required files sit at expected paths, were not written to ephemeral deleted directories, and were published as artifacts if downstream jobs run on separate machines or containers.

Distinguish these cases:

- File does not exist.
- File exists but has zero byte size.
- File is unreadable due to permissions.
- File was generated at a different path.
- Artifact was not downloaded in the downstream job.
- Artifact came from a different pipeline run.

### 4.2. Format and Content Checks

Depending on format, verify:

- XML or JSON parses cleanly.
- Report contains required structure and fields.
- Test report contains test cases or a valid summary.
- Coverage report includes file/source mappings and measured data.
- Report does not merely contain an error message or empty state.
- Project, branch, or revision metadata matches the pipeline.

A syntactically valid XML file can still contain zero test cases if test discovery failed. Therefore, check both structure and minimum domain conditions.

### 4.3. Checking Denominators and Metric Scope

For coverage, inspect the count of eligible lines or elements. If the denominator is zero, the percentage cannot automatically be treated as 0% or 100%. If there is no report, the state is Missing. If the scope contains no executable code, it may be marked N/A per policy.

For duplication, inspect source scope and eligible lines. For complexity, inspect the granularity at which metrics are computed. Numbers are meaningful only when scope and definitions remain stable.

### 4.4. Checking Revision and Artifact Provenance

A manifest or metadata file can record provenance details:

~~~yaml
evidence:
  pipeline_run_id: "ci-4821"
  project: "checkout-service"
  branch: "feature/refund"
  commit_sha: "a81f2c7"
  target_branch: "main"
  artifacts:
    test_report:
      path: "reports/tests.xml"
      state: "valid"
    coverage_report:
      path: "reports/coverage.xml"
      state: "valid"
  analysis:
    task_id: "analysis-913"
    state: "completed"
~~~

This is a conceptual example, not a mandatory schema. Real systems may store metadata in artifact manifests, CI variables, databases, or APIs. Do not place secrets or tokens inside manifests.

## 5. Step Transition Conditions Must Be Explicitly Defined

A pipeline is understandable when every transition has explicit conditions. Avoid configuring a step to depend solely on the upstream job's exit code 0 if required outputs might still be absent.

Example:

| Current Step | Required Evidence | Transition Condition |
|---|---|---|
| Build | Build result and artifacts if needed | Build succeeded, artifacts valid |
| Test | Test report | Required test suites ran, results recorded |
| Coverage | Coverage report | Report exists, parseable, matches revision and scope |
| Scanner | Analysis task ID | Scanner submitted data and task ID is valid |
| Analysis wait | Analysis status | Server reports completion or final error status |
| Metric validation | Metrics and scope metadata | Required metrics have valid status and scope |
| Quality Gate | Gate result | Gate evaluated on current analysis |
| PR status | Aggregated result | Final decision established per policy |

### 5.1. AND and OR Conditions

A gate may require multiple pieces of evidence simultaneously. For instance, to evaluate the quality gate, a team might require build succeeded **and** valid test report **and** analysis completed.

Some optional checks may use OR logic, such as accepting coverage from either of two compatible test runners. When using OR, ensure only one source is selected deterministically and that a mandatory suite is never accidentally bypassed.

### 5.2. Distinguishing Mandatory and Optional Conditions

Each artifact should be classified:

- **Required:** if missing, no decision can be reached.
- **Optional:** if missing, does not block evaluating other conditions.
- **Conditional:** required when a specific condition or project type applies.
- **Not applicable:** exempted per policy with documented reason and scope.

For example, coverage may be mandatory for backend services but not applicable to a documentation-only repository. Do not let individual pipelines skip arbitrarily; configure by project type or owned quality profile.

### 5.3. Never Evaluate the Gate Before Final Data Is Ready

If analysis is Pending, metrics may be incomplete. If the quality gate API returns data from a prior analysis, the pipeline must verify the analysis ID before consuming it.

Advance to the final decision only when:
- Analysis status is a terminal completion state per platform contract.
- Project and revision match.
- Required metrics are published.
- Gate result belongs to the exact analysis ID.
- No open report-ingestion or processing errors exist.

## 6. Managing States: Passed, Failed, Pending, Missing, and Error

The pipeline needs a clear state model so readers can distinguish source code defects from data errors and infrastructure failures.

| Status | Meaning | Next Action |
|---|---|---|
| Passed | Evidence complete, conditions evaluated and met | Allow step transition per policy |
| Failed | Evidence valid but conditions unmet, or mandatory job failed | Display root cause and require fixes |
| Pending | Asynchronous work not yet completed | Wait or continue bounded polling |
| Missing | Mandatory artifact or metric not produced or inaccessible | Investigate generation, publish, or artifact transfer |
| Invalid | Artifact exists but malformed, wrong revision, or insufficient data | Fix data source and rerun |
| Error | Infrastructure, scanner, or server error prevented evaluation | Controlled retry or escalate for investigation |
| Not applicable | Condition does not apply per verified policy | Record reason and continue per rules |

### 6.1. Failed Differs from Missing

If a valid coverage report shows 45% coverage against an 80% gate requirement, that is Failed. If no coverage report exists, that is Missing. The two require different actions: one requires adding tests; the other requires restoring report generation or ingestion.

### 6.2. Error Differs from Failed

A scanner failing to reach the server is an Error. A scanner completing and finding a gate-violating vulnerability is Failed. Never report an infrastructure failure as a code quality failure.

### 6.3. Pending Is Not Passed

An in-progress analysis must never be treated as Passed. The pipeline must wait for a terminal status or time out into Error/Pending per policy. Never substitute stale gate results for missing current results.

### 6.4. Not Applicable Must Be Verified

N/A is valid only when the metric genuinely does not apply to the scope. If a report is missing or the scanner errored, you may not assign N/A to move forward. Metadata or policy must confirm why it is non-applicable.

## 7. Synchronizing with Asynchronous Analysis

Some platforms accept submissions quickly while server-side processing takes additional time. The pipeline needs a bounded waiting mechanism and exact task tracking.

General workflow:

1. Submit analysis data.
2. Receive analysis task ID.
3. Store task ID alongside pipeline run, project, and commit.
4. Query task status via platform-supported API or callback mechanism.
5. While Pending, sleep for a bounded interval and re-check.
6. When Completed, read metrics and gate for that exact task.
7. If Failed or Error, log the reason clearly and terminate per policy.
8. On timeout, report indeterminate final state; never fall back to stale data.

### 7.1. Polling Must Be Bounded

Never poll infinitely or hammer the API continuously. Define:

- Maximum timeout.
- Wait interval between checks.
- Retry limit or backoff strategy.
- Rate-limit handling.
- Stop conditions when the task fails.
- Where the task ID is stored for ongoing investigation.

Status names and APIs vary across platforms. Use official tool-provided mechanisms instead of guessing completion from job runtime.

### 7.2. Avoiding Race Conditions Between Artifacts and Analysis

One job may publish reports while the scanner job starts before artifacts are ready, or the scanner submits a task before coverage reports are imported. To prevent race conditions:

- Declare explicit inter-job dependencies.
- Publish artifacts before consuming jobs start.
- Verify files after downloading.
- Do not rely on local workspace paths when downstream jobs run on separate runners.
- Use the analysis ID to identify exact results.
- Never read gate status before analysis finishes.

### 7.3. Retries Must Not Mix Analysis Runs

If a job retries, it may generate a new pipeline run or analysis ID. Do not combine reports from the first attempt with scanner results from the retry unless proven to belong to the exact same commit and scope.

Each attempt should carry an explicit identifier. When retrying a step, identify which artifacts are safe to reuse and which must be regenerated.

## 8. Designing Traceable Artifacts and Metadata

Artifacts should use stable names and layouts, though filenames are not unique identifiers. Metadata must bind artifacts to the pipeline run and revision.

Illustrative layout:

~~~text
artifacts/
  build/
    build-manifest.json
  tests/
    junit.xml
    test-summary.json
  coverage/
    coverage.xml
    coverage-summary.json
  security/
    sast-report.json
    dependency-report.json
  analysis/
    analysis-task.json
    quality-gate.json
  evidence/
    manifest.json
~~~

### 8.1. Evidence Manifest

The manifest can list:

- Mandatory and optional artifacts.
- Paths and checksums.
- File sizes or creation timestamps.
- Project, commit, and pipeline run.
- Producing tool and version.
- Validation status.
- Analysis ID if relevant.

Checksums detect post-creation artifact tampering or corruption. Not every field must live in one file if the CI platform already provides trustworthy metadata; what matters is retrievability and cross-checking.

### 8.2. Artifacts Across Jobs and Runners

In multi-job or multi-runner CI, local filesystems are usually not shared. Producing jobs must publish artifacts; consuming jobs must download the exact artifacts tied to the run or dependency.

Avoid:
- Reading workspace files that do not exist on another runner.
- Downloading the latest branch artifact instead of the current pipeline's artifact.
- Using wildcards that accidentally pick up old reports.
- Overwriting artifacts from retries or other jobs.
- Passing oversized data via environment variables.

### 8.3. Protecting Sensitive Content

Security reports, logs, and artifacts can contain internal paths, package names, code snippets, or sensitive data. Control access permissions, retention, and artifact sharing. Never include tokens, passwords, or secrets in manifests or logs.

## 9. Running in Parallel While Preserving Evidence Order

Pipelines do not need to be purely serial. Independent steps can execute in parallel to reduce feedback latency.

For example, once source and dependencies are ready:
- Unit tests can run in parallel with linting.
- Dependency scans can run in parallel with static analysis if they do not depend on each other's outputs.
- Coverage import runs only after the coverage report is created.
- Aggregated quality gate runs only after all mandatory analyses finish.

~~~mermaid
flowchart TD
    A["Checkout exact commit"] --> B["Build"]
    B --> C["Unit tests"]
    B --> D["Lint / format check"]
    B --> E["SAST"]
    B --> F["Dependency scan"]
    C --> G["Test report"]
    C --> H["Coverage report"]
    D --> I["Lint evidence"]
    E --> J["Security evidence"]
    F --> K["Dependency evidence"]
    G --> L["Validate required evidence"]
    H --> L
    I --> L
    J --> L
    K --> L
    L --> M["Analysis completion"]
    M --> N["Quality Gate"]
    N --> O["PR decision"]
~~~

The prerequisite is that the aggregation step knows every mandatory job. If an optional job fails, policy must state whether execution can proceed. If a mandatory security job lacks results, the pipeline must not be marked complete merely because other jobs Passed.

### 9.1. Dependency Graphs Over Assumed Ordering

Declaring explicit dependencies informs the system which jobs must wait for others. Relying solely on declaration order in a pipeline file may not guarantee downstream jobs receive upstream artifacts or data.

### 9.2. Conditional Status Aggregation

An aggregation step should inspect each piece of evidence and apply policy:

- All required evidence valid and gate Passed → overall Passed.
- Required evidence valid but gate Failed → overall Failed.
- Required evidence Pending → overall Pending.
- Required evidence Missing or Invalid → overall cannot be Passed; report Missing/Invalid.
- An optional job has no result → handle per defined optional policy.
- N/A is accepted only with documented justification and valid applicability rules.

Never use a simple logical OR across jobs to compute overall status. One passing job cannot compensate for an unexecuted mandatory control.

## 10. Quality Gate Is the Final Decision Step, Not Data Collection

The quality gate evaluates quality conditions against analysis results. It must execute after metrics have been generated and verified.

Conditions may include:

- Zero new issues at specified severity levels.
- New Code coverage meets threshold.
- Duplication on New Code does not exceed limits.
- Complexity of new code units does not violate configured rules.
- Zero unresolved new vulnerabilities or secret exposures.
- Mandatory data is present and analysis completed.

### 10.1. Gate Must Know Data State

A minimum 80% coverage condition must distinguish:

| Data | Condition Result |
|---|---|
| Measured 86% | Met |
| Measured 65% | Unmet |
| Measured 0% with valid denominator | Unmet |
| Missing | Cannot evaluate |
| Invalid | Cannot evaluate |
| Pending | Awaiting results |
| Verified N/A | Apply N/A policy |

The gate should not interpret Missing as 0 or Passed. Establish clear policies for waiting, fail-closed handling, or conditional exceptions.

### 10.2. Separating Quality Gate from Pipeline Infrastructure Status

Two separate outcomes may exist:

- **Pipeline execution status:** did build, tests, scanner, and integration steps run cleanly?
- **Quality decision:** does the code satisfy quality policy?

A pipeline can execute cleanly yet fail the quality gate because issues were detected. Conversely, the quality gate may remain unevaluated due to scanner or server errors even when source code has no evidence of violations.

Dashboards and PRs should display both outcomes separately so developers know whether to fix code or investigate infrastructure.

### 10.3. Illustrative Evaluation Logic

~~~text
if required_evidence_missing:
    result = MISSING
else if required_evidence_invalid:
    result = INVALID
else if analysis_pending:
    result = PENDING
else if analysis_failed:
    result = ERROR
else if quality_gate_failed:
    result = FAILED
else:
    result = PASSED
~~~

This is an illustrative priority order. Real systems must define precedence when multiple errors occur simultaneously—such as when the scanner errors and fails to produce a report. The key rule is never emitting Passed before mandatory evidence is present.

## 11. Cause-Based Error Handling and Retries

When a pipeline cannot advance, messages must pinpoint which evidence is missing or invalid and where to investigate.

### 11.1. Build Failure

If the build fails and tests depend on build outputs, downstream steps must not be treated as having valid inputs. Retain build logs, commit, and environment details for reproduction.

### 11.2. Test Failure

A valid test report showing failing tests is evidence of unmet quality. Never delete reports or skip the job just to let the pipeline continue. If the failure is flaky or infrastructure-related, classify it and apply a dedicated retry process.

### 11.3. Tests Passed but Report Missing

The test runner might not have export enabled, report paths might be misconfigured, or the artifact publish job did not run. The pipeline should report Missing/Invalid report and retry report generation only after identifying the cause.

### 11.4. Scanner Failed to Submit Data

If the scanner hits authentication, network, or project configuration errors, that is an Error. Never interpret it as zero issues. Save logs and error codes, then perform bounded retries if the cause could be transient.

### 11.5. Analysis Task Hung or Timed Out

If the server has not returned a terminal status, the pipeline must not grab stale metrics. It may wait further up to policy timeout, then report Pending/Timeout for investigation. Do not infinitely spawn new tasks, which overloads the server and obscures traceability.

### 11.6. Artifact Revision Mismatch

If a report belongs to a different commit, mark it Invalid and regenerate on the exact revision. Never alter metadata to pretend a report belongs to the current commit.

### 11.7. Quick Troubleshooting Table

| Symptom | Possible Cause | Evidence to Check |
|---|---|---|
| Test job Passed but coverage Missing | Export disabled or misconfigured publish | Test logs, file paths, artifact list |
| Abnormally 0% coverage | Tests did not execute code, wrong scope, or empty report | Numerator, denominator, source mapping |
| Scanner succeeded but gate is stale | Did not wait for analysis or used wrong task ID | Task ID, analysis status, commit SHA |
| PR Passed despite unexecuted security scan | Job marked optional or broken aggregation logic | Dependency graph, required checks |
| Metrics vary across retries | Artifacts from different runs mixed | Pipeline run ID, artifact provenance |
| New Code scope unexpectedly huge | Wrong baseline or SCM history | Merge base, target branch, diff |
| No quality gate result | Server incomplete or import failed | Server task logs, report import status |

## 12. Ensuring Pipeline Reproducibility and Auditability

A quality gate decision must have enough data to be reproduced or at least explained retrospectively.

Store or reference:

- Commit SHA and PR metadata.
- Pipeline run ID.
- Build/test/scan tool versions.
- Quality profile and quality gate configuration versions if applicable.
- Baseline and New Code definition.
- Source scope and exclusions.
- Test reports, coverage reports, and security reports.
- Analysis task ID and final status.
- Metrics and gate result.
- Applied exceptions or accepted risks.
- Timestamps and executing service/account identities.

It is unnecessary to keep every artifact forever. Retention policies should match investigation, audit, and storage needs. However, key PR results require enough retention to trace issues post-merge.

### 12.1. Never Overwrite Evidence Between Runs

Each pipeline run needs a unique identifier. Artifacts should tie to the run ID or commit SHA and never be overwritten by a rerun job.

If a retry creates new artifacts, record which artifact was selected as the final result. This prevents an artifact from an earlier attempt from being picked by mistake.

### 12.2. Managing Quality Profile and Gate Changes

If the quality profile or gate changes, results between two analyses can differ even when source code is unchanged. Record the configuration or policy version applied to each analysis.

If the platform lacks full versioning, store a configuration snapshot or link to the PR that changed the policy. Never store credentials or tokens in snapshots.

### 12.3. Reruns and Consistency

When rerunning a pipeline on the same commit, outcomes should be equivalent if tool versions, configurations, dependencies, and external data remain constant. If results differ, investigate:

- Unpinned dependencies.
- Updated scanner rule databases.
- Quality profile changes.
- Baseline shifts.
- External services returning different responses.
- Non-deterministic or time-dependent tests.

Perfect reproducibility is not always absolute, but mutable factors must be recorded.

## 13. End-to-End Example: PR Adding a Refund Flow

A PR adds a refund flow to the checkout service. Quality policy requires build, unit tests, coverage report, static analysis, and security scan to complete before merging.

### 13.1. Required Evidence

| Step | Evidence | Example Status |
|---|---|---|
| Checkout | Commit SHA and target branch | Valid |
| Build | Build result and binary | Passed |
| Unit tests | Test report with required suites | Passed |
| Coverage | Coverage report matching commit | Valid, measured 84% |
| Static analysis | Analysis task ID and final status | Completed |
| Security scan | Security report matching commit | Completed |
| Quality Gate | Gate result tied to current analysis | Passed |

The aggregated status becomes Passed only after all mandatory evidence is valid and the quality gate passes.

### 13.2. Case: Tests Passed but Coverage Report Missing

Build and unit tests both Passed, but no coverage file was produced. The pipeline must report Missing coverage evidence. The developer or operator checks test runner config, report paths, and artifact publishing.

Coverage cannot be assumed to be 0%, nor can the quality gate pass if coverage is a mandatory condition.

### 13.3. Case: Scanner Submitted Successfully but Analysis Pending

The scanner submits data cleanly and returns a task ID. The server is still processing. The pipeline stays Pending and waits up to the configured timeout. Once the server reports Completed, the pipeline reads metrics and the quality gate.

On timeout, the outcome remains unresolved. Never use the gate of a prior commit or stale analysis.

### 13.4. Case: Gate Failed with Valid Evidence

A valid coverage report shows New Code coverage at 68%, while policy requires 80%. Static analysis and security scan both finished. This is a quality gate Failed outcome, not a pipeline error.

The PR displays the unmet coverage condition and links to the report. The developer adds tests for the untested refund branch, reruns the pipeline on the new commit, and verifies the gate.

### 13.5. Case: Security Scan Errored

Build, tests, and coverage Passed, but the security scanner could not reach its service. Because the security scan is required evidence, the overall result cannot be Passed. The pipeline displays Error for the security scan while preserving existing results for investigation. After restoring the scanner, rerun the scan on the exact revision and re-evaluate the gate.

## 14. Designing Notifications and PR Experience

Pipeline results should help developers understand what has been proven, what is missing, and what comes next.

A clear notification should include:

- Check or control name.
- Status.
- Project, branch, and commit.
- Relevant artifact or analysis ID.
- Metrics and thresholds if the gate failed.
- Reason for Missing, Invalid, Pending, or Error.
- Links to logs or reports.
- Actionable next steps.

Example:

| Check | Status | Message |
|---|---|---|
| Build | Passed | Build artifact generated from current commit |
| Unit tests | Passed | Test report valid, zero required tests skipped |
| Coverage | Missing | Coverage report not found in this run's artifacts |
| Static analysis | Pending | Analysis task is currently processing |
| Quality Gate | Not evaluated | Waiting for coverage and analysis completion |

Avoid generic messages like "Quality check failed" when the actual cause is a missing report. Users need to know whether to fix code, fix the pipeline, or wait for the system.

### 14.1. Never Create a False Sense of Passed When Checks Haven't Run

PR status should distinguish:

- Required check Passed.
- Required check Failed.
- Required check Pending.
- Required check Error.
- Required check Skipped per policy.
- Required check Verified Not applicable.

If the CI platform allows skipping jobs, ensure required jobs cannot be silently skipped due to branch conditions or misconfigured workflows.

## 15. Anti-Patterns in Pipeline Design

1. **Relying solely on exit codes:** ignoring whether artifacts were produced and valid.
2. **Using logs as evidence:** forcing downstream steps to parse log strings instead of structured reports.
3. **Unbound artifacts:** allowing reports from another revision to be consumed by mistake.
4. **Not waiting for the analysis server:** reading the gate before final metrics are published.
5. **Reusing prior run results:** producing a false Passed for the current run.
6. **Treating Missing as 0 or N/A:** masking generation or ingestion failures.
7. **Making required jobs optional:** letting pipelines turn green while mandatory controls haven't run.
8. **Infinite retries:** creating load, spawning duplicate analysis tasks, and hindering traceability.
9. **Overwriting artifacts:** losing prior run evidence or mixing data.
10. **Running all jobs serially:** lengthening feedback loops even when steps are independent.
11. **Not checking source scope:** letting scanners inspect the wrong directory or omit code.
12. **Not recording policy versions:** failing to explain why the same commit yields different results.
13. **Conflating gate fail with infrastructure error:** leaving developers unsure whether to fix code or infrastructure.
14. **Neglecting retention and access controls:** risking lost artifacts or exposure of sensitive data.

## 16. Evidence-Driven Pipeline Design Checklist

Before putting an inspection pipeline into production, verify:

- [ ] Every step has explicit inputs, outputs, and transition conditions.
- [ ] Commit SHA, branch, PR, and baseline are resolved upfront.
- [ ] Every artifact binds to the corresponding project and pipeline run.
- [ ] Build outputs are created and published if needed downstream.
- [ ] Test reports are generated and parseable.
- [ ] Coverage reports are generated whenever coverage is a required metric.
- [ ] Artifacts are validated for existence, format, content, and revision.
- [ ] Source scope, exclusions, and New Code definition are recorded.
- [ ] Scanner task IDs are stored and distinguished across runs.
- [ ] Pipeline waits for the analysis server to finish before reading metrics.
- [ ] Required metrics hold either a measured value or a valid N/A status.
- [ ] Missing, Invalid, Pending, Failed, and Error are handled distinctly.
- [ ] Quality gate result belongs to the exact analysis and commit.
- [ ] Required checks cannot be silently skipped.
- [ ] Independent jobs can run in parallel while aggregation waits for complete evidence.
- [ ] Retries are bounded and never mix artifacts across runs.
- [ ] PR displays root causes and actionable next steps.
- [ ] Artifacts, logs, and metadata have appropriate retention and access controls.
- [ ] Quality profile, gate, and baseline carry version trails.
- [ ] Decisions can be investigated retrospectively after pipeline completion.

## Conclusion

A trustworthy inspection pipeline must advance steps based on evidence that has been generated, verified, and tied to the exact project, commit, branch, and scope. Exit codes only describe execution status; artifacts, metadata, and analysis statuses prove whether required data is genuinely ready. Builds, tests, coverage, scanners, and quality gates require input/output contracts, distinct Missing, Invalid, Pending, Failed, and Error states, along with bounded wait and retry mechanisms. By designing explicit dependencies, letting independent steps run in parallel, recording provenance, and publishing separate statuses for the pipeline and the quality gate, teams can make traceable PR decisions and avoid false Passed results caused by missing data.
