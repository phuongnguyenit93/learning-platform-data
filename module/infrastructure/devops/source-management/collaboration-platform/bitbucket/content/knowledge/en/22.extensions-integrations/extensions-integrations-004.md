# Working with Pull Requests Using Atlassian for VS Code

## Learning Objectives

After this lesson, learners can:

1. Explain how Atlassian for VS Code (Atlascode) connects **Bitbucket Cloud**, **Jira**, and the editor, as well as the difference between PR data on the server and Git code in a local folder.
2. Install the official extension from the Visual Studio Marketplace, authenticate with **Bitbucket Cloud** through the supported flow, and verify the correct repository/remote.
3. Search and filter pull requests in the **Atlassian sidebar**, open PR Details, and inspect source/target branches, commits, build statuses, and related Jira work items.
4. Create pull requests from the **Command Palette** or the Bitbucket Pull Requests tree with accurate titles, descriptions, reviewers, and change scopes.
5. Check out a PR's branch locally, read diffs and comment on files/lines, make changes per feedback, and commit/push to update the PR.
6. Distinguish **comment**, **approve**, **request changes**, **merge**, and **required merge checks**; avoid accidentally clicking actions affecting protected branches.
7. Cross-check **build status/Pipelines**, source commit SHA, reviews, and PR state before deciding to merge, without assuming a green icon means the code is released.
8. Troubleshoot issues where the extension fails to show PRs, uses the wrong account, lacks permissions, points to the wrong remote, hits OAuth errors, fails checkout, or shows stale lists.
9. Follow permissions, secrets, extension security, and team collaboration processes; complete the lab in a sandbox repository without affecting production.

This lesson belongs to the **Extensions and Integrations** chapter of the **COLLABORATION_BITBUCKET** module. The module covers collaborative development using Git workspaces/repositories, permissions, branches, pull requests, code review, merge checks, Bitbucket Pipelines, webhooks, runners, and security controls. With the Atlassian for VS Code extension, learners can perform many review actions right where they write code, while Bitbucket Cloud remains the system of record for PRs, reviews, and merge policies.

> **Scope and limitations:** This lesson uses **Bitbucket Cloud** and the official **Atlassian** extension in Visual Studio Code; UI labels/buttons may vary by version. The Marketplace listing currently names the extension **“Atlassian: Jira, Rovo Dev, Bitbucket”** (ID `Atlassian.atlascode`); some docs still refer to **“Atlassian for VS Code”** or **“Atlassian: Jira and Bitbucket”**. Atlassian categorizes the app under **Atlassian Labs**, so test it in an appropriate environment before relying on specific features. All accounts, repositories, branches, PR IDs, and results in examples are fictitious.

## 1. What Is Atlassian for VS Code?

### 1.1. What Does the Extension Bring into VS Code?

Atlassian for VS Code (commonly known by its project name **Atlascode**) is an extension integrating Atlassian work surfaces into the IDE. Per Atlassian docs, the extension can surface:

- **Bitbucket Pull Requests**: list PRs by repository, filter open PRs / PRs created by me / PRs awaiting my review, open details, comment, check out, approve, and merge.
- **Bitbucket Pipelines**: list builds, build info, logs, and trigger pipelines where supported/permitted.
- **Jira work items**: search work items, open details, and link PRs/branches with Jira keys.
- **Rovo Dev**: a newer feature introduced in the Marketplace listing, though not required to learn PR creation/review.

Crucially, **the extension does not replace Git**, does not run tests in place of Pipelines, and does not bypass Bitbucket permissions/merge checks. It is an **additional interface** for permitted operations.

### 1.2. Four Places Where State Lives

| Component | What data does it hold? | Effect of actions |
| --- | --- | --- |
| **Local Git** | Working tree, staged files, local branches, local commits, remote-tracking refs | Edit/commit/checkout/fetch in VS Code or terminal. |
| **Bitbucket Cloud** | Remote repository, PRs, reviewers, comments, merge decisions | Create PR, comment, approve, merge via extension/web. |
| **Pipelines** | Pipeline runs, statuses, logs, artifacts per commit/run | Build status must be checked separately; jobs may be pending/failed. |
| **Jira** | Work items, business workflow status, development links | Jira keys aid traceability; they do not prove a PR is done. |

For example, an author edits a file in VS Code and saves it to the working tree. **The PR on Bitbucket does not contain the new diff** until the change is committed and pushed to the source branch. Conversely, review comments created in PR Details are **data on the Bitbucket service**, not a Git commit.

### 1.3. Complete Collaboration Flow

```mermaid
flowchart TD
    A["Jira PAY-142<br/>change goal"] --> B["VS Code: clone/open repo<br/>feature branch"]
    B --> C["Edit code, run tests<br/>commit + push"]
    C --> D["Atlassian for VS Code<br/>Create Pull Request"]
    D --> E["Bitbucket Cloud<br/>PR + reviewer + diff"]
    E --> F["VS Code: open Details<br/>review/comment/checkout"]
    F --> G["Author fixes per feedback<br/>commit + push new SHA"]
    G --> H["Pipelines + merge checks<br/>on current revision"]
    H --> I{"Review and merge<br/>conditions met?"}
    I -- "Not yet" --> F
    I -- "Yes" --> J["Authorized merge<br/>on Bitbucket"]
    J --> K["Post-merge Build/Deploy<br/>verified separately"]
```

The diagram shows that the **PR feedback loop** ties together Git, reviews, and CI. Clicking **Approve** in the extension does not mean all checks passed; clicking **Merge** does not mean production has been updated.

## 2. Prerequisites Before Using the Extension

### 2.1. Technical Requirements

- **Compatible VS Code version**: check the Marketplace Compatibility section when installing; the Marketplace listing currently states VS Code **1.77.0 or newer** (older guides cite lower minimum versions).
- **Git** installed locally and working with the repository; configure `user.name`/`user.email` to match your identity.
- **Atlassian/Bitbucket Cloud account** with access to the target workspace and repository.
- **Git remote** in the opened VS Code folder pointing to the right Bitbucket repository; the extension relies on the connected repository to display PRs.
- **Read permission** on the repository to view PRs, and create PR/comment/approve/merge permissions per action and organization policy.
- If using Jira linkage, work items and the Jira–Bitbucket integration must be configured and accessible to your account.
- Network access to VS Code Marketplace, Bitbucket Cloud, and OAuth callbacks/browser authorization.

Note: **Extension login** and **Git clone/fetch/push authentication** are not always the same mechanism. The extension may use browser OAuth, while `git push` uses **SSH keys** or Git Credential Manager/HTTPS credentials.

### 2.2. Verifying the Repository with Git

Assume the team uses a sandbox repo:

```text
Workspace: devops-lab
Repository: checkout-api-practice
Destination branch: main
Feature branch: feature/PAY-142-quantity-check
```

Open the exact folder containing `.git` in VS Code and run **read-only** commands in the Terminal:

```bash
git rev-parse --show-toplevel
git status -sb
git remote -v
git branch -vv
git log -1 --format="%H %s"
```

An example remote might show:

```text
origin  git@bitbucket.org:devops-lab/checkout-api-practice.git (fetch)
origin  git@bitbucket.org:devops-lab/checkout-api-practice.git (push)
```

If the remote points to a **different repository**, a **fork**, or another Bitbucket workspace, reconcile source and destination clearly before creating a PR. Do not change remotes carelessly: `origin` may point to a developer's fork while the target repo is `upstream`.

### 2.3. Git, PR, and Merge Permissions Are Three Separate Things

| Operation | Permissions or conditions to check |
| --- | --- |
| Read PR list/details | Ability to view the private repository and related PRs. |
| Clone/fetch via Git | SSH/HTTPS credentials with read access to the remote. |
| Push branch | Git auth plus branch write permission and any branch restrictions. |
| Create PR | Permissions and policies for creating PRs with the chosen source/destination. |
| Comment/code review | Repository/PR access; assigned reviewer role where applicable. |
| Approve | Reviewer permissions/status per policy; approval does not bypass merge checks. |
| Merge | Permission to merge into target branch plus all active required checks/restrictions. |

**Do not grant Admin permissions** just because the extension cannot see PRs. First verify remote URLs, login state, permissions, and PR tree filters.

## 3. Installing the Extension and Connecting Bitbucket Cloud

### 3.1. Installing the Official Extension

1. Open **Visual Studio Code**.
2. Click the **Extensions** icon in the Activity Bar or open the Extensions view.
3. Search for `Atlassian`; select the extension published by **Atlassian**, Marketplace identifier `Atlassian.atlascode`.
4. Review the publisher, permissions, compatibility, and version; click **Install**.
5. Reload the window or restart the extension host if prompted by VS Code.
6. Open your sandbox Git repository folder.

