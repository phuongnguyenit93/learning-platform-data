# Defining New Code by Reference Branch, Version, or Analysis Baseline

In a repository that has grown over many years, thousands of issues may exist before a team begins adopting continuous inspection. If every pull request (PR) were evaluated against all of that technical debt, even a small change could be blocked by issues it did not create. Conversely, if a team only looks at a diff without a clear reference point, reports may misclassify old and new issues, making coverage or duplication hard to compare across analyses.

To control new code quality, the tool must know **new relative to what**. This reference point is typically defined by a reference branch, a release version, a specific analysis, or a time period. Each option suits different development cadences and release workflows. This lesson belongs to **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, guiding how to select, configure, and maintain a new code definition so quality gates evaluate fairly, consistently, and traceably.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the concepts of new code and baseline in continuous inspection.
- Distinguish a PR diff from a new code definition used for long-lived branch analysis.
- Describe how to define new code by reference branch, version, specific analysis, and time period.
- Select an appropriate definition for trunk-based development, GitFlow, and versioned release workflows.
- Verify Git/SCM data, merge base, and baseline in CI.
- Read coverage, duplication, complexity, and issues across new code scope versus the overall codebase.
- Manage the initial baseline, baseline changes, and cases involving merge, rebase, rename, or missing Git history.

## 2. What Are New Code and Baseline?

**New code** is the code or changes evaluated by the tool since a defined reference point. Depending on the product, the definition may be based on added/modified lines, new files, issues introduced after a milestone, or changes since a version or analysis run.

**Baseline** is the state or reference point used to determine what counts as new. A baseline can be a Git branch, a release version, a previous analysis, or a point in time.

For example, if the `main` branch is the baseline of a PR, the tool compares the development branch against the appropriate reference state of `main` to identify changes. If version `2.4.0` is the baseline, changes since that version are treated as new code under a version-based definition.

The key point is that "new code" is not a self-defining concept. Two reports can produce different results if they use different baselines, even when analyzing the exact same commit.

### New Code Is Not Synonymous with the Entire Diff

A Git diff shows the difference between two repository states. An analysis tool's new code definition may use that diff, or it may rely on a version milestone or time window.

In addition, tools may measure new code in different ways:

- Added lines.
- Added or modified lines.
- New files or code belonging to new files.
- Issues created on or attributed to new lines.
- Metrics computed over the new code set according to the analyzer's own rules.

Not every tool uses the exact same definition. When setting up a quality gate, carefully read the documentation on how the tool identifies new lines, new issues, and the denominator for each metric.

## 3. Ways to Define New Code

Continuous inspection tools commonly offer one or more of the options below. Naming and implementation details may vary.

| Definition Method | Baseline | Suitable When | Points to Watch |
|---|---|---|---|
| **Reference branch** | Another branch, typically the target or main branch. | PRs, feature branches, and teams integrating frequently. | Must fetch the right branch, Git history, and common ancestor between the two branches. |
| **Previous version** | Previously declared release version or version milestone. | Products released with clear versioning. | Must update the version at the right time and keep release conventions consistent. |
| **Specific analysis** | A selected analysis run used as a reference point. | Starting tracking from a defined snapshot or after a technical debt cleanup sprint. | Must manage the baseline analysis and avoid resetting it arbitrarily. |
| **Time period (number of days / new-code period)** | A period looking back from the current analysis time. | Teams wanting to track recent changes over a time window. | A sliding window changes the new code set over time; results can change even if commits do not. |

No single option is optimal for every repository. Consider development branches, release cycles, version management, analysis frequency, and quality gate goals.

## 4. Defining by Reference Branch

With this method, a branch is chosen as the reference point to compare against the analyzed branch. The reference branch is typically `main`, `develop`, or the PR target branch.

### How It Works

Suppose `feature/search` is created from `main`. After several commits, a PR proposes merging `feature/search` into `main`. The tool needs to identify changes belonging to the feature branch relative to the target branch's reference state. In Git, the nearest common ancestor (merge base) is a key element for understanding changes between two branches.

```mermaid
flowchart TD
    A[main at common ancestor] --> B[feature/search branch]
    A --> C[main continues receiving commits]
    B --> D[PR analysis]
    C --> D
    D --> E[Determine merge base and changes]
    E --> F[Evaluate PR new code]
```

