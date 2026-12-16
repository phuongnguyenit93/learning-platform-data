# Ordering Checkout, Environment Setup, Build, Test, and Report Collection

A CI code quality inspection pipeline needs to execute steps in a deliberate order so every result is produced from the exact code revision and can be verified. The basic flow typically starts by identifying the event and commit to inspect, checking out code, preparing toolchains and dependencies, building, running tests, collecting reports, analyzing code quality, and evaluating the quality gate. The exact sequence may vary by language, build system, and analysis tool, but dependent steps must consume the same inputs and hand off results cleanly.

In the continuous inspection module, the pipeline connects rules, quality profiles, and quality gates with coverage, duplication, and complexity metrics. If the wrong commit is checked out, builds use unexpected dependencies, tests run on different code than the scanner, or reports are not saved, gate results become untrustworthy. Therefore, pipeline design must address both execution ordering and the provenance of every artifact.

## 1. Goals and Overall Flow

The pipeline should be able to answer the following questions:

- What code is being inspected? What are the repository, branch, pull request (PR), commit SHA, and base commit?
- What environment is used? Are the runtime, compiler, build tool, scanner, and dependency versions identified?
- Does the code build? Did the build use the exact configuration and dependencies of that revision?
- Was behavior tested? Which test suites ran, what were the results, and where did coverage come from?
- What is the code quality? Which rules applied, are there new findings, and how did metrics change?
- Are acceptance criteria met? Did the quality gate evaluate the right commit, configuration, and reports?

A common flow:

```mermaid
flowchart TD
    A[CI event and commit identification] --> B[Checkout exact code revision]
    B --> C[Prepare toolchain and environment]
    C --> D[Restore dependencies and appropriate cache]
    D --> E[Build and compilation check]
    E --> F{Build succeeded?}
    F -->|No| G[Collect build logs and status]
    F -->|Yes| H[Run tests]
    H --> I[Collect test results and coverage]
    I --> J[Code quality analysis]
    J --> K[Collect findings and metrics]
    G --> L[Store artifacts and metadata]
    K --> L
    L --> M[Evaluate quality gate]
    M --> N[Publish status to PR or commit]
```

The diagram depicts a general sequence. In real pipelines, collecting logs and artifacts must run even when a step fails; the quality gate can only be fully evaluated once mandatory inputs exist. If the build fails, the pipeline should still save logs and the failure status, and never present unexecuted analyses as passing results.

## 2. First Step: Identifying the Event and Code Version

CI can be triggered by pushes, pull requests, merge queues, schedules, or manual triggers. Each event type may supply different refs and commits. Before checkout, the pipeline must establish the exact inspection target.

### Details to Lock Down

- **Repository:** repository and project identifier.
- **Event:** push, PR, merge queue, schedule, or manual run.
- **Source commit:** full SHA of the code to inspect.
- **Base commit:** SHA of the target branch or baseline when calculating diffs and new code.
- **PR and branches:** PR number, source branch, and target branch to place results in the proper context.
- **Pipeline revision:** version of the workflow or CI configuration executing.

Do not rely solely on branch names like `feature/payment` or labels like `latest`. A branch can advance to a new commit while the pipeline is running. Check out the exact SHA identified by the CI event and pass that same SHA across build, test, and scan jobs.

### Checking Out the Right PR Context

For PRs, some platforms check out a synthetic merge commit to simulate merging with the target branch; others check out the source commit. Both approaches are valid if understood and configured consistently. The critical requirement is recording clearly:

- The PR source commit.
- The base commit at analysis time.
- The actual commit built and scanned.
- How the tool determines new code and diff scope.

If blame, commit history, or branch analysis is needed, overly shallow clones can starve the scanner of required data. Configure clone depth according to the tool's requirements; not every project needs to download the entire repository history.

## 3. Checkout: Fetching Exact Code and Preserving Provenance

Checkout places repository contents into the runner workspace. The pipeline should ensure the workspace holds the pinned commit, required submodules or in-repo dependencies, and no leftover files from a previous run.

