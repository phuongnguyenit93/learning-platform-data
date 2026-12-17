# Creating a Pull Request Within the Same Repository or From a Fork

In Bitbucket, a **pull request (PR)** is a proposal to merge changes from a *source branch* into a *destination branch*, accompanied by the changed content, discussions, tests, and reviewer decisions. Code authors can create a PR through **two common collaboration patterns**: creating a branch in the **same repository** or creating a branch on a **fork**—a repository copied via the fork mechanism that maintains a relationship with the upstream repository. Both approaches use Git and the review workflow, but they differ in push permissions, where branches live, and how synchronization works.

This lesson belongs to the **Pull request** chapter of the **`COLLABORATION_BITBUCKET`** module. The goal is to help teams collaborate across workspaces, repositories, branches, PRs, and code reviews, while understanding the impact of access permissions, merge checks, Bitbucket Pipelines, webhooks, runners, and security when proposing changes prior to release.

> **Scope:** Examples focus on **Bitbucket Cloud**. Button labels and fork/PR creation policies may vary by version, repository permissions, workspace settings, and repository visibility (private/public). Bitbucket Data Center supports PRs from forks, though UI and permission settings differ; verify against your actual environment. All workspace, repository, branch, and commit names in this lesson are illustrative examples.

## 1. Lesson Objectives

After this lesson, learners will be able to:

1. Explain the difference between an internal same-repository PR and a PR from a fork.
2. Choose the appropriate workflow based on `read`/`write` permissions and member vs. external contributor roles.
3. Practice creating branches, committing, pushing, and opening a PR with the right source/destination repositories.
4. Configure `origin` and `upstream` when working on a fork; update branches when the upstream repository changes.
5. Read and handle PR checks, reviewer requests, merge conflicts, and Pipelines security restrictions for untrusted code.
6. Identify common issues such as selecting the wrong destination branch, lacking push permission, outdated forks, or pipelines not running.

## 2. Understand Three Concepts Before Starting

| Concept | Meaning | Example |
| --- | --- | --- |
| **Upstream repository (original repository)** | Main codebase owned by the team and used as the integration target. | `acme-engineering/payments-api` |
| **Branch in a repository** | A Git pointer to a line of commit history inside that repository. | `feature/PAY-142-refund` |
| **Fork** | A separate repository linked via a fork relationship to the upstream repository, allowing contributors to develop without direct push permission to upstream. | `contributor-demo/payments-api` |

Do not confuse a **fork** with a **branch**. A branch is a reference inside a repository; a fork is a distinct repository with its own owner and access permissions. Also do not confuse a **Git fork** on Bitbucket with `git clone`: cloning creates a copy on a personal machine, whereas a fork is a repository managed by Bitbucket.

A PR has two endpoints:

- **Source repository/branch:** where the commits to be contributed reside, e.g., `payments-api:feature/PAY-142-refund`.
- **Destination repository/branch:** where you want to integrate them, typically `acme-engineering/payments-api:main`.

When a PR is merged, changes flow **from source to destination**. Simply being on the fork page does not guarantee the destination is automatically correct. Always verify the repository, branch, and diff on the PR creation screen.

## 3. Choosing Same-Repository PR or PR From a Fork?

| Criterion | PR in the Same Repository | PR From a Fork |
| --- | --- | --- |
| **Who typically uses it?** | Team members allowed to push feature branches to the shared repository. | People without write access to the upstream repo, external collaborators, or teams needing write isolation. |
| **Where the source branch lives** | The destination repository itself, e.g., `acme-engineering/payments-api`. | The fork repository, e.g., `contributor-demo/payments-api`. |
| **Required Git permissions** | Typically needs `write` access on the shared repository and permission to create/push branches. | Needs read access to upstream to fork and write access on own fork; does not require write access on upstream. |
| **Typical remotes** | A single `origin` remote pointing to the shared repository. | `origin` points to the fork; `upstream` points to the original repo for fetching. |
| **Where the PR merges into** | Destination branch in the same repo, usually `main`. | Destination branch in the upstream repo, usually `main`. |
| **Impact of permissions** | Members may already have push rights to certain shared branches. | Write permission on the fork does not grant push/merge rights on the upstream repo. |
| **Branch maintenance** | Sync directly with `origin/main`. | Sync changes from `upstream/main` into the fork branch. |
| **Security controls** | Still requires review and CI for internal changes. | Fork code must be treated as potentially untrusted input; stricter control over CI execution and secrets. |

