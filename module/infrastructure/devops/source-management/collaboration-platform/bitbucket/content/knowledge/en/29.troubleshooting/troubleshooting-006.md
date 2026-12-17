# Resolving Conflicts and Stale Check Results

A pull request may still fail to merge even after code has been reviewed and CI previously reported green. Two common causes are **conflicts between the source branch and destination branch**, and **check results that no longer apply to the current commit**. Conflicts occur when Git cannot automatically combine changes; stale check results occur when builds, Code Insights reports, or approvals reflect an older source/target state than the one currently requested for merge.

To handle this properly, distinguish three state layers: **Git graph and file contents**, **pull request/merge check state**, and **CI/Code Insights results attached to a specific commit or merge result**. A successful build on an old commit does not prove a new commit is safe; clearing PR conflicts also does not mean builds and reviews are up to date.

This lesson belongs to the **Troubleshooting** chapter of the **COLLABORATION_BITBUCKET** module. Learners practice diagnosing and resolving Git conflicts, PR merge failures, build statuses, merge checks, and Code Insights in Bitbucket collaboration workflows. Content distinguishes Bitbucket Data Center from Bitbucket Cloud where behavior or settings differ.

> **Core rule:** resolve conflicts with a commit whose contents have been verified, then rerun checks on the latest commit (or the merge result commit if using a merge queue). Never mark an old build as successful for a new commit unless CI actually tested that commit.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain why a source branch can conflict with a destination branch.
2. Distinguish content conflicts, modify/delete, add/add, rename, and binary conflicts.
3. Use Git to fetch, merge, or rebase the destination branch into the source branch.
4. Read conflict markers and inspect the list of unresolved files.
5. Safely complete or abort a merge/rebase.
6. Push the conflict-resolution commit and verify the PR updates.
7. Distinguish an old commit's build status from the latest commit's build status.
8. Diagnose merge checks requiring a number of successful builds on the latest commit.
9. Understand why multiple FAILED build statuses still fail a Cloud merge check even when the most recent run succeeded.
10. Design stable build status keys for each CI job.
11. Refresh Code Insights reports/annotations when the diff changes.
12. Verify approvals, requested changes, and merge checks per platform.
13. Handle transactional failures and asynchronous PR state updates.
14. Understand that merge queues test merge result commits and must rerun when results no longer represent the changes to be merged.
15. Produce runbooks, verification matrices, and post-remediation evidence.

## 2. Understanding Related States

| Component | What does it represent? | When can it become stale? |
| --- | --- | --- |
| Source branch | Commits and contents proposed by the team | On new commits, rebase, amend, or force-push |
| Destination branch | Code state that will receive changes | When another PR or new commit is merged |
| Pull request diff | Delta between source and destination relative to merge base | When either branch changes |
| Merge conflict | Git cannot automatically combine certain changes | When source/target both change related contents or structures |
| Build status | CI result bound to a commit SHA | When source branch advances to a new SHA or build ran on a different commit |
| Code Insights report | Quality report/annotations from tools | When analyzed code or diff changes |
| Approval / requested changes | Reviewer feedback on a PR version | When source diff changes; reset behavior depends on platform/settings |
| Merge queue result | Commit combining PR with current target and potentially preceding queued PRs | When target or queue changes |

### 2.1. Example of an Out-of-Sync PR State

~~~text
PR #42
  Source branch: feature/payment-timeout
  Source HEAD:   a1b2c3d
  Target branch: main
  Target HEAD:   e4f5a6b

CI:
  a1b2c3d -> SUCCESSFUL

Later, developer pushes a new commit:
  Source HEAD:   9c8d7e6

Result:
  SUCCESSFUL build for a1b2c3d remains valid history
  but does not prove code at 9c8d7e6 passed.
~~~

A PR can simultaneously clear its conflicts yet remain unmergeable because the new commit lacks a successful build, approvals were reset, or Code Insights has not updated.

## 3. Why Merge Conflicts Occur

Git computes a common merge base between two branches and derives changes from base to source and from base to target. If both sides modify regions that cannot be automatically merged, Git asks the developer to decide the final contents.

Common scenarios:

| Conflict type | Example | How to decide |
| --- | --- | --- |
| Content conflict | Both branches edit the same lines or adjacent regions | Combine the intent of both changes |
| Add/add | Both branches create a file at the same path | Pick one file or merge contents |
| Modify/delete | One branch modifies a file, the other deletes it | Determine whether the file is still needed |
| Rename/rename | Both branches rename the same file differently | Pick target name and update references |
| Rename/modify | One branch renames a file, the other edits it under the old name | Keep rename and apply appropriate edits |
| Binary conflict | Both branches alter the same image, archive, or binary | Pick the right artifact or regenerate the file |
| Directory/file | One side creates a file, the other creates a directory with the same name | Adjust structure and paths |
| Submodule conflict | Both sides update the gitlink to different submodule commits | Pick the verified submodule commit |

### 3.1. Conflicts Are Not Necessarily Git Bugs

Git does not understand source code business logic. For instance, one branch changes a timeout unit from seconds to milliseconds while another changes the default timeout value. Git might merge the text cleanly while producing broken logic. Therefore, even without conflict markers, inspect the diff and run tests after updating from target.

