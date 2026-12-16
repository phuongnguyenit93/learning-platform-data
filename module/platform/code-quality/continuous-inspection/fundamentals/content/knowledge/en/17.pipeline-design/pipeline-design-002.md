# Defining Inputs, Outputs, and Success Criteria for Each Step

A continuous inspection pipeline can include source checkout, build, test, coverage collection, static analysis, duplication and complexity checks, and quality gate evaluation. If each step is configured only as a shell command, the team will struggle to know what data the step needs, what outputs it produces, and when its results are considered valid. A pipeline can turn green even though an old report was reused, or fail because a step did not receive an artifact from a previous step without anyone knowing why.

To make a pipeline reliable, each step needs an explicit contract: **inputs, outputs, and success criteria**. The contract should also describe error handling, skipped states, stored artifacts, execution time, and linkage to the commit under inspection. This lesson belongs to **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, guiding the design of step contracts in code quality inspection pipelines—from commits and pull requests (PRs) to the main branch.

## 1. Learning Objectives

After this lesson, you will be able to:

- Define inputs, outputs, and success criteria for a pipeline step.
- Distinguish the technical outcome of a step from a quality gate decision.
- Describe artifacts, metadata, and data handoffs between steps.
- Design pass, fail, error, skipped, and unknown states.
- Ensure reports are bound to the exact commit, branch, PR, and analyzer configuration.
- Design steps that are repeatable, produce diagnosable logs, and avoid unintended side effects.
- Identify inter-step dependencies, parallel execution conditions, and stopping conditions.
- Apply contracts to pipeline steps checking build, tests, coverage, static analysis, duplication, complexity, and quality gates.

## 2. Contract of a Pipeline Step

A pipeline step is a unit of work with a specific purpose. Examples include source checkout, compilation, running unit tests, generating a coverage report, running a scanner, or evaluating a quality gate.

Each step should specify at least six parts:

| Component | Question to Answer | Example |
|---|---|---|
| **Purpose** | What does this step verify or produce? | Run unit tests for production modules. |
| **Input** | What data, configuration, and preconditions are needed? | Source at commit SHA, dependency lockfile, runtime version, and test configuration. |
| **Output** | What results or artifacts does the step create? | Test report, exit status, logs, and metadata. |
| **Success criteria** | What conditions prove the step completed properly? | Full test suite ran, report is valid, and there are zero test failures. |
| **Failure behavior** | If unmet or unable to run, what are the status and action? | Test failure marks step fail; dependency download error marks step error. |
| **Traceability** | How do we know which run and source produced the result? | Run ID, commit SHA, branch, tool version, and timestamp. |

Contracts help pipeline authors, developers, and reviewers share the same interpretation of results. A step should not be considered successful solely because a process returned exit code 0 if a required report was not produced or the input data came from the wrong revision.

## 3. Distinguishing Input, Output, and Success Criteria

### Input: Conditions for the Step to Run Properly

Inputs are not just source files. Depending on the step, they may include:

- Source code and commit SHA.
- Branch, PR metadata, merge base, or reference branch.
- Compiler, runtime, SDK, and dependency versions.
- Build configuration, environment variables, and feature flags.
- Test fixtures, test data, and mock services.
- Quality profile, rule parameters, and exclusion patterns.
- Coverage reports or artifacts from previous steps.
- Least-privilege credentials to access registries or analysis services.

Inputs must have clear provenance. For example, the scanner should analyze artifacts freshly built from the current commit; it should not pull an old binary from cache without verifying the revision.

### Output: Results the Step Commits to Producing

Outputs can include:

- Artifacts: binaries, test reports, coverage XML/JSON, scanner reports, or packages.
- Metadata: commit SHA, tool version, profile version, branch, and timestamp.
- Status: pass, fail, error, or skipped.
- Diagnostic information: logs, finding lists, warnings, and failure causes.
- Data for downstream steps: report paths, artifact identifiers, or summaries.

