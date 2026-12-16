# Processing Flow from Source Code to Findings, Metrics, and Gate Status

Continuous inspection is a system made up of multiple cooperating components. Source code is managed in a version control system; CI receives commit or pull request events; the runner prepares the environment, builds, and runs tests; the scanner collects code and reports; the analysis server applies rules and quality profiles; results are stored as issues and metrics; and finally, the quality gate evaluates the change and returns status to the pull request.

Understanding this architecture helps teams know which components data passes through, where results are generated, and why a pull request might have running CI without a quality gate verdict yet. When errors occur, teams can also identify the right boundary to investigate: checkout, build, coverage reporting, analysis, result processing, or status integration.

## 1. Architecture Goals and Boundaries

A continuous inspection architecture must turn a specific source code revision into traceable quality results usable in integration decisions. Every result must tie back to the right project, branch, pull request, and commit. If coverage data belongs to an earlier commit, the scanner uses a different profile than agreed, or status is posted to the wrong pull request, the system can make wrong decisions even though every individual component reports success.

A typical architecture has five core responsibilities:

1. **Ingest changes:** receive commits, pushes, or pull requests from the source control management system.
2. **Produce evidence:** build, run tests, generate coverage reports, and prepare the workspace for the revision under inspection.
3. **Analyze:** identify source/test scopes, apply rules in the quality profile, detect issues, and compute metrics.
4. **Evaluate policy:** apply the quality gate to analysis results, especially new code quality.
5. **Feedback and traceability:** store results, display reports, update check status on pull requests, and retain data for trend tracking.

Components may live within a single product or be provided across multiple services. Some analysis tools run directly inside the CI runner; others send reports to a centralized processing server. Despite implementation differences, logical data flows and responsibilities remain similar.

## 2. System Components

| Component | Responsibility | Key Input or Output Data |
| --- | --- | --- |
| Repository and SCM system | Stores code history, branches, commits, and pull requests; emits events on changes. | Commit SHA, base branch, pull request ID, diff, and author metadata. |
| CI orchestrator | Coordinates pipelines, provisions runners, injects environment variables, and aggregates job results. | Pipeline run ID, revision, job status, logs, and artifacts. |
| CI runner/workspace | Checks out exact code, installs dependencies, and runs build, test, and scanner commands. | Source tree, toolchain, test output, and analysis reports. |
| Build and test tools | Compiles or packages code, runs tests, and generates coverage reports. | Build result, test result, coverage report, and artifacts. |
| Scanner | Discovers files, identifies source/test scopes, parses languages, and collects issues and metrics. | Source, test metadata, reports, scanner config, and revision info. |
| Analysis service/engine | Applies rules, quality profiles, and new-code baselines; aggregates issues and metrics. | Analysis task, profile/rule version, issues, metrics, and analysis ID. |
| Result store and dashboard | Stores results, history, and configs; provides query and inspection interfaces. | Project, branch, analysis, issues, metric history, and quality gate result. |
| Quality gate evaluator | Compares results against configured quality conditions. | Metric values, issue conditions, new-code definition, and gate status. |
| SCM integration/notifier | Attaches status and comments to commits or pull requests. | Check status, summary, report links, and callbacks/webhooks. |

In some platforms, the scanner parses code and sends data to the server, which continues processing asynchronously. In others, the engine runs entirely inside CI. Consult the specific product's documentation to see which component holds data, which evaluates the gate, and how callbacks work.

## 3. Logical Architecture Diagram

```mermaid
flowchart LR
    A[Repository / SCM] -->|Commit, push, pull request| B[CI orchestrator]
    B --> C[CI runner and workspace]
    C --> D[Build and test]
    D --> E[Coverage report and test artifacts]
    C --> F[Scanner]
    E --> F
    F -->|Analysis payload / task| G[Analysis service]
    H[Rules and quality profile] --> G
    G --> I[Issues and metrics]
    I --> J[Result store / dashboard]
    I --> K[Quality gate evaluator]
    L[Gate policy and new-code baseline] --> K
    K --> M[Gate result]
    M --> J
    M --> N[SCM integration]
    N --> O[Pull request check / status]
    O -->|Fix and push new commit| A
```