Key considerations:

- Verify checkout completed and record the actual commit SHA.
- If using submodules, check out the exact referenced revisions.
- If using Git LFS or external file mechanisms, ensure required contents are fully fetched.
- In monorepos, clearly define directories or packages in build and analysis scope.
- Avoid sharing workspaces across uncontrolled jobs; if reusing workspaces, ensure no generated or stale files alter inputs.
- Never write tokens or authentication credentials to checkout logs.

### Git History and PR Analysis

Some quality tools require Git history to determine new code, blame, or tie findings to commits. When required by the tool, checkout must provide both the source commit and base commit. Fetching only a snapshot without Git metadata may still allow analysis to run, but PR analysis or change attribution can lose accuracy.

After checkout, metadata can be saved to a pipeline manifest—such as repository, commit SHA, base SHA, PR number, and pipeline run ID. This manifest travels alongside reports downstream so reviewers know which version they belong to.

## 4. Preparing the Execution Environment

Once code is checked out, the pipeline prepares an environment capable of building, testing, and analyzing. A runner with a different toolchain than developer machines can produce errors or non-reproducible results. Therefore, define tool versions and environment variables that affect execution.

### Toolchain

Depending on the technology stack, the toolchain may include:

- Runtimes and SDKs such as JDK, .NET SDK, Node.js, or Python.
- Compilers and build tools such as Maven, Gradle, MSBuild, npm, or pnpm.
- Testing tools, formatters, linters, and scanners.
- Container runtimes or base images if building inside containers.
- Native tools or system libraries required by dependencies.

Pin versions according to project policy, such as runtime version files, immutable container image tags, or explicitly declared tool versions in the pipeline. Avoid floating tags like `latest` for tools that affect analysis outcomes.

### Environment Variables and Configuration

Separate non-sensitive configuration from secrets. Variables such as build environment, locale, timezone, feature flags, or test endpoints can influence behavior and must be explicitly declared. Tokens accessing repositories, registries, or analysis services must come from the CI secret store, carry least privilege, and never be printed to logs.

Do not use production data or real credentials for routine tests. If integration checks require authentication, use test accounts and test data with minimal permissions.

### Environment Repeatability

To make results reproducible:

- Use lockfiles or appropriate dependency version-locking mechanisms.
- Pin runtime, compiler, build tool, and scanner versions.
- Declare locale, timezone, and critical environment variables.
- Minimize reliance on unstable external services during unit tests.
- Record runner or container images when they significantly affect outcomes.
- Prevent jobs from dynamically fetching `latest` configurations during steps that can alter analysis.

Not every minor environment detail needs exhaustive logging. Record the factors capable of altering builds, tests, coverage, or findings so discrepancies between two runs can be investigated.

## 5. Restoring Dependencies and Using Cache

After toolchain setup, the pipeline restores dependencies required for building and testing. Fetching dependencies should rely on project manifests and lockfiles so runs produce consistent results.

### Dependency Order

A common sequence:

1. Read dependency manifests and lockfiles from the checked-out commit.
2. Restore cache if the cache key matches.
3. Download or verify missing packages from trusted registries.
4. Check integrity and versions using ecosystem mechanisms.
5. Proceed with the build using the exact restored dependency set.

Caching speeds up pipelines but should not become the source of truth. Cache keys must reflect the OS or environment, toolchain versions, and key lock/dependency files. When these inputs change, the pipeline must generate a new cache or re-download dependencies.

### Distinguishing Cache and Artifact

| Component | Purpose | Example |
|---|---|---|
| Cache | Speed up future runs by reusing regenerable data | Downloaded packages, dependency directories, compiler caches |
| Artifact | Persist outputs of a run for viewing, downloading, passing to other jobs, or traceability | Test reports, coverage reports, scanner reports, build packages |

Do not store result reports solely in caches, as caches can be evicted or expire under performance-optimization policies. Artifacts must be bound to the corresponding CI run and commit.

### Securing Dependency Sources

