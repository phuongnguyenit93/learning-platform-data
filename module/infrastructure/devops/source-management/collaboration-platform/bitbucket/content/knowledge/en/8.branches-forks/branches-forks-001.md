# Applying a Feature Branch Workflow in a Bitbucket Repository

A development team should not allow every member to directly edit the branch used for integrating or releasing software. Instead, each change is made on a **feature branch**: the developer creates a branch from an agreed starting point, writes code and tests, pushes the branch to Bitbucket, opens a **pull request (PR)**, receives review, and merges only after meeting the team's conditions.

This lesson belongs to the **COLLABORATION_BITBUCKET** module, where learners organize collaboration through workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security measures to manage code changes and team releases. The illustrated steps are for **Bitbucket Cloud** and a **Git** repository. For Bitbucket Data Center, cross-check menus, permissions, and features against your operating version.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the lifecycle of a feature branch from its base branch until the PR is merged.
2. Choose a starting branch, name branches consistently, and distinguish local branches from remote branches.
3. Create, checkout, commit, push, and update a feature branch using Git or the Bitbucket interface.
4. Open a PR with the right **source branch** and **destination branch**, and handle review feedback and test results.
5. Sync a branch when the destination branch has new commits, recognize conflicts, and resolve them without losing others' history.
6. Apply branch restrictions, merge checks, and Pipelines at an appropriate level; end the branch lifecycle after merging.
7. Explain when to use a **branch** and when a **fork** is needed.

## 2. What Problem Does a Feature Branch Solve?

A **Git branch** is a reference to a commit that can move when new commits are created. Creating a feature branch isolates work in progress from an integration branch like `main`. Developers can still experiment, commit, and push code for teammates to view without altering the state of `main`.

For example, two members working together on the `checkout-api` repository:

```mermaid
flowchart LR
    A["C0<br/>initial main"]
    B["C1<br/>updated main"]
    F1["F1<br/>feature/cart-validation"]
    F2["F2<br/>add tests"]
    PR["Pull request<br/>review + CI"]
    M["M<br/>main after merge"]
    A --> B
    A --> F1
    F1 --> F2
    F2 --> PR
    B --> M
    PR --> M
```

The diagram represents the flow of changes conceptually. **The actual commit after merging depends on the merge strategy** the team chooses: merge commit, squash, or fast-forward. A PR is a collaboration object in Bitbucket, not a Git commit type.

### 2.1. Three Places to Distinguish

| Component | Example | Meaning |
| --- | --- | --- |
| **Local branch** | `feature/cart-validation` | Branch on the developer's machine; may contain commits nobody else sees yet. |
| **Remote branch** | `feature/cart-validation` on Bitbucket | Branch stored by the remote repository after pushing, allowing others to fetch and open PRs. |
| **Remote-tracking reference** | `origin/feature/cart-validation` | Local reference updated by the most recent fetch; not a branch Git checks out on the server. |

`git commit` creates **local** history; `git push` sends commits and updates the branch on Bitbucket; `git fetch` updates information from the remote; `git switch` changes the branch **on the local working machine**. Opening a branch on Bitbucket's Source page only changes the version viewed on the web—it does not run `git switch` on your personal machine.

### 2.2. Feature Branch vs. Fork

| Criterion | Feature branch in a shared repository | Repository fork |
| --- | --- | --- |
| Where changes live on Bitbucket | Inside the original repository itself. | A separate repository linked to the original repository. |
| Permissions typically needed to push | Write access on the shared repository and matching branch permissions. | Write access on the fork repository; may not have Write on the original repository. |
| Typical PR | From a feature branch into a destination branch in the repository. | From a branch in the fork to the original repository, if the fork relationship and policy allow. |
| When appropriate | Trusted internal team, shared repository ownership, fast review loop. | Need to isolate repositories or external contribution models within permitted scope. |

