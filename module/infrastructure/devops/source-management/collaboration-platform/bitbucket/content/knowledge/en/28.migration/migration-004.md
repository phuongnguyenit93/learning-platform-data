# Planning a Bitbucket Server or Data Center Migration to Cloud

## 1. Objectives and Context

Migrating Bitbucket Server or Bitbucket Data Center to **Bitbucket Cloud** is a platform change that affects source code, pull requests, user identities, permissions, CI/CD, integrations, and release workflows. The goal is not merely moving Git repositories into a new workspace. Teams must preserve necessary history, restore permissions for the right people, recreate quality controls, and ensure developers can continue to clone, review, build, and release after cutover.

Atlassian provides the **Bitbucket Cloud Migration Assistant (BCMA)** to migrate repositories, pull requests, and supported related data from Server/Data Center to Cloud. This is Atlassian's recommended method. However, BCMA does not transfer all configurations, Marketplace app data, webhooks, CI secrets, or every repository relationship. The plan must list data to migrate with the tool, data to handle separately, and post-migration verification.

This lesson belongs to the **Migration** chapter of the **COLLABORATION_BITBUCKET** module. The module focuses on Git collaboration, Pull Requests, Pipelines, and Bitbucket security. This lesson helps teams plan the transition from a self-managed environment to the Cloud service while re-establishing workspaces, projects, repositories, access permissions, branch policies, Pipelines, webhooks, runners, and integrations.

After this lesson, you will be able to:

1. Distinguish the goals and responsibilities of the Server/Data Center model versus Bitbucket Cloud.
2. Select an appropriate migration method: BCMA, repository importer, or Git push/API automation.
3. Verify version compatibility, Git version, license/plan, and network prerequisites.
4. Inventory projects, repositories, users, groups, permissions, pull requests, LFS, submodules, apps, and CI.
5. Identify exactly which data BCMA transfers and which data must be handled separately.
6. Design Cloud workspaces, user identities, group mappings, project structures, and repository naming.
7. Prepare a migration trial, pre-migration report, waves, and cutover window.
8. Execute steps to connect Cloud, select users/groups/repositories, and monitor migration progress.
9. Verify Git history, PRs, permissions, LFS, branch rules, and integrations.
10. Recreate Pipelines, runners, secrets, webhooks, merge checks, and default reviewers.
11. Establish rollback plans, old system retention, and post-migration troubleshooting.

> **Scope and Reference Date:** This lesson focuses on migrating Bitbucket Server/Data Center to Bitbucket Cloud, updated per Atlassian documentation checked on **15/12/2026**. BCMA, supported versions, migrated data, and repository limits may change across releases. Example hostnames, workspaces, projects, repositories, quantities, and timings in this lesson are fictional. Before running a production migration, use the exact supported BCMA version and read the pre-migration report for that specific plan.

## 2. Understand Differences Between Server, Data Center, and Cloud

### 2.1. Operating Models

| Model | How It Operates | Key Responsibilities |
| --- | --- | --- |
| **Bitbucket Server** | Legacy self-managed Server architecture product. | Organization operates servers, database, storage, backups, security, and upgrades. |
| **Bitbucket Data Center** | Organization self-operates Bitbucket on its own infrastructure or self-managed cloud; supports clustering. | Organization manages application nodes, database, shared home/Mesh, network, backup/DR, apps, and CI integrations. |
| **Bitbucket Cloud** | SaaS service operated by Atlassian. | Atlassian operates the platform; customer manages workspaces, projects, repositories, users, permissions, Pipelines, and usage configurations. |

Support for Server products ended on **15/02/2024**. An older Server system may still need data migrated, but having a migration path should not be interpreted as Server products still being supported.

### 2.2. Structural Changes

In Bitbucket Data Center, organizations typically manage projects and repositories within an instance. In Bitbucket Cloud, the **workspace** is the primary administrative/collaboration boundary; a workspace contains projects and repositories. A workspace should be created in Atlassian Administration to link with the organization and manage users/groups under organizational policies.

A Cloud workspace is not an as-is clone of a Data Center instance. Organizations must redesign:

- Workspace ownership, organization membership, and domain verification.
- User accounts, groups, SSO, SCIM, and access lifecycle.
- Project/repository naming and permission hierarchy.
- Branch permissions, branching models, merge checks, and default reviewers.
- Pipelines, deployment environments, runners, variables, and secrets.
- Webhooks, Jira integration, Marketplace apps, REST clients, and automation.
- Data residency, retention, audit, compliance, and subscriptions.

### 2.3. Cloud Is Not an As-Is Lift-and-Shift

Git history and partial PR history can be transferred via BCMA. Many operational settings must be reconfigured. For example:

- Git repositories and commit history can be migrated.
- PR title, description, status, diff, comments, tasks, authors, and reviewers are supported by BCMA.
- Webhooks, merge checks, build statuses, default reviewers, and many repository settings do not transfer automatically.
- Git LFS objects require a separate migration.
- Marketplace app data and custom integrations require evaluation with vendors/owners.
- Cloud uses different authentication mechanisms; App passwords have reached end-of-life and are not used for new connections.

**Planning principle:** transferring data and recreating behavior are two separate workstreams. Each critical workflow needs an owner and test evidence on Cloud.

## 3. Choose a Migration Method

### 3.1. Bitbucket Cloud Migration Assistant

BCMA is Atlassian's recommended method when moving from Bitbucket Server/Data Center. The app is built by Atlassian and provided free to install and use. BCMA offers a UI to select projects/repositories, select users/groups/permissions where supported, run pre-migration checks, and track progress.

Advantages:

- Migrates Git repositories and supported pull request data.
- Allows selecting specific projects/repositories rather than forcing a full-instance migration.
- Provides a pre-migration report to catch errors/warnings before running.
- Allows splitting into multiple waves by project/repository.
- Provides options to migrate users, groups, permissions, and branch permissions/branching models depending on Cloud workspace type.

### 3.2. Repository Importer

The repository importer fits when importing one repository or a small count. Per Atlassian guidance, the source Bitbucket Server requires a **publicly accessible** domain so Bitbucket Cloud can reach it. If the source sits behind a firewall unreachable by Cloud, this method may not work.

The importer focuses on repository content. Do not assume it transfers users, permissions, PR history, apps, webhooks, or CI configurations.

### 3.3. Git Clone/Push or API Automation

You can create empty repositories on Cloud and push Git data from the source. For one repository, for example:

~~~bash
git clone --bare ssh://git@bitbucket.example.internal:7999/PROJ/sample.git
cd sample.git
git push --all https://bitbucket.org/example-workspace/sample.git
git push --tags https://bitbucket.org/example-workspace/sample.git
~~~

This example transfers **branch refs, tags, and Git objects**. If custom refs must be moved, inventory and test them separately; do not assume every source internal ref is accepted by Cloud. This approach does not automatically transfer PR history, users, groups, permissions, branch policies, Marketplace app data, webhooks, or build settings. Test Git LFS separately.

For many repositories, the Bitbucket Cloud REST API can create projects/repositories and automate Git operations. Scripts need retries, rate-limit handling, idempotency, source-to-target mapping, and error reporting. Do not treat API automation as a replacement for BCMA if PR history preservation is required without proving that data is handled.

