# Creating, Editing, and Committing Files via the Web Interface

## Objectives and Context

In the **Code Browsing and Editing** chapter of the **COLLABORATION_BITBUCKET** module, source code changes usually take place via Git on a personal machine and are then pushed to Bitbucket Cloud for review and integration. However, teams sometimes only need to fix a documentation line, update an application run guide, add a Markdown file, or handle a minor change. Bitbucket Cloud includes an **in-browser editor**, allowing you to create, edit, and commit files without cloning the repository locally.

This lesson walks through the workflow in a collaborative system with **workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and releases**. After this lesson, you can:

1. Open the right repository and branch on the **Source** page, distinguishing what you can view from what you are allowed to write.
2. Create a new text file via **Add file**, edit an existing file via **Edit**, and inspect **View diff**.
3. Write meaningful commit messages, and verify that the commit appears on the right branch and in Git history.
4. Choose the **branch → commit → pull request → review** workflow instead of writing directly to a protected branch.
5. Recognize limitations of the web editor, impacts on Pipelines/webhooks, and common errors caused by access permissions or branch restrictions.

> **Scope:** Instructions apply to **Bitbucket Cloud** at https://bitbucket.org. Button names/positions in the UI may change depending on time, account permissions, or repository state. Examples such as `team-platform/docs-demo` and usernames are simulated. Practice creating commits only in test repositories where you have write permission.

## 1. Understanding Web File Editing

### 1.1. Source, Branch, File, and Commit

Bitbucket displays repository content according to a specific **branch** or commit. For example, when viewing `Source` on the `main` branch, you are seeing file states at the current commit of `main`. If you switch the branch selector to `docs/web-edit-practice`, the same file name may have different contents.

| UI Component | Purpose | What to Check |
| --- | --- | --- |
| **Workspace / repository** | Identifies the repository being worked on | Right team and repository, not a fork or wrong production repo |
| **Source** | Views the directory tree and file contents | Right file path and branch |
| **Branch selector** | Selects a branch to view/edit | Prefer a working branch; do not edit `main` directly |
| **Add file** | Creates a new file in the repository | File name/path, content, target branch |
| **Edit** | Opens the editor for an existing file | Editing the intended version |
| **View diff** | Compares new content against the saved version | Check every added/removed line |
| **Commit** | Saves changes as a Git commit in Bitbucket | Commit message, save location, PR option |
| **Commits / History** | Views history and the newly created commit | New commit appears on the right branch |
| **Pull requests** | Proposes merging changes after review | Source/destination, reviewers, build checks |

**Web commits differ from local commits:** When using Bitbucket's editor and confirming `Commit`, changes are written directly into the repository on Bitbucket according to the chosen flow. You **do not need to run `git add`, `git commit`, or `git push`** on your laptop. If you already have a local clone, it **does not automatically receive** the new commit; you must fetch/pull appropriately before continuing work locally.

~~~mermaid
flowchart LR
    A["Source in Bitbucket<br/>select right branch"] --> B["Add file or Edit"]
    B --> C["View diff<br/>verify changes"]
    C --> D["Commit changes"]
    D --> E["Commit on branch<br/>in Bitbucket"]
    E --> F["Pull request / review"]
    F --> G["Merge after meeting checks"]
~~~

### 1.2. What Permissions Are Required?

You must distinguish **being able to open the editor** from **being able to write commits to the upstream repository**.

| Situation | Expected Outcome |
| --- | --- |
| Have **Write** permission on the repository and allowed to write to the selected branch | Can save commits directly to an allowed branch; depending on the flow, can opt to create a pull request |
| Have **Read** permission without Write | The `Edit` button may still appear; Bitbucket may offer to create a fork, commit to the fork, and open a PR back to the upstream repo **if forking is available** |
| Repository or workspace disallows forks / user cannot create an appropriate fork | Cannot rely on the "Edit with Read" flow to contribute; an admin must grant a valid workflow |
| Have **Write** but the branch is restricted (e.g., `main`) | Direct commits may be rejected; create an allowed branch and open a PR |
| No read permission on a private repository | Cannot view or edit that repo's contents |
| Only **Read** permission on a public repository | Can read source, which does not grant permission to commit to the upstream repo's branches |

