# Granting Read, Write, and Admin Permissions by Task

When a development team uses Bitbucket to collaborate, not everyone participating in a project needs permission to modify source code or repository settings. A QA member may only need to view code; a developer needs to create branches and push commits; a repository owner sometimes needs to configure branch restrictions, reviewers, or webhooks. **Choosing the right permission for the task** reduces the risk of accidental changes or data deletion while keeping pull request and release workflows easy to control.

This lesson belongs to the **COLLABORATION_BITBUCKET** module, within the context of organizing collaboration via workspaces, Git repositories, authorization, branches, pull requests (PRs), code reviews, merge checks, Bitbucket Pipelines, webhooks, and runners. Examples and UI steps primarily use **Bitbucket Cloud**; Bitbucket Data Center has different administration models and screen names, so refer to the documentation for the appropriate product.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the **Read**, **Write**, and **Admin** levels at the repository scope and the additional **Create** level at the project scope in Bitbucket Cloud.
2. Select the minimum permission corresponding to the work of code readers, developers, maintainers, release managers, and administrators.
3. Distinguish permissions granted via **workspace**, **project**, **repository**, user groups, and **branch restrictions**.
4. Perform steps to grant, adjust, and revoke permissions in the Bitbucket Cloud UI.
5. Verify effective permissions using actual Git operations and investigate cases where permissions persist after removing one grant.
6. Combine permissions with PRs, merge checks, Pipelines, and the least privilege principle.

## 2. Authentication and Authorization Are Two Different Steps

**Authentication** answers: “Who is this?” For example, a user logs into Atlassian, uses an SSH key to connect via Git, or supplies an API token when calling an API.

**Authorization** answers: “What is the authenticated person or tool allowed to do with which resource?” Bitbucket checks permissions at the appropriate level when a user reads a repository, pushes commits, changes settings, or merges a pull request.

A valid token does not mean permission to write to every repository. Similarly, having Write permission does not mean being able to modify every branch; branch restrictions can limit where pushes are allowed and how merges happen.

```mermaid
flowchart LR
    I["User identity<br/>account, groups, credentials"]
    W["Access permissions<br/>workspace/application"]
    P["Project permissions<br/>applied to repositories"]
    R["Repository-specific permissions<br/>granted directly"]
    B["Branch restrictions<br/>and merge checks"]
    A["Actual operations<br/>clone, push, merge, admin"]
    I --> W
    W --> P
    W --> R
    P --> B
    R --> B
    B --> A
```

The diagram depicts **factors that jointly contribute to an access decision**, not a rigid sequential permission-checking algorithm. A person may receive permissions from multiple groups and at multiple levels; therefore, you must inspect grant sources, branch conditions, and actual outcomes.

## 3. Read, Write, and Admin at the Repository Level

For **member permissions on a repository in Bitbucket Cloud**, there are three main levels:

| Permission Level | What It Allows | What Should Not Be Expected | Typical Audience |
| --- | --- | --- | --- |
| **Read** | View code, read commit history, clone and fetch granted private repositories; can fork if policy permits. | Does not allow pushing directly to the source repository; does not grant permission to change repository settings. | Code auditors, support staff, read-only partners, static analysis tools. |
| **Write** | Has Read capabilities and can contribute code, create local commits, and push changes to permitted branches. | Does not automatically grant permission to edit user permissions, delete the repository, or bypass branch restrictions/merge checks. | Developers, members directly modifying code, some bots with write tasks. |
| **Admin** | Manage the repository, including settings, user/group permissions, branch settings, and repository deletion per administrative rights. | Does not mean managing the entire workspace or automatically bypassing all organizational policies. | Actual maintainers responsible for repository setup, designated technical administrators. |

**Read → Write → Admin** is the permission ladder for **users/groups on a repository**. For example, if someone only needs to inspect diffs before reviewing, do not grant Admin. If someone needs to update code, Write is usually sufficient, combined with branch protection rules for review before merging.

Some features outside Git also have separate permissions or rules. To participate in pull requests and related operations, inspect repository settings, account permissions, branch rules, and the features in use; do not assume a single Git permission automatically allows all PR, Pipelines, or webhook operations.

### 3.1. Mapping Permission Levels to Git Commands

