# Choosing the Right Source Branch, Destination Branch, and Comparison Scope When Creating a Pull Request in Bitbucket Cloud

When creating a **pull request (PR)**, two questions must be answered accurately: **"Which branch holds the changed code?"** and **"Which branch does the team want to bring the changes into?"**. Selecting the wrong *source branch* or *destination/target branch* can cause a PR to include too many commits, omit changes that need review, or propose merging code into a branch that violates the release workflow.

This lesson belongs to the **Pull request** chapter of the **COLLABORATION_BITBUCKET** module. In Bitbucket Cloud, choosing the right branch pair is the foundation for code review, merge checks, branch restrictions, Pipelines, and team release operations. The content focuses on **setting up and verifying PR scope**; approval actions, merging, and detailed CI/CD configuration are covered in subsequent lessons.

> **Context:** This lesson uses Bitbucket Cloud and the Git CLI. All workspace, repository, branch, and source code examples are hypothetical. Button labels and diff display may vary depending on UI or product configuration; always inspect the **Commits** and **Diff/Files changed** tabs of the actual PR.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **source branch** from **destination branch** and correctly read the direction `source → destination`.
- Choose a destination branch suited for `main`, `develop`, `release/*`, or `hotfix/*` workflows.
- Verify **source/destination repositories** when creating a PR from a fork.
- Understand the difference between **commits present in source but missing from destination** and the **diff of changes to be reviewed**.
- Use `git log`, `git diff`, and `git merge-base` to inspect scope before opening a PR.
- Handle scenarios where a PR is empty, includes unexpected commits, is overly broad, or targets the wrong destination branch.
- Write a PR description so reviewers know the exact change scope and verification method.

## 2. Which Two Endpoints Does a Pull Request Connect?

A PR is a proposal to bring changes from a **source branch** into a **destination branch**. Shorthand notation:

```text
<source repository>:<source branch>
               → <destination repository>:<destination branch>
```

| Component | Question to Answer | Example |
| --- | --- | --- |
| **Source repository** | Which repository contains the proposed commits? | `acme-dev/portal-api` |
| **Source branch** | Which branch contains the PR author's work? | `feature/validate-order` |
| **Destination repository** | Which repository will receive the changes after merge? | `acme-dev/portal-api` |
| **Destination branch** | Which branch will receive the changes? | `develop` |
| **Commits and diff** | What is the reviewer actually being asked to inspect? | Two commits updating order validation and tests |

Correct example:

```text
Source:      acme-dev/portal-api  : feature/validate-order
Destination: acme-dev/portal-api  : develop
Result:      Propose bringing code from feature/validate-order into develop
```

**Never infer the destination branch solely from the source branch name.** A `feature/*` branch might need a PR into `develop`, `main`, or a dedicated integration branch depending on team rules. A PR does not automatically know your business requirement.

### Merge Direction Diagram

```mermaid
flowchart LR
    A["Source\nfeature/validate-order"] -->|"Propose merging changes via PR"| B["Destination\ndevelop"]
    C["Reviewer"] -->|"Reads commits and diff"| A
    D["Merge checks / Pipelines"] -. "Checked per configuration" .-> B
```

The arrow indicates **the intent to merge code**. Before merging, commits on the source are not necessarily on the destination. After merging, how they appear on the destination depends on the merge strategy—such as merge commit, squash, or fast-forward/rebase—used by the team.

## 3. Choosing the Destination Branch Based on Task Goal

Names like `main`, `develop`, or `release/1.8` are **conventions**, not mandatory Bitbucket rules. Follow the branching model agreed upon for your actual repository.

| Scenario | Typical Source | Usually Appropriate Destination | Needs Confirmation |
| --- | --- | --- | --- |
| Building a feature for the active development release | `feature/add-search` | `develop`, or `main` in trunk-based development | Where does the team integrate daily work? |
| Fixing a bug before release | `fix/order-total` | `develop` or the active release branch | Which version needs the fix? |
| Emergency fix for an already released version | `hotfix/login-timeout` | Release branch in use, e.g., `main` or `release/1.8` | Does the fix also need to be merged back into `develop` afterward? |
| Preparing a version release | `release/1.8` | Primary release branch per workflow | Are there special rules for release PRs and tags? |
| Documentation or examples in a trunk-based project | `docs/update-guide` | `main` if that is the default integration branch | Are reviewers/merge checks required like source code? |
| Making a small PR dependent on an unmerged PR | `feature/payment-ui` | `feature/payment-api` (dependent PR), then adjust flow per team process | Do reviewers understand this is a stacked PR chain? |