Use only registries and package sources trusted by the project. Restrict write permissions on registry tokens, avoid printing credentials, and consider verifying signatures or checksums if supported by the ecosystem. A successful build does not prove dependencies are safe; component or security checks can be a separate step in the pipeline.

## 6. Build: Confirming Code Compiles and Packages

The build transforms source code and dependencies into a runnable or testable product. Depending on the project, this may include compilation, code generation, type checking, packaging, resource processing, and container image creation.

The build should:

- Run from the workspace containing the pinned commit.
- Use the prepared toolchain and dependencies.
- Use a build configuration suited to the CI goal, such as debug/test or release validation.
- Execute necessary compilation and verification steps before running tests that depend on those outputs.
- Save build logs and status.
- Produce build artifacts if downstream jobs need to consume that exact output.

### Build Once, Reuse Output When Appropriate

If tests and scans require compiled output, pass build artifacts between jobs or run them in the same job rather than rebuilding in a different environment. Rebuilding can introduce discrepancies if dependencies, code-generation timestamps, or environments are not completely fixed.

Some analyzers require a complete build to resolve symbols, dependencies, or project structure. For those tools, running the scanner before building can omit data or emit inaccurate warnings. Follow analyzer documentation and place the scan step after the build when this dependency exists.

### When the Build Fails

A build failure is typically a blocking signal for test steps that depend on binaries or packages. The pipeline should still collect logs and metadata, then mark the run as failed. Do not report tests or the quality gate as passed if those steps never actually ran. Checks independent of the build may run if valuable, but the final status must reflect the build failure.

## 7. Test: Verifying Behavior on the Exact Output

After a successful build, run test suites at the appropriate scope and depth. Many projects organize tests into layers to balance feedback speed and coverage.

| Test Type | Purpose | Typical Pipeline Position |
|---|---|---|
| Unit test | Test functions, classes, or small components in isolation | Early after build or per module |
| Integration test | Test interactions between components, databases, or services | After dependent services or test environments are ready |
| Contract test | Verify contracts between producers and consumers | After build, before accepting integration |
| End-to-end test | Test business flows across the system | In a stage with an appropriate environment, usually slower |
| Regression test | Verify fixed bugs do not reappear | Run alongside test suites corresponding to the change |

Not every pipeline runs every test type on every commit. Fast unit tests can run on every PR while integration or end-to-end checks run in deeper stages, provided the acceptance policy and final status clearly reflect what ran.

### Ordering and Parallelization

Tests with dependencies must run after required dependencies or services are ready. Independent tests can run in parallel to shorten runtime. When parallelizing:

- Split tests by module or stable groups.
- Avoid sharing data or resources that can cause contention.
- Collect reports from every shard and merge them in a tool-supported format.
- Ensure a failing shard is never ignored when aggregating status.
- Retain shard and CI run details to investigate flaky tests.

Flaky tests (passing sometimes and failing other times with identical inputs) erode pipeline trust. Track recurrence rates, logs, and root causes; do not turn retries into a way to hide defects. If a retry policy exists, preserve both the initial failure and retry outcomes so reviewers see what occurred.

## 8. Collecting Test and Coverage Reports

Test results must be exported into machine-readable reports and human-viewable formats. Formats depend on the ecosystem, such as JUnit XML for tests or LCOV/Cobertura/OpenCover for coverage. Format names are only examples; use formats supported by your runner, coverage tool, and CI platform.

### Test Report

Test reports should contain:

- Suite, test case, and module names.
- Pass, fail, skipped, or error statuses.
- Execution duration.
- Error messages and necessary stack traces.
- Identifiers or metadata linking back to the CI run.

The pipeline must publish test results even when tests fail so reviewers know exactly which cases failed. A job that only returns a non-zero exit code without saving reports makes investigation harder.

### Coverage Report

Coverage reports must be generated from the same commit that was built and tested. If the scanner imports coverage reports, define the exact paths and formats expected by the scanner. Verify the file exists, is non-empty, and carries matching metadata before passing it to analysis.

