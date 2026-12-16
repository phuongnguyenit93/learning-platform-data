# The Role of Git History, Target Branch, and Baseline

In continuous code quality inspection, teams often want to know which new issues a pull request (PR) introduces, what issues already exist in legacy code, and how quality metrics change after each update. To answer these questions, the system must accurately determine the scope of **new code** and **existing/legacy code**.

Git history, the target branch, and the comparison baseline provide the foundation for determining that scope. Git history stores the commit graph and relationships between revisions; the target branch indicates which branch the PR proposes to merge into; the baseline defines the revision or time window used as the reference point during calculation. If any of these three elements is misidentified, results for new findings, coverage, duplication, and quality gates may fail to reflect the actual change.

## 1. New Code and Legacy Code in Continuous Inspection

**New code** is the code identified as belonging to the change scope under the comparison rules chosen by the project. In a PR, this scope is typically determined by comparing the source branch commit against a common ancestor or a revision of the target branch. In long-term quality reports, new code may also be defined by a version milestone, start date, or previous analysis.

**Legacy code** is the code outside the new scope under the same rules. Legacy code may still contain bugs, code smells, duplication, or low coverage; calling it "legacy" or "old" does not mean it is good or requires no attention. This label simply distinguishes issues that existed before the current change from issues arising within the scope under evaluation.

Separating the two scopes helps teams improve the codebase incrementally without forcing every PR to resolve all historical technical debt. A common policy is to require new code to introduce no severe issues while planning legacy code remediation based on risk and change frequency.

## 2. What Information Does Git History Provide?

Git stores history as a graph of commits. Each commit represents a snapshot of the repository state and references its parent commits. Most regular commits have one parent; merge commits typically have two or more parents. Branches are movable references pointing to commits, not independent copies of the full history.

Git history helps determine:

- Which commit produced the code state being inspected.
- Which commits reside on the source branch and target branch.
- The common ancestor between two branches.
- Which files or lines were added, modified, deleted, renamed, or moved.
- Which changes appeared within a specific commit range.
- Context for changes via commit messages, diffs, and file history.

Useful Git commands:

```bash
# View a compact commit graph across branches
git log --oneline --graph --decorate --all

# View change history of a file
git log --follow -- path/to/file

# View commits that modified a file
git log --oneline -- path/to/file

# Find the nearest common ancestor of target branch and HEAD
git merge-base origin/main HEAD
```

These commands help investigate history and identify comparison points. Replace `origin/main` with the PR's actual target branch; do not assume every repository uses `main`.

### History Does Not Define New Code on Its Own

Git records events and relationships between revisions, but it does not decide the quality policy for where "new code" begins. An analysis platform may use the merge base, previous analysis, version milestone, or a configured time period. Therefore, distinguish between:

- **Git history:** data about commits and changes.
- **Comparison point:** the revision selected to compare two states.
- **New-code definition:** the platform or project rule defining what counts as new.
- **Quality baseline:** the quality reference used to evaluate new-code conditions or trends over time.

These concepts are related but not synonymous. The same Git history can yield different new-code scopes if the project chooses different baselines.

## 3. Source Branch and Target Branch of a Pull Request

A PR typically has:

- **Source/head branch:** holds the commits proposing changes.
- **Target/base branch:** the branch the PR intends to merge into, such as `main`, `develop`, or a release branch.

The target branch is a critical part of analysis context. The same source branch can produce different diffs when compared against two different target branches. For example, a PR targeting `release/2.x` can have a different scope from one targeting `main` because the two branches have evolved along separate histories.

```mermaid
flowchart LR
    A((Common commit)) --> B1[Target branch: main]
    A --> B2[Source branch: feature/report]
    B1 --> C1[New commit on main]
    B2 --> C2[PR commit 1]
    B2 --> C3[PR commit 2]
    C1 -. updated while PR is open .-> D[Comparison scope needs recalculation]
    C3 --> D
```

When the target branch receives new commits while a PR is open, the common ancestor or diff may shift. An analysis computed before the target branch updated may no longer represent the current merge. CI must determine the source revision, target revision, and baseline update policy consistently.