**Selection rule:** If the team grants scoped `write` access and uses branch restrictions to protect `main`, same-repository PRs offer a simpler workflow. If a contributor lacks write access to the upstream repository, a fork provides an isolated workspace to propose changes via PR. Never grant repository admin permissions just so someone can submit a PR.

> **Important limitation:** Not every repository allows forking. Administrators can restrict forking by permissions, repository type, or organizational policy; private repositories have specific access rules. If you do not see the **Fork** action or cannot select the destination repository when opening a PR, check policies and permissions instead of copying code into an unauthorized repository.

## 4. Shared PR Lifecycle for Both Approaches

```mermaid
flowchart TD
    A["Identify requirement and access permissions"] --> B{"Have permission to push branch to upstream repo?"}
    B -->|"Yes and team allows"| C["Create branch in the same repository"]
    B -->|"No; forking is allowed"| D["Create fork and branch on the fork"]
    C --> E["Edit code, test, commit, and push"]
    D --> E
    E --> F["Select correct source and destination when opening PR"]
    F --> G["Describe changes, choose reviewers"]
    G --> H["CI, review, and merge checks"]
    H -->|"Needs fixes/test failures"| E
    H -->|"Conditions met"| I["Authorized user performs merge"]
    I --> J["Verify integration and release per workflow"]
```

Note: Merge checks may require a number of approvals, resolved tasks, or passing builds; **actual merge-blocking enforcement** depends on the Bitbucket policy and plan in use. Having permission to open a PR does not automatically grant permission to merge. A passing CI status also does not replace code review.

## 5. Workflow A — Creating a PR in the Same Repository

Suppose a member of the Payments team has permission to contribute to `acme-engineering/payments-api`. The team rule prohibits direct pushes to `main`; every change goes through a PR.

### 5.1. Clone and Create a Branch

```bash
# Clone the upstream repository; requires read permission and configured SSH.
git clone git@bitbucket.org:acme-engineering/payments-api.git
cd payments-api

# Sync default branch references.
git fetch origin

# Create a feature branch from the newly fetched origin/main state.
git switch -c feature/PAY-142-refund origin/main

# Inspect current branch and working status.
git branch --show-current
git status
```

If the repository uses a default branch other than `main`, substitute the branch specified by the team. The branch name `feature/PAY-142-refund` is an example convention; some projects use `bugfix/`, ticket keys, or other naming standards.

### 5.2. Edit Code, Self-Check, and Push

After completing the changes:

```bash
# Inspect diff and whitespace/patch errors before committing.
git diff
git diff --check

# Deliberately stage only the desired hunks.
git add -p
git commit -m "Validate refund ownership before processing"

# Push the source branch to the shared repository.
git push -u origin feature/PAY-142-refund
```

`git add -p` helps review each hunk before staging; for completely new files, use `git add <path-to-new-file>` as needed. Run the project's actual tests/linters before creating a PR; examples do not assume every repository uses the same test tools.

If `git push` is rejected due to missing permissions or branch restrictions, verify your account/SSH key, repository, branch name, and policies. Do not switch to an admin account or disable branch rules just to "get it done."

### 5.3. Open the PR on Bitbucket Cloud

1. Open the **`acme-engineering/payments-api`** repository in Bitbucket.
2. Go to **Pull requests** and select **Create pull request** (or equivalent action).
3. Select **source** as `feature/PAY-142-refund` in this repository.
4. Select **destination** as `main` in the **same repository**.
5. Read the diff and verify the intended changes are going into the correct destination branch.
6. Enter a title clearly stating the behavior, and describe the problem, tests, impact/risks, ticket links, and deployment notes when needed.
7. Select appropriate reviewers; review CI/PR checks and create the PR.

