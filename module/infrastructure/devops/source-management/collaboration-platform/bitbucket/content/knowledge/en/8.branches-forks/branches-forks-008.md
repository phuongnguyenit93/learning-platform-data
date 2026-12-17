# Managing Unmerged Branches and Cleaning Up Merged Branches

> **Module:** `COLLABORATION_BITBUCKET` — learning collaborative development on Bitbucket through workspaces, Git repositories, permissions, branches, pull requests, and code reviews; combining merge checks, Bitbucket Pipelines, webhooks, runners, and security to manage code changes and team releases.  
> **Chapter:** Branches and Forks  
> **Scope:** Bitbucket **Cloud** and Git CLI. This lesson focuses on feature branches, bugfix branches, and safe branch cleanup; UI menus, policies, and automation capabilities may vary by service plan, permissions, and product version.

## Learning Objectives

After this lesson, you can:

1. Distinguish **active development branches**, **unmerged branches**, **open pull requests**, **merged branches**, and **stale/unused branches**.
2. Inventory branches on Bitbucket and on your personal machine, identifying owners, PRs, unintegrated changes, and deletion risks.
3. Decide whether to **continue, sync, hand over, close the PR, or delete a branch** based on actual state.
4. Clean up source branches after merging via the Bitbucket UI or Git, while cleanly removing local branches and remote-tracking refs.
5. Explain the limitations of `git branch --merged` under **squash**, **rebase**, or **cherry-pick** merge strategies.
6. Establish team policies protecting critical branches and keeping repositories tidy without losing work.

## 1. Why Manage the Branch Lifecycle?

In a team repository, a ticket might create `feature/COM-142-payment-timeout`, a bugfix creates `fix/COM-155-order-status`, and an experiment creates `experiment/new-checkout-cache`. Once changes finish, branches can linger on Bitbucket and across multiple laptops.

Keeping too many unnecessary branches causes three problems:

- **Harder to find genuinely active work:** branch lists and remote-tracking refs get cluttered by closed branches.
- **Easy to accidentally reuse stale code:** teammates may check out an old branch and build on an obsolete baseline.
- **Unclear accountability:** it becomes unclear whether a branch was reviewed, merged, holds unreleased edits, or was abandoned.

Yet **deleting branches too early** is also dangerous: a branch is a reference to commits; deleting the last reference to unintegrated commits can make work unrecoverable once Git garbage-collects unreferenced objects. Therefore, every branch needs **status, an owner, and an evidence-backed lifecycle decision**.

```mermaid
flowchart TD
    A["Create branch from main"] --> B["In development"]
    B --> C["Push and open pull request"]
    C --> D["Review + CI + merge checks"]
    D --> E{"Outcome?"}
    E -- "Changes requested" --> F["Add commits / sync with main"]
    F --> D
    E -- "Approved" --> G["Merge into destination branch"]
    E -- "No longer needed" --> H["Decline PR / decide to drop work"]
    G --> I["Verify content integrated"]
    I --> J["Delete source branch on remote"]
    J --> K["Clean up local and remote-tracking"]
    H --> L{"Unintegrated commits to keep?"}
    L -- "Yes" --> M["Hand over / preserve approved changes"]
    L -- "No" --> N["Approve deleting abandoned branch"]
    M --> N
    N --> K
```

**A Git branch, a pull request, and a deployment are three distinct entities.** Deleting a source branch after merging does not delete the pull request from Bitbucket history and is not a rollback operation. Merging does not automatically mean deployed to staging/production.

## 2. States to Distinguish

| Scenario | Signals | Typical decision |
| --- | --- | --- |
| **In progress, no PR yet** | Remote branch has recent commits, ticket assigned, PR not yet opened | Keep branch; encourage updating ticket/PR when ready |
| **Open and active PR** | PR `OPEN`, review/CI progressing | Keep branch, address review feedback and conflicts |
| **Open PR sitting stale** | No updates over a team-defined period | Contact owner and decide to resume, reassign, or close |
| **Branch behind `main`** | Destination has new commits, potential conflicts | Update branch per merge/rebase policy and re-test |
| **PR merged** | PR `MERGED`, commits/patches in destination | Confirm branch is no longer used, then clean up source |
| **PR declined (`DECLINED`)** | Change rejected or replaced by another solution | Check if any commits remain needed, record reason, consider cleanup |
| **Branch without PR, unclear owner** | Unclear ticket, no updates, old name | Inventory and contact owner before deciding |
| **Protected / release branch** | `main`, `develop`, `release/*`, or `hotfix/*` actively serving workflow | Follow dedicated lifecycle policy; exclude from bulk cleanup |
| **Branch in a fork** | PR source belongs to a contributor's fork repository | Fork owner manages source; check permission and deletion location differences |

