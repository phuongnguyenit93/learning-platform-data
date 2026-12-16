# Changing Reference Branches, Changing Versions, and Baseline Drift Risk

In continuous code quality inspection, tools typically separate **new code** from **legacy code** so teams can set strict requirements on recently changed areas while gradually resolving pre-existing issues. This classification relies on a comparison point called a baseline. The baseline can be defined by a reference branch, a previous version, or a specific point in time, depending on the tool.

When changing the reference branch or updating the project version, the baseline can drift. An unchanged commit may suddenly be evaluated against a different new-code set, altering new issue counts, coverage, duplication, or quality gate status. Teams therefore need to understand how baselines are determined, record when changes occur, and test impact before applying them.

Within **Continuous Inspection Fundamentals**, this knowledge helps track new code quality fairly across commits, pull requests (PRs), CI, and release branches. The goal is ensuring analysis results reflect the exact code the team intends to evaluate.

## 1. New Code, Legacy Code, and Baselines

**New code** is code treated as new under configured comparison rules. It can include added or modified lines, code introduced after a version milestone, or differences between the current branch and a reference branch.

**Legacy/existing code** is code outside the new-code scope under those same rules. Legacy code may still contain issues, low coverage, or duplication; classifying it as legacy does not mean issues are resolved or exempt from oversight.

**Baseline** is the reference point defining the boundary between the two. Tools commonly use one of these approaches:

- Comparing against a reference branch, usually the target or main branch.
- Comparing against a previous version recorded in analysis history.
- Comparing against a specific date or timestamp.
- Using a specific revision/analysis run as the reference point.

Exact option names and calculation logic depend on the product. Do not assume every tool supports all methods or uses the same algorithm to identify new lines.

### 1.1. Why Separate New Code from Legacy Code?

Long-lived repositories can accumulate many issues. If every PR had to fix every historical issue, teams would struggle to improve incrementally and might delay safe changes. A common policy is:

- Introduce no new issues in changed code.
- Set coverage and duplication targets for new code.
- Prioritize old issues by risk and engineering plans.
- Monitor overall project quality so debt is never forgotten.

This policy only works when the baseline is stable and properly understood. If the baseline shifts unintentionally, legacy code can be reclassified as new code or vice versa.

## 2. How Does a Reference Branch Determine New Code?

A reference branch is the branch used as the comparison base against the analyzed branch. For a PR, the reference branch is normally tied to the target branch the PR will merge into. For long-lived branch analysis, teams can use the main branch or a release branch matching that branch's lifecycle.

For example, `feature/payment-timeout` is compared against `main`. Differences between the two branches form the basis for the tool to determine new code according to its mechanism.

```mermaid
flowchart LR
    A[main branch: baseline] --> C[Compare code]
    B[feature/payment-timeout branch] --> C
    C --> D[New code per tool rules]
    C --> E[Existing code]
    D --> F[Evaluate issues, coverage, duplication, and gate]
```

The diagram illustrates the concept. Tools may use SCM diffs, commit history, merge base, or PR metadata to identify changes. Consult product documentation to understand exact handling of renames, merge commits, rebases, and changes already on the target branch.

### 2.1. Choosing the Right Reference Branch

Pick a reference branch matching the integration target:

| Goal | Typically Suitable Reference Branch | Reason |
|---|---|---|
| PR merging into `main` | `main` or PR target branch per tool integration | Evaluates changes against where the PR integrates |
| PR on a maintenance branch | Corresponding maintenance branch | Avoids comparing against a diverged development line |
| Release branch | Development branch or team-agreed base branch | Tracks release-line changes per policy |
| Long-lived feature branch | Final target branch or agreed baseline | Reduces scope shifts caused by picking an unsuitable base |

Do not assume every branch compares against `main`. A bugfix PR on `release/2.x` may need comparison against that release branch rather than `main` if the two codebases have diverged significantly.

### 2.2. Reference Branch vs. PR Target Branch

The two often coincide, but should not be assumed identical. The PR target branch is where changes are intended to merge. A reference branch is a configuration setting used to define new code in an analysis system. Some platforms automatically pull the target branch from PR metadata; others require separate configuration.