In many PR integrations, the SCM system supplies the target branch and PR metadata so the scanner can determine the change scope. For long-lived branch analysis, organizations can configure a stable reference branch such as `main`. Check the tool's specific mechanism: some tools use the reference branch to determine new code; some PR integrations use a dedicated diff/merge base.

### Git Example to Inspect Changes

```sh
git fetch origin main
git merge-base HEAD origin/main
git diff --name-status origin/main...HEAD
```

These commands illustrate updating the `main` ref, finding the common ancestor, and listing differences between the current branch and the reference branch. This is a Git inspection method and does not replace the analyzer's new-code definition configuration.

### Advantages

- Fits PRs well because the question focuses on changes relative to the target branch.
- No need to wait for a new release version to evaluate newly written code.
- Can keep the definition relatively stable when the team integrates frequently.
- Useful for trunk-based development and short-lived feature branches.

### Risks and Mitigations

- **Reference branch not fetched:** the scanner cannot find the ref or merge base. Configure CI to fetch the right branch and sufficient history.
- **Wrong branch selected:** comparing against `develop` when the PR targets `main` can pull unrelated changes into scope. Verify the PR target branch.
- **Shallow clone:** truncated history can make merge base or blame inaccurate. Fetch sufficient history as required by the analyzer.
- **Frequent rebases or merges:** the common ancestor and diff can shift. Re-run analysis on the latest PR commit.
- **Reference branch diverged too far:** if a feature branch lives long, many changes from the main branch can make results hard to interpret. Integrate frequently and keep PRs small.

## 5. Defining by Release Version

For products with clear versioning, the baseline can be the previous version. When a team moves from `2.4.0` to `2.5.0`, changes introduced into the new version are treated as new code relative to the `2.4.0` milestone.

### How It Works

1. The team completes a release version and records the version as the baseline.
2. Subsequent commits are analyzed against that baseline version.
3. When a new version is released, the team updates the milestone per the tool's convention.
4. Subsequent reports evaluate code introduced into the next version.

Example:

| Timing | Version | Role |
|---|---|---|
| Previous release | `2.4.0` | Locked baseline. |
| In development | `2.5.0-rc.1` | Changes after `2.4.0` are tracked as new code. |
| Release | `2.5.0` | Team locks results and prepares to update baseline for the next cycle. |
| Next cycle | `2.6.0` | Track changes since the `2.5.0` milestone. |

### Advantages

- Ties new code quality to a release cycle meaningful to the product.
- Convenient for reporting quality per release.
- Does not directly depend on how long a feature branch lives.
- Pairs well with release notes, changelogs, and release plans.

### Risks and Mitigations

- **Forgetting to update version:** code from multiple cycles accumulates into one new code scope. Add baseline updates to the release checklist.
- **Inconsistent versions:** branches use different version names or milestones. Establish a canonical version source and prerelease handling rules.
- **Multiple parallel release branches:** each branch may need its own baseline. Document the reference version for each release line.
- **Long-lived unreleased changes:** new code scope grows large. Supplement with PR analysis against the target branch for early feedback.

Version-based definitions typically suit products with clear release cycles. For continuously deployed services without stable business versions, a reference branch may fit better.

## 6. Defining by a Specific Analysis

A specific analysis is a snapshot selected as the baseline. The tool treats changes or issues appearing after that snapshot as new, according to the mechanism supported by the product.

### When Is It Suitable?

- When initially enabling a quality gate and wanting to record the current state after a full scan.
- When the team completes a technical debt cleanup effort and wants to start measuring what is introduced next.
- When the product lacks reliable release versions but needs a defined governance milestone.
- When needing to compare quality starting from a specific decision or change milestone.

### Setup Process

1. Run a full scan on the selected commit.
2. Verify source, test, generated code scope, and analyzer configuration.
3. Confirm the report completed and recorded the correct commit SHA.
4. Mark that analysis as the baseline using the mechanism supported by the tool.
5. Record the reason, approver, and timestamp.
6. Run subsequent analyses and verify they reference the right snapshot.

### Risks

