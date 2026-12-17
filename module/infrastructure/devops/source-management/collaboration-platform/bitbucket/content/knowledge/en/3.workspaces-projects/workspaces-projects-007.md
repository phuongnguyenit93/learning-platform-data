# Project-Level Default Configurations and Checking Impacts on Repositories

In Bitbucket Cloud, a project is the organizational layer sitting between workspace and repository. Administrators can set access permissions, branch restrictions, a branching model, default reviewers, and a merge strategy at the project level so multiple repositories follow a consistent workflow.

However, **not every project setting is applied in the same way**. Project permissions and project branch restrictions apply across repositories in the project; default reviewers are added to pull requests per project and repository rules; merge strategy is reflected automatically on new repositories, whereas repositories added later must explicitly inherit project settings. Failing to distinguish these behaviors can lead a team to think all repositories are protected while some older repositories still use their own configurations.

This lesson focuses on Bitbucket Cloud Projects. You will configure defaults, identify which repositories are affected, check repository-level exceptions, and verify permissions and pull request workflows after changes.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the workspace → project → repository relationship in Bitbucket Cloud.
2. Distinguish project details settings from configurations that affect repositories.
3. Describe how project permissions apply to existing repositories and new repositories.
4. Select the right Admin, Create, Write, and Read permissions for users/groups.
5. Configure default reviewers and verify reviewers are added to pull requests.
6. Configure a branching model at the project level and understand the role of branch types.
7. Configure branch restrictions by branch name or pattern.
8. Distinguish branch permissions from merge checks and understand Premium plan requirements.
9. Configure project merge strategy and identify which repositories must inherit project settings.
10. Verify the impact of project-level defaults on existing repositories, new repositories, and repositories moved into the project.
11. Detect duplicate configurations or exceptions at the repository level.
12. Plan changes, test, and save evidence before rolling out broadly.

## 2. Workspace, Project, and Repository Structure

A workspace can contain multiple projects; each project groups repositories sharing a product, development team, or workflow.

```mermaid
flowchart TD
    W["Workspace: acme-engineering"] --> P1["Project: PAYMENTS"]
    W --> P2["Project: IDENTITY"]
    P1 --> R1["payments-api"]
    P1 --> R2["payments-web"]
    P1 --> R3["payments-infra"]
    P2 --> R4["identity-api"]
    P2 --> R5["identity-ui"]
```

| Level | Role | Example |
| --- | --- | --- |
| Workspace | Organizational boundary, members, groups, and projects. | `acme-engineering` |
| Project | Groups related repositories and applies certain shared rules. | `PAYMENTS` |
| Repository | Stores Git history, branches, tags, pull requests, and repo-specific configs. | `payments-api` |

A project is not a repository and does not hold a shared Git history. Each repository still has its own source code, branches, pull requests, and settings. Projects help govern multiple repositories under shared policies.

## 3. Classifying Project Settings by Impact Scope

This is the most critical part when checking impacts on repositories.

| Project-level configuration | Primary impact | Check individual repositories too? |
| --- | --- | --- |
| Project permissions | Grants permissions on existing and new repositories in the project. | Yes, to detect additional workspace/repository permissions. |
| Project branch restrictions | Applies branch permissions and merge settings to all repositories in the project. | Yes, to find duplicate rules, pattern overlaps, and exceptions. |
| Default reviewers | Automatically adds reviewers to PRs in project repositories, unless repository settings specify otherwise. | Yes, to verify repo-specific reviewers and sufficient member permissions. |
| Branching model | Defines branch types, naming conventions, and project development/production branches. | Yes, to verify each repo's actual branch workflow. |
| Project merge strategy | Reflected on repositories newly created in the project; repositories added later must inherit project settings. | **Mandatory** to check repositories moved into the project. |
| Delete source branch by default | Sets the default option for new PRs when merging. | Yes; existing PRs do not automatically pick up the new default. |
| Project details/privacy | Changes project name, key, description, avatar, and visibility. | Yes, to confirm repository visibility and paths. |