### 3.2. PR Conflicts vs. Local Working Tree Conflicts

- **PR conflict:** Bitbucket detects that source and target cannot automatically merge in their current states.
- **Local conflict:** a merge/rebase/cherry-pick in a local clone leaves unresolved files.

The PR banner signals that action is required; the actual conflicting contents are normally resolved in a Git client and pushed back to the source branch.

## 4. Preparing Before Resolving Conflicts

Before merging or rebasing target into source:

1. Confirm you are in the right repository and right source branch.
2. Inspect the working tree; commit or stash unfinished work.
3. Fetch the latest state from remote.
4. Confirm the destination branch matches the PR's target.
5. Coordinate with others working on the source branch if it is shared.
6. Note the current commit SHA for comparison.

~~~bash
git status --short
git branch --show-current
git remote -v
git fetch origin --prune
git log --oneline --decorate -8
~~~

If the working tree has uncommitted changes, stop and handle them per team workflow. Do not start a merge/rebase without knowing how local edits could be affected.

### 4.1. Inspecting Source and Target Branches

~~~bash
git branch -vv
git log --oneline --graph --decorate --all -20
git merge-base HEAD origin/main
~~~

Replace `origin/main` with the PR's actual remote-tracking branch. `git merge-base` finds the common ancestor commit; `git log --graph` helps spot whether source is behind target, has diverged commits, or is already updated.

## 5. Choosing Merge or Rebase?

Two common approaches to bring new changes from target into source:

| Approach | Command | History | Push after resolution |
| --- | --- | --- | --- |
| Merge target into source | `git merge origin/main` | Preserves existing commits and creates a merge commit if needed | Normal push |
| Rebase source onto target | `git rebase origin/main` | Replays source commits atop new target; commit SHAs change | Usually requires `--force-with-lease` if branch was already pushed |

Choose according to repository convention:

- Use **merge** when multiple people share the branch or the team avoids rewriting history.
- Use **rebase** on personal feature branches when the team wants linear history and policy permits it.
- Never rebase a branch actively pushed to by multiple people without coordination.
- Check the repository's merge strategies and branch permissions before choosing.

The merge strategy Bitbucket uses when merging the PR (merge commit, fast-forward, rebase, squash) is a separate decision at the final merge step. Updating the source branch to resolve conflicts does not force using the same strategy as the PR merge.

## 6. Resolving Conflicts via Merge

Example PR: source `feature/payment-timeout`, target `main`.

### 6.1. Fetch Target and Merge into Source

~~~bash
git fetch origin --prune
git switch feature/payment-timeout
git merge origin/main
~~~

If Git reports conflicts, the merge is in progress and the repository holds unresolved files. Never push this incomplete state to remote.

### 6.2. Inspect Conflicted Files

~~~bash
git status
git diff --name-only --diff-filter=U
git diff --cc
~~~

`git status` lists each file's state. `--diff-filter=U` filters unmerged files. `git diff --cc` shows a combined diff to understand what each side changed.

### 6.3. Reading Conflict Markers

A text conflict typically looks like:

~~~text
<<<<<<< HEAD
timeout = 30
=======
timeout = 45
>>>>>>> origin/main
~~~

- The section after `<<<<<<<` is the content of the currently checked-out side in the merge.
- The section between `=======` and `>>>>>>>` is the content from the side being merged in.
- The markers are delimiters only; they are not valid final content.

The resolver must choose one value or combine both sides' logic. Removing markers without deciding the content leaves broken code or invalid files.

### 6.4. Resolve, Stage, and Complete

~~~bash
git add src/config/timeout.yml
git diff --cached
git diff --check
git merge --continue
~~~

Repeat for all conflicted files. Once the merge completes, run relevant tests and inspect the commit graph:

~~~bash
git status
git log --oneline --graph -10
git push origin feature/payment-timeout
~~~

Push the conflict-resolution commit to the PR's source branch. The PR stays open; Bitbucket updates the diff/conflict state to reflect the new state.

### 6.5. Abort the Merge If Needed

If you realize you merged the wrong target or are not ready to resolve, abort the in-progress operation:

~~~bash
git merge --abort
git status
~~~

Abort before proceeding with the right branch. `--abort` is safest when the working tree was clean prior to starting the merge; if prior local edits existed, inspect and preserve them before acting.

## 7. Resolving Conflicts via Rebase

Rebase replays each source commit onto the new target. Each replayed commit can trigger its own conflicts, which must be resolved sequentially.

### 7.1. Start the Rebase

~~~bash
git fetch origin --prune
git switch feature/payment-timeout
git rebase origin/main
~~~

When Git pauses on a conflict, inspect files:

~~~bash
git status
git diff --name-only --diff-filter=U
~~~

Edit files, stage, and continue:

~~~bash
git add src/config/timeout.yml
git diff --cached
git rebase --continue
~~~

If subsequent commits also conflict, repeat until the rebase finishes.

### 7.2. Abort Rebase If Taking the Wrong Path

~~~bash
git rebase --abort
git status
~~~