## 4. What Is a Merge Base and Why Does It Matter?

A **merge base** is the common ancestor commit chosen by Git as the reference point when comparing two branches. For a typical PR, the merge base is usually the basis for determining changes on the source branch since the source and target branches diverged.

Example:

```text
          A---B---C  (origin/main)
         /
P---Q---R
         \
          S---T      (feature/report)
```

In this example, `R` is the nearest common ancestor of the two branches. Changes on the source branch relative to the common point are represented by commits `S` and `T`. The target branch also has commits `A`, `B`, `C` after the common point.

You can determine the merge base and inspect the diff with:

```bash
git fetch origin main
BASE=$(git merge-base origin/main HEAD)
git diff --stat "$BASE" HEAD
git diff --name-status "$BASE" HEAD
```

This is a Bash-style shell example. In CI, `HEAD` must be the source branch commit under test and `origin/main` must be the exact target branch. If the CI platform checks out a temporary merge commit, verify whether `HEAD` points to the merge commit or the source branch commit; do not assume they are identical.

### Two-Endpoint Comparison vs. Comparison from Merge Base

Git supports multiple ways to generate diffs. Comparing two revisions directly shows the difference between two specific states. Comparing from the merge base to the source branch HEAD shows changes on the source side since the common point. Some PR platforms render diffs in their own ways, though they usually rely on the relationship between base and head as well.

It is essential to use the same rule when:

- Computing the list of changed files.
- Identifying new lines of code.
- Mapping findings to new code or legacy code.
- Collecting coverage for new lines/branches.
- Evaluating duplication and other metrics on the change scope.

If different tools use different comparison points, dashboards can show contradictory results. For instance, a finding might be counted as new in an analyzer report while lying outside the diff displayed by the PR review tool.

## 5. Common Types of Baselines

No single baseline type fits every workflow. Choose based on evaluation goals and release organization.

| Baseline Type | How It Is Determined | Suitable When | Limitations to Note |
|---|---|---|---|
| Merge base with target branch | Common ancestor between source and target branches | Evaluating PR change scope | Must fetch sufficient history and identify the right target branch |
| Fixed revision | A selected commit or tag | Comparing against a release version or project milestone | May include many accumulated changes since that milestone |
| Previous analysis | Previous analysis result on the same branch/project | Tracking continuous trends on a branch | Depends on whether the prior run was complete and on the right revision |
| Time milestone | Changes after a selected date or period | Tracking quality since adopting a new policy | Hard to map accurately when files move or history is rewritten |
| Reference branch | Comparing against a designated branch | Teams developing against a shared canonical branch | Must keep the reference branch updated and appropriate |

A project can use merge base for PRs and a release milestone for trend dashboards. When presenting results, always state which baseline was used.

### Choosing a Baseline by Goal

- Want to know what a PR adds relative to the branch receiving the change: use the merge base with the target branch per PR policy.
- Want to evaluate the quality of a release against the previous release: use the release revision or tag.
- Want to track changes on a long-lived development branch: use the previous analysis or a stably managed milestone.
- Want to apply a "clean as you code" policy: clearly define the start point or baseline for new code, then keep the rule consistent.

Do not change the baseline merely to reduce the number of new findings or make a quality gate pass. If the baseline must change because the target branch or release strategy changed, document the reason and timestamp so readers understand the difference in reports.

## 6. How Does Git History Help Identify Changes?

A diff typically classifies changes into:

- **Added:** new content added.
- **Modified:** existing content changed.
- **Deleted:** content removed.
- **Renamed/moved:** a file renamed or relocated; Git usually infers this from content similarity.

When calculating new code, platforms may track added or modified lines. Handling of modified lines varies by tool: some treat replaced lines as new; others focus on added lines. Understand your platform's definition before comparing numbers.

Git also supports tracing file history and authorship via `git log`, `git blame`, or revision diffs. This information helps understand why a piece of code appeared and how it changed. However, authorship history should not be used to assign personal blame for quality. The goal is understanding technical context and identifying the right scope for remediation.

