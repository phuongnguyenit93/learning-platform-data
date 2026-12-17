# Choosing Merge Commit, Squash, or Fast-Forward Among Bitbucket's Supported Options

## Learning Objectives

After this lesson, learners will be able to:

1. Explain how **merge commit**, **squash**, and **fast-forward** affect the commit graph, traceability, and destination branch history.
2. Distinguish **merge strategy** used when integrating a pull request (PR) from branch synchronization, branch protection policies, and merge checks.
3. Read the list of strategies **supported by Bitbucket Cloud**, recognizing variants such as `Rebase, merge`, `Rebase, fast-forward`, and `Squash, fast-forward only` without confusing them with the three basic options.
4. Select a strategy based on audit requirements, linear history goals, need to preserve intermediate commits, rollback capability, and team conventions.
5. Inspect default merge strategy settings at the project/repository level, choose a valid option in the PR Merge dialog, and verify actual post-merge history.
6. Diagnose inability to fast-forward, conflicts, missing permissions, or unmet merge checks without using force-push to bypass policies.

This lesson belongs to the **Merge Policies** chapter of the **COLLABORATION_BITBUCKET** module. Learners have worked with workspaces, Git repositories, permissions, branches, pull requests, and code reviews. Selecting a merge method affects how the team traces changes, manages merge checks, Bitbucket Pipelines, webhooks, runners, and safe releases on shared branches.

> **Scope:** Examples are based on **Bitbucket Cloud**, Git CLI, and public Atlassian documentation referenced for learning. Bitbucket Data Center may have different strategies, menu names, or rules. Some options, merge queues, approval conditions, and enforcement depend on configuration, permissions, and product plan; verify on your actual repository. All workspace names, repositories, SHAs, and test results in examples are hypothetical.

## 1. Merging Changes History, Not Just File Contents

Suppose the `main` branch currently has commit `A`, while a feature branch adds two commits `F1` and `F2`:

```text
A                      main
 \
  F1 --- F2             feature/cart-validation
```

Reviewers inspected the PR from `feature/cart-validation` into `main`, and merge conditions are met. The team can bring changes onto `main` in different ways:

- **Merge commit:** Creates a merge commit with **two parents**, keeping the feature branch's individual commits in `main`'s history.
- **Squash:** Creates **a single new commit** on `main` containing the combined changes from the feature branch. Commits `F1` and `F2` may still exist on the source branch, but **do not become direct ancestors of `main`** through squashing.
- **Fast-forward:** Creates no merge commit; moves `main` forward to the tip of the feature branch if `main` is already an ancestor of the feature branch. Commits `F1` and `F2` appear verbatim in `main`'s history.

Resulting file contents can be identical when there are no conflicts or differing resolutions, yet **the history graph is not the same**. That difference affects how you inspect `git log`, locate buggy commits, revert changes, and manage audits.

### 1.1. Three Components to Observe

| Component | Meaning |
| --- | --- |
| **Commit** | Git snapshot along with metadata, SHA, and links to parent commits. |
| **Branch ref** | Movable pointer referencing the latest commit, e.g., `refs/heads/main`. |
| **Parent relationship** | Relationship forming the history graph; an ordinary commit usually has one parent, whereas a merge commit usually has two or more parents. |

**Do not confuse "all code landed in `main`" with "all original commits are in `main`'s history."** With squash, code is integrated, yet the feature branch's intermediate SHAs are not added to `main`'s ancestry chain.

### 1.2. Visual Comparison

```mermaid
flowchart TB
    S["PR reviewed, checked, and ready"] --> Q{"Select merge strategy"}
    Q --> M["Merge commit<br/>keep original commits + add merge node"]
    Q --> SQ["Squash<br/>create one combined commit"]
    Q --> FF["Fast-forward<br/>advance ref if eligible"]
    M --> H["Verify main history<br/>and CI/CD evidence"]
    SQ --> H
    FF --> H
```

## 2. Merge Commit: Preserving Branch History and Integration Points

### 2.1. Mechanism

From the initial example:

```text
A ------- M             main
 \       /
  F1 -- F2              feature/cart-validation
```

`M` is a **merge** commit with two parents: `A` (the destination tip before merging) and `F2` (the source tip). In `main`'s full history after merging, `F1` and `F2` remain reachable.

Bitbucket Cloud describes the **Merge commit** strategy as keeping all source branch commits and creating a merge point, conceptually equivalent to:

```bash
# Illustrated in a local SANDBOX repository; NOT a command to bypass
# PR workflows/branch protection on Bitbucket.
git switch main
git merge --no-ff feature/cart-validation
```

`--no-ff` instructs Git to create a merge commit even if a fast-forward is possible, unless the merge cannot complete for other reasons.

### 2.2. When Is It Appropriate?

- The team wants to retain meaningful granular commits: code edits, added tests, post-review design updates.
- You want clear **branch/PR integration milestones** in history via `git log --first-parent`.
- Multiple contributors share one branch and do not want to rewrite shared SHAs.
- You want to preserve branching history for investigation, auditing, or regression root-cause analysis.
- Operational tooling uses merge commits as anchors to correlate PRs, builds, releases, or reverts per supported workflow.