| Operation | Read | Write | Admin |
| --- | :---: | :---: | :---: |
| View a granted private repository | ✓ | ✓ | ✓ |
| `git clone` and `git fetch` from that repository | ✓ | ✓ | ✓ |
| Create commits **locally** after cloning | ✓ | ✓ | ✓ |
| `git push` to a writable branch | — | ✓ | ✓ |
| Change permission settings or delete the repository | — | — | ✓ |

**Note:** Creating local commits is a Git capability on the cloned copy. A user with Read can still edit their local copy and commit locally; the Read restriction is **not being able to push to the source repository**. To contribute, they need Write permission or must work through a fork per team policy.

### 3.2. “Admin” Is a Sensitive Permission

A Repository Admin can change the access list, branch settings, integrations, and critical configurations, or even delete the repository. This permission must be managed as an operational responsibility.

Grant Admin only when the job **genuinely requires changing repository administrative settings**. Code reviewers, feature developers, or application deployers do not automatically need Admin. Prefer having few administrators, designated backups, and a process to track configuration changes.

## 4. Projects and Workspaces Have Different Permission Levels

A common mistake is applying the repository Read/Write/Admin table to every resource level. **Bitbucket Cloud has distinct permission levels by scope**:

| Scope | Typical Permissions or Roles | Effect |
| --- | --- | --- |
| **Workspace / Bitbucket access** | Application access, workspace admin; admin model depends on workspace type. | Allows users to join and administer the workspace within the assigned scope. |
| **Project** | **Read, Write, Create, Admin** | Applies permissions to **all repositories in the project**, including existing and future repositories. |
| **Repository** | **Read, Write, Admin** | Allows operations on **a specific repository**. |
| **Branch** | Push/merge restrictions, merge conditions | Restricts actions on branches or branch name patterns, supplementing repository permissions. |
| **API token / access token** | Scopes corresponding to each token type | Limits credential permissions; **not** user role levels Read/Write/Admin. |

### 4.1. Projects Have an Additional Create Level

In the Bitbucket Cloud model, project permissions follow a hierarchy:

**Read → Write → Create → Admin**

| Project Permission | Primary Capability | When to Use |
| --- | --- | --- |
| **Read** | Read contents of all repositories in the project. | Oversight teams, reviewers, or auditors needing project-wide read scope. |
| **Write** | Read and modify contents of repositories in the project. | Development team across the entire product. |
| **Create** | Create new repositories in the project **and** have Write permission on repositories belonging to the project. | People assigned to initialize new codebases in the project. |
| **Admin** | Manage the project and repositories in the project, including settings and permissions. | Project owners, maintainers responsible for broad administration. |

Admin includes Create/Write/Read; Create includes Write/Read. If a member only needs to push to one repository, **do not grant Project Create or Project Admin**. If a team needs to contribute to multiple repositories in the same project, Project Write may be more suitable than assigning permissions per repository.

### 4.2. Project Permissions Are Inherited by Repositories

Suppose project `PAY` has three repositories: `checkout-api`, `billing-worker`, and `payment-webhooks`. When the `payments-developers` group receives **Project Write**, group members can contribute to all three repositories (still subject to branch restrictions).

If you want a member to only read `payment-webhooks` while they have been granted **Project Write**, lowering their repository-specific permission to Read **cannot be relied upon as a way to revoke inherited project permissions**. Repository admins can view inherited project permissions without editing them from the repository screen.

To reduce permissions properly, review and edit the group/project permission that granted broad access, or move the repository to an appropriate project and grant permissions at a narrower scope. Conversely, if a user was granted permissions directly at the repository level, removing them from a project group may not revoke all permissions.

### 4.3. Workspace Admin Is Not Repository Write

Bitbucket Cloud currently has two workspace types to distinguish:

- **New workspaces managed via Atlassian Administration:** the organization manages users, groups, application access, and workspace admin roles in Atlassian Administration; read/write permissions for project and repository contents are managed in Bitbucket.
- **Legacy workspaces managed directly by Bitbucket Cloud:** member invitations and user group management may differ, along with default permission settings for new repositories.

A workspace admin has broad administrative authority, so do not assign this role just to help someone `git push`. Simply assign **Project Write or Repository Write** suited to the development task. In Bitbucket Data Center, the model is instance → project → repository and the permission steps differ from Cloud; follow the documentation for the instance in use.

## 5. Choosing Permissions by Task Instead of Job Title

A job title can encompass many tasks, but **each task is the justification for granting permissions**. The following table provides starting recommendations that should be adapted to team workflows:

| Actual Task | Usually Sufficient Permission | Recommended Scope | Why |
| --- | --- | --- | --- |
| Read code for design review or audit | Read | Target repository, or Project Read if whole project needed | No need to push or change settings. |
| Clone code locally to test and report bugs | Read | Relevant repository | Cloning and local commits do not require Write on remote. |
| Develop features, push branches, and open PRs | Write | Repository under development; Project Write if responsible for all repos in project | Enables pushing commits to remote while remaining subject to branch restrictions. |
| Fix bugs across multiple repositories of the same service | Project Write | Service project | Reduces per-repo grants and keeps group permissions consistent. |
| Create a new repository in a project | Project Create | Assigned project | No need to administer the entire project just to create a repo. |
| Change default reviewers or branch restrictions of a repository | Repository Admin | Repository to administer | Configuration is an administrative action, not standard Write permission. |
| Manage the entire project and group permissions | Project Admin | Assigned project | Broad permissions should be limited to maintainers/project owners. |
| Read code via quality analysis tool | Credential with Read permission/scope | Only repos to scan | Do not grant write permissions to read-only systems. |
| Bot automatically creates branches/edits config files | Credential with appropriate Write permission/scope | Only required repos and branches | Do not use Admin if the job does not modify settings. |
| Monitor releases without pushing directly | Read or appropriate supplementary business permission | Relevant repo | Only elevate to Write when tasked with modifying code. |

**Contrasting example:** Someone may be a team lead yet only need Read on another team's repository. Someone may be an intern yet need Write on feature branches of an assigned repository. Permissions must track work and scope, not seniority.

### 5.1. Sample Task Matrix

Suppose workspace `acme-eng` has project `PAYMENTS` containing `checkout-api` and `billing-worker`. Use the following matrix to plan permissions:

| Group/Entity | checkout-api | billing-worker | Project Admin Permission |
| --- | --- | --- | --- |
| `payments-developers` | Write | Write | No |
| `payments-maintainers` | Admin, if actually administering both repos | Admin, if actually administering both repos | Only when accountable for the entire project |
| `security-auditors` | Read | Read | No |
| `external-reviewer` | Read (temporary) | Not granted | No |
| `ci-report-bot` | Read | Not granted | No |

Implementation can use Project Write for `payments-developers`, Project Read for `security-auditors`, and repository-specific permissions for entities tied to only one codebase. For maintainers, **do not automatically escalate from Repository Admin to Project Admin** when they only manage one repository.

## 6. Granting Permissions in Bitbucket Cloud

### 6.1. Granting Project Permissions to a Group

Prerequisites: you have appropriate project administration permissions and know the group to grant access to. Menu names may vary by UI version.

1. Log in to Bitbucket Cloud and select the correct **workspace**.
2. Go to **Projects → View all projects** and select the project, e.g., `PAYMENTS`.
3. Next to the project name, select **More actions (…) → Settings**.
4. Under **General**, select **Project permissions**.
5. Select **Add users or groups**.
6. Search for group `payments-developers` and choose **Write**.
7. Select **Confirm**, then verify the group appears with the correct permission in the list.

Add the `security-auditors` group similarly, selecting **Read**. If only one individual needs temporary access, you can grant it individually at the appropriate scope; groups remain the preferred management approach when multiple people share a function.

**Impact note:** A newly granted Project Write permission affects **every repository in the project**, including repositories created later. Before clicking Confirm, check whether the project contains any repository holding code that requires permission separation.

### 6.2. Granting Repository-Specific Permissions

When only one repository is needed:

1. Open the repository, e.g., `checkout-api`.
2. Select **More actions (…) → Settings** next to the repository name.
3. Open **Repository permissions** (section names related to users/groups may vary by UI).
4. Add users/groups or adjust existing permission levels, depending on screen capabilities.
5. Choose **Read**, **Write**, or **Admin** according to the task and confirm.
6. Verify the user has the right permission and does not receive broader permissions from a project or other group.

If a permission displays as **inherited from project**, the repository admin can view it but cannot edit it from here. Go back to **Project permissions** and ask the project admin to modify the root grant. Do not try to “override down to Read” while a broader permission source still exists.

### 6.3. Modifying or Revoking Permissions

When a user switches projects, changes tasks, or leaves a group:

1. Identify **all grant sources**: individual repository permissions, repository groups, project permissions, and related administrative roles.
2. Remove or downgrade the exact grant at the corresponding level; do not remove just one row if the user belongs to multiple groups.
3. Check whether other repositories in the project have inherited permissions.
4. If the account leaves the company, organizational administrators must handle application access and sessions/credentials per procedure; repository permissions do not replace identity revocation.
5. Confirm the account can no longer access contents outside its tasks.

**Downloaded clones cannot be revoked solely by changing permissions on the server.** For sensitive code, appropriate device, data, and incident response policies are required.

## 7. Combining Write/Admin with Branch Restrictions and PRs

Read/Write/Admin answers what a user is allowed to do **in the repository overall**. Branch restrictions define **which branches can be pushed to or merged by whom**; merge checks define verification conditions before merging a pull request.

For example, a development team uses `main` as the stable branch:

- The `payments-developers` group has **Write** to push `feat/*`.
- The `main` branch restricts **direct pushes**, allowing only designated entities per rules.
- Merging a PR into `main` requires someone with merge permission per branch restrictions and satisfying the repository/project merge checks.
- Maintainers have **Admin** to maintain settings when authorized, but should not use administrative privileges as a shortcut to skip reviews.

```mermaid
flowchart LR
    D["Developer: Write"]
    F["Feature branch<br/>feat/cart-validation"]
    P["Pull request"]
    V["Review and testing"]
    M["Protected main"]
    D -->|"push allowed"| F
    F --> P
    P --> V
    V -->|"merge if conditions met"| M
```

This path allows users with Write to work productively without necessarily being allowed to push directly to `main`.

### 7.1. Configuring Branch Restrictions

A repository admin can go to **Repository settings → Branch restrictions**, select a branch or pattern like `main`, and specify who can push/merge. To apply policies across all repos in the same project, consider **Project settings → Branch restrictions** to maintain consistent policies.

**Merge checks** such as minimum approvals, build results, and unresolved tasks can be warnings or enforced conditions **depending on plan and configuration**. In Bitbucket Cloud, blocking a merge when checks fail requires the corresponding enforcement feature (e.g., a Premium option). Do not write in a procedure “enabling a check guarantees blocking” if the current plan only shows warnings.

### 7.2. Permissions That Cannot Be Inferred Automatically

| Given This Permission | Do Not Conclude That... |
| --- | --- |
| Repository Read | Can push commits to the source repository. |
| Repository Write | Can push to all branches, merge all PRs, or bypass merge checks. |
| Repository Admin | Can manage all projects/workspaces or any Atlassian organization. |
| Project Read | Has permission to view private repositories of other workspaces. |
| Project Write | Has permission to change project permissions or create new repositories. |
| API token with Write scope | The token owner definitely has Git Write access to all repositories. |

To make accurate decisions, identify the **exact subject, exact permission level, grant source, and branch policies**.

## 8. Applying Permissions in Pipelines, Webhooks, and Runners

Automated tools also need appropriate permissions. User permissions in the Bitbucket UI and **credential scopes** such as API tokens or repository access tokens are two different types of controls.

| Automated Task | Required Capability | Safe Choice |
| --- | --- | --- |
| Job running tests and only fetching code | Read repository | Use appropriate read credential/permission; internal Bitbucket Pipelines have source-checkout mechanisms per job settings. |
| Job updating version file and pushing branch | Write to target repository/branch | Credential with sufficient Write permission; restrict branches and do not write directly to `main` when policy requires PRs. |
| Bot reading pull request status | Read PR info | Grant API scope matching the endpoint; do not assume repository Read alone suffices for all PR APIs. |
| Bot updating PRs or configuring webhooks | API permissions per task | Grant only scopes/privileges required by endpoints; avoid general Admin unless needed. |
| Runner executing build jobs | Run code from pipeline and access build resources | A runner is not a Git user; protect secrets, execution sources, and environment permissions separately. |

A token **cannot elevate the inherent permissions of an account** when acting on behalf of a user. Repository/project/workspace access tokens have their own scope models and issuance conditions, so read the documentation for the exact **token type** rather than mechanically translating member Read/Write/Admin into scope names.

Store secrets in a secret management system or protected CI/CD variables. Never commit tokens, passwords, or SSH private keys into a repository; never output credentials to logs, artifacts, or PR comments.

## 9. Hands-On: Designing and Verifying Permissions for the Payments Team

### 9.1. Requirements

Hypothetical workspace `acme-eng`, project `PAYMENTS` with two repositories:

```text
acme-eng
└── PAYMENTS (project)
    ├── checkout-api
    └── billing-worker
```

Personnel:

- **An** develops features for both repositories, needs to push feature branches and create PRs.
- **Binh** conducts security reviews on both repositories, needs read-only access to code.
- **Chi** is responsible for configuring branch restrictions specifically for `checkout-api`.
- **Dung** is an external collaborator allowed to read only `checkout-api` for the project duration.

Goal: An gets **Project Write**; Binh gets **Project Read**; Chi gets **Repository Admin** on `checkout-api`; Dung gets **Repository Read** on `checkout-api` and no permissions on `billing-worker`. If Chi also belongs to `payments-developers`, note the inherited Write permission on `billing-worker` and verify whether it fits the task.

### 9.2. Implementation Steps

1. Create/verify the `payments-developers` and `security-auditors` groups according to the workspace's user management model.
2. Grant **Project Write** to `payments-developers` and add An to this group.
3. Grant **Project Read** to `security-auditors` and add Binh.
4. Grant **Repository Admin** to Chi on `checkout-api`; grant only when the configuration administration task is approved.
5. Grant **Repository Read** to Dung on `checkout-api`, with no grants on the project or other repos; schedule permission revocation when collaboration ends.
6. In `checkout-api`, configure branch restrictions matching the review requirements on `main`.
7. Test each case using accounts with the corresponding roles; do not use a shared admin account to conclude user permissions.

### 9.3. Verification with Git

For each account authenticated via HTTPS or SSH, verify read capability with:

```bash
git clone https://bitbucket.org/acme-eng/checkout-api.git
cd checkout-api
git fetch origin
git status
```

A **Read** account can clone/fetch when granted access to a private repository, but will not be allowed to push to the source repository. Do not attempt to push to `main` just to test restrictions; verify permissions in the UI and only test writing on a permitted test branch in an authorized environment.

For **An** (Write), create a test branch and push a valid change:

```bash
git switch -c feat/permissions-demo
# Edit a test file permitted by the team
git add .
git commit -m "Demo feature branch workflow"
git push -u origin feat/permissions-demo
```

Run the commands after the comment only when actual changes exist. The goal is to verify **Write allows pushing commits to permitted branches**, not to attempt bypassing branch restrictions. Then An opens a pull request per team workflow.

For **Chi** (Repository Admin), verify she can open permission settings or branch restrictions of `checkout-api`, without assuming admin rights on `billing-worker`. For **Dung**, verify read-only access on `checkout-api`; any access to other repos must be checked independently since it could come from the project or other groups.

### 9.4. Expected Results Table

| Person | Read checkout-api | Push permitted branch in checkout-api | Edit checkout-api settings | Read billing-worker |
| --- | :---: | :---: | :---: | :---: |
| An: Project Write | ✓ | ✓ | — | ✓ |
| Binh: Project Read | ✓ | — | — | ✓ |
| Chi: Repository Admin only on checkout-api | ✓ | ✓ (per branch restrictions) | ✓ | No, unless another permission source exists |
| Dung: Repository Read only on checkout-api | ✓ | — | — | No, unless another permission source exists |

Results hold true strictly for **the grants described in the scenario**. If an account belongs to other groups, has other direct permissions, or the repo is public, effective results may differ. Always verify using real accounts and current permissions.

## 10. Analyzing Access Permission Incidents

| Symptom | Causes to Check | Resolution |
| --- | --- | --- |
| Member cannot clone private repo | Not granted Read; lacks Bitbucket/workspace access; wrong credentials | Check app access and repo/project permissions, then verify SSH/HTTPS auth. |
| Can clone but cannot push feature branch | Only has Read; credential lacks Write scope; branch restrictions; wrong remote | Check Git remote, permission level, scope, and target branch. |
| Downgraded repository to Read but can still push | Still has Project Write or permissions from another group | Inspect all permission sources; edit at the project/group level actually granting permission. |
| Repository admin cannot edit project permissions | Project permissions are inherited settings; repository admin does not administer project | Ask Project Admin to make changes in Project settings. |
| Has Write but cannot merge into main | Branch restrictions or merge checks; missing specific merge permission | Check branch policy and PR conditions. |
| Revoked permission in one place but still able to read | Still has permission in another group/repository, or repo is public | Inspect grant list and repo privacy. |
| CI cannot call a REST endpoint | API scopes lack specific permission; expired token; wrong credential | Read exact endpoint scope requirements; verify token and resource permissions. |

