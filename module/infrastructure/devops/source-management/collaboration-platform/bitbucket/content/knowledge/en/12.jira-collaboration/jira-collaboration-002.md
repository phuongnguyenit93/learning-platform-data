# Linking Branches, Commits, and Pull Requests Using Jira Issue Keys

In a development team, a **Jira issue** indicates what work needs to be done and its completion criteria, while **Bitbucket Cloud** stores Git code, commit history, and pull requests (PRs) used to bring changes into shared branches. When the two systems are connected, placing the **Jira issue key** in the right locations within branch names, commit messages, and PR titles helps everyone trace the chain: **requirement → modified code → review → check results → merge**.

This lesson belongs to the **Jira and Collaboration** chapter of the **COLLABORATION_BITBUCKET** module. It is one link in the collaboration workflow across workspaces, Git repositories, permissions, branches, code review, merge checks, Bitbucket Pipelines, webhooks, and runners. **The primary goal** is to establish verifiable development links, rather than merely typing a ticket code into text.

> **Scope:** Examples use **Jira Software Cloud** and **Bitbucket Cloud** already integrated. Account names, projects, repositories, and issues are illustrative only. UI elements, visibility permissions, and certain automations may vary by configuration, service plan, and current version.

## 1. Learning Objectives

After this lesson, you will be able to:

- Identify a valid **issue key** such as `SHOP-214` and distinguish it from an issue title, URL, commit hash, or branch name.
- Explain the conditions required for Jira to display development information from Bitbucket Cloud.
- Place issue keys into **branch names**, **Git commit messages**, and **pull request titles** following a consistent convention.
- Create a branch from Jira or Git CLI, push commits to Bitbucket, and open a traceable PR.
- Cross-reference **Development** in Jira with **Commits / Branches / Pull requests** in Bitbucket.
- Distinguish **development linking** from **Smart Commits / Jira Automation** that can affect issue status.
- Troubleshoot causes when Jira does not display expected commits, branches, or PRs.
- Avoid exposing secrets through commit messages, branch names, PRs, and Jira notifications.

## 2. Understanding Issue Keys and Linking Semantics

### 2.1. What Is an Issue Key?

A Jira work item typically has an **identifier key** formatted as `PROJECTKEY-123`. For example:

| Component | Example | Meaning |
| --- | --- | --- |
| Jira project key | `SHOP` | Jira project code, not the project's display name. |
| Issue number | `214` | Issue identifier number within the project. |
| Jira issue key | `SHOP-214` | Full key to reference a specific work item. |
| Issue summary | `Validate shipping address` | Descriptive task title, does not replace the issue key. |
| Illustrative URL | `https://your-site.atlassian.net/browse/SHOP-214` | Path that opens the issue in Jira when the site and access permissions match. |

**Issue keys normally use a hyphen `-`, not an underscore `_`**. For example, `SHOP_214` is not equivalent to `SHOP-214`. Always **copy the key from Jira**, and do not guess the key from the project name, because an organization may use a project code different from the team's informal name.

An issue key can be used in multiple places in Git/Bitbucket:

```text
Jira issue:       SHOP-214
Branch:           feature/SHOP-214-validate-shipping-address
Commit message:   SHOP-214 fix: reject invalid shipping address
Pull request:     SHOP-214: Validate shipping addresses
```

In this example, all three objects carry **`SHOP-214`**. Consequently, anyone looking at any of these objects immediately recognizes the related business requirement.

### 2.2. Does Having an Issue Key Link Automatically?

**Not necessarily.** Simply writing `SHOP-214` in Git does not guarantee Jira will display development data if **Jira and Bitbucket are not properly connected**, the repository is outside the integration scope, or the account lacks viewing permissions.

When the integration works and data is synchronized, Jira Software can show related branches, commits, pull requests, and statuses in the **Development** area of the issue. Field/button names depend on the UI. From Bitbucket, team members can also navigate to Jira issue links when the system recognizes the key.

**Linking is not verification:** a `SHOP-214` string in a commit message does not prove the commit author is the issue assignee, does not mean the PR has been approved, and does not automatically transition the Jira issue to **Done**.

### Traceability Journey Diagram

