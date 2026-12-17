# Distinguishing Suggested Reviewers from Mandatory Merge Conditions

## 1. Lesson Objectives

In Bitbucket Cloud, a pull request (PR) is where teams discuss, review, and integrate code changes. When a PR is created, Bitbucket can **automatically add reviewers** via Default reviewers settings or a CODEOWNERS file. However, someone appearing in the reviewer list does not mean they are required to approve; and a reviewer clicking Approve does not automatically mean the PR is eligible to merge.

This lesson belongs to the **Code Review** chapter in the Bitbucket collaboration module. After completing it, you will be able to:

- Distinguish **Default reviewers**, **Code owners**, manually assigned reviewers, and reviewer **approvals**.
- Understand how Bitbucket automatically suggests reviewers by repository, project, or file path.
- Identify which conditions are merely advisory and which can be configured to block merges.
- Distinguish **merge checks** from **branch permissions**, Write permission, and merge permission.
- Configure approval counts, approvals from default reviewers, Changes requested status, PR tasks, and builds.
- Verify enforcement by Bitbucket plan, especially blocking merges with unresolved merge checks on Premium.
- Design a sensible review workflow without confusing the invite list with mandatory approval policies.

> **Scope:** Content applies to **Bitbucket Cloud**. UI item names may change across updates. Bitbucket Data Center uses different models and setting names; do not apply this guide verbatim to Data Center.

## 2. Three Concepts to Keep Separate

### 2.1. Suggested or Automatically Added Reviewers

A **Reviewer** is a team member asked to examine a PR. Bitbucket can automatically populate the **Reviewers** field when a PR is created, or the author can select people manually. Auto-adding people routes PRs to the right experts; it **does not by itself create a mandatory approval requirement**.

Common suggestion sources:

- **Repository-level Default reviewers:** Users configured to be added automatically to PRs in that repository.
- **Project-level Default reviewers:** Users added to PRs across repositories in a project, unless repository settings define an override.
- **Code owners:** People or groups responsible for specific file paths; Bitbucket adds matching reviewers based on changed files.
- **Author-selected reviewers:** The PR creator can add members relevant to the scope of changes.

### 2.2. Approval Is a Reviewer's Decision

After inspecting the diff and discussing, a reviewer can click **Approve** to record that they reviewed and accepted the changes at that point. This status appears in the reviewer list and can be evaluated by merge checks.

Approval does not automatically mean:

- The approver has permission to merge into the target branch.
- Every other reviewer agrees.
- Builds/Pipelines passed.
- PR tasks are complete.
- The PR has no Changes requested or other unmet conditions.

### 2.3. Merge Checks Are Pre-Merge Conditions

**Merge checks** are conditions configured on a branch or branch pattern to recommend or require that a PR meets criteria before merging. Examples: minimum two approvals, approval from a default reviewer, no Changes requested, no unresolved PR tasks, or successful builds on the latest commit.

In Bitbucket Cloud, standard merge checks may only display a **warning** if the workspace lacks Premium or has enforcement disabled. To **block merges while checks remain unmet**, you need a supporting plan and must enable **Prevent a merge with unresolved merge checks**.

### 2.4. Quick Distinction Table

| Component | Role | Does it by itself force merge to wait for approval? |
| --- | --- | --- |
| Default reviewers | Automatically adds people to the PR's reviewer list | **No.** Naming people does not create a merge check. |
| Code owners | Suggests owners for modified files | **No.** Being added by ownership does not turn into mandatory approval. |
| Manual reviewer | Author asks someone to take a look | **No.** Enforcing approval requires a matching merge check. |
| Approval | Reviewer records acceptance of the PR | **Not necessarily.** Must check required count and approval types. |
| Branch permissions | Controls who may push or merge to a branch | **Can restrict who merges**, but does not replace quality gates like builds/approvals. |
| Merge checks | Checks approvals, builds, tasks, Changes requested, and other criteria | **Yes**, if configured and enforcement is genuinely enabled. |

