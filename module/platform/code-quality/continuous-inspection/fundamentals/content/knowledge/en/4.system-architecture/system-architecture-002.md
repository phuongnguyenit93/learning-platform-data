# Running Inspections on Local Machines or CI Runners

Continuous Inspection can run on a developer's local machine, on a CI runner, or both. Proper organization helps catch issues close to the time code is written while ensuring every change is evaluated in a controlled environment.

Local machines and CI runners serve different roles. A local machine gives the author fast feedback during development. A CI runner provides the shared baseline check for pull requests, main branches, and release workflows. Both places need to use the same core rules, measurements, and inspection commands so results do not conflict.

## 1. Two Execution Environments and Their Roles

### Inspections on a Local Machine

A local machine is the developer's working environment. Inspection tools can be invoked directly from the terminal, IDE, pre-commit hooks, or project scripts.

Checks suited for local execution usually include:

- Formatters and linters to catch formatting errors, syntax rules, or inappropriate code patterns.
- Unit tests and a subset of fast-running integration tests.
- Static analysis on changed files or modules.
- Generating coverage reports from local test runs.
- Quick checks of metrics such as complexity or duplication if supported by the tools.

The main benefit is that feedback arrives while the author is still working on that piece of code. Developers can fix issues immediately without waiting for a remote pipeline to complete.

However, results on local machines can vary among team members if runtime versions, dependencies, tools, configurations, or test data are inconsistent. A local machine may also lack the resources or permissions needed to run full analysis. Therefore, local results support development, while CI must run the project's authoritative inspection suite.

### Inspections on a CI Runner

A CI runner is the job execution environment orchestrated by the CI system. A runner may be a virtual machine, container, physical machine, or on-demand worker. When a push, pull request, or configured event occurs, the CI system creates jobs and dispatches them to an appropriate runner.

A runner typically performs these tasks:

1. Checks out the source code at the commit to be inspected.
2. Installs runtimes, dependencies, and tools at pinned versions.
3. Runs builds and test suites.
4. Generates analysis inputs, such as coverage reports.
5. Runs the scanner or quality analysis tools.
6. Sends results and reports to storage or the analysis service.
7. Returns pass or fail status to the commit/pull request.

The CI runner creates a reproducible evaluation environment shared across the team. This is typically where teams enforce mandatory conditions such as passing builds, passing tests, and a Quality Gate meeting policy.

## 2. Distinguishing CI Orchestrator, Runner, and Analysis Service

In a common architecture, these three components have distinct responsibilities:

- **CI orchestrator:** receives events, reads pipeline configuration, splits jobs, manages dependency ordering, tracks status, and dispatches runners.
- **CI runner:** executes actual commands in the allocated environment, including building, testing, generating reports, and running analysis tools.
- **Code quality analysis service:** manages rules, Quality Profiles, Quality Gates, stores analysis results, computes or aggregates metrics, and provides reports.

Analysis tools may run directly inside a process on the runner and then send results to the central service. Some tools also support fully local analysis or only output file-based reports. Exact deployment depends on the product, so clarify where analysis executes and where authoritative results are stored.

### High-Level Architecture Diagram

```mermaid
flowchart LR
    DEV["Developer"] -->|Commit / Push / PR| VCS["Git repository"]
    DEV -->|Quick check| LOCAL["Tools on local machine"]
    LOCAL -->|Local results| DEV
    VCS -->|Webhook / Event| CI["CI orchestrator"]
    CI -->|Assign job| RUNNER["CI runner"]
    RUNNER --> SRC["Checkout commit"]
    SRC --> BUILD["Build and tests"]
    BUILD --> REPORT["Coverage / test reports"]
    REPORT --> SCAN["Scanner / static analysis"]
    SCAN --> QUALITY["Quality analysis service"]
    QUALITY --> RULES["Rules / Quality Profile"]
    QUALITY --> GATE["Quality Gate and metrics"]
    GATE -->|Status / reports| CI
    CI -->|Check result| PR["Pull request / Commit status"]
    PR --> DEV
```

The diagram shows a typical deployment. A local machine may use the same scanner and send results to the central service if the tool supports it, or it may only run quick checks. Runners and the analysis service may reside in the same infrastructure or be operated separately.

The key distinction to keep clear is that **the runner executes jobs**, while **the orchestrator coordinates jobs**. The analysis service manages policies and inspection results. Do not conflate all three into a single component when designing access permissions or troubleshooting failures.

## 3. Designing a Unified Check Suite for Local Machines and CI

To avoid the "it works on my machine but fails on CI" problem, teams should standardize how checks are invoked. An effective approach is placing commands in project-managed scripts or tasks, and having IDEs, terminals, and CI invoke those same tasks.

For example, a project might provide conventional commands:

| Conventional Command | Purpose | Execution Environment |
|---|---|---|
| `quality:quick` | Formatter, lint, and fast checks | Local machine, CI |
| `quality:test` | Run tests and generate coverage reports | Local machine, CI |
| `quality:inspect` | Run static analysis with configured profile | Local machine, CI |
| `quality:verify` | Run standard verification suite before merge | CI; can run locally when needed |