### 2.3. Trade-Offs

- History can accumulate many merge commits and produce a noisy graph when small PRs open continuously.
- Some feature-branch commits may be experimental edits, fixups, or unpolished intermediate states.
- Reverting a merge commit requires understanding the **mainline parent**, unlike reverting a regular commit.

**Note:** Preserving commits does not mean every individual commit was independently approved by reviewers. Always verify the **final PR diff** and test evidence.

## 3. Squash: Collapsing Multiple Commits into One Combined Change

### 3.1. Mechanism

Starting again from `A` and commits `F1`, `F2`:

```text
A --- S                  main
 \
  F1 --- F2              feature/cart-validation
```

`S` is a **new commit** holding the combined PR result on the destination branch, normally with **one parent** (the tip of `main` prior to squashing). `S` is not a renamed `F2`: it has its own SHA and does not place `F1` or `F2` into `main`'s ancestry.

Conceptual equivalent in local Git:

```bash
# Run ONLY in a sandbox repository you control.
git switch main
git merge --squash feature/cart-validation
git status
git commit -m "fix(checkout): validate cart quantity"
```

`git merge --squash` stages the combined changes in the index/working tree **without automatically creating a commit** like a standard merge; `git commit` is needed to finalize it. Bitbucket executes the squash during the PR Merge flow according to the selected strategy.

### 3.2. When Is It Appropriate?

- The team wants each PR to correspond to one **clean logical commit on `main`**.
- Feature branches contain many "fix typo," "address comments," or "re-run tests" commits not worth keeping in destination history.
- The team prefers reading a linear `main` history focused on complete changes.
- You want simpler single-PR reverts when commit `S` remains self-contained without complex downstream dependencies.

### 3.3. Trade-Offs

- Original feature commits are no longer ancestors of `main` after squashing; you cannot rely on original SHAs alone to pinpoint when they landed in `main`.
- `git blame` on `main` attributes lines to the combined commit rather than detailed intermediate commits on the source branch.
- Investigating bug-fix evolution across feature commits requires inspecting the PR record, preserved source branch, or system records.
- Squashing does not erase original commits as if they "never existed": they may remain in the repository/PR, though **accessibility and retention** should not be assumed once the source branch is deleted.

### 3.4. Important Note for Bitbucket PRs

Atlassian notes that if you **squash-merge locally via Git CLI and push to remote**, Bitbucket may **not automatically detect the PR as merged** from the commit graph because original commit ancestry does not connect to the destination branch; the PR can stay Open even with little or zero diff remaining. Therefore, when using PRs with reviews/merge checks, **prefer selecting Squash in Bitbucket's Merge dialog** rather than pushing a local squash commit directly to a protected branch as a shortcut.

### 3.5. Distinguishing Squash from Amend and Rebase

- `git commit --amend` modifies the most recent commit, rewriting its SHA.
- `git rebase -i` with squash/fixup collapses commits **on the source branch**, changing SHAs before the PR merges.
- **Squash-merging a PR** creates a combined commit **on the destination branch** upon integrating the PR, without requiring the author to rewrite the source branch beforehand.

All three can shorten history, yet they occur in **different contexts** and must not be substituted indiscriminately.

## 4. Fast-Forward: Advancing the Branch Pointer Only

### 4.1. Mandatory Condition

Fast-forward is only possible when **the current destination branch tip is an ancestor of the source branch tip**. For example:

```text
Before:
A                         main
 \
  F1 --- F2               feature/cart-validation

After fast-forward:
A --- F1 --- F2           main, feature/cart-validation
```

No new commit is created. `main` advances directly to `F2`; existing commits on the feature branch retain their exact SHAs in `main`'s history.

In local Git, the direct command is:

```bash
# Illustrated ONLY in a sandbox repo where permitted.
git switch main
git merge --ff-only feature/cart-validation
```

`--ff-only` enforces **fast-forward only**; if histories have diverged, the merge is rejected instead of creating a merge commit.

### 4.2. When Does Fast-Forward Fail?

Suppose while you worked on the feature, the team landed a new commit `D1` on `main`:

```text
A --- D1                  main
 \
  F1 --- F2               feature/cart-validation
```

`D1` is not an ancestor of `F2`, so `main` cannot advance to `F2` without dropping `D1`. Fast-forward fails.

This is **not a permission error** and does not prove code changes conflict in content. Two branches can diverge while editing completely different files; fast-forward still requires the ancestry condition.

### 4.3. Controlled Remediation

First inspect:

```bash
git status -sb
git remote -v
git fetch origin
git log --oneline --graph --left-right origin/main...origin/feature/cart-validation
```

If policy requires fast-forward:

- Synchronize the feature branch with `main` per team workflow (either **rebase** the feature onto `origin/main` if it is a private branch and policy allows, or **merge** `main` into the feature).
- Resolve conflicts and rerun tests.
- Update the source branch via PR per granted permissions.
- Re-check approvals and CI on the updated version, since rebasing changes SHAs.
- Retry merging once ancestry and checks are satisfied.

**Never force-push to `main` to "make it fast-forwardable."** Rewriting the main branch can destroy shared history and violate branch restrictions.

### 4.4. Verifying Ancestry with Git