**Rule of thumb:** "Who needs to look?" and "What must the PR satisfy before merging?" are two distinct configuration questions.

## 3. How Bitbucket Suggests Reviewers

### 3.1. Repository-Level Default Reviewers

Repository admins can add a list of users automatically included whenever a PR is opened in the repository. This works well when a small group always needs visibility into every change, such as service maintainers or operations teams.

Typical path:

1. Open the repository in Bitbucket Cloud.
2. Select **More actions (…) → Settings**.
3. Under **Pull requests**, open **Default reviewers**.
4. Select **Add reviewers**, search workspace members with repository access, and add them to the list.
5. Open a new PR to confirm configured people appear in the Reviewers field.

Default reviewers need repository access. Being added as a reviewer does not grant Write or merge permissions.

### 3.2. Project-Level Default Reviewers

A project can define default reviewers for repositories within the project. When PRs are opened in project repositories, Bitbucket automatically adds those users, **unless repository settings define a separate override**.

Typical path:

1. Open the project in the workspace.
2. Select **More actions (…) → Settings**.
3. Open **Default reviewers** under Pull Requests.
4. Select **Add reviewers** and add appropriate workspace members.

Project-level default reviewers must be members of the workspace containing the project and should have at least **Read project** access. If expected reviewers do not appear on a PR, check both project configuration and whether the repository overrides that list.

### 3.3. Code Owners: File-Path-Based Suggestions

**Code owners** fit codebases where different areas have distinct owners—for example, backend owns `src/api/`, security owns `src/security/`, and platform owns `infra/`.

Bitbucket Cloud reads **`.bitbucket/CODEOWNERS`** from the PR's **destination branch**. When creating a PR, Bitbucket matches changed file paths against rules in that file and adds the matching people/groups to the reviewer list. Even if the source branch carries a different CODEOWNERS version, the destination branch's version remains the active source for that PR.

Minimal example:

```text
# .bitbucket/CODEOWNERS
# All files default to the backend group
* @my-workspace/backend

# Changes in the security directory need the security group
/src/security/* @my-workspace/security

# Pipeline files need CI owners
/bitbucket-pipelines.yml @my-workspace/platform
```

In Bitbucket Cloud CODEOWNERS syntax:

- Emails can be written directly.
- Usernames are prefixed with `@`.
- Groups use `@workspace-slug/group-slug`.
- The last matching rule takes precedence over earlier ones.
- Group strategies like `all`, `random`, or `least_busy` can be chosen per supported syntax.

Example:

```text
# Select all members of the frontend group
*.js @my-workspace/frontenders:all

# Select up to 2 least-busy reviewers from the backend group
*.py @my-workspace/backenders:least_busy(2)
```

Default reviewers and Code owners are **additive**: reviewers from both sources can be added to the same PR. If the same person matches multiple rules, Bitbucket applies its reviewer-selection logic; verify the actual list on the PR.

**Code owners remains a review suggestion/routing mechanism.** To make a reviewer group's approval a merge requirement, configure the right merge check—such as **Minimum number of approvals from default reviewers**—and verify those reviewers count as default reviewers under repository settings.

### 3.4. Suggested Reviewers Can Be Edited

The auto-populated reviewer list is a starting point on the PR. Authors can inspect, add, or remove people per team workflow; Bitbucket also provides quick actions to re-add removed Default reviewers or Code owners. Consequently, if policy requires a specialist team to approve, **never rely solely on auto-adding them**. Configure merge checks and enforcement.

## 4. Approvals and Review Status

On a PR, reviewers read the Description, diff, comments, and builds, then record their outcome:

| Status / action | Meaning | Possible merge impact |
| --- | --- | --- |
| **Approve** | Reviewer accepted the changes | Counts toward approval count if eligible under merge checks. |
| **Changes requested** | Reviewer asks the author to revise before approving | The **No changes are requested** merge check may report unmet. |
| **Comment** | Reviewer discusses or asks questions | Does not automatically equal approval or Changes requested. |
| **Unresolved task** | Tracks a concrete action item in the PR | The **No unresolved pull request tasks** merge check may require completion. |
| **Resolve thread/task** | Marks discussion or work item handled | Confirm the underlying issue was actually solved; closing a thread does not prove code is correct. |

### 4.1. Limitations of Approvals

Someone can be a reviewer without approving. A PR can have one approval yet still fall short of the minimum count. A PR author can click Approve on their own PR in the UI, but the author's own approval **is excluded** from required approval counts in merge checks.

If the source branch changes after review, an earlier approval may no longer reflect the current diff. On Bitbucket Premium, you can configure **Reset approvals when the source branch is modified** to require re-approval on updates, alongside an option to keep approvals if the diff did not change. Choose based on team risk tolerance.

### 4.2. Reviewers Do Not Automatically Have Merge Permission

A reviewer with Read access can read and comment, yet may lack permission to merge the PR. Who can merge depends on **repository permissions**, **branch permissions**, and **Merge access via pull requests** on the target branch. Likewise, having merge permission does not mean a user's PR meets approval and build checks.

## 5. Merge Checks: Configurable Pre-Merge Conditions

Merge checks are configured per branch or branch pattern alongside branch permissions. Common built-in checks include:

| Merge check | Condition checked | Example purpose |
| --- | --- | --- |
| **Minimum number of approvals** | Whether enough eligible approvals exist | PR needs at least 2 approvals. |
| **Minimum number of approvals from default reviewers** | Whether enough default reviewers approved | Needs a maintainer or default reviewer sign-off. |
| **No changes are requested** | Whether any reviewer has Changes requested status | Do not merge while requested edits remain per check. |
| **No unresolved pull request tasks** | Whether any PR tasks remain open | Forces completion of reviewer-created tasks. |
| **Minimum number of successful builds for the last commit with no failed builds and no in progress builds** | Whether the latest commit has enough green builds with none failing or running | Requires green CI specifically on the latest commit. |
| **Maximum number of commits behind destination branch** | Whether the source branch lagged too far behind destination | Requires updating base before merging. |
| **Reset requested changes when the source branch is modified** | Whether Changes requested clears when source branch updates | Avoids stale review states no longer matching code. |
| **Allow automatic merge when builds pass** | Allows queueing a merge once other checks pass and builds finish | Reduces waiting on CI, still contingent on build results. |

Several extra options exist only on **Bitbucket Premium**, including:

- **Prevent a merge with unresolved merge checks:** blocks merges when any merge check is unmet.
- **Reset approvals when the source branch is modified:** clears old approvals on source edits to require re-review.
- **Keep approvals if there is no change to the diff:** preserves approvals when source updates do not alter the effective diff.

### 5.1. Warnings and Enforcement Differ

This is the most important takeaway of this lesson:

| Configuration | Merger experience |
| --- | --- |
| Merge check configured, **enforcement off** | Bitbucket warns about unmet conditions; users with merge permission can still proceed. |
| **Premium** plan with **Prevent a merge with unresolved merge checks** enabled | Users cannot merge while checks fail; Bitbucket displays a checklist of items to fix. |
| Branch permissions deny the user merge access | That user cannot merge even if all merge checks pass; an authorized user must merge. |

Never say "merge check is enabled" as a synonym for "merging is blocked." Always verify workspace plan, enforcement setting, and actual merge permissions.

### 5.2. Default Reviewer Approvals Are Not Automatic CODEOWNERS Enforcement

To require default reviewer approval, configure **Minimum number of approvals from default reviewers** with the desired count. That setting is an independent merge check and does not arise merely from listing people in Default reviewers or CODEOWNERS.