The diagram shows the primary data flows. The repository supplies revisions; CI provides the execution environment; build/test generates evidence; the scanner packages information to analyze; the engine detects issues and computes metrics; the gate evaluator makes a decision; and results return to the pull request. When the developer fixes issues and pushes a new commit, a new analysis cycle starts.

## 4. How Data Flows Through the System

### 4.1. Repository Events Trigger the Pipeline

When a developer pushes a commit or opens/updates a pull request, SCM sends a webhook or event to CI. CI creates a pipeline run and identifies the revision to inspect. For pull requests, the system typically also needs the target branch, the base commit for comparison, and the pull request ID.

These identifiers are critical. The commit SHA pins the exact code content; the pull request ID specifies where to publish results; and the base branch or baseline determines which code counts as new. Branch names can change or be reused, so never rely solely on branch names to bind data.

CI checks out the revision to analyze. If the tool requires comparing history or computing new code, the checkout must fetch sufficient Git history and branch metadata as required. Missing base commits or missing pull request metadata during checkout can prevent results from attaching to the right change scope.

### 4.2. Build and Test Generate Evidence

The runner prepares the toolchain, installs dependencies from lockfiles, and executes verification steps. The build confirms code compiles or packages; tests verify behavior; the coverage tool records executed lines, statements, or branches.

Outputs are typically saved as separate artifacts:

- Build and test logs for diagnosing failures.
- Test reports indicating which test cases passed or failed.
- Coverage reports in a format supported by the scanner.
- Build artifacts or packages if downstream pipeline steps require them.

Coverage reports must match the exact revision and production code scope. The runner must store reports where the scanner can read them, while ensuring paths and formats match configuration. If tests fail before generating a report, the pipeline should make explicit whether analysis was skipped; never interpret a missing report as zero coverage when the root cause was an unexecuted test job.

### 4.3. Scanner Discovers and Analyzes the Workspace

The scanner reads the source tree, project configuration, and generated reports. Depending on the tool, the scanner may execute some or all of the following steps:

1. Identifies project key, languages, source scope, and test scope.
2. Applies inclusions/exclusions for generated code, vendor directories, build outputs, and fixtures per policy.
3. Loads coverage and test reports, matching them against the right source files.
4. Parses syntax or uses compiler metadata to understand program structure.
5. Runs rules enabled in the quality profile.
6. Collects issues, line locations, severities, and metrics such as coverage, duplication, and complexity.
7. Packages results with revision, branch, pull request metadata, and scanner version.

The scanner may send the payload directly to the analysis service or create a task for server processing. In an asynchronous processing model, the scanner command exits after a successful upload while final analysis results are still pending on the server. Therefore, "scanner upload succeeded" does not equate to "analysis completed" or "quality gate passed."

### 4.4. Analysis Service Applies Rules and Produces Results

The analysis service receives data, validates the project and revision, and processes results. It applies corresponding rules/profiles, normalizes issues, computes or aggregates metrics, and determines the new code scope according to the configured baseline.

An issue typically requires information such as rule ID, issue type, severity, message, file path, line location, resolution status, and detected revision. Metrics may include coverage, duplication, complexity, issue counts by type or severity, and maintainability indicators. Exact calculation rules depend on the tool and version.

The quality profile determines the rule set and parameters used for inspection. Profiles must map to the corresponding language or project scope. When a profile changes, subsequent analysis results may differ even with unchanged source code; therefore, store profile versions or configurations alongside results to explain historical shifts.

### 4.5. Quality Gate Evaluates Results

The gate evaluator receives metrics, issues, and the new-code definition, then compares them against the gate policy. For instance, policy might require zero new critical issues, new code coverage meeting a threshold, and new code duplication below a limit.