If the baseline is reset every time a gate fails, the team can accidentally turn new issues into old ones and mask degradation. Only change the baseline when there is a clear governance reason, such as concluding an improvement phase or changing scope definitions. Every change needs an audit trail and an explanation of its impact on trends.

## 7. Defining by Time Period

Some tools allow defining new code by a number of days, such as changes made in the last 30 days. This is a rolling time window: as time passes, older changes automatically leave the new code scope.

### Example

If the window is 30 days and today is day 30, the new code scope covers changes within the tool-defined period from day 1 to day 30. On day 31, changes outside the window are no longer considered new, even though the source code has not changed.

### Advantages

- No need to update versions after every release.
- Useful for focusing on recent changes in continuous development teams.
- Easy to understand for weekly or monthly operational reporting.

### Limitations

- The same commit can yield different new-code results depending on the analysis date.
- Issues can leave scope simply by aging out, not because they were fixed.
- Teams with irregular releases may find the window misaligned with product cycles.
- Legacy code quality may be overlooked if the team only watches the recent window.

Therefore, time windows should be used when the organization genuinely wants to measure recent changes. Do not interpret an issue disappearing from a new-code report as having been fixed. Track overall issues and run full scans in parallel.

## 8. Distinguishing PR Diff from Branch New-Code Definition

These are two related scopes, but they are not necessarily identical.

| Aspect | PR Diff | Branch New-Code Definition |
|---|---|---|
| Comparison point | Usually the PR target branch and merge base. | Configured reference branch, version, snapshot, or time period. |
| Purpose | Evaluate changes pending merge. | Track new code on a branch across multiple analyses. |
| Lifespan | Tied to the PR lifecycle. | Can span multiple commits and analyses. |
| Result | Findings and metrics related to PR changes per integration. | New-code report according to the branch definition. |
| Risk | Missing PR metadata or wrong merge base. | Stale baseline, un-updated version, or rolling time window. |

For example, a PR is created from `main`, while the `develop` branch has many commits not yet merged into `main`. If the PR diff is computed properly against `main`, changes from `develop` should not automatically be treated as content of the PR. A report on the `develop` branch using a different baseline may include those changes. Differences between the two reports are not necessarily a bug; read the baseline and purpose of each report carefully.

## 9. Choosing a Definition by Development Strategy

| Development Strategy | Typically Suitable Definition | Reason |
|---|---|---|
| **Trunk-based development** | Reference branch is `main`; PR compared against target branch. | The main branch is the frequent integration source with small changes. |
| **Short-lived feature branches** | PR diff against target branch; long-lived branches can use `main` as reference branch. | Each PR needs to measure its specific changes. |
| **GitFlow** | PR against `develop` or actual target branch; release branches can use a version baseline. | Multiple integration and release branches serve different purposes. |
| **Versioned releases** | Previous version or specific analysis tied to the release. | New code quality should be aggregated by product cycle. |
| **Continuous deployment** | Reference branch and PR diff; time window can be used for recent trend reports. | Changes deploy frequently; versions may not be business milestones. |
| **Long-lived repository with heavy tech debt** | Lock initial baseline with specific analysis, then gate new code by reference branch or version. | Avoids forcing new PRs to fix all old debt while still tracking newly introduced issues. |

These are suggested choices. An organization can combine multiple definitions for different purposes, provided it documents which definition applies to PRs, main branches, release reports, and dashboards.

## 10. Setting Up the Initial Baseline for a Legacy Repository

When enabling continuous inspection for the first time, a full scan may uncover many pre-existing issues. Before enforcing a new-code gate, the team needs to establish an explainable baseline.

### Recommended Steps

1. **Define analysis scope.** Select source, test, generated code, and excluded directories per policy.
2. **Lock configuration.** Confirm analyzer version, quality profile, rules, and metric calculation methods.
3. **Run a full scan.** Analyze a stable commit on the main branch or chosen branch.
4. **Verify data.** Confirm SCM, coverage reports, dependency metadata, and full analysis results.
5. **Triage legacy debt.** Prioritize severe issues; create a backlog for the rest.
6. **Choose baseline.** Select reference branch, version, or specific analysis matching the development workflow.
7. **Enable new-code gate.** Start with high-confidence, actionable conditions.
8. **Monitor post-rollout.** Inspect initial PRs and adjust configuration if baseline or scope errors appear.