Example: The team releases `v1.8` from `release/1.8`. If a bug fix is needed **only** in this version, create PR `hotfix/v18-validation → release/1.8` rather than picking `main` simply because Bitbucket pre-selects it by default. After verifying the fix, the team decides how to propagate the change to the remaining branches so the fix is not lost in future versions.

### Before Picking a Destination, Answer Three Questions

1. **Which version or environment needs the code?** A hotfix for a release differs from a feature in active development.
2. **Which branch is the team's primary integration branch?** Never assume every repository uses `main` or every team uses Git Flow.
3. **Am I preparing a PR that depends on another PR?** If the source was branched off an unmerged feature branch, targeting `main` directly could pull another developer's work into your PR scope.

## 4. What Does a PR's "Comparison Scope" Mean?

There are **two key sets of information** during review:

- **Commit list:** commits present in the source history that the destination does not yet have within the evaluated scope.
- **Diff / Files changed:** source code content changes that the reviewer must inspect when integrating source into destination.

These two sets **are not identical**: multiple commits may edit and revert the same line so the final diff only shows the net change; a merge commit may bring in many commits; squash/rebase can cause hashes and commit lists to differ from the original branch history.

### Git Graph Example

```text
                   F1 --- F2    feature/validate-order (source)
                  /
A --- B ---------- C --- D     develop (destination)
      ^
      closest common ancestor (merge-base)
```

In the diagram, the source branch split off at `B`; `develop` continued with `C` and `D`. Reviewers typically want to see the **F1 + F2** work proposed for `develop`, while recognizing that the destination has separate new changes of its own.

With the Git CLI, distinguish:

```bash
# Commits reachable from source but not reachable from destination
git log origin/develop..origin/feature/validate-order --oneline

# Diff of source relative to the merge-base of the two branches
git diff origin/develop...origin/feature/validate-order

# Direct comparison between the final states of the two branches
git diff origin/develop origin/feature/validate-order
```

**Do not reverse the two endpoints in the comparison:** with `git diff A...B`, Git compares **merge-base(A, B) → B**. Writing `source...destination` shows changes made on the destination since the common ancestor, defeating the goal of inspecting source changes.

### Distinguishing `..` and `...` in Git

| Command | Result | When to Use? |
| --- | --- | --- |
| `git log A..B` | Commits in `B` that `A` does not have (reachable set). | View commits unique to the source when setting `A=destination`, `B=source`. |
| `git log A...B` | Commits belonging to **one of the two branches** but not both. | See how both sides diverged; use `--left-right` to distinguish sides. |
| `git diff A B` or `git diff A..B` | Direct difference between the two code trees at `A` and `B`. | Compare final states, including differences introduced as destination advanced. |
| `git diff A...B` | Difference from **merge-base(A, B)** to the code tree at `B`. | Estimate changes contributed by the source branch since branching off. |
| `git merge-base A B` | Find a best common ancestor of two commits/refs. | Identify the common point to explain diff scope. |

In complex histories there may be **multiple best merge-bases**; `git diff A...B` can fail if no single suitable merge-base exists. In that case, inspect the commit graph and comparison strategy. These commands describe the **Git CLI**; how Bitbucket Cloud selects and renders diffs may have specific handling, so **final conclusions about PR scope must be based on the actual review screen**.

### Why Can `git diff destination source` Be Misleading?

Suppose since common ancestor `B`, `develop` added `docs/operations.md`, while the feature branch has not yet pulled in that change. Running `git diff origin/develop origin/feature/validate-order` may show that documentation file as if it were "deleted" in the source state relative to the destination. Yet the feature author **did not necessarily delete the file**: the two branches simply have different trees.

To review what the feature changed since branching off, use `git diff destination...source` and cross-check against the PR's **Diff/Files changed**. To determine whether the two branches can merge safely, also evaluate new changes on the destination, check for conflicts, and run tests.

## 5. Creating a PR with the Correct Source and Destination in Bitbucket Cloud

Suppose you have committed and pushed `feature/validate-order` to repository `acme-dev/portal-api`. Standard steps:

1. Open Bitbucket Cloud and navigate to the right **workspace** and **repository**.
2. Select **Pull requests → Create pull request** (or the corresponding PR creation action on the branch page).
3. In the branch selector, confirm **Source repository / Source branch** is `acme-dev/portal-api` / `feature/validate-order`.
4. Confirm **Destination repository / Destination branch** is `acme-dev/portal-api` / `develop`; Bitbucket may prefill a destination branch, but you must still verify it.
5. Inspect the **Commits** and **Diff/Files changed** preview if the form provides one, or inspect on the PR immediately after creation. If unrelated files or commits appear, stop and recheck the branch pair.
6. Fill in **title**, change description, business rationale, testing method, related issues, and reviewers per team convention.
7. Create the PR, reopen the PR page, and verify **both branch endpoints, commit count, changed file count, and check statuses**.

If the PR creation UI does not display the full diff, check beforehand using the Git CLI per Section 6. Do not click Merge just because the button is available; wait for reviews, CI results, and merge checks required by the repository.

### Recording the Direction Clearly in Title/Description

```text
PR: fix(api): validate order payload

Source:      feature/validate-order
Destination: develop

Purpose:
- Reject order payloads missing a product ID.
- Add unit tests for missing product ID cases.

Scope:
- src/orders/validate.ts
- test/orders/validate.spec.ts

Out of scope:
- No changes to database schema or public API.

Verification:
- Ran relevant unit tests.
- Asking reviewers to verify the empty order case.
```

For security-related PRs, avoid pasting credentials, customer data, or sensitive information into the description or screenshots.

## 6. Checking Branch Pairs and Scope with Git Before Creating a PR

The commands below assume **both source and destination belong to the `origin` remote**. Run them inside a Git directory with access:

```bash
# Verify the current repository and working status
git remote -v
git status

# Fetch latest branch state on Bitbucket
git fetch origin
git branch -r

# View commits present only on source
git log origin/develop..origin/feature/validate-order --oneline

# Summarize files changed on source since common ancestor
git diff --stat origin/develop...origin/feature/validate-order
git diff --name-status origin/develop...origin/feature/validate-order

# Read detailed diff
git diff origin/develop...origin/feature/validate-order
```

If `origin/feature/validate-order` does not appear after `git fetch`, the branch may not have been pushed yet or the branch/remote name may be wrong. Check local branches:

```bash
git branch --show-current
git branch -vv
```

Once you have **confirmed you are on the right feature branch** and have push permission:

```bash
git push -u origin feature/validate-order
```

**Note:** A PR is based on commits pushed to the remote repository. Changes existing only in the working tree, staging area, or unpushed local commits **are not included in the PR**.

### Viewing Commits Present Only on Destination

```bash
# Commits belonging to only one side: < is destination, > is source
git log --left-right --oneline origin/develop...origin/feature/validate-order

# Identify common ancestor for comparison
git merge-base origin/develop origin/feature/validate-order
```

If you see many commits only on the destination, evaluate whether the source is missing important updates. It is not always necessary to rebase or merge destination into source for every PR; follow team workflow, especially when a feature branch is shared by multiple people.

### Limitations of Local Checks

- `git fetch origin` updates refs according to the current fetch configuration; if a fork uses a different remote or a branch is not fetched, `origin/*` names may not exist.
- The Git CLI shows commits/diffs for the refs you currently have locally; meanwhile a Bitbucket PR can update whenever **source or destination HEAD moves**.
- Diffs do not automatically catch every integration issue: conflicts, test failures, environment configuration differences, or branch rules must be verified separately.
- If source and destination **share no common history**, `git merge-base` may return nothing and the three-dot syntax cannot be used as shown; investigate the branch origin before opening the PR.

## 7. Pull Requests from a Fork: Two Repositories, Two Branches

An external contributor may create a **fork** of the upstream repository, modify code on the fork, and propose merging it into upstream. In this case you must check both the **repository** and the **branch**, because the same names like `main` or `feature/*` can exist in multiple repositories.

```text
Source repository:      an-dev/portal-api-fork
Source branch:          feature/validate-order
Destination repository: acme-dev/portal-api
Destination branch:     main
```

If two local remotes are configured:

```bash
git remote -v
# origin   -> your fork
# upstream -> original repository

git fetch origin
git fetch upstream

git log upstream/main..origin/feature/validate-order --oneline
git diff --stat upstream/main...origin/feature/validate-order
```