```mermaid
flowchart TD
    A["Jira Software: SHOP-214\nRequirements and acceptance criteria"]
    B["Bitbucket branch\nfeature/SHOP-214-validate-shipping-address"]
    C["Git commits\nSHOP-214 fix: ..."]
    D["Pull request\nSHOP-214: Validate shipping addresses"]
    E["Review, merge checks, and Pipelines"]
    F["Target branch / release"]
    A -->|"Issue key and Jira–Bitbucket integration"| B
    B --> C
    C --> D
    D --> E
    E --> F
    B -. "Development link" .-> A
    C -. "Development link" .-> A
    D -. "Development link" .-> A
```

Dashed arrows represent development information **linked back to Jira** when the connection and access permissions match. Whether **build/deployment** results are fed into Jira also depends on the corresponding integration and development data configuration.

## 3. Prerequisites Before Practice

You need to verify at least four conditions:

1. **Jira Software Cloud and Bitbucket Cloud are connected.** Administrators establish the connection following Atlassian's supported procedure. Being able to log into both products with the same account **does not mean** they are integrated.
2. **The repository is within the connection scope.** If the company has multiple workspaces or multiple Jira sites, do not assume every repository reports data to the exact site/project you are viewing.
3. **You have appropriate permissions:** view the Jira issue, view/clone the private repository, push source branches, and create PRs per current permissions. Users with read-only access cannot necessarily push code.
4. **The issue actually exists:** `SHOP-214` must be an active work item, not a made-up code not yet created in Jira. For hands-on practice, use authorized sandbox issues and repositories.

### Checking the Integration from the UI

- **In Jira:** open an issue → look for the **Development** area or equivalent development information. If missing, check the project type, permissions, app connections, and site-level settings.
- **In Bitbucket:** go to the repository → check whether commits/PRs carrying an issue key link to Jira. Administrators can check the Jira integration item in workspace/repository settings or on the Jira side depending on the current UI.
- **If data is missing:** do not try to fix it by batch-renaming branches immediately. First confirm the Jira site, Bitbucket workspace, repository, and access permissions are correct.

In an organizational environment, setting up/editing connections must be performed by someone with appropriate administrative rights; learners should not connect company repositories to personal Jira sites for testing.

## 4. Conventions for Placing Jira Keys in Branches, Commits, and PRs

A useful convention must be **readable, consistent, and avoid exposing sensitive information**.

| Object | Recommended Pattern | Example |
| --- | --- | --- |
| Feature branch | `feature/ISSUEKEY-short-description` | `feature/SHOP-214-validate-shipping-address` |
| Bugfix branch | `fix/ISSUEKEY-short-description` | `fix/SHOP-214-empty-postal-code` |
| Hotfix branch | `hotfix/ISSUEKEY-short-description` | `hotfix/SHOP-214-reject-bad-address` |
| Commit message | `ISSUEKEY type: brief summary` | `SHOP-214 fix: validate postal code` |
| PR title | `ISSUEKEY: change summary` | `SHOP-214: Validate shipping address input` |
| PR description | Issue link + scope + tests | `Jira: SHOP-214` and verification steps |

These are **team conventions**, not mandatory Git/Bitbucket branch naming rules. You may use `feature/SHOP-214` or another structure as long as the team agrees and Jira recognizes the key.

**Avoid the following cases:**

- Missing project code: `feature/214-fix-address` — does not provide the full Jira issue key.
- Wrong separator: `SHOP_214` instead of `SHOP-214`.
- Putting another issue's key into a PR just to "get a link", causing inaccurate scope tracing.
- Including sensitive customer codes, contract numbers, passwords, tokens, or personal data in branches/commits/PR titles — these values can be logged and sent via notifications.

### One Commit for Multiple Issues?

Technically, a commit message or PR can mention **multiple issue keys**. In that case, links may appear on multiple issues, making impact assessment harder. If a large piece of work genuinely spans multiple issues, the team should clearly note the primary issue, dependent issues, and scope on the PR. **Do not try to add every issue to every commit**; prefer tying commits to the changes they actually implement.

## 5. Method 1 — Creating a Branch Directly from a Jira Issue

When Jira Software Cloud is connected to Bitbucket and the user has the necessary permissions, you can create a branch right inside the issue context:

1. Open the Jira issue, e.g., `SHOP-214`.
2. Locate the **Development** section or the **Create branch** action.
3. Choose the Bitbucket repository in the right workspace/project and choose the **base branch** (e.g., `develop` or `main` per team workflow).
4. Name the branch containing `SHOP-214`. Depending on the UI, Jira may pre-suggest a name including the issue key.
5. Finish creating the branch; open Bitbucket to confirm the created branch name and target Git source.
6. Clone/fetch the branch locally when ready to develop.

