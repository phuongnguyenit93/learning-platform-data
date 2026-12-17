# Enabling Smart Commits and Checking Identity Mapping

## 1. Lesson Objectives

In Bitbucket Cloud, development teams collaborate across Git repositories, branches, pull requests (PRs), code review, and Bitbucket Pipelines. These changes typically relate to a work item in **Jira Cloud**: for example, `API-142` is a request to fix an authentication bug. Linking code to Jira helps teammates trace implementation history; **Smart Commits** also allow updating certain Jira information directly from a **Git commit message**.

After this lesson in the **Jira and Collaboration** chapter, you will be able to:

- Distinguish **referencing an issue key** in a branch/commit/PR name from a **Smart Commit command** that actually updates Jira.
- Understand the prerequisites for linking a Bitbucket Cloud workspace with Jira Cloud and how to enable Smart Commits per repository.
- Configure and verify **identity email in Git commits**, Bitbucket account mapping, and **Jira users**.
- Use controlled syntax to add comments, log time, and transition Jira issue statuses.
- Identify required Jira permissions, workflow conditions, and time tracking requirements.
- Verify actual outcomes after pushing a commit; handle cases where the commit appears in Jira but the command does not execute.
- Evaluate the risk of spoofing commit author emails and protect team collaboration workflows.

> **Scope:** This lesson uses **Bitbucket Cloud + Jira Cloud**. Jira may display concepts as *issue*, *work item*, *project*, or *space* depending on the interface. Menu paths may also change; if so, look for **DVCS accounts** under **Integrations/Jira apps** in Jira. Examples use test issues and repositories and do not require modifying production workflows.

## 2. What Problem Do Smart Commits Solve?

Once Jira Cloud is linked to Bitbucket Cloud, putting an issue key in **branch names, commit messages, or PR titles** helps Jira link development activity to the corresponding work item. For example:

```text
Jira issue:       API-142
Git branch:       feature/API-142-validate-token
Commit message:   API-142 Add token validation tests
PR title:         API-142 Validate token expiration
```

This information can be viewed in the **Development** section of the Jira issue or via the Jira link in Bitbucket when the integration is active. However, merely mentioning `API-142` **only links the task**; it does not automatically create comments, log hours, or change status.

A **Smart Commit** is a commit message containing an **issue key + a supported command**:

```text
API-142 #comment Added expired token tests
API-142 #time 30m Write regression tests
API-142 #start-progress Start implementing change
```

When a commit is pushed to a repository connected and synced with Jira, the Smart Commits processor recognizes the issue key, identifies the actor from commit metadata, checks Jira permissions, and attempts to execute the action. **A successful commit in Bitbucket does not guarantee Smart Commit success in Jira.**

| Component | Role | Automatically Changes Issue State? |
| --- | --- | --- |
| Issue key in branch, e.g., `feature/API-142` | Associates branch with Jira work | No. |
| Issue key in commit, e.g., `API-142 Update tests` | Links commit to issue | No. |
| Issue key in PR title | Links PR to issue | Does not trigger Smart Commits. |
| `#comment` command in Git commit message | Attempts to post comment on issue | Yes, if connection, email, and permissions match. |
| `#time` command in Git commit message | Attempts to log work time | Yes, if time tracking is enabled and user has log work permission. |
| Transition command, e.g., `#start-progress` | Attempts to run transition with matching name | Yes, if workflow allows and actor has permission. |
| Bitbucket merge checks/Pipelines | Quality control and CI/merge status | Not a Smart Commits mechanism. |

## 3. Conditions for Smart Commits to Work

Before proceeding, confirm all **four layers**:

1. **App connection:** The Bitbucket Cloud workspace containing the repository is connected to the right Jira Cloud site and synced by Jira via **DVCS accounts**.
2. **Feature enabled:** The target repository has **Smart Commits** checked. The default setting for new repositories does not replace verifying existing repos.
3. **Unique identity:** The email recorded in the Git commit metadata matches **exactly one Jira user**. The pusher's email is not necessarily the same as the commit creator's email.
4. **Jira permissions and workflow:** The mapped user has permission to perform the action on the issue, e.g., comment, log work, or transition; workflow/required conditions must still allow it.