Coverage may comprise line, statement, function, or branch coverage depending on the tool. Do not mix different definitions into a single number when comparing. Know the file scope, exclusion policies, and coverage type used by the quality gate.

### Collecting Reports Even When Tests Fail

If tests fail partway through but have produced partial reports, the pipeline should attempt to save reports and logs via mechanisms that execute on completion or failure (e.g., `always`/`finally` conditions depending on the platform). The collection step must not overwrite the failed test status with success. If no report exists because tests aborted too early, explicitly log the missing artifact and reason.

## 9. Analyzing Code Quality and Collecting Findings

Once the build and required inputs are ready, the pipeline runs the quality analysis tool. Placement depends on tool requirements:

- Source-based static analysis can run in parallel with some tests if there are no dependencies.
- Analyzers requiring compiler or build metadata must run after the build.
- Scanners importing coverage must run after coverage reports are generated.
- PR analysis requires accurate Git metadata and base commit information.

A pipeline can execute independent steps in parallel, but must preserve provenance: all results must tie to the exact same commit and corresponding configuration.

### Rules and Quality Profiles

The scanner applies rules according to the quality profile configured for the language or project. Pin scanner/analyzer versions and record the profile or configuration snapshot so results remain comparable across runs. If rules change, reports should indicate the milestone where the new configuration took effect.

### Findings and Metrics

Depending on the tool, reports may contain:

- New findings, existing findings, and fixed findings.
- Issue types and severities.
- Files, locations, and rule IDs.
- Coverage, duplication, and complexity within the tool's measurement scope.
- Maintainability, reliability, or security details.

Do not store only total finding counts. Keep the granular data needed for reviewers to trace back to files, rules, and commits. Paths or line numbers can shift in later commits, so bind results to the SHA.

### Report Formats

Some systems support SARIF for static analysis or security findings; others use proprietary formats. Reports should be stored in formats ingestible by the review platform or analysis tools while keeping raw copies for investigation. Do not assume all scanners support identical formats or metadata fields.

## 10. Evaluating the Quality Gate After Inputs Are Ready

The quality gate is a set of conditions determining whether analysis results meet agreed standards. The gate should be evaluated after mandatory jobs complete and required reports are ingested.

Examples of conditions that may be used:

- Zero new critical bugs under the project's classification.
- New-code coverage meets the agreed threshold.
- New duplication does not exceed limits.
- Complexity or specific rules do not exceed thresholds.
- Zero blocking security findings per policy.

Thresholds must fit the platform, code type, and business risk; no single set of numbers fits every project. Prioritize controlling new code to prevent further quality degradation while maintaining a plan to address legacy debt by impact.

### Distinguishing Pipeline Status from Quality Gate

| Status | Meaning | Handling |
|---|---|---|
| Pipeline failed | A required step such as checkout, build, or test failed | Investigate the failing step; do not treat the gate as passed |
| Analysis incomplete | Scanner or report ingestion has not completed | Rerun or fix configuration; insufficient evidence for a decision |
| Quality gate failed | Analysis completed, but one or more conditions were not met | Review specific conditions and address findings or request an exception per policy |
| Quality gate passed | Configured gate conditions passed on input data | Review behavior and risks outside gate scope before merging |

A pipeline can succeed technically while the quality gate fails. Conversely, a scanner might return gate passed while a test job failed. Final PR status must aggregate all required conditions, not rely on a single gate label alone.

## 11. Collecting, Storing, and Publishing Artifacts

Artifacts allow reviewers to inspect results and enable the team to investigate a run later. Define which artifacts must be retained, where they are stored, retention duration, and how they link to commits.

### Commonly Required Artifacts

- Build logs and packages or binaries needed by subsequent stages.
- Test reports and failure logs.
- Coverage reports.
- Scanner reports, finding lists, and quality gate details.
- Metadata about the commit, base commit, PR, CI run, and tool configuration.
- Logs from report collection or aggregation steps.

