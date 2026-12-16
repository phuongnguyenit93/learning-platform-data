# Branch Renames, Force Pushes, and Superseded Runs

During development, teams may need to rename a feature branch, rebase commit history, or force-push to update the source branch of a pull request (PR). These actions change the ref name or commit identifiers tracked by CI. If pipelines, status checks, and artifacts are not linked properly, dashboards may display results from an old commit as if they were current, PRs can stall in pending states, or a superseded run may be mistaken for a passing verdict.

Therefore, branch management must account for both Git and the quality inspection system. A branch name is a mutable ref; a commit SHA identifies specific contents; every CI run must attach to the exact ref and SHA. Branch renames require updating name-dependent policies. Force pushes must protect teammates' work. Whenever a new commit arrives, prior run outcomes must be marked outdated or superseded and never used to approve the new version.

## Three concepts to distinguish

| Concept | What changes | Impact on CI/PR |
|---|---|---|
| **Branch rename** | Ref name changes; commit contents may remain unchanged. | Triggers, branch filters, PR source branch, and branch protections may need updating. |
| **Force push** | Remote ref updates to a rewritten history; one or more old commits may disappear from the branch. | Head SHA may change; CI must re-run and results tied to old SHAs become stale. |
| **Superseded run** | An older CI run no longer represents the latest PR/branch version. | Old statuses or artifacts must not evaluate the new commit. |

Renaming a branch does not necessarily alter commit SHAs. Force-pushing does not necessarily change the branch name yet can rewrite the entire commit chain the branch points to. A superseded run can happen upon pushing a new commit, force-pushing, rebasing, updating the target branch, or when the system cancels an older run in favor of a newer one.

## Renaming a branch in Git

In Git, a branch is a reference to a commit. Renaming a branch locally only alters the ref name inside the current repository; it does not automatically rename the remote branch or update source hosting settings.

### Renaming a local branch

If currently checked out on the branch to rename:

```bash
git branch -m new-name
```

If on another branch, specify both old and new names:

```bash
git branch -m old-name new-name
```

The `-m` flag renames the local branch. If `new-name` already exists, Git refuses to prevent accidental overwrites. Avoid force-overwriting branch names without first checking the target branch.

### Pushing the new name to remote

After renaming locally, push the new branch and configure upstream tracking:

```bash
git push -u origin new-name
```

At this point, the remote temporarily holds both `old-name` and `new-name`. Delete the old branch only after confirming the new branch exists, the PR has switched to the new branch or been recreated per platform rules, and jobs/policies are updated:

```bash
git push origin --delete old-name
```

Do not delete the old branch immediately if a PR is open or another team still depends on it. For shared branches, announce ahead of time and coordinate the cutover window.

### Updating other clones

After the remote rename, other users can refresh ref metadata:

```bash
git fetch origin --prune
git branch -m old-name new-name
git branch --set-upstream-to=origin/new-name new-name
```

These commands assume the user has local branch `old-name` and remote already has `origin/new-name`. If the local branch does not exist or is already renamed, run only the applicable steps. `git fetch --prune` cleans up nonexistent remote-tracking refs; it does not delete local branches.

## Safe branch rename sequence

Before renaming, check open PRs, collaborators on the branch, workflow triggers, and repository policies. A standard sequence:

1. **Notify and scope:** note the old branch, new name, related PRs, and active consumers.
2. **Inspect current state:** verify remote, head commit, working tree, and upstream.
3. **Rename locally:** run `git branch -m` and confirm the new branch points to the exact commit.
4. **Push new branch:** run `git push -u` to create the remote ref and upstream tracking.
5. **Update PR:** check whether the platform updates the head branch automatically or requires editing/recreating the PR.
6. **Update policies and automation:** update branch filters, protection/rulesets, release rules, deployment conditions, and scheduled scans.
7. **Verify CI:** confirm workflows run on the new name and status checks tie to the exact PR/head SHA.
8. **Verify reviewers and owners:** check CODEOWNERS, approvals, merge queue, and owners.
9. **Delete old remote branch:** only after references are migrated and no consumers need the old name.
10. **Notify completion:** guide collaborators to fetch/prune and update upstream.

Do not delete the old branch before PRs, workflows, and collaborators have transitioned. During a brief overlap window, both names may coexist; prevent independent commits from diverging across the two branches.

## Open PRs during a branch rename

How a PR behaves when its head branch is renamed depends on the hosting platform and CI integrations. Some services auto-update the PR; external integrations, webhooks, or review tools may still retain the old name. Therefore, directly inspect after renaming:

- Is the PR still open and pointing to the right repository, source branch, and target branch?
- Does the diff still match intended changes?
- Were reviewers, approvals, conversations, and ticket links preserved?
- Do required status checks appear for the current head SHA?
- Do merge queues or target-branch update rules still operate?
- Do release-note, preview-environment, or deployment automations recognize the new name?