A good PR description might contain:

```markdown
## Goal
Block refunds if the requester does not own the transaction.

## Changes
- Verify ownership using the server-authenticated identity.
- Return an appropriate error response for unauthorized requests.
- Added tests for non-owner users.

## Testing
- Relevant unit tests and integration tests were executed.
- Monitoring Bitbucket Pipelines status on the latest PR commit.

## Risks and Deployment
- Check impact on clients handling legacy error codes.
- Monitor error logs post-release and keep a revert plan ready if needed.
```

The PR becomes the venue for discussing **pushed commits**, not changes remaining solely on the author's machine. When reviewers request fixes, the author updates the branch, commits, and pushes again; Bitbucket updates the PR attached to the source branch.

## 6. Workflow B — Creating a PR From a Fork

Suppose contributor `contributor-demo` has read access to `acme-engineering/payments-api`, but **lacks push permission** to the upstream repository. If policy permits forking, the contributor can create a fork in an authorized workspace and then open a PR back to the upstream repo.

### 6.1. Create a Fork on Bitbucket

1. Open the upstream repository `acme-engineering/payments-api`.
2. Select **Fork** in the repository UI (location may vary by UI).
3. Select the workspace/destination where the account is permitted to create forks.
4. Check the name, description, and **visibility/privacy settings** of the fork per policy.
5. Complete creation, open the fork page, and confirm its relationship to the upstream repository.

In this example, the fork's clone URL is `git@bitbucket.org:contributor-demo/payments-api.git`. The workspace name `contributor-demo` is illustrative and does not mean a Bitbucket username must match the workspace or fork name.

Do not substitute the fork action by creating an arbitrary repository and copying/pasting code: a manually created repository lacks the fork relationship Bitbucket uses to propose cross-repository PRs. If policy prohibits forking private repositories, request appropriate contribution access from the repository owner or follow an organization-approved workflow.

### 6.2. Clone the Fork and Configure Upstream

```bash
# Clone the fork: 'origin' points to the contributor's fork by default.
git clone git@bitbucket.org:contributor-demo/payments-api.git
cd payments-api

# Add a remote for the upstream repository to pull updates.
git remote add upstream git@bitbucket.org:acme-engineering/payments-api.git

# Inspect both remotes before working.
git remote -v

# Fetch the current state of the upstream repository.
git fetch upstream

# Create a branch on the fork from upstream/main.
git switch -c feature/PAY-142-refund upstream/main
```

Meaning of the two remotes:

| Git Remote | Points To | Primary Task |
| --- | --- | --- |
| **`origin`** | Fork `contributor-demo/payments-api`. | Push contributor branches and fetch from the fork. |
| **`upstream`** | Original repository `acme-engineering/payments-api`. | Fetch upstream branches and inspect new commits for syncing. |

The name `upstream` is a **common Git convention**; another name can be chosen. `git remote add upstream` only adds the remote address in the local clone and **does not grant write permission** to the upstream repository. A user can fetch from upstream while only being permitted to push to the fork.

### 6.3. Edit Code and Push to the Fork

```bash
# Edit code in the current repository and run appropriate tests.
git status
git diff --check
git add -p
git commit -m "Validate refund ownership before processing"

# Push branch to the fork, not to upstream.
git push -u origin feature/PAY-142-refund
```

When working on a fork, a common mistake is running `git push upstream ...`: without permission, the server rejects it; if someone accidentally holds broader permissions than expected, it may push to upstream outside the workflow. Always check `git remote -v` and verify the target repository before pushing.

### 6.4. Open a PR From the Fork to the Upstream Repository

In Bitbucket Cloud, you can start from either the fork page or the upstream repository page, depending on the UI and granted permissions. On the **Create pull request** screen, verify all details:

- **Source repository:** `contributor-demo/payments-api` (fork).
- **Source branch:** `feature/PAY-142-refund` (branch pushed to the fork).
- **Destination repository:** `acme-engineering/payments-api` (upstream repository).
- **Destination branch:** `main` (integration branch defined by the team).

If the UI provides repository selectors, choose the right source/destination repositories. If the upstream repository does not appear as an option, check whether the fork relationship is intact, the account has read permission on upstream, fork/PR policies, and plan/version limits; do not assume pushing to a fork automatically creates a PR on the upstream repo.

After verifying source/destination, enter content similar to an internal PR, assign reviewers or let maintainers coordinate selection per workflow, and create the PR. Users with management/review permissions on the upstream repository will evaluate the PR. The contributor continues making edits on the fork branch and running `git push origin ...`; **new commits on the source branch** generally appear in the open PR.

## 7. Syncing a Fork When the Upstream Repository Changes

A fork and its upstream repository share related history, but Git **does not automatically sync new commits**. When `upstream/main` advances through other PRs, the fork branch can fall behind and develop merge conflicts.

### 7.1. Updating the Working Branch

For a branch with an active PR, you can merge updates from upstream to preserve shared history:

```bash
git fetch upstream
git switch feature/PAY-142-refund
git merge upstream/main

# If conflicts occur: edit files, test, git add, then git commit as prompted.
git status

# Once merge finishes, push updates to the fork.
git push origin feature/PAY-142-refund
```

If `git merge` reports conflicts, **stop and resolve the conflicts first**; do not run `git push` in an unmerged state. Read both sides of the change, adjust code properly, run tests, and finish the merge. When team rules mandate rebasing to maintain linear history, `git rebase upstream/main` can be used **according to team workflow**, keeping in mind that rebasing rewrites commits and may require a conditional force push. Never force push to a branch shared by others without coordination.

### 7.2. Syncing the Fork's Default Branch

If you want to keep `main` on the fork aligned with upstream:

```bash
git fetch upstream
git switch main
git merge --ff-only upstream/main
git push origin main
```

`--ff-only` succeeds only when the fork history can fast-forward; it **rejects changes** if the fork branch has diverged with other commits. This signals that you need to inspect history before deciding to merge or rebase. Do not use hard resets or force pushes to "force sync" without knowing whose work is currently on the branch.

### 7.3. When Is an Update Needed?

- The PR reports **out of date**, the destination branch has new commits, or a merge conflict appears.
- Tests must be re-executed against the latest codebase per team rules.
- Reviewers request compatibility adjustments for recently merged upstream changes.
- The PR covers a broad scope or has been open for a long time and needs re-verification before merging.

Distinguish between **a PR still being mergeable** and **a PR having been tested on the latest destination revision**. Merge checks may enforce different rules depending on policy. After updating the branch, check whether pipelines, comments, and approvals need re-evaluation.

## 8. Reviews, Merge Checks, and Merge Permissions

Creating a PR is only a **proposal**, not an immediate integration action. Typical workflow:

1. Author pushes commits and opens a PR with a complete description.
2. Bitbucket displays the diff; Pipelines or test services execute when configured.
3. Reviewers inspect changes, ask questions, or request additional tests or code edits.
4. Author updates the source branch (on the same repository or fork), replies to comments, and requests re-review when needed.
5. The system and authorized mergers check approvals, review tasks, build statuses, branch restrictions, and other actually supported checks.
6. An authorized user merges into the destination repository; the team then monitors release pipelines and cleans up branches per policy.

**Approval is not equivalent to merge permission.** A contributor from a fork may be allowed to submit a PR without having permission to alter `main` in the upstream repository. Even in internal PRs, users with `write` permission may be blocked from direct pushes by branch restrictions and blocked from merging by merge checks.

### 8.1. Caution with Pipelines From Forks

Code in a PR from a fork may come from someone not yet trusted by the organization. If PR scripts run automatically on a runner with internal network access or production credentials, a malicious script could try to access secrets or sensitive resources.