```text
Git commit message
   "API-142 #comment Added unit tests"
                 |
                 v
Push commit to Bitbucket Cloud
                 |
                 v
Workspace connected to Jira Cloud + repository synced?
                 |
                 v
Smart Commits enabled for repository?
                 |
                 v
Email in commit metadata -> exactly 1 Jira account?
                 |
                 v
Jira account has issue permissions and valid workflow?
                 |
          +------+------+
          |             |
         Yes            No
          |             |
   Jira action      Command fails
    executed       (Git commit may still exist)
```

**Important distinction:** Bitbucket **Email aliases** help the service associate commits with your Bitbucket account. Smart Commits uses **the email in the commit to look up a Jira user**. The two are related, but **not equivalent**: a verified email alias in Bitbucket does not prove Jira will recognize the user and grant corresponding permissions.

## 4. Connecting Jira Cloud to Bitbucket Cloud

If the workspace and Jira are already connected, **there is no need to recreate the connection**; skip to section 5 and inspect the repository. If not connected, set it up alongside an authorized administrator.

### 4.1. Verify Admin Permissions and Connection Scope

- Have Bitbucket workspace management rights or appropriate permissions to configure integrations.
- Have Jira admin permissions or assistance from a Jira admin to authorize/complete the connection request.
- Know the exact **Jira Cloud site**, **Bitbucket workspace**, and repositories to link. Organizations may have multiple Jira sites concurrently.
- Have an app access approval plan; only approve the connection after reviewing the permissions requested by Jira/Bitbucket.

**Do not use unauthorized accounts to link production workspaces.** The integration grants Jira access to development info and can affect multiple repositories, not just one PR.

### 4.2. Connecting from Bitbucket Cloud

Per Atlassian guidance:

1. Log in to Bitbucket Cloud and select the **workspace** to connect.
2. Open **Settings (gear icon) → Workspace settings**.
3. Under **Atlassian integrations**, select **Jira**.
4. Choose the **Jira Cloud instance/site** to use and click **Connect**.
5. Review permission requests, select **Grant access** for Jira to access the Bitbucket workspace.
6. Continue with **Grant access** in the reverse direction when prompted.
7. During setup, verify options for **automatically sync repositories** and **enable Smart Commits**; these are often pre-selected.
8. Confirm completion; switch to Jira to verify the connection and individual repositories.

If the connection was initiated from **Jira**, you may need to open Bitbucket and complete Grant access on both sides. When Jira requires admin approval for a pending connection, ask a Jira admin to handle it rather than creating duplicate connections.

### 4.3. Verifying DVCS Accounts

In Jira Cloud with admin rights:

1. Open **Jira settings → Jira apps → DVCS accounts**; in some UIs this is located under **Settings → Products → Integrations → DVCS accounts**.
2. Inspect the list of linked Bitbucket workspaces/accounts.
3. Open the repository list; confirm the expected repo appears, e.g., `api-service`.
4. Check sync status. If a newly created repository is not visible yet, use **Refresh repositories** if supported by the UI and re-check connection permissions.

**A successful link** is only the baseline prerequisite. Seeing the repo in DVCS accounts does not itself prove Smart Commits are enabled or commit emails map cleanly.

## 5. Enabling Smart Commits for the Right Repository

### 5.1. Enable or Disable per Repository

1. Log in to Jira Cloud with an admin account.
2. Open **Jira settings → Jira apps → DVCS accounts** (or **Products/Integrations** path in other UIs).
3. Find the connected Bitbucket workspace/account.
4. In the repository list, locate the repository to configure.
5. Check **Smart Commits** on **that repository's row** to enable; uncheck to disable following approval workflows.
6. Verify the saved state and record which repositories have it enabled.

