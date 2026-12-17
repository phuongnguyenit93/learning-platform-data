# Distinguishing Workspace, Project, and Repository Administration Permissions

In a team using Bitbucket for software development, the question **“who gets administrative access?”** must always be paired with **“administration at what scope?”**. A person managing the entire workspace needs tools to grant permissions and establish organization-wide policies; a person responsible for a project needs to organize the product's repositories; a repository administrator needs to configure that specific codebase and its change workflow. Granting too many permissions can cause a single mistake to affect numerous teams; granting too few permissions blocks creating repositories, organizing reviews, or handling incidents.

This lesson belongs to the **Authorization** chapter of the **`COLLABORATION_BITBUCKET`** module, supporting the goal of organizing collaboration across workspaces, Git repositories, branches, pull requests (PRs), and code reviews; while controlling merge checks, Bitbucket Pipelines, webhooks, runners, and security in the team release workflow. The focus is on **distinguishing administrative scopes**, understanding the difference between system permissions and working roles, and verifying effective permissions before taking action.

> **Product Scope:** The explanations follow the **Bitbucket Cloud** model, where a workspace contains projects and repositories. **Bitbucket Data Center** uses an instance/project/repository organization and administration model, so Cloud's workspace model should not be mapped directly onto Data Center. Screen names, granular permissions, permission inheritance, merge check enforcement levels, and administrative features may depend on the version, service plan, and organizational policy. When granting actual permissions, always verify against the UI and documentation corresponding to the environment in use.

## 1. Lesson Objectives

After this lesson, learners can:

1. Distinguish between **workspace** administrators, **project** administrators, and **repository** administrators by scope of impact and responsibility.
2. Explain why `read`, `write`, and `admin` permissions differ from the *developer*, *reviewer*, and *maintainer* roles.
3. Identify the sources that produce effective permissions: members, groups, permissions at each level, branch restrictions, and merge checks.
4. Design permissions for a multi-repository team following the **least privilege** principle.
5. Investigate and resolve situations where a user can view code but cannot push/merge, or a repository admin cannot modify workspace settings.

## 2. Three Administrative Scopes in Bitbucket Cloud

```mermaid
flowchart TD
    W["Workspace: acme-engineering"]
    W --> P1["Project: PAY / Payments"]
    W --> P2["Project: IDN / Identity"]
    P1 --> R1["Repository: payments-api"]
    P1 --> R2["Repository: payments-web"]
    P1 --> R3["Repository: payments-infra"]
    P2 --> R4["Repository: identity-service"]

    A["Workspace admin"] -. "Workspace-scope administration" .-> W
    B["Project admin PAY"] -. "PAY-scope administration" .-> P1
    C["Repository admin"] -. "payments-api repo administration" .-> R1
```

The diagram illustrates **scopes of responsibility**, not all permission inheritance rules. A permission granted at a higher level may affect lower-level resources according to the mechanisms Bitbucket supports; this does not make a lower-level administrator an administrator at a higher level.

| Scope | Managed Objects | Example Administrative Tasks | Boundaries to Remember |
| --- | --- | --- | --- |
| **Workspace administration** | Workspace, members, groups, organization settings, and workspace-scoped resources. | Managing members/groups, global access policies, and provided workspace administration features. | Administrative permissions at this level have a broad scope; do not grant them just because someone needs to edit settings for one repository. |
| **Project administration** | A project and project-level settings/permissions; child repositories may be affected according to supported mechanisms. | Managing project information, groups with access to the project, and repository organization rules. | Administering project `PAY` does not inherently mean administering project `IDN` or the entire workspace. |
| **Repository administration** | A specific Git repository and its related settings. | Granting repository access, managing repository configuration, branch restrictions, PR/merge checks, and integrations within the granted scope. | Does not automatically grant permission to manage workspace-wide members or modify other projects. |

**Example:** You are assigned to manage PR settings for `payments-api`. This need can be met with **repository** administration permissions for that repository. Granting administrative permissions for all of `acme-engineering` increases the risk surface and violates the least privilege principle if there are no broader responsibilities.