### Renamed or Moved Files

When a file is renamed, Git tools can detect the rename based on content similarity. If the analysis platform fails to detect this operation, it may treat the entire file as deleting the old one and adding a new one, causing new-code metrics to spike abnormally.

To reduce distortion:

- Check whether the diff detects the rename/move.
- Keep file-move changes separate from major logic changes when possible.
- Verify coverage reports and findings still map to the new path.
- Check how the platform handles renamed files when computing new code.

## 7. Relationship Between Baseline and Quality Metrics

The baseline affects the scope over which metrics are calculated. The same codebase can produce different results if the new-code scope differs.

### New Findings

A finding may be considered new if its location or related code snippet falls within the changed scope according to the baseline. If an old finding is fixed, deleted, or moved, the platform may update its status or identifier. Each tool's fingerprinting and issue-matching mechanism can affect results.

### Coverage on New Code

Coverage on new code typically measures how well lines or branches in the new scope are executed by the test suite. If the baseline is wrong or the coverage report belongs to a different revision, coverage can rise or fall without reflecting reality. Ensure test reports and coverage reports match the exact commit and source paths.

### Duplication

Duplication on new code typically inspects repeated code blocks related to added or modified sections, per the analyzer's detection rules. If the diff scope shifts due to target branch updates or undetected file renames, duplication rates can change without a corresponding logic change.

### Complexity and Size

Complexity metrics may be reported for an entire affected function or class, even when only a small part of the function changed. Read the finding location and calculation scope carefully; do not assume the entire complexity value represents new code written in the PR.

| Metric | Role of the Baseline | What to Verify |
|---|---|---|
| New findings | Determines whether a finding belongs to the change or pre-existed | Location, fingerprint, and revision |
| New-code coverage | Determines which lines/branches are in measurement scope | Coverage report commit and new-line detection method |
| Duplication | Determines which new code enters comparison | File scope, renames, and duplicate block detection method |
| Complexity | Determines which changed components are evaluated | Relevant methods/classes and metric definition |
| Added/deleted LOC | Defines the two endpoints of the diff | Target branch, merge base, and line-counting method |

## 8. Example: Target Branch Changes While a PR Is Open

Suppose `feature/export` was branched from `main` at commit `P`. The feature branch has two commits `S` and `T`. While the PR is open, `main` receives commits `A` and `B`.

Initially:

```text
P---S---T  feature/export
 
P---A      main
```

After the target branch advances:

```text
P---S---T  feature/export
 \
  A---B    main
```

The common point may still be `P`, but once the source branch is updated or rebased, commit relationships and diffs can change. If `main` modified the same file, the PR may have conflicts, or actual post-merge changes may differ from the earlier analysis.

Appropriate workflow:

1. CI checks out the exact source branch revision and updates target branch info.
2. Determine the new merge base according to PR policy.
3. Recalculate the diff and new code scope.
4. Run build, tests, and scanner, collecting reports for the current revision.
5. Recalculate new findings, coverage, duplication, and quality gate.
6. Use only results tied to the current commit and baseline.

Whether the PR is merged via merge commit, squash, or rebase, post-merge history will differ. This does not necessarily alter the review already performed, but you must understand the merge strategy to trace commits later and select the right baseline for subsequent analyses.

## 9. Scenarios That Can Distort the Comparison Baseline

### Shallow Clone

CI may check out only partial history to save time. If the common ancestor commit lies outside the downloaded history, `git merge-base` may fail to find the right result or find nothing at all.

Fix by fetching sufficient history or fetching the target branch and required commits as specified by the platform. Never silently substitute the nearest available commit as a fallback baseline when the merge base cannot be determined.

### Wrong Target Branch

If a pipeline always compares against `main` while a PR actually targets `release/2.x`, the change scope will be wrong. Pull the target branch from PR metadata or official CI variables and validate the branch name.

### Force Push or Rebase

Force-pushing and rebasing rewrite commit relationships on the source branch. Old SHAs may no longer belong to the current history. CI must re-analyze the new revision and avoid using results attached to obsolete SHAs.

