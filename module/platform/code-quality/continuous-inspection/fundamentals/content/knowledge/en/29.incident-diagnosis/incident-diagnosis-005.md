# New Code Misidentified Due to Target Branch or Git History

In continuous inspection, many quality gates apply dedicated conditions to **new code** to prevent new changes from adding technical debt while the team addresses legacy code on a planned schedule. However, the scanner can misclassify the new-code scope if the pipeline analyzes against the wrong target branch, fetches insufficient Git history, lacks a reference branch, or uses a baseline that is no longer appropriate.

Common symptoms include a small PR suddenly having almost an entire file or module treated as new code; old issues appearing in the new-code report; new-code coverage dropping abnormally; or the same commit yielding different results locally versus in CI. These cases can fail the quality gate even though the source change introduced no corresponding debt.

In the **Continuous Inspection Fundamentals** module, new-code scope directly affects issues, coverage, duplication, and quality gates. When metrics look anomalous, verify the source revision, target branch, merge base, reference branch, Git history, and new-code definition configuration before modifying code or loosening gates. The goal is for the scanner to compare the exact changes against the exact reference point.

## 1. How Is New Code Determined?

New code is the portion of source code treated by the tool as new according to a configured definition or baseline. Exact determination depends on the analysis platform and branch/PR mode. Some systems compare the current branch against a reference/target branch; some use a previous version, start date, or time window; and some combine Git SCM metadata and blame to trace line origins.

Therefore, never assume "new code" always means the lines appearing in `git diff` of the last commit. Identify precisely which mode, baseline, and Git refs/history the tool requires.

### 1.1. Common Definition Types

| Definition type | Interpretation | Risk when misconfigured |
|---|---|---|
| Reference branch | Compares the analyzed branch against a reference branch | Wrong target/reference makes changed scope too large or too small |
| Previous version | Compares against a prior analyzed/released version | Wrong version metadata picks the wrong baseline |
| Since date | Treats code added after a date/timestamp as new | Clock, timezone, or wrong date skews scope |
| Pull request diff | Analyzes changes in the PR against target/base per tool integration | Wrong PR metadata or target SHA distorts the diff |
| SCM/blame-based attribution | Uses Git history to determine which commit/date added or edited lines | Shallow clone or missing commits leaves blame incomplete |

A product may combine multiple mechanisms or behave differently between branch analysis and PR analysis. Consult documentation and logs for the deployed scanner/server version.

### 1.2. Why Does the Target Branch Matter?

During PR analysis, the system typically needs the source branch and target branch to determine what changed. If a PR from `feature/payment` targets `main`, yet the pipeline mistakenly sends `release/1.x` as the target, the merge base and diff can differ substantially.

Example:

```text
PR source: feature/payment
Expected target: main
Actual target sent to scanner: release/1.x
```

If `main` and `release/1.x` have diverged significantly, the tool may treat many existing lines as different from the supplied target. New-code measures no longer reflect the changes reviewers are examining.

### 1.3. Why Does Git History Matter?

Scanners or integrations may require commit ancestry, merge base, refs, and blame metadata. If a clone holds only a few recent commits or fails to fetch the target branch, the tool may be unable to determine the comparison point. Some tools fail explicitly; others fall back or produce unexpected results.

Missing history does not mean the source code is wrong. It means the scanner lacks sufficient SCM information to determine relationships across revisions accurately.

## 2. Recognizing Symptoms of Misclassified New Code

The following signs indicate you should investigate baseline/Git context before fixing individual findings:

- A PR edits only a few lines, yet nearly the whole file is marked as new code.
- Many long-standing issues suddenly turn into new issues.
- New-code coverage plunges even though the PR made minimal changes to test scope or logic.
- Duplication on new code spikes immediately after changing the target branch.
- Local analysis and CI analysis report different new-code scopes.
- The same commit yields different results across two runs.
- Scanner logs warn about missing SCM blame, shallow clone, or missing reference branch.
- PR decoration displays a target branch different from the actual PR.
- After a rebase, squash merge, or force-push, new-code metrics shift abnormally.