**Note:** Administrators can toggle **each repository individually**. When `api-service` works but `web-client` does not, do not immediately blame the Jira account: inspect the Smart Commits flag for each repo.

### 5.2. Default for New Repositories

In **DVCS accounts**, open the **More actions (•••)** menu for the account/workspace and choose **Default repository settings** or **Configure default repository settings**. Enable **Enable Smart Commits for all repositories** / **Enable Smart Commits on new repositories**, depending on the UI label.

Per Atlassian, **newly** added repositories in a linked Bitbucket workspace typically have Smart Commits enabled by default unless changed by an administrator. **Changing the default setting only applies to repositories added afterward**; for previously synced repos, check and update the **Smart Commits** column individually.

| Configuration Location | Impact | What to Verify |
| --- | --- | --- |
| **DVCS accounts → Default repository settings** | Default for repos newly added after the change | Do not assume existing repos inherit the new toggle automatically. |
| **DVCS accounts → Smart Commits column per repo** | Enables or disables for one specific repository | Pick the right workspace and repository; do not edit a production repo by mistake. |
| **Bitbucket Workspace settings → Jira** | Connects the two applications | Connection does not substitute for user mapping and Jira permissions. |

## 6. Checking Identity Mapping: The Most Important Step

### 6.1. What Identity Does Git Record in a Commit?

A Git commit contains **author**, **committer**, and associated email metadata; these fields can differ from the person executing `git push`. When Git creates a normal commit, `user.name` and `user.email` in Git config govern the recorded identity.

Jira Smart Commits require the commit/committer email used for command processing to match **exactly one Jira user**. Having matching display names or the same username across Bitbucket/Jira **is not enough**. If two Jira accounts share the same email, Jira cannot map uniquely; if the email does not exist in Jira, the command is also skipped.

Example:

| Component | Illustrative Value | Conclusion |
| --- | --- | --- |
| Email on An's Jira account | `an@company.example` | Expected Jira identity |
| `git config user.email` in repository | `an@company.example` | Suitable for creating new commits |
| Email recorded in commit | `an@company.example` | Can map if Jira has only one user with that email |
| Person pushing commit to Bitbucket | `build-bot` or someone else | Does **not** alter identity inside the commit |
| Email alias in Bitbucket | `an.dev@company.example` | Helps map commit to Bitbucket, does not automatically let Jira match another email |

### 6.2. Inspecting Local Git Configuration

Inside your clone of the assigned repository:

```bash
# Effective values in the current repository:
git config user.name
git config user.email

# Check config source: local/global/system (read-only):
git config --show-origin --get user.email

# To check the default global value:
git config --global --get user.email
```

**Do not blindly change global config** across your entire machine if you work with multiple organizations. If changes are needed, set the **authorized Jira account** email only for the relevant repository:

```bash
# Run inside this repository; replace with your actual Jira email:
git config --local user.name "An Nguyen"
git config --local user.email "an@company.example"

# Confirm:
git config --local --get user.email
```

This modifies **configuration for future commits** and does not alter metadata on already created commits. If an already created commit has the wrong email, handle it per team Git workflow; rewriting pushed commit history changes hashes, causes conflicts, and disrupts PRs. **Do not force-push to shared branches** just to test Smart Commits.

### 6.3. Inspecting the Actual Commit's Email

```bash
# View both author and committer of the latest commit:
git log -1 --format=fuller

# Print name/email specifically for easy comparison:
git log -1 --format='author: %an <%ae>%ncommitter: %cn <%ce>'

# If the commit to inspect is not HEAD, replace COMMIT_HASH with the real hash:
git show -s --format=fuller COMMIT_HASH
```

When investigating, inspect the **actual metadata of the pushed commit**, not just current `git config user.email`. A commit might have been created on another machine, created by a CI bot, cherry-picked, rebased, or carry different author/committer fields. If those two emails differ, consult Jira error messages and connection mapping docs; do not guess identity solely from the Bitbucket logged-in account.