Not every temporary file needs long-term retention. Keep artifacts needed for review, traceability, and investigation; apply retention policies aligned with project needs. Caches can expire or be evicted, so they do not replace artifact storage.

### Manifest Linking Evidence

A shared manifest helps different jobs link results to the same evaluation. Illustrative example:

```json
{
  "repository": "order-service",
  "event": "pull_request",
  "pull_request": 247,
  "source_commit": "a18c42f9d2e765b104567890abcdef0123456789",
  "base_commit": "c31b8d7e6f5a43210987654321abcdef012345678",
  "ci_run_id": "quality-9182",
  "environment": {
    "runtime": "JDK 21",
    "build_tool": "Gradle 8.x",
    "scanner": "5.x"
  },
  "results": {
    "build": "passed",
    "tests": "passed",
    "coverage_report": "artifacts/coverage.xml",
    "analysis_report": "artifacts/analysis.sarif",
    "quality_gate": "passed"
  }
}
```

Values are illustrative only, not a runnable configuration for every platform. In real projects, use actual tool versions and SHAs, tool-supported report formats, and accessible artifact paths. Never write secrets or tokens into the manifest.

### Publishing PR Status

Published status must indicate the commit it represents. When a PR receives a new commit, old statuses must be recognizable as belonging to the previous revision. If the pipeline has multiple jobs, aggregate required results after all jobs complete and link to detailed reports.

## 12. Organizing a Fast Yet Reliable Pipeline

Pipeline speed matters because slow feedback reduces the likelihood of fixing issues inside the PR. Speed can be improved without sacrificing quality by:

- Running fast, cheap checks that fail early before expensive steps.
- Caching dependencies and compiler outputs using keys based on stable inputs.
- Sharding tests into independent chunks and merging reports under strict controls.
- Building or analyzing only affected modules when dependency detection is reliable.
- Running independent steps in parallel, such as certain tests and source-only analyses.
- Reusing build artifacts across jobs instead of rebuilding unnecessarily.
- Keeping scanners, dependencies, and configs pinned to reduce unexpected re-downloads and re-analysis.

Do not optimize by skipping tests or omitting required report collection. If using change-scoped checks, handle cross-module dependencies properly and run periodic full analyses to detect issues outside the diff scope.

### Matrices and Multiple Environments

Some projects must build across multiple runtime versions, operating systems, or configurations. Matrices can run tests in parallel, but distinguish required jobs from informational ones. Aggregated reports must specify the environment for each result; do not merge coverage or test reports across non-equivalent configurations unless supported by the tool.

## 13. Pipeline Security and Reliability

Pipelines have permissions to read code, download dependencies, and potentially access internal services. Poor design can leak secrets or allow untrusted PR code to abuse pipeline privileges.

Core principles:

- Apply least privilege to checkout, registry, and analysis service tokens.
- Do not expose sensitive secrets to jobs running code from forks or untrusted sources unless adequate safeguards exist.
- Never print environment variables containing tokens or credentials.
- Use clean runners or containers for jobs requiring high isolation.
- Separate build/test permissions from artifact publish or deploy permissions when risk profiles differ.
- Control dependency sources, actions/plugins, and tool versions.
- Retain enough logs for investigation while excluding sensitive data from artifacts.
- Protect artifacts and metadata from unauthorized overwrites.

If a pipeline only builds, tests, and runs quality analysis, it does not need production deployment permissions. Publish or deploy permissions should reside in a separate stage with proper conditions and approvals.

## 14. Conceptual Pipeline Configuration Example

The YAML snippet below illustrates relationships between steps, not an as-is runnable file for a specific CI platform. Job names, conditional syntax, and actions must be replaced with the syntax of the project's chosen platform.

