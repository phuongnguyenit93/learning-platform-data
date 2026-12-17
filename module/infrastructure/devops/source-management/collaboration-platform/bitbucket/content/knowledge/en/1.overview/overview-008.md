# Prerequisite Git Knowledge and Bitbucket Learning Sequence

## 1. Objectives and Scope

Bitbucket is a software development collaboration platform built on Git. To work effectively with Bitbucket, learners first need to understand how Git records changes, creates branches, and synchronizes source code. Only after that should they learn how to organize teams in workspaces, set repository permissions, create pull requests (PRs), review code, and automate verification/releases.

This lesson belongs to the **`COLLABORATION_BITBUCKET`** module, aiming to teach team collaboration on Bitbucket via **workspaces, Git repositories, access permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security**. Examples and UI terminology in this lesson primarily follow **Bitbucket Cloud**; Bitbucket Data Center may differ in features, UI, and operations.

After this lesson, learners will be able to:

1. Explain how Git handles version history and what collaboration capabilities Bitbucket adds.
2. Use core Git commands to complete a change lifecycle: edit → inspect → commit → push → PR → review → merge.
3. Identify a logical sequence for learning Bitbucket, knowing which Git skills are prerequisites for each feature.
4. Distinguish access permissions, branch restrictions, pre-merge checks, and automated checks via Pipelines.
5. Self-assess readiness to participate in a safe, verifiable team development workflow.

## 2. Distinguishing Git from Bitbucket

**Git** is a distributed version control system: every developer's machine can keep a copy of the repository along with its commit history. **Bitbucket** is a service for hosting Git repositories and providing tools for access management, pull requests, reviews, CI/CD integration, and external system connectivity. Learners can still use Git without Bitbucket; conversely, actions in Bitbucket are hard to understand without grasping how Git works.

| Concept | Role | Examples |
| --- | --- | --- |
| Git | Tracks versions, commit history, branches, and synchronization operations | `git add`, `git commit`, `git fetch`, `git push` |
| Bitbucket repository | Hosts the Git repository on a server, enabling shared team access | The team's `service-api` repository |
| Workspace / project | Organizes multiple members and repositories by administrative scope | Company workspace, backend team project |
| Pull request and code review | Proposes integrating changes from one branch into a target branch and discusses them before merging | PR from `feature/add-healthcheck` into `main` |
| Branch restrictions / merge checks | Governs who can write/merge and conditions to review or satisfy | `main` restricts direct pushes; PR has a passing build |
| Bitbucket Pipelines | Automatically builds, tests, packages, or deploys from repository configuration | Run unit tests when a PR is opened/updated |
| Runner | Machine/environment executing Pipeline steps; can be team-managed infrastructure | Self-hosted runner inside internal network |
| Webhook | Sends event notifications from Bitbucket to external systems over HTTP | Notify chat system when a PR is merged |

A typical collaboration flow looks like:

```mermaid
flowchart LR
    A["Local machine<br/>working tree + Git"] -->|"commit, push"| B["Feature branch<br/>on Bitbucket"]
    B -->|"open pull request"| C["Review + build status<br/>+ merge checks"]
    C -->|"allowed to merge"| D["Main branch<br/>main"]
    D -->|"push/merge event"| E["Pipelines or webhook"]
```

The diagram depicts a common workflow, **not that every PR automatically runs a Pipeline or that all merge conditions are enforced**. Those features depend on repository settings and the Bitbucket plan.

## 3. Mandatory Git Knowledge Before Learning Bitbucket

### 3.1. Repository, Commit, and Three Working Areas

A **repository (repo)** holds project files and Git-managed version history. A **commit** is a recorded snapshot of files placed in the staging area; a commit has an identifier, author, timestamp, message, and link to parent commit(s). Git does not automatically create commits when you save files in an editor.

