# Essential Git, Build, Testing, and CI Knowledge to Prepare

Continuous code quality evaluation is only useful when it runs on the exact right version of source code, in a reproducible build environment, and alongside reliable test results. Therefore, before bringing rules, quality profiles, and quality gates into commits, pull requests (PRs), or CI, the development team needs to understand how Git manages changes, how the project is built, how tests produce evidence, and how CI automates those steps.

This lesson organizes the foundational knowledge needed to integrate code quality inspection into the development workflow. Illustrative commands and configurations may need adaptation to match your project's language, framework, and CI platform.

## 1. The Big Picture: From Code Change to Quality Results

A continuous inspection workflow typically starts when a developer creates a commit or opens/updates a PR. CI checks out the exact source version, installs dependencies, builds the project, runs tests, collects coverage data, and executes quality analysis. Results are returned to the PR or source control system so the team can decide whether to merge or fix issues.

```mermaid
flowchart TD
    A[Source code change] --> B[Git commit and push]
    B --> C[Push or open/update PR]
    C --> D[CI checks out exact revision]
    D --> E[Install dependencies and build]
    E --> F[Run tests and generate reports]
    F --> G[Analyze code by rule/profile]
    G --> H[Evaluate quality gate]
    H --> I[Return status and report to PR]
    I --> J{Meets merge conditions?}
    J -->|Yes| K[Review and merge]
    J -->|Not yet| L[Triage alerts, fix, and re-run]
    L --> B
```

Each step provides a different kind of evidence:

- Git identifies exactly which changes are being checked and which commit/branch they belong to.
- Build confirms code can be compiled, packaged, or prepared to run in the designated environment.
- Testing provides evidence of software behavior; coverage reports show which code was executed during tests.
- Code analysis detects issues identifiable by rules while measuring metrics such as duplication and complexity.
- Quality gate applies agreed conditions to conclude whether results meet quality requirements.

Steps depend on one another. For instance, coverage analysis will lack data if tests fail to produce a report or CI does not pass the report to the analysis tool. An analysis result is also hard to compare if CI inspects the wrong branch or uses dependencies different from the development environment.

## 2. Essential Git Knowledge

Git is a distributed version control system. Git records change history as commits, allowing multiple people to work on separate branches and combine changes in a controlled way. In the quality inspection workflow, Git helps determine new code scope, link CI results to commits, and trace root causes when quality shifts.

### 2.1. Working Tree, Staging Area, Commit, and Remote

- **Working tree** holds the files currently in the working directory. Changes here do not automatically become part of a commit.
- **Staging area** is the area where you select changes to include in the next commit.
- **Commit** is a point in history, with an identifier and a message describing the change.
- **Branch** is a line of development that can move across different commits. Branches isolate work before integration.
- **Remote** is a Git repository hosted elsewhere, commonly used to share branches and collaborate via PRs.

Common commands to inspect status and prepare a commit:

```bash
git status
git diff
git diff --staged
git add src/example-file
git diff --staged
git commit -m "Add input validation"
git log --oneline -5
```

`git status` shows which files have changed, are staged, or are untracked by Git. `git diff` views unstaged differences; `git diff --staged` views exactly what will be committed. Review the diff before committing to avoid accidentally putting auto-generated files, local data, or secrets into history.

### 2.2. Branches, PRs, and Change Scope

A common workflow is creating a branch from the main branch, making a focused group of changes, pushing the branch, and opening a PR. PRs enable others to review the diff and provide a trigger point for CI. When a PR is updated, CI usually re-runs on the latest revision of the branch.

```bash
git switch main
git pull --ff-only
git switch -c feature/validate-input
# edit code and verify locally
git status
git diff
git add src/example-file
git commit -m "Validate incoming input"
git push -u origin feature/validate-input
```

Branch names and commit messages should help readers understand the intent of the change. A small, focused commit is generally easier to review and easier to pinpoint as the cause of a bug than a commit mixing many unrelated changes.