### 10.1. Procedure When a User Appears Over-Permissioned

1. Identify the repository, project, workspace, and **specific operation** causing surprise.
2. Identify the user/credential that performed the operation; check groups and direct grants.
3. Inspect inherited project permissions, repository permissions, and workspace/admin roles.
4. Check branch restrictions and repository public/private status.
5. Narrow the **root grant**, avoiding changing only a lower-level permission while a broader permission remains.
6. Re-verify using the actual user/credential and update permission documentation or access requests.

For sensitive tasks, administrators should monitor permission change history using available audit capabilities per organizational plan/configuration, add approval workflows, and periodically review Admin permissions.

## 11. Checklist When Granting Permissions

- [ ] Task is clear: read-only, code contribution, repository creation, or configuration administration?
- [ ] Correct entity: user, development group, or application credential?
- [ ] Scope is minimal: one repository or entire project?
- [ ] Permission level is minimal: Read, Write, Create, or Admin?
- [ ] Checked inherited permissions from projects and other groups?
- [ ] Checked permitted push/merge branches and merge checks?
- [ ] Expiration and person responsible for revocation identified?
- [ ] Internal record exists for Admin grant justification and approver?
- [ ] Verified effective permissions using the actual role?
- [ ] Bots/runners have only necessary scopes and secrets, without using shared personal credentials?

## 12. Self-Check Questions

**Q1.** A person only needs to clone a repository to read and audit code. Grant Read, Write, or Admin?  
**Answer:** **Read** on the target repository, or Project Read if they must view all repositories in the project.

**Q2.** Can someone with Read clone code locally, edit files, and create local commits?  
**Answer:** **Yes.** Git permits local edits/commits in a clone. Read permission prevents pushing commits to the source repository.

**Q3.** Someone needs to push commits to feature branches and create PRs. Which permission should be granted?  
**Answer:** **Write** on that repository (or Project Write when all repositories in the project are needed), combined with PR policies and branch restrictions.

**Q4.** A manager creates new repositories in a project but does not need to edit all project settings. What is the appropriate level?  
**Answer:** **Project Create**, as this allows creating repositories and includes Write/Read. Project Admin is unnecessary if not performing administrative duties.

**Q5.** Can someone with Project Write be “downgraded” to Read on one repository in the same project merely by setting Repository Read?  
**Answer:** **That method cannot be relied upon to revoke inherited permissions.** You must edit permissions at the project/group granting broad access or reorganize resource scope, then verify in practice.

**Q6.** Someone has Repository Write but is denied merging into `main`. Is this necessarily an error?  
**Answer:** **No.** Branch restrictions and merge checks can intentionally restrict merges to protect the main branch.

**Q7.** A CI tool only needs to read source and report results. Should Repository Admin be granted?  
**Answer:** **No.** Grant only read permission/scope and required API permissions. Admin is reserved for tasks genuinely needing administrative setting changes.

**Q8.** Someone had direct Repository Write removed yet can still push. What do you check first?  
**Answer:** Check inherited **Project Write/Create/Admin** permissions, permissions via user groups, or another grant on the repository, then verify the effective permission source.

## 13. Key Takeaways

**Read** is for people who need to view and fetch code; **Write** is for people who need to contribute commits to permitted branches; **Admin** is for people who genuinely administer repository settings. **Project Create** is an additional permission to create repositories in a project; **Project Admin** is broader than Repository Admin. When granting permissions in Bitbucket Cloud, always start from **task → scope → permission level → group → verification**. Combine least-privilege permissions with branch restrictions, PRs, code reviews, and merge checks to manage team source code changes securely.

### Official References

- [Atlassian — Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/): Repository Read, Write, and Admin permissions, granting and changing permissions.
- [Atlassian — Configure project permissions for users and groups](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/): Project Read, Write, Create, Admin, and permission inheritance.
- [Atlassian — Grant access to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/): user groups, workspace, and repository permissions.
- [Atlassian — What is a workspace?](https://support.atlassian.com/bitbucket-cloud/docs/what-is-a-workspace/): workspace model managed in Atlassian Administration.
- [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/): branch restrictions, reviews, and merge settings.
- [Atlassian — Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/): applying branch/merge check policies project-wide.
- [Atlassian — API token permissions](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/): distinguishing API token scopes from user operational permissions.