Outputs require defined names, formats, locations, and retention rules. If a step generates a report but the next step does not know where it is or which commit it belongs to, the data flow is incomplete.

### Success Criteria: Evidence of Proper Completion

Success criteria must be concrete and automatically checkable or verifiable. For example:

- Build produced the expected artifact for the right commit and target.
- Unit tests ran all designated tests with zero failures and a valid report.
- Coverage report exists, is readable, belongs to the right build, and contains required metrics.
- Static analyzer completed, analyzed the right source scope, and exported a report.
- Quality gate evaluated all required conditions and returned pass.

Avoid vague statements like "scanner ran fine" or "good coverage." Explicitly state which files/reports must exist, which metadata must match, and which thresholds apply.

## 4. Describing Contracts Using a Unified Template

The team can use the following template for each step in pipeline documentation:

| Field | Sample Content |
|---|---|
| Step ID / name | `unit-tests` |
| Purpose | Verify behavior of modules within the test scope. |
| Trigger | Commit or PR with source/test changes. |
| Inputs | Source revision, test configuration, runtime, dependency artifacts. |
| Preconditions | Checkout complete; dependencies resolved; test environment ready. |
| Command / action | Version-pinned test command or action. |
| Outputs | Test report, logs, exit status, run metadata. |
| Success criteria | Tests ran within required scope, zero failures, report is parseable. |
| Failure handling | Test failure is fail; runner/dependency outage is error with retry guidance. |
| Timeout / retry | Maximum duration and retry count defined by error type. |
| Artifacts / retention | Store reports and logs according to policy. |
| Owner | Team owning the pipeline or module. |

This is a governance template, not mandatory syntax for any specific CI provider. Contracts can be expressed in YAML, pipeline documentation, or workflow metadata, as long as critical fields are managed and reviewed.

## 5. Distinguishing Step Outcomes

A step can conclude in several states. Collapsing everything into pass/fail makes it hard to separate quality violations from infrastructure failures or non-applicable checks.

| Status | Meaning | Example | Next Action |
|---|---|---|---|
| **Pass** | Step ran completely and met success criteria. | Build succeeded; report generated and verified. | Allow dependent steps to proceed. |
| **Fail** | Step executed, but results violated defined criteria. | Unit test failed or quality gate failed. | Fix the root cause; do not treat as a runner error. |
| **Error** | Step could not complete due to technical or environment error. | Scanner service unreachable, dependency registry outage. | Investigate, retry per policy, or alert operations. |
| **Skipped** | Step did not run because conditions did not apply or it was configured to skip. | Mobile checks skipped for documentation-only changes. | Record reason and verify skip condition is valid. |
| **Unknown / Incomplete** | Insufficient data to draw a conclusion. | Coverage report missing or scanner did not confirm full source analysis. | Do not automatically treat as pass; supply data or rerun. |

A failing test is a fail because it ran and detected non-compliant behavior. A test runner failing to start is an error because no test result was obtained. A scanner returning an empty report because it received zero source files may be incomplete/error, not pass.

### Fail-Closed Rule and Exceptions

For critical required checks, missing data or an unknown state typically needs to keep the merge pending or failing until reliable results are available. An organization may define an emergency process for CI incidents, but it requires an authorized approver, justification, and an audit trail. Never silently convert an analysis error into a pass.

## 6. Defining Dependencies Between Steps

A pipeline is a dependency graph. A step should run only when its inputs are ready.

Example:

```mermaid
flowchart TD
    A[Checkout source] --> B[Resolve dependencies]
    B --> C[Build]
    C --> D[Unit tests]
    C --> E[Static analysis]
    D --> F[Coverage report]
    E --> G[Normalize analysis results]
    F --> H[Quality gate]
    G --> H
    H --> I[Publish PR status and artifacts]
```

The build can be a shared dependency for tests and certain analyzers. Unit tests produce coverage data; static analysis produces findings; normalization or report upload steps ensure data is usable by the quality gate.