Atlassian documentation explains that users with only Read permission may see `Edit`; upon committing, the product may use a **fork + pull request** flow rather than writing to the upstream repository. However, effective **July 1, 2026**, Bitbucket Cloud no longer supports creating **new forks in another workspace**; new forks must reside in the parent repository's workspace and remain subject to repository creation permissions and forking policies. Therefore, the lab below uses an account granted **Write** permission on a test repository and dedicated branch.

**Principle:** A lesson on web editing does not bypass permission workflows. Authorized commits must still respect team branch restrictions, reviews, and merge checks.

## 2. Preparing the Repository and Practice Branch

### 2.1. Prerequisites

Prepare a **dedicated practice Git repository**, for example:

~~~text
Workspace: team-platform
Project:   LEARNING
Repository: docs-demo
Visibility: Private
Default branch: main  (illustrative only; real repos may use another name)
Account:   Atlassian account with Write permission on docs-demo
~~~

The repository should already have at least one committed file, such as `README.md`. Some `Add file` UI flows only appear after the repository contains at least one file/commit; if the repo is completely empty, initialize a README when creating the repository or follow repository initialization instructions before opening `Source`.

Pre-flight checks:

1. Sign in to Bitbucket Cloud with your right Atlassian account.
2. Select the workspace and open the practice repository.
3. In the repository sidebar, select **Source**.
4. Check the workspace name, repository name, and **current branch**; do not assume the default branch is always `main`.
5. Ensure you can open `README.md` or another text file.

### 2.2. Creating a New Branch via the Web UI

If the team requires reviews, create a branch **before** modifying files:

1. In the repository, select **Create → Branch** (may appear in the **This repository** menu).
2. Choose a **Branch type** if the repository uses a branching model.
3. Enter a concise name, such as `docs/web-editor-practice`.
4. Verify the base branch from which the new branch is created; pick the stable branch per team policy.
5. Select **Create**.
6. Return to **Source**, and select `docs/web-editor-practice` in the branch selector if not already selected.
7. Verify the displayed branch name **immediately before** clicking Add file or Edit.

Branch names should use letters, digits, `-`, `_`, `/`, and `.` per team conventions; avoid confusing characters. If branch restrictions block creating or writing to a branch, ask the owner which branches are permitted.

~~~text
main (base branch, protected)
 |
 +-- docs/web-editor-practice (practice branch)
       |
       +-- commit: docs: add editing practice note
       +-- commit: docs: clarify web editing steps
       |
       +-- pull request → main
~~~

The new branch does not automatically alter `main`. Files created or edited on the practice branch exist only on that branch until changes are merged.

## 3. Creating a New File Directly on the Source Page

### 3.1. Web Workflow Steps

Atlassian documents adding a new file from **Source → More actions (…) → Add file**:

1. Open the right repository → **Source**.
2. Select branch `docs/web-editor-practice` in the branch selector.
3. Find **More actions (…)** or the actions menu on the Source page and select **Add file**.
4. On the file creation screen, confirm the **Branch with new file** or target branch field is `docs/web-editor-practice`. If it shows `main`, go back and select the right branch.
5. Enter the new file name `WEB_EDITING_LAB.md`. Check that it does not collide with an existing file.
6. In the editor area, enter the illustrative Markdown content below.
7. Select the matching **Syntax mode** (Markdown if available) for readability; this adjusts syntax highlighting and does not transform file content.
8. Use **View diff/preview** if provided by the UI to inspect the file to be added.
9. Select **Commit**; when the **Commit changes** dialog appears, enter a clear message and click **Commit** again.
10. Wait to be redirected to commit details or Source; verify the file name appears in the new branch's file tree.

Sample content to paste into the file:

~~~markdown
# Bitbucket Cloud Web File Editing Practice