The names `origin` and `upstream` are **conventions**, not mandatory. Always inspect `git remote -v` before running commands; never copy commands assuming `origin` always points to the original repository.

**Security when reviewing from a fork:** Code from a fork may be untrusted, especially when triggering Pipelines, accessing runners, or running scripts in environments with secrets. Do not automatically grant tokens/secrets to unreviewed code; follow organizational CI/CD policies. A PR creator from a fork typically lacks direct push rights to the destination, but can submit changes via PR if the repository permits.

## 8. Dependent Branches and Overly Broad PRs

Suppose An creates `feature/payment-api` from `develop`. Before An's PR is merged, Binh creates `feature/payment-ui` **from An's branch** because the UI needs the new API:

```text
develop:             A --- B
                           \
payment-api:                C --- D
                                   \
payment-ui:                         E --- F
```

If Binh opens `feature/payment-ui → develop`, the PR may include **C, D, E, F**: both An's API and Binh's UI. That is a **dependent PR**, yet UI reviewers may not want to re-review the API code.

There are two ways to organize this (depending on workflow and current UI capabilities):

- **Stacked PR:** Binh temporarily sets destination to `feature/payment-api`, focusing the proposed review scope on **E, F**. Once An's PR is merged, Binh updates the branch or adjusts the destination if the platform and team rules allow, and then **re-inspects the entire diff**.
- **Independent PR:** Separate out UI parts that can function independently from An's branch, or wait for the API to merge into `develop` and branch off `develop`. The goal is to put into the PR the exact scope reviewers can understand and verify.

If you need to change the destination after opening a PR, verify the current PR editing capabilities and your permissions in Bitbucket Cloud. When editing safely is not possible, you can close the incorrect PR and open a new one; notify reviewers so discussions are not lost. Changing the destination can significantly alter the commit list and diff, so **the scope must be re-reviewed**, not just treated as changing a label.

## 9. Branch Selection Errors and How to Diagnose Them

| Symptom on the PR | Possible Cause | Resolution |
| --- | --- | --- |
| PR meant to put a hotfix into `release/1.8` has destination `main`. | UI pre-selected the default branch or creator did not verify release target. | Check release goal, choose the right destination, recheck diff/PR before requesting review. |
| PR contains dozens of unrelated commits. | Source was branched from another unmerged branch, or wrong destination was chosen. | Use `git log destination..source` and `git diff destination...source`, inspect branch point. |
| PR has no commits or no changes to review. | Selected the same branch; commits not pushed; source already merged; or equivalent changes already applied. | Check Source/Destination, `git branch -vv`, `git log`, then push valid commits if missing. |
| Diff shows deleting a file that source never deleted. | Using two-tree comparison `git diff destination source`; destination has a new file source lacks. | Check three-dot diff from merge-base and the PR Diff tab; do not assume source deleted the file. |
| PR shows conflicts after destination changed. | Both branches modified conflicting lines or source is incompatible with new updates. | Inspect conflicts, follow team procedure to update source, rerun tests and review. |
| PR from fork targets personal repo instead of organization repo. | Wrong **destination repository** chosen. | Verify both workspace/repo and target branch, then edit or reopen PR in the right target. |
| Secret file or unrelated code appears in diff. | Committed wrong file, shared branch with other changes, or branched from wrong base. | Stop review/merge, handle secret per policy, separate commits/branches properly, then update PR. |
| PR is approved but cannot be merged. | Merge checks, branch restrictions, failed build, or conflicts. | Check review status, Pipelines, and permissions on the right destination; do not bypass policies. |

### 5-Step Process When a PR Looks Wrong

1. **Re-read all four fields:** source repository, source branch, destination repository, destination branch.
2. **Read the Commits tab** to spot unexpected or missing commits.
3. **Read the Diff/Files changed tab** to catch out-of-scope files and sensitive data.
4. **Cross-check with the Git CLI** against the exact two remote branches, verifying merge-base and dependency history.
5. **Fix the branch/PR per team workflow**, confirm the new scope, and notify reviewers if the change is significant.

## 10. Checklist Before Sending a PR to Reviewers