The gate evaluates completed analysis results. It does not replace build or test status. A pull request can have a passing build while failing the gate; or analysis may still be running, leaving the check in a pending state. Keep statuses separate so reviewers know exactly which step has finished.

### 4.6. Results Return to the Pull Request

SCM integration updates checks/statuses on the commit or pull request, typically including a summary, gate status, and dashboard link. Depending on integration, results may appear as commit statuses, required checks, summary comments, or inline annotations on code lines.

When a gate fails, the developer opens the report, fixes issues or adds tests, and pushes a new commit. CI runs again on the new revision and creates a new analysis. Results from prior commits should still be retained for traceability, while required checks on the pull request must reflect the latest revision per SCM behavior.

## 5. Identifiers and Data Contracts That Must Remain Consistent

Many integration bugs stem from components disagreeing on revisions or metadata. An analysis payload needs enough information to answer: which project do the results belong to, which code, which branch, which pull request, and under which configuration were they generated?

| Data Field | Meaning | Why Needed |
| --- | --- | --- |
| Project key/ID | Project identifier in the analysis platform. | Avoid writing results into the wrong project. |
| Commit SHA | Exact revision analyzed. | Link issues and metrics to specific code content. |
| Branch name | Branch holding the change. | Display and track results by branch. |
| Pull request ID | Integration request identifier. | Attach checks and comments to the right pull request. |
| Base revision/branch | Reference point for changes. | Determine new code and compute diffs. |
| Analysis/task ID | Analysis run identifier. | Track processing status and look up logs. |
| Scanner/tool version | Version of component creating payload. | Investigate differences across runs. |
| Profile/rule configuration | Applied rule set and parameters. | Explain why issues were detected or changed. |
| Coverage report reference | Path or artifact holding the report. | Verify coverage aligns with the right source and commit. |

Not all tools require every field under identical names. Use the official schema and environment variables of the integration being deployed. As a general rule, do not infer pull request IDs or baselines from branch name strings when the platform provides official metadata.

## 6. Distinguishing Statuses in the Pipeline

One of the most confusing aspects is that multiple independent statuses coexist. CI jobs, analysis tasks, and quality gates describe distinct stages.

| Status Subject | Example Statuses | Meaning |
| --- | --- | --- |
| CI pipeline/job | queued, running, success, failed, canceled | Where the runner and build/test/scanner steps stand. |
| Analysis task | pending, processing, completed, failed | How far the server has progressed in receiving and processing analysis data. |
| Quality gate | OK, ERROR, or equivalent status | Whether results satisfy configured quality conditions. |
| SCM check | pending, in progress, success, failure | Status shown to reviewers and potentially enforced as a required check. |

Actual status names vary by platform. The table above describes logical semantics, not a mandatory enum set.

Examples:

- CI build/test failed: pipeline may halt before the scanner submits data; no new gate result exists.
- CI succeeded and scanner upload succeeded: the analysis task may still be pending or processing.
- Analysis completed: issues and metrics are generated; the gate evaluator may return OK or ERROR.
- Gate ERROR: the technical pipeline may have finished cleanly, yet the pull request required check still fails by policy.
- SCM callback failed: the gate has a result on the dashboard, but the pull request has not received the new status.

Thus, when someone says "CI is green," clarify whether they mean the pipeline, analysis, or gate. Only the gate status directly answers whether configured quality conditions are met.

### Conceptual State Machine

```mermaid
stateDiagram-v2
    [*] --> CI_Queued
    CI_Queued --> CI_Running
    CI_Running --> CI_Failed
    CI_Running --> Analysis_Submitted
    Analysis_Submitted --> Analysis_Processing
    Analysis_Processing --> Analysis_Failed
    Analysis_Processing --> Analysis_Completed
    Analysis_Completed --> Gate_OK
    Analysis_Completed --> Gate_Error
    Gate_OK --> SCM_Success
    Gate_Error --> SCM_Failure
    CI_Failed --> SCM_Failure
    Analysis_Failed --> SCM_Failure
```

