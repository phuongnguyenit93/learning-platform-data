# Identifying Projects, Branches, Commits, and Analysis Runs

In the **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS** module, code quality evaluation is integrated into commits, pull requests (PRs), and CI through rules, quality profiles, quality gates, and metrics such as coverage, duplication, and complexity. For analysis results to be trustworthy and comparable, the system must accurately identify **which project**, **which branch**, **which commit**, and **which analysis run** is being processed.

These four identifiers are linked yet serve distinct roles. A project defines the code scope and quality configuration. A branch describes a line of development inside a repository. A commit identifies an exact immutable source code revision. An analysis run records the output of a single tool execution on a specific code revision with a specific configuration and input data.

If a pipeline inspects the right code but attaches results to the wrong project, branch, or commit, dashboards can show misleading data, PRs can receive wrong statuses, and teams cannot trace root causes. Therefore, identification is the foundation of a continuous inspection architecture.

## 1. Four Core Identification Concepts

### 1.1. Project

A project is the unit for managing source code and quality results within an analysis system. Each project typically has a stable identifier key, such as a project key, used to link a repository or code scope to configuration and analysis data.

A project may store:

- Project key and display name.
- Repository or analyzed source paths.
- Languages and project type.
- Applied quality profiles.
- Quality gates and quality conditions.
- Exclusion configurations, source directories, and test directories.
- Branches, PRs, and analysis history.
- Lists of issues, metrics, and reports.

The display name can change for readability, while the project key generally needs to stay stable for CI integration and data references. Avoid generating a new key per branch or per commit if the architecture intends to manage them under a single project.

One repository can map to one analysis project. In some architectures, a monorepo can be split into multiple analysis projects by service or component. That choice depends on code ownership boundaries, configuration, and organizational reporting needs.

### 1.2. Branch

A branch is a named reference to a line of development in a version control system. For example:

- main: the primary branch, typically representing a stable development state.
- develop: an integration branch for ongoing changes, if used by the team's workflow.
- feature/refund-flow: a branch implementing a feature.
- release/2.4: a branch preparing a release.
- hotfix/payment-timeout: an urgent bug-fix branch.

Branch names help the system distinguish development contexts and display results in the right place. However, a branch is a movable reference: after each push, it can point to a new commit.

Consequently, a branch name alone is insufficient to pinpoint the exact source code of an analysis run. The system needs both the branch name and the corresponding commit SHA.

Some analysis platforms distinguish a main branch from secondary branches. The main branch typically serves as the reference for overall quality trends or defining new code. The main branch in the analysis system must match what the repository and CI treat as the canonical branch. If misconfigured, historical data and New Code comparisons can become inaccurate.

### 1.3. Commit

A commit is a recorded snapshot of changes in a version control system. A commit SHA or commit hash identifies a specific commit object. In Git, the SHA is an immutable content identifier: when code changes and a new commit is created, the SHA changes too.

A commit is typically associated with:

- A list of changes relative to parent commit(s).
- Author and committer.
- Commit timestamp.
- Commit message describing the change.
- References to parent commits.
- A SHA used to retrieve the exact revision.

In CI, the commit SHA is critical evidence confirming the scanner analyzed the right revision. If a job is triggered by a PR but accidentally checks out the target branch or an older commit, analysis results will not reflect the current PR contents.

A branch name can move to point at another commit while a pipeline is running. Therefore, the pipeline should capture the actual checked-out SHA and use that SHA consistently across build, test, coverage, and analysis steps.

### 1.4. Analysis

An analysis is a single execution where tools process source code and related inputs, apply selected configurations, and generate results. One analysis can be viewed as a point-in-time snapshot of results.

Information typically stored or queried includes:

- Project key.
- Branch name or PR metadata.
- Commit SHA.
- Analysis timestamp.
- Scanner, analyzer, or engine version.
- Quality profile and related configuration.
- Analyzed source scope.
- Imported coverage reports and test data.
- Issues, metrics, and quality gate status.
- Completion or failure status of the analysis.

A pipeline run and an analysis are not necessarily the same entity. A pipeline run is an execution of a CI workflow; it can contain multiple jobs. An analysis is the output generated by an inspection tool in a specific job or step. One pipeline can produce multiple analysis results for different projects or branches.