`git rebase --abort` restores the branch to its state before the rebase started, as far as Git can. Therefore, always begin from a clean working tree and back up important changes beforehand.

### 7.3. Push After Rebase

Rebasing generates new SHAs for replayed commits. If the branch already exists on remote, a regular push is typically rejected because history diverged.

~~~bash
git push --force-with-lease origin feature/payment-timeout
~~~

Use `--force-with-lease` only when:

- The team permits history rewriting on that branch.
- You fetched the latest remote state.
- You coordinated with others working on the branch.
- You verified you will not overwrite teammates' recent commits.

`--force-with-lease` rejects the push if the remote changed unexpectedly, yet does not replace coordinating on shared branches. When uncertain, choose merge over rebase.

## 8. Handling Special Conflict Cases

### 8.1. Modify/Delete

One side edited a file, the other deleted it. Ask:

- Is the file still used?
- Were the editor's changes already moved to a new module/file?
- Do references, tests, or build scripts still point to the file?

If keeping the file, restore required content and stage it. If deleting, confirm deletion does not discard business logic and stage the deletion.

### 8.2. Add/Add

Both sides created a file at the same path. Compare both contents and merge them into a single file; inspect imports, schemas, test fixtures, and references.

### 8.3. Rename/Rename or Rename/Modify

Use `git status` to identify filenames on both sides. Choose one final name, update imports/paths/documentation, and ensure the file is not duplicated. For case-sensitive paths, verify both Windows and Linux environments if the project builds on both.

### 8.4. Binary Files

Git typically cannot merge binary contents. Choose the right version from the business source of truth, or regenerate the artifact from source. For design images, binary documents, or model files, ask the owner to confirm before discarding either side.

### 8.5. Submodules

Submodule conflicts are usually gitlink conflicts: two branches point to different commits of a child repository. Select the verified submodule commit, enter the child repository to confirm the commit exists, then stage the submodule path in the parent repository.

### 8.6. Choosing `ours` or `theirs`

In a regular merge, `--ours` is the version on the currently checked-out branch, and `--theirs` is the version being merged in. You can run:

~~~bash
git checkout --ours -- path/to/file
git checkout --theirs -- path/to/file
~~~

This replaces the entire file with one side; do not use it when changes from both sides must be combined. **During rebase, the practical meaning of ours/theirs is easily confused** because Git replays commits onto upstream; inspect `git status`, `git show`, and both versions before using these flags. After choosing, still review and test the file.

## 9. Verifying Results After Resolution

Resolution is technically complete only when zero unmerged files remain and the final contents have been verified.

~~~bash
git status
git diff --check
git diff --cached
git diff origin/main...HEAD
~~~

Checklist:

- No conflict markers such as `<<<<<<<`, `=======`, `>>>>>>>` remain.
- No meaningful changes from source or target were accidentally dropped.
- No files were unintentionally deleted, renamed, or wrongly staged.
- No unmerged paths remain in `git status`.
- Relevant tests and static checks pass.
- New commit is pushed to the source branch.
- PR diff and conflict banner updated.

Do not merely grep for markers and declare it clean; markers might legitimately appear in test fixtures. Combine `git status`, `git diff`, and content review.

## 10. PR Still Reports Conflicts After Pushing

Common causes:

1. Pushed to the wrong branch or wrong remote.
2. Resolution commit was not pushed.
3. Another conflicted file remains unresolved.
4. Target branch received another commit after your fetch.
5. PR points to a different source/target than local branches.
6. Bitbucket has not finished asynchronous PR state updates.

Diagnose:

~~~bash
git branch --show-current
git remote -v
git status
git fetch origin --prune
git log --oneline --decorate -8
git merge-base HEAD origin/main
~~~

Compare source HEAD against the latest commit on the remote branch and match the target branch with the PR. Refresh the PR page after pushing. If target continues advancing, repeat updating source and resolving conflicts.

In Bitbucket Data Center, updating PR state after source/target changes may execute asynchronously. If a merge attempt fails due to a transactional failure, wait briefly, refresh the PR to load the latest state, and retry once state stabilizes; do not click Merge repeatedly.

## 11. Understanding Build Statuses Bound to Commit SHAs

CI reports results for a specific commit, typically via commit SHA. Bitbucket displays build statuses on pull requests per commit; one commit can carry multiple build statuses from different jobs/integrations.

Example:

| Commit | Job | Result |
| --- | --- | --- |
| `a1b2c3d` | Unit tests | SUCCESSFUL |
| `a1b2c3d` | Integration tests | SUCCESSFUL |
| `a1b2c3d` | Security scan | SUCCESSFUL |
| `9c8d7e6` | Unit tests | INPROGRESS |
| `9c8d7e6` | Integration tests | Missing |
| `9c8d7e6` | Security scan | Missing |

If `9c8d7e6` is the latest commit, the three results on `a1b2c3d` cannot substitute for checks required on the new commit. This happens after:

- Pushing another commit.
- Rebasing the source branch.
- Amending or squashing commits.
- Resolving conflicts and creating a merge commit.
- Force-pushing changes to source branch history.

### 11.1. How to Verify a Build Ran on the Right Commit