| Area | Function | Inspection or Action Commands |
| --- | --- | --- |
| Working tree | Files currently open and edited on the machine | `git status`, `git diff` |
| Staging area (index) | Selected set of changes prepared for the next commit | `git add <file>`, `git diff --cached` |
| Local repository | Commit history stored on the machine | `git commit`, `git log` |

Remember the cycle **edit file → `git diff` → `git add` → `git diff --cached` → `git commit`**. `git add` only selects content for the commit; `git commit` only updates **local** history. `git push` is required to send commits to the remote when authorized.

**Example:** You edited two files `README.md` and `config.local` but only want to share the documentation. Use `git add README.md` to stage the exact file; inspect `git diff --cached` before committing. Avoid running `git add .` out of habit without checking `git status`, as it may accidentally stage keys, data, or temporary files. `.gitignore` ignores untracked files; it **does not automatically remove** a file already tracked by Git from history.

### 3.2. Branch, HEAD, Merge, and Rebase

A **branch** is a named reference to the latest commit on a line of development, such as `main` or `feature/add-healthcheck`. **HEAD** indicates the current position you are working on. Creating a branch allows a feature to be developed and reviewed separately without directly modifying the main branch.

Operations to know:

```bash
git branch                         # List local branches
git switch main                    # Switch to main branch (if it exists)
git switch -c feature/add-docs     # Create and switch to a new branch
git log --oneline --graph --decorate --all -n 12
```

**Merge** integrates two lines of development; depending on history, Git may fast-forward or create a merge commit. **Rebase** replays a branch's commits onto a new base and changes the commit hashes of the replayed commits. Beginners should master `merge` and conflict resolution first; use `rebase` only after understanding history rewriting and agreeing on team conventions. Never unilaterally rebase/force-push a branch actively shared by multiple people.

**Merge conflicts** occur when Git cannot automatically determine how to combine changes. Conflicts must be inspected by the developer, conflict markers resolved, relevant tests run, and the merge completed; never blindly accept one side's changes wholesale.

### 3.3. Remote, origin, fetch, pull, and push

A **remote** is a configured name pointing to a repository elsewhere. By convention, `origin` is usually the remote name created on `clone`, though it can be renamed. `origin/main` is a **remote-tracking branch** storing the state of the `main` branch on the remote as of the last update, not a branch opened directly on the server.

| Command | Meaning | Key Notes |
| --- | --- | --- |
| `git clone <URL>` | Clones a repository and sets up initial remote | Requires URL and appropriate access permissions |
| `git remote -v` | Displays remotes and URLs | Useful when pushing to the wrong repository |
| `git fetch origin` | Downloads new commits/refs from remote | Does not automatically alter the active working tree |
| `git pull` | Fetches then integrates changes into current branch | Integration method depends on merge or rebase option/config |
| `git pull --ff-only origin main` | Updates current branch if fast-forward is possible | Halts if histories diverged, avoiding unintended merges |
| `git push -u origin <branch>` | Pushes branch to remote and sets upstream | Does not replace opening and reviewing a PR |

Two commonly confused situations:

- **Local `commit` succeeded yet does not appear on Bitbucket:** check the branch and `push`; commits stay local until sent.
- **New commits are visible on Bitbucket yet the local machine is stale:** run `fetch` to update remote info, then integrate changes on the right branch with `pull` or `merge` per workflow.

### 3.4. History, Diffs, and Traceability

Master `git status`, `git diff`, `git show`, and `git log` to answer three questions: *Which files changed? What changed? Which commit introduced that change into the project?* Write small, single-purpose commits with action-oriented messages, such as `docs: explain local setup` or `fix: handle missing token`.

Destructive or history-rewriting commands such as `git reset --hard` and `git push --force` should be learned separately and used with strict care. They are not required for the basic PR workflow.

## 4. Bitbucket's Organization and Collaboration Model

In Bitbucket Cloud, a practical mental model is:

```text
Workspace (organization's collaboration space)
└── Project (groups repositories by product/team)
    └── Repository (Git source code + repository settings)
        ├── Branches (main, feature/*, release/*, ...)
        ├── Pull requests / code reviews
        ├── Branch restrictions / merge checks
        └── Pipelines / webhooks / integrations
```