If the same commit is analyzed multiple times with different configurations, those runs may produce different results. When investigating, examine both the SHA and the configuration used in that specific analysis.

## 2. Relationships Among Project, Branch, Commit, and Analysis

The identification hierarchy can be visualized as follows:

~~~mermaid
flowchart TD
    P["Project: project key"] --> M["Main branch: main"]
    P --> F["Feature branch: feature/refund-flow"]
    M --> C1["Commit: SHA A"]
    M --> C2["Commit: SHA B"]
    F --> C3["Commit: SHA C"]
    C1 --> A1["Analysis A1"]
    C2 --> A2["Analysis A2"]
    C3 --> A3["Analysis A3"]
    A1 --> R1["Issues + Metrics + Gate"]
    A2 --> R2["Issues + Metrics + Gate"]
    A3 --> R3["Issues + Metrics + Gate"]
~~~

Relationships to keep consistent:

- One project manages one or more analyzed branches.
- Each branch points to one specific commit at a given point in time.
- One commit can be analyzed once or multiple times.
- Every analysis must reference the right project and the right revision.
- PR analysis must bind to the right PR, source branch, target branch, and source commit under inspection.

A branch is the development context, a commit is the concrete code revision, and an analysis is the tool's output on that revision. When reports show an issue or metric, users must be able to trace back to the exact commit and analysis run.

### 2.1. Example of Identifier Relationships

Suppose the repository payment-platform has project key payment-platform in the analysis system. A developer creates branch feature/refund-flow from main, then pushes commit a81f2c....

| Attribute | Example Value | Meaning |
|---|---|---|
| Project key | payment-platform | Quality management unit |
| Repository | org/payment-platform | Code source |
| Main branch | main | Primary development reference |
| Branch | feature/refund-flow | Active implementation branch |
| Commit SHA | a81f2c... | Exact revision analyzed |
| Pull request | #248 | Request to merge source branch into target branch |
| Analysis ID | analysis-2026-04-18-001 | Example analysis result identifier |
| Quality gate | Failed | Verdict from applying policy to the analysis |

The values above merely illustrate data linkage. Field names, analysis ID formats, and storage models depend on the platform.

## 3. Identification in Commit and Pull Request Workflows

### 3.1. Commit Analysis

When a developer pushes a commit to a repository, a webhook or CI trigger can start a pipeline. The pipeline must identify:

1. Which repository changed.
2. Which branch received the commit.
3. Which commit SHA to build and analyze.
4. Which project key corresponds to the repository or code component.
5. Which test and coverage reports belong to that commit.

If commits are pushed in rapid succession, pipelines may run concurrently for multiple SHAs. Results from each run must be bound to its corresponding revision so runs do not overwrite or display the wrong outcomes.

Example:

~~~text
feature/refund-flow
  ├── commit A: add refund API
  ├── commit B: add permission check
  └── commit C: fix timeout handling

Pipeline A -> analyzes commit A
Pipeline B -> analyzes commit B
Pipeline C -> analyzes commit C
~~~

Once pipeline C completes, the PR must show the status of the latest revision requested for inspection. An older pipeline finishing late must not revert the PR to showing an older commit's status as if it were current. CI platforms and analysis integrations need revision-aware mechanisms to update statuses accurately.

### 3.2. Pull Request Analysis

A PR connects a source branch to a target branch. PR analysis typically requires:

- Project key.
- PR number or ID.
- Source branch name.
- Target branch name.
- Commit SHA of the PR revision under inspection.
- Comparison baseline or SCM info required to identify changed code.

For example, PR #248 has source branch feature/refund-flow and target branch main. The scanner must analyze the corresponding source revision's contents while knowing the target branch to identify changed code and attach results to the right PR.

PR analysis usually focuses on new code or changed code in the PR. However, exact scoping depends on the platform: some systems analyze the entire source branch and compute New Code; others use PR metadata and SCM diffs to bind results to changed lines.

Do not assume every issue appearing on a PR was introduced by that PR. An issue may have pre-existed on the source branch or been detected in legacy code. Rely on New Code scope, diffs, and issue metadata to distinguish them.

### 3.3. Source Branch and Target Branch

These two branches have distinct roles:

- **Source branch:** contains the proposed changes.
- **Target branch:** the branch into which changes will be merged.

If source and target are swapped, or if target does not match the actual destination branch, comparisons can break. This affects New Code detection, new issues, diffs, and PR status.