### When to Run in Parallel?

Two steps can run in parallel if:

- They do not overwrite each other's outputs.
- They can operate on the same revision and dependency snapshot.
- Neither step requires an artifact produced by the other.
- Runner resources and environments do not conflict.

For example, linting and some static checks can run in parallel after checkout; unit tests and an analyzer that does not require build artifacts can also run in parallel if supported by the tools. Coverage aggregation must wait for all relevant test tasks to finish. The quality gate must wait for all required reports.

Avoid creating artificial dependencies just to serialize the pipeline. Conversely, improper parallelization can lead to missing reports or analysis steps consuming incomplete artifacts.

## 7. Contract for Checkout and Source Preparation

Checkout is the foundation for all subsequent results. If the revision or SCM metadata is wrong, builds and reports become unreliable.

| Component | Recommended Contract |
|---|---|
| **Input** | Repository, commit/ref, PR metadata, target branch, and required access permissions. |
| **Output** | Working tree at a specific revision, Git metadata, and commit details. |
| **Success criteria** | `HEAD` matches target commit; required source and history/refs are present. |
| **Failure cases** | Missing ref, authentication failure, incomplete submodule checkout, or insufficient shallow history. |
| **Traceability** | Repository identity, commit SHA, source branch, target branch, merge base if applicable. |

For PRs, clarify whether the scanner analyzes the head commit, a synthetic merge commit, or uses the tool's native PR analysis mechanism. The choice depends on the CI provider and analyzer. The key is that reports must clearly state which revision was analyzed.

### Checking SCM Metadata

If the analyzer needs blame, merge base, or reference branch information, CI must fetch sufficient history and refs. Shallow clones can drop metadata. Success criteria should verify that the scanner recognizes the required SCM context rather than only checking that the checkout command returned exit code 0.

## 8. Contract for Build and Dependency Resolution

Building verifies that source code can be compiled or packaged under the target configuration.

| Component | Recommended Contract |
|---|---|
| **Input** | Source revision, compiler/SDK, build scripts, dependency manifests/lockfiles, build configuration, and required secrets. |
| **Output** | Binaries/packages, build logs, testable classes, or build metadata. |
| **Success criteria** | Build completed for the required target; artifacts exist, are readable, and match the exact revision. |
| **Failure cases** | Compile errors, dependency resolution failures, missing SDK, or build script errors. |
| **Traceability** | Toolchain version, dependency lock state, target, artifact checksum, and commit SHA. |

A passing build does not prove code quality is acceptable. It only proves the build step succeeded under that configuration. Tests, static analysis, and the gate must still run.

### Managing Dependencies

Dependency resolution should use lockfiles or controlled version rules so the same commit does not yield different build outputs due to drifting dependencies. If a dependency registry is temporarily unavailable, distinguish environment errors from compile failures. Caches must be verified by keys incorporating influencing factors such as lockfiles, toolchains, and platforms.

## 9. Contract for Tests and Coverage

The test step must specify the test type, scope, and output data.

| Component | Recommended Contract |
|---|---|
| **Input** | Built artifacts, test source, test configuration, fixtures, runtime, and required dependencies/services. |
| **Output** | Test results, logs, raw coverage data, and test suite metadata. |
| **Success criteria** | Required tests ran; zero failures; reports are valid and belong to the right build. |
| **Failure cases** | Assertion failures, test crashes, timeouts, flaky tests, or unavailable test environment. |
| **Traceability** | Commit SHA, suite name, runtime, test counts, passed/failed/skipped counts, and report paths. |

### Do Not Equate Passing Tests with Complete Reports

A test task may pass without generating a coverage report due to plugin misconfiguration or a disabled task. If the quality gate requires coverage, the report is a mandatory output and must be verified separately.

### Coverage Aggregation

If a project has multiple modules or test tasks, the aggregation step must:

- Accept reports only from tasks belonging to the same commit/build.
- Verify that all required reports are present.
- Use the correct source scope and metric type (line, branch, or other).
- Avoid double-counting or overwriting reports across modules.
- Disclose excluded files and scopes.

Success criteria can require that reports are parseable, contain metrics for required modules, and match revision metadata. Do not treat an empty file or a report missing modules as 100% coverage.

## 10. Contract for Static Analysis

Static analysis inspects source code or artifacts against rules in a quality profile.

| Component | Recommended Contract |
|---|---|
| **Input** | Source revision, build metadata/classpath if needed, analyzer version, quality profile, rule parameters, and exclusions. |
| **Output** | Findings, issue metadata, metrics, scanner logs, and analysis ID. |
| **Success criteria** | Analyzer completed; analyzed the correct source scope; report generated and linked to the right project/revision. |
| **Failure cases** | Scanner crash, invalid rule/profile, missing source, timeout, or server upload failure. |
| **Traceability** | Analyzer/plugin version, profile version, project key, commit SHA, branch/PR, and analysis ID. |

An analyzer finishing with zero findings does not automatically indicate a technical pass. Check the count of analyzed files, exclusions, and source scope warnings. If the scanner found zero files due to misconfiguration, an empty result cannot be interpreted as bug-free code.

### Profiles and Rules Must Be Versioned

To keep results reproducible, store the version or revision of the quality profile and rule parameters. When a profile changes, record the change point so trend comparisons are not misread as code improving or degrading.

## 11. Contract for Duplication and Complexity Metrics

Duplication and complexity can be calculated during static analysis or in a separate step.

| Component | Duplication | Complexity |
|---|---|---|
| **Input** | Source scope, language settings, analyzer/rule version, and exclusions. | Source or compiled representation, complexity type, and configured thresholds. |
| **Output** | Clone groups, duplicated lines/blocks, or tool-defined ratios. | Values per function/class/module and metric type. |
| **Success criteria** | Full source scope analyzed; metrics calculated per tool definition and report is valid. | Metric type, unit, and scope clearly recorded; no required modules missing. |
| **Failure cases** | Parser does not support files, source wrongly excluded, or missing report. | Unable to resolve source/class, unsupported metric type, or incomplete report. |
| **Traceability** | Tool/profile version, source revision, exclusions, and metric definition. | Tool/version, metric definition, thresholds, and source revision. |

Do not set step success criteria such as "duplication must be 0" or "complexity must be below a threshold for all functions" without an appropriate policy. The metric calculation step can pass even if metrics exceed thresholds; that enforcement decision belongs to the quality gate.

## 12. Contract for the Quality Gate

The quality gate aggregates available results and applies the pass/fail policy.

| Component | Recommended Contract |
|---|---|
| **Input** | Findings, severity/confidence if applicable, coverage, duplication, complexity, new-code baseline, and policy version. |
| **Output** | Gate status, passed/failed conditions, actual values, thresholds, and reasons. |
| **Success criteria** | All required data verified; all blocking conditions evaluated; clear pass/fail status returned. |
| **Failure cases** | Policy condition unmet; missing report; undefined baseline; gate service unavailable. |
| **Traceability** | Gate/policy version, analysis ID, commit SHA, metric snapshot, and timestamp. |

Distinguish:

- **Gate pass:** data is complete and all required conditions pass.
- **Gate fail:** data is complete, but at least one required condition fails.
- **Gate error/unknown:** insufficient data or unable to evaluate. Must not be automatically converted to pass.

Advisory warnings can be displayed without failing the gate. Blocking conditions must be clearly defined, justified, and tied to risk. The gate should focus on new code where appropriate, while full scans continue tracking existing technical debt.

## 13. Artifacts and Metadata Between Steps

A pipeline is reliable when the output of one step becomes the verified input of the next.