Each object has a distinct responsibility:

- **Workspace/project:** organizes teams and governance scope. Projects group repositories but do not replace Git repositories.
- **Repository permission:** determines who can view, write, or administer a repository. Specific permissions must be verified against actual roles and settings.
- **Branch restrictions:** set limits on branches or branch-name patterns, such as restricting direct pushes to `main` and limiting who can merge PRs.
- **Pull request:** proposes integrating a source branch into a destination branch. PRs centralize code diffs, discussions, reviewers, build statuses, and merge outcomes.
- **Merge checks:** set conditions such as approval counts, unresolved review tasks, or passing builds. **In Bitbucket Cloud, warning mode and merge blocking differ by plan/configuration; enforcing unmet checks is a Premium feature.** Do not assume a PR is automatically locked merely because the UI displays a warning.

**Reasonable permissions for a small team:** members have permission to create and push feature branches; `main` restricts direct pushes; designated users can merge after review; automated tests run when PRs update. Check both branch restrictions and the *enforce* status of merge checks to verify whether the workflow is genuinely enforced.

## 5. Dependency-Ordered Bitbucket Learning Sequence

Do not start by configuring Pipelines or admin permissions before understanding commits and branches. An ordered sequence ensures every stage yields verifiable results:

| Stage | Core Knowledge | Practice Exercise / Completion Criterion |
| --- | --- | --- |
| **0. Setup** | Install Git, configure commit name/email; understand Git authentication via HTTPS or SSH; obtain repository access | `git --version` works, demo repo cloned successfully |
| **1. Local Git** | Working tree, staging, commit, status, diff, log, .gitignore | Create two small commits; accurately explain which files are staged |
| **2. Remote sync** | Clone, origin, fetch, pull, push, upstream; distinguish local/remote branches | Push a new branch, fetch changes from another machine/person |
| **3. Branches and integration** | Feature branches, merge, diverged history, conflict resolution; intro to rebase | Resolve a simulated conflict and verify contents |
| **4. Bitbucket organization** | Workspace, project, repository; read/write/admin permissions, default branch selection | Identify the right place to create repos and who can push |
| **5. PR collaboration** | Branch → PR → reviewer → comment/task → update → approve → merge | Open a PR with a description and receive at least one review round |
| **6. Branch protection** | Branch restrictions, merge checks, merge strategy, default reviewers | Configure rules for `main` and test passing/failing PR check states |
| **7. CI/CD with Pipelines** | Config YAML, triggers, steps, build logs, environment variables, and secrets | Automatically run a test suite when a PR changes |
| **8. Integration and operations** | Webhooks, self-hosted runners, secret protection principles, troubleshooting failed pipelines | Describe events triggering webhooks and where runners execute jobs |

**Minimum sequence for developers:** stages 0–5 suffice to begin participating in daily reviews; stages 6–8 are required when responsible for quality governance, system integration, or releases. Learners should still understand the basic intent of stages 6–8 even without admin permissions.

### Key Dependencies to Remember

- Without understanding **commits and staging**, it is hard to evaluate the actual contents of a PR.
- Without understanding **branches, remotes, and merges**, it is hard to resolve PR conflicts or branches lagging behind `main`.
- Without understanding **repository permissions**, it is hard to distinguish Git authentication errors from missing push/merge permissions.
- Without understanding **PRs and build statuses**, it is hard to configure appropriate merge checks.
- Without understanding **Pipelines**, it is hard to decide when a dedicated runner is needed versus when a notification webhook suffices.

## 6. End-to-End Practice: Integrating a Change into `main`

Suppose a team has a repository named `du-an-mau` with main branch `main` and wants to add project run instructions in `README.md`. The URL, workspace name, and branches below are **examples** and must be replaced with values provided by your administrator. The example uses Git 2.23+ for the `git switch` command.

### Step 1 — Set Up Identity and Fetch Source Code