## Purpose
Record a small documentation change through the Source interface.

## Workflow
1. Select the right branch.
2. Verify content before committing.
3. Open a pull request for review.
~~~

Suggested commit message:

~~~text
docs: add web editing practice note
~~~

**Note:** If you are viewing a subdirectory, pay attention to the **file path** where the file will be saved. Names with `/` in some fields may represent directory paths; for this initial exercise, create the file at the root directory for easy inspection. Do not accidentally create `WEB_EDITING_LAB.md` in a different project/repository due to similarly named browser tabs.

### 3.2. What Does a New Commit Contain?

A Git commit records a change referenceable by a **commit hash**. After creating a file via the web:

- Branch `docs/web-editor-practice` gains a new commit with the message above.
- `Commits` or `History` shows the commit and change contents.
- `WEB_EDITING_LAB.md` appears in Source when viewing the right branch.
- The `main` branch remains unchanged until merged.
- If a build is configured to run on branch/push events, Bitbucket Pipelines or webhooks **may be triggered** by the new commit. Actual behavior depends on the repository's triggers/filters.

Do not confuse **uncommitted draft content in the editor** with **changes saved in Git**. Navigating away or closing the browser before confirming the commit can discard unsaved edits.

## 4. Editing an Existing File with the Web Editor

### 4.1. Opening the Right File and Branch

1. Go to the repository's **Source** and select branch `docs/web-editor-practice`.
2. Select `WEB_EDITING_LAB.md` in the file tree. If there are many files, use **Filter files** to locate it.
3. Click **Edit** on the file view screen.
4. Observe editor options: **Syntax mode**, **Indent mode**, **Indent size** (when using Spaces), and **Line wrap**.
5. Modify the file content. Edit only the section relevant to the task; avoid reformatting the whole file as it produces diffs that are hard to review.

Example updating the **Workflow** section from:

~~~markdown
## Workflow
1. Select the right branch.
2. Verify content before committing.
3. Open a pull request for review.
~~~

to:

~~~markdown
## Workflow
1. Select the right repository and practice branch.
2. Review the diff before confirming the commit.
3. Write a commit message describing the purpose of the change.
4. Open a pull request and invite appropriate reviewers.
~~~

### 4.2. Viewing the Diff Before Committing

Select **View diff** to inspect differences between your draft content and the existing version in Bitbucket. When you want to return to editing, select **Edit file**.

Diffs typically show:

- Lines starting with `-`: content removed from the previous version.
- Lines starting with `+`: content added.
- Context lines: surrounding content helping reviewers understand the change.

Illustrative example:

~~~diff
 ## Workflow
-1. Select the right branch.
-2. Verify content before committing.
-3. Open a pull request for review.
+1. Select the right repository and practice branch.
+2. Review the diff before confirming the commit.
+3. Write a commit message describing the purpose of the change.
+4. Open a pull request and invite appropriate reviewers.
~~~

**Diff review checklist questions:**

- Were any lines removed or modified unintentionally?
- Do Markdown, YAML, JSON, or source code still maintain valid syntax and indentation?
- Are any passwords, tokens, internal paths, or customer data exposed in the new content?
- Is this change on the intended working branch, in the right repository and right file?
- For `bitbucket-pipelines.yml`, webhook, or deployment configs, could this change trigger unintended jobs or deployments?

### 4.3. Committing the Edits

1. Return to the editor and select **Commit**.
2. Inspect the **Commit changes** dialog and enter a descriptive commit message: `docs: clarify web editing steps`.
3. If the dialog offers **Create a pull request for this change**, choose according to team workflow; if the team prefers grouping multiple commits on a branch before opening a PR, commit to the branch and create the PR afterward.
4. Confirm the target branch is still `docs/web-editor-practice`; **never accept by default** committing directly to a protected branch.
5. Click **Commit** to write to Bitbucket.
6. Check `Commits` or `History` to verify the new commit and inspect the file again in **Source**.