| Artifact | Produced By | Consumed By | Minimum Metadata |
|---|---|---|---|
| Build artifact | Build | Tests, package validation, scanner if binaries are needed. | Commit SHA, build ID, toolchain, checksum. |
| Test report | Unit/integration tests | Test summary, PR status, quality gate. | Commit SHA, suite, test counts, timestamp. |
| Coverage report | Test/coverage aggregation | Coverage metrics and quality gate. | Commit SHA, source scope, metric type, tool version. |
| Static analysis report | Scanner | Issue triage, dashboard, quality gate. | Commit SHA, analysis ID, profile/tool version. |
| Duplication/complexity report | Analyzer or metric task | Dashboard, hotspot analysis, gate. | Commit SHA, scope, metric definition. |
| Gate result | Quality gate | Required checks and branch protection. | Policy version, analysis ID, status, conditions. |

### Artifact Principles

- Report names and formats must be stable so downstream steps can read them.
- Each report must be bound to a commit or build identity.
- Do not use artifacts from another run without verifying the same revision and configuration.
- Retain reports and logs long enough for review, triage, and audit per policy.
- Avoid putting secrets, tokens, or sensitive data into artifacts and logs.
- Use checksums or immutable artifact references when integrity guarantees are needed.

## 14. Retry, Timeout, and Repeatability

Not every error should be retried. Retries help with transient failures like network timeouts or registry interruptions; retries do not fix test assertion failures or compile errors.

| Error Type | Retry? | Handling |
|---|---|---|
| Network/registry transient failure | Yes, with bounded count and backoff. | Log attempts, timestamps, and final error. |
| Scanner service unavailable | Possibly per policy. | Keep error/unknown status until a result is obtained. |
| Test assertion failure | Usually do not auto-retry to mask errors. | Preserve report, investigate test and source. |
| Flaky test | May run extra verification per policy. | Do not treat a passing retry as erasing the initial failure; record flaky status. |
| Compile/configuration error | Useless if inputs are unchanged. | Fix code or configuration and rerun. |
| Quality gate fail | Do not retry same data hoping for a pass. | Address findings/metrics or request a proper exception. |

Each step needs a timeout suited to its workload. Timeouts that are too short cause false failures; timeouts that are too long tie up runners and delay feedback. Set timeouts based on historical data, project size, and runner type, then monitor trends.

### Idempotency

A step should be repeatable without causing unintended side effects. For example, report uploads should use explicit analysis/run identifiers; PR status publishing should update the same check rather than creating duplicate checks. Steps with side effects like migrations or deployments require dedicated handling and should not be blindly retried like read-only steps.

## 15. Skip Conditions and Scope of Changes

To save time, pipelines can skip certain steps when they do not apply. However, skipping must have well-defined conditions and be recorded.

Examples:

- Documentation-only changes may skip application builds, but still require link/format checks if mandated by policy.
- Frontend changes may skip tests for unrelated backend modules if the dependency graph proves independent scope.
- Changes to dependency lockfiles must run corresponding build and dependency policy checks.
- Changes to quality profiles or pipeline configs must run pipeline checks and broader analysis.

Orchestration step success criteria must confirm that skipped steps met valid skip conditions. Avoid overly broad path filters that cause changes in a shared library to skip consumer tests.

## 16. Designing the Quality Gate from Step Contracts

A quality gate is trustworthy only if upstream steps commit to producing valid and complete outputs.

Examples:

| Gate Condition | Required Input | Success Criteria |
|---|---|---|
| Build required | Build status and artifact metadata. | Build passed for the exact commit/target. |
| Tests required | Test reports and test summary. | Required test suites completed with zero failures. |
| Coverage on new code | Coverage report, baseline, and source scope. | Valid report; new-code metric meets agreed threshold. |
| No critical new issues | Static analysis report and new-code definition. | Zero new blocking findings after policy verification. |
| Duplication threshold | Duplication report and metric definition. | New duplication ratio or line count does not exceed approved threshold. |
| Architecture rules | Architecture test report. | All mandatory dependency/layer rules pass. |