### 2.1. Distinguishing Baseline Errors from Real Source Changes

First, inspect the actual diff between source and target. If the diff is legitimately large, the new-code scope may be valid. If the diff is small yet the scanner marks the entire file, check rename detection, line endings, generated sources, target SHA, and SCM metadata.

Do not conclude it is a scanner bug merely because numbers look unexpected. Gather evidence from Git and analysis logs.

## 3. Verifying PR Source, Target, and Commit SHAs

A PR should be identified by multiple values, not just branch names:

- **Source branch:** branch holding contributor changes.
- **Source/head SHA:** exact commit under analysis.
- **Target/base branch:** branch the PR targets.
- **Target/base SHA:** exact state of the target branch at analysis time.
- **Merge base:** common ancestor commit Git uses for three-way comparison.
- **Merge-result SHA:** synthetic revision combining source and target if the platform creates a merged result.
- **Pipeline/run ID:** CI run producing the result.
- **Analysis task ID:** server task processing the scanner report.

Branch names are moving pointers. `main` today may point to a different commit tomorrow. During investigation, record exact SHAs rather than only writing `main` or `feature/payment`.

### 3.1. Inspecting Current Branch and Commits

```bash
git status --short --branch
git branch -vv
git log --oneline --decorate -12
git rev-parse HEAD
```

These commands identify which branch the workspace is on, which commit HEAD points to, and what recent commits exist in history.

### 3.2. Confirming Target Branch Was Fetched

```bash
git branch -r
git show-ref --verify refs/remotes/origin/main
git show-ref --verify refs/remotes/origin/release/1.x
```

Replace example branch names with actual targets. If a ref does not exist, the pipeline may not have fetched the target branch or remote tracking refs may be stale.

### 3.3. Checking CI Event Metadata

Compare values from the CI event against the Git checkout:

| Metadata | What to verify |
|---|---|
| Repository | Exact source repository and scanner project |
| PR/MR ID | Exact review request |
| Source branch | Exact contributing branch |
| Source/head SHA | Matches `git rev-parse HEAD` or revision analyzed by scanner |
| Target branch | Matches target in the current PR |
| Target SHA | Target revision used by the pipeline |
| Merge base | Computable by Git and consistent with source/target relationship |
| Analysis task | Belongs to the right run and revision |

If event metadata and checkout mismatch, fix trigger/checkout/scanner parameters before interpreting metrics.

## 4. Checking Merge Base and Actual Diff

Git merge base is the best common ancestor of two commits in the ancestry graph. Many PR workflows rely on this relationship to determine changes between source and target.

### 4.1. Computing Merge Base

```bash
git merge-base origin/main HEAD
```

If the command returns no commit, history may be missing, the target ref may not be fetched, or the two branches share no common ancestor in the current data.

### 4.2. Viewing the Three-Dot Diff

```bash
git diff --stat origin/main...HEAD
git diff --name-status origin/main...HEAD
git diff origin/main...HEAD
```

In Git, `A...B` in `git diff` typically compares the merge base of A/B against B. This is usually the right way to view feature branch changes since divergence. However, PR platforms and scanners may use separate API/diff calculations; compare against the PR diff shown in SCM.

### 4.3. Comparing with Two-Dot Diff

```bash
git diff --stat origin/main..HEAD
```

Two dots compare the two trees directly at the endpoints, which is not equivalent to the PR diff from the merge base. If the target branch received many new commits, the output includes target-side changes not yet integrated into source. Do not mistake this comparison for PR scope.

### 4.4. Reading the Commit Graph

```bash
git log --graph --oneline --decorate --all -30
```

The graph reveals whether source merged target, whether merge commits exist, whether histories diverged, or whether commits were rewritten.

## 5. Checking Shallow Clones and Missing Git History

CI often optimizes checkout speed via shallow clones. If fetch depth is too small, the runner may hold only a few commits near HEAD and lack the merge base or blame history required.

### 5.1. Checking Whether the Repository Is Shallow