The diagram simplifies typical state transitions. In practice, there can be retry, canceled, timeout, or callback error states. The system should preserve failure causes so operators can separate infrastructure failures from quality failures.

## 7. Synchronous or Asynchronous Processing?

There are two common integration styles.

**Synchronous analysis in CI:** the scanner runs analysis and returns results directly inside the job. This simplifies control flow and can fail the job immediately when conditions are not met. However, job duration depends on analysis time and runner scaling.

**Submit task and wait for asynchronous processing:** the scanner uploads data and exits; the analysis service queues processing, updates task status, and sends results via webhook or lets CI/SCM integration poll for them. This decouples analysis load from runners and lets servers scale independently. In return, the integration must handle pending states, timeouts, retries, and delayed callbacks.

In the asynchronous model, the pipeline needs a step waiting for gate results or a required check updated when the task finishes. Never treat successful payload submission as the final verdict. Set reasonable timeouts, log the task ID, and provide links to investigate stuck tasks.

Webhooks can be delivered multiple times or arrive late. Callback receivers should validate signatures or authentication mechanisms, verify project/task/revision, and process idempotently so duplicate events do not create conflicting statuses. When polling, rate-limit intervals and stop once the task completes or the timeout expires.

## 8. Example Pipeline and Integration Configuration

The snippet below describes a pipeline at a conceptual level, not direct syntax for GitHub Actions, GitLab CI, Jenkins, or a specific scanner:

```yaml
pipeline:
  source:
    checkout: commit_sha_from_scm_event
    include_history: required_for_branch_analysis
    pull_request_metadata: from_scm_event

  validate:
    - install_locked_dependencies
    - build
    - run_tests_and_export_coverage

  inspect:
    - run_scanner:
        project: configured_project_key
        revision: current_commit_sha
        coverage_report: test_artifact_path
        source_and_test_scope: configured_scope
    - wait_for_analysis_task
    - read_quality_gate_result

  publish:
    - update_pull_request_check
    - link_analysis_dashboard
```

In real deployments, ensure you:

- Use the exact metadata variables provided by CI/SCM to pass commit, branch, and pull request details.
- Keep scanner versions and configurations consistent across pipelines.
- Pass coverage report paths after tests generate them successfully.
- Protect analysis tokens with CI secret stores; restrict permissions and usage scopes.
- Wait for the analysis task and gate result if the server processes asynchronously.
- Report status back to the right commit/pull request and log the task ID.

Analysis tokens typically only need permissions to submit data or read results as required by the integration. Do not write tokens into committed configuration files, logs, or public artifacts. Use secret variables, rotate credentials, and apply least privilege to service accounts.

## 9. Ensuring Reliability and Operability

An architecture is useful only when data is accurate, steps are observable, and errors are recoverable.

### 9.1. Revision Consistency

Build, test, coverage, and analysis must reference the exact same commit. If the pipeline runs tests on revision A while the scanner inspects revision B, coverage may map inaccurately. Pin the checkout SHA at the start and propagate that value across all jobs, even when pipelines span multiple runners.

### 9.2. Artifacts and Retention

Retain test reports, coverage reports, scanner logs, and analysis task IDs long enough to troubleshoot failures. Artifacts should be tagged with pipeline run and revision. When using caches, never reuse coverage reports from another commit. Dependency caching can speed up builds, but must not break reproducibility.

### 9.3. Retries and Error Handling

Network errors during upload or callback can be retried; code syntax issues or failed gates must be resolved in content. Retries should not produce indistinguishable duplicate analyses. Use revision and task IDs for correlation, and follow the platform's idempotency mechanisms.

### 9.4. Observability

Operational dashboards should display pipeline run, commit, scanner version, analysis task, processing duration, gate status, and failure causes. Logs need sufficient correlation IDs to connect events from CI to the analysis service and SCM callbacks. Avoid printing only generic messages like "scan failed" without a task ID or failing step.

### 9.5. Access Permissions and Security