```bash
git --version
git config --global user.name "Nguyen Van A"
git config --global user.email "a@example.com"

git clone https://bitbucket.org/workspace-mau/du-an-mau.git
cd du-an-mau
git remote -v
git status
```

The name and email above are illustrative only; use identity details accepted by your team. `user.email` is metadata attached to commits, **not a login password/token**. For Bitbucket Cloud, use an organization-approved authentication method (such as an SSH key or a compatible token mechanism for HTTPS); never embed secrets in URLs or commits.

### Step 2 — Create a Branch and Prepare a Commit

```bash
git switch main
git pull --ff-only origin main
git switch -c feature/docs-onboarding

# Edit README.md in an editor before running the commands below.
git status --short
git diff -- README.md
git add README.md
git diff --cached
git commit -m "docs: add onboarding instructions"
git push -u origin feature/docs-onboarding
```

At this step, be able to explain why local commits exist yet no PR has appeared: **push** only transfers branches/commits to Bitbucket; a **PR is a separate collaboration action** created in the UI or via API.

### Step 3 — Open a PR and Conduct Code Review

1. In the Bitbucket repository, create a PR from **`feature/docs-onboarding` → `main`**.
2. Write a title indicating the goal, describing the **problem**, **what changed**, **verification steps**, and any risks. Avoid PRs bundling unrelated goals.
3. Add reviewers familiar with the modified code/docs. Reviewers inspect the diff, ask questions, create tasks, or request changes when needed.
4. The author updates content on the **same branch** with new commits and pushes; the PR automatically updates its diff.
5. Once discussions and tests finish, an authorized user selects the merge strategy per repository convention.

Short PR description template:

```markdown
## Purpose
Add project run instructions so new members can set up their environment independently.

## Changes
- Added installation steps and verification commands.
- Updated environment variable descriptions (without placing secret values in docs).

## Verification
- Followed instructions end-to-end on a clean environment.
- No production runtime code modified.
```

**Quality code review** is not just clicking Approve. Reviewers should check correctness, change scope, testability, sensitive information, compatibility, and any remaining open feedback.

### Step 4 — Handling When a Branch Conflicts with `main`

If someone else edited the same section of `README.md` on `main`, the author can pull new changes into the feature branch via merge:

```bash
git switch feature/docs-onboarding
git fetch origin
git merge origin/main
```

If Git reports a conflict: run `git status` to locate conflicted files; open the file, edit blocks marked with `<<<<<<<`, `=======`, `>>>>>>>`; verify the result, then continue:

```bash
git add README.md
git commit
git push
```

The final `git add` and `git commit` commands apply **when completing a merge that paused due to conflicts**. If the merge succeeded cleanly, Git may have already created the merge commit with no extra commit needed. You can run `git merge --abort` to cancel an in-progress conflicted merge if not ready to resolve it. Always run relevant tests and inspect the diff afterward.

### Step 5 — Merge and Re-Sync the Local Machine

After an authorized user integrates the PR per policy:

```bash
git switch main
git pull --ff-only origin main
git log --oneline --graph --decorate -n 10
```

Verify the changes appear on `main` and history matches the chosen merge strategy. When a PR uses **squash merge**, Git may not recognize the feature branch's commits as direct ancestors of `main` even though their content was integrated; therefore, do not delete branches assuming commit histories always match.

## 7. After Git and PRs: Learning Bitbucket Features by Role

### 7.1. Branch Restrictions, Merge Checks, and Merge Strategies

Once comfortable opening and reviewing PRs, move to protecting shared branches:

- **Branch restrictions** answer: *Who can push directly? Who can merge into `main`?* Rules can apply to a single branch or a naming pattern.
- **Merge checks** answer: *Has the PR met review and test conditions?* Examples: approval count, unresolved review tasks, build status of the latest commit.
- **Merge strategy** answers: *What will Git history look like after integration?* Merge commit, squash, and fast-forward produce different history shapes.