```bash
git rev-parse --is-shallow-repository
git rev-parse --git-dir
git log --oneline --all --max-count=30
```

If the first command returns `true`, the repository is currently a shallow clone. This is not always wrong, but may be insufficient for analyses requiring merge base or blame.

### 5.2. Fetching Additional History

In GitHub Actions, example checkout with full history:

```yaml
- uses: actions/checkout@v4
  with:
    fetch-depth: 0
```

In GitLab CI, configure suitable clone depth or fetch additional history in the job:

```yaml
variables:
  GIT_DEPTH: "0"
```

Or fetch the target branch explicitly:

```bash
git fetch --no-tags origin main
```

Variable names and behaviors depend on runner version/configuration. After fetching, re-verify refs, merge base, and diff. Do not assume changing depth settings automatically brings in all required refs.

### 5.3. When Is Full History Needed?

If the analyzer requires SCM blame or the merge base lies deeper than the current fetch depth, retrieve sufficient commit ancestry. Some pipelines only need the target fetched with enough history to find the common ancestor; some integrations require full history. Use the fetch level specified by tool documentation and verify on the actual repository.

### 5.4. Partial Clones and Missing Objects

Partial clones defer downloading certain Git objects. If the pipeline fails to retrieve needed objects due to network, promisor remote, or fetch settings, history commands can fail. Inspect Git fetch logs and verify the runner can reach the remote.

## 6. Checking SCM Blame and Line Attribution

Some analyzers use Git blame to associate lines with commits/authors/dates, helping determine new code by baseline or trace issue origins. If blame is absent or inaccurate, new-code attribution can be affected.

### 6.1. Inspecting Blame on Suspect Files

```bash
git blame -w -- path/to/PaymentService.java
```

`-w` ignores whitespace differences when computing blame. Use `-L` to restrict to a line range:

```bash
git blame -w -L 80,140 -- path/to/PaymentService.java
```

Compare assigned commits/dates with actual history. If many old lines are unusually attributed to a recent commit, check whether the file was reformatted wholesale, replaced, renamed, or had its history rewritten.

### 6.2. Blame Can Shift After Formatting or File Rewrites

A commit changing only line endings, formatting, or indentation across an entire file can make blame harder to trace to original lines, depending on how the analyzer and Git interpret it. Use `.git-blame-ignore-revs` if supported by your platform and tool to mark large formatting commits to ignore during blame. Ensure the analyzer actually reads this ignore file; never assume all scanners apply it automatically.

### 6.3. Rename and Copy Detection

When a file is renamed or moved, Git detects renames via similarity rather than storing a dedicated rename object. If content changes heavily at the same time, rename detection may fail to link history as expected. Check:

```bash
git diff --summary origin/main...HEAD
git diff --find-renames --name-status origin/main...HEAD
```

Where practical, separate renames/moves from content refactors to keep history clear and reviewable.

## 7. Git Operations That Can Alter New-Code Scope

Git history is a commit graph; history-rewriting operations can change SHAs, ancestry, and merge bases even when final file contents remain similar.

### 7.1. Rebase

Rebase replays feature commits onto a new base, producing new commit SHAs. If rebased cleanly onto target and the scanner receives the right target ref, the PR diff may remain content-equivalent. However, merge base and attribution can change.

After a rebase:

- Verify the new HEAD.
- Fetch the latest target.
- Recompute the merge base.
- Check PR diff and SCM blame.
- Rerun the scanner on the new revision.

Do not treat gate results from the pre-rebase SHA as results for the new SHA.

### 7.2. Squash Merge

Squash merge creates a single new commit containing the PR's combined changes rather than keeping individual source commits on the target branch. If post-merge pipelines use a reference branch or version-based baseline, understand how the analysis baseline shifted. Never use a pre-merge PR commit SHA to represent the squashed commit on target.

### 7.3. Merge Commit

A merge commit has two parents and represents integrating target into source or source into target. If the pipeline analyzes the merge result, record source SHA, target SHA, and merge-result SHA. Passing only an inappropriate SHA type can make the scanner analyze a state different from the expected PR head.