After `git fetch origin`:

```bash
git merge-base --is-ancestor origin/main origin/feature/cart-validation
```

In Git, **exit code 0** means the current `origin/main` tip is an ancestor of `origin/feature/cart-validation`, satisfying the fast-forward ancestry condition **at the moment of inspection**. Exit code 1 means it is not an ancestor; other exit codes indicate missing refs or errors.

This result **does not guarantee** Bitbucket will merge: the remote may advance right after you check, or the PR may still fail policy checks, lack approvals/CI, or face insufficient merge permissions.

## 5. Comparison Table of the Three Core Options

| Criterion | Merge commit | Squash | Fast-forward |
| --- | --- | --- | --- |
| Creates a new commit on merge | **Yes**, a merge commit with multiple parents | **Yes**, a combined single-parent commit | **No**, only advances the branch ref |
| Feature commits enter `main`'s ancestry | Yes | No, unless already reachable via another path | Yes |
| Preserves feature commit SHAs | Yes | Original SHAs not added to `main` | Yes |
| Linear `main` history | Not necessarily | Generally yes, across squash merges | Yes if the source branch itself is linear |
| Requires `main` to be an ancestor of source | Not mandatory | Not mandatory for standard Squash | **Yes** |
| PR integration marker in Git | Merge commit | Squash commit | No dedicated merge commit |
| Easy to read each PR as one change | Visible via merge commit | Typically clean | Depends on source commit count and message quality |
| Intermediate commit detail on `main` | Preserved | Not preserved in ancestry | Preserved |
| Reverting an entire PR | Can revert merge commit, specifying mainline parent | Typically revert one combined commit | May require reverting multiple commits or a commit range |
| Fits branches shared by multiple teammates | Usually convenient | Requires no source-branch rewrite when merging via UI | Requires `main`/source to satisfy ancestry |

**Legend:** "Linear" in this table refers to commit structure on the destination branch. If a source branch itself contains merge commits or the team integrates other branches with different methods, you should not claim the entire code history is strictly linear.

### 5.1. Choosing by Engineering Need Rather Than Personal Preference

- **Want detailed history and clear PR boundaries in the commit graph:** consider **Merge commit**.
- **Want one clean commit per complete change:** consider **Squash**.
- **Want individual commits preserved without merge commits, and accept non-divergent history requirements:** consider **Fast-forward**.
- **Want linear history even when the source branch fell behind destination:** examine **Rebase, fast-forward** if supported by your environment and team rules permit new SHAs.

A team does not have to use the exact same strategy for every repo. However, establish a **consistent default and documented exceptions** to avoid confusing history or inconsistent rollback procedures.

## 6. Other Strategies and Variants Documented by Bitbucket Cloud

Per Atlassian's **Merge a pull request** documentation, Bitbucket Cloud describes the following six options. Verify the actual list available in the Merge dialog for your repository/flow:

| Strategy Name | Core Mechanism | Key Considerations |
| --- | --- | --- |
| **Merge commit** | Keeps source commits and creates a merge commit. | Adds merge nodes to history. |
| **Fast forward** | Advances destination pointer to source tip if non-divergent. | Rejected if ineligible. |
| **Rebase, merge** | Replays source commits onto destination with new SHAs, then creates a merge commit. | Destination gets new SHAs; PR source branch **is not modified** by this operation. |
| **Rebase, fast-forward** | Replays source commits onto destination with new SHAs, then fast-forwards destination. | Keeps integrated history linear without a merge commit; source branch is not modified. |
| **Squash** | Combines source changes into one new commit on destination. | Does not make source commits ancestors of destination. |
| **Squash, fast-forward only** | Squashes only if source is not behind target; rejected if target moved ahead and condition fails. | Prevents squashing from a branch out of sync with target. |

### 6.1. Server-Side Rebase Differs from Local Rebase

When selecting **Rebase, merge** or **Rebase, fast-forward** in Bitbucket's dialog, Atlassian documentation states the operation replays commits onto destination and **does not alter the PR source branch**.

This differs from:

```bash
git switch feature/cart-validation
git rebase origin/main
```

The local command rewrites commits on **the currently checked-out branch** (if commits need replaying). If that branch was already pushed, updating the remote after a local rebase requires separate coordination with reviewers. Do not treat the two behaviors as identical.

### 6.2. "Squash, fast-forward only" Is Not Standard Fast-Forward

Both options require destination-branch conditions, yet:

- **Fast forward:** preserves source commits and moves the ref to the source tip without creating commits.
- **Squash, fast-forward only:** combines source commits into **one new commit**, only when the branch synchronization condition required by this strategy is satisfied.

Inspect the **post-merge commit graph** to distinguish them rather than guessing from the phrase "fast-forward" in the name.

### 6.3. Merge Queue Constraints

If your workspace uses **Bitbucket merge queues**, supported strategies may differ from the standard merge dialog. Merge queue documentation lists strategies such as **Merge commit**, **Squash**, and **Rebase + merge** for queued flows. Do not assume every merge dialog variant is available in a merge queue.

A merge queue can run builds on the projected integration state before merging; when enabled on a branch, PRs may display **Add to Merge Queue** instead of direct Merge. Check current settings for permissions, triggers, and check statuses.