When a PR updates after a push, the source branch SHA changes. The pipeline must analyze the new SHA and report status for the right PR. When the target branch changes, some platforms may require re-running or updating the analysis to reflect the new baseline.

## 4. Main Branch and Quality Baseline

The main branch plays a key role in tracking overall quality and defining new code. In many workflows, main is the primary branch, though the actual branch name may differ.

### 4.1. Configuring the Right Main Branch

Main branch configuration must stay consistent across:

- The repository and the team's Git conventions.
- Branch settings in the analysis system.
- CI trigger configurations.
- Merge and release policies.
- The reference baseline used for New Code.

If a repository uses trunk while the analysis system still treats an old master branch as main, dashboards can show incorrect context. PRs targeting trunk may also be computed against the wrong baseline.

Confirm the main branch when creating a project, changing repository conventions, or migrating repositories. After changing it, check history and how the platform handles data from the previous branch.

### 4.2. New Code and Baseline

New Code is the scope of code identified as new relative to a reference milestone. Depending on the tool, this reference can be:

- A reference branch.
- A release version.
- A specific commit.
- A time period.
- A change-detection mechanism provided by the platform.

Baselines help the system separate new issues from pre-existing technical debt. Quality gates can apply conditions to New Code to prevent PRs from introducing new problems into the codebase without forcing every change to fix all legacy issues.

For instance, a project already has 120 code smell issues on the main branch. A PR adds 2 new issues. If the gate tracks New Code only, the team can require zero new critical issues and enforce coverage thresholds on new code, while managing the 120 existing issues via the backlog.

For comparisons to remain meaningful, the baseline must be defined stably. Changing the reference point arbitrarily across runs causes new issue counts and New Code metrics to fluctuate even without corresponding code changes.

### 4.3. Distinguishing Overall Code Quality from New Code Quality

| Scope | Purpose | Question Answered |
|---|---|---|
| Overall code | Track cumulative state and technical debt | What is the current quality of the entire codebase? |
| New Code | Control the impact of recent changes | Does this change introduce new issues into the project? |
| PR diff | Directly inspect proposed changes | Which lines in this PR need review or fixing? |

Scopes may share underlying data, yet they should not be conflated. An overall project dashboard may list legacy issues, whereas a PR gate may inspect only new code. Reviewers must understand the scope before interpreting metrics.

## 5. Metadata to Pass to the Scanner and CI

The scanner needs sufficient information to bind results to the right project and revision. Depending on the platform, some metadata may be auto-detected from CI environment variables or passed explicitly as parameters.

A conceptual configuration can look like this:

~~~yaml
analysis:
  project_key: payment-platform
  repository: org/payment-platform
  branch:
    name: feature/refund-flow
    main_branch: main
  revision:
    commit_sha: a81f2c7
  pull_request:
    id: "248"
    source_branch: feature/refund-flow
    target_branch: main
  inputs:
    source_paths:
      - src
    test_paths:
      - tests
    coverage_report: reports/coverage.xml
~~~

This YAML illustrates the metadata model, not a drop-in configuration file for a specific product. Parameter names, passing mechanisms, and auto-detection depend on the scanner, CI provider, and analysis platform.

### 5.1. Project Key

A project key should be:

- Stable across runs.
- Unique within the management system.
- Granted appropriate permissions for the CI token or account.
- Matched to an already created and configured project.
- Centrally managed so each pipeline does not invent a different key.

If the project key is wrong, the scanner may reject analysis or create results under a different project if permissions and settings allow. This fragments history and dashboards.

### 5.2. Branch Name and Pull Request Metadata

The branch name must match the actual branch according to repository conventions. Avoid manually assembling or trimming branch names from ref strings without understanding the exact format returned by the CI provider.

For PRs, distinguish the environment variables for source branch, target branch, and PR number. Some CI systems check out a synthetic merge commit rather than the raw source commit. In such cases, understand which SHA or metadata the scanner requires to identify the PR accurately.

### 5.3. Commit SHA

Extract the SHA from the revision actually checked out in the job, not from a reference that might move later. If a pipeline checks out code multiple times or switches branches between jobs, ensure build, test, and analysis use the exact same revision.

Record the SHA in logs or artifact metadata for cross-checking during investigations. Never store only the branch name, since the branch may later advance to newer commits.