1. Copy the latest source SHA from the PR/branch.
2. Open the Build/CI job and check which commit SHA the job actually checked out.
3. Compare both SHAs.
4. Confirm the build status is displayed on that exact SHA.
5. If they differ, trigger a new build or fix the webhook/CI trigger.

Do not rely only on branch name or most recent build timestamp. A job might build an older commit if a webhook arrived late or the pipeline checked out the wrong ref.

## 12. Merge Checks and Stale Build Results

Merge checks protect target branches. A PR may show green builds yet still fail a merge check because:

- The green build belongs to an older commit.
- Fewer than the required number of builds succeeded on the latest commit.
- An unresolved FAILED or INPROGRESS build exists.
- A specific required build has not reported.
- Code Insights reports/annotations fail conditions.
- The PR still lacks approvals or has incomplete tasks.
- The source branch changed and needs re-review/rebuild.

### 12.1. Bitbucket Data Center

Data Center includes default merge checks such as:

- All reviewers approve.
- Minimum approvals.
- Minimum successful builds.
- No changes requested.
- No incomplete tasks.

Custom merge checks and Code Insights merge checks can be added. Required builds can require specific builds to pass on selected target branches; availability/configuration depends on version and CI integration. Check both project-level and repository-level settings because repositories can inherit or override project settings.

Minimum successful builds and Required builds must be evaluated against the repository's actual CI setup. For Data Center Required builds, Atlassian states selected builds must succeed on the **latest commit of the source branch** for protected target branches. Minimum successful builds checks also block PRs when builds are unmet; whenever source gains a new commit, verify statuses attached to the new SHA and rerun needed jobs.

### 12.2. Bitbucket Cloud

Cloud displays build statuses per commit in the PR. With a Premium workspace, repository admins can require:

- A specific number of successful builds on the latest commit.
- No failed builds on the latest commit.

Merge checks can be suggested or enforced depending on plan and configuration. Premium adds options such as resetting approvals when the source branch changes, keeping approvals if the diff does not change, and preventing merges with unresolved merge checks. Inspect actual workspace/repository settings before assuming an earlier approval remains valid.

### 12.3. Distinguishing Old Builds from Failing Builds

| State | Meaning | Action |
| --- | --- | --- |
| SUCCESSFUL on old SHA | Build passed older code | Rerun on latest SHA if needed |
| No status on latest SHA | CI has not reported for new commit | Check trigger/checkout and run build |
| INPROGRESS on latest SHA | Build still running | Wait for result or investigate hung job |
| FAILED on latest SHA | Latest build hit errors | Fix code/build environment and rerun |
| SUCCESSFUL yet merge check still fails | Missing job, another failed status exists, or wrong status key | Check all statuses, keys, and required builds |

## 13. Multiple Build Statuses on the Same Commit in Bitbucket Cloud

Atlassian documents a specific scenario: one commit has two FAILED build statuses and one SUCCESSFUL. The merge check "minimum number of successful builds for the last commit with no failed builds and no in progress builds" still fails because the merge check evaluates **all build statuses attached to the latest source commit**, not only the most recent status chronologically.

### 13.1. Example of an Unstable Status Key

A Jenkins job posts statuses multiple times to the same commit:

| Run | key | state |
| --- | --- | --- |
| Build 1 | `unit-184` | FAILED |
| Build 2 | `unit-185` | FAILED |
| Build 3 | `unit-186` | SUCCESSFUL |

Three distinct-key statuses still exist. The merge check sees two FAILED entries and blocks the merge even though the latest build succeeded.

### 13.2. Use a Stable Key for the Same Logical Job

With the commit build status API, reuse the same key for reruns of the **same logical job**. The new status overwrites the old status sharing that key:

~~~json
{
  "key": "unit-tests",
  "name": "Unit tests",
  "state": "SUCCESSFUL",
  "url": "https://ci.example.com/job/unit-tests/186",
  "description": "Tests passed for the current commit"
}
~~~

This example illustrates the payload; CI URLs and commit endpoints must be adapted to your environment. Use distinct keys for independent jobs such as `unit-tests`, `integration-tests`, and `security-scan` so each required job maintains its own status. Never share one key across multiple jobs because one job's result would overwrite another's.

### 13.3. Do Not Turn Builds Green by Posting Fake Statuses

Never send `SUCCESSFUL` just to bypass a merge check when the job did not actually run or pass. If an old status is wrong due to a CI integration bug:

1. Verify the job checked out the right SHA.
2. Verify the actual job result.
3. Fix the key mapping or status publishing logic.
4. Post valid statuses per commit SHA and logical job.
5. Confirm the PR shows the updated state.

## 14. Diagnosing Build Status Not Updating

When the latest commit has no status or retains an old status:

### 14.1. Check Triggers

- Were push/PR webhook events delivered?
- Did the CI job trigger from the right repository?
- Does a branch filter exclude the source branch?
- Was the job skipped due to path filters or conditions?
- Is the CI queue backed up or a runner/agent offline?

### 14.2. Check Checkout SHA

In CI logs, print the actual SHA:

~~~bash
git rev-parse HEAD
git status --short
~~~