### 3.4. Method Selection Matrix

| Requirement | Method to Evaluate | Notes |
| --- | --- | --- |
| Migrate multiple projects, repositories, and PR history | BCMA | Must verify version, pre-migration report, and data limits. |
| Migrate a simple Git repository | Repository importer or Git push | PRs/users/permissions may not carry over. |
| Migrate hundreds of repositories with custom mapping | BCMA in waves; API/Git automation where appropriate | May require combining methods and reconciliation reports. |
| Migrate Git LFS | Separate LFS workflow afterward or concurrently per plan | BCMA does not transfer LFS objects. |
| Source version not yet supported by BCMA | Wait for official compatibility or evaluate importer/API | Do not force-install incompatible apps. |

No method automatically guarantees all Data Center behavior is replicated on Cloud. Decide based on data to preserve, acceptable downtime, and testability.

## 4. BCMA: Versions, Prerequisites, and Items to Verify

### 4.1. Platform Prerequisites

BCMA documentation states the source Bitbucket Server/Data Center must be **version 7.0 or higher** to install and use the assistant. The Marketplace listing requires Git **2.25+** on the source instance. These are the documented minimums; target BCMA releases may have a narrower compatibility matrix.

**Compatibility must be checked against two sources:**

1. The Marketplace/version history page of the exact BCMA release.
2. Current migration documentation and pre-migration checks on the source instance.

At the time of verification on **15/12/2026**, Marketplace version history shows BCMA **2.7.11** supports Bitbucket Data Center **10.0.0–10.5.2**; the listing does not show Data Center 11.0 in the latest compatibility line. Therefore, if the source runs Data Center 11.0, do not assume BCMA is compatible. Check the latest Marketplace listing and confirm support before installing or upgrading the source solely for migration.

### 4.2. Cloud Destination

Before creating a migration plan:

- Create or select a Bitbucket Cloud workspace belonging to an organization.
- Atlassian recommends creating the workspace in **Atlassian Administration** if the organization uses Jira/Confluence or needs centralized user/group management.
- Use a true team/shared workspace; personal workspaces auto-created for individual users have limited functionality. Renaming a personal workspace does not convert it into a full team/shared workspace.
- Prepare **Standard or Premium** for migration per current BCMA guidance.
- Verify user counts and subscription costs.
- Have appropriate admin permissions at source and destination.

### 4.3. Licenses and Git Version

- BCMA is provided free to install and use.
- Bitbucket Cloud subscription is a separate cost; Server/Data Center licenses/maintenance do not automatically convert into Cloud subscriptions.
- The source must meet BCMA's Git version and supported platform requirements.
- Do not upgrade Bitbucket or Git on production just to "try" a migration. Perform compatibility assessment, backups, and rehearsals first.

### 4.4. Network and Firewall

If the source instance sits behind a firewall/reverse proxy, allow outbound access to the Atlassian domains used by BCMA. Installation documentation requires allowing access to `atlassian.com`; specific domains/IP ranges may change. Use current firewall preparation documentation to configure allowlists rather than copying an old IP list into production firewalls.

Verify:

- Source Bitbucket can reach required Atlassian services.
- TLS inspection/proxies do not break tokens, callbacks, or HTTPS.
- DNS and certificate chains are valid.
- Outbound traffic is logged and has an owner.
- Security/privacy team has approved the **Allow Atlassian to access migration data** option during connection setup.

### 4.5. Do Not Run Multiple Migrations Concurrently

Atlassian notes failures can occur if multiple migrations run at the same time and recommends **running only one migration at a time**. You can prepare multiple plans or waves, but coordinate sequential execution, waiting for one migration to finish before starting the next.

## 5. Define Data Scope: What Does BCMA Migrate?

### 5.1. Git Repository Data

BCMA supports Git repository information:

- Commit history.
- Branches.
- Tags.
- Repository content within supported limits.
- Project association by project name: if a project with the same name does not exist on Cloud, BCMA can create it; if one exists, repositories are added to that project.

Repository names/slugs must be unique within a Bitbucket Cloud workspace. In Server/Data Center, repositories with duplicate names/slugs can exist across different projects; inventory and resolve collisions before migration.

### 5.2. Pull Request Data

PR fields supported by BCMA include:

- Title and description.
- PR status: open, merged, or declined.
- Code diff.
- Comments and tasks.
- Authors and reviewers.

There are display differences after migration: previously nested comments/tasks may be flattened into the main PR body and right sidebar. If a comment is not immediately visible, check the PR's outdated comments section.

Atlassian recommends completing, merging, or closing open PRs prior to migration so new PRs are created directly on Cloud after cutover. If the organization must retain open PRs, include them in pilot/UAT and verify status, reviewers, comments, tasks, diff, and branch references.

### 5.3. Users, Groups, and Permissions

BCMA lets you choose which users to migrate, for example:

- All users.
- Users with read access or appearing in PRs on selected repositories.
- Users who participated in PRs on selected repositories.

For workspaces managed in **Atlassian Administration**, BCMA currently offers options to:

- Migrate groups: all groups, groups related to selected users/permissions, or do not migrate groups.
- Migrate permissions: transfer permissions for selected users/groups or do not migrate permissions.
- Migrate branch permissions and branching models or skip them.

These options depend on the destination workspace being managed in Atlassian Administration. Inactive users may be created on Cloud, but permissions/branching models associated with them are not transferred. Users with invalid emails may be migrated as inactive users.

**Do not assume all permissions are preserved.** Read the pre-migration report, check user/group mapping, and reconcile the permission matrix post-migration. If using a workspace outside an organization/Atlassian Administration, certain group/permission migration options are unavailable.

### 5.4. Limits and Non-Auto-Migrated Data

| Data/Feature | Status per Current BCMA Docs | Action Required |
| --- | --- | --- |
| Git branches/tags/commits | Migrated within supported limits | Reconcile refs and commit SHAs. |
| PR title/description/status/diff/comments/tasks/authors/reviewers | Supported | Check sample PRs, comment/task display, and outdated comments. |
| Users | Optional selection of users to migrate | Check emails, account identities, inactive users, and billing. |
| Groups/permissions | Optional for Atlassian-administered workspaces | Check group collisions and privilege escalation. |
| Branch permissions/branching models | Optional for Atlassian-administered workspaces | Reconcile every rule and test Cloud behavior. |
| Fork relationships | Fork relationship not preserved; repository may become standalone | Merge/close PRs from forks beforehand; map fork relationships. |
| Git LFS objects | Not migrated by BCMA | Use separate Git LFS migration. |
| Git submodule URL mapping | Config files in code not auto-updated | Edit URLs in `.gitmodules` and verify submodule access. |
| PR attachments | Not migrated | Archive/move separately if evidence must be kept. |
| PR activity feed | Not migrated | Archive separately if required for audit. |
| Repositories with duplicate names/slugs | Collisions unsupported | Standardize names/slugs before migration. |
| Repositories exceeding size limits | Current data doc states repos over **10 GB** are not migrated | Shrink size, split repo, or use a tested alternate method. |
| Personal repositories | Not migrated directly | Move into regular projects beforehand. |
| Default reviewers | Not migrated | Reconfigure on Cloud. |
| Webhooks | Not migrated | Recreate and test receiver/signature. |
| Merge checks | Not migrated | Reconfigure per policy. |
| Build statuses | Not migrated | Reconnect CI and status reporting. |
| Repository settings | Not fully migrated | Rebuild config from inventory. |
| Project settings | Not migrated | Reconfigure manually. |
| Marketplace apps/app data | Not migrated by BCMA | Find Cloud equivalents and coordinate with vendors. |
| Passwords, SSH keys, source credentials/tokens, and many profile settings | Not migrated | Configure identity/authentication on Cloud. |
| Inactive user permissions | Not migrated with inactive users | Review permissions and owners before cutover. |
| Wiki/Issue Tracker in Atlassian-administered workspaces | Not supported as Cloud workspace features; may be disabled | Export wiki separately; export issues or move to Jira. |