### 7.4. Cherry-Pick

Cherry-pick creates a new commit on another branch, typically with a new SHA despite an identical patch. With release branches or backports, new-code scope may differ from the original PR. Verify the receiving branch's baseline and corresponding analysis policy.

### 7.5. Force-Push

Force-push replaces earlier commits with rewritten history. Older pipelines may still be running and finish late. All results must bind to the exact SHA; never publish an old commit's status as the new head's result.

### 7.6. Large Formatting Commits

A commit reformatting an entire file can cause many lines to be treated as changed or shift blame attribution. When the intent is strictly formatting, consider isolating the formatting commit, recording it in ignore-revs if policy allows, and confirming analyzer support.

## 8. Checking the New-Code Definition Configuration

After verifying Git data, inspect the baseline/reference settings in the analysis system.

Questions to answer:

- Which new-code definition is the project using?
- Does PR analysis receive the right target/reference branch?
- Does branch analysis use the configured reference branch?
- Does the reference branch exist and is it up to date?
- Is the baseline version-based, date-based, or branch comparison?
- Are there project-level overrides or global defaults?
- Did profiles or exclusions change at the same time?
- Does the configuration apply to the current analysis task or an older one?

### 8.1. Nonexistent or Misnamed Reference Branch

If configuration points to `develop` while the repository switched to `main`, the system may fail to find the reference or fall back depending on the product. Fix the configuration through the owner workflow, verify the actual branch, and run a new analysis.

### 8.2. Target Branch Changes While PR Is Open

Suppose a PR is open from `feature/payment` to `main`. During review, `main` receives many new commits. The merge base between source and target may stay at the old point, yet target SHA and merge result have changed. Some systems update PR analysis against the current target; others require a new pipeline run or branch metadata refresh.

Verify the target SHA used by the CI event and scanner, not merely the target branch name.

### 8.3. Changing the Baseline Is Not a Fix for Old Findings

Changing the reference branch or new-code baseline can move old issues out of the new-code set. While valid when development strategy changes, it requires justification, an owner, and documented impact. Never shift the baseline just to make a gate pass or hide legacy issues.

## 9. Ordered Diagnostic Process

When new-code scope appears wrong, proceed step by step:

1. Record project, PR/MR ID, source/head SHA, target branch/SHA, and analysis task ID.
2. Verify the runner checked out the right source revision.
3. Confirm the target/reference ref exists in the local clone.
4. Check whether the repository is shallow.
5. Fetch target and required history.
6. Compute merge base and inspect three-dot diff.
7. Compare diff against the SCM PR UI.
8. Inspect blame on misclassified files.
9. Check renames, formatting, line endings, and generated sources.
10. Verify new-code definition and project/PR parameters.
11. Check scanner logs for SCM warnings and branch metadata.
12. Rerun analysis on the right SHA and new task.
13. Compare before/after new-code scope, findings, and measures.

Do not change thresholds or suppress issues while the cause of misclassification remains unknown. If source scope is wrong, fix source/target/history/config first, then evaluate the gate.

## 10. Example: Entire File Treated as New Code Due to Missing History

A PR adds only 12 lines to `PaymentService.java`, yet the scanner flags nearly the entire file as new code and new-code coverage drops sharply.

Investigation:

1. CI logs show checkout used a small fetch depth.
2. `git rev-parse --is-shallow-repository` returns `true`.
3. `git merge-base origin/main HEAD` cannot locate a merge base due to missing commit ancestry.
4. Target ref exists, but history is insufficient.
5. After fetching full history, merge base resolves and three-dot diff narrows back to 12 lines matching the PR UI.
6. Rerunning the scanner on the same source SHA with full SCM data restores accurate new-code scope.

The fix is adjusting checkout/fetch depth and ensuring target history is available before scanning. No source code edits or coverage gate reductions are needed, because the root cause was incomplete SCM data.

## 11. Example: Wrong Target Branch Shifts New-Code Scope