### 6.4. Checking Jira Account and Issue Permissions

Confirm with the Jira admin that:

1. There is **exactly one Jira user** matching the email in the commit.
2. That user is active and has access to the project/space containing the issue.
3. The user holds **Browse Projects/view issue** permission, plus the permission matching the command: **Add Comments** for `#comment`, **Work On Issues/Log Work** for `#time`, **Transition Issues** for status transitions.
4. The issue key is right, the issue exists, and the workflow allows the transition from its **current status**.
5. For `#time`, **Time tracking** is enabled and worklog conditions are met.

Bitbucket displaying a commit under a user's name does not prove that user has Jira permission to comment or transition issues. Adding an email alias in Bitbucket can fix Bitbucket author attribution, but does not grant Jira permissions.

## 7. Smart Commits Syntax and Practical Examples

General syntax per Atlassian:

```text
<optional text> ISSUE-KEY <optional text> #COMMAND <optional arguments>
```

For example, issue key `API-142`: consists of **at least two uppercase letters**, a hyphen, and numbers. Smart Commits supports Jira's standard issue key format; wrong casing or non-standard ID formats can prevent commands from running. **Each Smart Commit command must stay on a single line**; multiple commands can be combined on the same line using supported syntax, though keeping them cleanly separated while learning helps avoid ambiguity.

### 7.1. `#comment` — Adding a Comment in Jira

```text
API-142 #comment Added unit tests for expired token.
```

When processed successfully, Jira adds a comment on issue `API-142` with the text following `#comment`. A mapped user with comment permission on the issue is required. Because this **writes data** to Jira, test only on authorized practice issues.

Example commit command:

```bash
# Assuming code edits are made and checked files are staged:
git commit -m "API-142 #comment Added unit tests for expired token."
```

`git commit` creates a **local** commit; Smart Commits are processed once the commit appears in the connected and synced repository. If no changes are staged, Git may report nothing to commit; do not create empty commits in production repositories just to test the feature.

### 7.2. `#time` — Logging Work Time

```text
API-142 #time 30m Write regression tests
API-142 #time 1h 15m Fix bug and verify access permissions
```

Units per docs: `w` (weeks), `d` (days), `h` (hours), `m` (minutes); decimals may be used. Text after the duration is placed into the worklog description. You do not need to add `#comment` just to record a worklog note for `#time`.

Success requires Jira **Time tracking** enabled, the mapped user holding Log Work permission, and the issue allowing work logging. Do not use `#time` on unassigned work or to log fabricated hours.

### 7.3. Transitioning Workflow Status

Rather than a fixed `#transition Done` command, Smart Commits uses **the workflow transition name** prefixed with `#`. For example, if a workflow has transitions "Start Progress" or "Close":

```text
API-142 #start-progress
API-142 #close #comment Implemented and verified
```

**How to determine valid names:**

1. Open the Jira issue; check its current status.
2. Open **View workflow** or the list of available transitions.
3. Choose a transition name **currently available from the current status**.
4. Format the command to match the transition name; when a name contains spaces and needs disambiguation, replace spaces with hyphens, e.g., `#start-progress`.

Notes:

- With two transitions starting with "Start" (e.g., Start Progress and Start Review), `#start` can be ambiguous: use the full name `#start-progress` or `#start-review`.
- If the workflow requires filling **additional mandatory fields**, Smart Commits may **fail silently** because it cannot supply those fields.
- If a transition requires a **comment**, Atlassian documentation notes **not to attach `#comment`** to the transition command in that case.
- `#resolve` can trigger an appropriate transition, yet **Resolution values cannot be set** directly via Smart Commits.
- The mapped user must hold permission to transition issues in the workflow; issues may also enforce additional conditions/validators.

### 7.4. Common Misconceptions to Avoid

