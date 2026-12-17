# Resolving Conflicts and Re-Verifying the Destination Branch Before Merging

## 1. Lesson Objectives

A pull request (PR) might pass review and have a green pipeline in the morning, yet by the time you are ready to merge, **the destination branch has received new commits from someone else**. Both branches may have modified the same lines of code, renamed the same file, or edited different areas that break business logic when combined. In that situation, the owner must resolve conflicts and **re-verify the projected result against the latest destination branch** instead of rushing to click **Merge**.

This lesson belongs to the **Merge Policies** chapter of the **Bitbucket Cloud** team collaboration module. It connects Git operations with pull requests, code reviews, branch restrictions, merge checks, Bitbucket Pipelines, runners, access permissions, and team release workflows.

After this lesson, you will be able to:

1. Distinguish **source branch**, **destination branch**, **merge conflict**, **branch behind**, and **semantic conflict**.
2. Identify the exact conflict type on a PR and determine the current commits on both branches.
3. Update the source branch by merging destination into source; know when to consider rebasing or **Sync now**.
4. Resolve common conflict types, mark them resolved, run tests, and push changes to the correct source branch.
5. Re-verify **diff, identity/branches, reviewers, tasks, latest-commit build, merge checks**, and destination state before merging.
6. Reduce race conditions when multiple PRs target one branch; recognize the role of **merge queues** when enabled.
7. Complete a lab without touching production branches and write a traceable conflict-resolution report.

> **Scope:** Examples use Bitbucket Cloud at https://bitbucket.org and Git CLI. UI details may vary by version, permissions, and plan. Never use these examples to push to protected branches or modify production repositories without authorization.

## 2. Why Can a PR Suddenly No Longer Merge?

Suppose repository `engineering-demo/checkout-api` has destination branch `main`. A developer creates `feature/PAY-218-idempotency` from commit `A`, implements changes, and opens a PR. While reviewers are inspecting code, someone else merges another PR into `main`.

~~~mermaid
flowchart TD
    A["A — shared initial commit"] --> B["B — main: updates retry logic"]
    A --> C["C — feature: updates retry logic"]
    B --> D["Latest destination: main"]
    C --> E["Source branch: feature/PAY-218-idempotency"]
    D -. "Merge requires conflict resolution" .-> F["Verified integration result"]
    E -. "Merge requires conflict resolution" .-> F
    F --> G["Re-review PR + CI + merge checks"]
~~~

A **merge conflict** occurs when Git cannot automatically reconcile changes—for example, both sides edited overlapping lines, or one side deleted a file the other side modified. Bitbucket detects conflicts and may **disable the Merge button** until conflicts are resolved in Git.

**Branch behind** simply means the source branch does not yet include newer commits from the destination branch. A behind PR **does not necessarily have conflicts**; syncing may be fast, though merge eligibility still depends on the repository's merge strategy and policies.

A **semantic conflict** is more dangerous because Git **reports zero conflicts**, yet combining both changes introduces a bug: for example, branch A alters an API response format while branch B still expects the old format. Thus, **"conflict-free Git merge" does not equal "the application still works correctly."**

| Symptom | Observed in Git/Bitbucket | Required Action |
| --- | --- | --- |
| **Behind without conflicts** | Source lacks newer commits from destination. | Check if policy requires updating source; verify/test on integrated state. |
| **Text conflict** | Same file section edited in ways Git cannot auto-merge. | Choose correct code, remove markers, stage, commit resolution, test. |
| **Modify/delete or rename conflict** | One side deleted/renamed a file while the other edited/moved it. | Decide which file survives and update imports/tests accordingly. |
| **Binary/generated file conflict** | Git cannot line-merge images, binaries, or generated outputs. | Pick authoritative source or regenerate via trusted build steps. |
| **No conflict yet CI fails** | Git auto-merged, but app/tests fail when combined. | Analyze latest destination changes, fix logic, and test before merging. |
| **Conflict reappears right after resolution** | Destination gained new commits; source fell behind again or another PR merged. | Fetch again, check new SHAs, and re-sync if necessary. |