## 7. Configuring Default Strategy at Repository and Project Levels

### 7.1. Checking at the Repository Level

Suppose private repository `acme-engineering/checkout-api` requires PRs into `main`. With repository admin permission:

1. Open the target workspace and repository in Bitbucket Cloud.
2. Open **Repository settings** (currently accessible via the `…` menu next to the repository name).
3. Under workflow/PR options, locate **Merge strategies**.
4. Inspect the current **Default merge strategy** and the strategies selectable in the dialog.
5. Compare against your team's agreed history standard; update the default if approved.
6. Save settings, re-open to verify, and log date, operator, and rationale.
7. Use a sandbox PR to confirm which strategy is **pre-selected** in the Merge dialog and verify the resulting Git history.

**Caution:** "Default merge strategy" is the suggested/pre-selected option at merge time—it does not prove all other options are forbidden. If your organization wants to enforce one history style, verify **strategy restriction capabilities** or use appropriate supplemental controls; do not assume changing the default alone suffices.

### 7.2. Checking at the Project Level

Per Bitbucket Cloud's **Set up a merge strategy for a project** guide, a project admin can:

1. Open the target **project** in the workspace.
2. Go to **Project settings → Workflow → Merge strategies** (menu labels may vary).
3. Choose the `Default merge strategy` for the project.
4. Save and verify results.

Documentation notes that project settings apply to **newly created repositories in the project**. For **existing repositories added to a project**, you may need to open that repository and **opt in to inherit project settings** for it to take effect.

**Do not assume changing a project setting changes every existing repo automatically**, and do not treat a project-level strategy as a replacement for per-repository branch restrictions and merge checks.

### 7.3. Before/After Configuration Record

| Audit Field | Example |
| --- | --- |
| Workspace | `acme-engineering` |
| Project | `COMMERCE` |
| Repository | `checkout-api` |
| Target branch | `main` |
| Project merge strategy | `Squash` — if configured and active |
| Repo merge strategy | Inherits project / custom setting (observed directly) |
| Strategy pre-selected in PR | `Squash` |
| Strategy actually used | `Squash` or documented alternative |
| Merge checks | Corresponding approvals, builds, tasks, branch restrictions |
| Approver/update | Admin name, date, and rationale |

If a PR is merged with a non-default strategy, log the **actual choice** alongside the PR/commit so audits do not have to guess from current settings.

## 8. Merging a Pull Request in Bitbucket

### 8.1. Checklist Before Choosing a Strategy

Before clicking Merge:

- [ ] Verified exact **workspace, source repository/branch, and destination repository/branch**.
- [ ] Read the **current PR diff** and commits added after review.
- [ ] Required reviewers inspected the **latest revision**.
- [ ] Approvals and tasks verified per policy; not inferred from invited reviewers.
- [ ] Build/Bitbucket Pipelines statuses match the **commit or merge-result** required by policy.
- [ ] No unreviewed secrets, permission changes, or out-of-scope data.
- [ ] Understood impact on webhooks, runners, deployments, or release tags if applicable.
- [ ] Planned strategy fits Git history goals and is allowed in the active repo/flow.
- [ ] Have a plan if fast-forward is ineligible, conflicts exist, or CI fails.

### 8.2. UI Steps

1. Open the reviewed PR.
2. Inspect the merge checklist/merge checks; if warnings appear or checks fail, verify **which conditions are actually enforced** per plan and team policy.
3. With permission and eligible PR state, select **Merge** (or the corresponding action for the active flow).
4. In the dialog, inspect **Merge strategy** and choose **Merge commit**, **Squash**, or **Fast forward** per policy; if choosing another variant, make sure you understand its mechanics.
5. Check the suggested commit message. For merge commits or squashes, the message should state the PR goal and issue reference where appropriate.
6. Decide on **Close source branch** when available and when the source branch is no longer needed. Do not delete branches still used by other PRs or teammates.
7. Confirm the merge, inspect PR status, and open the Commits/Branches page to verify **destination SHA and commit structure**.
8. If post-merge CI/CD runs, monitor Pipelines, deployments, and webhooks rather than treating clicking Merge as the end of the release.

If the branch uses an active **merge queue**, the action may be adding the PR to the queue and waiting for the queue build rather than merging directly.

### 8.3. Distinguishing Merge Permissions from Merge Strategy

Per Atlassian documentation, users with repository **Write** or **Admin** can merge PRs under appropriate conditions, though branch restrictions and merge checks can limit that ability. Strategy settings do not grant additional permissions.

A developer might see the strategy dropdown yet still be unable to merge if:

- Approvals are insufficient.
- Builds are failed/pending or fail latest-run rules.
- Unresolved tasks remain.
- Missing merge permission on the destination branch.
- Fast-forward fails ancestry requirements.
- PR has conflicts or the source branch changed during the operation.

Never switch strategies to circumvent quality or permission requirements.

## 9. Verifying Git History After a PR Is Merged

Once Bitbucket reports the PR merged, use an authorized clone and fetch:

```bash
git remote -v
git fetch origin
git log --oneline --graph --decorate --all -25
git log --first-parent --oneline origin/main -15
```

