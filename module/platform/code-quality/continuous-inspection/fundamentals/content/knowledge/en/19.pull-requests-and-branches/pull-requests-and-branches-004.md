# Insufficient Git History and Incorrect Change Comparison Scope

Quality evaluation results on a pull request (PR) are only reliable when tools can see sufficient Git information and compare the correct scope of changes. If CI checks out the repository with a shallow history, lacks the target branch, or lacks the base commit, the tool may fail to determine the merge base, blame, new code, or which files actually belong to the PR. Conversely, if the wrong two comparison endpoints are chosen, the report may include changes that already exist on the target branch or omit changes from the PR.

In continuous code quality evaluation, comparison scope directly affects new findings, coverage on new code, duplication, complexity, and the quality gate. A gate can fail because the report mistakenly counts legacy code; it can also pass falsely because the code requiring inspection was excluded from the diff. Therefore, teams need to understand the commit graph, shallow clones, merge base, and how the tool determines "new code" before interpreting results.

## 1. Why do Git history and diff scope matter?

Git stores history as a commit graph. A commit defines the state of a code tree and links to parent commits. A branch is a pointer that moves to commits; when a PR is updated, rebased, or merged, references and ancestor relationships can change.

CI and code analysis tools often need more than the current source code snapshot:

- The PR's source commit to know what code is being proposed.
- The target branch commit to identify the starting point of the change.
- The merge base to determine the closest common ancestor of the two branches.
- Commit history to support blame, author attribution, or change analysis.
- Tags or release metadata if the quality baseline is tied to a version.

If only one snapshot or a handful of recent commits are checked out, tools may lack the data to construct these relationships. If sufficient history is checked out but the wrong base commit is used, results can still be wrong. Therefore, two conditions must be verified separately: **completeness of Git data** and **accuracy of comparison scope**.

## 2. Understanding source commit, target commit, and merge base

Suppose the `main` branch has commit `A`, and then a feature branch is created and advances to `B` and `C`. Meanwhile, `main` continues with commit `D`. The PR proposes merging the feature branch into `main`.

```mermaid
flowchart LR
    A((A)) --> B((B))
    B --> C((C))
    A --> D((D))
    C --> E((Merge result))
    D --> E
```

In the diagram, `A` is the merge base; `C` is the source commit of the feature branch; `D` is the latest commit on the target branch. To view the changes the feature branch introduces since the branch point, the standard scope is from the merge base to the source commit.

Concepts to distinguish:

- **Head/source commit:** the latest commit on the source branch proposed by the PR.
- **Base/target commit:** the commit on the target branch used as a reference at evaluation time.
- **Merge base:** the common ancestor commit determined by Git between two branches.
- **Merge commit or synthetic merge commit:** a combined commit created by a user or CI platform to simulate the merge outcome.
- **New code baseline:** the reference point the quality tool uses to identify new code. This baseline can be the merge base, a fixed commit, a release version, or a project-configured time period.

The merge base and new code baseline may coincide in a PR workflow, though not always. An analysis tool may apply its own new code definition; verify the actual configuration.

## 3. Shallow clones and signs of missing Git history

A shallow clone is a repository copy that downloads only part of the history, usually limited by commit count or depth. CI systems often use this to reduce checkout time and download size.

For example, a checkout fetching only the latest commit may suffice to compile source code, but will not suffice to find the common ancestor between the PR branch and target branch if the merge base lies outside the downloaded history. In that case:

- `git log` shows only a partial history.
- `git blame` may fail to trace back to original commits.
- `git merge-base` may fail to find a common ancestor due to missing data.
- PR analysis tools may report missing SCM data or fail to compute new code.
- Findings may fail to associate accurately with commits or code lines.

### Detecting a shallow repository

Run the following commands in the CI workspace:

```bash
git rev-parse --is-shallow-repository
git log --oneline --decorate -n 20
git branch -a --contains HEAD
```

The first command returns `true` if the repository is shallow. The next two help observe available history and references, though they do not by themselves prove enough data exists for PR comparison.

Check the merge base between the target branch and source branch:

```bash
git merge-base origin/main HEAD
```

If no merge base is found, the target branch may not have been fetched, history may be truncated too shallowly, or the two refs may not share the expected ancestry. Verify refs and history before drawing conclusions.

### When is full history needed?

Not every pipeline needs full history. Some build or unit test steps need only the current snapshot. However, PR analysis, blame, long-term baseline determination, or tools requiring SCM history may need full history or at least enough to cover the merge base and relevant commits.

If the scanner documentation requires a full clone, configure the analysis job to fetch full history. If the tool only needs a bounded range, you can fetch the target branch and enough commits to locate the merge base, then verify the result. Do not pick an arbitrary depth without checking.

## 4. Fetch the right branches and commits before computing diffs

A repository may have the source commit yet lack the remote-tracking ref of the target branch. In that situation, diff or merge-base commands may fail or use a stale ref left over in the workspace.

Example with remote `origin` and target branch `main`:

```bash
git fetch origin main
git fetch --unshallow origin
git rev-parse HEAD
git rev-parse origin/main
git merge-base origin/main HEAD
```

The command `git fetch --unshallow` converts a shallow repository into one with full history when the remote provides that history. This command is unnecessary if the repository is already complete; check beforehand with `git rev-parse --is-shallow-repository`.

If you want to selectively download specific branches and history, configure explicit refspecs. The target branch name in a PR might not be `main`; pull the name or SHA from the CI event payload rather than hardcoding a default branch.

### Controlled fetch example

```bash
git fetch origin \
  "+refs/heads/${BASE_BRANCH}:refs/remotes/origin/${BASE_BRANCH}"

git merge-base "refs/remotes/origin/${BASE_BRANCH}" HEAD
```

The `BASE_BRANCH` variable must be retrieved from validated PR metadata and handled safely in the shell. If the scanner requires full history, fetching only the target branch is still insufficient; fetch additional history per tool requirements.

## 5. Distinguishing `git diff A..B` and `git diff A...B`

This is a common source of confusion when determining PR scope. The three-dot syntax of `git diff` has a different meaning than the two-dot syntax.

| Command | Meaning in `git diff` | When to use |
|---|---|---|
| `git diff A B` | Directly compares code trees at A and B | Want to know the difference between two specific snapshots |
| `git diff A..B` | Equivalent to comparing A with B | Want to compare two chosen endpoints |
| `git diff A...B` | Compares the merge base of A and B with B | Want to see changes on branch B since its common point with A |

Example for viewing changes of PR branch `feature/payment` relative to target branch `main`:

```bash
git diff origin/main...feature/payment
```

The three-dot command aligns with the interpretation "changes on the PR branch since the common branch point." In contrast:

```bash
git diff origin/main..feature/payment
```

directly compares the snapshots of the two refs. If `main` has advanced with new commits after the feature branch diverged, a two-endpoint diff can include changes on `main`, causing the report to misattribute them as PR changes.

**Note:** the syntax `A..B` in `git log` represents the set of commits reachable from B but not from A; do not extrapolate that semantics to `git diff`. In `git diff`, two dots compare two endpoints.

### Verifying merge base with explicit commands

When you want to avoid syntax confusion, resolve the merge base first and diff directly:

```bash
BASE=$(git merge-base origin/main HEAD)
git diff "$BASE" HEAD
```

Before using it, verify that the `BASE` variable is non-empty. If the merge-base command fails, stop publishing PR analysis results and investigate history/refs. Do not substitute an arbitrary SHA just to keep the pipeline going.

## 6. How incorrect comparison scope skews quality results

If the diff scope is wrong, every metric based on new code can be affected.

### Including changes already on the target branch

If the latest target branch snapshot is compared directly with the PR branch improperly, changes introduced into the target branch after the PR branched off can appear in the report. This can inflate new lines, the coverage denominator, duplication, or complexity attributed to the PR.

### Missing part of the PR's changes

If the base ref or merge base selected is too recent, some PR branch commits may be treated as already part of the baseline. New findings, modified lines, or required tests may be overlooked.