**Always check the base branch:** Creating a branch from `main` when the work should be based on `develop` can cause the PR to have wrong scope or miss foundational changes. The Jira issue key **does not decide** the source/destination branch for you.

If the **Create branch** button is absent, do not immediately assume Jira is broken. The connection might not be configured, you may lack repository permissions, the UI may differ, or the project may not have the corresponding feature. In that case, you can create the branch via Git CLI as shown in the next section.

## 6. Method 2 — Creating a Keyed Branch via Git CLI

Suppose the Bitbucket repository has HTTPS URL `https://bitbucket.org/acme-dev/orders-api.git` and uses `develop` as the integration branch. You have confirmed clone/push permissions.

```bash
# Use only the URL of a repository you are authorized to access
git clone https://bitbucket.org/acme-dev/orders-api.git
cd orders-api

# Sync remote-tracking refs
git fetch origin

# Use the exact base branch agreed upon by the team
git switch -c feature/SHOP-214-validate-shipping-address origin/develop
```

The command `git switch -c <new-branch> <start-point>` creates a new branch from `origin/develop`. If the actual repository does not have `develop`, substitute the right integration branch; do not guess based on the example.

After modifying code, inspect the files to be committed:

```bash
git status
git diff
git add src/shipping/address-validator.ts
git add test/shipping/address-validator.spec.ts
git diff --cached
git commit -m "SHOP-214 fix: validate shipping address"
git push -u origin feature/SHOP-214-validate-shipping-address
```

**Before `git add` or committing:** check `.gitignore`, and do not add `.env`, API keys, tokens, private keys, customer data, or unnecessary build files to the repository. Example commands and paths only apply to files you actually have; if these files do not exist, substitute actual files.

### Why Put the Issue Key in Both Branch and Commit Messages?

The two placements complement each other:

- **Branch name** helps anyone browsing the repository understand the branch's purpose and helps Jira display related branch information.
- **Commit message** ties the key to specific changes, even if the branch is later merged, deleted, or commits are moved to another branch.
- **PR title** helps reviewers and release managers know which requirement the PR addresses, while supporting linking and search in collaboration tools.

When reviewing code, **do not rely solely on the branch name**. A branch can contain out-of-scope commits, and a commit can originate from a cherry-pick or rebase; check the **diff**, issue keys in commits, and PR content.

## 7. Creating a Pull Request Linked to a Jira Issue

After pushing the source branch to Bitbucket:

1. Open the right repository `orders-api` in Bitbucket Cloud.
2. Select **Pull requests → Create pull request**.
3. Select source `feature/SHOP-214-validate-shipping-address` and destination `develop` (or the team's appropriate target branch).
4. Set a title containing the issue key, e.g., **`SHOP-214: Validate shipping address input`**.
5. In the description, reference the Jira issue along with the scope of changes, tests, and out-of-scope items.
6. Check the **Commits** and **Diff/Files changed** tabs to avoid unintended code.
7. Invite appropriate reviewers, create the PR, and verify whether the PR linked to the Jira issue.

Example PR description:

```markdown
## Jira
SHOP-214 — Validate shipping address data

## Changes
- Validate postal code and required address fields.
- Return input validation errors when data is invalid.
- Add unit test for empty postal code.

## Testing
- Unit tests: pass (verify Pipelines result on latest commit).
- Tested valid and invalid inputs.

## Out of Scope
- No database schema or payment logic changes.
```

Having `SHOP-214` in the title helps viewers scanning the PR list quickly identify related work. Linking the issue in the description makes reading requirements convenient; however, **automatic development linking** still depends on integrated data sources and how the system recognizes keys. Therefore, verify on the Jira screen rather than just seeing the text `SHOP-214`.

### PR Title Does Not Replace Code Review Rules

Having a Jira key in the PR **does not mean**:

- The PR has been approved by reviewers;
- Tests or Bitbucket Pipelines ran successfully;
- Merge checks passed/are enforced;
- The PR creator has permission to merge into a protected branch;
- The Jira issue automatically moves to `Done` after the PR is created or merged.

Jira provides **business traceability**; Git and Bitbucket provide **code change control**. If you want to transition issues automatically based on development events, you must configure Jira Automation, Smart Commits, or an organization-approved mechanism — those are separate configurations.

## 8. Checking Links from Jira and from Bitbucket

### On the Jira Issue

1. Open `SHOP-214`.
2. Locate the **Development** area.
3. Check **Branches** to see if `feature/SHOP-214-validate-shipping-address` is listed.
4. Check **Commits** to see if commit `SHOP-214 fix: validate shipping address` is listed.
5. Check **Pull requests** to see if the newly created PR and its current status appear.
6. Open each item to confirm it leads to **the exact repository** and the right source/destination.

### In Bitbucket

1. Open the branch list and confirm the branch contains `SHOP-214`.
2. Open the commit to read the message and diff; match the hash with the information shown in Jira.
3. Open the PR and check title, description, commit list, source/destination, and review/Pipelines sections.
4. If the UI shows a Jira link on the commit or PR page, verify that it opens **the correct Jira site** and issue `SHOP-214`.

### Expected Results Matrix

| Created Object | Primary Evidence | Additional Verification Needed |
| --- | --- | --- |
| Branch containing `SHOP-214` | Branch exists in Bitbucket; Jira Development shows Branches when connected. | Correct workspace/repository and base branch. |
| Commit message containing `SHOP-214` | Commit pushed to remote; Jira Development shows Commits once synced. | Correct commit hash, diff, and authorized users/groups. |
| PR title containing `SHOP-214` | PR exists; Jira Development shows Pull requests when supported/synced. | Correct source/destination, PR status, reviewers, and builds. |
| Merged PR | Bitbucket records merged status and destination branch received changes. | Jira shows corresponding development status; **issue workflow** status is a separate matter. |

**Do not confuse Jira displaying a commit with verified author identity.** Author/Committer in Git is metadata; the pusher, reviewer, and merger are separate roles that may require checking Bitbucket activity.

## 9. How Does Development Linking Differ from Smart Commits?

Putting `SHOP-214` in a branch name, commit message, or PR is mainly for **linking and traceability**. **Smart Commits** is a different mechanism: when supported and configured, special syntax in a commit message can instruct Jira to **post comments, track time, or transition issue status**.

*Illustrative* syntax examples:

```text
SHOP-214 #comment Added unit tests for shipping address.
SHOP-214 #time 30m #comment Completed input validation.
```

**Important notes:**

- Smart Commit commands only work when the integration/feature is supported and **the executing account has corresponding Jira permissions**. Commit creator identification may rely on email/account mapping; check current settings.
- `#comment` can post a comment on the Jira issue, readable by anyone with permission to view the issue or receive notifications. **Do not put secrets or personal data** in this text.
- `#time` requires time tracking enabled and appropriate permissions; an organization might disallow worklog entry via commits.
- `#transition` syntax, if used, must correspond to an actual workflow step and permissions; do not assume a `Done` name or identical transition commands across all projects.
- A commit containing an issue key **without a Smart Commit command** will not comment, log time, or transition Jira status simply because the key is present.

Teams can replace Smart Commits with **Jira Automation** based on branch/PR/merge events if integration and permissions permit. Design strict conditions to avoid prematurely closing issues when a PR is merely opened or merged into a non-release branch.

## 10. Troubleshooting When Jira Does Not Recognize Branches, Commits, or PRs

| Symptom | Possible Cause | Appropriate Check |
| --- | --- | --- |
| No **Development** area in Jira. | Missing Jira Software–Bitbucket integration, unsupported project/UI/role, or missing permissions. | Verify app connection and permissions with an admin; test an issue in an integrated project. |
| Branch created but missing in Jira. | Key missing/malformed, branch is local-only, wrong workspace/repository, sync incomplete. | Check branch name, `git branch -r`, remote URL, and integration scope. |
| Commit has key but Jira does not show it. | Not pushed to remote, commit in unconnected repo, wrong issue key, or system still updating. | Confirm commit hash on Bitbucket and issue key in message; check connection. |
| PR contains `SHOP-214` but Jira does not show it. | PR in unintegrated repo/fork, different Jira site, not synced, or key outside recognized fields. | Verify right source/destination repo, title, branch, issue URL, and Development. |
| Jira shows wrong issue. | Mistyped project/issue code, used key from another task, or mentioned multiple keys unclearly. | Cross-check issue directly in Jira; fix branch/PR title if appropriate, clarify primary key. |
| PR appears correctly but issue does not move to Done. | Development linking **does not automatically drive workflow**. | Check workflow, Smart Commits, Automation rules, and transition permissions. |
| Smart Commit does not create comment or worklog. | Wrong syntax, unmapped account or missing permissions, feature disabled. | Check exact syntax/feature toggle and Jira permissions; check integration logs/docs. |
| User sees issue but cannot open repo from Development. | Private repo or lacking Bitbucket access; the two systems have separate permissions. | Request role-appropriate access; do not make a private repository public to fix display errors. |
| After squash merge, commit/PR hash differs from original. | Squash creates a new commit; rebase/cherry-pick can rewrite hashes. | Locate PR, source commits, issue key message, and commit on target branch; do not conclude link is lost just from hash. |
| Multiple Jira sites share similar key patterns. | Connected/routed to another site or task shares same code on another site. | Check site URL `...atlassian.net`, connection settings, and target issue. |

### Safe Technical Verification Sequence

```bash
# Confirm you are in the right Bitbucket repository
git remote -v

# Confirm current local branch
git branch --show-current

# Fetch pushed branch info
git fetch origin
git branch -r

# Find commits in source branch containing key SHOP-214
git log origin/feature/SHOP-214-validate-shipping-address \
  --oneline --grep='SHOP-214'
```

The command `git log --grep` only searches strings in **commit messages at the specified ref**. If a commit does not appear, check branch name and push status; if it appears, you have only proven the key exists in **the Git history of the inspected remote**, not yet proven that Jira has synced it.

To inspect commits present on source but not yet on destination:

```bash
git log origin/develop..origin/feature/SHOP-214-validate-shipping-address --oneline
git diff --stat origin/develop...origin/feature/SHOP-214-validate-shipping-address
```

These commands are useful when a PR contains too many commits or targets the wrong destination branch. `git diff A...B` compares from the merge-base to `B` and does not mean the PR will definitely merge cleanly; you still need to check conflicts, reviews, and merge checks on Bitbucket.

## 11. Special Cases: Multiple Branches, Multiple PRs, and Release Changes

### One Issue with Multiple PRs

For example, `SHOP-214` requires backend and frontend changes across two repositories:

```text
orders-api:  feature/SHOP-214-shipping-validation
shop-web:    feature/SHOP-214-shipping-error-message
```

Each repository has its own PR and both reference `SHOP-214`. Jira helps observers see changes belonging to the same work item. During review, **each PR** must still be inspected, because one merged PR does not guarantee the other PR is complete.

### One PR Containing Multiple Issues

If a single change necessarily involves both `SHOP-214` and `SHOP-215`, the PR description should clearly state why the two items are combined, the scope, and testing criteria. If they are independent, split the PR for easier review and controlled release. Do not add unrelated issue keys just for "link completeness".

### Squash, Rebase, Cherry-Pick, and Backport

- **Squash merge** combines multiple commits into a single new commit; keep appropriate task descriptions/issue keys in the final message to aid future traceability.
- **Rebase** can generate new hashes despite similar work content. Match by PR, diff, and metadata rather than searching solely for old hashes.
- **Cherry-pick/backport** to a release branch creates a new commit for the same fix; note the issue key and target fix version clearly, and attach a separate release PR if required by workflow.
- **Branch deletion after merge** does not erase all links displayed in Jira; however, do not rely on the branch name as the **sole trace**. Commit messages and PRs with keys provide more durable traceability.

### Release Status vs. Jira Issue Status

A `SHOP-214` change merged into `develop` may **not yet be released** to end users. Jira workflows should distinguish (if needed by the organization) between "reviewed/merged", "deployed to test", and "released". Do not auto-close tasks just because any PR merged, unless that is a confirmed business rule.

## 12. Hands-on Exercise: Tracing `SHOP-214` from Jira to PR

**Scenario:** The team is building shipping address validation. Jira issue `SHOP-214` requires rejecting addresses missing a postal code. A sandbox Bitbucket repo is connected to Jira and has a `develop` branch. If no live integrated environment is available, use placeholder names to complete the exercise on paper; **do not create real resources outside your assigned scope**.

### Part A — Preparation

1. Open the Jira issue and record the **issue key**, acceptance criteria, and current status.
2. Check whether the **Development** area is present; if missing, note it as a condition to verify.
3. Identify the Bitbucket workspace/repository and the team's right base branch.
4. Choose the convention: `feature/SHOP-214-validate-shipping-address`.

### Part B — Creating Code and PR

1. Create a branch from the Jira issue or via Git as shown in sections 5–6.
2. Edit a relevant example/test file; commit with message `SHOP-214 test: reject missing postal code`.
3. Push the branch to Bitbucket and open a PR targeting the appropriate destination branch.
4. Set PR title `SHOP-214: Validate shipping address` and description containing issue link, scope, test results, and out-of-scope notes.
5. Check both PR endpoints, changed files, commits, reviewers, and Pipeline; no actual merge is needed to complete the exercise.

### Part C — Cross-Referencing Evidence

Complete the table:

| Inspection Point | Information to Record |
| --- | --- |
| Jira issue | Issue key, URL, acceptance criteria, workflow status. |
| Bitbucket branch | Branch name, repository, and base branch. |
| Git commit | Hash, commit message containing issue key, changed files. |
| Pull request | PR ID/link, source, destination, title, review status. |
| Jira Development | Which branch/commit/PR appeared; which are missing, and hypothesis why. |

Then answer:

1. If you only put `SHOP-214` in the branch name and omit the key from commit messages, what traceability drawback arises later?
2. Why might Jira fail to show data even after you pushed successfully?
3. Does a commit containing the key and appearing in Jira prove you are the issue's assignee?
4. Why does a Jira-linked PR still need reviewers, merge checks, and Pipelines?
5. If the PR merges into `develop`, can you conclude the feature is released?
6. How does a Smart Commit differ from a regular commit message containing an issue key?

**Answer hints:** (1) When branches are deleted/squashed/backported, fewer key traces remain on specific commits; (2) wrong site/repo, integration not enabled, missing permissions, key error, or pending sync; (3) no, Git metadata and work assignment permissions are separate; (4) Jira keys only create links; (5) no, deployment/release verification is needed; (6) Smart Commits contain special commands that can act on Jira when supported and authorized.

## 13. Team Checklist

- [ ] Jira issue key copied from **the right Jira site** and exact issue.
- [ ] Bitbucket workspace/repository is within the integration scope confirmed by an administrator.
- [ ] Branch name contains the exact key and is created from the right base branch.
- [ ] Commit message describes the change and includes the relevant issue key.
- [ ] PR title/description clearly states the primary issue, scope, testing approach, and destination branch.
- [ ] PR diff matches the task scope; no out-of-scope commits/files included.
- [ ] Jira **Development** displays branch/commit/PR as expected, or sync issues have been documented.
- [ ] Presence of an issue key is not confused with approval, merge, or Jira Done status.
- [ ] Review conditions, merge checks, and Bitbucket Pipelines verified independently.
- [ ] No sensitive data in branch name, commit message, PR title, description, or Smart Commits.
- [ ] Release/deployment status confirmed from the actual system, not inferred merely from PR merged.

## 14. Official Reference Documentation

- [Atlassian — Connect Bitbucket Cloud to Jira Software Cloud](https://support.atlassian.com/bitbucket-cloud/docs/connect-bitbucket-cloud-to-jira-software-cloud/): connecting the two platforms to track development activity.
- [Atlassian — View development information for an issue](https://support.atlassian.com/jira-software-cloud/docs/view-development-information-for-an-issue/): how to view branches, commits, and pull requests from Jira.
- [Atlassian — Create a branch from an issue](https://support.atlassian.com/jira-software-cloud/docs/create-a-branch-from-an-issue/): creating a branch within a Jira issue context.
- [Atlassian — Refer to Jira issues in your Git commits](https://support.atlassian.com/bitbucket-cloud/docs/refer-to-jira-issues-in-your-git-commits/): using issue keys in Git to support linking.
- [Atlassian — Use Smart Commits](https://support.atlassian.com/bitbucket-cloud/docs/use-smart-commits/): syntax and limitations when acting on issues from commit messages.
- [Atlassian — Create a pull request](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request/): creating PRs, checking source/destination branches, and reviewing changes.

## Summary

To link Jira with Bitbucket effectively, use the **exact issue key** in **branch names**, **commit messages**, and **PR titles**, ensure both systems are connected, and **verify the Development panel in Jira**. From there, the team can trace work from requirement to source code and review activity. However, **linking does not replace permissions, approvals, merge checks, Pipelines, or release processes**; Jira status changes only through user actions or separately configured automation. Combining clear work item keys, properly scoped diffs, and verifiable evidence makes collaboration and traceability far more reliable.