Runners should only have permissions needed to check out code, fetch dependencies, and submit results. Analysis services and SCM integrations need dedicated accounts with least privilege and secured connections. Configurations must not expose source code or sensitive data beyond authorized boundaries. Webhooks must authenticate senders and restrict receiving endpoints.

### 9.6. Managing Rule and Gate Changes

Rules, quality profiles, and gate policies are part of system configuration. Changing them can alter results for the same commit. Manage edit permissions, record change history, review thresholds, and notify teams. When comparing trends, annotate configuration changes alongside metric shifts.

## 10. Example: Investigating a Pull Request with No Verdict Yet

A pull request adds payment functionality. Build and tests succeeded, and scanner logs state data was submitted to the analysis service. However, the pull request still displays a pending check.

Investigate in order:

1. **Verify CI:** did the scanner job actually complete the upload step? Record the project key, commit SHA, and analysis task ID.
2. **Verify task:** does the platform dashboard or status API show the task as pending, processing, completed, or failed?
3. **If task is processing:** check queue wait times, engine errors, and resource limits; avoid triggering redundant analyses.
4. **If task completed:** check whether the gate evaluator produced a result and which conditions passed or failed.
5. **If dashboard shows results but PR remains pending:** check SCM integration, token permissions, pull request ID, commit SHA, and webhooks/callbacks.
6. **If results belong to an older commit:** verify which revision the pipeline analyzed and which revision the required check tracks.

This example shows how the same "check not finished" symptom can stem from multiple layers. Tracking task IDs and commit SHAs narrows down the root cause accurately.

## 11. Common Architecture and Integration Pitfalls

**Coverage report not read by scanner:** check whether the test runner produced a report, whether the path is accurate, whether the format is supported, and whether the artifact is present in the scanner job.

**Analysis attached to wrong pull request:** verify metadata from the SCM event, project key, pull request ID, branch, and commit SHA. Avoid deriving IDs from branch names when the platform provides official fields.

**Scanner reports success but gate has no result:** inspect the asynchronous processing model, analysis task ID, server status, and gate wait step. Successful upload only confirms data was sent.

**Quality gate uses wrong baseline:** verify the base branch or new-code definition. Shallow checkouts without history or passing the wrong target branch can distort the new code scope.

**Results differ across runs on the same code:** compare scanner versions, quality profiles, rule parameters, gate policies, dependencies, and coverage reports. The same commit under different configuration can still yield different outcomes.

**Pull request does not receive final status:** check SCM tokens, check-update permissions, callback URLs, webhook authentication, and commit/pull request mappings.

**Jobs take too long:** inspect build/test duration, scanner runtime, queue wait times, and server processing separately. Use controlled caching, split pipelines sensibly, and monitor analysis service capacity.

## 12. Architecture Readiness Checklist Before Mandatory Enforcement

- [ ] Every pipeline run is tagged with accurate commit SHA and pull request metadata.
- [ ] Checkout fetches sufficient Git history required by branch and new code analysis.
- [ ] Build and tests run on the exact revision being inspected by the scanner.
- [ ] Coverage reports are generated, stored, and passed to the scanner in the right format and path.
- [ ] Source scope, test scope, and exclusions are verified via scan outputs.
- [ ] Scanner version, quality profile, and gate policy are managed under change control.
- [ ] Analysis task ID is recorded and processing status can be queried.
- [ ] CI status, analysis status, and quality gate status are displayed distinctly and clearly.
- [ ] Gate results attach to the right commit or pull request.
- [ ] Tokens, webhooks, and service accounts use least privilege and do not leak into logs or repositories.
- [ ] Retries, timeouts, delayed callbacks, and infrastructure errors have explicit handling.
- [ ] Logs and artifacts are sufficient to trace from the SCM event to the gate result.

When components and data contracts connect properly, each revision moves through a traceable flow: CI produces evidence, the scanner submits data, the analysis engine generates issues and metrics, the quality gate evaluates policy, and SCM displays results to reviewers. This is the technical foundation for reliable continuous inspection across commits, pull requests, and CI.