A PR targets `main`, yet the workflow uses a repository default variable passing `develop` as target. `main` and `develop` have substantially different histories and contents.

Investigation:

- PR metadata confirms target is `main`.
- Workflow logs show scanner parameters receiving `develop`.
- `git diff origin/develop...HEAD` differs noticeably from `git diff origin/main...HEAD`.
- New-code report includes many files absent from the PR diff.

Remediation:

1. Read target branch from the trustworthy PR event.
2. Fetch the exact target ref.
3. Pass proper PR/branch parameters per scanner documentation.
4. Verify source SHA, target SHA, and merge base.
5. Run a new analysis and compare scope with the PR diff.

Do not hardcode one shared target branch for all PRs if the repository supports multiple target branches.

## 12. Example: Blame Noised by a Formatting Commit

A PR changes a single conditional in an old class, yet the analyzer marks almost every line in the class as new code. Git history reveals an earlier commit formatted the entire file, altering line endings and indentation.

Investigation:

1. Inspect `git blame -w` to check attribution.
2. Inspect the formatting commit log and diff summary.
3. Confirm logic stayed nearly unchanged while blame was reassigned.
4. Check whether the analyzer supports an ignore-revs file or equivalent mechanism.
5. If supported, add the formatting commit to the ignore list per policy and rerun.
6. If unsupported, isolate/document formatting history and use suitable baseline/PR diff per product guidance.

Do not add `.git-blame-ignore-revs` and assume the scanner reads it. Confirm via logs or analysis results.

## 13. GitHub Actions and GitLab CI: Points to Check

### 13.1. GitHub Actions

For PR workflows, checkouts need sufficient history and target refs per analysis requirements. Example:

```yaml
steps:
  - name: Checkout source revision
    uses: actions/checkout@v4
    with:
      ref: ${{ github.event.pull_request.head.sha }}
      fetch-depth: 0

  - name: Fetch PR target
    run: git fetch --no-tags origin "${{ github.event.pull_request.base.ref }}"

  - name: Verify source revision
    run: test "$(git rev-parse HEAD)" = "${{ github.event.pull_request.head.sha }}"

  - name: Inspect merge base
    run: git merge-base "origin/${{ github.event.pull_request.base.ref }}" HEAD
```

This is illustrative; PR head checkouts, merge refs, and fetch permissions may vary by workflow/event. If the platform supplies a merge-result SHA, decide explicitly whether to analyze head or merge result and record both source and target SHAs.

### 13.2. GitLab CI

In GitLab, check variables such as `CI_COMMIT_SHA`, `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME`, `CI_MERGE_REQUEST_TARGET_BRANCH_NAME`, and `CI_MERGE_REQUEST_DIFF_BASE_SHA` where available for the pipeline source/version. Never assume every variable exists in every pipeline source.

Verification example:

```yaml
variables:
  GIT_DEPTH: "0"

inspect-git-context:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - test "$(git rev-parse HEAD)" = "$CI_COMMIT_SHA"
    - git show-ref --verify "refs/remotes/origin/$CI_MERGE_REQUEST_TARGET_BRANCH_NAME"
    - git merge-base "origin/$CI_MERGE_REQUEST_TARGET_BRANCH_NAME" HEAD
```

Adjust examples to match project refspecs and runner behavior. If target refs are not fetched automatically, add an explicit fetch step and re-verify.

## 14. Common Errors and Fixes