Do not rely on a blanket statement like "project settings automatically apply to all repositories." Each setting type has a different scope and timing of application; consult the table and Atlassian documentation for each setting type.

## 4. Project Details and Privacy

Project details define how the project appears and is seen within the workspace.

Common fields:

- **Name:** display name in menus and dashboards.
- **Key:** project identifier used in URLs and breadcrumbs.
- **Description:** describes the goal or scope of the project.
- **Privacy:** whether the project is public or private.
- **Avatar:** display icon.

UI path:

1. Open the project.
2. Select **More actions (…) → Settings** next to the project name.
3. Select **Project details**.
4. Update the fields to change and select Save.

### Public and Private Projects

| Project type | Behavior |
| --- | --- |
| Private project | Only workspace members and authorized users see project details/name. Private projects can only contain private repositories. |
| Public project | Project is publicly visible. Repositories inside can still be private and do not expose source code to everyone. |

**A public project does not mean every repository in the project is public.** Repositories have their own privacy setting. Conversely, you cannot move a public repository into a private project via the Add repositories to a project flow; address repository visibility first.

When changing a project name or key, notify teams using bookmarks, URLs, automation, or documentation linking to the project. After the change, verify breadcrumbs and URLs of related repositories.

Sources: [Create a project](https://support.atlassian.com/bitbucket-cloud/docs/create-a-project/), [Updating project details](https://support.atlassian.com/bitbucket-cloud/docs/updating-project-details/), [Add repositories to a project](https://support.atlassian.com/bitbucket-cloud/docs/add-repositories-to-a-project/).

## 5. Project Permissions: Permissions Applied to Repositories

Project permissions allow administrators to grant permissions to users or groups across all repositories in a project without adding people one by one to each repository.

Bitbucket Cloud has four hierarchical permission levels:

| Permission | Capabilities | Scope to note |
| --- | --- | --- |
| **Admin** | Administer the project and repositories in the project; change settings and permissions. | Highest privilege; grant only to true administrators. |
| **Create** | Create repositories in the project and hold Write permission on project repositories. | Not merely repo-creation rights; also includes Write. |
| **Write** | Access, edit, and create content on repositories in the project. | Suitable for developers who need to push code. |
| **Read** | Read repository contents. | Suitable for reviewers or users who only need to view code. |

Higher permissions encompass lower ones: Admin includes Create, Write, Read; Create includes Write and Read.

### Example Permission Groups

| Group | Suggested permission | Reason |
| --- | --- | --- |
| `payments-maintainers` | Admin | Administer project and repositories. |
| `payments-developers` | Write | Push code and collaborate on repositories. |
| `payments-readers` | Read | Read source and follow the project. |
| `payments-repo-creators` | Create, only when needed | Allowed to create repositories and also holds Write on project repos. |

Do not grant Create just because someone needs to create one test repository. Because Create includes Write across repositories in the project, evaluate permission scope before granting it.

### Configuring Project Permissions

1. Open **Projects → View all projects**.
2. Select the project to manage.
3. Select **More actions (…) → Settings**.
4. Under **General**, select **Project permissions**.
5. Select **Add users or groups**.
6. Choose the user/group and permission level.
7. Select Confirm.

Repository admins can see inherited project permissions but cannot edit those permissions from repository settings.

Source: [Configure project permissions for users and groups](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/).

## 6. Checking Effective Permissions: Workspace, Project, and Repository

When someone says "removed from the project but can still access the repository," check every source of permissions.

A user may receive permissions from:

- Workspace membership or groups.
- Project permissions.
- Repository-specific permissions.
- Access via another workspace group or sharing mechanism.

Removing a user/group from a project **does not automatically** remove them from the workspace and does not remove permissions granted directly at the repository level.

### Workflow to Audit a User

1. Open workspace settings and check which groups the user belongs to.
2. Open project settings → Project permissions to view inherited permissions.
3. Open repository settings → User and group access to view repo-specific permissions.
4. Check whether the user receives permissions through multiple groups.
5. Check whether the repository is public.
6. Test with a test account having the same group memberships or use View Access if available.
7. Record all permission sources before making changes.

| Symptom | Where to check |
| --- | --- |
| User can still clone after removal from project | Workspace permissions, repository-specific permissions, public repository. |
| User has Write even though project only grants Read | Repo-specific permission or another group. |
| New repository has more accessors than expected | Project permissions and group memberships. |
| Repository admin cannot edit a project permission | That permission is inherited from the project; edit in project settings. |

Do not conclude effective permissions merely by looking at one row in Project permissions. Always check both workspace and repository-level grants.

Sources: [Configure project permissions for users and groups](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/), [Grant access to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/).

## 7. Project-Level Default Reviewers

Default reviewers allow project admins to pick members who will automatically be added to pull requests in repositories belonging to the project.

For example, project `PAYMENTS` might add:

- A reviewer from the platform team to check architecture.
- A reviewer from the security team to review sensitive changes.
- A maintainer responsible for code standards.

### Configuration

1. Open project → **More actions (…) → Settings**.
2. Under **Pull Requests**, select **Default reviewers**.
3. Select **Add reviewers**.
4. Choose workspace members to add by default.
5. Save changes.

Default reviewers must be members of the workspace containing the project and should have at least Read permission on the project.

### Impact on Repositories

- Reviewers are added automatically to PRs in project repositories.
- Repository settings can specify their own default reviewers and alter default application behavior.
- Being added as a reviewer does not mean the PR is approved.
- Default reviewers do not replace branch restrictions or merge checks.

After configuring, create new PRs in at least two different repositories to confirm the reviewer list. Check repositories with separate reviewer settings individually to avoid mistakenly thinking the project setting is broken.

Source: [Add default reviewers to a project](https://support.atlassian.com/bitbucket-cloud/docs/add-default-reviewers-to-a-project/).

## 8. Project-Level Branching Model

A branching model helps repositories in a project use consistent naming conventions and branch roles.

Path:

1. Open project → **More actions (…) → Settings**.
2. Under **Workflow**, select **Branching model**.
3. Choose branch types and appropriate prefixes.
4. Define the development and production branches.
5. Save.

According to Atlassian documentation, only workspace admins can configure the branching model.

### Common Branch Types

| Branch type | Purpose | Example prefix |
| --- | --- | --- |
| Development | Integration branch for development work. | `main`, `develop` |
| Production | Branch used for releases. | Per workflow |
| Feature | Developing features. | `feature/` |
| Release | Preparing and maintaining release versions. | `release/` |
| Bugfix | Fixing bugs on release branches. | `bugfix/` |
| Hotfix | Urgent fixes on the production branch. | `hotfix/` |

The branching model helps Bitbucket recognize branch types and suggest source/target branches when creating branches or PRs. It does not automatically rename all existing branches in Git.

### Delete Source Branch by Default

A project admin can set deleting the source branch after PR merge as the default:

- **Off:** the delete branch checkbox is unchecked by default.
- **On:** the delete branch checkbox is checked by default.

The person merging can still override the choice in the merge dialog.

Notes:

- This change only sets the default for **newly created PRs** after enabling.
- It does not affect previously existing PRs.
- It does not apply to branches forbidden from deletion by branch permissions.
- It can be configured separately at the repository level.

Source: [Configure a project's branching model](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branching-model/).

## 9. Project Branch Restrictions

Project branch restrictions allow applying branch permissions and merge settings across all repositories in the project.

Policy examples:

- Only release maintainers can push directly to `main`.
- Developers can create feature branches but cannot merge directly into `main`.
- Release branches can only be merged by the release team.
- Pull requests must meet review and build conditions.

### Configuration

1. Open **Projects → View all projects**.
2. Select the project.
3. Select **More actions (…) → Settings**.
4. Select **Branch restrictions**.
5. Select **Add a branch restriction**.
6. Choose branch name, branch type, or pattern.
7. Configure write/merge access and merge settings.
8. Save.

### Branch Name and Branch Pattern

| Rule | Matching branches | Meaning |
| --- | --- | --- |
| `main` | Only the main branch | Rule protecting the primary integration branch. |
| `release/*` or equivalent pattern | Release branches | Limits who can push/merge into releases. |
| `PROJECT-*` | `PROJECT-1234`, `PROJECT-new` | Rule for branches with work-item keys. |
| Branch type `release` | Branches recognized as release type | Applied per branching model. |

Carefully verify patterns before saving. A `*` rule can match more broadly than intended; if there is also a rule for `main`, both restrictions may apply to `main`.

### Rule Precedence and Overlap

Atlassian describes several precedence rules in branch permissions:

- DENY overrides ALLOW.
- Branch-specific rules can behave differently from general permissions not tied to a branch.
- Overlapping rules must be evaluated together; do not inspect only the most specific rule.

Therefore, when a user cannot push, inspect all restrictions matching that branch rather than looking solely at a single `main` rule.

Source: [Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/).

## 10. How Do Branch Permissions and Merge Checks Differ?

These two groups of settings are often configured together yet control different aspects.

| Setting | Question controlled | Example |
| --- | --- | --- |
| Branch permissions/restrictions | Who is allowed to push or merge into a branch? | Only release maintainers can merge into `main`. |
| Merge checks | Which conditions must be met before merging a PR? | At least two approvals and a passing build. |

Merge checks can verify:

- Minimum number of approvals.
- Approvals from default reviewers.
- No reviewers requesting changes.
- No unresolved PR tasks.
- Number of successful builds on the latest commit.
- Commit distance behind the destination branch.
- Resetting Changes requested status when the source branch changes.
- Enabling automatic merge when builds succeed.

### Note on the Premium Plan

Some merge checks may show warnings on non-Premium plans while still allowing users to merge. Blocking merges when checks are unmet and several advanced review conditions require Bitbucket Premium.

Do not write in internal documentation that "merge check enabled" automatically means merges are blocked. Check the specific plan and enforcement options.

Source: [Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/).

## 11. Project Merge Strategy

The merge strategy determines how Git commit history is formed when a pull request is merged into a repository.

Project admins can set the default merge strategy at the project level:

1. Open project → **More actions (…) → Settings**.
2. Under **Workflow**, select **Merge strategies**.
3. Select **Default merge strategy**.
4. Save.

### Common Merge Strategies

| Strategy | History outcome |
| --- | --- |
| Merge commit | Creates a merge commit showing the joining of two branches. |
| Fast-forward | Moves the branch pointer when the target has not diverged. |
| Rebase, merge | Rebases source commits onto target, then creates a merge commit. |
| Rebase, fast-forward | Rebases source, then fast-forwards target. |
| Squash | Combines source commits into one commit when merging. |
| Squash, fast-forward only | Squashes and only accepts if fast-forward is possible. |

Choose a strategy based on how the team wants to read history, trace commits, and revert changes. No single strategy fits every repository.

### Difference Between New Repositories and Added Repositories

This is an easily overlooked detail:

- Repositories **created inside the project** reflect the project merge strategy.
- Repositories **added/moved into the project later** need you to open repository settings and choose to inherit project settings to receive the project merge strategy.

Therefore, when moving a repository from another project or adding an older repository to a project, do not assume the merge strategy automatically switches to the new project's setting.

Sources: [Set up a merge strategy for a project](https://support.atlassian.com/bitbucket-cloud/docs/set-up-a-merge-strategy-for-a-project/), [Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/).

## 12. When Project Settings and Repository Settings Differ

Some settings have clear inheritance behavior, some apply simultaneously, and some can be configured individually at the repository level.

| Case | How it behaves |
| --- | --- |
| Project permissions | Shown on the repository as inherited permissions; edited at the project. |
| Project branch restrictions | Applied to all repositories in the project; check for duplicate rules and stricter restrictions. |
| Default reviewers | Applied per project; repository settings may specify differently. |
| Project merge strategy | New repos receive the default; added repos must inherit project settings. |
| Branch deletion default | Sets default for new PRs; repo/branch permissions may limit behavior. |
| Repository privacy | Checked per repository; a public project does not automatically make all repos public. |
| Repository-specific permissions | May exist outside project permissions; must be checked when revoking access. |

### Example: Project Restriction Cannot Be Loosened by a Repository Setting

Suppose a project has a restriction allowing only the `release-maintainers` group to merge into `main`. A repository admin creates a repository-level rule allowing everyone to merge into `main`.

Do not assume the repository rule overrides the project rule. Atlassian explains that project-level and repository-level branch restrictions/merge checks are not a simple parent-child override; the stricter rule can still apply. Check the effective rule and test with a representative user.

Source: [Cannot override project level merge check at Repository level](https://support.atlassian.com/bitbucket-cloud/kb/cannot-override-project-level-merge-check-at-repository-level/).

## 13. Adding an Existing Repository to a Project

A repository must belong to the same workspace before being added to a project.

You can add from the new project via **Add existing repositories**, or move the repository through repository settings:

1. Open the repository.
2. Select **More actions (…) → Settings**.
3. In repository details, select the target project.
4. Select **Save repository details**.
5. Reopen the repository and verify the project breadcrumb.

If the repository is public, it cannot be moved directly into a private project. Evaluate visibility and access permissions before moving.

### Post-Move Repository Checklist

- Confirm the repository appears in the target project.
- Verify project permissions have taken effect.
- Check whether project branch restrictions match existing branch names.
- Verify default reviewers on a new PR.
- Open repository merge strategy and enable inheriting project settings if needed.
- Check branching model and delete-source-branch default.
- Check repository-specific permissions, webhooks, Pipelines, and integrations.

Source: [Add repositories to a project](https://support.atlassian.com/bitbucket-cloud/docs/add-repositories-to-a-project/).

## 14. Creating a New Repository in a Project

When creating a repository, select the right workspace and project from the start:

1. Select **Create → Repository**.
2. Select the workspace.
3. Select the project in the Project dropdown.
4. Name the repository.
5. Keep it private unless public access is required.
6. Select Git as the version control system if appropriate.
7. Select Create.

When a project is already in use, creating the repository directly in the project allows relevant project defaults to apply according to each setting's mechanism.

After creation, check:

- Project permissions.
- Branch restrictions.
- Branching model.
- Default reviewers.
- Merge strategy.
- Repository privacy.
- Repository-specific exceptions.

Source: [Create a repository in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository-in-bitbucket-cloud/).

## 15. Verifying Impact on Each Repository

Do not just observe that project settings are saved. Verify the effective outcome at the repository level.

### Verification Matrix

| Check | New repository | Existing repository in project | Newly moved-in repository |
| --- | --- | --- | --- |
| Project permissions | Yes | Yes | Yes |
| Project branch restrictions | Yes | Yes | Yes |
| Default reviewers | Test a new PR | Test a new PR and repo-specific settings | Test a new PR and repo-specific settings |
| Branching model | Check branch type/prefix | Check existing workflow | Check branch model and naming |
| Merge strategy | Project default is reflected | Check current state | Must inherit project settings |
| Delete branch default | Test a new PR | Do not assume old PRs change | Test a new PR after moving |

### Testing with Test Accounts

Use one representative account for each group:

- Read-only user: can clone/fetch but cannot push.
- Developer: can push a feature branch but cannot merge directly into protected branches.
- Maintainer: holds appropriate administrative permissions.
- External collaborator: only has access to designated repositories, if any.

Create a test pull request and verify reviewers, merge strategy, merge checks, and the delete source branch option. Do not use a single admin account to verify all behaviors, because an admin may bypass or fail to reflect regular user restrictions.

## 16. Baseline Configuration Example for the PAYMENTS Project

Suppose workspace `acme-engineering` has project `PAYMENTS`, containing three repositories:

- `payments-api`
- `payments-web`
- `payments-infra`

The team wants developers to collaborate across all three repositories while protecting the `main` branch.

### Suggested Baseline

| Component | Project configuration | Impact |
| --- | --- | --- |
| `payments-maintainers` | Admin | Administer project and repositories. |
| `payments-developers` | Write | Push code across repos in the project. |
| `payments-readers` | Read | Read source. |
| Default reviewers | Platform reviewer and security reviewer | Auto-added to PRs per project/repo settings. |
| Branching model | `main` as development branch, `release/*` as release workflow | Suggests uniform branch types and names. |
| Branch restrictions | Restrict write/merge on `main` and `release/*` | Protects critical branches across all repos. |
| Merge checks | Require approvals/build checks per plan | Enforces PR conditions. |
| Merge strategy | Squash for feature branch history, or team-agreed strategy | Keeps history consistent on new repos. |

### How to Verify

1. Create a new `payments-api` in the project.
2. Confirm project permissions appear.
3. Create a PR from `feature/payment-status` into `main`.
4. Confirm default reviewers are added.
5. Verify a developer user is blocked from pushing directly to `main` per branch restriction.
6. Check merge checks and build status.
7. Verify the default selected merge strategy.
8. Add an existing repository to the project and confirm merge strategy has inherited project settings.

Results must be recorded repository by repository, not as a single generic line "Project baseline applied".

## 17. Example: User Still Has Access After Removal from Project

**Context:** User `contractor-a` was removed from Project permissions but can still clone `payments-api`.

### Investigation

1. Check whether the user is still a workspace member.
2. Check whether the user is in a group granted workspace/repository access.
3. Open repository settings and inspect directly granted permissions.
4. Confirm the repository is not public.
5. Identify the remaining permission source.
6. Revoke at the exact place managing that permission and re-test with that account.

**Lesson:** Removing a project permission only removes permissions granted by the project; it does not automatically remove workspace membership or repo-specific permissions.

## 18. Example: Existing Repository Does Not Receive New Merge Strategy

**Context:** The project changed its default merge strategy from Merge commit to Squash. New repositories use Squash, but an older repository still uses Merge commit.

### Investigation

1. Open project settings → Merge strategies and confirm the new value.
2. Open the older repository → Settings → Pull request/Merge settings.
3. Check whether the repository is set to inherit project settings.
4. Select inherit project settings if the repository should follow the project default.
5. Open a test PR and verify the default strategy.

**Lesson:** Project merge strategy is automatically reflected on newly created repositories; repositories added to the project need to be configured to inherit project settings.

## 19. Example: New Repository Fails to Create Default Branch

Certain project-level branch restrictions can prevent the repository creator from writing to the initial default branch.

If a new repository fails to create its default branch:

1. Open Project settings → Branch restrictions.
2. Check restrictions applying to the expected default branch name.
3. Confirm the user creating the repository has the required write access under that restriction.
4. Check whether a branch pattern is overly broad, such as `*`.
5. Adjust the rule in a test environment or via the change process.
6. Create a new repository and verify the default branch is created.

Source: [No default branch is generated when creating a repository in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/no-default-branch-is-generated-when-creating-a-repository-in-bitbucket-cloud/).

## 20. Tracking Project Setting Changes via Audit Log

When multiple project admins manage a project together, an audit trail helps identify who changed a setting and when.

Bitbucket Cloud events that may be recorded:

- Created/updated/deleted project.
- Updated project branching model.
- Updated project merge strategy.
- Updated project pull request setting.
- Updated project member/group permission.
- Updated repository branch restrictions.
- Updated repository permissions.
- Moved repository to another project.

When investigating an unexpected change:

1. Identify when the impact started.
2. Search for audit events near that timestamp.
3. Identify the actor and modified target.
4. Cross-reference with change requests.
5. Check affected repositories.
6. Restore the previous setting if approved and evidenced.

Source: [Audit log activities database](https://support.atlassian.com/security-and-access-policies/docs/audit-log-activities-database/).

## 21. Runbook for Rolling Out Project Defaults

Execute in order to reduce risk:

1. **Inventory:** list repositories in the project, privacy, admins, groups, branch names, reviewers, and merge strategies.
2. **Finalize baseline:** define permissions, reviewers, branch model, branch restrictions, merge checks, and merge strategy.
3. **Analyze exceptions:** flag repositories needing separate rules due to release, compliance, or operations.
4. **Check plan:** confirm whether required merge check enforcement is supported by the Bitbucket plan.
5. **Pilot:** apply in a sandbox project/repository.
6. **Deploy project settings:** change one group of settings at a time.
7. **Verify repositories:** check new, existing, and newly moved-in repositories.
8. **Verify users:** use Read, Write, and Admin accounts to confirm effective access.
9. **Verify PRs:** create test PRs to inspect reviewers, merge checks, and merge strategy.
10. **Save evidence:** record project, repo, setting, verifier, timestamp, and outcome.
11. **Monitor:** watch for tickets/incidents after changes.
12. **Rollback:** restore recorded settings if critical workflows are impacted.

Do not change many settings simultaneously before testing. When an issue occurs, changing one group at a time pinpoints the root cause faster.

## 22. Pre- and Post-Change Checklist

### Before Configuring

- [ ] Identified the right workspace and project.
- [ ] Have a list of existing repositories in the project.
- [ ] Know which repositories are public/private.
- [ ] Have a list of workspace groups and project members.
- [ ] Reviewed repository-specific permissions.
- [ ] Agreed on branch naming conventions.
- [ ] Identified which branches need protection.
- [ ] Chosen default reviewers with appropriate permissions.
- [ ] Agreed on merge strategy.
- [ ] Confirmed the plan supports merge check enforcement.

### After Configuring

- [ ] Project permissions apply properly to existing and new repositories.
- [ ] No out-of-scope users retain access via workspace/repository permissions.
- [ ] Project branch restrictions match all repositories needing protection.
- [ ] No overly broad or unintentionally overlapping branch patterns.
- [ ] Default reviewers appear on new PRs.
- [ ] Branching model reflects team conventions.
- [ ] Merge strategy is correct on new repositories.
- [ ] Added repositories inherit project merge strategy where needed.
- [ ] Delete source branch default verified on new PRs.
- [ ] Merge checks display/enforce properly per plan.
- [ ] Tested with accounts holding different permission levels.
- [ ] Saved audit/change evidence.

## 23. Hands-On Exercise

**Context:** Workspace `acme-engineering` has project `PAYMENTS`, containing `payments-api`, `payments-web`, and `payments-infra`. The team wants to apply shared rules to protect `main` and standardize pull requests.

### Part A — Designing Permissions

1. Create three groups: `payments-maintainers`, `payments-developers`, and `payments-readers`.
2. Select appropriate permissions for each group.
3. Explain why Create has broader scope than simple repository creation rights.
4. Identify what to check if a user still has access after being removed from the project.

### Part B — Configuring PRs

1. Add two default reviewers at the project level.
2. Create test PRs in `payments-api` and `payments-web`.
3. Confirm reviewers are added automatically.
4. Create a different repository-level default reviewer and observe the behavior.
5. State why adding a reviewer does not mean approval.

### Part C — Branch Protection

1. Configure the branching model for feature/release/hotfix.
2. Create a branch restriction for `main`.
3. Create a rule for `release/*`.
4. Check pattern overlap with `*`.
5. Configure appropriate merge checks and identify the condition requiring Premium to block merges.

### Part D — Checking a Repository Added to the Project

1. Move an existing repository into `PAYMENTS`.
2. Check project permissions and branch restrictions.
3. Check default reviewers.
4. Open repository merge settings and inherit project settings.
5. Create a new PR to confirm the merge strategy.
6. Record which settings do not automatically apply identically.

### Self-Check Questions

1. Where does a project sit in the workspace/project/repository structure?
2. Do project permissions apply to existing repositories or only new ones?
3. How does Create differ from Write?
4. Does removing a user from a project remove workspace membership?
5. Does removing a project permission remove permissions granted directly on a repository?
6. What objects are default reviewers added to?
7. What permission conditions does a reviewer need?
8. Which repositories are affected by project-level branch restrictions?
9. Can `main` and `*` match the same branch?
10. How do merge checks differ from branch permissions?
11. What condition is required for merge checks to actually block a merge?
12. On which repositories is the project merge strategy automatically reflected?
13. What action does an added repository need to receive the merge strategy?
14. How does the branching model help branch naming and PRs?
15. Does the delete source branch default apply retroactively to old PRs?
16. Does a public project require all repositories inside to be public?
17. Can a public repository be moved directly into a private project?
18. What should be checked after changing project defaults?

**Hints:** (1) A project sits inside a workspace and contains repositories; (2) both existing and new repositories; (3) Create creates repos and includes Write across all project repos; (4) no; (5) no; (6) pull requests in repositories belonging to the project; (7) be a workspace member and should have at least Read project permission; (8) all repositories in the project; (9) yes; (10) branch permissions limit who can push/merge, while merge checks verify PR conditions; (11) requires the Premium plan for corresponding enforcement options; (12) repositories newly created in the project; (13) inherit project settings; (14) standardizes branch types/prefixes and dev/prod branches; (15) no, only new PRs; (16) no; (17) no; (18) permissions, restrictions, reviewers, merge strategy, privacy, and test PRs.

## 24. Atlassian Reference Documentation

1. [Configure project settings](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-settings/) — catalog of settings manageable at the project level.
2. [Create a project](https://support.atlassian.com/bitbucket-cloud/docs/create-a-project/) — creating projects and distinguishing public/private.
3. [Configure project permissions for users and groups](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/) — Admin/Create/Write/Read permissions and inherited permissions.
4. [Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/) — branch permissions, patterns, merge checks, and project scope.
5. [Add default reviewers to a project](https://support.atlassian.com/bitbucket-cloud/docs/add-default-reviewers-to-a-project/) — default reviewers on PRs of repositories in a project.
6. [Configure a project's branching model](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branching-model/) — branch types, naming, development/production branches, and delete-source-branch default.
7. [Set up a merge strategy for a project](https://support.atlassian.com/bitbucket-cloud/docs/set-up-a-merge-strategy-for-a-project/) — project merge strategy and repository inheritance.
8. [Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/) — repository-level PR and merge configuration.
9. [Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/) — how merge strategies alter Git history.
10. [Add repositories to a project](https://support.atlassian.com/bitbucket-cloud/docs/add-repositories-to-a-project/) — adding/moving repositories into a project.
11. [Grant access to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/) — workspace groups and access permissions.
12. [Cannot override project level merge check at Repository level](https://support.atlassian.com/bitbucket-cloud/kb/cannot-override-project-level-merge-check-at-repository-level/) — how project and repository merge restrictions apply together.
13. [Audit log activities database](https://support.atlassian.com/security-and-access-policies/docs/audit-log-activities-database/) — project and repository audit events.

## Summary

Project settings help standardize how multiple repositories are managed, but you must understand the exact impact mechanism of each setting type. Project permissions grant access across repositories in the project; branch restrictions apply across all repositories; default reviewers are added to PRs per project/repository rules; the branching model standardizes branch naming and usage; and merge strategy has distinct inheritance rules for new repositories versus moved-in repositories. Verify repository by repository with test accounts and test PRs, cross-reference audit logs, and save a baseline before making changes. Only after verifying effective permissions, branch rules, reviewers, and merge behavior can you conclude that project defaults have been applied properly.