**Official link:** https://marketplace.visualstudio.com/items?itemName=Atlassian.atlascode

Do not accidentally install a similarly named extension from an unverified publisher. Avoid installing VSIX files from unknown sources or disabling organizational controls just to force installation.

### 3.2. Authenticating Bitbucket Cloud via OAuth

Per Atlassian's **Get started with VS Code** guide:

1. In VS Code, open the **Command Palette**: `Ctrl+Shift+P` on Windows/Linux or `Cmd+Shift+P` on macOS.
2. Type `Atlassian: Open Settings` and press Enter.
3. Select the **Bitbucket** tab and expand **Authentication**.
4. Click **Login to Bitbucket Cloud**.
5. Your browser opens the **OAuth authorization** page; verify the domain, account, and requested permissions.
6. Once verified, click **Grant access**.
7. Click **Back to VS Code** to return to the IDE.
8. Return to the Atlassian sidebar and check whether repositories/PRs appear.

Never paste passwords or tokens into an unverified dialog. **Bitbucket Cloud OAuth** and **Bitbucket Data Center/Server** authentication are different flows; this lesson uses Cloud.

### 3.3. Logging into Jira Is Optional per Need

If you need to open related Jira work items:

1. Open `Atlassian: Open Settings`.
2. Select Jira → Authentication.
3. Use **Login to Jira Cloud** and select the authorized Jira site on the consent page.
4. Confirm work items are accessible with the right account.

Per Marketplace documentation, **Jira, Bitbucket, and Rovo Dev have separate authentication flows**. Logging into Jira does not guarantee Bitbucket PRs appear; logging into Rovo Dev is **not required** to use the PR explorer.

### 3.4. Extension Installed but Repository Not Showing

Check in this order:

1. Does VS Code have an **actual Git folder** open?
2. Does `git remote -v` point to `bitbucket.org` and the expected workspace/repo?
3. Does the account signed into the extension have read access to that repo?
4. Are you using Bitbucket Cloud rather than confusing it with a Data Center host?
5. Is the Atlassian sidebar/tree view hidden or filtered?
6. Did you refresh the tree or restart VS Code after permission changes?

Do not start by wiping credentials/keychains or altering global Git config before identifying the cause.

## 4. Getting Familiar with the Atlassian Sidebar and Pull Requests Explorer

### 4.1. Opening the Pull Requests Tree

1. Click the **Atlassian icon** in the left Activity Bar.
2. Open the **BITBUCKET PULL REQUESTS** panel (the display name may vary by version).
3. If collapsed, click its header to expand; if hidden, enable the explorer in **Atlassian Settings**.
4. Inspect the list of PRs accessible to your account.
5. Use the **Refresh** icon to fetch fresh data.

Per Atlassian docs, the tree view has configurable **auto-refresh interval** and **new PR notification frequency**. Displayed data can therefore lag behind the Bitbucket web page; right before making a merge decision, refresh and check server state.

### 4.2. Important Filters

By default, the explorer typically shows **open PRs**. Users can change filters to view:

- **All open pull requests**: open PRs within connected scope.
- **PRs created by me**: PRs authored by yourself.
- **PRs waiting for my review**: PRs awaiting your review.

If a **MERGED/DECLINED** PR disappears from the open filter, it does not mean the PR was deleted. Use Bitbucket in a browser or other filters supported by your version.

### 4.3. Opening PR Details

In the PR tree, choose **Details** or **View Pull Request**. In the details view you will see areas such as:

| Area/Action | How to use |
| --- | --- |
| **Linked PR path** | Opens the corresponding PR on Bitbucket Cloud in a browser. |
| **Title/description** | Inspect purpose, scope, test evidence, and risks. |
| **Source/destination** | Verify which branch and repository are proposed to merge. |
| **Build Status** | Check the latest displayed build status; open details if needed. |
| **Commits** | Inspect commits in the PR, opening commits on Bitbucket when needed. |
| **Related work items** | Open linked Jira work items for context. |
| **Comments** | Discuss changes or review questions. |
| **Checkout source branch** | Brings the source branch code into your local Git working tree. |
| **Approve / Merge** | Real actions affecting the PR; use only per permissions/process. |

Button labels and positions can differ from documentation screenshots as the extension updates. Rely on verifying the **actual PR URL, repository, branch, SHA, and status** rather than memorizing button coordinates.

### 4.4. Updates and Notifications

Suppose a developer pushes a new commit, yet the explorer hasn't refreshed. Do the following:

1. Click refresh in the tree view.
2. Reopen PR Details.
3. Compare source commit/updated time and commit count against Bitbucket web.
4. Check the build status of the **new SHA**—do not rely on an older build.

Extension notifications only help surface changes. **Do not treat a notification as complete evidence** that a PR has enough approvals or has been merged.

## 5. Creating Pull Requests Directly in VS Code

### 5.1. Preflight: Create a PR from a Branch with Real Changes

Suppose Jira work item `PAY-142` asks to add a `quantity` check. The developer creates branch:

```text
feature/PAY-142-quantity-check
```

Items to complete before clicking **Create Pull Request**:

1. Confirm the exact source repository and destination repository.
2. Branch off the right base branch per the team's branching model.
3. Ensure commits are pushed to a remote accessible by Bitbucket.
4. Run locally executable checks and inspect for unintended modifications.
5. Run `git diff` to verify which files actually changed.
6. Confirm the destination branch (`main`, `develop`, or `release/x.y`) per policy rather than blindly accepting a default.
7. Check whether an equivalent PR already exists; do not open duplicate PRs for the same source/destination.
8. Prepare the title, description, and appropriate reviewers.

Example in the VS Code terminal:

```bash
# Read-only verification commands before creating a PR
git status -sb
git remote -v
git branch --show-current
git log -3 --oneline
git diff --stat origin/main...HEAD
git log --oneline origin/main..HEAD
```

This assumes local has fetched `origin/main` and the remote points to the right repository. If the source branch is on a fork, the remote might be `fork` and the base remote `upstream`; adjust commands accordingly and **do not** infer from default remote names.

### 5.2. Creating a PR via the Command Palette

Per Atlassian's **Bitbucket pull requests in VS Code** documentation:

1. Open the **Command Palette** with `Ctrl+Shift+P` (Windows/Linux) or `Cmd+Shift+P` (macOS).
2. Type `Atlassian: Create Pull Request` and select it.
3. In the form, verify **repository and source branch**.
4. Select **destination repository/branch** per workflow.
5. Fill in **title**, **description**, and any other fields offered by your extension version.
6. Select reviewers if supported by the form and permitted for your account.
7. Review the entire form, especially the **source → destination** direction.
8. Click **Create pull request**.
9. Once created, the extension opens **Pull Request Details**; record the PR URL/ID for sharing and audit.

None of these steps pushes an **uncommitted working tree**. If you edited files without committing and pushing, the PR only reflects commits already on the remote source branch.

### 5.3. Creating a PR via Explorer or Context Menu

Atlassian also documents these entry points:

- **Atlassian sidebar → BITBUCKET PULL REQUESTS → `+` icon**: opens the **Create Pull Request** form.
- **Editor context menu**: right-click in code and choose **Create Pull Request** when supported by version/state.
- **Command Palette**: run `Atlassian: Create Pull Request`.

All three invoke creation of the **same Bitbucket PR resource**. Do not create three PRs in a real repository just to test every entry point. In the lab, pick **one** path and record which path you used.

### 5.4. Preparing Reviewable Titles and Descriptions

Recommended template:

```text
Title:
PAY-142 Validate checkout quantity before order creation

Description:
## Purpose
Reject zero or negative quantity before persisting an order.

## Scope
- Add validator for quantity.
- Update unit tests for 0, -1 and valid positive quantity.
- No database schema migration.

## Verification
- Local unit tests: [actual command/result]
- Bitbucket Pipelines: [link when run is available]
- Manual checks: [actual evidence or not performed]

## Risks
- Existing clients may send quantity=0; verify API error contract.
- Rollback: redeploy previous compatible artifact if approved.

## Jira
PAY-142
```

Items in `[ ... ]` are **placeholders for real evidence**, not already-verified results. If a pipeline hasn't run yet, write **"Pending / no result yet"** instead of writing "tests passed."

The **title** should describe the change and Jira key per convention. The **description** should show reviewers the purpose, scope, verification method, risks, and how to evaluate the change. Never paste secrets, JWTs, access tokens, customer data, or sensitive raw logs into the description.