If the coverage report is missing, the gate cannot conclude coverage passed. If static analysis has not inspected enough source, the gate cannot conclude there are zero issues. Preserve unknown/error states instead of falling back to convenient default values.

## 17. Example Contract for a PR Pipeline

Suppose a team has a PR pipeline with six main steps. The table below outlines a concise contract:

| Step | Input | Output | Success Criteria |
|---|---|---|---|
| **1. Checkout** | Repository, PR head SHA, target branch. | Source tree, Git metadata. | HEAD matches exact SHA; required refs/merge base available. |
| **2. Build** | Source, toolchain, lockfile, build config. | Artifact, build log, metadata. | Build succeeds; artifact matches commit and target. |
| **3. Tests + coverage** | Artifact/source, test suite, fixtures. | Test report, coverage report. | Required tests pass; reports valid and cover all modules. |
| **4. Static analysis** | Source/build metadata, analyzer, profile. | Findings, issue report, analysis ID. | Full source scope analyzed; report linked to exact commit. |
| **5. Metric validation** | Coverage, duplication, complexity reports. | Validated metric summary. | Metric types, scope, baseline, and metadata valid. |
| **6. Quality gate** | Test status, findings, metrics, policy. | Gate result and reasons. | All required conditions evaluated; clear pass/fail/unknown. |

Reference flow:

```mermaid
flowchart TD
    A[PR event] --> B[Checkout exact SHA and target]
    B --> C[Build and store artifact]
    C --> D[Tests and coverage]
    C --> E[Static analysis]
    D --> F[Validate reports]
    E --> F
    F --> G[Quality gate]
    G --> H[Required check / PR status]
    H --> I[Review and merge per branch protection]
```

Test/coverage and static analysis steps can run in parallel if there is no required artifact dependency between them. The quality gate must wait for both and the report validation step. When a step returns an error, the pipeline must surface the cause and hold an incomplete-data status.

## 18. Example Step Description in Illustrative YAML

A contract can be documented in a reviewable structure:

```yaml
steps:
  - id: unit-tests
    purpose: Verify behavior of required modules
    inputs:
      - source_revision
      - build_artifact
      - test_configuration
    outputs:
      - test_report
      - coverage_report
    success_criteria:
      tests_completed: true
      failed_tests: 0
      reports_valid: true
      revision_matches: true
    on_error: fail_pipeline_as_error

  - id: quality-gate
    purpose: Evaluate required quality policies
    inputs:
      - test_report
      - coverage_report
      - static_analysis_report
      - metric_summary
      - policy_version
    outputs:
      - gate_status
      - failed_conditions
    success_criteria:
      all_required_inputs_present: true
      all_blocking_conditions_pass: true
    on_unknown: do_not_mark_as_pass
```

This is hypothetical YAML illustrating how to document contracts, not a standard schema for GitHub Actions, GitLab CI, or any specific scanner product. During implementation, translate fields into configurations and scripts suited to the CI provider while ensuring conditions are genuinely checked.

## 19. Logging, Observability, and Diagnosability

A pipeline can run properly yet remain hard to operate if logs do not show which inputs each step used and where outputs were written.

Each step should log:

- Step ID, run ID, and final status.
- Commit SHA, branch, and PR identifier if applicable.
- Start time, end time, and duration.
- Tool/runtime/analyzer versions.
- Input artifact identifiers and output artifact paths.
- Counts of tests, findings, or analyzed files where appropriate.
- Reason for fail/error/skip and links to detailed logs.

Avoid writing secrets, tokens, personal data, or sensitive source contents to logs. If logs are forwarded to a centralized system, apply appropriate access controls and retention policies.

### Monitoring Pipeline Health

Useful metrics include:

- Runtime per step and total pipeline duration.
- Pass/fail/error/timeout/skip rates.
- Retry and flaky test rates.
- Rate of missing reports or mismatched metadata.
- Cache miss frequency and dependency download failures.
- Time from PR creation to quality result availability.