Compare against the PR's latest source SHA. If CI uses shallow clones, detached HEAD, or merge refs, determine precisely which commit is being tested.

### 14.3. Check Status Publisher

- Did the API call return success?
- Which commit SHA was the status attached to?
- Is the key stable for the same job?
- Does state use the exact enum `INPROGRESS`, `SUCCESSFUL`, or `FAILED`?
- Is the build log URL reachable?
- Is CI posting statuses to the right workspace/repository?

### 14.4. Check Multiple Integrations

If Jenkins, Bamboo, Pipelines, and security scanners all publish statuses, build a table of jobs/keys. An older job may report FAILED late after a newer job already posted SUCCESSFUL. Check timestamps, commit SHAs, and keys to pinpoint which status source fails the merge check.

## 15. Stale Code Insights Reports and Annotations

Code Insights displays static analysis, security scans, unit tests, coverage, build statuses, and annotations on pull requests.

In some older Bitbucket Server/Data Center versions, annotations may display a **possibly obsolete** notice when both source and target modified the same file. Bitbucket cannot confirm whether an annotation on an old line remains accurate because contents/lines shifted. This is version-dependent behavior; current Code Insights Data Center documentation describes reports and annotations without noting this warning in all versions. If your instance UI displays the warning, do not assume the report is necessarily wrong: reviewers must verify against the current diff and request the scanner generate fresh results as appropriate.

Procedure:

1. Identify the commit SHA and diff analyzed by the report.
2. Compare against the PR's current source/target.
3. Re-trigger the scanner/tests on the new commit or merge result per policy.
4. Publish the fresh report/annotations under the appropriate reporter key.
5. Check whether annotations still fall on relevant changed lines.
6. If the issue is real, fix the code; if old annotations no longer apply, replace the report via supported API/integration.

Code Insights merge checks can require a report to exist, pass/fail by condition, or have zero annotations at forbidden severity levels on the diff. Do not ignore a check just because an annotation is flagged possibly obsolete; refresh the report so reviewers have current evidence.

## 16. Approvals and Requested Changes After Source Branch Updates

An approval represents a reviewer's sign-off on the changes they inspected. When the source branch changes, reviewers need to re-verify the diff before merging.

### 16.1. Bitbucket Cloud

With Premium, admins can configure:

- Reset approvals when the source branch is modified.
- Keep approvals if there is no change to the diff, such as empty commits or rebases that leave the diff unchanged.
- Reset requested changes when the source branch is modified.

If the workspace enables resetting approvals, reviewers must re-approve after any push altering the source branch. Even if disabled, teams should still ask reviewers to inspect new diffs per team workflow.

### 16.2. Bitbucket Data Center

Data Center provides merge checks such as minimum approvals, all reviewers approve, no changes requested, and no incomplete tasks. Detailed behavior depends on version, plugins/custom merge checks, and project/repository settings. Do not assume Cloud Premium's approval-reset options exist identically in Data Center.

### 16.3. How to Handle

- Inspect PR activity to identify when the source SHA changed.
- Check which reviewers have viewed the latest commits/diff.
- Address remaining requested changes.
- Confirm sufficient approvals per merge checks.
- Rerun mandatory checks on updated code.

## 17. Target Branch Changes While PR Is Open

When the target branch receives new commits, source can fall behind or conflict. Some Cloud merge checks can cap how many commits source may lag behind target.

Procedure:

1. Fetch the latest target.
2. Determine whether source conflicts or is merely behind.
3. If only behind, update source via merge/rebase per policy.
4. If conflicted, resolve per earlier sections.
5. Push updated source.
6. Rerun CI and refresh approvals/reports per configuration.

Do not equate being behind with having conflicts: a branch can lag behind while Git still merges cleanly. Conversely, a single small edit on the same line can cause a conflict even when the branch is only one commit behind.

## 18. Merge Queues and Merge Result Commits

A merge queue validates changes in the context of the actual code that will be merged into target, rather than testing the source branch in isolation.

### 18.1. How It Works

1. PR is added to the queue.
2. Bitbucket creates a merge result commit combining the PR, current target, and—depending on configuration—preceding PRs in the queue.
3. CI runs on the merge result commit.
4. If required checks pass, Bitbucket updates target and marks the PR merged.
5. If conflicts or check failures occur, the PR is ejected from the queue without merging.

### 18.2. Why Results Can Become Stale

- Target branch changes.
- A preceding PR in the queue merges or is ejected.
- The PR's source branch changes.
- The merge result commit is regenerated with a different SHA.

A passing build on the source commit does not necessarily satisfy a merge queue's required build if the queue requires validating the merge result commit. When the merge result changes, rerun queue builds.

### 18.3. Data Center and Cloud

Bitbucket Data Center 10.4/10.5 and Bitbucket Cloud document merge queues. Configuration options, permissions, and execution types differ by platform/version. Inspect queue status, merge result SHA, and required builds before diagnosing.

## 19. Transactional Failures and Asynchronous PR State Updates

Data Center can report a transactional failure when a multi-step merge strategy (such as rebase then merge) runs while a branch changes mid-operation, causing subsequent steps to no longer apply.