### 2.1. Workspace Admin: Managing the Collaboration Space

A workspace is where an organization can centralize accounts, groups, and multiple projects/repositories. A workspace administrator is typically responsible for:

- Managing members and groups authorized to participate in the workspace according to supported features.
- Coordinating the granting/revoking of permissions and delegating administration at lower scopes.
- Managing organizational, security, integration, and workspace options provided by the account/plan.
- Ensuring the workspace has accountable owners when members change teams, accounts are revoked, or project structures change.
- Auditing access across a broad scope during security incidents or audit requests.

This permission is particularly sensitive because its scope of impact can span multiple projects, repositories, and members. **Do not** use a workspace admin account routinely for day-to-day activities when a work account with lower permissions is sufficient. Strong authentication, periodic reviews, and limiting the number of administrators are essential controls.

### 2.2. Project Admin: Managing Product or Initiative Scope

A project such as `PAY` may include `payments-api`, `payments-web`, and `payments-infra`. A project administrator helps standardize organization and authorization within the product scope:

- Managing project details, purpose, owners, and the catalog of repositories belonging to the project.
- Configuring or coordinating project-level permissions, if supported by features and effective permissions.
- Organizing the workflow for creating/adding repositories to the project, transferring ownership, and maintaining team standards.
- Coordinating with repository admins to ensure branch protection, PR reviews, and CI/CD are applied consistently.

**Do not assume** a project administrator can change every configuration of each repository across all Bitbucket versions/plans. Repository management capabilities, inherited permissions, and integration operations must be verified against the specific mechanism. A user with admin permissions on project `PAY` also does not automatically have admin permissions on project `IDN`.

### 2.3. Repository Admin: Managing a Codebase

A repository administrator focuses on **operating and protecting a specific Git repository**:

- Managing users/groups with access to the repository within system limits.
- Configuring repository settings, the default branch, and repository access permissions.
- Configuring appropriate **branch restrictions** and **merge checks** to reduce unreviewed or untested merges, when permissions and features support them.
- Managing or coordinating PR configuration, Pipelines, webhooks, environment variables, runners, and integrations per organizational policy.
- Assisting with access issues, renaming/transferring ownership, and managing the repository lifecycle when assigned.

A repository admin can perform actions with major impact on **that specific repository**. In particular, the ability to adjust branch protection, deployment credentials, or webhooks must be managed carefully. However, administering `payments-api` does not mean being able to edit workspace members or administer `identity-service`.

## 3. Separating Access Permissions from Working Roles

During reviews, titles such as **developer**, **reviewer**, **tech lead**, or **release manager** describe job functions. They are not necessarily corresponding system permission levels defined by Bitbucket. A reviewer may need to view diffs, comment, and approve, but **being invited as a reviewer does not automatically mean having permission to merge or modify repository settings**.

Common permission levels should be understood by their operational capabilities, noting that names/details at each scope may vary:

| Permission Group | General Purpose | Example Needs | Should Not Be Assumed |
| --- | --- | --- | --- |
| **Read** | View or retrieve repository contents that the user is authorized to access. | Reading code, cloning/fetching, referencing technical documentation. | Can push, configure the repository, or automatically has permission to approve PRs. |
| **Write** | Contribute changes to the repository within allowed limits. | Pushing feature branches, creating PRs, amending commits. | Can push to protected branches, merge when checks are incomplete, or change repository permissions. |
| **Admin** | Manage settings and permissions within the **granted scope**. | Administering assigned repo or project/workspace settings. | Becoming admin at all levels, being allowed to bypass all merge rules, or holding business approval authority for releases. |

**Example:** A developer has `write` permission on `payments-api` but is denied when pushing to `main`. This may be **policy-compliant behavior** because the `main` branch has branch restrictions requiring changes via PR, not a sign of missing workspace admin permissions.

When evaluating permissions on Bitbucket, separate four questions:

1. Is the user **authenticated** with a valid account, SSH key, or credential?
2. Does the user/group have **repository access permissions** from valid grant sources?
3. Is the specific action subject to **branch restrictions** or **merge checks**?
4. Does the user have permission to **manage settings** at the exact scope where the change is needed?

A “yes” answer at an earlier step **does not substitute** for the conditions at later steps.

## 4. Effective Permissions: Individual, Group, Project, and Repository

You should not look at a single line saying “the user has write permission” and conclude they can do everything. Effective permissions are typically influenced by multiple sources:

- **Membership and groups:** a user may belong to multiple groups with different permissions.
- **Workspace- or project-level permissions:** may grant access down to repositories via supported mechanisms.
- **Permissions granted directly to the repository:** may differ from what the administrator thinks the user has.
- **Permissions via tokens, SSH keys, access keys, or service accounts:** automated task identities must be evaluated separately from personal accounts.
- **Operation constraints:** branch restrictions, PR status, merge checks, and deployment permissions can block an action even when the user can read/write the repository.

The combination and precedence of permissions depend on Bitbucket Cloud/Data Center, configuration, version, and permission type. **Do not invent an additive rule like “being a project admin definitely makes you a repo admin”**. Check effective permissions in the UI/workflow of the platform in use and test the appropriate action with a representative identity.

### 4.1. Example of Determining Effective Permissions

The `Payments Developers` group is permitted to contribute to `payments-api`. The `Payments Maintainers` group is responsible for configuring and protecting the repository. Member An has write permission via the development group; Binh is responsible for repository configuration administration; Cuong manages workspace groups and members.

| Person | Job Responsibility | Required Permission Scope | Expected Actions |
| --- | --- | --- | --- |
| **An** | Developer | Read/write on assigned repositories. | Create branches, push valid changes, open PRs. |
| **Binh** | Maintainer/repository admin | Administer `payments-api` within appropriate scope. | Adjust branch restrictions and repository settings per workflow. |
| **Cuong** | Workspace admin | Administer `acme-engineering`. | Manage members/groups and workspace-level policies. |
| **Dung** | Reviewer from security team | View access and necessary review capabilities, per configuration. | Read PRs, comment, and approve when permitted; no need to edit workspace settings. |

If An is asked to update merge checks, the owner should consider having Binh perform it, or grant **sufficiently narrow permissions** per policy rather than elevating An to workspace admin. If Cuong is a workspace admin, that role does not automatically replace a reviewer's responsibility in evaluating a specific PR.

### 4.2. Branch Restrictions and Merge Checks Are Not Admin Permissions

Three mechanisms are frequently confused:

| Mechanism | What Does It Control? | Example |
| --- | --- | --- |
| **Repository permissions** | Who can read, contribute to, or manage the repository. | The `Payments Developers` group has write permission. |
| **Branch restrictions** | Who can push/merge or perform actions on branches matching a rule, per configuration capabilities. | Only designated users can operate directly on `main`. |
| **Merge checks** | Conditions a PR must satisfy to merge, with enforcement depending on feature/plan. | Require approvals, resolve tasks, and passing builds. |

**Approval** is a review sign-off; **merge permission** is the operational capability; **merge check** is a workflow condition. A PR with two approvals may still not be mergeable due to missing permissions, incomplete tasks, a failing pipeline, or branch restrictions. Conversely, someone with administrative permissions should not assume they can bypass the workflow: check whether checks are warnings or enforced in the actual service plan.

## 5. Permission Comparison Table by Operation

The table below serves as **guidance for assigning responsibilities**, not a fixed permission table applicable verbatim to every Bitbucket version:

| Task | Workspace admin | Project admin | Repository admin |
| --- | --- | --- | --- |
| Manage workspace-wide members and groups | **Primary administrative scope** | No workspace-wide permission from this role alone. | No workspace-wide permission from this role alone. |
| Create or configure projects | According to granted workspace permissions. | Manage assigned project; creating other projects requires appropriate permissions. | Does not inherently create/administer other projects. |
| Manage permissions at project `PAY` level | Per workspace policy and permissions. | **Primary administrative scope** if supported by features. | Does not inherently administer project permissions. |
| Manage permissions for repository `payments-api` | Can perform if effective permissions and policy allow. | May be allowed via project permissions; verify. | **Primary administrative scope** of the assigned repository. |
| Edit branch restrictions / merge checks | Requires effective configuration permission on the repository. | May require corresponding repository permissions. | Typically part of repository administration tasks when granted. |
| Edit pipeline, webhook, runner, or secret | Depends on integration scope, repo/workspace permissions, and CI/CD policy. | Does not inherently control all runners or deployments. | Only settings within granted permissions; may coordinate with DevOps. |
| Clone/commit/push/approve/merge | Depends on repo permissions, branch, and workflow. | Depends on repo permissions, branch, and workflow. | Depends on corresponding policies; **admin does not mean review passed**. |

When one person is both a workspace admin and a developer, technical permissions may coexist. However, the organization should clearly define **who creates changes, who reviews, and who approves exceptions**, avoiding a situation where a single individual changes a policy and merges sensitive changes without an audit trail.

## 6. Designing Authorization Based on the Least Privilege Principle

The **least privilege** principle requires each individual or automated account to receive only the necessary permissions, within the necessary scope, and for the necessary duration. This is the default approach when scaling Bitbucket across multiple teams.

### 6.1. Decisions to Finalize First

1. **Classify resources:** which repositories contain standard code; which repositories contain IaC, deployment configs, sensitive data, or shared components.
2. **Identify owners:** who is accountable for the workspace, projects, and each repository; who receives CI/CD alerts and who handles permission requests.
3. **Separate job groups:** read-only groups, development groups, maintainers, administrators, and automated accounts.
4. **Grant by group:** prioritize granting permissions to centrally managed groups, limiting hard-to-track individual grants.
5. **Protect branches:** define PR workflows, independent reviewers, testing, and merge policies for `main` or release branches.
6. **Verify effective permissions:** test with representative identities from each group, including scenarios with read access but no edit or merge rights.
7. **Record and review:** log the permission request approver, reason, expiration if applicable, and periodically revoke unneeded permissions.

### 6.2. Illustrative Authorization Matrix

For workspace `acme-engineering`, project `PAY`, and payment repositories:

| Group | Scope | Expected Permission Level | Rationale |
| --- | --- | --- | --- |
| `Workspace Owners` | Workspace `acme-engineering` | Workspace administration | Manage groups, members, and global settings. |
| `PAY Project Maintainers` | Project `PAY` | Project administration if supported | Manage structure and project-level permissions. |
| `PAY API Maintainers` | Repository `payments-api` | Repository administration | Configure branches, integrations, and repo protection. |
| `PAY Developers` | Repositories requiring contribution | Write | Create branches, push, and open PRs. |
| `Security Reviewers` | Repositories with PRs needing review | Appropriate view and review permissions | Evaluate security changes without needing workspace-wide admin rights. |
| CI/CD Accounts | Relevant repos and environments | Minimal permissions for tasks | Authorized build/test/deploy, avoiding broad admin rights. |

This matrix is a **policy proposal**, not something enforced simply by naming groups. Check existing grant mechanisms at each level and review features of the Bitbucket version in use. Do not assume `read` permission is always sufficient for every approve/comment button.

### 6.3. Automated Accounts Also Need Permission Management

Bitbucket Pipelines, runners, webhooks, integrations, and bots may use access tokens, SSH keys, environment variables, and service accounts. For these identities, you must:

- Identify the owner and the credential revocation/rotation process.
- Limit token/key scope to required operations; do not grant workspace admin just to run a `git clone` step.
- Scope sensitive deployment variables to the appropriate environment and job; avoid printing secrets to logs.
- Control who can edit `bitbucket-pipelines.yml`, runners, and webhook endpoints because such changes can expose credentials or external systems.
- Review bot permissions when a team stops using an integration or moves a repository to another project/workspace.