An initial baseline is not an immunity mechanism for all old issues. Security vulnerabilities or high-impact defects still need to be addressed per policy, even if they lie outside the new-code scope.

## 11. Impact on Coverage, Duplication, Complexity, and Issues

Metrics can be reported for the overall codebase and for new code. The two scopes answer different questions.

| Metric | Overall Codebase | New Code |
|---|---|---|
| **Coverage** | Percentage of code executed by tests across the project per measurement method. | Coverage level of code within the new baseline; useful for setting targets for upcoming PRs/releases. |
| **Duplication** | Accumulated technical debt from repeated logic. | Duplication added or falling within the new code scope per tool calculation. |
| **Complexity** | Complex modules/functions across the whole repository. | Complexity of changed parts or code considered new. |
| **Issues** | Total existing issues within analysis scope. | Issues identified by the tool as new per baseline and line-attribution rules. |

Do not compare overall codebase coverage directly against new-code coverage as if they shared the same denominator. A repository with 58% overall coverage and 90% new-code coverage may be improving in the right direction. Conversely, high new-code coverage does not prove the old code is safe.

### Version-Based Example

Suppose at baseline `3.1.0`, overall coverage is 62%. During the `3.2.0` cycle, the team adds a new module with 88% coverage. The new-code report may show 88% coverage for new code, while overall coverage rises only slightly because older modules make up most of the codebase. Both numbers are useful, and neither replaces the other.

### Metrics Depend on the New Code Definition

If a tool defines new code by added lines, a modified line in an old function may not be counted the same way as a definition using added/modified lines. If using a version baseline, all changes after the release may count as new even in a file that has existed for years. Therefore, check the calculation rules for each metric and how issues are mapped to code lines.

## 12. Git Scenarios to Watch Out For

### Merge Commits

When a feature branch merges the main branch midway through development, the merge base and diff can shift. CI must analyze the latest PR commit against the right target branch, avoiding comparison against a snapshot that is no longer representative.

### Rebase

Rebasing recreates commits on a new base. Diff content may stay the same, but SHAs and history change. The scanner should re-run after a rebase, and reports must be tied to the new commit.

### File Renames and Moves

SCM may detect renames heuristically. Tools may treat moved file content as old code, new code, or partially changed depending on their detection logic. Inspect reports after major file moves to ensure metrics and issues are not misclassified.

### File Deletions

Deleting files reduces code in the repository and is not always counted as "new code." Deletions can resolve issues or reduce duplication; check how the tool updates issues and metrics after files are removed.

### Cherry-Picking Across Branches

A cherry-picked commit can appear in two branches with different SHAs. A reference-branch baseline may identify differences depending on history and content. When reports look unusual, inspect patch equivalence, merge base, and SCM history.

### Shallow Clones and Missing Refs

CI often optimizes checkout time by fetching minimal history. This can prevent the analyzer from determining blame, merge base, or the reference branch. Configure fetch depth and ref fetching as required by the tool; confirm in logs that the baseline was properly identified.

## 13. Operating the Baseline and Definition Changes

The baseline is part of quality policy, so every change needs an owner and a history.

When changing the baseline, record:

- The old definition and the new definition.
- Reason for the change, e.g., switching from a version milestone to a reference branch.
- Affected branches, repositories, and teams.
- Reference commit, version, or analysis run.
- Effective date and approver.
- Impact on issues, coverage, duplication, complexity, and quality gates.
- How to interpret pre/post-change trends to avoid false conclusions.

Do not change the baseline just to drop the new issue count or turn a failing gate into a passing one. If the baseline changes at the end of an improvement cycle, archive prior reports and explain that the metric series has shifted to a new measurement reference.

## 14. Integrating the New Code Definition into CI

The pipeline must check out the right commit, fetch sufficient SCM metadata, and pass the right baseline to the scanner.

```mermaid
flowchart TD
    A[PR or commit created] --> B[CI checks out exact revision]
    B --> C[Fetch reference branch and required history]
    C --> D[Determine baseline / new-code definition]
    D --> E[Build, test, and run scanner]
    E --> F[Classify findings and compute metrics]
    F --> G[Quality gate on new code]
    G --> H[PR status and report]
    H --> I[Merge or fix and re-run]
```