When integrating branches, teams may use merge or rebase depending on project conventions. Merge records the joining of history lines; rebase replays a branch's commits onto another history base. Rebase can rewrite commit identifiers, so follow team conventions and be cautious with branches already used by others. Never force-push arbitrarily to shared branches.

### 2.3. Git and New Code Analysis

Many quality workflows separately evaluate **new code** added or modified within a time window or compared to a base branch. This approach helps teams focus on stopping new issues while gradually addressing pre-existing ones.

For the comparison to be meaningful, it is necessary to:

1. Identify the main branch or base revision the analysis tool will compare against.
2. Ensure CI checks out the exact PR commit and has the required Git metadata.
3. Avoid configuring a non-existent base branch or one named differently between developer machines and CI.
4. Keep history and revision metadata consistent when running analysis.

If CI only checks out partial history (shallow clone), some tools may lack data to determine new code or link blame. In that case, adjust checkout depth as required by the tool and CI platform.

### 2.4. Configuration Files and Data That Should Not Be Committed

`.gitignore` specifies files Git ignores, such as build directories, caches, or local environment files. However, `.gitignore` does not automatically remove files that were already tracked earlier. Dependency lockfiles and build configurations usually need to be committed so every environment installs the exact same library versions. Conversely, tokens, passwords, private keys, and sensitive data must not enter the repository; use CI's secrets store instead.

## 3. Essential Build Knowledge

Build is the process of turning source code and dependencies into outputs the project can test or deploy. Depending on the ecosystem, a build can include compilation, type checking, packaging, bundling, code generation, and running verification steps.

### 3.1. How Build Differs from Testing and Code Analysis

These steps are related yet answer different questions:

| Activity | Core Question | Example Output |
|---|---|---|
| Build | Can the code compile/package in this environment? | Binary, package, bundle, or build report |
| Testing | Does behavior match defined test cases? | Test report, logs, pass/fail results |
| Static analysis | Does the code violate rules or show risk signals? | Issue list and quality metrics |
| Quality gate | Do results meet the agreed quality policy? | Pass/fail status and unmet conditions |

A project can build successfully and still have logic bugs; all tests can pass while the code still has high complexity or maintainability issues. Therefore, a passing build should not be treated as the sole proof of quality.

### 3.2. Dependencies and the Build Environment

Builds depend on runtimes, compilers, SDKs, build tools, and external libraries. Two machines using different dependency or runtime versions can produce different outcomes. To improve consistency:

- Declare supported runtime and build tool versions explicitly.
- Use lockfiles or equivalent version-pinning mechanisms when supported by the ecosystem.
- Prefer project wrappers, such as Maven Wrapper or Gradle Wrapper, to use the specified build tool version.
- Manage environment variables and configuration per environment; do not rely on implicit local machine settings.
- Use the same dependency installation workflow on developer machines and CI whenever possible.

Builds can be non-reproducible if they depend on unpinned libraries, system time, uncommitted local files, external services, or unstable execution order. When encountering errors that appear only in CI, compare runtime, environment variables, dependencies, permissions, and the exact commands CI ran.

### 3.3. Build Commands and Exit Codes

Every repository should have standard commands to build and verify. The examples below are illustrative per ecosystem only:

```bash
# Java with Maven Wrapper
./mvnw clean verify

# Java with Gradle Wrapper
./gradlew clean check

# Node.js
npm ci
npm test

# Python
python -m pytest
```

On Windows, the Maven wrapper is typically invoked via `mvnw.cmd`, and Gradle via `gradlew.bat`. Use the exact command specified by your repository rather than copying the examples above mechanically.

CI usually relies on a process's **exit code** to decide whether a step succeeded or failed. A non-zero exit code normally indicates an error. A script must not swallow errors or always return `0`, as that can cause the pipeline to report green even when build or tests failed.

### 3.4. Artifacts, Caches, and Reproducibility

An artifact is an output produced during build or testing, such as a package, binary, test report, or coverage report. Artifacts preserve evidence, feed downstream steps, and assist failure investigation. Name or tag artifacts with metadata so you know which commit, branch, and run they belong to.