How to handle:

1. Do not immediately retry merging.
2. Wait briefly for asynchronous processing to finish.
3. Refresh the PR to load the latest source/target state.
4. Fetch remote branches and compare SHAs.
5. Check conflicts and merge checks.
6. Retry once state has stabilized.

If the error recurs, inspect application logs, audit trails, and push/merge history to spot concurrent modifications. Never manually edit the database or alter server refs directly.

## 20. Auto-Merge Cancellation Errors

In Data Center 8.15+, auto-merge can wait for merge checks to finish and then merge automatically. Bitbucket can cancel auto-merge when:

- The PR has merge conflicts.
- The source branch receives new code changes.
- The target branch changes.
- Merge checks time out.
- The PR cannot merge within the timeout window.
- The selected merge strategy is no longer applicable.
- The user who requested auto-merge is no longer active or lacks merge permission.

When auto-merge is canceled, inspect the reason in PR activity/email notifications. Update source/target, rerun checks, and re-enable auto-merge if policy permits. Do not treat auto-merge requested state as a guarantee the PR will merge.

## 21. End-to-End Resolution Workflow

~~~mermaid
flowchart TD
    A["PR cannot merge"] --> B{"Conflict?"}
    B -->|Yes| C["Fetch target and inspect Git status"]
    C --> D["Merge or rebase target into source"]
    D --> E["Resolve files and test"]
    E --> F["Push resolved source commit"]
    B -->|No| G["Inspect merge checklist"]
    F --> G
    G --> H{"Latest commit has required checks?"}
    H -->|No| I["Trigger CI / refresh Code Insights"]
    H -->|Yes| J["Check approvals, tasks and branch rules"]
    I --> J
    J --> K{"All checks pass?"}
    K -->|No| L["Fix failing check or reviewer feedback"]
    L --> I
    K -->|Yes| M["Refresh PR and merge / queue"]
~~~

Recommended sequence:

1. Confirm source branch, target branch, and latest SHA.
2. Resolve conflicts if present.
3. Push the new commit to source.
4. Wait for CI to run on the latest SHA.
5. Refresh Code Insights.
6. Check approvals, requested changes, and tasks.
7. Check required builds/merge checks.
8. If using a merge queue, confirm the merge result build passes.
9. Refresh the PR and merge per policy.
10. Verify the target branch post-merge and monitor deployment.

## 22. Quick Diagnosis Matrix

| Symptom | Possible cause | Evidence to inspect | Action |
| --- | --- | --- | --- |
| PR reports merge conflict | Source/target edited same area | PR conflict banner, `git status` | Resolve locally, push source |
| Conflict cleared then reappeared | Target received new commits | Target HEAD and merge base | Fetch target, resolve again |
| Git reports unmerged paths | Incomplete merge/rebase | `git status`, `git diff --name-only --diff-filter=U` | Resolve every file then continue |
| Merge hits transactional failure | Branch changed mid-merge | PR activity, source/target SHAs | Wait, refresh, fetch, and retry |
| Green build yet merge check fails | Build belongs to old SHA | Latest source SHA and build SHA | Trigger build on latest SHA |
| No build on latest commit | CI trigger/branch filter error | CI logs and webhook delivery | Fix trigger and run build |
| Cloud merge check still sees FAILED | Multiple status keys on same SHA | List of statuses and keys | Use stable key for same logical job |
| Required build missing | Specific job has not reported status | Required build config and CI job | Run job and publish right key |
| Code Insights possibly obsolete | Source and target edited same file | Report SHA and current diff | Run scanner and publish new report |
| Approvals lost | Cloud Premium reset approvals or policy | Merge settings, PR activity | Reviewers inspect new diff and re-approve |
| Requested changes persist | Reviewer did not clear or different reset behavior | Reviewer statuses | Address feedback and check policy |
| PR behind target | Target received new commits | Commits behind / branch graph | Sync target into source |
| Auto-merge canceled | Conflicts, changes, timeout, or permission | PR activity/email | Fix cause and re-enable |
| Merge queue build fails | Merge result commit differs from source SHA | Queue status, merge result SHA | Rerun required build on merge result |
| Build status not appearing | CI failed to publish or wrong repo/commit | API response, CI publisher logs | Fix integration/status publisher |

## 23. Runbook: Resolving Conflicts and Updating a PR

Example: source `feature/payment-timeout`, target `main`.

~~~bash
# 1. Start from a clean working tree
git status --short

# 2. Fetch latest state
git fetch origin --prune

# 3. Switch to source branch
git switch feature/payment-timeout

# 4. Merge target into source
git merge origin/main

# 5. Inspect unresolved files
git status
git diff --name-only --diff-filter=U

# 6. After editing files, stage and finish
git add src/config/timeout.yml
git diff --cached
git diff --check
git merge --continue

# 7. Run tests, then push source
git push origin feature/payment-timeout
~~~

After pushing:

- Confirm the PR displays the new source SHA.
- Confirm the conflict banner disappears.
- Confirm CI triggered on the new SHA.
- Confirm approvals/Code Insights updated.
- Check the Merge checklist before merging.