The `Commit` action on the web can appear **twice**: first to open the dialog, second to confirm writing. Do not assume clicking once created a commit; verify via history.

### 4.4. What Do Editor Options Mean?

| Option | Purpose | Recommendation |
| --- | --- | --- |
| **Syntax mode** | Displays language-based syntax highlighting | Choose Markdown/YAML/JSON or the matching type; do not treat it as a syntax validator |
| **Indent mode: Tabs / Spaces** | Determines how indentation is inserted | Follow project standards; YAML and many tools require spaces |
| **Indent size** | Number of spaces when indent mode is Spaces | Do not change arbitrarily across files if the repo has conventions |
| **Line wrap** | Wraps long lines visually | Changes display only, does not modify Git content |
| **View diff** | Inspects changed lines | Always check before committing, especially config files |
| **History** | Views previous versions of the file | Use to inspect prior/subsequent commits |
| **Edit file** | Returns to editor after viewing diff | Correct errors if spotted |

Do not use the web editor for **multi-file refactors, binary/LFS updates, bulk renames, or resolving complex merge conflicts**. Those tasks are better suited to local Git, an IDE, test suites, and multi-file pull requests.

## 5. Creating a Pull Request After Committing on a Branch

After finishing small edits on the practice branch:

1. Select **Create → Pull request** in the repository (or use the PR creation option right in the commit flow if available).
2. Set **Source** to `docs/web-editor-practice` in the test repository.
3. Set **Destination** to `main` or the integration branch designated by your team.
4. Enter a title, e.g., `docs: add web editor exercise`.
5. Write a description stating purpose, changed files, self-checks, and risks.
6. Select responsible reviewers; if the repo configures default reviewers, verify the right people are included.
7. Inspect the **Diff** and **Commits** tabs to ensure the PR contains only intended changes.
8. Click **Create pull request** and await review/builds per policy.

Example PR description:

~~~markdown
## Purpose
Add a practice guide for editing documentation through the Source editor.

## Changes
- Created WEB_EDITING_LAB.md.
- Clarified steps for selecting a branch, viewing diffs, and writing commit messages.

## Verification
- Reviewed diffs of both commits on branch docs/web-editor-practice.
- Checked Markdown rendering.

## Risks
Practice documentation change only; no runtime code or deployment configuration edited.
~~~

A PR is a **proposal to merge changes**, not a commit onto `main`. Authorized reviewers will review, may request updates, and then merge once conditions are met. If a reviewer requests edits, you can keep editing the file on the same branch via the web editor; new commits will appear in the open PR.

### 5.1. Combining Branch Restrictions and Merge Checks

A team repository may use:

| Control | Effect |
| --- | --- |
| **Write restriction** on `main` | Restricts who can push/write directly to the branch |
| **Merge via pull request restriction** | Limits who is allowed to merge PRs |
| **Default reviewers** | Suggests/automatically assigns reviewers |
| **Merge checks** | Recommends or requires approvals, passing builds, and zero unresolved tasks |
| **Bitbucket Pipelines / external CI** | Automatically runs checks on commit/PR changes per triggers |

Atlassian distinguishes **recommended merge checks** from **enforced** checks available on **Bitbucket Cloud Premium**. If a workspace is not on Premium, some checks display warnings without **blocking** merges. For real protection, teams also need branch restrictions and limits on who can merge.

Never treat web editing as an exception that skips review. A commit modifying `bitbucket-pipelines.yml`, IaC files, or application code via the browser can have just as significant an impact as a commit pushed from local Git.

## 6. Tracking Commits and Verifying Outcomes

### 6.1. Verifying Completion in the UI

After clicking `Commit`, confirm:

1. The new/edited file appears in **Source** when the right branch is selected.
2. The **Commits** tab shows commit messages `docs: add web editing practice note` and `docs: clarify web editing steps` if both steps were performed.
3. Opening the commit shows a diff matching expected contents.
4. `main` does not show the new content while the PR remains unmerged.
5. The PR (if created) displays accurate source/destination, changed files, reviewers, and build status.
6. No unexpected Pipelines/webhook/deployment events fired because of the change.