With CODEOWNERS, Bitbucket adds reviewers by modified files; documentation describes them as suggested reviewers. Never assume every code owner is required to approve solely by appearing in CODEOWNERS. If policy requires mandatory approval, design default reviewers/merge checks accordingly and test on a real PR before rolling out.

## 6. Configuring a Controllable Review Workflow

### 6.1. Configuring Default Reviewers

**Repository-level:**

1. Open repository → **More actions (…) → Settings**.
2. Select **Default reviewers** under Pull Requests.
3. Add maintainers or general repository reviewers.
4. Open a new PR to confirm they appear in the reviewer list.

**Project-level:**

1. Open project → **More actions (…) → Settings**.
2. Select **Default reviewers**.
3. Add shared reviewers for repositories in the project.
4. Check whether individual repositories define overrides.

### 6.2. Configuring CODEOWNERS

1. Create `.bitbucket/CODEOWNERS` at the repository root.
2. Define path patterns and accountable people/groups.
3. Commit the file to the **destination branch** that PRs target.
4. Open a new PR touching matching paths to verify reviewers are added.
5. Verify overlapping rules: the last matching rule takes precedence; a PR touching multiple areas can pull reviewers from multiple groups.

Example:

```text
# .bitbucket/CODEOWNERS
* @my-workspace/maintainers
/src/security/* @my-workspace/security
/infra/* @my-workspace/platform
/db/migrations/* @my-workspace/database
```

This file **only specifies who gets invited to review**. If security must approve before merge, also configure a merge check for default reviewer approvals or an appropriate custom mechanism. CODEOWNERS does not replace branch permissions.

### 6.3. Configuring Branch Permissions and Merge Checks

For a protected branch like `main`:

1. Open repository → **More actions (…) → Settings**.
2. Under Workflow, choose **Branch restrictions**.
3. Select **Add a branch restriction** and set branch/pattern to `main`.
4. Under **Branch permissions**, configure **Write access** and **Merge access via pull requests** by role.
5. Under **Merge settings / Add merge checks**, set approval count, default reviewer approvals, no Changes requested, no open PR tasks, and successful builds.
6. If the workspace has Premium and needs hard blocking, enable **Prevent a merge with unresolved merge checks**.
7. Save and test with different roles to verify push permissions, merge permissions, and merge checks behave as intended.

Do not grant Write access to everyone just to put them on the reviewer list. Reviewers may only need Read; merge access is controlled separately at the branch level.

### 6.4. Example Policy for a Service Repository

Suppose `api-service` has:

- Developers: repository Write access to push feature branches.
- Maintainers: merge access to `main`.
- Security: default reviewer for PRs modifying `src/security/*`.
- PRs to `main`: require at least 2 approvals, including at least 1 from default reviewers; no Changes requested, no open tasks, 2 successful builds on the latest commit.
- Premium workspace: enforcement enabled to block merges when checks fail.

When a PR modifies only docs:

- Repository default reviewers are still added.
- CODEOWNERS may add other reviewers if patterns match.
- Merge checks still evaluate approvals/builds/tasks per the target branch.

When a PR modifies `src/security/token.ts`:

- Security reviewer is added via CODEOWNERS on the destination branch.
- If Security is also in default reviewers and the merge check requires one approval from default reviewers, ensure a valid approval from that configured group is obtained.
- Having Security listed is not enough; they must **Approve** and all other checks must pass.

## 7. Scenario Matrix: Who Is Invited and What Blocks Merge?