If the platform lacks automatic migration, the team may need to open a new PR and link the old PR to preserve review history. Never assume renaming locally or pushing the new branch automatically migrated the PR.

### Configurations commonly dependent on branch names

Search and update the following configs if they reference the old name or matching patterns:

- CI triggers and branch filters.
- Branch protections, rulesets, and required status checks.
- Merge queue rules and branch freshness conditions.
- Release branch patterns, tag/release automation, and versioning scripts.
- Deployment environments, preview environments, and publish conditions.
- Scheduled scans targeting specific branches.
- Dashboards, badges, webhooks, bots, and external review tools.
- Local scripts, onboarding docs, and ticket links.

Configs using generic patterns like `feature/*` may not need edits. Inspect exact hardcoded references to the old name. For branch protection policies, verify the new name truly falls within the protected pattern.

## How force-pushing changes branch history

Force-pushing updates a remote ref regardless of whether the new history is a fast-forward from the old ref. It is commonly used after rebasing, squashing, or amending commits on a feature branch. Because old commits are replaced with new commits, SHAs change even when final file contents match.

For example, before rebasing, branch history is:

```text
A---B---C  origin/feature/payment
```

After rebasing onto an updated target branch, history becomes:

```text
A---D---E  feature/payment
```

Commits `B` and `C` were replaced by `D` and `E`. Even if code changes are equivalent, SHAs differ because commits embed parent hashes, metadata, and tree state. CI must treat `E` as a new head and run corresponding checks.

### Prefer `--force-with-lease`

When performing a non-fast-forward update on a feature branch, prefer:

```bash
git push --force-with-lease origin feature/payment
```

`--force-with-lease` requires the remote ref to match what local expects, preventing accidental overwrites of teammates' pushes unseen locally. If the remote changed unexpectedly, the push is rejected so the user fetches and inspects first.

For workflows demanding strict verification of the expected SHA, pass the ref and expected object ID explicitly:

```bash
git push --force-with-lease=refs/heads/feature/payment:<expected-remote-sha> origin HEAD:refs/heads/feature/payment
```

Replace `<expected-remote-sha>` with the remote branch SHA verified earlier. Explicitly specifying it pins the exact remote state permitted to be replaced. Fetch the SHA from the right remote at the right time; never use an arbitrary stale value.

Avoid habitual `git push --force`. It can wipe out commits pushed by others when collaborators share a branch. If a lease push is rejected, do not immediately switch to `--force`; fetch, inspect new commits, and coordinate with collaborators on the branch.

## When should you avoid force-pushing?

Do not force-push shared or published branches such as `main`, `develop`, or release branches unless governed by an exceptional administrative procedure with explicit approval. Rewriting history on main branches strands commits that other clones rely on, causes divergence, breaks audit trails, and disrupts CI/release traceability.

On a single-owner feature branch, force-pushing after a rebase is generally acceptable when agreed upon by team workflow. On shared feature branches, notify and confirm all contributors are synchronized. To fix content already merged into main, prefer follow-up fix commits or controlled reverts instead of rewriting published history.

Branch protection usually blocks force pushes. Do not disable protection merely for personal convenience. If a legitimate need arises, use audited exception permissions and restore policy immediately afterward per governance rules.

## Impact of force-pushing on PRs and CI

After a force push, the PR typically stays pointed at the same branch name while its head SHA changes. The PR system may update the diff, invalidate approvals, or require re-review per policy. CI receives a branch/PR update event and can trigger a new pipeline.

Impacts to inspect:

- **New head SHA:** builds, tests, scanners, and Quality Gate results from the old SHA do not verify the new SHA.
- **Changed diff:** rebasing can alter displayed commits or how the platform calculates the merge base.
- **Stale reviews:** approvals or review threads may require re-confirmation if contents shifted materially.
- **Status checks:** old statuses stay bound to the old SHA; checks for the new SHA must be created and finish.
- **Coverage/test artifacts:** reports must be produced from the new snapshot's source and tests.
- **Security scans:** outcomes must align with the new commit and dependency state.
- **Merge queue:** the PR may be dequeued or require re-verification after head changes.

Never use green statuses from before a rebase to approve a post-rebase commit. Even if final contents are identical, confirm with a run bound to the new SHA per repository policy.

## What is a superseded run?

A CI run is superseded when a newer version of the same branch/PR becomes the subject needing evaluation. For example:

- A developer pushes commit `C2` while the pipeline for `C1` is still running.
- Force-pushing after a rebase produces a new head SHA.
- A PR updates after the target branch advances.
- A merge queue generates a new trial ref after queue order shifts.
- An operator launches a new pipeline with updated configuration or snapshot.