**Note on size limits:** some older Atlassian overview pages still display a 4 GB limit and describe permissions as unmigrated. The current detailed "What gets migrated" page notes a 10 GB limit and options to migrate groups/permissions/branch permissions for Atlassian-administered workspaces. Because docs may update asynchronously, use the pre-migration report of your actual BCMA version as the decision source for each repository.

### 5.5. Marketplace Apps and Custom Integrations

BCMA does not migrate Marketplace app data. Before migration:

1. List apps, versions, vendors, licenses, data models, and workflow usage.
2. Find Cloud equivalents in the Atlassian Marketplace.
3. Verify whether Cloud features are equivalent or need replacement.
4. Ask vendors about separate app data export/import if the app stores data.
5. Check custom plugins, REST clients, webhook receivers, scripts, and bot accounts.
6. Decide to migrate, replace, rewrite, or retire each integration.

Do not install a Cloud app merely because its name matches the Server/Data Center app. Test permissions, data access, subscriptions, and behavior in a sandbox.

## 6. Inventory Source Before Building the Migration Plan

### 6.1. Project and Repository Inventory

Build an inventory with at least:

| Field | Data to Collect |
| --- | --- |
| Project key/name | Project key, display name, owner, business unit. |
| Repository | Name, slug, project, owner, visibility. |
| Git size | Bare repository size, growth, branch/tag counts, commit count. |
| Large files | Git LFS usage, large binaries, generated artifacts. |
| Relationships | Forks, submodules, shared dependencies, monorepo links. |
| Collaboration | Open PRs, reviewers, comments, default reviewers, branch model. |
| Access | Users, groups, global/project/repository permissions, branch permissions. |
| Integrations | Webhooks, Jira links, CI, build statuses, scanners, artifact systems. |
| Apps | Marketplace/custom apps, app data, licenses, and vendors. |
| Criticality | Business impact, data classification, RTO/RPO, and release schedule. |
| Target | Cloud workspace, project, repository slug, and migration wave. |

### 6.2. Detect Naming Collisions

Bitbucket Server/Data Center can contain multiple repositories with duplicate names or slugs across different projects. Bitbucket Cloud requires unique repository names/slugs within a workspace. Standardize mappings beforehand:

~~~text
Source project: PAY
Source repository: api
Target workspace: acme-engineering
Target project: PAYMENTS
Target repository slug: payments-api

Source project: MOBILE
Source repository: api
Target workspace: acme-engineering
Target project: MOBILE
Target repository slug: mobile-api
~~~

Also check repositories already existing in the Cloud workspace. BCMA adds data to the workspace without overwriting existing data; that does not mean you can import two repositories with the same slug or ignore collisions.

### 6.3. User/Group Inventory

- Remove inactive accounts or accounts no longer needing access.
- Verify valid and unique emails for user migration.
- Identify managed accounts and domain verification/claiming.
- Compare groups between Bitbucket and the Atlassian organization.
- Detect duplicate group names.
- Identify groups provisioned by IdP/SCIM.
- Reconcile global/project/repository permissions and branch permissions.
- Identify post-migration user/group owners.

**Beware of colliding group names:** Atlassian Cloud manages users/groups centrally. If a group with the same name already exists on Cloud, source members may be added to that Cloud group. This can grant users unintended permissions or product access. Standardize group names and memberships before migration; do not fix collisions after granting production access.

### 6.4. PR and Branch Inventory

- List open PRs, draft PRs, PRs from forks, PRs awaiting approval, and PRs depending on branches scheduled for deletion.
- Identify PRs to merge/close before cutover.
- Identify which PRs need history preserved on Cloud.
- Save default reviewers, reviewer groups, branch restrictions, and branching models.
- Document merge checks, required approvals, successful builds, and task completion rules.
- Check commit/build statuses sent by external CI.

### 6.5. LFS, Submodules, and Wiki Inventory

- List LFS-enabled repositories, object sizes, and LFS endpoints.
- Identify submodules and current URLs in `.gitmodules`.
- Identify wiki repositories; a wiki may be a separate Git repository.
- Check legacy Issue Trackers if in use.
- Classify pull request attachments/activity feeds that must be archived for audit reasons.

## 7. Design the Cloud Destination

### 7.1. Organization and Workspace

1. Create or select an Atlassian organization.
2. Add Bitbucket Cloud to the organization if centralized governance is needed.
3. Verify email domains and claim managed accounts per policy.
4. Create a team/shared workspace in Atlassian Administration.
5. Choose Standard or Premium matching migration and feature needs.
6. Designate organization admins, workspace admins, and security owners.
7. Prepare a trial/sandbox for rehearsal.

Do not use a personal workspace auto-created for a single user as the destination team workspace. Renaming a personal workspace does not turn it into a full shared workspace.

### 7.2. Project and Repository Structure

Design upfront:

- Workspace boundaries by business unit/security boundary.
- Project naming and project owners.
- Unique repository names/slugs.
- Repository visibility and access conventions.
- Workflow for creating new projects/repositories post-cutover.
- Source project → Cloud project → Cloud repository mapping.

If a project with the same name already exists on Cloud, BCMA can place repositories into that existing project. Verify that the project has the right owner, visibility, and policies before running migration.

### 7.3. Identity, SSO, and SCIM

Bitbucket Cloud uses Atlassian accounts and manages users/groups centrally at the organization level. Plan:

- Domain verification and claiming managed accounts as required.
- IdP selection for SAML SSO if required by the organization.
- Atlassian Guard configuration per plan/policy.
- SCIM provisioning and group mapping if used.
- Handling duplicate/invalid emails and group name collisions.
- Break-glass admin accounts per policy.
- Ensuring users know the new Cloud sign-in workflow.

Web UI SSO does not mean Git credentials are inherited from SSO. Users must configure SSH keys or token/API authentication methods supported by Bitbucket Cloud.

### 7.4. Security, Compliance, and Data Residency

Before committing to Cloud, security/procurement/legal should review:

- Data residency and permitted storage regions.
- Data classification, privacy, retention, and deletion.
- Atlassian Trust Center, security controls, and compliance requirements.
- External sharing, workspace visibility, and invitation policies.
- Audit logging, incident response, and access reviews.
- Secret management, token scopes/expiry, and key rotation.
- Rules governing source code, credentials, customer data, and regulated workloads.

Do not load sensitive source code into a trial workspace without data and access approvals.

### 7.5. Subscriptions and Total Cost