**Current note for Bitbucket Cloud:** Starting **01/07/2026**, Atlassian stopped creating new **cross-workspace forks**. Legacy cross-workspace fork relationships were severed; previously created cross-workspace PRs can still be viewed and merged, but new PRs cannot be created from the fork to the original repository after the relationship is severed. For teams using one workspace and a shared repository, a **feature branch** is the direct choice for this lesson's workflow. Fork details depend on workspace and repository policies.

## 3. Designing the Branching Workflow Before Practice

Not every team needs Gitflow with multiple long-lived branches. Start with a model of **one integration branch + short-lived branches**, then add `develop`, `release/*`, or `hotfix/*` only when the release lifecycle requires it.

### 3.1. Choosing the Starting Branch and Merge Target

| Team type | Starting branch for features | PR destination branch | Notes |
| --- | --- | --- | --- |
| Small team, frequent deployments | `main` | `main` | Simple model, short-lived feature branches. |
| Team with a dedicated integration branch | `develop` | `develop` | `main` typically receives only integrated/released changes. |
| Fixing bugs on a released version | `release/*` or designated maintenance branch | Appropriate release/maintenance branch | Need a plan to bring the fix back to the integration branch. |

Throughout this example, the team chooses **`main` as the integration branch**—every feature branches from `main` and ends with a PR into `main`. This is a convention of the **example**, not a mandatory default for every Bitbucket repository.

### 3.2. Branch Naming Conventions

Names should explain the type of work and the issue being addressed, while staying short enough to recognize in the UI:

| Type | Example name | When to use |
| --- | --- | --- |
| Feature | `feature/checkout-validation` | Adding cart validation capability. |
| Bug fix | `bugfix/cart-rounding` | Fixing a bug on the integration branch. |
| Hotfix | `hotfix/payment-timeout` | Urgent fix on the branch used for production. |
| Release | `release/2.4.0` | Preparing and testing a dedicated release. |
| With issue key | `feature/PAY-184-cart-validation` | Team links Bitbucket with Jira and mandates ticket keys. |

Atlassian recommends preferring names made of letters, numbers, dots, hyphens, underscores, and slashes; starting with a letter, and minimizing spaces and special characters. Branch names are case-sensitive. **Choose a single convention** across the team (for example, `feature/`, not mixing `feat/` and `feature/`) and avoid names like `new`, `test`, or `final2`.

### 3.3. Configuring the Branching Model in Bitbucket Cloud

Bitbucket Cloud includes a **Branching model** to define branch types, naming prefixes, and development/production branches. Repository admins can go to:

1. Open the repository, select **More actions (…) → Settings**.
2. Under **Workflow**, select **Branching model**.
3. Choose the appropriate integration/production branches and the branch types the team wants to use.
4. Adjust prefixes if needed, then select **Save**.

At the project level, configuring the corresponding Branching model helps repositories follow the same convention under team policy. **The Branching model assists with naming and suggests source/destination branches; it does not replace branch restrictions or merge checks.** Anyone configuring the model at the repository/project level needs the corresponding admin permissions per Bitbucket Cloud documentation.

## 4. Prerequisites Before Creating a Feature Branch

Assume the `acme-eng` workspace owns the private repository `checkout-api`, the remote is named `origin`, and Git is installed locally:

- The account has **Read** permission to clone/fetch and **Write** permission to push a feature branch; Git HTTPS uses a valid Bitbucket Cloud authentication method, or Git SSH uses a provisioned SSH key.
- The repository has a `main` branch and Git history; the example URL `https://bitbucket.org/acme-eng/checkout-api.git` is a **hypothetical address**, not a public repository.
- The team has agreed on feature branch naming, PR destination branch, reviewers, and protection policy for `main`.
- Appropriate test tooling is available for the project. If using Pipelines, the team has configured the project and `bitbucket-pipelines.yml`.
- A clean working tree before switching branches or updating history to avoid mixing unfinished work into a new task.

Check locally with:

```bash
git --version
git status
git remote -v
git branch -a
```