| Scenario | Reviewers suggested? | Approval required? | Can merge? |
| --- | --- | --- | --- |
| Default reviewers set, no approval merge check | Yes, per config | Not solely because they were added | Users with merge access can merge if no other rules fail. |
| CODEOWNERS matches a file, no merge check | Yes, code owner added | Not solely because of CODEOWNERS | Depends on merge permissions and other checks. |
| 2 reviewers added, 0 Approvals; merge check requires 2 approvals with enforcement on | Yes | Yes, insufficient | Cannot merge until enough approvals exist. |
| 2 approvals exist, yet merge check requires 1 from default reviewers and none from them | Possibly | Yes | Fails default reviewer check; enforcement determines block vs. warning. |
| Reviewer Approved, yet latest-commit build is running | Yes | Build check unmet | Wait for build; blocked if enforcement is on. |
| Reviewer set Changes requested | Yes | May be blocked by No changes are requested | Address feedback and update review status per workflow. |
| Unresolved PR task remains | Yes | May be blocked by No unresolved pull request tasks | Resolve task after verifying completion. |
| All merge checks pass, user lacks merge access | Possibly | Checks pass | That user still cannot merge; needs an authorized merger. |
| Merge checks warn, enforcement is off | Yes | Checks are advisory | Users with merge access can still proceed; understand risk and team policy. |

**Reasoning order:** First check who has permission to act on the target branch; next check merge checks; finally check actual reviewers and approval statuses. Never infer all merge rules from the reviewer list alone.

## 8. Common Misconceptions

1. **"Reviewers were added, so we must wait for all of them to approve."** False unless a matching approval merge check or out-of-band team policy requires it.
2. **"CODEOWNERS is an admin access list."** False. CODEOWNERS is file-based review routing; it never grants Read, Write, Admin, or merge access.
3. **"Reviewers have merge permission."** Not by default. Merge access is governed by repository and branch permissions.
4. **"Two approvals is always enough."** You may also need default reviewer approvals, builds, tasks, no Changes requested, or other checks.
5. **"Merge check is enabled, so merging is definitely blocked."** Inaccurate. Without enforcement on supporting plans, Bitbucket may only warn. Verify Premium and Prevent a merge.
6. **"Approve once and no re-review is ever needed."** Source branch commits after approval can invalidate it; approval reset settings or diff edits may demand re-review.
7. **"Green build means code is bug-free."** Builds only confirm executed checks passed; tests may miss edge cases or omit critical behavior.
8. **"Every code owner must approve."** No. They are suggested via CODEOWNERS; enforcing approval requires merge checks and matching setup.

## 9. Troubleshooting

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Default reviewers do not appear | Not configured, repo settings override project, user lacks repo access | Inspect Default reviewers on both repo and project, reviewer permissions, and test with a new PR. |
| Code owner not added | CODEOWNERS missing on destination branch, pattern mismatch, invalid username/group | Open CODEOWNERS on target branch, inspect pattern order and owner formatting. |
| Reviewer is on PR, yet no approval shows | User has not reviewed or clicked Approve | Check Reviewers status; never treat assignment as approval. |
| Enough reviewers, yet merge check reports missing approvals | Not enough Approve clicks, author self-approval excluded, or missing default reviewer approval | Open merge checklist, check approval types and who approved. |
| Enough approvals, yet merge still shows warnings | Build failing/running, unresolved task, Changes requested, source branch behind | Read every merge check item on the PR and inspect the latest commit. |
| Reviewer cannot merge | Missing Merge access via pull requests or repo permissions | Inspect branch permissions and users/groups permitted to merge to target branch. |
| PR merged despite failing merge checks | Enforcement off or workspace lacks enforcement plan | Confirm Premium plan and Prevent a merge with unresolved merge checks. |
| Approval vanished after pushing new commit | Reset approvals when source branch is modified, or diff changed per policy | Inspect merge settings; ask reviewer to re-inspect new diff. |
| Task resolved, yet check still reports unresolved | Another task remains open or UI state stale | Open Tasks panel, audit all tasks, and refresh PR. |
| Both Default reviewers and CODEOWNERS add people | Both reviewer sources are additive | Expected behavior; review the combined list and approval count policy. |

When escalating to admins, include workspace, repository, PR, target branch, reviewer list, approval status, merge checklist, and plan info. Never share tokens, passwords, SSH private keys, or sensitive data in screenshots/logs.