Permission to run a pipeline and permission to edit pipeline settings **are not necessarily at the same level**. Evaluate them separately based on the platform and organizational deployment setup.

## 7. Procedure for Checking Permissions in the Bitbucket Cloud UI

The following screens are indicative; locations and menu labels may change. The person checking must have authority to view the corresponding settings.

### 7.1. Start from the Right Resource

1. Confirm the active workspace, e.g., `acme-engineering`, avoiding accidental changes in a personal workspace.
2. Locate the project, e.g., `PAY`, then the specific repository, e.g., `payments-api`.
3. Note the **account/group**, **desired action**, and **target resource** before investigating the cause.
4. Open **Workspace settings**, **Project settings**, or **Repository settings** matching the scope to be checked.
5. Locate the corresponding member, group, or access management sections; record permissions granted directly, via groups, and from higher levels if supported.
6. If the action involves push/merge, also inspect **branch restrictions**, **merge checks**, and PR status.

**Example request:** “The `PAY Developers` group needs to push branch `feature/PAY-142-refund` to `payments-api`, but must not push directly to `main`.” This is a **repository and branch** request. Simply check whether the group has write access and whether branch rules match expectations; there is no default reason to grant workspace admin permissions.

### 7.2. Verify Using Appropriate Operations

A read-only Git command can help distinguish network/authentication issues from repository access:

```bash
# Replace workspace and repository with real values in your environment.
git ls-remote git@bitbucket.org:acme-engineering/payments-api.git HEAD
```

The command returns repository reference information if read permission is present and SSH is configured properly. It **does not prove** the user can push, approve PRs, merge, or configure the repository. For write permissions, test on a **permitted test branch** following team workflow; do not test pushing to `main` by attempting to disable branch restrictions.

When the UI shows group permissions are correct but the user still cannot perform the task, cross-check the account name, group membership, workspace/repository, grant source, and operation restrictions. Do not elevate to admin before finding the blocking condition.

## 8. Practical Scenarios: Three Access Requests

### Scenario A — A Developer Needs to Create a Pull Request

Minh just joined the `Payments` team and needs to fix an API bug in `payments-api`. Minh only needs read/contribute capability for the repository per policy; Minh creates a feature branch, pushes, and opens a PR. If `main` blocks direct pushes, that is **correct behavior**, and the workflow is to submit a PR for testing and review.

**Decision:** Grant repository permissions via the developer group and verify branch/PR creation capability. Do not grant workspace admin or project admin to resolve coding tasks.

### Scenario B — Tech Lead Needs to Standardize Policies Across Multiple Repositories

Lan is responsible for project `PAY` consisting of `payments-api`, `payments-web`, and `payments-infra`. Lan needs to manage the project catalog and coordinate branch protection policies. Project admin permission may fit work within the `PAY` scope; for repository-specific settings, verify whether project permissions allow those actions or if additional grants/delegation to a repository admin is required.

**Decision:** Assign permissions within the project and necessary repositories, checking effective permissions before operating. Do not grant admin rights for project `IDN` or the entire workspace if Lan does not need them.

### Scenario C — IT Needs to Revoke Access for an Exiting Employee

A departing user participated in multiple projects and groups. Removing permissions on a single repository is insufficient if access is still granted through other groups, the workspace, or integration credentials. The workspace administrator and identity team must coordinate to disable organizational access and audit related groups, tokens, SSH keys, and automated accounts per procedure.

**Decision:** Handle at the organization/workspace level and verify grants at projects/repositories; retain evidence of permission revocation. A single repository administrator should not assume removing one local grant completes the entire offboarding.

## 9. Common Authorization Errors and Diagnostics