Commit hashes may appear abbreviated, e.g., `a1b2c3d`. Every real commit has its own unique hash; **never use illustrative hashes** in project documentation.

### 6.2. Syncing Back to a Local Clone After Web Edits

If a teammate previously cloned the repo, web commits **are not automatically downloaded**. On a machine with an existing local clone and no uncommitted changes, verify with:

~~~bash
# Run inside the local clone of the exact repository.
git status
git fetch origin
git log --oneline --decorate -5 origin/docs/web-editor-practice
~~~

If you need to switch locally to the practice branch to continue work, follow team workflow; for example, when no local branch of the same name exists yet:

~~~bash
git switch --track origin/docs/web-editor-practice
git status
~~~

`git switch --track` can fail if the local branch already exists; in that case, update the existing branch using the appropriate Git workflow. **Never run `git reset --hard` or `git push --force`** just to "match" web commits, as you could lose your own or teammates' changes.

### 6.3. Checking Whether the Commit Wrote the Right File

| Evidence | Action | Expected Observation |
| --- | --- | --- |
| New file | Source → practice branch → `WEB_EDITING_LAB.md` | File exists with created content |
| Edited file | Open file on the same branch | Updated Workflow section is present |
| New commit | Commits → select commit | Message and diff are accurate |
| `main` untouched | Source → select `main` | No practice changes present prior to merge |
| PR | Pull requests → new PR | Two commits and accurate changed file |
| Build | Builds/checks tab or Pipelines | No out-of-scope errors; verify if repo uses CI |

## 7. Security and Quality When Editing Directly on the Web

### 7.1. Safety Principles

- **Never put secrets in Git:** passwords, private keys, API tokens, `.env` files, customer data, or production data. If exposed, revoke/rotate the secret immediately; deleting it in a later commit **does not remove** content from Git history.
- **Never treat small files as low-risk changes:** a single line in `bitbucket-pipelines.yml`, Dockerfile, runner config, or build script can affect CI/CD and releases.
- **Avoid writing to protected branches:** create a branch, inspect the diff, and use a PR. Being able to click Commit does not mean it complies with team workflow.
- **Do not skip tests:** the web editor provides syntax highlighting, not linting, unit testing, or config validation.
- **Verify identity:** if using multiple Atlassian accounts or browser tabs, confirm workspace/repository before saving.
- **Do not confuse Preview with Save:** after every commit, re-verify history and the file in Bitbucket.

### 7.2. When Should You Use the Web Editor?

| Need | Suitable for Web Editor? | Reason |
| --- | --- | --- |
| Fixing a typo in README | **Yes** | Single file, few lines, easy to diff |
| Adding a small Markdown operational guide | **Yes** | Can be reviewed via PR after commit |
| Editing a simple YAML configuration | **Conditionally** | Must verify syntax, pipelines, environment, and review workflow |
| Refactoring 30 source code files | **Not preferred** | Requires IDE, tests, and multi-file diff control |
| Uploading/replacing large binary or Git LFS files | **Not preferred** | Web editor targets text content |
| Fixing a bug requiring running the app to verify | **Not preferred** | Needs local/IDE/test verification |
| Emergency production hotfix | **Per approved runbook** | Still requires identity, review, branch permissions, and audit |
| Resolving complex merge conflicts | **Not preferred** | Use Git/IDE and thorough testing |

### 7.3. How Do Web Changes Relate to CI/CD and Webhooks?

A commit created in Bitbucket Cloud is a real Git commit. When a pipeline has rules triggered on branches or pull requests, a new commit **can trigger the pipeline**. Webhooks can also emit events as configured; runners may pick up Pipelines jobs if configured to handle them. Therefore:

- Check `bitbucket-pipelines.yml` and triggers if the repository uses Pipelines.
- Use authorized test branches and avoid making "test" commits on release branches.
- Inspect build status and logs sanitized of secrets.
- If a small change needs deployment, let authorized personnel control the release/deployment process.
- Do not alter webhook URLs or runner settings just to make a documentation commit work; that is separate administration.

## 8. Common Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| **Add file** is missing | Repo is empty/has no commits or viewing a different screen | Initialize README/first commit via an authorized workflow; return to Source |
| **Edit** is missing | Viewing a binary file, another view, lacking permissions, or UI unsupported | Check file type, Source page, repository permissions |
| **Edit** appears, yet cannot commit to upstream repo | Read-only access; Bitbucket switches to fork/PR or policy blocks it | Request Write/appropriate branch, or use same-workspace fork flow if valid |
| Clicked Commit but file is missing | Missed second confirmation, wrong branch selected, or wrong file name | Check dialog, branch selector, and Commits |
| Commit rejected on `main` | Branch restrictions block direct writes | Create a working branch, commit, then open PR |
| Commit landed on the wrong branch | Wrong branch selected before editing | Stop work; coordinate with owner to move changes properly, avoid force push |
| Diff shows excessive changed lines | Editor altered indentation/line endings or unintended formatting | Return to Edit file, narrow edits, inspect diff |
| New branch not visible in local Git | Haven't fetched commits/branches from remote | Run `git fetch origin` and check remote branches |
| PR reports conflict | Destination branch modified overlapping lines | Sync/resolve conflicts with Git per team guidance |
| PR has unmet merge checks | Insufficient approvals, failed build, or unresolved tasks | Satisfy missing requirements; never try to bypass |
| Pipelines job ran unexpectedly | Repository push/branch/PR trigger matched | Review CI configuration; use test branches per policy |
| Read user cannot create a fork | Repo set to No forks, lacks workspace fork creation permission, or product restriction | Work with repository admin to select a supported collaboration workflow |
| File contains a secret after commit | Sensitive data entered Git history | Revoke/rotate secret, notify owners, and remediate history per policy |

## 9. End-to-End Practice Lab

**Prompt:** In a **sandbox** repository where you have **Write** access, create a Markdown file via Bitbucket Cloud, edit that file, and open a pull request. No local Git installation is needed, and no production repositories are touched.

### Part A — Create the File and Commit 1

1. Open the practice repository → **Source**; verify the right workspace/repository.
2. Create branch `docs/web-editor-practice` from the default branch.
3. Switch Source to the newly created branch.
4. Select **Add file**, name it `WEB_EDITING_LAB.md`, and paste the sample content from section 3.
5. View diff, enter commit message `docs: add web editing practice note`, and confirm commit.
6. Open **Commits** to verify the commit was created.

### Part B — Edit the File and Commit 2

1. On the same branch, open `WEB_EDITING_LAB.md` and select **Edit**.
2. Update the **Workflow** section following the example in section 4.
3. Select **View diff**; ensure only the Workflow section lines changed.
4. Select **Commit**, enter `docs: clarify web editing steps`, and confirm.
5. Check **History/Commits** to confirm both lab commits appear.

### Part C — PR and Acceptance

1. Select **Create → Pull request** from the practice branch toward a team-permitted target branch.
2. Fill in title, description, and invite reviewers.
3. Open Diff/Commits tabs: the PR must contain **one Markdown file**, two commits, and zero unintended changes.
4. Check build status if the sandbox has CI; do not self-merge if the lab asks only to create the PR.
5. Record the PR/commit URL in internal study notes; do not make the repository public.

**Expected Output Evidence:**

| Item | Acceptance Criterion |
| --- | --- |
| Repository | Sandbox in right workspace and permissions |
| Branch | `docs/web-editor-practice` exists |
| File | `WEB_EDITING_LAB.md` created on the new branch |
| Commit 1 | Message `docs: add web editing practice note` |
| Commit 2 | Message `docs: clarify web editing steps` |
| Diff | Only expected edits in the practice file |
| PR | Right source and destination, reviewer assigned, unmerged prior to approval |
| Safety | No secrets, no edits to production branches |

