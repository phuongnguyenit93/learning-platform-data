# Distinguishing Full-Code Scans from Changed-Code Evaluation

A project may have accumulated many quality issues over the years. If every pull request (PR) had to resolve all legacy issues, the team would struggle to maintain delivery pace. Yet if only modified lines are checked, the team could miss risks in related code or fail to notice overall quality degrading. Therefore, continuous inspection must coordinate two scopes: scanning the full codebase to understand codebase health, and evaluating changed code to prevent new issues from entering the main branch.

Within **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, this lesson explains how to choose analysis scope, establish a baseline, apply rules and quality profiles consistently, set quality gates for new code, and interpret coverage, duplication, and complexity metrics in the right scope. The goal is to help teams surface existing technical debt, control the risk of each change, and improve quality based on evidence.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish a full-codebase scan from changed-code analysis.
- Explain the benefits and limitations of each inspection scope.
- Distinguish analysis execution scope from quality gate evaluation scope.
- Choose an appropriate baseline for PRs and keep baselines consistent across runs.
- Interpret coverage, duplication, complexity, and issues in overall vs. new-code scope.
- Design a workflow combining PR checks with scheduled scans on the main branch.

## 2. Two inspection scopes

### Full-code scan

A full-code scan runs analysis across all files in the configured project scope. Scope typically includes source code maintained by the team; it may include test code depending on policy and tool capabilities. Directories such as generated code, third-party libraries, or build outputs are usually handled under separate rules to avoid noisy reports.

A full scan helps answer the question: **What is the current health of the codebase?** Results can reveal pre-existing issues, areas with high duplication, components with high complexity, or low overall coverage.

### Changed-code analysis

Changed-code analysis focuses on files or lines added or modified in a specific change, such as a commit, PR, or set of commits since a reference point. The tool may analyze only the changed files, or still analyze full project context while evaluating certain quality conditions only on new code. Implementation depends on the tool and configuration.

This scope answers the question: **Does the current change introduce new issues into the project?** Teams can check new issues, coverage of new code, new duplication, and complexity introduced by the change.

### Quick comparison

| Aspect | Full-code scan | Changed-code analysis |
|---|---|---|
| Scope | All files in the configured project scope. | Files or lines related to the commit/PR compared to a baseline. |
| Purpose | Measure current health and detect accumulated technical debt. | Prevent new changes from degrading quality. |
| Best timing | Initial setup, on the main branch, on a schedule, or before release milestones. | In the IDE, pre-commit, in PRs, and when checking a commit. |
| Key outputs | Overall metrics and issue list across the whole codebase. | Issues and metrics tied to new or changed code. |
| Strengths | Broad visibility; finds issues outside the current diff. | Focused feedback, usually less noise when the project has heavy legacy technical debt. |
| Limitations | Can take time and surface many old warnings requiring triage. | Depends on baseline and SCM data; may miss pre-existing issues or impacts wider than the diff. |

The two scopes serve complementary purposes. A team doing only full scans may be overwhelmed by old technical debt. A team doing only changed-code evaluation may keep PRs clean without knowing where risky areas exist in the codebase.

## 3. Distinguishing analysis execution scope from evaluation scope

This is a common point of confusion. **Analysis execution scope** describes which files or data the tool actually reads and analyzes. **Evaluation scope** describes the result set used to compute metrics or decide the quality gate.

For example, a PR pipeline may need to load and analyze the entire project to understand cross-module relationships, resolve data types, or build a dependency graph. However, the quality gate may apply coverage, duplication, and new-issue conditions only to the changed code. Conversely, a tool might run in incremental mode over a limited set of files and emit results only for those files.

Therefore, when reading configurations or reports, answer two separate questions:

1. What did the tool analyze to gain sufficient context and produce findings?
2. Which findings or metrics are counted in the quality gate for this run?

Do not conclude that a report "only inspects new code" merely because the quality gate evaluates only new code. Likewise, the fact that a tool analyzes the whole project does not mean every legacy issue must block a PR. Read gate conditions and how the tool defines new code explicitly.