**Reading the output:**

- With **Merge commit**, you typically see a merge commit joining two branches. `git log --first-parent` shows the integration timeline along the destination branch.
- With **Squash**, you typically see the combined commit `S` on `main`; feature branch SHAs may no longer be reachable from `main`.
- With **Fast-forward**, `main` points directly to the feature branch's final commit, with no separate PR merge commit.

### 9.1. Inspecting a Commit's Parents

```bash
# Replace <SHA> with the actual SHA of the commit being investigated.
git show -s --format='%H%nParents: %P%nSubject: %s' <SHA>
```

In Git Bash/macOS/Linux, single quotes work as shown. If PowerShell interprets quotes/`%` differently, adjust quoting as needed. Do not type literal angle brackets `<SHA>`: that is a placeholder to replace with the real SHA.

A merge commit normally has **two parent SHAs** (in ordinary merges). A squash commit has one parent (aside from edge cases like root commits), and a normal feature commit also has one parent. **You cannot conclusively prove a commit came from "squash" solely from having 1 parent**; cross-check the PR, commit graph, and contents.

### 9.2. Checking Whether a Source Commit Is in `main`

If you still have the original feature commit SHA:

```bash
git merge-base --is-ancestor <FEATURE_SHA> origin/main
```

Exit code 0 confirms `FEATURE_SHA` is an ancestor of `origin/main`, meaning the original commit resides in `main` history. Exit code 1 means it is not an ancestor. If the commit object does not exist in the clone, Git reports an error.

With squash, original commits **are usually not** ancestors even though equivalent code was integrated. With merge commit/fast-forward, feature commits normally become ancestors, **unless rewrites or other history operations intervened**.

### 9.3. Verify Contents, Not Just Topology

Post-merge, the team also needs to:

- Confirm expected files/behaviors exist on the latest `origin/main`.
- Inspect CI runs, artifacts, and which commit the pipeline tested.
- Verify release tags or deployments reference the intended commit.
- If migrations/secrets/runners are involved, verify actual operational state.
- Cross-check linked PRs/issues and log the merge strategy used.

The goal is answering **which code landed, what history was created, and what actually deployed**, not merely seeing a "Merged" badge.

## 10. Impact on Reverts, Audits, and Incident Investigation

### 10.1. Reverting a Merge Commit

Git may require specifying the **mainline parent** when reverting a merge commit because it has multiple parents:

```bash
# Sandbox study example; DO NOT run directly on production main.
git revert -m 1 <MERGE_COMMIT_SHA>
```

`-m 1` selects the first parent as the baseline for inverting changes; in a standard PR merge, parent 1 is usually the destination branch prior to merging. **Do not apply blindly** if history is unusual or the merge commit was created in reverse: inspect `git show`, parents, diff, and downstream impact first.

Reverting creates **a new commit that undoes changes** without erasing old history. If later commits already depend on that code, reverting can cause conflicts or break the system. Execute via an authorized PR/rollback workflow.

### 10.2. Reverting a Squash Commit

For a normal combined commit:

```bash
# SANDBOX example; replace SHA and follow review workflow.
git revert <SQUASH_COMMIT_SHA>
```

The advantage is that one PR change usually maps to one target commit. However, if the squash included data migrations or later changes depend on that feature, **reverting one commit does not automatically restore data or services safely**.

### 10.3. Reverting Fast-Forward

Fast-forward creates no dedicated merge commit, so undoing an **entire PR** may require identifying the feature branch's **commit range** or using a platform-supported PR revert tool if available. Never pick only the tip commit at random, as earlier commits will be left behind.

Example analysis approach (not a production undo command):

```bash
git log --oneline --reverse <BASE_SHA>..<FEATURE_TIP_SHA>
```

Record exact base and tip from history/PR before choosing how to revert commits, handle dependencies, and test. Every rollback plan must evaluate schema, migrations, secrets, and runtime effects separately.

### 10.4. Audit Implications

| Investigation Question | Merge commit | Squash | Fast-forward |
| --- | --- | --- | --- |
| "When did the PR enter `main`?" | Inspect merge commit + PR metadata | Inspect squash commit + PR metadata | Needs PR metadata, SHA/timestamp/ref updates to distinguish PR boundaries |
| "What were the intermediate commits?" | Present in `main` ancestry | May require checking source PR/branch | Present in `main` ancestry |
| "Who approved it?" | **Cannot** be inferred from `git log`; requires Bitbucket review records | Same | Same |
| "Which build passed?" | Requires CI run attached to matching revision | Same | Same |
| "Can the whole PR be reverted in one commit?" | Can revert merge commit with right mainline | Usually revert the squash commit | Usually requires identifying commit range or PR tool |

**Git history does not contain full review data.** Approvals, comments, tasks, merge checks, pipeline logs, and deployment decisions must be retained and queried in their respective systems.

## 11. Impact on Pipelines, Webhooks, Runners, and Security

### 11.1. CI May Run on Different Revisions

Suppose:

```text
PR feature HEAD: F2
PR test run:      PASS on F2
After merge:
  Merge commit:  M
  Squash:        S
  Fast-forward:  F2
```