| Message | Expected Outcome |
| --- | --- |
| `API-142 Add token tests` | Links commit to issue, does **not** create a comment. |
| `API-142 #comment Ran unit tests` | Attempts to create a Jira comment. |
| `API-142 #time 30m Token check` | Attempts to log 30m worklog, does not run tests. |
| `API-142 #start-progress` | Attempts to execute the matching workflow transition. |
| PR title `API-142 Fix token validation` | Links PR to Jira, does not process `#comment` or `#time`. |
| `API-142 #transition Done` | **Not** documented transition syntax; must use actual transition name. |

## 8. Safely Testing Mapping and Smart Commits

**Illustrative context:** Bitbucket workspace `nhom-san-pham` has private repository `api-service-lab` connected to the team's Jira Cloud site. Jira has test issue `API-142`. You are allowed to add comments to this issue, whereas status transitions and time logging require separate approval.

### Step 1 — Confirm with Jira Admin

Record:

- Jira Cloud site and permitted test issue key.
- Repository appears in **DVCS accounts** and the repo's **Smart Commits** checkbox is enabled.
- Jira account mapped from commit email holds **Add Comments**.
- If testing `#time` or transitions, also confirm Time tracking, permissions, and allowed transitions.

### Step 2 — Verify Metadata Before Committing

```bash
# Inside the cloned test repository:
git status
git config user.name
git config user.email
git log -1 --format='author: %an <%ae>%ncommitter: %cn <%ce>'
```

If the email is incorrect, update `git config --local user.email` per section 6 and **verify the Jira email with an administrator**. Do not alter someone else's email or impersonate a more privileged user.

### Step 3 — Make a Valid Change on a Test Branch

Create a small team-approved edit (e.g., adding a test or doc update), then:

```bash
# Example branch for an assigned issue:
git switch -c docs/API-142-smart-commit-test
git status
git diff

# Stage only the test file you actually modified:
git add docs/smart-commits.md
git commit -m "API-142 #comment Verified Smart Commits connection on test branch."

# Inspect metadata of the newly created commit:
git log -1 --format=fuller

# Push only if granted Write and permitted by branch restrictions:
git push -u origin docs/API-142-smart-commit-test
```

The example assumes `docs/smart-commits.md` already exists or was created **inside the test repository** as an approved edit. If that file does not exist or is not assigned, pick a team-approved file; do not stage or commit out-of-scope code. Pushing uploads the commit to Bitbucket; it **does not** mean the Jira comment was already posted.

### Step 4 — Verify Results in Jira and Bitbucket

1. Open the commit in Bitbucket; verify the message contains `API-142` and `#comment`.
2. Open Jira issue `API-142`; check for the commit under **Development** after sync.
3. Inspect the issue's **Comments/Activity**: does the comment have the right text and author?
4. If the commit appears in Development without a comment, focus investigation on **email metadata, Jira permissions, syntax, and Smart Commits enabled**.
5. If neither commit nor comment appears in Jira, check **DVCS connection and repository sync** first.
6. Check any Smart Commits error emails from Jira; do not expose sensitive data in support tickets.

**Expected result:** A Git commit linked to the issue and a comment created by **the right authorized Jira user**. Seeing only the linked commit means you have not completed verifying Smart Commits.

### Step 5 — Wrap Up Practice

There is no need to merge the test branch into `main`. If the team wants to keep the commit and create a PR for review, follow the normal PR/merge checks workflow. If cleaning up the test branch/doc, do so only once authorized. Smart Commits may have created comments or worklogs in Jira; **deleting the branch or amending commits afterward does not undo Jira actions**.

## 9. Layered Troubleshooting