The system may let the old run finish or cancel it to save compute. Either way, the old run's status must show it is no longer the authoritative result for the current head.

Common labels include `cancelled`, `superseded`, `outdated`, or `stale`; exact terms depend on the platform. None equate to `passed`. A superseded run offers no verdict on the new commit's quality.

## Managing concurrency and canceling obsolete runs

CI can use concurrency groups to permit only one active pipeline per PR or branch. When a new run starts, the platform can cancel the prior run. This cuts costs during rapid sequential pushes.

Conceptual pseudocode example:

```yaml
# Platform-neutral pseudocode.
concurrency:
  group: quality-pr-<pull-request-id>
  cancel-in-progress: true
```

This snippet illustrates grouping runs by PR and canceling in-flight runs on newer events. Syntax, group scope, and cancellation order vary by CI provider. Never share one concurrency group across PRs, main branch, and scheduled scans if cross-cancellation could abort essential scans.

When designing cancellation:

- Key groups by PR ID or appropriate branch/ref, not just generic job names.
- Separate concurrency groups for PRs, main branch, releases, and scheduled scans.
- Ensure the newest run cannot be canceled by a delayed older event.
- Retain logs of canceled runs for diagnostics.
- Clean temporary artifacts while keeping required evidence per retention policy.
- Status aggregators must recognize cancellation and never convert it to success.

Canceling obsolete runs optimizes resources, not verification proof. If an older run emitted a status check or comment prior to cancellation, prevent that data from misleading reviewers about the current head.

## Avoiding race conditions when publishing results

A hazardous race occurs when an old run finishes after a newer run. For example:

1. Run `R1` starts on SHA `C1`.
2. Developer pushes SHA `C2`; run `R2` starts.
3. `R2` finishes and the Quality Gate passes.
4. `R1` finishes afterward and sends a stale status or comment.

If the system posts statuses solely by check name without verifying commits, `R1`'s output can confuse the PR UI or overwrite the aggregate state. Bind every result to commit SHA and run ID. Before publishing a PR-level aggregate status, check whether the current head SHA still matches the analyzed SHA. If not, mark the run stale/superseded and do not update the new head's status.

Key principles:

- Store `repository`, `PR ID`, `head SHA`, `base SHA`, `run ID`, and timestamps.
- Publish status checks onto the exact SHA CI checked out.
- Never reuse old-SHA results for a new SHA simply because branch names match.
- Artifacts must include paths or metadata separating runs and commits.
- Comment bots must state the analyzed commit and avoid posting stale conclusions as current verdicts.
- When a run is superseded, mark old statuses stale/cancelled where platform-supported.

## Managing artifacts and reports per run

Coverage reports, test results, scanner reports, and logs must belong to a specific run. If multiple runs write to one path like `reports/coverage.xml`, a newer run can overwrite an older run's report or the scanner can read the wrong artifact.

Store metadata such as:

| Field | Purpose |
|---|---|
| Run ID | Distinguishes runs within the same PR/branch. |
| Source/head SHA | Identifies the inspected code content. |
| Base SHA/target branch | Identifies diff scope and PR baseline. |
| Trigger/event | Reveals whether the run came from push, PR update, merge queue, or schedule. |
| Tool/config version | Reproduces scanner, profile, and parameters. |
| Artifact name/path | Prevents overwrites and retrieves the exact report. |
| Run status | Distinguishes pass, fail, cancelled, and superseded. |

When a run is canceled mid-flight, artifacts can be incomplete. Never import a partial report or one built from another commit. Scanners must fail or flag missing data per policy rather than silently reading stale artifacts.

## Combining branch renames and force pushes

A rebase workflow may accompany a branch rename, such as renaming `feature/old-refund` to `feature/refund-policy` and rebasing onto the latest `main`. Separate the operations and verify each step:

1. Rename locally and push the new remote name.
2. Update the PR or recreate it per platform behavior.
3. Update branch filters, policies, and automation.
4. Fetch the latest target branch and rebase locally.
5. Inspect diff, commit list, and tests before force-pushing.
6. Use `--force-with-lease` to update the agreed remote branch.
7. Confirm the new PR head SHA and re-running of required checks.
8. Delete the old branch ref once no references depend on it.

Doing everything at once without checking intermediate states makes it hard to tell whether a PR or CI failure stems from the rename, rebase, or trigger config. Separating steps eases rollback and investigation.

## Example: old run canceled after force push

PR `#248` is running CI on head SHA `a83f10c`. The pipeline runs unit tests, generates coverage, and scans code. The developer realizes commit history needs rebasing onto `main`, then force-pushes with `--force-with-lease`. The PR's new head is `d41b6e2`.

The platform emits a PR update event and starts a new run. The old run is canceled by concurrency policy. The system should display:

| Run | Head SHA | Status | Eligible to approve current head? |
|---|---|---|---|
| `R-248-1` | `a83f10c` | Cancelled/Superseded | No. Kept as history only. |
| `R-248-2` | `d41b6e2` | Running then Passed | Yes, once all required checks complete. |

The coverage report from `R-248-1` must not be used for `d41b6e2`. A green status check on the old SHA does not prove the new SHA passes. Once `R-248-2` finishes, the bot updates the PR with the new commit's results and links the corresponding report.

If `R-248-1` finishes late and tries to post a comment, the bot must recognize the current head is no longer `a83f10c`, mark the old result stale, and leave the new SHA's aggregate status untouched.

## Procedure when a PR stalls after rename or force push

When a PR fails to receive status checks or keeps showing old results, check in order:

1. **Confirm head:** read the current source branch name and head SHA from the PR.
2. **Confirm remote:** verify the remote branch exists in the right repository with the right upstream.
3. **Inspect triggers:** does the workflow trigger for the new branch name or force-push/PR synchronize events?
4. **Inspect latest run:** which run ties to the current head SHA; were old runs cancelled/superseded?
5. **Inspect required checks:** do names/contexts match repository policy; was an aggregate check emitted?
6. **Inspect artifacts:** do test/coverage/scanner reports belong to the exact run and SHA?
7. **Inspect branch freshness:** did the target branch advance and require an update/merge queue re-run?
8. **Inspect reviews:** did approvals turn stale or require fresh Code Owner review?
9. **Controlled rerun:** if data or triggers failed, launch the appropriate workflow on the exact SHA and log the reason.

Do not immediately delete and recreate the PR when status checks stall. First pinpoint which branch, SHA, run ID, and check are missing. Recreating the PR can lose review history or duplicate finding records.

## Safety policies for shared branches

For `main`, `develop`, and release branches, teams should:

- Block force pushes via branch protection/rulesets.
- Require PRs and reviews scaled to risk.
- Use merge queues or target-freshness rules where suitable.
- Ensure CI verifies the exact commit to be integrated.
- Restrict bypass rights and maintain audit logs.
- Establish a recovery procedure if a ref changes unexpectedly.

If a shared branch is force-pushed outside policy, halt further writes, identify before/after SHAs and the actor, notify the repository owner, and restore the ref deliberately. Never blindly force-push an old SHA back without accounting for valid commits added in between.

## Monitoring branch and run health

These metrics surface issues in branch and CI management:

- Count of force pushes on feature branches and protected branches.
- Count of branch renames missing updates to branch filters or policies.
- Percentage of PRs with required checks bound to the exact head SHA.
- Count of cancelled/superseded runs and runner compute saved.
- Incidents of old runs publishing statuses or comments after head changed.
- Rate of missing, SHA-mismatched, or overwritten reports across runs.
- Latency from force push until latest checks finish.
- Count of PRs stalled due to check-name, branch-filter, or merge-queue mismatches.
- Count of branch protection bypasses and post-merge audit outcomes.

Do not aim to reduce force pushes by banning all history rewriting on feature branches if the team uses a clean rebase workflow. The goal is preventing lost work, preserving audit trails, and guaranteeing CI results always match the snapshot under review.

## Checklist for branch renames, force pushes, and superseded runs

- [ ] Local, remote, repository, and related PRs are identified.
- [ ] Local rename and new branch push occur before deleting the old remote branch.
- [ ] PR, reviewers, target branch, and issue links still point accurately post-rename.
- [ ] Branch filters, protections/rulesets, release, and scheduled workflows are updated.
- [ ] Other contributors synchronized remote-tracking branches and upstream.
- [ ] Force pushes occur only on branches permitted to rewrite history.
- [ ] Remote changes were fetched and inspected before force-pushing.
- [ ] `--force-with-lease` or explicit expected SHA is used instead of blind force push.
- [ ] No force push occurs on shared/protected branches without explicit approval.
- [ ] New runs tie to the new head SHA and exact base SHA/target branch.
- [ ] Old runs are marked cancelled/superseded/stale and never treated as passing for the new head.
- [ ] Artifacts and reports carry run ID/SHA, avoiding overwrites or misapplied reuse.
- [ ] Bots/status publishers verify head SHA before updating aggregate outcomes.
- [ ] Required checks, approvals, and merge queues are re-verified before merging.

Branch renames, force pushes, and canceling obsolete runs all shift the link between PRs, commits, and CI results. Manage remote refs sequentially, use `--force-with-lease` to guard against overwriting unseen updates, and bind every status/artifact to its exact SHA and run ID. When a run is superseded, keep it as history and exclude it from decisions on the current head. Consequently, PRs merge solely on checks from the exact code version entering the target branch.