### Analyzing the wrong synthetic commit

Some platforms create a synthetic merge commit to simulate the merged outcome. If the pipeline builds this commit while the scanner receives the source branch SHA, or vice versa, the report may not represent the same code state. Explicitly record the source SHA, base SHA, and the actual SHA built/scanned.

### Quality baseline mismatching the PR diff

A PR diff usually answers "what did this branch change since the common point?" A quality tool's new code baseline may answer "what code was added since a specific version or analysis milestone?" If a team uses these two concepts interchangeably without aligned configuration, PR reports and overall reports may diverge.

| Mismatch | Possible consequence | Signs to check |
|---|---|---|
| Missing merge base | Scanner cannot determine PR scope | SCM logs missing data, merge-base failed |
| Stale base ref or wrong branch | Report overcounts or undercounts changes | Base SHA mismatches PR payload |
| Using two-endpoint diff instead of merge-base diff | Includes changes on the target branch | Diff contains commits/files not belonging to the PR branch |
| Inconsistent synthetic merge SHA usage | Build and scan describe two different code states | SHA in manifest differs from SHA received by scanner |
| Wrong new code baseline | New code coverage and findings computed on wrong scope | Tool baseline differs from team's intended definition |
| File rename/copy not recognized properly | Change statistics or findings misattributed | Report treats rename as deleting old file and adding new file |

## 7. Renames, deletions, and directory structure changes

Git stores snapshots of the file tree; renames are typically detected by comparing contents between two commits, rather than always being stored as a distinct rename object type. Diff tools can detect file renames based on similarity and configured thresholds.

This matters for quality analysis:

- A renamed file may be reported as a deleted file and a new file if the tool fails to detect the rename.
- Old findings may fail to carry over to the new path.
- New code coverage may be recomputed if the tool treats the new file as entirely new content.
- Moving packages or modules may alter analysis scope if include/exclude paths are not updated.

When a PR primarily moves or renames files, inspect the diff with appropriate rename detection options and check the scanner report. For example:

```bash
git diff --find-renames origin/main...HEAD
git diff --summary origin/main...HEAD
```

Rename detection thresholds can affect results; do not force tools to classify every file pair as a rename. Verify content and the meaning of the change.

## 8. Rebases, merging target branch, and force pushes

While a PR is open, the target branch may receive new commits. The source branch may also be rebased, merge the target branch, or be force-pushed. These operations alter the commit graph and can shift the merge base or source SHA.

### When the target branch updates

The pipeline should retrieve the current target commit from the CI event or provided ref, then compute the new merge base. If the target branch advanced, the PR scope may differ from the previous run. Re-run analysis on the exact commit pair rather than relying on old reports.

### When the source branch is rebased

Rebasing creates new commits with different SHAs, even though the change content may be equivalent. Findings should be matched by content and rule rather than only by SHA or line number. The scanner must re-run on the new commit.

### When force-pushing

Force-pushing can replace source branch history. CI must verify that the commit SHA specified by the event still exists and was checked out. Do not use artifacts from a previous run as the result for a new SHA merely because the PR number stayed the same.

### When merge commits or merge queues exist

If the platform uses a merge queue, the commit tested may be a synthetic commit distinct from the PR head. Store enough metadata to separate results for the PR head, merge candidate, and post-merge commit. Quality gate policy must specify which result is mandatory.

## 9. Checkout configuration in CI

Parameter names vary across CI platforms. The general principle is: retrieve the right commit, fetch sufficient refs and history required by the tool, and verify the merge base before running analysis.

### GitHub Actions example

Checkout actions typically allow configuring history depth. For analysis jobs requiring full history, configure:

```yaml
steps:
  - name: Checkout repository
    uses: actions/checkout@v4
    with:
      fetch-depth: 0

  - name: Verify Git context
    shell: bash
    run: |
      git rev-parse --is-shallow-repository
      git rev-parse HEAD
      git merge-base "origin/${GITHUB_BASE_REF}" HEAD
```