The command names above are illustrative conventions; projects must map them to their actual tools and build system.

Elements that should be managed consistently include:

- Runtime, compiler, and package manager versions.
- Dependency and analysis tool versions.
- Rule configuration files, exclusions, and analysis parameters.
- How tests are run and coverage report paths.
- Reference branch and new code scope definition.
- Required environment variables and how credentials are supplied securely.

Lockfiles for dependencies and tool versions should be stored in the repository or an appropriate version management mechanism. Avoid relying on "latest" versions that change automatically, because the same commit can yield different results depending on when it runs.

### Example Shared Invocation from Terminal

A project can provide wrapper scripts so authors and CI use the exact same commands:

```bash
# Quick check before committing
./scripts/quality-quick.sh

# Run tests and generate coverage report
./scripts/quality-test.sh

# Run quality inspection per project configuration
./scripts/quality-inspect.sh
```

Script names only illustrate organization. In practice, teams build them based on their actual build system, ensuring a non-zero exit code when a mandatory condition fails and storing reports where CI can collect them.

## 4. Organizing the Pipeline on a CI Runner

An inspection pipeline should follow a clear sequence so downstream steps receive valid inputs. For instance, coverage analysis requires a coverage report generated from the test run corresponding to the exact same commit.

Typical workflow:

1. **Checkout:** fetch the exact commit or merge ref to evaluate. Record the SHA to link results.
2. **Prepare environment:** install runtimes and dependencies at pinned versions.
3. **Build:** compile or package to verify code can produce an artifact.
4. **Test:** run test suites and export result reports.
5. **Coverage:** collect coverage reports from that exact test run.
6. **Inspection:** run the scanner with the appropriate configuration, profile, and analysis scope.
7. **Quality Gate:** wait for or query gate status according to the tool's mechanism.
8. **Publish:** report results and status back to the pull request or tracking system.
9. **Cleanup:** remove temporary data, tokens, and sensitive workspaces per runner policy.

Builds, certain test suites, and static analysis can run in parallel if independent. However, coverage analysis must wait until the corresponding coverage report is ready. Quality Gate evaluation also needs to wait until analysis completes before returning the final status.

### Illustrative Pipeline Configuration Example

The snippet below describes a job sequence in workflow-like YAML syntax. Script names are illustrative placeholders to be replaced by real repository commands:

```yaml
name: code-quality

on:
  pull_request:
  push:
    branches:
      - main

jobs:
  inspect:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Prepare toolchain
        run: ./scripts/ci-setup.sh

      - name: Build and test
        run: ./scripts/quality-test.sh

      - name: Run inspection
        run: ./scripts/quality-inspect.sh

      - name: Publish reports
        if: always()
        run: ./scripts/quality-publish-reports.sh
```

This example helps visualize attaching checks to pull requests and the main branch. In a real system, choose organization-approved action versions and pin them by commit SHA when security policy requires it. Configure a Quality Gate wait step and appropriate failure status reporting for the tool in use; a scanner command completing does not necessarily mean the gate has passed.

## 5. Where Should Quality Profiles and Quality Gates Live?

Quality Profiles and Quality Gates are typically managed centrally in the analysis service or in version-controlled configuration, depending on tool capabilities.

- **Quality Profile** defines the rules applied to a language or group of projects, including parameters and finding severities.
- **Quality Gate** defines acceptance conditions for results, such as limits on new severe findings, minimum coverage, or maximum duplication per team goals.
- **Scanner** receives configuration or profile references, analyzes code in the runner workspace, and submits results.
- **Quality service** aggregates results and evaluates the gate, then returns status to the pipeline.

Do not create ad-hoc profiles on individual developer machines without syncing to team standards. If a tool supports local profiles, such configurations should serve experimentation and be distinguished from the configuration used for merge decisions.

For systems with existing technical debt, teams often place gate conditions on new code to avoid increasing issues in each pull request. Full-codebase analysis remains useful for baseline status reports and improvement plans. New code scope, reference branch, and time windows must be configured consistently across runs.

## 6. Generating and Passing Input Reports

Not all metrics are inferred by the scanner directly from source code. Some results require data from other tools.

### Coverage

Coverage usually requires running tests integrated with a coverage measurement tool. Tests generate a report in a format supported by the inspection tool. The scanner then reads this report to map coverage to source code.

Ensure that:

- Tests and the scanner use the same commit.
- Reports are generated before the analysis step.
- Report paths match scanner configuration.
- Stale reports are not retained from previous runs in reused workspaces.
- If tests fail, the pipeline handles status according to defined policy, preventing missing coverage reports from being misinterpreted as complete results.

High coverage alone does not prove tests are high quality. Teams need to review assertions, test data, and edge cases.

### Duplication

Analysis tools typically compare code structures or blocks using their own algorithms to detect duplication. Measurement may ignore minor differences such as variable names or formatting. Do not assume all tools compute duplication percentages identically.

When running on CI, keep file scopes and exclusions consistent. If excluding auto-generated files or vendor code, document the reason and manage the exclusion list as part of configuration.

### Complexity