With Merge commit or Squash, the SHA on `main` can be a **new commit** relative to the SHA tested on the source branch. A green PR test on `F2` does not guarantee the post-integration state at `M` or `S` works with newer changes on `main`, especially if destination moved ahead before merging.

Teams should clearly define:

- Which pipelines run **on PRs** and which commit they build.
- Which pipelines run **on `main` post-merge** and whether any conditions block deployment.
- Whether a **merge queue** or merge-result check validates before updating `main`.
- Which SHA/tag drives artifact creation, signing, and security scans.
- On post-merge failure, who is authorized to roll back or halt further deploys.

### 11.2. Webhooks and Runners

A merge/push event can trigger webhooks or pipelines depending on subscribed event types and settings. Merge strategy changes **the commit graph and SHAs**, though you should never assume it grants new runner privileges or expands secret scopes.

Integrations must avoid assuming **"every PR always produces a merge commit"**:

- With squash or fast-forward, there may be **no merge commit**.
- Jobs inspecting Git history to locate release milestones must support all allowed strategies.
- Webhook consumers must handle events/commits idempotently and authenticate event origins.
- Runners/CI must use least-privilege credentials; never expose tokens/secrets in PRs or logs.
- If release automation relies on a first-parent commit graph, test it against every permitted strategy.

### 11.3. Reviews and Branch Restrictions Do Not Vanish

Choosing squash or fast-forward **does not** replace:

- Write/Admin permissions and merge permissions on protected branches.
- Independent reviews and default/required reviewers per team policy.
- Merge checks: approvals, tasks, build statuses, and supported gates.
- Source and secret hygiene, dependency scanning / Code Insights.
- Operational approvals for migrations or production deployments.

A cosmetically clean commit can still contain vulnerabilities; a neat commit graph is not proof of secure code.

## 12. When to Choose Which Strategy? Decision Matrix

| Scenario | Recommendation | Rationale and Caveats |
| --- | --- | --- |
| PR contains multiple meaningful code/test commits needing individual audit | **Merge commit** | Preserves detailed history and PR milestone; accepts branched graph. |
| Small PR iterated repeatedly during review; team wants one commit per PR | **Squash** | Keeps `main` readable, though feature commit ancestry is not preserved on `main`. |
| Team wants linear history while keeping carefully crafted commits | **Fast-forward** | No merge commit; requires `main` to be an ancestor of source. |
| Source fell behind `main`, yet team still wants linear history | **Rebase, fast-forward** if supported | Server creates new SHAs; evaluate compatibility with CI/auditing. |
| Team tracks PR integration points via merge commits | **Merge commit** or rebase + merge variant | Provides merge nodes, though rebase rewrites source commit SHAs on destination. |
| Production/data repo needs clean rollbacks while feature has many fixups | **Squash** can help | Does not replace migration plans, tests, and release gates. |
| Repo uses a merge queue | **Strategy supported by the queue** | Do not pick an option disallowed by the queue. |
| Feature branch shared among multiple teammates | Avoid arbitrary **local rebase/force push**; Merge commit often coordinates best | This is a source-branch collaboration rule, not a ban on server-side strategies. |

### 12.1. Short Decision Tree

```mermaid
flowchart TD
    A["PR ready, checks pass"] --> B{"Which strategies does<br/>the repo/flow permit?"}
    B --> C{"Want to preserve source<br/>commits on main?"}
    C -- "No" --> D["Squash"]
    C -- "Yes" --> E{"Need a merge commit<br/>as an integration anchor?"}
    E -- "Yes" --> F["Merge commit"]
    E -- "No" --> G{"Is main an ancestor<br/>of the source tip?"}
    G -- "Yes" --> H["Fast-forward"]
    G -- "No" --> I["Sync or choose another<br/>permitted strategy"]
    D --> J["Verify post-merge history and CI"]
    F --> J
    H --> J
    I --> B
```

This tree guides **selection reasoning**; it does not override actual repository settings or granted permissions.

## 13. Case Study: Three PRs into `checkout-api`

### 13.1. Scenario

The Commerce team manages private Bitbucket repo `acme-engineering/checkout-api`. All changes to `main` must pass through PRs, qualified reviewers, and test pipelines. Three changes are pending:

| PR | Content | Source History | Risk |
| --- | --- | --- | --- |
| **PR #101** | Add quantity validation and unit tests | `F1` validation, `F2` tests, `F3` docs | Needs traceability for API fix decisions. |
| **PR #102** | Fix typo in endpoint documentation | `D1`, `D2`, `D3` minor fixups | Low runtime risk; prefers clean `main`. |
| **PR #103** | Add branch test config in Pipelines | `C1` config, `C2` test | Trigger/runner risk; `main` recently received new commits. |

### 13.2. Recommended Decisions

**PR #101 → Merge commit**

Rationale: Preserves logic/test commits for investigating if validation introduces regressions. Reviewers checked the final diff and pipelines passed on the required revision. A merge commit creates a clear integration point.

**PR #102 → Squash**

Rationale: Three tiny commits serve a single doc edit; `main` gets one easy-to-scan commit. No need to put intermediate fixup commits into `main`'s ancestry.

**PR #103 → Check preconditions before choosing**