Verify which branch the integration uses for PRs. If a PR targets `release/2.x` while analysis compares against `main`, the baseline can include unrelated changes and distort new-code results.

### 2.3. Merge Base and Git History

When comparing two branches, Git typically finds the nearest common ancestor (merge base) and inspects changes since that point. With incomplete history, the merge base may be misidentified or the tool may lack data to detect changes.

CI often uses shallow clones to save time. However, some analyzers require deeper history, base branches, or blame data. When new-code results look unusual, check:

- Did CI fetch the reference branch?
- Is the common ancestor between the two branches present in the checkout history?
- Does clone depth meet tool requirements?
- Are branch name and commit SHA passed accurately?
- Did PR integration send the right source/target branches?

Do not blindly disable shallow clones or fetch full history everywhere unnecessarily; follow tool requirements and inspect evidence in logs.

## 3. How Does Changing the Reference Branch Shift the Baseline?

When changing the reference branch, the code set used as the comparison base changes. Thus, the exact same source revision can produce different new-code classifications.

Suppose `feature/reporting` branched from `develop`, yet analysis config initially used `main` as the reference branch. Those two base branches may contain different histories and contents. Switching the reference branch from `main` to `develop` removes changes already on `develop` from being treated as new relative to the feature branch. Conversely, differences present on `main` but absent on `develop` can shift the new-code scope in another direction.

### 3.1. Example of New Issue Count Changing

Suppose the same feature branch commit has 12 issues in the diff against `main`. Switching the baseline to `develop` leaves only 5 issues inside the tool's new-code scope.

| Configuration | Reference Branch | Issues Counted as New |
|---|---|---:|
| Before change | `main` | 12 |
| After change | `develop` | 5 |

The source commit did not change, yet new issues dropped from 12 to 5 because the comparison scope shifted. You cannot conclude 7 issues were fixed. They may already reside in the new baseline branch or fall outside the diff.

### 3.2. Risk of Picking a Diverged Reference Branch

If the reference branch has diverged far, the diff can include many changes outside the current PR. This can:

- Inflate new line counts beyond reality.
- Pull historical issues into the new issue set.
- Alter coverage on new code substantially.
- Cause duplication or complexity on new code to calculate differently.
- Fail the quality gate even when the PR edits a small area.

Conversely, if the reference branch already contains the feature's changes or is updated improperly, changes needing inspection might no longer count as new.

### 3.3. Risk of Changing the Baseline While PRs Are Open

When the reference branch changes while multiple PRs are under review, PR gate results can change even though source branch commits remain untouched. Reviewers need to know whether a shift came from the baseline or the source code.

If the team must change the baseline, announce the effective timestamp, re-run analysis on affected PRs, and avoid comparing pre/post states as identical measurements without explaining the configuration change.

## 4. Using Project Version as the Baseline

Some tools let you define new code since the **previous version**. Here, project version metadata or an analysis event marks boundaries between release cycles.

For instance, a project is at version `2.4.0`. After releasing and recording this version as the milestone, changes in subsequent analyses can count as new code until the next version is recorded.

```mermaid
flowchart LR
    A[Version 2.4.0 recorded] --> B[Analyze changes after milestone]
    B --> C[Track new code in 2.4.x cycle]
    C --> D[Release and record 2.5.0]
    D --> E[New baseline]
    E --> F[Track new code after 2.5.0]
```

This is a conceptual model. Some tools use project version, while others use analysis events or new-code definition settings. Bumping a version in a build file may not automatically update the baseline unless the pipeline passes version metadata to the analyzer.

### 4.1. Timing of Version Updates Matters

If the version updates too early, the tool may treat unreleased changes as new code under the new milestone. If updated too late, changes from the next development cycle may keep accumulating with the previous version.

Teams must agree on:

- Which version counts as an official release milestone?
- Is the milestone recorded at release candidate creation, release, or post-deployment?
- Who updates the project version in analysis config?
- Should a verification analysis run right after release?
- Do parallel release branches share a milestone or maintain separate ones?

The key is using consistent conventions across build, release, and analysis. Never bump version metadata merely to reset the baseline before agreeing on what that version means.