## 24. Runbook: Fixing Inconsistent Cloud Build Statuses

**Scenario:** the latest source commit has two FAILED build statuses and one SUCCESSFUL because the same CI job retried multiple times while sending a different key each run.

1. Open the PR, choose Commits/Builds to inspect statuses on the latest source commit.
2. Copy the commit SHA and list all build statuses on that SHA using the appropriate API.
3. Group statuses by logical job and key.
4. Verify the job actually ran on the current SHA.
5. Fix the publisher to reuse a stable key for the same logical job.
6. Rerun the job on the latest SHA.
7. Publish the new status using the corresponding key.
8. Check the merge check again once Bitbucket receives the status.

Example convention:

| Logical job | Stable key |
| --- | --- |
| Unit tests | `unit-tests` |
| Integration tests | `integration-tests` |
| Security scan | `security-scan` |
| License scan | `license-scan` |

Do not reuse one single key for all jobs. Each independent check needs its own key; retries of that same job reuse its existing key.

## 25. Runbook: Stale Code Insights Reports

1. Record source SHA, target SHA, and report timestamp.
2. Check annotation files/lines on the updated diff.
3. If source or target changed, re-trigger the scanner.
4. Publish fresh reports and annotations for the updated state.
5. Check merge checks requiring report keys/statuses/severities.
6. Reviewers re-examine annotations on the current diff.

If the tool cannot generate a fresh report, document the integration error and owning team. Never delete annotations or disable merge checks just to unblock a PR.

## 26. Lab 1: Resolving a Content Conflict

**Context:** two developers edited the timeout in `config/application.yml`. Target `main` changed timeout from 30 to 45 seconds; source `feature` added retry logic while keeping 30 seconds.

Steps:

1. Create a sandbox repository and two branches.
2. Edit the same line on both branches.
3. Merge target into source to trigger a conflict.
4. Use `git status` and `git diff --cc` to inspect both sides.
5. Choose the right timeout per business requirements while preserving retry logic.
6. Stage, complete the merge, and run tests.
7. Push source and verify the PR has no conflicts.

**Deliverables:** initial conflict diff, final file, commit SHA, and test results.

## 27. Lab 2: Refreshing Build Statuses

**Context:** a PR has a SUCCESSFUL build on commit A; the developer resolves conflicts and pushes commit B. The merge check requires passing builds on the latest commit.

Steps:

1. Record the SHAs of A and B.
2. Confirm status A remains green while status B is missing.
3. Run CI on B.
4. Verify CI checked out B via `git rev-parse HEAD`.
5. Publish the build status for B.
6. Confirm the merge check updates.

**Deliverables:** SHAs A/B, redacted CI logs, and merge check status.

## 28. Lab 3: Fixing Multiple Build Statuses

**Context:** a Bitbucket Cloud merge check keeps failing despite the latest build passing because the same commit carries multiple status keys from retries.

Execute in a sandbox workspace/repository:

1. Create a test commit.
2. Publish a FAILED status with key `unit-tests-old`.
3. Publish a SUCCESSFUL status with key `unit-tests-new`.
4. Observe the merge check when configured to forbid failed builds.
5. Repeat using the same key `unit-tests` across retries of the same job.
6. Compare outcomes and explain why a stable key updates the previous status.

Never test by publishing synthetic statuses to production commits. Use a sandbox and real builds.

## 29. Self-Check Questions

1. **What is a merge conflict?** Git cannot automatically combine certain changes between two branches.
2. **When do conflicts typically occur?** When source and target modify the same region or path in ways that cannot be auto-merged.
3. **Where are PR conflicts resolved?** Typically in a local Git client, then pushed to the source branch.
4. **What command fetches the latest remote state?** `git fetch origin --prune`.
5. **What command merges target into source?** `git merge origin/main` while checked out on the source branch.
6. **What command rebases source onto target?** `git rebase origin/main`.
7. **What command lists unresolved files?** `git diff --name-only --diff-filter=U`.
8. **Once merge conflicts are resolved, which command continues?** `git merge --continue`.
9. **Once rebase conflicts are resolved, which command continues?** `git rebase --continue`.
10. **What command aborts an in-progress merge?** `git merge --abort`.
11. **What command aborts an in-progress rebase?** `git rebase --abort`.
12. **When should merge be preferred over rebase?** When the branch is shared or history rewriting is forbidden.
13. **Why can rebasing require a force push?** Because replayed commits receive new SHAs.
14. **What does `--force-with-lease` protect against?** Rejects overwriting if remote changed unexpectedly; still requires coordinating with teammates.
15. **What is a build status bound to?** A specific commit SHA.
16. **Why is an old build insufficient for a new commit?** Code contents changed and have not been tested on the new SHA.
17. **Which commit does Data Center's minimum successful builds check inspect?** The latest commit on the source branch.
18. **What does Cloud's successful builds on last commit merge check evaluate?** Passing build count and any failed/in-progress statuses on the latest source commit.
19. **Why can a Cloud merge check still fail when the final build passes?** Another FAILED status may still exist on the same commit.
20. **What does a stable status key achieve?** Reruns of the same logical job overwrite the older status sharing that key.
21. **Should one key be shared across all CI jobs?** No; each independent logical job needs its own key.
22. **What does a Code Insights "possibly obsolete" annotation mean?** Source and target may both have edited the file, making the annotation's line mapping uncertain.
23. **What can Cloud Premium do to approvals when the source branch changes?** Reset approvals per settings; optionally keep them if the diff is unchanged.
24. **Can you assume Data Center has identical approval-reset settings?** No; check the actual version, plugins, and configuration.
25. **Which commit do merge queue builds run on?** The merge result commit representing the PR combined with current target/queue.
26. **What makes a merge queue result stale?** Changes to target, source, or preceding PRs in the queue.
27. **What is a transactional failure in Data Center?** A branch changes during a multi-step merge process so subsequent steps no longer apply.
28. **What should be done when a transactional failure occurs?** Wait, refresh the PR, fetch the latest branches, and retry once stable.
29. **Why might a PR have zero conflicts yet still be unmergeable?** Build, approval, task, or Code Insights checks may still fail.
30. **When is it safe to merge?** When conflicts are gone, checks for the latest code state pass, and permissions/policies allow.