| Symptom | Possible Cause | Correct Check Step |
| --- | --- | --- |
| Can view repository but cannot push a feature branch. | Read-only access, wrong account/key, or branch restriction. | Check user/group write access and branch restrictions. |
| Can push feature branch but blocked from pushing `main`. | The `main` branch is protected. | Create a PR and confirm policy instead of requesting workspace admin. |
| PR approved but Merge button is disabled. | Missing merge permission, incomplete tasks, failed CI check, or branch rule. | Check PR notices, branch restrictions, merge checks, and permissions. |
| Invited as reviewer but cannot approve. | Insufficient review/read permission or PR settings restrict action. | Check effective permissions and reviewer workflow for the version in use. |
| Repository admin cannot add users to workspace. | Account only has repository admin scope. | Escalate request to workspace admin; avoid over-granting beyond need. |
| Project admin cannot edit a webhook or runner. | Setting resides at repository, workspace, or another CI scope. | Identify **where the setting is stored** and its corresponding permissions. |
| User can still view code after direct permission removal. | Still has permissions via group, project/workspace level, token, or another credential. | Audit all grant sources and the identity being used. |
| A bot can deploy to production even though developers cannot. | Bot or runner has independent credentials and environment scope. | Check tokens/keys, deployment permissions, and pipeline owner. |

**Troubleshooting principle:** Verify identity → identify resource → check direct/group/inherited permissions → check branch and PR restrictions → adjust to exact minimum scope → retest. Avoid “quick fixes” by granting broad admin rights and forgetting to revoke them.

## 10. Recommended Practical Exercise

Suppose an organization has workspace `acme-engineering`, project `PAY`, and three repositories: `payments-api`, `payments-web`, and `payments-infra`. You need to design permissions for five groups: `Workspace Owners`, `PAY Project Maintainers`, `PAY API Maintainers`, `PAY Developers`, and `Security Reviewers`.

**Tasks to perform in an authorized test environment:**

1. Draw a scope diagram of the three levels, clearly noting who administers the workspace, project, and each repository.
2. Assign `PAY Developers` sufficient permissions to read code, create feature branches, and open PRs, while preventing direct pushes to `main`.
3. Designate who has permission to edit branch restrictions and merge checks for `payments-api`; confirm this person does not need workspace-wide admin rights.
4. Design a review workflow with independent reviewers, a test pipeline, and merge conditions suited to environment capabilities.
5. Test using at least two representative identities: one developer and one maintainer. Verify actions that are **allowed** and **intentionally blocked**.
6. Document differences if the UI/plan in use does not support a specific permission level or merge check; propose an equivalent control approved by the organization.

**Expected outcome:** You can explain why a developer does not need admin, why a repository admin is not necessarily a project/workspace admin, and why a valid PR must still satisfy merge permissions and check conditions before integration.

## 11. Secure Authorization Checklist

**Before granting permissions**

- [ ] Identified the identity, target resource, and required tasks.
- [ ] Distinguished workspace, project, and repository permissions.
- [ ] Prioritized groups over mass individual grants.
- [ ] Selected the lowest permission sufficient to perform the job.
- [ ] Evaluated sensitive repositories, CI/CD secrets, and deployment permissions.

**After granting permissions**

- [ ] Verified effective permissions across relevant grant sources.
- [ ] Tested read/write on permitted branches and confirmed branch protection works.
- [ ] Checked PRs, reviewers, merge checks, and corresponding pipeline statuses.
- [ ] Recorded the approver and permission owner.
- [ ] Established a review/revocation process when personnel or needs change.

**When exceptions are needed**

- [ ] Clear justification, scope, approver, and expiration date exist.
- [ ] Minimized accounts with broad admin rights or shared credentials.
- [ ] Logged operations on critical branches/repositories for traceability.
- [ ] Revoked temporary permissions and conducted post-incident reviews.

## 12. Key Takeaways

In Bitbucket Cloud, a **workspace admin** manages the high-level collaboration space; a **project admin** manages an assigned project scope; a **repository admin** manages settings for a specific repository. **Read/write/admin** permissions are system permissions within each scope; **developer/reviewer/maintainer** roles are job responsibilities and do not automatically replace Git permissions or merge policies. To know what someone can do, evaluate effective permissions, branch restrictions, merge checks, and related CI/CD settings. Designing least-privilege access, prioritizing groups, and testing allowed/blocked actions help teams collaborate and release code more securely.