| Symptom | Possible cause | Verification/fix |
|---|---|---|
| Entire file becomes new code | Shallow clone or incomplete blame | Check shallow status, fetch history, and inspect blame |
| Scanner diff larger than PR UI | Wrong target branch/SHA or different comparison method | Cross-check event metadata, merge base, and PR diff |
| Reference branch not found | Not fetched or misnamed | Fetch exact ref and check new-code definition |
| `git merge-base` returns nothing | Missing history or no common ancestor | Fetch deeper, inspect repository ancestry |
| Local and CI classify differently | Different refs, clone depth, scanner config, or tool version | Compare build/analysis metadata and Git refs |
| Gate shifts sharply after rebase | Merge base/SHA/blame changed | Verify new target and rerun on new SHA |
| Whole file treated as new after formatting | Blame affected by rewrite/line endings | Check blame and ignore-revs support |
| Old issues turn into new issues | Baseline/reference branch shifted | Check new-code definition and target SHA |
| PR from release branch has unusual scope | Pipeline defaulted to `main` as target | Read target from PR event; do not hardcode |
| Old gate displayed after force-push | Older pipeline/task finished late | Tie results to exact SHA and task ID |
| Rename counted as full delete/add | Rename detection failed to link history | Check diff summary; separate rename and content changes |
| Shallow clone false yet target ref missing | Repo has full depth but target not fetched | Inspect remote refs and fetch exact target |

## 15. What Not to Do When New Code Is Misidentified

- Do not loosen the quality gate merely to clear a failure caused by a wrong baseline.
- Do not exclude entire files/packages without identifying the root cause.
- Do not switch the reference branch just to make old issues disappear from new-code scope.
- Do not reuse scanner results from a pre-rebase or pre-force-push commit.
- Do not only increase fetch depth without checking target refs and merge base.
- Do not assume the scanner computes diffs identically to `git diff` or the PR UI.
- Do not conclude blame is accurate just because `git blame` succeeded; verify attribution at suspect lines.
- Do not mix massive formatting commits with logic changes when they can be separated for clean history.
- Do not ignore SCM warnings in scanner logs if the quality gate relies on new-code measures.

## 16. New-Code Scope Verification Checklist

- [ ] Identified the exact analyzed source/head SHA.
- [ ] Identified the right target branch and target SHA.
- [ ] Determined whether the pipeline analyzes PR head or merge result.
- [ ] Target/reference branch exists in the clone.
- [ ] Git history is sufficient to compute merge base and blame per tool requirements.
- [ ] Checked `git rev-parse --is-shallow-repository`.
- [ ] Computed merge base and inspected three-dot diff.
- [ ] Git diff aligns with SCM PR diff, or differences are explained.
- [ ] Inspected blame on misclassified files/lines.
- [ ] Checked renames, formatting, line endings, and generated sources.
- [ ] New-code definition/reference branch aligns with policy.
- [ ] Scanner logs have no unresolved SCM/history warnings.
- [ ] Rules/profiles/exclusions/baseline did not change unexpectedly.
- [ ] Results come from a new analysis task on the right commit.
- [ ] Gate and measures re-verified after fixing Git context.

## 17. Key Terms to Remember

| Term | Meaning |
|---|---|
| New code | Portion of source considered new per the tool's baseline/definition |
| Target/base branch | Destination branch into which a PR intends to integrate |
| Source/head SHA | Specific commit on the source branch under analysis |
| Merge base | Common ancestor determined by Git between two revisions |
| Reference branch | Branch used as baseline in certain analysis modes |
| Shallow clone | Repository clone holding only partial commit history |
| Git history | Commit graph and ancestry relationships in a repository |
| SCM blame | Metadata attributing lines to commits/authors via Git history |
| Rebase | Replaying commits onto another base, creating new SHAs |
| Squash merge | Combining multiple commits into one commit upon integration |
| Merge result | Revision combining source and target for verification |
| Force-push | Updating a ref with rewritten/replaced history |
| Rename detection | Mechanism recognizing moved/renamed files via similarity |
| New-code definition | Configuration specifying the baseline and scope of new code |

When new code is misidentified, inspect Git context before modifying code or quality gates. Verify source/head SHA, target branch/SHA, merge base, history completeness, SCM blame, and new-code definition; then compare diffs against the actual PR and scanner logs. Shallow clones, wrong target refs, rebases, squashes, force-pushes, renames, or formatting commits can all alter what is treated as new. Once refs, history, and configuration are corrected, run a new analysis on the right revision and re-verify coverage, duplication, findings, and the quality gate. An evidence-based approach avoids lowering quality standards merely to mask a baseline or Git history error.