These metrics help pinpoint slow, unstable steps or sources of false failures. Do not optimize speed by bypassing required conditions or accepting incomplete reports.

## 20. Security and Pipeline Configuration Management

Pipelines have access to source code, registries, and sometimes deployment environments. Contracts must define the permissions required by each step.

- Grant tokens/credentials only to steps that need them and restrict scopes to their exact purpose.
- Never put secrets into artifacts, reports, or logs.
- Pin versions of actions, plugins, scanners, and toolchains per organizational policy.
- Manage quality profiles, thresholds, and pipeline configs in version control.
- Review changes that broaden scopes, add exclusions, or alter required checks.
- Separate read-only analysis permissions from publish/deploy permissions wherever possible.
- Verify artifacts originate from the right repository and revision before using them in the gate.

Pipeline changes can weaken inspection quality without modifying application source code. Therefore, changes to workflows, scanner versions, rule profiles, and exclusions also require code review and version history.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Defining only commands, not inputs/outputs. | Hard to know what a step needs or produces; artifacts easily go missing. | Write a contract for every step. |
| Treating exit code 0 as sufficient. | Missing reports or wrong-commit results still appear successful. | Validate artifacts, metadata, and success criteria. |
| Conflating fail and error. | Test failures get confused with runner/service outages. | Use distinct pass/fail/error/skip/unknown states. |
| Running quality gate before reports are ready. | Gate evaluates incomplete or stale data. | Declare dependencies and validate reports before the gate. |
| Reusing artifacts from another run without checking revision. | Results do not represent the source under review. | Attach commit SHA, build ID, and checksum. |
| Retrying every error. | Test failures get masked or side effects repeat. | Retry only transient errors and require idempotency. |
| Overly broad path-filter skips. | Shared code changes skip relevant consumer tests. | Map the dependency graph and verify skip conditions. |
| Improper cache keys. | Builds/analyzers use stale dependencies or artifacts. | Key caches by lockfile, toolchain, platform, and relevant revision. |
| Unpinned analyzer/profile versions. | Results shift unpredictably without explanation. | Version tools and policies, and record metadata. |
| Logs lacking context or leaking secrets. | Difficult troubleshooting or data exposure risk. | Log required metadata and sanitize sensitive data. |

## 22. Step Contract Design Checklist

### Input

- [ ] Step purpose and trigger are clearly described.
- [ ] Source revision, branch/PR context, and required baselines are defined.
- [ ] Toolchains, runtimes, dependencies, and configurations are versioned.
- [ ] Input artifacts have clear provenance and identity.
- [ ] Credentials are least-privilege and excluded from logs/artifacts.

### Output

- [ ] Output artifacts, formats, and locations are published.
- [ ] Reports include required commit/run/tool/profile metadata.
- [ ] Downstream steps know how to read and verify outputs.
- [ ] Logs and reports have retention suited for review/triage.

### Success and Failure

- [ ] Success criteria are concrete, measurable, and verifiable.
- [ ] Pass, fail, error, skipped, and unknown are distinguished.
- [ ] Missing reports or wrong revisions are not treated as pass.
- [ ] Retry, timeout, and idempotency are defined per step type.
- [ ] Skip conditions are justified and do not bypass critical dependencies.

### Dependencies and Operations

- [ ] Dependencies between steps are explicitly declared.
- [ ] Independent steps can run safely in parallel.
- [ ] Quality gate waits for all required reports and a valid baseline.
- [ ] Logs contain run ID, step ID, revision, duration, and failure causes.
- [ ] Pipeline configs, analyzers, profiles, and policies have versions/owners.
- [ ] Troubleshooting procedures exist when scanners, runners, or external services are unavailable.

A reliable continuous inspection pipeline is built from steps with explicit contracts. Inputs define the required data and environment; outputs commit to artifacts alongside metadata; success criteria verify that results are genuinely complete and belong to the right revision. When steps have transparent dependencies, error states, and traceability, the quality gate can make decisions based on evidence rather than a mere zero exit code.