## 10. Guided Hands-on Exercise

**Context:** A backend team manages private repository `api-service`. Goal: maintainers see every PR; changes under `src/security/` involve Security reviewers; PRs to `main` require at least 2 approvals and a passing build.

### Part A — Configuring Suggested Reviewers

1. In **Repository settings → Default reviewers**, add maintainers.
2. Create `.bitbucket/CODEOWNERS` on `main`:

```text
* @my-workspace/backend-maintainers
/src/security/* @my-workspace/security
```

3. Commit and merge CODEOWNERS into `main` via PR per team process.
4. Open a test PR editing a file inside `src/security/`.
5. Confirm maintainers and Security reviewers are suggested in the list. Record who came from Default reviewers and who from CODEOWNERS.

### Part B — Configuring Merge Conditions

1. Open **Repository settings → Branch restrictions** and add a restriction for `main`.
2. Configure Write and Merge access via PR by role.
3. Add merge check **Minimum number of approvals = 2**.
4. Add **Minimum number of successful builds for the last commit with no failed builds and no in progress builds = 1** (or build count per policy).
5. If the workspace has Premium, enable **Prevent a merge with unresolved merge checks** to test enforcement.
6. Create a test PR and observe the merge checklist across states: 0 approvals, 1 approval, 2 approvals while build runs, build passing.

### Part C — Distinguishing Outcomes

| Test scenario | Outcome to observe |
| --- | --- |
| Reviewers added, not yet Approved | People listed, yet 0 approvals. |
| 2 approvals, build not passing | Build merge check unmet. |
| Build passing, only 1 approval | Approval merge check unmet. |
| Approvals/build pass, user lacks merge access | That user cannot merge. |
| All checks pass, user has merge access | PR can be merged per workflow. |

**Note:** Practice only on a test repository or with explicit authorization. Never alter branch restrictions or disable enforcement on production repositories to run experiments.

### Self-Check Questions

1. How do Default reviewers differ from Minimum number of approvals from default reviewers?
2. Does CODEOWNERS force every listed owner to Approve?
3. Why can a reviewer with Read permission be suggested yet unable to merge?
4. When does a merge check only warn, and when does it actually block merge?
5. Does the PR author's self-approval count toward required approvals?
6. If a PR was approved and then receives a new commit on the source branch, what must be checked?
7. Build passed, yet the PR still cannot merge: name at least three other conditions to check.

## 11. Completion Checklist

- [ ] I distinguish suggested reviewers, approvals, and merge checks.
- [ ] I know how to configure Default reviewers at repository and project levels.
- [ ] I understand project-level reviewers can be overridden by repository settings.
- [ ] I know CODEOWNERS in `.bitbucket` suggests reviewers by file path and is read from the destination branch.
- [ ] I understand auto-added reviewers do not automatically create mandatory approval obligations.
- [ ] I distinguish Minimum number of approvals from Minimum number of approvals from default reviewers.
- [ ] I know builds, Changes requested, PR tasks, and branch staleness can affect merging.
- [ ] I know branch permissions control who may merge, whereas merge checks control merge conditions.
- [ ] I understand the difference between warnings and enforcement, and know Premium is required for mandatory merge blocking.
- [ ] I can read the merge checklist and guide authors to satisfy unmet conditions.

A clear code review process must define both **who should participate** and **which conditions must pass before merging**. Combining Default reviewers, CODEOWNERS, branch permissions, and merge checks properly lets Bitbucket teams bring the right specialists into PRs, enforce approvals and CI per policy, and keep merge permissions tightly controlled.

## Official References

- [Use pull requests for code review — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-pull-requests-for-code-review/)
- [Pull request and merge settings — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/)
- [Add default reviewers to a project — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/add-default-reviewers-to-a-project/)
- [Set up and use code owners — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-code-owners/)
- [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Merge a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/)
- [Check build status in a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/check-build-status-in-a-pull-request/)