Bitbucket Cloud bills per user/plan subscription. Current Server/Data Center licenses do not automatically transfer into Cloud subscriptions. Budget for:

- Standard/Premium plan and active user count.
- Marketplace Cloud apps and separate licenses.
- Atlassian Guard/SSO/SCIM if needed.
- Runner/build minutes, storage, and artifact services per usage model.
- CI migration, network egress, and engineering effort.
- Support/partners and parallel operation period.

Do not compare only against eliminated server costs; include SaaS fees, app subscriptions, identity/security tooling, and workflow changes.

## 8. Build a Migration Strategy and Waves

### 8.1. Choose Strategy

| Strategy | Description | Best Fit When |
| --- | --- | --- |
| **Big bang** | Move entire scope in one cutover window. | Small instance, few dependencies, acceptable downtime. |
| **Phased by project** | Move groups of projects/repositories in waves. | Multiple teams, need to reduce risk and learn from pilot. |
| **Hybrid/temporary coexistence** | Some teams use Cloud while others remain on DC during transition. | Long-term migration with clear owner boundaries and no dual-write. |
| **Manual/API migration** | Use importer, Git push, and API automation for special scope. | BCMA incompatible or tested exception handling needed. |

BCMA supports splitting migration into plans/waves. However, do not run multiple migration plans concurrently; run one migration at a time to avoid documented failures.

~~~mermaid
flowchart LR
    A["Assess source<br/>Inventory and data coverage"] --> B["Design Cloud<br/>Organization and workspace"]
    B --> C["Pilot migration<br/>Pre-migration report"]
    C --> D{"Pilot passes?"}
    D -->|No| E["Remediate and repeat pilot"]
    E --> C
    D -->|Yes| F["Prepare source<br/>Backup and freeze plan"]
    F --> G["Run one migration wave"]
    G --> H["Validate Git, PRs,<br/>permissions and integrations"]
    H --> I{"Go / no-go"}
    I -->|No-go| J["Hold Cloud access<br/>Reconcile or rollback"]
    I -->|Go| K["Cut over users<br/>Stabilize and retain source"]
~~~

### 8.2. Wave Ordering

A sample order:

1. **Pilot:** small project, few integrations, low risk.
2. **Standard engineering:** typical repositories, clear branch policies.
3. **CI-intensive:** repositories with Jenkins/Bamboo, runners, webhooks, and build statuses.
4. **Large/LFS:** large repositories, LFS, submodules, or heavy dependencies.
5. **Critical/security-sensitive:** repositories with compliance requirements, complex permissions, or dedicated release windows.

Do not split projects with cross-repository dependencies across arbitrary waves. Build a dependency graph and move coupled repositories in the same wave or with an explicit compatibility plan.

### 8.3. RACI and Ownership

| Role | Responsibilities |
| --- | --- |
| Migration lead | Scope, timeline, decisions, go/no-go, and cutover coordination. |
| Bitbucket DC admin | Source inventory, BCMA, source preparation, backup, and freeze. |
| Atlassian organization admin | Organization, workspace, user management, SSO/SCIM, and Cloud plan. |
| Workspace/project admins | Projects, repositories, groups, permissions, and Cloud policies. |
| Security/IAM | Data approval, domains, identities, tokens, group collisions, and access reviews. |
| CI/CD owner | Pipelines, runners, variables, webhooks, build statuses, and deployment workflows. |
| Repository owner | PR reviews, branch policies, CODEOWNERS/reviewers, smoke tests, and sign-off. |
| Network/Operations | Firewalls, proxies, DNS, source availability, monitoring, and incident response. |
| Vendor/Partner | Marketplace app export/import, compatibility, and migration assistance. |
| Service desk/Comms | User communications, training, FAQs, and incident intake. |

Every project/repository needs an owner accountable for signing off post-migration.

## 9. Pilot and Pre-Migration Rehearsal

### 9.1. Why Run a Trial?

Atlassian recommends a trial migration on a testing/staging site. A pilot helps:

- Confirm source version/BCMA compatibility.
- Detect duplicate repository slugs, invalid users, and permission conflicts.
- Measure actual migration duration.
- Check PR history, comments/tasks, and branch behavior.
- Test LFS/submodules/apps/webhooks/CI.
- Build a production timeline with troubleshooting buffers.
- Prepare user communications and training.

### 9.2. Select a Representative Pilot

Pick a project containing real-world characteristics:

- One small repository and one medium repository.
- Several open/merged/declined PRs.
- Branch restrictions and merge checks.
- Users/groups with varied permission levels.
- Webhooks and CI integration.
- Git LFS or submodules if used in production.

Do not use a single empty repository as proof of migration readiness.

### 9.3. Use the Pre-Migration Report

In BCMA, **Review and Migrate** provides the pre-migration report; for saved plans, errors/warnings can be viewed in View Details. Read the report before running:

1. Check which repositories are selected.
2. Check that users/groups/permissions are selected properly.
3. Review errors for versions, duplicate names/slugs, sizes, or data mapping.
4. Review warnings for PRs, forks, personal repositories, LFS, and project settings.
5. Record remediation owners and resolution status.
6. Do not run production migration while unresolved blocker errors remain.

BCMA adds data to the Cloud workspace without overwriting existing data. This does not eliminate the need to verify naming collisions, project mappings, or pre-existing repositories.

## 10. Prepare Source Bitbucket

### 10.1. Clean Up Repositories

- Delete or archive unused repositories per retention policy.
- Standardize repository names/slugs for uniqueness.
- Move personal repositories into regular projects.
- Assess repositories exceeding 10 GB per current limits.
- Identify repositories with Git LFS.
- Inspect fork relationships and PRs from forks.
- Identify repositories with submodules and plan URL updates afterward.
- List repositories to retain separately for archival.

### 10.2. Clean Up Users and Groups

- Remove inactive users or users not needing migration.
- Verify valid email addresses.
- Identify which users need migrating based on repository access/PR involvement.
- Standardize groups and resolve duplicate names.
- Inspect nested groups/IdP-managed groups.
- Reconcile global, project, repository, and branch permissions.
- Record inactive users holding permissions to assign replacement owners.

### 10.3. Handle Open PRs

Atlassian recommends completing/merging or closing open PRs before migration. This lets new PRs start cleanly on Cloud after cutover and reduces differences in review workflows.

If not all PRs can be closed:

- Identify PRs needing history moved.
- Close or merge PRs from forks if fork relationships will be lost.
- Confirm source/target branches still exist.
- Test reviewer identities and comment/task mappings in the pilot.
- Inform reviewers about possible display differences in comments/tasks.

### 10.4. Prepare Source for BCMA

1. Verify source version and BCMA compatibility.
2. Verify Git version meets BCMA requirements.
3. Back up source database, repositories, shared home/Mesh data, and required configurations.
4. Verify health of Bitbucket, database, storage, and reverse proxy.
5. Allow outbound network access to required Atlassian domains.
6. Install the exact supported BCMA version.
7. Run pre-migration checks on the pilot.
8. Do not alter source configuration while migration is running.

### 10.5. Back Up and Preserve Source

Before every production wave:

- Take consistent backups of the database and Git repositories.
- Back up Git LFS objects and app data requiring separate handling.
- Save configurations of webhooks, branch permissions, merge checks, reviewers, and integrations.
- Export/inventory user/group/permission mappings.
- Save app versions, vendor contacts, and migration instructions.
- Test restore from backup if possible.

Keep source Server/Data Center accessible per policy during validation. Do not decommission immediately once BCMA reports migration complete.

## 11. Prepare Destination and Run BCMA

### 11.1. Connect Cloud

UI flows vary slightly across BCMA versions, but the main steps include:

1. Open BCMA in Bitbucket Server/Data Center.
2. Select **Manage your migration** and **Create a new migration**.
3. Name the migration plan.
4. Select the created Cloud workspace or start a Cloud migration trial.
5. Select **Connect to cloud**.
6. Enter the source Bitbucket Base URL.
7. Select the destination workspace.
8. Review and approve **Allow Atlassian to access migration data** per security/privacy approval.
9. Confirm the connection.

The source Base URL comes from Administration → System → Server settings. Do not use an internal hostname unreachable by the migration assistant or Cloud service.

### 11.2. Select Projects and Repositories

1. Locate projects/repositories from the inventory.
2. Select repositories for the current wave.
3. Verify the target project.
4. Check for existing Cloud repositories with matching names.
5. Add scope to the migration plan.
6. Inspect the pre-migration report.
7. Run migration only after the report is reviewed and remediations are signed off.

### 11.3. Select Users

Choose user scope as needed:

- All users.
- Users with access to or PR participation in selected repositories.
- Users who participated in PRs in selected repositories.

Users with invalid emails may be migrated as inactive users. Inactive users do not retain permissions/branching models like active users. Therefore, check emails and account mappings before migration.

### 11.4. Select Groups and Permissions

Group/permission options apply only to workspaces managed in Atlassian Administration. Before selecting:

- If groups sync from IdP/SCIM, decide whether IdP or BCMA is the source of truth.
- If a group name already exists on Cloud, user memberships may merge into the existing group.
- If choosing not to migrate groups while migrating permissions, BCMA may map permissions to existing Cloud groups with the same name.
- Audit permissions before and after migration to prevent privilege escalation.

Specifically, if a group shares a name across Atlassian products with different memberships, users may gain extra product access after merging. Resolve group name collisions before running migration.

### 11.5. Select Branch Permissions and Branching Models

If supported by destination and BCMA version, choose to migrate branch permissions/branching models. Post-migration:

- Reconcile every branch restriction.
- Verify referenced users/groups exist with accurate memberships.
- Verify inactive users are no longer tied to old permissions.
- Test protected branches, merge policies, and reviewer workflows.
- Reconfigure merge checks outside migration scope.

Do not treat a succeeded migration checkbox as proof that policies behave identically to source. Test using accounts with different permission levels.

### 11.6. Run and Monitor

1. Run **one migration at a time**.
2. Monitor progress and error/warning details.
3. Record succeeded, failed, or completed-with-errors projects/repositories.
4. Do not rerun a plan without checking target data status.
5. If a migration fails, use specific errors to remediate and build a plan/retry per guidance.
6. If needing to rerun, handle partially migrated repositories per Atlassian guidance; do not delete Cloud data arbitrarily before assessing impact.

A migration may finish with a completed status yet still contain errors. Always check the Cloud workspace directly and inspect the error report.

## 12. Migrate Git LFS and Submodules

### 12.1. Git LFS Does Not Move with BCMA

BCMA transfers Git repository content without transferring LFS objects. Pushing Git refs without LFS objects allows clones to succeed while LFS file checkouts fail or yield pointer files only.

Plan LFS separately:

1. Inventory LFS-enabled repositories and object sizes.
2. Create/verify LFS-enabled destination Cloud repositories.
3. Use a compatible Git LFS client.
4. Mirror-clone from source.
5. Fetch all LFS objects.
6. Point the LFS URL to the Cloud repository.
7. Push all LFS objects.
8. Test cloning into a fresh directory and verify actual files.

### 12.2. Example Transferring LFS After Repository Creation on Cloud

~~~bash
# Mirror clone from source Bitbucket Server/Data Center
git clone --mirror ssh://git@bitbucket.example.internal:7999/PROJ/assets.git
cd assets.git

# Initialize Git LFS in local mirror and download all LFS objects from source
git lfs install --local
git lfs fetch --all
git lfs env

# Point LFS endpoint to destination Cloud repository
git config lfs.url https://bitbucket.org/example-workspace/assets.git/info/lfs

# Push all LFS objects to Cloud
git lfs push --all https://bitbucket.org/example-workspace/assets.git
~~~

This example illustrates Git LFS transfer only; substitute real source/destination URLs. BCMA already transferred Git refs/PR data, so do not re-push refs via mirror commands unless planned specifically to avoid overwriting or causing unexpected divergence. Protect tokens/credentials; never leave tokens in command history or URLs saved in logs.

### 12.3. Verify LFS

- Confirm migrated LFS object counts and sizes.
- Clone the Cloud repository into a clean folder.
- Check out branches containing LFS files.
- Verify real file contents, not just pointers.
- Verify CI agents can pull LFS with proper credentials.
- Save a report of verified repositories/LFS objects.

### 12.4. Submodules

The `.gitmodules` file contains submodule URLs. BCMA does not edit these URLs automatically. Post-migration:

1. Locate all `.gitmodules` files across source.
2. Map each source repository to its Cloud workspace/repository.
3. Update submodule URLs on required branches.
4. Commit the mapping updates.
5. Test `clone --recurse-submodules` with user/CI identities.
6. Confirm tokens/SSH keys have read access to all submodules.

## 13. Cutover: Shifting Writes and Users to Cloud

### 13.1. Define the Cutover Window

Pick a low-activity window with owners from every team and sufficient troubleshooting buffer. Account for:

- Write freeze duration.
- BCMA execution time.
- LFS transfer.
- Recreating webhooks/apps/branch policies.
- CI/Pipelines validation.
- User acceptance testing.
- Go/no-go decision.
- User communications and support coverage.

### 13.2. Freeze Source

Immediately before production migration:

1. Announce the freeze window and end time.
2. Require developers not to push, create branches, or update PRs on source.
3. Stop/pause CI jobs that may push tags, commits, or build statuses.
4. Finalize the list of PRs to merge/close vs. keep.
5. Lock final repository scope.
6. Back up and record source baseline: repo count, refs, commit SHAs, PR counts.
7. Lock write access on source per runbook if appropriate.

Do not let source and Cloud both accept writes post-cutover without a designed sync mechanism. The two locations do not automatically stay consistent.

### 13.3. Execute Production Migration

- Run BCMA per the rehearsed plan.
- Run only one migration at a time.
- Monitor errors/warnings.
- Run LFS transfers and non-BCMA steps per wave plan.
- Record results and reconcile against baseline.
- Do not open Cloud to all developers before validation and go/no-go complete.

### 13.4. Go/No-Go

Go when:

- In-scope Git repositories/branches/tags/commits are verified.
- Critical PR history is verified.
- Users/groups/permissions comply with policy.
- Branch restrictions and merge checks are tested.
- LFS/submodules work.
- CI/Pipelines, webhooks, runners, and secrets are recreated.
- Security owner and repository owners sign off.
- Service desk/communications are ready.