If fast-forward is desired yet `main` has newer commits absent from the feature branch, the PR **is ineligible** for fast-forward. Synchronize the source per policy, re-review the Pipelines config, run CI, and verify runner/secret permissions. If the team permits Merge commit and wants to retain source history, that is another option; never switch strategies merely to dodge testing/review.

### 13.3. Recording the Decision in the PR

Example description snippet (hypothetical data):

```markdown
## Merge strategy
- Intended: Squash.
- Rationale: PR commits all address one documentation typo;
  prefer a single logical commit on main.
- No API/runtime changes, no migrations.
- Reviewer: [authorized reviewer] inspected diff.
- CI: [actual run link, commit SHA, and status].
- Post-merge: verify one squash commit on main,
  PR closed, and main pipeline per policy.
```

Such notes help when explaining why a PR deviates from the default strategy; avoid turning tiny PRs into bloated paperwork if policy does not ask for it.

## 14. Lab: Recognizing Graphs and Choosing a Merge Strategy

**Lab context:** Sandbox repository `devops-lab/merge-playground` with `main` and test branch `feature/example`. Learners have permissions within the sandbox and no permission to bypass real branch protections.

### Part A — Analyze Three Graphs

Starting from the same initial state:

```text
A             main
 \
  B --- C     feature/example
```

Tasks:

1. Draw `main` after **Merge commit**, labeling the new commit and its two parents.
2. Draw `main` after **Squash**, labeling the combined commit and stating whether `B`/`C` are ancestors of `main`.
3. Draw `main` after **Fast-forward**, explaining why no new merge commit is created.
4. Determine which strategy results in SHA `C` becoming the tip of `main` in this simple state.

### Part B — Inspect Default Strategies in Bitbucket

If you hold admin permissions in the sandbox:

1. Open **Project settings → Merge strategies** and note the default if supported by UI.
2. Open **Repository settings → Merge strategies** and check whether the repo inherits or defines its own setting if supported.
3. Record state before changing anything; if permitted, set a default strategy in the sandbox repo.
4. Open a test PR from a feature branch; observe which strategy is pre-selected in the dialog.
5. Merge the demo PR only when lab policy permits and tests finish; inspect history with Git.

If lacking Admin rights, simply **inspect settings visible to your permissions** or use the hypothetical graphs—never ask for or borrow admin credentials.

### Part C — Verify with Local Git

In a clean sandbox clone with both branches fetched:

```bash
git fetch origin
git log --oneline --graph --decorate --all -20
git merge-base --is-ancestor origin/main origin/feature/example
git log --first-parent --oneline origin/main -10
```

After a test merge, inspect the SHA on `main`:

```bash
git log -1 --format="%H %P %s" origin/main
```

If a PR merged on Bitbucket yet local `origin/main` is stale, run `git fetch origin` first before inspecting. Cross-check PR metadata when commit structure alone cannot settle the question.

### Part D — Failed Fast-Forward Scenario

Suppose while working on the feature, `main` receives `D`:

```text
A --- D               main
 \
  B --- C             feature/example
```

Tasks:

1. Explain why `git merge --ff-only feature/example` from `main` is rejected.
2. Propose how to update the feature branch per team policy.
3. Distinguish **content conflicts** from **failing the ancestry condition**.
4. State when CI must rerun and reviewers must re-inspect.
5. Do not propose `git push --force origin main` as a solution.

### Acceptance Criteria

| Criterion | Passing Evidence |
| --- | --- |
| Git mechanics | Correctly draws parents/commits/refs for all three strategies. |
| Fast-forward condition | Knows how to test ancestry without confusing it with permissions or conflicts. |
| Bitbucket settings | Distinguishes project/repo defaults from the strategy actually used. |
| Review & CI | Verifies approvals, merge checks, pipelines, and latest SHA. |
| Auditing | Correlates `git log`, parents, and PR metadata. |
| Safety | Never force-pushes main branches or bypasses branch restrictions. |
| Selection | Gives clear justification for chosen strategy rather than picking out of habit. |

## 15. Troubleshooting and Misconceptions

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| **Fast-forward rejected** | `main` is not an ancestor of source tip | Fetch, inspect graph, sync/rebase/merge per policy, rerun tests. |
| **Merge conflict** | Both branches edited the same region or made conflicting file changes | Inspect conflicting files, resolve on an allowed branch, test, update PR. |
| **Desired strategy missing** | Active flow, permissions/plan/config only exposes specific options | Check Repository/Project settings and platform guides. |
| **Project default not reflected on older repo** | Repository has not opted into inheriting project settings | Check repo inheritance setting per docs. |
| **Can select Squash yet PR stays blocked** | Merge checks or branch restrictions unmet | Address actual conditions; never switch strategy to bypass. |
| **PR remains Open after local squash and push to `main`** | Bitbucket cannot match PR ancestry after local squash | Use Bitbucket's PR Merge workflow; clean up stale PR with maintainers. |
| **No merge commit seen after merge** | Squash/Fast-forward or FF variant was chosen | Check PR strategy and actual SHA; do not assume merge failed. |
| **Feature commit SHAs absent from `main`** | Squash or rebase created new commits | Inspect squash commit, PR metadata, and actual diff. |
| **Merge finished yet pipeline did not run** | Trigger configuration mismatch or CI waiting | Inspect `bitbucket-pipelines.yml`, statuses, runners, and events. |
| **PR pipeline green yet `main` fails post-merge** | Different SHA/merge-result, `main` changed concurrently, or different env | Inspect `main` build, artifacts, rollout, and handle per runbook. |
| **Deleting branch after squash refused by `git branch -d`** | Git does not see source commits as ancestors of `main` | Verify PR merged and data retained; do not run `-D` before checking. |
| **Reverting merge commit asks for `-m`** | Merge commit has multiple parents | Identify the right mainline parent in a sandbox/rollback procedure. |
| **Cannot revert whole fast-forward PR via tip commit alone** | PR contained multiple commits without a single merge commit | Identify base/tip and plan range revert with tests. |