### 5.5. Invited Reviewers Are Not Completed Approvals

Adding a reviewer at PR creation means:

- You have only **requested someone to review**, with no proof they have read the diff yet.
- Default reviewers or code owners may apply per project/repo settings.
- Required reviewers, approval counts, and merge checks are **separate policies**.
- A reviewer may be able to view a PR without having permission to merge into a protected branch.
- Updating the source commit after review may require re-review per policy.

Before assigning a PR, confirm reviewers can read the exact source repository, especially for forks/private repos.

### 5.6. Creating a PR from a Fork

In a fork workflow, source and destination do not necessarily belong to the same repository:

```text
Source: mai-dev/checkout-api
        feature/PAY-142-quantity-check

Destination: acme-lab/checkout-api
             main
```

Before clicking Create:

1. Verify both **source repository** and **destination repository** in the form.
2. Confirm the branch has been pushed to the fork.
3. Verify workspace/repository policy permits fork PRs.
4. Ensure reviewers can access the diff.
5. Never assume Pipelines will supply deployment secrets to fork code.
6. If the extension form does not fully support selecting repositories/branches in this case, open the **Bitbucket Cloud web UI** and create the PR through the official flow.

Never accidentally target a fork PR into a release/production branch simply because the form preselected a default branch.

### 5.7. After Creation: Verify on the Server

A quick checklist:

```text
PR URL/ID:           [actual link]
Destination repo:    [expected repository]
Source repo/branch:  [expected source]
Destination branch:  [expected target]
Title/description:   [actual content]
Reviewers:           [requested users]
Diff/commits:        [expected changes only]
Build status:        [pending/successful/failed/not configured]
```

Do not log "PR created" simply because the form closed; open **PR Details** or the web URL to verify the resource actually exists.

## 6. Checking Out a PR's Source Branch Locally

### 6.1. What Is "Checkout Source Branch"?

Inside **PR Details**, Atlassian documents the **Checkout source branch** button. Depending on context, the extension brings the PR's source branch into your local repository so you can **read the code in VS Code, run tests, and make edits**.

This button **is not Merge**, does not approve the PR, does not deploy, and does not modify remote code just by checking out the branch.

### 6.2. Preparation Steps Before Checkout

Suppose a reviewer is midway through their own feature in the same folder. Switching branches with uncommitted changes can cause:

- Git blocking the checkout because files would be overwritten.
- The working tree retaining unrelated local edits.
- The reviewer accidentally committing their own files onto the PR branch.
- Tests being skewed by untracked files or personal environment configs.

Therefore:

1. Run `git status -sb`.
2. Commit or stash changes per policy before switching branches.
3. Verify `git remote -v` and the source repo branch.
4. Confirm which source SHA the PR points to on Bitbucket.
5. Only then click **Checkout source branch**.

Never run `git reset --hard` or `git clean -fd` as a "quick fix" for checkout in a lab if user local data remains.

### 6.3. Checkout Workflow from PR Details

1. Open the Atlassian sidebar → Bitbucket Pull Requests.
2. Select the PR to review → **Details**.
3. Verify PR URL, source/destination, and source branch.
4. Click **Checkout source branch**.
5. If the extension prompts to fetch, authenticate Git, or choose a remote, proceed using the properly authorized repository.
6. Use the terminal to verify the **current branch and SHA**:

```bash
git status -sb
git branch --show-current
git log -1 --format="%H %s"
git remote -v
```

7. Compare the local source SHA with the PR on Bitbucket after refreshing/fetching.

**Do not assume checkout always lands on the latest SHA** if another developer just force-pushed; local Git must be fetched/synced appropriately and the revision verified.

### 6.4. Verifying with Git When Needed

Read-only inspection commands:

```bash
git fetch --all --prune
git status -sb
git log --oneline --decorate -8
git diff --stat origin/main...HEAD
git diff --check
```

`git fetch --all --prune` updates remote-tracking refs and removes remote-tracking refs deleted on remotes; it does not alter working tree files, though it **modifies local refs**. On forks, compare against the real base remote (e.g., `upstream/main`), rather than assuming `origin/main` is the destination.

For very large repositories, consider scoping fetches as needed. Never run destructive Git commands affecting protected branches unless you know exactly which refs are modified.

### 6.5. Inspecting Source Diff Against Base

Example when the base is `origin/main` and the current branch is the source branch:

```bash
# Substitute the actual base branch; triple dots compare from the merge-base.
git diff --stat origin/main...HEAD
git diff --name-status origin/main...HEAD
git diff --check origin/main...HEAD
git log --oneline origin/main..HEAD
```

Key details:

- `git diff base...HEAD` uses the merge-base to show changes introduced on the source branch relative to the base as Git interprets it.
- `git diff base..HEAD` compares two snapshots, which **does not always mean the same thing** once the target branch advances.
- Bitbucket's PR diff and local Git diff may differ if the destination branch or source SHA changed, or if the PR computes merge-base differently.
- To assess mergeability, still check conflicts and PR state on Bitbucket; a clean `git diff --check` **does not prove merge checks pass**.

### 6.6. Checking Out a PR from a Fork/Private Repository

If the source branch resides in a fork, the extension must connect to the source repository and Git may need remote/fetch permissions. If checkout fails:

1. Check whether the source repository is readable via Bitbucket in your browser.
2. Check whether your OAuth account and Git remote credentials have access to the fork.
3. Never use someone else's token to clone a private fork.
4. Read the error guidance from the extension; if unresolved, review the diff directly in Bitbucket Cloud web.
5. You may use a separate **worktree or clone** per policy to avoid disrupting your active working tree.

**Note:** Never assume the extension auto-configures all fork remotes or handles every cross-repository case. Always verify Git state before and after.

### 6.7. Using `git worktree` to Review Without Losing Context

Frequent reviewers can consider **Git worktrees** where permitted:

```bash
# Illustrative only: ensure local branch pr-review-142 does not already exist.
git worktree add ../checkout-pr-142 -b pr-review-142 origin/feature/PAY-142-quantity-check
```

This command **creates a new directory and local branch**; do not run it if the ref does not exist or the branch is already checked out in another worktree. It lets reviewers preserve their in-progress main working tree. **This is not an extension command**; it is a supplementary Git workflow.

When finished, close files in the separate worktree and remove it per Git/worktree policy; do not delete the folder manually while unsaved changes remain.

## 7. Reviewing Diffs and Commenting on Pull Requests

### 7.1. Reviews Should Start with Context

Before commenting line by line:

1. Read the Jira work item or the PR's goal in the description.
2. Inspect the scope of modified files, commits, and destination branch.
3. Confirm the source SHA and any new pushes since the last review round.
4. Check which tests/CI ran and which are pending.
5. Inspect high-risk areas: authentication, authorization, DB, migrations, security, backward compatibility, pipeline YAML, secrets, and logging.
6. Favor **actionable feedback** over vague remarks like "bad code."

### 7.2. Reading Diffs Directly in VS Code

Atlassian supports **inline diff review and commenting**. Depending on version:

- Open **PR Details** and choose the file/changeset to inspect.
- Read the diff in the editor, checking surrounding context.
- Select a line or changed region to add a comment where the UI allows.
- If an **Open Changeset** button appears, the extension can open the changeset in Bitbucket in a browser.
- If a diff is too large/hard to inspect or lacks newer web review features, use the PR's **Files changed** view on Bitbucket Cloud.

**Do not treat a newer browser action as a mandatory button inside the extension.** Current web UI and extension documentation describe two separate interfaces; the extension does not necessarily replicate every feature such as multi-line comments, tasks, or batched reviews.

### 7.3. Writing High-Quality Comments

Example comment on input validation:

```text
In this validator, quantity=0 and negative numbers are checked,
but cases for NaN / non-integer values appear missing.
Could we add tests and confirm the API returns the same 400 error per contract?
```

Example comment on security:

```text
This log currently prints the full order payload.
Please log only the correlation ID and error code—do not log tokens or customer data.
See the team coding standard in ticket PAY-142.
```

A good comment includes:

- **Specific location**: file/line or PR section involved.
- **Problem/risk**: why a fix is needed.
- **Expectation**: clear example or acceptance criterion.
- **Severity**: blocking vs. suggestion if the team uses that convention.

Avoid posting dozens of repetitive comments or asking to loosen permissions/admin rights just to make testing easier.

### 7.4. General Comments vs. Inline Comments