### 5.4. Source Scope and Test Reports

Correct identifiers alone are not enough if the scanner reads the wrong code scope or imports the wrong coverage report. The pipeline must ensure:

- Source paths point to code belonging to the project.
- Test paths are identified accurately per configuration.
- Coverage reports are generated by tests from the same revision.
- Report format and paths match the scanner.
- Generated code, vendor code, or out-of-scope code is handled under an explicit policy.

If a coverage report from another job or another commit is imported, metrics will not match the analyzed code. Bind artifacts to the commit SHA or pipeline run to avoid mixing data.

## 6. Architecture Flow from Repository to Quality Results

A common integration architecture consists of the repository, CI, scanner, analysis system, and results display.

~~~mermaid
flowchart LR
    A["Git Repository"] --> B["CI Trigger"]
    B --> C["Checkout exact commit"]
    C --> D["Build and Test"]
    D --> E["Coverage Report"]
    C --> F["Scanner"]
    E --> F
    F --> G["Analysis Server"]
    G --> H["Project / Branch / PR"]
    G --> I["Issues and Metrics"]
    I --> J["Quality Gate"]
    J --> K["PR Status / Dashboard"]
    K --> L["Review and merge decision"]
~~~

### 6.1. Repository

The repository is the canonical source of code. It supplies commits, branches, tags, change history, and PR details through the source control platform. Every analysis run must start from an identifiable, retrievable revision.

### 6.2. CI Runner

The CI runner executes workflows. It checks out code, installs dependencies, builds, runs tests, and invokes the scanner. CI must keep project key, branch/PR metadata, and commit SHA consistent across steps.

Runners may operate on ephemeral virtual machines or container environments. Because environments can be recreated cleanly on every run, analysis configuration should be stored in the repository or CI system for reproducibility.

### 6.3. Scanner and Analyzer

The scanner collects source code, configuration, SCM data, and test reports, then submits data to the analysis system. The analyzer applies rules/profiles and computes or aggregates metrics supported by the platform.

Scanner and analyzer versions can affect results. When upgrading, record versions and monitor changes to explain shifts in issues or metrics.

### 6.4. Analysis Server

The analysis server ingests data, processes results, and stores them by project and branch or PR. It supplies issues, metrics, history, and gate statuses to dashboards or PR integrations.

A scanner completing submission does not guarantee analysis processing has finished. Some platforms process asynchronously. Pipelines should wait for the final analysis status via supported integration mechanisms before concluding whether a gate Passed or Failed.

### 6.5. PR and Dashboard

Final results must appear in the right place:

- Project dashboard for overall status.
- Branch dashboard for a specific development line.
- PR decoration or check status for the change under review.
- Detailed reports to inspect issues, view metrics, and trace root causes.

If identifiers are wrong, results may appear under another dashboard or the PR may never receive a status. Therefore, verify both analysis data and display targets.

## 7. Common Identification Errors and How to Investigate

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| Results appear in another project | Wrong project key or wrong CI variable used | Check scanner parameters and project key in logs |
| Branch does not appear in dashboard | Branch name not passed or wrong convention | Compare branch name at checkout with submitted metadata |
| PR does not receive analysis status | Missing PR ID, wrong source/target branch, or token lacks permissions | Check PR metadata, integration permissions, and scanner logs |
| Dashboard shows an old commit | Job analyzed an older revision or older pipeline finished late | Compare commit SHA in CI with SHA on dashboard |
| Coverage empty or mismatched | Report not generated, wrong path, or belongs to another revision | Check coverage artifact, SHA, and import logs |
| New issues spiked unexpectedly | Wrong baseline, main branch, or New Code scope | Check main branch configuration and baseline reference |
| Analysis recorded multiple times | Multiple jobs submitted results for the same project/branch/revision or uncontrolled retries | Check triggers, job matrices, and analysis history |
| PR compared against wrong target branch | Inaccurate target branch metadata | Cross-check PR settings against repository |

### 7.1. Checking Out the Wrong Revision

A common error is a pipeline triggered by a PR checking out the repository's default branch instead. The scanner then inspects main branch code rather than the source revision.

How to check:

1. Inspect the checked-out commit SHA in logs.
2. Compare that SHA with the PR's revision.
3. Check CI triggers and checkout strategy.
4. Verify build, test, and analysis jobs all use the exact same revision.
5. Re-run the pipeline on the right revision.

### 7.2. Shallow Clones and Missing SCM History

Some pipelines check out repositories with truncated history (shallow clones) to save time. However, scanners or PR analysis features may need SCM history, merge bases, or blame info to identify changes.

Without sufficient history, the system may fail to accurately detect new lines, authors, or comparison scopes. Check platform requirements and fetch depth settings. When needed, configure CI to fetch full history or relevant commits per scanner guidelines.

### 7.3. Detached HEAD and Branch Names

Some CI systems check out a commit SHA directly in detached HEAD state. The source code is right, yet the branch name may not be available as in a normal branch checkout.

If the scanner cannot auto-detect the branch name from CI metadata, the pipeline must pass the branch name explicitly using a supported mechanism. Do not parse branch names from ref strings without handling PRs, tags, and merge refs properly.

### 7.4. Multiple Jobs Writing Results Concurrently

In pipelines with job matrices or multiple workflows, multiple scanners might submit results simultaneously for the same project and branch. If they represent different modules or configurations yet write into the same scope, data can collide or the latest status becomes ambiguous.

Define clear project boundaries and per-job responsibilities. If one project has multiple analysis steps, use platform-supported aggregation mechanisms or ordered processing. Avoid having independent jobs overwrite the same branch result without a clear convention.

## 8. Organizing Projects in Monorepos and Multi-Repository Setups

One repository does not always map one-to-one to one analysis project. In a monorepo, a single repository may hold multiple services, libraries, or applications. Teams must decide whether to inspect at the repository level or split into multiple projects.

### 8.1. One Project for the Entire Monorepo

Suitable when:

- Components share the same development lifecycle.
- A single team owns and is accountable for quality.
- Rule/profile and quality gate configs are fairly uniform.
- The team wants an overall quality report for the whole repository.

The advantage is centralized management and an easy big-picture view. However, issues and metrics can become hard to attribute per service when the codebase grows large and multiple teams collaborate.

### 8.2. Multiple Projects per Component

Suitable when:

- Services have distinct owners and release schedules.
- Technologies or quality profiles differ.
- Quality gates need component-specific conditions.
- Teams want independent dashboards and quality backlogs.

When splitting, standardize project keys and define isolated source paths. A change in a monorepo can trigger inspection of multiple projects if it touches shared libraries. Pipelines should avoid redundant scans while ensuring dependent components are still verified.

### 8.3. Reference Decision Table

| Criterion | Single Project | Multiple Projects |
|---|---|---|
| Ownership | Unified team | Multiple independent teams |
| Quality profile | Similar across components | Significantly different |
| Quality gate | Shared policy | Component-specific policies |
| Release lifecycle | Largely coupled | Independent |
| Reporting | Needs repository-wide view | Needs isolated analysis and accountability |

No single split fits every monorepo. Balance independence, traceability, operational complexity, and reporting needs.

## 9. Ensuring Traceability and Reproducibility

An analysis result is useful long-term only when the team can tell where it came from and reproduce investigations.

Every analysis run should allow tracing at least the following information:

| Data Category | Information to Store or Query |
|---|---|
| Code source | Repository URL or identifier, project key |
| Git context | Branch, PR ID if applicable, target branch |
| Revision | Checked-out commit SHA |
| CI | Pipeline run ID, job ID, run timestamp |
| Tooling | Scanner/analyzer version |
| Configuration | Quality profile, gate, and key parameters |
| Scope | Source paths, exclusions, test paths |
| Test data | Coverage report type, revision generating the report |
| Results | Analysis ID, issues, metrics, gate status |

Not every platform shows every field on one screen. Teams can combine CI logs, artifacts, and analysis metadata to reconstruct context.

### 9.1. Separating Static Data from Per-Run Data

Some information remains stable over long periods:

- Project key.
- Repository mapping.
- Main branch convention.
- Quality gate policy.
- Monorepo project split rules.

Some information changes on every run:

- Branch head SHA.
- PR ID or PR status.
- Pipeline run ID.
- Analysis ID.
- Tool versions.
- Coverage reports and metrics.
- Gate status.

Manage stable settings in version-controlled config or administrative settings. Per-run metadata should be recorded automatically to prevent manual errors.