### Low-Risk Diagnostic Commands

```bash
git status -sb
git remote -v
git fetch origin
git branch -vv
git log --oneline --graph --decorate --all -25
git log --first-parent --oneline origin/main -15
```

These inspection and fetch commands verify local/remote state **without integrating code** into the checked-out branch. Never run `git reset --hard` or `git push --force` merely to make the graph "look tidy."

## 16. Self-Check Questions

**1. What does Merge commit preserve compared to Squash?**  
It preserves feature commits in the destination branch's ancestry and adds a merge commit linking both histories. Squash typically creates one new combined commit without placing original feature SHAs into `main`'s ancestry.

**2. When is Fast-forward valid?**  
When the destination branch tip is an ancestor of the source branch tip at merge time; this must be re-checked if the branch was recently updated.

**3. Why can branches with zero content conflicts still fail to fast-forward?**  
Because fast-forward requires an ancestry relationship, not just conflict-free merging. Two branches diverging on completely different files still fail the ancestry condition.

**4. Does Squash create a two-parent merge commit?**  
No, squashing a PR typically creates one new combined commit on the destination with a single parent.

**5. Why does running `git merge --squash` locally not always make Bitbucket mark the PR merged?**  
Because there is no ancestry path linking original feature commits into `main`, so commit-graph detection may not recognize the PR as integrated. Merge through Bitbucket's UI instead.

**6. Does the repository's default merge strategy prevent choosing other strategies?**  
Do not assume so. The default is only the pre-selected option; whether other choices can be selected depends on actual repository/flow capabilities and policies.

**7. How does "Rebase, fast-forward" differ from standard Fast-forward?**  
Server-side rebase replays source commits onto destination as new SHAs before fast-forwarding, whereas standard Fast-forward moves the ref to the existing source commit if ancestry already holds.

**8. How does "Squash, fast-forward only" differ from standard Squash?**  
It permits squashing only when destination synchronization conditions are met; standard Squash can integrate even when source and destination diverged, provided conflicts are resolved.

**9. Why must reviewers still check CI after choosing Merge commit or Squash?**  
Because the resulting commit on `main` can have a different SHA than the source commit that ran tests; inspect pipelines/merge-results and post-integration risks.

**10. Does picking a merge strategy bypass approvals or branch restrictions?**  
No. Merge checks, permissions, and branch restrictions are independent control layers.

**11. What is special about reverting a merge commit?**  
You typically must specify the mainline parent (`git revert -m <parent-number>`) because a merge commit has multiple parents. Understand history and impact before running it.

**12. Does Squash guarantee production rollbacks take only one command?**  
No. Even with a single squash commit, migrations, data, artifacts, and dependent changes may require separate rollback procedures.

**13. Why record the actual strategy used in PR records for auditing?**  
Because default settings can change over time; the actual strategy used determines the commit graph and cannot be inferred reliably from current settings alone.

**14. When using a merge queue, are all strategies from the regular Merge dialog available by default?**  
No. Merge queues may support a different set of strategies; inspect queue settings and applicable documentation.

## References

1. [Merge a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/) — Describes merge strategies, merge conditions, and CLI squash notes.
2. [Pull request and merge settings — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/) — Repository settings, default strategies, and related workflow options.
3. [Set up a merge strategy for a project — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-a-merge-strategy-for-a-project/) — Project-level merge strategies and repository inheritance.
4. [Git fast forwards and branch management — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/git-fast-forwards-and-branch-management/) — Fast-forward conditions in Git.
5. [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — Merge checks, requirements, and enforcement levels.
6. [Manage pull requests with merge queues — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-pull-requests-with-merge-queues/) — Queues, checks, and supported merge queue strategies.

## Summary

**Merge commit**, **Squash**, and **Fast-forward** can bring identical code changes onto `main` while producing **different Git histories**. Merge commit retains source commits and records an integration milestone; Squash creates one combined commit; Fast-forward advances the pointer when destination is an ancestor of source. Bitbucket Cloud also documents rebase and conditional squash variants, so choose **a strategy actually supported by the repository or merge queue** that aligns with team policy. Project/repository defaults, merge permissions, branch restrictions, merge checks, and Pipelines are separate layers to verify. After every merge, cross-check the **PR, commit graph, SHAs, CI results, and deployment state** to manage changes, audits, and DevOps releases safely.