| Type | Appropriate content | Where used |
| --- | --- | --- |
| **General PR comment** | Goals, review round summary, requests for missing evidence | PR Details, Activity, or general comment area. |
| **Inline diff comment** | Issues on a specific file/line | Extension diff view where supported, or Bitbucket web. |
| **Task / blocking checklist** | Items required to be resolved before merge per policy | Bitbucket web if not fully supported by extension. |
| **Approval** | Formal review sign-off by an accountable reviewer | Dedicated action, not comment text. |

**A comment does not equal Approval.** Writing "LGTM" in a comment does not record an approval under the reviewer's account in Bitbucket; use the explicit approval action when intending to approve.

### 7.5. After Commenting: Confirm It Saved

1. Submit/create the comment in the UI.
2. Wait for the response to appear in PR Details.
3. Refresh the tree or open the PR on Bitbucket Cloud web.
4. Verify content, author, file, and comment position.
5. On auth/permission/network errors, **never assume it was sent** or spam retries.

Never paste passwords, access tokens, or logs containing customer information into comments to prove a bug.

## 8. Responding to Reviews: Fixing Code, Pushing, and Re-Requesting Review

### 8.1. Proper Revision Loop

When a reviewer asks for additional tests:

1. The author opens the PR's source branch in VS Code.
2. Reads all comments, separating mandatory fixes from suggestions.
3. Updates code and adds tests.
4. Runs local checks if the environment permits.
5. Inspects `git diff` and `git status` to avoid adding sensitive files.
6. Commits to the **exact source branch**.
7. Pushes to the remote.
8. Refreshes PR Details and confirms the source SHA and diff updated.
9. Watches Pipelines run on the new SHA.
10. Replies to comments and asks the reviewer to re-inspect; only closes/resolves tasks once genuinely completed.

### 8.2. Illustrative Git Commands

```bash
git status -sb
git diff --check
git diff --stat

# After reviewing contents yourself and staging only intended files:
git add src/order-validator.ts test/order-validator.test.ts
git diff --cached --check
git diff --cached --stat
git commit -m "PAY-142 cover non-integer quantity cases"

# Push current branch after verifying remote tracking and permissions:
git push origin feature/PAY-142-quantity-check
```

File paths are **illustrative only**; adapt to the real repository. If the source branch is on a fork, push to the fork remote you have write access to, not blindly `origin`. **Never** run `git push --force` to overwrite history under team review without an approved workflow.

### 8.3. Why Does the PR Automatically Show New Commits?

A PR references a **source branch** and **destination branch** on the server. When you push a new commit to that source branch, Bitbucket updates:

- Source head commit SHA.
- Commit list and diff.
- Line comments that may become **outdated**.
- Build statuses/Pipelines per trigger configuration.
- Certain approvals/merge checks that may require re-evaluation per policy.

However, **unpushed local edits** never update the server PR. And **Push successful** does not mean CI is green; check run statuses on the new revision.

### 8.4. What to Check in the Next Review Pass

Reviewers should inspect:

1. Changelogs or author replies to each blocking comment.
2. Changes since the prior review round, not just old lines.
3. Current source SHA compared to the reviewed SHA.
4. New/updated tests and Pipelines outcomes.
5. Unresolved tasks and whether approvals remain valid or must be re-applied.

On Bitbucket Cloud web, reviewers can filter changes since last review/commits where supported by the UI. If the extension lacks an equivalent filter, **open the PR in a browser** rather than assuming the "old review still holds."

### 8.5. Avoid Self-Merging After Edits

An author who just addressed their own review comments should not self-approve and merge contrary to policy, even if the extension displays the button. Teams must preserve **separation of duties** when policy requires independent reviewers.

## 9. Approving and Merging from the Extension: What to Verify

### 9.1. Two Buttons with Real Side Effects

Per official documentation, Atlassian for VS Code PR Details may display:

- **Approve**: records approval on the PR for an authorized reviewer identity.
- **Merge**: sends a merge request for the PR on Bitbucket, subject to service mechanisms/permissions and checks.

These buttons **are not harmless test buttons**. Clicking Approve can alter merge eligibility; clicking Merge modifies the entire team's target branch and triggers Pipelines/webhooks/deployments. In basic labs, **never perform Merge on real branches**.

### 9.2. When Should You Approve?

A reviewer may approve after:

1. Reading the full diff and sensitive files.
2. Understanding the business goal of the Jira/PR.
3. Confirming the scope matches the description.
4. Verifying the source SHA and all edits since the prior review round.
5. Ensuring blocking comments/tasks are actually resolved.
6. Confirming reviewer-verifiable tests/requirements have sufficient evidence.
7. Ensuring no unhandled security or deployment risks remain per policy.

**Approve does not mean Merge.** If CI is pending, one approval does not replace a required build status. If the team requires at least two independent approvals, one person clicking Approve does not satisfy the rule.

### 9.3. Request Changes and Blocking Tasks

In Bitbucket Cloud web, reviewers can use **Start review → Finish Review**, comments, tasks, and approval status choices depending on UI/policy. However, **do not assume all advanced review features appear inside Atlassian for VS Code**.

When you need to:

- Add or resolve **blocking tasks**.
- Filter **resolved/outdated** comments in detail.
- Inspect changes **since last review**.
- Use **Request changes** or batched review tools missing from your extension version.
- Inspect merge queues/custom merge checks or specialized policies.

...click **Open in Bitbucket** inside PR Details and use the **web UI** for the exact action. Do not type a comment saying "request changes" and treat it as recording a formal review status when the UI has a dedicated action.

### 9.4. Pre-Merge Checklist

| Check | Required evidence |
| --- | --- |
| **Correct PR/repo/branch** | PR URL, source/destination, repository, and branch verified. |
| **Current Source SHA** | Diff, commits, and latest push match what was reviewed. |
| **Reviewers/approvals** | Required people/groups met and approvals still valid. |
| **Blocking tasks** | All mandatory tasks resolved. |
| **Merge checks** | CI/status/mergeability requirements passed per policy. |
| **Conflicts** | No conflicts, or resolved through a reviewed process. |
| **Merge strategy** | Merge commit, squash, fast-forward, or variant supported by repo and permitted by team. |
| **Deploy consequences** | Aware whether merging to main/release triggers Pipelines/webhooks/deployments. |
| **Execution authority** | Merger is authorized and the action is audited. |

All conditions must come from the **latest server state**. Even if the extension shows the Merge button, that does not guarantee all checks passed or that you should click it.

### 9.5. Merge Strategies Alter Git History

Bitbucket lets you choose merge strategies per repository/project settings:

| Strategy | General effect | Considerations |
| --- | --- | --- |
| **Merge commit** | Creates a merge commit preserving PR branch topology | Useful for PR-level auditing; reverting a merge commit requires understanding parents. |
| **Squash** | Combines changes into a single new commit on the target branch | Source commits lose direct ancestry on target; write a clear message. |
| **Fast-forward** | Advances target branch pointer to source commit when possible | Requires linear history; unavailable if branches diverged. |
| **Rebase variants** | Rewrites/rebases commits per configured options | SHAs/history differ from source; assess audit implications. |

Choosing a strategy is a **repository-history decision**, not a cosmetic UI preference. If the extension menu omits the exact choice or project policies are complex, open **Bitbucket Cloud web UI** to verify before merging.

### 9.6. What to Verify After Merging?

1. PR `state` is genuinely **MERGED** on the Bitbucket server.
2. Destination branch contains the expected commit/changes.
3. Actual merge commit/squash SHA is recorded.
4. Destination-branch build status runs per policy (which may differ from the PR build).
5. Jira work item has the accurate business status (never blindly assume Done upon merge).
6. If a deployment pipeline triggered, verify deployment environment/runtime separately.

Do not conclude "deployment succeeded" merely because the PR state became MERGED.

### 9.7. Lab Rules

To stay safe, learners can:

- Open PR Details and inspect merge conditions.
- Record the intended action and required permissions.
- Comment/test in a sandbox repository.
- **Never click Merge** unless the instructor assigns a specific sandbox branch, grants authorization, and all checks are verified.

## 10. Reading Bitbucket Pipelines Status Inside VS Code

### 10.1. Build Status in PR Details

Per Atlassian, PR Details includes a **Build Status** icon to open recent build information. The extension also includes a **Bitbucket Pipelines** explorer for viewing build history, details, and logs.

Questions to answer before interpreting:

1. Was this build triggered by a **PR**, **branch push**, or a custom/scheduled pipeline?
2. What are the run/build number and commit SHA?
3. Does the build belong to the **current** source SHA or an earlier revision?
4. Are any steps pending, failed, or only running `echo`?
5. Are real artifacts/test reports present?
6. Did it run in a policy-compliant environment/runner?