- [ ] I have confirmed the correct **workspace/repository**, especially when using a fork.
- [ ] The source branch actually contains the commits to review and has been fully pushed to Bitbucket.
- [ ] The destination branch matches the intended **product release** or integration workflow.
- [ ] The PR displays the expected **source → destination** direction.
- [ ] The commit list contains no commits from other people outside the agreed scope.
- [ ] The diff contains no auto-generated files, logs, private keys, tokens, or unintended customer data.
- [ ] The number of files/commits fits the task description; if the PR is large, the reason is explained or it has been split.
- [ ] Checked recent changes on destination, conflicts, and relevant tests.
- [ ] Title/description clearly state purpose, scope, verification, and what is out of scope.
- [ ] Appropriate reviewers are invited, and branch restrictions/merge checks/Pipelines are respected.

## 11. Lab Exercise: Choosing Branches and Verifying Scope

**Hypothetical Context:** Repository `acme-dev/portal-api` has three branches: `main` (currently released version), `develop` (integrating new features), `release/1.8` (preparing for release). You are assigned to fix an auth bug for `1.8` and develop search for the next version.

### Part A — Choose Source and Destination

For each request, write down the `source → destination` pair and explain why:

1. An authentication bug fix must go into `1.8`; the code is on `hotfix/v18-auth`.
2. A search feature is being developed on `feature/search-api`; the team integrates new features into `develop`.
3. A contributor uses fork `lan-dev/portal-api` and branch `docs/improve-readme`; wants to propose documentation fixes for `acme-dev/portal-api` on `main`.
4. Branch `feature/ui-new` was created from `feature/api-new`, which is not yet merged; reviewers only need to see the UI part.

### Part B — Verify with Git

In a practice repository with corresponding source and destination, run (replacing `develop`, `feature/search-api` with actual names):

```bash
git fetch origin
git log origin/develop..origin/feature/search-api --oneline
git log --left-right --oneline origin/develop...origin/feature/search-api
git merge-base origin/develop origin/feature/search-api
git diff --stat origin/develop...origin/feature/search-api
git diff --name-status origin/develop...origin/feature/search-api
```

Record: **which commits exist only in source**, **whether destination has separate commits**, **the closest common ancestor**, and **which files appear in the diff**. Compare with the Commits and Diff/Files changed tabs on Bitbucket. You do not need to merge or rewrite history to complete this exercise.

### Check Questions

1. Why can `feature/search-api → main` be wrong when the team requires all features to go into `develop`?
2. What is the difference between `git log A..B` and `git diff A...B`?
3. Can a PR have no changes even if the local working tree contains many new files? Why?
4. When destination gains additional commits after a PR is opened, how can the scope and mergeability change?
5. In a fork scenario, why must you verify both source repository and destination repository?
6. If a PR includes commits from an unmerged base feature, what can you do to narrow the review scope?

**Suggested Answers:** (1) Wrong integration target, bypassing team testing/review workflow; (2) `log A..B` lists commits in B missing from A, while `diff A...B` compares content from merge-base to B; (3) Yes, a PR only reflects pushed commits, not uncommitted/unpushed local files; (4) It can change the merge-base/diff display, introduce conflicts, or require rerunning CI; (5) To avoid sending changes to a personal fork or unintended branch; (6) Use a stacked PR targeting the base branch or split into an independent branch per workflow.

## 12. References

- [Atlassian Bitbucket Cloud — Create a pull request](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request/): workflow for creating and selecting branches for a PR.
- [Atlassian Bitbucket Cloud — Pull requests](https://support.atlassian.com/bitbucket-cloud/docs/pull-requests/): documentation on review, activity, and PR workflows.
- [Git — git-diff](https://git-scm.com/docs/git-diff): comparing two trees and the meaning of `A...B`.
- [Git — git-log](https://git-scm.com/docs/git-log): filtering commits by reachable sets and symmetric difference.
- [Git — git-merge-base](https://git-scm.com/docs/git-merge-base): finding the common ancestor of two branches.
- [Git — gitrevisions](https://git-scm.com/docs/gitrevisions): explaining `..`, `...`, parent, and ref syntax.

## Summary

A proper PR starts with **source repository + source branch** targeting **destination repository + destination branch** according to integration or release needs. Before inviting reviewers, inspect **commits** and **diff**, cross-check with `git log destination..source` and `git diff destination...source` when needed, and verify again in Bitbucket Cloud. These steps help reviewers stay focused on the right change scope, reduce wrong-branch merges, avoid pulling in unintended commits, and support safe code review, merge checks, and CI/CD workflows.