`fetch-depth: 0` requests fetching full history per the action's behavior. In a real project, ensure the base ref has been fetched and ref names fit the event; the example above illustrates PR verification and does not replace full configuration for permissions and refspecs.

### GitLab CI example

GitLab Runner can limit clone depth via configuration variables such as `GIT_DEPTH`. Analysis jobs requiring full history can set:

```yaml
variables:
  GIT_DEPTH: "0"

quality-analysis:
  script:
    - git rev-parse --is-shallow-repository
    - git rev-parse HEAD
    - git fetch origin "$CI_MERGE_REQUEST_TARGET_BRANCH_NAME"
    - git merge-base "origin/$CI_MERGE_REQUEST_TARGET_BRANCH_NAME" HEAD
    - ./gradlew check
```

This is a conceptual example. Depending on runner configuration and refspecs, remote-tracking refs may need to be explicitly created or updated; verify using `git branch -r` and actual SHAs. If the analyzer requires full history, fetching only the target branch with a default depth may still be insufficient.

### When only bounded history is needed

Bounded depth can be used if:

- Base SHA and source SHA are clearly determined.
- The merge base lies within the fetched history.
- The scanner does not require full history or deeper blame.
- The pipeline verifies the merge base and diff scope before publishing results.

If any condition is unmet, increase depth or fetch full history per tool documentation.

## 10. Verifying diff scope before analysis

Before running the scanner, include an independent check to confirm CI is analyzing the right scope. This step can save metadata and the list of changed files as a diagnostic artifact.

Useful commands:

```bash
# Confirm whether the repository is shallow
git rev-parse --is-shallow-repository

# Record both endpoints
git rev-parse HEAD
git rev-parse origin/main

# Compute merge base
git merge-base origin/main HEAD

# View changed files since merge base
git diff --name-status origin/main...HEAD

# View diff statistics
git diff --stat origin/main...HEAD

# View commits only on the PR branch
git log --oneline origin/main..HEAD
```

In the example commands, replace `origin/main` with the PR's actual base ref. The command `git log origin/main..HEAD` lists commits reachable from `HEAD` but not from `origin/main`; this is a commit-set comparison, different from how `git diff` determines code tree changes.

### Validity checks

The pipeline should halt or mark analysis incomplete if:

- Source SHA or base SHA cannot be resolved.
- No merge base is found when the tool requires it.
- The repository remains shallow while the scanner requires full history.
- The diff is implausible, such as containing most of the repository when the PR only edits a small module.
- The built commit does not match the commit analyzed by the scanner.
- The base branch in the event payload does not match the ref used to compute the diff.

Do not continue and publish the gate as if evaluated successfully when input scope has not been verified.

## 11. Connection to coverage, duplication, complexity, and quality gate

When the diff scope is accurate, tools have a sound basis to identify new code and calculate related metrics.

### Coverage on new code

If the diff includes too many files, the coverage denominator can inflate because lines outside the PR are counted. If the diff omits new files, coverage can appear artificially high because untested lines are left out of scope. Check the file list and scanner's new code definition before interpreting percentages.

### Duplication

Incorrect scope can cause legacy code blocks on the target branch to be flagged as new duplication, or overlook duplicates introduced by the PR. When files are renamed, verify how the tool tracks old and new files.

### Complexity

If the analyzer computes complexity on new code or modified methods, a wrong base can alter the scope of methods evaluated. Module-wide metrics and new-code metrics do not necessarily share the same denominator.

### Findings and quality gate

"New" findings depend on the baseline and comparison against prior results. If the baseline is wrong, old warnings can be classified as new or new warnings as old. The quality gate then reflects mis-scoped data even though the scanner finished cleanly.

| Anomalous result | Possible Git-related cause | Evidence to inspect |
|---|---|---|
| Sudden drop in new code coverage | Diff includes extra code not belonging to PR | Base SHA, merge base, file list, and coverage denominator |
| No new findings despite PR adding major logic | Diff or baseline omitted part of new code | Source SHA, new code definition, SCM log |
| Many old findings turn into new findings | Baseline or analysis history mismatch | Baseline revision, commit history, and rule profile |
| Sharp jump in duplication after rename | Tool failed to recognize file rename | `git diff --summary`, file paths, and rename config |
| Gate differs across two runs on the same PR | Base branch or source commit changed | CI event payload, source/base SHA, and run ID |