Dependency caching can reduce CI duration, yet caching is only a performance optimization. Cache keys should reflect factors affecting dependencies, such as lockfiles and runtime versions. When suspecting a stale cache causes errors, have a way to re-run with a clean cache to verify.

## 4. Essential Testing Knowledge

Testing verifies software behavior by running code with defined inputs and conditions. Test results serve as an important part of the evidence for continuous quality inspection.

### 4.1. Testing Levels

- **Unit test** tests a function, class, or small unit in isolation. Unit tests typically run fast and isolate bugs well.
- **Integration test** tests coordination among multiple components, such as application code interacting with a database or another API.
- **End-to-end (E2E) test** tests end-to-end user flows across components closely resembling real user interactions. This type usually takes longer and depends more heavily on the environment.
- **Regression test** re-verifies existing behavior to detect bugs introduced after changes. This is an objective that can be carried out across multiple test levels.

There is no fixed ratio suited to every project. Teams should prioritize fast, stable tests on every commit/PR, then run integration or E2E tests suited to cost and risk.

### 4.2. What Does Coverage Tell You?

Coverage measures how much code is executed when running a test suite. Depending on the tool, reports may show line coverage, statement coverage, branch coverage, or other coverage types. For example, 80% line coverage means 80% of lines counted by the tool in the measured sample were executed during that run.

Coverage helps identify untested code regions, yet it does not prove assertions are meaningful or all edge cases were tested. A test can execute a line of code without verifying the right outcome. Thus, view coverage alongside test case quality, risk level, and actual changes.

For coverage to be usable in continuous analysis:

1. Configure the test tool to generate coverage reports in a format supported by the analysis tool.
2. Ensure tests actually run before the analysis step.
3. Configure the exact report path in CI and verify the file exists.
4. Ensure source/test paths are mapped accurately, especially when building in containers or different working directories.
5. Check that the report belongs to the same commit as the analyzed code.

If the report is not generated or not found, the tool may display 0% coverage or no data. Distinguish missing data from genuinely low coverage results.

### 4.3. Stable and Repeatable Tests

A stable test produces consistent results when re-run under the same conditions. Flaky tests that randomly pass or fail without code changes erode trust in CI and make it harder for the team to spot real bugs.

Common causes include test order dependencies, shared data, fixed sleep/wait times, network or external service dependencies, state leakage between tests, and timezone/locale differences. Fixes should start with clarifying conditions, isolating data, controlling clocks, and replacing external dependencies with mocks/fakes when appropriate. Do not retry failing tests indefinitely or ignore errors just to turn the pipeline green.

Tests also need assertions checking meaningful outcomes. Test names should describe behavior or conditions; input data should help readers understand the scenario being verified. When fixing a bug, add a test reproducing the bug whenever possible to prevent regressions.

## 5. Essential CI Knowledge

Continuous Integration (CI) is the practice of integrating changes frequently and verifying them automatically via a shared workflow. CI platforms typically provide runners, triggers, jobs, steps, logs, artifacts, secrets, and run statuses.

### 5.1. Trigger, Runner, Job, and Step

- **Trigger** defines the event starting the pipeline, usually a push, PR open, PR update, or schedule.
- **Runner** is the execution environment for a job, either a platform-managed virtual machine or an organization-hosted machine.
- **Job** is a group of tasks running on a runner; jobs can depend on each other or run in parallel.
- **Step** is a single action or command inside a job, such as checking out code, installing dependencies, building, or running tests.
- **Artifact** stores job outputs; **logs** record commands and execution output for investigation.
- **Secret** stores credentials required by a job, such as an access token for the analysis service.

The pipeline must run on the exact revision. For PRs, platforms may create a temporary merge commit or check out the head commit depending on configuration. Understand your platform's behavior so you know which code the results reflect.

### 5.2. Step Order in a Pipeline

A basic pipeline for quality inspection can be described as follows:

```yaml
pipeline:
  triggers:
    - push
    - pull_request
  jobs:
    verify:
      steps:
        - checkout-source
        - setup-runtime-and-build-tools
        - install-locked-dependencies
        - build-project
        - run-tests-and-export-coverage
        - publish-test-and-coverage-reports
        - run-static-code-analysis
        - evaluate-quality-gate
```

This is a conceptual structure, not a configuration file ready to run directly on a specific CI platform. During implementation, translate each step into the syntax of your CI platform and verify corresponding action/plugin versions.

This order ensures the analysis step receives checked-out code, appropriate dependencies, and the latest test reports. If the project spans multiple jobs, make sure the analysis job receives report artifacts from the test job and both belong to the exact same revision.

### 5.3. CI Status and Merge Conditions

Pipelines typically return statuses such as success, failure, cancelled, or skipped. Repositories can configure required status checks so PRs can only be merged when critical jobs have completed successfully and review requirements are met.

A quality gate is a quality policy defined by the team. The gate can inspect conditions such as coverage on new code, duplication, complexity, or issues by severity. CI must wait for gate results and return a clear status to the PR. If the pipeline only triggers analysis without waiting for or reading the gate result, reviewers may mistakenly believe the PR was fully inspected.

Do not make every job a required merge condition without careful thought. Determine which checks protect the main branch, which are purely informational, and how to handle temporary unavailability of external services. Rules must be communicated clearly so developers know what needs fixing.

### 5.4. Pipeline Security and Reliability

Tokens for analysis services should be stored in the CI platform's secrets and granted only to jobs that need them. Never write tokens into logs, source code, command-line arguments prone to logging, or public artifacts. Grant least-privilege permissions to tokens and rotate them if exposure is suspected.

For pipelines running on code from forks or untrusted sources, understand the platform's secret-access policy before allowing jobs access. Limiting repository write permissions, controlling executed scripts, and pinning action/plugin versions help reduce risks from unexpected changes.

## 6. Connecting Git, Build, Test, and CI to Code Quality Inspection

Continuous quality inspection typically combines rules, quality profiles, quality gates, and metrics. These concepts serve distinct roles:

- **Rule** describes a condition or code pattern to detect, such as unsafe API usage, potential bugs, or hard-to-maintain structures.
- **Quality profile** is the set of rules selected and configured for a language or code scope.
- **Quality gate** is the set of conditions evaluating analysis results to decide pass or fail.
- **Coverage** reflects how much code tests execute; **duplication** reflects repeated code blocks as defined by the tool; **complexity** reflects control structure or code complexity per a specific metric.

Metrics are signals for investigation and improvement, not complete verdicts on design quality. High complexity may point to a hard-to-understand or hard-to-test function, yet context must be inspected before deciding to split functions or change design. Duplication can raise maintenance costs, yet some intentional repetition can be clearer than an overly complex abstraction. Low coverage points out unexecuted areas, while high coverage can still accompany weak tests.

### 6.1. Separating New Code from the Full Codebase

In a long-lived repository, many legacy issues may exist. If every PR is blocked by all historical problems, the team may struggle to improve incrementally. A common approach is setting strict conditions for new code while tracking quality debt across the whole codebase under a separate plan.

To achieve this, analysis configuration must accurately specify the base branch and new code range. Results must tie to the exact commit. If the base branch is wrong or Git history is incomplete, new code metrics may be inaccurate.

### 6.2. Classifying and Handling Alerts

When receiving an alert from analysis, read the code location, rule, severity, related data flow, and trigger condition. Then classify it:

| Finding Type | Appropriate Handling |
|---|---|
| Real issue within change scope | Fix code and add/adjust tests if needed |
| Real issue outside PR scope | Log it, create a follow-up task, and assess priority |
| False positive due to analysis limits or missing context | Verify with evidence; mark false positive only per team process |
| Intentionally accepted risk | Document rationale, scope, and approver/process per project policy |
| Alert no longer applicable after code changes | Re-run analysis to confirm updated status |