No-go when errors impact source integrity, permissions, security, release pipelines, or critical repositories. Revert to source per runbook and keep Cloud restricted until resolved.

## 14. Recreate Workflows on Bitbucket Cloud

### 14.1. Branch Permissions and Branching Model

Verify:

- Correct main/default branch.
- Branch naming conventions.
- Branch restrictions and merge access.
- Branching model (feature, bugfix, release, hotfix).
- User/group mapping and inactive users.
- Protected branches and direct push policies.

Test with developer, reviewer, release manager, and admin accounts. Do not test solely as workspace admin, since admins may bypass restrictions enforced on regular users.

### 14.2. Pull Requests and Default Reviewers

- Confirm PR status, title, description, diff, comments, and tasks.
- Check author/reviewer mappings to Atlassian accounts.
- Recreate default reviewers.
- Verify reviewer groups and ownership rules.
- Confirm fork PRs were handled beforehand.
- Inform teams about UI/comment/task changes if historical content was flattened.

### 14.3. Merge Checks

BCMA does not migrate merge checks. Recreate:

- Minimum approvals.
- Required successful builds.
- Required completed tasks.
- Branch restrictions and merge access.
- Merge strategies/policies per Cloud capabilities.
- Mandatory review/security scanning rules.

Test both pass and fail scenarios. A PR missing approvals or build status must be blocked per approved policy.

### 14.4. Webhooks and Integrations

BCMA does not migrate webhooks. Build a table:

| Field | Contents |
| --- | --- |
| Source repository/project | Where the old webhook was registered. |
| Event types | Push, PR, repository, build, or other events. |
| Receiver URL | Event receiver endpoint. |
| Authentication | Secret/signature or auth mechanism. |
| Owner | Team managing receiver. |
| Retry/idempotency | How duplicates or delivery failures are handled. |
| Validation | Test event and expected response. |

Recreate webhooks on Cloud, rotate secrets as needed, and test receivers. Do not copy old URLs/secrets without verifying endpoints and access rights.

### 14.5. Bitbucket Pipelines, Runners, and CI

If the source is Bitbucket Data Center, CI often integrates via Bamboo, Jenkins, or external systems. Moving to Cloud allows using Bitbucket Pipelines or keeping external CI if suitable.

Distinguish:

- `.bitbucket-pipelines.yml` resides in the Git repository; if on a migrated branch, its content travels with Git history.
- Pipeline configuration, secured variables, deployment environments, deployment permissions, runner registrations, and credentials must be reconfigured on Cloud.
- Self-hosted runners are separate infrastructure/agents; they do not automatically move with the Git repository.
- Build statuses and webhook integrations are not automatically recreated by BCMA.
- Artifact registries, deployment targets, and secret stores must be reconnected.

Pipelines Checklist:

1. Review `.bitbucket-pipelines.yml` against new runtime/images.
2. Create required repository/workspace/deployment variables.
3. Transfer secrets via secret manager and configure Cloud variables; never commit secrets in YAML.
4. Create deployment environments and permission gates.
5. Install/configure self-hosted runners if needed.
6. Verify network access to artifact registries, package registries, and deployment targets.
7. Run the pipeline on a pilot branch.
8. Confirm build statuses link to the right commits/PRs.
9. Test rollback/deploy approvals.

### 14.6. Authentication and Credentials

Bitbucket Cloud deprecated App passwords: new App passwords could no longer be created starting **09/09/2025**, and existing App passwords were disabled starting **28/07/2026**. Therefore, do not use App passwords in migration runbooks or new automation configs.

Choose currently supported methods:

- SSH keys for interactive developer Git operations.
- Scoped API tokens for tasks needing user-based API authentication.
- Repository/project/workspace access tokens for automation/CI with required scopes and permissions.
- OAuth for apps/integrations needing user authorization flows.

Access tokens should have minimal scopes, proper expiry, clear owners, secure secret storage, and rotation/revocation procedures. Workspace access tokens are a Premium feature; verify plan before designing dependencies.

Source SSH keys, app passwords, and many user profile settings are not transferred by BCMA. Users must configure new Cloud SSH keys/credentials per organizational guidance.

### 14.7. Jira and Other Tools

Post-migration:

- Connect the Bitbucket Cloud workspace with Jira Cloud or Jira Data Center per organizational model.
- Check commit/branch/PR/build/deploy links.
- Reinstall selected Cloud Marketplace apps.
- Update IDEs, Sourcetree, scripts, bots, and REST clients.
- Replace source URLs in CI/CD, documentation, runbooks, and developer templates.
- Update status dashboards, alerts, and service catalogs.

## 15. Post-Migration Validation

### 15.1. Git Data Validation

For every critical repository:

- Repository exists in the right workspace/project.
- Default branch is accurate.
- Branches/tags are complete.
- Commit SHAs at checkpoints match source.
- Git clone/fetch works for eligible users.
- Submodules and LFS files download cleanly.
- Repository visibility and access are accurate.

Example ref check:

~~~bash
git ls-remote --heads https://bitbucket.org/example-workspace/sample.git
git ls-remote --tags https://bitbucket.org/example-workspace/sample.git
~~~

Compare against the saved source baseline; note branches/tags that may have updated prior to freeze.

### 15.2. PR Validation

Select sample PRs:

- Open, merged, and declined.
- PRs with many comments/tasks.
- PRs with multiple reviewers.
- PRs with large diffs or deleted branches.
- PRs with comments/outdated comments.

Check status, diff, author, reviewers, comments, tasks, and links. Note items BCMA does not transfer such as attachments and activity feeds.

### 15.3. Permission Validation

Build a test matrix:

| Persona | Read Repo | Push Branch | Create PR | Approve | Merge Protected Branch |
| --- | --- | --- | --- | --- | --- |
| Developer | Per project | Per policy | Yes | Per policy | No if conditions unmet |
| Reviewer | Per project | Per policy | Possible | Yes | Per merge checks |
| Release manager | Per project | Per policy | Yes | Yes | Per release policy |
| Read-only user | Yes | No | Per policy | No | No |
| Workspace admin | Per admin role | Per admin rights | Yes | Per policy | Per admin/policy |

This is a sample table; populate actual organizational permissions. Test negative cases to detect privilege escalation.

### 15.4. CI/Pipelines Validation

- Pipelines trigger on expected branches/PRs.
- Build statuses attach to the right commits.
- Runners are assigned matching labels/capacity.
- Secrets do not appear in logs.
- Deployment environments enforce approval gates.
- Artifacts publish to the right registries.
- Webhook events reach receivers and retry/idempotency works.
- Jira/build/deploy links display accurately.

### 15.5. Performance and User Acceptance

Monitor:

- Clone/fetch/push latency.
- Pipeline queue/build durations.
- API error rates and webhook delivery.
- Repository storage/LFS usage.
- User login/SSO and permission errors.
- PR review/merge workflows.

Have each team run UAT with real tasks: clone, branch, commit, push, PR, review, build, merge, and release in Cloud.

## 16. Rollback, Coexistence, and Old Source Retention

### 16.1. Rollback Before Cutover

If pilot or production migration has not gone live:

1. Halt subsequent waves.
2. Keep source as the authoritative system.
3. Collect migration errors and logs.
4. Remediate pre-migration issues.
5. Repeat pilot or select an alternate approach.
6. Do not delete destination data before assessing impact on retries.

### 16.2. Rollback After Cutover

Once Cloud has accepted writes, rollback is no longer as simple as re-enabling source. Cloud and source may have diverged:

- New commits/branches/PRs on Cloud do not automatically appear on source.
- Permissions/identities and integrations may have changed.
- CI/deploys may have run from Cloud.
- Releases may have been cut post-cutover.

If forced to revert:

1. Freeze writes on Cloud per incident runbook.
2. Inventory commits/branches/tags/PRs created after cutover.
3. Identify data needing reverse transfer and a verifiable method.
4. Reconcile permissions, secrets, and deployment states.
5. Reopen writes on source only after reconciliation is approved.

Do not designate both locations as simultaneous sources of truth without an explicit sync procedure.

### 16.3. Retain and Decommission Source

Keep source Server/Data Center read-only or access-restricted during the approved retention period. Retain backups, logs, exports, and audit evidence per policy. Decommission only when:

- Repository owners have signed off.
- LFS/submodules/apps/integrations are handled.
- CI/Pipelines/deployment workflows run stably.
- Security/compliance and data owners approve.
- Retention/legal holds are cleared.
- DNS, certificates, secrets, service accounts, and infrastructure are revoked in a controlled manner.

## 17. Case Study: Migrating Three Development Teams

### 17.1. Fictional Context

An organization has Bitbucket Data Center with:

~~~text
Source: Bitbucket Data Center 10.5.x
Projects: 18
Repositories: 240
Active developers: 180
CI: Jenkins + Bamboo
Git LFS: 12 repositories
Marketplace apps: 4
Destination: Atlassian organization + Bitbucket Cloud workspace
Plan: Standard/Premium (to be confirmed)
~~~

The team plans to move to Cloud in three waves:

| Wave | Scope | Main Risks |
| --- | --- | --- |
| 1 — Pilot | 2 projects, 12 repositories | Verify BCMA, identity, permissions, PRs. |
| 2 — Product teams | 10 projects, 150 repositories | Webhooks, CI, LFS, submodules, branch rules. |
| 3 — Critical services | 6 projects, 78 repositories | Release approvals, data sensitivity, deployment integrations. |

### 17.2. Plan

1. Create the workspace in Atlassian Administration and configure organization identity.
2. Verify BCMA compatibility and Git version on source.
3. Standardize repository slugs, group names, and user emails.
4. Run pilot with representative projects.
5. Handle LFS, webhooks, default reviewers, merge checks, and app replacements.
6. Rehearse cutover with one wave.
7. Freeze source, back up, and execute production waves sequentially.
8. Validate Git/PR/permissions/CI and user acceptance.
9. Open Cloud as source of truth; keep source read-only per retention.

### 17.3. Technical Decisions

- Workspace sits in Atlassian Administration so group/permission/branch permission migration options are available.
- Colliding group names are renamed beforehand to prevent unintended membership merges.
- Open PRs from forks are merged/closed before migration.
- LFS objects move separately via Git LFS.
- Jenkins/Bamboo remain active during early waves; pipeline/Cloud integrations are rebuilt afterward.
- Webhooks and merge checks are recreated from inventory.
- Developers use SSH keys or scoped tokens; App passwords are no longer supported.

### 17.4. Go-Live Criteria

Go live only when every project owner has validated sample repositories/PRs, the CI owner has run builds/deployments, Security has approved the permission matrix, and the service desk is ready for intake. If one critical repository is missing LFS objects or one group received incorrect permissions, that wave is not considered complete.

## 18. Hands-On Exercise: Build a Migration Runbook

### 18.1. Objective

Create a reviewable and rehearsable migration plan for a fictional Bitbucket Server/Data Center source.

~~~text
Source URL: https://bitbucket-source.lab.example
Source version: 10.5.x (example)
Git version: 2.25+ (verify)
Target organization: acme-engineering
Target workspace: acme-bitbucket
Projects: DEV, PAY, OPS
Repositories: 35
Users: 45
Git LFS: 3 repositories
CI: Jenkins
Migration method: BCMA
Cutover window: Sunday 00:00-06:00 (example)
~~~

Use only lab/trial environments and fictional data. Do not run production migrations, alter firewalls, change permissions, or delete source data without approval.

### 18.2. Part A — Inventory and Data Coverage

1. List projects/repositories and owners.
2. Record sizes, branches, tags, commits, and repo slugs.
3. List open/merged/declined PRs and fork relationships.
4. List users, groups, permissions, and branch restrictions.
5. List LFS, submodules, wikis, and issues.
6. List webhooks, apps, CI integrations, and build statuses.
7. Mark each data item: BCMA, manual, recreate, archive, or retire.

### 18.3. Part B — Cloud Destination

1. Create an Atlassian organization and team/shared workspace.
2. Confirm Standard/Premium plan and billing owner.
3. Check domains, users, groups, SSO/SCIM.
4. Create project/repository mappings.
5. Check duplicate repo names/slugs and group names.
6. Review security, data residency, and Marketplace apps.

### 18.4. Part C — Pilot

1. Verify source version, Git 2.25+, and BCMA compatibility.
2. Install the matching BCMA version in the lab environment.
3. Connect Cloud workspace and allow migration data access per approval.
4. Select projects/repositories/users/groups.
5. Review pre-migration report.
6. Run migration and record progress/errors.
7. Validate Git refs, PRs, users, groups, and permissions.
8. Recreate LFS, webhooks, merge checks, and CI.
9. Collect feedback from developers/reviewers.

### 18.5. Part D — Cutover Rehearsal

1. Select cutover window.
2. Send freeze announcement.
3. Lock PRs, source baseline, and backups.
4. Run migration by wave.
5. Run LFS transfer.
6. Recreate integrations.
7. Run smoke tests and UAT.
8. Conduct go/no-go.
9. Document rollback plan and conditions to reopen source.

### 18.6. Sample Migration Report

~~~text
Source version / Git version: ...
BCMA version / compatibility: ...
Destination organization/workspace: ...
Cloud plan: ...
Migration method: ...
Projects/repositories in scope: ...
Repository count / size baseline: ...
Users/groups selected: ...
Permissions/branch models selected: ...
Pre-migration errors: ...
Pre-migration warnings: ...
Git refs/commit validation: PASS / FAIL / NOT RUN
Pull request validation: PASS / FAIL / NOT RUN
User/group mapping: PASS / FAIL / NOT RUN
Permission matrix: PASS / FAIL / NOT RUN
Git LFS transfer: PASS / FAIL / NOT RUN
Submodule URLs: PASS / FAIL / NOT RUN
Webhooks recreated: PASS / FAIL / NOT RUN
Merge checks/default reviewers: PASS / FAIL / NOT RUN
Pipelines/runners/secrets: PASS / FAIL / NOT RUN
Marketplace apps/custom integrations: ...
Security/data residency approval: ...
Cutover freeze start/end: ...
Actual migration duration: ...
Errors / remediation owner: ...
Rollback criteria: ...
Repository owner sign-off: ...
Go/no-go: ...
Final state: pilot complete / ready / blocked
~~~