| Symptom | Layer to Inspect | Resolution |
| --- | --- | --- |
| Repository missing from Jira **DVCS accounts** | Workspace–Jira connection, app permissions, sync | Confirm right Jira site and workspace, complete Grant access, use Refresh repositories if needed. |
| Commit missing from Jira Development panel | Missing key, repo unsynced, connection error | Check valid issue key in commit/branch/PR, repository sync, and right site connection. |
| Commit appears in issue but `#comment` creates no comment | Smart Commits disabled, email mismatch, lacking permission, or bad syntax | Check repo Smart Commits flag, commit metadata, Jira user, and Add Comments permission. |
| **User not found by email** error | Commit email matches no Jira user or multiple users | Compare `git log -1 --format=fuller` with Jira emails; ask admin to fix unique mapping. |
| Bitbucket shows **Author not mapped to Bitbucket users** | Commit email doesn't match verified Bitbucket email/alias | Update Git email/alias per policy; still verify Jira mapping separately. |
| Pusher uses right account but Smart Commit runs as someone else or fails | Author/committer metadata differs from pusher | Check email inside actual commit; do not infer Jira permissions from pusher identity. |
| `#time` does not log work | Time tracking off, lacking Log Work, wrong time units | Check time tracking config, Jira permissions, and `w/d/h/m` syntax. |
| `#start` or `#close` does not transition issue | Wrong transition name, disallowed from current status, missing Transition Issues | Open View workflow, use exact transition name, verify permissions/conditions. |
| Transition fails silently without changing status | Validator or required fields cannot be filled by Smart Commit | Ask Jira admin to check workflow and UI-required fields. |
| New repos work, old repos don't | Default setting only applies to new repos, old repo flag still off | Enable Smart Commits individually on old repo rows in DVCS accounts. |
| Same commit appears across forks but command runs only once | DVCS Connector processes Smart Commit **first time commit is seen** | Do not fork/push repeatedly expecting re-execution; check processing history. |
| Valid Git commit but command failed | Git and Jira are two independent steps | Check Jira error email, logs/support info, and each prerequisite instead of force-pushing. |

**Recommended diagnostic order:** (1) repo visible in DVCS accounts → (2) commit linked to issue → (3) repo has Smart Commits enabled → (4) commit email matches exactly one Jira user → (5) user holds action permissions → (6) syntax and workflow are valid. This avoids rewriting Git history or over-provisioning Jira permissions before knowing the root cause.

## 10. Security and Operations When Using Smart Commits

### 10.1. Risk of Email Spoofing in Git Metadata

Git lets commit creators set author/committer metadata, and the person running `git push` can differ from the person recorded in the commit. Atlassian warns that relying solely on this email allows a commit to be attributed to a Jira user with higher privileges than the actual pusher, creating a **Jira privilege escalation risk** when Smart Commits execute commands.

Controls to consider per organizational policy:

- Enable Smart Commits only on repositories that need it and have undergone risk assessment.
- Strictly control Write permissions, branch restrictions, and code review workflows for code/commits eligible for sync.
- Verify commit email alignment with contributor identities, especially on repositories with many contributors.
- Never use an administrator's email or privileged service account email as a shared team default.
- Review Jira audit trails when a Smart Commit causes unexpected status transitions.
- If spoofing risks are unacceptable, administrators can **disable Smart Commits** and require Jira updates via the UI or more tightly controlled automation workflows.

**Do not treat Smart Commits as cryptographic identity verification.** Commit content and email metadata do not replace Jira authentication, authorization, or auditing.

### 10.2. Maintain Git and PR Discipline

- Put issue keys in branches/commits/PR titles to aid traceability.
- Use Smart Commits only on authorized issues; review carefully before pushing since commands can update Jira immediately upon sync.
- Keep tokens, passwords, SSH keys, personal data, and CI secrets out of commit messages and comments.
- Do not use `#time` to log hours on someone else's behalf or `#close` to close issues before acceptance criteria are met.
- Bitbucket Pipelines, merge checks, webhooks, and runners have independent permission controls; a Smart Commit **does not** substitute for testing, approvals, or merge conditions.

## 11. Case Studies

**Case A — Link present, no action taken.**

Commit message is `API-142 #comment Checked API`. The Jira Development panel displays the commit, but no comment exists. The pusher's Jira account holds Add Comments, yet `git show -s --format=fuller` shows committer email `ci-bot@company.example`.