**"Unmerged" does not mean "valueless."** An unmerged branch may hold useful experiments, a hotfix awaiting release, or work needing a new owner. Nor should you judge solely by the last commit date that a branch is abandoned: pending reviews, external dependencies, or release gates can pause a branch.

### Three Distinct Checks

1. **PR state on Bitbucket:** `OPEN`, `MERGED`, or `DECLINED` shows the review outcome of that PR.
2. **Commit ancestry in Git:** are the branch's commits reachable in the destination branch's history? Git commands help evaluate this, with caveats.
3. **Actual content present on destination:** sometimes changes were integrated via squash, rebase, or cherry-pick, giving different commit SHAs.

Never rely on a single check alone as the condition to delete every kind of branch.

## 3. Inventorying Branches on Bitbucket Cloud

In the Bitbucket UI:

1. Open the **repository** under the right workspace/project.
2. Go to **Branches** to view the branch list, commit info, and branch actions; use filters/search when available.
3. Check **Pull requests**: cross-reference open, merged, and declined PRs; inspect **source repository/branch**, **destination**, author, reviewers, discussions, and builds.
4. For branches under investigation, open **Commits**/**Diff** or the **Compare** view when provided by the UI.
5. Check linked tickets and confirm the owner before editing or deleting.

Bitbucket Cloud provides guidance on **Manage unmerged branches** describing tracking feature branches and comparing branches. However, UI labels like **active/merged** may rely on how many commits a branch is **ahead** of the default branch; it is not an official work-status system. A squash-merged branch can still look "ahead" by SHA, while a branch created from an already-merged branch might look merged despite having no PR of its own. Always cross-check PRs and actual changes.

**Recommended inventory template:**

| Branch | Owner | PR/ticket | Last commit | Difference vs. `main` | Action | Confirmed by |
| --- | --- | --- | --- | --- | --- | --- |
| `feature/COM-142-payment-timeout` | Developer A | PR #62, OPEN | Recent | Has changes | Complete review | Developer A |
| `fix/COM-155-order-status` | Developer B | PR #59, MERGED | Merged | No further work needed | Delete after verification | Developer B |
| `experiment/new-checkout-cache` | Developer C | No PR | Old | 3 unique commits | Evaluate/hand over before deleting | Tech lead |
| `release/2026-q4` | Release owner | Release | Active | Differs from `main` per process | Keep per release policy | Release owner |

Names, PR numbers, and scenarios in the table are illustrative only.

### Inventorying with Git CLI

After cloning with read access to the repository:

```bash
git fetch origin

# List local branches
git branch -vv

# List fetched remote-tracking refs
git branch -r

# View latest commit referenced by each remote-tracking branch
git for-each-ref --sort=-committerdate \
  --format='%(refname:short) | %(committerdate:short) | %(objectname:short) | %(subject)' \
  refs/remotes/origin
```

**Scope of results:** `refs/remotes/origin/*` are **local remote-tracking references on your machine** as of fetch time. For live Bitbucket state, fetch the right remote and inspect PRs/UI; local data can be stale.

`git for-each-ref` shows **commit dates**, not "last pushed date," "branch creation date," or "last reviewer activity date." If multiple branches point to the same commit, their commit dates match. A branch with an older commit whose PR is actively under review is not necessarily unused.

To inspect differences between a branch and `origin/main`:

```bash
git fetch origin

# Commits present on branch but absent from main history
git log --oneline origin/main..origin/feature/COM-142-payment-timeout

# View changes since common ancestor (useful for PR-style comparison)
git diff --stat origin/main...origin/feature/COM-142-payment-timeout

# Check commit distance from destination
git rev-list --left-right --count \
  origin/main...origin/feature/COM-142-payment-timeout
```

The two counts from `git rev-list --left-right --count` represent commits unique to the left side (`main`) and right side (`feature`) in history. These are **differing commit counts**, not lines of code or importance. Substitute the real branch name for the example name before running.

## 4. Triaging Unmerged Branches: Continue, Sync, Hand Over, or Drop?

Unmerged branches should be decided based on **work value**, **owner**, **risk**, and **PR state**.

### Case A — Branch Still Under Active Development

If the ticket still has an owner and the change is still needed:

- Keep the branch.
- Update the PR description or ticket with remaining work.
- Ask reviewers to check open comments; verify CI on the latest commit.
- If the branch has drifted from `main`, sync in a controlled way (section 5).
- Once all merge conditions pass, merge via PR rather than deleting branches just to tidy the list.

### Case B — PR Exists but Has Been Idle for a Long Time

Do not delete a branch solely because of "age." Contact the author and owner via the ticket/PR to confirm:

1. Does the requirement still exist?
2. Is there a design, security, external dependency, or release schedule blocker?
3. Who will resume it, and when will it be revisited?
4. Are there commits or solutions that should move to another branch?
5. If discontinued, who approves declining the PR and deleting the branch?

Suggested **internal policy**, not a Bitbucket default: after 14 days without updates, a bot or lead nudges the owner; after 30 days with no response, add it to a review queue. Thresholds must fit sprint/release cadence and branch type. Never auto-delete solely by day count.

### Case C — Branch No Longer Needed and PR Declined

If a feature is canceled or superseded by another approach:

1. Document the clear reason in the ticket/PR.
2. Identify which commits are absent from the destination and whether any need moving elsewhere.
3. Agree with the owner on preserving useful content (e.g., approved patches, reference PRs/docs, or a handoff branch) before deleting the ref.
4. Decline the PR if not merging; confirm no active work depends on the source branch.
5. Only then clean up the branch per team permissions and process.

**Note:** A `DECLINED` PR only states the PR was not accepted; it **does not prove** every commit on the branch is safe to discard.

### Case D — Branch with No PR and Unclear Owner

Look up commit authors, ticket keys, discussion docs, and repository owners. A branch might support an experiment whose contributor hasn't opened a PR yet, or serve a temporary environment build. Mark it for review, contact the owner/team lead, and record the decision before deleting.

## 5. Syncing a Branch with Its Target While Preserving Work

When `main` gains new commits and a branch awaits review, two Git approaches are common.

### Method 1 — Merge `origin/main` into the Branch

```bash
git fetch origin
git switch feature/COM-142-payment-timeout
git status

# With a clean working tree, integrate new commits from main
git merge origin/main

# If conflicts occur: edit each file, run tests, then complete merge
git status
git push origin feature/COM-142-payment-timeout
```

Advantage: does not rewrite already-pushed commits on the branch, usually fitting branches shared by multiple contributors. Trade-off: adds a merge commit to branch history. Before merging, ensure a clean working tree and confirm you are on the right branch.

### Method 2 — Rebase onto `origin/main`

```bash
git fetch origin
git switch feature/COM-142-payment-timeout
git status

# Use only when team policy accepts rewriting branch history
git rebase origin/main

# After resolving conflicts, re-run tests
# For an already-pushed branch, new history may need force-with-lease
git push --force-with-lease origin feature/COM-142-payment-timeout
```

Rebasing replays branch commits onto a new base, generating new commit SHAs. **Do this only when you own the branch or every contributor agrees**, because force-pushing can desync others or alter commits under review. Never force-push to `main`, `release/*`, or protected branches. On conflict, follow `git status` and run `git rebase --continue` after resolving; to cancel, use `git rebase --abort`.

In Bitbucket Cloud, the branch view may offer **Sync now**; Atlassian guidance describes choosing the sync strategy. Whether using the UI or Git, always **re-run tests/CI and inspect the PR diff** after changing history or resolving conflicts.

## 6. After a PR Is Merged: Verify First, Then Clean Up

For a PR from `feature/COM-142-payment-timeout` into `main`, a safe cycle is:

1. Confirm the PR on Bitbucket is **MERGED** with the right destination `main`.
2. Verify repository-required merge conditions were satisfied; do not mistake an old build for a build on the latest commit.
3. Check the commit/merge strategy and ensure intended contents exist on the destination branch.
4. Confirm the source branch is not used by another PR, unfinished cherry-pick, or shared work.
5. Confirm it is not a long-lived branch, release branch, hotfix awaiting release, or policy-protected branch.
6. Delete the source branch on Bitbucket if all checks pass; only then clean up local and remote-tracking refs.

**Do not assume PR merge = running in production.** Bitbucket Pipelines may still be building/testing/deploying, staging may fail, or production may require manual approval. Your team's release process determines whether hotfix/release branches stay until release completion.

### Deleting the Source Branch Directly in the Merge Dialog

Bitbucket Cloud supports a **Close source branch / Delete source branch** option when merging a PR whose source and destination are **in the same repository**. This cleans up the remote source branch upon successful merge; it does not delete local branches on laptops.

- Open the PR that passed review and merge checks.
- Select **Merge**, verify merge strategy and destination.
- Check the close/delete source branch option if appropriate.
- Confirm the merge; verify the PR becomes MERGED and the source branch disappears from the remote branch list.

Labels may vary across screens or versions. Do not treat this option as deleting every branch after merge: branch restrictions can block deletion, or the source branch might live in **another fork repository**.

### Enabling Source Branch Cleanup by Default After Merge

Per Atlassian docs, under **Repository settings → Workflow → Branching model** or **Project settings → Workflow → Branching model**, admins can configure **Delete source branch by default**.

- **Off**: the delete-source-branch checkbox is unchecked by default (Atlassian documents Off as default).
- **On**: for **newly created PRs** after enabling, the delete-source-branch checkbox is checked by default.
- The person merging can still toggle the choice during merge when permitted.
- The new setting **does not retroactively update pre-existing PRs**.
- If branch permissions/restrictions prohibit deletion, this default cannot override policy.

Enable by default only when the team uses short-lived branches, protects critical branches adequately, and retains dedicated release branches where needed. Admins must verify settings in the right project/repository.

## 7. Cleaning Up Branches via the Bitbucket UI

For a branch verified eligible for deletion:

1. Open repository → **Branches**.
2. Locate the exact source branch by full name; check linked PRs and the latest commit.
3. Open the branch's **More options (…)** menu.
4. Select **Delete branch**, read the confirmation dialog, verify the exact name, and confirm.

Bitbucket Cloud also offers **Delete multiple** in the Branches list when cleaning up several branches. **Never bulk-select by age or "merged" label without auditing each branch.** Each branch needs an owner, PR state check, unintegrated-commit evaluation, and authorized confirmation.

A branch with an open PR or protected by branch restrictions may disallow deletion. Never loosen permissions/remove restrictions just to "tidy up"; inspect the situation, consult the repository admin, and follow proper process.

### When the Source Is in a Fork

When a PR is opened from a **fork** into an upstream repository, the source branch belongs to the **fork** with different management permissions. The PR source-deletion option does not apply identically to two branches in the same repo. Contributors can clean up branches in **their own fork** after confirming changes landed upstream; maintainers should not assume they can delete remote branches inside a fork.

Distinguish remote names: `origin` on a contributor's machine may point to the fork, while `upstream` points to the original repository. Before any delete command, verify `git remote -v` to avoid deleting a branch in the wrong place.

## 8. Cleaning Up Local Branches and Remote-Tracking Refs with Git

There are **three easily confused names**:

| Example | What is it? | Cleanup command |
| --- | --- | --- |
| `feature/COM-142-payment-timeout` | Local branch on your machine | `git branch -d <branch-name>` |
| `origin/feature/COM-142-payment-timeout` | Remote-tracking reference on your machine | `git fetch --prune origin` after the remote branch was deleted |
| `feature/COM-142-payment-timeout` on Bitbucket | Actual remote branch | Delete via UI or `git push origin --delete <branch-name>` |

**Do not confuse `git fetch --prune` with deleting a remote branch on Bitbucket.** It only removes local remote-tracking references that no longer exist on the remote.

### 8.1. Cleaning Up Local Branches After Merge

```bash
git fetch origin
git switch main
git pull --ff-only origin main

# List local branches whose tip commit is already in origin/main history
git branch --merged origin/main

# Safely delete an audited local branch
git branch -d feature/COM-142-payment-timeout
```

`git branch -d` refuses deletion if Git judges the branch unmerged under its checks; treat that as a **safety guardrail** to inspect, not an error to bypass immediately. Switch off the branch before deleting; branches checked out in another worktree also cannot be deleted normally. Run `git worktree list` to check whether a worktree still uses the branch.

**Never run `git branch -D` in bulk.** `-D` force-deletes a local branch even with unmerged commits. Consider it only in specific cases where you verified the content landed another way or is approved to drop, with proper evidence/recovery paths.

### 8.2. Deleting a Remote Branch with Git

Once the branch owner or an authorized member verified the PR, merge target, and policy:

```bash
# Confirm actual remote to avoid deleting from the wrong fork/upstream
git remote -v
git fetch origin

# Ensure exact branch name without typos
git branch -r

# Run only for the exact branch approved for deletion
git push origin --delete feature/COM-142-payment-timeout
```

This **deletes the branch on the Bitbucket remote**. It can be blocked by Write permissions or branch restrictions; if so, stop and check policy. Never run this on `main`, `develop`, `release/*`, or shared branches owned by others without proper approval.

### 8.3. Cleaning Up Gone Remote Branch References

After the branch on Bitbucket is deleted (via UI, PR merge, or Git command):

```bash
# Sync info and remove obsolete remote-tracking refs
git fetch --prune origin

# Verify again
git branch -r
git branch -vv
```

`git fetch --prune origin` does not delete local branches you created; to remove local branches, run `git branch -d` after inspecting. If multiple teammates share clones of the repo, each person prunes remote-tracking refs on their own machine.

### 8.4. Why `--merged` Can Mislead

`git branch --merged origin/main` relies on **commit ancestry**. It accurately answers "is the branch's tip commit an ancestor of `origin/main`?", yet **does not always answer** "has the branch's content been integrated into `main`?"

- **Regular merge commit:** source commits remain in destination history; Git detects ancestry easily.
- **Fast-forward merge:** destination points to the source commit; ancestry reflects integration.
- **Squash merge:** multiple commits collapse into **a new commit**, so source commits are not necessarily ancestors of destination. `--merged` may omit the branch even though its changes are in `main`.
- **Rebase merge:** commit SHAs change, and the old branch no longer shares tip ancestry.
- **Cherry-pick:** the patch applies onto a new commit; ancestry checks do not detect content equivalence.

Therefore, when `git branch -d` refuses a branch whose PR was squash-merged, **do not reflexively run `-D`**. Verify the `MERGED` PR, post-merge diff/commit, ownership, and confirmation that the branch is unneeded before removing via an appropriate mechanism. For release/hotfix changes, keep branches per release workflow until eligible.

## 9. Establishing a Team Branch Cleanup Policy

A clear policy prevents debates or hasty decisions as the branch list grows.

### Recommended Lifecycle Convention

| Work state | Responsible role | Review cadence | Action |
| --- | --- | --- | --- |
| In development | Branch author | Every sprint/update cycle | Push changes, update ticket, open PR |
| PR in review | Author + reviewers | Per team review SLA | Address comments, check CI, merge checks |
| Blocked | Ticket owner | Whenever blocker changes | Record reason and resume condition |
| Inactive | Owner + tech lead | Review after team threshold | Resume, reassign, decline, or archive |
| PR merged | Author / merge owner | After confirming merge and release policy | Clean up remote source and local |
| No longer needed | Owner + approver | Per ticket decision | Inspect unmerged commits before deleting |
| Protected / release branch | Release owner | Per release cycle | Maintain and protect under dedicated policy |

Suggested thresholds are **internal recommendations only**: nudge the owner after 14 days of inactivity, escalate to a review session after 30 days. These are not Bitbucket defaults or auto-delete mandates.

### Branch Restrictions and Merge Checks

Admins should use **Branch restrictions** to limit push/merge/delete actions on critical branches, protecting `main`, `develop`, and `release/*` as your team operates. When configuring **Allow deleting this branch**, scope rules accurately to the right branches and groups.

Merge checks should reflect team review/testing standards, such as approvals and passing builds before merging. Whether Bitbucket Cloud **strictly blocks** certain merge checks depends on the feature plan; verify actual enforcement. Branch cleanup must never be used to bypass PR reviews, CI, or merge restrictions.

### Who Is Authorized to Clean Up?

- **Developer/author:** proposes deleting their own branch after merging, verifying no active work remains.
- **Reviewer/tech lead:** confirms the state of abandoned or hard-to-evaluate handoff branches.
- **Repo admin:** administers branch restrictions, default source deletion settings, and legitimate blocked cases.
- **Release owner:** governs hotfix/release branches still supporting deployments.
- **Automation:** sends reminders, builds audit lists, or performs cleanup only with sufficient evidence and permitted policy.

Automation can query Bitbucket REST APIs and webhooks to collect PR state and branch metadata, starting in **report-only mode**. Never run a script executing delete commands solely based on the last commit date.

## 10. Common Accidental-Deletion Scenarios

### 10.1. Branch Was Squash-Merged Yet `git branch -d` Says Unmerged

**Cause:** Git sees the old tip commit is absent from `main` history, even though the patch was combined into a new commit. **Action:** verify the `MERGED` PR and current destination content; record the merge strategy and check whether new commits arrived after merging. Delete only after the owner confirms no unique changes remain.

### 10.2. Unmerged Branch Appears Under "Merged" in Bitbucket

**Possible cause:** categorization based on commits ahead of the default branch rather than PR state alone. **Action:** inspect PR history, `git log`, diffs, and tickets. Never delete based solely on a branch category label.

### 10.3. Open PR Loses Its Source Branch

The PR may lose the ability to continue review/merging under normal flow. **Action:** halt cleanup, check for local branches or commit references, and contact the owner to restore an authorized branch if needed. Never recreate a branch from a random commit without verifying patches.

### 10.4. Branch Deleted on Bitbucket Yet `origin/feature/...` Still Appears Locally

This is a **stale remote-tracking reference**. After confirming the real remote branch is gone, run `git fetch --prune origin`. This does not delete any active remote branches.

### 10.5. Delete Branch Button Is Disabled

This can happen because branch restrictions forbid deletion, an active PR exists, or your account lacks required permission. **Action:** check **Repository settings → Branch restrictions**, Write permissions for users/groups, and deletion conditions. Never weaken protections just to delete a branch.

### 10.6. Confusing a Fork Branch with `upstream`

`origin` on a contributor's machine may be the fork, while `upstream` is the original repository. **Action:** read `git remote -v` and verify the PR source repository. Delete branches only on remotes you own and have verified.

### 10.7. Cleaning Up a Branch Used for Deployment

Some organizations anchor release pipelines or ops tooling to `release/*` or `hotfix/*`. **Action:** verify the release lifecycle, artifacts, deployments, rollbacks, and owner; clean up only under dedicated release policy.

### 10.8. Deleting a Branch with Unmerged Commits

Deleting a remote branch can discard a crucial ref. **Action:** before deleting, verify unmerged commits, owner agreement, and where kept changes live. Never assume server reflogs will always recover it. For unmerged branches approved for abandonment, document the decision and notify the team first.

## 11. Sample Workflow: From Merged PR to Tidy Repository

**Context:** Team Commerce merged PR #62 from `feature/COM-142-payment-timeout` into `main`. The repository runs CI on pull requests and a post-merge pipeline.

### In Bitbucket

1. Open PR #62; confirm status **MERGED**, accurate source/destination, and closed critical discussions.
2. Verify commit/merge strategy; confirm no other work uses that source branch.
3. If the team used **Close source branch** during merge, verify the source vanished from remote.
4. If the source remains, an authorized user opens **Branches → menu (…) → Delete branch** once permitted.
5. Record cleanup in the ticket or audit sheet if team policy requires.

### On the Developer's Machine

```bash
git remote -v
git fetch --prune origin
git switch main
git pull --ff-only origin main

# Check whether local branch still exists
git branch -vv

# If local branch is merged by ancestry
git branch --merged origin/main

# Delete only after verifying task status and merge strategy
git branch -d feature/COM-142-payment-timeout

# Confirm deleted remote tracking ref is gone
git branch -r
git status
```

If the branch was squash-merged, `git branch -d` may refuse. Treat that as a cue to **re-verify** per section 8.4, not to immediately run `git branch -D`. `git pull --ff-only` can fail if local `main` was edited away from remote; inspect history and resolve instead of resetting or forcing ahead.

### Completion Evidence

| Evidence | Meaning |
| --- | --- |
| PR #62 status is MERGED | Review and integration occurred |
| Merged commit/patch exists on `main` | Intended content reached destination |
| Source branch gone from Bitbucket Branches | Remote branch cleaned up |
| `git fetch --prune` and `git branch -r` | Local remote-tracking refs synced |
| Local branch deleted once eligible | Personal machine free of obsolete branch |
| Ticket/release updated when needed | Work and deployment remain traceable |

## 12. Practice Exercise and Self-Check

**Requirement:** Perform in an authorized **test repository** where you can manage branches; never clean up real team branches without approval. Create at least three illustrative branches:

- `feature/TRAIN-101-readme`: open PR, review, and merge into `main`.
- `experiment/TRAIN-102-cache`: holds unmerged commits; owner decides to keep for research.
- `fix/TRAIN-103-typo`: standalone experiment; owner decides to discontinue and documents why.

Execute:

1. Build an inventory table with branch, owner, PR state, commits ahead/behind, and decision.
2. For `TRAIN-101`, select delete source branch in the Merge dialog or delete via UI once PR is MERGED; note the merge strategy.
3. Run `git fetch --prune origin` to refresh remote-tracking refs; run `git branch -d` on the local branch when conditions allow.
4. For `TRAIN-102`, **do not delete** because unintegrated commits are needed for research; document future cleanup criteria.
5. For `TRAIN-103`, verify commits are no longer needed, document the stop reason, and check permissions before deleting the unmerged branch.
6. Explain why squash merging can prevent `--merged` from recognizing integrated content.
7. Propose a team cleanup policy covering owners, protected branch list, and handling inactive PRs.

### Passing Criteria

- Accurately distinguishes remote branch, local branch, and remote-tracking ref.
- Provides PR state and unmerged-change evidence for each decision.
- Cleans up merged branches without deleting active or protected branches.
- Knows `git branch -d` is safer than `-D` and understands squash/rebase limitations.
- Knows how to configure default source branch deletion and its limits.
- Enforces notifying owners before deleting unmerged branches.

### Self-Check Questions

1. Why doesn't 30 days of inactivity automatically mean a branch can be deleted?
2. After a PR is squash-merged, why might `git branch --merged origin/main` omit the source branch?
3. Does `git fetch --prune origin` delete real branches on Bitbucket?
4. Which operation deletes a local branch, and which deletes a remote branch?
5. Why verify `git remote -v` before running `git push origin --delete`?
6. Why does managing a source branch in a fork differ from a branch in the same repository?
7. When does Bitbucket forbid deleting a branch even after a PR has merged?
8. Does deleting the source branch after merge mean the version deployed cleanly to production?
9. When a PR is declined, what questions must be answered before deleting the source branch?
10. At which steps should developer, tech lead, repo admin, and release owner participate in cleanup?

## 13. Official References

- [Atlassian — Manage unmerged branches](https://support.atlassian.com/bitbucket-cloud/docs/manage-unmerged-branches/): tracking feature branches, comparing branches, and deleting unmerged branches.
- [Atlassian — Branch a repository](https://support.atlassian.com/bitbucket-cloud/docs/branch-a-repository/): working with branches, deleting branches, default source cleanup, and bulk deletion.
- [Atlassian — Configure a project's branching model](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branching-model/): project-level **Delete source branch by default** and scope limits.
- [Atlassian — Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/): merge strategies, closing source branches, and reverting PRs.
- [Atlassian — Create a pull request for review](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/): source/destination, review, and branch closing options.
- [Atlassian — Delete button disabled for a branch](https://support.atlassian.com/bitbucket-cloud/kb/the-delete-button-is-disabled-and-unable-to-delete-the-branch-from-the-repository/): branch restrictions and active PRs.
- [Atlassian — Non-merged branches appear in merged category](https://support.atlassian.com/bitbucket-cloud/kb/non-merged-branches-appear-in-the-merged-category/): branch categorization limits based on ahead count vs. default branch.
- [Git Documentation — git-branch](https://git-scm.com/docs/git-branch): listing, checking merged status, and deleting local branches.
- [Git Documentation — git-fetch](https://git-scm.com/docs/git-fetch): updating remote-tracking refs and `--prune`.
- [Git Documentation — git-push](https://git-scm.com/docs/git-push): deleting remote refs with `--delete`.

> **Remember:** Confirm work status and integrated content **before** deleting. Use Bitbucket PRs and branch policies to decide, Git to verify commits and clean up locally; never use the last commit date or `--merged` output as the sole basis for deleting a branch.