Complexity may be computed at function, method, class, or other structural levels depending on the tool. The scanner must receive the right language, parser version, and source code. Results should be interpreted in business context; a high complexity score is a signal to review rather than automatic proof of bad design.

## 7. Runner Security and Reliability

CI runners may access source code, dependencies, artifacts, and sometimes tokens or credentials. Runner design must restrict privileges so an untrusted pull request cannot abuse organizational resources beyond allowed boundaries.

Key principles:

- **Least privilege:** grant repository read, status write, or analysis service access permissions only when a job truly needs them.
- **Secret management:** fetch tokens from CI secret stores; do not write tokens in YAML, scripts, logs, or committed configuration files.
- **Distinguish trigger origin:** pull requests from forks or untrusted origins should not receive secrets with write or deployment permissions.
- **Ephemeral runners:** prefer ephemeral runners or cleaned workspaces between jobs to prevent previous job data from affecting subsequent jobs.
- **Pin dependencies and actions:** control versions of actions, images, plugins, and packages; verify download sources.
- **Network restrictions:** allow connections only to required registries, artifact repositories, and services.
- **Protect logs and artifacts:** do not print sensitive environment variables; restrict who can download reports containing paths, source code, or internal info.
- **Do not run untrusted scripts with elevated privileges:** review how CI processes pipeline definitions and code supplied by pull requests.

When sending analysis results to a central service, tokens should have minimal permissions and scope. Fetching or executing scripts from pull requests requires careful review, especially when the job has access to secrets.

## 8. Handling Common Scenarios

| Scenario | Possible Cause | How to Check and Resolve |
|---|---|---|
| Passes locally but fails on CI | Different runtime versions, dependencies, environment variables, or commands | Compare versions, lockfiles, configs, and actual commands; re-run using CI container/toolchain if available |
| CI reports 0% coverage or missing data | Tests did not generate report, wrong path, or scanner ran before tests | Check test logs, report files, format, and step ordering |
| Scanner finished but Quality Gate has no status | Server-side analysis still processing or pipeline not waiting for results | Check task ID, processing status, and gate wait step |
| Results differ between two runs | Profile, rules, baseline, dependencies, or scanner version changed | Check configuration and versions attached to each analysis run |
| Job fails due to timeout | Runner lacks resources, slow dependency downloads, or overly large analysis | Review logs and step durations; optimize caching, resources, and run scope |
| Local analysis cannot submit results | Missing permissions, expired token, wrong URL, or unreachable service | Check connection settings and permissions; never log tokens while diagnosing |
| Warnings only appear on CI | CI runs fuller analysis, uses a different profile, or receives extra data | Compare profiles, new code scope, file exclusions, and input reports |

When investigating failures, distinguish pipeline execution errors from code quality failures. A runner failing to download dependencies or connect to the analysis service is an infrastructure or configuration error. A Quality Gate failing after analysis completes is a quality evaluation outcome based on configured conditions.

## 9. Choosing the Right Execution Strategy

Not every project needs to run full analysis on local machines. Choose a strategy based on feedback time, resources, and risk level:

| Strategy | When Suitable | Notes |
|---|---|---|
| Primarily local execution | Small projects, lightweight tools, teams needing fast feedback | Still maintain CI for consistent verification before merge |
| Fast local, full CI | Most projects with pull requests and pipelines | Share scripts and configurations to minimize divergence |
| Centralized analysis on CI | Heavy analysis, requiring special access or resources | Provide instructions for running fast local checks so authors do not wait on everything |
| Self-managed runners with central analysis service | Source code or dependencies must stay within private networks | Must manage runner updates, access control, and scalability |

A practical starting point is running formatters, linters, and fast unit tests locally; running builds, full tests, new code analysis, and Quality Gates on CI. After observing execution times and common errors, teams can shift suitable checks locally or offload heavy jobs to dedicated runners.

## 10. Implementation Design Checklist

- [ ] Team has defined which checks run locally and which are mandatory on CI.
- [ ] Local machines and CI use the same toolchain versions, dependencies, and core configuration.
- [ ] CI runner checks out the exact commit and links results to the corresponding SHA.
- [ ] Tests generate coverage reports before the scanner reads them.
- [ ] Scanner uses the right Quality Profile and new code scope.
- [ ] Pipeline waits for Quality Gate results before deciding the final status.
- [ ] Results are displayed on commits or pull requests with clear reasoning.
- [ ] Runners enforce least privilege, secrets are protected, and workspaces are cleaned.
- [ ] Team distinguishes infrastructure errors from quality findings.
- [ ] Execution duration, stability, and metric trends are monitored.

## Conclusion

Running Continuous Inspection on local machines gives developers early feedback while writing code. CI runners provide a standardized, reproducible check environment serving as the shared baseline for pull requests and main branches. The CI orchestrator coordinates jobs, the runner executes commands, and the analysis service manages rules, Quality Profiles, Quality Gates, and results.

By standardizing toolchains, scripts, input reports, analysis scopes, and access permissions, teams can keep results consistent between local machines and CI. As a result, coverage, duplication, complexity, and other warnings become reliable signals to improve code quality with every change.