The last three commands require being **inside a Git repository directory**. If not yet cloned, run the clone step below first. `git status` shows modified uncommitted files; `git remote -v` confirms you are pointing at the right workspace/repository and not exposing tokens in the URL.

## 5. Workflow A: Creating a Feature Branch from the Developer's Machine

This workflow is straightforward when learners already have Git CLI and Write access. For example, creating branch `feature/checkout-validation` from `main`.

### Step 1 — Clone the repository and update main

If the repository is not yet on your machine:

```bash
git clone https://bitbucket.org/acme-eng/checkout-api.git
cd checkout-api
```

Once you have a clone:

```bash
git status
git fetch origin
git switch main
git pull --ff-only origin main
```

`git pull --ff-only origin main` updates `main` only if Git can fast-forward. If local commits cause diverged history, the command stops so you can inspect instead of silently creating an unexpected merge commit.

**Before running:** handle uncommitted work or save it safely on its corresponding branch. Do not use `git reset --hard` or `git clean` to "clean up quickly," because those commands can delete unsaved work.

### Step 2 — Create and checkout the feature branch

```bash
git switch -c feature/checkout-validation
git branch --show-current
git status
```

`git switch -c` both creates a **local branch** and switches to it. If the branch name already exists locally, inspect its history and use `git switch feature/checkout-validation` instead of trying to overwrite it.

Note: a feature branch is created **from the commit HEAD currently points to**. If you branch from `release/2.4.0` or an unintended old branch, the resulting PR may include out-of-scope changes. Therefore, make sure you have just updated and checked out the right base branch.

### Step 3 — Make code changes and create small, meaningful commits

Suppose the task is to add product quantity validation before checkout. After editing a project-permitted file, such as `src/checkout/validate-cart.ts`, run:

```bash
git status --short
git diff
git add src/checkout/validate-cart.ts
git diff --cached
git commit -m "Validate cart quantities before checkout"
git log --oneline -3
```

`git diff` shows unstaged changes; `git diff --cached` shows **the exact content going into the commit**. Prefer staging relevant files by explicit path instead of reflexively running `git add .` when the working tree has many files; avoid committing secrets, `.env`, build artifacts, or personal data. If tests are needed, run commands appropriate to the repository's tech stack (such as `npm test` for a Node.js project declaring that script).

The commit message describes the action, e.g., `Validate cart quantities before checkout`. If a feature consists of multiple logically independent changes, use multiple meaningful commits; there is no need to make one commit per line.

### Step 4 — Push the feature branch to Bitbucket

```bash
git push -u origin feature/checkout-validation
git status -sb
```

`-u` sets the upstream, helping future `git push` or `git pull` commands know the corresponding remote branch when Git configuration allows. After pushing, the branch appears in **Branches** or the branch selector in **Source** on Bitbucket. Pushing **does not automatically open a PR** and **does not put code into `main`**.

At this point, you can share the branch link with teammates. If you do not see the branch, verify that you pushed to the right `origin` remote, repository, and branch name.

## 6. Workflow B: Creating the Branch in the Bitbucket UI First

If the team links Jira with Bitbucket or wants to use the **Branching model** for standardized naming, you can create the remote branch in the UI first:

1. Open the correct repository in Bitbucket Cloud.
2. Select **Create → Branch**.
3. Select **Type: Feature** if the repository has Branching model configured.
4. Set **Branch from** to `main` (or the team's designated integration branch).
5. Enter `feature/checkout-validation` following the actual convention and select **Create**.
6. Back in your local clone, update remote refs and checkout the newly created branch.

For example:

```bash
git fetch origin
git switch --track origin/feature/checkout-validation
git branch -vv
```

`git switch --track` typically creates a local branch and configures upstream tracking to the remote-tracking branch, provided the local branch does not already exist. Then work, commit, and `git push` as in Workflow A. If the branch already exists locally, switch to it and check `git branch -vv` instead of recreating it.

**Do not create two different branches for the same task just because one was created on the web and another via CLI.** Pick one of the two starting points, then use Git to work on that single branch.

## 7. Opening a Pull Request to Propose Merging

When code and local tests are ready, open a PR for teammate review. In Bitbucket Cloud:

1. In the repository, select **Create → Pull request**.
2. Set **Source** to `feature/checkout-validation` from the `checkout-api` repository.
3. Set **Destination** to `main` in the same repository (per the example workflow).
4. Write a clear title, add a description, test results, risks, and a Jira link if applicable.
5. Select appropriate reviewers, inspect the **Diff / Commits** tab to avoid including out-of-scope changes.
6. Select **Create pull request**; a draft PR can be used while changes are still in progress if the feature is supported.

### 7.1. PR Description Template

```markdown
## Purpose
- Prevent ordering if product quantity <= 0.

## Changes
- Validate quantity before calculating cart total.
- Add tests for negative and zero quantities.

## Verification
- Run npm test on branch feature/checkout-validation.
- Verify valid carts still calculate totals normally.

## Risks and Notes
- Need to confirm returned error contract with API client.

## Work Item Link
- PAY-184 (example, replace with actual issue)
```

This template helps reviewers evaluate changes by purpose and behavior, not just by staring at the diff. Keep PRs **small and clearly scoped**; unrelated capabilities should be split into separate PRs if they can be tested independently.

### 7.2. Source Branch, Destination Branch, and PR Diff

| Field | Example value | Meaning |
| --- | --- | --- |
| Source | `feature/checkout-validation` | Contains commits proposed for integration into the destination branch. |
| Destination | `main` | Branch that will receive changes upon merge. |
| Reviewers | People checking business logic, code, and tests | View diff, comment, request changes, approve if satisfactory. |
| Files changed | Differences in the PR context | Place to read/comment on changed code, distinct from the Source file tree. |
| Merge checks | Advisory or required conditions | Enforced depending on repository/project settings and Bitbucket plan. |

**Double-check the PR direction.** If you reverse it (`main` into `feature/...`), the PR will not represent a proposal to bring the feature onto the integration branch.

### 7.3. Addressing Reviewer Feedback

A PR is normally updated when new commits are pushed to the **same source branch**:

```bash
git switch feature/checkout-validation
# Edit code per feedback and re-run tests
git add src/checkout/validate-cart.ts
git commit -m "Handle zero quantity in cart validation"
git push
```

There is no need to create a new PR for each round of fixes if it is still the same task and same branch. After pushing, reviewers see the updated diff and test status. For major changes, the team may require re-review; some merge checks may reset or remove approvals when the branch changes depending on settings.

## 8. Protecting `main` with Branch Permissions and Merge Checks

A feature branch workflow truly protects `main` only if the team configures appropriate restrictions. **Repository Write** allows pushing permitted branches; it should not mean everyone can push directly to `main`.

### 8.1. Branch Restrictions

A repository admin can go to **More actions (…) → Settings → Branch restrictions**, add a rule for `main` or a branch pattern, and configure:

- **Write access:** who can push directly to `main`.
- **Merge access via pull requests:** who can merge PRs into `main`.
- **Branch pattern/type:** apply the rule to a specific branch or group of branches by pattern.

Project admins can configure branch restrictions in **Project settings** to apply across repositories in the project. When rules overlap, verify effective permissions instead of guessing which rule "wins." For example, keep direct push access to `main` tightly restricted while allowing developers to push `feature/*` branches.

### 8.2. Merge Checks

Merge checks can verify approval counts, default reviewers, unresolved tasks, build results, or divergence from the destination branch. In **Bitbucket Cloud**, standard checks can act as **warnings**; to **block merging when checks are unmet**, the corresponding enforcement feature on **Premium** is required and the appropriate option must be enabled.

Therefore, **"having a check line" does not automatically guarantee a PR cannot be merged.** Check your service plan and actual configuration. Also, if direct pushes to `main` are allowed, someone with permission can update the branch outside the PR process; hence branch restrictions and merge checks must work together.

### 8.3. Automated Testing with Bitbucket Pipelines

In Bitbucket Cloud, a Git-tracked `bitbucket-pipelines.yml` file in the repository can define pipelines by branch or PR. For example, a Node.js project with `package-lock.json` and an `npm test` script:

```yaml
image: node:22

pipelines:
  pull-requests:
    "**":
      - step:
          name: Unit tests
          script:
            - npm ci
            - npm test
```

This pipeline targets pull requests whose **source branch** matches pattern `**`. In Bitbucket Cloud, `pull-requests` pipelines follow trigger configuration; they may run **in parallel with** branch/default pipelines if both match. PRs from a **forked repository** do not trigger PR pipelines this way. Pipelines run only when Pipelines is enabled, configuration is valid, and execution conditions match.

A green build **does not replace code review**. If the team requires a passing build before merging, that result must be linked with appropriate merge check policies. A runner is the execution environment for configured pipelines; the runner does not decide who can merge a PR. Webhooks can emit PR/push events to external systems, but they do not enforce branch permissions by themselves.

## 9. Keeping the Feature Branch Updated with `main`

While a PR is under review, others may merge new changes into `main`. The feature branch is then **behind** the destination branch; if the same code region was modified, conflicts can occur. The PR owner should update the branch before merging according to team policy.

### 9.1. Syncing by Merging from `main`

In a clone with permission to push the feature branch, verify a clean working tree and run:

```bash
git status
git fetch origin
git switch feature/checkout-validation
git merge origin/main
```

If there are no conflicts, Git creates a merge commit when needed. Then re-run tests and push:

```bash
git status
git diff --check
# Run the project's test suite before pushing
git push origin feature/checkout-validation
```

If conflicts occur, Git pauses the merge and marks conflicting files. Open each file to **choose the correct behavior per business requirements**, rather than blindly taking all of "ours" or "theirs" just to clear the error.

Example conflict markers in a file (illustrative only, do not leave in final code):

```text
<<<<<<< HEAD
return validateCart(cart);
=======
return validateCheckout(cart);
>>>>>>> origin/main
```

After editing the file to keep the right logic and completely removing `<<<<<<<` / `=======` / `>>>>>>>`:

```bash
git status
git add src/checkout/validate-cart.ts
git commit
git push origin feature/checkout-validation
```

Git may suggest or open an editor for the merge commit message. **Do not run `git commit` until all conflicts are resolved and you understand the diff.** If you cannot resolve them yet, you can consider `git merge --abort` to cancel the in-progress merge, but account for existing changes and working tree state before using it.

### 9.2. When to Use Rebase?

Some teams choose `git rebase origin/main` to replay feature branch commits on top of newer history and keep history linear. However, rebase **rewrites the commit SHAs** of replayed commits. If the branch is already used by multiple people, pushing after a rebase may require updating the remote ref and cause divergence for teammates.

| Update strategy | Advantages | Considerations |
| --- | --- | --- |
| `git merge origin/main` | Preserves existing feature commit SHAs, easy to coordinate on shared branches. | May create a merge commit in the branch. |
| `git rebase origin/main` | Often linear history, readable with matching conventions. | Rewrites commits; use caution if already pushed/shared; do not force-push indiscriminately. |

For onboarding exercises with new teams, prefer **merging from `main`** to avoid rewriting shared history. If a team mandates rebase, follow the approved workflow and **never use `git push --force` on shared or protected branches**. When you genuinely must update a personal branch after rebase, understand `--force-with-lease` and collaboration conditions before running it.

### 9.3. Syncing in the Bitbucket Interface

Bitbucket Cloud may display that a branch is behind the destination branch and show a **Sync now** option on the branch/PR page depending on context. Web syncing also modifies history accordingly; it **does not automatically update your local clone**. After syncing from the web, fetch/pull according to your team's strategy before making further local edits.

## 10. After Review: Merging and Cleaning Up the Branch

Anyone with merge permission needs to verify:

1. The PR has the right **source/destination**, and the diff and commits contain no out-of-scope changes.
2. Reviewers' comments and approvals are addressed per policy.
3. Tests and merge checks meet **enforced** requirements, or are manually evaluated by the team when advisory.
4. No conflicts remain; the branch has been synced when needed.
5. The merge strategy permitted by the repository is agreed upon.

### 10.1. Common Merge Strategies

| Strategy | History outcome | When appropriate |
| --- | --- | --- |
| **Merge commit** | Keeps the feature branch's commit chain and creates a merge commit when needed. | Want to preserve review commits and clear branch boundaries. |
| **Squash** | Combines the feature's changes into one new commit on the destination branch. | Want a clean `main` history where each PR corresponds to one commit. |
| **Fast-forward** | Advances the destination branch to the new commit if history allows. | Want linear history without adding a merge commit. |

Bitbucket lets administrators configure allowed merge strategies; option names may vary by product/plan. The strategy should stay consistent with how the team audits, releases, and rolls back. **Merging a PR does not mean deploying to production**; release steps depend on Pipelines and deployment infrastructure.

### 10.2. Closing/Deleting the Feature Branch After Merge

Bitbucket provides a **Close branch / Delete source branch** option when merging a PR, and its default state can be configured in the Branching model. Deleting a branch on Bitbucket **does not automatically delete local branches** on other members' machines and does not erase history already merged into `main`.

After confirming the PR merged successfully and `main` is updated:

```bash
git switch main
git pull --ff-only origin main
git branch -d feature/checkout-validation
git fetch --prune origin
```

`git branch -d` deletes a local branch only when Git determines it is already merged into the tracked/HEAD branch. If the PR used **squash**, Git may not recognize the feature branch as merged by ancestry; the command will refuse even though the changes are on `main`. Verify the PR/commit and content before considering another deletion method. Do not automatically run `git branch -D`, as that risks removing a reference to commits not kept elsewhere.

If Bitbucket has not deleted the remote feature branch and you have permission, deletion can be done under **Branches → Delete branch**, or via the appropriate Git command per policy. Delete only when certain no open PR/edits depend on that branch and no branch restriction blocks deletion.

## 11. Complete Practice Workflow for Two Developers

### 11.1. Context

Team `PAYMENTS` owns private repository `checkout-api`, with `main` protected. **An** is a developer with Write access for feature branches; **Bình** is the reviewer; **Chi** is the maintainer authorized to merge when PR conditions pass. Hypothetical task `PAY-184`: block carts with negative or zero item quantities.

**Workflow:**

```mermaid
flowchart TD
    S["Get latest main"]
    F["Create feature/PAY-184-cart-validation"]
    C["Edit code, test, commit"]
    P["Push to Bitbucket"]
    R["Open PR into main"]
    Q{"Review & CI pass?"}
    X["Fix per feedback<br/>or sync main"]
    M["Merge PR per policy"]
    D["Clean up feature branch"]
    S --> F --> C --> P --> R --> Q
    Q -->|"No"| X --> C
    Q -->|"Yes"| M --> D
```

### 11.2. Recommended Actions

**An** selects the right base branch, creates a branch per the ticket, edits/tests code, and pushes:

```bash
git clone https://bitbucket.org/acme-eng/checkout-api.git
cd checkout-api
git switch main
git pull --ff-only origin main
git switch -c feature/PAY-184-cart-validation

# Edit code and run tests per the repository's own documentation
git status --short
git diff
git add src/checkout/validate-cart.ts
git commit -m "Reject non-positive cart quantities"
git push -u origin feature/PAY-184-cart-validation
```

**An** opens Bitbucket to create a PR from `feature/PAY-184-cart-validation` to `main`, describes the purpose, test approach, API impact, and links issue `PAY-184`. **Bình** reviews the diff and may request adding a test for `quantity = 0`. **An** updates the code, pushes a new commit to the same branch, and monitors CI. If `main` advances with new commits, An syncs the branch and resolves conflicts as needed. **Chi** verifies merge policies and merges the PR.

### 11.3. Completion Criteria

| Check | Passing indicator |
| --- | --- |
| Starting branch | Feature is based on the designated and updated integration branch. |
| Branch name | Follows `feature/PAY-184-...`, easy to link to the ticket. |
| Commit content | Contains only changes for PAY-184, no secrets/generated artifacts. |
| Remote | Corresponding branch exists on Bitbucket after `push`. |
| Pull request | Source is the feature branch, destination is `main`. |
| Review | Feedback is answered and resolved; approvals match policy. |
| CI | Build/test results verified on the latest relevant commit. |
| Merge | Performed only when authorized and conditions are satisfied. |
| Cleanup | Completed branch is safely closed/deleted if policy permits. |

## 12. Common Error Scenarios

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `fatal: a branch named ... already exists` | Local branch already exists. | Run `git branch` to inspect; `git switch <branch>` instead of creating a new one. |
| Cannot find branch just created in UI | Not fetched yet or wrong repository/remote. | `git remote -v`, `git fetch origin`, `git branch -a`. |
| `git push` rejected due to missing permissions | Lacking Repository/Project Write, expired credentials, branch restrictions. | Check permissions, authentication method, and target branch; do not switch to an Admin account to "bypass." |
| Push rejected `non-fast-forward` | Remote branch has commits not on your machine. | Fetch and integrate changes properly; avoid force-pushing shared branches. |
| PR contains dozens of unrelated commits/files | Branched from wrong base branch or merged wrong branch. | Inspect merge base, history, and diff; coordinate with maintainer to fix PR source safely. |
| PR direction reversed | Source/destination swapped. | Double-check both branches before creating; edit PR or recreate if the platform does not allow changing them. |
| CI green but cannot merge | Missing approvals, branch restrictions, merge checks, or merge permission. | Open PR status and inspect every condition; do not direct-push to dodge review. |
| CI does not run on PR from fork | Pipelines `pull-requests` config does not trigger on PRs from forks by default. | Check source repository type and use team-approved CI/integration mechanisms. |
| Git reports conflicts when updating `main` | Both branches made overlapping edits. | Read conflicted files, coordinate with the other author, test after resolving. |
| PR merged but `git branch -d` refuses | PR may have been squashed, so feature commits are not in `main`'s ancestry. | Verify PR merged and changes are on destination branch before cleaning up branch. |
| Others do not see new commits | Commits not pushed yet or pushed to wrong remote/branch. | Check `git status -sb`, `git log`, and `git remote -v`. |

## 13. Security and Collaboration Principles

- **Do not push directly to `main`** just because your account has permission; enforce branch restrictions per policy so PRs and reviews are upheld.
- **Do not commit secrets** such as passwords, API tokens, private keys, or `.env` files. Removing a secret in a new commit does not purge it from Git history or old clones; handle secret exposure via incident rotation procedures.
- **Do not force-push** to a branch actively used by teammates without agreement on rewriting history.
- **Do not grant runners/CI excessive permissions.** Jobs that only read source do not need write access; bots pushing version bumps must be scoped to specific repositories/branches and secrets.
- **Do not treat a passing pipeline as the sole condition for accepting a PR.** Business logic review, supplemental tests, security, and merge checks all play a role.
- **Do not treat a branch name as proof of deployment.** A `release/*` branch or release tag does not prove a build was deployed to production; cross-check the deployment system.
- **Do not open PRs from forks across workspaces using outdated guides** on Bitbucket Cloud after the cross-workspace fork policy change on 01/07/2026.
- **Keep branches short-lived, tasks clear, and PRs reasonably small**, update regularly, and clean up after merging to reduce conflicts.

## 14. Self-Check

**Q1.** You ran `git commit` on a feature branch, yet teammates see nothing on Bitbucket. What step is missing?  
**Answer:** You need to run `git push` to the right remote and branch. Local commits are not automatically sent to Bitbucket.

**Q2.** After creating `feature/cart-validation` in the UI, are you automatically on that branch in your local clone?  
**Answer:** No. You must `git fetch origin` and check it out with `git switch --track origin/feature/cart-validation` if the local branch does not exist yet.

**Q3.** To bring a feature into `main`, how should source and destination be set in the PR?  
**Answer:** Source is `feature/cart-validation`, destination is `main` (or the team's designated integration branch).

**Q4.** Why is having merge checks alone without restricting direct pushes to `main` still risky?  
**Answer:** Someone allowed to push directly can put commits onto `main` without going through PR review steps. Branch restrictions and merge checks must be combined.

**Q5.** Does an account granted Write access to a repository definitely have permission to push to `main`?  
**Answer:** No. Branch restrictions and corresponding permissions can block pushes to `main` while still allowing pushes to feature branches.

**Q6.** You need to update a feature branch because `main` has new commits; for a shared branch, how should you start?  
**Answer:** Check the working tree, `git fetch origin`, switch to the feature branch, then consider `git merge origin/main` per workflow; resolve conflicts and re-run tests before pushing.

**Q7.** Why might `git branch -d` refuse to delete a feature branch after a squash merge?  
**Answer:** Squash creates a new commit on the destination branch without preserving the ancestry of individual feature commits; Git may not recognize the branch as merged. Verify the PR and contents before deleting.

**Q8.** In Bitbucket Cloud without Premium, does a merge check reporting insufficient approvals necessarily block merging?  
**Answer:** Not necessarily. Checks may be advisory only. Blocking merges requires the appropriate feature and configuration; verify your current permissions/plan.

**Q9.** When does a feature branch in a shared repository make more sense than a fork?  
**Answer:** When the team jointly manages the repository, developers have Write access for feature branches, and fast review/merge into a shared integration branch is desired. Forks fit models requiring a separate repository and must follow forking policies.

**Q10.** A PR is merged into `main`. Does that mean the feature is already running in production?  
**Answer:** Not yet. Merging only updates Git history on the destination branch; check Pipelines, deployments, and actual release records.

## 15. Key Takeaways

A feature branch moves through the lifecycle **update base branch → create dedicated branch → edit/test/commit → push to Bitbucket → open PR → review and CI → sync/resolve conflicts if needed → merge → clean up branch**. Git manages commits, branches, and synchronization; Bitbucket adds collaboration via PRs, permissions, branch restrictions, and merge checks; Pipelines can automate testing before release. Designing a consistent workflow, short-lived branches, and least-privilege access helps teams integrate changes safely.

### Official References

- [Atlassian — Branch a repository](https://support.atlassian.com/bitbucket-cloud/docs/branch-a-repository/): creating and checking out branches, Branching model, deleting branches after merge.
- [Atlassian — Create and push a branch](https://support.atlassian.com/bitbucket-cloud/docs/create-and-push-a-branch/): workflow for creating branches on the web and pushing commits.
- [Atlassian — Configure a project's branching model](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branching-model/): branch types and project conventions.
- [Atlassian — Branch or fork your repository](https://support.atlassian.com/bitbucket-cloud/docs/branch-or-fork-your-repository/): choosing between branches and forks.
- [Atlassian — Fork a repository](https://support.atlassian.com/bitbucket-cloud/docs/fork-a-repository/): cross-workspace fork policy changes effective 01/07/2026.
- [Atlassian — Create a pull request for review](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/): source/destination, reviewers, and PR descriptions.
- [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/): branch permissions and merge strategies.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): advisory vs. enforced merge checks.
- [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/): `pull-requests` triggers and limitations for forks.
- [Atlassian — Merge a pull request in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request-in-bitbucket-cloud/): syncing branches and resolving conflicts before merging.