## 12. Attaching Git metadata to analysis reports

Every PR analysis should retain enough information to reproduce how scope was determined. Minimal metadata can include:

- Repository and CI event type.
- PR number, source branch, and target branch.
- Source SHA, base SHA, and merge-base SHA.
- Actual commit SHA built and scanned.
- Shallow clone status and history fetch method.
- List of changed files or diff summary.
- New code baseline and scanner configuration version.
- CI run ID and analysis timestamp.

Illustrative manifest example:

```json
{
  "repository": "order-service",
  "event": "pull_request",
  "pull_request": 247,
  "source_branch": "feature/payment",
  "target_branch": "main",
  "source_sha": "a18c42f9d2e765b104567890abcdef0123456789",
  "target_sha": "c31b8d7e6f5a43210987654321abcdef012345678",
  "merge_base_sha": "71aa902bc3d4e5f67890123456789abcdef012345",
  "analyzed_sha": "a18c42f9d2e765b104567890abcdef0123456789",
  "git_history": {
    "is_shallow": false,
    "diff_strategy": "merge-base-to-source"
  },
  "analysis": {
    "new_code_baseline": "merge-base",
    "quality_profile_revision": "profile-v8",
    "ci_run_id": "quality-9182"
  }
}
```

The SHAs and IDs above are example data only. In a real pipeline, generate the manifest from CI metadata and executed Git commands; do not hand-enter SHAs or label `is_shallow: false` without checking the repository.

## 13. Procedure when incorrect history or diff is detected

When the scanner reports missing SCM data or an implausible list of changed files, follow these steps in order:

1. Confirm event, repository, source SHA, and target SHA from the CI payload.
2. Verify whether actual `HEAD` matches the intended commit under analysis.
3. Check `git rev-parse --is-shallow-repository`.
4. Confirm the base branch has been fetched and the remote-tracking ref points to the right SHA.
5. Compute `git merge-base` and check whether the result is valid.
6. Generate a diff from merge base to source commit; cross-check the file list against the PR contents.
7. If history is missing, fetch more or switch to full history per scanner requirements.
8. Re-run analysis on the same source/base pair and save the new metadata.
9. Publish findings, metrics, and quality gate only after confirming scope.

If a merge base still cannot be found after fetching full history, verify whether both refs actually belong to the same history, whether the repository uses a fork on a different remote, whether the target branch was replaced, or whether the CI event supplied an incorrect ref. Do not pick a chronologically nearest commit as a substitute base.

## 14. Checklist for reviewing Git history and PR scope

- [ ] CI event supplies the right repository, PR, source branch, and target branch.
- [ ] Source SHA and base SHA are completely recorded.
- [ ] Commit built and scanned matches the expected commit.
- [ ] Repository is not shallow if the tool requires full history.
- [ ] Base ref has been fetched and points to the right commit at evaluation time.
- [ ] Merge base is successfully computed when required by the workflow.
- [ ] Diff scope uses proper semantics, such as merge-base-to-source for PR branch changes.
- [ ] `git diff A..B` is not confused with `git diff A...B`.
- [ ] File renames, deletions, and module moves are checked when relevant.
- [ ] Scanner's new code baseline is distinguished from the PR's merge base.
- [ ] Coverage, duplication, complexity, and new findings are computed on the right scope.
- [ ] Git metadata, scanner configuration, and CI run details are stored alongside the report.
- [ ] Pipeline does not publish a passed quality gate when SCM data or diff scope is invalid.

Insufficient Git history and incorrect comparison scope can cause PR analysis results to either miss or overcount data. When CI checks out the right commit, fetches enough history, resolves the merge base, and verifies diff semantics, teams can place greater trust in new findings, coverage, duplication, complexity, and quality gates. This forms the foundation for reviewing properly scoped changes and making evidence-based quality decisions.