### 4.2. Changing Versions Changes the New Code Scope

When the previous version updates, the tool may start a new new-code period. That does not mean old issues vanished. Only the scope of code subject to new-code rules shifted.

Example:

| Timing | Recorded Project Version | Scope Treated as New Code |
|---|---|---|
| Before release | `2.4.0` | Changes since the `2.4.0` milestone |
| After release | `2.5.0` | Changes since the `2.5.0` milestone |

Unfixed issues in legacy code must still be tracked in overall reports or backlogs. Never interpret an issue leaving new code as having been fixed.

### 4.3. Application Version vs. Scanner Version

Do not confuse project/application version with scanner or analyzer version:

- **Project/application version:** represents the product version or release milestone, which can serve as the new-code baseline.
- **Scanner/analyzer version:** represents the analysis tool version. Upgrading the tool can change rule behavior, parsers, fingerprints, or measurements.

If you change project version and upgrade the scanner simultaneously, it becomes hard to tell which factor altered results. Record them separately and roll them out step by step when possible for explainability.

## 5. Comparing Branch-Based and Version-Based Baselines

Both baseline methods fit different needs.

| Criterion | Reference Branch | Previous Version |
|---|---|---|
| Comparison point | A designated Git branch | Recorded previous version/release milestone |
| Suitable for | PRs and continuous development branches | Release cycles or tracking between versions |
| When milestone shifts | When changing base branch or when base branch updates | When a new version is recorded |
| Common risks | Picking wrong branch, divergence, missing Git history | Updating version at wrong time or unsynced metadata |
| Evidence to store | Branch name, commit, merge base, PR target | Version marker, release timestamp, analysis metadata |

No single choice fits all projects. A team may use reference branch for PR analysis and previous version for release reporting if supported and documented. Avoid running multiple active new-code definitions without knowing which condition governs the gate.

## 6. How Baselines Can Drift Unexpectedly

Baseline drift occurs when the comparison point shifts or stops reflecting what the team intends to measure. It can arise from intentional config changes or pipeline discrepancies.

### 6.1. Reference Branch Changed or Mispointed

Branch names can change when migrating from `master` to `main`, switching the default branch, or cutting new release branches. If analyzer configuration still points to the old name or an unsuitable branch, new-code results become inaccurate.

Check branch mappings after repository changes. Do not just verify the branch exists; verify it is the exact reference point the PR or development stream should compare against.

### 6.2. Reference Branch Advances Rapidly

When the main branch receives many commits, the baseline moves along new history. Long-lived open PRs can see different results after syncing with the target branch or rebasing. This can be valid, though you must check which new merge base is now calculating new code.

### 6.3. Rebase, Merge, and Cherry-Pick

Rebasing creates new commits and alters visible history. Merging pulls changes from another branch into the current one. Cherry-picking creates a new commit containing similar changes under a different identifier. Depending on the tool, these operations affect merge base, blame, and new-code detection.

After these operations, re-verify commit SHA, target branch, Git history, and new-code measures. Never assume prior results still represent the new revision.

### 6.4. Shallow Clones or Missing Refs

CI checks out partial history or skips fetching the reference branch. The scanner lacks comparison data. Common signs include failing to find merge base, failing to identify the branch, or reporting zero/abnormal new code.

Check checkout logs, `git branch -a`, `git log`, and fetch depth settings in CI. Increase depth or fetch extra refs strictly as required by the analyzer.

### 6.5. Project Version Updated Out of Sync

The build file may bump the version while the analysis pipeline still sends the old one; or the scanner receives the new version before release completes. In multi-module projects, modules may update versions at different times.

Establish a single authoritative source for project version and pass that value into both analysis and release steps. Store the submitted version in each run's metadata.

### 6.6. Baseline Reset During Configuration Changes

Some tools allow editing the new-code definition or picking an analysis run as a reference point. Resetting without logging can reclassify the whole codebase. Before making changes, check whether the action creates a new baseline, alters history, or immediately impacts gates.

## 7. Impact on Issues, Coverage, and Quality Gates

When the baseline drifts, metrics computed specifically on new code can change even if source code stays identical.