**Service plan note:** Bitbucket Cloud supports displaying/warning on certain merge checks across plans, yet **blocking merges when checks fail** requires enforcement capabilities included in an eligible plan, currently **Premium** per documentation. Administrators must verify with a test PR that fails conditions rather than checking a box and assuming safety.

### 7.2. Bitbucket Pipelines: Automating Change Verification

**CI** (Continuous Integration) typically runs build, lint, and tests on code changes. **CD** (Continuous Delivery/Deployment) continues preparing or executing releases per approved workflow. Bitbucket Pipelines defines steps in `bitbucket-pipelines.yml` at the **repository root**.

Example **strictly for a Node.js project** with `package.json`, a valid lockfile, and a `test` script:

```yaml
image: node:24

pipelines:
  pull-requests:
    '**':
      - step:
          name: Test changes in PR
          script:
            - npm ci
            - npm test
```

When Pipelines is enabled and a PR matches the trigger, Bitbucket runs the step, stores logs, and reports build status. `npm ci` requires a lockfile; projects in other languages must substitute matching images/commands. **A successful pipeline run does not automatically enforce merge blocking**: requiring a green build before merging requires configuring merge checks and verifying plan enforcement.

Next topics to learn include branch/tag triggers, custom pipelines, environment variables, caches, artifacts, deployments, job permissions, and reading failure logs. Secrets must be stored in proper variable/secret management mechanisms; never write tokens directly into YAML.

### 7.3. Runners and Webhooks: Similar Names, Different Jobs

| Component | Trigger / Input | Output | When to Study Deeply |
| --- | --- | --- | --- |
| Pipeline step | Trigger condition in `bitbucket-pipelines.yml` | Runs build/test/deploy scripts and returns status | When automating code quality |
| Self-hosted runner | Pipeline dispatches job to runner with matching labels | Job runs on team-managed infrastructure | When specialized environments or internal network connectivity are required |
| Webhook | Events such as push, PR create/update/merge | Sends HTTP request with payload to external endpoint | When notifying chat systems, issue trackers, or custom services |

A runner is **not** a webhook receiver, and a webhook **does not execute Pipeline test commands by itself**. For self-hosted runners, evaluate network access permissions, process isolation, secret storage, untrusted code execution risks, and runner version updates. For webhooks, use HTTPS and a **webhook secret**; on the receiving side, verify the HMAC signature over the **raw request body** (`X-Hub-Signature` header) using constant-time comparison before processing events.

## 8. Core Security Practices to Learn in Parallel

1. **Least privilege:** grant exact read, write, and admin rights per person or tool; periodically audit access when roles change.
2. **Protect the main branch:** restrict direct pushes and mandate review/testing; verify whether checks are enforced on the active plan.
3. **Protect secrets:** never commit API tokens, SSH private keys, passwords, or `.env` files containing secrets; store sensitive data using organization-approved mechanisms.
4. **Respond properly to secret leaks:** revoke/rotate the secret immediately; deleting content in a subsequent commit **does not remove** the secret from earlier Git history.
5. **Secure authentication:** use SSH keys or token mechanisms suited to the connection type; protect accounts with multi-factor authentication when supported and comply with company policy.
6. **Do not trust external input:** PRs from untrusted sources, environment variables, webhook payloads, and runners with system privileges all require privilege limits and validation before execution.

## 9. Common Errors and Self-Diagnosis