```mermaid
flowchart TD
    A[PR changes] --> B[CI fetches code and project config]
    B --> C[Analysis execution scope]
    C --> D[Findings and metrics]
    D --> E[Apply baseline to identify new code]
    E --> F[Quality gate evaluation scope]
    F --> G{Gate passed?}
    G -- Yes --> H[Proceed to review and merge per workflow]
    G -- No --> I[Triage and resolve new issues]
```

## 4. When is a full-code scan needed?

Full scans are especially useful in the following scenarios:

- **Setting up continuous inspection for the first time.** The team needs to know the baseline state before setting improvement targets.
- **Evaluating the main branch.** After multiple PRs merge, a full scan refreshes the codebase's quality picture.
- **Scheduled monitoring.** Periodic scans can uncover issues caused by configuration, dependencies, or interacting changes that individual PRs do not fully show.
- **Before releases or major changes.** Teams need to review risky areas, technical debt, and critical quality conditions.
- **Investigating an unusual trend.** When coverage drops, duplication rises, or complexity concentrates in a module, a full scan provides data to pinpoint areas to inspect.

### Establishing an initial baseline

On the first run, the report may contain many pre-existing issues. Do not rush to set a quality gate demanding all old issues disappear before the team can continue development. Instead:

1. Run a full scan with accurate source, test, and project scope settings.
2. Check enabled rules in the quality profile and confirm they match the languages, frameworks, and team standards.
3. Triage issues by type, severity, module, and risk.
4. Identify issues needing immediate fixes, issues to schedule, and findings needing verification.
5. Record the baseline using the tool's mechanism and define how legacy technical debt will be tracked.
6. Set a gate for new code to stop new issues from being added while the team gradually works down the rest.

A baseline is not an excuse to ignore critical risks. High-impact bugs or security issues still require handling per organizational policy, even if they sit in legacy code.

## 5. When is changed-code evaluation needed?

Changed-code evaluation fits feedback points close to development activity:

- **In the IDE:** inspect warnings on the file or region being edited to fix early.
- **Pre-commit:** check staged diffs, lint, tests, and rules applying to changed parts.
- **In a PR:** compare source branch to target branch, display new findings, and enforce the quality gate.
- **After review fixes:** re-run analysis to confirm warnings were resolved and no new issues arose.

Change scope is usually derived from the version control system (SCM), such as Git. For a PR, the tool needs the target branch and the common ancestor between source and target branches. If target branch data is missing, the clone is too shallow, or SCM metadata is incomplete, the tool may fail to identify new files or lines properly.

Illustrative example to inspect changed files compared to `main`:

```sh
git fetch origin
git diff --name-only origin/main...HEAD
git diff --unified=0 origin/main...HEAD
```

The first command lists changed files; the latter shows diffs with zero context lines. The triple-dot syntax in `git diff` compares the current branch from the common ancestor of both branches. This is a way to inspect scope with Git, not a substitute for configuring or running a code quality analysis tool.

## 6. The baseline determines what counts as new code

A baseline is the reference point the tool uses to decide which changes belong to new scope. Some tools allow selecting a reference branch, previous version, release tag, or time period. Exact names and calculation methods differ across products.

For PRs, the baseline normally needs to reflect the target branch state into which the PR will merge. Changes evaluated are then the difference between the source branch and the appropriate common ancestor with the target branch. For main-branch analysis, teams may use a release milestone or a tool-supported "new code period" setting.

Baselines must be stable and explainable. If every run uses a different reference point, an issue might count as new in one run and old in the next. That makes results incomparable across PRs and over time.

### Verify the baseline before trusting results

- Is the reference branch actually the PR's target branch?
- Did CI fetch enough history and required refs from SCM?
- Did a merge commit or rebase shift the common ancestor between the two branches?
- Is the tool using the PR diff, a version milestone, or a specific time window?
- Do PR results and post-merge results use two different "new code" definitions?

When the baseline is wrong, reports may miss new issues or misclassify old issues as new. Before editing rules or creating exceptions, verify the baseline and SCM metadata.

## 7. Applying rules, quality profiles, and quality gates consistently

A rule defines a condition to detect. A quality profile selects the set of rules applied to a language or project scope. A quality gate decides whether results meet agreed quality conditions.