### Missing or Wrong SCM Metadata

If the scanner fails to recognize the repository, revision, branch, or PR, the platform may assign results to the default branch or fail to classify new code properly. Check scanner logs, SCM configuration, and metadata passed by CI.

### Reports from Different Revisions

A test job runs on commit `T`, while the scanner analyzes commit `U` after code changed. Coverage or test results then no longer represent the analyzed code. Tag artifacts with the commit SHA and aggregate only data from the same revision.

### Undocumented Baseline Changes

Changing the date milestone, reference branch, or previous analysis can cause findings to be reclassified. Without documentation, dashboards can show unexpected spikes or drops in new findings. Every baseline change needs an owner and clear rationale.

## 10. Workflow for Determining New Code in CI

A reference workflow for PRs:

```mermaid
flowchart TD
    A[Receive PR metadata] --> B[Get source SHA and target branch]
    B --> C[Fetch sufficient Git history]
    C --> D[Compute merge base or selected baseline]
    D --> E[Compare baseline with source revision]
    E --> F[Identify added/modified/deleted files and lines]
    F --> G[Run build, tests, and scanner on same revision]
    G --> H[Link report with baseline and commit]
    H --> I[Compute findings/coverage/duplication/complexity on new code]
    I --> J[Evaluate quality gate]
    J --> K[Display results on PR]
```

Input data checklist:

- Source branch and target branch are determined from PR metadata.
- Source commit SHA is the exact revision checked out and analyzed.
- Target branch is fetched sufficiently to determine the merge base.
- Git history is deep enough to find the common ancestor per policy.
- Scanner receives the right project key, SCM URL, branch/PR, and revision.
- Test results, coverage reports, and analyzer reports belong to the same revision.
- Baseline and new code definition are recorded alongside results.
- If the baseline cannot be determined, the pipeline reports an error or insufficient-data status per policy rather than picking a substitute reference on its own.

## 11. Long-Term Baseline Management

To track new code quality consistently, teams must define who may change the baseline and how changes are communicated.

A governance process should include:

1. **Ownership:** designate the team or person responsible for the new code definition and quality milestones.
2. **Rules:** document whether the baseline uses merge base, tag, revision, date, or previous analysis.
3. **Versioning:** record the milestone, SHA, effective time, and reason for change.
4. **Consistency:** ensure CI, scanner, and platform use the same rules.
5. **Impact assessment:** before changing the baseline, evaluate how finding counts, coverage, duplication, and gate status may shift.
6. **Monitoring:** periodically audit projects for missing, stale, or misaligned baselines.

Do not use baselines as a way to hide technical debt from view. Reports should preserve visibility into both new findings and backlog findings while clearly showing what belongs to the PR scope versus historical issues.

## 12. Checklist for Reviewing New Code Results

- [ ] Correct source branch, target branch, and commit SHA of the PR.
- [ ] Git history is sufficient to determine the merge base or chosen baseline.
- [ ] Comparison method is documented and consistent across tools.
- [ ] File renames/moves are detected appropriately.
- [ ] New findings are distinguished from pre-existing findings.
- [ ] Coverage and test results belong to the analyzed revision.
- [ ] Duplication and complexity are read within the scope the tool actually measures.
- [ ] Old results are not substituted for a new revision after force push, rebase, or target branch updates.
- [ ] Baseline changes have rationale, ownership, and an audit trail.
- [ ] When a baseline cannot be determined, the system clearly reports missing data instead of silently passing.

## Conclusion

Git history provides the commit graph and change data; the target branch identifies which version the PR will be compared against; the merge base is typically the common ancestor used to isolate source branch changes; the baseline sets the reference point used to separate new code from legacy code. When source SHA, target branch, Git history, test reports, and analysis configuration are aligned, teams can evaluate new findings, coverage, duplication, and complexity on the right scope. Managing versioned, traceable baselines ensures quality gates reflect real changes while supporting gradual legacy improvement without obscuring existing technical debt.