Do not treat a green build icon as proof that all repo tests are configured and executed.

### 10.2. Opening the Pipelines Explorer

1. Select the **Atlassian sidebar**.
2. Open the **BITBUCKET PIPELINES** panel (name may vary).
3. Identify the right repository/branch.
4. Select the build to inspect.
5. Open step details and logs if your account has permission.
6. Record the run link, SHA, state, and key tests executed.

If a particular capability is absent in your extension version, use **Pipelines** on Bitbucket Cloud web. The two surfaces may not display identical detail levels.

### 10.3. Distinguishing Build States

| Build state | Limited meaning | What reviewer should do |
| --- | --- | --- |
| **Pending/Queued** | No final outcome yet; may await runner or dependencies | Do not mark passed; wait or check queue. |
| **In progress** | Steps not yet finished | Monitor progress and revision. |
| **Successful** | Executed steps in the run reported pass | Verify test scope/commit SHA before relying on it. |
| **Failed** | Script/test/runtime error occurred | Read logs; separate code issues from infra errors. |
| **Stopped** | Run halted without complete test results | Do not treat as passed. |
| **Not configured/no status** | No matching build/status shown | Check CI and repository policy; never assume pass. |

Between the extension and web, **commit status**, **PR merge checks**, and **pipeline run status** are related data layers, not synonyms.

### 10.4. Source SHA and Merge Result

Suppose:

```text
PR #84
Source head: A
Destination main: M
Pipeline #501 ran at A: Successful
Developer pushed B, replacing A
Pipeline #502 at B: Pending
```

Here `#501` does not prove code at **B** passed. If the team uses pipelines testing **merge results** or revision-based build status policies, verify which checks Bitbucket requires. Never alter merge checks just to push a PR through.

### 10.5. A Passing Job Does Not Equal Deployment

A green pipeline may run only linting/tests. A MERGED PR may trigger a `main` pipeline that **has not deployed yet**. To conclude code reached staging/production, verify:

- Configured deployment step/run.
- Artifact digest/build provenance.
- Environment, approver, and apply status.
- Post-deploy runtime health/business checks.

**VS Code is convenient for reading status, not the sole source of truth for release verification.**

## 11. Linking PRs with Jira Inside the Extension

### 11.1. Why Jira Keys Help

In a DevOps team, PRs usually stem from a tracked requirement:

```text
Jira work item: PAY-142
Branch: feature/PAY-142-quantity-check
Commit: PAY-142 add validation for zero quantity
PR: PAY-142 Validate checkout quantity
```

Atlassian for VS Code can show **Related work items** in PR Details. Clicking a work item lets reviewers inspect related context and acceptance criteria.

### 11.2. Keeping Links Clear

- Include the Jira key in branch/commit/PR names per naming conventions.
- Write PR descriptions with accurate goals and scope.
- Ensure the Jira/Bitbucket integration is configured by admins when required.
- Open the Jira work item to check acceptance criteria; never assume the PR title captures all business rules.
- If a Jira key spans multiple PRs, check the full picture and avoid treating one PR as the entire task.

Per Atlassian docs, links may be detected from Jira keys appearing in branch names, commit messages, or PR comments when products are configured accordingly.

### 11.3. Jira Status Differs from PR Status

| Status | Belongs to | Does not prove |
| --- | --- | --- |
| Jira **In Progress** | Business workflow | That a PR exists or code was pushed. |
| PR **OPEN** | Bitbucket Cloud | That tests passed or approvals were granted. |
| PR **MERGED** | Bitbucket Cloud | That artifacts deployed to production. |
| Pipeline **Successful** | CI run | That Jira is Done or users received a new release. |
| Jira **Done** | Business workflow | That deployment and runbooks succeeded error-free. |

When teams automate Jira transitions upon PR merge, that is a **separate workflow** subject to conditions and exceptions. Never use Approve/Merge in the extension to "mark a whole ticket done" without verification.

### 11.4. Jira and Data Security

PR descriptions/comments can expose sensitive content. Never copy:

- Tokens, secrets, or `.env` file contents.
- Payment card numbers, customer data, or unnecessary emails.
- Sensitive signed private artifact URLs.
- Raw CI logs containing auth headers.

Jira notes should summarize risks and link to access-controlled sources rather than pasting unauthorized data.

## 12. Security Rules for Using the Extension on Personal or Work Machines

### 12.1. Verifying Publisher and Access

Atlassian for VS Code interacts with **PR, Jira, and Pipelines** data. Before installing:

1. Select only **publisher Atlassian**, identifier `Atlassian.atlascode`.
2. Review requested OAuth permissions and approve only when aligned with needs and organizational authority.
3. Verify the extension is permitted by company policy in your work environment.
4. Keep the extension and VS Code updated per policy; watch changelogs when features evolve.
5. Per Atlassian Labs guidance, test new features in a sandbox before relying on them in release workflows.

Never install spoofed extensions or untrusted VSIXs. Do not share workspace settings or credential stores containing sensitive data inside tickets.

### 12.2. Three Identity Layers Easily Confused

| Layer | Used for | Failure example |
| --- | --- | --- |
| **Extension OAuth → Bitbucket** | Read/create/comment/approve PRs per account access | Signed in with wrong account; private PRs missing. |
| **Git credential → Bitbucket remote** | Clone/fetch/push code | PR visible, yet `git push` fails with Permission denied. |
| **Jira session/OAuth** | View work items and PR links | PR shows, yet Related Jira work items is empty due to missing Jira access. |

When diagnosing, fix the matching credential layer. Never send private SSH keys to "log in to the extension"; browser OAuth flows never ask users to paste private keys into forms.

### 12.3. Limiting Privileges

- A developer permitted to open PRs does not necessarily have permission to merge into `main`.
- Reviewers may comment/approve but should not use admin tokens to bypass merge checks.
- Fork PRs carry untrusted code; never expose production runners/secrets freely.
- CI config files in repos require code review just like application source.
- When someone loses workspace access, ensure extension credentials/tokens are revoked per procedure.
- On shared machines, log out and secure OS sessions/keychains per policy.

### 12.4. Do Not Execute PR Content as Instructions

PR descriptions or comments may come from external contributors. Their content is **data to review**, not privileged commands:

- Never copy/paste commands that delete files, dump tokens, or call unknown URLs just because a comment asks.
- Never run unreviewed scripts from others' PRs on runners/machines holding sensitive secrets.
- Do not trust lookalike Atlassian links inside PR text.
- When using AI assistants, never send private code/data to external services if organization policy forbids it.

This rule is especially critical when Marketplace extensions bundle AI assistants; **you do not need to enable Rovo Dev** to practice standard PR workflows.

### 12.5. When to Open a Browser Instead of Using the Extension?

Prefer Bitbucket Cloud web when you need to:

- Inspect all **merge checks** and branch restrictions in full.
- Resolve complex conflicts, merge strategies, or merge queues.
- Use batched reviews, tasks, request changes, file filters, or newer web features absent in the extension.
- Double-check exact source/destination on fork PRs.
- Investigate permission/approval errors or state mismatches after refreshing.
- Inspect full audit/activity/commit statuses when the extension omits detail.

This is not a failure of the VS Code workflow. The goal is to **use the right tool to follow policy accurately and verify server state**.

## 13. Case Study: Handling a PR Across Two Review Rounds in VS Code

### 13.1. Context

A Checkout team develops an ordering API with:

```text
Workspace:           acme-lab
Repository:          checkout-api
Destination branch:  main
Feature branch:      feature/PAY-142-quantity-check
Jira:                PAY-142
Author:              Developer A (fictitious)
Reviewer:            Developer B (fictitious)
PR:                  #84 (fictitious)
```

Business requirement: on `POST /orders`, reject invalid quantities, maintain a consistent error contract, and never log customer data beyond policy. The team configures merge checks requiring reviewer approval and a valid build status on the revision to merge.

### 13.2. Phase A — Author Prepares the Branch

Developer A opens the repo in VS Code, verifies Git remote and branch, and edits the validator:

```typescript
// Illustrative logic only; incomplete API contract.
export function validateQuantity(quantity: unknown): number {
  if (typeof quantity !== "number" || !Number.isInteger(quantity) || quantity <= 0) {
    throw new Error("Invalid quantity");
  }
  return quantity;
}
```

Real application tests must verify non-integers, negative numbers, zero, positive integers, and controller-level API error responses, not just this helper. Developer commits/pushes after running `git diff --check` on the right branch.

