# Completing Your First Change Cycle from Clone to Merge

## 1. Lesson Objectives

In Bitbucket Cloud, a team source code change typically goes through these steps: **copy repository locally (clone) → create branch → edit → verify → commit → push → open pull request (PR) → code review → merge**. This is the foundational workflow that lets learners collaborate with Git while keeping change history clear and controlling quality before integration.

After this lesson, you will be able to:

- Clone the right repository from a workspace on Bitbucket Cloud and identify the default branch.
- Create a dedicated feature branch, make a small change, inspect it, and commit using Git.
- Push the branch to Bitbucket, create a PR with the right **source** and **destination**, and invite reviewers.
- Read feedback, update the PR, and check merge checks/Pipelines if configured on the repository.
- Merge changes within granted permissions, sync your local working branch, and verify the result.
- Troubleshoot basic issues involving authentication, access permissions, stale branches, and merge conflicts.

> **Scope:** This lesson belongs to the **Getting Started** chapter on collaborative development in Bitbucket. The guide uses **Bitbucket Cloud** and the Git CLI. The approach also applies to projects with Bitbucket Pipelines, webhooks, runners, or security rules; detailed configuration of those tools is covered in advanced sections. Bitbucket UI and button names may change over time.

## 2. The Big Picture

```mermaid
flowchart TD
    A["Repository on Bitbucket Cloud"] --> B["git clone: copy to local machine"]
    B --> C["Create a dedicated branch from default branch"]
    C --> D["Edit documentation or source code"]
    D --> E["Verify and git commit"]
    E --> F["git push: upload branch to Bitbucket"]
    F --> G["Create pull request: source → destination"]
    G --> H["Review, discussion, and automated checks"]
    H --> I{"Merge conditions met?"}
    I -- "No" --> J["Edit further, commit, and push"]
    J --> H
    I -- "Yes" --> K["Merge PR into target branch"]
    K --> L["Sync local Git and verify result"]
```

Concepts to distinguish:

| Concept | Meaning in the Change Cycle |
| --- | --- |
| **Repository (repo)** | Git store containing source code, documentation, and commit history. In Bitbucket Cloud, a repo belongs to a workspace. |
| **Remote** | Repository copy accessed over the network. When cloning, Git usually names the default remote `origin`. |
| **Local branch** | Branch on your machine used to write changes; does not appear on Bitbucket automatically. |
| **Remote branch** | Branch pushed to the repository on Bitbucket, such as `origin/docs/first-change`. |
| **Commit** | A change record in Git history, carrying an identifier, author, and message. |
| **Push** | Sending local commits/branches to the remote when you have write access. |
| **Pull request (PR)** | Proposal to bring changes from a **source branch** into a **destination branch**, enabling diff comparison, review, and checks before merging. |
| **Merge** | Integrating accepted changes into the target branch. |

**Do not confuse `git pull` with a pull request:** `git pull` is a command that fetches and integrates changes from a remote into a local branch; a *pull request* is the workflow for proposing, discussing, and merging changes on Bitbucket.

## 3. Prerequisites to Get Started

You need:

1. An Atlassian account logged in to [Bitbucket Cloud](https://bitbucket.org/) with view access to the repository. To push to a team repository, you normally also need write access to the appropriate branches.
2. An existing practice repository in the workspace with a default branch, such as `main`. If your organization uses `master` or another name, **replace `main` throughout all examples with the actual branch name**.
3. Git CLI installed and callable from Terminal, Git Bash, or PowerShell. Check with:

   ```bash
   git --version
   ```

4. A properly configured Git authentication method with Bitbucket:
   - **SSH:** machine has an SSH key and the public key is added to your Bitbucket account; get the SSH address from the **Clone** button.
   - **HTTPS:** use Git Credential Manager when available, or a properly scoped API token per organizational policy. Do not use your Atlassian website login password as a general solution for the Git CLI.

For **API tokens** when using Git over HTTPS, commonly needed scopes are `read:repository:bitbucket` for cloning plus `write:repository:bitbucket` for pushing. Never embed tokens in URLs stored in shell history or remote configuration files. If you only have read access or the repo has branch restrictions, ask an administrator for appropriate permissions or practice on an authorized repo/fork.

Commands in this lesson use **illustrative examples**:

| Component | Example Value | In Practice |
| --- | --- | --- |
| Workspace ID | `company-demo` | Use your authorized workspace. |
| Repository slug | `team-handbook` | Use the repo name shown on Bitbucket. |
| Default branch | `main` | Verify in your repo. |
| Change branch | `docs/first-change` | Change to a unique personal branch name. |
| File to edit | `docs/quick-start.md` | Use a practice file or a change approved by the team. |

You do not need workspace admin permissions to complete this lesson, but you must be allowed to push and open PRs per repo policy. If practicing on a shared repository, pick a small, agreed-upon change.

## 4. Step 1 — Clone the Repository from Bitbucket Cloud

1. In Bitbucket, navigate to the exact **workspace → repository** you want to work on.
2. On the repo page, select **Clone**, then choose **SSH** or **HTTPS** matching what you configured.
3. Copy the **exact clone command displayed by Bitbucket**. SSH example:

   ```bash
   git clone git@bitbucket.org:company-demo/team-handbook.git
   ```

   If using HTTPS, the structure is typically:

   ```bash
   git clone https://bitbucket.org/company-demo/team-handbook.git
   ```

4. Open a terminal where you want to store the project, run the actual clone command, and enter the repo directory:

   ```bash
   cd team-handbook
   git status
   git remote -v
   git branch -a
   ```

Expected result: `git status` reports a clean working directory (*working tree clean*); `git remote -v` shows `origin` pointing to Bitbucket; `git branch -a` shows visible local and remote branches.

**Why copy the URL from the Clone button?** Actual addresses can have varying usernames, workspace IDs, and repo slugs. Typing the URL manually risks cloning the wrong repository or hitting a *repository not found* error.

> **Caution:** An HTTPS address containing a token, if passed directly in a command, can be saved in terminal history or `remote` configuration. For beginners, prefer properly configured SSH or a company-approved credential manager.

## 5. Step 2 — Verify the Base Branch and Create Your Own Branch

Before making changes, check which branch you are currently on:

```bash
git branch --show-current
git status
```

Assuming the default branch is `main`, first sync the local branch with the remote:

```bash
git switch main
git pull --ff-only origin main
```

The `--ff-only` flag only updates when history can advance cleanly without automatically creating a new merge commit. In a freshly cloned repo, this is a controlled way to fetch the latest changes. If the default branch is not `main`, use its exact name.

Next, create and switch to a new branch:

```bash
git switch -c docs/first-change
git branch --show-current
```

Expected output is `docs/first-change`. If your Git version is too old to support `git switch`, use `git checkout -b docs/first-change`.

**Why use a separate branch?** The default branch is usually where multiple members integrate changes. Creating a personal branch lets you work independently, request reviews, and follow branch protection rules, avoiding direct pushes to `main`.

Branch naming conventions vary by team: `feature/short-description`, `fix/issue-id`, `docs/first-change`. If the team links Bitbucket with Jira, branch/commit names may need an issue key per project rules.

## 6. Step 3 — Edit, Verify, and Commit

### 6.1. Make a Small, Easy-to-Review Change

For example, you are asked to add a quick-start guide for a test project:

- Open `docs/quick-start.md` in your editor. If the file does not exist yet, create the `docs` directory and new file **only when permitted by the exercise**.
- Add a short instructional section, such as prerequisites and project run commands.
- Save the file and return to the terminal.

Never commit passwords, SSH private keys, API tokens, `.env` files, customer data, or other confidential information to Git. Ensure the change complies with repository guidelines.

### 6.2. Inspect Changes Before Staging

```bash
git status
git diff
git diff --check
```

- `git status` indicates modified, new, and unstaged files.
- `git diff` shows **unstaged** changes to Git-tracked files; for new *untracked* files, this command will not display content yet.
- `git diff --check` helps catch certain whitespace formatting issues.

If this is a software project, run the checks appropriate for your change, such as unit tests, linting, or builds **per the project's official instructions**. Do not assume every repository uses the same build tool.

### 6.3. Stage the Exact File and Create a Commit

```bash
git add docs/quick-start.md
git diff --cached
git status
git commit -m "docs: add first quick-start guide"
```

At the `git diff --cached` step, you should see the exact content intended for the commit. Use `git add .` only after reviewing all changed files and confirming none are out of scope.

If Git prompts for author information, set your Git name and email to your work identity:

```bash
git config user.name "Nguyen Van An"
git config user.email "an@example.com"
```

These two commands configure settings **for the current repository** (without `--global`). Replace the example values with team-approved details. Git author name/email differs from the display name in your Atlassian profile; accurate Git config supports change traceability. Then re-run the commit command.

### 6.4. Verify the Commit Was Created

```bash
git status
git log -1 --oneline
```

If no uncommitted changes remain, `git status` will report working tree clean. `git log -1 --oneline` displays the abbreviated commit hash and the message you wrote.

**Best practice:** Each commit should represent one purposeful change. For instance, a documentation change should contain only documentation; avoid mixing unrelated security config edits or feature changes into the same commit unnecessarily.

## 7. Step 4 — Push the Branch to Bitbucket

The first time you upload a new branch to the remote:

```bash
git push -u origin docs/first-change
```

`origin` is the remote of the cloned repo. The `-u` option establishes tracking between the local `docs/first-change` branch and the remote branch. For subsequent commits on the same branch, you can usually just run:

```bash
git push
```

Open Bitbucket, go to the repository's **Branches** list or source page, and confirm `docs/first-change` appears.

If a push is rejected, read the message carefully: the account may lack write permissions, lack Git authentication, or the branch may be restricted. Do not try pushing to `main` or using `--force` to bypass errors. When organizational restrictions block you, ask the repo owner for assistance.

## 8. Step 5 — Create a Pull Request from the Change Branch

From the repository page on Bitbucket Cloud:

1. Select **Create → Pull request** (or open **Pull requests** and choose to create a new one per the current UI).
2. Double-check both ends of the PR carefully:

   | Field | Illustrative Value | Role |
   | --- | --- | --- |
   | **Source** | `docs/first-change` | Branch containing the commits you pushed. |
   | **Destination** | `main` | Branch that should receive the changes. |
   | **Title** | `docs: add first quick-start guide` | Summary of the intended outcome. |
   | **Reviewers** | Assigned members | People who inspect the diff, leave feedback, and approve per repo permissions. |

3. Write a description helping reviewers understand **why the change is needed**, **what changed**, **how you verified it**, and **key notes**.
4. Inspect the **Diff** and **Commits** tabs to ensure no sensitive files, out-of-scope edits, or unwanted commits are included.
5. Select **Create pull request**.

Example PR description:

```markdown
## Purpose
Add a quick-start guide for new project members.

## Changes
- Added prerequisites section in docs/quick-start.md.
- Added steps to open and run the sample application.

## Verification
- Re-read the document and checked links.
- git diff --check: no whitespace errors found.

## Notes
Documentation change only; no source code or deployment configs modified.
```

**Distinction:** A PR is not a merge yet. Creating a PR only opens a proposal for teammates to review together. The source branch and commits remain separate until a merge action occurs.

## 9. Step 6 — Review, Automated Checks, and Updating the PR

### 9.1. Reading Reviews and Addressing Feedback

Reviewers can:

- Read the diff and commit history, and ask questions at the PR, file, or code-line level.
- Post comments or tasks that need resolution.
- Select **Approve** when the content meets review criteria and team rules.

When reviewers request edits, **continue working on the same branch that has the open PR**:

```bash
git switch docs/first-change
# Edit file per feedback using your editor
git diff
git add docs/quick-start.md
git commit -m "docs: clarify setup steps after review"
git push
```

Bitbucket will update the PR's diff/commits based on the pushed source branch. Reply to important comments, mark tasks resolved per granted permissions, and ask reviewers to take another look. Repo policy may require re-approval after new commits are pushed.

### 9.2. Checking Merge Checks and Bitbucket Pipelines

Before merging, check the signals on the PR page:

| Signal | Meaning | Recommended Action |
| --- | --- | --- |
| **Approvals** | Whether reviewers have approved up to the required count. | Wait for the required number of approvals if enforced by rule. |
| **Unresolved tasks** | Issues flagged by reviewers that need resolution. | Address and discuss them; do not ignore tasks. |
| **Build / Pipelines status** | If the repo has CI/CD, pipelines may test, lint, or build the commit/PR. | Open logs of failed steps, fix the root cause, and push again. |
| **Merge checks / branch restrictions** | Team rules applied to the destination branch, such as required reviews or passing builds. | Satisfy the requirements; do not ask to disable protections just to merge faster. |
| **Conflicts / branch behind** | Source branch may conflict or lack recent changes from the destination branch. | Sync and resolve conflicts before merging. |

Not every repository enables Pipelines or requires the same number of approvals. Actual conditions depend on workspace/repository settings, account permissions, and team policies. Webhooks or runners may participate in automation, yet **you do not need to set them up yourself** to complete your first change cycle.

### 9.3. When `main` Has Changed While You Were Working

Suppose someone else just merged changes into `main`. Before acting, ensure uncommitted work is committed or safely stashed. A beginner-friendly way is to integrate the target branch into your working branch:

```bash
git switch docs/first-change
git fetch origin
git merge origin/main
```

If there are no conflicts, Git updates your local branch history. Re-check changes/tests, then:

```bash
git push
```

If a **merge conflict** occurs:

1. Run `git status` to see conflicted files.
2. Open each file and inspect `<<<<<<<`, `=======`, `>>>>>>>` blocks to choose the right content or combine them sensibly.
3. Remove conflict markers, save the file, and run appropriate checks.
4. Run `git add <resolved-file-path>`, then `git commit` to conclude the merge if prompted by Git.
5. Run `git push` and re-check the PR.

If you want to cancel an in-progress merge before completing it, you can use `git merge --abort`, provided you understand its impact on your current state. Never use `git push --force` on a shared branch merely to handle conflicts.

> Many teams use **rebase** or Bitbucket's **Sync** feature instead of merging the target branch into the source branch. For your first exercise, follow whichever workflow your team specifies. Rebasing rewrites commits and requires extra care when a branch is used by others.

## 10. Step 7 — Merge the Pull Request

Proceed to merge only when:

- The diff is accurate and contains no secrets.
- Necessary feedback has been addressed.
- Review, testing, and repository **merge checks** are satisfied.
- The person merging holds merge permissions per team policy.

On the PR, an authorized user selects **Merge**, verifies the **destination branch** and merge options, and confirms. Bitbucket may allow multiple merge strategies depending on configuration:

| Option | How Changes Appear in History | When to Consider |
| --- | --- | --- |
| **Merge commit** | Preserves source branch commits and may add a merge commit. | Want to retain branch context and review history. |
| **Squash** | Combines PR changes into a single commit on the destination branch. | Want clean target history when a PR has many small commits. |
| **Fast-forward** | Advances the branch pointer when history permits, usually without creating a merge commit. | When project policy allows it and the commit graph is compatible. |

If the project specifies a strategy, follow that rule. Do not pick squash just because the UI offers it, since this affects history and commit hashes used for traceability.

Once complete, the PR typically shows **Merged**, along with who merged it and when. Bitbucket may offer to delete the source branch after merging; only use this when certain the branch is no longer needed for other work.

**Don't see the Merge button or it is blocked?** This could be missing permissions, insufficient approvals, failing builds, unresolved tasks, conflicts, or target branch rules blocking merges. Read the specific message on the PR and coordinate with your lead; do not assume it is a UI bug.

## 11. Step 8 — Sync Local and Verify Result

After the PR is merged into `main`, switch back to the base branch and pull the latest state:

```bash
git switch main
git pull --ff-only origin main
git status
git log -5 --oneline
```

Verify that `docs/quick-start.md` on `main` now includes your changes. You can open **Source/Commits** on Bitbucket to cross-check. If the PR was merged via squash, the commit on `main` may have a different hash from the commits on the feature branch; verify **content and PR status**, rather than looking only for the old commit hash.

When the feature branch is no longer needed, consider deleting it following your team's cleanup process. `git branch -d docs/first-change` deletes the local branch only if Git deems deletion safe; with squash PRs, Git may not consider the old commits merged and refuse this command. Do not use `-D` until you are certain all needed changes are present on the target branch.

**Final state of a successful change cycle:**

```text
Bitbucket Repository (origin)
  main  ──────────────────────●  (contains approved changes)
             ↑                │
     PR from docs/first-change│
             └── reviewed ────┘

Local Machine
  main  ── git pull --ff-only ──> updated with target branch content
```

## 12. Common Issues and How to Resolve Them

| Symptom | Common Cause | Remediation |
| --- | --- | --- |
| `Repository not found` on clone | Wrong URL, not invited to private repo, or wrong account used. | Get the URL from **Clone**, verify repo permissions and auth account. |
| `Permission denied (publickey)` | SSH key not loaded or not added to Bitbucket. | Check SSH config and public key linked to the right account. |
| `Authentication failed` over HTTPS | Inappropriate auth method, wrong/expired/under-scoped token. | Use Git Credential Manager or a properly scoped API token; do not enter web passwords instead of tokens unless supported. |
| `nothing to commit, working tree clean` | No new edits or changes were already committed. | Check `git status`, repo directory, and contents of the edited file. |
| `src refspec ... does not match any` | Branch name being pushed does not exist locally or has no commits yet. | Check `git branch --show-current`, `git log -1`, and the branch name in the push command. |
| `non-fast-forward` on push | Remote branch has new commits you lack. | `git fetch`, inspect history, and sync per team workflow; avoid force pushing. |
| PR shows wrong files or too many commits | Wrong source/destination chosen, branched from an old base, or out-of-scope files staged. | Inspect **Diff/Commits** tabs and fix the local branch properly before requesting review. |
| PR cannot be merged | Insufficient reviews, open tasks, failing pipeline, branch restriction, or conflict. | Read the exact blocker in the PR and satisfy the required condition. |
| Merged, yet changes aren't visible locally | Local `main` not updated yet or currently on a different branch. | `git switch main`, `git pull --ff-only origin main`; inspect file contents. |

## 13. Verifiable Hands-On Exercise

**Scenario:** A documentation team starts a project with the `team-handbook` repo. You are asked to add a short guide for new members and submit a PR for a colleague to review before bringing it into the default branch.

**Tasks:**

1. Clone the authorized repo, verify `origin` and the default branch.
2. Create a personal branch, such as `docs/<initials>-first-change`, from the up-to-date default branch.
3. Create/edit a Markdown file per team requirements, adding about 5–15 meaningful guide lines.
4. Inspect diff, run relevant checks, stage the right file, and create a commit with a clear message.
5. Push the branch to Bitbucket. Open a PR targeting the default branch with an appropriate title, description, check notes, and reviewers.
6. Ask a reviewer for feedback; if there are comments, edit on the same branch and push an additional commit.
7. Once all repo conditions are met, an authorized user merges the PR.
8. Pull the latest target branch locally and verify the changed content is present.

**Result logging template (containing no secrets):**

```text
Workspace / Repository: ...
Destination branch: ...
Change branch: ...
Edited file: ...
Commit message: ...
Diff/checks verified: ...
Pull request link: ...
Review / build status: ...
Final PR status: ...
Synced local destination branch: Yes/No
```

### Evaluation Criteria

| Criterion | Passed When |
| --- | --- |
| Isolation | Changes were made on a dedicated branch, not pushed directly to the default branch. |
| Accuracy | PR has the correct source/destination and includes only assigned changes. |
| Reviewability | Commit and PR description are clear; diff was inspected and review feedback addressed properly. |
| Quality | Mandatory repo checks and merge checks were completed, if configured. |
| Cycle completion | PR was merged with proper permissions, changes appear on the destination branch, and local is synced. |

If you only have read access to the repository or lack a reviewer/merge permission, you can complete the local steps on an authorized practice repository and **clearly note the blocked step and reason**. Do not alter workspace permissions or disable merge checks just to reach Merged status.

## 14. Key Takeaways

- **Clone** creates a local Git copy; **branch** isolates personal work; **commit** records history; **push** uploads the branch to Bitbucket.
- **Pull request** brings changes into the collaborative workflow with reviews, discussions, and checks before merging.
- **Source** must be the branch containing changes, and **destination** is the branch receiving changes; verify both before creating a PR.
- **Merge checks, Pipelines, access permissions, and branch restrictions** protect the integration branch; each repository may configure them differently.
- After merging, **update the destination branch locally** and confirm the changes appear to finish a complete change cycle.

## Official References

- [Atlassian — Clone a Git repository](https://support.atlassian.com/bitbucket-cloud/docs/clone-a-git-repository/)
- [Atlassian — Clone and make a change on a new branch](https://support.atlassian.com/bitbucket-cloud/docs/clone-and-make-a-change-on-a-new-branch/)
- [Atlassian — Create a pull request for review](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/)
- [Atlassian — Review a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-a-pull-request/)
- [Atlassian — Merge a pull request in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request-in-bitbucket-cloud/)
- [Atlassian — Using API tokens with Git commands](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/)
- [Atlassian — Change the remote URL to your repository](https://support.atlassian.com/bitbucket-cloud/docs/change-the-remote-url-to-your-repository/)