### Scenario Analysis

**Scenario 1:** You have Read permission on `payments-api`, and the Edit button is still visible. Should you click Commit assuming the system writes directly to `main`?

No. Read does not permit writing to the upstream repository. Bitbucket may offer a fork and PR if policy allows, though as of July 1, 2026 new forks can only be created inside the parent repository's workspace. If you lack fork permissions or the target is protected, request an appropriate workflow from an administrator.

**Scenario 2:** You created a file on `docs/web-editor-practice`, and a colleague viewing `main` says the file is missing. Is this a save failure?

Not necessarily. Source displays content for the **currently selected branch**. Have your colleague switch to the practice branch or open the PR to view the diff; the file will not appear on `main` until merged.

**Scenario 3:** You changed only one line in `bitbucket-pipelines.yml` and committed successfully. Can you skip review because it is a one-line edit?

No. One line can alter build commands, artifacts, environments, or secret handling. Inspect the diff, check the pipeline, and follow PR/review workflows just like any other commit.

### Self-Check Questions

1. Does the web editor save commits on your local machine or directly in the Bitbucket repository?
2. Why must you verify the branch before choosing Add file/Edit?
3. What steps do the two Commit clicks in the UI correspond to?
4. What errors does View diff help catch before saving?
5. Can a Read-only user write directly to the upstream repository? Why do they sometimes still see Edit?
6. Distinguish committing to a branch from merging a pull request into `main`.
7. Can a web documentation commit trigger Pipelines or webhooks? What does that depend on?
8. If a local clone lacks a commit just created on the web, what should you do before continuing development?

### Completion Checklist

- [ ] Opened the right workspace/repository and confirmed the active branch.
- [ ] Created a dedicated branch for the lab.
- [ ] Created a Markdown file via Add file and confirmed the commit in Commits.
- [ ] Edited the file via Edit, checked View diff, and made the second commit.
- [ ] Verified the file appears only on the right branch before merging.
- [ ] Opened a PR with appropriate source/destination/reviewers.
- [ ] Understood the effects of Read/Write permissions and branch restrictions.
- [ ] Reviewed risks regarding secrets, Pipelines, webhooks, and CI before saving changes.
- [ ] Verified no unintended edits occurred in production repositories.

## Official References

- [Atlassian Support — Add, edit, and commit to source files](https://support.atlassian.com/bitbucket-cloud/docs/add-edit-and-commit-to-source-files/): Web editor, View diff, Commit changes, and Read-only user behavior.
- [Atlassian Support — Pull changes from your Git repository on Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/pull-changes-from-your-git-repository-on-bitbucket-cloud/): Example **Source → More actions → Add file** and Branch with new file field.
- [Atlassian Support — Create a repository and add a teammate](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository-and-add-a-teammate/): Creating a repository and adding files from Source.
- [Atlassian Support — Branch a repository](https://support.atlassian.com/bitbucket-cloud/docs/branch-a-repository/): Creating branches in Bitbucket and selecting branches in Source.
- [Atlassian Support — Create a pull request for review](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/): Source/destination, reviewers, Diff, and Commits.
- [Atlassian Support — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/): Write and merge permissions by branch/branch pattern.
- [Atlassian Support — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): Merge checks and Premium plan distinction.
- [Atlassian Support — Fork a repository](https://support.atlassian.com/bitbucket-cloud/docs/fork-a-repository/): Fork policies and cross-workspace restriction starting July 1, 2026.
- [Atlassian Support — Why do users with read-only access see the Edit button?](https://support.atlassian.com/bitbucket-cloud/kb/why-do-users-with-read-only-access-see-the-percentE2percent80percent9CeditpercentE2percent80percent9D-button-on-files/): Clarifying how editing with Read can lead to a fork/PR.

> **Takeaway:** Editing files on the web creates **real Git commits**. The safe workflow is **select the right branch → edit → inspect diff → commit with a clear message → verify history → open a PR and review when needed**.