### 9.2. Using the Same Revision Throughout the Pipeline

Builds, tests, coverage generation, and quality inspection must use the same commit. If steps run on different revisions, reports lose consistency.

Example mismatch:

- Build uses commit A.
- Tests run after checking out commit B.
- Coverage is produced from commit B.
- Scanner analyzes commit C.

Here, coverage and issues do not describe the same source code. The pipeline may still exit cleanly, yet results are untrustworthy.

An operational rule is pinning the SHA as soon as the job begins and passing that value across all required steps. If the pipeline creates a synthetic merge commit for a PR, record that revision type explicitly and how the scanner links it to the PR.

### 9.3. Managing Access Permissions

The scanner typically needs a token or credentials to send results to the analysis server and may need permission to read PR metadata. You should:

- Use tokens with the minimum required permission scope.
- Store secrets in CI secret stores.
- Never print tokens into logs or artifacts.
- Separate repository read permissions from analysis submission permissions.
- Rotate tokens per organizational policy.
- Check integration app permissions when PR decoration stops working.

Distinguish authentication or permission errors from quality failures. A scanner failing to upload because of an expired token does not mean the quality gate Failed.

## 10. End-to-End Example: A PR from Commit to Quality Gate

Suppose a team develops a payment service in repository payment-platform. The project key is payment-platform, and the main branch is main.

A developer opens PR #248 with source branch feature/refund-flow and target branch main. The latest commit is a81f2c7.

Processing flow:

1. The repository emits an event when the PR is created or updated.
2. CI receives the PR ID, source branch, target branch, and revision to check.
3. The runner checks out commit a81f2c7.
4. Build and tests run on that revision.
5. The coverage tool generates a report from that exact test run.
6. The scanner submits project key, PR metadata, commit SHA, source code, and coverage report.
7. The analysis server processes data and generates issues and metrics.
8. The quality gate applies configured conditions.
9. Status is attached to PR #248 and the corresponding revision.
10. Reviewers examine results alongside diffs and test reports to decide next steps.

Example output:

| Attribute | Result |
|---|---|
| Project | payment-platform |
| PR | #248 |
| Source branch | feature/refund-flow |
| Target branch | main |
| Commit | a81f2c7 |
| Analysis | Completed |
| New Code coverage | 87% |
| New Code duplication | 2.1% |
| New critical issues | 0 |
| Quality gate | Passed |

If the PR receives a new commit d912b6e, the pipeline must produce results for the new revision. Reviewers must inspect the status attached to d912b6e rather than relying on the Passed status of a81f2c7.

If an older pipeline completes after a newer one, the integration must preserve revision ordering so the PR status never regresses to an earlier outcome. That is why commit SHAs and PR metadata must be passed consistently.

## 11. Project Identification Configuration Checklist

When setting up or troubleshooting a continuous inspection integration, verify:

- [ ] Project key is stable and points to the right repository or code component.
- [ ] Display name and project key are clearly distinguished.
- [ ] Main branch in the analysis system matches the repository's primary branch.
- [ ] CI identifies the right branch name for every run.
- [ ] Commit SHA is captured from the actual checked-out revision.
- [ ] Build, tests, coverage, and scanner use the same revision.
- [ ] PR ID, source branch, and target branch are passed accurately.
- [ ] Scanner sends results to the right project and right branch/PR.
- [ ] New Code baseline is configured and maintained consistently.
- [ ] Source paths, test paths, and exclusions reflect the true code scope.
- [ ] Coverage reports belong to the same commit being analyzed.
- [ ] SCM history is sufficient for required branch/PR features.
- [ ] Jobs do not unintentionally overwrite each other's results.
- [ ] Analysis ID, pipeline run ID, and commit SHA are traceable.
- [ ] Tokens and integration permissions are managed securely.
- [ ] PR displays status for the latest revision requiring inspection.

## Conclusion

Project, branch, commit, and analysis are four linked identification layers that ensure continuous inspection results have accurate context. The project defines quality management scope; the branch identifies the line of development; the commit pins the exact code version; and the analysis records tool outputs for a specific revision and configuration. When CI passes accurate project keys, branch/PR metadata, and commit SHAs—and binds coverage and reports to the same revision—teams can track New Code, trace issues, read quality gates, and make review/merge decisions based on reliable data.