| Risk | Control |
| --- | --- |
| PR modifies build script to read sensitive variables. | Restrict secrets on jobs running untrusted code; do not expose deployment credentials by default in PR pipelines. |
| Fork PR triggers a highly privileged internal runner. | Use isolated runners with least-privilege OS and network access; do not mount unnecessary credentials. |
| Contributor receives build status from an untrusted source. | Trust test statuses only from pipelines/tools with verified sources and configurations. |
| Bot modifies pipeline itself and attempts to fast-track merge. | Protect destination branches, require independent review for code and CI/CD configs, and enforce merge checks. |
| Webhook integration triggers release immediately on PR event. | Verify signatures/events, repository, and merge state; enforce independent deployment permissions. |

Automatic Pipelines execution for fork PRs, secret accessibility, and trigger behavior can depend on settings, plan, and version. **Do not assume every fork PR runs automatically or always keeps secrets isolated**; inspect your organization's specific configuration. Use test branches/runners to verify actual behavior.

### 8.2. Service Accounts and Forks

If a bot needs to propose changes across multiple repositories, you can use a model that creates branches in repositories where the bot holds write access, or uses forks per policy. Choose the **least-privilege** model:

- Bot only needs to read code: read-only access key/token, no push rights.
- Bot needs to open PRs: grant branch creation/push permission on the appropriate scope and only the PR API scopes actually required.
- Bot does not need to merge to `main` or edit branch restrictions: do not grant admin permissions just so PRs work.
- Use separate credentials for building, updating code, and deploying; never use a workspace admin token for every task.

## 9. Common Issues and Troubleshooting

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Cannot push branch to upstream repository. | Missing write permission, wrong SSH key, branch restrictions, or wrong remote. | Check identity, permissions, branch, and remote; if permitted, use a fork instead of asking for broad admin access. |
| Cannot see the **Fork** button. | Workspace/repository policy, permissions, repository type, or UI differences. | Check with owner/admin; do not create unauthorized copies against policy. |
| PR opens with reversed merge direction. | Swapped source and destination. | Recheck repository, branch, diff; fix selection if UI permits or close and create the right PR. |
| Fork PR does not show destination repository. | Forked from wrong source, missing read access, policy limits, or UI selector issue. | Check fork relationship, permissions, workspace, and version docs. |
| Pushing to `origin` does not update the PR. | `origin` points to wrong repo or pushed to wrong branch; PR tracks another source branch. | Check `git remote -v`, `git branch -vv`, and PR source. |
| PR is "out of date" or has conflicts. | Destination branch changed after branch creation. | Fetch `upstream` or `origin`, merge/rebase per workflow, resolve conflicts, push, and rerun tests. |
| PR does not trigger CI. | Pipeline trigger unconfigured, fork PR restrictions, runner error, or missing permissions. | Check config, permissions, triggers, and runner status; do not mark "tested" when jobs did not run. |
| Has approvals, yet cannot merge. | Unmet merge checks, open tasks, failed build, or merger lacks permissions. | Check detailed PR status and enforced policies; fix the root cause. |
| Reviewer cannot open PR/file link. | Reviewer lacks access to repository/fork or link points to wrong workspace. | Verify access rights and URL; do not make a private repo public as a quick workaround. |
| Fork PR accidentally contains a secret. | Secret committed or printed in CI logs. | Revoke/rotate the secret, clean history/logs per policy; block merge until risk is mitigated. |

When diagnosing, pinpoint **where the failure occurred**: on the author's local Git machine, in the source repository, in the destination repository, in PR configuration, or in CI infrastructure. A pipeline failure is not necessarily a Git permission issue; a `Permission denied` error on push does not mean Bitbucket lacks fork PR support.

## 10. Practice: Contributing a Bug Fix Using Both Models

### 10.1. Context

The Payments team needs to address `PAY-142`: the refund API must verify the authenticated user's identity before allowing a transaction refund.

**Scenario A:** An is an internal developer with permission to push branches to `acme-engineering/payments-api`. **Scenario B:** Binh is a collaborator with read access but no write access to the upstream repository; policy permits Binh to fork.