| Metric | Potential Impact When Baseline Shifts |
|---|---|
| New issues | Old issues may reclassify as new or existing depending on the new scope |
| Coverage on new code | The set of lines in the denominator changes, shifting coverage percentage |
| Duplication on new code | Code blocks counted toward new code change |
| Complexity on new code | Evaluated functions/lines may differ per tool rules |
| New code size | Line count or new code element count may grow or shrink |
| Quality gate | New-code conditions may pass/fail differently despite identical commits |

For instance, new-code coverage jumps from 72% to 88% after changing the reference branch. Do not conclude tests just improved if neither tests nor source changed. The new denominator may simply have excluded an uncovered section.

Similarly, a drop in new issues after updating project version does not prove issues were fixed. Those issues likely moved to legacy code when the baseline reset.

## 8. How to Safely Change a Reference Branch

Before switching a reference branch, follow this sequence:

1. **State the reason:** e.g., PR switches to a new target branch or repository renames its main branch.
2. **Verify the new branch:** confirm it exists, belongs to the right repository, and matches the comparison goal.
3. **Record pre-change state:** old branch name, base commit, new issue count, new code size, coverage, and gate status.
4. **Inspect Git history:** confirm merge base and required data exist in CI checkouts.
5. **Pilot test:** run analysis on a representative branch/PR and inspect the new-code diff.
6. **Assess metric changes:** separate shifts caused by baseline, source, and other config changes.
7. **Approve and announce:** record owner, effective time, and affected PRs.
8. **Update pipeline:** ensure CI passes the right target/reference branch and wait for fresh results.
9. **Monitor post-change:** compare subsequent runs against the same baseline.

If results are wrong, restore the prior reference branch and re-run analysis on a known revision. Never manually edit issue statuses just to make numbers match old reports.

## 9. How to Safely Update a Project Version

For baselines relying on previous version, tie version updates into the release workflow.

### 9.1. Before Release

- Identify the current version and upcoming release version.
- Check the project key and version metadata sent to the scanner.
- Confirm release branches and modules with independent versions.
- Record measures and gate status before marking the new milestone.
- Define when the new version takes effect per release policy.

### 9.2. At Release

Update the baseline only when the release event meets agreed criteria. For example, if previous version represents officially released software, do not mark the new milestone while the release is still pending approval or unreleased.

If a release involves multiple steps—building candidates, signing artifacts, staging deployment, production deployment—pick one official milestone event. Do not let different pipelines update versions at different moments.

### 9.3. After Release

Run a confirmation scan to ensure the tool received the new version and applied the new baseline as expected. Save version, commit, timestamp, branch, and task ID. Verify old issues remain visible in overall reports or the backlog.

## 10. Managing Parallel Branches and Multiple Versions

Products with long-term maintenance and release branches need separate baselines per development stream.

Example:

```text
main ------------------- Current development line
  \--- feature/search -- PR targeting main

release/2.x ------------- 2.x maintenance line
  \--- hotfix/2.4.3 ----- PR targeting release/2.x

release/3.x ------------- 3.x release line
  \--- fix/3.0.1 -------- PR targeting release/3.x
```

PR `hotfix/2.4.3` normally needs evaluation against `release/2.x`, not automatically against `main`. After fixing a bug on a release branch, the team may cherry-pick or merge the fix into `main`/`release/3.x`. Each integration needs analysis on its corresponding revision and baseline.

For multi-project/multi-module setups, determine whether project versions are unified or independent. If modules release independently, a single shared version may misrepresent individual module lifecycles.

## 11. Example of Investigating Baseline Drift

Suppose a PR receives no new commits for hours, yet the dashboard shifts from 4 new issues and 82% coverage to 11 new issues and 74% coverage.

Investigation steps:

1. Compare commit SHAs of both analyses to confirm source stayed unchanged.
2. Check whether the reference branch and target branch changed.
3. Inspect before/after merge base and new commits on the reference branch.
4. Check whether CI fetched sufficient history and branch refs.
5. Diff the lists of files/lines classified as new code.
6. Check project version, new code definition, and other config changes.
7. Determine whether new issues rose because the diff expanded or because rules/profiles changed.
8. Record the conclusion: source change, baseline shift, or configuration change.