```yaml
pipeline:
  trigger:
    - push
    - pull_request

  variables:
    runtime_version: "<pinned-version>"
    scanner_version: "<pinned-version>"

  stages:
    - checkout:
        actions:
          - resolve_event_commit
          - checkout_exact_commit
          - record_source_and_base_sha

    - prepare:
        depends_on: checkout
        actions:
          - setup_runtime
          - setup_build_tool
          - restore_dependency_cache
          - install_locked_dependencies

    - build:
        depends_on: prepare
        actions:
          - compile
          - package
          - publish_build_artifact

    - test:
        depends_on: build
        actions:
          - run_unit_tests
          - run_required_integration_tests
          - export_test_report
          - export_coverage_report

    - analysis:
        depends_on: [build, test]
        actions:
          - run_static_analysis
          - import_coverage_report
          - export_findings_and_metrics

    - quality_gate:
        depends_on: analysis
        actions:
          - evaluate_configured_gate
          - publish_pr_status

    - finalize:
        always_run: true
        actions:
          - collect_logs
          - upload_reports_and_manifest
```

In a real pipeline, if tests fail, the analysis or quality gate job may be skipped per policy, but the finalize stage should still collect partial reports and failure statuses. If the analyzer does not depend on tests, it can run in parallel; if the analyzer imports coverage, coverage ingestion must wait for the test report to be generated. Dependencies must be explicitly expressed in the job graph.

## 15. Step-by-Step Error Handling and Diagnostics

When a pipeline fails, identify the first failing step instead of inspecting only the overall status.

| Step | Common Failure Symptoms | Investigation Path |
|---|---|---|
| Resolve/checkout | Missing SHA, wrong ref, missing permissions or Git history | Check event payload, repository permissions, and base commit |
| Prepare environment | Wrong runtime/toolchain version, missing system packages | Compare declared versions, runner image, and setup logs |
| Dependency restore | Registry outage, lockfile mismatch, stale cache | Check registry, lockfile, cache key, and checksums |
| Build | Compile error, generated source error, dependency conflict | Read compiler logs, compare environment and build output |
| Test | Assertion failure, timeout, test service unavailable | Inspect test report, service logs, and reproducibility |
| Coverage collection | Report not found, empty report, or wrong format | Check generation command, path, and importer configuration |
| Analysis | Scanner fails to start, missing metadata, or connection error | Check version, token, Git history, and scanner logs |
| Quality gate | Condition unmet or data not yet ingested | Check gate details, findings, and analysis status |
| Artifact upload | Wrong path, storage permissions, or improper retention | Check file list, permissions, and upload logs |

Never adjust quality gate settings to turn a pipeline green when the actual cause is an unexecuted scanner or a missing coverage report. First verify the exact status of each step and restore valid evidence.

## 16. Pipeline Design Checklist

- [ ] CI event, source commit, base commit, and PR scope are clearly defined.
- [ ] Exact SHA is checked out and sufficient Git history is fetched if required by the analyzer.
- [ ] Toolchain, runtime, build tool, and scanner versions are pinned.
- [ ] Important environment variables are declared; secrets are managed securely.
- [ ] Dependencies are restored from lockfiles or version-locking mechanisms.
- [ ] Cache keys reflect toolchain and dependencies; caches do not replace artifacts.
- [ ] Build runs in the right workspace and outputs are reused where appropriate.
- [ ] Tests run after build and dependent services are ready.
- [ ] Test reports and coverage reports are exported, validated, and linked to the commit.
- [ ] Scanner runs according to tool requirements for build/coverage/Git data.
- [ ] Findings, coverage, duplication, and complexity are collected with required metadata.
- [ ] Quality gate evaluates only once required inputs have completed.
- [ ] Pipeline distinguishes build/test failure, analysis incomplete, and gate failed.
- [ ] Logs and artifacts are saved even when jobs fail wherever possible.
- [ ] PR status clearly specifies the evaluated commit and links to reports.
- [ ] CI permissions follow least privilege and untrusted-source jobs do not receive sensitive secrets.

A reliable code quality pipeline begins with checking out the exact commit, preparing a reproducible environment, building and testing on identical inputs, and collecting reports before evaluating the quality gate. When each step has clear dependencies, artifacts are tied to the CI run, and failure statuses are reported honestly, teams receive early feedback, can investigate results, and improve code quality across every commit and pull request.