So full-scan and changed-code results remain comparable:

- Use the same quality profile, or have a clear rationale when profiles differ.
- Keep rule versions and key configurations consistent across IDE, CI, and the main branch.
- Clearly specify source, test, generated code, vendor, and build output directories.
- Define how new files, renamed files, deleted files, and configuration changes are handled.
- Record exceptions with rationale, approver, and review date.

Source and test scopes must be well defined. Test code may need analysis for bugs or maintainability issues, yet usually has coverage calculated differently from production code. Generated code and third-party libraries can generate many warnings outside the team's direct control; if excluded, document criteria and ensure exclusions do not hide team-maintained code.

### Quality gate for new code

A quality gate on new code may require:

- Zero new issues in categories or severities prohibited by policy.
- New-code coverage meeting the agreed threshold.
- New duplication not exceeding the allowed limit.
- Other mandatory maintainability or security conditions passing.

Thresholds must reflect project risk and team capacity. For instance, a team might set a starting target of at least 80% new-code coverage and then adjust based on code type and test quality. That figure is just an example, not a universal standard. A good gate has measurable, explainable conditions that lead to concrete action when they fail.

Do not use a single gate to answer every question. PR gates focus on new risk before merge; full-scan reports and main-branch dashboards help teams manage overall health and technical debt.

## 8. Reading metrics by scope

A metric can carry different meaning depending on whether it is calculated across the entire codebase or only on new code. Always check metric name, file scope, baseline, and calculation method before comparing.

| Metric | Full-code scope | New/changed-code scope |
|---|---|---|
| **Coverage** | Shows how much code across the whole project is executed by tests as measured by the tool. | Shows whether new code is executed by tests; useful for preventing new changes from lowering test quality. |
| **Duplication** | Shows the volume or percentage of duplicated code existing in the codebase. | Detects newly added duplication or changes that increase duplication. |
| **Complexity** | Helps locate modules, classes, or functions with complex structure across the whole project. | Helps reviewers spot conditional branches, functions, or complex structures introduced in the change. |
| **Issues** | Reflects technical debt and risks detected by the tool across the entire scope. | Focuses on new findings or findings tied to changed lines as defined by the tool. |

### Coverage

Overall coverage may be low because many legacy modules lack tests. New-code coverage helps teams improve incrementally with every PR. Still, high coverage does not prove tests verify the right behavior. Check assertions, boundary cases, critical branches, and the tests' ability to catch wrong behavior.

### Duplication

Overall duplication helps find areas with heavy repeated logic to plan refactoring. Duplication on new code shows whether a PR keeps copying logic. Two similar code blocks do not always have to be merged; evaluate whether they share the same business responsibility and need to change together.

### Complexity

Overall complexity shows where system-level design deserves review. Complexity on changed code helps reviewers spot new functions with too many branches or responsibilities. Complexity metrics depend on the tool's measurement method; read the metric definition instead of directly comparing numbers across different tools.

### Issues

Legacy issues need triage and management by risk level. New issues need review in the PR to decide whether to fix, add tests, convert to tracked work, or propose a justified exception. Distinguish tool severity from team priority: technical severity is one factor, while fix priority also depends on product impact and operational context.

## 9. Workflow combining both scopes

A practical workflow can be organized as follows:

1. **Establish baseline state:** run a full scan, verify configuration, and create an initial baseline.
2. **Triage technical debt:** verify issues, prioritize high risks, and plan for the remainder.
3. **Check changes locally:** run appropriate analysis in the IDE or pre-commit so the author gets early feedback.
4. **Evaluate the PR:** determine the right baseline, run CI, and apply the new-code quality gate.
5. **Act on results:** fix new issues, add tests, or record exceptions per process.
6. **Post-merge:** run checks on the main branch and update overall reports.
7. **Monitor periodically:** compare trends, revisit the baseline, and adjust profiles or gates based on evidence.