Only after identifying root cause should you decide whether to update the baseline, fix checkout config, or fix issues in code.

## 12. Metadata to Store for Explainable Results

Every analysis run should store enough metadata to reproduce how new code was determined:

| Metadata | Purpose |
|---|---|
| Project key/module | Identifies analysis scope |
| Commit SHA | Identifies exact source revision |
| Source branch and target branch | Identifies analyzed branch and PR target |
| Reference branch | Identifies configured base branch |
| Merge base or base revision if available | Traces actual comparison point |
| Project/application version | Identifies version milestone passed to analysis |
| New code definition | Shows whether tool used reference branch, previous version, or another baseline |
| Scanner/analyzer version | Separates tool-driven changes |
| Quality profile/rule revision | Explains finding-set changes |
| Checkout depth and SCM metadata | Confirms sufficient history for analysis |
| Analysis task ID and timestamp | Links results to the exact run |

If the tool does not store all metadata, the pipeline can log it or store internal artifacts per organizational policy. Never put tokens or secrets into metadata.

## 13. Common Symptoms and Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| New issues rise/fall while source is unchanged | Reference branch or baseline changed | Compare branch, merge base, and new code definition |
| New code coverage swings sharply | New line set changed or report belongs to different revision | Inspect new code size, commit, and coverage report |
| Cannot determine new code | Missing base branch, Git history, or version metadata | Check fetch, branch mapping, and scanner logs |
| PR uses wrong baseline | Reference branch mismatches target branch | Cross-check PR metadata and project config |
| Old issues vanish from new code | Baseline was reset or new version recorded | Check issues in overall report and version markers |
| Release branch has excessive new code | Mistakenly compared against diverged development branch | Pick reference branch matching release line |
| Results change after rebase | Merge base and commit history shifted | Compare revisions, merge bases, and diffs before/after |
| CI and local classify differently | Different checkout depths, branch refs, or metadata | Compare environments and checkout commands |
| Modules show inconsistent baselines | Out-of-sync version/module mapping | Check version conventions and project assignments |

## 14. Checklist Before Changing a Reference Branch or Version

- [ ] Identified how the tool currently defines new code.
- [ ] Recorded current reference branch, version marker, or base revision.
- [ ] Confirmed new branch fits the target branch and release lifecycle.
- [ ] Checked merge base, fetch depth, and Git history in CI.
- [ ] Defined when the new version takes effect in the release process.
- [ ] Project version passes consistently across build, release, and scanner.
- [ ] Did not confuse project version with scanner/analyzer version.
- [ ] Saved pre-change issue counts, new code size, coverage, duplication, and gate status.
- [ ] Pilot-tested on a representative PR/branch if impact is high.
- [ ] Assessed impact on open PRs and parallel release branches.
- [ ] Change has an owner, reason, timestamp, and change record.
- [ ] Re-ran analysis and confirmed results tie to the exact commit/baseline.
- [ ] Legacy issues remain tracked in overall reports or backlogs.

## 15. Key Terms to Remember

| Term | Meaning |
|---|---|
| New code | Code classified as new per baseline definition |
| Legacy/existing code | Code outside new-code scope under the same definition |
| Baseline | Reference point used to identify new code |
| Reference branch | Git branch used as the comparison base |
| Target branch | Branch a PR intends to merge into |
| Merge base | Nearest common ancestor commit used to compare two Git branches |
| Previous version | Prior version used as the new-code milestone |
| Version marker | Version metadata passed to or recorded during analysis |
| Baseline drift | Comparison point shifting and altering measurement scope |
| Shallow clone | Git checkout containing only partial history |
| Analysis revision | Specific commit/revision being analyzed |
| New code definition | Configuration specifying how new code is determined |

Changing a reference branch or updating a version can shift the baseline and alter how new code is classified, even when source code has not changed. For explainable results, teams need to select milestones matching PR or release workflows, synchronize CI metadata, preserve adequate Git history per tool requirements, and document every change. Only when the baseline is clearly managed do coverage, issues, duplication, complexity, and quality gates reflect the code the team actually aims to control.