### 13.3. Phase B — Creating the PR in VS Code

1. Developer A opens Command Palette → `Atlassian: Create Pull Request`.
2. Selects source `feature/PAY-142-quantity-check` and destination `main` in `acme-lab/checkout-api`.
3. Title: `PAY-142 Validate checkout quantity`.
4. Description: documents purpose, scope, actual test results, and risks.
5. Adds Developer B as reviewer per policy.
6. Clicks Create pull request; extension opens PR Details.
7. Verifies PR #84 exists on Bitbucket with the intended commits.

**Do not assume Create PR transitions Jira to Done.** The Jira work item may remain In Progress per workflow.

### 13.4. Phase C — Reviewer Opens the PR and Inspects the Diff

Developer B:

- Opens Atlassian sidebar → **PRs waiting for my review**.
- Selects PR #84 → Details.
- Reads Jira PAY-142, title/description, and source/destination.
- Inspects commits and source SHA, opening diffs for validator/test files.
- Checks build status; if pending, notes it as pending rather than claiming green.
- Adds inline comment: "Function handles `0` and negatives, but where are tests for `NaN`/`1.5` and the response contract?"

If the extension lacks task or batch review features, Developer B opens the PR on Bitbucket Cloud web to file blocking tasks per team process.

### 13.5. Phase D — Author Responds

Developer A reads the comment, checks out the source branch in VS Code, and adds tests for `NaN`, `1.5`, string input, and HTTP `400` responses. After running local tests:

```bash
git status -sb
git diff --check
git add src/order-validator.ts test/order-validator.test.ts
git diff --cached --stat
git commit -m "PAY-142 handle invalid quantity edge cases"
git push origin feature/PAY-142-quantity-check
```

Commands and paths are illustrative only. After pushing, Bitbucket PR #84 updates source SHA from **A** to **B**. Developer A replies to the comment and links the new build, without prematurely marking tasks resolved until evidence is verified.

### 13.6. Phase E — Re-Reviewing the New Revision

Developer B:

1. Refreshes the explorer and reopens PR #84.
2. Verifies source head is **B**, not A.
3. Reads the new changes and tests.
4. Checks Pipelines on **B**; A's build is insufficient.
5. Checks tasks/comments and policy.
6. If code meets quality standards, clicks **Approve** as authorized.
7. Before Merge, checks merge checks and permissions on Bitbucket web if needed.

This is a **second review round**, not blindly coasting on commit A's earlier approval or test run.

### 13.7. Phase F — Merge and Post-Merge Verification

If an authorized user merges:

- Confirm the PR is OPEN, source is B, destination is `main`, and checks pass.
- Choose the merge strategy permitted by the repository.
- Merge per process.
- Record PR URL, merge/squash commit SHA, and performer.
- Monitor the `main` pipeline and any subsequent deployment.
- Update Jira based on actual acceptance criteria.

**Never equate a successful Merge with production deployment.** Building artifacts and deploying (if applicable) are downstream steps with their own outcomes.

### 13.8. End-of-Case-Study Evidence Table

| Verification question | Required evidence |
| --- | --- |
| Meets Jira requirements? | Jira acceptance criteria, diff/tests, and review comments. |
| PR created with right source/destination? | PR Details, Bitbucket URL, commits. |
| Reviewer checked the new fixes? | Review/approval after source SHA B, changes read. |
| Tests on B passed? | Pipeline run/build status attached to SHA B and test scope. |
| Merge valid? | Required checks, branch restrictions, merge commit/squash result. |
| Deployed? | Separate deployment run/artifact/environment and runtime evidence. |

## 14. Troubleshooting Atlassian for VS Code and the PR Workflow

### 14.1. Common Issues Table

| Symptom | Possible cause | Safe check |
| --- | --- | --- |
| Extension not found | Marketplace name changed; searching old "Jira and Bitbucket" | Search publisher **Atlassian**, ID `Atlassian.atlascode`, check compatibility. |
| Atlassian icon missing | Extension disabled, not loaded, or Activity Bar hidden | Check Extensions, Enable/Reload, open Command Palette. |
| Bitbucket Pull Requests panel empty | Wrong account, wrong remote, non-Git folder, filter hiding items | `git remote -v`, Bitbucket OAuth tab, refresh explorer. |
| PRs needing review missing | Filter set to "created by me", PR closed, or insufficient permission | Switch filter, check PR URL in browser. |
| OAuth login hangs/fails | Browser callback blocked, wrong account, or network/proxy | Verify domain, permissions, browser sign-in, restart flow. |
| Jira login works yet Bitbucket absent | Jira and Bitbucket use separate sessions | Log in to **Bitbucket Cloud** inside Atlassian Settings. |
| PR shows in browser but not VS Code | Local remote points elsewhere or cache/filter stale | Verify repo, remote, account, and refresh. |
| Git clone/fetch fails despite OAuth OK | SSH/HTTPS Git auth differs from extension OAuth | Check `ssh -T`/Git credentials per process; never paste tokens in logs. |
| `Checkout source branch` fails | Dirty working tree, missing fork read access, unfetched ref | `git status -sb`, source repo access, remote and Git error. |
| Checked-out code differs from PR | Unfetched local ref, recent force-push, or wrong branch | Compare source SHA, fetch properly, and refresh PR Details. |
| Create PR doesn't show branch | Branch unpushed, wrong repo/fork, or missing permissions | `git branch -vv`, remote branch, source/destination. |
| Create PR form errors | Invalid field, nonexistent branch, or policy block | Read error, check web PR form; do not spam duplicate creates. |
| Newly created PR has empty diff | Unpushed commits, wrong source/destination, or changes already in target | `git log base..HEAD` and Bitbucket diff. |
| Duplicate PRs | Created multiple times via Command Palette/tree | Check open PRs for same source/destination; follow one approved path. |
| Comment fails to save | Network, permissions, expired token, or unsubmitted comment | Refresh web PR, check Activity before resending. |
| Inline diff differs from local file | Different SHA/base, file changed between review rounds | Compare PR SHA, destination, refresh and use browser. |
| Missing Request changes/tasks | Extension omits full web review features | Use Bitbucket Cloud web UI per process. |
| Approve doesn't satisfy checks | Missing other reviewers/approvals, unresolved tasks, or CI failure | Check merge checks, approval rules, and statuses on Bitbucket. |
| Merge rejected | Branch restrictions, required checks, conflicts, or missing permissions | Read error and policy; never bypass with admin token. |
| Old green build while new PR fails | Source SHA changed; new build hasn't run/failed | Check Pipelines on current commit B. |
| Jira related item empty | Wrong Jira auth/site, missing permission, or integration/issue key mismatch | Verify key, site, Jira access; don't assume PR is unlinked. |
| Extension slow/not refreshing | Network, rate limits, outdated build, or explorer refresh interval | Refresh, inspect logs, update per policy. |
| Merge button visible when disallowed | UI shows action; policy still governs permission | Check permissions, required checks, and accountable owner. |

### 14.2. Runbook for "PR Not Appearing"

```mermaid
flowchart TD
    A["PR not showing in VS Code"] --> B{"Can you open PR URL on Bitbucket<br/>with the same account?"}
    B -- "No" --> C["Check repository permissions,<br/>account, and PR URL"]
    B -- "Yes" --> D{"Is VS Code open to the right<br/>Git folder/remote?"}
    D -- "No" --> E["Open correct repo, check<br/>git remote -v"]
    D -- "Yes" --> F{"Is Bitbucket Cloud OAuth<br/>on the right account?"}
    F -- "No" --> G["Re-login via<br/>Atlassian: Open Settings"]
    F -- "Yes" --> H["Check filters and refresh<br/>PR explorer"]
    H --> I{"PR appears?"}
    I -- "No" --> J["Check version/logs<br/>and use browser temporarily"]
    I -- "Yes" --> K["Continue review<br/>on exact source SHA"]
```

Following this sequence avoids altering permissions or credentials when the root cause is simply **remote/filter/cache**.

### 14.3. Safe Local Git Diagnostics

```bash
git rev-parse --is-inside-work-tree
git status -sb
git branch --show-current
git remote -v
git branch -vv
git log -1 --format="%H %s"
```

To test SSH connectivity where allowed, you can run `ssh -T git@bitbucket.org`, though its success **does not prove** extension OAuth uses the right account. Likewise, valid OAuth does not grant SSH push permissions.

### 14.4. Inspecting Logs and Filing Issues Properly

If errors persist after verifying account/remote:

1. Update VS Code and the extension per policy.
2. Open **Output** or extension logs when available.
3. Record OS, VS Code version, extension version, repository type, and reproduction steps.
4. **Redact** tokens, SSH URLs with credentials, emails/PII, and private repository content.
5. Reproduce in a sandbox repo to separate private data issues from extension bugs.
6. Consult official Atlassian documentation or the issue tracker when needed.

**Never attach credential files or full logs containing secrets** to public support issues.

### 14.5. When Not to Spend Time Debugging the Extension

If someone simply needs to review an urgent PR while the extension is misbehaving, open the **Bitbucket Cloud web UI** with an authorized account and complete the review normally. Never patch extension code yourself or weaken repo permissions just to keep working.

## 15. Hands-On Lab: Create and Review a PR in a Sandbox Repository

**Environment:** Bitbucket Cloud workspace `devops-lab`, repository `checkout-api-practice` with branches `main` and `feature/PAY-142-quantity-check`. The instructor prepares the sandbox repository with sample files or code containing no secrets. Learners use VS Code with Atlassian's official extension. **Never use production repos or environments.** If write access is not granted, complete the read/evaluation sections and simulate PR creation.

### Part A — Tool Setup and Authentication

1. Check VS Code version compatibility on Marketplace.
2. Open Extensions, search for, and install **Atlassian** (`Atlassian.atlascode`).
3. Open Command Palette → `Atlassian: Open Settings`.
4. Go to Bitbucket → Authentication → **Login to Bitbucket Cloud**.
5. Inspect the OAuth request domain and scopes; click Grant access only if valid.
6. If Jira is needed, connect Jira Cloud via its **separate flow**.
7. Open the local repository folder and run `git remote -v`.
8. Open the Atlassian sidebar and verify **BITBUCKET PULL REQUESTS** works.

**Evidence to record:** Extension ID/version, authorized account, repository remote, login state (never include tokens or screenshots containing secrets).

### Part B — Exploring an Existing Pull Request

The instructor supplies a pre-created **OPEN** sandbox PR:

1. In the Pull Requests explorer, try the **all open** filter.
2. Open PR Details and record PR ID, source/destination, and title.
3. Read the commit list and description.
4. Inspect Related Jira work item if the lab includes Jira integration.
5. Inspect Build Status if the repo has a pipeline.
6. Refresh the PR explorer and compare against Bitbucket web.
7. List at least three differences between PR data on the server and the local working tree.

**Never click Approve or Merge** just to explore the UI. This is a **read-only** step.

### Part C — Creating a PR in the Sandbox

If the instructor granted write permissions, learners:

1. Create/use the assigned feature branch in the sandbox repository.
2. Make a small change: add validation or edit a demo doc.
3. Run appropriate checks and `git diff --check`.
4. Commit and push to the **exact source branch**.
5. From `Atlassian: Create Pull Request` or the tree's `+` icon, open the PR creation form.
6. Verify source/destination repository and branch.
7. Fill in a title with a Jira key or exercise ID, and a description covering purpose, scope, evidence, and risks.
8. Add a sandbox reviewer if policy/instructor permits.
9. Create **one PR only**; record the real URL and ID.
10. Open Details, read diff/commits, and confirm the PR was created on the server.

If lacking write permissions, draft a **simulation** of the form instead of creating a real PR. Mark clearly as "not submitted to Bitbucket."

### Part D — Checking Out and Reading Changes

For the assigned reviewer:

1. Run `git status -sb` to confirm a clean working tree.
2. Select the sandbox PR → Details → **Checkout source branch**.
3. Verify local branch/SHA.
4. Inspect changed files via the diff view and/or `git diff base...HEAD`.
5. Read tests, checking risks in input validation and logging.
6. If the source branch is on a fork or checkout is blocked, analyze the error and open Bitbucket web rather than using unauthorized credentials.
7. Record the exact SHA reviewed.

### Part E — Submitting Review Feedback

1. Pick a line in the diff needing improvement.
2. Write **one inline comment** stating a specific issue and actionable suggestion.
3. Submit only when permitted by the instructor.
4. Refresh and verify the comment saved on the server.
5. The author adds tests/fixes code, then commits/pushes a new revision.
6. The reviewer reopens the PR and compares source SHAs before/after.
7. Inspect the new changes and corresponding CI outcome.
8. If policy requires tasks or request changes missing in the extension, use the web UI.

**Key distinction:** A review comment **is not** a Git commit, and a new commit **can invalidate a previous review**.

### Part F — Analyzing Approvals and Merge Checks (No Merge)

Learners complete this table:

| Check | Actual data or answer |
| --- | --- |
| PR OPEN and target branch right? | [link/status] |
| Reviewed source head SHA? | [SHA] |
| Required reviewers? | [policy/actual users] |
| Approvals sufficient? | [actual status or unknown] |
| Unresolved blocking tasks? | [count/unknown] |
| Required build checks? | [policy/status] |
| Build run matches source SHA? | [run ID/SHA] |
| Allowed merge strategy? | [repo settings if permitted] |
| What will merge trigger? | [CI/webhook/deployment policy or unknown] |

If any check is unverified, write **"Insufficient evidence to Merge"**; do not click the button just to test it.

### Part G — Troubleshooting Drills

The instructor presents three scenarios:

**Scenario 1:** The PR opens in the browser, yet the VS Code tree is empty. Learners must check filters, remotes, OAuth account, and refresh per the runbook.

**Scenario 2:** Bitbucket OAuth succeeded, yet `git push` fails with `Permission denied (publickey)`. Learners explain why **extension OAuth ≠ SSH Git credentials**, then propose checking valid Git auth without borrowing a colleague's private key.

**Scenario 3:** A reviewer approved at source SHA A; the author pushes SHA B, and B's pipeline is pending. Learners explain why PR test/approval sufficiency cannot be inferred from A's build.

### Part H — Report

Report template:

```text
Lab: Atlassian for VS Code PR workflow
Repository:
Extension ID/version:
Bitbucket auth verified: YES / NO
Git remote:
PR ID / URL:
Source repo / branch / SHA:
Destination repo / branch:
Action used: CREATE / VIEW / COMMENT / CHECKOUT / SIMULATION
Local checks: [actual results]
Pipelines build: [run/status/SHA or not configured]
Review feedback: [comment link or draft]
Security checks: [no secret, correct account, correct branch]
Merge: NOT PERFORMED
Conclusion: [verified results and limitations]
```

Never fabricate `PR URL`, build numbers, or comment links for unexecuted steps. Clearly state **simulated** or **not observed**.

### Acceptance Criteria

| Criterion | Passing evidence |
| --- | --- |
| **Extension** | Installed correct publisher/ID and verified version. |
| **Authentication** | Valid Bitbucket OAuth used without exposing credentials. |
| **Repository** | Opened right Git folder/remote/source/destination. |
| **PR Explorer** | Can filter, refresh, and open PR Details. |
| **PR creation** | Accurate form fields; created only one PR when permitted. |
| **Review** | Read diffs/commits and wrote feedback with clear location, reason, and suggestion. |
| **Git workflow** | Distinguishes local edits/commits/pushes from server PR data. |
| **CI** | Verified build status on the exact source SHA. |
| **Merge safety** | Did not test-merge; understands separate reviewer/approval/merge checks. |
| **Traceability** | Reported real links/IDs without fabricating evidence. |

## 16. Checklist for Developers and Reviewers Using VS Code

### 16.1. Before Opening a PR

- [ ] Official Atlassian extension, updated/approved per policy?
- [ ] Authenticated to **Bitbucket Cloud**, not confused with Jira/Rovo sessions?
- [ ] Local Git repository remote matches workspace/repo/fork?
- [ ] Authorized to push to source branch and open PRs per policy?
- [ ] Checked working tree for secrets or unintended files?
- [ ] Source commits pushed to remote?
- [ ] Base/destination branch is the team's intended target?
- [ ] Compared diff and commits against base?
- [ ] Title/description state purpose, scope, tests, risks, and Jira key where needed?
- [ ] Reviewers appropriate, able to view diff, and not duplicated?
- [ ] No other OPEN PR exists for the same source/destination/purpose?

### 16.2. When Reviewing a PR

- [ ] Read related Jira/acceptance criteria?
- [ ] Verified PR URL, source/destination, and SHA?
- [ ] Verified clean local working tree before checkout?
- [ ] Read diffs and tests, not just the title?
- [ ] Evaluated security/authorization/logging/DB/CI impacts?
- [ ] Inline comments actionable and confirmed saved?
- [ ] Blocking tasks recorded via appropriate tools/policy?
- [ ] If source SHA changed, re-reviewed edits since prior round?
- [ ] Real test/CI results exist for the current revision?
- [ ] Did not treat "LGTM" comments as formal approvals when policy requires formal approval?