```mermaid
flowchart TD
    A[Initial full scan] --> B[Triage technical debt and create baseline]
    B --> C[Develop changes]
    C --> D[Local checks]
    D --> E[PR and changed-code analysis]
    E --> F{New-code quality gate passed?}
    F -- No --> G[Fix new issues and re-run]
    G --> E
    F -- Yes --> H[Review and merge]
    H --> I[Full scan or main branch analysis]
    I --> J[Update trends and improvement plan]
    J --> C
```

Not every project has to run a full scan after every merge. Cadence depends on repository size, pipeline duration, infrastructure capacity, and risk. A common choice is running changed-code analysis on every PR, running full scans on the main branch on a schedule or after major changes, and running extra scans ahead of major release milestones.

## 10. Example: a project with many legacy issues

Suppose a repository has been active for years and the first full scan finds many issues across modules. The team triages them, immediately fixes critical problems, and creates a baseline for the remaining technical debt. They also agree on a quality profile and quality gate for new code.

A subsequent PR adds fee-calculation functionality. Changed-code analysis detects an untested new conditional branch, a duplicated logic snippet, and a function with sharply increased complexity. The author adds tests for edge cases, reuses appropriate logic, and splits the function's responsibilities. The new-code quality gate passes, reviewers assess business logic, and the PR merges.

Meanwhile, the full-scan report still displays legacy issues in other modules. The team does not ignore them: triaged issues stay in the backlog and dashboard for tracking. When the next full scan runs on the main branch, the team compares trends to see whether total technical debt is shrinking or growing.

This example illustrates two decision levels: PRs control the impact of current changes; full scans and technical-debt plans manage the quality of the whole codebase.

## 11. Configuration errors and how to fix them

| Situation | Consequence | How to check and fix |
|---|---|---|
| Baseline points to wrong branch or reference. | Legacy issues may be counted as new or new issues missed. | Verify target branch, merge base, SCM refs, and new-code period definition. |
| CI clone lacks history or omits target branch. | Tool cannot accurately determine diffs or blame. | Adjust checkout/fetch config per tool requirements and re-check SCM metadata. |
| IDE and CI use different quality profiles. | Developers see different results locally than in the PR. | Synchronize profiles, rule versions, and analysis configuration. |
| Directory exclusions are too broad. | Team-maintained code may vanish from reports. | Audit exclusion patterns, confirm source scope, and inspect key directories. |
| Viewing only new issues without tracking legacy issues. | Overall technical debt keeps growing or old risks are forgotten. | Maintain full scans, dashboards, and an owned backlog. |
| Using overall metrics to judge a single PR. | PRs may be blocked by technical debt they did not introduce. | Separate new-code gate conditions from overall quality reports. |
| Comparing metrics from different tools or configurations. | Trends cease to be reliable. | Verify metric definitions, profiles, scope, and tool versions before comparing. |

When results diverge from expectations, check file scope, SCM data, baseline, quality profile, and quality gate conditions in sequence. These are the usual causes of discrepancy between overall and new-code reports.

## 12. Checklist for selecting and operating inspection scopes

### Full-code scan

- [ ] Source, test, and excluded directories are defined.
- [ ] Quality profile and rule versions are verified.
- [ ] Overall report is triaged by severity and area.
- [ ] Legacy technical debt has a backlog, owners, or a remediation plan.
- [ ] Scan schedule on the main branch fits project size and risk.

### Changed-code evaluation

- [ ] PR target branch and baseline are accurate.
- [ ] CI has sufficient SCM metadata to determine changed files and lines.
- [ ] IDE and CI apply consistent rule configurations.
- [ ] Quality gate checks the right conditions for new code.
- [ ] New issues and exceptions have clear decisions.

### Reading and improving from results

- [ ] Coverage, duplication, and complexity are read in their exact measurement scope.
- [ ] No single metric is used alone to conclude quality.
- [ ] Overall trends are compared under consistent definitions and baselines.
- [ ] Critical findings are handled per policy, even when in legacy code.
- [ ] Rules, profiles, and gates are tuned based on evidence and communicated to the team.

When combining full scans with changed-code evaluation, teams can both see the health of the codebase and control the impact of every PR. A clear baseline, consistent rules, and a quality gate focused on new code make feedback understandable, fair, and convertible into concrete improvement actions.