| Symptom | Common Cause | Diagnostic Steps |
| --- | --- | --- |
| `fatal: not a git repository` | Command run outside the repo directory | Check working directory, navigate into the cloned repo folder |
| Commit created locally yet missing in Bitbucket | Not pushed yet, or pushed to wrong remote/branch | `git status -sb`, `git remote -v`, `git branch -vv` |
| Push rejected as `non-fast-forward` | Remote has new commits not yet integrated locally | `git fetch origin`, inspect history, then merge/rebase per convention |
| `Permission denied (publickey)` or 401/403 error | Incorrect SSH key, token, URL, or repository permission | Check URL type, auth method, and granted permissions |
| PR reports conflict | Source/destination branches have changes that cannot auto-merge | Fetch destination branch, resolve conflicts on feature branch, run tests |
| Pipeline does not run | Pipelines not enabled, missing/invalid config, or trigger mismatch | Check YAML file at repo root, triggers, and Pipelines page |
| Green pipeline yet merge still blocked / unblocked | Merge checks differ from build status; enforcement depends on config/plan | Check branch restrictions, check rules, and test an ineligible PR |
| Webhook produces no expected result | Wrong endpoint, event trigger, auth, or payload handling | Inspect delivery history, HTTP status codes, and receiver logs |

To inspect the overall state before fixing synchronization errors, run:

```bash
git status -sb
git branch -vv
git remote -v
git log --oneline --graph --decorate --all -n 15
```

Read the output before deciding to merge/rebase or fix permissions. Never resolve push errors by force-pushing indiscriminately.

## 10. Integrated Practice and Completion Criteria

**Scenario:** Two members, An and Binh, collaborate on a demo repository in Bitbucket. An has permission to create feature branches but cannot push directly to `main`; Binh is assigned as reviewer. The goal is to update documentation and pass the change through every control gate.

1. An clones the repository, creates branch `feature/update-guide`, edits a single file, reviews the diff, stages and commits with a clear message, then pushes.
2. An opens a PR to `main`, stating the goal and verification evidence; Binh inspects the diff and leaves at least one actionable comment.
3. An updates the branch to address the comment. If a simulated conflict arises, An resolves it on the branch and re-tests.
4. The team enables a Pipeline running project-appropriate checks; if granted admin permissions, tries configuring branch restrictions and merge checks on the demo repo.
5. Binh confirms the PR meets policy and merges with appropriate permissions; both fetch/pull to verify the latest `main`.
6. The team interprets a webhook event emitted when the PR merges and states when a self-hosted runner is needed instead of Bitbucket-hosted runners.

**Self-assessment checklist:**

- [ ] Accurately explain differences among working tree, staging area, local commits, and branches on Bitbucket.
- [ ] Use `status`, `diff`, `add`, `commit`, `fetch`, `pull`, and `push` in the right context.
- [ ] Distinguish `main`, feature branches, and `origin/main`.
- [ ] Open a PR with clear purpose, change scope, and verification steps.
- [ ] Know how to respond to reviews, update PRs, and resolve merge conflicts.
- [ ] Clearly state differences among repository permissions, branch restrictions, and merge checks.
- [ ] Read a basic Pipeline config and locate logs when a job fails.
- [ ] Distinguish webhook and runner functions and state how secrets are protected for each.
- [ ] Explain why a warning-only merge check does not necessarily block merging.

If the first three items are not yet solid, practice more Git on a demo repository before configuring CI/CD; those foundational skills determine whether Bitbucket is used properly.

## 11. Official References

- [Pro Git – Recording Changes to the Repository](https://git-scm.com/book/en/v2/Git-Basics-Recording-Changes-to-the-Repository): working tree, staging, and commits.
- [Pro Git – Remote Branches](https://git-scm.com/book/en/v2/Git-Branching-Remote-Branches) and [Rebasing](https://git-scm.com/book/en/v2/Git-Branching-Rebasing): branch synchronization, merge/rebase.
- [Atlassian – Get started with Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-cloud/): setting up repositories, branches, and pull requests.
- [Atlassian – Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/) and [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): reviews, branch restrictions, and merge conditions.
- [Atlassian – Get started with Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines): configuring and running CI/CD.
- [Atlassian – Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/) and [Manage webhooks](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/): running jobs on self-managed infrastructure and verifying webhooks.

> **Takeaway:** Git provides the versioning mechanism; Bitbucket organizes people, permissions, and workflows around Git. An effective learning sequence is **basic Git → Git with remotes → branches/merges → workspaces and repositories → PRs/reviews → branch protection → Pipelines → webhooks/runners and security**.