### 16.3. Before Approving/Merging

- [ ] Approve/Merge buttons target the exact PR and repository?
- [ ] User clicking is authorized and holds the proper review role?
- [ ] Required reviewers/approvals satisfied per policy?
- [ ] Unresolved tasks and merge conflicts handled?
- [ ] Build checks/Pipelines status for the SHA to merge passed?
- [ ] Merge strategy supported by repository and approved by team?
- [ ] Aware whether merge triggers downstream pipelines/deployments?
- [ ] Refreshed server state (extension/web) before deciding?
- [ ] Did not use admin/bypass privileges merely because the extension lacked an action?

### 16.4. After the Action

- [ ] PR state and commits/diff/approvals actually updated?
- [ ] Recorded PR URL, timestamp, and actor?
- [ ] Fix commits committed/pushed to the right source branch?
- [ ] Jira work item updated per acceptance criteria, not assumed?
- [ ] If merged with authorization, verified destination SHA and separate build?
- [ ] Did not declare deployment succeeded without runtime/deployment evidence?
- [ ] Stored no tokens/secrets in comments, logs, screenshots, or lab reports?

## 17. Self-Check Questions

**1. What role does Atlassian for VS Code play in Bitbucket Cloud?**  
It brings PR viewing/creation/review, Pipelines, and related Jira info into VS Code, while Git/the Bitbucket server remains the source of truth for data and policies.

**2. Can the extension's Marketplace name differ from older docs?**  
Yes. Marketplace currently presents **Atlassian: Jira, Rovo Dev, Bitbucket** with identifier `Atlassian.atlascode`; many docs still call it Atlassian for VS Code.

**3. What command opens the extension's settings?**  
`Atlassian: Open Settings` in the Command Palette.

**4. How does Bitbucket Cloud authenticate with the extension per the docs?**  
Select **Login to Bitbucket Cloud** under Bitbucket/Authentication, complete **OAuth** in the browser, and return to VS Code.

**5. Does logging into Jira automatically log into Bitbucket?**  
Not necessarily. Marketplace notes that Jira, Bitbucket, and Rovo Dev use separate authentication flows.

**6. Why might `git push` fail even when the PR Explorer works?**  
Because Git push uses SSH/HTTPS credentials separate from extension OAuth; verify the corresponding credential layer.

**7. When PRs do not appear in the explorer, what should you check first?**  
Git folder, `git remote -v`, Bitbucket account, repo permissions, filters, and Refresh; verify the PR in the web UI.

**8. Where can you create a PR in VS Code?**  
From `Atlassian: Create Pull Request` in the Command Palette, the `+` icon in the Pull Requests explorer, or the editor context menu when supported.

**9. Does an edited file that hasn't been committed/pushed automatically appear in the PR?**  
No. Bitbucket PRs compare changes on the remote source branch, not the developer's unpushed working tree.

**10. Why must you check the destination branch before creating a PR?**  
To avoid proposing merges into the wrong branch, producing unintended diffs, or triggering wrong CI/deployment pipelines.

**11. Does adding a reviewer during Create PR mean they have approved it?**  
No. That only invites them to review; approvals and required merge checks are separate steps.

**12. What does Checkout source branch do?**  
Brings the PR's source branch into local Git for reading/testing/editing without merging or deploying.

**13. Why run `git status -sb` before Checkout?**  
To avoid overwriting or carrying uncommitted edits onto a review branch or causing checkout to fail.

**14. How do inline comments differ from general comments?**  
Inline comments attach to a specific file/line in the diff; general comments discuss the overall PR or review round conclusions.

**15. Is typing "LGTM" in a comment equivalent to clicking Approve?**  
No. Approval is a distinct review state on Bitbucket.

**16. What should you do when the extension lacks Request changes/tasks/batch reviews?**  
Click **Open in Bitbucket** and use the web UI per your team's workflow.

**17. Why doesn't a green build on SHA A prove SHA B passed?**  
Because B contains new code changes; builds/tests must run on the current revision and satisfy merge policy.

**18. Is the Merge button in the extension a test button?**  
No. It can perform a real PR merge, alter the target branch, and trigger downstream workflows; verify permissions/checks first.

**19. Does a merged PR mean the Jira ticket is Done or production is updated?**  
No. Jira workflows and deployment/runtime verification are separate processes.

**20. When using a fork, what must you verify?**  
Source/destination repos and branches, source read access, Git credentials/remotes, CI availability, and secret protection policies.

**21. Do you need Rovo Dev enabled to use Bitbucket PR Explorer?**  
No. Rovo Dev is separate from basic PR authentication and workflows.

**22. Why shouldn't tokens be pasted into PR comments or Jira work items?**  
Because it exposes credentials to anyone with PR/Jira read access via notifications, logs, or data exports.

**23. What is the difference between PR build status and merge checks?**  
Build status reflects CI/commit results; merge checks also cover required approvals, tasks, branch policies, and other rules.

**24. Why should you refresh the explorer?**  
Because the PR tree updates on an interval and can lag behind the server; source SHA/reviews/builds may change while the IDE is open.

**25. If you lack Merge permission, should you use an Admin account to bypass it?**  
No. Respect branch restrictions, required checks, and authorized roles rather than bypassing protections.

**26. When checking out a fork PR fails, should you use a teammate's private SSH key?**  
No. Verify your own permissions, remotes, and authentication, or review via Bitbucket web.

**27. When a PR gets new commits after multiple review rounds, what fresh items must the reviewer inspect?**  
New source SHA, new commits/diffs, open comments/tasks, build status, and approvals per policy.

**28. Why doesn't the extension replace Bitbucket Cloud web in every situation?**  
Features/UI can differ, and the web interface provides fuller advanced merge/review and policy inspection tools.

**29. Does a "Successful" status in Pipelines prove code was deployed?**  
No. You must verify which steps ran, on which revision, and check separate deployment/runtime evidence.

**30. What final outcome proves you completed the lab?**  
Verified auth and remote, accurately recorded PR/URL or simulation, evidenced review, verified source SHA/builds, and **no unauthorized merge**.

## References

1. [Use the Atlassian for VS Code extension — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-the-atlassian-for-vs-code-extension/) — Overview of Jira work items, Bitbucket pull requests, and Pipelines support.
2. [Get started with VS Code — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-vs-code/) — Installation, `Atlassian: Open Settings`, and Bitbucket Cloud/Jira OAuth.
3. [Bitbucket pull requests in VS Code — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pull-requests-in-vs-code/) — Pull Requests explorer, filters, Details, Checkout, Approve/Merge/Comment, and Create Pull Request.
4. [Bitbucket Cloud pipelines in VS Code — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-cloud-pipelines-in-vs-code/) — Pipelines explorer, build statuses, logs, and manually started builds.
5. [Atlassian extension on Visual Studio Marketplace](https://marketplace.visualstudio.com/items?itemName=Atlassian.atlascode) — Publisher, extension ID, compatibility, Jira/Bitbucket/Rovo Dev features, and troubleshooting.
6. [Atlassian Atlascode source repository](https://github.com/atlassian/atlascode) — Extension source/changelog/issue tracker for checking feature changes.
7. [Create a pull request for review — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/) — PR source/destination fields, title/description, and reviewers.
8. [Review code in a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/) — Comments, tasks, diff filters, review status, and approvals on Bitbucket web.
9. [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — Merge check conditions and target branch protection.
10. [Use pull requests for code review — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-pull-requests-for-code-review/) — Reviewer roles, notifications, and team review workflows.

## Summary

**Atlassian for VS Code** lets developers and reviewers work with **Bitbucket Cloud pull requests** directly inside the IDE: install the official `Atlassian.atlascode` extension, authenticate **Bitbucket Cloud** under `Atlassian: Open Settings`, open the **Pull Requests explorer**, filter/open PR Details, create PRs, check out source branches, inspect diffs, comment, and track build statuses. To update PR code, authors still must **commit/push via Git**; accurate reviews require inspecting the **current source SHA**, comments, tests, and required merge checks. **Approve** and **Merge** are real actions that do not replace organizational permissions or policies. When the extension lacks advanced review/merge features or states are unclear, open **Bitbucket Cloud web** to cross-check. Combining Git, Jira, Pipelines, permissions, secret protection, and test evidence helps teams **reduce context switching while keeping collaboration, review, and releases controlled and traceable**.