### 10.2. Exercise A — Same-Repository PR

1. Create branch `feature/PAY-142-refund` from `origin/main`.
2. Implement transaction ownership verification logic and tests for unauthorized cases.
3. Commit, push to `origin`, and open a PR from that branch into `main` in the same repository.
4. Fill in the description, select reviewers, observe CI, and reply to at least one simulated comment.
5. Verify that branch restrictions prevent direct pushes to `main` if team policy mandates it.

**Expected outcome:** The PR has one shared source/destination repository, with two distinct branches; the author still cannot merge until requirements are met.

### 10.3. Exercise B — PR From a Fork

1. Create a valid fork from `acme-engineering/payments-api` into an approved sandbox workspace.
2. Clone the fork; configure `upstream` pointing to the original repository and verify `git remote -v`.
3. Fetch `upstream/main`, create branch `feature/PAY-142-refund` on the clone, write tests, commit, and push **to the fork**.
4. Open a PR with source repository = **fork**, destination repository = **upstream repository**, destination branch = `main`.
5. Simulate upstream receiving new commits; update the branch from `upstream/main`, resolve any conflicts, and push back to the fork.
6. Verify the author cannot push directly to `main` on the upstream repo, and CI running on fork code has no production credentials.

**Expected outcome:** The PR links two repositories with a fork relationship; the contributor updates the source branch on the fork, while the upstream owners review and merge per policy.

### 10.4. Evaluation Rubric

| Criterion | Meets Standard When |
| --- | --- |
| Accurate source/destination | Correctly identifies source/destination repository and branch without reversing merge direction. |
| Least privilege | Author A only holds needed branch rights; Author B needs no write access to upstream repo. |
| Clean Git history | Commits have clear messages; diff contains no out-of-scope edits. |
| Reviewable PR | PR has description, reviewers, test evidence, and comment responses. |
| Fork synchronization | `origin` and `upstream` are set properly; knows how to fetch/merge to update the branch. |
| Secure CI/CD | PR runs checks per policy without leaking secrets/deployment credentials. |
| Valid merge | Merger has authority and all configured checks pass. |

## 11. Checklist Before Clicking Create Pull Request

**Choosing Source and Destination**

- [ ] Working in the right workspace and repository.
- [ ] Decided between a same-repository branch or a fork based on current permissions.
- [ ] If using a fork: forked from the right source, `origin` points to fork, and `upstream` points to upstream repository.
- [ ] Source repository/branch holds the commits to propose.
- [ ] Destination repository/branch is where the team intends to merge changes.
- [ ] Inspected diff and confirmed no unrelated commits or files.

**PR Quality**

- [ ] Title describes behavior; description states requirement, changes, and risks.
- [ ] Appropriate tests exist and results are clearly recorded without assuming pipelines ran.
- [ ] No tokens, SSH private keys, private data, or credentials in commits/logs.
- [ ] Selected reviewers or followed automated reviewer assignment rules.
- [ ] Aware of branch restrictions and merge checks on the destination branch.

**After Opening the PR**

- [ ] Monitor comments, tasks, and build statuses.
- [ ] When revising: commit/push to the exact **source branch** of the PR.
- [ ] When destination changes: update the branch and re-test per policy.
- [ ] Never use admin privileges to bypass reviews or expose secrets to jobs running untrusted fork code.
- [ ] After merge: verify release pipeline, update ticket links, and clean up branches as appropriate.

## 12. Takeaways

**Same-repository PRs** suit team members with permission to push branches to the shared repo; **PRs from forks** allow contributors without write access to upstream to collaborate through their own repository. In both models, always verify **source repository/branch → destination repository/branch**, prepare a clear diff, run tests, invite reviewers, and respect merge checks. When using forks, remember `origin` is the fork and `upstream` is the original repository, sync when `main` advances, and protect CI from exposing unnecessary secrets or deployment permissions. Creating a PR is the step of **proposing and reviewing changes**; merging and releasing still depend on permissions, policies, and team verification results.