Do not disable rules in bulk or mark false positives solely to make the quality gate pass. Every exception should have an auditable rationale. For critical issues, prioritize assessing impact and exploitability before deciding when to fix.

## 7. Practical Workflow for a PR

Suppose a developer modifies an input validation feature. The following workflow can be applied:

1. **Update the base branch and create a working branch.** Confirm you are in the right repository, on the right branch, and the working tree holds no unintended changes.
2. **Make small, focused changes.** Write or update tests for valid inputs, invalid inputs, and important edge cases.
3. **Build and test locally.** Use the repository's standard commands; check exit codes and read reports on failure.
4. **Review the diff.** Confirm only needed files are included, with no secrets, artifacts, or personal environment files entering the commit.
5. **Commit and push.** Write a message describing the change, then open or update the PR.
6. **Read CI results.** Check the analyzed revision, build/test status, logs, and coverage report generation.
7. **Read analysis results.** Check new issues, coverage, duplication, complexity, and quality gate status. Triage alerts using evidence.
8. **Fix and re-run.** If errors exist, update code or configuration, push a new commit, and verify CI ran on the latest revision.
9. **Review and merge.** Merge only when required checks and the repository's review process are complete.

When CI fails, identify the first failing step and read its logs. For instance: checkout failures often relate to permissions or refs; dependency errors may stem from network, registry, or lockfiles; test failures can be functional bugs or flaky tests; missing coverage reports often point to path config or export steps; quality gate failures require reading the specific unmet condition. Categorizing by step prevents editing the wrong code when the actual cause lies in the environment or pipeline config.

## 8. Checklist of Knowledge and Configuration to Prepare

Before integrating quality inspection into commits, PRs, and CI, the team should confirm:

- [ ] Members know how to inspect `git status`, `git diff`, staging area, commits, and branch history.
- [ ] The repository has branch/PR conventions and identifies the base branch used for new code analysis.
- [ ] `.gitignore` properly excludes auto-generated files; required lockfiles and build configs are tracked in Git.
- [ ] Runtime, SDK, compiler, and build tool versions are explicitly defined.
- [ ] Standard build commands exist and run on both developer machines and CI.
- [ ] Standard test commands exist, tests have useful assertions, and test data is controlled.
- [ ] Test and coverage reports are generated in formats supported by the analysis tool.
- [ ] The team understands the limits of coverage, duplication, and complexity; no single metric is used alone to conclude quality.
- [ ] The pipeline runs on the exact revision and retains sufficient logs/artifacts for investigation.
- [ ] Secrets are stored and scoped appropriately; none appear in the repository or logs.
- [ ] Quality profiles and quality gates have owners, scopes, and clearly explained conditions.
- [ ] A workflow exists for triaging issues, handling false positives, and recording justified exceptions.
- [ ] Required status checks are clearly configured in branch protection rules.

## 9. Key Terms to Remember

| Term | Brief Meaning |
|---|---|
| Repository | Store holding source code and version history |
| Commit | Saved point of changes in Git history |
| Branch | Independent line of development |
| Pull request | Request to review and integrate changes into a target branch |
| Build | Process of compiling/packaging or preparing project outputs |
| Dependency | Library or component needed by the project to build/run |
| Artifact | Output file saved from a step or CI run |
| Unit/Integration/E2E test | Testing levels ranging from isolated units to end-to-end flows |
| Coverage | Metric of code executed when running tests |
| CI | Automated process to integrate and verify changes |
| Rule | Analysis condition used to detect a category of issues |
| Quality profile | Set of rules applied to a code scope/language |
| Quality gate | Conditions determining whether quality results pass or fail |
| Flaky test | Test with unstable outcomes across equivalent runs |

Only when Git provides the exact revision, builds produce consistent environments and artifacts, tests generate reliable evidence, and CI runs steps through the same workflow can quality analysis results be relied upon for PR decisions. This forms the foundation for teams to apply rules and quality profiles consistently, track coverage, duplication, and complexity, and use quality gates to prevent new code quality from degrading over time.