### CI Checklist

- Check out the exact commit proposed by the PR.
- Fetch the target branch or reference branch as required by the analyzer.
- Fetch sufficient Git history if the tool needs merge base or blame.
- Configure the correct project key, branch, and PR metadata.
- Pass the right version or specific analysis baseline if using those methods.
- Verify coverage reports belong to the same commit and correct source set.
- Inspect scanner logs for warnings about missing reference branches or SCM metadata.
- Store reports, commit SHA, analyzer version, and baseline definition for traceability.

### Example Git Commands in CI

```sh
git fetch --no-tags origin main
git merge-base HEAD origin/main
git diff --stat origin/main...HEAD
```

This example only illustrates fetching the reference branch and checking the diff scope. Fetch commands, depth, and branch names must be adapted to your CI/SCM provider and actual setup. The scanner may require additional refs or fuller history.

## 15. Choosing a Definition: Decision Example

Suppose a team maintains an API service, deploys continuously, and merges small PRs daily. The `main` branch is the primary integration branch; product versions are mainly for release management and are not always created for every change.

The team might choose:

- Use the PR diff against the target branch to evaluate changes pending merge.
- Use `main` as the reference branch for long-lived branch analysis if supported by the tool.
- Run periodic full scans on `main` to track overall technical debt.
- Use a version baseline for release reports when aggregating quality for a product version.

If the team develops a versioned library and maintains multiple support branches, previous version or specific analysis on each release branch may fit better. The same organization can use different definitions for services, libraries, and mobile apps, as long as the measurement method is documented and consistent within each scope.

## 16. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Not defining a baseline. | Each analysis may interpret new code differently. | Choose a clear reference branch, version, analysis snapshot, or period. |
| Using a reference branch that differs from the PR target. | Findings outside the change scope may be misattributed. | Use the exact target branch and verify the merge base. |
| Choosing previous version but forgetting to update it. | New code scope accumulates across multiple releases. | Build version updates into the release process. |
| Resetting specific analysis to make the gate pass. | New issues become old issues and trends are distorted. | Manage baselines with approvals and an audit trail. |
| Using a time window and treating vanished issues as fixed. | Technical debt is hidden when the window expires. | Track overall issues and run full scans alongside. |
| CI clone too shallow or missing target branch. | Merge base, blame, or new-code scope is inaccurate. | Fetch sufficient refs and history per scanner requirements. |
| Confusing PR diff with branch new-code period. | Two reports with different scopes are mistaken for a bug. | Document the purpose and baseline of each report type. |
| Comparing metrics before/after a baseline change without notes. | Quality trends are misinterpreted. | Attach definition version and change timestamp to reports. |

## 17. Checklist for Selecting and Maintaining a Baseline

### Selecting the Definition

- [ ] Goal is defined: PR control, branch tracking, release measurement, or recent-change tracking.
- [ ] Appropriate reference branch, version, specific analysis, or time period is selected.
- [ ] The tool's new code definition has been read and understood.
- [ ] PR diff is distinguished from branch new-code definition.
- [ ] Repositories with different development strategies are configured appropriately.

### Verifying Data

- [ ] CI checks out the right commit and has PR/SCM metadata.
- [ ] Reference branch and merge base are accurately determined.
- [ ] Git history is deep enough; no errors from shallow clones or missing refs.
- [ ] Version or specific analysis baseline is updated per process.
- [ ] Coverage reports and artifacts belong to the same commit as the analysis.
- [ ] Renames, deletions, merges, rebases, and cherry-picks are checked after large changes.

### Governance and Improvement

- [ ] The baseline has an owner, rationale, and change history.
- [ ] The quality gate focuses on new code, while severe legacy issues still have a remediation workflow.
- [ ] New metrics and overall codebase metrics are displayed separately.
- [ ] Issues are not treated as resolved simply by aging out of a time window or changing the baseline.
- [ ] Definition changes are announced and explained in trend reports.

The new code definition is the foundation for continuous inspection to evaluate each change fairly. When the baseline accurately reflects the branch, version, or analysis milestone the team uses, quality gates can focus on recently introduced issues while full scans and overall reports continue managing accumulated technical debt. The key is keeping definitions transparent, SCM data accurate, and every baseline change explainable.