**Analysis:** Jira resolves identity from commit metadata, **not just the pusher's account**. Check whether `ci-bot@company.example` maps **uniquely** to one Jira user and whether that user has permissions; also check Smart Commits enabled, syntax, and error emails. Do not hastily grant Admin rights to the pusher.

**Case B — New repo works, old repo does not.**

Two repositories belong to the same workspace and link to Jira. "Enable Smart Commits for all repositories" was checked, yet only the newly created repo works.

**Analysis:** That setting acts as **a default for newly added repositories**; older repos must be enabled individually in the DVCS accounts table.

**Case C — Transition rejected.**

Message is `API-142 #finish`. The Jira issue is in `To Do` and the workflow only permits `Start Progress` from that status.

**Analysis:** `#finish` is invalid from the current status. Inspect the workflow and use a permitted transition, such as `#start-progress` if accurately named. Also check Jira permissions and validators; do not bypass workflow rules with fake naming.

**Case D — Duplicate email on Jira.**

Two Jira accounts share the commit email. The Smart Commit fails even though push and commit linking succeed.

**Analysis:** Smart Commits requires an email matching **a single unique user**. A Jira admin must resolve the duplicate, rather than changing `git config user.email` to a fake address to bypass controls.

### Self-Check Questions

1. Does simply putting `API-142` in a commit message automatically post a Jira comment?
2. On which Jira Cloud page are Smart Commits enabled? Does the default flag affect new or existing repositories?
3. What is the mapping requirement between Git commit email and Jira user?
4. Why can the pusher and the Jira user executing a Smart Commit action differ?
5. When should `#comment`, `#time`, and `#start-progress` be used?
6. Why should `#transition Done` not be assumed as a default command?
7. A commit appears in Development but does not transition the issue: what should you check first?
8. What security risks arise because Git allows arbitrary commit metadata emails?

## 12. Completion Checklist

- [ ] I can distinguish **linking a Jira issue by key** from a **Smart Commit containing commands**.
- [ ] I verified the right Bitbucket workspace, Jira Cloud site, and repository in DVCS accounts.
- [ ] I know how to enable Smart Commits **per repository** and understand default settings affect only new repos.
- [ ] I can inspect `git config user.email` and actual commit author/committer metadata.
- [ ] I understand commit emails must match **exactly one Jira user**; Bitbucket email aliases do not substitute for this check.
- [ ] I identified required Jira permissions for comments, worklogs, and transitions.
- [ ] I know `#comment`, `#time` syntax, and how to look up valid transition names in workflows.
- [ ] I know to verify both the **Development panel** and **Comments/Work Log/Status** to confirm outcomes.
- [ ] I can troubleshoot user-not-found-by-email errors, missing permissions, bad syntax, sync gaps, or invalid workflows.
- [ ] I understand Git metadata spoofing risks, avoid privileged emails, and never alter production to test.

When properly configured, Smart Commits bridge Git history, pull requests, and Jira activity, reducing manual updates. However, **accurate identity mapping, least-privilege permissions, and result verification** are essential so this feature supports collaboration without weakening code review, merge checks, or Bitbucket Pipelines.

## Official Reference Documentation

- [Connect Bitbucket Cloud to Jira Cloud — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/connect-bitbucket-cloud-to-jira-software-cloud/)
- [Enable Smart Commits — Atlassian Support](https://support.atlassian.com/jira-cloud-administration/docs/enable-smart-commits/)
- [Use Smart Commits — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-smart-commits/)
- [Process work items with Smart Commits — Atlassian Support](https://support.atlassian.com/jira-software-cloud/docs/process-issues-with-smart-commits/)
- [DVCS Smart Commits are not working due to User not found by email — Atlassian Support](https://support.atlassian.com/jira/kb/dvcs-smart-commits-are-not-working-due-to-user-not-found-by-email/)
- [Set email aliases — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-email-aliases/)
- [Use Jira Cloud with Bitbucket — Atlassian Support](https://support.atlassian.com/jira-software-cloud/docs/use-jira-cloud-with-bitbucket/)