### 18.7. Completion Criteria

| Criterion | Passing Standard |
| --- | --- |
| **Scope** | Projects/repos/users/apps inventoried with owners. |
| **Compatibility** | BCMA version, source version, and Git version verified. |
| **Destination** | Workspace belongs to right organization, plan, and security policy. |
| **Data coverage** | Clear list of migrate, manual, recreate, or non-migrated data. |
| **Identity** | Users/groups/emails/domains/SSO checked. |
| **Git/PR** | Commits/branches/tags/PRs reconciled. |
| **Permissions** | Negative/positive access tests pass. |
| **CI/CD** | Pipelines/runners/secrets/webhooks/build statuses functional. |
| **Cutover** | Freeze, backups, go/no-go, and rollback runbook rehearsed. |
| **Evidence** | Reports, errors/remediations, and owner sign-offs recorded. |

## 19. Before, During, and After Migration Checklist

### Before Migration

- [ ] Identify Server/Data Center source version and BCMA compatibility.
- [ ] Verify Git version required by BCMA.
- [ ] Check licenses, plan, and destination workspace.
- [ ] Create Atlassian organization/team-shared workspace.
- [ ] Obtain security, privacy, compliance, and data residency approvals.
- [ ] Inventory projects, repositories, users, groups, permissions, PRs, and integrations.
- [ ] Standardize repository names/slugs and group names.
- [ ] Check repo sizes; remediate repositories exceeding current limits.
- [ ] Move personal repos into regular projects.
- [ ] Resolve fork relationships and open PRs from forks.
- [ ] Plan Git LFS and submodules.
- [ ] Assess Marketplace apps and custom integrations.
- [ ] Back up source and save baseline.
- [ ] Run pilot/trial and read pre-migration report.
- [ ] Finalize migration waves and run only one migration at a time.
- [ ] Announce freeze window, downtime, and user support.

### During Migration

- [ ] Connect accurate source Base URL and Cloud workspace.
- [ ] Approve Allow Atlassian access migration data per policy.
- [ ] Select accurate repositories, users, groups, and permissions.
- [ ] Select branch permissions/branching models if supported.
- [ ] Review errors/warnings before running.
- [ ] Monitor progress; never run concurrent migrations.
- [ ] Record migrated/failed/partial repositories.
- [ ] Run LFS/submodule tasks separately.
- [ ] Maintain source freeze and prevent dual writes.

### After Migration

- [ ] Reconcile Git refs, branches, tags, and commit SHAs.
- [ ] Verify PR statuses, comments, tasks, authors, and reviewers.
- [ ] Verify users, groups, permissions, and inactive accounts.
- [ ] Recreate default reviewers, branch rules, and merge checks.
- [ ] Recreate webhooks, build statuses, and Marketplace apps.
- [ ] Configure Pipelines, runners, variables, deployment environments, and secrets.
- [ ] Verify LFS objects and submodule URLs.
- [ ] Configure SSH keys or scoped API/access tokens; never use App passwords.
- [ ] Update Git remotes on developer machines and CI agents.
- [ ] Connect Jira and integrations.
- [ ] Run UAT and collect sign-offs from repository owners.
- [ ] Keep source read-only per retention; decommission after approval.

## 20. Key Takeaways

- Migrating Bitbucket Server/Data Center to Cloud is a project changing data, identities, permissions, CI/CD, and operations—not merely copying Git repositories.
- **Bitbucket Cloud Migration Assistant (BCMA)** is Atlassian's recommended method; repository importer and Git/API automation are options for special scope.
- Verify source version, BCMA compatibility, and Git version before installing. As of 15/12/2026, Marketplace version history shows BCMA 2.7.11 supports Data Center 10.0–10.5.2; do not assume Data Center 11.0 is supported.
- BCMA migrates Git history and supported PR fields; users/groups/permissions/branch permissions can be selected in Atlassian-administered workspaces.
- BCMA does not transfer Git LFS objects, fork relationships, PR attachments/activity, webhooks, merge checks, build statuses, default reviewers, Marketplace app data, and many repository/project settings.
- Current detailed migration docs cite a 10 GB repo limit; some older overview pages still cite 4 GB. Use the pre-migration report and actual BCMA version to decide.
- Standardize repository slugs, group names, and user emails; group name collisions can merge memberships and grant unintended permissions.
- Create a team/shared workspace in Atlassian Administration if migrating groups/permissions; personal workspaces do not replace organizational workspaces.
- Run only one BCMA migration at a time.
- App passwords reached end-of-life on 28/07/2026; use SSH keys, scoped API tokens, access tokens, or OAuth by use case.
- Git LFS, submodules, Pipelines, runners, webhooks, merge checks, default reviewers, and Marketplace integrations need separate plans.
- Freezing source writes, backups, piloting, pre-migration reports, validation, and go/no-go are mandatory steps of a controlled cutover.
- Post-cutover, retain source per retention policy; rollback must reconcile writes that occurred on Cloud.

## Official References

- [Atlassian — Bitbucket pre-migration checklist](https://support.atlassian.com/migration/docs/plan-your-bitbucket-server-to-cloud-migration/)
- [Atlassian — Cloud migration methods for Bitbucket](https://support.atlassian.com/migration/docs/cloud-migration-methods-for-bitbucket/)
- [Atlassian — Use the Bitbucket Cloud Migration Assistant to migrate](https://support.atlassian.com/migration/docs/use-the-bitbucket-cloud-migration-assistant-to-migrate/)
- [Atlassian — What gets migrated with Bitbucket Cloud Migration Assistant](https://support.atlassian.com/migration/docs/what-gets-migrated-with-bitbucket-cloud-migration-assistant/)
- [Atlassian Marketplace — Bitbucket Cloud Migration Assistant](https://marketplace.atlassian.com/apps/1226610/bitbucket-cloud-migration-assistant)
- [Atlassian Marketplace — Bitbucket Cloud Migration Assistant version history](https://marketplace.atlassian.com/apps/1226610/bitbucket-cloud-migration-assistant/version-history)
- [Atlassian — After migrating to Bitbucket Cloud](https://support.atlassian.com/migration/docs/after-migrating-to-bitbucket-cloud/)
- [Atlassian — Guide to migrating repositories containing LFS from Bitbucket Server/Data Center to Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/guide-to-migrating-repositories-containing-lfs-from-bitbucket-server-data-center-to-bitbucket-cloud/)
- [Atlassian — Revoke an App password: App passwords replaced by API tokens](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/)
- [Atlassian — App password end-of-life timeline (28 July 2026)](https://community.atlassian.com/forums/discussion/3237429/deprecation-notice-bitbucket-cloud-app-password-brownout-schedule-and-next-steps)
- [Atlassian — Bitbucket Cloud access tokens](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/)
- [Atlassian — Resolve duplicate group names to avoid permission escalation](https://support.atlassian.com/migration/docs/resolve-duplicate-group-names-to-avoid-permission-escalation/)
- [Atlassian — Prepare your firewall to migrate using BCMA](https://support.atlassian.com/bitbucket-cloud/kb/preparing-your-firewall-to-migrate-using-bitbucket-cloud-migration-assistant/)