Background reference: [Atlassian — Resolve merge conflicts](https://support.atlassian.com/bitbucket-cloud/docs/resolve-merge-conflicts).

## 3. Before Touching Git: Confirm Source, Destination, and Permissions

Example PR:

| Field | Example Value | What to Verify |
| --- | --- | --- |
| Workspace | `engineering-demo` | Correct workspace owning the repo. |
| Repository | `checkout-api` | Do not confuse with another repo sharing branch names. |
| PR | `#57` | Status is **Open**, not Merged/Declined. |
| Source branch | `feature/PAY-218-idempotency` | Branch containing commits to integrate. |
| Destination branch | `main` | Branch receiving changes after merge. |
| Source remote | `origin` | Repo/branch you are allowed to push to. |
| Destination remote | `origin` or `upstream` | Differs when the source comes from a fork. |

### 3.1. Verifying in Bitbucket Cloud

1. Open the PR via its exact URL and verify **Source → Destination**.
2. Inspect **Diff/Files changed**, **Commits**, and **Overview/Activity** tabs.
3. Read notices regarding **Merge conflicts**, **branch behind**, builds, approvals, and unresolved tasks.
4. Confirm the **merge strategy** used by the team (Merge commit, Squash, Rebase/Fast-forward if permitted).
5. Identify who owns the source branch: if multiple people push to it, coordinate who updates the branch.
6. Never change the **destination** just to make conflicts vanish—doing so can send code to the wrong branch or release unfinished work.

### 3.2. Verifying Locally

From inside the clone of the exact repository:

~~~bash
git remote -v
git status
git branch --show-current
git fetch origin
git branch -a
git log -1 --format="%H %s" origin/main
git log -1 --format="%H %s" origin/feature/PAY-218-idempotency
~~~

**Preconditions before merging/rebasing:** `git status` must show no in-progress merge/rebase/cherry-pick and no unmanaged local edits. If editing other files, **commit valid work to the right branch or save safely per team workflow** before running commands that could overwrite work.

SHAs from `origin/main` and `origin/feature/...` are **a snapshot at fetch time**. Every time destination receives a new commit, those values change; re-fetch before making final decisions.

### 3.3. Inspecting Branch Divergence

~~~bash
git log --oneline --left-right origin/main...origin/feature/PAY-218-idempotency
git rev-list --left-right --count origin/main...origin/feature/PAY-218-idempotency
git diff --stat origin/main...origin/feature/PAY-218-idempotency
~~~

In `git rev-list --left-right --count A...B`, the two numbers report commits **only in A** and **only in B** (symmetric difference). For example, `3 2` means destination `main` has 3 commits absent from source, while feature has 2 commits absent from destination. This measures history divergence, **not conflict count**.

With `git diff A...B`, three dots compare from **merge-base(A, B)** to B, which differs from `git log A...B`. If squashing, rebasing, or forking occurred, inspect the actual commit graph and PR diff rather than relying on one command alone.

## 4. Choosing How to Update the Source Branch

For most teams using PRs and shared branches, the clearest and least history-disruptive method is **merging the latest destination into source**, resolving conflicts on source, and pushing source. Weigh the alternatives carefully:

| Approach | Execution | Pros | Limits/Risks |
| --- | --- | --- | --- |
| **Merge destination → source** | `git merge origin/main` while on feature. | Preserves existing commit SHAs; does not rewrite shared history; fits active PRs. | Adds a merge commit; requires testing integrated result and re-checking diff. |
| **Rebase source onto destination** | `git rebase origin/main` while on feature. | Linear history if permitted; replays feature commits on new base. | **Changes SHAs** of replayed commits; pushing usually needs force-with-lease; can reset reviews and affect collaborators. |
| **Sync now** in Bitbucket | Available via **Sync now → Sync** on branch/Commits when supported. | Convenient when behind with no manual edits needed. | Does not replace inspecting diff/tests; complex conflicts still need local resolution. |
| **Merge queue** on destination | Click **Add to Merge Queue** when configured on the repo. | Tests projected merge result against latest destination and earlier queued PRs. | Requires supported plan and Pipelines, configured by admin; does not waive reviews or conflict fixes. |

**Convention in this lesson:** Unless the dedicated rebase section states otherwise, always **merge destination into source**. Never run `git merge feature` while checked out on `main` and push `main` locally just to "fix conflicts"; that writes directly to the destination branch and bypasses the team's PR workflow.

References: [Merge a pull request in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request-in-bitbucket-cloud/) and [Git — git-merge](https://git-scm.com/docs/git-merge).

## 5. Safe Workflow: Merge Latest Destination into Source

Assume the PR goes from `feature/PAY-218-idempotency` to `main` within the **same repository**, and both branches are pushed. Each step has safety checkpoints to prevent pushing to the wrong place.

### Step 1 — Sync Remote State

~~~bash
git fetch origin
git switch feature/PAY-218-idempotency
git status
git pull --ff-only origin feature/PAY-218-idempotency
~~~

`git pull --ff-only` only updates local if fast-forward succeeds, **preventing unintended merge commits**. If Git reports local/remote divergence, pause to inspect the commit graph, ask collaborators who pushed, and choose a safe sync path; **never run `git reset --hard` or force-push just to "clean up quickly."**

If the local branch does not exist yet but exists on remote, create a tracking branch:

~~~bash
git fetch origin
git switch --track origin/feature/PAY-218-idempotency
~~~

Run tracking only when the local branch does not exist and the source branch name is confirmed. On older Git versions, `git checkout -b <name> origin/<name>` is equivalent.

### Step 2 — Attempt Merging Destination into Source

Verify you are on the **source branch**, not `main`:

~~~bash
git branch --show-current
git merge origin/main
~~~

Two outcomes can happen:

- **Clean merge:** Git creates a merge commit or fast-forwards depending on history; run tests and inspect diff before pushing.
- **Conflicts:** Git pauses mid-merge and writes conflict state into the working tree/index. Never push source with unresolved files; proceed to Step 3.

Never blindly run `git merge -X ours`, `git checkout --ours .`, or `git checkout --theirs .` across the board to hide conflicts—doing so can silently erase valid changes from one side.

### Step 3 — List Conflicts

~~~bash
git status
git diff --name-only --diff-filter=U
git ls-files -u
~~~

Meaning:

- `git status` displays `both modified`, `deleted by us`, `deleted by them`, and other conflict states.
- `--diff-filter=U` prints only **unmerged** paths.
- `git ls-files -u` lists index entries across conflict stages, useful when diff viewers omit sides.

Record all affected files; if a conflict touches another domain (payments, security, migrations), consult the domain owner before choosing the resolution.

### Step 4 — Understand and Edit Conflict Markers

Suppose both source and destination edited `src/payment/retry.js`. After running `git merge origin/main` on the **source branch**, the file may contain:

~~~javascript
<<<<<<< HEAD
const retries = 1; // feature: reduce retries to avoid duplicate transactions
=======
const retries = 3; // main: increase retries for transient network errors
>>>>>>> origin/main
~~~

During **this merge**, `HEAD` represents the **checked-out feature branch**, and `origin/main` represents the incoming side. Both goals are not necessarily mutually exclusive; if the system needs 3 retries while requiring an idempotency key per request, the proper resolution may be redesigning the logic:

~~~javascript
const retries = 3;
// Each retry must reuse the same controlled idempotency key.
~~~

The snippet above only illustrates a merge decision. **It does not replace** domain-specific engineering analysis of retries, idempotency, transactions, and duplicate-charge risks.

**Editing workflow:** Read both sides, determine the intent of commits on source and destination, write verified final logic, remove all `<<<<<<<`, `=======`, and `>>>>>>>` markers, save, and test. Never commit leftover conflict markers. Use an editor with a 3-way merge view if it aids comparison.

Reference commands to inspect each version of a file mid-merge:

~~~bash
git show :1:src/payment/retry.js
git show :2:src/payment/retry.js
git show :3:src/payment/retry.js
~~~

In a **standard merge**, stage `1` is the common ancestor (base), stage `2` is the checked-out source (`ours`), and stage `3` is the incoming branch (`theirs`). During a **rebase**, `ours/theirs` swap meanings because commits replay onto the new base; read Section 8 before using those flags.

### Step 5 — Stage Resolved Files and Finalize the Merge

Only after resolving every file:

~~~bash
git diff --check
git diff --name-only --diff-filter=U
git add src/payment/retry.js
git status
git merge --continue
~~~

`git diff --check` catches certain whitespace issues, **not every conflict marker**. Verify all edited files and scan for leftover markers in affected files (e.g., `git grep -n '<<<<<<<' -- src/payment/retry.js`) or via editor/CI checks.

When multiple files conflict, `git add` each file **only after genuinely reconciling it**. `git merge --continue` creates the merge commit when a merge is in progress; if Git reports no merge is active, inspect `git status` and history before proceeding. Never add an empty commit just to tidy history.

If you decide to **abort the in-progress merge**:

~~~bash
git merge --abort
git status
~~~

`git merge --abort` attempts to restore pre-merge state, though Git warns this may not cleanly restore uncommitted edits in all cases. That is why **a clean working tree before merging** is essential; avoid routinely substituting `reset --hard`.

### Step 6 — Run Tests Before Pushing

Re-check the full result:

~~~bash
git status
git log -5 --oneline --decorate
git diff --stat origin/main...HEAD
git diff --check origin/main...HEAD
~~~

Then run the **repository's actual test/lint/build suite** (there is no single universal command across languages). For DB, API, or authentication changes, add integration/contract/security tests as appropriate. Only mark PASS after running and observing results.

If tests fail due to conflict resolution, fix on the **source branch**, commit, and re-review; never ignore test failures to push the merge commit.

### Step 7 — Push the Exact Source Branch

~~~bash
git branch --show-current
git push origin feature/PAY-218-idempotency
~~~

In this merge workflow, pushing is **non-force**. If rejected as non-fast-forward, the remote source branch likely received new commits from someone else. **Stop, fetch, and investigate**; do not blindly switch to `--force`.

Return to Bitbucket PR `#57`, refresh, and confirm the conflict warning cleared. The PR stays **Open**; pushing the source branch does not merge into the destination.

## 6. When a PR Comes from a Fork or Separate Source Repository

Not all PRs have source and destination on the same remote. With forks, local remotes typically look like:

~~~text
origin    git@bitbucket.org:contributor/checkout-api.git
upstream  git@bitbucket.org:engineering-demo/checkout-api.git
~~~

Here, `origin` is **the fork where the contributor has push permission**, while `upstream` is the original repository hosting destination `main`. **Always verify `git remote -v` in practice** rather than guessing by remote name.

To fetch the latest destination:

~~~bash
git fetch upstream
git fetch origin
git switch feature/PAY-218-idempotency
git pull --ff-only origin feature/PAY-218-idempotency
git merge upstream/main
~~~

Resolve conflicts, run tests, and finish the merge as in Section 5. To update the PR, push **the source branch to your fork**, never directly to `upstream/main`:

~~~bash
git push origin feature/PAY-218-idempotency
~~~

The upstream project often disallows contributors from pushing to `upstream`, which is normal permission design. If you lack permission to update another contributor's source branch, coordinate with the fork owner/author instead of borrowing admin tokens or overly privileged bots to bypass controls.

## 7. Common Conflict Types and Proper Resolution

### 7.1. Text Conflict: Same Region Modified

For example, both branches edited retry limit conditions. Compare **intended behavior** rather than blindly picking "the newer branch." If you keep the source version and drop an error check merged onto destination, the conflict resolution becomes a regression bug.

**Verification:** test the new destination logic, test source changes, and run integration tests where both paths interact. Never settle for checking whether code merely compiles.

### 7.2. Modify/Delete Conflict

One branch deleted `src/legacy-payment.js` while the other modified it. Git cannot decide whether the file should exist. Ask:

- Which new module replaced this file?
- Should the recent fix be **ported to the new module** instead of resurrecting the deleted file?
- Do any imports, routes, schemas, or tests still reference the old file?

Once decided, create/update the right code in your editor, or run `git rm <path>` if deletion should stand, then stage and test. **Never click "keep file" solely to clear a conflict**, as that may restore code intentionally deleted for security reasons.

### 7.3. Rename/Rename or Rename/Modify

Both sides renamed the same file differently, or one side renamed while the other edited contents. Determine **the final file path approved by the team**, consolidate valid code there, update related imports and docs, and stage added/removed paths. Check `git status` for any remaining unmerged entries.

### 7.4. Binaries, Generated Files, and Lockfiles

Images, fonts, and binary artifacts cannot be line-merged via conflict markers. For generated files or dependency lockfiles, the safest approach is usually:

1. Identify the **input/source of truth** for the file.
2. Reconcile source and dependency declarations per requirements.
3. Run the **project-standardized generator/package manager version** to regenerate the output.
4. Inspect the final diff, license/dependency shifts, and build tests.

Never blindly pick `ours` or `theirs` to resolve a lockfile conflict if it drops a vital dependency. For binaries, pick the authoritative version or rebuild from source; reviewers should verify using appropriate tools.

### 7.5. Configs, Migrations, Permissions, and Secrets

Conflicts in `bitbucket-pipelines.yml`, deployment configs, IAM, permissions, schema migrations, webhooks, or token mechanics can be **critical even across just a few lines**. Involve DevOps/security owners and test in a safe environment. Never paste secrets into PR comments/logs to illustrate conflicts. If one branch revoked permissions or rotated keys, never restore the old config just because `ours` looks familiar.

### 7.6. Semantic Conflicts Without Markers

Example:

- PR A changes an API field from `amount` to `amount_minor_units`.
- PR B adds validation that still reads `amount`.
- Git auto-merges cleanly because both edited different files.
- Post-merge integration tests reveal validation fails silently.

**Lesson:** After resolving conflicts, run **appropriate tests on the integrated state**; even conflict-free Git merges require verifying cross-module logic.

## 8. Alternative: Rebasing the Source Branch onto Latest Destination

Rebasing **replays source commits** on top of the latest destination commit instead of creating a merge commit joining two branches. Teams sometimes choose this to maintain linear history, though it **rewrites commit IDs** and is generally unsuitable when multiple collaborators share the source branch.

**Consider only when:** you own the branch, collaborators agree, no dependent PRs are unprepared, force-pushing the feature branch is permitted by policy, and you understand the impact on approvals/CI.

### 8.1. Executing on a Permitted Personal Branch

~~~bash
git fetch origin
git switch feature/PAY-218-idempotency
git status
git rebase origin/main
~~~

If conflicts occur:

~~~bash
git status
# Edit each file in your editor, verify logic, and remove conflict markers.
git add src/payment/retry.js
git rebase --continue
~~~

You may repeat edit/add/continue **multiple times**, because rebase replays one commit at a time. To abort:

~~~bash
git rebase --abort
~~~

Never run `git rebase --skip` casually: it **drops the commit currently being replayed** and can discard required fixes. Inspect the active commit and consult a maintainer first unless it is genuinely empty or already upstreamed.

### 8.2. Do Not Confuse `ours`/`theirs` During Rebase

When **merging** destination into source, `ours` is source (checked-out branch) and `theirs` is destination (incoming branch).

When **rebasing** source onto destination, Git applies source commits onto destination as the new base. During a conflict at a replay step, `ours` represents **the chain already rebased onto destination**, while `theirs` represents **the source commit being replayed**. Thus, using `--ours` during rebase thinking it "keeps my code" produces **the opposite result**. Read the diff/3-way view and commit intent instead of taking one-sided shortcuts.

### 8.3. Pushing After Rebase Requires Coordination

Because commit SHAs changed, `git push` is normally rejected by the remote as non-fast-forward. On a **personal branch authorized for rewriting**, after fetching and confirming the remote state matches expectations, consider:

~~~bash
git push --force-with-lease origin feature/PAY-218-idempotency
~~~

**Not a default command.** `--force-with-lease` is safer than `--force` because it checks whether the remote ref changed unexpectedly, yet **it is not foolproof** if automated tasks auto-fetch or you haven't checked teammates' commits. On shared branches, protected branches, or PRs with dependent work, prefer **merging destination → source** to avoid rewriting history.

After rebasing, inspect the **PR diff, commit list, review/approval status, and builds**. Depending on Bitbucket settings, approvals may reset upon source branch updates; reviewers must inspect the updated commits.

Reference: [Git — git-rebase](https://git-scm.com/docs/git-rebase).

## 9. Re-Verifying Destination and PR After Conflict Resolution

This is **the most important part of the lesson**: do not merely make the Merge button clickable—verify **what is actually about to land on the destination branch**.

### 9.1. Check the Latest Destination SHA

Right before deciding to merge, run in your clone:

~~~bash
git fetch origin
git log -1 --format="%H %s" origin/main
git log -1 --format="%H %s" origin/feature/PAY-218-idempotency
git rev-list --left-right --count origin/main...origin/feature/PAY-218-idempotency
~~~

Compare the **destination SHA** against the SHA you resolved conflicts against. If `main` moved forward again, **re-evaluate PR status** and determine whether to re-sync and rerun tests. Between your final fetch and clicking Merge, destination can still change; the PR page or merge queue must reflect the newest state.

**A single fetch never guarantees destination stays "latest forever."** For busy branches, teams need a merge-immediately-after-checks policy or a merge queue where appropriate.

### 9.2. Inspect Diff and Commits in Context

In the Bitbucket PR:

1. Confirm **Source/Destination** was not accidentally altered.
2. Open **Files changed/Diff** and inspect the files where conflicts were resolved.
3. Verify no out-of-scope files, commits from other branches, or mistakenly restored security configs slipped in.
4. Open **Commits** to see the new merge commit on source or replayed commits after rebase.
5. Cross-check intended behavior against the issue/ticket, API docs, and latest destination code.

In the local clone:

~~~bash
git diff --stat origin/main...origin/feature/PAY-218-idempotency
git diff --check origin/main...origin/feature/PAY-218-idempotency
git log --oneline origin/main..origin/feature/PAY-218-idempotency
~~~

**Keep in mind:** Three-dot diff shows source changes relative to the merge base; it **does not always show the final combined outcome**, especially when destination gained new changes or semantic conflicts exist. Therefore, also verify builds/tests against the actual integrated result.

### 9.3. Re-Verify Reviews and Tasks

Questions to answer before merging:

| Question | Evidence to Verify |
| --- | --- |
| Did the author document how conflicts were resolved? | PR comments, commit messages, and Files changed edits. |
| Did reviewers inspect new code after merge/rebase? | Activity/Review status and explicit confirmation when needed. |
| Are any **Changes requested** or open tasks remaining? | Merge checks sidebar and Tasks list. |
| Are approvals still valid on the latest commit? | Repo/project approval reset policy; current approval count. |
| Does the merger hold right permissions on destination? | Branch restrictions, repository/project permissions. |
| Was the PR ever a Draft? | Switched to **Ready for review**; drafts cannot merge. |

**Cleared merge conflicts do not mean reviews are complete.** After source updates, some policies reset approvals or call for additional review if the diff changed; check actual PR status rather than relying on older email notifications.

### 9.4. Verify CI on New Commits and Integrated Results

Verification layers:

1. **Source branch CI:** tests the latest commits on source post-conflict resolution.
2. **PR build/merge checks:** checks build statuses linked to the **latest commit** per repo rules.
3. **Integration result check:** tests projected code when source merges into **latest destination**, essential for catching semantic conflicts.
4. **Release-specific tests:** migrations, contract tests, permission tests, smoke tests, rollout/rollback per risk level.

A green pipeline on `feature` from before `main` advanced **does not guarantee** tests stay green after merging. If source already merged latest destination and passed tests, the evidence is much stronger, though destination could still advance before clicking Merge.

**Never paste credentials/secrets into comments or logs** when providing pipeline evidence. Especially with self-hosted runners, restrict private repo access, caches, and environment variables, and never trigger production deploys just to test conflict fixes.

### 9.5. Choosing the Right Merge Strategy

| Merge Strategy | General Behavior | Considerations |
| --- | --- | --- |
| **Merge commit** | Keeps source commits and creates a destination merge commit as needed. | Preserves branch traceability; may include destination-sync merge commits on source. |
| **Fast-forward** | Advances destination only when history allows; no merge commit. | Source branch generally must already contain latest destination commits. |
| **Squash** | Collapses source changes into one resulting commit on destination. | Destination SHA differs from source commits; can confuse dependent PR diffs. |
| **Rebase + merge/fast-forward** | Bitbucket replays commits server-side during merge. | Post-merge SHAs differ; does not necessarily rewrite the PR's source branch. |

Pick the strategy in the **Merge pull request dialog** per repository policy; never swap strategies to dodge checks or hide unwanted commits. With stacked/dependent PRs, squashing can complicate diffs and commit graphs on follow-up PRs; check each dependent PR individually.

Source: [Atlassian — Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/).

## 10. Merge Checks and Branch Restrictions: Two Different Protection Layers

**Branch restrictions** decide **who** may push, merge, or alter branches per policy. **Merge checks** evaluate **conditions** that must be met before merging.

| Common Check | Purpose | When Destination Just Updated |
| --- | --- | --- |
| **Minimum approvals** | Enough qualified reviewers signed off. | Confirm approvals remain valid after source update. |
| **No changes requested** | Zero blocking change requests. | Check comments about newly resolved conflict areas. |
| **No unresolved tasks** | Mandatory items addressed. | Do not auto-resolve just because code compiles. |
| **Successful builds on latest commit** | Valid CI result on newest source commit. | Re-test after merging destination into source or updating source. |
| **Maximum commits behind destination** | Limits how far behind source can fall. | Re-check threshold after destination advances. |
| **Allowed merge users/groups** | Merger is authorized for destination branch. | Verify actual account and project/repository permissions. |

**Plan-based enforcement:** Per Atlassian, merge checks can be **recommended/warning** only; **Prevent a merge with unresolved merge checks** to enforce blocking requires **Premium**. If a PR shows warnings yet remains mergeable, inspect the **current config/plan** instead of assuming checks were illegally bypassed.

**Critical limitation:** Atlassian also notes cases where a merge commit created locally and pushed straight to destination causes a PR to be marked Merged via the commit graph **even though UI merge checks failed**. Thus, to enforce PR workflows, **restrict direct pushes to destination** using branch restrictions rather than relying on merge checks alone.

Sources: [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) and [Why a pull request is merged despite failing merge checks](https://support.atlassian.com/bitbucket-cloud/kb/why-a-pull-request-is-merged-despite-failing-the-merge-checks/).

## 11. When Multiple PRs Compete for Destination: Merge Queues

In repositories with many PRs targeting `main`, individually green PRs can still break the branch once merged sequentially. **Merge queues** in Bitbucket Cloud test **projected merge results** against the latest destination and earlier queued changes.

Per current Atlassian documentation:

- Requires **Standard or Premium plan**, Bitbucket Pipelines enabled, and a matching `merge-queues` section in `bitbucket-pipelines.yml`.
- **Repository admin** creates and manages queues at **Repository settings → Workflow → Merge queues**.
- Each queue specifies a **target branch** and supported merge strategy; admin activates the queue after configuring the pipeline.
- Once a PR passes merge checks, authorized users click **Add to Merge Queue** (instead of direct Merge when the queue is active).
- Bitbucket builds a **merge result commit** to test PRs in order; when builds pass and conditions still hold, destination updates.
- On conflict or build failure, the PR is removed from the queue and **stays Open** for the author to fix. Subsequent PRs depending on it may be re-evaluated.

~~~mermaid
flowchart LR
    P1["PR #57 reviewed"] --> Q["Merge queue: main"]
    P2["PR #58 reviewed"] --> Q
    Q --> R["Build merge result in order"]
    R --> B{"Build/checks pass?"}
    B -- "Yes" --> M["Update main"]
    B -- "No / conflict" --> O["PR stays Open; fix and retry"]
~~~

**Merge queues do not replace resolving conflicts or reviews.** They provide ordered integration testing, narrowing the window in which destination can shift between testing and merging. If a repository **has not enabled a queue**, apply the fetch/check/test/merge workflow with coordination among authorized operators.

Source: [Atlassian — Manage pull requests with merge queues](https://support.atlassian.com/bitbucket-cloud/docs/manage-pull-requests-with-merge-queues/).

## 12. Final Pre-Merge Verification Checklist

Use this checklist for PRs whose conflicts were just resolved or whose destination just received new commits.

| Category | Question | Acceptance Criterion |
| --- | --- | --- |
| **Identity** | In the right repo/PR/author with destination merge rights? | Workspace, repo, ID, and account match. |
| **Source/Destination** | Are source and destination branches accurate? | Not mis-targeted to another `main`/`develop`. |
| **Destination freshness** | Latest destination SHA fetched/checked? | Not relying on stale destination commits after updates. |
| **Conflict status** | Any unmerged files or conflict warnings left? | Clean Git status; PR reports zero unresolved conflicts. |
| **Resolution review** | Reviewers/domain owners checked the reconciled code? | Desired changes from both branches intentionally kept or removed. |
| **Diff/Commits** | Any out-of-scope files or commits? | Clean diff, especially configs, migrations, and permissions. |
| **Functional tests** | Appropriate tests ran on integrated code? | Build/unit/integration/contract/security tests pass per risk. |
| **CI latest commit** | Pipeline/runner ran on the latest relevant commit? | Valid status; no stale logs/builds from older commits. |
| **Reviewers/Tasks** | Approvals and tasks still valid? | Meets checks per actual settings. |
| **Merge policy** | Branch restrictions/merge checks met and enforced? | Authorized merger; no skipping process for speed. |
| **Merge strategy** | Strategy agreed by the team? | Does not alter commit history unexpectedly. |
| **Operations** | Release notes, feature flags, rollback, or post-merge monitoring needed? | Clear owner and post-merge follow-up steps. |

### Pre-Merge Sign-Off Sheet

~~~text
Repository / PR: ...
Source -> Destination: ...
Checked destination SHA: ...
Post-resolution source SHA: ...
Conflict type: Text / Rename / Modify-delete / Semantic / None
Resolution method: Merge destination into source / Rebase / Sync / Queue / ...
Key conflicted files and reconciliation decisions: ...
Git verification commands and output: ...
Tests/lint/build run on which commit: ...
Pipeline result and PR link: ...
Reviewers/approvals/tasks verified: ...
Merge checks: Recommend / Enforce / Queue / N/A
Authorized merger: ...
Timestamp destination last re-checked: ...
Remaining risks / post-merge verification plan: ...
~~~

If any critical item cannot be verified, mark **BLOCKED/NOT RUN** with an owner rather than guessing "PASS."

## 13. Handling Errors and Edge Cases

| Error / Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Bitbucket reports conflict; Merge button disabled | Git cannot auto-merge both branches. | Fetch; merge destination into source; fix and push source; refresh PR. |
| `git merge` reports "You have not concluded your merge" | Earlier merge still unfinished. | Check `git status`, resolve files and `git merge --continue` or abort cleanly. |
| `git merge` reports local changes would be overwritten | Unmanaged edits in working tree/index. | Commit/save safely per workflow before merging; never blindly `reset --hard`. |
| Shows "behind" with no conflict | Destination moved ahead without syntactic overlap. | Check policy, sync if needed, run integration tests, verify destination SHA. |
| `git diff --name-only --diff-filter=U` empty yet app fails | Zero Git conflicts, likely semantic conflict. | Inspect contracts, integration tests, and destination changes. |
| `git push` to source fails non-fast-forward | Remote source got new commits or local history rewrote. | Fetch, inspect `git log --left-right`, coordinate; never force-push blindly. |
| Rebase hits conflicts repeatedly | Multiple commits replayed onto new base. | Fix commit-by-commit, `git add`/`git rebase --continue`; abort if unsafe. |
| Picking `--ours` in rebase dropped feature code | `ours`/`theirs` flip meaning in rebase vs. merge. | Inspect stages/commits and restore right code; avoid whole-side shortcuts. |
| PR conflict gone yet approvals disappeared | Source update triggered approval reset policy. | Request re-review on new code; verify current checks. |
| Pipeline green yet merge stays blocked | Another check failed, branch behind, missing permission, or Draft PR. | Inspect merge checks, tasks, branch restrictions, source/dest. |
| PR merged despite warning checks | Checks set to advisory or direct push path exists. | Check plan/enforcement and restrict direct pushes. |
| Merged locally and pushed straight to `main` | Bypassed PR workflow; may auto-mark PR Merged. | Never resolve conflicts this way; audit and handle per incident governance. |
| PR diff shows already squash-merged code | Source and destination graphs have different SHAs. | Analyze history/merge-base; cleanly drop duplicate commits or open fresh PR. |
| Generated/lockfile conflicts recur | Source/dependency inputs unaligned. | Reconcile inputs first, then regenerate via project-approved tool/version. |
| Queue ejected PR after build failure/conflict | Merge result unsafe per queue. | Read queue logs, update source/dest, re-test, and re-queue when eligible. |
| Immediately after checking, `main` got a new commit | Race condition with another PR. | Refresh PR, fetch new SHA, rerun impacted tests; use merge queue if available. |

### When Security Risks Are Involved

If conflicts touch secrets, write permissions, pipeline policies, webhook credentials, artifacts, IAM, or production data migrations, prioritize **halting the merge and involving the proper owner**. Never paste tokens into PRs to diagnose; never broaden permissions or disable merge checks just to turn the Merge button green. Discovering committed secrets triggers incident response: revoke/rotate credentials and inspect history propagation.

## 14. Lab: Two PRs Editing the Same Code Block

**Lab context:** Private repo `training-team/checkout-lab` with `main`. Two participants hold permissions to create branches and PRs; one PR updates retry policy while the other adds idempotency. Never use a production repository.

### Part A — Create a Controlled Conflict

1. Instructor prepares a shared commit on `main` containing `src/retry.js` with `const retries = 2;`.
2. From that commit, create two branches: `feature/QA-101-retry-policy` and `feature/QA-102-idempotency`.
3. On the first branch, change it to `const retries = 3;`, commit, push, and open a PR into `main`.
4. On the second branch, change **the exact same line** to `const retries = 1;`, commit, push, and open a PR into `main`.
5. Reviewers inspect both PRs. An authorized user merges the first PR per lab policy so `main` advances; the second PR should now report a conflict.

These setup/merge steps belong strictly to the lab repo. If `main` in the lab changed unexpectedly, pause and investigate rather than force-resetting to recreate the scenario.

### Part B — Resolve the Conflict on the Second Branch

In an authorized clone:

~~~bash
git fetch origin
git switch feature/QA-102-idempotency
git pull --ff-only origin feature/QA-102-idempotency
git merge origin/main
git status
git diff --name-only --diff-filter=U
~~~

Open `src/retry.js` and inspect both sides; learners **must not pick 1 or 3 by personal whim**, but justify the right combined resolution using the lab's engineering requirements and add tests if needed. Once reconciled:

~~~bash
git add src/retry.js
git diff --check
git status
git merge --continue
git push origin feature/QA-102-idempotency
~~~

Afterward, inspect the second PR to confirm the conflict warning cleared. If a conflict still shows, check whether the destination branch moved again.

### Part C — Re-Verify Destination and Review Results

1. Fetch again and record latest `origin/main` and source SHAs.
2. Compare `git diff --stat origin/main...origin/feature/QA-102-idempotency` against the PR Diff.
3. Run the lab's unit/integration tests on the integrated state; if the lab has CI, inspect the **latest commit build**.
4. Record reviewers, approvals, tasks, branch restrictions, and active merge checks.
5. Confirm source/destination and intended merge strategy; merge only when lab conditions pass.
6. Post-merge, verify final code on `main` and PR status **Merged**. If the lab uses a merge queue, queue the PR instead of merging directly per lab configuration.

### Part D — Theoretical Comparison with Rebase

On paper or on a **private, unshared test branch**, describe what happens if `git merge origin/main` is replaced by `git rebase origin/main`:

- Which commit SHAs change and why?
- Why can `ours/theirs` confuse newcomers?
- Why should `--force-with-lease` not be the default on multi-user branches?
- Which reviews/builds/checks must be re-verified after the source update?

**Running a force-push is not required** to complete this lab.

### Lab Report Template

~~~text
Workspace / Repo / PR: ...
Source -> Destination: ...
Destination SHA at PR creation: ...
Destination SHA after first PR merged: ...
Conflict type: ...
Conflicting file/section: ...
Reconciliation decision and rationale: ...
Git commands run and status: ...
Source SHA post-resolution: ...
Destination SHA when preparing to merge: ...
Diff/commits inspected: Yes / No
Tests on integrated result: PASS / FAIL / NOT RUN
Pipelines/merge checks/reviewers: ...
Merge strategy / merge queue: ...
PR outcome: Merged / Open / Blocked
Evidence and next action: ...
~~~

### Evaluation Criteria

| Criterion | Passing Standard |
| --- | --- |
| **Correct branches** | Evidence of source/destination and SHAs at verification time. |
| **Git safety** | No direct writes to protected branches; no reset/force to hide conflicts. |
| **Conflict resolution** | Reads markers, stages resolved files, completes merge, and explains logical decision. |
| **Semantic awareness** | Understands why conflict-free merges still need integration tests. |
| **Pre-merge checks** | Re-verifies latest destination, diff, tests, approvals, and merge checks. |
| **Collaboration** | Reviewers and owners confirm impacted changes rather than unilaterally overriding others' code. |
| **Traceability** | Reports actual outcomes and remaining gaps instead of assuming PASS. |

## 15. Key Takeaways

- **Merge conflicts** occur when Git cannot auto-combine changes; **branch behind** simply indicates missing newer destination commits; **semantic conflicts** can still exist even when Git merges cleanly.
- To preserve the PR workflow, typically **merge destination into source**, resolve conflicts on source, test, and **push source**—do not push directly to destination.
- Use `git status`, `git diff --name-only --diff-filter=U`, and 3-way views to reconcile; verify business logic rather than blindly accepting `ours/theirs`.
- **Rebasing rewrites commit SHAs** and carries risk on shared branches; `--force-with-lease` is not a default repair tool.
- Before merging, **fetch/re-check destination SHA**, inspect the PR diff, latest-build status, reviewers/tasks, branch restrictions, and merge checks.
- **Merge checks can warn or enforce**; preventing bypasses requires pairing them with branch restrictions limiting direct pushes.
- For busy repos with concurrent PRs, **merge queues** (when enabled and configured) validate merge results in order; human review and conflict fixes remain required.

## Official References

- [Atlassian — Resolve merge conflicts](https://support.atlassian.com/bitbucket-cloud/docs/resolve-merge-conflicts)
- [Atlassian — Merge a pull request in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request-in-bitbucket-cloud/)
- [Atlassian — Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/)
- [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/)
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Atlassian — Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/)
- [Atlassian — Manage pull requests with merge queues](https://support.atlassian.com/bitbucket-cloud/docs/manage-pull-requests-with-merge-queues/)
- [Atlassian — Why a pull request is merged despite failing merge checks](https://support.atlassian.com/bitbucket-cloud/kb/why-a-pull-request-is-merged-despite-failing-the-merge-checks/)
- [Git — git-merge](https://git-scm.com/docs/git-merge)
- [Git — git-rebase](https://git-scm.com/docs/git-rebase)
- [Git — git-diff](https://git-scm.com/docs/git-diff)