## 30. Conflict and Stale Check Resolution Checklist

**Git Conflicts**

- [ ] Right repository, source branch, and destination branch.
- [ ] Clean working tree or local changes preserved.
- [ ] Fetched latest target before merging/rebasing.
- [ ] Selected merge or rebase per team workflow.
- [ ] All unmerged files resolved.
- [ ] No conflict markers left in final contents.
- [ ] Reviewed staged diff and ran tests.
- [ ] Pushed source branch and confirmed PR conflicts cleared.

**Build Statuses and Merge Checks**

- [ ] Recorded latest source SHA.
- [ ] CI checked out the right SHA.
- [ ] All required jobs ran and passed.
- [ ] No unwanted FAILED/INPROGRESS statuses remain on latest SHA.
- [ ] Build status keys are stable per logical job.
- [ ] Required builds/merge checks verified for the exact platform/version.
- [ ] Code Insights reports and annotations reflect the new diff.
- [ ] Merge queue result commit validated if using a queue.

**Review and Completion**

- [ ] Reviewers inspected the new diff.
- [ ] Approvals/requested changes satisfy policy.
- [ ] PR tasks completed.
- [ ] Transactional failures/auto-merge cancellations handled.
- [ ] PR refreshed and latest check states confirmed.
- [ ] Target branch verified after merge.

## 31. Official Atlassian and Git References Consulted

1. [Resolve merge conflicts — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/resolve-merge-conflicts/) — updating destination branch into source, resolving markers, committing, and pushing.
2. [Pull request merge strategies — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/pull-request-merge-strategies-1822591185.html) — conflict behavior, transactional failures, and merge strategies.
3. [Merge a pull request — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/merge-a-pull-request-1822591138.html) — merge checks, auto-merge, and reasons auto-merge is canceled.
4. [Checks for merging pull requests — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/checks-for-merging-pull-requests-776640039.html) — default merge checks, required builds, and Code Insights checks.
5. [View builds information in Bitbucket — Bitbucket Data Center 10.0](https://confluence.atlassian.com/bitbucketserver100/view-builds-information-in-bitbucket-1680279434.html) — build statuses on PRs, commits, and branches.
6. [Check build status in a pull request — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/check-build-status-in-a-pull-request/) — commit build statuses and Cloud merge checklist.
7. [Suggest or require checks before a merge — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — latest-commit builds, resetting approvals/requested changes, and merge enforcement.
8. [Merge check fails when commit build statuses are created via Bitbucket Cloud API](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-pull-request-merge-check-functionality-doesnt-work-for-commit-build-status-updated-through-api/) — multiple status keys on one commit and using stable keys; updated September 26, 2025.
9. [Code Insights — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver/code-insights-966660485.html) — reports, annotations, diffs, and code coverage.
10. [Manage pull requests with merge queues — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/manage-pull-requests-with-merge-queues-1721012227.html) — merge result commits and required builds.
11. [Manage pull requests with merge queues — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/manage-pull-requests-with-merge-queues/) — queue ordering, build results, and handling ejected PRs.
12. [Git merge documentation](https://git-scm.com/docs/git-merge) — merge, continue, and abort.
13. [Git rebase documentation](https://git-scm.com/docs/git-rebase) — rebase, continue, abort, and replaying commits.
14. [Git push documentation](https://git-scm.com/docs/git-push) — push and force-with-lease.
15. [Code Insights — Bitbucket Server 5.0 (legacy documentation)](https://confluence.atlassian.com/bitbucketserver050/code-insights-964970397.html) — describes possibly obsolete annotation warnings when both branches modify a file.

*Version note:* Behavior of merge checks, approvals, auto-merge, Code Insights, and merge queues may vary by Bitbucket Data Center version, Cloud plan, CI plugin, and repository settings. Git examples use remote `origin`, source `feature/payment-timeout`, and target `main`; adapt to your actual repository. Before force-pushing or altering branch policies, confirm with the branch owner and team workflow. Never mark a build green unless CI has actually run and passed on the commit to be merged.
